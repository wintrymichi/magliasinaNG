"""The funicular Locarno - Madonna del Sasso by hand from free photos (2026-12-26): the grey-green corner house at the crossing with the passage to
the lower station and the station's canopy behind it, the stops Grand Hotel, Belvedere and Santuario, the stone viaduct under the
sanctuary, the station of Orselina, the two blue cars. The track is the level's own (railway.py).

The heights of the rails (LINE) were read from the finished zone. The two cars hang on one rope: one stands as far from the bottom as the other from the
top. Photos: docs/madonna_sasso_foto.md. Names are parodies.
"""
import math
import numpy as np
import shapely
from shapely.geometry import Polygon, box
from PIL import Image, ImageDraw
import bellinzona_kit as bk
import case_kit as kit
import facciate as fc
import locarno_case as lc
import sasso_kit as sk
from case_kit import Frame, PLASTER, PLASTER_MEAN, tint
from facciate import DEPTH, STONE, arch, rect
from locarno_castello import RUBBLE, RUBBLE_TILE
from lugano_riva import Extra, atlas
from sasso_kit import ATLAS, CUT, GRANITE, METAL, WHITE

# the middle of the track and the height of the rail: the stretch in the town, at Belvedere, on the viaduct
TOWN = [(-5744.0, 19865.3, 202.65), (-5758.1, 19870.3, 204.34), (-5772.3, 19875.3, 205.86), (-5786.4, 19880.3, 207.54), (-5800.6, 19885.2, 208.98), (-5814.7, 19890.2, 210.48),
        (-5828.7, 19895.7, 212.04), (-5842.2, 19902.3, 213.47), (-5850.9, 19907.2, 214.63), (-5859.4, 19912.5, 215.64), (-5871.5, 19921.2, 217.34), (-5883.0, 19930.9, 219.29),
        (-5893.7, 19941.4, 221.15), (-5903.5, 19952.7, 223.31), (-5912.5, 19964.7, 225.7)]
BELVEDERE = [(-5963.3, 20060.9, 244.3), (-5968.7, 20069.3, 246.3), (-5974.5, 20077.5, 248.15), (-5980.2, 20085.7, 249.9), (-5985.8, 20094.0, 251.8)]
SASSO = [(-6087.0, 20299.6, 313.11), (-6090.4, 20303.3, 314.44), (-6093.8, 20307.0, 315.95), (-6097.6, 20310.1, 317.52), (-6101.2, 20313.6, 319.08), (-6105.0, 20316.9, 320.59),
         (-6108.9, 20320.0, 322.08), (-6112.9, 20323.0, 323.60), (-6117.0, 20325.8, 325.13), (-6121.2, 20328.5, 326.63), (-6125.5, 20331.1, 328.12), (-6129.9, 20333.5, 329.60),
         (-6134.3, 20335.8, 331.11), (-6138.8, 20337.9, 332.61), (-6143.4, 20339.9, 334.12), (-6148.1, 20341.7, 335.63), (-6152.8, 20343.4, 337.15), (-6157.5, 20344.9, 338.66),
         (-6162.4, 20346.3, 338.17), (-6167.2, 20347.4, 339.40), (-6172.1, 20348.4, 342.18), (-6177.0, 20349.3, 344.18), (-6182.0, 20350.1, 345.79), (-6186.9, 20350.9, 347.37),
         (-6191.8, 20351.6, 348.95), (-6196.8, 20352.4, 350.53), (-6201.7, 20353.1, 352.10), (-6206.7, 20353.9, 353.53), (-6211.6, 20354.6, 355.14)]
VIADUCT = (9.0, 138.0)                                     # m along SASSO
ARCHES = [21.0 + 10.6 * i for i in range(7)] + [112.5, 123.1]
BLUE, ROOF_WHITE, RED = (24, 104, 182), (232, 234, 236), (200, 36, 40)
SAGE, SAND = (168, 180, 166), (214, 184, 156)


class Line:
    """A stretch of the track: point, direction and height at s metres from its start."""

    def __init__(self, pts):
        self.P = np.array(pts, float)
        self.S = np.r_[0, np.cumsum(np.hypot(*np.diff(self.P[:, :2], axis=0).T))]

    def at(self, s):
        return np.array([np.interp(s, self.S, self.P[:, k]) for k in range(3)])

    def frame(self, s, e=1.0):
        """(point, unit vector along the plan, to the left of it, rise per metre)."""
        a, b = self.at(max(s - e, 0)), self.at(min(s + e, self.S[-1]))
        L = np.hypot(*(b - a)[:2])
        t = (b - a)[:2] / L
        return self.at(s), t, np.array([-t[1], t[0]]), (b - a)[2] / L

    def off(self, s, v, dz=0.0):
        p, _, n, _ = self.frame(s)
        return np.array([*(p[:2] + n * v), p[2] + dz])


class Free(sk.Pianta, Extra):
    """A piece drawn in level coordinates that takes nothing away: F has its axes along x and y."""
    AT = (0.0, 0.0)

    @property
    def F(self):
        return Frame(self.AT, (self.AT[0] + 1.0, self.AT[1]))

    def outline(self):
        return box(-0.01, -0.01, 0.01, 0.01)

    def uv(self, p):
        return (p[0] - self.AT[0], p[1] - self.AT[1])


# ------------------------------------------------------------------ the cars
def carrozza(name, line, s):
    """A car 14.2 m long whose middle stands at s, its floor parallel to the track; the open platform at the lower end."""
    ln = Line(line)
    mid = ln.at(s)

    class Carrozza(Free):
        AT = (float(mid[0]), float(mid[1]))

        def build(self, A, g):
            m, d = self.m, self.d
            a, b = ln.at(s - 5.5), ln.at(s + 5.5)            # the two bogies
            t = (b - a) / np.linalg.norm(b - a)
            n = np.array([-t[1], t[0], 0.0]) / np.hypot(t[0], t[1])
            up = np.cross(t, n)
            up = up if up[2] > 0 else -up
            c = (a + b) / 2
            W = lambda u, v, h: c + t * u + n * v + up * h
            L, w, lo, hi = 7.1, 1.2, 0.62, 3.3
            q = lambda mesh, mat, P, nn, col, uv=((0, 0), (1, 0), (1, 1), (0, 1)): mesh.quad(mat, [W(*p) for p in P], nn, list(uv), col)
            r = 0.28                                         # the rounded edge between wall and roof
            for k in (-1, 1):
                q(m, METAL, [(-L, k * w, lo), (L, k * w, lo), (L, k * w, hi - r), (-L, k * w, hi - r)], n * k, BLUE)
                x0, y0, x1, y1 = A.cells["fianco"]
                o = k * (w + 0.015)
                q(d, ATLAS, [(-L, o, lo + 0.06), (L, o, lo + 0.06), (L, o, hi - r), (-L, o, hi - r)], n * k, (255, 255, 255), ((x0, y0), (x1, y0), (x1, y1), (x0, y1)))
                e = 0.7071
                q(m, METAL, [(-L, k * w, hi - r), (L, k * w, hi - r), (L, k * (w - r), hi), (-L, k * (w - r), hi)], (n * k + up) * e, ROOF_WHITE)
            q(m, METAL, [(-L, -(w - r), hi), (L, -(w - r), hi), (L, w - r, hi), (-L, w - r, hi)], up, ROOF_WHITE)
            q(m, METAL, [(-L, -w, lo), (L, -w, lo), (L, w, lo), (-L, w, lo)], -up, (40, 44, 48))
            for u, k in ((-L, -1), (L, 1)):
                P = [(u, -w, lo), (u, w, lo), (u, w, hi - r), (u, w - r, hi), (u, -(w - r), hi), (u, -w, hi - r)]
                for i in range(1, 5):
                    m.tri(METAL, [W(*P[0]), W(*P[i]), W(*P[i + 1])], t * k, [(0, 0), (1, 0), (1, 1)], BLUE)
                x0, y0, x1, y1 = A.cells["muso"]
                f = u + k * 0.02
                q(d, ATLAS, [(f, k * -w * 0.94, lo + 0.1), (f, k * w * 0.94, lo + 0.1), (f, k * w * 0.94, hi - 0.24), (f, k * -w * 0.94, hi - 0.24)], t * k, (255, 255, 255),
                  ((x0, y0), (x1, y0), (x1, y1), (x0, y1)))

            def bar(p0, p1, rad, col):
                d.tube(METAL, [W(*p0), W(*p1)], rad, col, k=5)
            for v in (-0.62, 0.62):                          # frame, wheels
                bar((-L + 0.5, v, 0.5), (L - 0.5, v, 0.5), 0.12, (54, 58, 62))
                for u in (-6.0, -4.9, 4.9, 6.0):
                    bar((u, v * 0.86, 0.24), (u, v * 0.72, 0.24), 0.3, (70, 66, 62))
            # the open platform for luggage, its railing and flags
            q(m, METAL, [(-L - 1.5, -w * 0.9, lo + 0.05), (-L, -w * 0.9, lo + 0.05), (-L, w * 0.9, lo + 0.05), (-L - 1.5, w * 0.9, lo + 0.05)], up, (90, 94, 98))
            q(d, METAL, [(-L - 1.5, -w * 0.9, lo - 0.05), (-L, -w * 0.9, lo - 0.05), (-L, w * 0.9, lo - 0.05), (-L - 1.5, w * 0.9, lo - 0.05)], -up, (50, 52, 54))
            for h in (0.55, 0.85, 1.15):
                bar((-L - 1.5, -w * 0.9, lo + h), (-L - 1.5, w * 0.9, lo + h), 0.025, (236, 236, 236))
                for v in (-w * 0.9, w * 0.9):
                    bar((-L - 1.5, v, lo + h), (-L, v, lo + h), 0.025, (236, 236, 236))
            for v in (-w * 0.9, -0.36, 0.36, w * 0.9):
                bar((-L - 1.5, v, lo), (-L - 1.5, v, lo + 1.15), 0.03, (236, 236, 236))
            for v in (-w * 0.8, w * 0.8):
                bar((-L - 1.45, v, lo + 1.0), (-L - 1.6, v, lo + 2.0), 0.02, (200, 200, 200))
                for k in (-1, 1):
                    q(d, METAL, [(-L - 1.5, v, lo + 1.3), (-L - 1.2, v + 0.3, lo + 1.1), (-L - 1.24, v + 0.3, lo + 1.75), (-L - 1.6, v, lo + 1.95)], n * k, RED)
            # what stands on the roof
            for u in (-4.6, -1.4, 2.2, 5.0):
                bk_ring = [W(u + 0.22 * math.cos(x), 0.22 * math.sin(x), hi + 0.16) for x in np.arange(8) * math.pi / 4]
                base = [W(u + 0.3 * math.cos(x), 0.3 * math.sin(x), hi) for x in np.arange(8) * math.pi / 4]
                for i in range(8):
                    j = (i + 1) % 8
                    d.quad(METAL, [base[i], base[j], bk_ring[j], bk_ring[i]], bk_ring[i] - W(u, 0, hi - 0.3), [(0, 0), (1, 0), (1, 1), (0, 1)], (206, 208, 210))
                    d.tri(METAL, [W(u, 0, hi + 0.16), bk_ring[i], bk_ring[j]], up, [(0, 0), (1, 0), (1, 1)], (206, 208, 210))
            for v in (-0.5, 0.5):                            # the contact arm for the lights
                bar((-3.2, v, hi + 0.05), (-2.2, v * 0.8, hi + 0.75), 0.025, (120, 122, 122))
            bar((-2.2, -0.75, hi + 0.78), (-2.2, 0.75, hi + 0.78), 0.03, (150, 110, 70))
    Carrozza.__name__ = name
    return Carrozza


# ------------------------------------------------------------------ the viaduct
class Viadotto(Free):
    """The curved viaduct of squared stone under the sanctuary: high round arches, the sleepers stick out over its edge."""
    AT = (-6143.0, 20339.0)

    def build(self, A, g):
        m, ln = self.m, Line(SASSO)
        s0, s1 = VIADUCT
        half, R = 1.45, 4.0
        S = np.unique(np.r_[np.arange(s0, s1, 3.0), s1])
        top = lambda s: ln.at(s)[2] - 0.42
        low = lambda s: min(float(g(*ln.off(s, v)[:2])) for v in (-half - 0.4, half + 0.4)) - 1.0
        body = Polygon([*[(s, low(s)) for s in S], *[(s, top(s)) for s in S[::-1]]]).buffer(0)
        holes = []
        for c in ARCHES:
            zc = top(c) - R * math.hypot(1, ln.frame(c, R)[3]) - 1.0
            b = min(low(c - R), low(c), low(c + R)) - 1.0
            if zc > b + 1.5:
                holes.append((c, zc, arch(c, b, 2 * R, zc - b + R, 17)))
        H = shapely.unary_union([h for _, _, h in holes])
        body = body.difference(H)
        rings = shapely.unary_union([h.buffer(0.55, quad_segs=5) for _, _, h in holes]).difference(H).intersection(body)
        rings = rings.intersection(shapely.unary_union([box(c - R - 1, zc, c + R + 1, zc + 9) for c, zc, _ in holes]))
        plain = body.difference(rings)
        col, bright = (214, 196, 176), (240, 232, 216)

        def skin(shape, v, k, c, mesh, tile=RUBBLE_TILE):
            for a, b in zip(S[:-1], S[1:]):
                part = shape.intersection(box(a, 0, b, 999))
                for p in getattr(part, "geoms", [part]):
                    if p.geom_type != "Polygon" or p.area < 1e-3:
                        continue
                    for t in shapely.constrained_delaunay_triangles(p).geoms:
                        Q = np.array(t.exterior.coords)[:3]
                        W = [np.array([*ln.off(q[0], v)[:2], q[1]]) for q in Q]
                        nn = ln.frame((a + b) / 2)[2] * k
                        mesh.tri(RUBBLE, W, np.array([*nn, 0]), [(q[0] / tile, q[1] / tile) for q in Q], c)
        for v, k in ((-half, -1), (half, 1)):
            skin(plain, v, k, col, m)
            skin(rings, v, k, bright, m, 1.7)
        for c, zc, h in holes:                               # the soffits
            P = np.array(h.exterior.coords)
            for a, b in zip(P[:-1], P[1:]):
                if abs(a[1] - b[1]) < 1e-6 and a[1] < zc - 1:
                    continue
                X = [np.array([*ln.off(a[0], -half)[:2], a[1]]), np.array([*ln.off(b[0], -half)[:2], b[1]]), np.array([*ln.off(b[0], half)[:2], b[1]]), np.array([*ln.off(a[0], half)[:2], a[1]])]
                mid = np.array([*ln.at(c)[:2], min(zc, (a[1] + b[1]) / 2)]) - np.mean(X, 0)
                e = float(np.hypot(*(b - a)))
                m.quad(RUBBLE, X, mid, [(0, 0), (e / 3.2, 0), (e / 3.2, 0.9), (0, 0.9)], (196, 182, 164))
        for a, b in zip(S[:-1], S[1:]):                      # the bed of the track, the granite edge
            for v0, v1, dz, c in ((-half - 0.12, half + 0.12, -0.42, (150, 146, 138)),):
                m.quad(STONE, [ln.off(a, v0, dz), ln.off(b, v0, dz), ln.off(b, v1, dz), ln.off(a, v1, dz)], (0, 0, 1), [(a / 2, 0), (b / 2, 0), (b / 2, 1.5), (a / 2, 1.5)], c)
                for v, k in ((v0, -1), (v1, 1)):
                    m.quad(STONE, [ln.off(a, v, dz - 0.3), ln.off(b, v, dz - 0.3), ln.off(b, v, dz), ln.off(a, v, dz)], np.array([*(ln.frame(a)[2] * k), 0]),
                           [(a / 2, 0), (b / 2, 0), (b / 2, 0.15), (a / 2, 0.15)], GRANITE)
                    m.quad(STONE, [ln.off(a, v, dz - 0.3), ln.off(b, v, dz - 0.3), ln.off(b, v * 0.9, dz - 0.3), ln.off(a, v * 0.9, dz - 0.3)], (0, 0, -1), [(0, 0), (1, 0), (1, 1), (0, 1)], GRANITE)


# ------------------------------------------------------------------ the stops
def fermata(name, line, s0, s1, sides, where, sign, roof=None, lamp=True, width=1.9):
    """A stop: platforms in steps beside the track from s0 to s1; sides: -1 right, 1 left going up; roof: (side, from, to)."""
    ln = Line(line)
    mid = ln.at((s0 + s1) / 2)

    class Fermata(Free):
        AT = (float(mid[0]), float(mid[1]))
        WHERE = where

        def build(self, A, g):
            m, d = self.m, self.d
            n = max(3, int(round((s1 - s0) / 1.25)))
            E = np.linspace(s0, s1, n + 1)
            for k in sides:
                v0, v1 = k * 1.42, k * (1.42 + width)
                for a, b in zip(E[:-1], E[1:]):
                    z = ln.at(b)[2] + 0.42
                    q = [ln.off(a, v0), ln.off(b, v0), ln.off(b, v1), ln.off(a, v1)]
                    low = min(float(g(*p[:2])) for p in q) - 0.7
                    m.prism(STONE, [self.uv(p) for p in q][::k], min(low, z - 0.5), z, (178, 176, 170), 2.0, top_col=(192, 190, 184))
                R = [ln.off(s, v1) for s in (s0, s1)]
                zs = [ln.at(s)[2] + 0.42 for s in (s0, s1)]
                ends = [ln.off(s, v0) for s in (s0, s1)]
                sk.rail(d, [self.uv(ends[0]), self.uv(R[0]), self.uv(R[1]), self.uv(ends[1])], [zs[0], zs[0], zs[1], zs[1]], h=1.05, col=(92, 120, 118), step=1.7, r=0.022)
            s = s0 + (s1 - s0) * 0.6
            k = sides[-1]
            p, t, nn, _ = ln.frame(s)
            c = ln.off(s, k * (1.42 + width - 0.25))
            z = p[2] + 0.42
            if lamp:                                         # the mushroom lamp with the blue sign
                u, v = self.uv(c)
                d.tube(METAL, [self.F.W(u, v, z), self.F.W(u, v, z + 3.6)], 0.05, (186, 190, 190), k=6)
                bk.lathe(d, METAL, u, v, [(0.1, z + 3.5), (0.42, z + 3.55), (0.5, z + 3.72), (0.44, z + 3.86), (0.1, z + 3.95)], (238, 238, 234), 12)
            a = c[:2] - t * 4.0                              # beside the lamp
            f = sk.Side(self, A, *((a, a + t * 3.2) if k < 0 else (a + t * 3.2, a)), 400.0)
            with f as f:                                     # the sign looks at the track
                f.d.box(METAL, 0.3, 2.9, DEPTH - 0.06, DEPTH - 0.02, z + 2.5, z + 2.86, (70, 128, 176))
                f.d.picture(CUT, 1.6, DEPTH - 0.02, z + 2.5, 2.6, 0.36, "+v", A, sign, off=0.012)
                f.d.picture(CUT, 1.6, DEPTH - 0.06, z + 2.5, 2.6, 0.36, "-v", A, sign, off=0.012)
                for u in (0.4, 2.8):
                    f.d.box(METAL, u - 0.03, u + 0.03, DEPTH - 0.07, DEPTH - 0.01, z - 0.8, z + 2.5, (150, 156, 156))
            if roof:
                k, a, b = roof
                v0, v1 = k * 1.35, k * (1.6 + width)
                h = 2.95
                P = [ln.off(a, v0, h), ln.off(b, v0, h), ln.off(b, v1, h - 0.25), ln.off(a, v1, h - 0.25)]
                self.roof([(*self.uv(p), p[2]) for p in P], col=(120, 74, 58), mat=METAL)
                for s_ in np.linspace(a + 0.4, b - 0.4, 3):
                    for v in (k * 1.75, v1 - k * 0.2):
                        q = ln.off(s_, v)
                        u_, w_ = self.uv(q)
                        d.box(METAL, u_ - 0.07, u_ + 0.07, w_ - 0.07, w_ + 0.07, q[2] - 0.2, q[2] + h - 0.1, (74, 60, 50))
                q0, q1 = ln.off(a + 0.6, v1 - k * 0.5), ln.off(b - 0.6, v1 - k * 0.5)       # the bench
                d.tube(METAL, [q0 + [0, 0, 0.9], q1 + [0, 0, 0.9]], 0.13, (146, 104, 66), k=4)
    Fermata.__name__ = name
    return Fermata


# ------------------------------------------------------------------ the lower station
def angolo(f):
    """The front of the corner house on the crossing: sandstone pilasters on grey-green, iron balconies, the passage at its right end."""
    L, G, x, d, A = f.L, f.G, f.x, f.d, f.A
    f.arcade = True                                          # solid ground floor and passage are drawn here
    pw, pu, ph = 2.5, 3.55, 204.68 - G                   # where the level's passage through the house comes out
    shops = [(rect(x(s), G + 0.12, 3.15, 2.85), c) for s, c in ((0.115, "vetrina_a"), (0.335, "vetrina_b"), (0.555, "vetrina_a"))]
    way = rect(pu, G - 0.6, pw, ph + 0.6)
    f.wall(f.z0, 204.75, (196, 176, 152), PLASTER, [*shops, (way, None)])
    f.plate(f.m, PLASTER, box(0, f.z0, pu - pw / 2, G + 4), fc.GLASS - 0.05, (90, 88, 84))
    f.plate(f.m, PLASTER, box(pu + pw / 2, f.z0, L, G + 4), fc.GLASS - 0.05, (90, 88, 84))
    pc = tint((206, 200, 188), PLASTER_MEAN)                 # the first metres of the passage: its old ends go with the old front
    uv = lambda p: f.m.F.uv(np.array([*p, 0.0]))
    r0, r1, l0, l1 = (uv(p) for p in ((-5711.45, 19855.75), (-5712.85, 19856.8), (-5712.6, 19853.75), (-5714.1, 19854.85)))
    for p, q, k in ((r0, r1, 1), (l0, l1, -1)):
        e = (p[0] - (0.02 if k < 0 else -0.02), DEPTH - 0.02)
        for a, b in ((e, p), (p, q)):
            f.m.face(PLASTER, (*a, G - 1), (*b, G - 1), (*b, 204.7), (*a, 204.7), (k, -0.3 * k, 0), pc, 2.0)
    f.m.face(PLASTER, (r0[0], DEPTH - 0.02, 204.69), (l0[0], DEPTH - 0.02, 204.69), (*l1, 204.69), (*r1, 204.69), (0, 0, -1), pc, 2.0)
    d.picture(ATLAS, x(0.86), DEPTH, 204.62, 3.5, 0.55, "+v", A, "insegna_funi", off=0.06)
    d.box(METAL, x(0.86) - 1.75, x(0.86) + 1.75, DEPTH, DEPTH + 0.05, 204.62, 205.17, (236, 238, 242), skip=("-v",))
    d.box(METAL, x(0.70), x(0.01), DEPTH, DEPTH + 0.12, G + 3.05, G + 3.6, (40, 42, 46), skip=("-v",))
    for s in (0.115, 0.555):
        d.picture(CUT, x(s), DEPTH + 0.12, G + 3.1, 2.4, 0.44, "+v", A, "monni", off=0.015)
    # the storeys
    axes = (0.115, 0.335, 0.555)
    W1 = [rect(x(s), 205.15, 1.15, 2.3) for s in axes]
    W2 = [rect(x(s), 208.55, 1.15, 2.25) for s in axes]
    W3 = [rect(x(s), 212.0, 1.05, 1.65) for s in axes]
    R1, R2, R3 = [[rect(x(0.875) + k * 0.62, z, 0.95, h) for k in (-1, 1)] for z, h in ((205.35, 1.9), (208.55, 2.3), (212.0, 1.65))]
    f.wall(204.75, 215.0, SAGE, PLASTER, [(w, "f_rullo") for w in (*W1, *W2, *W3, *R1, *R2, *R3)])
    for w in W1:
        f.surround(w, SAND, 0.16, hat="flat")
    for i, w in enumerate(W2):
        f.surround(w, SAND, 0.18, hat="curve")
        f.iron_balcony(w.centroid.x, 208.5, 2.0 if i != 1 else 2.0, 0.8)
    f.iron_balcony(W3[1].centroid.x, 211.95, 2.0, 0.75)
    for w in W3:
        f.surround(w, SAND, 0.15, hat=None)
    for row, hat in ((R1, None), (R2, None), (R3, None)):
        for w in row:
            f.surround(w, SAND, 0.13, hat=hat)
    m = x(0.875)                                             # the curved pediment over the double window
    t = np.linspace(-1, 1, 11)
    f.relief(Polygon([(m - 1.5, 211.05), (m + 1.5, 211.05), *[(m - q * 1.5, 211.15 + 0.5 * (1 - q * q)) for q in t]]), DEPTH, DEPTH + 0.2, SAND)
    f.iron_balcony(m, 208.5, 3.9, 0.95)
    f.iron_balcony((x(0.005) + x(0.69)) / 2, 204.95, x(0.005) - x(0.69), 0.9)
    for s, w in ((0.012, 0.5), (0.225, 0.42), (0.445, 0.42), (0.665, 0.42), (0.735, 0.62), (0.985, 0.55)):
        u = min(max(x(s), w / 2), L - w / 2)
        for i in range(24):                                  # pilasters of sandstone blocks
            z = 204.95 + 0.385 * i
            d.box(STONE, u - w / 2, u + w / 2, DEPTH, DEPTH + 0.1, z + 0.015, z + 0.37, SAND, 2.0, skip=("-v",))
        d.box(STONE, u - w / 2 - 0.08, u + w / 2 + 0.08, DEPTH, DEPTH + 0.18, 214.2, 214.45, SAND, 2.0, skip=("-v",))
    for s in (0.7, 0.985):
        u = min(x(s), L - 0.35)
        d.box(STONE, u - 0.4, u + 0.4, DEPTH, DEPTH + 0.14, G - 0.3, 204.7, (198, 170, 144), 2.0, skip=("-v",))
    f.band(204.3, 0.3, 0.12, SAND, pu + pw / 2 + 0.1, L)
    f.band(208.1, 0.16, 0.07, SAND, 0, L)
    f.cornice(214.45, 0.75, 0.7, SAND, 0, L, dentil=0.6)
    sign = shapely.unary_union([box(m - 2.0, 215.2, m + 2.0, 216.5), box(m - 1.2, 216.4, m + 1.2, 217.0), fc.lunette(m, 216.95, 0.45)])
    f.relief(sign, 0.0, DEPTH + 0.12, (226, 216, 196))
    d.picture(ATLAS, m, DEPTH + 0.12, 215.35, 3.7, 1.45, "+v", A, "insegna_tetto", off=0.015)
    sk.back_face(f, sign, 0.0, (206, 196, 178), STONE)


def fianco_casa(f):
    """The side of that house towards the restaurant and the track."""
    L, G, x = f.L, f.G, f.x
    W = [rect(x(s), z, 1.0, h) for z, h in ((205.3, 1.9), (208.6, 2.1), (212.0, 1.6)) for s in (0.2, 0.5, 0.8)]
    f.wall(f.z0, 215.0, SAGE, PLASTER, [(w, "f_rullo") for w in W])
    for w in W:
        f.surround(w, SAND, 0.13)
    f.quoins(G, 214.3, SAND, [(0, 1), (L, -1)], 0.55, 0.385, 0.08)
    f.band(204.55, 0.3, 0.1, SAND, 0, L)
    f.cornice(214.45, 0.75, 0.6, SAND, 0, L, dentil=0.6)
    for s, c in ((0.18, "manifesto_a"), (0.42, "manifesto_b")):
        f.d.picture(ATLAS, x(s), DEPTH, G + 0.7, 1.5, 2.1, "+v", f.A, c, off=0.03)


CASA = lc.corners("casa_angolo", [(-5728.3, 19864.35), (-5710.15, 19857.75), (-5719.45, 19842.45)], 198.6, 215.2, [fianco_casa, angolo])


class Pensilina(sk.Pianta):
    """The lower station under its canopy: boarded orange ceiling, dark iron columns, steps on both sides of the pit, ticket hut."""
    F = Frame((-5745.5, 19865.9), (-5732.0, 19861.1))        # u down along the track, v to its left (north-east)
    ZLO, ZHI = 202.0, 206.1
    KEEP_WALLS = True
    WHERE = "Locarno, stazione della funicolare"

    def outline(self):
        return box(0, -4.6, 15.5, 5.4)

    def build(self, A, g):
        self.A = A
        m, d = self.m, self.d
        rz = lambda u: float(np.interp(u, [0.0, 5.5], [202.65, 203.12]))       # the survey's ground under the roof stands high: no pit
        end, c0, c1 = 11.0, -4.4, 5.2
        m.face(METAL, (0.2, c0, 206.02), (16.2, c0, 206.02), (16.2, c1, 206.02), (0.2, c1, 206.02), (0, 0, -1), (190, 86, 50))
        for v in np.arange(c0 + 0.4, c1, 0.4):               # the joints of the boards, two lines of light
            d.face(METAL, (0.2, v, 206.01), (16.2, v, 206.01), (16.2, v + 0.03, 206.01), (0.2, v + 0.03, 206.01), (0, 0, -1), (120, 48, 28))
        for v in (c0, c1):
            d.box(METAL, 0.0, 16.4, v - 0.08, v + 0.08, 205.75, 206.12, (52, 46, 42))
        for u in (0.6, 5.4, 10.2, 15.0):
            for v in (c0 + 0.35, c1 - 0.35):
                f = self.F.W(u, v, 0)
                zf = min(float(g(*f[:2])), rz(min(u, end)) + 0.3) - 0.3
                bk.lathe(m, METAL, u, v, [(0.2, zf), (0.2, zf + 0.5), (0.11, zf + 0.62), (0.09, 205.2), (0.17, 205.4), (0.12, 205.8)], (48, 46, 46), 8)
                for s in (-1, 1):
                    d.tube(METAL, [self.F.W(u, v, 205.0), self.F.W(u + s * 0.65, v, 205.8)], 0.045, (48, 46, 46), k=4)
        for v0, v1 in ((1.3, c1 - 0.1), (c0 + 0.1, -1.3)):   # the platforms in steps, down towards the crossing
            for i in range(8):
                a, b = end * i / 8, end * (i + 1) / 8
                z = rz(b) + 0.42
                m.box(STONE, a, b, v0, v1, 199.4, z, (176, 172, 164), 2.0, skip=("-z",))
                d.box(STONE, b - 0.12, b + 0.005, v0, v1, z, z + 0.01, (214, 210, 200), 2.0, skip=("-z",))
        for v in (-1.3, 1.3):
            m.face(STONE, (0, v, 199.4), (end, v, 199.4), (end, v, rz(end) + 0.1), (0, v, rz(0) + 0.1), (0, -v, 0), (150, 146, 138), 2.0)
        # the track goes on to its end: rails, buffer
        m.face(METAL, (0, -1.3, rz(0) - 0.12), (end, -1.3, rz(end) - 0.02), (end, 1.3, rz(end) - 0.02), (0, 1.3, rz(0) - 0.12), (0, 0, 1), (66, 66, 66))
        for v in (-0.5, 0.5):
            d.tube(METAL, [self.F.W(u, v, rz(u) + 0.05) for u in (0.0, 5.5, end - 0.6)], 0.055, (128, 120, 112), k=4)
        for i in range(12):                                  # across the end of the track and down to the passage in steps
            z = rz(end) + 0.42 - max(i - 1, 0) * 0.2
            a = end - 0.25 if i == 0 else end + 0.75 + 0.33 * (i - 1)
            m.box(STONE, a, end + 0.75 + 0.33 * i, c0 + 0.1, c1 - 0.1, 199.4, z, (176, 172, 164), 2.0, skip=("-z",))
        d.box(METAL, end - 0.7, end - 0.35, -0.9, 0.9, rz(end) + 0.1, rz(end) + 0.5, (190, 40, 36))
        for u, v, c in ((3.2, c0 + 0.12, "manifesto_a"), (7.9, c0 + 0.12, "manifesto_b"), (12.4, c0 + 0.12, "manifesto_a")):
            d.box(METAL, u - 0.9, u + 0.9, v - 0.03, v + 0.03, rz(u) + 0.9, rz(u) + 3.0, (150, 140, 126))
            d.picture(ATLAS, u, v, rz(u) + 0.95, 1.6, 2.0, "+v", A, c, off=0.045)
        self.chiosco(A, g)

    def chiosco(self, A, g):
        """The white ticket hut at the upper end (the survey's little box gets a front)."""
        m, d = self.m, self.d
        z = 202.95
        m.box(PLASTER, -5.6, -0.4, 1.75, 4.4, 200.8, z + 2.75, tint(WHITE, PLASTER_MEAN), 2.0, skip=("-z",))
        m.box(METAL, -6.1, 0.3, 1.45, 4.8, z + 2.75, z + 2.95, (226, 226, 222))
        d.picture(ATLAS, -3.0, 1.75, z + 0.85, 3.6, 1.5, "-v", A, "sportello", off=0.03)
        d.picture(ATLAS, -0.4, 3.0, z, 0.95, 2.1, "+u", A, "porta_grigia", off=0.03)


# ------------------------------------------------------------------ the station of Orselina
CONCRETE = (214, 207, 188)


def liscio(f, z1=383.0, opens=(), cell="buio"):
    """The cast stone wall of the station: fluted pilasters, plain fields, a stepped cornice."""
    f.arcade = True
    L, G = f.L, f.G
    f.wall(f.z0, z1, CONCRETE, PLASTER, opens)
    f.plate(f.m, PLASTER, box(0, f.z0, L, min(z1, G + 3.2)), fc.GLASS - 0.05, (70, 68, 64))
    f.band(z1 - 0.55, 0.12, 0.07, CONCRETE, 0, L)
    f.band(z1 - 0.2, 0.22, 0.16, CONCRETE, 0, L)
    f.band(G - 0.2, 0.45, 0.04, (190, 184, 166), 0, L)


def scanalature(f, us, z1=382.45, w=0.62):
    for u in us:
        u = min(max(u, w / 2 + 0.02), f.L - w / 2 - 0.02)
        for i in range(4):
            a = u - w / 2 + w * (i + 0.12) / 4
            f.d.box(STONE, a, a + w * 0.19, DEPTH, DEPTH + 0.07, f.G + 0.25, z1, CONCRETE, 2.0, skip=("-v",))


def ala_est(f):
    """The wing along the road: big windows of coloured glass, advertising frames."""
    L, G = f.L, f.G
    wins = [rect(f.x(s), G + 0.95, 2.0, 2.0) for s in (0.13, 0.60)]
    liscio(f, opens=[(w, "finestrone") for w in wins])
    for w in wins:
        f.surround(w, CONCRETE, 0.16, 0.04)
    for s, c in ((0.33, "manifesto_a"), (0.82, "manifesto_b")):
        fr = rect(f.x(s), G + 0.75, 1.75, 2.2)
        f.relief(fr.buffer(0.14, join_style="mitre").difference(fr), DEPTH, DEPTH + 0.08, CONCRETE)
        f.d.picture(ATLAS, f.x(s), DEPTH, G + 0.75, 1.75, 2.2, "+v", f.A, c, off=0.02)
    scanalature(f, [f.x(s) for s in (0.01, 0.23, 0.44, 0.71, 0.99)])


def ala_sud(f):
    """Tall openings to the hall."""
    L, G = f.L, f.G
    n = max(1, int(round(L / 3.2)))
    H = [rect(L * (i + 0.5) / n, G - 0.3, min(1.45, L / n * 0.55), 2.95) for i in range(n)]
    liscio(f, opens=[(h, "atrio") for h in H] if L > 2.4 else [])
    scanalature(f, [L * i / n for i in range(n + 1)], w=0.5)


def ingresso(f):
    """The slanted corner: two fluted columns, the word over them, the dark hall."""
    L, G, d = f.L, f.G, f.d
    f.arcade = True
    h = rect(L / 2, G - 0.4, L - 0.7, 2.95)
    f.wall(f.z0, 383.0, CONCRETE, PLASTER, [(h, None)])
    dp, c = 1.7, tint((196, 190, 172), PLASTER_MEAN)
    a, b, t = 0.35, L - 0.35, G + 2.55
    f.m.face(PLASTER, (a, -dp, G - 1), (b, -dp, G - 1), (b, -dp, t), (a, -dp, t), (0, 1, 0), c, 2.0)
    for u, s in ((a, 1), (b, -1)):
        f.m.face(PLASTER, (u, -dp, G - 1), (u, 0.1, G - 1), (u, 0.1, t), (u, -dp, t), (s, 0, 0), c, 2.0)
    f.m.face(PLASTER, (a, -dp, t), (b, -dp, t), (b, 0.1, t), (a, 0.1, t), (0, 0, -1), c, 2.0)
    f.m.face(STONE, (a, -dp, G + 0.02), (b, -dp, G + 0.02), (b, DEPTH, G + 0.02), (a, DEPTH, G + 0.02), (0, 0, 1), (150, 146, 138), 2.0)
    d.picture(ATLAS, L * 0.36, -dp, G + 0.02, 1.3, 2.3, "+v", f.A, "cancello", off=0.03)
    d.picture(ATLAS, L * 0.74, -dp, G + 1.0, 0.7, 0.95, "+v", f.A, "orario", off=0.03)
    for u in (0.55, L - 0.55):
        bk.lathe(d, STONE, u, DEPTH + 0.02, [(0.26, G - 0.2), (0.26, G + 0.1), (0.21, G + 0.14), (0.2, t - 0.35), (0.25, t - 0.3), (0.27, t - 0.02)], CONCRETE, 16, fold=0.06)
    f.band(383.0 - 0.2, 0.22, 0.2, CONCRETE, 0, L)
    d.picture(CUT, L / 2, DEPTH, t + 0.14, 2.7, 0.52, "+v", f.A, "funicolare", off=0.03)
    for s in (-0.3, 0.35):                     # two flags on the roof
        p = [d.F.W(L / 2 + s, DEPTH - 0.3, 383.1), d.F.W(L / 2 + s, DEPTH + 0.35, 385.2)]
        d.tube(METAL, p, 0.025, (206, 206, 202), k=4)
        for n in (1, -1):
            d.face(METAL, (L / 2 + s, DEPTH + 0.33, 385.1), (L / 2 + s + 0.1, DEPTH + 0.3, 383.7), (L / 2 + s + 0.55, DEPTH + 0.25, 383.75), (L / 2 + s + 0.6, DEPTH + 0.3, 384.9), (0, n, 0), RED)


ORSELINA = lc.corners("stazione_orselina", [(-6267.05, 20383.2), (-6272.0, 20367.2), (-6272.55, 20361.95), (-6275.6, 20360.3), (-6281.45, 20361.1), (-6281.75, 20359.4), (-6284.4, 20357.35), (-6296.45, 20359.25)],
                      376.0, 383.0, [ala_est, ala_sud, ingresso, ala_sud, None, ala_sud, ala_sud], keep_above=0.1)
for _c in (*CASA, *ORSELINA):
    _c.WHERE = "Locarno, stazione della funicolare" if _c in CASA else "Orselina, stazione della funicolare"

BASSA = [*CASA, Pensilina, carrozza("CarrozzaBassa", TOWN, 171.0)]
MEZZO = [fermata("GrandHotel", TOWN, 101.0, 117.0, (-1,), "Muralto", "f_grand", roof=(-1, 109.0, 116.0), lamp=False),
         fermata("Belvedere", BELVEDERE, 17.0, 34.0, (-1, 1), "Orselina", "f_belvedere")]
ALTA = [Viadotto, carrozza("CarrozzaAlta", SASSO, 55.0), fermata("Santuario", SASSO, 87.5, 103.0, (-1,), "Orselina", "f_santuario", roof=(-1, 94.0, 101.0))]
BUILDINGS = [*BASSA, *MEZZO, *ALTA, *ORSELINA]


# ------------------------------------------------------------------ pictures
def side_picture(w, h, rng):
    """The long side of a car: four folding doors, windows between them, blue sheet with a silver line."""
    im = Image.new("RGBA", (w, h), (*BLUE, 255))
    d = ImageDraw.Draw(im)
    s = w / 14.2
    x = 0.35 * s                                             # from the lower end: window, door, window, door ...
    for i in range(4):
        a, b = x, x + 1.75 * s
        d.rounded_rectangle([a, h * 0.13, b, h * 0.5], 8, fill=(46, 60, 72, 255), outline=(206, 212, 216, 255), width=4)
        d.line([(a, h * 0.24), (b, h * 0.24)], fill=(206, 212, 216, 255), width=3)
        d.polygon([(a + 14, h * 0.48), (a + 44, h * 0.26), (a + 62, h * 0.26), (a + 34, h * 0.48)], fill=(92, 114, 130, 255))
        a = b + 0.3 * s
        b = a + 1.25 * s
        d.rectangle([a, h * 0.05, b, h * 0.93], fill=(196, 202, 206, 255), outline=(70, 84, 100, 255), width=3)
        for k in range(2):
            p = a + (b - a) * (0.08 + 0.48 * k)
            q = p + (b - a) * 0.36
            d.rectangle([p, h * 0.1, q, h * 0.56], fill=(52, 66, 78, 255))
            d.rectangle([p, h * 0.62, q, h * 0.88], fill=(176, 184, 190, 255))
        d.line([((a + b) / 2, h * 0.05), ((a + b) / 2, h * 0.93)], fill=(60, 70, 80, 255), width=3)
        x = b + 0.25 * s
    d.rectangle([0, h - 8, w, h], fill=(18, 60, 110, 255))
    return im


def nose(w, h):
    im = Image.new("RGBA", (w, h), (*BLUE, 255))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([w * 0.2, h * 0.1, w * 0.8, h * 0.46], 12, fill=(52, 68, 80, 255), outline=(236, 238, 240, 255), width=6)
    d.polygon([(w * 0.3, h * 0.44), (w * 0.44, h * 0.13), (w * 0.52, h * 0.13), (w * 0.38, h * 0.44)], fill=(102, 124, 140, 255))
    for x in (0.16, 0.84):
        d.ellipse([w * x - 9, h * 0.76 - 9, w * x + 9, h * 0.76 + 9], fill=(250, 246, 220, 255))
    d.line([(0, h * 0.62), (w * 0.5, h * 0.72), (w, h * 0.62)], fill=(236, 238, 240, 255), width=6)
    return im


def banner(w, h, rows, bg, fg, size, outline=None, stripe=None):
    im = Image.new("RGBA", (w, h), bg)
    d = ImageDraw.Draw(im)
    if stripe:
        d.rectangle([0, 0, w * 0.11, h], fill=stripe)
        d.line([(6, h * 0.75), (w * 0.1, h * 0.25)], fill=(255, 255, 255, 255), width=6)
    x0 = w * 0.12 if stripe else 0
    for i, t in enumerate(rows):
        s = size
        while d.textlength(t, font=kit.font(kit.INTER_B, s)) > (w - x0) * 0.94 and s > 10:
            s -= 1
        kit.ctext(d, (x0, h * (0.06 + 0.88 * i / len(rows)), w, h * (0.06 + 0.88 * (i + 1) / len(rows))), t, kit.font(kit.INTER_B, s), fg)
    if outline:
        d.rectangle([0, 0, w - 1, h - 1], outline=outline, width=4)
    return im


def poster(w, h, rng, k):
    """Parodies of advertising: the mountain cable car, a red sheet with a text in stitches."""
    if k == 0:
        im = Image.new("RGBA", (w, h), (112, 168, 214, 255))
        d = ImageDraw.Draw(im)
        d.polygon([(0, h * 0.6), (w * 0.35, h * 0.28), (w * 0.6, h * 0.5), (w * 0.8, h * 0.34), (w, h * 0.55), (w, h), (0, h)], fill=(72, 120, 84, 255))
        d.polygon([(0, h * 0.74), (w, h * 0.68), (w, h), (0, h)], fill=(44, 92, 140, 255))
        d.line([(0, h * 0.2), (w, h * 0.42)], fill=(40, 40, 44, 255), width=3)
        d.rounded_rectangle([w * 0.44, h * 0.33, w * 0.62, h * 0.43], 5, fill=(214, 50, 44, 255))
        kit.ctext(d, (0, h * 0.02, w, h * 0.18), "CARDATA", kit.font(kit.INTER_B, 38), (255, 255, 255))
        kit.ctext(d, (0, h * 0.84, w, h * 0.96), "su in un filo", kit.font(kit.INTER_B, 24), (255, 255, 255))
    else:
        im = Image.new("RGBA", (w, h), (206, 48, 52, 255))
        d = ImageDraw.Draw(im)
        for i, t in enumerate(("NUOVA", "LUCE")):
            kit.ctext(d, (0, h * (0.2 + 0.2 * i), w, h * (0.38 + 0.2 * i)), t, kit.font(kit.INTER_B, 40), (246, 226, 220))
        d.ellipse([w * 0.1, h * 0.76, w * 0.28, h * 0.9], fill=(240, 206, 150, 255))
        d.line([(w * 0.36, h * 0.81), (w * 0.88, h * 0.81)], fill=(246, 226, 220, 255), width=5)
        d.line([(w * 0.36, h * 0.86), (w * 0.72, h * 0.86)], fill=(246, 226, 220, 255), width=5)
    return im


def big_window(w, h, rng):
    im = fc.window(w, h, rng, frame=(74, 76, 74), bars=1, curtain=False, sky=40)
    d = ImageDraw.Draw(im)
    a = np.clip(rng.normal(0, 16, (int(h * 0.36), w, 1)) + np.array([150, 116, 60]), 0, 255).astype(np.uint8)
    im.paste(Image.fromarray(a, "RGB"), (0, 0))
    for x in (0, w // 3, 2 * w // 3, w - 7):
        d.rectangle([x, 0, x + 7, h], fill=(170, 170, 164, 255))
    for y in (0, int(h * 0.36), h - 7):
        d.rectangle([0, y, w, y + 7], fill=(170, 170, 164, 255))
    return im


def gate(w, h):
    im = Image.new("RGBA", (w, h), (34, 32, 30, 255))
    d = ImageDraw.Draw(im)
    for x in range(8, w, 18):
        d.line([(x, 0), (x, h)], fill=(84, 82, 78, 255), width=3)
    for r in (0.16, 0.28):
        d.arc([w * (0.5 - r), h * 0.12, w * (0.5 + r), h * 0.42], 0, 360, fill=(104, 100, 94, 255), width=3)
    d.rectangle([0, h * 0.5, w, h * 0.54], fill=(104, 100, 94, 255))
    return im


def timetable(w, h):
    im = Image.new("RGBA", (w, h), (242, 242, 238, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([w * 0.7, 6, w - 8, h * 0.16], fill=(*BLUE, 255))
    for i in range(13):
        d.line([(10, h * (0.22 + 0.055 * i)), (w * (0.6 + 0.3 * (i % 3) / 2), h * (0.22 + 0.055 * i))], fill=(120, 122, 126, 255), width=2)
    return im


def booth(w, h, rng):
    im = fc.window(w, h, rng, frame=(214, 214, 210), bars=1, curtain=False, sky=64)
    d = ImageDraw.Draw(im)
    d.rectangle([w * 0.06, h * 0.55, w * 0.44, h * 0.92], fill=(206, 176, 120, 255))
    d.rectangle([0, 0, w, h * 0.2], fill=(*BLUE, 255))
    kit.ctext(d, (0, 0, w, h * 0.2), "BIGLIETTI   TICKETS", kit.font(kit.INTER_B, 22), (255, 255, 255))
    return im


def cells(A, rng):
    A.put("fianco", side_picture(1420, 240, rng))
    A.put("muso", nose(220, 250))
    A.put("insegna_funi", banner(560, 88, ("FUNICULÀ DEL SASSO    ORSOLINA", "CARDATA  CIMETTI"), (238, 240, 244, 255), (44, 58, 130), 34, stripe=(52, 70, 160, 255)))
    A.put("insegna_tetto", banner(420, 164, ("FUNICULÀ", "MADONNINA del SASSO"), (226, 216, 196, 255), (70, 62, 54), 40, outline=(170, 156, 134, 255)))
    A.put("monni", banner(300, 56, ("MONNI",), (0, 0, 0, 0), (240, 238, 230), 44))
    A.put("funicolare", banner(420, 82, ("FUNICOLARE",), (0, 0, 0, 0), (40, 42, 44), 68))
    for k, t in (("f_belvedere", "BELVEDERE"), ("f_santuario", "SANTUARIO"), ("f_grand", "GRAN OTELLO")):
        A.put(k, banner(340, 48, (t,), (70, 128, 176, 255), (236, 242, 246), 36))
    A.put("f_rullo", lc.rollo(100, 200, (206, 208, 204), 0.45))
    A.put("vetrina_a", lc.interior(320, 280, rng, (72, 58, 48), (44, 40, 38)))
    A.put("vetrina_b", lc.interior(320, 280, rng, (58, 50, 44), (44, 40, 38)))
    A.put("manifesto_a", poster(170, 210, rng, 0))
    A.put("manifesto_b", poster(170, 210, rng, 1))
    A.put("sportello", booth(320, 140, rng))
    A.put("porta_grigia", fc.panel_door(100, 210, (150, 154, 156), 1))
    A.put("finestrone", big_window(200, 200, rng))
    A.put("cancello", gate(130, 230))
    A.put("orario", timetable(100, 130))
    A.put("atrio", sk.court_porch(140, 280, rng, (120, 116, 106)))
    A.put("buio", Image.new("RGBA", (64, 64), (34, 32, 30, 255)))
    A.put("ferro", fc.ironwork())


def textures():
    rng = np.random.default_rng(1906)                       # the year the line opened
    return sk.shared(rng), atlas(rng, cells)


GROUPS = (("sasso_funi_bassa", BASSA, 205.0), ("sasso_funi_mezzo", MEZZO, 230.0), ("sasso_funi_alta", [*ALTA, *ORSELINA], 340.0))


def funicolare_step(root, report=None):
    for name, blds, z in GROUPS:
        bk.step(name, blds, textures, root, report and str(report).replace(".json", f"_{name}.json"), origin_z=z, mats=sk.materials)
    return 0


def deck_area():
    """The concrete deck of the level that the viaduct replaces (world polygon)."""
    ln = Line(SASSO)
    S = np.arange(VIADUCT[0], VIADUCT[1] + 0.1, 3.0)
    return Polygon([*[tuple(ln.off(s, 3.2)[:2]) for s in S], *[tuple(ln.off(s, -3.2)[:2]) for s in S[::-1]]])


def station_area():
    """Under the canopy and at the mouth of the passage: walls and posts that the survey put there (world polygon)."""
    q = np.array(box(-1.5, -4.6, 16.6, 5.4).exterior.coords)
    return Polygon(Pensilina.F.W(q[:, 0], q[:, 1], 0)[:, :2]).union(box(-5711.5, 19853.8, -5706.4, 19858.2))


def canopy_posts():
    """Where the survey's shell has the square posts of the canopy (world polygon; the house's wall is outside)."""
    q = np.array(box(0.6, -4.45, 14.0, 4.9).exterior.coords)
    return Polygon(Pensilina.F.W(q[:, 0], q[:, 1], 0)[:, :2])


def cleared():
    """No plant on the platforms, under the canopy and in the cars' way (world polygons)."""
    out = [deck_area().buffer(5.5)]                          # no crown over the track, and the arches show
    for line, a, b in ((TOWN, 0, 235), (BELVEDERE, 0, 40)):
        ln = Line(line)
        S = np.arange(a, min(b, ln.S[-1]), 3.0)
        out.append(shapely.LineString([ln.at(s)[:2] for s in S]).buffer(3.6))
    q = np.array(Pensilina().outline().exterior.coords)
    out.append(Polygon(Pensilina.F.W(q[:, 0], q[:, 1], 0)[:, :2]).buffer(1.0))
    return out
