"""Kerb stones and pavements where the painted edge of the road says there are none (michi, 2027-01-01, two pictures: the hill road from Magliaso to
Pura with two kerbs side by side, the bridge over the Magliasina with a pavement that covers half a lane arrow). Part of the step lawn_kerbs.

- The survey has two low walls beside some roads, one of them along the old edge of the asphalt: as granite kerbs they stand in the road, with a lens of
  asphalt and its edge line between them. The line, read in the aerial photo, says that the road goes on there: the stone between the lens and the
  carriageway goes. (Not every stone with a line under it: there the light concrete edge of the road was often read as a line, and the stone is right.) Only the stones of low walls (low_kerbs.py); the pavements of the survey stay.
- Where the survey has the edge of a pavement as a low wall too, the wall goes (doubled).
- The west side of the bridge in Magliaso has no pavement (aerial photo 2024: the lane for Pura reaches the concrete beam): a foot of FOOT m along
  the beam stays there.
"""
import json

import numpy as np
import shapely
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

import low_kerbs as lk
import stone_kerbs as sk
import walk_slabs as ws
from config import PROJECT
from level_shapes import moved, on_faces

PAINT = "mp_road_paint"
LEAST_PAINT = 0.25         # m2 of the edge line in a lens
LENS, WIDE = (1.0, 80.0), 2.2     # m2, m
BEHIND = 2.6               # m from the carriageway to a lens behind a stone
CELL = 0.08                # m
FOOT = 0.25                # m
TAPER = 0.15               # m in a metre
OVER, RISE = (0.25, 0.97), 0.12   # share of a low wall that lies on a pavement; m it stands over it


def paint_lines(L, near):
    """The road paint near the points of a tree."""
    out = []
    for s in L.shapes:
        if s.group != ws.MARKS or not any(m == PAINT for m in L.materials(s)):
            continue
        for _, t in L.tris(s, lambda m: m == PAINT):
            t = t[ws.flat(t)]
            out.append(t[np.isfinite(near.query(t.mean(1)[:, :2], distance_upper_bound=4.0)[0])])
    t = np.concatenate([np.zeros((0, 3, 3))] + out)
    return t


def split(poly, lines, road):
    """What stays of a stone (a polygon): without the cells that have a lens on their far side, seen from the carriageway."""
    x0, y0, x1, y1 = poly.bounds
    X, Y = np.meshgrid(np.arange(x0 + CELL / 2, x1, CELL), np.arange(y0 + CELL / 2, y1, CELL))
    q = np.c_[X.ravel(), Y.ravel()]
    shapely.prepare(poly)
    q = q[shapely.contains_xy(poly, q[:, 0], q[:, 1])]
    if not len(q) or road.is_empty:
        return poly
    pt = shapely.points(q)
    at = shapely.get_coordinates(shapely.get_point(shapely.shortest_line(pt, road), 1))
    d = q - at
    far = np.hypot(*d.T)
    d /= np.maximum(far, 1e-6)[:, None]
    ray = shapely.linestrings(np.stack([q, at + d * np.maximum(BEHIND, far)[:, None]], 1))
    hit = shapely.intersects(ray, lines) & (far < BEHIND)
    if not hit.any():
        return poly
    boxes = lambda k: shapely.union_all(shapely.box(q[k, 0] - CELL * .55, q[k, 1] - CELL * .55, q[k, 0] + CELL * .55, q[k, 1] + CELL * .55))
    gone = boxes(hit).buffer(0.3, join_style="mitre").buffer(-0.3, join_style="mitre").simplify(0.06)
    # where one wide stone holds both edges it would end in a step: from there on it gets wider by TAPER only
    there = shapely.distance(pt, gone)
    back = shapely.length(shapely.intersection(shapely.linestrings(np.stack([q, q + d * 1.5], 1)), poly))         # m of stone behind a cell
    behind = ~hit & (there > 0) & shapely.intersects(shapely.linestrings(np.stack([q, at], 1)), gone)
    if behind.any():
        over = ~hit & ~behind & (there < 1.5 / TAPER) & (back > np.quantile(back[behind], 0.9) + CELL + there * TAPER)
        if over.any():
            gone = shapely.union_all([gone, boxes(over)]).buffer(0.1, join_style="mitre").buffer(-0.1, join_style="mitre").simplify(0.09)
    left = poly.difference(gone)
    return left.buffer(-0.11, join_style="mitre").buffer(0.11, join_style="mitre").intersection(poly)


def low_stones(L):
    """(faces of the stones, their connected piece, which pieces are low walls: they touch no asphalt of a pavement)."""
    T, walk = [], [np.zeros((0, 3))]
    for s in L.shapes:
        if s.group != sk.GROUP or sk.STONE not in L.materials(s):
            continue
        for m, t in L.tris(s, lambda m: m in (sk.STONE, sk.WALK, ws.SLAB)):
            if m == sk.STONE:
                T.append(t)
            else:
                walk.append(t.reshape(-1, 3))
    T, walk = np.concatenate(T), np.concatenate(walk)
    lab, P = sk.weld(T.reshape(-1, 3))
    F = lab.reshape(-1, 3)
    _, c = connected_components(coo_matrix((np.ones(2 * len(F), bool), (F[:, [0, 1]].ravel(), F[:, [1, 2]].ravel())), shape=(len(P),) * 2), directed=False)
    c = c[F[:, 0]]
    touch = np.isfinite(cKDTree(walk).query(T.reshape(-1, 3), distance_upper_bound=0.02)[0]).reshape(-1, 3).any(1)
    n = c.max() + 1
    return T, c, np.bincount(c[touch], minlength=n) == 0


def doubled(L):
    """(corners of the low walls that lie along the edge of a pavement, half on its kerb stones and half over the road, where they are). The survey has the
    edge twice, as a wall and as a pavement (Melide, 2027-01-02: a wedge of stone over the kerb at the supermarket): the pavement's own stones stay."""
    T, c, alone = low_stones(L)
    up = ws.flat(T)
    k = np.flatnonzero(up & alone[c])
    if not len(k):
        return np.zeros((0, 3)), []
    near = cKDTree(T[k].reshape(-1, 3)[:, :2])
    walks, road = [T[up & ~alone[c]]], [np.zeros((0, 3, 3))]
    for s in L.shapes:
        if s.group == sk.GROUP:
            walks += [t[ws.flat(t)] for _, t in L.tris(s, lambda m: m in (sk.WALK, ws.SLAB))]
        elif s.group in sk.ROADS:
            road += [t[ws.flat(t)] for _, t in L.tris(s, lambda m: any(w in m for w in ("asphalt", "sett", "cobble", "slab", "paved")))]
    lo, hi = near.mins - 1, near.maxes + 1
    near_by = lambda t: t[((t[:, :, :2].max(1) > lo) & (t[:, :, :2].min(1) < hi)).all(1)]
    at = np.einsum("ij,kjl->kil", np.array([[2, 2, 2], [4, 1, 1], [1, 4, 1], [1, 1, 4]]) / 6, T[k])
    q, n, w = at.reshape(-1, 3), len(alone), lk.flat_area(T[k]) / 4
    f, _, under = on_faces(q, near_by(np.concatenate(walks)), -0.3, 0.3, tol=0)
    g = on_faces(q, near_by(np.concatenate(road)), -0.6, 0.6, tol=0)[0]
    of, w = np.repeat(c[k], 4), np.repeat(w, 4)
    whole = np.maximum(np.bincount(of, w, n), 1e-9)
    on, held = np.bincount(of, w * (f >= 0), n) / whole, np.bincount(of, w * ((f >= 0) | (g >= 0)), n) / whole
    rise = np.full(n, np.inf)
    for i in np.flatnonzero((on > OVER[0]) & (on < OVER[1]) & (held > 0.95)):
        rise[i] = np.median(np.abs(under[(of == i) & (f >= 0)]))
    out = np.flatnonzero(rise < RISE)
    return T[np.isin(c, out)].reshape(-1, 3), [[round(float(v), 1) for v in T[c == i].reshape(-1, 3).mean(0)[:2]] for i in out]


def false_kerbs(L, road):
    """({outline of a piece of stone: the faces of its new top}, figures). road: the faces of the carriageways."""
    T, c, alone = low_stones(L)
    rep = {"low_stones_cut": 0, "cut_m2": 0.0}
    k = alone[c] & ws.flat(T)
    if not k.any():
        return {}, rep
    near = cKDTree(T[k].reshape(-1, 3)[:, :2])
    paint = paint_lines(L, near)
    if not len(paint):
        return {}, rep
    # a lens: a hole in the stones, narrow, with road in it and its edge line on that
    tree = shapely.STRtree(shapely.points(paint.mean(1)[:, :2]))
    area = lk.flat_area(paint)
    redo, where = {}, []
    lens_of = {}
    o = np.flatnonzero(k)
    o = o[np.argsort(c[o], kind="stable")]
    for part in np.split(o, np.flatnonzero(np.diff(c[o])) + 1):
        g = lk.union(shapely.polygons(np.round(T[part][:, :, :2], 3)))
        holes = [shapely.Polygon(r) for p in shapely.get_parts(g) if p.geom_type == "Polygon" for r in p.interiors]
        holes = [h for h in holes if LENS[0] < h.area < LENS[1] and 2 * h.area / h.length < WIDE]
        holes = [h for h in holes if area[tree.query(h, predicate="contains")].sum() > LEAST_PAINT]
        if holes:
            lens_of[int(c[part[0]])] = T[part], g, holes
    for w, (t, g, holes) in lens_of.items():
        lo, hi = np.array(g.bounds[:2]) - 4, np.array(g.bounds[2:]) + 4
        box = lambda q: q[((q[:, :, :2].max(1) > lo) & (q[:, :, :2].min(1) < hi)).all(1)]
        r = lk.union(shapely.polygons(np.round(box(road)[:, :, :2], 3))).difference(shapely.union_all([g, *holes]).buffer(0.02))
        r = shapely.union_all([p for p in shapely.get_parts(r) if p.area > 40])
        asphalt = shapely.union_all([p for p in shapely.get_parts(lk.union(shapely.polygons(np.round(box(road)[:, :, :2], 3))))])
        holes = [h for h in holes if asphalt.intersection(h).area > 0.5 * h.area]           # (a strip of yard between two walls is none)
        if r.is_empty or not holes:
            continue
        left = split(g, shapely.union_all(holes), r)
        lost = g.area - left.area
        if lost < 0.3:
            continue
        tri = [lk.cut_up(p, 0) for p in lk.polygons(left)]
        tri = np.concatenate(tri) if tri else np.zeros((0, 3, 2))
        z = t.reshape(-1, 3)
        j = cKDTree(z[:, :2]).query(tri.reshape(-1, 2))[1]
        redo[g] = np.c_[tri.reshape(-1, 2), z[j, 2]].reshape(-1, 3, 3)
        where.append([round(float(v), 1) for v in t.reshape(-1, 3).mean(0)[:2]])
        rep["low_stones_cut"] += 1
        rep["cut_m2"] += lost
    rep["cut_m2"] = round(float(rep["cut_m2"]), 1)
    rep["cut_at"] = where
    return redo, rep


def bridge_foot(zi, L):
    """The bridge in Magliaso: {file: data} with its west pavement FOOT m wide."""
    s = next((s for s in L.shapes if s.file.endswith("/ponte_magliaso.cdae")), None)
    if s is None:
        return {}
    import ponte_magliaso as pm
    with open(f"{PROJECT}/dati/ponte_magliaso.json", encoding="utf-8") as f:
        west = np.array(json.load(f)["cantonale"]["west"], float)
    line = shapely.LineString(west)
    faces = np.concatenate([np.zeros((0, 3))] + [t.reshape(-1, 3) for _, t in L.tris(s, lambda m: m in (sk.TOP, sk.KERB))])
    tree = cKDTree(faces)

    def change(W, finest, N, U):
        d = shapely.distance(line, shapely.points(W[:, :2]))
        k = (d > pm.BEAM_W + FOOT + 0.01) & (d < pm.BEAM_W + 2.2) & np.isfinite(tree.query(W, distance_upper_bound=0.003)[0])
        dz = np.zeros((len(W), 3))
        at = shapely.get_coordinates(shapely.get_point(shapely.shortest_line(line, shapely.points(W[k, :2])), 0))
        dz[k, :2] = (at - W[k, :2]) * (1 - (pm.BEAM_W + FOOT) / d[k])[:, None]
        return dz
    data = moved(zi, s, change)
    return {s.file: data} if data else {}
