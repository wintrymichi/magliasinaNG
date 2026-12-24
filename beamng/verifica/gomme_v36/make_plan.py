"""plan.json of the in-game tyre test (2026-12-24): places where a car can slide over a vertical edge.

python make_plan.py LEVELROOT [plan.json]    LEVELROOT holds levels/magliaso_pura with the wheel_ramps step done.

A place is a straight track of 20 m through an edge of 5-45 cm near a road, driven upwards (the wheel meets the face):
five wheel lines across 3.4 m (a car at 50 degrees) are free of walls, roofs, trees and steep ground, one or more of them has the edge without
the ramps, none has it with them. The classes of height get about the same number of places."""
import glob
import json
import os
import sys
from multiprocessing import get_context

import numpy as np
from scipy.spatial import cKDTree

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "pipeline"))
import wheel_ramps as wr  # noqa: E402

DS, BACK, AHEAD = 0.05, 11.0, 9.0
CLASSES = ((0.05, 0.10, 14), (0.10, 0.20, 22), (0.20, 0.45, 8))
N = 150000


def roads(lv):
    out = []
    with open(f"{lv}/main/MissionGroup/AIRoads/items.level.json", encoding="utf-8") as f:
        rows = [json.loads(ln) for ln in f]
    for o in rows:
        if float(o.get("drivability", 1)) < 0.5 or "nodes" not in o:
            continue
        a = np.array(o["nodes"], float)
        for p, q in zip(a[:-1], a[1:]):
            k = max(1, int(np.hypot(*(q - p)[:2]) / 3))
            s = p + (q - p) * (np.arange(k)[:, None] / k)
            out.append(np.c_[s, np.tile((q - p)[:2] / max(np.hypot(*(q - p)[:2]), 1e-9), (k, 1))])
    return np.concatenate(out)


def trees(lv):
    out = []
    for f in glob.glob(f"{lv}/forest/*.forest4.json"):
        if any(w in f for w in ("grass", "fern", "tuft", "flower", "under", "ivy")):
            continue
        with open(f, encoding="utf-8") as h:
            out += [json.loads(ln)["pos"][:2] for ln in h if ln.strip()]
    return cKDTree(np.array(out)) if out else None


def height(x, y, z, up):
    """The highest surface under z + up, base and with ramps."""
    t = wr.lite.terrain_at(x, y)
    a = np.maximum(BASE.below(x, y, np.full(len(x), z + up)), np.where(t < z + up, t, -1e9))
    return a, np.maximum(a, RAMPS.below(x, y, np.full(len(x), z + up)))


def track(k):
    p, r = PTS[k], np.random.default_rng(k)
    off = r.uniform(-1, 1) * (p[3] / 2 + 1.0)
    an = r.uniform(-np.pi, np.pi)
    d = np.array([p[4] * np.cos(an) - p[5] * np.sin(an), p[4] * np.sin(an) + p[5] * np.cos(an)])
    c = p[:2] + off * np.array([-p[5], p[4]])
    t = np.arange(-2, 2, DS)
    a, _ = height(c[0] + d[0] * t, c[1] + d[1] * t, p[2], 1.0)
    s = a[1:] - a[:-1]
    i = int(np.argmax(s))
    if not 0.05 <= s[i] <= 0.45:
        return None
    c = c + d * t[i]
    z = a[i]
    t = np.arange(-BACK, AHEAD, DS)
    n = np.array([-d[1], d[0]])
    if TREES is not None and min(TREES.query(c + d * u)[0] for u in np.arange(-BACK, AHEAD + 4, 1.0)) < 3.0:
        return None
    lips = []
    for w in (-1.7, -0.9, 0.0, 0.9, 1.7):
        x, y = c[0] + d[0] * t + n[0] * w, c[1] + d[1] * t + n[1] * w
        a, b = height(x, y, z, 1.6)
        if (height(x, y, z, 7.0)[0] > a + 0.02).any() or np.abs(b - z).max() > 2.0:
            return None                                     # a wall, a roof, a drop
        if np.abs(b[1:] - b[:-1]).max() > 0.035 or np.abs(b[20:] - b[:-20]).max() > 0.45:
            return None                                     # not smooth with the ramps
        lips.append(float(np.max(a[1:] - a[:-1])))
    if np.max(lips) > 0.45:
        return None
    g = height(c[0] - d[0] * np.array([8.0]), c[1] - d[1] * np.array([8.0]), z, 1.6)[1][0]
    return [round(float(v), 3) for v in (c[0], c[1], z, d[0], d[1], max(lips), g)]


def load(root):
    """The tables the tracks are looked up in (shared with the workers by fork)."""
    global BASE, RAMPS, PTS, TREES
    lv = f"{root}/levels/magliaso_pura"
    objs = wr.rows(lv)
    wr.prepare(root, objs)
    BASE = wr.UP
    with open(f"{lv}/main/MissionGroup/roads/ramps/items.level.json", encoding="utf-8") as f:
        ramps = [wr.mesh(root, json.loads(ln)) for ln in f]
    RAMPS = wr.pc.UpFaces(np.concatenate([P[T] for P, T, _, _ in ramps]).astype(np.float32))
    PTS, TREES = roads(lv), trees(lv)
    rng = np.random.default_rng(7)
    PTS = PTS[rng.choice(len(PTS), min(N, len(PTS)), replace=False)]


if __name__ == "__main__":
    load(sys.argv[1])
    with get_context("fork").Pool(4) as pool:
        found = [r for r in pool.imap(track, range(len(PTS)), chunksize=200) if r]
    places, used = [], np.zeros((0, 2))
    for lo, hi, want in CLASSES:
        got = 0
        for r in found:
            if got < want and lo <= r[5] < hi and (not len(used) or np.hypot(*(used - r[:2]).T).min() > 60):
                got += 1
                used = np.vstack([used, r[:2]])
                places.append(dict(name="p%02d" % (len(places) + 1), at=r[:3], dir=r[3:5], lip=r[5], start_z=r[6]))
        print(f"{lo}-{hi} m: {got} places of {sum(lo <= r[5] < hi for r in found)}")
    with open(sys.argv[2] if len(sys.argv) > 2 else "plan.json", "w", encoding="utf-8") as f:
        json.dump(dict(back=8.0, speeds=[50, 80], drift=50, places=places), f, indent=0)
