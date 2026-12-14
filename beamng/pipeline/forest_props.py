"""The game's street objects as forest items (v3.2, optimisation 5).

v3.1.2 places about 18,000 of the game's own models one by one as TSStatic: the clutter of street_life.py
(pallets, bins, skips, drums, planters, benches, chairs, tables, letter boxes, hydrants...), the bodies of the
street lamps (lamps.py), the wooden poles of the country roads (poles.py), the benches of props_osm.py and the bus
shelters. Each TSStatic is an object of its own for the game: its own entry in the scene, its own culling and draw
call, and with "Visible Mesh Final" the whole visible mesh as collision (a pallet's slats, a bin's rim). Forest
items of one type are drawn and culled in batches, and collide with the model's own collision mesh, which every one
of these models has (measured in the installed game 0.40.6, 2026-12-14: 10-156 triangles each; a planter's is its
visible mesh). Italy places its street lamps the same way (TSForestItemData "POLE").

This last step before `lod` moves every TSStatic of the MissionGroup/props groups that shows one of the models in
HAS_COLLISION, collides with its visible mesh, has a uniform scale and no name into forest/prop_<model>.forest4.json
(same position, rotation rows and scale; a type prop_<model> in art/forest/managedItemData.json). It keeps:
the models placed without collision (rubbish bags, umbrellas: as forest items they would collide), the lamps
stretched in height (non-uniform scale: a forest item has one scale), anything of the level's own shapes, and the
lights (SpotLights stay where they are). The forest readers that look for plants skip these types (is_prop).
Idempotent: a second run finds no such TSStatic left. Everything else is copied as it is.

A finishing step of build_level.py (FINISH), on the built level; alone: python build_level.py --finish forest_props
"""
import json, os, time
import bng
from config import LEVEL_NAME

PREFIX = "prop_"
# the game's models that have a collision mesh of their own (checked in the installed 0.40.6), lower-case base names
HAS_COLLISION = {
    "italy_clutter_pallet", "italy_light_single", "italy_clutter_metal_bin", "italy_clutter_big_dustbin",
    "italy_clutter_metal_drum", "italy_planter_round_1", "electric_pole_wood_old_01", "italy_clutter_pwood_bench",
    "italy_clutter_dumpster", "italy_planter_square_2", "italy_clutter_plastic_chair_a", "italy_clutter_mailboxstand",
    "italy_clutter_fire_hydrant", "italy_clutter_round_ptable", "clutter_city_bench_wood", "italy_clutter_metal_chair",
    "italy_city_tree_pot_wplant", "italy_clutter_sorting_bin", "italy_clutter_round_mtable", "italy_city_busstop",
    "italy_clutter_convexmirror", "italy_clutter_pwood_table",
}
RADIUS = {"italy_light_single": 0.4, "electric_pole_wood_old_01": 0.3, "italy_city_busstop": 2.5,
          "italy_clutter_dumpster": 1.0}           # m, the item's footprint for the forest brush (default 0.6)
GROUPS = "main/MissionGroup/props/"


def is_prop(name):
    """A forest type or forest file of these street objects (not a plant)."""
    return os.path.basename(name).startswith(PREFIX)


def model_of(shape):
    base = shape.replace("\\", "/").rsplit("/", 1)[-1]
    return (base.rsplit(".", 1)[0] if "." in base else base).lower()


def uniform_scale(o):
    """The object's one scale, or None when it is stretched."""
    s = o.get("scale")
    if s is None:
        return 1.0
    s = [float(v) for v in (s if isinstance(s, (list, tuple)) else [s])]
    return s[0] if max(s) - min(s) < 1e-6 else None


def movable(o, lv):
    if o.get("class") != "TSStatic" or o.get("name") or o.get("collisionType") != "Visible Mesh Final":
        return None
    shape = o.get("shapeName", "")
    if shape.lstrip("/").lower().startswith(lv.lower() + "/"):
        return None
    m = model_of(shape)
    if m not in HAS_COLLISION or uniform_scale(o) is None:
        return None
    return m


def forest_props_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    new, items, shapes = {}, {}, {}
    rep = {"moved": {}, "kept_tsstatic": {}, "groups": {}}
    for name in zi.namelist():
        if not (name.startswith(f"{lv}/{GROUPS}") and name.endswith("items.level.json")):
            continue
        keep, moved = [], 0
        for line in zi.read(name).decode("utf-8").splitlines():
            if not line.strip():
                continue
            o = json.loads(line)
            m = movable(o, lv)
            if m is None:
                keep.append(line)
                if o.get("class") == "TSStatic":
                    k = model_of(o.get("shapeName", ""))
                    rep["kept_tsstatic"][k] = rep["kept_tsstatic"].get(k, 0) + 1
                continue
            t = PREFIX + m
            shapes.setdefault(t, o["shapeName"])
            R = o.get("rotationMatrix", [1, 0, 0, 0, 1, 0, 0, 0, 1])
            items.setdefault(t, []).append(json.dumps(
                {"ctxid": 1, "pos": [round(float(v), 3) for v in o["position"]],
                 "rotationMatrix": [round(float(v), 6) for v in R], "scale": round(uniform_scale(o), 4), "type": t},
                separators=(",", ":")) + "\n")
            moved += 1
        if moved:
            new[name] = ("\n".join(keep) + "\n").encode("utf-8") if keep else b""
            rep["groups"][name[len(lv) + 1 + len(GROUPS):].rsplit("/", 1)[0] or "."] = moved
    if items:
        for t, lines in items.items():
            f = f"{lv}/forest/{t}.forest4.json"
            old = zi.read(f).decode("utf-8") if f in zi.NameToInfo else ""
            if old and not old.endswith("\n"):
                old += "\n"
            new[f] = (old + "".join(lines)).encode("utf-8")
            rep["moved"][t] = len(lines)
        mdn = f"{lv}/art/forest/managedItemData.json"
        managed = json.loads(zi.read(mdn)) if mdn in zi.NameToInfo else {}
        for t, shape in shapes.items():
            old = managed.get(t, {})
            managed[t] = {"name": t, "internalName": t, "class": "TSForestItemData",
                          "persistentId": old.get("persistentId") or bng.pid(), "annotation": "PROP",
                          "radius": RADIUS.get(t[len(PREFIX):], 0.6), "shapeFile": shape}
        new[mdn] = json.dumps(managed, indent=1).encode("utf-8")
        import zipfile
        now = time.localtime()[:6]
        with zi.writer() as zo:
            for i in zi.infolist():
                if i.filename not in new:
                    zo.writestr(i, zi.read(i))
            for nm, data in sorted(new.items()):
                zo.writestr(zipfile.ZipInfo(nm, now), data)
    rep["moved_total"] = sum(rep["moved"].values())
    rep["kept_tsstatic_total"] = sum(rep["kept_tsstatic"].values())
    rep["seconds"] = round(time.time() - t0, 1)
    print("forest props: %d street objects moved from TSStatic to forest items (%d types), %d TSStatic kept in props"
          % (rep["moved_total"], len(rep["moved"]), rep["kept_tsstatic_total"]), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(rep, open(report, "w"), indent=1)
    return rep


if __name__ == "__main__":
    import sys
    forest_props_step(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
