"""How much ground stands where none should, on a finished zone: a measure for low_tubes and clean_ground, nothing is changed.

m2 of ground more than SEEN m over the asphalt, tracks of earth, pavements, railway, roofs and the floors of hand-made places, m of wall and house
whose foot hangs more than GAP m over the ground, and lone spikes. Looked at every 0.5 m (the walls every 0.5 m along them), on both splits of the
ground's squares. What lies over a floor hides it: only the highest thing at a point counts.
    python ground_check.py LEVELROOT --level ti_1_0 --out before.json
    python ground_check.py LEVELROOT --level ti_1_0 --out after.json --before before.json      ends with 1 when a value got worse"""
import argparse, json, os, re, sys, time
import numpy as np
from scipy import ndimage as ndi
import clean_ground as cg
import level_shapes as ls
import tilepool

SEEN = 0.04
GAP = 0.15                 # m a foot hangs over the ground (more than cg.HANGS: a balcony, a bridge, an upper wall)
KINDS = ("paved", "track", "walk", "rail", "roof", "place")
HARD = re.compile("asphalt|sett|cobble|concrete|plaza|stone")
SLACK, SHARE = {"m2": 30.0, "m": 30.0, "n": 10}, 0.10   # worse only when over both


def surface(group, mat):
    k = cg.kind(group)
    if k == "road":
        return "walk" if group.startswith(("roads/sidewalks", "roads/islands")) else "paved" if HARD.search(mat) else "track"
    return {"rail": "rail", "house": "roof", "place": "place"}.get(k)


def block(S, job):
    r0, c0 = job
    ter, m = S["ter"], cg.BLOCK
    m = min(m, ter.n - 1 - r0, ter.n - 1 - c0)
    x0, y0 = ter.x0 + c0 * ter.sq, ter.y0 + r0 * ter.sq
    e = 4.0                                   # the walls' feet are looked for a little beyond the block
    n = m * cg.SUB
    cells, zs, ks, walls = [], [], [], []
    for s, k in S["near"]((x0 - e, y0 - e, x0 + m * ter.sq + e, y0 + m * ter.sq + e)):
        for mat, T in S["L"].tris(s):
            lo, hi = T[:, :, :2].min(1), T[:, :, :2].max(1)
            T = T[(lo < [x0 + m * ter.sq + e, y0 + m * ter.sq + e]).all(1) & (hi > [x0 - e, y0 - e]).all(1)]
            if not len(T):
                continue
            if k in ("wall", "house"):
                walls.append(T)
            f = surface(s.group, mat)
            if f is None:
                continue
            q = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
            a = np.linalg.norm(q, axis=1)
            T = T[(q[:, 2] > cg.UP_NZ * a) & (a > (2 * cg.AREA if f in ("roof", "place") else 1e-6))]
            if len(T):
                c, z = cg.raster(T, x0, y0, n)
                cells.append(c), zs.append(z), ks.append(np.full(len(c), KINDS.index(f)))
    H = ter.heights(r0, r0 + m + 1, c0, c0 + m + 1)
    out = dict.fromkeys(KINDS, 0.0)
    hole = ter.lay[r0:r0 + m, c0:c0 + m] == 255
    if sum(map(len, cells)):
        c, z, k = np.concatenate(cells), np.concatenate(zs), np.concatenate(ks)
        o = np.lexsort((z, c))
        o = o[np.r_[c[o][1:] != c[o][:-1], True]]
        c, z, k = c[o], z[o], k[o]
        u, v = (c % n + 0.5) / cg.SUB, (c // n + 0.5) / cg.SUB
        bad = (cg.ground(H, cg.corners(u, v)) > z + SEEN) & ~hole[v.astype(int), u.astype(int)]
        for i, f in enumerate(KINDS):
            out[f] = float((bad & (k == i)).sum() * cg.STEP ** 2)
    out["gap"] = 0.0
    if walls:
        P, o, zb, zt = cg.feet(np.concatenate(walls))
        w = np.floor((P - [x0 - 2 * e, y0 - 2 * e]) / cg.FOOT_CELL).astype(np.int64)
        N = int(np.ceil((m * ter.sq + 4 * e) / cg.FOOT_CELL))
        ok = ((w >= 0) & (w < N)).all(1)
        P, o, zb, w = P[ok], o[ok], zb[ok], w[ok]
        foot = np.full((N, N), np.inf)
        np.minimum.at(foot, (w[:, 1], w[:, 0]), zb)
        foot = ndi.minimum_filter(foot, 3, mode="nearest")
        _, i = np.unique(w[:, 1] * N + w[:, 0], return_index=True)
        q = (P[i] + o[i] * 0.12 - [x0, y0]) / ter.sq
        ok = ((q >= 0) & (q < m)).all(1)
        i, q = i[ok], q[ok]
        g = np.minimum(*((H[r, c] * t).sum(1) for r, c, t in cg.corners(q[:, 0], q[:, 1]))) if len(i) else np.zeros(0)
        h = foot[w[i, 1], w[i, 0]] - g
        out["gap"] = float(((h > GAP) & (h < cg.HANGS) & ~hole[q[:, 1].astype(int), q[:, 0].astype(int)]).sum() * cg.FOOT_CELL)
    d = H - ndi.grey_opening(H, size=(3, 3))
    nb = np.sort(np.stack([np.roll(H, (a, b), (0, 1)) for a in (-1, 0, 1) for b in (-1, 0, 1) if a or b]), 0)
    out["spikes"] = int((np.minimum(d, H - nb[-2])[1:-1, 1:-1] > 1.0).sum())
    return out


def unit(k):
    return "n" if k == "spikes" else "m" if k == "gap" else "m2"


def worse(a, b):
    """The values of b that are worse than those of a."""
    return [k for k in b if b[k] > a.get(k, 0) + SLACK[unit(k)] and b[k] > a.get(k, 0) * (1 + SHARE)]


def measure(root, level):
    import bng
    zi, lv = bng.LevelFiles(root), f"levels/{level}"
    L, ter = ls.LevelShapes(zi, lv), ls.Terrain(zi, lv)
    jobs = [(r, c) for r in range(0, ter.n - 1, cg.BLOCK) for c in range(0, ter.n - 1, cg.BLOCK)]
    tot = {}
    for o in tilepool.imap(block, jobs, {"ter": ter, "L": L, "near": cg.Near(L)}):
        for k, v in o.items():
            tot[k] = tot.get(k, 0) + v
    return {k: round(v) for k, v in tot.items()}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root")
    ap.add_argument("--level", required=True)
    ap.add_argument("--out")
    ap.add_argument("--before", help="the measure to compare with")
    a = ap.parse_args()
    t0 = time.time()
    res = measure(os.path.abspath(a.root), a.level)
    print("ground_check:", a.level, json.dumps(res), "%.0f s" % (time.time() - t0), flush=True)
    if a.out:
        with open(a.out, "w") as f:
            json.dump(res, f)
    if a.before:
        bad = worse(json.load(open(a.before)), res)
        print("ground_check:", "worse: " + ", ".join(bad) if bad else "no value got worse", flush=True)
        sys.exit(1 if bad else 0)
