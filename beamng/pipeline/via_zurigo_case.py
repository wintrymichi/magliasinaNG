"""The houses along Via Zurigo and the lower Via San Gottardo at Lugano (step "via_zurigo"), from Corso Elvezia down to the crossing before the railway
tunnel. Every house stands on its measured outline and under its measured roof (dati/via_zurigo_case.json); the walls follow the street photos of 2017 to
2026 (docs/via_zurigo_foto.md). A row of ROWS says how a facade repeats (the keys: BLOCKS in manno_cantonale.py and ROWS in muralto_case.py); what a table
cannot say is a class. What no photo shows (the backs, the rows marked "guessed") follows the side that is seen. Every company's name is a parody
(michi: all company names).
"""
import cadenazzo_kit as cz
import gottardo_kit as gk
import numpy as np
import shapely
from airolo_kit import METAL, TILES, Survey, box
from gottardo_kit import SMOOTH, hue
from manno_cantonale import BLIND, BRICK, holes, strip
from muralto_case import FIN, ROLL, VET
from muralto_case import Casa as _Casa
from muralto_kit import pediment
from shapely.geometry import Polygon
from stazioni_kit import PLASTER, Side, arch, m_flat, pl, rect
from via_zurigo_kit import IRON, ZURIGO, uv

WHITE, CREAM, STONE, DARK, CONCRETE = (236, 236, 232), (232, 220, 190), (196, 190, 176), (46, 48, 52), (184, 180, 170)
RED_BRICK = (168, 84, 58)
N, S, E, W = (0.13, 0.99), (-0.13, -0.99), (0.99, -0.13), (-0.99, 0.13)              # Corso Elvezia to Viale Franscini
NE, SW, SE, NW = (0.53, 0.85), (-0.53, -0.85), (0.85, -0.53), (-0.85, 0.53)          # up to the bend
EE, WW = (0.95, -0.3), (-0.95, 0.3)                                                  # after the bend: the fronts of the west and of the east side
GR = (WW, (-0.9, 0.44), (-0.99, 0.12), (-0.76, 0.65))
SHOPS = ("vetrina_l", "neg_a", "vet_n", "neg_b", "neg_c", "vetrina", "neg_d")
TENT = ("nas_g", "nas_g2", "nas_g")
BALC = lambda v, col=WHITE, a=0.05, b=0.95, out=1.3: (v, a, b, col, out, None)

ROWS = {
    # Corso Elvezia to Viale Franscini, north side
    4: dict(wall=(232, 218, 180), n=5, h0=3.8, win=holes(1.05, 1.6, 0.8, 2.6, FIN), front=S, streets=(E,), ground=(2.7, 2.7, VET), shut=(96, 112, 96), trim=WHITE, roof=(TILES, (168, 104, 80)), over=0.7,
            balc=[(S, 0.35, 0.65, "rail", 1.0, (0, 1, 2, 3))]),                                                                        # guessed
    6: dict(wall=(226, 176, 146), n=5, h0=3.8, win=holes(1.05, 1.6, 0.8, 2.6, FIN), front=S, ground=(2.7, 2.7, VET), shut=(206, 200, 186), trim=WHITE, roof=(TILES, (168, 104, 80)), over=0.7,
            balc=[(S, 0.35, 0.65, "rail", 1.0, (0, 1, 2, 3))], awn=[(S, (44, 84, 70), 0.05, 0.6, 3.0)]),                               # guessed
    11: dict(wall=(220, 160, 104), n=2, h0=3.7, win=holes(1.1, 1.45, 0.9, 3.0, ROLL), front=(-0.78, -0.63), streets=(S, W), ground=(2.6, 2.8, ("vetrina_l", "vetrina", "muro")), plinth=(0.8, (150, 138, 122)),
             roof=(TILES, (150, 92, 72)), over=0.8, balc=[((-0.78, -0.63), 0.12, 0.88, "rail", 1.0, None)], sign=[(S, "tiziano", 5.4, 0.7, 0.5, 2.95), (W, "tiziano", 5.4, 0.7, 0.4, 2.95)]),
    10: dict(wall=(240, 224, 200), n=5, h0=3.8, win=holes(1.7, 1.4, 0.95, 3.0, ("fin_a", "fin_a2", "fin_r")), front=W, ground=(2.7, 2.9, ("vet_r", "vetrina")), slab=(0.3, 0.5, (226, 208, 182)), roof=(TILES, (150, 92, 72)),
             over=0.7, balc=[(W, 0.0, 0.42, (178, 52, 56), 1.3, None)], sign=[(W, "scarpiello", 3.6, 0.6, 0.3, 2.95)]),
    9: dict(wall=(240, 224, 200), n=5, h0=3.8, win=holes(1.7, 1.4, 0.95, 3.0, ("fin_a", "fin_a2", "fin_r")), front=W, streets=((-0.57, 0.82),), ground=(2.7, 2.9, ("vet_r", "vetrina")), slab=(0.3, 0.5, (226, 208, 182)),
            roof=(TILES, (150, 92, 72)), over=0.7, balc=[(W, 0.55, 1.0, (178, 52, 56), 1.3, None)]),
    # south side
    5: dict(wall=RED_BRICK, mat=BRICK, n=6, h0=4.2, win=holes(1.9, 1.5, 0.9, 3.4, TENT), front=N, streets=(E, W), ground=(3.0, 3.0, ("vet_g", "vetrina_l")), band=(WHITE, -0.3, 0.32, 0.05), slab=(0.3, 0.5, WHITE),
            balc=[(N, 0.0, 0.38, WHITE, 1.3, None), (N, 0.62, 1.0, WHITE, 1.3, None), (E, 0.1, 0.9, WHITE, 1.3, None)]),               # after its twin 8
    8: dict(wall=(182, 92, 54), mat=BRICK, n=5, h0=3.6, pitch=2.95, win=holes(1.9, 1.5, 0.9, 3.4, TENT), front=W, streets=(N, S), ground=(2.7, 3.0, ("vet_g", "vetrina_l", "vet_g")), band=(WHITE, -0.3, 0.32, 0.05),
            slab=(0.3, 0.5, WHITE), balc=[(W, 0.0, 0.45, WHITE, 1.4, None), (N, 0.55, 1.0, WHITE, 1.4, None)], sign=[(W, "sanitax", 3.2, 0.8, 0.12, 2.8)]),
    13: dict(wall=WHITE, n=5, h0=4.2, pitch=3.1, win=strip(1.7, 0.75, 1.9, 0.08, ("nas_g", "nas_g2", "nas_g")), front=N, streets=(E, W), ground=(3.0, 3.0, ("vet_n", "vetrina_l", "vet_n")), slab=(0.3, 0.15, DARK),
             band=((54, 56, 60), -0.35, 0.45, 0.1), by=[(E, BLIND)], canopy=(N, 3.5, 2.2, 0.55, (176, 188, 186)), sign=[(N, "fantasio", 6.0, 0.7, 0.75, 5.0)]),
    18: dict(wall=(212, 212, 206), n=7, h0=4.6, win=strip(2.2, 0.5, 1.7, 0.08, ("blu", "blu_b", "blu")), front=N, streets=(W, E, (-0.95, 0.32)), ground=(3.6, 2.2, ("vet_n", "blu", "vet_n")), piers=(5.4, 0.55, (206, 204, 196)), slab=(0.5, 0.35, (206, 204, 196)),
             by=[(N, strip(2.2, 0.5, 1.7, 0.08, ("blu", "blu_b", "blu"))), (W, strip(2.2, 0.5, 1.7, 0.08, ("blu", "blu_b", "blu"))), ((-0.95, 0.32), strip(2.2, 0.5, 1.7, 0.08, ("blu", "blu_b")))],
             sign=[(N, "raiffa", 4.0, 0.7, 0.3, 4.05)]),
    # Viale Franscini to the bend, north side
    20: dict(wall=(238, 220, 170), n=5, h0=3.7, win=holes(1.05, 1.5, 0.9, 2.8, ROLL), front=(-0.02, -1.0), streets=((1.0, -0.04), (-1.0, -0.02)), ground=(2.6, 2.8, ("vet_n", "vetrina_l", "vetrina")), plinth=(3.3, (150, 148, 142)),
             roof=(TILES, (170, 106, 80)), over=0.8, balc=[((-0.02, -1.0), 0.35, 0.95, "rail", 1.2, (0, 1, 2, 3)), ((1.0, -0.04), 0.3, 0.7, "rail", 1.1, (0, 1, 2, 3))], awn=[((-0.02, -1.0), (52, 92, 66), 0.3, 0.98, 5.9)],
             sign=[((1.0, -0.04), "hitelo", 3.6, 0.6, 0.3, 2.85)]),
    21: dict(wall=(236, 204, 150), n=5, h0=3.7, win=holes(1.05, 1.5, 0.9, 2.8, ("fin", "fin_b", "fin_t")), front=(1.0, -0.03), streets=((0.99, -0.1),), ground=(2.6, 2.8, VET), shut=(108, 118, 98), trim=(240, 230, 204),
             roof=(TILES, (170, 106, 80)), over=0.8, balc=[((1.0, -0.03), 0.3, 0.7, "rail", 1.1, (0, 1, 2, 3))]),                       # guessed after its neighbour
    **{k: dict(wall=(246, 190, 44), n=4, h0=3.7, win=holes(1.0, 1.7, 0.7, 2.7, ("fin", "fin_t", "fin_b")), front=(-0.46, -0.89), streets=((0.89, -0.46), (-0.89, 0.46)), ground=(2.6, 2.6, ("vetrina", "arco", "vetrina")),
               plinth=(3.3, (150, 154, 152)), shut=(232, 230, 220), trim=(214, 214, 206), lesene=(8.0, 0.5, (226, 224, 212)), roof=(TILES, (150, 98, 78)), over=0.8,
               balc=[((-0.46, -0.89), 0.3, 0.72, "rail", 1.0, (0, 1, 2)), (((0.89, -0.46) if k == 22 else (-0.89, 0.46)), 0.38, 0.62, "rail", 1.0, (0, 1, 2))]) for k in (25, 22)},
    27: dict(wall=(222, 206, 176), n=4, h0=3.4, win=holes(1.0, 1.55, 0.85, 2.8, FIN), front=(-0.8, -0.6), streets=(), ground=(1.7, 2.8, FIN), sill0=1.0, shut=(92, 108, 92), trim=(236, 228, 208), roof=(TILES, (162, 100, 78)),
             over=0.8, balc=[((-0.8, -0.6), 0.35, 0.65, "rail", 1.1, None)]),                                                              # guessed: behind the trees
    29: dict(wall=(196, 178, 148), n=5, h0=3.0, win=holes(1.25, 1.4, 0.9, 2.9, ROLL), front=SW, ground=(1.2, 2.9, ("fin_r", "fin_r2")), sill0=1.0, plinth=(0.9, (214, 176, 96)), roof=(TILES, (150, 108, 86)), over=0.8,
             trim=(220, 186, 112), balc=[(SW, 0.36, 0.64, (190, 172, 142), 1.2, None)]),
    35: dict(wall=(170, 78, 58), mat=BRICK, n=1, h0=4.0, win=holes(1.15, 1.9, 0.7, 2.9, FIN), front=(-0.61, -0.79), streets=(), ground=(1.9, 2.9, FIN), sill0=1.1, trim=(226, 188, 104), quoins=(226, 188, 104), hood=(226, 188, 104),
             plinth=(0.9, (168, 158, 142)), roof=(TILES, (142, 92, 76)), over=0.9),
    37: dict(wall=(238, 226, 196), n=2, h0=3.1, win=holes(1.0, 1.45, 0.85, 2.7, FIN), front=(-0.67, -0.74), ground=(1.6, 2.7, FIN), sill0=0.9, shut=(110, 82, 58), roof=(TILES, (196, 120, 84)), over=0.8,
             balc=[((-0.67, -0.74), 0.3, 0.7, "rail", 1.2, (0,))]),
    38: dict(wall=(238, 230, 206), n=0, h0=9, win=BLIND, front=(-0.68, -0.73), ground=(2.2, 2.7, ("garage_g",)), slab=(0.3, 0.25, (216, 208, 188))),
    41: dict(wall=(236, 206, 104), n=4, h0=3.2, win=holes(1.0, 1.55, 0.8, 2.6, FIN), front=(0.04, -1.0), ground=(1.7, 2.6, FIN), sill0=0.9, shut=(64, 96, 72), trim=(240, 232, 206), roof=(TILES, (184, 112, 80)), over=0.8,
             balc=[((0.04, -1.0), 0.35, 0.65, "rail", 1.0, (0, 1))]),
    42: dict(wall=(164, 82, 58), mat=BRICK, n=7, h0=2.9, win=holes(1.7, 1.35, 0.95, 3.0, TENT), front=(0.04, -1.0), wide=0.7, streets=(), ground=(1.4, 3.0, TENT), sill0=0.9, band=((222, 212, 196), -0.24, 0.26, 0.04),
             slab=(0.35, 0.5, (104, 100, 96)), balc=[((0.04, -1.0), 0.05, 0.62, WHITE, 1.4, None), (E, 0.1, 0.9, WHITE, 1.3, None), (W, 0.1, 0.9, WHITE, 1.3, None)]),
    # south side
    19: dict(wall=(222, 206, 178), n=4, h0=4.4, win=holes(1.7, 1.5, 0.85, 3.0, TENT), front=(0.37, 0.93), streets=((0.93, -0.37), (-0.85, 0.52)), ground=(3.0, 3.0, ("vet_n", "vetrina_l", "vet_n")), slab=(0.35, 0.4, (206, 198, 180)),
             canopy=((0.37, 0.93), 3.7, 2.0, 0.6, (196, 188, 170)), balc=[((0.93, -0.37), 0.1, 0.6, (232, 224, 204), 1.2, None)], sign=[((0.93, -0.37), "fusto", 4.6, 0.8, 0.8, 3.4), ((0.37, 0.93), "fusto", 3.6, 0.7, 0.5, 3.85)]),
    23: dict(wall=(234, 234, 230), n=5, flat=302.4, h0=4.0, win=strip(2.0, 0.45, 2.4, 0.9, ("vetro_s", "vetro_s2")), front=NE, streets=(SE, NW), ground=(3.2, 3.0, ("vet_n", "vet_n", "vetrina_l")), slab=(0.4, 0.2, (218, 218, 212)),
             balc=[(NE, 0.05, 0.45, "vetro", 1.3, None), (NE, 0.55, 0.95, "vetro", 1.3, None)]),
    28: dict(wall=(222, 166, 140), n=4, h0=4.0, win=holes(1.05, 1.65, 0.75, 2.8, ("fin_m", "fin_m2")), front=NE, streets=(SE,), ground=(2.9, 2.9, ("vet_blu", "vet_blu", "arco")), plinth=(3.6, (138, 122, 110)), trim=(196, 140, 116),
             roof=(TILES, (190, 112, 80)), over=0.9, balc=[(NE, 0.12, 0.26, "rail", 0.9, None), (NE, 0.43, 0.57, "rail", 0.9, None), (NE, 0.74, 0.88, "rail", 0.9, None)], sign=[(NE, "estetica", 2.2, 0.6, 0.3, 2.4)]),
    30: dict(wall=(226, 142, 116), n=1, h0=3.4, win=holes(1.05, 1.7, 0.7, 2.8, FIN), front=(0.45, 0.89), streets=(), ground=(1.8, 2.8, FIN), sill0=0.8, shut=(150, 160, 146), trim=(238, 206, 184), roof=(TILES, (182, 108, 80)), over=0.8),
    34: dict(wall=(230, 176, 96), n=4, h0=3.8, pitch=3.0, win=holes(1.25, 1.35, 0.95, 2.7, ROLL), front=(0.53, 0.85), streets=(SE,), ground=(2.8, 3.0, ("vet_n", "mounirro", "vet_n")), slab=(0.35, 0.45, (208, 192, 160)),
             balc=[((0.53, 0.85), 0.04, 0.96, (236, 200, 140), 1.2, None)]),
    36: dict(wall=(150, 132, 120), n=6, h0=4.2, pitch=2.95, win=strip(1.5, 0.95, 1.9, 0.5, ("nas", "nas_b", "nas_c")), front=(0.53, 0.85), streets=(NW, SE), ground=(3.2, 3.4, ("vetrina_l", "port_g")), slab=(0.35, 0.2, (128, 116, 108)),
             canopy=((0.53, 0.85), 3.6, 2.4, 0.5, (40, 42, 46)), sign=[((0.53, 0.85), "scaramucca", 4.6, 0.55, 0.5, 3.62)]),
    39: dict(wall=(206, 160, 100), n=1, h0=3.0, win=holes(0.95, 1.5, 0.35, 3.8, ("scuro",)), front=(0.47, 0.88), wide=0.9, streets=(), ground=(1.3, 3.8, ("scuro",)), sill0=1.0, plinth=(0.6, (150, 138, 118)), roof=(TILES, (168, 112, 88)),
             over=0.7, sign=[((0.47, 0.88), "cart_a", 2.7, 1.9, 0.32, 1.5), ((0.47, 0.88), "cart_b", 2.7, 1.9, 0.72, 1.5), ((-0.86, 0.51), "cart_c", 2.0, 2.2, 0.35, 0.8)]),
    40: dict(wall=(228, 206, 160), n=3, h0=3.2, win=holes(1.0, 1.5, 0.85, 2.6, FIN), front=(0.49, 0.87), ground=(1.5, 2.6, FIN), sill0=0.9, shut=(120, 88, 62), roof=(TILES, (150, 106, 88)), over=0.7),        # guessed
    45: dict(wall=(150, 150, 148), n=5, h0=3.4, win=holes(1.0, 1.7, 0.6, 5.6, ("vetro_s", "vetro_s2")), front=(-0.74, 0.67), wide=0.9, streets=(), ground=(1.6, 5.4, ("vetro_s",)), sill0=0.9, slab=(0.3, 0.1, (168, 168, 166)),
             joints=(3.0, 5.6, (128, 128, 126)), by=[((0.74, -0.67), strip(2.2, 0.35, 2.2, 0.4, ("vetro_s", "vetro_s2")))], balc=[((0.74, -0.67), 0.1, 0.9, WHITE, 1.6, None)]),
    # after the bend, west side
    44: dict(wall=(236, 214, 74), n=2, h0=3.4, win=holes(1.0, 1.5, 0.85, 3.2, ("fin", "fin_b")), front=(0.94, -0.34), streets=(), ground=(1.5, 3.2, FIN), sill0=0.9, shut=(196, 200, 196), trim=(44, 46, 48), roof=(TILES, (120, 84, 72)), over=0.7,
             lesene=(99.0, 0.3, (44, 46, 48)), balc=[((0.94, -0.34), 0.55, 0.95, "rail", 1.2, None)]),
    **{k: dict(wall=(236, 208, 156), n=4, h0=3.6, win=holes(1.0, 1.65, 0.75, 2.7, ("fin", "fin_t")), front=EE, streets=(), ground=(1.8, 2.7, FIN), sill0=0.9, shut=(140, 120, 92), trim=(246, 232, 200), roof=(TILES, (184, 114, 84)), over=0.8,
               lesene=(99.0, 0.45, (246, 232, 200)), balc=[(EE, 0.3, 0.7, "rail", 1.0, None), ((-0.3, -0.95), 0.35, 0.65, "rail", 1.0, (1, 3))]) for k in (47, 48)},
    56: dict(wall=WHITE, n=5, h0=3.0, win=holes(1.9, 1.5, 0.85, 3.2, TENT), front=(0.97, -0.23), ground=(1.7, 3.2, TENT), sill0=0.8, slab=(0.3, 0.6, WHITE), balc=[((0.97, -0.23), 0.0, 1.0, WHITE, 1.5, None)]),
    57: dict(wall=(206, 140, 104), n=6, h0=3.0, win=holes(1.6, 1.4, 0.9, 2.9, ROLL), front=(0.88, -0.47), wide=0.75, ground=(1.4, 2.9, ROLL), sill0=0.9, slab=(0.35, 0.5, (150, 104, 82)),
             balc=[((0.88, -0.47), 0.08, 0.6, (120, 84, 66), 1.4, None)]),
    60: dict(wall=WHITE, n=4, h0=3.0, win=holes(2.0, 1.7, 0.6, 3.0, TENT), front=(0.72, -0.69), wide=0.7, ground=(1.7, 3.0, TENT), sill0=0.7, slab=(0.3, 0.8, WHITE), balc=[((0.72, -0.69), 0.0, 1.0, WHITE, 1.6, None)]),
    64: dict(wall=(212, 144, 92), n=5, h0=4.0, win=holes(1.5, 1.4, 0.9, 3.1, ROLL), front=(0.78, -0.62), ground=(2.2, 3.0, ("garage_g",)), slab=(0.3, 0.7, (232, 224, 208)), balc=[((0.78, -0.62), 0.32, 0.68, "vetro", 1.0, None)]),
    67: dict(wall=(214, 206, 188), n=0, h0=9, win=BLIND, front=(0.93, -0.37), ground=(2.3, 2.8, ("garage_g",)), slab=(0.4, 0.5, (226, 220, 204))),
    68: dict(wall=(206, 202, 190), n=4, h0=3.4, win=holes(2.0, 1.6, 0.7, 3.2, TENT), front=(0.93, -0.38), ground=(2.0, 3.2, TENT), sill0=0.6, slab=(0.3, 0.6, (206, 202, 190)), balc=[((0.93, -0.38), 0.0, 1.0, (214, 210, 198), 1.5, None)]),
    74: dict(wall=(228, 156, 122), n=3, h0=3.3, win=holes(1.0, 1.55, 0.8, 2.7, FIN), front=(0.94, -0.35), ground=(1.6, 2.7, FIN), sill0=0.9, shut=(124, 78, 58), trim=(238, 196, 170), roof=(TILES, (150, 96, 80)), over=0.9,
             balc=[((0.94, -0.35), 0.55, 0.95, "rail", 1.2, None), ((-0.34, -0.94), 0.05, 0.45, "rail", 1.2, None)]),
    75: dict(wall=(222, 222, 216), n=4, h0=3.0, win=holes(1.9, 1.6, 0.7, 3.0, TENT), front=(0.94, -0.34), ground=(1.7, 3.0, TENT), sill0=0.7, slab=(0.3, 0.7, WHITE), balc=[((0.94, -0.34), 0.0, 1.0, (206, 206, 200), 1.6, None),
             ((-0.34, -0.94), 0.0, 1.0, (206, 206, 200), 1.6, None)]),
    # east side
    49: dict(wall=(206, 202, 192), n=4, h0=3.6, win=holes(0.62, 2.1, 0.45, 2.3, ("lam",)), front=(-0.98, 0.22), wide=0.6, streets=((-0.92, 0.39), (-1.0, 0.03), (-0.99, -0.16)), ground=(2.3, 2.3, ("lam",)), sill0=0.4,
             by=[((0.48, 0.88), strip(2.0, 0.5, 2.0, 0.3, ("vetro_s",))), ((0.88, -0.47), strip(2.0, 0.5, 2.0, 0.3, ("vetro_s",)))], slab=(0.25, 0.05, (190, 186, 176))),
    51: dict(wall=(190, 96, 72), n=6, h0=3.4, win=holes(1.5, 1.4, 0.9, 3.0, ("nas_g", "nas_g2", "fin_r")), front=(-0.85, 0.53), wide=0.9, streets=(), ground=(2.2, 3.0, ("port_g", "vetrina_l")), band=((230, 226, 214), -0.4, 0.75, 0.05),
             slab=(0.35, 0.5, (230, 226, 214)), balc=[((0.85, -0.53), 0.05, 0.95, (230, 226, 214), 1.2, None)]),
    55: dict(wall=(150, 144, 136), n=6, h0=3.2, win=strip(1.55, 1.05, 1.8, 0.06, ("nas", "nas_b", "nas", "nas_c")), front=WW, streets=(EE,), ground=(2.0, 3.0, ("nas", "port_g")), slab=(0.3, 0.12, (128, 124, 118)),
             by=[((-0.3, -0.95), BLIND), ((0.3, 0.95), BLIND)]),
    59: dict(wall=(222, 214, 196), n=6, h0=3.0, win=holes(1.6, 1.4, 0.9, 3.0, ROLL), front=(-0.91, 0.41), wide=0.75, ground=(1.4, 3.0, ROLL), sill0=0.9, slab=(0.3, 0.4, WHITE), balc=[((-0.91, 0.41), 0.1, 0.9, WHITE, 1.2, None)]),   # guessed
    61: dict(wall=(202, 132, 88), n=6, h0=3.0, win=holes(0.95, 1.1, 1.1, 3.4, ROLL), front=(-0.92, 0.4), streets=(), ground=(1.2, 3.4, ROLL), sill0=1.0, slab=(0.3, 0.35, (150, 96, 68)),
             balc=[((0.92, -0.4), 0.05, 0.95, (176, 110, 76), 1.4, None), ((-0.4, -0.92), 0.55, 0.95, (176, 110, 76), 1.3, None)]),
    65: dict(wall=(206, 92, 62), n=3, h0=4.2, win=holes(1.1, 1.75, 0.8, 3.0, FIN), front=(-0.93, 0.37), streets=(), ground=(2.3, 3.0, FIN), sill0=0.9, trim=(226, 196, 160), quoins=(226, 196, 160), roof=(TILES, (176, 98, 72)), over=0.9),
    63: dict(wall=(206, 92, 62), n=3, h0=4.2, win=holes(1.1, 1.75, 0.8, 3.0, FIN), front=(0.93, -0.36), ground=(2.3, 3.0, FIN), sill0=0.9, trim=(226, 196, 160), roof=(TILES, (176, 98, 72)), over=0.9),
    69: dict(wall=(232, 172, 72), n=5, h0=3.4, win=holes(1.0, 1.5, 0.85, 2.7, FIN), front=(-0.93, 0.36), streets=(), ground=(1.5, 2.7, FIN), sill0=1.0, shut=(120, 82, 56), trim=(240, 214, 160), roof=(TILES, (150, 100, 82)), over=0.8),
    66: dict(wall=(66, 92, 196), n=4, h0=3.8, win=holes(1.2, 1.3, 0.95, 2.6, ("uff", "uff_b")), front=(0.96, -0.3), wide=0.75, streets=(), ground=(2.8, 2.8, ("vet_n", "vetrina_l")), slab=(0.35, 0.5, WHITE),
             balc=[((-0.37, -0.93), 0.1, 0.9, (206, 208, 208), 1.4, None), (EE, 0.1, 0.9, "vetro", 1.4, None), ((0.41, 0.91), 0.1, 0.9, (206, 208, 208), 1.3, None)]),
    70: dict(wall=(74, 98, 196), n=4, h0=4.2, win=holes(2.2, 1.7, 0.6, 3.3, TENT), front=(0.96, -0.3), wide=0.8, streets=((-0.06, -1.0),), ground=(3.2, 3.2, ("vet_n", "vetrina_l", "vet_n")), slab=(0.35, 0.5, (178, 180, 180)),
             balc=[((0.96, -0.3), 0.0, 1.0, (168, 170, 172), 1.5, None), ((-0.06, -1.0), 0.0, 1.0, (168, 170, 172), 1.5, None)], sign=[((0.96, -0.3), "febalkasa", 3.6, 0.7, 0.2, 3.5), ((0.96, -0.3), "narchi", 2.6, 0.7, 0.75, 3.5)]),
    72: dict(wall=(232, 212, 140), n=3, h0=4.4, pitch=3.1, win=strip(1.35, 1.0, 1.9, 0.6, ("nas", "nas_b", "nas")), front=(-0.99, 0.11), streets=((0.11, 0.99), (-0.11, -0.99)), ground=(2.8, 2.8, ("vet_n", "vetrina_l", "vet_n")), slab=(0.35, 0.25, (226, 214, 170)),
             canopy=((-0.99, 0.11), 3.4, 1.5, 1.3, (150, 86, 52)), balc=[((0.99, -0.11), 0.05, 0.95, (222, 180, 130), 1.3, None)]),
    73: dict(wall=(222, 206, 160), n=1, h0=4.2, pitch=3.0, win=strip(1.3, 1.0, 1.9, 0.6, ("nas", "nas_b")), front=(-0.99, -0.16), streets=(), ground=(2.8, 2.8, ("vet_n", "vetrina_l")), slab=(0.35, 0.3, (150, 86, 52)),
             canopy=((-0.99, -0.16), 3.4, 1.6, 1.2, (150, 86, 52)), sign=[]),
    77: dict(wall=(226, 200, 170), n=3, h0=3.4, win=holes(1.0, 1.6, 0.8, 2.5, FIN), front=(-0.99, -0.14), ground=(1.7, 2.5, FIN), sill0=0.9, shut=(112, 82, 66), trim=(238, 224, 200), roof=(TILES, (142, 98, 84)), over=0.9),
    # Via San Gottardo, west side
    84: dict(wall=(236, 236, 232), n=6, h0=3.0, win=holes(1.9, 1.6, 0.7, 3.1, TENT), front=(0.96, -0.28), ground=(1.8, 3.1, TENT), sill0=0.7, slab=(0.3, 0.7, WHITE), balc=[((0.96, -0.28), 0.0, 1.0, WHITE, 1.5, None)]),
    86: dict(wall=(222, 160, 146), n=3, h0=3.0, win=holes(1.6, 1.4, 0.9, 3.0, ("fin_m", "fin_m2")), front=(0.96, -0.29), ground=(1.4, 3.0, ("fin_m",)), sill0=0.9, slab=(0.3, 0.8, (104, 74, 62))),
    90: dict(wall=(222, 164, 150), n=2, h0=3.2, win=holes(1.3, 1.5, 0.85, 2.9, ("fin_m", "fin_m2")), front=(0.72, -0.69), ground=(1.5, 2.9, ("fin_m",)), sill0=0.9, shut=(96, 66, 52), roof=(TILES, (124, 84, 72)), over=0.9,
             balc=[((0.72, -0.69), 0.25, 0.75, (150, 104, 88), 1.3, None)]),
    93: dict(wall=(232, 226, 210), n=2, h0=3.0, win=holes(1.0, 1.5, 0.85, 2.7, FIN), front=(0.61, -0.79), ground=(1.5, 2.7, FIN), sill0=0.9, shut=(90, 104, 86), roof=(TILES, (150, 104, 86)), over=0.8),
    101: dict(wall=(240, 234, 216), n=2, h0=3.0, win=holes(0.95, 1.4, 0.9, 2.6, FIN), front=(0.9, -0.43), ground=(1.4, 2.6, FIN), sill0=0.9, shut=(126, 74, 58), roof=(TILES, (132, 92, 78)), over=0.8,
              balc=[((0.9, -0.43), 0.1, 0.55, "rail", 1.2, None)]),
    **{k: dict(wall=(156, 66, 50), mat=BRICK, n=6, h0=3.2, win=holes(1.5, 1.6, 0.8, 2.9, TENT), front=(0.92, -0.39), wide=0.9, streets=(), ground=(1.8, 2.9, TENT), sill0=0.8, band=((222, 214, 200), -0.24, 0.24, 0.04),
               slab=(0.35, 0.7, (228, 222, 210)), balc=[((0.92, -0.39), 0.02, 0.56, (222, 216, 204), 1.5, None), ((-0.39, -0.92), 0.3, 0.98, (222, 216, 204), 1.4, None), ((0.39, 0.92), 0.02, 0.5, (222, 216, 204), 1.4, None)]) for k in (102, 106, 108, 110)},
    # east side
    92: dict(wall=(236, 214, 204), n=3, h0=3.4, win=holes(1.0, 1.6, 0.8, 2.7, FIN), front=(-0.56, 0.83), ground=(1.6, 2.7, FIN), sill0=0.9, shut=(150, 156, 150), trim=(246, 236, 228), quoins=(246, 236, 228), roof=(TILES, (150, 100, 84)), over=0.8),
    94: dict(wall=(240, 208, 110), n=2, h0=3.7, win=holes(1.0, 1.6, 0.8, 2.6, FIN), front=(-0.59, 0.81), streets=(), ground=(1.7, 2.6, FIN), sill0=0.9, trim=(214, 176, 92), lesene=(6.0, 0.35, (222, 186, 100)), plinth=(1.1, (172, 164, 148)),
             roof=(TILES, (140, 98, 82)), over=0.8),
    98: dict(wall=(222, 214, 200), n=1, h0=2.6, win=holes(0.9, 1.0, 0.9, 2.6, FIN), front=(-0.59, 0.81), streets=(), ground=(1.2, 2.6, FIN), sill0=0.9, roof=(TILES, (150, 104, 86)), over=0.5),
    99: dict(wall=(206, 200, 184), n=2, h0=3.4, win=strip(1.5, 0.95, 2.2, 0.5, ("nas", "nas_b")), front=(-0.59, 0.81), wide=0.9, streets=((-0.81, -0.59),), ground=(2.4, 3.0, ("port_g", "nas")), slab=(0.35, 0.3, CONCRETE)),     # guessed
    103: dict(wall=(212, 204, 188), n=4, h0=3.0, win=holes(1.2, 1.4, 0.9, 2.9, ROLL), front=(0.89, -0.45), ground=(1.4, 2.9, ROLL), sill0=0.9, slab=(0.3, 0.2, CONCRETE)),
    109: dict(wall=(206, 192, 166), n=6, h0=3.0, win=holes(1.5, 1.4, 0.9, 3.0, ("nas_g", "nas_g2")), front=(-0.98, 0.21), wide=0.7, streets=(), ground=(1.4, 3.0, TENT), sill0=0.9, slab=(0.35, 0.15, (196, 182, 156)),
              balc=[((-0.98, 0.21), 0.02, 0.45, (196, 182, 156), 1.1, None), ((-0.51, 0.86), 0.05, 0.4, (196, 182, 156), 1.1, None)]),
    107: dict(wall=(222, 216, 202), n=6, h0=3.4, win=holes(1.6, 1.5, 0.85, 3.0, TENT), front=(-0.95, 0.3), wide=0.8, ground=(1.6, 3.0, TENT), sill0=0.8, slab=(0.3, 0.4, WHITE), balc=[((-0.85, -0.52), 0.05, 0.95, WHITE, 1.3, None)]),   # guessed
    111: dict(wall=(226, 220, 208), n=6, h0=3.0, win=holes(1.3, 1.45, 0.9, 2.9, ("uff", "uff_b")), front=(0.23, 0.97), streets=(), ground=(1.4, 2.9, ("uff",)), sill0=0.9, slab=(0.45, 0.5, (150, 146, 138)), joints=(3.0, 2.9, (204, 198, 186)),
              balc=[((-0.98, 0.22), 0.55, 0.95, (222, 216, 204), 1.3, None)]),
    # drawn by the classes below; the rows give their colours and plain sides
    71: dict(wall=(150, 88, 66), n=4, h0=3.6, win=strip(2.2, 0.45, 1.25, 0.1, ("blu", "blu_b", "blu")), front=(0.94, -0.35), streets=((-0.34, -0.94), (0.34, 0.94)), ground=(3.0, 2.6, ("vet_n",)), piers=(4.6, 0.6, (164, 98, 74)),
             slab=(0.6, 0.35, (164, 98, 74)), sign=[((0.94, -0.35), "ann", 2.4, 3.0, 0.3, 8.4)]),
    76: dict(wall=(120, 122, 118), n=2, h0=4.6, win=strip(0.7, 2.0, 3.0, 0.4, ("nas",)), front=(-0.99, -0.14), streets=((-0.13, 0.99),), ground=(3.4, 3.0, ("vet_n", "vetrina_l", "vet_n")), slab=(0.35, 0.1, (92, 94, 92))),
    78: dict(wall=(66, 68, 72), n=6, h0=2.6, win=strip(1.75, 0.95, 2.1, 0.12, ("scura", "scura_b", "scura")), front=(0.96, -0.27), ground=(2.0, 2.4, ("scura",)), sill0=0.4),
    80: dict(wall=(30, 31, 34), n=4, h0=4.0, win=BLIND, front=(-1.0, 0.08), streets=(), ground=(3.0, 3.0, ("ambra_v",))),
    81: dict(wall=(30, 31, 34), n=5, h0=4.6, win=BLIND, front=(-1.0, 0.08), streets=(), ground=(3.4, 3.0, ("ambra_v",))),
    89: dict(wall=(206, 196, 178), n=0, h0=9, win=BLIND, front=(0.29, 0.96), ground=(0, 0, ()), roof=(TILES, (188, 108, 76)), over=0.5, plinth=(0.8, (150, 144, 132))),
    87: dict(wall=(214, 202, 180), n=1, h0=3.4, win=holes(0.8, 1.2, 0.8, 3.2, FIN), front=(0.29, 0.96), ground=(1.1, 3.2, FIN), sill0=1.0, roof=(TILES, (188, 108, 76)), over=0.5, plinth=(0.8, (150, 144, 132))),
    95: dict(wall=(206, 190, 160), n=5, h0=4.2, win=strip(1.15, 1.0, 2.2, 0.05, ("scura", "scura_b", "scura")), front=(0.14, -0.99), wide=0.8, streets=(), ground=(2.4, 2.4, ("scura",)), sill0=0.6, slab=(0.8, 0.3, (190, 174, 146)),
             by=[((0.92, 0.4), strip(1.15, 1.0, 2.4, 0.05, ("scura", "scura_b")))], band=((190, 174, 146), -0.5, 0.5, 0.25)),
    96: dict(wall=(232, 162, 122), n=3, h0=4.1, win=holes(1.1, 1.85, 0.75, 3.0, ("fin", "fin_t")), front=(-0.31, 0.95), streets=(), ground=(1.8, 3.0, FIN), sill0=1.1, shut=(112, 132, 108), trim=(242, 200, 164), quoins=(242, 200, 164),
             hood=(242, 200, 164), plinth=(0.9, (176, 164, 146)), roof=(TILES, (176, 110, 84)), over=1.0),
    97: dict(wall=(232, 222, 198), n=5, h0=3.2, win=holes(1.1, 1.5, 0.85, 2.7, ROLL), front=(0.35, -0.94), wide=0.6, streets=((0.08, -1.0),), ground=(1.4, 2.7, ROLL), sill0=0.9, plinth=(2.7, (150, 122, 104)), roof=(TILES, (120, 84, 74)), over=0.9),
    100: dict(wall=(214, 214, 208), n=0, h0=9, win=BLIND, front=(-0.89, 0.45), wide=0.7, streets=(), ground=(3.0, 3.4, ("port_g", "vetrina_l", "hall")), slab=(0.6, 0.2, (232, 232, 228))),
    104: dict(wall=(206, 198, 178), n=0, h0=9, win=BLIND, front=(-0.89, 0.45), ground=(2.9, 3.0, ("vetrina_l", "vet_n", "vetrina")), slab=(0.5, 0.2, (232, 232, 228)), by=[((0.89, -0.45), strip(1.4, 0.9, 2.0, 0.4, ("nas", "nas_b")))]),
}


# OpenStreetMap draws these up to 5 m off the survey's roofs, some of them on the carriageway: dati/via_zurigo_case.json has them moved (by hand, against
# the surface model); here the old outlines, so that the old houses go whole. 19: its low shop hall too, 81: the light
# canopy on posts before it.
MOVED = {
    4: [(6713.16, 2327.53), (6728.32, 2325.18), (6726.73, 2314.27), (6710.82, 2314.98)],
    6: [(6698.59, 2329.69), (6713.16, 2327.53), (6710.82, 2314.98), (6695.7, 2315.54), (6695.99, 2320.56), (6697.15, 2320.58)],
    9: [(6673.59, 2356.31), (6680.16, 2360.43), (6689.76, 2358.37), (6687.87, 2345.9), (6685.5, 2345.79), (6672.62, 2347.75)],
    10: [(6672.62, 2347.75), (6671.1, 2337.85), (6683.97, 2335.89), (6685.5, 2345.79)],
    13: [(6628.07, 2315.4), (6655.87, 2309.94), (6653.4, 2297.39), (6652.58, 2297.43), (6651.18, 2289.57), (6649.48, 2289.93), (6648.86, 2286.58), (6642.31, 2287.18), (6641.48, 2288.08), (6641.16, 2289.19), (6642.69, 2297.96), (6627.66, 2301.05), (6628.12, 2302.65), (6625.64, 2303.13), (6625.96, 2303.86), (6627.13, 2308.71)],
    22: [(6572.07, 2359.34), (6579.61, 2355.42), (6572.23, 2341.34), (6564.7, 2345.27)],
    23: [(6546.81, 2330.76), (6555.66, 2345.38), (6574.18, 2334.25), (6565.33, 2319.63)],
    25: [(6565.25, 2362.89), (6572.07, 2359.34), (6564.7, 2345.27), (6557.88, 2348.81)],
    40: [(6445.73, 2377.98), (6456.65, 2371.81), (6448.1, 2356.79), (6437.18, 2362.96)],
    66: [(6296.63, 2196.76), (6299.83, 2197.01), (6305.1, 2194.65), (6299.94, 2180.79), (6298.88, 2178.07), (6288.09, 2182.4), (6292.94, 2192.48)],
    81: [(6224, 2018), (6235, 2018), (6235, 2036.5), (6226, 2036.5)],
    19: [(6549, 2342.5), (6589, 2319.5), (6586, 2310), (6548, 2330)],
}
# What the outlines would cut in two: low annexes and strips of wall of the old houses that reached beyond them (found by comparing the zone before and
# after: pieces that lost only some of their triangles). They go whole with the house beside them.
RESTS = {
    4: [[(6725.1, 2329.3), (6717.1, 2330.4), (6716.8, 2333.4), (6717.4, 2333.7), (6727.4, 2332.3), (6727.5, 2331.4)]],
    6: [[(6689.5, 2328.7), (6689.8, 2329.4), (6695.5, 2328.9), (6696, 2335.1), (6690.3, 2335.6), (6690.2, 2336.4), (6696.8, 2335.8), (6696.2, 2328.1)]],
    10: [[(6682.4, 2334), (6681.6, 2334), (6681.7, 2335.7), (6676.5, 2336.4), (6676.3, 2337.1), (6681.9, 2336.5), (6682, 2337.3), (6682.7, 2337.4)]],
    13: [[(6641.1, 2284.4), (6641.8, 2282.9), (6649.8, 2281.2), (6650.6, 2284.5), (6652.7, 2284.8), (6654.8, 2297), (6653.3, 2297.2), (6649.2, 2288), (6642.2, 2286)]],
    20: [[(6586, 2336.6), (6578.7, 2339.1), (6579.9, 2350.2), (6586, 2350.2)], [(6586, 2352.6), (6579.3, 2352.9), (6580.1, 2360.1), (6586, 2359.8)]],
    21: [[(6584.4, 2375.5), (6583.6, 2376.2), (6584.4, 2379.9), (6590.7, 2378.5), (6590.8, 2376)]],
    23: [[(6588.7, 2320.1), (6557, 2339.2), (6557, 2340.3), (6557.8, 2340.4), (6589.1, 2321.5), (6589.4, 2320.8)]],
    30: [[(6519, 2345.9), (6518.2, 2347.1), (6520.7, 2352.1), (6522.1, 2352.1), (6522.1, 2351.3)]],
    34: [[(6495.6, 2343.4), (6495.2, 2343.9), (6499.1, 2353.4), (6501.2, 2358.1), (6501.9, 2358.1), (6502, 2357.8), (6496.2, 2343.6)]],
    35: [[(6505.4, 2397.8), (6505, 2397.8), (6501.5, 2400.7), (6507, 2407.9), (6506.3, 2408.5), (6506.7, 2408.9), (6511.3, 2405.5), (6502.7, 2400.7), (6505.6, 2398.5)]],
    36: [[(6459.8, 2349.6), (6461.8, 2349.4), (6473.9, 2371.3), (6473.1, 2371.6)], [(6488.3, 2375.9), (6480.3, 2380.8), (6480.4, 2381.4), (6480.8, 2381.5), (6488.6, 2376.6)]],
    37: [[(6490.5, 2406), (6499.5, 2406), (6499.5, 2415.8), (6490.5, 2415.8)], [(6491.3, 2406.5), (6490.8, 2406.9), (6491.1, 2407.4), (6498.3, 2415.4), (6498.7, 2415.4), (6498.9, 2414.8)], [(6485.1, 2412), (6484.7, 2412.7), (6492.7, 2421.6), (6499, 2427.9), (6499.4, 2427.9), (6499.5, 2427.5)], [(6499.9, 2427.7), (6499.4, 2428.5), (6504.9, 2434.5), (6505.6, 2434.3), (6505.6, 2433.8)], [(6513.3, 2417.6), (6512.3, 2419.7), (6512.9, 2420.2), (6514, 2418.2)]],
    41: [[(6485.9, 2436.9), (6485.9, 2438), (6499.4, 2439.5), (6500.3, 2439), (6500.3, 2437.4)]],
    55: [[(6351.7, 2272.8), (6350.2, 2273.2), (6352.9, 2282.8), (6355, 2282.5), (6355, 2281.8), (6352.3, 2273.2)]],
    59: [[(6360.1, 2223.3), (6358.9, 2224.1), (6362, 2230.8), (6362.4, 2230.9), (6363.4, 2230.2)]],
    60: [[(6301.3, 2231.1), (6298.3, 2233.9), (6298.5, 2234.5), (6298.9, 2234.5), (6301.7, 2231.8)], [(6309.4, 2240.5), (6306, 2243.7), (6306.3, 2244.3), (6306.7, 2244.3), (6309.9, 2241.2)]],
    68: [[(6256, 2182.8), (6255.5, 2183.3), (6267.8, 2213.7), (6268.2, 2213.8), (6268.4, 2213.4)]],
    70: [[(6296.2, 2154.9), (6282, 2156.3), (6282, 2157.2), (6289, 2159.7), (6296.2, 2158.1)]],
    72: [[(6285.3, 2133.3), (6291.9, 2132.7), (6292.2, 2137.3), (6292.9, 2137.5), (6293.1, 2130.2), (6293.6, 2130.2), (6294.4, 2137.1), (6295.2, 2137.1), (6294.4, 2129.5), (6293.1, 2129.3), (6293, 2116.8), (6296.5, 2117.4), (6296.8, 2117.2), (6299.8, 2098), (6299.6, 2097.7), (6295.6, 2097.3), (6296, 2116.4), (6293.1, 2116), (6292.2, 2116.3), (6286.5, 2130.1), (6283.7, 2130.5), (6283.9, 2131.2), (6286.1, 2131)]],
    75: [[(6193.5, 2135.2), (6193, 2135.7), (6194.6, 2140.1), (6194.9, 2140.3), (6195.4, 2139.8)], [(6196.6, 2143.6), (6196, 2144.1), (6197.6, 2148.4), (6197.9, 2148.6), (6198.4, 2148.1)], [(6218.3, 2126.2), (6217.7, 2126.7), (6219.4, 2131.3), (6219.8, 2131.5), (6220.2, 2131)], [(6221.3, 2134.6), (6220.8, 2135.1), (6222.4, 2139.5), (6222.7, 2139.7), (6223.2, 2139.2)]],
    92: [[(6162.6, 1920.5), (6161.8, 1921.2), (6159.7, 1926.6), (6161.6, 1928.2), (6163.8, 1927.7), (6166.3, 1923.8), (6165.9, 1922.6)]],
    106: [[(6017.1, 1885.3), (6004.6, 1891.2), (6005.4, 1893.5), (6019, 1888.2), (6018.9, 1886.8)]],
    109: [[(6052.4, 1840.6), (6052.1, 1840.9), (6053.4, 1851), (6054.9, 1851.1), (6055.4, 1850.5), (6052.7, 1840.8)]],
    110: [[(5994.3, 1853.4), (5992.7, 1854), (5992.7, 1854.5), (5994.5, 1854)], [(5991.4, 1853.4), (5988.5, 1854.8), (5989.2, 1856.6), (5992.3, 1855.3)], [(6001.3, 1850.3), (5995.2, 1853), (5995.8, 1854.9), (6002.2, 1852.2)]],
    111: [[(6013.6, 1790.4), (6008.1, 1791.7), (6008, 1792.3), (6008.4, 1792.5), (6013.7, 1791.2), (6013.9, 1790.9)]],
}


class Casa(_Casa):
    """One row of ROWS. n may be missing: then the storeys are counted."""
    V, F, ROWS = ZURIGO, ZURIGO.frame, ROWS
    ZLO, ZHI = 270.0, 372.0

    def __init__(self):
        super().__init__()
        self.q = dict(self.q)
        if self.N in MOVED:
            self.OLD = [*self.OLD, uv(*MOVED[self.N])]
        self.OLD = [*self.OLD, *(uv(*p) for p in RESTS.get(self.N, ()))]

    def openings(self, s, g, main):
        """The shops of a row differ: every window or two another one."""
        out = super().openings(s, g, main)
        return [(o, SHOPS[(self.N * 5 + i // 2 * 3 + int(s.L)) % len(SHOPS)] if c in ("vetrina", "vetrina_l", "vet_n") and o.area > 5 else c) for i, (o, c) in enumerate(out)]

    def balconies(self, m, d, A, s, a, b, kind, out, which, g, top):
        if kind != "vetro":
            return super().balconies(m, d, A, s, a, b, kind, out, which, g, top)
        for z in self.storeys()[3:3 + self.q["n"]]:               # glass before the slabs
            if g + 2.4 < z and z + 2.0 < top:
                s.box(m, a, b, z - 0.15, z + 0.05, pl((232, 232, 228)), out)
                cz.sk.rail(m, d, [tuple(s.uv(x, o)) for x, o in ((a + 0.04, 0.05), (a + 0.04, out - 0.05), (b - 0.04, out - 0.05), (b - 0.04, 0.05))], z + 0.05, 0.95, (188, 194, 196),
                           glass="railglass", A=A, post=1.6)

    def dress(self, m, d, A, s, shape, ops, g, main):
        """Corner stones and hoods only where the wall is: a house with a lower wing has them on both heights."""
        q, self.q = self.q, {k: v for k, v in self.q.items() if k not in ("quoins", "hood")}
        try:
            super().dress(m, d, A, s, shape, ops, g, main)
        finally:
            self.q = q
        if s.L < 0.6 or not self.free(s):
            return
        if "quoins" in q and s.L > 4 and shape.bounds[3] > g + 3:
            for i, z in enumerate(np.arange(g + 0.4, shape.bounds[3] - 0.5, 0.5)):
                w = 0.62 if i % 2 else 0.42
                for a in (0.0, s.L - w):
                    b = box(a, z + 0.03, a + w, z + 0.47)
                    if shape.buffer(0.05).contains(b):
                        s.panel(d, PLASTER, b, pl(q["quoins"]), 0.02)
        if "hood" in q and self.level(0) is not None:
            for o, c in ops:
                x0, z0, x1, z1 = o.bounds
                if c in FIN and self.level(0) < z0 < self.level(0) + 2.5 and shape.contains(box(x0 - 0.2, z0, x1 + 0.2, z1 + 0.7)):
                    pediment(d, s, (x0 + x1) / 2, z1 + 0.14, x1 - x0 + 0.5, q["hood"], "tri" if int(x0) % 2 else "arc")

    def upper(self, m, d, A, s, shape, mat):
        """The storeys over a lower roof have their balconies too."""
        super().upper(m, d, A, s, shape, mat)
        for v, a, b, kind, out, which in self.q.get("balc", ()):
            if self.look(s, v) > self.q.get("wide", 0.8) and s.L > 4 and np.ptp(shape.bounds[1::2]) > 4:
                self.balconies(m, d, A, s, a * s.L, b * s.L, kind, out, which, shape.bounds[1] - 1.8, shape.bounds[3])


# ------------------------------------------------------------------ houses with something of their own
class Mattoni(Casa):
    """35, Via Zurigo 12: the brick villa with yellow corners, before it the porch on pillars with the balcony on it."""
    N = 35

    def dress(self, m, d, A, s, shape, ops, g, main):
        super().dress(m, d, A, s, shape, ops, g, main)
        yellow = (226, 188, 104)
        if not self.free(s) or s.L < 2:
            return
        z = self.level(0) or g + 4
        s.box(d, 0, s.L, z - 0.16, z + 0.1, pl(yellow), 0.09)
        if self.look(s, (-0.62, -0.78)) > 0.95 and 3.5 < s.L < 6.5:
            out = 1.9
            for x in (0.25, s.L / 2, s.L - 0.25):
                u, v = s.uv(x, out - 0.22)
                m.box(PLASTER, u - 0.17, u + 0.17, v - 0.17, v + 0.17, self.g(u, v) - 0.3, z - 0.05, pl(yellow), skip=("-z",))
            self.slab_out(m, s, 0, s.L, z - 0.05, 0.22, out, yellow)
            cz.sk.rail(m, d, [tuple(s.uv(x, o)) for x, o in ((0.06, 0.05), (0.06, out - 0.08), (s.L - 0.06, out - 0.08), (s.L - 0.06, 0.05))], z + 0.17, 0.95, IRON, post=1.6)


class Pilastri(Casa):
    """34, Via Zurigo 17: concrete pillars that lean out to the street under the first storey."""
    N = 34

    def dress(self, m, d, A, s, shape, ops, g, main):
        super().dress(m, d, A, s, shape, ops, g, main)
        if self.look(s, (0.53, 0.85)) < 0.9 and self.look(s, SE) < 0.9 or s.L < 6 or not self.free(s):
            return
        z = self.gmax + 3.35
        n = max(2, round(s.L / 3.4))
        for i in range(n + 1):
            x = min(max(i * s.L / n, 0.2), s.L - 0.2)
            low = self.g(*s.uv(x, 0.4))
            Q = [(0.0, low - 0.3), (0.28, low - 0.3), (0.95, z), (0.0, z)]
            for q in (1, -1):
                m.face(SMOOTH, *[s.P(x + q * 0.16, h, o) for o, h in Q], (*(q * s.d), 0), hue(SMOOTH, (150, 144, 134)), 2.0)
            m.face(SMOOTH, s.P(x - 0.16, Q[1][1], Q[1][0]), s.P(x + 0.16, Q[1][1], Q[1][0]), s.P(x + 0.16, z, 0.95), s.P(x - 0.16, z, 0.95), (*s.n, -0.2), hue(SMOOTH, (168, 160, 148)), 2.0)
        self.slab_out(m, s, 0, s.L, z, 0.35, 1.0, (222, 190, 140))


class Edera(Casa):
    """29, Via Zurigo 10: ivy over the corner towards the bend, up to the eaves."""
    N = 29

    def dress(self, m, d, A, s, shape, ops, g, main):
        super().dress(m, d, A, s, shape, ops, g, main)
        if not main and self.look(s, NW) < 0.9:
            return
        rng = np.random.default_rng(29)
        x0, x1 = (0.0, s.L * 0.36) if main else (s.L * 0.45, s.L)
        top = shape.bounds[3]
        cut = shapely.unary_union([o for o, _ in ops]).buffer(0.08) if ops else Polygon()
        leaf = []
        for z in np.arange(g + 3.0, top - 0.8, 0.75):
            k = 1.0 - 0.45 * (z - g) / (top - g)
            a, b = (x0, x0 + (x1 - x0) * k * rng.uniform(0.8, 1.1)) if main else (x1 - (x1 - x0) * k * rng.uniform(0.8, 1.1), x1)
            leaf.append(box(max(a, 0), z, min(b, s.L), z + 0.8))
        for i, q in enumerate(leaf):
            c = tuple(int(v * rng.uniform(0.85, 1.15)) for v in (112, 122, 44))
            q = q.difference(cut).intersection(shape)
            if not q.is_empty:
                s.plate(d, q, c, 0.0, 0.16 + 0.05 * (i % 3), "mp_kit_leaf")


class Curva(Casa):
    """30, Via Zurigo 13: the low salmon villa with the curved gable over the middle of its front."""
    N = 30

    def dress(self, m, d, A, s, shape, ops, g, main):
        super().dress(m, d, A, s, shape, ops, g, main)
        if main and s.L > 6:
            top = shape.bounds[3]
            for r, q in ((s, 0.0), (Side(s.b, s.a), -0.3)):
                r.panel(m, PLASTER, arch(s.L / 2, top - 0.4, 3.6, 2.0, rise=1.1, n=10), self.wall if hasattr(self, "wall") and not isinstance(self.wall, tuple) else pl(self.WALL), 0.06 if q == 0 else 0.26)
            g_ = arch(s.L / 2, top - 0.4, 3.6, 2.0, rise=1.1, n=10)
            s.plate(d, g_.buffer(0.14, join_style="mitre").difference(g_).intersection(box(-9, top - 0.3, 99, top + 9)), pl((238, 206, 184)), -0.3, 0.12)


class Scatola(Casa):
    """71, Via Zurigo 46: the brown-red frame with dark blue glass set back between its pillars."""
    N = 71

    def dress(self, m, d, A, s, shape, ops, g, main):
        super().dress(m, d, A, s, shape, ops, g, main)
        if s.L < 6 or not self.free(s):
            return
        for z in self.storeys()[3:3 + self.q["n"]]:
            s.box(d, 0, s.L, z - 0.3, z + 0.35, pl((150, 88, 66)), 0.14)
        x = np.arange(0.5, s.L, 1.55)
        for a in x:
            s.box(d, a - 0.05, a + 0.05, self.gmax + 3.4, self.eaves - 1.2, (52, 60, 74), 0.1, -0.05, METAL)


class Magazzino(Casa):
    """76: the storage house: a grey hall, before it the copper-coloured canopy with its corner cut off, the name on the roof."""
    N = 76

    def dress(self, m, d, A, s, shape, ops, g, main):
        super().dress(m, d, A, s, shape, ops, g, main)
        if not main:
            return
        z, cop = self.gmax + 4.0, (206, 128, 66)
        a, b, out = 0.0, s.L * 0.8, 4.2
        P = [s.uv(a), s.uv(a, out), s.uv(b - 3.0, out), s.uv(b, 0.6), s.uv(b)]
        m_flat(m, METAL, Polygon(P), z + 1.05, (96, 98, 96), 1.0)
        m_flat(m, METAL, Polygon(P), z, (112, 84, 62), 1.0, up=False)
        for p, q in zip(P[:-1], P[1:]):
            t = Side(q, p) if Side(p, q).n @ (np.mean(P, 0) - p) > 0 else Side(p, q)
            t.panel(m, METAL, box(0, z, t.L, z + 1.05), cop, 0.0)
            for x in np.arange(0.6, t.L, 0.6):
                t.panel(d, METAL, box(x, z, x + 0.02, z + 1.05), (150, 90, 46), 0.01)
            if t.L > 8:
                self.letters(d, A, t, "depositi", t.L / 2, z + 0.3, min(9.0, t.L - 1), 0.5, 0.03)
        for x, o in ((0.4, out - 0.5), (b - 4.0, out - 0.5)):
            u, v = s.uv(x, o)
            m.tube(METAL, [m.F.W(u, v, self.g(u, v) - 0.2), m.F.W(u, v, z)], 0.09, (70, 72, 74), 8)
        x = s.L * 0.32
        t = Side(s.uv(x - 4.5, 0.4), s.uv(x + 4.5, 0.4))
        zt = max(shape.bounds[3], z + 1.4) + 0.1
        t.fill(d, A, "casafortezza", box(0, zt, 9.0, zt + 3.4), 0.0, "mp_kit_cut")
        for q in (1.0, 4.5, 8.0):
            t.box(d, q - 0.04, q + 0.04, zt - 0.8, zt + 2.2, (90, 92, 94), -0.06, -0.14, METAL)


class Angolo(Casa):
    """72 and 73: over the shops a band of brown boards goes round the cream office, further on it carries the shop's name."""
    N = 73

    def dress(self, m, d, A, s, shape, ops, g, main):
        super().dress(m, d, A, s, shape, ops, g, main)
        if main:
            self.letters(d, A, s, "setola", s.L * 0.5, self.gmax + 3.62, 4.4, 0.75, 1.64)


class Fasce(Casa):
    """78, Salita Ines Bolla 2: six storeys of dark glass behind bands of concrete that go round the six corners."""
    N = 78

    def draw(self, m, d, A):
        super().draw(m, d, A)
        c = hue(SMOOTH, (150, 150, 148))
        base = Polygon(self.P)
        out = np.array(shapely.geometry.polygon.orient(base.buffer(1.25, join_style="mitre")).exterior.coords)
        for z in [*self.storeys()[3:3 + self.q["n"]], self.eaves - 0.15]:
            for a, b in zip(out[:-1], out[1:]):
                s = Side(a, b)
                s.panel(m, SMOOTH, box(0, z - 0.3, s.L, z + 0.72), c, 0.0, 2.0)
                Side(b, a).panel(m, SMOOTH, box(0, z - 0.3, s.L, z + 0.72), c, -0.18, 2.0)
            ring = base.buffer(1.25, join_style="mitre").difference(base.buffer(-0.1, join_style="mitre"))
            m_flat(m, SMOOTH, ring, z, c, 2.0)
            m_flat(m, SMOOTH, ring, z - 0.3, hue(SMOOTH, (118, 118, 116)), 2.0, up=False)
            m_flat(m, SMOOTH, base.buffer(1.25, join_style="mitre").difference(base.buffer(1.07, join_style="mitre")), z + 0.72, c, 2.0)


class Ambra(Casa):
    """80 and 81, the Centro Bettydo: a grid of black steel, in it panes of amber glass over panes of dark green."""
    H = 1.62

    def openings(self, s, g, main):
        if s.L < 1.2:
            return []
        n = max(1, round(s.L / 1.75))
        w = s.L / n
        top = min(self.roof.near(s, x) or 1e9 for x in (0.3, s.L / 2, s.L - 0.3))
        out, low = [], g + 0.35
        k = max(1, int((top - low - 0.5) / self.H))
        for j in range(k):
            z = top - 0.55 - (j + 1) * self.H
            for i in range(n):
                c = ("ambra", "ambra_b")[(i * 5 + j) % 3 == 0] if j % 2 == 0 else ("verde", "verde_b")[(i * 3 + j) % 4 == 0]
                out.append((box(i * w + 0.07, z + 0.07, (i + 1) * w - 0.07, z + self.H - 0.07), c))
        return out

    def dress(self, m, d, A, s, shape, ops, g, main):
        if s.L < 1.2 or not self.free(s):
            return
        for x in {round(o.bounds[0], 2) for o, _ in ops}:
            s.box(d, x - 0.12, x - 0.02, max(g, shape.bounds[1]), shape.bounds[3] - 0.1, (24, 25, 28), 0.16, 0.0, METAL)

    def upper(self, m, d, A, s, shape, mat):
        g = shape.bounds[1] + 0.1
        ops = [(o, c) for o, c in self.openings(s, g, False) if shape.buffer(-0.03).contains(o)] if s.L > 1.5 else []
        gk.wall(m, d, A, s, shape, ops, self.wall, self.MAT, reveal=0.1)


class Bettydo(Ambra):
    """81: before the front the deep concrete canopy on round pillars, planted, with the bus stop under it."""
    N = 81

    def __init__(self):
        super().__init__()
        self.roof.BY_PIECES = True                               # the front over the low wing in the middle was open, the sky seen through it

    def draw(self, m, d, A):
        super().draw(m, d, A)
        s = max((t for t in gk.sides(self.P) if t.n @ np.array((-1.0, 0.07)) > 0.95), key=lambda t: t.L)
        g = max(self.g(*s.uv(x, 4.0)) for x in np.linspace(1, s.L - 1, 7))
        z, out, c = g + 4.0, 6.0, hue(SMOOTH, (178, 158, 132))
        a, b = 1.5, s.L - 1.5
        P = Polygon([s.uv(a), s.uv(a, out - 2), s.uv(a + 2, out), s.uv(b - 2, out), s.uv(b, out - 2), s.uv(b)])
        m_flat(m, SMOOTH, P, z, hue(SMOOTH, (140, 126, 108)), 2.0, up=False)
        m_flat(m, SMOOTH, P, z + 1.0, c, 2.0)
        O = gk.ccw(P.exterior.coords[:-1])
        for t in gk.sides(O):
            t.panel(m, SMOOTH, box(0, z, t.L, z + 1.0), c, 0.0, 2.0)
        rng = np.random.default_rng(81)
        cz.shrubs(m, [tuple(s.uv(x, out - 1.4 + 0.4 * (i % 2))) for i, x in enumerate(np.linspace(a + 2.2, b - 2.2, 12))], lambda u, v: z + 1.0, rng, 0.7, (84, 104, 50))
        for x in np.linspace(a + 2.5, b - 2.5, 3):
            u, v = s.uv(x, out - 2.0)
            m.tube(SMOOTH, [m.F.W(u, v, self.g(u, v) - 0.3), m.F.W(u, v, z)], 0.55, c, 14)


class Bettydo2(Ambra):
    N = 80


class Trinita(Casa):
    """89, the church of the Capuchins: plain plastered walls with half-round windows under the eaves, the small brick bell tower with its open arches."""
    N = 89

    def __init__(self):
        """The survey's own bell tower and flue go: the tower is drawn here."""
        super().__init__()
        T = self.roof.T
        self.TOWER = T[T[..., 2].min(1) > 320.5]
        self.roof = Survey(T[T[..., 2].min(1) <= 320.5], self.OVER, self.near)

    def top(self, m, d, main, z0):
        pass

    def openings(self, s, g, main):
        top = min(self.roof.near(s, x) or 1e9 for x in (0.5, s.L / 2, s.L - 0.5))
        if s.L < 6:
            return []
        if main or self.look(s, (0.29, 0.96)) > 0.95:
            return [(arch(s.L / 2, top - 3.4, 2.8, 1.4, n=10), "lunetta")]
        n = max(1, round(s.L / 7.0))
        return [(arch((i + 0.5) * s.L / n, top - 2.3, 2.2, 1.1, n=8), "lunetta") for i in range(n)]

    def draw(self, m, d, A):
        super().draw(m, d, A)
        c = Polygon(self.P).centroid
        s = max((t for t in gk.sides(self.P) if t.n @ np.array((0.96, -0.29)) > 0.95), key=lambda t: t.L)
        u, v = s.uv(s.L * 0.3, -1.6)
        del c
        z0 = self.roof.z((u, v)) or self.eaves
        zt = 326.4 if z0 < 322 else z0 + 6.0
        brick = hue(BRICK, (176, 108, 80))
        r, h = 1.15, zt - 3.2
        t = lambda q0, q1, k=1.0: None
        del t
        e = s.d
        n = s.n
        C = lambda a, b: np.array([u, v]) + a * e + b * n
        P = gk.ccw([C(-r, -r), C(r, -r), C(r, r), C(-r, r)])
        for w in gk.sides(P):
            o = arch(w.L / 2, h + 0.3, 1.15, 2.1, n=8)
            body = box(0, z0 - 1.5, w.L, zt - 0.3).difference(o)
            w.panel(m, BRICK, body, brick, 0.0, 2.0)
            w.rims(m, BRICK, box(-1, z0 - 3, w.L + 1, zt + 1).difference(o), brick, -0.3, 0.0, holes_only=True)
            Side(w.b, w.a).panel(m, BRICK, shapely.affinity.scale(box(0, h - 0.2, w.L, zt - 0.3).difference(o), -1, 1, origin=(w.L / 2, 0)), brick, -0.3, 2.0)
            w.box(d, -0.1, w.L + 0.1, h - 0.1, h + 0.12, hue(SMOOTH, (196, 180, 156)), 0.12, 0.0, SMOOTH)
        m_flat(m, BRICK, Polygon(P), h - 0.1, brick, 2.0)
        m.blob(METAL, m.F.W(u, v, h + 1.35), (0.34, 0.34, 0.4), (92, 84, 62), np.random.default_rng(89), k=8)
        gk.eaves(P, zt - 0.3, 0.55, over=0.35).build(m, TILES, (188, 108, 76), th=0.12)


class Curvo(Casa):
    """97, Via San Gottardo 20: the long house in a bow; loggias with flowers in stacks between its windows."""
    N = 97

    def dress(self, m, d, A, s, shape, ops, g, main):
        super().dress(m, d, A, s, shape, ops, g, main)
        if self.look(s, (0.35, -0.94)) < 0.8 or s.L < 4 or not self.free(s):
            return
        a, b = (0.3, 3.3) if s.L < 5 else (s.L * 0.5 - 1.6, s.L * 0.5 + 1.6)
        for i, z in enumerate(self.storeys()[3:3 + self.q["n"]]):
            if z + 2.0 > shape.bounds[3]:
                continue
            cz.balcony(m, d, A, s, a, b, z + 0.05, 1.15, 0.95, slab=(222, 214, 194), panel=(84, 78, 72), rail=True)
            s.fill(d, A, "fiori_b", box(a, z + 0.75, b, z + 1.2), 1.22, "mp_kit_cut")
            if i % 2:
                cz.awning(d, s, a, b, z + 2.6, 1.1, 0.5, (72, 104, 76))


class Loggia(Casa):
    """96, Via San Gottardo 9: the salmon palazzo: round-headed windows in the middle, a string course on every floor, the attic with its pediment."""
    N = 96

    def openings(self, s, g, main):
        out = super().openings(s, g, main)
        if not (main or self.look(s, (-0.95, -0.31)) > 0.95) or s.L < 8:
            return out
        mid = s.L / 2
        keep = [(o, c) for o, c in out if abs(o.centroid.x - mid) > 1.5]
        z = self.storeys()[3:]
        keep += [(arch(mid, g + 0.15, 1.5, 3.1, n=10), "arco")]
        keep += [(arch(mid, q + 0.5, 1.2, 2.45, n=10), "arco") for q in z[:3] if q + 3.2 < self.eaves]
        return keep

    def dress(self, m, d, A, s, shape, ops, g, main):
        super().dress(m, d, A, s, shape, ops, g, main)
        c = (242, 200, 164)
        if s.L < 2 or not self.free(s):
            return
        for z in self.storeys()[3:3 + self.q["n"]]:
            if z < shape.bounds[3] - 1.5:
                s.box(d, 0, s.L, z - 0.12, z + 0.14, pl(c), 0.1)
        top = min(self.roof.near(s, x) or 1e9 for x in (0.4, s.L - 0.4))
        s.box(d, 0, s.L, top - 0.75, top - 0.35, pl(c), 0.14)
        for o, k in ops:
            if k == "arco":
                x0, z0, x1, z1 = o.bounds
                s.archivolt(d, (x0 + x1) / 2, z0, x1 - x0, z1 - z0, pl(c), width=0.26, o=0.06, key=True, n=10)
        if main and s.L > 8:                                      # the attic: the survey has its body, here its front
            x, z = s.L / 2, shape.bounds[3]
            if z > top + 1.0:
                s.box(d, x - 1.7, x + 1.7, z - 0.3, z + 0.05, pl(c), 0.16)
                pediment(d, s, x, z + 0.05, 3.2, c, "tri", 0.75)
                s.fill(d, A, "lunetta", arch(x, z - 1.55, 1.2, 1.1, n=8), 0.03)


class Officina(Casa):
    """100 and 104, Via San Gottardo 13: the car hire and the petrol station: yellow fascias over white halls, the canopy over the pumps."""
    N = 100

    def dress(self, m, d, A, s, shape, ops, g, main):
        super().dress(m, d, A, s, shape, ops, g, main)
        if max(self.look(s, (-0.88, 0.48)), self.look(s, (0.47, 0.88))) < 0.9 or s.L < 5 or not self.free(s):
            return
        z = g + 3.35
        top = shape.bounds[3] - 0.1
        if top - z < 0.9:
            return
        s.box(d, 0.2, s.L - 0.2, z, min(z + 1.0, top), (244, 206, 36), 0.12, 0.0, METAL)
        self.letters(d, A, s, "hertzog", s.L * 0.3, z + 0.12, 3.0, 0.76, 0.15)


class Stazione(Casa):
    N = 104

    def dress(self, m, d, A, s, shape, ops, g, main):
        super().dress(m, d, A, s, shape, ops, g, main)
        if not main:
            return
        z = self.gmax + 4.2                                       # the canopy over the pumps
        out, a, b = 7.5, 0.5, min(s.L - 0.5, 15.0)
        self.slab_out(m, s, a, b, z, 0.85, out, (238, 238, 234))
        t = Side(s.uv(a, out), s.uv(b, out))
        t.box(d, 0, t.L, z + 0.15, z + 0.7, (240, 130, 30), 0.03, 0.0, METAL)
        self.letters(d, A, t, "migrolo", t.L / 2, z + 0.18, 3.4, 0.5, 0.05)
        P = Polygon([s.uv(a), s.uv(b), s.uv(b, out), s.uv(a, out)])
        m_flat(m, METAL, P, z + 0.855, (150, 150, 146), 1.0)
        m_flat(m, METAL, P, z - 0.005, (238, 238, 234), 1.0, up=False)
        for x in (a + 3.0, b - 3.0):
            u, v = s.uv(x, out - 3.4)
            g0 = self.g(u, v)
            m.box(METAL, u - 0.14, u + 0.14, v - 0.14, v + 0.14, g0 - 0.2, z, (206, 208, 208), skip=("-z", "+z"))
            for k in (-1.1, 1.1):
                p = s.uv(x + k, out - 3.4)
                r = Side(p - 0.4 * s.d - 0.25 * s.n, p + 0.4 * s.d - 0.25 * s.n)
                r.box(m, 0, 0.8, g0 - 0.1, g0 + 1.75, (240, 130, 30), 0.5, 0.0, METAL)
                r.fill(d, A, "pompa", box(0.04, g0 + 0.35, 0.76, g0 + 1.7), 0.51)
                Side(r.uv(0.8), r.uv(0)).fill(d, A, "pompa", box(0.04, g0 + 0.35, 0.76, g0 + 1.7), 0.01)
                m_flat(m, METAL, Polygon([r.uv(0, 0.5), r.uv(0.8, 0.5), r.uv(0.8), r.uv(0)]), g0 + 1.75, (206, 208, 208), 1.0)


class Uffici(Casa):
    """55, Via Vanoni 23: the long grey office house, its end wall yellow, the blind stair tower in the middle of the front."""
    N = 55

    def dress(self, m, d, A, s, shape, ops, g, main):
        super().dress(m, d, A, s, shape, ops, g, main)
        if self.look(s, (-0.3, -0.95)) > 0.9 and s.L > 5:
            s.panel(d, PLASTER, shape, pl((226, 194, 84)), 0.012)
        if main and s.L > 30:
            x = s.L * 0.36
            s.box(m, x - 2.2, x + 2.2, g - 1.0, shape.bounds[3] + 1.6, pl((168, 162, 152)), 0.9, -1.2)
            m_flat(m, PLASTER, Polygon([s.uv(x - 2.2, 0.9), s.uv(x + 2.2, 0.9), s.uv(x + 2.2, -1.2), s.uv(x - 2.2, -1.2)]), shape.bounds[3] + 1.6, pl((168, 162, 152)), 4.0)


SPECIAL = {c.N: c for c in (Mattoni, Pilastri, Edera, Curva, Scatola, Magazzino, Angolo, Fasce, Bettydo, Bettydo2, Trinita, Curvo, Loggia, Officina, Stazione, Uffici)}
HOUSES = [SPECIAL.get(n) or type(f"Casa{n}", (Casa,), {"N": n}) for n in sorted({*ROWS, *SPECIAL})]
__all__ = ["HOUSES", "ROWS", "SPECIAL", "Casa", "rect", "uv", "arch"]
