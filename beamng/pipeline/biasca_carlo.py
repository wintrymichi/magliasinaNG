"""The parish church of San Carlo Borromeo at Biasca (step "biasca"): a Greek cross of gneiss under an eight-sided drum with
its loggias and lantern (1891-1905). Measures from swisstopo's surface model, looks from free photos (docs/biasca_foto.md).

Frame: u to the east (4 degrees off), v to the north, z absolute; the drum stands over (-2.5, 0.4).
"""
import math

import gottardo_kit as gk
import numpy as np
import shapely
import stazioni_kit as sk
from biasca_kit import CORSI, Casa
from breno import Frame
from gottardo_kit import METAL, PLASTER, SHEET, SMOOTH, hue
from shapely.geometry import Point, Polygon, box
from stazioni_kit import arch, pl, rect

O = (7198.5, 41084.8)
E = math.radians(4.0)
TILES = "bld_roof_tegole"
ROOF, COPPER = (166, 96, 68), (118, 138, 112)
WALL, LIGHT = (166, 159, 147), (168, 163, 154)
S, N, W, EA = (0, -1), (0, 1), (-1, 0), (1, 0)


def ring(x, z, r):
    return Point(x, z).buffer(r, 12)


class SanCarlo(Casa):
    F = Frame(O, (O[0] + math.cos(E), O[1] + math.sin(E)))
    N = None
    P = [(-17.8, -9.6), (-12.4, -14.0), (-7.6, -14.0), (-7.6, -15.0), (2.4, -15.0), (2.4, -14.0), (14.6, -14.0), (14.6, -9.4), (16.8, -9.4),
         (16.8, -2.8), (21.4, -2.8), (21.4, 4.6), (16.8, 4.6), (16.8, 10.6), (14.6, 10.6), (14.6, 14.8), (2.8, 14.8), (2.8, 15.6),
         (-7.6, 15.6), (-7.6, 14.8), (-12.4, 14.8), (-17.8, 10.3)]
    ZLO, ZHI = 295.0, 360.0

    def draw(self, m, d, A):
        k = 0.5
        # the four arms, the porch block of the bells, the wings, the low corners
        self.block(A, [(-7.4, -14.6), (2.2, -14.6), (2.2, -9.0), (-7.4, -9.0)], 324.6, k, (S, W, EA), self.rose, 0.45)
        self.block(A, [(-7.4, 9.8), (2.5, 9.8), (2.5, 15.2), (-7.4, 15.2)], 324.6, k, (N, W, EA), self.rose, 0.45)
        self.block(A, [(-17.5, -4.6), (-12.0, -4.6), (-12.0, 5.3), (-17.5, 5.3)], 324.4, k, (S, N), self.west, 0.4)
        self.block(A, [(7.0, -4.6), (16.4, -4.6), (16.4, 5.4), (7.0, 5.4)], 324.4, k, (S, N, EA), self.choir, 0.4)
        self.block(A, [(16.2, -2.6), (21.0, -2.6), (21.0, 4.4), (16.2, 4.4)], 323.0, k, (S, N), self.bells, 0.6)
        for v0, v1, f in ((-13.7, -9.0, S), (9.8, 14.4, N)):
            for u0, u1, e in ((-12.3, -7.0, W), (2.0, 7.3, EA)):
                self.block(A, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], 320.5, k, (f, e), self.wing, 0.35)
        self.block(A, [(-17.3, -9.4), (-12.0, -13.7), (-12.0, -4.4), (-17.3, -4.4)], 318.1, k, (S, W, (-0.6, -0.8)), self.low, 0.35)
        self.block(A, [(-17.3, 10.1), (-17.3, 5.0), (-12.0, 5.0), (-12.0, 14.4)], 318.1, k, (N, W, (-0.6, 0.8)), self.low, 0.35)
        self.block(A, [(7.0, -13.7), (14.3, -13.7), (14.3, -4.4), (7.0, -4.4)], 318.1, k, (S, EA), self.aisle, 0.35)
        self.block(A, [(13.0, -9.2), (16.5, -9.2), (16.5, -4.4), (13.0, -4.4)], 318.0, k, (S, EA), self.low, 0.35)
        self.block(A, [(7.0, 5.2), (14.3, 5.2), (14.3, 14.5), (7.0, 14.5)], 318.1, k, (N, EA), self.aisle, 0.35)
        self.block(A, [(13.0, 5.2), (16.5, 5.2), (16.5, 10.4), (13.0, 10.4)], 318.0, k, (N, EA), self.low, 0.35)
        self.drum(m, d, A)
        self.belfry(m, d)

    # what each block shows on its fronts: s, ground, longest side to the street -> openings
    def block(self, A, P, ze, k, eaves, look, over):
        """One body: walls up to a roof that falls to the sides `eaves` and leans on the rest."""
        m, d = self.m, self.d
        P = gk.ccw(P)
        Sd = gk.sides(P)
        out = [any(s.n @ np.asarray(e, float) > 0.9 for e in eaves) for s in Sd]
        roof = gk.eaves(P, [ze if o else None for o in out], k, over)
        z0 = self.foot(P)
        for s in Sd:
            sh = roof.under(s, z0)
            inner = s.uv(s.L / 2, 0.5)
            if Polygon([(-12.3, -9.4), (7.3, -9.4), (7.3, 10.2), (-12.3, 10.2)]).contains(Point(inner)):
                continue
            g = max(self.g(*s.uv(x, 0.5)) for x in (0.4, s.L / 2, s.L - 0.4))
            ops = [o for o in look(d, A, s, g, ze) if sh.buffer(0.01).contains(o[0])]
            gk.wall(m, d, A, s, sh, ops, WALL, CORSI, reveal=0.3, zones=[(z0, g + 0.9, (150, 144, 133), CORSI)])
            for q, c in ops:
                w = 0.42 if c in ("rosone", "oculo", "portale_c") else 0.2
                s.plate(d, q.buffer(w).difference(q).difference(box(-9, 0, 99, q.bounds[1] + 0.01 if c == "portale_c" else 0)).intersection(sh),
                        pl((216, 210, 196)), 0.0, 0.06)
            for a in (0.0, s.L - 0.5):                            # the dressed corners
                if s.L > 3:
                    s.plate(m, box(a, z0, a + 0.5, ze - 0.4).intersection(sh).difference(shapely.unary_union([q for q, _ in ops])), hue(SMOOTH, LIGHT), 0.0, 0.1, SMOOTH, 2.0)
            for x in np.arange(1.6, s.L - 1.0, 2.6):              # the holes the scaffold left
                for z in np.arange(g + 2.2, ze - 1.0, 2.4):
                    q = box(x, z, x + 0.2, z + 0.16)
                    if sh.buffer(-0.3).contains(q) and all(o.distance(q) > 0.7 for o, _ in ops):
                        s.panel(d, METAL, q, (52, 48, 44), 0.012)
        roof.build(m, TILES, ROOF, trim=(92, 74, 62), soffit=(120, 104, 88))
        for s, o in zip(Sd, out):
            if o:
                g0, g1 = s.uv(-over * 0.5, over + 0.06), s.uv(s.L + over * 0.5, over + 0.06)
                d.tube(METAL, [d.F.W(*g0, ze - k * over - 0.05), d.F.W(*g1, ze - k * over - 0.05)], 0.07, (104, 78, 62), 6)

    @staticmethod
    def rose(d, A, s, g, ze):
        if s.L < 7:
            return []
        x = s.L / 2
        return [(ring(x, 320.4, 1.55), "rosone")] + [(arch(x + q, g + 2.0, 1.25, 4.2), "vetrata") for q in (-2.3, 2.3)]

    @staticmethod
    def wing(d, A, s, g, ze):
        if abs(s.n[1]) < 0.7:
            return []
        x = s.L / 2
        door = s.n[1] < 0 and s.a[0] > 0
        return [(ring(x, 317.9, 0.95), "oculo"), (arch(x, g + 0.25, 2.1, 3.9), "portale_c") if door else (arch(x, g + 1.7, 1.25, 3.6), "vetrata")]

    @staticmethod
    def aisle(d, A, s, g, ze):
        if s.L < 4:
            return []
        X = [q * s.L for q in ((0.28, 0.54, 0.8) if abs(s.n[1]) > 0.7 else (0.3,))]
        return [(ring(x, 316.4, 0.55), "oculo") for x in X] + [(arch(x, g + 1.9, 0.95, 2.4), "vetrata") for x in X]

    @staticmethod
    def low(d, A, s, g, ze):
        return [(arch(s.L / 2, g + 2.0, 0.9, 2.6), "vetrata")] if s.L > 3.0 else []

    @staticmethod
    def west(d, A, s, g, ze):
        if s.n[0] > -0.9:
            return []
        x = s.L / 2
        return [(ring(x, 321.0, 1.45), "rosone"), (arch(x, g + 0.2, 2.6, 4.6), "portale_c")] + [(arch(x + q, g + 2.4, 1.0, 3.6), "vetrata") for q in (-3.3, 3.3)]

    @staticmethod
    def choir(d, A, s, g, ze):
        return [(arch(q * s.L, 319.2, 0.8, 2.3), "vetrata") for q in (0.35, 0.65)] if s.L > 9 and abs(s.n[1]) > 0.9 else []

    @staticmethod
    def bells(d, A, s, g, ze):
        return [(arch(s.L / 2, z, 0.3, 1.5), "nero") for z in (g + 2.0, g + 5.0)] if s.L < 6 else [(rect(s.L / 2, ze - 0.3, 3.4, 0.9), "nero")]

    # ------------------------------------------------------------ the drum, its corners, the lantern
    def drum(self, m, d, A):
        c, R, k = np.array([-2.5, 0.4]), 9.8, 4.9
        oct_ = lambda r, q: [(c[0] + a, c[1] + b) for a, b in ((-r + q, -r), (r - q, -r), (r, -r + q), (r, r - q), (r - q, r), (-r + q, r), (-r, r - q), (-r, -r + q))]
        P = gk.ccw(oct_(R, k))
        ze = 334.3
        for s in gk.sides(P):
            straight = max(abs(s.n[0]), abs(s.n[1])) > 0.95
            w = 5.8 if straight else 3.5
            q = box(s.L / 2 - w / 2, 329.6, s.L / 2 + w / 2, 332.6)
            gk.wall(m, d, A, s, box(0, 316.0, s.L, ze), [(q, "loggia5" if straight else "loggia3")], WALL, CORSI, reveal=0.35)
            s.plate(d, q.buffer(0.22, join_style="mitre").difference(q), hue(SMOOTH, LIGHT), 0.0, 0.08, SMOOTH, 2.0)
            for a in (0.0, s.L - 0.45):
                s.plate(m, box(a, 316.0, a + 0.45, ze), hue(SMOOTH, LIGHT), 0.0, 0.1, SMOOTH, 2.0)
        sk.cornice(m, P, ze - 0.45, ze - 0.05, 0.35, pl((186, 178, 164)))
        gk.eaves(P, ze, 0.47, 0.6).build(m, TILES, ROOF, trim=(92, 74, 62), soffit=(120, 104, 88))
        for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):         # the square's corners under copper
            p = c + R * np.array([a, b], float)
            T = gk.ccw([p, p - (a * k, 0), p - (0, b * k)])
            n = np.array([a, b], float) / math.sqrt(2)
            t = np.array([-n[1], n[0]])
            roof = gk.Roof(T, [(p, p + t, 326.0, 0.65)], 0.0)
            for s in gk.sides(T):
                if s.n @ n > 0:
                    gk.wall(m, d, A, s, roof.under(s, 312.0), [], WALL, CORSI)
            roof.build(m, SHEET, COPPER, trim=(98, 112, 92))
        L = gk.ccw([(c[0] + 0.3 + 2.6 * math.cos(math.radians(22.5 + 45 * i)), c[1] + 2.6 * math.sin(math.radians(22.5 + 45 * i))) for i in range(8)])
        for s in gk.sides(L):
            ops = [(arch(s.L / 2 + q, 338.2, 0.62, 1.9), "nero") for q in (-0.42, 0.42)]
            gk.wall(m, d, A, s, box(0, 336.5, s.L, 340.8), ops, (206, 186, 154), PLASTER, reveal=0.25)
            d.tube(SMOOTH, [d.F.W(*s.uv(s.L / 2, 0.02), 338.2), d.F.W(*s.uv(s.L / 2, 0.02), 339.6)], 0.08, hue(SMOOTH, LIGHT), 6)
        gk.eaves(L, 340.8, 0.3, 0.35).build(m, SHEET, (96, 100, 102), th=0.1)
        p = (c[0] + 0.3, c[1])
        d.tube(METAL, [d.F.W(*p, 341.4), d.F.W(*p, 343.4)], 0.04, (60, 60, 62), 6)
        d.tube(METAL, [d.F.W(p[0], p[1] - 0.35, 342.9), d.F.W(p[0], p[1] + 0.35, 342.9)], 0.04, (60, 60, 62), 6)

    def belfry(self, m, d):
        """The bell in its rusty frame on the roof of the choir."""
        u, v, z = 17.8, 0.9, 324.3
        col = (128, 78, 56)
        for a in (-0.55, 0.55):
            for b in (-0.5, 0.5):
                d.tube(METAL, [d.F.W(u + a * 1.3, v + b * 1.3, z), d.F.W(u + a, v + b, z + 2.4)], 0.06, col, 6)
        t = np.linspace(0, math.pi, 7)
        for a, b in zip(t[:-1], t[1:]):
            m.face(METAL, (u - 0.95, v - 0.8 * math.cos(a), z + 2.35 + 0.5 * math.sin(a)), (u + 0.95, v - 0.8 * math.cos(a), z + 2.35 + 0.5 * math.sin(a)),
                   (u + 0.95, v - 0.8 * math.cos(b), z + 2.35 + 0.5 * math.sin(b)), (u - 0.95, v - 0.8 * math.cos(b), z + 2.35 + 0.5 * math.sin(b)),
                   (0, -math.cos((a + b) / 2), math.sin((a + b) / 2)), col, 1.0)
        d.tube(METAL, [d.F.W(u, v, z + 1.0), d.F.W(u, v, z + 1.35)], 0.42, (96, 82, 58), 12)
        d.tube(METAL, [d.F.W(u, v, z + 1.35), d.F.W(u, v, z + 1.95)], 0.28, (96, 82, 58), 12)
