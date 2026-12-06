"""Makes the Conifer Canopy terrain layer: the valley's own forest seen straight down from above, for the far range's
forests, which lie too far away for trees.

    python canopy.py [<capture.png>]

Without a capture it finds the densest stretch of generated conifers (placement_rules.py), turns the Main Camera
straight down 95 m above it with the sun high, captures the Game view and puts the camera, sun and HUD back. The
gaps between the crowns turn to the deep shade of a closed canopy, the middle of the view (where the trees are seen
from straight above) becomes a tile that repeats seamlessly, and the crowns' brightness gives the height (alpha) and
the normal map. Writes Conifer_Canopy_albedo.png and Conifer_Canopy_normal.png into data/Terrain/Layers, the size of
the other layers.
"""
import base64
import io
import os
import sys

import numpy as np
from PIL import Image, ImageFilter

import forest_paint
import lib
import shots

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, '..', '..', 'data', 'Terrain', 'Layers'))
SIZE = 1024
CAMERA = '34d42b94-81f5-8745-a60e-33daff8bb7c1'
SUN = 'eaf59a8e-d5da-c347-b77a-2b9ab91da61b'
HUD = 'de2d65f2-0b4e-fc49-807b-1f63bff353f9'
# Metres a grid cell spans when looking for the densest forest, and the camera's height above it.
CELL = 16.0
HEIGHT = 95.0
CAPTURE = 2048
# The share of the capture's side the tile takes from its middle.
CROP = 0.5
# The canopy's mean colour (sRGB): a conifer forest is one of the darkest grounds there is.
MEAN_COLOUR = np.array([34.0, 44.0, 27.0])
# How dark the gaps between the crowns turn, as a share of the crowns' own colour.
GAP_SHADE = 0.3


def densest_forest():
    entity = forest_paint.find_terrain()
    grid = {}
    for x, z in forest_paint.conifer_positions(entity):
        key = (int(x // CELL), int(z // CELL))
        grid[key] = grid.get(key, 0) + 1
    ranked = sorted(((sum(grid.get((cx + i, cz + j), 0) for i in range(-3, 3) for j in range(-3, 3)), cx, cz)
                     for cx, cz in grid), reverse=True)
    # The densest among the level ones: a slope would show the trees' sides.
    level = []
    for total, cx, cz in ranked[:40]:
        x, z = cx * CELL, cz * CELL
        heights = [shots.ground(x + dx, z + dz) for dx in (-40, 0, 40) for dz in (-40, 0, 40)]
        level.append((max(heights) - min(heights), -total, x, z))
    level.sort()
    return level[0][2], level[0][3]


def capture():
    x, z = densest_forest()
    poses = lib.call('scene_get_entities_batch', {'entity_ids': [CAMERA, SUN]})['entities']
    camera_before, sun_before = poses[0], poses[1]
    lib.call('scene_set_active_batch', {'items': [{'entity_id': HUD, 'active': False}]})
    try:
        lib.call('scene_set_transforms_batch', {'items': [{'entity_id': SUN, 'rotation_euler': [-(180.0 - 68.0), 208.0, 180.0]}]})
        ground = shots.ground(x, z)
        position = [x, ground + HEIGHT, z]
        lib.call('scene_set_transforms_batch', {'items': [{'entity_id': CAMERA, 'position': position, 'rotation_euler':
                                                           shots.look_rotation(position, [x, ground, z + 0.05])}]})
        text, images, _ = lib.mcp.call('viewport_capture_game', {'width': CAPTURE, 'height': CAPTURE, 'settle_frames': 120}, 600)
        if not images:
            raise SystemExit('The capture failed: %s' % text[:300])
        return Image.open(io.BytesIO(base64.b64decode(images[0]))).convert('RGB')
    finally:
        lib.call('scene_set_transforms_batch', {'items': [{'entity_id': SUN, 'rotation_euler': sun_before['rotation_euler']}]})
        lib.call('scene_set_active_batch', {'items': [{'entity_id': HUD, 'active': True}]})
        lib.call('scene_set_transforms_batch', {'items': [{'entity_id': CAMERA, 'position': camera_before['position'],
                                                           'rotation_euler': camera_before['rotation_euler']}]})


def seamless(a):
    """@p a made to repeat without seams: blended with itself moved half a tile, each copy weighted toward its middle."""
    n = a.shape[0]
    ramp = 1.0 - np.abs(np.linspace(-1.0, 1.0, n))
    weight = np.minimum(ramp[:, None], ramp[None, :]) ** 0.8
    moved = np.roll(np.roll(a, n // 2, axis=0), n // 2, axis=1)
    moved_weight = np.roll(np.roll(weight, n // 2, axis=0), n // 2, axis=1)
    if a.ndim == 3:
        weight, moved_weight = weight[..., None], moved_weight[..., None]
    return (a * weight + moved * moved_weight) / np.maximum(weight + moved_weight, 1e-6)


def make_layer(image):
    side = image.size[0]
    margin = int(side * (1.0 - CROP) * 0.5)
    crop = image.crop((margin, margin, side - margin, side - margin)).resize((SIZE, SIZE), Image.LANCZOS)
    rgb = np.asarray(crop, dtype=np.float64)
    luminance = rgb @ np.array([0.2126, 0.7152, 0.0722])
    # Ground between the crowns (forest floor and meadow): brighter than the needles. It becomes the shade under them.
    ground = np.clip((luminance - 62.0) / 30.0, 0.0, 1.0)
    ground = np.asarray(Image.fromarray((ground * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3)), dtype=np.float64) / 255.0
    crowns = rgb * (1.0 - ground[..., None]) + rgb.mean(axis=(0, 1)) * GAP_SHADE * ground[..., None]
    crowns = seamless(crowns)
    crowns = crowns * (MEAN_COLOUR / crowns.reshape(-1, 3).mean(axis=0))
    # Height: the crowns' tops are their brightest, the shade the lowest.
    height = seamless(luminance * (1.0 - 0.8 * ground))
    height = np.asarray(Image.fromarray(np.clip(height, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2)), dtype=np.float64)
    height = (height - height.min()) / max(height.max() - height.min(), 1e-6)
    albedo = Image.fromarray(np.clip(crowns + 0.5, 0, 255).astype(np.uint8), mode='RGB')
    albedo.putalpha(Image.fromarray((height * 255.0 + 0.5).astype(np.uint8), mode='L'))
    # The normal map (OpenGL: green up) from the height, a crown a few metres tall over a tile tens of metres across.
    slope_x = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 6.0
    slope_y = (np.roll(height, 1, axis=0) - np.roll(height, -1, axis=0)) * 6.0
    normal = np.stack([-slope_x, -slope_y, np.ones_like(height)], axis=-1)
    normal /= np.linalg.norm(normal, axis=-1, keepdims=True)
    normal_image = Image.fromarray(np.clip((normal * 0.5 + 0.5) * 255.0 + 0.5, 0, 255).astype(np.uint8), mode='RGB')
    albedo.save(os.path.join(OUT, 'Conifer_Canopy_albedo.png'), optimize=True)
    normal_image.save(os.path.join(OUT, 'Conifer_Canopy_normal.png'), optimize=True)


def main():
    image = Image.open(sys.argv[1]).convert('RGB') if len(sys.argv) > 1 else capture()
    make_layer(image)
    print('Conifer Canopy layer written to', OUT)


if __name__ == '__main__':
    main()
