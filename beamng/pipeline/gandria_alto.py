"""Gandria behind the lake front by hand from free photos (2026-12-26): San Vigilio with its bell tower of field stones, the houses that look
over the roofs, and the walls of all others in the muted colours of the village. Photos: docs/gandria_foto.md; names are parodies.
"""
import json
import os
import numpy as np
import shapely
from shapely.geometry import Polygon, box
import bellinzona_kit as bk
import case_kit as kit
import facciate as fc
import gandria_kit as gk
import lugano_riva as lr
from case_kit import PLASTER, Frame
from luoghi import DATI
from facciate import DEPTH, STONE, arch, rect
from gandria_kit import GREY, LIME, RUBBLE, WHITE, casa, even, front, left
from morcote_kit import Row, lettering, roof_edge, rows

CHURCH, TRIM = (190, 180, 158), (206, 200, 186)
CREAM, BEIGE, PINK, GOLD, ORANGE = (232, 220, 188), (208, 198, 176), (232, 190, 188), (236, 200, 96), (222, 152, 84)
B, G_, R_, D, A_ = "p_bruna", "p_verde", "p_rossa", "p_scura", "p_acqua"


def storeys(L, n, k, shut, cell="f_scura", w=0.95, **kw):
    ax = even(L, n)
    return tuple(Row(ax, 1.0, w, 0.52, 0.18, cell=cell, frame=0.0, shut=shut, **kw) for _ in range(k))


# ------------------------------------------------------------------ houses with something of their own
def salmone_verde(f, z):
    f.band(z + (f.z1 - z) / 2 - 0.1, 0.16, 0.05, (232, 196, 160))


def rossa_bianca(f, z):
    """White, red shutters and doors, small balconies."""
    H = (f.z1 - z) / 4
    for k in (1, 2, 3):
        f.iron_balcony(left(f, 5.2), z + H * k + 0.12, 2.3, 0.7, slab=WHITE)


def altana(f):
    """The pink house with the glazed gallery under its roof."""
    L, T = f.L, f.z1
    z = T - 2.6
    rows(f, f.z0, z, PINK, (238, 214, 210), storeys(L, 2, 4, B, "f_media"))
    f.wall(z, T, PINK, PLASTER, [(rect(L * (i + 0.5) / 4, z + 0.7, L / 4 - 0.25, 1.5), "f_vetri") for i in range(4)])
    f.d.box(STONE, -0.1, L + 0.1, DEPTH, DEPTH + 0.6, z - 0.05, z + 0.12, (214, 176, 172), 2.0)
    for i in range(6):
        f.sheet((L * i / 6, DEPTH + 0.55), (L * (i + 1) / 6, DEPTH + 0.55), z + 0.12, z + 1.0, f.A.cells["ferro"])
    f.iron_balcony(left(f, L * 0.75), T - 5.3, 1.8, 0.7, slab=PINK)
    roof_edge(f, 0.7)


def portico(n, h=3.0, col=GOLD):
    """Open arches at the foot of the house."""
    def more(f, z):
        f.band(z - 0.08, 0.16, 0.06, gk.shade(col, 1.1))
    return more, lambda L: tuple((x, L / n - 0.7, h, "t_ombra", 0.0, "arch") for x in even(L, n))


def comunale(f, z):
    lettering(f, "s_comunale", f.L * 0.5, z + (f.z1 - z) * 0.47, 4.2, 0.36)


def loggetta(f, z):
    """White with a little open gallery under the roof."""
    gk.loggia(f, 0.6, 5.2, f.z1 - 2.1, 1.7, WHITE)


LOW, ARCHES = portico(3)
O_MORE, O_ARCHES = portico(5, 2.8, ORANGE)
FACADES = (
    casa("Bianca18", (10237.24, 1662.68), (10244.89, 1665.33), 294.0, front((240, 238, 230), storeys(8.1, 3, 2, B), 8.0, (), damp=0), z0=278.6),
    casa("Bianca25", (10246.79, 1674.0), (10254.55, 1677.41), 297.6, front((240, 238, 230), (*storeys(8.5, 3, 3, G_), Row(even(8.5, 4), 0.6, 0.7, 0.6, 0.15, cell="f_scura", frame=0.0)), 3.0, (), damp=0), z0=283.8),
    casa("Persiane16", (10236.77, 1694.52), (10246.3, 1698.34), 313.8, front((238, 234, 224), storeys(10.3, 3, 3, "p_vino", run=(0.6, 9.6)), 2.4, (), damp=0), z0=302.5),
    casa("Balcone33a", (10253.3, 1701.91), (10257.97, 1704.38), 316.9, front((206, 188, 172), storeys(5.3, 2, 4, D), 2.0, (), damp=0), z0=302.0),
    casa("Balcone33b", (10257.97, 1704.37), (10270.23, 1710.89), 314.5, front((212, 190, 176), (*storeys(13.9, 5, 3, D), Row(even(13.9, 5), 1.0, 0.95, 0.6, 0.08, cell="f_scura", frame=0.0, shut=D, run=(1.0, 12.8))), 1.2, (), damp=0), z0=301.5),
    casa("Sasso36", (10262.6, 1676.24), (10269.18, 1679.24), 295.7, front(GREY, storeys(7.2, 2, 4, None, "f_media", 0.85), 2.4, (), damp=0, stone=True, stone_low=True), z0=280.6),
    casa("Sasso41", (10269.18, 1679.24), (10277.85, 1683.46), 293.1, front(GREY, storeys(9.6, 3, 3, B, "f_scura", 0.9), 2.8, (), damp=0, stone=True, stone_low=True), z0=280.0),
    casa("Grigia49", (10281.95, 1693.37), (10288.3, 1695.81), 304.2, front((168, 164, 154), (*storeys(6.8, 2, 4, B), Row((2.4, 4.4), 1.0, 0.95, 0.66, 0.05, cell="f_bianca", frame=0.0, shut="p_grigia", run=(1.0, 5.8))), 2.6, (), damp=0), z0=286.0),
    casa("Arancio46", (10281.76, 1714.21), (10288.79, 1717.05), 311.6, front((226, 156, 108), storeys(7.6, 3, 3, "p_salvia"), 2.6, (), damp=0, more=salmone_verde), z0=299.8),
    casa("Rossa56", (10296.1, 1692.7), (10305.7, 1694.6), 297.9, front((240, 238, 232), storeys(9.8, 3, 4, "p_vino", "f_rossa", 0.9), 3.4, (), damp=0, more=rossa_bianca), z0=281.5),
    casa("Altana60", (10306.4, 1692.5), (10314.5, 1697.8), 296.6, altana, z0=284.4),
    casa("Crema57", (10298.51, 1732.36), (10304.49, 1736.41), 315.9, front(CREAM, storeys(7.2, 2, 3, D), 2.0, (), damp=0), z0=302.8),
    casa("Archi72", (10328.75, 1752.86), (10342.28, 1753.48), 310.0, front((238, 216, 140), (Row((2.0, 6.0, 10.6), 1.0, 1.05, 0.52, 0.17, cell="f_media", frame=0.0, shut=G_),), 3.6, ((2.2, 2.6, 3.0, "t_ombra", 0.0, "arch"), (5.6, 2.6, 3.0, "t_ombra", 0.0, "arch"), (9.0, 2.6, 3.0, "t_ombra", 0.0, "arch")), damp=0, more=LOW), z0=301.0),
    casa("Pergola65", (10308.7, 1765.6), (10322.72, 1767.87), 323.0, front((238, 226, 180), (Row(even(14.2, 4), 1.0, 1.4, 0.48, 0.2, cell="f_media", frame=0.0),), 3.4, ((3.0, 3.0, 2.0, "t_ombra", 0.3), (9.6, 4.0, 2.0, "t_ombra", 0.3)), low=(190, 184, 170), damp=0), z0=314.0),
    casa("Archi38", (10270.7, 1750.52), (10281.47, 1759.06), 336.4, front(ORANGE, (Row(even(13.7, 5), 1.0, 0.95, 0.6, 0.08, cell="f_scura", frame=0.08, shut="p_verde", iron=(1, 3), bw=1.6), Row(even(13.7, 5), 1.0, 0.95, 0.54, 0.16, cell="f_scura", frame=0.08, shut="p_verde", iron=(2,), bw=1.8), Row(even(13.7, 5), 0.8, 0.9, 0.5, 0.18, cell="f_scura", frame=0.08)),
                                                                                 3.8, O_ARCHES(13.7), damp=0, more=O_MORE), z0=321.8),
    casa("Rosata38", (10263.32, 1745.32), (10269.84, 1751.49), 336.0, front((196, 158, 142), storeys(9.0, 3, 3, None, "f_scura", 0.85), 3.0, (), damp=0), z0=322.8),
    casa("Verde81", (10350.91, 1751.22), (10363.03, 1760.55), 303.5, front((168, 176, 160), (Row(even(15.3, 4), 1.0, 1.2, 0.5, 0.2, cell="f_media", frame=0.0), Row(even(15.3, 4), 1.0, 1.2, 0.62, 0.08, cell="f_media", frame=0.0, run=(5.0, 15.0))), 3.0, ((3.0, 2.2, 2.2, "saracinesca2"),), damp=0), z0=292.6),
    casa("Ocra94", (10377.46, 1741.25), (10385.7, 1746.64), 295.2, front((190, 142, 82), (*storeys(9.8, 3, 3, B), Row(even(9.8, 3), 0.9, 1.8, 0.62, 0.1, cell="t_ombra", frame=0.0)), 3.0, (), damp=0), z0=278.4),
    casa("Comunale", (10389.81, 1759.41), (10403.89, 1769.62), 299.3, front((240, 218, 148), (Row(even(17.4, 5), 1.0, 1.05, 0.54, 0.16, cell="f_bianca", frame=0.1, shut="p_verde"), Row(even(17.4, 5), 1.0, 1.05, 0.54, 0.22, cell="f_bianca", frame=0.1, shut="p_verde"), Row(even(17.4, 5), 0.95, 1.05, 0.52, 0.2, cell="f_bianca", frame=0.1, shut="p_verde")),
                                                                                    3.4, (), damp=0, eave=0.9, more=comunale), z0=284.6),
    casa("Loggetta108", (10424.3, 1779.1), (10434.7, 1784.4), 298.0, front((240, 240, 236), storeys(11.7, 4, 3, "p_vino", "f_scura", run=(5.0, 11.4)), 3.6, ((3.0, 2.4, 2.4, "t_ombra"),), damp=0, more=loggetta), z0=284.4),
)


# ------------------------------------------------------------------ San Vigilio
TOWER = ((10299.71, 1714.41), (10296.13, 1712.42), (10294.23, 1715.85), (10297.81, 1717.84))        # clockwise, the lake side first: the outside on the left
Z0, TOP = 291.0, 315.75


def _side(f, clock=False):
    """One side of the tower: slits below, the bell behind its arch above."""
    c = f.L / 2
    bell, slits = arch(c, 311.0, 1.7, 3.6), [rect(c, z, 0.3, 1.1) for z in (299.0, 304.2)]
    f.wall(Z0, TOP, GREY, RUBBLE, [(bell, "t_campana"), *[(s, "t_ombra") for s in slits]], u0=-DEPTH, tile=4.0)
    f.band(310.3, 0.16, 0.08, TRIM, -DEPTH - 0.08, f.L)
    f.band(TOP - 0.2, 0.2, 0.16, TRIM, -DEPTH - 0.16, f.L)
    f.relief(fc.around(bell, 0.16), DEPTH - 0.01, DEPTH + 0.05, TRIM)


class Campanile(bk.Reskin):
    """Four new sides of field stones round the survey's shaft; its tiled roof stays."""
    poly = Polygon(TOWER).buffer(0.32, join_style="mitre")
    F = Frame(TOWER[0], TOWER[1])

    @classmethod
    def takes(cls, c, mat):
        k = mat in ("bld_landmark", "bld_landmark_lit", "bld_ashlar", "bld_plaster", "mp_house_zinc")
        return shapely.contains_xy(cls.poly, c[:, 0], c[:, 1]) & (c[:, 2] > 301.0) & (c[:, 2] < 315.9) & k

    def build(self, A, g):
        for i in range(4):
            a, b = TOWER[i], TOWER[(i + 1) % 4]
            sub, dec = kit.Mesh(Frame(a, b)), kit.Mesh(Frame(a, b))
            _side(fc.Front(sub, dec, A, float(np.hypot(*np.subtract(b, a))), Z0, TOP))
            bk.merge(self.m, sub)
            bk.merge(self.d, dec)


def facciata(f):
    """The front of the church: rough grey-beige plaster, a round window, a small one beside it."""
    L, T = f.L, f.z1
    c = left(f, L * 0.44)
    eye = shapely.Point(c, 299.6).buffer(0.85, quad_segs=5)
    f.wall(f.z0, T, CHURCH, PLASTER, [(eye, "f_tondo"), (rect(left(f, L * 0.86), 299.0, 0.8, 1.6), "f_grata")])
    f.surround(eye, gk.shade(CHURCH, 1.08), 0.16, 0.05, sill=0)
    roof_edge(f, 0.5)


def navata(f):
    """The low aisle beside the nave: little windows under its roof."""
    L, T = f.L, f.z1
    f.wall(f.z0, T, gk.shade(CHURCH, 0.98), PLASTER, [(rect(L * s, T - 1.7, 0.7, 0.7), "f_grata") for s in (0.2, 0.5, 0.8)])
    f.band(T - 0.35, 0.3, 0.12, gk.shade(CHURCH, 1.06))


CHIESA = (casa("Facciata", (10316.74, 1718.42), (10323.15, 1723.45), 303.3, facciata, z0=291.0), casa("Navata", (10308.67, 1710.01), (10316.41, 1716.21), 298.6, navata, z0=290.4))

# ------------------------------------------------------------------ the walls of all the houses: number of the plan -> colour, None: field stones' grey
OLD = ((214, 202, 178), (226, 214, 188), (204, 194, 174), (222, 206, 172), (232, 226, 212), (198, 188, 170))
TONES = {8: CREAM, 11: (220, 210, 184), 13: CREAM, 14: (206, 188, 172), 16: (238, 234, 224), 17: (222, 194, 140), 18: (240, 238, 230), 20: (240, 238, 230), 24: GREY, 25: (240, 238, 230), 26: (206, 188, 172), 28: (214, 110, 108), 31: (226, 206, 146), 32: (190, 182, 166),
         33: (212, 190, 176), 35: (190, 182, 166), 36: (186, 180, 168), 37: (214, 224, 226), 38: ORANGE, 41: (186, 180, 168), 44: (240, 242, 240), 46: (226, 156, 108), 49: (168, 164, 154), 50: (238, 196, 158), 51: (168, 164, 154), 52: (206, 198, 180), 53: (206, 200, 178), 56: (240, 238, 232),
         57: CREAM, 58: (240, 222, 150), 59: (216, 212, 196), 60: PINK, 61: CHURCH, 63: (238, 236, 230), 64: (206, 168, 176), 65: (238, 226, 180), 66: (240, 228, 170), 67: (186, 180, 168), 68: (212, 166, 90), 69: (236, 218, 164), 70: GREY, 71: (240, 212, 110), 72: (238, 216, 140), 73: (236, 218, 164),
         74: (222, 196, 140), 78: (240, 222, 172), 81: (168, 176, 160), 83: (214, 204, 186), 85: (206, 198, 180), 90: (198, 192, 176), 93: (240, 240, 234), 94: (190, 142, 82), 95: (242, 226, 168), 96: (230, 176, 74), 97: (234, 206, 188), 98: (194, 186, 170), 99: (240, 218, 148), 100: (230, 176, 74),
         101: (240, 226, 170), 102: (240, 232, 206), 103: (196, 112, 82), 104: (226, 162, 124), 105: (196, 112, 82), 107: (238, 234, 222), 108: (240, 240, 236), 109: (240, 240, 234), 111: GREY, 112: (234, 218, 176), 113: GREY, 114: (226, 162, 124), 115: (226, 214, 188), 116: (222, 206, 172), 118: (230, 176, 162),
         120: (230, 176, 162)}


# the other walls that look to the lake: (number of the plan, a, b, foot, eaves, shutters)
OTHERS = (
    (3, (10211.87, 1744.74), (10219.57, 1749.19), 331.9, 344.0, B), (12, (10229.43, 1708.01), (10242.09, 1714.34), 307.4, 324.4, D),
    (5, (10209.43, 1731.35), (10224.86, 1738.70), 323.8, 336.6, B), (15, (10237.26, 1731.25), (10244.05, 1734.24), 317.6, 326.3, D),
    (8, (10225.07, 1690.00), (10232.24, 1693.05), 301.3, 310.9, B), (7, (10218.70, 1713.23), (10226.62, 1716.87), 314.2, 325.9, B),
    (4, (10211.83, 1710.09), (10218.72, 1713.19), 314.4, 324.4, B), (10, (10225.96, 1718.91), (10236.66, 1722.67), 313.6, 326.5, D),
    (79, (10347.40, 1728.20), (10354.75, 1733.27), 283.1, 295.1, B), (35, (10259.42, 1682.42), (10271.57, 1689.31), 282.5, 299.9, B),
    (45, (10276.66, 1686.68), (10284.31, 1689.07), 282.4, 296.5, G_), (39, (10270.31, 1691.77), (10276.38, 1695.41), 287.8, 301.2, D),
    (51, (10285.05, 1687.14), (10292.00, 1689.91), 290.3, 298.1, G_), (76, (10346.53, 1721.91), (10350.97, 1724.30), 278.1, 293.5, "p_grigia"),
    (83, (10362.03, 1718.23), (10365.36, 1720.84), 282.0, 285.4, B), (84, (10354.86, 1719.55), (10362.52, 1725.07), 274.2, 292.3, "p_celeste"),
    (84, (10360.38, 1728.08), (10365.06, 1730.10), 284.1, 293.5, B), (13, (10231.00, 1669.91), (10243.00, 1677.78), 285.0, 295.8, B),
    (110, (10440.54, 1776.95), (10446.59, 1780.24), 273.1, 289.4, G_), (102, (10400.52, 1750.70), (10404.19, 1752.40), 272.4, 284.4, R_),
    (34, (10259.70, 1717.01), (10269.00, 1717.90), 306.4, 318.9, D), (29, (10256.39, 1724.44), (10263.11, 1728.24), 318.6, 321.7, B),
    (28, (10254.33, 1785.01), (10263.27, 1788.93), 342.6, 353.8, None), (50, (10276.41, 1771.12), (10290.00, 1774.57), 329.6, 344.1, None),
    (22, (10246.20, 1743.78), (10251.96, 1746.87), 322.8, 335.4, D), (23, (10244.05, 1734.24), (10253.17, 1738.27), 319.0, 332.0, B),
    (71, (10330.07, 1716.84), (10337.98, 1721.16), 279.3, 296.3, B), (115, (10470.05, 1793.29), (10477.21, 1799.51), 271.0, 289.9, G_),
    (116, (10478.71, 1799.59), (10488.10, 1807.99), 280.3, 289.8, B), (58, (10293.02, 1800.32), (10299.28, 1801.52), 345.5, 355.0, None),
    (66, (10314.72, 1803.43), (10322.48, 1805.55), 346.5, 355.5, None), (86, (10359.63, 1793.98), (10373.87, 1799.75), 323.3, 333.8, B),
    (63, (10310.83, 1818.49), (10315.68, 1819.80), 353.0, 362.7, None), (114, (10476.29, 1777.11), (10479.96, 1779.20), 271.0, 275.8, None),
    (108, (10438.22, 1786.32), (10442.21, 1788.39), 284.6, 297.9, "p_vino"), (108, (10434.56, 1784.69), (10438.13, 1786.50), 284.6, 298.0, "p_vino"),
)


def other(n, a, b, z0, z1, shut):
    """A plain front: as many storeys as it has room for, one window every 2.6 m."""
    L = float(np.hypot(b[0] - a[0], b[1] - a[1]))
    k = max(1, min(4, int((z1 - z0 - 1.0) / 2.85)))
    return casa(f"Casa{n}_{int(a[0]) % 1000}", a, b, z1, front(TONES.get(n, OLD[n % len(OLD)]), storeys(L, max(1, round(L / 2.8)), k, shut, "f_media" if n % 2 else "f_scura", 0.9), max(0.6, z1 - z0 - 1.0 - k * 2.85), (), damp=0, eave=0.6),
                z0=z0, G=z0 + 1.0)


# the side walls one sees from the lake and from the road above: (number of the plan, a, b, eaves, shutters)
SIDES = (
    (16, (10234.47, 1701.21), (10236.75, 1694.51), 314.0, "p_vino"), (16, (10246.30, 1698.34), (10241.92, 1708.45), 314.1, "p_vino"),
    (12, (10237.49, 1712.18), (10233.67, 1719.43), 319.1, "p_bruna"), (5, (10224.86, 1738.70), (10222.25, 1745.63), 336.5, "p_bruna"),
    (15, (10235.20, 1736.67), (10237.26, 1731.25), 326.3, "p_bruna"), (8, (10232.24, 1693.05), (10229.64, 1699.17), 310.9, "p_bruna"),
    (9, (10225.76, 1714.71), (10229.62, 1707.64), 322.9, "p_bruna"), (10, (10236.32, 1723.94), (10234.38, 1728.56), 326.6, "p_bruna"),
    (79, (10354.76, 1733.27), (10351.32, 1738.16), 295.1, "p_bruna"), (79, (10344.41, 1733.43), (10347.41, 1728.21), 295.1, "p_bruna"),
    (35, (10256.07, 1689.14), (10262.07, 1677.10), 296.1, "p_bruna"), (53, (10299.92, 1683.86), (10297.04, 1690.67), 286.8, "p_verde"),
    (59, (10299.73, 1683.04), (10301.63, 1678.68), 285.4, "p_acqua"), (59, (10319.87, 1685.56), (10317.92, 1690.92), 279.9, "p_acqua"),
    (60, (10302.74, 1700.77), (10305.95, 1694.19), 295.5, "p_bruna"), (64, (10317.11, 1705.40), (10314.15, 1709.09), 287.1, "p_bruna"),
    (77, (10348.22, 1715.40), (10346.56, 1720.01), 288.9, "p_bruna"), (85, (10355.28, 1715.56), (10361.29, 1707.29), 281.8, "p_bruna"),
    (90, (10374.36, 1722.05), (10370.64, 1726.33), 284.4, "p_celeste"), (25, (10254.55, 1677.41), (10250.09, 1687.73), 297.5, "p_verde"),
    (25, (10244.58, 1678.81), (10246.79, 1674.00), 297.7, "p_verde"), (11, (10226.36, 1679.93), (10229.62, 1674.34), 297.1, "p_bruna"),
    (18, (10234.15, 1669.57), (10237.24, 1662.68), 294.1, "p_bruna"), (91, (10362.70, 1740.10), (10368.65, 1730.19), 296.1, "p_bruna"),
    (91, (10377.59, 1733.33), (10371.53, 1742.44), 290.8, "p_bruna"), (104, (10413.39, 1757.03), (10416.77, 1751.67), 278.5, "p_bruna"),
    (107, (10429.68, 1765.06), (10431.53, 1760.74), 278.6, "p_vino"), (110, (10438.31, 1783.85), (10440.89, 1779.25), 288.5, "p_bruna"),
    (114, (10479.95, 1779.22), (10470.06, 1793.30), 275.8, "p_bruna"), (95, (10377.29, 1733.18), (10380.52, 1728.78), 285.1, "p_verde"),
    (97, (10391.44, 1749.93), (10387.32, 1757.43), 291.8, "p_bruna"), (38, (10282.07, 1764.65), (10279.13, 1769.08), 330.4, "p_verde"),
    (38, (10275.75, 1767.12), (10272.68, 1771.73), 339.1, "p_verde"), (34, (10268.99, 1717.93), (10266.61, 1723.19), 317.9, "p_bruna"),
    (34, (10265.19, 1724.22), (10263.11, 1728.24), 319.9, "p_bruna"), (28, (10263.27, 1788.93), (10260.24, 1795.83), 353.8, None),
    (28, (10247.51, 1791.82), (10250.11, 1785.95), 353.9, None), (26, (10248.85, 1715.16), (10253.28, 1701.91), 317.0, "p_bruna"),
    (42, (10271.03, 1708.65), (10273.88, 1703.28), 305.0, "p_bruna"), (29, (10251.59, 1727.06), (10253.92, 1723.17), 321.9, "p_bruna"),
    (99, (10385.89, 1764.64), (10389.81, 1759.41), 299.1, "p_verde"), (99, (10403.89, 1769.62), (10399.74, 1774.86), 299.0, "p_verde"),
    (50, (10274.92, 1777.02), (10276.41, 1771.12), 341.5, None), (108, (10442.21, 1788.39), (10439.10, 1794.41), 297.8, "p_vino"),
    (108, (10421.17, 1785.14), (10424.30, 1779.10), 300.6, "p_vino"), (65, (10307.10, 1771.82), (10308.67, 1765.63), 323.5, None),
    (29, (10254.30, 1728.83), (10256.40, 1724.44), 327.6, "p_bruna"), (29, (10263.11, 1728.24), (10258.26, 1736.53), 327.4, "p_bruna"),
    (57, (10304.49, 1736.41), (10300.16, 1742.37), 315.9, "p_bruna"), (57, (10293.87, 1738.63), (10298.51, 1732.36), 315.9, "p_bruna"),
    (57, (10286.24, 1740.16), (10290.28, 1735.51), 315.7, "p_bruna"), (72, (10327.94, 1759.61), (10328.75, 1752.86), 310.2, "p_bruna"),
    (81, (10363.03, 1760.55), (10359.57, 1765.05), 303.4, "p_bruna"), (81, (10346.47, 1756.99), (10350.91, 1751.22), 303.5, "p_bruna"),
    (30, (10260.73, 1744.49), (10257.94, 1749.39), 332.3, "p_bruna"), (106, (10431.88, 1776.36), (10430.02, 1780.48), 286.8, "p_bruna"),
    (115, (10456.25, 1797.65), (10463.58, 1786.68), 285.7, "p_bruna"), (118, (10478.04, 1800.45), (10486.83, 1789.31), 283.1, "p_grigia"),
)


class Lati(bk.Reskin):
    """Windows on the side walls, flat on the survey's wall: a frame of stucco, the pane, two shutters. The level's own ones there go."""
    AGAIN = ()
    ZLO, ZHI = 1e6, 1e6
    poly = shapely.union_all([shapely.LineString([a, b]).buffer(0.55, cap_style="flat") for _, a, b, _, _ in SIDES])
    F = Frame((10350.0, 1720.0), (10351.0, 1720.0))
    outline = gk.Tinte.outline

    @classmethod
    def takes(cls, c, mat):
        return shapely.contains_xy(cls.poly, c[:, 0], c[:, 1]) if mat in ("bld_openings", "bld_openings_lit", "mp_far_blur") else np.zeros(len(c), bool)

    def build(self, A, g):
        rng = np.random.default_rng(61)
        for n, a, b, z1, shut in SIDES:
            F = Frame(b, a)                                  # the outside on the left
            L, d = float(np.hypot(*np.subtract(b, a))), kit.Mesh(F)
            G = max(float(g(*F.W(u, 0.8, 0)[:2])) for u in (0.3, L / 2, L - 0.3))
            col = gk.shade(gk.muted(TONES.get(n, OLD[n % len(OLD)])), 1.07)
            for k in range(min(4, int((z1 - G - 0.5) / 2.85))):
                z = z1 - 0.62 - 1.42 - k * 2.85
                for u in even(L, max(1, int(L / 3.4))):
                    if rng.random() < 0.16:
                        continue                             # a side wall of the village is never regular
                    d.box(STONE, u - 0.56, u + 0.56, 0.0, 0.05, z - 0.1, z + 1.5, col, 2.0, skip=("-v",))
                    d.box(STONE, u - 0.62, u + 0.62, 0.0, 0.14, z - 0.16, z - 0.06, col, 2.0, skip=("-v",))
                    d.picture("mp_kit_atlas", u, 0.05, z, 0.88, 1.4, "+v", A, "f_scura" if n % 2 else "f_media", off=0.015)
                    for s in (-1, 1) if shut else ():
                        d.box("mp_kit_metal", u + s * 0.79 - 0.21, u + s * 0.79 + 0.21, 0.0, 0.05, z, z + 1.4, (96, 98, 98), skip=("-v", "+v"))
                        d.picture("mp_kit_atlas", u + s * 0.79, 0.05, z, 0.42, 1.4, "+v", A, shut, off=0.005)
            bk.merge(self.d, d)


STONES = (24, 32, 35, 36, 41, 67, 70, 111, 113)


def tones():
    P = json.load(open(os.path.join(DATI, "gandria_piante.json")))
    return [(Polygon(p["plan"]).buffer(0), TONES.get(int(k), OLD[int(k) % len(OLD)]), int(k) in STONES, p["top"]) for k, p in P.items() if k != "_"]


FACADES = (*FACADES, *(other(*o) for o in OTHERS))


class Tetti(gk.Coppi):
    poly = shapely.unary_union([t[0].buffer(1.6) for t in tones()])
    F = Frame((10350.0, 1720.0), (10351.0, 1720.0))


BUILDINGS = (*FACADES, Campanile, *CHIESA, gk.tinte("Muri", tones()), gk.tinte("Sassi", tones(), True), Tetti, Lati)


def pictures(A, rng):
    from PIL import Image, ImageDraw
    A.put("t_ombra", Image.new("RGBA", (40, 60), (38, 34, 32, 255)))
    b = Image.new("RGBA", (170, 360), (44, 40, 38, 255))     # the bell in the shade
    d = ImageDraw.Draw(b)
    d.rectangle([0, 60, 170, 84], fill=(74, 58, 44, 255))
    d.polygon([(66, 84), (104, 84), (122, 200), (142, 244), (28, 244), (48, 200)], fill=(128, 106, 64, 255))
    d.rectangle([80, 244, 90, 268], fill=(90, 78, 60, 255))
    A.put("t_campana", b)
    A.put("saracinesca2", fc.louvre(220, 220, (150, 146, 138)))
    A.put("f_vetri", fc.window(200, 150, rng, frame=(120, 104, 96), bars=1, curtain=False, sky=80))
    
    t = fc.window(170, 170, rng, frame=(120, 112, 100), bars=2, curtain=False, sky=40)
    A.put("f_tondo", t)
    lr.text(A, "s_comunale", "CASA COMUNALE", 420, 36, (150, 104, 60), 32, kit.SERIF, sp=4)


def alto_step(root, report=None):
    return bk.step("gandria_alto", BUILDINGS, gk.textures(1914, pictures), root, report, origin_z=290.0, near=60.0, mats=gk.materials)
