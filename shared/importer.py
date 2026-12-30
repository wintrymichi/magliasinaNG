"""Shared edits from a level changed in BeamNG's editor: the changed folder against the published one.

Two kinds of folder are read, and both sides must be of the same kind:
  - the streaming level (levels/ticino with tiles/ and blocks/);
  - a zone as the pipeline builds it (levels/<zone> with main/, forest/ and theTerrain.ter), the kind the game's World Editor
    opens and saves.
"""
import glob
import json
import os
import struct
import uuid

import numpy as np

from . import apply, edits, ids, turn
from .edits import distance
from .level import Level, read_json

SAME_PLACE = 0.05                   # m: another asset on the same spot is a replacement
MOVED_M = 30.0                      # m: how far a thing may have gone and still be the same one
EXACT = 1e-3


class PlainZone(Level):
    """A zone's level as the pipeline writes it, seen as the tiles region_slice.py would make of it. Read only."""

    def __init__(self, folder, zone, grid):
        self.dir, self.grid, self.zones, self.records = folder, grid, [zone], {}
        self._tiles, self._things, self._blocks = {}, {}, {}
        self.touched, self.touched_blocks, self.files, self.pid = set(), set(), {}, {}
        lv = f"/levels/{os.path.basename(os.path.normpath(folder))}/"
        self._scene(lv, zone)
        self._forest(zone)

    def tile(self, kind, tile):
        return self._tiles.setdefault((kind, tile), [])

    def _scene(self, lv, zone):
        root = os.path.join(self.dir, "main")
        self.tb = None
        for p in sorted(glob.glob(os.path.join(root, "**", "items.level.json"), recursive=True)):
            rel = os.path.relpath(os.path.dirname(p), root).replace(os.sep, "/")
            g = rel.split("/", 1)[1] if "/" in rel else ""
            with open(p, encoding="utf-8") as f:
                rows = [json.loads(ln) for ln in f if ln.strip()]
            for o in rows:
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
                    e["shapeName"] = f"/levels/ticino/z/{zone}/" + e["shapeName"][len(lv):]
                e["g"], e["r"] = g, self.grid.radius(g)
                self.tile("object", t).append(e)
                self.pid[id(e)] = o.get("persistentId")

    def _forest(self, zone):
        for p in sorted(glob.glob(os.path.join(self.dir, "forest", "*.forest4.json"))):
            with open(p, encoding="utf-8") as f:
                for ln in f:
                    if not ln.strip():
                        continue
                    it = json.loads(ln)
                    t = self.grid.tile_of(*it["pos"][:2])
                    if self.grid.zone_of_tile(*t) != zone:
                        continue
                    if it["type"] not in self.grid.type_index:
                        raise ValueError(f"forest type {it['type']} is not in the plan (region_plan.py --add)")
                    q = turn.mat_quat(np.array(it.get("rotationMatrix") or np.eye(3), float).reshape(3, 3).T)
                    yaw, a, b = turn.quat_row(q)
                    s = it.get("scale", 1)
                    x, y, z = it["pos"]
                    row = [self.grid.type_index[it["type"]], round(x, 2), round(y, 2), round(z, 3), round(yaw, 1),
                           round(float(s[0] if isinstance(s, list) else s), 3)]
                    self.tile("tree", t).append(row + [round(a, 1), round(b, 1)] if a or b else row)

    def alias(self, tile):
        return {}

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


def open_level(folder, grid):
    """A Level or a PlainZone, from a folder that holds levels/, or a level's own folder."""
    lv = os.path.join(folder, "levels")
    dirs = [os.path.join(lv, d) for d in sorted(os.listdir(lv))] if os.path.isdir(lv) else [folder]
    for d in dirs:
        if os.path.isdir(os.path.join(d, "tiles")):
            return Level(d, grid)
        name = os.path.basename(os.path.normpath(d))
        if name in grid.zones and os.path.isdir(os.path.join(d, "main")):
            return PlainZone(d, name, grid)
    raise ValueError(f"{folder}: no Ticino level in it (levels/ticino with tiles/, or levels/<zone> with main/)")


def compare(base, mod, author, map_version):
    """(edits, notes): what turns the level base into mod."""
    if type(base) is not type(mod):
        raise ValueError("one folder is the streaming level, the other a zone's own: both must be of the same kind")
    zones = [z for z in base.zones if z in mod.zones]
    if not zones:
        raise ValueError("the two folders have no zone in common")
    notes, out = [], []
    for z in zones:
        bx, by, n = base.grid.zones[z]
        k = base.grid.B // base.grid.C
        tiles = [(cx, cy) for cx in range(bx * k, (bx + n) * k) for cy in range(by * k, (by + n) * k)]
        out += _things(base, mod, z, tiles, author, map_version, notes)
        out += _ground(base, mod, z, author, map_version)
    for e in out:
        edits.check(e, base.grid)
    return out, notes


def _same_file(a, b, kind, t):
    if isinstance(a, PlainZone) or t in a.touched:
        return False
    with_ = [os.path.join(v.dir, *v.path(kind, t).split("/")) for v in (a, b)]
    data = [open(p, "rb").read() if os.path.exists(p) else b"[]" for p in with_]
    return data[0] == data[1]


def _things(base, mod, zone, tiles, author, version, notes):
    A, B, fixed, cover = {}, {}, set(), 0
    for t in tiles:
        same = [_same_file(base, mod, k, t) for k in ("tree", "object")]
        if all(same):
            continue
        a, b = {x.id: x for x in base.things(t)}, {x.id: x for x in mod.things(t)}
        cov = [sorted(tuple(r) for r in v.tile("tree", t) if ids.is_cover(v.grid.types[r[0]])) for v in (base, mod)]
        cover += len(set(cov[0]) ^ set(cov[1]))
        for id_ in a.keys() | b.keys():
            x, y = a.get(id_), b.get(id_)
            if x and y and _equal(base.state(x), mod.state(y)):
                continue
            if not ids.editable(id_):
                fixed.add(id_)
                continue
            if x:
                A[id_] = x
            if y:
                B[id_] = y
    if fixed:
        notes.append(f"{zone}: {len(fixed)} pieces made by the pipeline were changed or deleted; that cannot be imported "
                     f"(change the pipeline): {', '.join(sorted(fixed)[:5])}")
    if cover:
        notes.append(f"{zone}: {cover} grass clumps differ; ground cover is not imported")
    pairs = [(A.pop(i), B.pop(i)) for i in sorted(A.keys() & B.keys())]
    if isinstance(base, PlainZone):                         # the editor keeps persistentId
        by = {mod.pid[id(y.ref)]: i for i, y in B.items() if y.kind == "object" and mod.pid.get(id(y.ref))}
        for i in sorted(A):
            p = base.pid.get(id(A[i].ref)) if A[i].kind == "object" else None
            if p in by:
                pairs.append((A.pop(i), B.pop(by[p])))
    sa, sb = {i: base.state(x) for i, x in A.items()}, {i: mod.state(y) for i, y in B.items()}
    near = []
    for i, s in sa.items():
        for j, r in sb.items():
            if A[i].kind != B[j].kind:
                continue
            d = float(np.linalg.norm(np.subtract(s["p"], r["p"])))
            if d <= (MOVED_M if s["asset"] == r["asset"] else SAME_PLACE):
                near.append((d, i, j))
    for _, i, j in sorted(near):
        if i in A and j in B:
            pairs.append((A.pop(i), B.pop(j)))
    ch = [{"target": x.id, "before": base.state(x), "after": mod.state(y)} for x, y in pairs]
    ch += [{"target": i, "before": sa[i], "after": None} for i in sorted(A)]
    ch += [{"target": f"n:{uuid.uuid4()}", "before": None, "after": sb[j]} for j in sorted(B)]
    return _joined(base, ch, zone, author, version)


def _equal(a, b):
    d = distance(a, b)
    return d is not None and d < EXACT and (a.get("fields") or {}) == (b.get("fields") or {})


def _joined(base, ch, zone, author, version):
    """The changes as edits; a lamp and its light, both changed, make one."""
    by, out, used = {c["target"]: c for c in ch}, [], set()
    for c in ch:
        b = c["before"]
        if b and b["asset"] in apply.LAMP_LIGHT:
            light = apply._light_at(base, apply._light_place(b, apply.LAMP_LIGHT[b["asset"]][1]))
            if light is not None and light.id in by:
                used.add(light.id)
                c["linked"] = [by[light.id]]
            else:
                c["linked"] = []                            # the light was left where it is, on purpose or not: as it was saved
    for c in ch:
        if c["target"] not in used:
            at = base.grid.tile_of(*(c["before"] or c["after"])["p"][:2])
            out.append(edits.new(zone, at, "object", author, version, origin="beamng", **c))
    return out


# ------------------------------------------------------------------ ground
def _changed(base, mod, zone):
    """[(channel name, gx, gy, before, after)] in the plan's steps, inside the zone's core."""
    g, (bx, by, n) = base.grid, base.grid.zones[zone]
    x0, y0, m = bx * g.B, by * g.B, n * g.B
    if isinstance(base, PlainZone):
        (ox, oy, H0, L0, l0, *za), (ox1, oy1, H1, L1, l1, *zb) = base.terrain(), mod.terrain()
        if (ox, oy, H0.shape) != (ox1, oy1, H1.shape) or za != zb:
            raise ValueError("the two terrains are not of the same place, size or height scale")
        r, c = slice(y0 - oy, y0 - oy + m), slice(x0 - ox, x0 - ox + m)
        q = lambda h: np.clip(np.round((h / 65535.0 * za[1] + za[0] - g.z0) / g.maxh * 65535.0), 0, 65535).astype(np.int64)
        for name, a, b, f0, f1 in (("height", H0, H1, q, q), ("layer", L0, L1, lambda v: l0[v], lambda v: l1[v])):
            j, i = np.nonzero(a[r, c] != b[r, c])
            if len(i):
                u, v = f0(a[r, c][j, i]).astype(np.int64), f1(b[r, c][j, i]).astype(np.int64)
                k = u != v
                yield name, i[k] + x0, j[k] + y0, u[k], v[k]
        return
    for i in range(n):
        for j in range(n):
            a, b = base.block(bx + i, by + j), mod.block(bx + i, by + j)
            if a is None or b is None:
                continue
            for ch, name in enumerate(("height", "layer")):
                r, c = np.nonzero(a[ch] != b[ch])
                if len(r):
                    yield (name, c + (bx + i) * g.B, r + (by + j) * g.B, a[ch][r, c].astype(np.int64), b[ch][r, c].astype(np.int64))


def _ground(base, mod, zone, author, version):
    """One edit per patch of changed ground: samples less than 8 apart belong together."""
    got = {}
    for name, *a in _changed(base, mod, zone):
        got.setdefault(name, []).append(np.array(a))
    if not got:
        return []
    got = {k: np.concatenate(v, 1) for k, v in got.items()}
    if "layer" in got and (got["layer"][2:] == 255).any():
        raise ValueError(f"{zone}: holes in the terrain were made or closed; they belong to the pipeline's tunnels")
    cells = {(int(x), int(y)) for a in got.values() for x, y in zip(a[0] // 8, a[1] // 8)}
    part = {}
    for s in sorted(cells):
        if s in part:
            continue
        n, todo = len(set(part.values())), [s]
        part[s] = n
        while todo:
            x, y = todo.pop()
            for t in ((x + i, y + j) for i in (-1, 0, 1) for j in (-1, 0, 1)):
                if t in cells and t not in part:
                    part[t] = n
                    todo.append(t)
    groups = {}
    for name, a in got.items():
        lab = np.array([part[(int(x), int(y))] for x, y in zip(a[0] // 8, a[1] // 8)])
        for n in np.unique(lab):
            groups.setdefault(int(n), {})[name] = a[:, lab == n]
    out, C = [], base.grid.C
    for g in groups.values():
        for part_ in _small(g, C):
            a = next(iter(part_.values()))
            tile = (int(a[0].min()) // C, int(a[1][a[0].argmin()]) // C)
            out.append(edits.new(zone, tile, "terrain", author, version, origin="beamng",
                                 terrain={k: edits.runs(*v) for k, v in part_.items()}))
    return out


def _small(g, C):
    """A patch as it is, or in quarters of a tile when it has more samples than an edit may hold."""
    if sum(a.shape[1] for a in g.values()) <= edits.MAX_SAMPLES:
        return [g]
    h, out = C // 2, {}
    for name, a in g.items():
        for k in np.unique(np.stack([a[0] // h, a[1] // h], 1), axis=0):
            out.setdefault(tuple(k), {})[name] = a[:, (a[0] // h == k[0]) & (a[1] // h == k[1])]
    return list(out.values())
