"""Scene objects -> JSON files the Unreal editor script places: shapes, forest, AI roads, lights, water, spawns.

Every position is already in Unreal centimetres and every rotation an Unreal quaternion (coords.py), so the editor
script does no maths of its own.
"""
import json
import os

import numpy as np

from . import coords, gltf, shapes


class Box:
    """An axis-aligned box in level metres (x0, y0, x1, y1); None = everything."""

    def __init__(self, b):
        self.b = None if b is None else tuple(float(v) for v in b)

    def hits(self, lo, hi):
        if self.b is None:
            return True
        return not (hi[0] < self.b[0] or lo[0] > self.b[2] or hi[1] < self.b[1] or lo[1] > self.b[3])

    def has(self, p):
        return self.b is None or (self.b[0] <= p[0] <= self.b[2] and self.b[1] <= p[1] <= self.b[3])

    def near(self, p, r):
        return self.b is None or (self.b[0] - r <= p[0] <= self.b[2] + r and self.b[1] - r <= p[1] <= self.b[3] + r)


def world_bounds(lo, hi, pos, rows, scale):
    """AABB in the level of a shape-space box placed with position/rotationMatrix/scale."""
    R = np.eye(3) if rows is None else coords.rotation_rows_to_matrix(rows)
    s = np.ones(3) if scale is None else (np.full(3, float(scale)) if np.isscalar(scale) else np.asarray(scale, float))
    c = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]) * s
    w = c @ R.T + np.asarray(pos, float)
    return w.min(0), w.max(0)


def mesh_key(level, path):
    """meshes/<path in the level without extension>.glb for a shape file of the level."""
    rel = os.path.relpath(path, level.dir).replace("\\", "/")
    return "meshes/" + os.path.splitext(rel)[0].removeprefix("art/shapes/") + ".glb"


class MeshCache:
    """Converts each shape file once; remembers bounds, materials and triangle counts."""

    def __init__(self, level, out_dir, write=True, log=print):
        self.level, self.out, self.write, self.log = level, out_dir, write, log
        self.info = {}

    def get(self, path):
        if path in self.info:
            return self.info[path]
        try:
            sh = shapes.read_shapes(self.level.pieces.get(path) or [path])
        except Exception as e:                                   # noqa: BLE001 - reported, export goes on
            self.log(f"  cannot read {path}: {e}")
            self.info[path] = None
            return None
        b = shapes.bounds(sh)
        if b is None:
            self.info[path] = None
            return None
        key = mesh_key(self.level, path)
        self.info[path] = {"glb": key, "lo": b[0].tolist(), "hi": b[1].tolist(),
                           "materials": sorted(sh), "triangles": int(sum(len(p.T) for p in sh.values())),
                           "vertex_colours": any(p.C is not None for p in sh.values()), "_shape": sh, "written": False}
        return self.info[path]

    def emit(self, path):
        e = self.get(path)
        if e is None or e["written"]:
            return e
        dst = os.path.join(self.out, e["glb"])
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if self.write:
            gltf.write_glb(dst, e["_shape"], name=os.path.splitext(os.path.basename(path))[0])
        e["written"] = True
        e["_shape"] = None                                      # free the arrays
        return e


def export_statics(level, out_dir, box, cache, log=print):
    """TSStatic -> statics.json: [{shape, glb|game, group, collision, materials, instances:[transform]}]."""
    groups, game = {}, {}
    n_in = 0
    for o in level.of_class("TSStatic"):
        pos = o.get("position", [0, 0, 0])
        if not box.near(pos, 800):
            continue
        path = level.shape_file(o["shapeName"])
        if path is None:
            if box.has(pos):
                game[o["shapeName"]] = game.get(o["shapeName"], 0) + 1
                g = groups.setdefault(("game", o["shapeName"], o["__group"]), [])
                g.append(coords.transform_ue(pos, o.get("rotationMatrix"), o.get("scale")))
            continue
        info = cache.get(path)
        if info is None:
            continue
        lo, hi = world_bounds(info["lo"], info["hi"], pos, o.get("rotationMatrix"), o.get("scale"))
        if not box.hits(lo, hi):
            continue
        cache.emit(path)
        n_in += 1
        coll = o.get("collisionType", "Visible Mesh Final") not in ("None", "")
        groups.setdefault((path, o["shapeName"], o["__group"], coll), []).append(
            coords.transform_ue(pos, o.get("rotationMatrix"), o.get("scale")))
    out = []
    for k, inst in groups.items():
        if k[0] == "game":
            out.append({"shape": k[1], "game_asset": True, "group": k[2], "instances": inst})
        else:
            info = cache.info[k[0]]
            out.append({"shape": k[1], "glb": info["glb"], "group": k[2], "collision": k[3],
                        "materials": info["materials"], "triangles": info["triangles"],
                        "vertex_colours": info["vertex_colours"], "instances": inst})
    json.dump(out, open(os.path.join(out_dir, "statics.json"), "w"), indent=0)
    log(f"statics: {n_in} placed shapes of the level, {sum(game.values())} game shapes ({len(game)} kinds)")
    return game


def export_forest(level, out_dir, box, cache, log=print):
    """forest/*.forest4.json -> forest.json: per type its shape and instances [x, y, z, qx, qy, qz, qw, scale]."""
    items = level.forest_items()
    types = {}
    for f in level.forest_files():
        with open(f, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                o = json.loads(line)
                p = o["pos"]
                if not box.has(p):
                    continue
                t = types.setdefault(o["type"], [])
                tr = coords.transform_ue(p, o.get("rotationMatrix"), o.get("scale", 1.0))
                t.append(tr["loc"] + tr["quat"] + [tr["scale"][0]])
    out, game = [], {}
    for t, inst in sorted(types.items()):
        item = items.get(t, {})
        shape = item.get("shapeFile", "")
        path = level.shape_file(shape)
        e = {"type": t, "shape": shape, "radius": item.get("radius"), "annotation": item.get("annotation"),
             "count": len(inst), "instances": inst}
        if path is None:
            e["game_asset"] = True
            game[t] = {"shape": shape, "count": len(inst)}
        else:
            info = cache.emit(path)
            if info is None:
                continue
            e.update(glb=info["glb"], materials=info["materials"], triangles=info["triangles"])
        out.append(e)
    json.dump(out, open(os.path.join(out_dir, "forest.json"), "w"), separators=(",", ":"))
    log(f"forest: {sum(e['count'] for e in out)} instances of {len(out)} types, "
        f"{sum(g['count'] for g in game.values())} of them game shapes ({len(game)} types)")
    return game


def export_ai_roads(level, out_dir, box, log=print):
    """DecalRoad (AI roads) -> ai_roads.json: nodes [x, y, z cm, width cm] and every other field as it is."""
    out = []
    for o in level.of_class("DecalRoad"):
        nodes = o.get("nodes") or []
        if not any(box.has(n) for n in nodes):
            continue
        e = {k: v for k, v in o.items() if k not in ("nodes", "persistentId", "position", "class", "__parent")}
        e["nodes"] = [[round(n[0] * 100, 1), round(-n[1] * 100, 1), round(n[2] * 100, 1),
                       round((n[3] if len(n) > 3 else 0) * 100, 1)] for n in nodes]
        out.append(e)
    json.dump(out, open(os.path.join(out_dir, "ai_roads.json"), "w"), indent=0)
    log(f"ai roads: {len(out)}")


def export_lights(level, out_dir, box, log=print):
    out = []
    for o in level.of_class("SpotLight", "PointLight"):
        p = o.get("position", [0, 0, 0])
        if not box.has(p):
            continue
        tr = coords.transform_ue(p, o.get("rotationMatrix"))
        R = coords.rotation_rows_to_matrix(o.get("rotationMatrix", [1, 0, 0, 0, 1, 0, 0, 0, 1]))
        # a Torque spot light shines along its local +y axis
        d = coords.MIRROR_Y @ (R @ np.array([0.0, 1.0, 0.0]))
        out.append({"class": o["class"], "loc": tr["loc"], "direction": [round(float(v), 5) for v in d],
                    "range_cm": float(o.get("range", 10)) * 100, "inner_deg": o.get("innerAngle"),
                    "outer_deg": o.get("outerAngle"), "intensity": o.get("intensity"),
                    "intensity_unit": o.get("intensityUnit"), "brightness": o.get("brightness"),
                    "color": o.get("color"), "temperature_k": o.get("colorTemperatureKelvin"),
                    "use_temperature": str(o.get("useColorTemperature", "false")).lower() == "true",
                    "night_light": str(o.get("nightLight", "0")) == "1", "group": o["__group"],
                    "cast_shadows": str(o.get("castShadows", "1")) not in ("0", "false")})
    json.dump(out, open(os.path.join(out_dir, "lights.json"), "w"), indent=0)
    log(f"lights: {len(out)}")


def export_misc(level, out_dir, box, log=print):
    """Water bodies, spawn points, ground cover, sky and time of day: environment.json."""
    water = []
    for o in level.of_class("WaterBlock", "River", "WaterPlane"):
        p = o.get("position", [0, 0, 0])
        s = o.get("scale", [1, 1, 1])
        lo, hi = np.array(p) - np.array(s) / 2, np.array(p) + np.array(s) / 2
        if not box.hits(lo, hi):
            continue
        water.append({"name": o.get("name"), "class": o["class"],
                      **coords.transform_ue(p, o.get("rotationMatrix")), "size_cm": [v * 100 for v in s],
                      "level_m": p[2], "base_colour": o.get("baseColor"), "clarity": o.get("clarity")})
    spawns = [{"name": o.get("name"), **coords.transform_ue(o["position"], o.get("rotationMatrix"))}
              for o in level.of_class("SpawnSphere") if box.has(o["position"])]
    cover = [{k: v for k, v in o.items() if k not in ("persistentId", "class")}
             for o in level.of_class("GroundCover")]
    sky = {o["class"]: {k: v for k, v in o.items() if k not in ("persistentId",)}
           for o in level.of_class("TimeOfDay", "ScatterSky", "LevelInfo", "CloudLayer")}
    env = {"water": water, "spawns": spawns, "ground_cover": cover, "sky": sky}
    json.dump(env, open(os.path.join(out_dir, "environment.json"), "w"), indent=1)
    log(f"environment: {len(water)} water bodies, {len(spawns)} spawn points, {len(cover)} ground covers")
