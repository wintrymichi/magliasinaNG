"""FINISH step "foroglio" (2026-12-27, michi: "vai falli tutti", number 12 of the second list): Foroglio in Val Bavona, the village of stone
(foroglio_case.py) with its square, lanes and bridge (foroglio_piazza.py), and its waterfall (foroglio_cascata.py). Zone ti_m3_5; nothing
elsewhere, nothing on a level that has it.

First the waterfall (rock, water, ground, plants), then the ground under the new floors (stazioni_sotto.clear), then the shapes of the
village (case_kit.run_step).
"""
import json
import os
import sys

import bng
import case_kit as ck
import foroglio_kit as fk
import luoghi
import shapely
import stazioni_sotto as ss
from config import LEVEL_NAME
from foroglio_case import CASE
from foroglio_piazza import B0, B1, PARTS, Piazza, old_parapets, old_yards
from generoso_kit import clear_plants
from shapely.affinity import translate

GROUP = fk.GROUP


def houses():
    """The walls of the houses, in the frame."""
    return [fk.PAESE.uv(*q.get("wall", q["poly"])) for q in fk.PAESE.data()["case"].values()]


def foroglio_step(root, report=None):
    """The whole place; report: a json file for what was done."""
    if not luoghi.places("foroglio"):
        print("foroglio: not in this level, nothing done", flush=True)
        return None
    lv = f"levels/{LEVEL_NAME}"
    if os.path.isdir(os.path.join(root, lv, "art", "shapes", GROUP)):
        print("foroglio: the level has the place already, nothing done", flush=True)
        return None
    from cadenazzo_strada import write
    from foroglio_cascata import fall_in
    from lavertezzo_kit import clean
    from mogno import furniture
    rep = {"fall": fall_in(root)}
    Piazza.prepare(root, lv, houses())
    walls = shapely.unary_union([shapely.Polygon(p).buffer(0.4) for p in houses()])
    area = translate(shapely.unary_union([Piazza().outline(), walls]), *fk.ORIGIN)
    rep["plants"], rep["furniture"] = clear_plants(root, area), furniture(root, area)
    zi = bng.LevelFiles(root)
    new, rep["old_pieces"] = clean(zi, lv, lambda c, k: old_parapets(c, k) | old_yards(c, houses()), ("roads/surfaces", "roads/sidewalks", "roads/markings", "walls"), tuple((B0 + B1) / 2 + fk.ORIGIN))
    write(zi, new)
    rep["ground"] = ss.clear(root, lv, fk.FRAME, Piazza.decks(), GROUP)
    ck.run_step(GROUP, [*PARTS, *CASE], fk.textures, root, None, origin_z=690.0, near=130.0, mats=fk.materials)
    if report:
        json.dump(rep, open(report, "w"), indent=1, default=str)
    print("foroglio:", rep["plants"], "plants,", rep["furniture"], "old pieces", rep["old_pieces"], flush=True)
    return rep


if __name__ == "__main__":
    foroglio_step(sys.argv[1])
