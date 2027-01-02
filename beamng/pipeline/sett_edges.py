"""Where the asphalt of a road ends and setts or cobbles begin: one straight line from kerb to kerb (michi, 2027-01-01, a picture of Andermatt: "the
border should be straight"), and no centre line on over the stones.

The survey cuts its road polygons where the surface changes as OpenStreetMap has it, and a roundabout or a street that joins bulges over the cut. A mason
ends his rows at a straight edge. Here, on the finished level, every border between the two that runs across a road gets its chord: what lies between
the border and the chord changes its surface, in every detail level. Heights, outlines and collision stay as they are.
White lines along the road on the stones go (centre and edge lines, dashes); crossings, stop lines, arrows and letters stay.

Runs on .cdae shapes and as often as one likes: a straight border stays.
    python sett_edges.py <folder that holds levels/> [report.json]
"""
import json
import os
import sys
import time

import numpy as np
import shapely
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

import bng
import low_kerbs as lk
import walk_slabs as ws
from config import LEVEL_NAME
from level_shapes import LevelShapes, New, mended, places, write_files

ASPHALT = ("mp_road_asphalt", "mp_road_asphalt_fresh")
STONES = ("mp_road_sett", "mp_road_cobble")
WHITE = "mp_road_paint"
WIDE = (2.0, 22.0)         # m, the chord of a border that is straightened
OFF = (0.12, 6.0)          # m, how far the border leaves it
ROAD = 0.9                 # of the chord lies on the road
LEAST = 1e-5               # m2, a piece of a face
LINE = (0.35, 1.2)         # m: a piece of paint at most as wide and at least as long is a line


def road_faces(L):
    """{material: faces (k, 3, 3)} of the carriageways, drawn close up."""
    out = {m: [np.zeros((0, 3, 3))] for m in ASPHALT + STONES}
    for s in L.shapes:
        if s.group == ws.ROADS:
            for m, t in L.tris(s, lambda m: m in out):
                out[m].append(t[ws.flat(t)])
    return {m: np.concatenate(t) for m, t in out.items()}


def pieces(g):
    """The polygons in it, the smallest too: a piece left out here is a hole in the road."""
    return [p for p in shapely.get_parts(shapely.make_valid(g)) if p.geom_type == "Polygon" and p.area > LEAST]


def area_of(t):
    return lk.union(shapely.polygons(np.round(t[:, :, :2], 3))) if len(t) else shapely.Polygon()


def chord(line, road):
    """The straight line for a border (a LineString), or None."""
    q = shapely.get_coordinates(line)
    c = shapely.LineString(q[[0, -1]])
    off = shapely.distance(c, shapely.points(q)).max()
    if not WIDE[0] < c.length < WIDE[1] or not OFF[0] < off < min(OFF[1], 0.75 * c.length):
        return None
    return c if c.intersection(road).length > ROAD * c.length else None


def borders(stone, asphalt):
    """The lines where the two areas meet, as LineStrings."""
    g = stone.boundary.intersection(asphalt.buffer(0.03))
    g = shapely.union_all([p for p in shapely.get_parts(g) if p.geom_type == "LineString"])
    if g.is_empty:
        return []
    g = shapely.line_merge(g) if g.geom_type == "MultiLineString" else g
    return [p for p in shapely.get_parts(g) if p.length > WIDE[0] and not p.is_closed]


def straighten(stone, asphalt):
    """(what becomes asphalt, what becomes stone, the chords)"""
    road = stone.union(asphalt).buffer(0.05)
    to = [], []
    lines = []
    for b in borders(stone, asphalt):
        c = chord(b, road)
        if c is None:
            continue
        for p in shapely.get_parts(shapely.polygonize([shapely.node(shapely.union_all([b, c]))])):
            for k, now in enumerate((stone, asphalt)):
                g = pieces(p.intersection(now))
                to[k].extend(g)
        lines.append(c)
    # a little more, so that no needle stays along the old border; the two don't meet but at the chord's ends
    gone, come = (shapely.union_all(g).buffer(0.03, join_style="mitre") for g in to)
    return gone.difference(come), come, lines


def affine(P, V):
    """The map (2, 3) from the place (x, y) to the values V of a triangle."""
    return np.linalg.solve(np.c_[P[:, :2], np.ones(3)], V).T


def cut(P, region):
    """A triangle P (3, 3) cut by an area: (faces (x, y) inside, faces outside), turned like P."""
    t = shapely.Polygon(P[:, :2])
    return [np.concatenate([lk.cut_up(p, 0) for p in g]) if (g := pieces(x)) else np.zeros((0, 3, 2))
            for x in (t.intersection(region), t.difference(region))]


def change_surface(zi, s, jobs, rep):
    """The file of a shape with other materials in the areas of jobs: [(materials there now, area, material to be)]; None: nothing to do."""
    def change(W, T, M, finest, N, U):
        keep, new, tri = np.ones(len(T), bool), [], []
        up = ws.flat(W[T]) & (np.abs(lk.flat_area(W[T])) > 1e-4)
        for now, area, be in jobs:
            shapely.prepare(area)
            k = np.flatnonzero(np.isin(M, now) & up & keep)
            k = k[shapely.intersects(area, shapely.polygons(W[T[k]][:, :, :2]))]
            model = np.flatnonzero((M == be) & up)
            if not len(k) or not len(model):
                rep["no_model"] += int(len(k) > 0 and finest)
                continue
            mid = W[T[model]].mean(1)[:, :2]
            for i in k:
                P = W[T[i]]
                inside, outside = cut(P, area)
                if not len(inside):
                    continue
                j = model[np.hypot(*(mid - P.mean(0)[:2]).T).argmin()]
                own = affine(P, np.c_[P[:, 2], N[T[i]], U[T[i]]])
                its = affine(W[T[j]], U[T[j]].astype(np.float64))
                for q, uv, m in ((inside, its, j), (outside, own[4:], i)):
                    for f in q:
                        x = np.c_[f, np.ones(3)]
                        new.append((np.c_[f, x @ own[0]], x @ own[1:4].T, x @ uv.T, T[i]))
                        tri.append(m)
                keep[i] = False
                if finest:
                    rep["m2_to_stone" if be in STONES else "m2_to_asphalt"] += float(lk.flat_area(np.concatenate([inside, inside[:, :, :1] * 0], 2)).sum())
        if not new:
            return None
        P, n, u, src = (np.concatenate([np.asarray(r[c]) for r in new]) for c in range(4))
        n = n / np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]
        return np.zeros(len(W)), None, keep, New(src, P, n.astype(np.float32), u.astype(np.float32), np.arange(len(P)).reshape(-1, 3), np.array(tri), 3)
    return mended(zi, s, change)


def lines_on(stone, t):
    """Which faces of white paint are lines along the road on the stones."""
    gone = np.zeros(len(t), bool)
    if not len(t) or stone.is_empty:
        return gone
    ids = places(t.reshape(-1, 3)[:, :2], 200).reshape(-1, 3)
    n = ids.max() + 1
    _, c = connected_components(coo_matrix((np.ones(2 * len(t), bool), (ids[:, [0, 1]].ravel(), ids[:, [1, 2]].ravel())), shape=(n, n)), directed=False)
    c = c[ids[:, 0]]
    shapely.prepare(stone)
    on = shapely.contains_xy(stone, *t.mean(1)[:, :2].T)
    for k in np.unique(c[on]):
        f = np.flatnonzero(c == k)
        a = np.abs(lk.flat_area(t[f])).sum()
        g = lk.union(shapely.polygons(t[f][:, :, :2]))
        length = g.length / 2                                                        # of a thin band, curved or not
        if length < LINE[1] or a / length > LINE[0] or not shapely.is_valid(g):
            continue
        # a stop line or a bar lies across the road: short, and the stones go on along it only to the kerb
        m = g.centroid
        d = shapely.get_coordinates(shapely.minimum_rotated_rectangle(g))
        e = d[1:3] - d[:2]
        way = e[np.hypot(*e.T).argmax()]
        way = way / max(np.hypot(*way), 1e-9)
        across = [shapely.LineString([(m.x - 15 * v[0], m.y - 15 * v[1]), (m.x + 15 * v[0], m.y + 15 * v[1])]).intersection(stone).length for v in (way, np.array([-way[1], way[0]]))]
        if across[0] > across[1]:
            gone[f[on[f]]] = True
    return gone


def sett_edges_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    L = LevelShapes(zi, f"levels/{LEVEL_NAME}")
    F = road_faces(L)
    S = np.concatenate([F[m] for m in STONES])
    rep = {"borders": 0, "m2_to_asphalt": 0.0, "m2_to_stone": 0.0, "no_model": 0, "lines_gone_m2": 0.0}
    out = {}
    if len(S):
        # only the asphalt near the stones
        A = np.concatenate([F[m] for m in ASPHALT])
        near = shapely.STRtree(shapely.points(S.mean(1)[:, :2])).query(shapely.points(A.mean(1)[:, :2]), predicate="dwithin", distance=40.0)[0]
        asphalt = area_of(A[np.unique(near)])
        stone = area_of(S)
        gone, come, chords = straighten(stone, asphalt)
        rep["borders"] = len(chords)
        rep["at"] = [[round(v, 1) for v in c.centroid.coords[0]] for c in chords]
        jobs = []
        if not gone.is_empty:
            jobs.append((STONES, gone, ASPHALT[0]))
        for m in STONES:
            mine = shapely.union_all([p for p in pieces(come) if p.distance(area_of(F[m])) < 0.05 and (m == STONES[0] or p.distance(area_of(F[STONES[0]])) > 0.05)]) if len(F[m]) else None
            if mine is not None and not mine.is_empty:
                jobs.append((ASPHALT, mine, m))
        stone = stone.difference(gone).union(come)
        for s in L.shapes:
            mats = L.materials(s)
            if s.group == ws.ROADS and jobs and any(m in STONES for m in mats):
                data = change_surface(zi, s, jobs, rep)
                if data:
                    out[s.file] = data
            elif s.group == ws.MARKS and WHITE in mats:
                def change(W, T, M, finest, N, U):
                    k = np.flatnonzero(M == WHITE)
                    g = lines_on(stone, W[T[k]])
                    if not g.any():
                        return None
                    if finest:
                        rep["lines_gone_m2"] += float(np.abs(lk.flat_area(W[T[k[g]]])).sum())
                    keep = np.ones(len(T), bool)
                    keep[k[g]] = False
                    return np.zeros(len(W)), None, keep, None
                data = mended(zi, s, change)
                if data:
                    out[s.file] = data
    if out:
        write_files(zi, out)
    rep = {k: round(v, 1) if isinstance(v, float) else v for k, v in rep.items()}
    rep["seconds"] = round(time.time() - t0)
    print("sett_edges:", json.dumps({k: v for k, v in rep.items() if k != "at"}), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        with open(report, "w", encoding="utf-8") as f:
            json.dump(rep, f, indent=1)
    return 0


if __name__ == "__main__":
    sett_edges_step(os.path.abspath(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else None)
