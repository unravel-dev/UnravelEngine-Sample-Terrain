"""How the valley's plants collide while playing: trees by their trunks, solid rocks, stumps and logs by their hulls.

    python collision.py

Grass, ferns, shrubs, saplings and debris let bodies and characters through. The moss-covered stone set stays without
collision: it is one mesh of several stones, and one hull around it would bridge the gaps between them.
Port via UNRAVEL_MCP_PORT.
"""
import lib

FOLDER = 'app:/data/Vegetation'
TRUNK = ['fir_tree_01_a', 'fir_tree_01_b', 'fir_tree_01_c', 'pine_tree_01_a', 'pine_tree_01_b', 'pine_tree_01_c',
         'tree_small_02']
CONVEX = ['boulder_01', 'rock_07', 'rock_09', 'stone_01', 'tree_stump_01', 'dead_tree_trunk']


def main():
    items = [{'asset': '%s/%s/%s.foliage' % (FOLDER, name, name), 'properties': {'collision': 'trunk'}} for name in TRUNK]
    items += [{'asset': '%s/%s/%s.foliage' % (FOLDER, name, name), 'properties': {'collision': 'convex'}} for name in CONVEX]
    result = lib.call('assets_set_properties_batch', {'items': items})
    failed = [r['asset'] for r in result['results'] if not r.get('ok')]
    print('set %d types; failed: %s' % (len(items) - len(failed), failed or 'none'))


if __name__ == '__main__':
    main()
