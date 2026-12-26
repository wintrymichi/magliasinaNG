"""The church of San Pietro e Paolo over Biasca (step "biasca"): the Romanesque basilica with its stepped roof, blind arches,
porch over the double stairs, chapel of the Rosary, apse, bell tower and the small bridge from the rock to the tower's door.
Measures from swisstopo's surface model (0.5 m), looks from free photos (docs/biasca_foto.md).

Frame: u along the nave from the front (north-west) to the apse, v to the left of it (north-east), z absolute.
"""
import math

import gottardo_kit as gk
import numpy as np
import shapely
import stazioni_kit as sk
from biasca_kit import CORSI, Casa, frieze, recesses
from breno import Frame
from gottardo_kit import METAL, PLASTER, SMOOTH, hue
from shapely.geometry import Polygon, box
from stazioni_kit import Side, arch, pl, rect

O = (7284.8, 41055.6)
E = math.radians(-37.0)
PIODE = "bld_roof_piode"
WALL, LIGHT, DARK = (170, 163, 148), (204, 198, 184), (146, 140, 128)    # gneiss in the sun; dressed strips; the foot
PORCH = (212, 206, 194)
ROOF = (112, 106, 98)
QUOIN = (188, 182, 168)
L = 28.3                                    # the nave from the front to the wall of the apse
VS, VN = -7.6, 7.8                          # the two long walls
NS, NN, RIDGE = -3.7, 4.5, 357.6            # the raised middle roof: its two eaves, the ridge
K = 0.66
T0, T1, TS, TN = 22.3, 27.8, -7.7, -2.2     # the tower
PIANO = 342.2                               # the landing before the door


class SanPietro(Casa):
    F = Frame(O, (O[0] + math.cos(E), O[1] + math.sin(E)))
    P = [(0.0, VS), (L, VS), (L, VN), (0.0, VN)]
    OLD = [[(-5.2, -8.4), (0.5, -8.4), (0.5, 8.4), (-5.2, 8.4)], [(4.0, -12.4), (12.4, -12.4), (12.4, -7.0), (4.0, -7.0)],
           [(27.0, -8.6), (32.8, -8.6), (32.8, 5.0), (27.0, 5.0)]]
    ZLO, ZHI = 330.0, 390.0

    def draw(self, m, d, A):
        self.nave(m, d, A)
        self.porch(m, d, A)
        self.chapel(m, d, A)
        self.apse(m, d, A)
        self.tower(m, d, A)
        self.bridge(m, d, A)

    # ------------------------------------------------------------ the body
    @staticmethod
    def top(v):
        """The roof over the line v."""
        if NS <= v <= NN:
            return RIDGE - K * abs(v - 0.4)
        return 354.25 - 0.62 * (v - NN) if v > NN else 354.3 - 0.6 * (NS - v)

    def nave(self, m, d, A):
        z0 = 335.5
        front, back = Side((0, VN), (0, VS)), Side((L, VS), (L, VN))
        prof = [VN, NN + 0.001, NN, 0.4, NS, NS - 0.001, VS]
        gable = lambda s, vs: Polygon([(0, z0), (s.L, z0)] + [(abs(v - s.a[1]), self.top(v) - 0.04) for v in vs])
        # the front: strips and stepped arches, the cross and the twin window over the porch
        sh = gable(front, prof[::-1])
        x = lambda v: VN - v
        ops = [(arch(x(0.42) - 0.42, 350.6, 0.62, 2.3), "bifora"), (arch(x(0.42) + 0.42, 350.6, 0.62, 2.3), "bifora"),
               (box(x(0.42) - 0.14, 354.2, x(0.42) + 0.14, 356.0), "nero"), (box(x(0.42) - 0.42, 355.0, x(0.42) + 0.42, 355.3), "nero"),
               (rect(x(0.0), PIANO, 1.75, 2.75), "portale")]
        holes = shapely.unary_union([g for g, _ in ops])
        ops[2:4] = [(shapely.unary_union([ops[2][0], ops[3][0]]), "nero")]
        gk.wall(m, d, A, front, sh, ops, WALL, CORSI, reveal=0.28, zones=[(330, 340.6, DARK, CORSI)])
        bays = [(1.95, 340.6, 2.4, 10.7), (4.75, 340.6, 2.3, 12.2), (x(0.42), 340.6, 3.6, 13.0), (10.35, 340.6, 2.3, 12.2), (13.3, 340.6, 2.5, 10.7)]
        recesses(m, front, sh.difference(box(-1, 330, 99, 340.6)), bays, LIGHT, CORSI, holes=holes)
        frieze(m, front, 354.7, x(0.42) - 2.2, x(0.42) + 2.2, LIGHT, CORSI)
        # the wall over the apse
        sb = gable(back, prof)
        gk.wall(m, d, A, back, sb, [(box(back.L - 6.0 - 0.13, 354.0, back.L - 6.0 + 0.13, 355.6), "nero")], WALL, CORSI, reveal=0.28)
        # the north wall: nine fields under blind arches on a high foot
        n = Side((L, VN), (0, VN))
        ops = [(arch(q, 346.6, 0.5, 1.7), "feritoia") for q in (4.6, 11.0, 17.3, 23.6)] + [(rect(20.5, 342.5, 0.8, 1.7), "grata")]
        hi = self.top(VN) - 0.04
        sh = box(0, z0, n.L, hi)
        gk.wall(m, d, A, n, sh, ops, WALL, CORSI, reveal=0.3, zones=[(330, 341.6, DARK, CORSI)])
        w = (n.L - 0.5) / 9
        recesses(m, n, box(0, 341.6, n.L, hi), [(0.25 + (i + 0.5) * w, 341.6, w - 0.5, 9.2) for i in range(9)], LIGHT, CORSI,
                 holes=shapely.unary_union([g for g, _ in ops]))
        # the south wall: small windows and the side door
        s = Side((0, VS), (L, VS))
        g = self.g(13.7, VS - 0.6)
        ops = [(arch(q, 347.4, 0.55, 1.8), "feritoia") for q in (3.0, 12.6, 16.4, 20.0)] + [(arch(14.4, g + 0.05, 1.15, 2.2), "porta_l"),
                                                                                            (rect(18.4, 346.9, 0.4, 0.5), "nero")]
        gk.wall(m, d, A, s, box(0, z0, s.L, self.top(VS) - 0.04), ops, WALL, CORSI, reveal=0.3, frame=(LIGHT, 0.14, SMOOTH))
        for side in (front, n, s, back):                          # dressed corner stones
            for i, z in enumerate(np.arange(340.0, 351.0, 0.5)):
                q = 0.75 if i % 2 else 0.5
                for a in (0.0, side.L - q):
                    side.box(d, a, a + q, z + 0.02, z + 0.48, hue(SMOOTH, QUOIN), 0.14, 0.0, SMOOTH)
        for v, nn in ((NN, 1), (NS, -1)):                         # the low wall between the two roofs
            t = Side((L, v), (0, v)) if nn > 0 else Side((0, v), (L, v))
            t.panel(m, CORSI, box(0, 353.6, L, self.top(v) + 0.0), hue(CORSI, WALL), 0.0, 3.0)
        # the roofs of stone slabs
        P = [(0, NS), (L, NS), (L, NN), (0, NN)]
        gk.gable(P, (1.0, 0.0), self.top(NS), RIDGE, 0.35, ze2=self.top(NN)).build(m, PIODE, ROOF, th=0.2, trim=(116, 112, 104), soffit=(120, 112, 100))
        for a, b, k in (((L, VN + 0.35), (0, VN + 0.35), 0.62), ((0, VS - 0.35), (L, VS - 0.35), 0.6)):
            v0, v1 = (NN, VN + 0.35) if k == 0.62 else (VS - 0.35, NS)
            gk.Roof([(-0.35, v0), (L + 0.35, v0), (L + 0.35, v1), (-0.35, v1)], [(a, b, self.edge(a[1]), k)], 0.0) \
                .build(m, PIODE, ROOF, th=0.2, trim=(116, 112, 104), soffit=(120, 112, 100))

    @staticmethod
    def edge(v):
        return SanPietro.top(v)

    # ------------------------------------------------------------ the porch over the double stairs
    def porch(self, m, d, A):
        U, V, zt = -3.7, 2.35, 348.1
        g0 = min(self.g(U, v) for v in (-V, 0, V)) - 0.8
        c = pl(PORCH)
        f = Side((U, V + 0.05), (U, -V + 0.15))                  # to the valley
        w = f.L
        gs = self.g(U - 0.4, 0.0)
        low = [(arch(w / 2, gs + 0.55, 2.0, 3.1), None)]
        gk.wall(m, d, A, f, box(0, g0, w, PIANO + 0.02), low, PORCH, PLASTER, reveal=0.35)
        f.archivolt(d, w / 2, gs + 0.55, 2.0, 3.1, pl((226, 221, 210)), 0.22, 0.09)
        for a in (0.05, w - 0.6):
            f.box(d, a, a + 0.55, gs - 0.2, PIANO - 0.25, pl((226, 221, 210)), 0.16)
        f.box(d, -0.1, w + 0.1, PIANO - 0.25, PIANO + 0.02, pl((206, 200, 188)), 0.3)
        # the vaulted niche behind the lower arch
        q = Side((U + 1.7, V), (U + 1.7, -V))
        q.panel(m, PLASTER, box(1.1, g0, w - 1.0, PIANO - 0.2), pl((196, 188, 174)))
        for a, b in (((U + 1.7, -1.25), (U, -1.25)), ((U, 1.35), (U + 1.7, 1.35))):
            Side(a, b).panel(m, PLASTER, box(0, g0, 1.7, PIANO - 0.2), pl((186, 178, 166)))
        m.box(PLASTER, U + 0.3, 0.0, -V, V, PIANO - 0.24, PIANO, c, 4.0)      # the landing
        m.box(CORSI, U + 0.35, U + 1.7, -1.25, 1.35, g0, gs + 0.55, hue(CORSI, DARK), 3.0)
        # the upper storey: arches to three sides on columns, a parapet of iron between them
        L_, R_ = Side((0.0, V), (U, V)), Side((U, -V), (0.0, -V))
        for s, wd, x in ((Side((U, V), (U, -V)), 3.5, V), (L_, 2.5, 1.75), (R_, 2.5, s_mid(R_, 1.75))):
            hole = arch(x, PIANO + 0.9, wd, 4.0 + (0.4 if wd > 3 else -0.2))
            sh = box(0, PIANO + 3.0, s.L, zt).difference(hole)
            s.plate(m, sh, c, -0.35, 0.0)
            s.panel(m, PLASTER, sh, c, -0.35)
            inner = Side(s.b - s.n * 0.35, s.a - s.n * 0.35)
            inner.panel(m, PLASTER, shapely.affinity.scale(sh, -1, 1, origin=(s.L / 2, 0)), pl((204, 196, 182)), 0.0)
            s.archivolt(d, x, PIANO + 0.9, wd, 4.0 + (0.4 if wd > 3 else -0.2), pl((224, 218, 206)), 0.16, 0.06, key=False)
        for v in (-V + 0.2, V - 0.2):
            for z0, z1, r in ((PIANO, PIANO + 0.95, 0.34), (PIANO + 0.95, PIANO + 1.08, 0.4)):
                m.box(PLASTER, U + 0.2 - r, U + 0.2 + r, v - r, v + r, z0, z1, pl((220, 214, 202)), 4.0)
            m.tube(PLASTER, [m.F.W(U + 0.2, v, PIANO + 1.05), m.F.W(U + 0.2, v, PIANO + 2.8)], 0.2, pl((214, 208, 196)), 12)
            m.box(PLASTER, U - 0.1, U + 0.5, v - 0.3, v + 0.3, PIANO + 2.78, PIANO + 3.02, pl((226, 220, 208)), 4.0)
        sk.rail(m, d, [(U + 0.15, V - 0.5), (U + 0.15, -V + 0.5)], PIANO, 1.0, (52, 50, 48))
        P = [(U, -V), (0.0, -V), (0.0, V), (U, V)]
        sk.band(m, P, zt - 0.02, zt + 0.22, 0.2, pl((224, 218, 206)), skip=(1,))
        gk.eaves(P, [zt + 0.2, None, zt + 0.2, zt + 0.2], 0.28, 0.35).build(m, PIODE, ROOF, th=0.12)
        m.box(PLASTER, U + 0.3, -0.02, -V + 0.3, V - 0.3, zt - 0.3, zt - 0.22, pl((206, 198, 182)), 4.0)     # the vault's crown
        front = Side((0, VN), (0, VS))
        front.fill(d, A, "affresco", arch(VN, PIANO + 2.95, 3.0, 1.75), 0.14, "mp_kit_cut")
        front.frame(d, VN, PIANO, 1.75, 2.75, pl((178, 172, 162)), 0.24, 0.16, sill=False)
        # the two flights along the front
        n = 22
        for sg in (1, -1):
            end = 6.95 if sg > 0 else 6.75
            for i in range(n):
                a, b = V + (end - V) * i / n, V + (end - V) * (i + 1) / n
                g = min(self.g(-u, sg * b) for u in (0.2, 2.3)) - 0.6
                zf = self.g(-1.2, sg * end) + 0.12
                z = PIANO - (PIANO - zf) * (i + 1) / n
                v0, v1 = sorted((sg * a, sg * b))
                m.box(CORSI, -2.35, 0.0, v0, v1, g, z - 0.12, hue(CORSI, WALL), 3.0)
                m.box(SMOOTH, -2.42, 0.0, v0 - 0.03, v1 + 0.03, z - 0.12, z, hue(SMOOTH, (170, 166, 156)), 2.0)

    # ------------------------------------------------------------ the chapel of the Rosary
    def chapel(self, m, d, A):
        P = gk.ccw([(5.0, VS), (5.0, -9.7), (6.5, -11.2), (9.7, -11.2), (11.2, -9.7), (11.2, VS)])
        ze = 349.4
        z0 = self.foot(P)
        k = 0.78
        S = gk.sides(P)
        zs = [None if abs(s.n @ (0, 1)) > 0.9 and s.a[1] > -8 else ze for s in S]
        roof = gk.eaves(P, zs, k, 0.4)
        for s in S:
            if s.a[1] > -8 and s.b[1] > -8:
                continue
            sh = roof.under(s, z0)
            ops = []
            if s.n @ (0, -1) > 0.9:
                ops = [(arch(s.L / 2, 346.9, 1.9, 1.35, rise=0.94), "lunetta")]
            elif s.n @ (0, -1) > 0.5:
                ops = [(arch(s.L / 2, 345.9, 0.55, 1.5), "feritoia")]
            gk.wall(m, d, A, s, sh, ops, (182, 174, 158), CORSI, reveal=0.25, frame=((216, 208, 192), 0.2, PLASTER))
            s.box(d, 0, s.L, ze - 0.3, ze - 0.05, hue(SMOOTH, LIGHT), 0.18, 0.0, SMOOTH)
        roof.build(m, PIODE, ROOF, th=0.18, trim=(116, 112, 104), soffit=(120, 112, 100))

    # ------------------------------------------------------------ the apse
    def apse(self, m, d, A):
        r, c, ze, n = 3.25, 0.45, 350.5, 10
        a = np.linspace(-math.pi / 2, math.pi / 2, n + 1)
        P = [(L + r * math.cos(t), c + r * math.sin(t)) for t in a]
        z0 = min(self.g(*p) for p in P) - 1.0
        for i in range(n):
            s = Side(P[i], P[i + 1])
            sh = box(0, z0, s.L, ze)
            ops = [(arch(s.L / 2, 346.9, 0.34, 1.9), "feritoia")] if i in (1, 4, 8) else []
            gk.wall(m, d, A, s, sh, ops, WALL, CORSI, reveal=0.25)
            frieze(m, s, ze, 0.0, s.L, LIGHT, CORSI, w=0.52, h=0.7, out=0.1)
            if i in (0, 3, 6, 9):
                s.box(m, 0.0, 0.3, z0, ze - 0.5, hue(CORSI, LIGHT), 0.1, 0.0, CORSI)
            q = [np.array(p) for p in (P[i], P[i + 1])]           # the half cone
            o = [np.array([L, c]) + (p - (L, c)) * (r + 0.35) / r for p in q]
            e = q[1] - q[0]
            nn = np.array([e[1], -e[0]]) / np.hypot(*e)
            apex = (L, c, 352.5)
            m.tri(PIODE, [m.F.W(*o[0], ze - 0.05), m.F.W(*o[1], ze - 0.05), m.F.W(*apex)], world(m, (*nn, 1.6)), [(0, 0), (0.35, 0), (0.17, 1.35)], hue(PIODE, ROOF))
            m.face(PIODE, (*o[0], ze - 0.22), (*o[1], ze - 0.22), (*o[1], ze - 0.05), (*o[0], ze - 0.05), (*nn, 0), hue(PIODE, (116, 112, 104)), 3.0)
            m.face(PLASTER, (*q[0], ze - 0.2), (*q[1], ze - 0.2), (*o[1], ze - 0.2), (*o[0], ze - 0.2), (0, 0, -1), pl((120, 112, 100)), 4.0)

    # ------------------------------------------------------------ the bell tower
    def tower(self, m, d, A):
        P = gk.ccw([(T0, TS), (T1, TS), (T1, TN), (T0, TN)])
        z0, ze = self.foot(P), 371.8
        w = T1 - T0
        for s in gk.sides(P):
            b = 0.55                                              # corner strips
            x = s.L / 2
            west, south = s.n[0] < -0.9, s.n[1] < -0.9
            low = 356.0 if west else 355.6 if s.n[1] > 0.9 else z0
            if west or s.n[1] > 0.9:                              # over the roofs of the church
                sh = box(0, 350.0, s.L, ze)
            else:
                sh = box(0, low, s.L, ze)
            three = south or west
            ops = [(arch(x + q, 368.2, 0.58, 1.95), "campana") for q in ((-0.84, 0, 0.84) if three else (-0.46, 0.46))]
            if not west:
                ops.append((arch(x, 362.7, 0.95, 2.2), "campana"))
            if low < 350:
                ops += [(arch(x, 356.6, 0.75, 1.9), "nero"), (arch(x + (0.3 if south else 0), 350.9, 0.7, 1.7) if south else arch(x, 351.0, 0.95, 2.1), "nero" if south else "porta_l")]
                if south:
                    ops.append((arch(x, 346.6, 0.7, 1.6), "nero"))
            if west:
                ops.append((rect(x, 359.0, 0.35, 1.2), "nero"))
            holes = shapely.unary_union([g for g, _ in ops])
            gk.wall(m, d, A, s, sh, ops, WALL, CORSI, reveal=0.4)
            for z in (361.6, 366.9, ze - 0.15):
                frieze(m, s, z, b, s.L - b, LIGHT, CORSI, w=0.5, h=0.62)
            z = max(sh.bounds[1], z0)
            for a in (0.0, s.L - b):
                s.plate(m, box(a, z, a + b, ze).difference(holes), hue(CORSI, LIGHT), 0.0, 0.12, CORSI, 3.0)
            for i, zz in enumerate(np.arange(max(z, 345.0), ze - 0.6, 0.55)):
                q = 0.95 if i % 2 else 0.62
                for a in (0.0, s.L - q):
                    s.box(d, a, a + q, zz + 0.03, zz + 0.52, hue(SMOOTH, QUOIN), 0.14, 0.0, SMOOTH)
            if three:                                             # the small columns of the belfry
                for q in (-0.42, 0.42):
                    d.tube(SMOOTH, [d.F.W(*s.uv(x + q, -0.12), 368.2), d.F.W(*s.uv(x + q, -0.12), 369.75)], 0.09, hue(SMOOTH, LIGHT), 8)
            else:
                d.tube(SMOOTH, [d.F.W(*s.uv(x, -0.12), 368.2), d.F.W(*s.uv(x, -0.12), 369.75)], 0.09, hue(SMOOTH, LIGHT), 8)
            if west:
                s.fill(d, A, "orologio", sk.arch(x, 363.0, 2.9, 2.9, rise=1.449), 0.17, "mp_kit_cut")
        gk.eaves(P, ze, 1.55, 0.35).build(m, PIODE, ROOF, th=0.2, trim=(116, 112, 104), soffit=(120, 112, 100))
        c = ((T0 + T1) / 2, (TS + TN) / 2)
        top = ze + 1.55 * w / 2
        d.tube(METAL, [d.F.W(*c, top - 0.3), d.F.W(*c, top + 1.5)], 0.05, (70, 70, 72), 6)
        d.tube(METAL, [d.F.W(*c, top + 0.05), d.F.W(*c, top + 0.4)], 0.2, (110, 106, 98), 8)
        d.tube(METAL, [d.F.W(c[0], c[1] - 0.35, top + 1.1), d.F.W(c[0], c[1] + 0.35, top + 1.1)], 0.04, (70, 70, 72), 6)

    # ------------------------------------------------------------ from the rock to the tower's door
    def bridge(self, m, d, A):
        x0, x1, v0, v1, z = T1 + 0.1, 33.6, -5.75, -4.1, 350.95
        for s in (Side((x0, v0), (x1, v0)), Side((x1, v1), (x0, v1))):
            c = 1.0 + 1.7 if s.d[0] > 0 else s.L - 2.7
            zb = min(self.g(x, (v0 + v1) / 2) for x in np.linspace(x0, x1, 6)) - 0.8
            sh = box(0, zb, s.L, z + 0.75).difference(arch(c, zb - 0.5, 3.4, z - 0.45 - zb + 0.5, rise=1.3))
            s.plate(m, sh, hue(CORSI, WALL), -0.35, 0.0, CORSI, 3.0)
            Side(s.b - s.n * 0.35, s.a - s.n * 0.35).panel(m, CORSI, box(0, z - 0.05, s.L, z + 0.75), hue(CORSI, WALL), 0.0, 3.0)
        m.box(SMOOTH, x0, x1, v0 + 0.3, v1 - 0.3, z - 0.3, z, hue(SMOOTH, (160, 156, 146)), 2.0)


def s_mid(s, x):
    return s.L - x


def world(m, n):
    n = np.array([*(n[0] * m.F.T + n[1] * m.F.N), n[2]])
    return n / np.linalg.norm(n)
