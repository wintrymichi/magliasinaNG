"""The houses round the station of Locarno (step "muralto"): Via Stazione from Piazza Grande to the crossing with Via San Gottardo, the station
square, the hotels behind it. Every house stands on its measured outline and under its measured roof (dati/muralto_case.json); the walls follow the
street photos of 2017 and 2021 (docs/muralto_foto.md). A row of ROWS says how a facade repeats (as BLOCKS in manno_cantonale.py, with what is written
over class Casa); the palace with the arcade, the car park, the glass and stone blocks are classes of their own. What no photo shows (the backs, the rows
marked "guessed") follows the side that is seen. Every company's name is a parody (michi: all company names).
"""
import cadenazzo_kit as cz
import gottardo_kit as gk
import numpy as np
import shapely
from airolo_kit import METAL, TILES, Survey, box
from gottardo_kit import SMOOTH, hue
from manno_cantonale import BLIND, Blocco, holes, strip
from muralto_kit import GRANITE, IRON, MURALTO, arcade, bays, column, floor, pediment, stripes, uv
from shapely.geometry import Polygon
from stazioni_kit import CUT, PLASTER, Side, arch, m_flat, pl, rect

W, E, S, N = (-0.98, 0.17), (0.98, -0.17), (-0.17, -0.98), (0.17, 0.98)       # north of the Grand Hotel
NW, SE, SW, NE = (-0.85, 0.53), (0.85, -0.53), (-0.53, -0.85), (0.53, 0.85)     # south of it
UP, DOWN = (-0.46, 0.89), (0.46, -0.89)                                         # the station square and the fronts north of the bus stops
WHITE, CREAM, STONE, DARK = (234, 234, 230), (232, 222, 196), (206, 200, 186), (48, 50, 54)
FIN, ROLL = ("fin", "fin_t", "fin", "fin_b"), ("fin_r", "fin_r2", "fin_r")
VET = ("vetrina_l", "vetrina", "vetrina_l")
GLAZED = strip(2.7, 0.15, 1.5, 0.06, ("spec", "spec_b", "spec"), 0.1)

# see manno_cantonale.BLOCKS; more here: streets: the directions with shops (elsewhere the ground floor has plain windows), balc: [(direction, from, to,
# "rail" or the colour of a closed parapet, out, storeys or None)], awn: [(direction, colour, from, to, height)], trim: the colour of the windows' frames,
# quoins, hood: the colour of pediments over the first storey's windows, lesene: (pitch, width, colour), canopy: (direction, height, out, thickness, colour)
ROWS = {
    # Largo Zorzi, the south end of the street
    11: dict(wall=(204, 92, 66), n=2, h0=3.5, win=holes(1.05, 1.7, 0.65, 2.7, FIN), front=NE, streets=(SE,), ground=(2.7, 2.7, ("keb", "vetrina", "porta_v", "vetrina")), shut=(214, 212, 206),
             trim=(234, 230, 220), quoins=(234, 230, 220), hood=(234, 230, 220), roof=(TILES, (182, 104, 74)), over=0.7, balc=[(NE, 0.05, 0.95, "rail", 1.0, (0,)), (NE, 0.3, 0.75, "rail", 1.0, (2,)), (SE, 0.1, 0.9, "rail", 1.0, (0,))],
             awn=[(NE, (40, 74, 150), 0.5, 0.95, 2.9)], sign=[(NE, "serai", 5.0, 0.6, 0.25, 2.8), (SE, "serai", 5.0, 0.6, 0.5, 2.8)]),
    37: dict(wall=(240, 224, 150), n=7, flat=222.4, h0=4.0, win=holes(1.7, 1.45, 0.9, 3.1, ROLL), front=(-0.45, -0.9), ground=(2.8, 3.0, VET), slab=(0.25, 0.7, WHITE),
             balc=[((-0.45, -0.9), 0.0, 1.0, (238, 236, 228), 1.3, None)], awn=[((-0.45, -0.9), (206, 40, 44), 0.03, 0.5, 3.2), ((-0.45, -0.9), (238, 196, 60), 0.52, 0.97, 3.2)],
             sign=[((-0.89, 0.45), "rondinotta", 6.4, 2.2, 0.5, 13.2)]),
    38: dict(wall=(222, 228, 234), n=2, h0=3.6, win=holes(1.05, 1.6, 0.8, 2.6, FIN), front=(-0.45, -0.9), streets=((0.89, -0.45),), ground=(2.6, 2.6, VET), shut=(172, 184, 198), trim=WHITE,
             roof=(TILES, (206, 104, 66)), over=0.7, cornice=WHITE),
    39: dict(wall=(222, 228, 234), n=3, h0=3.6, win=holes(1.05, 1.6, 0.8, 2.6, FIN), front=(0.89, -0.45), streets=((-0.45, -0.9), (0.45, 0.9)), ground=(2.6, 2.6, VET), shut=(172, 184, 198), trim=WHITE,
             slab=(0.3, 0.3, WHITE), awn=[((0.89, -0.45), (232, 226, 206), 0.05, 0.95, 3.0)]),                       # guessed after its neighbour
    120: dict(wall=(206, 214, 220), n=7, h0=3.6, win=holes(1.6, 1.45, 0.9, 3.2, ROLL), front=(0.5, 0.86), ground=(2.6, 3.0, VET), slab=(0.25, 0.3, WHITE), balc=[((0.5, 0.86), 0.04, 0.96, WHITE, 1.3, None)]),
    60: dict(wall=(226, 230, 230), n=8, h0=3.6, win=holes(1.6, 1.45, 0.9, 3.0, ROLL), front=SW, streets=(NE,), ground=(2.6, 3.0, VET), slab=(0.25, 0.3, WHITE), balc=[(SW, 0.04, 0.96, WHITE, 1.3, None)],
             awn=[(SW, (206, 40, 44), 0.05, 0.95, 3.0)], sign=[(SW, "gelateria", 5.0, 0.6, 0.5, 3.05)]),
    65: dict(wall=(188, 200, 212), n=6, h0=4.0, win=holes(1.6, 1.45, 0.9, 3.0, ROLL), front=SW, streets=(NE,), ground=(2.8, 3.0, VET), slab=(0.25, 0.3, WHITE), balc=[(SW, 0.05, 0.95, (204, 212, 220), 1.2, None)]),
    # behind the row of low shops
    138: dict(wall=(222, 106, 52), n=3, pitch=3.4, h0=4.6, win=holes(1.05, 1.75, 0.6, 3.4, FIN), front=NW, streets=(NE,), ground=(2.8, 2.9, VET), trim=(150, 184, 216), lesene=(4.2, 0.42, (150, 184, 216)),
              roof=(TILES, (178, 104, 78)), over=0.6, balc=[(NW, 0.1, 0.3, "rail", 0.9, (1,)), (NW, 0.7, 0.9, "rail", 0.9, (1,))]),
    # the station square
    95: dict(wall=(206, 194, 170), n=0, h0=9, win=BLIND, front=NW, ground=(2.7, 2.9, ("vet_g", "vetrina_l", "vet_g")), slab=(0.45, 1.5, (152, 140, 122)), awn=[(NW, (112, 54, 46), 0.04, 0.96, 3.2)],
             sign=[(NW, "ottica", 5.0, 0.5, 0.5, 3.25)]),
    133: dict(wall=(224, 168, 116), n=3, pitch=2.9, h0=3.7, win=holes(1.0, 1.65, 0.75, 2.5, FIN), front=UP, ground=(2.7, 2.6, VET), shut=(206, 196, 172), trim=(232, 214, 180), quoins=(232, 206, 164),
              roof=(TILES, (170, 104, 80)), over=0.7, balc=[(UP, 0.35, 0.65, "rail", 1.0, (0,))], awn=[(UP, (96, 48, 42), 0.05, 0.95, 3.1)]),
    132: dict(wall=(226, 230, 234), n=3, h0=4.4, win=holes(1.5, 1.6, 0.8, 2.9, ROLL), front=UP, ground=(3.1, 3.2, VET), roof=(TILES, (150, 136, 126)), over=0.6, balc=[(UP, 0.03, 0.97, "rail", 1.2, None)],
              canopy=(UP, 3.6, 1.8, 0.75, (196, 200, 202)), sign=[(UP, "banca", 5.2, 0.55, 0.28, 3.7), (UP, "farmacia", 5.6, 0.55, 0.72, 3.7)]),
    131: dict(wall=(208, 204, 194), n=4, pitch=3.1, h0=4.4, win=holes(1.5, 1.6, 0.8, 2.6, ROLL), front=E, streets=(N, UP, (0.7, 0.7), (-0.2, 0.98)), ground=(3.1, 2.8, VET), slab=(0.3, 0.45, (150, 152, 152)),
              roof=(TILES, (112, 100, 94)), band=((186, 180, 168), -0.3, 0.3, 0.06), awn=[(E, (196, 60, 48), 0.1, 0.45, 3.2)]),
    13: dict(wall=(238, 238, 234), n=8, h0=4.4, pitch=2.9, win=strip(1.9, 0.35, 1.9, 0.12, ("nas_g", "nas_g2", "nas_g")), front=(0.12, -0.99), streets=(E, (-0.12, 0.99), W), ground=(3.0, 2.9, VET), slab=(0.3, 0.25, WHITE),
             balc=[((0.12, -0.99), 0.0, 1.0, WHITE, 1.4, None), ((-0.12, 0.99), 0.0, 1.0, WHITE, 1.2, None)], awn=[((0.12, -0.99), (240, 200, 60), 0.05, 0.95, 3.2)]),
    15: dict(wall=(222, 212, 196), n=3, pitch=2.9, h0=4.0, win=strip(1.8, 0.7, 2.2, 0.1, ("nas_g", "nas_g2")), front=(0.12, -0.99), streets=(E, W, (-0.12, 0.99)), ground=(3.0, 2.8, VET), slab=(0.35, 0.5, WHITE),
             awn=[((0.12, -0.99), (240, 200, 60), 0.05, 0.95, 3.2)], sign=[((0.12, -0.99), "sensini", 4.0, 0.7, 0.5, 3.3)]),
    # Via Stazione from the bus stops to the crossing
    33: dict(wall=(196, 92, 62), n=3, h0=3.2, win=holes(1.05, 1.6, 0.8, 2.6, FIN), front=E, ground=(1.5, 2.6, FIN), sill0=0.9, trim=(224, 196, 160), roof=(TILES, (140, 96, 80)), over=0.7,
             balc=[(E, 0.1, 0.9, "rail", 1.1, None), (SE, 0.2, 0.8, "rail", 1.1, None)]),
    79: dict(wall=(222, 214, 194), n=6, h0=4.2, win=holes(1.8, 1.9, 0.45, 2.9, ROLL), front=(-0.86, 0.51), streets=((-0.5, -0.86), (0.1, -0.99)), ground=(2.9, 3.0, VET), slab=(0.3, 0.35, STONE), wide=0.7,
             balc=[((-0.86, 0.51), 0.0, 1.0, (232, 228, 214), 1.3, None), ((0.1, -0.99), 0.05, 0.95, (232, 228, 214), 1.3, None)], awn=[((-0.86, 0.51), (44, 84, 160), 0.03, 0.97, 3.2)]),
    86: dict(wall=(222, 214, 194), n=4, h0=3.6, win=holes(1.8, 1.9, 0.45, 2.9, ROLL), front=(-0.72, 0.69), ground=(2.7, 3.0, VET), slab=(0.3, 0.35, STONE), wide=0.7,
             balc=[((-0.72, 0.69), 0.0, 1.0, (232, 228, 214), 1.3, None)]),
    80: dict(wall=(176, 48, 46), n=3, h0=3.9, win=holes(1.15, 1.6, 0.75, 2.8, ("fin_v", "fin_v2")), front=(0.08, -0.99), streets=(W,), ground=(2.8, 2.9, ("vet_v", "vet_v", "porta_v")), plinth=(3.5, (92, 92, 94)),
             trim=(150, 38, 38), roof=(TILES, (134, 104, 92)), over=0.8, awn=[((0.08, -0.99), (36, 92, 66), 0.06, 0.46, 3.3)], balc=[((0.08, -0.99), 0.55, 0.9, "rail", 1.0, (0,))]),
    55: dict(wall=(236, 236, 232), n=3, h0=3.0, win=holes(2.0, 1.9, 0.5, 3.1, ("nas_g", "nas_g2")), front=(0.05, -1.0), ground=(1.8, 3.0, ("nas_g", "nas_g2")), sill0=0.7, slab=(0.25, 0.3, WHITE),
             balc=[((0.05, -1.0), 0.03, 0.97, WHITE, 1.3, None)]),
    77: dict(wall=(230, 212, 176), n=2, h0=3.2, win=holes(1.0, 1.5, 0.8, 2.7, FIN), front=(0.05, -1.0), ground=(1.5, 2.7, FIN), sill0=0.9, shut=(92, 116, 92), trim=(236, 226, 204), roof=(TILES, (188, 104, 74)), over=0.7,
             balc=[((0.05, -1.0), 0.3, 0.7, "rail", 1.0, (0,))]),
    # drawn by the classes below; the rows give their colours and plain sides
    112: dict(wall=(222, 214, 200), n=4, h0=4.9, win=holes(1.15, 1.6, 0.8, 2.75, ("fin_r", "fin_r2", "fin_r", "fin_r")), front=SW, streets=(NW, NE), ground=(3.0, 3.2, ("vet_n", "vet_n", "vetrina_l")), trim=(206, 198, 184),
              roof=(TILES, (196, 112, 82)), over=0.6, balc=[(SW, 0.03, 0.97, "rail", 1.0, (2,))], canopy=(SW, 3.85, 1.5, 0.35, (150, 146, 138)), sign=[(SW, "sale", 1.9, 0.62, 0.16, 3.2), (SW, "librarto", 4.2, 0.62, 0.7, 3.2)]),
    94: dict(wall=(222, 214, 198), n=0, h0=9, win=BLIND, front=NW, streets=((0.8, 0.6),), ground=(2.9, 2.9, ("vet_n", "vetrina_l", "vet_n", "vet_n")), roof=(TILES, (190, 112, 84)), over=0.3),
    154: dict(wall=(236, 218, 170), n=4, h0=3.3, win=holes(1.15, 1.75, 0.7, 2.9, FIN), front=E, ground=(2.4, 2.9, FIN), sill0=0.8, trim=(214, 200, 164), shut=(150, 140, 118), roof=(TILES, (140, 112, 98)), over=0.9),
    30: dict(wall=(172, 170, 166), n=0, h0=9, win=BLIND, front=E, ground=(3.0, 4.2, ("muro",))),
    34: dict(wall=(206, 208, 208), n=4, h0=4.4, win=GLAZED, front=DOWN, ground=(3.1, 3.0, ("vet_g", "vetrina_l", "vet_g")), by=[(W, strip(1.5, 1.0, 2.2, 0.6, ROLL)), (E, strip(1.5, 1.0, 2.2, 0.6, ROLL))],
             slab=(0.3, 0.15, (120, 132, 140)), canopy=(DOWN, 3.5, 1.3, 0.6, (34, 82, 176)), roof=("bld_roof_metal", (112, 88, 78)),
             sign=[(DOWN, "jusk", 3.4, 1.7, 0.78, 10.5), (DOWN, "ticinno", 3.6, 0.7, 0.62, 7.4), (DOWN, "fiduciaria", 4.0, 0.9, 0.78, 13.4)]),
    23: dict(wall=(232, 146, 96), n=7, h0=5.6, pitch=2.85, trim=(240, 236, 228), win=holes(1.2, 1.4, 0.85, 2.9, ROLL), front=DOWN, ground=(2.6, 2.8, ("vetrina_l", "vet_n")), slab=(0.3, 0.3, WHITE)),
    32: dict(wall=(238, 238, 236), n=5, h0=4.4, win=holes(1.7, 1.8, 0.7, 2.75, ("nas_g", "nas_g2")), front=DOWN, streets=(E, S), ground=(3.2, 2.9, ("vet_g", "vetrina_l", "vet_g")), slab=(0.25, 0.12, WHITE)),
    24: dict(wall=(236, 198, 92), n=2, h0=4.1, win=holes(1.0, 1.75, 0.75, 2.5, FIN), front=(0.1, -0.99), streets=(), ground=(1.7, 2.5, FIN), sill0=1.0, trim=(238, 234, 222), roof=(TILES, (112, 92, 82)), over=0.75,
             lesene=(99.0, 0.5, (238, 234, 222))),
    74: dict(wall=(238, 238, 234), n=3, h0=3.6, win=holes(1.05, 1.9, 0.75, 2.6, FIN), front=(0.05, -1.0), ground=(1.7, 2.6, FIN), sill0=0.9, trim=(246, 246, 242), quoins=(246, 246, 242), hood=(246, 246, 242),
             roof=(TILES, (134, 118, 108)), over=0.75, cornice=(244, 244, 240)),
}


class Casa(Blocco):
    """One row of ROWS."""
    V, F, ROWS = MURALTO, MURALTO.frame, ROWS
    ZLO, ZHI = 192.0, 240.0
    N = None

    def __init__(self):
        super().__init__()
        q = self.q
        self.FRAME = (q["trim"], 0.13, PLASTER) if "trim" in q else None
        self.SHUTTERED = ("fin", "fin_b", "fin_t")
        if "flat" in q:                                           # one plain roof where the survey's flat one lies in slivers and steps
            T = [[(*p, q["flat"]) for p in t.exterior.coords[:3]] for t in shapely.constrained_delaunay_triangles(Polygon(self.P)).geoms]
            self.roof = Survey(np.array(T, float), self.OVER, self.near)
        self.drawn = {}

    def storeys(self):
        """pitch: the height of a storey where the eaves of the house say nothing of it (a tower over a low front)."""
        if "pitch" not in self.q:
            return super().storeys()
        z = self.gmax + self.q["h0"]
        return [z + i * self.q["pitch"] for i in range(-3, self.q["n"] + 1)]

    def street(self, s):
        return any(self.look(s, v) > q for v, q in [(self.q["front"], self.q.get("wide", 0.8)), *((v, 0.85) for v in self.q.get("streets", ()))])

    def openings(self, s, g, main):
        q = self.q
        if self.street(s) or q["ground"][2][0] in FIN or q["ground"][2] == ("muro",):
            return super().openings(s, g, main)
        self.q = dict(q, ground=(1.4, 3.0, ("fin_r", "fin_r2")), sill0=1.0)          # the ground floor of a back
        try:
            return super().openings(s, g, main)
        finally:
            self.q = q

    def level(self, k):
        """The floor of the storey k over the ground floor."""
        z = self.storeys()
        return z[k + 3] if 0 <= k + 3 < len(z) else None

    def dress(self, m, d, A, s, shape, ops, g, main):
        super().dress(m, d, A, s, shape, ops, g, main)
        q = self.q
        if s.L < 0.6 or not self.free(s):
            return
        top = min(shape.bounds[3], self.roof.near(s, s.L / 2) or 9e9)
        for v, a, b, kind, out, which in q.get("balc", ()):
            if self.look(s, v) > (q.get("wide", 0.8)) and s.L > 2.0:
                self.balconies(m, d, A, s, a * s.L, b * s.L, kind, out, which, g, top)
        for v, col, a, b, h in q.get("awn", ()):
            if self.look(s, v) > q.get("wide", 0.8) and s.L > 4:
                self.awnings(d, s, a * s.L, b * s.L, g + h, col)
        if "quoins" in q and s.L > 4 and g < self.eaves - 3:
            i = 0
            for z in np.arange(g + 0.4, self.eaves - 0.6, 0.5):
                w, i = (0.62 if i % 2 else 0.42), i + 1
                for a in (0.0, s.L - w):
                    s.panel(d, PLASTER, box(a, z + 0.03, a + w, z + 0.47), pl(q["quoins"]), 0.02)
        if "hood" in q and self.level(0) is not None:
            for o, c in ops:
                x0, z0, x1, z1 = o.bounds
                if c in FIN and self.level(0) < z0 < self.level(1):
                    pediment(d, s, (x0 + x1) / 2, z1 + 0.14, x1 - x0 + 0.5, q["hood"], "tri" if int(x0) % 2 else "arc")
        if "lesene" in q and s.L > 3:
            dx, w, c = q["lesene"]
            n = max(1, round(s.L / dx))
            g_ = shapely.unary_union([o for o, _ in ops]).buffer(0.15) if ops else Polygon()
            for i in range(n + 1):
                x = min(max(i * s.L / n, w / 2), s.L - w / 2)
                b = box(x - w / 2, g, x + w / 2, top - 0.05).intersection(shape).difference(g_)
                if not b.is_empty:
                    s.panel(d, PLASTER, b, pl(c), 0.015)
        if "canopy" in q and self.look(s, q["canopy"][0]) > 0.8 and s.L > 4:
            _, h, out, th, col = q["canopy"]
            self.slab_out(m, s, 0.0, s.L, self.gmax + h, th, out, col)

    def slab_out(self, m, s, a, b, z, th, out, col, mat=PLASTER):
        """A slab standing out of the wall, with its two faces."""
        c = pl(col) if mat == PLASTER else col
        s.box(m, a, b, z, z + th, c, out, 0.0, mat)

    def balconies(self, m, d, A, s, a, b, kind, out, which, g, top):
        for k, z in enumerate(self.storeys()[3:3 + self.q["n"]]):
            if which is not None and k not in which or z < g + 2.4 or z + 2.0 > top:
                continue
            cz.balcony(m, d, A, s, a, b, z + 0.05, out, 0.95, slab=(222, 220, 212), panel=IRON if kind == "rail" else kind, rail=kind == "rail")

    def awnings(self, d, s, a, b, z, col, out=1.4):
        n = max(1, round((b - a) / 3.4))
        for i in range(n):
            cz.awning(d, s, a + i * (b - a) / n + 0.08, a + (i + 1) * (b - a) / n - 0.08, z, out, 0.5, col, 0.24)

    def letters(self, d, A, s, cell, x, z, w, h, o=0.14):
        s.fill(d, A, cell, box(x - w / 2, z, x + w / 2, z + h), o, CUT)

    def gmain(self, s, k=0.6):
        return max(self.g(*s.uv(x, k)) for x in np.linspace(0.3, s.L - 0.3, 7))


def back_by(P, a, b, depth):
    """The outline P without the strip `depth` deep behind its street line a-b."""
    s = Side(a, b)
    q = Polygon([s.uv(-9, 9), s.uv(s.L + 9, 9), s.uv(s.L + 9, -depth), s.uv(-9, -depth)])
    r = Polygon(P).difference(q)
    return gk.ccw(max(getattr(r, "geoms", [r]), key=lambda t: t.area).simplify(0.05).exterior.coords[:-1])


# the street line of the low shops: the arcade before the house 112, then posts and fascia before 94 and 138
LINE = uv((-5698.1, 19864.4), (-5687.1, 19881.6), (-5661.4, 19921.9))
DEEP = 2.5


class Portici(Casa):
    """112: five storeys, a balcony all along, a canopy; before its north-west side the white arcade with the terrace on it."""
    N = 112

    def __init__(self):
        super().__init__()
        s = self.arc = Side(LINE[1], LINE[0])                     # seen from the street the north end is on the left
        self.MORE = [Polygon([s.uv(0), s.uv(s.L), s.uv(s.L, -DEEP), s.uv(0, -DEEP)]).exterior.coords[:-1]]

    def draw(self, m, d, A):
        super().draw(m, d, A)
        s = self.arc
        z = self.gmain(s, 0.3) + 0.14
        top = z + 5.3
        floor(m, Polygon([s.uv(0), s.uv(s.L), s.uv(s.L, -DEEP), s.uv(0, -DEEP)]), z)
        n = 6
        arcade(m, d, A, s, bays(s.L, n), z, z + 2.65, top, (240, 238, 230), DEEP, inside=(226, 224, 216), blind=("kingo", "kingo", "kingo", "lash", (136, 206, 170), (136, 206, 170)))
        end = Side(s.b, s.uv(s.L, -DEEP))
        arcade(m, d, A, end, [(DEEP / 2, DEEP - 0.9)], z, z + 2.65, top, (240, 238, 230), 0.4, inside=(226, 224, 216), ends=(False, False))
        s.box(m, -0.05, s.L + 0.15, top, top + 0.18, pl((206, 204, 196)), 0.15, -DEEP)
        m_flat(m, PLASTER, Polygon([s.uv(0), s.uv(s.L), s.uv(s.L, -DEEP), s.uv(0, -DEEP)]), top + 0.185, pl((186, 180, 170)), 4.0)
        cz.sk.rail(m, d, [tuple(s.uv(x, o)) for x, o in ((0.1, 0.0), (s.L - 0.05, 0.0), (s.L - 0.05, -DEEP + 0.1))], top + 0.18, 0.95, IRON, post=3.4)
        self.boards(m, d, A, z)

    def boards(self, m, d, A, z):
        """The dark fascias over the shop windows under the vaults."""
        w = max((t for t in gk.sides(self.P) if self.look(t, NW) > 0.9), key=lambda t: t.L)
        w.box(d, 0.2, w.L - 0.2, z + 2.95, z + 3.45, DARK, 0.08, 0.0, METAL)
        for i, c in enumerate(("kingo_b", "kingo_b", "lash_b", "sale")):
            self.letters(d, A, w, c, (i + 0.5) * w.L / 4, z + 3.0, 1.5 if c == "sale" else 2.6, 0.4, 0.1)


class Negozi(Casa):
    """94: the low shops under the tiled roof, their windows 2.5 m behind grey posts, the salmon fascia with orange blinds."""
    N = 94
    CUTS = (LINE[2], LINE[1])

    def __init__(self):
        super().__init__()
        self.OLD = [*self.OLD, tuple(map(tuple, self.P))]
        self.P = back_by(self.P, *self.CUTS, DEEP)

    def draw(self, m, d, A):
        super().draw(m, d, A)
        s = Side(*self.CUTS)
        X = np.linspace(0.25, s.L - 0.25, 11)
        z = [self.g(*s.uv(x, 0.4)) + 0.14 for x in X]
        zt = max(z) + 3.35
        for a, b, za, zb in zip(X[:-1], X[1:], z[:-1], z[1:]):    # the floor climbs with the pavement
            q = lambda x, o, h: s.P(x, h, o)
            m.face(SMOOTH, q(a, 0, za), q(b, 0, zb), q(b, -DEEP - 0.1, zb), q(a, -DEEP - 0.1, za), (0, 0, 1), hue(SMOOTH, (150, 148, 144)), 2.0)
            m.face(SMOOTH, q(a, 0, za - 0.6), q(b, 0, zb - 0.6), q(b, 0, zb), q(a, 0, za), (*s.n, 0), hue(SMOOTH, (150, 148, 144)), 2.0)
        for x, h in zip(X, z):
            u, v = s.uv(x, -0.35)
            m.box(METAL, u - 0.13, u + 0.13, v - 0.13, v + 0.13, h - 0.2, zt, (112, 114, 118), skip=("-z", "+z"))
        s.box(m, 0, s.L, zt, zt + 0.72, pl((226, 150, 122)), 0.12, -DEEP - 0.2)
        r = Polygon([s.uv(0, 0.12), s.uv(s.L, 0.12), s.uv(s.L, -DEEP - 0.2), s.uv(0, -DEEP - 0.2)])
        m_flat(m, PLASTER, r, zt + 0.72, pl((176, 168, 158)), 4.0)
        for a, b in zip(X[:-1], X[1:]):
            cz.awning(d, s, a + 0.05, b - 0.05, zt + 0.16, 0.95, 0.3, (232, 96, 34), 0.3)
        for i, c in enumerate(("panino", "vallerossa", "belcanto", "interdisco", "seconda", "seconda", "kingo_b")):
            x = (i + 0.7) * s.L / 7.3
            if c in ("vallerossa",):
                cz.flat_sign(m, d, A, s, x, zt + 0.72, 5.2, 0.85, c, 0.05)
            else:
                self.letters(d, A, Side(s.uv(0, -DEEP), s.uv(s.L, -DEEP)), c, x, zt - 0.52, 2.8, 0.42, 0.09)


class Arancio(Casa):
    """138: the orange house with light blue strips that stands over the shops."""
    N = 138

    def __init__(self):
        super().__init__()
        self.OLD = [*self.OLD, tuple(map(tuple, self.P))]
        self.P = back_by(self.P, *Negozi.CUTS, DEEP)
        q, top = Polygon(uv((-5667.4, 19905.8), (-5661.4, 19898.2), (-5652.9, 19906.2), (-5659.3, 19914.8))), (*uv((-5660.2, 19906.3))[0], 216.6)
        low = Polygon(self.P).difference(q.buffer(0.02))         # its own plain roof: the survey's lies in slivers over the shops
        T = [[(*p, 206.4) for p in t.exterior.coords[:3]] for t in shapely.constrained_delaunay_triangles(low).geoms]
        c = gk.ccw(q.exterior.coords[:-1])
        T += [[(*c[i], 214.4), (*c[(i + 1) % 4], 214.4), top] for i in range(4)]
        self.roof = Survey(np.array(T, float), self.OVER, self.near)

    def draw(self, m, d, A):
        super().draw(m, d, A)
        s = max((t for t in gk.sides(self.P) if self.look(t, NW) > 0.9), key=lambda t: t.L)
        z = self.gmax + 4.2
        s.box(d, 0.5, s.L - 0.5, z, z + 1.1, (52, 82, 58), 0.9, 0.1, "mp_kit_tenda")         # the clipped hedge on the shops' roof


# ------------------------------------------------------------------ the palace with the arcade
class Palazzo(Casa):
    """22, Viale Balli 2: round arches on granite columns on three sides, red rosettes between them, a terrace with stone posts over them, pediments
    over red shutters, deep dark eaves."""
    N = 22
    ROWS = {22: dict(wall=(240, 226, 214), n=3, h0=5, win=BLIND, front=SW, ground=(3, 3, ("vetrina",)))}
    PINK, STUCCO, RED = (242, 216, 202), (206, 200, 188), (150, 40, 46)
    OUT = uv((-5694.3, 19834.1), (-5668.2, 19821.0), (-5663.2, 19823.2), (-5660.1, 19829.4), (-5661.8, 19830.4), (-5692.4, 19845.4), (-5695.6, 19838.9))

    def draw(self, m, d, A):
        O = gk.ccw(self.OUT)
        a = Side(O[0], O[1])
        zf = max(self.g(*p) for p in O) + 0.16
        zlow = min(self.g(*p) for p in O) - 0.7
        spring, top = zf + 2.45, zf + 4.75
        side = [Side(O[i], O[(i + 1) % len(O)]) for i in range(len(O))]
        back = next(i for i, s in enumerate(side) if s.n @ a.n < -0.95 and s.L > 15)
        # the house over it: the outline moved in by the terrace, but not at its back
        far = Polygon([a.uv(-60, 0), a.uv(90, 0), a.uv(90, -60), a.uv(-60, -60)])
        inner = Polygon(O).union(Polygon([side[back].uv(1.0, -0.5), side[back].uv(side[back].L - 1.0, -0.5), side[back].uv(side[back].L - 1.0, 20), side[back].uv(1.0, 20)])).buffer(-2.7, join_style="mitre")
        lim = Polygon([side[back].uv(-60, 0), side[back].uv(90, 0), side[back].uv(90, -60), side[back].uv(-60, -60)])
        U = gk.ccw(inner.intersection(lim).intersection(far).simplify(0.2).exterior.coords[:-1])
        floor(m, Polygon(O), zf, below=zf - zlow)
        for s in side:                                            # the plinth of rough granite
            s.panel(m, SMOOTH, box(0, zlow, s.L, zf), hue(SMOOTH, (150, 146, 138)), 0.02, 2.0)
        kw = dict(inside=(238, 214, 178), rosette="rosone")
        for i, s in enumerate(side):
            if i == back or s.L < 1.5:
                s.panel(m, PLASTER, box(0, zf, s.L, top), pl(self.PINK))
                continue
            n = 9 if s.L > 20 else 2 if s.L > 6.2 else 1
            arcade(m, d, A, s, bays(s.L, n, end=0.95 if n > 1 else 1.0), zf, spring, top, self.PINK, 2.7, **kw)
        # the terrace: slab, stone posts, iron between them
        band = Polygon(O).buffer(0.22, join_style="mitre")
        m_flat(m, PLASTER, band, top + 0.2, pl((190, 184, 174)), 4.0)
        R = np.array(shapely.geometry.polygon.orient(band).exterior.coords)
        for p, q in zip(R[:-1], R[1:]):
            s = Side(p, q)
            s.panel(d, PLASTER, box(0, top - 0.02, s.L, top + 0.2), pl(self.STUCCO))
        for i, s in enumerate(side):
            if i == back or s.L < 1.5:
                continue
            n = max(1, round(s.L / 6.2))
            for j in range(n + 1):
                x = min(max(j * s.L / n, 0.22), s.L - 0.22)
                u, v = s.uv(x, -0.12)
                m.box(PLASTER, u - 0.22, u + 0.22, v - 0.22, v + 0.22, top + 0.2, top + 1.25, pl(self.STUCCO), skip=("-z",))
            s.fill(d, A, "ferro_b", box(0.3, top + 0.2, s.L - 0.3, top + 1.15), -0.12, CUT)
            Side(s.b, s.a).fill(d, A, "ferro_b", box(0.3, top + 0.2, s.L - 0.3, top + 1.15), 0.12, CUT)
        ze = float(np.median(self.roof.T[..., 2][self.roof.T[..., 2] > top + 4].min(initial=9e9)))
        ze = max(ze, zf + 12.2)
        roof = gk.eaves(U, ze, 0.45, over=0.95)
        for s in gk.sides(U):
            self.front_of(m, d, A, s, roof.under(s, zf - 0.05), zf, top + 0.2, ze, s.n @ a.n < -0.9)
        roof.build(m, TILES, (112, 88, 78), th=0.18, trim=(74, 52, 44), soffit=(96, 66, 52))
        # the stairs to the entrance
        x, g = a.L / 2, self.g(*a.uv(a.L / 2, 2.0))
        k = max(2, int(np.ceil((zf - g) / 0.17)))
        for j in range(k):
            a.box(m, x - 1.9, x + 1.9, g - 0.5, zf - j * 0.17 - 0.01, hue(SMOOTH, GRANITE), 0.34 * (j + 1), 0.0, SMOOTH)
            for t in (x - 1.9, x + 1.9):
                a.box(m, t - 0.02, t + 0.02, g - 0.5, zf - j * 0.17, hue(SMOOTH, GRANITE), 0.34 * (j + 1), 0.0, SMOOTH)

    def front_of(self, m, d, A, s, shape, zf, zt, ze, back):
        if s.L < 1.2:
            gk.wall(m, d, A, s, shape, [], self.WALL)
            return
        n = 9 if s.L > 20 else max(1, round(s.L / 3.4))
        X = [(i + 0.5) * s.L / n for i in range(n)]
        mid = X[n // 2] if n == 9 else None
        ops, cells = [], ("vetrina", "vetrina_l")
        for i, x in enumerate(X):
            if back:
                ops += [(rect(x, z, 1.0, 1.6), "fin") for z in (zf + 1.0, zt + 0.9, zt + 4.1)]
                continue
            if x == mid:
                ops += [(arch(x, zf + 0.02, 1.7, 3.1, n=8), "arco")]
            else:
                ops += [(arch(x, zf + 0.35, 2.0, 2.75, n=8), cells[i % 2])]
            ops += [(rect(x, zt + 0.02, 1.05, 2.35), "anta_r")]
            if n == 9 and i % 2 == 0 and i not in (0, 8):
                ops += [(arch(x + q, zt + 4.15, 0.72, 1.75, n=6), "fin_p") for q in (-0.82, 0.0, 0.82)]
            else:
                ops += [(rect(x, zt + 4.25, 1.0, 1.6), "fin")]
        ops = [(o, c) for o, c in ops if shape.buffer(-0.1).union(box(0, zf - 1, s.L, zf + 1)).contains(o)]
        gk.wall(m, d, A, s, shape, ops, self.WALL, reveal=0.22, zones=[(zf - 1, zf + 1.5, (238, 196, 150), PLASTER)])
        s.box(d, 0, s.L, zt + 3.5, zt + 3.66, pl(self.STUCCO), 0.08)
        if back:
            return
        for o, c in ops:
            x0, z0, x1, z1 = o.bounds
            x = (x0 + x1) / 2
            if c == "anta_r":
                s.plate(d, o.buffer(0.16, join_style="mitre").difference(o).intersection(box(-9, z0, 999, 999)), pl(self.STUCCO), 0.0, 0.05)
                pediment(d, s, x, z1 + 0.2, 1.75, self.STUCCO, h=0.45)
            elif c in ("fin", "fin_p"):
                s.plate(d, o.buffer(0.11, join_style="mitre").difference(o), pl(self.STUCCO), 0.0, 0.04)
            elif c in cells and s.L > 6:
                stripes(d, s, x0 - 0.05, x1 + 0.05, zf + 2.95, 1.2, 0.55, ((206, 52, 66), (240, 236, 232)), 6)
        for i, x in enumerate(X):
            if x != mid and i % 2 == 0 and s.L > 4:
                s.box(d, x - 1.1, x + 1.1, zf + 2.95, zf + 3.35, DARK, 0.06, 0.0, METAL)
                self.letters(d, A, s, "foglie", x, zf + 3.0, 2.0, 0.3, 0.075)


# ------------------------------------------------------------------ the west side of the street
class Ottica(Casa):
    """154, Via Stazione 3: two great arches over two floors towards the street, a balcony on stone brackets above them."""
    N = 154

    def openings(self, s, g, main):
        out = super().openings(s, g, main)
        if not main:
            return out
        n = 3
        w = (s.L - 1.2 - (n - 1) * 0.9) / n
        self.arches = [(0.6 + w / 2 + i * (w + 0.9), w) for i in range(n)]
        zb = self.gmax + 6.7
        k = [o for o in out if o[0].bounds[1] > zb]
        for i, (x, w_) in enumerate(self.arches):
            k.append((box(x - w_ / 2, g + 0.12, x + w_ / 2, g + 3.0), VET[i % 3]))
            k.append((arch(x, g + 3.7, w_, 2.6, rise=min(1.6, w_ / 2), n=10), "arco_g"))
        return k

    def dress(self, m, d, A, s, shape, ops, g, main):
        super().dress(m, d, A, s, shape, ops, g, main)
        if not main:
            return
        z = self.gmax + 6.7
        s.box(d, 0, s.L, g + 3.05, g + 3.62, pl((206, 184, 132)), 0.07)
        cz.flat_sign(m, d, A, s, self.arches[0][0], g + 3.08, 3.0, 0.5, "mcocchik", 0.1)
        for x, w in self.arches:
            for q in (x - w / 2 - 0.45, x + w / 2 + 0.45):        # the brackets of the balcony
                for t in (-0.18, 0.18):
                    s.box(d, q + t - 0.09, q + t + 0.09, z - 0.75, z - 0.18, pl((200, 192, 170)), 0.75)
            sk_ring = arch(x, g + 3.7, w + 0.5, 2.85, rise=min(1.75, w / 2 + 0.2), n=10).difference(arch(x, g + 3.6, w, 2.7, rise=min(1.6, w / 2), n=10)).difference(box(-9, 0, 99, g + 4.0))
            s.plate(d, sk_ring, pl((226, 206, 152)), 0.0, 0.06)
        cz.balcony(m, d, A, s, 0.15, s.L - 0.15, z, 1.1, 1.0, slab=(206, 200, 184), panel=IRON, rail=True)


class Silo(Casa):
    """30, Via Stazione 3a: the car park behind its concrete lattice, the metal canopy over the shops, the butcher's red and white north half."""
    N = 30
    PIER = (184, 182, 178)

    def openings(self, s, g, main):
        if s.L < 6 or not self.free(s):
            return []
        n = max(2, round(s.L / 4.6))
        p = s.L / n
        top = min(self.roof.near(s, x) for x in (0.5, s.L / 2, s.L - 0.5)) - 0.9
        z0 = self.gmax + 4.7
        k = max(1, int((top - z0 + 0.4) / 2.9))
        h = (top - z0 + 0.45) / k
        self.lev = [(z0 + i * h, h - 0.45) for i in range(k)]
        out = [(box(i * p + 0.3, z, (i + 1) * p - 0.3, z + hh), "grigliato") for i in range(n) for z, hh in self.lev]
        if main:
            c = ["silo_bar", "silo_bar", "silo_bigl", "silo_buio", "silo_mac", "silo_mac", "silo_mac", "silo_mac"]
            out += [(box(i * p + 0.25, g + 0.08, (i + 1) * p - 0.25, g + 3.1), c[min(i, len(c) - 1)]) for i in range(n)]
        return out

    def dress(self, m, d, A, s, shape, ops, g, main):
        if s.L < 6 or not self.free(s):
            return
        n = max(2, round(s.L / 4.6))
        p = s.L / n
        top = shape.bounds[3]
        for i in range(n + 1):                                    # the piers
            x = min(max(i * p, 0.22), s.L - 0.22)
            b = box(x - 0.2, g - 0.3, x + 0.2, top - 0.05).intersection(shape)
            if not b.is_empty:
                s.plate(d, b, pl(self.PIER), 0.0, 0.22)
        for z, _ in self.lev:
            s.box(d, 0, s.L, z - 0.4, z - 0.05, pl(self.PIER), 0.12)
        if not main:
            if self.look(s, N) > 0.6:
                self.letters(d, A, s, "autosolo", s.L * 0.5, top - 1.0, 8.0, 0.85, 0.3)
            return
        z = self.gmax + 3.45
        half = 4 * p
        for q in (1, -1):                                         # the canopy hangs from the wall, sloping up to the street
            d.face(METAL, s.P(0, z + 0.05, 0.1), s.P(half, z + 0.05, 0.1), s.P(half, z + 0.75, 2.6), s.P(0, z + 0.75, 2.6), (*(-0.27 * q * s.n), 0.96 * q), (96, 104, 104))
        for x in np.linspace(0.1, half - 0.1, 15):
            d.face(METAL, s.P(x, z - 0.05, 0.1), s.P(x, z + 0.62, 2.6), s.P(x, z + 0.75, 2.6), s.P(x, z + 0.12, 0.1), (*s.d, 0), (52, 56, 58))
            d.face(METAL, s.P(x, z - 0.05, 0.1), s.P(x, z + 0.62, 2.6), s.P(x, z + 0.75, 2.6), s.P(x, z + 0.12, 0.1), (*(-s.d), 0), (52, 56, 58))
        s.box(d, 0, half, z + 0.55, z + 0.8, (74, 80, 80), 2.65, 2.55, METAL)
        self.letters(d, A, s, "barsolo", p * 1.0, self.lev[1][0] + 0.95, 4.4, 0.85, 0.3)
        s.box(d, half + 0.05, s.L - 0.05, z - 0.05, z + 0.95, pl((222, 222, 220)), 0.35)
        self.letters(d, A, s, "macelleria", half + (s.L - half) * 0.5, z + 0.08, min(9.0, s.L - half - 1), 0.75, 0.4)
        h = self.lev[-1][0] + self.lev[-1][1] - self.lev[0][0]
        s.box(d, half + 0.2, half + 2 * p - 0.6, self.lev[0][0] + 0.7, self.lev[0][0] + 0.9 + h * 0.72, (60, 62, 64), 0.34, 0.2, METAL)
        s.fill(d, A, "fitnesse", box(half + 0.25, self.lev[0][0] + 0.75, half + 2 * p - 0.65, self.lev[0][0] + 0.85 + h * 0.72), 0.36)


class Hotel(Casa):
    """23, Via Stazione 7: the steak house in dark boards before the orange hotel with stacks of pale balconies at its corners."""
    N = 23

    def dress(self, m, d, A, s, shape, ops, g, main):
        super().dress(m, d, A, s, shape, ops, g, main)
        low = shape.bounds[3] < self.gmax + 9.0
        if not low or not self.free(s) or s.L < 1.5:
            return
        cut = shapely.unary_union([o for o, _ in ops]) if ops else Polygon()
        s.panel(d, "mp_kit_doghe", shape.difference(cut), hue("mp_kit_doghe", (72, 50, 44)), 0.02, 2.4)
        if not main:
            return
        top = shape.bounds[3]
        z = self.gmax
        s.box(d, 0.1, s.L - 0.1, z + 3.35, min(top, z + 5.0), (58, 40, 36), 0.3, 0.0, METAL)
        h = min(1.0, min(top, z + 5.0) - z - 3.6)
        self.letters(d, A, s, "mildwest", s.L * 0.5, z + 3.5, h * 7.2, h, 0.33)
        self.letters(d, A, s, "burger", s.L * 0.12, z + 3.7, 2.2, 0.42, 0.33)
        self.letters(d, A, s, "steak", s.L * 0.87, z + 3.7, 2.6, 0.42, 0.33)
        cz.awning(d, s, 0.4, s.L - 1.4, z + 3.3, 2.2, 0.55, (236, 226, 204), 0.2)
        wood = hue("mp_kit_doghe", (134, 92, 62))
        a, b = s.L * 0.48, s.L - 1.6                              # the veranda
        for x in np.linspace(a, b, 5):
            u, v = s.uv(x, 2.1)
            m.box("mp_kit_doghe", u - 0.08, u + 0.08, v - 0.08, v + 0.08, z - 0.3, z + 2.75, wood, 2.4)
        for q in (0.35, 0.65, 0.95):
            cz.bx(d, s, a, b, z + q, z + q + 0.12, wood, 2.13, 2.07, "mp_kit_doghe")
        x = s.L - 0.75
        cz.bx(d, s, x - 0.6, x + 0.6, z + 2.4, z + 3.2, (196, 34, 42), 1.0, 0.9, METAL)
        s.fill(d, A, "montaldini", box(x - 0.58, z + 2.42, x + 0.58, z + 3.18), 1.012)

    def upper(self, m, d, A, s, shape, mat):
        super().upper(m, d, A, s, shape, mat)
        if self.look(s, DOWN) < 0.7 or s.L < 9 or np.ptp(shape.bounds[1::2]) < 6:
            return
        for z in self.storeys():
            if shape.bounds[1] + 1.6 < z < shape.bounds[3] - 2.0:
                for a, b in ((0.05, 3.3), (s.L - 3.3, s.L - 0.05)):
                    cz.balcony(m, d, A, s, a, b, z + 0.05, 1.2, 0.95, slab=(226, 226, 220), panel=(222, 224, 220))
        self.letters(d, A, s, "montaldini_t", s.L / 2, shape.bounds[3] + 0.25, 9.0, 1.1, -0.4)


class Pietra(Casa):
    """32, Via Stazione 9: white stone panels, two rows of deep square openings under the roof, bays of glass three floors high over the shops."""
    N = 32

    def openings(self, s, g, main):
        if self.look(s, DOWN) < 0.8 or s.L < 6:
            return super().openings(s, g, main)
        z = self.storeys()[3:]
        out = []
        n = max(2, round(s.L / 2.55))
        for i in range(n):
            x = (i + 0.5) * s.L / n
            out += [(rect(x, z[3] + 0.5, 1.75, 1.95), "nas_g"), (rect(x, z[4] + 0.75, 0.75, 0.75), "buio")]
        self.glass = [(0.5, s.L - 0.5)] if s.L < 12 else [(1.2, s.L * 0.44), (s.L * 0.56, s.L - 1.6)]
        for a, b in self.glass:
            k = max(2, round((b - a) / 2.3))
            for i in range(k):
                x0, x1 = a + i * (b - a) / k, a + (i + 1) * (b - a) / k
                out += [(box(x0 + 0.05, z[0] + 0.3, x1 - 0.05, z[3] - 0.35), "vetrata"), (box(x0 + 0.05, g + 0.1, x1 - 0.05, z[0] - 0.35), VET[i % 3] if i % 4 else "vet_g")]
        return out

    def dress(self, m, d, A, s, shape, ops, g, main):
        super().dress(m, d, A, s, shape, ops, g, main)
        if self.look(s, DOWN) < 0.8 or s.L < 6:
            return
        z = self.storeys()[3:]
        grey = (92, 100, 108)
        for a, b in self.glass:                                    # the steel of the bays
            for q in (z[0] - 0.2, z[1] + 0.05, z[2] + 0.05, z[3] - 0.38):
                s.box(d, a - 0.05, b + 0.05, q, q + 0.14, grey, 0.14, -0.2, METAL)
            k = max(2, round((b - a) / 2.3))
            for i in range(k + 1):
                x = a + i * (b - a) / k
                s.box(d, x - 0.07, x + 0.07, g, z[3] - 0.25, grey, 0.12, -0.2, METAL)
        if s.L < 12:
            return
        x0, x1 = self.glass[0][1], self.glass[1][0]                # the entrance between the bays: a dark hollow, louvres, the round pillar
        s.panel(d, METAL, box(x0 + 0.2, g + 0.05, x1 - 0.2, z[0] + 0.2), (34, 36, 40), 0.03)
        for q in np.arange(z[1], z[3] - 0.5, 0.28):
            s.box(d, x0 + 0.15, x1 - 0.15, q, q + 0.12, (168, 172, 174), 0.1, 0.0, METAL)
        column(m, s.uv((x0 + x1) / 2, 0.55), g, z[0] + 0.3, 0.32)
        s.box(d, x0 - 0.3, x1 + 0.3, z[0] + 0.3, z[0] + 0.75, pl((230, 230, 228)), 0.95)
        a, b = self.glass[0]
        for c, x, w in (("garbini", a + (b - a) * 0.55, 3.6), ("kuono", self.glass[1][0] + 2.0, 2.4), ("stivale", self.glass[1][1] - 2.8, 3.6)):
            self.letters(d, A, s, c, x, z[0] - 0.33, w, 0.42, 0.16)
        self.awnings(d, s, a, b, g + 2.85, (238, 236, 228), 1.8)
        self.letters(d, A, s, "pausa", (a + b) / 2, g + 2.15, 4.6, 0.19, 1.83)


class Scuderia(Casa):
    """24, Via Stazione 11: the yellow house whose tower looks down the street, with the arched door, the triple window, the painted frieze and the cross."""
    N = 24

    def tower(self, s):
        return self.look(s, (0.19, -0.98)) > 0.97 and 3.0 < s.L < 4.5

    def openings(self, s, g, main):
        if not self.tower(s):
            return super().openings(s, g, main) if s.L > 1.6 else []
        x, z = s.L / 2, self.storeys()[3:]
        return [(arch(x, g + 0.1, 2.1, 3.1, n=10), "arco"), (rect(x, z[0] + 0.1, 1.15, 2.3), "portafin")] + [(arch(x + q, z[1] + 0.35, 0.72, 2.3 + (0.45 if not q else 0), n=6), "fin_p") for q in (-0.85, 0.0, 0.85)]

    def dress(self, m, d, A, s, shape, ops, g, main):
        super().dress(m, d, A, s, shape, ops, g, main)
        if not self.tower(s):
            return
        x, z, w = s.L / 2, self.storeys()[3:], (238, 234, 222)
        ring = arch(x, g + 0.1, 2.9, 3.5, n=10).difference(arch(x, g - 1, 2.1, 4.2, n=10))
        s.plate(d, ring, pl(w), 0.0, 0.08)
        cz.balcony(m, d, A, s, x - 1.1, x + 1.1, z[0] + 0.05, 0.85, 0.95, slab=(200, 194, 182), panel=IRON, rail=True)
        s.box(d, x - 1.35, x + 1.35, z[1] + 0.12, z[1] + 0.3, pl(w), 0.14)
        top = shape.bounds[3]
        s.fill(d, A, "fregio", box(0.05, top - 1.35, s.L - 0.05, top - 0.15), 0.02)


class Garni(Casa):
    """74, Via Collegiata 1: the white palace over a low front of pale stone and glass along the road."""
    N = 74

    def dress(self, m, d, A, s, shape, ops, g, main):
        super().dress(m, d, A, s, shape, ops, g, main)
        if self.look(s, (0.05, -1.0)) < 0.95 or s.L < 10:
            return
        top = self.gmax + 0.25
        out = 2.6
        low = min(self.g(*s.uv(x, out + 0.8)) for x in np.linspace(0, s.L, 7)) - 0.5
        a, b = -1.0, s.L + 5.0
        t = Side(s.uv(a, out), s.uv(b, out))
        h = top - low
        ops = [(box(1.0 + i * 2.4, low + 0.6, 1.0 + i * 2.4 + 2.2, top - 0.55), "vet_g") for i in range(4)] if h > 2.6 else []
        gk.wall(m, d, A, t, box(0, low, t.L, top), ops, (222, 220, 212), SMOOTH, reveal=0.25)
        for p, q in ((s.uv(a, 0), t.a), (t.b, s.uv(b, 0))):
            Side(p, q).panel(m, SMOOTH, box(0, low, out, top), hue(SMOOTH, (214, 212, 204)), 0.0, 2.0)
        m_flat(m, SMOOTH, Polygon([t.a, t.b, s.uv(b, 0), s.uv(a, 0)]), top, hue(SMOOTH, (196, 194, 186)), 2.0)
        cz.sk.rail(m, d, [tuple(t.uv(x, -0.1)) for x in (0.1, t.L - 0.1)], top, 0.9, (206, 208, 206), post=2.6)
        self.letters(d, A, t, "rivo", t.L * 0.72, top - 0.95, 3.4, 0.6, 0.06)


class Geranio(Casa):
    """13: the long white hotel, white balconies all along its storeys; its name on the roof towards the lake."""
    N = 13

    def upper(self, m, d, A, s, shape, mat):
        super().upper(m, d, A, s, shape, mat)
        if s.L > 20 and np.ptp(shape.bounds[1::2]) > 6:
            for z in self.storeys()[3:]:
                if shape.bounds[1] + 0.3 < z < shape.bounds[3] - 2.0:
                    cz.balcony(m, d, A, s, 0.1, s.L - 0.1, z + 0.05, 1.4, 0.95, slab=(226, 226, 222), panel=WHITE)

    def top(self, m, d, main, z0):
        super().top(m, d, main, z0)
        s = Side(*uv((-5572.4, 19923.0), (-5528.8, 19928.6)))
        s = Side(s.uv(2, -1.5), s.uv(s.L - 2, -1.5))
        z = self.roof.z(s.uv(s.L / 2)) or self.eaves
        self.letters(d, self.A, s, "garanio", s.L * 0.72, z + 0.35, 13.0, 1.7, 0.0)
        for x in np.linspace(s.L * 0.72 - 6, s.L * 0.72 + 6, 7):
            s.box(d, x - 0.04, x + 0.04, z - 0.1, z + 1.9, (120, 122, 124), -0.05, -0.12, METAL)


SPECIAL = {c.N: c for c in (Portici, Negozi, Arancio, Palazzo, Ottica, Silo, Hotel, Pietra, Scuderia, Garni, Geranio)}
CASE = [SPECIAL.get(n) or type(f"Casa{n}", (Casa,), {"N": n}) for n in sorted({*ROWS, *SPECIAL})]
