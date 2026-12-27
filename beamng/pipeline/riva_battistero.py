"""The baptistery of San Giovanni at Riva San Vitale (about the year 500, the oldest Christian building that still stands in Switzerland; step
"riva"): the square block with its four small corner roofs, the octagon that rises out of it, the apse, and round it the sunken paved
court with its retaining walls and stairs, the well, the cobbled yard of the parish house.
Measures from swisstopo's surface model (0.5 m), looks from the photos of docs/riva_foto.md.

Frame: the centre of the octagon, u to the apse (east), v to the north, z absolute.
"""
import math

import gottardo_kit as gk
import numpy as np
import shapely
from airolo_kit import TILES, box, rect
from gottardo_kit import METAL, PLASTER, SHEET, SMOOTH, hue
from riva_kit import COPPI, CORSI, GNEISS, LASTRE, PIETRA, SASSI, TOP, Casa, drape, frame, ngon
from shapely.geometry import Point, Polygon
from stazioni_kit import Side, arch, pl

O, TURN = (8079.0, -9534.9), -7.6
H = 4.2                                     # half the side of the square
C = H * math.tan(math.pi / 8)               # half the side of the octagon
COURT, YARD = 272.28, 273.15
ZC, ZO, ZE, ZT = 279.6, 280.5, 282.72, 285.25   # corner eaves, where the corner roofs meet the octagon, its eaves, its top
STONE, UPPER, LIME = (218, 211, 197), (208, 202, 190), (200, 193, 178)
RED = (190, 150, 122)                       # the reddish stone of the door frames
IRON = (46, 46, 48)


class Battistero(Casa):
    N = None
    F = frame(O, TURN)
    P = [(-H, -H), (7.4, -H), (7.4, H), (-H, H)]

    def outline(self):
        return Polygon([(-H, -H), (H, -H), (H, H), (-H, H)]).buffer(0.75).union(Point(H + 0.9, 0).buffer(3.0))

    def wall_outline(self):
        """The low walls the level has across the yard and the court: these here take their place."""
        return Polygon([(-17.2, 9.4), (-6.0, 10.0), (-6.0, 7.0), (8.0, 7.6), (8.0, -8.0), (-2.0, -7.8), (-6.0, -6.0), (-17.8, -5.6)])

    def draw(self, m, d, A):
        self.body(m, d, A)
        self.apse(m, d, A)
        self.court(m, d, A)

    # ------------------------------------------------------------ the square block and the octagon
    def body(self, m, d, A):
        z0 = COURT - 1.0
        W = [((-H, H), (-H, -H)), ((-H, -H), (H, -H)), ((H, -H), (H, H)), ((H, H), (-H, H))]     # west, south, east, north
        for i, (a, b) in enumerate(W):
            s = Side(a, b)
            L = s.L
            low = Polygon([(0, z0), (L, z0), (L, ZC), (H + C, ZO), (H + C, ZO + 0.02), (H - C, ZO + 0.02), (H - C, ZO), (0, ZC)])
            up = box(H - C, ZO, H + C, ZE)
            ops = []
            if i == 0:
                ops = [(arch(H, 272.98, 1.15, 2.25), "bat_porta"), (arch(H, 277.15, 0.62, 1.7), "bat_fin")]
            elif i in (1, 3):
                x = 3.1 if i == 1 else 4.7
                ops = [(rect(x, COURT + 0.05, 1.05, 2.05), "bat_porta_n"), (arch(H, 277.2, 0.6, 1.6), "bat_fin")]
            gk.wall(m, d, A, s, low, ops, STONE, PIETRA, reveal=0.38)
            s.panel(m, CORSI, up, hue(CORSI, UPPER), 0.0, gk.TILE[CORSI])
            holes = shapely.unary_union([g for g, _ in ops]) if ops else Polygon()
            self.age(d, s, i, holes)
            for g, c in ops:
                x0, a0, x1, a1 = g.bounds
                if c == "bat_fin":                                # plastered round, the splay bright
                    s.plate(d, arch((x0 + x1) / 2, a0 - 0.12, 0.98, 2.0).difference(g), pl((214, 208, 194)), 0.0, 0.03)
                    s.box(d, x0 - 0.2, x1 + 0.2, a0 - 0.2, a0 - 0.1, hue(SMOOTH, GNEISS), 0.1, 0.0, SMOOTH)
                elif c == "bat_porta":
                    s.plate(d, arch(H, 272.98, 1.71, 2.53).difference(g), hue(SMOOTH, RED), 0.0, 0.05, SMOOTH)
                    s.box(d, x0 - 0.42, x1 + 0.42, a0 - 0.16, a0, hue(SMOOTH, RED), 0.12, 0.0, SMOOTH)
                    s.box(d, x0 + 0.05, x1 - 0.05, a0, a0 + 0.17, (122, 58, 42), 0.1, -0.2, METAL)
                    s.fill(d, A, "fiori", box(x0 + 0.02, a0 + 0.08, x1 - 0.02, a0 + 0.52), 0.11, "mp_kit_cut")
                else:                                             # the side doors: stone jambs, a plastered lunette under an arch
                    x = (x0 + x1) / 2
                    s.plate(d, arch(x, COURT, 1.7, 3.0).difference(arch(x, COURT, 1.16, 2.73)), hue(CORSI, (196, 182, 160)), 0.0, 0.05, CORSI, 3.0)
                    s.panel(d, PLASTER, arch(x, a1 + 0.1, 1.14, 0.6, rise=0.57), pl((216, 210, 196)), 0.012)
                    s.box(d, x - 0.7, x + 0.7, a1, a1 + 0.13, hue(SMOOTH, GNEISS), 0.03, 0.0, SMOOTH)
                    s.box(m, x - 0.75, x + 0.75, COURT - 0.4, COURT + 0.08, hue(SMOOTH, GNEISS), 0.35, 0.0, SMOOTH)
            if i == 0:                                            # the corbels of a porch that is gone
                for x in (0.6, 3.05, 4.2, 5.35, 7.55):
                    s.plate(d, Polygon([(x - 0.14, 276.75), (x + 0.14, 276.75), (x + 0.11, 276.45), (x - 0.11, 276.45)]), hue(SMOOTH, (104, 98, 88)), 0.0, 0.34, SMOOTH)
            for x, z1 in ((0.0, ZC), (L - 0.55, ZC)):             # the corner stones
                z, k = COURT + 0.2, 0
                while z < z1 - 0.5:
                    w = 0.55 if k % 2 else 0.36
                    a = x if x == 0.0 else L - w
                    s.box(d, a, a + w, z, z + 0.3, hue(CORSI, (202, 196, 184)), 0.02, 0.0, CORSI)
                    z, k = z + 0.32, k + 1
        c0 = [(H, H), (-H, H), (-H, -H), (H, -H)]
        for q in c0:                                              # the corner roofs and the slanting sides behind them
            sx, sy = np.sign(q)
            e, f = np.array([sx * C, sy * H]), np.array([sx * H, sy * C])
            a, b = (f, e) if sx * sy > 0 else (e, f)
            Side(a, b).panel(m, CORSI, box(0, ZO - 0.25, 2 * C, ZE), hue(CORSI, UPPER), 0.0, gk.TILE[CORSI])
            t = np.array([-sx, sy]) * (1 if sx * sy > 0 else -1)
            P = [e + (0, sy * 0.28), np.array(q) + (sx * 0.28, sy * 0.28), f + (sx * 0.28, 0), f, e]
            r = gk.Roof(P, [(np.array(q, float), np.array(q, float) + t, ZC + 0.05, 0.518)], 0.0)
            r.build(m, TILES, COPPI, th=0.11, trim=(150, 118, 96), soffit=(170, 150, 128))
        ring = ngon((0, 0), H)
        for r, z, h, col in ((0.1, ZE - 0.34, 0.12, (186, 140, 112)), (0.2, ZE - 0.2, 0.22, (196, 178, 156))):    # the cornice of brick
            for s in gk.sides(ring):
                s.box(d, -r * 0.4, s.L + r * 0.4, z, z + h, pl(col), r)
        roof = gk.eaves(ring, ZE + 0.02, (ZT - ZE) / H, 0.42)
        roof.build(m, TILES, COPPI, trim=(74, 72, 68), soffit=(150, 132, 112))
        roof.ridges(d, TILES, COPPI, 0.09)
        d.tube(SMOOTH, [d.F.W(0, 0, ZT - 0.1), d.F.W(0, 0, ZT + 0.22)], 0.24, hue(SMOOTH, GNEISS), 8)
        d.tube(SMOOTH, [d.F.W(0, 0, ZT + 0.2), d.F.W(0, 0, ZT + 0.45)], 0.1, hue(SMOOTH, GNEISS), 8)
        d.tube(METAL, [d.F.W(0, 0, ZT + 0.4), d.F.W(0, 0, ZT + 1.55)], 0.022, IRON, 5)
        for a in (0.0, math.pi / 3, 2 * math.pi / 3):             # the star on the cross
            v, z = 0.24 * math.cos(a), 0.24 * math.sin(a)
            d.tube(METAL, [d.F.W(0, -v, ZT + 1.25 - z), d.F.W(0, v, ZT + 1.25 + z)], 0.018, IRON, 4)
        for a in np.arange(8):                                    # the gutter under the tiles, two pipes
            p, q = (np.array(ngon((0, 0), H + 0.46)[(a + k) % 8]) for k in (0, 1))
            d.tube(METAL, [d.F.W(*p, ZE - 0.2), d.F.W(*q, ZE - 0.2)], 0.06, (62, 70, 66), 6)
        for u, v in ((-C - 0.35, -H - 0.09), (-C + 0.5, H + 0.09)):
            d.tube(METAL, [d.F.W(u, v, COURT), d.F.W(u, v, ZE - 0.25)], 0.05, (62, 70, 66), 6)

    def age(self, d, s, i, holes):
        """What is left of old plaster, a brown and a dark stain: patches with ragged edges on the stone."""
        rng = np.random.default_rng(500 + i)
        body = box(0.75, COURT + 0.35, s.L - 0.75, ZC - 0.3).difference(holes.buffer(0.25) if not holes.is_empty else holes)
        if i == 0:
            spots = [(5.9, 275.6, 0.75, 0.7, LIME), (4.2, 276.0, 0.62, 0.36, LIME), (7.0, 278.6, 0.7, 0.35, (190, 160, 126)), (1.5, 274.2, 0.45, 0.5, LIME), (6.6, 274.4, 0.3, 0.4, LIME)]
        else:
            spots = [(rng.uniform(1.2, 7.2), rng.uniform(273.4, 279), rng.uniform(0.4, 0.9), rng.uniform(0.3, 0.8), LIME if k % 3 else (190, 162, 130)) for k in range(6)]
        for x, z, a, b, col in spots:
            t = np.linspace(0, 2 * np.pi, 19)[:-1]
            r = 1 + 0.28 * np.sin(3 * t + rng.uniform(0, 6)) + rng.uniform(-0.16, 0.16, len(t))
            g = Polygon(np.c_[x + a * r * np.cos(t), z + b * r * np.sin(t)]).buffer(0).intersection(body)
            s.panel(d, PLASTER, g, pl(col), 0.012)

    # ------------------------------------------------------------ the apse
    def apse(self, m, d, A):
        r, c, zt = 2.2, H + 0.9, 277.55
        t = np.linspace(-math.pi / 2, math.pi / 2, 10)
        R = [(H - 0.05, -r)] + [(c + r * math.cos(a), r * math.sin(a)) for a in t] + [(H - 0.05, r)]
        for k, (a, b) in enumerate(zip(R[:-1], R[1:])):
            s = Side(a, b)
            ops = [(arch(s.L / 2, 275.35, 0.2, 0.75), "nero")] if k in (3, 5, 7) else []
            gk.wall(m, d, A, s, box(0, COURT - 1.0, s.L, 275.0), [], STONE, PIETRA)
            gk.wall(m, d, A, s, box(0, 275.0, s.L, zt), ops, (194, 180, 158), PLASTER, reveal=0.22)
            if 0 < k < len(R) - 2:                                # flat strips and blind arches
                g = box(0, 275.05, s.L, zt - 0.02).difference(arch(s.L / 2, 274.9, s.L * 0.72, 2.1))
                s.plate(d, g, pl((206, 194, 172)), 0.0, 0.06)
            s.box(d, 0, s.L, zt - 0.06, zt + 0.08, pl((176, 150, 124)), 0.14)
        E = [(H - 0.02, -r - 0.32)] + [(c + (r + 0.32) * math.cos(a), (r + 0.32) * math.sin(a)) for a in t] + [(H - 0.02, r + 0.32)]
        col = hue(SHEET, (124, 142, 126))
        for a, b in zip(E[:-1], E[1:]):                           # the half cone of green copper
            o = np.array(a) + b - (2 * H, 0)
            m.face(SHEET, (*a, zt + 0.08), (*b, zt + 0.08), (H, 0, zt + 0.95), (H, 0, zt + 0.95), (*(o * 0.2), 1.0), col, 4.0)
            m.face(SHEET, (*a, zt), (*b, zt), (*b, zt + 0.08), (*a, zt + 0.08), (*o, 0), col, 4.0)
            m.face(PLASTER, (*a, zt), (*b, zt), (H, 0, zt), (H, 0, zt), (0, 0, -1), pl((150, 140, 124)), 4.0)

    # ------------------------------------------------------------ the court, the yard, the well
    def court(self, m, d, A):
        own = Polygon([(-H, -H), (H, -H), (H, H), (-H, H)]).union(Point(H + 0.9, 0).buffer(2.2))
        low = Polygon([(-5.7, -7.2), (-2.0, -8.0), (7.9, -8.3), (8.2, 7.2), (-5.7, 6.4)]).difference(own)
        drape(m, low, lambda u, v: max(self.g(u, v) + TOP, COURT), (142, 144, 138), LASTRE, up=0.01, step=1.0)
        yard = Polygon([(-16.0, 8.9), (-6.1, 9.6), (-6.1, -5.6), (-14.0, -5.6), (-17.6, -5.6)])
        drape(m, yard, lambda u, v: max(self.g(u, v) + TOP, YARD), (132, 134, 112), SASSI, up=0.01, step=1.0)
        cap = GNEISS
        gk.low_wall(m, [(-5.9, -3.9), (-5.9, 4.3)], lambda u, v: COURT, 1.18, 0.34, (172, 160, 142), PLASTER, 4.0, 0.6, cap)      # between yard and court
        for v0, sg in ((4.3, 1), (-3.9, -1)):                     # the stairs at both its ends
            n = 5
            for i in range(n):
                z = YARD - (YARD - COURT) * (i + 1) / n
                q = -6.1 + 0.34 * i
                a, b = sorted((v0 + sg * 0.15, v0 + sg * 1.75))
                m.box(SMOOTH, q, q + 0.36, a, b, COURT - 0.4, z + (YARD - COURT) / n, hue(SMOOTH, (138, 142, 138)), 2.0)
            for q in (v0 + sg * 0.1,):
                for u, z in ((-6.0, YARD), (-4.6, COURT)):
                    d.tube(METAL, [d.F.W(u, q, z), d.F.W(u, q, z + 0.95)], 0.022, IRON, 5)
                d.tube(METAL, [d.F.W(-6.0, q, YARD + 0.95), d.F.W(-4.6, q, COURT + 0.95)], 0.022, IRON, 5)
        for v in np.arange(-3.6, 4.2, 1.5):                       # the low rail on the wall
            d.tube(METAL, [d.F.W(-6.02, v, COURT + 1.2), d.F.W(-6.02, v, COURT + 1.42)], 0.016, IRON, 4)
        d.tube(METAL, [d.F.W(-6.02, -3.7, COURT + 1.42), d.F.W(-6.02, 4.1, COURT + 1.42)], 0.02, IRON, 5)
        gk.low_wall(m, [(8.5, -8.6), (8.6, 7.4)], lambda u, v: COURT, 1.2, 0.4, (156, 148, 134), PIETRA, 4.0, 0.6, cap)            # to the garden
        d.tube(METAL, [d.F.W(8.55, -8.3, COURT + 1.95), d.F.W(8.65, 7.2, COURT + 1.95)], 0.022, IRON, 5)
        for v in np.linspace(-8.3, 7.2, 9):
            d.tube(METAL, [d.F.W(8.6, v, COURT + 1.2), d.F.W(8.6, v, COURT + 1.95)], 0.018, IRON, 4)
        siepe(d, 9.7, -8.4, 7.2, lambda v: self.g(9.7, v), 1.75, 1.25)
        w = (6.75, -4.4)                                          # the well with its iron grille
        wz = COURT + 0.02
        T = np.linspace(0, 2 * np.pi, 17)
        for a, b in zip(T[:-1], T[1:]):
            p, q = ((math.cos(x), math.sin(x)) for x in (a, b))
            f = lambda r, c_, z: (w[0] + r * c_[0], w[1] + r * c_[1], z)
            m.face(PIETRA, f(.98, p, wz - .3), f(.98, q, wz - .3), f(.98, q, wz + .52), f(.98, p, wz + .52), (*(np.add(p, q)), 0), hue(PIETRA, (170, 162, 148)), 3.0)
            m.face(SMOOTH, f(1.08, p, wz + .6), f(1.08, q, wz + .6), f(.62, q, wz + .6), f(.62, p, wz + .6), (0, 0, 1), hue(SMOOTH, GNEISS), 2.0)
            m.face(SMOOTH, f(1.08, p, wz + .5), f(1.08, q, wz + .5), f(1.08, q, wz + .6), f(1.08, p, wz + .6), (*(np.add(p, q)), 0), hue(SMOOTH, GNEISS), 2.0)
            m.face(METAL, f(.62, p, wz + .55), f(.62, q, wz + .55), (*w, wz + .55), (*w, wz + .55), (0, 0, 1), (30, 32, 34), 2.0)
        for x in np.arange(-0.5, 0.55, 0.125):
            y = math.sqrt(0.62 ** 2 - x * x)
            d.box(METAL, w[0] + x - .012, w[0] + x + .012, w[1] - y, w[1] + y, wz + .56, wz + .59, (96, 92, 88))
            d.box(METAL, w[0] - y, w[0] + y, w[1] + x - .012, w[1] + x + .012, wz + .56, wz + .59, (96, 92, 88))
        s = Side((-5.2, 5.6), (-5.2, 4.95))                       # the panel that tells what it is
        d.tube(METAL, [d.F.W(-5.2, 5.28, COURT), d.F.W(-5.2, 5.28, COURT + 2.3)], 0.03, IRON, 5)
        z = COURT + 1.55
        s.box(d, 0, s.L, z, z + 0.78, (196, 200, 198), 0.03, 0.0, METAL)
        s.fill(d, A, "bat_info", box(0.01, z + 0.01, s.L - 0.01, z + 0.77), 0.036)


def siepe(d, u, v0, v1, g, h, w):
    """A clipped hedge along v: a body of leaves with an uneven skin."""
    rng = np.random.default_rng(7)
    n = int((v1 - v0) / 0.45)
    V = np.linspace(v0, v1, n + 1)
    J = rng.uniform(-0.09, 0.09, (n + 1, 4))
    P = [[(u - w / 2 + J[i, 0], v, g(v) - 0.2), (u - w / 2 + J[i, 1], v, g(v) + h * 0.93 + J[i, 2]), (u + w / 2 + J[i, 3], v, g(v) + h * 0.93 + J[i, 0]), (u + w / 2 - J[i, 1], v, g(v) - 0.2)]
         for i, v in enumerate(V)]
    for i in range(n):
        c = int(rng.integers(-10, 12))
        a, b = P[i], P[i + 1]
        for k, nn in ((0, (-1, 0, 0.1)), (1, (0, 0, 1)), (2, (1, 0, 0.1))):
            d.face(SIEPE, a[k], b[k], b[k + 1], a[k + 1], nn, (128 + c, 134 + c, 122 + c), 1.6)
    for e, nn in ((P[0], -1), (P[-1], 1)):
        d.face(SIEPE, *e, (0, nn, 0), (128, 134, 122), 1.6)


SIEPE = "mp_kit_siepe"
