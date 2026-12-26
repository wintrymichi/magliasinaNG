"""What stands between the houses of the Gotthard Pass (step "gottardo"): the monument to the aviator Guex with its
eagles, the Madonna on her rock, Suvorov on horseback, the chapel of the dead, flags, guard stones, tables, the sign of
the pass, the milestone, the long wall behind the hospice. Looks from free photos (docs/gottardo_foto.md)."""
import math

import gottardo_kit as gk
import numpy as np
import shapely
import stazioni_kit as sk
from gottardo_case import RUST, Casa
from gottardo_kit import METAL, PLASTER, RUBBLE, SHEET, SMOOTH, hue, uv
from shapely.geometry import Polygon, box
from stazioni_kit import Side, pl

BRONZE = (58, 66, 62)
ROCK = (168, 164, 154)


class Cosa(Casa):
    """A piece that stands free: nothing of the level is cut."""
    AT = (0.0, 0.0)

    def outline(self):
        return shapely.Point(*uv(self.AT)[0]).buffer(0.05)

    def prop_outline(self):
        return self.outline()

    def boulder(self, c, r, z, rng, col=ROCK, turn=0.0):
        """A rough block round c, half axes r, its middle at z: a squashed ball of facets pulled in and out."""
        n, k = 7, 4
        g = []
        for j in range(k + 1):
            a = -math.pi / 2 + math.pi * j / k
            row = []
            for i in range(n):
                t = 2 * math.pi * i / n + turn
                q = 1.0 if j in (0, k) else float(rng.uniform(0.84, 1.12))
                e = lambda x: math.copysign(abs(x) ** 0.55, x)
                p = np.array([e(math.cos(a)) * e(math.cos(t)) * r[0], e(math.cos(a)) * e(math.sin(t)) * r[1], e(math.sin(a)) * r[2]]) * q
                row.append((c[0] + p[0], c[1] + p[1], z + p[2]))
            g.append(row)
        T = [(g[j][i], g[j][(i + 1) % n], g[j + 1][(i + 1) % n], g[j + 1][i]) for j in range(k) for i in range(n)]
        o = np.array([*c, z])
        for q in T:
            for f in ((q[0], q[1], q[2]), (q[0], q[2], q[3])):
                P = np.array(f)
                nn = np.cross(P[1] - P[0], P[2] - P[0])
                L = np.linalg.norm(nn)
                if L < 1e-6:
                    continue
                nn = nn / L * (1 if nn @ (P.mean(0) - o) > 0 else -1)
                ax = int(np.argmax(abs(nn)))
                tv = [tuple(np.delete(p, ax) / 2.0) for p in P]
                s = float(rng.uniform(0.9, 1.06))
                W = [self.m.F.W(*p) for p in P]
                self.m.tri(SMOOTH, W, (*(nn[0] * self.m.F.T + nn[1] * self.m.F.N), nn[2]), tv, hue(SMOOTH, tuple(min(255, x * s) for x in col)))

    def limb(self, pts, r, col=BRONZE, k=8, mesh=None, mat=METAL, flat=1.0):
        """A body swept along pts with a radius at each, its rings joined and its ends closed; flat: thinner across."""
        m = mesh or self.d
        P = [np.array(m.F.W(*p), float) for p in pts]
        n = len(P)
        R = []
        for i in range(n):
            t = P[min(i + 1, n - 1)] - P[max(i - 1, 0)]
            t = t / np.linalg.norm(t)
            a = np.cross(t, (0.0, 0.0, 1.0) if abs(t[2]) < 0.9 else (1.0, 0.0, 0.0))
            a = a / np.linalg.norm(a)
            b = np.cross(t, a)
            if i and R[-1][1] @ a < 0:
                a, b = -a, -b
            R.append((t, a, b, [P[i] + r[i] * (flat * math.cos(q) * a + math.sin(q) * b) for q in np.arange(k) * 2 * math.pi / k]))
        for i in range(n - 1):
            for j in range(k):
                q = [R[i][3][j], R[i][3][(j + 1) % k], R[i + 1][3][(j + 1) % k], R[i + 1][3][j]]
                nn = np.mean(q, 0) - (P[i] + P[i + 1]) / 2
                m.quad(mat, q, nn / max(np.linalg.norm(nn), 1e-9), [(0, 0), (0.3, 0), (0.3, 0.3), (0, 0.3)], col)
        for i, s in ((0, -1), (n - 1, 1)):
            for j in range(k):
                m.tri(mat, [P[i], R[i][3][j], R[i][3][(j + 1) % k]], s * R[i][0], [(0, 0), (0.1, 0), (0.1, 0.1)], col)

class Guex(Cosa):
    """1928: a tower of rough blocks, two eagles on top, a third one with open wings over the marble plate."""
    AT = (-24309.4, 62282.2)

    def draw(self, m, d, A):
        rng = np.random.default_rng(28)
        u, v = uv(self.AT)[0]
        z = self.g(u, v)
        f = np.array([0.80, -0.60])                              # the front looks to the square
        r = np.array([-f[1], f[0]])
        at = lambda a, b: (u + a * r[0] + b * f[0], v + a * r[1] + b * f[1])
        for h, w, n in ((0.45, 1.75, 9), (1.15, 1.4, 8), (1.85, 1.15, 7), (2.5, 0.92, 6), (3.15, 0.74, 5), (3.8, 0.58, 4)):
            for i in range(n):
                t = 2 * math.pi * i / n + h
                self.boulder((u + w * math.cos(t), v + w * math.sin(t)), (w * 0.52, w * 0.48, 0.42), z + h, rng, turn=t)
            m.tube(SMOOTH, [m.F.W(u, v, z + h - 0.6), m.F.W(u, v, z + h + 0.4)], w * 0.9, hue(SMOOTH, (120, 116, 108)), 8)
        self.boulder(at(0, 0.55), (0.42, 0.36, 1.5), z + 3.0, rng)
        self.boulder((u, v), (0.62, 0.5, 0.3), z + 4.45, rng)
        self.boulder((u, v), (0.45, 0.36, 0.42), z + 5.0, rng)
        s = Side(at(-0.55, 2.2), at(0.55, 2.2))
        s.box(m, 0, 1.1, z + 0.85, z + 2.2, hue(SMOOTH, (214, 208, 192)), 0.08, -0.5, SMOOTH)
        s.fill(d, A, "lapide", box(0.05, z + 0.9, 1.05, z + 2.13), 0.09)
        s = Side(at(-0.16, 0.95), at(0.16, 0.95))
        s.box(m, 0, 0.32, z + 3.0, z + 3.5, BRONZE, 0.06, -0.2, METAL)
        for a in (-0.26, 0.26):                                  # the two on top
            c = lambda b, h: (*at(a, b), z + 5.35 + h)
            self.limb([c(-0.3, -0.25), c(-0.14, 0.05), c(-0.02, 0.35), c(0.05, 0.62), c(0.07, 0.8), c(0.12, 0.92), c(0.12, 1.02)],
                      [0.05, 0.15, 0.23, 0.17, 0.1, 0.11, 0.05])
            self.limb([c(0.16, 0.93), c(0.27, 0.92), c(0.32, 0.83)], [0.06, 0.04, 0.012], k=6)
            for q in (-0.09, 0.09):
                p = np.array(at(a + q, 0.03))
                self.limb([(*p, z + 5.55), (*p, z + 5.36)], [0.06, 0.05], k=5)
            for q in (-1, 1):
                self.wing(at(a + q * 0.17, -0.02), at(a + q * 0.24, -0.28), z + 6.02, z + 5.1, 0.07)
        c = lambda a, b, h: (*at(a, b), z + 2.2 + h)               # the open wings
        self.limb([c(0, 1.55, 0.0), c(0, 1.7, 0.4), c(0, 1.95, 0.62), c(0, 2.15, 0.55)], [0.2, 0.23, 0.13, 0.03])
        for q in (-1, 1):
            P = [c(0.1 * q, 1.7, 0.4), c(0.75 * q, 1.65, 0.62), c(1.3 * q, 1.5, 0.2), c(1.45 * q, 1.45, -0.55), c(1.0 * q, 1.6, -0.35), c(0.6 * q, 1.7, -0.1), c(0.1 * q, 1.75, 0.0)]
            for sg in (1, -1):
                for i in range(1, len(P) - 1):
                    d.tri(METAL, [d.F.W(*x) for x in (P[0], P[i], P[i + 1])], (*(sg * (f[0] * d.F.T + f[1] * d.F.N)), 0), [(0, 0), (1, 0), (1, 1)], BRONZE)

    def wing(self, a, b, z1, z0, w):
        self.limb([(*a, z1), (*((np.array(a) + b) / 2), (z0 + z1) / 2), (*b, z0)], [w * 1.6, w * 2.0, w])


class Madonna(Cosa):
    """The Madonna of Fatima in granite on her pillar, on a rock by the lake."""
    AT = (-24258.8, 62344.3)

    def draw(self, m, d, A):
        rng = np.random.default_rng(17)
        u, v = uv(self.AT)[0]
        z = self.g(u, v)
        self.boulder((u, v), (2.6, 2.2, 1.0), z - 0.1, rng)
        self.boulder((u + 1.5, v - 1.2), (1.9, 1.5, 0.8), z - 0.25, rng, turn=0.6)
        b = z + 0.75
        for w, z0, z1 in ((0.85, b, b + 0.35), (0.68, b + 0.35, b + 2.5), (0.8, b + 2.5, b + 2.72)):
            m.box(gk.ASHLAR, u - w, u + w, v - w, v + w, z0, z1, hue(gk.ASHLAR, (166, 152, 140)), 2.6, skip=("-z",))
        z = b + 2.72
        col = hue(SMOOTH, (176, 174, 166))
        for z0, z1, r0, r1 in ((0.0, 0.5, 0.52, 0.5), (0.5, 1.2, 0.5, 0.43), (1.2, 1.75, 0.43, 0.4), (1.75, 2.0, 0.38, 0.24), (2.0, 2.2, 0.2, 0.22), (2.2, 2.42, 0.22, 0.17),
                               (2.42, 2.52, 0.15, 0.06)):
            self.cone(u, v, z + z0, z + z1, r0, r1, col)
        f = np.array([-0.93, 0.36])                              # she looks to the road; the hands joined, the face
        p = np.array([u, v])
        d.tube(SMOOTH, [d.F.W(*(p + f * 0.42), z + 1.3), d.F.W(*(p + f * 0.46), z + 1.62)], 0.06, hue(SMOOTH, (196, 194, 186)), 6)
        d.tube(SMOOTH, [d.F.W(*(p + f * 0.1), z + 2.1), d.F.W(*(p + f * 0.11), z + 2.34)], 0.13, hue(SMOOTH, (206, 204, 196)), 8)

    def cone(self, u, v, z0, z1, r0, r1, col, k=10, flat=0.8):
        """A ring of a robed figure, wider across the road than along it."""
        P = lambda i, r, z: (u + flat * r * math.cos(2 * math.pi * i / k), v + r * math.sin(2 * math.pi * i / k), z)
        for i in range(k):
            t = 2 * math.pi * (i + 0.5) / k
            self.m.face(SMOOTH, P(i, r0, z0), P(i + 1, r0, z0), P(i + 1, r1, z1), P(i, r1, z1), (math.cos(t), math.sin(t), (r0 - r1) / (z1 - z0)), col, 2.0)


class Suvorov(Cosa):
    """1999: the old general on a tired horse, a guide from the pass who shows the way."""
    AT = (-24397.5, 62231.1)

    def draw(self, m, d, A):
        u, v = uv(self.AT)[0]
        self.boulder((u, v), (2.6, 1.7, 0.7), self.g(u, v) + 0.05, np.random.default_rng(99))
        z = self.g(u, v) + 0.62
        f = np.array([0.6, 0.8])
        r = np.array([f[1], -f[0]])
        c = lambda a, b, h: (*(np.array([u, v]) + a * f + b * r), z + h)
        self.limb([c(-0.95, 0, 1.55), c(-0.5, 0, 1.6), c(0.2, 0, 1.5), c(0.75, 0, 1.6)], [0.3, 0.38, 0.4, 0.33], k=9)       # body
        self.limb([c(0.75, 0, 1.75), c(1.2, 0, 2.0), c(1.6, 0, 1.85)], [0.27, 0.18, 0.15])                                 # neck
        self.limb([c(1.55, 0, 1.95), c(1.8, 0, 1.6), c(1.95, 0, 1.35)], [0.16, 0.12, 0.08])                                # head
        self.limb([c(-1.15, 0, 1.6), c(-1.35, 0, 1.2), c(-1.35, 0, 0.6)], [0.07, 0.1, 0.04])                               # tail
        for a, b, k in ((-0.8, 0.18, -0.12), (-0.75, -0.18, 0.1), (0.72, 0.17, 0.08), (0.78, -0.17, -0.1)):
            self.limb([c(a, b, 1.4), c(a + k, b, 0.75), c(a + k * 0.4, b, 0.05)], [0.15, 0.075, 0.07])
        self.limb([c(-0.1, 0, 1.7), c(-0.08, 0, 2.2), c(0.0, 0, 2.6)], [0.36, 0.3, 0.16], k=8)                             # the cloak
        self.limb([c(0.02, 0, 2.6), c(0.04, 0, 2.86)], [0.1, 0.11])
        for q in (-1, 1):
            self.limb([c(-0.05, 0.36 * q, 1.75), c(0.2, 0.44 * q, 1.2), c(0.22, 0.44 * q, 0.85)], [0.14, 0.09, 0.08])
        self.limb([c(2.7, 0.5, 0.35), c(2.65, 0.5, 0.9), c(2.6, 0.5, 1.35)], [0.24, 0.25, 0.2])                             # the guide
        self.limb([c(2.6, 0.5, 1.4), c(2.55, 0.5, 1.68)], [0.12, 0.12])
        for q in (-0.12, 0.14):
            self.limb([c(2.7, 0.5 + q, 0.45), c(2.75, 0.5 + q, -0.35)], [0.1, 0.08])
        self.limb([c(2.55, 0.35, 1.25), c(2.2, 0.15, 1.3)], [0.07, 0.05])
        self.limb([c(2.85, 0.85, 1.45), c(2.9, 0.88, -0.4)], [0.025, 0.025], k=5)


class CappellaMorti(Casa):
    """The chapel of the dead on its granite boulder: rubble, a tiny nave with an apse, a small bell gable's worth of roof."""
    C, T = np.array(uv((-24105.8, 62067.6))[0]), np.array([0.89, 0.455])

    def box_(self, a0, a1, w):
        n = np.array([-self.T[1], self.T[0]])
        return [tuple(self.C + a * self.T + b * n) for a, b in ((a0, -w), (a1, -w), (a1, w), (a0, w))]

    def outline(self):
        return Polygon(self.box_(-3.2, 4.2, 2.6)).buffer(1.0)

    def draw(self, m, d, A):
        P = self.box_(-2.4, 2.4, 1.9)
        zg = max(self.g(*p) for p in P)
        z0 = self.foot(P)
        roof = gk.gable(P, self.T, zg + 2.7, zg + 4.4, over=0.3)
        for s in gk.sides(P):
            b = self.low(s)
            ops = [(sk.arch(s.L / 2, b + 0.1, 1.1, 2.1), "porta_legno")] if s.n @ -self.T > 0.9 else []
            self.facade(s, roof.under(s, z0), ops, (160, 154, 142), RUBBLE, reveal=0.4, inside=(150, 144, 132))
        roof.build(m, "bld_roof_piode", (140, 136, 130), th=0.12, trim=(120, 114, 106), soffit=(130, 112, 92))
        k = 7                                                     # the apse
        e = self.C + 2.4 * self.T
        n = np.array([-self.T[1], self.T[0]])
        Q = [tuple(e + 1.45 * (math.sin(t) * -n + math.cos(t) * self.T)) for t in np.linspace(-math.pi / 2, math.pi / 2, k)]
        for a, b in zip(Q[::-1][:-1], Q[::-1][1:]):
            s = Side(a, b) if Side(a, b).n @ (np.array(a) - e) > 0 else Side(b, a)
            s.panel(m, RUBBLE, box(0, z0, s.L, zg + 2.2), hue(RUBBLE, (160, 154, 142)), 0.0, 3.0)
            nn = (*s.n, 1.2)
            m.face("bld_roof_piode", (*s.uv(-0.05, 0.25), zg + 2.12), (*s.uv(s.L + 0.05, 0.25), zg + 2.12), (*e, zg + 3.5), (*e, zg + 3.5), nn, (200, 200, 200), 3.0)


class Piazza(Cosa):
    """The square and the lake road: flags, guard stones, tables, the sign of the pass, the milestone, the long wall."""
    WALL = uv((-24183.0, 62271.0), (-24135.0, 62227.2), (-24129.0, 62231.0), (-24177.5, 62278.0))

    def outline(self):
        return Polygon(self.WALL)

    def draw(self, m, d, A):
        g = self.g
        P = lambda x, y: uv((x, y))[0]
        ground = hue(SMOOTH, (196, 192, 184))
        # the guard stones before the museum
        a, b = np.array(P(-24295.4, 62243.2)), np.array(P(-24305.8, 62264.8))
        for t in np.linspace(0, 1, 13):
            u, v = a + t * (b - a)
            z = g(u, v)
            self.limb([(u, v, z - 0.3), (u, v, z + 0.58), (u, v, z + 0.68), (u, v, z + 0.73)], [0.16, 0.15, 0.11, 0.04], ground, 8, m, SMOOTH)
        # Switzerland, Ticino, Uri
        for (x, y), c in (((-24295.9, 62238.2), "bandiera_ti"), ((-24294.6, 62240.9), "bandiera_ch"), ((-24293.3, 62243.6), "bandiera_ur")):
            u, v = P(x, y)
            z = g(u, v)
            d.tube(METAL, [d.F.W(u, v, z - 0.3), d.F.W(u, v, z + 8.6)], 0.055, (206, 208, 208), 8)
            s = Side((u, v), (u + 1.65, v + 0.75))
            w = s.L
            sq = "ch" in c
            for q, k in ((s, 1), (Side(s.b, s.a), -1)):
                n = 6
                x0, y0, x1, y1 = A.uv(c)[0] + A.uv(c)[2]
                for i in range(n):                               # the cloth in soft waves
                    f0, f1 = i / n, (i + 1) / n
                    wave = lambda f: 0.12 * math.sin(f * 7.0)
                    pt = lambda f, h: (*(np.array(s.uv(f * w)) + s.n * wave(f)), z + 8.4 - h * (1.8 if sq else 1.5) - 0.25 * f)
                    tx = lambda f: x0 + (x1 - x0) * (f if k > 0 else f)
                    nn = s._world(d, (0, k, 0))
                    d.quad(sk.ATLAS, [d.F.W(*pt(f0, 1)), d.F.W(*pt(f1, 1)), d.F.W(*pt(f1, 0)), d.F.W(*pt(f0, 0))], nn,
                           [(tx(f0), y0), (tx(f1), y0), (tx(f1), y1), (tx(f0), y1)], (255, 255, 255))
        # long tables with blue cloths between the restaurant and the hotel
        for x, y in ((-24287.0, 62303.5), (-24287.8, 62299.0), (-24288.6, 62294.5), (-24289.6, 62290.0), (-24290.6, 62285.5)):
            u, v = P(x, y)
            z = g(u, v)
            t = np.array([0.98, -0.2])
            n = np.array([-t[1], t[0]])
            s = Side(np.array([u, v]) - t * 1.1, np.array([u, v]) + t * 1.1)
            for o, w, h, c in ((0.0, 0.6, 0.76, (72, 150, 196)), (0.62, 0.26, 0.45, (176, 122, 70)), (-0.62, 0.26, 0.45, (176, 122, 70))):
                m.prism(METAL, [tuple(s.uv(q, o + e * w / 2)) for q, e in ((0, -1), (2.2, -1), (2.2, 1), (0, 1))], z + h - 0.05, z + h, c, bottom=True)
                for q in (0.3, 1.9):
                    p = s.uv(q, o)
                    d.box(METAL, p[0] - 0.03, p[0] + 0.03, p[1] - w * 0.4, p[1] + w * 0.4, z, z + h - 0.05, (70, 96, 70))
            del n
        # the sign of the pass by the Lago dell'Ospizio, the milestone of the old road
        u, v = P(-24262.4, 62331.0)
        z = g(u, v)
        s = Side((u - 0.62, v + 0.1), (u + 0.62, v - 0.1))
        s = Side(s.b, s.a)
        m.tube(METAL, [m.F.W(*s.uv(s.L / 2, -0.06), z - 0.4), m.F.W(*s.uv(s.L / 2, -0.06), z + 1.9)], 0.04, (168, 170, 170), 8)
        s.box(m, 0, s.L, z + 1.05, z + 2.2, (232, 232, 228), 0.02, -0.02, METAL)
        Side(s.b, s.a).panel(m, METAL, box(0, z + 1.05, s.L, z + 2.2), (150, 152, 152), 0.02)
        s.fill(d, A, "passo", box(0.0, z + 1.05, s.L, z + 2.2), 0.03)
        u, v = P(-24591.8, 62627.0)
        z = g(u, v)
        s = Side((u + 0.35, v + 0.27), (u - 0.35, v - 0.27))
        s.box(m, 0, s.L, z - 0.3, z + 0.62, hue(SMOOTH, (190, 186, 178)), 0.1, -0.1, SMOOTH)
        s.box(m, 0, s.L, z + 0.62, z + 0.86, hue(SMOOTH, (196, 62, 54)), 0.1, -0.1, SMOOTH)
        for q in (s, Side(s.b, s.a)):
            q.panel(m, SMOOTH, box(0, z - 0.3, s.L, z + 0.62), hue(SMOOTH, (190, 186, 178)), 0.1, 2.0)
            q.panel(m, SMOOTH, box(0, z + 0.62, s.L, z + 0.86), hue(SMOOTH, (196, 62, 54)), 0.1, 2.0)
            q.fill(d, A, "pietra_km", box(0.04, z + 0.2, s.L - 0.04, z + 0.56), 0.11, sk.CUT)
        # the long wall behind the hospice that holds the snow, its slab roof
        a, b = np.array(P(-24178.0, 62273.3)), np.array(P(-24132.6, 62230.4))
        t = (b - a) / np.hypot(*(b - a))
        n = np.array([-t[1], t[0]])
        L = float(np.hypot(*(b - a)))
        top = lambda x: 2093.1 + 0.6 * x / L
        k = 16
        for i in range(k):
            x0, x1 = i * L / k, (i + 1) * L / k
            for q in (1, -1):
                p0, p1 = a + x0 * t + q * 0.45 * n, a + x1 * t + q * 0.45 * n
                z0, z1 = g(*p0) - 0.8, g(*p1) - 0.8
                m.face(RUBBLE, (*p0, z0), (*p1, z1), (*p1, top(x1)), (*p0, top(x0)), (*(q * n), 0), hue(RUBBLE, (160, 154, 142)),
                       uvs=[(x0 / 3, z0 / 3), (x1 / 3, z1 / 3), (x1 / 3, top(x1) / 3), (x0 / 3, top(x0) / 3)])
            p0, p1 = a + x0 * t, a + x1 * t
            for q in (1, -1):
                m.face(SMOOTH, (*(p0 + q * 0.6 * n), top(x0) + 0.02), (*(p1 + q * 0.6 * n), top(x1) + 0.02), (*(p1), top(x1) + 0.28), (*(p0), top(x0) + 0.28),
                       (*(q * 0.4 * n), 0.9), hue(SMOOTH, (150, 146, 138)), 2.0)
        for x, q in ((0.0, -1), (L, 1)):
            p0, p1 = a + x * t - 0.45 * n, a + x * t + 0.45 * n
            m.face(RUBBLE, (*p0, g(*p0) - 0.8), (*p1, g(*p1) - 0.8), (*p1, top(x)), (*p0, top(x)), (*(q * t), 0), hue(RUBBLE, (160, 154, 142)), 3.0)


DINTORNI = [Guex, Madonna, Suvorov, CappellaMorti, Piazza]
_ = PLASTER, RUST, SHEET, pl
