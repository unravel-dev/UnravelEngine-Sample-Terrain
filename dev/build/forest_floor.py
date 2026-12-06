"""Imports the valley's forest floor and extra bushes and makes a Foliage Type of each: saplings, stumps, fallen trunks,
roots and bark under the trees, stones on the scree, and more shrub kinds. placement_rules.py scatters them.

    python forest_floor.py <props_dir> <trees_dir> [--no-import]

<props_dir> holds the light copies of the Poly Haven forest models (fir_sapling_a, tree_stump_01, ...: made with the
trees tools from the 1k downloads) and the shrubs split into one file a variant (shrub_02, shrub_03). <trees_dir> is
trees_out (shrub_01 variants and tree_small_02). Everything lands in data/Vegetation; --no-import keeps what is there.
"""
import os
import sys
import time

import lib

FOLDER = 'app:/data/Vegetation'

# Wind response: (bend, flutter, metres it sways to).
STILL = (0.0, 0.0, 0.0)
SAPLING_WIND = (0.35, 0.45, 80.0)
BUSH_WIND = (0.45, 0.6, 90.0)
SMALL_TREE_WIND = (0.25, 0.5, 120.0)

# Each type: (folder, file stem, settings). Sizes are the models' own: saplings 0.7 to 1.3 m, stones about 15 cm.
TYPES = [
    # Young firs at the forests' edges and in their gaps, 1 to 3 metres.
    ('fir_sapling_a', 'fir_sapling_a', {'scale_range': [1.0, 2.4], 'max_distance': 220.0, 'cull_screen_size': 0.006,
                                        'shadow_distance': 70.0, 'align_to_normal': 0.1, 'wind': SAPLING_WIND}),
    ('fir_sapling_b', 'fir_sapling_b', {'scale_range': [1.2, 2.8], 'max_distance': 220.0, 'cull_screen_size': 0.006,
                                        'shadow_distance': 70.0, 'align_to_normal': 0.1, 'wind': SAPLING_WIND}),
    ('fir_sapling_c', 'fir_sapling_c', {'scale_range': [1.4, 3.2], 'max_distance': 220.0, 'cull_screen_size': 0.006,
                                        'shadow_distance': 70.0, 'align_to_normal': 0.1, 'wind': SAPLING_WIND}),
    # The dead wood of a forest: stumps, fallen trunks, roots and strips of bark, lying along the ground.
    ('tree_stump_01', 'tree_stump_01', {'scale_range': [0.7, 1.3], 'max_distance': 160.0, 'cull_screen_size': 0.006,
                                        'shadow_distance': 50.0, 'align_to_normal': 0.8, 'sink': 0.06, 'wind': STILL}),
    ('dead_tree_trunk', 'dead_tree_trunk', {'scale_range': [0.9, 1.8], 'max_distance': 200.0, 'cull_screen_size': 0.005,
                                            'shadow_distance': 50.0, 'align_to_normal': 1.0, 'sink': 0.05, 'wind': STILL}),
    ('pine_roots', 'pine_roots', {'scale_range': [0.8, 1.5], 'max_distance': 90.0, 'cull_screen_size': 0.008,
                                  'casts_shadows': False, 'align_to_normal': 1.0, 'sink': 0.03, 'wind': STILL}),
    ('bark_debris_01_a', 'bark_debris_01_a', {'scale_range': [0.8, 1.6], 'max_distance': 45.0, 'cull_screen_size': 0.01,
                                              'casts_shadows': False, 'align_to_normal': 1.0, 'wind': STILL}),
    ('bark_debris_01_b', 'bark_debris_01_b', {'scale_range': [0.8, 1.6], 'max_distance': 45.0, 'cull_screen_size': 0.01,
                                              'casts_shadows': False, 'align_to_normal': 1.0, 'wind': STILL}),
    ('bark_debris_01_c', 'bark_debris_01_c', {'scale_range': [0.8, 1.6], 'max_distance': 45.0, 'cull_screen_size': 0.01,
                                              'casts_shadows': False, 'align_to_normal': 1.0, 'wind': STILL}),
    ('bark_debris_01_d', 'bark_debris_01_d', {'scale_range': [0.8, 1.6], 'max_distance': 45.0, 'cull_screen_size': 0.01,
                                              'casts_shadows': False, 'align_to_normal': 1.0, 'wind': STILL}),
    # Stones on scree, gravel and dirt, a hand to a knee high.
    ('stone_01', 'stone_01', {'scale_range': [1.5, 5.0], 'max_distance': 70.0, 'cull_screen_size': 0.008,
                              'shadow_distance': 30.0, 'align_to_normal': 0.8, 'sink': 0.02, 'base_radius': 0.05, 'wind': STILL}),
    ('rock_09', 'rock_09', {'scale_range': [2.0, 7.0], 'max_distance': 70.0, 'cull_screen_size': 0.008,
                            'shadow_distance': 30.0, 'align_to_normal': 0.8, 'sink': 0.02, 'base_radius': 0.035, 'wind': STILL}),
    # Bushes: a leafy one over a metre high, small ground shrubs, more of the valley's own shrub and a small tree.
    ('shrub_02', 'shrub_02_a', {'scale_range': [0.7, 1.2], 'max_distance': 260.0, 'cull_screen_size': 0.007,
                                'shadow_distance': 80.0, 'align_to_normal': 0.3, 'wind': BUSH_WIND}),
    ('shrub_02', 'shrub_02_b', {'scale_range': [0.7, 1.2], 'max_distance': 260.0, 'cull_screen_size': 0.007,
                                'shadow_distance': 80.0, 'align_to_normal': 0.3, 'wind': BUSH_WIND}),
    ('shrub_02', 'shrub_02_c', {'scale_range': [0.7, 1.2], 'max_distance': 260.0, 'cull_screen_size': 0.007,
                                'shadow_distance': 80.0, 'align_to_normal': 0.3, 'wind': BUSH_WIND}),
    ('shrub_02', 'shrub_02_d', {'scale_range': [0.7, 1.2], 'max_distance': 260.0, 'cull_screen_size': 0.007,
                                'shadow_distance': 80.0, 'align_to_normal': 0.3, 'wind': BUSH_WIND}),
    ('shrub_03', 'shrub_03_a', {'scale_range': [1.6, 3.0], 'max_distance': 110.0, 'cull_screen_size': 0.008,
                                'shadow_distance': 40.0, 'align_to_normal': 0.4, 'wind': BUSH_WIND}),
    ('shrub_03', 'shrub_03_b', {'scale_range': [1.6, 3.0], 'max_distance': 110.0, 'cull_screen_size': 0.008,
                                'shadow_distance': 40.0, 'align_to_normal': 0.4, 'wind': BUSH_WIND}),
    ('shrub_03', 'shrub_03_c', {'scale_range': [1.8, 3.4], 'max_distance': 110.0, 'cull_screen_size': 0.008,
                                'shadow_distance': 40.0, 'align_to_normal': 0.4, 'wind': BUSH_WIND}),
    ('shrub_03', 'shrub_03_d', {'scale_range': [1.8, 3.4], 'max_distance': 110.0, 'cull_screen_size': 0.008,
                                'shadow_distance': 40.0, 'align_to_normal': 0.4, 'wind': BUSH_WIND}),
    ('shrub_01_b', 'shrub_01_b', {'scale_range': [0.8, 1.2], 'max_distance': 0.0, 'cull_screen_size': 0.008,
                                  'shadow_distance': 0.0, 'impostor': True, 'wind': BUSH_WIND}),
    ('shrub_01_d', 'shrub_01_d', {'scale_range': [0.8, 1.2], 'max_distance': 0.0, 'cull_screen_size': 0.008,
                                  'shadow_distance': 0.0, 'impostor': True, 'wind': BUSH_WIND}),
    ('shrub_01_h', 'shrub_01_h', {'scale_range': [0.8, 1.2], 'max_distance': 0.0, 'cull_screen_size': 0.008,
                                  'shadow_distance': 0.0, 'impostor': True, 'wind': BUSH_WIND}),
    ('tree_small_02', 'tree_small_02', {'scale_range': [0.8, 1.4], 'max_distance': 0.0, 'cull_screen_size': 0.007,
                                        'shadow_distance': 0.0, 'impostor': True, 'wind': SMALL_TREE_WIND}),
]
# The folders to import from each source.
FROM_PROPS = sorted({folder for folder, _, _ in TYPES if not folder.startswith(('shrub_01', 'tree_small'))})
FROM_TREES = sorted({folder for folder, _, _ in TYPES if folder.startswith(('shrub_01', 'tree_small'))})


def type_key(folder, stem):
    return '%s/%s/%s.foliage' % (FOLDER, folder, stem)


def import_models(props_dir, trees_dir):
    paths = [os.path.join(props_dir, folder) for folder in FROM_PROPS] + [os.path.join(trees_dir, folder) for folder in FROM_TREES]
    for path in paths:
        if not os.path.isdir(path):
            raise SystemExit('Missing %s.' % path)
    lib.call('assets_import_batch', {'paths': [p.replace('\\', '/') for p in paths], 'folder': FOLDER, 'wait_ms': 60000},
             timeout=1800)


def type_properties(folder, stem, settings):
    bend, flutter, sway_distance = settings['wind']
    properties = {'mesh': '%s/%s/%s.gltf' % (FOLDER, folder, stem), 'scale_range': settings['scale_range'],
                  'max_distance': settings['max_distance'], 'cull_screen_size': settings['cull_screen_size'],
                  'fade_width': 0.2, 'casts_shadows': settings.get('casts_shadows', True),
                  'shadow_distance': settings.get('shadow_distance', 0.0), 'random_yaw': True,
                  'align_to_normal': settings.get('align_to_normal', 0.0), 'sink': settings.get('sink', 0.0),
                  'max_slope': 45.0, 'use_impostor': settings.get('impostor', False),
                  'wind_bend': bend, 'wind_flutter': flutter, 'wind_distance': sway_distance}
    if settings.get('impostor'):
        properties.update({'impostor_screen_size': 0.05, 'impostor_frames': 8, 'impostor_frame_size': 128})
    return properties


def make_types():
    for folder, stem, settings in TYPES:
        key = type_key(folder, stem)
        properties = type_properties(folder, stem, settings)
        try:
            lib.call('assets_create_batch', {'items': [{'type': 'foliage_type', 'path': key[:-len('.foliage')],
                                                        'properties': properties}]})
        except RuntimeError as error:
            if 'Already exists' not in str(error):
                raise
            lib.call('assets_set_properties_batch', {'items': [{'asset': key, 'properties': properties}]})


def bake_impostors():
    keys = [type_key(folder, stem) for folder, stem, settings in TYPES if settings.get('impostor')]
    pending = lib.call('foliage_bake_impostor', {'types': keys}, timeout=900)
    for _ in range(120):
        if not pending.get('pending'):
            return
        time.sleep(2)
        pending = lib.call('foliage_bake_impostor', {}, timeout=900)
    print('impostors still pending: %s' % pending.get('pending'))


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if '--no-import' not in sys.argv:
        if len(args) < 2:
            raise SystemExit(__doc__)
        import_models(args[0], args[1])
    make_types()
    bake_impostors()
    print('forest floor types: %d' % len(TYPES))


if __name__ == '__main__':
    main()
