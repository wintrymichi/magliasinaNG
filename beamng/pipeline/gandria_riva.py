"""The shore of Gandria by hand from free photos, the orthophoto and the heights of the survey (2026-12-26): the quay of field stones the houses stand
on, the slip with the rowing boats below the tall yellow house, the landing stage with its white posts and the ticket hut, the open boat sheds
before the long house, palms, tables on the terraces. Photos: docs/gandria_foto.md.

CREST is the edge of the quay from west to east, the lake on the right, with its height. The level's shore came from coarse data: teeth of
ground in the water, bits of wall and asphalt over them. All of that before the crest goes (sink, take_ground); behind it lie slabs that
follow the ground. No road and no lane of the AI cars is near.
"""
import json
import math
import os
import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon, box
import bellinzona_kit as bk
import bng
import facciate as fc
import gandria_alto as ga
import gandria_kit as gk
import lugano_riva as lr
import morcote_kit as mk
import morcote_riva as mr
import stazione_ponte_tresa as spt
import water
from breno import Ground
from case_kit import Frame
from config import LEVEL_NAME
from facciate import STONE
from gandria_kit import GREY, LIME, RUBBLE, WHITE
from lugano_riva import METAL
from morcote_riva import LAKE, place, post, put_bytes, rail, umbrella

CREST = np.array((
    (10214.0, 1650.4, 272.0), (10221.0, 1649.6, 272.0), (10229.0, 1648.6, 272.0), (10234.5, 1649.2, 271.9), (10236.0, 1652.4, 271.9), (10247.0, 1656.0, 271.9), (10257.0, 1655.0, 271.6), (10268.0, 1658.6, 271.8),
    (10272.0, 1660.6, 271.6), (10277.0, 1662.9, 271.5), (10281.5, 1664.8, 271.8), (10284.0, 1668.0, 271.9), (10284.6, 1671.2, 272.3), (10289.0, 1671.2, 272.3), (10291.0, 1667.8, 272.3), (10293.4, 1667.9, 272.3),
    (10295.6, 1672.0, 272.2), (10302.0, 1673.5, 272.0), (10303.8, 1677.0, 272.2), (10319.8, 1683.3, 272.2), (10322.5, 1685.5, 272.4), (10323.4, 1689.0, 272.4), (10328.2, 1689.4, 272.2), (10329.6, 1688.0, 271.6),
    (10335.4, 1688.9, 271.6), (10333.2, 1696.3, 270.72), (10341.0, 1699.9, 270.7), (10350.0, 1702.9, 270.7), (10355.3, 1705.3, 270.8), (10356.5, 1703.0, 271.9), (10360.0, 1701.0, 272.3), (10364.0, 1703.2, 272.3),
    (10370.6, 1706.2, 272.1), (10373.0, 1712.5, 272.1), (10376.0, 1721.0, 271.9), (10379.0, 1725.0, 271.9), (10381.0, 1727.0, 272.1), (10384.5, 1727.9, 272.3), (10394.0, 1730.9, 272.4), (10401.0, 1733.4, 272.4),
    (10404.0, 1736.0, 272.4), (10408.3, 1736.6, 272.4), (10413.0, 1739.8, 272.4), (10416.2, 1738.4, 272.3), (10418.0, 1742.0, 272.3), (10416.0, 1746.5, 272.3), (10414.6, 1751.0, 272.4), (10421.0, 1755.6, 272.3),
    (10426.0, 1757.2, 272.7), (10431.8, 1759.2, 272.6), (10446.8, 1764.6, 271.8), (10448.0, 1767.4, 272.0), (10456.0, 1771.8, 272.3), (10463.5, 1773.1, 271.6), (10470.0, 1776.0, 271.4), (10479.4, 1780.4, 271.4),
    (10477.4, 1788.0, 271.7), (10479.2, 1790.3, 271.6), (10484.0, 1790.3, 272.4), (10488.5, 1786.3, 272.7), (10495.5, 1792.6, 272.8), (10499.0, 1796.0, 272.8), (10502.0, 1794.8, 272.4), (10505.2, 1798.5, 272.4),
    (10505.2, 1801.0, 272.6), (10509.4, 1806.3, 272.6)))
line = LineString(CREST[:, :2])
AT = np.array([line.project(Point(p)) for p in CREST[:, :2]])
SLIP = (line.project(Point(10333.2, 1696.3)), line.project(Point(10355.3, 1705.3)))      # where the ground runs down to the water
FAR = [(10530.0, 1790.0), (10440.0, 1700.0), (10330.0, 1630.0), (10200.0, 1615.0), (10214.0, 1640.0)]
LAKE_SIDE = Polygon([*line.coords, *FAR]).buffer(0).intersection(line.buffer(30.0))
SLABS, CONCRETE = (190, 184, 172), (176, 172, 164)
MATS = ("mp_hard_asphalt", "mp_path_paved", "mp_road_wall", "mp_bridge_parapet", "mp_road_asphalt")
# the open boat sheds before the long house: the four corners of the roof (lake side first, from the left), height there and at the back
SHEDS = (((10234.9, 1651.5), (10242.3, 1654.1), (10241.0, 1657.6), (10233.6, 1655.0), 274.1, 275.3), ((10245.0, 1651.0), (10256.6, 1654.6), (10254.9, 1659.5), (10243.4, 1655.6), 274.0, 275.5))


def height(s):
    """The height of the quay at the arc length s."""
    return np.interp(s, AT, CREST[:, 2])


def at(s, off=0.0):
    """The point off m inland of the crest at arc length s and the direction along it."""
    p, q = (np.array(line.interpolate(min(max(k, 0.0), line.length)).coords[0]) for k in (s - 0.3, s + 0.3))
    t = (q - p) / np.hypot(*(q - p))
    return np.array(line.interpolate(s).coords[0]) + off * np.array([-t[1], t[0]]), t


class Quay:
    """The slabs behind the crest and how high one stands there."""

    def __init__(self, g):
        self.g = g
        houses = shapely.unary_union([p.buffer(-0.25) for p, *_ in ga.tones() if p.distance(line) < 14.0])
        sheds = shapely.unary_union([Polygon(s[:4]) for s in SHEDS])
        open_ = Polygon([(10413.5, 1754.7), (10420.0, 1758.8), (10424.6, 1751.4), (10417.4, 1746.8)]).union(Polygon([(10406.9, 1737.2), (10412.5, 1741.5), (10409.4, 1745.6), (10403.8, 1741.4)])).union(sheds.buffer(0.5))
        strip = line.buffer(7.5).difference(LAKE_SIDE).difference(houses.difference(open_))
        strip = strip.buffer(-0.05).buffer(0.05)
        self.poly = shapely.union_all([p for p in getattr(strip, "geoms", [strip]) if p.area > 0.5 and p.distance(line) < 0.5])

    def __call__(self, x, y):
        s, d = line.project(Point(x, y)), line.distance(Point(x, y))
        base = height(s) + (0.16 * d if SLIP[0] - 0.5 < s < SLIP[1] + 0.5 else 0.03 * d)
        return max(base, self.g(x, y) + 0.05) if d > 1.2 else base


def boat(d, x, y, z, a, L, kind, col, tilt=0.0):
    """A rowing boat, afloat or hauled up: its keel at z, the bow lifted by tilt."""
    paint = {water.WHITE: col, water.INSIDE: (222, 212, 190), water.DARK: (46, 48, 52), water.BLUE: col}
    u, c = np.array([math.cos(a), math.sin(a)]), np.array([x, y])
    for mat, T in water.place(water.boat(L, L * 0.33, kind, water.BLUE), c, u, z):
        k = (120, 148, 132) if kind == "covered" and mat == water.BLUE else paint.get(mat, (200, 200, 200))
        T = np.array(T, float)
        T[..., 2] += ((T[..., :2] - c) @ u) * tilt
        for t in T:
            n = np.cross(t[1] - t[0], t[2] - t[0])
            ln = np.linalg.norm(n)
            if ln > 1e-9:
                d.tri(LIME, [tuple(p) for p in t], tuple(n / ln), [(0, 0), (0.5, 0), (0.5, 0.5)], k)
    if kind != "covered":
        for s in (-0.12, 0.18):
            p, w = c + u * L * s, np.array([-u[1], u[0]]) * L * 0.15
            h = z + 0.48 + L * s * tilt
            d.tube(LIME, [(*(p - w), h), (*(p + w), h)], 0.07, (150, 112, 78), k=4)


class Riva(lr.Extra):
    F = Frame((10360.0, 1720.0), (10361.0, 1720.0))

    def build(self, A, g):
        self.A, self.q, rng = A, Quay(g), np.random.default_rng(1911)
        self.paving()
        self.wall()
        for s in SHEDS:
            self.shed(*s, rng)
        self.slip(rng)
        self.landing(rng)
        self.moorings(rng)
        for x, y, a in UMBRELLAS:
            umbrella(self.d, x, y, self.q(x, y), a, (236, 232, 220), 2.6)

    def paving(self):
        m, q, (x0, y0, x1, y1) = self.m, self.q, self.q.poly.bounds
        slip = Polygon([at(s, o)[0] for s, o in ((SLIP[0], -0.1), (SLIP[1], -0.1), (SLIP[1], 6.0), (SLIP[0], 6.0))])
        for i in range(int(x0 // 1.5), int(x1 // 1.5) + 1):
            for j in range(int(y0 // 1.5), int(y1 // 1.5) + 1):
                cell = q.poly.intersection(box(i * 1.5, j * 1.5, i * 1.5 + 1.5, j * 1.5 + 1.5))
                for p in getattr(cell, "geoms", [cell]):
                    if p.geom_type != "Polygon" or p.area < 1e-3:
                        continue
                    on = slip.contains(p.centroid)
                    for t in shapely.constrained_delaunay_triangles(p).geoms:
                        P = np.array(t.exterior.coords)[:3]
                        m.tri(STONE if on else "mp_kit_bugnato", [(*v, q(*v)) for v in P], (0, 0, 1), [tuple(v / 2.4) for v in P], CONCRETE if on else SLABS)

    def wall(self):
        """The quay wall of field stones with a coping; at the slip only a low step into the water."""
        m = self.m
        S = np.unique(np.round(np.concatenate([np.arange(0, line.length, 2.5), AT]), 3))
        P = [np.array(line.interpolate(s).coords[0]) for s in S]
        for i in range(len(S) - 1):
            t = P[i + 1] - P[i]
            ln = float(np.hypot(*t))
            if ln < 0.02:
                continue
            t /= ln
            n = np.array([t[1], -t[0]])
            z0, z1 = float(height(S[i])), float(height(S[i + 1]))
            u0, u1 = S[i] / 4, S[i + 1] / 4
            m.quad(RUBBLE, [(*P[i], 267.6), (*P[i + 1], 267.6), (*P[i + 1], z1), (*P[i], z0)], (*n, 0), [(u0, 0), (u1, 0), (u1, (z1 - 267.6) / 4), (u0, (z0 - 267.6) / 4)], GREY)
            if min(z0, z1) > 271.0:                          # the coping: 45 cm of granite, 6 cm proud
                a, b, c, e = P[i] + n * 0.06, P[i + 1] + n * 0.06, P[i + 1] - n * 0.42, P[i] - n * 0.42
                m.quad(STONE, [(*a, z0 + 0.08), (*b, z1 + 0.08), (*c, z1 + 0.08), (*e, z0 + 0.08)], (0, 0, 1), [(u0, 0), (u1, 0), (u1, 0.2), (u0, 0.2)], (204, 200, 190))
                m.quad(STONE, [(*a, z0 - 0.06), (*b, z1 - 0.06), (*b, z1 + 0.08), (*a, z0 + 0.08)], (*n, 0), [(u0, 0), (u1, 0), (u1, 0.1), (u0, 0.1)], (188, 184, 174))
                m.quad(STONE, [(*c, z1 - 0.02), (*e, z0 - 0.02), (*e, z0 + 0.08), (*c, z1 + 0.08)], (*(-n), 0), [(u0, 0), (u1, 0), (u1, 0.1), (u0, 0.1)], (188, 184, 174))
        for a, b in RAILS:                                   # thin railings between the terraces
            K = np.linspace(a, b, max(2, int((b - a) / 2.4) + 1))
            for s, e in zip(K[:-1], K[1:]):
                p, r = at(s, 0.2)[0], at(e, 0.2)[0]
                za, zb = float(height(s)) + 0.08, float(height(e)) + 0.08
                self.d.tube(METAL, [(*p, za), (*p, za + 0.95)], 0.025, (96, 100, 100), k=4)
                for h in (0.5, 0.95):
                    self.d.tube(METAL, [(*p, za + h), (*r, zb + h)], 0.02, (96, 100, 100), k=4)

    def shed(self, a, b, c, e, z0, z1, rng):
        """A tiled lean-to on posts over the moored boats."""
        m, d = self.m, self.d
        a, b, c, e = (np.array(p) for p in (a, b, c, e))
        w, h = float(np.hypot(*(b - a))), float(np.hypot(*(e - a)))
        n = np.cross((*(b - a), 0), (*(e - a), z1 - z0))
        n /= np.linalg.norm(n)
        Q = [(*a, z0), (*b, z0), (*c, z1), (*e, z1)]
        m.quad("mp_kit_coppi", Q, tuple(n), [(0, h / 3), (w / 3, h / 3), (w / 3, 0), (0, 0)], (255, 255, 255))
        m.quad(LIME, [(x, y, z - 0.12) for x, y, z in Q[::-1]], tuple(-n), [(0, 0), (1, 0), (1, 1), (0, 1)], (112, 88, 68))
        d.tube(LIME, [(*a, z0 - 0.1), (*b, z0 - 0.1)], 0.09, (104, 80, 60), k=4)
        k = max(2, int(w / 3.4) + 1)
        for t in np.linspace(0.04, 0.96, k):
            p = a + (b - a) * t
            r = e + (c - e) * t
            d.tube(LIME, [(*p, 268.2), (*p, z0 - 0.1)], 0.13, (184, 176, 160), k=6)
            d.tube(LIME, [(*p, z0 - 0.08), (*r, z1 - 0.08)], 0.06, (104, 80, 60), k=4)
        u = (b - a) / w
        for t in np.linspace(0.18, 0.82, max(1, int(w / 3.6))):
            p = a + (b - a) * t + (e - a) * 0.15
            boat(d, *p, LAKE + 0.02, math.atan2(u[0], -u[1]), 4.6, "covered" if rng.random() < 0.5 else "open", BOATS[int(rng.integers(0, 5))])

    def slip(self, rng):
        """Rowing boats hauled up on timbers, their bows to the houses, little posts along the water."""
        d, n = self.d, 9
        for i in range(n):
            s = SLIP[0] + 1.8 + (SLIP[1] - SLIP[0] - 3.4) * i / (n - 1)
            p, t = at(s, 1.0)
            u = np.array([-t[1], t[0]])
            a = math.atan2(u[1], u[0]) + rng.uniform(-0.16, 0.1)
            boat(d, *p, self.q(*p) + 0.16, a, rng.uniform(4.4, 5.2), "covered" if i in (2, 6) else "open", BOATS[i % 5], 0.14)
            for o in (-0.35, 0.35):
                q0, q1 = p + t * o - u * 1.9, p + t * o + u * 1.9
                d.tube(LIME, [(*q0, max(LAKE - 0.05, self.q(*q0) - 0.16)), (*q1, self.q(*q1) + 0.06)], 0.07, (110, 84, 62), k=4)
            w, _ = at(s + 0.9, -2.4)
            d.tube(LIME, [(*w, LAKE - 1.6), (*w, LAKE + 0.9)], 0.045, (150, 146, 138), k=5)

    def landing(self, rng):
        """The landing stage: planks on piles, tall white posts, the ticket hut, the name of the village on a board."""
        m, d = self.m, self.d
        F0 = m.F
        a, b = np.array([10412.4, 1739.2]), np.array([10418.6, 1736.2])
        F = m.F = d.F = Frame(tuple(b), tuple(a))            # v to the lake
        L, z = float(np.hypot(*(b - a))), 271.35
        m.box("mp_kit_assi", 0, L, -0.4, 3.0, z - 0.16, z, (176, 146, 112), 2.4)
        m.box("mp_kit_assi", L * 0.35, L * 0.65, -1.7, -0.3, z + 0.1, z + 0.55, (176, 146, 112), 2.4)
        for u in np.linspace(0.2, L - 0.2, 4):
            for v in (0.0, 2.8):
                d.tube(LIME, [F.W(u, v, 268.0), F.W(u, v, z - 0.1)], 0.11, (206, 202, 192), k=6)
        for u in (-0.5, L * 0.33, L * 0.67, L + 0.5):        # what the boat lies against
            d.tube(LIME, [F.W(u, 3.35, 267.5), F.W(u, 3.35, z + 2.3)], 0.17, WHITE, k=8)
        for u in (0.05, L - 0.05):
            for h in (0.5, 1.0):
                d.tube(METAL, [F.W(u, -0.3, z + h), F.W(u, 2.8, z + h)], 0.025, WHITE, k=4)
        d.tube(METAL, [F.W(L * 0.86, 0.4, z), F.W(L * 0.86, 0.4, z + 2.7)], 0.05, WHITE, k=6)
        d.box(METAL, L * 0.86 - 0.95, L * 0.86 + 0.95, 0.36, 0.44, z + 2.1, z + 2.65, (30, 66, 120))
        for v, k in ((0.44, "+v"), (0.36, "-v")):
            d.picture("mp_kit_atlas", L * 0.86, v, z + 2.12, 1.86, 0.5, k, self.A, "s_gandria", off=0.01)
        x, y = 10414.6, 1741.6                               # the hut
        f = m.F = d.F = Frame((x + 0.89, y - 0.45), (x - 0.89, y + 0.45))
        zq = self.q(x, y)
        m.box(LIME, 0, 2.0, -1.5, 0, zq - 0.2, zq + 2.25, WHITE, 2.0)
        m.box(METAL, -0.15, 2.15, -1.65, 0.3, zq + 2.25, zq + 2.35, (150, 156, 158))
        d.picture("mp_kit_atlas", 1.0, 0.0, zq + 0.95, 1.2, 1.0, "+v", self.A, "f_bianca", off=0.02)
        assert f
        m.F = d.F = F0

    def moorings(self, rng):
        """White posts along the shore, a few boats between them."""
        d = self.d
        for k, (x, y, off) in enumerate(POSTS):
            s = line.project(Point(x, y))
            p, t = at(s, -off)
            post(d, *p, top=float(rng.uniform(1.1, 2.2)))
        for x, y, off, turn, kind, c in AFLOAT:
            p, t = at(line.project(Point(x, y)), -off)
            boat(d, *p, LAKE + 0.02, math.atan2(t[1], t[0]) + turn, 5.0, kind, BOATS[c])


BOATS = ((40, 122, 88), (52, 104, 168), (238, 238, 232), (166, 48, 44), (96, 168, 150))
RAILS = tuple((line.project(Point(a)), line.project(Point(b))) for a, b in (((10358, 1702.0), (10370.0, 1706.0)), ((10386.0, 1728.4), (10392.5, 1730.5)), ((10421.5, 1755.8), (10431.0, 1759.0)), ((10489.5, 1787.2), (10498.0, 1795.0))))
POSTS = ((10262, 1656, 3.0), (10270, 1659, 3.4), (10283, 1667, 2.6), (10386, 1728, 3.6), (10390, 1729.6, 3.6), (10394, 1731, 3.4), (10398, 1732.4, 3.6), (10402, 1734, 4.2), (10406, 1736.3, 3.6), (10410, 1737.8, 3.4), (10420, 1755, 3.0),
         (10426, 1757.2, 3.4), (10433, 1760, 3.0), (10441, 1762.5, 3.0), (10466, 1774, 6.0), (10472, 1777, 6.0), (10492, 1789.5, 3.0), (10498, 1795, 3.2))
AFLOAT = ((10276, 1662.4, 2.6, 0.1, "open", 2), (10309, 1679, 2.4, 0.05, "open", 3), (10388, 1728.8, 2.2, 0.06, "open", 4), (10425, 1757, 2.4, -0.05, "covered", 0), (10437, 1761, 2.0, 0.08, "open", 1), (10494, 1791.3, 2.2, 0.0, "open", 2))
UMBRELLAS = ((10362.0, 1705.2, 0.5), (10366.0, 1706.6, 0.5))
# kind, x, y, scale: palms and round trees of the photos (the level's own models)
TREES = (("italy_palm_1_short", 10250.6, 1657.7, 0.62), ("fanpalm_short", 10227.0, 1650.6, 0.9), ("holm_oak", 10274.6, 1661.9, 0.34), ("holm_oak", 10299.5, 1675.2, 0.42), ("holm_oak", 10287.3, 1672.4, 0.32), ("fanpalm_short", 10411.6, 1748.2, 0.8),
         ("holm_oak", 10357.6, 1703.6, 0.34), ("holm_oak", 10372.0, 1722.6, 0.36), ("fanpalm_short", 10422.6, 1757.8, 0.8), ("holm_oak", 10429.4, 1759.8, 0.38), ("cypress_tree", 10431.6, 1777.6, 1.1))


def tables():
    """[(x, y, z or None: on the quay, angle)]: on the terraces and before the restaurant."""
    out = [(x + 0.75 * math.cos(a), y + 0.75 * math.sin(a), None, a) for x, y, a in UMBRELLAS]
    import gandria_est as ge
    by = {c.__name__: c for c in ge.FACADES}
    for name, z, us, vs in (("AnticoB", None, (1.2, 3.2, 5.2), (1.9,)), ("DuePiani", 272.6, (1.2, 3.4, 5.6), (-2.6, 0.2)), ("DuePiani", 276.1, (1.2, 3.4, 5.6), (-0.6,)), ("Aperta", 274.9, (1.2, 3.1, 5.0), (-1.2, -3.8)), ("Bellavista", 275.95, (1.3, 4.0, 6.7), (1.7,))):
        F = by[name].F
        for u in us:
            for v in vs:
                x, y, _ = F.W(u, v, 0)
                out.append((x, y, z if z else "antico", math.atan2(F.T[1], F.T[0])))
    return out


def items(q, antico):
    """[(forest type, x, y, z, angle, scale)]."""
    rng, out = np.random.default_rng(277), []
    for x, y, z, a in tables():
        z = q(x, y) + 0.02 if z is None else antico if z == "antico" else z
        out.append(("prop_italy_clutter_round_mtable", x, y, z, a, 1.0))
        for k in (0, 1):
            b = a + k * math.pi + rng.uniform(-0.3, 0.3)
            out.append(("prop_italy_clutter_metal_chair", x + 0.78 * math.cos(b), y + 0.78 * math.sin(b), z, b + math.pi / 2, 1.0))
    for s in (line.project(Point(p)) for p in ((10225.0, 1649.1), (10363.0, 1702.7), (10390.0, 1729.6), (10424.0, 1756.6), (10492.0, 1789.4))):
        p, t = at(s, 0.75)
        out.append(("prop_italy_light_single", *p, q(*p), math.atan2(t[1], t[0]) - math.pi / 2, 1.0))
    for p in ((10415.6, 1744.6), (10376.8, 1724.6)):
        s = line.project(Point(p))
        t = at(s)[1]
        out.append(("prop_clutter_city_bench_wood", *p, q(*p), math.atan2(t[1], t[0]), 1.0))
    return out


def sink(root):
    """The ground before the crest goes under water, the one behind it under the slabs: before the fronts, whose doors stand on it."""
    zi = bng.LevelFiles(root)
    ter = spt.Terrain(zi, f"levels/{LEVEL_NAME}")
    area = LAKE_SIDE.union(line.buffer(9.0))
    r, c, X, Y, H = ter.window(area.bounds)
    d = shapely.distance(line, shapely.points(X, Y))
    bed = LAKE - 0.7 - np.minimum(d * 0.3, 3.0)
    k = shapely.contains_xy(LAKE_SIDE.union(line.buffer(0.9)), X, Y) & (H > bed) & (H < LAKE + 4.0)
    S = shapely.line_locate_point(line, shapely.points(X, Y))      # behind the crest the ground lies under the slabs, then goes up to what is there
    on_slip = (S > SLIP[0] - 1) & (S < SLIP[1] + 1)
    floor = height(S) - 0.12 + np.where(on_slip, 0.16 * d, np.maximum(d - 5.2, 0.0) * 0.9)
    on = ~k & (d < 9.0) & (H > floor) & ~shapely.contains_xy(LAKE_SIDE, X, Y)
    new = np.where(k, bed, np.where(on, floor, H))
    ter.q[r, c] = np.where(k | on, np.round((new - ter.z0) / ter.maxh * 65535), ter.q[r, c]).astype("<u2")
    put_bytes(zi.path(ter.name), bytes(ter.data))
    print(f"gandria_riva: {int(k.sum())} points of the ground under water, {int(on.sum())} under the quay", flush=True)
    return int(k.sum())


def pictures(A, rng):
    lr.text(A, "s_gandria", "GANDRIA", 200, 52, (246, 246, 242), 40, bg=(30, 66, 120, 255))


def textures():
    rng = np.random.default_rng(1915)
    f, A = gk.textures(1915, pictures)()
    f["assi"] = mr.boards(rng)
    return f, A


def materials(group, rel):
    return gk.materials(group, rel) + [bng.material(f"mp_{group}_assi", color_map=f"/levels/{LEVEL_NAME}/{rel}/t_{group}_assi.png", roughness=0.9, vert_color=True, ground_type="WOOD", extra=mk.lc.WALL_TWO_SIDED)]


def clear(root):
    """The level's plants and street objects in the water, on the quay and in the new fronts go."""
    import gandria_est
    import gandria_ovest
    fronts = []
    for c in (*gandria_ovest.FACADES, *gandria_est.FACADES, *ga.FACADES):
        L = c.shell_outline(c).bounds[2]
        fronts.append(Polygon([c.F.W(u, v, 0)[:2] for u, v in ((-0.4, -4.0), (L + 0.4, -4.0), (L + 0.4, 2.0), (-0.4, 2.0))]))
    return bk.clear_plants(root, [LAKE_SIDE.buffer(0), line.buffer(3.0), *fronts])


def riva_step(root, report=None):
    if bk.has(root, "gandria_riva"):
        print("gandria_riva: the level has it already, nothing done", flush=True)
        return 0
    q = Quay(Ground(root, f"levels/{LEVEL_NAME}"))
    gone = q.poly.union(LAKE_SIDE).union(line.buffer(0.6)).buffer(0)
    clear(root)
    old = bk.take_ground(root, gone, MATS)
    bk.take_ground(root, LAKE_SIDE.union(line.buffer(3.2)).union(q.poly).buffer(0), ("mp_wall_stone", "mp_wall_stone_top", "mp_coping"), group="walls")
    bk.step("gandria_riva", (Riva,), textures, root, report, origin_z=272.0, near=0.0, mats=materials)
    import gandria_est
    b = next(c for c in gandria_est.FACADES if c.__name__ == "AnticoB")
    L = b.shell_outline(b).bounds[2] - 0.1
    g = Ground(root, f"levels/{LEVEL_NAME}")
    antico = max(float(g(*b.F.W(L * s, fc.DEPTH + 0.3, 0)[:2])) for s in (0.1, 0.3, 0.5, 0.7, 0.9)) + 0.03 + 5.55
    done = place(root, items(q, antico))
    for kind, x, y, k in TREES:
        bk.plant(root, [(x, y, float(q(x, y) - g(x, y)) - 0.1 if q.poly.contains(Point(x, y)) else -0.1)], kind, k)
    print(f"gandria_riva: {len(old)} triangles of asphalt out, placed {done}", flush=True)
    return 0
