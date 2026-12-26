"""The north side of Piazza Grande at Locarno by hand from free photos (2026-12-26): the bank with yellow plaster between white
stucco, the beige house, the orange palace with its turret and four arches, the pink one with one wide arch, the yellow one, the
department store with its glazed arcade under a terrace, and the row of old houses up to Largo Zorzi.

Photos (docs/locarno_foto.md): Mapillary 2023, Wikimedia Commons 2009-2022, for the eastern row the ETH library's of 1993 and
the painted ones in the background. Everything is drawn here, no photo is a texture. Company names are parodies.
"""
import numpy as np
import shapely
from shapely.geometry import Polygon, box
import bellinzona_kit as bk
import case_kit as kit
import facciate as fc
from case_kit import Frame, PLASTER
from facciate import DEPTH, STONE, arch, rect
from locarno_case import GRANITE, PALE, WHITE, corners, house, materials, portico, shared_cells, shared_textures
from locarno_ovest import SHADE, back
from lugano_riva import METAL, Row, atlas, eaves, even, floors, stone_balcony, text

LEMON, BEIGE, ORANGE, PINK, OCHRE, CREAM = (246, 230, 150), (222, 206, 156), (240, 182, 130), (236, 186, 188), (244, 206, 120), (242, 224, 186)
CLEAR = (240, 239, 234)


def grooves(f, z0, z1, u0, u1, step=0.42, cuts=()):
    """The joints of white rusticated plaster between z0 and z1, left out where a shape of `cuts` is."""
    n = max(1, int(round((z1 - z0) / step)))
    for i in range(1, n):
        z = z0 + (z1 - z0) * i / n
        e = [u0]
        for h in sorted(cuts, key=lambda h: h.bounds[0]):
            a, b, c, t = h.bounds
            if b < z < t and a < u1 and c > u0:
                e += [max(a, u0), min(c, u1)]
        e.append(u1)
        for a, b in zip(e[::2], e[1::2]):
            if b - a > 0.08:
                f.relief(box(a, z, b, z + 0.03), DEPTH, DEPTH + 0.005, SHADE)


# ------------------------------------------------------------------ the bank
def _banca(f, axes, sides, big):
    """sides: the white strips (share from, to); big: the axes that share the wide balcony."""
    G, T, d, W = f.G, f.z1, f.d, CLEAR
    z = G + 4.3
    portico(f, z, len(axes), W, ["bar", "negozio_b", "bar"] if len(axes) > 2 else ["bar"], spring=3.35, pier=0.9, column=0.2, kind="rect")
    us, H = [f.x(s) for s in axes], T - z
    m = z + H * 0.56
    one = [rect(u, z + 0.3, 1.15, H * 0.36) for u in us]
    two = [rect(u, m + 0.45, 1.15, H * 0.30) for u in us]
    f.wall(z, T, LEMON, PLASTER, [(h, "f_scura") for h in (*one, *two)])
    for s0, s1 in sides:
        a, b = sorted((f.x(s0), f.x(s1)))
        s = box(a, z, b, T - 0.2)
        for h in (*one, *two):
            s = s.difference(h.buffer(0.02))
        f.relief(s, DEPTH - 0.01, DEPTH + 0.04, W)
    f.band(m, 0.24, 0.1, W)
    for h in one:                                            # a round head with a disc over each window of the first floor
        a, b, c, t = h.bounds
        u = (a + c) / 2
        f.relief(fc.around(h, 0.16), DEPTH + 0.03, DEPTH + 0.09, SHADE)
        head = fc.lunette(u, t + 0.12, 0.78)
        f.relief(head, DEPTH + 0.03, DEPTH + 0.1, W)
        f.relief(head.difference(fc.lunette(u, t + 0.12, 0.6)), DEPTH + 0.1, DEPTH + 0.16, SHADE)
        f.relief(rect(u, t + 0.24, 0.36, 0.36).centroid.buffer(0.2, quad_segs=3), DEPTH + 0.1, DEPTH + 0.13, LEMON)
        f.relief(Polygon([(u - 0.16, t + 0.88), (u + 0.16, t + 0.88), (u, t + 1.12)]), DEPTH + 0.05, DEPTH + 0.17, SHADE)
    for h in two:
        f.relief(fc.around(h, 0.16), DEPTH + 0.03, DEPTH + 0.09, SHADE)
        a, b, c, t = h.bounds
        f.d.box(STONE, a - 0.22, c + 0.22, DEPTH, DEPTH + 0.15, b - 0.14, b, SHADE, 2.0, skip=("-v",))
    f.cornice(z - 0.12, 0.3, 0.24, SHADE)
    for i, u in enumerate(us):
        if i not in big:
            stone_balcony(f, u, z + 0.14, 2.1, SHADE, out=0.85)
    if big:
        a, b = us[big[-1]], us[big[0]]
        stone_balcony(f, (a + b) / 2, z + 0.14, b - a + 1.9, SHADE, out=0.85)
    f.cornice(T - 0.45, 0.45, 0.62, (176, 174, 168), dentil=0.6)
    f.m.box(STONE, 0, f.L, -0.35, 0.18, T, T + 1.5, (188, 186, 180), 2.0)      # the grey attic that hides the roof
    f.d.box(STONE, -0.05, f.L + 0.05, -0.4, 0.28, T + 1.5, T + 1.64, (170, 168, 162), 2.0)


def banca(f):
    _banca(f, [0.12, 0.33, 0.5, 0.67, 0.88], [(0.0, 0.225), (0.775, 1.0)], (1, 2, 3))
    f.sign("s_debit", f.x(0.5), f.z1 + 0.4, 4.6, 0.75, 0.2)


def banca_lato(f):
    _banca(f, [0.5], [(0.0, 0.14), (0.86, 1.0)], ())


def beige(f):
    G, T = f.G, f.z1
    z = G + 4.15
    portico(f, z, 4, BEIGE, ["bar", "bar"], spring=2.9, pier=0.6, column=0.2, kind="rect")
    axes = [0.2, 0.52, 0.83]
    us = floors(f, z, T - 0.2, axes, [Row(1.0, 1.1, 0.68, 0.1, cell="f_rolle", frame=0.12, run=(0.03, 0.97, "iron"), sill=None), Row(1.0, 1.1, 0.66, 0.12, cell="f_rolle", frame=0.12, iron=(0, 2), bw=2.5, sill=None),
                                      Row(0.9, 1.1, 0.6, 0.16, cell="f_rolle", frame=0.12, iron=(0, 1, 2), bw=1.5, sill=None)], BEIGE, (212, 200, 166))
    f.iron_balcony(us[1], z + (T - 0.2 - z) / 2.9 * 1.12, 1.5, 0.3, slab=PALE)
    f.awning(f.x(0.5), z - 0.5, f.L - 1.2, 2.2, (92, 30, 38), drop=0.35)
    f.cornice(T - 0.24, 0.24, 0.5, (206, 194, 160))
    eaves(f, T, 0.7, 0.1, (112, 78, 62))


# ------------------------------------------------------------------ the orange palace
def _arancio(f, white, arches, axes, balc, low):
    """white: the rusticated strips at the corners; arches: middles; axes; balc: {row: [(share from, to)]} iron balconies."""
    G, T, d, W = f.G, f.z1, f.d, CLEAR
    z = G + 4.2
    if low:
        portico(f, z, arches, W, ["negozio_a", "negozio_b", "negozio_b", "negozio_a"][:max(1, arches - 1)], spring=2.1, pier=1.45, open_ends=(False, False), mat=PLASTER)
        grooves(f, G + 0.6, z - 0.2, 0, f.L, 0.44, [box(f.L / arches * (i + 0.5) - 1.25, 0, f.L / arches * (i + 0.5) + 1.25, G + 3.4) for i in range(arches)])
    else:
        f.wall(f.z0, z, ORANGE, PLASTER, [(arch(f.x(0.88), G, 1.9, 3.1), "negozio_a"), (rect(f.x(0.55), G + 1.0, 1.4, 1.8), "f_scura"), (rect(f.x(0.25), G, 1.2, 2.5), "porta")])
    H = (T - z) / 2.85
    rows = [Row(1.0, 1.05, 0.66, 0.1, frame=0.13, shut="g_perla", hat="flat", sill=None), Row(0.95, 1.05, 0.62, 0.16, frame=0.13, shut="g_perla"), Row(0.9, 0.95, 0.5, 0.2, frame=0.13, shut="g_perla", sill=None)]
    floors(f, z, T, axes, rows, ORANGE, W)
    for s0, s1 in white:
        a, b = sorted((f.x(s0), f.x(s1)))
        s = box(a, z, b, T - 0.3)
        for i, r in enumerate(rows):
            zf = z + (0, 1.0, 1.95)[i] * H
            for x in axes:
                h = rect(f.x(x), zf + r.up * r.h * H - 0.02, 1.05 + 1.0 + 0.3, r.k * r.h * H + 0.5)
                s = s.difference(h)
        f.relief(s, DEPTH - 0.01, DEPTH + 0.035, W)
        grooves(f, z + 0.3, T - 0.4, a, b, 0.42, [rect(f.x(x), z, 2.4, T - z) for x in axes])
    for i in (1, 2):
        f.band(z + (0, 1.0, 1.95)[i] * H - 0.1, 0.2, 0.09, W)
    f.cornice(z - 0.12, 0.26, 0.16, W)
    for i, L in balc.items():
        for s0, s1 in L:
            a, b = sorted((f.x(s0), f.x(s1)))
            f.iron_balcony((a + b) / 2, z + (0, 1.0, 1.95)[i] * H + (0.1, 0.12, 0.18)[i], b - a, (0.95, 0.85, 0.4)[i], slab=PALE)
    f.cornice(T - 0.3, 0.3, 0.45, W)
    eaves(f, T, 0.6, 0.1, (124, 70, 52))


def arancio(f):
    q = [0.16, 0.39, 0.64, 0.84]
    _arancio(f, [(0.0, 0.045), (0.93, 1.0)], 4, q, {0: [(0.05, 0.96)], 1: [(0.27, 0.75)], 2: [(s - 0.055, s + 0.055) for s in q]}, True)


def arancio_lato(f):
    _arancio(f, [(0.72, 1.0)], 1, [0.12, 0.33, 0.55, 0.87], {0: [(0.76, 0.98)], 2: [(0.83, 0.91), (0.51, 0.59)]}, False)


class Torretta(bk.Reskin):
    """The turret on the orange roof, its walls in the colour of the house, a round and two shuttered windows a side."""
    F = Frame((-6010.95, 19697.2), (-6009.95, 19697.2))
    poly = Polygon([(-6013.7, 19694.0), (-6008.7, 19693.2), (-6008.1, 19699.3), (-6012.9, 19700.3)])
    MAT, TILE = PLASTER, 2.0

    @classmethod
    def takes(cls, c, mat):
        return super().takes(c, mat) & (c[:, 2] > 213.0)

    def colour(self, c):
        return np.tile(np.array(kit.tint(ORANGE, kit.PLASTER_MEAN), float), (len(c), 1))


class Colmo(bk.Reskin):
    """What stands higher than the yellow house's eaves behind it, in its own colour."""
    F = Frame((-5990.0, 19700.0), (-5989.0, 19700.0))
    poly = Polygon([(-5996.4, 19692.5), (-5981.2, 19692.5), (-5981.2, 19717.0), (-5996.4, 19717.0)])
    MAT, TILE, DROP = PLASTER, 2.0, ()

    @classmethod
    def takes(cls, c, mat):
        return super().takes(c, mat) & (c[:, 2] > 200.0)     # by their middles: a gable is one tall triangle from the ground

    def colour(self, c):
        return np.tile(np.array(kit.tint(OCHRE, kit.PLASTER_MEAN), float), (len(c), 1))


class Bottega(bk.Reskin):
    """The survey made a tower of the terrace on the little shop before the corner house: away with it."""
    F = Frame((-5958.0, 19685.4), (-5952.5, 19685.4))
    poly = Polygon([(-5958.0, 19685.2), (-5952.4, 19685.2), (-5952.4, 19688.05), (-5958.0, 19688.05)])

    @classmethod
    def takes(cls, c, mat):
        return shapely.contains_xy(cls.poly, c[:, 0], c[:, 1])

    def build(self, A, g):
        pass


# ------------------------------------------------------------------ pink and yellow
def belotti(f):
    G, T, C = f.G, f.z1, PINK
    z = G + 3.75
    c = f.L / 2
    portico(f, z, 1, C, ["negozio_b"], spring=1.25, rise=1.85, pier=0.9, kind="segment", signs=[("s_ottica", 2.4, 0.42)])
    H = (T - z) / 3
    us = [f.x(s) for s in (0.16, 0.5, 0.84)]
    two = [f.x(s) for s in (0.2, 0.8)]
    hs = [rect(u, z + (0.12 if i == 1 else 0.75), 1.0, H * 0.58 + (0.55 if i == 1 else 0)) for i, u in enumerate(us)]
    hs += [rect(u, z + H + 0.3, 1.0, H * 0.7) for u in two] + [rect(u, z + 2 * H + 0.3, 1.0, H * 0.66) for u in two]
    f.wall(z, T, C, PLASTER, [(h, "f_media") for h in hs])
    for h in hs:
        f.surround(h, (238, 214, 210), 0.09, 0.03, 0)
        f.shutters(h, "g_lilla", 0.5)
    f.iron_balcony(c, z + 0.1, 2.6, 0.85, slab=PALE)
    for i in (1, 2):
        for u in two:
            f.iron_balcony(u, z + i * H + 0.22, 1.7, 0.6, slab=PALE)
    f.sign("s_belo", c, z + H * 1.55, 2.2, 0.45)
    f.relief(box(0, f.G - 0.5, f.L, f.G + 0.0), DEPTH, DEPTH + 0.02, GRANITE)
    eaves(f, T, 0.6, 0.1, (124, 84, 66))


def _ocra(f, n, axes, low):
    G, T = f.G, f.z1
    z = G + 4.0
    H = (T - z) / 3
    f.wall(z, T, OCHRE, PLASTER, hs := [(rect(f.x(s), z + i * H + (0.15 if k % 2 == 1 and i < 2 else 0.6), 1.0, H * 0.58 + (0.5 if k % 2 == 1 and i < 2 else 0.0)), "f_media")
                                        for i in range(3) for k, s in enumerate(axes)])
    for j, (h, _) in enumerate(hs):
        i, k = divmod(j, len(axes))
        f.surround(h, (246, 206, 120), 0.08, 0.03, 0.08 if not i else 0)
        f.shutters(h, "g_perla", 0.5)
        a, b, c, _t = h.bounds
        if i or k % 2 == 1:
            f.iron_balcony((a + c) / 2, b - 0.06, 2.3 if k % 2 == 1 and i < 2 else 1.4, 0.8 if k % 2 == 1 and i < 2 else 0.35, slab=PALE)
    low(z)
    eaves(f, T, 0.8, 0.12, (116, 84, 66))


def ocra(f):
    def low(z):
        portico(f, z, 2, OCHRE, ["negozio_a", "negozio_b"], spring=1.55, pier=1.9, ring=None)
        f.d.box(METAL, 0.8, f.L - 0.8, DEPTH, DEPTH + 0.3, z - 0.32, z - 0.26, (90, 84, 78), 2.0)
        f.sign("s_lavoro", f.x(0.5), G_(f) + 2.9, 1.5, 0.5, DEPTH + 0.05)
    _ocra(f, 2, [0.14, 0.5, 0.83], low)


def G_(f):
    return f.G


def ocra_lato(f):
    def low(z):
        f.wall(f.z0, z, OCHRE, PLASTER, [(arch(f.x(0.13), f.G, 2.6, 3.0), "negozio_b"), *[(rect(f.x(s), f.G + 0.3, 2.4, 2.4), "negozio_a") for s in (0.42, 0.66, 0.88)]])
    _ocra(f, 0, [0.14, 0.38, 0.62, 0.86], low)


# ------------------------------------------------------------------ the department store
def manor(f):
    """The low front: dark shop below under white blinds, three glazed arches, the terrace with its rail."""
    G, T, C = f.G, f.z1, CREAM
    z = G + 4.05
    portico(f, z, 3, (196, 190, 178), ["super", "negozio_b"], spring=3.0, pier=0.55, column=0.26, kind="rect")
    p = f.L / 3
    hs = [arch(p * (i + 0.5), z + 0.75, p - 0.55, T - z - 1.35, 11) for i in range(3)]
    f.wall(z, T, C, PLASTER, [(h, "f_vetro") for h in hs])
    f.band(z, 0.3, 0.12, (150, 144, 134))
    f.awning(f.L / 2, z - 0.05, f.L - 0.4, 1.7, (240, 238, 232), drop=0.75)
    f.cornice(T - 0.5, 0.5, 0.75, (150, 140, 126), dentil=0.5)
    f.sheet((0.05, DEPTH + 0.45), (f.L - 0.05, DEPTH + 0.45), T, T + 0.95, f.A.cells["ferro"])


def manor_insegna(f):
    manor(f)
    f.d.box(METAL, f.x(0.75) - 1.7, f.x(0.75) + 1.7, DEPTH + 0.55, DEPTH + 0.7, f.z1 - 0.1, f.z1 + 1.05, (44, 46, 52), 2.0)
    f.sign("s_manior", f.x(0.75), f.z1 + 0.1, 3.0, 0.78, DEPTH + 0.7)


def manor_lato(f):
    f.wall(f.z0, f.z1, CREAM, PLASTER, [(rect(f.x(0.5), f.G, 2.6, 2.9), "negozio_b"), (rect(f.x(0.5), f.G + 4.9, 2.2, 2.2), "f_vetro")])
    f.band(f.G + 4.05, 0.3, 0.12, (150, 144, 134))
    f.cornice(f.z1 - 0.5, 0.5, 0.75, (150, 140, 126), dentil=0.5)


def manor_alto(f):
    """The two floors over the terrace: tall windows, painted crowns, rails."""
    T, z = f.z1, 205.6
    floors(f, z, T, [0.1, 0.24, 0.38, 0.55, 0.72, 0.88], [Row(1.0, 1.05, 0.72, 0.05, cell="f_scura", frame=0.12, sill=None), Row(1.0, 1.05, 0.62, 0.12, cell="f_scura", frame=0.12, sill=None, iron=(3, 4, 5), run=(0.02, 0.45, "iron"), bw=1.5)],
           CREAM, (226, 204, 166))
    for s in (0.1, 0.24, 0.38, 0.55, 0.72, 0.88):
        f.d.picture("mp_kit_cut", f.x(s), DEPTH, T - 1.0, 1.7, 0.6, "+v", f.A, "corona", off=0.02)
    f.cornice(T - 0.25, 0.25, 0.4, (226, 204, 166))
    eaves(f, T, 0.7, 0.1, (92, 74, 64))


# ------------------------------------------------------------------ the old row to the east
def angolo(f):
    """The corner house beside the store: orange-yellow, white shutters, the terrace on its low shop."""
    G, T, C = f.G, f.z1, (246, 202, 128)
    z = G + 3.9
    portico(f, z, 3, (226, 210, 182), ["negozio_a", "bar"], spring=2.7, pier=0.6, kind="rect")
    floors(f, z, T, [0.2, 0.52, 0.82], [Row(1.0, 0.95, 0.6, 0.18, frame=0.08, shut="g_bianco", run=(0.05, 0.95, "iron"), sill=None), Row(1.0, 0.95, 0.56, 0.2, frame=0.08, shut="g_bianco", iron=(1,)), Row(0.95, 0.95, 0.54, 0.2, frame=0.08, shut="g_bianco", run=(0.3, 0.95, "iron"))],
           C, (250, 224, 170))
    eaves(f, T, 0.7, 0.1, (120, 84, 64))


def angolo_lato(f):
    G, T, C = f.G, f.z1, (246, 202, 128)
    f.wall(f.z0, G + 3.9, (226, 210, 182), PLASTER, [(rect(f.x(0.5), G + 0.4, 3.0, 2.4), "negozio_b")])
    floors(f, G + 3.9, T, [0.28, 0.74], [Row(1.0, 0.95, 0.56, 0.2, frame=0.08, shut="g_bianco")] * 3, C, (250, 224, 170))
    eaves(f, T, 0.7, 0.1, (120, 84, 64))


def _fila(col, trim, shut, axes, arches, rows, awn=None, sign=None, kind="arch"):
    def draw(f):
        G, T = f.G, f.z1
        z = G + 3.95
        portico(f, z, arches, trim, ["bar", "negozio_a", "negozio_b"][:max(1, arches - 1)], spring=2.1 if kind == "arch" else 2.9, pier=0.75, column=0.23 if kind == "arch" else None, kind=kind)
        floors(f, z, T - 0.1, axes, [r._replace(shut=shut) if shut else r for r in rows], col, trim)
        if awn:
            f.awning(f.x(0.5), z - 0.25, f.L - 1.0, 2.6, awn, drop=0.8, sign=sign)
        f.cornice(T - 0.28, 0.28, 0.45, trim)
        eaves(f, T, 0.65, 0.1, (112, 80, 64))
    return draw


R_ = Row(1.0, 1.0, 0.6, 0.16, frame=0.12)
svizzero = _fila((250, 232, 200), WHITE, "g_scuro", even(4), 4, [R_._replace(run=(0.05, 0.95, "iron")), R_._replace(iron=(1, 2)), R_], (214, 184, 60), "s_svizzero", "rect")
lunga = _fila((226, 204, 188), (240, 232, 220), None, even(4), 4, [R_._replace(run=(0.1, 0.9, "iron")), R_._replace(run=(0.1, 0.9, "iron")), R_._replace(iron=(0, 3))], (196, 60, 52), "s_bar", "rect")
alta = _fila((244, 210, 150), WHITE, "g_verde", even(3), 3, [R_._replace(iron=(1,), hat="flat"), R_._replace(iron=(0, 2)), R_, R_._replace(h=0.85)], (232, 226, 210))
rosata = _fila((240, 200, 184), WHITE, "g_scuro", even(3), 3, [R_._replace(iron=(0, 1, 2)), R_, R_, R_._replace(h=0.85, iron=(1,))])
dodici = _fila((236, 228, 206), WHITE, "g_perla", even(4), 4, [R_._replace(iron=(1, 2), hat="flat"), R_._replace(iron=(0, 3)), R_, R_], (96, 116, 104))

ROW = [*corners("Banca", [(-6028.7, 19697.5), (-6041.7, 19695.2), (-6043.6, 19701.6)], 195.5, 210.3, [banca, banca_lato], back=1.3),
       house("Beige", *back((-6018.4, 19697.6), (-6028.6, 19696.6), 0.75), 195.5, 210.5, beige, back=0.7),
       *corners("Arancio", [(-6002.9, 19687.4), (-6017.6, 19687.4), (-6014.8, 19709.4)], 195.5, 212.3, [arancio, arancio_lato], back=1.4),
       Torretta, Colmo, Bottega,
       house("Belotti", *back((-5995.3, 19687.1), (-6002.75, 19687.1), 0.3), 195.5, 210.6, belotti, back=1.0),
       *corners("Ocra", [(-5983.5, 19706.0), (-5982.4, 19690.1), (-5995.3, 19687.85)], 195.5, 210.2, [ocra_lato, ocra], back=1.1),
       *corners("Manor", [(-5962.2, 19690.2), (-5969.9, 19691.0), (-5978.2, 19690.45), (-5979.4, 19695.0)], 195.5, 205.5, [manor, manor_insegna, manor_lato], back=0.7),
       house("ManorAlto", *back((-5959.0, 19696.6), (-5979.6, 19695.6), 0.25), 205.6, 212.4, manor_alto, back=0.8),
       *corners("Angolo", [(-5949.0, 19688.4), (-5957.8, 19688.4), (-5958.5, 19696.4)], 195.5, 211.0, [angolo, angolo_lato], back=1.0),
       house("Lunga", (-5937.8, 19688.1), (-5948.8, 19688.1), 195.5, 210.9, lunga),
       house("Svizzero", (-5926.9, 19688.9), (-5937.6, 19688.2), 195.5, 210.6, svizzero),
       house("Alta", (-5916.9, 19688.8), (-5926.7, 19687.7), 195.5, 214.1, alta),
       house("Rosata", (-5908.6, 19690.3), (-5917.1, 19688.7), 195.5, 212.0, rosata),
       house("Dodici", (-5897.8, 19693.5), (-5908.8, 19691.8), 195.5, 211.8, dodici)]
BUILDINGS = ROW


# ------------------------------------------------------------------ pictures
def cells(A, rng):
    shared_cells(A, rng)
    A.put("g_perla", fc.louvre(56, 180, (190, 194, 184)))
    A.put("g_lilla", fc.louvre(56, 180, (176, 164, 172)))
    A.put("f_vetro", kit.curtain_cell(200, 300, rng, frame=(70, 66, 60), mull=2, base=(74, 92, 98), sky=60, inside=kit.office_inside))
    A.put("corona", crown())


def crown(w=170, h=60):
    from PIL import Image, ImageDraw
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c, k = w // 2, (196, 160, 104, 255)
    for s in (-1, 1):
        d.arc([c + s * 40 - 34, 14, c + s * 40 + 34, 74], 180, 360, fill=k, width=5)
        d.ellipse([c + s * 66 - 9, 36, c + s * 66 + 9, 54], fill=k)
    d.ellipse([c - 14, 8, c + 14, 40], fill=(206, 176, 124, 255), outline=(150, 112, 66, 255), width=3)
    return im


def signs(A, rng):
    text(A, "s_debit", "DEBIT SUISSE", 460, 70, (54, 58, 66), 54, font=kit.SERIF)
    text(A, "s_ottica", "BELLOTTI", 300, 56, (240, 236, 220), 40, sp=3)
    text(A, "s_belo", "BELLOTTI", 260, 54, (206, 160, 164), 44)
    text(A, "s_lavoro", "Adeccolo", 220, 70, (246, 240, 236), 44, bg=(196, 34, 36, 255))
    text(A, "s_manior", "MANIOR", 300, 78, (244, 244, 242), 62, sp=4)
    text(A, "s_svizzero", "Pizzeria Svizzerotto", 420, 42, (90, 40, 30), 32, font=kit.SERIF)
    text(A, "s_bar", "GELATERIA  BAR  AL BOCCONE", 520, 42, (246, 236, 220), 30)


def textures():
    rng = np.random.default_rng(1859)
    return shared_textures(rng), atlas(rng, cells, signs)


def nord_step(root, report=None):
    return bk.step("locarno_nord", BUILDINGS, textures, root, report, origin_z=200.0, mats=materials)
