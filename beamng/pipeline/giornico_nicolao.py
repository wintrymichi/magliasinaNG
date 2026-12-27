"""San Nicolao at Giornico (step "giornico"): the Romanesque church of squared granite, about 1100: gabled front with blind
arches over the lions' portal, the south porch, the choir over the crypt, the apse, the bell tower in the north wall.
Measures: swisstopo's surface model (0.5 m) and G. Erbkam's elevations of 1859 (public domain, to scale: 11.5 x 20.2 m); looks
from free photos (docs/giornico_foto.md).

Frame: u along the nave from the front (west) to the apse, v to the left of it (north), z absolute.
"""
import math

import gottardo_kit as gk
import numpy as np
import shapely
from biasca_kit import frieze
from biasca_pietro import world
from breno import Frame
from giornico_kit import CONCI, DARK, GRANITE, LASTRA, PIODE, ROOF, RUST, SMOOTH, Casa, hue, putlogs, voussoirs
from gottardo_kit import METAL, PLASTER
from shapely.geometry import Polygon, box
from stazioni_kit import Side, arch, pl, rect

O, E = (-437.661, 45432.618), math.radians(31.0)
Z = 399.2                                   # the threshold of the front door
L, V = 20.2, 5.75                           # the nave: its length, half its width
RIDGE, K = 413.28, 0.70                     # its roof
C1, CV, CR = 26.25, 3.8, 411.0              # the choir: its end, half its width, its ridge
R0, RA = 26.0, 2.6                          # the apse: middle and radius
T0, T1, TV0, TZ, TP = 15.85, 20.05, 2.6, 423.35, 426.5      # the tower: from, to, its south wall, eaves, tip
LIGHT = (196, 192, 184)
FOOT = (146, 142, 134)
SUNK, SHADE = (160, 156, 149), (112, 109, 104)      # the fields behind the arches: weathered, dark under their upper rim
TRIM, UNDER = (100, 95, 88), (118, 108, 96)


class SanNicolao(Casa):
    F = Frame(O, (O[0] + math.cos(E), O[1] + math.sin(E)))
    P = [(0.0, -V), (L, -V), (L, V), (0.0, V)]
    MORE = ([(L - 1, -CV), (R0 + RA, -CV), (R0 + RA, CV), (L - 1, CV)],)
    ZLO, ZHI = 396.0, 440.0

    def draw(self, m, d, A):
        self.nave(m, d, A)
        self.portal(m, d, A)
        self.porch(m, d, A)
        self.choir(m, d, A)
        self.apse(m, d, A)
        self.tower(m, d, A)

    @staticmethod
    def top(v):
        return RIDGE - K * abs(v)

    # ------------------------------------------------------------ the nave
    def nave(self, m, d, A):
        rng = self.rng
        z0 = 397.6
        w, x = 2 * V, V
        # the front: strips, twin blind arches, the string course, the gable that stands over the roof
        f = Side((0, V), (0, -V))
        up = 0.32
        gab = Polygon([(0, z0), (w, z0), (w, self.top(V) + up), (x, RIDGE + up), (0, self.top(V) + up)])
        two = [(arch(x + q, Z + 9.85, 0.62, 1.4), "nero") for q in (-0.42, 0.42)]
        cross = shapely.union(box(x - 0.12, Z + 12.3, x + 0.12, Z + 13.2), box(x - 0.4, Z + 12.72, x + 0.4, Z + 12.96))
        door = rect(x, Z, 1.7, 2.75)
        ops = [*two, (cross, "nero"), (door, "portale")]
        holes = shapely.unary_union([g for g, _ in ops])
        gk.wall(m, d, A, f, gab, ops, GRANITE, CONCI, reveal=0.4, zones=[(396, Z + 0.3, FOOT, CONCI)])
        field = lambda a, b, zt: shapely.union(box(a, Z - 0.1, b, zt - (b - a) / 4 + 0.01),
                                               shapely.union(*[arch(a + (b - a) * q, zt - 1.5, (b - a) / 2 - 0.12, 1.5) for q in (0.25, 0.75)]))
        fields = shapely.unary_union([field(0.77, 3.57, Z + 8.9), field(x - 1.45, x + 1.45, Z + 9.15), field(w - 3.57, w - 0.77, Z + 8.9)])
        face = box(0, Z + 0.3, w, Z + 9.5).difference(fields)
        f.plate(m, face, hue(CONCI, GRANITE), 0.0, 0.15, CONCI, 4.0)
        shade = fields.difference(holes)
        f.panel(d, CONCI, shade, hue(CONCI, SUNK), 0.004, 4.0)
        f.panel(d, CONCI, shade.difference(shapely.affinity.translate(shade, 0.0, -0.22)), hue(CONCI, SHADE), 0.008, 4.0)
        for q in (2.17, x, w - 2.17):                            # the corbels between the twin arches
            z = Z + (8.9 if q != x else 9.15) - 1.0
            f.box(d, q - 0.13, q + 0.13, z, z + 0.32, hue(LASTRA, GRANITE), 0.2, 0.0, LASTRA)
        for a, b in ((0.77, 3.57), (x - 1.45, x + 1.45), (w - 3.57, w - 0.77)):
            zt = Z + (9.15 if b - a > 2.85 else 8.9)
            for q in (0.25, 0.75):
                r = (b - a) / 4 - 0.06
                voussoirs(d, f, a + (b - a) * q, zt - r, r, 0.2, rng, out=0.165, n=9)
        f.box(m, -0.12, w + 0.12, Z + 9.5, Z + 9.66, hue(LASTRA, FOOT), 0.24, -0.02, LASTRA)
        d.tube(SMOOTH, [d.F.W(*f.uv(x, -0.12), Z + 9.85), d.F.W(*f.uv(x, -0.12), Z + 10.95)], 0.08, hue(SMOOTH, GRANITE), 8)
        f.box(d, x - 0.13, x + 0.13, Z + 10.9, Z + 11.02, hue(SMOOTH, GRANITE), 0.02, -0.3, SMOOTH)
        for q in (-0.42, 0.42):
            voussoirs(d, f, x + q, Z + 10.94, 0.31, 0.15, rng, n=7)
        putlogs(d, f, box(0.3, Z + 9.7, w - 0.3, Z + 12.6).intersection(gab.buffer(-0.5)), rng, z0=0.9, holes=holes)
        for a, b in ((0.9, 3.4), (w - 3.4, w - 0.9)):
            putlogs(d, f, box(a, Z + 0.3, b, Z + 7.6), rng, dx=1.5)
        # the gable's back and its cover of slabs
        b = Side((0.75, -V), (0.75, V))
        b.panel(m, CONCI, Polygon([(0, self.top(V) - 0.4), (x, RIDGE - 0.4), (w, self.top(V) - 0.4), (w, self.top(V) + up), (x, RIDGE + up), (0, self.top(V) + up)]),
                hue(CONCI, GRANITE), 0.0, 4.0)
        cover = [(0.0, -V), (0.75, -V), (0.75, V), (0.0, V)]
        gk.gable(cover, (1.0, 0.0), self.top(V) + up + 0.02, RIDGE + up + 0.02, 0.32).build(m, PIODE, ROOF, th=0.14, trim=TRIM, soffit=UNDER)
        for sg in (1, -1):                                       # the shoulders of the front over the long walls
            s = Side((0.75, sg * V), (0, sg * V)) if sg > 0 else Side((0, -V), (0.75, -V))
            s.panel(m, CONCI, box(0, self.top(V) - 0.05, 0.75, self.top(V) + up), hue(CONCI, GRANITE), 0.0, 4.0)

        # the long walls
        hi = self.top(V) - 0.03
        s = Side((0, -V), (L, -V))
        ops = [(arch(q, Z + 5.75, 0.56, 1.75), "feritoia") for q in (6.8, 14.5)]
        self.long_wall(m, d, A, s, box(0, z0, L, hi), ops, 398.9, box(9.25, 390, 13.75, Z + 8.3))
        n = Side((L, V), (0, V))
        ops = [(arch(L - q, Z + 5.75, 0.56, 1.75), "feritoia") for q in (4.6, 12.6)]
        self.long_wall(m, d, A, n, box(0, z0, L, hi), ops, 399.6, None)
        n.box(m, L - 9.6, L - 9.0, z0, Z + 8.8, hue(CONCI, GRANITE), 0.24, 0.0, CONCI)       # the strip between the two windows
        # over the choir
        e = Side((L, -V), (L, V))
        cr = shapely.affinity.translate(cross, 0, -0.55)
        gk.wall(m, d, A, e, Polygon([(0, z0), (w, z0), (w, hi), (x, RIDGE - 0.03), (0, hi)]), [(cr, "nero")], GRANITE, CONCI, reveal=0.3)
        roof = [(0.75, -V), (L, -V), (L, V), (0.75, V)]
        cut = box(-5, -20, 40, 20).difference(box(T0, TV0, T1, 9))
        gk.gable(roof, (1.0, 0.0), self.top(V), RIDGE, 0.36, cut=cut.intersection(box(0.74, -20, 40, 20))) \
            .build(m, PIODE, ROOF, th=0.16, trim=TRIM, soffit=UNDER)

    def long_wall(self, m, d, A, s, sh, ops, g, clear):
        rng = self.rng
        holes = shapely.unary_union([q for q, _ in ops])
        gk.wall(m, d, A, s, sh, ops, GRANITE, CONCI, reveal=0.34, zones=[(390, g + 0.35, FOOT, CONCI)])
        top = sh.bounds[3]
        s0, s1 = (0.0, s.L) if s.n[1] < 0 else (s.L - T0, s.L)
        s.panel(d, CONCI, box(s0, top - 1.2, s1, top - 0.28), hue(CONCI, SHADE), 0.004, 4.0)
        frieze(m, s, top - 0.28, s0, s1, LIGHT, CONCI, w=0.96, h=0.92, out=0.14)
        s.box(m, s0, s1, top - 0.28, top, hue(CONCI, GRANITE), 0.14, 0.0, CONCI)
        k = max(1, round((s1 - s0) / 0.96))
        for i in range(k):                                       # their brown arch stones and small corbels
            c = s0 + (i + 0.5) * (s1 - s0) / k
            r = 0.36 * (s1 - s0) / k
            voussoirs(d, s, c, top - 0.28 - 0.93 + 0.92 * 0.72 - r, r, 0.12, rng, out=0.155, n=5, cols=(RUST, GRANITE))
            s.box(d, c - (s1 - s0) / k / 2 - 0.08, c - (s1 - s0) / k / 2 + 0.08, top - 1.34, top - 1.18, hue(LASTRA, GRANITE), 0.16, 0.0, LASTRA)
        for q, _ in ops:
            c = q.centroid.x
            voussoirs(d, s, c, q.bounds[3] - 0.28, 0.28, 0.2, rng, n=9, cols=(RUST, GRANITE))
        free = sh.intersection(box(0, g + 0.4, s.L, top - 1.4))
        putlogs(d, s, free, rng, holes=holes if clear is None else holes.union(clear))

    # ------------------------------------------------------------ the front door with its lions
    def portal(self, m, d, A):
        f, x, rng = Side((0, V), (0, -V)), V, self.rng
        c = hue(SMOOTH, (190, 184, 174))
        o = 0.15
        for q in (-1, 1):                                         # jambs, colonnettes, imposts
            a, b = sorted((x + q * 0.85, x + q * 1.2))
            f.box(m, a, b, Z, Z + 2.95, c, 0.16, 0.0, SMOOTH)
            p = f.uv(x + q * 1.32, 0.17)
            d.tube(SMOOTH, [d.F.W(*p, Z + 0.62), d.F.W(*p, Z + 2.75)], 0.09, hue(SMOOTH, (176, 170, 160)), 10)
            a, b = sorted((x + q * 1.16, x + q * 1.6))
            f.box(d, a, b, Z + 2.72, Z + 3.02, hue(SMOOTH, (182, 176, 166)), 0.32, 0.0, SMOOTH)
            self.lion(m, d, f, x + q * 1.36, q)
        f.box(m, x - 1.2, x + 1.2, Z + 2.75, Z + 3.1, c, 0.17, 0.0, SMOOTH)                     # the lintel
        z = Z + 3.1
        f.plate(m, arch(x, z - 0.02, 1.9, 0.97), hue(CONCI, LIGHT), 0.0, 0.05, CONCI, 4.0)     # the tympanum
        voussoirs(m, f, x, z, 0.95, 0.24, rng, out=0.12, n=11)
        voussoirs(m, f, x, z, 1.19, 0.3, rng, out=0.22, n=13)
        voussoirs(d, f, x, z, 1.49, 0.1, rng, out=0.28, n=17, cols=(FOOT,))
        f.box(m, x - 1.75, x + 1.75, Z - 0.6, Z, hue(LASTRA, FOOT), 0.75, 0.0, LASTRA)         # the step
        # the blind arch over it
        z = Z + 5.55
        f.box(m, x - 1.45, x + 1.45, z - 0.14, z, hue(LASTRA, FOOT), 0.2, 0.0, LASTRA)
        ring = box(x - 1.45, z, x + 1.45, z + 2.3).difference(arch(x, z - 0.1, 2.3, 2.1))
        f.plate(m, ring, hue(CONCI, GRANITE), 0.0, o, CONCI, 4.0)
        voussoirs(d, f, x, z + 0.85, 1.15, 0.26, rng, out=o + 0.015, n=15)

    def lion(self, m, d, f, s, q):
        """One of the two weathered lions under the colonnettes, looking out."""
        c = hue(SMOOTH, (150, 145, 136))
        p = lambda t, o, z: m.F.W(*f.uv(s + t, o), Z + z)
        m.tube(SMOOTH, [p(0, 0.12, 0.36), p(0, 0.72, 0.38)], 0.19, c, 9)
        m.tube(SMOOTH, [p(0, 0.62, 0.44), p(0, 0.98, 0.46)], 0.2, c, 9)
        m.tube(SMOOTH, [p(0, 0.95, 0.4), p(0, 1.08, 0.4)], 0.12, c, 8)
        for t in (-0.12, 0.12):
            d.tube(SMOOTH, [p(t, 0.68, 0.0), p(t, 0.68, 0.34)], 0.07, c, 6)
            d.tube(SMOOTH, [p(t, 0.24, 0.0), p(t, 0.24, 0.34)], 0.075, c, 6)
            d.tube(SMOOTH, [p(t, 0.66, 0.05), p(t, 0.84, 0.05)], 0.06, c, 6)
            d.tube(SMOOTH, [p(t, 0.8, 0.6), p(t, 0.8, 0.7)], 0.045, c, 5)
        f.box(m, s - 0.24, s + 0.24, Z - 0.05, Z + 0.02, hue(LASTRA, FOOT), 1.0, 0.0, LASTRA)

    # ------------------------------------------------------------ the south porch
    def porch(self, m, d, A):
        s, rng = Side((0, -V), (L, -V)), self.rng
        x, w, o = 11.45, 4.3, 0.5
        g = 398.9
        sh = Polygon([(x - w / 2, 397.6), (x + w / 2, 397.6), (x + w / 2, Z + 6.95), (x, Z + 8.1), (x - w / 2, Z + 6.95)])
        big = arch(x, g, 2.6, 7.0)
        s.plate(m, sh.difference(big), hue(CONCI, GRANITE), 0.0, o, CONCI, 4.0)
        voussoirs(d, s, x, g + 5.7, 1.3, 0.42, rng, out=o + 0.02, n=17)
        for q in (-1, 1):                                        # the stone string under the arch, the slabs on the gable
            a, b = sorted((x + q * 1.3, x + q * w / 2))
            s.box(d, a, b, g + 5.55, g + 5.7, hue(LASTRA, FOOT), o + 0.07, 0.0, LASTRA)
            P = [(x + q * (w / 2 + 0.22), Z + 6.83), (x, Z + 8.1), (x, Z + 8.24), (x + q * (w / 2 + 0.22), Z + 6.97)]
            s.plate(m, Polygon(P), hue(PIODE, ROOF), 0.0, o + 0.24, PIODE, 3.0)
        # the small door in it
        dz = g + 0.12
        door = rect(x, dz, 1.15, 2.1)
        s.fill(d, A, "porta_c", door, 0.03, "mp_kit_atlas")
        s.plate(m, box(x - 0.95, dz - 0.1, x + 0.95, dz + 2.42).difference(rect(x, dz - 1, 1.15, 3.1)), hue(SMOOTH, (178, 172, 162)), 0.0, 0.2, SMOOTH, 2.0)
        s.plate(m, arch(x, dz + 2.4, 1.36, 0.7), hue(CONCI, LIGHT), 0.0, 0.06, CONCI, 4.0)
        voussoirs(m, s, x, dz + 2.42, 0.68, 0.42, rng, out=0.17, n=11)
        s.box(m, x - 1.3, x + 1.3, g + 4.2, g + 4.32, hue(LASTRA, FOOT), 0.14, 0.0, LASTRA)
        s.box(m, x - 1.0, x + 1.0, 397.8, dz, hue(LASTRA, FOOT), 0.75, 0.0, LASTRA)

    # ------------------------------------------------------------ choir and apse
    def choir(self, m, d, A):
        z0, rng = 396.8, self.rng
        t = lambda v: CR - K * abs(v)
        hi = t(CV) - 0.03
        for s, south in ((Side((L, -CV), (C1, -CV)), True), (Side((C1, CV), (L, CV)), False)):
            x = 23.2 - L if south else s.L - 3.0
            g = 398.5 if south else 399.2
            ops = [(arch(x, Z + 4.6, 0.5, 1.75), "feritoia"), (rect(x, g + 0.3, 0.22, 0.7), "nero")]
            sh = box(0, z0, s.L, hi)
            gk.wall(m, d, A, s, sh, ops, GRANITE, CONCI, reveal=0.32, zones=[(390, g + 0.25, FOOT, CONCI)])
            voussoirs(d, s, x, Z + 6.1, 0.25, 0.18, rng, n=7, cols=(RUST, GRANITE))
            putlogs(d, s, box(0, g + 0.4, s.L, hi - 0.4), rng, dx=1.9, holes=shapely.unary_union([q for q, _ in ops]))
        e = Side((C1, -CV), (C1, CV))
        gk.wall(m, d, A, e, Polygon([(0, z0), (2 * CV, z0), (2 * CV, hi), (CV, CR - 0.03), (0, hi)]), [(rect(CV, Z + 9.9, 0.2, 0.7), "nero")], GRANITE, CONCI, reveal=0.3)
        P = [(L, -CV), (C1, -CV), (C1, CV), (L, CV)]
        cut = box(L, -20, 40, 20)
        gk.gable(P, (1.0, 0.0), t(CV), CR, 0.34, cut=cut).build(m, PIODE, ROOF, th=0.16, trim=TRIM, soffit=UNDER)

    def apse(self, m, d, A):
        n, ze, rng = 12, 407.25, self.rng
        a = np.linspace(-math.pi / 2, math.pi / 2, n + 1)
        P = [(R0 + RA * math.cos(q), RA * math.sin(q)) for q in a]
        z0 = 396.6
        for i in range(n):
            s = Side(P[i], P[i + 1])
            ops = [(arch(s.L / 2, Z + 4.1, 0.34, 1.75), "feritoia"), (arch(s.L / 2, Z + 0.1, 0.3, 0.75), "nero")] if i in (2, 6, 10) else []
            gk.wall(m, d, A, s, box(0, z0, s.L, ze), ops, GRANITE, CONCI, reveal=0.26, zones=[(390, 398.4, FOOT, CONCI)])
            s.panel(d, CONCI, box(0, ze - 0.62, s.L, ze), hue(CONCI, SHADE), 0.004, 4.0)
            frieze(m, s, ze, 0.0, s.L, LIGHT, CONCI, w=0.68, h=0.62, out=0.12)
            if not ops:
                putlogs(d, s, box(0, 399.0, s.L, ze - 0.9), rng, dx=9, dz=2.3, z0=0.9)
            q = [np.array(p) for p in (P[i], P[i + 1])]
            o = [np.array([R0, 0.0]) + (p - (R0, 0.0)) * (RA + 0.42) / RA for p in q]
            nn = s.n
            lo = ze - 0.05
            m.tri(PIODE, [m.F.W(*o[0], lo), m.F.W(*o[1], lo), m.F.W(C1 - 0.05, 0.0, ze + 1.75)], world(m, (*nn, 1.6)), [(0, 0), (0.3, 0), (0.15, 1.25)], hue(PIODE, ROOF))
            m.face(PIODE, (*o[0], lo - 0.14), (*o[1], lo - 0.14), (*o[1], lo), (*o[0], lo), (*nn, 0), hue(PIODE, TRIM), 3.0)
            m.face(PLASTER, (*q[0], lo - 0.13), (*q[1], lo - 0.13), (*o[1], lo - 0.13), (*o[0], lo - 0.13), (0, 0, -1), pl(UNDER), 4.0)

    # ------------------------------------------------------------ the bell tower
    def tower(self, m, d, A):
        rng = self.rng
        P = gk.ccw([(T0, TV0), (T1, TV0), (T1, V), (T0, V)])
        for s in gk.sides(P):
            north, x = s.n[1] > 0.9, s.L / 2
            lo = 397.6 if north or s.n[0] > 0.9 else 408.5
            fw = min(s.L - 1.35, 1.95)                           # the sunk fields between the corner strips
            sh = box(0, lo, s.L, TZ)
            ops, fields = [], []
            for z, h, two in ((Z + 21.15, 2.4, True), (Z + 18.2, 2.4, True), (Z + 15.5, 2.3, False), (Z + 12.8, 2.2, False)):
                fields.append((z, h))
                if two:
                    ops += [(arch(x + q, z + 0.05, 0.6, 1.7), "campana") for q in (-0.38, 0.38)]
                else:
                    ops.append((arch(x, z + 0.05, 0.62, 1.5), "nero"))
            if north:
                ops += [(rect(x, Z + 9.2, 0.2, 0.9), "nero"), (rect(x, Z + 5.2, 0.2, 0.9), "nero")]
            holes = shapely.unary_union([g for g, _ in ops])
            gk.wall(m, d, A, s, sh, ops, GRANITE, CONCI, reveal=0.42)
            sunk = shapely.unary_union([shapely.union(box(x - fw / 2, z, x + fw / 2, z + h - 0.28),
                                                      shapely.unary_union([arch(x - fw / 2 + (i + 0.5) * fw / 4, z + h - 0.9, fw / 4 - 0.1, 0.9) for i in range(4)]))
                                        for z, h in fields])
            low = max(lo, 408.5)
            s.panel(d, CONCI, sunk.difference(holes), hue(CONCI, SUNK), 0.004, 4.0)
            s.panel(d, CONCI, sunk.difference(holes).difference(shapely.affinity.translate(sunk, 0.0, -0.18)), hue(CONCI, SHADE), 0.008, 4.0)
            s.plate(m, box(0, low, s.L, TZ).difference(sunk).difference(holes), hue(CONCI, GRANITE), 0.0, 0.13, CONCI, 4.0)
            for z, _ in fields[:2]:                              # the small columns of the twin windows
                p = s.uv(x, -0.12)
                d.tube(SMOOTH, [d.F.W(*p, z + 0.05), d.F.W(*p, z + 1.4)], 0.075, hue(SMOOTH, LIGHT), 8)
                s.box(d, x - 0.12, x + 0.12, z + 1.33, z + 1.47, hue(SMOOTH, LIGHT), 0.02, -0.34, SMOOTH)
            for z, _ in fields:
                s.box(m, -0.02, s.L + 0.02, z - 0.12, z, hue(LASTRA, FOOT), 0.18, 0.0, LASTRA)
            putlogs(d, s, sh.intersection(box(0.1, Z + 1, 0.62, TZ)), rng, dx=9, dz=1.6, z0=1.0) if north else None
        w0, w1 = (T1 - T0) / 2, (V - TV0) / 2
        rise = TP - TZ
        S = gk.sides(P)
        gk.eaves(P, TZ, [rise / (w1 if abs(s.n[1]) > 0.5 else w0) for s in S], 0.38).build(m, PIODE, ROOF, th=0.16, trim=TRIM, soffit=UNDER)
        c = ((T0 + T1) / 2, (TV0 + V) / 2)
        d.tube(METAL, [d.F.W(*c, TP - 0.2), d.F.W(*c, TP + 1.25)], 0.035, (70, 70, 72), 6)
        d.tube(METAL, [d.F.W(c[0], c[1] - 0.3, TP + 0.9), d.F.W(c[0], c[1] + 0.3, TP + 0.9)], 0.03, (70, 70, 72), 6)


PIECES = (SanNicolao,)
__all__ = ["DARK", "PIECES", "SanNicolao"]
