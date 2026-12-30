"""The finished Ticino level as files (levels/ticino of the published zips, unpacked): things by ID, terrain by sample.

The source folder is never written. save() writes the changed files into another folder with the same layout (an overlay), or
in place when out is the source itself; a file whose bytes stay the same is not touched.
"""
import hashlib
import json
import os

import numpy as np

from . import ids, turn

from .grid import LEVEL

RECORD = "shared_edits.json"                # z/<zone>/shared_edits.json: the edits a level holds, and the IDs of what they moved
FIND_M = 0.25                               # how far from its place a thing is still looked for
# fields of a tile entry that are the state itself or are worked out again by the pipeline
_NOT_FIELDS = ("p", "q", "s", "shapeName", "g", "r", "v")


def read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def compact(v):
    return json.dumps(v, separators=(",", ":")).encode("utf-8")


def put(path, data):
    """Writes data to a new file in the place of the old one (the folder may be a hard-linked copy). False if it was so already."""
    if os.path.exists(path):
        with open(path, "rb") as f:
            if f.read() == data:
                return False
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "wb") as f:
        f.write(data)
    os.replace(path + ".tmp", path)
    return True


class Thing:
    """One forest row or tile entry. ref is the row / entry itself, inside its tile's list."""
    __slots__ = ("id", "kind", "tile", "ref")

    def __init__(self, id_, kind, tile, ref):
        self.id, self.kind, self.tile, self.ref = id_, kind, tile, ref


class Level:
    def __init__(self, root, grid):
        """root: the folder that holds levels/ticino, or that folder itself."""
        d = os.path.join(root, "levels", LEVEL)
        self.dir = d if os.path.isdir(d) else root
        self.grid = grid
        self.zones = sorted(z for z in grid.zones if os.path.isfile(os.path.join(self.dir, "z", z, "slice.json"))
                            or os.path.isfile(os.path.join(self.dir, "z", z, RECORD)))
        self.records = {z: self._record(z) for z in self.zones}
        self._tiles, self._things, self._blocks = {}, {}, {}
        self.touched, self.touched_blocks = set(), set()
        self.files = {}                                     # other files to write: {path in the level: bytes}

    # ---------------------------------------------------------------- the record of applied edits
    def _record(self, zone):
        p = os.path.join(self.dir, "z", zone, RECORD)
        return read_json(p) if os.path.exists(p) else {"schema": 1, "edits": {}, "alias": {}}

    def alias(self, tile):
        z = self.grid.zone_of_tile(*tile)
        return self.records[z]["alias"].get("%d_%d" % tile, {}) if z in self.records else {}

    # ---------------------------------------------------------------- things
    def path(self, kind, tile):
        return "tiles/" + ("t_%d_%d.trees.json" if kind == "tree" else "o_%d_%d.json") % tile

    def tile(self, kind, tile):
        """The rows / entries of a tile (a list that may be changed; call touch())."""
        k = (kind, tile)
        if k not in self._tiles:
            p = os.path.join(self.dir, self.path(kind, tile))
            self._tiles[k] = read_json(p) if os.path.exists(p) else []
        return self._tiles[k]

    def things(self, tile):
        """[Thing] of a tile, ground cover left out."""
        if tile not in self._things:
            a, rows, objs = self.alias(tile), self.tile("tree", tile), self.tile("object", tile)
            self._things[tile] = [Thing(i, "tree", tile, r) for i, r in zip(ids.tree_ids(rows, self.grid.types, a), rows) if i] + \
                                 [Thing(i, "object", tile, o) for i, o in zip(ids.object_ids(objs, a), objs)]
        return self._things[tile]

    def by_id(self, id_):
        at = ids.parse(id_)
        tiles = [self.grid.tile_of(*at[1:])] if at else []
        for r in self.records.values():
            tiles += [tuple(int(v) for v in t.split("_")) for t, m in r["alias"].items() if id_ in m.values()]
        for t in tiles:
            for th in self.things(t):
                if th.id == id_:
                    return th
        return None

    def near(self, st, reach=FIND_M):
        """[(metres, Thing)] of the same asset round the place of a state, nearest first."""
        x, y, z = st["p"]
        out = []
        for t in {self.grid.tile_of(x + i * reach, y + j * reach) for i in (-1, 1) for j in (-1, 1)}:
            for th in self.things(t):
                if self.asset(th) == st["asset"]:
                    p = th.ref[1:4] if th.kind == "tree" else th.ref["p"]
                    d = float(np.linalg.norm(np.subtract(p, (x, y, z))))
                    if d <= reach:
                        out.append((d, th))
        return sorted(out, key=lambda v: (v[0], v[1].id))

    def asset(self, th):
        if th.kind == "tree":
            return self.grid.types[th.ref[0]]
        s = str(th.ref.get("shapeName", ""))
        if "/art/shapes/shared/" in s:
            return "model:" + s.rsplit("/", 1)[-1].rsplit("-", 1)[0] + ".glb"
        return s or th.ref["class"]

    def state(self, th):
        r = th.ref
        if th.kind == "tree":
            return {"asset": self.asset(th), "kind": "tree", "p": list(r[1:4]), "q": _round(turn.row_quat(r)), "s": r[5]}
        q = turn.conj(r["q"]) if "q" in r else [0, 0, 0, 1]
        st = {"asset": self.asset(th), "kind": "object", "p": list(r["p"]), "q": _round(turn.norm(q)), "s": r.get("s", 1),
              "group": r.get("g", ""), "fields": {k: v for k, v in r.items() if k not in _NOT_FIELDS}}
        if st["asset"].startswith("model:"):
            st["sha256"] = str(r["shapeName"]).rsplit("-", 1)[-1][:8]
        return st

    # ---------------------------------------------------------------- changes
    def _row(self, st, old=None):
        yaw, a, b = turn.quat_row(st.get("q", [0, 0, 0, 1]))
        if old is not None and turn.angle(turn.row_quat(old), st.get("q", [0, 0, 0, 1])) < 0.05:
            lean = old[4:5], old[6:]                        # not turned: its own numbers, to the digit
        else:
            single = turn.is_single(old) if old is not None else st["asset"].startswith("tree_")
            lean = [round(yaw + (turn.SINGLE_YAW if single else 0.0), 1)], ([round(a, 1), round(b, 1)] if a or b else [])
        x, y, z = st["p"]
        return [self.grid.type_index[st["asset"]], round(x, 2), round(y, 2), round(z, 3), *lean[0],
                round(float(st.get("s", 1)), 3), *lean[1]]

    def _entry(self, st, old=None):
        e = dict(old) if old is not None else {"class": "TSStatic", "useInstanceRenderData": True, "collisionType": "None",
                                               "decalType": "None"}
        e.update(st.get("fields") or {})
        if e["class"] == "TSStatic":
            shape = self.model_path(st) if st["asset"].startswith("model:") else st["asset"]
            if old is not None and e.get("shapeName") != shape:
                e.pop("v", None)                            # the distance of another shape
            e["shapeName"] = shape
        e["p"] = [round(float(v), 4) for v in st["p"]]
        q = turn.norm(st.get("q", [0, 0, 0, 1]))
        if old is None or turn.angle(turn.conj(old.get("q", [0, 0, 0, 1])), q) >= 0.001:
            e.pop("q", None)
            if turn.angle(q, [0, 0, 0, 1]) >= 0.001:
                e["q"] = [round(v, 7) for v in turn.conj(q)]
        s = st.get("s", 1)
        s = s if isinstance(s, list) else [s] * 3
        e.pop("s", None)
        if any(abs(v - 1) > 1e-6 for v in s):
            e["s"] = [round(float(v), 5) for v in s]
        e["g"] = st.get("group") or e.get("g") or ("buildings" if st["asset"].startswith("model:") else "props")
        e["r"] = self.grid.radius(e["g"])
        return e

    def model_path(self, st):
        zone = self.grid.zone_of_tile(*self.grid.tile_of(*st["p"][:2]))
        return f"/levels/{LEVEL}/z/{zone}/art/shapes/shared/{st['asset'][6:-4]}-{st['sha256'][:8]}.cdae"

    def set(self, th, st):
        """Gives a thing a new state (None: takes it away); it may go to another tile."""
        rows = self.tile(th.kind, th.tile)
        i = next(i for i, r in enumerate(rows) if r is th.ref)
        self.touched.add(th.tile)
        if st is None:
            del rows[i]
            self.things(th.tile).remove(th)
            return
        new = self._row(st, th.ref) if th.kind == "tree" else self._entry(st, th.ref)
        to = self.grid.tile_of(*st["p"][:2])
        if to == th.tile:
            rows[i] = new
        else:
            del rows[i]
            self.things(th.tile).remove(th)
            self.things(to).append(th)
            self.tile(th.kind, to).append(new)
            self.touched.add(to)
        th.tile, th.ref = to, new

    def add(self, id_, st):
        t = self.grid.tile_of(*st["p"][:2])
        new = self._row(st) if st["kind"] == "tree" else self._entry(st)
        self.things(t).append(Thing(id_, st["kind"], t, new))
        self.tile(st["kind"], t).append(new)
        self.touched.add(t)

    # ---------------------------------------------------------------- terrain
    def block(self, bx, by):
        """[heights, layers] of a block, or None if the level does not have it."""
        k, B = (bx, by), self.grid.B
        if k not in self._blocks:
            p = os.path.join(self.dir, "blocks", "terrain", "t_%d_%d.bin" % k)
            raw = np.fromfile(p, "u1") if os.path.exists(p) else None
            self._blocks[k] = None if raw is None else [raw[:2 * B * B].view("<u2").reshape(B, B).copy(),
                                                        raw[2 * B * B:].reshape(B, B).copy()]
        return self._blocks[k]

    def _by_block(self, gx, gy):
        B = self.grid.B
        bx, by = np.floor_divide(gx, B), np.floor_divide(gy, B)
        for k in sorted(set(zip(bx.tolist(), by.tolist()))):
            sel = (bx == k[0]) & (by == k[1])
            yield k, sel, gy[sel] - k[1] * B, gx[sel] - k[0] * B

    def samples(self, ch, gx, gy):
        """The heights (ch 0) or layers (ch 1) at global samples; -1 where the level has no block."""
        out = np.full(len(gx), -1, np.int64)
        for k, sel, r, c in self._by_block(gx, gy):
            b = self.block(*k)
            if b is not None:
                out[sel] = b[ch][r, c]
        return out

    def set_samples(self, ch, gx, gy, v):
        for k, sel, r, c in self._by_block(gx, gy):
            self.block(*k)[ch][r, c] = v[sel]
            self.touched_blocks.add(k)

    def height(self, x, y):
        """The ground's height at a place, metres (bilinear), or None."""
        g = self.grid
        u, v = (x - g.x0) / g.sq, (y - g.y0) / g.sq
        i, j = int(np.floor(u)), int(np.floor(v))
        h = self.samples(0, np.array([i, i + 1, i, i + 1]), np.array([j, j, j + 1, j + 1]))
        if h.min() < 0:
            return None
        fu, fv = u - i, v - j
        return g.z0 + g.step * float(h @ np.array([(1 - fu) * (1 - fv), fu * (1 - fv), (1 - fu) * fv, fu * fv]))

    # ---------------------------------------------------------------- writing
    def record_edits(self, zone, digests, map_version):
        """Notes the applied edits of a zone and the IDs of everything in the touched tiles that is not where its ID says."""
        r = self.records.setdefault(zone, {"schema": 1, "edits": {}, "alias": {}})
        r["edits"] = dict(sorted({**r["edits"], **digests}.items()))
        r["map_version"] = map_version
        for t in self.touched:
            if self.grid.zone_of_tile(*t) != zone:
                continue
            of = {id(th.ref): th.id for th in self.things(t)}
            rows, objs = self.tile("tree", t), self.tile("object", t)
            now = [(i, of[id(x)]) for lst, got in ((rows, ids.tree_ids(rows, self.grid.types)), (objs, ids.object_ids(objs)))
                   for x, i in zip(lst, got) if i]
            m = {i: was for i, was in now if i != was}
            r["alias"].pop("%d_%d" % t, None)
            if m:
                r["alias"]["%d_%d" % t] = dict(sorted(m.items()))
        r["alias"] = dict(sorted(r["alias"].items()))

    def outputs(self):
        """{path in the level: bytes} of every file the changes touch."""
        out = dict(self.files)
        for t in sorted(self.touched):
            for kind in ("tree", "object"):
                p = self.path(kind, t)
                if self.tile(kind, t) or os.path.exists(os.path.join(self.dir, p)):
                    out[p] = compact(self.tile(kind, t))
        for k in sorted(self.touched_blocks):
            h, lay = self.block(*k)
            out["blocks/terrain/t_%d_%d.bin" % k] = h.astype("<u2").tobytes() + lay.tobytes()
        for z, r in self.records.items():
            if r["edits"] or r["alias"]:
                out[f"z/{z}/{RECORD}"] = (json.dumps(r, indent=1) + "\n").encode()
        return out

    def same(self, rel, data):
        p = os.path.join(self.dir, *rel.split("/"))
        if not os.path.exists(p) or os.path.getsize(p) != len(data):
            return False
        with open(p, "rb") as f:
            return f.read() == data


LIST = ".shared_overlay.json"               # the files an overlay holds, so that the next run can take away what is no longer edited


def write_overlay(level, out):
    """The changed files of the level under out/levels/ticino. Files of an earlier run that are no longer needed go.
    Returns (written, removed), paths in the level."""
    root = os.path.join(out, "levels", LEVEL)
    if os.path.realpath(root) == os.path.realpath(level.dir):
        raise ValueError("the overlay must not be the level itself")
    want = {p: d for p, d in level.outputs().items() if not level.same(p, d)}
    lst = os.path.join(out, LIST)
    had = read_json(lst) if os.path.exists(lst) else {}
    written = [p for p, d in want.items() if put(os.path.join(root, *p.split("/")), d)]
    removed = []
    for p in sorted(set(had) - set(want)):
        f = os.path.join(root, *p.split("/"))
        if os.path.exists(f):
            with open(f, "rb") as fh:
                if hashlib.sha256(fh.read()).hexdigest() != had[p]:
                    raise ValueError(f"{f} was changed by hand: move it away first")
            os.remove(f)
            removed.append(p)
    put(lst, (json.dumps({p: hashlib.sha256(d).hexdigest() for p, d in sorted(want.items())}, indent=1) + "\n").encode())
    return written, removed


def write_in_place(level):
    """The changed files into the level itself (a pipeline step on its own copy). Returns the paths written."""
    return [p for p, d in level.outputs().items() if put(os.path.join(level.dir, *p.split("/")), d)]


def _round(q):
    return [round(float(v), 7) + 0.0 for v in q]
