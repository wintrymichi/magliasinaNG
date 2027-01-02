"""Chooses where the boats start: python3 moorings.py <folder>   -> game/boat/moorings.gd

<folder> holds, taken out of the zone packages once: index.json [[tile x, tile y, level of the lake]], h.bin (for each of them 128 x 128 heights, every
3 m, rows from the south, float32) and spawns.json (the spawns of all manifests). For every place of the game within 2.5 km of a lake: the nearest
water that is 1.5 m deep and has 15 m of free water round it. One place for each 900 m of shore; the lake must be at least 25 tiles' worth of water.
"""
import json
import os
import re
import sys

import numpy as np
from scipy.ndimage import distance_transform_edt, label

D = sys.argv[1]
idx = json.load(open(D + "/index.json"))
H = np.fromfile(D + "/h.bin", np.float32).reshape(-1, 128, 128)
spawns = json.load(open(D + "/spawns.json"))
STEP = 3.0
out = {}
for level in sorted({e[2] for e in idx}):
    sel = [i for i, e in enumerate(idx) if e[2] == level]
    tx, ty = np.array([idx[i][0] for i in sel]), np.array([idx[i][1] for i in sel])
    x0, y0 = tx.min() - 1, ty.min() - 1
    shape = ((ty.max() - y0 + 2) * 128, (tx.max() - x0 + 2) * 128)
    if shape[0] * shape[1] > 9e7:
        raise SystemExit("too big")
    depth = np.zeros(shape, np.float32)
    for i, a, b in zip(sel, tx, ty):
        depth[(b - y0) * 128:(b - y0 + 1) * 128, (a - x0) * 128:(a - x0 + 1) * 128] = level - H[i]
    wet = depth > .05
    lab, n = label(wet)
    size = np.bincount(lab.ravel())
    size[0] = 0
    big = size > 25 * 128 * 128 * .16
    if not big.any():
        continue
    far = distance_transform_edt(depth > .9) * STEP
    good = (far >= 15) & (far <= 45) & (depth > 1.5) & big[lab]
    gy, gx = np.nonzero(good)
    if len(gx) == 0:
        continue
    wide = distance_transform_edt(big[lab]) * STEP
    taken = []
    near = []
    for s in spawns:
        px = ((s["tile"][0] - x0) * 384 + s["p"][0]) / STEP
        py = ((s["tile"][1] - y0) * 384 - s["p"][2]) / STEP
        d2 = (gx - px) ** 2 + (gy - py) ** 2
        k = int(d2.argmin())
        d = float(np.sqrt(d2[k])) * STEP
        if d < 2500 and s["p"][1] < level + 260:
            near.append((d, s["name"], gx[k], gy[k]))
    for d, name, x, y in sorted(near, key=lambda a: a[0]):
        if any(np.hypot(x - a, y - b) * STEP < 900 for a, b in taken):
            continue
        taken.append((x, y))
        # looks to where the lake is wide: the way that stays longest over water
        best, way = -1, 0.0
        for a in np.arange(0, 2 * np.pi, np.pi / 24):
            r = np.arange(4, 500, 2)
            cx, cy = np.clip((x + np.cos(a) * r).astype(int), 0, shape[1] - 1), np.clip((y + np.sin(a) * r).astype(int), 0, shape[0] - 1)
            free = wide[cy, cx] > 12
            run = len(r) if free.all() else int(np.argmin(free))
            if run + .02 * float(wide[cy, cx][:max(run, 1)].mean()) > best:
                best, way = run + .02 * float(wide[cy, cx][:max(run, 1)].mean()), a
        t = (x0 + x // 128, y0 + y // 128)
        p = ((x % 128) * STEP, level, -(y % 128) * STEP)
        if re.search(r"spawn_(magliaso|mid|pura)$", name) and not name.startswith("ti_0_0"):
            name = ""                                                  # every zone has places of these names, wherever it is
        title = re.sub(r"^(ti_\w?\d+_\w?\d+_|)(spawn_|spot_|race_\d+-)?", "", name)
        out[(int(t[0]), int(t[1]), title)] = (title, t, p, float(way) - np.pi / 2, level, d)
rows = []
for title, t, p, yaw, level, d in out.values():
    rows.append('\t["%s", Vector2i(%d, %d), Vector3(%g, %g, %g), %.3f],' % (title, t[0], t[1], *p, yaw))
    print(title, t, [round(v, 1) for v in p], "level", level, "%.0f m from there" % d)
f = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "game", "boat", "moorings.gd")
with open(f, "w", newline="\n") as o:
    o.write("class_name Moorings\n## Written by godot/boats/moorings.py: do not change it here.\n\n## Where the boats start: [near which place, tile, place on the water's level, yaw]\nconst ALL := [\n"
            + "\n".join(rows) + "\n]\n")
print(len(rows), "places")
