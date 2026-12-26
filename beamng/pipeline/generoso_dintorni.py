"""What stands round the Fiore di pietra (step "generoso"): the ground at its foot, the station with two trains of the rack
railway, the plaza of stone slabs with the playground, the depot, the chapel of 1943, the houses below, the gravel square with
its log benches, the weather station and the observatory. On the summit (group "generoso_vetta"): the viewpoint with the
triangulation pyramid and the boundary stone. On the Cima di Sassalto (group "generoso_antenna"): the red and white mast.
Places from the orthophoto and the survey, looks from free photos (docs/generoso_foto.md). Names on signs are parodies."""
import math

import cadenazzo_kit as cz
import generoso_kit as k
import gottardo_kit as gk
import numpy as np
import shapely
import stazioni_kit as sk
from airolo_kit import TILES
from breno import Frame
from generoso_fiore import FLOOR, PLATFORM, core, petal
from generoso_kit import CONCRETE, GALV, GRAVEL, MASON, PAVE, cloth, railing, uv
from gottardo_case import Casa
from gottardo_dintorni import Cosa as _Cosa
from gottardo_kit import METAL, PLASTER, SHEET, SLATE, hue
from shapely.geometry import Polygon, box
from stazioni_kit import ATLAS, Side

PIODE = "bld_roof_piode"
LOG = (124, 100, 78)
DRY = (146, 142, 132)                                 # dry stone walls
RED, BLUE = (212, 70, 34), (36, 74, 146)


class Pezzo(_Cosa):
    """A piece in FRAME that cuts nothing."""
    F = k.FRAME
    AT = (0.0, 0.0)
    ZLO, ZHI = 1590.0, 1640.0

    def outline(self):
        return shapely.Point(*self.AT).buffer(0.05)

    def build(self, A, g):
        self.g = lambda u, v: g(u + k.ORIGIN[0], v + k.ORIGIN[1])
        self.A = A
        self.draw(self.m, self.d, A)


class CasaG(Casa):
    """A house in FRAME: P its outline, the level's own house goes."""
    F = k.FRAME
    ZLO, ZHI = 1580.0, 1640.0

    def build(self, A, g):
        self.g = lambda u, v: g(u + k.ORIGIN[0], v + k.ORIGIN[1])
        self.A = A
        self.draw(self.m, self.d, A)


def smooth(g, plane, up=0.35, clear=0.04):
    """A floor near the plane z(u, v) that the ground nowhere pierces."""
    return lambda u, v: max(plane(u, v), min(g(u, v) + clear, plane(u, v) + up))


def picture(m, d, A, cell, p, facing, z, w, h, legs=0.0, col=GALV, back=None, tilt=0.0):
    """A board on two legs at the frame point p, looking to `facing`; z: the ground under it, legs: its lower edge over it."""
    f = np.asarray(facing, float) / np.hypot(*facing)
    t = np.array([-f[1], f[0]])
    s = Side(np.asarray(p) - t * w / 2, np.asarray(p) + t * w / 2)
    b = box(0, z + legs, w, z + legs + h)
    s.plate(m, b, back or col, -0.05, 0.0, METAL)
    Side(s.b, s.a).panel(m, METAL, b, back or col, 0.05)
    s.fill(d, A, cell, b, 0.012)
    for x in (0.08, w - 0.08):
        s.box(m, x - 0.03, x + 0.03, z - 0.2, z + legs + h, col, 0.0, -0.06, METAL)


# ------------------------------------------------------------------ the ground round the tower
class Spiazzo(Pezzo):
    """Stone paving to the station and gravel to the west, up to the walls of the petals; the level leaves gaps there."""

    def draw(self, m, d, A):
        W = k.FIORE
        flower = shapely.unary_union([core()] + [petal(i, 0, 12.6) for i in range(8)])
        flower = Polygon(uv(*[W.W(u, v, 0.0)[:2] for u, v in np.array(flower.exterior.coords)]))
        c = uv(k.CENTRE)[0]
        disc = shapely.Point(*c).buffer(18.5, 24).difference(flower).difference(Polygon(uv(*PLATFORM)).buffer(-0.12, join_style="mitre"))
        west = Polygon(uv((11722.4, -6853.0), (11724, -6848), (11735, -6845), (11733.8, -6857.0), (11731.8, -6872), (11712, -6872)))
        south = Polygon(uv((11733.8, -6857.0), (11735, -6845), (11744, -6836.5), (11756.5, -6838.3), (11756.5, -6850), (11745, -6863), (11732.6, -6866)))
        for area, mat, col in ((west, GRAVEL, (158, 158, 156)), (south, CONCRETE, (186, 184, 177))):
            q = disc.intersection(area)

            def z(u, v):
                r = math.hypot(u - c[0], v - c[1])
                f = min(1.0, max(0.0, (r - 14.5) / 4.0))
                h = self.g(u, v)
                return max((1 - f) * (FLOOR - 0.02) + f * (h + 0.02), min(h + 0.02, FLOOR + 0.25))
            cloth(m, mat, q, z, col, step=1.5, skirt=0.5)
        # the gravel square sags at its rim in the level: a new edge at the height of the real one
        rim = Polygon(uv((11723.0, -6853.2), (11714.2, -6872.5), (11716.0, -6879.6), (11719.0, -6877.5), (11722.5, -6866), (11727.0, -6856.0)))

        def edge(u, v):
            r = -v
            return max(1601.0 - 0.018 * max(0.0, r - 8.0), min(self.g(u, v) + 0.03, 1601.05))
        cloth(m, GRAVEL, rim.difference(disc), edge, (158, 158, 156), step=2.0, skirt=1.6)
        pts = uv((11723.2, -6853.0), (11714.3, -6872.5), (11716.0, -6879.4))
        railing(m, d, A, pts, edge)


# ------------------------------------------------------------------ the station
OUTER = [(11745.0, -6875.0), (11750.5, -6871.0), (11765.0, -6860.5), (11780.5, -6847.6), (11787.2, -6842.2), (11793.8, -6839.0), (11801.0, -6836.2), (11810.0, -6832.6)]
WALK = [(11718.5, -6886.5), (11725.0, -6879.6), (11733.0, -6871.6), (11741.0, -6864.8)]
BANK = [(11769.0, -6843.2), (11781.0, -6833.2), (11792.6, -6823.4)]
PATH = [(11784.0, -6780.2), (11779.2, -6785.2), (11775.8, -6788.8), (11774.9, -6791.8), (11776.3, -6795.6), (11779.8, -6798.4), (11787.6, -6800.2)]


class Stazione(Pezzo):
    def draw(self, m, d, A):
        g = lambda u, v: self.g(u, v)
        for line in (OUTER, WALK, BANK, PATH):
            railing(m, d, A, uv(*line), g)
        z = lambda p: self.g(*p)
        p = uv((11736.6, -6866.4))[0]                             # the welcome board in many languages
        picture(m, d, A, "benvenuti", p, (-0.72, -0.69), z(p), 1.7, 2.5, 0.85, back=(236, 236, 232))
        p = uv((11744.6, -6859.8))[0]                             # the time table's pillar
        for f in ((-0.6, -0.8), (0.6, 0.8)):
            picture(m, d, A, "totem", p + 0.04 * np.array(f), f, z(p), 0.62, 2.3, 0.05, back=(30, 32, 34))
        for x, y in ((11741.5, -6857.6), (11743.3, -6859.2), (11745.2, -6860.8), (11747.0, -6862.2), (11741.8, -6860.4), (11743.6, -6862.0)):
            u, v = uv((x, y))[0]                                 # the posts of the queue
            h = self.g(u, v)
            m.tube(METAL, [m.F.W(u, v, h), m.F.W(u, v, h + 0.95)], 0.03, (176, 180, 184), 8)
            m.tube(METAL, [m.F.W(u, v, h), m.F.W(u, v, h + 0.03)], 0.17, (60, 62, 64), 10)
        for a, b in (((11741.5, -6857.6), (11743.3, -6859.2)), ((11743.3, -6859.2), (11745.2, -6860.8)), ((11745.2, -6860.8), (11747.0, -6862.2)), ((11741.8, -6860.4), (11743.6, -6862.0))):
            a, b = uv(a, b)
            s = Side(a, b)
            for q in (s, Side(b, a)):
                q.panel(d, METAL, box(0, z(a) + 0.84, s.L, z(a) + 0.89), (30, 60, 130), 0.0)
        for (x, y), cols in (((11729.0, -6872.5), ((206, 32, 40), (240, 240, 236), (206, 32, 40))), ((11726.6, -6874.8), ((206, 32, 40), (30, 74, 150)))):
            u, v = uv((x, y))[0]
            cz.flag(m, d, u, v, self.g(u, v), 7.0, cols, (0.8, 0.6))
        for x, y in ((11722.0, -6871.0), (11719.8, -6866.0)):
            u, v = uv((x, y))[0]
            sk.bins(m, u, v, self.g(u, v) + 0.02)


class Treno(Pezzo):
    """A two-car train of the rack railway, 24 m: orange-red frames round the windows, a ribbed blue band, boards on the roof."""
    A0, A1 = (0, 0), (1, 0)                               # the axis on the level, from the foot of the line up
    Z = 1601.3
    CAR = 11.6

    @classmethod
    def make(cls, name, a, b, start, z, wagon):
        a, b = np.asarray(a, float), np.asarray(b, float)
        e = (b - a) / np.hypot(*(b - a))
        return type(name, (cls,), {"F": Frame(a + e * start, a + e * (start + 1.0)), "Z": z, "WAGON": wagon})

    def draw(self, m, d, A):
        L, z = self.CAR, self.Z
        for i in (0, 1):
            self.car(m, d, A, i * (L + 0.5), i)
        m.box(METAL, L, L + 0.5, -0.95, 0.95, z + 0.55, z + 2.9, (44, 46, 50))
        if self.WAGON:                                           # the goods wagon at the head, a blue sheet over it
            u0 = 2 * L + 1.1
            m.box(METAL, u0, u0 + 4.4, -1.1, 1.1, z + 0.5, z + 0.8, RED)
            m.prism(METAL, [(u0 + 0.1, -1.0), (u0 + 4.3, -1.0), (u0 + 4.3, 1.0), (u0 + 0.1, 1.0)], z + 0.8, z + 1.75, (58, 116, 160))
            for v0, v1 in ((-1.0, 0.0), (0.0, 1.0)):
                a, b = (z + 1.75, z + 2.0) if v0 < 0 else (z + 2.0, z + 1.75)
                m.face(METAL, (u0 + 0.1, v0, a), (u0 + 4.3, v0, a), (u0 + 4.3, v1, b), (u0 + 0.1, v1, b), (0, -0.25 if v0 < 0 else 0.25, 1), (66, 126, 170))
            for u in (u0 + 0.1, u0 + 4.3):
                m.tri(METAL, [m.F.W(u, -1, z + 1.75), m.F.W(u, 1, z + 1.75), m.F.W(u, 0, z + 2.0)], (*(np.sign(u - u0 - 2) * m.F.T), 0), [(0, 0)] * 3, (58, 116, 160))
            self.wheels(m, u0 + 1.0, u0 + 3.4)
        else:                                                    # a low red flat wagon with its hoops
            u1 = -0.6
            m.box(METAL, u1 - 4.2, u1, -1.1, 1.1, z + 0.55, z + 0.75, RED)
            for v in (-1.1, 1.06):
                m.box(METAL, u1 - 4.2, u1, v, v + 0.04, z + 0.75, z + 1.15, RED)
            for u in (u1 - 0.06, u1 - 4.2):
                for v in np.linspace(-1.08, 1.04, 6):
                    m.box(METAL, u, u + 0.05, v, v + 0.05, z + 0.75, z + 1.9, RED)
                m.box(METAL, u, u + 0.05, -1.08, 1.09, z + 1.85, z + 1.92, RED)
            self.wheels(m, u1 - 3.3, u1 - 0.9)

    def wheels(self, m, *at):
        z = self.Z
        for u in at:
            for v in (-0.58, 0.58):
                m.tube(METAL, [m.F.W(u, v - 0.06, z + 0.33), m.F.W(u, v + 0.06, z + 0.33)], 0.34, (70, 64, 60), 12)
            m.box(METAL, u - 0.5, u + 0.5, -0.85, 0.85, z + 0.25, z + 0.5, (44, 44, 46))

    def car(self, m, d, A, u0, i):
        z, L = self.Z, self.CAR
        lo, hi, top, w, r = z + 0.5, z + 2.78, z + 3.08, 1.2, 0.92
        cab = 0 if i == 0 else 1                                 # the driver's end looks out
        a, b = u0, u0 + L
        lean = 0.22
        ta, tb = (a + lean, b) if cab == 0 else (a, b - lean)
        for sg, cell in ((-1, "fianco"), (1, "fianco")):
            s = Side((a, sg * w), (b, sg * w)) if sg < 0 else Side((b, sg * w), (a, sg * w))
            g = [(a, lo), (b, lo), (b if cab == 0 else b, z + 1.5), (tb, hi), (ta, hi), (a, z + 1.5)]
            g = Polygon([(u - a, q) if sg < 0 else (b - u, q) for u, q in g]).buffer(0)
            u_0, v_0, u_1, v_1 = A.uv(cell)[0] + A.uv(cell)[2]
            flip = (cab == 0) == (sg < 0)                        # the driver's door stands at the outer end
            f = (lambda x, q: (u_0 + x / L * (u_1 - u_0), v_0 + (q - lo) / (hi - lo) * (v_1 - v_0))) if flip else \
                (lambda x, q: (u_1 - x / L * (u_1 - u_0), v_0 + (q - lo) / (hi - lo) * (v_1 - v_0)))
            s.panel(m, ATLAS, g, (255, 255, 255), 0.0, uvs=f)
            s.fill(d, A, "nome", box(L * 0.55 - 2.0, z + 0.9, L * 0.55 + 2.0, z + 1.42), 0.012)
            m.face(METAL, (ta, sg * w, hi), (tb, sg * w, hi), (tb, sg * r, top), (ta, sg * r, top), (0, sg * 0.3, 0.28), (62, 112, 150))
        m.face(METAL, (ta, -r, top), (tb, -r, top), (tb, r, top), (ta, r, top), (0, 0, 1), (72, 118, 150))
        m.face(METAL, (a, -w, lo), (b, -w, lo), (b, w, lo), (a, w, lo), (0, 0, -1), (40, 40, 42))
        for end in (0, 1):
            e, t, sg = (a, ta, -1) if end == 0 else (b, tb, 1)
            q = 1 if end == 0 else -1
            c = A.uv("muso")
            zm = z + 1.5
            f = (zm - lo) / (hi - lo)
            P0, P1 = (e, q * w), (e, -q * w)
            if end == cab:
                v0, v1 = c[0][1], c[2][1]
                vm = v0 + f * (v1 - v0)
                m.face(ATLAS, (*P0, lo), (*P1, lo), (*P1, zm), (*P0, zm), (sg, 0, 0), (255, 255, 255), uvs=[c[0], c[1], (c[1][0], vm), (c[0][0], vm)])
                m.face(ATLAS, (*P0, zm), (*P1, zm), (t, P1[1], hi), (t, P0[1], hi), (sg, 0, 0.17), (255, 255, 255), uvs=[(c[0][0], vm), (c[1][0], vm), c[2], c[3]])
                m.box(METAL, min(e, e + sg * 0.35), max(e, e + sg * 0.35), -0.9, 0.9, z + 0.18, z + 0.55, (32, 32, 34))       # plough
                for y in (-0.78, 0.78):
                    m.tube(METAL, [m.F.W(e, y, z + 1.02), m.F.W(e + sg * 0.06, y, z + 1.02)], 0.13, (226, 226, 218), 10)
                m.tube(METAL, [m.F.W(t - sg * 0.02, 0, top + 0.12), m.F.W(t + sg * 0.12, 0, top + 0.12)], 0.13, (226, 226, 218), 10)
            else:
                m.face(METAL, (*P0, lo), (*P1, lo), (*P1, hi), (*P0, hi), (sg, 0, 0), RED)
            m.face(METAL, (t, P0[1], hi), (t, P1[1], hi), (t, -q * r, top), (t, q * r, top), (sg, 0, 0), (62, 112, 150))
        self.wheels(m, a + 2.2, b - 2.2)
        m.box(METAL, a + 3.6, b - 3.6, -0.9, 0.9, z + 0.2, z + 0.5, (50, 50, 52))
        for v0, v1 in ((-0.82, -0.36), (0.36, 0.82)):            # the boards along the roof
            m.box(METAL, a + 1.9, b - 0.7, v0, v1, top + 0.1, top + 0.18, (150, 128, 104))
        for u in np.linspace(a + 2.2, b - 1.0, 5):
            m.box(METAL, u, u + 0.08, -0.85, 0.85, top, top + 0.1, (90, 92, 94), skip=("-z",))
        if i == 0:                                               # the pantograph
            W = m.F.W
            for v in (-0.35, 0.35):
                m.tube(METAL, [W(a + 1.2, v, top + 0.15), W(a + 2.3, v * 0.8, top + 0.95), W(a + 1.4, v * 0.6, top + 1.75)], 0.025, (80, 84, 88), 5)
            m.tube(METAL, [W(a + 1.4, -0.75, top + 1.68), W(a + 1.4, -0.5, top + 1.8), W(a + 1.4, 0.5, top + 1.8), W(a + 1.4, 0.75, top + 1.68)], 0.03, (70, 74, 78), 5)


TRENO_1 = Treno.make("TrenoUno", (11744.02, -6865.06), (11790.02, -6829.56), 21.5, 1601.45, True)
TRENO_2 = Treno.make("TrenoDue", (11746.55, -6868.05), (11792.2, -6832.45), 8.5, 1601.05, False)


# ------------------------------------------------------------------ the plaza of stone slabs
class Piazza(Pezzo):
    UP = uv((11776.3, -6798.5), (11787.6, -6800.9), (11785.6, -6811.3), (11774.1, -6809.3))
    LOW = uv((11774.0, -6809.9), (11785.4, -6812.0), (11784.0, -6819.0), (11779.9, -6821.7), (11778.6, -6822.0), (11774.0, -6815.0), (11773.4, -6814.6))

    def draw(self, m, d, A):
        g = self.g
        up = smooth(g, lambda u, v: 1612.45 + (v + 6798.0 + k.ORIGIN[1]) * 0.055)
        low = smooth(g, lambda u, v: 1610.85 + (v + 6812.0 + k.ORIGIN[1]) * 0.08)
        cloth(m, PAVE, Polygon(self.UP), up, (150, 151, 150), step=1.0, skirt=1.8, skirt_mat=MASON, skirt_col=DRY)
        cloth(m, PAVE, Polygon(self.LOW), low, (150, 151, 150), step=1.0, skirt=1.2, skirt_mat=MASON, skirt_col=DRY)
        a, b, c = uv((11774.2, -6809.45), (11783.4, -6811.05), (11785.5, -6811.42))
        s = Side(a, b)                                            # the kerb over the step, three stairs at its end
        for i in range(8):
            q = [s.uv(i * s.L / 8), s.uv((i + 1) * s.L / 8)]
            h = up(*q[0])
            Side(*q).box(m, 0, s.L / 8, h - 1.2, h + 0.38, hue(MASON, DRY), 0.14, -0.14, MASON)
        t = Side(b, c)
        z1, z0 = up(*t.uv(t.L / 2, -0.4)), low(*t.uv(t.L / 2, 1.8))
        for i in range(1, 6):
            t.box(m, 0.15, t.L, z0 - 0.5, z1 - i * (z1 - z0) / 6, hue(PAVE, (164, 163, 158)), 0.3 * i, 0.0, PAVE)
        railing(m, d, A, uv((11776.2, -6798.3), (11773.9, -6809.5)), up)
        railing(m, d, A, uv((11773.7, -6810.0), (11773.3, -6814.6)), low)
        rng = np.random.default_rng(12)
        yellow, wood = (232, 200, 52), (150, 122, 92)
        for x, y, turn, col in ((11776.9, -6801.7, 1.4, yellow), (11777.0, -6804.1, -0.1, yellow), (11777.0, -6806.9, -0.15, yellow), (11780.6, -6807.7, -0.2, yellow),
                                (11785.2, -6801.3, -0.15, yellow), (11783.3, -6805.9, -0.1, wood), (11781.4, -6802.6, 0.1, wood)):
            u, v = uv((x, y))[0]
            self.trestle(m, u, v, up(u, v), turn, col)
        for x, y in ((11775.2, -6812.3), (11782.5, -6814.2), (11782.4, -6816.8), (11779.0, -6817.2)):
            u, v = uv((x, y))[0]
            k.table(m, u, v, low(u, v), float(rng.uniform(-0.5, 0.5)))

    @staticmethod
    def trestle(m, u, v, z, turn, col):
        """A table with its two benches, 2.2 m long."""
        c, s = math.cos(turn), math.sin(turn)
        at = lambda a, b: (u + a * c - b * s, v + a * s + b * c)
        for b0, w, h in ((0.0, 0.36, 0.74), (-0.68, 0.14, 0.45), (0.68, 0.14, 0.45)):
            m.prism(METAL, [at(x * 1.1, b0 + y * w) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))], z + h - 0.05, z + h, col, bottom=True)
        for a in (-0.8, 0.8):
            m.prism(METAL, [at(a + x * 0.04, y * 0.74) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))], z + 0.36, z + 0.42, (96, 98, 100), bottom=True)
            for b0 in (-0.66, -0.2, 0.2, 0.66):
                h = 0.4 if abs(b0) > 0.5 else 0.7
                m.prism(METAL, [at(a + x * 0.03, b0 + y * 0.03) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))], z, z + h, (96, 98, 100))


class Giochi(Pezzo):
    """The playground: dark rubber ground, the climbing pyramid of ropes, wire fence round it."""
    P = uv((11787.8, -6801.1), (11794.8, -6811.4), (11784.3, -6818.9), (11785.7, -6811.5))

    def draw(self, m, d, A):
        z = smooth(self.g, lambda u, v: 1611.35 + (v + 6804.0 + k.ORIGIN[1]) * 0.09, up=1.4, clear=0.12)
        cloth(m, CONCRETE, Polygon(self.P), z, (74, 58, 52), step=0.5, skirt=0.8, skirt_mat=MASON, skirt_col=DRY)
        railing(m, d, A, [self.P[0], self.P[1]], z, h=1.0)
        railing(m, d, A, [self.P[1], self.P[2]], z, h=1.0)
        c = np.array(uv((11790.0, -6810.3))[0])
        zc = z(*c)
        W = lambda p, q: m.F.W(p[0], p[1], q)
        m.tube(METAL, [W(c, zc), W(c, zc + 6.0)], 0.07, (150, 154, 158), 8)
        F = [c + r * np.array([math.cos(t), math.sin(t)]) for r, t in ((3.1, 0.75), (3.3, 2.35), (3.2, 3.95), (3.3, 5.35))]
        rope, red = (46, 92, 156), (176, 58, 66)
        for f in F:
            d.tube(METAL, [W(f, z(*f) + 0.1), W(c, zc + 5.7)], 0.02, rope, 5)
            m.box(METAL, f[0] - 0.12, f[0] + 0.12, f[1] - 0.12, f[1] + 0.12, z(*f), z(*f) + 0.3, (120, 122, 124), skip=("-z",))
        for i in range(4):
            a, b = F[i], F[(i + 1) % 4]
            mid = (a + b) / 2
            d.tube(METAL, [W(mid, z(*mid) + 0.3), W(c, zc + 5.7)], 0.016, rope, 4)
            for q in np.linspace(0.12, 0.88, 8):
                h = 0.1 + q * 5.6
                d.tube(METAL, [W(a + q * (c - a), zc + h), W(b + q * (c - b), zc + h)], 0.014, red if h < 1.2 else rope, 4)
        u, v = uv((11789.6, -6805.0))[0]                          # the blue speaking tube
        h = z(u, v)
        m.tube(METAL, [m.F.W(u, v, h), m.F.W(u, v, h + 1.2), m.F.W(u + 0.25, v, h + 1.35)], 0.05, (30, 96, 190), 8)


class Pannello(Pezzo):
    """The green board with the panorama on the meadow, the bear carved in wood by the path."""

    def draw(self, m, d, A):
        p = uv((11799.6, -6808.4))[0]
        picture(m, d, A, "panorama", p, (-0.35, -0.94), self.g(*p), 2.6, 1.5, 1.0, col=(66, 84, 62), back=(58, 88, 62))
        u, v = uv((11787.4, -6821.4))[0]
        z = self.g(u, v)
        brown = (112, 78, 52)
        self.limb([(u, v, z), (u, v, z + 0.5), (u, v, z + 1.0), (u, v, z + 1.25)], [0.30, 0.36, 0.28, 0.16], brown, mesh=m)
        self.limb([(u, v, z + 1.2), (u - 0.02, v - 0.03, z + 1.42), (u - 0.05, v - 0.12, z + 1.6)], [0.15, 0.2, 0.12], brown, mesh=m)
        for q in (-1, 1):
            self.limb([(u + q * 0.26, v - 0.05, z + 1.0), (u + q * 0.34, v - 0.24, z + 0.72), (u + q * 0.2, v - 0.36, z + 0.62)], [0.12, 0.1, 0.08], brown)
            self.limb([(u + q * 0.13, v, z + 1.58), (u + q * 0.16, v, z + 1.68)], [0.06, 0.04], brown)


class Deposito(CasaG):
    P = uv((11796.4, -6834.0), (11804.6, -6831.4), (11802.6, -6825.6), (11794.4, -6828.4))
    MORE = (uv((11791.0, -6818.5), (11799.8, -6816.0), (11805.0, -6832.0), (11796.4, -6834.7)),)
    TOP = 1605.75

    def draw(self, m, d, A):
        z0 = self.foot(self.P, 1.0)
        S = gk.sides(self.P)
        w = gk.looking(self.P, (-1, -0.3))
        for i, s in enumerate(S):
            ops = []
            if i == w:                                           # the open mouth to the tracks
                b = self.low(s)
                ops = [(box(0.9, b, s.L - 0.9, b + 2.9), "buio")]
            gk.wall(m, d, A, s, box(0, z0, s.L, self.TOP), ops, (186, 184, 178), CONCRETE, reveal=0.5)
        k.flat(m, SHEET, Polygon(self.P).buffer(0.25, join_style="mitre"), self.TOP + 0.12, (74, 78, 84))
        R = np.array(shapely.geometry.polygon.orient(Polygon(self.P).buffer(0.25, join_style="mitre")).exterior.coords)[:-1]
        m.ring(METAL, R, self.TOP - 0.1, self.TOP + 0.12, (66, 68, 72))


# ------------------------------------------------------------------ the chapel
class Cappella(CasaG):
    """The chapel of 1943: rough stone, a roof of piode, a portico with three arches before it, the apse to the north, on a
    terrace of dry stone with a white railing."""
    C = np.array(uv((11785.35, -6787.0))[0])
    T = np.array([0.358, 0.934])
    HW, FRONT, DOOR, END = 2.35, -4.5, -1.5, 4.6
    FLOOR = 1615.78
    STONE = (176, 171, 158)

    def at(self, t, b):
        """t along the axis to the apse, b to its left (west)."""
        n = np.array([-self.T[1], self.T[0]])
        return tuple(self.C + t * self.T + b * n)

    def rect_(self, t0, t1, w):
        return [self.at(t0, w), self.at(t0, -w), self.at(t1, -w), self.at(t1, w)]

    P = ()

    def __init__(self):
        self.P = self.rect_(self.FRONT, self.END, self.HW)

    def outline(self):
        return Polygon(self.rect_(-8.6, 7.4, 3.3))

    def draw(self, m, d, A):
        F, W = self.FLOOR, self.HW
        P = gk.ccw(self.P)
        roof = gk.gable(P, self.T, F + 4.15, F + 5.25, over=0.5)
        z0 = 1611.5
        inside = (196, 190, 176)

        def thick(a, b, shape, holes, th=0.45, back=True):
            s = Side(a, b)
            h = shapely.unary_union(holes) if holes else Polygon()
            g = shape(s).difference(h)
            s.panel(m, MASON, g, hue(MASON, self.STONE), 0.0, 3.0)
            s.rims(m, MASON, g, hue(MASON, self.STONE), -th, 0.0, 3.0, holes_only=True)
            if back:
                r = Side(b, a)
                g2 = shapely.affinity.scale(g.intersection(box(0, F - 0.05, s.L, 1e5)), -1.0, 1.0, origin=(s.L / 2, 0))
                r.panel(m, MASON, g2, hue(MASON, inside), th, 3.0)
            return s
        full = lambda s: roof.under(s, z0, 0.12)
        # the portico: one wide arch in front, one at each side
        thick(self.at(self.FRONT, W), self.at(self.FRONT, -W), full, [sk.arch(W, F, 2.7, 3.35)])
        for a, b in ((self.at(self.DOOR, W), self.at(self.FRONT, W)), (self.at(self.FRONT, -W), self.at(self.DOOR, -W))):
            thick(a, b, full, [sk.arch(1.5, F, 1.7, 2.85)])
        # the nave
        inner = Side(self.at(self.DOOR, W), self.at(self.DOOR, -W))
        gk.wall(m, d, A, inner, roof.under(inner, F - 0.2, 0.12), [(sk.arch(W, F, 1.5, 2.5), "porta_c"), (box(0.55, F + 0.9, 1.15, F + 2.1), "grata"), (box(2 * W - 1.15, F + 0.9, 2 * W - 0.55, F + 2.1), "grata")],
                self.STONE, MASON, reveal=0.3, inside=inside)
        for a, b in ((self.at(self.END, W), self.at(self.DOOR, W)), (self.at(self.DOOR, -W), self.at(self.END, -W))):
            s = Side(a, b)
            ops = [(sk.arch(x, F + 1.3, 0.55, 1.5), "vetro_c") for x in (1.3, 3.05, 4.8)]
            gk.wall(m, d, A, s, full(s), ops, self.STONE, MASON, reveal=0.35, inside=inside)
        n = Side(self.at(self.END, -W), self.at(self.END, W))
        n.panel(m, MASON, full(n), hue(MASON, self.STONE), 0.0, 3.0)
        # the apse: seven facets under half a cone
        r, zt, ze, zc = 1.95, 9, F + 2.95, F + 3.85
        e = np.array(self.at(self.END, 0.0))
        nn = np.array([-self.T[1], self.T[0]])
        Q = [e + r * (math.sin(t) * -nn + math.cos(t) * self.T) for t in np.linspace(-math.pi / 2, math.pi / 2, zt)]
        for a, b in zip(Q[:-1], Q[1:]):
            s = Side(a, b)
            s = s if s.n @ (a - e) > 0 else Side(b, a)
            s.panel(m, MASON, box(0, z0, s.L, ze), hue(MASON, self.STONE), 0.0, 3.0)
            p, q = s.uv(-0.12, 0.4), s.uv(s.L + 0.12, 0.4)
            nr = (*s.n, 2.2)
            m.face(PIODE, (*p, ze - 0.06), (*q, ze - 0.06), (*e, zc), (*e, zc), nr, hue(PIODE, (142, 138, 132)), uvs=[(x / 3, y / 3) for x, y in (p, q, e, e)])
            m.face(PLASTER, (*p, ze - 0.2), (*q, ze - 0.2), (*q, ze - 0.06), (*p, ze - 0.06), (*s.n, 0), sk.pl((112, 108, 102)), 4.0)
            m.face(PLASTER, (*p, ze - 0.2), (*q, ze - 0.2), (*s.b, ze - 0.02), (*s.a, ze - 0.02), (0, 0, -1), sk.pl((110, 86, 64)), 4.0)
        roof.build(m, PIODE, (142, 138, 132), th=0.14, trim=(108, 104, 98), soffit=(112, 86, 62))
        for s in gk.sides(P):                                    # the dark ends of the beams
            if abs(s.d @ self.T) > 0.9:
                for x in np.arange(0.5, s.L, 1.2):
                    s.box(d, x - 0.08, x + 0.08, F + 3.92, F + 4.08, sk.pl((74, 56, 42)), 0.45, 0.0)
        # the terrace: slabs, dry stone down to the ground, the white railing with its crosses
        edge = [self.at(-8.0, 2.5), self.at(-8.0, -2.2), self.at(self.DOOR, -2.35), self.at(self.DOOR, 2.35)]
        T = Polygon(edge).union(Polygon([self.at(-4.5, 2.9), self.at(-8.0, 2.9), self.at(-8.0, 0), self.at(-4.5, 0)])).buffer(0)
        k.flat(m, PAVE, T, F, (178, 174, 164))
        k.flat(m, PLASTER, Polygon(self.rect_(self.FRONT + 0.4, self.DOOR, W - 0.4)), F + 3.9, (208, 202, 190), up=False)
        R = np.array(shapely.geometry.polygon.orient(T).exterior.coords)[:-1]
        m.ring(MASON, R, 1609.8, F, hue(MASON, DRY), 3.0)
        self.white(m, d, [self.at(-6.6, 2.8), self.at(-7.9, 2.8), self.at(-7.9, -2.1), self.at(-4.5, -2.25)], F)
        out = np.array(self.at(0, 1)) - np.array(self.at(0, 0))
        for i in range(8):                                       # the stairs along the west side, down to the path
            t0 = -4.6 - 0.0
            a, b = np.array(self.at(t0 - 1.9, 2.9)), np.array(self.at(t0 - 0.1, 2.9))
            s = Side(a, b) if Side(a, b).n @ out > 0 else Side(b, a)
            zt = F - (i + 1) * 0.17
            s.box(m, 0, s.L, 1611.0, zt, hue(MASON, (164, 160, 148)), 0.32 * (i + 1), 0.32 * i, MASON)

    def white(self, m, d, pts, z, h=1.05):
        c = (226, 228, 226)
        for a, b in zip(pts[:-1], pts[1:]):
            s = Side(a, b)
            for q in (0.1, h):
                s.box(m, 0, s.L, z + q - 0.04, z + q, c, 0.02, -0.02, METAL)
            for i, x in enumerate(np.arange(0.06, s.L, 0.14)):
                s.box(d, x - 0.01, x + 0.01, z + (0.0 if i % 10 == 0 else 0.1), z + h, c, 0.01, -0.01, METAL)
            for x in np.arange(0.7, s.L, 1.4):
                s.box(d, x - 0.09, x + 0.09, z + 0.62, z + 0.68, c, 0.025, -0.025, METAL)
                s.box(d, x - 0.03, x + 0.03, z + 0.5, z + 0.8, c, 0.025, -0.025, METAL)


# ------------------------------------------------------------------ the houses below
def openings(s, xs, zs, w, h, cell):
    return [o for o in gk.grid(xs, zs, w, h, cell) if o[0].bounds[0] > 0.3 and o[0].bounds[2] < s.L - 0.3]


class Foresteria(CasaG):
    """The tall house under the station: plaster over stone, dark red shutters, a hipped roof of brown tiles."""
    OLD = (uv((11818.5, -6832.0), (11826, -6827.5), (11839, -6821.5), (11844, -6812), (11855, -6808.5), (11854, -6799.5), (11877, -6791), (11880, -6798), (11875, -6803),
              (11868.5, -6815.5), (11871, -6825), (11861, -6830), (11850, -6824.5), (11844, -6831.5), (11824, -6841.5)),)
    P = uv((11840.7, -6823.2), (11843.6, -6829.0), (11829.4, -6836.2), (11826.5, -6830.3))
    WALLC, SHUT = (188, 180, 160), (112, 48, 40)

    def draw(self, m, d, A):
        roof = gk.eaves(self.P, 1602.95, 0.52, over=0.55)
        z0 = self.foot(self.P)
        for s in gk.sides(self.P):
            b = self.low(s)
            n = max(2, round(s.L / 2.6))
            xs = [(i + 0.5) * s.L / n for i in range(n)]
            zs = [z for z in (1600.7, 1597.9, 1595.1) if z > b + 0.6]
            ops = openings(s, xs, zs, 0.9, 1.35, ["fin", "fin_b", "fin"])
            if len(zs) == 3:                                     # the door to the meadow
                ops.append((box(s.L / 2 - 0.6, b, s.L / 2 + 0.6, b + 2.2), "porta_l"))
            shape = roof.under(s, z0)
            self.facade(s, shape, ops, self.WALLC, shut=self.SHUT, shuts=("fin", "fin_b"), zones=[(z0, max(z0 + 0.1, min(b + 2.6, 1597.0)), (162, 154, 138), MASON)])
        roof.build(m, TILES, (134, 92, 74), trim=(120, 92, 74), soffit=(150, 130, 108))
        roof.ridges(d, TILES, (150, 104, 84), 0.12)
        u, v = uv((11834.0, -6829.5))[0]
        gk.chimney(m, u, v, roof.z((u, v)) - 0.4, 1605.6, col=(186, 178, 160))


class Annesso(CasaG):
    P = uv((11826.5, -6830.3), (11829.4, -6836.2), (11824.3, -6838.6), (11821.5, -6832.7))

    def draw(self, m, d, A):
        z0, top = self.foot(self.P), 1602.0
        for i, s in enumerate(gk.sides(self.P)):
            b = self.low(s)
            ops = openings(s, [s.L * 0.3, s.L * 0.7], [z for z in (1599.6, 1596.6) if z > b + 0.6], 1.1, 1.25, "fin")
            gk.wall(m, d, A, s, box(0, z0, s.L, top), ops, (190, 184, 168), PLASTER, reveal=0.2, zones=[(z0, max(z0 + 0.1, min(b + 1.2, 1597.0)), (162, 154, 138), MASON)])
        G = Polygon(self.P).buffer(0.3, join_style="mitre")
        k.flat(m, SHEET, G, top + 0.14, (128, 146, 134))
        m.ring(METAL, np.array(shapely.geometry.polygon.orient(G).exterior.coords)[:-1], top - 0.08, top + 0.14, (112, 128, 118))
        k.flat(m, PLASTER, G, top - 0.08, (196, 190, 176), up=False)


class Fienile(CasaG):
    """The barn with the old carts: grey plaster, a sheet metal door that slides, a table and a bench before it."""
    P = uv((11845.5, -6814.4), (11857.2, -6810.7), (11859.7, -6817.7), (11848.0, -6821.7))

    def draw(self, m, d, A):
        roof = gk.gable(self.P, (0.95, 0.31), 1604.35, 1605.75, over=0.6)
        z0 = self.foot(self.P)
        grey = (150, 144, 130)
        for i, s in enumerate(gk.sides(self.P)):
            b = self.low(s, 0.6)
            ops = []
            if s.n @ (-0.31, 0.95) > 0.9:                         # to the yard
                ops = [(box(s.L - 7.9, b, s.L - 5.9, b + 2.15), "buio")]
                s.box(d, s.L - 5.85, s.L - 3.9, b + 0.05, b + 2.2, (126, 148, 146), 0.09, 0.03, METAL)
                s.box(d, s.L - 8.0, s.L - 3.8, b + 2.2, b + 2.28, (96, 98, 98), 0.12, 0.0, METAL)
                s.box(m, 1.0, 3.6, b + 0.36, b + 0.44, LOG, 0.62, 0.22, METAL)
            elif s.L > 9:
                ops = openings(s, np.linspace(1.6, s.L - 1.6, 5), [1602.0], 0.9, 0.7, "grata")
            gk.wall(m, d, A, s, roof.under(s, z0), ops, grey, PLASTER, reveal=0.25)
        roof.build(m, SLATE, (104, 100, 96), trim=(74, 70, 66), soffit=(130, 116, 98))
        roof.ridges(d, SLATE, (112, 108, 104), 0.12)


class CasaLunga(CasaG):
    """The long house: stone below, plaster above, brown shutters, grey tiles."""
    P = uv((11858.2, -6806.1), (11873.0, -6800.8), (11872.4, -6799.1), (11877.7, -6797.2), (11876.2, -6793.1), (11856.2, -6800.2))

    def draw(self, m, d, A):
        roof = gk.gable(self.P, (0.9425, 0.334), 1609.5, 1610.95, over=0.65)
        z0 = self.foot(self.P)
        brown = (74, 56, 46)
        for s in gk.sides(self.P):
            b = self.low(s)
            n = max(1, round(s.L / 2.9))
            xs = [(i + 0.5) * s.L / n for i in range(n)]
            ops = openings(s, xs, [z for z in (1607.2, 1604.5) if z > b + 0.5], 0.85, 1.25, ["fin", "fin_b"])
            if s.L > 12 and s.n[1] < 0:
                ops.append((box(s.L / 2 - 0.55, b, s.L / 2 + 0.55, b + 2.15), "porta_l"))
            self.facade(s, roof.under(s, z0), ops, (190, 176, 148), shut=brown, shuts=("fin", "fin_b"), zones=[(z0, 1606.3, (168, 160, 140), MASON)])
            if s.L > 5:
                self.rafters(s, 1609.44, 0.5, (92, 72, 54)) if abs(s.d @ (0.9425, 0.334)) > 0.9 else None
        roof.build(m, SLATE, (112, 106, 100), trim=(74, 66, 58), soffit=(120, 98, 76))
        roof.ridges(d, TILES, (168, 92, 74), 0.12)
        u, v = uv((11869.0, -6799.2))[0]
        gk.chimney(m, u, v, 1610.0, 1611.8, col=(170, 160, 142))


class Tettoia(CasaG):
    """The machine shed: a light blue ribbed roof on steel posts, boarded on three sides."""
    P = uv((11859.0, -6820.8), (11861.4, -6827.5), (11868.5, -6824.0), (11866.2, -6817.3))

    def draw(self, m, d, A):
        S = gk.sides(self.P)
        roof = gk.Roof(self.P, [(S[gk.looking(self.P, (0.9, -0.4))].a, S[gk.looking(self.P, (0.9, -0.4))].b, 1598.35, 0.1)], over=0.4)
        z0 = self.foot(self.P)
        for i, s in enumerate(S):
            if i == gk.looking(self.P, (-0.3, 0.95)):
                b = self.low(s)
                gk.wall(m, d, A, s, roof.under(s, z0), [(box(0.5, b, s.L - 0.5, b + 2.2), "buio")], (146, 138, 124), PLASTER, reveal=0.3)
            else:
                gk.wall(m, d, A, s, roof.under(s, z0), [], (150, 140, 122), PLASTER)
        roof.build(m, SHEET, (150, 184, 212), th=0.1, trim=(120, 150, 176), soffit=(150, 160, 168))


class Nevera(CasaG):
    """The old ice house: a round of dry stone under slabs."""
    C = uv((11840.8, -6818.4))[0]

    def outline(self):
        return shapely.Point(*self.C).buffer(3.0)

    def draw(self, m, d, A):
        n, r = 18, 2.35
        Q = [(self.C[0] + r * math.cos(t), self.C[1] + r * math.sin(t)) for t in np.linspace(0, 2 * math.pi, n + 1)]
        z0 = min(self.g(*q) for q in Q) - 0.8
        ze, zc = 1602.55, 1603.65
        for a, b in zip(Q[:-1], Q[1:]):
            s = Side(a, b)
            door = s.n @ (-0.2, -1.0) > 0.97
            s.panel(m, MASON, box(0, z0, s.L, ze), hue(MASON, (140, 136, 126)), 0.0, 3.0)
            if door:
                s.box(d, 0.05, s.L - 0.05, self.g(*a) - 0.1, self.g(*a) + 1.5, (84, 66, 50), 0.05, 0.0, METAL)
            p, q = s.uv(-0.05, 0.28), s.uv(s.L + 0.05, 0.28)
            m.face(PIODE, (*p, ze), (*q, ze), (*self.C, zc), (*self.C, zc), (*s.n, 2.2), hue(PIODE, (150, 146, 140)), uvs=[(x / 3, y / 3) for x, y in (p, q, self.C, self.C)])
            m.face(PIODE, (*p, ze - 0.12), (*q, ze - 0.12), (*q, ze), (*p, ze), (*s.n, 0), hue(PIODE, (120, 116, 110)), 3.0)
            m.face(PIODE, (*p, ze - 0.12), (*q, ze - 0.12), (*b, ze - 0.05), (*a, ze - 0.05), (0, 0, -1), hue(PIODE, (110, 106, 100)), 3.0)


# ------------------------------------------------------------------ the gravel square to the west
class Panchine(Pezzo):
    """Ten benches made of logs, looking to the lake or to the plain."""
    AT_ = [(11678.6, -6917.2), (11695.0, -6904.2), (11685.4, -6903.8), (11677.8, -6906.5), (11693.1, -6900.7), (11687.4, -6910.6), (11681.6, -6905.1), (11682.9, -6913.8),
           (11691.5, -6907.6), (11689.2, -6902.4)]

    def draw(self, m, d, A):
        rng = np.random.default_rng(5)
        for x, y in self.AT_:
            u, v = uv((x, y))[0]
            z = self.g(u, v)
            north = y > -6907 - 0.35 * (x - 11685)
            f = np.array([-0.37, 0.93] if north else [0.5, -0.86])
            t = np.array([f[1], -f[0]])
            W = lambda a, b, q: m.F.W(u + a * t[0] + b * f[0], v + a * t[1] + b * f[1], z + q)
            for a in (-0.72, 0.72):
                m.tube(METAL, [W(a, -0.34, 0.2), W(a, 0.42, 0.2)], 0.22, tuple(int(c * rng.uniform(0.85, 1.1)) for c in LOG), 9)
                m.tube(METAL, [W(a, -0.24, 0.36), W(a, -0.42, 0.95)], 0.055, LOG, 6)
                for b, sg in ((-0.34, -1), (0.42, 1)):
                    c = [W(a + 0.22 * math.cos(q), b, 0.2 + 0.22 * math.sin(q)) for q in np.linspace(0, 2 * math.pi, 10)]
                    for p, q in zip(c[:-1], c[1:]):
                        m.tri(METAL, [W(a, b, 0.2), p, q], (*(sg * (f[0] * m.F.T + f[1] * m.F.N)), 0), [(0, 0)] * 3, (176, 150, 116))
            P = lambda a0, a1, b0, b1: [(u + a * t[0] + b * f[0], v + a * t[1] + b * f[1]) for a, b in ((a0, b0), (a1, b0), (a1, b1), (a0, b1))]
            m.prism(METAL, P(-1.0, 1.0, -0.22, 0.26), z + 0.42, z + 0.49, (146, 122, 96), bottom=True)
            s = Side(*[(u + a * t[0] - 0.40 * f[0], v + a * t[1] - 0.40 * f[1]) for a in (-1.0, 1.0)])
            s.box(m, 0, s.L, z + 0.72, z + 0.94, (138, 114, 90), 0.03, -0.03, METAL)


class Meteo(Pezzo):
    """The automatic weather station: mast, arm with its instruments, the cabinet, the rain gauge, the boards that explain it."""

    def draw(self, m, d, A):
        u, v = uv((11670.6, -6905.6))[0]
        z = self.g(u, v)
        W = m.F.W
        m.box(METAL, u - 0.09, u + 0.09, v - 0.09, v + 0.09, z - 0.3, z + 8.0, GALV, skip=("-z",))
        for h, L in ((2.1, 0.9), (7.7, 0.7)):
            m.box(METAL, u - L, u + L, v - 0.04, v + 0.04, z + h, z + h + 0.1, (90, 94, 98))
            for q in (-0.9, 0.9):
                m.tube(METAL, [W(u + q * L, v, z + h + 0.1), W(u + q * L, v, z + h + 0.34)], 0.08, (236, 236, 232), 8)
        m.tube(METAL, [W(u, v, z + 8.0), W(u, v, z + 9.6)], 0.02, (120, 124, 128), 5)
        m.box(METAL, u + 1.2, u + 1.9, v - 0.25, v + 0.25, z, z + 1.35, (196, 190, 174), skip=("-z",))
        m.tube(METAL, [W(u + 2.7, v, z), W(u + 2.7, v, z + 0.6)], 0.05, GALV, 8)
        m.tube(METAL, [W(u + 2.7, v, z + 0.6), W(u + 2.7, v, z + 1.35)], 0.2, (236, 236, 232), 12)
        picture(m, d, A, "meteo", (u + 1.2, v - 1.3), (0.2, -1.0), z, 0.9, 0.6, 0.75, back=(226, 228, 228))
        rim = uv((11668.4, -6908.6), (11673.9, -6906.2), (11684.3, -6902.3), (11699.6, -6896.7), (11708.0, -6888.4), (11715.6, -6880.8))
        railing(m, d, A, rim, lambda a, b: self.g(a, b) + 0.02)


class Osservatorio(Pezzo):
    """The white dome of the observatory, in the place of the hut the level has there."""

    def outline(self):
        return shapely.Point(*uv((11647.2, -6922.4))[0]).buffer(5.0)

    def draw(self, m, d, A):
        c = uv((11647.2, -6922.4))[0]
        z = self.g(*c) - 0.05
        n, r = 24, 2.55
        ring = lambda rr: [(c[0] + rr * math.cos(t), c[1] + rr * math.sin(t)) for t in np.linspace(0, 2 * math.pi, n + 1)]
        m.ring(CONCRETE, ring(r)[:-1], z - 0.6, z + 1.0, hue(CONCRETE, (216, 216, 210)), 4.0)
        prev, pz = ring(r + 0.06), z + 1.0
        m.ring(METAL, prev[:-1], z + 0.94, z + 1.08, (180, 184, 188))
        for i in range(1, 7):
            q = math.pi / 2 * i / 6
            cur, cz_ = ring((r + 0.06) * math.cos(q)), z + 1.0 + 2.25 * math.sin(q)
            for j in range(n):
                t = 2 * math.pi * (j + 0.5) / n
                slit = j in (4, 5)
                m.face(METAL, (*prev[j], pz), (*prev[j + 1], pz), (*cur[j + 1], cz_), (*cur[j], cz_), (math.cos(t) * math.cos(q - 0.13), math.sin(t) * math.cos(q - 0.13), math.sin(q - 0.13)),
                       (176, 180, 184) if slit else (238, 238, 236))
            prev, pz = cur, cz_
        s = Side(ring(r)[20], ring(r)[21])
        s.box(d, -0.1, s.L + 0.1, z, z + 0.98, (120, 126, 130), 0.05, 0.0, METAL)


DINTORNI = [Spiazzo, Stazione, TRENO_1, TRENO_2, Piazza, Giochi, Pannello, Deposito, Cappella, Foresteria, Annesso, Fienile, CasaLunga, Tettoia, Nevera, Panchine, Meteo,
            Osservatorio]


# ------------------------------------------------------------------ the summit, 1701 m
class Vetta(Pezzo):
    AT = uv((11821.0, -6492.0))[0]
    P = uv((11816.9, -6489.2), (11816.6, -6493.0), (11818.4, -6496.2), (11820.6, -6498.3), (11824.2, -6498.6), (11825.6, -6495.8), (11826.5, -6492.0), (11825.0, -6488.2), (11823.0, -6485.9),
           (11820.0, -6485.3), (11818.0, -6486.6))

    def draw(self, m, d, A):
        g = self.g
        z = smooth(g, lambda u, v: 1699.72, up=0.5, clear=0.05)
        cloth(m, PAVE, Polygon(self.P), z, (178, 172, 158), step=1.0, skirt=2.6, skirt_mat=MASON, skirt_col=DRY)
        P = [np.array(p) for p in self.P]
        c = np.mean(P, 0)
        rim = [tuple(p + 0.25 * (c - p) / np.hypot(*(c - p))) for p in P]
        railing(m, d, A, rim[4:] + rim[:4], z)                    # open where the path comes up from the south
        a = np.array(uv((11824.0, -6491.2))[0])
        h = z(*a)
        W = lambda p, q: m.F.W(p[0], p[1], q)
        feet = [a + 1.55 * np.array([math.cos(t), math.sin(t)]) for t in (0.5, 0.5 + 2 * math.pi / 3, 0.5 + 4 * math.pi / 3)]
        for f in feet:
            m.tube(METAL, [W(f, h - 0.1), W(a, h + 5.2)], 0.035, (110, 116, 122), 6)
        ring = lambda q: [f + (a - f) * q for f in feet]
        for q0, q1 in ((0.5, 0.64), (0.65, 0.78), (0.79, 0.9)):   # the white sheets of the signal
            lo, hi = ring(q0), ring(q1)
            for i in range(3):
                j = (i + 1) % 3
                o = (lo[i] + lo[j]) / 2 - a
                for sg in (1, -1):
                    m.face(METAL, (*lo[i], h + 5.3 * q0 - 0.1), (*lo[j], h + 5.3 * q0 - 0.1), (*hi[j], h + 5.3 * q1 - 0.1), (*hi[i], h + 5.3 * q1 - 0.1), (*(sg * o), 0.2 * sg), (236, 236, 232))
        p = uv((11825.0, -6492.6))[0]                             # the boundary stone
        zz = z(*p)
        m.box(MASON, p[0] - 0.35, p[0] + 0.35, p[1] - 0.35, p[1] + 0.35, zz - 0.2, zz + 0.4, hue(MASON, (176, 172, 162)), 3.0, skip=("-z",))
        m.box(CONCRETE, p[0] - 0.17, p[0] + 0.17, p[1] - 0.12, p[1] + 0.12, zz + 0.4, zz + 1.5, hue(CONCRETE, (164, 160, 152)), 4.0, skip=("-z",))
        d.picture(ATLAS, p[0], p[1] - 0.12, zz + 0.85, 0.32, 0.5, "-v", A, "cippo", off=0.006)
        for i, (x, y, f) in enumerate(((11818.0, -6487.6, (-0.8, 0.6)), (11821.4, -6486.3, (-0.1, 1)), (11825.4, -6489.8, (0.9, 0.4)), (11818.0, -6494.6, (-0.8, -0.6)))):
            q = np.array(uv((x, y))[0])                          # the four painted panoramas, on slanted desks before the railing
            f = np.array(f) / np.hypot(*f)
            t = np.array([f[1], -f[0]])
            zz = z(*q)
            for e in (-0.55, 0.55):
                b = q + e * t
                m.box(METAL, b[0] - 0.03, b[0] + 0.03, b[1] - 0.03, b[1] + 0.03, zz, zz + 0.9, (90, 96, 100), skip=("-z",))
            lo, hi = q - 0.25 * f, q + 0.25 * f
            C = [(*(lo - 0.8 * t), zz + 0.85), (*(lo + 0.8 * t), zz + 0.85), (*(hi + 0.8 * t), zz + 1.15), (*(hi - 0.8 * t), zz + 1.15)]
            d.face(ATLAS, *C, (*(-0.5 * f), 0.85), (255, 255, 255), uvs=A.uv("cime"))
            m.face(METAL, *[(a_, b_, c_ - 0.03) for a_, b_, c_ in C], (*(0.5 * f), -0.85), (90, 96, 100))
        for x, y in ((11820.4, -6490.6), (11821.0, -6493.6), (11822.6, -6496.4)):
            u, v = uv((x, y))[0]
            sk.bench(m, u, v, z(u, v), 1.8, "v", (150, 154, 158))


class Antenna(Pezzo):
    """The transmitter on the Cima di Sassalto, seen from everywhere: the red and white mast behind the level's own building and
    the curved steel frame full of drums before it."""
    AT = uv((11453.3, -7031.1))[0]
    FRAME_ = uv((11446.0, -7022.8), (11441.2, -7025.4), (11434.8, -7029.6), (11427.4, -7036.6), (11420.5, -7044.3))
    TOP = 1619.0

    def drum(self, m, d, p, o, z, r, col=(226, 228, 228)):
        """A microwave drum of radius r at p, looking along o."""
        o = np.asarray(o, float) / np.hypot(*o)
        t = np.array([-o[1], o[0]])
        q = np.asarray(p, float) + 0.5 * o
        m.tube(METAL, [m.F.W(*p, z), m.F.W(*q, z)], r, col, 14)
        f = lambda e: m.F.W(*(q + r * math.cos(e) * t), z + r * math.sin(e))
        for e in np.linspace(0, 2 * math.pi, 15)[:-1]:
            d.tri(METAL, [m.F.W(*q, z), f(e), f(e + math.pi / 7)], (*o, 0), [(0, 0)] * 3, col)

    def draw(self, m, d, A):
        u, v = self.AT
        z = 1611.0
        W = lambda a, b, q: m.F.W(u + a, v + b, z + q)
        red, white, grey = (202, 44, 36), (236, 236, 232), (150, 156, 160)
        bands = [(0.0, 7.0, 0.75, grey), (7.0, 13.0, 0.62, red), (13.0, 19.0, 0.56, white), (19.0, 25.0, 0.5, red), (25.0, 31.0, 0.42, white), (31.0, 37.0, 0.36, red),
                 (37.0, 43.0, 0.3, white), (43.0, 49.0, 0.22, red), (49.0, 53.0, 0.08, grey)]
        for a, b, r, col in bands:
            m.tube(METAL, [W(0, 0, a), W(0, 0, b)], r, col, 12)
        for q in (10.0, 19.0):                                   # round platforms with their rail
            P = [(u + 1.7 * math.cos(t), v + 1.7 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 13)[:-1]]
            m.prism(METAL, P, z + q, z + q + 0.08, grey, bottom=True)
            sk.rail(m, d, [*P, P[0]], z + q + 0.08, h=1.0, col=grey, post=1.0)
        rng = np.random.default_rng(1130)
        for q in np.arange(14.0, 47.0, 2.4):                     # the panels up the mast
            for t in rng.uniform(0, 2 * math.pi) + np.array([0, 2.1, 4.2]):
                x, y = 0.95 * math.cos(t), 0.95 * math.sin(t)
                d.tube(METAL, [W(0, 0, q + 0.8), W(x, y, q + 0.8)], 0.03, grey, 4)
                d.box(METAL, u + x - 0.13, u + x + 0.13, v + y - 0.13, v + y + 0.13, z + q, z + q + 1.7, (208, 212, 212))
        # the frame: two rows of posts, floors every 3 m, braces
        ln = shapely.LineString(self.FRAME_)
        n = 9
        mid = np.array([u, v])
        steel = (104, 110, 114)
        R = []
        for i in range(n):
            p = np.array(ln.interpolate(i / (n - 1), normalized=True).coords[0])
            e = np.array(ln.interpolate(min(1, (i + 0.2) / (n - 1)), normalized=True).coords[0]) - np.array(ln.interpolate(max(0, (i - 0.2) / (n - 1)), normalized=True).coords[0])
            o = np.array([-e[1], e[0]]) / np.hypot(*e)
            o = o if o @ (p - mid) > 0 else -o                  # away from the mast
            R.append((p, p - 4.5 * o, o))
        beam = lambda p, q, zp, zq, r=0.07: m.tube(METAL, [m.F.W(*p, zp), m.F.W(*q, zq)], r, steel, 4)
        for i, (p, q, o) in enumerate(R):
            for x in (p, q):
                beam(x, x + 0.001, self.g(*x) - 0.5, self.TOP, 0.11)
            low = max(self.g(*p), self.g(*q))
            Z = [h for h in np.arange(self.TOP - 0.3, low + 1.0, -3.0)]
            for h in Z:
                beam(p, q, h, h)
            if i:
                a, b, _ = R[i - 1]
                Y = [h for h in Z if h > max(self.g(*a), self.g(*b)) + 0.8]
                for j, h in enumerate(Y):
                    beam(a, p, h, h)
                    beam(b, q, h, h)
                    if j:
                        k.flat(m, METAL, Polygon([a, p, q, b]).buffer(-0.15), h + 0.05, (120, 124, 126))
                    if (i + j) % 2:
                        beam(a, p, h - 3.0 if h - 3.0 > self.g(*p) else h, h, 0.05)
            for h in Z:
                if rng.random() < 0.55:
                    r = float(rng.choice([0.45, 0.7, 0.95]))
                    self.drum(m, d, p + 0.12 * o, o, h - 1.4, r)
            if i % 2:
                d.tube(METAL, [m.F.W(*p, self.TOP), m.F.W(*p, self.TOP + 2.6)], 0.03, grey, 4)


VETTA, ANTENNA = [Vetta], [Antenna]
