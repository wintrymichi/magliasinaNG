"""Melide by hand (2026-12-25, michi's choice number 1: the causeway with the Swissminiatur and its surroundings), Ticino zone
ti_1_m1: the miniature park (melide_parco, melide_mini), its entrance, the railway maintenance centre and the
houses along the Cantonale (melide_case). Credits: docs/melide_foto.md.

A no-op outside its zone: the place is the one of kind "melide" in dati/luoghi_ticino.json, whose polygons case_auto
leaves alone. A finishing step of build_level.py (FINISH "melide", after "cadenazzo", before case_auto). It lowers the
terrain under the park, so a level that has it is recognised by its record melide.json and left alone.
"""
import glob
import json
import os
import sys

import numpy as np
import shapely

import bng
import case_kit as ck
import luoghi
from config import LEVEL_NAME

DONE = "melide.json"


def footprints():
    """What the hand-made pieces cover, level coordinates: dati/luoghi_ticino.json holds the same."""
    import melide_case as mc
    import melide_parco as mp
    apart = [shapely.simplify(shapely.difference(f, mp.park().fence.buffer(0.5)), 0.05) for f in mc.outlines()]
    return [mp.park().fence, *[q.buffer(0.3, join_style="mitre") for f in apart for q in shapely.get_parts(f) if q.area > 2]]


def forest(root, z):
    """The plants of the level out of the park and the hand-made houses, the park's own trees in."""
    import melide_parco as mp
    from lugano_lago import _replace
    lvl = os.path.join(root, "levels", LEVEL_NAME)
    if not os.path.isdir(os.path.join(lvl, "forest")):
        return 0, 0
    area = shapely.union_all([f.buffer(1.0) for f in footprints()] + [shapely.LineString(mp.HEDGE_N).buffer(1.5)])
    x0, y0, x1, y1 = area.bounds
    rows, gone = {}, 0
    for f in glob.glob(os.path.join(lvl, "forest", "*.forest4.json")):
        L = [l for l in open(f).read().splitlines() if l.strip()]
        P = np.array([json.loads(l)["pos"][:2] for l in L]).reshape(-1, 2)
        k = shapely.contains_xy(area, P[:, 0], P[:, 1]) if len(P) else np.zeros(0, bool)
        t = os.path.basename(f).split(".")[0]
        if k.any() or t in HEIGHTS:
            rows[t] = [[l for l, q in zip(L, k) if not q], bool(k.any())]
            gone += int(k.sum())
    rng = np.random.default_rng(6815)
    md = os.path.join(lvl, "art", "forest", "managedItemData.json")
    have = set(json.load(open(md)))
    kinds = [[t for t in names if t in have] for names in KINDS]
    n = 0
    for x, y, h, k in mp.TREES:
        if not kinds[k]:
            continue
        t = kinds[k][int(rng.integers(len(kinds[k])))]
        r = rows.setdefault(t, [open(os.path.join(lvl, "forest", f"{t}.forest4.json")).read().splitlines()
                                if os.path.exists(os.path.join(lvl, "forest", f"{t}.forest4.json")) else [], True])
        r[1] = True
        r[0].append(json.dumps({"ctxid": 1, "pos": [x, y, round(float(z(x, y)) - 0.1, 3)], "rotationMatrix": bng.rot_local_x_to(rng.uniform(0, 6.28)),
                                "scale": round(h / HEIGHTS[t], 4), "type": t}, separators=(",", ":")))
        n += 1
    for t, (L, changed) in rows.items():
        if changed:
            _replace(os.path.join(lvl, "forest", f"{t}.forest4.json"), "\n".join(L) + "\n" if L else "")
    return n, gone


# the level's own trees that come nearest to planes cut low, and their heights in metres
KINDS = (("tree_beech_small_d",), ("tree_beech_small_d", "tree_oak_sml_a", "tree_oak_sml_b"))
HEIGHTS = {"tree_beech_small_d": 11.71, "tree_oak_sml_a": 8.58, "tree_oak_sml_b": 9.5}


def melide_step(root, report=None):
    if not luoghi.places("melide"):
        print("melide: not in this build, nothing done", flush=True)
        return 0
    lv = f"levels/{LEVEL_NAME}"
    zi = bng.LevelFiles(root)
    if f"{lv}/{DONE}" in zi.NameToInfo:
        print("melide: the level has it already, nothing done", flush=True)
        return 0
    import cadenazzo_kit as k
    import melide_case as mc
    import melide_mini as mm
    import melide_parco as mp
    from cadenazzo_strada import write
    out = lambda n: report and str(report).replace(".json", f"_{n}.json")
    z, n, layer = mp.lower(root, lv)
    print(f"melide: {n} terrain vertices under the park lowered, layer {layer}", flush=True)
    mp.Parco.HEIGHT = staticmethod(z)
    ck.run_step("melide_parco", [mp.Parco], mp.textures, root, out("parco"), 273, near=110, mats=mm.materials)
    ck.run_step("melide_case", [mc.building(*b) for b in mc.BUILDINGS], mc.textures, root, out("case"), 273, mats=k.materials)
    print("melide: %d trees planted, %d plants out of the way" % forest(root, mp.Parco.z), flush=True)
    write(bng.LevelFiles(root), {f"{lv}/{DONE}": json.dumps({"terrain_vertices": n, "layer": layer}).encode("utf-8")})
    return 0


if __name__ == "__main__":
    sys.exit(melide_step(sys.argv[1]))
