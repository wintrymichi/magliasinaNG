"""Read a built magliaso_pura level folder: scene objects, materials, terrain, forest.

The folder is the level as the pipeline builds it (<user>/levels/magliaso_pura) or as the release zips unpack it
(levels/magliaso_pura/... of magliaso_pura_v3.2.zip and magliaso_pura_v3.2_skin.zip extracted into one folder).
"""
import glob
import json
import os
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
            self._objects = out
        return self._objects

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
