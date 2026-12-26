"""The campus of Trevano by hand (2026-12-25, michi: "puoi modellare manualmente il cpt di trevano e dintorni?"), zone
ti_1_0, Canobbio and Porza: the professional school with its gyms, the forecourt and the bus stop (trevano_cpt), the former
Centro studi with the pavilion on the main road (trevano_centro), the lower secondary school (trevano_scuola). Outlines
from OpenStreetMap, heights from the survey of swisstopo, facades read off photos (docs/trevano_foto.md).

A no-op outside its zone: the place is the one of kind "trevano" in dati/luoghi_ticino.json, whose polygons case_auto leaves
alone. A finishing step of build_level.py (FINISH "trevano", after "cadenazzo", before case_auto).
"""
import glob
import json
import os
import sys

import bng
import case_kit as ck
import luoghi
import numpy as np
import shapely
from config import LEVEL_NAME

TREES = ("tree_", "holm", "cypress_tree", "far_")


def parts():
    import trevano_centro
    import trevano_cpt
    import trevano_scuola
    return {"cpt": trevano_cpt, "centro": trevano_centro, "scuola": trevano_scuola}


def footprints():
    """The outlines of the hand-made buildings in level coordinates: dati/luoghi_ticino.json holds the same."""
    import trevano_kit
    return [trevano_kit.level_plan(b).buffer(0.6, join_style="mitre") for m in parts().values() for b in m.BUILDINGS]


def paved():
    """The setts of the forecourt, level coordinates: no grass of the verges on them."""
    import trevano_cpt as c
    g = shapely.Polygon(c.PAVED).buffer(0).difference(shapely.Polygon(c.LAWN)).union(c.PARK_SIDE)
    return shapely.transform(g, lambda q: c.F.W(q[:, 0], q[:, 1], 0)[:, :2])


def clear_forest(root, houses, floor, name="trevano"):
    """Out of the forest what stands inside the new buildings or on the setts. Returns how many."""
    from lugano_lago import _replace
    inside = shapely.union_all(houses)
    for_trees, for_plants = inside.buffer(1.0).union(floor), inside.union(floor.buffer(0.3))
    n = 0
    for f in glob.glob(os.path.join(root, "levels", LEVEL_NAME, "forest", "*.forest4.json")):
        with open(f, encoding="utf-8") as q:
            L = [ln for ln in q.read().splitlines() if ln.strip()]
        P = np.array([json.loads(ln)["pos"][:2] for ln in L]).reshape(-1, 2)
        kill = shapely.contains_xy(for_trees if os.path.basename(f).startswith(TREES) else for_plants, P[:, 0], P[:, 1])
        if kill.any():
            _replace(f, "".join(ln + "\n" for ln, k in zip(L, kill, strict=True) if not k))
            n += int(kill.sum())
    print(f"{name}: {n} trees and plants in the new buildings taken away", flush=True)
    return n


def trevano_step(root, report=None):
    if not luoghi.places("trevano"):
        print("trevano: not in this build, nothing done", flush=True)
        return 0
    if any(f"levels/{LEVEL_NAME}/art/shapes/trevano_cpt/trevano_cpt.{e}" in bng.LevelFiles(root).NameToInfo for e in ("dae", "cdae")):
        print("trevano: the level has it already, nothing done", flush=True)
        return 0
    import cadenazzo_kit
    import trevano_kit
    z = cadenazzo_kit.ground(root, trevano_kit.ORIGIN, (0, -100, 320, 640))
    trevano_kit.GROUND[0] = lambda x, y: z(x - trevano_kit.ORIGIN[0], y - trevano_kit.ORIGIN[1])
    clear_forest(root, footprints(), paved())
    for n, m in parts().items():
        ck.run_step(f"trevano_{n}", m.BUILDINGS + m.GROUND_PARTS, m.textures, root, report and str(report).replace(".json", f"_{n}.json"), 344, mats=trevano_kit.materials)
    return 0


if __name__ == "__main__":
    sys.exit(trevano_step(sys.argv[1]))
