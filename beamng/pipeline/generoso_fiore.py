"""The Fiore di pietra on top of Monte Generoso (Mario Botta, 2017): eight petals of banded stone round a glazed core, two of
them the taller service towers, a wide block towards the terrace, the terrace itself with its parasols, the long stairs
beside it and the platform before the drop to the north. Sizes from the survey (0.5 m) and the free photos of
docs/generoso_foto.md; everything in the frame FIORE."""
import math

import generoso_kit as k
import numpy as np
import shapely
import stazioni_kit as sk
from generoso_kit import CONCRETE, GLASS, GNEIS, STONE, WOOD, Pane, flat, upright
from gottardo_case import Casa
from gottardo_kit import METAL, hue
from shapely.geometry import Polygon, box
from stazioni_kit import Side

FLOOR, CEIL, ROOF = 1601.05, 1604.4, 1617.9
Z0 = 1599.6                                          # the walls start under the ground
HALF, R_IN = 2.875, 10.51                            # half a petal's width; where its cheeks start
FOOT, KNEE = (12.5, 1601.0), (14.25, 1610.1)         # the front of a petal (r, z)
TOP, TALL = (12.15, 1618.7), (11.65, 1620.8)
SERVICE = (1, 7)
BLOCK = (14.6, -6.15, 5.65)                          # the block to the terrace: its front u, its sides v
DECK = 1610.16
U1, V0, V1 = 48.4, -6.0, 5.1                         # the terrace: far end, sides
WALL = 0.45
COPE = (150, 153, 156)


def axis(i):
    t = math.radians(45.0 * i)
    return np.array([math.cos(t), math.sin(t)]), np.array([-math.sin(t), math.cos(t)])


def pt(i, r, s):
    a, t = axis(i)
    return tuple(r * a + s * t)


def octagon(apothem):
    return Polygon([pt(i, apothem, apothem * math.tan(math.pi / 8)) for i in range(8)])


def petal(i, r0, r1, half=HALF):
    return Polygon([pt(i, r0, -half), pt(i, r1, -half), pt(i, r1, half), pt(i, r0, half)])


def core():
    """The plan between the petals: the glazed strips are its eight short sides."""
    return Polygon([pt(i, R_IN, s) for i in range(8) for s in (-HALF, HALF)])


class Fiore(Casa):
    F = k.FIORE
    ZLO, ZHI = 1594.0, 1640.0

    def outline(self):
        g = [petal(i, 0, 14.6) for i in range(8)] + [core(), box(0, BLOCK[1], BLOCK[0], BLOCK[2])]
        return shapely.unary_union(g).buffer(1.2)

    def build(self, A, g):
        self.g = lambda u, v: g(*k.FIORE.W(u, v, 0.0)[:2])
        self.A = A
        for i in range(1, 8):
            self.petal(self.m, self.d, i)
        self.block(self.m, self.d)
        for i in range(1, 7):
            self.strip(self.m, self.d, i)
        self.ground_floor(self.m, self.d, A)
        self.roof(self.m, self.d)

    # -------------------------------------------------------------- a petal
    def petal(self, m, d, i):
        a, t = axis(i)
        tall = i in SERVICE
        top = TALL if tall else TOP
        r0 = FOOT[0] - (FOOT[1] - Z0) * (KNEE[0] - FOOT[0]) / (KNEE[1] - FOOT[1])
        lo = Pane((*(r0 * a), Z0), (*t, 0), (*((KNEE[0] - r0) * a), KNEE[1] - Z0))
        up = Pane((*(KNEE[0] * a), KNEE[1]), (*t, 0), (*((top[0] - KNEE[0]) * a), top[1] - KNEE[1]))
        Lo, Lu = math.hypot(KNEE[0] - r0, KNEE[1] - Z0), math.hypot(top[0] - KNEE[0], top[1] - KNEE[1])
        front, high = box(-HALF, 0, HALF, Lo), box(-HALF, 0, HALF, Lu)
        if tall:
            lo.panel(m, GNEIS, front, STONE)
            up.panel(m, GNEIS, high, STONE)
        else:
            f = Lo / (KNEE[1] - Z0)
            door = box(-HALF + 0.72, -1, HALF - 0.72, (1603.65 - Z0) * f)
            lo.panel(m, GNEIS, front.difference(door), STONE)
            lo.rims(m, GNEIS, box(-9, -9, 9, 9).difference(door), STONE, -WALL, 0.0, holes_only=True)
            tee = box(-2.25, 4.3, 2.25, 8.55).union(box(-0.75, 0.35, 0.75, 4.3001))
            up.panel(m, GNEIS, high.difference(tee), STONE)
            up.window(m, d, tee, STONE, (-0.75, 0.75), (4.3, 6.9), blind=[box(-0.7, 3.1, 0.7, 4.26)])
        # the cheeks: s runs outwards on the right one, inwards on the left one
        prof = [(R_IN, Z0), (r0, Z0), KNEE, top]
        prof += [(5.6, top[1]), (5.6, ROOF), (R_IN, ROOF)] if tall else [(R_IN, top[1])]
        for sg in (1, -1):
            c = upright(-HALF * sg * t, sg * a)
            c.panel(m, GNEIS, Polygon([(sg * r, z) for r, z in prof]), STONE)
        if tall:
            back = upright(5.6 * a, -t)
            back.panel(m, GNEIS, box(-HALF, ROOF, HALF, top[1]), STONE)
            P = petal(i, 5.6, top[0])
            flat(m, CONCRETE, P, top[1] - 0.12, (206, 208, 206))
            self.coping(m, P, top[1] - 0.12, top[1] + 0.05, 0.3)
            if i == 7:
                for s in (-1.35, 0.0, 1.35):                      # the three chrome vents
                    W = lambda z: m.F.W(*pt(i, 6.9, s), z)
                    m.tube(METAL, [W(top[1] - 0.1), W(top[1] + 0.7)], 0.34, (196, 200, 204), 14)
                    m.tube(METAL, [W(top[1] + 0.7), W(top[1] + 1.05)], 0.48, (214, 218, 222), 14)
                    k_ = [(*pt(i, 6.9 + 0.48 * math.cos(q), s + 0.48 * math.sin(q)),) for q in np.linspace(0, 2 * math.pi, 15)[:-1]]
                    m.poly_flat(METAL, k_, top[1] + 1.05, True, (214, 218, 222))
        else:
            P = petal(i, R_IN, top[0])
            open_ = Polygon([pt(i, R_IN - 1, -HALF + WALL), pt(i, top[0] - WALL, -HALF + WALL), pt(i, top[0] - WALL, HALF - WALL), pt(i, R_IN - 1, HALF - WALL)])
            self.parapet(m, P.difference(open_), ROOF, top[1])

    def coping(self, m, P, z0, z1, w):
        ring = P.buffer(0.04, join_style="mitre").difference(P.buffer(-w, join_style="mitre"))
        flat(m, METAL, ring, z1, COPE)
        for r, inward in ((ring.exterior, False), (ring.interiors[0], True)):
            m.ring(METAL, np.array(r.coords)[:-1], z0, z1, COPE, inward=inward)

    def parapet(self, m, ring, z0, z1):
        """The stone rim round a part of the roof with its metal coping."""
        for p in sk._polys(ring):
            m.ring(GNEIS, np.array(shapely.geometry.polygon.orient(p).exterior.coords)[:-1], z0, z1, hue(GNEIS, STONE), 4.0)
            flat(m, METAL, p.buffer(0.03, join_style="mitre"), z1 + 0.05, COPE)
            m.ring(METAL, np.array(shapely.geometry.polygon.orient(p.buffer(0.03, join_style="mitre")).exterior.coords)[:-1], z1 - 0.02, z1 + 0.05, COPE)

    # -------------------------------------------------------------- the block to the terrace
    def block(self, m, d):
        u1, v0, v1 = BLOCK
        ztop = TOP[1]
        f = upright((u1, v0), (0, 1))
        W = v1 - v0
        hole = box(0.7, DECK - 0.02, W - 0.7, 1613.6)
        f.panel(m, GNEIS, box(0, Z0, W, ztop).difference(hole), STONE)
        f.window(m, d, hole, STONE, np.arange(0.7, W - 0.6, (W - 1.4) / 7)[1:], (DECK + 2.3,), reveal=0.9, frame=(66, 70, 76), glass=(38, 46, 58))
        for a, b in (((v0 - 0.05 + 4.05, v0), (u1, v0)), ((u1, v1), (v1 + 4.05, v1))):      # from the cheeks of the towers
            s = Side(a, b)
            s.panel(m, GNEIS, box(0, Z0, s.L, ztop), hue(GNEIS, STONE))
        P = Polygon([(9.0, v0), (u1, v0), (u1, v1), (9.0, v1)])
        self.parapet(m, P.difference(box(0, v0 + WALL, u1 - WALL, v1 - WALL)).difference(shapely.unary_union([petal(i, 5, 12.6) for i in SERVICE])), ROOF, ztop)

    # -------------------------------------------------------------- the glazed strips
    def strip(self, m, d, i):
        a, b = pt(i, R_IN, HALF), pt(i + 1, R_IN, -HALF)
        e = np.subtract(b, a)
        L = float(np.hypot(*e))
        p = upright(a, e)
        z, H = CEIL, (ROOF + 0.1 - CEIL) / 4
        p.panel(m, GLASS, box(0, CEIL, L, ROOF + 0.1), (30, 40, 58), 0.0)
        lines = []
        for _ in range(4):
            y = z
            for h, kind in ((0.95, "light"), (0.85, "dark"), (0.75, "small"), (0.85, "dark")):
                h *= H / 3.4
                if kind == "light":
                    p.panel(d, GLASS, box(0.1, y, L - 0.1, y + h), (156, 188, 214), 0.012)
                if kind == "small":
                    for s0 in (0.12, L / 2 + 0.06):
                        g = box(s0, y + 0.06, s0 + L / 2 - 0.18, y + h - 0.06)
                        p.plate(d, METAL, g.difference(g.buffer(-0.07)), (44, 48, 54), 0.0, 0.07)
                elif kind == "dark":
                    lines.append(box(L / 2 - 0.03, y, L / 2 + 0.03, y + h))
                lines.append(box(0, y - 0.035, L, y + 0.035))
                y += h
            z += H
        fr = shapely.unary_union(lines + [box(0, CEIL, 0.12, ROOF + 0.1), box(L - 0.12, CEIL, L, ROOF + 0.1), box(0, ROOF - 0.05, L, ROOF + 0.12), box(0, CEIL - 0.05, L, CEIL + 0.14)])
        p.plate(m, METAL, fr, (46, 50, 56), -0.1, 0.05)
        sk.rail(m, d, [a, b], ROOF + 0.1, h=1.0, col=(196, 200, 202), post=1.3)

    # -------------------------------------------------------------- the open ground floor
    def ground_floor(self, m, d, A):
        open_ = [i for i in range(1, 8) if i not in SERVICE]
        plan = shapely.unary_union([core()] + [petal(i, 5, 12.7) for i in range(1, 8)])
        flat(m, CONCRETE, plan, FLOOR, (176, 175, 170))
        m.ring(CONCRETE, np.array(shapely.geometry.polygon.orient(core()).exterior.coords)[:-1], Z0, FLOOR, hue(CONCRETE, (170, 169, 164)), 4.0)
        flat(m, CONCRETE, core(), CEIL, (240, 240, 236), up=False)
        for i in open_:
            a, t = axis(i)
            flat(m, CONCRETE, petal(i, R_IN, 13.1), 1603.95, (232, 232, 228), up=False)
            upright(R_IN * a, -t).panel(m, CONCRETE, box(-HALF, 1603.95, HALF, CEIL), (232, 232, 228))
            for sg in (1, -1):                                   # the inner faces of the cheeks and their ends
                c = upright(sg * (HALF - WALL) * t, sg * a)
                c.panel(m, GNEIS, Polygon([(sg * r, z) for r, z in ((R_IN, Z0), (12.3, Z0), (12.75, 1603.95), (R_IN, 1603.95))]), STONE)
                e = upright(R_IN * a, -t)
                e.panel(m, GNEIS, box(min(sg * HALF, sg * (HALF - WALL)), Z0, max(sg * HALF, sg * (HALF - WALL)), 1603.95), STONE)
            front = upright(12.62 * a, -t)                       # the back of the front beside the opening
            for x0, x1 in ((-HALF, -HALF + 0.72), (HALF - 0.72, HALF)):
                front.panel(m, GNEIS, box(x0, Z0, x1, 1603.95), STONE)
            front.panel(m, GNEIS, box(-HALF, 1603.6, HALF, 1603.95), STONE)
        for i in SERVICE:                                        # the feet of the two service towers
            a, t = axis(i)
            for sg in (1, -1):
                upright(-HALF * sg * t, sg * a).panel(m, GNEIS, box(min(sg * 6.0, sg * R_IN), Z0, max(sg * 6.0, sg * R_IN), CEIL), STONE)
        ap = 7.2
        w = ap * math.tan(math.pi / 8)
        for i in range(8):                                       # the lobby: glass towards the portico, plaster behind the towers
            a, t = axis(i)
            p = upright(ap * a, t)
            g = box(-w, FLOOR, w, CEIL)
            if i in (0, *SERVICE):
                p.panel(m, CONCRETE, g, (214, 212, 206))
                continue
            p.panel(m, GLASS, g, (40, 46, 54))
            fr = [box(x - 0.04, FLOOR, x + 0.04, CEIL) for x in np.linspace(-w, w, 5)] + [box(-w, z - 0.04, w, z + 0.04) for z in (FLOOR + 0.05, FLOOR + 2.4, CEIL - 0.05)]
            p.plate(d, METAL, shapely.unary_union(fr), (36, 38, 42), 0.0, 0.06)
        for i in open_:
            for q in (-0.5, 0.5):
                u, v = pt(i + q, 9.1, 0)
                if q < 0 or i == open_[-1]:
                    m.tube(CONCRETE, [m.F.W(u, v, FLOOR), m.F.W(u, v, CEIL)], 0.24, hue(CONCRETE, (150, 149, 145)), 14)

    # -------------------------------------------------------------- the roof terrace
    def roof(self, m, d):
        u1, v0, v1 = BLOCK
        plan = [core(), box(6.0, v0 + WALL, u1 - WALL, v1 - WALL)] + [petal(i, R_IN - 1, TOP[0] - WALL, HALF - WALL) for i in range(2, 7)]
        plan = shapely.unary_union(plan).difference(shapely.unary_union([petal(i, 5.6, 13) for i in SERVICE]))
        flat(m, WOOD, plan, ROOF, (146, 136, 124))
        n = 20
        c = lambda r: [(r * math.cos(q), r * math.sin(q)) for q in np.linspace(0, 2 * math.pi, n + 1)[:-1]]
        m.ring(METAL, c(1.45), ROOF, ROOF + 0.75, (176, 180, 184))
        m.poly_flat(METAL, c(1.45), ROOF + 0.75, True, (196, 200, 204))
        d.poly_flat(GLASS, c(1.12), ROOF + 0.77, True, (92, 168, 186))
        sk.rail(m, d, [(12.0, v0 + WALL + 0.1), (12.0, v1 - WALL - 0.1)], ROOF, h=1.0, col=(196, 200, 202))


# ------------------------------------------------------------------ the terrace
class Terrazza(Casa):
    F = k.FIORE
    ZLO, ZHI = 1594.0, 1625.0

    def outline(self):
        return box(13.5, V0 - 0.9, U1 + 1.2, V1 + 0.9)

    def build(self, A, g):
        self.g = lambda u, v: g(*k.FIORE.W(u, v, 0.0)[:2])
        self.deck(self.m, self.d, A)
        self.stairs(self.m, self.d)

    def low(self, a, b):
        return min(self.g(*(np.asarray(a) + q * np.subtract(b, a))) for q in np.linspace(0, 1, 24)) - 1.0

    def deck(self, m, d, A):
        u0 = BLOCK[0] - 1.0
        P = box(u0, V0, U1, V1)
        wood = box(u0, V0 + 0.75, 46.9, V1 - 0.55)
        flat(m, WOOD, wood, DECK, (138, 126, 112))
        flat(m, CONCRETE, P.difference(wood), DECK, (224, 224, 220))
        for a, b in (((BLOCK[0], V0), (U1, V0)), ((U1, V0), (U1, V1)), ((U1, V1), (BLOCK[0], V1))):
            s = Side(a, b)
            z0 = self.low(a, b)
            north = a[1] == b[1] == V1
            hole = [box(9.0, 1604.6, 11.6, 1607.4)] if north else []
            s.panel(m, k.BLOCKS, box(0, z0, s.L, DECK - 0.35).difference(shapely.unary_union(hole)), hue(k.BLOCKS, (184, 183, 179)), 0.0, 3.6)
            s.panel(m, CONCRETE, box(0, DECK - 0.35, s.L, DECK), hue(CONCRETE, (222, 222, 218)), 0.0, 4.0)
            for h in hole:                                       # the light service door over the drop
                s.panel(m, METAL, h, (226, 228, 228), -0.05)
        for v, out in ((V0, -1), (V1, 1)):                       # the side parapets: concrete, a coping, a slim rail
            a, b = sorted((v, v - out * 0.32))
            m.box(CONCRETE, BLOCK[0], 46.0, a, b, DECK, DECK + 0.62, hue(CONCRETE, (218, 218, 214)), 4.0, skip=("-z",))
            y = v - out * 0.16
            sk.rail(m, d, [(BLOCK[0], y), (46.0, y)], DECK + 0.62, h=0.45, col=(120, 124, 128), post=2.4)
        rng = np.random.default_rng(2017)
        for i in range(6):
            for v in (2.35, -1.3):
                u = 17.4 + 3.7 * i
                sk.umbrella(m, u, v, DECK, 1.78, (238, 238, 236))
                for a, b in ((-0.85, 0.85), (0.9, -0.8)):
                    k.table(d, u + a, v + b, DECK, float(rng.uniform(-0.1, 0.1)))
        for u0, u1, v0, v1 in ((44.4, 44.9, -3.4, 1.6), (41.6, 44.4, 1.6, 2.1), (41.9, 44.4, -4.0, -3.4)):
            m.box(CONCRETE, u0, u1, v0, v1, DECK, DECK + 0.45, hue(CONCRETE, (206, 206, 202)), 4.0, skip=("-z",))
            m.box(METAL, u0 + 0.04, u1 - 0.04, v0 + 0.04, v1 - 0.04, DECK + 0.45, DECK + 0.5, (146, 116, 88), skip=("-z",))

    def stairs(self, m, d):
        a0, pitch, n = 23.0, 4.7, 10
        lo, hi, va, vb = 1601.35, DECK - 0.35, V0 - 2.1, V0
        rise, tread = (hi - lo) / (5 * n), 0.3
        c = hue(CONCRETE, (204, 203, 198))
        line = [(a0 - 0.2, lo)]
        for f in range(5):
            u, z = a0 + f * pitch, lo + f * n * rise
            for i in range(n):
                zt = z + (i + 1) * rise
                m.face(CONCRETE, (u + i * tread, vb, zt - rise), (u + i * tread, va, zt - rise), (u + i * tread, va, zt), (u + i * tread, vb, zt), (-1, 0, 0), hue(CONCRETE, (168, 167, 162)), 4.0)
                m.face(CONCRETE, (u + i * tread, va, zt), (u + (i + 1) * tread, va, zt), (u + (i + 1) * tread, vb, zt), (u + i * tread, vb, zt), (0, 0, 1), c, 4.0)
            e = u + n * tread
            q = a0 + (f + 1) * pitch if f < 4 else U1 + 0.6
            zt = z + n * rise
            m.face(CONCRETE, (e, va, zt), (q, va, zt), (q, vb, zt), (e, vb, zt), (0, 0, 1), c, 4.0)
            line += [(u, z), (e, zt)]
        line.append((U1 + 0.6, hi))
        # the outer side: a concrete string down to the grass, the metal balustrade on it, the hand rails
        s = Side((0.0, va), (60.0, va))
        L = [(u, z) for u, z in line]
        z0 = self.low((a0, va), (U1, va)) - 0.5
        s.panel(m, CONCRETE, Polygon([(L[0][0], z0)] + [(L[-1][0], z0)] + L[::-1]).buffer(0), hue(CONCRETE, (196, 195, 190)), 0.05)
        g = Polygon([(u, z - 0.3) for u, z in L] + [(u, z + 1.0) for u, z in L[::-1]]).buffer(0)
        s.plate(m, g, (150, 155, 160), 0.05, 0.11, METAL)
        b = Side((60.0, va), (0.0, va))
        b.panel(m, METAL, Polygon([(60 - u, z) for u, z in g.exterior.coords[:-1]]).buffer(0), (150, 155, 160), -0.05)
        top = [m.F.W(u, va - 0.08, z + 1.05) for u, z in L]
        m.tube(METAL, top, 0.035, (178, 182, 186), 6)
        d.tube(METAL, [m.F.W(u, vb - 0.09, z + 0.95) for u, z in L[1:]], 0.025, (84, 88, 92), 6)


# ------------------------------------------------------------------ the platform to the north
RIM = [(11740.3, -6824.8), (11735.3, -6824.5), (11723.7, -6832.4), (11715.4, -6839.6), (11723.3, -6852.4)]

PLATFORM = [*RIM, (11726.5, -6853.4), k.CENTRE, (11742.5, -6832.0)]


class Piattaforma(Casa):
    """The gravel platform round the northern petals, on the level's own rim wall."""
    F = k.FIORE

    def outline(self):
        return shapely.Point(0, 0).buffer(0.05)

    prop_outline = outline

    def build(self, A, g):
        m, d = self.m, self.d
        rim, P = k.to_fiore(*RIM), Polygon(k.to_fiore(*PLATFORM)).buffer(-0.12, join_style="mitre")
        flat(m, k.GRAVEL, P.difference(core()), FLOOR - 0.03, (152, 152, 150))
        m.ring(CONCRETE, np.array(shapely.geometry.polygon.orient(P).exterior.coords)[:-1], FLOOR - 2.2, FLOOR - 0.03, hue(CONCRETE, (170, 168, 162)), 4.0)
        ln = Polygon(rim + [(0, 0)]).buffer(-0.3, join_style="mitre")
        near = lambda p: min(np.array(ln.exterior.coords)[:-1].tolist(), key=lambda q: np.hypot(q[0] - p[0], q[1] - p[1]))
        k.railing(m, d, A, [near(p) for p in rim], FLOOR - 0.03)


FIORI = [Fiore, Terrazza, Piattaforma]
