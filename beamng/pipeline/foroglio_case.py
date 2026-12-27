"""The houses of Foroglio (step "foroglio"): 45 on their measured outlines and under their measured roofs of stone slabs
(dati/foroglio_case.json, taken from the finished zone with airolo_misure.py), with the walls of mogno_case.Baita: dry stone, some whitewashed,
lofts of old larch in the gables. Small sheds the survey left out, the great boulders of the meadow and of the square.

Seen on free photos (docs/foroglio_foto.md): the numbers in SEEN. ASSUMED: the look of the others, which no free photo shows from near.
"""
import math
import os

import gottardo_kit as gk
import mogno_case as mh
import numpy as np
import shapely
import stazioni_kit as sk
from airolo_kit import box, rect
from foroglio_kit import ASSI, CALCE, FULL, GNEISS, LASTRE, MURO, PAESE, PIODE, TRONCHI
from mogno_chiesa import beam
from shapely.geometry import Polygon
from stazioni_kit import METAL, PLASTER

N, S, E, W = (0, 1), (0, -1), (1, 0), (-1, 0)
SW, SE, NW, NE = (-1, -1), (1, -1), (-1, 1), (1, 1)
SEEN = (0, 1, 2, 3, 6, 8, 9, 10, 11, 13, 14, 15, 17, 19, 20, 24, 26, 27, 28, 29, 30, 31, 32, 35, 36, 37, 38, 39, 40, 41, 42)
OLD = mh.OLD
GREYISH, CREAM, PALE = (206, 204, 196), (232, 220, 192), (228, 224, 212)

# number: (kind, its front looks to, the rest): mogno_case.TABLE, and here: loft (the gables over the eaves of logs or boards), stair (outside
# steps to a door upstairs, on the side that looks there), vine (leaves over the front), pergola (a frame of poles with vines before the front)
TABLE = {
    0: ("calce", E, dict(balc=0.7, vine=True)), 1: ("muro", E, dict(sign="ins_froda", shut=(92, 62, 42))), 2: ("calce", SE, dict(balc=0.8, loft=ASSI)),
    3: ("calce", SE, dict(loft=ASSI)), 4: ("muro", S, dict(small=True)), 5: ("muro", E, dict(loft=ASSI)), 6: ("muro", S, {}), 7: ("muro", SW, dict(small=True)),
    8: ("muro", S, dict(loft=TRONCHI)), 9: ("calce", N, dict(small=True)), 10: ("calce", E, dict(balc=0.6, sign="ins_risto", shut=(92, 62, 42))),
    11: ("muro", N, {}), 12: ("muro", SE, {}), 13: ("muro", S, dict(stair=E)), 14: ("muro", S, dict(vine=True)),
    15: ("muro", E, dict(loft=ASSI, vine=True)), 16: ("muro", E, {}), 17: ("calce", E, {}), 18: ("muro", SE, dict(loft=ASSI)),
    19: ("log", SE, dict(tone=OLD, base=2.2, foot=MURO, stair=SW)), 20: ("muro", E, dict(small=True)), 21: ("muro", E, dict(loft=TRONCHI)),
    22: ("muro", S, {}), 24: ("muro", E, dict(loft=ASSI, balc=0.7)), 25: ("muro", SE, dict(loft=TRONCHI)), 26: ("log", N, dict(tone=OLD, base=1.2, foot=MURO)),
    27: ("calce", S, dict(stair=S, pergola=True)), 28: ("muro", N, dict(loft=ASSI)), 29: ("muro", SE, {}), 30: ("muro", SE, dict(stair=SW)),
    31: ("calce", S, dict(loft=ASSI, vine=True, balc=0.6)), 32: ("muro", S, dict(stair=E, balc=0.7)), 33: ("muro", S, dict(balc=0.45, vine=True)),
    34: ("muro", S, dict(loft=ASSI)), 35: ("muro", SE, {}), 36: ("muro", N, {}), 37: ("muro", S, {}),
    38: ("plaster", SW, dict(col=GREYISH, base=0.0)), 39: ("plaster", E, dict(col=CREAM, balc=0.85, shut=(96, 66, 46), base=0.0)),
    40: ("calce", S, dict(loft=ASSI, vine=True)), 41: ("muro", SE, dict(loft=TRONCHI)), 42: ("log", W, dict(tone=(196, 172, 150), base=0.3, foot=MURO, small=True)),
    43: ("calce", E, dict(small=True)), 44: ("muro", E, dict(small=True)),
}
YARDS = {0: 2.6, 1: 3.4, 10: 6.5, 2: 2.6, 13: 2.4, 16: 3.2, 21: 4.4, 39: 2.6, 42: 2.8, 23: 3.0}


class Rustico(mh.Baita):
    V, F = PAESE, PAESE.frame
    ZLO, ZHI = 676.0, 730.0
    HOUSES, YARDS, KEEP, SEED, FLOWERS = TABLE, YARDS, [], 1200, (39, 10, 2, 24)

    def zones(self, s, z0, zb, fc, foot):
        out = super().zones(s, z0, zb, fc, foot)
        mat, z = self.o.get("loft"), [self.roof.near(s, x * s.L) for x in (0.05, 0.5, 0.95)]
        if mat and s.L > 3 and None not in z and z[1] > min(z[0], z[2]) + 0.9:
            out.append((min(z[0], z[2]) - 0.25, 999.0, OLD if mat == TRONCHI else FULL, mat))
        return out

    def rafters(self, Sd):
        """The beam ends under the eaves: as steep as the roof, or they come out through it."""
        for s in Sd:
            z = [self.roof.near(s, x * s.L) for x in (0.1, 0.5, 0.9)]
            if s.L < 2.5 or not self.free(s) or None in z or np.ptp(z) > 0.25:
                continue
            n = int(s.L / 0.95)
            for x in np.linspace(0.15, s.L - 0.15, n + 1):
                a, b = (self.roof.z(s.uv(x, -o)) for o in (0.15, 0.75))
                if a is None or b is None or b - a < 0.05 or b - a > 0.9:
                    continue
                k = (b - a) / 0.6
                p = lambda o: (*s.uv(x, o), a - k * (o + 0.15) - 0.3)
                beam(self.d, METAL, p(-0.05), p(self.OVER - 0.04), 0.12, 0.15, (92, 70, 52))

    def more(self, m, d, A):
        super().more(m, d, A)
        o, s = self.o, self.main
        if o.get("stair"):
            self.stair(m, d, A, np.asarray(o["stair"], float))
        if o.get("vine"):
            self.vine(s)
        if o.get("pergola"):
            self.pergola(s)
        if o.get("sign"):
            w, h = {"ins_froda": (1.84, 0.44), "ins_risto": (4.5, 0.55)}[o["sign"]]
            w, h = (w, h) if w < s.L - 0.6 else ((s.L - 0.6), h * (s.L - 0.6) / w)
            z = max(self.low_side(s) + 2.3, min(self.eaves - 2.95, self.low_side(s) + 2.6))
            s.fill(d, A, o["sign"], box(s.L / 2 - w / 2, z, s.L / 2 + w / 2, z + h), 0.05, sk.CUT)

    def stair(self, m, d, A, to):
        """Steps of slabs along a wall up to a door."""
        to = to / np.hypot(*to)
        w = max((x for x in gk.sides(self.P) if self.free(x) and x.L > 3.6), key=lambda x: x.L * (x.n @ to > 0.6) - abs(x.L - 6) * 0.01, default=None)
        if w is None or w.n @ to < 0.6:
            return
        x0, k = 0.35, 9
        run = min(0.3, (w.L - 1.9) / k)
        g0 = min(self.g(*w.uv(x0 + q, 0.5)) for q in (0.0, 1.0))
        top = min(g0 + 1.85, (self.roof.near(w, x0 + k * run + 0.6) or 9e9) - 2.05)
        if top < self.g(*w.uv(x0 + k * run + 0.5, 0.5)) + 0.3:
            return
        for i in range(k + 1):
            z = g0 + (top - g0) * (i + 1) / (k + 1)
            a, b = x0 + i * run, x0 + (i + 1) * run + (1.1 if i == k else 0.0)
            w.box(m, a, b, g0 - 0.7, z - 0.05, gk.hue(MURO, GNEISS), 0.95, 0.0, MURO)
            w.box(m, a - 0.03, b, z - 0.05, z, (206, 206, 204), 1.0, 0.0, LASTRE)
        x = x0 + k * run + 0.62
        w.fill(d, A, "p_legno", box(x - 0.45, top, x + 0.45, top + 1.85), 0.03)

    def leaf(self, c, r, col=(82, 112, 48), n=6):
        self.d.blob("mp_kit_leaf", self.F.W(*c), r, col, self.rng, n)

    def vine(self, s):
        """A vine along the front, over the door."""
        z = min(self.low_side(s) + 2.55, self.eaves - 0.5)
        for x in np.arange(0.4, s.L - 0.2, 0.62):
            c = s.uv(x, 0.22)
            self.leaf((*c, z + self.rng.uniform(-0.14, 0.18)), (0.42, 0.42, 0.24), (84 + int(self.rng.integers(-10, 14)), 112, 50))
        p = s.uv(0.3, 0.1)
        self.d.tube("mp_kit_bark", [self.F.W(*p, self.g(*p) - 0.1), self.F.W(*p, z)], 0.05, (92, 76, 60), 5)

    def pergola(self, s):
        out, L = 3.0, min(s.L, 7.0)
        z = self.low_side(s) + 2.35
        for x in np.linspace(0.2, L - 0.2, 4):
            q = s.uv(x, out)
            self.m.tube(TRONCHI, [self.F.W(*q, self.g(*q) - 0.3), self.F.W(*q, z)], 0.07, OLD, 6)
            beam(self.d, ASSI, (*s.uv(x, 0.0), z + 0.12), (*s.uv(x, out + 0.25), z), 0.09, 0.12, FULL)
        for y in np.linspace(0.6, out, 4):
            beam(self.d, ASSI, (*s.uv(0, y), z + 0.16 - 0.04 * y), (*s.uv(L, y), z + 0.16 - 0.04 * y), 0.05, 0.05, FULL)
        for x in np.arange(0.5, L, 0.8):
            for y in np.arange(0.5, out, 0.8):
                if self.rng.random() < 0.8:
                    self.leaf((*s.uv(x, y), z + 0.22), (0.5, 0.5, 0.16), (80, 112 + int(self.rng.integers(-8, 10)), 46), 5)


class Oratorio(Rustico):
    """The oratory of 1738-49: a pale yellow front to the lane with a painting over its door, a bell tower of stone at its side."""
    AX = np.array([0.919, 0.394])                                 # from the choir to the front
    BODY = ((-3.4, -14.6), (-5.8, -8.9), (-12.5, -11.7), (-12.1, -12.5), (-17.8, -14.8), (-16.0, -19.9))
    TOWER, WIDE_T = np.array([-11.5, -18.35]), 2.5
    EAVES, RIDGE = 695.75, 699.5
    YELLOW = (238, 222, 172)

    def draw(self, m, d, A):
        P = gk.ccw(self.BODY)
        self.P = P
        self.roof = r = gk.gable(P, self.AX, self.EAVES, self.RIDGE, over=0.4)
        z0 = self.foot(P)
        for s in gk.sides(P):
            shape = r.under(s, z0)
            if s.n @ self.AX > 0.9:
                self.facciata(m, d, A, s, shape, z0)
                continue
            ops = []
            if s.L > 5:
                z = self.EAVES - 1.75
                ops = [(sk.arch(x * s.L, z, 0.7, 1.15), "inferriata") for x in ((0.3, 0.7) if s.L > 9 else (0.5,))]
                ops = [q for q in ops if np.hypot(*(s.uv(q[0].centroid.x) - self.TOWER)) > 2.2]
            gk.wall(m, d, A, s, shape, ops, FULL, CALCE, reveal=0.3, zones=[(z0, self.low_side(s) + 0.4, GNEISS, MURO)])
        r.build(m, PIODE, mh.ROOF, th=0.2, trim=(98, 96, 92), soffit=(96, 74, 56))
        self.tower(m, d, A)

    def facciata(self, m, d, A, s, shape, z0):
        g = self.low_side(s) + 0.12
        c = s.L / 2
        door = rect(c, g, 1.25, 2.25)
        ops = [(door, "p_legno"), (rect(c - 1.75, g + 0.95, 0.55, 0.7), "inferriata"), (rect(c + 1.75, g + 0.95, 0.55, 0.7), "inferriata")]
        gk.wall(m, d, A, s, shape, ops, self.YELLOW, PLASTER, reveal=0.22, zones=[(z0, g + 0.35, (150, 146, 138), gk.SMOOTH)], frame=((160, 156, 148), 0.17, gk.SMOOTH))
        s.box(d, c - 1.05, c + 1.05, g + 2.42, g + 2.55, gk.hue(gk.SMOOTH, (160, 156, 148)), 0.18, 0.0, gk.SMOOTH)
        s.fill(d, A, "affresco", box(c - 1.05, g + 2.72, c + 1.05, g + 4.22), 0.03)
        z = self.EAVES + 0.1                                      # the tie beam in the gable, the cross on it
        s.box(d, -0.1, s.L + 0.1, z, z + 0.22, FULL, 0.42, 0.0, ASSI)
        s.box(d, c - 0.05, c + 0.05, z + 0.5, z + 1.7, (74, 56, 42), 0.1, 0.0, METAL)
        s.box(d, c - 0.4, c + 0.4, z + 1.18, z + 1.28, (74, 56, 42), 0.1, 0.0, METAL)
        s.box(m, c - 1.3, c + 1.3, g - 0.7, g, (214, 214, 212), 1.3, 0.0, LASTRE)
        for x in (0.5, s.L - 0.5):                                # stone benches at both sides, the old millstone against the wall
            s.box(m, x - 0.45, x + 0.55, g - 0.6, g + 0.38, gk.hue(MURO, GNEISS), 0.5, 0.0, MURO)
        s.fill(d, A, "macina", box(c + 1.05, g + 0.0, c + 2.0, g + 0.95), 0.56, sk.CUT)

    def tower(self, m, d, A):
        a, t = self.WIDE_T / 2, self.AX
        n = np.array([-t[1], t[0]])
        P = gk.ccw([self.TOWER + x * t + y * n for x, y in ((-a, -a), (a, -a), (a, a), (-a, a))])
        z0, zb, zt = self.foot(P), 701.2, 704.3
        for s in gk.sides(P):
            gk.wall(m, d, A, s, box(0, z0, s.L, zt), [(sk.arch(s.L / 2, zb + 0.45, 1.05, 1.95), None)], GNEISS, MURO, reveal=0.42, inside=(120, 116, 108))
            for z in (zb - 0.05, zt - 0.16):
                s.box(m, -0.12, s.L + 0.12, z, z + 0.16, gk.hue(gk.SMOOTH, (150, 148, 142)), 0.12, 0.0, gk.SMOOTH)
            s.box(d, s.L / 2 - 0.09, s.L / 2 + 0.09, 697.6, 698.4, (30, 28, 27), 0.012, 0.0, METAL)
        inner = gk.ccw(Polygon(P).buffer(-0.42, join_style="mitre").exterior.coords[:-1])
        m.poly_flat(gk.SMOOTH, inner, zb + 0.45, True, gk.hue(gk.SMOOTH, (120, 116, 110)), 2.0)
        c = self.TOWER                                            # the bell under its beam
        beam(d, ASSI, (*(c - n * a), zt - 0.75), (*(c + n * a), zt - 0.75), 0.16, 0.18, FULL)
        z = zt - 0.9
        for r0, r1, h0, h1 in ((0.36, 0.27, -0.75, -0.55), (0.27, 0.2, -0.55, -0.12), (0.2, 0.05, -0.12, 0.0)):
            x = np.arange(12) * math.pi / 6
            for i in range(12):
                j = (i + 1) % 12
                q = lambda r, k, h: (*(c + r * np.array([math.cos(x[k]), math.sin(x[k])])), z + h)
                d.face(METAL, q(r0, i, h0), q(r0, j, h0), q(r1, j, h1), q(r1, i, h1), (math.cos(x[i] + 0.26), math.sin(x[i] + 0.26), 0.1), (104, 92, 66))
        r = gk.eaves(P, zt, 1.25, over=0.32)
        r.build(m, PIODE, mh.ROOF, th=0.14, trim=(98, 96, 92), soffit=(110, 106, 100))
        top = r.z(c)
        d.tube(METAL, [self.F.W(*c, top - 0.1), self.F.W(*c, top + 1.15)], 0.03, (58, 56, 54), 6)
        beam(d, METAL, (*(c - n * 0.3), top + 0.8), (*(c + n * 0.3), top + 0.8), 0.05, 0.05, (58, 56, 54))


class Stalla:
    """A small shed the survey of the buildings has not: C its middle, L x W with its long side to the compass direction AZ, TOP of the roof."""
    F = PAESE.frame
    ZLO, ZHI = 676.0, 730.0

    def __init__(self):
        a = math.radians(self.AZ)
        self.t = np.array([math.sin(a), math.cos(a)])
        n = np.array([self.t[1], -self.t[0]])
        self.P = gk.ccw([np.array(self.C) + x * self.t * self.L / 2 + y * n * self.W / 2 for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))])

    def outline(self):
        return Polygon(self.P).buffer(2.6)                       # the level has a small house there, a little aside

    def build(self, A, g):
        m, d, P = self.m, self.d, self.P
        G = lambda p: g(p[0] + PAESE.origin[0], p[1] + PAESE.origin[1])
        lo, hi = min(map(G, P)), max(map(G, P))
        ze = max(hi + 1.5, lo + self.H)
        roof = gk.gable(P, self.t, ze, ze + 0.32 * self.W, over=0.25)
        S_ = gk.sides(P)
        front = max(S_, key=lambda s: s.L * 0.1 - G(s.uv(s.L / 2, 0.5)))      # its door on the low side
        for s in S_:
            z = max(G(s.uv(x, 0.4)) for x in (s.L / 2 - 0.4, s.L / 2 + 0.4)) + 0.08
            r = rect(s.L / 2, z, 0.85, 1.4)
            shape = roof.under(s, lo - 0.7)
            ops = [(r, "p_legno")] if s is front and shape.buffer(-0.08).contains(r) else []
            gk.wall(m, d, A, s, shape, ops, GNEISS, MURO, reveal=0.12, inside=(96, 72, 54))
        roof.build(m, self.ROOF, mh.ROOF if self.ROOF == PIODE else (150, 104, 82), th=0.14, trim=(92, 88, 82), soffit=(96, 74, 56))


def _shed(k, c, L, W_, az, h=2.2, roof=PIODE):
    return type(f"Stalla{k}", (Stalla,), {"C": c, "L": L, "W": W_, "AZ": az, "H": h, "ROOF": roof})


SHEDS = [_shed(0, (-4.5, 15.4), 4.6, 2.7, 172), _shed(1, (-8.4, 8.6), 4.0, 2.2, 66), _shed(2, (18.1, 17.2), 4.6, 2.4, 77), _shed(3, (-6.6, -23.4), 4.6, 2.4, 157, 2.0),
         _shed(4, (-3.9, -27.4), 2.9, 2.5, 67, 2.0, gk.SHEET), _shed(5, (13.6, 58.2), 5.0, 4.4, 115, 2.6), _shed(6, (-37.2, -24.8), 4.8, 3.8, 12, 2.4)]


class Massi:
    """The two great boulders, on the survey's own heights (dati/foroglio_cascata.npz): the one in the meadow, the one in the square."""
    F = PAESE.frame
    ZLO, ZHI = 1e6, 1e6                                           # cuts nothing
    CENTRES = ((-24.5, -34.4), (50.6, 7.2))

    def outline(self):
        return shapely.unary_union([shapely.Point(c).buffer(0.1) for c in self.CENTRES])

    def build(self, A, g):
        from foroglio_dati import DATA
        z = np.load(os.path.abspath(DATA))
        for k in range(2):
            u0, v0 = z[f"masso{k}_at"]
            H = z[f"masso{k}"] / 100.0
            n, w = H.shape
            G = np.array([[g(u0 + 0.5 * i + PAESE.origin[0], v0 + 0.5 * j + PAESE.origin[1]) for i in range(w)] for j in range(n)])
            H = np.where(H > 0, np.maximum(H, G) + 0.05, G - 0.6)
            gy, gx = np.gradient(H, 0.5)
            V = np.array([[(u0 + 0.5 * i, v0 + 0.5 * j, H[j, i]) for i in range(w)] for j in range(n)])
            for j in range(n - 1):
                for i in range(w - 1):
                    if (H[j:j + 2, i:i + 2] <= G[j:j + 2, i:i + 2] - 0.5).all():
                        continue
                    for a, b, c in (((j, i), (j, i + 1), (j + 1, i + 1)), ((j, i), (j + 1, i + 1), (j + 1, i))):
                        P = [V[q] for q in (a, b, c)]
                        nn = np.cross(P[1] - P[0], P[2] - P[0])
                        nn /= np.linalg.norm(nn)
                        ax = int(np.argmax(np.abs(nn)))
                        e = [x for x in range(3) if x != ax]
                        s = 152 + int(5 * math.sin(0.9 * i + 1.7 * math.sin(0.7 * j))) - int(40 * (1 - nn[2]))
                        self.m.tri(gk.SMOOTH, [self.F.W(*p) for p in P], nn, [(p[e[0]] / 2.4, p[e[1]] / 2.4) for p in P], (s, s, s - 5))


def _make(n):
    return type(f"Casa{n}", (Oratorio if n == 23 else Rustico,), {"N": n})


CASE = [*(_make(int(n)) for n in PAESE.data()["case"]), *SHEDS, Massi]
PAESE.made.update(int(n) for n in PAESE.data()["case"])
__all__ = ["CASE", "Oratorio", "Rustico", "Stalla"]
