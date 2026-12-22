"""The map in two layers: a far copy of every shape always loaded, the full shape only round the car (2026-12-21).

michi, 2026-12-21: about 16 GB of RAM; trimming alone may not get there, "loading the map in pieces around the car: do
that". This step prepares the files; lua/ge/extensions/magliaso/stream.lua loads and unloads them while driving.

- SPLIT: a shape of two or more detail levels, none of whose objects collides, gets <name>_far.cdae: its coarsest level
  alone, at its own size, geometry bit for bit. The object of the scene draws that one from now on (named mgs_<n>), and
  the original object goes into the tile files stream/t_<i>_<j>.json, to be made when the car is near.
- WHOLE: a shape of one level without collision goes to the tile files as it is. Without the Lua it would be missing,
  so only where it saves WHOLE_SAVE bytes, and never what a driver would miss (KEEP: rivers, road paint, railway).
- The near shape is the ORIGINAL SHAPE, coarsest level included, not only the finer levels. The game changes level at a
  size in PIXELS (screen height and field of view), the Lua loads at a distance in metres, MARGIN before. A near shape
  that ended where the coarsest level begins would draw nothing in that margin while its far copy is hidden: a ring of
  holes round the car, 300 m wide. With its coarsest level the near shape is right at every resolution; the price is
  the coarsest level of the shapes round the car, twice in memory ("near_mb_coarsest" of the report).
- PIECES: the loader cannot share one shape between two frames, so a near file over PIECE bytes is cut into
  <name>_<k>_near.cdae: the same detail sizes, bounds and radius (all pieces change level together, where the original
  did), each a part of the triangles of every level. The original file, drawn by nothing any more, is removed.
- Only what pays: the bytes in memory, averaged over the road network, must fall by SPLIT_SAVE (WHOLE_SAVE) a shape.
- Always loaded, untouched: every object that collides ("Collision Mesh" shapes of perf_collision.py too), one-level
  shapes whose collision is such a twin (without the Lua one would drive into something invisible), shapes over
  BIG m of radius, objects with a name (scripts look for them), the game's own shapes, shapes the Forest uses too.
- No be:reloadCollision is ever needed: nothing that comes or goes collides.

Files, all under levels/<level>/stream:
  index.json      {"version", "cell", "margin", "rmax": largest "u", "objects": n, "tiles": {"i_j": entries}}
  t_<i>_<j>.json  [{"n": name of the far object or null, "s": near shapeName, or the list of its pieces, "p": position,
                  "m": rotationMatrix, "k": scale (both only when the object has them), "c": centre of the bounds in
                  the world, "r": load distance (m, camera to c), "u": unload distance, "f": the other fields}]
  tile (i, j) = floor(c / CELL), from the origin of the world.
Beside levels/: the loader itself (LUA, from beamng/mod).

PIX_K is the distance the detail sizes were MADE for, not the one the game draws at. In game a 20 m far tree of radius
11.4 m changed at 8,000 px 8 m away and was still a mesh at 600 px 150 m away (far_trees.py; mesh quality not noted):
5,600 to 7,900, not 1,000. So the game keeps the finer levels several times farther than planned. The loader does not
copy that (the shapes round the car would be 2-3 GB of files); it goes by what can be seen: with MARGIN, the far copies
of skin, roads, walls and buildings are within one true pixel of the finest level (1440 lines, 65 degrees) on 98 % or
more of their surface when they take over; the vines and the car body houses lose posts and railings. The loader makes
the distances longer with the screen height and the Mesh Quality of the game (twice as long on Ultra).

Runs last, after perf_clean, perf_collision, perf_models, perf_distance and perf_far. Works on a level without them:
what still collides with its drawn mesh then stays whole. Idempotent: art/perf_stream.json marks a level that had it.
Alone: python perf_stream.py LEVELROOT [REPORT.json]
"""
import glob, json, math, os, re, shutil, sys, time
import numpy as np
import cdae
from config import LEVEL_NAME

PIX_K = 1000.0               # px of 1 m at 1 m (optimize_level.PIX_K)
CELL = 384                   # m, a tile file: the grid of the merged shapes
MARGIN = 300                 # m before the coarsest level takes over: 9 s at 120 km/h
HYST = 100                   # m further than the load distance before a shape goes
BIG = 768.0                  # m of radius: map-wide, always loaded
SPLIT_SAVE = 32 << 10        # bytes a split shape must save on average (it costs one more object to make and delete)
WHOLE_SAVE = 256 << 10       # bytes a one-level shape must save on average
KEEP = re.compile(r"/(water|railway)/|/roads/(markings|parking_paint|stop_paint)")    # one level: never streamed
ROAD_STEP = 50.0             # m between the places on the roads the averages are taken at
PIECE = 2 << 20              # bytes of one near file: more is cut (inflating alone took 4-5 ms a MB here)
FAR = "_far.cdae"
NEAR = "_%d_near.cdae"
NAME = "mgs_%d"
MARK = "art/perf_stream.json"
MOD = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mod")
LUA = ("lua/ge/extensions/magliaso/stream.lua", "lua/ge/extensions/magliaso/THIRD_PARTY_stream.txt",
       "scripts/magliaso_stream/modScript.lua")
OWN = ("class", "persistentId", "position", "rotationMatrix", "scale", "shapeName", "__parent")


def level_dir(root):
    return root if os.path.isdir(os.path.join(root, "main")) else os.path.join(root, "levels", LEVEL_NAME)


def _write(path, data):
    """A new file in the place of the old one: the level may be a hard-linked copy (cp -al)."""
    with open(path + ".tmp", "wb") as f:
        f.write(data)
    os.replace(path + ".tmp", path)


def install(lv):
    """The loader beside levels/ (package.py zips lua/ and scripts/ with the level, as for radars.py)."""
    data = {}
    for r in LUA:                                # all read before the first is written
        with open(os.path.join(MOD, r), "rb") as f:
            data[r] = f.read()
    root = os.path.dirname(os.path.dirname(os.path.abspath(lv)))
    for r, b in data.items():
        os.makedirs(os.path.dirname(os.path.join(root, r)), exist_ok=True)
        _write(os.path.join(root, r), b)


def rel(o):
    """The path of the object's shape inside the level, or None (a shape of the game)."""
    s = (o.get("shapeName") or "").lstrip("/")
    pre = f"levels/{LEVEL_NAME}/"
    return s[len(pre):] if s.startswith(pre) else None


def road_points(objs):
    """(n, 2) places on the AI roads, one a ROAD_STEP square."""
    pts = set()
    for o in objs:
        if o.get("class") != "DecalRoad" or float(o.get("drivability", 1) or 0) <= 0:
            continue
        n = [p[:2] for p in o.get("nodes") or []]
        for a, b in zip(n, n[1:]):
            k = int(math.dist(a, b) / ROAD_STEP) + 1
            for i in range(k + 1):
                pts.add(tuple(int(round((a[c] + (b[c] - a[c]) * i / k) / ROAD_STEP)) for c in (0, 1)))
    return np.array(sorted(pts), float).reshape(-1, 2) * ROAD_STEP


def sizes(d):
    """The pixel sizes of the drawn levels, finest first, or None for a shape far_shape() cannot cut."""
    det = np.frombuffer(d["details"][2], "<i4").reshape(-1, 13)
    size = np.frombuffer(d["details"][2], "<f4").reshape(-1, 13)[:, 3]
    seen = size > 0
    if d["subShapeFirstNode"][0] != 1 or (det[seen, 1] != 0).any() or d["triggers"][0]:
        return None
    if any(m["type"] == 0 and (m["parentMesh"] != -1 or m["numFrames"] != 1) for m in d["meshes"]):
        return None
    return sorted((float(s) for s in size[seen]), reverse=True)


def _with_meshes(d, meshes):
    """d with other meshes and only the materials they use, renumbered."""
    meshes = list(meshes)
    used = sorted({int(f) & cdae.PRIM_MATERIAL_MASK for m in meshes if m["type"] == 0
                   for _, _, f in cdae.mesh_arrays(m)["primitives"] if not int(f) & cdae.PRIM_NO_MATERIAL})
    new = np.zeros(len(d["materials"]) + 1, np.int64)
    new[used] = np.arange(len(used))
    for i, m in enumerate(meshes):
        if m["type"] != 0:
            continue
        p = cdae.mesh_arrays(m)["primitives"].astype(np.int64)
        has = (p[:, 2] & cdae.PRIM_NO_MATERIAL) == 0
        k = p[:, 2] & cdae.PRIM_MATERIAL_MASK
        p[has, 2] = (p[has, 2] - k[has]) | new[k[has]]
        meshes[i] = dict(m, primitives=(m["primitives"][0], 12, p.astype("<i4").tobytes()))
    mats = []
    for n, k in enumerate(used):                 # reflectanceMap: the material's own index, as the engine writes it
        m = d["materials"][k]
        mats.append(dict(m, reflectanceMap=n if m["reflectanceMap"] == k else m["reflectanceMap"]))
    return dict(d, meshes=meshes, materials=mats)


def far_shape(d):
    """The decoded shape with its coarsest drawn level only: same bounds and radius (the game takes the size on screen
    from them), same detail size, meshes untouched but for the numbers of their materials (only those used stay)."""
    det = np.frombuffer(d["details"][2], "<i4").reshape(-1, 13)
    size = np.frombuffer(d["details"][2], "<f4").reshape(-1, 13)[:, 3]
    row = min((i for i in range(len(size)) if size[i] > 0), key=lambda i: size[i])
    level = int(det[row, 2])
    one = det[row:row + 1].copy()
    one[0, 2] = 0
    objs = np.frombuffer(d["objects"][2], "<i4").reshape(-1, 6).copy()
    meshes = [d["meshes"][int(o[2]) + level] if level < o[1] else {"type": 4} for o in objs]
    objs[:, 1], objs[:, 2] = 1, np.arange(len(objs))
    return dict(_with_meshes(d, meshes), details=(1, 52, one.tobytes()), objects=(len(objs), 24, objs.tobytes()),
                smallestVisibleSize=float(size[row]), smallestVisibleDL=0)


def _part(m, k, n):
    """Part k of n of a mesh: its triangles in their order, with the vertices they use."""
    a = cdae.mesh_arrays(m)
    P = a["primitives"].astype(np.int64)
    if (P[:, 2] & ~(cdae.PRIM_MATERIAL_MASK | cdae.PRIM_NO_MATERIAL) != cdae.PRIM_INDEXED).any() or (P[:, 1] % 3).any():
        raise cdae.CdaeError("not indexed triangles")
    tri = np.r_[0, np.cumsum(P[:, 1] // 3)]
    lo, hi = tri[-1] * k // n, tri[-1] * (k + 1) // n
    idx, prim, at = [], [], 0
    for (s, _, f), t0, t1 in zip(P, tri, tri[1:]):
        x, y = max(lo, t0), min(hi, t1)
        if y > x:
            idx.append(a["indices"][s + 3 * (x - t0):s + 3 * (y - t0)])
            prim.append((at, 3 * (y - x), f))
            at += 3 * (y - x)
    if not idx:
        return {"type": 4}
    v, idx = np.unique(np.concatenate(idx), return_inverse=True)
    out = dict(m, vertsPerFrame=len(v), primitives=(len(prim), 12, np.array(prim, "<i4").tobytes()),
               indices=(len(idx), 4, idx.reshape(-1).astype("<u4").tobytes()))
    for c in cdae.MESH_VECTORS:
        count, size, data = m[c]
        if c not in ("primitives", "indices") and count:
            if count != m["vertsPerFrame"]:
                raise cdae.CdaeError("not one %s a vertex" % c)
            out[c] = (len(v), size, np.frombuffer(data, "u1").reshape(count, size)[v].tobytes())
    return out


def pieces(d, n):
    """The decoded shape cut in n: everything as it was but the triangles, a part of each mesh of each level in each."""
    for k in range(n):
        yield _with_meshes(d, [m if m["type"] else _part(m, k, n) for m in d["meshes"]])


def centre(d, o):
    """The centre of the shape's bounds in the world; the ROWS of rotationMatrix are the shape's axes."""
    c = np.asarray(d["center"], float) * np.asarray(o.get("scale", [1, 1, 1]), float)
    if o.get("rotationMatrix"):
        c = c @ np.asarray(o["rotationMatrix"], float).reshape(3, 3)
    return c + np.asarray(o.get("position", [0, 0, 0]), float)


def _q(a):
    return {"median": round(float(np.median(a)), 1), "p95": round(float(np.percentile(a, 95)), 1),
            "max": round(float(a.max()), 1)} if len(a) else {}


def stream_step(root, report=None, workers=1):
    t0 = time.time()
    lv = level_dir(root)
    if os.path.exists(os.path.join(lv, MARK)):
        print("perf_stream: already run on this level (%s): nothing done" % MARK, flush=True)
        return {"skipped": "already run"}
    items = {}
    for f in sorted(glob.glob(f"{lv}/main/**/items.level.json", recursive=True)):
        with open(f, encoding="utf-8") as h:
            items[f] = [json.loads(x) for x in h if x.strip()]
    pts = road_points([o for v in items.values() for o in v])
    forest = ""
    for f in glob.glob(f"{lv}/art/forest/**/*.json", recursive=True):
        with open(f, encoding="utf-8") as h:
            forest += h.read().lower()
    uses = {}
    for v in items.values():
        for o in v:
            if o.get("class") == "TSStatic" and rel(o):
                uses.setdefault(rel(o), []).append(o)
    if any(r.endswith(FAR) for r in uses):
        raise RuntimeError("perf_stream: a run on this level stopped half way (%s in the scene, no %s): "
                           "start again from a clean copy" % (FAR, MARK))
    names = {o.get("name") for v in items.values() for o in v}
    place = {tuple(p): i for i, p in enumerate((pts / ROAD_STEP).astype(int).tolist())}
    pair = np.array([(i, place[q]) for (x, y), i in place.items()
                     for q in ((x + 8, y), (x - 8, y), (x, y + 8), (x, y - 8)) if q in place], int)   # places one tile apart
    pair = pair.reshape(-1, 2)
    near, coarse, n_near = np.zeros(len(pts)), np.zeros(len(pts)), np.zeros(len(pts))
    come, n_come = np.zeros(len(pair)), np.zeros(len(pair))
    gone, largest = [], 0
    st = dict(split=0, whole=0, cut=0, pieces=0, objects=0, shapes=len(uses), left=dict.fromkeys(
        ("collides", "named", "forest", "missing", "unreadable", "map_wide", "kept", "no_gain"), 0))
    kept_b, far_b, orig_b, split_b, whole_b = 0, 0, 0, 0, 0
    entries, change = {}, {}                                          # id(object) -> what becomes of it
    for r in sorted(uses):
        path = os.path.join(lv, r)
        if not os.path.exists(path):
            st["left"]["missing"] += 1
            continue
        n = os.path.getsize(path)
        orig_b += n
        why = None
        if any(o.get("collisionType") != "None" for o in uses[r]) or not r.endswith(".cdae"):
            why = "collides"
        elif any(o.get("name") or o.get("internalName") for o in uses[r]):
            why = "named"
        elif r.lower() in forest:
            why = "forest"
        twin = r[:-5] + "_col.cdae" in uses
        if not why:
            try:
                d = cdae.read(path)
                s = sizes(d)
            except cdae.CdaeError:
                s = None
            rad = [d["radius"] * max(map(abs, o.get("scale", [1, 1, 1]))) for o in uses[r]] if s else []
            why = "unreadable" if not s else "map_wide" if max(rad) > BIG else None
        if not why:
            two = len(s) > 1
            why = "kept" if not two and (twin or KEEP.search("/" + r)) else None
        if not why:
            data = cdae.encode_raw(far_shape(d)) if two else b""
            C = [centre(d, o) for o in uses[r]]
            R = [math.ceil(k * PIX_K / s[-2 if two else -1]) + MARGIN for k in rad]
            inn = np.zeros((len(C), len(pts)), bool)
            for i, (c, x) in enumerate(zip(C, R)):
                inn[i] = np.hypot(pts[:, 0] - c[0], pts[:, 1] - c[1]) < x
            one = inn.any(0)
            save = n - len(data) - n * (float(one.mean()) if len(pts) else 1.0)
            why = "no_gain" if save < (SPLIT_SAVE if two else WHOLE_SAVE) else None
        shapes = ["/levels/%s/%s" % (LEVEL_NAME, r)]
        if not why and n > PIECE:
            try:
                cut = [cdae.encode_raw(x) for x in pieces(d, math.ceil(n / PIECE))]
            except cdae.CdaeError:
                cut = []                         # loaded whole
            if cut:
                shapes = [shapes[0][:-5] + NEAR % k for k in range(1, len(cut) + 1)]
                for k, b in enumerate(cut, 1):
                    _write(path[:-5] + NEAR % k, b)
                gone.append(path)
                n = sum(map(len, cut))
                largest = max(largest, max(map(len, cut)))
                st["cut"] += 1
                st["pieces"] += len(cut)
            del cut
        if not why:
            largest = max(largest, n if len(shapes) == 1 else 0)
        if why:
            st["left"][why] += 1
            kept_b += n
            continue
        near += one * n
        coarse += one * len(data)
        n_near += inn.sum(0)
        if len(pair):
            new = one[pair[:, 1]] & ~one[pair[:, 0]]
            come += new * n
            n_come += (inn[:, pair[:, 1]] & ~inn[:, pair[:, 0]]).sum(0)
        st["split" if two else "whole"] += 1
        if two:
            split_b += n
            far_b += len(data)
            _write(path[:-5] + FAR, data)
        else:
            whole_b += n
        for o, c, x in zip(uses[r], C, R):
            e = {"n": None, "s": shapes[0] if len(shapes) == 1 else shapes, "p": o.get("position", [0, 0, 0])}
            if two:
                while NAME % st["objects"] in names:
                    st["objects"] += 1
                e["n"] = NAME % st["objects"]
            st["objects"] += 1
            if o.get("rotationMatrix"):
                e["m"] = o["rotationMatrix"]
            if o.get("scale"):
                e["k"] = o["scale"]
            e.update(c=[round(float(v), 2) for v in c], r=x, u=x + HYST,
                     f={k: v for k, v in o.items() if k not in OWN})
            entries.setdefault((math.floor(e["c"][0] / CELL), math.floor(e["c"][1] / CELL)), []).append(e)
            change[id(o)] = dict(o, name=e["n"], shapeName=o["shapeName"][:-5] + FAR) if two else None
    base = os.path.join(lv, "stream")
    if os.path.isdir(base):
        shutil.rmtree(base)                      # of a run that stopped half way
    os.makedirs(base)
    everything = [e for v in entries.values() for e in v]
    for (i, j), v in sorted(entries.items()):
        _write(f"{base}/t_{i}_{j}.json", json.dumps(v, separators=(",", ":")).encode())
    _write(f"{base}/index.json", json.dumps({
        "version": 1, "cell": CELL, "margin": MARGIN, "rmax": max((e["u"] for e in everything), default=0),
        "objects": len(everything), "tiles": {f"{i}_{j}": len(v) for (i, j), v in sorted(entries.items())}},
        separators=(",", ":")).encode())
    install(lv)
    for f, v in items.items():                   # last: until here the level is as it was
        if any(id(o) in change for o in v):
            new = [change.get(id(o), o) for o in v]
            _write(f, "".join(json.dumps(o, separators=(",", ":"), ensure_ascii=False) + "\n"
                              for o in new if o is not None).encode())
    for f in gone:                               # its pieces are drawn now
        os.remove(f)
    mb = 1e6
    st.update(largest_near_mb=round(largest / mb, 2),
              objects=len(everything), tiles=len(entries), rmax=max((e["u"] for e in everything), default=0),
              mb_before=round(orig_b / mb, 1), mb_always=round((kept_b + far_b) / mb, 1),
              mb_always_kept=round(kept_b / mb, 1), mb_always_far=round(far_b / mb, 1),
              mb_streamed=round((split_b + whole_b) / mb, 1), mb_streamed_whole=round(whole_b / mb, 1),
              road_places=len(pts), near_mb=_q(near / mb), near_mb_coarsest=_q(coarse / mb), near_objects=_q(n_near),
              resident_mb=_q((near + kept_b + far_b) / mb), tile_step_mb=_q(come / mb), tile_step_objects=_q(n_come))
    st["seconds"] = round(time.time() - t0)
    _write(os.path.join(lv, MARK), json.dumps(st, indent=1).encode())
    print("perf_stream:", json.dumps(st), flush=True)
    if report:
        _write(report, json.dumps(st, indent=1).encode())
    return st


if __name__ == "__main__":
    stream_step(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
