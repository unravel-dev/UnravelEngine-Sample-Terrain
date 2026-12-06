"""Builds the valley's terrain: its layers' import settings, its material, and the "Valley" entity with the heightmap
and the paint modifiers that dev/terrain/gen_terrain.py made.

    python terrain.py
"""
import lib
import water

LAYERS = 'app:/data/Terrain/Layers/'
SHAPE = 'app:/data/Terrain/Shape/'
MATERIAL = 'app:/data/Terrain/Valley Ground.mat'

# Name, metres a repeat, roughness, normal strength.
# Per layer: name, metres a repeat, roughness, normal strength, rotation (degrees), break up tiling, metres a repeat far
# away (0: the same) and where that has taken over (metres from the camera). The rotations differ so the layers' repeats
# never line up; the wide ground and rock layers break their repeats up and grow them far away, where a small repeat
# would show as a pattern. Rock grows most: the mountains are seen from kilometres away.
LAYER_LOOKS = [
    ('Meadow', 4.0, 0.92, 1.0, 0.0, True, 14.0, 160.0),
    ('Alpine Grass', 6.0, 0.9, 1.0, 35.0, True, 18.0, 160.0),
    ('Grassy Rock', 8.0, 0.85, 1.1, 70.0, True, 48.0, 240.0),
    ('Dirt', 2.5, 0.9, 1.0, 15.0, False, 8.0, 160.0),
    ('Gravel', 2.5, 0.88, 1.2, 50.0, False, 8.0, 160.0),
    ('Shore Sand', 3.0, 0.8, 0.9, 25.0, False, 0.0, 160.0),
    ('Scree', 8.0, 0.85, 1.2, 80.0, True, 48.0, 240.0),
    ('Cliff', 16.0, 0.8, 1.3, 0.0, True, 112.0, 400.0),
    ('Snow', 10.0, 0.55, 0.8, 40.0, False, 40.0, 240.0),
    # Painted by forest_paint.py under the generated forests, not by the generator.
    ('Forest Floor', 3.0, 0.92, 1.0, 60.0, True, 10.0, 160.0),
    # The far range's forests seen from above (make_canopy.py), too far away for trees.
    ('Conifer Canopy', 40.0, 0.95, 1.4, 20.0, True, 0.0, 400.0),
]
# The Scree and Cliff layers' places in LAYER_LOOKS.
SCREE_LAYER = 6
CLIFF_LAYER = 7
# The macro tint (gen_terrain.py): one colour over the far range's square that the material multiplies the layers by.
MACRO_TINT = SHAPE + 'Macro_Tint.png'
# How deep under the lake's surface the bed still shows caustics, in metres.
CAUSTICS_DEEPEST = 8.0
# The Shore Sand layer's place in LAYER_LOOKS, and how far above the lake its sand is wet, in metres.
SHORE_LAYER = 5
WET_BAND = 2.0


def file_name(name):
    return name.replace(' ', '_')


def layer_index(name):
    """@p name's place in the terrains' Layers (LAYER_LOOKS)."""
    return [look[0] for look in LAYER_LOOKS].index(name)


def layer_list():
    """The terrains' layers, as the Terrain component's layers property takes them."""
    return [{'name': name, 'albedo': LAYERS + file_name(name) + '_albedo.png', 'normal': LAYERS + file_name(name) + '_normal.png',
             'size': repeat, 'roughness': roughness, 'normal_strength': strength, 'rotation': rotation,
             'break_up_tiling': break_up, 'far_size': far_size, 'far_distance': far_distance}
            for name, repeat, roughness, strength, rotation, break_up, far_size, far_distance in LAYER_LOOKS]


def set_layer_imports():
    items = []
    for name, *_ in LAYER_LOOKS:
        items.append({'key': LAYERS + file_name(name) + '_albedo.png', 'settings': {'colorspace': 'srgb'}})
        items.append({'key': LAYERS + file_name(name) + '_normal.png',
                      'settings': {'type': 'normal_map', 'colorspace': 'linear', 'normal_y': 'up'}})
    # The macro tint holds factors (half of them), not colours: read as stored.
    items.append({'key': MACRO_TINT, 'settings': {'colorspace': 'linear'}})
    lib.call('assets_set_import_settings_batch', {'items': items, 'wait_ms': 60000})


def make_material(info):
    """Terrain Layers, its colour varied by two noises in world space: broad patches tens of metres across and finer
    ones a few metres across, so the layers' repeats do not show at a distance. Over them the macro tint
    (gen_terrain.py) colours the land as a whole: one mountain's rock greyer or warmer than the next, dark streaks
    down the gullies, grass drier on the sunny high slopes and lusher on the shaded low ones. Where cliffs and screes
    are painted, dark streaks run down the faces. Where the Shore Sand layer is painted
    (Terrain Layer Weight) in a band just above the lake, the sand is wet: darker and glossier, as is all ground under
    the water, where the light the lake's ripples focus plays over the bed (caustics, water.py)."""
    lake = float(info['lake_level'])
    waterline = lake + WET_BAND
    far_origin = info['far']['origin']
    far_size = float(info['far']['size_m'])
    graph = {'nodes': [
        {'id': 'output', 'type': 'surface_output', 'inputs': [{'pin': 'material_attributes', 'link': 'surface'}]},
        {'id': 'ground', 'type': 'terrain_layers', 'inputs': [{'pin': 'height_blend', 'value': [0.25]}]},
        {'id': 'channels', 'type': 'break_material_attributes', 'inputs': [{'pin': 'attributes', 'link': 'ground'}]},
        {'id': 'position', 'type': 'world_position'},
        {'id': 'plane', 'type': 'swizzle', 'inputs': [{'pin': 'in', 'link': 'position'}], 'settings': [{'name': 'mask', 'value': 'xz'}]},
        {'id': 'broad', 'type': 'noise', 'inputs': [{'pin': 'uv', 'link': 'plane'}, {'pin': 'scale', 'value': [0.018]},
                                                    {'pin': 'octaves', 'value': [3]}], 'settings': [{'name': 'type', 'value': 'simplex'}]},
        {'id': 'fine', 'type': 'noise', 'inputs': [{'pin': 'uv', 'link': 'plane'}, {'pin': 'scale', 'value': [0.21]},
                                                   {'pin': 'octaves', 'value': [2]}], 'settings': [{'name': 'type', 'value': 'simplex'}]},
        {'id': 'dull', 'type': 'vector3', 'inputs': [{'pin': 'value', 'value': [0.8, 0.83, 0.78]}]},
        {'id': 'bright', 'type': 'vector3', 'inputs': [{'pin': 'value', 'value': [1.12, 1.1, 1.06]}]},
        {'id': 'broad_tint', 'type': 'lerp', 'inputs': [{'pin': 'a', 'link': 'dull'}, {'pin': 'b', 'link': 'bright'}, {'pin': 'alpha', 'link': 'broad'}]},
        {'id': 'fine_tint', 'type': 'lerp', 'inputs': [{'pin': 'a', 'value': [0.9]}, {'pin': 'b', 'value': [1.08]}, {'pin': 'alpha', 'link': 'fine'}]},
        {'id': 'ground_tint', 'type': 'multiply', 'inputs': [{'pin': 'a', 'link': 'broad_tint'}, {'pin': 'b', 'link': 'fine_tint'}]},
        # The macro tint over the far range's square, its rows from the north edge.
        {'id': 'macro_x', 'type': 'subtract', 'inputs': [{'pin': 'a', 'link': 'pos_x'}, {'pin': 'b', 'value': [far_origin[0]]}]},
        {'id': 'macro_z', 'type': 'subtract', 'inputs': [{'pin': 'a', 'value': [far_origin[1] + far_size]}, {'pin': 'b', 'link': 'pos_z'}]},
        {'id': 'macro_metres', 'type': 'append', 'inputs': [{'pin': 'a', 'link': 'macro_x'}, {'pin': 'b', 'link': 'macro_z'}]},
        {'id': 'macro_uv', 'type': 'multiply', 'inputs': [{'pin': 'a', 'link': 'macro_metres'}, {'pin': 'b', 'value': [1.0 / far_size]}]},
        {'id': 'macro', 'type': 'texture_sample', 'texture_key': MACRO_TINT, 'inputs': [{'pin': 'uv', 'link': 'macro_uv'}],
         'settings': [{'name': 'address', 'value': 'clamp'}]},
        {'id': 'macro_tint', 'type': 'multiply', 'inputs': [{'pin': 'a', 'link': 'macro.rgb'}, {'pin': 'b', 'value': [2.0]}]},
        {'id': 'land_tint', 'type': 'multiply', 'inputs': [{'pin': 'a', 'link': 'ground_tint'}, {'pin': 'b', 'link': 'macro_tint'}]},
        # Rock: the cliffs, and half the screes.
        {'id': 'cliff_weight', 'type': 'terrain_layer_weight', 'inputs': [{'pin': 'layer', 'value': [float(CLIFF_LAYER)]}]},
        {'id': 'scree_weight', 'type': 'terrain_layer_weight', 'inputs': [{'pin': 'layer', 'value': [float(SCREE_LAYER)]}]},
        {'id': 'scree_part', 'type': 'multiply', 'inputs': [{'pin': 'a', 'link': 'scree_weight'}, {'pin': 'b', 'value': [0.5]}]},
        {'id': 'rock_sum', 'type': 'add', 'inputs': [{'pin': 'a', 'link': 'cliff_weight'}, {'pin': 'b', 'link': 'scree_part'}]},
        {'id': 'rock', 'type': 'saturate', 'inputs': [{'pin': 'in', 'link': 'rock_sum'}]},
        # Streaks: noise stretched down the height, dark where water runs down the faces.
        {'id': 'pos_x', 'type': 'swizzle', 'inputs': [{'pin': 'in', 'link': 'position'}], 'settings': [{'name': 'mask', 'value': 'x'}]},
        {'id': 'pos_z', 'type': 'swizzle', 'inputs': [{'pin': 'in', 'link': 'position'}], 'settings': [{'name': 'mask', 'value': 'z'}]},
        {'id': 'across', 'type': 'add', 'inputs': [{'pin': 'a', 'link': 'pos_x'}, {'pin': 'b', 'link': 'pos_z'}]},
        {'id': 'across_scaled', 'type': 'multiply', 'inputs': [{'pin': 'a', 'link': 'across'}, {'pin': 'b', 'value': [0.05]}]},
        {'id': 'down_scaled', 'type': 'multiply', 'inputs': [{'pin': 'a', 'link': 'height'}, {'pin': 'b', 'value': [0.005]}]},
        {'id': 'streak_uv', 'type': 'append', 'inputs': [{'pin': 'a', 'link': 'across_scaled'}, {'pin': 'b', 'link': 'down_scaled'}]},
        {'id': 'streak_noise', 'type': 'noise', 'inputs': [{'pin': 'uv', 'link': 'streak_uv'}, {'pin': 'scale', 'value': [1.0]},
                                                           {'pin': 'octaves', 'value': [3]}], 'settings': [{'name': 'type', 'value': 'simplex'}]},
        {'id': 'streak_shape', 'type': 'smoothstep', 'inputs': [{'pin': 'min', 'value': [0.3]}, {'pin': 'max', 'value': [0.7]}, {'pin': 'in', 'link': 'streak_noise'}]},
        {'id': 'streaks', 'type': 'lerp', 'inputs': [{'pin': 'a', 'value': [0.78]}, {'pin': 'b', 'value': [1.0]}, {'pin': 'alpha', 'link': 'streak_shape'}]},
        {'id': 'rock_tint', 'type': 'lerp', 'inputs': [{'pin': 'a', 'value': [1.0]}, {'pin': 'b', 'link': 'streaks'}, {'pin': 'alpha', 'link': 'rock'}]},
        {'id': 'tint', 'type': 'multiply', 'inputs': [{'pin': 'a', 'link': 'land_tint'}, {'pin': 'b', 'link': 'rock_tint'}]},
        {'id': 'dry_color', 'type': 'multiply', 'inputs': [{'pin': 'a', 'link': 'channels.base_color'}, {'pin': 'b', 'link': 'tint'}]},
        {'id': 'shore', 'type': 'terrain_layer_weight', 'inputs': [{'pin': 'layer', 'value': [float(SHORE_LAYER)]}]},
        {'id': 'height', 'type': 'swizzle', 'inputs': [{'pin': 'in', 'link': 'position'}], 'settings': [{'name': 'mask', 'value': 'y'}]},
        {'id': 'below', 'type': 'subtract', 'inputs': [{'pin': 'a', 'value': [waterline]}, {'pin': 'b', 'link': 'height'}]},
        {'id': 'band', 'type': 'divide', 'inputs': [{'pin': 'a', 'link': 'below'}, {'pin': 'b', 'value': [WET_BAND]}]},
        {'id': 'band_clamped', 'type': 'saturate', 'inputs': [{'pin': 'in', 'link': 'band'}]},
        {'id': 'wet_sand', 'type': 'multiply', 'inputs': [{'pin': 'a', 'link': 'shore'}, {'pin': 'b', 'link': 'band_clamped'}]},
        # Under the surface every layer is wet.
        {'id': 'depth', 'type': 'subtract', 'inputs': [{'pin': 'a', 'value': [lake]}, {'pin': 'b', 'link': 'height'}]},
        {'id': 'submerged', 'type': 'smoothstep', 'inputs': [{'pin': 'min', 'value': [0.0]}, {'pin': 'max', 'value': [0.3]}, {'pin': 'in', 'link': 'depth'}]},
        {'id': 'wet', 'type': 'maximum', 'inputs': [{'pin': 'a', 'link': 'wet_sand'}, {'pin': 'b', 'link': 'submerged'}]},
        {'id': 'wet_color', 'type': 'multiply', 'inputs': [{'pin': 'a', 'link': 'dry_color'}, {'pin': 'b', 'value': [0.5]}]},
        {'id': 'wet_or_dry', 'type': 'lerp', 'inputs': [{'pin': 'a', 'link': 'dry_color'}, {'pin': 'b', 'link': 'wet_color'}, {'pin': 'alpha', 'link': 'wet'}]},
        # Caustics: Ripple Size, Focus and Dispersion, the ripples' clock, and the light they bring the bed, strongest
        # a metre or two down and gone by CAUSTICS_DEEPEST (deeper, the lines blur together).
        {'id': 'ripple_shape', 'type': 'vector3', 'inputs': [{'pin': 'value', 'value': [1.0, 0.45, 2.0]}]},
        {'id': 'ripple_clock', 'type': 'multiply', 'inputs': [{'pin': 'a', 'link': 'clock'}, {'pin': 'b', 'value': [0.5]}]},
        {'id': 'clock', 'type': 'time'},
        {'id': 'caustics', 'type': 'custom', 'inputs': [{'pin': 'a', 'link': 'plane'}, {'pin': 'b', 'link': 'ripple_shape'},
                                                        {'pin': 'c', 'link': 'ripple_clock'}, {'pin': 'd', 'link': 'depth'}],
         'settings': [{'name': 'output', 'value': 'vec3'}, {'name': 'name', 'value': 'Caustics'},
                      {'name': 'code', 'value': water.caustics_code()}]},
        {'id': 'caustics_in', 'type': 'smoothstep', 'inputs': [{'pin': 'min', 'value': [0.05]}, {'pin': 'max', 'value': [0.6]}, {'pin': 'in', 'link': 'depth'}]},
        {'id': 'caustics_fading', 'type': 'smoothstep', 'inputs': [{'pin': 'min', 'value': [2.5]}, {'pin': 'max', 'value': [CAUSTICS_DEEPEST]}, {'pin': 'in', 'link': 'depth'}]},
        {'id': 'caustics_out', 'type': 'one_minus', 'inputs': [{'pin': 'in', 'link': 'caustics_fading'}]},
        {'id': 'caustics_reach', 'type': 'multiply', 'inputs': [{'pin': 'a', 'link': 'caustics_in'}, {'pin': 'b', 'link': 'caustics_out'}]},
        {'id': 'caustics_share', 'type': 'multiply', 'inputs': [{'pin': 'a', 'link': 'caustics_reach'}, {'pin': 'b', 'value': [0.85]}]},
        {'id': 'bed_light', 'type': 'lerp', 'inputs': [{'pin': 'a', 'value': [1.0]}, {'pin': 'b', 'link': 'caustics'}, {'pin': 'alpha', 'link': 'caustics_share'}]},
        {'id': 'color', 'type': 'multiply', 'inputs': [{'pin': 'a', 'link': 'wet_or_dry'}, {'pin': 'b', 'link': 'bed_light'}]},
        {'id': 'roughness', 'type': 'lerp', 'inputs': [{'pin': 'a', 'link': 'channels.roughness'}, {'pin': 'b', 'value': [0.45]}, {'pin': 'alpha', 'link': 'wet'}]},
        {'id': 'surface', 'type': 'make_material_attributes', 'inputs': [
            {'pin': 'base_color', 'link': 'color'}, {'pin': 'metallic', 'link': 'channels.metallic'},
            {'pin': 'roughness', 'link': 'roughness'}, {'pin': 'normal', 'link': 'channels.normal'},
            {'pin': 'ambient_occlusion', 'link': 'channels.ambient_occlusion'}]},
    ]}
    result = lib.call('material_graph_set', {'key': MATERIAL, 'graph': graph, 'create': True})
    if isinstance(result, dict) and result.get('compile', {}).get('diagnostics'):
        print('  material:', str(result['compile']['diagnostics'])[:800])


def make_terrain(info):
    lib.delete_named('Valley')
    size = info['size_m']
    # An entity with a Terrain component (kind "terrain" would bring the editor's starter layers into the project): its
    # first sample at the world origin, so the valley spans 0 to 2048 m on X and Z.
    created = lib.call('scene_create_batch', {'items': [{'kind': 'empty', 'name': 'Valley', 'position': [0.0, 0.0, 0.0]}]})['created'][0]['id']
    lib.call('scene_add_components_batch', {'items': [{'entity_id': created, 'component': 'Terrain'}]})
    layers = layer_list()
    lib.set_properties([{'entity_id': created, 'component': 'Terrain', 'properties': {
        'layout': {'sample_spacing': info['spacing'], 'tile_quads': 256, 'tiles_x': 8, 'tiles_z': 8,
                   'height_min': info['height_min'], 'height_max': info['height_max']},
        'material': MATERIAL,
        'layers': layers,
        'patch_quads': 32,
        'detail_distance': 48.0,
    }}])
    # The modifiers: the generated heights, then each layer painted over the ones before (gen_terrain.py's order).
    centre = [size * 0.5, 0.0, size * 0.5]
    items = [{'kind': 'empty', 'name': 'Heights', 'parent_id': created, 'position': centre}]
    for name in info['layers'][1:]:
        items.append({'kind': 'empty', 'name': 'Paint ' + name, 'parent_id': created, 'position': centre})
    modifiers = lib.call('scene_create_batch', {'items': items})['created']
    lib.call('scene_set_transforms_batch', {'items': [{'entity_id': m['id'], 'space': 'world', 'position': centre} for m in modifiers]})
    add = [{'entity_id': modifiers[0]['id'], 'component': 'Terrain Heightmap'}]
    add += [{'entity_id': m['id'], 'component': 'Terrain Paint'} for m in modifiers[1:]]
    lib.call('scene_add_components_batch', {'items': add})
    props = [{'entity_id': modifiers[0]['id'], 'component': 'Terrain Heightmap', 'properties': {
        'heightmap': SHAPE + 'Heights.png', 'size': [size, size],
        'height_offset': info['height_min'], 'height_scale': info['height_max'] - info['height_min'],
        'blend': 'replace', 'falloff': 0.0, 'modifier': {'order': 0.0}}}]
    for index, name in enumerate(info['layers'][1:]):
        props.append({'entity_id': modifiers[index + 1]['id'], 'component': 'Terrain Paint', 'properties': {
            'layer': layer_index(name), 'weight_map': SHAPE + 'Paint_' + file_name(name) + '.png',
            'size': [size, size], 'strength': 1.0, 'falloff': 0.0,
            'modifier': {'order': 100.0 + index}}})
    lib.set_properties(props)
    return created


def make_far_range(info):
    """The ranges around the valley out to the horizon: a coarse terrain 8 km across with a hole where the valley's
    detailed ground lies, without collision. Its peaks shadow the valley through the terrain sun shadow map."""
    far = info['far']
    lib.delete_named('Far Range')
    origin = [far['origin'][0], 0.0, far['origin'][1]]
    created = lib.call('scene_create_batch', {'items': [{'kind': 'empty', 'name': 'Far Range', 'position': origin}]})['created'][0]['id']
    lib.call('scene_add_components_batch', {'items': [{'entity_id': created, 'component': 'Terrain'}]})
    quads = int(round(far['size_m'] / far['spacing']))
    layers = layer_list()
    lib.set_properties([{'entity_id': created, 'component': 'Terrain', 'properties': {
        'layout': {'sample_spacing': far['spacing'], 'tile_quads': quads // 4, 'tiles_x': 4, 'tiles_z': 4,
                   'height_min': far['height_min'], 'height_max': far['height_max']},
        'material': MATERIAL,
        'layers': layers,
        'patch_quads': 32,
        'detail_distance': 400.0,
        'casts_shadows': True,
        'collision': False,
    }}])
    centre = [far['origin'][0] + far['size_m'] * 0.5, 0.0, far['origin'][1] + far['size_m'] * 0.5]
    valley_centre = [info['size_m'] * 0.5, 0.0, info['size_m'] * 0.5]
    items = [{'kind': 'empty', 'name': 'Far Heights', 'parent_id': created, 'position': centre},
             {'kind': 'empty', 'name': 'Valley Hole', 'parent_id': created, 'position': valley_centre}]
    for name in far['layers']:
        items.append({'kind': 'empty', 'name': 'Far Paint ' + name, 'parent_id': created, 'position': centre})
    modifiers = lib.call('scene_create_batch', {'items': items})['created']
    lib.call('scene_set_transforms_batch', {'items': [{'entity_id': m['id'], 'space': 'world', 'position': it['position']}
                                                      for m, it in zip(modifiers, items)]})
    add = [{'entity_id': modifiers[0]['id'], 'component': 'Terrain Heightmap'},
           {'entity_id': modifiers[1]['id'], 'component': 'Terrain Hole'}]
    add += [{'entity_id': m['id'], 'component': 'Terrain Paint'} for m in modifiers[2:]]
    lib.call('scene_add_components_batch', {'items': add})
    # The hole leaves the far range one cell under the valley's edge all round.
    inset = info['size_m'] - 2.0 * far['spacing']
    props = [{'entity_id': modifiers[0]['id'], 'component': 'Terrain Heightmap', 'properties': {
                 'heightmap': SHAPE + 'Far_Heights.png', 'size': [far['size_m'], far['size_m']],
                 'height_offset': far['height_min'], 'height_scale': far['height_max'] - far['height_min'],
                 'blend': 'replace', 'falloff': 0.0, 'modifier': {'order': 0.0}}},
             {'entity_id': modifiers[1]['id'], 'component': 'Terrain Hole', 'properties': {
                 'size': [inset, inset], 'modifier': {'order': 50.0}}}]
    for index, name in enumerate(far['layers']):
        props.append({'entity_id': modifiers[index + 2]['id'], 'component': 'Terrain Paint', 'properties': {
            'layer': layer_index(name), 'weight_map': SHAPE + 'Far_Paint_' + file_name(name) + '.png',
            'size': [far['size_m'], far['size_m']], 'strength': 1.0, 'falloff': 0.0, 'modifier': {'order': 100.0 + index}}})
    lib.set_properties(props)
    return created


def main():
    import sys
    info = lib.terrain_info()
    if 'material' in sys.argv:
        make_material(info)
        return
    if 'layers' in sys.argv:
        # The layers' looks alone, on both terrains as they stand.
        layers = layer_list()
        lib.set_properties([{'entity_id': lib.find(name)[0], 'component': 'Terrain', 'properties': {'layers': layers}}
                            for name in ('Valley', 'Far Range')])
        return
    set_layer_imports()
    make_material(info)
    if 'far' not in sys.argv:
        print('terrain', make_terrain(info))
    print('far range', make_far_range(info))


if __name__ == '__main__':
    main()
