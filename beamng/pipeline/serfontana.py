"""The shopping centre Serfontana at Morbio Inferiore by hand (michi 2026-12-27, number 4 of the list of 15 places): the red hall
behind its net of climbing plants, the red tower, its car park on the roof and the bridge up to it, the multi-storey car park across Viale Serfontana with
its two spirals, the big car park below with its footbridges and the old filling station. Zone ti_1_m2. Everything a car can
enter there can be driven here: the bridge and the roof, every storey and both spirals, the upper delivery deck.
Parts: serfontana_centro, serfontana_silo, serfontana_piazzale; shared pieces in serfontana_kit. Outlines and heights from
swisstopo's surface model and orthophoto, faces from photographs (docs/serfontana_foto.md).

The roads and the AI stay as they are; the ground is opened only inside the multi-storey car park, whose lower storeys lie in
the slope. A no-op outside its zone: the places are those of kind "serfontana" in dati/luoghi_ticino.json, whose polygons case_auto and
catene leave alone. A finishing step of build_level.py (FINISH "serfontana", after "aree_a2", before case_auto); a group that the level has
already is left as it is.
"""
import json
import os
import sys

import bellinzona_kit as bk
import case_kit as ck
import lugano_sud_kit as c
import luoghi
import mendrisio_case as mc
import numpy as np
import serfontana_kit as sf
import shapely
from breno import Ground
from config import LEVEL_NAME

ORIGIN_Z = 256


def parts():
    import serfontana_centro
    import serfontana_piazzale
    import serfontana_silo
    return {"centro": serfontana_centro, "silo": serfontana_silo, "piazzale": serfontana_piazzale}


def livello(P, F=sf.PIANTA):
    """An outline of a frame as a polygon of the level."""
    return shapely.Polygon([tuple(F.W(u, v, 0.0)[:2]) for u, v in P])


def footprints():
    """The outlines of the hand-made buildings (level coordinates): dati/luoghi_ticino.json holds the same."""
    return [livello(b[1], b[5] if len(b) > 5 else sf.PIANTA).buffer(0.4, join_style="mitre")
            for m in parts().values() for b in m.BUILDINGS if b[0] not in m.PLAIN]


def ramp():
    """The strip of ground under the bridge to the roof."""
    import serfontana_centro as s
    return livello(list(shapely.LineString([p[:2] for p in s.RAMPA]).buffer(s.RAMPA_W / 2, cap_style="flat").exterior.coords)[:-1])


def bridges():
    """The strips of ground under the footbridges of the car park."""
    import serfontana_piazzale as s
    return shapely.union_all([livello(list(s.pianta_ponte(i, 0.6).exterior.coords)[:-1]) for i in range(len(s.PONTI))])


def lane():
    """The new piece of lane in the west of the car park."""
    import serfontana_piazzale as s
    return livello(list(s.pianta_raccordo(0.3).exterior.coords)[:-1])


CLEARED = ("walls", "fences", "props/delineators")      # old garden walls and posts that run through the new buildings
DECKS = ("roads/surfaces", "roads/markings")            # the bare road deck the build laid where the bridge is now
DECK_MATS = ("mp_road_asphalt", "mp_road_wall", "mp_bridge_parapet", "mp_road_paint", "mp_wear_")
BRIDGE_MATS = ("mp_path_paved", "mp_road_wall", "mp_bridge_parapet")      # the old footbridges, solid walls up to their decks
DECK_H = 0.2                                            # m above the terrain from which a road is a deck


def clear_ground(root):
    """The plants, garden walls and posts inside the new buildings and under the bridge, and the old bridge, go. Running it again
    changes nothing. -> triangles taken out"""
    area = shapely.union_all([p.buffer(-0.1) for p in footprints()] + [ramp(), bridges(), lane()])
    bk.clear_plants(root, [area.buffer(0.4)])
    mc.take_props(root, area.buffer(6.0), ("cartelloni", "shopfronts", "photo_details", "street_life"))
    g = Ground(root, f"levels/{LEVEL_NAME}")
    D = ramp().buffer(3.0)
    B = bridges()
    shapely.prepare(D)
    shapely.prepare(B)
    shapely.prepare(area)

    def deck(p, mat):
        r = shapely.contains_xy(D, p[:, 0], p[:, 1]) & mat.startswith(DECK_MATS)
        r[r] = [z - float(g(float(x), float(y))) > DECK_H for x, y, z in p[r]]
        return r | shapely.contains_xy(B, p[:, 0], p[:, 1]) & mat.startswith(BRIDGE_MATS)

    def old(p, mat):
        return shapely.contains_xy(area, p[:, 0], p[:, 1])

    lv, n = os.path.join(root, "levels", LEVEL_NAME), 0
    x0, y0, x1, y1 = area.union(D).union(B).bounds
    for grp, cut in [(q, old) for q in CLEARED] + [(q, deck) for q in DECKS]:
        items = f"{lv}/main/MissionGroup/{grp}/items.level.json"
        for o in map(json.loads, filter(str.strip, open(items, encoding="utf-8"))) if os.path.exists(items) else ():
            p, pos = os.path.join(root, o.get("shapeName", "").lstrip("/")), np.asarray(o.get("position", (0, 0, 0)), float)
            if not p.endswith(".dae") or not os.path.exists(p) or pos.any() and not (x0 - 700 < pos[0] < x1 + 700 and y0 - 700 < pos[1] < y1 + 700):
                continue
            s, k, _ = ck.dr.rewrite_dae(open(p, encoding="utf-8").read(), pos, cut, by_mat=True)
            if k:
                bk._replace(p, s)
                n += k
    print(f"serfontana: {n} triangles of old walls, posts and of the old bridge taken out", flush=True)
    return n


def serfontana_step(root, report=None):
    if not luoghi.places("serfontana"):
        print("serfontana: not in this build, nothing done", flush=True)
        return 0
    todo = {n: m for n, m in parts().items() if not bk.has(root, f"serfontana_{n}")}
    if not todo:
        print("serfontana: the level has it already, nothing done", flush=True)
        return 0
    clear_ground(root)
    sf.ROOT[0] = root
    c.AREA, area = sf.AREA, c.AREA
    try:
        sf.GROUND[0] = c.ground(root)
    finally:
        c.AREA = area
    for n, m in todo.items():
        out = report and str(report).replace(".json", f"_{n}.json")
        ck.run_step(f"serfontana_{n}", [sf.edificio(*b[:5], F=b[5] if len(b) > 5 else sf.PIANTA) for b in m.BUILDINGS], m.textures, root, out, ORIGIN_Z, near=260.0,
                    mats=sf.materials)
        if hasattr(m, "after"):
            m.after(root, f"serfontana_{n}")
    return 0


if __name__ == "__main__":
    sys.exit(serfontana_step(sys.argv[1]))
