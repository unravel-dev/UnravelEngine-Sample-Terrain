"""Makes the valley's terrain layer textures from CC0 Poly Haven texture sets.

    python -P make_layers.py <polyhaven_textures_dir> [<more dirs> ...]

Each layer gets <Name>_albedo.png (the set's colour with its displacement in alpha: the height layers blend by; a set
without one uses its colour's brightness) and <Name>_normal.png (the OpenGL normal map), 1024 x 1024, in
data/Terrain/Layers. Every layer shares one size and format, as a terrain's layer arrays need. The order is the
terrain's Layers order, which the paint images (gen_terrain.py LAYERS) follow.
"""
import os
import sys

from PIL import Image, ImageEnhance, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, '..', '..', 'data', 'Terrain', 'Layers'))
SIZE = 1024

# Layer name, Poly Haven set, colour saturation, brightness: the warm sandstone sets turn to alpine granite grey.
LAYERS = [
    ('Meadow', 'rocky_terrain_02', 1.0, 1.0),
    ('Alpine Grass', 'sparse_grass', 0.75, 0.95),
    ('Grassy Rock', 'aerial_grass_rock', 0.85, 1.0),
    ('Dirt', 'dirt', 1.0, 1.0),
    ('Gravel', 'gravel_floor', 0.7, 0.95),
    ('Shore Sand', 'sandy_gravel', 1.0, 1.0),
    ('Scree', 'rock_face', 0.3, 1.0),
    ('Cliff', 'rock_face_03', 0.25, 0.9),
    ('Snow', 'snow_02', 1.0, 1.0),
    ('Forest Floor', 'forest_floor', 0.85, 0.9),
]


def find_map(roots, folder, kind):
    for root in roots:
        for resolution in ('2k', '1k'):
            path = os.path.join(root, folder, '%s_%s_%s.jpg' % (folder, kind, resolution))
            if os.path.exists(path):
                return path
    return None


def main():
    roots = sys.argv[1:]
    if not roots:
        raise SystemExit(__doc__)
    os.makedirs(OUT, exist_ok=True)
    for name, folder, saturation, brightness in LAYERS:
        diffuse_path = find_map(roots, folder, 'diff')
        normal_path = find_map(roots, folder, 'nor_gl')
        if diffuse_path is None or normal_path is None:
            raise SystemExit('The texture set %s is missing from %s.' % (folder, roots))
        diffuse = Image.open(diffuse_path).convert('RGB').resize((SIZE, SIZE), Image.LANCZOS)
        diffuse = ImageEnhance.Brightness(ImageEnhance.Color(diffuse).enhance(saturation)).enhance(brightness)
        displacement_path = find_map(roots, folder, 'disp')
        height = Image.open(displacement_path).convert('L') if displacement_path else diffuse.convert('L')
        height = ImageOps.autocontrast(height.resize((SIZE, SIZE), Image.LANCZOS), cutoff=0.5)
        albedo = diffuse.copy()
        albedo.putalpha(height)
        file_name = name.replace(' ', '_')
        albedo.save(os.path.join(OUT, file_name + '_albedo.png'), optimize=True)
        Image.open(normal_path).convert('RGB').resize((SIZE, SIZE), Image.LANCZOS).save(
            os.path.join(OUT, file_name + '_normal.png'), optimize=True)
        print('%-12s from %s' % (name, os.path.basename(os.path.dirname(diffuse_path))))


if __name__ == '__main__':
    main()
