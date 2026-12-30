"""A zone as the pipeline builds it (levels/<zone> with main/, forest/ and theTerrain.ter), seen as the tiles that
region_slice.py would make of it. The pipeline step shared_edits changes it; the importer only reads it.

What changes on disk: the lines of the changed things in their items.level.json / <type>.forest4.json (every other line keeps its
bytes), the changed samples of theTerrain.ter, the new shapes under art/shapes/shared/ and shared_edits.json, the record, which
region_slice.py takes along to z/<zone>/.
"""
import glob
import json
import os
import struct
import uuid

import numpy as np

from . import turn
from .grid import LEVEL
from .level import RECORD, Level, read_json

NAMESPACE = uuid.UUID("5f0c1a52-6d0b-4b55-9a3e-0c6f0b0d7e11")     # for the persistentId of what an edit adds: the same at every run


class PlainZone(Level):
    def __init__(self, folder, zone, grid):
        self.dir, self.grid, self.zones, self.zone = folder, grid, [zone], zone
        self._tiles, self._things, self._blocks = {}, {}, {}
        self.touched, self.touched_blocks, self.files, self.pid = set(), set(), {}, {}
        self.records = {zone: self._record(zone)}
        self.prefix = f"/levels/{os.path.basename(os.path.normpath(folder))}/"
        self.src = {}                                       # {id(row or entry): (file, line number)}
        self._change, self._add = {}, []                    # {(file, line number): new row / None}, [(kind, target, row)]
        self._ground, self._ter = [], None
        self._scene(self.prefix, zone)
        self._forest(zone)

    def _record(self, zone):
        p = os.path.join(self.dir, RECORD)
        return read_json(p) if os.path.exists(p) else {"schema": 1, "edits": {}, "alias": {}}

    def tile(self, kind, tile):
        return self._tiles.setdefault((kind, tile), [])

    def _scene(self, lv, zone):
        root = os.path.join(self.dir, "main")
        self.tb = None
        for p in sorted(glob.glob(os.path.join(root, "**", "items.level.json"), recursive=True)):
            rel = os.path.relpath(os.path.dirname(p), root).replace(os.sep, "/")
            g = rel.split("/", 1)[1] if "/" in rel else ""
            for n, o in enumerate(json.loads(ln) if ln.strip() else {} for ln in _lines(p)):
                if o.get("class") == "TerrainBlock":
                    self.tb = o
                if o.get("class") not in ("TSStatic", "SpotLight", "PointLight") or "position" not in o or o.get("signalInstance"):
                    continue
                t = self.grid.tile_of(*o["position"][:2])
                if self.grid.zone_of_tile(*t) != zone:
                    continue
                e = {k: v for k, v in o.items() if k not in ("persistentId", "__parent", "position", "rotationMatrix", "scale")}
                e["p"] = [round(float(v), 4) for v in o["position"]]
                if "rotationMatrix" in o:                   # its rows are the object's axes: the true rotation's transpose
                    e["q"] = turn.conj(turn.norm(turn.mat_quat(np.array(o["rotationMatrix"], float).reshape(3, 3).T)))
                if "scale" in o:
                    e["s"] = [round(float(v), 5) for v in o["scale"]]
                if str(e.get("shapeName", "")).startswith(lv):
                    e["shapeName"] = f"/levels/{LEVEL}/z/{zone}/" + e["shapeName"][len(lv):]
                e["g"], e["r"] = g, self.grid.radius(g)
                self.tile("object", t).append(e)
                self.pid[id(e)] = o.get("persistentId")
                self.src[id(e)] = p, n

    def _forest(self, zone):
        for p in sorted(glob.glob(os.path.join(self.dir, "forest", "*.forest4.json"))):
            for n, ln in enumerate(_lines(p)):
                if not ln.strip():
                    continue
                it = json.loads(ln)
                t = self.grid.tile_of(*it["pos"][:2])
                if self.grid.zone_of_tile(*t) != zone:
                    continue
                if it["type"] not in self.grid.type_index:
                    raise ValueError(f"forest type {it['type']} is not in the plan (region_plan.py --add)")
                yaw, a, b = turn.axes_row(it.get("rotationMatrix") or (1, 0, 0, 0, 1, 0, 0, 0, 1))
                s = it.get("scale", 1)
                x, y, z = it["pos"]
                row = [self.grid.type_index[it["type"]], round(x, 2), round(y, 2), round(z, 3), round(yaw, 1),
                       round(float(s[0] if isinstance(s, list) else s), 3)]
                row += [round(a, 1), round(b, 1)] if a or b else []
                self.tile("tree", t).append(row)
                self.src[id(row)] = p, n

    # ---------------------------------------------------------------- changes
    def set(self, th, st):
        old = th.ref
        src = self.src.pop(id(old), None)
        super().set(th, st)
        if src is None:                                     # it was added in this run
            self._add = [(k, i, th.ref if r is old else r) for k, i, r in self._add if r is not old or st is not None]
        else:
            self._change[src] = None if st is None else (th.kind, th.ref)
            if st is not None:
                self.src[id(th.ref)] = src

    def add(self, id_, st):
        super().add(id_, st)
        self._add.append((st["kind"], id_, self.tile(st["kind"], self.grid.tile_of(*st["p"][:2]))[-1]))

    def _item(self, kind, ref, old=None):
        """The line of the level's file for a row / an entry; old: the line it had, whose other fields stay."""
        if kind == "tree":
            m = turn.quat_mat(turn.row_quat(ref)).T
            return {**(old or {"ctxid": 1}), "pos": list(ref[1:4]), "rotationMatrix": _mat(m), "scale": ref[5],
                    "type": self.grid.types[ref[0]]}
        o = {k: v for k, v in ref.items() if k not in ("p", "q", "s", "g", "r", "v")}
        own = f"/levels/{LEVEL}/z/{self.zone}/"
        if str(o.get("shapeName", "")).startswith(own):
            o["shapeName"] = self.prefix + o["shapeName"][len(own):]
        o["position"] = list(ref["p"])
        if "q" in ref:
            o["rotationMatrix"] = _mat(turn.quat_mat(turn.conj(ref["q"])).T)
        if "s" in ref:
            o["scale"] = list(ref["s"])
        return {**{k: old[k] for k in ("class", "persistentId", "__parent") if k in old}, **o} if old else o

    # ---------------------------------------------------------------- terrain
    def terrain(self):
        """(global x and y of its first sample, heights in the plan's steps, layers in the plan's numbers)."""
        n = read_json(os.path.join(self.dir, "theTerrain.terrain.json"))
        path = os.path.join(self.dir, os.path.basename(self.tb["terrainFile"]))
        with open(path, "rb") as f:
            ver, size = struct.unpack("<BI", f.read(5))
        if ver != 9 or size != int(n["size"]):
            raise ValueError(f"{path}: terrain version {ver}, size {size}")
        H = np.memmap(path, "<u2", "r", 5, (size, size))
        L = np.memmap(path, "u1", "r", 5 + 2 * size * size, (size, size))
        lut = np.full(256, 255, np.uint8)
        for i, m in enumerate(n["materials"]):
            lut[i] = self.grid.layers.index(m)
        g, tb = self.grid, self.tb
        return (round((tb["position"][0] - g.x0) / g.sq), round((tb["position"][1] - g.y0) / g.sq), H, L, lut,
                float(tb["position"][2]), float(tb["maxHeight"]))

    def _open(self):
        if self._ter is None:
            self._ter = self.terrain()
        return self._ter

    def _inside(self, gx, gy):
        """The samples of the zone's core, which is all the slice takes."""
        bx, by, n = self.grid.zones[self.zone]
        B = self.grid.B
        return (gx >= bx * B) & (gx < (bx + n) * B) & (gy >= by * B) & (gy < (by + n) * B)

    def samples(self, ch, gx, gy):
        ox, oy, H, L, lut, z0, maxh = self._open()
        out, k = np.full(len(gx), -1, np.int64), self._inside(gx, gy)
        v = (L if ch else H)[gy[k] - oy, gx[k] - ox]
        out[k] = lut[v] if ch else self.to_plan(v, z0, maxh)
        for c, x, y, w in self._ground:
            if c == ch:
                at = {p: q for p, q in zip(zip(x.tolist(), y.tolist()), w.tolist())}
                out = np.array([at.get(p, o) for p, o in zip(zip(gx.tolist(), gy.tolist()), out.tolist())], np.int64)
        return out

    def to_plan(self, h, z0, maxh):
        """The zone's height steps in the plan's (region.write_blocks)."""
        g = self.grid
        return np.clip(np.round((h / 65535.0 * maxh + z0 - g.z0) / g.maxh * 65535.0), 0, 65535).astype(np.int64)

    def set_samples(self, ch, gx, gy, v):
        self._ground.append((ch, gx, gy, v))

    def _ter_bytes(self):
        ox, oy, H, L, lut, z0, maxh = self._open()
        n, g = len(H), self.grid
        path = os.path.join(self.dir, os.path.basename(self.tb["terrainFile"]))
        data = np.fromfile(path, "u1")
        h, lay = data[5:5 + 2 * n * n].view("<u2").reshape(n, n), data[5 + 2 * n * n:5 + 3 * n * n].reshape(n, n)
        for ch, gx, gy, v in self._ground:
            if ch == 0:
                w = np.round((v / 65535.0 * g.maxh + g.z0 - z0) / maxh * 65535.0)
                if len(w) and (w.min() < 0 or w.max() > 65535):
                    raise ValueError(f"{self.zone}: the ground would leave the zone's height range {z0:.0f}..{z0 + maxh:.0f} m")
                h[gy - oy, gx - ox] = w.astype("<u2")
            else:
                back = {int(k): i for i, k in reversed(list(enumerate(lut[:len(lut)]))) if k != 255}
                lost = sorted({g.layers[k] for k in set(v.tolist()) - set(back)})
                if lost:
                    raise ValueError(f"{self.zone}: its terrain does not have the layers {lost}")
                lay[gy - oy, gx - ox] = [back[k] for k in v.tolist()]
        return data.tobytes()

    # ---------------------------------------------------------------- writing
    def outputs(self):
        """{path in the zone's level: bytes} of every file the changes touch."""
        own = f"z/{self.zone}/"
        out = {(p[len(own):] if p.startswith(own) else p): d for p, d in self.files.items()}
        text = {}

        def lines(p):
            if p not in text:
                text[p] = _lines(p) if os.path.exists(p) else []
            return text[p]

        for (p, n), new in self._change.items():
            old = json.loads(lines(p)[n])
            row = None if new is None else self._item(*new, old)
            if row and new[0] == "tree" and row["type"] != old["type"]:
                self._append(lines, self._forest_file(row["type"]), row)
                row = None
            elif row and new[0] == "object" and self._items_file(new[1]["g"]) != p:
                self._append(lines, self._group(lines, new[1]["g"]), dict(row, __parent=new[1]["g"].rsplit("/", 1)[-1]))
                row = None
            lines(p)[n] = _line(row) if row else None
        for kind, id_, ref in self._add:
            row = self._item(kind, ref)
            if kind == "tree":
                self._append(lines, self._forest_file(row["type"]), row)
            else:
                p = self._group(lines, ref["g"])
                row = {"class": row.pop("class"), "persistentId": str(uuid.uuid5(NAMESPACE, id_)), **row}
                self._append(lines, p, dict(row, __parent=ref["g"].rsplit("/", 1)[-1] or "MissionGroup"))
        for p, ls in text.items():
            out[os.path.relpath(p, self.dir).replace(os.sep, "/")] = "".join(ln for ln in ls if ln is not None).encode("utf-8")
        if any(len(g[1]) for g in self._ground):
            out[os.path.basename(self.tb["terrainFile"])] = self._ter_bytes()
        r = self.records[self.zone]
        if r["edits"] or r["alias"]:
            out[RECORD] = (json.dumps(r, indent=1) + "\n").encode()
        return out

    @staticmethod
    def _append(lines, p, row):
        ls = lines(p)
        if ls and ls[-1] is not None and not ls[-1].endswith("\n"):
            ls[-1] += "\n"
        ls.append(_line(row))

    def _forest_file(self, name):
        return os.path.join(self.dir, "forest", name + ".forest4.json")

    def _items_file(self, group):
        return os.path.join(self.dir, "main", "MissionGroup", *[g for g in group.split("/") if g], "items.level.json")

    def _group(self, lines, group):
        """The items file of a scene group; a group the zone does not have is named in the one above it."""
        p = self._items_file(group)
        if group and not lines(p) and not os.path.exists(p):
            up, _, name = group.rpartition("/")
            self._append(lines, self._group(lines, up), {
                "name": name, "class": "SimGroup", "persistentId": str(uuid.uuid5(NAMESPACE, f"{self.zone}/{group}")),
                "__parent": up.rsplit("/", 1)[-1] or "MissionGroup"})
        return p


def _lines(p):
    with open(p, encoding="utf-8", newline="") as f:
        return f.readlines()


def _line(row):
    return json.dumps(row, separators=(",", ":")) + "\n"


def _mat(m):
    return [round(float(v), 7) + 0.0 for v in np.asarray(m).ravel()]
