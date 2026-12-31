"""The houses round Piazza Indipendenza at Lugano by hand from free photos (2026-12-25): part of the finishing step
`lugano_casino` (lugano_casino.py has the Casinò, the Palazzo dei Congressi, Piazza Castello, the monument and the park).

From the photos (docs/lugano_foto.md): the long pale house on the west side of the gardens with its taller middle under a
pediment, grey-blue shutters, iron balconies and doors framed in grey stone, going on along Corso Pestalozzi; on the north
side the hotel with two floors of wide arches and green blinds, the yellow palace with grey stone corners and a painted
frieze, the pale palace banded in stone at the corner of Piazza Castello; the low arcade building with coloured blinds; the
church of San Rocco; behind the Casinò the corner palace with its flowered balconies and its yellow neighbour. Names are parodies.
"""
import numpy as np
from PIL import Image, ImageDraw
from shapely.geometry import Point, Polygon, box
import case_kit as kit
import facciate as fc
import lugano_riva as lr
import lugano_vetrine as lv
from facciate import DEPTH, PLASTER, RUST, STONE, arch, rect
from lugano_riva import METAL, Row, eaves, even, floors, stone_balcony, street, wrap

GREY = (150, 152, 150)                                       # the stone of doors and plinths

# ---------------------------------------------------------------- the long house
ROW_C, ROW_T = (238, 222, 200), (216, 206, 188)


def long_house(n, rows=2, doors=None, shut=True, runs=(), iron=(), arched=(), sign=None, G=274.2, h=4.5, pediment=None):
    """One part of the long house: n axes; runs: long balconies (floor, share, share); iron: (floor, axis) with a balcony;
    pediment: (share, half width, height) of the gable over the eaves line."""
    def draw(f):
        L, ax = f.L, even(n)
        w = min(2.3, L / n - 1.2)
        low = [(s, 1.7 if i in arched else w, 3.3 if i in arched else 3.45, "porta_i" if i in arched else doors or lv.shop_of(L, i), "arch" if i in arched else "rect") for i, s in enumerate(ax)]
        z = street(f, h, ROW_C, low, PLASTER, None, G)
        f.band(z - 0.12, 0.28, 0.12, ROW_T, 0.0, L)
        f.band(G - 0.6, 1.0, 0.06, GREY, 0.0, L)
        for i, d in enumerate(low):                          # grey stone frames and the grooves of the ground floor
            q = arch(f.x(d[0]), G, d[1], d[2]) if i in arched else rect(f.x(d[0]), G, d[1], d[2])
            f.relief(fc.around(q, 0.24), DEPTH, DEPTH + 0.08, GREY)
            f.d.blob(METAL, f.d.F.W(f.x(d[0]) + d[1] / 2 + 0.6, DEPTH + 0.35, G + 2.9), (0.17, 0.17, 0.2), (244, 242, 232), np.random.default_rng(1), k=6)
        R = []
        for k in range(rows):
            run = next(((a, b, "iron") for q, a, b in runs if q == k), ())
            R.append(Row(1, 1.2, 0.62, 0.16, frame=0.13, sill=0.1, shut="persiana_i" if shut else None, cell="f_chiara", band=k > 0 and rows > 2,
                         run=run, iron=tuple(i for q, i in iron if q == k), bw=2.3, hat="flat" if k == 0 else None))
        top = f.z1 - 1.15
        floors(f, z, top, ax, R, ROW_C, ROW_T, iron="ferro")
        f.wall(top, f.z1, ROW_C, PLASTER, [(rect(f.x(s), top + 0.35, 0.95, 0.38), "sfiato") for s in ax])       # the vents of the attic
        f.quoins(G + 0.4, f.z1 - 0.3, ROW_T, ((0, 1), (L, -1)), w=0.8, h=0.5, out=0.05)
        f.cornice(f.z1 - 0.25, 0.3, 0.75, ROW_T, dentil=0.55 if pediment else 0.0)
        if sign:
            k, s, wd = sign
            f.sign(k, f.x(s), z + 0.75, wd, 0.55, v=DEPTH + 0.98)
        if pediment:
            s, r, H = pediment
            u, z1 = f.x(s), f.z1 + 0.05
            tri = Polygon([(u - r, z1), (u + r, z1), (u, z1 + H)])
            f.relief(tri, 0.0, DEPTH, kit.tint(ROW_C, kit.PLASTER_MEAN), PLASTER)
            f.relief(tri.difference(Polygon([(u - r * 0.88, z1 + 0.3), (u + r * 0.88, z1 + 0.3), (u, z1 + H - 0.5)])), DEPTH, DEPTH + 0.6, ROW_T)
            ring = Point(u, z1 + H * 0.36).buffer(0.5, quad_segs=5)
            f.relief(ring, DEPTH, DEPTH + 0.1, ROW_T)
            f.d.picture("mp_kit_cut", u, DEPTH + 0.1, z1 + H * 0.36 - 0.36, 0.72, 0.72, "+v", f.A, "oculo", off=0.02)
    return draw


def flank(f):
    """The side of the taller middle over its neighbours' roofs."""
    f.wall(f.z0, f.z1, ROW_C, PLASTER, [])
    f.cornice(f.z1 - 0.25, 0.3, 0.5, ROW_T)


# ---------------------------------------------------------------- the hotel with the green blinds
HOT, HT, GREEN = (240, 224, 188), (200, 194, 180), (112, 152, 122)


def hotel(n, front):
    def draw(f):
        L, G = f.L, 274.35
        w = L / n
        r = min(w - 0.75, 3.35)
        ax = even(n)
        us = [f.x(s) for s in ax]
        mid = n // 2 if front else -1
        z1 = G + 4.55
        z2 = z1 + 4.35
        f.wall(f.z0, z1, HOT, PLASTER, [(arch(u, G + (0.0 if i == mid else 0.75), r, 3.75 if i == mid else 3.0), "porta_h" if i == mid else "arco_v") for i, u in enumerate(us)])
        f.wall(z1, z2, HOT, PLASTER, [(arch(u, z1 + 0.75, r, 3.25), "avvolgibile" if i % 5 != 4 else "arco_v") for i, u in enumerate(us)])
        f.band(G - 0.6, 1.1, 0.06, HT, 0.0, L)
        for i, u in enumerate(us):
            f.relief(fc.around(arch(u, G + 0.6, r, 3.15), 0.26), DEPTH, DEPTH + 0.1, HT)
            f.relief(fc.around(arch(u, z1 + 0.75, r, 3.25), 0.26), DEPTH, DEPTH + 0.1, HT)
            if i != mid:                                     # the scalloped white blind and the green board with the name
                f.awning(u, G + 3.55, r * 0.86, 0.75, (238, 236, 228), 0.55)
                f.d.box(METAL, u - r / 2 - 0.05, u + r / 2 + 0.05, DEPTH, DEPTH + 0.09, z1 + 0.12, z1 + 0.68, GREEN, 2.0, skip=("-v",))
                f.sign("albergo" if i % 2 == 0 else "pestalazzi", u, z1 + 0.16, 2.6, 0.48, v=DEPTH + 0.09)
                f.flowers(u, G + 0.8, r * 0.4, DEPTH + 0.02, 0.35)
        for i in range(n + 1):                               # the columns between the arches
            u = min(max(i * w, 0.3), L - 0.3)
            f.pilaster(u, G + 0.0, G + 2.6, 0.5, HT, out=0.14, cap=HT, round_=0 < i < n)
            f.pilaster(u, z1 + 0.4, z1 + 3.0, 0.42, HT, out=0.12, cap=HT, round_=0 < i < n)
        f.band(z1 - 0.1, 0.2, 0.12, HT, 0.0, L)
        if front:
            stone_balcony(f, us[mid], z1 + 0.35, r + 0.9, HT, out=0.9)
        f.cornice(z2, 0.3, 0.3, HT)
        top = f.z1 - 1.5
        R = [Row(1, 1.25, 0.56, 0.22, hat="tri", frame=0.2, cell="f_scura", band=False), Row(1, 1.2, 0.54, 0.22, frame=0.18, cell="f_scura", band=False)]
        floors(f, z2 + 0.3, top, ax, R, HOT, HT)
        for z in np.arange(z2 + 0.75, top, 0.55):            # the fine joints of the plaster
            f.d.box(STONE, 0, L, DEPTH - 0.01, DEPTH + 0.008, z - 0.015, z + 0.015, (214, 198, 164), skip=("-v",))
        f.quoins(z2 + 0.4, top - 0.1, HT, ((0, 1), (L, -1)), w=0.7)
        f.cornice(top, 0.4, 0.8, HT, dentil=0.6)
        f.wall(top + 0.4, f.z1, HOT, PLASTER, [(rect(u, top + 0.55, 1.6, 0.45), "nastro_i") for u in us])
        eaves(f, f.z1 - 0.12, 0.7, 0.18, (70, 72, 74))
    return draw


# ---------------------------------------------------------------- the yellow palace with the painted frieze
YEL, YST = (236, 200, 116), (164, 164, 162)


def frieze_palace(n, shops, sign=False):
    def draw(f):
        L, G = f.L, 274.3
        z = street(f, 4.6, YST, [(s, min(L / n - 0.8, 2.3), 3.6, lv.shop_of(L, i)) for i, s in enumerate(even(n))], RUST, YST, G) if shops else \
            street(f, 4.6, YST, [(s, 1.3, 2.2, "f_scura") for s in even(n)], RUST, YST, G)
        if sign:
            f.sign("tessla", f.x(even(n)[1]), G + 3.75, 2.6, 0.6)
            f.awning(f.x(even(n)[-1]), G + 3.7, 2.8, 1.1, (52, 92, 84), 0.55)
        ax = even(n)
        run = lambda k: tuple(i for i in range(n) if (i + k) % 3 == 1)
        k = Row(1, 1.15, 0.66, 0.13, frame=0.24, cell="f_scura", panel=(244, 214, 138))
        top = f.z1 - 1.0
        floors(f, z, top, ax, [k._replace(stone=run(0), hat="flat"), k._replace(stone=run(2) if shops else (), hat="flat"), k], YEL, YST)
        H = (top - z) / 3
        for i in (1, 2):                                     # the painted bands
            q = max(1, round(L / 4.0))
            for j in range(q):
                f.d.picture(lr.GLASS_CELL, (j + 0.5) * L / q, DEPTH, z + i * H - 0.42, L / q, 0.66, "+v", f.A, "fregio", off=0.02 if i == 1 else 0.021)
        f.quoins(z, top - 0.1, YST, ((0, 1), (L, -1)), w=1.3, h=0.55, out=0.08)
        if shops:
            for u in (1.0, L - 1.0):
                f.d.picture("mp_kit_cut", u, DEPTH + 0.08, z + 2 * H - 0.55, 1.1, 1.1, "+v", f.A, "medaglione", off=0.03)
        f.cornice(top, 1.0, 1.1, YST, dentil=0.6)
        for s in (ax if shops else ()):                      # the dormers
            u = f.x(s)
            f.d.box(METAL, u - 0.75, u + 0.75, -2.4, -0.5, f.z1 + 0.4, f.z1 + 2.5, (104, 84, 74), 2.0)
            f.d.picture(lr.GLASS_CELL, u, -0.5, f.z1 + 1.0, 1.1, 1.2, "+v", f.A, "f_piccola", off=0.02)
    return draw


# ---------------------------------------------------------------- the banded palace on Piazza Castello
BAN, BT = (240, 230, 204), (214, 204, 180)


def banded(n, front=False):
    def draw(f):
        L, G = f.L, 274.4
        z = street(f, 4.7, BT, [(s, min(L / n - 0.7, 2.6), 3.7, lv.shop_of(L, i)) for i, s in enumerate(even(n))], RUST, BT, G)
        if front:
            for i, s in enumerate(even(n)):
                if i % 2 == 0:
                    f.awning(f.x(s), G + 3.75, 2.8, 1.2, (240, 238, 232), 0.7, sign="preziosetti")
        ax = even(n)
        m = n // 2
        side = (0, n - 1) if n > 2 else ()
        k = Row(1, 1.2, 0.6, 0.17, frame=0.22, cell="f_scura", sill=0.12)
        rows = [k._replace(hat="tri", stone=side, run=(m / n + 0.01, (m + 1) / n - 0.01, "stone") if front else ()), k._replace(hat="curve", stone=side if front else ()),
                k._replace(hat="flat", iron=side), k._replace(h=0.85)]
        top = f.z1 - 1.0
        floors(f, z, top, ax, rows, BAN, BT)
        H = (top - z) / 3.85
        for zz in np.arange(z + 0.5, z + 2 * H, 0.5):        # bands of stone on the two lower floors, beside the windows
            for a, b in ((0.0, 0.9), (L - 0.9, L)):
                f.d.box(STONE, a, b, DEPTH, DEPTH + 0.05, zz, zz + 0.4, BT, 2.0, skip=("-v",))
        f.quoins(z + 2 * H, top - 0.1, BT, ((0, 1), (L, -1)), w=0.8)
        f.cornice(top, 1.0, 1.25, BT, dentil=0.65)
    return draw


def cut_corner(f):
    """Its corner cut off between two fronts, 1.7 m wide: left as it was, the yellow wall of the old house showed in it from the ground to the eaves."""
    z = street(f, 4.7, BT, [], RUST, BT, 274.4)
    top = f.z1 - 1.0
    f.wall(z, top, BAN)
    H = (top - z) / 3.85
    for zz in np.arange(z + 0.5, z + 2 * H, 0.5):            # the bands of stone go round it
        f.d.box(STONE, 0.0, f.L, DEPTH, DEPTH + 0.05, zz, zz + 0.4, BT, 2.0, skip=("-v",))
    f.cornice(top, 1.0, 1.25, BT, 0.0, f.L)


# ---------------------------------------------------------------- the low arcade
ARC, AT = (206, 196, 172), (184, 174, 152)
BLINDS = ((172, 50, 42), (214, 104, 72), (222, 140, 136), (36, 138, 112), (128, 92, 80), (236, 232, 222))


def arcade(n, first=0, sign=False):
    def draw(f):
        L, G = f.L, 274.25
        w = L / n
        r = min(w - 0.7, 3.9)
        z1 = G + 4.9
        us = [f.x(s) for s in even(n)]
        hs = [arch(u, G, r, 4.2) for u in us]
        f.wall(f.z0, z1, ARC, PLASTER, [(h, "sottoportico") for h in hs])
        rng = np.random.default_rng(17 + first)
        for i, (u, h) in enumerate(zip(us, hs)):
            f.relief(fc.around(h, 0.3), DEPTH, DEPTH + 0.12, AT)
            c = BLINDS[(i * 2 + first) % len(BLINDS)]        # the rolled blind fills the round of the arch
            f.plate(f.d, "mp_kit_tenda", h.intersection(box(u - r, G + 4.2 - r * 0.62, u + r, G + 5)), DEPTH - 0.08, c)
        for i in range(n + 1):
            u = min(max(i * w, 0.32), L - 0.32)
            end = i in (0, n)
            f.pilaster(u, G - 0.1, G + 4.2 - r / 2 + 0.25, 0.62 if end else 0.46, AT, out=0.2 if end else 0.14, cap=AT, round_=not end)
            if not end:                                      # a cartouche over every column
                f.d.blob(STONE, f.d.F.W(u, DEPTH + 0.06, G + 4.0), (0.52, 0.12, 0.42), AT, rng, k=6)
                f.d.blob(STONE, f.d.F.W(u, DEPTH + 0.14, G + 4.02), (0.24, 0.1, 0.24), (196, 188, 168), rng, k=6)
        f.cornice(z1, 0.35, 0.28, AT, dentil=0.35)
        top = f.z1 - 0.75
        holes = []
        for i, u in enumerate(us):                           # three round windows a bay, the middle one wider
            q = r / 3.9
            k = "f_tapparella" if (i + first) % 3 else "f_chiara_a"
            holes += [(arch(u + s * 1.32 * q, z1 + 0.85, b * q, top - z1 - 1.15), k) for s, b in ((-1, 0.95), (0, 1.25), (1, 0.95))]
        f.wall(z1 + 0.35, top, ARC, PLASTER, holes)
        for h, _ in holes:
            f.relief(fc.around(h, 0.14), DEPTH, DEPTH + 0.07, AT)
        for z in np.arange(z1 + 0.9, top - 0.3, 0.42):
            for i in range(n + 1):
                a, b = max(i * w - (w - r) / 2 - 0.05, 0.0), min(i * w + (w - r) / 2 + 0.05, L)
                f.d.box(STONE, a, b, DEPTH, DEPTH + 0.03, z, z + 0.36, (212, 202, 180), 2.0, skip=("-v",))
        f.band(z1 + 0.62, 0.16, 0.12, AT, 0.0, L)
        f.cornice(top, 0.6, 1.3, AT, dentil=0.55)
        f.d.box(STONE, 0.0, L, -0.3, DEPTH - 0.05, f.z1 - 0.15, f.z1 + 0.6, (200, 192, 172), 2.0)
        if sign:
            x = f.x(0.985)
            f.d.box(METAL, x - 0.06, x + 0.06, DEPTH + 0.15, DEPTH + 1.05, z1 + 0.3, z1 + 3.5, (150, 44, 34), 2.0)
            for s, k in ((1, "+u"), (-1, "-u")):
                f.d.picture(lr.GLASS_CELL, x + s * 0.06, DEPTH + 0.6, z1 + 0.3, 0.9, 3.2, k, f.A, "cirana", off=0.01)
    return draw


# ---------------------------------------------------------------- San Rocco
OCHRE, OT = (226, 202, 164), (208, 184, 148)


def san_rocco(f):
    """The front: smooth grooves below, three bays between pilasters with niches above, frieze and pediment."""
    L, G, T = f.L, 273.6, f.z1
    zm = G + 5.2
    f.wall(f.z0, zm, OCHRE, PLASTER, [(rect(L / 2, G, 1.7, 3.6), "portone")])
    for z in np.arange(G + 0.5, zm - 0.4, 0.55):
        for a, b in ((0.0, L / 2 - 1.5), (L / 2 + 1.5, L)):
            f.d.box(STONE, a, b, DEPTH, DEPTH + 0.05, z, z + 0.48, OT, 2.0, skip=("-v",))
    f.surround(rect(L / 2, G, 1.7, 3.6), GREY, 0.3, 0.14, sill=0, hat="curve")
    rng = np.random.default_rng(1723)
    for s in (0.18, 0.82):
        f.relief(fc.around(rect(L * s, G + 3.9, 1.9, 0.9), 0.14), DEPTH, DEPTH + 0.14, OT)
    f.cornice(zm, 0.45, 0.35, OT)
    zf = T - 1.5
    niches = [(arch(L * s, zm + 0.9, 1.0, 1.8), "nicchia") for s in (0.2, 0.5, 0.8)]
    eye = arch(L / 2, zf - 1.1, 0.8, 0.85)
    f.wall(zm + 0.45, T, OCHRE, PLASTER, [*niches, (eye, "f_scura")])
    for h, _ in (*niches, (eye, 0)):
        f.surround(h, OT, 0.24, 0.14, sill=0.16, hat="tri" if h is not eye else None)
        a, z, c, e = h.bounds
        for x in (a - 0.5, c + 0.5):                         # scrolls beside the frames
            f.d.blob(STONE, f.d.F.W(x, DEPTH + 0.06, z + 0.25), (0.22, 0.1, 0.36), OT, rng, k=6)
    for s in (0.035, 0.345, 0.655, 0.965):
        u = min(max(L * s, 0.4), L - 0.4)
        f.pilaster(u, zm + 0.45, zf, 0.72, OCHRE, out=0.16, cap=OT)
        f.d.blob(STONE, f.d.F.W(u, DEPTH + 0.2, G + 4.6), (0.4, 0.16, 0.42), OT, rng, k=6)
    f.band(zf, 0.75, 0.18, OT)
    f.cornice(zf + 0.75, 0.75, 0.9, OT, dentil=0.6)
    H = 3.3
    tri = Polygon([(-0.6, T), (L + 0.6, T), (L / 2, T + H)])
    f.relief(tri, -0.3, DEPTH, kit.tint(OCHRE, kit.PLASTER_MEAN), PLASTER)
    f.relief(tri.difference(Polygon([(1.4, T + 0.25), (L - 1.4, T + 0.25), (L / 2, T + H - 0.6)])), DEPTH, DEPTH + 0.95, OT)
    for t in np.linspace(0.12, 0.88, 8):                     # brackets under the slopes
        for u0 in (-0.6, L + 0.6):
            u = u0 + (L / 2 - u0) * t
            f.d.box(STONE, u - 0.12, u + 0.12, DEPTH, DEPTH + 0.75, T + H * t - 0.62, T + H * t - 0.36, OT, 2.0, skip=("-v",))
    f.d.blob(STONE, f.d.F.W(L / 2, DEPTH + 0.1, T + 1.3), (0.7, 0.2, 0.62), OT, rng, k=7)
    W = f.d.F.W
    f.d.tube(METAL, [W(L / 2, 0.1, T + H), W(L / 2, 0.1, T + H + 1.9)], 0.05, fc.IRON, k=5)
    f.d.tube(METAL, [W(L / 2 - 0.5, 0.1, T + H + 1.3), W(L / 2 + 0.5, 0.1, T + H + 1.3)], 0.05, fc.IRON, k=5)


def church_side(f):
    L, G = f.L, 273.6
    n = 5
    f.wall(f.z0, f.z1 - 0.5, OCHRE, PLASTER, [(rect(f.x(s), f.z1 - 4.0, 1.1, 1.7), "f_piccola") for s in even(n)])
    f.band(G - 0.4, 1.2, 0.08, GREY, 0.0, L)
    for s in even(n):
        f.surround(rect(f.x(s), f.z1 - 4.0, 1.1, 1.7), OT, 0.14, 0.05)
    f.quoins(G + 0.8, f.z1 - 0.6, OT, ((0, 1), (L, -1)), w=0.9, h=0.55)
    f.cornice(f.z1 - 0.5, 0.5, 0.6, OT)


# ---------------------------------------------------------------- behind the Casinò
CAN, CNT = (238, 228, 208), (212, 202, 182)


def canova(n, corner=False, G=273.55):
    """The corner palace of about 1905: rough stone below, flowered frames, balconies richer from floor to floor."""
    def draw(f):
        L = f.L
        z = street(f, 4.6, CNT, [(s, min(L / n - 0.7, 2.2), 3.4, lv.shop_of(L, i), "segment") for i, s in enumerate(even(n))], RUST, CNT, G)
        ax = even(n)
        odd = tuple(range(n)) if corner else tuple(i for i in range(n) if i % 3 == 1)
        k = Row(1, 1.2, 0.62, 0.15, frame=0.2, cell="f_chiara", hat="curve")
        rows = [k._replace(stone=odd, bw=2.4), k._replace(iron=odd), k._replace(iron=odd, hat="flat"), k._replace(iron=odd if corner else (), hat=None, h=0.9)]
        top = f.z1 - 0.9
        us = floors(f, z, top, ax, rows, CAN, CNT)
        rng = np.random.default_rng(n)
        H = (top - z) / 3.9
        for u in us:                                         # garlands under the sills
            for i in (1, 2, 3):
                f.d.blob(STONE, f.d.F.W(u, DEPTH + 0.02, z + i * H - 0.22), (0.55, 0.1, 0.2), CNT, rng, k=6)
        f.quoins(z, top - 0.1, CNT, ((0, 1), (L, -1)), w=0.6)
        f.cornice(top, 0.9, 1.0, CNT, dentil=0.5)
        if corner:
            f.sign("ovo", L / 2, G + 3.55, 1.0, 1.0)
    return draw


def neighbour(f):
    G, S = 273.5, (222, 206, 164)
    n = 9
    z = street(f, 4.3, (214, 196, 150), [(s, 2.2, 3.1, lv.shop_of(f.L, i)) for i, s in enumerate(even(n))], PLASTER, S, G)
    k = Row(1, 1.15, 0.6, 0.18, frame=0.14, shut="persiana_i", cell="f_chiara")
    floors(f, z, f.z1 - 0.5, even(n), [k._replace(iron=(1, 4, 7)), k._replace(iron=(4,)), k], (244, 218, 142), S)
    f.cornice(f.z1 - 0.5, 0.5, 0.8, S, dentil=0.6)


# ---------------------------------------------------------------- where they stand
EA, EB = np.array((6616.88, 1654.14)), np.array((6607.07, 1549.83))
on = lambda y: tuple(EA + (EB - EA) * (y - EA[1]) / (EB[1] - EA[1]))
ARCADE = [(6616.46, 1687.80), (6616.25, 1676.55), (6593.33, 1677.73), (6582.86, 1678.82), (6575.67, 1679.91), (6548.09, 1685.88)]
CORNER = [(6591.99, 1540.46), (6606.12, 1541.26), (6608.50, 1539.34), (6614.34, 1504.78), (6598.29, 1502.09)]
B = fc.building
FACADES = (
    *wrap("FilaNord", [(6547.45, 1672.55), (6605.59, 1657.13), (6616.87, 1654.14), on(1624.4)], 270.3, 286.9,
          [long_house(17, shut=False, runs=((0, 0.27, 0.36), (0, 0.62, 0.71)), arched=(4, 5, 7, 11, 12), G=274.2, pediment=(0.5, 5.2, 2.2)),
           long_house(3, iron=((0, 1),)), long_house(8, iron=((1, 1), (0, 4), (1, 6)), arched=(3, 4))]),
    B("FilaCentro", on(1624.4), on(1579.5), 270.3, 291.3,
      long_house(12, 3, runs=((0, 0.29, 0.71), (1, 0.29, 0.71)), iron=((2, 0), (2, 11), (1, 1), (1, 10)), arched=(5, 6), sign=("credito", 0.42, 4.4), h=4.7, pediment=(0.5, 22.6, 2.9))),
    B("FilaFiancoNord", (6602.0, 1625.46), (6614.1, 1624.38), 286.8, 291.3, flank),
    B("FilaFiancoSud", (6609.85, 1579.46), (6597.8, 1580.54), 287.0, 291.3, flank),
    *wrap("FilaSud", [on(1579.5), tuple(EB), (6578.26, 1548.04), (6577.63, 1560.09)], 270.3, 287.5,
          [long_house(8, runs=((0, 0.02, 0.23),), iron=((1, 1), (0, 5)), arched=(4,), G=273.9), long_house(8, iron=((0, 1), (1, 1), (0, 5), (1, 5)), G=273.7),
           long_house(3, G=273.7)]),
    *wrap("Albergo", [(6643.03, 1675.85), (6622.72, 1675.85), (6624.50, 1693.10)], 271.4, 290.9, [hotel(5, True), hotel(4, False)]),
    B("PalazzoFregio", (6667.60, 1675.79), (6643.08, 1675.85), 271.4, 290.5, frieze_palace(7, True, True)),
    B("PalazzoFregioEst", (6668.50, 1720.22), (6667.55, 1675.80), 271.4, 290.5, frieze_palace(13, False)),
    *wrap("PalazzoFasce", [(6706.39, 1692.17), (6707.54, 1678.26), (6678.75, 1675.90), (6677.50, 1676.98), (6678.05, 1700.97)], 271.4, 292.2,
          [banded(4), banded(9, True), cut_corner, banded(7)]),
    *wrap("Portici", ARCADE, 271.3, 282.9, [arcade(2, 1), arcade(5, 0, True), arcade(2, 4), arcade(2, 2), arcade(6, 3)]),
    B("SanRocco", (6531.77, 1544.31), (6531.06, 1556.60), 270.3, 285.1, san_rocco, -0.2),
    B("SanRoccoSud", (6565.79, 1546.48), (6531.82, 1544.47), 270.3, 284.9, church_side),
    *wrap("Canova", CORNER, 270.0, 294.0, [canova(4), canova(1, True), canova(10), canova(5)]),
    B("CanovaGiallo", (6549.60, 1537.85), (6584.14, 1539.90), 270.2, 289.7, neighbour),
)


# ------------------------------------------------------------------ pictures
def pictures(A, rng):
    own = np.random.default_rng(1231)
    lv.put_shops(A, own)
    A.put("f_chiara", fc.window(120, 230, rng, frame=(222, 220, 212), bars=3))
    A.put("f_scura", fc.window(120, 230, rng, frame=(72, 74, 80), bars=2, sky=66))
    A.put("f_piccola", fc.window(110, 120, rng, frame=(204, 200, 188), bars=2, curtain=False))
    A.put("persiana_i", fc.louvre(60, 220, (142, 152, 162)))
    A.put("porta_i", fc.panel_door(170, 330, (74, 56, 42)))
    A.put("portone", fc.panel_door(170, 330, (40, 30, 24)))
    A.put("ferro", fc.ironwork())
    A.put("nastro_i", kit.curtain_cell(200, 60, rng, frame=(96, 140, 106), mull=3, base=(54, 60, 60), sky=40))
    im = kit.curtain_cell(330, 300, rng, frame=GREEN, mull=4, trans=0.42, base=(52, 58, 58), sky=48)
    A.put("arco_v", im)
    im = Image.new("RGBA", (330, 325), GREEN + (255,))       # the green roller blind
    d = ImageDraw.Draw(im)
    for y in range(0, 325, 9):
        d.line([(0, y), (330, y)], fill=(84, 122, 94), width=2)
        d.line([(0, y + 3), (330, y + 3)], fill=(132, 172, 140), width=1)
    d.line([(165, 0), (165, 325)], fill=(80, 116, 90), width=3)
    A.put("avvolgibile", im)
    im = fc.panel_door(300, 375, (112, 66, 36), 4)
    ImageDraw.Draw(im).rectangle([0, 0, 300, 90], fill=(60, 58, 54))
    ImageDraw.Draw(im).rectangle([0, 92, 300, 128], fill=(92, 134, 104))
    A.put("porta_h", im)
    im = Image.new("RGBA", (60, 24), (92, 86, 78, 255))
    for y in range(3, 24, 6):
        ImageDraw.Draw(im).line([(0, y), (60, y)], fill=(48, 46, 44), width=3)
    A.put("sfiato", im)
    im = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([2, 2, 78, 78], fill=(76, 92, 106), outline=(214, 206, 190), width=6)
    A.put("oculo", im)
    im = Image.new("RGBA", (400, 66), (196, 190, 178, 255))  # the painted band: scrolls and flowers
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 400, 5], fill=(150, 80, 62))
    d.rectangle([0, 61, 400, 66], fill=(150, 80, 62))
    for i in range(8):
        x = 25 + 50 * i
        d.arc([x - 22, 14, x + 12, 50], 0 if i % 2 else 180, 180 if i % 2 else 360, fill=(74, 100, 132), width=5)
        d.ellipse([x + 8, 24, x + 24, 40], fill=(186, 84, 62))
        d.ellipse([x + 13, 29, x + 19, 35], fill=(236, 206, 120))
    A.put("fregio", im)
    im = Image.new("RGBA", (120, 120), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([2, 2, 118, 118], fill=(178, 82, 60), outline=(206, 200, 188), width=8)
    d.ellipse([42, 26, 78, 66], fill=(232, 200, 150))
    d.pieslice([26, 58, 94, 126], 180, 360, fill=(232, 200, 150))
    A.put("medaglione", im)
    im = Image.new("RGBA", (360, 420), (54, 48, 42, 255))    # under the arcade: a vault, shop windows behind
    d = ImageDraw.Draw(im)
    for y in range(170):
        c = 1.0 - y / 170
        d.line([(0, y), (360, y)], fill=(int(54 + 60 * c), int(48 + 54 * c), int(42 + 44 * c)))
    im.paste(lv.shop("libri", 150, 230, own, (60, 54, 48)), (18, 170))
    im.paste(lv.shop("fiori", 150, 230, own, (60, 54, 48)), (192, 170))
    d.rectangle([0, 400, 360, 420], fill=(110, 104, 96))
    A.put("sottoportico", im)
    A.put("f_tapparella", fc.louvre(120, 210, (44, 96, 76)))
    A.put("f_chiara_a", fc.window(120, 210, rng, frame=(216, 212, 200), bars=2))
    im = Image.new("RGBA", (100, 210), (196, 172, 134, 255))
    d = ImageDraw.Draw(im)
    for r in range(50, 10, -4):
        d.ellipse([50 - r, 50 - r, 50 + r, 50 + r], fill=(196 - (50 - r), 172 - (50 - r), 134 - (50 - r)))
        d.rectangle([50 - r, 50, 50 + r, 210], fill=(196 - (50 - r), 172 - (50 - r), 134 - (50 - r)))
    A.put("nicchia", im)
    im = Image.new("RGBA", (90, 320), (158, 46, 34, 255))    # the red upright sign of the restaurant
    t = Image.new("RGBA", (320, 90), (0, 0, 0, 0))
    d = ImageDraw.Draw(t)
    d.text((14, 26), "RISTORANTE", font=kit.font(kit.INTER_B, 26), fill=(236, 196, 180), anchor="lm")
    d.text((90, 62), "CIRANA", font=kit.font(kit.SERIF, 44), fill=(244, 236, 226), anchor="lm")
    t = t.rotate(-90, expand=True)
    im.paste(t, (0, 0), t)
    A.put("cirana", im)
    im = Image.new("RGBA", (110, 110), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([22, 4, 88, 106], fill=(246, 244, 236), outline=(196, 160, 72), width=5)
    d.text((55, 56), "OVO", font=kit.font(kit.SERIF, 26), fill=(150, 112, 40), anchor="mm")
    A.put("ovo", im)
    T = lr.text
    T(A, "albergo", "ALBERGO", 300, 56, (244, 246, 238), 44, kit.SERIF, 3)
    T(A, "pestalazzi", "PESTALAZZI", 300, 56, (244, 246, 238), 42, kit.SERIF, 2)
    T(A, "tessla", "TESSLA", 300, 70, (224, 226, 228), 56, sp=10)
    T(A, "preziosetti", "PREZIOSETTI", 420, 34, (70, 66, 60), 26, kit.SERIF, 4)
    T(A, "credito", "Credito Svizzoso", 520, 66, (52, 56, 66), 54, kit.SERIF)


def textures():
    rng = np.random.default_rng(1898)
    return fc.files(rng), lr.atlas(rng, pictures)
