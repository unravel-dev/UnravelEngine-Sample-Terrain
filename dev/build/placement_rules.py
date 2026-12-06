"""Scatters the valley's vegetation by the terrain's painted layers: the placement rules of the Foliage component on
the Valley terrain. Around Camera rules grow grass, ferns, stones and forest litter around each view's camera; Generated
rules place forests, their saplings and dead wood, rocks, shrub thickets and boulders into the component's store
(foliage_generate). The forest's rules share one seed and cluster size, so its understory grows in its groves and the
meadow grass outside them. The Far Range terrain gets its own Foliage component: Generated conifers over its canopy
layer. forest_floor.py makes the forest floor's types. Saves the scene.

    python placement_rules.py <split_dir> [--no-import]

<split_dir> holds the clumps split_gltf.py made, one folder a model (grass_blades, fern_02), each with a glTF a
variant. Imports them under data/Vegetation and makes a Foliage Type a variant first; --no-import keeps the ones there.
"""
import math
import os
import sys

import lib

FOLDER = 'app:/data/Vegetation'
# The terrain the rules grow on: the valley, not the far range around it.
TERRAIN = 'Valley'
# Heights (the terrain's space: the lake's surface is 0) the plants grow between: above the water.
ABOVE_LAKE = [0.4, 5000.0]

# Ground cover clumps: (folder, variant, (scale range, how far it is drawn, cull size, casts shadows, thinning, base
# shade)), the thinning as (Thinning Screen Size, Thinned To, Ground Blend) or None. Grass is whole to about 35 metres,
# then thins to a fifth by about 110 metres, the clumps left growing wider and taking on the meadow's colour, so it ends
# in the terrain without an edge. Its cull and thinning sizes are None: make_clump_types sets them from GRASS_THINS_FROM
# and GRASS_CULLED_AT for each clump's size. Grass casts no shadow: its Base Shade darkens the blades toward the ground.
GRASS = ([0.8, 1.3], 120.0, None, False, (None, 0.2, 0.85), 0.5)
GRASS_THINS_FROM = 35.0
GRASS_CULLED_AT = 110.0
# The Main Camera's vertical field of view, which turns a distance into a screen size.
CAMERA_FIELD_OF_VIEW = 60.0
FERN = ([0.7, 1.1], 70.0, 0.006, True, None, 0.0)
VARIANTS = [
    ('grass_blades', 'short', GRASS),
    ('grass_blades', 'medium', GRASS),
    ('grass_blades', 'tall', GRASS),
    ('grass_blades', 'dry', GRASS),
    ('grass_blades', 'tuft', GRASS),
    ('fern_02', 'a', FERN),
    ('fern_02', 'b', FERN),
    ('fern_02', 'c', FERN),
    ('fern_02', 'd', FERN),
]
# Clumps on 100 square metres of each layer, by variant (a fern entry spreads over the four ferns): the meadows lush,
# the alpine grass shorter and drier, the grassy rock sparse.
GROUND_COVER = {
    'Meadow': {'short': 300.0, 'medium': 300.0, 'tall': 120.0, 'tuft': 250.0, 'dry': 60.0, 'fern': 6.0},
    'Alpine Grass': {'short': 200.0, 'medium': 100.0, 'tuft': 300.0, 'dry': 150.0},
    'Grassy Rock': {'tuft': 150.0, 'dry': 100.0, 'fern': 8.0},
}
# The forests: groves of firs and pines over the meadows and the alpine grass up to the tree line. Every rule with the
# forest's seed and cluster size grows in the same groves; a lower cover keeps to their hearts.
FOREST_SEED = 101
FOREST_CLUSTER = 70.0
FOREST_COVER = 0.34
# The forest climbs the valley's walls to the ridges and thins on the way: from each band's foot (metres above the
# lake) its groves keep to a smaller heart, a share of the cover below, so it ends in scattered stands, not a line.
FOREST_BANDS = [(0.0, 1.0), (450.0, 0.5)]
TREE_LINE = 640.0
FOREST_SLOPE = [0.0, 40.0]
# The far range's forests: conifers over its Conifer Canopy layer (gen_terrain.py paints it up to the forest line),
# in a seed of their own, with no understory that far away. Trees on 100 m2 of canopy, a type.
FAR_TERRAIN = 'Far Range'
FAR_FOREST_SEED = 202
FAR_CONIFER_DENSITY = 0.6
FAR_FOREST_HEIGHT = [0.6, 900.0]
FAR_FOREST_SLOPE = [0.0, 46.0]
# The Forest Floor is painted under the forests (forest_paint.py), so the forest grows on it too.
FOREST_LAYERS = ('Meadow', 'Alpine Grass', 'Forest Floor')
CONIFERS = ['fir_tree_01_a', 'fir_tree_01_b', 'fir_tree_01_c', 'pine_tree_01_a', 'pine_tree_01_b', 'pine_tree_01_c']
# Trees on 100 m2 of grove, a type.
CONIFER_DENSITY = 0.5
# The forest floor, Generated: (type key under Vegetation, plants on 100 m2, cover).
FOREST_FLOOR = [
    ('fir_sapling_a/fir_sapling_a', 0.25, 0.5),
    ('fir_sapling_b/fir_sapling_b', 0.25, 0.5),
    ('fir_sapling_c/fir_sapling_c', 0.3, 0.5),
    ('tree_stump_01/tree_stump_01', 0.08, FOREST_COVER),
    ('dead_tree_trunk/dead_tree_trunk', 0.07, FOREST_COVER),
    ('shrub_02/shrub_02_a', 0.12, 0.45),
    ('shrub_02/shrub_02_b', 0.12, 0.45),
    ('shrub_02/shrub_02_c', 0.1, 0.45),
    ('shrub_02/shrub_02_d', 0.1, 0.45),
]
# The forest floor around the camera: litter and ferns in the groves, (type key, plants on 100 m2).
FOREST_LITTER = [
    ('pine_roots/pine_roots', 1.2),
    ('bark_debris_01_a/bark_debris_01_a', 2.0),
    ('bark_debris_01_b/bark_debris_01_b', 2.0),
    ('bark_debris_01_c/bark_debris_01_c', 2.0),
    ('bark_debris_01_d/bark_debris_01_d', 2.0),
]
# Ferns and tufts on 100 m2 of grove, spread over the variants.
FOREST_FERNS = 60.0
FOREST_TUFTS = 120.0
# Stones around the camera: (type key, layer, stones on 100 m2), in patches.
STONE_SEED = 11
STONE_CLUSTER = 14.0
STONES = [
    ('stone_01/stone_01', 'Scree', 25.0), ('rock_09/rock_09', 'Scree', 25.0),
    ('stone_01/stone_01', 'Gravel', 14.0), ('rock_09/rock_09', 'Gravel', 10.0),
    ('stone_01/stone_01', 'Dirt', 6.0), ('rock_09/rock_09', 'Dirt', 4.0),
    ('stone_01/stone_01', 'Grassy Rock', 4.0), ('rock_09/rock_09', 'Grassy Rock', 4.0),
    ('stone_01/stone_01', 'Shore Sand', 3.0),
]
# Small ground shrubs around the camera on the high grass and the grassy rock, in patches: (type key, layer, density).
GROUND_SHRUB_SEED = 21
GROUND_SHRUBS = [
    ('shrub_03/shrub_03_a', 'Alpine Grass', 3.0), ('shrub_03/shrub_03_b', 'Alpine Grass', 3.0),
    ('shrub_03/shrub_03_c', 'Grassy Rock', 3.0), ('shrub_03/shrub_03_d', 'Grassy Rock', 3.0),
    ('shrub_03/shrub_03_a', 'Meadow', 1.0), ('shrub_03/shrub_03_c', 'Meadow', 1.0),
]
# Generated rules: (type, layer, plants on 100 m2, slope range, cluster size, cluster cover, seed).
GENERATED = [
    ('rock_07', 'Scree', 1.2, [8.0, 60.0], 18.0, 0.5, 1),
    ('rock_moss_set_01', 'Grassy Rock', 0.8, [4.0, 45.0], 24.0, 0.45, 2),
    ('shrub_01_e', 'Alpine Grass', 0.9, [0.0, 30.0], 30.0, 0.3, 3),
    ('shrub_01_g', 'Alpine Grass', 0.6, [0.0, 30.0], 30.0, 0.3, 4),
    ('shrub_01_a', 'Meadow', 0.25, [0.0, 25.0], 40.0, 0.25, 5),
    ('boulder_01', 'Meadow', 0.03, [0.0, 20.0], 0.0, 1.0, 6),
    ('shrub_01_b', 'Alpine Grass', 0.5, [0.0, 30.0], 30.0, 0.3, 3),
    ('shrub_01_d', 'Grassy Rock', 0.4, [0.0, 35.0], 24.0, 0.3, 8),
    ('shrub_01_h', 'Meadow', 0.15, [0.0, 25.0], 40.0, 0.25, 5),
]
# Small broadleaf trees around the lake: (layer, trees on 100 m2, height range).
LAKESIDE_TREES = [('Meadow', 0.05, [0.6, 90.0]), ('Shore Sand', 0.03, [0.6, 30.0])]
# Meadow grass keeps out of the groves' hearts, leaving their fringe to both.
MEADOW_OUTSIDE_COVER = 0.28


def file_stem(folder, variant):
    return ('grass_clump_%s' if folder == 'grass_blades' else folder + '_%s') % variant


def clump_key(folder, variant):
    return '%s/%s/%s.foliage' % (FOLDER, folder, file_stem(folder, variant))


def type_key(name):
    return '%s/%s/%s.foliage' % (FOLDER, name, name)


def import_models(split_dir):
    folders = sorted({folder for folder, _, _ in VARIANTS})
    paths = [os.path.join(split_dir, folder).replace('\\', '/') for folder in folders]
    for path in paths:
        if not os.path.isdir(path):
            raise SystemExit('Missing %s.' % path)
    lib.call('assets_import_batch', {'paths': paths, 'folder': FOLDER, 'wait_ms': 30000}, timeout=900)


def screen_size_at(mesh_key, scale_range, distance):
    """The screen size a plant of the mesh at its mean scale covers at the distance, as the engine measures it: the
    bounding sphere of the mesh's full-detail level over the view's height."""
    info = lib.call('assets_get_mesh_info', {'key': mesh_key})
    extents = info['detail_bounds']['extents']
    radius = math.sqrt(sum(e * e for e in extents)) * 0.5 * (scale_range[0] + scale_range[1])
    focal = 1.0 / math.tan(math.radians(CAMERA_FIELD_OF_VIEW) * 0.5)
    return focal * radius / distance


def make_clump_types():
    for folder, variant, (scale, distance, cull, shadows, thinning, base_shade) in VARIANTS:
        key = clump_key(folder, variant)
        mesh_key = '%s/%s/%s.gltf' % (FOLDER, folder, file_stem(folder, variant))
        thinning_size, keep, blend = thinning if thinning else (0.0, 0.25, 0.0)
        if cull is None:
            # Every clump thins and ends at the same distances, whatever its size.
            thinning_size = screen_size_at(mesh_key, scale, GRASS_THINS_FROM)
            cull = screen_size_at(mesh_key, scale, GRASS_CULLED_AT)
        properties = {'mesh': mesh_key, 'scale_range': scale,
                      'max_distance': distance, 'cull_screen_size': cull, 'fade_width': 0.3, 'casts_shadows': shadows,
                      'align_to_normal': 0.6, 'max_slope': 40.0, 'random_yaw': True, 'use_impostor': False,
                      'thinning_screen_size': thinning_size, 'thinning_keep': keep, 'ground_blend': blend,
                      'base_shade': base_shade}
        try:
            lib.call('assets_create_batch', {'items': [{'type': 'foliage_type', 'path': key[:-len('.foliage')],
                                                        'properties': properties}]})
        except RuntimeError as error:
            if 'Already exists' not in str(error):
                raise
            lib.call('assets_set_properties_batch', {'items': [{'asset': key, 'properties': properties}]})


def get_layer_indices(terrain):
    """The terrain's layers by name: rules name a layer by its place in the terrain's Layers list."""
    read = lib.call('scene_get_component_properties_batch',
                    {'items': [{'entity_id': terrain, 'component': 'Terrain', 'names': ['layers']}]})
    layers = read['results'][0]['properties']['layers']
    return {layer['name']: index for index, layer in enumerate(layers)}


def forest_clusters(cover, outside=False):
    """The cluster settings of a rule that grows in the forest's groves (or, outside, on the ground they leave)."""
    return {'cluster_size': FOREST_CLUSTER, 'cluster_cover': cover, 'outside_clusters': outside, 'seed': FOREST_SEED}


def by_forest_band(rule):
    """@p rule once for each of the forest's bands it reaches: its heights cut to the band and its cover shrunk as the
    groves shrink, so what grows in the groves, or outside them, follows them up the walls."""
    low, high = rule['height']
    banded = []
    for index, (foot, share) in enumerate(FOREST_BANDS):
        top = FOREST_BANDS[index + 1][0] if index + 1 < len(FOREST_BANDS) else high
        if max(low, foot) < min(high, top):
            banded.append(dict(rule, height=[max(low, foot), min(high, top)], cluster_cover=rule['cluster_cover'] * share))
    return banded


def around_camera_rules(layers):
    """A rule a clump variant and layer; a fern entry's density spread over the four ferns. Meadow grass grows outside
    the groves' hearts."""
    ferns = [v for f, v, _ in VARIANTS if f == 'fern_02']
    rules = []
    for layer, densities in GROUND_COVER.items():
        for folder, variant, _ in VARIANTS:
            name = 'fern' if folder == 'fern_02' else variant
            if name in densities:
                density = densities[name] / (len(ferns) if name == 'fern' else 1)
                rule = {'type': clump_key(folder, variant), 'mode': 'around_camera', 'layer': layers[layer],
                        'density': density, 'slope': [0.0, 40.0], 'height': ABOVE_LAKE}
                if layer in FOREST_LAYERS and folder == 'grass_blades':
                    rule.update(forest_clusters(MEADOW_OUTSIDE_COVER, outside=True))
                    rules.extend(by_forest_band(rule))
                else:
                    rules.append(rule)
    return rules


def forest_ground_rules(layers):
    """Around the camera in the groves: ferns, tufts of grass and litter."""
    ferns = [v for f, v, _ in VARIANTS if f == 'fern_02']
    rules = []
    for layer in FOREST_LAYERS:
        base = {'mode': 'around_camera', 'layer': layers[layer], 'slope': [0.0, 40.0], 'height': [0.4, TREE_LINE]}
        for variant in ferns:
            rules.append(dict(base, type=clump_key('fern_02', variant), density=FOREST_FERNS / len(ferns),
                              **forest_clusters(FOREST_COVER)))
        rules.append(dict(base, type=clump_key('grass_blades', 'tuft'), density=FOREST_TUFTS,
                          **forest_clusters(FOREST_COVER)))
        for key, density in FOREST_LITTER:
            rules.append(dict(base, type='%s/%s.foliage' % (FOLDER, key), density=density, **forest_clusters(FOREST_COVER)))
    return [banded for rule in rules for banded in by_forest_band(rule)]


def forest_rules(layers):
    """Generated: the groves' trees, saplings, dead wood and bushes."""
    rules = []
    for layer in FOREST_LAYERS:
        base = {'mode': 'generated', 'layer': layers[layer], 'slope': FOREST_SLOPE, 'height': [0.6, TREE_LINE]}
        for name in CONIFERS:
            rules.append(dict(base, type=type_key(name), density=CONIFER_DENSITY, **forest_clusters(FOREST_COVER)))
        for key, density, cover in FOREST_FLOOR:
            rules.append(dict(base, type='%s/%s.foliage' % (FOLDER, key), density=density, **forest_clusters(cover)))
    return [banded for rule in rules for banded in by_forest_band(rule)]


def far_forest_rules(layers):
    """Generated on the far range: its conifers over the canopy layer."""
    return [{'type': type_key(name), 'mode': 'generated', 'layer': layers['Conifer Canopy'],
             'density': FAR_CONIFER_DENSITY, 'slope': FAR_FOREST_SLOPE, 'height': FAR_FOREST_HEIGHT,
             'cluster_size': 0.0, 'cluster_cover': 1.0, 'seed': FAR_FOREST_SEED} for name in CONIFERS]


def stone_rules(layers):
    rules = []
    for key, layer, density in STONES:
        rules.append({'type': '%s/%s.foliage' % (FOLDER, key), 'mode': 'around_camera', 'layer': layers[layer],
                      'density': density, 'slope': [0.0, 50.0], 'height': [0.0, 5000.0],
                      'cluster_size': STONE_CLUSTER, 'cluster_cover': 0.55, 'seed': STONE_SEED})
    for key, layer, density in GROUND_SHRUBS:
        rules.append({'type': '%s/%s.foliage' % (FOLDER, key), 'mode': 'around_camera', 'layer': layers[layer],
                      'density': density, 'slope': [0.0, 40.0], 'height': ABOVE_LAKE,
                      'cluster_size': 18.0, 'cluster_cover': 0.4, 'seed': GROUND_SHRUB_SEED})
    return rules


def lakeside_rules(layers):
    return [{'type': type_key('tree_small_02'), 'mode': 'generated', 'layer': layers[layer], 'density': density,
             'slope': [0.0, 25.0], 'height': height, 'cluster_size': 45.0, 'cluster_cover': 0.35, 'seed': 9}
            for layer, density, height in LAKESIDE_TREES]


def generated_rules(layers):
    return [{'type': type_key(name), 'mode': 'generated', 'layer': layers[layer], 'density': density,
             'slope': slope, 'height': ABOVE_LAKE,
             'cluster_size': cluster, 'cluster_cover': cover, 'seed': seed}
            for name, layer, density, slope, cluster, cover, seed in GENERATED]


def main():
    split_dir = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('--') else None
    if '--no-import' not in sys.argv:
        if split_dir is None:
            raise SystemExit(__doc__)
        import_models(split_dir)
    make_clump_types()
    valley = grow(TERRAIN, lambda layers: (around_camera_rules(layers) + forest_ground_rules(layers) + stone_rules(layers) +
                                           generated_rules(layers) + forest_rules(layers) + lakeside_rules(layers)), True)
    # The far range's trees cast shadows though its ground casts none: an impostor's crown shades its own far side
    # only through the shadow map, and without it every tree out there stands in full sun.
    far = grow(FAR_TERRAIN, far_forest_rules, True)
    lib.call('scene_save', {})
    print('valley: %d rules, %s generated plants; far range: %d rules, %s generated plants' % (valley + far))


def grow(name, make_rules, casts_shadows):
    """Gives terrain @p name a Foliage component with the rules @p make_rules makes from its layers and generates
    them. Returns the number of rules and of plants generated."""
    found = [e for e in lib.call('scene_find_entities', {'component': 'Terrain'}).get('entities', []) if e['name'] == name]
    if not found:
        raise SystemExit('No terrain called %s.' % name)
    terrain = found[0]['id']
    try:
        lib.call('scene_add_components_batch', {'items': [{'entity_id': terrain, 'component': 'Foliage'}]})
    except RuntimeError as error:
        if 'already has' not in str(error):
            raise
    rules = make_rules(get_layer_indices(terrain))
    lib.set_properties([{'entity_id': terrain, 'component': 'Foliage', 'properties': {'placement_rules': rules,
                                                                                     'casts_shadows': casts_shadows}}])
    placed = lib.call('foliage_generate', {'entity_id': terrain}, timeout=900)
    return len(rules), placed.get('placed')


if __name__ == '__main__':
    main()
