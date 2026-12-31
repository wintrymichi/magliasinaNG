"""The pictures of the pavements (step stone_kerbs, 2026-12-31): the granite kerb stones and the asphalt of the pavements.

Drawn with numpy, no photograph, so they are ours for the BeamNG map and for the Godot game alike.

- STONE: STONES kerb stones of STONE_M m side by side (u along the kerb), and across (v, from the top of the picture) what the eye meets
  from the pavement to the road: TOP_M of sawn and flamed top, EDGE_M of rounded edge, the rest is the face over the road. The grey
  gneiss of the Ticino quarries (Riviera, Leventina, Onsernone): fine salt and pepper, dark mica in faint bands along the stone, each stone with a tone
  of its own, a joint of mortar between two, the lower face dirty from the road.
- WALK: the asphalt of a pavement. Finer than that of the road (0-4 mm) and closed, rolled by hand: soft unevenness, pale and dark
  clouds, a few hair cracks. WALK_M m, repeats both ways.

    python kerb_textures.py <folder>          (writes them there)
"""
import os
import sys

import numpy as np
from scipy.ndimage import gaussian_filter

from bld_textures import ao_map, aniso_noise, noise, normal_map, save, to8

STONES, STONE_M = 4, 1.0
STONE_PX = (2048, 256)                       # along, across
SPAN_M = STONES * STONE_M * STONE_PX[1] / STONE_PX[0]           # 0.5 m across
TOP_M, EDGE_M = 0.15, 0.03
JOINT_M = 0.008
STONE_TONE = (146.0, 145.0, 141.0)           # mean sRGB
WALK_M, WALK_PX = 3.0, 1024
WALK_TONE = (104.0, 103.5, 102.0)            # darker than the road's (132 in the Godot game), so that the pavement reads as another surface
SEED = 311


def _mean(col, tone):
    return np.clip(col * (np.asarray(tone, np.float32) / 255 / col.reshape(-1, 3).mean(0)), 0, 1)


def stone(dst):
    rng = np.random.default_rng(SEED)
    w, h = STONE_PX
    px = STONES * STONE_M / w
    x, y = np.meshgrid((np.arange(w) + 0.5) * px, (np.arange(h) + 0.5) * px)
    grain, speck = noise(h, w, 0.7, rng), noise(h, w, 1.0, rng)
    bands = aniso_noise(h, w, 2.5, 45, rng)                      # mica lies in layers
    cloud = noise(h, w, 28, rng)
    k = np.minimum((x / STONE_M).astype(int), STONES - 1)
    tone = np.array([1.00, 0.93, 1.06, 0.97])[k]
    warm = np.array([0.004, -0.006, 0.0, 0.010])[k]
    g = tone * (1 + 0.07 * grain + 0.05 * bands + 0.03 * cloud)
    g = np.where(speck > 1.25, g * 0.70, np.where(speck < -1.5, g * 1.16, g))         # biotite, quartz
    col = np.stack([g * (1 + warm), g, g * (0.97 - warm)], -1).astype(np.float32)
    hgt = 0.35 * grain + 0.3 * speck                             # mm
    # the joints between two stones, filled a little lower
    d = np.abs((x / STONE_M + 0.5) % 1.0 - 0.5) * STONE_M + 0.0012 * noise(h, w, 6, rng)
    joint = np.clip((JOINT_M / 2 + 0.002 - d) / 0.002, 0, 1)
    worn = np.exp(-(d / 0.012) ** 2)
    col *= (1 - 0.10 * worn)[..., None]
    col = col * (1 - joint[..., None]) + np.array([0.36, 0.35, 0.33]) * (1 + 0.08 * grain)[..., None] * joint[..., None]
    hgt = hgt - 4.0 * joint - 0.8 * worn
    # the edge is polished pale by tyres and shoes, the face below has the dirt of the road
    edge = np.exp(-((y - TOP_M - EDGE_M / 2) / 0.018) ** 2)
    foot = np.clip((y - TOP_M - EDGE_M - 0.02) / 0.12, 0, 1)
    inner = np.exp(-(y / 0.012) ** 2)                            # tar and dust where the asphalt meets the stone
    col *= (1 + 0.05 * edge - (0.26 + 0.05 * cloud) * foot - 0.35 * inner)[..., None]
    rough = 0.82 + 0.05 * grain - 0.10 * edge + 0.05 * foot
    save(os.path.join(dst, "t_kerb_stone_b.color.png"), to8(_mean(col, STONE_TONE)))
    save(os.path.join(dst, "t_kerb_stone_nm.normal.png"), normal_map(hgt, 0.7))
    save(os.path.join(dst, "t_kerb_stone_r.data.png"), to8(rough))


def walk(dst):
    rng = np.random.default_rng(SEED + 1)
    n = WALK_PX
    grain, chip, lumps = noise(n, n, 0.7, rng), noise(n, n, 1.3, rng), noise(n, n, 9, rng)
    cloud, wide = noise(n, n, 45, rng), noise(n, n, 140, rng)
    g = 1 + 0.045 * grain + 0.022 * chip + 0.015 * lumps + 0.03 * cloud + 0.03 * wide
    g = np.where(chip > 2.3, g * 1.14, np.where(chip < -2.2, g * 0.84, g))             # pale chips, open pores
    # hair cracks: the zero lines of a slow noise, only here and there
    slow = noise(n, n, 60, rng) + 0.10 * noise(n, n, 5, rng)
    gy, gx = np.gradient(slow)
    away = np.abs(slow) / np.maximum(np.hypot(gx, gy), 1e-4)
    crack = np.exp(-(away / 0.8) ** 2) * np.clip(1.6 * noise(n, n, 80, rng) - 1.1, 0, 1)
    g = g * (1 - 0.45 * crack)
    warm = 0.008 * wide
    col = np.stack([g * (1 + warm), g, g * (1 - warm)], -1).astype(np.float32)
    hgt = 0.25 * grain + 0.25 * chip + 0.9 * lumps - 2.0 * crack
    save(os.path.join(dst, "t_walk_b.color.png"), to8(_mean(col, WALK_TONE)))
    save(os.path.join(dst, "t_walk_nm.normal.png"), normal_map(hgt, 0.45))
    save(os.path.join(dst, "t_walk_r.data.png"), to8(np.clip(0.88 + 0.04 * grain - 0.03 * gaussian_filter(cloud, 4, mode="wrap"), 0, 1)))
    save(os.path.join(dst, "t_walk_ao.data.png"), ao_map(hgt, 3, 0.10))


def build(dst):
    stone(dst)
    walk(dst)


if __name__ == "__main__":
    build(sys.argv[1])
