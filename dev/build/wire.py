"""Puts the valley's scripts and HUD on the scene: the camera's tour and modes, the benchmark, the sun's day, the balls,
the wind's steps and the HUD, and the prefabs they make: the ball and the walker's body.

    python wire.py

The tour keeps over the ground: wire.py works out its path as ValleyCamera flies it and says how low each stretch
comes, and warns when one comes lower than TOUR_CLEARANCE.
"""
import math

import lib

HUD_DOCUMENT = 'app:/data/UI/valley_hud.rhtml'
BALL_PREFAB = 'Prefabs/Ball'
BALL_MATERIAL = 'app:/data/Vegetation/boulder_01/boulder_01_2k_[0] boulder_01.mat'
WALKER_PREFAB = 'Prefabs/Walker'
# The least height over the ground the tour's path comes to, in metres.
TOUR_CLEARANCE = 2.0
# The tour, flown in a loop and by the benchmark: x, z, metres above the ground there (or a height when absolute),
# pitch (down is positive), yaw (0 looks north), and the seconds it holds there (0 passes through). The stops between
# the viewpoints carry the path over the south hill, the rise before the meadow and the rise north of it.
TOUR = [
    (1000.0, -380.0, 320.0, 12.0, 2.0, 3.0),
    (1001.5, -130.0, 19.0, 10.0, 3.0, 0.0),
    (1030.0, 230.0, 60.0, 9.0, 4.0, 0.0),
    (1052.0, 600.0, 8.0, 2.0, 8.0, 0.0),
    (1059.0, 659.0, 6.5, -1.0, 9.5, 0.0),
    (1060.0, 700.0, 6.0, -2.0, 10.0, 3.0),
    (1056.0, 750.0, 8.0, 0.0, 6.0, 0.0),
    (1041.0, 1024.0, 18.0, 1.0, -1.0, 0.0),
    (1000.0, 1180.0, 25.0, 2.0, -6.0, 0.0),
    (720.0, 1480.0, 110.0, 4.0, -40.0, 2.0),
    (520.0, 1880.0, 180.0, 14.0, 125.0, 3.0),
    (1460.0, 1120.0, 70.0, 8.0, 200.0, 0.0),
    (1200.0, 220.0, 150.0, 10.0, 190.0, 2.0),
]


def ground(x, z):
    hits = lib.call('scene_raycast', {'origin': [x, 3000.0, z], 'direction': [0, -1, 0], 'max_distance': 6000}).get('hits', [])
    return hits[0]['point'][1] if hits else 0.0


def tour_points():
    return [(x, ground(x, z) + above, z, hold) for x, z, above, _, _, hold in TOUR]


def waypoints(points):
    return '; '.join('%.1f %.1f %.1f %.1f %.1f %.1f' % (x, y, z, pitch, yaw, hold)
                     for (x, y, z, hold), (_, _, _, pitch, yaw, _) in zip(points, TOUR))


def check_clearance(points, steps=60):
    """Flies the tour as ValleyCamera does (Catmull-Rom through the points, eased into the ones it holds at) and prints
    how low each stretch comes over the ground; returns the lowest."""
    def hermite(t, a, b):
        return a * (t ** 3 - 2 * t * t + t) + (-2 * t ** 3 + 3 * t * t) + b * (t ** 3 - t * t)

    def catmull(p0, p1, p2, p3, t):
        return [0.5 * (2 * p1[i] + (p2[i] - p0[i]) * t + (2 * p0[i] - 5 * p1[i] + 4 * p2[i] - p3[i]) * t * t +
                       (3 * p1[i] - p0[i] - 3 * p2[i] + p3[i]) * t ** 3) for i in range(3)]

    count = len(points)
    lowest = math.inf
    for s in range(count):
        p = [points[(s + k) % count] for k in (-1, 0, 1, 2)]
        a = 0.0 if p[1][3] > 0 else 1.0
        b = 0.0 if p[2][3] > 0 else 1.0
        stretch = math.inf
        for i in range(1, steps):
            x, y, z = catmull(p[0][:3], p[1][:3], p[2][:3], p[3][:3], hermite(i / steps, a, b))
            stretch = min(stretch, y - ground(x, z))
        lowest = min(lowest, stretch)
        warning = '  (lower than %.1f m)' % TOUR_CLEARANCE if stretch < TOUR_CLEARANCE else ''
        print('  tour %d -> %d: %.1f m over the ground at its lowest%s' % (s, (s + 1) % count, stretch, warning))
    return lowest


def components_of(entity):
    """The entity's component names, and its scripts as {'type', 'script_index'}."""
    found = lib.call('scene_get_entities_batch', {'entity_ids': [entity], 'detail': 'components'})['entities'][0]
    return found.get('components', []), found.get('scripts', [])


def add_component(entity, component):
    """Adds the component when the entity has none yet."""
    if component not in components_of(entity)[0]:
        lib.call('scene_add_components_batch', {'items': [{'entity_id': entity, 'component': component}]})


def make_prefab(path, item, components):
    """Makes the prefab at path from an entity scene_create_batch makes from item, with the given components and
    their properties, then removes the entity, whether or not the prefab was made."""
    entity = lib.call('scene_create_batch', {'items': [item]})['created'][0]['id']
    try:
        for component, properties in components.items():
            add_component(entity, component)
            lib.set_properties([{'entity_id': entity, 'component': component, 'properties': properties}])
        lib.call('prefab_create_from_entities_batch', {'items': [{'entity_id': entity, 'path': path}]})
    finally:
        lib.call('scene_delete_entities_batch', {'entity_ids': [entity]})


def make_prefabs():
    sphere = next(name for name in lib.call('assets_list_embedded_primitives', {}) if 'sphere' in name.lower())
    # A stone ball that rolls: the balls lay the plants over and bounce off their trunks and rocks. It moves, so its
    # model is not static: a static one would redraw the cached shadows each frame it moved.
    make_prefab(BALL_PREFAB, {'kind': 'primitive', 'name': 'Ball', 'primitive': sphere, 'material': BALL_MATERIAL,
                              'scale': [0.8, 0.8, 0.8]},
                {'Model': {'static': False},
                 'Physics': {'body_type': 'dynamic', 'is_using_gravity': True, 'mass': 30.0,
                             'shapes': [{'type': 'sphere'}]}})
    # The walker's unseen body: a kinematic capsule the camera carries at its feet, which lays the plants over.
    make_prefab(WALKER_PREFAB, {'kind': 'empty', 'name': 'Walker'},
                {'Physics': {'body_type': 'kinematic', 'is_using_gravity': False,
                             'shapes': [{'type': 'capsule', 'radius': 0.35, 'length': 1.1}]}})


def add_script(entity, type_name, properties):
    """Gives the entity one script of the type, then sets its fields: adds it when it has none, and removes any
    further copies (an entity can hold several of one type, and each runs), keeping the first and its values."""
    copies = sorted(s['script_index'] for s in components_of(entity)[1] if s['type'] == type_name)
    if not copies:
        lib.call('scene_add_components_batch', {'items': [{'entity_id': entity, 'component': 'Script', 'type_name': type_name}]})
    for index in reversed(copies[1:]):
        lib.call('scene_remove_components_batch', {'items': [{'entity_id': entity, 'component': 'Script',
                                                              'type_name': type_name, 'script_index': index}]})
    lib.set_properties([{'entity_id': entity, 'component': 'Script', 'type_name': type_name, 'properties': properties}])


def main():
    camera = lib.find('Main Camera')[0]
    sun = lib.find('Sky & Directional Light')[0]
    valley = lib.find('Valley')[0]
    wind = lib.find('Wind')[0]
    make_prefabs()
    lib.delete_named('HUD')
    hud = lib.call('scene_create_batch', {'items': [{'kind': 'ui_document', 'name': 'HUD'}]})['created'][0]['id']
    lib.set_properties([{'entity_id': hud, 'component': 'UI Document', 'properties': {'asset': HUD_DOCUMENT}}])
    points = tour_points()
    print('tour clearance:')
    if check_clearance(points) < TOUR_CLEARANCE:
        print('  warning: the tour comes lower than %.1f m over the ground; add a stop over the rise' % TOUR_CLEARANCE)
    tour = waypoints(points)
    first = tour.split(';')[0].split()
    lib.call('scene_set_transforms_batch', {'items': [{'entity_id': camera, 'position': [float(v) for v in first[:3]],
                                                       'rotation_euler': [float(first[3]), float(first[4]), 0.0]}]})
    add_script(camera, 'ValleyCamera', {'waypoints': tour, 'terrain': valley})
    add_script(camera, 'ValleyBenchmark', {'cameraEntity': camera})
    add_script(camera, 'ValleyBalls', {})
    add_script(sun, 'SunCycle', {})
    add_script(wind, 'WindCycle', {})
    add_script(hud, 'ValleyHud', {'hudEntity': hud, 'cameraEntity': camera, 'sunEntity': sun, 'windEntity': wind})
    lib.call('scene_save', {})
    print('wired; tour:', tour)


if __name__ == '__main__':
    main()
