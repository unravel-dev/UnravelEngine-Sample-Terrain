"""Captures the Game view from viewpoints, through the scene's Main Camera, at 1600 x 900: the README's screenshots.

    python shots.py <out_dir> [name ...]

Without names, every viewpoint in VIEWS. The HUD is hidden while they are taken; the camera, the sun and the HUD go
back as they were afterwards.
"""
import base64
import math
import os
import sys
import time

import lib

# Name: (position, aim, sun). aim is a target looked at, or (pitch, yaw) in degrees, down and from north positive. sun
# is the sun's rotation, in SunCycle's [-(180 - elevation), yaw, 180] form; None keeps the scene's.
# Heights are the world's: the lake's surface is 0. None stands on the ground there, at eye height (a target: 1 m).
VIEWS = {
    '01-valley': ([1000.0, 370.5, -380.0], (12.0, 2.0), None),
    '02-lake': ([1046.0, 22.0, 300.0], [1040.0, 86.0, 1300.0], None),
    '03-meadow': ([1020.0, None, 980.0], [1080.0, None, 1400.0], None),
    '04-forest-glade': ([1100.0, None, 1460.0], [1060.0, None, 1520.0], [-150.0, 160.0, 180.0]),
    '05-forest': ([1160.0, None, 1100.0], [1220.0, None, 1160.0], [-150.0, 160.0, 180.0]),
    '06-evening': ([1000.0, 420.0, 2300.0], [1000.0, 80.0, 900.0], [-160.0, 160.0, 180.0]),
    '07-from-above-the-south-end': ([1000.0, 650.0, -900.0], [1000.0, 600.0, 3000.0], [-150.0, 120.0, 180.0]),
}
# Frames rendered before each capture, and seconds waited, for the exposure to settle after the view or sun moves.
SETTLE_FRAMES = 120
SETTLE_SECONDS = 4.0


def look_rotation(position, target):
    dx, dy, dz = (target[i] - position[i] for i in range(3))
    length = math.sqrt(dx * dx + dy * dy + dz * dz) or 1.0
    yaw = math.degrees(math.atan2(dx, dz))
    pitch = -math.degrees(math.asin(dy / length))
    return [pitch, yaw, 0.0]


def ground(x, z):
    hits = lib.call('scene_raycast', {'origin': [x, 3000.0, z], 'direction': [0, -1, 0], 'max_distance': 6000}).get('hits', [])
    return hits[0]['point'][1] if hits else 0.0


def place(view):
    """The camera's position and rotation for a view, heights of None put on the ground."""
    position, aim, _ = view
    position = list(position)
    if position[1] is None:
        position[1] = ground(position[0], position[2]) + 1.7
    if len(aim) == 2:
        return position, [aim[0], aim[1], 0.0]
    target = list(aim)
    if target[1] is None:
        target[1] = ground(target[0], target[2]) + 1.0
    return position, look_rotation(position, target)


def set_transform(entity, position=None, rotation=None):
    item = {'entity_id': entity}
    if position is not None:
        item['position'] = position
    if rotation is not None:
        item['rotation_euler'] = rotation
    lib.call('scene_set_transforms_batch', {'items': [item]})


def set_active(entities, active):
    if entities:
        lib.call('scene_set_active_batch', {'items': [{'entity_id': e, 'active': active} for e in entities]})


def main():
    out = sys.argv[1]
    names = sys.argv[2:] or list(VIEWS)
    os.makedirs(out, exist_ok=True)
    camera = lib.find('Main Camera')[0]
    sun = lib.find('Sky & Directional Light')[0]
    before = {e['id']: e for e in lib.call('scene_get_entities_batch', {'entity_ids': [camera, sun]})['entities']}
    huds = [e['id'] for e in lib.call('scene_get_entities_batch', {'entity_ids': lib.find('HUD')})['entities'] if e['active']]
    set_active(huds, False)
    try:
        for name in names:
            position, rotation = place(VIEWS[name])
            sun_rotation = VIEWS[name][2] or before[sun]['rotation_euler']
            set_transform(sun, rotation=sun_rotation)
            set_transform(camera, position, rotation)
            time.sleep(SETTLE_SECONDS)
            image = os.path.join(out, name + '.png').replace('\\', '/')
            text, images, is_error = lib.mcp.call('viewport_capture_game', {'width': 1600, 'height': 900,
                                                                            'settle_frames': SETTLE_FRAMES})
            if is_error or not images:
                print(name, 'failed:', text[:300])
                continue
            with open(image, 'wb') as file:
                file.write(base64.b64decode(images[0]))
            print(name, image)
    finally:
        restore = [lambda: set_transform(camera, before[camera]['position'], before[camera]['rotation_euler']),
                   lambda: set_transform(sun, before[sun]['position'], before[sun]['rotation_euler']),
                   lambda: set_active(huds, True)]
        for step in restore:
            try:
                step()
            except RuntimeError as error:
                print('could not put back:', error)


if __name__ == '__main__':
    main()
