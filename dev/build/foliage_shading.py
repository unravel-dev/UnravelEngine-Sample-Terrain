"""Lights the valley's leaves and blades with the Foliage shading model: light reaching one side of a leaf shows through
the other in its Subsurface Color, and their light wraps softly past the edge of their lit side.

    python foliage_shading.py [--default-lit]

Sets the Shading Model of every leaf, needle and blade material to Foliage and its Subsurface Color (sRGB, the colour
light takes through the leaf; alpha the Subsurface Opacity, how much of it the leaf blocks), then bakes the impostors of
the types drawn with them again (an impostor keeps the subsurface colour its bake saw). Bark, trunks, rocks and litter
stay Default Lit. --default-lit sets them back to Default Lit with the same colours (to compare the two).
"""
import glob
import os
import sys

import lib

VEGETATION = 'Vegetation'
DATA = os.path.join(lib.ROOT, 'data')

# (material file pattern under data/Vegetation, subsurface colour (sRGB), subsurface opacity).
LEAVES = [
    ('grass_blades/*.mat', [0.52, 0.60, 0.20], 0.35),
    ('grass_medium_01/*.mat', [0.50, 0.58, 0.20], 0.35),
    ('grass_medium_02/*.mat', [0.50, 0.58, 0.20], 0.35),
    ('fern_02/*.mat', [0.40, 0.55, 0.16], 0.4),
    ('fir_tree_01_*/*twig.mat', [0.28, 0.38, 0.12], 0.55),
    ('pine_tree_01_*/*twig.mat', [0.32, 0.40, 0.12], 0.55),
    ('fir_sapling_*/*.mat', [0.30, 0.42, 0.14], 0.5),
    ('shrub_01_*/*.mat', [0.40, 0.50, 0.16], 0.4),
    ('shrub_02/*.mat', [0.40, 0.50, 0.16], 0.4),
    ('shrub_03/*.mat', [0.42, 0.50, 0.18], 0.4),
    ('tree_small_02/*branches.mat', [0.45, 0.55, 0.18], 0.35),
]


def material_keys(pattern):
    paths = glob.glob(os.path.join(DATA, VEGETATION, pattern))
    return sorted('app:/data/%s' % os.path.relpath(path, DATA).replace('\\', '/') for path in paths)


def srgb_to_linear(value):
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def set_foliage_model(key, color, opacity, model='foliage'):
    """One write of the graph: its Shading Model and its Subsurface Color parameter (stored linear, opacity in alpha).
    A property write between two graph writes would save the graph the material held before the first."""
    graph = lib.call('material_graph_get', {'key': key})['graph']
    output = next(node for node in graph['nodes'] if node['type'] == 'surface_output')
    settings = [setting for setting in output.get('settings', []) if setting['name'] != 'shading_model']
    settings.append({'name': 'shading_model', 'value': model})
    output['settings'] = settings
    parameter = next(node for node in graph['nodes'] if node['type'] == 'color_parameter' and
                     {'name': 'name', 'value': 'Subsurface Color'} in node.get('settings', []))
    value = next(pin for pin in parameter['inputs'] if pin['pin'] == 'value')
    value['value'] = [srgb_to_linear(c) for c in color] + [opacity]
    result = lib.call('material_graph_set', {'key': key, 'graph': graph})
    errors = result.get('compile', {}).get('errors') if isinstance(result, dict) else None
    if errors:
        raise SystemExit('%s: %s' % (key, errors))


def main():
    model = 'default_lit' if '--default-lit' in sys.argv else 'foliage'
    changed = []
    for pattern, color, opacity in LEAVES:
        for key in material_keys(pattern):
            set_foliage_model(key, color, opacity, model)
            changed.append(key)
    print('%d materials light as %s' % (len(changed), model))
    rebake_impostors()


def impostor_type_keys():
    keys = []
    for path in glob.glob(os.path.join(DATA, VEGETATION, '**', '*.foliage'), recursive=True):
        with open(path, encoding='utf-8') as source:
            if '"use_impostor": true' in source.read():
                keys.append('app:/data/%s' % os.path.relpath(path, DATA).replace(os.sep, '/'))
    return sorted(keys)


def rebake_impostors():
    keys = impostor_type_keys()
    lib.call('foliage_bake_impostor', {'types': keys})
    for _ in range(600):
        pending = lib.call('foliage_bake_impostor', {})
        if not pending or not pending.get('types'):
            break
        lib.wait(1)
    print('%d impostors baked again' % len(keys))


if __name__ == '__main__':
    main()
