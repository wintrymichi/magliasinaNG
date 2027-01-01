"""What the hand-made houses of Airolo share (2026-12-26, michi: "vai tutti", number 5 of the list; step "airolo").

The outline and the roof of every house are the survey's own (dati/airolo_case.json, taken from the finished zone ti_m3_7 with
airolo_misure.py): a mountain village is a row of roofs none of which is a plain gable, and the survey measured them. By hand
come the walls under them: colours, windows, shutters, shops, doors from the photos (docs/airolo_foto.md).

One frame for everything: u = level x + 21050 (east), v = level y - 59300 (north), z absolute.
"""
import json
import math
import os

import gottardo_kit as gk
import numpy as np
import shapely
import stazioni_kit as sk
from breno import Frame
from gottardo_case import Casa as _Casa
from gottardo_kit import METAL, PLASTER, SHEET, SLATE, SMOOTH, hue
from shapely.geometry import LineString, Point, Polygon, box
from stazioni_kit import Side, pl, rect

PIODE, TILES = "bld_roof_piode", "bld_roof_tegole"
gk.MEAN.setdefault(TILES, (176.0, 120.0, 100.0))
gk.TILE.setdefault(TILES, 3.0)
STONE = (168, 164, 156)
DATI = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dati")


class Paese:
    """A village: the origin of its frame, the measured houses (a file of airolo_misure.py), the open roofs among them that
    hide no wall, the numbers of the houses made by hand."""

    def __init__(self, origin, file, canopies=()):
        self.origin, self.file, self.canopies = origin, os.path.join(DATI, file), tuple(canopies)
        self.frame = Frame(origin, (origin[0] + 1.0, origin[1]))
        self.made, self._data = set(), {}

    def data(self):
        if not self._data:
            with open(self.file, encoding="utf-8") as f:
                self._data.update(json.load(f))
        return self._data

    def uv(self, *pts):
        """Level points as points of the frame."""
        return [(p[0] - self.origin[0], p[1] - self.origin[1]) for p in pts]


AIROLO = Paese((-21050.0, 59300.0), "airolo_case.json", ("422", "372"))      # the station's canopies
ORIGIN, FRAME, CANOPIES, data, uv = AIROLO.origin, AIROLO.frame, AIROLO.canopies, AIROLO.data, AIROLO.uv


class Survey:
    """The measured roof of a house: triangles (k, 3, 3) in the frame, looking up."""
    BY_PIECES = False       # True: a rim that runs on past the lower roof gets its wall there too (see risers)

    def __init__(self, tris, over=0.35, blocked=None):
        T = np.asarray(tris, float).reshape(-1, 3, 3)
        n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        T[n[:, 2] < 0] = T[n[:, 2] < 0][:, ::-1]
        n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        keep = n[:, 2] > 1e-4
        self.T, n = T[keep], n[keep]
        self.pl = np.c_[-n[:, 0] / n[:, 2], -n[:, 1] / n[:, 2], np.einsum("ij,ij->i", n, self.T[:, 0]) / n[:, 2]]   # z = a u + b v + c
        self.over, self.blocked, self.eaves = over, blocked, None

    def z(self, p, default=None):
        """The lowest roof over the plan point p."""
        P = self.T[:, :, :2] - np.asarray(p, float)
        q = np.roll(P, -1, axis=1)
        inside = (P[..., 0] * q[..., 1] - P[..., 1] * q[..., 0] >= -0.02).all(1)
        if not inside.any():
            return default
        a = self.pl[inside]
        return float((a[:, 0] * p[0] + a[:, 1] * p[1] + a[:, 2]).max())

    def near(self, s, t):
        """The roof over the wall s at t; where the measured roof ends inside the outline, the height it has there."""
        return next((z for z in (self.z(s.uv(t, -o)) for o in (0.06, 0.3, 0.6, 1.0, 1.6, 2.4, 3.6)) if z is not None), None)

    def under(self, s, z0, drop=0.03, step=0.25):
        """The wall (s, z) on the Side s up to the roof."""
        x = np.linspace(0, s.L, max(3, int(s.L / step) + 1))
        z = [self.near(s, min(max(t, 0.08), s.L - 0.08)) for t in x]
        have = [k for k, v in enumerate(z) if v is not None]
        if not have:                                              # no roof behind it at all: up to the nearest eaves
            c = self.T.reshape(-1, 3)
            z, have = [float(c[np.argmin(np.hypot(*(c[:, :2] - s.uv(s.L / 2)).T)), 2])] * len(x), range(len(x))
        z = np.interp(x, x[list(have)], [z[k] for k in have])
        ln = LineString(np.c_[x, z - drop]).simplify(0.06)
        return Polygon([(0.0, z0), (s.L, z0)] + list(ln.coords)[::-1])

    def reach(self, mid, o, pln):
        """How far the roof goes on over the rim at the plan point mid, outwards along o: not at all where the measured roof has
        its eaves, nor in a plane that climbs steeply outwards (a sliver that looks into the house: a horn over the roof)."""
        if self.eaves is not None and self.eaves.contains(Point(*mid)) or pln[0] * o[0] + pln[1] * o[1] > 1.0:
            return 0.0
        return self.over

    def loops(self):
        """The rims of the roof: [((a, b), plane)] the edges that only one triangle has, on plan."""
        key = lambda p: (round(p[0], 1), round(p[1], 1))
        seen = {}
        for t, pln in zip(self.T, self.pl):
            for i in range(3):
                a, b = t[i], t[(i + 1) % 3]
                k = tuple(sorted((key(a), key(b))))
                seen.setdefault(k, []).append((a, b, pln))
        return [(a, b, self.inner(a, b, pln)) for k, v in seen.items() if len(v) == 1 and k[0] != k[1] for a, b, pln in v]

    def inner(self, a, b, pln):
        """The plane that goes on over the rim a-b: some roofs of the survey end in a sliver as steep as a wall, and an
        overhang in its plane would hang down before the wall. Then the roof 0.6 m further in counts."""
        L = np.hypot(*(b - a)[:2])
        if np.hypot(*pln[:2]) < 1.3 or L < 0.12:
            return pln
        e = (b - a)[:2] / L
        mid = (a + b)[:2] / 2
        P = self.T[:, :, :2] - (mid - 0.6 * np.array([e[1], -e[0]]))
        q = np.roll(P, -1, axis=1)
        k = np.flatnonzero((P[..., 0] * q[..., 1] - P[..., 1] * q[..., 0] >= -0.02).all(1) & (np.hypot(*self.pl[:, :2].T) < 1.3))
        at = lambda c: c[0] * mid[0] + c[1] * mid[1] + c[2]
        near = [i for i in k if abs(at(self.pl[i]) - at(pln)) < 0.5]
        return self.pl[near[0]] if near else pln

    def steps(self):
        """The edges where one roof ends above another: [((a, b), upper plane, lower plane)], b - a with the lower on the right."""
        key = lambda p: (round(p[0], 1), round(p[1], 1))
        seen, out = {}, []
        for t, pln in zip(self.T, self.pl):
            for i in range(3):
                a, b = t[i], t[(i + 1) % 3]
                seen.setdefault(tuple(sorted((key(a), key(b)))), []).append((a, b, pln))
        at = lambda q, p: q[0] * p[0] + q[1] * p[1] + q[2]
        for v in seen.values():
            if len(v) != 2 or np.hypot(*(v[0][1] - v[0][0])[:2]) < 0.15:
                continue
            (a, b, p), (c, d, q) = v
            mid = (a + b)[:2] / 2
            if abs(at(p, mid) - at(q, mid)) > 0.25:
                out.append(((a, b), p, q) if at(p, mid) > at(q, mid) else ((c, d), q, p))
        return out

    def risers(self, least=0.25):
        """The walls between a roof and a lower one of the same house: Sides that look to the lower roof. The edges of the
        triangles that go on in one line are one wall."""
        at = lambda q, p: q[0] * p[0] + q[1] * p[1] + q[2]
        E = [(a[:2], b[:2]) for (a, b), _, _ in self.steps()]
        for a, b, p in self.loops():
            L = np.hypot(*(b - a)[:2])
            if L > 0.15:
                e = (b - a)[:2] / L
                # only the middle of the rim is asked: one of 40 m beside a low wing of 15 m got no wall over the wing
                n = max(1, math.ceil(L / 0.2)) if self.BY_PIECES else 1
                for i in range(n):
                    c, d = a[:2] + (b - a)[:2] * i / n, a[:2] + (b - a)[:2] * (i + 1) / n
                    mid = (c + d) / 2
                    low = self.z(mid + 0.1 * np.array([e[1], -e[0]]))
                    if low is not None and low < at(p, mid) - least:
                        E.append((c, d))
        out = []
        while E:
            a, b = E.pop()
            e = (b - a) / np.hypot(*(b - a))
            grown = True
            while grown:
                grown = False
                for i, (c, d) in enumerate(E):
                    f = (d - c) / np.hypot(*(d - c))
                    if e @ f < 0.996 or abs(e[0] * (c - a)[1] - e[1] * (c - a)[0]) > 0.12:
                        continue
                    if (c - a) @ e < (b - a) @ e + 0.3 and (d - a) @ e > -0.3:      # it touches or overlaps
                        a, b = min((a, c), key=lambda p: p @ e), max((b, d), key=lambda p: p @ e)
                        E.pop(i)
                        grown = True
                        break
            out.append(Side(a, b))
        return out

    def between(self, s, step=0.3):
        """The outline (s, z) of the wall on a Side of risers(): from the lower roof up to the upper one."""
        x = np.linspace(0.0, s.L, max(3, int(s.L / step) + 1))
        up, lo = [], []
        for t in np.clip(x, 0.06, max(0.06, s.L - 0.06)):
            hi, lw = self.z(s.uv(t, -0.12)), self.z(s.uv(t, 0.12))
            up.append(hi)
            lo.append(lw if lw is not None else self.z(s.uv(t, 0.4)))
        ok = [k for k in range(len(x)) if up[k] is not None and lo[k] is not None]
        if len(ok) < 2:
            return None
        up, lo = (np.interp(x, x[ok], [v[k] for k in ok]) for v in (up, lo))
        g = Polygon([*zip(x, lo - 0.25), *zip(x[::-1], np.maximum(up, lo - 0.2)[::-1])]).buffer(0)
        return g.simplify(0.05) if g.area > 0.05 else None

    def build(self, m, mat, col, trim=(92, 78, 66), soffit=(140, 118, 96), th=0.16):
        c, tl = hue(mat, col), gk.TILE[mat]
        for t, (a, b, _) in zip(self.T, self.pl):
            self._face(m, mat, t, a, b, c, tl, th, soffit)
        for a, b, (pa, pb, pc) in self.loops():
            e = (b - a)[:2]
            L = float(np.hypot(*e))
            if L < 0.12:
                continue
            e = e / L
            o = np.array([e[1], -e[0]])
            mid = (a + b)[:2] / 2 + 0.25 * o
            free = self.blocked is None or not self.blocked.contains(Point(*mid))
            z = lambda p: pa * p[0] + pb * p[1] + pc
            p, q = a[:2], b[:2]
            low = self.z(a[:2] / 2 + b[:2] / 2 + 0.1 * o)
            if low is not None and low < z(mid) - 0.25:           # this rim stands over another roof of the house: risers()
                m.face(PLASTER, (*p, z(p) - th), (*q, z(q) - th), (*q, z(q)), (*p, z(p)), (*o, 0), pl(trim), 4.0)
                continue
            over = self.reach((a + b)[:2] / 2, o, (pa, pb))
            if free and over and self.z(mid) is None:
                p1, q1 = p + o * over - e * 0.02, q + o * over + e * 0.02
                for t in ((p, p1, q1), (p, q1, q)):
                    self._face(m, mat, np.array([[*x, z(x)] for x in t]), pa, pb, c, tl, th, soffit)
                p, q = p1, q1
            m.face(PLASTER, (*p, z(p) - th), (*q, z(q) - th), (*q, z(q)), (*p, z(p)), (*o, 0), pl(trim), 4.0)

    @staticmethod
    def _face(m, mat, t, a, b, c, tl, th, soffit):
        f = math.sqrt(1 + a * a + b * b)
        k = math.hypot(a, b)
        dn = np.array([-a, -b]) / k if k > 1e-3 else np.array([0.0, 1.0])
        e = np.array([-dn[1], dn[0]])
        if np.cross(t[1] - t[0], t[2] - t[0])[2] < 0:
            t = t[::-1]
        m.tri(mat, [m.F.W(*p) for p in t], np.array([-a, -b, 1.0]) / f, [(p[:2] @ e / tl, -(p[:2] @ dn) * f / tl) for p in t], c)
        m.tri(PLASTER, [m.F.W(p[0], p[1], p[2] - th) for p in t[::-1]], -np.array([-a, -b, 1.0]) / f, [(p[0] / 4, p[1] / 4) for p in t[::-1]], pl(soffit))


def slopes(T):
    """The measured roof without the ridge cap and the bevelled edges the build adds (narrow steep strips a hand off the slopes)."""
    P = [Polygon(t[:, :2]) for t in T]
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    keep, out = [], T.copy()
    for i, t in enumerate(T):
        c = t.mean(0)
        if P[i].area > 0.35 * max(np.hypot(*(t[k] - t[k - 1])[:2]) for k in range(3)):     # no narrow strip: a slope of the house
            keep.append(True)
            continue
        J = [j for j in range(len(T)) if j != i and P[j].area > 3 * P[i].area and P[j].distance(Point(c[:2])) < 0.05]
        on = lambda j, p: T[j, 0, 2] - ((p[:2] - T[j, 0, :2]) @ n[j][:2]) / n[j][2]
        d = {j: float(c[2] - on(j, c)) for j in J}
        keep.append(not any(0.01 < x < 0.4 for x in d.values()))
        low = [j for j in J if -0.4 < d[j] < -0.01]
        if keep[-1] and low:                                      # a bevel at the verge: up to the slope it belongs to
            out[i, :, 2] = [on(low[0], p) for p in t]
    return out[np.array(keep)]


def filled(T, P):
    """The roof T with what it leaves open over the outline P: there the nearest slope goes on (house 27, the corner of its porch)."""
    G = [Polygon(t[:, :2]) for t in T]
    open_ = Polygon(P).difference(shapely.unary_union([g.buffer(0.01) for g in G]))
    out = list(T)
    for p in sk._polys(open_.buffer(-0.05).buffer(0.05)):
        t = T[int(np.argmin([g.distance(p) - 1e-3 * g.area for g in G]))]
        n = np.cross(t[1] - t[0], t[2] - t[0])
        for q in shapely.constrained_delaunay_triangles(p).geoms:
            c = np.array(q.exterior.coords)[:3]
            out.append(np.c_[c, t[0, 2] - ((c - t[0, :2]) @ n[:2]) / n[2]])
    return np.array(out)


class Tetto(Survey):
    """The measured roof, whose height the walls take from its slopes alone: a sliver of the survey is steeper than any slope, and
    a wall up to its plane stands as a spike through the roof (house 3)."""
    def __init__(self, *a):
        super().__init__(*a)
        L = np.hypot(*np.moveaxis(np.roll(self.T, -1, axis=1) - self.T, 2, 0)[:2]).max(1)
        G = [Polygon(t[:, :2]) for t in self.T]
        self.wide = [(g, p) for g, p, x in zip(G, self.pl, L) if g.area > 0.12 * x]

    def z(self, p, default=None):
        q = Point(*p[:2])
        d = [(g.distance(q), -(c[0] * p[0] + c[1] * p[1] + c[2])) for g, c in self.wide]
        if not d or min(d)[0] > 0.3:
            return super().z(p, default)
        return max(-z for x, z in d if x <= min(d)[0] + 0.005)


def from_roof(roof, over=0.35, blocked=None):
    """A Survey of the planes of a gottardo_kit.Roof (made with over=0)."""
    T = []
    for g, (a, b, c, *_) in roof.faces():
        for t in shapely.constrained_delaunay_triangles(g).geoms:
            T.append([(x, y, a * x + b * y + c) for x, y in np.array(t.exterior.coords)[:3]])
    return Survey(T, over, blocked)


class Casa(_Casa):
    """A house of the survey: N its key in the data of its village V."""
    V = AIROLO
    F = FRAME
    N = None
    ZLO, ZHI = 1120.0, 1230.0
    OVER = 0.35

    def __init__(self):
        if self.N is not None:
            d = self.V.data()["case"][str(self.N)]
            self.P = gk.ccw(self.V.uv(*d.get("wall", d["poly"])))
            others = [self.V.uv(*q["poly"]) for k, q in self.V.data()["case"].items() if k != str(self.N) and k not in self.V.canopies]
            self.near = shapely.unary_union([Polygon(q) for q in others if Polygon(q).distance(Polygon(self.P)) < 3.0])
            T = np.asarray(d["roof"], float).reshape(-1, 3, 3)
            T[..., 0] -= self.V.origin[0]
            T[..., 1] -= self.V.origin[1]
            self.roof = Survey(T, self.OVER, self.near)
            if "wall" in d:                                       # the walls stand back under the roof: it has its eaves there
                self.OLD = [*self.OLD, self.V.uv(*d["poly"])]
                self.roof.eaves = shapely.difference(Polygon(self.OLD[-1]).buffer(0.3), Polygon(self.P).buffer(0.2))
            W = np.asarray(d.get("dormers", []), float).reshape(-1, 3, 3)
            W[..., 0] -= self.V.origin[0]
            W[..., 1] -= self.V.origin[1]
            self.cheeks = W

    def outline(self):
        o = shapely.unary_union([Polygon(p).buffer(1.1) for p in (self.P, *self.MORE)] + [Polygon(p) for p in self.OLD])
        if self.N is None:
            return o
        keep = [Polygon(self.V.uv(*q["poly"])) for k, q in self.V.data()["case"].items() if k != str(self.N) and int(k) not in self.V.made]
        near = [q.buffer(0.12) for q in keep if q.distance(o) < 1.0]
        return o.difference(shapely.unary_union(near)) if near else o

    def build(self, A, g):
        self.g = lambda u, v: g(u + self.V.origin[0], v + self.V.origin[1])
        self.A = A
        self.draw(self.m, self.d, A)

    def free(self, s, x=None, out=0.5):
        """No neighbour stands before the Side s (at x)."""
        xs = np.linspace(0.15, 0.85, 5) * s.L if x is None else [x]
        return np.mean([self.near.contains(Point(*s.uv(t, out))) for t in xs]) < 0.5

    def dormers(self, m, d, col, cell="abbaino", roof=None):
        """The cheeks and fronts of the measured dormers, a window in every front that is large enough."""
        for t in self.cheeks:
            n = np.cross(t[1] - t[0], t[2] - t[0])
            L = np.linalg.norm(n)
            if L < 1e-3:
                continue
            for sg in (1, -1):
                m.tri(PLASTER, [m.F.W(*p) for p in t[::sg]], sg * n / L, [(p[0] / 4 + p[1] / 4, p[2] / 4) for p in t[::sg]], pl(col))


MADE = AIROLO.made           # the survey numbers of the houses that are made by hand (airolo.airolo_step fills it)


def ground_at(self, s, x, o=0.5):
    return self.g(*s.uv(x, o))


def rows(top, bottom, floor=2.85):
    """The heights of the windows' sills, from the eaves down."""
    out, z = [], top
    while z > bottom:
        out.append(z)
        z -= floor
    return out


__all__ = ["METAL", "SHEET", "SLATE", "SMOOTH", "PIODE", "TILES", "Side", "box", "rect", "sk", "Casa", "Survey", "Tetto", "filled", "slopes", "uv", "rows", "MADE", "from_roof", "Paese", "AIROLO"]
