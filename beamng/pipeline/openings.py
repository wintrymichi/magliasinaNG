"""The ground without the open stairs and shafts of underpasses and cellars, for the paved surfaces round them (Ticino zones).

Where a stair goes down to a footway under the road, or a shaft to an underground car park, the terrain model has a pit of 2-4 m.
The paving of the square takes its height from that model where no line of the network gives it one: it sank into the pit, and
smoothed over 4 m it made a hollow 12 m wide with the survey's little walls in it and the crossing's paint folded over the
edge of the lane (Lugano, Piazza Manzoni, 6397, 1416; a player's picture, supervince07, 2026-12-30). Nothing leads on down there
in the level, so the paving goes over the opening, at the height of the ground round it.

An opening is a survey stair (SOSF scala_importante) that touches an underground structure, or a small outline of such a structure
of its own, in paved ground, with a pit in it and higher ground on every side (a stair that leaves a slope at its foot is no pit, nor the end of a ramp),
and with no road in it (a ramp for cars). Only the surfaces of network_mesh see it: the terrain model stays as it is. The footpath that
goes down the stair stays on the paving too (network_mesh.Network._lines_over).
"""
import copy

import numpy as np
import shapely

from geo import Grid

UNDER = ("tunnel_sottopassaggio_galleria", "edificio_sotterraneo")
PAVED = ("strada_sentiero", "marciapiede", "altro_rivestimento_duro", "spartitraffico")
SMALL = 60.0                # m2: an underground outline up to this is a shaft or the head of a stair, a larger one the cellar itself
TOUCH = 1.0                 # m from a stair to the underground structure it leads to
DEEP = 0.8                  # m the ground in it lies under the lowest ground round it, at least
RIM = 1.5                   # m the pit reaches over its outline in the terrain model
RING = 2.0                  # m of ground beyond that which gives the height
FLAT = 0.3                  # m: the median distance of that ground from one plane, at most
OPEN = 0.03                 # share of that ground that may lie DEEP under the plane
LOW = 0.15                  # m under the plane: cells this low are the pit's


def find(av, roads=()):
    """The outlines of the openings in paved ground, joined where they touch. roads: LineStrings of the roads for cars."""
    S, L = av.get("SOSF", {}), av.get("LCSF", {})
    under = [g for c in UNDER for g, _ in S.get(c, [])]
    paved = [g for c in PAVED for g, _ in L.get(c, [])]
    if not under or not paved:
        return []
    ut, pt = shapely.STRtree(under), shapely.STRtree(paved)
    cand = [g for g in under if g.area <= SMALL]
    cand += [g for g, _ in S.get("scala_importante", []) if len(ut.query(g, predicate="dwithin", distance=TOUCH))]
    cand = [g for g in cand if g.area > 1.0 and
            sum(shapely.intersection(g, paved[i]).area for i in pt.query(g, predicate="intersects")) > 0.5 * g.area]
    if not cand:
        return []
    out = [p for p in shapely.get_parts(shapely.union_all([g.buffer(0.3, join_style="mitre") for g in cand])) if p.geom_type == "Polygon"]
    if len(roads):
        rt = shapely.STRtree(list(roads))
        out = [p for p in out if not any(rt.geometries[i].intersection(p).length > 2.0 for i in rt.query(p, predicate="intersects"))]
    return out


class Closed:
    """The terrain model `dtm` with the pits of the openings filled: sample() and window() as geo.Grid."""

    def __init__(self, dtm, polys):
        self.dtm, self.patches = dtm, []
        self.closed, self.places = [], []           # the outlines filled; (x, y, depth in m) of each
        for p in polys:
            g = self._patch(p)
            if g is not None:
                self.patches.append(g)
                self.closed.append(p)
        self.box = np.array([(g.x_min, g.y_max - g.a.shape[0] * g.res, g.x_min + g.a.shape[1] * g.res, g.y_max) for g in self.patches]).reshape(-1, 4)

    def on(self, dtm):
        """The same fillings over another handle of the same terrain model."""
        c = copy.copy(self)
        c.dtm = dtm
        return c

    def __getattr__(self, name):
        if name.startswith("__") or name == "dtm":  # copy and pickle ask before there is one
            raise AttributeError(name)
        return getattr(self.dtm, name)

    def _patch(self, p):
        around = p.buffer(RIM + RING)
        w, _, _ = self.dtm.window(*around.bounds, pad=3)
        a = np.array(w.a, np.float64)
        if min(a.shape) < 3:
            return None
        X, Y = np.meshgrid(w.x_min + (np.arange(a.shape[1]) + 0.5) * w.res, w.y_max - (np.arange(a.shape[0]) + 0.5) * w.res)
        hole = shapely.contains_xy(p.buffer(RIM), X, Y)
        ring = shapely.contains_xy(around, X, Y) & ~hole & np.isfinite(a)
        core = shapely.contains_xy(p, X, Y) & np.isfinite(a)
        if core.sum() < 4 or ring.sum() < 20 or np.percentile(a[ring], 5) - np.percentile(a[core], 5) < DEEP:
            return None
        c = np.array(p.centroid.coords[0])
        A = np.column_stack([X[ring] - c[0], Y[ring] - c[1], np.ones(ring.sum())])
        k, z = np.ones(len(A), bool), a[ring]
        for _ in range(4):                                # without the walls and steps in the ring
            q = np.linalg.lstsq(A[k], z[k], rcond=None)[0]
            r = np.abs(A @ q - z)
            k = r <= max(2.0 * np.median(r), 0.05)
        if np.median(r) > FLAT:
            return None
        plane = q[0] * (X - c[0]) + q[1] * (Y - c[1]) + q[2]
        if (a[ring] < plane[ring] - DEEP).mean() > OPEN:   # it goes on outside: the ramp of a garage, cut at its door
            return None
        low = hole & ~(a > plane - LOW)
        a[low] = plane[low]
        self.places.append((float(c[0]), float(c[1]), float(q[2] - np.nanmin(w.a[core]))))
        return Grid(a.astype(np.float32), w.x_min, w.y_max, w.res)

    def sample(self, x, y, *args, **kw):
        z = self.dtm.sample(x, y, *args, **kw)
        if not self.patches or not np.ndim(z):
            return z
        x, y = np.broadcast_arrays(np.asarray(x, np.float64), np.asarray(y, np.float64))
        if x.size == 0:
            return z
        b = (x.min(), y.min(), x.max(), y.max())
        for i in np.flatnonzero((self.box[:, 0] < b[2]) & (self.box[:, 2] > b[0]) & (self.box[:, 1] < b[3]) & (self.box[:, 3] > b[1])):
            g, e = self.patches[i], self.dtm.res
            m = (x > self.box[i, 0] + e) & (x < self.box[i, 2] - e) & (y > self.box[i, 1] + e) & (y < self.box[i, 3] - e)
            if m.any():
                z = np.array(z)
                z[m] = g.sample(x[m], y[m])
        return z

    def window(self, *args, **kw):
        w, r, c = self.dtm.window(*args, **kw)
        h, n = w.a.shape
        for g in self.patches:
            i, j = int(round((w.y_max - g.y_max) / w.res)), int(round((g.x_min - w.x_min) / w.res))
            r0, r1, c0, c1 = max(i, 0), min(i + g.a.shape[0], h), max(j, 0), min(j + g.a.shape[1], n)
            if r1 > r0 and c1 > c0:
                w.a = np.array(w.a)
                w.a[r0:r1, c0:c1] = g.a[r0 - i:r1 - i, c0 - j:c1 - j]
        return w, r, c
