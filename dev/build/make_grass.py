"""Makes grass clumps of modelled blades: glTF files with no alpha, so the blades are geometry and nothing is clipped.

    python make_grass.py <out_dir>

Writes <out_dir>/grass_blades/ with grass_clump_<variant>.gltf (each with its .bin) and one colour texture shared by
all: columns of colour gradients from root to tip, a blade taking one column. A blade is a tapered strip that leans and
bends away from the clump's centre; its normals lean toward the sky, so a clump lights like the ground it grows on
and its two faces alike.
"""
import json
import math
import os
import random
import struct
import sys

from PIL import Image

# (name, blades, height range, lean range in degrees, clump radius, palette columns, seed)
VARIANTS = [
    ('short', 70, (0.18, 0.36), (8.0, 35.0), 0.12, (0, 1, 2, 3), 1),
    ('medium', 60, (0.30, 0.55), (6.0, 30.0), 0.15, (0, 1, 2, 3, 4), 2),
    ('tall', 40, (0.45, 0.80), (4.0, 25.0), 0.16, (1, 2, 4, 5), 3),
    ('dry', 55, (0.25, 0.50), (10.0, 40.0), 0.15, (4, 5, 6, 7), 4),
    ('tuft', 90, (0.12, 0.25), (15.0, 50.0), 0.10, (0, 1, 2), 5),
]
SEGMENTS = 4
# Root to tip colours (linear-ish sRGB bytes) of each palette column.
PALETTE = [
    ((38, 50, 22), (84, 104, 42), (138, 146, 70)),
    ((34, 46, 22), (76, 98, 44), (126, 138, 68)),
    ((44, 54, 24), (96, 112, 46), (160, 158, 88)),
    ((32, 42, 20), (70, 90, 38), (112, 126, 58)),
    ((48, 54, 28), (112, 116, 58), (178, 160, 104)),
    ((56, 58, 32), (130, 122, 70), (192, 170, 118)),
    ((62, 58, 36), (148, 132, 84), (204, 184, 136)),
    ((54, 58, 32), (132, 130, 74), (190, 176, 124)),
]
TEXTURE = 'grass_blades_color.png'


def write_texture(path):
    columns = len(PALETTE)
    width, height = columns * 8, 256
    image = Image.new('RGB', (width, height))
    pixels = image.load()
    for column, (root, middle, tip) in enumerate(PALETTE):
        for y in range(height):
            # v = 0 at the root (bottom row), 1 at the tip.
            t = 1.0 - y / (height - 1)
            if t < 0.5:
                a, b, f = root, middle, t / 0.5
            else:
                a, b, f = middle, tip, (t - 0.5) / 0.5
            colour = tuple(int(a[i] + (b[i] - a[i]) * f) for i in range(3))
            for x in range(column * 8, column * 8 + 8):
                # A darker vein down the middle of the blade.
                vein = 0.88 if 3 <= x - column * 8 <= 4 else 1.0
                pixels[x, y] = tuple(int(c * vein) for c in colour)
    image.save(path)


def normalize(v):
    length = math.sqrt(sum(c * c for c in v)) or 1.0
    return [c / length for c in v]


def make_blade(rng, heights, leans, radius, columns, positions, normals, uvs, indices):
    angle = rng.uniform(0.0, 2.0 * math.pi)
    distance = radius * math.sqrt(rng.random())
    base = [math.cos(angle) * distance, 0.0, math.sin(angle) * distance]
    # Leans away from the clump's centre, more for blades at its edge, with some spread.
    lean_yaw = angle + rng.uniform(-0.6, 0.6)
    lean = math.radians(rng.uniform(*leans)) * (0.4 + 0.6 * distance / radius)
    height = rng.uniform(*heights)
    bend = rng.uniform(0.3, 0.9)
    width = rng.uniform(0.004, 0.009) * (0.7 + 0.6 * height / heights[1])
    direction = [math.cos(lean_yaw), 0.0, math.sin(lean_yaw)]
    across = [-direction[2], 0.0, direction[0]]
    twist = rng.uniform(-0.4, 0.4)
    column = rng.choice(columns)
    u0 = (column * 8 + 1.5) / (len(PALETTE) * 8)
    u1 = (column * 8 + 6.5) / (len(PALETTE) * 8)
    first = len(positions)
    for s in range(SEGMENTS + 1):
        t = s / SEGMENTS
        # Up and out along the lean, the outward part growing with the bend.
        rise = height * t * math.cos(lean * (0.5 + bend * t))
        out = height * (t * math.sin(lean) + bend * t * t * math.sin(lean + 0.3))
        centre = [base[0] + direction[0] * out, rise, base[2] + direction[2] * out]
        half = width * (1.0 - t) ** 1.1 * 0.5
        side = [across[0] * math.cos(twist * t) - direction[0] * math.sin(twist * t), 0.0,
                across[2] * math.cos(twist * t) - direction[2] * math.sin(twist * t)]
        face = normalize([direction[0], 0.35, direction[2]])
        normal = normalize([face[0] * 0.45, face[1] * 0.45 + 0.55 + 0.25 * t, face[2] * 0.45])
        if s < SEGMENTS:
            for sign, u in ((-1.0, u0), (1.0, u1)):
                positions.append([centre[0] + side[0] * half * sign, centre[1], centre[2] + side[2] * half * sign])
                normals.append(normal)
                uvs.append([u, 1.0 - t])
        else:
            positions.append(centre)
            normals.append(normal)
            uvs.append([(u0 + u1) * 0.5, 0.0])
    for s in range(SEGMENTS - 1):
        a = first + s * 2
        indices += [a, a + 2, a + 1, a + 1, a + 2, a + 3]
    tip = first + SEGMENTS * 2
    a = first + (SEGMENTS - 1) * 2
    indices += [a, tip, a + 1]


def write_clump(out_dir, name, blades, heights, leans, radius, columns, seed):
    rng = random.Random(seed)
    positions, normals, uvs, indices = [], [], [], []
    for _ in range(blades):
        make_blade(rng, heights, leans, radius, columns, positions, normals, uvs, indices)
    stem = 'grass_clump_' + name
    data = bytearray()

    def add(values, fmt):
        offset = len(data)
        for value in values:
            data.extend(struct.pack(fmt, *value) if isinstance(value, list) else struct.pack(fmt, value))
        while len(data) % 4:
            data.append(0)
        return offset

    p_off = add(positions, '<3f')
    n_off = add(normals, '<3f')
    t_off = add(uvs, '<2f')
    i_off = add(indices, '<I')
    low = [min(p[i] for p in positions) for i in range(3)]
    high = [max(p[i] for p in positions) for i in range(3)]
    count = len(positions)
    gltf = {
        'asset': {'version': '2.0', 'generator': 'make_grass.py'},
        'scene': 0,
        'scenes': [{'nodes': [0]}],
        'nodes': [{'name': stem, 'mesh': 0}],
        'meshes': [{'name': stem, 'primitives': [{'attributes': {'POSITION': 0, 'NORMAL': 1, 'TEXCOORD_0': 2}, 'indices': 3, 'material': 0}]}],
        'materials': [{'name': 'grass_blades', 'doubleSided': True, 'alphaMode': 'OPAQUE',
                       'pbrMetallicRoughness': {'baseColorTexture': {'index': 0}, 'metallicFactor': 0.0, 'roughnessFactor': 0.7}}],
        'textures': [{'source': 0, 'sampler': 0}],
        'samplers': [{'magFilter': 9729, 'minFilter': 9987, 'wrapS': 33071, 'wrapT': 33071}],
        'images': [{'uri': TEXTURE}],
        'buffers': [{'uri': stem + '.bin', 'byteLength': len(data)}],
        'bufferViews': [
            {'buffer': 0, 'byteOffset': p_off, 'byteLength': count * 12, 'target': 34962},
            {'buffer': 0, 'byteOffset': n_off, 'byteLength': count * 12, 'target': 34962},
            {'buffer': 0, 'byteOffset': t_off, 'byteLength': count * 8, 'target': 34962},
            {'buffer': 0, 'byteOffset': i_off, 'byteLength': len(indices) * 4, 'target': 34963},
        ],
        'accessors': [
            {'bufferView': 0, 'componentType': 5126, 'count': count, 'type': 'VEC3', 'min': low, 'max': high},
            {'bufferView': 1, 'componentType': 5126, 'count': count, 'type': 'VEC3'},
            {'bufferView': 2, 'componentType': 5126, 'count': count, 'type': 'VEC2'},
            {'bufferView': 3, 'componentType': 5125, 'count': len(indices), 'type': 'SCALAR'},
        ],
    }
    with open(os.path.join(out_dir, stem + '.bin'), 'wb') as file:
        file.write(data)
    with open(os.path.join(out_dir, stem + '.gltf'), 'w', encoding='utf-8') as file:
        json.dump(gltf, file, indent=1)
    return stem, len(indices) // 3


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    out_dir = os.path.join(sys.argv[1], 'grass_blades')
    os.makedirs(out_dir, exist_ok=True)
    write_texture(os.path.join(out_dir, TEXTURE))
    for name, blades, heights, leans, radius, columns, seed in VARIANTS:
        stem, triangles = write_clump(out_dir, name, blades, heights, leans, radius, columns, seed)
        print('%s: %d triangles' % (stem, triangles))


if __name__ == '__main__':
    main()
