"""The houses of the centre of Biasca (step "biasca"): Piazza Centrale, Via Lucomagno, Piazzetta Pellanda, Vecchio Borgo, each on
its measured outline and under its measured roof (dati/biasca_case.json). What the photos show (docs/biasca_foto.md) is a row of
TABLE, in the way of airolo_paese.py; the town hall, the Pretorio, Casa Pellanda, the bank, the pharmacy, the round shop and the
old barns are classes of their own. Houses without a photo stay as the level has them, but for the row 28-36 of Via Lucomagno,
which stands in one line with its neighbours. Every shop's name is a parody (michi: all company names).
"""
import airolo_paese as ap
import cadenazzo_kit as cz
import gottardo_kit as gk
import numpy as np
import shapely
from airolo_kit import METAL, PIODE, SLATE, STONE, TILES, box, rect
from airolo_paese import IRON
from biasca_kit import BIASCA, CORSI
from gottardo_kit import RUBBLE, SMOOTH, hue
from shapely.geometry import Polygon
from stazioni_kit import CUT, PLASTER, Side, arch, pl

# the streets run 8 to 15 degrees off the compass
W, E, S, N = (-1, -0.2), (1, 0.2), (0.2, -1), (-0.2, 1)
GREY, GREEN, BROWN, WHITE, DARK = (176, 180, 180), (66, 96, 72), (92, 62, 46), (232, 230, 222), (62, 68, 72)
GRAN = (152, 148, 142)

# number of the house in biasca_case.json: (wall, shutters or None, where its front looks, ground floor from left to right, the rest)
TABLE = {
    # Piazza Centrale and round it
    656: ((236, 234, 226), GREY, W, "v p v", dict(base=(3.1, (92, 96, 100)), sign=[("zurigo", 3.4, 0.8, 0.5, 5.4)], balc=[(0, 0.7, 0.98, "rail"), (1, 0.7, 0.98, "rail")],
                                                  also=[(S, "V V")])),
    657: ((236, 234, 226), GREY, N, "w d w w", {}),
    469: ((208, 200, 84), None, W, "V p v", dict(win=(2.0, 1.25), base=(2.9, (70, 66, 62)), sign=[("kebab", 5.0, 0.6, 0.5, 2.75)])),
    468: ((222, 122, 66), WHITE, W, "p w", {}),
    600: ((226, 138, 104), GREEN, (0.5, 0.86), "D d w", dict(over=0.6, frame=(214, 208, 196), base=(0.7, (150, 146, 140)), balc=[(0, 0.36, 0.64, "rail"), (0, 0.05, 0.95, "rail", (0.88, -0.47))])),
    341: ((206, 168, 138), None, E, "V V p V V", dict(cells=("fin_g",), win=(2.0, 1.4), over=0.15, base=(3.3, (34, 34, 36)), sign=[("gambirinus", 5.6, 0.75, 0.5, 2.85)],
                                                       balc=[(i, 0.03, 0.97, "cemento") for i in range(3)], also=[((0.8, -0.5), "V")])),
    568: ((172, 160, 140), None, (-0.8, -0.5), "G d w", dict(base=(0.8, (140, 132, 118)))),
    569: ((234, 214, 190), BROWN, N, "v w d w v", dict(base=(3.0, (232, 230, 224)), balc=[(i, a, b, "ocra") for i in (0, 1) for a, b in ((0.02, 0.24), (0.76, 0.98))])),
    467: ((232, 116, 48), GREY, W, "V p V V V", dict(base=(3.1, (146, 148, 150)), awn=[((150, 184, 206), 0.02, 0.4)], hang="valiante", also=[(N, "V V")], sign=[("natura", 3.0, 0.5, 0.75, 2.85)])),
    566: ((186, 188, 192), None, W, "p v v v", dict(cells=("fin_g",), win=(1.25, 1.4), base=(3.1, (92, 96, 104)), balc=[(1, 0.4, 0.7, "rail")])),
    470: ((224, 172, 78), BROWN, S, "v p", dict(base=(0.6, STONE), balc=[(1, 0.2, 0.8, "rail", E)])),
    477: ((236, 190, 144), (124, 168, 118), (-0.9, -0.5), "w w p w g", dict(base=(0.7, STONE))),
    471: ((230, 206, 152), None, (-0.9, -0.4), "w d w", {}),
    345: ((234, 200, 190), (214, 190, 140), N, "a v", dict(balc=[(1, 0.1, 0.9, "rail")])),
    # Via Lucomagno, the west side from the square to the north
    649: ((224, 190, 172), BROWN, S, "v v p v", dict(base=(3.0, (206, 198, 184)), also=[(E, "v v")])),
    650: ((218, 206, 186), BROWN, E, "v p v", dict(base=(0.8, STONE))),
    73: ((196, 188, 174), (110, 100, 88), E, "V p V V V", dict(rust=(3.4, 0.55, (120, 114, 106)), hang="bellotto", frame=(222, 216, 202))),
    280: ((214, 202, 178), GREEN, E, "w d w w", dict(base=(0.9, STONE))),
    674: ((222, 218, 226), None, E, "V p V", dict(cells=("fin_g",), win=(1.6, 1.5), base=(3.0, (170, 168, 172)))),
    112: ((222, 218, 226), None, E, "V V p V", dict(cells=("fin_g",), win=(1.6, 1.5), base=(3.0, (170, 168, 172)), balc=[(i, 0.35, 0.65, "rail") for i in range(4)])),
    284: ((232, 228, 212), WHITE, E, "v p v", dict(base=(3.0, (232, 218, 168)), balc=[(i, 0.2, 0.8, "rosso", S) for i in range(3)])),
    878: ((226, 214, 190), BROWN, E, "w d w", dict(base=(0.8, STONE))),
    # the east side
    661: ((160, 156, 166), (52, 54, 58), W, "v v p v v", dict(rust=(3.7, 0.5, (96, 96, 104)), base=(3.7, (116, 116, 124)), frame=(204, 198, 186), also=[(S, "v p v")], balc=[(0, 0.4, 0.6, "rail")])),
    662: ((222, 166, 62), DARK, W, "V", dict(base=(3.1, (112, 110, 106)), hang="indiano", balc=[(0, 0.1, 0.9, "rail"), (1, 0.1, 0.9, "rail")])),
    663: ((222, 166, 62), DARK, W, "V", dict(base=(3.1, (112, 110, 106)))),
    664: ((190, 96, 72), (186, 180, 172), W, "v p v p v", dict(base=(3.0, (172, 162, 146)), frame=(214, 200, 180), balc=[(1, 0.4, 0.62, "rail"), (0, 0.4, 0.62, "rail")])),
    665: ((224, 158, 162), GREY, W, "V p V V", dict(base=(3.0, (214, 150, 146)), balc=[(1, 0.1, 0.35, "rail")])),
    474: ((230, 196, 120), GREY, W, "v p V", dict(base=(0.8, STONE), balc=[(1, 0.4, 0.7, "rail")])),
    672: ((232, 220, 182), BROWN, W, "v", {}),
    673: ((232, 220, 182), BROWN, S, "w d", {}),
    671: ((234, 216, 170), BROWN, N, "V p v", dict(base=(3.0, (196, 166, 120)), sign=[("cicala", 3.6, 0.6, 0.5, 2.75)], balc=[(i, a, b, "rail") for i in range(3) for a, b in ((0.04, 0.4), (0.6, 0.96))],
                                                   also=[(W, "V V")])),
    733: ((222, 174, 84), (172, 92, 64), W, "V a", dict(over=0.6, base=(1.0, (206, 172, 142)), sign=[("macelleria", 3.0, 0.75, 0.24, 2.7)], awn=[((226, 214, 190), 0.02, 0.5)],
                                                         balc=[(1, 0.55, 0.98, "rail")], also=[(W, "V")])),
    734: ((158, 42, 56), (188, 190, 190), W, "v p", dict(over=0.7, balc=[(i, 0.06, 0.94, "rail") for i in range(3)], hang="bisca", awn=[((70, 66, 66), 0.05, 0.95)])),
    432: ((128, 164, 208), None, W, "w d w d", dict(frame=(214, 212, 206), base=(0.8, (170, 172, 176)), win=(0.85, 1.6), balc=[(1, 0.04, 0.32, "rail")], cornice=(206, 214, 222))),
    727: ((234, 200, 126), DARK, W, "v d", dict(over=0.7, base=(0.9, (166, 164, 160)), awn=[((236, 232, 220), 0.05, 0.6)], also=[(N, "d")])),
    728: ((224, 216, 150), WHITE, W, "w", dict(balc=[(0, 0.1, 0.9, "rail"), (1, 0.1, 0.9, "rail")])),
    729: ((220, 206, 186), GREEN, W, "d w", {}),
    730: ((212, 176, 148), BROWN, W, "w d", dict(base=(0.8, STONE))),
    731: ((228, 224, 212), GREY, W, "v p", {}),
    732: ((206, 192, 170), GREEN, W, "w d", dict(base=(0.8, STONE))),
    413: ((226, 206, 172), BROWN, W, "V p V V", dict(base=(3.0, (196, 186, 168)))),
    711: ((142, 40, 46), None, W, "V p V", dict(over=0.5, sign=[("snack", 3.4, 0.55, 0.5, 2.5)], roof=(PLASTER, (222, 222, 218)), also=[(S, "V V")])),
    101: ((214, 124, 92), BROWN, E, "v v p v v", dict(over=0.9, base=(3.2, (176, 174, 170)), balc=[(2, 0.4, 0.6, "rail"), (1, 0.4, 0.6, "rail"), (1, 0.2, 0.9, "rail", S)])),
    871: ((214, 124, 92), BROWN, E, "v v", dict(over=0.9, base=(3.2, (176, 174, 170)))),
    # Vecchio Borgo and Via Canton Zoc
    416: ((222, 184, 140), (112, 136, 92), N, "w d w d w", dict(over=0.6, base=(0.7, (156, 140, 122)), sign=[("trattoria", 3.4, 0.5, 0.35, 3.0)])),
    534: ((234, 172, 150), (214, 216, 212), S, "a a w", dict(base=(0.7, STONE), balc=[(0, 0.34, 0.66, "rail")], sign=[("papi", 1.9, 0.5, 0.78, 2.7)])),
    917: ((236, 220, 170), GREEN, S, "w w d", dict(over=0.9, base=(0.7, STONE), balc=[(0, 0.05, 0.95, "rail", E), (0, 0.05, 0.95, "rail")])),
}
ROOFS = {**dict.fromkeys((600, 732), (PIODE, (128, 122, 114))),
         **dict.fromkeys((101, 871, 654, 656, 566, 467, 477, 472, 413, 416, 534, 917, 733, 734, 432, 727, 671, 661, 650, 649, 73, 280, 112, 674), (SLATE, (122, 106, 96)))}


class House(ap.House):
    """A row of the table; more options than in Airolo: also [(direction, ground floor)] shops on another side, rust (height, step,
    colour): the grooves of a ground floor, balconies of other colours, cells: the windows' pictures."""
    V, F = BIASCA, BIASCA.frame
    ZLO, ZHI = 270.0, 400.0
    TABLE, BLOCKS, MORE_OLD, ROOFS = TABLE, {}, {}, ROOFS

    def __init__(self):
        super().__init__()
        self.done = set()

    def prop_outline(self):
        return super().outline()

    def outline(self):
        """What stands out of the old walls goes too (balconies with flowers), but nothing of a neighbour that stays."""
        case = BIASCA.data()["case"]
        o = super().outline().union(Polygon(self.P).buffer(1.9))
        return o.difference(shapely.unary_union([Polygon(BIASCA.uv(*q["poly"])).buffer(0.12) for n, q in case.items() if int(n) != self.N and int(n) not in BIASCA.made]))

    def side(self, m, d, A, s, shape, main, mat, look):
        code = None if main else next((c for v, c in self.o.get("also", ()) if look(s, v) > 0.8 and s.L > 3.0 and v not in self.done), None)
        if code is None:
            return super().side(m, d, A, s, shape, main, mat, look)
        keep, g, o = self.ground, self.gmax, self.o
        self.done.add(next(v for v, c in o["also"] if look(s, v) > 0.8 and v not in self.done))
        self.ground, self.gmax = code, max(self.g(*s.uv(x, 0.5)) for x in np.linspace(0.3, s.L - 0.3, 5))
        self.o = {k: v for k, v in o.items() if k not in ("sign", "awn", "hang", "slab", "balc")} | dict(balc=[b for b in o.get("balc", ()) if len(b) == 5])
        try:
            super().side(m, d, A, s, shape, True, mat, look)
        finally:
            self.ground, self.gmax, self.o = keep, g, o

    def balcony(self, m, d, A, s, b, z):
        c = {"cemento": (168, 164, 154), "ocra": (206, 160, 96), "rosso": (150, 48, 56)}.get(b[3])
        if c is None:
            return super().balcony(m, d, A, s, b, z)
        if z > self.g(*s.uv((b[1] + b[2]) / 2 * s.L, 1.0)) + 2.3:
            cz.balcony(m, d, A, s, b[1] * s.L, b[2] * s.L, z, 1.05, 0.9, slab=(196, 192, 184), panel=c, rail=False)

    def extra(self, m, d, A, s, shape, ops, main):
        r = self.o.get("rust")
        if r and self.free(s):
            grooves(d, s, shape, ops, max(self.g(*s.uv(x, 0.5)) for x in (0.3, s.L / 2, s.L - 0.3)), *r)


def grooves(d, s, shape, ops, z, h, step, col, o=0.04):
    """The dark horizontal joints of a rustic ground floor."""
    holes = shapely.unary_union([g.buffer(0.14) for g, _ in ops]) if ops else Polygon()
    for q in np.arange(z + 0.5, z + h, step):
        s.panel(d, PLASTER, box(0, q, s.L, q + 0.05).intersection(shape).difference(holes), pl(col), o)


class Palazzo(House):
    """A house drawn side by side by its own rules: openings(s, g, main) -> [(outline, cell)], dress(...) for the rest."""
    WALL, FRONT, MAT = (220, 216, 206), W, PLASTER
    SHUT, FRAME, OPT = None, None, {}
    ROOF = None

    def __init__(self):
        self.TABLE = {self.N: (self.WALL, self.SHUT, self.FRONT, "", dict(self.OPT))}
        super().__init__()

    def side(self, m, d, A, s, shape, main, mat, look):
        g = max(self.g(*s.uv(x, 0.5)) for x in (0.3, s.L / 2, s.L - 0.3))
        self.main, self.look = main, look
        ops = []
        for q, c in self.openings(s, g, main):
            p = s.uv(q.centroid.x, 0.4)
            if shape.buffer(-0.02).contains(q) and self.over(p) < q.bounds[1] and self.free_up(s, q):
                ops.append((q, c))
        gk.wall(m, d, A, s, shape, ops, self.wall, self.MAT, reveal=0.22, frame=self.FRAME)
        if self.SHUT:
            self.shutters(d, A, s, [q for q, c in ops if c in self.SHUTTERED], self.FRAME[1] if self.FRAME else 0.0)
        self.dress(m, d, A, s, shape, ops, g, main)

    SHUTTERED = ("fin", "fin_t", "portafin")

    def free_up(self, s, q):
        return self.free(s, q.centroid.x) or self.over(s.uv(q.centroid.x, 0.4)) > -1e8

    def dress(self, m, d, A, s, shape, ops, g, main):
        pass

    def flags(self, d, A, s, x, z, cells, dx=1.1):
        for i, cell in enumerate(cells):
            q = x + (i - (len(cells) - 1) / 2) * dx
            a, b = s.uv(q, 0.9), s.uv(q, 1.9)
            d.tube(METAL, [d.F.W(*a, z), d.F.W(*b, z + 2.2)], 0.025, (226, 228, 230), 6)
            t = Side(s.uv(q, 1.0), s.uv(q, 1.85))
            for k, r in ((0, t), (1, Side(t.b, t.a))):
                r.fill(d, A, cell, box(0, z + 0.4, 0.85, z + 1.5), 0.01 * k)

    def steps(self, m, s, x, w, z, g, n=3):
        for i in range(n):
            q = z - (z - g) * i / n
            s.box(m, x - w / 2 - 0.3 * i, x + w / 2 + 0.3 * i, g - 0.3, q, hue(SMOOTH, GRAN), 0.35 + 0.32 * i, 0.0, SMOOTH)


def bays(L, n, margin=0.0):
    return [margin + (i + 0.5) * (L - 2 * margin) / n for i in range(n)]


def band(d, s, z, h, col, out, x0=0.0, x1=None):
    s.box(d, x0, s.L if x1 is None else x1, z, z + h, pl(col), out)


class Municipio(Palazzo):
    """The town hall, Via Lucomagno 14 (1855): nine windows in three groups, the arch under the balcony, three flags."""
    N, WALL, FRONT = 433, (224, 220, 212), W
    SHUT, FRAME = (164, 200, 210), ((206, 202, 192), 0.12, PLASTER)
    OPT = dict(roof=(PIODE, (116, 112, 106)), over=0.55, cornice=(206, 200, 188))

    def openings(self, s, g, main):
        n = 9 if main else max(1, int(s.L / 3.7))
        X = bays(s.L, n, 0.5 if s.L > 6 else 0.0)
        if s.L < 3.0:
            return []
        mid = X[4] if main else None
        out = [(rect(x, g + 1.55, 1.25, 2.05), "fin_g") for x in X if x != mid]
        out += [(rect(x, g + 5.35, 1.15, 1.95), "fin") if x != mid else (rect(x, g + 4.62, 1.2, 2.68), "portafin") for x in X]
        out += [(rect(x, g + 9.05, 1.15, 1.75), "fin") for x in X]
        return out + ([(arch(mid, g + 0.5, 2.5, 3.5), "arco_m")] if main else [])

    def dress(self, m, d, A, s, shape, ops, g, main):
        if s.L < 3.0 or not self.free(s):
            return
        grooves(d, s, shape, ops, g + 0.45, 3.6, 0.42, (184, 180, 172), 0.012)
        for z, h in ((g + 4.3, 0.2), (g + 8.2, 0.16)):
            if shape.contains(box(0.3, z, s.L - 0.3, z + h + 0.3)):
                band(d, s, z, h, (232, 228, 220), 0.1)
        self.base(d, s, shape, ops, 0.6, (150, 140, 134))
        top = shape.bounds[3] - 0.6
        for a in [0.0, s.L - 0.7] + ([s.L * 3 / 9 + 0.15, s.L * 6 / 9 - 0.85] if main else []):
            for i, z in enumerate(np.arange(g + 0.6, top, 0.5)):
                w = 0.7 if i % 2 else 0.5
                s.box(d, a + (0.0 if a < s.L / 2 else 0.7 - w), a + (w if a < s.L / 2 else 0.7), z + 0.02, z + 0.46, pl((214, 210, 200)), 0.05)
        if main:
            x, z = s.L / 2, g + 0.5
            s.archivolt(d, x, z, 2.5, 3.5, hue(SMOOTH, GRAN), 0.28, 0.1)
            for q in (-1, 1):
                s.box(m, x + q * 1.75 - 0.32, x + q * 1.75 + 0.32, g, g + 3.75, hue(SMOOTH, GRAN), 0.28, 0.0, SMOOTH)
            self.steps(m, s, x, 3.4, z, g - 0.02)
            cz.balcony(m, d, A, s, x - 2.2, x + 2.2, g + 4.5, 1.2, 1.0, slab=GRAN, panel=IRON, rail=True)
            cz.flat_sign(m, d, A, s, x, z + 2.35, 1.9, 0.27, "comunale", -0.04)
            self.flags(d, A, s, x, g + 5.0, ("bandiera_ti", "bandiera_ch", "bandiera_bi"), 2.0)


class Pretorio(Palazzo):
    """The Pretorio, Via Lucomagno 19 (1907): brick red, rustic ground floor, painted white frames and bands, a panel with its name."""
    N, WALL, FRONT = 116, (206, 116, 82), E
    SHUT, FRAME = (238, 236, 230), ((230, 226, 216), 0.16, PLASTER)
    OPT = dict(roof=(TILES, (170, 100, 72)), over=0.8, cornice=(226, 220, 208))

    def openings(self, s, g, main):
        n = 5 if s.L > 15 else 1 if s.L < 6 else 4
        if s.L < 3.0:
            return []
        X = bays(s.L, n, 0.7 if n > 1 else 0.0)
        mid = X[2] if main else None
        out = [(rect(x, g + 1.75, 1.1, 2.15), "persiana") for x in X if x != mid]
        out += [(rect(x, g + 5.75, 1.15, 2.05), "fin") if x != mid else (rect(x, g + 5.05, 1.3, 2.75), "portafin") for x in X]
        out += [(rect(x, g + 9.7, 1.05, 1.75), "fin_t" if i % 2 else "fin") for i, x in enumerate(X)]
        return out + ([(rect(mid, g + 0.9, 1.6, 2.9), "porta_n")] if main else [])

    def dress(self, m, d, A, s, shape, ops, g, main):
        if s.L < 3.0:
            return
        white, holes = (230, 226, 214), shapely.unary_union([q.buffer(0.17, join_style="mitre") for q, _ in ops])
        grooves(d, s, shape, ops, g + 0.6, 3.6, 0.44, (146, 74, 50), 0.012)
        self.base(d, s, shape, ops, 0.75, (188, 108, 88))
        s.plate(d, box(0, g + 4.55, s.L, g + 5.6).difference(holes), pl(white), 0.0, 0.05)
        band(d, s, g + 4.42, 0.14, (214, 208, 196), 0.12)
        s.plate(d, box(0, shape.bounds[3] - 1.05, s.L, shape.bounds[3]).intersection(shape).difference(holes), pl(white), 0.0, 0.05)
        for q, c in ops:
            x0, z0, x1, z1 = q.bounds
            x = (x0 + x1) / 2
            if c == "fin" and z0 < g + 7:
                s.panel(d, PLASTER, box(x - 0.55, g + 4.8, x + 0.55, g + 5.35), pl((226, 194, 112)), 0.06)
                s.plate(d, box(x0 - 0.16, z1 + 0.16, x1 + 0.16, z1 + 0.75), pl(white), 0.0, 0.06)
                s.box(d, x0 - 0.45, x1 + 0.45, z1 + 0.75, z1 + 0.92, pl(white), 0.22)
            elif c == "portafin":
                s.plate(d, Polygon([(x - 1.15, z1 + 0.35), (x + 1.15, z1 + 0.35), (x, z1 + 1.3)]), pl(white), 0.0, 0.14)
                s.box(d, x - 1.2, x + 1.2, z1 + 0.2, z1 + 0.37, pl(white), 0.22)
        if main:
            x = s.L / 2
            s.frame(d, x, g + 0.9, 1.6, 2.9, hue(SMOOTH, GRAN), 0.3, 0.14, sill=False)
            self.steps(m, s, x, 2.6, g + 0.9, g, 5)
            cz.balcony(m, d, A, s, x - 1.75, x + 1.75, g + 4.95, 1.1, 1.0, slab=GRAN, panel=IRON, rail=True)
            self.flags(d, A, s, x, g + 5.4, ("bandiera_ti", "bandiera_ch"), 2.9)
            z = self.roof.near(s, x) + 0.05                       # the panel with the name over the eaves
            o = -0.35
            k = Side(s.uv(x - 1.9, o), s.uv(x + 1.9, o))
            sh = Polygon([(0, z - 0.9), (3.8, z - 0.9), (3.8, z + 1.15), (3.3, z + 1.3), (1.9, z + 1.6), (0.5, z + 1.3), (0, z + 1.15)])
            k.plate(m, sh, pl(self.wall), -0.5, 0.0)
            k.panel(m, PLASTER, sh, pl(self.wall), 0.0)
            Side(k.b - k.n * 0.5, k.a - k.n * 0.5).panel(m, PLASTER, shapely.affinity.scale(sh, -1, 1, origin=(1.9, 0)), pl(self.wall))
            k.box(d, -0.12, 3.92, z + 1.12, z + 1.28, pl(white), 0.1, -0.6)
            cz.flat_sign(m, d, A, k, 1.9, z + 0.5, 2.9, 0.52, "pretorio", 0.03)


class Pellanda(Palazzo):
    """Casa Cavalier Pellanda (1586): seven windows without shutters in granite frames, the arched portal, the deep timber eaves."""
    N, WALL, FRONT = 473, (212, 210, 208), (0.4, -0.9)
    FRAME = ((150, 146, 142), 0.16, SMOOTH)
    OPT = dict(roof=(PIODE, (118, 112, 104)), over=1.15)

    def openings(self, s, g, main):
        if s.L < 3.5:
            return []
        X = bays(s.L, 7, 0.4) if main else bays(s.L, max(1, int(s.L / 3.0)), 0.3)
        out = [(rect(x, g + 1.35, 0.85, 1.15), "fin_br") for i, x in enumerate(X) if not (main and i == 2)]
        out += [(rect(x, g + 4.35, 1.0, 1.5), "fin_br") for x in X] + [(rect(x, g + 7.6, 0.72, 0.95), "fin_br") for x in X]
        return out + ([(arch(X[2], g + 0.08, 1.75, 2.9), "porta_n")] if main else [])

    def dress(self, m, d, A, s, shape, ops, g, main):
        for z in (g + 3.7, g + 7.05):
            if shape.contains(box(0.1, z, s.L - 0.1, z + 0.5)):
                s.box(d, 0, s.L, z, z + 0.14, hue(SMOOTH, (142, 138, 134)), 0.1, 0.0, SMOOTH)
        k = 0.0 if s.L < 3 else (self.roof.near(s, s.L / 2) - (self.roof.z(s.uv(s.L / 2, -1.0)) or 0.0))
        if -1.5 < k < -0.05 and self.free(s):                     # the rafters under the eaves
            for x in np.arange(0.3, s.L - 0.1, 0.85):
                z = self.roof.near(s, x)
                d.tube("mp_kit_bark", [d.F.W(*s.uv(x, 0.0), z - 0.3), d.F.W(*s.uv(x, 1.1), z - 0.3 + 1.1 * k)], 0.08, (92, 70, 54), 4)
        if main:                                                  # the survey's roof ends at this wall without a rim: the eaves by hand
            z0 = self.roof.near(s, s.L / 2)
            a, b, c, e = s.uv(-0.3, -0.05), s.uv(s.L + 0.3, -0.05), s.uv(s.L + 0.3, 1.2), s.uv(-0.3, 1.2)
            z1, n = z0 + 1.2 * k, (-k * s.n[0], -k * s.n[1], 1.0)
            m.face(PIODE, (*a, z0), (*b, z0), (*c, z1), (*e, z1), n, hue(PIODE, (118, 112, 104)), 3.0)
            m.face(PLASTER, (*a, z0 - 0.16), (*b, z0 - 0.16), (*c, z1 - 0.16), (*e, z1 - 0.16), tuple(-q for q in n), pl((112, 92, 74)), 4.0)
            m.face(PLASTER, (*e, z1 - 0.16), (*c, z1 - 0.16), (*c, z1), (*e, z1), (*s.n, 0), pl((92, 74, 60)), 4.0)
            x = bays(s.L, 7, 0.4)[2]
            sh = box(x - 1.45, g, x + 1.45, g + 3.45).difference(arch(x, g + 0.08, 1.75, 2.9)).difference(box(x - 0.875, g - 1, x + 0.875, g + 0.1))
            s.plate(d, sh, hue(SMOOTH, (150, 146, 142)), 0.0, 0.16, SMOOTH, 2.0)
            s.box(m, x - 1.75, x + 1.75, g + 3.45, g + 3.65, hue(SMOOTH, (142, 138, 134)), 0.42, 0.0, SMOOTH)
            s.box(d, x - 0.28, x + 0.28, g + 6.1, g + 6.95, hue(SMOOTH, (196, 184, 156)), 0.12, 0.0, SMOOTH)      # the coat of arms
            for q in (x + 1.25 + 0.4, x + 1.25 + 7.4):
                s.panel(d, METAL, box(q, g + 0.15, q + 1.1, g + 0.5), (40, 38, 38), 0.012)


class Banca(Palazzo):
    """The bank at the corner of Via Pini: cream panels in a grid of red granite, a strip of glass at the corner."""
    N, WALL, FRONT = 487, (232, 212, 178), S
    RED = (112, 48, 44)
    OPT = dict(roof=(TILES, (150, 96, 76)), over=0.5, cornice=(112, 48, 44))

    def grid(self, s):
        glass = 2.2 if s.L > 20 else 0.0
        n = 6 if s.L > 20 else 3
        return [(i + 0.5) * (s.L - glass) / n for i in range(n)], (s.L - glass) / n, glass

    def openings(self, s, g, main):
        X, p, glass = self.grid(s)
        h = (self.eaves - g - 0.6) / 4
        out = [(rect(x, g + i * h + 1.15, 1.5, 1.45), "fin_g") for x in X for i in (1, 2, 3)]
        out += [(rect(x, g + 1.0, 1.35, 2.1), "vetrina") for i, x in enumerate(X) if not (main and i == 2)]
        if main:
            out.append((rect(X[2], g + 0.35, 1.7, 2.7), "porta_v"))
        return out + ([(box(s.L - glass + 0.2, g + 1.0, s.L - 0.35, self.eaves - 3.2), "vetro")] if glass else [])

    def dress(self, m, d, A, s, shape, ops, g, main):
        X, p, glass = self.grid(s)
        h = (self.eaves - g - 0.6) / 4
        c, w = pl(self.RED), 0.75
        bars = [box(x - p / 2 - w / 2, g, x - p / 2 + w / 2, self.eaves) for x in X] + [box(s.L - glass - w / 2, g, s.L - glass + w / 2, self.eaves)]
        bars += [box(0, g + i * h - 0.05, s.L, g + i * h + 0.5) for i in (1, 2, 3)] + [box(0, self.eaves - 0.75, s.L, self.eaves)]
        q = shapely.unary_union(bars).intersection(shape).difference(shapely.unary_union([o for o, _ in ops]))
        s.plate(d, q, c, 0.0, 0.05)
        self.base(d, s, shape, ops, 0.8, (186, 184, 180))
        if glass:
            for z in np.arange(self.eaves - 3.0, self.eaves - 0.9, 0.4):
                s.box(d, s.L - glass + 0.3, s.L - 0.2, z, z + 0.22, c, 0.14)
        if main:
            x = X[2]
            s.frame(d, x, g + 0.35, 1.7, 2.7, hue(METAL, (150, 126, 104)), 0.4, 0.14, sill=False)
            self.steps(m, s, x, 2.6, g + 0.35, g, 2)
            cz.flat_sign(m, d, A, s, x, g + h + 0.02, 4.0, 0.52, "statto", 0.1)


class Farmacia(Palazzo):
    """The pharmacy on the square: shops behind dark pillars, a band of windows with brown blinds, the long balcony."""
    N, WALL, FRONT = 654, (238, 212, 184), W
    OPT = dict(roof=(SLATE, (114, 102, 94)), over=0.9)
    MORE_OLD = {}

    def street_side(self, s):
        return (self.look(s, W) > 0.8 or self.look(s, S) > 0.8) and s.L > 3

    def openings(self, s, g, main):
        if s.L < 2.5:
            return []
        n = max(1, round(s.L / 2.6))
        X = bays(s.L, n)
        if self.street_side(s):
            out = [(box(x - s.L / n / 2 + 0.28, g + 0.15, x + s.L / n / 2 - 0.28, g + 2.9), "vetrina_l" if not (main and i == 1) else "porta_v") for i, x in enumerate(X)]
            return out + [(rect(x, g + 5.0, s.L / n - 0.5, 1.45), "tapparella") for x in X] + [(rect(x, g + 9.0, 1.15, 1.5), "fin_b") for x in X]
        return [(rect(x, g + z, 1.1, 1.4), "fin") for x in X for z in (1.2, 5.0, 9.0)]

    def dress(self, m, d, A, s, shape, ops, g, main):
        if not self.street_side(s):
            return
        n = max(1, round(s.L / 2.6))
        q = box(0, g - 0.5, s.L, g + 3.3).intersection(shape).difference(shapely.unary_union([o for o, _ in ops]))
        s.plate(d, q, pl((70, 74, 80)), 0.0, 0.03)
        for i in range(n + 1):
            x = min(max(i * s.L / n, 0.2), s.L - 0.2)
            s.box(m, x - 0.2, x + 0.2, g - 0.3, g + 3.2, pl((92, 96, 102)), 0.55, 0.0)
        s.box(m, 0, s.L, g + 3.2, g + 3.5, pl(self.wall), 0.6)
        if self.look(s, W) > 0.8:
            z = g + 8.1
            cz.balcony(m, d, A, s, 0.0 if main else 1.6, s.L - 1.6 if main else s.L, z, 1.1, 1.0, slab=(206, 192, 172), panel=(214, 186, 160), rail=False)
        if main:
            cz.flat_sign(m, d, A, s, s.L / 2, g + 3.75, 4.6, 0.62, "farmacia", 0.06)
            t = Side(s.uv(s.L - 0.1, 0.1), s.uv(s.L - 0.1, 1.0))
            for r in (t, Side(t.b, t.a)):
                r.fill(d, A, "croce", box(0, g + 4.0, 0.9, g + 4.9), 0.05, CUT)


class Rotonda(Palazzo):
    """The round house at the corner of Via Pini: white over a red shop with large panes."""
    N, WALL, FRONT = 705, (228, 228, 228), (0.7, 0.7)
    OPT = dict(over=0.35)

    def openings(self, s, g, main):
        if s.L < 1.8 or s.n @ (0.3, 1.0) < 0.1:
            return []
        w = min(s.L - 0.5, 1.7)
        return [(rect(s.L / 2, g + 0.95, s.L - 0.3 if s.L < 4 else 2.4, 2.0), "vetrina")] + [(rect(s.L / 2, z, w, 1.35), "fin_g") for z in (g + 4.6, g + 7.5, g + 10.4)]

    def dress(self, m, d, A, s, shape, ops, g, main):
        if s.n @ (0.3, 1.0) < 0.1:
            return
        holes = shapely.unary_union([o for o, _ in ops]) if ops else Polygon()
        s.plate(d, box(0, g - 0.4, s.L, 305.6).intersection(shape).difference(holes), pl((206, 74, 44)), 0.0, 0.03)
        s.plate(d, box(0, g - 0.4, s.L, g + 0.8).intersection(shape).difference(holes), pl((132, 132, 134)), 0.0, 0.05)
        band(d, s, 305.55, 0.12, (150, 60, 42), 0.08)
        if main:
            cz.flat_sign(m, d, A, s, s.L / 2, g + 3.05, 2.2, 0.42, "conto", 0.05)


class Fienile(Palazzo):
    """The old barns of Via Lucomagno: walls of rough stone, wooden gates, stone stairs up to the hayloft."""
    WALL, FRONT, MAT, FRAME = (150, 142, 128), E, CORSI, None
    OPT = dict(roof=(PIODE, (112, 106, 98)), over=0.75)

    def places(self, s):
        return bays(s.L, max(1, int(s.L / 6.0)))

    def openings(self, s, g, main):
        if not main:
            return [(rect(s.L / 2, g + 3.0, 0.3, 0.9), "nero")] if s.L > 5 else []
        out = []
        for x in self.places(s):
            out += [(rect(x + 0.6, g + 0.05, 1.75, 2.1), "portone"), (rect(x + 0.6, g + 2.75, 1.5, min(1.75, self.eaves - g - 3.2)), "portone"), (rect(x - 1.9, g + 3.1, 0.22, 0.8), "nero")]
        return out

    def dress(self, m, d, A, s, shape, ops, g, main):
        if not main:
            return
        for x in self.places(s):
            z, x1 = g + 2.6, x - 0.35                             # the stairs come up from the left to a slab before the upper door
            s.box(m, x1, x + 1.9, z - 0.18, z, hue(SMOOTH, GRAN), 0.95, 0.0, SMOOTH)
            n = 9
            for i in range(n):
                a = x1 - 0.27 * (i + 1)
                if a < 0.05:
                    break
                s.box(m, a, a + 0.28, g - 0.3, z - (i + 1) * 2.55 / n - 0.0, hue(RUBBLE, (150, 142, 128)), 0.95, 0.0, RUBBLE)
        for x in np.arange(0.5, s.L, 1.4):
            z = self.roof.near(s, x)
            d.tube("mp_kit_bark", [d.F.W(*s.uv(x, 0.0), z - 0.28), d.F.W(*s.uv(x, 0.7), z - 0.5)], 0.08, (86, 68, 54), 4)


class Rudere(Fienile):
    """The plastered barn with the ivy at the corner of Via Marconi."""
    WALL, MAT = (164, 158, 146), PLASTER
    OPT = dict(roof=(PIODE, (108, 104, 98)), over=0.35)

    def openings(self, s, g, main):
        return [(rect(s.L / 2, g + 3.2, 0.9, 1.1), "nero")] if s.L > 7.5 else []

    def dress(self, m, d, A, s, shape, ops, g, main):
        self.base(d, s, shape, ops, 1.1, (132, 128, 116))


SPECIAL = [Municipio, Pretorio, Pellanda, Banca, Farmacia, Rotonda] + [type(f"Fienile{n}", (Fienile,), {"N": n}) for n in (870, 869, 868)] \
    + [type(f"Rudere{n}", (Rudere,), {"N": n}) for n in (273, 247)]
CASE = SPECIAL + [type(f"Casa{n}", (House,), {"N": n}) for n in TABLE]
