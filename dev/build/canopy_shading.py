"""Shades the valley's crowns as rounded masses: their leaf cards' normals bend toward the shape of the canopy they fill,
and the middle of each canopy loses part of the light from the sky and the surroundings.

    python canopy_shading.py [--off]

Sets the Canopy Normals import option of every tree, sapling, shrub and fern model (the model imports again) and the
Canopy Occlusion of their Foliage Types, then bakes the impostors of the types that draw one again (an impostor keeps
the normals its bake saw). Grass, rocks and litter are left alone. --off sets both back to 0 (to compare).
"""
import glob
import os
import sys

import foliage_shading
import lib

VEGETATION = 'Vegetation'
DATA = os.path.join(lib.ROOT, 'data')

# (model folder pattern under data/Vegetation, Canopy Normals, Canopy Occlusion).
CROWNS = [
    ('fir_tree_01_*', 0.6, 0.6),
    ('pine_tree_01_*', 0.6, 0.6),
    ('tree_small_02', 0.6, 0.55),
    ('fir_sapling_*', 0.5, 0.5),
    ('shrub_01_*', 0.5, 0.5),
    ('shrub_02', 0.5, 0.5),
    ('shrub_03', 0.5, 0.5),
    ('fern_02', 0.4, 0.4),
]


def data_keys(pattern):
    paths = glob.glob(os.path.join(DATA, VEGETATION, pattern))
    return sorted('app:/data/%s' % os.path.relpath(path, DATA).replace(os.sep, '/') for path in paths)


def wait_ready(keys):
    """Waits until every asset of @p keys has compiled and loaded again."""
    for _ in range(30):
        states = lib.call('assets_wait_ready_batch', {'items': [{'key': key} for key in keys], 'wait_ms': 60000}, timeout=120)
        pending = [item for item in states.get('results', []) if item.get('state') != 'ready']
        if not pending:
            return
    raise SystemExit('Still not ready: %s' % pending)


def main():
    off = '--off' in sys.argv
    imports = []
    types = []
    for folder, normals, occlusion in CROWNS:
        for model in data_keys(os.path.join(folder, '*.gltf')):
            imports.append({'key': model, 'settings': {'model': {'canopy_normals': 0.0 if off else normals}}})
        for key in data_keys(os.path.join(folder, '*.foliage')):
            types.append({'asset': key, 'properties': {'canopy_occlusion': 0.0 if off else occlusion}})
    lib.call('assets_set_import_settings_batch', {'items': imports, 'wait_ms': 60000}, timeout=900)
    wait_ready([item['key'] for item in imports])
    print('%d models imported again' % len(imports))
    lib.call('assets_set_properties_batch', {'items': types})
    print('%d types set' % len(types))
    for item in imports:
        info = lib.call('assets_get_mesh_info', {'key': item['key']})
        if info.get('canopy_bounds') is None:
            print('  %s has no canopy (bones or morph targets)' % item['key'])
    foliage_shading.rebake_impostors()


if __name__ == '__main__':
    main()
