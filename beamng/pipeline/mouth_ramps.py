"""The ledge between the deck of a bridge and a side road that begins on it, turned into a ramp.

bridges.py lays the deck of a main road flat across, at the height of its line. A side road that begins at a node on the deck falls
along its own line from that node, so inside the deck it is hidden and at the deck's edge it is already 0.4-0.9 m lower: a car that
turns in jumps down, or stands before a step (2026-12-29, five places in 87 zones, found by a search over the lanes).

Here the side road goes up to the edge. The ledge is measured along the mouth (the deck's height less the road's just outside) and
spread over the road's surface as a thin plate would take it (the ledge at the mouth, nothing at the border of the place, free
at the road's sides). What lies on the road, stands beside it or carries it goes up as much: paint, wear, kerbs,
walls, the collision, the far copies, plants, the ground beside it and the AI line. The deck and its parapets stay where they are;
a parapet of the deck that stands across the lane is taken out or drawn back to the lane's edge.

A place is a table in metres from its ORIGIN: DECK (the outline of the deck, corners in order), MOUTH (the part of it where the
side road leaves), AREA (how far the lift may reach: it is nothing at its border), PARAPET (boxes and how far back the end goes).
Finish step "mouth_ramps", on the finished level (.cdae), Ticino zones of PLACES only. A second run finds no ledge and does nothing.

    python mouth_ramps.py LEVELROOT [--level ti_0_7] [--report x.json]"""
import argparse
import glob
import json
import os
import re

import level_shapes as ls
import numpy as np
import road_humps
import shapely
from road_mesh import triangulate
from scipy import ndimage
from scipy.sparse import coo_matrix, diags
from scipy.sparse.linalg import spsolve

RES = 0.25              # m, the raster of the lift
IN, OUT = 0.12, 0.15    # m from the edge of the deck: where its height and the road's are read
LEAST = 0.25            # m: a lower ledge at the highest point of the mouth is none (0.15 may be left beside the lane)
MOST = 1.3              # m: a higher one is another level
ASIDE = 3.0             # m beside the road over which the ground goes back to its height
EDGE = 0.3              # m round the deck's outline: what is as high as the deck there is the deck's
OVER = 0.25             # m2 outside the deck from which a face is one of the side road
AT, SNAP = 0.25, 0.4    # m from the mouth, and from the lift found: a corner of the road that is to meet the deck
LAID = 0.012            # m the paint and the wear lie over the road
CLEAR = 0.04            # m the hidden road stays under the deck
GROUND = 0.12           # m the terrain stays under the deck
BELOW, ABOVE = 2.5, 7.0 # m round the road's surface: what belongs to it
MARGIN = 6.0            # m round the AREA: the shapes looked at
GROUPS = ("roads", "walls", "guardrails", "fences", "props", "signs")
NOT_TOP = ("mp_wear", "mp_road_wall", "mp_bridge_parapet", "mp_hard_bank", "mp_sidewalk", "mp_road_paint")


class Place:
    def __init__(self, origin, deck, mouth, area, parapet=()):
        self.o = np.array(origin, float)
        c = self.o[:2]
        self.deck = shapely.Polygon(np.array(deck) + c)
        self.mouth = shapely.LineString(np.array(mouth) + c)
        self.area = shapely.Polygon(np.array(area) + c)
        self.parapet = [(shapely.Polygon(np.array(box) + c), None if back is None else (np.array(end) + c, np.array(back)))
                        for box, end, back in parapet]


def strip(a, b, r=0.45):
    """The corners of a box r m round the line from a to b."""
    return [tuple(p) for p in shapely.LineString([a, b]).buffer(r, cap_style="square").exterior.coords[:-1]]


PLACES = {
    "ti_0_m1": Place((3153.0, -4355.0, 275.8),
                     [(-4.2, 15.4), (-1.9, 12.0), (0.1, 8.6), (-0.25, 4.07), (-0.09, 1.41), (0.06, -0.98), (4.01, 1.44), (6.55, 3.0),
                      (9.8, 5.0), (8.5, 8.5), (5.0, 13.6)],
                     [(-0.17, 2.8), (-0.09, 1.41), (0.06, -0.98), (4.01, 1.44), (6.55, 3.0), (9.8, 5.0)],
                     [(-14, -9), (1, -9), (5, -5), (10, 4.4), (5, 6), (0, 5), (-14, 5)],
                     # its last panel stands across the lane: drawn back to the lane's north edge
                     [(strip((-0.12, 4.1), (0.2, -1.0)), (0.15, -1.0), (-0.32, 4.0))]),
    "ti_0_7": Place((4155.8, 59892.2, 890.3),
                    [(-0.01, 0.03), (2.02, 0.22), (3.99, 0.40), (5.39, 0.5), (6.09, 0.54), (8.18, 0.78), (15.7, 1.2), (15.7, 10.7),
                     (-0.58, 10.41)],
                    [(-0.1, 1.6), (-0.01, 0.03), (2.02, 0.22), (3.99, 0.40), (5.39, 0.5)],
                    [(-6, -12.5), (7, -12.5), (7, 3), (-6, 2.7)]),
    "ti_m2_2": Place((-11661.4, 21385.3, 298.5),
                     [(-0.42, -0.11), (1.53, 0.48), (3.53, 1.11), (5.58, 1.81), (7.5, 2.6), (15.0, 2.6), (15.0, 9.3), (-0.23, 9.43)],
                     [(-0.38, 2.2), (-0.42, -0.11), (1.53, 0.48), (3.53, 1.11)],
                     [(-5, 2.8), (5, 2.8), (8, -4), (11, -9), (7, -13), (-4, -13), (-5, -5)]),
    "ti_m3_9": Place((-22632.6, 72467.0, 1409.1),
                     [(-0.02, 0.03), (0.01, 2.04), (0.04, 4.06), (0.07, 6.07), (0.1, 8.1), (-9.0, 9.9), (-12.06, 2.55), (-11.68, -1.65),
                      (-2.56, -3.63), (-2.35, -1.62), (-2.14, 0.4)],
                     [(0.05, 5.0), (0.04, 4.06), (0.01, 2.04), (-0.02, 0.03), (-2.14, 0.4), (-2.35, -1.62), (-2.56, -3.63)],
                     [(-3.2, -4.2), (13, -4.2), (13, 13), (-1, 13), (-3, 5)]),
    "ti_m1_6": Place((-3628.5, 49496.0, 895.5),
                     [(-5.7, -10.6), (-8.17, -5.62), (-3.58, 1.27), (-1.32, 0.22), (1.31, -0.3), (-1.9, -5.13), (3.48, -4.78), (2.4, -10.1)],
                     [(-4.3, 0.2), (-3.58, 1.27), (-1.32, 0.22), (1.31, -0.3), (-1.9, -5.13), (3.48, -4.78)],
                     [(-5.0, 0.0), (-4.3, 1.5), (5.5, 14.0), (12.0, 7.5), (4.5, 0.0), (4.5, -5.5), (-3, -5.5)],
                     [(strip((-3.55, 1.15), (-1.35, 0.15)), None, None)]),                     # across the lane: out
}


# ------------------------------------------------------------------ the lift
def top_raster(T, x0, y0, w, h):
    """The heights (h, w) of the highest of the faces T (k, 3, 3) at the centres of a raster of RES m (nan: none)."""
    Z = np.full((h, w), np.nan)
    for t in T:
        (ax, ay), (bx, by), (cx, cy) = (t[:, :2] - (x0, y0)) / RES - 0.5
        d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(d) < 1e-9:
            continue
        i0, i1 = max(int(np.ceil(min(ax, bx, cx) - 1e-6)), 0), min(int(np.floor(max(ax, bx, cx) + 1e-6)), w - 1)
        j0, j1 = max(int(np.ceil(min(ay, by, cy) - 1e-6)), 0), min(int(np.floor(max(ay, by, cy) + 1e-6)), h - 1)
        if i1 < i0 or j1 < j0:
            continue
        i, j = np.meshgrid(np.arange(i0, i1 + 1), np.arange(j0, j1 + 1))
        a = ((by - cy) * (i - cx) + (cx - bx) * (j - cy)) / d
        b = ((cy - ay) * (i - cx) + (ax - cx) * (j - cy)) / d
        k = (a > -1e-6) & (b > -1e-6) & (a + b < 1 + 1e-6)
        z = a * t[0, 2] + b * t[1, 2] + (1 - a - b) * t[2, 2]
        s = Z[j0:j1 + 1, i0:i1 + 1]
        s[k] = np.fmax(s[k], z[k])
    return Z


def height_at(T, P):
    """The height of the highest of the faces T at the points P (n, 2) (nan: none)."""
    out = np.full(len(P), np.nan)
    i, j = shapely.STRtree(shapely.points(P)).query(shapely.polygons(T[:, :, :2]), predicate="intersects")
    for f, p in zip(i, j):
        n = np.cross(T[f, 1] - T[f, 0], T[f, 2] - T[f, 0])
        out[p] = np.fmax(out[p], T[f, 0, 2] - ((P[p] - T[f, 0, :2]) * n[:2]).sum() / n[2])
    return out


class Lift:
    """How far the things round a mouth go up. T (k, 3, 3): the top faces of the road surfaces round the place p."""

    def __init__(self, p, T):
        self.p = p
        c = T.mean(1)
        T = T[np.abs(c[:, 2] - p.o[2]) < 5]
        self.T = T
        self.ring = p.deck.buffer(0)
        self.reach = p.area.union(self.ring)
        S = np.array([p.mouth.interpolate(s).coords[0] for s in np.arange(0.05, p.mouth.length, 0.1)])
        seg = np.array([np.subtract(*(p.mouth.interpolate(min(s + e, p.mouth.length)).coords[0] for e in (0.02, -0.02)))
                        for s in np.arange(0.05, p.mouth.length, 0.1)])
        n = np.c_[seg[:, 1], -seg[:, 0]] / np.linalg.norm(seg, axis=1)[:, None]
        n[shapely.contains_xy(self.ring, *(S + n * 0.05).T)] *= -1            # out of the deck
        up, low = height_at(T, S - n * IN), height_at(T, S + n * OUT)
        led = up - low
        ok = np.isfinite(led) & (led < MOST)
        self.ledge = 0.0
        if ok.sum() < 3 or led[ok].max() < LEAST:
            return
        led = np.interp(np.arange(len(S)), np.flatnonzero(ok), np.clip(led[ok], 0, None))
        self.S, self.led, self.ledge = S, ndimage.gaussian_filter1d(led, 1.5, mode="nearest"), float(led.max())
        self.solve()

    def solve(self):
        p = self.p
        b = np.array(p.area.buffer(MARGIN).bounds)
        self.x0, self.y0 = b[:2]
        w, h = np.ceil((b[2:] - b[:2]) / RES).astype(int)
        X, Y = np.meshgrid(self.x0 + (np.arange(w) + 0.5) * RES, self.y0 + (np.arange(h) + 0.5) * RES)
        P = np.c_[X.ravel(), Y.ravel()]
        self.top = top_raster(self.T, self.x0, self.y0, w, h)
        self.inside = shapely.contains_xy(self.ring, X, Y)
        road = np.isfinite(self.top) & ~self.inside & shapely.contains_xy(p.area, X, Y)
        near = shapely.distance(p.mouth, shapely.points(P)).reshape(h, w)
        edge = shapely.distance(shapely.boundary(p.area), shapely.points(P)).reshape(h, w)
        fix = np.full((h, w), np.nan)
        fix[road & (edge < RES)] = 0
        m = road & (near < RES * 1.2)
        i = ((P[m.ravel()][:, None] - self.S[None]) ** 2).sum(2).argmin(1)
        fix[m] = self.led[i]
        # a thin plate on the cells of the road (a skin, Laplace's equation, falls too fast beside the end of the mouth)
        lab, _ = ndimage.label(road)
        road &= np.isin(lab, np.unique(lab[m]))
        num = np.full((h, w), -1)
        k = np.flatnonzero(road.ravel())
        num.ravel()[k] = np.arange(len(k))
        A, B = [], []
        for a, c in ((num[:, :-1], num[:, 1:]), (num[:-1], num[1:])):
            q = (a >= 0) & (c >= 0)
            A += [a[q], c[q]]
            B += [c[q], a[q]]
        G = coo_matrix((np.ones(sum(map(len, A))), (np.concatenate(A), np.concatenate(B))), shape=(len(k),) * 2).tocsr()
        M = diags(np.asarray(G.sum(1)).ravel()) - G
        f = fix.ravel()[k]
        free, held = np.isnan(f), ~np.isnan(f)
        v = np.where(held, f, 0.0)
        if free.any() and held.any():
            K = (M @ M).tocsr()
            v[free] = spsolve((K[free][:, free] + diags(np.full(free.sum(), 1e-9))).tocsc(), -K[free][:, held] @ f[held])
            v = np.clip(v, 0, self.led.max())
        self.road = road
        V = np.zeros((h, w))
        V.ravel()[k] = v
        d, (r, c) = ndimage.distance_transform_edt(~road, return_indices=True)
        self.far = d * RES
        self.V = ndimage.gaussian_filter(V[r, c], 1.0)
        self.V[m] = V[m]
        self.surf = np.where(road, self.top, np.nan)[r, c]                    # the road's height, at the cell nearest to it

    def _grid(self, G, P, order=1):
        q = [(P[:, 1] - self.y0) / RES - 0.5, (P[:, 0] - self.x0) / RES - 0.5]
        return ndimage.map_coordinates(G, q, order=order, mode="nearest")

    def field(self, P):
        """The lift (n,) at the points P (n, 2) of the road and beside it, and the road's height there."""
        far = self._grid(self.far, P)
        t = np.clip((far - 0.6) / ASIDE, 0, 1)
        dz = self._grid(self.V, P) * (1 - t * t * (3 - 2 * t))
        x, y = P.T
        dz[(x < self.x0) | (y < self.y0) | (x > self.x0 + self.V.shape[1] * RES) | (y > self.y0 + self.V.shape[0] * RES)] = 0
        return np.clip(dz, 0, None), self._grid(self.surf, P, 0)

    def up(self, W, ground=False, lies=None):
        """How far the points W (n, 3) go up. Points of the deck, and what stands on it, stay. lies: these are points of the road
        (0) or of what lies so many m over it: at the mouth they come to the deck's own height."""
        out = np.zeros(len(W))
        k = np.flatnonzero(shapely.contains_xy(self.p.area.buffer(MARGIN), *W[:, :2].T))
        if not len(k):
            return out
        P = W[k]
        dz, s = self.field(P[:, :2])
        dz[(P[:, 2] < s - (1.0 if ground else BELOW)) | (P[:, 2] > s + ABOVE)] = 0
        if lies is not None:                                                # another road beside it stays
            dz[~shapely.contains_xy(self.reach, *P[:, :2].T)] = 0
        if ground:                                                          # up to the road, not over it
            dz = np.clip(np.minimum(dz, s + dz - P[:, 2]), 0, None)
        on = np.flatnonzero(shapely.contains_xy(self.ring.buffer(EDGE), *P[:, :2].T) & (dz > 0))
        if len(on):
            H = height_at(self.T, self.pulled(P[on, :2]))
            H = np.where(np.isfinite(H), H, -np.inf)
            was = dz[on].copy()
            under = shapely.contains_xy(self.ring.buffer(0.03), *P[on, :2].T)
            lid = np.where(under, H - (GROUND if ground else CLEAR) - P[on, 2], np.inf)      # under the deck it stays under the deck
            dz[on] = np.where(P[on, 2] < H - 0.05, np.clip(np.minimum(dz[on], lid), 0, None), 0)
            if lies is not None:
                to = H + lies - P[on, 2]
                snap = (np.abs(to - was) < SNAP) & \
                    (shapely.distance(self.p.mouth, shapely.points(P[on, :2])) < AT) & (P[on, 2] < H - 0.05)
                dz[on] = np.where(snap, to, dz[on])
        out[k] = np.where(dz > 0.003, dz, 0)
        return out

    def pulled(self, P):
        """The points P, those at the deck's edge drawn a little into it."""
        core = self.ring.buffer(-0.03)
        q = shapely.shortest_line(core, shapely.points(P))
        return np.where(shapely.contains_xy(core, *P.T)[:, None], P, shapely.get_coordinates(shapely.get_point(q, 0)))


# ------------------------------------------------------------------ the side road under the deck
def clip_under(p, top):
    """The change for level_shapes.mended: the faces of the side road that go on under the deck end at its edge. Their corners
    are far apart: lifted at the mouth they would come through the deck. top(P): the height of the road's highest face."""
    core = p.deck.buffer(-0.03, join_style="mitre")
    shapely.prepare(core)

    def change(W, T, M, finest, N, U):
        q = W[T]
        n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
        flat = np.flatnonzero((n[:, 2] > 0.5 * np.maximum(np.linalg.norm(n, axis=1), 1e-9)) & (np.abs(q[:, :, 2].mean(1) - p.o[2]) < 5))
        g = shapely.polygons(q[flat][:, :, :2])
        k = shapely.is_valid(g) & shapely.intersects(core, g)
        flat, g = flat[k], g[k]
        part = shapely.intersection(g, core)
        k = (shapely.area(part) > 1e-3) & (shapely.area(g) - shapely.area(part) > OVER)      # (the deck's own faces lie in it)
        flat, g, part = flat[k], g[k], part[k]
        if not len(flat):
            return None
        c = shapely.get_coordinates(shapely.point_on_surface(part))
        z = q[flat, 0, 2] - ((c - q[flat, 0, :2]) * n[flat, :2]).sum(1) / n[flat, 2]
        k = z < top(c) - 0.05
        keep = np.ones(len(T), bool)
        keep[flat[k]] = False
        src, P, NN, UU, tri = [], [], [], [], []
        for f, rest in zip(flat[k], shapely.difference(g[k], core)):
            t = triangulate(rest)
            if not len(t):
                continue
            e, h = t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]
            cw = e[:, 0] * h[:, 1] < e[:, 1] * h[:, 0]
            v = np.where(cw[:, None, None], t[:, ::-1], t).reshape(-1, 2)
            w = np.linalg.solve(np.c_[q[f][:, :2], np.ones(3)].T, np.c_[v, np.ones(len(v))].T).T
            src.append(T[f][w.argmax(1)])
            P.append(np.c_[v, w @ q[f][:, 2]])
            m = w @ N[T[f]]
            NN.append(m / np.maximum(np.linalg.norm(m, axis=1), 1e-9)[:, None])
            UU.append(w @ U[T[f]])
            tri.append(np.full(len(t), f))
        if keep.all():
            return None
        new = None
        if src:
            s = np.concatenate(src)
            new = ls.New(s, np.concatenate(P), np.concatenate(NN), np.concatenate(UU), np.arange(len(s)).reshape(-1, 3), np.concatenate(tri), 3)
        return np.zeros(len(W)), None, keep, new
    return change


# ------------------------------------------------------------------ the parapet across the lane
def cut_parapet(p, H):
    """The change for level_shapes.mended: the upright pieces in the boxes of p.parapet that reach over the deck go, or come
    back with their end drawn back."""
    def change(W, T, M, finest, N, U):
        keep, src, P, tri = np.ones(len(T), bool), [], [], []
        for box, back in p.parapet:
            k = np.flatnonzero(shapely.contains_xy(box, *W[:, :2].T)[T].all(1))
            k = k[(W[T[k], 2].max(1) > H + 0.3) & (W[T[k], 2].max(1) < H + 2.0)]
            keep[k] = False
            if back is not None and len(k):
                q = W[T[k]].reshape(-1, 3).copy()
                q[np.linalg.norm(q[:, :2] - back[0], axis=1) < 0.6, :2] += back[1]
                src.append(T[k].ravel()), P.append(q), tri.append(k)
        if keep.all():
            return None
        new = None
        if src:
            s = np.concatenate(src)
            new = ls.New(s, np.concatenate(P), N[s], U[s], np.arange(len(s)).reshape(-1, 3), np.concatenate(tri), corners=3)
        return np.zeros(len(W)), None, keep, new
    return change


# ------------------------------------------------------------------ the level
def top_faces(L, p):
    b = np.array(p.area.union(p.deck).buffer(3).bounds)
    out = [np.zeros((0, 3, 3))]
    for s in L.shapes:
        if s.group != "roads/surfaces" or not touches(L, s, b):
            continue
        for _, t in L.tris(s, lambda m: not m.startswith(NOT_TOP)):
            t = t[(t[:, :, :2].max(1) > b[:2]).all(1) & (t[:, :, :2].min(1) < b[2:]).all(1)]
            out.append(t[ls.normals_of(t)[:, 2] > 0.5])
    return np.concatenate(out)


def touches(L, s, b):
    q = L.bounds(s)
    return q is not None and bool((q[0][:2] < b[2:]).all() and (q[1][:2] > b[:2]).all())


def shapes_up(zi, L, p, lift, out, rep):
    b = np.array(p.area.buffer(MARGIN).bounds)
    H = float(np.nanmedian(height_at(lift.T, lift.S - 0)) if lift.ledge else p.o[2])
    count = {}
    for s in L.shapes + L.others:
        count[s.file] = count.get(s.file, 0) + 1
    for s in L.shapes + L.others:
        if s.group.split("/")[0] not in GROUPS or s.group == "props/shopfronts" or not touches(L, s, b):
            continue
        if count[s.file] > 1 or s.rot is not None and not np.allclose(s.rot, np.eye(3)):
            rep["left"].append(s.file.rsplit("/", 1)[1])                       # (none in the places so far)
            continue

        lies = 0.0 if s.group == "roads/surfaces" else LAID if s.group == "roads/markings" else None

        def change(W, finest, N, U, lies=lies):
            dz = lift.up(W, lies=lies)
            rep["corners"] += int((dz > 0).sum())
            return dz
        src = _With(zi, out)
        data = ls.moved(src, s, change)
        if p.parapet and s.group == "roads/surfaces":
            cut = ls.mended(_With(zi, {s.file: data} if data else out), s, cut_parapet(p, H))
            rep["parapets"] += cut is not None
            data = cut or data
        if data is not None:
            out[s.file] = data
            rep["shapes"].append(s.file.rsplit("/", 1)[1])


class _With:
    """The level's files with some of them changed."""

    def __init__(self, zi, new):
        self.zi, self.new = zi, new

    def read(self, n):
        return self.new[n] if n in self.new else self.zi.read(n)


def ends_at_the_deck(zi, L, p, T):
    """The files of the road surfaces whose faces went on under the deck."""
    out, b = {}, np.array(p.deck.bounds)
    for s in L.shapes + L.others:
        if s.group == "roads/surfaces" and touches(L, s, b):
            data = ls.mended(zi, s, clip_under(p, lambda P: height_at(T, P)))
            if data is not None:
                out[s.file] = data
    return out


def ground_up(ter, lift, q):
    b = np.array(lift.p.area.buffer(MARGIN).bounds)
    c0, r0 = np.clip(np.floor((b[:2] - (ter.x0, ter.y0)) / ter.sq).astype(int), 0, ter.n - 1)
    c1, r1 = np.clip(np.ceil((b[2:] - (ter.x0, ter.y0)) / ter.sq).astype(int) + 1, 1, ter.n)
    X, Y = np.meshgrid(ter.x0 + np.arange(c0, c1) * ter.sq, ter.y0 + np.arange(r0, r1) * ter.sq)
    z = ter.heights(r0, r1, c0, c1)
    dz = lift.up(np.c_[X.ravel(), Y.ravel(), z.ravel()], ground=True).reshape(z.shape)
    open_ = ter.q[r0:r1, c0:c1] > 0
    dz = np.where(open_, dz, 0)
    q[r0:r1, c0:c1] = np.where(dz > 0, np.clip(np.floor((z + dz - ter.z0) / ter.maxh * 65535), 0, 65535), q[r0:r1, c0:c1]).astype(q.dtype)
    # no ground through the road where the lift changes fast
    new = lift.T.copy()
    new[:, :, 2] += lift.up(new.reshape(-1, 3), lies=0.0).reshape(-1, 3)
    k = np.abs(new[:, :, 2] - lift.T[:, :, 2]).max(1) > 0.003
    was = new[k].copy()
    was[:, :, 2] += 1.0
    if k.any():
        road_humps.cap_terrain(ter, q, was, new[k])
    return int((dz > 0).sum())


def rows_up(root, lv, lift, rep):
    """The AI roads, the lamps' lights and the plants."""
    base = os.path.join(root, *lv.split("/"))
    for f in sorted(glob.glob(f"{base}/main/**/items.level.json", recursive=True)) + sorted(glob.glob(f"{base}/forest/*.forest4.json")):
        with open(f, encoding="utf-8") as h:
            lines = h.read().split("\n")
        hit = 0
        for i, line in enumerate(lines):
            if not line.strip():
                continue
            key = "nodes" if '"nodes"' in line else "pos" if f.endswith(".forest4.json") else "position" if '"position"' in line else None
            if key is None:
                continue
            if key != "nodes":                                                 # quick look at the place first
                m = re.search(rf'"{key}"\s*:\s*\[\s*([-\d.eE+]+)\s*,\s*([-\d.eE+]+)', line)
                if not m or np.abs(np.array(m.groups(), float) - lift.p.o[:2]).max() > 40:
                    continue
            o = json.loads(line)
            if key == "position" and o.get("class") not in ("SpotLight", "PointLight"):
                continue
            v = np.array(o[key], float) if key == "nodes" else np.array([o[key]], float)
            dz = lift.up(v[:, :3], ground=key == "pos", lies=0.0 if key == "nodes" else None)
            if not dz.any():
                continue
            v[:, 2] += dz
            o[key] = np.round(v, 4).tolist() if key == "nodes" else np.round(v[0], 4).tolist()
            lines[i] = json.dumps(o, separators=(",", ":"), ensure_ascii=False)
            hit += 1
            rep["rows"][key] = rep["rows"].get(key, 0) + 1
        if hit:
            with open(f + ".tmp", "w", encoding="utf-8") as h:
                h.write("\n".join(lines))
            os.replace(f + ".tmp", f)


def mouth_ramps_step(root, report=None, level=None):
    import bng
    from config import LEVEL_NAME
    level = level or LEVEL_NAME
    p = PLACES.get(level)
    if p is None:
        print("mouth_ramps: no such place in this level, nothing done", flush=True)
        return {"ledge": 0}
    zi, lv = bng.LevelFiles(root), f"levels/{level}"
    L = ls.LevelShapes(zi, lv)
    lift = Lift(p, top_faces(L, p))
    rep = {"ledge": round(lift.ledge, 2), "corners": 0, "shapes": [], "left": [], "parapets": 0, "rows": {}, "terrain": 0}
    if lift.ledge:
        out = ends_at_the_deck(zi, L, p, lift.T)
        L.zi = _With(zi, out)
        L._bounds.clear()
        lift = Lift(p, top_faces(L, p))
        shapes_up(zi, L, p, lift, out, rep)
        ter = ls.Terrain(zi, lv)
        q = ter.q.copy()
        rep["terrain"] = ground_up(ter, lift, q)
        if rep["terrain"]:
            out[ter.name] = ter.file(q)
        rows_up(root, lv, lift, rep)
        ls.write_files(zi, out)
    if report:
        with open(report, "w") as f:
            json.dump(rep, f, indent=1)
    print("mouth_ramps:", json.dumps(rep), flush=True)
    return rep


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--level", help="the level's folder name; or else that of the configuration")
    ap.add_argument("--report")
    a = ap.parse_args()
    mouth_ramps_step(os.path.abspath(a.root), a.report, a.level)
