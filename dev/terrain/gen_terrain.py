"""Generates the terrain sample's landscape: heights, the layers painted on them, the lake and where plants grow.

    python gen_terrain.py <work_dir> [--size 2049] [--droplets 5000000] [--preview]
    python gen_terrain.py <work_dir> --paint-only [--preview]
    python gen_terrain.py <work_dir> --stitch-only

The images go straight into data/Terrain/Shape; work_dir keeps the erosion tool and its files, terrain.json and
plants.json (dev/terrain/out is the one the builders read). A glacial valley runs north to south between ridges, a massif rises in the north-west, a lake fills the valley's
southern basin and a river runs down the valley floor into it. The mountains are grown on a grid 4 metres apart
under an uplift shaped like the landforms while rivers cut them (stream_power.exe, built from stream_power.cpp): the
branching valleys and sharp ridges of real ranges (the mountains only: the valley floor keeps its shape). Water and
rockfall erosion (erode.exe, from erode.cpp) then carve the gullies, screes and fans on the full grid. The far range
is grown the same way on its own grid, 8 metres apart. --paint-only paints the layers and the tint again over the
heights already in data/Terrain/Shape (and the erosion's flow and deposit in work_dir), leaving the shape and the
plants as they are. --stitch-only joins those heights where the two terrains meet (stitch) and moves the plants on the
valley's rim with their ground. The layers follow alpine ground: forest low down, grass on every slope gentle enough to hold soil
up to the high ground, rock only on the steep faces, screes under the cliffs and down the gullies, snow in the
shaded hollows and on the highest ground. Outputs, one pixel a metre with the top row at the far (north) edge:
  heights.png       16-bit grey, black at HEIGHT_MIN, white at HEIGHT_MAX (terrain.json says both)
  paint_<layer>.png 8-bit weight of each painted layer, in the order terrain.json lists, as Terrain Paint applies them
  macro_tint.png    the ground's colour over the far range's square, 4 metres a pixel (Macro_Tint.png, below)
  terrain.json      layout, height range, lake level, layer order
  plants.json       positions of trees, shrubs, rocks and grass
  preview.png       a shaded overview (--preview)
"""
import json
import math
import os
import subprocess
import sys

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

HERE = os.path.dirname(os.path.abspath(__file__))
HEIGHT_MIN = -40.0
HEIGHT_MAX = 760.0
LAKE_LEVEL = 34.0
# The world's height 0 is the lake's surface: every height the outputs give (the images' ranges, the plants, the lake)
# is the generator's minus this.
WORLD_ZERO = LAKE_LEVEL
SEED = 7


def arg(name, default):
    if name in sys.argv:
        return type(default)(sys.argv[sys.argv.index(name) + 1])
    return default


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _gradient_lattice(cells, rng):
    angles = rng.uniform(0.0, 2.0 * math.pi, (cells + 3, cells + 3))
    return np.cos(angles), np.sin(angles)


def _gradient_at(gx, gy, y, x):
    """Gradient noise at grid coordinates (y, x) from the lattice gradients, from about -1 to 1."""
    iy = np.floor(y).astype(np.int64)
    ix = np.floor(x).astype(np.int64)
    fy = y - iy
    fx = x - ix
    def corner(dy, dx):
        return gx[iy + dy, ix + dx] * (fx - dx) + gy[iy + dy, ix + dx] * (fy - dy)
    uy = fy * fy * fy * (fy * (fy * 6.0 - 15.0) + 10.0)
    ux = fx * fx * fx * (fx * (fx * 6.0 - 15.0) + 10.0)
    top = corner(0, 0) * (1 - ux) + corner(0, 1) * ux
    bottom = corner(1, 0) * (1 - ux) + corner(1, 1) * ux
    return (top * (1 - uy) + bottom * uy) * 1.41421


def value_noise(n, cells, rng):
    """Smooth gradient noise over an n x n grid with `cells` lattice cells along an edge, about -1 to 1."""
    gx, gy = _gradient_lattice(cells, rng)
    coords = np.linspace(0.0, cells, n, endpoint=False)
    y, x = np.meshgrid(coords, coords, indexing='ij')
    return _gradient_at(gx, gy, y, x)


def warped_noise(n, cells, rng, warp_x, warp_y):
    """Gradient noise read at coordinates pushed by the warp fields (in grid pixels)."""
    gx, gy = _gradient_lattice(cells, rng)
    base = np.linspace(0.0, cells, n, endpoint=False)
    scale = cells / n
    y = np.clip(base[:, None] + warp_y * scale, 0.0, cells + 0.999)
    x = np.clip(base[None, :] + warp_x * scale, 0.0, cells + 0.999)
    return _gradient_at(gx, gy, y, x)


def fbm(n, cells, octaves, rng, gain=0.5, warp=None):
    total = np.zeros((n, n))
    amplitude = 1.0
    norm = 0.0
    for octave in range(octaves):
        c = cells * (2 ** octave)
        if c > n // 2:
            break
        if warp is None:
            layer = value_noise(n, c, rng)
        else:
            layer = warped_noise(n, c, rng, warp[0], warp[1])
        total += layer * amplitude
        norm += amplitude
        amplitude *= gain
    return total / norm


def ridged(n, cells, octaves, rng, warp):
    """Ridged multifractal: sharp crests where the noise crosses zero, finer octaves weighted by the coarser ones."""
    total = np.zeros((n, n))
    weight = np.ones((n, n))
    amplitude = 1.0
    norm = 0.0
    for octave in range(octaves):
        c = cells * (2 ** octave)
        if c > n // 2:
            break
        signal = 1.0 - np.abs(warped_noise(n, c, rng, warp[0], warp[1]))
        signal = signal * signal * weight
        weight = np.clip(signal * 1.6, 0.0, 1.0)
        total += signal * amplitude
        norm += amplitude
        amplitude *= 0.5
    return total / norm


def base_heights(n, rng):
    """The landforms before erosion, rows from north (top) to south."""
    v = np.linspace(1.0, 0.0, n)[:, None]  # 1 at the north edge
    u = np.linspace(0.0, 1.0, n)[None, :]
    warp = (fbm(n, 3, 3, rng) * n * 0.05, fbm(n, 3, 3, rng) * n * 0.05)
    # The valley's axis winds a little, and the valley widens to the north.
    axis = 0.5 + 0.07 * np.sin(v * 3.4 + 0.6) + 0.025 * fbm(n, 2, 2, rng)[:, :1]
    half_width = 0.085 + 0.045 * v
    d = np.abs(u - axis) / half_width
    floor = 48.0 + 90.0 * v ** 1.4
    valley = floor + 165.0 * smoothstep(0.55, 3.4, d) ** 1.25
    # Ridges above the valley sides, higher away from it.
    crest = ridged(n, 4, 7, rng, warp)
    mountains = crest * (30.0 + 200.0 * smoothstep(0.8, 3.6, d))
    # A massif in the north-west and lower hills in the south-east.
    massif = 230.0 * np.exp(-(((u - 0.2) / 0.17) ** 2 + ((v - 0.8) / 0.16) ** 2))
    hills = -70.0 * np.exp(-(((u - 0.82) / 0.2) ** 2 + ((v - 0.18) / 0.2) ** 2))
    rolling = 25.0 * fbm(n, 6, 5, rng, warp=warp)
    h = valley + mountains + massif + hills + rolling
    # The lake's basin in the southern valley, and the valley floor kept low and gentle around it.
    lake_v = 0.2
    lake_u = 0.5 + 0.07 * math.sin(lake_v * 3.4 + 0.6)
    basin = np.sqrt(((u - lake_u) / 0.1) ** 2 + ((v - lake_v) / 0.065) ** 2)
    shore = smoothstep(1.35, 0.55, basin)
    h = h * (1.0 - shore) + (LAKE_LEVEL - 14.0 + 16.0 * basin ** 2) * shore
    # The river's bed down the valley floor into the lake.
    river = np.exp(-((u - axis) / 0.006) ** 2) * smoothstep(0.24, 0.32, v) * smoothstep(0.98, 0.9, v)
    h -= river * 2.5
    return h.astype(np.float32), axis, d


# The ranges grown under uplift: (samples apart, iterations, stream power k). k sets how deep rivers cut against the
# uplift (the steady channel slope is the uplift over k times the root of the drainage area), the talus slope how
# steep the hillsides between them stand.
RANGE_GROWTH = (4, 400, 0.02)
FAR_RANGE_GROWTH = (1, 400, 0.06)
RANGE_TALUS = 0.8
# The steepest the far range's ground stands once settled (rise over run): cliffs, but no needles.
FAR_TALUS = 1.0
# The share of the landforms' relief the growth starts from: low enough that rivers settle their courses first.
RANGE_START = 0.05
# How much the uplift varies across the ranges (a share either way).
UPLIFT_VARIATION = 0.45


def box_down(h, cell):
    """@p h averaged over the cell x cell block around every cell-th sample: (n - 1) / cell + 1 samples a side."""
    if cell == 1:
        return h.copy()
    total = np.zeros_like(h, dtype=np.float64)
    half = cell // 2
    for dy in range(-half, half + 1):
        rows = np.roll(h, dy, axis=0)
        for dx in range(-half, half + 1):
            total += np.roll(rows, dx, axis=1)
    return (total / float((2 * half + 1) ** 2))[::cell, ::cell].astype(np.float32)


def bilinear_up(a, n):
    """@p a, m x m samples over the same square as n x n, at the n x n samples."""
    m = a.shape[0]
    if m == n:
        return a
    coords = np.linspace(0.0, m - 1, n)
    i0 = np.clip(np.floor(coords).astype(np.int64), 0, m - 2)
    f = (coords - i0)
    rows = a[i0, :] * (1.0 - f)[:, None] + a[i0 + 1, :] * f[:, None]
    return (rows[:, i0] * (1.0 - f)[None, :] + rows[:, i0 + 1] * f[None, :]).astype(np.float32)


def build_tool(name, work):
    """The path of the C++ tool @p name (built from <name>.cpp beside this script when missing or older)."""
    exe = os.path.join(work, name + '.exe')
    src = os.path.join(HERE, name + '.cpp')
    if not os.path.exists(exe) or os.path.getmtime(exe) < os.path.getmtime(src):
        compilers = [['g++', '-O2', '-std=c++17', '-static'], ['C:/Program Files/LLVM/bin/clang++.exe', '-O2', '-std=c++17']]
        for compiler in compilers:
            try:
                subprocess.check_call(compiler + [src, '-o', exe])
                break
            except (OSError, subprocess.CalledProcessError):
                continue
        else:
            raise SystemExit('No C++ compiler (g++ or clang++) built %s.cpp.' % name)
    return exe


def grow_range(h, cell, metres, iterations, k, work, mask):
    """@p h's landforms grown again on a grid @p cell samples (@p metres) apart: from a share of their relief, raised
    by an uplift shaped like them while rivers cut them, then scaled back to their relief. The grid's edge keeps its
    heights (the rivers' base level). The change reaches every sample as far as @p mask lets it."""
    n = h.shape[0]
    coarse = box_down(h, cell)
    low = float(coarse.min())
    relief = max(float(coarse.max()) - low, 1.0)
    # Uplift that varies across the ranges, so rivers gather into branching networks instead of running side by side
    # down an even slope.
    m = coarse.shape[0]
    varied = 1.0 + UPLIFT_VARIATION * fbm(m, 6, 4, np.random.default_rng(SEED + m))
    uplift = np.clip((coarse - low) / relief * varied, 0.0, None).astype(np.float32)
    start = (low + (coarse - low) * RANGE_START).astype(np.float32)
    start[0, :], start[-1, :], start[:, 0], start[:, -1] = coarse[0, :], coarse[-1, :], coarse[:, 0], coarse[:, -1]
    files = [os.path.join(work, name) for name in ('grow_in.f32', 'grow_uplift.f32', 'grow_out.f32', 'grow_area.f32')]
    start.tofile(files[0])
    uplift.tofile(files[1])
    rate = relief * (1.0 - RANGE_START) * 1.2 / iterations
    subprocess.check_call([build_tool('stream_power', work), files[0], str(coarse.shape[0]), str(metres), str(iterations),
                           str(k), '0.5', str(RANGE_TALUS), files[2], files[3], files[1], str(rate)])
    grown = np.fromfile(files[2], dtype=np.float32).reshape(coarse.shape)
    print('grow_range: grid %d, relief %.0f m, grown %.0f m' % (coarse.shape[0], relief, float(grown.max()) - low))
    grown = low + (grown - low) * (relief / max(float(grown.max()) - low, 1.0))
    return (h + bilinear_up((grown - coarse).astype(np.float32), n) * mask).astype(np.float32)


def settle(h, spacing, talus, passes, mask):
    """Slopes steeper than @p talus (rise over run) slide toward their lower neighbours over @p passes, as far as
    @p mask lets them: no needle stands steeper than rock does."""
    h = h.astype(np.float32).copy()
    limit = talus * spacing
    for _ in range(passes):
        change = np.zeros_like(h)
        for axis in (0, 1):
            diff = np.diff(h, axis=axis)
            excess = np.sign(diff) * np.maximum(np.abs(diff) - limit, 0.0) * 0.25
            if axis == 0:
                change[:-1, :] += excess
                change[1:, :] -= excess
            else:
                change[:, :-1] += excess
                change[:, 1:] -= excess
        h += change * mask
    return h


def erode_on_grid(h, cell, metres, droplets, work, mask):
    """Erodes @p h on a grid @p cell samples (@p metres) apart, in heights measured in cells so the droplets carve
    as they do on a one-metre grid, and carries the change back to every sample as far as @p mask lets it. Returns
    the heights, and the flow and deposit maps on the full grid."""
    n = h.shape[0]
    coarse = box_down(h, cell)
    eroded, flow, deposit = erode(coarse / metres, droplets, work)
    delta = eroded * metres - coarse
    return (h + bilinear_up(delta, n) * mask).astype(np.float32), bilinear_up(flow, n), bilinear_up(deposit * metres, n)


def erode(h, droplets, work):
    exe = os.path.join(work, 'erode.exe')
    src = os.path.join(HERE, 'erode.cpp')
    if not os.path.exists(exe) or os.path.getmtime(exe) < os.path.getmtime(src):
        # g++ links its runtime in; clang++ is the engine's own compiler.
        compilers = [['g++', '-O2', '-std=c++17', '-static'], ['C:/Program Files/LLVM/bin/clang++.exe', '-O2', '-std=c++17']]
        for compiler in compilers:
            try:
                subprocess.check_call(compiler + [src, '-o', exe])
                break
            except (OSError, subprocess.CalledProcessError):
                continue
        else:
            raise SystemExit('No C++ compiler (g++ or clang++) built erode.cpp.')
    n = h.shape[0]
    files = [os.path.join(work, name) for name in ('in.f32', 'out.f32', 'flow.f32', 'deposit.f32')]
    h.astype(np.float32).tofile(files[0])
    subprocess.check_call([exe, files[0], str(n), str(droplets), str(SEED), files[1], files[2], files[3]])
    read = lambda path: np.fromfile(path, dtype=np.float32).reshape(n, n)
    return read(files[1]), read(files[2]), read(files[3])


def slope_degrees(h, spacing):
    gy, gx = np.gradient(h, spacing)
    return np.degrees(np.arctan(np.sqrt(gx * gx + gy * gy)))


def blur(a, passes=2):
    for _ in range(passes):
        a = (a + np.roll(a, 1, 0) + np.roll(a, -1, 0) + np.roll(a, 1, 1) + np.roll(a, -1, 1)) / 5.0
    return a


def box_blur(a, radius):
    """@p a averaged over the (2 radius + 1) square around every sample, the edges held."""
    if radius < 1:
        return a.astype(np.float64)
    out = a.astype(np.float64)
    for axis in (0, 1):
        padded = np.pad(out, [(radius + 1, radius) if i == axis else (0, 0) for i in range(2)], mode='edge')
        total = np.cumsum(padded, axis=axis)
        hi = np.take(total, np.arange(2 * radius + 1, total.shape[axis]), axis=axis)
        lo = np.take(total, np.arange(0, total.shape[axis] - 2 * radius - 1), axis=axis)
        out = (hi - lo) / (2 * radius + 1)
    return out


def hollows(h, spacing, radius):
    """How much the ground at every sample lies below its surroundings @p radius samples around, in metres: above 0
    in gullies and hollows, below 0 on ridges and knolls."""
    return box_blur(h, radius) - box_blur(h, max(radius // 4, 1))


def drainage_area(h, spacing, work):
    """The area (square metres) that drains through every sample of @p h, routed as the range's growth routes its
    rivers (stream_power.exe with no erosion): the gullies and the streams."""
    n = h.shape[0]
    files = [os.path.join(work, name) for name in ('area_in.f32', 'area_out.f32', 'area.f32')]
    h.astype(np.float32).tofile(files[0])
    subprocess.check_call([build_tool('stream_power', work), files[0], str(n), str(spacing), '1', '0', '0.5', '1000',
                           files[1], files[2]])
    return np.fromfile(files[2], dtype=np.float32).reshape(n, n)


def wetness(area, spacing):
    """The drainage area as 0 on ridges to 1 down the largest streams (log scale)."""
    a = np.log1p(area / (spacing * spacing))
    return a / max(float(np.percentile(a, 99.9)), 1e-6)


# The painted layers, in the order Terrain Paint applies them over the first (Meadow). The far range also paints the
# Conifer Canopy (FAR_LAYERS): its forests are too far for trees.
LAYERS = ['Meadow', 'Alpine Grass', 'Grassy Rock', 'Dirt', 'Gravel', 'Shore Sand', 'Scree', 'Cliff', 'Snow']
FAR_LAYERS = LAYERS + ['Conifer Canopy']
# The painting's own random numbers: the same with or without the heights' generation before it.
PAINT_SEED = SEED + 101
# Degrees: grass holds on slopes up to about GRASS_SLOPE (its ledges beyond), bare rock takes over between the
# CLIFF_SLOPE pair. The ranges are steep: their median slope is near 50 degrees at the sample spacing.
GRASS_SLOPE = 46.0
CLIFF_SLOPE = (50.0, 60.0)
FAR_CLIFF_SLOPE = (52.0, 62.0)


def layer_shares(h, flow, deposit, area, rng, spacing):
    """Each layer's share of every sample, the shares of all layers summing to 1. Grass holds on every slope up to
    about 34 degrees as high as the mountains go, so ledges and shoulders stay green between the rock; bare rock
    takes the steep faces alone, screes gather under the cliffs and down the steep gullies, and snow lies only in
    the high, shaded hollows."""
    n = h.shape[0]
    s = blur(slope_degrees(h, spacing), 1)
    wet = blur(np.log1p(flow), 2)
    wet = wet / max(wet.max(), 1e-6)
    gully = blur(wetness(area, spacing), 1)
    sediment = blur(np.log1p(deposit * 4.0), 2)
    sediment = sediment / max(np.percentile(sediment, 99.5), 1e-6)
    hollow = hollows(h, spacing, 8)
    patches = fbm(n, 24, 4, rng)
    large = fbm(n, 5, 3, rng)
    edges = fbm(n, 96, 3, rng)
    alt = h + 30.0 * large
    gy, _ = np.gradient(h, spacing)
    north_facing = np.clip(gy, -1.0, 1.0)  # rows run south: a rise to the north is a positive gy
    shares = {}
    flat = smoothstep(26.0, 14.0, s)
    # The steepest faces are bare rock, their edges ragged.
    steep = s + 4.0 * edges
    cliff = smoothstep(CLIFF_SLOPE[0], CLIFF_SLOPE[1], steep)
    shares['Cliff'] = cliff
    # Below the faces rockfall builds screes, and the steep gullies run with them.
    under_cliffs = smoothstep(0.08, 0.35, box_blur(cliff, 12))
    shares['Scree'] = (under_cliffs * smoothstep(24.0, 32.0, s) * smoothstep(54.0, 46.0, s) * 0.8 +
                       smoothstep(0.55, 0.8, gully) * smoothstep(30.0, 38.0, s) * smoothstep(58.0, 50.0, s) * 0.8 +
                       0.6 * smoothstep(0.35, 0.75, sediment) * smoothstep(12.0, 22.0, s))
    # Grass on the ledges of the rock; up to the tops wherever soil holds.
    shares['Grassy Rock'] = smoothstep(GRASS_SLOPE - 10.0, GRASS_SLOPE, steep) * smoothstep(CLIFF_SLOPE[1] + 2.0, CLIFF_SLOPE[0], steep)
    shares['Meadow'] = flat * smoothstep(300.0, 200.0, alt) * smoothstep(-0.3, 0.2, patches + 0.2)
    shares['Alpine Grass'] = (smoothstep(GRASS_SLOPE, GRASS_SLOPE - 10.0, steep) * smoothstep(170.0, 260.0, alt) +
                              0.25 * flat * smoothstep(0.1, 0.5, patches))
    # Gullies wear the grass down to earth; only the main streams run over gravel.
    shares['Dirt'] = 0.45 * smoothstep(0.42, 0.7, wet) * smoothstep(30.0, 15.0, s) * smoothstep(LAKE_LEVEL + 2.0, LAKE_LEVEL + 6.0, h)
    shares['Gravel'] = smoothstep(0.78, 0.95, wet) * smoothstep(LAKE_LEVEL + 0.5, LAKE_LEVEL + 3.0, h) + 0.5 * smoothstep(0.6, 0.95, sediment) * smoothstep(25.0, 10.0, s)
    shares['Shore Sand'] = smoothstep(LAKE_LEVEL + 3.0, LAKE_LEVEL + 0.8, h)
    # Snow outlasts the summer only in the high hollows the sun reaches least.
    shaded = alt + 70.0 * north_facing + 25.0 * patches
    shares['Snow'] = (smoothstep(520.0, 580.0, shaded) * smoothstep(0.5, 3.0, hollow) * smoothstep(0.3, 0.55, gully) *
                      smoothstep(56.0, 42.0, s) * 1.4)
    total = np.zeros_like(h)
    for name in LAYERS:
        shares[name] = np.clip(shares[name], 0.0, None)
        total += shares[name]
    # The meadow fills whatever nothing else takes.
    shares['Meadow'] += np.clip(1.0 - total, 0.0, None)
    total = sum(shares[name] for name in LAYERS)
    for name in LAYERS:
        shares[name] = shares[name] / np.maximum(total, 1e-6)
    return shares, s, wet


def paint_weights(shares, order=LAYERS):
    """The weight each Terrain Paint gives its layer, applied in @p order after the first: a later paint takes its
    weight's share from every layer painted before it, so a layer's paint is its share of what the later ones leave."""
    weights = {}
    later = np.zeros_like(shares[order[0]])
    for name in reversed(order[1:]):
        weights[name] = np.clip(shares[name] / np.maximum(1.0 - later, 1e-6), 0.0, 1.0)
        later += shares[name]
    return weights


def place_plants(h, s, wet, shares, rng, spacing):
    """Trees in the forest belt, shrubs at its edges, rocks on screes and meadows, grass near the lake."""
    n = h.shape[0]
    forest = fbm(n, 10, 4, rng)
    plants = {'trees': [], 'shrubs': [], 'rocks': [], 'grass': []}

    def scatter(kind, cell, chance, limit):
        count = 0
        for z0 in range(0, n - cell, cell):
            for x0 in range(0, n - cell, cell):
                x = x0 + rng.uniform(0, cell)
                z = z0 + rng.uniform(0, cell)
                ix, iz = int(x), int(z)
                if rng.uniform() < chance(iz, ix):
                    height = float(h[iz, ix])
                    # Grid rows run from the north edge: world z grows to the north.
                    world_z = (n - 1 - z) * spacing
                    plants[kind].append({'x': round(x * spacing, 2), 'z': round(world_z, 2), 'y': round(height, 2),
                                         'yaw': round(rng.uniform(0, 360), 1), 'scale': round(rng.uniform(0.8, 1.25), 3),
                                         'variant': int(rng.integers(0, 1 << 16))})
                    count += 1
                    if count >= limit:
                        return

    def tree_chance(iz, ix):
        height = h[iz, ix]
        if height < LAKE_LEVEL + 3.0 or s[iz, ix] > 33.0 or wet[iz, ix] > 0.6:
            return 0.0
        belt = smoothstep(LAKE_LEVEL + 3.0, LAKE_LEVEL + 15.0, height) * smoothstep(400.0, 330.0, height)
        return float(belt * smoothstep(-0.15, 0.25, forest[iz, ix]) * 0.9)

    def shrub_chance(iz, ix):
        height = h[iz, ix]
        if height < LAKE_LEVEL + 1.5 or s[iz, ix] > 35.0:
            return 0.0
        edge = 1.0 - abs(float(forest[iz, ix]) - 0.0) * 4.0
        return float(max(edge, 0.0) * smoothstep(440.0, 360.0, height) * 0.5)

    def rock_chance(iz, ix):
        if h[iz, ix] < LAKE_LEVEL:
            return 0.0
        return float(0.5 * shares['Scree'][iz, ix] + 0.05 * shares['Meadow'][iz, ix] + 0.2 * shares['Grassy Rock'][iz, ix])

    scatter('trees', 9, tree_chance, 9000)
    scatter('shrubs', 12, shrub_chance, 3000)
    scatter('rocks', 22, rock_chance, 900)
    return plants


def save_png16(path, values):
    from PIL import Image
    img = Image.fromarray(values.astype(np.uint16), mode='I;16')
    img.save(path)


def save_png8(path, values):
    from PIL import Image
    Image.fromarray(np.clip(values * 255.0 + 0.5, 0, 255).astype(np.uint8), mode='L').save(path)


def save_preview(path, h, shares, layers=None):
    from PIL import Image
    gy, gx = np.gradient(h)
    shade = np.clip(0.5 + (gx * -0.6 + gy * -0.6) * 0.6 / (1.0 + np.sqrt(gx * gx + gy * gy)), 0.0, 1.0)
    colors = {'Meadow': (0.36, 0.45, 0.2), 'Alpine Grass': (0.5, 0.52, 0.3), 'Grassy Rock': (0.45, 0.45, 0.38),
              'Dirt': (0.4, 0.32, 0.22), 'Gravel': (0.55, 0.53, 0.5), 'Shore Sand': (0.7, 0.64, 0.5),
              'Scree': (0.52, 0.5, 0.47), 'Cliff': (0.38, 0.37, 0.36), 'Snow': (0.95, 0.96, 0.98),
              'Conifer Canopy': (0.12, 0.2, 0.1)}
    rgb = np.zeros(h.shape + (3,))
    for name in layers or LAYERS:
        rgb += shares[name][..., None] * np.array(colors[name])
    water = h < LAKE_LEVEL
    rgb[water] = rgb[water] * 0.3 + np.array([0.1, 0.25, 0.35]) * 0.7
    rgb *= (0.35 + 0.9 * shade)[..., None]
    Image.fromarray(np.clip(rgb * 255, 0, 255).astype(np.uint8)).resize((1024, 1024)).save(path)


# The far range: a coarse terrain around the valley, out to the horizon.
FAR_SIZE = 8192.0
FAR_SAMPLES = 1025
FAR_HEIGHT_MIN = -100.0
FAR_HEIGHT_MAX = 2600.0
# Where the two terrains meet (stitch): the valley's ground within RIM_BAND metres of its edge eases onto the far
# range's grid, so on the edge itself the two draw the same line; the far range's edge sits FAR_SEAM_LIFT (one of its
# stored steps) above it, so the rounding of the two images never opens a crack; and under the valley the far range
# keeps FAR_TUCK below the valley's lowest ground around each of its samples, where a hole cuts the rest away.
RIM_BAND = 16.0
# Outside the valley the far range starts from the valley's edge and hands over to its ranges within this many metres.
FAR_EDGE_HANDOVER = 150.0
FAR_SEAM_LIFT = (FAR_HEIGHT_MAX - FAR_HEIGHT_MIN) / 65535.0
FAR_TUCK = 4.0


def sample_near(h, x, z, spacing):
    """The valley's heights at world x and z (arrays), the nearest edge's where they lie outside it."""
    n = h.shape[0]
    gx = np.clip(x / spacing, 0.0, n - 1.001)
    # Rows run from the north edge.
    gz = np.clip((n - 1) - z / spacing, 0.0, n - 1.001)
    ix = gx.astype(np.int64)
    iz = gz.astype(np.int64)
    fx = gx - ix
    fz = gz - iz
    a = h[iz, ix] * (1 - fx) + h[iz, ix + 1] * fx
    b = h[iz + 1, ix] * (1 - fx) + h[iz + 1, ix + 1] * fx
    return a * (1 - fz) + b * fz


def far_grid(n, step):
    """World x and z of the far range's n x n samples, @p step metres apart, rows from the north edge."""
    start = 1024.0 - FAR_SIZE * 0.5
    x = start + np.arange(n)[None, :] * step
    z = start + (n - 1 - np.arange(n))[:, None] * step
    return np.broadcast_to(x, (n, n)), np.broadcast_to(z, (n, n))


def far_surface(values, step, x, z):
    """The far range's ground over its samples @p values (rows from the north edge, @p step metres apart) at world x
    and z (arrays), as its terrain draws it at full detail: each cell split along its diagonal from (1, 0) to (0, 1),
    x east and z north."""
    n = values.shape[0]
    start = 1024.0 - FAR_SIZE * 0.5
    gx = np.clip((x - start) / step, 0.0, n - 1.001)
    gz = np.clip((z - start) / step, 0.0, n - 1.001)
    ix = gx.astype(np.int64)
    iz = gz.astype(np.int64)
    fx = gx - ix
    fz = gz - iz
    # The cell's southern samples, rows counting from the north edge.
    row = (n - 1) - iz
    h00 = values[row, ix]
    h10 = values[row, ix + 1]
    h01 = values[row - 1, ix]
    h11 = values[row - 1, ix + 1]
    low = h00 + (h10 - h00) * fx + (h01 - h00) * fz
    high = h11 + (h01 - h11) * (1.0 - fx) + (h10 - h11) * (1.0 - fz)
    return np.where(fx + fz <= 1.0, low, high)


def outside_distance(x, z):
    """How far world x and z (arrays) lie outside the valley, 0 inside it."""
    return np.sqrt(np.maximum(np.maximum(-x, x - 2048.0), 0.0) ** 2 + np.maximum(np.maximum(-z, z - 2048.0), 0.0) ** 2)


def even_border(h):
    """@p h (rows from the north edge) with its outermost samples on the slope of the two rows inside them. The
    erosion's droplets never reach them, so they would keep the ground from before it, a wall along every edge."""
    out = h.astype(np.float32).copy()
    out[0, :] = 2.0 * out[1, :] - out[2, :]
    out[-1, :] = 2.0 * out[-2, :] - out[-3, :]
    out[:, 0] = 2.0 * out[:, 1] - out[:, 2]
    out[:, -1] = 2.0 * out[:, -2] - out[:, -3]
    return np.clip(out, HEIGHT_MIN, HEIGHT_MAX).astype(np.float32)


def carry_border(far, step, change, spacing):
    """@p far with @p change of the valley's ground (rows from the north edge) at its edge carried outward as
    far_heights carries the edge, fading over FAR_EDGE_HANDOVER metres."""
    x, z = far_grid(far.shape[0], step)
    outside = outside_distance(x, z)
    weight = np.where(outside > 0.0, 1.0 - smoothstep(0.0, FAR_EDGE_HANDOVER, outside), 0.0)
    carried = far + sample_near(change, x, z, spacing) * weight
    return np.clip(carried, FAR_HEIGHT_MIN, FAR_HEIGHT_MAX).astype(np.float32)


def lowest_around(h, reach):
    """The lowest of @p h within @p reach samples each way of every sample, the edges held."""
    padded = np.pad(h, reach, mode='edge')
    rows = sliding_window_view(padded, 2 * reach + 1, axis=0).min(axis=-1)
    return sliding_window_view(rows, 2 * reach + 1, axis=1).min(axis=-1)


def stitch(h, spacing, far, step):
    """Joins the valley's ground @p h (rows from the north edge, @p spacing metres apart) and the far range's @p far
    where they meet (RIM_BAND, FAR_SEAM_LIFT, FAR_TUCK). Returns both."""
    n = h.shape[0]
    x, z = far_grid(far.shape[0], step)
    inside = (x >= 0.0) & (x <= 2048.0) & (z >= 0.0) & (z <= 2048.0)
    on_edge = inside & ((x <= 0.0) | (x >= 2048.0) | (z <= 0.0) | (z >= 2048.0))
    # The valley's rim eases onto the far range's grid over the valley's own ground, averaged over half a far cell
    # each way (a tent filter), so the grid's triangles cut the rim's ridges as much as they fill its gullies.
    half = max(int(round(step / spacing / 4.0)), 1)
    averaged = box_blur(box_blur(h, half), half)
    coarse = np.where(inside, sample_near(averaged, x, z, spacing), far)
    rows, cols = np.mgrid[0:n, 0:n]
    vx = cols * spacing
    vz = (n - 1 - rows) * spacing
    rim = np.minimum(np.minimum(vx, 2048.0 - vx), np.minimum(vz, 2048.0 - vz))
    band = rim < RIM_BAND
    keep = smoothstep(0.0, RIM_BAND, rim[band])
    joined = h.copy()
    joined[band] = (far_surface(coarse, step, vx[band], vz[band]) * (1.0 - keep) + h[band] * keep).astype(np.float32)
    joined = np.clip(joined, HEIGHT_MIN, HEIGHT_MAX).astype(np.float32)
    # The far range meets the valley's edge a stored step above it, and keeps below its ground inside.
    lowest = lowest_around(joined, int(round(step / spacing)))
    col = np.clip(np.rint(x / spacing), 0, n - 1).astype(np.int64)
    row = np.clip(np.rint((n - 1) - z / spacing), 0, n - 1).astype(np.int64)
    edge = sample_near(joined, x, z, spacing) + FAR_SEAM_LIFT
    under = lowest[row, col] - FAR_TUCK
    tucked = np.where(on_edge, edge, np.where(inside, under, far))
    return joined, np.clip(tucked, FAR_HEIGHT_MIN, FAR_HEIGHT_MAX).astype(np.float32)


def far_heights(h, spacing, rng, work):
    """The far range's heights, rows from the north edge: the valley's edge carried outward and rising into ranges,
    the valley itself continuing north and south out of it, eroded into drainage valleys and ridges away from the
    valley's edge. Also returns the spacing and the erosion's deposit (screes and fans)."""
    n = FAR_SAMPLES
    step = FAR_SIZE / (n - 1)
    x, z = far_grid(n, step)
    near = sample_near(h, x, z, spacing)
    outside = outside_distance(x, z)
    warp = (fbm(n, 3, 3, rng) * n * 0.04, fbm(n, 3, 3, rng) * n * 0.04)
    ranges = ridged(n, 6, 6, rng, warp)
    # The valley runs on north and south beyond the detailed ground between the ranges, and ends at passes a
    # kilometre and more out, so every view along it ends in mountains.
    beyond = np.abs(z - 1024.0) - 1024.0
    valley = (np.exp(-((x - 1024.0 - 120.0 * np.sin(z / 900.0)) / 380.0) ** 2) * smoothstep(0.0, 500.0, beyond) *
              smoothstep(2400.0, 1300.0, beyond))
    rise = smoothstep(0.0, 2200.0, outside)
    mountains = 160.0 + ranges * (300.0 + 1300.0 * rise) * (1.0 - 0.85 * valley) + 400.0 * smoothstep(1500.0, 3000.0, outside)
    floor = near * (1.0 - smoothstep(0.0, 900.0, outside)) + 60.0 * smoothstep(0.0, 900.0, outside)
    # The valley's edge hands over to the ranges within a short way: carried far out, its heights would stand as
    # straight ridges square to the edge.
    blend = smoothstep(0.0, FAR_EDGE_HANDOVER, outside)
    heights = (near * (1.0 - blend) + (floor * valley + mountains * (1.0 - valley)) * blend).astype(np.float32)
    # Eroded away from the valley's edge, so the two terrains still meet there.
    eroded = smoothstep(40.0, 450.0, outside).astype(np.float32)
    cell, iterations, k = FAR_RANGE_GROWTH
    heights = grow_range(heights, cell, cell * step, iterations, k, work, eroded)
    # Rock and scree a few metres across that the growth's grid is too coarse for, rougher on the steeps.
    heights = settle(heights, step, FAR_TALUS, 40, eroded)
    s = slope_degrees(heights, step)
    heights = heights + (fbm(n, n // 16, 3, rng) * (2.0 + 6.0 * smoothstep(20.0, 40.0, s)) * eroded).astype(np.float32)
    # Screes and fans where the hillsides meet the valley floors.
    deposit = (smoothstep(32.0, 18.0, s) * smoothstep(8.0, 18.0, s) * eroded).astype(np.float32)
    # Where it meets the valley, stitch takes over.
    return np.clip(heights, FAR_HEIGHT_MIN, FAR_HEIGHT_MAX).astype(np.float32), step, deposit


# The far range's forests: up to about FOREST_LINE (the generator's heights), higher on the sunny slopes, on ground
# gentler than FOREST_SLOPE degrees, with a belt of dwarf pine above. Grass holds up to ALPINE_LINE, snow from
# SNOW_LINE (lower on the shaded slopes), and in the high hollows from HOLLOW_SNOW_LINE.
FOREST_LINE = 700.0
FOREST_SLOPE = 46.0
ALPINE_LINE = 1550.0
SNOW_LINE = 1450.0
HOLLOW_SNOW_LINE = 950.0


def far_shares(heights, step, rng, area):
    """The far range's layers: conifer forest over the lower slopes, broken by the avalanche tracks down the gullies,
    dwarf pine and grass above it up to the high ground, bare rock on the steep faces, screes under the cliffs and
    down the gullies, stream gravel in the valley floors, snow fields on the highest ground and snow in the hollows."""
    n = heights.shape[0]
    s = slope_degrees(heights, step)
    patches = fbm(n, 12, 3, rng)
    large = fbm(n, 4, 3, rng)
    edges = fbm(n, 160, 3, rng)
    gy, _ = np.gradient(heights, step)
    north_facing = np.clip(gy, -1.0, 1.0)
    gully = blur(wetness(area, step), 1)
    hollow = hollows(heights, step, 6)
    alt = heights + 60.0 * large
    steep = s + 4.0 * edges
    shares = {name: np.zeros_like(heights) for name in FAR_LAYERS}
    cliff = smoothstep(FAR_CLIFF_SLOPE[0], FAR_CLIFF_SLOPE[1], steep)
    shares['Cliff'] = cliff
    under_cliffs = smoothstep(0.08, 0.35, box_blur(cliff, 5))
    shares['Scree'] = (under_cliffs * smoothstep(24.0, 32.0, s) * smoothstep(54.0, 46.0, s) * 0.8 +
                       smoothstep(0.5, 0.75, gully) * smoothstep(30.0, 38.0, s) * smoothstep(60.0, 52.0, s) * 0.9 +
                       smoothstep(ALPINE_LINE - 100.0, ALPINE_LINE + 150.0, alt) * smoothstep(50.0, 38.0, s) * 0.8)
    shares['Grassy Rock'] = (smoothstep(GRASS_SLOPE - 8.0, GRASS_SLOPE + 2.0, steep) * smoothstep(FAR_CLIFF_SLOPE[1] + 2.0, FAR_CLIFF_SLOPE[0], steep) *
                             smoothstep(ALPINE_LINE + 350.0, ALPINE_LINE, alt))
    shares['Alpine Grass'] = smoothstep(GRASS_SLOPE + 2.0, GRASS_SLOPE - 8.0, steep) * smoothstep(ALPINE_LINE + 150.0, ALPINE_LINE - 100.0, alt)
    shares['Gravel'] = smoothstep(0.82, 0.95, gully) * smoothstep(18.0, 8.0, s)
    # The forest climbs higher on the sunny slopes, leaves the avalanche tracks to grass, and ends in a ragged line.
    forest_line = FOREST_LINE + 90.0 * patches - 70.0 * north_facing
    tracks = smoothstep(0.45, 0.65, gully) * smoothstep(22.0, 30.0, s)
    forest = smoothstep(forest_line + 40.0, forest_line - 80.0, alt) * smoothstep(FOREST_SLOPE + 2.0, FOREST_SLOPE - 6.0, steep)
    dwarf_pine = (smoothstep(forest_line + 260.0, forest_line + 40.0, alt) * smoothstep(GRASS_SLOPE, GRASS_SLOPE - 8.0, steep) *
                  smoothstep(0.05, 0.4, patches + 0.4 * edges) * 0.7)
    canopy = np.maximum(forest * smoothstep(-0.45, -0.05, edges + 0.6 * patches), dwarf_pine) * (1.0 - tracks)
    shares['Conifer Canopy'] = canopy * 2.0
    # Snow: fields on the highest ground, and the high hollows and gullies the sun reaches least.
    shaded = alt + 160.0 * north_facing + 90.0 * patches
    shares['Snow'] = (smoothstep(SNOW_LINE, SNOW_LINE + 150.0, shaded) * smoothstep(62.0, 50.0, s) * 1.5 +
                      smoothstep(HOLLOW_SNOW_LINE, HOLLOW_SNOW_LINE + 200.0, shaded) * smoothstep(0.5, 4.0, hollow) *
                      smoothstep(0.25, 0.5, gully) * smoothstep(60.0, 45.0, s) * 2.0)
    # What nothing else takes is meadow low down and rock debris high up.
    total = sum(shares[name] for name in FAR_LAYERS)
    rest = np.clip(1.0 - total, 0.0, None)
    shares['Meadow'] = rest * smoothstep(ALPINE_LINE, ALPINE_LINE - 300.0, alt)
    shares['Scree'] += rest * smoothstep(ALPINE_LINE - 300.0, ALPINE_LINE, alt)
    total = sum(shares[name] for name in FAR_LAYERS)
    for name in FAR_LAYERS:
        shares[name] = shares[name] / np.maximum(total, 1e-6)
    return shares, s, gully


# The macro tint: one colour over the far range's square, MACRO_SIZE pixels a side, that the terrain material
# multiplies the layers by (its values are half the factor, so 0.5 leaves a layer as it is). Rock varies in tone from
# one mountain to the next and warmer or cooler between them, water streaks it dark down the gullies, grass dries
# yellow on the sunny high slopes and stays lush on the shaded low ones, and every kind of ground is mottled.
MACRO_SIZE = 2048


def sample_far(a, size):
    """@p a (the far grid) at @p size samples a side over the same square."""
    return bilinear_up(a.astype(np.float32), size) if size != a.shape[0] else a


def macro_tint(far, far_step, far_shares_map, far_slope, far_gully, h, near_shares, near_slope, near_gully, spacing, rng):
    """The tint image (MACRO_SIZE square, rows from the north edge) over the far range's square."""
    m = MACRO_SIZE
    metres = FAR_SIZE / m
    rock = sample_far(far_shares_map['Cliff'] + 0.7 * far_shares_map['Scree'] + 0.5 * far_shares_map['Grassy Rock'], m)
    grass = sample_far(far_shares_map['Alpine Grass'] + far_shares_map['Meadow'] + 0.5 * far_shares_map['Grassy Rock'], m)
    canopy = sample_far(far_shares_map['Conifer Canopy'], m)
    slope = sample_far(far_slope, m)
    gully = sample_far(far_gully, m)
    heights = sample_far(far, m)
    gy, _ = np.gradient(heights, metres)
    north_facing = np.clip(gy, -1.0, 1.0)
    # The valley's own square from its finer ground.
    x0 = int(round((0.0 - (1024.0 - FAR_SIZE * 0.5)) / metres))
    z_top = int(round((FAR_SIZE - (2048.0 - (1024.0 - FAR_SIZE * 0.5))) / metres))
    k = int(round(2048.0 / metres))
    step = int(round(metres / spacing))
    def down(a):
        return box_down(a.astype(np.float32), step)[:k, :k] if step > 1 else a[:k, :k]
    near_rock = near_shares['Cliff'] + 0.7 * near_shares['Scree'] + 0.5 * near_shares['Grassy Rock']
    near_grass = near_shares['Alpine Grass'] + near_shares['Meadow'] + 0.5 * near_shares['Grassy Rock']
    for target, value in ((rock, near_rock), (grass, near_grass), (slope, near_slope), (gully, near_gully), (heights, h)):
        target[z_top:z_top + k, x0:x0 + k] = down(value)
    canopy[z_top:z_top + k, x0:x0 + k] = 0.0
    gy, _ = np.gradient(heights, metres)
    north_facing = np.clip(gy, -1.0, 1.0)
    rock = np.clip(rock, 0.0, 1.0)[..., None]
    grass = np.clip(grass, 0.0, 1.0)[..., None]
    canopy = np.clip(canopy, 0.0, 1.0)[..., None]
    geology = fbm(m, 4, 3, rng)[..., None]
    tone = fbm(m, 14, 3, rng)[..., None]
    mottle = fbm(m, 160, 3, rng)[..., None]
    # Rock: cooler grey or warmer, iron-stained granite by the mountain, lighter or darker by the face, and dark
    # where water runs down the steep gullies.
    cool = np.array([0.9, 0.95, 1.03])
    warm = np.array([1.06, 1.0, 0.92])
    rock_colour = cool + (warm - cool) * smoothstep(-0.35, 0.35, geology)
    rock_colour = rock_colour * (0.95 + 0.17 * tone)
    streaks = (smoothstep(0.3, 0.6, gully) * smoothstep(30.0, 45.0, slope))[..., None]
    rock_colour = rock_colour * (1.0 - 0.35 * streaks)
    # Grass: yellowing on the sunny high slopes, lush on the shaded low ones.
    dry = (smoothstep(400.0, 1400.0, heights) * smoothstep(0.3, -0.6, north_facing))[..., None]
    lush = (smoothstep(700.0, 200.0, heights) * smoothstep(-0.2, 0.6, north_facing))[..., None]
    grass_colour = (1.0 + dry * (np.array([1.07, 1.03, 0.88]) - 1.0) + lush * (np.array([0.9, 1.0, 0.88]) - 1.0)) * (1.0 + 0.1 * tone)
    # Forest: darker on the shaded slopes.
    forest_colour = np.ones(3) * (1.0 - 0.12 * smoothstep(-0.2, 0.6, north_facing))[..., None]
    rest = np.clip(1.0 - rock - grass - canopy, 0.0, 1.0)
    colour = rock * rock_colour + grass * grass_colour + canopy * forest_colour + rest
    colour = colour * (1.0 + 0.08 * mottle)
    return np.clip(colour * 0.5, 0.0, 1.0)


def save_png_rgb(path, values):
    from PIL import Image
    Image.fromarray(np.clip(values * 255.0 + 0.5, 0, 255).astype(np.uint8), mode='RGB').save(path)


def to_world(plants):
    """@p plants with their heights measured from WORLD_ZERO."""
    for items in plants.values():
        for item in items:
            item['y'] = round(item['y'] - WORLD_ZERO, 2)
    return plants


def load_png16(path, low, high):
    from PIL import Image
    values = np.array(Image.open(path), dtype=np.float64)
    return (values / 65535.0 * (high - low) + low).astype(np.float32)


def paint(out, shape, h, flow, deposit, far, far_step, spacing, preview):
    """Paints both terrains' layers over @p h and @p far and writes their weight images and the macro tint; returns
    the far range's painted layers and the near ones' shares and slopes (plants grow by them)."""
    rng = np.random.default_rng(PAINT_SEED)
    area = drainage_area(h, spacing, out)
    shares, s, wet = layer_shares(h, flow, deposit, area, rng, spacing)
    weights = paint_weights(shares)
    for name in LAYERS[1:]:
        save_png8(os.path.join(shape, 'Paint_%s.png' % name.replace(' ', '_')), weights[name])
    far_area = drainage_area(far, far_step, out)
    far_map, far_slope, far_gully = far_shares(far, far_step, rng, far_area)
    far_weights = paint_weights(far_map, FAR_LAYERS)
    far_layers = [name for name in FAR_LAYERS[1:] if far_weights[name].max() > 0.01]
    for name in far_layers:
        save_png8(os.path.join(shape, 'Far_Paint_%s.png' % name.replace(' ', '_')), far_weights[name])
    near_gully = blur(wetness(area, spacing), 1)
    tint = macro_tint(far, far_step, far_map, far_slope, far_gully, h, shares, s, near_gully, spacing, rng)
    save_png_rgb(os.path.join(shape, 'Macro_Tint.png'), tint)
    if preview:
        save_preview(os.path.join(out, 'preview.png'), h, shares)
        save_preview(os.path.join(out, 'preview_far.png'), far, far_map, FAR_LAYERS)
        save_png_rgb(os.path.join(out, 'preview_tint.png'), np.clip(tint * 1.0, 0.0, 1.0)[::2, ::2])
    return far_layers, shares, s, wet


def far_info(far_step, far_layers):
    return {'size_m': FAR_SIZE, 'samples': FAR_SAMPLES, 'spacing': far_step, 'height_min': FAR_HEIGHT_MIN - WORLD_ZERO,
            'height_max': FAR_HEIGHT_MAX - WORLD_ZERO, 'origin': [1024.0 - FAR_SIZE * 0.5, 1024.0 - FAR_SIZE * 0.5],
            'layers': far_layers}


def paint_only(out):
    """Paints the layers again over the heights in data/Terrain/Shape."""
    shape = os.path.normpath(os.path.join(HERE, '..', '..', 'data', 'Terrain', 'Shape'))
    info = json.load(open(os.path.join(out, 'terrain.json')))
    n = info['samples']
    spacing = info['spacing']
    h = load_png16(os.path.join(shape, 'Heights.png'), HEIGHT_MIN, HEIGHT_MAX)
    far = load_png16(os.path.join(shape, 'Far_Heights.png'), FAR_HEIGHT_MIN, FAR_HEIGHT_MAX)
    flow = np.fromfile(os.path.join(out, 'flow.f32'), dtype=np.float32).reshape(n, n)
    deposit = np.fromfile(os.path.join(out, 'deposit.f32'), dtype=np.float32).reshape(n, n)
    far_step = FAR_SIZE / (FAR_SAMPLES - 1)
    # Images are written over in place, so the editor keeps their ids and the paints that read them.
    far_layers, _, _, _ = paint(out, shape, h, flow, deposit, far, far_step, spacing, '--preview' in sys.argv)
    for name in FAR_LAYERS[1:]:
        stale = os.path.join(shape, 'Far_Paint_%s.png' % name.replace(' ', '_'))
        if name not in far_layers and os.path.exists(stale):
            os.remove(stale)
            if os.path.exists(stale + '.meta'):
                os.remove(stale + '.meta')
    info['layers'] = LAYERS
    info['far'] = far_info(far_step, far_layers)
    json.dump(info, open(os.path.join(out, 'terrain.json'), 'w'), indent=1)
    print(json.dumps(info['far'], indent=1))


def save_heights(shape, h, far):
    """Writes the valley's and the far range's heights into @p shape (over the images there, which keeps their ids)."""
    save_png16(os.path.join(shape, 'Heights.png'), (h - HEIGHT_MIN) / (HEIGHT_MAX - HEIGHT_MIN) * 65535.0 + 0.5)
    save_png16(os.path.join(shape, 'Far_Heights.png'), (far - FAR_HEIGHT_MIN) / (FAR_HEIGHT_MAX - FAR_HEIGHT_MIN) * 65535.0 + 0.5)


def stitch_only(out):
    """Evens the valley's border in data/Terrain/Shape (the far range follows it outward) and stitches the two
    terrains where they meet, and moves the generator's plants on the valley's rim (out/plants.json) by as much as
    their ground moved."""
    shape = os.path.normpath(os.path.join(HERE, '..', '..', 'data', 'Terrain', 'Shape'))
    h = load_png16(os.path.join(shape, 'Heights.png'), HEIGHT_MIN, HEIGHT_MAX)
    far = load_png16(os.path.join(shape, 'Far_Heights.png'), FAR_HEIGHT_MIN, FAR_HEIGHT_MAX)
    spacing = 2048.0 / (h.shape[0] - 1)
    step = FAR_SIZE / (FAR_SAMPLES - 1)
    evened = even_border(h)
    joined, tucked = stitch(evened, spacing, carry_border(far, step, evened - h, spacing), step)
    save_heights(shape, joined, tucked)
    plants_path = os.path.join(out, 'plants.json')
    plants = json.load(open(plants_path))
    moved = 0
    for items in plants.values():
        for item in items:
            x, z = np.array([item['x']]), np.array([item['z']])
            change = float(sample_near(joined, x, z, spacing)[0] - sample_near(h, x, z, spacing)[0])
            if change != 0.0:
                item['y'] = round(item['y'] + change, 2)
                moved += 1
    json.dump(plants, open(plants_path, 'w'))
    print(json.dumps({'rim_change_m': [float((joined - h).min()), float((joined - h).max())], 'plants_moved': moved}))


def main():
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    if '--paint-only' in sys.argv:
        paint_only(out)
        return
    if '--stitch-only' in sys.argv:
        stitch_only(out)
        return
    n = arg('--size', 2049)
    droplets = arg('--droplets', 5000000)
    spacing = 2048.0 / (n - 1)
    rng = np.random.default_rng(SEED)
    h, _, valley_distance = base_heights(n, rng)
    # The mountains only: the valley floor, its lake and its forests keep their ground.
    mountains = smoothstep(1.15, 1.9, valley_distance).astype(np.float32)
    cell, iterations, k = RANGE_GROWTH
    h = grow_range(h, cell, cell * spacing, iterations, k, out, mountains)
    h, flow, deposit = erode(h, droplets, out)
    h = even_border(h)
    # Walking-scale detail the erosion grid is too coarse for: rough ground, rougher on steep rock.
    s = slope_degrees(h, spacing)
    detail = fbm(n, max(n // 12, 4), 3, rng) * (0.35 + 1.6 * smoothstep(25.0, 45.0, s))
    h = h + detail.astype(np.float32)
    h = np.clip(h, HEIGHT_MIN, HEIGHT_MAX)
    shape = os.path.normpath(os.path.join(HERE, '..', '..', 'data', 'Terrain', 'Shape'))
    os.makedirs(shape, exist_ok=True)
    far, far_step, _ = far_heights(h, spacing, rng, out)
    h, far = stitch(h, spacing, far, far_step)
    save_heights(shape, h, far)
    far_layers, shares, s, wet = paint(out, shape, h, flow, deposit, far, far_step, spacing, '--preview' in sys.argv)
    plants = to_world(place_plants(h, s, wet, shares, rng, spacing))
    json.dump(plants, open(os.path.join(out, 'plants.json'), 'w'))
    info = {'size_m': 2048.0, 'samples': n, 'spacing': spacing, 'height_min': HEIGHT_MIN - WORLD_ZERO,
            'height_max': HEIGHT_MAX - WORLD_ZERO, 'lake_level': LAKE_LEVEL - WORLD_ZERO, 'layers': LAYERS,
            'height_range': [float(h.min()) - WORLD_ZERO, float(h.max()) - WORLD_ZERO],
            'plants': {k: len(v) for k, v in plants.items()},
            'far': far_info(far_step, far_layers)}
    json.dump(info, open(os.path.join(out, 'terrain.json'), 'w'), indent=1)
    print(json.dumps(info, indent=1))


if __name__ == '__main__':
    main()
