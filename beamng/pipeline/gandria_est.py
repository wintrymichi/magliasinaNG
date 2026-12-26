"""The lake front of Gandria by hand from free photos, the east part (2026-12-26): from the arched lane at the boat slip past the landing stage and
its two restaurants on white posts to the hotels at the end of the village. Coordinates from the viewer's left to the right (the viewer is
on the lake). Photos: docs/gandria_foto.md; names are parodies.
"""
import numpy as np
import shapely
from shapely.geometry import Polygon, box
import bellinzona_kit as bk
import case_kit as kit
import facciate as fc
import gandria_kit as gk
import lugano_riva as lr
from case_kit import PLASTER
from facciate import DEPTH, STONE, arch, rect
from gandria_kit import GREY, LIME, RUBBLE, WHITE, casa, creeper, even, flag, front, left, pergola, pipe, shade, terrace, washing
from lugano_riva import METAL
from morcote_kit import Row, lettering, roof_edge, rows

YELLOW, GOLD, SALMON, CHALK = (238, 214, 150), (230, 182, 88), (222, 164, 132), (240, 240, 234)
BRICK, STRIPE = (182, 112, 88), ((236, 226, 200), (222, 184, 158))
TW, TR, TL = "p_bianca", "p_rossa", "p_celeste"


def portone(f):
    """The low grey house over the dark gate of the lane; its eaves go up to the right."""
    L, G, T = f.L, f.G, f.z1
    f.wall(f.z0, T, (206, 198, 180), PLASTER, [(arch(left(f, 9.2), G, 2.6, 3.0), "t_ombra"), (rect(left(f, 2.6), G + 1.2, 1.0, 1.4), "f_scura"), *[(rect(left(f, m), T - 3.4, 0.95, 1.35), "f_media") for m in (2.6, 6.0, 9.6)]])
    for m in (2.6, 6.0, 9.6):
        f.shutters(rect(left(f, m), T - 3.4, 0.95, 1.35), "p_bruna", 0.48)
    # what stands between the level eaves line and the roof, which rises to the right
    f.plate(f.m, PLASTER, Polygon([(0, T), (L, T), (0, T + 2.2)]), DEPTH, kit.tint((206, 198, 180), kit.PLASTER_MEAN))
    pergola(f, 0.4, 6.4, G + 2.6, 2.0, seed=21)


def bianca_alta(f, z):
    creeper(f, 5.6, 9.0, f.z0 + 6, f.z0 + 9, seed=22, n=16)


def giallina(f, z):
    """The first of the yellow row: green shutters, a balcony on every floor."""
    f.iron_balcony(left(f, 3.0), f.G + 2.9, 2.0, 0.8, slab=CHALK)


def affreschi(f, z):
    """The grey house whose windows have painted white frames, volutes and little pediments."""
    L, T = f.L, f.z1
    H = (T - z) / 3.0
    for m in (1.75, 4.2):
        u = left(f, m)
        for k, w in ((0, 0.72), (1, 0.78), (2, 0.7)):
            a = z + H * k + H * 0.18
            b = a + H * 0.56
            p = box(u - w, a - 0.3, u + w, b + 0.28).difference(box(u - 0.52, a, u + 0.52, b))
            for s in (-1, 1):                                # the volutes beside the sill and the head
                for q in (a - 0.18, b + 0.1):
                    p = p.union(shapely.Point(u + s * (w + 0.02), q).buffer(0.17, quad_segs=3)).difference(box(u - 0.52, a, u + 0.52, b))
            f.relief(p, DEPTH - 0.01, DEPTH + 0.018, (232, 228, 214))
            if k == 1:
                f.d.box(STONE, u - 0.95, u + 0.95, DEPTH, DEPTH + 0.2, b + 0.3, b + 0.4, (210, 204, 190), 2.0)
                f.relief(Polygon([(u - 0.95, b + 0.4), (u + 0.95, b + 0.4), (u, b + 0.78)]), DEPTH, DEPTH + 0.12, (222, 216, 202))


def antico(f, z):
    """The restaurant with its terrace two storeys over the water on white posts, washing under it, the red and blue flag."""
    z1 = f.G + 5.55
    terrace(f, 0.1, f.L, z1, 3.0, foot=269.4, awning=(238, 236, 226), blind_z=2.7, sign=("s_antico", 3.6, 0.42), every=2.8)
    washing(f, 1.3, f.L - 0.9, f.G + 3.9, DEPTH + 1.0)
    flag(f, 1.2, z1 - 0.2, ((40, 84, 168), (206, 58, 44)), v=DEPTH + 3.05)
    f.iron_balcony(f.L / 2, f.G + 2.75, f.L * 0.62, 0.95, slab=CHALK)


def miralago(f, z):
    """White, green shutters, the name painted large under the roof; on the lake side the terrace of two levels."""
    lettering(f, "s_pigrolago", f.L * 0.5, z + (f.z1 - z) * 0.5 - 0.14, 5.6, 0.5)


def due_piani(f):
    """The two-storey terrace over the water: open below on stone piers, pergola and banner above."""
    L, d, m = f.L, f.d, f.m
    G = 272.6
    f.arcade = True
    m.box(STONE, 0, L, -4.2, 1.6, G - 0.25, G, (190, 182, 168), 2.0)
    for u in np.linspace(0.25, L - 0.25, 4):
        m.box(RUBBLE, u - 0.25, u + 0.25, 0.9, 1.5, 268.6, G - 0.25, GREY, 4.0)
        d.tube(LIME, [d.F.W(u, 1.3, G), d.F.W(u, 1.3, 275.9)], 0.12, WHITE, k=7)
    m.face(PLASTER, (0, -4.2, G), (L, -4.2, G), (L, -4.2, 276.0), (0, -4.2, 276.0), (0, 1, 0), kit.tint(CHALK, kit.PLASTER_MEAN))
    d.picture("mp_kit_atlas", L / 2, -4.2, G + 0.02, 4.6, 2.7, "+v", f.A, "sala", off=0.04)
    for v0, v1, z, blind in ((-4.2, 1.6, 276.1, (236, 236, 230)),):
        m.box(STONE, 0, L, v0, v1, z - 0.2, z, WHITE, 2.0)
        for k in range(6):
            f.sheet((L * k / 6, v1 - 0.05), (L * (k + 1) / 6, v1 - 0.05), z, z + 0.95, f.A.cells["ferro"])
            f.sheet((L * k / 6, v1 - 0.05), (L * (k + 1) / 6, v1 - 0.05), G, G + 0.95, f.A.cells["ferro"])
        for u in (0.05, L - 0.05):
            for q in range(4):
                for zz in (z, G):
                    f.sheet((u, v0 + (v1 - v0) * q / 4), (u, v0 + (v1 - v0) * (q + 1) / 4), zz, zz + 0.95, f.A.cells["ferro"])
        for u in np.linspace(0.1, L - 0.1, 5):               # the white frame of the roof, half covered
            d.tube(LIME, [d.F.W(u, v1 - 0.1, z), d.F.W(u, v1 - 0.1, z + 2.5), d.F.W(u, v0 + 0.1, z + 2.9)], 0.045, WHITE, k=5)
        d.tube(LIME, [d.F.W(0, v1 - 0.1, z + 2.5), d.F.W(L, v1 - 0.1, z + 2.5)], 0.045, WHITE, k=5)
        for i in range(6):
            a, b = L * i / 6, L * (i + 1) / 6
            q0, q1 = (v0 + 0.1, v0 + (v1 - v0) * (0.55 if i % 2 else 0.75))
            h = lambda v: z + 2.94 - (v - v0 - 0.1) / (v1 - v0 - 0.2) * 0.4
            d.face("mp_kit_tenda", (a, q0, h(q0)), (b, q0, h(q0)), (b, q1, h(q1)), (a, q1, h(q1)), (0, 0.1, 1), blind if i % 2 else (150, 206, 214))
    f.sign("s_terrazza", L * 0.74, 276.2, 3.0, 1.0, 1.62, "mp_kit_atlas")
    for i, c in enumerate(((204, 40, 44), (46, 84, 170))):
        a = L * 0.45 - i * L * 0.2
        d.face("mp_kit_tenda", (a - L * 0.2, 1.64, 276.0), (a, 1.64, 276.0), (a, 1.64, 276.75), (a - L * 0.2, 1.64, 276.75), (0, 1, 0), c)
    f.flowers(L * 0.5, G + 0.5, L * 0.9, 1.62, 0.5)


def mattone(f):
    """The brick-red annexe: one arched red shutter, plants on its roof."""
    L, G, T = f.L, f.G, f.z1
    h = arch(L / 2, G + 3.2, 1.5, 2.6)
    f.wall(f.z0, T, BRICK, PLASTER, [(h, "chiusa_rossa"), (rect(L / 2, G, 1.6, 2.4), "t_ombra")])
    f.surround(h, (224, 190, 160), 0.14, 0.05, sill=0.1)
    f.d.box(STONE, -0.05, L + 0.05, -0.4, DEPTH + 0.15, T - 0.02, T + 0.12, (214, 196, 170), 2.0)
    rng = np.random.default_rng(31)
    for u in np.arange(0.2, L, 0.55):
        f.d.blob(STONE, f.d.F.W(u, 0.1, T + 0.4), (0.4, 0.4, 0.42), shade((86, 118, 60), rng.uniform(0.8, 1.15)), rng, k=6)


def strisce(f, z):
    """Painted stripes, cream and salmon, between the windows."""
    L, T = f.L, f.z1
    H = (T - z) / 3
    cut = [box(left(f, a) - 1.2, z + H * k + 0.35, left(f, a) + 1.2, z + H * k + H * 0.86) for k in range(3) for a in even(L, 4)]
    for s in np.arange(f.G + 0.7, T - 0.7, 0.8):
        f.relief(box(0.02, s, L - 0.02, s + 0.4).difference(shapely.unary_union(cut)), DEPTH - 0.01, DEPTH + 0.012, STRIPE[1])


def aperta(f):
    """No house stands here any more: an open terrace on white posts, its blind and its geraniums."""
    f.arcade = True
    L, z = f.L, 274.9
    f.m.box(STONE, 0, L, -5.4, 0.3, z - 0.22, z, WHITE, 2.0)
    for u in np.linspace(0.2, L - 0.2, 3):
        for v in (0.1, -2.5, -5.1):
            f.d.tube(LIME, [f.d.F.W(u, v, 268.8), f.d.F.W(u, v, z - 0.2)], 0.11, WHITE, k=7)
            f.d.tube(METAL, [f.d.F.W(u, v, z), f.d.F.W(u, v, z + 2.45 - v * 0.08)], 0.035, WHITE, k=5)
    for a, b, v0, v1 in ((0.05, L - 0.05, 0.25, 0.25), (0.05, 0.05, -5.35, 0.25), (L - 0.05, L - 0.05, -5.35, 0.25)):
        n = 5
        for i in range(n):
            f.sheet((a + (b - a) * i / n, v0 + (v1 - v0) * i / n), (a + (b - a) * (i + 1) / n, v0 + (v1 - v0) * (i + 1) / n), z, z + 0.95, f.A.cells["ferro"])
    f.flowers(L / 2, z + 0.5, L - 0.2, 0.33, 0.55)
    f.d.face("mp_kit_tenda", (-0.2, -5.5, z + 2.92), (L + 0.2, -5.5, z + 2.92), (L + 0.2, 0.6, z + 2.42), (-0.2, 0.6, z + 2.42), (0, 0.1, 1), (238, 236, 226))
    f.d.face("mp_kit_tenda", (-0.2, 0.6, z + 2.14), (L + 0.2, 0.6, z + 2.14), (L + 0.2, 0.6, z + 2.42), (-0.2, 0.6, z + 2.42), (0, 1, 0), (238, 236, 226))


def terrazzo(f, z):
    """A roof terrace on a low house: railing, a white blind over half of it."""
    L, T = f.L, f.z1
    f.d.box(STONE, -0.05, L + 0.05, -0.3, DEPTH + 0.15, T - 0.02, T + 0.12, CHALK, 2.0)
    n = max(3, int(L / 1.2))
    for i in range(n):
        f.sheet((L * i / n, DEPTH + 0.05), (L * (i + 1) / n, DEPTH + 0.05), T + 0.1, T + 1.05, f.A.cells["ferro"])
    f.flowers(L / 2, T + 0.55, L * 0.7, DEPTH + 0.1, 0.5)


def arancio(f, z):
    terrazzo(f, z)
    f.awning(f.L * 0.6, f.z1 + 2.5, f.L * 0.5, 3.0, (240, 238, 230), 0.4, v=-2.7)


def bellavista(f, z):
    """The salmon hotel with its name between the windows and the glazed veranda over the lake."""
    lettering(f, "s_bruttavista", f.L * 0.5, z + (f.z1 - z) * 0.625, 5.4, 0.45)
    terrace(f, 0.0, f.L, 275.95, 2.6, foot=268.8, awning=(232, 226, 208), blind_z=2.6, sign=("s_hotel", 2.6, 0.4))
    for i in range(6):                                       # the panes over the railing
        a, b = f.L * i / 6, f.L * (i + 1) / 6
        f.d.box(METAL, a - 0.03, a + 0.03, DEPTH + 2.5, DEPTH + 2.56, 275.95, 278.1, WHITE)
        f.d.picture("mp_kit_atlas", (a + b) / 2, DEPTH + 2.5, 276.95, b - a - 0.06, 1.1, "+v", f.A, "vetro", off=0.0)


G3 = lambda L, n, s, cell="f_scura", **k: tuple(Row(even(L, n), 1.0, 0.95, 0.54, 0.17, cell=cell, frame=0.0, shut=s, **k) for _ in range(3))
FACADES = (
    casa("Portone", (10361.28, 1707.16), (10369.64, 1716.63), 281.8, portone),
    casa("PersianeBlu", (10369.34, 1716.92), (10374.36, 1722.05), 284.2, front((198, 192, 176), (Row(even(7.2, 2), 1.0, 1.0, 0.54, 0.16, cell="f_bianca", shut=TL), Row(even(7.2, 2), 1.0, 1.0, 0.54, 0.16, cell="f_bianca", shut=TL), Row(even(7.2, 2), 0.9, 1.0, 0.5, 0.18, cell="f_bianca", shut=TL)),
                                                                                        3.2, ((1.8, 1.0, 2.2, "porta_legno"), (5.2, 1.6, 2.2, "t_ombra", 0.0, "arch")), damp=0.85)),
    casa("BiancaAlta", (10368.69, 1728.44), (10377.57, 1733.46), 290.8, front(CHALK, (Row(even(10.2, 3), 1.0, 1.0, 0.54, 0.16, cell="f_bianca", frame=0.0, shut=TL), Row(even(10.2, 3), 1.0, 1.0, 0.54, 0.16, cell="f_bianca", frame=0.0, shut=TL), Row(even(10.2, 3), 1.0, 1.0, 0.54, 0.16, cell="f_scura", frame=0.0, shut="p_marrone"),
                                                                                                 Row(even(10.2, 3), 1.0, 1.0, 0.54, 0.16, cell="f_scura", frame=0.0, shut="p_marrone")), 4.0, (), damp=0.9, more=bianca_alta)),
    casa("Giallina", (10380.52, 1728.78), (10384.26, 1730.4), 285.1, front((242, 226, 168), (Row((2.9,), 1.0, 1.0, 0.72, 0.03, cell="chiusa_verde", frame=0.0, iron=(0,), bw=1.7), Row((2.9,), 1.0, 1.0, 0.72, 0.03, cell="chiusa_verde", frame=0.0, iron=(0,), bw=1.7), Row((2.9,), 0.95, 0.95, 0.6, 0.12, cell="chiusa_verde", frame=0.0)),
                                                                                    2.9, ((2.9, 0.7, 1.2, "f_grata", 0.8),), more=giallina)),
    casa("Gialla", (10384.26, 1730.42), (10388.41, 1732.13), 285.0, front(GOLD, (Row((2.4,), 1.0, 1.0, 0.72, 0.03, cell="f_scura", frame=0.0, shut="p_marrone", iron=(0,), bw=2.8), Row((2.4,), 1.0, 1.0, 0.72, 0.03, cell="chiusa_marrone", frame=0.0, iron=(0,), bw=2.8), Row((2.4,), 0.95, 0.95, 0.66, 0.06, cell="f_scura", frame=0.0, iron=(0,), bw=2.4)),
                                                                           2.9, ((1.0, 0.9, 2.1, "porta"), (3.6, 0.8, 1.1, "f_grata", 1.0)), damp=0.88, pipes=(4.45,))),
    casa("Affreschi", (10388.41, 1732.13), (10393.73, 1734.32), 285.0, front((194, 186, 170), (Row((1.75, 4.2), 1.0, 0.95, 0.54, 0.2, cell="f_scura", frame=0.0), Row((1.75, 4.2), 1.0, 0.95, 0.54, 0.2, cell="f_rossa", frame=0.0, shut="p_marrone"), Row((1.75, 4.2), 1.0, 0.95, 0.54, 0.2, cell="f_rossa", frame=0.0)),
                                                                             2.9, ((1.5, 1.2, 2.1, "porta_legno"), (4.3, 1.0, 0.7, "f_grata", 1.7)), damp=0.86, more=affreschi)),
    casa("AnticoA", (10394.28, 1733.16), (10396.54, 1734.06), 284.6, front(GOLD, (Row((1.2,), 1.0, 0.8, 0.6, 0.12, cell="f_bianca", frame=0.05, iron=(0,), bw=1.1),) * 3, 2.9, (), damp=0)),
    casa("AnticoB", (10396.55, 1734.06), (10402.1, 1737.33), 284.6, front(GOLD, (Row((1.3, 4.6), 1.0, 0.9, 0.68, 0.05, cell="f_bianca", frame=0.05), Row((1.3, 3.2, 5.2), 1.0, 1.2, 0.7, 0.05, cell="f_scura", frame=0.0), Row((1.2, 4.6), 1.0, 0.85, 0.62, 0.12, cell="f_bianca", frame=0.05, iron=(0, 1), bw=1.1)),
                                                                          2.9, ((1.6, 0.9, 1.9, "f_grata", 0.3), (4.6, 1.0, 2.2, "porta_legno")), damp=0.86, more=antico)),
    casa("Miralago", (10401.3, 1738.5), (10409.31, 1743.74), 284.3, front(CHALK, (Row((1.6, 4.0, 7.6), 1.0, 1.0, 0.5, 0.18, cell="f_media", frame=0.0, shut="p_verde"), Row((1.8, 7.4), 1.15, 1.05, 0.5, 0.34, cell="f_media", frame=0.0, shut="p_verde")), 5.2, ((2.0, 1.4, 2.4, "vetrata"), (5.4, 2.4, 2.4, "sala")), damp=0, more=miralago)),
    casa("DuePiani", (10406.99, 1737.29), (10412.37, 1741.41), 276.9, due_piani, back=5.6),
    casa("Mattone", (10409.73, 1744.88), (10413.08, 1747.41), 279.8, mattone),
    casa("Strisce", (10405.77, 1750.06), (10412.69, 1756.58), 287.7, front(STRIPE[0], tuple(Row(even(9.5, 4), 1.0, 0.9, 0.5, 0.2, cell="f_scura", frame=0.12, hat="tri" if k == 1 else None, shut=TR) for k in range(3)), 5.6, ((2.4, 1.0, 2.2, "porta_legno"), (6.6, 1.0, 1.4, "f_grata", 1.0)), damp=0, more=strisce)),
    casa("Salmone", (10413.5, 1756.84), (10418.5, 1760.09), 287.7, front(SALMON, (Row(even(6.0, 2), 1.0, 0.95, 0.54, 0.17, cell="f_scura", frame=0.0, shut="p_bruna"), Row(even(6.0, 2), 1.0, 0.95, 0.62, 0.08, cell="f_scura", frame=0.0, shut="p_bruna", run=(0.4, 5.6), flowers=True), Row(even(6.0, 2), 1.0, 0.95, 0.54, 0.17, cell="f_scura", frame=0.0, shut="p_bruna"),
                                                                                  Row(even(6.0, 2), 0.9, 0.95, 0.5, 0.2, cell="f_scura", frame=0.0, shut="p_bruna")), 3.4, ((1.5, 1.0, 2.2, "porta_legno"), (4.4, 1.6, 2.0, "vetrata")))),
    casa("Aperta", (10420.6, 1748.3), (10425.9, 1751.4), 274.9, aperta, back=6.0),
    casa("BiancaRossa", (10418.22, 1760.54), (10437.27, 1768.26), 287.5, front(
        (238, 234, 222), (Row((1.1, 4.0, 7.2, 10.4, 13.5, 16.0, 19.0), 1.0, 0.9, 0.5, 0.18, cell="f_bianca", frame=0.0, shut="p_vino"), Row((1.1, 4.0, 7.2, 10.4, 13.5, 16.0, 19.0), 1.0, 0.9, 0.62, 0.08, cell="f_bianca", frame=0.0, shut="p_vino", run=(6.0, 14.6)),
                          Row((1.1, 4.0, 7.2, 10.4, 13.5, 16.0, 19.0), 1.0, 0.9, 0.62, 0.08, cell="f_bianca", frame=0.0, shut="p_vino", run=(6.0, 14.6), flowers=True), Row((1.1, 4.0, 7.2, 10.4, 13.5, 16.0, 19.0), 0.95, 0.9, 0.5, 0.2, cell="f_bianca", frame=0.0, shut="p_vino")),
        3.6, ((2.0, 1.1, 2.2, "porta"), (6.0, 2.0, 2.4, "t_ombra", 0.0, "arch"), (10.0, 1.1, 1.3, "f_grata", 1.0)), damp=0.88, pipes=(9.0, 20.3))),
    casa("Arancio", (10431.54, 1760.71), (10446.58, 1767.15), 278.9, front((204, 126, 74), (Row(even(16.4, 5), 1.0, 1.0, 0.52, 0.17, cell="f_media", shut="p_verde"),), 3.4, ((2.2, 1.6, 2.2, "t_ombra", 0.0, "arch"), (6.4, 1.0, 1.2, "f_grata", 1.1), (9.8, 1.0, 1.2, "f_grata", 1.1), (13.6, 1.2, 2.2, "porta_legno")),
                                                                               low=(188, 180, 166), damp=0.84, eave=0, more=arancio)),
    casa("VerdiA", (10437.23, 1768.36), (10444.08, 1771.35), 288.7, front(CHALK, G3(7.5, 3, "p_verde", run=(0.4, 7.0)), 7.4, (), damp=0, pipes=(7.3,))),
    casa("VerdiB", (10445.26, 1769.37), (10449.74, 1772.1), 288.2, front((236, 230, 214), G3(5.2, 2, "p_verde", run=(0.3, 4.9)), 7.2, ((2.6, 1.8, 2.3, "t_ombra", 0.0, "arch"),), damp=0.88)),
    casa("Crema", (10450.18, 1771.45), (10458.26, 1775.85), 285.2, front((234, 218, 176), (Row(even(9.2, 3), 1.0, 0.95, 0.54, 0.16, cell="f_media", shut="p_verde"), Row(even(9.2, 3), 1.0, 0.95, 0.62, 0.08, cell="f_media", shut="p_verde", iron=(1,), bw=2.2, flowers=True), Row(even(9.2, 3), 0.95, 0.95, 0.5, 0.18, cell="f_media", shut="p_verde")),
                                                                            3.4, ((1.6, 1.1, 2.2, "porta_blu"), (5.2, 2.2, 2.5, "t_ombra", 0.0, "arch")), damp=0.86, pipes=(9.0,))),
    casa("BiancaBalconi", (10459.03, 1774.49), (10463.05, 1776.9), 284.7, front(CHALK, G3(4.7, 1, None, cell="f_bianca", run=(0.3, 4.4)), 4.2, (), damp=0)),
    casa("BiancaBassa", (10460.11, 1772.49), (10464.29, 1774.72), 279.3, front(CHALK, (Row(even(4.7, 2), 1.0, 1.1, 0.5, 0.18, cell="f_bianca", frame=0.0, shut="p_grigia"), Row(even(4.7, 2), 1.0, 1.1, 0.5, 0.2, cell="f_bianca", frame=0.0, shut="p_grigia")), 2.0, (), damp=0.9, eave=0, more=terrazzo)),
    casa("Bellavista", (10467.19, 1776.44), (10474.07, 1780.5), 286.0, front(SALMON, (Row(even(8.0, 3), 1.0, 1.0, 0.6, 0.1, cell="f_scura", shut="p_bruna"), Row(even(8.0, 3), 1.0, 1.0, 0.5, 0.16, cell="f_scura", shut="p_bruna"), Row(even(8.0, 3), 1.0, 1.0, 0.5, 0.2, cell="f_scura", shut="p_bruna")), 4.6, ((1.6, 1.8, 2.3, "vetrata"), (5.4, 1.8, 2.3, "vetrata")), damp=0.9, more=bellavista)),
    casa("CremaEst", (10474.54, 1779.79), (10478.16, 1781.78), 285.3, front((238, 224, 186), G3(4.1, 2, "p_verde"), 5.0, (), damp=0.9)),
    casa("RosaA", (10486.83, 1789.31), (10496.82, 1798.23), 283.2, front((230, 176, 162), (Row(even(13.4, 5), 1.0, 1.0, 0.52, 0.17, cell="f_media", shut="p_grigia"), Row(even(13.4, 5), 1.0, 1.0, 0.52, 0.18, cell="f_media", shut="p_grigia")), 3.8, ((3.0, 1.6, 2.4, "vetrata", 0.0, "arch"), (6.7, 1.6, 2.4, "vetrata", 0.0, "arch"), (10.4, 1.6, 2.4, "vetrata", 0.0, "arch")), low=(214, 206, 192), damp=0, eave=0.9)),
    casa("RosaB", (10496.34, 1798.77), (10505.61, 1807.05), 283.2, front((230, 176, 162), (Row(even(12.4, 4), 1.0, 1.0, 0.52, 0.17, cell="f_media", shut="p_grigia"), Row(even(12.4, 4), 1.0, 1.0, 0.52, 0.18, cell="f_media", shut="p_grigia")), 3.8, ((3.0, 1.6, 2.4, "vetrata", 0.0, "arch"), (9.4, 1.6, 2.4, "vetrata", 0.0, "arch")), low=(214, 206, 192), damp=0, eave=0.9)),
)

BUILDINGS = (*FACADES, gk.gone("ViaAperta", [(10417.6, 1746.8), (10424.8, 1751.4), (10420.0, 1758.9), (10413.4, 1754.7), (10415.6, 1751.2), (10414.8, 1750.7)], 281.0),
             gk.gone("ViaDuePiani", [(10407.0, 1737.1), (10412.6, 1741.4), (10409.9, 1745.0), (10404.4, 1740.8)], 277.2))


def pictures(A, rng):
    from PIL import Image
    A.put("t_ombra", Image.new("RGBA", (40, 60), (38, 34, 32, 255)))
    for k, c in (("chiusa_verde", "p_verde"), ("chiusa_marrone", "p_marrone"), ("chiusa_rossa", "p_rossa")):
        A.put(k, fc.louvre(90, 190, gk.COLOURS.get(c) or gk.mk.SHUTTERS[c]))
    A.put("vetro", kit.glass(120, 90, rng, base=(120, 146, 156), sky=90).convert("RGBA"))
    navy = (44, 58, 74)
    lr.text(A, "s_pigrolago", "RISTORANTE PIGROLAGO", 560, 50, navy, 44, kit.SERIF, sp=3)
    lr.text(A, "s_terrazza", "TERRAZZA PIGROLAGO", 300, 100, navy, 40, kit.SERIF, bg=(242, 240, 232, 255))
    lr.text(A, "s_antico", "RISTORANTE ANTICHISSIMO", 360, 42, (236, 232, 214), 30, kit.SERIF, bg=(70, 104, 84, 255))
    lr.text(A, "s_bruttavista", "HOTEL BRUTTAVISTA", 540, 45, (246, 240, 226), 42, kit.SERIF, sp=3)
    lr.text(A, "s_hotel", "BAR BRUTTAVISTA", 260, 40, (246, 240, 226), 30, kit.SERIF, bg=(150, 62, 48, 255))


def est_step(root, report=None):
    return bk.step("gandria_est", BUILDINGS, gk.textures(1913, pictures), root, report, origin_z=272.0, near=60.0, mats=gk.materials)
