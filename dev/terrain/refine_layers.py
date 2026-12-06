"""Refines layer textures make_layers.py made, for the mountains seen from afar:

    python -P refine_layers.py [<rock_face_03 textures folder>]
    python -P refine_layers.py --grass

- Snow: the set's footprints and tracks (dark marks that repeat across a mountainside) are filled from the snow
  around them, in the colour and in the normal map, and the snow brightened to fresh snow's.
- Scree: rubble rather than a rock wall, from the Gravel layer's stones, greyed toward the cliffs' granite (the layer
  repeats them a few times larger, so they read as a talus of broken rock).
- Cliff (with the rock_face_03 set's folder given): the granite darker and a touch warmer, its crevices darkened by
  the set's occlusion and its contrast raised, so cliffs read as rock rather than plaster from afar.
- Grass (--grass alone, over make_layers.py's layers): the grassy layers' plants turned from the sets' dry mustard to
  the green of alpine grass in summer, their stones and soil left as they are: the mountainsides are mostly grass.
Writes over data/Terrain/Layers/<Name>_albedo.png and _normal.png; run make_layers.py first.
"""
import os

import numpy as np
import sys

from PIL import Image, ImageEnhance, ImageFilter, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
LAYERS = os.path.normpath(os.path.join(HERE, '..', '..', 'data', 'Terrain', 'Layers'))
# The snow's mean colour in sRGB.
SNOW_BRIGHTNESS = 222.0
# The scree's mean colour in sRGB, and the cliff's: sunlit granite reads mid grey.
SCREE_BRIGHTNESS = 98.0
CLIFF_BRIGHTNESS = 96.0
# The grassy layers' mean colours (sRGB) after --grass.
GRASS_COLOURS = {'Grassy_Rock': (92.0, 102.0, 48.0), 'Alpine_Grass': (66.0, 76.0, 32.0)}
SIZE = 1024


def load(name):
    return Image.open(os.path.join(LAYERS, name))


def save(img, name):
    img.save(os.path.join(LAYERS, name), optimize=True)


def clean_snow():
    albedo = load('Snow_albedo.png').convert('RGBA')
    normal = load('Snow_normal.png').convert('RGB')
    rgb = np.asarray(albedo, dtype=np.float32)[..., :3]
    alpha = np.asarray(albedo, dtype=np.float32)[..., 3]
    # Each pass finds the marks against the snow around them and fills them from it; the next pass reads the snow
    # around them from the filled image, so what a mark darkened around it fades too.
    filled = rgb.copy()
    marks = np.zeros(rgb.shape[:2], dtype=np.float32)
    for radius in (14, 10, 8):
        around = np.asarray(Image.fromarray(filled.astype(np.uint8), 'RGB').filter(ImageFilter.GaussianBlur(radius)),
                            dtype=np.float32)
        # A mark: darker than the snow around it by more than its grain.
        mark = np.clip((around.mean(-1) - filled.mean(-1) - 3.0) / 8.0, 0.0, 1.0)
        mark = np.asarray(Image.fromarray((mark * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(7)).filter(
            ImageFilter.GaussianBlur(3)), dtype=np.float32) / 255.0
        filled = filled * (1.0 - mark[..., None]) + np.maximum(around, filled) * mark[..., None]
        marks = np.maximum(marks, mark)
    mark = marks
    # Snow as bright as fresh snow reads (the set is a dim grey), with a faint cool tint, its grain kept.
    mean = float(filled.mean())
    filled = (filled - mean) * 1.2 + SNOW_BRIGHTNESS
    filled = filled * np.array([0.985, 0.995, 1.0])
    out = np.dstack([np.clip(filled, 0, 255), alpha]).astype(np.uint8)
    save(Image.fromarray(out, 'RGBA'), 'Snow_albedo.png')
    n = np.asarray(normal, dtype=np.float32)
    flat = np.array([128.0, 128.0, 255.0])
    smooth = np.asarray(normal.filter(ImageFilter.GaussianBlur(10)), dtype=np.float32)
    calm = smooth * 0.6 + flat * 0.4
    n = n * (1.0 - mark[..., None]) + calm * mark[..., None]
    save(Image.fromarray(np.clip(n, 0, 255).astype(np.uint8), 'RGB'), 'Snow_normal.png')
    print('snow: marks filled over %.1f%% of the texture' % (100.0 * float((mark > 0.5).mean())))


def scree_from_gravel():
    gravel = load('Gravel_albedo.png').convert('RGBA')
    rgb = np.asarray(gravel, dtype=np.float32)[..., :3]
    alpha = np.asarray(gravel, dtype=np.float32)[..., 3]
    grey = rgb.mean(-1, keepdims=True)
    # Granite grey with a little of the stones' own colour, a touch darker, its contrast kept.
    tinted = grey * 0.9 + rgb * 0.1
    tinted = (tinted - float(tinted.mean())) * 1.1 + SCREE_BRIGHTNESS
    out = np.dstack([np.clip(tinted, 0, 255), alpha]).astype(np.uint8)
    save(Image.fromarray(out, 'RGBA'), 'Scree_albedo.png')
    save(load('Gravel_normal.png').convert('RGB'), 'Scree_normal.png')
    print('scree: made from the gravel stones')


def cliff_from_rock(folder):
    def read(kind):
        return Image.open(os.path.join(folder, 'rock_face_03_%s_2k.jpg' % kind))
    diffuse = np.asarray(read('diff').convert('RGB').resize((SIZE, SIZE), Image.LANCZOS), dtype=np.float32)
    occlusion = np.asarray(read('ao').convert('L').resize((SIZE, SIZE), Image.LANCZOS), dtype=np.float32) / 255.0
    rock = diffuse * (0.45 + 0.55 * occlusion)[..., None]
    grey = rock.mean(-1, keepdims=True)
    warm = grey * 0.9 + rock * 0.1
    warm = warm * np.array([1.0, 1.0, 0.985])
    warm = (warm - float(warm.mean())) * 1.35 + CLIFF_BRIGHTNESS
    height = ImageOps.autocontrast(read('disp').convert('L').resize((SIZE, SIZE), Image.LANCZOS), cutoff=0.5)
    out = np.dstack([np.clip(warm, 0, 255), np.asarray(height, dtype=np.float32)]).astype(np.uint8)
    save(Image.fromarray(out, 'RGBA'), 'Cliff_albedo.png')
    save(read('nor_gl').convert('RGB').resize((SIZE, SIZE), Image.LANCZOS), 'Cliff_normal.png')
    print('cliff: granite from rock_face_03, mean %.0f' % float(warm.mean()))


def green_grass():
    """The plants in each grassy layer turned to GRASS_COLOURS' green: only the yellow and green pixels (the stones
    and soil between them keep their colour), each by how much it is a plant's."""
    for name, target in GRASS_COLOURS.items():
        albedo = load(name + '_albedo.png').convert('RGBA')
        rgba = np.asarray(albedo, dtype=np.float64)
        rgb = rgba[..., :3]
        plant = np.clip(((rgb[..., 0] + rgb[..., 1]) * 0.5 - rgb[..., 2]) / 40.0, 0.0, 1.0)[..., None]
        mean = (rgb * plant).reshape(-1, 3).sum(axis=0) / max(float(plant.sum()), 1e-6)
        gain = np.array(target) / mean
        rgba[..., :3] = rgb * (1.0 + (gain - 1.0) * plant)
        save(Image.fromarray(np.clip(rgba + 0.5, 0, 255).astype(np.uint8), mode='RGBA'), name + '_albedo.png')
        print('%s: plants %s -> %s, layer mean %s' % (name, np.round(mean).astype(int), target,
                                                      np.round(rgba[..., :3].reshape(-1, 3).mean(axis=0)).astype(int)))


if __name__ == '__main__':
    if '--grass' in sys.argv:
        green_grass()
        sys.exit(0)
    clean_snow()
    scree_from_gravel()
    if len(sys.argv) > 1:
        cliff_from_rock(sys.argv[1])
