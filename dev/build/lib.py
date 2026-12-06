"""Builder helpers for the terrain sample: a thin layer over the editor's MCP tools.

Builders make their entities under one named root, so running one again deletes that root and builds it anew.
The editor's MCP port comes from UNRAVEL_MCP_PORT (see dev/mcp.py): start an editor of your own on a port of your own.
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
DEV = os.path.dirname(HERE)
ROOT = os.path.dirname(DEV)
sys.path.insert(0, DEV)
import mcp  # noqa: E402

TERRAIN_OUT = os.path.join(DEV, 'terrain', 'out')


def call(tool, args=None, quiet=False, timeout=600):
    """Calls a tool; raises with its message when it fails. Returns parsed JSON (or text)."""
    text, _, is_error = mcp.call(tool, args or {}, timeout)
    if is_error:
        raise RuntimeError('%s failed: %s' % (tool, text[:3000]))
    try:
        result = json.loads(text)
    except ValueError:
        return text
    if not quiet and isinstance(result, dict) and result.get('warnings'):
        print('  warning from %s: %s' % (tool, result['warnings']))
    return result


def batched(tool, items, size=200, **extra):
    """Sends items in batches; returns the concatenated 'created' lists (when the tool returns any)."""
    created = []
    for start in range(0, len(items), size):
        result = call(tool, dict({'items': items[start:start + size]}, **extra))
        if isinstance(result, dict) and 'created' in result:
            created += result['created']
    return created


def find(name):
    result = call('scene_find_entities_batch', {'name_exact': name}, quiet=True)
    return [e['id'] for e in result.get('entities', [])]


def delete_named(name):
    ids = find(name)
    if ids:
        call('scene_delete_entities_batch', {'entity_ids': ids})


def make_root(name, position=(0, 0, 0)):
    delete_named(name)
    return call('scene_create_batch', {'items': [{'kind': 'empty', 'name': name, 'position': list(position)}]})['created'][0]['id']


def set_properties(items):
    """items: [{'entity_id', 'component', 'properties'}]."""
    return call('scene_set_component_properties_batch', {'items': items})


def terrain_info():
    return json.load(open(os.path.join(TERRAIN_OUT, 'terrain.json')))


def wait(seconds):
    time.sleep(seconds)
