"""Small settings and leftovers: shadow flags, lamps, AI roads, parking spots, spare files (v3.5).

The audits of 2026-12-21 found defects too small for a step each. None of them changes the look by day; the lights are
corrections one can see at night. Each part finds its places by a rule, not from a list, so it works on a later level:
- BACKDROP: the scenery round the map cast sun shadows with every one of its triangles, up to 34 km away, whatever the
  camera showed. A triangle more than BACK_M m outside the terrain and less than LOW_SUN degrees over the horizon seen
  from anywhere on the terrain gets the material mp_backdrop_far, the same but castShadows false: with the sun (or the
  moon) higher than that its shadow cannot reach the map. The bound is computed against the lowest point of every
  block of the terrain, in every direction (the date, the latitude and the moon are the game's and the player's to
  choose, so no part of the sky is left out). The nearer hills cast as before.
- LAMPS: a street light without a lamp under it goes back to the end of the arm of a lamp without a light (within
  BACK_TO m: props_off_road moved the lamp and left its light), or goes when there is none. Of two lamps less than
  TWIN m apart one goes, with its light.
- AI ROADS: roads of no length (two equal nodes) go when two other roads have a node in the same place. Roads with a node
  more than OVER_DZ m over the terrain get overObjects, as ai_graph gives it to the bridges (the game drops the nodes of
  the others onto the terrain: in-game tests 2 and 3 of 2026-12-18). ai_graph measures from the highest of the four
  terrain vertices, which hides the gap beside a bank or a stream; here the height is bilinear. Only where every such
  node has a surface one collides with within ON m and nothing at all hangs over the road (sampled every STEP m): a road
  under a bridge must not climb onto it. Nodes, widths and lanes of every road stay as they are.
- PARKING: a parking spot lying over a spot of another car park (more than OVERLAP of its area) goes: two parked cars
  could stand in each other. The painted bays stay.
- FILES: the base pictures of the terrain (t_base_*_b.png) that no text file of the level names.

Left out on purpose, because nothing here can show that they are invisible: finer grids and shorter radii of the flower
covers (the number of plants per cell depends on how the engine turns gridSize into cells; the small flowers at the
near edge of a meadow 30 m away would go), and castShadows on lit window panes. The white vertex colours of the
carriageways stay too: of 8,844 shapes only one (308 vertices) has none but white colours and no material that reads
them (vertColor); in the others mp_hard_bank reads its own, and whether the engine saves anything when only a part of a
shape goes without is not known.

Order: after perf_models (it cuts the backdrop and writes shapes again), perf_distance, perf_collision and perf_far,
and after every step that writes AI roads, lamps or car parks; before perf_stream (it takes shapes out of the scene,
and on_top would not see them); before or after perf_clean. Works on compiled shapes
(.cdae). Idempotent: art/perf_settings.json marks a level that had it. Alone: python perf_settings.py LEVELROOT
[REPORT.json]
"""
import glob, json, os, re, sys, time, uuid
from collections import Counter
import numpy as np
import cdae
from config import LEVEL_NAME

MARK = "art/perf_settings.json"
BACK, BACK_FAR = "mp_backdrop", "mp_backdrop_far"
BACK_M = 800.0          # m outside the terrain: the shadowDistance of the level's sky
LOW_SUN = 3.0           # degrees: about the last 20 minutes of sun
BLOCK = 256             # terrain vertices, side of a block (384 m)
LAMP = "italy_light_single"
ARM, ARM_Z = 1.2, 8.38  # m: a light from the foot of its lamp, along the arm (local x) and up
HAS = 2.0               # m in plan: a light belongs to a lamp this near (the 2,167 good ones: 1.2 +- 0.05)
BACK_TO = 10.0
TWIN = 1.5
OVER_DZ = 1.0           # as ai_graph
ON, ABOVE, STEP = 0.4, 0.6, 2.0
CELL = 8.0              # m, the raster that finds the triangles near a road
OVERLAP = 0.13          # of the smaller spot: 0.3 m of the width of a 2.5 x 5 m spot
BASE_TEX = re.compile(r"^t_base_[a-z0-9]+_b\.png$")


# --- small tools ------------------------------------------------------------------------------------------------------
def _write(path, data):
    """A new file in the place of the old one: the level may be a hard-linked copy (cp -al)."""
    with open(path + ".tmp", "wb") as f:
        f.write(data)
    os.replace(path + ".tmp", path)


def _items(path):
    """[[line, object]] of an items file; a line that is not changed is written back as it was."""
    with open(path, encoding="utf-8") as f:
        return [[l.rstrip("\n"), json.loads(l)] for l in f if l.strip()]


def _save(path, rows):
    _write(path, "".join((l if l is not None else json.dumps(o, separators=(",", ":"), ensure_ascii=False)) + "\n"
                         for l, o in rows).encode("utf-8"))


def _statics(lv):
    """[(path of the shape, position, matrix whose rows are the shape's axes, collides)] of the level's own shapes."""
    out = []
    for f in sorted(glob.glob(f"{lv}/main/**/items.level.json", recursive=True)):
        with open(f, encoding="utf-8") as fh:
            for l in fh:
                if '"TSStatic"' not in l:
                    continue
                o = json.loads(l)
                s = "/" + str(o.get("shapeName", "")).lstrip("/")
                if o.get("class") != "TSStatic" or not s.startswith(f"/levels/{LEVEL_NAME}/") or not s.endswith(".cdae"):
                    continue
                p = os.path.join(lv, s.split(LEVEL_NAME + "/", 1)[1])
                if not os.path.exists(p):
                    continue
                M = np.asarray(o.get("rotationMatrix") or np.eye(3).ravel(), float).reshape(3, 3)
                M = np.asarray(o.get("scale") or [1, 1, 1], float)[:, None] * M
                out.append((p, np.asarray(o.get("position", [0, 0, 0]), float), M, o.get("collisionType") != "None"))
    return out


class Terrain:
    """The .ter read through a memory map."""

    def __init__(self, lv):
        blk = None
        for f in glob.glob(f"{lv}/main/**/items.level.json", recursive=True):
            with open(f, encoding="utf-8") as fh:
                for l in fh:
                    if '"TerrainBlock"' in l:
                        blk = json.loads(l)
        self.ok = blk is not None
        if not self.ok:
            return
        self.x0, self.y0, self.z0 = map(float, blk["position"])
        self.sq, self.k = float(blk.get("squareSize", 1)), float(blk["maxHeight"]) / 65535.0
        path = os.path.join(lv, os.path.basename(blk.get("terrainFile", "theTerrain.ter")))
        n = self.n = int(np.fromfile(path, "<u4", count=1, offset=1)[0])
        self.q = np.memmap(path, "<u2", "r", offset=5, shape=(n, n))

    def __call__(self, x, y):
        c = np.clip((np.asarray(x) - self.x0) / self.sq, 0, self.n - 1.001)
        r = np.clip((np.asarray(y) - self.y0) / self.sq, 0, self.n - 1.001)
        i, j = r.astype(int), c.astype(int)
        v, u = r - i, c - j
        g = lambda a, b: self.q[a, b].astype(np.float64)
        return self.z0 + self.k * ((g(i, j) * (1 - u) + g(i, j + 1) * u) * (1 - v)
                                   + (g(i + 1, j) * (1 - u) + g(i + 1, j + 1) * u) * v)

    def blocks(self):
        """(m, 5): x and y range and the lowest height of every BLOCK x BLOCK piece."""
        out = []
        for i in range(0, self.n - 1, BLOCK):
            row = np.asarray(self.q[i:i + BLOCK + 1])
            for j in range(0, self.n - 1, BLOCK):
                b = row[:, j:j + BLOCK + 1]
                out.append((self.x0 + j * self.sq, self.x0 + (j + b.shape[1] - 1) * self.sq, self.y0 + i * self.sq,
                            self.y0 + (i + b.shape[0] - 1) * self.sq, self.z0 + self.k * float(b.min())))
        return np.array(out)


# --- the backdrop -----------------------------------------------------------------------------------------------------
def highest(P, blocks):
    """(degrees over the horizon of the points P seen from the terrain, an upper bound; metres to the terrain)."""
    best, dist = np.full(len(P), -90.0), np.full(len(P), np.inf)
    for x0, x1, y0, y1, z in blocks:
        d = np.hypot(np.maximum(np.maximum(x0 - P[:, 0], P[:, 0] - x1), 0),
                     np.maximum(np.maximum(y0 - P[:, 1], P[:, 1] - y1), 0))
        dist = np.minimum(dist, d)
        far = np.hypot(P[:, 0] - (x0 + x1) / 2, P[:, 1] - (y0 + y1) / 2) + np.hypot(x1 - x0, y1 - y0) / 2
        # a point below the horizon is lowest from near by, one above it highest: the near side of the block for both
        best = np.maximum(best, np.degrees(np.arctan2(P[:, 2] - z, np.where(P[:, 2] >= z, d, far))))
    return best, dist


def backdrop(lv, terrain, st):
    paths = sorted({s[0] for s in _statics(lv) if re.search(r"/backdrop/[^/]*\.cdae$", s[0].replace(os.sep, "/"))})
    st.update(shapes=0, triangles=0, no_shadow=0, primitives_before=0, primitives_after=0)
    if not paths or not terrain.ok:
        return
    mf = next((f for f in sorted(glob.glob(f"{lv}/art/shapes/backdrop/*materials.json"))
               if BACK in json.load(open(f, encoding="utf-8"))), None)
    if mf is None:
        return
    blocks = terrain.blocks()
    for p in paths:
        d, ch = cdae.read(p), False
        names = [m["name"] for m in d["materials"]]
        if BACK not in names or BACK_FAR in names:
            continue
        pos = [s[1:3] for s in _statics(lv) if s[0] == p]
        if len(pos) != 1:
            continue
        k0, k1 = names.index(BACK), len(names)
        for m in d["meshes"]:
            if m["type"] != 0:
                continue
            a = cdae.mesh_arrays(m)
            V = a["verts"].astype(np.float64) @ pos[0][1] + pos[0][0]
            U, inv = np.unique(V.round(2), axis=0, return_inverse=True)
            e, r = highest(U, blocks)
            low = ((e < LOW_SUN) & (r > BACK_M))[inv.ravel()]
            I, prims = [], []
            n = 0
            for s, c, f in a["primitives"].tolist():
                T = a["indices"][s:s + c].reshape(-1, 3)
                q = low[T].all(1) if (f & cdae.PRIM_MATERIAL_MASK) == k0 else np.zeros(len(T), bool)
                st["primitives_before"] += 1
                st["triangles"] += len(T)
                st["no_shadow"] += int(q.sum())
                for part, mat in ((~q, f), (q, (f & ~cdae.PRIM_MATERIAL_MASK) | k1)):
                    if part.any():
                        I.append(T[part].ravel())
                        prims.append((n, len(I[-1]), mat))
                        n += len(I[-1])
                        st["primitives_after"] += 1
                ch |= bool(q.any())
            m["indices"] = (n, 4, np.concatenate(I).astype("<u4").tobytes()) if I else m["indices"]
            m["primitives"] = (len(prims), 12, np.array(prims, "<i4").reshape(-1, 3).tobytes())
        if ch:
            d["materials"].append(dict(d["materials"][k0], name=BACK_FAR, reflectanceMap=k1))
            _write(p, cdae.encode_raw(d))
            st["shapes"] += 1
    if st["shapes"]:
        with open(mf, encoding="utf-8") as f:
            M = json.load(f)
        M[BACK_FAR] = dict(M[BACK], name=BACK_FAR, mapTo=BACK_FAR, castShadows=False,
                           persistentId=str(uuid.uuid5(uuid.NAMESPACE_URL, BACK_FAR)))
        _write(mf, json.dumps(M, indent=1).encode())


# --- the lamps --------------------------------------------------------------------------------------------------------
def lamps(lv, st):
    from scipy.spatial import cKDTree
    st.update(lights=0, back_on_their_lamp=[], without_lamp=[], twins=[])
    files = {}
    for f in sorted(glob.glob(f"{lv}/main/**/items.level.json", recursive=True)) + \
            sorted(glob.glob(f"{lv}/forest/*{LAMP}*.forest4.json")):
        with open(f, encoding="utf-8") as fh:
            t = fh.read()
        if LAMP in t or '"SpotLight"' in t:
            files[f] = _items(f)
    B, L = [], []                                               # (file, row, position, arm)
    for f, rows in files.items():
        for r in rows:
            o = r[1]
            if o.get("type") == "prop_" + LAMP or (o.get("class") == "TSStatic" and
                                                   os.path.splitext(os.path.basename(o.get("shapeName", "")))[0] == LAMP):
                R = np.asarray(o.get("rotationMatrix") or np.eye(3).ravel(), float).reshape(3, 3)
                B.append((f, r, np.asarray(o.get("pos") or o.get("position"), float), R[0]))
            elif o.get("class") == "SpotLight" and o.get("nightLight") and o.get("__parent") == "street_lights":
                L.append((f, r, np.asarray(o["position"], float)))
    st["lights"] = len(L)
    if not B or not L:
        return
    P, Q = np.array([b[2] for b in B]), np.array([l[2] for l in L])
    d, i = cKDTree(P[:, :2]).query(Q[:, :2])
    lit = {}
    for j in np.flatnonzero(d < HAS):
        lit.setdefault(int(i[j]), []).append(int(j))
    gone, touched = set(), set()
    dark = [k for k in range(len(B)) if k not in lit]
    for j in np.flatnonzero(d >= HAS):
        f, r, p = L[j]
        near = min(((float(np.hypot(*(P[k, :2] - p[:2]))), k) for k in dark), default=(np.inf, None))
        if near[0] < BACK_TO:
            k = near[1]
            dark.remove(k)
            q = P[k] + np.array([ARM * B[k][3][0], ARM * B[k][3][1], ARM_Z])
            r[1]["position"], r[0] = [round(float(v), 3) for v in q], None
            st["back_on_their_lamp"].append([p.round(2).tolist(), q.round(2).tolist()])
            lit[k] = [int(j)]
        elif d[j] > BACK_TO:
            gone.add(id(r))
            st["without_lamp"].append(p.round(2).tolist())
        else:
            continue
        touched.add(f)
    for a, b in sorted(cKDTree(P).query_pairs(TWIN)):
        if id(B[a][1]) in gone or id(B[b][1]) in gone:
            continue
        pick = lit.get(b, [])[:1]
        gone |= {id(B[b][1])} | {id(L[j][1]) for j in pick}
        touched |= {B[b][0]} | {L[j][0] for j in pick}
        st["twins"].append([B[b][2].round(2).tolist()] + [Q[j].round(2).tolist() for j in pick])
    for f in sorted(touched):
        _save(f, [r for r in files[f] if id(r) not in gone])


# --- the AI roads -----------------------------------------------------------------------------------------------------
def shape_box(path):
    """The bounds of a shape from the first bytes of its file."""
    with open(path, "rb") as f:
        b = f.read(1 << 16)
    i = 8 + int.from_bytes(b[4:8], "little")
    for _ in range(5):                                          # visible size and level, radius, tube radius, centre
        _, i = cdae.unpack_one(b, i)
    return np.asarray(cdae.unpack_one(b, i)[0], float)


def surfaces(V, T, X):
    """[(row of X, height)] where the triangles V[T] lie over or under the points X (x, y)."""
    A, B, C = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    lo, hi = np.minimum(np.minimum(A, B), C)[:, :2], np.maximum(np.maximum(A, B), C)[:, :2]
    # only the triangles with a point near them: how many points stand in the cells their box covers
    o = X.min(0) - 1
    n = np.floor((X.max(0) - o) / CELL).astype(int) + 3
    I = np.zeros(n, np.int32)
    np.add.at(I, tuple(np.floor((X - o) / CELL).astype(int).T + 1), 1)
    I = I.cumsum(0).cumsum(1)
    a, b = (np.clip(np.floor((q - o) / CELL).astype(int) + k, 0, n - 1) for q, k in ((lo, 0), (hi, 1)))
    t = np.flatnonzero(I[b[:, 0], b[:, 1]] - I[a[:, 0], b[:, 1]] - I[b[:, 0], a[:, 1]] + I[a[:, 0], a[:, 1]])
    A, B, C, lo, hi = A[t], B[t], C[t], lo[t], hi[t]
    D = (B[:, 0] - A[:, 0]) * (C[:, 1] - A[:, 1]) - (C[:, 0] - A[:, 0]) * (B[:, 1] - A[:, 1])
    out = []
    for k, (x, y) in enumerate(X):
        s = np.flatnonzero((lo[:, 0] <= x) & (hi[:, 0] >= x) & (lo[:, 1] <= y) & (hi[:, 1] >= y) & (np.abs(D) > 1e-9))
        if not len(s):
            continue
        a, b, c, e = A[s], B[s], C[s], D[s]
        u = ((x - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (y - a[:, 1])) / e
        v = ((b[:, 0] - a[:, 0]) * (y - a[:, 1]) - (x - a[:, 0]) * (b[:, 1] - a[:, 1])) / e
        g = (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6)
        out += [(k, float(z)) for z in (a[:, 2] + u * (b[:, 2] - a[:, 2]) + v * (c[:, 2] - a[:, 2]))[g]]
    return out


def on_top(lv, roads, terrain):
    """Of these roads, the names of the ones that run on a surface with nothing over them, and why the others do not."""
    S, own, must = [], [], []
    for i, o in enumerate(roads):
        N = np.asarray(o["nodes"], float)[:, :3]
        high = N[:, 2] - terrain(N[:, 0], N[:, 1]) > OVER_DZ
        for a, p in enumerate(N):
            S.append(p), own.append(i), must.append(bool(high[a]))
            if a + 1 < len(N):
                m = int(np.linalg.norm(N[a + 1] - p) / STEP)
                for t in np.arange(1, m + 1) / (m + 1):
                    S.append(p + (N[a + 1] - p) * t), own.append(i), must.append(False)
    S, own, must = np.array(S), np.array(own), np.array(must)
    held, under = np.zeros(len(S), bool), np.zeros(len(S), bool)
    todo = {}
    for p, pos, M, hit in _statics(lv):
        todo.setdefault(p, []).append((pos, M, hit))
    for p, places in todo.items():
        b, V, T = shape_box(p), None, None
        for pos, M, hit in places:
            c = np.array([[b[x], b[y], b[z]] for x in (0, 3) for y in (1, 4) for z in (2, 5)]) @ M + pos
            s = np.flatnonzero((S[:, 0] >= c[:, 0].min()) & (S[:, 0] <= c[:, 0].max()) & (S[:, 1] >= c[:, 1].min()) &
                               (S[:, 1] <= c[:, 1].max()) & (S[:, 2] <= c[:, 2].max() + ON))
            if not len(s):
                continue
            if V is None:
                V, T, n = [], [], 0
                for m in cdae.finest_meshes(cdae.read(p)):
                    a = cdae.mesh_arrays(m)
                    V.append(a["verts"]), T.append(a["indices"].reshape(-1, 3).astype(np.int64) + n)
                    n += len(a["verts"])
                if not V:
                    break
                V, T = np.concatenate(V).astype(np.float64), np.concatenate(T)
            for k, z in surfaces(V @ M + pos, T, S[s, :2]):
                dz = z - S[s[k], 2]
                held[s[k]] |= hit and abs(dz) < ON
                under[s[k]] |= dz > ABOVE
    good, why = [], {}
    for i, o in enumerate(roads):
        m = own == i
        if under[m].any():
            why[o["name"]] = "something over it"
        elif not held[m & must].all():
            why[o["name"]] = "no surface under a high node"
        else:
            good.append(o["name"])
    return good, why


def ai_roads(lv, terrain, st):
    st.update(roads=0, no_length=[], over_objects_before=0, over_objects=[], over_objects_not={})
    f = f"{lv}/main/MissionGroup/AIRoads/items.level.json"
    if not os.path.exists(f):
        return
    rows = _items(f)
    R = [r for r in rows if r[1].get("class") == "DecalRoad" and r[1].get("nodes")]
    st["roads"] = len(R)
    st["over_objects_before"] = sum(bool(r[1].get("overObjects")) for r in R)
    from scipy.spatial import cKDTree
    X = np.array([n[:3] for r in R for n in r[1]["nodes"]])
    own = np.repeat(np.arange(len(R)), [len(r[1]["nodes"]) for r in R])
    if not len(X):
        return
    t = cKDTree(X)
    N = [np.asarray(r[1]["nodes"], float)[:, :3] for r in R]
    empty = {i for i, a in enumerate(N) if np.linalg.norm(np.diff(a, axis=0), axis=1).sum() < 0.05}
    gone = {i for i in empty if len({int(own[k]) for k in t.query_ball_point(N[i][0], 0.05)} - empty) >= 2}
    st["no_length"] = [R[i][1]["name"] for i in sorted(gone)]
    drop = {id(R[i]) for i in gone}
    if terrain.ok:
        high = [R[i][1] for i, a in enumerate(N) if i not in gone and not R[i][1].get("overObjects")
                and (a[:, 2] - terrain(a[:, 0], a[:, 1])).max() > OVER_DZ]
        if high:
            good, st["over_objects_not"] = on_top(lv, high, terrain)
            st["over_objects"] = good
            for r in R:
                if r[1]["name"] in good:
                    r[1]["overObjects"], r[0] = True, None
    if gone or st["over_objects"]:
        _save(f, [r for r in rows if id(r) not in drop])


# --- the parking spots ------------------------------------------------------------------------------------------------
def parking(lv, st):
    import shapely
    st.update(spots=0, removed=[])
    f = f"{lv}/city.sites.json"
    if not os.path.exists(f):
        return
    with open(f, encoding="utf-8") as fh:
        text = fh.read()
    D = json.loads(text)
    K = D.get("parkingSpots") or []
    st["spots"] = len(K)
    if not K:
        return
    X, h = np.array([s["pos"] for s in K], float), np.array([s["scl"][:2] for s in K], float) / 2
    th = 2 * np.arctan2([s["rot"][2] for s in K], [s["rot"][3] for s in K])       # parking.quat_z
    ax, ay = np.stack([np.cos(th), np.sin(th)], 1), np.stack([-np.sin(th), np.cos(th)], 1)
    G = shapely.polygons(np.stack([X[:, :2] + a * h[:, :1] * ax + b * h[:, 1:] * ay
                                   for a, b in ((1, 1), (-1, 1), (-1, -1), (1, -1))], 1))
    park = [s["name"].rsplit("_", 1)[0] for s in K]
    W = Counter()
    pairs = []
    for i, j in zip(*shapely.STRtree(G).query(G, predicate="intersects")):
        if i < j and park[i] != park[j] and abs(X[i, 2] - X[j, 2]) < 2.0:
            a = shapely.area(shapely.intersection(G[i], G[j])) / min(shapely.area(G[i]), shapely.area(G[j]))
            if a > OVERLAP:
                pairs.append((int(i), int(j), float(a)))
                W[int(i)] += a
                W[int(j)] += a
    gone = set()
    for i, j, a in sorted(pairs, key=lambda q: -max(W[q[0]], W[q[1]])):
        if i not in gone and j not in gone:
            gone.add(i if W[i] > W[j] else j)
    st["removed"] = [K[i]["name"] for i in sorted(gone)]
    if gone:
        D["parkingSpots"] = [s for i, s in enumerate(K) if i not in gone]
        ind = re.match(r"\{\n( *)", text)
        _write(f, json.dumps(D, indent=len(ind.group(1)) if ind else None, ensure_ascii="\\u" in text).encode("utf-8"))


# --- the spare pictures -----------------------------------------------------------------------------------------------
def spare_files(lv, st):
    st.update(removed=[], bytes=0)
    F = [p for p in sorted(glob.glob(f"{lv}/art/terrains/*.png")) if BASE_TEX.match(os.path.basename(p))]
    left = {os.path.basename(p)[:-4]: p for p in F}
    for dp, _, fs in os.walk(lv):
        for n in fs:
            if left and n.lower().endswith((".json", ".cs", ".lua", ".prefab", ".html", ".js")) and ".forest4." not in n:
                with open(os.path.join(dp, n), encoding="utf-8", errors="replace") as f:
                    t = f.read()
                for k in [k for k in left if k in t]:
                    del left[k]
    if len(left) == len(F):
        return                                                  # no base picture is named at all: not such a level
    for k, p in sorted(left.items()):
        st["bytes"] += os.path.getsize(p)
        st["removed"].append(os.path.basename(p))
        os.remove(p)


# --- the step ---------------------------------------------------------------------------------------------------------
def settings_step(root, report=None, workers=1):
    t0 = time.time()
    lv = root if os.path.isdir(os.path.join(root, "main")) else os.path.join(root, "levels", LEVEL_NAME)
    if os.path.exists(os.path.join(lv, MARK)):
        print("perf_settings: already run on this level (%s): nothing done" % MARK, flush=True)
        return {"skipped": "already run"}
    if not os.path.isdir(os.path.join(lv, "main")):
        print("perf_settings: no level here: nothing done", flush=True)
        return {"skipped": "no level"}
    st = {k: {} for k in ("backdrop", "lamps", "ai_roads", "parking", "files")}
    ter = Terrain(lv)
    backdrop(lv, ter, st["backdrop"])
    lamps(lv, st["lamps"])
    ai_roads(lv, ter, st["ai_roads"])
    parking(lv, st["parking"])
    spare_files(lv, st["files"])
    if not (st["backdrop"]["shapes"] or st["lamps"]["lights"] or st["ai_roads"]["roads"] or st["parking"]["spots"]
            or st["files"]["removed"]):
        print("perf_settings: nothing of this step's kind in the level: nothing done", flush=True)
        return {"skipped": "nothing to work on"}
    os.makedirs(os.path.join(lv, "art"), exist_ok=True)
    data = json.dumps(st, indent=1).encode()
    _write(os.path.join(lv, MARK), data)
    print("perf_settings: %d s" % (time.time() - t0), json.dumps(st), flush=True)
    if report:
        _write(report, data)
    return st


if __name__ == "__main__":
    settings_step(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
