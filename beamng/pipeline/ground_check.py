"""How much ground stands where none should, on a finished zone: a measure for low_tubes and clean_ground, nothing is changed.

m2 of ground more than SEEN m over the asphalt, tracks of earth, pavements, railway, roofs and the floors of hand-made places, m of wall and house
whose foot hangs more than GAP m over the ground, and lone spikes. Looked at every 0.5 m (the walls every 0.5 m along them), on both splits of the
ground's squares. What lies over a floor hides it: only the highest thing at a point counts.
    python ground_check.py LEVELROOT --level ti_1_0 --out before.json
    python ground_check.py LEVELROOT --level ti_1_0 --out after.json --before before.json      ends with 1 when it got worse"""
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
WEIGH = 10.0               # m2 (or m) better for each one worse
SPOT, WORST = 20.0, 12     # m, side of one place; places listed for each kind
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
            if k in ("wall", "house", "place"):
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
    out, spots = dict.fromkeys(KINDS, 0.0), []

    def spot(f, x, y, w, deep):
        """The faults of kind f as one row for each SPOT m square: kind, mean x and y, how much, the largest height."""
        key = np.floor(x / SPOT).astype(np.int64) * 100000 + np.floor(y / SPOT).astype(np.int64)
        _, i, t = np.unique(key, return_inverse=True, return_counts=True)
        big = np.zeros(len(t))
        np.maximum.at(big, i, deep)
        spots.extend((f, *a) for a in zip((np.bincount(i, x) / t).tolist(), (np.bincount(i, y) / t).tolist(), (t * w).tolist(), big.tolist()))
    hole = ter.lay[r0:r0 + m, c0:c0 + m] == 255
    if sum(map(len, cells)):
        c, z, k = np.concatenate(cells), np.concatenate(zs), np.concatenate(ks)
        o = np.lexsort((z, c))
        o = o[np.r_[c[o][1:] != c[o][:-1], True]]
        c, z, k = c[o], z[o], k[o]
        u, v = (c % n + 0.5) / cg.SUB, (c // n + 0.5) / cg.SUB
        g = cg.ground(H, cg.corners(u, v))
        bad = (g > z + SEEN) & ~hole[v.astype(int), u.astype(int)]
        for i, f in enumerate(KINDS):
            b = bad & (k == i)
            out[f] = float(b.sum() * cg.STEP ** 2)
            if b.any():
                spot(f, x0 + u[b] * ter.sq, y0 + v[b] * ter.sq, cg.STEP ** 2, (g - z)[b])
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
        b = (h > GAP) & (h < cg.HANGS) & ~hole[q[:, 1].astype(int), q[:, 0].astype(int)]
        out["gap"] = float(b.sum() * cg.FOOT_CELL)
        if b.any():
            spot("gap", x0 + q[b, 0] * ter.sq, y0 + q[b, 1] * ter.sq, cg.FOOT_CELL, h[b])
    d = H - ndi.grey_opening(H, size=(3, 3))
    nb = np.sort(np.stack([np.roll(H, (a, b), (0, 1)) for a in (-1, 0, 1) for b in (-1, 0, 1) if a or b]), 0)
    d = np.minimum(d, H - nb[-2])
    d[[0, -1]] = d[:, [0, -1]] = 0
    i, j = np.nonzero(d > 1.0)
    out["spikes"] = len(i)
    if len(i):
        spot("spikes", x0 + j * ter.sq, y0 + i * ter.sq, 1, d[i, j])
    out["spots"] = spots
    return out


def unit(k):
    return "n" if k == "spikes" else "m" if k == "gap" else "m2"


def worse(a, b):
    """The values of b that are worse than those of a."""
    return [k for k in b if b[k] > a.get(k, 0) + SLACK[unit(k)] and b[k] > a.get(k, 0) * (1 + SHARE)]


def reject(a, b):
    """The worse values when they are not outweighed: what got better is less than WEIGH times what got worse."""
    bad = worse(a, b)
    d = [b[k] - a.get(k, 0) for k in b if unit(k) != "n"]
    return bad if sum(-v for v in d if v < 0) < WEIGH * sum(v for v in d if v > 0) or "spikes" in bad else []


def measure(root, level):
    return look(root, level)[0]


def look(root, level):
    """(the sums, the WORST places of each kind with x, y, how much, the largest height)"""
    import bng
    zi, lv = bng.LevelFiles(root), f"levels/{level}"
    L, ter = ls.LevelShapes(zi, lv), ls.Terrain(zi, lv)
    jobs = [(r, c) for r in range(0, ter.n - 1, cg.BLOCK) for c in range(0, ter.n - 1, cg.BLOCK)]
    tot, spots = {}, []
    for o in tilepool.imap(block, jobs, {"ter": ter, "L": L, "near": cg.Near(L)}):
        spots += o.pop("spots")
        for k, v in o.items():
            tot[k] = tot.get(k, 0) + v
    worst = {k: [[round(v, 1) for v in p[1:]] for p in sorted((p for p in spots if p[0] == k), key=lambda p: -p[3])[:WORST]] for k in tot}
    return {k: round(v) for k, v in tot.items()}, worst


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root")
    ap.add_argument("--level", required=True)
    ap.add_argument("--out")
    ap.add_argument("--places", help="write the worst places of each kind to this file")
    ap.add_argument("--before", help="the measure to compare with")
    a = ap.parse_args()
    t0 = time.time()
    res, worst = look(os.path.abspath(a.root), a.level)
    print("ground_check:", a.level, json.dumps(res), "%.0f s" % (time.time() - t0), flush=True)
    if a.out:
        with open(a.out, "w") as f:
            json.dump(res, f)
    if a.places:
        with open(a.places, "w") as f:
            json.dump(worst, f)
    if a.before:
        bad = reject(json.load(open(a.before)), res)
        print("ground_check:", "worse: " + ", ".join(bad) if bad else "better", flush=True)
        sys.exit(1 if bad else 0)
