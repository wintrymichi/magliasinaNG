"""The city houses: blocks, palazzi, offices built by rule after what Lugano's streets show (michi 2026-12-25: "Capisci
come sono le strutture a Lugano, e in base a quello modella tutta la città proceduralmente").

facades.py and case_auto.py dress every house as the hand-made ones of the Malcantone, village houses: a block of eight
storeys got shutters, village colours and windows set at random. This step gives the houses of a city (CITIES in
dati/citta.json) facades of their own. The volumes and roofs stay the survey's (swissBUILDINGS3D); the walls are written
anew with regular bays and storeys. What a house looks like comes from the federal register (year, use, storeys) and
from the free street photos of ten quarters (docs/lezioni/edifici_e_tetti.md, "The houses of a city"):
- borgo      up to 1918: ashlar ground floor, tall windows with stone surrounds and shutters, string courses, cornice,
             small iron balconies on the axis, pastel plaster
- palazzo    1919-45: the same, plainer
- dopoguerra 1946-60: plain plaster, square windows, roller blinds or shutters, stacked small balconies
- condominio 1961-80: long balconies with solid, metal or glass parapets, white edges of the floors, brick in between
- mattone    1981-2000: brick or stone panels, dark frames in a regular grid, balconies in groups
- nuovo      from 2001: windows from floor to ceiling, glass balustrades, white, grey or panels
- ufficio    offices, shops, hotels, schools: ribbon windows, grids, glazed ground floor
Nothing is invented on the ground floors: glazing without a name only where the level already has a shop front (OSM)
and in office houses; no signs.

What it leaves alone: small houses (case_auto dresses them well), churches, industry, the places made by hand
(luoghi.areas, the stations) and the outlines in dati/citta.json "leave".

It works on a FINISHED level (.cdae shapes), a zone out of the drafts or the last step of a build:
    python swap_buildings.py <folder with levels/<level>> --steps citta      (a finished zone; swap_buildings.yml too)
    python citta.py <folder> --only x0,y0,x1,y1                              (a try on one quarter)
Out go the walls, openings and plinths of those houses in every detail level, with the pieces of case_auto, relief,
details and extras on them; the collision shapes stay as they are. In come buildings/citta/bld_citta_*.cdae, one per
TILE m tile, in the group of the houses (streamed and drawn far away like them, farbld.py reads their walls), three
levels: all pieces to NEAR m; walls, balconies and one strip of windows per storey to MID m; without balconies beyond
(one material from NEAR on: one or two draw calls a tile).
Not idempotent: refuses a level that has its shapes.
"""
import argparse
import collections
import functools
import glob
import gzip
import hashlib
import json
import math
import os
import time

import numpy as np
import shapely

import bng
import cdae
import citta_disegni as art
from config import LEVEL_NAME, PROJECT

DATI = os.path.join(PROJECT, "dati")
CITIES = os.path.join(DATI, "citta.json")
GWR = os.path.join(DATI, "citta_gwr.json.gz")
D = "art/shapes/buildings/citta"
TILE = 192.0                        # m (128 m made three times the draw calls of the old houses; 384 m is the streamer's tile)
NEAR, MID = 200.0, 450.0            # m from the middle of a tile
WALLS = ("bld_plaster", "bld_stone", "bld_ashlar")
PIECES = ("buildings/case_auto", "buildings/relief", "buildings/details", "buildings/extras")
DARK = 0.55                         # a wall darker than this (its brightest channel) shows its windows one by one from afar
CHROMA = 0.42                       # (max - min) / max of a wall's colour
GABLE = 3.0                         # m2: a plaster piece of the relief this large is a wall, not trim
REACH = 2.7                         # m in front of a wall: its balconies, frames, pipes
LANE, LANE_AXIS = 6.5, 4.5          # m in front of a wall that must be free for a balcony (Ascona 2026-12-27: they met over a lane 4 m wide)
NARROW = 5.5                        # m: with any house this near, however low, no balcony on the first three storeys
FIRST = 9.0                         # m: the same for the first storey, which hangs 3 m over the lane
SILL = 0.7                          # m over the ground: a lower window looks sunk into a sloping lane (the paving lies over the .ter)
CHURCH = {1272, 1273}               # one such record in the plan keeps the whole building (a college with its church and tower)
KEEP_KLAS = {1241, 1242, 1251, 1252, 1261, 1262, 1265, 1271, 1272, 1273}     # stations, garages, industry, churches, monuments
OFFICE = {1211, 1212, 1220, 1230, 1231, 1263, 1264, 1130}
MIN_HIGH, MIN_HIGH_WIDE, WIDE = 11.0, 8.5, 300.0     # m to the eaves; m2
WALL_TILE = {"bld_plaster": 5.0, "bld_ashlar": 3.0, "bld_brick": 2.0, "bld_panel": 3.0}
MEAN = {"bld_plaster": 0.885, "bld_ashlar": 0.59, "bld_brick": 0.80, "bld_panel": 0.92, "mp_citta_glass": 0.74, "mp_citta_cloth": 0.92}
WHITE = (0.02, 1 - 0.06 / len(art.ROWS))      # a spot of the picture of the storeys with nothing but wall


# ------------------------------------------------------------------ the kinds of house
def _hex(*c):
    return [tuple(int(x[i:i + 2], 16) for i in (0, 2, 4)) for x in c]


PASTEL = _hex("e6cf9c", "dcbf86", "e3c9a8", "d9ab8c", "e2b9a0", "e9dcc0", "d8cdb4", "e8d7a6", "cfa27e", "dfd9cb", "e4c3b0")
PLAIN = _hex("e8dfc8", "e3d3a8", "e6e2d8", "e6d29a", "e8d9b0", "ddd6c4", "e2cbb0", "ece8de", "dcc58f", "e0c4b0", "d9d5ca")
BLOCK = _hex("e8e4da", "ded8c9", "d6cdb8", "eeebe3", "e2d4b6", "cdc7bb", "e6d9bc", "d8c19c", "e6cfae", "e4ded0", "dcc7b4")
FRESH = _hex("eeece6", "e4e3df", "d3d1cc", "f1efe9", "e0d9ca", "bfbdb8", "d6c8b0", "eae0cc")
BRICK = _hex("b5765a", "a8674c", "c08a68", "9c6048", "b98d72", "c7a688")
STONE = _hex("c9c1b2", "b8b2a8", "d6cfc2", "a59f96", "c4b49c", "8f8c88")
SHUTTER = _hex("55684f", "6d7a68", "4d5a55", "7c7f7c", "6b5444", "8b9389")
PARAPET = _hex("e8e6e0", "d6d2c8", "c4beb0", "ebe9e4", "b7a68c", "8f9a94", "a77c5e")
# version 2 (michi 2026-12-31, on a street of Lugano: "sono troppi uguali le case aggiungi più varietà")
STRONG = _hex("d6bb86", "d59a72", "c98468", "a9b08e", "a3aeb4", "b5aca0", "f2f0ea", "c9ab74", "d8b8a0", "9f8f80", "e8d9a8", "bcc4b4")
MODERN = _hex("f1efe9", "6a6d70", "b0705a", "cbbfa8", "8f959a", "dcd6ca", "a88f74", "e6e4de")
# mostly the dark green of the region: light ones cannot be told from a pale wall. All nine differ and stand in the order of version 2: unlike()
# compares them, so the houses keep the walls they had
PERSIANA = _hex("26422e", "27432f", "2a4832", "2b4933", "324e3a", "3a543c", "2e4634", "5c3a26", "405258")
TOP = _hex("6f6a64", "8a5a44", "a59f96", "d6cfc2", "55595c", "b89a78")
SHOP = _hex("a8322c", "2f5a46", "d8d2c0", "35506e", "c8743c", "6b2f3a", "d0a53c", "3e4144")
# Slabs and bricks have their look in the name of the material: (colour, grey of the vertices). The Godot game draws them itself and takes only light
# and dark from the vertices (godot/game/shaders/house.gdshaderinc, block_add: the greys are its fourth numbers); for BeamNG each has its picture.
LOOKS = {"bld_panel_gneiss": ((133, 138, 141), 0.755), "bld_panel_travertine": ((206, 186, 156), 0.71), "bld_panel_concrete": ((158, 158, 153), 0.60),
         "bld_panel_pale": ((212, 213, 212), 0.713), "bld_panel_dark": ((78, 81, 83), 0.713), "bld_brick_dark": ((101, 66, 60), 0.397),
         "bld_brick_red": ((158, 91, 66), 0.462), "bld_brick_yellow": ((188, 160, 115), 0.557), "bld_brick_white": ((203, 200, 191), 0.652)}
ORANGE = "bld_brick_orange"          # the bricks with the colour of the house
WALL_TILE.update({k: WALL_TILE[k[:9]] for k in (*LOOKS, ORANGE)})
MEAN[ORANGE] = MEAN["bld_brick"]
VERSION = 3
NEXT = 26.0                 # m between the plans of two houses that must not look alike
AWNING = _hex("c8743c", "b84f3a", "d8b46a", "6f8a78", "c9b89a", "8a5a44")
RAIL = _hex("3a3c3e", "4a4c4c", "8c9092", "e4e4e0", "55605a")


class Dice:
    """Choices that stay the same in every build: drawn from the place of the house."""

    def __init__(self, key):
        self.key = key

    def u(self, salt):
        return int.from_bytes(hashlib.md5(f"{self.key}/{salt}".encode()).digest()[:6], "big") / 2 ** 48

    def of(self, seq, salt):
        return seq[int(self.u(salt) * len(seq))]

    def chance(self, p, salt):
        return self.u(salt) < p

    def between(self, a, b, salt):
        return a + (b - a) * self.u(salt)


def kind_of(year, klas, dice):
    """The kind of a house from its year of building and its use (None where the register has none)."""
    if klas in OFFICE and (year is None or year > 1945):
        return "ufficio"
    if year is None:
        return dice.of(("dopoguerra", "condominio", "condominio", "mattone"), "kind")
    for last, name in ((1918, "borgo"), (1945, "palazzo"), (1960, "dopoguerra"), (1980, "condominio"), (2000, "mattone")):
        if year <= last:
            return name
    return "nuovo"


def style(kind, dice):
    """Everything about a house that is chosen once. Lengths in m."""
    c = dice.chance
    s = dict(kind=kind, ground=3.3, floor=2.95, bay=3.3, wall="bld_plaster", base=None, tone=dice.of(PLAIN, "tone"),
             win=("quad", 1.45, 1.40, 0.95), row="quad", shutters=None, surround=None, balcony=None, band=None,
             cornice=None, recess=0.16, rail="rails", rail_col=dice.of(RAIL, "rail"), awning=None, glazed=False)
    if kind in ("borgo", "palazzo"):
        old = kind == "borgo"
        s.update(ground=4.2 if old else 3.8, floor=3.5 if old else 3.3, bay=dice.between(2.7, 3.2, "bay"),
                 tone=dice.of(PASTEL, "tone"), win=("alto", 1.12, 1.85, 0.75), row="alto", recess=0.2,
                 shutters=dice.of(SHUTTER, "shutter") if c(0.72, "shutters") else None,
                 surround=(206, 201, 190) if c(0.85 if old else 0.45, "surround") else None,
                 base="bld_panel" if c(0.65 if old else 0.35, "base") else None, base_col=dice.of(((206, 202, 194), (190, 186, 178), (214, 206, 190)), "stone"),
                 band=(206, 201, 190) if c(0.8 if old else 0.4, "band") else None, bands="first",
                 cornice=(0.35, 0.42) if old else (0.25, 0.3), balcony="axis" if c(0.75, "bal") else None, depth=0.95)
    elif kind == "dopoguerra":
        s.update(bay=dice.between(3.0, 3.6, "bay"), shutters=dice.of(SHUTTER, "shutter") if c(0.35, "shutters") else None,
                 balcony="stack", depth=1.15, rail=dice.of(("rails", "rails", "solid"), "railing"), cornice=(0.16, 0.35))
    elif kind == "condominio":
        brick = c(0.2, "brick")
        s.update(bay=dice.between(3.2, 3.9, "bay"), tone=dice.of(BRICK if brick else BLOCK, "tone"),
                 wall="bld_brick" if brick else "bld_plaster",
                 balcony=dice.of(("long", "long", "groups", "groups", "stack"), "bal"), depth=dice.between(1.3, 1.7, "deep"),
                 rail=dice.of(("solid", "solid", "solid", "rails", "glass"), "railing"),
                 band=(232, 230, 224) if brick or c(0.45, "band") else None, bands="all",
                 awning=dice.of(AWNING, "awning") if c(0.55, "awnings") else None, base_col=(150, 148, 142))
    elif kind == "mattone":
        wall = dice.of(("bld_brick", "bld_brick", "bld_panel", "bld_plaster"), "wall")
        s.update(bay=dice.between(3.1, 3.7, "bay"), wall=wall,
                 tone=dice.of({"bld_brick": BRICK, "bld_panel": STONE}.get(wall, BLOCK), "tone"),
                 win=("scuro", 1.6, 1.55, 0.85), row="griglia", balcony=dice.of(("groups", "stack", "long"), "bal"), depth=1.4,
                 rail=dice.of(("solid", "rails", "glass"), "railing"), band=(214, 210, 202) if c(0.5, "band") else None,
                 bands="all", awning=dice.of(AWNING, "awning") if c(0.3, "awnings") else None)
    elif kind == "nuovo":
        panel = c(0.3, "panel")
        s.update(bay=dice.between(2.7, 3.4, "bay"), floor=3.0, wall="bld_panel" if panel else "bld_plaster",
                 tone=dice.of(STONE if panel else FRESH, "tone"), win=("stretta", dice.between(1.0, 1.5, "ww"), 2.4, 0.12),
                 row="stretta", balcony=dice.of(("long", "groups", "groups"), "bal"), depth=dice.between(1.5, 1.9, "deep"),
                 rail=dice.of(("glass", "glass", "rails", "solid"), "railing"), recess=0.22, stagger=c(0.3, "stagger"),
                 band=(240, 239, 235) if c(0.25, "band") else None, bands="all")
    elif kind == "ufficio":
        look = dice.of(("nastro", "nastro", "griglia", "griglia", "vetro"), "look")
        wall = dice.of(("bld_panel", "bld_panel", "bld_plaster", "bld_brick"), "wall")
        s.update(ground=3.9, floor=3.35, bay=dice.between(2.7, 3.2, "bay"), wall=wall, glazed=True,
                 tone=dice.of({"bld_brick": BRICK, "bld_panel": STONE}.get(wall, BLOCK), "tone"), look=look, recess=0.12)
        if look == "nastro":
            s.update(win=("ufficio", None, 1.75, 0.95), row="nastro")
        elif look == "vetro":
            s.update(win=("ufficio", None, 2.75, 0.2), row="nastro", recess=0.06, tone=dice.of(STONE, "tone"))
        else:
            s.update(win=("ufficio", 1.75, 1.9, 0.8), row="griglia", recess=0.28)
    if kind in ("dopoguerra", "condominio", "mattone", "nuovo") and c(0.3, "less"):
        s["awning"] = None
    return s


def vary(s, dice):
    """Version 2: the same kinds, with what makes one house of a street unlike the next: its colour, a ground floor and a top floor of their
    own, fields between the windows, pilasters, shutters, the edge of the roof, awnings. Changes the style s."""
    c, kind = dice.chance, s["kind"]
    s.update(top=None, field=None, piers=None, edge=None, tent=None, green=c(0.45, "plants"), shop=dice.of(SHOP, "shopcolour"))
    old = kind in ("borgo", "palazzo")
    if s["wall"] in ("bld_brick", "bld_panel"):
        s["wall"], s["tone"] = named(s["wall"], dice, "walllook")
    elif s["wall"] == "bld_plaster":
        if not old and c(0.62, "strong"):
            s["tone"] = dice.of(MODERN if kind in ("nuovo", "ufficio") else STRONG, "strongtone")
        elif old and c(0.35, "strong"):
            s["tone"] = dice.of(STRONG, "strongtone")
    if old or kind == "dopoguerra":                             # every window of an older house has a frame of stone, or one in the colour of it
        s["surround"] = dice.of(((206, 201, 190), (188, 183, 172), (168, 164, 154), (158, 154, 145)), "framestone")
    if s["shutters"] or kind in ("dopoguerra", "condominio") and s["win"][0] == "quad" and c(0.35, "moreshutters"):
        s["shutters"] = dice.of(PERSIANA, "persiana")
    if s["wall"] in ("bld_panel_dark", "bld_brick_dark"):       # the edges of the floors in concrete: without them a dark house is a black box
        s["band"], s["bands"] = (158, 156, 150), "all"
    white = (236, 234, 228)
    light = min(s["tone"]) > 200
    if kind == "dopoguerra" and c(0.30, "frames"):
        s["surround"] = white if not light else (178, 172, 160)
    if kind in ("dopoguerra", "condominio", "mattone") and not s["base"] and c(0.6, "groundfloor"):
        s["base"], s["base_col"] = dice.of((("bld_panel", (150, 146, 138)), ("bld_panel", (188, 180, 164)), ("bld_plaster", (122, 116, 108)),
                                            ("bld_plaster", (204, 198, 186)), ("bld_brick", (156, 98, 74))), "basekind")
    if s["base"] == "bld_panel" and old:                        # the granite of the old town houses
        s["base"], s["base_col"] = ("bld_panel_gneiss", LOOKS["bld_panel_gneiss"][0]) if c(0.6, "granite") else ("bld_panel_travertine", LOOKS["bld_panel_travertine"][0])
    elif s["base"] in ("bld_brick", "bld_panel"):
        s["base"], s["base_col"] = named(s["base"], dice, "baselook")
    if not old and c(0.42, "attic"):
        s["top"] = named("bld_panel", dice, "atticlook") if kind in ("nuovo", "ufficio", "mattone") else ("bld_plaster", dice.of(TOP, "atticcolour"))
    u = dice.u("rhythm")
    dark = tuple(int(v * 0.62) for v in s["tone"])
    if kind in ("dopoguerra", "condominio", "ufficio", "mattone") and s["row"] != "nastro":
        if u < 0.34:
            s["field"] = dice.of((dark, white if not light else (196, 160, 110), (140, 84, 62), (112, 124, 118), (120, 130, 142)), "fieldcolour")
        elif u < 0.58 and s["balcony"] != "long":
            s["piers"] = (white if not light else tuple(int(v * 0.8) for v in s["tone"]), 0.42, 0.22)
    elif s["row"] == "nastro" and u < 0.4:
        s["piers"] = ((70, 72, 74) if c(0.5, "darkpiers") else white, 0.16, 0.30)
    if kind in ("dopoguerra", "condominio", "mattone", "nuovo"):
        s["edge"] = dice.of((None, (0.22, 0.75, white), (0.30, 0.45, (92, 90, 88)), (0.55, 0.12, white), (0.20, 1.0, (188, 182, 172))), "edge")
        if s["edge"]:
            s["cornice"] = s["edge"][:2]
    if kind in ("dopoguerra", "condominio") and c(0.4, "tents"):
        s["tent"] = dice.of(AWNING, "tentcolour")
    if s["balcony"] and not old and s["rail"] == "rails" and c(0.5, "railtone"):
        s["rail_col"] = dice.of(_hex("e4e4e0", "3a3c3e", "7a4a38", "4f6a58"), "railcolour")
    return s


def named(kind, dice, salt, tone=None):
    """(material, colour) of a wall of slabs or bricks: one of the looks, a little lighter or darker from house to house. tone: the colour it had."""
    if kind == "bld_panel":
        m = dice.of(("bld_panel_gneiss", "bld_panel_travertine", "bld_panel_travertine", "bld_panel_concrete", "bld_panel_pale", "bld_panel_dark"), salt)
    else:
        m = dice.of(("bld_brick_dark", "bld_brick_red", "bld_brick_red", ORANGE, "bld_brick_yellow", "bld_brick_white"), salt)
    if m == ORANGE:
        return m, dice.of(BRICK, salt + "tone")
    k = dice.between(0.88, 1.1, salt + "tone")
    return m, tuple(min(255, int(v * k)) for v in LOOKS[m][0])


def unlike(a, b):
    """How much two houses look alike (0 not at all)."""
    d = sum((x - y) ** 2 for x, y in zip(a["tone"], b["tone"])) ** 0.5
    same = lambda k: a.get(k) == b.get(k)
    return (2.2 * max(0.0, 1 - d / 75) + 1.0 * (same("kind") and same("wall")) + 0.6 * same("balcony") + 0.5 * (same("shutters") and a["shutters"] is not None)
            + 0.6 * ((a["field"] is None) == (b["field"] is None) and (a["piers"] is None) == (b["piers"] is None)) + 0.4 * ((a["top"] is None) == (b["top"] is None))
            + 0.4 * same("win"))


def neighbours(houses):
    """Gives every house a roll of its dice (House.roll) that does not look like its neighbours: in the order of their place, so every build
    comes to the same."""
    plans = [h.plan for h in houses]
    tree = shapely.STRtree(plans)
    order = sorted(range(len(houses)), key=lambda i: (round(plans[i].centroid.x), round(plans[i].centroid.y)))
    done = {}
    for i in order:
        near = [(done[j], plans[i].distance(plans[j])) for j in tree.query(plans[i], predicate="dwithin", distance=NEXT) if j in done]
        best = None
        for roll in range(10 if near else 1):
            houses[i].roll = roll
            s = houses[i].choose()
            cost = sum(unlike(s, t) * (1.6 if d < 1 else 1.0) for t, d in near) + 0.02 * roll
            if best is None or cost < best[0]:
                best = cost, roll, s
        houses[i].roll, done[i] = best[1], best[2]


# ------------------------------------------------------------------ reading the level
def rows_of(path):
    return [json.loads(q) for q in open(path, encoding="utf-8") if q.strip()] if os.path.exists(path) else []


def items(lv, group):
    return f"{lv}/main/MissionGroup/{group}/items.level.json"


def houses_of_walls(P):
    from case_auto import components
    return components(P)


def triangles(root, row, level=0):
    """(world triangles, material name of each) of one detail level of a placed shape."""
    import swap_buildings as sb
    if not row["shapeName"].endswith(".cdae"):                 # compile_shapes leaves a shape without triangles as it is
        from doubles import read_dae
        with open(root + row["shapeName"], "rb") as f:
            parts = [(m, t) for m, t in read_dae(f.read()) if len(t)]
        if not parts:
            return np.zeros((0, 3, 3)), np.zeros(0, "<U1")
        return (np.concatenate([t for _, t in parts]) + np.asarray(row["position"], float),
                np.concatenate([np.full(len(t), m) for m, t in parts]))
    d = cdae.read(root + row["shapeName"])
    V, _, T, M, _ = sb.corners(d, sb.level_meshes(d)[level])
    names = np.array([m["name"] for m in d["materials"]] + [""])
    return V[T] + np.asarray(row["position"], float), names[M]


class Heights:
    """The highest roof over every square metre."""

    def __init__(self, box):
        self.x0, self.y0 = math.floor(box[0]), math.floor(box[1])
        self.z = np.full((int(box[3] - self.y0) + 2, int(box[2] - self.x0) + 2), -1e4, np.float32)

    def add(self, tri):
        e = np.ptp(tri[:, :, :2], axis=1).max(1)
        for n in (2, 4, 8, 16, 32, 64):
            t = tri[(e <= n * 0.7) & (e > (n * 0.35 if n > 2 else -1)) if n < 64 else e > 22.4]
            if not len(t):
                continue
            i, j = np.meshgrid(np.arange(n + 1), np.arange(n + 1))
            ok = i + j <= n
            a, b = i[ok] / n, j[ok] / n
            w = np.stack([1 - a - b, a, b], 1)
            for q in range(0, len(t), 20000):
                p = np.einsum("kc,tcd->tkd", w, t[q:q + 20000]).reshape(-1, 3)
                c, r = (p[:, 0] - self.x0).astype(int), (p[:, 1] - self.y0).astype(int)
                hit = (c >= 0) & (r >= 0) & (c < self.z.shape[1]) & (r < self.z.shape[0])
                np.maximum.at(self.z, (r[hit], c[hit]), p[hit, 2])

    def only_inside(self, plans):
        """Roofs count only over the plans of the houses: an overhanging roof (up to 2.5 m here) is no neighbour."""
        ok = np.zeros(self.z.shape, bool)
        for g in plans:
            x0, y0, x1, y1 = g.bounds
            c, r = np.arange(int(x0 - self.x0), int(x1 - self.x0) + 1), np.arange(int(y0 - self.y0), int(y1 - self.y0) + 1)
            c, r = c[(c >= 0) & (c < ok.shape[1])], r[(r >= 0) & (r < ok.shape[0])]
            if len(c) and len(r):
                X, Y = np.meshgrid(c, r)
                ok[r[0]:r[-1] + 1, c[0]:c[-1] + 1] |= shapely.contains_xy(g, X + self.x0 + 0.5, Y + self.y0 + 0.5)
        out = Heights((self.x0, self.y0, self.x0, self.y0))
        out.z = np.where(ok, self.z, np.float32(-1e4))
        return out

    def __call__(self, x, y):
        c = np.clip((np.asarray(x) - self.x0).astype(int), 0, self.z.shape[1] - 1)
        r = np.clip((np.asarray(y) - self.y0).astype(int), 0, self.z.shape[0] - 1)
        return self.z[r, c]


class Ground:
    def __init__(self, lv):
        b = next(o for o in rows_of(items(lv, "level_objects/terrain")) if o.get("class") == "TerrainBlock")
        self.x0, self.y0, self.z0 = b["position"]
        self.maxh, self.sq = float(b["maxHeight"]), float(b.get("squareSize", 1))
        p = f"{lv}/theTerrain.ter"
        n = int(np.fromfile(p, "<u4", count=1, offset=1)[0])
        self.q = np.memmap(p, "<u2", "r", offset=5, shape=(n, n))

    def __call__(self, x, y):
        c = np.clip(np.round((np.asarray(x) - self.x0) / self.sq).astype(int), 0, self.q.shape[1] - 1)
        r = np.clip(np.round((np.asarray(y) - self.y0) / self.sq).astype(int), 0, self.q.shape[0] - 1)
        return np.asarray(self.q[r, c], np.float64) / 65535.0 * self.maxh + self.z0


def cities():
    return json.load(open(CITIES, encoding="utf-8"))


def left_alone():
    """The outlines of the houses made by hand."""
    import luoghi
    import stazioni_ticino
    out = list(luoghi.areas()) + list(stazioni_ticino.areas())
    for p in cities()["leave"]:
        if p["zone"] == LEVEL_NAME:
            out += [shapely.Polygon(q) for q in [p["outline"], *p.get("more", [])]] if "outline" in p else [shapely.box(*p["box"])]
    return shapely.unary_union(out) if out else shapely.Polygon()


@functools.lru_cache(1)
def register():
    """[(point, record)] of the federal register in the cities."""
    rec = json.load(gzip.open(GWR))
    k = rec["columns"]
    R = [dict(zip(k, r)) for r in rec["rows"]]
    return shapely.STRtree(shapely.points([(r["x"], r["y"]) for r in R])), R


def footprint(P):
    """Plan of the house: of the walls that come down (the rim of a flat roof 3 m out is a wall too, and its plan stood in front
    of the windows of the storeys under it), or of all of them where those close nothing."""
    whole = _closed(P)
    z = P[:, :, 2].min(1)
    down = z < z.min() + 0.6 * np.ptp(P[:, :, 2])
    if down.all():
        return whole
    low = _closed(P[down])
    return low if 0.6 * whole.area < low.area < whole.area else whole


def _closed(P):
    """What the walls P close in on plan, else their hull."""
    s = P[:, :, :2]
    seg = np.concatenate([s[:, [0, 1]], s[:, [1, 2]], s[:, [2, 0]]])
    seg = seg[np.linalg.norm(seg[:, 0] - seg[:, 1], axis=1) > 0.02]
    if not len(seg):
        return shapely.Polygon()
    hull, best = shapely.MultiPoint(s.reshape(-1, 2)).convex_hull, shapely.Polygon()
    for grid in (0.01, 0.05, 0.2, 0.5):                        # corners that miss each other by some cm leave the walls open
        lines = shapely.unary_union(shapely.set_precision(shapely.linestrings(seg), grid))
        out = shapely.unary_union(list(shapely.get_parts(shapely.polygonize([lines]))))
        if out.area > 0.4 * hull.area:
            return out
        best = max(best, out, key=lambda g: g.area)
    return best if best.area > 0.2 * hull.area else hull


# ------------------------------------------------------------------ one house
class Sheet:
    """Quads and triangles by (detail level, material). Points as (u, z, d) of a facade: along it, height, outwards."""

    def __init__(self):
        self.parts = collections.defaultdict(list)            # (level, material) -> [(tri (k, 3, 3), uv, colour)]
        self.frame(np.zeros(2), np.array([1.0, 0.0]), np.array([0.0, -1.0]))

    def frame(self, o, a, n):
        self.o, self.a, self.n = o, a, n

    def world(self, q):
        q = np.asarray(q, float)
        xy = self.o + q[..., :1] * self.a + q[..., 2:3] * self.n
        return np.concatenate([xy, q[..., 1:2]], -1)

    def add(self, level, mat, W, uv, col):
        """Beyond the near level all but the railings and the glass of balconies goes on the picture of the storeys (its white: the colour alone), so
        a tile is one or two draw calls."""
        if level and mat not in ("mp_citta_rows", "mp_citta_rails", "mp_citta_glass"):
            col = seen(col, mat)
            uv, mat = np.broadcast_to(WHITE, np.asarray(uv).shape), "mp_citta_rows"
        self.parts[level, mat].append((W, uv, col))

    def quads(self, levels, mat, Q, uv, col):
        """Q (k, 4, 3) corner by corner, counter-clockwise from outside."""
        Q = np.asarray(Q, float).reshape(-1, 4, 3)
        if not len(Q):
            return
        W = self.world(Q)
        uv = np.broadcast_to(np.asarray(uv, float), (len(Q), 4, 2))
        col = np.broadcast_to(np.asarray(col, float), (len(Q), 3))
        k = [0, 1, 2, 0, 2, 3]
        t = W[:, k].reshape(-1, 3, 3), uv[:, k].reshape(-1, 3, 2), np.repeat(col, 2, 0)
        for lv in levels:
            self.add(lv, mat, *t)

    def rects(self, levels, mat, R, uv, col, d):
        """R (k, 4) u0, z0, u1, z1 at depth d; uv (k, 4) or one: u0, v0, u1, v1."""
        R = np.asarray(R, float).reshape(-1, 4)
        if not len(R):
            return
        d = np.broadcast_to(d, len(R))
        uv = np.broadcast_to(np.asarray(uv, float), (len(R), 4))
        self.quads(levels, mat, np.stack([np.stack([R[:, i], R[:, j], d], 1) for i, j in ((0, 1), (2, 1), (2, 3), (0, 3))], 1),
                   np.stack([uv[:, [i, j]] for i, j in ((0, 1), (2, 1), (2, 3), (0, 3))], 1), col)

    def boxes(self, levels, mat, B, col, faces="fblrt", tile=5.0):
        """B (k, 6) u0, u1, z0, z1, d0, d1. faces: front, bottom, left, right, top, inside (towards the wall)."""
        B = np.asarray(B, float).reshape(-1, 6)
        if not len(B):
            return
        u0, u1, z0, z1, d0, d1 = B.T
        F = {"f": ((u0, z0, d1), (u1, z0, d1), (u1, z1, d1), (u0, z1, d1)), "i": ((u1, z0, d0), (u0, z0, d0), (u0, z1, d0), (u1, z1, d0)),
             "l": ((u0, z0, d0), (u0, z0, d1), (u0, z1, d1), (u0, z1, d0)), "r": ((u1, z0, d1), (u1, z0, d0), (u1, z1, d0), (u1, z1, d1)),
             "t": ((u0, z1, d1), (u1, z1, d1), (u1, z1, d0), (u0, z1, d0)), "b": ((u0, z0, d0), (u1, z0, d0), (u1, z0, d1), (u0, z0, d1))}
        for f in faces:
            Q = np.stack([np.stack(p, 1) for p in F[f]], 1)
            i, j = {"f": (0, 1), "i": (0, 1), "l": (2, 1), "r": (2, 1), "t": (0, 2), "b": (0, 2)}[f]
            self.quads(levels, mat, Q, Q[:, :, [i, j]] / tile, col)

    def wall(self, levels, mat, poly, col, d=0.0):
        """A plane polygon in (u, z), with its holes."""
        if poly.is_empty:
            return
        t = [np.asarray(q.exterior.coords)[:3] for g in shapely.get_parts(poly) if g.geom_type == "Polygon" and g.area > 1e-3
             for q in shapely.get_parts(shapely.constrained_delaunay_triangles(g))]
        if not t:
            return
        T = np.array(t)
        turn = (T[:, 1, 0] - T[:, 0, 0]) * (T[:, 2, 1] - T[:, 0, 1]) - (T[:, 1, 1] - T[:, 0, 1]) * (T[:, 2, 0] - T[:, 0, 0]) < 0
        T[turn] = T[turn][:, ::-1]
        W = self.world(np.concatenate([T, np.full((*T.shape[:2], 1), d)], -1))
        for lv in levels:
            self.add(lv, mat, W, T / WALL_TILE[mat], np.broadcast_to(np.asarray(col, float), (len(T), 3)))


def tint(rgb, mat=None):
    """The colour of the vertices for a wall that shall look like rgb."""
    c = np.asarray(rgb, float) / 255.0
    if mat in LOOKS:
        look, grey = LOOKS[mat]
        return np.full(3, min(1.0, grey * float(np.clip(c.mean() * 255 / np.mean(look), 0.7, 1.25))))
    return np.clip(c / MEAN.get(mat, 1.0), 0, 1)


def seen(col, mat):
    """The other way round: what a wall with these vertices looks like."""
    col = np.asarray(col, float)
    if mat in LOOKS:
        look, grey = LOOKS[mat]
        col = col / grey * np.asarray(look) / 255.0
        return np.clip(col, 0, 1)
    return np.clip(col * MEAN.get(mat, 1.0), 0, 1)


def facades_of(P):
    """The vertical walls of a house: [(origin xy, along, outwards, polygon in (u, z))] and the other triangles."""
    from facades import facade_polygon
    nr = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    ln = np.linalg.norm(nr, axis=1)
    ok = ln > 1e-6
    P, nr, ln = P[ok], nr[ok] / ln[ok][:, None], ln[ok]
    up = np.abs(nr[:, 2]) < 0.05
    rest, P, nr, ln = P[~up], P[up], nr[up], ln[up]
    left = np.ones(len(P), bool)
    out = []
    for k in np.argsort(-ln):
        if not left[k]:
            continue
        n = nr[k, :2] / np.linalg.norm(nr[k, :2])
        off = float(P[k, 0, :2] @ n)
        same = left & (nr[:, :2] @ n > 0.998) & (np.abs(P[:, :, :2] @ n - off).max(1) < 0.08)
        same[k] = True
        left &= ~same
        a = np.array([-n[1], n[0]])
        F = facade_polygon(P[same], np.r_[a, 0.0])
        if F is None:
            continue
        for g in shapely.get_parts(F):
            if g.area < 0.02:
                continue
            u0 = g.bounds[0]
            out.append((n * off + a * u0, a, n, shapely.transform(g, lambda c, u=u0: c - [u, 0.0])))
    return out, rest


def runs(ok):
    """[(first, last)] of the runs of True."""
    e = np.flatnonzero(np.diff(np.r_[False, ok, False].astype(int)))
    return list(zip(e[::2], e[1::2] - 1))


class House:
    """One house to dress. The ground, the neighbours' heights and the shop fronts are the workers' (_S)."""
    ground = property(lambda self: _S["ground"])
    high = property(lambda self: _S["solid"])
    shops = property(lambda self: _S["shops"])
    roll = 0

    def __init__(self, P, plan, rec):
        self.plan, self.rec, self.extra = plan, rec, None
        c = plan.centroid
        self.dice = Dice(f"{round(c.x)}:{round(c.y)}")
        self.F, self.rest = facades_of(P)
        self.measure()

    def measure(self):
        """The level of its street and of its eaves."""
        g, top, w = [], [], []
        for o, a, n, F in self.F:
            L = F.bounds[2]
            if L < 1.5:
                continue
            p = o + a * np.linspace(0.1, 0.9, 5)[:, None] * L + n * 1.2
            g += list(self.ground(p[:, 0], p[:, 1]))
            top.append(F.bounds[3])
            w.append(F.area)
        if not g:
            self.z0 = self.eaves = 0.0
            return
        self.z0 = float(np.percentile(g, 35))
        o = np.argsort(top)
        cum = np.cumsum(np.array(w)[o])
        self.eaves = float(np.array(top)[o][np.searchsorted(cum, cum[-1] * 0.5)])

    @property
    def height(self):
        return self.eaves - self.z0

    def choose(self):
        """The style of the house, the same whoever asks."""
        rec = self.rec or {}
        d = self.dice
        year = rec.get("gbauj")
        if not year and rec.get("gbaup"):
            year = {8011: 1910, 8012: 1930, 8013: 1955, 8014: 1965, 8015: 1975, 8016: 1983, 8017: 1988, 8018: 1993,
                    8019: 1998, 8020: 2003, 8021: 2008, 8022: 2013, 8023: 2018}.get(rec["gbaup"])
        kind = kind_of(year, rec.get("gklas"), d)                 # (what the register does not know may change with the roll)
        d = d if not self.roll else Dice(f"{d.key}#{self.roll}")
        if not rec.get("gklas") and not year:
            kind = kind_of(year, None, d)
        return vary(style(kind, d), d)

    def dress(self, sh):
        rec = self.rec or {}
        s = self.s = self.choose()
        n = max(1, round((self.height - s["ground"] - 0.4) / s["floor"]))
        fl = rec.get("gastw")
        if fl and fl > 1 and 2.7 <= (self.height - s["ground"] - 0.4) / (fl - 1) <= 4.2:
            n = fl - 1
        fh = (self.height - s["ground"] - 0.4) / n
        if not 2.6 <= fh <= 4.4:
            fh = s["floor"]
        self.fh, self.n = fh, n
        # the front: the longest wall, and which others have balconies
        big = [(F.area, i) for i, (o, a, nr, F) in enumerate(self.F) if F.bounds[2] >= 6]
        front = self.F[max(big)[1]][2] if big else None
        for i, (o, a, nr, F) in enumerate(self.F):
            sh.frame(o, a, nr)
            f = None if front is None else float(nr @ front)
            role = "side" if f is None or abs(f) < 0.7 else "front" if f > 0 else "back"
            self.facade(sh, o, a, nr, F, role, i)
        if self.extra is not None:                             # gables and other pieces of wall the survey has apart
            self.rest = np.concatenate([self.rest, self.extra])
        if len(self.rest):
            sh.frame(np.zeros(2), np.array([1.0, 0.0]), np.array([0.0, 1.0]))
            W = self.rest
            for lv in range(3):
                sh.add(lv, "bld_plaster", W, W[:, :, [0, 2]] / 5.0, np.broadcast_to(tint(s["tone"], "bld_plaster"), (len(W), 3)))
        return s["kind"]

    def facade(self, sh, o, a, nr, F, role, idx):
        s, d = self.s, self.dice
        L, zt = F.bounds[2], F.bounds[3]
        wall, base = s["wall"], s["base"] or s["wall"]
        tone = tint(s["tone"], wall)
        btone = tint(s["base_col"], base) if s["base"] else tone * (0.93 if s["kind"] != "nuovo" else 1)
        zg = self.z0 + s["ground"] - 0.25                      # where the ground floor's wall ends
        if s["base"] or wall != "bld_plaster" and s["kind"] == "condominio":
            bm = base if s["base"] else "bld_plaster"
            zones = [(-1e4, zg, bm, btone if s["base"] else tint(s["base_col"], bm)), (zg, 1e4, wall, tone)]
        else:
            zones = [(-1e4, 1e4, wall, tone)]
        if s["top"] and self.n >= 3:
            zt_ = self.z0 + s["ground"] + (self.n - 1) * self.fh - 0.05
            zones[-1:] = [(zones[-1][0], zt_, *zones[-1][2:]), (zt_, 1e4, s["top"][0], tint(s["top"][1], s["top"][0]))]
        us = np.arange(0.5, max(L, 1.0), 1.0)
        p = o + a * us[:, None]
        near = np.minimum(self.high(*(p + nr * 1.3).T), self.high(*(p + nr * 2.2).T))      # what stands against it
        soil = self.ground(*(p + nr * 1.0).T)
        far = np.arange(3.0, (LANE_AXIS if s["balcony"] == "axis" else LANE) + 0.1, 0.75)
        across = np.max([self.high(*(p + nr * q).T) for q in far], 0)      # the houses over the way
        lane, first = (np.max([self.high(*(p + nr * q).T) for q in np.arange(3.0, m, 0.75)], 0) > soil + 2.0
                       for m in ((4.0, 5.0) if s["balcony"] == "axis" else (NARROW, FIRST)))
        # bays and storeys
        m = 0.45
        nb = max(1, int((L - 2 * m) / s["bay"] + 0.4)) if L >= 1.5 else 0
        bw = (L - 2 * m) / nb if nb else 0
        lo = int(math.floor((float(soil.min()) - self.z0) / self.fh)) if len(soil) else 0
        ks = np.arange(min(lo, 0), max(1, int((zt - self.z0) / self.fh) + 2))
        zk = np.where(ks > 0, self.z0 + s["ground"] + (ks - 1) * self.fh, self.z0 + ks * self.fh)
        zk1 = np.where(ks > 0, zk + self.fh, np.where(ks == 0, zk + s["ground"], zk + self.fh))
        c0 = m + np.arange(nb) * bw
        shapely.prepare(F)

        def free(x0, x1, z0, z1, up=-0.25):
            """up: the least height of z0 over the ground. Which of the rectangles (arrays) lie on the wall, over the ground and over the neighbour's roof."""
            x0, x1, z0, z1 = np.broadcast_arrays(x0, x1, z0, z1)
            ok = shapely.covers(F, shapely.box(x0 - 0.12, z0 + 0.02, x1 + 0.12, z1 + 0.22))
            i0, i1 = np.clip(np.floor(x0).astype(int), 0, len(us) - 1), np.clip(np.ceil(x1).astype(int) - 1, 0, len(us) - 1)
            for i, j in ((i0, i1), ((i0 + i1) // 2, i1)):
                ok &= (np.maximum(near[i], near[j]) < z0 - 0.4) & (np.maximum(soil[i], soil[j]) < z0 - up)
            return ok

        wins = []                                              # (u0, z0, u1, z1, module, recess)
        strips = []                                            # (row, u0, u1, z0, z1, bays)
        shut = []
        balc = []                                              # (storey, u0, u1)
        name, ww, wh, sill = s["win"]
        ww = bw if ww is None else min(ww, bw - 0.5)
        plain = role == "side" and L < 9 and s["kind"] not in ("ufficio", "borgo")
        shop = self.shop_at(o, a, nr, L)
        if nb and ww > 0.5:
            cc = c0 + bw / 2
            # which columns have balconies
            col = np.zeros(nb, bool)
            b = s["balcony"]
            if b and not plain:
                if b == "long" and role != "side":
                    col[:] = True
                    if role == "back" and d.chance(0.5, "back"):
                        col[:] = np.arange(nb) % 3 != 1
                elif b in ("groups", "long"):
                    if role != "side" or nb >= 4:
                        col[:] = (np.arange(nb) % 5 < 2 if nb > 4 else np.arange(nb) < 2) if role != "side" else np.arange(nb) >= nb - 2
                        col |= col[::-1]
                elif b == "stack":
                    w = 4 if nb > 5 else 3
                    col[:] = np.arange(nb) % w == (1 if nb > 2 else 0)
                    if role == "side" and nb < 3:
                        col[:] = False
                elif b == "axis" and role != "back":
                    col[nb // 2] = True
                    if nb % 2 == 0 and nb > 3:
                        col[nb // 2 - 1] = True
            # one side in a few looks into a court with small windows only
            for k, z, z1 in zip(ks, zk, zk1):
                h = z1 - z
                if k <= 0:
                    self.ground_floor(sh, s, d, idx, k, z, h, c0, cc, bw, free, soil, shop, role, wins, strips)
                    continue
                if plain and nb > 1 and L < 6:
                    cols = np.arange(nb) % 2 == 0
                else:
                    cols = np.ones(nb, bool)
                at = cc + (((k % 2) * 2 - 1) * min(0.35, (bw - ww) / 2 - 0.2) if s.get("stagger") and bw - ww > 0.5 else 0.0)
                bal = col & (free(c0 + 0.05, c0 + bw - 0.05, z - 0.2, z + 2.35) if b != "axis" else
                             free(cc - ww, cc + ww, z - 0.2, z + 2.4))
                if b == "axis" and k > 3:
                    bal[:] = False
                bal &= np.array([across[int(x):math.ceil(x + bw)].max(initial=-1e4) < z for x in c0])
                if k <= 3:
                    bal &= np.array([not (first if k == 1 else lane)[int(x):math.ceil(x + bw)].any() for x in c0])
                hw = min(wh, h - sill - 0.35)
                win = cols & ~bal & free(at - ww / 2, at + ww / 2, z + sill, z + sill + hw, min(sill, SILL) if k < 3 else -0.25)
                for i in np.flatnonzero(win):
                    wins.append((at[i] - ww / 2, z + sill, at[i] + ww / 2, z + sill + hw, name, s["recess"]))
                    if s["shutters"]:
                        shut.append((at[i], z + sill, ww, hw))
                pw = min(2.3, bw - 0.5) if s["kind"] not in ("borgo", "palazzo") else ww
                pm = {"nuovo": "vetro", "mattone": "vetro", "borgo": "alto", "palazzo": "alto"}.get(s["kind"], "porta")
                ph = min(2.3, h - 0.4)
                for i in np.flatnonzero(bal):
                    wins.append((cc[i] - pw / 2, z + 0.06, cc[i] + pw / 2, z + 0.06 + ph, pm, s["recess"]))
                    if s["shutters"] and pm == "alto":
                        shut.append((cc[i], z + 0.06, pw, ph))
                for i, j in runs(bal):
                    e = 0.12 if b != "axis" else (bw - ww) / 2 - 0.45
                    balc.append((k, z, c0[i] + e, c0[j] + bw - e))
                for q, r_ in ((win, s["row"]), (bal, "balcone" if b != "axis" else "alto")):
                    for i, j in runs(q):
                        strips.append((r_, c0[i], c0[j] + bw, z, z1, j - i + 1))
            self.street_windows(s, wins, balc, c0, cc, bw, free, soil, shop)
        # the walls: cut open near, whole further off
        W = np.array([w[:4] for w in wins]).reshape(-1, 4)
        hole = shapely.union_all(shapely.box(*W.T)) if len(W) else shapely.Polygon()
        cut = F.difference(hole) if len(W) else F
        for lv, G in (((0,), cut), ((1, 2), F.simplify(0.08))):
            for a_, b_, m_, t_ in zones:
                sh.wall(lv, m_, G if len(zones) == 1 else G.intersection(shapely.box(-1, a_, L + 1, b_)), t_)
        self.windows(sh, wins, s, zones, idx)
        self.rhythm(sh, s, wins, balc, F, L, nb, c0, bw, zg, zt, near, us, idx)
        for i, (u, z, w, h) in enumerate(shut):
            if d.chance(0.12, f"closed{idx}/{i}"):
                q = [(u - w / 2, z, u, z + h), (u, z, u + w / 2, z + h)]
            else:
                q = [(u - w - 0.04, z, u - w / 2 - 0.04, z + h), (u + w / 2 + 0.04, z, u + w + 0.04, z + h)]
            sh.rects((0,), "mp_citta_atlas", q, art.rects()["persiana"][0], tint(s["shutters"]), 0.05)
            sh.boxes((0,), "bld_plaster", [(x0, x1, z0, z1, 0, 0.05) for x0, z0, x1, z1 in q], tint(s["shutters"]) * 0.8, "lr")
        # far: one strip of windows a storey
        def far_tone(z):
            m_, t_ = next((q[2], q[3]) for q in zones if z + 1.2 < q[1])
            return seen(t_, m_)
        for r_, u0, u1, z, z1, nw in strips:
            v0, v1 = art.row_v(r_)
            if max(far_tone(z)) < DARK:                        # the tone darkens the panes of the strip too: a black box. Windows one by one
                continue
            sh.rects((1,), "mp_citta_rows", [(u0, z, u1, z1)], (0, v0, nw / 4, v1), far_tone(z), 0.08)
            sh.rects((2,), "mp_citta_rows", [(u0, z, u1, z1)], (0, v0, nw / 4, v1), far_tone(z), 0.15)
        if wins:
            W = np.array([w[:4] for w in wins])
            dark = np.array([max(far_tone(w[1])) < DARK for w in wins])
            uv = [art.window_uv(w[4], int(d.u(f"v{idx}/{i}") * 4)) for i, w in enumerate(wins)]
            k = np.flatnonzero(dark & np.array([v is not None for v in uv]))
            if len(k):
                for lv, out in ((1, 0.08), (2, 0.15)):
                    sh.rects((lv,), "mp_citta_rows", W[k], np.array([uv[i] for i in k]), (1, 1, 1), out)
        self.balconies(sh, balc, s, d, bw, idx)
        # bands, cornice, plinth
        clear = near < zt - 1.0
        if s["band"] and L > 2:
            for k, z in zip(ks, zk):
                if k < 1 or (s["bands"] == "first" and k not in (1, self.n)):
                    continue
                for i, j in runs((near < z - 0.5) & shapely.covers(F, shapely.box(us - 0.45, z - 0.25, us + 0.45, z + 0.1))):
                    e = 0.05 if i == 0 else 0.0
                    sh.boxes((0, 1) if s["bands"] == "all" else (0,), "bld_plaster",
                             [(us[i] - 0.5 - e, min(us[j] + 0.5, L) + e, z - 0.22, z + 0.06, 0, 0.05)], tint(s["band"], "bld_plaster"), "ftb")
        if s["cornice"] and L > 2 and clear.any():
            h, out = s["cornice"]
            for i, j in runs(clear & shapely.covers(F, shapely.box(np.maximum(us - 0.45, 0.03), zt - h - 0.3, np.minimum(us + 0.45, L - 0.03), zt - 0.12))):
                sh.boxes((0, 1), "bld_plaster", [(us[i] - 0.5, min(us[j] + 0.5, L), zt - h - 0.05, zt - 0.05, 0, out)],
                         tint(s["edge"][2] if s["edge"] else s["surround"] or (222, 218, 208), "bld_plaster"), "flrb")
        if L > 0.6 and s["kind"] != "nuovo" and not s["base"]:
            q = [(max(0, u - 0.5), min(L, u + 0.5), g - 0.3, g + 0.55, 0, 0.02) for u, g, c in zip(us, soil, near) if c < g + 1.0
                 and F.covers(shapely.box(max(0.03, u - 0.45), g + 0.05, min(L - 0.03, u + 0.45), g + 0.5))]
            q = [b for b in q if not any(w[0] < b[1] and w[2] > b[0] and w[1] < b[3] for w in wins)]
            sh.boxes((0,), "bld_plaster", q, tint((156, 153, 146), "bld_plaster"), "ft")

    def shop_at(self, o, a, nr, L):
        """Which metres of the wall carry one of the level's shop fronts (they come from OSM)."""
        out = np.zeros(int(L) + 2, bool)
        tree, pts = self.shops
        if tree is None:
            return out
        near = tree.query(shapely.LineString([o, o + a * L]).buffer(1.6))
        if len(near):
            q = pts[near]
            q = q[q[:, 2] < self.z0 + self.s["ground"] + 1.5]
            u, d = (q[:, :2] - o) @ a, (q[:, :2] - o) @ nr
            u = u[(d > -0.2) & (d < 1.5) & (u > 0) & (u < L)]
            out[u.astype(int)] = True
        return out

    def ground_floor(self, sh, s, d, idx, k, z, h, c0, cc, bw, free, soil, shop, role, wins, strips):
        old = s["kind"] in ("borgo", "palazzo")
        nb = len(cc)
        taken = np.array([shop[max(0, int(x)):int(x + bw) + 1].any() for x in c0])
        if k < 0:
            taken[:] = False
        glazed = (taken | (s["glazed"] and k == 0 and role != "side")) & (bw > 1.6)
        gw, gh = min(2.6, bw - 0.4) if old else bw - 0.3, min(2.9, h - 0.7)
        g = glazed & free(cc - gw / 2, cc + gw / 2, z + 0.1, z + 0.1 + gh)
        door = np.zeros(nb, bool)
        if k == 0 and role != "side" and not taken.all():
            free_d = free(cc - 0.85, cc + 0.85, z + 0.02, z + 2.5) & ~taken
            if free_d.any():
                q = np.flatnonzero(free_d)
                door[q[len(q) // 2]] = True
        box = np.zeros(nb, bool)
        if k == 0 and role == "back" and not old and s["kind"] != "ufficio" and bw >= 3.0:
            box = free(cc - 1.3, cc + 1.3, z + 0.02, z + 2.2) & ~taken & ~door & np.array([d.chance(0.45, f"box{idx}/{i}") for i in range(nb)])
        kind, sill, ww, hw = ("alto", 1.15, 1.12, 1.7) if old else ("quad", 1.15, min(1.3, bw - 0.6), 1.2)
        if s["kind"] in ("mattone", "ufficio"):
            kind = "scuro"
        elif s["kind"] == "nuovo":
            kind, sill, ww, hw = "stretta", 0.35, 1.0, 2.1
        w = free(cc - ww / 2, cc + ww / 2, z + sill, z + sill + hw, min(sill, SILL) - 0.1) & ~g & ~door & ~box
        for i in np.flatnonzero(g & ~door):
            wins.append((cc[i] - gw / 2, z + 0.1, cc[i] + gw / 2, z + 0.1 + gh, "vetrina", 0.3))
        for i in np.flatnonzero(door):
            wins.append((cc[i] - 0.85, z + 0.02, cc[i] + 0.85, z + 2.5, "legno" if old else "portone", 0.3))
        for i in np.flatnonzero(box):
            wins.append((cc[i] - 1.3, z + 0.02, cc[i] + 1.3, z + 2.2, "box", 0.25))
        for i in np.flatnonzero(w):
            wins.append((cc[i] - ww / 2, z + sill, cc[i] + ww / 2, z + sill + hw, kind, s["recess"]))
        for q, r_ in ((g | door, "vetrina"), (w, "cortile")):
            for i, j in runs(q):
                strips.append((r_, c0[i], c0[j] + bw, z, z + h, j - i + 1))

    def street_windows(self, s, wins, balc, c0, cc, bw, free, soil, shop):
        """On a slope the storeys, laid out level, leave stretches of blank wall at the eye's height: a window that follows
        the ground in every bay that has no opening there."""
        old = s["kind"] in ("borgo", "palazzo")
        name, w, h = {"nuovo": ("stretta", 1.0, 1.4), "mattone": ("scuro", 1.2, 1.2), "ufficio": ("scuro", 1.2, 1.2)}.get(
            s["kind"], ("alto", 1.0, 1.5) if old else ("quad", 1.2, 1.2))
        if bw < w + 0.5:
            return
        g = np.array([soil[int(x):math.ceil(x + bw)].max(initial=-1e4) for x in c0])
        ok = free(cc - w / 2, cc + w / 2, g + 1.1, g + 1.1 + h)
        for i in np.flatnonzero(ok):
            if shop[max(0, int(c0[i])):int(c0[i] + bw) + 1].any():
                continue
            if any(q[0] < c0[i] + bw and q[2] > c0[i] and min(q[3], g[i] + 2.8) - max(q[1], g[i] + 0.5) > 0.5 for q in wins):
                continue
            z = g[i] + 1.1
            u0, u1 = cc[i] - w / 2 - 0.2, cc[i] + w / 2 + 0.2
            if any(q[0] < u1 and q[2] > u0 and q[1] < z + h + 0.3 and q[3] > z - 0.3 for q in wins) or \
                    any(q[2] < u1 and q[3] > u0 and z - 1.2 < q[1] < z + h + 0.4 for q in balc):
                continue
            wins.append((cc[i] - w / 2, z, cc[i] + w / 2, z + h, name, s["recess"]))

    def rhythm(self, sh, s, wins, balc, F, L, nb, c0, bw, zg, zt, near, us, idx):
        """Fields of colour under the windows, pilasters between the bays, awnings over shops and windows."""
        W = [w for w in wins if w[1] > zg]
        if s["field"] and W:
            q = []
            by = {}
            for w in W:
                by.setdefault(round((w[0] + w[2]) / 2, 1), []).append(w)
            for col in by.values():
                col.sort(key=lambda w: w[1])
                for a, b in zip([None] + col[:-1], col):
                    lo = a[3] if a is not None else b[1] - 0.75
                    if 0.25 < b[1] - lo < 2.2:
                        q.append((b[0], lo + 0.02, b[2], b[1] - 0.06))
            q = [r for r in q if F.covers(shapely.box(*r)) and near[min(int(r[0]), len(near) - 1)] < r[1]
                 and not any(z - 0.3 < r[3] and z + 1.1 > r[1] and u0 < r[2] and u1 > r[0] for _, z, u0, u1 in balc)]
            if q:
                sh.rects((0, 1), "bld_plaster", q, (0, 0, 0.3, 0.3), tint(s["field"], "bld_plaster"), 0.012)
        if s["piers"] and nb > 1:
            col, w, out = s["piers"]
            q = []
            for u in [c0[0]] + [c + bw for c in c0]:
                u = min(max(u, w / 2 + 0.02), L - w / 2 - 0.02)
                i = min(int(u), len(near) - 1)
                z0, z1 = max(zg, near[i] + 0.3), zt - (s["cornice"][0] if s["cornice"] else 0.0) - 0.06
                if z1 - z0 < 3 or any(x[0] < u + w / 2 + 0.03 and x[2] > u - w / 2 - 0.03 and x[3] > z0 for x in wins) or \
                        any(a < u + w / 2 and b > u - w / 2 for _, _, a, b in balc) or not F.covers(shapely.box(u - w / 2, z0, u + w / 2, z1 - 0.02)):
                    continue
                q.append((u - w / 2, u + w / 2, z0, z1, 0, out))
            sh.boxes((0,), "bld_plaster", q, tint(col, "bld_plaster"), "flr")
            sh.boxes((1,), "bld_plaster", q, tint(col, "bld_plaster"), "f")
        d = self.dice
        tents = [(w, 1.25, 0.65, s["shop"]) for i, w in enumerate(wins) if w[4] == "vetrina" and d.chance(0.6 if s["kind"] != "ufficio" else 0.15, "shoptent")]
        if s["tent"]:
            tents += [(w, 0.75, 0.6, s["tent"]) for i, w in enumerate(W) if w[4] in ("quad", "scuro") and d.chance(0.22, f"tent{idx}/{i}")]
        for colour in {t[3] for t in tents}:
            A = np.array([(w[0] - 0.05, w[2] + 0.05, w[3] + 0.08, out, drop) for w, out, drop, c in tents if c == colour])
            x0, x1, zz, out, drop = A.T
            zero = zz * 0
            sh.quads((0, 1), "mp_citta_cloth", np.stack([np.stack(q, 1) for q in ((x0, zz - drop, out), (x1, zz - drop, out), (x1, zz, zero + 0.05), (x0, zz, zero + 0.05))], 1),
                     ((0, 0), (1, 0), (1, 1), (0, 1)), tint(colour))
            sh.quads((0,), "mp_citta_cloth", np.stack([np.stack(q, 1) for q in ((x0, zz - drop - 0.2, out), (x1, zz - drop - 0.2, out), (x1, zz - drop, out), (x0, zz - drop, out))], 1),
                     ((0, 0), (1, 0), (1, 1), (0, 1)), tint(colour) * 0.9)
        if s["green"] and balc:
            q = []
            for j, (k, z, u0, u1) in enumerate(balc):
                x = u0 + 0.2
                while x + 0.9 < u1:
                    if d.chance(0.3, f"plant{idx}/{j}/{x:.0f}"):
                        q.append((x, x + 0.8, z + 0.92, z + 1.16 + 0.2 * d.u(f"tall{idx}/{j}/{x:.0f}"), s["depth"] - 0.05, s["depth"] + 0.22))
                    x += 1.1
            if q:
                sh.boxes((0,), "bld_plaster", q, tint(d.of(((86, 112, 62), (104, 124, 70), (72, 98, 60)), "leaf"), "bld_plaster"), "flrtb")

    def windows(self, sh, wins, s, zones, idx):
        """zones: from and to which height the wall has which material and colour."""
        if not wins:
            return
        W = np.array([w[:4] for w in wins])
        re = np.array([w[5] for w in wins])
        R = art.rects()
        d = self.dice
        lit, uv = [], []
        for i, w in enumerate(wins):
            v = R[w[4]]
            uv.append(v[int(d.u(f"v{idx}/{i}") * len(v))])
            lit.append(w[4] not in ("legno", "box") and d.chance(0.8 if w[4] == "vetrina" else 0.33, f"lit{idx}/{i}"))
        uv, lit = np.array(uv), np.array(lit)
        for m, q in (("mp_citta_atlas", ~lit), ("mp_citta_lit", lit)):
            sh.rects((0,), m, W[q], uv[q], (1, 1, 1), -re[q])
        u0, z0, u1, z1 = W.T
        o = np.zeros(len(W))
        for Q, dark in ((((u0, z0, o), (u0, z0, -re), (u0, z1, -re), (u0, z1, o)), 0.92), (((u1, z0, -re), (u1, z0, o), (u1, z1, o), (u1, z1, -re)), 0.92),
                        (((u0, z1, -re), (u1, z1, -re), (u1, z1, o), (u0, z1, o)), 0.8)):
            q = np.stack([np.stack(p, 1) for p in Q], 1)
            for za, zb, mat, c in zones:
                k = (z0 >= za) & (z0 < zb)
                sh.quads((0,), mat, q[k], q[k][:, :, [2, 1]] / WALL_TILE[mat], c * dark)
        low = np.array([w[4] in ("legno", "portone", "box", "vetrina") for w in wins])
        out = 0.05 if s["kind"] != "ufficio" else 0.02
        sill = np.stack([u0 - 0.06, u1 + 0.06, z0 - 0.05, z0, -re, np.full(len(W), out)], 1)
        sh.boxes((0,), "bld_plaster", sill[~low], tint((196, 193, 186), "bld_plaster"), "ft")
        sh.boxes((0,), "bld_plaster", sill[low], tint((150, 148, 142), "bld_plaster"), "t")
        if s["surround"]:
            q = W[~low]
            t = 0.14
            x0, y0, x1, y1 = q.T
            fr = np.concatenate([np.stack(p, 1) for p in ((x0 - t, y0, x0, y1), (x1, y0, x1 + t, y1), (x0 - t, y1, x1 + t, y1 + t))])
            sh.rects((0,), "bld_plaster", fr, (0, 0, 0.1, 0.4), tint(s["surround"], "bld_plaster"), 0.025)

    def balconies(self, sh, balc, s, d, bw, idx):
        if not balc:
            return
        dp = s["depth"]
        slab = np.array([(u0, u1, z - 0.18, z, 0, dp) for _, z, u0, u1 in balc])
        sc = tint(s["band"] or (214, 211, 203), "bld_plaster")
        sh.boxes((0,), "bld_plaster", slab, sc, "fblrt")
        sh.boxes((1,), "bld_plaster", slab, sc, "fb")
        u0, u1, z = slab[:, 0], slab[:, 1], slab[:, 3]
        rail, top = s["rail"], 1.0
        if rail == "solid":
            c = tint(d.of(PARAPET, "parapet") if d.chance(0.6, "parapets") else s["tone"], "bld_plaster")
            f = np.stack([u0, u1, z - 0.02, z + top, np.full(len(z), dp - 0.09), np.full(len(z), dp + 0.02)], 1)
            sh.boxes((0,), "bld_plaster", f, c, "fitlr")
            sh.boxes((1,), "bld_plaster", f, c, "f")
            for x0, x1 in ((u0, u0 + 0.09), (u1 - 0.09, u1)):
                e = np.stack([x0, x1, z, z + top, o_(z), np.full(len(z), dp - 0.05)], 1)
                sh.boxes((0,), "bld_plaster", e, c, "lrt")
                sh.boxes((1,), "bld_plaster", e, c, "lr")
        else:
            mat, c = ("mp_citta_rails", tint(s["rail_col"])) if rail == "rails" else ("mp_citta_glass", (1, 1, 1))
            for A, B in (((u0, dp - 0.04), (u1, dp - 0.04)), ((u0 + 0.03, o_(z)), (u0 + 0.03, dp)), ((u1 - 0.03, dp), (u1 - 0.03, o_(z)))):
                a_, b_ = np.broadcast_to(A[0], z.shape), np.broadcast_to(B[0], z.shape)
                d0, d1 = np.broadcast_to(A[1], z.shape), np.broadcast_to(B[1], z.shape)
                Q = np.stack([np.stack(q, 1) for q in ((a_, z + 0.02, d0), (b_, z + 0.02, d1), (b_, z + top, d1), (a_, z + top, d0))], 1)
                n = np.maximum(np.round(np.hypot(b_ - a_, d1 - d0)), 1)
                T = np.stack([np.stack(q, 1) for q in ((n * 0, n * 0), (n, n * 0), (n, n * 0 + 1), (n * 0, n * 0 + 1))], 1)
                sh.quads((0, 1), mat, Q, T, c)
        # walls between flats on long balconies, awnings
        part, awn = [], []
        for j, (k, zb, x0, x1) in enumerate(balc):
            nb = int(round((x1 - x0) / bw))
            for i in range(2, nb, 2):
                part.append((x0 + i * bw - 0.04, x0 + i * bw + 0.04, zb, zb + self.fh - 0.2, 0, dp - 0.1))
            if s["awning"]:
                for i in range(nb):
                    if d.chance(0.35, f"awn{idx}/{j}/{i}"):
                        awn.append((x0 + i * bw + 0.15, x0 + (i + 1) * bw - 0.35, zb + min(2.6, self.fh - 0.25)))
        if len(part):
            sh.boxes((0,), "bld_plaster", part, sc * 0.95, "lrf")
        if awn:
            A = np.array(awn)
            x0, x1, zz = A.T
            Q = np.stack([np.stack(q, 1) for q in ((x0, zz - 0.75, zz * 0 + dp + 0.25), (x1, zz - 0.75, zz * 0 + dp + 0.25), (x1, zz, zz * 0 + 0.1), (x0, zz, zz * 0 + 0.1))], 1)
            sh.quads((0, 1), "mp_citta_cloth", Q, ((0, 0), (1, 0), (1, 1), (0, 1)), tint(s["awning"]))


def o_(z):
    return np.zeros(len(z))


def tone_far(s, wall):
    """The colour of a strip of windows' own wall: the white of the picture stands for the wall's texture."""
    return np.clip(np.asarray(s["tone"], float) / 255.0, 0, 1)


# ------------------------------------------------------------------ what goes
class Segments:
    """Every wall triangle of the city in plan, to say whose wall a piece hangs on."""

    def __init__(self, P, mine):
        nr = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
        ln = np.maximum(np.linalg.norm(nr, axis=1), 1e-9)
        ok = np.abs(nr[:, 2]) < 0.1 * ln
        P, self.mine, self.n = P[ok], mine[ok], (nr / ln[:, None])[ok][:, :2]        # mine: 0 or the number of the house
        t = np.stack([-self.n[:, 1], self.n[:, 0]], 1)
        s = np.einsum("tcd,td->tc", P[:, :, :2], t)
        i, j, r = s.argmin(1), s.argmax(1), np.arange(len(P))
        self.lines = shapely.linestrings(np.stack([P[r, i, :2], P[r, j, :2]], 1))
        self.z0, self.z1 = P[:, :, 2].min(1), P[:, :, 2].max(1)
        self.tree = shapely.STRtree(self.lines)

    def normals(self, P):
        """The normals of the triangles P and of the wall nearest to each."""
        n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])[:, :2]
        j = self.tree.nearest(shapely.points(P.mean(1)[:, :2]))
        return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9), self.n[j]

    def owner(self, c, reach=REACH):
        """For points (k, 3): (0 nobody's wall within reach, 1 a wall that stays, 2 one that goes; how far)."""
        who, dist = self.house(c, reach)
        return np.minimum(who, 2), dist

    def house(self, c, reach=REACH):
        """As owner, but 1 + the number of the house."""
        out, dist = np.zeros(len(c), int), np.full(len(c), np.inf)
        if not len(c):
            return out, dist
        pt = shapely.points(c[:, :2])
        i, j = self.tree.query(pt, predicate="dwithin", distance=reach)
        ok = (c[i, 2] > self.z0[j] - 0.3) & (c[i, 2] < self.z1[j] + 0.3)
        i, j = i[ok], j[ok]
        dd = shapely.distance(pt[i], self.lines[j])
        o = np.lexsort((self.mine[j], dd.round(2), i))
        i, j, dd = i[o], j[o], dd[o]
        first = np.r_[True, i[1:] != i[:-1]] if len(i) else np.zeros(0, bool)
        out[i[first]] = 1 + self.mine[j[first]]
        dist[i[first]] = dd[first]
        return out, dist


def _strip(args):
    """The pieces of the treated houses out of one shape. Returns (path, triangles out, empty)."""
    import swap_buildings as sb
    path, pos, shell = args
    seg, high, ground, gone_keys = _S["seg"], _S["high"], _S["ground"], _S["gone"]
    d = cdae.read(path)
    pos = np.asarray(pos, float)
    names = np.array([m["name"] for m in d["materials"]] + [""])
    near = set(sb.level_meshes(d)[0])
    total = 0
    for k, m in enumerate(d["meshes"]):
        if m["type"] != 0 or not m["verts"][0]:
            continue
        V, _, T, M, _ = sb.corners(d, [k])
        W = V[T] + pos
        mat = names[M]
        roof = np.char.startswith(mat.astype(str), "bld_roof_")
        gone = np.zeros(len(T), bool)
        if shell and k in near:
            wall = np.isin(mat, WALLS)
            gone |= wall & np.isin(_key(W), gone_keys)
            ask = np.flatnonzero(~roof & ~wall & ~np.char.startswith(mat.astype(str), "bld_landmark"))
            own, _ = seg.owner(W[ask].mean(1))
            gone[ask] = own == 2
            ask = np.flatnonzero(wall & ~gone)                 # slabs and other small pieces of plaster in front
            ask = ask[np.isin(_key(W[ask]), _S["small"])]
            own, _ = seg.owner(W[ask].mean(1))
            gone[ask] = own == 2
        elif shell:                                            # the further levels: walls on the planes of the walls that go
            nr = np.cross(W[:, 1] - W[:, 0], W[:, 2] - W[:, 0])
            nz = np.abs(nr[:, 2]) / np.maximum(np.linalg.norm(nr, axis=1), 1e-9)
            c = W.mean(1)
            own, _ = seg.owner(c)
            top = high(c[:, 0], c[:, 1])
            gone = (own == 2) & ~roof & ((nz < 0.35) | (c[:, 2] < top - 0.8))
        else:
            from case_auto import components
            lab = components(W)
            n = lab.max() + 1
            size = np.bincount(lab)
            c = np.stack([np.bincount(lab, W[:, :, i].mean(1)) / size for i in range(3)], 1)
            z1 = np.full(n, -1e9)
            np.maximum.at(z1, lab, W[:, :, 2].max(1))
            own, far = seg.owner(c)
            top = high(c[:, 0], c[:, 1])
            bad = own == 2
            if "/extras/" in path:                             # what stands on the ground stays, flower boxes do not
                bad &= (c[:, 2] > ground(c[:, 0], c[:, 1]) + 1.7) | (far < 0.5)
            if "/details/" in path:                            # gutters at the eaves and what is on the roof stay
                x0, x1 = np.full((n, 2), 1e9), np.full((n, 2), -1e9)
                np.minimum.at(x0, lab, W[:, :, :2].min(1))
                np.maximum.at(x1, lab, W[:, :, :2].max(1))
                bad &= (x1 - x0).max(1) < 1.0
            if "/relief/" in path:
                bad &= c[:, 2] <= top - 0.6
                # walls the relief step closed (the gable under a vault, the end of a shed roof) stay, in the house's tone
                nr = np.cross(W[:, 1] - W[:, 0], W[:, 2] - W[:, 0]) / 2
                area = np.linalg.norm(nr, axis=1)
                big = np.bincount(lab, area * (np.abs(nr[:, 2]) < 0.1 * area) * (mat == "bld_plaster")) > GABLE
                if (bad & big).any() and m["colors"][0] == len(V):
                    who, _ = seg.house(c)
                    C = np.frombuffer(m["colors"][2], np.uint8).reshape(-1, 4).copy()
                    for i in np.flatnonzero(bad & big):
                        C[np.unique(T[lab == i]), :3] = np.round(tint(_S["tones"][who[i] - 2], "bld_plaster") * 255)
                        total += 1
                    m["colors"] = (*m["colors"][:2], C.tobytes())
                bad &= ~big
            gone = bad[lab]
        total += _calm(m, W, T, mat, roof | gone, shell)
        if gone.any():
            total += int(gone.sum())
            sb._change(d, k, np.zeros((len(V), 3)), gone)
    if not total:
        return path, 0, False
    if sb.empty(d):
        os.remove(path)
        return path, total, True
    sb.put(path, cdae.encode_raw(d))
    return path, total, False


def _calm(m, W, T, mat, no, shell):
    """The plaster of the small houses that stay, never stronger than CHROMA: beside the city's houses the orange and the
    egg yellow of case_auto stand out (no such walls in the photos). Returns how many triangles changed."""
    nr = np.cross(W[:, 1] - W[:, 0], W[:, 2] - W[:, 0])
    flat = np.abs(nr[:, 2]) < 0.35 * np.maximum(np.linalg.norm(nr, axis=1), 1e-9)
    mat = mat.astype(str)
    q = flat & ~no & (np.isin(mat, ("bld_plaster",)) | np.char.startswith(mat, "mp_far_blur") if shell
                      else np.char.startswith(mat, "mp_auto_plaster"))
    if not q.any() or m["colors"][0] != m["verts"][0]:
        return 0
    c = W[q].mean(1)
    q[np.flatnonzero(q)] = shapely.contains_xy(_S["town"], c[:, 0], c[:, 1])
    v = np.unique(T[q])
    C = np.frombuffer(m["colors"][2], np.uint8).reshape(-1, 4).copy()
    X = C[v, :3].astype(float)
    top = X.max(1, keepdims=True)
    f = CHROMA * top / np.maximum(top - X.min(1, keepdims=True), 1e-6)
    hot = f[:, 0] < 1
    if not hot.any():
        return 0
    C[v[hot], :3] = np.round(top - (top - X) * f)[hot]
    m["colors"] = (*m["colors"][:2], C.tobytes())
    return int(hot.sum())


def _key(W):
    """One number per triangle from its middle (cm)."""
    c = np.round(W.mean(1) * 50).astype(np.int64)
    return (c[:, 0] * 73856093) ^ (c[:, 1] * 19349663) ^ (c[:, 2] * 83492791)


_S = {}                                                        # what the workers read (fork)


def _house(i):
    """(number, House or None when it is too low)."""
    h = House(_S["P"][_S["cuts"][i]], _S["plans"][i], _S["rec"][i])
    return i, h if h.height >= (MIN_HIGH_WIDE if h.plan.area >= WIDE else MIN_HIGH) else None


def _plan(i):
    return i, footprint(_S["P"][_S["cuts"][i]])


def _build(tile):
    """One tile's shape: (tile, bytes, triangles per level, kinds, windows)."""
    sh, kinds = Sheet(), collections.Counter()
    for h in _S["tiles"][tile]:
        kinds[h.dress(sh)] += 1
    names = sorted({m for _, m in sh.parts})
    pos = np.array([(tile[0] + 0.5) * TILE, (tile[1] + 0.5) * TILE, 0.0])
    lev, tri, box = {}, [], [np.full(3, 1e9), np.full(3, -1e9)]
    for l in range(3):
        P, U, C, M = [], [], [], []
        for i, m in enumerate(names):
            for t, uv, c in sh.parts.get((l, m), ()):
                P.append(t.reshape(-1, 3) - pos)
                U.append(np.asarray(uv).reshape(-1, 2))
                C.append(np.repeat(c, 3, 0))
                M.append(np.full(len(t), i))
        P, U, C, M = np.concatenate(P), np.concatenate(U), np.concatenate(C), np.concatenate(M)
        ar = np.linalg.norm(np.cross(P[1::3] - P[::3], P[2::3] - P[::3]), axis=1) > 1e-5
        keep = np.repeat(ar, 3)
        P, U, C, M = P[keep], U[keep], C[keep], M[ar]
        n = np.cross(P[1::3] - P[::3], P[2::3] - P[::3])
        N = np.repeat(n / np.linalg.norm(n, axis=1, keepdims=True), 3, 0)
        col = np.c_[np.round(np.clip(C, 0, 1) * 255), np.full(len(C), 255)].astype(np.uint8)
        # the same corner with the same normal, uv and colour is one vertex
        row = np.concatenate([np.round(P * 1000), np.round(N * 100), np.round(U * 4096), col], 1).astype(np.int64)
        _, at, inv = np.unique(np.ascontiguousarray(row).view(np.dtype((np.void, row.dtype.itemsize * row.shape[1]))).ravel(),
                               return_index=True, return_inverse=True)
        lev[l] = dict(positions=P[at], normals=N[at], uvs=U[at], colors=col[at], tris=inv.reshape(-1, 3), tri_materials=M)
        tri.append(len(M))
        box = [np.minimum(box[0], P.min(0)), np.maximum(box[1], P.max(0))]
    r = float(np.linalg.norm(box[1] - box[0])) / 2
    size = [max(6, round(r * 1000 / NEAR)), max(4, round(r * 1000 / MID)), 2]
    data = cdae.encode_details([(size[l], lev[l]) for l in range(3)], names, object_name="citta", smallest=2)
    return tile, data, tri, kinds


def materials():
    L = f"/levels/{LEVEL_NAME}/{D}"
    def m(name, pic, rough=0.8, **k):
        return bng.material(name, color_map=f"{L}/{pic}.color.png", roughness=None if "roughness_map" in k else rough, vert_color=True, **k)
    out = [m("mp_citta_atlas", "t_citta_atlas", roughness_map=f"{L}/t_citta_atlas_r.data.png"),
           m("mp_citta_lit", "t_citta_atlas", roughness_map=f"{L}/t_citta_atlas_r.data.png"),
           m("mp_citta_glass", "t_citta_glass", 0.08, double_sided=True,
             extra={"translucent": True, "translucentBlendOp": "LerpAlpha", "translucentZWrite": False, "castShadows": False}),
           m("mp_citta_rows", "t_citta_rows", 0.6, double_sided=True),
           m("mp_citta_rails", "t_citta_rails", 0.5, alpha_test=90, double_sided=True, ground_type="METAL"),
           m("mp_citta_cloth", "t_citta_cloth", 0.9, double_sided=True),
           # the walls from both sides, as bld_plaster: some gables of the survey face inwards
           m("bld_brick", "t_bld_brick_b", 0.9, normal_map=f"{L}/t_bld_brick_nm.normal.png", double_sided=True),
           m("bld_panel", "t_bld_panel_b", 0.6, normal_map=f"{L}/t_bld_panel_nm.normal.png", double_sided=True)]
    out += [m(k, f"t_{k}_b" if k in LOOKS else "t_bld_brick_b", 0.9 if "brick" in k else 0.6, normal_map=f"{L}/t_{k[:9]}_nm.normal.png", double_sided=True)
            for k in (*LOOKS, ORANGE)]
    for q, pic in ((out[1], "t_citta_atlas_e"), (out[3], "t_citta_rows_e")):
        q["Stages"][0].update(emissiveMap=f"{L}/{pic}.color.png", emissiveFactor=[1, 1, 1], instanceEmissive=True)
    out[2]["Stages"][0]["opacityMap"] = f"{L}/t_citta_glass_o.data.png"
    out[4]["Stages"][0]["opacityMap"] = f"{L}/t_citta_rails_o.data.png"
    return out


def pictures(folder):
    from PIL import Image
    a, e, r = art.atlas()
    w, we = art.rows()
    c, o = art.rails()
    b, bn = art.bricks()
    p, pn = art.panels()
    glass, clear = art.balustrade()
    cloth = Image.new("RGB", (64, 64), (236, 236, 232))
    for name, im in (("t_citta_atlas.color", a), ("t_citta_atlas_e.color", e), ("t_citta_atlas_r.data", r), ("t_citta_rows.color", w),
                     ("t_citta_rows_e.color", we), ("t_citta_rails.color", c), ("t_citta_rails_o.data", o), ("t_bld_brick_b.color", b),
                     ("t_bld_brick_nm.normal", bn), ("t_bld_panel_b.color", p), ("t_bld_panel_nm.normal", pn), ("t_citta_cloth.color", cloth),
                     ("t_citta_glass.color", glass), ("t_citta_glass_o.data", clear)):
        im.save(f"{folder}/{name}.png")
    for k, (look, grey) in LOOKS.items():
        im = b if "brick" in k else p
        a = np.asarray(im.resize((im.width // 2, im.height // 2), Image.LANCZOS).convert("RGB"), float)
        a = a.mean(2, keepdims=True) * (np.asarray(look) / (255.0 * grey * MEAN[k[:9]]))
        Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(f"{folder}/t_{k}_b.color.png")


def made(lv):
    """The version of the step the level has (1: before there was a version.json)."""
    p = f"{lv}/{D}/version.json"
    return json.load(open(p))["citta"] if os.path.exists(p) else 1


def lost_walls(root, rows, reach, have):
    """The upright walls of the collision shapes that no drawn wall (have) stands for: those of the houses the step took over. One array a
    shape."""
    from scipy.spatial import cKDTree
    n0 = np.cross(have[:, 1] - have[:, 0], have[:, 2] - have[:, 0])
    ln = np.linalg.norm(n0, axis=1)
    have, n0, ln = have[ln > 1e-6], n0[ln > 1e-6], ln[ln > 1e-6]
    # points on the drawn walls, half a metre apart
    k = np.maximum(1, np.ceil(np.sqrt(ln / 2) / 0.6)).astype(int)
    pts, nrm = [], []
    for m in np.unique(np.minimum(k, 40)):
        t = np.flatnonzero(np.minimum(k, 40) == m)
        i, j = np.meshgrid(np.arange(m + 1), np.arange(m + 1))
        ok = i + j <= m
        w = np.stack([1 - (i[ok] + j[ok]) / m, i[ok] / m, j[ok] / m], 1)
        pts.append(np.einsum("kc,tcd->tkd", w, have[t]).reshape(-1, 3)), nrm.append(np.repeat(n0[t] / ln[t, None], len(w), 0))
    pts, nrm = np.concatenate(pts), np.concatenate(nrm)
    tree = cKDTree(pts)
    for o in rows:
        if o.get("class") != "TSStatic" or "_col." not in o.get("shapeName", "") or not reach.buffer(300).contains(shapely.Point(o["position"][:2])):
            continue
        W, _ = triangles(root, o)
        n = np.cross(W[:, 1] - W[:, 0], W[:, 2] - W[:, 0])
        l_ = np.linalg.norm(n, axis=1)
        up = (l_ > 1e-6) & (np.abs(n[:, 2]) < 0.05 * np.maximum(l_, 1e-9))
        W, n = W[up], n[up] / l_[up, None]
        if not len(W):
            continue
        c = W.mean(1)
        d, i = tree.query(c, k=8, distance_upper_bound=1.2)
        i = np.minimum(i, len(pts) - 1)
        same = np.isfinite(d) & (np.abs(np.einsum("tkd,td->tk", nrm[i], n)) > 0.97) & (np.abs(np.einsum("tkd,td->tk", pts[i] - c[:, None], n)) < 0.12)
        there = same.any(1)
        lab = houses_of_walls(W)
        area = l_[up]
        share = np.bincount(lab, area * there) / np.maximum(np.bincount(lab, area), 1e-9)
        lost = share[lab] < 0.35
        if lost.any():
            yield W[lost]


# ------------------------------------------------------------------ the step
def citta_step(root, report=None, only=None, workers=3):
    """only: (x0, y0, x1, y1), a try on one quarter."""
    from concurrent.futures import ProcessPoolExecutor
    import multiprocessing as mp
    import swap_buildings as sb
    t0 = time.time()
    lv = os.path.join(root, "levels", LEVEL_NAME)
    boxes = [c["box"] for c in cities()["cities"] if c["zone"] == LEVEL_NAME]
    if not boxes:
        return 0
    again = bool(glob.glob(f"{lv}/{D}/*.cdae"))
    if again and made(lv) >= VERSION:
        print("citta: the level has the city houses already, nothing done", flush=True)
        return 0
    rows = rows_of(items(lv, "buildings"))
    shell = [o for o in rows if o.get("class") == "TSStatic" and "/buildings/bld_" in o.get("shapeName", "")
             and "_col." not in o["shapeName"] and "bld_citta_" not in o["shapeName"]]
    if not shell or not shell[0]["shapeName"].endswith(".cdae"):
        raise SystemExit("citta: runs on a finished level (.cdae shapes)")
    area = shapely.unary_union([shapely.box(*b) for b in boxes])
    want = area.intersection(shapely.box(*only)) if only else area
    reach = want.buffer(300)
    walls, roofs = [], []
    for o in shell:
        if not reach.buffer(300).contains(shapely.Point(o["position"][:2])):
            continue
        W, m = triangles(root, o)
        walls.append(W[np.isin(m, WALLS)])
        roofs.append(W[np.char.startswith(m.astype(str), "bld_roof_")])
    lab, n = [], 0
    for W in walls:                                            # a house lies in one shape
        q = houses_of_walls(W)
        lab.append(q + n)
        n += int(q.max()) + 1 if len(q) else 0
    known = n                                                  # houses from here on have their walls from the collision shapes
    if again:
        for W in lost_walls(root, rows, reach, np.concatenate(walls)):
            q = houses_of_walls(W)
            walls.append(W), lab.append(q + n)
            n += int(q.max()) + 1
    P, lab = np.concatenate(walls), np.concatenate(lab)
    high = Heights(reach.bounds)
    for W in roofs:
        high.add(W)
    ground = Ground(lv)
    skip = left_alone()
    shapely.prepare(skip)
    order = np.argsort(lab, kind="stable")
    cuts = np.split(order, np.flatnonzero(np.diff(lab[order])) + 1)
    # the shop fronts of the level
    pts = []
    for o in rows_of(items(lv, "props/shopfronts")):
        if o.get("class") == "TSStatic" and reach.intersects(shapely.Point(o["position"][:2]).buffer(300)):
            pts.append(triangles(root, o)[0].mean(1))
    pts = np.concatenate(pts) if pts else np.zeros((0, 3))
    shops = (shapely.STRtree(shapely.points(pts[:, :2])) if len(pts) else None, pts)
    tree, R = register()
    small, plans = [], {}
    for i, ix in enumerate(cuts):
        ext = np.ptp(P[ix].reshape(-1, 3), axis=0)
        if ext[0] * ext[1] < 25 or ext[2] < 3 or len(ix) < 8:
            small.append(ix)
        elif ext[2] > 5 and ext[0] * ext[1] > 60 and shapely.contains_xy(reach, *P[ix[0], 0, :2]):
            plans[i] = None
    _S.update(P=P, cuts=cuts)
    fork = mp.get_context("fork")
    with ProcessPoolExecutor(workers, mp_context=fork) as ex:
        plans = dict(ex.map(_plan, plans, chunksize=64))
    solid = high.only_inside(plans.values())
    print(f"citta: {len(plans)} houses read, {time.time() - t0:.0f} s", flush=True)
    rec_of, why = {}, collections.Counter()
    for i, plan in plans.items():
        T = P[cuts[i]]
        c = T.reshape(-1, 3).mean(0)
        if again and lab[cuts[i][0]] < known:                  # it has walls: the first round left it alone
            continue
        if np.ptp(T[:, :, 2]) < 8 or not shapely.contains_xy(want, c[0], c[1]):
            continue
        # a neighbour that only touches a hand-made house is not left out
        if plan.area < 60 or plan.intersection(skip).area > 0.2 * plan.area:
            why["hand made or tiny"] += 1
            continue
        k = tree.query(plan.buffer(1.0), predicate="intersects")
        rec = max((R[i] for i in k), key=lambda r: ((r["gastw"] or 0), (r["garea"] or 0)), default=None)
        if rec and rec["gklas"] in KEEP_KLAS or any(R[j]["gklas"] in CHURCH and plan.contains(shapely.Point(R[j]["x"], R[j]["y"])) for j in k):
            why["use"] += 1
            continue
        rec_of[i] = rec
    _S.update(plans=plans, rec=rec_of, ground=ground, solid=solid, shops=shops)
    houses = []
    big = sorted(rec_of, key=lambda i: -len(cuts[i]))
    with ProcessPoolExecutor(workers, mp_context=fork) as ex:
        for i, h in ex.map(_house, big, chunksize=4):
            if h is None:
                why["low"] += 1
            else:
                h.ix = cuts[i]
                houses.append(h)
    houses.sort(key=lambda h: h.ix[0])
    neighbours(houses)
    print(f"citta: {len(houses)} houses, left {dict(why)}, {time.time() - t0:.0f} s", flush=True)
    if not houses:
        return 0
    mine = np.zeros(len(P), int)
    for i, h in enumerate(houses):
        mine[h.ix] = i + 1
    tiny = np.zeros(len(P), bool)
    if small:
        tiny[np.concatenate(small)] = True
    tiles = collections.defaultdict(list)
    for h in houses:
        c = h.plan.centroid
        tiles[int(c.x // TILE), int(c.y // TILE)].append(h)
    _S.update(tiles=tiles, seg=Segments(P[~tiny], mine[~tiny]), high=high, ground=ground, gone=_key(P[mine > 0]), small=_key(P[tiny]))
    _S["tones"] = [h.choose()["tone"] for h in houses]
    _S["town"] = want.difference(skip)
    shapely.prepare(_S["town"])
    # small pieces of wall in the plane of a treated wall (gables) are written with the house
    ix = np.flatnonzero(tiny)
    nr = np.cross(P[ix, 1] - P[ix, 0], P[ix, 2] - P[ix, 0])
    ix = ix[np.abs(nr[:, 2]) < 0.05 * np.maximum(np.linalg.norm(nr, axis=1), 1e-9)]
    who, _ = _S["seg"].house(P[ix].mean(1), 0.12)
    flush = np.abs(np.einsum("ij,ij->i", *_S["seg"].normals(P[ix]))) > 0.99
    for i in np.unique(who[(who > 1) & flush]):
        houses[i - 2].extra = P[ix[(who == i) & flush]]
    # the pieces out
    todo = [(root + o["shapeName"], o["position"], True) for o in shell if reach.contains(shapely.Point(o["position"][:2]))]
    if again:                                                  # those pieces went the first time
        todo = []
        for f in glob.glob(f"{lv}/{D}/bld_citta_*.cdae"):
            os.remove(f)
        sb.stream_drop(lv, lambda s: "/bld_citta_" in s)
        sb.put_rows(items(lv, "buildings"), [o for o in rows if "/bld_citta_" not in o.get("shapeName", "")])
    for g in PIECES if not again else ():
        for o in rows_of(items(lv, g)):
            if o.get("class") == "TSStatic" and o["shapeName"].endswith(".cdae") and reach.contains(shapely.Point(o["position"][:2])):
                todo.append((root + o["shapeName"], o["position"], False))
    rep = dict(houses=len(houses), left=dict(why), out={}, tiles=len(tiles), kinds=collections.Counter(), triangles=[0, 0, 0])
    folder = f"{lv}/{D}"
    os.makedirs(folder, exist_ok=True)
    new = []
    with ProcessPoolExecutor(workers, mp_context=fork) as ex:
        emptied = set()
        for path, k, empty in ex.map(_strip, todo, chunksize=4):
            g = path.split("/buildings/")[-1].split("/")[0] if path.count("/buildings/") else ""
            g = g if not g.endswith(".cdae") else "shells"
            rep["out"][g] = rep["out"].get(g, 0) + k
            if empty:
                emptied.add(path)
        print(f"citta: pieces out {rep['out']}, {time.time() - t0:.0f} s", flush=True)
        for tile, data, tri, kinds in ex.map(_build, sorted(tiles)):
            name = "bld_citta_%+03d_%+03d.cdae" % tile
            sb.put(f"{folder}/{name}", data)
            rep["triangles"] = [a + b for a, b in zip(rep["triangles"], tri)]
            rep["kinds"] += kinds
            new.append(bng.tsstatic(f"/levels/{LEVEL_NAME}/{D}/{name}", [(tile[0] + 0.5) * TILE, (tile[1] + 0.5) * TILE, 0.0],
                                    collision=False, annotation="BUILDINGS", nightEmissive="1", nightEmissiveColor="255 214 160",
                                    instanceColor=[0, 0, 0, 1], __parent="buildings"))
    if emptied:
        for f in sb.items_files(lv):
            r = rows_of(f)
            left = [o for o in r if root + o.get("shapeName", "") not in emptied]
            if len(left) != len(r):
                sb.put_rows(f, left)
        sb.stream_drop(lv, lambda s: root + s in emptied)
    sb.put_rows(items(lv, "buildings"), rows_of(items(lv, "buildings")) + new)
    pictures(folder)
    sb.put(f"{folder}/version.json", json.dumps({"citta": VERSION}).encode())
    bng.write_materials(f"{folder}/citta.materials.json", materials())
    rep.update(mb=round(sum(os.path.getsize(f) for f in glob.glob(f"{folder}/*.cdae")) / 1e6, 1), kinds=dict(rep["kinds"]),
               emptied=len(emptied), seconds=round(time.time() - t0))
    print("citta:", json.dumps(rep), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(rep, open(report, "w"), indent=1)
    return rep["houses"]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("root")
    ap.add_argument("--only")
    ap.add_argument("--report")
    ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args(argv)
    citta_step(os.path.abspath(a.root), a.report, [float(v) for v in a.only.split(",")] if a.only else None, a.workers)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
