"""Kerb stones between the roads and the lawns of the Ticino towns (michi, 2027-01-01, on a picture of Melide with the one wished beside it: a clean stone
kerb right at the edge of the road instead of a broad brown strip).

A road's asphalt ends in a small slope of its own that goes down into the ground, and between it and the grass there was bare earth. That
is right on a country road. Inside a town the survey's edge of the road is a kerb there too. So, where the road is open to
the ground (no pavement, yard, wall or other road beside it), the ground is level with it, and the place is built up (a pavement within WALKS m
and BUILT m2 of roofs within 50 m), at least LEAST m long:
- a stone of the pavements' granite (kerb_textures.py), TALL m over the road, its face on the road's edge;
- the ground behind it goes up to just under its top, so the lawn begins at the stone and hides the slope of the asphalt;
- the band of earth on the road beside it becomes a gutter (walk_slabs.gutters): dark asphalt, in the Godot game with dry leaves and grit.
The stones go into the shapes of the pavements next to them. A finish step after walk_slabs; not to be run twice: a level whose record has it is refused
(finish_guard), and where stones stand already none are laid.
    python lawn_kerbs.py <folder that holds levels/> [report.json]
"""
import json
import os
import sys
import time

import numpy as np
import shapely
from scipy import ndimage, signal
from scipy.spatial import cKDTree

import bng
import false_kerbs as fk
import kerb_grain as kg
import kerb_textures as kt
import low_kerbs as lk
import stone_kerbs as sk
import walk_slabs as ws
from config import LEVEL_NAME
from level_shapes import LevelShapes, Terrain, on_faces, write_files

TALL = 0.10                # m over the road
WIDE = kt.TOP_M + 0.012    # m
LEVEL = 0.97               # upward part of the normal: a flatter face is carriageway, a steeper one its slope into the ground
OPEN = (0.12, 0.3, 0.6)    # m beside the edge: nothing built here
GROUND = -0.45, 0.16       # m the ground may lie under or over the road, GROUND_AT m beside it
GROUND_AT = (0.5, 1.0)
WALKS, BUILT = 20.0, 500.0
LEAST, GAP = 5.0, 1.2      # m: a shorter run gets no stones; a shorter gap in one is closed
PIECE = 40.0               # m
UNDER_TOP = 0.02           # m the lawn begins under the stone's top
UNDER_ROAD = 0.12          # m the ground stays under the road beside the stone
HARD = ("Asphalt", "Concrete")


def up(t, least):
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    return n[:, 2] > least * np.maximum(np.linalg.norm(n, axis=1), 1e-12)


def gather(L):
    """(level faces of the carriageways, everything else that lies or stands beside a road, tops of pavements, points of roofs with their areas)."""
    none = np.zeros((0, 3, 3))
    road, other, walks, roofs, area = [none], [none], [none], [np.zeros((0, 2))], [np.zeros(0)]
    for s in L.shapes:
        if not s.file.endswith(".cdae") or "_col" in s.file:
            continue
        if s.group.startswith("buildings"):
            for _, t in L.tris(s, lambda m: m.startswith("bld_roof")):
                t = t[up(t, 0.3)]
                roofs.append(t.mean(1)[:, :2]), area.append(lk.flat_area(t))
        elif s.group in sk.ROADS:
            for m, t in L.tris(s):
                if m in sk.CARRIAGE:
                    k = up(t, LEVEL)
                    road.append(t[k])
                else:
                    other.append(t[up(t, 0.5)])
        elif s.group == sk.GROUP or s.group.startswith(("walls", "roads/", "bridges", "railway")) and s.group != ws.MARKS:
            for m, t in L.tris(s):
                t = t[up(t, 0.5)]
                other.append(t)
                if s.group == sk.GROUP:
                    walks.append(t)
    return tuple(np.concatenate(v) for v in (road, other, walks, roofs, area))


def built_up(roofs, area, p):
    """The area of the roofs within 50 m of the points p (m2), by a raster of 5 m: in Lugano a list of them for every edge of a road takes all memory."""
    if not len(p):
        return np.zeros(0)
    cell, reach = 5.0, 50.0
    lo = p.min(0) - reach - cell
    n = ((p.max(0) + reach + cell - lo) / cell).astype(int) + 1
    c = ((roofs - lo) / cell).astype(int)
    k = ((roofs >= lo) & (c < n)).all(1)
    A = np.zeros(n)
    np.add.at(A, tuple(c[k].T), area[k])
    r = int(reach / cell)
    x, y = np.mgrid[-r:r + 1, -r:r + 1]
    A = signal.fftconvolve(A, (np.hypot(x, y) <= r).astype(float), mode="same")
    return A[tuple(((p - lo) / cell).astype(int).T)]


def near_places(t, p, cell=32.0):
    """The faces t near the points p: those that cannot matter go, a whole zone of them is gigabytes."""
    if not len(t) or not len(p):
        return t[:0]
    lo = np.minimum(p.min(0), t[:, :, :2].min((0, 1))) - 2 * cell
    n = ((np.maximum(p.max(0), t[:, :, :2].max((0, 1))) - lo) / cell).astype(int) + 3
    M = np.zeros(n, bool)
    M[tuple(((p - lo) / cell).astype(int).T)] = True
    M = ndimage.binary_dilation(M, np.ones((3, 3), bool))
    k = np.ptp(t[:, :, :2], axis=1).max(1) > cell
    for c in range(3):
        k |= M[tuple(((t[:, c, :2] - lo) / cell).astype(int).T)]
    return t[k]


def open_edges(road, other, walks, roofs, area, ter):
    """The edges of the carriageways that get a stone: (points, edges a -> b with the road at the left, which)."""
    lab, P = sk.weld(road.reshape(-1, 3))
    F = lab.reshape(-1, 3)
    F = F[sk.area2(P, F) > 1e-6]
    E, _ = sk.rim(F, len(P))
    a, b = P[E[:, 0]], P[E[:, 1]]
    d = b[:, :2] - a[:, :2]
    ln = np.hypot(*d.T)
    n = np.c_[d[:, 1], -d[:, 0]] / np.maximum(ln, 1e-9)[:, None]
    mid = (a + b) / 2
    # cheap questions first: a town?
    ok = ln > 0.01
    if not len(walks) or not len(roofs):
        return P, E, np.zeros(len(E), bool)
    ok &= np.isfinite(cKDTree(walks.mean(1)[:, :2]).query(mid[:, :2], distance_upper_bound=WALKS)[0])
    i = np.flatnonzero(ok)
    sums = built_up(roofs, area, mid[i, :2])
    ok[i] = sums > BUILT
    solid = np.concatenate([near_places(t, mid[ok, :2]) for t in (road, other)])
    for f in (0.25, 0.75):
        for o in OPEN:
            i = np.flatnonzero(ok)
            q = a[i] + f * (b[i] - a[i])
            q[:, :2] += o * n[i]
            ok[i] = on_faces(q, solid, -0.9, 0.6)[0] < 0
    hard = np.isin(np.arange(len(ter.names)), [k for k, m in enumerate(ter.names) if m.startswith(HARD)])
    for o in GROUND_AT:
        i = np.flatnonzero(ok)
        q = mid[i, :2] + o * n[i]
        h = ter.at(q[:, 0], q[:, 1]) - mid[i, 2]
        r, c = (np.clip(np.round((q[:, k] - (ter.y0, ter.x0)[1 - k]) / ter.sq).astype(int), 0, ter.n - 1) for k in (1, 0))
        ok[i] = (h > GROUND[0]) & (h < GROUND[1]) & ~hard[np.minimum(ter.lay[r, c], len(hard) - 1)]
    return P, E, ok


def runs_of(P, E, ok):
    """The lines (k, 3) of the stones, the road at their left: gaps closed, short ones gone, cut in pieces."""
    ln = np.linalg.norm((P[E[:, 1]] - P[E[:, 0]])[:, :2], axis=1)
    out = []
    for run, closed in sk.chains(E):
        k = ok[run]
        if not k.any():
            continue
        if closed and not k.all():
            r = int(np.flatnonzero(~k)[0])
            run, k = np.roll(run, -r), np.roll(k, -r)
        cut = np.r_[0, np.flatnonzero(np.diff(k.astype(int))) + 1, len(k)]
        for i, (a, b) in enumerate(zip(cut[:-1], cut[1:])):        # a small gap between two stones
            if not k[a] and 0 < i < len(cut) - 2 and ln[run[a:b]].sum() < GAP:
                k[a:b] = True
        cut = np.r_[0, np.flatnonzero(np.diff(k.astype(int))) + 1, len(k)]
        for a, b in zip(cut[:-1], cut[1:]):
            if not k[a] or ln[run[a:b]].sum() < LEAST:
                continue
            line = np.r_[P[E[run[a:b], 0]], P[E[run[b - 1], 1]][None]]
            s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line[:, :2], axis=0), axis=1))]
            m = max(1, int(np.ceil(s[-1] / PIECE)))
            for u, v in zip(np.linspace(0, s[-1], m + 1)[:-1], np.linspace(0, s[-1], m + 1)[1:]):
                x = np.r_[u, s[(s > u + 0.01) & (s < v - 0.01)], v]
                out.append(np.stack([np.interp(x, s, line[:, c]) for c in range(3)], 1))
    return out


def ribbon(line):
    """The top (k, 3, 3) of the stone along a line, before it is made even."""
    g = shapely.LineString(line[:, :2]).buffer(-WIDE, single_sided=True, join_style="mitre", mitre_limit=2)
    tri = lk.cut_up(max(lk.polygons(g), key=lambda p: p.area), 0) if lk.polygons(g) else np.zeros((0, 3, 2))
    if not len(tri):
        return np.zeros((0, 3, 3))
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line[:, :2], axis=0), axis=1))]
    s = shapely.line_locate_point(shapely.LineString(line[:, :2]), shapely.points(tri.reshape(-1, 2)))
    return np.c_[tri.reshape(-1, 2), np.interp(s, d, line[:, 2]) + TALL].reshape(-1, 3, 3)


def raise_ground(ter, lines, solid):
    """The heights of the ground with the lawns up to the stones, and how many places went up."""
    q = ter.q.copy()
    unit = ter.maxh / 65535.0
    found = []
    for line in lines:
        ls = shapely.LineString(line[:, :2])
        d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line[:, :2], axis=0), axis=1))]
        lo = np.floor((line[:, :2].min(0) - 1.5 - [ter.x0, ter.y0]) / ter.sq).astype(int)
        hi = np.ceil((line[:, :2].max(0) + 1.5 - [ter.x0, ter.y0]) / ter.sq).astype(int)
        c, r = (v.ravel() for v in np.meshgrid(np.arange(lo[0], hi[0] + 1), np.arange(lo[1], hi[1] + 1)))
        k = (c >= 0) & (r >= 0) & (c < ter.n) & (r < ter.n)
        c, r = c[k], r[k]
        xy = np.c_[ter.x0 + c * ter.sq, ter.y0 + r * ter.sq]
        pt = shapely.points(xy)
        away = shapely.distance(ls, pt)
        s = shapely.line_locate_point(ls, pt)
        near = (away < 1.35) & (s > 1e-6) & (s < d[-1] - 1e-6)
        c, r, xy, away, s = c[near], r[near], xy[near], away[near], s[near]
        z = np.interp(s, d, line[:, 2])
        at = np.stack([np.interp(s, d, line[:, k]) for k in (0, 1)], 1)
        ahead = np.stack([np.interp(np.minimum(s + 0.05, d[-1]), d, line[:, k]) - np.interp(np.maximum(s - 0.05, 0), d, line[:, k]) for k in (0, 1)], 1)
        out = ahead[:, 1] * (xy[:, 0] - at[:, 0]) - ahead[:, 0] * (xy[:, 1] - at[:, 1]) > 0          # at the right: the lawn
        h = np.where(out & (away > 0.05), z + TALL - UNDER_TOP, z - UNDER_ROAD)
        found.append(np.c_[r, c, xy, z, h, out])
    if not found:
        return q, 0
    f = np.concatenate(found)                                     # one question for all: the faces are many
    f = f[(f[:, 6] == 0) | (on_faces(f[:, 2:5], solid, -0.9, 0.6)[0] < 0)]
    want = {}
    for r, c, h in f[:, [0, 1, 5]].tolist():
        want[int(r), int(c)] = min(want.get((int(r), int(c)), np.inf), h)            # the lower of two
    before = ter.q
    for (r, c), h in want.items():
        q[r, c] = max(q[r, c], int(np.floor((h - ter.z0) / unit)))
    spill(ter, q, before, lines)
    return q, int((q > before).sum())


def spill(ter, q, before, lines):
    """A corner of the ground close behind a stone draws a triangle of grass onto the asphalt before it (Melide, 2027-01-02: 15 % of the places looked
    at). Where the ground stands over the road now, its corners go down again, by halves and then to the height before."""
    at, z = [], []
    for line in lines:
        d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line[:, :2], axis=0), axis=1))]
        s = np.arange(0.1, d[-1], 0.25)
        p = np.stack([np.interp(s, d, line[:, k]) for k in range(3)], 1)
        t = np.stack([np.interp(s + 0.05, d, line[:, k]) - np.interp(s - 0.05, d, line[:, k]) for k in (0, 1)], 1)
        t /= np.maximum(np.linalg.norm(t, axis=1), 1e-9)[:, None]
        for e in (0.03, 0.15, 0.3, 0.5, 0.8):
            at.append(p[:, :2] - np.c_[t[:, 1], -t[:, 0]] * e), z.append(p[:, 2])
    at, z = np.concatenate(at), np.concatenate(z)
    c, r = ((at - [ter.x0, ter.y0]) // ter.sq).astype(np.int64).T
    ok = (c >= 0) & (r >= 0) & (c < ter.n - 1) & (r < ter.n - 1)
    at, z, c, r = at[ok], z[ok], c[ok], r[ok]
    ter.q = q
    for share in (0.5, 0.5, 0.0):
        high = ter.at(at[:, 0], at[:, 1]) > z - 0.005
        cells = np.unique(np.concatenate([(r[high] + i) * ter.n + c[high] + j for i in (0, 1) for j in (0, 1)]))
        y, x = cells // ter.n, cells % ter.n
        up = q[y, x] > before[y, x]
        y, x = y[up], x[up]
        q[y, x] = before[y, x] + ((q[y, x] - before[y, x]) * share).astype(q.dtype)
    ter.q = before


def lawn_kerbs_step(root, report=None):
    import cdae
    import optimize_level
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    L = LevelShapes(zi, lv)
    shapes = [s for s in L.shapes if s.group == sk.GROUP]
    if not any(sk.STONE in L.materials(s) for s in shapes):
        print("lawn_kerbs: no pavement with kerb stones in the level (stone_kerbs runs before), nothing done", flush=True)
        return 0
    road, other, walks, roofs, area = gather(L)
    ter = Terrain(zi, lv)
    P, E, ok = open_edges(road, other, walks, roofs, area, ter)
    lines = runs_of(P, E, ok)
    tops = [ribbon(line) for line in lines]
    keep = [i for i, t in enumerate(tops) if len(t)]
    lines, tops = [lines[i] for i in keep], [tops[i] for i in keep]
    rep = {"runs": len(lines), "stone_m": round(float(sum(np.linalg.norm(np.diff(v[:, :2], axis=0), axis=1).sum() for v in lines)))}
    redo, cut = fk.false_kerbs(L, road)
    rep.update(cut)
    twice, rep["doubled_at"] = fk.doubled(L)
    twins = cKDTree(twice) if len(twice) else None
    out = fk.bridge_foot(zi, L)
    if not lines and not redo and twins is None:
        rep.update(kg.lay(zi, L, sk.GROUP, out))
        write_files(zi, out)
        print("lawn_kerbs:", json.dumps(rep), flush=True)
        return 0
    old = list(redo)
    lines += [t.reshape(-1, 3) for t in redo.values()]                # they count as lines only for the feet and the shape they go to
    new_lines = len(tops)
    tops += list(redo.values())
    allp = np.concatenate(lines)
    feet = cKDTree(allp[:, :2]), allp[:, 2] - 0.35
    nothing = lambda xy: np.full(len(xy), np.nan)
    box = [L.bounds(s) for s in shapes]
    mid = np.array([(b[0][:2] + b[1][:2]) / 2 if b is not None else [1e9, 1e9] for b in box])
    of = np.array([int(np.argmin(np.hypot(*(mid - line[:, :2].mean(0)).T))) for line in lines])
    names = (sk.STONE, sk.WALK, ws.SLAB)
    bounds = [shapely.box(*b[0][:2], *b[1][:2]) if b is not None else shapely.Polygon() for b in box]
    hit = {i for i, b in enumerate(bounds) for g in old if b.intersects(g)}
    hit_two = {i for i, b in enumerate(box) if twins is not None and b is not None
               and ((twice > b[0] - 0.01) & (twice < b[1] + 0.01)).all(1).any()}
    wide = shapely.union_all([g.buffer(0.03) for g in old]) if old else None
    for i in sorted({*of.tolist(), *hit, *hit_two}):
        s, det = shapes[i], []
        new = sk.Soup()
        for j in np.flatnonzero(of == i):
            for piece in lk.one(tops[j], feet, nothing):
                new.add(*piece)
        g = ws.triangles(s, zi, names)
        for fine in (True, False):
            soup = sk.Soup()
            for k, m in enumerate(names):
                for t, n, u in g.get((fine, m), []):
                    if m == sk.STONE and i in hit:                    # the stones that are made again
                        k_ = ~shapely.contains_xy(wide, *t.reshape(-1, 3)[:, :2].T).reshape(-1, 3).all(1)
                        t, n, u = t[k_], n[k_], u[k_]
                    if m == sk.STONE and i in hit_two:
                        k_ = ~np.isfinite(twins.query(t.reshape(-1, 3), distance_upper_bound=0.01)[0]).reshape(-1, 3).all(1)
                        t, n, u = t[k_], n[k_], u[k_]
                    soup.add(k, t.reshape(-1, 3), n.reshape(-1, 3), u.reshape(-1, 2), np.arange(3 * len(t)).reshape(-1, 3))
            for p, n, u, t, m in zip(new.p, new.n, new.u, new.t, new.m):
                soup.add(int(m[0]), p, n, u, t - t.min())
            det.append(soup.arrays(s.pos))
        r = 0.5 * float(np.linalg.norm(np.ptp(det[0]["positions"], axis=0))) * optimize_level.PIX_K
        out[s.file] = cdae.encode_details([(max(4, round(r / sk.NEAR)), det[0]), (2, det[1])], list(names), "sidewalks_a")
    lines = lines[:new_lines]
    q, rep["ground_up"] = raise_ground(ter, lines, np.concatenate([near_places(t, allp[:, :2]) for t in (road, other)]))
    if rep["ground_up"]:
        out[ter.name] = ter.file(q)
    pts = np.concatenate([np.stack([np.interp(np.arange(0, d[-1], 0.25), d, v[:, c]) for c in (0, 1)], 1)
                          for v in lines for d in [np.r_[0, np.cumsum(np.linalg.norm(np.diff(v[:, :2], axis=0), axis=1))]]] + [np.zeros((0, 2))])
    rep.update({} if not len(pts) else ws.gutters(zi, L, pts, np.zeros((0, 3, 3)), out))
    rep.update(kg.lay(zi, L, sk.GROUP, out))
    d = f"{lv}/art/shapes/roads/"
    for name, data in {**sk.pictures(), **ws.pictures()}.items():
        out[d + name] = data
    mf = d + "main.materials.json"
    defs = json.loads(zi.read(mf))
    defs.update({m["name"]: m for m in sk.materials() + ws.materials("/" + d)})       # zone_names has renamed them on a finished level
    out[mf] = json.dumps(defs, indent=1).encode("utf-8")
    write_files(zi, out)
    rep.update(shapes=len(np.unique(of)), seconds=round(time.time() - t0))
    print("lawn_kerbs:", json.dumps(rep), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        with open(report, "w", encoding="utf-8") as f:
            json.dump({**rep, "where": [[round(float(v), 1) for v in line[len(line) // 2]] for line in lines]}, f, indent=1)
    return 0


if __name__ == "__main__":
    lawn_kerbs_step(os.path.abspath(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else None)
