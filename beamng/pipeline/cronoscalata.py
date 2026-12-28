"""The hill climb level: the Magliaso - Pura time trial alone, as a small level of its own (2026-12-22).

michi, 2026-12-22: "fai livello solo della magliasina che avvii dal launcher. Della cronoscalata", "con tempi sempre
sincronizzabili". So the level is CUT from a released map (the folder of its unpacked zips), not built again:

- TERRAIN: a 4096 x 4096 window of the 8192 x 8192 heightmap (1.5 m a sample, 6.1 km a side) round the road, bit for
  bit, the TerrainBlock moved by the window's offset. World coordinates stay as they are, so the time trial, its
  checkpoints and every object keep their positions: the mission is a copy, and a time driven here is a time of the
  same route for the leaderboards (the server checks route id, splits and checkpoint gaps, not the level).
- DETAIL: every object, forest item, light, sound, parking spot, signal, radar and AI road within CORRIDOR m of the
  road of the race (the line of stream/races.json, 188 points), measured from the edge of its bounds. Far-tree
  imposters (far_*) stay on the whole window, the horizon backdrop and the lake stay whole: from the top hairpins the
  valley and the mountains are there, the villages beyond the corridor are not.
- AI roads are cut at the corridor (pieces of two nodes or more; the first keeps the name).
- The streamed shapes (stream/, perf_stream.py): an entry stays when its far copy stays; races.json keeps the hill
  climb only.
- Only the shape files still used are copied (hard links when possible); text files are rewritten with the new level
  folder. The scripts of the mod (time trial recorder, stream, radars) are copied under their own names
  (lua/ge/extensions/mngcrono/...), with the new level, so both maps can be in mods together and each script set
  works on its own level only.
- Only the hill climb mission (001-Magliaso_Pura) is copied, with the same id: the recorder writes route
  "001-Magliaso_Pura" to settings/magliasina/tempi.json as on the big map, and the launcher sends it.

Alone: python cronoscalata.py SRC_ROOT OUT_ROOT [--corridor 1200] [--report REPORT.json]
SRC_ROOT holds levels/magliaso_pura (both zips of a release unpacked into it), gameplay/, lua/, scripts/.
"""
import argparse, glob, json, math, os, re, shutil, struct, sys, time, uuid
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cdae  # noqa: E402

SRC_LEVEL = "magliaso_pura"
LEVEL = "magliasina_cronoscalata"
MOD = "mngcrono"                      # lua/ge/extensions/<MOD>/..., scripts/<MOD>_<x>/modScript.lua
RACE = "001-Magliaso_Pura"
CORRIDOR = 1200.0                     # m from the road of the race to the edge of an object's bounds
WINDOW = 4096                         # heightmap samples of the cut terrain (a power of two)
GRID = 4.0                            # m, cells of the distance grid
BIG = 768.0                           # m of radius: map-wide shapes (backdrop), kept when they touch the window
FAR_FOREST = re.compile(r"^far_")     # forest files kept on the whole window
TITLE = "Cronoscalata Magliaso - Pura (MagliasinaNG)"
DESCRIPTION = ("The hill climb of MagliasinaNG on its own: the Cantonale from Magliaso up to Pura and the valley of "
               "the Magliasina, from the full Malcantone map, cut down to load fast. Same road, same checkpoints: "
               "times go to the same leaderboards as the full map. Sources: (c) swisstopo; Canton Ticino cadastral "
               "survey; Federal Register of Buildings; (c) OpenStreetMap contributors (ODbL); Copernicus DEM GLO-30 "
               "(c) DLR e.V. / Airbus.")
TEXT_EXT = (".json", ".cs", ".txt", ".md", ".dae", ".lua")

# Every time trial of the map as a level of its own (michi 2026-12-22: "metti anche le altre cronoscalate"). Each gets
# its own level folder AND its own script folder: two of these zips in mods at once must not share a file path, or the
# game mounts one zip's tempi.lua (with the other level in it) for both.
RACES = {
    "001-Magliaso_Pura": ("magliasina_cronoscalata", "mngcrono", "Cronoscalata Magliaso - Pura",
                          "the Cantonale from Magliaso up to Pura and the valley of the Magliasina"),
    "002-Penudria": ("magliasina_crono_penudria", "mngcrono2", "Cronoscalata della Penudria",
                     "the climb of the Penudria from Gravesano to Arosio"),
    "003-Astano_Banco": ("magliasina_crono_astano", "mngcrono3", "Tornanti Astano - Banco",
                         "the hairpins from Astano down to Banco"),
    "004-Giro_villaggi": ("magliasina_crono_villaggi", "mngcrono4", "Giro dei villaggi Novaggio - Miglieglia - Breno",
                          "the village roads from Novaggio through Miglieglia to Breno"),
    "005-Prova_speciale_Aranno": ("magliasina_rally_aranno", "mngcrono5", "Prova speciale Novaggio - Breno - Aranno",
                                  "the rally special stage from Novaggio through Breno to Aranno"),
}
SPAWN = "spawn_start"                 # every level gets a spawn point on the start of its race, the default one


def configure(race):
    """Point the module at one race of RACES (LEVEL, MOD, RACE, TITLE, DESCRIPTION)."""
    global LEVEL, MOD, RACE, TITLE, DESCRIPTION
    if race not in RACES:
        raise SystemExit("unknown race %s (known: %s)" % (race, ", ".join(RACES)))
    LEVEL, MOD, name, what = RACES[race]
    RACE = race
    TITLE = name + " (MagliasinaNG)"
    DESCRIPTION = ("A time trial of MagliasinaNG on its own: " + what + ", from the full Malcantone map, cut down to "
                   "load fast. Same road, same checkpoints: times go to the same leaderboards as the full map. "
                   "Sources: (c) swisstopo; Canton Ticino cadastral survey; Federal Register of Buildings; "
                   "(c) OpenStreetMap contributors (ODbL); Copernicus DEM GLO-30 (c) DLR e.V. / Airbus.")


def add_mission(src, mission_dir):
    """A mission the released map does not have yet (005 was merged after v3.6): copy it into the unpacked source and
    write its road into stream/races.json the way the build does (perf_race), so the cut finds both."""
    rid = os.path.basename(mission_dir.rstrip("/"))
    dst = os.path.join(src, "gameplay", "missions", SRC_LEVEL, "timeTrial", rid)
    if not os.path.isdir(dst):
        shutil.copytree(mission_dir, dst)
    with open(os.path.join(src, "levels", SRC_LEVEL, "stream", "races.json"), encoding="utf-8") as f:
        if SRC_LEVEL + "/timeTrial/" + rid in json.load(f)["races"]:
            return False
    import perf_race
    perf_race.race_step(src)
    return True


# ------------------------------------------------------------------ geometry
class Area:
    """Which points and discs are kept: the terrain window and a distance grid to the road of the race."""

    def __init__(self, line, box, corridor):
        self.line = np.asarray(line, float)[:, :2]
        self.box = box                                     # x0, y0, x1, y1 (world)
        self.corridor = corridor
        nx = int(math.ceil((box[2] - box[0]) / GRID))
        ny = int(math.ceil((box[3] - box[1]) / GRID))
        xs = box[0] + (np.arange(nx) + 0.5) * GRID
        ys = box[1] + (np.arange(ny) + 0.5) * GRID
        best = np.full((ny, nx), np.inf, np.float32)
        X, Y = np.meshgrid(xs.astype(np.float32), ys.astype(np.float32))
        for a, b in zip(self.line[:-1], self.line[1:]):
            ab = b - a
            L = float(ab @ ab)
            if L == 0:
                continue
            t = np.clip(((X - a[0]) * ab[0] + (Y - a[1]) * ab[1]) / L, 0, 1)
            d = np.hypot(X - (a[0] + t * ab[0]), Y - (a[1] + t * ab[1]))
            np.minimum(best, d, out=best)
        self.dist = best
        self.nx, self.ny = nx, ny

    def inside(self, x, y, r=0.0):
        x, y, r = np.asarray(x, float), np.asarray(y, float), np.asarray(r, float)
        b = self.box
        return (x + r > b[0]) & (x - r < b[2]) & (y + r > b[1]) & (y - r < b[3])

    def distance(self, x, y):
        x, y = np.asarray(x, float), np.asarray(y, float)
        i = np.clip(((x - self.box[0]) / GRID).astype(np.int64), 0, self.nx - 1)
        j = np.clip(((y - self.box[1]) / GRID).astype(np.int64), 0, self.ny - 1)
        d = self.dist[j, i].astype(float)
        # outside the window the grid's edge is no answer: add the distance to the window
        dx = np.maximum(np.maximum(self.box[0] - x, x - self.box[2]), 0)
        dy = np.maximum(np.maximum(self.box[1] - y, y - self.box[3]), 0)
        return d + np.hypot(dx, dy)

    def keep(self, x, y, r=0.0):
        r = np.asarray(r, float)
        return self.inside(x, y, r) & (self.distance(x, y) - r < self.corridor)


# ------------------------------------------------------------------ files
def ndjson(path):
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)


def write_ndjson(path, objs):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for o in objs:
            f.write(json.dumps(o, separators=(",", ":")) + "\n")


def write_json(path, d, indent=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(d, f, indent=indent, separators=None if indent else (",", ":"))


def relevel(text):
    """Paths and ids of the source level in a text, for the new level."""
    text = text.replace("levels/" + SRC_LEVEL + "/", "levels/" + LEVEL + "/")
    text = text.replace("missions/" + SRC_LEVEL + "/", "missions/" + LEVEL + "/")
    text = text.replace('"' + SRC_LEVEL + "/timeTrial/", '"' + LEVEL + "/timeTrial/")
    return text


def place(src, dst):
    """dst gets src's bytes: rewritten if text that names the old level, else a hard link (a copy across disks)."""
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.exists(dst):
        os.remove(dst)
    if src.lower().endswith(TEXT_EXT):
        with open(src, "rb") as f:
            b = f.read()
        try:
            t = b.decode("utf-8")
        except UnicodeDecodeError:
            t = None
        if t is not None and SRC_LEVEL in t:
            with open(dst, "w", encoding="utf-8", newline="") as f:
                f.write(relevel(t))
            return
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def shape_head(path):
    """radius, centre and bounds of a .cdae (its first bytes only)."""
    with open(path, "rb") as f:
        b = f.read(4096)
    _, hsize = struct.unpack_from("<II", b)
    header, end = cdae.unpack_one(b, 8)
    s = cdae._Stream(b, end)
    s.float(); s.int()
    r = s.float(); s.float()
    c = s.floats(3)
    return float(r), [float(v) for v in c]


def world_centre(c, o):
    c = np.asarray(c, float) * np.asarray(o.get("scale", [1, 1, 1]), float)
    if o.get("rotationMatrix"):
        c = c @ np.asarray(o["rotationMatrix"], float).reshape(3, 3)
    return c + np.asarray(o.get("position", [0, 0, 0]), float)


def max_scale(o):
    s = o.get("scale", [1, 1, 1])
    return max(abs(float(v)) for v in (s if isinstance(s, list) else [s, s, s]))


def plant_shapes(slv):
    """The level's own shapes of the forest items (undergrowth, far trees): only the forest's item data names them."""
    items = json.load(open(os.path.join(slv, "art", "forest", "managedItemData.json")))
    return {v["shapeFile"] for v in items.values() if v.get("shapeFile", "").startswith("/levels/" + SRC_LEVEL + "/")}


# ------------------------------------------------------------------ the cut
def copy_scripts(src, out):
    """The scripts of the mod, under their own names."""
    for f in glob.glob(os.path.join(src, "lua", "ge", "extensions", "magliaso", "*.lua")):
        name = os.path.basename(f)
        with open(f, encoding="utf-8") as fh:
            t = fh.read()
        t2 = re.sub(r'local LEVEL = "%s"' % SRC_LEVEL, 'local LEVEL = "%s"' % LEVEL, t)
        if t2 == t and name != "gomme.lua":     # (that one names every level of ours itself)
            raise SystemExit("no LEVEL line in " + f)
        t2 = re.sub(r'"magliaso_(stream|tempi|radar|gomme)"', r'"%s_\1"' % MOD, t2)
        dst = os.path.join(out, "lua", "ge", "extensions", MOD, name)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, "w", encoding="utf-8", newline="") as fh:
            fh.write(t2)
    for f in glob.glob(os.path.join(src, "lua", "ge", "extensions", "magliaso", "*.txt")):
        place(f, os.path.join(out, "lua", "ge", "extensions", MOD, os.path.basename(f)))
    for f in glob.glob(os.path.join(src, "scripts", "magliaso_*", "modScript.lua")):
        part = os.path.basename(os.path.dirname(f))[len("magliaso_"):]
        with open(f, encoding="utf-8") as fh:
            t = fh.read().replace("magliaso_" + part, MOD + "_" + part)
        dst = os.path.join(out, "scripts", MOD + "_" + part, "modScript.lua")
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, "w", encoding="utf-8", newline="") as fh:
            fh.write(t)
    # (the half of gomme.lua that runs inside the vehicles)
    for f in glob.glob(os.path.join(src, "lua", "vehicle", "extensions", "magliaso", "*.lua")):
        place(f, os.path.join(out, "lua", "vehicle", "extensions", MOD, os.path.basename(f)))


def cut(src, out, corridor=CORRIDOR, report=None, race=None, mission=None):
    if race:
        configure(race)
    if mission:
        add_mission(src, mission)
    t0 = time.time()
    slv = os.path.join(src, "levels", SRC_LEVEL)
    olv = os.path.join(out, "levels", LEVEL)
    if os.path.exists(out) and os.listdir(out):
        raise SystemExit(f"{out} is not empty")
    os.makedirs(olv, exist_ok=True)
    rep = {"level": LEVEL, "race": RACE, "mod": MOD, "corridor_m": corridor}

    def srcpath(p):                       # "/levels/magliaso_pura/x" -> file in src
        return os.path.join(src, p.lstrip("/"))

    def outpath(p):
        return os.path.join(out, relevel(p.lstrip("/")))

    # --- the road of the race and the terrain window
    races = json.load(open(os.path.join(slv, "stream", "races.json")))
    rkey = SRC_LEVEL + "/timeTrial/" + RACE
    line = np.asarray(races["races"][rkey]["line"], float)
    mission = os.path.join(src, "gameplay", "missions", SRC_LEVEL, "timeTrial", RACE)
    race = json.load(open(os.path.join(mission, "race.race.json")))
    pts = [p["pos"] for p in race["pathnodes"]] + [p["pos"] for p in race["startPositions"]]
    line_all = np.vstack([line[:, :3], np.asarray(pts, float)[:, :3]])

    tjson = json.load(open(os.path.join(slv, "theTerrain.terrain.json")))
    terr = None
    for f in glob.glob(os.path.join(slv, "main", "**", "items.level.json"), recursive=True):
        for o in ndjson(f):
            if o["class"] == "TerrainBlock":
                terr = o
    sq = float(terr["squareSize"])
    px, py = float(terr["position"][0]), float(terr["position"][1])
    ter = os.path.join(slv, "theTerrain.ter")
    with open(ter, "rb") as f:
        ver = f.read(1)[0]
        n = struct.unpack("<I", f.read(4))[0]
    lo, hi = line_all[:, :2].min(0), line_all[:, :2].max(0)
    mid = (lo + hi) / 2
    x0 = int(round((mid[0] - px) / sq)) - WINDOW // 2
    y0 = int(round((mid[1] - py) / sq)) - WINDOW // 2
    x0 = min(max(x0, 0), n - WINDOW)
    y0 = min(max(y0, 0), n - WINDOW)
    box = (px + x0 * sq, py + y0 * sq, px + (x0 + WINDOW - 1) * sq, py + (y0 + WINDOW - 1) * sq)
    if not (box[0] + corridor < lo[0] and hi[0] < box[2] - corridor and box[1] + corridor < lo[1]
            and hi[1] < box[3] - corridor):
        print("warning: the corridor reaches past the terrain window", file=sys.stderr)
    area = Area(line[:, :3], box, corridor)
    rep["window"] = {"x0": x0, "y0": y0, "size": WINDOW, "box": [round(v, 1) for v in box]}

    # terrain: heightmap and layer map, same version and material list
    hmap = np.memmap(ter, dtype="<u2", mode="r", offset=5, shape=(n, n))
    lmap = np.memmap(ter, dtype="u1", mode="r", offset=5 + 2 * n * n, shape=(n, n))
    with open(ter, "rb") as f:
        f.seek(5 + 3 * n * n)
        tail = f.read()
    with open(os.path.join(olv, "theTerrain.ter"), "wb") as f:
        f.write(bytes([ver]) + struct.pack("<I", WINDOW))
        f.write(np.ascontiguousarray(hmap[y0:y0 + WINDOW, x0:x0 + WINDOW]).astype("<u2").tobytes())
        f.write(np.ascontiguousarray(lmap[y0:y0 + WINDOW, x0:x0 + WINDOW]).tobytes())
        f.write(tail)
    tjson["heightMapSize"] = WINDOW * WINDOW
    tjson["layerMapSize"] = WINDOW * WINDOW
    write_json(os.path.join(olv, "theTerrain.terrain.json"), json.loads(relevel(json.dumps(tjson))), indent=2)

    # --- scene objects
    heads = {}

    def head(shape):
        if shape not in heads:
            p = srcpath(shape)
            alt = re.sub(r"\.dae$", ".cdae", p)
            try:
                heads[shape] = shape_head(p if p.endswith(".cdae") and os.path.exists(p) else alt)
            except Exception:   # unreadable or not a shape: placed by position
                heads[shape] = None
        return heads[shape]

    shapes = set()
    kept_names = set()
    counts = {}
    always = {"ScatterSky", "TimeOfDay", "LevelInfo", "CloudLayer", "Forest", "ForestWindEmitter", "GroundCover",
              "SimGroup"}

    def keep_obj(o):
        c = o["class"]
        if c in always:
            return [o]
        if c == "TerrainBlock":
            o = dict(o)
            o["position"] = [box[0], box[1], terr["position"][2]]
            return [o]
        if c == "WaterBlock":
            p, s = o.get("position", [0, 0, 0]), o.get("scale", [1, 1, 1])
            r = math.hypot(s[0], s[1]) / 2
            return [o] if area.inside(p[0], p[1], r) else []
        if c in ("DecalRoad", "River"):
            nodes = np.asarray(o["nodes"], float)
            ok = area.keep(nodes[:, 0], nodes[:, 1], 0.0)
            runs, cur = [], []
            for k, good in enumerate(ok):
                if good:
                    cur.append(k)
                else:
                    if len(cur) >= 2:
                        runs.append(cur)
                    cur = []
            if len(cur) >= 2:
                runs.append(cur)
            res = []
            for m, run in enumerate(runs):
                q = dict(o)
                q["nodes"] = [o["nodes"][k] for k in run]
                q["position"] = q["nodes"][0][:3]
                if m:
                    q["persistentId"] = str(uuid.uuid5(uuid.NAMESPACE_URL, o.get("persistentId", "") + str(m)))
                    if o.get("name"):
                        q["name"] = "%s_c%d" % (o["name"], m)
                res.append(q)
            return res
        if c == "TSStatic":
            shape = o.get("shapeName", "")
            h = head(shape) if shape.startswith("/levels/" + SRC_LEVEL + "/") else None
            if h:
                r = h[0] * max_scale(o)
                w = world_centre(h[1], o)
            else:
                r, w = 0.0, o.get("position", [0, 0, 0])
            good = bool(area.inside(w[0], w[1], r)) if r > BIG else bool(area.keep(w[0], w[1], r))
            if good:
                shapes.add(shape)
                if o.get("name"):
                    kept_names.add(o["name"])
                return [o]
            return []
        p = o.get("position")
        if p is None:
            return [o]
        return [o] if bool(area.keep(p[0], p[1], 0.0)) else []

    for f in sorted(glob.glob(os.path.join(slv, "main", "**", "items.level.json"), recursive=True)):
        objs = []
        for o in ndjson(f):
            got = keep_obj(o)
            cnt = counts.setdefault(o["class"], [0, 0])
            cnt[0] += 1
            cnt[1] += len(got)
            objs.extend(got)
        objs = [json.loads(relevel(json.dumps(o))) for o in objs]
        write_ndjson(os.path.join(olv, os.path.relpath(f, slv)), objs)
    rep["objects"] = {k: {"source": v[0], "kept": v[1]} for k, v in sorted(counts.items())}
    # a spawn point on the race's start position, facing the first checkpoint
    spf = os.path.join(olv, "main", "MissionGroup", "PlayerDropPoints", "items.level.json")
    drops = [o for o in ndjson(spf) if o.get("name") != SPAWN]
    st = race["startPositions"][0]
    for q in race["startPositions"]:
        if q.get("oldId") == race.get("defaultStartPosition"):
            st = q
    sp = np.asarray(st["pos"], float)
    ahead = next((p for p in line[:, :3] if np.hypot(*(p[:2] - sp[:2])) > 8.0), line[-1, :3])
    th = math.atan2(ahead[1] - sp[1], ahead[0] - sp[0])
    c, sn = math.cos(th + math.pi / 2), math.sin(th + math.pi / 2)
    drops.insert(0, {"name": SPAWN, "class": "SpawnSphere", "persistentId": str(uuid.uuid4()),
                     "position": [round(float(sp[0]), 3), round(float(sp[1]), 3), round(float(sp[2]) + 0.6, 3)],
                     "dataBlock": "SpawnSphereMarker", "enabled": "1", "radius": 1,
                     "rotationMatrix": [c, sn, 0, -sn, c, 0, 0, 0, 1], "homingCount": "0", "indoorWeight": "1",
                     "isAIControlled": "0", "lockCount": "0", "outdoorWeight": "1", "sphereWeight": "1",
                     "__parent": "PlayerDropPoints"})
    write_ndjson(spf, drops)
    spawns = {o.get("name") for o in drops}

    # --- forest
    fk = {}
    for f in sorted(glob.glob(os.path.join(slv, "forest", "*.forest4.json"))):
        name = os.path.basename(f)
        items = list(ndjson(f))
        if not items:
            continue
        P = np.asarray([it["pos"] for it in items], float)
        good = area.inside(P[:, 0], P[:, 1]) if FAR_FOREST.match(name) else area.keep(P[:, 0], P[:, 1])
        kept = [it for it, g in zip(items, good) if g]
        fk[name] = [len(items), len(kept)]
        if kept:
            write_ndjson(os.path.join(olv, "forest", name), kept)
    rep["forest"] = {"items": sum(v[0] for v in fk.values()), "kept": sum(v[1] for v in fk.values()),
                     "files": len(fk), "files_kept": sum(1 for v in fk.values() if v[1])}
    plants = plant_shapes(slv)
    shapes |= plants
    rep["forest"]["own_shapes"] = len(plants)

    # --- stream
    sdir = os.path.join(slv, "stream")
    if os.path.isdir(sdir):
        idx = json.load(open(os.path.join(sdir, "index.json")))
        tiles, total = {}, 0
        for key in idx["tiles"]:
            ents = json.load(open(os.path.join(sdir, "t_%s.json" % key)))
            good = []
            for e in ents:
                if e.get("n") is not None:
                    ok = e["n"] in kept_names
                else:
                    ok = bool(area.keep(e["c"][0], e["c"][1], 0.0))
                if ok:
                    good.append(e)
                    for s in (e["s"] if isinstance(e["s"], list) else [e["s"]]):
                        shapes.add(s)
            if good:
                tiles[key] = len(good)
                total += len(good)
                write_json(os.path.join(olv, "stream", "t_%s.json" % key), json.loads(relevel(json.dumps(good))))
        idx["tiles"] = tiles
        idx["objects"] = total
        write_json(os.path.join(olv, "stream", "index.json"), idx)
        r1 = dict(races["races"][rkey])
        r1["near"] = [x for x in r1.get("near", []) if x in kept_names]
        write_json(os.path.join(olv, "stream", "races.json"),
                   {"version": races.get("version", 1), "races": {LEVEL + "/timeTrial/" + RACE: r1}})
        rep["stream"] = {"objects_source": sum(json.load(open(os.path.join(sdir, "index.json")))["tiles"].values()),
                         "objects_kept": total}

    # --- sites, signals, radars, facilities
    cs = json.load(open(os.path.join(slv, "city.sites.json")))
    ps = cs.get("parkingSpots", [])
    cs["parkingSpots"] = [s for s in ps if bool(area.keep(s["pos"][0], s["pos"][1]))]
    rep["parking"] = [len(ps), len(cs["parkingSpots"])]
    write_json(os.path.join(olv, "city.sites.json"), json.loads(relevel(json.dumps(cs))), indent=1)

    sg = json.load(open(os.path.join(slv, "signals.json")))
    inst = sg.get("instances", [])
    sg["instances"] = [s for s in inst if bool(area.keep(s["pos"][0], s["pos"][1]))]
    rep["signals"] = [len(inst), len(sg["instances"])]
    write_json(os.path.join(olv, "signals.json"), sg, indent=1)

    rd = json.load(open(os.path.join(slv, "radars.json")))
    sites = rd.get("sites", [])
    rd["sites"] = [s for s in sites if bool(area.keep(s["gate"][0], s["gate"][1]))]
    rd["level"] = LEVEL
    rep["radars"] = [len(sites), len(rd["sites"])]
    write_json(os.path.join(olv, "radars.json"), json.loads(relevel(json.dumps(rd))), indent=1)

    names_left = set()
    for f in glob.glob(os.path.join(olv, "main", "**", "items.level.json"), recursive=True):
        for o in ndjson(f):
            if o.get("name"):
                names_left.add(o["name"])
    fac = json.load(open(os.path.join(slv, "facilities", "facilities.facilities.json")))
    gs = fac.get("gasStations", [])
    fac["gasStations"] = [g for g in gs if all(a in names_left and b in names_left for a, b in g["pumps"])]
    rep["fuel_stations"] = [len(gs), len(fac["gasStations"])]
    write_json(os.path.join(olv, "facilities", "facilities.facilities.json"), fac, indent=1)
    fs = json.load(open(os.path.join(slv, "facilities.sites.json")))
    zs = fs.get("zones", [])

    def zone_ok(z):
        v = np.asarray([q["pos"] if isinstance(q, dict) else q for q in z.get("vertices", [])], float)
        return len(v) and bool(area.keep(v[:, 0].mean(), v[:, 1].mean()))
    fs["zones"] = [z for z in zs if zone_ok(z)]
    write_json(os.path.join(olv, "facilities.sites.json"), json.loads(relevel(json.dumps(fs))), indent=1)

    # --- info.json
    info = json.load(open(os.path.join(slv, "info.json")))
    info["title"] = TITLE
    info["description"] = DESCRIPTION
    info["size"] = [int(WINDOW * sq), int(WINDOW * sq)]
    info["features"] = RACES[RACE][2] + ", real 1:1 scale, LiDAR terrain"
    info["suitablefor"] = "Time trial, hill climb"
    info["spawnPoints"] = [{"objectname": SPAWN, "translationId": RACES[RACE][2] + ", start",
                            "preview": SPAWN + ".jpg"}] + \
        [s for s in info.get("spawnPoints", []) if s.get("objectname") in spawns and s.get("objectname") != SPAWN]
    info["defaultSpawnPointName"] = SPAWN
    shutil.copyfile(os.path.join(mission, "preview.jpg"), os.path.join(olv, SPAWN + ".jpg"))
    write_json(os.path.join(olv, "info.json"), info, indent=2)
    rep["spawns"] = [s["objectname"] for s in info["spawnPoints"]]

    # --- the other files of the level
    written = set()
    for root, _, files in os.walk(olv):
        for fn in files:
            written.add(os.path.relpath(os.path.join(root, fn), olv))
    used = set()
    for s in shapes:
        if s.startswith("/levels/" + SRC_LEVEL + "/"):
            rel = s[len("/levels/" + SRC_LEVEL + "/"):]
            base = re.sub(r"\.c?dae$", "", rel)
            used.update({base + ".cdae", base + ".dae"})
    spawn_jpgs = {s.get("preview") for s in info["spawnPoints"]}
    copied = skipped = 0
    bytes_shapes = 0
    for root, _, files in os.walk(slv):
        for fn in files:
            p = os.path.join(root, fn)
            rel = os.path.relpath(p, slv)
            if rel in written or rel.startswith(("forest" + os.sep, "stream" + os.sep, "main" + os.sep)):
                continue
            if rel.startswith("art/shapes/") and fn.endswith((".cdae", ".dae")) and rel not in used:
                skipped += 1
                continue
            if re.match(r"spawn_.*\.jpg$", fn) and fn not in spawn_jpgs:
                continue
            place(p, os.path.join(olv, rel))
            copied += 1
            if fn.endswith((".cdae", ".dae")):
                bytes_shapes += os.path.getsize(p)
    rep["files"] = {"copied": copied, "shapes_left_out": skipped, "shape_mb": round(bytes_shapes / 1e6, 1)}

    # --- the mission
    om = os.path.join(out, "gameplay", "missions", LEVEL, "timeTrial", RACE)
    for fn in os.listdir(mission):
        place(os.path.join(mission, fn), os.path.join(om, fn))
    mi = json.load(open(os.path.join(om, "info.json")))
    mi.setdefault("startTrigger", {})["level"] = LEVEL
    write_json(os.path.join(om, "info.json") + ".tmp", mi, indent=1)
    os.replace(os.path.join(om, "info.json") + ".tmp", os.path.join(om, "info.json"))

    copy_scripts(src, out)

    # the same route: what the server checks must not change
    race2 = json.load(open(os.path.join(om, "race.race.json")))
    assert race2["pathnodes"] == race["pathnodes"] and race2["segments"] == race["segments"]

    rep["seconds"] = round(time.time() - t0, 1)
    if report:
        write_json(report, rep, indent=1)
    return rep


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("src")
    ap.add_argument("out")
    ap.add_argument("--corridor", type=float, default=CORRIDOR)
    ap.add_argument("--report")
    ap.add_argument("--race", default=RACE, help="mission id of RACES")
    ap.add_argument("--mission", help="folder of a mission the source map does not have yet")
    a = ap.parse_args()
    rep = cut(a.src, a.out, a.corridor, a.report, a.race, a.mission)
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main()
