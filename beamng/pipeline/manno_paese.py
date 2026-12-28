"""The old core of Manno (step "manno"): 98 houses on their measured outlines, under their measured roofs (dati/manno_case.json), and the
chapel of San Rocco. The colours of the roofs are read from the 10 cm aerial photo. No free street photo of these lanes exists: the
walls, the shutters, the windows and the doors are GUESSED in the manner of the villages of the Vedeggio valley (docs/manno_foto.md). A row is
to be corrected here as soon as somebody has a photo. House 253 keeps the front of its grotto (step "ristoranti").
"""
import cadenazzo_kit as cz
import gottardo_kit as gk
import numpy as np
import stazioni_kit as sk
from airolo_kit import METAL, STONE, TILES, rect
from biasca_paese import House as _House
from biasca_paese import Palazzo as _Palazzo
from gottardo_kit import RUBBLE, SMOOTH, hue
from manno_kit import MANNO, tiles
from shapely.geometry import Point
from stazioni_kit import PLASTER, arch

CREMA, OCRA, ROSA, GRIGIO = (232, 220, 186), (222, 188, 126), (224, 186, 164), (188, 184, 174)
BIANCO, SABBIA, CALCE, SASSO = (236, 234, 226), (212, 196, 166), (218, 212, 198), (168, 160, 146)
GREEN, BROWN, GREY, OLIVE = (62, 92, 70), (96, 66, 48), (158, 160, 156), (104, 112, 78)

# number of the house in manno_case.json: (wall, shutters or None, where its front looks, ground floor from left to right, the rest)
TABLE = {
    14: (SABBIA, GREEN, (1.00, 0.01), "w w d w w", dict(base=(0.8, STONE), over=0.7)),
    65: (ROSA, BROWN, (-0.61, -0.79), "g d w", dict(over=0.6)),
    67: ((226, 204, 164), GREEN, (-0.66, 0.75), "w d w", dict(base=(0.8, STONE), frame=(214, 208, 196), over=0.6)),      # the house with the little tower
    69: (BIANCO, GREY, (0.99, -0.16), "w d w w", dict()),
    70: (ROSA, OLIVE, (0.97, -0.24), "g d w w", dict(base=(0.6, STONE), over=0.7)),
    71: ((232, 226, 212), BROWN, (-0.84, 0.55), "w D w", dict(base=(0.9, STONE), frame=(204, 198, 186), quoins=(208, 202, 190), sign=[("comunale", 3.4, 0.42, 0.5, 2.95)], flags=2, over=0.8)),   # Casa comunale, 1769
    72: (CREMA, GREY, (-0.80, 0.60), "w w a w", dict(balc=[(1, 0.3, 0.7, "legno")])),
    73: (BIANCO, BROWN, (0.83, -0.56), "w w a w", dict(base=(0.7, STONE))),
    74: (SASSO, None, (-0.88, 0.47), "w d", dict(mat=RUBBLE, win=(0.8, 1.1), over=0.7)),
    75: (CALCE, GREY, (0.16, 0.99), "w d w w", dict(frame=(214, 208, 196), balc=[(1, 0.5, 0.9, "rail")])),
    76: (SABBIA, GREEN, (0.99, -0.15), "w w d w", dict(base=(1.0, STONE), over=0.6)),
    77: (SABBIA, GREY, (0.16, 0.99), "w w d w", dict(base=(0.8, STONE), frame=(214, 208, 196), balc=[(0, 0.3, 0.7, "legno")], over=0.7)),
    78: (ROSA, None, (-0.99, -0.14), "w w d", dict(over=0.6)),
    80: (OCRA, BROWN, (-0.14, 0.99), "w d w", dict(over=0.6)),
    81: (SASSO, GREY, (0.83, -0.56), "w w d w", dict(mat=RUBBLE, win=(0.8, 1.1))),
    82: (BIANCO, GREY, (0.83, -0.56), "w w a w", dict(frame=(214, 208, 196), balc=[(0, 0.1, 0.5, "rail")], over=0.6)),
    83: (SASSO, None, (-0.76, 0.65), "w w a w", dict(mat=RUBBLE, win=(0.8, 1.1))),
    84: (OCRA, GREEN, (0.31, 0.95), "w w a w w", dict()),
    85: (CREMA, BROWN, (0.44, 0.90), "w a", dict(base=(0.7, STONE))),
    86: (GRIGIO, GREEN, (1.00, -0.01), "w d w", dict(base=(0.8, STONE), over=0.6)),
    87: (CREMA, GREY, (0.90, -0.43), "w d", dict(base=(0.8, STONE), over=0.7)),
    88: (CREMA, GREY, (-0.85, 0.52), "w a", dict(base=(0.6, STONE), over=0.6)),
    89: (SABBIA, BROWN, (0.11, 0.99), "w d w", dict(base=(0.7, STONE), balc=[(0, 0.3, 0.7, "legno")])),
    90: (ROSA, GREEN, (-0.25, -0.97), "g d w", dict(base=(0.8, STONE), over=0.7)),
    91: (CREMA, GREY, (0.32, 0.95), "g d w w", dict()),
    92: (GRIGIO, GREEN, (0.98, -0.21), "w a w", dict(over=0.7)),
    93: (CREMA, GREY, (-0.91, 0.41), "g d w w", dict(balc=[(1, 0.1, 0.4, "fiori")])),
    94: (CALCE, BROWN, (0.97, -0.25), "d w", dict(frame=(214, 208, 196), over=0.6)),
    95: (OCRA, GREY, (0.31, -0.95), "w a", dict(base=(0.6, STONE), over=0.6)),
    96: (GRIGIO, GREEN, (1.00, -0.02), "w w a w w", dict()),
    97: (SASSO, None, (-1.00, -0.06), "w d", dict(mat=RUBBLE, win=(0.8, 1.1))),
    98: (CREMA, GREEN, (0.64, -0.77), "w d", dict(base=(0.7, STONE))),
    99: (SASSO, None, (0.98, -0.18), "w d w", dict(mat=RUBBLE, win=(0.8, 1.1), balc=[(0, 0.5, 0.8, "legno")])),
    100: (BIANCO, OLIVE, (-1.00, -0.07), "g d w", dict(base=(0.8, STONE))),
    101: (CREMA, OLIVE, (0.94, -0.33), "g d w w", dict(base=(0.8, STONE))),
    102: (CREMA, GREEN, (0.56, 0.83), "w d w", dict(base=(1.0, STONE), frame=(214, 208, 196))),
    143: (SASSO, None, (-0.95, 0.32), "w a w", dict(mat=RUBBLE, win=(0.8, 1.1))),
    144: (OCRA, None, (0.06, 1.00), "g", dict()),
    146: (CALCE, OLIVE, (-0.68, 0.74), "w a w", dict(balc=[(1, 0.3, 0.6, "rail")], over=0.6)),
    149: (BIANCO, BROWN, (-0.99, 0.14), "w w a w", dict(base=(1.0, STONE), frame=(214, 208, 196), over=0.7)),
    150: (CREMA, BROWN, (-0.03, -1.00), "d w", dict()),
    208: (GRIGIO, None, (1.00, -0.06), "d", dict(base=(0.6, STONE))),
    209: (SASSO, GREEN, (-0.93, 0.38), "g d w", dict(mat=RUBBLE, win=(0.8, 1.1), balc=[(0, 0.5, 0.8, "rail")])),
    210: (SABBIA, BROWN, (-0.86, 0.51), "w d w w g", dict(over=0.7)),
    211: (SASSO, None, (-0.58, -0.82), "g d w", dict(mat=RUBBLE, win=(0.8, 1.1), balc=[(1, 0.5, 0.9, "fiori")], over=0.7)),
    212: (ROSA, GREEN, (0.88, -0.47), "g d w w", dict(base=(0.7, STONE), over=0.6)),
    213: (SASSO, None, (-0.25, 0.97), "w a", dict(mat=RUBBLE, win=(0.8, 1.1), over=0.6)),
    214: (OCRA, GREY, (-0.95, 0.32), "w a w", dict()),
    215: (CALCE, OLIVE, (-0.90, 0.43), "w a w", dict(balc=[(1, 0.5, 0.9, "rail")])),
    216: (OCRA, GREEN, (0.97, -0.24), "w d w w g", dict(frame=(214, 208, 196))),
    217: (SASSO, None, (0.89, -0.46), "g", dict(mat=RUBBLE, win=(0.8, 1.1))),
    218: (CREMA, None, (0.94, -0.34), "d", dict(over=0.6)),
    219: (ROSA, GREEN, (0.01, -1.00), "w a", dict()),
    220: (OCRA, GREEN, (-0.97, 0.26), "d w", dict(base=(0.6, STONE))),
    222: (GRIGIO, GREY, (0.95, -0.31), "w w d", dict(base=(0.8, STONE), over=0.7)),
    223: (SASSO, None, (-0.91, 0.41), "d w", dict(mat=RUBBLE, win=(0.8, 1.1))),
    224: (CREMA, GREY, (0.93, -0.36), "w d w w g", dict(base=(1.0, STONE))),
    225: (ROSA, None, (0.66, -0.75), "w d", dict()),
    226: (SABBIA, GREEN, (1.00, -0.09), "w d w w", dict(over=0.7)),
    227: (CREMA, BROWN, (1.00, 0.09), "w d w", dict(base=(0.6, STONE), balc=[(1, 0.3, 0.7, "legno")], over=0.7)),
    228: (SABBIA, BROWN, (0.96, -0.26), "w d", dict(balc=[(0, 0.3, 0.6, "fiori")])),
    229: (BIANCO, None, (-1.00, 0.04), "d", dict()),
    230: (SABBIA, GREEN, (0.94, 0.34), "g d w", dict(base=(0.8, STONE), over=0.7)),
    231: (SABBIA, BROWN, (-0.98, -0.19), "g", dict(base=(1.0, STONE), over=0.7)),
    232: (ROSA, BROWN, (0.13, -0.99), "g", dict(frame=(214, 208, 196), over=0.6)),
    233: (SABBIA, OLIVE, (0.30, -0.95), "w a w", dict(base=(0.6, STONE))),
    234: (CREMA, None, (0.19, -0.98), "d", dict(over=0.7)),
    235: (BIANCO, GREEN, (0.19, -0.98), "g", dict(base=(0.6, STONE), over=0.6)),
    236: (BIANCO, GREY, (1.00, -0.00), "w w d w w", dict(base=(0.8, STONE), balc=[(1, 0.1, 0.5, "rail")])),
    237: (CREMA, None, (-0.02, 1.00), "w a", dict(base=(0.8, STONE), over=0.6)),
    238: (BIANCO, GREEN, (1.00, -0.09), "g", dict(base=(0.7, STONE), over=0.6)),
    239: (OCRA, BROWN, (-0.91, 0.41), "w d", dict(base=(0.6, STONE))),
    240: (CREMA, None, (-0.40, -0.92), "w d w", dict(base=(0.7, STONE), over=0.7)),
    241: (CALCE, GREEN, (-0.43, -0.90), "w a", dict(base=(0.7, STONE))),
    242: (SASSO, BROWN, (0.96, -0.29), "d w", dict(mat=RUBBLE, win=(0.8, 1.1), over=0.6)),
    243: (ROSA, GREY, (0.95, -0.32), "g", dict(base=(0.8, STONE))),
    244: (SASSO, None, (-0.38, -0.93), "w w d w", dict(mat=RUBBLE, win=(0.8, 1.1))),
    245: (CREMA, GREEN, (0.97, -0.26), "g", dict(base=(0.8, STONE))),
    246: (ROSA, None, (-0.97, 0.26), "w a", dict(base=(0.7, STONE))),
    247: (SASSO, OLIVE, (0.93, -0.36), "g", dict(mat=RUBBLE, win=(0.8, 1.1))),
    248: (SASSO, None, (-0.97, 0.23), "w a", dict(mat=RUBBLE, win=(0.8, 1.1))),
    249: (CREMA, OLIVE, (0.96, -0.30), "w d", dict(base=(0.7, STONE))),
    250: (CALCE, OLIVE, (-0.44, -0.90), "w a", dict()),
    251: (ROSA, OLIVE, (-0.27, -0.96), "d w", dict()),
    252: (CREMA, GREEN, (-0.29, -0.96), "g", dict(frame=(214, 208, 196), over=0.6)),
    254: (SASSO, None, (-1.00, -0.01), "g", dict(mat=RUBBLE, win=(0.8, 1.1))),
    331: (SASSO, None, (0.93, -0.36), "d", dict(mat=RUBBLE, win=(0.8, 1.1))),
    335: (SASSO, None, (0.90, 0.43), "d", dict(mat=RUBBLE, win=(0.8, 1.1), over=0.6)),
    336: (CALCE, GREEN, (-0.97, 0.25), "d w", dict()),
    338: (SABBIA, GREY, (-0.88, 0.47), "d", dict(base=(1.0, STONE))),
    339: (CREMA, None, (0.49, 0.87), "d w", dict(base=(1.0, STONE))),
    341: (ROSA, GREEN, (-0.67, 0.74), "d", dict(base=(1.0, STONE), over=0.7)),
    342: (SASSO, None, (0.48, 0.88), "w d", dict(mat=RUBBLE, win=(0.8, 1.1), over=0.6)),
    345: (SASSO, None, (0.81, -0.59), "a", dict(mat=RUBBLE, win=(0.8, 1.1))),
    346: (ROSA, GREEN, (-0.95, 0.31), "w d w w", dict(balc=[(1, 0.5, 0.8, "legno")], over=0.7)),
    347: (CALCE, None, (0.84, -0.55), "d", dict(over=0.7)),
    363: (BIANCO, None, (-0.62, -0.78), "d w", dict(base=(0.7, STONE), over=0.6)),
    368: (CALCE, None, (-0.80, 0.60), "g d w w", dict(base=(0.7, STONE), frame=(214, 208, 196), over=0.7)),
}
# the roofs' colours in the aerial photo: old hand-made tiles, new ones, grey cement tiles
OLD_DARK, OLD, OLD_PALE = tiles((136, 118, 104)), tiles((156, 134, 118)), tiles((180, 158, 138))
NEW, NEW_PALE = tiles((188, 138, 110)), tiles((206, 160, 128))
CEMENT_DARK, CEMENT, CEMENT_PALE = tiles((106, 104, 102)), tiles((124, 121, 116)), tiles((150, 150, 148))
SEEN = {
    OLD: (14, 67, 72, 75, 84, 85, 90, 94, 144, 146, 208, 212, 216, 222, 223, 229, 233, 244, 251, 252, 345, 363),
    OLD_DARK: (65, 71, 73, 79, 82, 88, 89, 93, 95, 97, 99, 102, 150, 210, 215, 219, 227, 231, 234, 235, 236, 237, 238, 239, 243, 245, 254, 346, 368),
    OLD_PALE: (96, 342, 347),
    NEW: (86, 100, 149, 232), NEW_PALE: (74, 98, 101, 220, 335, 336),
    CEMENT_DARK: (69, 70, 83, 87, 143, 211, 218, 228, 241, 242, 338, 339, 341),
    CEMENT: (76, 77, 80, 81, 91, 92, 209, 214, 217, 224, 225, 226, 230, 240, 246, 247, 248, 249, 250, 331), CEMENT_PALE: (78, 213),
}
ROOFS = {n: (TILES, c) for c, N in SEEN.items() for n in N}


class House(_House):
    V, F = MANNO, MANNO.frame
    ZLO, ZHI = 285.0, 372.0
    TABLE, ROOFS = TABLE, ROOFS


class SanRocco(_Palazzo):
    """The chapel on Via San Rocco: a medieval nave, the choir of 1597 under the same row of roofs, altered in 1796."""
    V, F = MANNO, MANNO.frame
    ZLO, ZHI = 285.0, 372.0
    ROOFS = ROOFS
    N, WALL, FRONT = 79, (230, 224, 208), (-0.97, 0.24)
    OPT = dict(over=0.4, mat=PLASTER)

    def openings(self, s, g, main):
        top = min(self.eaves, g + 7.0)
        if main:
            x = s.L / 2
            return [(rect(x, g + 0.12, 1.35, 2.35), "porta_n"), (Point(x, top - 0.9).buffer(0.55), "oculo_m")] + [(rect(x + q, g + 1.1, 0.7, 0.95), "grata") for q in (-1.75, 1.75)]
        n = 3 if s.L > 12 else 2 if s.L > 8 else 0
        return [(arch((i + 0.5) * s.L / n, max(g + 1.9, top - 2.5), 0.75, 1.35), "bat_fin") for i in range(n)]

    def dress(self, m, d, A, s, shape, ops, g, main):
        self.base(d, s, shape, ops, 0.7, (150, 146, 138))
        if main:
            x = s.L / 2
            s.frame(d, x, g + 0.12, 1.35, 2.35, hue(SMOOTH, (170, 166, 158)), 0.2, 0.07, sill=False)
            s.box(m, x - 1.1, x + 1.1, g - 0.4, g + 0.12, hue(SMOOTH, (160, 158, 152)), 0.5, 0.0, SMOOTH)

    def upper(self, m, d, A, s, shape, mat):
        """No window over the low part before the nave."""
        gk.wall(m, d, A, s, shape, [], self.wall, mat, reveal=0.2)

    def top(self, m, d, main, z0):
        """A small open gable for one bell on the ridge, over the front."""
        T = self.roof.T.reshape(-1, 3)
        c = T[np.argmax(T[:, 2] - 0.05 * np.hypot(*(T[:, :2] - main.uv(main.L / 2, -1.2)).T))]
        e, z = main.d, float(c[2])
        s = sk.Side(c[:2] - 0.7 * e, c[:2] + 0.7 * e)
        for x in (0.0, 1.1):
            cz.bx(m, s, x, x + 0.3, z - 0.7, z + 1.5, sk.pl((222, 216, 200)), 0.2, -0.2, PLASTER)
        cz.bx(m, s, 0.0, 1.4, z + 1.5, z + 1.75, sk.pl((222, 216, 200)), 0.2, -0.2, PLASTER)
        cz.bx(m, s, -0.1, 1.5, z + 1.75, z + 1.85, (120, 96, 82), 0.32, -0.32, METAL)
        p = m.F.W(*s.uv(0.7), z)
        for a, b, r in ((0.55, 0.65, 0.27), (0.65, 0.95, 0.2), (0.95, 1.15, 0.13)):
            d.tube(METAL, [p + np.array([0, 0, a]), p + np.array([0, 0, b])], r, (112, 92, 56), 10)
        d.tube(METAL, [p + np.array([0, 0, 1.15]), p + np.array([0, 0, 1.5])], 0.03, (70, 66, 60), 6)
        d.tube(METAL, [p + np.array([0, 0, 1.85]), p + np.array([0, 0, 2.6])], 0.025, (60, 60, 60), 6)
        s.box(d, 0.5, 0.9, z + 2.3, z + 2.35, (60, 60, 60), 0.02, -0.02, METAL)


CASE = [type(f"Casa{n}", (House,), {"N": n}) for n in TABLE] + [SanRocco]
