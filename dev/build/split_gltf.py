"""Splits a glTF that lays several variants of a plant out in a row (Poly Haven's grass clumps) into one glTF per
variant, standing at the origin, sharing the source's .bin and textures.

    python split_gltf.py <source.gltf> <out_dir> <prefix> [--opaque] [node name ...]

Without node names every root node becomes a file. --opaque draws the material opaque (the source's BLEND or MASK
over textures without alpha would put the plant in the translucency pass). Writes <out_dir>/<prefix>_<node>.gltf and
copies the .bin and the textures folder beside them.
"""
import json
import os
import shutil
import sys


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if len(args) < 3:
        raise SystemExit(__doc__)
    source, out_dir, prefix = args[0], args[1], args[2]
    wanted = set(args[3:])
    opaque = '--opaque' in sys.argv
    with open(source, encoding='utf-8') as file:
        gltf = json.load(file)
    os.makedirs(out_dir, exist_ok=True)
    source_dir = os.path.dirname(os.path.abspath(source))
    for buffer in gltf.get('buffers', []):
        uri = buffer.get('uri', '')
        if uri and not uri.startswith('data:'):
            shutil.copyfile(os.path.join(source_dir, uri), os.path.join(out_dir, os.path.basename(uri)))
            buffer['uri'] = os.path.basename(uri)
    textures = os.path.join(source_dir, 'textures')
    if os.path.isdir(textures):
        shutil.copytree(textures, os.path.join(out_dir, 'textures'), dirs_exist_ok=True)
    if opaque:
        for material in gltf.get('materials', []):
            material['alphaMode'] = 'OPAQUE'
            material.pop('alphaCutoff', None)
    roots = gltf['scenes'][gltf.get('scene', 0)]['nodes']
    written = []
    for root in roots:
        node = gltf['nodes'][root]
        name = node.get('name', 'node%d' % root)
        if wanted and name not in wanted:
            continue
        variant = dict(gltf)
        # The node's subtree alone, renumbered, and only the meshes it draws.
        subtree = []
        stack = [root]
        while stack:
            index = stack.pop()
            subtree.append(index)
            stack.extend(gltf['nodes'][index].get('children', []))
        node_map = {old: new for new, old in enumerate(subtree)}
        mesh_map = {}
        nodes = []
        for old in subtree:
            copy = dict(gltf['nodes'][old])
            if 'mesh' in copy:
                copy['mesh'] = mesh_map.setdefault(copy['mesh'], len(mesh_map))
            if 'children' in copy:
                copy['children'] = [node_map[c] for c in copy['children']]
            nodes.append(copy)
        nodes[0].pop('translation', None)
        variant['nodes'] = nodes
        variant['meshes'] = [gltf['meshes'][old] for old, _ in sorted(mesh_map.items(), key=lambda item: item[1])]
        variant['scenes'] = [{'name': name, 'nodes': [0]}]
        variant['scene'] = 0
        short = name.replace(prefix + '_', '').replace('_LOD0', '')
        out = os.path.join(out_dir, '%s_%s.gltf' % (prefix, short))
        with open(out, 'w', encoding='utf-8') as file:
            json.dump(variant, file, indent=1)
        written.append(out)
    for out in written:
        print(out)


if __name__ == '__main__':
    main()
