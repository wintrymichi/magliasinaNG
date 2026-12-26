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

ORIGIN = (-21050.0, 59300.0)
FRAME = Frame(ORIGIN, (ORIGIN[0] + 1.0, ORIGIN[1]))
DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dati", "airolo_case.json")
PIODE, TILES = "bld_roof_piode", "bld_roof_tegole"
gk.MEAN.setdefault(TILES, (176.0, 120.0, 100.0))
gk.TILE.setdefault(TILES, 3.0)
STONE = (168, 164, 156)
_data = {}


def data():
    if not _data:
        with open(DATA, encoding="utf-8") as f:
            _data.update(json.load(f))
    return _data


def uv(*pts):
    """Level points as points of the frame."""
    return [(p[0] - ORIGIN[0], p[1] - ORIGIN[1]) for p in pts]


class Survey:
    """The measured roof of a house: triangles (k, 3, 3) in the frame, looking up."""

    def __init__(self, tris, over=0.35, blocked=None):
        T = np.asarray(tris, float).reshape(-1, 3, 3)
        n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        T[n[:, 2] < 0] = T[n[:, 2] < 0][:, ::-1]
        n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        keep = n[:, 2] > 1e-4
        self.T, n = T[keep], n[keep]
        self.pl = np.c_[-n[:, 0] / n[:, 2], -n[:, 1] / n[:, 2], np.einsum("ij,ij->i", n, self.T[:, 0]) / n[:, 2]]   # z = a u + b v + c
        self.over, self.blocked = over, blocked

    def z(self, p, default=None):
        """The lowest roof over the plan point p."""
        P = self.T[:, :, :2] - np.asarray(p, float)
        q = np.roll(P, -1, axis=1)
        inside = (P[..., 0] * q[..., 1] - P[..., 1] * q[..., 0] >= -0.02).all(1)
        if not inside.any():
            return default
        a = self.pl[inside]
        return float((a[:, 0] * p[0] + a[:, 1] * p[1] + a[:, 2]).max())

    def under(self, s, z0, drop=0.03, step=0.25):
        """The wall (s, z) on the Side s up to the roof."""
        x = np.linspace(0, s.L, max(3, int(s.L / step) + 1))
        z = [self.z(s.uv(min(max(t, 0.08), s.L - 0.08), -0.06)) for t in x]
        have = [k for k, v in enumerate(z) if v is not None]
        if not have:
            return None
        z = np.interp(x, x[have], [z[k] for k in have])
        ln = LineString(np.c_[x, z - drop]).simplify(0.06)
        return Polygon([(0.0, z0), (s.L, z0)] + list(ln.coords)[::-1])

    def loops(self):
        """The rims of the roof: [((a, b), plane)] the edges that only one triangle has, on plan."""
        key = lambda p: (round(p[0], 1), round(p[1], 1))
        seen = {}
        for t, pln in zip(self.T, self.pl):
            for i in range(3):
                a, b = t[i], t[(i + 1) % 3]
                k = tuple(sorted((key(a), key(b))))
                seen.setdefault(k, []).append((a, b, pln))
        return [v[0] for k, v in seen.items() if len(v) == 1 and k[0] != k[1]]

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
            if free and self.over and self.z(mid) is None:
                p1, q1 = p + o * self.over - e * 0.02, q + o * self.over + e * 0.02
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


class Casa(_Casa):
    """A house of the survey: N its key in airolo_case.json."""
    F = FRAME
    N = None
    ZLO, ZHI = 1120.0, 1230.0
    OVER = 0.35

    def __init__(self):
        if self.N is not None:
            d = data()["case"][str(self.N)]
            self.P = gk.ccw(uv(*d["poly"]))
            others = [uv(*q["poly"]) for k, q in data()["case"].items() if k != str(self.N)]
            self.near = shapely.unary_union([Polygon(q) for q in others if Polygon(q).distance(Polygon(self.P)) < 3.0])
            T = np.asarray(d["roof"], float).reshape(-1, 3, 3)
            T[..., 0] -= ORIGIN[0]
            T[..., 1] -= ORIGIN[1]
            self.roof = Survey(T, self.OVER, self.near)
            W = np.asarray(d.get("dormers", []), float).reshape(-1, 3, 3)
            W[..., 0] -= ORIGIN[0]
            W[..., 1] -= ORIGIN[1]
            self.cheeks = W

    def outline(self):
        o = shapely.unary_union([Polygon(p).buffer(1.1) for p in (self.P, *self.MORE)] + [Polygon(p) for p in self.OLD])
        if self.N is None:
            return o
        keep = [Polygon(uv(*q["poly"])) for k, q in data()["case"].items() if k != str(self.N) and int(k) not in MADE]
        near = [q.buffer(0.12) for q in keep if q.distance(o) < 1.0]
        return o.difference(shapely.unary_union(near)) if near else o

    def build(self, A, g):
        self.g = lambda u, v: g(u + ORIGIN[0], v + ORIGIN[1])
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


MADE = set()                 # the survey numbers of the houses that are made by hand (airolo_paese fills it)


def ground_at(self, s, x, o=0.5):
    return self.g(*s.uv(x, o))


def rows(top, bottom, floor=2.85):
    """The heights of the windows' sills, from the eaves down."""
    out, z = [], top
    while z > bottom:
        out.append(z)
        z -= floor
    return out


__all__ = ["METAL", "SHEET", "SLATE", "SMOOTH", "PIODE", "TILES", "Side", "box", "rect", "sk", "Casa", "Survey", "uv", "rows", "MADE"]
