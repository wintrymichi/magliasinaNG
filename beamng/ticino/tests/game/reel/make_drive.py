"""Short drives for the reel (2026-12-23): per town the shortest way over the level's AI roads between two places, in the
right-hand lane, one-way roads only in their direction, with the time of each point for scriptai (points x, y, z, t).
The Ticino level has no AI road map ("aiMap" is off), so the car follows points and not roads.
  python3 make_drive.py AIRoads/items.level.json drives.json
Run it again on the AIRoads of the build that is filmed: the roads may have moved.
"""
import json
import sys

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree

DRIVES = {      # id: places driven through, level metres. Few places: a place on the wrong side of a road is a U-turn
    "lugano": [(6620, 1455), (6110, 860)],                      # the lake road, the LAC on the right
    "bellinzona": [(11105, 22910), (11410, 22695)],             # round the north foot of Castelgrande
    "locarno": [(-5655, 19063), (-5400, 19240), (-5610, 19600)],    # the lake side
}
MARGIN = 900.0                  # m of roads kept round the places
WELD, STEP = 1.0, 5.0
VMAX, A_LAT, A_LON = 12.5, 2.0, 1.5     # 45 km/h, m/s2 in bends, m/s2 speeding up and braking


def graph(roads, box):
    P, E, W, H = [], [], [], []
    for r in roads:
        n = np.array(r["nodes"], float)
        if not r.get("drivability") or len(n) < 2:
            continue
        if not ((n[:, 0] > box[0]) & (n[:, 1] > box[1]) & (n[:, 0] < box[2]) & (n[:, 1] < box[3])).any():
            continue
        one, k = bool(r.get("oneWay")), len(P)
        if r.get("flipDirection"):
            n = n[::-1]
        P.extend(n[:, :3].tolist())
        cost = 1.0 / max(float(r["drivability"]), 0.05) ** 4
        for a in range(len(n) - 1):
            d = float(np.linalg.norm(n[a, :2] - n[a + 1, :2])) + 1e-3
            half = 0.0 if one else 0.25 * float(n[a, 3])      # a two-way road: the middle of the right lane
            for u, w in ((a, a + 1),) if one else ((a, a + 1), (a + 1, a)):
                E.append((k + u, k + w))
                W.append(d * cost)
                H.append(half)
    P = np.array(P)
    pairs = cKDTree(P[:, :2]).query_pairs(WELD, output_type="ndarray")
    pairs = pairs[np.abs(P[pairs[:, 0], 2] - P[pairs[:, 1], 2]) < 1.5] if len(pairs) else np.zeros((0, 2), int)
    E = np.concatenate([np.array(E), pairs, pairs[:, ::-1]])
    W = np.concatenate([W, np.full(2 * len(pairs), 1e-3)])
    H = np.concatenate([H, np.full(2 * len(pairs), np.nan)])
    return P, E, W, H


def drive(roads, places):
    q = np.array(places, float)
    P, E, W, H = graph(roads, (*(q.min(0) - MARGIN), *(q.max(0) + MARGIN)))
    G = coo_matrix((W, (E[:, 0], E[:, 1])), shape=(len(P),) * 2).tocsr()
    half = {(a, b): h for (a, b), h in zip(E.tolist(), H)}
    tree, route = cKDTree(P[:, :2]), []
    for a, b in zip(places[:-1], places[1:]):
        # the nearest nodes may lie on a road that does not lead there (one-way, dead end): the best of 12 at each end
        src = [route[-1]] if route else list(tree.query(a, 12)[1])
        dst = tree.query(b, 12)[1]
        dist, pred = dijkstra(G, indices=src, return_predecessors=True)
        cost = dist[:, dst] + 3 * np.linalg.norm(P[dst, :2] - b, axis=1) + \
            3 * np.linalg.norm(P[src, :2] - a, axis=1)[:, None] * (not route)
        i, j = np.unravel_index(np.argmin(cost), cost.shape)
        if not np.isfinite(cost[i, j]):
            raise SystemExit(f"no way {a} -> {b}")
        seq = [dst[j]]
        while seq[-1] != src[i]:
            seq.append(pred[i, seq[-1]])
        route += seq[::-1] if not route else seq[::-1][1:]
    X, off = [P[route[0]]], [half.get((route[0], route[1]), 0.0)]
    for u, w in zip(route, route[1:]):
        if np.linalg.norm(P[w, :2] - P[u, :2]) > 0.05:
            X.append(P[w])
            h = half[(u, w)]
            off.append(off[-1] if np.isnan(h) else h)
    X, off = np.array(X), np.nan_to_num(np.array(off))
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(X[:, :2], axis=0), axis=1))]
    u = np.linspace(0, s[-1], max(3, int(s[-1] / STEP)))
    Y = np.column_stack([np.interp(u, s, X[:, k]) for k in range(3)])
    o = np.interp(u, s, off)
    k = np.array([1, 2, 3, 2, 1]) / 9.0
    smooth = lambda v: np.convolve(np.pad(v, 2, mode="edge"), k, "valid")
    Y[:, 0], Y[:, 1], o = smooth(Y[:, 0]), smooth(Y[:, 1]), smooth(o)
    T = np.gradient(Y[:, :2], axis=0)
    T /= np.linalg.norm(T, axis=1)[:, None]
    Y[:, 0] += T[:, 1] * o          # right of the way driven
    Y[:, 1] -= T[:, 0] * o
    d = np.linalg.norm(np.diff(Y[:, :2], axis=0), axis=1)
    turn = np.abs(np.angle(np.exp(1j * np.diff(np.arctan2(T[:, 1], T[:, 0])))))
    kap = np.r_[0, np.maximum(turn[:-1], turn[1:]) / np.maximum(d[1:], 0.1), 0]
    v = np.minimum(VMAX, np.sqrt(A_LAT / np.maximum(kap, 1e-6)))
    v[0] = 3.0
    for i in range(1, len(v)):
        v[i] = min(v[i], np.sqrt(v[i - 1] ** 2 + 2 * A_LON * d[i - 1]))
    for i in range(len(v) - 2, -1, -1):
        v[i] = min(v[i], np.sqrt(v[i + 1] ** 2 + 2 * A_LON * d[i]))
    t = np.r_[0, np.cumsum(d / np.maximum((v[1:] + v[:-1]) / 2, 1.0))]
    return [[round(float(c), 2) for c in (*p, q)] for p, q in zip(Y, t)], float(turn.max())


def main(src, out):
    roads = [json.loads(line) for line in open(src)]
    roads = [r for r in roads if r.get("class") == "DecalRoad" and r.get("nodes")]
    res = {}
    for name, places in DRIVES.items():
        pts, turn = drive(roads, places)
        res[name] = pts
        L = sum(np.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:]))
        print(f"{name}: {len(pts)} points, {L:.0f} m, {pts[-1][3]:.0f} s, sharpest turn {np.degrees(turn):.0f} deg a point, "
              f"z {min(p[2] for p in pts):.0f}-{max(p[2] for p in pts):.0f}")
    with open(out, "w") as f:
        json.dump(res, f)


if __name__ == "__main__":
    main(*sys.argv[1:3])
