"""Read a built magliaso_pura level folder: scene objects, materials, terrain, forest.

The folder is the level as the pipeline builds it (<user>/levels/magliaso_pura) or as the release zips unpack it
(levels/magliaso_pura/... of the map zip, and up to v3.4 of its _skin zip, extracted into one folder).

Since v3.5 the pipeline splits the level for BeamNG (perf_stream.py, perf_collision.py): the scene holds a coarse
<name>_far.cdae of most shapes, the full shape (sometimes cut into <name>_<k>_near.cdae) is only named in
stream/t_*.json, and what collides is a separate <name>_col.cdae. Unreal streams and simplifies by itself, so
objects() puts the level back together: every shape once, whole, under its own name, colliding when its twin does.
"""
import glob
import json
import os
import re
import struct

import numpy as np

LEVEL_NAME = "magliaso_pura"
LEVEL_PREFIX = f"/levels/{LEVEL_NAME}/"


class Level:
    def __init__(self, folder):
        folder = os.path.abspath(folder)
        if not os.path.exists(os.path.join(folder, "theTerrain.terrain.json")):
            cand = os.path.join(folder, "levels", LEVEL_NAME)
            if os.path.exists(os.path.join(cand, "theTerrain.terrain.json")):
                folder = cand
            else:
                raise FileNotFoundError(f"no {LEVEL_NAME} level in {folder}")
        self.dir = folder
        self._objects = None
        self.pieces = {}                       # {file of a shape that was cut: [its pieces]}
        self.unsplit = {}                      # what objects() put back together (counts, for the log)

    # ------------------------------------------------------------ paths
    def game_path(self, p):
        """A path as the game writes it (/levels/magliaso_pura/art/..., levels/..., or relative) -> file in the
        level folder, or None when it points to the game's own files (another level, /assets, /art)."""
        if not p:
            return None
        q = p.replace("\\", "/")
        if not q.startswith("/"):
            q = "/" + q
        if not q.lower().startswith(LEVEL_PREFIX):
            return None
        local = os.path.join(self.dir, q[len(LEVEL_PREFIX):])
        return local

    def shape_file(self, shape_name):
        """The file of a shapeName in the level folder (.cdae preferred, then .dae), or None (a game shape)."""
        local = self.game_path(shape_name)
        if local is None:
            return None
        stem = os.path.splitext(local)[0]
        if stem + ".cdae" in self.pieces:
            return stem + ".cdae"
        for ext in (".cdae", ".dae"):
            if os.path.exists(stem + ext):
                return stem + ext
        return None

    # ------------------------------------------------------------ scene
    def objects(self):
        """Every scene object of main/**/items.level.json, with "__group" = its folder under main/."""
        if self._objects is None:
            out = []
            main = os.path.join(self.dir, "main")
            for f in sorted(glob.glob(os.path.join(main, "**", "items.level.json"), recursive=True)):
                group = os.path.relpath(os.path.dirname(f), main).replace("\\", "/")
                with open(f, encoding="utf-8") as fh:
                    for line in fh:
                        line = line.strip()
                        if line:
                            o = json.loads(line)
                            o["__group"] = group
                            out.append(o)
            self._objects = self._unite(self._unstream(out))
        return self._objects

    def _unstream(self, objs):
        """The far copies replaced by the full shapes of stream/t_*.json, and the shapes that are only there added."""
        entries = []
        for f in sorted(glob.glob(os.path.join(self.dir, "stream", "t_*.json"))):
            with open(f, encoding="utf-8") as fh:
                entries += json.load(fh)
        if not entries:
            return objs
        groups = {}                             # folder of the shape -> the group most of its shapes are in
        for o in objs:
            if o.get("class") == "TSStatic":
                g = groups.setdefault(os.path.dirname(o["shapeName"]).lower(), {})
                g[o["__group"]] = g.get(o["__group"], 0) + 1
        by_name = {o["name"]: o for o in objs if o.get("name")}
        far, near, cut = set(), [], 0
        for e in entries:
            old = by_name.get(e["n"]) if e.get("n") else None
            if e.get("n") and old is None:
                raise ValueError(f"stream entry without its far object {e['n']}")
            s = e["s"]
            if isinstance(s, list):
                whole = {re.sub(r"_\d+_near(\.\w+)$", r"\1", x) for x in s}
                if len(whole) != 1:
                    raise ValueError(f"pieces of different shapes: {s}")
                name = whole.pop()
                files = [self.shape_file(x) for x in s]
                if None in files:
                    raise ValueError(f"a piece of {name} is missing")
                self.pieces[os.path.splitext(self.game_path(name))[0] + ".cdae"] = files
                cut += 1
            else:
                name = s
            o = dict(e.get("f") or {})
            o.update({"class": "TSStatic", "shapeName": name, "position": e["p"]})
            if e.get("m"):
                o["rotationMatrix"] = e["m"]
            if e.get("k"):
                o["scale"] = e["k"]
            if old is not None:
                far.add(old["name"])
                o["__group"] = old["__group"]
                o["persistentId"] = old.get("persistentId")
            else:
                g = groups.get(os.path.dirname(name).lower())
                o["__group"] = max(sorted(g), key=g.get) if g else \
                    "MissionGroup/" + os.path.dirname(name).split("/art/shapes/")[-1]
            near.append(o)
        self.unsplit.update(streamed=len(entries), far_copies=len(far), cut_shapes=cut)
        return [o for o in objs if o.get("name") not in far] + near

    def _unite(self, objs):
        """<name>_col.cdae ("Collision Mesh") dropped, its drawn twin at the same place collides instead."""
        def key(o, name):
            return (name.lower(), tuple(round(float(v), 3) for v in o.get("position", (0, 0, 0))))
        twins = {}
        for o in objs:
            m = re.match(r"(.*)_col(\.\w+)$", o.get("shapeName") or "") if o.get("class") == "TSStatic" else None
            if m and o.get("collisionType") == "Collision Mesh" and self.game_path(o["shapeName"]):
                twins[key(o, m.group(1) + m.group(2))] = o
        if not twins:
            return objs
        found = set()
        for o in objs:
            if o.get("class") == "TSStatic" and key(o, o["shapeName"]) in twins:
                o["collisionType"] = "Visible Mesh Final"
                found.add(key(o, o["shapeName"]))
        gone = {id(o) for o in twins.values()}
        lone = sorted(o["shapeName"] for k, o in twins.items() if k not in found)
        self.unsplit.update(collision_twins=len(found), collision_without_drawn_shape=lone)
        return [o for o in objs if id(o) not in gone]

    def of_class(self, *classes):
        return [o for o in self.objects() if o.get("class") in classes]

    # ------------------------------------------------------------ materials
    def materials(self):
        """{name: material dict} of every *.materials.json in the level (art/...)."""
        out = {}
        for f in sorted(glob.glob(os.path.join(self.dir, "**", "*.materials.json"), recursive=True)):
            rel = os.path.relpath(f, self.dir).replace("\\", "/")
            d = json.load(open(f, encoding="utf-8"))
            for k, m in d.items():
                if isinstance(m, dict):
                    m = dict(m)
                    m["__file"] = rel
                    out[m.get("name", k)] = m
        return out

    # ------------------------------------------------------------ forest
    def forest_items(self):
        """{type: item data} of art/forest/managedItemData.json."""
        f = os.path.join(self.dir, "art", "forest", "managedItemData.json")
        return json.load(open(f, encoding="utf-8")) if os.path.exists(f) else {}

    def forest_files(self):
        return sorted(glob.glob(os.path.join(self.dir, "forest", "*.forest4.json")))

    # ------------------------------------------------------------ terrain
    def terrain_block(self):
        tb = self.of_class("TerrainBlock")
        if len(tb) != 1:
            raise ValueError(f"{len(tb)} TerrainBlocks")
        return tb[0]

    def terrain(self):
        """(heights float32 (n, n) metres, layers uint8 (n, n), layer names, x0, y0, square size).
        Row 0 is the SOUTH edge (y0), column 0 the WEST edge (x0), as bng.write_ter writes it."""
        tb = self.terrain_block()
        meta = json.load(open(os.path.join(self.dir, "theTerrain.terrain.json"), encoding="utf-8"))
        path = os.path.join(self.dir, "theTerrain.ter")
        with open(path, "rb") as f:
            version = struct.unpack("<B", f.read(1))[0]
            n = struct.unpack("<I", f.read(4))[0]
            q = np.fromfile(f, "<u2", n * n).reshape(n, n)
            layers = np.fromfile(f, np.uint8, n * n).reshape(n, n)
            rest = f.read()
        if version != 9:
            raise ValueError(f"terrain version {version}")
        names = list(meta.get("materials", []))
        try:                                           # the names stored in the .ter itself, when they are there
            k = struct.unpack_from("<I", rest, 0)[0]
            i, tnames = 4, []
            for _ in range(k):
                L = rest[i]
                tnames.append(rest[i + 1:i + 1 + L].decode("utf-8"))
                i += 1 + L
            if tnames:
                names = tnames
        except (struct.error, IndexError, UnicodeDecodeError):
            pass
        z0 = float(tb["position"][2])
        maxh = float(tb["maxHeight"])
        h = (z0 + q.astype(np.float32) / np.float32(65535.0) * np.float32(maxh)).astype(np.float32)
        return h, layers, names, float(tb["position"][0]), float(tb["position"][1]), float(tb["squareSize"])
