"""What lies between the houses of Foroglio (step "foroglio"): the square of setts, the lanes of slabs, the railing of the bridge, the terrace
of the restaurant, dry walls, fences, the wash trough. Lanes and walls are drawn after the orthophoto, in the frame of foroglio_kit.py.
"""
import math

import bng
import cadenazzo_kit as cz
import gottardo_kit as gk
import numpy as np
import shapely
import stazioni_kit as sk
import stazioni_sotto as ss
from foroglio_kit import ASSI, FULL, GNEISS, LASTRE, MURO, ORIGIN, PAESE, SETTS
from mogno_chiesa import beam
from mogno_kit import band, floor
from scipy import ndimage as ndi
from shapely.geometry import LineString, Polygon
from stazione_ponte_tresa import Terrain
from stazioni_kit import METAL

SQUARE = Polygon([(38.4, -5.0), (39.0, -2.3), (38.3, 5.9), (39.3, 13.6), (42.5, 14.6), (44.9, 14.9), (45.4, 13.4), (47.3, 11.0), (47.2, 9.7), (50.6, 5.2), (57.1, 2.7),
                  (49.3, -7.1), (47.6, -9.1), (46.5, -8.9), (43.6, -7.4), (42.1, -6.2)])     # the outline of the level's own paving there
# (the middle of the lane, its width)
LANES = [
    (((40.0, -5.3), (33.0, -5.6), (24.0, -5.5), (18.0, -5.8), (15.0, -6.4), (11.0, -7.3), (7.0, -8.7), (0.0, -9.2), (-6.0, -8.6), (-9.3, -5.2), (-10.6, 0.0), (-10.3, 8.0), (-10.6, 14.0), (-10.0, 17.0),
      (-13.0, 22.0), (-17.0, 27.0), (-20.6, 32.0), (-29.0, 35.8), (-41.0, 35.3)), 1.7),
    (((-10.0, 17.0), (-6.4, 20.6), (1.0, 20.6), (4.4, 22.6), (5.8, 26.0), (4.4, 28.0), (2.4, 30.2), (0.8, 32.4), (0.1, 35.6), (1.8, 38.0), (4.4, 41.0), (7.8, 47.0)), 1.5),
    (((-10.6, 0.0), (-20.0, -1.4), (-36.5, -1.8)), 1.6),                    # between 33 and 27
    (((-6.5, -8.6), (-12.5, -10.6), (-20.2, -13.3), (-27.6, -15.4), (-42.7, -16.3)), 1.5),          # past the church
    (((1.2, 13.0), (1.3, 6.0), (1.9, 0.0), (1.6, -4.5), (0.0, -9.0)), 1.4),
    (((-10.3, 16.9), (-4.0, 13.0), (2.3, 10.4)), 1.3),
    (((-12.6, 22.6), (-7.4, 26.0)), 1.1)]
PLACES = [Polygon([(1.2, 8.6), (3.6, 7.8), (6.2, 9.0), (5.6, 11.6), (3.4, 12.4), (1.4, 11.2)]),       # by the well
          Polygon([(24.8, -7.6), (33.0, -5.0), (39.2, -4.4), (41.0, -6.6), (37.0, -7.6), (34.2, -10.8), (33.0, -18.6), (31.4, -12.4), (25.2, -12.0)])]      # before the restaurant
TERRACE, TERRACE_Z = Polygon([(25.4, -12.2), (31.6, -12.6), (32.6, -18.6), (30.4, -20.6), (22.8, -25.8), (20.6, -21.6), (25.6, -20.4)]), 685.75
# dry walls: (points, height, thickness)
WALLS = [(((2.7, -0.9), (6.4, -0.6), (8.0, -5.0), (7.8, -7.2), (3.2, -7.4), (2.6, -4.2)), 0.7, 0.45), (((0.3, 12.0), (0.4, 6.0), (1.0, 0.6)), 0.95, 0.5),
         (((2.4, 7.4), (2.5, 1.2)), 0.8, 0.45), (((-23.0, 50.0), (-22.4, 43.0), (-19.6, 37.2)), 1.0, 0.55), (((-28.2, 51.0), (-29.0, 44.0), (-27.6, 38.0)), 1.0, 0.55),
         (((38.1, 5.4), (38.0, -3.9)), 0.9, 0.5), (((36.4, -4.0), (25.4, -4.3)), 0.8, 0.45), (((33.0, 11.6), (39.0, 13.2)), 0.7, 0.5),
         (((10.4, -31.5), (12.6, -36.4), (16.0, -35.4)), 0.8, 0.5), (((17.2, -34.6), (20.4, -33.0)), 0.8, 0.5), (((-9.6, 12.6), (-6.4, 10.9)), 0.8, 0.45),
         (((-8.8, 6.6), (-3.0, 7.8), (-0.8, 9.6)), 0.8, 0.45), (((8.6, 7.6), (15.0, 8.6)), 0.7, 0.45), (((25.0, 29.6), (28.4, 29.0), (29.6, 27.4)), 1.0, 0.5),
         (((-32.4, 21.0), (-28.8, 25.4), (-28.8, 31.4)), 0.8, 0.5)]
FENCES = [((45.8, -9.9), (41.2, -7.3), (37.0, -7.9), (34.0, -11.0), (33.2, -18.8), (30.8, -21.2)), ((-31.0, -17.2), (-28.0, -24.0), (-30.0, -30.0)), ((38.1, 5.4), (38.0, -3.9))]
IRON = (62, 60, 60)
# the bridge: its two ends on plan, the heights of its roadway along it (from the level), half its width between the railings
B0, B1 = np.array([48.5, -8.2]), np.array([78.4, -31.0])
DECK = np.array([(-1.0, 684.3), (2.0, 684.28), (10.0, 684.2), (20.0, 684.1), (30.0, 683.84), (35.0, 683.6), (38.0, 683.42)])
MIDDLE, HALF = -0.15, 1.3


def bridge(x, y):
    """(m along the bridge, m to the left of its middle) of level points."""
    e = (B1 - B0) / np.hypot(*(B1 - B0))
    dx, dy = np.asarray(x) - ORIGIN[0] - B0[0], np.asarray(y) - ORIGIN[1] - B0[1]
    return dx * e[0] + dy * e[1], -dx * e[1] + dy * e[0] - MIDDLE


def old_yards(c, houses):
    """The triangles (their middles, level) of the asphalt and the walls the build laid round every house: grass and slabs lie there, foroglio_piazza.WALLS stand there."""
    u, v = c[..., 0] - ORIGIN[0], c[..., 1] - ORIGIN[1]
    near = shapely.unary_union([Polygon(p).buffer(7.0) for p in houses] + [p for p in PLACES] + [TERRACE.buffer(5.5)])
    near = near.buffer(4.0).buffer(-4.0).difference(shapely.unary_union([SQUARE.buffer(0.5), shapely.box(39.0, -60.0, 90.0, 12.0), shapely.box(30.0, -60.0, 90.0, -21.0)]))
    return shapely.contains_xy(near, u, v)


def old_parapets(c, group):
    """The triangles (their middles, level) of the white parapets the level's bridge has."""
    s, t = bridge(c[..., 0], c[..., 1])
    z, t = c[..., 2] - np.interp(s, DECK[:, 0], DECK[:, 1]), np.abs(t)
    side, over = (t > HALF - 0.32) & (z > -1.0), (t > HALF - 0.6) & (z > 0.3)          # their sheer sides reach below the roadway
    return group.startswith("roads/surfaces") & (s > -1.2) & (s < 38.6) & (t < HALF + 0.55) & (z < 1.6) & (side | over)


class Piazza:
    F = PAESE.frame
    ZLO, ZHI = 1e6, 1e6                                           # it cuts nothing itself
    Z = None                                                      # what prepare() read of the ground before it was lowered

    @classmethod
    def prepare(cls, root, lv, houses):
        """The heights of the new floors, from the level's ground and its old square; houses: what the floors go round (frame)."""
        x0, y0, x1, y1 = -46, -30, 58, 64
        top = ss.Top(root, lv, (ORIGIN[0] + 36, ORIGIN[1] - 14, ORIGIN[0] + 58, ORIGIN[1] + 18))
        X, Y = np.arange(x0, x1 + 0.5, 0.5), np.arange(y0, y1 + 0.5, 0.5)
        _, _, gx, gy, H = Terrain(bng.LevelFiles(root), lv).window((ORIGIN[0] + x0 - 6, ORIGIN[1] + y0 - 6, ORIGIN[0] + x1 + 6, ORIGIN[1] + y1 + 6))
        q = float(gx[0, 1] - gx[0, 0])
        vv, uu = np.meshgrid(Y, X, indexing="ij")
        G = ndi.map_coordinates(H.astype(float), [(vv + ORIGIN[1] - gy[0, 0]) / q, (uu + ORIGIN[0] - gx[0, 0]) / q], order=1, mode="nearest")
        T = G.copy()
        near = SQUARE.buffer(1.0)
        for j, v in enumerate(Y):
            for i, u in enumerate(X):
                if near.contains(shapely.Point(u, v)):
                    T[j, i] = top(u + ORIGIN[0], v + ORIGIN[1])
        S = ndi.gaussian_filter(G, 1.6)

        def at(M):
            def z(u, v):
                u, v = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float))
                return ndi.map_coordinates(M, [(v.ravel() - y0) * 2, (u.ravel() - x0) * 2], order=1, mode="nearest").reshape(u.shape)
            return z
        lane, square = at(S), at(T)
        cls.Z = {"lane": lambda u, v: lane(u, v) + 0.05, "square": lambda u, v: square(u, v) + 0.015}
        walls = shapely.unary_union([Polygon(p).buffer(0.02) for p in houses])
        ways = shapely.unary_union([LineString(p).buffer(w / 2, join_style="round") for p, w in LANES] + PLACES)
        cls.LANE = ways.difference(walls).difference(SQUARE).difference(TERRACE.buffer(0.3)).buffer(-0.12).buffer(0.12).simplify(0.05)
        cls.YARD = TERRACE.difference(walls)

    @classmethod
    def decks(cls):
        out = [ss.Deck(cls.LANE.buffer(0.1), lambda u, v: cls.Z["lane"](u, v)), ss.Deck(SQUARE, lambda u, v: cls.Z["square"](u, v)), ss.Deck(cls.YARD.buffer(0.2), TERRACE_Z)]
        for d in out:
            d.close = False
        return out

    def outline(self):
        return shapely.unary_union([self.LANE.buffer(0.3), SQUARE, TERRACE.buffer(0.4)])

    def build(self, A, g):
        self.g = lambda u, v: g(u + ORIGIN[0], v + ORIGIN[1])
        self.A, self.rng = A, np.random.default_rng(1212)
        self.floors()
        self.walls()
        self.bridge()
        self.terrace()
        self.small()

    def floors(self):
        m = self.m
        floor(m, LASTRE, self.LANE, lambda u, v: float(self.Z["lane"](u, v)), (232, 230, 226), step=1.0)
        floor(m, SETTS, SQUARE, lambda u, v: float(self.Z["square"](u, v)), (232, 230, 226), step=1.0, axis=(0.8, -0.6))
        for p in sk._polys(self.LANE):                            # the slabs' own edge where the ground lies lower
            for r in (p.exterior, *p.interiors):
                R = np.array(r.segmentize(1.0).coords)
                z = self.Z["lane"](R[:, 0], R[:, 1])
                band(m, MURO, R, z - 0.45, z, (190, 188, 184))
                band(m, MURO, R[::-1], z[::-1] - 0.45, z[::-1], (190, 188, 184))

    def walls(self):
        for p, h, th in WALLS:
            gk.low_wall(self.m, p, self.g, h, th, GNEISS, MURO, step=1.5)
        for p in FENCES:
            self.fence(p, 0.85 if p == FENCES[2] else 0.0)

    def fence(self, pts, over=0.0):
        """Posts and two rails of round wood; over: m above the ground they stand on a wall."""
        ln = LineString(pts)
        n = max(1, round(ln.length / 2.1))
        P = [np.array(ln.interpolate(i / n, normalized=True).coords[0]) for i in range(n + 1)]
        Z = [self.g(*p) + over for p in P]
        for p, z in zip(P, Z):
            self.m.box(ASSI, p[0] - 0.06, p[0] + 0.06, p[1] - 0.06, p[1] + 0.06, z - 0.3, z + 1.02, FULL, 1.0)
        for a, b, za, zb in zip(P[:-1], P[1:], Z[:-1], Z[1:]):
            for k in (0.5, 0.92):
                beam(self.m if k > 0.9 else self.d, ASSI, (*a, za + k), (*b, zb + k), 0.06, 0.1, FULL)

    def bridge(self):
        """Railings of dark flat iron on the edge beams of concrete."""
        m = self.m
        L = float(np.hypot(*(B1 - B0)))
        e = (B1 - B0) / L
        n = np.array([-e[1], e[0]])
        pt = lambda s, t, z: (*(B0 + s * e + (t + MIDDLE) * n), float(np.interp(s, DECK[:, 0], DECK[:, 1])) + z)
        S = np.linspace(0.2, L - 0.2, 21)
        for q in (-1, 1):
            t = q * HALF
            for a, b in zip(S[:-1], S[1:]):
                beam(m, METAL, pt(a, t, -0.23), pt(b, t, -0.23), 0.26, 0.66, (164, 162, 156))
                for z, w, h in ((0.36, 0.03, 0.05), (0.58, 0.03, 0.05), (0.8, 0.03, 0.05), (1.08, 0.07, 0.06)):
                    beam(m if z > 1 else self.d, METAL, pt(a, t, z), pt(b, t, z), w, h, IRON)
            for s in S:
                beam(m, METAL, pt(s, t, 0.08), pt(s, t, 1.06), 0.06, 0.06, IRON, (*e, 0))

    def terrace(self):
        """The restaurant's terrace: slabs on a dry wall, tables under parasols."""
        m, d, z = self.m, self.d, TERRACE_Z
        floor(m, LASTRE, self.YARD, z, (236, 234, 230))
        for p in sk._polys(self.YARD):
            R = np.array(shapely.geometry.polygon.orient(p).exterior.coords)
            band(m, MURO, R, z - 1.6, z, GNEISS)
        for u, v, a in ((28.4, -14.2, 0.1), (28.8, -17.4, 0.2), (30.7, -15.8, 0.0), (26.6, -21.7, -0.5), (23.6, -23.4, -0.5), (28.9, -20.0, -0.4)):
            self.table(u, v, z, a)
        for u, v in ((28.6, -15.8), (26.4, -21.6), (30.6, -17.4)):
            sk.umbrella(m, u, v, z, 1.5, (222, 212, 184))
        s = sk.Side((25.7, -13.4), (25.7, -12.6))
        s.fill(d, self.A, "lavagna", shapely.box(0.05, z + 0.2, 0.72, z + 1.15), 0.05)

    def table(self, u, v, z, a):
        """A table and two benches of heavy boards."""
        e = np.array([math.cos(a), math.sin(a)])
        n = np.array([-e[1], e[0]])
        c = np.array([u, v])
        p = lambda x, y, h: (*(c + x * e + y * n), z + h)
        beam(self.m, ASSI, p(-0.85, 0, 0.74), p(0.85, 0, 0.74), 0.72, 0.05, FULL)
        for y in (-0.62, 0.62):
            beam(self.m, ASSI, p(-0.85, y, 0.44), p(0.85, y, 0.44), 0.26, 0.05, FULL)
        for x in (-0.6, 0.6):
            beam(self.d, ASSI, p(x, -0.66, 0.4), p(x, 0.66, 0.4), 0.06, 0.08, FULL)
            for y in (-0.42, 0.42):
                beam(self.d, ASSI, p(x, y, 0.0), p(x, y * 0.4, 0.72), 0.07, 0.07, FULL, (*e, 0))

    def trough(self, u, v, a, L, w=0.95):
        """A wash trough of slabs, its spout on a post of stone."""
        m = self.m
        e = np.array([math.cos(a), math.sin(a)])
        n = np.array([-e[1], e[0]])
        c = np.array([u, v])
        z = max(self.g(*(c + x * e)) for x in (-L / 2, 0, L / 2)) + 0.62
        for y in (-w / 2, w / 2):
            beam(m, gk.SMOOTH, (*(c - e * L / 2 + n * y), z - 0.5), (*(c + e * L / 2 + n * y), z - 0.5), 0.13, 1.0, (166, 164, 158))
        for x in (-L / 2, L / 2, 0.12 * L):
            beam(m, gk.SMOOTH, (*(c + e * x - n * w / 2), z - 0.5), (*(c + e * x + n * w / 2), z - 0.5), 0.13, 0.98, (158, 156, 150))
        m.poly_flat(METAL, np.array([c + x * e * L / 2 + y * n * w / 2 for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]), z - 0.1, True, (70, 88, 84))
        q = c - e * (L / 2 + 0.2)
        beam(m, gk.SMOOTH, (*q, z - 1.0), (*q, z + 0.62), 0.24, 0.24, (150, 148, 142), (*n, 0))
        beam(self.d, METAL, (*q, z + 0.38), (*(q + e * 0.45), z + 0.34), 0.05, 0.05, (96, 86, 70))

    def small(self):
        self.trough(-14.0, -3.6, 0.0, 2.4)
        self.trough(-42.6, -19.4, 1.45, 3.4, 1.3)
        z = lambda u, v: self.g(u, v)
        sk.bench(self.m, 37.0, 8.2, z(37.0, 8.2), 1.9, "v", (112, 82, 58))
        self.m.box(ASSI, 40.3, 40.4, 1.0, 1.1, z(40.3, 1.0) - 0.3, z(40.3, 1.0) + 1.9, FULL, 1.0)       # the board with the map of the valley
        self.m.box(ASSI, 40.3, 40.4, 2.3, 2.4, z(40.3, 1.0) - 0.3, z(40.3, 1.0) + 1.9, FULL, 1.0)
        self.m.box(METAL, 40.32, 40.38, 1.1, 2.3, z(40.3, 1.0) + 0.8, z(40.3, 1.0) + 1.75, (206, 204, 190))
        cz.shrubs(self.d, [(4.6, -3.0), (5.6, -5.2), (3.9, -5.8), (6.2, -2.6), (4.0, 3.0), (4.6, 5.6), (-5.0, 9.6), (-3.2, 9.9)], lambda u, v: self.g(u, v), self.rng, 0.5)


PARTS = [Piazza]
