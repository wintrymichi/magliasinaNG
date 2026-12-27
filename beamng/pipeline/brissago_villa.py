"""Villa Emden on the larger Brissago island by hand (step "brissago"): the house of 1927 with its two arcaded wings and the roof
terrace with the statues, the restaurant terrace over the orangery, the walled garden with the wheel of beds, the boathouse with the
two moles, the landing stage of the boats. Corners and heights: SWISSIMAGE and swissSURFACE3D; look: free photos (docs/brissago_foto.md)."""
import math

import brissago_kit as bk
import gandria_riva as gr
import numpy as np
import shapely
from brissago_kit import (ATLAS, CREAM, CUT, DRY, GHIAIA, GRASS, GREY, IRON, LAKE, MASON, METAL, PALE, PLASTER, SHUT, SMOOTH, TENDA, WOOD, Polygon, Side, balustrade, box,
                          cespo, figura, flight, floor, framed, gg, gk, hanging, hue, lathe, ombrellone, onto, pl, sk, sv, urn, wall_line)
from salvatore_kit import GLASS
from stazioni_kit import arch, rect

VC, VX, v_uv = framed((-10593.2, 15482.4), (-10570.8, 15492.5))       # u along the front to the east, v from the front to the back
HOUSE = [(0.2, -0.3), (25.4, -0.3), (25.4, 16.3), (0.2, 16.3)]
WINGS = {"ovest": (-6.1, 0.2), "est": (25.4, 32.0)}
W0, W1 = 0.3, 15.5
Z0, Z1, Z2, ZR = 201.65, 207.6, 211.95, 215.0                          # terrace, first floor, sill of the second, roof terrace
ROSA = (246, 206, 180)
FLAGS = (182, 176, 164)
EDGE = -9.2                                                           # the front of the terrace
STAIR = (17.0, 20.0)


def shutter(d, A, s, x0, x1, z0, z1, o=0.0):
    """One leaf laid against the wall or the frame."""
    s.box(d, x0, x1, z0, z1, hue(METAL, SHUT), o + 0.07, o + 0.03, METAL)
    s.fill(d, A, "persiana", box(x0, z0, x1, z1), o + 0.075)


class Villa(VC):
    """The house: seven windows across, three deep; pink plaster, grey stone."""
    P = HOUSE
    MORE = [[(a, W0), (b, W0), (b, W1), (a, W1)] for a, b in WINGS.values()]
    GROW = 2.0
    ZLO = 196.0

    def draw(self, m, d, A):
        S = gk.sides(HOUSE)
        for i, s in enumerate(S):
            self.front(m, d, A, s, i)
        P = np.array(HOUSE)
        sk.moulding(m, P, [(0, 213.55), (0.07, 213.55), (0.07, 214.0), (0, 214.0)], pl(GREY))
        sk.cornice(m, P, 214.0, 214.72, 0.72, pl(GREY))
        sk.modillions(d, P, 213.98, 214.14, 0.0, 0.36, pl(GREY), pitch=0.42, w=0.17)
        for s in S:                                                       # the quoins
            for x0, x1 in ((0.0, 0.62), (s.L - 0.62, s.L)):
                for k in range(27):
                    s.box(d, x0, x1, 201.7 + k * 0.44 + 0.02, 201.7 + (k + 1) * 0.44 - 0.01, hue(SMOOTH, GREY), 0.045, 0.0, SMOOTH)
        self.balcony(m, d, A, S[0])
        self.roof(m, d, A)
        for name, (a, b) in WINGS.items():
            self.wing(m, d, A, a, b, name == "est")

    def front(self, m, d, A, s, i):
        long = i in (0, 2)
        n = 7 if long else 3
        X = [s.L * (0.075 + 0.85 * (j + 0.5) / n) for j in range(n)] if not long else [s.L * (0.025 + 0.95 * (j + 0.5) / n) for j in range(n)]
        lo = [rect(x, Z0 + 0.08, 1.5, 3.3) for x in X]
        mid = [rect(x, Z1 + (0.12 if i != 2 else 0.8), 1.25, 2.75 if i != 2 else 2.1) for x in X]
        up = [rect(x, Z2, 1.2, 1.4) for x in X]
        shut = {(0, 3): "mid", (0, 5): "mid", (0, 2): "up", (0, 3, 1): "up", (2, 1): "mid", (3, 0): "mid"}
        ops = [(g, "porta" if long and j == 3 else ("fv", "fv2")[j % 2]) for j, g in enumerate(lo)]
        ops += [(g, "persiana" if shut.get((i, j)) == "mid" else ("fv", "fv2")[(j + 1) % 2]) for j, g in enumerate(mid)]
        ops += [(g, "persiana" if (i + 2 * j) % 5 == 4 else "fin") for j, g in enumerate(up)]
        gk.wall(m, d, A, s, box(0, 196.6, s.L, 214.1), ops, ROSA, zones=[(196.6, Z0 - 0.1, DRY, MASON)], reveal=0.22)
        st = hue(SMOOTH, GREY)
        for j, g in enumerate(lo):
            s.plate(d, g.buffer(0.16, join_style="mitre").difference(g), st, 0, 0.05, SMOOTH, 2.0)
        for j, g in enumerate(mid):
            x, z, h = X[j], g.bounds[1], g.bounds[3] - g.bounds[1]
            s.frame(d, x, z, 1.25, h, pl(GREY), b=0.2, o=0.09, cornice=True, pediment="tri" if long and 2 <= j <= 4 and i == 0 or not long and j == 1 else None)
            if ops[n + j][1] != "persiana":
                for a in (x - 0.86 - 0.62, x + 0.86):
                    shutter(d, A, s, a, a + 0.62, z, z + h, 0.0)
        for j, g in enumerate(up):
            x = X[j]
            s.frame(d, x, Z2, 1.2, 1.4, pl(GREY), b=0.13, o=0.06)
            if ops[2 * n + j][1] != "persiana":
                for a in (x - 0.75 - 0.6, x + 0.75):
                    shutter(d, A, s, a, a + 0.6, Z2, Z2 + 1.4)

    def balcony(self, m, d, A, s):
        """The long balcony before the three middle windows, on brackets, its railing of wrought iron."""
        a, b, out = s.L * 0.5 - 5.7, s.L * 0.5 + 5.7, 1.25
        s.box(m, a, b, Z1 - 0.2, Z1 + 0.02, hue(SMOOTH, GREY), out, 0.0, SMOOTH)
        for x in np.linspace(a + 0.4, b - 0.4, 5):
            for k, (z0, z1, o) in enumerate(((0.42, 0.2, 1.05), (0.66, 0.42, 0.75), (0.95, 0.66, 0.4))):
                s.box(m, x - 0.2, x + 0.2, Z1 - z0, Z1 - z1, pl((214, 170, 150)), o)
        n = 9
        for i in range(n):
            x0, x1 = a + (b - a) * i / n, a + (b - a) * (i + 1) / n
            g = box(x0, Z1 + 0.02, x1, Z1 + 1.0)
            s.fill(d, A, "ferro", g, out - 0.05, CUT)
            r = Side(s.b, s.a)
            r.fill(d, A, "ferro", box(s.L - x1, Z1 + 0.02, s.L - x0, Z1 + 1.0), 0.06 - out, CUT)
        for x, w in ((a, 1), (b, -1)):
            p, q = s.uv(x, 0.02), s.uv(x, out - 0.05)
            for e in (Side(p, q), Side(q, p)):
                e.fill(d, A, "ferro", box(0, Z1 + 0.02, e.L, Z1 + 1.0), 0.004, CUT)
        s.box(m, a, b, Z1 + 0.98, Z1 + 1.03, hue(METAL, IRON), out - 0.02, out - 0.07, METAL)
        x = s.L * 0.5 - 3.2                                               # the sign hangs from a post of the terrace
        p = s.uv(x, 6.0)
        d.tube(METAL, [m.F.W(*p, Z0), m.F.W(*p, Z0 + 3.4)], 0.035, IRON, 6)
        e = Side(np.array(p) + (0.05, 0), np.array(p) + (1.5, -0.25))
        for q in (e, Side(e.b, e.a)):
            q.fill(d, A, "ristorante", box(0, Z0 + 2.85, q.L, Z0 + 3.17), 0.02)

    def roof(self, m, d, A):
        P = Polygon(HOUSE)
        sk.m_flat(m, SMOOTH, P.buffer(0.7, join_style="mitre"), 214.73, hue(SMOOTH, GREY), 2.0)
        sv.slab(m, P.buffer(-0.05, join_style="mitre"), ZR, 0.27, FLAGS, SMOOTH, tile=2.0)
        (u0, v0), (u1, v1) = (0.55, 0.05), (25.05, 15.95)
        a, b = 7.6, 18.0                                                  # the raised middle with the carved panel
        for v, o in ((v0, -1), (v1, 1)):
            balustrade(d, m, (u0, v), (a, v), ZR, 0.85)
            balustrade(d, m, (b, v), (u1, v), ZR, 0.85)
            m.box(SMOOTH, a, b, v - 0.24, v + 0.24, ZR - 0.1, ZR + 1.25, hue(SMOOTH, GREY), 2.0, skip=("-z",))
            m.box(SMOOTH, a - 0.1, b + 0.1, v - 0.34, v + 0.34, ZR + 1.25, ZR + 1.38, hue(SMOOTH, GREY), 2.0)
            d.picture(ATLAS, (a + b) / 2, v + o * 0.24, ZR + 0.08, b - a - 0.7, 1.08, "+v" if o > 0 else "-v", A, "rilievo")
            for i, x in enumerate(np.linspace(a + 0.5, b - 0.5, 4)):
                figura(d, m, x, v, ZR + 1.38, 1.75, base=0.22, arm=(0, 1, -1, 0)[i])
        for u in (u0, u1):
            balustrade(d, m, (u, v0), (u, v1), ZR, 0.85)
            for k in (0.33, 0.67):
                urn(d, u, v0 + (v1 - v0) * k, ZR + 0.88, 0.7)
            for v in (v0, v1):
                m.box(SMOOTH, u - 0.32, u + 0.32, v - 0.32, v + 0.32, ZR, ZR + 0.98, hue(SMOOTH, GREY), 2.0, skip=("-z",))
                urn(d, u, v, ZR + 0.98, 0.95)
        for x0, x1, y0, y1, h in ((4.6, 8.4, 9.3, 12.2, 1.75), (8.4, 13.4, 9.0, 12.6, 1.95)):       # the head of the stairs and of the lift
            m.box(PLASTER, x0, x1, y0, y1, ZR, ZR + h, pl((226, 220, 206)), 4.0, skip=("-z", "+z"))
            m.box(METAL, x0 - 0.12, x1 + 0.12, y0 - 0.12, y1 + 0.12, ZR + h, ZR + h + 0.1, (132, 152, 142))
        d.picture(ATLAS, 10.9, 9.0, ZR + 0.02, 0.95, 1.85, "-v", A, "porta")
        for u in (6.5, 19.5):                                             # two chimneys
            gk.chimney(m, u, 13.6, ZR, ZR + 1.5, 0.7, 0.7, (226, 214, 200))
        gg.table(d, 17.0, 6.0, ZR + 0.01, 0.4)
        gg.table(d, 20.6, 4.0, ZR + 0.01, 1.0)

    def wing(self, m, d, A, a, b, east):
        """A loggia: round arches on marble columns on three sides, a flat roof with a balustrade at the first floor."""
        P = [(a, W0), (b, W0), (b, W1), (a, W1)]
        S = gk.sides(P)
        st = hue(SMOOTH, GREY)
        th = 0.42
        for i, s in enumerate(S):
            if i == (3 if east else 1):                                   # the side against the house
                continue
            n = 6 if i in (1, 3) else 2
            pitch = (s.L - 0.9) / n
            w = pitch - 0.62
            X = [0.45 + (j + 0.5) * pitch for j in range(n)]
            ops = [(arch(x, Z0 + 0.02, w, 3.9), None) for x in X]
            gk.wall(m, d, A, s, box(0, 196.6, s.L, Z1 - 0.4), ops, ROSA, zones=[(196.6, Z0 - 0.02, DRY, MASON)], reveal=th)
            r = Side(s.uv(s.L, -th), s.uv(0, -th))                        # the wall from inside
            r.panel(m, PLASTER, box(0, Z0, s.L, Z1 - 0.7).difference(shapely.unary_union([shapely.affinity.scale(g, -1, 1, origin=(s.L / 2, 0)) for g, _ in ops])), pl((242, 230, 214)))
            for x in X:
                s.plate(d, sk.head_ring(x, Z0 + 0.02, w, 3.9, 0.17), st, 0, 0.05, SMOOTH, 2.0)
            for x in [X[0] - pitch / 2, *(x + pitch / 2 for x in X)]:
                s.column(d, min(max(x, 0.24), s.L - 0.24), Z0 + 0.02, Z0 + 3.92 - w / 2, hue(PLASTER, (214, 208, 198)), r=0.15, o=0.05, k=8)
            sk.cornice(m, [s.a, s.b], Z1 - 0.42, Z1 + 0.02, 0.34, pl(GREY), closed=False)
            for k in range(int(s.L / 0.5)):
                s.box(d, 0.15 + k * 0.5, 0.3 + k * 0.5, Z1 - 0.36, Z1 - 0.22, st, 0.24, 0.0, SMOOTH)
            c, e = s.uv(0.16 if i != 2 else 0.05, -0.16), s.uv(s.L - 0.16, -0.16)
            balustrade(d, m, c, e, Z1 + 0.02, 0.88)
        G = Polygon(P)
        sv.slab(m, G.buffer(-0.05, join_style="mitre"), Z0 + 0.02, 0.4, (188, 178, 162), SMOOTH, tile=2.0)
        sv.slab(m, G.buffer(0.02, join_style="mitre"), Z1 + 0.02, 0.45, FLAGS, SMOOTH, under=(236, 226, 210), tile=2.0)
        x = b - 0.2 if east else a + 0.2
        for v in (W0 + 0.2, W1 - 0.2):
            urn(d, x, v, Z1 + 0.93, 0.7)
        c = (a + b) / 2 + (0.9 if east else -0.9)
        for v in (3.0, 6.6, 10.2, 13.0):
            gg.table(d, c, v, Z0 + 0.03, 0.2 * v)
            if east:
                gg.table(d, c, v, Z1 + 0.03, 0.3 * v, top=(70, 72, 74), chair=(60, 62, 64))


class Terrazza(VX):
    """The terrace before the villa with the cream awnings and parasols, the stairs down to the garden, climbers over its wall."""
    AT = (12.0, -5.0)
    AREA = [(-6.1, 0.3), (-6.1, -7.6), (-3.0, EDGE), (36.3, EDGE), (36.3, -8.4), (48.4, -8.4), (48.4, -1.0), (32.0, -1.0), (32.0, 0.3), (25.4, 0.3), (25.4, -0.3), (0.2, -0.3), (0.2, 0.3)]

    def outline(self):
        return Polygon(self.AREA).buffer(0.4).union(box(20.0, -12.6, 36.6, -8.6))

    def draw(self, m, d, A):
        rng = np.random.default_rng(27)
        T = Polygon(self.AREA)
        floor(m, T, Z0, 194.6, GHIAIA, PALE, MASON, DRY, rim=0.45)
        sk.m_flat(m, SMOOTH, box(-1.0, -7.2, 26.6, -0.35), Z0 + 0.012, hue(SMOOTH, (196, 188, 174)), 2.0)      # flags under the tables
        self.awnings(m, d)
        s = Side((-3.0, EDGE), (36.3, EDGE))
        flight(m, s, STAIR[0] + 3.0, STAIR[1] + 3.0, Z0, self.g(18.5, -15.0) - 0.05, mat=SMOOTH)
        for x in STAIR:
            pts = [(x, EDGE), (x, EDGE - 6.0)]
            wall_line(m, pts, 196.5, [Z0 + 0.25, self.g(x, -15.0) + 0.45], 0.3)
        gaps = [(-3.0, STAIR[0]), (STAIR[1], 36.3)]
        for a, b in gaps:                                                 # piers under ivy, iron bars between them
            n = max(1, int(round((b - a) / 4.4)))
            X = np.linspace(a + 0.25, b - 0.25, n + 1)
            for i, x in enumerate(X):
                m.box(MASON, x - 0.3, x + 0.3, EDGE - 0.02, EDGE + 0.56, Z0, Z0 + 1.02, hue(MASON, DRY), 3.0, skip=("-z",))
                m.box(SMOOTH, x - 0.4, x + 0.4, EDGE - 0.12, EDGE + 0.66, Z0 + 1.02, Z0 + 1.14, hue(SMOOTH, GREY), 2.0)
                f = Side((x - 0.32, EDGE - 0.02), (x + 0.32, EDGE - 0.02))
                f.fill(d, A, "edera", box(-0.1, Z0 - 0.9, 0.74, Z0 + 1.08), 0.05, CUT)
                if i:
                    sv.bars_rail(m, d, [(X[i - 1] + 0.3, EDGE + 0.25), (x - 0.3, EDGE + 0.25)], Z0, 0.98, IRON, step=0.17, posts=4.0)
        sv.bars_rail(m, d, [(36.5, EDGE + 0.9), (48.2, -8.2), (48.2, -4.2)], Z0, 0.98, IRON, step=0.2, posts=2.5)
        t = lambda x: x + 3.0
        hanging(d, A, s, t(-2.6), t(6.0), Z0 + 0.25, 2.3, "edera", 0.05, rng)
        hanging(d, A, s, t(2.0), t(9.5), Z0 + 0.35, 2.0, "bougan", 0.22, rng)
        hanging(d, A, s, t(9.5), t(16.8), Z0 + 0.25, 2.6, "edera", 0.05, rng)
        hanging(d, A, s, t(14.0), t(16.8), Z0 + 0.3, 1.5, "bougan", 0.25, rng)
        e = Side((36.3, -8.4), (48.4, -8.4))
        hanging(d, A, e, 0.0, 6.5, Z0 + 0.2, 2.6, "glicine", 0.05, rng)
        hanging(d, A, e, 5.0, 12.0, Z0 + 0.2, 3.2, "edera", 0.05, rng)
        for u, v in ((0.6, -7.9), (3.9, -8.0), (28.0, -4.4), (31.2, -4.0), (38.3, -5.6), (41.2, -5.3), (44.0, -5.8), (46.0, -3.4), (42.6, -2.7), (39.6, -2.9)):
            ombrellone(d, u, v, Z0)
        for u, v in ((8.6, -11.9), (11.8, -12.2), (14.6, -11.6)):         # the lower garden before the wall
            ombrellone(d, u, v, self.g(u, v))
        for u, v, c, r, h in ((-4.6, -8.8, "agave", 1.1, 1.3), (6.5, -10.6, "azalea", 1.2, 1.1), (15.8, -10.3, "cespuglio", 1.0, 1.2), (38.0, -10.0, "agave", 1.2, 1.4), (45.5, -10.2, "azalea", 1.3, 1.2)):
            cespo(d, A, u, v, self.g(u, v) - 0.05, r, h, c, rng)

    def awnings(self, m, d):
        """Eight cream awnings in pairs, let out from the wall."""
        for a, b in ((0.7, 6.1), (6.5, 11.9), (13.7, 19.1), (19.5, 24.9)):
            for x0, x1 in ((a, (a + b) / 2 - 0.06), ((a + b) / 2 + 0.06, b)):
                P = [(x0, -5.4, 204.75), (x1, -5.4, 204.75), (x1, -0.35, 205.65), (x0, -0.35, 205.65)]
                d.face(TENDA, *P, (0, -0.17, 1.0), CREAM)
                d.face(TENDA, (x0, -5.4, 204.5), (x1, -5.4, 204.5), P[1], P[0], (0, -1, 0), CREAM)
                for x in (x0 + 0.05, x1 - 0.05):
                    d.tube(METAL, [m.F.W(x, -0.3, 205.5), m.F.W(x, -5.35, 204.7)], 0.025, (196, 196, 190), 4)
            m.box(METAL, a, b, -0.55, -0.3, 205.62, 205.82, (222, 216, 202))


class Orangerie(VX):
    """The glasshouse that leans on the terrace wall, half in the rock."""
    P = [(20.9, EDGE), (20.9, -12.0), (35.4, -12.0), (35.4, EDGE)]
    AT = (28.0, -10.6)

    def outline(self):
        return Polygon(self.P).buffer(1.0)

    def draw(self, m, d, A):
        a, b, v = 20.9, 35.4, -12.0
        zg = min(self.g(u, v) for u in (a, 28.0, b))
        hi, lo = Z0 - 0.12, 200.55
        white = (206, 212, 208)
        s = Side((a, v), (b, v))
        n = 7
        m.box(MASON, a, b, v, v + 0.3, zg - 0.8, 198.55, hue(MASON, DRY), 3.0, skip=("-z",))
        for i in range(n):
            x0, x1 = s.L * i / n, s.L * (i + 1) / n
            s.fill(m, A, "vetro", box(x0 + 0.06, 198.55, x1 - 0.06, lo - 0.05), -0.1)
            m.face(GLASS, (a + x0, v - 0.15, lo), (a + x1, v - 0.15, lo), (a + x1, EDGE, hi), (a + x0, EDGE, hi), (0, -0.4, 1.0), (196, 208, 204))
        for i in range(n + 1):
            x = s.L * i / n
            s.box(m, max(x - 0.06, 0), min(x + 0.06, s.L), 198.5, lo, white, 0.04, -0.12, METAL)
            sv.beam(d, (a + x, v - 0.1, lo + 0.05), (a + x, EDGE, hi + 0.05), 0.08, 0.08, white)
        s.box(m, 0, s.L, lo - 0.12, lo + 0.03, white, 0.2, -0.14, METAL)
        for x, w in ((a, -1), (b, 1)):                                    # the ends
            p, q = ((x, EDGE), (x, v)) if w < 0 else ((x, v), (x, EDGE))
            e = Side(p, q)
            z = (hi, lo) if w < 0 else (lo, hi)
            e.fill(m, A, "vetro", Polygon([(0, zg - 0.6), (e.L, zg - 0.6), (e.L, z[1]), (0, z[0])]), 0.0)


class Ruota(VX):
    """The walled garden east of the villa: a wheel of beds with paths of gravel between them."""
    AREA = [(33.0, -0.9), (54.3, -0.9), (54.3, 11.6), (33.0, 11.6)]
    C, R = (43.8, 5.2), 5.4
    AT = C
    Z = 202.35

    def outline(self):
        return Polygon(self.AREA).buffer(1.4)

    def draw(self, m, d, A):
        rng = np.random.default_rng(43)
        G = Polygon(self.AREA)
        floor(m, G, self.Z, 196.0, GHIAIA, PALE, MASON, DRY, rim=0.4)
        ring = [(33.2, -0.7), (54.1, -0.7), (54.1, 11.4), (33.2, 11.4)]
        wall_line(m, [ring[1], ring[2], ring[3]], self.Z - 0.3, self.Z + 0.75, 0.4)
        wall_line(m, [ring[0], (36.0, -0.7)], self.Z - 0.3, self.Z + 0.4, 0.4)
        wall_line(m, [(38.4, -0.7), ring[1]], self.Z - 0.3, self.Z + 0.4, 0.4)
        s = Side((36.2, -0.9), (38.2, -0.9))
        flight(m, s, 0.0, 2.0, self.Z, Z0 + 0.02)
        soil, green = (112, 88, 66), (118, 144, 84)
        cx, cy = self.C
        at = lambda r, t: (cx + r * math.cos(t), cy + r * math.sin(t))
        beds = []
        for k in range(8):                                               # the spokes turn like a mill
            t0 = 2 * math.pi * k / 8
            arc = [at(r, t0 + 0.08 + (r - 1.2) * 0.11) for r in np.linspace(1.3, 3.2, 5)]
            back = [at(r, t0 + 2 * math.pi / 8 - 0.12 + (r - 1.2) * 0.11) for r in np.linspace(3.2, 1.3, 5)]
            rim = [at(3.25, t0 + 0.08 + 2.0 * 0.11 + x * (2 * math.pi / 8 - 0.2)) for x in np.linspace(0, 1, 5)]
            beds.append(Polygon(arc + rim[1:-1] + back).buffer(0))
            beds.append(Polygon([at(3.8, t0 + x) for x in np.linspace(0.07, 0.72, 7)] + [at(self.R, t0 + x) for x in np.linspace(0.74, 0.05, 7)]))
        beds.append(Polygon([at(0.75, t) for t in np.linspace(0, 6.1, 12)]))
        disc = shapely.Point(*self.C).buffer(self.R + 0.75)
        inner = G.buffer(-0.9, join_style="mitre").difference(box(33, -1, 38.8, 1.2))
        beds += [p for p in sk._polys(inner.difference(disc)) if p.area > 1.0]
        for i, b in enumerate(beds):
            sv.slab(m, b, self.Z + 0.12, 0.2, (156, 148, 134), SMOOTH, tile=2.0)
            sk.m_flat(d, SMOOTH, b.buffer(-0.07), self.Z + 0.135, hue(SMOOTH, soil if i % 3 else green), 2.0)
            n = max(2, int(b.area / 1.5))
            x0, y0, x1, y1 = b.bounds
            k = 0
            while k < n:
                p = (rng.uniform(x0, x1), rng.uniform(y0, y1))
                k += 0.2
                if b.buffer(-0.25).contains(shapely.Point(p)):
                    k += 0.8
                    r = rng.uniform(0.3, 0.55)
                    cespo(d, A, *p, self.Z + 0.1, r, r * 1.25, ("cespuglio", "fiorito", "azalea", "agave")[int(rng.integers(4))], rng, 2)
        for x in (34.6, 52.8):
            cespo(d, A, x, 10.4, self.Z, 0.9, 1.6, "cespuglio", rng)


class Vela(VX):
    """The small bastion at the lake with the cream sail over it."""
    AREA = v_uv((-10544.1, 15485.8), (-10535.0, 15489.8), (-10538.1, 15495.9), (-10547.4, 15492.0))
    AT = (49.0, -15.0)
    TOWER = v_uv((-10548.6, 15494.2), (-10540.2, 15494.2), (-10540.2, 15503.0), (-10548.6, 15503.0))      # trees the level took for a house

    def outline(self):
        return Polygon(self.AREA).buffer(0.8).union(Polygon(self.TOWER))

    def draw(self, m, d, A):
        P = gk.ccw(self.AREA)
        z = 196.75
        floor(m, Polygon(P), z, 190.5, SMOOTH, (192, 186, 174), MASON, DRY, rim=0.4)
        S = gk.sides(P)
        lake = sorted(S, key=lambda s: s.uv(s.L / 2)[1])[:1] + [max(S, key=lambda s: s.uv(s.L / 2)[0])]
        for s in lake:
            sv.bars_rail(m, d, [s.uv(0.2, -0.25), s.uv(s.L - 0.2, -0.25)], z, 1.0, IRON, step=0.18)
        C = Polygon(P).centroid
        Q = [np.array((C.x, C.y)) + (np.array(p) - (C.x, C.y)) * 1.12 for p in P]
        top = [199.3, 198.4, 199.5, 198.5]
        n = 7
        grid = []
        for i in range(n):
            for j in range(n):
                a, b = i / (n - 1), j / (n - 1)
                k = 1 - 0.16 * (4 * a * (1 - a) * (abs(2 * b - 1) ** 3) + 4 * b * (1 - b) * (abs(2 * a - 1) ** 3))        # the edges curve in
                p = (Q[0] * (1 - a) + Q[1] * a) * (1 - b) + (Q[3] * (1 - a) + Q[2] * a) * b
                p = np.array((C.x, C.y)) + (p - (C.x, C.y)) * k
                grid.append((*p, (top[0] * (1 - a) + top[1] * a) * (1 - b) + (top[3] * (1 - a) + top[2] * a) * b))
        for i in range(n - 1):
            for j in range(n - 1):
                d.face(TENDA, grid[i * n + j], grid[(i + 1) * n + j], grid[(i + 1) * n + j + 1], grid[i * n + j + 1], (0, 0, 1), CREAM)
        for q, t in zip(Q, top):
            e = np.array((C.x, C.y)) + (q - (C.x, C.y)) * 1.12
            m.tube(METAL, [m.F.W(*e, 192.5), m.F.W(*e, t + 0.25)], 0.06, (206, 208, 206), 7)
            d.tube(METAL, [m.F.W(*e, t + 0.15), m.F.W(*q, t)], 0.012, (150, 152, 152), 3)
        for a, b in ((0.35, 0.4), (0.65, 0.6)):
            p = (Q[0] * (1 - a) + Q[1] * a) * (1 - b) + (Q[3] * (1 - a) + Q[2] * a) * b
            gg.table(d, *p, z + 0.02, a)


# ------------------------------------------------------------------ the harbour
PC, PX, p_uv = framed((-10613.9, 15509.6), (-10605.4, 15513.2))        # u across the boathouse, v along it to the north, out into the lake
DARSENA = [(0.0, 0.0), (9.2, 0.0), (9.0, 16.4), (0.0, 16.4)]
ZB = 199.8
QUAY = 195.62


class Darsena(PC):
    """The boathouse: cream walls with blind arches between pilasters, its flat roof a terrace with a balustrade and stone figures."""
    P = DARSENA
    GROW = 1.6
    BRIDGE = [(5.4, 0.1), (9.2, 0.1), *p_uv((-10602.3, 15504.2), (-10600.2, 15496.6), (-10603.6, 15495.4), (-10605.9, 15503.2))]
    MORE = (BRIDGE,)

    def draw(self, m, d, A):
        st = hue(SMOOTH, PALE)
        crema = (238, 226, 198)
        S = gk.sides(DARSENA)
        for i, s in enumerate(S):
            n = 4 if i in (1, 3) else 2
            pitch = s.L / n
            low = 194.7 if i != 0 else 195.0
            ops = []
            for j in range(n):
                g = arch((j + 0.5) * pitch, low + 0.35, pitch - 1.5, 3.55)
                ops.append((g, None))
            holes = shapely.unary_union([g for g, _ in ops])
            gk.wall(m, d, A, s, box(0, 190.0, s.L, ZB - 0.35), ops, crema, zones=[(190.0, low, DRY, MASON)], reveal=0.12)
            if i == 2:                                                    # the water gate looks to the lake
                g = arch(s.L / 2, 192.0, 3.6, 5.2)
                s.plate(m, holes, pl(crema), -0.14, -0.12)
                s.fill(d, A, "buio", g, 0.02)
                s.plate(d, g.buffer(0.3).difference(g).difference(box(-9, 0, 99, 192.0)), st, 0, 0.09, SMOOTH, 2.0)
            else:
                s.panel(m, PLASTER, holes, pl(crema), -0.12)
                for j in range(n):
                    x = (j + 0.5) * pitch
                    if i == 0 and j == 0:
                        s.fill(d, A, "porta", rect(x, low + 0.35, 1.3, 2.5), -0.1)
                    else:
                        s.fill(d, A, "buio", rect(x, low + 1.6, 0.34, 1.25), -0.1)
                        s.frame(d, x, low + 1.6, 0.34, 1.25, pl(PALE), b=0.1, o=0.04 - 0.1, sill=False)
            for j in range(n + 1):
                x = min(max(j * pitch, 0.36), s.L - 0.36)
                s.box(m, x - 0.36, x + 0.36, low, ZB - 0.75, pl((226, 214, 188)), 0.1)
            s.box(m, -0.12, s.L + 0.12, low - 0.18, low, st, 0.16, 0.0, SMOOTH)
        sk.cornice(m, np.array(DARSENA), ZB - 0.75, ZB, 0.42, pl(PALE))
        roof = Polygon(DARSENA)
        sv.slab(m, roof.buffer(0.02, join_style="mitre"), ZB + 0.02, 0.3, FLAGS, SMOOTH, tile=2.0)
        c = [(0.2, 0.2), (0.2, 16.2), (8.85, 16.2), (9.0, 0.2)]
        for a, b in ((c[0], c[1]), (c[1], c[2]), (c[2], c[3])):
            balustrade(d, m, a, b, ZB + 0.02, 0.85, (196, 190, 176))
        balustrade(d, m, c[0], (5.2, 0.2), ZB + 0.02, 0.85, (196, 190, 176))
        for i, (u, v) in enumerate(c):
            m.box(SMOOTH, u - 0.3, u + 0.3, v - 0.3, v + 0.3, ZB, ZB + 0.98, st, 2.0, skip=("-z",))
            if i in (1, 3):
                figura(d, m, u, v, ZB + 0.98, 1.3, (206, 202, 190), base=0.0, arm=0)
            else:
                urn(d, u, v, ZB + 0.98, 0.9, (206, 202, 190))
        gg.table(d, 3.0, 5.0, ZB + 0.03, 0.3)
        gg.table(d, 5.8, 10.5, ZB + 0.03, 0.8)
        B = Polygon(self.BRIDGE)                                          # the bridge to the villa
        sv.slab(m, B, ZB + 0.02, 0.4, FLAGS, SMOOTH, tile=2.0)
        Q = self.BRIDGE
        for a, b in ((Q[1], Q[2]), (Q[2], Q[3]), (Q[5], Q[0]), (Q[4], Q[5])):
            sv.bars_rail(m, d, [a, b], ZB + 0.02, 1.0, (188, 192, 194), posts=1.6)
        for a in (Q[2], Q[5]):
            m.box(MASON, a[0] - 0.35, a[0] + 0.35, a[1] - 0.35, a[1] + 0.35, self.g(*a) - 1.0, ZB - 0.35, hue(MASON, DRY), 3.0, skip=("-z", "+z"))


class Moli(PX):
    """The quay and the two moles with the white figures at their heads, mooring posts, the steps down to the garden's shore."""
    AT = (-6.0, 4.0)
    BANCHINA = p_uv((-10626.4, 15520.4), (-10621.6, 15520.9), (-10614.1, 15509.3), (-10611.2, 15503.4), (-10618.4, 15502.6), (-10624.6, 15510.4))
    MOLO1 = p_uv((-10624.6, 15517.0), (-10631.6, 15532.6))
    MOLO2 = [(1.6, 16.2), *p_uv((-10616.3, 15541.4))]

    def outline(self):
        return Polygon(self.BANCHINA).buffer(0.8)

    def draw(self, m, d, A):
        floor(m, Polygon(self.BANCHINA), QUAY, 189.0, SMOOTH, (176, 172, 162), MASON, DRY, rim=0.5)
        white = (232, 230, 222)
        for (a, b), z, rail in ((self.MOLO1, 195.45, False), (self.MOLO2, 195.3, True)):
            s = Side(a, b)
            w = 1.25
            s.box(m, 0, s.L, 188.6, z - 0.22, hue(MASON, DRY), w, -w, MASON)
            s.box(m, 0, s.L + 0.4, z - 0.22, z, hue(SMOOTH, PALE), w + 0.1, -w - 0.1, SMOOTH)
            e = np.array(b)
            k = 18
            disc = lambda r: [(e[0] + r * math.cos(t), e[1] + r * math.sin(t)) for t in np.arange(k) * 2 * math.pi / k]
            for r, z0, z1, mat, col in ((1.95, 188.6, z - 0.22, MASON, DRY), (2.05, z - 0.22, z + 0.02, SMOOTH, PALE), (1.45, z, z + 0.25, SMOOTH, white), (1.05, z + 0.25, z + 0.55, SMOOTH, white),
                                       (0.62, z + 0.55, z + 0.85, SMOOTH, white)):
                m.prism(mat, disc(r), z0, z1, hue(mat, col), gk.TILE[mat])
            figura(d, m, *e, z + 0.85, 2.0, white, base=0.12, arm=1 if rail else 0)
            if rail:
                for o in (-w + 0.08, w - 0.08):
                    sv.bars_rail(m, d, [s.uv(0.3, o), s.uv(s.L - 2.2, o)], z, 1.0, (186, 190, 192), posts=1.5)
            else:
                for x in np.arange(2.0, s.L - 2.0, 3.4):
                    s.box(m, x - 0.13, x + 0.13, z, z + 0.42, (236, 234, 226), w - 0.05, w - 0.31, METAL)
                    s.box(d, x - 0.14, x + 0.14, z + 0.42, z + 0.5, (196, 60, 48), w - 0.04, w - 0.32, METAL)
        s = Side(*self.MOLO1)
        for i, x in enumerate((3.0, 7.5, 12.0, 16.5)):                    # posts painted in rings, red and white, blue and white
            for o in (3.6, -4.2):
                p = m.F.W(*s.uv(x, o), 0)[:2]
                c = (196, 52, 44) if o > 0 else (44, 84, 150)
                for k in range(5):
                    m.tube(METAL, [(*p, LAKE - 0.4 + 0.5 * k), (*p, LAKE + 0.1 + 0.5 * k)], 0.11, c if k % 2 else (240, 238, 230), 7)
                m.tube(METAL, [(*p, LAKE - 4.0), (*p, LAKE - 0.4)], 0.11, (120, 110, 96), 6)
        t = math.atan2(*(m.F.W(*self.MOLO1[1], 0) - m.F.W(*self.MOLO1[0], 0))[1::-1])
        gr.boat(d, *m.F.W(*s.uv(4.5, 2.2), 0)[:2], LAKE - 0.1, t, 5.4, "covered", (226, 222, 210))
        gr.boat(d, *m.F.W(*s.uv(10.5, 2.1), 0)[:2], LAKE - 0.1, t, 4.8, "open", (150, 52, 44))
        p = m.F.W(*s.uv(1.5, -0.6), 0)[:2]                                # the flag pole
        m.tube(METAL, [(*p, 195.4), (*p, 204.5)], 0.05, (222, 224, 224), 7)


# ------------------------------------------------------------------ the landing stage of the line boats
IC, IX, i_uv = framed((-10654.6, 15472.0), (-10675.9, 15479.4))        # u out into the lake, v to its left (south)


class Imbarcadero(IX):
    """The planked bridge between white railings with a red hand rail, clusters of piles, the blue board over the end."""
    AT = (10.0, 0.0)
    Z = 195.72

    def draw(self, m, d, A):
        L, w, z = 21.5, 1.15, self.Z
        wood, pile = (150, 128, 104), (126, 112, 96)
        m.box(WOOD, -2.2, L, -w, w, z - 0.09, z, hue(WOOD, wood), 2.0)
        for v in (-w + 0.12, w - 0.12):
            m.box(METAL, -1.0, L, v - 0.09, v + 0.09, z - 0.34, z - 0.09, (170, 174, 176))
        m.box(MASON, -3.4, -0.4, -2.2, 2.2, 190.5, z - 0.02, hue(MASON, DRY), 3.0, skip=("-z", "+z"))
        m.box(SMOOTH, -3.5, -0.4, -2.3, 2.3, z - 0.02, z + 0.02, hue(SMOOTH, PALE), 2.0)
        for u in np.arange(3.0, L - 2, 5.0):
            for v in (-w + 0.05, w - 0.05):
                m.tube(METAL, [m.F.W(u, v, 186.0), m.F.W(u, v, z - 0.3)], 0.13, (104, 100, 94), 7)
        for v in (-w + 0.05, w - 0.05):
            sv.bars_rail(m, d, [(-0.3, v), (L - 0.4, v)], z, 1.05, (222, 226, 226), posts=1.7)
            m.box(METAL, -0.3, L - 0.4, v - 0.045, v + 0.045, z + 1.04, z + 1.11, (208, 52, 44))
        e = L - 0.2
        for v, k in ((-2.0, 2), (2.0, 2), (-1.62, 1), (1.62, 1), (-2.45, 1), (2.45, 1)):       # the piles, sheet caps on them
            for q in range(k):
                p = m.F.W(e - 1.6 * (abs(v) > 2.2) + 0.42 * q, v, 0)[:2]
                h = {2.0: 4.6, 1.62: 4.7, 2.45: 3.2}[abs(v)]
                m.tube(WOOD, [(*p, 186.0), (*p, z + h)], 0.2, hue(WOOD, pile), 8)
                d.tube(METAL, [(*p, z + h), (*p, z + h + 0.06)], 0.23, (232, 232, 228), 8)
        for z1 in (z + 4.25, z + 4.45):
            m.tube(METAL, [m.F.W(e, -1.6, z1), m.F.W(e, 1.6, z1)], 0.04, (190, 196, 196), 6)
        for f in ("+u", "-u"):
            d.picture(ATLAS, e + (0.05 if f == "+u" else -0.05), 0.0, z + 4.5, 2.6, 0.34, f, A, "isole")
        m.box(METAL, e - 0.03, e + 0.03, -1.36, 1.36, z + 4.46, z + 4.88, (26, 58, 120))
        d.blob(METAL, m.F.W(e, 1.0, z + 5.05), (0.12, 0.12, 0.16), (170, 40, 36), np.random.default_rng(0), 6)
        a = np.linspace(0, math.pi, 9)                                    # the round gate where the railings end
        d.tube(METAL, [m.F.W(e - 1.4, -1.05 * math.cos(t), z + 1.5 + 0.85 * math.sin(t)) for t in a], 0.04, (176, 182, 182), 5)
        for v in (-1.05, 1.05):
            m.tube(METAL, [m.F.W(e - 1.4, v, z), m.F.W(e - 1.4, v, z + 1.5)], 0.04, (176, 182, 182), 5)
        for u, v in ((4.0, -7.0), (9.5, -6.0), (14.0, 6.0), (18.0, -5.0), (1.0, 7.0)):         # lone piles beside it
            p = m.F.W(u, v, 0)[:2]
            m.tube(WOOD, [(*p, 186.0), (*p, 196.6)], 0.17, hue(WOOD, pile), 7)
            d.tube(METAL, [(*p, 196.6), (*p, 196.66)], 0.2, (232, 232, 228), 7)
        m.tube(METAL, [m.F.W(-1.2, 1.7, z), m.F.W(-1.2, 1.7, z + 2.5)], 0.035, (70, 74, 76), 6)
        for f in ("+u", "-u"):
            d.picture(ATLAS, -1.2, 1.7, z + 1.55, 1.05, 0.65, f, A, "avviso", off=0.04)
        lathe(m, SMOOTH, -1.9, -1.6, [(0.26, z), (0.34, z + 0.5), (0.38, z + 0.5), (0.38, z + 0.6)], hue(SMOOTH, (186, 98, 66)), 10)
        cespo(d, A, -1.9, -1.6, z + 0.5, 0.75, 1.1, "agave", np.random.default_rng(4))


VILLA = (Villa, Terrazza, Orangerie, Ruota, Vela)
PORTO = (Darsena, Moli, Imbarcadero)
__all__ = ["PORTO", "VILLA", "GRASS", "onto"]
