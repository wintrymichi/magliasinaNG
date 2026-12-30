"""The base of the Ticino streaming level: the files of levels/ticino/ that are not one zone's (region_slice.py).

From the zone zips (draft release ticino-zones), read by HTTP range (zipremote.py: only the scene, the small json files,
the material files, the terrain textures and the shared textures, never the shapes or the .ter):
    main/ (the scene)       the objects that are not streamed (AI roads cut at the cores and welded across the core
                            edges, water, sounds, spawn points, the sky...), each from the zone whose core holds it
    signals.json, city.sites.json, facilities.sites.json, main.decals.json     per core (region_net.py)
    art/... materials       every zone's materials merged by name; the shared textures (first zone of the plan wins)
    art/terrains/           the window's terrain materials (zones/ticino_plan.json layers)
    art/forest/managedItemData.json, info.json (every spawn point), the preview
From the slices (draft release ticino-all, or local folders): their slice.json, merged into stream.json and the
warm-up lists, and the terrain blocks of the start window (start.ter). A zone with no slice is left out of the level.

    python region_base.py --out <folder> [--slices <folder with <zone>/levels/ticino/>] [--dist <folder>]
                          [--zones z1 z2 ...] [--cache <folder>]
"""
import argparse
import collections
import glob
import json
import math
import os
import re
import shutil
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import blocks  # noqa: E402
import collision  # noqa: E402
import dae2cdae  # noqa: E402
import farbld  # noqa: E402
import farlod  # noqa: E402
import fartrees  # noqa: E402
import landings  # noqa: E402
import races  # noqa: E402
import worldmap  # noqa: E402
import region  # noqa: E402
import region_net  # noqa: E402
import region_plan  # noqa: E402
import spawns as spawn_fix  # noqa: E402
import spots  # noqa: E402
import traffic_cells  # noqa: E402
import zipremote  # noqa: E402
from blocks import LEVEL, log, wopen  # noqa: E402

PLAN = os.path.join(HERE, "zones", "ticino_plan.json")
SLICES_TAG = os.environ.get("TICINO_ALL_TAG") or "ticino-all"
START_ZONE = "ti_0_m1"                  # the zone whose info.json and sky the level takes; the start is spots.DEFAULT
# The streamer's default terrain window (stream.lua M.WINDOW, samples; tests/test_region_base.py keeps them equal): its
# base colour map is STREAM_WINDOW / basePx pixels a side, and the texture set's base slot must be that size, or the
# engine logs "dont have required size of 512-512" for every streamed map it is given (594 lines a flight, 2026-12-21:
# the set was 2048 / 4 = 512 px, the maps of the 1024 window 256 px) and resizes each one.
STREAM_WINDOW = 1024
AI_FILE = "ai/roads.json"      # the AI DecalRoads, out of the scene: base.lua makes them only with settings aiMap true
SOUNDS_FILE = "sounds.json"    # the ambient sound emitters, out of the scene: base.lua makes them round the camera
# the River objects and the WaterBlocks of the small lakes, out of the scene: rivers.lua makes them round the camera. Every water object in
# the scene costs the engine occlusion queries in every frame, wherever it is: 5,491 blocks and 734 rivers used up its 8,192 a frame (michi's PC,
# 2026-12-28, "very low fps"). Only the big lakes stay.
RIVERS_FILE = "rivers.json"
RIVER_RADIUS = 1800            # m
RIVER_WIDE = 20.0              # m: a River this wide is seen from afar ...
RIVER_WIDE_RADIUS = 4000       # m: ... and made from here
POND_RADIUS = 2000             # m
LAKE_AREA = 20000.0            # m2: a small lake (all blocks of one name) this big is seen from afar ...
LAKE_RADIUS = 6000             # m: ... and made from here
SOUND_RADIUS = 600             # m: base.lua RADIUS_M (stored in sounds.json)
SOUND_FIELDS = ("useTrackDescriptionOnly", "is3D", "isLooping")   # set on every emitter (base.lua: play()); volume per point
SMALL = ("theTerrain.terrain.json", "info.json", "art/forest/managedItemData.json", "signals.json",
         "signalControllerDefinitions.json", "city.sites.json", "facilities.sites.json", "main.decals.json",
         "facilities/facilities.facilities.json", "facilities/fuel.jpg")


# ------------------------------------------------------------------ the slices
class Slices:
    """slice.json and single files of every zone's slice, from local folders or the slice zips of a release."""

    def __init__(self, folder=None, tag=SLICES_TAG):
        self.folder, self.zips, self.where = folder, {}, {}
        if folder:
            return
        ids = zipremote.assets(tag)
        by_zone, self.far_ids = collections.defaultdict(list), collections.defaultdict(list)
        for n, i in ids.items():
            m = re.fullmatch(r"(ticino|far)_(ti_[m0-9]+_[m0-9]+)_(\d+)\.zip", n)
            if m:
                (by_zone if m.group(1) == "ticino" else self.far_ids)[m.group(2)].append(i)
        self.ids = by_zone            # far_ids: the zone's far tiles (region_slice), inside ids' zips until 2026-12-26

    def _open(self, zone):
        if zone not in self.zips:
            self.zips[zone] = [zipremote.open_zip(i) for i in self.ids.get(zone, [])]
            for zf in self.zips[zone]:
                for n in zf.namelist():
                    self.where[n] = zf
        return self.zips[zone]

    def read(self, zone, rel):
        """The bytes of levels/ticino/<rel> of the zone's slice, or None."""
        name = f"levels/{LEVEL}/{rel}"
        if self.folder:
            p = os.path.join(self.folder, zone, *name.split("/"))
            return open(p, "rb").read() if os.path.exists(p) else None
        self._open(zone)
        zf = self.where.get(name)
        return zf.read(name) if zf else None

    def slice(self, zone):
        b = self.read(zone, f"z/{zone}/slice.json")
        return json.loads(b) if b else None


# ------------------------------------------------------------------ the zones' small files
def fetch_small(zone, asset_id, cache):
    """Scene, small json, material files and terrain textures of a zone zip under cache/<zone>/levels/<zone>/; returns
    the zip's [(name, size, crc)]."""
    out = os.path.join(cache, zone)
    inv_p = os.path.join(out, "inventory.json")
    if os.path.exists(os.path.join(out, "done_small")):
        return json.load(open(inv_p))
    zf = zipremote.open_zip(asset_id)
    pre = f"levels/{zone}/"
    inv = [[i.filename, i.file_size, i.CRC] for i in zf.infolist() if not i.filename.endswith("/")]
    want = [n for n, _, _ in inv if n.startswith((pre + "main/", pre + "art/terrains/"))
            or n.endswith("materials.json") or n[len(pre):] in SMALL or n == f"{pre}{zone}_preview.jpg"]
    zipremote.extract(zf, want, out)
    with open(inv_p, "w") as f:
        json.dump(inv, f)
    open(os.path.join(out, "done_small"), "w").write("1")
    return inv


def shared_wanted(zones, invs, shapes):
    """{zone: [zip names]}: the files of the level copied once (copy_shared), each from the first zone of the plan that
    has it; the zones' shapes, scene, forest, terrain and per-zone files are not."""
    seen, out = {}, collections.defaultdict(list)
    other = collections.defaultdict(list)
    for z in zones:
        pre = f"levels/{z}/"
        for n, _, crc in invs[z]:
            rel = n[len(pre):]
            if (rel.startswith(("main/", "forest/", "art/terrains/")) or "/" + rel in shapes[z] or rel in SMALL
                    or rel in region.SKIP_FILES or rel.endswith((".ter", ".jpg", "materials.json"))
                    or rel.startswith(region.SKIP_MARKS)):
                continue
            if rel in seen:
                if seen[rel] != crc and rel.endswith((".png", ".dds")):
                    other[rel].append(z)
                continue
            seen[rel] = crc
            out[z].append(n)
    for rel, zs in sorted(other.items()):        # zone_names.py gives what a zone draws itself a name of its content
        log("warning: picture", rel, "is another one in", " ".join(zs[:6]), f"({len(zs)} zones): drawn as in the first")
    return out


def fetch_shared(zone, asset_id, names, cache):
    out = os.path.join(cache, zone)
    if os.path.exists(os.path.join(out, "done_shared")):
        return 0
    zf = zipremote.open_zip(asset_id)
    zipremote.extract(zf, names, out)
    open(os.path.join(out, "done_shared"), "w").write("1")
    return len(names)


def static_shapes(dst, sl):
    """Copies every zone shape the base scene names (z/<zone>/...) to static/<zone>/... and points the scene at it."""
    pat = re.compile(r'"(/levels/%s/z/(ti_[m0-9]+_[m0-9]+)/([^"]+\.c?dae))"' % LEVEL)
    copied, n = {}, 0
    for dp, _, fs in os.walk(os.path.join(dst, "main")):
        for f in fs:
            if not f.endswith(".json"):
                continue
            p = os.path.join(dp, f)
            text = open(p, encoding="utf-8").read()

            def sub(m):
                path, zone, rest = m.group(1), m.group(2), m.group(3)
                if path not in copied:
                    b = sl.read(zone, f"z/{zone}/{rest}")
                    if b is None:
                        copied[path] = None
                    else:
                        out = os.path.join(dst, "static", zone, *rest.split("/"))
                        os.makedirs(os.path.dirname(out), exist_ok=True)
                        with wopen(out, "wb") as fo:
                            fo.write(b)
                        copied[path] = f"/levels/{LEVEL}/static/{zone}/{rest}"
                return '"%s"' % copied[path] if copied[path] else m.group(0)
            new = pat.sub(sub, text)
            if new != text:
                n += 1
                with wopen(p, "w") as fo:
                    fo.write(new)
    return {"shapes": sum(1 for v in copied.values() if v), "missing": sum(1 for v in copied.values() if not v),
            "files": n}


def level_shapes(zone, cache):
    """The level paths of the zone's own shapes, relative to its level ("/art/shapes/...")."""
    sc = blocks.scene_files(os.path.join(cache, zone, "levels", zone))
    pre = f"/levels/{zone}"
    return {o["shapeName"][len(pre):] for objs in sc.values() for o in objs
            if o.get("class") == "TSStatic" and str(o.get("shapeName", "")).startswith(pre + "/")}


# ------------------------------------------------------------------ the scene's Lua-made parts
def split_scene(kept):
    """(scene, ai, sounds): the scene without the AI DecalRoads and the SFX emitters; the AI roads as [(group name,
    object)]; the emitters as objects. Every AI road went into main/ and was deleted again at the start by stream.lua
    (AI_MAP false, the default) after map.lua had built a 1.1 GB AI map from them; 4,343 looping emitters stood in the
    scene all over Ticino."""
    scene, ai, sounds = {}, [], []
    for path, objs in kept.items():
        rest = []
        for o in objs:
            if region_net.is_ai(o):
                ai.append((path.rsplit("/", 1)[-1], o))
            elif o.get("class") == "SFXEmitter":
                sounds.append(o)
            else:
                rest.append(o)
        if rest:
            scene[path] = rest
    return scene, ai, sounds


def mend_materials(dst):
    """The dirt roads' materials of zones mounted before 2026-12-28 evening get the calm tone picture (dirt_tone.mend_tone): the zones stay as they are."""
    sys.path.insert(0, os.path.join(HERE, "..", "pipeline"))
    import dirt_tone
    n = 0
    for f in sorted(glob.glob(os.path.join(dst, "**", "*.materials.json"), recursive=True)):
        with open(f, encoding="utf-8") as h:
            mats = json.load(h)
        k = dirt_tone.mend_tone(mats)
        if k:
            with wopen(f, "w", encoding="utf-8") as h:
                json.dump(mats, h, indent=1)
            n += k
    return n


def lake_of(o):
    """The lake a small lake's block belongs to: ti_0_0_Laghetto05 of ti_0_0_Laghetto05_01."""
    return o["name"].rsplit("_", 1)[0]


def split_rivers(scene):
    """The River objects and the small lakes' WaterBlocks taken out of the scene: {(class, radius): [objects]}."""
    small = [o for objs in scene.values() for o in objs if o.get("class") == "WaterBlock" and region.SMALL_LAKE in str(o.get("name", ""))]
    area = {}
    for o in small:
        area[lake_of(o)] = area.get(lake_of(o), 0.0) + o["scale"][0] * o["scale"][1]
    ponds, out = {id(o) for o in small}, {}
    for path, objs in scene.items():
        rest = []
        for o in objs:
            if o.get("class") == "River":
                wide = float(np.median([n[3] for n in o["nodes"]])) >= RIVER_WIDE
                out.setdefault(("River", RIVER_WIDE_RADIUS if wide else RIVER_RADIUS), []).append(o)
            elif id(o) in ponds:
                out.setdefault(("WaterBlock", LAKE_RADIUS if area[lake_of(o)] >= LAKE_AREA else POND_RADIUS), []).append(o)
            else:
                rest.append(o)
        scene[path] = rest
    return out


def write_rivers(split, path):
    """rivers.json: {sets: [{class, radius, fields (what all of the set have alike), rows [the rest of each, by name]}]}. A River's position is
    its first node, a WaterBlock's is written."""
    sets, names = [], []
    for (cls, radius), objs in sorted(split.items()):
        out = ("class", "persistentId", "__parent") + (("position",) if cls == "River" else ())
        rows = [{k: v for k, v in o.items() if k not in out} for o in objs]
        own = ("name", "nodes", "position", "scale")
        fields = {k: v for k, v in rows[0].items() if k not in own and all(r.get(k) == v for r in rows)} if len(rows) > 1 else {}
        rows = sorted(({k: v for k, v in r.items() if k not in fields} for r in rows), key=lambda r: r["name"])
        names += [r["name"] for r in rows]
        sets.append({"class": cls, "radius": radius, "fields": fields, "rows": rows})
    if len(set(names)) < len(names):
        raise ValueError("two waters of one name: rivers.lua finds them by it")
    with wopen(path, "w") as f:
        json.dump({"sets": sets}, f, separators=(",", ":"))
    return {"%s %d m" % (s["class"], s["radius"]): len(s["rows"]) for s in sets}


def write_ai_roads(ai, path):
    """ai/roads.json: one road a line, sorted by name (deterministic), as the scene had it without persistentId
    (the cut pieces of one road shared theirs: 47 ids twice), __parent and position (node 0); "g" its group; node
    values to 0.1 mm (some zones wrote 15 digits; equal points stay equal)."""
    rows = []
    for g, o in ai:
        r = {k: v for k, v in o.items() if k not in ("persistentId", "__parent", "position", "class")}
        r["g"] = g
        r["nodes"] = [[round(float(v), 4) for v in n] for n in r["nodes"]]
        rows.append(r)
    rows.sort(key=lambda r: (r.get("name", ""), r["g"], json.dumps(r["nodes"][:1])))
    with wopen(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, separators=(",", ":")) + "\n")
    return {"roads": len(rows), "nodes": sum(len(r["nodes"]) for r in rows)}


def write_sounds(sounds, path, radius=SOUND_RADIUS):
    """sounds.json: {radius, events, fields, points [[x, y, z, event index, volume]]} sorted by position."""
    events = sorted({o["track"] for o in sounds if o.get("track")})
    idx = {e: i for i, e in enumerate(events)}
    fields = {}
    for k in SOUND_FIELDS:
        vals = {json.dumps(o.get(k)) for o in sounds if k in o}
        if len(vals) == 1:
            fields[k] = sounds[0][k]
        elif vals:
            log("WARNING sound field", k, "differs between emitters: left to the event's default")
    pts = sorted([round(float(o["position"][0]), 2), round(float(o["position"][1]), 2),
                  round(float(o["position"][2]), 2), idx[o["track"]], round(float(o.get("volume", 1.0)), 3)]
                 for o in sounds if o.get("track"))
    with wopen(path, "w") as f:
        json.dump({"radius": radius, "events": events, "fields": fields, "points": pts}, f, separators=(",", ":"))
    return {"emitters": len(pts), "events": len(events)}


# ------------------------------------------------------------------ main
def tone_window_greys(wm, wdir):
    """The light greys of the terrain window (asphalt 166, the concrete under the houses 156) toned down as the far
    ground's (farlod.tone_grey): until a town's objects are made (minutes in Lugano after a jump) its bare ground was
    a pale patch like snow from the air, much lighter than the far ground beyond it (PC photos from San Salvatore,
    547c25a). Each such window base texture (art/terrains/w/) is scaled to the toned colour, and its streamed map
    leaves stream.json baseTextures (it is one colour anyway): the window's map and the helper take the flat colour
    (baseFlat, the mean of the texture). Returns {texture key: (old mean, new mean)}."""
    from PIL import Image
    toned = {}
    for m in wm.values():
        if m.get("class") != "TerrainMaterial" or not m.get("baseColorBaseTex"):
            continue
        key = os.path.splitext(os.path.basename(m["baseColorBaseTex"]))[0]
        p = os.path.join(wdir, key + ".png")
        if key in toned or not os.path.isfile(p):
            continue
        img = np.asarray(Image.open(p).convert("RGB"), np.float64)
        mean = img.reshape(-1, 3).mean(0)
        new = farlod.tone_grey(mean)
        if new is None:
            continue
        out = np.clip(np.round(img * (new / np.maximum(mean, 1.0))), 0, 255).astype(np.uint8)
        with wopen(p, "wb") as f:
            Image.fromarray(out).save(f, "PNG")
        toned[key] = ([round(float(v)) for v in mean], [round(float(v)) for v in new])
    log("window base colours toned down like the far ground's:", toned)
    return toned


def slices_ground(sl, origin, tile_m, ground_types, cores):
    """spawns.Ground over the slices: their collision cells and tree tiles, read as they are asked for. cores: {zone: its core
    (x0, y0, x1, y1)}."""
    cm, (x0, y0) = collision.CELL_M, origin

    def zone_at(x, y):
        return next((z for z, c in cores.items() if c[0] <= x < c[2] and c[1] <= y < c[3]), None)

    def cell(i, j):
        z = zone_at(x0 + (i + 0.5) * cm, y0 + (j + 0.5) * cm)
        b = sl.read(z, f"col/c_{i}_{j}.bin") if z else None
        return [] if not b else [(ground_types[g], P, T) for g, P, T in collision.read_cell(b, x0 + i * cm, y0 + j * cm)]

    def tree(cx, cy):
        z = zone_at(x0 + (cx + 0.5) * tile_m, y0 + (cy + 0.5) * tile_m)
        b = sl.read(z, f"tiles/t_{cx}_{cy}.trees.json") if z else None
        return [r[1:4] for r in json.loads(b)] if b else []

    g = spawn_fix.Ground(cell, (x0, y0), cm, tree, tile_m)
    g.zone_at = zone_at
    return g


def free_spawns(kept, ground, log=log):
    """Every spawn point of the scene onto a free lane (spawns.py), with the slices' collision cells and tree tiles
    read round them (the cells of the spawns' own 3 x 3 first, a thread per zone). Returns spawns.relocate's report."""
    objs = [o for lst in kept.values() for o in lst]
    sps = [o for o in objs if o.get("class") == "SpawnSphere"]
    roads = [o for o in objs if o.get("class") == "DecalRoad" and o.get("nodes")]
    cm = ground.cm
    by_zone = collections.defaultdict(set)
    for o in sps:
        x, y = o["position"][0], o["position"][1]
        i, j = int(math.floor((x - ground.ox) / cm)), int(math.floor((y - ground.oy) / cm))
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                by_zone[ground.zone_at(ground.ox + (i + di + 0.5) * cm, ground.oy + (j + dj + 0.5) * cm)].add((i + di, j + dj))
    with ThreadPoolExecutor(8) as ex:
        list(ex.map(lambda ks: [ground._cell(i, j) for i, j in sorted(ks)], by_zone.values()))
    rep = spawn_fix.relocate(sps, roads, ground, log=log)
    rep["cells_read"], rep["tree_tiles_read"] = len(ground.cache), len(ground.tcache)
    return rep


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True)
    ap.add_argument("--slices", help="folder with <zone>/levels/ticino/ of every slice (default: release ticino-all)")
    ap.add_argument("--zones", nargs="*", help="only these zones of the plan (a test)")
    ap.add_argument("--cache", default=os.path.join(os.environ.get("TMPDIR", "/tmp"), "ticino_base_cache"))
    ap.add_argument("--dist", help="pack the base into <dist>/ticino_base_<n>.zip")
    ap.add_argument("--plan", default=PLAN)
    ap.add_argument("--png-emissive", action="store_true",
                    help="leave the sign atlases and lit windows as PNG, as before 2026-12-23 (to compare in the game)")
    a = ap.parse_args()
    t0 = time.time()
    plan = json.load(open(a.plan))
    grid = blocks.Zone(json.load(open(region.GRID_CFG)))
    Z0, MAXH, layers = float(plan["z0"]), float(plan["maxHeight"]), plan["layers"]
    zones = [z for z in plan["zones"] if not a.zones or z in a.zones]

    sl = Slices(a.slices)
    slices = {}
    for z in zones:
        d = sl.slice(z)
        if d is None:
            log("no slice of", z, ": left out")
        else:
            slices[z] = d
    zones = [z for z in zones if z in slices]
    log(len(zones), "zones with a slice")

    src_ids = region_plan.zone_assets(region_plan.zones_tags())
    cache = os.path.join(a.cache, "src")
    with ThreadPoolExecutor(8) as ex:
        invs = dict(zip(zones, ex.map(lambda z: fetch_small(z, src_ids[z + ".zip"], cache), zones)))
    shapes = {z: level_shapes(z, cache) for z in zones}
    want = shared_wanted(zones, invs, shapes)
    with ThreadPoolExecutor(8) as ex:
        n = sum(ex.map(lambda z: fetch_shared(z, src_ids[z + ".zip"], want[z], cache), zones))
    log("zone files read: small of", len(zones), "zones, shared", n, "files", "(%.0f s)" % (time.time() - t0))

    srcs = [region.Src(z, os.path.join(cache, z), grid, light=True) for z in zones]
    dst = os.path.join(a.out, "levels", LEVEL)
    for d in ("main", "ai", "art", "blocks", "far", "col", "z", "tiles", farlod.DIR, fartrees.DIR, farbld.DIR):
        shutil.rmtree(os.path.join(dst, d), ignore_errors=True)

    kept_by_zone, roads, stats = [], [], collections.Counter()
    for s in srcs:
        kept = {}
        region.stream_zone(grid, s, dst, {}, kept, stats, roads, shapes=False)
        kept_by_zone.append(kept)
    report = region.net_report(srcs, roads)
    for path, o, z, _, _ in roads:
        kept_by_zone[zones.index(z)].setdefault(path, []).append(o)
    log("scene objects:", dict(stats))

    item_data = {}
    for s in srcs:
        p = os.path.join(s.dir, "art", "forest", "managedItemData.json")
        if os.path.exists(p):
            for k, v in json.load(open(p)).items():
                if k not in item_data:
                    item_data[k] = json.loads(json.dumps(v).replace(s.prefix, f"/levels/{LEVEL}/"))
    missing = [t for t in plan["forestTypes"] if t not in item_data]
    if missing:
        log("WARNING forest types without item data:", missing)
    with wopen(os.path.join(dst, "art", "forest", "managedItemData.json"), "w") as f:
        json.dump(item_data, f, indent=1)

    region.copy_shared(srcs, dst, {})
    report.update(region.write_spots(
        srcs, dst, {o.get("name") for kept in kept_by_zone for objs in kept.values() for o in objs}))
    with wopen(os.path.join(a.out, "region_report.json"), "w") as f:
        json.dump(report, f, indent=1)
    with wopen(os.path.join(dst, "col", "col.materials.json"), "w") as f:
        json.dump(collision.materials(plan["groundTypes"]), f, indent=1)
    blocks.bng.write_materials(os.path.join(dst, "far", "far.materials.json"), [blocks.far_material()])

    # stream.json and the warm-up list: the slices' lists together
    tiles, ftiles, far, cells, shp, base_keys = {}, {}, [], [], set(), set()
    owner = {}
    for z in zones:
        d = slices[z]
        assert (d["z0"], d["maxHeight"], d["layers"]) == (Z0, MAXH, len(layers)), f"slice of {z} made with another plan"
        tiles.update(d["tiles"])
        ftiles.update(d["forestTiles"])
        far += d["far"]
        cells += d["colCells"]
        shp.update(d["warmupShapes"])
        base_keys.update(d["baseTextures"])
        for k in d["blocks"]:
            owner[k] = z
    base_keys = sorted(base_keys)
    # the warm-up lists per zone: all Ticino's shapes at 0.1 s each would take hours; warmup.lua takes the zones near
    # the car (stream.json zoneCores)
    for z in zones:
        with wopen(os.path.join(dst, "warmup", z + ".json"), "w") as f:
            json.dump(slices[z]["warmupShapes"], f)

    mats, frm = region.terrain_mats(srcs, layers)
    wm = region.window_materials(grid, mats, frm, set(base_keys), os.path.join(dst, "art", "terrains", "w"),
                                 px=min(grid.W, STREAM_WINDOW) // grid.SPP)
    toned = tone_window_greys(wm, os.path.join(dst, "art", "terrains", "w"))
    base_keys = [k for k in base_keys if k not in toned]
    with wopen(os.path.join(dst, "art", "terrains", "main.materials.json"), "w") as f:
        json.dump(wm, f, indent=1)

    kept = region.merge_kept(kept_by_zone)
    # the spawn points on a free lane, facing along it (Lugano's stood in a pedestrian square by a house wall)
    ground_at = slices_ground(sl, (grid.x0, grid.y0), grid.cell_m, plan["groundTypes"], {s.name: s.core for s in srcs})
    spawn_rep = free_spawns(kept, ground_at)
    with wopen(os.path.join(a.out, "spawn_report.json"), "w") as f:
        json.dump(spawn_rep, f, indent=1)
    s0 = next((s for s in srcs if s.name == START_ZONE), srcs[0])
    info = json.load(open(os.path.join(s0.dir, "info.json")))
    spawns = [o for objs in kept.values() for o in objs if o.get("class") == "SpawnSphere"]
    # the places made by hand: a spawn point each, the first of them the level's start (spots.py). Not among `spawns`: they
    # have names of their own
    sights, sight_spawns = spots.install([o for objs in kept.values() for o in objs if region_net.is_ai(o)], ground_at,
                                         lambda x, y: ground_at.zone_at(x, y) is not None, log=log)
    want_sp = f"{s0.name}_{info.get('defaultSpawnPointName')}"
    first = [o for o in sight_spawns if o["name"] == spots.PREFIX + spots.DEFAULT]
    first += [o for o in spawns if o.get("name") == want_sp]
    sp = next(iter(first + [o for o in spawns if o["name"].startswith(s0.name)] + spawns), None)
    sx, sy = (sp["position"][0], sp["position"][1]) if sp else ((s0.core[0] + s0.core[2]) / 2,
                                                                 (s0.core[1] + s0.core[3]) / 2)
    wx, wy = grid.window_for(sx, sy)
    # the start window's blocks, from their slices (not packed: the slices carry them)
    tmp_blocks = os.path.join(a.cache, "start_blocks")
    os.makedirs(tmp_blocks, exist_ok=True)
    B = grid.B
    for by in range(wy // B, (wy + grid.W - 1) // B + 1):
        for bx in range(wx // B, (wx + grid.W - 1) // B + 1):
            z = owner.get(f"{bx}_{by}")
            data = sl.read(z, f"blocks/terrain/t_{bx}_{by}.bin") if z else None
            if data:
                with open(os.path.join(tmp_blocks, f"t_{bx}_{by}.bin"), "wb") as f:
                    f.write(data)
    with wopen(os.path.join(dst, "start.ter"), "wb") as f:
        f.write(blocks.window_ter(grid, tmp_blocks, 0, wx, wy, layers))
    tb_new = dict(s0.tb)
    tb_new.pop("persistentId", None)
    tb_new["position"] = [grid.x0 + wx * grid.sq, grid.y0 + wy * grid.sq, Z0]
    tb_new["maxHeight"] = MAXH
    tb_new["terrainFile"] = f"/levels/{LEVEL}/start.ter"
    tb_new["materialTextureSet"] = LEVEL + "TerrainMaterialTextureSet"
    blocks.bng.write_terrain_json(os.path.join(dst, "start.terrain.json"), LEVEL, "start", grid.W, layers)
    # the far ground (also the coarse levels' source, farlod below) tells the lakes' carved bed from dry low ground: the
    # zones' WaterBlocks of every lake laid again on one lattice at one level (lines across the lake at the core edges)
    tile_m = grid.C * grid.sq
    ground = farlod.read_slices(sl, zones, sorted(far), tile_m)
    log("lakes on one lattice:", region.unify_water(kept, lambda x, y: ground.heights(x, y, [grid.x0, grid.y0])))
    # the hill climbs and rally stages (races.py): the missions, a spawn point at every start (after free_spawns: the
    # game starts the race on this very spot)
    race_list, race_spawns = races.install(a.out, [o for objs in kept.values() for o in objs if region_net.is_ai(o)], zones,
                                           log=log)
    kept.setdefault("MissionGroup/PlayerDropPoints", []).extend(race_spawns + sight_spawns)
    scene, ai, sounds = split_scene(kept)
    log("AI roads out of the scene:", write_ai_roads(ai, os.path.join(dst, *AI_FILE.split("/"))))
    log("roads of the traffic in squares:", json.dumps(traffic_cells.build(os.path.join(dst, *AI_FILE.split("/")),
                                                                           os.path.join(dst, "ai", "cells"))))
    log("sound emitters out of the scene:", write_sounds(sounds, os.path.join(dst, SOUNDS_FILE)))
    log("rivers out of the scene:", write_rivers(split_rivers(scene), os.path.join(dst, RIVERS_FILE)), "in it:",
        sum(o.get("class") in ("River", "WaterBlock") for objs in scene.values() for o in objs))
    region.write_scene(scene, dst, tb_new)

    info["title"] = "Ticino"
    info["description"] = "All of Canton Ticino streamed round the car (%d zones)." % len(zones)
    info["size"] = [grid.W, grid.W]
    # the zones' info.json is the Malcantone's (2026-12-22: "12 x 12 km, 13 villages", Lake Lugano biome)
    info["features"] = "Real 1:1 scale, LiDAR terrain, all of Canton Ticino (%d zones) streamed round the car" % len(zones)
    info["biome"] = "Ticino: lakes, valleys, chestnut and beech woods, Alpine passes"
    info["roads"] = "Motorways, cantonal and village roads, mountain passes, forest roads"
    if sp:
        info["defaultSpawnPointName"] = sp["name"]
    # the spawn points by their real places (swissNAMES3D), sorted by name: every zone called its route points
    # spawn_magliaso / _mid / _pura (worldmap.spawn_names)
    settlements = worldmap.fetch_settlements(os.path.join(a.cache, "names"))
    spawn_labels = worldmap.spawn_names(spawns, settlements)
    places = worldmap.places_of(spawns, spawn_labels, settlements)
    info["spawnPoints"] = spots.info_entries(sights, dst)
    info["spawnPoints"] += [{"objectname": p["name"], "translationId": p["label"]} for p in places]
    info["spawnPoints"] += [{"objectname": e["spawn"], "translationId": e["name"]} for e in race_list]
    with wopen(os.path.join(a.out, "spawn_names.json"), "w", encoding="utf-8") as f:
        json.dump({p["name"]: p["label"] for p in places}, f, indent=1, ensure_ascii=False)
    info["previews"] = []
    pv = os.path.join(s0.dir, s0.level + "_preview.jpg")
    if os.path.isfile(pv):
        with open(pv, "rb") as fi, wopen(os.path.join(dst, f"{LEVEL}_preview.jpg"), "wb") as fo:
            fo.write(fi.read())
        info["previews"] = [f"{LEVEL}_preview.jpg"]
    with wopen(os.path.join(dst, "info.json"), "w", encoding="utf-8") as f:
        json.dump(info, f, indent=2, ensure_ascii=False)

    # the shared shapes compiled to .cdae as the slices expect (dae2cdae.compilable), and the scene's references to
    # the shapes the slices compiled under z/<zone>/ (static groups: landmarks) pointed at the .cdae
    dae2cdae.compile_level(dst, f"/levels/{LEVEL}", workers=4, log=log)
    zkept = {z: set(slices[z]["cdae"]["kept"]) for z in zones if slices[z].get("cdae")}

    def zpath(p):
        parts = p.split("/")
        if len(parts) > 4 and parts[1:4] == ["levels", LEVEL, "z"] and parts[4] in zkept and p not in zkept[parts[4]]:
            return p[:-4] + ".cdae"
        return None
    log("scene references to compiled zone shapes:", dae2cdae.rewrite_refs(dst, zpath))

    # the scene's static objects (landmarks: the Monte Lema cable car) that name a zone's own shape under z/<zone>/:
    # in server mode no zone file is there when the level loads ("Could not open .../cableway_ropes.cdae", PC
    # 2026-11-01). Those few shapes are copied into the base (static/<zone>/...) and the scene names the copy.
    log("scene shapes copied into the base:", static_shapes(dst, sl))

    # the Ticino map of the M key (worldmap.py, ui/ui-vue/mods/ticino): the far ground's colours and the AI roads
    worldmap.build(ground.H, ground.C, grid.x0 + ground.cx0 * tile_m, grid.y0 + ground.cy0 * tile_m, tile_m / farlod.K,
                   worldmap.roads_of([o for objs in kept.values() for o in objs]), os.path.join(dst, worldmap.DIR),
                   places, races.map_entries(race_list), *spots.map_entries(sights),
                   water=[o for objs in kept.values() for o in objs if o.get("class") == "WaterBlock"])
    races.previews(a.out, race_list, os.path.join(dst, worldmap.DIR))
    # the HUD minimap's roads (ticino/minimap.lua): the stock minimap draws the game's AI map, kept empty by the streamer
    worldmap.minimap_roads([o for objs in kept.values() for o in objs], os.path.join(dst, worldmap.DIR, worldmap.MINI_FILE))
    # where the car lands when the player touches any point of that map
    landings.install([o for objs in kept.values() for o in objs if region_net.is_ai(o)], os.path.join(dst, worldmap.DIR), log=log)
    # the far ground of the villages: under the buildings the colour round them (the far houses stand there), the light
    # greys toned down (the footprints spread by the 12 m vertices and the orthophoto's roofs and paving were pale
    # patches like rock or snow on every village from the air)
    log("far ground: samples under buildings filled, light greys toned down: %d, %d" % farlod.fill_buildings(ground))
    # the far ground's coarse levels to the horizon (farlod.py): ~110 MB of the base, from the slices' far tiles
    far_lod = farlod.build(ground, os.path.join(dst, farlod.DIR))
    # level 0: the far tiles themselves again from the same grid with the far ground's normals (farlod.build_fine, ~1.1
    # GB zipped, its own part of the base): the slices' far tiles lean their border normals 45 degrees, a grid of thin
    # dark lines over the plain and the lake from the air (PC photos from San Salvatore, 2026-11-01)
    far_fine = farlod.build_fine(ground, os.path.join(dst, farlod.DIR), workers=4)
    if len(far_fine) != len(far):
        log("far level 0: %d of the %d far tiles (the rest have no square)" % (len(far_fine), len(far)))
    # the woods beyond the streamed Forest as static far-tree tiles (fartrees.py), from the slices' tree tiles: a canopy
    # surface standing on the far ground's own grid (the trees' heights over it)
    far_trees, far_trees2 = fartrees.build(fartrees.read_slices(sl, zones), plan["forestTypes"], [grid.x0, grid.y0],
                                           tile_m, os.path.join(dst, fartrees.DIR), level=LEVEL, workers=4,
                                           ground=ground)
    # the houses beyond the streamed buildings as static far-house tiles and blocks (farbld.py), made from the slices'
    # own building shapes, so a far house is the house the car finds when it gets there; coarser levels (3, 6 and 12 km
    # blocks of cell boxes) to the view distance, every box stood on the far ground levels the game draws under it
    far_bld, far_bld2, far_bld_l = farbld.build(farbld.read_slices(sl, zones), [grid.x0, grid.y0], tile_m,
                                                os.path.join(dst, farbld.DIR), farbld.texture_means(dst), workers=4,
                                                ground=ground)

    stream = {
        "version": 2, "zone": "ticino:%d zones" % len(zones), "level": LEVEL,
        "origin": [grid.x0, grid.y0], "square": grid.sq, "z0": Z0, "maxHeight": MAXH,
        "block": grid.B, "cell": grid.C, "window": grid.W, "basePx": grid.SPP,
        "blocksPerSide": 0, "materials": layers,
        "baseTextures": base_keys,
        "baseMaterials": [[k, m["internalName"], os.path.splitext(os.path.basename(m["baseColorBaseTex"]))[0]]
                          for k, m in mats.items() if m.get("class") == "TerrainMaterial"
                          and os.path.splitext(os.path.basename(m["baseColorBaseTex"]))[0] in base_keys],
        "baseSizeUnit": grid.cfg.get("base_size_unit", "samples"),
        "baseFlat": blocks.base_flat(wm, os.path.join(dst, "art", "terrains", "w")),
        "tiles": tiles, "forestTiles": ftiles, "forestTypes": plan["forestTypes"],
        "forestNear": [i for i, t in enumerate(plan["forestTypes"]) if region.near_type(t)],
        "far": sorted(far_fine or far), "farRadius": int(grid.cfg.get("far_radius", 16)), "farLod": far_lod,
        "farFine": farlod.DIR + "/l0_%d_%d.cdae" if far_fine else None,
        "farTrees": far_trees,
        "farTrees2": far_trees2, "farTrees2Tiles": fartrees.L2_TILES,
        "farBld": far_bld, "farBld2": far_bld2, "farBld2Tiles": farbld.L2_TILES,
        "farBldL": {str(k): v for k, v in sorted(far_bld_l.items())},
        "collisionRadius": int(grid.cfg.get("collision_radius", 1)),
        "colCell": blocks.collision_cell_m(), "colCells": sorted(cells),
        "colGroundTypes": plan["groundTypes"], "colPieceTris": blocks.collision_piece_tris(),
        "colRadius": int(grid.cfg.get("col_radius", 1)),
        "maxRadius": max(int(v["radius"]) for v in grid.cfg["groups"].values()),
        "start": [wx, wy], "zones": zones,
        "zoneCores": {s.name: [round(v, 3) for v in s.core] for s in srcs},
    }
    with wopen(os.path.join(dst, "stream.json"), "w") as f:
        json.dump(stream, f, separators=(",", ":"))
    log("base of %d zones: %d spawn points, %d tiles, %d forest tiles, %d far cells, %d collision cells, %d warm-up "
        "shapes in %.0f s" % (len(zones), len(spawns), len(tiles), len(ftiles), len(far), len(cells), len(shp),
                              time.time() - t0))
    log("dirt road materials with the calm tone picture: %d" % mend_materials(dst))
    # the houses' textures as DDS: a 4096 px PNG atlas cost ~250 ms in the frame its first house was made
    import textures_dds
    textures_dds.convert_level(dst, LEVEL, log=log, emissive=not a.png_emissive)
    keep, keep_b = textures_dds.keep_materials(dst, LEVEL)
    with wopen(os.path.join(dst, "keep_mats.json"), "w") as f:
        json.dump(keep, f)
    roll = textures_dds.roll_materials(dst, LEVEL)
    with wopen(os.path.join(dst, "roll_mats.json"), "w") as f:
        json.dump(roll, f)
    import warmshape
    warmshape.write(dst, log=log)
    log("sign textures loaded ahead of their shapes: %d materials" % len(roll))
    log("large textures kept loaded: %d materials, %.0f MB" % (len(keep), keep_b / 1e6))
    if a.dist:
        import package
        import pack_region
        # the base in parts whose bytes depend only on their files (pack_region.pack_fixed): 1 the scene, the Lua, the
        # map, textures and the rest; 2 the far ground (farlod, levels 0-5); 3 the far trees; 4 the far houses. A base
        # rebuilt for its Lua changes part 1 alone (~0.3 GB), and the installer keeps the parts that did not change
        os.makedirs(a.dist, exist_ok=True)
        log("shapes with rounded normals:", pack_region.round_shapes(
            [p for p, _ in package.entries(a.out) if p.startswith(os.path.join(a.out, ""))]))
        kinds = {farlod.DIR: 2, fartrees.DIR: 3, farbld.DIR: 4}
        parts = collections.defaultdict(list)
        for p, n in package.entries(a.out):
            seg = n.split("/")
            parts[kinds.get(seg[2], 1) if len(seg) > 3 and seg[:2] == ["levels", LEVEL] else 1].append((p, n))
        for k in sorted(parts):
            pack_region.pack_fixed(parts[k], os.path.join(a.dist, "ticino_base_%d.zip" % k))


if __name__ == "__main__":
    main()
