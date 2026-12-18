"""The row of houses round Ristorante Da Renato on the Via Cantonale of Magliaso, both sides of the road, as the open
street photos show them (v3.2, 2026-12-18, michi: "quella striscia di case dove c'è il renato, entrambi i lati").

Da Renato itself is da_renato.py. Here, one house at a time (HOUSES), the street facades are rebuilt by hand:

- the outline of each house is the swissBUILDINGS3D wall line of the built level, squared off (measured once from the
  level, kept here as numbers); every facade listed in a house's spec is rebuilt from the ground to the eaves: a
  plaster sheet with the openings cut into it, reveals, window frames and glass, sills, shutters (open, louvered),
  roller blinds, fabric awnings, balconies with railings, string courses, brick pilasters, shop fronts with their
  fascia signs and awnings, garage doors and the house door, each where the photos have it;
- the old pieces of those facades (the walls, the painted openings, the 3D frames of facade_relief, the flower
  boxes of house_extras, the signs of shopfronts.py) are cut out of the merged building shapes by the centroid of
  each triangle (every geometry of the DAE, also the far ones of lod), in a slab round the facade's plane;
- the roofs stay as the survey made them (roof_details' rims and ridges with them); a house whose photos show tiles
  gets its roof triangles moved to the tile material.

The ground of each facade is read from the level's terrain along a line 1 m in front of it, so the plinth meets the
pavement. Photos: Mapillary (CC BY-SA 4.0) on the draft release foto-fila-renato (foto_fila.yml, site_photos.py),
never in git.

A finishing step (after negozi_magliaso, before lod); alone: python build_level.py --finish fila_renato.
Not idempotent: it refuses a level that has the shape already.
"""
import json, math, os, re, time, zipfile
import numpy as np
import shapely
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import bng
import optimize_level
from config import LEVEL_NAME
from da_renato import rewrite_dae, _font, INTER, INTER_B, INTER_L

GROUP = "fila_renato"
CUT_GROUPS = ("buildings", "props/shopfronts")
KEEP_MATS = ("bld_roof",)                 # never cut: the survey's roofs
DW = 0.04                                 # the new plaster stands this far in front of the old wall plane
REVEAL = 0.16                             # depth of the reveals
SCRIPT = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-BoldItalic.ttf"

# colours (sRGB) read from the photos
CREAM = (238, 224, 198)
WHITE = (240, 238, 232)
BRICK = (178, 96, 66)
DARK_BROWN = (74, 52, 38)
MAROON = (128, 36, 34)
OCHRE_BAND = (168, 128, 74)
YELLOW_CREAM = (240, 226, 178)
BEIGE = (222, 204, 170)
STONE = (206, 202, 192)
GREY_PLINTH = (150, 148, 142)
ALU = (190, 192, 194)
FRAME_WHITE = (236, 236, 232)
BLIND_BROWN = (96, 70, 50)
BLIND_GREY = (150, 148, 140)
GLASS = (255, 255, 255)

PLASTER_MEAN, SHUTTER_MEAN, BLIND_MEAN, CLOTH_MEAN = 232.0, 190.0, 185.0, 225.0


def tint(rgb, mean):
    return tuple(int(min(255, c * 255 / mean)) for c in rgb)


# ------------------------------------------------------------------ the houses
# outline: the wall line (squared off from the level's walls, counter-clockwise or not: the outward side is found).
# facades: {edge index: spec}; edge i runs from outline[i] to outline[i+1]; s along it in metres from outline[i].
# Openings: (kind, s0, s1, z0, z1, options) with z relative to the facade's ground.
def _grid(s0, s1, n, w, z0, z1, kind="win", **kw):
    """n openings of width w spread evenly over s0..s1."""
    if n == 1:
        c = [(s0 + s1) / 2]
    else:
        c = list(np.linspace(s0 + w / 2, s1 - w / 2, n))
    return [(kind, x - w / 2, x + w / 2, z0, z1, dict(kw)) for x in c]


HOUSES = {
    # South side, at the end of the bridge: cream, brick pilasters, wide dark eaves; ground floor a shop (purple
    # awning band) and two brown roll doors, the entrance under a small canopy at the west end (photos 2016-08-10,
    # 2019-10-27, 2021-03-20 from the bridge and from the junction opposite).
    "votta": {
        "outline": [(820.24, -1071.08), (831.8, -1058.37), (840.37, -1066.17), (830.67, -1076.84), (826.89, -1073.4),
                    (825.03, -1075.44)],
        "eave": 306.35, "wall": CREAM, "plinth": (0.35, GREY_PLINTH), "tiles": True,
        "eaves": (0.95, DARK_BROWN, (92, 66, 48)),
        "facades": {
            0: {  # north-west, along the road (17.2 m): W corner -> N corner
                "pilasters": [(0.0, 0.42, BRICK), (3.25, 3.7, BRICK), (11.5, 12.0, BRICK), (16.8, 17.2, BRICK)],
                "open": [("door", 0.9, 2.2, 0.15, 2.35, dict(color=DARK_BROWN, glass=True)),
                         ("win", 1.1, 2.1, 3.4, 4.9, dict(blind=0.0, frame=DARK_BROWN)),
                         ("roll", 4.4, 5.9, 0.35, 2.3, dict(color=BLIND_BROWN)),
                         ("roll", 6.9, 8.6, 0.35, 2.4, dict(color=BLIND_BROWN)),
                         ("win", 4.6, 5.6, 3.3, 5.0, dict(blind=1.0, color=BLIND_BROWN, frame=DARK_BROWN)),
                         ("win", 7.4, 8.5, 3.3, 5.0, dict(blind=1.0, color=BLIND_BROWN, frame=DARK_BROWN)),
                         ("win", 9.6, 10.2, 3.7, 4.9, dict(bars=True, frame=DARK_BROWN)),
                         ("shop", 12.4, 16.6, 0.3, 2.5, dict(frame=DARK_BROWN))],
                "canopy": [(0.5, 2.7, 2.6, 1.3, DARK_BROWN)],
                "awning_band": [(12.0, 16.8, 2.55, 3.05, (120, 40, 96))],
                "boards": [(12.6, 16.4, 3.55, 4.25, (246, 246, 244))],
            },
            1: {  # north-east, over the yard (11.6 m)
                "pilasters": [(0.0, 0.42, BRICK), (11.2, 11.6, BRICK)],
                "open": _grid(1.5, 10.0, 3, 1.1, 3.3, 4.9, blind=0.3, color=BLIND_BROWN, frame=DARK_BROWN)
                + [("roll", 1.6, 4.6, 0.35, 2.4, dict(color=BLIND_BROWN)), ("door", 6.0, 7.0, 0.15, 2.3, dict(color=DARK_BROWN)),
                   ("win", 8.2, 9.6, 0.9, 2.3, dict(blind=0.5, color=BLIND_BROWN, frame=DARK_BROWN))],
            },
            2: {"pilasters": [(0.0, 0.42, BRICK)],
                "open": _grid(1.2, 13.4, 4, 1.1, 3.3, 4.9, blind=0.5, color=BLIND_BROWN, frame=DARK_BROWN)
                + _grid(1.2, 13.4, 4, 1.1, 0.9, 2.3, blind=0.6, color=BLIND_BROWN, frame=DARK_BROWN)},
            3: {"open": _grid(0.8, 4.3, 2, 1.0, 3.3, 4.9, blind=0.4, color=BLIND_BROWN, frame=DARK_BROWN)},
            5: {"pilasters": [(2.4, 2.76, BRICK)], "open": _grid(0.6, 2.2, 1, 0.9, 3.3, 4.9, blind=0.4, color=BLIND_BROWN, frame=DARK_BROWN)},
        },
    },
    # North side, the corner of the lane up to Magliaso village: white, four storeys, maroon louvered shutters; the
    # Focacceria Siciliana at the south corner (striped awning, sign with the phone number, glass door up two steps),
    # a balcony on the east face (2012-01-06 and 2019-10-27 photos from the cantonale and the lane).
    "focacceria": {
        "outline": [(811.94, -1012.28), (821.73, -1006.81), (818.34, -1000.75), (822.81, -998.25), (825.37, -1002.84),
                    (828.12, -1001.31), (824.51, -994.84), (832.83, -990.19), (833.52, -991.42), (834.27, -991.0),
                    (837.33, -996.48), (845.9, -991.69), (848.8, -996.87), (843.32, -999.93), (844.07, -1001.29),
                    (841.0, -1003.01), (842.94, -1006.47), (836.46, -1010.09), (834.52, -1006.62), (828.75, -1009.85),
                    (826.73, -1006.24), (824.82, -1007.31), (833.74, -1023.27), (821.8, -1029.94)],
        "eave": 312.3, "wall": WHITE, "plinth": (0.45, (168, 166, 160)), "tiles": True,
        "eaves": (0.7, (120, 84, 60), (210, 206, 196)),
        "facades": {
            22: {  # south-east, to the cantonale (13.7 m): east corner -> south corner
                "open": [("win", 1.6, 2.8, 0.9, 2.4, dict(closed=MAROON, frame=FRAME_WHITE)),
                         ("win", 5.8, 7.0, 0.9, 2.4, dict(closed=MAROON, frame=FRAME_WHITE)),
                         ("door", 10.5, 12.5, 0.25, 2.55, dict(color=FRAME_WHITE, glass=True))]
                + [w for z in (4.2, 7.1, 10.0) for w in _grid(1.4, 12.4, 3, 1.15, z, z + 1.45, closed=MAROON)],
                "awnings": [(10.1, 12.9, 2.95, 1.0, 0.45, (196, 52, 44), True)],
                "signs": [("focacceria", 9.6, 13.4, 3.25, 3.95)],
            },
            21: {  # north-east, over the yard (18.3 m)
                "open": [w for z in (4.2, 7.1, 10.0) for w in _grid(2.0, 16.3, 4, 1.15, z, z + 1.45, shutters=MAROON)]
                + _grid(2.0, 16.3, 3, 1.15, 0.9, 2.4, shutters=MAROON),
                "balconies": [(8.2, 10.8, 3.3, 1.1, "bars"), (8.2, 10.8, 6.2, 1.1, "bars")],
            },
            0: {  # north-west, up the lane (11.2 m)
                "open": [w for z in (1.0, 4.2, 7.1, 10.0) for w in _grid(1.6, 9.6, 3, 1.15, z, z + 1.45, closed=MAROON)],
            },
            23: {  # south-west, along the lane (20.2 m)
                "open": [w for z in (4.2, 7.1, 10.0) for w in _grid(1.8, 18.4, 5, 1.15, z, z + 1.45, closed=MAROON)]
                + [("win", 1.6, 2.7, 0.9, 2.4, dict(closed=MAROON)), ("door", 8.6, 9.8, 0.15, 2.4, dict(color=(110, 40, 36))),
                   ("win", 13.0, 14.1, 0.9, 2.4, dict(closed=MAROON)), ("win", 16.6, 17.7, 0.9, 2.4, dict(closed=MAROON))],
            },
        },
    },
    # South side, east of the bridge: pale yellow, two floors over shops, brown string courses, white sun blinds over
    # the windows, balconies at the east end, red shop awning (2012, 2019 photos along the cantonale).
    "gialla": {
        "outline": [(838.78, -1051.08), (853.66, -1040.46), (859.45, -1048.56), (849.16, -1055.9), (848.11, -1054.43),
                    (843.51, -1057.71)],
        "eave": 309.0, "wall": YELLOW_CREAM, "plinth": (0.3, GREY_PLINTH),
        "eaves": (0.8, (110, 78, 54), (206, 196, 170)),
        "facades": {
            0: {  # north-west, to the road (18.3 m): west -> north
                "bands": [(3.05, 3.3, OCHRE_BAND), (5.95, 6.15, OCHRE_BAND)],
                "open": [("shop", 0.8, 5.2, 0.25, 2.6, dict(frame=ALU, door=(2.6, 3.6))),
                         ("shop", 6.2, 10.4, 0.25, 2.6, dict(frame=ALU, door=(8.8, 9.8))),
                         ("door", 11.2, 12.4, 0.15, 2.4, dict(color=DARK_BROWN, glass=True)),
                         ("shop", 13.2, 17.4, 0.25, 2.6, dict(frame=ALU))]
                + [w for z in (4.0, 6.85) for w in _grid(1.0, 13.6, 5, 1.2, z, z + 1.4, blind=0.35, color=BLIND_GREY)],
                "awnings": [(0.6, 5.4, 2.9, 1.3, 0.55, (176, 36, 34))]
                + [(x - 0.75, x + 0.75, z + 1.55, 0.55, 0.8, (236, 234, 226)) for z in (4.0, 6.85) for x in
                   np.linspace(1.6, 13.0, 5)],
                "balconies": [(14.4, 18.0, 3.4, 1.3, "bars"), (14.4, 18.0, 6.25, 1.3, "bars")],
                "boards": [(13.4, 17.2, 2.7, 3.0, (230, 226, 214))],
            },
            1: {  # north-east (10 m)
                "bands": [(3.05, 3.3, OCHRE_BAND), (5.95, 6.15, OCHRE_BAND)],
                "open": [w for z in (4.0, 6.85) for w in _grid(1.5, 8.5, 2, 1.6, z, z + 1.9, kind="win", rail=True,
                                                               blind=0.3, color=BLIND_GREY)]
                + [("roll", 1.5, 4.5, 0.25, 2.5, dict(color=BLIND_GREY)), ("door", 6.0, 7.0, 0.15, 2.3, dict(color=DARK_BROWN))],
                "balconies": [(0.8, 9.2, 3.4, 1.2, "bars"), (0.8, 9.2, 6.25, 1.2, "bars")],
            },
            5: {  # south-west, to the bridge (8.6 m)
                "bands": [(3.05, 3.3, OCHRE_BAND), (5.95, 6.15, OCHRE_BAND)],
                "open": [w for z in (4.0, 6.85) for w in _grid(1.5, 7.0, 2, 1.1, z, z + 1.4, blind=0.4, color=BLIND_GREY)],
            },
        },
    },
    # North side: two floors, cream, the ground floor shops under a deep flat concrete canopy that turns the corner
    # (2019-10-27 photos from the east).
    "pensilina": {
        "outline": [(846.85, -989.69), (871.23, -979.69), (876.47, -992.46), (866.25, -996.65), (869.41, -1004.35),
                    (856.02, -1009.84), (852.87, -1002.15), (852.09, -1002.47)],
        "eave": 306.4, "wall": (242, 226, 200), "plinth": (0.25, GREY_PLINTH), "tiles": True,
        "eaves": (0.6, (150, 110, 80), (230, 224, 214)),
        "facades": {
            4: {  # south-east, to the road (14.5 m): east -> south
                "open": [("shop", 0.8, 6.2, 0.2, 2.75, dict(frame=(70, 70, 72), door=(3.0, 4.6))),
                         ("shop", 7.4, 13.6, 0.2, 2.75, dict(frame=(70, 70, 72), door=(10.0, 11.6)))]
                + _grid(1.2, 13.4, 4, 1.25, 4.1, 5.5, shutters=(120, 80, 56)),
                "canopy": [(-0.4, 14.9, 3.05, 3.2, (240, 238, 232), 0.32)],
                "boards": [(1.0, 5.6, 2.8, 3.0, (176, 30, 36)), (8.0, 12.8, 2.8, 3.0, (32, 100, 60))],
            },
            5: {  # south-west (8.3 m)
                "open": [("shop", 0.6, 4.6, 0.2, 2.75, dict(frame=(70, 70, 72)))]
                + _grid(1.0, 7.3, 2, 1.2, 4.1, 5.5, shutters=(120, 80, 56)),
                "canopy": [(-0.4, 5.2, 3.05, 3.2, (240, 238, 232), 0.32)],
            },
        },
    },
    # North side, the next house east: three floors, pinkish beige with white corner stones, brown shutters, a shop
    # on the ground floor ("Studio", credits; 2012-01-06 and 2019-10-27).
    "beige": {
        "outline": [(882.5, -1004.2), (879.97, -993.25), (893.08, -990.23), (895.61, -1001.18)],
        "eave": 309.8, "wall": (232, 206, 184), "plinth": (0.4, (176, 170, 160)), "tiles": True,
        "eaves": (0.75, (110, 76, 54), (220, 210, 196)),
        "facades": {
            3: {  # south-east, to the road (13.45 m): east -> south
                "quoins": [(-0.04, 0.55, (246, 244, 238)), (12.9, 13.49, (246, 244, 238))],
                "bands": [(3.1, 3.3, (246, 244, 238))],
                "open": [("shop", 1.0, 5.4, 0.25, 2.7, dict(frame=(60, 60, 62), door=(4.2, 5.4))),
                         ("shop", 7.0, 12.2, 0.25, 2.7, dict(frame=(60, 60, 62)))]
                + [w for z in (4.0, 6.9) for w in _grid(1.4, 12.0, 4, 1.1, z, z + 1.5, shutters=(104, 70, 46))],
                "boards": [(7.3, 11.9, 2.75, 3.0, (240, 240, 236))],
            },
            0: {  # south-west (11.2 m)
                "quoins": [(-0.04, 0.55, (246, 244, 238)), (10.7, 11.24, (246, 244, 238))],
                "bands": [(3.1, 3.3, (246, 244, 238))],
                "open": [w for z in (1.0, 4.0, 6.9) for w in _grid(2.4, 8.8, 2, 1.1, z, z + 1.5, shutters=(104, 70, 46))],
            },
        },
    },
}


# ------------------------------------------------------------------ geometry
class Mesh:
    """Triangles by material, with normals, world-scale uvs and colours."""

    def __init__(self):
        self.parts = {}

    def tri(self, mat, P, n, uv, col, a=255):
        P = np.asarray(P, float)
        nn = np.cross(P[1] - P[0], P[2] - P[0])
        if np.linalg.norm(nn) < 1e-10:
            return
        uv = np.asarray(uv, float)
        if np.dot(nn, n) < 0:
            P, uv = P[[0, 2, 1]], uv[[0, 2, 1]]
        d = self.parts.setdefault(mat, ([], [], [], []))
        n = np.asarray(n, float)
        d[0].append(P); d[1].append(np.repeat(n[None] / np.linalg.norm(n), 3, 0))
        d[2].append(uv); d[3].append(np.repeat(np.asarray([*col, a], float)[None] / 255.0, 3, 0))

    def quad(self, mat, P, n, uv, col):
        self.tri(mat, [P[0], P[1], P[2]], n, [uv[0], uv[1], uv[2]], col)
        self.tri(mat, [P[0], P[2], P[3]], n, [uv[0], uv[2], uv[3]], col)

    def builder(self):
        mb = bng.MeshBuilder()
        for mat, (P, Nn, UV, C) in self.parts.items():
            mb.add(mat, np.concatenate(P).reshape(-1, 3), uvs=np.concatenate(UV).reshape(-1, 2),
                   normals=np.concatenate(Nn).reshape(-1, 3), colors=np.concatenate(C).reshape(-1, 4))
        return mb

    def triangles(self):
        return sum(len(p[0]) for p in self.parts.values())


class Frame:
    """A facade: u along the wall (from p0), d out of it, z up (absolute heights)."""

    def __init__(self, p0, p1, out):
        self.p0 = np.asarray(p0, float)
        v = np.asarray(p1, float) - self.p0
        self.L = float(np.linalg.norm(v))
        self.t = v / self.L
        self.n = np.asarray(out, float)
        # seen from outside, the viewer's right is (-n_y, n_x): text runs along -t where t points the other way
        self.mirror = float(np.dot(self.t, (-self.n[1], self.n[0]))) < 0

    def P(self, u, d, z):
        xy = self.p0 + u * self.t + d * self.n
        return np.array([xy[0], xy[1], z])

    def N(self, a):
        """World normal of a frame direction (du, dd, dz)."""
        return np.array([*(a[0] * self.t + a[1] * self.n), a[2]])

    def rect(self, m, mat, u0, u1, d, z0, z1, col, tile=1.0, facing=1, uv=None):
        """A face parallel to the wall at depth d, facing out (facing=1) or in."""
        P = [self.P(u0, d, z0), self.P(u1, d, z0), self.P(u1, d, z1), self.P(u0, d, z1)]
        if uv is None:
            uv = [(u0 / tile, z0 / tile), (u1 / tile, z0 / tile), (u1 / tile, z1 / tile), (u0 / tile, z1 / tile)]
        m.quad(mat, P, self.N((0, facing, 0)), uv, col)

    def box(self, m, mat, u0, u1, d0, d1, z0, z1, col, tile=1.0, skip=(), cols=None, front_uv=None):
        c = lambda k: (cols or {}).get(k, col)
        if "+d" not in skip:
            self.rect(m, mat, u0, u1, d1, z0, z1, c("+d"), tile, 1, front_uv)
        if "-d" not in skip:
            self.rect(m, mat, u0, u1, d0, z0, z1, c("-d"), tile, -1)
        if "+u" not in skip:
            m.quad(mat, [self.P(u1, d0, z0), self.P(u1, d1, z0), self.P(u1, d1, z1), self.P(u1, d0, z1)], self.N((1, 0, 0)),
                   [(d0 / tile, z0 / tile), (d1 / tile, z0 / tile), (d1 / tile, z1 / tile), (d0 / tile, z1 / tile)], c("+u"))
        if "-u" not in skip:
            m.quad(mat, [self.P(u0, d1, z0), self.P(u0, d0, z0), self.P(u0, d0, z1), self.P(u0, d1, z1)], self.N((-1, 0, 0)),
                   [(d1 / tile, z0 / tile), (d0 / tile, z0 / tile), (d0 / tile, z1 / tile), (d1 / tile, z1 / tile)], c("-u"))
        if "+z" not in skip:
            m.quad(mat, [self.P(u0, d0, z1), self.P(u1, d0, z1), self.P(u1, d1, z1), self.P(u0, d1, z1)], (0, 0, 1),
                   [(u0 / tile, d0 / tile), (u1 / tile, d0 / tile), (u1 / tile, d1 / tile), (u0 / tile, d1 / tile)], c("+z"))
        if "-z" not in skip:
            m.quad(mat, [self.P(u0, d1, z0), self.P(u1, d1, z0), self.P(u1, d0, z0), self.P(u0, d0, z0)], (0, 0, -1),
                   [(u0 / tile, d1 / tile), (u1 / tile, d1 / tile), (u1 / tile, d0 / tile), (u0 / tile, d0 / tile)], c("-z"))


def _outward(outline):
    ring = shapely.Polygon(outline)
    ccw = ring.exterior.is_ccw
    out = []
    for i in range(len(outline)):
        a, b = np.asarray(outline[i], float), np.asarray(outline[(i + 1) % len(outline)], float)
        t = (b - a) / np.linalg.norm(b - a)
        n = np.array([t[1], -t[0]]) if ccw else np.array([-t[1], t[0]])
        out.append(n)
    return out


# ------------------------------------------------------------------ one facade
def facade(m, F, zg, ztop, spec, wall, plinth):
    """The rebuilt facade over u 0..F.L, ground zg, wall top ztop."""
    P = tint(wall, PLASTER_MEAN)
    ext = DW                                             # the sheet runs past the corners to close them
    U0, U1 = -ext, F.L + ext
    zb = zg - 0.5                                        # down into the ground
    holes = []
    for kind, s0, s1, z0, z1, o in spec.get("open", []):
        holes.append((s0, s1, zg + z0, zg + z1))
    for s0, s1, z0, z1, col in spec.get("boards", []):
        pass
    # the sheet: a grid over the hole edges, cells outside the holes
    us = sorted({U0, U1, *[h[0] for h in holes], *[h[1] for h in holes]})
    ph, pc = plinth
    zp = zg + ph
    zs = sorted({zb, ztop, zp, *[h[2] for h in holes], *[h[3] for h in holes]})
    zs = [z for z in zs if zb <= z <= ztop]
    for a, b in zip(us[:-1], us[1:]):
        for c, e in zip(zs[:-1], zs[1:]):
            um, zm = (a + b) / 2, (c + e) / 2
            if any(h[0] < um < h[1] and h[2] < zm < h[3] for h in holes):
                continue
            if zm < zp:
                F.rect(m, "mp_fila_plaster", a, b, DW + 0.02, c, e, tint(pc, PLASTER_MEAN), 2.0)
            else:
                F.rect(m, "mp_fila_plaster", a, b, DW, c, e, P, 2.0)
    # the plinth's top edge
    if ph > 0:
        F.rect(m, "mp_fila_plaster", U0, U1, DW, zp, zp + 0.0, P)
        m.quad("mp_fila_plaster", [F.P(U0, DW, zp), F.P(U1, DW, zp), F.P(U1, DW + 0.02, zp), F.P(U0, DW + 0.02, zp)],
               (0, 0, 1), [(0, 0), (1, 0), (1, 0.02), (0, 0.02)], tint(pc, PLASTER_MEAN))
    # reveals
    for (s0, s1, z0, z1) in holes:
        r = -REVEAL
        F.box(m, "mp_fila_plaster", s0, s1, r, DW, z0, z1, P, 2.0, skip=("+d", "-d"),
              cols={})                                   # the box's sides face out of the box: flip them below
    # (the reveal faces must look into the hole: draw them again turned in, the outward ones are hidden by the
    #  wall's back anyway)
    for (s0, s1, z0, z1) in holes:
        r = -REVEAL
        m.quad("mp_fila_plaster", [F.P(s0, r, z0), F.P(s0, DW, z0), F.P(s0, DW, z1), F.P(s0, r, z1)], F.N((1, 0, 0)),
               [(0, z0 / 2), (0.1, z0 / 2), (0.1, z1 / 2), (0, z1 / 2)], P)
        m.quad("mp_fila_plaster", [F.P(s1, DW, z0), F.P(s1, r, z0), F.P(s1, r, z1), F.P(s1, DW, z1)], F.N((-1, 0, 0)),
               [(0, z0 / 2), (0.1, z0 / 2), (0.1, z1 / 2), (0, z1 / 2)], P)
        m.quad("mp_fila_plaster", [F.P(s0, r, z1), F.P(s1, r, z1), F.P(s1, DW, z1), F.P(s0, DW, z1)], (0, 0, -1),
               [(s0 / 2, 0), (s1 / 2, 0), (s1 / 2, 0.1), (s0 / 2, 0.1)], P)
        m.quad("mp_fila_plaster", [F.P(s0, DW, z0), F.P(s1, DW, z0), F.P(s1, r, z0), F.P(s0, r, z0)], (0, 0, 1),
               [(s0 / 2, 0), (s1 / 2, 0), (s1 / 2, 0.1), (s0 / 2, 0.1)], P)
    # pilasters (brick), full height
    for s0, s1, col in spec.get("pilasters", []):
        F.box(m, "mp_fila_brick", max(s0, U0), min(s1, U1), DW, DW + 0.025, zp, ztop, tint(col, 150.0), 0.5,
              skip=("-d",))
    # string courses
    for z0, z1, col in spec.get("bands", []):
        F.box(m, "mp_fila_plaster", U0, U1, DW, DW + 0.035, zg + z0, zg + z1, tint(col, PLASTER_MEAN), 2.0, skip=("-d",))
    for kind, s0, s1, z0, z1, o in spec.get("open", []):
        OPEN[kind](m, F, s0, s1, zg + z0, zg + z1, o)
    for s0, s1, z0, z1, col in spec.get("boards", []):
        F.box(m, "mp_fila_metal", s0, s1, DW, DW + 0.06, zg + z0, zg + z1, col, skip=("-d",))
    for s0, s1, z0, z1, col in spec.get("awning_band", []):
        # a shop awning rolled up: a box with a sloping front
        F.box(m, "mp_fila_cloth", s0, s1, DW, DW + 0.25, zg + z0, zg + z1, tint(col, CLOTH_MEAN), skip=("-d",))
    for c in spec.get("canopy", []):
        s0, s1, z, depth, col = c[:5]
        th = c[5] if len(c) > 5 else 0.16
        F.box(m, "mp_fila_plaster" if th > 0.2 else "mp_fila_metal", s0, s1, DW, DW + depth, zg + z, zg + z + th,
              tint(col, PLASTER_MEAN) if th > 0.2 else col, 2.0, skip=("-d",))
    for s0, s1, col in spec.get("quoins", []):           # corner stones: alternating long and short blocks
        z, k = zp, 0
        while z < ztop - 0.05:
            z1 = min(z + 0.32, ztop)
            a, b = (s0, s1) if k % 2 == 0 else ((s0, s0 + (s1 - s0) * 0.65) if s0 < 1 else (s1 - (s1 - s0) * 0.65, s1))
            F.box(m, "mp_fila_plaster", a, b, DW, DW + 0.02, z + 0.015, z1 - 0.015, tint(col, PLASTER_MEAN), 2.0,
                  skip=("-d",))
            z, k = z1, k + 1
    for b in spec.get("balconies", []):
        balcony(m, F, zg, *b)
    for a in spec.get("awnings", []):
        awning(m, F, zg, *a)
    for sg in spec.get("signs", []):
        sign(m, F, zg, *sg)


def _glass(m, F, s0, s1, z0, z1, d=-REVEAL + 0.04):
    F.rect(m, "mp_fila_glass", s0, s1, d, z0, z1, GLASS, uv=[(0, 0), (1, 0), (1, 1), (0, 1)])


def _frame(m, F, s0, s1, z0, z1, col, d=-REVEAL + 0.02, w=0.06, mullion=True, transom=None):
    t = 0.05
    F.box(m, "mp_fila_metal", s0, s0 + w, d, d + t, z0, z1, col, skip=("-d",))
    F.box(m, "mp_fila_metal", s1 - w, s1, d, d + t, z0, z1, col, skip=("-d",))
    F.box(m, "mp_fila_metal", s0 + w, s1 - w, d, d + t, z0, z0 + w, col, skip=("-d",))
    F.box(m, "mp_fila_metal", s0 + w, s1 - w, d, d + t, z1 - w, z1, col, skip=("-d",))
    if mullion and s1 - s0 > 0.75:
        c = (s0 + s1) / 2
        F.box(m, "mp_fila_metal", c - w / 2, c + w / 2, d, d + t, z0 + w, z1 - w, col, skip=("-d",))
    if transom:
        F.box(m, "mp_fila_metal", s0 + w, s1 - w, d, d + t, transom - w / 2, transom + w / 2, col, skip=("-d",))


def _sill(m, F, s0, s1, z0, col=STONE):
    F.box(m, "mp_fila_plaster", s0 - 0.05, s1 + 0.05, -REVEAL + 0.02, DW + 0.05, z0 - 0.05, z0, tint(col, PLASTER_MEAN), 2.0)


def win(m, F, s0, s1, z0, z1, o):
    _glass(m, F, s0, s1, z0, z1)
    frame = o.get("frame", FRAME_WHITE)
    _frame(m, F, s0, s1, z0, z1, frame)
    _sill(m, F, s0, s1, z0)
    bl = o.get("blind")
    if bl:                                               # roller blind down to this fraction of the height
        zb = z1 - bl * (z1 - z0)
        F.rect(m, "mp_fila_blind", s0, s1, -REVEAL + 0.08, zb, z1, tint(o.get("color", BLIND_BROWN), BLIND_MEAN),
               uv=[(0, 0), ((s1 - s0) / 1.0, 0), ((s1 - s0) / 1.0, (z1 - zb) / 1.0), (0, (z1 - zb) / 1.0)])
    sh = o.get("shutters")
    if sh:                                               # two open louvered leaves on the wall
        col = tint(sh, SHUTTER_MEAN)
        w = (s1 - s0) / 2 + 0.03
        for a, b in ((s0 - w - 0.02, s0 - 0.02), (s1 + 0.02, s1 + w + 0.02)):
            F.box(m, "mp_fila_shutter", a, b, DW + 0.01, DW + 0.045, z0 - 0.02, z1 + 0.02, col, skip=("-d",),
                  front_uv=[(0, 0), (1, 0), (1, 1), (0, 1)])
    if o.get("closed"):                                  # shutters closed in the reveal
        col = tint(o["closed"], SHUTTER_MEAN)
        c = (s0 + s1) / 2
        for a, b in ((s0, c - 0.005), (c + 0.005, s1)):
            F.rect(m, "mp_fila_shutter", a, b, -0.05, z0, z1, col, uv=[(0, 0), (1, 0), (1, 1), (0, 1)])
    if o.get("bars"):
        for x in np.linspace(s0 + 0.1, s1 - 0.1, max(2, int((s1 - s0) / 0.12))):
            F.box(m, "mp_fila_metal", x - 0.012, x + 0.012, -0.02, 0.0, z0 + 0.02, z1 - 0.02, (60, 60, 60), skip=("-d",))
    if o.get("rail"):                                    # a French window's rail
        F.box(m, "mp_fila_metal", s0, s1, DW + 0.02, DW + 0.05, z0 + 0.95, z0 + 1.0, (50, 50, 50), skip=("-d",))
        for x in np.linspace(s0 + 0.05, s1 - 0.05, max(3, int((s1 - s0) / 0.11))):
            F.box(m, "mp_fila_metal", x - 0.01, x + 0.01, DW + 0.025, DW + 0.045, z0, z0 + 0.95, (50, 50, 50), skip=("-d",))


def door(m, F, s0, s1, z0, z1, o):
    col = o.get("color", DARK_BROWN)
    if o.get("glass"):
        _glass(m, F, s0, s1, z0, z1)
        _frame(m, F, s0, s1, z0, z1, col, transom=z1 - 0.5)
    else:
        F.rect(m, "mp_fila_wood", s0, s1, -REVEAL + 0.05, z0, z1, tint(col, SHUTTER_MEAN),
               uv=[(0, 0), (1, 0), (1, 1), (0, 1)])
    F.box(m, "mp_fila_plaster", s0 - 0.1, s1 + 0.1, -REVEAL, DW + 0.25, z0 - 0.15, z0, tint(STONE, PLASTER_MEAN), 2.0)


def roll(m, F, s0, s1, z0, z1, o):
    """A garage or shop roller door, down."""
    F.rect(m, "mp_fila_blind", s0, s1, -REVEAL + 0.06, z0, z1, tint(o.get("color", BLIND_BROWN), BLIND_MEAN),
           uv=[(0, 0), ((s1 - s0) * 0.7, 0), ((s1 - s0) * 0.7, (z1 - z0) * 0.7), (0, (z1 - z0) * 0.7)])


def shop(m, F, s0, s1, z0, z1, o):
    F.rect(m, "mp_fila_shopglass", s0, s1, -REVEAL + 0.06, z0, z1, GLASS,
           uv=[(0, 0), ((s1 - s0) / 3.0, 0), ((s1 - s0) / 3.0, 1), (0, 1)])
    col = o.get("frame", ALU)
    _frame(m, F, s0, s1, z0, z1, col, d=-REVEAL + 0.04, w=0.07, mullion=False)
    n = max(1, int(round((s1 - s0) / 1.6)))
    for x in np.linspace(s0, s1, n + 1)[1:-1]:
        F.box(m, "mp_fila_metal", x - 0.035, x + 0.035, -REVEAL + 0.04, -REVEAL + 0.09, z0, z1, col, skip=("-d",))
    if o.get("door"):
        a, b = o["door"]
        F.box(m, "mp_fila_metal", a - 0.035, a + 0.035, -REVEAL + 0.04, -REVEAL + 0.09, z0, z1, col, skip=("-d",))
        F.box(m, "mp_fila_metal", b - 0.035, b + 0.035, -REVEAL + 0.04, -REVEAL + 0.09, z0, z1, col, skip=("-d",))
        F.box(m, "mp_fila_metal", a, b, -REVEAL + 0.04, -REVEAL + 0.09, z0 + 2.1, z0 + 2.17, col, skip=("-d",))
    F.box(m, "mp_fila_plaster", s0 - 0.05, s1 + 0.05, -REVEAL, DW + 0.04, z0 - 0.08, z0, tint(STONE, PLASTER_MEAN), 2.0)


OPEN = {"win": win, "door": door, "roll": roll, "shop": shop}


def balcony(m, F, zg, s0, s1, z, depth, rail="bars", col=WHITE, rail_col=(52, 52, 52)):
    """A cantilevered slab with a railing on its three free sides."""
    z = zg + z
    F.box(m, "mp_fila_plaster", s0, s1, DW, DW + depth, z - 0.16, z, tint(col, PLASTER_MEAN), 2.0, skip=("-d",))
    h = 1.0
    if rail == "solid":
        for (a, b, d0, d1) in ((s0, s1, DW + depth - 0.1, DW + depth), (s0, s0 + 0.1, DW, DW + depth), (s1 - 0.1, s1, DW, DW + depth)):
            F.box(m, "mp_fila_plaster", a, b, d0, d1, z, z + h, tint(col, PLASTER_MEAN), 2.0, skip=("-d",) if d0 == DW else ())
        return
    if rail == "glass":
        F.rect(m, "mp_fila_glass", s0, s1, DW + depth - 0.04, z + 0.05, z + h - 0.05, GLASS, uv=[(0, 0), (1, 0), (1, 1), (0, 1)])
    # top rail and posts / bars
    for (a, b, d0, d1) in ((s0, s1, DW + depth - 0.05, DW + depth), (s0, s0 + 0.05, DW, DW + depth), (s1 - 0.05, s1, DW, DW + depth)):
        F.box(m, "mp_fila_metal", a, b, d0, d1, z + h - 0.05, z + h, rail_col)
        F.box(m, "mp_fila_metal", a, b, d0, d1, z + 0.08, z + 0.12, rail_col)
    if rail == "bars":
        for x in np.arange(s0 + 0.06, s1 - 0.03, 0.12):
            F.box(m, "mp_fila_metal", x - 0.01, x + 0.01, DW + depth - 0.035, DW + depth - 0.015, z, z + h, rail_col, skip=("-d",))
        for d in np.arange(DW + 0.12, DW + depth - 0.05, 0.12):
            for x in (s0 + 0.025, s1 - 0.025):
                F.box(m, "mp_fila_metal", x - 0.01, x + 0.01, d - 0.01, d + 0.01, z, z + h, rail_col)
    if rail == "wood":
        for k in range(6):
            zz = z + 0.15 + k * 0.14
            F.box(m, "mp_fila_wood", s0, s1, DW + depth - 0.05, DW + depth - 0.01, zz, zz + 0.1, tint((132, 86, 52), SHUTTER_MEAN))


def awning(m, F, zg, s0, s1, z, depth, drop, col, striped=False):
    """A fabric awning out from the wall at z (relative), sloping down depth m out and drop m down, with a valance."""
    z = zg + z
    mat = "mp_fila_stripes" if striped else "mp_fila_cloth"
    c = (255, 255, 255) if striped else tint(col, CLOTH_MEAN)
    a, b = F.P(s0, DW, z), F.P(s1, DW, z)
    c1, d1 = F.P(s1, DW + depth, z - drop), F.P(s0, DW + depth, z - drop)
    nrm = F.N((0, drop, depth))
    w = (s1 - s0)
    m.quad(mat, [a, b, c1, d1], nrm, [(0, 1), (w, 1), (w, 0), (0, 0)], c)
    m.quad(mat, [d1, c1, b, a], -nrm, [(0, 0), (w, 0), (w, 1), (0, 1)], c)
    F.box(m, mat, s0, s1, DW + depth - 0.01, DW + depth, z - drop - 0.22, z - drop, c, tile=1.0,
          front_uv=[(0, 0.0), (w, 0.0), (w, 0.2), (0, 0.2)])
    for s in (s0, s1):                                   # side arms
        F.box(m, "mp_fila_metal", s - 0.015, s + 0.015, DW, DW + depth, z - drop * 0.9, z - drop * 0.9 + 0.03, (90, 90, 90))


def sign(m, F, zg, cell, s0, s1, z0, z1, d=0.06, A=None):
    """A sign board from the atlas cell on the wall."""
    F.box(m, "mp_fila_metal", s0, s1, DW, DW + d, zg + z0, zg + z1, (235, 235, 235), skip=("-d", "+d"))
    uv = ATLAS.uv(cell)
    if F.mirror:                                         # the face's u runs right to left as seen from the street
        uv = [uv[1], uv[0], uv[3], uv[2]]
    F.rect(m, "mp_fila_atlas", s0, s1, DW + d, zg + z0, zg + z1, (255, 255, 255), uv=uv)


# ------------------------------------------------------------------ textures
class Atlas:
    def __init__(self, size=2048):
        self.S = size
        self.im = Image.new("RGBA", (size, size), (255, 255, 255, 255))
        self.cells, self.x, self.y, self.row = {}, 0, 0, 0

    def put(self, name, img):
        w, h = img.size
        if self.x + w > self.S:
            self.x, self.y, self.row = 0, self.y + self.row + 4, 0
        self.im.paste(img, (self.x, self.y))
        S = self.S
        self.cells[name] = (self.x / S, 1 - (self.y + h) / S, (self.x + w) / S, 1 - self.y / S)
        self.x += w + 4
        self.row = max(self.row, h)

    def uv(self, name):
        u0, v0, u1, v1 = self.cells[name]
        e = 1.5 / self.S
        return [(u0 + e, v0 + e), (u1 - e, v0 + e), (u1 - e, v1 - e), (u0 + e, v1 - e)]


ATLAS = Atlas()


def _noise(n, scale, amp, seed):
    r = np.random.default_rng(seed)
    g = r.standard_normal((n // scale + 2, n // scale + 2))
    im = Image.fromarray(((g - g.min()) / np.ptp(g) * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC)
    return (np.asarray(im, np.float32) / 255 - 0.5) * 2 * amp


def signs():
    A = ATLAS
    # Focacceria Siciliana as the level names every independent shop (shopfronts.parody_name, michi 2026-12-18:
    # every company name a parody), with a made-up number: white board, red script, the phone number in a red band
    im = Image.new("RGBA", (1400, 300), (250, 250, 248, 255))
    d = ImageDraw.Draw(im)
    d.text((700, 105), "Focaccerio Siciliana", font=_font(SCRIPT, 120), fill=(196, 30, 36), anchor="mm")
    d.text((700, 192), "Pizzeria al trancio e da asporto · Rosticceria e Focacceria", font=_font(INTER, 38),
           fill=(120, 30, 30), anchor="mm")
    d.rectangle([420, 222, 980, 288], fill=(200, 32, 38))
    d.text((700, 255), "091 555 27 39", font=_font(INTER_B, 52), fill=(255, 255, 255), anchor="mm")
    A.put("focacceria", im)
    # ergoterapia (blue plate on a post)
    im = Image.new("RGBA", (600, 160), (30, 72, 150, 255))
    d = ImageDraw.Draw(im)
    d.text((300, 80), "ergoterapia", font=_font(INTER_B, 84), fill=(255, 255, 255), anchor="mm")
    A.put("ergo", im)


def textures():
    files = {}
    n = 512
    rng = np.random.default_rng(18)
    y, x = np.mgrid[0:n, 0:n]
    pl = 232 + _noise(n, 64, 6, 1) + _noise(n, 8, 3, 2) + rng.normal(0, 3, (n, n))
    files["t_fila_plaster.png"] = Image.fromarray(np.clip(np.repeat(pl[..., None], 3, -1), 0, 255).astype(np.uint8))
    # brick: 0.5 m tile, courses 6.5 cm, bricks 25 cm, mortar light
    br = np.zeros((n, n, 3), np.float32)
    ch, cw = n * 0.065 / 0.5, n * 0.25 / 0.5
    row = (y / ch).astype(int)
    col = ((x + (row % 2) * cw / 2) / cw).astype(int)
    tone = np.random.default_rng(3).normal(0, 12, (64, 64))[row % 64, col % 64]
    for k, c in enumerate((150, 82, 58)):
        br[..., k] = c + tone * (1.0, 0.7, 0.6)[k] + _noise(n, 4, 6, 4 + k)
    mortar = ((y % ch) < 2.2) | (((x + (row % 2) * cw / 2) % cw) < 2.2)
    br[mortar] = [196, 186, 172]
    files["t_fila_brick.png"] = Image.fromarray(np.clip(br, 0, 255).astype(np.uint8))
    # louvered shutter leaf: frame and slats, grey (tinted)
    sh = np.full((256, 128), 200.0)
    sh[(np.arange(256) % 14 < 4)] = 150
    sh[:10, :] = sh[-10:, :] = 210
    sh[:, :8] = sh[:, -8:] = 210
    sh[120:136, :] = 210
    files["t_fila_shutter.png"] = Image.fromarray(np.clip(np.repeat((sh + rng.normal(0, 3, sh.shape))[..., None], 3, -1), 0, 255).astype(np.uint8))
    # roller blind: horizontal slats 4.5 cm (1 m tile)
    bl = np.full((256, 64), 196.0)
    bl[(np.arange(256) % 12) < 2] = 120
    bl[(np.arange(256) % 12) == 2] = 220
    files["t_fila_blind.png"] = Image.fromarray(np.clip(np.repeat(bl[..., None], 3, -1), 0, 255).astype(np.uint8))
    # cloth: woven grey
    cl = 225 + _noise(256, 16, 5, 9)[:256, :256] + rng.normal(0, 4, (256, 256))
    files["t_fila_cloth.png"] = Image.fromarray(np.clip(np.repeat(cl[..., None], 3, -1), 0, 255).astype(np.uint8))
    # red and white stripes (Focacceria), 1 m = 8 stripes across
    st = np.zeros((64, 256, 3), np.uint8)
    xs = np.arange(256)
    st[:, :] = [244, 242, 236]
    st[:, (xs // 16) % 2 == 0] = [196, 52, 44]
    files["t_fila_stripes.png"] = Image.fromarray(st)
    # glass: dark, the sky's light in its upper part
    gl = np.zeros((64, 64, 3), np.float32) + [44, 50, 56]
    gl += np.linspace(26, -4, 64)[:, None, None]
    files["t_fila_glass.png"] = Image.fromarray(np.clip(gl, 0, 255).astype(np.uint8))
    # a shop window over 3 m: the lit room behind (shelves, goods in colour), a pale sky reflection on top
    sg = np.zeros((256, 256, 3), np.float32) + [118, 116, 108]
    yy = np.arange(256)[:, None]
    r = np.random.default_rng(7)
    for top in range(40, 230, 46):
        sg[top:top + 5] = [70, 66, 60]
        for x0 in range(0, 256, 9):
            c = r.integers(60, 220, 3)
            h = r.integers(14, 34)
            sg[top - h:top, x0:x0 + 7] = c
    sg = sg * 0.75 + np.linspace(70, 10, 256)[:, None, None] * np.array([0.9, 0.95, 1.0])
    sg[:, ::85] = [60, 60, 60]
    files["t_fila_shopglass.png"] = Image.fromarray(np.clip(sg, 0, 255).astype(np.uint8))
    wd = np.zeros((n, n, 3), np.float32)
    grain = _noise(n, 4, 6, 6) * 0.5 + 6 * np.sin(x / 9.0 + _noise(n, 16, 3, 7))
    for k, c in enumerate((196, 180, 160)):
        wd[..., k] = c + grain
    files["t_fila_wood.png"] = Image.fromarray(np.clip(wd, 0, 255).astype(np.uint8))
    files["t_fila_white.png"] = Image.new("RGB", (8, 8), (255, 255, 255))
    signs()
    files["t_fila_atlas.png"] = ATLAS.im
    return files


def materials(tex_dir):
    L = f"/levels/{LEVEL_NAME}/{tex_dir}"
    M = lambda name, tex, **kw: bng.material(name, color_map=f"{L}/{tex}", **kw)
    return [
        M("mp_fila_plaster", "t_fila_plaster.png", roughness=0.9, vert_color=True, ground_type="ASPHALT"),
        M("mp_fila_brick", "t_fila_brick.png", roughness=0.85, vert_color=True, ground_type="ROCK"),
        M("mp_fila_shutter", "t_fila_shutter.png", roughness=0.7, vert_color=True, ground_type="WOOD"),
        M("mp_fila_blind", "t_fila_blind.png", roughness=0.6, vert_color=True, ground_type="METAL"),
        M("mp_fila_cloth", "t_fila_cloth.png", roughness=0.9, vert_color=True, double_sided=True, ground_type="WOOD"),
        M("mp_fila_stripes", "t_fila_stripes.png", roughness=0.9, double_sided=True, ground_type="WOOD"),
        M("mp_fila_glass", "t_fila_glass.png", roughness=0.05, metallic=0.6, ground_type="METAL"),
        M("mp_fila_shopglass", "t_fila_shopglass.png", roughness=0.08, metallic=0.2, ground_type="METAL"),
        M("mp_fila_wood", "t_fila_wood.png", roughness=0.7, vert_color=True, ground_type="WOOD"),
        M("mp_fila_metal", "t_fila_white.png", roughness=0.45, metallic=0.3, vert_color=True, ground_type="METAL"),
        M("mp_fila_atlas", "t_fila_atlas.png", roughness=0.5, ground_type="METAL"),
    ]


# ------------------------------------------------------------------ the level's ground
class Ground:
    def __init__(self, zi):
        lv = f"levels/{LEVEL_NAME}"
        tj = json.loads(zi.read(f"{lv}/theTerrain.terrain.json"))
        blk = None
        for f in zi.namelist():
            if f.startswith(f"{lv}/main/") and f.endswith("items.level.json") and "level_objects" in f:
                for l in zi.read(f).decode("utf-8").splitlines():
                    if '"TerrainBlock"' in l:
                        blk = json.loads(l)
            if blk:
                break
        self.x0, self.y0, self.z0 = blk["position"]
        self.maxh = float(blk["maxHeight"])
        self.sq = float(blk.get("squareSize", 1))
        self.n = int(round(math.sqrt(int(tj["heightMapSize"]))))
        raw = zi.read(f"{lv}/theTerrain.ter")
        self.q = np.frombuffer(raw, "<u2", self.n * self.n, offset=5).reshape(self.n, self.n)

    def z(self, x, y):
        c, r = (x - self.x0) / self.sq, (y - self.y0) / self.sq
        c0, r0 = int(math.floor(c)), int(math.floor(r))
        fc, fr = c - c0, r - r0
        q = self.q[r0:r0 + 2, c0:c0 + 2].astype(float)
        v = (q[0, 0] * (1 - fc) + q[0, 1] * fc) * (1 - fr) + (q[1, 0] * (1 - fc) + q[1, 1] * fc) * fr
        return self.z0 + v / 65535.0 * self.maxh


def facade_ground(G, F):
    """The facade's ground: the median of the terrain 1 m in front of it (the lowest end matters for the plinth)."""
    zs = [G.z(*F.p0 + u * F.t + 1.0 * F.n) for u in np.linspace(0.3, F.L - 0.3, 12)]
    return float(np.median(zs)), float(min(zs))


# ------------------------------------------------------------------ cutting
def frames():
    """[(house, edge, Frame)] of every rebuilt facade."""
    out = []
    for name, h in HOUSES.items():
        ol = h["outline"]
        nrm = _outward(ol)
        for i, spec in h["facades"].items():
            out.append((name, i, Frame(ol[i], ol[(i + 1) % len(ol)], nrm[i])))
    return out


def make_cut_rule(fr, zt):
    def rule(c):
        kill = np.zeros(len(c), bool)
        for (name, i, F), (z0, z1) in zip(fr, zt):
            d = c[:, :2] - F.p0
            u, v = d @ F.t, d @ F.n
            kill |= (u > -0.35) & (u < F.L + 0.35) & (v > -0.45) & (v < 1.7) & (c[:, 2] > z0 - 1.5) & (c[:, 2] < z1 + 0.02)
        return kill
    return rule


def make_tile_rule():
    polys = [shapely.Polygon(h["outline"]).buffer(2.0) for h in HOUSES.values() if h.get("tiles")]
    U = shapely.union_all(polys)

    def rule(c):
        return shapely.contains_xy(U, c[:, 0], c[:, 1])
    return rule


def fila_renato_step(root, report=None, only=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    rel_dir = f"art/shapes/{GROUP}"
    shape = f"{lv}/{rel_dir}/{GROUP}.dae"
    if shape in zi.NameToInfo:
        print("fila_renato: the level has the houses already, nothing done", flush=True)
        return 0
    G = Ground(zi)
    fr = frames()
    zt = []
    for name, i, F in fr:
        zg, zlow = facade_ground(G, F)
        zt.append((zlow, HOUSES[name]["eave"]))
    cut = make_cut_rule(fr, zt)
    tile_rule = make_tile_rule()
    centre = np.mean([F.p0 for _, _, F in fr], 0)
    new_files, stats = {}, {"removed": {}, "retiled": 0}
    for f in zi.namelist():
        if not f.endswith("items.level.json") or not any(f"/MissionGroup/{g}/" in f for g in CUT_GROUPS):
            continue
        for l in zi.read(f).decode("utf-8").splitlines():
            if not l.strip():
                continue
            o = json.loads(l)
            sn = o.get("shapeName", "").lstrip("/")
            if o.get("class") != "TSStatic" or sn not in zi.NameToInfo or not sn.endswith(".dae"):
                continue
            if any(abs(x) > 1e-6 for x in (o.get("rotationMatrix") or [1, 0, 0, 0, 1, 0, 0, 0, 1])[1:4]):
                continue
            pos = np.asarray(o.get("position", [0, 0, 0]), np.float64)
            s = new_files[sn].decode("utf-8") if sn in new_files else zi.read(sn).decode("utf-8")
            V = optimize_level.parse(s)[0] + pos
            if not (np.hypot(V[:, 0] - centre[0], V[:, 1] - centre[1]) < 120).any():
                continue

            def rule(c, sn=sn):
                return cut(c)
            # roofs are never cut: rewrite_dae cuts every material, so the rule spares the roof blocks by material
            s2, nrem, nmov = _rewrite(s, pos, cut, tile_rule if "/buildings/" in f and "bld_" in sn else None)
            if nrem or nmov:
                new_files[sn] = s2.encode("utf-8")
                stats["removed"][sn.rsplit("/", 1)[1]] = stats["removed"].get(sn.rsplit("/", 1)[1], 0) + nrem
                stats["retiled"] += nmov
    print("fila_renato: old pieces removed %s, roof triangles to tiles %d" % (stats["removed"], stats["retiled"]), flush=True)
    files = textures()
    tmpd = os.path.join(os.environ.get("TEMP", "/tmp"), f"fr_{os.getpid()}")
    os.makedirs(tmpd, exist_ok=True)
    for fn, im in files.items():
        p = os.path.join(tmpd, fn)
        im.save(p)
        new_files[f"{lv}/{rel_dir}/{fn}"] = open(p, "rb").read()
    m = Mesh()
    stats["houses"] = {}
    for (name, i, F), (zlow, ztop) in zip(fr, zt):
        h = HOUSES[name]
        zg, _ = facade_ground(G, F)
        n0 = m.triangles()
        facade(m, F, zg, ztop, h["facades"][i], h["wall"], h.get("plinth", (0.3, GREY_PLINTH)))
        if h.get("eaves"):
            depth, fascia, soffit = h["eaves"]
            # under the survey roof's edge: soffit and fascia stop at the eaves, so nothing pokes through the hips
            ext = 0.9 * depth if h["facades"][i].get("eave_ends", True) else 0.0
            F.box(m, "mp_fila_wood", -ext, F.L + ext, DW, DW + depth, ztop - 0.14, ztop - 0.08,
                  tint(soffit, SHUTTER_MEAN), skip=("-d", "+z"))
            F.box(m, "mp_fila_wood", -ext, F.L + ext, DW + depth - 0.04, DW + depth, ztop - 0.34, ztop - 0.04,
                  tint(fascia, SHUTTER_MEAN), skip=("+z",))
        stats["houses"].setdefault(name, {})[str(i)] = {"ground": round(zg, 2), "triangles": m.triangles() - n0}
    for name, h in HOUSES.items():
        for extra in h.get("extras", ()):
            extra(m, G)
    origin = np.array([*centre, 300.0])
    mb = m.builder()
    stats["triangles"] = mb.triangle_count()
    p = os.path.join(tmpd, f"{GROUP}.dae")
    mb.write_dae(p, name=GROUP, origin=origin, detail=2, orient=False)
    new_files[shape] = open(p, "rb").read()
    p = os.path.join(tmpd, "m.json")
    bng.write_materials(p, materials(rel_dir))
    new_files[f"{lv}/{rel_dir}/{GROUP}.materials.json"] = open(p, "rb").read()
    import shutil
    shutil.rmtree(tmpd, ignore_errors=True)
    o = bng.tsstatic(f"/levels/{LEVEL_NAME}/{rel_dir}/{GROUP}.dae", origin, collision=True)
    o["__parent"] = GROUP
    props_items = f"{lv}/main/MissionGroup/props/items.level.json"
    groups = [json.loads(l) for l in zi.read(props_items).decode("utf-8").splitlines() if l.strip()]
    if GROUP not in {g.get("name") for g in groups}:
        groups.append({"name": GROUP, "class": "SimGroup", "persistentId": bng.pid(), "__parent": "props"})
    new_files[props_items] = ("\n".join(json.dumps(g, separators=(",", ":")) for g in groups) + "\n").encode("utf-8")
    new_files[f"{lv}/main/MissionGroup/props/{GROUP}/items.level.json"] = (json.dumps(o, separators=(",", ":")) + "\n").encode("utf-8")
    with zi.writer() as zo:
        for inf in zi.infolist():
            if inf.filename in new_files:
                zo.writestr(inf, new_files.pop(inf.filename))
            else:
                zo.writestr(inf, zi.read(inf))
        now = time.localtime()[:6]
        for name, data in sorted(new_files.items()):
            zo.writestr(zipfile.ZipInfo(name, now), data)
    print("fila_renato: %d triangles, written in %.0f s" % (stats["triangles"], time.time() - t0), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(stats, open(report, "w"), indent=1)
    return 0


def _rewrite(s, pos, cut, tile_rule):
    """rewrite_dae with the roofs spared: a triangle of a bld_roof_* material is never cut; the metal and piode roofs
    inside a tiled house move to tegole."""
    mats = {}

    def rule(c, _m=mats):
        return cut(c)
    out, removed, moved = [], 0, 0
    # split the work per material block: rewrite_dae applies one rule to all blocks, so mask the roof blocks out
    # by giving rewrite_dae a rule that knows the block's material (set just before each block is processed)
    removed_total, moved_total = 0, 0
    s2 = s
    for src in ("bld_roof_metal", "bld_roof_piode", "bld_roof_flat"):
        if tile_rule is None or f'material="{src}-mat"' not in s2:
            continue
        s2, _, mv = rewrite_dae(s2, pos, lambda c: np.zeros(len(c), bool), (src, "bld_roof_tegole", tile_rule))
        moved_total += mv
    s2, removed_total = _cut_not_roofs(s2, pos, cut)
    return s2, removed_total, moved_total


def _cut_not_roofs(s, pos, cut):
    removed = 0
    out, last = [], 0
    for gm in re.finditer(r'<geometry id="([^"]+)".*?</geometry>', s, re.S):
        gid, G = gm.group(1), gm.group(0)
        pa = re.search(r'<float_array id="%s-pa"[^>]*>([^<]*)</float_array>' % re.escape(gid), G)
        V = np.array(pa.group(1).split(), np.float64).reshape(-1, 3) + pos
        Gs, lastg = [], 0
        for b in re.finditer(r'<triangles material="([^"]+)" count="(\d+)">(.*?)<p>([^<]*)</p>\s*</triangles>', G, re.S):
            if b.group(1).startswith(KEEP_MATS):
                continue
            stride = len(re.findall(r'<input ', b.group(3)))
            idx = np.array(b.group(4).split(), np.int64).reshape(-1, 3, stride)
            kill = cut(V[idx[:, :, 0]].mean(1))
            if not kill.any():
                continue
            removed += int(kill.sum())
            keep = idx[~kill]
            Gs.append(G[lastg:b.start()])
            if len(keep):
                Gs.append('<triangles material="%s" count="%d">%s<p>%s</p></triangles>'
                          % (b.group(1), len(keep), b.group(3), " ".join(map(str, keep.ravel()))))
            lastg = b.end()
        Gs.append(G[lastg:])
        out.append(s[last:gm.start()])
        out.append("".join(Gs))
        last = gm.end()
    out.append(s[last:])
    return "".join(out), removed
