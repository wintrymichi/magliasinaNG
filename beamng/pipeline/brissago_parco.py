"""The park of the larger Brissago island by hand (step "brissago"): the Roman bath with its loggia, the covered walk on stone piers, the
promenade on the lake wall, the southern bastion with the well, the kiosk by the landing stage, the shed on the west shore.
Measured on SWISSIMAGE and swissSURFACE3D; look: free photos (docs/brissago_foto.md)."""
import math

import brissago_kit as bk
import numpy as np
import shapely
from brissago_kit import (CUT, DRY, GHIAIA, GRASS, GREY, IRON, LAKE, MASON, METAL, PALE, PLASTER, SMOOTH, WATER, WOOD, LineString, Polygon, Side, box, cespo, flight, floor, framed, gg, gk,
                          hanging, hue, lathe, onto, pl, sk, statue, sv, tiled_top, wall_line)
from salvatore_kit import GLASS, TILES
from stazioni_kit import arch

SLATE = (128, 130, 130)
MARBLE = (226, 224, 220)

RC, RX, r_uv = framed((-10574.8, 15381.8), (-10552.8, 15397.3))        # u along the lake wall to the north-east, v to the wood
BATH = [(0.0, 0.0), (26.9, 0.0), (27.0, 17.4), (4.2, 18.1), (-0.7, 18.1), (-0.7, 8.4), (0.0, 8.4)]
POOL = box(9.4, 6.9, 17.7, 12.4)                                       # the outer edge of its marble rim
ZL = 198.16


class Bagno(RC):
    """The garden of the Roman bath: walls of dry stone under roof tiles, the lawn round the marble pool, the bronze at its end."""
    P = BATH
    GROW = 0.8
    OLD = [r_uv((-10594.5, 15396.0), (-10594.5, 15389.0), (-10584.0, 15376.5), (-10573.0, 15381.0), (-10580.0, 15400.5))]      # trees the level took for a house

    def draw(self, m, d, A):
        rng = np.random.default_rng(12)
        G = Polygon(BATH)
        paths = shapely.unary_union([box(4.4, 14.0, 25.2, 15.3), box(4.4, 3.5, 25.2, 4.8), box(4.4, 3.5, 6.2, 15.3), box(23.4, 3.5, 25.2, 15.3)])
        beds = [box(6.0, 15.5, 25.8, 17.1), box(5.4, 0.5, 12.2, 2.9), box(18.2, 0.5, 25.6, 2.9)]
        floor(m, G, ZL, 189.5, GRASS, PALE, MASON, DRY, open_=(POOL,))
        sk.m_flat(m, SMOOTH, paths, ZL + 0.02, hue(SMOOTH, SLATE), 2.0)
        for b in beds:
            sk.m_flat(m, SMOOTH, b, ZL + 0.025, hue(SMOOTH, (112, 88, 66)), 2.0)
        self.pool(m, d)
        # the walls: high ones on the wood and at the far end, a low one along the lake
        top = ZL + 2.45
        N = [(4.3, 17.6), (26.7, 17.15)]
        E = [(26.7, 17.15), (26.65, 0.25)]
        wall_line(m, N, ZL - 0.2, top, 0.5, DRY, cap=None)
        wall_line(m, E, ZL - 0.2, top, 0.5, DRY, cap=None, holes=[(0, 3.2, ZL + 0.75, 1.7, 1.25)])
        for a, b in (N, E):
            tiled_top(m, a, b, top, 0.5)
        w = Side(*E)
        for k in range(9):                                                # the grating of the window over the lake
            x = 2.35 + k * 0.21
            w.box(d, x - 0.012, x + 0.012, ZL + 0.75, ZL + 1.4, IRON, 0.02, -0.02, METAL)
        w.box(d, 2.35, 4.05, ZL + 1.38, ZL + 1.42, IRON, 0.02, -0.02, METAL)
        wall_line(m, [(0.25, 0.25), (26.65, 0.25)], ZL - 0.2, ZL + 0.85, 0.5, DRY, cap=(150, 142, 130))
        for a, b in ((5.0, 12.6), (17.8, 25.4)):                          # the low walls of the beds, between them the benches over two steps
            wall_line(m, [(a, 3.2), (b, 3.2)], ZL - 0.2, ZL + 0.32, 0.34, DRY, cap=(156, 148, 136))
        sv.slab(m, box(12.9, 0.5, 17.5, 3.0), ZL + 0.32, 0.5, (150, 146, 138), SMOOTH, tile=2.0)
        sv.slab(m, box(12.9, 3.0, 17.5, 3.4), ZL + 0.16, 0.4, (150, 146, 138), SMOOTH, tile=2.0)
        for x in (12.6, 17.8):
            m.box(MASON, x - 0.35, x + 0.35, 2.8, 3.6, ZL - 0.2, ZL + 0.62, hue(MASON, DRY), 3.0, skip=("-z",))
            m.box(SMOOTH, x - 0.4, x + 0.4, 2.75, 3.65, ZL + 0.62, ZL + 0.7, hue(SMOOTH, (156, 148, 136)), 2.0)
        for x in (14.0, 16.4):
            self.bench(m, x, 1.4, ZL + 0.32)
        self.bench(m, 23.8, 9.5, ZL, True)
        # west: a wall with an opening, the forecourt lies lower
        wall_line(m, [(0.2, 0.25), (0.2, 3.2)], 194.0, ZL + 1.9, 0.45, DRY, cap=(156, 148, 136))
        wall_line(m, [(0.2, 5.4), (0.2, 8.5)], 194.0, ZL + 1.9, 0.45, DRY, cap=(156, 148, 136))
        s = Side((0.0, 5.3), (0.0, 3.3))                                  # looks out to -u
        flight(m, s, 0.0, 2.0, ZL, self.g(-3.6, 4.3) - 0.05)
        for i in range(12):
            u = 6.7 + i * 1.6
            cespo(d, A, u, 16.3 + rng.uniform(-0.2, 0.3), ZL, rng.uniform(0.6, 0.95), rng.uniform(0.9, 1.9), ("cespuglio", "azalea", "cespuglio", "fiorito")[i % 4], rng)
        for u in (6.2, 7.9, 9.6, 11.2, 19.4, 21.0, 22.6, 24.4):
            cespo(d, A, u, 1.7, ZL, 0.55, rng.uniform(0.5, 0.95), ("fiorito", "agave", "cespuglio")[int(rng.integers(3))], rng, 2)
        n = Side((26.6, 17.35), (4.3, 17.6))
        hanging(d, A, Side(n.uv(n.L, -0.5), n.uv(0, -0.5)), 8.0, 21.0, top + 0.1, 1.7, "edera", 0.02, rng)
        self.loggia(m, d, A)
        # the white-topped turret in the lake
        c = r_uv((-10553.0, 15405.6))[0]
        m.box(MASON, c[0] - 1.25, c[0] + 1.25, c[1] - 1.25, c[1] + 1.25, 189.0, 196.1, hue(MASON, DRY), 3.0, skip=("-z", "+z"))
        m.box(SMOOTH, c[0] - 1.45, c[0] + 1.45, c[1] - 1.45, c[1] + 1.45, 196.1, 196.28, hue(SMOOTH, (232, 230, 224)), 2.0)

    def bench(self, m, u, v, z, along=False):
        a, b = (0.24, 0.85) if along else (0.85, 0.24)
        m.box(SMOOTH, u - a, u + a, v - b, v + b, z + 0.38, z + 0.47, hue(SMOOTH, (178, 172, 162)), 2.0)
        for k in (-0.55, 0.55):
            du, dv = (0.0, k) if along else (k, 0.0)
            p, q = (0.18, 0.08) if along else (0.08, 0.18)
            m.box(SMOOTH, u + du - p, u + du + p, v + dv - q, v + dv + q, z, z + 0.38, hue(SMOOTH, (150, 146, 138)), 2.0, skip=("-z", "+z"))

    def pool(self, m, d):
        u0, v0, u1, v1 = POOL.bounds
        mar = hue(SMOOTH, MARBLE)
        inner = POOL.buffer(-0.62, join_style="mitre")
        sv.slab(m, POOL.difference(inner), ZL + 0.12, 0.6, MARBLE, SMOOTH, tile=2.0)
        water, bed = ZL - 0.28, ZL - 1.75
        m.ring(SMOOTH, np.array(inner.exterior.coords)[:-1], bed, ZL - 0.3, hue(SMOOTH, (150, 168, 158)), 2.0, inward=True)
        a, b, c, e = inner.bounds
        for i in range(3):                                                # steps all along both long sides
            z = ZL - 0.55 - 0.36 * i
            for y0, y1 in ((b + 0.36 * i, b + 0.36 * (i + 1)), (e - 0.36 * (i + 1), e - 0.36 * i)):
                m.box(SMOOTH, a, c, y0, y1, bed, z, hue(SMOOTH, (168, 190, 176)), 2.0, skip=("-z", "-u", "+u"))
        F = box(a, b + 1.08, c, e - 1.08)
        n = 8
        for i in range(n):                                                # the chequered floor
            for j in range(4):
                g = box(a + (c - a) * i / n, b + 1.08 + (e - b - 2.16) * j / 4, a + (c - a) * (i + 1) / n, b + 1.08 + (e - b - 2.16) * (j + 1) / 4)
                sk.m_flat(m, SMOOTH, g.intersection(F), bed, hue(SMOOTH, (170, 196, 180) if (i + j) % 2 else (112, 142, 132)), 2.0)
        sk.m_flat(d, bk.ACQUA, inner, water, (150, 190, 176), 2.0)
        z = ZL + 0.12
        u, v = u1 - 0.32, (v0 + v1) / 2                                   # the bronze, green with age
        m.box(SMOOTH, u - 0.26, u + 0.26, v - 0.26, v + 0.26, z, z + 0.24, mar, 2.0, skip=("-z",))
        g = hue(SMOOTH, (92, 128, 106))
        statue(d, u, v, z + 0.24, 1.75, g)
        W = d.F.W
        for q in (-1, 1):                                                 # the garland she holds
            d.tube(SMOOTH, [W(u, v + q * x, z + 0.24 + y) for x, y in ((0.2, 1.05), (0.42, 0.9), (0.5, 0.6), (0.4, 0.3), (0.2, 0.12))], 0.05, g, 5)

    def loggia(self, m, d, A):
        """Open to the pool between piers; a hipped roof of old tiles."""
        u0, u1, v0, v1 = -0.6, 4.1, 8.5, 18.0
        cream = (228, 214, 188)
        zt = ZL + 2.75
        S = gk.sides([(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
        for i, s in enumerate(S):
            ops = [(arch((j + 0.5) * s.L / 4, ZL + 0.02, 1.75, 2.4, rise=0.45), None) for j in range(4)] if i == 1 else [(arch(s.L / 2, ZL + 0.9, 1.2, 1.4, rise=0.25), None)] if i == 0 else []
            gk.wall(m, d, A, s, box(0, 193.5, s.L, zt), ops, cream, zones=[(193.5, ZL - 0.1, DRY, MASON)], reveal=0.35)
            r = Side(s.uv(s.L, -0.35), s.uv(0, -0.35))
            g = box(0, ZL, s.L, zt)
            if ops:
                g = g.difference(shapely.unary_union([shapely.affinity.scale(o, -1, 1, origin=(s.L / 2, 0)) for o, _ in ops]))
            r.panel(m, PLASTER, g, pl((216, 204, 182)))
        sk.m_flat(m, SMOOTH, box(u0, v0, u1, v1), ZL + 0.03, hue(SMOOTH, (168, 128, 104)), 2.0)
        roof = gk.eaves([(u0, v0), (u1, v0), (u1, v1), (u0, v1)], zt - 0.05, 0.42, 0.55)
        roof.build(m, TILES, (178, 104, 78), th=0.16, trim=(120, 84, 64), soffit=(140, 108, 84))
        roof.ridges(d, TILES, (178, 104, 78), 0.09)
        gg.table(d, 1.5, 11.0, ZL + 0.04, 0.0, n=2)
        gg.table(d, 1.5, 15.0, ZL + 0.04, 0.0, n=2)


# ------------------------------------------------------------------ the covered walk
GC, GX, g_uv = framed((-10661.8, 15417.0), (-10677.6, 15379.6))        # u down the walk to the south, v to its left (east, the lawn)


class Pergola(GX):
    """Rough stone piers in two rows, beams of chestnut, flat panels of clouded glass, wisteria hanging into it."""
    AT = (20.0, 0.0)
    L, W = 40.4, 2.3

    def outline(self):
        return box(-0.5, -self.W - 0.3, self.L + 0.5, self.W + 0.3)

    def draw(self, m, d, A):
        rng = np.random.default_rng(9)
        n = 9
        U = np.linspace(0.4, self.L - 0.4, n + 1)
        Z = [max(self.g(u, v) for v in (-self.W, 0, self.W)) for u in U]
        f = np.polyfit(U, Z, 1)                                           # one even slope
        fl = lambda u: float(np.polyval(f, u)) + 0.12
        beam = (104, 84, 66)
        gg.cloth(m, SMOOTH, box(-0.2, -1.7, self.L + 0.2, 1.7), lambda u, v: fl(u), (166, 162, 152), 2.0, 0.6, MASON, DRY)
        for i, u in enumerate(U):
            for v in (-self.W + 0.3, self.W - 0.3):
                g = self.g(u, v)
                m.box(MASON, u - 0.27, u + 0.27, v - 0.27, v + 0.27, g - 0.8, fl(u) + 2.5, hue(MASON, DRY), 3.0, skip=("-z",))
                m.box(SMOOTH, u - 0.33, u + 0.33, v - 0.33, v + 0.33, fl(u) + 2.5, fl(u) + 2.6, hue(SMOOTH, GREY), 2.0)
            sv.beam(m, (u, -self.W - 0.25, fl(u) + 2.7), (u, self.W + 0.25, fl(u) + 2.7), 0.18, 0.2, beam, WOOD)
        for v in (-self.W + 0.3, 0.0, self.W - 0.3):
            sv.beam(m, (-0.2, v, fl(-0.2) + 2.88), (self.L + 0.2, v, fl(self.L + 0.2) + 2.88), 0.14, 0.16, beam, WOOD)
        for i in range(n):
            a, b = U[i] + 0.05, U[i + 1] - 0.05
            for v0, v1 in ((-self.W - 0.1, -0.03), (0.03, self.W + 0.1)):
                for up in (1, -1):
                    P = [(a, v0, fl(a) + 2.98), (b, v0, fl(b) + 2.98), (b, v1, fl(b) + 2.98), (a, v1, fl(a) + 2.98)]
                    m.face("mp_kit_tenda", *P, (0, 0, up), (196, 202, 194)) if up > 0 else d.face(SMOOTH, *[(*p[:2], p[2] - 0.02) for p in P], (0, 0, -1), hue(SMOOTH, (206, 210, 200)), 2.0)
            for v, q in ((self.W - 0.02, 1), (-self.W + 0.02, -1)):
                if rng.random() < 0.62:
                    s = Side((b, v), (a, v)) if q > 0 else Side((a, v), (b, v))
                    z = (fl(a) + fl(b)) / 2 + 2.85
                    for r in (s, Side(s.b, s.a)):
                        r.fill(d, A, "glicine", box(0.2, z - rng.uniform(0.7, 1.3), s.L - 0.2, z + 0.15), 0.004, CUT)


HC, HX, _ = framed((-10661.9, 15426.6), (-10656.5, 15441.6))           # u to the north, v to the lake


class Capanna(HX):
    """The long shed on the west shore, open to the walk, brown sheet on stone walls."""
    AT = (8.0, 2.4)
    H = [(0.0, 0.2), (15.9, 0.2), (15.9, 4.8), (0.0, 4.8)]

    def outline(self):
        return Polygon(self.H).buffer(1.2)

    def draw(self, m, d, A):
        S = gk.sides(self.H)
        zg = max(self.g(u, 0.0) for u in (1, 8, 15)) + 0.05
        lo = min(self.g(u, 5.0) for u in (1, 8, 15)) - 1.0
        zt = zg + 2.35
        roof = gk.Roof(self.H, [((15.9, 4.8), (0.0, 4.8), zt, 0.14)], 0.5)
        for i, s in enumerate(S):
            if i == 0:                                                    # posts towards the walk
                for x in np.linspace(0.2, s.L - 0.2, 6):
                    s.box(m, x - 0.1, x + 0.1, zg - 0.6, roof.z(s.uv(x)) - 0.1, hue(WOOD, (112, 90, 70)), 0.0, -0.2, WOOD)
                continue
            gk.wall(m, d, A, s, roof.under(s, lo), [], DRY, MASON)
            r = Side(s.uv(s.L, -0.3), s.uv(0, -0.3))
            r.panel(m, MASON, roof.under(r, zg - 0.3), hue(MASON, DRY), 0.0, 3.0)
        sk.m_flat(m, SMOOTH, Polygon(self.H), zg, hue(SMOOTH, (160, 154, 144)), 2.0)
        roof.build(m, gk.SHEET, (112, 78, 66), th=0.1, trim=(90, 66, 56), soffit=(128, 104, 84))


# ------------------------------------------------------------------ the promenade
SHORE = [(-10674.5, 15342.0), (-10669.0, 15349.0), (-10664.0, 15358.0), (-10659.0, 15366.0), (-10652.0, 15373.5), (-10645.0, 15378.5), (-10638.0, 15381.8), (-10632.0, 15383.6), (-10622.4, 15384.3),
         (-10613.3, 15382.7), (-10607.0, 15380.8), (-10599.0, 15379.2), (-10590.0, 15379.0), (-10581.5, 15380.0), (-10576.5, 15382.2)]
_, LX, l_uv = framed((-10630.0, 15390.0), (-10629.0, 15390.0))


def smooth(P, k=6):
    """The points of a soft line through P (Catmull-Rom)."""
    P = np.array([2 * np.array(P[0]) - P[1], *P, 2 * np.array(P[-1]) - P[-2]], float)
    out = []
    for a, b, c, e in zip(P[:-3], P[1:-2], P[2:-1], P[3:]):
        for t in np.arange(k) / k:
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - e) * t ** 2 + (3 * b - a - 3 * c + e) * t ** 3))
    return np.array([*out, P[-2]])


class Lungolago(LX):
    """The curved promenade on the lake: slabs, the wall of rubble with its coping; palms stand behind it (step)."""
    AT = (0.0, 0.0)
    Z = 194.99
    LINE = smooth(l_uv(*SHORE))
    PAVED = LineString(LINE).buffer(3.1, single_sided=True, join_style="round").buffer(0.02)

    def outline(self):
        return self.PAVED.buffer(0.3)

    def draw(self, m, d, A):
        L = self.LINE
        sk.m_flat(m, SMOOTH, self.PAVED, self.Z, hue(SMOOTH, (150, 148, 146)), 2.0)
        run = np.r_[0, np.cumsum(np.hypot(*np.diff(L, axis=0).T))]
        off = lambda o: sk._offset(L, o, closed=False)                    # o > 0: to the right, out over the lake
        A0, A1, B0, B1 = off(-0.28), off(0.28), off(-0.34), off(0.34)
        zt = self.Z + 0.42
        F = off(0.6)
        c, k = hue(MASON, DRY), hue(SMOOTH, PALE)
        for i in range(len(L) - 1):
            j = i + 1
            e = (L[j] - L[i]) / np.hypot(*(L[j] - L[i]))
            n = np.array([e[1], -e[0]])
            uvs = lambda z0, z1, T: [(run[i] / T, z0 / T), (run[j] / T, z0 / T), (run[j] / T, z1 / T), (run[i] / T, z1 / T)]
            m.face(MASON, (*F[i], 189.5), (*F[j], 189.5), (*A1[j], zt), (*A1[i], zt), (*n, 0.06), c, uvs=uvs(189.5, zt, 3.0))
            m.face(MASON, (*A0[i], self.Z - 0.2), (*A0[j], self.Z - 0.2), (*A0[j], zt), (*A0[i], zt), (*-n, 0), c, uvs=uvs(self.Z, zt, 3.0))
            m.face(SMOOTH, (*B0[i], zt + 0.1), (*B0[j], zt + 0.1), (*B1[j], zt + 0.1), (*B1[i], zt + 0.1), (0, 0, 1), k, 2.0)
            for X, q in ((B0, -1), (B1, 1)):
                m.face(SMOOTH, (*X[i], zt), (*X[j], zt), (*X[j], zt + 0.1), (*X[i], zt + 0.1), (*(q * n), 0), k, 2.0)
        E = LineString(L)
        for s in np.arange(4.0, E.length - 2, 1.5):                       # the grey joints across the paving
            p, q = np.array(E.interpolate(s - 0.1).coords[0]), np.array(E.interpolate(s + 0.1).coords[0])
            t = (q - p) / np.hypot(*(q - p))
            n = np.array([-t[1], t[0]])
            a, b = p + n * 0.35, p + n * 3.0
            g = Polygon([a - t * 0.025, a + t * 0.025, b + t * 0.025, b - t * 0.025])
            sk.m_flat(d, SMOOTH, g, self.Z + 0.012, hue(SMOOTH, (116, 114, 110)), 2.0)


# ------------------------------------------------------------------ the southern bastion
BC, BX, b_uv = framed((-10730.2, 15289.3), (-10711.7, 15301.0))
BAST = b_uv((-10730.2, 15289.3), (-10711.7, 15301.0), (-10708.7, 15306.6), (-10710.2, 15311.2), (-10719.9, 15315.6), (-10739.3, 15303.1))


class Bastione(BC):
    """The walled terrace over the lake at the southern tip: a ring of slabs round the lawn, the well in the middle, stone benches."""
    P = BAST
    GROW = 0.6
    Z = 198.28

    def draw(self, m, d, A):
        rng = np.random.default_rng(3)
        G = Polygon(gk.ccw(BAST))
        c = G.centroid
        lawn = G.buffer(-3.0, join_style="round")
        floor(m, G, self.Z, 189.0, SMOOTH, (166, 164, 158), MASON, DRY, open_=(lawn,))
        sk.m_flat(m, GRASS, lawn, self.Z - 0.02, PALE, 2.0)
        P = gk.ccw(BAST)
        inner = gk.ccw(np.array(Polygon(P).buffer(-0.24, join_style="mitre").exterior.coords)[:-1])
        for i in range(len(P)):                                           # the parapet, open to the park in the north
            s = Side(inner[i], inner[(i + 1) % len(inner)])
            mid = s.uv(s.L / 2)
            if s.n[1] > 0.8 and s.L > 15:                                 # the side of the park: a gap for the path
                a, b = s.L * 0.5 - 1.3, s.L * 0.5 + 1.3
                wall_line(m, [s.a, s.uv(a)], self.Z - 0.2, self.Z + 0.75, 0.48, DRY)
                wall_line(m, [s.uv(b), s.b], self.Z - 0.2, self.Z + 0.75, 0.48, DRY)
                for x in (a, b):
                    p = s.uv(x)
                    m.box(MASON, p[0] - 0.36, p[0] + 0.36, p[1] - 0.36, p[1] + 0.36, self.Z - 0.2, self.Z + 1.25, hue(MASON, DRY), 3.0, skip=("-z",))
                    m.box(SMOOTH, p[0] - 0.42, p[0] + 0.42, p[1] - 0.42, p[1] + 0.42, self.Z + 1.25, self.Z + 1.35, hue(SMOOTH, PALE), 2.0)
                continue
            wall_line(m, [s.a, s.b], self.Z - 0.2, self.Z + 0.75, 0.48, DRY)
            if s.L > 6:
                q = mid - s.n * 1.0
                with onto(m, q - s.d, q + s.d):
                    Bagno.bench(self, m, 1.0, 0.0, self.Z)
        u, v = c.x, c.y                                                   # the well
        k = np.arange(14) * 2 * math.pi / 14
        ring = lambda r: [(u + r * math.cos(t), v + r * math.sin(t)) for t in k]
        sv.slab(m, Polygon(ring(1.75)), self.Z + 0.14, 0.4, (172, 168, 160), SMOOTH, tile=2.0)
        m.ring(SMOOTH, ring(0.95), self.Z, self.Z + 0.95, hue(SMOOTH, (170, 164, 154)), 2.0)
        m.ring(SMOOTH, ring(0.7), self.Z + 0.3, self.Z + 0.95, hue(SMOOTH, (120, 116, 108)), 2.0, inward=True)
        sk.m_flat(m, SMOOTH, Polygon(ring(1.05), [ring(0.7)[::-1]]), self.Z + 1.0, hue(SMOOTH, (186, 180, 170)), 2.0)
        m.ring(SMOOTH, ring(1.05), self.Z + 0.9, self.Z + 1.0, hue(SMOOTH, (186, 180, 170)), 2.0)
        sk.m_flat(d, WATER, Polygon(ring(0.7)), self.Z + 0.35, (255, 255, 255))
        W = d.F.W
        for q in (-1, 1):
            d.tube(METAL, [W(u + q * 0.85, v, self.Z + 0.95), W(u + q * 0.8, v, self.Z + 2.2), W(u + q * 0.35, v, self.Z + 2.65), W(u, v, self.Z + 2.75)], 0.035, IRON, 5)
        d.tube(METAL, [W(u, v, self.Z + 2.7), W(u, v, self.Z + 1.7)], 0.012, IRON, 4)
        lathe(d, METAL, u, v, [(0.12, self.Z + 1.4), (0.16, self.Z + 1.7)], (120, 124, 126), 8)
        for t in np.linspace(0.3, 6.0, 9):
            p = (c.x + 4.2 * math.cos(t), c.y + 2.6 * math.sin(t))
            cespo(d, A, *p, self.Z - 0.05, 0.5, 0.7, ("azalea", "fiorito", "cespuglio")[int(rng.integers(3))], rng, 2)


# ------------------------------------------------------------------ by the landing stage
KC, KX, k_uv = framed((-10638.9, 15469.0), (-10631.9, 15475.1))


class Chiosco(KC):
    """The kiosk: a counter under a wide roof of sheet, light and dark strips."""
    P = [(0.0, 0.0), (9.3, 0.0), (9.3, 6.9), (0.0, 6.9)]
    GROW = 2.0
    OLD = [k_uv((-10636.5, 15485.0), (-10628.5, 15475.0), (-10639.0, 15465.5), (-10650.0, 15474.0), (-10646.0, 15482.0))]

    def draw(self, m, d, A):
        zg = max(self.g(u, v) for u in (0.5, 5, 9) for v in (0.5, 3.5, 6.5)) + 0.06
        zt = zg + 2.75
        gg.cloth(m, SMOOTH, box(-0.2, -0.2, 9.5, 7.1), lambda u, v: zg, (168, 162, 150), 5.0, 1.4, MASON, DRY)
        n = 12
        z = lambda v: zt + 0.05 * v
        for i in range(n):
            a, b = 9.7 * i / n - 0.2, 9.7 * (i + 1) / n - 0.2
            P = [(a, -0.3, z(-0.3)), (b, -0.3, z(-0.3)), (b, 7.2, z(7.2)), (a, 7.2, z(7.2))]
            m.face(gk.SHEET, *P, (0, -0.05, 1), hue(gk.SHEET, (212, 214, 212) if i % 2 else (124, 130, 134)), 4.0)
            d.face(METAL, *[(*p[:2], p[2] - 0.12) for p in P], (0, 0, -1), (214, 208, 196))
        for v in (-0.3, 7.2):
            m.box(METAL, -0.2, 9.5, v - 0.03, v + 0.03, z(v) - 0.14, z(v) + 0.02, (150, 154, 156))
        for u in (-0.2, 9.5):
            sv.beam(m, (u, -0.3, z(-0.3) - 0.06), (u, 7.2, z(7.2) - 0.06), 0.06, 0.16, (150, 154, 156))
        for u in (0.2, 3.2, 6.2, 9.1):
            for v in (0.1, 6.8):
                m.box(METAL, u - 0.06, u + 0.06, v - 0.06, v + 0.06, zg, z(v) - 0.1, (120, 126, 130), skip=("-z", "+z"))
        m.box(WOOD, 4.6, 8.9, 4.2, 6.6, zg, zt - 0.1, hue(WOOD, (150, 124, 98)), 2.0, skip=("-z",))
        s = Side((4.6, 4.2), (8.9, 4.2))
        s.fill(d, A, "vetro", box(0.3, zg + 1.05, 3.9, zg + 2.2), 0.02)
        s.box(m, 0.1, 4.2, zg + 0.98, zg + 1.05, hue(WOOD, (120, 96, 74)), 0.45, 0.0, WOOD)
        s.fill(d, A, "orto", box(1.35, zg + 2.24, 2.85, zg + 2.62), 0.03)
        for u, v, t in ((1.5, 1.6, 0.2), (1.8, 4.6, 0.9), (4.2, 1.8, 0.5), (7.4, 1.5, 1.1)):
            gg.table(d, u, v, zg + 0.01, t)
        W = (u, v) = (10.6, -4.2)                                         # the small round pond beside it
        ring = lambda r: [(u + r * math.cos(t), v + r * math.sin(t)) for t in np.arange(16) * math.pi / 8]
        g = self.g(*W)
        m.ring(MASON, ring(1.35), g - 0.4, g + 0.32, hue(MASON, DRY), 3.0)
        sk.m_flat(m, SMOOTH, Polygon(ring(1.42), [ring(1.02)[::-1]]), g + 0.34, hue(SMOOTH, PALE), 2.0)
        sk.m_flat(d, WATER, Polygon(ring(1.05)), g + 0.24, (255, 255, 255))


class Vasca(LX):
    """The little fountain on the lawn before the villa's forecourt."""
    AT = l_uv((-10608.3, 15472.4))[0]

    def draw(self, m, d, A):
        u, v = self.AT
        z = self.g(u, v)
        c = hue(SMOOTH, (196, 192, 182))
        lathe(m, SMOOTH, u, v, [(1.15, z - 0.4), (1.15, z + 0.42), (1.25, z + 0.46), (1.25, z + 0.54), (1.0, z + 0.54), (0.98, z + 0.3)], c, 16)
        lathe(d, WATER, u, v, [(1.0, z + 0.44), (0.0, z + 0.445)], (255, 255, 255), 16)
        lathe(m, SMOOTH, u, v, [(0.16, z), (0.11, z + 0.9), (0.5, z + 1.08), (0.52, z + 1.14), (0.0, z + 1.1)], c, 10)


class Ghiaia(LX):
    """The paths the level had in asphalt: gravel, as they are."""
    AT = (0.0, 0.0)
    TAKES = ("mp_road_asphalt", "mp_hard_asphalt", "mp_path_paved")
    parts = ()

    def draw(self, m, d, A):
        for X in self.parts:
            for t in X:
                m.tri(GHIAIA, [tuple(p) for p in t], (0, 0, 1), [(p[0] / 3.0, p[1] / 3.0) for p in t], (255, 255, 255))


# the fan palms: the row behind the promenade, the lawn, the terraces, the grove (level x, y, height)
PALMS = [(-10667.6, 15362.6, 7.5), (-10662.4, 15371.0, 7.0), (-10657.4, 15376.4, 8.0), (-10651.0, 15381.2, 7.0), (-10643.6, 15385.4, 7.5), (-10635.6, 15388.0, 8.0), (-10627.4, 15389.2, 7.0),
         (-10620.6, 15388.6, 7.5), (-10613.6, 15387.2, 7.0), (-10606.6, 15385.2, 6.5), (-10620.4, 15459.4, 6.0), (-10613.6, 15468.4, 5.5), (-10632.0, 15447.6, 6.0), (-10606.2, 15469.8, 6.5),
         (-10611.4, 15452.8, 5.0), (-10544.6, 15482.6, 6.0), (-10614.6, 15477.6, 5.5), (-10621.8, 15435.0, 7.0), (-10618.6, 15432.4, 8.5), (-10615.4, 15434.8, 6.5), (-10612.8, 15430.4, 7.5),
         (-10617.0, 15428.2, 9.0), (-10621.6, 15429.6, 8.0), (-10625.6, 15431.4, 7.0), (-10613.4, 15425.6, 8.5), (-10619.8, 15424.6, 7.5), (-10733.6, 15310.8, 6.5), (-10703.8, 15318.2, 7.0)]

PARCO = (Bagno, Pergola, Capanna, Lungolago, Bastione, Chiosco, Vasca, Ghiaia)
__all__ = ["GLASS", "LAKE", "PALMS", "PARCO"]
