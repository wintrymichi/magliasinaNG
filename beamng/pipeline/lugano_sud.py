"""The shopping centres of Grancia by hand (michi 2026-12-25: "puoi modellare manualmente il centro lugano sud e
dintorni?"): Centro Lugano Sud, the round Centro Centro, the furniture and builders' halls to its south, the shops, sheds and
offices along the Cantonale to its north, zone ti_1_m1. Parts: lugano_sud_centro, _tondo, _parco, _nord; shared pieces in
lugano_sud_kit. Outlines and heights from swisstopo's surface model and orthophoto, faces from free street photos.
Credits: docs/lugano_sud_foto.md. Only buildings, their signs, flags and posts: ground, roads and AI stay as they are.

A no-op outside its zone: the place is the one of kind "lugano_sud" in dati/luoghi_ticino.json, whose polygons case_auto
leaves alone. A finishing step of build_level.py (FINISH "lugano_sud", after "cadenazzo", before case_auto); a group that the
level has already is left as it is.
"""
import glob
import json
import os
import sys

import numpy as np
import shapely

import case_kit as ck
import da_renato as dr
import luoghi
from breno import Ground
from config import LEVEL_NAME

ORIGIN_Z = 295


def parts():
    import lugano_sud_centro
    import lugano_sud_nord
    import lugano_sud_parco
    import lugano_sud_tondo
    return {"centro": lugano_sud_centro, "tondo": lugano_sud_tondo, "parco": lugano_sud_parco, "nord": lugano_sud_nord}


NOT_HOUSES = ("Insegne", "Ricarica")            # signs, flags and posts: no footprint in the places file


def footprints():
    """The outlines of the hand-made buildings (level coordinates): dati/luoghi_ticino.json holds the same."""
    return [shapely.Polygon(b[1]).buffer(0.6, join_style="mitre") for m in parts().values() for b in m.BUILDINGS if not b[0].startswith(NOT_HOUSES)]


def ramps():
    """The strips of ground under the driving ramps."""
    import lugano_sud_parco as p
    import lugano_sud_tondo as t
    return [shapely.LineString([q[:2] for q in L]).buffer(3.5, cap_style="flat") for L in (p.SALITA, p.SALITA_P, t.RAMPA)]


CLEARED = ("walls", "fences", "props/delineators")      # old garden walls and posts that run through the new buildings
DECKS = ("roads/surfaces", "roads/markings")            # the bare road decks the build laid where the ramps are now
DECK_MATS = ("mp_road_asphalt", "mp_road_wall", "mp_bridge_parapet", "mp_road_paint", "mp_wear_")
DECK_H = 0.3                                            # m above the terrain from which a road is a deck
TALL = ("tree_", "edge_", "prop_", "cypress", "bush")   # forest files of what stands out of the ground


def _put(path, text):
    """A new file in the place of the old one (the level may be a hard-linked copy)."""
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(path + ".tmp", path)


def clear_ground(root):
    """Trees, tufts, garden walls and road posts inside the buildings and on the ramps, and the old decks there, taken out. Running it again changes
    nothing. Returns (plants and props, wall triangles)."""
    A = shapely.union_all([p.buffer(-0.7) for p in footprints()] + ramps())
    shapely.prepare(A)
    x0, y0, x1, y1 = A.bounds
    lv = os.path.join(root, "levels", LEVEL_NAME)
    plants = tris = 0
    for f in sorted(glob.glob(f"{lv}/forest/*.forest4.json")):
        if not os.path.basename(f).startswith(TALL):
            continue
        L = [ln for ln in open(f, encoding="utf-8").read().splitlines() if ln.strip()]
        P = np.array([json.loads(ln)["pos"] for ln in L]).reshape(-1, 3)
        bad = shapely.contains_xy(A, P[:, 0], P[:, 1])
        if bad.any():
            _put(f, "".join(ln + "\n" for ln, b in zip(L, bad) if not b))
            plants += int(bad.sum())
    g = Ground(root, f"levels/{LEVEL_NAME}")
    D = shapely.union_all(footprints() + [r.buffer(2.0) for r in ramps()])
    shapely.prepare(D)

    def deck(c, mat):
        r = shapely.contains_xy(D, c[:, 0], c[:, 1]) & mat.startswith(DECK_MATS)
        r[r] = [z - float(g(float(x), float(y))) > DECK_H for x, y, z in c[r]]
        return r

    def old(c, mat):
        return shapely.contains_xy(A, c[:, 0], c[:, 1])

    for grp, cut in [(q, old) for q in CLEARED] + [(q, deck) for q in DECKS]:
        items = f"{lv}/main/MissionGroup/{grp}/items.level.json"
        for o in map(json.loads, filter(str.strip, open(items, encoding="utf-8"))) if os.path.exists(items) else ():
            p = os.path.join(root, o.get("shapeName", "").lstrip("/"))
            pos = np.asarray(o.get("position", (0, 0, 0)), float)
            # tiles are 256 m wide at most, their origin within them
            if not p.endswith(".dae") or not os.path.exists(p) or not (x0 - 256 < pos[0] < x1 + 256 and y0 - 256 < pos[1] < y1 + 256):
                continue
            s, n, _ = dr.rewrite_dae(open(p, encoding="utf-8").read(), pos, cut, by_mat=True)
            if n:
                _put(p, s)
                tris += n
    print(f"lugano_sud: {plants} plants and props, {tris} triangles of old walls, posts and decks taken out of the buildings", flush=True)
    return plants, tris


def lugano_sud_step(root, report=None):
    if not luoghi.places("lugano_sud"):
        print("lugano_sud: not in this build, nothing done", flush=True)
        return 0
    import lugano_sud_kit as c
    clear_ground(root)
    c.GROUND[0] = c.ground(root)
    for n, m in parts().items():
        out = report and str(report).replace(".json", f"_{n}.json")
        ck.run_step(f"lugano_sud_{n}", [c.edificio(*b) for b in m.BUILDINGS], m.textures, root, out, ORIGIN_Z, near=260.0, mats=c.materials)
    return 0


if __name__ == "__main__":
    sys.exit(lugano_sud_step(sys.argv[1]))
