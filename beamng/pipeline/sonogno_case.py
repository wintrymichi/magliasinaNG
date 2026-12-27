"""The village of Sonogno (step "sonogno"): every house on its measured outline under its measured roof (dati/sonogno_case.json), walls
after free photos (docs/corippo_sonogno_foto.md): the square with the museum, the house with the outside stairs, the communal oven, the
church of Santa Maria Lauretana with its bell tower, the inn.

Seen from near on photos: the rows of TABLE and the classes. ASSUMED: the others: in the old village the walls of their neighbours
(gneiss, a third of them under lime), farther out the plastered houses of the last sixty years among stone barns.
"""
import math

import airolo_kit as ak
import gottardo_kit as gk
import numpy as np
import rustici_kit as rk
import shapely
import stazioni_kit as sk
from rustici_kit import CUT, LASTRONE, METAL, PLASTER, RASA, SASSO, SLAB, TAVOLE, Rustico, box, pl, rect
from shapely.geometry import Point, Polygon
from stazioni_kit import Side, arch

SONOGNO = ak.Paese((-7100.0, 39700.0), "sonogno_case.json")
S, E, W = (0, -1), (1, 0), (-1, 0)
SW, SE, NW, NE = (-1, -1), (1, -1), (-1, 1), (1, 1)
BROWN, DARKRED, GREEN = (112, 78, 56), (134, 62, 48), (84, 100, 76)
SALMON = (216, 172, 144)
CORE = Polygon([(-118, 2), (-112, -62), (-92, -98), (-60, -178), (-40, -178), (-8, -58), (2, -28), (34, 6), (56, 8), (62, 52), (46, 74), (28, 88), (8, 82), (-34, 48), (-64, 24)])


def r(k, **o):
    return {"k": k, **o}


TABLE = {
    23: r("intonaco", col=SALMON, gal=2, galf=0.55, shut=BROWN, corn=False, front=SW, chim=2, rail="assi", fiorig=1.0),
    24: r("rasa", corn=True, gal=1, front=S, chim=1), 26: r("intonaco", col=(224, 218, 204), gal=1, shut=BROWN, corn=False, front=S),
    221: r("intonaco", col=(224, 218, 204), gal=1, shut=BROWN, corn=False, front=S, chim=0),
    28: r("rasa", col=(255, 254, 250), corn=False, gal=1, galf=0.98, front=SE, chim=2, passo=2.7, w=0.75, h=0.95),
    41: r("sasso", corn=False, gal=1, front=SE, shut=BROWN), 42: r("sasso", corn=True, gal=0, front=SE, chim=1), 43: r("sasso", corn=True, gal=0, front=SE, chim=1),
    49: r("sasso", corn=False, gal=1, front=SE, fiorig=1.0), 50: r("rasa", col=(255, 254, 250), corn=False, gal=0, front=E, chim=1),
    56: r("sasso", gal=1, front=E, fiorig=1.0, corn=False), 58: r("sasso", corn=False, gal=0, front=SE, chim=0), 62: r("sasso", corn=False, gal=0, front=E),
    65: r("intonaco", col=(236, 233, 224), corn=False, gal=0, front=NE, chim=1, foot=0.4), 67: r("rasa", gal=1, corn=False, front=SW, rail="assi"),
    69: r("sasso", gal=1, corn=False, front=SE), 161: r("sasso", corn=True, gal=1, front=SE, shut=(104, 62, 46), fiori=0.7, fiorig=1.0, galf=0.95),
    237: r("rasa", corn=False, gal=1, front=E, col=(255, 254, 250)), 242: r("intonaco", col=(214, 206, 188), corn=False, gal=0, chim=0, foot=0.0, cieca=False),
    89: r("intonaco", col=(226, 206, 168), corn=False, gal=1, shut=GREEN, front=SE, chim=2),
    88: r("intonaco", col=(206, 204, 198), corn=False, gal=0, chim=0, passo=4.0),
}


class Casetta(Rustico):
    V, F = SONOGNO, SONOGNO.frame
    ZLO, ZHI = 850.0, 1320.0
    TABLE = TABLE

    def style(self, rng):
        p = Polygon(self.V.uv(*SONOGNO.data()["case"][str(self.N)]["poly"]))
        o = super().style(rng)
        if p.area < 26.0:                                         # a hut
            o.update(k="sasso", chim=0, gal=0, corn=False, timp=rng.random() < 0.3)
        elif not CORE.contains(p.centroid) and p.area > 62.0 and rng.random() < 0.75:
            c = [(232, 226, 212), (226, 212, 188), (222, 216, 204), (214, 196, 170), (238, 234, 226)][rng.integers(5)]
            o.update(k="intonaco", col=c, corn=False, gal=int(rng.random() < 0.7), shut=[BROWN, DARKRED, GREEN, BROWN][rng.integers(4)], rail="assi", timp=rng.random() < 0.3, lose=False)
        elif not CORE.contains(p.centroid):
            o.update(k="sasso", corn=False, gal=0, chim=int(rng.random() < 0.4), timp=rng.random() < 0.25)
        return o

    def named(self, cell, w, h, z=None, x=0.5):
        """The board or the letters of the house on its front."""
        s = self.main
        z = self.level(s) + 2.35 if z is None else z
        s.fill(self.d, self.A, cell, box(s.L * x - w / 2, z, s.L * x + w / 2, z + h), 0.045, CUT)

    def more(self, m, d, A):
        if self.N == 89:
            self.named("osteria", min(4.0, self.main.L * 0.6), 0.55)
        if self.N == 50:                                          # its very tall chimney
            c = np.array(Polygon(self.P).centroid.coords[0]) + 1.4 * self.main.n
            z = self.roof.z(c)
            if z is not None:
                self.stack(c, z - 0.6, z + 3.0, 0.75)


class Museo(Casetta):
    """28: the old house of the museum: its gable to the square is bare but for the holes under the ridge."""

    def openings(self, s, shape, main):
        if s.n[0] > 0.3 and s.n[1] > 0.3 and s.L > 4:
            c = s.L / 2
            z = shape.bounds[3]
            return [{"g": rect(c + x, z - 1.7, 0.28, 0.36), "cell": "r_buco", "kind": "low"} for x in (-0.9, 0.9) if shape.buffer(-0.1).contains(rect(c + x, z - 1.7, 0.28, 0.36))]
        return super().openings(s, shape, main)

    def more(self, m, d, A):
        s = max((q for q in self.S if q.n[0] > 0.3 and q.n[1] > 0.3), key=lambda q: q.L)
        z = self.level(s) + 2.3
        s.fill(d, A, "museo", box(s.L * 0.68, z, s.L * 0.68 + 1.5, z + 0.34), 0.04)


class MuseoNuovo(Casetta):
    """27: the new wing of the museum: one block of concrete, walls and roof, a slit in the gable over the shop window."""
    GREY = (172, 166, 156)

    def __init__(self):
        super().__init__()
        self.o.update(k="intonaco", col=self.GREY, corn=False, gal=0, chim=0, front=NE, foot=0.0, tin=(168, 163, 154), shut=None, timp=False)
        self.roof.over = 0.0

    def rafters(self, Sd):
        pass

    def openings(self, s, shape, main):
        if not main:
            return []
        z, c = self.level(s), s.L / 2
        top = shape.bounds[3]
        ops = [(rect(c - 0.45, z + 0.1, 2.0, 2.0), "vetrata"), (rect(c + 1.15, z + 0.1, 0.8, 2.0), "vetrata"), (rect(c, z + 2.35, 3.1, 0.6), "r_buco"), (rect(c, top - 2.9, 0.28, 1.9), "r_buco")]
        return [{"g": g, "cell": k, "kind": "low"} for g, k in ops if shape.buffer(-0.1).contains(g)]

    def wall(self, m, d, A, s, shape, ops, col, mat, zones=()):
        gk.wall(m, d, A, s, shape, [(q["g"], q["cell"]) for q in ops], col, mat, reveal=0.25, inside=self.GREY)


class Scala(Casetta):
    """42: the house on the square with the wooden stairs to the loft, a craft shop below."""

    def openings(self, s, shape, main):
        if not main:
            return super().openings(s, shape, main)
        z, L = self.level(s), s.L
        self.zg = self.eaves + 0.1
        ops = [(rect(L * 0.3, z + 1.0, 0.7, 0.9), "r_grata", "low"), (rect(L * 0.17, z + 2.65, 0.62, 0.72), "r_fin", "win"), (rect(L * 0.74, z + 0.08, 0.95, 1.9), "r_porta", "door"),
               (rect(L * 0.5, self.zg + 0.05, 0.85, 1.6), "r_porta_n", "door")]
        return [{"g": g, "cell": c, "kind": k, "corn": k == "win"} for g, c, k in ops if shape.buffer(-0.08).contains(g)]

    def more(self, m, d, A):
        s, L, z = self.main, self.main.L, self.zg
        self.gallery(s, z, L * 0.12, L * 0.88, 1.05)
        g = self.level(s)
        n, x0, x1 = 12, L * 0.6, L * 0.6 + 3.4                    # the flight down along the wall, to the right
        zf = max(g, z - 2.7)
        for i in range(n):
            a = x0 + (x1 - x0) * i / n
            zt = z - (z - zf) * (i + 0.5) / n
            s.box(d, a, a + (x1 - x0) / n + 0.05, zt - 0.05, zt, (170, 146, 124), 1.85, 1.08, TAVOLE)
        for o in (1.1, 1.85):
            for dz, w in ((0.0, 0.2), (0.95, 0.07)):
                p, q = s.uv(x0, o), s.uv(x1, o)
                m.tube(METAL, [m.F.W(*p, z + dz - 0.1), m.F.W(*q, zf + dz - 0.1)], w / 2, (88, 66, 50), 4)
        s.box(m, x1 - 0.05, x1 + 1.0, zf - 0.08, zf, (170, 146, 124), 1.9, 1.0, TAVOLE)
        for x in (x1, x1 + 0.9):
            for o in (1.05, 1.85):
                p = s.uv(x, o)
                m.box(METAL, p[0] - 0.05, p[0] + 0.05, p[1] - 0.05, p[1] + 0.05, self.g(*p) - 0.3, zf + 0.95, (88, 66, 50))
        o0, b = 1.0, -3.6                                         # and back along the side wall to the ground
        zb = self.g(*s.uv(x1 + 0.45, b))
        n = max(3, int((zf - zb) / 0.22))
        for i in range(n):
            o = o0 + (b - o0) * i / n
            zt = zf - (zf - zb) * (i + 0.5) / n
            s.box(d, x1, x1 + 0.9, zt - 0.05, zt, (170, 146, 124), o, o + (b - o0) / n - 0.05, TAVOLE)
        for x in (x1, x1 + 0.9):
            for dz, w in ((0.0, 0.2), (0.95, 0.07)):
                p, q = s.uv(x, o0), s.uv(x, b)
                m.tube(METAL, [m.F.W(*p, zf + dz - 0.1), m.F.W(*q, zb + dz)], w / 2, (88, 66, 50), 4)
        self.named("artigiano", 2.1, 0.32, g + 2.12, 0.3)


class Forno(Casetta):
    """64: the communal oven: an open shed, its front black with soot, the iron door over the stone bench."""

    def __init__(self):
        super().__init__()
        self.o.update(k="sasso", corn=False, gal=0, chim=0, front=NW, timp=False)

    def openings(self, s, shape, main):
        if not main:
            return []
        z = self.level(s)
        inner = shape.buffer(-0.42, join_style="mitre").intersection(box(-9, z + 0.5, 99, shape.bounds[3] - 0.45))
        g = max(sk._polys(inner), key=lambda p: p.area)
        return [{"g": g, "cell": None, "kind": "low"}]

    def wall(self, m, d, A, s, shape, ops, col, mat, zones=()):
        if not ops:
            return super().wall(m, d, A, s, shape, ops, col, mat, zones)
        g = ops[0]["g"]
        gk.wall(m, d, A, s, shape, [(g, None)], col, mat, reveal=1.3, inside=(84, 78, 72))
        s.panel(m, SASSO, g, (112, 104, 98), -1.3, 2.2)
        z, c = g.bounds[1], s.L / 2
        s.fill(d, A, "forno", box(c - 0.38, z + 0.72, c + 0.38, z + 1.32), -1.27)
        s.box(m, c - 1.2, c + 1.2, z + 0.4, z + 0.52, SLAB, -0.75, -1.29, LASTRONE)
        s.box(m, c - 1.1, c + 1.1, z + 1.6, z + 1.74, (120, 112, 106), -0.95, -1.29, LASTRONE)
        s.box(m, 0.0, s.L, z - 0.12, z + 0.02, SLAB, 0.35, -1.2, LASTRONE)


class Chiesa(Casetta):
    """8: Santa Maria Lauretana: plain walls of lime plaster, the front to the valley in cream and salmon under its gable."""
    CREMA = (228, 218, 198)

    def __init__(self):
        super().__init__()
        self.o.update(k="intonaco", col=(222, 212, 194), corn=False, gal=0, chim=0, front=SE, foot=0.0, shut=None, timp=False)

    def openings(self, s, shape, main):
        if main or s.L < 3.0:
            return []
        c, top, z = s.L / 2, min(self.roof.near(s, x * s.L) or 9e9 for x in (0.1, 0.5, 0.9)), self.level(s)
        if top - z < 5.0:
            return [{"g": g, "cell": k, "kind": "low"} for g, k in ((rect(c, z + 0.1, 0.95, 2.05), "r_porta"),) if shape.buffer(-0.1).contains(g)]
        g = arch(c, top - 2.4, min(1.9, s.L - 1.2), 1.0, n=12)
        return [{"g": g, "cell": "r_fin_v", "kind": "low"}] if shape.buffer(-0.1).contains(g) else []

    def rafters(self, Sd):
        pass

    def wall(self, m, d, A, s, shape, ops, col, mat, zones=()):
        if s is not self.main:
            return super().wall(m, d, A, s, shape, ops, col, mat, zones)
        L, c, z = s.L, s.L / 2, self.level(s)
        ze = min(self.roof.near(s, 0.15), self.roof.near(s, L - 0.15))
        door = rect(c, z + 0.2, 1.7, 2.9)
        lun = arch(c, z + 5.0, 2.0, 1.05, n=14)
        gk.wall(m, d, A, s, shape, [(g, k) for g, k in ((door, "portale"), (lun, "r_fin_v")) if shape.buffer(-0.1).contains(g)], self.CREMA, PLASTER, reveal=0.3, inside=self.CREMA)
        p, q = pl((236, 230, 216)), pl((214, 164, 138))
        cut = lambda g: g.intersection(shape)
        e = 0.7
        for a, b in ((e + 0.25, c - 1.7), (c + 1.7, L - e - 0.25)):             # the salmon panels between the pilasters
            if b - a > 0.6:
                s.panel(m, PLASTER, cut(box(a, z + 1.2, b, ze - 1.1)), q, 0.015)
        for a, b in ((0.0, e), (c - 1.6, c - 1.15), (c + 1.15, c + 1.6), (L - e, L)):
            s.plate(m, cut(box(a, z - 0.5, b, ze - 0.75)).difference(door).difference(lun), p, 0.0, 0.12)
        s.plate(m, cut(box(0, z - 0.6, c - 1.0, z + 0.9).union(box(c + 1.0, z - 0.6, L, z + 0.9))), pl((196, 190, 178)), 0.0, 0.17)
        for a, b, o in ((ze - 0.75, ze - 0.45, 0.16), (ze - 0.45, ze - 0.2, 0.3)):
            s.plate(m, cut(box(0, a, L, b)), p, 0.0, o)
        rim = shape.difference(shape.buffer(-0.35, join_style="mitre")).intersection(box(-1, ze, L + 1, 9999))
        s.plate(m, rim, p, 0.0, 0.2)
        s.plate(m, box(c - 1.2, z, c + 1.2, z + 3.5).difference(rect(c, z - 1, 1.7, 4.1)), (212, 206, 196), 0.0, 0.16, LASTRONE, 2.0)
        s.box(m, c - 1.4, c + 1.4, z + 3.5, z + 3.68, (212, 206, 196), 0.34, 0.0, LASTRONE)
        for i in range(2):
            s.box(m, c - 1.6 + 0.3 * i, c + 1.6 - 0.3 * i, z - 0.4, z + 0.1 + 0.1 * i, SLAB, 0.9 - 0.35 * i, -0.28, LASTRONE)
        s.fill(d, A, "fresco", box(c - 0.5, z + 3.8, c + 0.5, z + 4.8), 0.02)


class Campanile(Casetta):
    """222: the bell tower: corners of stone round a plastered shaft, the clock, a belfry, an eight-sided lantern under a small dome."""
    CREMA, SAL = (232, 222, 198), (214, 158, 130)

    def draw(self, m, d, A):
        P = gk.ccw(np.array(Polygon(self.P).minimum_rotated_rectangle.exterior.coords)[:4])
        c = P.mean(0)
        P = c + (P - c) * 0.94
        z0 = self.foot(P)
        dial, bell, top = 934.0, 937.2, 943.4
        w, st = pl(self.CREMA), (246, 243, 236)
        for s in gk.sides(P):
            x, L = s.L / 2, s.L
            slits = [(rect(x, z, 0.3, 0.8), "r_buco") for z in (922.5, 927.0, 931.0)]
            gk.wall(m, d, A, s, box(0, z0, L, bell), slits, st, RASA, reveal=0.3, inside=(170, 160, 146))
            for a in np.arange(math.floor(z0), bell - 0.5, 0.5):                      # the corner stones
                k = 0.95 if int(a * 2) % 2 else 0.7
                for q in (box(0, a, k, a + 0.47), box(L - k, a, L, a + 0.47)):
                    s.plate(m, q, (232, 228, 220), 0.0, 0.05, SASSO, 2.2)
            for z in (919.6, 929.0):
                s.box(m, 0.0, L, z, z + 0.24, SLAB, 0.12, 0.0, LASTRONE)
            s.plate(m, box(x - 1.12, dial + 0.35, x + 1.12, dial + 2.6), pl((216, 186, 130)), 0.0, 0.06)
            s.fill(d, A, "orologio", Point(x, dial + 1.47).buffer(0.98), 0.09, CUT)
            for a, b, o in ((bell - 0.3, bell - 0.1, 0.18), (bell - 0.1, bell + 0.12, 0.34)):
                s.box(m, -o * 0.0, L, a, b, SLAB, o, 0.0, LASTRONE)
            hole = arch(x, bell + 0.75, 1.55, 3.7)
            gk.wall(m, d, A, s, box(0, bell, L, top), [(hole, None)], self.CREMA, PLASTER, reveal=0.5, inside=self.CREMA)
            for q, o in ((box(0, bell + 0.12, 0.6, top - 0.8), 0.1), (box(L - 0.6, bell + 0.12, L, top - 0.8), 0.1), (hole.buffer(0.17).difference(hole).difference(box(0, 0, 9, bell + 0.75)), 0.08),
                         (box(0, top - 0.8, L, top - 0.55), 0.2), (box(0, top - 0.55, L, top - 0.25), 0.36), (box(0, top - 0.25, L, top), 0.62)):
                s.plate(m, q, w, 0.0, o)
        big = c + (P - c) * (1 + 0.62 / 2.1)
        for z, up in ((top, True), (top - 0.3, False)):           # the wide cornice, closed at its corners
            m.poly_flat(PLASTER, [tuple(p) for p in big], z, up, w, 4.0)
        for s in gk.sides(big):
            s.panel(m, PLASTER, box(0, top - 0.3, s.L, top), w)
        m.poly_flat(PLASTER, [tuple(p) for p in P], bell + 0.7, True, pl((150, 144, 134)), 4.0)
        m.poly_flat(PLASTER, [tuple(p) for p in P], top - 0.9, False, pl((150, 144, 134)), 4.0)
        a0 = math.atan2(*(P[1] - P[0])[::-1]) + math.pi / 8
        ring = lambda R: gk.ccw([c + R * np.array([math.cos(a0 + i * math.pi / 4), math.sin(a0 + i * math.pi / 4)]) for i in range(8)])
        zl = top + 2.5
        for s in gk.sides(ring(1.62)):                            # the lantern
            s.panel(m, PLASTER, box(0, top, s.L, zl), w)
            s.panel(d, PLASTER, box(0.2, top + 0.4, s.L - 0.2, zl - 0.4), pl(self.SAL), 0.015)
            s.box(m, 0.0, s.L, zl - 0.2, zl, w, 0.16)
        prev, zp = ring(1.95), zl
        m.poly_flat(PLASTER, [tuple(p) for p in prev], zl - 0.02, False, w, 4.0)
        for R, z in ((1.75, zl + 0.75), (1.25, zl + 1.45), (0.55, zl + 2.0), (0.1, zl + 2.75)):
            q = ring(R)
            for i in range(8):
                j = (i + 1) % 8
                n = (prev[i] + prev[j]) / 2 - c
                m.face(rk.LOSE, (*prev[i], zp), (*prev[j], zp), (*q[j], z), (*q[i], z), (*(n / np.hypot(*n)), 0.8), self.ROOF, 1.8)
            prev, zp = q, z
        p = lambda x, z: d.F.W(c[0] + x, c[1], z)
        d.tube(METAL, [p(0, zp - 0.1), p(0, zp + 1.4)], 0.035, (52, 50, 50), 6)
        d.tube(METAL, [p(-0.3, zp + 1.0), p(0.3, zp + 1.0)], 0.03, (52, 50, 50), 6)
        for x, k in ((-0.65, 1.0), (0.65, 0.8)):
            for za, zb, ra in ((2.95, 2.65, 0.2), (2.65, 2.05, 0.33), (2.05, 1.75, 0.45), (1.75, 1.64, 0.52)):
                d.tube(METAL, [p(x, bell + 0.7 + zb * k), p(x, bell + 0.7 + za * k)], ra * k, (98, 84, 58), 10)
        d.tube(METAL, [p(-1.8, bell + 3.7), p(1.8, bell + 3.7)], 0.07, (76, 58, 44), 6)


class Ristorante(Casetta):
    """23: the inn at the entrance of the village: salmon plaster, wooden galleries, tables under parasols."""

    def more(self, m, d, A):
        self.named("ristorante", 4.2, 0.5, self.level(self.main) + 2.45)
        for u, v, c in ((63.0, 31.5, (196, 52, 48)), (66.5, 28.5, (232, 226, 210)), (68.5, 32.0, (196, 52, 48)), (71.5, 27.6, (232, 226, 210))):
            if any(Polygon(self.V.uv(*q["poly"])).buffer(1.6).contains(Point(u, v)) for q in SONOGNO.data()["case"].values()):
                continue
            z = self.g(u, v)
            sk.umbrella(d, u, v, z, 1.5, c)
            m.box(TAVOLE, u - 0.5, u + 0.5, v - 0.4, v + 0.4, z + 0.68, z + 0.74, (190, 164, 138), 2.0)


class Piazza:
    """The square: granite setts and the round of warm cobbles in its middle, laid on the road's own surface; the fountain.
    TOP: the height of the road's surface (stazioni_sotto.Top), given by the step."""
    F = SONOGNO.frame
    ZLO, ZHI = -9999.0, -9998.0                                   # it cuts nothing
    P = [(25.4, 36.6), (30.4, 35.6), (36.0, 41.0), (41.6, 46.2), (43.4, 45.2), (46.6, 40.4), (54.4, 28.6), (56.0, 24.8), (52.0, 20.4), (38.6, 23.8), (30.4, 26.8), (24.6, 30.8), (18.4, 31.0), (18.8, 35.0)]
    C = (35.6, 32.2)
    VASCA = (-1.6, 24.4)
    TOP = None

    def outline(self):
        return Polygon(self.P)

    def build(self, A, g):
        o = SONOGNO.origin

        def z(u, v):
            t = self.TOP(u + o[0], v + o[1]) if self.TOP else None
            return max(g(u + o[0], v + o[1]), t if t is not None else -9e9)
        houses = [Polygon(SONOGNO.uv(*q["poly"])).buffer(0.1) for q in SONOGNO.data()["case"].values()]
        area = Polygon(self.P)
        for h in houses:
            area = area.difference(h) if h.intersects(area) else area
        x0, y0, x1, y1 = area.bounds                              # only where the road's own surface lies over the ground
        free = [box(x, y, x + 0.5, y + 0.5) for x in np.arange(x0, x1, 0.5) for y in np.arange(y0, y1, 0.5)
                if (t := self.TOP(x + 0.25 + o[0], y + 0.25 + o[1]) if self.TOP else 1e9) is None or t < g(x + 0.25 + o[0], y + 0.25 + o[1]) + 0.01]
        area = area.difference(shapely.unary_union(free).buffer(0.6)) if free else area
        disc = Point(self.C).buffer(2.7)
        import faido_kit as fk
        fk.drape(self.d, area.difference(disc), z, (214, 213, 210), rk.CUBETTI, 0.035, 1.0)
        if disc.intersects(area):
            fk.drape(self.d, disc.intersection(area), z, (232, 204, 168), rk.CUBETTI, 0.035, 0.9)
        m, (u, v) = self.m, self.VASCA
        zf = z(u, v)
        for x0, x1, y0, y1, a, b in ((-1.2, 1.2, -0.5, 0.5, -0.3, 0.12), (-1.2, -1.06, -0.5, 0.5, 0.12, 0.62), (1.06, 1.2, -0.5, 0.5, 0.12, 0.62), (-1.2, 1.2, -0.5, -0.37, 0.12, 0.62), (-1.2, 1.2, 0.37, 0.5, 0.12, 0.62)):
            m.box(LASTRONE, u + x0, u + x1, v + y0, v + y1, zf + a, zf + b, (214, 210, 202), 2.0)
        m.poly_flat(METAL, [(u - 1.1, v - 0.4), (u + 1.1, v - 0.4), (u + 1.1, v + 0.4), (u - 1.1, v + 0.4)], zf + 0.52, True, (58, 76, 72))
        m.tube(LASTRONE, [m.F.W(u, v + 0.66, zf - 0.2), m.F.W(u, v + 0.66, zf + 1.6)], 0.17, (206, 202, 194), 8)
        m.box(LASTRONE, u - 0.26, u + 0.26, v + 0.4, v + 0.92, zf + 1.6, zf + 1.74, (206, 202, 194), 2.0)
        self.d.box(METAL, u - 0.03, u + 0.03, v + 0.2, v + 0.52, zf + 1.05, zf + 1.1, (70, 66, 60))


SPECIAL = {8: Chiesa, 23: Ristorante, 27: MuseoNuovo, 28: Museo, 42: Scala, 64: Forno, 222: Campanile}
CASE = [*rk.village(SONOGNO, Casetta, SPECIAL), Piazza]

__all__ = ["CASE", "SONOGNO", "Side"]
