"""The village of Corippo (step "corippo"): every house on its measured outline under its measured roof of slabs
(dati/corippo_case.json), walls after free photos (docs/corippo_sonogno_foto.md).

Seen from near on photos: the rows of TABLE with a remark there or a colour. ASSUMED: the look of the others (rustici_kit.Rustico.style),
which are given the walls of their neighbours: dry gneiss, a third of them under lime.
"""
import math

import airolo_kit as ak
import gottardo_kit as gk
import numpy as np
import rustici_kit as rk
import shapely
import stazioni_kit as sk
from rustici_kit import (CUT, LASTRONE, METAL, PLASTER, RASA, SASSO, SLAB, Rustico, box, pl, rect)
from shapely.geometry import LineString, Point, Polygon
from stazioni_kit import Side, arch

CORIPPO = ak.Paese((-2670.0, 27080.0), "corippo_case.json")
N, S, E, W = (0, 1), (0, -1), (1, 0), (-1, 0)
SW, SE, NW, NE = (-1, -1), (1, -1), (-1, 1), (1, 1)
BROWN, ROSSO = (118, 84, 60), (178, 36, 46)
RUST = (124, 96, 80)


def r(k, **o):
    return {"k": k, **o}


TABLE = {
    1: r("rasa", timp=True, chim=2, corn=True, gal=0, front=SE), 2: r("sasso", corn=True, gal=2, galf=0.6, front=SE), 3: r("sasso", corn=False, gal=0, chim=0),
    4: r("rasa", col=(255, 254, 250), corn=False, gal=2, chim=2, front=SE, galf=0.8), 5: r("sasso", corn=False, gal=0, chim=0), 6: r("sasso", corn=False, gal=0, chim=0, timp=True),
    7: r("sasso", corn=False, gal=0, chim=0), 8: r("sasso", corn=True, gal=0, front=SE, chim=0), 9: r("sasso", corn=True, gal=0, front=SE),
    10: r("rasa", corn=True, gal=0), 11: r("rasa", corn=True, gal=0), 12: r("rasa", corn=True, gal=2, front=NE), 13: r("rasa", corn=True, gal=0, chim=0),
    14: r("sasso", gal=0), 15: r("sasso", corn=True, gal=0, front=NW), 16: r("sasso", corn=False, shut=BROWN, gal=1), 17: r("sasso", corn=True, shut=BROWN, gal=1, front=E),
    18: r("rasa", corn=True, gal=0, front=E), 19: r("sasso", corn=False, gal=0, chim=0), 20: r("sasso", corn=False, gal=0), 23: r("sasso", corn=False, gal=0, front=W),
    28: r("sasso", corn=False, gal=0, front=W), 29: r("sasso", corn=False, gal=0, chim=0, tin=RUST), 35: r("intonaco", col=(226, 218, 200), shut=BROWN), 36: r("intonaco", col=(214, 206, 192)),
    37: r("sasso", corn=True, gal=0, front=SE, w=0.55, h=0.65), 39: r("sasso", corn=False, gal=0, chim=0, timp=False), 43: r("rasa", corn=True, gal=2, front=E, alti=True),
    44: r("sasso", gal=1, front=E, tin=RUST, corn=False), 45: r("sasso", corn=False, gal=0, chim=0), 47: r("rasa", corn=True, gal=0), 49: r("intonaco", col=(214, 168, 150), gal=1, shut=BROWN),
    53: r("rasa", corn=True, gal=0), 54: r("rasa", corn=False, gal=0, front=SE), 55: r("sasso", corn=True, gal=0, front=E), 56: r("sasso", corn=True, gal=1, front=NW, rail="pali"),
    57: r("sasso", corn=False, gal=0), 60: r("rasa", corn=False, gal=0), 61: r("rasa", corn=True, gal=1, front=NW, rail="assi"), 62: r("intonaco", col=(234, 231, 224), corn=True, gal=1, foot=0.0, shut=(70, 54, 46)),
    63: r("rasa", corn=True, gal=0, shut=ROSSO), 66: r("sasso", corn=False, gal=0, chim=0), 67: r("sasso", corn=False, gal=0, chim=0), 68: r("sasso", corn=False, gal=0, front=E),
    70: r("sasso", corn=False, gal=0, chim=2), 71: r("rasa", corn=False, gal=0, front=S), 72: r("intonaco", col=(228, 222, 210), corn=True, gal=1, front=S, shut=ROSSO, rail="assi", tin=RUST),
    73: r("intonaco", col=(232, 229, 220), corn=True, gal=1, foot=0.0, shut=(70, 54, 46), rail="assi"), 78: r("rasa", corn=True, gal=0, front=SE), 79: r("sasso", corn=False, gal=0, chim=0),
    80: r("sasso", corn=False, gal=0), 84: r("sasso", corn=False, gal=1, front=E, shut=BROWN), 88: r("sasso", corn=False, gal=0), 94: r("rasa", corn=False, gal=1, front=S, rail="assi", chim=0),
    102: r("sasso", corn=False, gal=0), 85: r("intonaco", tetto=580.0), 104: r("rasa", corn=True, gal=0, front=SE),
}
SMALL = 24.0                                                      # m2: below it a hut, no chimney, no gallery


class Casetta(Rustico):
    V, F = CORIPPO, CORIPPO.frame
    ZLO, ZHI = 470.0, 760.0
    TABLE = TABLE

    def style(self, rng):
        o = super().style(rng)
        p = CORIPPO.data()["case"][str(self.N)]["poly"]
        if Polygon(p).area < SMALL or self.N in (24, 25, 26, 27, 30, 31, 32, 33, 34, 40, 41, 81, 92, 93):     # huts and barns on the slope
            o.update(k="sasso", chim=int(rng.random() < 0.3 and Polygon(p).area > SMALL), gal=0, corn=False)
        return o

    def more(self, m, d, A):
        if self.N == 37:                                          # the trough at its foot, the notice on the wall
            s = self.main
            z = self.g(*s.uv(s.L * 0.3, 0.8)) + 0.3
            for a, b, o0, o1, h in ((0.5, 2.5, 0.05, 1.05, 0.0), ):
                s.box(m, a, b, z - 0.4, z + 0.16, SLAB, o1, o0, LASTRONE)
                for q in ((a, a + 0.12, o0, o1), (b - 0.12, b, o0, o1), (a, b, o0, o0 + 0.12), (a, b, o1 - 0.12, o1)):
                    s.box(m, q[0], q[1], z + 0.16, z + 0.62, (208, 204, 196), q[3], q[2], LASTRONE)
                m.poly_flat(METAL, [tuple(s.uv(x, y)) for x, y in ((a + 0.1, o0 + 0.1), (b - 0.1, o0 + 0.1), (b - 0.1, o1 - 0.1), (a + 0.1, o1 - 0.1))], z + 0.54, True, (58, 74, 70))
            s.box(m, 1.35, 1.65, z, z + 1.35, SLAB, 0.32, 0.04, LASTRONE)
            s.box(d, 1.46, 1.54, z + 1.0, z + 1.06, (70, 66, 60), 0.62, 0.3, METAL)
            s.fill(d, A, "avviso", box(s.L * 0.58, z + 1.35, s.L * 0.58 + 0.6, z + 2.1), 0.03)
        if self.N == 28:                                          # the shed roof of iron sheets before it
            self.lean_to(self.main)

    def lean_to(self, s, z=None, out=2.4):
        z = z or self.level(s) + 2.7
        a, b = 0.2, s.L - 0.2
        q = [(*s.uv(x, o), h) for x, o, h in ((a, out, z - 0.45), (b, out, z - 0.45), (b, 0.0, z), (a, 0.0, z))]
        for dz, up in ((0.0, 1), (-0.05, -1)):
            self.m.face(gk.SHEET, *((x, y, h + dz) for x, y, h in q), (0, 0, up), gk.hue(gk.SHEET, RUST), 4.0)
        for x in (a + 0.1, b - 0.1):
            p = s.uv(x, out - 0.15)
            self.m.box(METAL, p[0] - 0.07, p[0] + 0.07, p[1] - 0.07, p[1] + 0.07, self.g(*p) - 0.3, z - 0.45, (84, 66, 50))


class Albergo(Casetta):
    """99: the inn at the square, plaster, a terrace railing, its parody name on the wall."""

    def __init__(self):
        super().__init__()
        self.o.update(k="intonaco", col=(218, 210, 194), corn=False, gal=0, front=NE, chim=1, foot=0.0, w=0.7, h=0.95, shut=None)

    def openings(self, s, shape, main):
        if not main:
            return super().openings(s, shape, False)
        z = max(self.g(*s.uv(s.L * x, 0.6)) for x in (0.5, 0.8))
        ops = [{"g": rect(s.L * 0.8, z + 0.1, 1.5, 2.0), "cell": "r_ampia", "kind": "door"}]
        ops += [{"g": rect(s.L * x, z + 0.95, 0.55, 0.75), "cell": "r_fin_v", "kind": "win"} for x in (0.12, 0.32)]
        return [q for q in ops if shape.contains(q["g"])]

    def more(self, m, d, A):
        s = self.main
        z = self.level(s) + 2.35
        s.fill(d, A, "albergo", box(s.L * 0.2, z, s.L * 0.2 + 4.4, z + 0.6), 0.04, CUT)


class Patriziale(Casetta):
    """85: the cream house of the commune's burghers before the tower: an arched porch, grey painted corner stones."""
    CREAM = (238, 226, 184)

    def __init__(self):
        super().__init__()
        self.o.update(k="intonaco", col=self.CREAM, corn=False, gal=0, chim=0, front=SE, foot=0.0, shut=None)

    def openings(self, s, shape, main):
        self.porch = None
        if not main:
            return []
        z = self.g(*s.uv(s.L / 2, 0.5))
        self.porch = (arch(s.L * 0.48, z - 0.3, 2.3, 2.95), z)
        return [{"g": rect(s.L * 0.5, z + 3.75, 0.7, 1.05), "cell": "r_grata", "kind": "win", "corn": True, "ccol": (150, 152, 150)}]

    def wall(self, m, d, A, s, shape, ops, col, mat, zones=()):
        if not self.porch or s is not self.main:
            return super().wall(m, d, A, s, shape, ops, col, mat, zones)
        g, z = self.porch
        super().wall(m, d, A, s, shape.difference(g), ops, col, mat, zones)
        s.rims(m, PLASTER, box(*g.buffer(1).bounds).difference(g), pl((206, 196, 164)), -1.35, 0.0, holes_only=True)
        s.fill(m, A, "portico", g, -1.35)
        for i in range(12):                                       # the painted corner stones
            for a, b in ((0.0, 0.42 if i % 2 else 0.26), (s.L - (0.42 if i % 2 else 0.26), s.L)):
                q = box(a, z - 0.3 + i * 0.46, b, z + 0.12 + i * 0.46).intersection(shape)
                if q.area > 0.05:
                    s.panel(d, PLASTER, q, pl((158, 162, 164)), 0.012)
        s.fill(d, A, "patriziale", box(s.L / 2 - 0.75, z + 3.05, s.L / 2 + 0.75, z + 3.5), 0.015, CUT)


class Chiesa(Casetta):
    """0: Santa Maria del Carmine: rubble under lime, the front of worn ochre plaster under a pediment."""
    OCRA, PIETRA = (226, 184, 142), (228, 214, 194)

    def __init__(self):
        super().__init__()
        self.o.update(k="rasa", col=(255, 253, 247), corn=False, gal=0, chim=0, front=(-0.6, -0.8), timp=False)

    def openings(self, s, shape, main):
        if main:
            return []
        z, L = self.g(*s.uv(s.L / 2, 0.6)), s.L
        top = shape.bounds[3]
        out = []
        if L > 5 and s.n[0] > 0.3:                                # the side to the road: one window over the other
            out = [(rect(L * 0.5, z + 1.4, 0.75, 1.15), "r_grata"), (rect(L * 0.5, z + 4.3, 0.85, 1.25), "r_fin_v")]
        elif L > 9:
            out = [(rect(L * x, top - 2.2, 0.9, 1.2), "r_fin_v") for x in (0.25, 0.7)]
        elif L > 3.5:
            out = [(rect(L * 0.5, z + 1.5, 0.75, 1.1), "r_grata")]
            if top - z > 6.5:                                     # the lunette of the choir
                c = L * 0.5
                out.append((arch(c, z + 4.2, 1.5, 0.85, n=10), "r_grata"))
        return [{"g": g, "cell": c, "kind": "win", "corn": True} for g, c in out if shape.buffer(-0.15).contains(g)]

    def wall(self, m, d, A, s, shape, ops, col, mat, zones=()):
        if s is not self.main:
            return super().wall(m, d, A, s, shape, ops, col, mat, zones)
        L, c = s.L, s.L / 2
        z = max(self.g(*s.uv(x * L, 0.5)) for x in (0.3, 0.5, 0.7)) + 0.02
        ze = min(self.roof.near(s, 0.1), self.roof.near(s, L - 0.1))
        zr = shape.bounds[3]
        door = rect(c, z + 0.12, 1.35, 2.35)
        lob = shapely.unary_union([Point(c, z + 5.55).buffer(0.42), Point(c - 0.42, z + 5.2).buffer(0.32), Point(c + 0.42, z + 5.2).buffer(0.32), box(c - 0.74, z + 4.85, c + 0.74, z + 5.2)])
        eye = Point(c, min(ze + 0.45 * (zr - ze), zr - 1.0)).buffer(0.3)
        gk.wall(m, d, A, s, shape, [(door, "portale"), (lob, "r_fin_v"), (eye, "r_buco")], self.OCRA, PLASTER, reveal=0.3, inside=self.PIETRA)
        p = pl(self.PIETRA)
        plate = lambda g, o, o0=0.0, k=p: s.plate(m, g.intersection(shape), k, o0, o)
        for a, b, o in ((0.0, 0.62, 0.12), (0.16, 0.46, 0.2)):    # the pilasters
            for x0, x1 in ((a, b), (L - b, L - a)):
                plate(box(x0, z - 0.6, x1, ze - 0.55), o)
                plate(box(max(x0 - 0.04, 0), z - 0.6, min(x1 + 0.04, L), z + 0.75), o + 0.05)
                plate(box(max(x0 - 0.05, 0), ze - 0.72, min(x1 + 0.05, L), ze - 0.55), o + 0.06)
        for a, b, o in ((ze - 0.55, ze - 0.36, 0.14), (ze - 0.36, ze - 0.2, 0.2), (ze - 0.2, ze - 0.02, 0.32)):
            s.box(m, 0.0, L, a, b, p, o)
        rim = shape.exterior.coords
        top = LineString([q for q in rim if q[1] > ze - 0.35])
        s.plate(m, top.buffer(0.3).intersection(shape).difference(box(-1, 0, L + 1, ze)), p, 0.0, 0.16)
        plate(eye.buffer(0.12).difference(eye), 0.07)
        plate(lob.buffer(0.2).difference(lob).difference(box(0, 0, L, z + 4.85)), 0.09)
        st = (214, 208, 198)
        s.plate(m, box(c - 0.93, z, c + 0.93, z + 2.72).difference(rect(c, z - 1, 1.35, 3.47)), st, 0.0, 0.12, LASTRONE, 2.0)
        s.box(m, c - 1.1, c + 1.1, z + 2.72, z + 2.86, st, 0.24, 0.0, LASTRONE)
        s.box(m, c - 1.05, c + 1.05, z - 0.4, z + 0.12, st, 0.5, -0.28, LASTRONE)
        s.fill(d, A, "fresco", box(c - 0.55, z + 3.1, c + 0.55, z + 4.35), 0.02)
        s.plate(d, box(c - 0.65, z + 3.0, c + 0.65, z + 4.45).difference(box(c - 0.55, z + 3.1, c + 0.55, z + 4.35)), p, 0.0, 0.06)
        q = [(*s.uv(x, o), h) for x, o, h in ((c - 1.25, 0.7, z + 4.5), (c + 1.25, 0.7, z + 4.5), (c + 1.25, 0.0, z + 4.75), (c - 1.25, 0.0, z + 4.75))]
        for dz, up in ((0.0, 1), (-0.05, -1)):                    # the little roof over the painting
            m.face(LASTRONE, *((x, y, h + dz) for x, y, h in q), (0, 0, up), (150, 140, 130), 2.0)
        s.box(d, c - 1.25, c + 1.25, z + 4.42, z + 4.5, (84, 66, 50), 0.7, 0.62, METAL)
        s.fill(d, A, "avviso", box(c - 2.0, z + 1.2, c - 1.45, z + 1.95), 0.03)


class Campanile(Casetta):
    """52: the bell tower: rubble up to the clock, the belfry in salmon and white under a pyramid of slabs."""
    C = np.array(CORIPPO.uv((-2653.55, 27086.45))[0])
    HALF, TOP = 1.95, 588.55
    SALMON, BIANCO = (222, 160, 132), (234, 228, 216)

    def __init__(self):
        super().__init__()
        t = np.array([3.6, -2.8]) / math.hypot(3.6, 2.8)
        n = np.array([-t[1], t[0]])
        self.OLD = [*self.OLD, self.P]
        self.P = gk.ccw([self.C + self.HALF * (a * t + b * n) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))])

    def draw(self, m, d, A):
        P, top = self.P, self.TOP
        z0 = self.foot(P)
        bell, dial = top - 4.6, top - 7.0
        w, b = pl(self.BIANCO), pl(self.SALMON)
        for s in gk.sides(P):
            x, L = s.L / 2, s.L
            slits = [(rect(x + 0.4 * (-1) ** i, z, 0.4, 0.55), "r_buco") for i, z in enumerate(np.arange(574.5, dial - 1.0, 3.0))]
            gk.wall(m, d, A, s, box(0, z0, L, dial), slits, (252, 250, 244), RASA, reveal=0.3, inside=(170, 160, 146))
            for i, z in enumerate(np.arange(568.0, dial, 0.44)):  # larger stones at the corners
                e = 0.62 if i % 2 else 0.36
                for q in (box(0, z, e, z + 0.4), box(L - e, z, L, z + 0.4)):
                    s.panel(d, SASSO, q, (255, 252, 246), 0.015, 2.2)
            for k in np.arange(570.0, dial - 0.6, 1.9):           # the holes of the scaffolds
                for y in (0.75, L - 0.75):
                    s.box(d, y - 0.07, y + 0.07, k, k + 0.15, (52, 48, 44), 0.012, 0.0, METAL)
            hole = arch(x, bell + 0.55, 1.25, 2.75)
            gk.wall(m, d, A, s, box(0, dial, L, bell), [], self.SALMON, PLASTER)
            gk.wall(m, d, A, s, box(0, bell, L, top), [(hole, None)], self.SALMON, PLASTER, reveal=0.42, inside=self.BIANCO)
            for q, o in ((box(0, dial, 0.5, top), 0.05), (box(L - 0.5, dial, L, top), 0.05), (box(0, dial - 0.05, L, dial + 0.2), 0.12), (box(0, bell - 0.12, L, bell + 0.1), 0.12),
                         (box(0, top - 0.45, L, top - 0.22), 0.1), (box(0, top - 0.22, L, top), 0.24), (hole.buffer(0.16).difference(hole).difference(box(0, 0, 9, bell + 0.55)), 0.06)):
                s.plate(m, q, w, 0.0, o)
            s.plate(m, box(x - 0.95, dial + 0.32, x + 0.95, bell - 0.22), w, 0.0, 0.04)
            s.fill(d, A, "orologio", Point(x, (dial + bell) / 2 + 0.05).buffer(0.86), 0.06, CUT)
        m.poly_flat(PLASTER, [tuple(p) for p in P], bell + 0.5, True, pl((150, 144, 134)), 4.0)
        m.poly_flat(PLASTER, [tuple(p) for p in P], top - 0.35, False, pl((150, 144, 134)), 4.0)
        R = rk.Lose(ak.from_roof(gk.eaves(P, top, 0.92, over=0.0), 0.0).T, 0.4)
        R.build(m, rk.LOSE, self.ROOF, trim=(92, 88, 80), soffit=(150, 142, 128), th=0.14)
        R.slabs(m, self.rng, SLAB)
        c = self.C
        zt = float(R.T[..., 2].max())
        p = lambda x, y, z: d.F.W(c[0] + x, c[1] + y, z)
        d.tube(METAL, [p(0, 0, zt - 0.2), p(0, 0, zt + 1.5)], 0.035, (52, 50, 50), 6)
        d.tube(METAL, [p(-0.3, 0, zt + 1.05), p(0.3, 0, zt + 1.05)], 0.03, (52, 50, 50), 6)
        for x, k in ((-0.55, 1.0), (0.55, 0.8)):                  # two bells
            for za, zb, ra in ((2.45, 2.2, 0.18), (2.2, 1.7, 0.29), (1.7, 1.45, 0.39), (1.45, 1.36, 0.45)):
                d.tube(METAL, [p(x, 0, bell + 0.5 + zb * k), p(x, 0, bell + 0.5 + za * k)], ra * k, (98, 84, 58), 10)
        d.tube(METAL, [p(-1.6, 0, bell + 3.0), p(1.6, 0, bell + 3.0)], 0.07, (76, 58, 44), 6)


SPECIAL = {0: Chiesa, 52: Campanile, 85: Patriziale, 99: Albergo}
CASE = rk.village(CORIPPO, Casetta, SPECIAL)

__all__ = ["CASE", "CORIPPO", "N", "S", "Side", "sk"]
