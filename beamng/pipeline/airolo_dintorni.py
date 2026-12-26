"""What stands round the south portal of the Gotthard road tunnel (step "airolo_portale"): the ventilation building over
the mouths, the gallery of the cantonal road with its slanted pillars, and what remembers the builders: the shrine of Saint
Barbara, the loading shovel, the stone of the dead, the stele of Franco Zorzi, the figures of the "Abbraccio fraterno", the
rusty steel at the army's command. Looks from free photos (docs/airolo_foto.md)."""
import math

import airolo_kit as ak
import gottardo_kit as gk
import numpy as np
import shapely
from airolo_portale import BETON, DARK, GREY
from gottardo_dintorni import Cosa as _Cosa
from gottardo_kit import METAL, PLASTER, SMOOTH, hue
from shapely.geometry import LineString, Polygon, box
from stazioni_kit import Side, pl, rect

YELLOW, RUST, WOOD = (206, 150, 62), (124, 66, 44), (120, 84, 52)
CONCRETE = (150, 144, 134)


class Cosa(_Cosa, ak.Casa):
    F = ak.FRAME
    ZLO, ZHI = 1130.0, 1190.0

    def __init__(self):
        pass

    def outline(self):
        return shapely.Point(*ak.uv(self.AT)[0]).buffer(0.05)

    def build(self, A, g):
        ak.Casa.build(self, A, g)


def bar(m, p, q, w, h, col, mat=METAL):
    """A beam w x h from p to q (u, v, z), its side faces upright."""
    p, q = np.asarray(p, float), np.asarray(q, float)
    e = q - p
    n = np.array([-e[1], e[0], 0.0])
    n = n / np.linalg.norm(n) if np.linalg.norm(n) > 1e-6 else np.array([1.0, 0, 0])
    u = np.cross(e / np.linalg.norm(e), n)
    c = [[x + a * n * w / 2 + b * u * h / 2 for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for x in (p, q)]
    for i in range(4):
        j = (i + 1) % 4
        f = [c[0][i], c[0][j], c[1][j], c[1][i]]
        o = np.mean(f, 0) - (p + q) / 2
        m.face(mat, *[tuple(x) for x in f], tuple(o / np.linalg.norm(o)), col, uvs=[(0, 0), (w, 0), (w, 1), (0, 1)])
    for k, s in ((0, -1), (1, 1)):
        m.face(mat, *[tuple(x) for x in c[k]], tuple(s * e / np.linalg.norm(e)), col, uvs=[(0, 0), (w, 0), (w, h), (0, h)])


class Ventilazione(ak.Casa):
    """The concrete blocks over the tunnel: air in and out."""
    A_ = ak.uv((-21778.0, 59282.2), (-21787.0, 59268.4), (-21778.6, 59263.0), (-21769.6, 59276.8))
    B_ = ak.uv((-21777.0, 59265.2), (-21771.8, 59261.4), (-21769.2, 59265.6), (-21774.3, 59268.9))
    C_ = ak.uv((-21778.6, 59263.0), (-21768.2, 59257.2), (-21759.4, 59271.4), (-21769.6, 59276.8))
    P = shapely.unary_union([Polygon(q).buffer(0.01) for q in (A_, B_, C_)]).exterior.coords[:-1]
    ZLO, ZHI = 1140.0, 1185.0

    def draw(self, m, d, A):
        c = hue(BETON, GREY)
        for q, zt, cells in ((self.A_, 1166.9, 1), (self.B_, 1171.3, 2), (self.C_, 1159.2, 3)):
            q = gk.ccw(q)
            z0 = self.foot(q)
            for s in gk.sides(q):
                ops = []
                lo = self.low(s)
                if cells == 1 and s.L > 12:
                    ops = [(rect(x, zt - 2.6, 3.4, 1.5), "griglia") for x in np.linspace(3, s.L - 3, 3)]
                elif cells == 2:
                    ops = [(rect(s.L / 2, zt - 3.4, s.L - 1.6, 2.4), "griglia")]
                elif s.n @ (0.85, -0.5) > 0.9:                    # to the road: a gate and doors
                    ops = [(rect(3.4, lo, 4.0, 3.9), "cancello"), (rect(8.2, lo, 1.1, 2.2), "porta_t"), (rect(11.5, lo + 1.6, 2.6, 1.2), "griglia")]
                gk.wall(m, d, A, s, box(0, z0, s.L, zt), ops, GREY, BETON, reveal=0.25)
                s.box(d, -0.06, s.L + 0.06, zt - 0.32, zt + 0.12, c, 0.07, 0.0, BETON)
            m.poly_flat(BETON, q, zt, True, hue(BETON, (128, 124, 116)), 4.0)


class Galleria(Cosa):
    """The open side of the cantonal road's gallery in the bank: slanted pillars under a heavy edge."""
    L_ = ak.uv((-21794.3, 59188.0), (-21791.5, 59200.0), (-21787.6, 59212.0), (-21783.7, 59221.0), (-21779.9, 59229.0))
    AT = (-21790.0, 59210.0)

    def draw(self, m, d, A):
        c, dk = hue(BETON, GREY), hue(BETON, DARK)
        ln = LineString(self.L_)
        n = 9
        P = [np.array(ln.interpolate(i / n, normalized=True).coords[0]) for i in range(n + 1)]
        t = P[-1] - P[0]
        w = np.array([-t[1], t[0]]) / np.hypot(*t)                # into the hill
        z = min(self.g(*(p - w * 0.6)) for p in P)
        zt = max(self.g(*(p + w * 7.0)) for p in P) + 0.25
        for a, b in zip(P[:-1], P[1:]):
            s = Side(a, b)
            q = Side(a + w * 1.7, b + w * 1.7)
            q.panel(m, BETON, box(0, z - 1.0, q.L, zt - 0.6), dk)
            s.box(m, 0, s.L, zt - 1.05, zt + 0.35, c, 0.55, 0.3, BETON)
            for zz, up in ((zt, 1), (zt - 0.75, -1)):
                m.face(BETON, *[(*x, zz) for x in (a - w * 0.5, b - w * 0.5, b + w * 6.0, a + w * 6.0)], (0, 0, up), c if up > 0 else dk, 4.0)
        for i, p in enumerate(P):
            e = P[min(i + 1, n)] - P[max(i - 1, 0)]
            e = e / np.hypot(*e)
            h = np.array([-e[1], e[0]])
            x = Side(p, p + h)                                    # s goes into the hill; the outline of one pillar
            g = Polygon([(-0.1, z - 0.8), (1.7, z - 0.8), (1.7, zt - 0.7), (-0.45, zt - 0.7), (-0.45, zt - 1.4), (0.55, zt - 4.2)])
            x.plate(m, g, c, -0.22, 0.22, BETON)
            r = Side(p + h, p)
            r.panel(m, BETON, shapely.affinity.affine_transform(g, [-1, 0, 0, 1, 1.0, 0]), c, 0.22, 4.0)


class Barbara(Cosa):
    """The shrine of Saint Barbara, the loading shovel no. 4 and the stone of the dead on the lay-by under the bank."""
    AT = (-21774.4, 59240.6)

    def draw(self, m, d, A):
        u, v = ak.uv(self.AT)[0]
        t = np.array([0.55, 0.835])                               # along the road
        o = np.array([0.835, -0.55])                              # to the road
        at = lambda a, b: np.array([u, v]) + a * t + b * o
        z = self.g(*at(0, 0.6))
        # the shrine
        s = Side(at(-0.75, 0.45), at(0.75, 0.45))
        body = Polygon([(0, z - 0.8), (1.5, z - 0.8), (1.5, z + 2.55), (0, z + 2.55)])
        s.plate(m, body, pl((226, 208, 164)), -1.0, 0.0)
        s.fill(d, A, "barbara", box(0.35, z + 1.05, 1.15, z + 2.2), 0.02)
        s.box(d, 0.3, 1.2, z + 1.0, z + 1.05, (190, 186, 176), 0.05, 0.0, METAL)
        s.fill(d, A, "ins_barbara", box(0.25, z + 2.25, 1.25, z + 2.48), 0.02)
        s.fill(d, A, "anni", box(0.35, z + 0.78, 1.15, z + 0.98), 0.02)
        s.box(d, 0.35, 1.15, z + 0.3, z + 0.52, (132, 68, 44), 0.24, 0.0, METAL)
        self.shrubs_on(at(0.0, 0.58), z + 0.6)
        for q in (1, -1):                                         # its roof of stone slabs
            a, b = at(q * 1.15, 0.95), at(q * 1.15, -1.05)
            c, e = at(0, 0.95), at(0, -1.05)
            for dz, up in ((0.0, 1), (-0.1, -1)):
                m.face(ak.PIODE, (*a, z + 2.42 + dz), (*c, z + 3.15 + dz), (*e, z + 3.15 + dz), (*b, z + 2.42 + dz), (*(q * t * 0.5 * up), 0.85 * up),
                       hue(ak.PIODE, (112, 108, 102)), 3.0)
            m.face(METAL, (*a, z + 2.32), (*c, z + 3.05), (*c, z + 3.15), (*a, z + 2.42), (*o, 0), WOOD)
            bar(d, (*at(q * 0.7, 0.9), z + 2.5), (*at(q * 0.7, -0.9), z + 2.5), 0.12, 0.14, WOOD)
        # the stone of the dead on its plinth
        s = Side(at(-4.6, 0.4), at(-3.0, 0.4))
        z = self.g(*at(-3.8, 0.4))
        s.box(m, -0.25, 1.85, z - 0.5, z + 0.28, hue(SMOOTH, (214, 212, 206)), 0.25, -0.7, SMOOTH)
        s.box(m, 0, 1.6, z + 0.28, z + 1.85, (34, 36, 40), 0.0, -0.22, METAL)
        s.fill(d, A, "lapide", box(0.03, z + 0.31, 1.57, z + 1.82), 0.01)
        self.shovel(at(8.0, 0.0), t, o, self.g(*at(8.0, 0.0)))

    def shrubs_on(self, p, z):
        rng = np.random.default_rng(4)
        for i in range(4):
            q = p + np.array([0.55, 0.835]) * (i - 1.5) * 0.2
            self.d.blob("mp_kit_leaf", self.d.F.W(*q, z), (0.13, 0.13, 0.12), (150, 52, 44) if i % 2 else (64, 92, 48), rng)

    def shovel(self, c, t, o, z):
        """The shovel that loaded the broken rock: 6.5 m long, on four small wheels, its belt high behind."""
        m, d = self.m, self.d
        P = lambda a, b, h: (*(c + a * t + b * o), z + h)
        box3 = lambda a0, a1, b0, b1, h0, h1, col=YELLOW: m.prism(METAL, [tuple(c + a * t + b * o) for a, b in ((a0, b0), (a0, b1), (a1, b1), (a1, b0))], z + h0, z + h1, col, bottom=True)
        for a in (-0.8, 0.9):
            box3(a - 0.22, a + 0.22, -0.6, 0.6, -0.3, 0.42, (176, 172, 164))
        for b in (-0.36, 0.36):
            box3(-1.5, 1.6, b - 0.05, b + 0.05, 0.42, 0.52, (70, 58, 50))
            for a in (-0.75, 0.85):
                q = np.array(P(a, b, 0.72))
                d.tube(METAL, [d.F.W(q[0] - o[0] * 0.09, q[1] - o[1] * 0.09, q[2]), d.F.W(q[0] + o[0] * 0.09, q[1] + o[1] * 0.09, q[2])], 0.2, (58, 50, 46), 10)
        box3(-1.35, 1.35, -0.5, 0.5, 0.72, 0.98, (188, 132, 54))
        box3(-1.3, 0.35, -0.52, 0.52, 0.98, 1.85)
        box3(-1.15, -0.35, -0.55, 0.55, 1.05, 1.7, (190, 134, 58))
        for a, b in ((0.35, 0.95), (0.55, 1.2)):
            bar(d, P(a, -0.2, 0.95), P(b, 0.25, 1.9), 0.12, 0.12, RUST)
        for q in (-0.45, 0.45):                                   # the belt on its two girders
            bar(m, P(0.0, q, 1.85), P(2.6, q, 2.25), 0.07, 0.36, YELLOW)
            bar(m, P(2.6, q, 2.25), P(4.4, q, 1.95), 0.07, 0.34, YELLOW)
        bar(m, P(0.0, 0, 1.92), P(2.6, 0, 2.32), 0.8, 0.05, (72, 60, 52))
        bar(m, P(2.6, 0, 2.32), P(4.4, 0, 2.02), 0.8, 0.05, (72, 60, 52))
        for a, h in ((0.5, 1.95), (1.2, 2.05), (1.9, 2.15), (2.7, 2.24), (3.4, 2.12), (4.1, 2.0)):
            bar(d, P(a, -0.5, h), P(a, 0.5, h), 0.1, 0.1, RUST)
        for q in (-0.4, 0.4):
            bar(d, P(-1.3, q, 1.2), P(-1.85, q, 0.85), 0.09, 0.2, YELLOW)
        g = [(-1.75, 0.55), (-2.65, 0.6), (-2.2, 1.35), (-1.75, 1.3)]     # the bucket
        for q in (-0.5, 0.5):
            m.face(METAL, *[P(a, q, h) for a, h in g], (*(o * np.sign(q)), 0), YELLOW)
        for (a, h), (b, k) in zip(g, g[1:] + g[:1]):
            if (a, h) == g[1]:
                continue                                          # its open mouth
            nn = np.array([-(k - h), b - a])
            mid = np.array([(a + b) / 2 + 2.1, (h + k) / 2 - 0.95])
            nn = nn * (1 if nn @ mid > 0 else -1) / np.hypot(*nn)
            for sg in (1, -1):
                m.face(METAL, P(a, -0.5, h), P(a, 0.5, h), P(b, 0.5, k), P(b, -0.5, k), (*(t * nn[0] * sg), nn[1] * sg), YELLOW if sg > 0 else RUST)


class Zorzi(Cosa):
    """The stele of Franco Zorzi: dark rough stone, a little narrower at its top."""
    AT = (-21465.1, 59265.1)

    def draw(self, m, d, A):
        u, v = ak.uv(self.AT)[0]
        z = self.g(u, v)
        a = math.radians(200)
        t = np.array([math.cos(a), math.sin(a)])
        n = np.array([-t[1], t[0]])
        rng = np.random.default_rng(67)
        lv = [(z - 0.5, 0.66, 0.46)] + [(z + h, 0.64 - 0.02 * h + rng.uniform(-0.02, 0.02), 0.45 - 0.012 * h + rng.uniform(-0.02, 0.02)) for h in np.arange(0.4, 5.0, 0.5)] + [(z + 5.1, 0.55, 0.38)]
        ring = lambda w, q: [np.array([u, v]) + i * w * t + j * q * n for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for (z0, w0, q0), (z1, w1, q1) in zip(lv[:-1], lv[1:]):
            a0, a1 = ring(w0, q0), ring(w1, q1)
            for i in range(4):
                j = (i + 1) % 4
                e = a0[j] - a0[i]
                m.face(SMOOTH, (*a0[i], z0), (*a0[j], z0), (*a1[j], z1), (*a1[i], z1), (*(np.array([e[1], -e[0]]) / np.hypot(*e)), 0), hue(SMOOTH, (92 + int(rng.integers(-7, 7)), 86, 82)), 2.0)
        m.poly_flat(SMOOTH, ring(lv[-1][1], lv[-1][2]), z + 5.1, True, hue(SMOOTH, (104, 98, 92)), 2.0)
        p = ring(0.6, 0.48)
        s = Side(p[0], p[1])
        s.fill(d, A, "zorzi", box(0.06, z + 0.9, s.L - 0.06, z + 2.0), 0.02)


class Abbraccio(Cosa):
    """Gianfranco Rossi, 1979: the figures in concrete by the motorway."""
    AT = (-21574.0, 59187.0)

    def draw(self, m, d, A):
        u, v = ak.uv(self.AT)[0]
        c = hue(BETON, CONCRETE)
        t = np.array([0.96, -0.28])
        n = np.array([0.28, 0.96])
        for a, b, h, lean, arm in ((-1.7, 0.0, 4.5, 0.10, 0.5), (0.0, 0.35, 4.1, -0.05, -0.55), (0.55, -0.55, 3.0, 0.12, 0.45), (2.15, 0.0, 4.9, 0.15, -0.6)):
            p = np.array([u, v]) + a * t + b * n
            z = self.g(*p)
            q = lambda s, k: (*(p + s * t), z + k * h)
            self.limb([q(0, -0.12), q(0, 0.02), q(lean * 0.3, 0.3), q(lean * 0.4, 0.42)], [0.62, 0.6, 0.42, 0.4], c, 12, m, BETON, 0.85)
            self.limb([q(lean * 0.4, 0.38), q(lean, 0.52), q(lean, 0.64), q(lean, 0.74), q(lean * 1.2, 0.84)], [0.38, 0.56, 0.6, 0.46, 0.26], c, 12, m, BETON, 0.8)
            self.limb([q(lean * 1.2, 0.78), q(lean * 1.2, 0.9), q(lean * 1.2, 1.0)], [0.24, 0.23, 0.32], c, 12, m, BETON, 0.9)
            self.limb([q(lean + arm * 0.7, 0.76), q(lean + arm * 1.25, 0.6), q(lean + arm * 0.9, 0.47), q(lean + arm * 0.1, 0.44)], [0.16, 0.24, 0.24, 0.14], c, 9, m, BETON)


class Bellini(Cosa):
    """Paolo Bellini, 1998: folded steel, all rust, before the army's command."""
    AT = (-21507.0, 59219.5)

    def draw(self, m, d, A):
        u, v = ak.uv(self.AT)[0]
        z = self.g(u, v)
        w = lambda a, b, h: m.F.W(u + a, v + b, z + h)
        m.tube(METAL, [w(0, 0, -0.5), w(0, 0, 1.35)], 1.25, RUST, 20)
        m.prism(METAL, [(u + 1.25 * math.cos(q), v + 1.25 * math.sin(q)) for q in np.linspace(0, 2 * math.pi, 21)[:-1]], z + 1.3, z + 1.36, RUST)
        prof = [(-0.35, 1.3), (-0.25, 3.0), (-0.55, 5.0), (-0.75, 5.9), (-1.5, 6.6), (-1.9, 7.8), (-1.5, 9.2), (-0.8, 9.9)]
        for (a0, h0), (a1, h1) in zip(prof[:-1], prof[1:]):       # the tall fold: a bent sheet with two flanges
            for b, e in ((-0.55, 0.55),):
                f = 1.0 if h1 < 5.5 else 1.7
                x = [(u + a0, v + b * f, z + h0), (u + a0, v + e * f, z + h0), (u + a1, v + e * f, z + h1), (u + a1, v + b * f, z + h1)]
                nn = np.array([-(h1 - h0), 0, a1 - a0]) / math.hypot(h1 - h0, a1 - a0)
                for sg in (1, -1):
                    m.face(METAL, *x, tuple(sg * nn), RUST if sg > 0 else (92, 44, 32))
                for y, k in ((b * f, -1), (e * f, 1)):
                    r = 0.55 if h1 < 5.5 else 1.1
                    x = [(u + a0, v + y, z + h0), (u + a0 + r, v + y, z + h0 - 0.05), (u + a1 + r, v + y, z + h1 - 0.1), (u + a1, v + y, z + h1)]
                    for sg in (1, -1):
                        m.face(METAL, *x, (0, sg * k, 0), RUST if sg > 0 else (100, 48, 34))
        x = [(u + 0.5, v - 0.5, z + 1.3), (u + 1.0, v + 0.6, z + 1.3), (u + 1.45, v + 0.75, z + 5.6), (u + 0.75, v - 0.6, z + 5.1)]
        for sg in (1, -1):
            m.face(METAL, *x, (sg * 0.9, -sg * 0.4, 0), (134, 72, 50) if sg > 0 else (92, 44, 32))


DINTORNI = [Ventilazione, Galleria, Barbara, Zorzi, Abbraccio, Bellini]
__all__ = ["DINTORNI", "PLASTER"]
