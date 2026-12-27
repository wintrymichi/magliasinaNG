"""Alpe Foppa on Monte Tamaro by hand (2026-12-27, michi: "vai falli tutti", number 9 of the second list), FINISH step
"foppa": Mario Botta's church of Santa Maria degli Angeli with its walkway and square (foppa_chiesa.py), the hall of the gondola
and the restaurant with its terrace (foppa_case.py). Zone ti_0_1; nothing on a level without the place or that has it.

The ropes of the step "tamaro_linea" end inside the hall: it is built round them. On a finished zone:
python swap_buildings.py ROOT --steps foppa
"""
import json
import os
import sys

import case_kit as ck
import foppa_case as case
import foppa_chiesa as chiesa
import foppa_figure as figure
import foppa_kit as fk
import luoghi
import numpy as np
import shapely
import stazioni_sotto as sotto
from config import LEVEL_NAME
from san_salvatore import area_of, packed

# group: (its classes, its pictures, stone textures or sheet, the height of its origin)
GROUPS = {
    "foppa_chiesa": (chiesa.CHIESA, (figure.minimo,), True, 1524.0),
    "foppa_case": (case.CASE, (figure.case,), False, 1524.0),
}


def textures(stone, seed, *fill):
    def make():
        A = packed(seed, *fill)
        return fk.files_of(A, np.random.default_rng(seed), stone), A
    return make


def foppa_step(root, report=None):
    if not luoghi.places("foppa"):
        print("foppa: not in this level, nothing done", flush=True)
        return None
    shapes = os.path.join(root, "levels", LEVEL_NAME, "art", "shapes")
    todo = {k: v for k, v in GROUPS.items() if v[0] and not os.path.isdir(os.path.join(shapes, k))}
    if not todo:
        print("foppa: the level has the place already, nothing done", flush=True)
        return None
    clear = shapely.unary_union([area_of(c(), 0.4) for spec in todo.values() for c in spec[0]])
    rep = {"walls_out": fk.gg.clear_walls(root, clear), "plants_out": fk.gg.clear_plants(root, clear)}
    for name, (parts, fill, stone, z) in todo.items():
        rep[name] = ck.run_step(name, parts, textures(stone, 1996, *fill), root, None, origin_z=z, near=60.0, mats=fk.materials_of(stone))
    for c in [c for spec in todo.values() for c in spec[0]]:               # the level's paving and ground under the new floors
        for key, sunk in (("FLOORS", False), ("SUNK", True)):
            decks = [sotto.Deck(p, z) for p, z in getattr(c, key)]
            if decks:
                rep[f"{c.__name__}_{key.lower()}"] = sotto.clear(root, f"levels/{LEVEL_NAME}", c.F, decks, c.__name__, terrain=sunk)
    print(f"foppa: {rep}", flush=True)
    if report:
        json.dump(rep, open(report, "w"), indent=1, default=str)
    return rep


if __name__ == "__main__":
    foppa_step(sys.argv[1])
