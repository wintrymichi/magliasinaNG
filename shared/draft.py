"""What was done to one opened tile in the Godot editor (the draft the panel writes) as shared edits.

The panel (godot/game/addons/magliasinang/) knows nodes and IDs; what a thing is in the map (its asset, scene group, fields) and
its exact numbers come from the level here. A draft, one JSON file, all in Godot's axes and in metres from the tile's south-west
corner at height 0:

    {"format": 1, "tile": [18, 10],
     "things":  [{"id", "mesh", "was": T, "now": T or null, "asset"?}]      changed; now null: deleted; asset: another forest type
     "added":   [{"copy_of": id} or {"asset": forest type} or {"model": path of a .glb}, with "now": T, "mesh"?]
     "ground":  {"i": [...], "j": [...], "was": [m...], "now": [m...]}      samples east and north of the corner
     "notes":   [{"text", "p": [x, y, z], "id"?}]}
    T = [x, y, z, qx, qy, qz, qw, sx, sy, sz]
"""
import hashlib
import json
import os
import re
import shutil
import uuid

import numpy as np

from . import edits, glb, ids, turn
from .importer import _small

FORMAT = 1
SAME_M, SAME_DEG, SAME_S = 0.002, 0.02, 1e-4        # less than this was not moved: Godot counts in 32 bits
STALE_M = 0.05
FIELDS = {"format", "tile", "things", "added", "ground", "notes"}
# the materials of a new house: those of the map, whose names every zone keeps (zone_names.KEEP), by what its own are called
CATALOGUE = ("bld_plaster", "bld_stone", "bld_ashlar", "bld_brick", "bld_panel", "bld_plinth", "bld_iron", "bld_openings",
             "bld_roof_coppi", "bld_roof_tegole", "bld_roof_piode", "bld_roof_flat", "bld_roof_metal")
GUESS = ((r"piod", "bld_roof_piode"), (r"tegol|tile", "bld_roof_tegole"), (r"roof|tett|coppi", "bld_roof_coppi"),
         (r"stone|piet|sass|granit", "bld_stone"), (r"brick|matton", "bld_brick"), (r"iron|metal|ferro|steel", "bld_iron"))


class DraftError(ValueError):
    pass


def material_for(name):
    """The material of the map for one of a new house's own."""
    if name in CATALOGUE:
        return name
    return next((m for rx, m in GUESS if re.search(rx, name, re.I)), "bld_plaster")


class Reader:
    """level_of(tile) -> the level (with the edits there are already done in memory) that has it, or None."""

    def __init__(self, d, grid, level_of, author, version, package=None):
        if d.get("format") != FORMAT or set(d) - FIELDS:
            raise DraftError("not a draft of the Godot panel this version reads")
        self.d, self.g, self.level_of, self.author, self.version = d, grid, level_of, author, version
        self.tile = tuple(int(v) for v in d["tile"])
        self.x0, self.y0 = (grid.x0 + self.tile[0] * grid.tile_m, grid.y0 + self.tile[1] * grid.tile_m)
        self.offsets = package.get("offsets", {}) if package else {}
        self.models = {}                                    # {name in shared/models: file to copy}
        self.notes = []                                     # [(kind, name)] what the panel should tell

    def beam(self, t, mesh=None):
        """(p, q, [sx, sy, sz]) in BeamNG's axes; the exporter puts a shape whose points lie far off at their middle."""
        t = [float(v) for v in t]
        if len(t) != 10 or not np.isfinite(t).all():
            raise DraftError("a place must be ten finite numbers")
        q = turn.norm([t[3], -t[5], t[4], t[6]])
        s = [t[7], t[9], t[8]]
        p = [t[0], -t[2], t[1]]
        off = self.offsets.get(mesh)
        if off:
            p = np.subtract(p, turn.rotate(q, np.multiply(s, [off[0], -off[2], off[1]]))).tolist()
        return [self.x0 + p[0], self.y0 + p[1], p[2]], q, s

    def changed(self, st, was, now):
        """The state st with what differs between two places in Godot; the rest keeps the map's own digits."""
        (p0, q0, s0), (p1, q1, s1) = was, now
        out = dict(st)
        d = np.subtract(p1, p0)
        if np.abs(d).max() > SAME_M:
            out["p"] = [round(a + b, 4) for a, b in zip(st["p"], d.tolist())]
        if turn.angle(q0, q1) > SAME_DEG:
            out["q"] = [round(v, 7) + 0.0 for v in q1]
        if np.abs(np.divide(s1, s0) - 1).max() > SAME_S:
            k = np.divide(s1, s0)
            if st["kind"] == "tree":
                out["s"] = round(float(st.get("s", 1)) * float(np.cbrt(np.prod(k))), 3)
            else:
                s = st.get("s", 1)
                out["s"] = [round(float(a * b), 5) for a, b in zip(s if isinstance(s, list) else [s] * 3, k)]
        return out

    def _thing(self, id_, was):
        lv = self.level_of(self.tile)
        th = lv.by_id(id_) if lv else None
        if th is None:
            raise DraftError(f"{id_} is not in the map any more: update the Godot map first")
        st = lv.state(th)
        if was is not None and np.abs(np.subtract(st["p"], was[0])).max() > STALE_M:
            raise DraftError(f"{id_} is at another place in the map: update the Godot map first")
        return st

    def _edit(self, type_, tile, **kw):
        z = self.g.zone_of_tile(*tile)
        if z is None or self.level_of(tile) is None:
            raise DraftError(f"tile {tile[0]}_{tile[1]} is of a zone that is not in the map folders given")
        return edits.new(z, tile, type_, self.author, self.version, **kw)

    def _object(self, target, b, a):
        at = self.g.tile_of(*(b or a)["p"][:2])
        if b and a and self.g.zone_of_tile(*self.g.tile_of(*a["p"][:2])) != self.g.zone_of_tile(*at):
            # over the border of two zones: gone here, new there
            return [self._edit("object", at, target=target, before=b, after=None),
                    self._edit("object", self.g.tile_of(*a["p"][:2]), target=f"n:{uuid.uuid4()}", before=None, after=a)]
        return [self._edit("object", at, target=target, before=b, after=a)]

    def edits(self):
        out = []
        for c in self.d.get("things", []):
            if not ids.editable(c["id"]):
                self.notes.append(("fixed", c["id"]))
                continue
            was = self.beam(c["was"], c.get("mesh"))
            b = self._thing(c["id"], was)
            a = None
            if c.get("now") is not None:
                a = self.changed(b, was, self.beam(c["now"], c.get("mesh")))
                if c.get("asset") and c["asset"] != b["asset"]:
                    a = dict(a, asset=self._forest(c["asset"]))
                if a == b:
                    continue
            out += self._object(c["id"], b, a)
        for c in self.d.get("added", []):
            p, q, s = self.beam(c["now"], c.get("mesh"))
            p, q = [round(v, 4) for v in p], [round(v, 7) + 0.0 for v in q]
            if c.get("model"):
                a = dict(self._model(c["model"]), kind="object", p=p, q=q, s=[round(v, 5) for v in s], group="buildings")
            else:
                size = round(float(np.cbrt(np.prod(s))), 3)
                if c.get("asset"):
                    a = {"asset": self._forest(c["asset"]), "kind": "tree", "p": p, "q": q, "s": size}
                else:
                    a = dict(self._thing(c["copy_of"], None), p=p, q=q)
                    a["s"] = size if a["kind"] == "tree" else [round(v, 5) for v in s]
            out += self._object(f"n:{uuid.uuid4()}", None, a)
        out += self._ground()
        for n in self.d.get("notes", []):
            p = [round(v, 3) for v in self.beam([*n["p"], 0, 0, 0, 1, 1, 1, 1])[0]]
            out.append(self._edit("note", self.g.tile_of(*p[:2]), note={"text": n["text"], "p": p}, **(
                {"target": n["id"]} if n.get("id") else {})))
        for e in out:
            edits.check(e, self.g)
        return out

    def _forest(self, name):
        if name not in self.g.type_index:
            raise DraftError(f"{name} is not one of the map's trees and lamps")
        return name

    def _model(self, path):
        with open(path, "rb") as f:
            data = f.read()
        sha = hashlib.sha256(data).hexdigest()
        names = {m for m, *_ in glb.read(path)}
        if "" in names:
            raise DraftError(f"{os.path.basename(path)}: a surface has no material")
        stem = re.sub(r"[^A-Za-z0-9_.-]+", "_", os.path.splitext(os.path.basename(path))[0]).lstrip(".-") or "house"
        self.models[f"{stem}-{sha[:6]}.glb"] = path
        self.notes += [("material", f"{n}={material_for(n)}") for n in sorted(names) if material_for(n) != n]
        return {"asset": f"{edits.MODEL}{stem}-{sha[:6]}.glb", "sha256": sha,
                "materials": {n: material_for(n) for n in sorted(names) if material_for(n) != n}}

    def _ground(self):
        g = self.d.get("ground")
        if not g or not g["i"]:
            return []
        i, j, was, now = (np.array(g[k], float) for k in ("i", "j", "was", "now"))
        if not (len(i) == len(j) == len(was) == len(now)) or not np.isfinite([i, j, was, now]).all():
            raise DraftError("the ground samples do not match")
        gx, gy = (self.tile[0] * self.g.C + i).astype(np.int64), (self.tile[1] * self.g.C + j).astype(np.int64)
        steps = np.round((now - was) / self.g.step).astype(np.int64)
        gx, gy, was, steps = (v[steps != 0] for v in (gx, gy, was, steps))
        out = []
        tiles = [(int(x), int(y)) for x, y in zip(gx // self.g.C, gy // self.g.C)]
        zones = np.array([self.g.zone_of_tile(*t) or "" for t in tiles])
        for z in sorted(set(zones)):
            k = zones == z
            t = tiles[int(np.flatnonzero(k)[0])]
            lv = self.level_of(t)
            if lv is None:
                raise DraftError(f"the ground changed is partly of {z or 'no zone'}, which is not in the map folders given")
            x, y = gx[k], gy[k]
            b = lv.samples(0, x, y)
            if np.abs(b * self.g.step + self.g.z0 - was[k]).max() > STALE_M + self.g.step:
                raise DraftError("the ground of the map is not the one shown: update the Godot map first")
            a = b + steps[k]
            if a.min() < 0 or a.max() > 65535:
                raise DraftError("the ground would leave the heights of the map")
            for part in _small({"height": np.array([x, y, b, a])}, self.g.C):
                v = part["height"]
                n = v[0].argmin()
                out.append(self._edit("terrain", (int(v[0][n]) // self.g.C, int(v[1][n]) // self.g.C),
                                      terrain={"height": edits.runs(*v)}))
        return out

    def save_models(self, shared):
        for name, path in self.models.items():
            to = os.path.join(shared, "models", name)
            if os.path.realpath(path) != os.path.realpath(to) and not os.path.exists(to):
                os.makedirs(os.path.dirname(to), exist_ok=True)
                shutil.copyfile(path, to)


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)
