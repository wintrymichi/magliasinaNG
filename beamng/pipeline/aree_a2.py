"""The service areas of the A2 by hand (michi 2026-12-27: number 2 of the list, "vai falli tutti"): Bellinzona Sud with its hotel
(zone ti_1_2), its twin Bellinzona Nord (ti_1_3), Coldrerio on both sides of the motorway (ti_1_m2). Filling stations with
islands of the game's own pumps that really refuel, shops, restaurants, canopies, price pillars, chargers, flags. Parts:
aree_a2_bellinzona, aree_a2_coldrerio; shared pieces in aree_a2_kit. Outlines and heights from swisstopo's surface model and
orthophoto, faces from free street photos (docs/aree_a2_foto.md). The ground, the roads and the AI stay as they are.

A no-op outside its zones: the places are those of kind "aree_a2" in dati/luoghi_ticino.json, whose polygons case_auto and catene
leave alone. A finishing step of build_level.py (FINISH "aree_a2", after "lugano_sud", before case_auto); an area that the level
has already is left as it is.
"""
import glob
import json
import os
import sys

import aree_a2_kit as a
import bellinzona_kit as bk
import benzinai as bz
import bng
import cadenazzo_kit as k
import case_kit as ck
import luoghi
import mendrisio_case as mc
import numpy as np
import shapely
from config import LEVEL_NAME
from lugano_sud import _put

PLAIN = ("Insegne",)              # signs, flags, chargers: no footprint in the places file
OLD = ("fuel", "benzinai_auto")   # the stations the build put here by itself: objects of MissionGroup/props
CLEARED = ("walls", "props/delineators", "roads/fences")
PLANTS = {                        # the game's own plants and tables: (kind of the forest, size, [(x, y)])
    "ovest": (("fanpalm_short", 1.0, ((9068.6, -15571.2), (9082.2, -15568.6), (9081.4, -15554.2))),
              ("fluffy_bush", 0.6, ((9071.0, -15571.6), (9074.6, -15576.4), (9080.2, -15560.6)))),
    "est": (("fanpalm_short", 0.9, ((9298.2, -15579.6), (9302.2, -15581.4), (9311.8, -15576.8))),
            ("fluffy_bush", 0.6, ((9301.0, -15574.0), (9305.4, -15572.8), (9309.2, -15571.6)))),
    "sud": (("fluffy_bush", 0.7, ((9844.6, 21369.0), (9847.6, 21373.2), (9843.6, 21364.4))),
            ("prop_italy_clutter_round_ptable", 1.0, tuple(a.Pianta((9913.3, 21408.9), (9875.6, 21342.0))(u, 23.2 + 1.8 * (i % 2)) for i, u in enumerate((11.5, 14.5, 17.5, 20.5, 23.5, 26.5, 29.5, 32.5))))),
    "nord": (("fluffy_bush", 0.7, ((11704.6, 24436.0), (11707.0, 24431.6), (11701.4, 24421.8))),),
}


def areas():
    """{name: (buildings, textures, height of the origin, area for the ground, title of its filling station)}"""
    import aree_a2_bellinzona as b
    import aree_a2_coldrerio as c
    return {
        "sud": (b.SUD_B, b.textures, 226, (9760.0, 21240.0, 10030.0, 21600.0), "Shall Bellinzona Sud"),
        "nord": (b.NORD_B, b.textures, 237, (11650.0, 24320.0, 11850.0, 24560.0), "Shall Bellinzona Nord"),
        "ovest": (c.OVEST_B, c.textures, 311, (8980.0, -15640.0, 9160.0, -15430.0), "PB Coldrerio Ovest"),
        "est": (c.EST_B, c.textures, 313, (9220.0, -15710.0, 9410.0, -15500.0), "Ene Coldrerio Est"),
    }


def outlines(name):
    """The footprints of an area's buildings and canopies (level coordinates): dati/luoghi_ticino.json holds the same."""
    return [shapely.Polygon(b[1]).buffer(0.4, join_style="mitre") for b in areas()[name][0] if b[0] not in PLAIN]


def clear_stations(root, area):
    """The filling stations the build made here by itself go: shapes, pump objects, refuel points, their lines in the two lists of
    the game. Running it again changes nothing. -> objects taken out"""
    lv = os.path.join(root, "levels", LEVEL_NAME)
    names, n = set(), 0
    for g in OLD:
        f = f"{lv}/main/MissionGroup/props/{g}/items.level.json"
        if not os.path.exists(f):
            continue
        keep = []
        for ln in filter(str.strip, open(f, encoding="utf-8").read().splitlines()):
            o = json.loads(ln)
            p = o.get("position")
            if p and shapely.contains_xy(area, p[0], p[1]):
                names.add(o.get("name"))
                n += 1
            else:
                keep.append(ln + "\n")
        if n:
            _put(f, "".join(keep))
    names.discard(None)
    if names:
        f = f"{lv}/facilities/facilities.facilities.json"
        d = json.load(open(f, encoding="utf-8"))
        d["gasStations"] = [s for s in d.get("gasStations", []) if not any(set(q) & names for q in s.get("pumps", []))]
        _put(f, json.dumps(d, indent=1))
        f = f"{lv}/facilities.sites.json"
        d = json.load(open(f, encoding="utf-8"))
        d["zones"] = [q for q in d.get("zones", []) if not any(e.startswith(q["name"] + "_pump") for e in names)]
        _put(f, json.dumps(d, indent=1))
    print(f"aree_a2: {n} objects of the old filling stations taken out", flush=True)
    return n


def clear_walls(root, area):
    """Garden walls, fences and road posts of the level inside the new buildings and under the canopies. -> triangles"""
    lv, n = os.path.join(root, "levels", LEVEL_NAME), 0
    x0, y0, x1, y1 = area.bounds
    shapely.prepare(area)
    for g in CLEARED:
        f = f"{lv}/main/MissionGroup/{g}/items.level.json"
        for o in map(json.loads, filter(str.strip, open(f, encoding="utf-8"))) if os.path.exists(f) else ():
            p, pos = os.path.join(root, o.get("shapeName", "").lstrip("/")), np.asarray(o.get("position", (0, 0, 0)), float)
            if not p.endswith(".dae") or not os.path.exists(p) or not (x0 - 260 < pos[0] < x1 + 260 and y0 - 260 < pos[1] < y1 + 260):
                continue
            s, q, _ = ck.dr.rewrite_dae(open(p, encoding="utf-8").read(), pos, lambda C, mat: shapely.contains_xy(area, C[:, 0], C[:, 1]), by_mat=True)
            if q:
                _put(p, s)
                n += q
    print(f"aree_a2: {n} triangles of walls and posts taken out", flush=True)
    return n


def pumps(root, group, title):
    """The game's pump pieces and the refuel points of the islands drawn just now (aree_a2_kit.KIT) into the group's objects."""
    zi, lv = bng.LevelFiles(root), f"levels/{LEVEL_NAME}"
    items = [dict(o, __parent=group) for _, L, _ in a.KIT for o in L]
    points = [p for _, _, L in a.KIT for p in L]
    zone = shapely.MultiPoint([p[0] for p in points]).convex_hull.buffer(8.0, quad_segs=2).simplify(0.5)
    new = {}
    objs, _ = bz.refuel(zi, lv, [(group, title, points, list(zone.exterior.coords)[:-1])], new)
    f = f"{lv}/main/MissionGroup/props/{group}/items.level.json"
    text = zi.read(f).decode("utf-8")
    new[f] = (text + "".join(json.dumps(dict(o, __parent=group), separators=(",", ":")) + "\n" for o in items + objs)).encode("utf-8")
    with zi.writer() as zo:
        for inf in zi.infolist():
            if inf.filename in new:
                zo.writestr(inf, new.pop(inf.filename))
            else:
                zo.keep(inf)
        for name, data in new.items():
            zo.writestr(name, data)
    print(f"{group}: {len(items)} pieces of the game's pumps, {len(points)} places to refuel", flush=True)


def aree_a2_step(root, report=None):
    here = {p["name"].split("_")[2] for p in luoghi.places("aree_a2")}
    if not here:
        print("aree_a2: not in this build, nothing done", flush=True)
        return 0
    for name, (blds, textures, oz, box, title) in areas().items():
        group = f"aree_a2_{name}"
        if name not in here:
            continue
        if bk.has(root, group):
            print(f"{group}: the level has the area already, nothing done", flush=True)
            continue
        area = shapely.unary_union(outlines(name))
        clear_stations(root, shapely.unary_union([area.buffer(6.0), shapely.box(*box).buffer(-45.0)]))
        clear_walls(root, area.buffer(0.6))
        bk.clear_plants(root, [area.buffer(0.3)])
        mc.take_props(root, area.buffer(1.0), ("cartelloni", "shopfronts", "photo_details"))
        a.c.GROUND[0] = k.ground(root, (0.0, 0.0), box)
        a.KIT.clear()
        out = report and str(report).replace(".json", f"_{name}.json")
        ck.run_step(group, [a.c.edificio(*b, 0.3, 1.5) for b in blds], textures, root, out, oz, near=260.0, mats=a.materials)
        pumps(root, group, title)
        have = {os.path.basename(f).split(".")[0] for f in glob.glob(f"{root}/levels/{LEVEL_NAME}/forest/*.forest4.json")}
        for kind, size, spots in PLANTS[name]:
            if kind in have:
                bk.plant(root, [(*p, 0.12 if "table" in kind else 0.0) for p in spots], kind, size)
    return 0


if __name__ == "__main__":
    sys.exit(aree_a2_step(sys.argv[1]))
