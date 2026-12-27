"""The church of Bosco Gurin, Santi Giacomo e Cristoforo (consecrated 1253, enlarged since), white under slabs of gneiss, with its bell
tower at the south-west corner, by hand (step "gurin"). Measures: swisstopo's surface model and swissBUILDINGS3D.
"""
import math

import gottardo_kit as gk
import numpy as np
import stazioni_kit as sk
from airolo_kit import Survey, box, rect
from gurin_kit import GURIN
from mogno_case import Tetto, slopes
from mogno_kit import CALCE, FULL, MURO, PIODE
from shapely.geometry import Point, Polygon
from stazioni_kit import METAL, arch

ROOF = (236, 234, 230)
O = GURIN.origin
WHITE = (252, 250, 244)
T0, TA = (-29760.1, 35692.45), math.radians(12.0)                 # the tower's middle, how it is turned
THALF, TOP, SPIRE = 2.2, 1525.9, 1529.4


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
        P = gk.ccw(tower_plan())
        z0 = min(map(G, P)) - 0.9
        for s in gk.sides(P):
            gz = max(G(s.uv(x, 0.4)) for x in (0.3, s.L - 0.3))
            ops = [(arch(s.L / 2 + q, TOP - 3.5, 0.95, 2.3), "campana") for q in (-0.62, 0.62)]
            ops += [(rect(s.L / 2, z, 0.28, 0.9), "nero_g") for z in (gz + 5.5, gz + 9.5)]
            face = s.n[0] < -0.8 or s.n[1] < -0.8
            if face:
                ops.append((Point(s.L / 2, TOP - 5.3).buffer(0.95, 14), "orologio"))
            gk.wall(m, d, A, s, box(0, z0, s.L, TOP), ops, WHITE, CALCE, reveal=0.22, zones=[(z0, gz + 0.5, (206, 204, 198), MURO)])
        for z, o, h in ((TOP - 6.7, 0.1, 0.22), (TOP - 3.85, 0.1, 0.2), (TOP - 0.3, 0.22, 0.32)):
            sk.cornice(m, P, z, z + h, o, sk.pl((236, 232, 222)))
        gk.eaves(P, TOP, (SPIRE - TOP) / THALF, 0.35).build(m, PIODE, ROOF, th=0.14, trim=(120, 114, 106), soffit=(170, 164, 152))
        c = np.array(GURIN.uv(T0)[0])
        d.tube(METAL, [d.F.W(*c, SPIRE - 0.2), d.F.W(*c, SPIRE + 1.5)], 0.045, (60, 56, 52), 6)
        d.box(METAL, c[0] - 0.4, c[0] + 0.4, c[1] - 0.035, c[1] + 0.035, SPIRE + 0.95, SPIRE + 1.03, (60, 56, 52))
        d.blob(METAL, d.F.W(*c, SPIRE + 0.15), (0.2, 0.2, 0.2), (170, 140, 70), np.random.default_rng(1), 5)


__all__ = ["Chiesa", "FULL", "Survey"]
