"""Ascona by hand from free photos (2026-12-26), the middle of the lake front: from the orange hotel with the turquoise
shutters to the yellow hotel at the lane before the library.

From the photos (docs/ascona_foto.md), west to east: the orange hotel in two parts; the narrow lane; the pinkish house under
red tiles; the cream one with rows of open loggias; the white one with the yellow awnings; the salmon one with brown shutters;
the pale yellow hotel with five arches under the eaves; the pink one with orange awnings; the low white one; the cream corner
house with its creeper; the tall cream one; the yellow hotel. Company names are parodies.
"""
from PIL import Image
import ascona_kit as ak
import case_kit as kit
import facciate as fc
import lugano_riva as lr
from ascona_kit import GRANITE, WHITE, side
from facciate import DEPTH, PLASTER, STONE, arch, rect
from lugano_riva import METAL, Row, even, floors

B = fc.building
PESCA, ROSATO, CREMA = (246, 176, 128), (226, 208, 192), (252, 220, 180)
SALMONE, PAGLIA, ROSA = (236, 160, 138), (252, 228, 196), (240, 172, 158)
AVORIO, GIALLINO = (246, 226, 204), (252, 216, 166)


def shops(f, n, G, H, col, w=None, h=2.7, cell="sala"):
    """The ground floor: n open fronts between plain piers."""
    k = f.L / n
    f.wall(f.z0, H, col, PLASTER, [(rect(f.x(s), G + 0.05, w or k - 0.6, h), cell) for s in even(n)])


def tall(iron=(), run=(), shut="p_bianca", bw=1.8, w=1.1, **kw):
    """A row of french windows."""
    return Row(1.0, w, 0.66, 0.05, shut=shut, frame=0.1, iron=iron, run=run, bw=bw, band=False, **kw)


def small(shut="p_bianca", h=0.9, w=1.05, k=0.52, **kw):
    return Row(h, w, k, 0.22, shut=shut, frame=0.1, band=False, **kw)


def carcani(f):
    G = 196.5
    shops(f, 3, G, G + 3.8, PESCA)
    floors(f, G + 3.8, f.z1 - 3.1, even(3), [tall((0, 1, 2), shut="p_turchese"), small("p_turchese", 1.0)], PESCA, WHITE)
    z = f.z1 - 3.1                                           # the open gallery under the eaves
    ak.loggias(f, z, f.z1, even(3), 2.7, 2.1, 0.35, PESCA, cell="loggia")
    ak.striped_awning(f, f.L / 2, G + 3.3, f.L - 0.4, 2.4, (238, 232, 218), (236, 228, 208))
    f.sign("albergo", f.x(0.5), G + 6.05, 5.4, 0.62)


def hotel(f):
    G = 196.6
    shops(f, 4, G, G + 3.8, PESCA)
    rows = [tall((0, 1, 2, 3), shut="p_turchese", bw=2.0), small("p_turchese", 1.0), small("p_turchese", 1.0)]
    floors(f, G + 3.8, f.z1 - 0.15, even(4), rows, PESCA, WHITE)
    for s in even(4):
        f.flowers(f.x(s), G + 4.5, 1.8, DEPTH + 0.82, 0.35)
    f.awning(f.L / 2, G + 3.3, f.L - 0.4, 2.6, (238, 232, 218), 0.8)
    f.sign("hotel", f.x(0.5), G + 6.4, 4.6, 0.75)


def seven(f):
    G = 196.5
    shops(f, 3, G, G + 3.6, ROSATO)
    rows = [tall((), (0.05, 0.95, "iron")), tall((0, 1, 2), bw=1.7), small(h=0.85)]
    floors(f, G + 3.6, f.z1 - 0.35, even(3), rows, ROSATO, WHITE)
    f.cornice(f.z1 - 0.35, 0.3, 0.3, WHITE)
    f.awning(f.L / 2, G + 3.2, f.L - 0.3, 3.0, (120, 118, 114), 0.9)
    f.sign("seven", f.x(0.5), G + 10.1, 4.0, 0.42)


def riva(f):
    G = 196.7
    shops(f, 3, G, G + 3.7, CREMA)
    H = (f.z1 - 0.3 - G - 3.7) / 3
    for i in range(3):
        z = G + 3.7 + i * H
        ak.loggias(f, z, z + H, even(3), f.L / 3 - 0.55, H - 0.75, 0.12, CREMA, rect)
        f.d.box(STONE, 0.0, f.L, DEPTH, DEPTH + 0.35, z - 0.12, z + 0.08, WHITE, 2.0, skip=("-v",))
        for u in (f.L / 3, 2 * f.L / 3):
            f.d.tube(STONE, [f.d.F.W(u, DEPTH + 0.12, z + 0.08), f.d.F.W(u, DEPTH + 0.12, z + H - 0.4)], 0.13, WHITE, k=8)
    f.wall(f.z1 - 0.3, f.z1, CREMA)
    f.awning(f.L / 2, G + 3.3, f.L - 0.2, 3.0, (112, 110, 108), 0.9, sign="riva")


def ciclamino(f):
    G = 196.8
    shops(f, 2, G, G + 3.6, (240, 238, 232))
    rows = [tall((), (0.06, 0.94, "iron"), shut="p_verde"), tall((0, 1), shut="p_verde"), small("p_verde")]
    floors(f, G + 3.6, f.z1 - 0.15, [0.28, 0.72], rows, (240, 238, 232), WHITE)
    ak.striped_awning(f, f.L / 2, G + 3.2, f.L - 0.2, 3.0, (246, 206, 60), (246, 242, 226))
    for s in (0.28, 0.72):
        f.flowers(f.x(s), f.z1 - 6.0, 1.7, DEPTH + 0.8, 0.35)


def faro(f):
    G = 196.8
    shops(f, 3, G, G + 3.5, SALMONE)
    rows = [tall((), (0.03, 0.97, "iron"), "p_marrone", cell="f_scura"), tall((0, 1, 2), (), "p_marrone", 2.0, cell="f_scura"),
            tall((0, 1, 2), (), "p_marrone", 1.8, cell="f_scura")]
    floors(f, G + 3.5, f.z1 - 0.15, even(3), rows, SALMONE, (222, 176, 156))
    for s in even(3):
        f.flowers(f.x(s), G + 8.05, 1.6, DEPTH + 0.82, 0.3)
    f.d.box(METAL, 0.4, f.L - 0.4, DEPTH + 0.98, DEPTH + 1.02, G + 3.7, G + 4.35, (58, 42, 38), 2.0)
    f.sign("faro", f.L / 2, G + 3.75, 7.4, 0.55, DEPTH + 1.03)
    ak.striped_awning(f, f.L / 2, G + 3.2, f.L - 0.2, 3.4, (246, 206, 60), (246, 242, 226), 0.9)
    ak.flag(f, f.x(0.42), G + 4.9, "ticino", 1.2)
    ak.flag(f, f.x(0.54), G + 4.9, "svizzera", 1.2)


def piazza(f):
    G = 196.7
    T = f.z1
    shops(f, 4, G, G + 3.6, PAGLIA)
    rows = [tall((0, 1, 2, 3, 4), bw=1.5), small(h=0.95)]
    floors(f, G + 3.6, T - 3.2, even(5), rows, PAGLIA, WHITE)
    ax = even(5)
    hs = [arch(f.x(s), T - 2.95, 1.95, 2.45) for s in ax]    # five arches under the eaves, red boards for a railing
    f.wall(T - 3.2, T, PAGLIA, PLASTER, [(h, "loggia") for h in hs])
    for s in ax:
        f.d.box(METAL, f.x(s) - 0.95, f.x(s) + 0.95, DEPTH - 0.12, DEPTH - 0.04, T - 2.95, T - 2.05, (166, 52, 42), 2.0)
        for k in (-0.6, -0.2, 0.2, 0.6):
            f.d.box(METAL, f.x(s) + k - 0.03, f.x(s) + k + 0.03, DEPTH - 0.04, DEPTH - 0.02, T - 2.95, T - 2.1, (120, 34, 30), 2.0)
    f.sign("piazza", f.x(0.42), T - 3.95, 6.2, 0.68)
    f.awning(f.L / 2, G + 3.3, f.L - 0.2, 3.4, (244, 242, 234), 0.9)


def pontile(f):
    G = 196.7
    shops(f, 3, G, G + 3.4, ROSA)
    OR = (236, 110, 38)
    rows = [tall((), (0.03, 0.97, "iron"), "p_verde"), tall((), (0.1, 0.6, "iron"), "p_verde"), small("p_verde", 0.8)]
    floors(f, G + 3.4, f.z1 - 0.15, even(3), rows, ROSA, WHITE)
    H = (f.z1 - 0.15 - G - 3.4) / 2.8
    for s in even(3):                                        # little orange blinds over the balconies
        for i in (0, 1):
            f.awning(f.x(s), G + 3.4 + H * (i + 0.82), 2.4, 1.0, OR, 0.45)
    f.awning(f.L / 2, G + 3.1, f.L - 0.2, 3.0, OR, 0.9)
    f.sign("pontile", f.x(0.45), G + 3.5, 5.0, 0.7, DEPTH + 1.0)
    f.flowers(f.x(0.2), G + 3.75, 2.6, DEPTH + 1.05, 0.4)


def bassa(f):
    G = 196.7
    C = (244, 243, 238)
    shops(f, 4, G, G + 3.4, C)
    z, T = G + 3.4, f.z1 - 0.1
    floors(f, z, z + 3.3, even(5), [tall((1, 3), bw=1.8)], C, WHITE)
    us = [f.x(s) for s in even(5)]                           # small arches of a loggia on the left, windows on the right
    f.wall(z + 3.3, T, C, PLASTER, [(arch(u, z + 3.75, 1.75, 2.1), "loggia") if i < 3 else (rect(u, z + 4.0, 1.05, 1.5), "f_media") for i, u in enumerate(us)])
    for i, u in enumerate(us):
        if i < 3:
            ak.rail(f, u, z + 3.75, 1.75)
        else:
            f.shutters(rect(u, z + 4.0, 1.05, 1.5), "p_bordeaux")
    f.awning(f.L / 2, G + 3.1, f.L - 0.4, 2.8, (240, 236, 224), 0.9)


def terrazze(f):
    G = 196.7
    shops(f, 2, G, G + 3.5, AVORIO)
    H = (f.z1 - 0.2 - G - 3.5) / 3
    floors(f, G + 3.5, f.z1 - 0.2, [0.3, 0.72], [tall((), (0.0, 1.0, "iron"))] * 3, AVORIO, WHITE)
    for i in range(3):
        f.flowers(f.L / 2, G + 3.5 + i * H + 0.4, f.L * 0.7, DEPTH + 1.0, 0.3)
    f.awning(f.L / 2, G + 3.2, f.L - 0.2, 2.6, (238, 234, 222), 0.8)
    ak.vine(f, [(0.5, G + 0.5), (0.4, G + 6.5), (1.0, G + 9.0), (0.5, f.z1 - 1.0)], 0.75, 0.42, 17)


def panna(f):
    G = 196.8
    shops(f, 3, G, G + 3.5, AVORIO)
    rows = [tall((), (0.02, 0.98, "iron")), small(), small(), small(h=0.85)]
    floors(f, G + 3.5, f.z1 - 0.3, even(3), rows, AVORIO, WHITE)
    f.cornice(f.z1 - 0.3, 0.25, 0.3, WHITE)
    f.awning(f.L / 2, G + 3.2, f.L - 0.4, 2.4, (240, 236, 224), 0.8)


def tamaro(f):
    G = 196.7
    f.wall(f.z0, G + 3.5, GIALLINO, PLASTER, [(rect(f.x(0.12), G, 1.2, 2.5), "porta"), *[(rect(f.x(s), G + 1.0, 1.3, 1.3), "f_piccola") for s in (0.4, 0.65, 0.88)]])
    rows = [small(h=1.0), small(h=1.0), small(h=0.9)]
    floors(f, G + 3.5, f.z1 - 0.12, even(3), rows, GIALLINO, (232, 224, 200))
    f.wall(f.z1 - 0.12, f.z1 + 0.05, GRANITE)
    f.iron_balcony(1.35, G + 4.15, 2.6, 0.9)
    f.awning(f.L * 0.54, G + 3.3, f.L * 0.86, 2.6, (236, 230, 212), 0.8)
    f.sign("tamaro", f.x(0.67), G + 5.2, 0.62, 5.6)
    f.sign("hotel_s", f.x(0.67), G + 10.75, 1.5, 0.35)


G2 = lambda shares, sills, w=1.0, h=1.5: [(s, z, w, h) for z in sills for s in shares]
FACADES = (
    B("Carcani", (-8118.17, 17931.38), (-8127.21, 17937.88), 195.0, 208.95, carcani),
    side("CarcaniOvest", (-8127.21, 17937.88), (-8118.87, 17949.49), [(0, 209.0), (13.0, 209.0), (14.3, 208.6)], 195.0, PESCA,
         G2((0.2, 0.5, 0.8), (201.3, 204.6)), "a", "p_turchese"),
    side("CarcaniEst", (-8116.95, 17933.09), (-8118.17, 17931.38), [(0, 209.0), (2.1, 209.0)], 195.0, PESCA, (), "b"),
    B("HotelArancio", (-8105.22, 17924.67), (-8116.95, 17933.09), 195.0, 209.65, hotel),
    side("HotelEst", (-8099.75, 17933.1), (-8105.22, 17924.67), [(0, 209.0), (10.05, 209.0)], 195.0, PESCA,
         G2((0.25, 0.7), (201.3, 204.4, 207.0)), "b", "p_turchese"),
    B("Seven", (-8092.67, 17918.41), (-8102.58, 17923.51), 195.0, 207.5, seven),
    side("SevenOvest", (-8102.58, 17923.51), (-8098.22, 17932.34), [(0, 207.5), (9.85, 207.8)], 195.0, ROSATO,
         G2((0.3, 0.7), (201.2, 204.6)), "a", "p_bianca"),
    side("SevenEst", (-8089.62, 17924.48), (-8092.67, 17918.41), [(0, 207.4), (6.8, 207.4)], 195.0, ROSATO, G2((0.5,), (201.2, 204.6)), "b", "p_bianca"),
    B("Riva", (-8076.65, 17911.62), (-8084.8, 17917.7), 195.0, 209.8, riva),
    side("RivaOvest", (-8084.97, 17917.77), (-8079.26, 17925.4), [(0, 209.8), (9.5, 209.8)], 195.0, CREMA, G2((0.3, 0.7), (201.2, 204.6, 207.4)), "a", "p_bianca"),
    B("Ciclamino", (-8070.31, 17906.93), (-8076.69, 17912.26), 195.0, 208.7, ciclamino),
    B("Faro", (-8061.55, 17899.45), (-8069.97, 17907.3), 195.0, 208.75, faro),
    B("Piazza", (-8051.93, 17891.61), (-8061.83, 17899.66), 195.0, 209.7, piazza),
    B("Pontile", (-8042.4, 17884.66), (-8051.63, 17892.02), 195.0, 208.0, pontile),
    B("Bassa", (-8029.2, 17875.96), (-8042.37, 17883.94), 195.0, 207.1, bassa),
    side("BassaEst", (-8023.11, 17882.65), (-8029.2, 17875.96), [(0, 206.3), (9.05, 207.1)], 195.0, (244, 243, 238), G2((0.3, 0.7), (200.8, 203.8)), "b", "p_bordeaux"),
    B("Terrazze", (-8019.9, 17869.7), (-8025.14, 17874.87), 195.0, 210.3, terrazze),
    side("TerrazzeOvest", (-8025.14, 17874.87), (-8014.93, 17886.01), [(0, 210.3), (0.7, 210.6), (15.1, 210.6)], 195.0, AVORIO,
         G2((0.2, 0.5, 0.8), (201.2, 204.6, 207.4)), "a", "p_bianca"),
    B("Panna", (-8010.2, 17862.6), (-8019.2, 17869.5), 195.0, 210.9, panna),
    side("PannaEst", (-8005.23, 17866.38), (-8009.9, 17861.85), [(0, 210.8), (6.5, 210.8)], 208.2, AVORIO, (), "b"),
    B("Tamaro", (-8003.17, 17856.57), (-8010.0, 17861.92), 195.0, 208.25, tamaro),
    side("TamaroEst", (-7998.82, 17860.62), (-8003.17, 17856.57), [(0, 208.3), (5.94, 208.3)], 195.0, GIALLINO, G2((0.5,), (201.2, 204.6)), "b", "p_bianca"),
)


def pictures(A, rng):
    T = lr.text
    DARK = (70, 58, 50)
    T(A, "albergo", "ALBERGO CARCANIO", 760, 86, (40, 110, 150), 66, sp=3)
    T(A, "hotel", "HOTEL", 480, 100, (214, 96, 60), 84, sp=26)
    T(A, "seven", "SETTIMO  BOUTIQUE HOTEL", 640, 62, DARK, 44, kit.SERIF, 2)
    T(A, "riva", "RIVA BELLA", 340, 30, (240, 238, 230), 24, sp=8)
    T(A, "faro", "RISTORANTE   al Farone", 860, 62, (250, 232, 180), 50, kit.SERIF, 2)
    T(A, "piazza", "Albergo Piazzetta", 720, 78, (76, 96, 70), 64, kit.SERIF, 6)
    T(A, "pontile", "al PONTILONE", 560, 78, (250, 246, 236), 58, bg=(28, 98, 170, 255))
    T(A, "hotel_s", "HOTEL", 170, 40, (170, 122, 66), 32, sp=4)
    im = Image.new("RGBA", (66, 590), (0, 0, 0, 0))
    for i, c in enumerate("TAMARONE"):
        im.alpha_composite(kit.letters(c, 66, 72, (0, 0, 0, 0), (170, 122, 66, 255), kit.SERIF, 58), (0, 4 + i * 73))
    A.put("tamaro", im)


def centro_step(root, report=None):
    return kit.run_step("ascona_centro", FACADES, lambda: ak.textures(1847, pictures), root, report, origin_z=196.0, near=60.0, mats=fc.materials)
