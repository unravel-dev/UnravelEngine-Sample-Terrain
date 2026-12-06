"""Builds the valley's light, sky, fog, lake and camera on the scene the "medium" preset starts with.

    python scene.py
"""
import lib
import water

WATER = 'app:/data/Materials/Lake Water.mat'
# The lake: its surface is the world's height 0 (gen_terrain.py WORLD_ZERO), a rectangle over its basin in world metres.
# The basin's ground below the surface spans x 1012 to 1339 and z 303 to 513; the rectangle reaches past it under the
# shores.
LAKE_CENTRE = [1176.0, 408.0]
LAKE_SIZE = [370.0, 250.0]
# How much of the light crossing a metre of the lake's water it takes away: the bed fades from sight over about 10 m.
ABSORPTION = 0.22
# The sun: elevation and the yaw it shines from (south-west, so the valley is lit looking north).
SUN_ELEVATION = 34.0
SUN_YAW = 208.0
# The haze: metres over which it dims light to 1/e at the valley floor, the height where it has all but gone, and its
# colour (the share of light it scatters, bluer than white).
FOG_DISTANCE = 9000.0
FOG_TOP = 7000.0
FOG_COLOUR = [0.66, 0.8, 1.0, 1.0]


def first(name):
    ids = lib.find(name)
    if not ids:
        raise SystemExit('The scene has no "%s": start from the medium preset (scene_new_from_preset).' % name)
    return ids[0]


def make_water_material():
    """Clear mountain water: see-through where it is shallow and darker the more of it the view crosses, so it meets the
    shore without an edge; it bends the bed seen through it, reflects the valley (the GI's reflections) and the sky, and
    wind waves from metres down to centimetres move on it, their slopes exact at every distance."""
    graph = {'nodes': [
        {'id': 'output', 'type': 'surface_output', 'inputs': [
            {'pin': 'base_color', 'link': 'body'}, {'pin': 'metallic', 'value': [0.0]},
            {'pin': 'roughness', 'link': 'waves_roughness'}, {'pin': 'normal', 'link': 'waves_normal'},
            {'pin': 'opacity_mask', 'link': 'cover'}, {'pin': 'refraction', 'value': [1.33]}],
         'settings': [{'name': 'blend_mode', 'value': 'translucent'}, {'name': 'preserve_specular', 'value': 'on'},
                      {'name': 'gi_reflections', 'value': 'on'}]},
        # The waves: slope scale, the wind's direction (radians), the calm surface's roughness.
        {'id': 'clock', 'type': 'time'},
        {'id': 'wind', 'type': 'vector3', 'inputs': [{'pin': 'value', 'value': [0.7, 0.6, 0.04]}]},
        {'id': 'waves', 'type': 'custom', 'inputs': [{'pin': 'a', 'link': 'clock'}, {'pin': 'b', 'link': 'wind'}],
         'settings': [{'name': 'output', 'value': 'vec4'}, {'name': 'name', 'value': 'Waves'},
                      {'name': 'code', 'value': water.waves_code()}]},
        {'id': 'waves_normal', 'type': 'swizzle', 'inputs': [{'pin': 'in', 'link': 'waves'}], 'settings': [{'name': 'mask', 'value': 'xyz'}]},
        {'id': 'waves_roughness', 'type': 'swizzle', 'inputs': [{'pin': 'in', 'link': 'waves'}], 'settings': [{'name': 'mask', 'value': 'w'}]},
        # How much water the view crosses: the share of the bed it hides, 1 - e^(-path x absorption).
        {'id': 'behind', 'type': 'scene_texture', 'settings': [{'name': 'source', 'value': 'scene_depth'}]},
        {'id': 'crossing', 'type': 'custom', 'inputs': [{'pin': 'a', 'link': 'behind.r'}],
         'settings': [{'name': 'output', 'value': 'vec2'}, {'name': 'name', 'value': 'Water Path'},
                      {'name': 'code', 'value': water.water_path_code()}]},
        {'id': 'path', 'type': 'swizzle', 'inputs': [{'pin': 'in', 'link': 'crossing'}], 'settings': [{'name': 'mask', 'value': 'x'}]},
        {'id': 'absorbed', 'type': 'multiply', 'inputs': [{'pin': 'a', 'link': 'path'}, {'pin': 'b', 'value': [-ABSORPTION]}]},
        {'id': 'kept', 'type': 'exp', 'inputs': [{'pin': 'in', 'link': 'absorbed'}]},
        {'id': 'cover', 'type': 'one_minus', 'inputs': [{'pin': 'in', 'link': 'kept'}]},
        {'id': 'body', 'type': 'vector3', 'inputs': [{'pin': 'value', 'value': [0.006, 0.028, 0.034]}]},
    ]}
    result = lib.call('material_graph_set', {'key': WATER, 'graph': graph, 'create': True})
    if isinstance(result, dict) and (result.get('compile', {}).get('errors') or result.get('compile', {}).get('warnings')):
        print('  water:', str(result['compile'].get('diagnostics'))[:800])


def make_lake(info):
    lib.delete_named('Lake')
    lake = lib.call('scene_create_batch', {'items': [{'kind': 'primitive', 'primitive': 'plane', 'name': 'Lake',
                                                      'position': [LAKE_CENTRE[0], info['lake_level'], LAKE_CENTRE[1]]}]})['created'][0]['id']
    bounds = lib.call('scene_get_bounds_batch', {'entity_ids': [lake]}).get('bounds') or {}
    low = bounds.get('min', [-0.5, 0.0, -0.5])
    high = bounds.get('max', [0.5, 0.0, 0.5])
    size = [high[0] - low[0], 0.0, high[2] - low[2]]
    print('  plane size', size)
    scale = [LAKE_SIZE[0] / max(size[0], 0.001), 1.0, LAKE_SIZE[1] / max(size[2], 0.001)]
    lib.call('scene_set_transforms_batch', {'items': [{'entity_id': lake, 'scale': scale}]})
    lib.set_properties([{'entity_id': lake, 'component': 'Model', 'properties': {
        'casts_shadow': False, 'static': True, 'model': {'materials': [WATER]}}}])


def light_the_valley():
    sky = first('Sky & Directional Light')
    lib.call('scene_set_transforms_batch', {'items': [{'entity_id': sky, 'rotation_euler': [-(180.0 - SUN_ELEVATION), SUN_YAW, 180.0]}]})
    lib.set_properties([
        {'entity_id': sky, 'component': 'Light', 'properties': {'light': {
            'intensity': 9.0, 'color': [1.0, 0.96, 0.9, 1.0],
            'shadow_params': {'far_plane': 900.0, 'resolution': 'high'},
            'directional_shadow_params': {'splits': 4, 'distribution': 0.9},
            # Contact shadows: the grass, which casts none in the shadow map, still shades the ground it stands on.
            'contact_shadow': {'enabled': True, 'ray_length': 0.3}}}},
        {'entity_id': sky, 'component': 'Skylight', 'properties': {
            # Cloud shadows stay off: with them on, some sun angles leave the whole valley in shadow.
            'turbidity': 2.4, 'cloud_mode': 'volumetric', 'cloud_coverage': 0.32, 'cloud_shadows': False}},
    ])
    volume = first('Volume Global')
    # Aerial perspective: thin haze that fades with height over kilometres, as the air's does, so the far ranges turn
    # paler and bluer the farther they lie while the valley stays clear.
    lib.set_properties([{'entity_id': volume, 'component': 'Fog', 'properties': {'enabled': True, 'settings': {
        'attenuation_distance': FOG_DISTANCE, 'base_height': -14.0, 'maximum_height': FOG_TOP, 'start_distance': 150.0,
        'albedo': FOG_COLOUR, 'sky_affect': 0.5, 'sun_scattering': 1.2, 'ambient_scattering': 1.0}}}])
    # Global illumination: the light the ground bounces, and the reflections the lake traces of the valley.
    lib.set_properties([{'entity_id': volume, 'component': 'Global Illumination', 'properties': {'enabled': True}}])


def place_reflection_probes():
    """The sky's probe over the lake, reaching every terrain: the water reflects the sky through it, and the GI's
    reflection rays that leave the scene take its sky. A second probe over the lake captures the valley around it, for
    the views without the GI's reflections (phones, the browser): the lake mirrors the hills from it."""
    sky = first('Reflection Probe  Global')
    lib.call('scene_set_transforms_batch', {'items': [{'entity_id': sky, 'position': [LAKE_CENTRE[0], 6.0, LAKE_CENTRE[1]]}]})
    lib.set_properties([{'entity_id': sky, 'component': 'Reflection Probe', 'properties': {
        'probe': {'type': 'sphere', 'method': 'environment', 'sphere_data': {'range': 9000.0}}}}])
    lib.delete_named('Lake Reflections')
    lake = lib.call('scene_create_batch', {'items': [{'kind': 'empty', 'name': 'Lake Reflections',
                                                      'position': [LAKE_CENTRE[0], 3.0, LAKE_CENTRE[1]]}]})['created'][0]['id']
    lib.call('scene_add_components_batch', {'items': [{'entity_id': lake, 'component': 'Reflection Probe'}]})
    lib.set_properties([{'entity_id': lake, 'component': 'Reflection Probe', 'properties': {
        'probe': {'type': 'sphere', 'method': 'static_only', 'sphere_data': {'range': LAKE_SIZE[0]}},
        'update_mode': 'once', 'resolution': 'res_512'}}])


def place_camera():
    camera = first('Main Camera')
    lib.call('scene_set_transforms_batch', {'items': [{'entity_id': camera, 'position': [1046.0, 36.0, 560.0],
                                                       'rotation_euler': [8.0, 4.0, 0.0]}]})
    lib.set_properties([{'entity_id': camera, 'component': 'Camera', 'properties': {'camera': {'far_clip': 14000.0}}}])


def main():
    info = lib.terrain_info()
    make_water_material()
    make_lake(info)
    place_reflection_probes()
    light_the_valley()
    place_camera()
    lib.call('scene_save', {})
    print('scene built')


if __name__ == '__main__':
    main()
