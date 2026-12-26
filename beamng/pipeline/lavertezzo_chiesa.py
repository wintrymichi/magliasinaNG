"""The church of the Beata Vergine degli Angeli at Lavertezzo with its bell tower, the cobbled ramp and the wall round
the square, the ossuary and the small chapel (step "lavertezzo"). Outline, heights and roof from swisstopo's survey,
looks from free photos (docs/lavertezzo_foto.md)."""
import json
import math

import gottardo_kit as gk
import numpy as np
import shapely
import stazioni_kit as sk
from gottardo_kit import SMOOTH, Roof, hue
from lavertezzo_kit import GNEISS, LASTRA, MURO, PIODE, PLASTER, ROOF, Casa, turned
from shapely.geometry import LineString, Polygon, box
from stazioni_kit import METAL, Side, arch, pl, rect

F0, T, B = np.array([-17.95, 10.35]), np.array([0.766, -0.643]), np.array([0.643, 0.766])    # the axis: a into the church, b to the north-east
CREAM, STUCCO, SIDES = (222, 212, 192), (232, 226, 212), (196, 186, 168)
GRANITE = (150, 148, 142)
IRON = (54, 50, 46)
SQUARE = 541.72                                               # the square before the door


def q(a, b):
    return tuple(F0 + a * T + b * B)


def qs(*P):
    return [q(*p) for p in P]


# the ramp and the square; its south-west edge is the top of the wall along the road
RAMP_S = ((-21.0, 1.4), (-18.2, 0.0), (-15.0, -1.7), (-12.0, -3.2), (-9.0, -4.4), (-5.0, -5.6), (-1.5, -6.5), (4.0, -7.7), (10.0, -8.8), (15.0, -9.5), (18.5, -9.5))
RAMP_N = ((-23.5, 6.2), (-19.0, 6.3), (-14.0, 6.6), (-9.0, 7.6), (-5.0, 8.6), (-1.2, 9.4), (4.0, 9.4))
STEPS = ((-18.6, 538.5, 538.85), (-15.4, 539.2, 539.5), (-12.2, 539.85, 540.2), (-9.0, 540.55, 540.85), (-5.8, 541.2, 541.45))   # a of the steps, foot, top


def level(a):
    """The height of the ramp at a (and the square behind it)."""
    z, last = 538.0, -23.5
    for s, lo, hi in STEPS:
        if a < s:
            return z + (lo - z) * (a - last) / (s - last)
        z, last = hi, s
    return z + (SQUARE - z) * min(1.0, (a + 5.8) / 4.0)


def ramp_area():
    return Polygon(qs(*RAMP_S, (18.5, -4.0), (4.0, -4.0), *RAMP_N[::-1]))


class Chiesa(Casa):
    # nave with the front, choir, apse
    P = gk.ccw(qs((-1.2, -5.3), (22.4, -5.3), (22.4, -3.95), (28.0, -3.95), (30.6, -3.2), (31.9, -1.3), (31.9, 1.6), (30.7, 3.7), (28.2, 4.9), (27.6, 5.3), (-1.2, 5.3)))
    S = gk.ccw(qs((10.6, -5.3), (10.6, -7.1), (17.2, -7.1), (17.2, -5.3)))              # the chapels, the sacristy, the lean-to
    N = gk.ccw(qs((11.4, 5.3), (17.4, 5.3), (17.4, 7.9), (11.4, 7.9)))
    K = gk.ccw(qs((18.3, 5.3), (27.6, 5.3), (27.6, 10.1), (18.3, 10.1)))
    E = gk.ccw(qs((0.4, 5.3), (6.3, 5.3), (6.3, 6.9), (0.4, 6.9)))
    W = gk.ccw(qs((6.3, 5.3), (10.8, 5.3), (10.8, 9.8), (6.3, 9.8)))                    # the tower
    MORE = (S, N, K, E, W, qs((-3.8, -7.4), (0.0, -7.4), (0.0, 7.4), (-3.8, 7.4)))
    ZLO, ZHI = 530.0, 580.0

    def draw(self, m, d, A):
        ln = lambda p, r: (q(*p), q(*r))
        k = 0.66
        planes = [(*ln((0, -5.3), (10, -5.3)), 552.3, k), (*ln((10, 5.3), (0, 5.3)), 552.3, k), (*ln((32.3, -5), (32.3, 5)), 552.0, 0.68),
                  (*ln((30.1, -4.4), (32.3, -1.3)), 552.2, 0.68), (*ln((32.3, 1.9), (30.1, 5.0)), 552.2, 0.68)]
        roof = Roof(self.P, planes, over=0.45)
        z0 = 536.4
        self.roof(m, d, roof)
        sides = gk.sides(self.P)
        front = max(range(len(sides)), key=lambda i: sides[i].n @ -T if sides[i].L > 9 else -9)
        for i, s in enumerate(sides):
            if i == front:
                self.front(m, d, A, s, z0)
                continue
            ops = []
            if s.L > 20:
                north = s.n @ B > 0.7
                for x in ((3.4, 13.0, 19.5) if not north else (s.L - 5.0,)):
                    ops.append((rect(x, 549.0, 1.15, 1.7), "vetro"))
            elif s.n @ T > 0.4 and s.L > 2.6:
                ops = [(trefoil(s.L / 2, 548.3, 0.75), "vetro")] if s.n @ T > 0.95 else []
            gk.wall(m, d, A, s, roof.under(s, z0), ops, SIDES, MURO, reveal=0.45, inside=STUCCO, frame=(STUCCO, 0.16, PLASTER))
            for x in np.arange(1.2, s.L - 0.8, 2.6):          # the holes of the scaffolds
                for z in np.arange(543.6, 551.5, 2.2):
                    if all(not g.buffer(0.5).contains(shapely.Point(x, z)) for g, _ in ops):
                        s.box(d, x - 0.07, x + 0.07, z, z + 0.16, (60, 56, 50), 0.012, 0.0, METAL)
        for P, base, z, kk, ops in ((self.S, (10.6, -7.1, 17.2, -7.1), 551.3, 0.35, ((0.5, 548.6, 1.1, 1.5),)),
                                    (self.N, (17.4, 7.9, 11.4, 7.9), 551.2, 0.32, ((0.5, 548.5, "t"),)),
                                    (self.K, (27.6, 10.1, 18.3, 10.1), 547.75, 0.58, ((0.22, 544.2, 0.9, 1.3), (0.75, 544.2, 0.9, 1.3))),
                                    (self.E, (6.3, 6.9, 0.4, 6.9), 545.8, 0.9, ())):
            r = Roof(P, [(*ln(base[:2], base[2:]), z, kk)], over=0.35)
            self.roof(m, d, r)
            w = np.array(q(*base[2:])) - np.array(q(*base[:2]))
            for s in gk.sides(P):
                if abs(s.L - np.hypot(*w)) < 0.02 and s.n @ (np.array([w[1], -w[0]])) > 0 and ops:
                    o = [(trefoil(x[0] * s.L, x[1] + 0.1, 0.7) if x[2] == "t" else rect(x[0] * s.L, x[1], x[2], x[3]), "vetro") for x in ops]
                else:
                    o = []
                gk.wall(m, d, A, s, r.under(s, z0), o, SIDES, MURO, reveal=0.4, inside=STUCCO, frame=(STUCCO, 0.12, PLASTER))
        self.tower(m, d, A)

    def roof(self, m, d, r):
        r.build(m, PIODE, ROOF, th=0.2, trim=(104, 100, 94), soffit=(150, 142, 128), trim_mat=MURO)

    # ------------------------------------------------------------ the front
    def front(self, m, d, A, s, z0):
        c, L = s.L / 2, s.L
        mid, up, top = 547.95, 552.05, 556.35
        base = SQUARE - 0.02
        shape = Polygon([(0, z0), (L, z0), (L, up + 0.45), (c, top + 0.17), (0, up + 0.45)])
        door = rect(c, base + 0.22, 1.7, 3.15)
        eye, high = shapely.Point(c, 546.75).buffer(0.38), shapely.Point(c, 554.55).buffer(0.34)
        tre = trefoil(c, 548.85, 0.95)
        gk.wall(m, d, A, s, shape, [(door, "portone"), (eye, "vetro"), (high, "vetro"), (tre, "vetro")], CREAM, PLASTER, reveal=0.35, inside=CREAM)
        pc, cc = pl(STUCCO), pl((214, 204, 184))
        plate = lambda g, o, col=pc, o0=0.0: s.plate(m, g, col, o0, o)
        plate(box(0, base - 0.3, c - 1.25, base + 0.75).union(box(c + 1.25, base - 0.3, L, base + 0.75)), 0.16, cc)
        # the paired pilasters of the two orders, their bases and leafy capitals
        for z1, z2 in ((base + 0.75, mid - 0.75), (mid + 0.35, up - 0.5)):
            for x, w, o in ((0.55, 0.78, 0.13), (1.62, 0.66, 0.24), (2.72, 0.58, 0.13)):
                for e in (x, L - x):
                    plate(box(e - w / 2, z1, e + w / 2, z2), o)
                    plate(box(e - w / 2 - 0.07, z1, e + w / 2 + 0.07, z1 + 0.24), o + 0.07)
                    plate(box(e - w / 2 - 0.1, z2 - 0.1, e + w / 2 + 0.1, z2), o + 0.12)
                    for i in range(4):
                        a = e - w / 2 + (i + 0.5) * w / 4
                        s.plate(d, Polygon([(a - w / 9, z2 - 0.58), (a + w / 9, z2 - 0.58), (a + w / 7, z2 - 0.12), (a - w / 7, z2 - 0.12)]), cc, o, o + 0.07)
                    s.box(d, e - w / 2 - 0.02, e + w / 2 + 0.02, z2 - 0.66, z2 - 0.58, pc, o + 0.05)
        # the entablature between the orders, covered with slabs
        for a, b, o in ((0, 3.12, 0.27), (3.12, L - 3.12, 0.1), (L - 3.12, L, 0.27)):
            plate(box(a, mid - 0.75, b, mid - 0.15), o)
        self.band(m, s, [(-0.3, mid), (L + 0.3, mid)], 0.5, pc)
        for g in self.slabs([(-0.4, mid + 0.14), (L + 0.4, mid + 0.14)]):
            s.plate(m, g, hue(LASTRA, ROOF), 0.0, 0.62, LASTRA, 2.0)
        # the main cornice, thrown up in an arch over the fresco
        r = 1.72
        z = up - 0.18
        t = np.linspace(math.pi, 0, 17)
        bow = [(c + r * math.cos(x), z + r * 0.98 * math.sin(x)) for x in t]
        line = [(-0.3, z), *bow, (L + 0.3, z)]
        for a, b, o in ((0, 3.12, 0.27), (L - 3.12, L, 0.27)):
            plate(box(a, up - 0.72, b, up - 0.24), o)
        self.band(m, s, line, 0.42, pc, h=0.3)
        fresco = Polygon([(c - 1.3, z - 0.35), *[(c + 1.3 * math.cos(x), z + 1.3 * math.sin(x)) for x in t], (c + 1.3, z - 0.35)])
        s.fill(m, A, "affresco", fresco, 0.03)
        ring = Polygon([(c - 1.5, z - 0.5), *[(c + 1.5 * math.cos(x), z + 1.5 * math.sin(x)) for x in t], (c + 1.5, z - 0.5)]).difference(fresco)
        plate(ring, 0.12)
        # the pediment under its slabs
        self.band(m, s, [(-0.5, up - 0.15), (c, top - 0.06), (L + 0.5, up - 0.15)], 0.5, pc, h=0.34)
        for g in self.slabs([(-0.55, up + 0.05), (c, top + 0.18), (L + 0.55, up + 0.05)]):
            s.plate(m, g, hue(LASTRA, ROOF), -0.6, 0.66, LASTRA, 2.0)
        # the stucco round the windows, the door between its scrolls
        for g in (eye, high):
            plate(g.buffer(0.2).difference(g), 0.1)
        plate(tre.buffer(0.32, join_style="round").difference(tre), 0.12)
        plate(tre.buffer(0.14).difference(tre), 0.18)
        st = hue(SMOOTH, GRANITE)
        s.plate(m, box(c - 1.2, base, c + 1.2, base + 3.72).difference(door.union(rect(c, base - 1, 1.7, 2))), st, 0.0, 0.16, SMOOTH, 2.0)
        s.box(m, c - 1.45, c + 1.45, base + 3.72, base + 3.9, st, 0.34, 0.0, SMOOTH)
        for e in (-1, 1):                                     # the broken pediment's scrolls
            w = [(c + e * (1.4 - 0.95 * x), base + 3.9 + 0.62 * math.sin(x * 2.2)) for x in np.linspace(0, 1, 8)]
            s.plate(m, LineString(w).buffer(0.13), st, 0.0, 0.28, SMOOTH, 2.0)
            s.plate(m, shapely.Point(w[-1]).buffer(0.21), st, 0.0, 0.3, SMOOTH, 2.0)
        for i, (w, o) in enumerate(((2.9, 0.75), (2.3, 0.4))):
            s.box(m, c - w / 2, c + w / 2, base - 0.4, base + 0.11 * (i + 1), hue(LASTRA, GRANITE), o, -0.35, LASTRA)
        p = s.uv(c, -0.1)
        w = lambda x, z: d.F.W(*(np.array(p) + s.d * x), z)
        d.tube(METAL, [w(0, top), w(0, top + 1.35)], 0.035, IRON, 6)
        d.tube(METAL, [w(-0.3, top + 0.95), w(0.3, top + 0.95)], 0.03, IRON, 6)

    def band(self, m, s, line, out, col, h=0.28):
        """A cornice in two steps along the line (s, z) of the wall."""
        for g, o in ((LineString(line).buffer(h / 2, cap_style="flat", join_style="mitre"), out),
                     (shapely.affinity.translate(LineString(line).buffer(h / 2, cap_style="flat", join_style="mitre"), 0, -h * 0.75), out * 0.6)):
            s.plate(m, g, col, 0.0, o)

    def slabs(self, line):
        """The stone slabs on a cornice, each with its own thickness."""
        ln, x, out = LineString(line), 0.0, []
        while x < ln.length - 0.1:
            w = min(float(self.rng.uniform(0.5, 0.95)), ln.length - x)
            a, b = np.array(ln.interpolate(x).coords[0]), np.array(ln.interpolate(x + w).coords[0])
            h = float(self.rng.uniform(0.07, 0.12))
            out.append(Polygon([a, b, b + (0, h), a + (0, h)]))
            x += w
        return out

    # ------------------------------------------------------------ the tower
    def tower(self, m, d, A):
        P = np.array(self.W)
        c = P.mean(0)
        z0, shaft, bell, top = 536.6, 562.0, 566.0, 570.7
        white = (228, 222, 210)
        out = c + (P - c) * 1.13
        bz = 545.6                                            # the battered foot
        for i in range(4):
            j = (i + 1) % 4
            s, w = Side(P[i], P[j]), Side(out[i], out[j])
            m.face(MURO, (*out[i], z0), (*out[j], z0), (*P[j], bz), (*P[i], bz), (*s.n, 0.05), hue(MURO, (128, 126, 122)),
                   uvs=[(0, z0 / 2.6), (w.L / 2.6, z0 / 2.6), (w.L / 2.6, bz / 2.6), (0, bz / 2.6)])
            x = s.L / 2
            slits = [(rect(x, z, 0.24, 0.85), "vetro") for z in (548.5, 553.5, 558.5)]
            gk.wall(m, d, A, s, box(0, bz, s.L, shaft), slits, GNEISS, MURO, reveal=0.35, inside=GNEISS)
            gk.wall(m, d, A, s, box(0, shaft, s.L, bell), [], white, PLASTER)
            hole = arch(x, bell + 0.45, 1.75, 3.3)
            gk.wall(m, d, A, s, box(0, bell, s.L, top), [(hole, None)], white, PLASTER, reveal=0.5, inside=white)
            pc = pl((236, 232, 222))
            for a, b, za, zb, o in ((-0.1, s.L + 0.1, shaft - 0.1, shaft + 0.12, 0.1), (-0.1, s.L + 0.1, bell - 0.12, bell + 0.1, 0.12),
                                    (-0.12, s.L + 0.12, top - 0.3, top, 0.14), (0, 0.55, bell + 0.1, top - 0.3, 0.07), (s.L - 0.55, s.L, bell + 0.1, top - 0.3, 0.07)):
                s.box(m, a, b, za, zb, pc, o)
            s.plate(m, hole.buffer(0.16).difference(hole).difference(box(0, 0, 9, bell + 0.45)), pc, 0.0, 0.07)
            if s.n @ T < 0.7:                                 # the dials: to the square, the road, the village
                s.fill(d, A, "orologio", shapely.Point(x, (shaft + bell) / 2).buffer(1.42), 0.03, sk.CUT)
        m.poly_flat(PLASTER, [tuple(p) for p in P], bell + 0.44, True, pl((150, 144, 134)), 4.0)
        m.poly_flat(PLASTER, [tuple(p) for p in P], top - 0.4, False, pl((150, 144, 134)), 4.0)
        r = gk.eaves(P, top - 0.02, 0.74, over=0.55)
        self.roof(m, d, r)
        w = lambda x, y, z: d.F.W(c[0] + x, c[1] + y, z)
        z = float(r.z(c))
        d.tube(METAL, [w(0, 0, z - 0.2), w(0, 0, z + 1.9)], 0.04, IRON, 6)
        d.blob(METAL, w(0, 0, z + 0.35), (0.2, 0.2, 0.24), (120, 96, 60), self.rng, 6)
        d.tube(METAL, [w(-0.34 * B[0], -0.34 * B[1], z + 1.35), w(0.34 * B[0], 0.34 * B[1], z + 1.35)], 0.035, IRON, 6)
        for x, y, k in ((-0.75, 0.0, 1.0), (0.75, 0.0, 0.85), (0.0, 0.75, 0.7), (0.0, -0.75, 0.6)):     # the bells
            u, v = x * T + y * B
            for za, zb, ra in ((2.75, 2.45, 0.2), (2.45, 1.95, 0.32), (1.95, 1.7, 0.43), (1.7, 1.6, 0.5)):
                d.tube(METAL, [w(u, v, bell + 0.6 + zb * k), w(u, v, bell + 0.6 + za * k)], ra * k, (98, 84, 58), 10)
        for y in (-0.75, 0.0, 0.75):
            a, b = c - 2.2 * T + y * B, c + 2.2 * T + y * B
            d.tube(METAL, [d.F.W(*a, bell + 3.5), d.F.W(*b, bell + 3.5)], 0.07, (76, 58, 44), 6)


def trefoil(x, z, r):
    """The baroque window: three lobes over a straight sill."""
    lobes = [shapely.Point(x - 0.52 * r, z + 0.5 * r).buffer(0.46 * r), shapely.Point(x + 0.52 * r, z + 0.5 * r).buffer(0.46 * r),
             shapely.Point(x, z + 1.08 * r).buffer(0.52 * r), box(x - 0.5 * r, z, x + 0.5 * r, z + 1.0 * r), box(x - 0.95 * r, z + 0.04 * r, x + 0.95 * r, z + 0.45 * r)]
    g = shapely.unary_union(lobes)
    return g.buffer(0.04).buffer(-0.04).simplify(0.01)


# ------------------------------------------------------------------ the ramp, the square, the wall along the road
class Sagrato(Casa):
    P = [tuple(p) for p in np.array(ramp_area().exterior.coords)[:-1]]
    GROW = 0.7
    ZLO, ZHI = 530.0, 543.5

    def prop_outline(self):
        return self.outline()

    def draw(self, m, d, A):
        area = ramp_area()
        cobble, slab = hue(MURO, (142, 140, 134)), hue(LASTRA, GRANITE)
        cuts = [-26.0, *[s for s, *_ in STEPS], -1.8, 25.0]
        for i, (a, b) in enumerate(zip(cuts[:-1], cuts[1:])):
            part = area.intersection(Polygon(qs((a, -20), (b, -20), (b, 20), (a, 20))))
            for g in sk._polys(part):
                for t in shapely.constrained_delaunay_triangles(g).geoms:
                    P = np.array(t.exterior.coords)[:3]
                    zz = [self.z(p, a + 1e-6, b - 1e-6) for p in P]
                    m.tri(MURO, [m.F.W(*p, z) for p, z in zip(P, zz)], (0, 0, 1), [tuple(p / 1.3) for p in P], cobble)
        for a, lo, hi in STEPS:                               # two granite steps at each landing
            line = area.intersection(LineString(qs((a, -20), (a, 20))))
            (u0, v0), (u1, v1) = line.coords[0], line.coords[-1]
            p, r = np.array([u0, v0]), np.array([u1, v1])
            if (r - p) @ B < 0:
                p, r = r, p
            h = (hi - lo) / 2
            for k in (0, 1):
                s = Side(r + T * (0.36 * k - 0.36), p + T * (0.36 * k - 0.36))
                s.box(m, 0.0, s.L, lo - 0.3, lo + h * (k + 1), slab, 0.0, -0.55, LASTRA)
        # the wall along the road: under the edge of the ramp, a parapet from the front of the church on
        g = lambda u, v: self.g(u, v)
        S = [np.array(q(*p)) for p in RAMP_S]
        a = [p[0] for p in RAMP_S]
        for i in range(len(S) - 1):
            s = Side(S[i], S[i + 1])
            z = [level(a[i] + 1e-6) + (0.95 if a[i] >= -5.1 else 0.12), level(a[i + 1] - 1e-6) + (0.95 if a[i] >= -5.1 else 0.12)]
            foot = min(g(*s.uv(x, 0.8)) for x in (0.0, s.L)) - 1.2
            shape = Polygon([(0, foot), (s.L, foot), (s.L, z[1]), (0, z[0])])
            s.panel(m, MURO, shape, hue(MURO, (140, 137, 130)), 0.0, 2.6)
            s.panel(m, MURO, shape.intersection(box(-1, SQUARE - 0.4, 99, 600)), hue(MURO, (140, 137, 130)), 0.0, 2.6)
            back = Side(S[i + 1] - s.n * 0.45, S[i] - s.n * 0.45)
            if a[i] >= -5.1:
                back.panel(m, MURO, Polygon([(0, z[1] - 1.3), (s.L, z[0] - 1.3), (s.L, z[0]), (0, z[1])]), hue(MURO, (140, 137, 130)), 0.0, 2.6)
            for x0 in np.arange(0, s.L - 0.05, 1.1):          # the coping
                x1 = min(x0 + 1.09, s.L)
                zz = lambda x: z[0] + (z[1] - z[0]) * x / s.L
                self.slab_on(m, s, x0, x1, zz(x0), zz(x1), slab)
        # the low wall on the garden's side and its handrail
        N = [q(*p) for p in RAMP_N]
        zz = lambda u, v: max(level((np.array([u, v]) - F0) @ T), g(*(np.array([u, v]) + 1.6 * B)) - 0.2)       # it holds the garden
        gk.low_wall(m, N, zz, 0.55, 0.4, (140, 137, 130), MURO, 2.2, 3.2, GRANITE)
        for i in range(len(N) - 2):
            p, r = np.array(N[i]), np.array(N[i + 1])
            n = max(1, int(np.hypot(*(r - p)) / 1.8))
            X = [p + (r - p) * k / n for k in range(n + 1)]
            d.tube(METAL, [d.F.W(*x, zz(*x) + 1.25) for x in X], 0.025, IRON, 6)
            for x in X:
                d.tube(METAL, [d.F.W(*x, zz(*x) + 0.5), d.F.W(*x, zz(*x) + 1.25)], 0.02, IRON, 5)
        # the wooden cross
        x, z = np.array(q(-3.0, -5.0)), level(-3.0)
        s = Side(x + B * 0.95, x - B * 0.95)
        s.box(m, 0.85, 1.05, z - 0.2, z + 4.1, (70, 50, 38), 0.1, -0.1, METAL)
        s.box(m, -0.05, 1.95, z + 2.75, z + 2.95, (70, 50, 38), 0.09, -0.09, METAL)

    def z(self, p, lo, hi):
        return level(float(np.clip((p - F0) @ T, lo, hi)))

    def slab_on(self, m, s, x0, x1, z0, z1, col):
        o0, o1, h = 0.07, -0.52, 0.11
        P = lambda x, z, o: s.P(x, z, o)
        m.face(LASTRA, P(x0, z0 + h, o0), P(x1, z1 + h, o0), P(x1, z1 + h, o1), P(x0, z0 + h, o1), (0, 0, 1), col, 2.0)
        for o, e in ((o0, 1), (o1, -1)):
            m.face(LASTRA, P(x0, z0 - 0.02, o), P(x1, z1 - 0.02, o), P(x1, z1 + h, o), P(x0, z0 + h, o), (*(s.n * e), 0), col, 2.0)
        m.face(LASTRA, P(x0, z0, o0), P(x0, z0, o1), P(x0, z0 + h, o1), P(x0, z0 + h, o0), (*(-s.d), 0), col, 2.0)


class Ossario(Casa):
    """White plaster, piode, a painted niche with a wooden lattice."""
    P = turned((-2854.8, 29611.1), 7.1, 4.7, 146)

    def draw(self, m, d, A):
        roof = gk.gable(self.P, (math.sin(math.radians(146)), math.cos(math.radians(146))), 547.9, 549.3, over=0.4)
        S = gk.sides(self.P)
        k = gk.looking(self.P, -B)
        z0 = self.foot(self.P)
        for i, s in enumerate(S):
            gz = self.low(s)
            ops = [(arch(s.L / 2, gz + 1.0, 2.6, 2.9), "grata")] if i == k else []
            gk.wall(m, d, A, s, roof.under(s, z0), ops, (226, 220, 208), PLASTER, reveal=0.35, frame=((206, 196, 176), 0.18, PLASTER))
        roof.build(m, PIODE, ROOF, th=0.18, trim=(104, 100, 94), soffit=(150, 142, 128), trim_mat=MURO)


class Cappella(Casa):
    GROW = 2.2
    P = turned((-2866.8, 29615.0), 5.1, 4.7, 162)

    def draw(self, m, d, A):
        roof = gk.eaves(self.P, 544.6, 0.72, over=0.4)
        z0 = self.foot(self.P)
        k = gk.looking(self.P, -B)
        for i, s in enumerate(gk.sides(self.P)):
            gz = self.low(s)
            ops = [(arch(s.L / 2, gz + 0.2, 1.9, 2.7), "affresco")] if i == k else []
            gk.wall(m, d, A, s, roof.under(s, z0), ops, (224, 216, 200), PLASTER, reveal=0.5, frame=((196, 188, 172), 0.16, PLASTER))
        roof.build(m, PIODE, ROOF, th=0.18, trim=(104, 100, 94), soffit=(150, 142, 128), trim_mat=MURO)


def lower(root):
    """The ground under the ramp and the square goes below their stones; the plants on it go; returns (vertices changed, plants gone)."""
    import bng
    import stazione_ponte_tresa as spt
    from cadenazzo_strada import write
    from config import LEVEL_NAME
    zi = bng.LevelFiles(root)
    ter = spt.Terrain(zi, f"levels/{LEVEL_NAME}")
    area = shapely.affinity.translate(ramp_area(), -2846.0, 29588.0)
    r, c, X, Y, H = ter.window(area.bounds)
    a = (X + 2846.0 - F0[0]) * T[0] + (Y - 29588.0 - F0[1]) * T[1]
    low = np.vectorize(lambda x: level(x - ter.sq))(a) - 0.3
    k = shapely.contains_xy(area.buffer(0.3), X, Y) & (low < H)
    q_ = np.round((np.where(k, low, H) - ter.z0) / ter.maxh * 65535).clip(0, 65535).astype("<u2")
    ter.q[r, c] = np.where(k, q_, ter.q[r, c])
    new, gone = {ter.name: bytes(ter.data)}, 0
    for f in zi.namelist():                                   # no tufts through the cobbles
        if not (f.startswith(f"levels/{LEVEL_NAME}/forest/") and f.endswith(".forest4.json")):
            continue
        L = [x for x in zi.read(f).decode("utf-8").splitlines() if x.strip()]
        if not L:
            continue
        P = np.array([json.loads(x)["pos"] for x in L], float).reshape(-1, 3)
        bad = shapely.contains_xy(area.buffer(0.4), P[:, 0], P[:, 1])
        if bad.any():
            gone += int(bad.sum())
            new[f] = "".join(x + "\n" for x, b in zip(L, bad) if not b).encode("utf-8")
    write(zi, new)
    return int(k.sum()), gone


def old_square(c, group):
    """What the level has where the ramp and the wall along the road stand now."""
    import shapely as sh
    c = np.asarray(c)
    u, v = c[..., 0] + 2846.0, c[..., 1] - 29588.0
    area = ramp_area().buffer(0.35)
    return sh.contains_xy(area, u, v) & (c[..., 2] > 536.0) & (c[..., 2] < 548.0)


PIECES = (Chiesa, Sagrato, Ossario, Cappella)
