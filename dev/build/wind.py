"""Sets the valley's wind: a Wind entity under the scene's root, and how each Foliage Type of the vegetation answers it
(grass leans and flutters most, ferns and shrubs less, trees sway slowly, rocks stand still). Saves the scene.

    python wind.py
"""
import glob
import os

import lib

FOLDER = 'app:/data/Vegetation'
VEGETATION = os.path.join(lib.ROOT, 'data', 'Vegetation')
# Toward the north-east, a fresh breeze with gusts that roll over the meadows.
WIND = {'direction': 35.0, 'speed': 5.0, 'gust_strength': 0.6, 'gust_size': 30.0, 'turbulence': 0.6}
# (name prefix, wind bend, wind flutter, wind distance in metres); the first prefix a type's name starts with.
RESPONSES = [
    ('grass_', 1.0, 0.7, 60.0),
    ('fern_', 0.6, 0.6, 70.0),
    ('shrub_', 0.45, 0.5, 90.0),
    ('fir_tree_', 0.12, 0.35, 150.0),
    ('pine_tree_', 0.12, 0.35, 150.0),
    ('rock_', 0.0, 0.0, 0.0),
    ('boulder_', 0.0, 0.0, 0.0),
]


def type_keys():
    for path in sorted(glob.glob(os.path.join(VEGETATION, '*', '*.foliage'))):
        folder = os.path.basename(os.path.dirname(path))
        yield os.path.basename(path)[:-len('.foliage')], '%s/%s/%s' % (FOLDER, folder, os.path.basename(path))


def main():
    items = []
    for name, key in type_keys():
        for prefix, bend, flutter, distance in RESPONSES:
            if name.startswith(prefix):
                items.append({'asset': key, 'properties': {'wind_bend': bend, 'wind_flutter': flutter, 'wind_distance': distance}})
                break
    lib.call('assets_set_properties_batch', {'items': items})
    found = lib.find('Wind')
    wind = found[0] if found else lib.call('scene_create_batch', {'items': [{'kind': 'empty', 'name': 'Wind'}]})['created'][0]['id']
    try:
        lib.call('scene_add_components_batch', {'items': [{'entity_id': wind, 'component': 'Wind'}]})
    except RuntimeError as error:
        if 'already has' not in str(error):
            raise
    lib.set_properties([{'entity_id': wind, 'component': 'Wind', 'properties': WIND}])
    lib.call('scene_save', {})
    print('wind: %d types answer it' % len(items))


if __name__ == '__main__':
    main()
