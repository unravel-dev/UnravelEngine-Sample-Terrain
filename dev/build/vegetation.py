"""Imports the valley's trees, shrubs and rocks (CC0 Poly Haven models; the trees reduced for games) and places them
where dev/terrain/gen_terrain.py put them, as instances of one Foliage component under a "Vegetation" root.

    python vegetation.py <drive_downloads_dir> [--no-import] [--subset] [--entities]

<drive_downloads_dir> holds trees_out (the reduced trees and shrubs) and polyhaven/models (the rocks).
--subset places the 2600 trees, 1500 shrubs and 600 rocks the valley placed as entities before it had foliage;
by default every plant the generator made is placed (6307 trees, 3000 shrubs, 900 rocks).
--entities places the subset as one Model entity each, as the valley did before (for comparisons).
"""
import json
import math
import os
import random
import sys

import numpy as np

import lib

FOLDER = 'app:/data/Vegetation'
TREES = ['fir_tree_01_a', 'fir_tree_01_b', 'fir_tree_01_c', 'pine_tree_01_a', 'pine_tree_01_b', 'pine_tree_01_c']
SHRUBS = ['shrub_01_a', 'shrub_01_c', 'shrub_01_e', 'shrub_01_g']
ROCKS = [('boulder_01', 'boulder_01_2k.gltf'), ('rock_07', 'rock_07_2k.gltf'), ('rock_moss_set_01', 'rock_moss_set_01_2k.gltf')]
# What the valley kept of the generator's plants while they were entities: --subset and --entities place these.
KEEP = {'trees': 2600, 'shrubs': 1500, 'rocks': 600}
# The share of the view's height each kind must cover to be drawn (Cull Screen Size): a 20 m tree goes at about
# 7.5 km, an impostor a few pixels high, so the far range's forests reach its edge; a shrub at about 300 m, a stone at
# 100 to 400 m by its size.
CULL = {'tree': 0.0025, 'shrub': 0.008, 'rock': 0.008}
# The Base Color of each conifer's needle material (sRGB, as its colour picker shows it), which multiplies its needle
# texture. The fir's texture is a light yellow olive and the pine's mostly brown twig; real spruce, fir and pine read
# as dark blue-green, the darkest ground in the reference photos.
NEEDLE_TINT = {'fir_tree_01': [0.68, 0.82, 0.95], 'pine_tree_01': [0.93, 1.0, 0.91]}
# How each rock sits on its ground, its type's Align To Normal, Sink and Base Radius (metres at a scale of 1): the
# boulder leans a little with the slope and sinks as far as the ground falls under its base, the cluster of stones
# lies along the slope. Painted rocks are fitted the same way (fit_rock).
ROCK_FIT = {'boulder_01': (0.3, 0.08, 0.7), 'rock_07': (0.5, 0.02, 0.1), 'rock_moss_set_01': (1.0, 0.15, 3.0)}
# Degrees a painted rock tips at random beside its slope.
ROCK_TIP = 8.0
# The largest scale a painted rock takes: the cluster of stones is about 8 m across at 1, and a rigid cluster much
# larger would bridge the gullies and ridges under it.
ROCK_MAX_SCALE = {'rock_moss_set_01': 1.2}
SEED = 11
# Instances sent per foliage_paint call.
BATCH = 2000


def model_key(folder, file_name):
    return '%s/%s/%s' % (FOLDER, folder, file_name)


def import_models(downloads):
    sources = [os.path.join(downloads, 'trees_out', name) for name in TREES + SHRUBS]
    sources += [os.path.join(downloads, 'polyhaven', 'models', name) for name, _ in ROCKS]
    for source in sources:
        if not os.path.isdir(source):
            raise SystemExit('Missing %s.' % source)
    lib.call('assets_import_batch', {'paths': [s.replace('\\', '/') for s in sources], 'folder': FOLDER, 'wait_ms': 15000})


def pick(items, count, rng):
    """An even sample of @p count of @p items."""
    if len(items) <= count:
        return items
    return rng.sample(items, count)


def tree(plant, rng):
    name = TREES[plant['variant'] % len(TREES)]
    scale = plant['scale'] * rng.uniform(0.85, 1.2)
    return {'kind': 'tree', 'model': name, 'file': name + '.gltf', 'position': [plant['x'], plant['y'] - 0.3, plant['z']],
            'rotation_euler': [0.0, plant['yaw'], 0.0], 'scale': scale}


def shrub(plant, rng):
    name = SHRUBS[plant['variant'] % len(SHRUBS)]
    scale = plant['scale'] * rng.uniform(0.7, 1.3)
    return {'kind': 'shrub', 'model': name, 'file': name + '.gltf', 'position': [plant['x'], plant['y'] - 0.1, plant['z']],
            'rotation_euler': [0.0, plant['yaw'], 0.0], 'scale': scale}


class Ground:
    """The valley's heights (data/Terrain/Shape/Heights.png, terrain.json's range), read between the samples."""

    def __init__(self):
        from PIL import Image
        info = lib.terrain_info()
        shape = os.path.join(lib.ROOT, 'data', 'Terrain', 'Shape', 'Heights.png')
        values = np.array(Image.open(shape), dtype=np.float64) / 65535.0
        self.heights = info['height_min'] + values * (info['height_max'] - info['height_min'])
        self.spacing = info['spacing']

    def height(self, x, z):
        n = self.heights.shape[0]
        gx = min(max(x / self.spacing, 0.0), n - 1.001)
        gz = min(max((n - 1) - z / self.spacing, 0.0), n - 1.001)
        ix, iz = int(gx), int(gz)
        fx, fz = gx - ix, gz - iz
        h = self.heights
        top = h[iz, ix] * (1 - fx) + h[iz, ix + 1] * fx
        bottom = h[iz + 1, ix] * (1 - fx) + h[iz + 1, ix + 1] * fx
        return top * (1 - fz) + bottom * fz

    def normal(self, x, z):
        d = self.spacing
        nx = self.height(x - d, z) - self.height(x + d, z)
        nz = self.height(x, z - d) - self.height(x, z + d)
        return normalize([nx, 2.0 * d, nz])


GROUND = None


def normalize(v):
    length = math.sqrt(sum(c * c for c in v)) or 1.0
    return [c / length for c in v]


def fit_rock(x, z, size, align, sink, radius, tip):
    """Where a rock of @p size goes at (x, z) and its up axis: leaning @p align of the way to the ground's normal
    (and @p tip, a small tilt, further), set into the ground as the engine sets a plant (get_foliage_sink): by its
    sink, and as far as the ground falls under its base's rim of @p radius, both at a scale of 1. None where the ground
    under the base is too uneven for it (a sharp ridge), as the engine finds no place there."""
    global GROUND
    if GROUND is None:
        GROUND = Ground()
    ground = [x, GROUND.height(x, z), z]
    normal = GROUND.normal(x, z)
    up = normalize([align * normal[0] + tip[0], (1.0 - align) + align * normal[1], align * normal[2] + tip[1]])
    cosine = max(sum(u * n for u, n in zip(up, normal)), math.cos(math.radians(75.0)))
    rim = radius * size
    most = rim * math.tan(math.radians(75.0))
    slope_fall = min(rim * math.sqrt(max(1.0 - cosine * cosine, 0.0)) / cosine, most)
    fall = slope_fall
    # Two directions square to the up axis, round the base's rim, and straight downhill.
    across = [0.0, 1.0, 0.0] if abs(up[1]) < 0.99 else [1.0, 0.0, 0.0]
    first = normalize([up[1] * across[2] - up[2] * across[1], up[2] * across[0] - up[0] * across[2], up[0] * across[1] - up[1] * across[0]])
    second = [up[1] * first[2] - up[2] * first[1], up[2] * first[0] - up[0] * first[2], up[0] * first[1] - up[1] * first[0]]
    along = sum(n * u for n, u in zip(normal, up))
    downhill = [n - u * along for n, u in zip(normal, up)]
    directions = [normalize(downhill)] if sum(c * c for c in downhill) > 1e-8 else []
    directions += [[first[i] * math.cos(a) + second[i] * math.sin(a) for i in range(3)]
                   for a in (k * math.pi / 4.0 for k in range(8))]
    rise = max(up[1], math.cos(math.radians(75.0)))
    # Settled in rounds, the rim read where the sunk base lies (it moves downhill as it sinks along a leaning axis).
    extra = 0.0
    settled = rim <= 0.0
    for _ in range(4):
        if settled:
            break
        base = [ground[i] - up[i] * fall for i in range(3)]
        above = 0.0
        for d in directions:
            point = [base[i] + d[i] * rim for i in range(3)]
            above = max(above, (point[1] - GROUND.height(point[0], point[2])) / rise)
        extra += above
        if extra > 0.5 * rim:
            return None
        fall = min(slope_fall + extra, most)
        settled = above <= 0.01 * rim or fall >= most
    if not settled:
        return None
    depth = sink * size + fall
    return [ground[i] - up[i] * depth for i in range(3)], up


def rock(plant, rng):
    folder, file_name = ROCKS[plant['variant'] % len(ROCKS)]
    # Mostly small stones, a few large boulders, lying on their slopes.
    size = min(0.6 + 2.4 * rng.random() ** 3, ROCK_MAX_SCALE.get(folder, 3.0))
    tip = [math.sin(math.radians(rng.uniform(-ROCK_TIP, ROCK_TIP))), math.sin(math.radians(rng.uniform(-ROCK_TIP, ROCK_TIP)))]
    align, sink, radius = ROCK_FIT[folder]
    fitted = fit_rock(plant['x'], plant['z'], size, align, sink, radius, tip)
    if fitted is None:
        return None
    position, up = fitted
    pitch = math.degrees(math.asin(max(-1.0, min(1.0, up[2]))))
    roll = -math.degrees(math.asin(max(-1.0, min(1.0, up[0]))))
    return {'kind': 'rock', 'model': folder, 'file': file_name, 'position': position, 'up': up, 'yaw': plant['yaw'],
            'rotation_euler': [pitch, plant['yaw'], roll], 'scale': size}


MAKERS = (('trees', tree), ('shrubs', shrub), ('rocks', rock))


def placements(full):
    """The plants to place. The subset replays the random choices the valley's entities were placed with; the full set
    keeps those plants as they were and draws the others from a second sequence."""
    plants = json.load(open(os.path.join(lib.TERRAIN_OUT, 'plants.json')))
    rng = random.Random(SEED)
    subset = {}
    ordered = []
    for kind, make in MAKERS:
        for plant in pick(plants[kind], KEEP[kind], rng):
            subset[id(plant)] = make(plant, rng)
            ordered.append(subset[id(plant)])
    if not full:
        return [item for item in ordered if item is not None]
    rest = random.Random(SEED + 1)
    made = [subset[id(p)] if id(p) in subset else make(p, rest) for kind, make in MAKERS for p in plants[kind]]
    # A rock finds no place on ground too uneven for its base.
    return [item for item in made if item is not None]


def place_entities(root, items):
    """The valley before foliage: one Model entity per plant, under Trees, Shrubs and Rocks."""
    groups = lib.call('scene_create_batch', {'items': [{'kind': 'empty', 'name': name, 'parent_id': root}
                                                       for name in ('Trees', 'Shrubs', 'Rocks')]})['created']
    group_ids = {g['name']: g['id'] for g in groups}
    group_of_kind = {'tree': 'Trees', 'shrub': 'Shrubs', 'rock': 'Rocks'}
    made = [{'kind': 'mesh', 'name': item['model'], 'asset': model_key(item['model'], item['file']),
             'parent_id': group_ids[group_of_kind[item['kind']]], 'position': item['position'],
             'rotation_euler': item['rotation_euler'], 'scale': [item['scale']] * 3} for item in items]
    created = lib.batched('scene_create_batch', made, size=200)
    culls = [{'entity_id': entity['id'], 'component': 'Model',
              'properties': {'model': {'cull_screen_size': CULL[item['kind']]}}} for entity, item in zip(created, items)]
    lib.batched('scene_set_component_properties_batch', culls, size=200)
    return len(created)


def make_types(items):
    """One Foliage Type per model, beside its glTF, drawn and culled as the entities were: their keys in palette
    order."""
    keys = []
    seen = {}
    for item in items:
        if item['model'] in seen:
            continue
        seen[item['model']] = len(keys)
        keys.append((item['model'], item['file'], item['kind']))
    palette = []
    for model, file_name, kind in keys:
        key = '%s/%s/%s.foliage' % (FOLDER, model, model)
        properties = {'mesh': model_key(model, file_name), 'cull_screen_size': CULL[kind]}
        if model in ROCK_FIT:
            align, sink, radius = ROCK_FIT[model]
            properties.update({'align_to_normal': align, 'sink': sink, 'base_radius': radius})
        try:
            lib.call('assets_create_batch', {'items': [{'type': 'foliage_type', 'path': key[:-len('.foliage')],
                                                        'properties': properties}]})
        except RuntimeError as error:
            if 'Already exists' not in str(error):
                raise
            lib.call('assets_set_properties_batch', {'items': [{'asset': key, 'properties': properties}]})
        palette.append(key)
    return palette, seen


def place_foliage(root, items):
    """The plants as instances of one Foliage component under the root."""
    palette, index_of = make_types(items)
    foliage = lib.call('scene_create_batch', {'items': [{'kind': 'empty', 'name': 'Foliage', 'parent_id': root}]})['created'][0]['id']
    lib.call('scene_add_components_batch', {'items': [{'entity_id': foliage, 'component': 'Foliage'}]})
    lib.call('scene_set_component_properties_batch', {'items': [{'entity_id': foliage, 'component': 'Foliage',
                                                                 'properties': {'types': palette}}]})
    instances = [{'type': index_of[item['model']], 'position': item['position'], 'scale': item['scale'],
                  'up': item['up'], 'yaw_degrees': item['yaw']} if 'up' in item else
                 {'type': index_of[item['model']], 'position': item['position'], 'scale': item['scale'],
                  'rotation_euler': item['rotation_euler']} for item in items]
    placed = 0
    for start in range(0, len(instances), BATCH):
        placed += lib.call('foliage_paint', {'entity_id': foliage, 'instances': instances[start:start + BATCH]})['placed']
    return placed


def tint_needles():
    """Sets the conifers' needle materials' Base Color (NEEDLE_TINT), then bakes their impostors again so the far
    forests match the near ones."""
    items = [{'asset': '%s/%s/%s_[3] %s_twig.mat' % (FOLDER, name, name, name[:-2]),
              'properties': {'base_color': NEEDLE_TINT[name[:-2]] + [1.0]}} for name in TREES]
    lib.call('assets_set_properties_batch', {'items': items})
    lib.call('foliage_bake_impostor', {'types': ['%s/%s/%s.foliage' % (FOLDER, name, name) for name in TREES]})


def main():
    downloads = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('--') else None
    if '--no-import' not in sys.argv:
        if downloads is None:
            raise SystemExit(__doc__)
        import_models(downloads)
    tint_needles()
    entities = '--entities' in sys.argv
    items = placements(full=not entities and '--subset' not in sys.argv)
    root = lib.make_root('Vegetation')
    if entities:
        print('placed %d plants and rocks as entities' % place_entities(root, items))
    else:
        print('placed %d plants and rocks as foliage' % place_foliage(root, items))


if __name__ == '__main__':
    main()
