"""The business district along Via Cantonale in Manno (step "manno"): offices, halls and shops on their measured outlines and roofs, their walls after
the street photos of 2016 and 2021 (docs/manno_foto.md). A row of BLOCKS says how a facade repeats: storeys, strips of windows, punched windows,
glass, narrow slots, bands and joints. What no photo shows (the back of a building, those marked "guessed") follows the side that is seen.
Every company's name is a parody (michi: all company names).
"""
import cadenazzo_kit as cz
import gottardo_kit as gk
import numpy as np
import shapely
from airolo_kit import METAL, Survey, box
from biasca_paese import Palazzo as _Palazzo
from gottardo_kit import SHEET, SMOOTH, hue
from manno_kit import BRICK, MANNO, WOODEN
from shapely.geometry import Point, Polygon
from stazioni_kit import CUT, PLASTER, Side, _polys, pl

W, E, S, N = (-0.97, 0.26), (0.97, -0.26), (-0.28, -0.96), (0.28, 0.96)            # north of the Suglio roundabout
NW, SE, SW, NE = (-0.84, 0.55), (0.84, -0.55), (-0.55, -0.84), (0.55, 0.84)          # south of it the street runs 33 degrees off
SALMON, SILVER, CONCRETE, TAN = (212, 152, 122), (186, 190, 194), (184, 182, 176), (178, 146, 104)
ROOF_GREY, GRAVEL, ZINC = (138, 136, 130), (164, 160, 150), (150, 156, 160)
NASTRO, TENDE = ("nas", "nas_b", "nas", "nas_c"), ("nas_c", "nas_b", "nas_c", "nas")


def strip(h, sill, w=2.4, gap=0.08, cells=NASTRO, margin=0.35):
    """Rows of windows side by side."""
    return dict(h=h, sill=sill, w=w, gap=gap, cells=cells, margin=margin)


def holes(w, h, sill, pitch, cells=("uff", "uff_b")):
    """Windows one by one, `pitch` apart."""
    return dict(h=h, sill=sill, w=w, gap=pitch - w, cells=cells, margin=pitch / 2 - w / 2)


BLIND = dict(cells=())
SLOTS = holes(0.55, 2.5, 0.5, 1.35, ("lam",))
GLASS = strip(3.0, 0.12, 1.5, 0.06, ("vetro", "vetro_b", "vetro"), 0.1)

# n: storeys over the ground floor, h0: height of the ground floor, win: the windows of a storey, by: [(direction, windows)] on single sides,
# ground: (height, width, cells) of what stands at street level, doors: [(direction, cells, width, height)] instead of it on one side, band: (colour, from, height,
# out) a strip over the floor of every storey, joints: (up, along, colour) of the panels, slab: (thickness, out, colour) of the roof's edge
BLOCKS = {
    # Galleria 1 and 3, opposite the centre's car park
    1: dict(wall=SALMON, n=3, h0=4.6, win=strip(1.5, 1.15, 2.6, cells=TENDE), front=W, ground=(3.3, 3.2, ("vet_a", "vetrina_l", "vetrina_l", "vet_a", "muro")), joints=(0.62, 7.4, (176, 118, 94)),
            slab=(0.5, 1.3, (122, 88, 68)), even=(308.3, 1.0), sign=[(W, "galleria", 8.0, 1.5, 0.5, 9.2)]),
    2: dict(wall=SALMON, n=2, h0=5.2, win=strip(1.5, 1.3, 2.6, cells=TENDE), front=W, ground=(3.4, 3.4, ("muro", "vetrina_l", "muro", "vetrina_l")), joints=(0.62, 7.4, (176, 118, 94)),
            slab=(0.5, 1.3, (122, 88, 68)), even=(306.4, 1.3), doors=[(N, ("port_g",), 4.0, 4.0)], sign=[(W, "prodiga", 11.0, 2.0, 0.42, 9.4), (N, "prodiga", 9.0, 1.6, 0.5, 9.4)]),
    157: dict(wall=(206, 204, 198), n=0, h0=9, win=BLIND, front=W, ground=(4.0, 4.4, ("port_g", "port_n")), slab=(0.55, 0.9, (240, 196, 40))),
    # the pharma company in its silver frame
    19: dict(wall=(232, 234, 236), n=4, h0=3.6, win=strip(0.95, 1.35, 1.9, 0.1, ("nas", "nas_b")), front=NW, ground=(2.7, 2.2, ("vetro", "vetro_b")), band=(SILVER, -0.32, 0.42, 0.22),
             by=[(NW, holes(0.7, 2.2, 0.7, 2.3, ("lam",))), ((0.8, -0.6), GLASS)], cap=(2.0, (128, 134, 140)), slab=(0.35, 0.35, SILVER), flues=2,
             sign=[(NW, "rombo", 1.5, 1.5, 0.5, 11.2), (SW, "ibsina", 7.0, 1.5, 0.3, 14.0)]),
    16: dict(wall=(126, 52, 50), n=6, h0=4.0, win=strip(1.85, 0.95, 2.7, 0.1, TENDE), front=NW, ground=(3.0, 2.8, ("vetrina_l", "vetro")), piers=(8.4, 0.7, CONCRETE), slab=(0.4, 0.3, CONCRETE),
             by=[(SW, dict(h=1.85, sill=0.95, w=2.2, gap=5.0, cells=TENDE, margin=1.2)), (NE, dict(h=1.85, sill=0.95, w=2.2, gap=5.0, cells=TENDE, margin=1.2))]),
    158: dict(wall=(150, 152, 154), n=3, h0=4.4, win=strip(1.5, 1.0, 2.6, 0.1, NASTRO), front=NW, ground=(3.4, 2.8, ("vetro",)), band=((222, 120, 44), -0.55, 0.5, 0.05), slab=(0.35, 0.4, (112, 114, 118)),
              sign=[(NW, "rivofarm", 6.4, 1.1, 0.5, 12.0)]),
    20: dict(wall=(214, 198, 152), n=5, h0=4.0, win=strip(1.5, 1.05, 2.4, 0.1), front=NW, ground=(2.8, 2.6, ("vetro", "vetrina_l")), slab=(0.35, 0.25, CONCRETE)),            # guessed
    42: dict(wall=(200, 196, 184), n=5, h0=4.0, win=strip(1.5, 1.05, 2.4, 0.1), front=NW, ground=(2.8, 2.6, ("vetro", "vetrina_l")), slab=(0.35, 0.25, CONCRETE)),            # guessed
    # the centre of Suglio: tan bricks, small windows, a glass corner
    10: dict(wall=TAN, mat=BRICK, n=6, h0=4.4, win=holes(1.35, 1.45, 1.05, 2.75), front=NW, ground=(2.6, 2.4, ("vetro", "vetro_b")), plinth=(1.0, (132, 140, 130)), slab=(0.22, 0.9, (74, 72, 68)),
             sign=[(NW, "suglio", 9.0, 1.3, 0.5, 5.0)]),
    160: dict(wall=(84, 98, 104), n=6, h0=4.0, win=GLASS, front=NW, ground=(3.2, 1.5, ("vetro",)), slab=(0.22, 0.6, (74, 72, 68))),
    161: dict(wall=TAN, mat=BRICK, n=6, h0=4.4, win=holes(1.35, 1.45, 1.05, 2.75), front=SE, ground=(2.6, 2.4, ("vetro",)), plinth=(1.0, (132, 140, 130))),
    162: dict(wall=TAN, mat=BRICK, n=6, h0=4.4, win=holes(1.35, 1.45, 1.05, 2.75), front=SE, ground=(2.6, 2.4, ("vetro",))),
    163: dict(wall=TAN, mat=BRICK, n=2, h0=4.4, win=holes(1.35, 1.45, 1.05, 2.75), front=NE, ground=(2.6, 2.4, ("vetro",))),
    **{k: dict(wall=TAN, mat=BRICK, n=6, h0=4.4, win=holes(1.35, 1.45, 1.05, 2.75), front=NW, ground=(2.6, 2.4, ("vetro",))) for k in (164, 165, 166, 167, 168)},
    # the old office strip and the white block behind it
    12: dict(wall=(222, 222, 216), n=3, h0=3.4, win=strip(1.35, 0.95, 1.7, 0.3, ("nas", "nas_b", "nas")), front=S, ground=(2.6, 3.0, ("vetrina_l", "vet_a", "vetrina_l", "muro")), band=((192, 104, 52), -0.35, 0.4, 0.04),
             slab=(0.3, 0.2, CONCRETE)),
    177: dict(wall=(166, 66, 50), mat=BRICK, n=2, h0=4.0, win=BLIND, front=E, ground=(3.0, 2.6, ("vetrina_l",)), slab=(0.3, 0.12, CONCRETE), sign=[(E, "vertigine", 11.0, 1.7, 0.5, 7.0)]),
    175: dict(wall=(236, 236, 232), n=5, h0=4.0, win=strip(1.55, 1.0, 2.8, 0.1), front=S, ground=(2.8, 3.0, ("vetrina_l", "vetro")), fins=(5.8, 0.3, (150, 152, 154)), slab=(0.35, 0.25, (150, 152, 154))),
    176: dict(wall=(206, 206, 202), n=0, h0=9, win=BLIND, front=S, ground=(3.2, 3.2, ("port_g", "port_g", "vetrina_l"))),
    174: dict(wall=(206, 206, 202), n=0, h0=9, win=BLIND, front=N, ground=(2.8, 3.0, ("vetrina_l", "port_g", "vetrina_l"))),
    # the two pavilions behind Suglio
    18: dict(wall=(222, 220, 212), n=2, h0=3.6, win=strip(1.6, 0.9, 2.2), front=NW, ground=(2.8, 2.2, ("vetro", "vetro_b")), slab=(0.3, 0.9, SILVER), roof=(SHEET, ZINC)),
    169: dict(wall=(222, 220, 212), n=2, h0=3.6, win=strip(1.6, 0.9, 2.2), front=NE, ground=(2.8, 2.2, ("vetro", "vetro_b")), slab=(0.3, 0.9, SILVER), roof=(SHEET, ZINC)),
    170: dict(wall=(150, 160, 164), n=2, h0=3.4, win=GLASS, front=NE, ground=(2.9, 1.5, ("vetro",)), slab=(0.25, 0.2, SILVER)),
    # north of the Suglio roundabout, west side
    905: dict(wall=(222, 160, 150), n=1, h0=3.2, win=holes(1.0, 1.4, 0.95, 2.6, ("fin", "fin_b")), front=(-0.9, 0.44), ground=(1.4, 2.6, ("fin", "fin", "fin_b")), sill0=1.0, roof=("bld_roof_tegole", (118, 96, 84)), over=0.7,
              shut=(122, 40, 40)),
    39: dict(wall=(158, 74, 56), mat=BRICK, n=1, h0=4.4, win=holes(2.3, 1.5, 0.95, 3.6, ("nas", "nas_b")), front=(0.88, -0.47), ground=(3.3, 2.6, ("vetrina_l", "vetro")), slab=(0.3, 0.3, (92, 84, 78)),
             by=[((-0.93, 0.36), holes(2.3, 1.5, 0.95, 3.6, ("nas_b",)))], sign=[((0.88, -0.47), "onix", 9.0, 2.1, 0.5, 0.8), ((-0.45, -0.89), "onix", 6.0, 1.4, 0.5, 1.2)]),
    35: dict(wall=(206, 202, 190), n=1, h0=3.4, win=strip(1.2, 0.9, 2.4), front=(0.93, -0.37), ground=(2.8, 3.2, ("port_g", "vetrina_l", "port_g")), slab=(0.3, 0.25, CONCRETE)),                      # guessed
    171: dict(wall=(214, 212, 204), n=1, h0=3.6, win=strip(1.3, 1.0, 2.4), front=(0.93, -0.37), ground=(2.8, 3.0, ("vetrina_l", "port_g")), slab=(0.3, 0.25, CONCRETE)),                               # guessed
    198: dict(wall=(236, 224, 190), n=4, h0=3.0, win=holes(1.3, 1.45, 0.9, 2.9, ("fin_r", "fin_r2")), front=E, ground=(1.4, 2.6, ("fin_r", "fin_r2")), sill0=0.9, slab=(0.25, 0.5, (206, 200, 188)), logge=(E, (52, 116, 82))),
    197: dict(wall=(236, 224, 190), n=4, h0=3.0, win=holes(1.3, 1.45, 0.9, 2.9, ("fin_r", "fin_r2")), front=E, ground=(1.4, 2.6, ("fin_r", "fin_r2")), sill0=0.9, slab=(0.25, 0.5, (206, 200, 188)), logge=(E, (52, 116, 82))),
    199: dict(wall=(222, 212, 188), n=3, h0=3.0, win=holes(1.3, 1.45, 0.9, 3.0, ("fin_r", "fin_r2")), front=E, ground=(1.4, 2.8, ("fin_r",)), sill0=0.9, slab=(0.25, 0.4, (206, 200, 188))),              # guessed
    200: dict(wall=(222, 212, 188), n=3, h0=3.0, win=holes(1.3, 1.45, 0.9, 3.0, ("fin_r", "fin_r2")), front=E, ground=(1.4, 2.8, ("fin_r",)), sill0=0.9, slab=(0.25, 0.4, (206, 200, 188))),              # guessed
    6: dict(wall=(150, 144, 136), mat=WOODEN, n=1, h0=4.2, win=strip(0.8, 1.7, 2.8, 0.06, ("nas",)), front=(0.99, -0.16), ground=(3.3, 3.6, ("port_n", "vetrina_l", "muro")), plinth=(4.1, (178, 176, 170)), slab=(0.3, 0.15, (96, 92, 88)),
            sign=[((0.99, -0.16), "trippa", 5.0, 0.9, 0.35, 8.6)]),
    27: dict(wall=(156, 62, 48), mat=BRICK, n=5, h0=3.7, win=strip(1.5, 0.95, 1.7, 0.1, ("fin_r", "fin_r2", "nas_b")), front=(0.99, -0.16), ground=(2.9, 2.8, ("vetrina_l", "vetrina")), band=((236, 234, 228), 0.68, 0.25, 0.05),
             slab=(0.35, 1.1, (74, 62, 56)), logge=((0.99, -0.16), None), sign=[((0.99, -0.16), "negozi", 5.0, 0.6, 0.5, 3.05)]),
    31: dict(wall=CONCRETE, n=0, h0=9, win=BLIND, front=(0.99, -0.15), ground=(2.3, 2.7, ("port_n",)), slab=(0.3, 0.3, CONCRETE)),
    30: dict(wall=CONCRETE, n=0, h0=9, win=BLIND, front=(0.99, -0.16), ground=(2.3, 2.7, ("port_n",)), slab=(0.3, 0.3, CONCRETE)),
    28: dict(wall=(178, 58, 46), n=1, h0=3.4, win=holes(1.1, 1.4, 0.95, 2.7, ("fin", "fin_b")), front=E, ground=(2.4, 2.6, ("vetrina", "arco_p", "vetrina")), roof=("bld_roof_tegole", (134, 96, 78)), over=0.7),
    390: dict(wall=(178, 58, 46), n=1, h0=3.4, win=holes(1.1, 1.3, 0.95, 2.9, ("fin", "fin_b")), front=(0.98, -0.2), ground=(2.4, 2.6, ("vetrina", "arco_p", "vetrina")), roof=("bld_roof_tegole", (134, 96, 78)), over=0.5),
    391: dict(wall=(178, 58, 46), n=0, h0=9, win=BLIND, front=S, ground=(2.4, 2.4, ("vetrina",)), over=0.3),
    3: dict(wall=(226, 220, 206), n=4, h0=3.0, win=holes(1.4, 1.45, 0.9, 3.1, ("fin_r", "fin_r2")), front=(0.94, -0.34), ground=(1.4, 2.8, ("fin_r", "fin_r2")), sill0=0.9, slab=(0.25, 0.5, (196, 190, 178))),   # guessed
    9: dict(wall=(222, 200, 166), n=5, h0=3.0, win=holes(1.4, 1.45, 0.9, 3.1, ("fin_r", "fin_r2")), front=E, ground=(1.4, 2.8, ("fin_r", "fin_r2")), sill0=0.9, slab=(0.25, 0.5, (196, 190, 178))),            # guessed
    11: dict(wall=(228, 214, 180), n=4, h0=3.0, win=holes(1.4, 1.45, 0.9, 3.1, ("fin_r", "fin_r2")), front=E, ground=(1.4, 2.8, ("fin_r", "fin_r2")), sill0=0.9, slab=(0.25, 0.5, (196, 190, 178))),           # guessed
    13: dict(wall=(226, 214, 196), n=4, h0=3.0, win=holes(1.5, 1.45, 0.9, 2.6, ("fin_r", "fin_r2")), front=E, ground=(1.4, 2.6, ("fin_r", "fin_r2")), sill0=0.9, slab=(0.25, 0.5, (196, 190, 178))),           # guessed
    29: dict(wall=(222, 206, 190), n=3, h0=3.0, win=holes(1.4, 1.45, 0.9, 3.1, ("fin_r", "fin_r2")), front=E, ground=(1.4, 2.8, ("fin_r", "fin_r2")), sill0=0.9, slab=(0.25, 0.5, (196, 190, 178))),           # guessed
    # the east side
    414: dict(wall=(194, 192, 184), n=0, h0=9, win=BLIND, front=W, ground=(4.2, 5.2, ("muro", "muro", "port_y", "muro")), louvre=(1.3, (232, 196, 56)), slab=(0.35, 0.12, CONCRETE), joints=(9.0, 5.2, (160, 158, 150)),
              sign=[(W, "tajana", 9.0, 1.3, 0.28, 4.7), (S, "tajana", 9.0, 1.3, 0.5, 4.7)]),
    4: dict(wall=(198, 162, 122), mat=BRICK, n=2, h0=3.6, win=strip(1.5, 1.0, 1.9, 0.12), front=W, ground=(2.9, 2.0, ("vetrina_l", "vetro")), band=((150, 72, 54), -0.5, 0.75, 0.04), slab=(0.35, 0.35, (120, 74, 58))),
    8: dict(wall=(206, 204, 196), n=0, h0=9, win=BLIND, front=W, ground=(4.2, 4.6, ("muro", "port_y", "muro", "vetrina_l")), louvre=(1.1, (52, 54, 58)), slab=(0.35, 0.12, (232, 196, 56)), joints=(9.0, 4.6, (166, 164, 156)),
            by=[((-0.95, -0.31), strip(1.6, 1.0, 1.8)), ((0.6, 0.8), BLIND)], sign=[(N, "tajana", 9.0, 1.3, 0.4, 5.0)]),
    190: dict(wall=(198, 162, 122), mat=BRICK, n=2, h0=3.6, win=strip(1.6, 0.9, 1.8, 0.1), front=W, ground=(2.9, 1.8, ("arco_p", "vetro")), band=((150, 72, 54), -0.5, 0.75, 0.04), slab=(0.35, 0.4, (120, 74, 58))),
    24: dict(wall=(196, 208, 188), n=2, h0=3.7, win=strip(1.5, 1.05, 2.6, 0.08, NASTRO), front=W, ground=(2.9, 3.0, ("vetrina_l", "vetrina_l", "vetro")), joints=(0.62, 0.9, (170, 184, 164)), slab=(0.55, 0.6, (142, 72, 56)),
             sign=[(W, "farmamanno", 5.6, 0.6, 0.3, 3.1), (S, "arredi", 7.0, 0.7, 0.35, 3.1)]),
    5: dict(wall=SILVER, n=2, h0=3.4, win=strip(1.35, 1.0, 2.8, 0.08, ("nas", "lamelle", "nas_b", "lamelle")), front=W, ground=(2.8, 3.0, ("vetrina_l", "vetro", "port_g")), joints=(0.75, 2.9, (152, 156, 160)),
            slab=(0.3, 0.3, (132, 136, 140)), sign=[(S, "pneumo", 9.0, 0.95, 0.25, 6.15), (W, "pneumo", 7.0, 0.75, 0.5, 6.2)]),
    417: dict(wall=(66, 78, 92), n=2, h0=4.8, win=SLOTS, front=W, ground=(3.7, 2.2, ("vetrina_l", "vetro", "vetro_b")), band=((142, 72, 54), -0.45, 0.85, 0.12), slab=(0.35, 0.25, (54, 62, 72))),
    418: dict(wall=(66, 78, 92), n=2, h0=4.8, win=SLOTS, front=W, ground=(3.7, 2.2, ("vetrina_l", "vetro", "vetro_b")), band=((142, 72, 54), -0.45, 0.85, 0.12), slab=(0.35, 0.25, (54, 62, 72))),
    192: dict(wall=(210, 212, 212), n=5, h0=4.6, win=SLOTS, by=[(W, GLASS)], front=W, ground=(3.8, 1.9, ("vetro", "vetro_b")), slab=(0.35, 0.3, (168, 172, 174)), sign=[(S, "ambrosia", 6.0, 0.9, 0.5, 18.6)]),
    194: dict(wall=(210, 212, 212), n=5, h0=4.6, win=SLOTS, by=[(W, GLASS)], front=W, ground=(3.8, 1.9, ("vetro", "vetro_b")), slab=(0.35, 0.3, (168, 172, 174)), sign=[(S, "artisana", 7.0, 1.2, 0.5, 18.4)]),
    # round the roundabout with the eggs
    33: dict(wall=(120, 92, 76), mat=BRICK, n=3, h0=4.0, win=holes(0.9, 1.4, 0.9, 2.2, ("uff", "uff", "uff_b")), front=W, ground=(3.0, 2.4, ("vetro", "vetrina_l")), slab=(0.35, 0.3, SILVER), up=GLASS,
             by=[((-0.27, -0.96), GLASS)]),
    901: dict(wall=(206, 188, 180), n=2, h0=3.6, win=strip(1.45, 1.0, 2.2, 0.08), front=(-0.99, -0.11), ground=(2.8, 2.4, ("vetro", "vetrina_l")), slab=(0.4, 0.5, (150, 156, 158)), round=(88, 172, 170),
              sign=[((-0.99, -0.11), "unna", 6.0, 1.6, 0.4, 11.2), ((0.99, 0.11), "innosano", 8.0, 1.5, 0.5, 11.2)]),
    **{k: dict(wall=(214, 196, 158), n=1, h0=3.6, win=holes(3.2, 2.5, 0.35, 4.3, ("tapp", "tapp_b")), front=(1.0, 0.04), ground=(2.6, 3.2, ("tapp", "tapp_b", "tapp")), slab=(0.22, 1.2, (222, 216, 198)),
               joints=(0.75, 99.0, (190, 172, 136))) for k in (902, 903, 904)},
    41: dict(wall=(210, 208, 200), n=2, h0=3.6, win=strip(1.4, 1.0, 2.4), front=(0.34, 0.94), ground=(2.8, 3.0, ("vetrina_l", "port_g")), slab=(0.3, 0.25, CONCRETE)),                              # guessed
}


def closed(T, P, even=None):
    """A measured flat roof made whole. The survey joins a roof and a lift shaft on it with slivers as steep as a wall, and leaves gaps at the steps: only the
    slopes stay, and what is open over the outline P then gets the plane of the largest piece next to it (the wall between the two comes from
    Survey.risers). even: (height, tolerance): the measured waves of one great flat roof made level."""
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    T = T[np.abs(n[:, 2]) > 0.75 * np.linalg.norm(n, axis=1)].copy()
    if even:
        z = T[..., 2]
        z[np.abs(z - even[0]) < even[1]] = even[0]
    G = [Polygon(t[:, :2]) for t in T]
    hole = Polygon(P).difference(shapely.unary_union([g.buffer(0.01) for g in G])).buffer(-0.02).buffer(0.03, join_style="mitre")
    out = list(T)
    for p in _polys(hole):
        near = [i for i, g in enumerate(G) if g.distance(p) < 0.4] or [int(np.argmin([g.distance(p) for g in G]))]
        t = T[max(near, key=lambda i: G[i].area)]
        n = np.cross(t[1] - t[0], t[2] - t[0])
        for q in shapely.constrained_delaunay_triangles(p).geoms:
            c = np.array(q.exterior.coords)[:3]
            out.append(np.c_[c, t[0, 2] - ((c - t[0, :2]) @ n[:2]) / n[2]])
    return np.array(out)


class Blocco(_Palazzo):
    """One row of BLOCKS."""
    V, F = MANNO, MANNO.frame
    ZLO, ZHI = 284.0, 345.0
    ROOFS = {}
    ROWS = BLOCKS                       # the table; another place is a subclass with its own (muralto_case.py)

    def __init__(self):
        q = self.q = self.ROWS[self.N]
        self.WALL, self.FRONT, self.MAT = q["wall"], q["front"], q.get("mat", PLASTER)
        self.SHUT, self.SHUTTERED = q.get("shut"), ("fin", "fin_b")
        self.OPT = dict(over=q.get("over", 0.0), roof=q.get("roof", (PLASTER, GRAVEL)), cornice=q["slab"][2] if "slab" in q else (150, 146, 138))
        super().__init__()
        self.roof = Survey(closed(self.roof.T, self.P, q.get("even")), self.OVER, self.near)

    def win(self, s):
        for d, f in self.q.get("by", ()):
            if self.look(s, d) > 0.9:
                return f
        return self.q["win"]

    def storeys(self):
        """The floors of the storeys over the ground floor, those of a side that lies deeper too."""
        q = self.q
        n = q["n"]
        if not n:
            return []
        z0 = self.gmax + q["h0"]
        fh = (self.eaves - z0 - 0.15) / n
        return [z0 + i * fh for i in range(-3, n + 5)]

    def _row(self, s, f, z, h, gap):
        w, m = f["w"], f["margin"] if s.L > 4.5 else 0.03
        L = s.L - 2 * m
        if L < 0.4 or not f["cells"]:
            return []
        n = max(1, int(round((L + gap) / (w + gap)))) if s.L > w else 1
        p = (L + gap) / n
        return [(box(m + i * p, z, m + (i + 1) * p - gap, z + h), i) for i in range(n)]

    def openings(self, s, g, main):
        q, out = self.q, []
        gh, gw, gc = q["ground"]
        up = q.get("sill0", 0.12)
        for d, cells, w, h in q.get("doors", ()):
            if self.look(s, d) > 0.9:
                gc, gw, gh = cells, w, h
        if gh and s.L > 1.2 and gc:
            a = dict(w=gw, margin=0.4, cells=gc)
            for b, i in self._row(s, a, g + up, gh, 0.35 if up < 0.5 else 1.2):
                c = gc[(i + int(s.L)) % len(gc)]
                if c != "muro":
                    x0, z0, x1, z1 = b.bounds
                    low = min(self.g(*s.uv(x, 0.5)) for x in (x0, x1))
                    out.append((box(x0, max(low, z0 - 0.6) if up < 0.5 else z0, x1, z1), c))
        f = self.win(s)
        return out + self.windows(s, f, g + gh + up + 0.3)

    def windows(self, s, f, low):
        out = []
        for k, z in enumerate(self.storeys()):
            if f["cells"] and z + f["sill"] > low:
                for b, i in self._row(s, f, z + f["sill"], f["h"], f["gap"]):
                    out.append((b, f["cells"][(i * 7 + k * 3 + i // 3) % len(f["cells"])]))
        return out

    def dress(self, m, d, A, s, shape, ops, g, main):
        q = self.q
        if s.L < 0.25:
            return
        cut = shapely.unary_union([o.buffer(0.02) for o, _ in ops]) if ops else Polygon()
        body = shape.difference(cut)
        top = shape.bounds[3]
        if "round" in q and s.L < 9.0:
            s.panel(d, PLASTER, body, pl(q["round"]), 0.012)
        if "band" in q:
            c, z0, h, o = q["band"]
            for z in self.storeys():
                b = box(-o, z + z0, s.L + o, z + z0 + h).intersection(box(-1, max(g + 2.4, shape.bounds[1]), 999, top - 0.05)).difference(cut)
                if not b.is_empty and shape.buffer(0.3).contains(b):
                    s.plate(d, b, pl(c), 0.0, o)
        if "joints" in q and s.L > 1.5:
            dz, dx, c = q["joints"]
            n = max(1, round(s.L / dx))
            lines = [box(0, z, s.L, z + 0.035) for z in np.arange(g + dz, top, dz)] + [box(i * s.L / n - 0.02, g, i * s.L / n + 0.02, top) for i in range(1, n)]
            s.panel(d, PLASTER, shapely.unary_union(lines).intersection(body), pl(c), 0.012)
        for key in ("piers", "fins"):
            if key in q and s.L > 6:
                dx, w, c = q[key]
                n = max(1, round(s.L / dx))
                o = 0.22 if key == "piers" else 0.45
                for i in range(n + 1):
                    x = min(max(i * s.L / n, w / 2), s.L - w / 2)
                    b = box(x - w / 2, g - 0.3, x + w / 2, top - 0.1).intersection(shape)
                    if not b.is_empty:
                        s.plate(d, b, pl(c), 0.0, o)
        if "plinth" in q:
            h, c = q["plinth"]
            b = box(0, g - 0.6, s.L, g + h).intersection(body)
            if not b.is_empty:
                s.plate(d, b, hue(SMOOTH, c), 0.0, 0.05, SMOOTH)
        if "cap" in q and top > self.eaves - 0.4:                  # the louvred storey on top
            h, c = q["cap"]
            for z in np.arange(top - h, top - 0.12, 0.2):
                s.box(d, 0, s.L, z, z + 0.1, c, 0.1, 0.0, METAL)
        if "louvre" in q and s.L > 5 and top > self.eaves - 0.4:
            h, c = q["louvre"]
            for z in np.arange(self.eaves - h - 0.45, self.eaves - 0.5, 0.22):
                s.box(d, 0.6, s.L - 0.6, z, z + 0.15, c, 0.09, 0.0, METAL)
        if "slab" in q:
            self.slab_edge(d, s, *q["slab"])
        if "logge" in q and self.look(s, q["logge"][0]) > 0.9 and s.L > 5:
            self.logge(m, d, A, s, g, q["logge"][1])
        for v, cell, w, h, x, z in q.get("sign", ()):
            if self.look(s, v) > 0.9 and abs(s.L - max(t.L * (0.2 + self.free(t)) for t in gk.sides(self.P) if self.look(t, v) > 0.9) / 1.2) < 0.01 and (cell, v) not in self.done:
                self.done.add((cell, v))
                w0 = min(w, s.L - 0.4)
                h, w = h * w0 / w, w0
                a = float(np.clip(x * s.L, w / 2 + 0.2, s.L - w / 2 - 0.2))
                z = self.gmax + z
                s.fill(d, A, cell, box(a - w / 2, z, a + w / 2, z + h), 0.3 if q.get("piers") else 0.17, CUT)

    def slab_edge(self, d, s, th, out, col):
        """The edge of the flat roof standing out of the wall."""
        x = np.linspace(0.05, 0.95, 5) * s.L
        z = [self.roof.near(s, t) for t in x]
        if any(v is None for v in z) or np.ptp(z) > 0.3 or not self.free(s) or z[2] < self.eaves - 1.2:
            return
        s.box(d, -out * 0.98, s.L + out * 0.98, min(z) - th + 0.12, max(z) + 0.12, pl(col), out, -0.35)
        q = lambda a, o: s.P(a, max(z) + 0.121, o)
        d.face(PLASTER, q(-out, -0.35), q(s.L + out, -0.35), q(s.L + out, out), q(-out, out), (0, 0, 1), pl(col), 4.0)
        q = lambda a, o: s.P(a, min(z) - th + 0.119, o)
        d.face(PLASTER, q(-out, 0.0), q(s.L + out, 0.0), q(s.L + out, out), q(-out, out), (0, 0, -1), pl(tuple(int(c * 0.8) for c in col)), 4.0)

    def logge(self, m, d, A, s, g, awn):
        """The balconies in the middle of a front, with sun blinds."""
        a, b = (0.22, 0.78) if s.L > 9 else (0.1, 0.9)
        for i, z in enumerate(self.storeys()):
            if g + 2.4 < z < self.eaves - 2.0:
                cz.balcony(m, d, A, s, a * s.L, b * s.L, z + 0.05, 1.3, 0.95, slab=(226, 224, 216), panel=(238, 236, 230))
                if awn and i % 3 != 1:
                    cz.awning(d, s, a * s.L + 0.1, b * s.L - 0.1, z + 2.5, 1.1, 0.55, awn)

    def upper(self, m, d, A, s, shape, mat):
        """A wall over a lower roof: the storeys go on."""
        f = self.win_up(s)
        ops = [(b, c) for b, c in self.windows(s, f, shape.bounds[1] + 0.4) if s.L > 3.0 and shape.buffer(-0.05).contains(b)] if f["cells"] else []
        gk.wall(m, d, A, s, shape, ops, self.wall, self.MAT, reveal=0.15)

    def win_up(self, s):
        self.look = getattr(self, "look", None) or (lambda s, f: s.n @ (np.asarray(f, float) / np.hypot(*f)))
        return self.q.get("up") or self.win(s)

    def top(self, m, d, main, z0):
        """What stands on the flat roofs: a few air handlers, flues."""
        if self.q.get("shut") or self.q.get("over"):
            return super().top(m, d, main, z0)
        P = Polygon(self.P)
        rng = np.random.default_rng(self.N)
        for _ in range(min(6, int(P.area / 260))):
            x0, y0, x1, y1 = P.bounds
            for _ in range(12):
                p = np.array([rng.uniform(x0, x1), rng.uniform(y0, y1)])
                if not P.buffer(-3.0).contains(Point(p)):
                    continue
                e = main.d
                s = Side(p - e * 0.9, p + e * rng.uniform(0.6, 1.6))
                z = [self.roof.z(s.uv(t, o)) for t in (0, s.L) for o in (-0.8, 0.8)]
                if any(v is None for v in z) or np.ptp(z) > 0.05:
                    continue
                cz.bx(d, s, 0, s.L, z[0], z[0] + rng.uniform(0.7, 1.3), (176, 180, 182), 0.8, -0.8, METAL)
                break
        for i in range(self.q.get("flues", 0)):
            p = main.uv(main.L * 0.5 + 1.2 * i, -4.0)
            z = self.roof.z(p)
            if z is not None:
                m.tube(METAL, [m.F.W(*p, z - 0.1), m.F.W(*p, z + 3.2)], 0.3, (196, 200, 204), 12)


class Rivofarm(Blocco):
    """The office with the leaning screen: dark blue posts before the ground floor, orange perforated panels between them."""
    N = 158

    def dress(self, m, d, A, s, shape, ops, g, main):
        super().dress(m, d, A, s, shape, ops, g, main)
        if self.look(s, NW) < 0.9 and self.look(s, SW) < 0.9 or s.L < 8 or not self.free(s):
            return
        n = int(s.L / 1.6)
        for i in range(n + 1):
            x = 0.1 + i * (s.L - 0.2) / n
            a, b = s.uv(x, 0.9), s.uv(x, 1.7)
            m.tube(METAL, [m.F.W(*a, g - 0.1), m.F.W(*b, g + 4.1)], 0.06, (34, 48, 82), 6)
            if i < n and i % 3 != 1:
                w = (s.L - 0.2) / n
                c = [s.P(x + 0.1, g + 0.5, 1.0), s.P(x + w - 0.1, g + 0.5, 1.0), s.P(x + w - 0.1, g + 3.5, 1.59), s.P(x + 0.1, g + 3.5, 1.59)]
                for k in (1, -1):
                    d.face(METAL, *c, (*(k * s.n), 0), (222, 116, 40))
        s.box(m, 0, s.L, g + 4.05, g + 4.2, (34, 48, 82), 1.8, 0.0, METAL)


CASE = [Rivofarm if n == 158 else type(f"Blocco{n}", (Blocco,), {"N": n}) for n in BLOCKS]
