"""The Casinò of Lugano and what stands round it, by hand from free photos (2026-12-25, michi: "puoi modellare manualmente
il casinò di lugano e dintorni?").

From the photos (docs/lugano_foto.md): the Casinò with its two hanging boxes of green glass round a dark steel frame, the
stone tower with rows of small white windows, the long walls cut with groups of upright slots under a strip of dark glass,
the plain high block at the north end with the letters, the flat canopy of the entrance, the banners along the kerb and the
hoops of the car park. The Palazzo dei Congressi, whole: raw concrete, a dark glazed ground floor, a ribbon of blue framed
windows between two deep bands, saw-tooth roof lights, the blind walls of the hall with its broken top. On Piazza Castello
the three drop-shaped canopies with a dark red underside over their round kiosks. The monument of the independence in the
gardens, and the wall of the Parco Ciani with its iron railing and banded stone piers. Names are parodies.

lugano_indipendenza.py has the houses round Piazza Indipendenza. Both are the finishing step `lugano_casino`.
"""
import math
import sys
from itertools import pairwise
import numpy as np
import shapely
from PIL import Image, ImageDraw
from shapely.geometry import LineString, MultiPoint, Point, Polygon, box
import case_kit as kit
import facciate as fc
import lugano_riva as lr
import lugano_vetrine as lv
import luoghi
from breno import Frame
from facciate import DEPTH, PLASTER, STONE, rect
from lugano_riva import GLASS_CELL, METAL, Extra, even, wrap

SLATE, PALE = (62, 66, 70), (212, 208, 198)
JOINT, STEEL = (150, 146, 138), (176, 178, 178)
CONCRETE, CONC_D = (176, 168, 150), (150, 142, 126)
WHITE = (255, 255, 255)
WIDE = ("roads/fences", "walls", "props/cartelloni")


class World(Extra):
    """A piece drawn in level coordinates: u = x, v = y."""
    F = Frame((0.0, 0.0), (1.0, 0.0))


def corners(poly):
    """The corners of a polygon clockwise, so that the outside is on the left of every side."""
    P = np.array(poly.exterior.coords)[:-1]
    return P[::-1] if poly.exterior.is_ccw else P


def panes(b, A, cell, pts, z0, z1, bay, closed=True):
    """Glass along a line (the outside on the left), one picture every `bay` m or so."""
    P = [np.asarray(p, float) for p in pts]
    for p, q in pairwise([*P, P[0]] if closed else P):
        e = q - p
        ln = float(np.hypot(*e))
        if ln < 0.3:
            continue
        n, m = max(1, round(ln / bay)), np.array([-e[1], e[0]]) / ln
        for i in range(n):
            s, t = p + e * i / n + m * 0.03, p + e * (i + 1) / n + m * 0.03
            b.d.face(GLASS_CELL, (*t, z0), (*s, z0), (*s, z1), (*t, z1), (*m, 0), WHITE, uvs=A.uv(cell))


def flag(d, A, x, y, z, cell, h=8.0, w=1.9, fh=1.3, t=(1.0, 0.0)):
    """A pole with its flag flying along t."""
    d.tube(METAL, [(x, y, z), (x, y, z + h)], 0.05, (214, 216, 216), k=6)
    fc.Front(d, d, A, 1.0, 0, 0).sheet((x, y), (x + t[0] * w, y + t[1] * w), z + h - fh - 0.15, z + h - 0.15, A.cells[cell])


# ---------------------------------------------------------------- the Casinò
def glass_box(f):
    """A box of pale green glass hanging out over the glazed ground floor, under the dark edge of the roof restaurant."""
    L, G = f.L, 272.0
    f.wall(f.z0, 277.0, (92, 90, 88), PLASTER, [(rect(f.x(s), G + 0.7, L / 4 - 0.35, 3.6), "veranda_c") for s in even(4)])
    f.wall(277.0, f.z1, (150, 186, 176), PLASTER, [])
    v, z0, z1 = DEPTH + 1.5, 277.0, f.z1 - 0.7
    f.d.box(METAL, 0.0, L, DEPTH, v, z0, z1, SLATE, 2.0, skip=("-v", "+v"))
    n, m = 4, 6
    for i in range(n):
        for j in range(m):
            f.d.picture(GLASS_CELL, (i + 0.5) * L / n, v, z0 + j * (z1 - z0) / m, L / n, (z1 - z0) / m, "+v", f.A, "lastra", off=0.0)
    for z in (z0, z1):
        f.d.box(METAL, 0.0, L, v, v + 0.05, z - 0.06, z + 0.06, SLATE)
    for s in (0.3, 0.75):                                    # the round columns under the box
        f.d.tube(METAL, [f.d.F.W(f.x(s), v - 0.5, G), f.d.F.W(f.x(s), v - 0.5, z0)], 0.22, SLATE, k=10)


def steel_frame(f):
    """The dark frame between the two boxes with its lit strip: laid round the shaft of the survey's shell, which stands
    1.2 m out of the boxes and 6 m over them."""
    L, T = f.L, 291.5
    f.wall(f.z0, T, SLATE, PLASTER, [(rect(L / 2, 272.0, L - 1.8, 3.6), "scura"), (rect(L / 2, 277.0, 1.5, T - 278.0), "striscia")])
    for u in (0.5, L - 0.5):
        f.m.box(METAL, u - 0.45, u + 0.45, -2.1, DEPTH + 0.85, f.z0, T, (96, 98, 98), 2.0)
    f.d.box(METAL, -0.1, L + 0.1, -2.2, DEPTH + 0.95, T, T + 0.25, SLATE, 2.0)
    f.sign("casinone", L / 2, 276.0, 2.8, 0.58)


def slabs(f, z0, z1, h=1.3, w=2.6):
    """The joints of a wall clad in slabs of stone."""
    zs = np.arange(z0, z1 - 0.3, h)
    for z in zs:
        f.d.box(STONE, 0, f.L, DEPTH - 0.01, DEPTH + 0.012, z - 0.02, z + 0.02, JOINT, skip=("-v",))
    for i, z in enumerate(zs[:-1]):
        for u in np.arange(w * (0.5 if i % 2 else 1.0), f.L - 0.4, w):
            f.d.box(STONE, u - 0.012, u + 0.012, DEPTH - 0.01, DEPTH + 0.01, z, z + h, JOINT, skip=("-v", "+z", "-z"))


def barcode(seed, entrance=False):
    """The long walls: courses of pale stone, groups of upright slots."""
    def draw(f):
        rng = np.random.default_rng(seed)
        L, G = f.L, 273.2
        doors = [(rect(f.x(0.36), G, 7.5, 3.4), "vetrata_l")] if entrance else []
        f.wall(f.z0, G + 0.5, (120, 118, 114), PLASTER, [(h, None) for h, _ in doors[:1]])
        keep = [h for h, _ in doors]
        holes = []
        for i, z in enumerate(np.arange(G + 1.6, f.z1 - 1.2, 1.3)):
            u = float(rng.uniform(0.8, 4.0))
            while u < L - 4.0:
                h = box(u, z + 0.12, u + 3.0, z + 1.18)
                if rng.random() < (0.45 if i < 2 else 0.8) and not any(h.intersects(q.buffer(0.6)) for q in keep):
                    holes.append((h, "barre"))
                u += 3.0 + float(rng.uniform(0.9, 4.2))
        f.wall(G + 0.5, f.z1, PALE, STONE, [*doors, *holes])
        for z in np.arange(G + 1.6, f.z1 - 0.3, 1.3):
            f.d.box(STONE, 0, L, DEPTH - 0.01, DEPTH + 0.012, z - 0.02, z + 0.02, JOINT, skip=("-v",))
        f.d.box(METAL, 0, L, 0.0, DEPTH + 0.08, f.z1 - 0.02, f.z1 + 0.08, (120, 122, 122), 2.0)
    return draw


def north_block(sign=False):
    """The plain high block: slabs of stone, nothing else but the letters."""
    def draw(f):
        f.wall(f.z0, f.z1, PALE, STONE, [])
        slabs(f, 274.0, f.z1)
        f.d.box(METAL, -0.05, f.L + 0.05, 0.0, DEPTH + 0.05, f.z1, f.z1 + 0.12, (150, 152, 152), 2.0)
        if sign:
            f.sign("casinone_g", f.x(0.26), f.z1 - 3.2, 11.0, 1.5)
    return draw


def dark_glass(f):
    """The strip of dark glass set back on the roof."""
    n = max(1, round(f.L / 3.0))
    w = f.L / n
    f.wall(f.z0, f.z1, SLATE, STONE, [(rect((i + 0.5) * w, f.z0 + 0.35, w - 0.12, f.z1 - f.z0 - 0.8), "nastro_n") for i in range(n)])
    f.d.box(METAL, -0.2, f.L + 0.2, 0.0, DEPTH + 0.5, f.z1 - 0.12, f.z1 + 0.2, SLATE, 2.0)


def roof_bar(f):
    """The restaurant on the roof behind a wide dark edge with its name."""
    dark_glass(f)
    f.d.box(METAL, -0.6, f.L + 0.6, 0.0, 3.4, f.z1 - 0.9, f.z1 + 0.45, (44, 47, 50), 2.0)
    f.sign("setten", f.L / 2, f.z1 - 0.72, 5.4, 1.0, v=3.4)


def tower_windows(f):
    """The office tower on the road: pairs of small white windows, the ground floor dark, a strip of little square holes at
    its north edge."""
    G, L = 272.6, f.L
    us = [f.x(s) + k * 0.62 for s in (0.1, 0.32, 0.54, 0.74) for k in (-1, 1)]
    holes = [(rect(u, G + 1.0, 0.95, 1.25), "f_nera_c") for u in us]
    holes += [(rect(u, G + 4.5 + 2.95 * i, 0.98, 1.3), "f_bianca") for i in range(4) for u in us]
    f.wall(f.z0, f.z1, PALE, STONE, holes)
    slabs(f, G + 1.2, f.z1, 1.48)
    for h, _ in holes[len(us):]:
        a, z, c, _ = h.bounds
        f.d.box(STONE, a - 0.06, c + 0.06, DEPTH, DEPTH + 0.1, z - 0.07, z, (236, 236, 232), 2.0, skip=("-v",))
    for i in range(6):
        f.d.picture("mp_kit_cut", f.x(0.915), DEPTH, G + 1.4 + 2.3 * i, 0.92, 2.3, "+v", f.A, "forellini", off=0.012)
    f.band(f.z1 - 0.1, 0.2, 0.1, (150, 148, 142))


def tower_blind(f):
    f.wall(f.z0, f.z1, PALE, STONE, [])
    slabs(f, 273.8, f.z1, 1.48, 1.6)
    f.band(f.z1 - 0.1, 0.2, 0.1, (150, 148, 142))


CANOPY = [(6655.6, 1509.0), (6662.2, 1510.2), (6663.7, 1499.6), (6657.2, 1498.3)]
KERB = [(6667.8, 1531.0), (6668.2, 1524.5), (6668.7, 1518.0), (6669.2, 1512.0), (6669.8, 1506.0), (6670.4, 1500.0), (6670.6, 1494.0)]
HOOPS = [((6667.0, y), (-0.1, 1.0)) for y in (1545.0, 1541.5, 1538.0, 1534.5)]
HOOPS += [((x, 1544.5), (1.0, 0.1)) for x in (6645.5, 6649.0, 6652.5)]       # 2 m south of the photo: the level's road runs there
HOOPS += [((6667.4, 1485.2), (0.5, 0.86)), ((6665.0, 1482.2), (0.64, 0.77)), ((6662.2, 1479.6), (0.74, 0.67)), ((6659.3, 1477.3), (0.8, 0.6))]


class CasinoForecourt(World):
    """The canopy over the entrance, the banners, the hoops round the car park, the terrace under the glass boxes. It takes
    the white tent away that the automatic pass put where the canopy is."""
    ZLO, ZHI = 273.0, 283.0
    WIDE = True
    KEEP_WALLS = False

    def outline(self):
        return Polygon([(6653.9, 1509.8), (6665.0, 1511.2), (6666.0, 1496.0), (6655.9, 1494.9)])

    def build(self, A, g):
        d, m = self.d, self.m
        zu, zt = 277.0, 278.0
        outer = CANOPY
        inner = [(p[0] * 0.86 + q[0] * 0.14, p[1] * 0.86 + q[1] * 0.14) for p, q in zip(CANOPY, (CANOPY[3], CANOPY[3], CANOPY[0], CANOPY[0]))]
        for (a, b), (c, e) in zip(pairwise([*outer, outer[0]]), pairwise([*inner, inner[0]])):      # edges leaning in towards the ground
            n = np.array([-(b[1] - a[1]), b[0] - a[0]]) / math.dist(a, b)
            m.face(STONE, (*c, zu), (*e, zu), (*b, zt), (*a, zt), (*n, -0.25), SLATE, 2.0)
        m.poly_flat(STONE, outer, zt, True, (206, 202, 192), 2.0)
        m.poly_flat(STONE, inner, zu, False, (92, 90, 88), 2.0)
        a, b = np.array(CANOPY[2]), np.array(CANOPY[1])      # letters on the edge towards the road
        t = (b - a) / math.dist(a, b)
        n = np.array([t[1], -t[0]])
        c = (a + b) / 2 + n * 0.12
        for lay, wd, k in (("stella", 1.0, -4.1), ("casinone_v", 7.4, 0.35)):
            p, q = c + t * (k - wd / 2), c + t * (k + wd / 2)
            d.face("mp_kit_cut", (*p, zt - 0.95), (*q, zt - 0.95), (*q, zt - 0.05), (*p, zt - 0.05), (*n, 0), WHITE, uvs=A.uv(lay))
        G = g(6661.8, 1500.6)                                # the slanted dark fin that carries it
        m.prism(STONE, [(6660.6, 1500.3), (6660.9, 1499.4), (6663.0, 1500.0), (6662.7, 1500.9)], G - 0.4, zu + 0.1, (50, 52, 55), 2.0)
        m.prism(STONE, [(6660.4, 1509.2), (6660.5, 1508.6), (6661.6, 1508.8), (6661.5, 1509.4)], g(6661, 1509) - 0.4, zu + 0.1, (50, 52, 55), 2.0)
        for i, (x, y) in enumerate(KERB):                    # tall upright banners
            z = g(x, y) - 0.2
            d.tube(METAL, [(x, y, z), (x, y, z + 9.2)], 0.06, STEEL, k=6)
            c = "stendardo_b" if i % 2 else "stendardo_n"
            fc.Front(d, d, A, 1.0, 0, 0).sheet((x, y), (x - 0.35, y + 1.1), z + 4.9, z + 9.1, A.cells[c])
        for (x, y), t in HOOPS:
            t = np.array(t) / np.hypot(*t) * 0.95
            z = g(x, y)
            p, q = np.array([x, y]) - t, np.array([x, y]) + t
            k = t * 0.16
            m.tube(METAL, [(*p, z - 0.2), (*p, z + 0.75), (*(p + k), z + 0.9), (*(q - k), z + 0.9), (*q, z + 0.75), (*q, z - 0.2)], 0.055, STEEL, k=6)
        bed = [(6652.6, 1476.6), (6657.3, 1477.4), (6656.6, 1473.9), (6653.4, 1471.6)]     # the planted corner of the terrace
        z = g(6655, 1475)
        m.prism(STONE, [np.array(p) for p in bed], z - 0.6, z + 0.95, (74, 58, 50), 2.0)
        rng = np.random.default_rng(77)
        P = [np.array(p) for p in (*bed[1:], bed[0])]
        for p, q in pairwise(P[:3]):
            for s in np.linspace(0.1, 0.9, 5):
                c = p + (q - p) * s + (np.array([6654.6, 1475.2]) - (p + (q - p) * s)) * 0.2
                for t in range(6):                           # the red leaves of the cordylines
                    a = t * math.pi / 3 + float(rng.random())
                    e = np.array([math.cos(a), math.sin(a)]) * 0.55
                    d.quad(STONE, [(*c, z + 0.9), (*(c + e * 0.5 + e[::-1] * 0.1), z + 1.5), (*(c + e), z + 1.75), (*(c + e * 0.5 - e[::-1] * 0.1), z + 1.45)],
                           (0, 0, 1), [(0, 0), (1, 0), (1, 1), (0, 1)], (128, 44, 48))


class CasinoRoof(World):
    """The machine rooms on the roof, grey instead of a house's yellow."""
    ZLO, ZHI = 289.35, 293.0
    KEEP_WALLS = False
    BLOCK = ((6628.5, 1492.0), (6626.3, 1506.0), (6638.6, 1508.0), (6640.9, 1494.0))

    def outline(self):
        return Polygon(self.BLOCK).buffer(0.8, join_style="mitre")

    def build(self, A, g):
        P = self.BLOCK
        self.m.prism(METAL, P, 288.9, 291.9, (128, 130, 128), 2.0, top_col=(110, 110, 106))
        for (x0, y0), (x1, y1) in (((6641.5, 1496.0), (6651.5, 1497.7)), ((6641.0, 1499.0), (6651.0, 1500.7)), ((6646.5, 1492.0), (6644.5, 1507.0))):
            self.d.prism(METAL, corners(LineString([(x0, y0), (x1, y1)]).buffer(0.5, cap_style="flat")), 289.3, 290.4, (186, 188, 188), 2.0)


B = fc.building
CAS_S = [(6653.01, 1473.49), (6628.46, 1469.35)]
CASINO = (
    B("CasinoVetroEst", CAS_S[0], (6643.22, 1471.84), 269.8, 285.0, glass_box),
    B("CasinoVetroOvest", (6638.17, 1470.99), CAS_S[1], 269.8, 285.0, glass_box),
    B("CasinoFianco", (6652.29, 1477.73), (6653.01, 1473.49), 269.8, 285.0, lambda f: f.wall(f.z0, f.z1, SLATE, PLASTER, [])),
    B("CasinoTelaio", (6643.43, 1470.61), (6638.38, 1469.76), 269.8, 285.0, steel_frame, -6.3),
    B("CasinoSeven", (6652.3, 1477.68), (6642.83, 1476.09), 285.1, 289.5, roof_bar),
    B("CasinoSevenOvest", (6636.94, 1475.17), (6628.74, 1473.83), 285.1, 289.5, roof_bar),
    B("CasinoSeraSu", (6628.74, 1473.83), (6626.66, 1486.53), 285.1, 289.5, dark_glass),
    B("CasinoLungo", (6649.66, 1537.01), (6656.70, 1489.64), 270.3, 284.9, barcode(4, True)),
    B("CasinoNastro", (6648.13, 1530.57), (6654.87, 1489.36), 285.0, 289.2, dark_glass),
    B("CasinoNastroNord", (6644.37, 1529.96), (6648.13, 1530.57), 285.0, 289.2, dark_glass),
    B("CasinoTorreNord", (6654.87, 1489.36), (6656.70, 1489.66), 284.9, 289.2, north_block()),
    *wrap("CasinoTorre", [(6656.70, 1489.66), (6658.48, 1478.78), (6652.29, 1477.73)], 269.9, 289.2, [tower_windows, tower_blind]),
    B("CasinoSeraA", (6628.46, 1469.35), (6626.04, 1483.64), 269.8, 285.0, barcode(7)),
    B("CasinoSeraB", (6626.32, 1488.60), (6620.20, 1526.00), 269.9, 289.4, barcode(9)),
    B("CasinoSeraC", (6626.90, 1483.80), (6626.32, 1488.60), 269.9, 289.4, north_block()),
    *wrap("CasinoNord", [(6618.91, 1525.79), (6616.80, 1538.28), (6642.30, 1542.59), (6644.39, 1529.96)], 270.3, 291.8,
          [north_block(), north_block(True), north_block()]),
    B("CasinoNordBasso", (6643.32, 1535.95), (6649.98, 1537.06), 270.3, 284.9, north_block()),
    CasinoForecourt, CasinoRoof,
)

# ---------------------------------------------------------------- Palazzo dei Congressi
OFFICE = Polygon([(6680.7, 1612.8), (6685.6, 1613.5), (6686.0, 1616.3), (6698.6, 1617.9), (6698.6, 1588.4), (6695.5, 1585.4), (6687.9, 1585.0),
                  (6686.0, 1589.6), (6684.9, 1596.6), (6682.6, 1597.2), (6681.3, 1606.0)])
FOYER = Polygon([(6695.8, 1619.4), (6730.6, 1624.1), (6734.6, 1619.0), (6735.8, 1613.6), (6745.8, 1614.4), (6751.0, 1609.0), (6783.2, 1611.0),
                 (6783.3, 1605.5), (6780.1, 1602.0), (6780.6, 1594.5), (6778.3, 1591.0), (6767.9, 1589.0), (6763.5, 1593.6), (6754.0, 1592.3),
                 (6751.4, 1588.6), (6738.5, 1587.4), (6735.6, 1590.0), (6723.0, 1589.6), (6720.5, 1591.8), (6707.5, 1590.0), (6705.2, 1583.4),
                 (6692.5, 1582.0), (6690.0, 1588.0), (6690.0, 1610.0)])
STAGE = Polygon([(6700.3, 1617.8), (6731.0, 1621.6), (6732.6, 1600.5), (6731.8, 1594.2), (6702.6, 1591.2), (6700.3, 1600.0)])
HALL = [(6746.6, 1620.2, 281.6), (6754.5, 1638.3, 282.2), (6762.0, 1639.4, 284.0), (6767.0, 1640.1, 283.6), (6775.2, 1641.3, 282.0), (6778.1, 1638.1, 281.6),
        (6780.1, 1638.2, 281.6), (6780.3, 1630.2, 281.8), (6784.7, 1626.5, 281.8), (6785.8, 1615.3, 281.8), (6783.2, 1611.0, 281.8),
        (6776.0, 1605.6, 282.6), (6764.0, 1604.4, 282.6), (6753.3, 1609.0, 282.2), (6749.5, 1613.5, 281.8)]


STOREY, STOREY_TOP = box(6710.7, 1628.7, 6768.3, 1660.3), 273.72       # the car park under the square (rampe_lugano.py), its ceiling


def wall_feet(p, q):
    """[(from, to, height of the foot)] of a wall p-q, from and to as parts of its length: deep in the ground, over the car
    park only down to its ceiling (the foot at 270 stood across the south aisle, 2026-12-27)."""
    e = np.asarray(q, float) - p
    inside = LineString([p, q]).intersection(STOREY)
    if inside.length < 1e-6:
        return [(0.0, 1.0, 270.0)]
    s, t = sorted(float((np.array(c) - p) @ e / (e @ e)) for c in inside.coords)
    return [(a, b, z) for a, b, z in ((0.0, s, 270.0), (s, t, STOREY_TOP), (t, 1.0, 270.0)) if b - a > 1e-6]


class Congressi(World):
    """The whole building in place of the survey's: a low glazed part between two bands of concrete, the office block on the
    road, the raised hall with its saw-tooth lights, the blind auditorium."""
    ZLO, ZHI = 268.0, 290.0
    KEEP_WALLS = False
    WIDE = True

    def outline(self):
        hall = Polygon([p[:2] for p in HALL])
        more = [box(6659.5, 1596.0, 6682.0, 1630.0), box(6731.0, 1611.0, 6748.6, 1623.0), box(6770.0, 1627.0, 6788.0, 1645.0)]     # boards, passage, a wing
        return shapely.unary_union([OFFICE, FOYER, hall]).buffer(2.4, join_style="mitre").difference(box(6731.5, 1570.0, 6759.5, 1587.2)).union(shapely.unary_union(more))

    def build(self, A, g):
        m, d = self.m, self.d
        core = FOYER.buffer(-1.7, join_style="mitre")
        c, up = corners(core), corners(FOYER.buffer(-1.1, join_style="mitre"))
        m.ring(STONE, c, 270.0, 280.0, (46, 48, 50), 2.0)
        panes(self, A, "vetro_c", c, 274.0, 277.3, 2.4)
        m.prism(STONE, corners(FOYER), 277.1, 278.35, CONCRETE, 2.0, bottom=True)
        m.ring(STONE, up, 278.3, 279.8, (46, 48, 50), 2.0)
        panes(self, A, "nastro_b", up, 278.35, 279.75, 2.6)
        m.prism(STONE, corners(FOYER.buffer(0.15, join_style="mitre")), 279.7, 280.9, CONCRETE, 2.0, top_mat=STONE, top_col=(206, 198, 182), bottom=True)
        m.ring(METAL, corners(FOYER.buffer(0.22, join_style="mitre")), 280.82, 280.95, (150, 150, 146), 2.0)
        line = core.exterior.buffer(0.02).exterior if core.interiors else core.exterior
        off = LineString(core.buffer(0.75, join_style="mitre").exterior.coords)
        for s in np.arange(1.0, off.length, line.length / round(line.length / 4.8)):     # the piers under the first floor
            p = off.interpolate(s)
            if not OFFICE.contains(p):
                m.box(STONE, p.x - 0.25, p.x + 0.25, p.y - 0.3, p.y + 0.3, min(g(p.x, p.y), 274.4) - 0.6, 277.15, CONC_D, 2.0)
        rail = [(6696.4, 1619.0), (6730.3, 1623.7), (6734.2, 1618.8), (6735.3, 1613.2), (6745.6, 1614.0)]      # the blue rail over the parapet
        d.tube(METAL, [(*p, 278.75) for p in rail], 0.05, (52, 112, 170), k=5)
        for a, b in pairwise(rail):
            n = max(1, round(math.dist(a, b) / 3.0))
            for i in range(n):
                p = np.array(a) + (np.array(b) - a) * i / n
                d.tube(METAL, [(*p, 278.3), (*p, 278.75)], 0.035, (52, 112, 170), k=4)
        P = [(6734.6, 1613.0), (6734.8, 1619.8), (6746.6, 1620.4), (6746.4, 1613.6)]       # the low roof over the passage to the hall
        m.prism(STONE, P, 276.6, 277.1, CONCRETE, 2.0, bottom=True)
        for x in (6736.0, 6745.4):
            m.box(STONE, x - 0.2, x + 0.2, 1619.1, 1619.5, 273.4, 276.65, CONC_D, 2.0)
        # the raised hall and its lights: seven teeth, glass to the north
        m.prism(STONE, corners(STAGE), 280.8, 283.0, CONCRETE, 2.0, top_col=(206, 198, 182))
        for y in np.arange(1603.2, 1615.4, 1.75):
            x0, x1 = 6700.9, 6731.0
            a, b = (y, y + 1.55)
            m.face(METAL, (x0, a, 283.0), (x1, a + 0.0, 283.0), (x1, b, 284.35), (x0, b, 284.35), (0, -0.66, 0.75), (196, 190, 178), 2.0)
            m.face(METAL, (x0, b, 283.0), (x1, b, 283.0), (x1, b, 284.35), (x0, b, 284.35), (0, 1, 0), (70, 78, 84), 2.0)
            for x, s in ((x0, -1), (x1, 1)):
                m.tri(METAL, [(x, a, 283.0), (x, b, 283.0), (x, b, 284.35)], (s, 0, 0), [(0, 0), (1, 0), (1, 1)], (186, 182, 170))
        self.auditorium(A)
        for i, k in enumerate(("cantone", "svizzera", "comune", "svizzera", "comune", "cantone")):       # the flags before the foyer
            x = 6700.0 + 4.6 * i
            flag(d, A, x, 1627.0, g(x, 1627.0) - 0.1, k, t=(0.97, 0.24))

    def auditorium(self, A):
        m, d = self.m, self.d
        H = [np.array(p, float) for p in HALL]
        for p, q in pairwise([*H, H[0]]):
            e = q[:2] - p[:2]
            ln = np.hypot(*e)
            n = np.array([-e[1], e[0]]) / ln
            for s, t, foot in wall_feet(p[:2], q[:2]):
                a, b = p + (q - p) * s, p + (q - p) * t
                m.quad(STONE, [(*a[:2], foot), (*b[:2], foot), b, a], (*n, 0),
                       [(s * ln / 2, foot / 2), (t * ln / 2, foot / 2), (t * ln / 2, b[2] / 2), (s * ln / 2, a[2] / 2)], CONCRETE)
            for z in (277.6, 279.9):                         # the seams of the shuttering
                a, b = p[:2] + n * 0.012, q[:2] + n * 0.012
                d.face(STONE, (*a, z), (*b, z), (*b, z + 0.03), (*a, z + 0.03), (*n, 0), CONC_D, 2.0)
            d.quad(METAL, [(*(p[:2] + n * 0.08), p[2] - 0.12), (*(q[:2] + n * 0.08), q[2] - 0.12), (*(q[:2] + n * 0.08), q[2] + 0.06), (*(p[:2] + n * 0.08), p[2] + 0.06)],
                   (*n, 0), [(0, 0), (1, 0), (1, 1), (0, 1)], (164, 162, 156))
        for t in shapely.constrained_delaunay_triangles(Polygon([p[:2] for p in H])).geoms:
            P = [min(H, key=lambda h: math.dist(h[:2], c)) for c in np.array(t.exterior.coords)[:3]]
            m.tri(STONE, P, (0, 0, 1), [(p[0] / 2, p[1] / 2) for p in P], (206, 198, 182))
        for i in range(5):                                   # the steps of the roof over the seats
            arc = Point(6765.5, 1662.0).buffer(37.0 + 2.6 * i, quad_segs=24).exterior.intersection(Polygon([p[:2] for p in H]).buffer(-1.0))
            for g_ in getattr(arc, "geoms", [arc]):
                if g_.length > 3:
                    d.prism(STONE, corners(g_.buffer(0.5, cap_style="flat")), 281.0, 283.1 - 0.12 * i, (190, 182, 166), 2.0)
        a, b = np.array(HALL[1][:2]), np.array(HALL[4][:2])
        F = Frame(tuple(a), tuple(b))                        # what is on the wall towards the square
        for k, u, w, z, h in (("arte", 3.6, 3.0, 276.4, 4.4), ("porta_c", 15.5, 2.2, 274.3, 2.5)):
            P = [F.W(u + s * w / 2, 0.05, zz) for s, zz in ((1, z), (-1, z), (-1, z + h), (1, z + h))]
            d.quad(GLASS_CELL, P, (*F.N, 0), A.uv(k), WHITE)
        P = [F.W(*p, 277.0)[:2] for p in ((13.9, 0), (17.1, 0), (17.1, 1.4), (13.9, 1.4))]
        d.prism(STONE, P, 277.0, 277.18, CONC_D, 2.0, bottom=True)


def office(lights, logo=None, G=274.2):
    """A side of the office block: raw concrete, ribbons of blue framed windows (z over the ground, height, share, share)."""
    def draw(f):
        holes = []
        for z, h, s0, s1 in lights:
            a, b = sorted((f.x(s0), f.x(s1)))
            n = max(1, round((b - a) / 2.6))
            w = (b - a) / n
            holes += [(rect(a + (i + 0.5) * w, G + z, w - 0.1, h), "nastro_b") for i in range(n)]
        f.wall(f.z0, f.z1, CONCRETE, STONE, holes)
        for z in np.arange(G + 2.4, f.z1, 2.4):
            f.d.box(STONE, 0, f.L, DEPTH - 0.01, DEPTH + 0.01, z - 0.015, z + 0.015, CONC_D, skip=("-v",))
        for z, _, s0, s1 in lights:
            a, b = sorted((f.x(s0), f.x(s1)))
            f.d.box(STONE, a - 0.1, b + 0.1, DEPTH, DEPTH + 0.12, G + z - 0.12, G + z, CONC_D, 2.0, skip=("-v",))
        f.d.box(STONE, -0.1, f.L + 0.1, -0.5, DEPTH + 0.14, f.z1 - 0.55, f.z1, CONCRETE, 2.0)
        if logo:
            s, z, w = logo
            f.sign("citta", f.x(s), G + z, w, w)
    return draw


def terrace(f):
    """The south end of the block: two floors of windows behind a deep parapet."""
    office(((1.0, 1.8, 0.05, 0.95), (4.3, 1.6, 0.05, 0.95), (7.3, 1.5, 0.05, 0.95)))(f)
    for z in (277.4, 280.5):
        f.d.box(STONE, -0.2, f.L + 0.2, DEPTH, DEPTH + 1.0, z - 0.2, z + 0.75, CONCRETE, 2.0, skip=("-v",))


OFF = [tuple(p) for p in OFFICE.exterior.coords]
UFFICI = (
    *wrap("Uffici", [OFF[9], OFF[10], OFF[0], OFF[1], OFF[2], OFF[3]], 270.0, 284.1,
          [office(((7.4, 1.6, 0.0, 1.0), (1.2, 1.5, 0.5, 0.95)), None), office(((7.4, 1.6, 0.0, 1.0),), (0.5, 2.2, 3.4)),
           office(((7.4, 1.6, 0.0, 1.0),)), office(()), office((), (0.5, 3.3, 4.6))]),
    *wrap("UfficiSud", [OFF[6], OFF[7], OFF[8]], 270.0, 284.1, [terrace] * 2),
)


class OfficeBlock(World):
    """The body behind the fronts of the office block."""

    def build(self, A, g):
        self.m.prism(STONE, corners(OFFICE), 270.0, 283.9, CONCRETE, 2.0, top_col=(200, 190, 172))
        self.d.prism(STONE, corners(box(6685.5, 1599.0, 6695.5, 1608.0)), 283.8, 285.0, CONCRETE, 2.0, top_col=(196, 186, 168))


# ---------------------------------------------------------------- Piazza Castello
def drop(big, small):
    """The outline of a drop: the hull of a large circle and a small one (x, y, radius), rounded."""
    h = MultiPoint([p for x, y, r in (big, small) for p in Point(x, y).buffer(r, quad_segs=10).exterior.coords]).convex_hull
    return h.buffer(1.2, quad_segs=6).buffer(-1.0, quad_segs=6)


EDGE, SEAM = (206, 200, 186), (150, 146, 136)
KIOSKS = ("chiosco_bar", "chiosco_giornali", "chiosco_pane")
DROPS = (((6694.0, 1654.0, 5.4), (6704.0, 1653.6, 1.7)), ((6756.2, 1658.0, 5.6), (6752.6, 1649.6, 1.9)), ((6781.6, 1659.8, 5.3), (6771.9, 1661.5, 2.0)))


class Castello(World):
    """The three canopies and their kiosks (the ramps of the car park are rampe_lugano.py)."""
    ZLO, ZHI = 274.15, 283.0
    KEEP_WALLS = False
    WIDE = True

    def outline(self):
        return shapely.unary_union([*[drop(a, b).buffer(2.4) for a, b in DROPS], box(6768.0, 1660.0, 6784.0, 1669.0)])

    def build(self, A, g):
        m, d = self.m, self.d
        for a, b in DROPS:
            top = corners(shapely.segmentize(drop(a, b), 1.6))
            c = np.array([(a[0] * 2 + b[0]) / 3, (a[1] * 2 + b[1]) / 3])
            G = g(a[0], a[1])
            z0, z1 = G + 3.5, G + 5.1
            low = c + (top - c) * 0.86
            for i in range(len(top)):                        # the leaning edge, clad in sheets of metal with a seam at every joint
                j = (i + 1) % len(top)
                e = top[j] - top[i]
                n = np.array([-e[1], e[0]]) / max(np.hypot(*e), 1e-6)
                m.quad(STONE, [(*low[i], z0), (*low[j], z0), (*top[j], z1), (*top[i], z1)], (*n, -0.4), [(i, 0), (i + 1, 0), (i + 1, 1), (i, 1)], EDGE)
                d.tube(METAL, [(*(low[i] + n * 0.01), z0 + 0.02), (*(top[i] + n * 0.01), z1 - 0.1)], 0.022, SEAM, k=4)
            m.poly_flat(STONE, low, z0, False, (118, 34, 44), 2.0)
            m.poly_flat(STONE, top, z1, True, (92, 90, 86), 2.0)
            d.ring(METAL, corners(Polygon(top).buffer(0.09)), z1 - 0.16, z1 + 0.1, (74, 76, 78))                      # the edge of the roof: a dark metal lip,
            d.ring(METAL, corners(Polygon(low).buffer(0.05)), z0 - 0.07, z0 + 0.05, (74, 76, 78))                     # another where the edge meets the red ceiling
            for t in np.linspace(0, 2 * math.pi, 10, endpoint=False):                                                  # lamps sunk into the ceiling round the kiosk
                x, y = a[0] + a[2] * 0.72 * math.cos(t), a[1] + a[2] * 0.72 * math.sin(t)
                if Polygon(low).buffer(-0.25).contains(Point(x, y)):
                    d.poly_flat(METAL, corners(Point(x, y).buffer(0.13, quad_segs=2)), z0 - 0.015, False, (255, 246, 224), 1.0)
            k = corners(Point(a[0], a[1]).buffer(a[2] * 0.56, quad_segs=5))
            m.ring(STONE, k, G - 0.6, z0 + 0.02, (74, 80, 84), 2.0)                                                    # (dark as its glass: from afar only this is drawn)
            out = corners(Point(a[0], a[1]).buffer(a[2] * 0.56 + 0.05, quad_segs=5))
            d.ring(STONE, out, G - 0.4, G + 0.32, (150, 146, 138), 2.0)                                               # a foot of granite, glass over it, a head of dark metal
            d.ring(METAL, out, z0 - 0.5, z0 - 0.02, (52, 56, 58))
            here = KIOSKS[DROPS.index((a, b))]
            for s in range(len(k)):
                p, q = k[s], k[(s + 1) % len(k)]
                e = q - p
                n = np.array([-e[1], e[0]]) / np.hypot(*e)
                door = s == 5
                lo = G + 0.02 if door else G + 0.32
                p, q = p + n * (0.06 if door else 0.03), q + n * (0.06 if door else 0.03)
                d.face(GLASS_CELL, (*q, lo), (*p, lo), (*p, z0 - 0.5), (*q, z0 - 0.5), (*n, 0), WHITE, uvs=A.uv("porta_k" if door else "vetro_c" if s % 3 == 2 else here))
                d.box(METAL, k[s][0] - 0.045, k[s][0] + 0.045, k[s][1] - 0.045, k[s][1] + 0.045, G + 0.3, z0, (52, 56, 58), skip=("-z", "+z"))


# ---------------------------------------------------------------- the monument of the independence
class Monument(World):
    """Three curved steps, the block with its bronze reliefs under a round top, the tapering eight-sided needle."""
    C = (6639.8, 1609.2)

    def build(self, A, g):
        m, d = self.m, self.d
        x, y = self.C
        G = min(g(x + a, y + b) for a in (-3, 3) for b in (-3, 3))
        GRAN, WORN, BRONZE = (206, 196, 184), (168, 164, 154), (66, 92, 82)
        at = lambda r, n=8, k=0.5: [(x + r * math.cos(2 * math.pi * (i + k) / n), y + r * math.sin(2 * math.pi * (i + k) / n)) for i in range(n)]
        for i, r in enumerate((4.3, 3.8, 3.3)):              # a square with a round apse on every side
            s = shapely.unary_union([box(x - r * 0.82, y - r * 0.82, x + r * 0.82, y + r * 0.82), *[
                Point(x + a * r * 0.42, y + b * r * 0.42).buffer(r * 0.68, quad_segs=6) for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))]])
            m.prism(STONE, corners(s), G - 0.4, G + 0.3 * (i + 1), (186, 178, 166), 2.0)
        z = G + 0.9
        sq = lambda r: corners(box(x - r, y - r, x + r, y + r))
        for r, h, c in ((2.0, 0.55, GRAN), (1.85, 0.3, GRAN), (1.62, 2.1, GRAN), (1.8, 0.14, WORN), (1.95, 0.22, WORN)):
            m.prism(STONE, sq(r), z, z + h, c, 2.0, bottom=True)
            if h > 2:
                for a, b, k in ((1, 0, "bronzo"), (-1, 0, "bronzo"), (0, 1, "lapide"), (0, -1, "lapide")):
                    n, t = np.array([a, b]), np.array([-b, a])
                    p, w = np.array([x, y]) + n * (r + 0.03), 2.5
                    d.face(GLASS_CELL, (*(p - t * w / 2), z + 0.25), (*(p + t * w / 2), z + 0.25), (*(p + t * w / 2), z + 1.9), (*(p - t * w / 2), z + 1.9),
                           (*n, 0), WHITE, uvs=A.uv(k))
            z += h
        for a, b in ((0, 1), (0, -1)):                       # the round tops with a bronze wreath
            c, k = np.array([x, y + b * 1.0]), 10
            P = [(1.15 * math.cos(math.pi * i / k), 1.0 * math.sin(math.pi * i / k)) for i in range(k + 1)]
            for (u0, w0), (u1, w1) in pairwise(P):
                m.quad(STONE, [(c[0] + u0, c[1] - 0.75, z + w0), (c[0] + u1, c[1] - 0.75, z + w1), (c[0] + u1, c[1] + 0.75, z + w1), (c[0] + u0, c[1] + 0.75, z + w0)],
                       (u0 + u1, 0, w0 + w1), [(0, 0), (1, 0), (1, 1), (0, 1)], WORN)
                m.tri(STONE, [(c[0], c[1] + b * 0.75, z), (c[0] + u0, c[1] + b * 0.75, z + w0), (c[0] + u1, c[1] + b * 0.75, z + w1)], (0, b, 0), [(0, 0), (1, 0), (1, 1)], WORN)
            d.blob(STONE, (c[0], c[1] + b * 0.8, z + 0.35), (0.62, 0.12, 0.7), BRONZE, np.random.default_rng(3), k=7)
        for r, h in ((1.45, 0.35), (1.15, 0.35), (0.9, 0.5)):
            m.prism(STONE, at(r), z, z + h, WORN, 2.0)
            z += h

        def taper(r0, r1, h, col):
            nonlocal z
            P, Q = at(r0), at(r1)
            for i in range(8):
                j = (i + 1) % 8
                n = (np.add(P[i], P[j]) / 2 - (x, y))
                m.quad(STONE, [(*P[i], z), (*P[j], z), (*Q[j], z + h), (*Q[i], z + h)], (*n, 0.05), [(0, 0), (0.4, 0), (0.4, h / 2), (0, h / 2)], col)
            z += h
        taper(0.66, 0.72, 2.2, WORN)
        m.prism(STONE, at(0.95), z, z + 0.3, WORN, 2.0, bottom=True)
        z += 0.3
        taper(0.62, 0.42, 5.4, (178, 172, 160))
        for i in range(4):                                   # the four small figures round the needle
            a = math.pi / 2 * i + math.pi / 4
            d.blob(STONE, (x + 0.42 * math.cos(a), y + 0.42 * math.sin(a), z + 0.35), (0.26, 0.26, 0.75), (128, 126, 118), np.random.default_rng(i), k=6)
        taper(0.42, 0.24, 2.6, (178, 172, 160))
        m.prism(STONE, at(0.34), z, z + 0.15, WORN, 2.0, bottom=True)
        d.blob(METAL, (x, y, z + 0.4), (0.24, 0.24, 0.26), BRONZE, np.random.default_rng(9), k=6)
        d.tube(METAL, [(x, y, z + 0.5), (x, y, z + 1.6)], 0.035, BRONZE, k=5)
        d.tube(METAL, [(x - 0.3, y, z + 1.2), (x + 0.3, y, z + 1.2)], 0.035, BRONZE, k=5)


# ---------------------------------------------------------------- the wall of the Parco Ciani along the road
PARK = [(6690.3, 1469.4, 273.0), (6688.7, 1480.5, 273.6), (6686.9, 1490.0, 273.4), (6685.2, 1500.0, 273.6), (6683.9, 1509.5, 273.6), (6683.1, 1520.3, 273.9),
        (6681.8, 1531.1, 274.0), (6680.4, 1539.3, 274.3), (6678.7, 1553.0, 274.35), (6678.1, 1557.4, 274.35), (6677.1, 1567.7, 274.4), (6676.4, 1574.4, 274.4)]
GATE = (82.4, 87.2)          # m along the wall: where the path of the level goes into the park


class ParkWall(World):
    """The iron railing on the low wall, banded piers with a ball every 16 m, the open gate. The wire fence that stood on the
    wall goes, and the wall itself in the gate."""
    ZLO, ZHI = 272.2, 277.0
    KEEP_WALLS = False
    WIDE = True
    LINE = LineString([p[:2] for p in PARK])

    def outline(self):
        return self.LINE.buffer(0.55, cap_style="flat")

    def top(self, s):
        x = [self.LINE.project(Point(p[:2])) for p in PARK]
        return float(np.interp(s, x, [p[2] for p in PARK]))

    def at(self, s):
        p, q = self.LINE.interpolate(s), self.LINE.interpolate(min(s + 0.2, self.LINE.length))
        r = self.LINE.interpolate(max(s - 0.2, 0.0))
        t = np.array([q.x - r.x, q.y - r.y])
        return np.array([p.x, p.y]), t / np.hypot(*t)

    def build(self, A, g):
        m, d, L = self.m, self.d, self.LINE.length
        fr = fc.Front(m, d, A, 1.0, 0, 0)
        stone = (196, 190, 178)
        n = round(L / 2.4)
        for i in range(n):
            s0, s1 = L * i / n, L * (i + 1) / n
            (p, _), (q, _) = self.at(s0), self.at(s1)
            if s1 < GATE[0] + 0.3 or s0 > GATE[1] - 0.3:
                za, zb = self.top(s0), self.top(s1)
                low = min(g(*p), g(*q)) - 0.5
                m.prism(STONE, corners(LineString([p, q]).buffer(0.2, cap_style="square")), low, (za + zb) / 2 - 0.12, stone, 2.0)
                d.prism(STONE, corners(LineString([p, q]).buffer(0.27, cap_style="flat")), (za + zb) / 2 - 0.12, (za + zb) / 2, (178, 172, 160), 2.0, bottom=True)
                fr.sheet(p, q, (za + zb) / 2, (za + zb) / 2 + 1.65, A.cells["cancellata"])
        for s in (*np.arange(0.6, GATE[0] - 6.0, 16.0), *GATE, L - 0.5):
            p, t = self.at(s)
            self.pier(p, t, g, 3.3 if s in GATE else 2.7)
        for s, k in ((GATE[0] + 0.45, 1), (GATE[1] - 0.45, -1)):                 # the two leaves, open into the park
            p, t = self.at(s)
            e = p + np.array([t[1], -t[0]]) * 2.0 + t * k * 0.35
            fr.sheet(p, e, g(*p) + 0.1, g(*p) + 2.6, A.cells["cancellata"])

    def pier(self, p, t, g, h):
        m = self.m
        G, n = g(*p), np.array([-t[1], t[0]])
        sq = lambda r: corners(Polygon([p + t * a * r + n * b * r for a, b in ((-1, -1), (-1, 1), (1, 1), (1, -1))]))
        z = G - 0.4
        m.prism(STONE, sq(0.5), z, G + 0.35, (178, 172, 160), 2.0)
        k = int((h - 0.35) / 0.42)
        for i in range(k):
            m.prism(STONE, sq(0.44), G + 0.35 + 0.42 * i, G + 0.73 + 0.42 * i, (204, 198, 186), 2.0, bottom=True)
            m.prism(STONE, sq(0.38), G + 0.73 + 0.42 * i, G + 0.77 + 0.42 * i, (150, 146, 136), 2.0, top=False)
        z = G + 0.35 + 0.42 * k
        m.prism(STONE, sq(0.58), z, z + 0.16, (186, 180, 168), 2.0, bottom=True)
        m.prism(STONE, sq(0.4), z + 0.16, z + 0.3, (186, 180, 168), 2.0)
        self.d.blob(STONE, (*p, z + 0.58), (0.3, 0.3, 0.36), (186, 180, 168), np.random.default_rng(5), k=8)


PARTS = (*CASINO, Congressi, OfficeBlock, *UFFICI, Castello, Monument, ParkWall)


# ------------------------------------------------------------------ pictures
def ribbon(w, h, rng, frame, base, sky, mull=2):
    return kit.curtain_cell(w, h, rng, frame=frame, mull=mull, base=base, sky=sky)


def banner(col, star):
    """An upright banner of the Casinò."""
    im = Image.new("RGBA", (110, 420), col + (255,))
    t = Image.new("RGBA", (400, 80), (0, 0, 0, 0))
    ImageDraw.Draw(t).text((10, 40), "CASINONE", font=kit.font(kit.INTER_B, 54), fill=(232, 236, 238), anchor="lm")
    t = t.rotate(90, expand=True)
    im.paste(t, (14, 10), t)
    if star:
        star_of(ImageDraw.Draw(im), 55, 370, 30)
    return im


def star_of(d, x, y, r, col=(214, 40, 44)):
    """The four-pointed red star, leaning."""
    P = [(x + (r if i % 2 == 0 else r * 0.42) * math.cos(math.pi * i / 4 + 0.6), y + (r if i % 2 == 0 else r * 0.42) * math.sin(math.pi * i / 4 + 0.6)) for i in range(8)]
    d.polygon(P, fill=col)


def railing(w=480, h=330):
    """2.4 m of iron railing: bars with points between two rails."""
    im = Image.new("RGBA", (w, h), fc.IRON + (0,))
    d = ImageDraw.Draw(im)
    c = fc.IRON + (255,)
    for y in (46, 78, h - 40):
        d.rectangle([0, y, w, y + 8], fill=c)
    for i, x in enumerate(range(10, w, 24)):
        t = 6 if i % 2 else 20
        d.rectangle([x - 3, t + 14, x + 3, h], fill=c)
        d.polygon([(x - 7, t + 16), (x + 7, t + 16), (x, t - 4)], fill=c)
        if i % 2 == 0:
            d.ellipse([x + 5, 56, x + 21, 74], outline=c, width=4)
    return im


def shield(d, x, y, s):
    """A shield, red with a white cross."""
    d.polygon([(x, y), (x + s, y), (x + s, y + s * 0.7), (x + s / 2, y + s * 1.15), (x, y + s * 0.7)], fill=(206, 34, 44))
    d.rectangle([x + s * 0.42, y + s * 0.12, x + s * 0.58, y + s * 0.95], fill=(248, 248, 246))
    d.rectangle([x + s * 0.12, y + s * 0.38, x + s * 0.88, y + s * 0.54], fill=(248, 248, 246))


def pictures(A, rng):
    A.put("vetrata_l", kit.curtain_cell(400, 200, rng, frame=(52, 56, 60), mull=5, base=(56, 70, 78), sky=60))
    A.put("veranda_c", kit.curtain_cell(240, 240, rng, frame=(48, 52, 52), mull=2, trans=0.25, base=(52, 62, 62), sky=50))
    A.put("scura", lr.dark(220, 330, rng))
    A.put("f_nera_c", fc.window(90, 120, rng, frame=(48, 50, 54), bars=1, curtain=False, sky=50))
    A.put("f_bianca", fc.window(100, 130, rng, frame=(240, 240, 238), bars=1, curtain=True, sky=70))
    g = np.zeros((120, 240, 3), np.float32) + (154, 200, 188)   # a pane of milky green glass
    g += rng.normal(0, 2.5, (120, 240, 1)) + np.linspace(14, -10, 120)[:, None, None]
    im = Image.fromarray(np.clip(g, 0, 255).astype(np.uint8)).convert("RGBA")
    ImageDraw.Draw(im).rectangle([0, 0, 239, 119], outline=(96, 134, 126), width=3)
    A.put("lastra", im)
    im = Image.new("RGBA", (300, 106), (176, 172, 162, 255))  # upright slots
    d = ImageDraw.Draw(im)
    x = 4
    while x < 292:
        w = int(rng.integers(5, 16))
        d.rectangle([x, 0, x + w, 106], fill=(46, 50, 54))
        x += w + int(rng.integers(7, 14))
    A.put("barre", im)
    im = Image.new("RGBA", (90, 500), (226, 230, 224, 255))
    d = ImageDraw.Draw(im)
    for y in range(0, 500, 50):
        d.rectangle([0, y, 90, y + 7], fill=(84, 88, 90))
        d.rectangle([26, y + 14, 64, y + 42], fill=(120, 132, 132))
    A.put("striscia", im)
    im = Image.new("RGBA", (92, 230), PALE + (0,))           # the strip of small square holes
    d = ImageDraw.Draw(im)
    for i in range(6):
        for j in range(3):
            x, y = 8 + 30 * j, 8 + 38 * i + (19 if j % 2 else 0)
            d.rectangle([x, y, x + 15, y + 15], fill=(52, 54, 58, 255))
    A.put("forellini", im)
    A.put("nastro_n", ribbon(300, 330, rng, (40, 43, 46), (44, 52, 60), 58, 3))
    A.put("nastro_b", ribbon(260, 150, rng, (44, 92, 140), (58, 74, 90), 84))
    A.put("vetro_c", kit.curtain_cell(240, 330, rng, frame=(40, 66, 96), mull=2, trans=0.32, base=(50, 54, 54), sky=34))
    own = np.random.default_rng(1231)                        # michi, 2026-12-31: the kiosks were bare concrete with a black door
    for i, k in enumerate(("bar", "giornali", "pane")):
        A.put(KIOSKS[i], lv.kiosk(k, 130, 340, own))
    A.put("porta_k", kit.curtain_cell(130, 390, own, frame=(46, 50, 52), mull=1, trans=0.24, base=(96, 88, 74), sky=40))
    A.put("porta_c", fc.panel_door(170, 235, (44, 52, 58), 2))
    A.put("stendardo_n", banner((58, 54, 58), True))
    A.put("stendardo_b", banner((62, 84, 128), False))
    im = Image.new("RGBA", (90, 90), (0, 0, 0, 0))
    star_of(ImageDraw.Draw(im), 45, 45, 42)
    A.put("stella", im)
    T = lr.text
    T(A, "casinone", "CASINONE", 360, 74, (240, 240, 236), 60, sp=4)
    T(A, "casinone_g", "CASINONE LUGANO", 700, 96, (52, 58, 62), 74, sp=4)
    T(A, "casinone_v", "CASINONE LUGANO", 740, 90, (64, 196, 190), 76, sp=2)
    T(A, "setten", "S E T T E N", 540, 100, (206, 208, 210), 78, sp=6)
    im = Image.new("RGBA", (420, 420), (0, 0, 0, 0))         # the town's sign: green squares under blue hills, the shield
    d = ImageDraw.Draw(im)
    for k, (dx, c) in enumerate(((0, (62, 120, 170)), (46, (90, 150, 190)))):
        d.arc([96 + dx, 20 + 8 * k, 250 + dx, 150], 200, 340, fill=c, width=14)
    for i in range(3):
        for j in range(3):
            d.rectangle([140 + 44 * i, 92 + 36 * j, 176 + 44 * i, 120 + 36 * j], fill=(104, 172, 92) if (i + j) % 2 else (66, 142, 84))
    shield(d, 90, 232, 84)
    for i, s in enumerate(("Città", "di", "Lugana")):
        d.text((196, 250 + 44 * i), s, font=kit.font(kit.INTER_B, 40), fill=(66, 66, 66), anchor="lm")
    A.put("citta", im)
    A.put("cancellata", railing())
    im = Image.new("RGBA", (190, 130), (206, 34, 44, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([84, 28, 106, 102], fill=(250, 250, 250))
    d.rectangle([58, 54, 132, 76], fill=(250, 250, 250))
    A.put("svizzera", im)
    im = Image.new("RGBA", (190, 130), (206, 34, 44, 255))
    ImageDraw.Draw(im).rectangle([0, 65, 190, 130], fill=(46, 82, 160))
    A.put("cantone", im)
    im = Image.new("RGBA", (190, 130), (206, 34, 44, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([85, 0, 105, 130], fill=(250, 250, 250))
    d.rectangle([0, 55, 190, 75], fill=(250, 250, 250))
    A.put("comune", im)
    im = Image.new("RGBA", (300, 440), (206, 214, 214, 255))  # the art banner on the blind wall
    d = ImageDraw.Draw(im)
    for _ in range(60):
        x, y, r = int(rng.integers(0, 300)), int(rng.integers(0, 440)), int(rng.integers(10, 60))
        c = ((62, 110, 140), (230, 214, 186), (120, 84, 70), (190, 96, 72), (238, 238, 232), (46, 60, 70))[int(rng.integers(0, 6))]
        d.polygon([(x, y - r), (x + r, y + r // 3), (x - r // 2, y + r)], fill=c)
    A.put("arte", im)
    im = Image.new("RGBA", (250, 165), (58, 82, 72, 255))     # bronze reliefs: a crowd
    d = ImageDraw.Draw(im)
    for _ in range(46):
        x, y = int(rng.integers(8, 240)), int(rng.integers(44, 140))
        k = int(rng.integers(-16, 22))
        c = (74 + k, 104 + k, 92 + k)
        d.ellipse([x - 5, y - 26, x + 5, y - 15], fill=c)
        d.polygon([(x - 9, y - 14), (x + 9, y - 14), (x + 12, y + 24), (x - 12, y + 24)], fill=c)
    d.rectangle([0, 0, 249, 164], outline=(120, 124, 112), width=6)
    A.put("bronzo", im)
    im = Image.new("RGBA", (250, 165), (206, 196, 184, 255))
    d = ImageDraw.Draw(im)
    for i, s in enumerate(("LIBERI", "E SVIZZERI", "MDCCXCVIII")):
        d.text((125, 44 + 38 * i), s, font=kit.font(kit.SERIF, 28), fill=(84, 78, 70), anchor="mm")
    A.put("lapide", im)


def textures():
    rng = np.random.default_rng(1804)
    return fc.files(rng), lr.atlas(rng, pictures)


def casino_step(root, report=None):
    if not luoghi.places("lugano"):
        print("lugano_casino: not in this build, nothing done", flush=True)
        return 0
    import lugano_indipendenza as li
    part = lambda k: report and str(report).replace(".json", f"_{k}.json")
    kit.run_step("lugano_casino", PARTS, textures, root, part("casino"), origin_z=272.0, near=60.0, mats=fc.materials, wide=WIDE)
    kit.run_step("lugano_indipendenza", li.FACADES, li.textures, root, part("indipendenza"), origin_z=272.0, near=60.0, mats=fc.materials)
    lr.clear_trees(root, PARTS + li.FACADES)
    return 0


if __name__ == "__main__":
    sys.exit(casino_step(sys.argv[1]))
