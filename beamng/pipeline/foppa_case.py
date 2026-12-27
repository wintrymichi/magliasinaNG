"""The houses of Alpe Foppa (step "foppa"): the upper station of the gondola, a hall of brown corrugated sheet with two gables
round the ropes of the step "tamaro_linea"; the restaurant, three dark wooden wings with their wide deck; what stands
between them. Walls, ridges and eaves from the survey, looks from free photos of 2009 - 2017 (docs/tamaro_foto.md).
"""
import math

import foppa_kit as fk
import generoso_kit as gg
import gottardo_kit as gk
import numpy as np
import rivera_kit as rv
import rivera_linea as rl
import shapely
import stazioni_kit as sk
from foppa_kit import CONCRETE, GLASS, LAMIERA, METAL, WOOD, Polygon, Side, box, hue
from gottardo_kit import PLASTER, SHEET
from salvatore_kit import bars_rail, beam, slab, windows
from stazioni_kit import CUT, rect

ALU, DARK = (176, 180, 182), (36, 36, 38)
BROWN, PANEL = (140, 128, 116), (166, 154, 143)            # corrugated sheet and the smooth boards of the hall
BLACK, RENDER = (66, 68, 68), (176, 179, 180)             # the weatherboards of the restaurant, its rendered foot
DECKZ = 1532.68


def gutter(d, a, b, z, col=ALU):
    """A gutter along the frame points a-b."""
    d.tube(METAL, [d.F.W(*a, z), d.F.W(*b, z)], 0.07, col, 6)


class Stazione(fk.Casa):
    F = fk.STAZIONE
    L, B, MID = 24.3, 19.2, 9.6
    P = ((0, 0), (24.3, 0), (24.3, 19.2), (0, 19.2))
    OLD = (((-2, -9), (24.3, -9), (24.3, 0), (-2, 0)),)       # an outbuilding of the survey's house
    GROW = 2.6
    FLOORS = ((box(-0.3, -0.3, 24.6, 19.5), 1526.9),)
    SUNK = ((box(6.8, 5.6, 23.0, 13.6), 1524.0), (box(0.8, 1.0, 8.0, 18.0), 1526.2))
    FLOOR, PIT, STEP = 1526.9, 1524.0, 6.0                   # the platform on the hill side, the pit of the cabins

    def draw(self, m, d, A):
        roofs = [gk.gable(box(0, 0, self.L, self.MID).exterior.coords[:-1], (1, 0), 1531.75, 1532.95, 0.0, 1531.85),
                 gk.gable(box(0, self.MID, self.L, self.B).exterior.coords[:-1], (1, 0), 1531.85, 1532.95, 0.0, 1531.95)]
        for r in roofs:
            r.plan = r.plan.buffer(0.22, join_style="mitre")
            r.build(m, SHEET, (124, 114, 108), th=0.22, trim=(150, 142, 134), soffit=(70, 66, 62), trim_mat=METAL)
        for v0, v1, s in ((0, 4.8, 1), (4.8, 9.6, -1), (9.6, 14.4, 1), (14.4, 19.2, -1)):      # the light panels of the roof
            r = roofs[0] if v1 < 10 else roofs[1]
            a, b = v0 + 1.2, v1 - 1.2
            for i in range(6):
                u = 2.6 + 3.7 * i
                n = (0, -(r.z((u, b)) - r.z((u, a))) / (b - a), 1)
                m.face(GLASS, (u, a, r.z((u, a)) + 0.04), (u + 1.0, a, r.z((u, a)) + 0.04), (u + 1.0, b, r.z((u, b)) + 0.04), (u, b, r.z((u, b)) + 0.04), n, (188, 192, 176))
        self.top = lambda v: (roofs[0] if v < self.MID else roofs[1]).z((5.0, v)) - 0.2
        self.valley(m, d, A)
        self.long_side(m, d, A, Side((0, 0), (self.L, 0)), 0.0)
        self.long_side(m, d, A, Side((self.L, self.B), (0, self.B)), self.B)
        self.hill(m, d, A)
        self.inside(m, d, A)
        for v in (-0.12, self.MID, self.B + 0.12):
            gutter(d, (-0.2, v), (self.L + 0.2, v), 1531.78 if v < self.MID else 1531.9)

    def gable(self, z0):
        X = [0, 4.8, 9.6, 14.4, 19.2]
        return Polygon([(0, z0), (19.2, z0)] + [(v, self.top(v)) for v in X[::-1]])

    def valley(self, m, d, A):
        """The front to the valley: glass below, sheet above, the way of the cabins open in the middle."""
        s = Side((self.L, 0), (self.L, self.B))                         # s = v
        post = (0.0, 5.0, 9.6, 14.2, 19.2)
        way = box(5.0, 1524.2, 14.2, 1531.2)
        lo = min(self.g(self.L + 0.4, v) for v in (0, 9, 19)) - 0.8
        full = self.gable(lo).difference(way)
        P = lambda q: full.intersection(q)
        mid = box(5.0, 0, 14.2, 9999)
        glass, strip = [], []
        for a, b in zip(post[:-1], post[1:]):
            middle = 5.0 <= a < 14.0
            z0, z1 = (1522.4, 1523.75) if middle else (1522.9, 1525.85)
            glass.append(box(a + 0.12, z0, b - 0.12, z1))
            if not middle:
                strip.append(box(a + 0.12, 1530.55, b - 0.12, 1531.25))
        holes = shapely.unary_union(glass + strip)
        rib = shapely.unary_union([box(0, 0, 19.2, 1522.9), box(0, 1526.45, 5.0, 1530.55), box(14.2, 1526.45, 19.2, 1530.55)])
        s.panel(m, LAMIERA, P(rib).difference(holes), hue(LAMIERA, BROWN), 0.0, 2.0)
        s.panel(m, METAL, full.difference(rib).difference(holes), PANEL, 0.03)
        s.rims(m, METAL, box(0, 1500, 19.2, 1540).difference(way), (110, 104, 98), -0.3, 0.03, holes_only=True)
        for x in np.arange(1.2, 19.0, 1.2):                              # the joints of the smooth boards under the roof
            s.box(d, x - 0.012, x + 0.012, 1531.3, self.top(x), (118, 110, 104), 0.036, 0.03, METAL)
        for q in glass + strip:
            x0, z0, x1, z1 = q.bounds
            s.panel(m, GLASS, q, (74, 92, 104), -0.08)
            s.rims(m, METAL, box(*q.buffer(1).bounds).difference(q), ALU, -0.08, 0.05, holes_only=True)
            n = 4
            for i in range(n + 1):
                x = x0 + (x1 - x0) * i / n
                s.box(d, x - 0.035, x + 0.035, z0, z1, ALU, 0.05, -0.08, METAL)
            for z in (z0, z1, *((z0 + (z1 - z0) * 0.68,) if z1 - z0 > 2 else ())):
                s.box(d, x0, x1, z - 0.035, z + 0.035, ALU, 0.05, -0.08, METAL)
        for v in post:
            s.box(m, max(v - 0.12, -0.05), min(v + 0.12, 19.25), lo, 1531.2 if 5 <= v < 14.3 else self.top(min(max(v, 0.05), 19.1)), ALU, 0.16, -0.05, METAL)
        # the net on brackets under the open bay, its little roof of sheet
        s.box(m, 4.7, 14.5, 1524.0, 1524.2, (140, 132, 124), 0.5, 0.0, METAL)
        for v in (5.0, 9.6, 14.2):
            beam(m, (self.L, v, 1523.6), (self.L + 3.2, v, 1524.7), 0.08, 0.1, ALU)
            d.tube(METAL, [d.F.W(self.L + 3.2, v, 1524.7), d.F.W(self.L + 0.1, v, 1528.6)], 0.012, (90, 92, 94), 4)
        beam(m, (self.L + 3.2, 4.9, 1524.7), (self.L + 3.2, 14.3, 1524.7), 0.07, 0.07, ALU)
        for i in range(6):
            a, b = 5.0 + 9.2 * i / 6, 5.0 + 9.2 * (i + 1) / 6
            for k in range(2):
                x0, x1 = self.L + 0.1 + 1.55 * k, self.L + 0.1 + 1.55 * (k + 1)
                z = lambda x: 1523.64 + (x - self.L) * 0.344
                Q = [(x0, a, z(x0)), (x0, b, z(x0)), (x1, b, z(x1)), (x1, a, z(x1))]
                for up in (1, -1):
                    d.face(CUT, *Q, (-0.33 * up, 0, up), (255, 255, 255), uvs=A.uv("rete"))

    def long_side(self, m, d, A, s, v):
        g = lambda x: self.g(*s.uv(x, 0.4))
        lo = min(g(x) for x in np.linspace(0, s.L, 9)) - 0.8
        top = self.top(0.02 if v == 0 else self.B - 0.02)
        strip = [box(0.4 + 4.0 * i, 1530.5, 4.1 + 4.0 * i, 1531.2) for i in range(6)]
        wins = []
        if v == 0:                                                      # the waiting room towards the terrace
            wins = [box(x, 1527.6, x + 2.6, 1529.9) for x in (1.0, 4.4)]
            wins += [box(x, 1522.9, x + 3.4, 1525.4) for x in (16.4, 20.2)]
        holes = shapely.unary_union(strip + wins)
        s.panel(m, LAMIERA, box(0, lo, s.L, top).difference(holes), hue(LAMIERA, BROWN), 0.0, 2.0)
        for q in strip + wins:
            x0, z0, x1, z1 = q.bounds
            s.panel(m, GLASS, q, (74, 92, 104), -0.08)
            s.rims(m, METAL, box(*q.buffer(1).bounds).difference(q), ALU, -0.08, 0.05, holes_only=True)
            for x in np.linspace(x0, x1, 4):
                s.box(d, x - 0.03, x + 0.03, z0, z1, ALU, 0.05, -0.08, METAL)
        s.box(m, 0, s.L, 1526.0, 1526.4, PANEL, 0.05, 0.0, METAL)
        for x in np.arange(0.1, s.L + 0.1, 6.03):
            s.box(m, x - 0.1, x + 0.1, max(lo, g(min(max(x, 0.2), s.L - 0.2)) - 0.5), top, ALU, 0.12, 0.0, METAL)

    def hill(self, m, d, A):
        """The side of the path: the entrance to the platform under the name."""
        s = Side((0, self.B), (0, 0))                                   # s = 19.2 - v
        gate = [box(6.2, self.FLOOR, 9.2, 1529.5), box(10.2, self.FLOOR, 13.2, 1529.5)]
        side = [box(1.4, 1527.9, 4.6, 1529.4), box(14.8, 1527.9, 18.0, 1529.4)]
        lo = min(self.g(-0.4, v) for v in np.linspace(0, 19.2, 7)) - 0.8
        full = shapely.affinity.translate(shapely.affinity.scale(self.gable(lo), -1, 1, origin=(0, 0)), 19.2, 0)
        s.panel(m, LAMIERA, full.difference(shapely.unary_union(gate + side)), hue(LAMIERA, BROWN), 0.0, 2.0)
        for q in gate + side:
            s.rims(m, METAL, box(*q.buffer(1).bounds).difference(q), ALU, -0.15, 0.04, holes_only=True)
            s.fill(d, A, "porta_vetro" if q in gate else "fin_larga", q, -0.1)
            s.panel(m, METAL, q, DARK, -0.15)
        s.box(m, 4.9, 14.3, 1530.0, 1530.9, (74, 62, 56), 0.1, 0.0, METAL)
        s.fill(d, A, "tamarro", box(5.0, 1530.05, 14.2, 1530.85), 0.112)
        slab(m, box(-2.2, 5.6, 0, 13.6), 1529.95, 0.14, (120, 112, 106))
        for v in (5.8, 13.4):
            z = self.g(-2.0, v)
            m.box(METAL, -2.1, -1.98, v - 0.06, v + 0.06, z - 0.4, 1529.85, ALU)
        z = max(self.g(-0.5, v) for v in (5, 9, 14)) + 0.03
        m.box(CONCRETE, -2.6, 0.0, 4.8, 14.4, z - 0.6, max(z, self.FLOOR - 0.06), hue(CONCRETE, (170, 166, 158)), 4.0, skip=("-z",))

    def inside(self, m, d, A):
        """What the open bay shows: the platform, the pit, the wheel at the end of the ropes, two cabins."""
        L, B = self.L - 0.31, self.B
        k = dict(skip=("-z",))
        m.box(CONCRETE, 0.1, self.STEP, 0.1, B - 0.1, 1522.0, self.FLOOR, hue(CONCRETE, (150, 148, 142)), 4.0, **k)
        for a, b in ((0.1, 5.0), (14.2, B - 0.1)):
            m.box(CONCRETE, self.STEP, L, a, b, 1522.0, 1526.2, hue(CONCRETE, (150, 148, 142)), 4.0, **k)
        m.box(CONCRETE, self.STEP, L, 5.0, 14.2, 1522.0, self.PIT, hue(CONCRETE, (120, 118, 114)), 4.0, **k)
        for a, b, n in (((0.1, 0.12), (L, 0.12), (0, 1, 0)), ((0.1, B - 0.12), (L, B - 0.12), (0, -1, 0))):
            m.face(LAMIERA, (*a, 1524.0), (*b, 1524.0), (*b, 1531.7), (*a, 1531.7), n, hue(LAMIERA, (84, 76, 70)), 2.0)
        Side((0.12, 0), (0.12, B)).panel(m, LAMIERA, self.gable(1524.0), hue(LAMIERA, (84, 76, 70)), 0.0, 2.0)
        for u in (6.0, 12.0, 18.0):                                     # the frames of the roof
            for v0 in (0.0, self.MID):
                beam(m, (u, v0 + 0.1, 1531.5), (u, v0 + self.MID - 0.1, 1531.5), 0.16, 0.26, (92, 88, 84))
            m.box(METAL, u - 0.12, u + 0.12, 9.48, 9.72, 1524.0, 1531.5, (92, 88, 84))
        S = rl.supports(rl.line())[0]
        u, v = (float(x) for x in self.F.uv(S[-1]))
        z = float(S[-1][2])
        e = np.subtract(self.F.uv(S[-2]), (u, v))
        e = np.array([*(e / np.hypot(*e)), 0.0])
        f = np.array([-e[1], e[0], 0.0])
        c = np.array([u, v, z])
        rv.torus(m, c, (0, 0, 1), rl.GAUGE / 2, 0.1, (212, 172, 52), 28, 6, METAL)      # the wheel lies: one track runs into the other
        rv.torus(m, c - (0, 0, 0.16), (0, 0, 1), rl.GAUGE / 2 - 0.12, 0.07, (60, 62, 66), 28, 6, METAL)
        for t in np.linspace(0, math.pi, 5)[:-1]:
            q = 2.15 * np.array([math.cos(t), math.sin(t), 0])
            beam(m, c - q, c + q, 0.12, 0.1, (212, 172, 52))
        m.tube(METAL, [m.F.W(*c), m.F.W(u, v, 1531.4)], 0.2, (72, 76, 80), 10)
        m.box(METAL, u - 1.6, u + 1.6, v - 0.5, v + 0.5, 1528.4, 1529.6, (48, 92, 104))
        for q in (-1, 1):                                               # the rails of the wheels that push the cabins, a gangway
            o = c + q * f * rl.GAUGE / 2
            beam(m, o + (0, 0, 0.75), o + e * 13.0 + (0, 0, 1.2), 0.18, 0.24, (66, 70, 74))
            for t in np.arange(0.6, 13.0, 0.62):
                p = o + e * t + (0, 0, 0.36 + 0.035 * t)
                d.tube(METAL, [d.F.W(*(p - 0.07 * f)), d.F.W(*(p + 0.07 * f))], 0.17, (40, 42, 44), 8)
            for t in (1.0, 7.0, 12.6):
                p = o + e * t
                m.tube(METAL, [m.F.W(*(p + (0, 0, 0.8 + 0.035 * t))), m.F.W(p[0], p[1], 1531.4)], 0.07, (92, 96, 98), 6)
        for t, q, col in ((3.0, -1, rl.BODY[0]), (6.8, 1, rl.BODY[3]), (9.2, -1, rl.BODY[2])):
            p = c + q * f * rl.GAUGE / 2 + e * t + (0, 0, 0.03 * t)
            rl.cabin(m, p, e[:2], METAL, col)
        bars_rail(m, d, [(self.STEP, 5.0), (self.STEP, 14.2)], self.FLOOR, 1.05, (150, 154, 156), posts=1.5, k=2)
        for v in (5.0, 14.2):
            bars_rail(m, d, [(self.STEP, v), (L, v)], 1526.2, 1.05, (150, 154, 156), posts=2.0, k=2)


class Ristorante(fk.Casa):
    F = fk.ALBERGO
    A_ = (0.0, 39.3, 0.0, 10.8)                                       # the wings: u0, u1, v0, v1
    B_ = (13.6, 37.6, -24.6, -13.8)
    C_ = (19.6, 30.8, -27.6, 15.2)
    P = ((0, 0), (39.3, 0), (39.3, 10.8), (0, 10.8))
    MORE = (((13.6, -27.6), (37.6, -27.6), (37.6, 15.2), (13.6, 15.2)),)
    GROW = 2.4

    def draw(self, m, d, A):
        q = lambda r: [(r[0], r[2]), (r[1], r[2]), (r[1], r[3]), (r[0], r[3])]
        roof = {"A": gk.gable(q(self.A_), (1, 0), 1535.25, 1536.9, 0.55), "B": gk.gable(q(self.B_), (1, 0), 1535.25, 1536.85, 0.55),
                "C": gk.gable(q(self.C_), (0, 1), 1535.2, 1536.8, 0.6)}
        for r in roof.values():
            r.build(m, SHEET, (112, 114, 114), th=0.16, trim=(222, 222, 218), soffit=(92, 92, 90), trim_mat=METAL)
        self.roof_bits(m, d, roof)
        a, b, c = self.A_, self.B_, self.C_
        # wing A: the long one to the north-west, its near end an open porch
        self.side(m, d, A, Side((4.2, a[2]), (c[0], a[2])), roof["A"], windows_=[(x, 1533.35, 1.7, 1.3, "fin_larga") for x in (1.8, 4.6, 7.4, 10.2)] + [(13.4, DECKZ, 1.9, 2.15, "porta_vetro")])
        self.side(m, d, A, Side((4.2, a[3]), (4.2, a[2])), roof["A"], windows_=[(2.2, 1533.2, 2.4, 1.6, "fin_larga"), (5.4, DECKZ, 1.9, 2.15, "porta_vetro"), (8.6, 1533.2, 2.4, 1.6, "fin_larga")])
        self.side(m, d, A, Side((c[0], a[3]), (4.2, a[3])), roof["A"], windows_=[(x, 1533.35, 1.7, 1.3, "fin_larga") for x in (1.8, 4.8, 7.8, 10.8, 13.6)])
        self.side(m, d, A, Side((a[1], a[3]), (c[1], a[3])), roof["A"], windows_=[(2.4, 1533.4, 1.1, 1.2, "fin"), (5.8, 1533.4, 1.1, 1.2, "fin")], low=[(3.8, 1529.9, 1.2, 1.0, "scuri")])
        self.side(m, d, A, Side((a[1], a[2]), (a[1], a[3])), roof["A"], windows_=[(5.4 + x, 1533.6, 0.75, 1.05, "fin") for x in (-0.9, 0, 0.9)],
                  low=[(2.2, 1530.2, 1.0, 1.05, "scuri"), (5.4, 1530.2, 2.0, 0.95, "scuri"), (8.8, 1530.2, 1.0, 1.05, "scuri")])
        self.side(m, d, A, Side((35.2, a[2]), (a[1], a[2])), roof["A"], windows_=[(2.0, 1533.5, 0.9, 1.0, "fin")], low=[(1.4, 1529.6, 1.0, 2.1, "porta"), (3.0, 1530.2, 0.9, 1.0, "scuri")])
        for v in (0.15, 3.6, 7.2, 10.65):                              # the porch
            m.box(WOOD, 0.1, 0.28, v - 0.09, v + 0.09, DECKZ, roof["A"].z((0.2, v)) - 0.1, hue(WOOD, (70, 66, 62)), 2.0, skip=("-z",))
        s = Side((0, a[3]), (0, 0))
        s.panel(m, WOOD, Polygon([(0, 1535.0), (10.8, 1535.0), (10.8, roof["A"].z((0.1, 0.01)) - 0.05), (5.4, 1536.75), (0, roof["A"].z((0.1, 10.79)) - 0.05)]), hue(WOOD, BLACK), 0.0, 2.0)
        # wing B: the bar with the sign, on the side of the path
        g = Side((b[0], b[3]), (b[0], b[2]))
        bar = [(3.2, 1533.45, 3.6, 1.45, "banco")]
        self.side(m, d, A, g, roof["B"], windows_=bar + [(8.3, DECKZ, 1.9, 2.15, "vetrina")])
        g.box(m, 1.5, 8.7, 1535.0, 1535.85, (150, 42, 34), 0.12, 0.0, METAL)
        g.fill(d, A, "insegna", box(1.55, 1535.03, 8.65, 1535.82), 0.132)
        for x0, x1 in ((1.0, 5.6),):                                   # the red awning over the counter
            z0, z1, o = 1534.98, 1534.6, 1.5
            P = [(*g.uv(x0, 0.02), z0), (*g.uv(x1, 0.02), z0), (*g.uv(x1, o), z1), (*g.uv(x0, o), z1)]
            for up in (1, -1):
                m.face(METAL, *P, (-0.25 * up, 0, up), (176, 40, 36))
            g2 = Side(g.uv(x0, o), g.uv(x1, o))
            for w in (g2, Side(g2.b, g2.a)):
                w.panel(d, METAL, box(0, z1 - 0.2, g2.L, z1), (188, 48, 42), 0.004)
        g.fill(d, A, "lavagna", box(6.0, 1533.6, 7.1, 1534.3), 0.02)
        self.side(m, d, A, Side((b[0], b[2]), (c[0], b[2])), roof["B"], windows_=[(1.7, 1533.3, 0.95, 1.25, "fin"), (4.4, DECKZ, 1.0, 2.1, "porta")])
        self.side(m, d, A, Side((c[0], b[3]), (b[0], b[3])), roof["B"], windows_=[(1.6, 1533.35, 1.7, 1.3, "fin_larga"), (4.3, 1533.35, 1.7, 1.3, "fin_larga")])
        self.side(m, d, A, Side((c[1], b[2]), (b[1], b[2])), roof["B"], windows_=[(2.0, 1533.3, 0.95, 1.25, "fin")])
        self.side(m, d, A, Side((b[1], b[2]), (b[1], b[3])), roof["B"], windows_=[(6.2, 1533.5, 0.9, 1.1, "fin"), (8.6, 1533.5, 0.9, 1.1, "fin")])
        self.side(m, d, A, Side((b[1], b[3]), (35.2, b[3])), roof["B"])
        # wing C across them
        self.side(m, d, A, Side((c[0], c[2]), (c[1], c[2])), roof["C"])
        self.side(m, d, A, Side((c[0], b[2]), (c[0], c[2])), roof["C"])
        self.side(m, d, A, Side((c[1], c[2]), (c[1], b[2])), roof["C"])
        self.side(m, d, A, Side((c[0], 0.0), (c[0], b[3])), roof["C"], windows_=[(x, DECKZ, 2.2, 2.3, "vetrina") for x in (1.6, 4.3, 7.0, 9.7, 12.2)])
        self.side(m, d, A, Side((c[1], c[3]), (c[0], c[3])), roof["C"], windows_=[(2.4, 1533.4, 1.7, 1.3, "fin_larga"), (5.6, 1533.4, 1.7, 1.3, "fin_larga"), (8.8, 1533.4, 1.7, 1.3, "fin_larga")],
                  low=[(2.4, 1530.4, 1.0, 1.1, "scuri"), (6.6, 1530.4, 1.0, 1.1, "scuri")])
        self.side(m, d, A, Side((c[0], c[3]), (c[0], a[3])), roof["C"], windows_=[(2.2, DECKZ, 1.0, 2.1, "porta")])
        self.side(m, d, A, Side((c[1], a[3]), (c[1], c[3])), roof["C"], windows_=[(2.2, 1533.4, 1.1, 1.2, "fin")])
        self.gallery(m, d, A)

    def side(self, m, d, A, s, roof, windows_=(), low=()):
        """A wall: dark weatherboards from the floor up, a rendered foot below where the ground falls away."""
        lo = min(self.g(*s.uv(x, 0.4)) for x in np.linspace(0, s.L, 7)) - 0.8
        ops = [(rect(x, z, w, h), c) for x, z, w, h, c in windows_]
        z = 1532.2
        gk.wall(m, d, A, s, roof.under(s, z, 0.12), ops, BLACK, WOOD, reveal=0.1, inside=(120, 120, 118))
        for g, c in ops:
            if not c.startswith(("porta", "vetrina", "banco")):
                s.plate(d, g.buffer(0.08, join_style="mitre").difference(g), (206, 206, 202), 0.0, 0.035, METAL)
        if lo < z:
            gk.wall(m, d, A, s, box(0, lo, s.L, z), [(rect(x, y, w, h), c) for x, y, w, h, c in low], RENDER, PLASTER, reveal=0.12)
        s.box(m, 0, s.L, z - 0.05, z + 0.02, (52, 53, 53), 0.05, 0.0, METAL)
        for x in (0.05, s.L - 0.05):
            s.box(d, x - 0.06, x + 0.06, z, roof.z(s.uv(min(max(x, 0.1), s.L - 0.1))) - 0.14, (54, 56, 56), 0.03, 0.0, METAL)

    def gallery(self, m, d, A):
        """Between the wings on the valley side: a closed gallery with small windows on posts over the open yard."""
        u0, u1, v0, v1 = self.C_[1], 35.2, self.B_[3], 0.0
        s = Side((u1, v0), (u1, v1))
        ops = windows(s, 1534.2, 6, 1.2, 0.5, "fin_bassa")
        gk.wall(m, d, A, s, box(0, 1532.6, s.L, 1535.05), ops, BLACK, WOOD, reveal=0.08)
        slab(m, box(u0 - 0.3, v0, u1 + 0.35, v1), 1535.2, 0.16, (112, 114, 114), under=(80, 80, 78))
        slab(m, box(u0, v0, u1, v1), 1532.62, 0.32, (120, 118, 112), mat=CONCRETE)
        b = Side((u0, v0), (u0, v1))
        lo = min(self.g(u0 + 0.4, v) for v in np.linspace(v0, v1, 6)) - 0.8
        b.panel(m, PLASTER, box(0, lo, b.L, 1532.4), hue(PLASTER, (150, 150, 148)), 0.0)
        for x in (2.0, 5.2, 10.6):
            b.fill(d, A, "porta", rect(x, 1530.0, 1.0, 2.1), 0.02)
        for v in np.linspace(v0 + 0.6, v1 - 0.6, 5):
            g = self.g(u1 - 0.3, v)
            m.box(CONCRETE, u1 - 0.45, u1 - 0.15, v - 0.15, v + 0.15, g - 0.6, 1532.4, hue(CONCRETE, (160, 158, 152)), 4.0, skip=("-z", "+z"))
        zf = max(self.g(u, v) for u in (u0 + 0.5, u1 - 0.2) for v in (v0 + 1, -7, v1 - 1)) + 0.05
        gg.flat(m, CONCRETE, box(u0, v0, u1 + 0.4, v1), zf, (160, 158, 152))
        bars_rail(m, d, [(u1 + 0.3, v0), (u1 + 0.3, v1)], zf, 1.05, (170, 174, 176), posts=2.2, k=3)
        for v, col in ((-11.5, (70, 96, 74)), (-10.2, (70, 96, 74)), (-3.4, (128, 98, 70))):      # bins and crates of the kitchen
            m.box(METAL, u0 + 0.6, u0 + 1.5, v - 0.5, v + 0.5, zf, zf + 1.15, col)

    def roof_bits(self, m, d, roof):
        """The small vents and a flue on the roofs, the gutters, the down pipes."""
        for k, u, v in (("A", 6, 3.4), ("A", 12, 3.4), ("A", 35, 7.6), ("B", 17, -16.8), ("B", 34, -21.6), ("C", 27.4, -8), ("C", 27.4, 2.0), ("C", 23.0, -4)):
            z = roof[k].z((u, v))
            m.box(METAL, u - 0.18, u + 0.18, v - 0.18, v + 0.18, z - 0.2, z + 0.3, (150, 152, 152), skip=("-z",))
            m.box(METAL, u - 0.24, u + 0.24, v - 0.24, v + 0.24, z + 0.3, z + 0.36, (120, 122, 122))
        m.tube(METAL, [m.F.W(22.2, -20.0, 1536.0), m.F.W(22.2, -20.0, 1538.1)], 0.11, (168, 172, 174), 8)
        for a, b in (((-0.5, -0.6), (19.0, -0.6)), ((-0.5, 11.4), (19.0, 11.4)), ((13.1, -25.2), (19.0, -25.2)), ((31.4, -25.2), (38.1, -25.2)), ((31.4, 11.4), (39.8, 11.4))):
            gutter(d, a, b, 1535.02)
        for u, v in ((19.45, -24.75), (13.5, -13.6), (39.2, 10.95), (37.5, -24.75), (4.3, 10.95)):
            d.tube(METAL, [d.F.W(u, v, 1535.0), d.F.W(u, v, max(self.g(u, v), 1530.5) - 0.1)], 0.05, ALU, 6)


class Terrazza(fk.Cosa):
    """The deck before the restaurant with its fence, tables and closed parasols, the corner for children."""
    F = fk.ALBERGO
    AT = (8.0, -8.0)
    DECK = ((-2.6, -21.0), (9.0, -26.6), (19.6, -27.4), (19.6, 0.0), (4.2, 0.0), (4.2, 10.8), (19.6, 10.8), (19.6, 13.0), (-2.6, 13.0))

    FLOORS = ((box(-2.6, -27.0, 19.6, 13.0), DECKZ),)

    def draw(self, m, d, A):
        rng = np.random.default_rng(17)
        P = Polygon(self.DECK)
        gg.flat(m, WOOD, P, DECKZ, (150, 142, 130))
        ring = np.array(shapely.geometry.polygon.orient(P).exterior.coords)[:-1]
        m.ring(WOOD, ring, DECKZ - 1.8, DECKZ, hue(WOOD, (96, 88, 80)), 2.0)
        self.fence(m, [(-2.5, 4.0), (-2.5, 12.9), (19.5, 12.9)])
        self.fence(m, [(-2.5, -12.0), (-2.5, 1.5)])
        self.fence(m, [(12.0, -26.8), (19.5, -27.3)])
        g0 = self.g(25.0, -29.4)
        self.fence(m, [(19.6, -29.5), (30.0, -29.4)], z=max(g0, 1531.6))
        s = Side((19.8, -29.6), (30.0, -29.5))
        s.box(m, 6.6, 9.4, 1532.1, 1534.0 - 0.1, (70, 72, 70), 0.06, 0.0, METAL)
        s.fill(d, A, "chiesa", box(6.65, 1532.14, 9.35, 1533.86), 0.07)
        white = (232, 230, 220)
        for i in range(8):                                              # closed parasols, a table under each
            for v in (-2.6, -6.4) if i < 6 else (-2.6,):
                u = 1.0 + 2.35 * i
                self.parasol(m, u, v, white)
                gg.table(m, u + 1.1, v, DECKZ, 0.0, (128, 92, 66), (92, 76, 62), 4, 0.45)
        for u, v in ((10.5, -10.0), (10.5, -12.6), (7.6, -12.4), (5.0, -10.2), (16.6, -26.0), (13.4, -25.6)):
            gg.table(m, u, v, DECKZ, float(rng.uniform(0, 0.4)), (128, 92, 66), (92, 76, 62), 4, 0.45)
        for i in range(5):                                              # the narrow terrace behind the long wing
            gg.table(m, 6.0 + 2.8 * i, 12.0, DECKZ, 0.0, (128, 92, 66), (92, 76, 62), 2, 0.38)
        for u, v in ((-1.6, -10.6), (12.0, -13.4)):                     # tubs with flowers
            m.box(WOOD, u - 0.5, u + 0.5, v - 0.25, v + 0.25, DECKZ, DECKZ + 0.45, hue(WOOD, (120, 84, 58)), 2.0)
        self.playground(m, d)

    def parasol(self, m, u, v, col):
        W = m.F.W
        m.box(CONCRETE, u - 0.25, u + 0.25, v - 0.25, v + 0.25, DECKZ, DECKZ + 0.1, hue(CONCRETE, (150, 150, 146)), 4.0)
        m.tube(METAL, [W(u, v, DECKZ), W(u, v, DECKZ + 2.75)], 0.03, (186, 188, 188), 6)
        t = np.linspace(0, 2 * math.pi, 9)
        prof = ((0.0, 2.72), (0.07, 2.6), (0.16, 1.9), (0.21, 1.25), (0.13, 1.12))
        Q = np.array([[(u + r * math.cos(a) * (1 + 0.18 * (k % 2)), v + r * math.sin(a) * (1 + 0.18 * (k % 2)), DECKZ + h) for k, a in enumerate(t)] for r, h in prof])
        N = np.array([[(math.cos(a), math.sin(a), 0.15) for a in t] for _ in prof])
        rv.soft(m, METAL, Q, N, np.zeros(Q.shape[:2] + (2,)), col)

    def fence(self, m, pts, z=DECKZ):
        """The dark wooden fence: posts, three broad rails, a board on top."""
        c = hue(WOOD, (62, 54, 50))
        for a, b in zip(pts[:-1], pts[1:]):
            s = Side(a, b)
            n = max(1, round(s.L / 1.9))
            for x in np.linspace(0, s.L, n + 1):
                s.box(m, x - 0.07, x + 0.07, z - 0.5, z + 1.0, c, 0.06, -0.06, WOOD)
            for h in (0.26, 0.56, 0.86):
                s.box(m, 0, s.L, z + h - 0.09, z + h + 0.09, c, 0.09, 0.05, WOOD)
            s.box(m, 0, s.L, z + 1.0, z + 1.05, c, 0.12, -0.1, WOOD)

    def playground(self, m, d):
        z = DECKZ
        gg.flat(d, METAL, box(3.2, -20.6, 9.4, -15.6), z + 0.015, (66, 128, 70))
        h = [(4.0, -17.6), (5.6, -17.6), (5.6, -16.0), (4.0, -16.0)]     # the little house
        c = hue(WOOD, (146, 112, 76))
        for q in Side(h[0], h[1]), Side(h[1], h[2]), Side(h[2], h[3]), Side(h[3], h[0]):
            q.plate(m, box(0, z, 1.6, z + 1.35).difference(sk.arch(0.8, z, 0.7, 0.95)), c, -0.05, 0.0, WOOD)
        for q in (-1, 1):
            m.face(WOOD, (3.8, -16.8, z + 2.0), (5.8, -16.8, z + 2.0), (5.8, -16.8 + q * 1.0, z + 1.25), (3.8, -16.8 + q * 1.0, z + 1.25), (0, q * 0.6, 0.8), hue(WOOD, (120, 86, 60)), 2.0)
        beam(m, (8.6, -17.2, z + 1.4), (6.7, -17.2, z + 0.12), 0.5, 0.06, (206, 48, 40))      # the red slide
        for q in (-0.25, 0.25):
            beam(m, (8.6, -17.2 + q, z + 1.5), (6.7, -17.2 + q, z + 0.22), 0.05, 0.16, (206, 48, 40))
            m.box(METAL, 8.7, 8.76, -17.2 + q - 0.03, -17.2 + q + 0.03, z, z + 1.45, (60, 150, 90))
        for i in range(4):
            m.box(METAL, 8.72 + 0.12 * (3 - i), 8.78 + 0.12 * (3 - i), -17.45, -16.95, z + 0.28 + 0.3 * i, z + 0.32 + 0.3 * i, (60, 150, 90))
        c = np.array([7.4, -19.4, 0.0])                                   # the roundabout
        t = np.linspace(0, 2 * math.pi, 17)[:-1]
        slab(m, Polygon([(c[0] + 0.95 * math.cos(a), c[1] + 0.95 * math.sin(a)) for a in t]), z + 0.25, 0.06, (190, 194, 196))
        rv.torus(m, (c[0], c[1], z + 0.85), (0, 0, 1), 0.85, 0.03, (200, 60, 50), 20, 5, METAL)
        for a in t[::4]:
            m.tube(METAL, [m.F.W(c[0] + 0.85 * math.cos(a), c[1] + 0.85 * math.sin(a), z + 0.2), m.F.W(c[0] + 0.85 * math.cos(a), c[1] + 0.85 * math.sin(a), z + 0.85)], 0.025, (190, 194, 196), 6)


class Prato(fk.Cosa):
    """Between the station and the restaurant: the pond, the flags, the guidepost, benches, the fence of split rails."""
    F = fk.Frame((1614.9, 13952.3), (1615.9, 13952.3))                  # u east, v north of the guidepost
    AT = (0.0, 0.0)
    POND = [(1590.3, 13980.2), (1593.0, 13978.8), (1597.4, 13971.2), (1598.1, 13967.3), (1598.5, 13960.4), (1599.3, 13956.3), (1598.9, 13953.2), (1596.1, 13945.4),
            (1594.1, 13942.7), (1582.6, 13935.3), (1580.7, 13935.0), (1579.2, 13936.4), (1577.2, 13941.3), (1574.2, 13945.9), (1569.2, 13950.2), (1567.0, 13952.1),
            (1564.7, 13953.7), (1564.7, 13956.9), (1565.7, 13960.1), (1567.0, 13966.4), (1567.7, 13973.4), (1568.6, 13974.4), (1570.5, 13975.1), (1573.9, 13975.3),
            (1577.8, 13974.1), (1579.6, 13974.4), (1582.9, 13977.2), (1587.1, 13979.7)]     # OpenStreetMap way 169458723

    def draw(self, m, d, A):
        O = self.F.O
        uv = lambda p: (p[0] - O[0], p[1] - O[1])
        P = Polygon([uv(p) for p in self.POND]).buffer(1.2).buffer(-0.6)
        z = float(np.median([self.g(*q.coords[0]) for q in (P.exterior.interpolate(t, normalized=True) for t in np.linspace(0, 1, 40))]))
        self.water = max(1531.25, min(z, 1531.45))
        gg.flat(d, GLASS, P, self.water, (46, 66, 74))
        self.flags(m, d, A)
        self.signs(m, d, A)
        for p, turn in (((1618.5, 13959.0), 0.5), ((1611.6, 13947.3), 0.5), ((1603.0, 13964.0), 1.2)):
            self.bench(m, *uv(p), turn)
        # split rails along the path where the slope falls to the station (OSM way 523889511 and the photos)
        self.rails(m, [uv(p) for p in ((1629.4, 13994.8), (1626.2, 13984.0), (1622.6, 13972.0), (1619.6, 13962.4), (1617.0, 13955.6), (1612.8, 13946.4), (1609.6, 13940.0), (1606.0, 13931.0))])

    def rails(self, m, pts):
        ln = shapely.LineString(pts)
        n = round(ln.length / 2.3)
        X = [np.array(ln.interpolate(i / n, normalized=True).coords[0]) for i in range(n + 1)]
        X = [np.array([*x, self.g(*x)]) for x in X]
        rng = np.random.default_rng(5)
        W = lambda p: m.F.W(*p)
        c = lambda: hue(WOOD, tuple(v * (0.9 + 0.2 * rng.random()) for v in (146, 134, 118)))
        for x in X:
            m.tube(WOOD, [W(x - (0, 0, 0.4)), W(x + (0, 0, 1.12))], 0.065, c(), 6)
        for a, b in zip(X[:-1], X[1:]):
            for h in (0.55, 1.0):
                m.tube(WOOD, [W(a + (0, 0, h + rng.uniform(-0.05, 0.05))), W(b + (0, 0, h + rng.uniform(-0.05, 0.05)))], 0.05, c(), 5)

    def bench(self, m, u, v, turn):
        z = self.g(u, v)
        e = np.array([math.cos(turn), math.sin(turn)])
        n = np.array([-e[1], e[0]])
        P = lambda a, b, h: (u + a * e[0] + b * n[0], v + a * e[1] + b * n[1], z + h)
        for b in (-0.16, 0.0, 0.16):
            beam(m, P(-0.9, b, 0.46), P(0.9, b, 0.46), 0.13, 0.05, (128, 96, 70), WOOD)
        for h in (0.68, 0.86):
            beam(m, P(-0.9, 0.3, h), P(0.9, 0.34, h), 0.04, 0.13, (128, 96, 70), WOOD)
        for a in (-0.7, 0.7):
            beam(m, P(a, 0, -0.2), P(a, 0, 0.44), 0.1, 0.34, (86, 88, 90))
            beam(m, P(a, 0.24, 0.3), P(a, 0.36, 0.95), 0.05, 0.05, (86, 88, 90))

    def flags(self, m, d, A):
        for (x, y), cell, w, h in (((1618.1, 13956.5), "f_ch", 1.5, 1.5), ((1619.6, 13958.9), "f_ti", 1.9, 1.4)):
            u, v = x - self.F.O[0], y - self.F.O[1]
            z = self.g(u, v)
            W = d.F.W
            m.tube(METAL, [W(u, v, z - 0.4), W(u, v, z + 7.4)], 0.045, (206, 208, 210), 8)
            t = A.uv(cell)
            n = 6
            for i in range(n):                                            # the cloth in folds, seen from both sides
                f0, f1 = i / n, (i + 1) / n
                o = lambda f: 0.16 * math.sin(f * 6.5) * f
                X = lambda f, g: (t[0][0] + (t[2][0] - t[0][0]) * f, t[0][1] + (t[2][1] - t[0][1]) * g)
                Q = [(u + 0.05 + w * f, v + o(f), z + 7.3 - h * (1 - g) - 0.18 * f) for f, g in ((f0, 0), (f1, 0), (f1, 1), (f0, 1))]
                d.face("mp_kit_cloth", *Q, (0, -1, 0), (255, 255, 255), uvs=[X(f0, 0), X(f1, 0), X(f1, 1), X(f0, 1)])

    def signs(self, m, d, A):
        z = self.g(0, 0)
        m.tube(METAL, [m.F.W(0, 0, z - 0.4), m.F.W(0, 0, z + 2.7)], 0.03, (170, 174, 176), 8)
        for (e, cell, h, w, b) in (((0.72, 0.7), "via_a", 2.25, 0.95, 0.21), ((-0.72, -0.7), "via_b", 2.0, 0.95, 0.15), ((0.95, 0.3), "via_c", 1.7, 0.95, 0.15)):
            e = np.array(e) / np.hypot(*e)
            a, c = e * 0.04, e * (0.04 + w)
            s, r = Side(a, c), Side(c, a)
            q = box(0, z + h, w, z + h + b)
            # the arm points away from the post on both faces: the back takes the picture as it is, seen mirrored it would read wrong
            s.fill(d, A, cell, q, 0.012, CUT)
            r.fill(d, A, cell, q, 0.012, CUT)
        u, v = 1614.2 - 1614.9 - 1.3, 13951.4 - 13952.3 - 1.0
        z = self.g(u, v)
        for a in (-0.42, 0.42):
            m.box(METAL, u + a - 0.04, u + a + 0.04, v - 0.04, v + 0.04, z - 0.3, z + 2.0, (92, 100, 96))
        sk.two_faced(m, d, A, "pannello", u, v, z + 0.75, 0.86, 1.16, axis="v", col=(92, 100, 96))
        for x, y in ((1616.6, 13955.2), (1609.0, 13951.0)):               # bins
            u, v = x - self.F.O[0], y - self.F.O[1]
            z = self.g(u, v)
            m.box(METAL, u - 0.22, u + 0.22, v - 0.22, v + 0.22, z - 0.1, z + 0.95, (54, 92, 66))
            m.box(METAL, u - 0.26, u + 0.26, v - 0.26, v + 0.26, z + 0.95, z + 1.0, (150, 154, 156))


CASE = (Stazione, Ristorante, Terrazza, Prato)
