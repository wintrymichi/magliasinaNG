"""The funicular of Monte San Salvatore below Pazzallo by hand (step "san_salvatore", group "salvatore_basso"): the street
station of Paradiso with its flags, the hall over the track, a car waiting in it, the stone bridge of the road over the
track, the riveted steel bridge over the railway and the high one further up. Places from the orthophoto and the survey,
looks from free photos (docs/paradiso_foto.md). The high bridge has no free photo: it is drawn like the one over the
railway. Names on signs are parodies."""
import math

import gottardo_kit as gk
import numpy as np
import shapely
import stazioni_kit as sk
from breno import Frame
from salvatore_kit import (ATLAS, CONCRETE, CUT, GLASS, LINE, MASON, METAL, PLASTER, SMOOTH, TILES, WOOD, Polygon, Side, bars_rail, beam, box, flagstaff,
                           hue, lattice, lattice_pier, on_line, pl, place, rect, slab, steps, way)
from stazioni_kit import arch

ORIGIN = (5900.0, -50.0)
Casa, Cosa, uv = place(ORIGIN, 277.0, 291.5)
WHITE, CREAM, RED, BROWN, GREEN = (240, 238, 232), (228, 210, 168), (186, 36, 42), (72, 40, 32), (36, 54, 44)
ROOF = (98, 84, 76)
STEEL = (178, 166, 138)                                   # the paint of the bridge
CAR_RED, DARK = (206, 34, 32), (44, 48, 54)
FLAGS = ("f_gb", "f_tn", "f_fr", "f_jp", "f_at", "f_it", "f_us", "f_ru", "f_de", "f_ie", "f_es", "f_nl")


def rail_z(v, line=LINE):
    """The rail at the frame's v."""
    return on_line(v + ORIGIN[1], line)[1]


# ------------------------------------------------------------------ the street station
class Stazione(Casa):
    """The chalet of 1890: white below, dark boards above, a wide roof on carved brackets, twelve flags on the front."""
    P = uv((5913.4, -36.0), (5913.4, -47.6), (5921.4, -47.6), (5921.4, -36.0))
    # to the west and the south only up to the walls of the two tall houses beside it: they stay
    MORE = (uv((5906.4, -36.9), (5907.5, -50.0), (5907.8, -54.8), (5914.6, -54.8), (5914.6, -48.0), (5913.0, -48.0), (5913.0, -36.8)),
            uv((5911.5, -33.8), (5923.0, -33.8), (5923.0, -38.0), (5928.6, -38.0), (5928.6, -49.6), (5911.5, -49.6)),
            uv((5927.5, -38.0), (5934.7, -38.0), (5935.2, -54.2), (5929.0, -54.2)))
    GROW = 0.25

    def draw(self, m, d, A):
        fl, up = 280.95, 284.65
        P = gk.ccw(self.P)
        # the roof reaches 1.45 m out to the front and 1.7 m at the sides
        big = uv((5911.7, -34.55), (5911.7, -48.4), (5923.1, -48.4), (5923.1, -34.55))
        roof = gk.gable(big, (0, 1), 286.8, 289.95, 0.0)
        S = gk.sides(P)
        for s in S:
            front = s.n[1] > 0.7
            low = min(self.g(*s.uv(x, 0.5)) for x in (0.3, s.L / 2, s.L - 0.3)) - 0.9
            gz = max(self.g(*s.uv(x, 0.5)) for x in (0.3, s.L / 2, s.L - 0.3))
            wall = roof.under(s, low, 0.16)
            foot = wall.intersection(box(-1, low, 99, fl - 0.05))
            s.plate(m, foot, hue(MASON, (150, 146, 138)), 0.0, 0.07, MASON, 3.0)
            body = wall.intersection(box(-1, fl - 0.05, 99, up))
            wood = wall.intersection(box(-1, up, 99, 400))
            L = s.L
            if front:
                c = L / 2
                ops = [(arch(c - 2.45, fl + 0.95, 1.05, 1.95, 0.18), "fin_piano"), (arch(c, fl - 0.05, 1.0, 2.75, 0.16), "porta"), (arch(c + 2.45, fl + 0.95, 1.05, 1.95, 0.18), "fin_piano")]
                ups = [(rect(x, 285.62, 0.86, 1.3), "fin_tende") for x in (c - 2.55, c, c + 2.55)] + [(rect(c, 287.72, 1.0, 0.95), "fin_doppia")]
            else:
                n = max(1, int(L / 3.3))
                ops = [(arch(L * (i + 0.5) / n, max(fl + 0.95, gz + 0.5), 0.95, 1.7, 0.16), "fin_piano") for i in range(n)] if s.n[0] < 0.5 else []
                ups = [(rect(L * (i + 0.5) / n, 285.5, 0.86, 1.15), "fin_tende") for i in range(n)] if s.n[0] < 0.5 else []
                ups = [u for u in ups if wood.buffer(-0.1).contains(u[0])]
            gk.wall(m, d, A, s, body, ops, WHITE, PLASTER, reveal=0.22)
            gk.wall(m, d, A, s, wood, ups, BROWN, WOOD, reveal=0.12, inside=(60, 34, 28))
            for g, cell in ops:                                      # the cream stone round doors and windows
                x0, z0, x1, z1 = g.bounds
                rim = arch((x0 + x1) / 2, z0 - 0.02, x1 - x0 + 0.44, z1 - z0 + 0.26, 0.24).difference(g)
                s.plate(d, rim, pl(CREAM), 0.0, 0.05)
                if cell != "porta":
                    s.box(d, x0 - 0.34, x1 + 0.34, z0 - 0.16, z0, pl(CREAM), 0.12)
                    self.leaves(d, s, x0 - 0.24, x1 + 0.24, z0, z1 - 0.12, 0.58)
            for g, cell in ups:
                x0, z0, x1, z1 = g.bounds
                s.plate(d, g.buffer(0.1, join_style="mitre").difference(g), hue(WOOD, (56, 32, 26)), 0.0, 0.05, WOOD, 2.0)
                s.box(d, x0 - 0.2, x1 + 0.2, z1 + 0.12, z1 + 0.22, hue(WOOD, (50, 28, 24)), 0.14, mat=WOOD)
                self.leaves(d, s, x0 - 0.1, x1 + 0.1, z0 - 0.04, z1 + 0.04, 0.46)
            # the beam ends under the boards, the ledge over them
            s.box(m, -0.06, L + 0.06, up - 0.02, up + 0.14, hue(WOOD, (56, 32, 26)), 0.12, mat=WOOD)
            for x in np.linspace(0.3, L - 0.3, max(3, int(L / 0.95))):
                s.box(d, x - 0.08, x + 0.08, up - 0.2, up - 0.02, hue(WOOD, (50, 28, 24)), 0.22, mat=WOOD)
            if front:
                self.front(m, d, A, s, fl, up)
        roof.build(m, TILES, ROOF, th=0.22, trim=(52, 40, 36), soffit=(70, 48, 40))
        self.brackets(m, d, S, roof)
        gk.chimney(m, *uv((5919.6, -44.0))[0], 288.0, 290.9, 0.7, 0.7, (150, 96, 76))
        self.wing(m, d, A)

    @staticmethod
    def leaves(d, s, x0, x1, z0, z1, w):
        for a in (x0 - w, x1):
            s.box(d, a, a + w, z0, z1, RED, 0.09, 0.04, METAL)
            h = z1 - z0
            for q0, q1 in ((0.05, 0.62), (0.68, 0.95)) if h > 1.4 else ((0.06, 0.94),):
                for z in np.arange(z0 + q0 * h, z0 + q1 * h - 0.03, 0.075):
                    s.box(d, a + 0.06, a + w - 0.06, z, z + 0.028, (138, 24, 30), 0.1, 0.08, METAL)

    def front(self, m, d, A, s, fl, up):
        c = s.L / 2
        steps(m, s, c - 0.85, c + 0.85, fl - 0.04, 5, 0.155, 0.34, GREEN, (170, 170, 158))
        s.fill(d, A, "nome", box(c - 2.55, up - 0.72, c + 2.55, up - 0.3), 0.012, CUT)
        for x in (c - 1.28, c + 3.55):                            # the menu cases
            s.box(d, x - 0.3, x + 0.3, fl + 1.35, fl + 1.95, (30, 32, 34), 0.08, 0.0, METAL)
            s.fill(d, A, "menu", box(x - 0.25, fl + 1.4, x + 0.25, fl + 1.9), 0.085)
        s.fill(d, A, "targa", box(c + 0.86, fl + 1.35, c + 1.5, fl + 2.15), 0.03)
        s.box(d, c - 1.42, c - 1.26, fl + 1.0, fl + 1.18, RED, 0.12, 0.0, METAL)
        sd = [s.P(c + 0.95, fl + 1.05, 0.06), s.P(c + 2.1, fl + 0.15, 0.55)]      # the handrail
        d.tube(METAL, [d.F.W(*p) for p in sd], 0.02, (180, 184, 186), 6)
        for i, f in enumerate(FLAGS):
            x = 0.12 + (s.L - 0.24) * i / 11
            flagstaff(d, A, s, x, up + 0.3, f, 1.25, h=0.78, tilt=42, turn=0.22 * (1 if i % 3 else -0.6), o=0.12)
        for i, f in enumerate(("f_ch", "f_pd", "f_ti")):
            flagstaff(d, A, s, c - 0.55 + 0.5 * i, 287.0, f, 1.7, h=1.05, tilt=46, turn=(-0.5, 0.05, 0.5)[i], o=0.1)
        for x, t in ((0.0, -1.0), (s.L, 1.0)):
            flagstaff(d, A, s, x, 284.5, "f_sole", 2.7, h=1.7, tilt=38, turn=t * 1.2, o=0.1)
        for x in (c - 3.15, c + 3.05):                            # two red benches
            self.bench(m, s, x, 0.5)
        x, o = s.L + 0.35, 0.4                                    # the bin with the green lid, a pot with a laurel
        p = s.uv(x, o)
        z = self.g(*p)
        W = m.F.W
        m.tube(METAL, [W(*p, z), W(*p, z + 0.78)], 0.2, (150, 154, 156), 12)
        m.tube(METAL, [W(*p, z + 0.78), W(*p, z + 0.98)], 0.21, (60, 160, 60), 12)
        p = s.uv(x + 0.55, -0.1)
        m.tube(METAL, [W(*p, z), W(*p, z + 0.42)], 0.24, (166, 92, 64), 12)
        m.blob("mp_kit_leaf", W(*p, z + 1.1), (0.45, 0.45, 0.75), (48, 74, 38), np.random.default_rng(3), 7)

    def bench(self, m, s, x, o):
        z = self.g(*s.uv(x, o)) + 0.02
        for q in (x - 0.7, x + 0.7):
            s.box(m, q - 0.03, q + 0.03, z, z + 0.44, (50, 52, 54), o + 0.42, o, METAL)
            s.box(m, q - 0.03, q + 0.03, z + 0.4, z + 0.86, (50, 52, 54), o + 0.05, o, METAL)
        for i in range(4):
            s.box(m, x - 0.85, x + 0.85, z + 0.44, z + 0.48, RED, o + 0.12 + 0.11 * i, o + 0.03 + 0.11 * i, METAL)
        for q in (0.56, 0.7, 0.84):
            s.box(m, x - 0.85, x + 0.85, z + q, z + q + 0.1, RED, o + 0.08, o + 0.05, METAL)

    def brackets(self, m, d, S, roof):
        """The struts under the front of the roof and its eaves."""
        col = (56, 34, 28)
        for s in S:
            if abs(s.n[1]) > 0.7 and s.n[1] > 0:
                for x in (0.12, s.L * 0.27, s.L / 2, s.L * 0.73, s.L - 0.12):
                    z = roof.z(s.uv(x, 0.0)) - 0.28
                    beam(m, s.P(x, z, 0.0), s.P(x, z, 1.35), 0.14, 0.18, col, WOOD)
                    beam(d, s.P(x, z - 1.0, 0.04), s.P(x, z - 0.06, 1.05), 0.12, 0.14, col, WOOD)
                    d.box(WOOD, *sorted((s.uv(x, 1.28)[0] - 0.09, s.uv(x, 1.28)[0] + 0.09)), s.uv(x, 1.28)[1] - 0.09, s.uv(x, 1.28)[1] + 0.09, z - 0.3, z - 0.05, hue(WOOD, col))
            elif abs(s.n[0]) > 0.7:
                for x in np.linspace(0.4, s.L - 0.4, 5):
                    z = roof.z(s.uv(x, 1.3)) - 0.3
                    beam(d, s.P(x, z - 0.75, 0.03), s.P(x, z, 1.25), 0.1, 0.12, col, WOOD)

    def wing(self, m, d, A):
        """The white wing to the east with its own roof, the low sheds behind."""
        P = uv((5921.4, -47.9), (5927.3, -48.2), (5927.0, -39.2), (5921.4, -39.2))
        big = uv((5917.6, -49.1), (5928.2, -49.1), (5928.0, -38.3), (5917.6, -38.3))
        Q = gk.ccw(big)
        k = 0.38
        plan = [(Q[i], Q[(i + 1) % 4]) for i in range(4)]
        planes = [(a, b, 287.75, k) for a, b in plan if abs((b - a) @ (0, 1)) < 5 or min(a[0], b[0]) > 25]
        roof = gk.Roof(big, planes, 0.0)
        for s in gk.sides(P):
            if s.n[0] < -0.7:
                continue
            z0 = min(self.g(*s.uv(x, 0.4)) for x in (0.3, s.L - 0.3)) - 0.8
            gz = self.g(*s.uv(s.L / 2, 0.5))
            ops = []
            if s.n[1] > 0.7:
                ops = [(arch(s.L * 0.5, gz + 0.25, 1.15, 2.3, 0.18), "scuri"), (rect(s.L * 0.5, 285.1, 0.95, 1.5), "scuri")]
            elif s.n[0] > 0.7:
                ops = [(rect(s.L * q, 285.2, 0.9, 1.4), "fin_tende") for q in (0.25, 0.7)]
            gk.wall(m, d, A, s, roof.under(s, z0, 0.14), ops, WHITE, PLASTER, reveal=0.16)
            for g, _ in ops:
                s.plate(d, g.buffer(0.16, join_style="mitre").difference(g), pl(CREAM), 0.0, 0.04)
        roof.build(m, TILES, ROOF, th=0.16, trim=(60, 48, 44), soffit=(214, 210, 200))
        for q, zt in ((uv((5927.4, -45.0), (5927.4, -38.6), (5934.3, -38.6), (5934.3, -45.0)), 283.45),
                      (uv((5928.0, -53.8), (5928.0, -45.0), (5934.6, -45.0), (5934.8, -53.8)), 283.1)):
            for s in gk.sides(q):
                gz = self.g(*s.uv(s.L / 2, 0.5))
                ops = [(rect(s.L * 0.5, gz + 0.9, 1.5, 1.1), "fin_blu")] if s.n[1] > 0.7 or s.n[0] > 0.7 else []
                gk.wall(m, d, A, s, box(0, gz - 1.0, s.L, zt - 0.2), ops, WHITE, PLASTER, reveal=0.12)
            slab(m, Polygon(q).buffer(0.35, join_style="mitre"), zt, 0.2, (84, 70, 62), under=(190, 186, 178))


class Atrio(Cosa):
    """The hall: a tiled roof that climbs with the track on green steel posts, the stone platform, the white wall, the gate."""
    AT = (5909.0, -46.0)

    def draw(self, m, d, A):
        zr = lambda v: 284.25 + (-38.0 + 50.0 - v) * 0.168             # the roof's upper face
        x0, x1, v0, v1 = 5.9, 13.2, -5.2, 12.6
        P = [(x0, v0), (15.0, v0), (15.0, 1.4), (x1, 1.4), (x1, v1), (x0, v1)]
        roof = gk.Roof(P, [((x1, v1), (x0, v1), zr(v1), 0.168)], 0.0)
        roof.build(m, TILES, (92, 80, 74), th=0.2, trim=(38, 46, 42), soffit=(206, 184, 130), trim_mat=METAL)
        post = (36, 60, 50)
        for v in (12.2, 8.2, 4.2, 0.2, -4.8):
            z = zr(v) - 0.2
            a, b = self.g(6.4, v), min(self.g(12.8, v), z - 2)
            m.box(METAL, 6.3, 6.5, v - 0.1, v + 0.1, a - 0.3, z, post, skip=("-z", "+z"))
            if v > 2:
                m.box(METAL, 12.5, 12.7, v - 0.1, v + 0.1, b - 0.3, z, post, skip=("-z", "+z"))
            beam(m, (6.2, v, z - 0.14), (13.0 if v > 1.4 else 14.8, v, z - 0.14), 0.12, 0.26, post)
        for u in (6.4, 12.6):
            beam(m, (u, 12.4, zr(12.4) - 0.34), (u, -5.0, zr(-5.0) - 0.34), 0.12, 0.2, post)
        # the platform beside the car and the way up to it
        slope = lambda v: max(self.g(8.0, v) + 0.05, rail_z(v) + 0.62) if v < 1.8 else self.g(8.0, v) + 0.05 + max(0.0, (4.8 - v) / 3.0) * (rail_z(1.8) + 0.62 - self.g(8.0, 1.8) - 0.05)
        V = np.linspace(12.2, -13.5, 27)
        for a, b in zip(V[:-1], V[1:]):
            za, zb = slope(a), slope(b)
            m.face(SMOOTH, (6.55, b, zb), (self.edge(b), b, zb), (self.edge(a), a, za), (6.55, a, za), (0, 0, 1), hue(SMOOTH, (150, 146, 138)), 1.4)
            m.face(CONCRETE, (self.edge(a), a, za - 1.6), (self.edge(b), b, zb - 1.6), (self.edge(b), b, zb), (self.edge(a), a, za), (1, 0, 0), hue(CONCRETE, (160, 156, 148)), 4.0)
            m.face(CONCRETE, (6.55, a, za - 1.6), (6.55, b, zb - 1.6), (6.55, b, zb), (6.55, a, za), (-1, 0, 0), hue(CONCRETE, (160, 156, 148)), 4.0)
        a = V[-1]
        m.face(CONCRETE, (6.55, a, slope(a) - 1.6), (self.edge(a), a, slope(a) - 1.6), (self.edge(a), a, slope(a)), (6.55, a, slope(a)), (0, -1, 0), hue(CONCRETE, (160, 156, 148)), 4.0)
        # the white wall with the posters on the platform's side
        w = Side((6.35, 9.0), (6.35, -5.0))
        g = Polygon([(0, 279.0), (w.L, 280.0), (w.L, zr(-5.0) - 0.45), (0, zr(9.0) - 0.45)])
        for q, h in ((w, g), (Side(w.b, w.a), Polygon([(w.L - x, z) for x, z in g.exterior.coords]))):
            q.panel(m, PLASTER, h, pl(WHITE), 0.08)
        inner = Side((6.43, -5.0), (6.43, 9.0))
        inner = inner if inner.n[0] > 0 else Side(inner.b, inner.a)
        for i, cell in enumerate(("poster_a", "poster_b", "poster_c", "poster_a")):
            v = 6.6 - 3.4 * i
            x = abs(inner.a[1] - v)
            inner.fill(d, A, cell, box(x - 1.0, slope(v) + 1.0, x + 1.0, slope(v) + 2.3), 0.03)
        # the gate on the street: green bars under a yellow rail, the banner of the restaurant over it
        s = Side((13.0, 12.5), (6.4, 12.5))
        for a, b in ((0.35, 3.3), (3.4, 6.4)):
            z = max(self.g(*s.uv(a, 0.1)), self.g(*s.uv(b, 0.1)))
            for q, c in ((z + 1.32, (222, 178, 34)), (z + 0.08, post)):
                s.box(m, a, b, q, q + 0.09, c, 0.03, -0.03, METAL)
            for x in np.arange(a, b + 0.01, 0.12):
                s.box(d, x - 0.012, x + 0.012, z + 0.1, z + 1.34, post, 0.012, -0.012, METAL)
        z = zr(12.6) - 1.15
        s.box(d, 3.0, 6.3, z, z + 0.86, (236, 236, 232), 0.06, 0.0, METAL)
        s.fill(d, A, "vettina", box(3.03, z + 0.03, 6.27, z + 0.83), 0.075)
        # the end of the track
        x, z = on_line(-47.2)
        m.box(CONCRETE, x - 5901.1, x - 5898.9, 2.6, 3.2, z - 1.4, z + 0.75, hue(CONCRETE, (150, 146, 138)), 4.0, skip=("-z",))
        for q in (-0.5, 0.5):
            m.tube(METAL, [m.F.W(x - 5900.0 + q, 2.6, z + 0.5), m.F.W(x - 5900.0 + q, 2.25, z + 0.5)], 0.13, (60, 60, 62), 10)
        # the round sign of the mountain on its post by the entrance
        u, v = 4.9, 16.4
        z = self.g(u, v)
        m.tube(METAL, [m.F.W(u, v, z - 0.3), m.F.W(u, v, z + 4.2)], 0.06, (190, 194, 196), 8)
        f = Side((u + 0.9, v), (u - 0.9, v))
        for q in (f, Side(f.b, f.a)):
            q.fill(d, A, "tondo", box(0, z + 3.3, 1.8, z + 5.1), 0.04, CUT)
        s = f
        s.box(m, 0.06, 1.74, z + 2.55, z + 3.2, (244, 244, 240), 0.03, -0.03, METAL)
        for q in (f, Side(f.b, f.a)):
            q.fill(d, A, "top", box(0.09, z + 2.58, 1.71, z + 3.17), 0.035)

    @staticmethod
    def edge(v):
        """The platform's edge: 1.32 m west of the track's middle, on the forecourt as far as the gate."""
        return on_line(min(v, 1.9) - 50.0)[0] - 5900.0 - 1.32 if v < 1.9 else 12.3 if v > 5 else 9.6 + (v - 1.9) * 0.87


# ------------------------------------------------------------------ the cars
def carrozza(name, y0, y1, line=LINE, base=Cosa, front="fronte"):
    """A car from its lower end y0 to its upper end y1: seven doors in steps, a window over the whole front."""
    F_ = way(y0, y1, line)
    L_ = float(np.hypot(on_line(y0, line)[0] - on_line(y1, line)[0], y0 - y1))
    a, b = on_line(y0, line)[1], on_line(y1, line)[1]

    class Carrozza(base):
        F, AT = F_, (0, 0)

        def outline(self):
            return box(-0.02, -0.02, 0.02, 0.02)

        def prop_outline(self):
            return self.outline()

        def build(self, A, g):
            car(self.m, self.d, A, L_, a, b, front)
    Carrozza.__name__ = name
    return Carrozza


def car(m, d, A, L, za, zb, front="fronte"):
    k = (zb - za) / L
    lo, hi, w, r = 0.62, 3.05, 1.12, 0.96
    top = hi + 0.26
    Z = lambda u, h: za + k * u + h
    lean = 0.26
    white = (255, 255, 255)
    t = A.uv("fianco")
    (u0, v0), (u1, v1) = t[0], t[2]
    # the sides: one picture sheared along the slope
    for sg in (-1, 1):
        T = lambda x: (u0 + (u1 - u0) * x)
        P = [(0, sg * w, Z(0, lo)), (L, sg * w, Z(L, lo)), (L - lean * 0.4, sg * w, Z(L, hi)), (lean, sg * w, Z(lean, hi))]
        m.face(ATLAS, *P, (0, sg, 0), white, uvs=[(T(0), v0), (T(1), v0), (T(1 - lean * 0.4 / L), v1), (T(lean / L), v1)])
        m.face(METAL, (lean, sg * w, Z(lean, hi)), (L - 0.1, sg * w, Z(L, hi)), (L - 0.1, sg * r, Z(L, top)), (lean, sg * r, Z(lean, top)), (0, sg * 0.75, 0.5), CAR_RED)
        n = 7                                                    # the levers at the foot of the doors
        for i in range(n):
            x = 0.55 + (L - 1.2) * (i + 0.86) / n
            d.box(METAL, x - 0.05, x + 0.05, *sorted((sg * w, sg * (w + 0.05))), Z(x, lo + 0.25), Z(x, lo + 0.62), (60, 62, 64))
            x = 0.4 + (L - 0.9) * i / n
            d.box(METAL, x, x + 0.09, *sorted((sg * w, sg * (w + 0.06))), Z(x, lo + 0.75), Z(x, hi - 0.05), (30, 34, 40))
    m.face(METAL, (lean, -r, Z(lean, top)), (L - 0.1, -r, Z(L, top)), (L - 0.1, r, Z(L, top)), (lean, r, Z(lean, top)), (-k, 0, 1), (214, 120, 116))
    m.face(METAL, (0, -w, Z(0, lo)), (0, w, Z(0, lo)), (L, w, Z(L, lo)), (L, -w, Z(L, lo)), (k, 0, -1), (36, 38, 40))
    for end, (x, xt, sg) in enumerate(((0.0, lean, -1), (L, L - 0.1, 1))):
        c = A.uv(front if end == 0 else "retro")
        q = 1 if end == 0 else -1
        m.face(ATLAS, (x, q * w, Z(x, lo)), (x, -q * w, Z(x, lo)), (xt, -q * w, Z(xt, hi)), (xt, q * w, Z(xt, hi)), (sg, 0, 0.1), white, uvs=[c[0], c[1], c[2], c[3]])
        m.face(METAL, (xt, q * w, Z(xt, hi)), (xt, -q * w, Z(xt, hi)), (xt, -q * r, Z(xt, top)), (xt, q * r, Z(xt, top)), (sg, 0, 0), CAR_RED)
        m.box(METAL, *sorted((x, x + sg * 0.12)), -0.95, 0.95, Z(x, lo - 0.02), Z(x, lo + 0.12), (30, 32, 34))
        for v in (-0.72, 0.72):
            y = Z(x, lo + (0.62 if end == 0 else 0.4))
            d.tube(METAL, [d.F.W(x, v, y), d.F.W(x + sg * 0.05, v, y)], 0.085, (232, 230, 220), 12)
    a, b = L, L + 1.25                                           # the open platform for the goods at the upper end
    h = 0.75
    m.box(METAL, a, b, -1.0, 1.0, Z(L, h), Z(L, h + 0.1), (206, 208, 208))
    for v in (-1.0, 0.95):
        m.box(METAL, a, b, v, v + 0.05, Z(L, h + 0.1), Z(L, h + 0.75), (222, 224, 222))
    m.box(METAL, b - 0.05, b, -1.0, 1.0, Z(L, h + 0.1), Z(L, h + 0.95), (222, 224, 222))
    for q in (0.12, 0.88):                                       # the bogies
        x = L * q
        for sg in (-1, 1):
            for e in (-0.8, 0.8):
                z = Z(x + e, 0.3)
                m.tube(METAL, [m.F.W(x + e, sg * 0.5, z), m.F.W(x + e, sg * 0.64, z)], 0.3, (74, 68, 64), 12)
        m.box(METAL, x - 1.3, x + 1.3, -0.45, 0.45, Z(x, 0.2), Z(x, 0.62), (44, 44, 46))
    for x in (L * 0.3, L * 0.7):                                 # what sits on the roof
        m.box(METAL, x - 0.5, x + 0.5, -0.35, 0.35, Z(x, top - 0.05), Z(x, top + 0.22), (200, 200, 196))
    z = Z(L * 0.86, top)
    for v in (-0.45, 0.45):
        d.tube(METAL, [d.F.W(L * 0.86, v, z), d.F.W(L * 0.9, v * 0.7, z + 0.55), d.F.W(L * 0.86, v * 0.6, z + 0.95)], 0.02, (70, 72, 74), 5)
    d.tube(METAL, [d.F.W(L * 0.86, -0.6, z + 0.95), d.F.W(L * 0.86, 0.6, z + 0.95)], 0.025, (70, 72, 74), 5)


CARRO = carrozza("VetturaParadiso", -49.4, -63.2)


# ------------------------------------------------------------------ the stone bridge of the road over the track
class Arco(Cosa):
    """The road's bridge: a round arch of grey stone between the walls of the cutting."""
    AT = (5915.6, -114.4)

    def draw(self, m, d, A):
        F = way(-111.9, -117.0)
        keep, m.F, d.F = (m.F, d.F), F, F
        L = 5.1
        z0, zs = on_line(-111.9)[1], on_line(-117.0)[1]
        half, spring, crown, top = 1.95, 3.0, 4.35, 298.0
        # the two fronts, looking down (north) and up the track
        for x, q, zr in ((0.0, -1, z0), (L, 1, zs)):
            a, b = (x, -q * 4.6), (x, q * 4.6)
            s = Side(a, b)
            s = s if s.n[0] * q > 0 else Side(b, a)
            hole = arch(s.L / 2, zr - 1.0, 2 * half, crown + 1.0 if zr + crown < top - 0.35 else top - 0.35 - zr + 1.0, 1.35)
            g = box(0, zr - 1.2, s.L, top + 0.9).difference(hole)
            s.panel(m, MASON, g, hue(MASON, (142, 138, 128)), 0.0, 3.0)
            ring = arch(s.L / 2, zr - 1.0, 2 * half + 0.9, hole.bounds[3] - hole.bounds[1] + 0.42, 1.55).difference(hole).intersection(box(-9, zr + 1.6, 99, top + 0.4))
            s.plate(m, ring, hue(SMOOTH, (158, 152, 140)), 0.0, 0.08, SMOOTH, 1.0)
            s.box(m, 0, s.L, top + 0.8, top + 0.95, hue(SMOOTH, (170, 166, 156)), 0.1, -0.35, SMOOTH)
            back = Side(s.b, s.a)
            back.panel(m, MASON, box(0, top - 0.4, s.L, top + 0.8), hue(MASON, (142, 138, 128)), 0.35, 3.0)
        # the vault between them
        n = 10
        hz = lambda t, x: (half * math.sin(t), (z0 + (zs - z0) * x / L) + min(crown, top - 0.35 - zs) - 1.35 * (1 - math.cos(t)) * 1.0)
        T = np.linspace(-math.pi / 2, math.pi / 2, n + 1)
        for a, b in zip(T[:-1], T[1:]):
            p, q = hz(a, 0), hz(b, 0)
            r, w = hz(a, L), hz(b, L)
            m.face(MASON, (0, *p), (0, *q), (L, *w), (L, *r), (0, -math.sin((a + b) / 2), -math.cos((a + b) / 2)), hue(MASON, (112, 108, 100)), 3.0)
        for v, q in ((-half, 1), (half, -1)):
            zb, zt = z0 - 1.0, hz(math.pi / 2, 0)[1]
            m.face(MASON, (0, v, zb), (L, v, zs - 1.0), (L, v, zt + zs - z0), (0, v, zt), (0, q, 0), hue(MASON, (112, 108, 100)), 3.0)
        m.F, d.F = keep


# ------------------------------------------------------------------ the steel bridges
def viadotto(name, y0, y1, piers, panel=2.05, depth=1.75, walkway=True, base=Cosa):
    """The riveted bridge under the track from y0 to y1 with its lattice piers at the level's y: two lattice sides, cross
    bars, sleepers' seats, the grating with its railing on the east side."""
    F_ = way(y0, y1)
    L_ = float(np.hypot(on_line(y0)[0] - on_line(y1)[0], y0 - y1))
    zt = lambda u: on_line(y0 + (y1 - y0) * u / L_)[1] - 0.42

    class Ponte(base):
        F, AT = F_, (0, 0)

        def outline(self):
            return box(-0.02, -0.02, 0.02, 0.02)

        def prop_outline(self):
            return self.outline()

        def build(self, A, g):
            m, d, W = self.m, self.d, self.F.W
            n = max(2, int(round(L_ / panel)))
            X = np.linspace(0, L_, n + 1)
            for v in (-0.95, 0.95):
                lattice(m, d, X, zt, v, depth, STEEL)
            for i, x in enumerate(X):
                beam(d, (x, -0.95, zt(x) - 0.12), (x, 0.95, zt(x) - 0.12), 0.1, 0.2, STEEL)
                beam(d, (x, -0.95, zt(x) - depth), (x, 0.95, zt(x) - depth), 0.08, 0.1, STEEL)
                if i < n:
                    e = X[i + 1]
                    p, q = (-0.95, 0.95) if i % 2 else (0.95, -0.95)
                    beam(d, (x, p, zt(x) - depth), (e, q, zt(e) - depth), 0.07, 0.07, STEEL)
            if walkway:                                           # the grating beside the sleepers
                P = lambda x: zt(x) + 0.16
                for a, b in zip(X[:-1], X[1:]):
                    for up, c in ((1, (128, 134, 136)), (-1, (96, 100, 102))):
                        h = 0.0 if up > 0 else -0.05
                        m.face(METAL, (a, 1.3, P(a) + h), (b, 1.3, P(b) + h), (b, 1.95, P(b) + h), (a, 1.95, P(a) + h), (0, 0, up), c)
                    m.face(METAL, (a, 1.95, P(a) - 0.05), (b, 1.95, P(b) - 0.05), (b, 1.95, P(b)), (a, 1.95, P(a)), (0, 1, 0), (110, 116, 118))
                    beam(d, (a, 0.95, zt(a) - 0.1), (a, 1.95, P(a) - 0.04), 0.06, 0.08, STEEL)
                bars_rail(m, d, [(0, 1.93), (L_, 1.93)], lambda u, v: P(u), 1.05, (132, 136, 130), k=1, posts=2 * panel)
            for y in piers:
                u = (y - y0) / (y1 - y0) * L_
                z0 = min(g(*W(u + a, v, 0)[:2]) for a in (-1, 0, 1) for v in (-1.2, 1.2)) + 0.1
                zz = zt(u) - depth - 0.05
                h = zz - z0
                if h > 1.0:
                    lattice_pier(m, d, (u, 0.0), z0, zz, (0.9 + 0.05 * h, 2.0 + 0.14 * h), (0.75, 1.9), STEEL)
            for u, sg in ((0.0, -1), (L_, 1)):                    # the stone heads the bridge lies on
                z0 = min(g(*W(u + sg * 0.6, v, 0)[:2]) for v in (-1.6, 1.6)) - 1.6
                m.box(MASON, *sorted((u - sg * 0.5, u + sg * 1.6)), -1.65, 1.65, z0, zt(u) - depth * 0.55, hue(MASON, (150, 146, 136)), 3.0, skip=("-z",))
    Ponte.__name__ = name
    return Ponte


FERROVIA = viadotto("PonteFerrovia", -183.2, -250.6, (-206.5, -230.5))
PRATO = viadotto("PontePrato", -340.0, -488.0, (-358.0, -378.0, -398.0, -418.0, -438.0, -458.0, -474.0))
# where the level's own deck of concrete and its ballast go
DECKS = [Polygon([(on_line(a)[0] - 6, a), (on_line(a)[0] + 6, a), (on_line(b)[0] + 6, b), (on_line(b)[0] - 6, b)]) for a, b in ((-181.5, -251.5), (-338.5, -492.5))]


# the survey's own walls that stand where the hall and its platform are
OLD_WALLS = Polygon([(5905.0, -37.6), (5913.3, -37.6), (5913.3, -57.0), (5912.6, -62.5), (5905.0, -62.5)])


class Verde(Cosa):
    """The green net on its posts along the first metres of the track, the kerbs of concrete at its sides."""
    AT = (5914.0, -75.0)

    def draw(self, m, d, A):
        F = way(-66.0, -108.0)
        keep, m.F, d.F = (m.F, d.F), F, F
        L = 42.0
        z = lambda u, v: on_line(-66.0 - u)[1] - 0.15
        for v0, v1 in ((-1.75, -1.5), (1.5, 1.75)):
            X = np.linspace(0, L, 15)
            for a, b in zip(X[:-1], X[1:]):
                m.face(CONCRETE, (a, v0, z(a, 0)), (b, v0, z(b, 0)), (b, v1, z(b, 0)), (a, v1, z(a, 0)), (0, 0, 1), hue(CONCRETE, (150, 146, 138)), 4.0)
                for v, q in ((v0, -1), (v1, 1)):
                    m.face(CONCRETE, (a, v, z(a, 0) - 0.5), (b, v, z(b, 0) - 0.5), (b, v, z(b, 0)), (a, v, z(a, 0)), (0, q, 0), hue(CONCRETE, (150, 146, 138)), 4.0)
        m.F, d.F = keep


BASSO = [Stazione, Atrio, CARRO, Arco, Verde]
PONTI = [FERROVIA]
ALTO = [PRATO]
__all__ = ["BASSO", "PONTI", "ALTO", "DECKS", "OLD_WALLS", "carrozza", "viadotto", "Frame", "shapely", "sk", "GLASS"]
