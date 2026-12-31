"""Exports a part of the built Ticino level as a package for the Godot game (godot/FORMAT.md).

The input is what the released zips hold, unpacked: nothing is built again. Several folders may be given (the base and one
or more zones); a file is taken from the first that has it, so a package may cross the border of two zones.

    python shared/assets/make.py <free>                 the free trees, street furniture and textures, once
    python export_zone.py --src <folder with levels/ticino> [--src ...] --assets <free> --name magliaso --tiles 21:23,9:11 --out <folder>

A zone of the level is the 20 x 20 tiles of its core: --zone ti_0_0 takes its name and tiles from the level; --zone far makes
the package of the coarse far view of the whole canton (it has no tiles). The fine far tiles are in the package of their zone.

--tiles: x0:x1,y0:y1, both ends included, or 21_9,22_9 (write --tiles=-36,166 when it starts with a minus). Run again into the same
folder it writes only what changed: a mesh whose source, material use and exporter are the same is not made again, and a
file whose content is the same is not touched. What could not go out is in the manifest's "skipped" and "withheld"."""
import argparse
import collections
import glob
import hashlib
import json
import os
import re
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "..")]
import axes  # noqa: E402
import materials  # noqa: E402
import shapes  # noqa: E402
import tdm  # noqa: E402
from shared import ids, manifest  # noqa: E402
from shared.grid import Grid  # noqa: E402
from shared.level import Level  # noqa: E402

FORMAT = 1
EXPORTER = "2"              # raise when the same source gives another mesh
LEVEL = "levels/ticino/"
SINGLE_YAW = 1080           # fartrees.py: added to the yaw of a tree that stands alone
FOREST_RADIUS = 4           # tiles (forest.lua RADIUS)
NEAR_RADIUS = 1             # the types of forestNear, verge grass (forest.lua NEAR_RADIUS)
# the far view: kind -> (level 0: file and list of stream.json, level 2, the coarser ones); level k covers 2^k x 2^k tiles
FAR = {"ground": ("farlod/l0_%s", "far", None, None, "farlod/l%s_%s", "farLod"),
       "trees": ("fartrees/t_%s", "farTrees", "fartrees/l2_%s", "farTrees2", None, None),
       "houses": ("farbld/b_%s", "farBld", "farbld/l2_%s", "farBld2", "farbld/l%s_%s", "farBldL")}
# How far the last level of a group is drawn at most; 0: it never ends by itself (view_dist.NONE). Paint and the small parts of
# the houses are thinner than a pixel long before a tile is out of sight, and what has no end stays on the graphics card.
LAST_M = {"buildings": 0.0, "roads/markings": 1500.0, "buildings/relief": 1500.0}
ASSET_MAP = os.path.join(HERE, "..", "..", "shared", "asset_map.json")
WATER_ITEMS = LEVEL + "main/MissionGroup/level_objects/Water/items.level.json"
WATER = {"color": [0.13, 0.27, 0.30, 0.85], "roughness": 0.08, "alpha": "blend", "ground": "WATER"}


def sha(b):
    return hashlib.sha256(b).hexdigest()


def dumps(o):
    return json.dumps(o, separators=(",", ":"), sort_keys=True).encode()


class Source:
    """The unpacked zips, read as one level."""

    def __init__(self, roots):
        self.roots = roots
        for r in roots:
            if not os.path.isdir(os.path.join(r, LEVEL)):
                raise SystemExit(f"{r} has no {LEVEL}")
        self.stream = json.load(open(self.need(LEVEL + "stream.json"), encoding="utf-8"))
        self.materials = {}
        for r in roots:
            for p in sorted(glob.glob(os.path.join(r, LEVEL, "**", "*.materials.json"), recursive=True)):
                for k, v in json.load(open(p, encoding="utf-8")).items():
                    if isinstance(v, dict):
                        self.materials.setdefault(v.get("mapTo") or v.get("name") or k, v)
        self.blocks = {}

    def find(self, path):
        for r in self.roots:
            p = os.path.join(r, path.lstrip("/"))
            if os.path.exists(p):
                return p
        return None

    def need(self, path):
        p = self.find(path)
        if p is None:
            raise SystemExit(f"{path} is in none of the source folders")
        return p

    def json(self, path, default):
        p = self.find(path)
        return default if p is None else json.load(open(p, encoding="utf-8"))

    def block(self, bx, by):
        if (bx, by) not in self.blocks:
            p, B = self.find(LEVEL + f"blocks/terrain/t_{bx}_{by}.bin"), self.stream["block"]
            b = None if p is None else np.fromfile(p, "u1")
            self.blocks[(bx, by)] = None if b is None else (b[:2 * B * B].view("<u2").reshape(B, B), b[2 * B * B:].reshape(B, B))
        return self.blocks[(bx, by)]

    def terrain(self, cx, cy):
        """(heights (C + 1, C + 1), layers (C, C)) of a tile, rows from the south; the last row and column are the
        neighbours' first ones, or repeat where there is no neighbour (at the end of the map). A corner without its tile takes the sample
        south of it, then the one west: a rule all the tiles that share the corner come to."""
        C, B = self.stream["cell"], self.stream["block"]
        H = np.zeros((C + 1, C + 1), "<u2")

        def part(ox, oy, w, h):
            gx, gy = cx * C + ox, cy * C + oy
            b = self.block(gx // B, gy // B)
            return None if b is None else tuple(a[gy % B:gy % B + h, gx % B:gx % B + w] for a in b)

        own = part(0, 0, C, C)
        if own is None:
            raise SystemExit(f"no terrain for tile {cx}_{cy}")
        H[:C, :C] = own[0]
        e, n, ne, se = part(C, 0, 1, C), part(0, C, C, 1), part(C, C, 1, 1), part(C, -1, 1, 1)
        H[:C, C] = H[:C, C - 1] if e is None else e[0][:, 0]
        H[C, :C] = H[C - 1, :C] if n is None else n[0][0]
        if e is None and se is not None:
            H[0, C] = se[0][0, 0]
        H[C, C] = ne[0][0, 0] if ne is not None else H[C - 1, C] if e is not None else H[C, C - 1]
        return H, own[1]


class Writer:
    """Files of the package: one whose content is the same is not touched, and what is no longer named is removed."""

    def __init__(self, out):
        self.out, self.named, self.changed = out, set(), []

    def write(self, name, data):
        p = os.path.join(self.out, name)
        self.named.add(name)
        if os.path.exists(p) and open(p, "rb").read() == data:
            return sha(data)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p + ".new", "wb") as f:
            f.write(data)
        os.replace(p + ".new", p)
        self.changed.append(name)
        return sha(data)

    def sweep(self):
        for folder in ("terrain", "tiles", "mesh", "col", "textures"):
            for p in glob.glob(os.path.join(self.out, folder, "*")):
                name = os.path.relpath(p, self.out).replace(os.sep, "/")
                if name not in self.named:
                    os.remove(p)
                    self.changed.append("-" + name)


def shape_id(shape):
    """A file name that says where the shape comes from: /levels/ticino/z/ti_0_0/art/shapes/roads/r_1.cdae -> ti_0_0.roads.r_1"""
    s = re.sub(r"^/levels/ticino/(z/)?", "", shape).replace("/art/shapes/", "/").rsplit(".", 1)[0]
    return re.sub(r"[^\w\-.]", "_", s.replace("/", ".").replace("+", ""))


def read_shape(path):
    """A decoded shape; a .dae (what the forest items have) compiled on the way."""
    if path.endswith(".cdae"):
        return shapes.cdae.read(path)
    import dae2cdae
    with open(path, "rb") as f:
        data = re.sub(rb'<node id="(Colmesh|collision)-1".*?</node>', b"", f.read(), flags=re.S)       # for the collision: not drawn
    return shapes.cdae.decode(dae2cdae.compile_bytes(data))


def material_names(path):
    return [m["name"] for m in read_shape(path)["materials"]]


def convert(job):
    """One shape to .tdm bytes in a worker: (id, bytes or None when nothing of it is drawn, offset)."""
    mid, path, use, view, last = job
    lods, off = shapes.convert(read_shape(path), use.__getitem__, view, last)
    if mid.startswith("far."):      # placed by its tile alone, and without textures
        for s in (s for lod in lods for s in lod["surfaces"]):
            s["pos"], s["uv"] = s["pos"] + off, None
        off = np.zeros(3)
    return mid, tdm.encode(lods) if lods else None, [float(v) for v in off]


def merge(roots, out):
    """One level of links out of several source folders, for shared.level, which reads a single folder; the first folder that has
    a file wins, as in Source. A folder only one of them has is one link."""
    os.makedirs(out)
    for name in sorted({n for r in roots for n in os.listdir(r)}):
        have = [p for p in (os.path.join(r, name) for r in roots) if os.path.exists(p)]
        dirs = [p for p in have if os.path.isdir(p)]
        if len(dirs) > 1:
            merge(dirs, os.path.join(out, name))
        else:
            os.symlink(os.path.abspath(have[0]), os.path.join(out, name))


def water_quad(src, blocks, cx, cy):
    """[(level, mesh levels)] of the lakes in a tile: the rectangles of its WaterBlocks, the terrain hides the rest."""
    o, t = src.stream["origin"], src.stream["cell"] * src.stream["square"]
    x0, y0 = o[0] + cx * t, o[1] + cy * t
    rects = collections.defaultdict(list)
    for w in blocks:
        (x, y, z), (sx, sy, _) = w["position"], w["scale"]          # the position is the middle of the block
        a = np.array([max(x - sx / 2, x0) - x0, max(y - sy / 2, y0) - y0, min(x + sx / 2, x0 + t) - x0, min(y + sy / 2, y0 + t) - y0])
        if a[2] > a[0] and a[3] > a[1]:
            rects[round(z, 3)].append(a)
    for z, rs in sorted(rects.items()):
        P = np.array([[[a[0], a[1], 0], [a[2], a[1], 0], [a[2], a[3], 0], [a[0], a[3], 0]] for a in rs]).reshape(-1, 3)
        T = (np.array([[0, 2, 1], [0, 3, 2]])[None] + 4 * np.arange(len(rs))[:, None, None]).reshape(-1, 3)
        yield z, [{"end_m": 0, "surfaces": [{"material": "gen_water", "pos": axes.vec(P), "normal": np.tile([0, 1.0, 0], (len(P), 1)),
                                             "uv": P[:, :2] / 10, "index": T}]}]


def far_shapes(stream, tiles):
    """{(kind, level, key): shape} of the far view: level 0 of the given tiles, or every coarser level when there are none."""
    out, mine = {}, {"%d_%d" % t for t in tiles}
    for kind, (f0, k0, f2, k2, fk, kk) in FAR.items():
        if tiles:
            out.update({(kind, 0, k): f0 % k for k in stream.get(k0, []) if k in mine})
            continue
        if k2:
            out.update({(kind, 2, k): f2 % k for k in stream.get(k2, [])})
        if kk:
            out.update({(kind, int(lv), k): fk % (lv, k) for lv, keys in stream.get(kk, {}).items() for k in keys})
    return {k: f"/{LEVEL}{v}.cdae" for k, v in out.items()}


def far_error(H, step=8):
    """Metres between the ground and its far tile (a vertex every step samples): (99 % of the samples, the worst)."""
    g = H[::step, ::step].astype(float)
    t = np.arange(H.shape[0]) / step
    i = np.minimum(t.astype(int), len(g) - 2)
    f = t - i
    rows = g[i] * (1 - f)[:, None] + g[i + 1] * f[:, None]
    e = np.abs(rows[:, i] * (1 - f) + rows[:, i + 1] * f - H)
    return np.percentile(e, 99), e.max()


def zone_tiles(stream, zone):
    """The tiles of a zone's core."""
    o, t = stream["origin"], stream["cell"] * stream["square"]
    x0, y0, x1, y1 = (int(round((v - o[k % 2]) / t)) for k, v in enumerate(stream["zoneCores"][zone]))
    return [(x, y) for x in range(x0, x1) for y in range(y0, y1)]


def parse_tiles(s):
    """x0:x1,y0:y1 or a list of tile names, 21_9,22_9."""
    if "_" in s:
        return [tuple(int(v) for v in t.split("_")) for t in s.split(",")]
    r = [[int(v) for v in (a.split(":") * 2)[:2]] for a in s.split(",")]
    return [(x, y) for x in range(r[0][0], r[0][1] + 1) for y in range(r[1][0], r[1][1] + 1)]


def run(roots, name, tiles, out, workers=4, asset_map=ASSET_MAP, version="", commit="", assets=None):
    with tempfile.TemporaryDirectory() as tmp:
        if len(roots) > 1:
            merge(roots, os.path.join(tmp, "level"))
        return _run(Source(roots), Level(os.path.join(tmp, "level") if len(roots) > 1 else roots[0], Grid()),
                    name, tiles, out, workers, asset_map, version, commit, assets)


def _run(src, level, name, tiles, out, workers, asset_map, version, commit, assets):
    w, hasher = Writer(out), manifest.Hasher(level)
    plan, S = src.stream, src.stream
    origin, tile_m = S["origin"], S["cell"] * S["square"]
    old = json.load(open(os.path.join(out, "manifest.json"))) if os.path.exists(os.path.join(out, "manifest.json")) else {}
    gate = materials.Gate(asset_map)
    mats = materials.Materials(src.materials, src.find, gate, w, assets)
    skipped, hashes, meshes, mesh_src, col = collections.Counter(), {}, {}, {}, {}
    types, near, origins, free = S["forestTypes"], set(S.get("forestNear", [])), {}, {}

    def free_id(shape):
        """The mesh that stands for a shape of the game, or None."""
        if shape not in free:
            e = gate.get("shapes", shape)
            free[shape] = e and not e.get("own") and "free." + os.path.basename(e["mesh"]).rsplit(".", 1)[0]
            if free[shape] and free[shape] not in meshes:
                meshes[free[shape]] = w.write(f"mesh/{free[shape]}.tdm", mats.free_mesh(e["mesh"]))
                origins[f"mesh/{free[shape]}.tdm"] = e["mesh"]
        return free[shape]

    # --- the shapes the tiles use, each once
    objs = {t: src.json(LEVEL + "tiles/o_%d_%d.json" % t, []) for t in tiles}
    view, last, paths = {}, {}, {}
    for o in (o for t in tiles for o in objs[t]):
        sh = o.get("shapeName", "")
        if o["class"] != "TSStatic":
            continue
        if not sh.startswith("/" + LEVEL) or not sh.endswith(".cdae"):
            if not free_id(sh):                     # the game's own: only through shared/asset_map.json
                skipped["shape " + sh] += 1
            continue
        p = src.find(sh)
        if p is None:
            raise SystemExit(f"{sh} is in none of the source folders")
        paths[sh] = p
        view[sh] = max(view.get(sh, 0), o.get("v", 0))
        if o["g"] in LAST_M:
            last[sh] = LAST_M[o["g"]]
    # forest types with a shape of the level's own (the squares' things, piazze.py): an entry with "own" in the asset map
    own, items = {}, src.json(LEVEL + "art/forest/managedItemData.json", {})
    for t in sorted({types[int(q[0])] for c in tiles for q in src.json(LEVEL + "tiles/t_%d_%d.trees.json" % c, [])}):
        sh = items.get(t, {}).get("shapeFile", "") if (gate.get("shapes", t) or {}).get("own") else ""
        if sh.startswith("/" + LEVEL) and src.find(sh):
            own[t], paths[sh], view[sh] = sh, src.find(sh), 0
    jobs, offsets, drawn = [], {}, {}
    far = {k: sh for k, sh in far_shapes(S, tiles).items() if src.find(sh)}
    far_id = {sh: "far.%s.%d.%s" % k for k, sh in far.items()}
    paths.update({sh: src.find(sh) for sh in far.values()})
    view.update(dict.fromkeys(far.values(), 0))
    last.update(dict.fromkeys(far.values(), 0.0))

    def mesh_id(sh):
        return far_id.get(sh) or shape_id(sh)

    with ProcessPoolExecutor(workers) as pool:
        used = dict(zip(paths, pool.map(material_names, paths.values(), chunksize=16)))
        for sh, p in paths.items():
            use = {m: mats.use(m) for m in used[sh]}
            mid = mesh_id(sh)
            if mid in mesh_src:
                raise SystemExit(f"two shapes are called {mid}")
            with open(p, "rb") as f:
                mesh_src[mid] = sha(f.read() + dumps([EXPORTER, sorted(use.items()), view[sh], last.get(sh)]))
            q = os.path.join(out, "mesh", mid + ".tdm")
            if old.get("mesh_src", {}).get(mid) == mesh_src[mid] and (mid in old["empty"] or os.path.exists(q)):
                offsets[mid], drawn[mid] = old["offsets"].get(mid, [0, 0, 0]), mid not in old["empty"]
                if drawn[mid]:
                    w.named.add(f"mesh/{mid}.tdm")
                    meshes[mid] = old["meshes"][mid]
                continue
            jobs.append((mid, p, use, view[sh], last.get(sh)))
        for mid, data, off in pool.map(convert, jobs, chunksize=4):
            offsets[mid], drawn[mid] = off, data is not None
            if data is not None:
                meshes[mid] = w.write(f"mesh/{mid}.tdm", data)

    # --- tiles
    lakes = [json.loads(x) for x in open(src.need(WATER_ITEMS), encoding="utf-8")
             if '"WaterBlock"' in x]
    counts, errors = {}, []
    for cx, cy in tiles:
        key, anchor = f"{cx}_{cy}", np.array([origin[0] + cx * tile_m, origin[1] + cy * tile_m, 0.0])
        H, L = src.terrain(cx, cy)
        errors.append(far_error(H))
        ter = w.write(f"terrain/{key}.bin", H.tobytes() + L.tobytes())
        entries, lights, inst = [], [], collections.defaultdict(lambda: ([], []))
        for o, oid in zip(objs[(cx, cy)], ids.object_ids(objs[(cx, cy)], level.alias((cx, cy)))):
            p = axes.vec(np.array(o["p"], float) - anchor)
            q = axes.tile_quat(o["q"]) if "q" in o else [0, 0, 0, 1]
            if o["class"] == "SpotLight":
                lights.append({"id": oid, "p": np.round(p, 3).tolist(), "q": np.round(q, 6).tolist(),
                               "range": o.get("range"), "angle": o.get("outerAngle"), "color": o.get("color"), "lumens": o.get("intensity")})
                continue
            sh = o.get("shapeName", "")
            if sh not in paths and not free.get(sh):
                if o["class"] != "TSStatic":
                    skipped["class " + o["class"]] += 1
                continue
            mid = free.get(sh) or mesh_id(sh)
            if not drawn.get(mid, True):
                skipped["nothing drawn without its textures"] += 1
                continue
            s = np.array(o.get("s", [1, 1, 1]), float)[[0, 2, 1]]
            R = axes.quat_mat(q)
            e = {"id": oid, "mesh": mid,
                 "p": np.round(p + R @ (s * offsets.get(mid, [0, 0, 0])), 4).tolist(), "group": o["g"], "radius": o["r"], "editable": ids.editable(oid)}
            if o.get("collisionType", "None") != "None":
                e["solid"] = True           # a house of an edit: it collides with its own mesh, not through the cells
            if "q" in o:
                e["q"] = np.round(q, 7).tolist()
            if "s" in o:
                e["s"] = s.tolist()
            entries.append(e)
        for z, lods in water_quad(src, lakes, cx, cy):
            mid = f"gen.water_{key}_{z}"
            meshes[mid] = w.write(f"mesh/{mid}.tdm", tdm.encode(lods))
            origins[f"mesh/{mid}.tdm"] = "/" + WATER_ITEMS
            entries.append({"id": f"water|{key}|{z}", "mesh": mid, "p": [0, z, 0], "group": "water", "radius": 6, "editable": False})
        rows = src.json(LEVEL + f"tiles/t_{key}.trees.json", [])
        for r, oid in zip(rows, ids.tree_ids(rows, types, level.alias((cx, cy)))):
            t = types[int(r[0])]
            mid = mesh_id(own[t]) if t in own else free_id(t)
            if not mid or not drawn.get(mid, True):
                skipped["forest " + t] += 1
                continue
            yaw = r[4] - SINGLE_YAW if r[4] >= SINGLE_YAW - 360 else r[4]
            q = axes.mat_quat(axes.to_godot(axes.forest_matrix(yaw, *r[6:8])))
            names, xf = inst[(mid, "cover" if ids.is_cover(t) else "forest", NEAR_RADIUS if int(r[0]) in near else FOREST_RADIUS)]
            names.append(oid)
            xf.append(np.round([*axes.vec(np.array(r[1:4], float) - anchor), *q, r[5]], 4).tolist())
        tile = {"objects": entries, "lights": lights, "instances": [
            {"mesh": m, "group": g, "radius": r, "xf": x, **({} if g == "cover" else {"ids": i})} for (m, g, r), (i, x) in sorted(inst.items())]}
        counts[key] = {"source": len(objs[(cx, cy)]), "objects": len(entries), "lights": len(lights), "trees": sum(len(x["xf"]) for x in tile["instances"])}
        hashes[key] = {"terrain": ter, "objects": w.write(f"tiles/{key}.json", dumps(tile)),
                       "src": sha(dumps([sorted((mesh_id(o.get("shapeName", "")), mesh_src.get(mesh_id(o.get("shapeName", "")), "")) for o in objs[(cx, cy)]), ter]))}
        n = int(round(tile_m / S["colCell"]))
        for i in range(cx * n, cx * n + n):
            for j in range(cy * n, cy * n + n):
                p = src.find(LEVEL + f"col/c_{i}_{j}.bin")
                if p:
                    with open(p, "rb") as f:
                        col[f"c_{i}_{j}"] = w.write(f"col/c_{i}_{j}.bin", f.read())

    border = {}                         # the ground round the package, for the normals and layers along its edge
    ring = {(x + i, y + j) for x, y in tiles for i in (-1, 0, 1) for j in (-1, 0, 1)} - set(tiles)
    for cx, cy in sorted(ring):
        if src.block(cx * S["cell"] // S["block"], cy * S["cell"] // S["block"]) is not None:
            H, L = src.terrain(cx, cy)
            border[f"{cx}_{cy}"] = w.write(f"terrain/{cx}_{cy}.bin", H.tobytes() + L.tobytes())

    # --- materials and manifest
    table = {k: v for k, v in mats.done.items() if v}
    layers, ter = [], {m.get("internalName"): m for m in src.materials.values() if m.get("class") == "TerrainMaterial"}
    for lay in S["materials"] if tiles else ():
        g = str(ter.get(lay, {}).get("groundmodelName", "default")).upper()
        layers.append({"name": lay, "material": "ter_" + lay.lower(), "ground": g if g in S["colGroundTypes"] else "default"})
        table["ter_" + lay.lower()] = mats.given("ter_" + lay.lower()) or {"color": [round(c / 255, 4) for c in S["baseFlat"].get(lay, (110, 110, 110))] + [1], "roughness": 0.95}
    table["gen_water"] = dict(WATER)
    blank = {"color": [1, 1, 1, 1], "albedo": None, "normal": None, "orm": None, "roughness": 0.9, "metallic": 0.0, "alpha": "opaque", "cutoff": 0.5,
             "two_sided": False, "vertex_color": False, "uv_scale": [1, 1], "world_m": None, "decal_order": 0, "ground": "default", **materials.PIPELINE}
    table = {k: {**blank, **v} for k, v in table.items()}
    origins.update({f"mesh/{mesh_id(sh)}.tdm": sh for sh in paths if drawn[mesh_id(sh)]}, **mats.origins)
    w.write("origins.json", dumps(origins))
    if mats.jobs:
        with ProcessPoolExecutor(workers) as pool:
            list(pool.map(materials.save_picture, mats.jobs))
    levels = {kind: {} for kind in FAR}
    for (kind, lv, key), sh in sorted(far.items()):
        if drawn[mesh_id(sh)]:
            levels[kind].setdefault(str(lv), []).append(key)
    spawns = []
    for line in open(src.need(LEVEL + "main/MissionGroup/PlayerDropPoints/items.level.json"), encoding="utf-8"):
        o = json.loads(line) if line.strip() else {}
        if o.get("class") != "SpawnSphere":
            continue
        t = [int((o["position"][k] - origin[k]) // tile_m) for k in (0, 1)]
        if tuple(t) in objs:
            p = axes.vec(np.array(o["position"]) - [origin[0] + t[0] * tile_m, origin[1] + t[1] * tile_m, 0])
            spawns.append({"name": o["name"], "tile": t, "p": np.round(p, 3).tolist(), "yaw": round(axes.spawn_yaw(o.get("rotationMatrix", [1, 0, 0, 0, 1, 0, 0, 0, 1])), 5)})
    man = {"format": FORMAT, "zone": name, "map_version": version, "commit": commit, "exporter": EXPORTER, "origin": origin, "tile_m": tile_m,
           "square": S["square"], "tile_samples": S["cell"], "z0": S["z0"], "max_height": S["maxHeight"], "layers": layers,
           "ground_types": plan["colGroundTypes"], "col_cell_m": S["colCell"], "tiles": hashes, "meshes": meshes, "sources": {f"{x}_{y}": hasher.tile_sources(x, y) for x, y in tiles},
           "materials": w.write("materials.json", dumps(table)), "col": col, "spawns": spawns, "counts": counts, "mesh_src": mesh_src,
           "offsets": {k: v for k, v in offsets.items() if any(v)}, "empty": sorted(k for k, d in drawn.items() if not d),
           "border": border, "far": levels, "far_tile_m": tile_m,
           "far_error_m": [round(float(v) * S["maxHeight"] / 65535, 2) for v in np.max(errors, 0)] if errors else None,
           "skipped": dict(skipped.most_common()), "withheld": sorted(mats.withheld), "unknown_materials": sorted(mats.missing)}
    w.sweep()
    w.write("manifest.json", dumps(man))
    return man, w.changed, len(jobs)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--src", action="append", required=True)
    ap.add_argument("--name", help="default: the name of the package that is there")
    ap.add_argument("--tiles", help="all the tiles of the package (one left out is removed); default: those of the package that is there")
    ap.add_argument("--zone", help="a zone of the level (its name and tiles), or far")
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--asset-map", default=ASSET_MAP)
    ap.add_argument("--assets", help="the folder shared/assets/make.py filled")
    ap.add_argument("--map-version", default="")
    ap.add_argument("--commit", default="")
    a = ap.parse_args()
    p = os.path.join(a.out, "manifest.json")
    if a.zone:
        stream = json.load(open(next(f for f in (os.path.join(r, LEVEL, "stream.json") for r in a.src) if os.path.exists(f)), encoding="utf-8"))
        tiles = [] if a.zone == "far" else zone_tiles(stream, a.zone)
        report(a, *run(a.src, a.zone, tiles, a.out, a.workers, a.asset_map, a.map_version, a.commit, a.assets))
        return
    if not (a.name and a.tiles) and not os.path.exists(p):
        ap.error("a new package needs --name and --tiles")
    old = {} if a.name and a.tiles else json.load(open(p))
    a.name = a.name or old["zone"]
    report(a, *run(a.src, a.name, parse_tiles(a.tiles or ",".join(old["tiles"])), a.out, a.workers, a.asset_map, a.map_version, a.commit, a.assets))


def report(a, man, changed, made):
    print(f"{man['zone']}: {len(man['tiles'])} tiles, {len(man['meshes'])} meshes ({made} made), {len(man['col'])} collision cells, "
          f"{len(changed)} files changed, {sum(man['skipped'].values())} things left out, {len(man['withheld'])} textures withheld")
    for t in man["withheld"]:           # drawn as one flat colour until shared/asset_map.json has it (Via Zurigo, 2026-12-31)
        print(f"::warning::{man['zone']}: no licence entry for {t}")


if __name__ == "__main__":
    main()
