"""The houses of Riva San Vitale round Piazza Grande (step "riva"): the square, Via dell'Inglese down to the baptistery, the main street from the
lake to the church, each on its measured outline and under its measured roof (dati/riva_case.json). What the photos show (docs/riva_foto.md)
is a row of TABLE, in the way of airolo_paese.py; the houses with a face of their own are classes. Every shop's name is a parody (michi: all
company names).
"""
import cadenazzo_kit as cz
import gottardo_kit as gk
import numpy as np
import shapely
from airolo_kit import STONE, TILES, box, rect
from airolo_paese import IRON
from airolo_portale import TINTA
from biasca_paese import House as _House
from biasca_paese import Palazzo as _Palazzo
from biasca_paese import band, bays, grooves
from gottardo_kit import METAL, PLASTER, SMOOTH, hue
from riva_kit import COPPI, GNEISS, PIETRA, RIVA, tegole
from shapely.geometry import Point, Polygon
from stazioni_kit import CUT, Side, arch, pl

E, W, N, S = (0.98, -0.2), (-0.97, 0.24), (0.1, 0.99), (-0.2, -0.98)
SE, NE = (0.76, -0.64), (0.73, 0.69)
BLUE, TEAL, GREEN, BROWN, DARK, PALE, RED = (108, 146, 186), (96, 158, 150), (46, 110, 78), (110, 74, 58), (84, 48, 44), (176, 180, 180), (134, 48, 46)
WHITE, GREY = (232, 230, 222), (156, 160, 160)

# number of the house in riva_case.json: (wall, shutters or None, where its front looks, ground floor from left to right, the rest)
TABLE = {
    # the square and the lanes to the west
    84: ((222, 110, 70), BROWN, (0.77, -0.63), "p", dict(base=(1.0, STONE))),
    208: ((222, 110, 70), BROWN, (-0.35, -0.94), "v p", dict(base=(1.0, STONE), hang="birra")),
    207: ((218, 208, 188), BROWN, (0.97, -0.23), "v p w", dict(base=(0.8, STONE), also=[((-0.23, -0.97), "w d w")])),
    209: ((206, 196, 176), BROWN, (-0.19, -0.98), "d w", {}),
    210: ((214, 206, 190), GREEN, N, "w d w", {}),
    214: ((226, 218, 200), BROWN, W, "w d w", dict(base=(0.7, STONE))),
    215: ((232, 224, 206), BLUE, (-0.32, -0.95), "w d w", dict(base=(0.7, STONE))),
    216: ((220, 212, 194), GREEN, (0.4, 0.91), "g w d w", dict(base=(0.7, STONE))),
    269: ((198, 124, 92), GREY, (0.47, 0.88), "w d w", dict(base=(0.8, STONE))),
    218: ((230, 220, 196), BROWN, (0.51, 0.86), "w d w", dict(also=[((-0.52, -0.86), "w w")])),
    53: ((224, 216, 198), GREEN, (-0.84, 0.55), "w d w", {}),
    222: ((226, 224, 216), None, (-0.42, -0.91), "w w w", {}),
    125: ((226, 214, 188), BROWN, (0.11, -0.99), "w d w", dict(base=(0.8, STONE))),
    95: ((228, 218, 196), GREY, (0.95, 0.3), "v p v w", dict(base=(0.9, STONE), balc=[(1, 0.3, 0.62, "rail")])),
    206: ((214, 160, 128), GREEN, (0.94, 0.35), "v p", dict(base=(0.9, STONE))),
    # the square's south side and Via dell'Inglese
    35: ((230, 206, 188), GREY, (0.36, 0.93), "A A D A", dict(base=(0.8, STONE), frame=(206, 200, 188), pitch=2.7)),
    246: ((206, 142, 138), BROWN, (0.26, 0.97), "w d", dict(base=(0.6, STONE))),
    32: ((226, 224, 206), PALE, (-0.97, -0.26), "w G", dict(base=(0.7, GREY), also=[(W, "w d w")])),
    33: ((214, 208, 194), TEAL, (-0.98, 0.21), "w d w", dict(base=(0.6, STONE), also=[((-0.13, -0.99), "w w")])),
    36: ((216, 210, 198), TEAL, (-1.0, 0.09), "w G w d w w", dict(base=(0.7, STONE), pitch=2.9)),
    123: ((222, 146, 96), BROWN, (0.99, -0.15), "w d w", dict(base=(0.7, STONE))),
    25: ((222, 150, 102), BROWN, (0.99, -0.16), "w d w", dict(base=(0.7, STONE), also=[((-0.93, 0.36), "w w")])),
    24: ((236, 234, 226), GREEN, (0.17, -0.99), "w d w g", dict(also=[((0.96, -0.29), "w d")])),
    27: ((234, 224, 200), BROWN, (0.99, -0.13), "w d w", dict(base=(0.7, STONE), balc=[(1, 0.3, 0.7, "rail")], also=[((-0.37, 0.93), "v p")])),
    26: ((220, 208, 186), GREEN, (-0.86, 0.51), "v p", dict(base=(0.8, STONE))),
    28: ((226, 220, 206), BROWN, (-0.36, -0.93), "w d w", dict(base=(0.6, STONE))),
    23: ((218, 208, 188), GREEN, S, "w g d w", {}),
    243: ((224, 210, 172), GREY, E, "w w d w w", {}),
    132: ((214, 206, 190), BROWN, E, "w w d w", dict(also=[((-0.99, 0.11), "g g d")])),
    # the main street, east side from the square to the lake
    81: ((226, 226, 222), None, W, "w w d w w", dict(base=(3.0, (166, 166, 162)), win=(1.1, 1.4), balc=[(0, 0.55, 0.95, "muro")])),
    30: ((226, 160, 146), DARK, (-0.13, -0.99), "w G w w", dict(base=(0.9, STONE), over=0.7, balc=[(0, 0.35, 0.6, "rail"), (1, 0.35, 0.6, "rail")], also=[((-0.88, 0.48), "w w w")])),
    259: ((226, 160, 146), DARK, (-0.13, -0.99), "w w", {}),
    148: ((236, 234, 228), BROWN, W, "v A p", dict(base=(0.7, STONE), balc=[(0, 0.14, 0.86, "legno")])),
    146: ((214, 200, 174), BROWN, W, "d", {}),
    134: ((236, 234, 228), RED, (-0.99, 0.11), "w d w w w", dict(base=(3.0, (174, 174, 170)), frame=(206, 202, 192), over=0.8, also=[(S, "w w d")])),
    242: ((230, 206, 160), GREEN, (-1.0, -0.06), "v p v D v", dict(base=(3.0, (196, 188, 172)), over=0.8, frame=(214, 206, 190), pitch=2.8, balc=[(1, 0.4, 0.6, "rail")], also=[((0.09, -1.0), "w w w")])),
    56: ((226, 216, 192), GREEN, (0.14, -0.99), "w d w w", {}),
    133: ((232, 196, 140), GREEN, (-0.99, 0.12), "v p", dict(base=(0.9, STONE), also=[((-0.17, 0.99), "V p V V")])),
    241: ((232, 196, 140), GREEN, (-0.17, 0.99), "V p V V V p V", dict(base=(0.9, STONE), pitch=2.8, awn=[((224, 214, 190), 0.55, 0.98)], sign=[("lido", 4.2, 0.6, 0.62, 2.9)])),
    240: ((228, 214, 186), None, (-1.0, 0.08), "V p V", dict(win=(1.3, 1.4), base=(0.8, STONE), balc=[(0, 0.08, 0.92, "muro"), (1, 0.08, 0.92, "muro")])),
    106: ((228, 214, 186), None, (-0.04, 1.0), "w d w w", dict(win=(1.2, 1.4), base=(0.8, STONE), balc=[(0, 0.1, 0.9, "muro", (1.0, 0.02))])),
    61: ((234, 226, 206), GREEN, (-0.98, -0.18), "w d w", dict(base=(0.8, STONE), also=[((0.98, 0.19), "w w w")])),
    # the west side
    151: ((232, 228, 218), GREEN, (0.99, -0.12), "v p", dict(base=(0.9, STONE), also=[((-0.24, -0.97), "w w w d")])),
    152: ((236, 234, 226), BROWN, (1.0, -0.01), "v", dict(base=(0.9, STONE))),
    164: ((206, 84, 58), GREY, (1.0, 0.06), "v p v", dict(base=(3.0, (170, 170, 166)), frame=(214, 208, 196), balc=[(1, 0.3, 0.7, "rail")])),
    80: ((206, 84, 58), GREY, (1.0, 0.01), "v p", dict(base=(3.0, (170, 170, 166)), frame=(214, 208, 196), also=[((-0.01, 1.0), "w w")])),
    163: ((214, 152, 112), GREY, (0.0, 1.0), "g w d w w", dict(base=(0.9, STONE))),
    167: ((214, 160, 140), GREY, (1.0, 0.07), "v p", dict(base=(3.0, (170, 168, 162)), over=0.7, frame=(218, 210, 196), also=[((0.12, -0.99), "w w g w")])),
    75: ((218, 176, 168), DARK, (0.99, 0.17), "A A D A A A", dict(base=(3.0, (176, 172, 166)), over=0.8, bands=True, frame=(222, 214, 202), pitch=2.7, fiori=True)),
    169: ((230, 226, 214), GREEN, (1.0, -0.03), "v p v", dict(base=(0.8, STONE), balc=[(1, 0.1, 0.9, "rail"), (0, 0.1, 0.9, "rail")])),
    170: ((238, 236, 230), BROWN, (1.0, 0.04), "v p v", dict(base=(0.8, STONE), balc=[(1, 0.2, 0.8, "rail")])),
    173: ((226, 206, 170), GREEN, (1.0, 0.02), "v p w", dict(base=(0.8, STONE), balc=[(1, 0.2, 0.8, "rail")])),
    100: ((226, 206, 170), GREEN, (-0.01, 1.0), "w w d w", dict(base=(0.8, STONE))),
    # towards San Vitale and round it
    68: ((214, 160, 118), BROWN, (-0.27, 0.96), "d", {}),
    122: ((236, 234, 226), BROWN, (1.0, 0.04), "w d w", dict(base=(0.9, STONE), frame=(208, 202, 190), also=[((-0.25, 0.97), "g w d w"), ((0.99, 0.11), "w w")])),
    20: ((232, 228, 214), TEAL, (-0.12, 0.99), "w w d w", dict(base=(0.8, STONE), also=[((0.2, -0.98), "w w w")])),
    227: ((232, 228, 214), TEAL, (1.0, -0.01), "w w w w", dict(base=(0.8, STONE))),
    21: ((232, 228, 214), TEAL, (0.09, -1.0), "w w", {}),
    221: ((206, 204, 198), None, (1.0, 0.09), "B B B B B", dict(win=(1.2, 0.8))),
    252: ((214, 220, 210), GREY, (0.15, 0.99), "w d w", dict(base=(0.9, STONE), over=0.7, frame=(226, 224, 216), also=[((-0.98, 0.22), "w w w"), ((0.99, -0.11), "w w w w w")])),
}
NEW = (TILES, tegole((186, 122, 88)))       # tiles of the last years
ROOFS = {**dict.fromkeys(TABLE, (TILES, COPPI)), **dict.fromkeys((269, 218, 227, 21, 68, 206, 240, 30, 209), NEW)}


class Riva:
    """What both kinds of houses share: fiori, boxes of geraniums under the windows; bands, string courses between the storeys."""
    V, F = RIVA, RIVA.frame
    ZLO, ZHI = 262.0, 335.0
    BLOCKS, MORE_OLD, ROOFS = {}, {}, ROOFS

    def extra(self, m, d, A, s, shape, ops, main):
        super().extra(m, d, A, s, shape, ops, main)
        o = self.o
        if not self.free(s) or s.L < 3:
            return
        if o.get("bands"):
            for z in self.sills:
                q = box(0, z - 0.95, s.L, z - 0.8)
                if z > self.gmax + 3 and shape.contains(q.buffer(-0.01)):
                    s.plate(d, q.difference(shapely.unary_union([g.buffer(0.05) for g, _ in ops])), pl((226, 218, 204)), 0.0, 0.05)
        if o.get("fiori") and main:
            self.geraniums(d, A, s, [g for g, c in ops if c in ("fin", "fin_t", "fin_b") and g.bounds[1] > self.gmax + 3][:6])

    def geraniums(self, d, A, s, holes):
        for g in holes:
            x0, z0, x1, _ = g.bounds
            s.box(d, x0, x1, z0 - 0.02, z0 + 0.17, (112, 62, 46), 0.3, 0.1, METAL)
            s.fill(d, A, "fiori", box(x0 - 0.05, z0 - 0.02, x1 + 0.05, z0 + 0.42), 0.31, CUT)


class House(Riva, _House):
    TABLE = TABLE


class Palazzo(Riva, _Palazzo):
    """A house of its own rules, see biasca_paese.Palazzo."""

    def __init__(self):
        super().__init__()
        self.ROOFS = {self.N: self.OPT.get("roof") or (TILES, COPPI)}

    def is_(self, s, v):
        return self.look(s, v) > 0.92


def frames(d, s, ops, col, w=0.14, only=None, mat=SMOOTH):
    for g, c in ops:
        if only is None or c in only:
            s.plate(d, g.buffer(w, join_style="mitre").difference(g), hue(mat, col), 0.0, 0.05, mat, 2.0)


class Municipio(Palazzo):
    """Palazzo comunale: white, grey bands, an open portico of round arches along the street, square windows under the eaves, a small
    dovecote on the roof."""
    N, WALL, FRONT = 54, (230, 230, 226), (0.96, -0.29)
    FRAME = ((186, 186, 182), 0.13, PLASTER)
    OPT = dict(over=0.8, cornice=(206, 206, 200))
    DEEP = 3.3

    def __init__(self):
        super().__init__()
        self.wall = self.WALL

    def openings(self, s, g, main):
        if s.L < 5:
            return []
        n = {True: 6}.get(main, max(2, round(s.L / 3.5)))
        X = bays(s.L, n, 0.35)
        south = self.is_(s, (-0.44, -0.9))
        out = [(rect(x, g + 5.9, 1.1, 2.15), "fin") for x in X] + [(rect(x, g + 9.35, 0.95, 0.8), "fin_p") for x in X]
        if main:
            out += [(arch(x, g + 0.1, 3.0, 4.0), None) for x in X]
        elif south:
            out += [(arch(s.L - 2.5, g + 0.1, 3.4, 3.4, rise=1.1), None)] + [(rect(x, g + 1.2, 1.0, 1.7), "fin_br") for x in X[:-1]]
        else:
            out += [(rect(x, g + 1.2, 1.0, 1.7), "fin_br") if i != n // 2 else (arch(x, g + 0.05, 1.5, 2.7), "porta_n") for i, x in enumerate(X)]
        return out

    def dress(self, m, d, A, s, shape, ops, g, main):
        if s.L < 5 or not self.free(s):
            return
        c = (188, 188, 184)
        for z, h, o in ((g + 4.75, 0.2, 0.12), (g + 5.55, 0.14, 0.09), (g + 8.75, 0.16, 0.1)):
            if shape.contains(box(0.2, z, s.L - 0.2, z + h)):
                band(d, s, z, h, c, o)
        for q, k in ops:
            if k == "fin" and q.bounds[1] < g + 7:
                x0, _, x1, z1 = q.bounds
                s.box(d, x0 - 0.3, x1 + 0.3, z1 + 0.3, z1 + 0.42, pl(c), 0.24)
                s.box(d, x0 - 0.18, x1 + 0.18, z1 + 0.13, z1 + 0.3, pl(c), 0.08)
        opened = [q for q, k in ops if k is None]
        if not opened:
            return self.base(d, s, shape, ops, 0.8, (176, 174, 168))
        st = hue(SMOOTH, GNEISS)
        D = self.DEEP                                             # the portico behind the arches: back wall, vault, floor, ends
        x0, x1 = (0.0, s.L) if main else (opened[0].bounds[0] - 0.4, s.L)
        zt = g + 4.35
        back = Side(s.uv(x0, -D), s.uv(x1, -D))
        K = bays(s.L, 6, 0.35) if main else []
        gk.wall(m, d, A, back, box(0, g - 1.0, back.L, zt), [(arch(x - x0, g + 0.1, 1.35, 2.7), "porta_n") if i in (1, 4) else (rect(x - x0, g + 1.2, 1.2, 1.6), "fin_br") for i, x in enumerate(K)],
                (222, 220, 212), reveal=0.2, frame=((180, 178, 172), 0.14, SMOOTH))
        for a, b in ((s.uv(x0, -D), s.uv(x0, -0.3)), (s.uv(x1, -0.3), s.uv(x1, -D))):
            Side(b, a).panel(m, PLASTER, box(0, g - 1.0, np.hypot(*(b - a)), zt), pl((222, 220, 212)))
            Side(a, b).panel(m, PLASTER, box(0, g - 1.0, np.hypot(*(b - a)), zt), pl((222, 220, 212)))
        q = [s.uv(x0, -D), s.uv(x1, -D), s.uv(x1, 0.0), s.uv(x0, 0.0)]
        m.face(PLASTER, *[(*p, zt) for p in q], (0, 0, -1), pl((224, 222, 214)), 4.0)
        f = [max(self.g(*p) for p in q[2:]) + 0.1] * 4
        m.face(SMOOTH, *[(*p, z) for p, z in zip(q, f)], (0, 0, 1), hue(SMOOTH, (150, 148, 142)), 2.0)
        s.box(m, x0, x1, g - 0.8, f[0], st, 0.12, -0.6, SMOOTH)
        inn = Side(s.uv(x1, -0.45), s.uv(x0, -0.45))              # the inside of the arcade
        hol = shapely.unary_union([shapely.affinity.scale(o, -1, 1, origin=((x0 + x1) / 2, 0)) for o in opened])
        inn.panel(m, PLASTER, shapely.affinity.translate(box(x0, g - 0.9, x1, zt).difference(hol), -x0, 0), pl((222, 220, 212)))
        for o in opened:
            a, z, b, t = o.bounds
            x = (a + b) / 2
            if main:
                s.archivolt(d, x, z, b - a, t - z, pl((200, 200, 196)), 0.24, 0.05, key=False)
                for e in ([a - 0.4] if o is opened[0] else []) + [b + 0.45]:
                    if 0.3 < e < s.L - 0.2:                       # Tuscan columns between the arches
                        s.box(d, e - 0.36, e + 0.36, z, z + 0.35, st, 0.16, 0.0, SMOOTH)
                        s.column(d, e, z + 0.35, t - (b - a) / 2, hue(PLASTER, (196, 194, 188)), 0.24, 0.0)
        if main:
            cz.flat_sign(m, d, A, s, s.L / 2, g + 4.98, 4.6, 0.44, "comunale", 0.02)
            self.flags(d, A, s, s.L / 2, g + 5.6, ("bandiera_ti", "bandiera_ch"), 2.4)

    def top(self, m, d, main, z0):
        super().top(m, d, main, z0)
        c = main.uv(main.L * 0.45, -5.2)
        z = self.roof.z(c)
        if z is not None:
            m.box(PLASTER, c[0] - 0.7, c[0] + 0.7, c[1] - 0.7, c[1] + 0.7, z - 0.8, z + 1.6, pl((222, 220, 212)), 4.0, skip=("-z",))
            for e in gk.sides([(c[0] - .7, c[1] - .7), (c[0] + .7, c[1] - .7), (c[0] + .7, c[1] + .7), (c[0] - .7, c[1] + .7)]):
                e.panel(d, METAL, arch(0.7, z + 0.55, 0.5, 0.75), (56, 54, 52), 0.012)
            gk.eaves([(c[0] - .7, c[1] - .7), (c[0] + .7, c[1] - .7), (c[0] + .7, c[1] + .7), (c[0] - .7, c[1] + .7)], z + 1.6, 0.5, 0.3).build(m, TILES, COPPI)


class CasaMattone(Palazzo):
    """The house between the town hall and the inn: upper floors the colour of brick with cream bands, a rustic ground floor with shops."""
    N, WALL, FRONT = 300, (186, 112, 84), (0.88, -0.47)
    SHUT, FRAME = (172, 172, 164), ((228, 216, 190), 0.14, PLASTER)
    OPT = dict(over=0.8, cornice=(222, 208, 184), roof=NEW)

    def openings(self, s, g, main):
        if s.L < 5:
            return []
        X = bays(s.L, 4, 0.4)
        out = [(rect(x, z, 1.0, 1.6), "fin_t" if (i + k) % 3 else "fin") for k, z in enumerate((g + 4.5, g + 7.7)) for i, x in enumerate(X)]
        if main:
            out += [(arch(x, g + (0.12 if i == 1 else 0.35), 1.8, 2.75 if i == 1 else 2.5, rise=0.3), "vetrina" if i != 1 else "porta_v") for i, x in enumerate(X)]
        elif self.free(s):
            out += [(rect(x, g + 1.1, 1.0, 1.5), "fin_br") for x in X]
        return out

    def dress(self, m, d, A, s, shape, ops, g, main):
        if s.L < 5 or not self.free(s):
            return
        self.base(d, s, shape, ops, 3.35, (226, 212, 184))
        grooves(d, s, shape, ops, g, 3.2, 0.42, (188, 174, 148), 0.045)
        for z, h in ((g + 3.35, 0.22), (g + 7.0, 0.16)):
            band(d, s, z, h, (228, 216, 190), 0.1)
        if main:
            cz.awning(d, s, 5.6, s.L - 0.3, g + 3.05, 1.2, 0.5, (168, 52, 44))
            cz.flat_sign(m, d, A, s, s.L * 0.7, g + 3.6, 3.6, 0.5, "alimentari_r", 0.12)
            for x, r in ((0.5, 0.42), (0.7, 0.6), (0.45, 0.8), (0.62, 0.55)):                # the climber at the corner
                z = g + 0.8 + 1.7 * (r - 0.42) / 0.38 * 1.6
                s.plate(d, Point(x, z).buffer(r, 3), (96, 112, 72), 0.0, 0.09, "mp_kit_siepe", 1.6)


class Ciliegia(Palazzo):
    """The tall yellow inn at the corner of the square: light blue shutters, two flowered balconies, letters of wire, a white ground floor
    with one large arched window."""
    N, WALL, FRONT = 217, (238, 204, 146), (0.86, -0.5)
    SHUT = (106, 142, 180)
    OPT = dict(over=0.9, cornice=(206, 184, 150), roof=NEW)

    def openings(self, s, g, main):
        if s.L < 5:
            return []
        square = self.is_(s, (-0.3, -0.95))
        n = 4 if square else 3 if main else 2
        X = bays(s.L, n, 0.7)
        top = g + 13.3
        out = []
        for k, z in enumerate((g + 4.35, g + 7.35, g + 10.2)):
            for i, x in enumerate(X):
                if main and k == 0 and i > 0:
                    out.append((rect(x, z - 0.75, 1.0, 2.35), "portafin"))
                elif z + 1.5 < top and not (square and k == 0 and i == 0):
                    out.append((rect(x, z, 0.95, 1.5 if k < 2 else 1.25), ("fin", "fin_t", "fin")[(i + k) % 3]))
        if square:
            out += [(arch(X[2] + 0.4, g + 0.9, 2.6, 2.05, rise=1.0), "arco_g"), (rect(X[0], g + 0.1, 1.0, 2.3), "porta_l")]
        elif main:
            out += [(rect(X[0], g + 0.35, 1.7, 2.4), "vetrina"), (rect(X[1], g + 0.1, 1.2, 2.6), "porta_v"), (rect(X[2], g + 0.35, 1.7, 2.4), "vetrina")]
        elif self.free(s):
            out += [(rect(x, g + 1.1, 0.9, 1.4), "fin_br") for x in X]
        return out

    def dress(self, m, d, A, s, shape, ops, g, main):
        if s.L < 5 or not self.free(s):
            return
        self.base(d, s, shape, ops, 3.3, (232, 230, 220))
        self.base(d, s, shape, ops, 0.6, (176, 172, 164))
        square = self.is_(s, (-0.3, -0.95))
        for q, c in ops:
            if c in ("arco_g", "vetrina", "porta_v", "porta_l"):
                s.plate(d, q.buffer(0.16, join_style="mitre").difference(q), hue(SMOOTH, (188, 184, 174)), 0.0, 0.07, SMOOTH)
        if main:
            for q, c in ops:
                if c == "portafin":
                    x = q.centroid.x
                    cz.balcony(m, d, A, s, x - 1.05, x + 1.05, q.bounds[1], 0.85, 1.0, slab=(188, 184, 174), panel=IRON, rail=True)
                    s.box(d, x - 1.0, x + 1.0, q.bounds[1] + 0.78, q.bounds[1] + 0.97, (112, 62, 46), 1.08, 0.9, METAL)
                    s.fill(d, A, "fiori", box(x - 1.0, q.bounds[1] + 0.75, x + 1.0, q.bounds[1] + 1.22), 1.1, CUT)
            s.fill(d, A, "ciliegia", box(0.6, g + 6.2, s.L - 0.6, g + 7.05), 0.05, CUT)
        elif square:
            s.fill(d, A, "ciliegia", box(s.L * 0.45, g + 6.2, s.L - 0.6, g + 7.05), 0.05, CUT)
            for k in range(3):                                    # the pilaster of a painted corner
                s.box(d, 0.05, 0.42, g + 3.4 + k * 3.2, g + 6.4 + k * 3.2, pl((230, 192, 130)), 0.02)


class Caffe(Palazzo):
    """The long yellow house that closes the square to the west: green shutters, small arched windows under the eaves, the café with its
    dark awning."""
    N, WALL, FRONT = 119, (242, 202, 128), (0.97, -0.24)
    SHUT, FRAME = TEAL, ((214, 206, 180), 0.12, PLASTER)
    OPT = dict(over=0.8, cornice=(204, 188, 140))

    def openings(self, s, g, main):
        if s.L < 4:
            return []
        n = 5 if main else max(1, round(s.L / 3.0))
        X = bays(s.L, n, 0.3)
        out = []
        for i, x in enumerate(X):
            mid = main and i == 2
            for z in (g + 3.95, g + 6.75):
                out.append((rect(x, z - 0.8, 1.0, 2.35), "portafin") if mid else (rect(x, z, 1.0, 1.55), ("fin", "fin_t", "fin_b")[(i + int(z)) % 3]))
            out.append((arch(x, g + 9.3, 0.8, 0.85, rise=0.25), "fin_p"))
        if not self.free(s):
            return out
        if main:
            out += [(rect(X[0] + 0.3, g + 0.45, 3.0, 2.0), "vetrina_l"), (rect(X[2], g + 0.1, 1.3, 2.45), "porta_v"), (rect(X[4] - 0.3, g + 0.45, 3.0, 2.0), "vetrina_l")]
        else:
            out += [(arch(x, g + 0.1, 1.0, 2.35), "porta_l") if i % 2 == 0 else (rect(x, g + 1.0, 0.9, 1.4), "fin_br") for i, x in enumerate(X)]
        return out

    def dress(self, m, d, A, s, shape, ops, g, main):
        if s.L < 4 or not self.free(s):
            return
        self.base(d, s, shape, ops, 3.0, (206, 208, 196))
        band(d, s, g + 3.0, 0.14, (188, 188, 176), 0.07)
        if main:
            for q, c in ops:
                if c == "portafin":
                    x = q.centroid.x
                    cz.balcony(m, d, A, s, x - 0.95, x + 0.95, q.bounds[1], 0.6, 1.0, slab=(200, 194, 178), panel=(196, 194, 180), rail=True)
            cz.awning(d, s, 0.4, s.L - 0.4, g + 2.85, 1.7, 0.6, (62, 84, 82))
            cz.flat_sign(m, d, A, s, s.L / 2, g + 2.95, 4.4, 0.42, "caffe_r", 0.1)


class Piazzetta(Palazzo):
    """The cream house at the mouth of the lane: a loggia of three arches on the second floor, balconies at the corner, the bar below."""
    N, WALL, FRONT = 29, (234, 226, 206), (0.34, 0.94)
    SHUT = DARK
    OPT = dict(over=0.9, cornice=(188, 172, 150))

    def openings(self, s, g, main):
        if s.L < 3:
            return []
        out, f = [], (g + 4.0, g + 7.0)
        if main:
            x = s.L / 2
            out = [(arch(x + q, f[1] - 0.6, 0.95, 2.35), "nero" if q else "arco_b") for q in (-1.25, 0.0, 1.25)] + [(rect(x + q, f[0] - 0.8, 0.95, 2.3), "portafin") for q in (-1.35, 1.35)]
            return out + [(rect(x - 1.4, g + 0.4, 2.0, 2.3), "vetrina"), (rect(x + 1.4, g + 0.1, 1.2, 2.5), "porta_v")]
        X = bays(s.L, max(1, round(s.L / 3.0)), 0.2)
        corner = self.is_(s, (0.73, 0.69))
        for i, x in enumerate(X):
            for z in f:
                out.append((rect(x, z - 0.8, 0.95, 2.3), "portafin") if corner else (rect(x, z, 0.9, 1.45), "fin" if (i + int(z)) % 2 else "fin_b"))
        return out + ([(rect(x, g + 1.0, 0.85, 1.3), "fin_br") if i % 2 else (rect(x, g + 0.1, 1.0, 2.3), "porta_l") for i, x in enumerate(X)] if self.free(s) else [])

    def dress(self, m, d, A, s, shape, ops, g, main):
        if s.L < 3 or not self.free(s):
            return
        self.base(d, s, shape, ops, 0.9, (190, 184, 172))
        corner = self.is_(s, (0.73, 0.69))
        x = s.L / 2
        if main:
            cz.balcony(m, d, A, s, 0.3, s.L - 0.3, g + 6.4, 1.0, 1.0, slab=(176, 170, 158), panel=IRON, rail=True)
            for q in (-1.35, 1.35):
                cz.balcony(m, d, A, s, x + q - 0.75, x + q + 0.75, g + 3.2, 0.55, 1.0, slab=(176, 170, 158), panel=IRON, rail=True)
            s.archivolt(d, x, g + 6.4, 0.95, 2.35, pl((206, 196, 176)), 0.12, 0.04, key=False)
            s.fill(d, A, "scudo", box(x - 0.42, g + 5.05, x + 0.42, g + 6.05), 0.03, CUT)
            cz.flat_sign(m, d, A, s, x, g + 2.85, 3.0, 0.4, "piazzino", 0.08)
        elif corner:
            for z in (3.2, 6.2):
                cz.balcony(m, d, A, s, 0.2, s.L - 0.2, g + z, 0.95, 1.0, slab=(176, 170, 158), panel=(150, 140, 126) if z > 5 else IRON, rail=z < 5)


class Rosa(Palazzo):
    """The pink house on the square: arched ground openings with their shutters closed, a long balcony on stone brackets."""
    N, WALL, FRONT = 34, (230, 188, 164), (0.3, 0.96)
    SHUT, FRAME = (178, 180, 182), ((206, 198, 184), 0.12, SMOOTH)
    OPT = dict(over=0.8, cornice=(196, 176, 156))

    def openings(self, s, g, main):
        if s.L < 5:
            return []
        n = 3 if main else max(2, round(s.L / 3.2))
        X = bays(s.L, n, 0.3)
        out = [(rect(x, g + 7.0, 0.95, 1.5), "fin_t" if i % 2 else "fin") for i, x in enumerate(X)]
        for i, x in enumerate(X):
            out.append((rect(x, g + 3.75, 1.0, 2.25), "portafin") if main else (rect(x, g + 4.4, 0.95, 1.5), "fin"))
            if self.free(s):
                out.append((arch(x, g + (0.12 if i == 1 else 0.7), 1.4, 2.7 if i == 1 else 2.05, rise=0.6), "anta_g") if main else (rect(x, g + 1.1, 0.9, 1.4), "fin_br") if i % 3 != 1 else (rect(x, g + 0.1, 1.05, 2.3), "porta_l"))
        return out

    def dress(self, m, d, A, s, shape, ops, g, main):
        if s.L < 5 or not self.free(s):
            return
        self.base(d, s, shape, ops, 0.65, (166, 160, 150))
        if main:
            cz.balcony(m, d, A, s, 0.7, s.L - 0.15, g + 3.65, 1.05, 1.0, slab=(170, 164, 152), panel=IRON, rail=True)
            for x in np.linspace(1.0, s.L - 0.5, 4):
                s.plate(d, box(x - 0.12, g + 3.1, x + 0.12, g + 3.5), hue(SMOOTH, (170, 164, 152)), 0.0, 0.7, SMOOTH)
            s.fill(d, A, "freccia", box(s.L - 1.5, g + 2.2, s.L - 0.8, g + 2.48), 0.03)


class CasaLunga(Palazzo):
    """The yellow house that closes the square to the south-east: a tall street front with a gateway, two round windows, a balcony, and
    its long lemon side on the road to the lake."""
    N, WALL, FRONT = 245, (240, 204, 134), (0.26, 0.97)
    SHUT, FRAME = (168, 172, 168), ((206, 200, 182), 0.12, PLASTER)
    OPT = dict(over=0.9, cornice=(206, 188, 140))

    def openings(self, s, g, main):
        if s.L < 5:
            return []
        n = max(2, round(s.L / 3.1))
        X = bays(s.L, n, 0.3)
        out = [(rect(x, g + 6.9, 1.0, 1.55), ("fin", "fin_t", "fin_b")[i % 3]) for i, x in enumerate(X)]
        out += [(rect(x, g + 3.0, 1.0, 2.35), "portafin") if main and i in (1, 2) else (rect(x, g + 3.85, 1.0, 1.55), ("fin_t", "fin")[i % 2]) for i, x in enumerate(X)]
        if not self.free(s):
            return out
        if main or self.is_(s, (-0.97, 0.26)):
            k = n - 2 if main else 0
            for i, x in enumerate(X):
                if i == k:
                    out.append((arch(x, g + 0.05, 2.5, 2.65, rise=0.9), "portone"))
                elif abs(i - k) == 1:
                    out.append((Point(x, g + 1.75).buffer(0.42, 8), "nero"))
                else:
                    out.append((rect(x, g + 0.4, 1.5, 2.1), "vetrina"))
        else:
            out += [(rect(x, g + 1.0, 0.9, 1.35), "fin_br") for x in X]
        return out

    def dress(self, m, d, A, s, shape, ops, g, main):
        if s.L < 5 or not self.free(s):
            return
        if main or self.is_(s, (-0.97, 0.26)):
            self.base(d, s, shape, ops, 2.85, (178, 180, 166))
        self.base(d, s, shape, ops, 0.6, (160, 158, 148))
        if main:
            X = [q.centroid.x for q, c in ops if c == "portafin"]
            if X:
                cz.balcony(m, d, A, s, min(X) - 0.9, max(X) + 0.9, g + 2.95, 1.0, 1.0, slab=(176, 170, 156), panel=IRON, rail=True)


class Ocra(Palazzo):
    """The ochre house between the square and the main street: brown shutters, pale stone frames, an iron balcony over a pointed doorway."""
    N, WALL, FRONT = 39, (240, 188, 112), (-0.95, 0.3)
    SHUT, FRAME = DARK, ((196, 194, 182), 0.13, SMOOTH)
    OPT = dict(over=0.9, cornice=(206, 176, 116), bands=True)

    def openings(self, s, g, main):
        if s.L < 5:
            return []
        n = 7 if main else max(2, round(s.L / 3.4))
        X = bays(s.L, n, 0.5)
        out = [(rect(x, g + 6.9, 0.95, 1.55), ("fin", "fin_b")[(i + 1) % 2]) for i, x in enumerate(X)]
        out += [(rect(x, g + 3.35, 1.05, 2.35), "portafin") if main and i in (4,) else (rect(x, g + 3.95, 0.95, 1.6), ("fin_t", "fin", "fin_b")[i % 3]) for i, x in enumerate(X)]
        if not self.free(s):
            return out
        if main:
            goth = Polygon([(X[4] - 0.75, g + 0.06), (X[4] - 0.75, g + 1.7), (X[4] - 0.5, g + 2.35), (X[4], g + 2.85), (X[4] + 0.5, g + 2.35), (X[4] + 0.75, g + 1.7), (X[4] + 0.75, g + 0.06)])
            return out + [(goth, "porta_n")] + [(rect(x, g + 0.1, 1.05, 2.35), "porta_g" if i % 2 else "fin_t") for i, x in enumerate(X) if i != 4]
        return out + [(rect(x, g + 0.1, 1.05, 2.35), "porta_g") if i == 1 else (rect(x, g + 1.0, 0.95, 1.45), "fin_br") for i, x in enumerate(X)]

    def dress(self, m, d, A, s, shape, ops, g, main):
        if s.L < 5 or not self.free(s):
            return
        self.base(d, s, shape, ops, 0.75, (168, 166, 156))
        band(d, s, g + 3.05, 0.12, (222, 206, 160), 0.04)
        if main:
            x = next(q.centroid.x for q, c in ops if c == "portafin")
            cz.balcony(m, d, A, s, x - 1.2, x + 1.2, g + 3.3, 0.95, 1.0, slab=(176, 172, 160), panel=IRON, rail=True)
            q = next(q for q, c in ops if c == "porta_n")
            s.plate(d, q.buffer(0.3, join_style="mitre").difference(q).difference(box(-9, 0, 99, g)), hue(SMOOTH, (186, 184, 174)), 0.0, 0.14, SMOOTH)


class CasaPortale(Palazzo):
    """The old house on the main street with the rustic stone portal and its coat of arms, a shop behind a roller shutter beside it."""
    N, WALL, FRONT = 147, (220, 206, 180), (-0.97, 0.25)
    SHUT = BROWN
    OPT = dict(over=0.6)

    def openings(self, s, g, main):
        if s.L < 3.6:
            return []
        X = bays(s.L, 2, 0.1)
        out = [(rect(x, g + 4.4, 0.9, 1.4), "fin") for x in X]
        return out + ([(arch(X[1], g + 0.08, 1.7, 2.6), "portone"), (rect(X[0], g + 0.3, 1.7, 2.1), "garage")] if main else [(rect(X[0], g + 1.0, 0.8, 1.2), "fin_br")])

    def dress(self, m, d, A, s, shape, ops, g, main):
        self.base(d, s, shape, ops, 0.7, (168, 160, 148)) if s.L > 3 else None
        if main:
            x = bays(s.L, 2, 0.1)[1]
            o = arch(x, g + 0.08, 1.7, 2.6)
            st = hue(SMOOTH, (184, 178, 166))
            for i in range(9):                                    # the voussoirs and blocks, long and short in turn
                a0, a1 = np.pi * i / 9 + 0.03, np.pi * (i + 1) / 9 - 0.03
                r = 1.32 if i % 2 else 1.2
                z = g + 1.83
                s.plate(d, Polygon([(x + 0.87 * np.cos(a0), z + 0.87 * np.sin(a0)), (x + r * np.cos(a0), z + r * np.sin(a0)), (x + r * np.cos(a1), z + r * np.sin(a1)), (x + 0.87 * np.cos(a1), z + 0.87 * np.sin(a1))]),
                        st, 0.0, 0.16, SMOOTH)
            for i in range(4):
                w = 0.45 if i % 2 else 0.33
                for q in (x - 0.87 - w, x + 0.87):
                    if q > 0 and q + w < s.L:
                        s.box(d, q, q + w, g + 0.08 + i * 0.44, g + 0.08 + (i + 1) * 0.44 - 0.04, st, 0.16, 0.0, SMOOTH)
            s.fill(d, A, "stemma", box(x - 0.3, o.bounds[3] + 0.5, x + 0.3, o.bounds[3] + 1.25), 0.06)


class PalazzoLungo(Palazzo):
    """The long cream palace on the road to the lake: grey-green shutters, reddish stone portals, balconies along the north side."""
    N, WALL, FRONT = 8, (236, 226, 200), (0.07, 1.0)
    SHUT, FRAME = (146, 160, 148), ((212, 204, 186), 0.13, PLASTER)
    OPT = dict(over=0.9, cornice=(212, 200, 176))

    def openings(self, s, g, main):
        if s.L < 4:
            return []
        n = max(1, round(s.L / 3.15))
        X = bays(s.L, n, 0.5)
        north = self.is_(s, (0.07, 1.0))
        out = [(rect(x, g + 8.0, 1.0, 1.55), ("fin", "fin_t", "fin_b")[i % 3]) for i, x in enumerate(X)]
        out += [(rect(x, g + 4.0, 1.0, 2.35), "portafin") if north and i % 2 == 0 else (rect(x, g + 4.75, 1.0, 1.65), ("fin_t", "fin")[i % 2]) for i, x in enumerate(X)]
        if self.free(s):
            out += [(arch(x, g + 0.1, 1.9, 3.0), "portone") if i == n // 2 else (rect(x, g + 1.25, 1.0, 1.6), "fin_br") for i, x in enumerate(X)]
        return out

    def dress(self, m, d, A, s, shape, ops, g, main):
        if s.L < 4 or not self.free(s):
            return
        self.base(d, s, shape, ops, 1.0, (180, 176, 166))
        band(d, s, g + 3.75, 0.16, (214, 204, 184), 0.07)
        for q, c in ops:
            if c == "portone":
                s.archivolt(d, q.centroid.x, g + 0.1, 1.9, 3.0, hue(SMOOTH, (186, 142, 116)), 0.34, 0.14, foot=1.9)
        X = [q.centroid.x for q, c in ops if c == "portafin"]
        if len(X) > 2:
            for a, b in zip(X[0::2], X[1::2]):
                cz.balcony(m, d, A, s, a - 0.8, b + 0.8, g + 3.95, 1.05, 1.0, slab=(188, 182, 168), panel=IRON, rail=True)


class Casa67(Palazzo):
    """The yellow house before the church: a ground floor of stone courses, grey-green shutters, a balcony over the arched door."""
    N, WALL, FRONT = 67, (240, 202, 134), (1.0, 0.07)
    SHUT, FRAME = (164, 176, 166), ((226, 220, 200), 0.13, PLASTER)
    OPT = dict(over=0.9, cornice=(222, 206, 164))

    def openings(self, s, g, main):
        if s.L < 5:
            return []
        n = max(2, round(s.L / 3.4))
        X = bays(s.L, n, 0.4)
        k = n // 2
        door = main or self.is_(s, (0.99, -0.13))
        out = [(rect(x, g + 7.35, 0.95, 1.5), ("fin", "fin_t")[i % 2]) for i, x in enumerate(X)]
        out += [(rect(x, g + 3.55, 1.0, 2.3), "portafin") if main and i == k else (rect(x, g + 4.3, 0.95, 1.55), ("fin_t", "fin")[i % 2]) for i, x in enumerate(X)]
        if self.free(s):
            out += [(arch(x, g + 0.15, 1.4, 2.7), "porta_n") if door and i == k else (rect(x, g + 1.2, 0.95, 1.5), "fin_br") for i, x in enumerate(X)]
        return out

    def dress(self, m, d, A, s, shape, ops, g, main):
        if s.L < 5 or not self.free(s):
            return
        self.base(d, s, shape, ops, 3.3, (190, 188, 178))
        grooves(d, s, shape, ops, g, 3.2, 0.5, (142, 140, 132), 0.045)
        band(d, s, g + 3.3, 0.18, (226, 220, 200), 0.1)
        for q, c in ops:
            if c == "portafin":
                x = q.centroid.x
                cz.balcony(m, d, A, s, x - 1.2, x + 1.2, g + 3.45, 0.95, 1.0, slab=(190, 188, 178), panel=IRON, rail=True)


class CasaVia(Palazzo):
    """The long low house and barns opposite the church: rough plaster over stone, a green gate under a fan of iron, painted ashlars."""
    N, WALL, FRONT = 22, (218, 166, 122), (0.99, -0.1)
    OPT = dict(over=0.6)

    def openings(self, s, g, main):
        if s.L < 5:
            return []
        n = max(2, round(s.L / 4.0))
        X = bays(s.L, n, 0.3)
        if not self.free(s):
            return []
        out = [(arch(x, g + 0.05, 1.7, 2.9), "porta_v2") if i == n - 1 else (arch(x, g + 1.0, 1.5, 1.7, rise=0.5), "grata") for i, x in enumerate(X)]
        return out + [(rect(x, g + 4.0, 0.8, 1.0), "nero") for i, x in enumerate(X) if i % 2]

    def dress(self, m, d, A, s, shape, ops, g, main):
        if s.L < 5 or not self.free(s):
            return
        self.base(d, s, shape, ops, 1.1, (166, 152, 136))
        if self.is_(s, (-0.1, 1.0)):                              # the painted ashlars
            grooves(d, s, shape, ops, g + 0.6, 2.6, 0.55, (176, 118, 70), 0.012)


class CasaParrocchiale(Palazzo):
    """The parish house round the yard of the baptistery: to the streets cream yellow with white bands over a rustic grey ground floor, to
    the yard olive over white, white shutters, tall barred windows; the archway from the lane passes through it."""
    N, WALL, FRONT = 37, (236, 204, 134), (-0.99, 0.13)
    YARD = (178, 176, 148)
    SHUT, FRAME = (228, 228, 222), ((226, 224, 214), 0.12, PLASTER)
    OPT = dict(over=0.85, cornice=(222, 214, 192))
    PASS = (8064.4, 1.75)                         # the archway: its middle (level x), half its width

    def yard(self, s):
        return self.is_(s, (0.99, -0.14)) or self.is_(s, (-0.14, -0.99)) and s.uv(s.L / 2)[0] > 0

    def draw(self, m, d, A):
        self.outer = self.wall
        super().draw(m, d, A)
        self.passage(m, d, A)

    def side(self, m, d, A, s, shape, main, mat, look):
        self.look = look
        self.wall = self.YARD if self.yard(s) else self.outer
        self._pass = None
        super().side(m, d, A, s, shape, main, mat, look)
        self.wall = self.outer

    def gate(self, s):
        """Where the passage opens in the side s, or None."""
        if abs(s.n[1]) < 0.9:
            return None
        x = (self.PASS[0] - self.V.origin[0] - s.a[0]) / s.d[0]
        return x if 2.0 < x < s.L - 2.0 else None

    def openings(self, s, g, main):
        if s.L < 5:
            return []
        yard, q = self.yard(s), self.gate(s)
        n = max(2, round(s.L / (3.0 if yard else 3.4)))
        X = bays(s.L, n, 0.5)
        out = [(rect(x, g + 9.7, 0.95, 1.4), "fin_t" if i % 2 else "fin") for i, x in enumerate(X)]
        out += [(arch(x, g + 5.95, 1.1, 2.1), "fin_a") for x in X]
        if not self.free(s):
            return out
        for i, x in enumerate(X):
            if q is not None and abs(x - q) < 2.6:
                continue
            if yard and i == n // 2 and s.L > 12:
                out.append((rect(x, g + 0.35, 1.05, 2.5), "porta_g"))
            elif yard and i % 3 == 0 and s.L > 12:
                out.append((arch(x, g + 2.0, 1.5, 2.8), "vetrata_i"))
            elif main and i == n // 2:
                out.append((arch(x, g + 0.25, 1.45, 2.9), "porta_n"))
            else:
                out.append((rect(x, g + (1.4 if not yard else 2.1), 0.95, 1.9), "grata"))
        if q is not None:
            out.append((arch(q, g - 0.05, 2 * self.PASS[1], 3.6), None))
        return [o for o in out if o[1] is None or q is None or abs(o[0].centroid.x - q) > 2.5 or o[0].bounds[1] > g + 5]

    def dress(self, m, d, A, s, shape, ops, g, main):
        if s.L < 5 or not self.free(s):
            return
        for q, c in ops:                                          # shutters of the round-headed windows
            if c == "fin_a":
                x0, z0, x1, z1 = q.bounds
                for a in (x0 - 0.12 - 0.52, x1 + 0.12):
                    s.box(d, a, a + 0.52, z0, z1 - 0.1, self.SHUT, 0.06, 0.01, METAL)
                    s.fill(d, A, "anta", box(a, z0, a + 0.52, z1 - 0.1), 0.066, TINTA, col=self.SHUT)
            elif c is None:                                       # the frame of the archway
                x = q.centroid.x
                s.archivolt(d, x, g - 0.05, 2 * self.PASS[1], 3.6, pl((206, 208, 200)), 0.5, 0.05, key=False, foot=1.85)
        if self.yard(s):
            self.base(d, s, shape, ops, 1.75, (228, 228, 222))
            return
        self.base(d, s, shape, ops, 4.3, (184, 182, 170))
        grooves(d, s, shape, ops, g, 4.1, 0.55, (138, 136, 126), 0.045)
        for z, h in ((g + 4.3, 0.24), (g + 5.45, 0.16), (g + 9.2, 0.2)):
            if shape.contains(box(0.2, z, s.L - 0.2, z + h)):
                band(d, s, z, h, (230, 226, 212), 0.09)
        self.corner(d, s, (228, 222, 206))
        for q, c in ops:
            if c == "porta_n":
                x = q.centroid.x
                s.archivolt(d, x, g + 0.25, 1.45, 2.9, hue(SMOOTH, (178, 176, 168)), 0.26, 0.1, foot=1.6)
                cz.balcony(m, d, A, s, x - 1.6, x + 1.6, g + 5.05, 1.05, 1.0, slab=(190, 186, 174), panel=IRON, rail=True)

    def passage(self, m, d, A):
        """The vaulted way between the two archways, its cobbles rising to the yard."""
        Sd = [s for s in gk.sides(self.P) if self.gate(s) is not None and s.L > 5]
        a = max(Sd, key=lambda s: s.uv(s.L / 2)[1])
        b = min((s for s in Sd if s is not a and s.uv(self.gate(s))[1] > -70), key=lambda s: abs(s.uv(self.gate(s))[1] - a.uv(self.gate(a))[1]))
        h = self.PASS[1]
        p, q = a.uv(self.gate(a)), b.uv(self.gate(b))
        t = (q - p) / np.hypot(*(q - p))
        e = np.array([-t[1], t[0]])
        L = float(np.hypot(*(q - p)))
        za, zb = (max(self.g(*s.uv(x, 0.5)) for x in (0.3, s.L / 2, s.L - 0.3)) for s in (a, b))
        k = arch(0.0, 0.0, 2 * h, 3.55, n=10)
        ring = [c for c in list(k.exterior.coords)[:-1]]
        ring = sorted(ring, key=lambda c: np.arctan2(c[1] - 1.0, c[0]))
        ring = [c for c in ring if c[1] > 1e-6]
        ring = [(h, -0.6)] + ring + [(-h, -0.6)]
        gm = za - 0.05
        for c, f in zip(ring[:-1], ring[1:]):
            mid = np.array([(c[0] + f[0]) / 2, (c[1] + f[1]) / 2 - 1.2])
            col = pl((222, 218, 206)) if mid[1] > 0.2 else pl((168, 170, 168))
            w = lambda o, y, z: (*(p + t * y + e * o), z)
            m.face(PLASTER, w(c[0], 0.0, gm + c[1]), w(c[0], L, zb - 0.05 + c[1]), w(f[0], L, zb - 0.05 + f[1]), w(f[0], 0.0, gm + f[1]), (*(-e * mid[0]), -mid[1]), col, 4.0)
        n = 6
        for i in range(n):
            y0, y1 = L * i / n, L * (i + 1) / n
            z = lambda y: max(self.g(*(p + t * y + e * o)) for o in (-h, 0, h)) + 0.03
            m.face("mp_kit_ciottoli", *[(*(p + t * y + e * o), z(y)) for y, o in ((y0, -h), (y0, h), (y1, h), (y1, -h))], (0, 0, 1), gk.hue("mp_kit_ciottoli", (140, 140, 128)), 2.4)


class CasaMattoni(Palazzo):
    """The beige house north of the baptistery: brown shutters, two low brick arches in the corner of its yard."""
    N, WALL, FRONT = 131, (230, 214, 184), (-0.13, -0.99)
    SHUT, FRAME = (92, 66, 54), ((214, 204, 184), 0.1, PLASTER)
    OPT = dict(over=0.85)

    def openings(self, s, g, main):
        if s.L < 3.5:
            return []
        n = max(1, round(s.L / 3.0))
        X = bays(s.L, n, 0.3)
        out = [(rect(x, g + 4.6, 0.95, 1.5), ("fin", "fin_t")[i % 2]) for i, x in enumerate(X)]
        if not self.free(s):
            return out
        if self.is_(s, (-0.25, -0.97)):
            return out + [(arch(x, g + 0.1, 1.7, 2.1), "arco") for x in bays(s.L, 2, 0.1)]
        return out + [(rect(X[0], g + 0.1, 1.0, 2.4), "porta_n") if main and i == 0 else (rect(x, g + 1.5, 0.85, 1.2), "fin_br") for i, x in enumerate(X)]

    def dress(self, m, d, A, s, shape, ops, g, main):
        for q, c in ops:
            if c == "arco":
                s.archivolt(d, q.centroid.x, g + 0.1, 1.7, 2.1, pl((186, 112, 84)), 0.26, 0.05, key=False)


SPECIAL = [Municipio, CasaMattone, Ciliegia, Caffe, Piazzetta, Rosa, CasaLunga, Ocra, CasaPortale, PalazzoLungo, Casa67, CasaVia, CasaParrocchiale, CasaMattoni]
CASE = SPECIAL + [type(f"Casa{n}", (House,), {"N": n}) for n in TABLE]
