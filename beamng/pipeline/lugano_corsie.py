"""Four things in the way of the lanes of Lugano (the first two: a player's pictures, supervince07, 2026-12-29), taken away by hand.

- Piazza Indipendenza: the survey's wall round the square in front of the Palazzo dei Congressi runs on for 15 m into the
  crossing, 0.15-0.25 m high: a car that comes from the lake ends on it. The road under it is whole, so the wall just goes; the paving
  ends along the line of its own curve.
- The ramp of Paradiso towards the motorway: bridges.py lays the deck as wide as the class of the road, the survey's wall
  before it says 2.5 m less on the side of the lane that goes down beside it. The deck hung over that lane, 0.6-1.5 m above it, with a
  square front, and had no parapet for 13 m because the lane was "beside" it. The deck now begins at the wall's line and comes back to its
  own edge where the lane under it has its height, with one parapet all along that starts low.
- Two ends of thin walls of the survey, 0.2-0.3 m high in a lane of a main road (4226, 2714 and 5136, 2894), found when the other lanes
  of the zone were looked through for more of them.

Finish step "lugano_corsie", on the finished level (.cdae), zone ti_1_0 only: drawn and collision shapes, wear, the AI line on the ramp. A
second run finds nothing to cut and does nothing, nor does the ramp in a zone built with the decks of 2026-12-29. rampe_lugano.py has the third picture (the paving at the lights of Paradiso).

    python lugano_corsie.py LEVELROOT [--report x.json]"""
import argparse
import glob
import json
import os

import level_shapes as ls
import numpy as np

LEVEL = "ti_1_0"
PARAPET, SIDE, STONE = "mp_bridge_parapet", "mp_road_wall", "mp_wall_stone"
THICK, HIGH, DEPTH = 0.3, 1.0, 0.6      # m: the parapet and the slab of bridges.py
LOW, RISE = 0.25, 2.5                   # m: how high the parapet begins, over how many metres it comes to HIGH
EPS = 1e-4


# ------------------------------------------------------------------ cutting
def split(tri, ring):
    """[(corners (3, 3) as weights of the triangle's own)] of what of a triangle (3, 3) lies outside of the convex ring (n, 2)
    (counterclockwise, seen from above), upright faces too; and the same of what lies inside."""
    out, rest = [], np.eye(3)
    for a, b in zip(ring, np.roll(ring, -1, 0)):
        n = np.array([b[1] - a[1], a[0] - b[0]]) / np.hypot(*(b - a))            # out of the ring
        d = (rest @ tri)[:, :2] @ n - a @ n
        out += _fan(_side(rest, d, 1))
        rest = _side(rest, d, -1)
        if len(rest) < 3:
            return out, []
    return out, _fan(rest)


def _side(w, d, s):
    """The part of the polygon w (weights) whose distances d have the sign s."""
    d, r = d * s, []
    if (d <= EPS).all():
        return np.zeros((0, 3))
    for i in range(len(w)):
        j = (i + 1) % len(w)
        if d[i] >= -EPS:
            r.append(w[i])
        if (d[i] > EPS and d[j] < -EPS) or (d[i] < -EPS and d[j] > EPS):
            t = d[i] / (d[i] - d[j])
            r.append(w[i] + t * (w[j] - w[i]))
    return np.array(r) if len(r) > 2 else np.zeros((0, 3))


def _fan(w):
    return [w[[0, i, i + 1]] for i in range(1, len(w) - 1)]


class Cut:
    """What goes in one place, and the faces that close the cut. rings: convex, counterclockwise; takes(P): do faces with the middle P
    (3,) go; faces(): [(material, 4 corners (4, 3), normal)]; groups: of the level's shapes looked at."""

    LEAST = 1e-4         # m2: less than this in a shape is not the thing to be cut

    def __init__(self):
        self.gone = 0.0

    def box(self):
        R = np.concatenate(self.rings)
        return R.min(0), R.max(0)

    def change(self, W, T, M, finest, N, U):
        q = W[T]
        lo, hi = self.box()
        near = np.flatnonzero((q[:, :, :2].max(1) > lo).all(1) & (q[:, :, :2].min(1) < hi).all(1))
        keep, src, P, NN, UU, tri = np.ones(len(T), bool), [], [], [], [], []
        lost = {}
        for f in near:
            left, hit = [np.eye(3)], 0.0
            for ring in self.rings:
                todo, left = left, []
                for w in todo:
                    t = w @ q[f]
                    o, i = split(t, ring)
                    mine = [k for k in i if self.takes((k @ t).mean(0))]
                    if not mine:
                        left.append(w)
                        continue
                    hit += sum(np.linalg.norm(np.cross((k @ t)[1] - (k @ t)[0], (k @ t)[2] - (k @ t)[0])) / 2 for k in mine)
                    left += [k @ w for k in o]
            if hit < 1e-4:
                continue
            keep[f] = False
            lost.setdefault(M[f], [0.0, f])
            lost[M[f]][0] += hit
            for w in left:
                p = w @ q[f]
                if np.linalg.norm(np.cross(p[1] - p[0], p[2] - p[0])) < 1e-5:
                    continue
                src.append(T[f][w.argmax(1)])
                P.append(p)
                n = w @ N[T[f]]
                NN.append(n / np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None])
                UU.append(w @ U[T[f]])
                tri.append([f])
        if keep.all() or sum(v[0] for v in lost.values()) < self.LEAST:
            return None
        if finest:
            self.gone += sum(v[0] for v in lost.values())
        shade = {m: f for m, (_, f) in lost.items()}
        for mat, c, way in self.faces():
            f = shade.get(mat, next(iter(shade.values())) if self.bare(M) else None)
            if f is None:
                continue
            c = np.asarray(c, float)
            if np.cross(c[1] - c[0], c[2] - c[0]) @ way < 0:
                c = c[::-1]
            e = (c[1] - c[0]) / np.linalg.norm(c[1] - c[0])
            uv = np.c_[(c - c[0]) @ e, -(c - c[0]) @ np.cross(way, e)] / 2.0               # tiles of 2 m
            for k in ([0, 1, 2], [0, 2, 3]):
                src.append(np.repeat(T[f][0], 3))
                P.append(c[k])
                NN.append(np.tile(np.asarray(way, float), (3, 1)))
                UU.append(uv[k])
                tri.append([f])
        new = None
        if P:
            new = ls.New(np.concatenate(src), np.concatenate(P), np.concatenate(NN), np.concatenate(UU),
                         np.arange(3 * len(P)).reshape(-1, 3), np.concatenate(tri), 3)
        return np.zeros(len(W)), None, keep, new

    @staticmethod
    def bare(M):
        """A collision mesh: all of one material (or none)."""
        return len(set(M)) == 1


class Square(Cut):
    """The wall of the square in the crossing of Piazza Indipendenza."""
    NAME, GROUPS = "indipendenza", ("walls",)
    A, B = np.array([6674.35, 1646.9]), np.array([6676.42, 1651.35])     # the curve of the paving, drawn on to the south
    rings = [np.array([(6674.35, 1646.9), (6676.42, 1651.35), (6677.1, 1653.0), (6678.2, 1667.0),
                       (6674.3, 1667.0)])]
    TOP, FOOT = 274.57, 273.95

    def takes(self, p):
        return p[2] < 276.0

    def faces(self):
        a, b = (6674.98, 1648.25), (6676.42, 1651.35)
        n = np.array([-(b[1] - a[1]), b[0] - a[0], 0]) / np.hypot(b[0] - a[0], b[1] - a[1])
        return [(STONE, [(*a, self.FOOT), (*b, self.FOOT), (*b, self.TOP), (*a, self.TOP)], n)]


class Ramp(Cut):
    """The side of the deck of Paradiso over the lane beside it."""
    NAME, GROUPS = "paradiso", ("roads",)
    LEAST = 5.0          # a zone built since bridges.py stops at the road beside (2026-12-29) has only slivers of that road here
    # the edge of the deck as built, from its front: x, y, z of the carriageway
    EDGE = np.array([(5489.25, -86.76, 301.17), (5490.41, -85.14, 301.26), (5491.55, -83.52, 301.35), (5492.63, -81.87, 301.44), (5493.70, -80.19, 301.54),
                     (5494.77, -78.51, 301.64), (5495.69, -77.08, 301.75), (5496.48, -75.58, 301.86), (5497.40, -73.82, 301.97), (5498.35, -72.02, 302.08),
                     (5499.28, -70.26, 302.20), (5500.15, -68.55, 302.32), (5500.96, -66.81, 302.43), (5501.81, -64.99, 302.55), (5502.66, -63.21, 302.67)])
    # the new one: from the line of the survey's wall to where the lane passes under the deck, and back to the old edge
    LINE = np.array([(5491.33, -88.24), (5500.36, -73.14), (5502.66, -63.21)])
    rings = [np.array([(5491.33, -88.24), (5500.36, -73.14), (5497.0, -71.2), (5486.6, -86.4)]),
             np.array([(5500.36, -73.14), (5502.66, -63.21), (5501.6, -62.7), (5497.0, -71.2)])]

    def top(self, x, y):
        """The height of the carriageway: the same across the deck."""
        s = self.along(np.array([x, y]))
        return np.interp(s, self._s, self.EDGE[:, 2])

    _d = np.array([0.501, 0.865])                        # the way of the ramp
    _s = (EDGE[:, :2] - EDGE[0, :2]) @ _d

    def along(self, p):
        # the sections of the deck are not square to its way: they turn with it
        c = np.array([0.8138, -0.5811])                  # across, at the front
        e = np.array([0.8895, -0.4570])                  # across, at the other end
        rel = p - self.EDGE[0, :2]
        s = rel @ self._d
        for _ in range(4):
            t = np.clip(s / self._s[-1], 0, 1)
            q = c + t * (e - c)
            q /= np.hypot(*q)
            left = np.array([np.interp(s, self._s, self.EDGE[:, k]) for k in (0, 1)])
            w = (p - left) @ q
            s = (rel - w * q) @ self._d
        return s

    def takes(self, p):
        return self.top(*p[:2]) - DEPTH - 0.05 < p[2] < self.top(*p[:2]) + HIGH + 0.1

    def stations(self):
        """[(point on the edge (2,), way into the deck (2,), height of the carriageway, metres from the start)] along the new edge."""
        L, out, s0 = self.LINE, [], 0.0
        w = [np.array([d[1], -d[0]]) / np.hypot(*d) for d in np.diff(L, axis=0)]
        end = self.EDGE[-1, :2] - self.EDGE[-2, :2]
        way = [w[0], (w[0] + w[1]) / (1 + w[0] @ w[1]), np.array([end[1], -end[0]]) / np.hypot(*end)]
        for i, (a, b) in enumerate(zip(L[:-1], L[1:])):
            n = int(np.ceil(np.hypot(*(b - a)) / 1.25))
            for k in range(n + (i == len(L) - 2)):
                p = a + (b - a) * k / n
                m = way[i] if k == 0 else way[i + 1] if k == n else w[i]
                out.append((p, m, float(self.top(*p)), s0 + np.hypot(*(p - a))))
            s0 += np.hypot(*(b - a))
        return out

    def faces(self):
        S = self.stations()
        high = [LOW + (HIGH - LOW) * min(s / RISE, 1.0) for *_, s in S]
        out = []
        for (p, m, z, _), (q, n, y, _), h, k in zip(S[:-1], S[1:], high[:-1], high[1:]):
            o = np.array([*(p - q)[::-1] * (1, -1), 0.0])                                 # out of the deck
            o /= np.linalg.norm(o) * (1 if o[:2] @ m < 0 else -1)
            a, b = p + THICK * m, q + THICK * n
            out += [(SIDE, [(*p, z - DEPTH), (*q, y - DEPTH), (*q, y), (*p, z)], o),
                    (PARAPET, [(*p, z), (*q, y), (*q, y + k), (*p, z + h)], o),
                    (PARAPET, [(*a, z), (*b, y), (*b, y + k), (*a, z + h)], -o),
                    (PARAPET, [(*p, z + h), (*q, y + k), (*b, y + k), (*a, z + h)], np.array([0, 0, 1.0]))]
        p, m, z, _ = S[0]
        a = p + THICK * m
        out.append((PARAPET, [(*p, z), (*a, z), (*a, z + LOW), (*p, z + LOW)], np.array([m[1], -m[0], 0.0]) * (1 if m[1] * self._d[0] - m[0] * self._d[1] < 0 else -1)))
        return out

    ROAD = (5485.0, -91.0, 5512.0, -58.0)                # where the ramp's AI line is looked for

    def lane(self, v):
        """The nodes (n, 4) of an AI road with those of the ramp in the middle of what is left of the deck."""
        out = v.copy()
        for i, (x, y, z, w) in enumerate(v):
            if w < 9.0 or not (self.ROAD[0] < x < self.ROAD[2] and self.ROAD[1] < y < self.ROAD[3]) or abs(z - self.top(x, y)) > 0.4:
                continue
            s = self.along(np.array([x, y]))
            k = int(np.clip(np.searchsorted(self._s, s), 1, len(self._s) - 1))
            t = self.EDGE[k, :2] - self.EDGE[k - 1, :2]
            r = np.array([t[1], -t[0]]) / np.hypot(*t)
            old = (np.array([x, y]) - self.EDGE[k, :2]) @ r                    # from the old edge to the node
            gap = [(old - w / 2) + 0.0]
            for a, b in zip(self.LINE[:-1], self.LINE[1:]):                    # and from the node back to the new one
                A = np.c_[r, -(b - a)]
                g, u = np.linalg.solve(A, a - (x, y))
                if -0.02 <= u <= 1.02 and g < 0:
                    gap.append(w / 2 + g)
            less = max(gap)
            if len(gap) > 1 and less > 0.1:
                out[i] = (*(np.array([x, y]) + r * less / 2), z, w - less)
        return out


class Stub(Cut):
    """The end of a thin wall that sticks out into a lane: from A (the edge of the road, on the middle of the wall) to B and further.
    WIDE: half the width of what goes, THIN: half the wall, TOP and FOOT: of the wall at A."""
    GROUPS, WIDE = ("walls",), 0.6

    def __init__(self):
        super().__init__()
        a, b = np.array(self.A), np.array(self.B)
        t = (b - a) / np.hypot(*(b - a))
        n = np.array([-t[1], t[0]])
        self.t, self.n = t, n
        self.rings = [np.array([a - self.WIDE * n, b + 0.3 * t - self.WIDE * n, b + 0.3 * t + self.WIDE * n, a + self.WIDE * n])]

    def takes(self, p):
        return self.FOOT - 1.0 < p[2] < self.TOP + 0.5

    def faces(self):
        a, b = np.array(self.A) - self.THIN * self.n, np.array(self.A) + self.THIN * self.n
        return [(STONE, [(*a, self.FOOT), (*b, self.FOOT), (*b, self.TOP), (*a, self.TOP)], np.array([*self.t, 0.0]))]


class StubWest(Stub):
    """The wall of a stream, 0.2 m high over the edge of the main road it goes under."""
    NAME, A, B, THIN, FOOT, TOP = "muro_4226_2714", (4223.95, 2710.40), (4226.75, 2715.2), 0.14, 282.95, 285.7


class StubNorth(Stub):
    """The end of a retaining wall in the lane under the bridge."""
    NAME, A, B, THIN, FOOT, TOP = "muro_5136_2894", (5135.42, 2895.40), (5137.1, 2892.6), 0.2, 364.74, 365.6


PLACES = (Square, Ramp, StubWest, StubNorth)


# ------------------------------------------------------------------ the level
def touches(L, s, lo, hi):
    q = L.bounds(s)
    return q is not None and bool((q[0][:2] < hi).all() and (q[1][:2] > lo).all())


def lanes(root, lv, ramp):
    """The AI roads of the ramp: how many nodes moved."""
    n = 0
    for f in sorted(glob.glob(os.path.join(root, lv, "main", "**", "items.level.json"), recursive=True)):
        with open(f, encoding="utf-8") as h:
            lines = h.read().split("\n")
        hit = 0
        for i, line in enumerate(lines):
            if '"nodes"' not in line or '"DecalRoad"' not in line:
                continue
            o = json.loads(line)
            v = np.array(o["nodes"], float)
            if not (o.get("drivability") or 0) or v.ndim != 2 or v.shape[1] != 4:
                continue
            w = ramp.lane(v)
            k = int((np.abs(w - v).max(1) > 1e-3).sum())
            if k:
                o["nodes"] = np.round(w, 4).tolist()
                lines[i] = json.dumps(o, separators=(",", ":"), ensure_ascii=False)
                hit += k
        if hit:
            with open(f + ".tmp", "w", encoding="utf-8") as h:
                h.write("\n".join(lines))
            os.replace(f + ".tmp", f)
            n += hit
    return n


def lugano_corsie_step(root, report=None, level=None):
    import bng
    from config import LEVEL_NAME
    level = level or LEVEL_NAME
    rep = {"cut": {}, "shapes": [], "nodes": 0}
    if level != LEVEL:
        print("lugano_corsie: not in this level, nothing done", flush=True)
        return rep
    zi, lv = bng.LevelFiles(root), f"levels/{level}"
    L, out = ls.LevelShapes(zi, lv), {}
    for place in PLACES:
        p = place()
        lo, hi = p.box()
        for s in L.shapes + L.others:
            if s.group.split("/")[0] not in p.GROUPS or not touches(L, s, lo, hi):
                continue
            data = ls.mended(zi, s, p.change)
            if data is not None:
                assert s.file not in out, s.file
                out[s.file] = data
                rep["shapes"].append(s.file.rsplit("/", 1)[1])
        rep["cut"][p.NAME] = round(p.gone, 1)
        if p.gone and isinstance(p, Ramp):
            rep["nodes"] = lanes(root, lv, p)
    ls.write_files(zi, out)
    if report:
        with open(report, "w") as f:
            json.dump(rep, f, indent=1)
    print("lugano_corsie:", json.dumps(rep), flush=True)
    return rep


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--report")
    a = ap.parse_args()
    lugano_corsie_step(os.path.abspath(a.root), a.report)
