"""The houses of the centre of Faido (step "faido"): Via San Gottardo from the hotel to the fork, Piazza Franscini, the first houses
of Via Canton Lucerna, each on its measured outline and under its measured roof (dati/faido_case.json). What the photos show
(docs/faido_foto.md) is a row of TABLE, in the way of airolo_paese.py; the houses with a face of their own are in faido_case.py
and the churches in faido_chiese.py. Every shop's name is a parody (michi: all company names).

The street photos end at the church: from there to the convent only old black and white pictures show the houses, so storeys,
windows and balconies are theirs, most colours are a guess.
"""
import gottardo_kit as gk
import numpy as np
from airolo_kit import PIODE, SLATE, STONE, TILES
from biasca_paese import House as _House
from faido_kit import FAIDO

# the road turns: (looks to the road) north side west, middle, east of the church; south side the same; the square
S, S2, S3 = (0.0, -1.0), (-0.3, -0.95), (-0.2, -0.98)
N, N2, N3 = (0.0, 1.0), (0.33, 0.94), (0.2, 0.98)
SW, NE = (-0.72, -0.7), (0.72, 0.7)
E, W = (1.0, 0.0), (-1.0, 0.0)
GREY, GREEN, BROWN, RED, WHITE, PALE = (148, 152, 150), (66, 100, 72), (92, 66, 50), (118, 46, 40), (228, 228, 222), (196, 204, 210)
CONCRETE = (168, 166, 160)

# number of the house in faido_case.json: (wall, shutters or None, where its front looks, ground floor from left to right, the rest)
TABLE = {
    # the north side from the west to the church
    132: ((226, 150, 112), GREY, S, "V p V", dict(base=(3.0, (232, 230, 224)), over=0.7)),
    192: ((234, 218, 160), GREEN, S, "w v D v", dict(base=(0.9, STONE), frame=(214, 206, 188), hang="hotel", balc=[(1, 0.34, 0.66, "fiori")], over=0.7)),
    158: ((206, 200, 186), GREY, S, "w d w", dict(base=(0.8, STONE))),
    118: ((172, 58, 62), PALE, S, "- d g g", dict(base=(0.9, (206, 208, 210)), frame=(222, 222, 220), pitch=2.75, balc=[(2, 0.72, 0.98, "vetro")], over=0.75)),
    232: ((188, 180, 164), BROWN, S, "w d w", {}),
    294: ((176, 140, 84), (172, 158, 122), S2, "V p V", dict(base=(3.0, (74, 70, 64)), awn=[((24, 128, 96), 0.04, 0.96)], balc=[(0, 0.4, 0.62, "rail"), (1, 0.4, 0.62, "rail")], pitch=2.9)),
    400: ((236, 186, 128), None, S2, "V p v", dict(win=(1.55, 1.3), base=(3.0, (232, 198, 132)), sign=[("grotto", 3.4, 0.6, 0.45, 2.85)], over=0.15)),
    296: ((236, 186, 128), None, W, "w d w", {}),
    # the north side from the church to the fork
    126: ((228, 208, 170), RED, S3, "V p V", dict(base=(3.0, (214, 208, 196)), over=0.75, pitch=2.7, also=[(W, "- w V")])),
    293: ((232, 230, 222), BROWN, S2, "w d w", {}),
    47: ((228, 220, 204), GREY, S3, "V p V", dict(balc=[(0, 0.1, 0.9, "rail"), (1, 0.1, 0.9, "rail")], base=(0.8, STONE))),
    46: ((236, 222, 176), BROWN, S3, "v p v", dict(base=(3.0, (188, 176, 156)), bands=True, over=0.7, pitch=2.9, balc=[(2, 0.62, 0.98, "rail"), (2, 0.02, 0.3, "rail", (0.97, -0.25))])),
    45: ((234, 230, 218), (198, 196, 186), S3, "v A v p", dict(base=(0.9, STONE), hang="birra", balc=[(2, 0.05, 0.35, "rail")])),
    142: ((224, 214, 190), GREEN, S, "v p v", dict(base=(0.9, STONE), sign=[("gastro", 3.2, 0.5, 0.5, 2.85)])),
    397: ((206, 190, 164), None, S, "V p", dict(balc=[(0, 0.05, 0.95, "legno")], base=(0.6, (120, 100, 84)))),
    229: ((214, 176, 130), BROWN, S, "V p", dict(awn=[((178, 58, 46), 0.05, 0.95)])),
    31: ((230, 214, 170), BROWN, S, "A A D A A A", dict(base=(3.3, (196, 184, 162)), frame=(206, 196, 176), bands=True, over=0.8, balc=[(2, 0.42, 0.58, "rail"), (1, 0.42, 0.58, "rail")])),
    32: ((228, 224, 214), GREY, S, "V p V", dict(balc=[(0, 0.1, 0.9, "rail")])),
    30: ((226, 214, 196), None, S, "V V p V V", dict(win=(1.5, 1.4), base=(3.0, (150, 146, 140)))),
    37: ((222, 206, 178), GREEN, S, "w d w", {}),
    28: ((232, 224, 200), GREY, (0.15, -0.99), "V V p V", dict(win=(1.4, 1.45), base=(3.1, (92, 88, 84)), sign=[("ottica", 3.4, 0.55, 0.4, 2.85)], balc=[(i, 0.05, 0.4, "rail") for i in range(3)])),
    27: ((214, 170, 124), BROWN, (-0.2, -0.97), "V p V V", dict(base=(3.0, (176, 166, 150)), pitch=2.6, sign=[("farmacia", 3.6, 0.55, 0.5, 2.85)], balc=[(1, 0.38, 0.62, "rail")])),
    # the fork of Via Ospedale
    362: ((220, 208, 184), BROWN, (-0.4, -0.9), "w d w", dict(base=(0.7, STONE))),
    36: ((216, 206, 186), (124, 108, 88), (-0.55, -0.83), "v d w", dict(win=(0.8, 1.15), base=(0.8, STONE), sign=[("libreria", 1.9, 0.42, 0.25, 2.45)], also=[(SW, "w")])),
    392: ((226, 222, 210), (156, 158, 152), (0.8, -0.6), "w w d", dict(base=(0.8, STONE), frame=(204, 198, 184))),
    396: ((226, 214, 190), GREEN, SW, "w d", {}),
    361: ((214, 196, 168), BROWN, SW, "d w", {}),
    35: ((198, 188, 172), BROWN, (0.4, -0.92), "d w", dict(base=(1.0, (150, 144, 134)))),
    394: ((222, 216, 202), GREEN, (-0.6, -0.8), "w d w", dict(base=(0.9, STONE))),
    393: ((230, 222, 202), GREY, (0.6, -0.8), "w w d w", dict(base=(0.9, STONE))),
    # the south side from the west to the villa
    208: ((214, 190, 142), BROWN, N, "w d w", dict(base=(1.0, (150, 144, 132)), over=0.8, balc=[(0, 0.2, 0.8, "rail", (1.0, -0.1))])),
    194: ((234, 182, 70), GREEN, (0.98, 0.16), "v d v", dict(base=(3.0, (232, 230, 222)), over=0.8, balc=[(1, 0.02, 0.62, "legno"), (2, 0.02, 0.62, "legno")], pitch=2.6)),
    295: ((232, 186, 176), GREY, (0.15, 0.99), "V V p V V", dict(base=(0.8, (170, 160, 150)), awn=[((206, 36, 40), 0.3, 0.98)], sign=[("avio", 2.6, 0.62, 0.15, 2.85)], win=(1.05, 1.35), over=0.7)),
    411: ((224, 162, 84), BROWN, N2, "w d", dict(base=(0.9, STONE))),
    428: ((224, 184, 98), BROWN, N2, "B B", dict(base=(0.8, STONE), over=0.7, balc=[(1, 0.04, 0.96, "rail")])),
    280: ((214, 200, 170), BROWN, (-1.0, 0.0), "w d w", dict(base=(0.8, STONE))),
    292: ((230, 226, 214), BROWN, (0.35, 0.94), "v p v", dict(base=(0.7, (190, 184, 172)), scacchi=3.0, over=0.7)),
    408: ((226, 220, 204), BROWN, (0.99, 0.1), "d w", {}),
    299: ((218, 206, 182), BROWN, (0.99, -0.05), "w d w", dict(base=(0.8, STONE))),
    178: ((230, 142, 74), GREY, N3, "V p V", dict(base=(3.0, (206, 186, 160)), balc=[(0, 0.05, 0.95, "rail"), (1, 0.05, 0.95, "rail")], sign=[("fiori_s", 3.0, 0.55, 0.3, 2.85)], roof=(TILES, (150, 104, 84)))),
    283: ((222, 224, 192), GREY, N3, "v p v v", dict(base=(0.8, STONE), quoins=(206, 200, 180), frame=(212, 206, 190), pitch=2.4)),
    249: ((230, 148, 86), GREEN, N3, "v d v", dict(base=(0.9, STONE))),
    399: ((206, 92, 62), GREY, N3, "V p", dict(base=(0.9, STONE))),
    257: ((214, 210, 196), None, N3, "V p V", dict(win=(1.5, 1.4), base=(3.0, (170, 166, 156)), sign=[("ricambi", 2.6, 0.5, 0.3, 2.85)])),
    398: ((226, 218, 196), None, N3, "V V p", dict(win=(1.6, 1.4), balc=[(1, 0.6, 0.99, "cemento"), (1, 0.6, 0.99, "cemento", (0.97, -0.2))])),
    38: ((214, 200, 170), BROWN, N, "w d w", dict(base=(0.8, STONE))),
    44: ((240, 206, 96), GREEN, N, "V V p V V p V V V", dict(base=(3.0, (206, 198, 182)), win=(1.1, 1.5), pitch=2.9, over=0.8, sign=[("tremola", 4.4, 0.6, 0.3, 2.9), ("sport", 3.2, 0.6, 0.78, 2.9)],
                                                            balc=[(i, 0.44, 0.56, "rail") for i in range(3)])),
    41: ((226, 212, 184), None, N, "V V p V V V p V", dict(win=(1.6, 1.4), pitch=2.9, base=(3.1, (146, 140, 132)), slab=1.2, sign=[("raiffeison", 4.6, 0.6, 0.3, 2.85), ("elettro", 3.4, 0.6, 0.78, 2.85)])),
    26: ((236, 228, 208), GREEN, N, "V p V V", dict(base=(3.0, (190, 182, 166)), balc=[(1, 0.36, 0.64, "rail"), (0, 0.36, 0.64, "rail")], frame=(212, 204, 186))),
    381: ((222, 196, 156), BROWN, (0.35, 0.94), "V p V", dict(base=(3.0, (168, 156, 140)), sign=[("edicola", 2.8, 0.55, 0.3, 2.85)], balc=[(2, 0.3, 0.7, "rail")])),
    # Piazza Franscini, the houses on Via Piumogna
    380: ((222, 210, 188), GREY, (0.05, -1.0), "d w", dict(base=(0.8, STONE))),
    379: ((206, 190, 164), BROWN, (0.05, -1.0), "w d", {}),
    378: ((230, 220, 196), GREEN, (0.05, -1.0), "w w d w w w", dict(base=(0.9, STONE), pitch=2.6)),
    25: ((220, 200, 172), BROWN, (0.05, -1.0), "g g d", {}),
    24: ((186, 92, 62), GREY, (0.05, -1.0), "w d w g", dict(base=(0.6, STONE))),
    # the square's north-east side
    19: ((226, 214, 190), GREY, (-0.7, 0.72), "g g d", {}),
    18: ((226, 208, 182), GREY, SW, "v p", dict(base=(3.0, (180, 170, 154)), sign=[("parrucchiere", 2.6, 0.5, 0.5, 2.85)])),
    389: ((234, 224, 196), BROWN, SW, "V p V V", dict(base=(3.0, (176, 166, 148)), over=0.7, pitch=2.5, sign=[("pasticceria", 4.2, 0.6, 0.6, 2.85)], awn=[((154, 44, 46), 0.4, 0.98)], balc=[(1, 0.4, 0.6, "rail"), (1, 0.3, 0.7, "rail", (0.7, -0.7))])),
    391: ((214, 206, 190), BROWN, (0.6, -0.75), "w d w", {}),
    146: ((222, 216, 202), None, (0.7, -0.7), "V V p", dict(win=(1.5, 1.4))),
    20: ((222, 190, 150), GREEN, SW, "v d", dict(base=(0.8, STONE))),
    386: ((214, 204, 184), BROWN, (0.7, 0.7), "w d", {}),
    21: ((232, 222, 194), GREY, SW, "v p v v", dict(base=(3.0, (190, 182, 168)), over=0.8, pitch=2.7, frame=(212, 204, 186), balc=[(1, 0.36, 0.64, "rail")], also=[((0.7, -0.7), "w v w")])),
    # Via Canton Lucerna
    261: ((206, 196, 176), (110, 92, 74), SW, "d w", dict(win=(0.75, 1.1))),
    384: ((214, 206, 188), (110, 92, 74), SW, "g", dict(win=(0.75, 1.1))),
    383: ((222, 214, 196), (150, 144, 130), SW, "w w w", dict(win=(0.8, 1.2), base=(0.8, STONE))),
    285: ((218, 210, 192), GREY, (0.7, -0.7), "w d w", dict(balc=[(0, 0.2, 0.8, "rail", (0.7, -0.7))])),
    9: ((234, 214, 174), GREEN, NE, "v p v v", dict(base=(0.9, STONE), over=0.8, pitch=2.7, frame=(214, 204, 184))),
    12: ((224, 190, 160), BROWN, NE, "w d w w", dict(base=(0.9, STONE), over=0.8, balc=[(1, 0.36, 0.64, "rail")])),
    11: ((230, 224, 208), GREY, NE, "w d w w", dict(base=(0.9, STONE), over=0.8)),
    66: ((226, 200, 140), GREEN, NE, "w w D w w", dict(base=(0.9, STONE), over=0.8, quoins=(214, 204, 180))),
    13: ((236, 168, 122), GREY, (0.55, 0.83), "w d w", dict(base=(0.7, STONE))),
    414: ((238, 176, 126), GREY, (-0.55, -0.83), "w d w", dict(base=(0.7, STONE))),
    1: ((234, 230, 218), GREEN, SW, "w w d w w", dict(base=(0.6, STONE), pitch=3.4)),
    135: ((234, 230, 218), GREEN, SW, "w w w d w w", dict(base=(0.6, STONE), pitch=3.4)),
    284: ((232, 226, 210), GREY, (-0.6, 0.8), "w d w", dict(win=(1.1, 1.3))),
}
RED_TILES = (TILES, (160, 98, 74))
ROOFS = {**dict.fromkeys((132, 126, 31, 180, 118), RED_TILES), **dict.fromkeys((36, 261, 384, 383, 285, 35, 396, 361, 379, 380, 192, 158, 232, 1, 135), (PIODE, (124, 118, 110))),
         **dict.fromkeys((400, 30, 41, 257, 398, 146), (SLATE, (112, 106, 100))),
         **dict.fromkeys((n for n in TABLE if n not in (132, 126, 31, 180, 118, 36, 261, 384, 383, 285, 35, 396, 361, 379, 380, 192, 158, 232, 1, 135, 400, 30, 41, 257, 398, 146)), (SLATE, (108, 98, 90)))}


class House(_House):
    """A row of the table. More than in Biasca: bands (string courses between the storeys), scacchi (a chequered band at that height)."""
    V, F = FAIDO, FAIDO.frame
    ZLO, ZHI = 690.0, 770.0
    TABLE, BLOCKS, MORE_OLD, ROOFS = TABLE, {}, {}, ROOFS

    def balcony(self, m, d, A, s, b, z):
        if b[3] == "vetro":                                       # a loggia behind panes of frosted glass
            import cadenazzo_kit as cz
            if z > self.g(*s.uv((b[1] + b[2]) / 2 * s.L, 1.0)) + 2.3:
                cz.balcony(m, d, A, s, b[1] * s.L, b[2] * s.L, z, 0.9, 1.0, slab=(206, 206, 202), panel=(176, 206, 204), rail=False)
            return
        super().balcony(m, d, A, s, b, z)

    def extra(self, m, d, A, s, shape, ops, main):
        super().extra(m, d, A, s, shape, ops, main)
        o = self.o
        if o.get("bands") and self.free(s) and s.L > 3:
            for z in self.sills:
                q = gk.box(0, z - 0.95, s.L, z - 0.78)
                if z > self.gmax + 3 and shape.contains(q.buffer(-0.01)):
                    for g, _ in ops:
                        q = q.difference(g.buffer(0.05))
                    s.plate(d, q, gk.pl((214, 204, 184)), 0.0, 0.05)
        if o.get("scacchi") and self.free(s) and s.L > 1.5:
            z = self.gmax + o["scacchi"]
            for x in np.arange(0.1, s.L - 0.3, 0.42):
                q = gk.box(x, z, x + 0.21, z + 0.18)
                if shape.contains(q) and all(not g.intersects(q) for g, _ in ops):
                    s.panel(d, gk.PLASTER, q, gk.pl((142, 132, 120)), 0.012)


CASE = [type(f"Casa{n}", (House,), {"N": n}) for n in TABLE]
