"""The church of Bosco Gurin, Santi Giacomo e Cristoforo (consecrated 1253, enlarged since), white under slabs of gneiss, with its bell
tower at the south-west corner, by hand (step "gurin"). Measures: swisstopo's surface model and swissBUILDINGS3D.
"""
import math

import gottardo_kit as gk
import numpy as np
import stazioni_kit as sk
from airolo_kit import box, rect
from gurin_kit import GURIN
from mogno_case import Tetto, slopes
from mogno_kit import CALCE, MURO, PIODE
from shapely.geometry import Point, Polygon
from stazioni_kit import METAL, arch

ROOF = (236, 234, 230)
O = GURIN.origin
WHITE = (238, 234, 222)
T0, TA = (-29760.1, 35692.45), math.radians(12.0)                 # the tower's middle, how it is turned
THALF, BELFRY, TOP, LANTERN = 2.2, 1520.9, 1524.6, 1527.0         # heights of its three cornices
CREAM, BLUE = (240, 234, 216), (166, 186, 204)


def tower_plan(h=THALF):
    e, n = np.array([math.cos(TA), math.sin(TA)]), np.array([-math.sin(TA), math.cos(TA)])
    c = np.array(GURIN.uv(T0)[0])
    return np.array([c + a * h * e + b * h * n for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))])


class Chiesa:
    F = GURIN.frame
    ZLO, ZHI = 1500.0, 1535.0
    P = np.array(GURIN.uv(*[(-29762.25, 35693.1), (-29748.7, 35695.96), (-29748.31, 35693.99), (-29744.06, 35694.9), (-29743.8, 35694.99), (-29737.65, 35696.29),
                            (-29738.45, 35699.76), (-29736.43, 35700.35), (-29735.15, 35701.86), (-29735.05, 35702.75), (-29735.82, 35706.3),
                            (-29737.8, 35707.55), (-29749.59, 35705.45), (-29749.85, 35706.86), (-29754.93, 35705.92), (-29754.66, 35704.6), (-29763.99, 35702.96)]))

    def __init__(self):
        T = np.reshape(GURIN.data()["case"]["80"]["roof"], (-1, 3, 3)) - (*O, 0.0)
        c = T.mean(1)
        far = np.array([Polygon(tower_plan(2.75)).contains(Point(*q[:2])) for q in c])
        self.roof = Tetto(slopes(T[~far & (T[..., 2].max(1) < 1517.0)]), 0.35, Polygon(tower_plan()))

    def outline(self):
        return Polygon(self.P).buffer(1.6).union(Polygon(tower_plan()).buffer(1.2))

    def build(self, A, g):
        m, d = self.m, self.d
        G = lambda p: g(p[0] + O[0], p[1] + O[1])
        P = gk.ccw(self.P)
        z0 = min(map(G, P)) - 0.9
        for s in gk.sides(P):
            if s.L < 0.3:
                continue
            shape = self.roof.under(s, z0).buffer(0)
            gz = max(G(s.uv(x * s.L, 0.4)) for x in (0.1, 0.5, 0.9))
            ops = [q for q in self.openings(s, shape, gz) if shape.buffer(-0.15).contains(q[0]) or q[1] == "portale"]
            gk.wall(m, d, A, s, shape, ops, WHITE, CALCE, reveal=0.28, zones=[(z0, gz + 0.35, (206, 204, 198), MURO)])
        self.roof.build(m, PIODE, ROOF, trim=(120, 114, 106), soffit=(150, 142, 130), th=0.2)
        self.tower(m, d, A, G)

    def openings(self, s, shape, gz):
        if s.n[0] < -0.8 and s.L > 7:                             # the front, looking down the valley
            x = s.L * 0.42
            return [(arch(x, gz + 0.15, 1.7, 3.0), "portale"), (Point(x, gz + 5.6).buffer(0.75, 10), "rosone_g")]
        if s.L > 9:                                               # the long sides of the nave
            return [(arch(s.L * q, gz + 3.0, 0.95, 2.2), "vetri") for q in (0.36, 0.72)]
        if s.L > 3.4:
            return [(arch(s.L / 2, gz + 2.3, 0.8, 1.7), "vetri")]
        return []

    def tower(self, m, d, A, G):
        """The tower as on the photo: cream with light blue corners, a painted dial on the faces to the valley, a sundial under the southern
        one, a belfry with one arch on each side between two cornices, the eight-sided lantern and its small dome of slabs."""
        P = gk.ccw(tower_plan())
        z0 = min(map(G, P)) - 0.9
        pl = sk.pl
        for s in gk.sides(P):
            gz = max(G(s.uv(x, 0.4)) for x in (0.3, s.L - 0.3))
            x = s.L / 2
            south = s.n[1] < -0.8
            ops = [(arch(x, BELFRY + 0.75, 1.25, 2.0), "campana")]
            if south:
                ops += [(rect(x, z, 0.14, 0.8), "nero_g") for z in (gz + 2.6, gz + 7.2)]
            gk.wall(m, d, A, s, box(0, z0, s.L, TOP), ops, CREAM, sk.PLASTER, reveal=0.3, zones=[(z0, gz + 0.45, (206, 204, 198), MURO)])
            for a, b in ((-0.02, 0.62), (s.L - 0.62, s.L + 0.02)):
                s.box(d, a, b, gz + 0.45, BELFRY - 0.1, pl(BLUE), 0.025)
            for a in (0.62, s.L - 0.66):
                s.box(d, a, a + 0.04, gz + 0.45, BELFRY - 0.1, pl((214, 178, 104)), 0.03)
            s.box(d, 0.62, s.L - 0.62, gz + 0.45, gz + 0.95, pl(BLUE), 0.025)
            for a in (0.42, s.L - 0.5):                           # thin blue lines on the belfry
                s.box(d, a, a + 0.08, BELFRY + 0.3, TOP - 0.5, pl(BLUE), 0.02)
            if s.n[1] < 0.8:
                s.fill(d, A, "orologio", rect(x, BELFRY - 2.75, 2.35, 2.35), 0.04)
            if south:
                s.fill(d, A, "meridiana", rect(x, gz + 4.0, 1.5, 2.7), 0.04)
        for z, o, h in ((BELFRY - 0.15, 0.35, 0.35), (TOP - 0.4, 0.42, 0.42)):
            sk.cornice(m, P, z, z + h, o, pl((236, 230, 212)))
            m.prism(PIODE, tower_plan(THALF + o + 0.06), z + h, z + h + 0.09, ROOF, 3.0, bottom=True)
        c = np.array(GURIN.uv(T0)[0])
        ring = lambda r: c + r / math.cos(math.pi / 8) * np.array([(math.cos(a), math.sin(a)) for a in TA + math.pi / 8 + np.arange(8) * math.pi / 4])
        L = gk.ccw(ring(1.42))
        for i, s in enumerate(gk.sides(L)):
            gk.wall(m, d, A, s, box(0, TOP, s.L, LANTERN), [(arch(s.L / 2, TOP + 0.5, 0.5, 1.35), "nero_g" if i % 2 == 0 else "nicchia")], CREAM, sk.PLASTER, reveal=0.14,
                    frame=((150, 62, 52), 0.05, sk.PLASTER))
        sk.cornice(m, L, LANTERN - 0.3, LANTERN, 0.3, pl((236, 230, 212)))
        R = [(1.86, LANTERN), (1.86, LANTERN + 0.08), (1.3, LANTERN + 0.5), (1.12, LANTERN + 0.95), (0.8, LANTERN + 1.4), (0.36, LANTERN + 1.75), (0.16, LANTERN + 2.1), (0.1, LANTERN + 2.5)]
        for (r, z), (q, y) in zip(R, R[1:]):
            a, b = ring(r), ring(q)
            for i in range(8):
                j = (i + 1) % 8
                n = (a[i] + a[j]) / 2 - c
                n = np.r_[n / np.hypot(*n) * (y - z), r - q]
                m.face(PIODE, (*a[i], z), (*a[j], z), (*b[j], y), (*b[i], y), n / np.linalg.norm(n), ROOF, 3.0)
        m.poly_flat(PIODE, ring(1.86), LANTERN, False, (170, 164, 152), 3.0)
        top = LANTERN + 2.45
        d.tube(METAL, [d.F.W(*c, top), d.F.W(*c, top + 1.5)], 0.03, (60, 56, 52), 6)
        d.box(METAL, c[0] - 0.28, c[0] + 0.28, c[1] - 0.025, c[1] + 0.025, top + 1.05, top + 1.11, (60, 56, 52))
        d.blob(METAL, d.F.W(*c, top + 0.1), (0.14, 0.14, 0.14), (170, 140, 70), np.random.default_rng(1), 5)
