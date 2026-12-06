"""Paints the Forest Floor layer (needles, twigs and moss) under the valley's generated forests, so the groves read as
forest from far away and the meadow grass, which grows by the Meadow layer's cover, thins under the trees.

    python forest_paint.py [--clear]

Adds the layer to the Valley terrain when it lacks it, then paints a dab under every conifer the placement rules
generated (placement_rules.py), in strokes of terrain_brush. --clear takes the paint away instead. Saves the scene.
Run placement_rules.py again afterwards: the forest's rules grow on the Forest Floor too.
"""
import sys
import time

import lib
import terrain

TERRAIN = 'Valley'
LAYER = 'Forest Floor'
CONIFERS = ('fir_tree_01', 'pine_tree_01')
# The dab under a tree: metres across its crown, and how much of the layer it lays down.
RADIUS = 6.0
STRENGTH = 0.55
# Metres a query tile spans, and the most plants one query returns.
TILE = 128.0
QUERY_LIMIT = 5000
STROKE_POINTS = 1000


def find_terrain():
    found = [e for e in lib.call('scene_find_entities', {'component': 'Terrain'}).get('entities', []) if e['name'] == TERRAIN]
    if not found:
        raise SystemExit('No terrain called %s.' % TERRAIN)
    return found[0]['id']


def ensure_layer(entity):
    """The layer's index, adding it (with its textures' import settings) at the end of the terrain's Layers."""
    read = lib.call('scene_get_component_properties_batch',
                    {'items': [{'entity_id': entity, 'component': 'Terrain', 'names': ['layers']}]})
    layers = read['results'][0]['properties']['layers']
    names = [layer['name'] for layer in layers]
    if LAYER in names:
        return names.index(LAYER)
    looks = {layer['name']: layer for layer in terrain.layer_list()}
    terrain.set_layer_imports()
    layers.append(looks[LAYER])
    lib.set_properties([{'entity_id': entity, 'component': 'Terrain', 'properties': {'layers': layers}}])
    return len(layers) - 1


def conifer_positions(entity):
    stats = lib.call('foliage_stats', {'entity_id': entity})
    kinds = {t['index'] for t in stats.get('types', []) if any(name in t['type'] for name in CONIFERS)}
    size = 2048.0
    positions = []
    steps = int(size / TILE)
    for tz in range(steps):
        for tx in range(steps):
            x0, z0 = tx * TILE, tz * TILE
            centre = [x0 + TILE * 0.5, 0.0, z0 + TILE * 0.5]
            found = lib.call('foliage_query', {'entity_id': entity, 'center': centre, 'radius': TILE * 0.75,
                                               'limit': QUERY_LIMIT, 'shape': 'column'}, quiet=True)
            for plant in found.get('instances', []):
                x, _, z = plant['position']
                if plant['type'] in kinds and x0 <= x < x0 + TILE and z0 <= z < z0 + TILE:
                    positions.append([x, z])
    return positions


def paint_stroke(entity, args):
    """One stroke, once the terrain has baked its last change."""
    for _ in range(300):
        try:
            lib.call('terrain_brush', args, timeout=900)
            return
        except RuntimeError as error:
            if 'still baking' not in str(error):
                raise
            time.sleep(1)
    raise SystemExit('The terrain kept baking.')


def main():
    entity = find_terrain()
    layer = ensure_layer(entity)
    points = conifer_positions(entity)
    clear = '--clear' in sys.argv
    for start in range(0, len(points), STROKE_POINTS):
        paint_stroke(entity, {'entity_id': entity, 'mode': 'paint', 'layer': layer, 'invert': clear,
                              'points': points[start:start + STROKE_POINTS], 'radius': RADIUS,
                              'strength': STRENGTH, 'seconds_per_point': 0.1})
    lib.call('scene_save', {})
    print('%s %s under %d trees (layer %d)' % ('cleared' if clear else 'painted', LAYER, len(points), layer))


if __name__ == '__main__':
    main()
