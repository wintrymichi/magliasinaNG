"""Ascona by hand from free photos (2026-12-26), the east end of the lake front: from the white library to the hotel in the
old castle.

From the photos (docs/ascona_foto.md), west to east: the white library with its arched door and the garden wall beside it; the
white house with grey shutters under the wisteria; the orange one with three rows of arches; the white one with two rows of
arches and an open gallery; the small pale yellow trattoria with its stone balustrades; the beige flats over an estate
agency; the low row of cafés with striped awnings and a roof terrace; the pink house with painted bands; the yellow wing and
the tower with battlements of the castle. Company names are parodies.
"""
import numpy as np
from PIL import Image, ImageDraw
import ascona_kit as ak
import case_kit as kit
import facciate as fc
import lugano_riva as lr
from ascona_centro import G2, shops, small, tall
from ascona_kit import GRANITE, WHITE, side
from facciate import DEPTH, PLASTER, RUST, STONE, arch, rect
from lugano_riva import METAL, Row, even, floors

B = fc.building
BIANCO, ARANCIO, LIMONE = (236, 238, 240), (242, 178, 126), (252, 218, 180)
BEIGE, ROSA, PAGLIA = (222, 206, 182), (244, 210, 182), (252, 214, 182)
TORRE, MERLO = (222, 212, 194), (206, 198, 180)


def biblioteca(f):
    G = 196.9
    door = arch(f.x(0.5), G + 0.5, 1.5, 2.9)
    f.wall(f.z0, G + 4.3, BIANCO, PLASTER, [(door, "porta"), *[(rect(f.x(s), G + 1.5, 0.95, 1.5), "f_piccola") for s in (0.1, 0.27)], (rect(f.x(0.72), G + 0.9, 1.1, 2.4), "f_media")])
    f.surround(door, GRANITE, 0.16, 0.05, sill=0)
    rows = [Row(1, 1.05, 0.5, 0.08, shut=None, frame=0.08, cell="p_bianca_chiusa", iron=(0, 2), bw=2.0, band=False)]
    floors(f, G + 4.3, f.z1 - 0.3, [0.1, 0.3, 0.5, 0.72, 0.9], rows, BIANCO, WHITE)
    f.cornice(f.z1 - 0.3, 0.25, 0.25, WHITE)
    a, b = f.x(0.36), f.x(0.86)                              # the landing before the door
    f.m.box(STONE, b, a, 0.0, DEPTH + 1.3, G - 0.8, G + 0.5, (222, 224, 226), 2.0)


def dietro(f):
    """The plain house that looks over the roof of the cafés."""
    floors(f, f.z0, f.z1 - 0.15, even(6), [small("p_grigia", 1.0)] * 3, (232, 226, 216), WHITE)


def castle_garden(f):
    """The garden of the castle over the piazza: a rubble wall that holds the bank, a hedge on it."""
    f.m.box(RUST, 0, f.L, 0.0, DEPTH + 0.1, f.z0, f.z1, (150, 148, 142), 2.0)
    f.d.box(STONE, -0.05, f.L + 0.05, -0.05, DEPTH + 0.18, f.z1, f.z1 + 0.12, GRANITE, 2.0)
    ak.vine(f, [(0.4, f.z1 + 0.45), (f.L - 0.4, f.z1 + 0.5)], 0.6, 0.6, 71, v=-0.3)


def garden_wall(f):
    f.m.box(RUST, 0, f.L, 0.0, DEPTH, f.z0, f.z1, (150, 148, 142), 2.0)
    f.d.box(STONE, 0, f.L, -0.1, DEPTH + 0.08, f.z1, f.z1 + 0.14, GRANITE, 2.0)
    ak.vine(f, [(0.3, f.z1 + 0.5), (f.L - 0.3, f.z1 + 0.6)], 0.8, 0.5, 23, v=0.1)


def nostrana(f):
    G = 196.8
    C = (240, 238, 232)
    T = f.z1
    shops(f, 3, G, G + 3.6, C)
    z = G + 3.6
    rows = [tall((), (0.1, 0.92, "iron"), "p_grigia", cell="p_grigia_chiusa"), tall((0, 1), (), "p_grigia", 1.8)]
    floors(f, z, T - 2.3, [0.3, 0.76], rows, C, WHITE)
    us = [f.x(s) for s in even(4)]                           # the gallery on columns under the eaves
    f.wall(T - 2.3, T, C, PLASTER, [(rect(u, T - 1.95, f.L / 4 - 0.35, 1.65), "loggia") for u in us])
    for i in range(5):
        u = min(max(i * f.L / 4, 0.2), f.L - 0.2)
        f.d.tube(STONE, [f.d.F.W(u, DEPTH + 0.02, T - 1.95), f.d.F.W(u, DEPTH + 0.02, T - 0.3)], 0.14, GRANITE, k=8)
    f.awning(f.L / 2, G + 3.3, f.L - 0.3, 2.8, (238, 206, 96), 0.9)
    ak.vine(f, [(f.L - 0.2, T - 2.1), (f.L * 0.55, T - 2.2), (0.2, T - 2.3)], 0.55, 0.42, 31, 0.05)
    ak.vine(f, [(0.3, G + 3.8), (0.25, T - 2.6)], 0.6, 0.42, 32, 0.05)


def nostrana_ovest(f):
    ak.vine(f, [(0.5, 197.5), (0.6, 203), (1.5, 207.5)], 0.7, 0.45, 41)


def arancio(f):
    G = 196.7
    T = f.z1
    shops(f, 2, G, G + 3.5, ARANCIO)
    H = (T - G - 3.5) / 3
    for i in range(3):
        z = G + 3.5 + i * H
        ak.loggias(f, z, z + H, even(4), f.L / 4 - 0.35, H - 0.55, 0.12, ARANCIO, frame=WHITE)
        for k in range(1, 4):
            f.d.tube(STONE, [f.d.F.W(k * f.L / 4, DEPTH + 0.03, z + 0.12), f.d.F.W(k * f.L / 4, DEPTH + 0.03, z + H - 1.6)], 0.12, GRANITE, k=8)
    f.awning(f.L / 2, G + 3.2, f.L - 0.3, 2.6, (238, 206, 96), 0.8)
    for i, a in ((1, 0.95), (2, 0.85)):
        z = G + 3.5 + i * H
        ak.vine(f, [(f.L, z), (f.L * (1 - a), z + 0.1)], 0.45, 0.45, 50 + i, 0.05)


def archi(f):
    G = 196.7
    T = f.z1
    C = (240, 240, 240)
    shops(f, 3, G, G + 3.4, C)
    H = (T - 2.7 - G - 3.4) / 2
    for i in range(2):
        z = G + 3.4 + i * H
        ak.loggias(f, z, z + H, even(3), 2.3, H - 0.65, 0.12, C)
    w = f.L / 3                                              # the top floor, open between pillars
    f.wall(T - 2.7, T, C, PLASTER, [(rect(f.x(s), T - 2.5, w - 0.45, 2.05), "loggia") for s in even(3)])
    for s in even(3):
        ak.rail(f, f.x(s), T - 2.5, w - 0.45)
    f.awning(f.L / 2, G + 3.1, f.L - 0.3, 2.6, (240, 232, 206), 0.8)


def gabbiano(f):
    G = 196.8
    shops(f, 1, G, G + 3.3, LIMONE)
    floors(f, G + 3.3, f.z1 - 0.3, [0.3], [tall((0,), bw=2.3)], LIMONE, WHITE)
    f.sign("gabbiano", f.x(0.72), G + 4.9, 2.1, 0.95)
    f.cornice(f.z1 - 0.3, 0.3, 0.45, WHITE, dentil=0.45)
    f.balustrade(0.1, f.L - 0.1, f.z1, 0.85, DEPTH + 0.2, WHITE)
    f.awning(f.L / 2, G + 3.2, f.L, 3.2, (238, 238, 236), 0.9, sign="trattoria")


def gabbiano_alto(f):
    G = 196.9
    shops(f, 1, G, G + 3.3, LIMONE)
    T = f.z1
    f.wall(G + 3.3, G + 6.6, LIMONE, PLASTER, [(rect(f.L / 2, G + 4.2, 1.3, 1.6), "f_media")])
    f.shutters(rect(f.L / 2, G + 4.2, 1.3, 1.6), "p_bianca")
    f.balustrade(0.05, f.L - 0.05, G + 3.35, 0.85, DEPTH + 0.35, WHITE)
    hs = [arch(f.L / 2 + s * 0.62, G + 6.9, 1.05, 2.2) for s in (-1, 1)]     # the double window
    f.wall(G + 6.6, T, LIMONE, PLASTER, [(h, "f_scura") for h in hs])
    for h in hs:
        f.surround(h, WHITE, 0.14, 0.06, sill=0)
    f.iron_balcony(f.L / 2, G + 6.75, f.L - 0.3, 0.8, slab=WHITE)
    ak.striped_awning(f, f.L / 2, G + 6.35, f.L - 0.5, 0.8, (240, 236, 220), (196, 190, 172), 0.35)
    f.awning(f.L / 2, G + 3.2, f.L, 3.2, (238, 238, 236), 0.9, sign="pizzeria")


def agenzia(f):
    G = 196.8
    T = f.z1 - 0.1
    f.wall(f.z0, G + 3.4, (238, 238, 234), PLASTER, [(rect(f.x(s), G + 0.15, 2.7, 2.3), "vetrina") for s in even(3)])
    f.d.box(METAL, 0.05, f.L - 0.05, DEPTH, DEPTH + 0.1, G + 2.65, G + 3.35, (244, 244, 242), 2.0)
    f.sign("agenzia", f.x(0.55), G + 2.72, 5.0, 0.55, DEPTH + 0.1)
    H = (T - G - 3.4) / 3
    for i in range(3):                                       # deep loggias on the left, wide windows on the right
        z = G + 3.4 + i * H
        u, r = f.x(0.36), f.x(0.84)
        w = f.L * 0.6
        f.wall(z, z + H, BEIGE, PLASTER, [(rect(u, z + 0.1, w, H - 0.65), "loggia_larga"), (rect(r, z + 0.95, 1.9, 1.45), "tapparella" if i else "f_larga")])
        f.d.box(STONE, u - w / 2, u + w / 2, DEPTH, DEPTH + 0.25, z - 0.08, z + 0.12, (232, 220, 200), 2.0, skip=("-v",))
        n = 5
        for k in range(n):
            f.sheet((u - w / 2 + k * w / n, DEPTH + 0.2), (u - w / 2 + (k + 1) * w / n, DEPTH + 0.2), z + 0.1, z + 1.05, f.A.cells["ringhiera"])
        f.flowers(u, z + 0.5, w * 0.9, DEPTH + 0.12, 0.3)
        ak.striped_awning(f, u, z + H - 0.55, w, 0.35, (236, 224, 200), (190, 150, 110), 0.28, 0.35)


CAFFE_OUT = 2.6          # m
N_CAFFE = np.array([-0.6810, -0.7323])                       # out of the front, to the lake


def caffe(f):
    G = 196.6                                                # the earth of the bank lies behind the front: this one stands forward,
    f.m.box(STONE, 0.0, f.L, -CAFFE_OUT, 0.05, f.z1 - 0.3, f.z1 + 0.04, (206, 200, 190), 2.0)   # where the survey has the porch
    for s, u in ((-1, 0.0), (1, f.L)):
        f.m.face(PLASTER, (u, -CAFFE_OUT, f.z0), (u, 0.0, f.z0), (u, 0.0, f.z1), (u, -CAFFE_OUT, f.z1), (s, 0, 0), (120, 114, 108), 2.0)
    f.wall(f.z0, f.z1 - 0.4, (86, 82, 78), PLASTER, [(rect(f.x(s), G + 0.05, f.L / 8 - 0.3, 2.7), "sala") for s in even(8)])
    f.m.box(STONE, -0.05, f.L + 0.05, 0.0, DEPTH + 0.3, f.z1 - 0.4, f.z1 + 0.05, (232, 230, 224), 2.0)
    for i in range(9):
        u = min(max(i * f.L / 8, 0.25), f.L - 0.25)
        f.d.box(STONE, u - 0.2, u + 0.2, DEPTH - 0.1, DEPTH + 0.3, f.z1 + 0.05, f.z1 + 1.15, WHITE, 2.0)
        f.d.blob(STONE, f.d.F.W(u, DEPTH + 0.1, f.z1 + 1.35), (0.2, 0.2, 0.24), WHITE, np.random.default_rng(2), k=6)
    f.d.box(METAL, 0.2, f.L - 0.2, DEPTH + 0.08, DEPTH + 0.12, f.z1 + 0.15, f.z1 + 0.95, (150, 178, 180))
    ak.striped_awning(f, f.L / 2, f.z1 - 0.35, f.L - 0.2, 3.4, (34, 36, 40), (240, 240, 236), 1.0, 0.6)


def pasticceria(f):
    G = 196.8
    f.wall(f.z0, f.z1 - 0.1, (196, 190, 180), PLASTER, [(rect(f.L / 2, G + 0.1, f.L - 0.6, 2.4), "vetrina")])
    f.d.box(METAL, 0.05, f.L - 0.05, DEPTH, DEPTH + 0.12, G + 2.6, G + 3.2, (92, 88, 84), 2.0)
    f.sign("marnin", f.L / 2, G + 2.66, f.L - 0.4, 0.46, DEPTH + 0.13)
    ak.striped_awning(f, f.L / 2, f.z1 - 0.15, f.L, 1.4, (34, 36, 40), (240, 240, 236), 0.4, 0.5)


def dipinta(f):
    z0 = f.z0
    T = f.z1
    rows = [Row(1.0, 1.05, 0.62, 0.1, shut="p_bordeaux", frame=0.13, iron=(0, 1, 2, 3, 4), bw=1.7, band=False),
            Row(1.0, 1.05, 0.62, 0.1, shut="p_bordeaux", frame=0.13, iron=(0, 1, 2, 3, 4), bw=1.7, band=False),
            Row(0.72, 1.05, 0.6, 0.14, shut="p_bordeaux", frame=0.13, band=False)]
    floors(f, z0, T - 0.75, even(5), rows, ROSA, (226, 190, 160))
    H = (T - 0.75 - z0) / 2.72
    for k in range(int((T - 0.9 - z0) / 0.7)):               # the painted bands
        f.d.box(STONE, 0.0, f.L, DEPTH, DEPTH + 0.008, z0 + 0.3 + k * 0.7, z0 + 0.42 + k * 0.7, (232, 178, 148), 2.0, skip=("-v",))
    f.wall(T - 0.75, T, ROSA)                                # and the painted frieze under the eaves
    n = max(1, int(f.L / 2.4))
    for i in range(n):
        f.d.picture("mp_kit_cut", (i + 0.5) * f.L / n, DEPTH, T - 0.72, f.L / n, 0.6, "+v", f.A, "fregio", off=0.012)
    for z in (z0 + H - 0.12, z0 + 2 * H - 0.12):
        f.band(z, 0.2, 0.05, (222, 172, 142))
    f.quoins(z0, T - 0.8, (232, 214, 190), ((0, 1), (f.L, -1)), out=0.03)


def castello(f):
    G = 198.0
    T = f.z1
    f.wall(f.z0, G + 3.2, PAGLIA, PLASTER, [(rect(f.x(s), G + 0.9, 1.1, 1.7), "f_media") for s in even(3)])
    b = Row(1.0, 1.1, 0.52, 0.2, shut="p_bordeaux", frame=0.12, band=False)
    floors(f, G + 3.2, T - 0.3, even(3), [b, b, b._replace(h=0.9)], PAGLIA, WHITE)
    f.cornice(T - 0.3, 0.25, 0.25, WHITE)
    f.sign("castello", f.x(0.5), G + 9.33, 8.6, 0.75)


def gothic(u, z, w, h):
    """A pointed window."""
    from shapely.geometry import Polygon
    r = w / 2
    return Polygon([(u - r, z), (u + r, z), (u + r, z + h - w), (u + r * 0.72, z + h - w * 0.45), (u, z + h), (u - r * 0.72, z + h - w * 0.45), (u - r, z + h - w)])


def battlements(f, z, n, col, h=0.95):
    """Swallow-tailed merlons on a parapet."""
    f.d.box(STONE, 0.0, f.L, DEPTH - 0.35, DEPTH, z, z + 0.45, col, 2.0)
    w = f.L / (2 * n - 1)
    for i in range(n):
        u = 2 * i * w
        f.d.box(STONE, u, u + w, DEPTH - 0.35, DEPTH, z + 0.45, z + 0.45 + h * 0.72, col, 2.0)
        for k in (0.0, 0.62):
            f.d.box(STONE, u + k * w, u + (k + 0.38) * w, DEPTH - 0.35, DEPTH, z + 0.45 + h * 0.72, z + 0.45 + h, col, 2.0)


def torre(f):
    """The shaft with its corbelled gallery."""
    G, T = f.z0, f.z1
    big = f.L > 6
    hs = [gothic(f.L / 2, 206.6, 1.0, 2.2)] + ([rect(f.L / 2, 202.0, 0.9, 1.7)] if big else [])
    f.wall(G, T - 0.9, TORRE, PLASTER, [(h, "f_bordeaux") for h in hs])
    for h in hs:
        f.surround(h, MERLO, 0.16, 0.06)
    f.quoins(G + 1.0, T - 1.8, MERLO, ((0, 1), (f.L, -1)), w=0.8, out=0.04)
    n = int(f.L / 0.62)
    for i in range(n):                                       # the corbels
        u = (i + 0.5) * f.L / n
        f.d.box(STONE, u - 0.13, u + 0.13, DEPTH, DEPTH + 0.42, T - 1.35, T - 0.75, MERLO, 2.0, skip=("-v",))
        f.d.box(STONE, u - 0.13, u + 0.13, DEPTH, DEPTH + 0.22, T - 1.85, T - 1.35, MERLO, 2.0, skip=("-v",))
    f.d.box(STONE, -0.45, f.L + 0.45, 0.0, DEPTH + 0.48, T - 0.75, T + 0.15, TORRE, 2.0)
    ak.vine(f, [(1.0, T + 0.35), (f.L - 1.0, T + 0.35)], 0.35, 0.7, 60, v=DEPTH + 0.3)


def cima(f):
    """The smaller top storey with pointed windows and merlons."""
    T = f.z1
    hs = [gothic(f.L / 2 + s * 0.85, f.z0 + 0.9, 0.75, 1.9) for s in (-1, 1)]
    f.wall(f.z0, T - 0.6, TORRE, PLASTER, [(h, "f_bordeaux") for h in hs])
    for h in hs:
        f.surround(h, MERLO, 0.12, 0.05)
    f.quoins(f.z0 + 0.2, T - 0.8, MERLO, ((0, 1), (f.L, -1)), w=0.6, out=0.04)
    f.d.box(STONE, -0.3, f.L + 0.3, 0.0, DEPTH + 0.28, T - 0.6, T, MERLO, 2.0)
    battlements(f, T, 5, TORRE)


def ristorante_castello(f):
    f.wall(f.z0, f.z1, PAGLIA, PLASTER, [(rect(f.L / 2, 200.3, 1.2, 1.7), "f_media")])
    f.shutters(rect(f.L / 2, 200.3, 1.2, 1.7), "p_bordeaux")


T1 = [(-7878.64, 17768.15), (-7881.73, 17763.81), (-7885.9, 17766.78), (-7882.81, 17771.11), (-7878.64, 17768.15)]
FACADES = (
    B("Biblioteca", (-7985.76, 17845.37), (-7997.99, 17857.33), 195.0, 205.45, biblioteca),
    side("BibliotecaOvest", (-7997.99, 17857.33), (-7990.72, 17864.9), [(0, 205.4), (5.6, 207.0), (10.5, 205.4)], 195.0, BIANCO,
         G2((0.5,), (198.4, 201.8)), "a", "p_bianca"),
    side("BibliotecaEst", (-7976.16, 17852.03), (-7985.76, 17845.37), [(0, 205.3), (5.8, 207.0), (11.67, 205.4)], 195.0, BIANCO,
         [(0.45, 201.6, 1.0, 1.5), (0.75, 201.6, 1.0, 1.5)], "b", "p_bianca"),
    B("Giardino", (-7974.4, 17838.6), (-7985.2, 17844.9), 195.0, 200.3, garden_wall),
    B("Nostrana", (-7966.41, 17828.3), (-7974.99, 17835.75), 195.0, 209.2, nostrana),
    side("NostranaOvest", (-7974.99, 17835.6), (-7972.13, 17837.94), [(0, 209.2), (3.7, 210.8)], 195.0, (240, 238, 232), (), "a"),
    B("NostranaVite", (-7974.99, 17835.6), (-7972.13, 17837.94), 195.0, 209.2, nostrana_ovest),
    B("Arancio", (-7960.15, 17821.45), (-7966.41, 17828.3), 195.0, 209.75, arancio),
    B("Archi", (-7952.4, 17814.0), (-7960.12, 17821.46), 195.0, 208.8, archi),
    B("Gabbiano", (-7947.82, 17810.76), (-7951.93, 17814.62), 195.0, 204.15, gabbiano),
    B("GabbianoAlto", (-7943.6, 17808.8), (-7947.4, 17812.1), 195.0, 207.1, gabbiano_alto),
    side("GabbianoEst", (-7937.86, 17816.6), (-7943.72, 17808.96), [(0, 205.9), (4.0, 205.9), (4.3, 207.1), (9.6, 207.1)], 195.0, LIMONE,
         G2((0.25,), (200.9, 203.8)), "b", "p_bianca"),
    B("Agenzia", (-7934.52, 17799.2), (-7942.85, 17805.97), 195.0, 208.15, agenzia),
    side("AgenziaOvest", (-7942.85, 17805.97), (-7935.65, 17814.74), [(0, 208.15), (11.35, 208.15)], 195.0, BEIGE, G2((0.3, 0.75), (201.3, 204.3), 0.9, 1.1), "a"),
    side("AgenziaEst", (-7927.35, 17808.0), (-7934.52, 17799.2), [(0, 208.15), (11.35, 208.15)], 195.0, BEIGE, G2((0.3, 0.7), (201.3, 204.3), 1.0, 1.3), "b"),
    B("Dietro", (-7902.4, 17801.88), (-7918.58, 17813.57), 200.6, 211.4, dietro),
    B("GiardinoCastello", (-7878.57, 17748.27), (-7901.31, 17766.75), 195.8, 198.35, castle_garden),
    B("Caffe", (-7908.73, 17779.02) + CAFFE_OUT * N_CAFFE, (-7930.04, 17798.85) + CAFFE_OUT * N_CAFFE, 195.0, 200.45, caffe),
    B("Pasticceria", (-7903.64, 17774.26), (-7906.94, 17777.32), 195.0, 200.45, pasticceria),
    B("Dipinta", (-7899.0, 17776.35), (-7914.11, 17789.93), 200.45, 210.35, dipinta),
    side("DipintaOvest", (-7914.11, 17789.93), (-7908.65, 17797.69), [(0, 210.35), (9.5, 210.35)], 200.4, ROSA,
         G2((0.3, 0.72), (201.6, 204.9), 1.0, 1.7), "a", "p_bordeaux", quoins=(232, 214, 190)),
    side("DipintaEst", (-7893.17, 17784.66), (-7899.0, 17776.6), [(0, 210.5), (9.9, 210.5)], 196.5, ROSA, G2((0.35, 0.75), (201.6, 204.9), 1.0, 1.7), "b", "p_bordeaux"),
    B("Castello", (-7887.46, 17766.82), (-7895.96, 17774.52), 196.0, 211.1, castello),
    side("CastelloOvest", (-7895.96, 17774.52), (-7886.19, 17787.98), [(0, 211.1), (16.6, 211.1)], 196.0, PAGLIA,
         G2((0.2, 0.5, 0.8), (202.6, 206.4), 1.05, 1.7), "a", "p_bordeaux"),
    *lr.wrap("Torre", [(-7876.6, 17768.9), (-7881.75, 17761.65), (-7887.46, 17766.82), (-7883.01, 17773.09)], 196.0, 216.0, [torre, torre, torre]),
    *lr.wrap("Cima", T1, 216.0, 219.9, [cima] * 4),
    B("CastelloBasso", (-7877.32, 17759.35), (-7880.76, 17762.2), 196.0, 203.4, ristorante_castello),
)


def pictures(A, rng):
    T = lr.text
    T(A, "gabbiano", "al gabbianello", 300, 130, (70, 70, 72), 42, kit.SERIF)
    T(A, "trattoria", "Ristorante", 330, 26, (44, 92, 160), 24, kit.SERIF)
    T(A, "pizzeria", "Pizzeria", 330, 26, (44, 92, 160), 24, kit.SERIF)
    T(A, "agenzia", "57   ANGELO & FOLLETTI", 620, 66, (40, 44, 52), 44, kit.SERIF, 2)
    T(A, "marnin", "MARMIN PASTICCERIA", 560, 62, (246, 236, 214), 46, kit.SERIF, 3)
    T(A, "castello", "ALBERGO  CASTELLONE  HOTEL", 900, 84, (98, 66, 50), 56, kit.SERIF, 4)
    im = fc.window(120, 230, rng, frame=(128, 44, 42), bars=2)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 24, 230], fill=(128, 44, 42))
    d.rectangle([96, 0, 120, 230], fill=(128, 44, 42))
    A.put("f_bordeaux", im)
    im = Image.new("RGBA", (420, 180), (112, 98, 84, 255))   # inside the wide loggias
    d = ImageDraw.Draw(im)
    for y in range(180):
        k = 0.5 + 0.5 * y / 180
        d.line([(0, y), (420, y)], fill=(int(206 * k), int(190 * k), int(166 * k)))
    for x in (40, 230):
        im.paste(kit.glass(120, 130, rng, base=(50, 58, 64), sky=54), (x, 48))
        d.rectangle([x, 48, x + 120, 179], outline=(232, 230, 222), width=5)
    A.put("loggia_larga", im)
    im = Image.new("RGBA", (190, 145), (226, 224, 216, 255))
    d = ImageDraw.Draw(im)
    for y in range(6, 100, 8):
        d.line([(0, y), (190, y)], fill=(190, 188, 180), width=2)
    im.paste(kit.glass(178, 40, rng, base=(46, 56, 64), sky=60), (6, 100))
    A.put("tapparella", im)
    A.put("f_larga", kit.curtain_cell(190, 145, rng, frame=(226, 224, 216), mull=2, base=(54, 66, 76), sky=66))
    im = Image.new("RGBA", (300, 76), (0, 0, 0, 0))          # garlands
    d = ImageDraw.Draw(im)
    c = (178, 116, 92, 255)
    d.line([(0, 70), (300, 70)], fill=c, width=5)
    for x in (0, 150):
        d.arc([x - 8, -44, x + 158, 48], 20, 160, fill=c, width=7)
        d.ellipse([x + 62, 34, x + 88, 60], fill=(150, 88, 70, 255))
        d.ellipse([x - 9, 4, x + 11, 24], fill=c)
    A.put("fregio", im)


def est_step(root, report=None):
    return kit.run_step("ascona_est", FACADES, lambda: ak.textures(1928, pictures), root, report, origin_z=196.0, near=60.0, mats=fc.materials)
