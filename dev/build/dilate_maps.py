"""Bleeds the ambient occlusion of the vegetation's ARM maps (occlusion, roughness, metallic) out into their padding.

    python dilate_maps.py

Poly Haven's ARM maps fill the space between UV islands with occlusion 0 and metallic 0. A mip that averages an island
with that padding darkens its edges, and the coarse mips a distant plant samples turn small islands and seams black:
dark blocks on far trunks and rocks that sway with the wind. Padding (red and blue below PADDING_LEVEL), and the rim
of SMEARED_RIM texels JPEG smeared it into, takes the mean occlusion of the island texels next to it, ring by ring,
until none is left. Roughness (green) is already bled out and is kept. The maps are written back in place (JPEG quality
95), so the materials keep their keys; a map bled once has no padding left and is skipped.
"""
import glob
import os

import numpy as np
from PIL import Image

FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'data', 'Vegetation')
# A texel whose occlusion and metallic are both below this (0 to 255) is padding: JPEG noise stays under it, real
# occlusion of a surface does not reach it.
PADDING_LEVEL = 12
# The least share of padding texels for a map to be bled: maps without padding are left as they are.
MIN_PADDING_SHARE = 0.01
# Texels of an island this close to its padding are bled over too: JPEG smeared the black padding into them.
SMEARED_RIM = 4


def bleed(channel, padding):
    """@p channel with every padding texel given the mean of the filled texels around it, ring by ring outward."""
    values = channel.astype(np.float32)
    filled = ~padding
    while not filled.all():
        total = np.zeros_like(values)
        count = np.zeros_like(values)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dx == 0 and dy == 0:
                    continue
                shifted_values = np.roll(np.roll(values, dy, axis=0), dx, axis=1)
                shifted_filled = np.roll(np.roll(filled, dy, axis=0), dx, axis=1)
                total += np.where(shifted_filled, shifted_values, 0.0)
                count += shifted_filled
        ring = ~filled & (count > 0)
        if not ring.any():
            break
        values[ring] = total[ring] / count[ring]
        filled |= ring
    return np.clip(values + 0.5, 0, 255).astype(np.uint8)


def grow(mask, steps):
    """@p mask grown by @p steps texels in every direction."""
    grown = mask.copy()
    for _ in range(steps):
        step = grown.copy()
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                step |= np.roll(np.roll(grown, dy, axis=0), dx, axis=1)
        grown = step
    return grown


def main():
    for path in sorted(glob.glob(os.path.join(FOLDER, '*', 'textures', '*_arm_*.jpg'))):
        pixels = np.array(Image.open(path).convert('RGB'))
        padding = (pixels[..., 0] < PADDING_LEVEL) & (pixels[..., 2] < PADDING_LEVEL)
        share = padding.mean()
        if share < MIN_PADDING_SHARE:
            continue
        pixels[..., 0] = bleed(pixels[..., 0], grow(padding, SMEARED_RIM))
        Image.fromarray(pixels).save(path, quality=95)
        print('%5.1f%% padding bled: %s' % (share * 100.0, os.path.relpath(path, FOLDER)))


if __name__ == '__main__':
    main()
