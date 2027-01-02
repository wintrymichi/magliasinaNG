"""Slits in the paving, closed. The yards, pavements, walls and kerbs of the survey were cut out one by one, and between them long thin holes stayed (in Melide
some four thousand, 0.05 to 4 m2), through which one sees the grass or a dark pit (michi's picture of Melide, 2027-01-01: dark holes beside the supermarket).
Part of the step sett_edges. Only slits: a square hole of a metre is where a tree stands. Each is filled with the yard or pavement beside it, its corners at
the heights of the paving round it. Runs as often as one likes: a closed slit is none.
"""
import numpy as np
import shapely
from scipy.spatial import cKDTree

import low_kerbs as lk
import stone_kerbs as sk
import walk_slabs as ws
from level_shapes import COLLISION, New, mended

PAVED = (ws.YARD, sk.WALK, ws.SLAB)
ROUND = ("roads/surfaces", "roads/sidewalks", "roads/roundabouts", "walls", "props/piazze")
AREA, WIDTH = (0.05, 4.0), (0.015, 0.35)          # m2, m (twice the area for the outline)
STEEP = 0.6                                     # m between its highest and its lowest corner: a step between two levels, no slit
CELL, HAIR, TOUCH = 64.0, 0.004, 0.06            # m


def faces(L):
    """(faces that look up, which of them are paving, the shape of each)"""
    T, K, S = [np.zeros((0, 3, 3))], [np.zeros(0, bool)], [np.zeros(0, int)]
    for i, s in enumerate(L.shapes):
        if s.group.startswith(ROUND) and not COLLISION.search(s.file):
            for m, t in L.tris(s, lambda m: not m.startswith("mp_far")):
                t = t[ws.flat(t)]
                t = t[lk.flat_area(t) > 1e-4]
                T.append(t), K.append(np.full(len(t), m in PAVED)), S.append(np.full(len(t), i))
    return np.concatenate(T), np.concatenate(K), np.concatenate(S)


def rims(T):
    """Points every half a metre along the open edges of faces."""
    lab, P = sk.weld(T.reshape(-1, 3))
    E, _ = sk.rim(lab.reshape(-1, 3), len(P))
    a, b = P[E[:, 0]], P[E[:, 1]]
    n = np.maximum(np.ceil(np.linalg.norm(b - a, axis=1) / 0.5), 1).astype(int)
    r = np.repeat(np.arange(len(E)), n)
    f = (np.arange(len(r)) - np.repeat(np.cumsum(n) - n, n) + 0.5) / n[r]
    return (a[r] + f[:, None] * (b - a)[r])[:, :2]


def slits(T, K):
    """The thin holes beside the paving, as polygons."""
    if not K.any():
        return []
    p = shapely.polygons(T[:, :, :2])
    tree = shapely.STRtree(p)
    q = rims(T[K])
    cell = np.floor(q / CELL).astype(np.int64)
    o = np.lexsort(cell.T)
    out = {}
    for part in np.split(o, np.flatnonzero((np.diff(cell[o], axis=0) != 0).any(1)) + 1):
        # only the faces round the open edges; what lies farther in leaves false holes, which a face covers
        i = np.unique(tree.query(shapely.box(*(q[part] - 0.3).T, *(q[part] + 0.3).T))[1])
        g = shapely.union_all(shapely.buffer(p[i], HAIR, quad_segs=1, join_style="mitre"))
        h = [shapely.Polygon(r) for x in shapely.get_parts(g) if x.geom_type == "Polygon" for r in x.interiors]
        h = [x for x in h if AREA[0] < x.area < AREA[1] and WIDTH[0] < 2 * x.area / x.length < WIDTH[1]]
        if h:
            at = shapely.point_on_surface(h)
            covered = np.unique(tree.query(at, predicate="intersects")[0])
            for k in np.setdiff1d(np.arange(len(h)), covered):
                out[tuple(np.round(shapely.get_coordinates(at[k])[0], 1))] = h[k].buffer(2 * HAIR, join_style="mitre")
    return list(out.values())


def fill(hole, corners, tree):
    """Its faces (k, 3, 3), every corner as high as the corners of the paving nearest to it, or None."""
    t = lk.cut_up(hole, 0)
    if not len(t):
        return None
    # the paving that touches it: behind a wall beside it lies another yard, higher or lower
    touch = np.unique(np.concatenate([np.zeros(0, int), *tree.query_ball_point(shapely.get_coordinates(hole), TOUCH)]).astype(int))
    if not len(touch) or np.ptp(corners[touch, 2]) > STEEP:
        return None
    d, j = cKDTree(corners[touch, :2]).query(t.reshape(-1, 2), k=min(4, len(touch)))
    d, z = (v.reshape(3 * len(t), -1) for v in (d, corners[touch][j, 2]))
    w = 1 / (d + 0.01)
    z = (z * w).sum(1) / w.sum(1)
    return np.concatenate([t, z.reshape(-1, 3, 1)], 2)


def close(zi, L, out, rep):
    """Fills the slits. out: {file: data}, added to."""
    T, K, S = faces(L)
    holes = slits(T, K)
    rep["slits"], rep["slits_m2"] = 0, 0.0
    if not holes:
        return
    corners = T[K].reshape(-1, 3)                              # of the paving alone: a wall beside the slit is higher
    tree = cKDTree(corners[:, :2])
    mid = T[K].mean(1)[:, :2]
    beside = cKDTree(np.concatenate([mid, T[K].reshape(-1, 3)[:, :2]]))
    shape = np.concatenate([S[K], np.repeat(S[K], 3)])
    todo = {}
    for h in holes:
        f = fill(h, corners, tree)
        if f is None:
            continue
        todo.setdefault(int(shape[beside.query(f.mean((0, 1))[:2])[1]]), []).append(f)
        rep["slits"] += 1
        rep["slits_m2"] += float(h.area)
    for i, fs in todo.items():
        s = L.shapes[i]
        f = np.concatenate(fs)

        def change(W, tri, M, finest, N, U, f=f):
            k = np.flatnonzero(np.isin(M, PAVED) & ws.flat(W[tri]) & (lk.flat_area(W[tri]) > 1e-3))
            if not len(k):
                return None
            d, j = cKDTree(W[tri[k]].mean(1)[:, :2]).query(f.mean(1)[:, :2])
            g, j = f[d < 12], k[j[d < 12]]
            if not len(g):
                return None
            P = W[tri[j]]
            A = np.linalg.solve(np.concatenate([P[:, :, :2], np.ones((len(P), 3, 1))], 2), U[tri[j]].astype(np.float64))
            u = np.concatenate([g[:, :, :2], np.ones((len(g), 3, 1))], 2) @ A
            n = np.tile(np.float32([0, 0, 1]), (3 * len(g), 1))
            return np.zeros(len(W)), None, np.ones(len(tri), bool), New(tri[j].ravel(), g.reshape(-1, 3), n, u.reshape(-1, 2).astype(np.float32),
                                                                        np.arange(3 * len(g)).reshape(-1, 3), j, 3)
        if s.file.endswith(".cdae"):
            data = mended(zi, s, change)
            if data:
                out[s.file] = data
