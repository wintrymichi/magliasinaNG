"""Low walls that are kerbs, and the strips of grass between a pavement and the wall behind it (michi, 2026-12-31, on pictures of Lugano: the island
of Piazza Indipendenza edged with broken stone, bits of grass between the pavement and the walls). Part of the step stone_kerbs.

The survey calls every raised edge a wall: the rim of a flower bed, a traffic island, a whole raised square. walls.py built them all from
rough stone, with a top that follows the terrain model metre by metre. find() takes those that stand less than LOW m over the paving beside
them, without the banks of stone; kerbs() makes each again:
- its top is even: at every corner a plane through the old top within EVEN m, without its outliers, at least RISE m over the paving, never under a paving that lies on it;
- sawn granite with the joints of the kerb stones; one wider than THIN m gets the stones round its edge and the asphalt of the pavements inside;
- points on a straight line go, slits up to SLIT m wide between the pieces of one square are closed.
fill() closes the gap between a pavement and a wall up to GAP m wide with pavement."""
import numpy as np
import shapely
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

import kerb_textures as kt
from level_shapes import FaceIndex, on_faces

LOW = 0.45             # m over the paving, nine tenths of the outline that has paving beside it
PAVED = 0.35           # of the outline must have paving beside it
PROBE = (0.25, 0.6)    # m beside the outline
RISE = 0.08            # m
EVEN = 4.0             # m
THIN = 0.75            # m
SLIT = 0.8             # m
FLAT = 0.04            # m the outline may move
CELL = 4.0             # m: a wide top is cut in pieces of this size, to follow the ground
DEEP = 0.3             # m the face goes under the lowest ground beside it, at least
BAND = kt.TOP_M + kt.EDGE_M / 2
LEAST = 0.05           # m2
GAP = 0.9              # m
STEEP = 0.4            # slope: a strip in such a gap is no steeper
BANK = 0.35, 0.25      # slope, share of a wide top that is steeper: a bank of stone beside a mountain road, no raised square
AWAY = 400.0           # m to the middle of the shape that takes it


def weld(t):
    q = np.round(t.reshape(-1, 3) * [100, 100, 50]).astype(np.int64)
    q -= q.min(0, initial=0)
    n = q.max(0, initial=0) + 1                                   # one number for a place (a zone in cm: under 2^62)
    _, first, i = np.unique((q[:, 0] * n[1] + q[:, 1]) * n[2] + q[:, 2], return_index=True, return_inverse=True)
    return t.reshape(-1, 3)[first], i.reshape(-1, 3)


def union(polys):
    """Their union. A needle among them can stop GEOS on one grid (Agno, 1540.9, 504.2: "Ring edge missing") and not on another."""
    for grid in (0.002, 0.001, 0.005):
        try:
            return shapely.union_all(polys, grid_size=grid)
        except shapely.errors.GEOSException:
            continue
    return shapely.union_all(shapely.buffer(polys, 0.002))


def flat_area(t):
    a, b = t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]
    return np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]) / 2


def find(tops, paving):
    """The low ones among the wall tops (k, 3, 3): (number of the wall of every triangle, or -1; how many)."""
    V, F = weld(tops)
    n, lab = connected_components(coo_matrix((np.ones(2 * len(F), bool), (F[:, [0, 1]].ravel(), F[:, [1, 2]].ravel())), shape=(len(V),) * 2), directed=False)
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    k = np.sort(e, 1)
    _, first, cnt = np.unique(k[:, 0] * len(V) + k[:, 1], return_index=True, return_counts=True)
    E = e[first[cnt == 1]]
    d = V[E[:, 1], :2] - V[E[:, 0], :2]
    ln = np.hypot(*d.T)
    m = (V[E[:, 0]] + V[E[:, 1]]) / 2
    nrm = np.c_[d[:, 1], -d[:, 0]] / np.maximum(ln, 1e-9)[:, None]
    over = np.full(len(E), np.nan)
    # by squares of the map: all of Lugano at once needs 13 GB
    faces = FaceIndex(paving)
    c = np.floor(m[:, :2] / faces.cell).astype(np.int64)
    c = np.unique(c[:, 0] * 100_003 + c[:, 1], return_inverse=True)[1]
    o = np.argsort(c, kind="stable")
    for g in np.split(o, np.flatnonzero(np.diff(c[o])) + 1):
        T = paving[faces.near(m[g].min(0) - 1, m[g].max(0) + 1)]
        p = np.concatenate([m[g] + np.c_[off * nrm[g], np.zeros(len(g))] for off in PROBE])
        f, _, h = on_faces(p, T, -1.0, 6.0)
        h = np.where(f >= 0, h, np.nan).reshape(len(PROBE), -1)
        over[g] = np.where(np.isnan(h[0]), h[1], h[0])
    own = lab[E[:, 0]]
    has = np.isfinite(over)
    total, paved = np.bincount(own, ln, n), np.bincount(own, ln * has, n)
    high = np.bincount(own, ln * (has & (np.nan_to_num(over) > LOW)), n)
    far = np.bincount(own, ln * (has & (np.nan_to_num(over) > 2.5 * LOW)), n)
    low = (paved >= PAVED * total) & (high <= 0.1 * paved) & (far <= 0.02 * paved) & (total > 0.5)
    q = np.cross(tops[:, 1] - tops[:, 0], tops[:, 2] - tops[:, 0])
    flat = np.abs(q[:, 2]) / 2
    steep = np.hypot(q[:, 0], q[:, 1]) / 2 > BANK[0] * flat
    wall = lab[F[:, 0]]
    area, banks = np.bincount(wall, flat, n), np.bincount(wall, flat * steep, n)
    low &= (2 * area <= THIN * total) | (banks <= BANK[1] * area)
    to = np.where(low, np.cumsum(low) - 1, -1)
    return to[lab[F[:, 0]]], int(low.sum()), {"m": round(float(total[low].sum()))}


def corners_of(tops, of):
    """What faces_of looks in: a tree of the corners of the low walls, the corners, their walls."""
    c, n = tops[of >= 0].reshape(-1, 3), np.repeat(of[of >= 0], 3)
    return cKDTree(c[:, :2]), c, n


def faces_of(P, T, low):
    """Which upright faces T of the points P belong to the low walls (corners_of): all their corners stand on corners of one of them."""
    tree, c, n = low
    if not len(T) or not len(c):
        return np.zeros(len(T), bool)
    d, i = tree.query(P[:, :2], distance_upper_bound=0.03)
    w = np.where(np.isfinite(d), n[np.minimum(i, len(n) - 1)], -1)
    ok = np.isfinite(d) & (P[:, 2] < c[np.minimum(i, len(n) - 1), 2] + 0.05)
    # a high wall that touches a low one shares a corner with it, not three
    return ok[T].all(1) & (w[T] == w[T[:, :1]]).all(1)


def polygons(g):
    return [p for p in shapely.get_parts(shapely.make_valid(g)) if p.geom_type == "Polygon" and p.area >= LEAST]


def cut_up(poly, cell):
    """The triangles (k, 3, 2), counter-clockwise, of a polygon; a big one in cells first."""
    x0, y0, x1, y1 = poly.bounds
    parts = [poly]
    if cell and max(x1 - x0, y1 - y0) > cell:
        X, Y = (np.arange(np.floor(a / cell), np.ceil(b / cell)) * cell for a, b in ((x0, x1), (y0, y1)))
        x, y = (v.ravel() for v in np.meshgrid(X, Y))
        shapely.prepare(poly)
        box = shapely.box(x, y, x + cell, y + cell)
        parts = [p for b in box[shapely.intersects(poly, box)] for p in shapely.get_parts(shapely.intersection(poly, b)) if p.geom_type == "Polygon"]
    out = []
    for p in parts:
        t = shapely.get_parts(shapely.constrained_delaunay_triangles(p))
        if len(t):
            out.append(shapely.get_coordinates(t).reshape(-1, 4, 2)[:, :3])
    if not out:
        return np.zeros((0, 3, 2))
    t = np.concatenate(out)
    a = np.cross(np.c_[t[:, 1] - t[:, 0], np.zeros(len(t))], np.c_[t[:, 2] - t[:, 0], np.zeros(len(t))])[:, 2]
    t[a < 0] = t[a < 0][:, ::-1]
    return t[np.abs(a) > 2e-5]


def _up(n):
    return np.tile([0.0, 0.0, 1.0], (n, 1))


def even(P, q):
    """The height at q (2,) of the plane that fits the points P (n, 3) best without the worst of them."""
    X, z = np.c_[P[:, :2] - q, np.full(len(P), 1.0)], P[:, 2]
    keep = np.abs(z - np.sort(z)[len(z) // 2]) < 0.5             # (a point's own height: the mean of two may have none near it)
    for _ in range(2):
        A = X[keep]
        pull = np.diag([0.05 * keep.sum(), 0.05 * keep.sum(), 0])        # flat, where the points say nothing about the slope
        c = np.linalg.solve(A.T @ A + pull + 1e-9 * np.eye(3), A.T @ (z[keep]))
        off = np.abs(X @ c - z)
        keep = off <= max(2 * np.median(off[keep]), 0.01)
    return float(np.clip(c[2], z.min(), z.max()))


def one(t, feet, paving_z):
    """The pieces [(material 0 stone, 1 asphalt; P, N, U, T)] of the low wall with the top t (k, 3, 3). feet: (KDTree, z) of the corners of the
    old faces; paving_z(xy): the paving at a place, nan where none."""
    g = union(shapely.polygons(np.round(t[:, :, :2], 3)))
    wide = 2 * g.area / max(g.length, 1e-6) > THIN
    if wide:
        g = g.buffer(SLIT / 2, join_style="mitre", mitre_limit=2).buffer(-SLIT / 2, join_style="mitre", mitre_limit=2)
    out, old = [], t.reshape(-1, 3)
    kd = cKDTree(old[:, :2])
    for p in polygons(g):
        p = shapely.simplify(p, FLAT)
        if not p.is_valid or p.area < LEAST:
            continue
        p = shapely.segmentize(shapely.orient_polygons(p), CELL)
        ring = shapely.get_coordinates(p)
        near = kd.query_ball_point(ring, EVEN)
        zr = np.array([even(old[i], q) if len(i) > 2 else old[kd.query(q)[1], 2] for i, q in zip(near, ring)])
        beside = np.stack([paving_z(ring + np.array(o)) for o in ((.3, 0), (-.3, 0), (0, .3), (0, -.3))])
        beside = np.where(np.abs(beside - zr) < 1.0, beside, np.nan)
        none = np.isnan(beside).all(0)
        beside[:, none] = -1e9
        floor = np.nanmax(beside, 0)
        zr = np.maximum(zr, floor + RISE)
        rk = cKDTree(ring)

        def height(xy):
            d, i = rk.query(xy, k=min(4, len(ring)))
            w = 1 / np.maximum(d, 1e-4) ** 2
            z = (w * zr[i]).sum(1) / w.sum(1)
            if wide:
                y = paving_z(xy)
                z = np.where(np.abs(y - z) < 0.5, np.maximum(z, y + 0.02), z)
            return z
        core = shapely.buffer(p, -BAND, join_style="mitre", mitre_limit=2) if wide else None
        band = shapely.difference(p, core) if wide and not core.is_empty else p
        E = shapely.linestrings(shapely.get_coordinates(p.exterior))
        long = E.length
        phase = float(int(abs(ring[0, 0] * 13.7 + ring[0, 1] * 7.3)) % kt.STONES)
        zs = {}

        def raised(tri):
            xy = tri.reshape(-1, 2)
            key = [tuple(q) for q in np.round(xy, 4).tolist()]
            new = [q for q in dict.fromkeys(key) if q not in zs]
            if new:
                zs.update(zip(new, height(np.array(new))))
            return np.c_[xy, [zs[q] for q in key]]
        for tri, mat in ((cut_up(band, 0), 0), (cut_up(core, CELL) if wide and not core.is_empty else np.zeros((0, 3, 2)), 1)):
            if not len(tri):
                continue
            P = raised(tri)
            if mat:
                U = P[:, :2] / kt.WALK_M
                U = U - np.floor(U.min(0))
            else:
                u = shapely.line_locate_point(E, shapely.points(P[:, :2])).reshape(-1, 3)
                u = np.where((np.ptp(u, axis=1) > long / 2)[:, None] & (u < long / 2), u + long, u).ravel()
                v = np.minimum(shapely.distance(p.boundary, shapely.points(P[:, :2])), kt.TOP_M)
                U = np.c_[(u + phase) / (kt.STONES * kt.STONE_M), 1 - (kt.TOP_M - v) / kt.SPAN_M]
            n = np.cross(P[1::3] - P[::3], P[2::3] - P[::3])
            n = np.repeat(n / np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None], 3, 0)
            out.append((mat, P, n, U, np.arange(len(P)).reshape(-1, 3)))
        # the faces round it, holes too: the outline is counter-clockwise, its holes clockwise
        for r in [p.exterior, *p.interiors]:
            c = shapely.get_coordinates(r)
            z = height(c[:-1]) if len(c) > 1 else np.zeros(0)
            zs.update(zip([tuple(q) for q in np.round(c[:-1], 4).tolist()], z))
            z = np.r_[z, z[:1]]
            i = feet[0].query_ball_point(c, 1.0)
            low = np.array([feet[1][j].min() if j else np.inf for j in i])
            low = np.minimum(low, z - DEEP - 0.1)
            low = np.maximum(low, z - 1.5)
            a, b = np.c_[c[:-1], z[:-1]], np.c_[c[1:], z[1:]]
            d = b[:, :2] - a[:, :2]
            ln = np.hypot(*d.T)
            s = np.r_[0, np.cumsum(ln)] + phase
            nz = np.c_[d[:, 1], -d[:, 0], 0 * ln] / np.maximum(ln, 1e-9)[:, None]
            P = np.stack([np.c_[a[:, :2], low[:-1]], np.c_[b[:, :2], low[1:]], b, a], 1)
            top = kt.TOP_M + kt.EDGE_M
            v = lambda h: 1 - np.minimum(top + h, kt.FACE_M - 0.005) / kt.SPAN_M
            k = 1 / (kt.STONES * kt.STONE_M)
            U = np.stack([np.c_[s[:-1] * k, v(z[:-1] - low[:-1])], np.c_[s[1:] * k, v(z[1:] - low[1:])], np.c_[s[1:] * k, v(0 * ln)], np.c_[s[:-1] * k, v(0 * ln)]], 1)
            T = (np.arange(len(P)) * 4)[:, None, None] + np.array([[0, 1, 2], [0, 2, 3]])
            out.append((0, P.reshape(-1, 3), np.repeat(nz, 4, 0), U.reshape(-1, 2), T.reshape(-1, 3)))
    return out


def kerbs(tops, of, n, feet, S):
    """{0 near: [pieces of every low wall]}: a list per low wall. S: TriSurface of the paving."""
    o = np.argsort(of, kind="stable")
    b = np.searchsorted(of[o], np.arange(n + 1))
    out = []
    for k in range(n):
        t = tops[o[b[k]:b[k + 1]]]
        z = float(np.median(t[:, :, 2]))
        out.append(one(t, feet, lambda q: S.height(q[:, 0], q[:, 1], "near", np.full(len(q), z))))
    return out


def fill(walks, walls, other, terrain=None, tile=64.0):
    """The strips (k, 3, 3) of pavement that close the gaps between the pavements and the walls behind them. walks: the tops of the pavements, walls: the
    tops of the walls, other: what has a surface already (roads, yards)."""
    none = np.zeros((0, 3, 3))
    if not len(walks) or not len(walls):
        return none
    poly = lambda t: shapely.polygons(np.round(t[:, :, :2], 3))
    big = lambda t: t[flat_area(t) > 1e-4]
    walks, walls, other = big(walks), big(walls), big(other)
    Pa, Pw = poly(walks), poly(walls)
    a, w = shapely.STRtree(Pw).query(Pa, predicate="dwithin", distance=GAP)
    if not len(a):
        return none
    ta, tr = shapely.STRtree(Pa), shapely.STRtree(poly(other)) if len(other) else None
    ka, kw = cKDTree(walks.reshape(-1, 3)[:, :2]), cKDTree(walls.reshape(-1, 3)[:, :2])
    za, zw = walks[:, :, 2].ravel(), walls[:, :, 2].ravel()
    c = np.floor(walks[a][:, :, :2].mean(1) / tile).astype(np.int64)
    _, cell = np.unique(c[:, 0] * 100_003 + c[:, 1], return_inverse=True)
    o = np.argsort(cell, kind="stable")
    out = []
    for g in np.split(o, np.flatnonzero(np.diff(cell[o])) + 1):
        A, W = union(Pa[np.unique(a[g])]), union(Pw[np.unique(w[g])])
        G = shapely.union(A, W).buffer(GAP / 2, join_style="bevel").buffer(-GAP / 2 - 0.005, join_style="bevel")
        G = shapely.difference(shapely.difference(G, A), W)
        G = shapely.intersection(G, shapely.intersection(A.buffer(GAP), W.buffer(GAP)))
        for q in polygons(G):
            i = ta.query(q, predicate="intersects")
            q = shapely.difference(q, union(Pa[i])) if len(i) else q
            i = tr.query(q, predicate="intersects") if tr is not None else ()
            q = shapely.difference(q, union(tr.geometries[i])) if len(i) else q
            for p in polygons(q):
                if p.distance(A) > 0.02 or p.distance(W) > 0.02 or 2 * p.area / p.length < 0.04:
                    continue
                tri = cut_up(shapely.segmentize(shapely.simplify(p, 0.01), 2.0), 0)
                if not len(tri):
                    continue
                xy = tri.reshape(-1, 2)
                d, i = ka.query(xy, k=3)
                f = 1 / np.maximum(d, 1e-3) ** 2
                z = (f * za[i]).sum(1) / f.sum(1)
                # a wall whose top lies under the pavement holds something else
                if np.ptp(z) > 3 or np.median(z) > zw[kw.query(xy)[1]].max() + 0.3:
                    continue
                if terrain is not None and np.median(terrain.at(xy[:, 0], xy[:, 1]) - z) > 0.35:
                    continue
                t = np.c_[xy, z].reshape(-1, 3, 3)
                m = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
                # between two pavements at different heights it would be a ramp (Biasca, 5652, 40582: 1 m up over the gap)
                t = t[np.hypot(m[:, 0], m[:, 1]) <= STEEP * np.abs(m[:, 2])]
                if len(t):
                    out.append(t)
    return np.concatenate(out) if out else none
