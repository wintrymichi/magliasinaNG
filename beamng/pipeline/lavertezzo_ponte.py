"""The Ponte dei Salti at Lavertezzo (step "lavertezzo"): the footbridge of gneiss on two arches over the green pool of
the Verzasca. Axis, heights and feet from swisstopo's survey (0.5 m), looks from free photos (docs/lavertezzo_foto.md)."""
import math


import numpy as np
import shapely
from gottardo_kit import hue
from lavertezzo_dati import BRIDGE
from lavertezzo_kit import GNEISS, LASTRA, MURO, Casa, uv
from shapely.geometry import Polygon

A, B = (np.array(p) for p in uv(*BRIDGE))
L = float(np.hypot(*(B - A)))
D = (B - A) / L
N = np.array([-D[1], D[0]])                                   # upstream
S0, S1 = 3.4, L + 0.6                                         # m along the axis: the walls' ends
# the top of the parapet over the axis (the survey, its two humps a little rounder than its 0.5 m squares show them)
TOP = ((-2.0, 542.15), (3.0, 542.15), (6.0, 542.25), (9.0, 542.5), (12.0, 542.9), (14.5, 543.4), (17.5, 543.65), (20.0, 543.35), (22.0, 542.75),
       (23.7, 542.5), (25.5, 542.65), (28.0, 543.2), (30.5, 543.75), (33.0, 544.0), (35.5, 543.85), (38.5, 543.5), (42.0, 543.35), (48.0, 543.35))
HALF, PARAPET, HIGH = 1.12, 0.27, 0.62                        # half the width, the parapet's width, its height over the path
RING = 0.55                                                   # the arches' stones
# the arches: middle and half width along the axis, the springing, the crown
ARCHES = ((17.55, 4.35, 538.35, 542.0), (32.9, 8.35, 538.3, 542.45))


def top(s):
    """The line of the parapet, smooth through TOP."""
    from scipy.interpolate import PchipInterpolator
    x, z = np.array(TOP).T
    return PchipInterpolator(x, z)(s)


def circle(a):
    """(middle, centre height, radius) of an arch."""
    s, w, z0, z1 = a
    f = z1 - z0
    R = (w * w + f * f) / (2 * f)
    return s, z1 - R, R


def ring(a, r, n=40, deeper=0.0):
    """Points (s, z) of the arch at r outside its inner line, from foot to foot, `deeper` radians past the springing."""
    s, zc, R = circle(a)
    t = math.asin(min(1.0, a[1] / R)) + deeper
    t = np.linspace(-t, t, n + 1)
    return np.c_[s + (R + r) * np.sin(t), zc + (R + r) * np.cos(t)]


def opening(a):
    p = ring(a, 0.0, deeper=0.1)
    return Polygon([(p[0][0], 520.0), *p, (p[-1][0], 520.0)])


class Ponte(Casa):
    P = [tuple(A + D * s + N * o) for s, o in ((S0, -1.3), (S1, -1.3), (S1, 1.3), (S0, 1.3))]
    ZLO, ZHI = 520.0, 550.0

    def at(self, s, o, z):
        q = A + D * s + N * o
        return (*q, z)

    def draw(self, m, d, A_):
        rng = np.random.default_rng(1684)
        ss = np.unique(np.r_[np.arange(S0, S1, 0.4), S1])
        zt = top(ss)
        deck = zt - HIGH
        g = np.array([min(self.g(*(A + D * s + N * o)) for o in (-1.4, 0, 1.4)) for s in ss]) - 0.9
        holes = shapely.unary_union([opening(a) for a in ARCHES])
        coping = 0.13
        for q in (-1, 1):
            n = (*(N * q), 0)
            body = Polygon([*zip(ss, zt - coping), *zip(ss[::-1], np.minimum(g, zt - 0.8)[::-1])]).difference(holes)
            for t in shapely.constrained_delaunay_triangles(body.segmentize(1.5)).geoms:
                P = np.array(t.exterior.coords)[:3]
                m.tri(MURO, [m.F.W(*self.at(x, q * HALF, z)) for x, z in P], self.dir(m, n), [(q * x / 2.6, z / 2.6) for x, z in P], hue(MURO, GNEISS))
            # the parapet's inner face and the row of stones set on edge on it
            for i in range(len(ss) - 1):
                a, b = ss[i], ss[i + 1]
                m.face(MURO, self.at(a, q * (HALF - PARAPET), deck[i]), self.at(b, q * (HALF - PARAPET), deck[i + 1]),
                       self.at(b, q * (HALF - PARAPET), zt[i + 1] - coping), self.at(a, q * (HALF - PARAPET), zt[i] - coping),
                       (*(-N * q), 0), hue(MURO, GNEISS), uvs=[(a / 2.6, deck[i] / 2.6), (b / 2.6, deck[i + 1] / 2.6), (b / 2.6, zt[i + 1] / 2.6), (a / 2.6, zt[i] / 2.6)])
            self.on_edge(m, q, coping, rng)
        for i in range(len(ss) - 1):                          # the path: flat stones
            a, b = ss[i], ss[i + 1]
            w = HALF - PARAPET
            c = tuple(np.array([150, 146, 137]) * rng.uniform(0.86, 1.06))
            m.face(MURO, self.at(a, -w, deck[i]), self.at(b, -w, deck[i + 1]), self.at(b, w, deck[i + 1]), self.at(a, w, deck[i]), (0, 0, 1),
                   hue(MURO, c), uvs=[(-w / 2.6, a / 2.6), (-w / 2.6, b / 2.6), (w / 2.6, b / 2.6), (w / 2.6, a / 2.6)])
        for a in ARCHES:
            self.arch(m, a, rng)
        for s, z0 in ((S0, None), (S1, None)):                # the two ends of the parapets
            e = -1 if s == S0 else 1
            z = float(top(s))
            for q in (-1, 1):
                o = sorted((q * HALF, q * (HALF - PARAPET)))
                m.face(MURO, self.at(s, o[0], z - 1.6), self.at(s, o[1], z - 1.6), self.at(s, o[1], z - 0.02), self.at(s, o[0], z - 0.02), (*(D * e), 0), hue(MURO, GNEISS),
                       uvs=[(o[0] / 2.6, 0), (o[1] / 2.6, 0), (o[1] / 2.6, 0.6), (o[0] / 2.6, 0.6)])
        # the path at both ends comes down to the ground
        for s, e, far in ((S0, -1, 3.2), (S1, 1, 3.0)):
            z = float(top(s)) - HIGH
            q = A + D * (s + e * far)
            z1 = self.g(*q) + 0.05
            w = HALF - 0.05
            m.face(MURO, self.at(s, -w, z), self.at(s + e * far, -w - 0.2, z1), self.at(s + e * far, w + 0.2, z1), self.at(s, w, z), (0, 0, 1), hue(MURO, (150, 146, 137)),
                   uvs=[(0, 0), (0, far / 2.6), (0.8, far / 2.6), (0.8, 0)])

        # the board about the river at the far end
        q = A + D * (S0 - 1.2) + N * 1.6
        z = self.g(*q)
        d.tube("mp_kit_metal", [d.F.W(*q, z - 0.3), d.F.W(*q, z + 2.2)], 0.035, (150, 152, 154), 8)

    def dir(self, m, n):
        t = n[0] * m.F.T + n[1] * m.F.N
        return (*t, n[2])

    def on_edge(self, m, q, coping, rng):
        s = S0
        while s < S1 - 0.05:
            w = min(float(rng.uniform(0.09, 0.2)), S1 - s)
            z = float(top(s + w / 2))
            k = (float(top(s + w)) - float(top(s))) / w
            up = float(rng.uniform(-0.025, 0.05))
            o0, o1 = q * (HALF + float(rng.uniform(0.02, 0.06))), q * (HALF - PARAPET - float(rng.uniform(0.01, 0.05)))
            c = hue(LASTRA, tuple(np.array(GNEISS) * rng.uniform(0.78, 1.14)))
            a, b = s + 0.008, s + w - 0.008
            za, zb = z + k * (a - s - w / 2), z + k * (b - s - w / 2)
            lo, hi = -coping - 0.03, up
            u = float(rng.random())
            f = lambda p, r, t, v, nn: m.face(LASTRA, p, r, t, v, nn, c, uvs=[(u, 0), (u + 0.15, 0), (u + 0.15, 0.08), (u, 0.08)])
            for o, sg in ((o0, 1), (o1, -1)):
                f(self.at(a, o, za + lo), self.at(b, o, zb + lo), self.at(b, o, zb + hi), self.at(a, o, za + hi), (*(N * q * sg), 0))
            f(self.at(a, o0, za + hi), self.at(b, o0, zb + hi), self.at(b, o1, zb + hi), self.at(a, o1, za + hi), (0, 0, 1))
            for x, zz, e in ((a, za, -1), (b, zb, 1)):
                f(self.at(x, o0, zz + lo), self.at(x, o1, zz + lo), self.at(x, o1, zz + hi), self.at(x, o0, zz + hi), (*(D * e), 0))
            s += w

    def arch(self, m, a, rng):
        s, zc, R = circle(a)
        t1 = math.asin(min(1.0, a[1] / R)) + 0.1
        n = int(2 * t1 * R / 0.2)
        t = np.linspace(-t1, t1, n + 1)
        out = 0.035
        for i in range(n):                                    # thin stones set on edge, a little out of the wall
            c = hue(LASTRA, tuple(np.array([164, 160, 152]) * rng.uniform(0.76, 1.12)))
            r1 = RING * rng.uniform(0.86, 1.12)
            g0, g1 = t[i] + 0.012 / R, t[i + 1] - 0.012 / R
            p = lambda x, r: (s + (R + r) * math.sin(x), zc + (R + r) * math.cos(x))
            u = float(rng.random())
            for q in (-1, 1):
                Q = [p(g0, 0.0), p(g1, 0.0), p(g1, r1), p(g0, r1)]
                o = q * (HALF + out)
                m.face(LASTRA, *[self.at(x, o, z) for x, z in Q], (*(N * q), 0), c, uvs=[(0, u), (0, u + 0.1), (r1 / 2, u + 0.1), (r1 / 2, u)])
                rim = [(Q[3], Q[2], (0, 1)), (Q[0], Q[3], (-1, 0)), (Q[1], Q[2], (1, 0))]
                for (x0, z0), (x1, z1), (ex, ez) in rim:
                    e = np.array([math.sin(t[i]), math.cos(t[i])]) if ez else np.array([math.cos(t[i]), -math.sin(t[i])]) * ex
                    m.face(LASTRA, self.at(x0, q * HALF, z0), self.at(x1, q * HALF, z1), self.at(x1, o, z1), self.at(x0, o, z0), (*(D * e[0]), e[1]), c,
                           uvs=[(0, u), (0.1, u), (0.1, u + 0.02), (0, u + 0.02)])
            # the vault
            Q = [p(t[i], 0.0), p(t[i + 1], 0.0)]
            mid = (t[i] + t[i + 1]) / 2
            nn = (*(-D * math.sin(mid)), -math.cos(mid))
            w = HALF + out
            m.face(LASTRA, self.at(Q[0][0], -w, Q[0][1]), self.at(Q[1][0], -w, Q[1][1]), self.at(Q[1][0], w, Q[1][1]), self.at(Q[0][0], w, Q[0][1]), nn,
                   tuple(x * 0.86 for x in c), uvs=[(0, u), (0, u + 0.1), (w, u + 0.1), (w, u)])
        for e in (-1, 1):                                     # the vault's feet go on down into the rock
            x, z = s + R * math.sin(e * t1), zc + R * math.cos(t1)
            m.face(MURO, self.at(x, -HALF, z - 4), self.at(x, HALF, z - 4), self.at(x, HALF, z), self.at(x, -HALF, z), (*(-D * e), 0), hue(MURO, GNEISS),
                   uvs=[(0, 0), (0.86, 0), (0.86, 1.54), (0, 1.54)])


def old_bridge(c, group):
    """The concrete footbridge of the level, its pier, railings and paint (centroids or vertices c)."""
    d = np.asarray(c)[..., :2] - np.array([-2846.0, 29588.0]) - A
    s, o = d @ D, d @ N
    k = (s > -1.0) & (s < L + 1.0) & (np.abs(o) < 2.6) & (np.asarray(c)[..., 2] < 545.4)
    return k if group != "props/photo_details" else k & (s > 1.0)


PIECES = (Ponte,)
