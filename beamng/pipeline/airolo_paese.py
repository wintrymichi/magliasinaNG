"""The village of Airolo (step "airolo"): the houses along Via San Gottardo and Via della Stazione, each on its measured
outline and under its measured roof. What the photos show of each one (docs/airolo_foto.md) is a row of the table TABLE:
colours, windows, shutters, the ground floor from left to right, signs, awnings, balconies. One class draws them all.
The station square is in airolo_stazione.py. Every shop's name is a parody (michi: all company names).
"""
import cadenazzo_kit as cz
import gottardo_kit as gk
import numpy as np
import shapely
import stazioni_kit as sk
from airolo_kit import METAL, PIODE, SLATE, STONE, Casa, Side, Survey, box, from_roof
from airolo_portale import BETON, TINTA
from shapely.geometry import Polygon
from stazioni_kit import CUT, PLASTER, arch, pl, rect

FLOOR = 2.85               # m between two storeys, about
S, N, E, W = (0.17, -0.98), (-0.17, 0.98), (1, 0), (-1, 0)
SW, SE = (-0.4, -0.9), (0.4, -0.9)
GREY, GREEN, BROWN, RED, WHITE = (142, 146, 146), (58, 92, 70), (96, 68, 52), (138, 48, 42), (226, 226, 220)
CREAM, SAND = (232, 222, 196), (206, 194, 172)
IRON = (52, 54, 56)
# the ground floor's pieces: width, height, height over the ground, picture, round head
PIECES = {"v": (2.2, 1.9, 0.45, "vetrina", 0), "V": (3.3, 2.1, 0.35, "vetrina_l", 0), "p": (1.05, 2.3, 0.06, "porta_v", 0),
          "d": (1.1, 2.25, 0.06, "porta_l", 0), "D": (1.45, 2.6, 0.06, "porta_n", 1), "a": (1.5, 2.45, 0.06, "porta_l", 1),
          "A": (1.3, 2.1, 0.5, "arco", 1), "g": (2.6, 2.3, 0.04, "garage", 0), "G": (2.7, 2.6, 0.04, "portone", 1),
          "w": (0.95, 1.4, 0.95, "fin", 0), "W": (0.95, 1.3, 1.0, "grata", 0), "B": (2.6, 2.5, 0.05, "garage_b", 0), "-": (0.9, 0.1, 0, None, 0)}

# number of the house in airolo_case.json: (wall, shutters or None, where its front looks, ground floor, the rest)
TABLE = {
    # Via San Gottardo, the upper side from west to east
    272: ((226, 226, 218), GREY, S, "a A a A a", dict(sign=[("comunale", 3.6, 0.42, 0.5, 3.0)], base=(1.0, STONE), frame=STONE, flags=2)),
    310: ((206, 200, 186), GREY, S, "w d w", {}),
    375: ((222, 156, 104), (188, 190, 184), S, "w d w w", dict(balc=[(1, 0.36, 0.64, "rail")])),
    120: ((212, 200, 176), BROWN, S, "v p v", dict(over=1.0, sign=[("simone", 2.8, 0.5, 0.5, 2.75)], awn=[((226, 186, 52), 0.05, 0.95)], balc=[(1, 0.2, 0.8, "fiori")])),
    123: ((172, 142, 126), GREY, S, "v p", dict(base=(0.7, STONE))),
    382: ((204, 202, 190), None, S, "V", dict(base=(2.9, (112, 104, 96)))),
    129: ((212, 166, 164), (84, 112, 142), S, "w d w w", dict(base=(1.0, STONE), balc=[(1, 0.35, 0.66, "rail")])),
    155: ((224, 164, 112), GREY, S, "v D v", dict(over=0.8, base=(1.0, STONE), balc=[(1, 0.3, 0.7, "rail")], sign=[("giochi", 2.0, 0.42, 0.2, 2.7)])),
    383: ((224, 164, 112), GREY, S, "v p w", dict(base=(1.0, STONE))),
    106: ((232, 220, 168), BROWN, S, "V p", dict(sign=[("quota", 3.4, 0.55, 0.42, 2.75)], beach=True)),
    384: ((222, 214, 196), GREEN, S, "w d v", {}),
    109: ((206, 206, 200), GREY, S, "v p", dict(door=(204, 118, 56))),
    112: ((168, 164, 140), None, S, "V p", dict(base=(0.6, STONE))),
    187: ((204, 192, 170), (74, 62, 54), S, "v p v", dict(sign=[("angoletto", 2.6, 0.46, 0.5, 2.7)])),
    192: ((226, 224, 216), GREEN, S, "w v D v w", {}),
    140: ((172, 82, 66), (128, 140, 128), S, "w w w D w w w", dict(base=(1.5, STONE), quoins=STONE, frame=STONE, pitch=2.9)),
    30: ((208, 200, 184), None, S, "V p V V V", dict(sign=[("statto", 5.2, 0.6, 0.5, 2.9)], win=(1.5, 1.5), pitch=3.1)),
    156: ((220, 220, 214), GREY, SW, "W G W W", dict(base=(1.0, STONE), frame=STONE, balc=[(1, 0.36, 0.64, "rail")])),
    113: ((210, 182, 132), RED, S, "a w", dict(sign=[("atelier", 1.6, 0.36, 0.3, 2.65)])),
    385: ((190, 182, 166), BROWN, S, "v p v", {}),
    110: ((218, 176, 112), BROWN, S, "v p v", dict(base=(0.9, STONE), awn=[((142, 62, 46), 0.06, 0.94)], balc=[(0, 0.1, 0.9, "legno")])),
    317: ((186, 78, 84), WHITE, S, "v p v v", dict(base=(0.9, STONE))),
    358: ((226, 226, 220), (56, 56, 58), S, "w w d w", dict(balc=[(0, 0.3, 0.72, "rail")])),
    143: ((230, 220, 190), GREY, S, "V p V", dict(base=(0.8, (222, 192, 92)))),
    318: ((230, 220, 190), None, S, "V V p V", dict(base=(0.8, (222, 192, 92)), slab=1.4)),
    # the lower side
    309: ((212, 168, 164), GREEN, N, "w d w w", {}),
    235: ((206, 206, 200), GREY, N, "w w d w w", {}),
    376: (CREAM, (50, 74, 60), N, "w d w", dict(quoins=(202, 192, 172), balc=[(0, 0.2, 0.8, "rail", E), (1, 0.2, 0.8, "rail", E), (2, 0.2, 0.8, "rail", E)])),
    239: ((196, 188, 172), BROWN, N, "w d w G", {}),
    377: ((196, 188, 172), BROWN, N, "w d w", {}),
    240: ((196, 188, 172), BROWN, N, "g w d", {}),
    274: ((210, 208, 200), RED, N, "w a w w", {}),
    378: ((230, 214, 176), None, N, "v v D v", dict(base=(0.8, STONE), frame=(196, 184, 158), sign=[("tremolo", 6.4, 0.5, 0.5, 2.85)], hang="tremolo_b", pitch=2.9)),
    275: ((232, 212, 132), RED, N, "w a w", {}),
    276: ((214, 206, 190), GREEN, N, "w d w", {}),
    379: ((206, 176, 150), BROWN, N, "w d w", {}),
    433: ((222, 216, 200), GREEN, N, "d w", {}),
    277: ((230, 220, 194), RED, N, "w d w", {}),
    278: (SAND, BROWN, N, "V p V", dict(base=(2.9, (150, 90, 70)), sign=[("guglielmo", 3.4, 0.6, 0.5, 2.8)])),
    279: ((230, 218, 184), BROWN, N, "w a w", dict(quoins=(206, 194, 168))),
    432: ((226, 226, 220), RED, N, "w p v", dict(sign=[("alimentari", 1.9, 0.42, 0.7, 2.75)])),
    380: ((214, 200, 176), GREEN, N, "w w d w", dict(over=0.9)),
    280: ((232, 212, 140), (120, 136, 124), N, "w d w", {}),
    381: ((212, 184, 166), BROWN, N, "v p w", {}),
    281: ((212, 184, 166), BROWN, N, "v p v", {}),
    241: ((232, 200, 172), (110, 78, 60), N, "V p V V", dict(cornice=(150, 178, 194), sign=[("motto", 4.4, 0.8, 0.5, 2.9)],
                                                             balc=[(1, 0.2, 0.8, "rail"), (0, 0.2, 0.8, "rail", E), (1, 0.2, 0.8, "rail", E)])),
    # where the two streets meet
    28: ((230, 214, 146), (206, 204, 186), N, "W W a W W", dict(base=(3.1, (226, 222, 210)), quoins=(226, 222, 210), flags=2, pitch=3.0)),
    44: ((160, 208, 180), None, S, "V p V", dict(blind=True, sign=[("buffa", 4.2, 0.55, 0.5, 2.9)], slab=1.6, balc=[(0, 0.6, 0.95, "muro"), (1, 0.6, 0.95, "muro")])),
    34: ((214, 164, 156), (128, 146, 158), S, "w p v w w v p", dict(sign=[("borello", 2.6, 0.55, 0.2, 2.75), ("cinema", 3.4, 0.55, 0.8, 2.75)],
                                                                   balc=[(0, 0.4, 0.62, "rail"), (1, 0.4, 0.62, "rail")])),
    91: ((206, 156, 146), None, S, "g v g", {}),
    60: ((230, 220, 180), None, S, "g g", {}),
    # Via della Stazione from west to east
    1: ((230, 230, 224), GREY, S, "V p V V v", dict(sign=[("forno", 5.6, 0.62, 0.55, 9.2)], hang="hotel", base=(0.6, STONE), balc=[(1, 0.62, 0.95, "rail")])),
    57: ((206, 202, 192), None, S, "V p V v p V V p V V p V", dict(slab=2.2, sign=[("cristallo", 4.0, 0.62, 0.1, 2.75), ("dennar", 3.6, 0.7, 0.4, 2.7),
                                   ("statto", 4.4, 0.55, 0.66, 2.75), ("pub", 3.2, 0.62, 0.89, 2.75)], awn=[((64, 104, 158), 0.3, 0.52), ((176, 40, 40), 0.78, 0.99)])),
    273: ((230, 224, 206), GREY, S, "v p V V p v", dict(sign=[("alpi", 6.0, 0.7, 0.6, 8.6)], base=(0.6, STONE))),
    85: ((222, 138, 66), GREY, S, "w V p V w", dict(base=(0.7, STONE), balc=[(1, 0.32, 0.68, "rail"), (0, 0.4, 0.6, "rail")])),
    98: ((166, 60, 50), (120, 60, 50), SE, "v p", {}),
    22: ((230, 222, 200), BROWN, SE, "v p v", dict(sign=[("caffe", 5.2, 0.5, 0.5, 5.6)], awn=[((38, 122, 108), 0.04, 0.96)], balc=[(1, 0.32, 0.62, "rail")])),
    81: ((160, 142, 104), GREY, SE, "V p v", dict(base=(0.8, (206, 160, 150)), balc=[(1, 0.3, 0.7, "rail")])),
    27: ((186, 138, 84), RED, SE, "v p w", dict(sign=[("panetteria", 3.6, 0.9, 0.5, 2.7)])),
    71: ((208, 190, 156), GREY, SE, "w - w", dict(sign=[("bacheca", 2.0, 1.1, 0.5, 1.1)], base=(0.5, STONE))),
    387: ((198, 166, 118), BROWN, SE, "w p w", dict(hang="birra", balc=[(0, 0.05, 0.4, "rail"), (1, 0.05, 0.4, "rail"), (2, 0.05, 0.4, "rail")])),
    234: ((238, 164, 118), None, SE, "W V p", dict(sign=[("raiffeison", 3.8, 0.55, 0.5, 2.9)], win=(1.5, 1.2), pitch=2.9, balc=[(0, 0.2, 0.8, "muro")])),
    12: ((160, 158, 152), None, SE, "V V p V V", dict(mat=BETON, win=(0.8, 0.8), pitch=1.8, sign=[("coup", 3.0, 1.0, 0.5, 8.0)], roof=(PLASTER, (150, 148, 142)))),
    196: ((160, 158, 152), None, SE, "V p V", dict(mat=BETON, win=(0.8, 0.8), pitch=1.8, roof=(PLASTER, (150, 148, 142)))),
    2: ((160, 158, 152), None, SE, "- B - B", dict(mat=BETON, win=(0.7, 0.7), pitch=2.0, roof=(PLASTER, (150, 148, 142)))),
    257: ((172, 200, 220), (112, 134, 156), W, "g g g", dict(garage=N, base=(3.0, (150, 158, 160)), frame=(206, 212, 214), over=0.7)),
    18: ((206, 184, 188), BROWN, N, "w w w", dict(base=(0.6, STONE))),
    47: ((232, 216, 158), GREY, N, "V p v w w", dict(sign=[("scuole", 3.6, 0.36, 0.7, 2.9)], base=(0.9, STONE))),
    5: ((222, 164, 140), (48, 82, 64), N, "w w d w w", dict(base=(0.8, STONE))),
    50: ((222, 186, 162), (40, 82, 60), N, "v d", dict(over=0.8, sign=[("pavimenti", 2.4, 0.8, 0.3, 2.6)], base=(0.5, (150, 84, 76)))),
    386: ((222, 186, 162), (40, 82, 60), N, "p w", dict(base=(0.5, (150, 84, 76)))),
    333: ((206, 136, 74), (92, 62, 46), W, "w w w", dict(base=(0.5, STONE))),
}
ROOFS = {**dict.fromkeys((272, 310, 375, 120, 140, 28, 34, 5, 47, 18, 156, 333, 1, 273, 85, 257, 235, 241, 192), (SLATE, (106, 104, 102))),
         **dict.fromkeys((27, 71, 387, 110, 385, 81), (SLATE, (124, 108, 98)))}


def ridge(P, ze, zr, along=(1.0, 0.0)):
    return P, lambda: gk.gable(P, along, ze, zr, 0.0)


def hipped(P, ze, k):
    return P, lambda: gk.eaves(P, ze, k, 0.0)


def flat(P, z):
    return P, lambda: gk.Roof(P, [(P[0], P[1], z, 0.0)], 0.0)


# Houses whose outline in the map is not the one the survey measured, or that are several blocks of unlike height: their
# blocks by hand from the height model (frame of airolo_kit): (number, block): (outline, roof), what the block changes
# in the row of the table. The first block of a house stands for it in the plan.
BLOCKS = {
    241: [(*ridge([(121.3, 27.5), (135.2, 27.2), (135.6, 51.5), (124.0, 51.5), (124.0, 45.0), (121.3, 45.2)], 1175.0, 1178.6, (0.01, 1.0)),
           dict(front=S, ground="w d w w")),
          (*ridge([(120.3, 51.3), (136.0, 50.2), (136.2, 59.6), (121.4, 61.4)], 1175.6, 1178.6, (1.0, -0.1)), {}),
          (*flat([(135.4, 27.2), (139.0, 27.2), (140.4, 59.2), (136.2, 59.6)], 1163.9), dict(front=E, ground="V V p V V", bare=True, over=0.0))],
    273: [(*hipped([(-16.3, -45.2), (7.0, -45.5), (7.0, -34.3), (-16.2, -33.4)], 1155.4, 0.58), dict(ground="", sign=[("alpi", 6.0, 0.7, 0.6, 7.2)], awn=())),
          (*flat([(-8.4, -55.8), (-4.2, -55.8), (-4.2, -48.3), (13.4, -48.3), (13.4, -37.2), (7.0, -37.2), (7.0, -45.4), (-8.4, -45.4)], 1146.95),
           dict(ground="V p V V V", bare=True, over=0.3, base=(0.6, STONE), sign=[("chicco", 5.0, 0.62, 0.4, 2.85)], awn=[((230, 196, 40), 0.05, 0.95)])),
          (*flat([(13.4, -48.4), (24.5, -48.4), (24.5, -26.4), (13.4, -26.4)], 1147.8), dict(ground="V p V", bare=True, over=0.3, base=(0.6, STONE)))],
    44: [(*flat([(200.1, 28.9), (211.4, 27.0), (214.1, 43.6), (202.8, 45.5)], 1175.1), dict(ground="", sign=())),
         (*flat([(199.3, 24.4), (210.5, 22.6), (211.4, 27.0), (200.1, 28.9)], 1166.2), dict(balc=[(0, 0.55, 0.95, "muro")]))],
    34: [(*hipped([(213.1, 29.3), (226.4, 27.2), (228.5, 41.9), (215.5, 44.1)], 1174.7, 0.47), dict(ground="", sign=())),
         (*flat([(213.2, 23.2), (232.2, 19.9), (235.5, 39.6), (228.3, 40.7), (226.4, 27.2), (213.1, 29.3)], 1166.6), dict(balc=[]))],
    1: [(*ridge([(-120.9, -48.7), (-107.4, -48.7), (-107.4, -35.0), (-120.9, -34.6)], 1152.9, 1157.4), dict(ground="V p V")),
        (*ridge([(-107.4, -48.7), (-97.8, -48.6), (-97.7, -36.6), (-107.4, -36.6)], 1152.4, 1155.9, (0.0, 1.0)), dict(ground="", sign=(), balc=[], hang=None))],
    240: [(*ridge([(5.2, 70.9), (14.6, 69.4), (15.9, 77.6), (6.5, 79.2)], 1178.4, 1180.4, (1.0, -0.15)), {})],
    27: [(*ridge([(82.0, -32.2), (89.4, -32.1), (89.4, -20.8), (82.0, -20.8)], 1159.9, 1162.4, (0.0, 1.0)), {})],
}
MORE_OLD = {44: [(198.0, 18.0), (213.4, 18.0), (213.4, 25.0), (198.0, 25.0)], 234: [(118.0, -12.0), (134.0, -12.0), (134.0, 3.0), (118.0, 3.0)],
            92: [(80.5, -69.0), (108.0, -69.0), (108.0, -51.0), (80.5, -51.0)], 257: [(114.5, -54.0), (124.0, -54.0), (124.0, -37.0), (114.5, -37.0)], 273: [(9.0, -50.5), (28.0, -50.5), (28.0, -25.0), (9.0, -25.0)]}      # porches and roofs of the survey that reach further than the outline
ROOF_FLAT = (PLASTER, (138, 136, 130))


def soft(c, grey=0.16, up=0.12):
    """A wall's colour as the sun of the level needs it: the photos' colours come out louder and darker than they are."""
    c = np.asarray(c, float)
    c = c + (c @ (0.3, 0.59, 0.11) - c) * grey
    return tuple(int(x) for x in c + (255 - c) * up)


class House(Casa):
    """One row of the table. Another village is a subclass with its own V, TABLE, BLOCKS, MORE_OLD, ROOFS (biasca_paese.py)."""

    KEY, BLOCK = None, None             # the row of the table; the block of a house of several
    TABLE, BLOCKS, MORE_OLD, ROOFS = TABLE, BLOCKS, MORE_OLD, ROOFS

    def __init__(self):
        k = self.KEY or self.N
        self.wall, self.shut, self.front, self.ground, o = self.TABLE[k]
        self.o = dict(o)
        self.sisters = []
        if self.BLOCK is not None:
            P, roof, change = self.BLOCKS[k][self.BLOCK]
            if change.get("bare"):                                # a low block has none of the signs of the tall one
                self.o = {q: v for q, v in o.items() if q in ("mat", "win", "base")}
            self.o.update(change)
            self.front, self.ground = change.get("front", self.front), change.get("ground", self.ground)
        self.wall = soft(self.wall)
        self.OVER = self.o.get("over", 0.45)
        super().__init__()
        if self.BLOCK is not None:
            case = self.V.data()["case"]
            others = [Polygon(self.V.uv(*q["poly"])) for n, q in case.items() if n != str(k) and n not in self.V.canopies]
            self.P = gk.ccw(P)
            self.OLD = [self.V.uv(*case[str(k)]["poly"])]
            self.near = shapely.unary_union([q for q in others if q.distance(Polygon(self.P)) < 3.0])
            self.roof = from_roof(roof(), self.OVER, self.near)
            self.cheeks = np.zeros((0, 3, 3))
            self.sisters = [from_roof(r()) for i, (_, r, _) in enumerate(self.BLOCKS[k]) if i != self.BLOCK]
        for n, q in self.V.data()["case"].items():                       # a wall has windows over the roof of a lower neighbour
            if n != str(k) and n not in self.V.canopies and Polygon(self.V.uv(*q["poly"])).distance(Polygon(self.P)) < 3.0:
                if int(n) in self.BLOCKS:
                    self.sisters += [from_roof(r()) for _, r, _ in self.BLOCKS[int(n)]]
                else:
                    self.sisters.append(Survey(np.asarray(q["roof"], float).reshape(-1, 3, 3) - (*self.V.origin, 0.0)))

    def outline(self):
        if self.BLOCK is None:
            if self.N in self.MORE_OLD:
                self.OLD = [self.MORE_OLD[self.N]]
            return super().outline()
        case = self.V.data()["case"]
        k = self.KEY or self.N
        o = shapely.unary_union([Polygon(q).buffer(1.1) for q in (self.P, self.OLD[0])] + ([Polygon(self.MORE_OLD[k])] if k in self.MORE_OLD else []))
        keep = [Polygon(self.V.uv(*q["poly"])).buffer(0.12) for n, q in case.items() if n != str(k) and int(n) not in self.V.made]
        return o.difference(shapely.unary_union(keep))

    def over(self, p):
        """The height of the roof of another block or of a neighbour over the plan point p."""
        return max((z for z in (r.z(p) for r in self.sisters) if z is not None), default=-9e9)

    def draw(self, m, d, A):
        o, P = self.o, self.P
        mat = o.get("mat", PLASTER)
        z0 = self.foot(P)
        Sd = gk.sides(P)
        look = lambda s, f: s.n @ (np.asarray(f, float) / np.hypot(*f))
        main = max(Sd, key=lambda s: s.L * (look(s, self.front) > 0.7) * (0.2 + self.free(s)))
        tops = [(min(self.roof.near(s, x * s.L) or 9e9 for x in (0.08, 0.92)), s.L) for s in Sd if s.L > 2.0]
        tops = sorted(t for t in tops if t[0] < 9e8)
        w = np.cumsum([t[1] for t in tops])
        self.eaves = ev = tops[int(np.searchsorted(w, w[-1] / 2))][0]
        self.gmax = gm = max(self.g(*main.uv(x, 0.5)) for x in np.linspace(0.3, main.L - 0.3, 5))
        self.w, self.h = o.get("win", (0.95, 1.45))
        span = ev - 0.55 - self.h - (gm + 3.6)                    # from the lowest sill over the ground floor to the top one
        n = max(0, int(round(span / FLOOR)))
        fl = float(np.clip(span / n, 2.5, 3.3)) if n else FLOOR
        self.sills = [ev - 0.55 - self.h - i * fl for i in range(12)]
        for s in Sd:
            shape = self.roof.under(s, z0)
            if shape is None or not shape.is_valid or s.L < 0.05:
                continue
            self.side(m, d, A, s, shape, s is main, mat, look)
        c, rm = o.get("cornice"), o.get("roof") or self.ROOFS.get(self.KEY or self.N, (PIODE, (150, 146, 138)))
        self.roof.build(m, *(ROOF_FLAT if np.ptp(self.roof.T[..., 2]) < 0.1 else rm), trim=c or (92, 78, 66), soffit=c or (128, 112, 98))
        for s in self.roof.risers():                              # the upper storeys that stand on a lower roof
            shape = self.roof.between(s)
            if shape is not None:
                for q in sk._polys(shape):
                    self.upper(m, d, A, s, q, mat)
        self.dormers(m, d, self.wall)
        self.top(m, d, main, z0)

    def side(self, m, d, A, s, shape, main, mat, look):
        o = self.o
        street = look(s, self.front) > 0.7
        ops, shuts = [], ("fin", "fin_b", "fin_t")
        hi = shape.bounds[3]
        cells = o.get("cells") or (("fin_r", "fin_r", "fin_r2") if o.get("blind") else ("fin", "fin_t", "fin", "fin_b"))
        low = self.gmax + 2.95 if main else -9e9
        code = self.ground.split() if main else []
        if "garage" in o and look(s, o["garage"]) > 0.7 and s.L > 8:
            code, low = "g g g g".split(), max(self.g(*s.uv(x, 0.5)) for x in (1, s.L - 1)) + 2.95
        if s.L > 2.3:
            pitch = max(o.get("pitch", 2.45), 2 * self.w + 0.3 if self.shut else self.w + 0.8)
            n = max(1, int((s.L - 0.5) / pitch))
            X = [(i + 0.5) * s.L / n for i in range(n)]
            balc = [b for b in o.get("balc", ()) if (main if len(b) == 4 else look(s, b[4]) > 0.7 and s.L > 5)]
            for j, x in enumerate(X):
                gz = max(max(self.g(*s.uv(x + q, 0.4)), self.over(s.uv(x + q, 0.4))) for q in (-0.4, 0, 0.4))
                for i, z in enumerate(self.sills):
                    if z < max(low, gz + 0.7):
                        break
                    r, c = rect(x, z, self.w, self.h), cells[(i * 5 + j * 3 + int(s.L * 7)) % len(cells)]
                    if any(b[0] == i and b[1] * s.L < x < b[2] * s.L for b in balc):
                        r = rect(x, z - 0.88, self.w, self.h + 0.88)
                        c = "portafin"
                    ops.append((r, c))
            if hi > self.eaves + 2.3:                             # a window or two under the gable
                x = shape.exterior.coords[int(np.argmax([p[1] for p in shape.exterior.coords]))][0]
                for q in ((-1.1, 1.1) if hi > self.eaves + 3.4 else (0.0,)):
                    ops.append((rect(x + q, self.eaves + 0.45, 0.75, 1.05), "fin_p"))
            for b in balc:
                self.balcony(m, d, A, s, b, self.sills[b[0]] - 0.88)
        doors = self.street(s, code)
        ops += doors
        ops = [q for q in ops if q[1] is None or q[1] in dict(doors).values() or shape.buffer(-0.14).contains(q[0])]
        ops = [q for q in ops if q[1] and shape.buffer(0.001).intersection(q[0]).area > 0.98 * q[0].area]
        fr = o.get("frame")
        gk.wall(m, d, A, s, shape, ops, self.wall, mat, reveal=0.2, frame=(fr, 0.13, PLASTER) if fr and (street or main) else None,
                sills=None if fr and (street or main) else (196, 190, 180) if street or main else None)
        if self.shut:
            self.shutters(d, A, s, [g for g, c in ops if c in shuts or c == "portafin"], 0.13 if fr and (street or main) else 0.0)
        if o.get("base") and self.free(s):
            self.base(d, s, shape, ops, *o["base"])
        if o.get("quoins") and (street or s.L > 5):
            self.corner(d, s, o["quoins"])
        self.extra(m, d, A, s, shape, ops, main)
        if main:
            self.trade(m, d, A, s)

    def extra(self, m, d, A, s, shape, ops, main):
        """What a village's own houses add to a finished wall."""

    def upper(self, m, d, A, s, shape, mat):
        """A wall over a lower roof: plaster, with the windows of its storeys when it is high enough."""
        ops = []
        top = self.roof.z(s.uv(s.L / 2, -0.15), shape.bounds[3])
        if s.L > 2.4 and shape.bounds[3] - shape.bounds[1] > 2.3:
            pitch = max(self.o.get("pitch", 2.45), 2 * self.w + 0.3 if self.shut else self.w + 0.8)
            n = max(1, int((s.L - 0.5) / pitch))
            for i in range(n):
                x = (i + 0.5) * s.L / n
                for k in range(6):
                    r = rect(x, top - 0.5 - self.h - k * FLOOR, self.w, self.h)
                    if not shape.buffer(-0.25).contains(r):
                        break
                    ops.append((r, ("fin", "fin_t", "fin_b")[(i + k) % 3]))
        gk.wall(m, d, A, s, shape, ops, self.wall, mat, reveal=0.2, sills=(196, 190, 180))
        if self.shut:
            self.shutters(d, A, s, [g for g, _ in ops], 0.0)

    def street(self, s, code):
        """The ground floor of the front, from left to right."""
        W = [PIECES[c][0] for c in code]
        if not W:
            return []
        k = min(1.0, (s.L - 0.35 * (len(W) + 1)) / sum(W))
        gap = (s.L - k * sum(W)) / (len(W) + 1)
        x, out = gap, []
        for c, w in zip(code, W):
            _, h, up, cell, round_ = PIECES[c]
            w *= k
            q = [self.g(*s.uv(x + t * w, 0.4)) for t in (0, 0.5, 1)]
            if cell and self.free(s, x + w / 2) and self.over(s.uv(x + w / 2, 0.4)) < q[1]:
                z = (max(q) if up > 0.2 else q[1]) + up
                z1 = min(max(q) + up + h, self.gmax + 2.75)
                if c == "w":
                    cell = "fin"
                if z1 - z > 0.8:
                    out.append(((arch if round_ else rect)(x + w / 2, z, w, z1 - z), cell))
            x += w + gap
        return out

    def shutters(self, d, A, s, holes, f):
        for g in holes:
            x0, z0, x1, z1 = g.bounds
            w = (x1 - x0) / 2
            for a in (x0 - f - w, x1 + f):
                if a > 0.04 and a + w < s.L - 0.04:
                    s.box(d, a, a + w, z0 - 0.03, z1 + 0.03, self.shut, 0.06, 0.01, METAL)
                    s.fill(d, A, "anta", box(a, z0 - 0.03, a + w, z1 + 0.03), 0.066, TINTA, col=self.shut)

    def base(self, d, s, shape, ops, h, col):
        x = np.linspace(0, s.L, max(2, int(s.L / 2.5) + 1))
        z = [self.g(*s.uv(t, 0.4)) for t in x]
        if h > 2.0:                                               # a whole ground floor keeps one height
            z = [max(z)] * len(z)
        q = Polygon([(0, min(z) - 0.8), (s.L, min(z) - 0.8)] + [(a, b + h) for a, b in zip(x[::-1], z[::-1])]).buffer(0)
        q = q.intersection(shape)
        for g, _ in ops:
            q = q.difference(g)
        if not q.is_empty:
            s.plate(d, q, pl(col), 0.0, 0.035)

    def corner(self, d, s, col):
        """Quoins at both ends of the side, long and short in turn."""
        z = self.gmax if self.gmax < self.eaves else self.eaves - 3
        i = 0
        while z < self.eaves - 0.5:
            w = 0.62 if i % 2 else 0.42
            for a in (0.0, s.L - w):
                s.box(d, a, a + w, z + 0.02, z + 0.44, pl(col), 0.04)
            z, i = z + 0.46, i + 1

    def balcony(self, m, d, A, s, b, z):
        x0, x1, kind = b[1] * s.L, b[2] * s.L, b[3]
        if z < self.g(*s.uv((x0 + x1) / 2, 1.0)) + 2.3:
            return
        cz.balcony(m, d, A, s, x0, x1, z, 1.05, 1.0, slab=(196, 192, 184), panel={"legno": (112, 78, 56), "muro": self.wall}.get(kind, IRON),
                   rail=kind in ("rail", "fiori"))
        if kind == "fiori":
            n = max(2, int(x1 - x0))
            for i in range(n):
                a = x0 + (i + 0.08) * (x1 - x0) / n
                s.box(d, a, a + 0.84 * (x1 - x0) / n, z + 0.8, z + 1.0, (110, 66, 48), 1.24, 1.04, METAL)
                s.fill(d, A, "fiori", box(a, z + 0.72, a + 0.84 * (x1 - x0) / n, z + 1.24), 1.26, CUT)

    def trade(self, m, d, A, s):
        """Signs, awnings, the slab over the shops, flags."""
        o, gm = self.o, self.gmax
        for cell, w, h, x, up in o.get("sign", ()):
            cz.flat_sign(m, d, A, s, float(np.clip(x * s.L, w / 2 + 0.1, max(w / 2 + 0.1, s.L - w / 2 - 0.1))), gm + up, min(w, s.L - 0.2), h, cell, 0.1)
        for col, a, b in o.get("awn", ()):
            cz.awning(d, s, a * s.L, b * s.L, gm + 2.72, 1.25, 0.5, col)
        if o.get("slab"):
            s.box(m, 0.0, s.L, gm + 3.42, gm + 3.62, pl((214, 210, 200)), o["slab"], 0.0)
        if o.get("hang"):
            a = s.uv(0.35, 0.0)
            c = A.cells[o["hang"]]
            asp = (c[3] - c[1]) / (c[2] - c[0])
            w = 0.85 if asp < 2 else 0.62
            p = [a + s.n * 0.12, a + s.n * (0.12 + w)]
            z = gm + 3.1
            for q, r in ((p, 1), (p[::-1], -1)):
                t = Side(*q)
                t.box(m, 0, w, z, z + w * asp, IRON, 0.05, 0.0, METAL)
                t.fill(d, A, o["hang"], box(0.02, z + 0.02, w - 0.02, z + w * asp - 0.02), 0.058)
            d.tube(METAL, [d.F.W(*a, z + w * asp + 0.06), d.F.W(*(a + s.n * (0.2 + w)), z + w * asp + 0.06)], 0.02, IRON, 6)
        for i in range(o.get("flags", 0)):
            x = s.L * (0.44 + 0.12 * i)
            z = gm + 4.6
            a, b = s.uv(x, 0.05), s.uv(x, 1.5)
            d.tube(METAL, [d.F.W(*a, z), d.F.W(*b, z + 1.5)], 0.025, (226, 228, 230), 6)
            t = Side(s.uv(x, 0.45), s.uv(x, 1.4))
            for q, k in ((t, 1), (Side(t.b, t.a), 0)):
                q.fill(d, A, "bandiera_ch" if i else "bandiera_ti", box(0, z - 0.1, 0.95, z + 0.85), 0.01 * k)
        if o.get("beach"):
            for x in (0.6, s.L - 0.6):
                p = s.uv(x, 1.0)
                g = self.g(*p)
                d.tube(METAL, [d.F.W(*p, g), d.F.W(*p, g + 2.6)], 0.02, IRON, 6)
                t = Side(p, p + s.d * 0.55)
                for q in (t, Side(t.b, t.a)):
                    q.panel(d, "mp_kit_tenda", box(0.02, g + 0.6, 0.55, g + 2.55), (226, 128, 40), 0.005)

    def top(self, m, d, main, z0):
        """Gutters, down pipes, chimneys."""
        zz = self.roof.T[..., 2]
        for (a, b, pln) in self.roof.loops():
            e = (b - a)[:2]
            L = float(np.hypot(*e))
            if L < 2.0 or abs(a[2] - b[2]) > 0.12 * L or max(a[2], b[2]) > np.median(zz) + 0.8:
                continue
            mid = (a + b)[:2] / 2
            o = np.array([e[1], -e[0]]) / L
            over = self.roof.reach(mid, o, pln)
            o = o * (over + 0.05)
            if self.blocked(mid + o) or self.roof.z(mid + o) is not None:
                continue
            d.tube(METAL, [d.F.W(*(p[:2] + o), p[2] - max(0.2, float(np.hypot(*pln[:2])) * over)) for p in (a, b)], 0.065, (112, 92, 78), 6)
        for x in (0.14, main.L - 0.14):
            if self.free(main, x) and main.L > 4:
                g = self.g(*main.uv(x, 0.3))
                z = self.roof.z(main.uv(x, -0.1), self.eaves)
                cz.downpipe(d, main, x, g, min(z, self.eaves) - 0.2, (112, 92, 78))
        if zz.max() - zz.min() < 1.0 or self.o.get("mat") == BETON:
            return
        T = self.roof.T
        i = int(np.argmax(T[..., 2].max(1)))
        c = np.array(Polygon(self.P).centroid.coords[0])
        r = T[i][int(np.argmax(T[i][:, 2]))][:2]
        for k, t in enumerate((0.25, 0.8)[:1 + (Polygon(self.P).area > 110)]):
            p = r + (c - r) * t + np.array([0.7, 0.4]) * (1 - 2 * k)
            z = self.roof.z(p)
            if z is not None and Polygon(self.P).buffer(-0.6).contains(shapely.Point(p)):
                gk.chimney(m, *p, z - 0.6, max(z + 0.9, zz.max() + 0.35), 0.55, 0.7, (186, 176, 162))

    def blocked(self, p):
        return self.near.contains(shapely.Point(p))


def blocks(cls, n):
    """The classes of the blocks of the house n: only the first one stands for it in the plan."""
    return [type(f"{cls.__name__}{n}_{i}", (cls,), {"N": n if i == 0 else None, "KEY": n, "BLOCK": i}) for i in range(len(cls.BLOCKS[n]))]


CASE = [c for n in TABLE for c in (blocks(House, n) if n in BLOCKS else [type(f"Casa{n}", (House,), {"N": n})])]
