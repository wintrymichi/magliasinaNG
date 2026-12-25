"""Mendrisio by hand (2026-12-25, michi: "puoi modellare manualmente il kfc di mendrisio?", "anche il foxtown"): the
fried chicken restaurant at the motorway exit (mendrisio_kfc) and the outlet centre with its casino (mendrisio_foxtown,
mendrisio_casino), zone ti_1_m2, from free street photos, the orthophoto and the surface model. Every company name is a
parody (KFG, FoxTawn, Casinò Ammiralio). Credits: docs/mendrisio_foto.md.

A no-op outside its zone: the places are the ones of kind "mendrisio" in dati/luoghi_ticino.json, whose polygons
case_auto leaves alone. A finishing step of build_level.py (FINISH "mendrisio", after "cadenazzo", before case_auto).
"""
import glob
import json
import math
import os
import sys

import bng
import cadenazzo_kit as k
import case_kit as ck
import luoghi
import mendrisio_foxtown as fox
import mendrisio_kfc as kfc
import numpy as np
import shapely
from config import LEVEL_NAME
from lugano_lago import _replace, carriageways

# the game's own plants and rocks, all of them in the level already: model -> (metres at scale 1, how measured)
ALTEZZA = {"fanpalm_short": 10.61, "cypress_hedge_3m": 1.69, "holm_oak": 11.93, "fluffy_bush": 1.9, "generibush": 1.9, "cypress_tree": 5.0}
SGOMBRO = ("tree_", "holm", "cypress", "fluffy", "generibush", "fanpalm", "italy_palm", "edge_", "skin_", "prop_italy_planter", "prop_italy_clutter")


def footprints():
    """{name: outline in level coordinates}: dati/luoghi_ticino.json holds the same."""
    def level(b, g):
        F = b.F
        return shapely.transform(g, lambda p: F.W(p[:, 0], p[:, 1], 0.0)[:, :2])
    return {"kfc": level(kfc.Kfc, kfc.outline()), "foxtown": level(fox.Foxtown, fox.outline())}


def piante():
    """[(model, u, v, height m or scale of a rock, turn or None)] in the frame of the FoxTown."""
    rng = np.random.default_rng(6850)
    out = []
    for u, v, h in ((43.2, -4.0, 7.2), (44.6, -5.4, 5.6), (42.4, -6.0, 5.0), (56.9, -4.0, 7.4), (55.6, -5.4, 5.4), (57.8, -6.0, 5.2), (-10.8, 13.0, 4.2), (-5.4, 13.0, 4.8), (-12.6, 18.6, 4.0)):
        out.append(("fanpalm_short", u, v, h, None))
    for a, b in ((2.5, 40.5), (60.5, 105.0)):                          # the garden under the salmon wall
        for u in np.arange(a, b, 2.1):
            out.append((("fluffy_bush", "generibush")[int(rng.integers(0, 2))], u + rng.uniform(-0.4, 0.4), -3.0 + rng.uniform(-0.5, 0.4), rng.uniform(1.7, 3.0), None))
    for u in (45.6, 47.4, 52.7, 54.5):
        out.append(("fluffy_bush", u, -2.7, 2.6, None))
    for u, h in ((9.0, 8.5), (20.5, 7.0), (30.5, 8.0), (66.0, 7.0), (79.0, 8.0), (92.0, 7.5)):
        out.append(("holm_oak", u, -5.4, h, None))
    for v in np.arange(63.5, 113.0, 2.6):                              # the tall hedge along the casino's west wall
        out.append(("cypress_hedge_3m", -37.0, v, 2.9, math.pi / 2))
    for u in np.arange(-34.0, -25.5, 2.6):
        out.append(("cypress_hedge_3m", u, 118.4, 1.2, 0.0))
    for u in (-24.4, -23.4, -6.8, -5.8):
        out.append(("cypress_tree", u, 118.6, 2.4, None))
    for _ in range(34):                                                # the boulders of the waterfall
        a = rng.uniform(-1, 1)
        u, v = 50.05 + a * 5.4, -3.2 - rng.uniform(0, 2.4)
        if abs(u - 50.05) < 1.9:                                       # not in the water
            u += math.copysign(1.9, a)
        out.append((f"italy_rockface_boulder_{int(rng.integers(2, 5))}", u, v, rng.uniform(0.42, 0.85), None))
    return out


def plant(root):
    """The plants and rocks into the forest files, the old ones out of the new walls. Returns (planted, removed)."""
    lvl = os.path.join(root, "levels", LEVEL_NAME)
    F, z = fox.FRAME, fox.GROUND[0]
    rng = np.random.default_rng(1995)
    inside = shapely.unary_union(list(footprints().values()))
    garden = shapely.transform(shapely.box(1.0, -7.5, 107.0, 0.0), lambda p: F.W(p[:, 0], p[:, 1], 0.0)[:, :2])
    rows, gone, n = {}, 0, 0
    for f in glob.glob(os.path.join(lvl, "forest", "*.forest4.json")):
        t = os.path.basename(f).split(".")[0]
        L = [ln for ln in open(f, encoding="utf-8").read().splitlines() if ln.strip()]
        area = inside.union(garden) if t.startswith(("tree_", "holm", "cypress", "fluffy", "generibush")) else inside
        if t.startswith(SGOMBRO) and L:
            P = np.array([json.loads(ln)["pos"][:2] for ln in L])
            hit = shapely.contains_xy(area, P[:, 0], P[:, 1])
            gone += int(hit.sum())
            rows[t] = [[ln for ln, h in zip(L, hit) if not h], bool(hit.any())]
        else:
            rows[t] = [L, False]
    zone = shapely.unary_union(list(footprints().values())).buffer(40)
    roads = shapely.unary_union([r for r in carriageways(root) if r.intersects(zone)] or [shapely.Point(0, 0)])
    a0 = math.atan2(F.T[1], F.T[0])
    for t, u, v, h, turn in piante():
        p = F.W(u, v, 0.0)[:2]
        if t not in rows or roads.contains(shapely.Point(*p)):
            continue
        a = rng.uniform(0, 2 * math.pi) if turn is None else a0 + turn
        rock = t.startswith("italy_rock")
        s = h * rng.uniform(0.95, 1.05) / ALTEZZA.get(t, 1.0)
        zz = z(u, v) + (fox.monte(u, v) if rock else -0.1)
        rows[t][0].append(json.dumps({"ctxid": 1, "pos": [round(float(p[0]), 3), round(float(p[1]), 3), round(zz, 3)],
                                      "rotationMatrix": bng.rot_local_x_to(a), "scale": round(s, 4), "type": t}, separators=(",", ":")))
        rows[t][1] = True
        n += 1
    for t, (L, changed) in rows.items():
        if changed:
            _replace(os.path.join(lvl, "forest", f"{t}.forest4.json"), "\n".join(L) + "\n" if L else "")
    return n, gone


def mendrisio_step(root, report=None):
    if not luoghi.places("mendrisio"):
        print("mendrisio: not in this build, nothing done", flush=True)
        return 0
    if f"levels/{LEVEL_NAME}/art/shapes/mendrisio_foxtown/mendrisio_foxtown.dae" in bng.LevelFiles(root).NameToInfo:
        print("mendrisio: the level has it already, nothing done", flush=True)
        return 0
    g = ck.Ground(root, f"levels/{LEVEL_NAME}")
    for m in (kfc, fox):
        m.GROUND[0] = lambda u, v, F=m.FRAME: float(g(*F.W(u, v, 0.0)[:2]))
    out = lambda n: report and str(report).replace(".json", f"_{n}.json")
    ck.run_step("mendrisio_kfc", [kfc.Kfc], kfc.textures, root, out("kfc"), 317, mats=k.materials)
    ck.run_step("mendrisio_foxtown", [fox.Foxtown], fox.textures, root, out("foxtown"), 312, near=170.0, mats=k.materials)
    n, gone = plant(root)
    print(f"mendrisio: {n} plants and rocks set, {gone} old ones out of the walls", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(mendrisio_step(sys.argv[1]))
