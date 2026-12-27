"""The church of Santa Maria degli Angeli by Mario Botta at Alpe Foppa (step "foppa"): the walkway between two walls 65 m long, the
passage under it with the round openings, the great arch, the double stairs, the cylinder with its stepped roof, the bell
in its steel cage, the square with the tiers of seats.

Frame foppa_kit.CHIESA: u from the middle of the cylinder along the walkway (valley +), v to the left; heights from
swisstopo's survey; the arch and the windows measured on free photos with a fitted camera (docs/tamaro_foto.md).
"""
import math

import foppa_kit as fk
import generoso_kit as gg
import numpy as np
import shapely
import stazioni_kit as sk
from foppa_kit import CONCRETE, COPING, FLOOR, GLASS, IRON, LASTRE, METAL, PORFIDO, SMOOTH, STONE, Polygon, Side, box, hue
from salvatore_kit import bars_rail, beam

R = 7.8                                                   # the cylinder
WALL = 0.6                                                # every wall
OUT, INN = 1.6, 1.0                                       # the two walls of the walkway: |v|
DECK, TOP = 1532.7, 1533.3                                # floor and parapet of the walkway
FLOOR_HI, FLOOR_MID, LAND, PLAZA = 1529.85, 1528.2, 1528.0, 1524.32
END, NECK = -58.2, -50.7                                  # the entrance: its front, where it has narrowed to the walkway
ARCH_C, ARCH_R = (-9.5, 1518.9), 12.3                     # the great arch: crown 31.2
PIER = -5.1                                               # its right end stands on the roof
OCULI = [(-48.5 + 1.273 * i, 1531.2) for i in range(13)] + [(-29.4, 1529.35), (-28.12, 1529.35), (-24.6, 1527.85), (-23.33, 1527.85)]
OCULUS = 0.42
STAIR_U = (-11.7, -11.1, -9.2, -8.6)                      # the two walls of the double stairs
FOOT, HEAD, STEPS = 7.2, 1.6, 22
RIM = ((0, 33.35), (20, 33.45), (40, 33.45), (50, 33.2), (60, 32.7), (70, 32.2), (80, 31.65), (90, 31.05), (100, 30.4), (110, 29.8),
       (120, 29.3), (130, 29.0), (138, 28.9), (180, 28.9))   # the top of the cylinder's wall over the angle from the valley side
WINDOWS = [46.4 + 7.95 * i for i in range(11)]            # their angles, on both sides
DARK = (30, 30, 33)


def rim(a):
    a = abs((a + 180.0) % 360.0 - 180.0)
    return 1500.0 + float(np.interp(a, [x[0] for x in RIM], [x[1] for x in RIM]))


def disc(c, r, n=20):
    return Polygon([(c[0] + r * math.cos(t), c[1] + r * math.sin(t)) for t in np.linspace(0, 2 * math.pi, n, endpoint=False)])


def under_arch(r=ARCH_R, c=ARCH_C, right=PIER):
    """What the great arch leaves open, in (u, z)."""
    a = np.linspace(-1.2, math.asin((right - c[0]) / r), 41)
    return Polygon([(c[0] + r * math.sin(t), c[1] + r * math.cos(t)) for t in a] + [(right, 1500.0), (c[0] + r * math.sin(-1.2), 1500.0)])


class Viadotto(fk.Casa):
    """The two walls with the walkway and the passage, the entrance."""
    P = ((END, -3.4), (NECK, -OUT), (R, -OUT), (R, OUT), (NECK, OUT), (END, 3.4))
    GROW = 2.6

    def draw(self, m, d, A):
        rng = np.random.default_rng(1996)
        X = np.arange(NECK, 8.0, 2.0)
        low = [(u, min(self.g(u, v) for v in (-OUT, 0, OUT)) - 1.2) for u in X if u < -20]
        body = Polygon([(NECK, TOP)] + low + [(PIER, 1520.0), (PIER, LAND - 0.1), (7.2, LAND - 0.1), (7.2, TOP)]).difference(under_arch())
        holes = shapely.unary_union([disc(o, OCULUS) for o in OCULI])
        for q in (-1, 1):
            v0, v1 = sorted((q * OUT, q * INN))
            fk.along(m, PORFIDO, body.difference(holes), v0, v1, STONE)
            s = Side((0, -OUT), (1, -OUT)) if q < 0 else Side((0, OUT), (-1, OUT))
            t = Side((0, q * INN), (1, q * INN)) if q > 0 else Side((0, q * INN), (-1, q * INN))
            a0, a1 = -1.12, math.asin((PIER - ARCH_C[0]) / ARCH_R)
            for side, fl in ((s, q > 0), (t, q < 0)):
                fk.voussoirs(d, side, ARCH_C, ARCH_R, a0, a1, 0.42, 62, rng=rng, flip=fl)
            for o in OCULI:
                fk.voussoirs(d, s, o, OCULUS, 0, 2 * math.pi, 0.2, 12, rng=rng, flip=q > 0)
            self.coping(m, [(NECK, q * 1.3), (7.0, q * 1.3)], TOP, 0.66)
            zc = lambda u: self.g(u, q * 1.7)
            for a, b in zip(X[:-1], X[1:]):                         # the strip of concrete along the foot
                if -50 < a < -30:
                    z = max(zc(a), zc(b))
                    s.box(d, *sorted((a, b) if q < 0 else (-a, -b)), z - 0.6, z + 0.16, hue(CONCRETE, (186, 180, 170)), 0.02, 0.0, CONCRETE)
            for u in np.arange(-49.1, 6.0, 2.52):                   # the spouts of the walkway
                m.box(SMOOTH, u - 0.11, u + 0.11, *sorted((q * OUT, q * (OUT + 0.36))), 1532.26, 1532.44, hue(SMOOTH, COPING), 1.0)
                d.box(SMOOTH, u - 0.05, u + 0.05, *sorted((q * (OUT + 0.2), q * (OUT + 0.365))), 1532.4, 1532.445, hue(SMOOTH, (60, 54, 50)), 1.0)
            for u in np.arange(-47.0, 5.0, 5.04):                   # lamps in the parapet, and their light slots
                s2 = Side((0, q * INN), (-1, q * INN)) if q < 0 else Side((0, q * INN), (1, q * INN))
                x = -u if q < 0 else u
                s2.box(d, x - 0.2, x + 0.2, DECK + 0.14, DECK + 0.38, (150, 152, 152), 0.02, 0.0, METAL)
                for k in range(4):
                    s2.box(d, x - 0.17, x + 0.17, DECK + 0.17 + k * 0.05, DECK + 0.19 + k * 0.05, (52, 54, 56), 0.03, 0.0, METAL)
        # the walkway and what is under it
        m.box(LASTRE, NECK - 4.1, 7.2, -INN, INN, DECK - 0.35, DECK, hue(LASTRE, FLOOR), 4.0, skip=("+v", "-v", "-z"))
        self.vault(m)
        self.painting(d)
        self.passage(m, d)
        self.entrance(m, d, rng)

    def coping(self, m, pts, z, w, h=0.1, col=COPING):
        """The covering stones of a wall along the frame points, each 1.2 m long with a shade of its own."""
        rng = np.random.default_rng(7)
        for a, b in zip(pts[:-1], pts[1:]):
            s = Side(a, b)
            n = max(1, round(s.L / 1.2))
            for i in range(n):
                k = 0.92 + 0.14 * rng.random()
                s.box(m, s.L * i / n + (0.004 if i else 0), s.L * (i + 1) / n, z, z + h, hue(SMOOTH, tuple(x * k for x in col)), w / 2, -w / 2, SMOOTH)

    def vault(self, m):
        """The black vault between the walls: flat over the passage and in the church, round over the great arch."""
        a = np.linspace(-1.0, 0.62, 25)
        L = [(ARCH_C[0] + (ARCH_R + 0.25) * math.sin(t), ARCH_C[1] + (ARCH_R + 0.25) * math.cos(t)) for t in a]
        L = [p for p in L if -19.4 < p[0] < PIER]
        line = [(NECK - 4.0, 1532.35), (-31.0, 1532.35), (-30.6, 1530.5), (-23.0, 1530.5), (-19.4, 1527.4)] + L + [(PIER, 1530.4), (-4.0, 1531.2), (1.0, 1532.0), (7.2, 1532.0)]
        for p, q in zip(line[:-1], line[1:]):
            e = np.subtract(q, p)
            if np.hypot(*e) < 1e-3:
                continue
            m.face(CONCRETE, (p[0], -INN, p[1]), (q[0], -INN, q[1]), (q[0], INN, q[1]), (p[0], INN, p[1]), (e[1], 0, -e[0]), hue(CONCRETE, DARK), 4.0)

    def painting(self, d):
        """The long light shapes on the black vault over the arch: a drawing of its own in the manner of the painted ceiling."""
        a = np.linspace(-0.62, 0.33, 40)
        P = lambda t, v: (ARCH_C[0] + (ARCH_R + 0.235) * math.sin(t), v, ARCH_C[1] + (ARCH_R + 0.235) * math.cos(t))
        for q in (-1, 1):
            f = lambda x: 0.02 + 0.2 * abs(math.sin(5.2 * x + 0.5 * q + 0.6)) * (1.0 - 0.55 * x)
            for i in range(len(a) - 1):
                x0, x1 = i / (len(a) - 1), (i + 1) / (len(a) - 1)
                t = (a[i] + a[i + 1]) / 2
                c0, c1 = q * (0.52 - 0.12 * math.sin(4 * x0)), q * (0.52 - 0.12 * math.sin(4 * x1))
                d.face(CONCRETE, P(a[i], c0 - f(x0)), P(a[i + 1], c1 - f(x1)), P(a[i + 1], c1 + f(x1)), P(a[i], c0 + f(x0)), (-math.sin(t), 0, -math.cos(t)), hue(CONCRETE, (196, 194, 188)), 4.0)

    def passage(self, m, d):
        """The floor of the passage: down steps from the entrance to the level part with the round openings, on to the square.
        It never lies under the ground of the level, which the step leaves alone."""
        X = np.arange(-57.6, -20.3, 0.3)
        line = [(-57.6, 1531.75), (-54.4, FLOOR_HI), (-33.0, FLOOR_HI), (-30.2, FLOOR_MID), (-27.4, FLOOR_MID), (-20.4, PLAZA)]
        plan = lambda u: float(np.interp(u, [p[0] for p in line], [p[1] for p in line]))
        Z = [max(plan(u + 0.15), *(self.g(u + a, v) + 0.06 for a in (0, 0.15, 0.3) for v in (-1.2, 0, 1.2))) for u in X]
        Z = np.maximum.accumulate(Z[::-1])[::-1]
        a = 0
        while a < len(X):                                            # treads of one height in one piece
            b = a
            while b + 1 < len(X) and abs(Z[b + 1] - Z[a]) < 0.03:
                b += 1
            m.box(LASTRE, X[a], X[b] + 0.3, -INN, INN, Z[a] - 0.5, Z[a], hue(LASTRE, FLOOR), 4.0, skip=("-z", "-v", "+v"))
            a = b + 1

    def entrance(self, m, d, rng):
        F = -57.6                                                    # where the steps to the walkway begin
        for q in (-1, 1):
            # the outer wall: straight along the steps, then drawn in to the walkway
            K = [(END, 3.4), (-53.0, 3.4), (NECK, OUT)]
            N = [(END, 2.8), (-53.25, 2.8), (NECK, INN)]
            P = [(u, q * v) for u, v in K] + [(u, q * v) for u, v in N[::-1]]
            lo = min(self.g(*p) for p in P) - 1.0
            m.prism(PORFIDO, P, lo, 1533.5, hue(PORFIDO, STONE), 4.0, top_mat=SMOOTH, top_col=hue(SMOOTH, COPING))
            C = [((a[0] + b[0]) / 2, q * (a[1] + b[1]) / 2) for a, b in zip(K, N)]
            self.coping(m, C, 1533.5, 0.68)
            # the pier between the steps and the passage, then its wall under the landing
            m.box(PORFIDO, END, -54.6, *sorted((q * 0.95, q * 1.5)), 1529.4, 1533.0, hue(PORFIDO, STONE), 4.0, skip=("-z",))
            self.coping(m, [(END - 0.03, q * 1.22), (-54.6, q * 1.22)], 1533.0, 0.61)
            m.box(PORFIDO, -54.6, NECK, *sorted((q * INN, q * 1.5)), 1529.4, DECK - 0.1, hue(PORFIDO, STONE), 4.0, skip=("-z", "+z"))
            a, b = sorted((q * 1.5, q * 2.8))
            for i in range(5):
                u = F + 0.62 * i
                z = 1531.86 + 0.168 * (i + 1)
                z, u1 = min(z, DECK), NECK if i == 4 else u + 0.66
                m.box(SMOOTH, u + 0.04, u1, a, b, 1530.5, z - 0.07, hue(SMOOTH, (118, 104, 94)), 2.0, skip=("-z", "+z"))
                m.box(SMOOTH, u, u1, a, b, z - 0.07, z, hue(SMOOTH, (166, 154, 142)), 2.0)
        Q = Polygon([(-55.1, -2.8), (-53.25, -2.8), (NECK, -INN), (NECK, INN), (-53.25, 2.8), (-55.1, 2.8)])
        gg.flat(m, LASTRE, Q, DECK + 0.004, FLOOR)
        m.face(PORFIDO, (-54.82, -0.95, DECK - 0.35), (-54.82, 0.95, DECK - 0.35), (-54.82, 0.95, DECK), (-54.82, -0.95, DECK), (-1, 0, 0), hue(PORFIDO, STONE), 4.0)
        bars_rail(m, d, [(-54.75, -0.95), (-54.75, 0.95)], DECK, 0.95, IRON, posts=0.95, k=3)
        m.box(SMOOTH, END, F, -0.95, 0.95, 1530.8, 1531.95, hue(SMOOTH, COPING), 1.0, skip=("-z",))
        z = max(self.g(END - 0.8, v) for v in (-2.5, 0, 2.5))
        gg.flat(m, LASTRE, Polygon([(END - 1.6, -3.2), (F, -3.2), (F, 3.2), (END - 1.6, 3.2)]), max(z + 0.03, 1531.86), FLOOR)


class Scala(fk.Casa):
    """The double stairs over their own arch: thin stone treads between two walls with stepped tops."""
    P = ((STAIR_U[0], -7.6), (STAIR_U[3], -7.6), (STAIR_U[3], 7.6), (STAIR_U[0], 7.6))
    GROW = 2.0

    def draw(self, m, d, A):
        rng = np.random.default_rng(22)
        rise, run = (LAND - PLAZA) / STEPS, (FOOT - HEAD) / STEPS
        r, zc = 3.3, PLAZA - 0.15
        a = np.linspace(-math.pi / 2, math.pi / 2, 25)
        arch = Polygon([(-r, 1520.0)] + [(r * math.sin(t), zc + r * math.cos(t)) for t in a] + [(r, 1520.0)])
        k = 11                                                     # the steps of the parapet
        prof = [(1.55 + (7.5 - 1.55) * i / k, 1529.0 - 0.37 * i) for i in range(k + 1)]
        half = [(0, 1529.0)]
        for (v0, z0), (v1, _) in zip(prof[:-1], prof[1:]):
            half += [(v0, z0), (v0, z0 - 0.37), (v1, z0 - 0.37)]
        half += [(7.5, 1522.8), (0, 1522.8)]
        wall = shapely.unary_union([Polygon(half), Polygon([(-x, z) for x, z in half])]).buffer(0).difference(arch)
        slots = shapely.unary_union([box(v - 0.4, 1528.84, v + 0.4, 1529.0) for v in (-1.0, 0.0, 1.0)])
        front = wall.difference(slots)
        back = wall.difference(box(-HEAD, LAND, HEAD, 1540))
        for (u0, u1), g in (((STAIR_U[0], STAIR_U[1]), front), ((STAIR_U[2], STAIR_U[3]), back)):
            fk.across(m, PORFIDO, g, u0, u1, STONE)
            for side, fl in ((Side((u0, 0), (u0, -1)), True), (Side((u1, 0), (u1, 1)), False)):
                fk.voussoirs(d, side, (0.0, zc), r, -math.pi / 2, math.pi / 2, 0.36, 27, rng=rng, flip=fl)
            for q in (-1, 1):                                       # a covering stone on every step of the parapet
                for i in range(k):
                    v0, v1 = prof[i][0], prof[i + 1][0]
                    z = prof[i][1] - 0.37
                    s = 0.92 + 0.14 * rng.random()
                    m.box(SMOOTH, u0 - 0.03, u1 + 0.03, *sorted((q * v0, q * (v1 + 0.04))), z, z + 0.1, hue(SMOOTH, tuple(x * s for x in COPING)), 1.0)
        for i in range(4):
            v = -1.7 + 0.85 * i
            m.box(SMOOTH, STAIR_U[0] - 0.05, STAIR_U[1] + 0.05, v, v + 0.845, 1529.0, 1529.16, hue(SMOOTH, COPING), 1.0)
        for q in (-1, 1):
            m.box(SMOOTH, STAIR_U[2] - 0.03, STAIR_U[3] + 0.03, *sorted((q * 1.55, q * 1.62)), 1529.0, 1529.1, hue(SMOOTH, COPING), 1.0)
            for i in range(STEPS):                                  # the treads, open between them
                v0, z = FOOT - run * i, PLAZA + rise * (i + 1)
                if i == STEPS - 1:
                    continue
                m.box(SMOOTH, STAIR_U[1], STAIR_U[2], *sorted((q * v0, q * (v0 - run - 0.05))), z - 0.085, z, hue(SMOOTH, (158, 146, 134)), 1.0, skip=("+u", "-u"))
            bars_rail(m, d, [(STAIR_U[3] + 0.05, q * HEAD), (-7.35, q * HEAD)], LAND, 1.05, IRON, posts=0.65, k=4)
        m.box(LASTRE, STAIR_U[1], -7.0, -HEAD, HEAD, LAND - 0.3, LAND, hue(LASTRE, FLOOR), 4.0)


class Cilindro(fk.Casa):
    """The church itself."""
    P = tuple((8.4 * math.cos(t), 8.4 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 32, endpoint=False))
    MORE = (((7.0, -2.6), (11.0, -2.6), (11.0, 2.6), (7.0, 2.6)),)
    GROW = 2.0

    def draw(self, m, d, A):
        lo = 1519.5
        door = box(180 - 9.5, lo, 180 + 9.5, 1526.6)
        passage = shapely.unary_union([box(a0, 1529.15, a1, 1532.0) for a0, a1 in ((0, 7.35), (352.65, 360))])
        gate = shapely.unary_union([box(a0, DECK, a1, 1540.0) for a0, a1 in ((0, 7.35), (352.65, 360))])
        land = box(180 - 11.8, LAND - 0.06, 180 + 11.8, 1540.0)              # where the stairs arrive
        w = 1.9                                                    # half a window, degrees
        wins = [box(a - w, 1523.95, a + w, 1524.85) for x in WINDOWS for a in (x, 360 - x)]
        sills = [Polygon([(a - w, 1523.6), (a + w, 1523.6), (a + w, 1523.95), (a - w, 1523.95)]) for x in WINDOWS for a in (x, 360 - x)]
        ang = sorted({*np.arange(0, 361, 4.0), *(x for x, _ in RIM), *(360 - x for x, _ in RIM)})
        body = Polygon([(0, lo), (360, lo)] + [(a, rim(a)) for a in ang[::-1]])
        low = [(a, a + 5.2) for x in (140, 150.5, 160.5) for a in (x, 360 - x - 5.2)]   # the openings of the low parapet
        slots = shapely.unary_union([box(a, 1528.12, b, 1528.72) for a, b in low])
        skin = body.difference(shapely.unary_union([door, passage, gate, land, slots, *wins, *sills]))
        fk.bent(m, PORFIDO, skin, R, STONE)
        fk.bent_rims(m, PORFIDO, skin, R - WALL, R, STONE, top=(SMOOTH, (146, 120, 106)))
        inner = body.intersection(box(0, 1527.9, 360, 1540)).difference(shapely.unary_union([gate, passage, land, slots]))
        fk.bent(m, PORFIDO, inner, R - WALL, STONE, inward=True)
        cap = [a for a in ang]
        for a, b in zip(cap[:-1], cap[1:]):                        # the covering stones of the rim, redder than the others
            if b <= 7.35 or a >= 352.6 or 168 <= a < 192:
                continue
            t0, t1 = math.radians(a + 0.1), math.radians(b)
            c = hue(SMOOTH, tuple(x * (0.92 + 0.02 * (int(a) * 7 % 9)) for x in (146, 120, 106)))
            ri, ro = R - WALL - 0.04, R + 0.05
            Z = (rim(a) + 0.09, rim(b) + 0.09)
            P = [(ri * math.cos(t0), ri * math.sin(t0), Z[0]), (ro * math.cos(t0), ro * math.sin(t0), Z[0]), (ro * math.cos(t1), ro * math.sin(t1), Z[1]), (ri * math.cos(t1), ri * math.sin(t1), Z[1])]
            tm = (t0 + t1) / 2
            m.face(SMOOTH, *P, (0, 0, 1), c, 1.0)
            dn = lambda p: (p[0], p[1], p[2] - 0.1)
            m.face(SMOOTH, dn(P[1]), dn(P[2]), P[2], P[1], (math.cos(tm), math.sin(tm), 0), c, 1.0)
            m.face(SMOOTH, dn(P[0]), dn(P[3]), P[3], P[0], (-math.cos(tm), -math.sin(tm), 0), c, 1.0)
        for x, y in zip(wins, sills):                               # the glass, and the splayed sill that catches the light
            fk.bent(m, GLASS, x, R - WALL + 0.02, (34, 38, 44))
            a0, _, a1, _ = x.bounds
            p = lambda a, r, z: (r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), z)
            am = math.radians((a0 + a1) / 2)
            m.face(CONCRETE, p(a0, R - WALL, 1524.1), p(a1, R - WALL, 1524.1), p(a1, R, 1523.6), p(a0, R, 1523.6), (math.cos(am) * 0.5, math.sin(am) * 0.5, 0.8), hue(CONCRETE, (170, 158, 148)), 4.0)
        for a, b in low:                                            # iron bars in the openings
            for z in (1528.3, 1528.5):
                t = [math.radians(x) for x in (a, b)]
                beam(d, ((R - 0.3) * math.cos(t[0]), (R - 0.3) * math.sin(t[0]), z), ((R - 0.3) * math.cos(t[1]), (R - 0.3) * math.sin(t[1]), z), 0.03, 0.03, IRON)
        for a in (128, 134, 226, 232):                              # two spouts on each side
            t = math.radians(a)
            c, s = math.cos(t), math.sin(t)
            beam(m, ((R - 0.1) * c, (R - 0.1) * s, 1527.95), ((R + 0.4) * c, (R + 0.4) * s, 1527.95), 0.24, 0.18, hue(SMOOTH, COPING), SMOOTH)
        self.roof(m, d)
        self.door(m, d)
        self.apse(m)
        self.bell(m, d)

    def roof(self, m, d):
        """The stepped roof on both sides of the walkway: every riser has a strip of glass that lights the church."""
        inside = shapely.Point(0, 0).buffer(R - WALL + 0.01, 32)
        n, tread = 16, 0.594
        for q in (-1, 1):
            half = inside.intersection(box(-9, OUT, 9, 9) if q > 0 else box(-9, -9, 9, -OUT))
            for k in range(n + 1):
                u0 = -4.9 + tread * k
                z = 1528.0 if k == 0 else 1528.0 + (4.6 / n) * k
                z0 = z - 4.6 / n
                strip = half.intersection(box(-9.0 if k == 0 else u0, -9, u0 + tread if 0 < k < n else (-4.9 + tread if k == 0 else 9.0), 9))
                gg.flat(m, LASTRE if k == 0 else SMOOTH, strip, z, FLOOR if k == 0 else (164, 152, 140))
                if k == 0:
                    continue
                c = half.intersection(shapely.LineString([(u0, -9), (u0, 9)]))
                v0, v1 = sorted((c.bounds[1], c.bounds[3]))
                f = lambda a, b, zz0, zz1, mat, col, o, M: M.face(mat, (u0 + o, a, zz0), (u0 + o, b, zz0), (u0 + o, b, zz1), (u0 + o, a, zz1), (-1, 0, 0), hue(mat, col), 2.0)
                f(v0, v1, z0, z0 + 0.12, SMOOTH, (120, 108, 98), 0.0, m)
                f(v0, v1, z - 0.11, z, SMOOTH, (156, 144, 132), 0.0, m)
                f(v0, v1, z0 + 0.12, z - 0.11, GLASS, (40, 48, 54), 0.06, m)
                m.face(SMOOTH, (u0, v0, z - 0.11), (u0, v1, z - 0.11), (u0 + 0.07, v1, z - 0.11), (u0 + 0.07, v0, z - 0.11), (0, 0, -1), hue(SMOOTH, (120, 108, 98)), 2.0)
        m.box(LASTRE, -7.3, 7.2, -INN, INN, LAND - 0.3, LAND, hue(LASTRE, FLOOR), 4.0, skip=("-v", "+v"))
        m.box(LASTRE, -7.3, PIER + 0.3, -OUT - 0.02, OUT + 0.02, LAND - 0.32, LAND - 0.004, hue(LASTRE, FLOOR), 4.0)
        m.face(CONCRETE, (7.1, -INN, LAND), (7.1, INN, LAND), (7.1, INN, 1529.15), (7.1, -INN, 1529.15), (-1, 0, 0), hue(CONCRETE, DARK), 4.0)
        m.box(METAL, 7.08, 7.26, -INN, INN, 1529.13, 1529.18, IRON)
        for q in (-1, 1):                                             # the last round opening on each side
            t = Side((0, q * INN), (1, q * INN)) if q > 0 else Side((0, q * INN), (-1, q * INN))
            t.panel(d, GLASS, disc((q * 5.6, 1530.4), 0.36), (24, 28, 34), 0.012)
            fk.voussoirs(d, t, (q * 5.6, 1530.4), 0.36, 0, 2 * math.pi, 0.16, 12)

    def door(self, m, d):
        """The entrance of the church under the stairs: a dark porch with two leaves of steel and glass."""
        u = -R + 0.45
        s = Side((u, 1.4), (u, -1.4))
        s.panel(m, METAL, box(0, 1523.0, 2.8, 1526.7), (30, 30, 32), 0.0)
        s.box(m, 0.05, 2.75, 1526.42, 1526.8, hue(SMOOTH, (150, 140, 130)), 0.62, 0.0, SMOOTH)
        for x in (0.2, 1.42):
            s.plate(d, box(x, PLAZA + 0.03, x + 1.18, 1526.4), (52, 52, 54), 0.0, 0.05, METAL)
            s.panel(d, GLASS, box(x + 0.14, PLAZA + 0.25, x + 1.04, 1526.25), (40, 46, 52), 0.056)
        for x in (1.26, 1.5):
            s.box(d, x, x + 0.035, 1525.0, 1525.9, (180, 182, 182), 0.13, 0.06, METAL)

    def apse(self, m):
        """The small round body on the valley side, its roof sloping outwards."""
        c, r = (7.55, 0.0), 2.05
        a = np.arange(-90, 90.1, 7.5)
        top = lambda t: 1529.1 - 0.42 * r * math.cos(math.radians(t))
        fk.bent(m, PORFIDO, Polygon([(-90, 1518.8), (90, 1518.8)] + [(t, top(t)) for t in a[::-1]]), r, STONE, c=c, step=7.5)
        for t0, t1 in zip(a[:-1], a[1:]):
            P = lambda t: (c[0] + (r + 0.03) * math.cos(math.radians(t)), c[1] + (r + 0.03) * math.sin(math.radians(t)), top(t) + 0.02)
            m.face(SMOOTH, P(t0), P(t1), (c[0], P(t1)[1] * 0.98, 1529.12), (c[0], P(t0)[1] * 0.98, 1529.12), (0.38, 0, 0.92), hue(SMOOTH, (150, 128, 114)), 1.0)

    def bell(self, m, d):
        """The cage of black steel at the end of the walkway, its grating, the bell under it and the cross."""
        u0, u1, v, zf, zt, zl = 7.3, 10.5, 0.92, DECK, 1534.25, 1531.2
        B = lambda M, p, q, w=0.09: beam(M, p, q, w, w, IRON)
        for q in (-v, v):
            B(m, (u0, q, zf), (u1, q, zf))
            B(m, (u0 + 0.2, q, zt), (u1, q, zt), 0.07)
            B(m, (u1, q, zl), (u1, q, zt))
            B(m, (u0 + 0.2, q, zf), (u0 + 0.2, q, zt), 0.07)
            B(m, (u0 + 1.5, q, zl + 0.1), (u0 + 1.5, q, zf), 0.07)
            B(m, (R + 0.02, q, zl + 0.1), (u1, q, zl + 0.1), 0.07)
            B(d, (u1, q, zf), (u0 + 1.5, q, zl + 0.1), 0.05)
            for z in np.linspace(zf + 0.2, zt - 0.2, 7):
                d.tube(METAL, [d.F.W(u0 + 0.2, q, z), d.F.W(u1, q, z)], 0.008, (120, 122, 124), 4)
        for z in (zf, zt, zl):
            B(m, (u1, -v, z), (u1, v, z))
        B(m, (u0 + 1.5, -v, zl + 0.1), (u0 + 1.5, v, zl + 0.1), 0.07)
        for z in np.linspace(zf + 0.2, zt - 0.2, 7):
            d.tube(METAL, [d.F.W(u1, -v, z), d.F.W(u1, v, z)], 0.008, (120, 122, 124), 4)
        m.box(METAL, u0, u1, -v, v, zf - 0.02, zf + 0.03, (96, 98, 100), 1.0)
        for x in np.arange(u0 + 0.1, u1, 0.12):
            d.box(METAL, x, x + 0.02, -v, v, zf + 0.03, zf + 0.04, (150, 152, 154), 1.0, skip=("-z",))
        # the cross on the post to the right of who walks out
        B(m, (u1, -v, zt), (u1, -v, 1536.3), 0.08)
        B(m, (u1, -v - 0.42, 1535.7), (u1, -v + 0.42, 1535.7), 0.08)
        # the bell: yoke, body, clapper
        c = (u0 + 2.35, 0.0)
        B(d, (c[0], -v, zl + 0.1), (c[0], v, zl + 0.1), 0.06)
        prof = [(0.05, 0.74), (0.2, 0.72), (0.26, 0.62), (0.28, 0.4), (0.33, 0.2), (0.42, 0.04), (0.44, 0.0), (0.38, 0.0)]
        t = np.linspace(0, 2 * math.pi, 21)
        P = np.array([[(c[0] + r * math.cos(x), c[1] + r * math.sin(x), 1530.22 + h) for x in t] for r, h in prof])
        N = np.array([[(math.cos(x), math.sin(x), 0.25) for x in t] for _ in prof])
        import rivera_kit as rv
        rv.soft(m, METAL, P, N, np.zeros(P.shape[:2] + (2,)), (112, 106, 96))
        d.tube(METAL, [d.F.W(*c, 1530.05), d.F.W(*c, 1530.7)], 0.04, IRON, 6)
        d.tube(METAL, [d.F.W(c[0], 0.5 * math.cos(x), 1531.1 + 0.5 * math.sin(x)) for x in t], 0.02, IRON, 4)


class Piazza(fk.Casa):
    """The square before the church, the nine tiers of seats on both sides of the walkway, the path."""
    P = ((-28.5, -10.4), (-7.6, -10.4), (-7.6, 10.4), (-28.5, 10.4))
    SUNK = ((box(-20.4, -9.4, -8.2, 8.7), PLAZA),)             # the ground stands up to 0.5 m over the square
    # the old paving of the whole place: the square, the seats, the strip along the west side where the new path lies
    FLOORS = ((box(-56.5, -10.4, -6.9, 15.0), lambda u, v: np.interp(u, (-58, -50, -28, -20, -8), (1531.7, 1530.1, 1528.2, 1524.5, 1524.3))),)
    GROW = 1.0

    def draw(self, m, d, A):
        rng = np.random.default_rng(9)
        fl = hue(LASTRE, FLOOR)
        m.prism(LASTRE, [(-20.6, -9.6), (-8.0, -9.6), (-8.0, 8.9), (-20.6, 8.9)], PLAZA - 1.6, PLAZA, fl, 4.0)
        gg.flat(m, LASTRE, shapely.unary_union([box(-8.0, -7.4, -6.9, 7.4)]).difference(shapely.Point(0, 0).buffer(R - 0.05)), PLAZA, FLOOR)
        m.box(LASTRE, -8.0, -7.0, -2.6, 2.6, PLAZA - 1.0, PLAZA, fl, 4.0, skip=("-z",))
        ends = [10.2, 10.2, 9.3, 8.6, 7.8, 7.0, 6.2, 5.3, 4.2]
        for q in (-1, 1):
            y = 1.0 if q < 0 else 0.93
            for i, e in enumerate(ends):
                u1 = -19.2 - 0.9 * i
                z = 1524.75 + 0.42 * i
                a, b = sorted((q * OUT, q * (9.3 if i == 0 else e) * y))
                s = 0.95 + 0.08 * rng.random()
                self.seat(m, u1 - 0.95, u1, a, b, z, s)
            self.seat(m, -20.1, -12.5, *sorted((q * 8.3 * y, q * 9.3 * y)), 1524.75, 1.0)
            self.seat(m, -21.0, -16.2, *sorted((q * 9.3 * y, q * 10.2 * y)), 1525.17, 0.98)
        for u, v in ((-13.6, 7.3), (-14.4, -6.9)):                      # the bins of washed concrete under their steel lids
            m.box(CONCRETE, u - 0.4, u + 0.4, v - 0.3, v + 0.3, PLAZA, PLAZA + 0.8, hue(CONCRETE, (184, 182, 176)), 4.0, skip=("-z",))
            m.box(METAL, u - 0.36, u + 0.36, v - 0.26, v + 0.26, PLAZA + 0.8, PLAZA + 0.86, (60, 62, 64))
            for q in (-1, 1):
                beam(m, (u - 0.36, v + q * 0.2, PLAZA + 0.86), (u + 0.36, v + q * 0.2, PLAZA + 1.02), 0.03, 0.03, IRON)
            m.face(METAL, (u - 0.4, v - 0.3, PLAZA + 0.98), (u + 0.4, v - 0.3, PLAZA + 1.1), (u + 0.4, v + 0.3, PLAZA + 1.1), (u - 0.4, v + 0.3, PLAZA + 0.98), (-0.15, 0, 1), (70, 72, 74))
        # the light path from the entrance along the west side
        way = shapely.LineString([(END - 2.6, 3.0), (-56.5, 4.6), (-47.5, 11.0), (-10.9, 11.0), (-10.9, 8.9)]).buffer(0.75, cap_style="flat", join_style="mitre")
        gg.cloth(m, CONCRETE, way, lambda u, v: self.g(u, v) + 0.05, (196, 186, 168), 2.0, skirt=0.25)
        for u, v in ((-6.5, 13.0), (4.5, 13.5), (14.0, 6.0), (14.5, -5.0), (6.0, -13.0), (-5.5, -12.6), (-24.0, -11.0), (-24.0, 13.5)):
            z = self.g(u, v)                                         # the flood lights on the lawn
            m.tube(METAL, [m.F.W(u, v, z - 0.3), m.F.W(u, v, z + 0.8)], 0.04, IRON, 6)
            m.box(METAL, u - 0.17, u + 0.17, v - 0.14, v + 0.14, z + 0.78, z + 1.02, IRON)
            d.face(GLASS, (u - 0.13, v - 0.1, z + 1.025), (u + 0.13, v - 0.1, z + 1.025), (u + 0.13, v + 0.1, z + 1.025), (u - 0.13, v + 0.1, z + 1.025), (0, 0, 1), (206, 210, 206))

    def seat(self, m, u0, u1, v0, v1, z, s):
        """A tier: a low wall of rough stone under a slab."""
        m.box(PORFIDO, u0, u1, v0, v1, z - 1.7, z - 0.1, hue(PORFIDO, STONE), 4.0, skip=("-z", "+z"))
        m.box(SMOOTH, u0 - 0.0, u1 + 0.03, v0 - 0.02, v1 + 0.02, z - 0.1, z, hue(SMOOTH, tuple(x * s for x in (170, 156, 142))), 1.0, skip=("-z",))


CHIESA = (Viadotto, Scala, Cilindro, Piazza)
