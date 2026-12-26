"""The lower station of the Monte Tamaro gondola at Rivera (step "rivera"): the low house of brown ribbed sheets under a
folded roof, the red tower with the name, the open hall where the cabins turn; the roofed bus stop, the flags, the
bollards and the picnic tables round it. The roof is the survey's (0.5 m), looks from free photos (docs/rivera_foto.md).

Its own axes on the frame: s along the ridges to the north-east, n across them to the north-west, from the corner by the
road."""
import itertools
import math

import gottardo_kit as gk
import numpy as np
import rivera_linea as rl
import shapely
import stazioni_kit as sk
from gottardo_kit import METAL, PLASTER, hue
from rivera_kit import LAMIERA, WHITE, Casa, Cosa, strut, torus, uv
from shapely.geometry import LineString, Point, Polygon, box
from stazioni_kit import Side, rect

P0 = np.array(uv((3647.6, 15091.0))[0])
T, N = np.array([0.853, 0.522]), np.array([-0.522, 0.853])
FOLDS = np.array([(-1.0, 478.72), (0, 478.9), (4.9, 478.0), (9.7, 479.3), (14.3, 478.0), (19.2, 479.3), (24.0, 478.0), (28.8, 479.3), (33.6, 478.0), (38.5, 479.2), (40, 479.6)])
BANDS = shapely.unary_union([box(0, 0, 14.2, 4.95), box(-5.1, 4.9, 14.2, 14.25), box(-14.8, 14.2, 14.2, 33.7), box(-5.2, 33.65, 4.2, 38.5)])
TOWER = [(3638.0, 15109.7), (3642.3, 15112.3), (3639.2, 15117.4), (3634.9, 15114.7)]
TAUPE, GREY, BEAM, RED = (112, 102, 92), (138, 138, 134), (170, 176, 180), (146, 32, 40)
HALL = (17.6, 32.8)                       # the open front, along n


def zr(n):
    return np.interp(n, FOLDS[:, 0], FOLDS[:, 1])


def sn(p):
    """(s, n) of the station as a point of the frame."""
    return tuple(P0 + p[0] * T + p[1] * N)


def back(p):
    q = np.asarray(p, float) - P0
    return float(q @ T), float(q @ N)


class Stazione(Casa):
    P = tuple(sn(p) for p in np.array(shapely.geometry.polygon.orient(BANDS.simplify(0.06)).exterior.coords)[:-1])
    ZLO, ZHI = 468.0, 492.0

    def outline(self):
        return Polygon(self.P).buffer(1.6)

    def profile(self, s, z0, drop=0.3):
        """The wall of the Side s up to the folded roof."""
        a, b = back(s.a)[1], back(s.b)[1]
        x = [0.0, *sorted((f - a) / (b - a) * s.L for f in FOLDS[:, 0] if min(a, b) < f < max(a, b)), s.L] if abs(b - a) > 0.3 else [0.0, s.L]
        top = [(q, float(zr(a + (b - a) * q / s.L)) - drop) for q in x]
        return Polygon([(0, z0), (s.L, z0), *top[::-1]])

    def draw(self, m, d, A):
        S = gk.sides(self.P)
        lo = min(self.low(s) for s in S)
        zb = lo + 0.62                                            # the floor beam, one level round the house
        for s in S:
            self.front(m, d, A, s, zb, lo)
        self.roof(m)
        self.tower(m, d, A)
        self.hall(m, d, A, zb)

    def front(self, m, d, A, s, zb, lo):
        n = s.n @ N, s.n @ T
        a = back(s.a)
        shape = self.profile(s, lo - 1.2)
        s.panel(m, PLASTER, shape.intersection(box(0, 0, s.L, zb)), hue(PLASTER, (70, 68, 66)), -0.22)
        body = shape.intersection(box(0, zb, s.L, 999))
        ops, name = [], None
        if n[0] < -0.9 and a[1] < 1:                               # the gable by the road: the big picture
            s.fill(m, A, "cartello", box(0.05, zb, s.L - 0.05, 478.55), 0.09)
            s.rims(m, METAL, box(0, zb, s.L, 478.6), GREY, 0.0, 0.09)
            name = "cartello"
        elif n[1] < -0.9 and a[1] > 30 and s.L > 10:               # the open hall
            h0, h1 = sorted((a[1] - HALL[0], a[1] - HALL[1]))
            ops = [(box(max(h0, 0.4), zb + 0.02, min(h1, s.L - 0.4), 477.15), None)]
        elif n[1] < -0.9 and s.L > 3:
            ops = [(rect(s.L * 0.62, zb + 1.0, 2.6, 1.25), "scuro")]
        elif n[0] < -0.9 and s.L > 4 and s.L < 7:
            ops = [(rect(1.7, zb + 1.7, 1.7, 0.7), "basculante")]
        elif n[1] > 0.9 and s.L > 20:                             # to the meadow: tickets, doors
            ops = [(rect(6.0, zb, 3.2, 2.5), "cassa"), (rect(11.0, zb + 0.9, 3.4, 1.5), "scuro"), (rect(17.0, zb, 2.0, 2.3), "porta_t"), (rect(23.5, zb + 0.9, 3.4, 1.5), "scuro"),
                   (rect(29.6, zb + 0.9, 3.0, 1.5), "scuro")]
        low = float(min(p[1] for p in shape.exterior.coords if p[1] > zb + 1))
        clear = box(0.12, 476.86, s.L - 0.12, min(low - 0.12, 477.62))
        hole = shapely.unary_union([g for g, _ in ops]) if ops else Polygon()
        if name is None:
            gap = clear.difference(hole.buffer(0.02))
            s.panel(m, LAMIERA, body.intersection(box(0, zb, s.L, 476.75)).difference(hole), TAUPE, 0.0, 2.0)
            s.panel(m, METAL, body.intersection(box(0, 476.75, s.L, 999)).difference(gap).difference(hole), GREY, 0.02)
            for g in getattr(gap, "geoms", [gap]):
                if g.geom_type == "Polygon" and g.area > 0.1:
                    s.fill(m, A, "nastro", g, -0.05)
            for x in np.arange(1.2, s.L - 0.4, 1.25):
                if gap.contains(Point(x, 477.1)):
                    s.box(d, x - 0.03, x + 0.03, 476.86, clear.bounds[3], GREY, 0.02, -0.05, METAL)
        for g, cell in ops:
            s.rims(m, METAL, box(*g.buffer(1).bounds).difference(g), GREY, -0.2, 0.0, holes_only=True)
            if cell:
                s.fill(m, A, cell, g, -0.2)
                s.plate(d, g.buffer(0.1, join_style="mitre").difference(g), BEAM, 0.0, 0.05, METAL)
        s.box(m, -0.12, s.L + 0.12, zb - 0.16, zb + 0.06, BEAM, 0.14, -0.22, METAL)
        k = max(1, round(s.L / 5.0))
        for x in np.linspace(0, s.L, k + 1):
            if name and 0.1 < x < s.L - 0.1 or any(abs(x - g.centroid.x) < (g.bounds[2] - g.bounds[0]) / 2 for g, _ in ops):
                continue
            q = shape.intersection(box(x - 0.09, zb, x + 0.09, 999))
            if not q.is_empty:
                s.box(m, x - 0.09, x + 0.09, lo - 0.5, q.bounds[3], BEAM, 0.12, 0.0, METAL)

    def roof(self, m, over=0.55):
        R = BANDS.simplify(0.06).buffer(over, join_style="mitre")
        for (n0, _), (n1, _) in itertools.pairwise(FOLDS):
            piece = R.intersection(box(-99, n0, 99, n1))
            for g in getattr(piece, "geoms", [piece]):
                if g.geom_type != "Polygon" or g.area < 0.02:
                    continue
                k = (zr(n1) - zr(n0)) / (n1 - n0)
                nn = np.array([*(-k * N), 1.0])
                for t in shapely.constrained_delaunay_triangles(g).geoms:
                    c = np.array(t.exterior.coords)[:3]
                    for dz, sg, col in ((0.0, 1, (150, 140, 126)), (-0.36, -1, (96, 92, 88))):
                        m.tri(gk.SHEET, [m.F.W(*sn(p), float(zr(p[1])) + dz) for p in c], sg * nn, [(p[0] / 4, p[1] / 4) for p in c], hue(gk.SHEET, col))
                for s in np.arange(-14, 14, 4.8):                 # the joints of the sheets
                    j = LineString([(s, n0), (s, n1)]).intersection(g)
                    if j.length > 1:
                        (a, b) = j.coords[0], j.coords[-1]
                        strut(m, (*sn(a), float(zr(a[1])) + 0.01), (*sn(b), float(zr(b[1])) + 0.01), 0.03, (126, 118, 108), 4)
        c = np.array(shapely.geometry.polygon.orient(R).exterior.coords)
        for p, q in itertools.pairwise(c):                           # the fascia
            cut = [0.0, *sorted((f - p[1]) / (q[1] - p[1]) for f in FOLDS[:, 0] if min(p[1], q[1]) + 1e-3 < f < max(p[1], q[1]) - 1e-3), 1.0]
            for a, b in itertools.pairwise(cut):
                u, v = p + a * (q - p), p + b * (q - p)
                e = (q - p) / np.linalg.norm(q - p)
                o = e[1] * T - e[0] * N
                z0, z1 = float(zr(u[1])), float(zr(v[1]))
                m.quad(METAL, [m.F.W(*sn(u), z0 - 0.4), m.F.W(*sn(v), z1 - 0.4), m.F.W(*sn(v), z1 + 0.05), m.F.W(*sn(u), z0 + 0.05)], (*o, 0), [(0, 0)] * 4, GREY)

    def tower(self, m, d, A):
        P = gk.ccw(uv(*TOWER))
        w = gk.sides(P)
        e = np.array(uv((3638.0, 15109.7), (3634.9, 15114.7)))
        W = Side(e[1], e[0])
        dist = lambda p: abs((np.asarray(p) - W.a) @ W.n)
        far = max(dist(p) for p in P)
        z = lambda p: 489.6 - 2.4 * dist(p) / far
        for s in w:
            a, b = z(s.a), z(s.b)
            shape = Polygon([(0, 477.6), (s.L, 477.6), (s.L, b), (0, a)])
            band = box(0, 482.5, s.L, 486.0)
            s.panel(m, LAMIERA, shape.difference(band), RED, 0.0, 2.0)
            s.panel(m, METAL, band, (232, 232, 228), 0.02)
            s.fill(d, A, "logo", box(s.L / 2 - 2.35, 483.1, s.L / 2 + 2.35, 485.3), 0.04)
            s.plate(m, Polygon([(-0.06, a - 0.1), (s.L + 0.06, b - 0.1), (s.L + 0.06, b + 0.08), (-0.06, a + 0.08)]), (120, 30, 36), 0.0, 0.06, METAL)
        c = [m.F.W(*p, z(p)) for p in P]
        n = np.cross(c[1] - c[0], c[2] - c[0])
        m.quad(METAL, c, n * np.sign(n[2]), [(0, 0)] * 4, (164, 60, 56))

    def hall(self, m, d, A, zb):
        """Where the cabins turn: a dark room open to the south-west, the big wheel, cabins on both ropes."""
        s0, s1, (n0, n1) = -14.7, -1.0, HALL
        dark = (46, 46, 48)
        q = lambda s, n, z: m.F.W(*sn((s, n)), z)
        m.quad(PLASTER, [q(s0, n0 - 1, zb), q(s1, n0 - 1, zb), q(s1, n1 + 0.5, zb), q(s0, n1 + 0.5, zb)], (0, 0, 1), [(0, 0), (3, 0), (3, 4), (0, 4)], hue(PLASTER, (112, 110, 106)))
        for a, b, o in (((s1, n0 - 1), (s1, n1 + 0.5), -T), ((s0, n0 - 1), (s1, n0 - 1), N), ((s0, n1 + 0.5), (s1, n1 + 0.5), -N)):
            m.quad(LAMIERA, [q(*a, zb), q(*b, zb), q(*b, 478.6), q(*a, 478.6)], (*o, 0), [(0, 0), (6, 0), (6, 2), (0, 2)], dark)
        c = np.array([*sn((-4.2, 24.6)), zb + 3.45])
        torus(d, c, (0, 0, 1), rl.GAUGE / 2, 0.11, (188, 176, 60), k=20, q=5)
        for i in range(4):
            a = i * math.pi / 4
            v = np.array([math.cos(a), math.sin(a), 0]) * rl.GAUGE / 2
            strut(d, c - v, c + v, 0.06, (150, 146, 80), 4)
        strut(d, (*c[:2], zb + 3.0), (*c[:2], 478.2), 0.22, (92, 96, 98), 8)
        for k in (-1, 1):
            n = 24.6 + k * rl.GAUGE / 2
            strut(d, (*sn((-14.9, n)), zb + 3.45), (*sn((-4.2, n)), zb + 3.45), 0.035, (60, 60, 60), 4)
            for s in (-12.6, -9.2) if k > 0 else (-7.4,):
                p = np.array([*sn((s, n)), zb + 3.45])
                rl.cabin(d, p, T, METAL)


class Fermata(Cosa):
    """What stands before the station: the roofed stop on the island, the ticket machine, the bollards along the lane, flags."""
    AT = uv((3645.0, 15083.0))[0]

    def draw(self, m, d, A):
        a, b = np.array(uv((3645.6, 15079.6), (3658.6, 15081.3)))
        e = (b - a) / np.linalg.norm(b - a)
        f = np.array([-e[1], e[0]])
        L = float(np.linalg.norm(b - a))
        z = max(self.g(*(a + t * (b - a))) for t in (0, 0.5, 1)) + 0.02
        dark = (52, 44, 46)
        W = m.F.W
        at = lambda s, o, h: W(*(a + s * e + o * f), z + h)
        for s in np.linspace(0.6, L - 0.6, 4):                    # posts and the arms they carry the roof with
            m.tube(METAL, [at(s, 0.55, -0.4), at(s, 0.55, 2.75)], 0.09, dark, 6)
            m.tube(METAL, [at(s, 0.55, 2.55), at(s, -2.3, 3.0)], 0.06, dark, 5)
        for o0, h0, o1, h1 in ((0.95, 2.72, -2.6, 3.12),):
            for sg, dz in ((1, 0.03), (-1, 0.0)):
                m.quad(METAL, [at(-0.2, o0, h0 + dz), at(L + 0.2, o0, h0 + dz), at(L + 0.2, o1, h1 + dz), at(-0.2, o1, h1 + dz)], (0, 0, sg), [(0, 0)] * 4, (190, 198, 204))
        for o, h in ((0.95, 2.7), (-0.8, 2.91), (-2.6, 3.1)):
            m.tube(METAL, [at(-0.2, o, h), at(L + 0.2, o, h)], 0.05, dark, 5)
        for s in np.linspace(-0.2, L + 0.2, 11):
            d.tube(METAL, [at(s, 0.95, 2.76), at(s, -2.6, 3.16)], 0.02, dark, 4)
        for s in (2.4, 6.6):                                      # benches of red brown wood
            s0 = Side(a + s * e, a + (s + 2.2) * e)
            for o, h0, h1 in ((0.0, 0.42, 0.48), (-0.45, 0.42, 0.48)):
                s0.box(m, 0, 2.2, z + h0, z + h1, (110, 58, 46), o, o - 0.38, METAL)
            s0.box(m, 0, 2.2, z + 0.62, z + 0.9, (110, 58, 46), 0.05, 0.0, METAL)
            for x in (0.3, 1.9):
                s0.box(m, x - 0.05, x + 0.05, z - 0.2, z + 0.62, (110, 58, 46), 0.0, -0.8, METAL)
        c = Side(a + 10.2 * e, a + 11.1 * e)                      # the yellow ticket machine
        c.box(m, 0, 0.9, z - 0.1, z + 1.75, (222, 158, 28), 0.0, -0.7, METAL)
        for q in (c, Side(c.b - 0 * f, c.a)):
            q.fill(d, A, "macchinetta", box(0.05, z + 0.1, 0.85, z + 1.7), 0.012 if q is c else 0.712)
        # flags: the station's three, the two on the other side of the roundabout
        for i, (p, col) in enumerate((((3602.6, 15091.0), (196, 40, 48)), ((3604.2, 15091.5), (226, 188, 52)), ((3605.8, 15092.0), (44, 98, 180)))):
            self.flag(m, d, A, uv(p)[0], f"bandiera_{i}", col, 0.25 + 0.2 * i)
        for i, p in enumerate(((3591.6, 15070.4), (3594.0, 15066.6), (3596.2, 15063.0))):
            self.flag(m, d, A, uv(p)[0], "bandiera_s", (190, 210, 224), 0.5 + 0.1 * i)
        # the black bollards between the street and the car park
        line = LineString(uv((3612.0, 15079.9), (3628.0, 15080.6), (3643.0, 15081.9)))
        for t in np.arange(0, line.length, 2.55):
            u, v = line.interpolate(t).coords[0]
            zz = self.g(u, v)
            m.tube(METAL, [W(u, v, zz - 0.2), W(u, v, zz + 0.95)], 0.065, (34, 34, 38), 6)
            sk.m_flat(m, METAL, Point(u, v).buffer(0.065, 2), zz + 0.95, (34, 34, 38))
            for h in (0.72, 0.84):
                d.tube(METAL, [W(u, v, zz + h), W(u, v, zz + h + 0.05)], 0.069, (206, 206, 202), 6)

    def flag(self, m, d, A, p, cell, col, turn):
        """A tall banner on a pole with a boom."""
        z = self.g(*p)
        W = m.F.W
        m.tube(METAL, [W(*p, z - 0.3), W(*p, z + 8.4)], 0.055, (206, 208, 210), 6)
        e = np.array([math.cos(turn), math.sin(turn)])
        d.tube(METAL, [W(*p, z + 8.3), W(*(p + 1.15 * e), z + 8.3)], 0.02, (206, 208, 210), 4)
        q0, q1 = A.uv(cell)[0], A.uv(cell)[2]
        n = 5
        for i in range(n):
            x0, x1 = 0.08 + 1.05 * i / n, 0.08 + 1.05 * (i + 1) / n
            f = np.array([-e[1], e[0]])
            w = lambda x: 0.09 * math.sin(x * 5.2)
            a, b = p + x0 * e + w(x0) * f, p + x1 * e + w(x1) * f
            uvs = [(q0[0] + (q1[0] - q0[0]) * i / n, q0[1]), (q0[0] + (q1[0] - q0[0]) * (i + 1) / n, q0[1]), (q0[0] + (q1[0] - q0[0]) * (i + 1) / n, q1[1]), (q0[0] + (q1[0] - q0[0]) * i / n, q1[1])]
            d.quad("mp_kit_cloth", [W(*a, z + 4.4), W(*b, z + 4.4), W(*b, z + 8.25), W(*a, z + 8.25)], (*f, 0), uvs, WHITE)
