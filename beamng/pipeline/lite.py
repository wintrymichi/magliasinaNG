"""A lighter version of the level for PCs with 16 GB of RAM (thread "Creare una versione leggera per 16 GB di RAM",
2026-12-20).

michi: "puoi lavorare ad una versione più leggera della mappa? compatibile con 16GB di ram. Togli qualche dettaglio".
v3.2 measured 26-28 GB of private memory at its peak on DESKTOP-OUPOLOA. The level holds (v3.4, counted on the
release zips): 85 M drawn vertices (terrain skin 31 M, carriageways 17 M, buildings 10 M, walls 6 M, facade relief
6.8 M, vines 4.1 M, road and yard wear 4.6 M), about 31 M collision triangles (carriageways 11.6 M, of which 60 % the
vertical skirts under the asphalt edges; skin 12.5 M; walls 2.9 M; buildings 3 M) and 2.36 M forest items. The
optimisation round of 2026-12-14 showed that collision triangles cost a lot of RAM (skin collision -40 % and the
roof relief without collision were most of 31.1 -> 26.4 GB).

This step makes the "lite" level out of a built one (.cdae shapes, as released since v3.2; it works on the unpacked
release zips). It is a separate product: the full version is never built with it.
- DROP: the small details nobody misses at speed are taken out (TSStatic and their shapes): road and yard wear
  overlays, the facade and roof relief, the house details and extras.
- FAR_ONLY: the vines are drawn with their far level at every distance (dropped whole, the big vineyards above
  Magliaso became bare meadow in the renders).
- ROADS: the carriageway tiles stop colliding with their drawn mesh ("Visible Mesh Final"): a collision shape of
  their own (x_col.cdae, "Collision Mesh", as the skin since v3.2) holds the faces of the finest level without the
  skirts (near vertical faces less than SKIRT_H high whose top is at most SKIRT_GAP over the terrain: the terrain
  catches the wheel there anyway) and without the sloping faces wholly under the terrain (never an up face).
- BUILDINGS: the merged building tiles collide with their far level (vertex clustering on 1.5 m, lod.FAR) instead
  of the drawn one.
- SKIN: the skin's collision is clustered on COL_CELL m (lod: 2 m) beyond ROAD_KEEP m of anything paved, and the
  triangles lying within SKIN_FLAT m of the terrain (the terrain collides there) are dropped away from paved ground.
- FOREST: the verge tufts and tall verge plants are thinned (KEEP_FOREST), spread evenly (hash of the position).
- GROUNDCOVER: every cover keeps GC_RADIUS of its radius and GC_ELEMENTS of its elements (the same density nearby).
Idempotent: writes art/lite.txt and does nothing on a level that has it.
"""
import glob, hashlib, json, os, re, sys, time, uuid
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import cdae
from config import LEVEL_NAME, TER_X0, TER_Y0, TER_SIZE, TER_SQUARE

DROP = (r"roads/road_wear_", r"roads/yard_wear_", r"buildings/relief/", r"buildings/details/",
        r"buildings/extras/")
FAR_ONLY = (r"vineyards/vines_",)   # drawn with their far level only (12 times fewer vertices): the rows stay
ROAD = r"roads/road_m3_"
BUILDINGS = (r"buildings/bld_m3_", r"buildings/bld_[-+]")
SKIN_COL = r"terrain_skin/skin_.*_col\.cdae$"
PAVED = (r"roads/road_m3_", r"roads/sidewalks", r"roads/roundabouts", r"roads/islands")
SKIRT_NZ = 0.3          # |normal z| under this: a vertical face
SKIRT_H = 0.8           # m, a skirt is at most this high
SKIRT_GAP = 0.25        # m, its top at most this over the terrain
BURIED = 0.03           # m, a face whose highest corner is this under the terrain is dropped
COL_CELL = 4.0          # m, skin collision cells away from paved ground
ROAD_KEEP = 3.0         # m from paved ground: the skin collision exact
SKIN_DRAW = r"terrain_skin/skin_[^/]*[0-9]\.cdae$"
SKIN_DRAW_ON = os.environ.get("MAGLIASO_LITE_SKIN", "0") == "1"   # off: with the fringe kept exact it saved only 8 % of the skin vertices
DRAW_CELL = 2.5         # m, clusters of the skin's finest drawn level away from paved ground
DRAW_KEEP = 3.0         # m from paved ground: the drawn skin exact (its foot is cut along the road edge)
FRINGE = "mp_steep_fringe_"
SKIN_FLAT = 0.08        # m, skin collision triangles this close to the terrain (all corners) are dropped
GRID = 2.0              # m, paved raster
KEEP_FOREST = {r"edge_tuft_": 3, r"edge_tall_": 2, r"edge_clump_lawn_": 2}   # keep one item in n
GC_RADIUS = 0.75
GC_ELEMENTS = 0.4
MARK = "art/lite.txt"

H = None
PAVED_R = DRAW_R = None


def _init(h, paved, draw):
    global H, PAVED_R, DRAW_R
    H, PAVED_R, DRAW_R = h, paved, draw


def near(R, W):
    ix = np.clip(((W[:, 0] - TER_X0) / GRID).astype(np.int64), 0, R.shape[1] - 1)
    iy = np.clip(((W[:, 1] - TER_Y0) / GRID).astype(np.int64), 0, R.shape[0] - 1)
    return R[iy, ix]


def read_terrain(lv):
    blk = None
    for f in glob.glob(f"{lv}/main/**/items.level.json", recursive=True):
        for line in open(f):
            if '"TerrainBlock"' in line:
                blk = json.loads(line)
    Z0, MAXH, sq = float(blk["position"][2]), float(blk["maxHeight"]), float(blk["squareSize"])
    with open(f"{lv}/theTerrain.ter", "rb") as f:
        head = f.read(5)
        n = int(np.frombuffer(head[1:5], "<u4")[0])
        q = np.frombuffer(f.read(n * n * 2), "<u2").reshape(n, n)
    return (Z0 + q.astype(np.float32) / np.float32(65535.0) * np.float32(MAXH)), sq


def terrain_at(x, y, sq=1.5):
    """Bilinear terrain height (the game's split differs by a few cm on steep squares only)."""
    c, r = (x - TER_X0) / sq, (y - TER_Y0) / sq
    n = H.shape[0]
    c0 = np.clip(np.floor(c).astype(np.int64), 0, n - 2)
    r0 = np.clip(np.floor(r).astype(np.int64), 0, n - 2)
    fx, fy = np.clip(c - c0, 0, 1), np.clip(r - r0, 0, 1)
    return (H[r0, c0] * (1 - fx) * (1 - fy) + H[r0, c0 + 1] * fx * (1 - fy)
            + H[r0 + 1, c0] * (1 - fx) * fy + H[r0 + 1, c0 + 1] * fx * fy)


# --- .cdae levels ----------------------------------------------------------------------------------------------------
def levels(d):
    """[(size, positions, tris, tri_materials, normals, uvs, colors)] of the drawn levels, finest first, every object
    of a level joined (the 65k split of encode_details)."""
    det = np.frombuffer(d["details"][2], "<i4").reshape(-1, 13)
    sizes = np.frombuffer(d["details"][2], "<f4").reshape(-1, 13)[:, 3]
    objs = np.frombuffer(d["objects"][2], "<i4").reshape(-1, 6)
    out = []
    for k in range(len(det)):
        if sizes[k] < 0:
            continue
        lvl = int(det[k, 2])
        P, T, TM, N, U, C, o = [], [], [], [], [], [], 0
        for ob in objs:
            if lvl >= ob[1]:
                continue
            m = d["meshes"][ob[2] + lvl]
            if m["type"] != 0:
                continue
            a = cdae.mesh_arrays(m)
            V = a["verts"]
            I = a["indices"].reshape(-1, 3)
            tm = np.zeros(len(I), np.int64)
            for s, c, f in a["primitives"]:
                tm[s // 3:(s + c) // 3] = f & cdae.PRIM_MATERIAL_MASK
            P.append(V), T.append(I.astype(np.int64) + o), TM.append(tm)
            N.append(a["norms"]), U.append(a["tverts"])
            cn, cs, cb = m.get("colors", (0, 0, b""))
            C.append(np.frombuffer(cb, np.uint8).reshape(-1, 4) if cn else None)
            o += len(V)
        if P:
            col = None if any(c is None for c in C) else np.concatenate(C)
            out.append((float(sizes[k]), np.concatenate(P).astype(np.float64), np.concatenate(T),
                        np.concatenate(TM), np.concatenate(N), np.concatenate(U), col))
    return out


def face_normals(P, T):
    n = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
    return n / np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]


def compact(P, T):
    used, inv = np.unique(T, return_inverse=True)
    return P[used], inv.reshape(-1, 3)


def write(path, data):
    with open(path + ".tmp", "wb") as f:
        f.write(data)
    os.replace(path + ".tmp", path)


def road_col(args):
    """Collision faces of a carriageway tile: the finest level without skirts and buried faces."""
    path, pos = args
    d = cdae.read(path)
    mats = [m["name"] for m in d["materials"]]
    lv = levels(d)
    if not lv:
        return path, None
    _, P, T, TM = lv[0][:4]
    W = P[T] + pos                                    # (m, 3, 3)
    nz = np.abs(face_normals(P, T)[:, 2])
    ztop, zbot = W[:, :, 2].max(1), W[:, :, 2].min(1)
    cx, cy = W[:, :, 0].mean(1), W[:, :, 1].mean(1)
    g = terrain_at(cx, cy)
    skirt = (nz < SKIRT_NZ) & (ztop - zbot <= SKIRT_H) & (ztop - g <= SKIRT_GAP)
    # never an up face: 335 carriageway faces lie under the .ter (the Magliaso roundabout bridge, 800,-1100, and
    # 3700,3700), and a car there drives on them
    buried = (ztop < terrain_at(W[:, :, 0], W[:, :, 1]).min(1) - BURIED) & (nz < 0.7)
    keep = ~(skirt | buried)
    Pc, Tc = compact(P, T[keep])
    out = cdae.encode(Pc, Tc, material=mats, tri_materials=TM[keep], collision_only=True)
    dst = path[:-5] + "_col.cdae"
    write(dst, out)
    return path, {"tri": int(len(T)), "col": int(keep.sum()), "skirts": int(skirt.sum()), "buried": int(buried.sum())}


def building_col(args):
    path, pos = args
    d = cdae.read(path)
    lv = levels(d)
    if len(lv) < 2:
        return path, None
    mats = [m["name"] for m in d["materials"]]
    _, P, T, TM = lv[1][:4]
    out = cdae.encode(P, T, material=mats, tri_materials=TM, collision_only=True)
    write(path[:-5] + "_col.cdae", out)
    return path, {"tri": int(len(lv[0][2])), "col": int(len(T))}


def boundary_vertices(T, n):
    e = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1)
    u, c = np.unique(e, axis=0, return_counts=True)
    b = np.zeros(n, bool)
    b[u[c == 1].ravel()] = True
    return b


def cluster(P, T, TM, keep, cell):
    """Vertex clustering on `cell` m (keep: vertices that stay where they are); collapsed and doubled triangles go."""
    key = np.where(keep[:, None], np.round(P * 1000).astype(np.int64), np.floor(P / cell).astype(np.int64))
    key = np.column_stack([key, keep.astype(np.int64)])
    _, cid = np.unique(key, axis=0, return_inverse=True)
    cid = cid.ravel()
    n = int(cid.max()) + 1
    cnt = np.bincount(cid, minlength=n)
    rep = np.column_stack([np.bincount(cid, P[:, j], n) for j in range(3)]) / np.maximum(cnt, 1)[:, None]
    G = cid[T]
    ok = (G[:, 0] != G[:, 1]) & (G[:, 1] != G[:, 2]) & (G[:, 0] != G[:, 2])
    idx = np.flatnonzero(ok)
    if len(idx):
        _, first = np.unique(np.sort(G[idx], 1), axis=0, return_index=True)
        idx = idx[np.sort(first)]
    return rep, G[idx], TM[idx]


def skin_col(args):
    path, pos = args
    d = cdae.read(path)
    mats = [m["name"] for m in d["materials"]]
    m = next(m for m in d["meshes"] if m["type"] == 0)
    a = cdae.mesh_arrays(m)
    P = a["verts"].astype(np.float64)
    T = a["indices"].reshape(-1, 3).astype(np.int64)
    TM = np.zeros(len(T), np.int64)
    for s, c, f in a["primitives"]:
        TM[s // 3:(s + c) // 3] = f & cdae.PRIM_MATERIAL_MASK
    W = P + pos
    nr = near(PAVED_R, W)
    # triangles lying on the terrain (every corner within SKIN_FLAT) away from paved ground: the terrain collides
    dz = np.abs(W[:, 2] - terrain_at(W[:, 0], W[:, 1]))
    flat = (dz[T] <= SKIN_FLAT).all(1) & ~nr[T].any(1)
    T2, TM2 = T[~flat], TM[~flat]
    keep = nr | boundary_vertices(T2, len(P))
    rep, Tc, TMc = cluster(P, T2, TM2, keep, COL_CELL)
    if not len(Tc):                                   # the whole tile lies on the terrain: no collision shape
        os.remove(path)
        return path, {"tri": int(len(T)), "flat": int(flat.sum()), "col": 0, "removed": 1}
    Pc, Tc = compact(rep, Tc)
    out = cdae.encode(Pc, Tc, material=mats, tri_materials=TMc, collision_only=True)
    write(path, out)
    return path, {"tri": int(len(T)), "flat": int(flat.sum()), "col": int(len(Tc))}


def far_only(args):
    """A shape drawn with its coarsest level only, at every distance down to that level's own size."""
    path, pos = args
    d = cdae.read(path)
    lv = levels(d)
    if len(lv) < 2:
        return path, None
    mats = [m["name"] for m in d["materials"]]
    sz, P, T, TM, N, U, C = lv[-1]
    out = cdae.encode_details([(sz, dict(positions=P, tris=T, tri_materials=TM, normals=N,
                                         uvs=np.stack([U[:, 0], 1 - U[:, 1]], 1), colors=C))],
                              mats, object_name=d["names"][0], smallest=sz)
    write(path, out)
    return path, {"tri": int(len(lv[0][2])), "col": int(len(T))}


def skin_draw(args):
    """The skin's finest drawn level clustered on DRAW_CELL m away from paved ground and from the fringe bands (an
    overlay a few cm over the rock: they and the ground round them stay exact). Every vertex keeps its own uv, normal and
    colour and only moves to its cluster's mean: no uv seams are averaged."""
    path, pos = args
    d = cdae.read(path)
    mats = [m["name"] for m in d["materials"]]
    lv = levels(d)
    if not lv:
        return path, None
    size, P, T, TM, N, U, C = lv[0]
    fringe = np.array([m.startswith(FRINGE) for m in mats])[TM]
    keep = near(DRAW_R, P + pos) | boundary_vertices(T, len(P))
    # the fringe bands (a cut-out overlay of earth a few cm over the rock, along the rock/earth line) and the ground
    # under them stay exact: clustered apart they would sink into the rock or float over it
    fv = np.unique(T[fringe])
    if len(fv):
        g = np.floor(P[:, :2] / DRAW_CELL).astype(np.int64)
        fc = np.unique(g[fv], axis=0)
        ring = np.unique((fc[:, None, :] + np.array([(i, j) for i in (-1, 0, 1) for j in (-1, 0, 1)])[None]).reshape(-1, 2),
                         axis=0)
        keep |= (np.isin(g[:, 0] * 1000003 + g[:, 1], ring[:, 0] * 1000003 + ring[:, 1]))
    key = np.where(keep[:, None], np.round(P * 1000).astype(np.int64), np.floor(P / DRAW_CELL).astype(np.int64))
    key = np.column_stack([key, keep.astype(np.int64)])
    _, cid = np.unique(key, axis=0, return_inverse=True)
    cid = cid.ravel()
    n = int(cid.max()) + 1
    cnt = np.bincount(cid, minlength=n)
    rep = np.column_stack([np.bincount(cid, P[:, j], n) for j in range(3)]) / np.maximum(cnt, 1)[:, None]
    G = cid[T]
    ok = (G[:, 0] != G[:, 1]) & (G[:, 1] != G[:, 2]) & (G[:, 0] != G[:, 2])
    idx = np.flatnonzero(ok)
    if len(idx):
        _, first = np.unique(np.column_stack([np.sort(G[idx], 1), TM[idx]]), axis=0, return_index=True)
        idx = idx[np.sort(first)]
    if not len(idx):
        return path, None
    P2 = rep[cid]
    T2, TM2 = T[idx], TM[idx]
    used, inv = np.unique(T2, return_inverse=True)
    T2 = inv.reshape(-1, 3)
    det = [(size, dict(positions=P2[used], tris=T2, tri_materials=TM2, normals=N[used],
                       uvs=np.stack([U[used, 0], 1 - U[used, 1]], 1), colors=None if C is None else C[used]))]
    for sz, Pl, Tl, TMl, Nl, Ul, Cl in lv[1:]:
        det.append((sz, dict(positions=Pl, tris=Tl, tri_materials=TMl, normals=Nl,
                             uvs=np.stack([Ul[:, 0], 1 - Ul[:, 1]], 1), colors=Cl)))
    out = cdae.encode_details(det, mats, object_name=d["names"][0], smallest=d["smallestVisibleSize"])
    write(path, out)
    return path, {"tri": int(len(lv[0][2])), "col": int(len(T2)), "verts_before": int(len(lv[0][1])),
                  "verts_after": int(len(used))}


# --- the level's json ------------------------------------------------------------------------------------------------
def items_files(lv):
    return sorted(glob.glob(f"{lv}/main/**/items.level.json", recursive=True))


def rel_shape(o):
    s = str(o.get("shapeName", ""))
    return s.split("/art/shapes/", 1)[1] if "/art/shapes/" in s else None


def paved_raster(lv, statics):
    from scipy.ndimage import binary_dilation
    n = int(np.ceil(TER_SIZE * TER_SQUARE / GRID)) + 1
    R = np.zeros((n, n), bool)
    for o in statics:
        r = rel_shape(o)
        if not r or not any(re.match(p, r) for p in PAVED) or r.endswith("_col.cdae"):
            continue
        try:
            d = cdae.read(f"{lv}/art/shapes/{r}")
        except Exception:
            continue
        lvls = levels(d)
        if not lvls:
            continue
        P = lvls[0][1] + np.asarray(o["position"], np.float64)
        ix = np.clip(((P[:, 0] - TER_X0) / GRID).astype(np.int64), 0, n - 1)
        iy = np.clip(((P[:, 1] - TER_Y0) / GRID).astype(np.int64), 0, n - 1)
        R[iy, ix] = True
    def grow(m):
        k = int(np.ceil(m / GRID))
        yy, xx = np.mgrid[-k:k + 1, -k:k + 1]
        return binary_dilation(R, structure=(xx * xx + yy * yy) <= k * k)
    return grow(ROAD_KEEP), grow(DRAW_KEEP)


def thin_forest(lv, stats):
    for f in sorted(glob.glob(f"{lv}/forest/*.forest4.json")):
        name = os.path.basename(f)
        rule = next((n for p, n in KEEP_FOREST.items() if name.startswith(p)), None)
        if not rule:
            continue
        lines = [l for l in open(f) if l.strip()]
        keep = []
        for l in lines:
            pos = re.search(r'"pos":\[([^\]]*)\]', l)
            key = pos.group(1) if pos else l
            if int(hashlib.md5(key.encode()).hexdigest()[:8], 16) % rule == 0:
                keep.append(l)
        with open(f + ".tmp", "w") as w:
            w.writelines(keep)
        os.replace(f + ".tmp", f)
        stats["forest_before"] = stats.get("forest_before", 0) + len(lines)
        stats["forest_after"] = stats.get("forest_after", 0) + len(keep)


def lite_step(root, report=None, workers=None):
    t0 = time.time()
    lv = os.path.join(root, "levels", LEVEL_NAME)
    if os.path.exists(f"{lv}/{MARK}"):
        print("lite: already a lite level")
        return {}
    workers = workers or int(os.environ.get("PATCH_WORKERS", "3"))
    stats = {}
    files = items_files(lv)
    objs = {f: [json.loads(l) for l in open(f) if l.strip()] for f in files}
    statics = [o for f in files for o in objs[f] if o.get("class") == "TSStatic"]

    # 1. drop the details
    dropped, gone = 0, set()
    for f in files:
        keep = []
        for o in objs[f]:
            r = rel_shape(o) if o.get("class") == "TSStatic" else None
            if r and any(re.match(p, r) for p in DROP):
                dropped += 1
                gone.add(r)
                continue
            keep.append(o)
        objs[f] = keep
    for r in gone:
        p = f"{lv}/art/shapes/{r}"
        if os.path.exists(p):
            os.remove(p)
    stats["statics_dropped"] = dropped
    print(f"lite: {dropped} details dropped ({len(gone)} shapes)", flush=True)

    h, sq = read_terrain(lv)
    paved, draw = paved_raster(lv, statics)
    stats["paved_cells"] = int(paved.sum())
    print(f"lite: terrain + paved raster ({time.time() - t0:.0f} s)", flush=True)

    # 2. carriageways and buildings: a collision shape of their own
    jobs = {"road": [], "bld": [], "skin": [], "skin_draw": [], "far_only": []}
    for f in files:
        for o in objs[f]:
            r = rel_shape(o) if o.get("class") == "TSStatic" else None
            if not r or not r.endswith(".cdae"):
                continue
            pos = np.asarray(o.get("position", [0, 0, 0]), np.float64)
            if re.match(ROAD, r) and not r.endswith("_col.cdae") and o.get("collisionType", "Visible Mesh Final") != "None":
                jobs["road"].append((f"{lv}/art/shapes/{r}", pos))
            elif any(re.match(p, r) for p in BUILDINGS) and not r.endswith("_col.cdae") \
                    and o.get("collisionType", "Visible Mesh Final") == "Visible Mesh Final":
                jobs["bld"].append((f"{lv}/art/shapes/{r}", pos))
            elif re.match(SKIN_COL, r):
                jobs["skin"].append((f"{lv}/art/shapes/{r}", pos))
            elif any(re.match(p, r) for p in FAR_ONLY):
                jobs["far_only"].append((f"{lv}/art/shapes/{r}", pos))
            elif SKIN_DRAW_ON and re.match(SKIN_DRAW, r):
                jobs["skin_draw"].append((f"{lv}/art/shapes/{r}", pos))
    done = {}
    with ProcessPoolExecutor(workers, initializer=_init, initargs=(h, paved, draw)) as ex:
        for kind, fn in (("road", road_col), ("bld", building_col), ("skin", skin_col), ("skin_draw", skin_draw),
                         ("far_only", far_only)):
            a = b = 0
            extra = {}
            for path, st in ex.map(fn, jobs[kind], chunksize=4):
                if st is None:
                    continue
                done[path] = kind + ("_removed" if st.get("removed") else "")
                a += st["tri"]
                b += st["col"]
                for k, v in st.items():
                    if k not in ("tri", "col"):
                        extra[k] = extra.get(k, 0) + v
            stats[f"{kind}_tiles"] = len(jobs[kind])
            stats[f"{kind}_triangles_before"] = a
            stats[f"{kind}_triangles_after"] = b
            for k, v in extra.items():
                stats[f"{kind}_{k}"] = v
            print(f"lite: {kind} collision {a:,} -> {b:,} {extra} ({time.time() - t0:.0f} s)", flush=True)

    # the drawn tiles collide no more; a second TSStatic with the collision shape (as the skin)
    for f in files:
        out = []
        for o in objs[f]:
            r = rel_shape(o) if o.get("class") == "TSStatic" else None
            p = f"{lv}/art/shapes/{r}" if r else None
            if p in done and done[p] == "skin_removed":
                continue
            if p in done and done[p] in ("road", "bld"):
                out.append(dict(o, collisionType="None"))
                c = dict(o, shapeName=o["shapeName"][:-5] + "_col.cdae", collisionType="Collision Mesh",
                         decalType="None")
                c["persistentId"] = str(uuid.uuid5(uuid.NAMESPACE_URL, c["shapeName"]))
                c.pop("name", None)
                out.append(c)
            else:
                out.append(o)
        objs[f] = out

    # 3. GroundCover
    ngc = 0
    for f in files:
        for i, o in enumerate(objs[f]):
            if o.get("class") != "GroundCover":
                continue
            o = dict(o)
            for k in ("radius", "dissolveRadius", "shapeCullRadius"):
                if k in o:
                    o[k] = round(float(o[k]) * GC_RADIUS, 2)
            if "maxElements" in o:
                o["maxElements"] = max(1, int(round(int(o["maxElements"]) * GC_ELEMENTS)))
            objs[f][i] = o
            ngc += 1
    stats["groundcovers"] = ngc

    for f in files:
        text = "".join(json.dumps(o, separators=(",", ":")) + "\n" for o in objs[f])
        write(f, text.encode())

    # 4. forest
    thin_forest(lv, stats)
    print(f"lite: forest {stats.get('forest_before')} -> {stats.get('forest_after')}", flush=True)

    stats["seconds"] = round(time.time() - t0)
    with open(f"{lv}/{MARK}", "w") as fo:
        fo.write(json.dumps(stats))
    if report:
        with open(report, "w") as fo:
            json.dump(stats, fo, indent=1)
    print("lite:", stats, flush=True)
    return stats


if __name__ == "__main__":
    lite_step(sys.argv[1], report=sys.argv[2] if len(sys.argv) > 2 else None)
