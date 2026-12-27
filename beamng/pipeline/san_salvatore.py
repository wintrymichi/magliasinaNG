"""Monte San Salvatore by hand (2026-12-27, michi: "falli tutti", number 5 of the second list), FINISH step "san_salvatore":
the funicular from Paradiso over Pazzallo to the top and what stands on the summit. salvatore_basso.py has the street
station, the car, the bridges, salvatore_alto.py Pazzallo and the summit. Zones ti_1_0 and ti_1_m1: each part is built where
its place lies, nothing elsewhere, nothing on a level that has it.

On a finished zone: python swap_buildings.py ROOT --steps san_salvatore
"""
import json
import os
import sys

import case_kit as ck
import luoghi
import numpy as np
import salvatore_alto as alto
import salvatore_basso as basso
import salvatore_figure as figure
import salvatore_kit as sv
import shapely
from config import LEVEL_NAME
from da_renato import Atlas

TRACK = ("mp_rail_deck", "mp_ballast")


def packed(seed, *fill):
    """An atlas with the pictures put in by height; more than it holds is an error."""
    rng = np.random.default_rng(seed)
    P = []

    class Tray:
        @staticmethod
        def put(name, im):
            P.append((name, im))
    for f in fill:
        f(Tray, rng)
    A = Atlas(2048)
    for name, im in sorted(P, key=lambda x: -x[1].size[1]):
        A.put(name, im)
    if A.y + A.row > A.S:
        raise ValueError(f"the pictures need {A.y + A.row} px, the atlas has {A.S}")
    return A


def textures(keep, seed, *fill):
    def make():
        A = packed(seed, *fill)
        return sv.files_of(A, np.random.default_rng(seed), keep), A
    return make


def area_of(b, grow=0.0):
    """The outline of a building in level coordinates."""
    return shapely.affinity.affine_transform(b.outline(), [b.F.T[0], b.F.N[0], b.F.T[1], b.F.N[1], *b.F.O]).buffer(grow)


# group: (its classes, its pictures, the larger textures it needs, the height of its origin, how far it looks for old pieces)
GROUPS = {
    "salvatore_basso": (basso.BASSO, (figure.basso,), ("doghe", "cemento", "sasso", "muro"), 281.0, 45.0),
    "salvatore_ponte": (basso.PONTI, (figure.minimo,), ("cemento", "muro"), 305.0, 0.0),
    "salvatore_prato": (basso.ALTO, (figure.minimo,), ("cemento", "muro"), 355.0, 0.0),
    "salvatore_pazzallo": (alto.PAZZALLO, (figure.alto,), ("doghe", "cemento", "muro", "sasso"), 490.0, 45.0),
    "salvatore_vetta": (alto.VETTA, (figure.alto,), ("doghe", "cemento", "muro", "opus", "sasso"), 883.0, 45.0),
    "salvatore_chiesa": (alto.CHIESA, (figure.chiesa,), ("doghe", "muro", "sasso"), 913.0, 45.0),
}
OLD_WALLS = {"salvatore_basso": basso.OLD_WALLS, **alto.OLD_WALLS}


def salvatore_step(root, report=None):
    here = luoghi.places("san_salvatore")
    if not here:
        print("san_salvatore: not in this level, nothing done", flush=True)
        return None
    shapes = os.path.join(root, "levels", LEVEL_NAME, "art", "shapes")
    zone = shapely.unary_union([luoghi.outline(p) for p in here]).buffer(60.0)
    rep = {}
    todo = {}
    for name, spec in GROUPS.items():
        if not os.path.isdir(os.path.join(shapes, name)) and any(zone.contains(area_of(c()).centroid) for c in spec[0]):
            todo[name] = spec
    if not todo:
        print("san_salvatore: the level has the place already, nothing done", flush=True)
        return None
    if "salvatore_ponte" in todo:                                 # the concrete under the track where the steel bridges stand
        U = shapely.unary_union(basso.DECKS)
        rep["deck_out"] = sv.take_out(root, "railway", U, lambda C, mat: shapely.contains_xy(U, C[:, 0], C[:, 1]) & (mat is None or mat in TRACK))
    old = [OLD_WALLS[k] for k in todo if k in OLD_WALLS]
    if old:
        rep["walls_out"] = sv.gg.clear_walls(root, shapely.unary_union(old))
    clear = shapely.unary_union([area_of(c(), 0.6) for spec in todo.values() for c in spec[0]])
    rep["plants_out"] = sv.gg.clear_plants(root, clear)
    for name, (parts, fill, keep, z, near) in todo.items():
        rep[name] = ck.run_step(name, parts, textures(keep, 1890, *fill), root, None, origin_z=z, near=near, mats=sv.materials_of(keep))
    if "salvatore_vetta" in todo:
        rep["antenna"] = alto.antenna(root)
    print(f"san_salvatore: {rep}", flush=True)
    if report:
        json.dump(rep, open(report, "w"), indent=1, default=str)
    return rep


if __name__ == "__main__":
    salvatore_step(sys.argv[1])
