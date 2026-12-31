"""The pictures of the pavements (step stone_kerbs, 2026-12-31): the granite kerb stones and the asphalt of the pavements.

Drawn with numpy, no photograph, so they are ours for the BeamNG map and for the Godot game alike.

- STONE: STONES kerb stones of STONE_M m side by side (u along the kerb), and across (v, from the top of the picture) what the eye meets
  from the pavement to the road: TOP_M of sawn and flamed top, EDGE_M of rounded edge, the rest is the face over the road. The grey
  gneiss of the Ticino quarries (Riviera, Leventina, Onsernone): fine salt and pepper, dark mica in faint bands along the stone, each stone with a tone
  of its own, a joint of mortar between two, the lower face dirty from the road.
  Under it, from GUTTER_AT m, the strip of a pavement along a house or a wall, GUTTER_M wide: asphalt that gets darker towards the wall, with
  the earth, leaves and moss that collect in the corner (nobody sweeps there).
- WALK: the asphalt of a pavement. Finer than that of the road (0-4 mm), rolled by hand in strips: joints right across it, repairs of
  trenches with sealed edges, hair cracks, chewing gum. No wide soft clouds: michi saw them as smears ("it's horrible", 2026-12-31). WALK_M m, repeats both ways; v runs along the kerb.
- YARD (step street_ground): the asphalt of forecourts and car parks. Older and paler than the road, coarse, laid in lanes LANE_M m wide with a sealed seam
  between two (along v), a few repairs with sealed edges, cracks filled with bitumen, oil. YARD_M m, repeats both ways.

    python kerb_textures.py <folder>          (writes them there)
"""
import os
import sys

import numpy as np

from bld_textures import ao_map, aniso_noise, noise, normal_map, save, to8

STONES, STONE_M = 4, 1.0
STONE_PX = (2048, 512)                       # along, across
SPAN_M = STONES * STONE_M * STONE_PX[1] / STONE_PX[0]           # 1 m across
FACE_M = 0.5                                 # m from the top of the picture: here the stone ends
GUTTER_AT, GUTTER_M = 0.62, 0.28
TOP_M, EDGE_M = 0.15, 0.03
JOINT_M = 0.008
STONE_TONE = (146.0, 145.0, 141.0)           # mean sRGB
WALK_M, WALK_PX = 6.0, 2048
WALK_TONE = (126.0, 125.0, 122.5)            # paler than the road (0.21 of the light against 0.115), as fine asphalt under feet turns grey
YARD_M, YARD_PX, LANE_M = 12.0, 2048, 4.0
YARD_TONE = (113.0, 111.5, 108.5)          # between the road and the pavement (0.165 of the light)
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
    col = np.clip(col * (np.asarray(STONE_TONE, np.float32) / 255 / col[y < FACE_M].mean(0)), 0, 1)
    # the strip along a wall
    t = np.clip((y - GUTTER_AT) / GUTTER_M, 0, 1)                # 0: the pavement, 1: the wall
    fringe = np.clip(t * 1.5 - 0.55 + 0.16 * noise(h, w, 14, rng) + 0.10 * noise(h, w, 45, rng), 0, 1)
    fringe = fringe * fringe * (3 - 2 * fringe)
    walk_ = np.asarray(WALK_TONE, np.float32) / 255 * (1 + 0.055 * grain + 0.03 * speck)[..., None]
    earth = np.array([0.215, 0.195, 0.165]) * (1 + 0.16 * grain + 0.10 * speck)[..., None]
    moss = np.clip(noise(h, w, 9, rng) + 0.7 * noise(h, w, 50, rng) - 1.1, 0, 1) * np.clip(2.2 * t - 1.1, 0, 1)
    leaf = np.clip((noise(h, w, 2.6, rng) - 2.1) * 4, 0, 1) * np.clip(2 * t - 0.6, 0, 1)
    low = walk_ * (1 - 0.8 * fringe[..., None]) + earth * 0.8 * fringe[..., None]
    low = low * (1 - moss[..., None]) + np.array([0.21, 0.225, 0.13]) * (1 + 0.2 * grain[..., None]) * moss[..., None]
    low = low * (1 - leaf[..., None]) + np.array([0.34, 0.27, 0.18]) * (1 + 0.1 * grain[..., None]) * leaf[..., None]
    under = y > FACE_M + 0.02
    col = np.where(under[..., None], low, col).astype(np.float32)
    hgt = np.where(under, 0.4 * grain + 0.4 * speck * (1 + fringe) + 1.5 * moss + 1.0 * leaf, hgt)
    rough = np.where(under, 0.90 + 0.04 * grain + 0.05 * fringe, rough)
    save(os.path.join(dst, "t_kerb_stone_b.color.png"), to8(np.clip(col, 0, 1)))
    save(os.path.join(dst, "t_kerb_stone_nm.normal.png"), normal_map(hgt, 0.7))
    save(os.path.join(dst, "t_kerb_stone_r.data.png"), to8(rough))


def walk(dst):
    rng = np.random.default_rng(SEED + 1)
    n, px = WALK_PX, WALK_M / WALK_PX
    x, y = np.meshgrid((np.arange(n) + 0.5) * px, (np.arange(n) + 0.5) * px)
    grain, chip, lumps, wob = noise(n, n, 0.7, rng), noise(n, n, 1.2, rng), noise(n, n, 7, rng), noise(n, n, 22, rng)
    wrap = lambda d: (d + WALK_M / 2) % WALK_M - WALK_M / 2
    line = lambda d, w: np.clip((w / 2 + 0.004 - np.abs(d)) / 0.004, 0, 1)
    # the strips between two joints, each laid on another day
    joints = np.array([0.55, 3.45])
    k = (np.searchsorted(joints, (y + 0.006 * wob).ravel()) % 2).reshape(n, n)
    g = np.array([1.0, 0.95])[k] * (1 + 0.075 * grain + 0.05 * chip + 0.02 * lumps)
    g = np.where(chip > 2.0, g * 1.22, np.where(chip < -2.0, g * 0.74, g))             # pale chips, open pores
    hgt = 0.35 * grain + 0.35 * chip + 0.8 * lumps
    tar, fresh = np.zeros((n, n), np.float32), np.zeros((n, n), bool)
    for j in joints:
        tar = np.maximum(tar, line(wrap(y - j) + 0.006 * wob, 0.012) * np.clip(1.0 + 0.6 * lumps, 0.2, 1))
    # trenches: one right across, one for a house, a small square round a valve
    for cx, cy, w, h, tone in ((3.0, 4.75, 9.0, 0.62, 0.86), (1.35, 1.9, 0.85, 1.25, 0.90), (4.7, 2.35, 0.55, 0.55, 1.10)):
        sd = np.maximum(np.abs(wrap(x - cx)) - w / 2 if w < WALK_M else -1.0, np.abs(wrap(y - cy)) - h / 2) + 0.004 * wob
        g, fresh = np.where(sd < 0, g * tone, g), fresh | (sd < 0.01)
        tar = np.maximum(tar, line(sd, 0.028) * np.clip(1.2 + 0.7 * lumps, 0.25, 1))
        hgt = np.where(sd < 0, hgt - 1.0, hgt)
    slow = noise(n, n, 110, rng) + 0.05 * noise(n, n, 9, rng)      # hair cracks: the zero lines of a slow noise, only here and there
    gy, gx = np.gradient(slow)
    away = np.abs(slow) / np.maximum(np.hypot(gx, gy), 1e-4)
    crack = np.exp(-(away / 1.1) ** 2) * np.clip(1.8 * noise(n, n, 130, rng) - 0.8, 0, 1)
    crack = np.where(fresh, 0, crack)
    g = g * (1 - 0.55 * crack)
    for cx, cy, r in zip(rng.uniform(0, WALK_M, 60), rng.uniform(0, WALK_M, 60), rng.uniform(0.008, 0.018, 60)):       # chewing gum
        i, j = np.ix_(np.arange(int(cy / px) - 9, int(cy / px) + 10) % n, np.arange(int(cx / px) - 9, int(cx / px) + 10) % n)
        d = np.hypot(wrap(x[i, j] - cx), wrap(y[i, j] - cy)) + 0.002 * lumps[i, j]
        g[i, j] *= np.where(d < r, 0.72, 1.0)
    col = np.stack([g * 1.003, g, g * 0.99], -1).astype(np.float32)
    t = 0.75 * tar[..., None]
    col = _mean(col, WALK_TONE) * (1 - t) + np.array([0.23, 0.23, 0.235]) * (1 + 0.05 * grain[..., None]) * t
    hgt = hgt * (1 - 0.6 * tar) + 0.6 * tar - 2.0 * crack
    save(os.path.join(dst, "t_walk_b.color.png"), to8(np.clip(col, 0, 1)))
    save(os.path.join(dst, "t_walk_nm.normal.png"), normal_map(hgt, 0.45))
    save(os.path.join(dst, "t_walk_r.data.png"), to8(np.clip(0.90 + 0.04 * grain - 0.22 * tar, 0, 1)))
    save(os.path.join(dst, "t_walk_ao.data.png"), ao_map(hgt, 3, 0.10))


def yard(dst):
    rng = np.random.default_rng(SEED + 2)
    n, px = YARD_PX, YARD_M / YARD_PX
    x, y = np.meshgrid((np.arange(n) + 0.5) * px, (np.arange(n) + 0.5) * px)
    grain, chip, lumps = noise(n, n, 0.7, rng), noise(n, n, 1.1, rng), noise(n, n, 6, rng)
    cloud, wide, wob = noise(n, n, 40, rng), noise(n, n, 150, rng), noise(n, n, 25, rng)
    lanes = int(round(YARD_M / LANE_M))
    xs = x + 0.015 * wob
    k = np.floor(xs / LANE_M).astype(int) % lanes
    g = np.array([1.0, 0.955, 1.035])[k] * (1 + 0.06 * grain + 0.04 * chip + 0.02 * lumps + 0.035 * cloud + 0.03 * wide)
    g = np.where(chip > 2.0, g * 1.18, np.where(chip < -2.1, g * 0.78, g))
    hgt = 0.35 * grain + 0.35 * chip + 0.8 * lumps
    tar = np.zeros((n, n), np.float32)                           # bitumen: seams, edges of the repairs, filled cracks
    line = lambda d, w: np.clip((w / 2 + 0.006 - np.abs(d)) / 0.006, 0, 1)
    d = (xs / LANE_M + 0.5) % 1.0 * LANE_M - LANE_M / 2
    tar = np.maximum(tar, line(d, 0.03 + 0.012 * wob) * np.clip(1.3 + 0.8 * cloud, 0.25, 1))
    for cx, cy, w, h, dark in ((2.1, 3.0, 1.5, 2.6, 0.87), (6.6, 9.2, 0.7, 4.4, 0.90)):
        sd = np.maximum(np.abs((x - cx + 0.006 * wob)) - w / 2, np.abs((y - cy + 0.006 * wob)) - h / 2)
        g = np.where(sd < 0, g * dark * (1 - 0.02 * grain), g)
        tar = np.maximum(tar, line(sd, 0.035) * np.clip(1.2 + 0.8 * cloud, 0.2, 1))
    slow = noise(n, n, 170, rng) + 0.10 * noise(n, n, 14, rng)
    gy, gx = np.gradient(slow)
    away = np.abs(slow) / np.maximum(np.hypot(gx, gy), 1e-4) * px
    tar = np.maximum(tar, np.exp(-(away / 0.014) ** 2) * np.clip(2.0 * noise(n, n, 190, rng) - 1.0, 0, 1))
    oil = np.clip(noise(n, n, 22, rng) - 2.3, 0, 1)
    g = g * (1 - 0.30 * oil)
    col = np.stack([g * (1.004 + 0.003 * wide), g, g * (0.996 - 0.003 * wide)], -1).astype(np.float32)
    t = 0.85 * tar[..., None]
    col = _mean(col, YARD_TONE) * (1 - t) + np.array([0.23, 0.23, 0.235]) * (1 + 0.05 * grain[..., None]) * t
    hgt = hgt * (1 - 0.7 * tar) + 0.8 * tar
    save(os.path.join(dst, "t_yard_b.color.png"), to8(np.clip(col, 0, 1)))
    save(os.path.join(dst, "t_yard_nm.normal.png"), normal_map(hgt, 0.45))
    save(os.path.join(dst, "t_yard_r.data.png"), to8(np.clip(0.92 + 0.03 * grain - 0.30 * tar - 0.18 * oil, 0, 1)))


def build(dst):
    stone(dst)
    walk(dst)


if __name__ == "__main__":
    build(sys.argv[1])
    yard(sys.argv[1])
