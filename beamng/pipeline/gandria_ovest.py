"""The lake front of Gandria by hand from free photos, the west part (2026-12-26): from the long ochre house to the tall yellow one beside the
boat slip. Coordinates from the viewer's left to the right (the viewer is on the lake). Photos: docs/gandria_foto.md; names are parodies.
"""
import numpy as np
from shapely.geometry import box
import bellinzona_kit as bk
import gandria_kit as gk
import lugano_riva as lr
from case_kit import PLASTER
from facciate import DEPTH, STONE, arch, rect
from gandria_kit import GREY, LIME, RUBBLE, WHITE, casa, creeper, even, front, ground, left, loggia, pergola, pipe, terrace, wood_balcony
from morcote_kit import Row, roof_edge, rows

OCHRE, BEIGE, CREAM = (222, 194, 140), (204, 194, 174), (232, 220, 188)
AXES17 = (3.6, 5.8, 8.0, 10.1, 12.1, 14.0, 16.1, 18.1, 20.1, 23.2, 25.4)


def lunga(f, z):
    """The long house: the arches of its boat rooms, plaster fallen off at the foot."""
    creeper(f, 0.2, 3.0, f.G - 0.4, f.G + 3.4, seed=4)
    f.band(z + 3.62, 0.1, 0.03, (206, 178, 126))


def dogana(f, z):
    """Beige house under a wide roof: a gallery below the eaves, a wooden balcony, the cream storey at the water."""
    loggia(f, 0.5, f.L - 0.4, f.z1 - 2.55, 1.95, rail="ferro")
    f.flowers(left(f, 4.2), f.z1 - 2.2, 5.6, DEPTH + 0.26, 0.45)
    wood_balcony(f, 4.7, z + 2.55, 2.6, col=(136, 92, 58), flowers=True)
    pergola(f, 0.6, f.L - 0.6, f.G + 2.75, 2.2, seed=5, thick=0.7)


def rosa_azzurra(f):
    """Two narrow houses with one flat roof: pink on the left, blue-white on the right; a railing on top, a vine before the door."""
    L, G, T = f.L, f.G, f.z1
    m = L * 0.5
    for col, u0, u1, shut, cell in (((222, 172, 160), L - m, L, "p_viola", "f_media"), ((214, 224, 226), 0.0, L - m, "p_grigia", "f_bianca")):
        c = L - (u0 + u1) / 2
        z = G + 3.0
        f.wall(f.z0, z, col, PLASTER, [(rect(left(f, c), G, 1.0, 2.3), "porta_blu" if u0 == 0 else "porta")], u0=u0, u1=u1)
        rows(f, z, T, col, WHITE, (Row((c - 1.1, c + 1.1), 1.0, 0.9, 0.5, 0.18, cell=cell, frame=0.1, shut=shut), Row((c - 1.1, c + 1.1), 1.0, 0.9, 0.5, 0.18, cell=cell, frame=0.1, shut=shut)), u0=u0, u1=u1)
    f.d.box(STONE, -0.05, L + 0.05, -0.2, DEPTH + 0.12, T - 0.02, T + 0.14, (206, 200, 188), 2.0)
    for i in range(8):
        f.sheet((L * i / 8, DEPTH), (L * (i + 1) / 8, DEPTH), T + 0.14, T + 1.1, f.A.cells["ferro"])
    pipe(f, m)
    pergola(f, 0.4, L - 0.5, G + 2.7, 2.6, seed=8)


def balconi(f, z):
    """Four storeys of long balconies with washing and geraniums; a green blind on the right."""
    L = f.L
    H = (f.z1 - z) / 3
    f.awning(left(f, L * 0.9), z + H * 0.98, 3.4, 1.5, (30, 120, 92), 0.55)
    gk.washing(f, L * 0.36, L * 0.52, z + H * 2 + 0.9, DEPTH + 0.95)
    creeper(f, L * 0.55, L * 0.8, f.G - 0.5, f.G + 2.6, seed=9)


def grigia_verde(f, z):
    """The big grey-white house: three arched windows in the middle of the top row, a vine over the two blue doors."""
    L = f.L
    pergola(f, 0.3, 0.52 * L, f.G + 2.35, 0.9, posts=False, seed=11)
    f.iron_balcony(left(f, 0.52 * L), f.z1 - 2.02, 1.5, 0.35, slab=(200, 196, 186))


def fiorito(f):
    """The stone restaurant with the covered terrace full of geraniums."""
    L, G, T = f.L, f.G, f.z1
    z = T - 3.3
    f.wall(f.z0, z, GREY, RUBBLE, [(rect(left(f, L * 0.18), z - 2.6, 0.9, 1.6), "f_blu2"), (rect(left(f, L * 0.8), z - 2.6, 0.9, 1.6), "f_scura")], tile=4.0)
    f.wall(z, T, GREY, RUBBLE, [(rect(L / 2, z, L * 0.86, 2.7), "ombra")], tile=4.0)
    terrace(f, 0.1, L - 0.1, z, 1.7, posts=False, awning=(226, 228, 222), blind_z=2.6, slab=0.35, col=(120, 112, 98))
    for s in (0.1, 0.5, 0.9):                                # the struts of the terrace
        u, W = L * s, f.d.F.W
        f.d.tube(LIME, [W(u, DEPTH, z - 1.5), W(u, DEPTH + 1.5, z - 0.35)], 0.09, (104, 84, 64), k=5)
    creeper(f, 0.2, L * 0.7, G, G + 5.0, seed=12, n=60)
    roof_edge(f, 0.9)


def archetti(f):
    """The yellow double gallery on its arches, over the stone arch of the lane."""
    L, T = f.L, f.z1
    Y = (216, 164, 70)
    f.wall(f.z0, T - 6.0, GREY, RUBBLE, [(arch(L * 0.72, f.G + 3.2, 1.3, 2.6), "t_ombra"), (arch(L * 0.24, f.G + 3.3, 0.9, 2.2), "f_scura")], tile=4.0)
    for k, z in enumerate((T - 6.0, T - 3.0)):
        hs = [arch(L * (i + 0.5) / 3, z + 0.1, L / 3 - 0.3, 2.45) for i in range(3)]
        f.wall(z, z + 3.0, Y, PLASTER, [(h, "ombra_gialla") for h in hs])
        for i in range(3):
            f.sheet((L * i / 3, DEPTH + 0.04), (L * (i + 1) / 3, DEPTH + 0.04), z + 0.1, z + 1.0, f.A.cells["ferro"])
        f.band(z - 0.06, 0.14, 0.06, (236, 190, 90))
    roof_edge(f, 0.6)


def rimessa(f):
    """The stone boathouse, open to the lake, its boat inside."""
    L, G, T = f.L, 270.6, f.z1
    f.wall(f.z0, T, GREY, RUBBLE, [(rect(L / 2, 269.0, L * 0.56, 3.4), "t_ombra")], tile=4.0)
    f.d.box(LIME, L * 0.18, L * 0.82, DEPTH - 0.05, DEPTH + 0.1, 272.4, 272.7, (112, 84, 60), 2.0)
    for i in range(3):
        f.sheet((L * (0.2 + 0.2 * i), DEPTH + 0.05), (L * (0.4 + 0.2 * i), DEPTH + 0.05), 272.7, 273.5, f.A.cells["ferro"])
    roof_edge(f, 0.5)


YELLOW = (236, 218, 164)


def tall(ax):
    """The rows of the tall yellow house, lowest first."""
    return (Row(ax, 0.95, 0.85, 0.36, 0.3, cell="f_scura", frame=0.0, shut=None, sill=0.0), Row(ax, 1.05, 0.95, 0.52, 0.22, cell="chiusa_bruna", frame=0.0), Row(ax, 1.05, 0.95, 0.54, 0.2, cell=("chiusa_bruna", "f_scura"), frame=0.0, shut="p_bruna"),
            Row(ax, 1.0, 0.65, 0.4, 0.28, cell="f_bianca", frame=0.08))


def fiori(f):
    """Cream on the left with the box of geraniums, bare stones on the right with the arch of the lane."""
    L, G, T = f.L, f.G, f.z1
    m = L - 6.3                                              # the seam, from the right end
    Z = G + 4.2
    f.wall(f.z0, Z, (222, 194, 160), PLASTER, [(rect(left(f, 1.2), G, 0.9, 2.0), "porta"), (arch(left(f, 4.6), G + 1.5, 0.9, 1.9), "f_scura")], u0=m)
    rows(f, Z, T, (240, 222, 172), CREAM, (Row((1.8, 4.6), 1.0, 1.0, 0.56, 0.14, cell="f_scura", frame=0.0, shut="p_bruna", iron=(1,), bw=2.8, flowers=True), Row((1.8, 4.6), 1.0, 1.0, 0.56, 0.16, cell="f_scura", frame=0.0, shut="p_bruna", iron=(1,), bw=1.5)), u0=m)
    f.awning(left(f, 4.6), T - 3.5, 2.6, 0.8, (236, 196, 110), 0.3)
    H = [(arch(m / 2, G, 2.7, 3.3), "t_ombra"), (rect(m * 0.6, T - 5.8, 1.2, 2.1), "f_scura"), (rect(m * 0.6, T - 2.2, 1.2, 1.4), "f_scura")]
    f.wall(f.z0, T, GREY, RUBBLE, H, u1=m, tile=4.0)
    f.shutters(H[1][0], "p_bruna", 0.55)
    f.iron_balcony(m * 0.6, T - 5.84, 1.7, 0.5, slab=(170, 164, 154))
    creeper(f, 6.6, L - 0.2, G + 0.4, G + 2.4, seed=14, n=30)
    roof_edge(f, 0.8)


S = "p_bruna"
FACADES = (
    casa("Lunga", (10229.63, 1653.86), (10255.0, 1662.97), 286.6, front(
        OCHRE, (Row((14.6, 17.6, 23.0), 1.1, 0.75, 0.38, 0.3, cell="f_scura", frame=0.0, shut="p_ocra"), Row(AXES17, 1.05, 0.8, 0.5, 0.22, cell="chiusa_ocra", frame=0.0), Row(AXES17, 1.0, 0.85, 0.52, 0.2, cell=("f_scura", "chiusa_ocra", "f_scura"), frame=0.0, shut="p_ocra")),
        4.0, ((4.0, 2.0, 2.6, "t_ombra", 0.6, "arch"), (10.0, 3.2, 3.5, "t_ombra", 0.0, "arch"), (16.2, 2.4, 2.4, "t_ombra", 0.0, "arch"), (25.9, 1.3, 3.0, "porta_legno", 0.4, "arch")), trim=CREAM, damp=0.84, eave=0.95, pipes=(21.7,), more=lunga)),
    casa("Torretta", (10255.01, 1662.95), (10265.97, 1666.44), 289.3, front((226, 206, 146), (Row(even(11.5, 4), 1.0, 0.95, 0.42, 0.25, cell="f_scura", shut=S),), damp=0, eave=0.8), z0=284.9, G=285.0),
    casa("Dogana", (10258.04, 1656.82), (10266.99, 1659.74), 284.7, front(
        BEIGE, (Row((1.7, 4.7, 7.7), 1.0, 1.0, 0.6, 0.12, cell="f_scura", shut=S), Row((1.7, 4.7, 7.7), 1.0, 1.0, 0.56, 0.16, cell="f_scura", shut=S), Row((), 0.95)),
        3.4, ((1.6, 1.0, 2.2, "porta_legno"), (4.4, 2.2, 1.6, "f_grata", 0.8), (7.4, 1.0, 2.2, "f_legno")), low=CREAM, eave=1.1, pipes=(9.1,), more=dogana)),
    casa("RosaAzzurra", (10266.98, 1659.78), (10276.3, 1663.68), 282.0, rosa_azzurra),
    casa("PorteAzzurre", (10276.03, 1664.25), (10284.05, 1668.13), 283.3, front(
        (240, 242, 240), (Row((1.6, 4.4, 7.2), 1.0, 1.0, 0.62, 0.1, cell="f_bianca", frame=0.0, shut="p_celeste", run=(0.5, 8.3)), Row((1.6, 4.4, 7.2), 1.0, 0.95, 0.48, 0.22, cell="f_bianca", frame=0.0, shut="p_celeste")),
        3.7, ((1.6, 1.0, 2.3, "porta_blu"), (4.4, 1.0, 2.3, "porta_blu"), (7.2, 1.0, 2.3, "porta_blu")), damp=0.9, pipes=(8.6,))),
    casa("Balconi", (10281.19, 1673.95), (10299.74, 1683.02), 286.6, front(
        (206, 200, 178), (Row(even(20.6, 6), 1.0, 1.0, 0.64, 0.08, shut="p_verde", run=(5.2, 15.4)), Row(even(20.6, 6), 1.0, 1.0, 0.64, 0.08, shut="p_verde", run=(5.2, 15.4), flowers=True), Row(even(20.6, 6), 0.95, 1.0, 0.6, 0.08, shut="p_verde", run=(5.2, 11.6), flowers=True)),
        3.6, ((2.4, 1.1, 2.3, "porta_legno"), (7.0, 2.2, 2.6, "t_ombra", 0.0, "arch"), (11.6, 1.0, 1.4, "f_grata", 1.0), (16.6, 1.1, 2.3, "porta_blu")), damp=0.86, eave=1.0, pipes=(0.4, 15.9), more=balconi), ends=(0.0, 0.3)),
    casa("GrigiaVerde", (10301.63, 1678.68), (10319.87, 1685.56), 285.2, front(
        (216, 212, 196), (Row((3.5, 7.8, 12.1, 16.8), 1.05, 0.95, 0.46, 0.26, cell=("chiusa_acqua",), frame=0.0), Row((1.2, 3.5, 7.8, 12.1, 16.8), 1.05, 0.95, 0.46, 0.26, cell="f_bianca", frame=0.0, shut="p_acqua"),
                          Row((1.2, 3.5, 16.8), 0.55, 0.75, 0.74, 0.1, cell="f_bianca", frame=0.05), Row((), 0.3)),
        3.3, ((1.6, 0.6, 0.8, "f_scura", 1.2), (5.9, 1.4, 2.2, "porta_blu"), (12.1, 1.3, 2.2, "porta_blu", 0.0, "arch"), (14.4, 0.7, 0.9, "f_legno", 1.1), (16.8, 0.8, 1.2, "f_legno", 0.8)), damp=0.88, eave=0.55, pipes=(2.4, 18.4), more=lambda f, z: tre_archi(f, z))),
    casa("Fiorito", (10320.44, 1694.09), (10326.88, 1699.76), 286.2, fiorito),
    casa("Archetti", (10324.91, 1701.5), (10329.05, 1704.71), 287.9, archetti),
    casa("Rimessa", (10330.08, 1689.14), (10334.52, 1692.04), 274.8, rimessa),
    casa("AltaA", (10330.77, 1700.82), (10337.41, 1704.4), 288.1, front(YELLOW, tall((2.4, 5.6)), 3.6, (), damp=0.84, eave=0.85), ends=(0.3, 0.0)),
    casa("AltaB", (10337.41, 1704.4), (10343.86, 1707.04), 288.1, front(YELLOW, tall((2.1, 5.15)), 3.6, ((5.2, 1.0, 1.9, "porta_legno", 0.6),), damp=0.84, eave=0.85, pipes=(0.0,))),
    casa("Fiori", (10343.86, 1707.05), (10355.2, 1710.94), 285.6, fiori),
)


def tre_archi(f, z):
    """The three arched windows in the middle of the top row."""
    grigia_verde(f, z)
    for m in (7.8, 10.2, 12.4):
        h = arch(left(f, m), f.z1 - 2.05, 1.5 if m == 10.2 else 0.95, 1.55 if m == 10.2 else 1.45)
        f.relief(h, DEPTH - 0.01, DEPTH + 0.03, (228, 224, 212))
        i = h.buffer(-0.1)
        a, b, c, e = i.bounds
        f.d.picture("mp_kit_cut", (a + c) / 2, DEPTH + 0.04, b, c - a, e - b, "+v", f.A, "f_tonda", off=0.01)


def _before(c, a, b, v0, v1):
    return [tuple(c.F.W(u, v, 0)[:2]) for u, v in ((a, v0), (b, v0), (b, v1), (a, v1))]


# the closed boxes the survey makes of the boat sheds and of the stairs before the long house (gandria_riva builds the sheds)
BUILDINGS = (*FACADES, gk.gone("Tettoie", _before(FACADES[0], -0.2, 27.2, 0.62, 9.0), 286.2))


def pictures(A, rng):
    from PIL import Image, ImageDraw
    import facciate as fc
    A.put("t_ombra", Image.new("RGBA", (40, 60), (38, 34, 32, 255)))
    y = Image.new("RGBA", (120, 220), (150, 98, 26, 255))
    d = ImageDraw.Draw(y)
    d.rectangle([0, 0, 120, 60], fill=(110, 70, 22, 255))
    d.rectangle([38, 70, 86, 220], fill=(76, 46, 26, 255))
    A.put("ombra_gialla", y)
    A.put("chiusa_ocra", fc.louvre(80, 170, gk.COLOURS["p_ocra"]))
    A.put("chiusa_acqua", fc.louvre(90, 170, gk.COLOURS["p_acqua"]))
    A.put("f_blu2", fc.window(90, 160, rng, frame=(120, 150, 176), bars=2, curtain=False))
    w = fc.window(95, 145, rng, frame=(236, 234, 226), bars=2, curtain=False)
    m = Image.new("L", w.size, 0)
    d = ImageDraw.Draw(m)
    d.pieslice([0, 0, 94, 94], 180, 360, fill=255)
    d.rectangle([0, 47, 95, 145], fill=255)
    w.putalpha(m)
    A.put("f_tonda", w)


def ovest_step(root, report=None):
    return bk.step("gandria_ovest", BUILDINGS, gk.textures(1912, pictures), root, report, origin_z=272.0, near=60.0, mats=gk.materials)
