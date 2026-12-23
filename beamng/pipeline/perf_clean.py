"""What the level holds twice, or where nobody can see it (optimisation round of 2026-12-21).

The owner: "optimise the whole map, check for duplicates, outside the map". Nothing here is meant to be visible: each
part only takes out something drawn, collided with or loaded a second time, or lying where it cannot be seen.
- FOREST: the same plant planted twice within STACK m (one of the two stays); plants wholly under the terrain (model
  height of dati/asset_bounds.json against the lowest ground under the crown); plants and furniture in the lake (their
  top under water, or a tree standing more than LAKE_DEPTH m deep and more than SHORE m from the shore); plants rooted
  in a driven lane (every point ROOT_R m round the root on a CARRIAGE surface at its height, and LANE_IN m inside the
  lane of an AI road: hedges, tubs and trees set by hand on squares, quays and car parks paved as roads stay). Pallets 0.2 m over each other are
  piles, guard rail modules overlap by design, yards have trees: they stay.
- MESHES: in every mesh of every shape (each level of detail and the collision shapes) the triangles without area, all
  but one of the triangles with the same corners, winding and material (the last one drawn stays: it is the one seen),
  the vertices nobody uses and the vertices equal bit for bit. Faces with the same corners and the OPPOSITE winding are
  the two sides of a sheet: they stay. The rest of the file is written back byte for byte (encode_raw).
- BETWEEN SHAPES: the finest levels of all the drawn shapes compared in world coordinates (GRID_Q m): the second of two
  coincident triangles of the same material goes, when both shapes are the same kind, with the same detail sizes and
  the same collision type (so both are seen from as far, and hit alike).
- MATERIALS: a shape using two materials of the same definition draws them as one (one draw call less); names listed in
  a shape and used by no triangle go; two files defining one name differently (the FLP stations: whichever the
  game loads last dresses both) get a name each; mp_ materials nothing names go with the textures only they had.
- TEXTURES: files with the same picture become one, when they are used the same way (colour or data).
- FILES: shapes, forest item types and forest files with nothing in them.
Counted and left alone: whatever lies outside the terrain (the backdrop and the far lake are scenery), the TSStatics
showing the same thing, the far imposters standing on a real tree, what the ground far from any road costs
(report "far_from_roads").
Changes shape material names: run it AFTER the steps that pick faces by material name.
Refuses a second run: writes art/clean.txt and does nothing on a level that has it.

    python perf_clean.py <folder that holds levels/> [report.json]
"""
import collections, glob, hashlib, json, os, re, shutil, struct, sys, tempfile, time, uuid
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import cdae
import lite
import tilepool
from config import LEVEL_NAME, TER_X0, TER_Y0, TER_SIZE, TER_SQUARE

MARK = "art/clean.txt"
HERE = os.path.dirname(os.path.abspath(__file__))
STACK = 0.05            # m, two plants this close are one plant twice
UNDER = 0.10            # m, the top of a hidden plant is at least this much under the lowest ground around it
LAKE_DEPTH = 1.0        # m of water at the trunk
SHORE = 4.0             # m from dry ground: nearer, a tree of the bank whose ground was cut lower
PROP_DEPTH = 1.2        # m of water: no piece of furniture is higher
ROOT_R = 0.25           # m
ROOT_Z = 0.10           # m, higher over the asphalt it stands on a kerb, an island or a tub
LANE_IN = 0.30          # m
CARRIAGE = r"mp_road_(asphalt|sett|cobble)"
ROAD_SHAPES = r"roads/(road_m3_|road_[-+]|roundabout_fill)"
PLANT = r"(edge_|far_|skin_|tree_|lush_|holm_oak|cypress|fanpalm|italy_palm|generibush|fluffy_bush)"
FURNITURE = r"prop_.*(bench|chair|table|planter|drum|bin|dumpster|pallet)"
AREA_MIN = 1e-10        # m^2, a triangle under it is a line
GRID_Q, GRID_OFF = 0.004, 0.0013    # m, corners in the same cell coincide (off the whole millimetres of the sources)
BUCKETS = 16
FAR_ROAD = 1500.0       # m
IMAGE = (".png", ".dds", ".jpg", ".jpeg")
COLOUR_SLOTS = ("baseColorMap", "colorMap", "emissiveMap", "specularMap", "overlayMap")
REC = np.dtype([("h", "<u8"), ("sid", "<u2"), ("mesh", "<u2"), ("tri", "<u4"), ("mat", "<u2"), ("wind", "u1")])


# --- .cdae -----------------------------------------------------------------------------------------------------------
def encode_raw(d):
    """The bytes of a decoded shape (cdae.read), the exact inverse of cdae.decode: nothing is laid out anew."""
    out = bytearray()
    p = cdae._pack
    for k in ("smallestVisibleSize", "smallestVisibleDL", "radius", "tubeRadius", "center", "bounds"):
        p(out, d[k])
    for name in cdae.SHAPE_VECTORS:
        for v in d[name]:
            p(out, v)
    p(out, len(d["names"]))
    for s in d["names"]:
        p(out, s)
    p(out, len(d["meshes"]))
    for m in d["meshes"]:
        p(out, m["type"])
        if m["type"] == 4:
            continue
        for k in ("numFrames", "numMatFrames", "parentMesh", "bounds", "center", "radius"):
            p(out, m[k])
        for name in cdae.MESH_VECTORS:
            for v in m[name]:
                p(out, v)
        p(out, m["vertsPerFrame"])
        p(out, m["flags"])
    p(out, d["numSequences"])
    p(out, len(d["materials"]))
    for m in d["materials"]:
        for k in ("name", "flags", "reflectanceMap", "bumpMap", "detailMap", "detailScale", "reflectionAmount"):
            p(out, m[k])
    header = cdae.packb(dict(d["header"], bodysize=len(out)))
    return struct.pack("<II", d["version"], len(header)) + header + bytes(out)


def vec(m, name, dtype, cols):
    return np.frombuffer(m[name][2], dtype).reshape(-1, cols)


def set_vec(m, name, a):
    m[name] = (len(a), m[name][1], a.tobytes())


def tri_materials(m):
    tm = np.zeros(m["indices"][0] // 3, np.int64)
    for s, c, f in vec(m, "primitives", "<i4", 3):
        tm[s // 3:(s + c) // 3] = f & cdae.PRIM_MATERIAL_MASK
    return tm


def set_tris(m, I, TM):
    """New triangles of a mesh: grouped by material, one primitive each; the vertices nobody uses go, equal ones join."""
    o = np.argsort(TM, kind="stable")
    I, TM = I[o], TM[o]
    n = m["verts"][0]
    names = [k for k in ("verts", "tverts", "tverts2", "norms", "encodedNorms", "tangents", "colors") if m[k][0] == n]
    A = {k: vec(m, k, "<u4", m[k][1] // 4) if m[k][1] % 4 == 0 else vec(m, k, "u1", m[k][1]) for k in names}
    used = np.zeros(n, bool)
    used[I] = True
    u = np.flatnonzero(used)
    h = row_hash(np.concatenate([np.ascontiguousarray(A[k][u]).view("u1").reshape(len(u), -1) for k in names], 1))
    _, first, inv = np.unique(h, return_index=True, return_inverse=True)
    order = np.sort(first)                                  # the order of the file stays
    rank = np.empty(len(first), np.int64)
    rank[np.argsort(first)] = np.arange(len(first))
    new = np.zeros(n, np.int64)
    new[u] = rank[inv.ravel()]
    for k in names:
        set_vec(m, k, A[k][u[order]])
    set_vec(m, "indices", new[I].astype("<u4").reshape(-1))
    out = b"".join(struct.pack("<3i", int(i[0]) * 3, len(i) * 3, cdae.PRIM_TRIANGLES | cdae.PRIM_INDEXED | int(k))
                   for k in np.unique(TM) for i in [np.flatnonzero(TM == k)])
    m["primitives"] = (len(out) // 12, 12, out)
    m["vertsPerFrame"] = len(order)
    return n - len(u), len(u) - len(order)


def drawn_meshes(d):
    """[(level, detail index, size, mesh index)] of the drawn and collision details."""
    det = np.frombuffer(d["details"][2], "<i4").reshape(-1, 13)
    size = np.frombuffer(d["details"][2], "<f4").reshape(-1, 13)[:, 3]
    objs = np.frombuffer(d["objects"][2], "<i4").reshape(-1, 6)
    return [(int(det[k, 2]), k, float(size[k]), int(ob[2] + det[k, 2])) for k in range(len(det)) for ob in objs
            if det[k, 2] < ob[1] and d["meshes"][ob[2] + det[k, 2]]["type"] == 0]


def set_poly_counts(d):
    det = np.frombuffer(d["details"][2], "<i4").reshape(-1, 13).copy()
    tot = collections.Counter()
    for _, k, _, i in drawn_meshes(d):
        tot[k] += d["meshes"][i]["indices"][0] // 3
    for k in range(len(det)):
        det[k, 6] = tot[k]
    d["details"] = (len(det), 52, det.tobytes())


def mix(h):
    h = np.asarray(h, np.uint64).copy()
    h ^= h >> np.uint64(30)
    h *= np.uint64(0xBF58476D1CE4E5B9)
    h ^= h >> np.uint64(27)
    h *= np.uint64(0x94D049BB133111EB)
    return h ^ (h >> np.uint64(31))


def row_hash(a):
    """A 64-bit hash of every row of a (n, k) array of 32-bit words."""
    a = np.ascontiguousarray(a).view("<u4").reshape(len(a), -1)
    h = np.zeros(len(a), np.uint64)
    for j in range(a.shape[1]):
        h = mix(h + a[:, j].astype(np.uint64) + np.uint64(0x9E3779B97F4A7C15))
    return h


def rotated(c):
    """Triangles as rows of corner keys, turned to start at the smallest: equal rows = same corners, same winding."""
    k = np.argmin(c, 1)[:, None]
    return np.take_along_axis(c, (k + np.arange(3)) % 3, 1)


def later_copies(*cols):
    """True for every row seen before (the first one, in order, stays)."""
    h = np.zeros(len(cols[0]), np.uint64)
    for c in cols:
        h = mix(h + np.asarray(c).astype(np.uint64) + np.uint64(0x9E3779B97F4A7C15))
    _, first = np.unique(h, return_index=True)
    out = np.ones(len(h), bool)
    out[first] = False
    return out


CANON, RENAME, DEAD = {}, {}, {}


def _init(canon, rename):
    global CANON, RENAME
    CANON, RENAME = canon, rename


def clean_shape(path):
    """One shape: materials joined and renamed, triangles without area or drawn twice and spare vertices out."""
    st = collections.Counter()
    d = cdae.read(path)
    folder = os.path.basename(os.path.dirname(path))
    names = [RENAME.get((folder, m["name"]), m["name"]) for m in d["materials"]]
    st["materials_renamed"] = sum(n != m["name"] for n, m in zip(names, d["materials"]))
    col = path.endswith("_col.cdae")
    # materials of the same definition: the first of them in the shape stands for all
    first, to = {}, []
    used = np.zeros(len(names), bool)
    M = [m for m in d["meshes"] if m["type"] == 0]
    for m in M:
        if m["primitives"][0]:
            used[vec(m, "primitives", "<i4", 3)[:, 2] & cdae.PRIM_MATERIAL_MASK] = True
    for i, n in enumerate(names):
        to.append(first.setdefault(CANON.get(n, n), i) if used[i] else i)
    to = np.array(to, np.int64)
    live = np.unique(to[used])
    st["materials_unused"] = int((~used).sum())
    st["materials_joined"] = int(used.sum() - len(live))
    slot = np.zeros(len(names), np.int64)
    slot[live] = np.arange(len(live))
    top = {i for l, _, s, i in drawn_meshes(d) if l == 0 and s > 0}
    changed = st["materials_renamed"] > 0 or len(live) < len(names)
    for i, m in enumerate(d["meshes"]):
        if m["type"] or not m["indices"][0]:
            continue
        kind = "col" if col else "top" if i in top else "far"
        V = vec(m, "verts", "<f4", 3)
        I = vec(m, "indices", "<u4", 3).astype(np.int64)
        tm = to[tri_materials(m)]
        P = V[I].astype(np.float64)
        out = np.cross(P[:, 2] - P[:, 0], P[:, 1] - P[:, 0])                    # outwards: the engine winds clockwise
        area = np.linalg.norm(out, axis=1) / 2
        c = row_hash(V + np.float32(0))[I]                  # + 0: -0.0 and 0.0 are one place
        flat = (c[:, 0] == c[:, 1]) | (c[:, 1] == c[:, 2]) | (c[:, 0] == c[:, 2]) | (area < AREA_MIN)
        r = rotated(c)
        # two copies may differ in colour, texture place or normals. At the same depth the one drawn last is seen: it
        # stays, unless its normals look into the solid and those of another copy do not
        lit = np.ones(len(I), bool)
        if m["norms"][0] == len(V):
            lit = (vec(m, "norms", "<f4", 3)[I].sum(1) * out).sum(1) > 0
        k = np.flatnonzero(~flat)
        k = k[np.lexsort((k, lit[k]))[::-1]]
        twice = np.zeros(len(I), bool)
        twice[k[later_copies(r[k, 0], r[k, 1], r[k, 2], tm[k])]] = True
        keep = ~(flat | twice)
        prims = m["primitives"][0]
        st[f"{kind}_tris"] += len(I)
        st[f"{kind}_no_area"] += int(flat.sum())
        st[f"{kind}_twice"] += int(twice.sum())
        spare = not np.bincount(I[keep].ravel(), minlength=len(V)).all() if keep.any() else False
        joined = len(np.unique(slot[tm])) < prims
        if not (flat.any() or twice.any() or spare or joined or len(live) < len(names)):
            continue
        if not keep.any():
            if len(M) == 1:
                continue                                    # never an empty shape
            d["meshes"][i] = {"type": 4}
            changed = True
            continue
        a, b = set_tris(m, I[keep], slot[tm[keep]])
        st["verts_unused"] += a
        st["verts_equal"] += b
        st["draw_calls"] += prims - m["primitives"][0] if kind == "top" else 0
        changed = True
    if changed:
        if len(live) < len(names) or st["materials_renamed"]:
            d["materials"] = [dict(d["materials"][i], name=names[i], reflectanceMap=k) for k, i in enumerate(live)]
        set_poly_counts(d)
        b = encode_raw(d)
        st["bytes"] = os.path.getsize(path) - len(b)
        st["shapes_written"] = 1
        lite.write(path, b)
    return path, st


def corners(args):
    """The finest level of a drawn TSStatic as REC rows: a hash of its corners in the world, whatever their order."""
    sid, path, o, mat_ids = args
    d = cdae.read(path)
    ids = np.array([mat_ids[m["name"]] for m in d["materials"]])
    R = np.array(o.get("rotationMatrix") or [1, 0, 0, 0, 1, 0, 0, 0, 1], float).reshape(3, 3)
    S, p = np.array(o.get("scale") or [1, 1, 1], float), np.array(o["position"], float)
    out = []
    for l, _, size, i in drawn_meshes(d):
        m = d["meshes"][i]
        if l or size < 0 or not m["indices"][0]:
            continue
        W = vec(m, "verts", "<f4", 3).astype(np.float64) * S @ R + p
        t = row_hash(np.floor((W + GRID_OFF) / GRID_Q).astype(np.int32))[vec(m, "indices", "<u4", 3)]
        r, s = rotated(t), np.sort(t, 1)
        a = np.empty(len(t), REC)
        a["h"] = mix(mix(s[:, 0]) * np.uint64(3) + mix(s[:, 1] + np.uint64(7)) * np.uint64(5) + s[:, 2])
        a["sid"], a["mesh"], a["tri"] = sid, i, np.arange(len(t))
        a["mat"], a["wind"] = ids[tri_materials(m)], r[:, 1] > r[:, 2]
        out.append(a[(s[:, 0] != s[:, 1]) & (s[:, 1] != s[:, 2])])
    a = np.concatenate(out) if out else np.empty(0, REC)
    return a[np.argsort(a["h"] >> np.uint64(60), kind="stable")]


def drop_tris(args):
    path, dead = args
    d = cdae.read(path)
    n = 0
    for i in np.unique(dead[:, 0]):
        m = d["meshes"][i]
        I = vec(m, "indices", "<u4", 3).astype(np.int64)
        keep = np.ones(len(I), bool)
        keep[dead[dead[:, 0] == i, 1]] = False
        if not keep.any():
            continue
        set_tris(m, I[keep], tri_materials(m)[keep])
        n += int((~keep).sum())
    set_poly_counts(d)
    lite.write(path, encode_raw(d))
    return path, n


def between_shapes(lv, statics, ex, st):
    """Coincident triangles of the same material in two shapes (or, a few mm apart, in one)."""
    rows, times = [], collections.Counter(lite.rel_shape(o) for o in statics)
    for o in statics:
        r = lite.rel_shape(o)
        # a shape placed twice cannot lose a triangle for one of its places
        if r and r.endswith(".cdae") and not r.endswith("_col.cdae") and times[r] == 1:
            rows.append((r, o))
    kind, mats = [], set()
    for r, o in rows:
        d = cdae.read(f"{lv}/art/shapes/{r}")
        mats |= {m["name"] for m in d["materials"]}
        sizes = np.frombuffer(d["details"][2], "<f4").reshape(-1, 13)[:, 3]
        kind.append((re.sub(r"[-+_]?[-+]?\d.*", "", r), tuple(sizes.tolist()), o.get("collisionType")))
    ids = {m: i for i, m in enumerate(sorted(mats))}
    code = {k: i for i, k in enumerate(sorted(set(kind), key=repr))}
    kind = np.array([code[k] for k in kind])
    tmp = tempfile.mkdtemp(prefix="clean_", dir=os.path.dirname(os.path.dirname(lv)))
    dead = collections.defaultdict(list)
    try:
        B = [open(f"{tmp}/{k}", "wb") for k in range(BUCKETS)]
        jobs = [(i, f"{lv}/art/shapes/{r}", o, ids) for i, (r, o) in enumerate(rows)]
        for a in ex.map(corners, jobs, chunksize=16):
            st["compared_tris"] += len(a)
            cut = np.searchsorted(a["h"] >> np.uint64(60), np.arange(BUCKETS + 1))
            for k in range(BUCKETS):
                B[k].write(a[cut[k]:cut[k + 1]].tobytes())
        for f in B:
            f.close()
        for k in range(BUCKETS):
            a = np.fromfile(f"{tmp}/{k}", REC)
            a = a[np.lexsort((a["tri"], a["mesh"], a["sid"], a["wind"], a["mat"], a["h"]))]
            same = (a["h"][1:] == a["h"][:-1]) & (a["mat"][1:] == a["mat"][:-1])
            st["opposite_sides_kept"] += int((same & (a["wind"][1:] != a["wind"][:-1])).sum())
            for i in np.flatnonzero(same & (a["wind"][1:] == a["wind"][:-1])) + 1:
                x, y = a[i - 1], a[i]
                if x["sid"] == y["sid"]:
                    st["in_one_shape_mm_apart"] += 1
                elif kind[x["sid"]] == kind[y["sid"]]:
                    st["in_two_shapes"] += 1
                else:
                    st["in_two_kinds_kept"] += 1
                    continue
                dead[int(y["sid"])].append((int(y["mesh"]), int(y["tri"])))
    finally:
        shutil.rmtree(tmp)
    jobs = [(f"{lv}/art/shapes/{rows[s][0]}", np.array(v)) for s, v in sorted(dead.items())]
    st["removed"] = sum(n for _, n in ex.map(drop_tris, jobs, chunksize=4))


# --- forest ----------------------------------------------------------------------------------------------------------
def heights(lv):
    """Forest item type -> (height, crown radius) at scale 1, m."""
    with open(f"{HERE}/../dati/asset_bounds.json") as f:
        box = json.load(f)
    with open(f"{lv}/art/forest/managedItemData.json") as f:
        items = json.load(f)
    out = {}
    for t, o in items.items():
        s = o.get("shapeFile", "")
        own = os.path.join(os.path.dirname(os.path.dirname(lv)), s.lstrip("/"))
        if s in box:
            lo, hi = box[s]
        elif os.path.exists(own) and own.endswith(".dae"):
            with open(own) as f:
                a = [np.fromstring(x, float, sep=" ").reshape(-1, 3) for x in
                     re.findall(r'<float_array id="[^"]*(?:-pa|position)[^"]*"[^>]*>([^<]*)<', f.read())]
            if not a:
                continue
            a = np.concatenate(a)
            lo, hi = a.min(0), a.max(0)
        else:
            continue
        out[t] = (float(hi[2]), float(max(abs(lo[0]), abs(lo[1]), abs(hi[0]), abs(hi[1]))))
    return out


def expand(n):
    return np.repeat(np.arange(len(n)), n), np.arange(int(n.sum())) - np.repeat(np.cumsum(n) - n, n)


def over_tris(tri, q, cell=2.0):
    """The triangles over or under each point in plan -> (point, triangle, height there)."""
    lo = np.floor(tri[:, :, :2].min(1) / cell).astype(np.int64)
    n = np.floor(tri[:, :, :2].max(1) / cell).astype(np.int64) - lo + 1
    t, k = expand(n[:, 0] * n[:, 1])
    key = (lo[t, 0] + k % n[t, 0]) * 100003 + lo[t, 1] + k // n[t, 0]
    o = np.argsort(key, kind="stable")
    key, t = key[o], t[o]
    g = np.floor(q / cell).astype(np.int64)
    g = g[:, 0] * 100003 + g[:, 1]
    a = np.searchsorted(key, g)
    i, k = expand(np.searchsorted(key, g, "right") - a)
    t = t[a[i] + k]
    A, u, v, p = tri[t, 0], tri[t, 1] - tri[t, 0], tri[t, 2] - tri[t, 0], q[i] - tri[t, 0, :2]
    with np.errstate(all="ignore"):
        det = u[:, 0] * v[:, 1] - v[:, 0] * u[:, 1]
        s, r = (p[:, 0] * v[:, 1] - v[:, 0] * p[:, 1]) / det, (u[:, 0] * p[:, 1] - p[:, 0] * u[:, 1]) / det
        ok = (np.abs(det) > 1e-9) & (s >= 0) & (r >= 0) & (s + r <= 1)
    return i[ok], t[ok], (A[:, 2] + s * u[:, 2] + r * v[:, 2])[ok]


def in_carriageway(lv, statics, P):
    """Items with every point ROOT_R m round the root on a carriageway at their height."""
    out = np.zeros(len(P), bool)
    ring = ((0, 0), (ROOT_R, 0), (-ROOT_R, 0), (0, ROOT_R), (0, -ROOT_R))
    for o in statics:
        r = lite.rel_shape(o)
        if not r or not re.match(ROAD_SHAPES, r) or r.endswith("_col.cdae"):
            continue
        d = cdae.read(f"{lv}/art/shapes/{r}")
        L = lite.levels(d)
        road = np.array([bool(re.fullmatch(CARRIAGE, m["name"])) for m in d["materials"]])
        if not L or not road.any():
            continue
        W, T, TM = L[0][1] + np.asarray(o["position"], float), L[0][2], L[0][3]
        t = W[T[road[TM]]]
        t = t[np.abs(lite.face_normals(t.reshape(-1, 3), np.arange(len(t) * 3).reshape(-1, 3))[:, 2]) > 0.3]
        if not len(t):
            continue
        lo, hi = t.reshape(-1, 3).min(0), t.reshape(-1, 3).max(0)
        s = np.flatnonzero((P[:, 0] > lo[0]) & (P[:, 0] < hi[0]) & (P[:, 1] > lo[1]) & (P[:, 1] < hi[1]))
        all_in = np.ones(len(s), bool)
        for off in ring:
            i, _, z = over_tris(t, P[s, :2] + off)
            here = np.zeros(len(s), bool)
            up = P[s[i], 2] - z
            here[i[(up < ROOT_Z) & (up > -1.5)]] = True
            all_in &= here
        out[s[all_in]] = True
    return out


def in_lane(objs, P):
    """Points at least LANE_IN m inside the width of an AI road (DecalRoad), at its height."""
    A, B = [], []
    for o in objs:
        if o.get("class") == "DecalRoad" and float(o.get("drivability", 1)) > 0:
            n = np.array(o["nodes"], float)
            A.append(n[:-1])
            B.append(n[1:])
    out = np.zeros(len(P), bool)
    if not A:
        return out
    A, B = np.concatenate(A), np.concatenate(B)
    d = B - A
    for i, p in enumerate(P):
        k = np.clip(((p - A[:, :3])[:, :2] * d[:, :2]).sum(1) / np.maximum((d[:, :2] ** 2).sum(1), 1e-9), 0, 1)
        q = A + d * k[:, None]
        out[i] = ((np.hypot(q[:, 0] - p[0], q[:, 1] - p[1]) < q[:, 3] / 2 - LANE_IN) & (np.abs(q[:, 2] - p[2]) < 1.5)).any()
    return out


def family(t):
    """Plants that stand for each other: the verge tufts are one plant in some shapes, so are the clumps of a kind."""
    for p in ("edge_t", "edge_lawn", "edge_clump", "far_", "skin_"):
        if t.startswith(p):
            return p
    return "tree" if re.match(PLANT, t) else t


def clean_forest(lv, objs, statics, st, places):
    from scipy.ndimage import distance_transform_edt
    from scipy.spatial import cKDTree
    files = sorted(glob.glob(f"{lv}/forest/*.forest4.json"))
    lines, P, S, T, types, start = [], [], [], [], [], [0]
    for f in files:
        L = [l for l in open(f) if l.strip()]
        for l in L:
            o = json.loads(l)
            P.append(o["pos"])
            S.append(o.get("scale", 1.0))
            if not types or types[-1] != o["type"]:
                types.append(o["type"])
            T.append(len(types) - 1)
        lines.append(L)
        start.append(start[-1] + len(L))
    P, S, T = np.array(P, float), np.array(S, float), np.array(T)
    st["items"] = len(P)
    is_a = lambda rx: np.array([bool(re.match(rx, t)) for t in types])[T]
    plant, prop = is_a(PLANT), is_a(FURNITURE)
    dead = np.zeros(len(P), bool)

    def drop(what, m):
        m = m & ~dead
        dead[m] = True
        st[what] = int(m.sum())
        by = collections.Counter(types[k] for k in T[m])
        places[what] = {"by_type": dict(by.most_common()),
                        "first": [[types[T[i]], *np.round(P[i], 1).tolist()] for i in np.flatnonzero(m)[:40]]}

    # outside the terrain
    end = TER_SIZE * TER_SQUARE
    drop("outside_terrain", (P[:, 0] < TER_X0) | (P[:, 0] > TER_X0 + end) | (P[:, 1] < TER_Y0) | (P[:, 1] > TER_Y0 + end))
    # one plant twice
    names = sorted({family(t) for t in types})
    F = np.array([names.index(family(t)) for t in types])[T]
    pr = cKDTree(P).query_pairs(STACK, output_type="ndarray")
    pr = np.sort(pr[(F[pr[:, 0]] == F[pr[:, 1]]) & plant[pr[:, 0]]], 1)
    twice = np.zeros(len(P), bool)
    for a, b in pr[np.lexsort((pr[:, 1], pr[:, 0]))]:
        if not twice[a]:
            twice[b] = True
    drop("same_plant_twice", twice)
    # a far imposter on a measured tree
    far, real = is_a("far_"), is_a(r"(tree_|holm_oak|cypress_tree)")
    if far.any() and real.any():
        near = cKDTree(P[real]).query(P[far])[0]
        st["far_imposter_on_a_real_tree_1m"] = int((near < 1.0).sum())
        st["far_imposter_real_tree_nearest_cm"] = int(near.min() * 100)
    # under the ground: the whole crown circle, at its lowest
    hr = heights(lv)
    H = np.array([hr.get(t, (np.inf, 0))[0] for t in types])[T] * S
    R = np.array([hr.get(t, (np.inf, 0))[1] for t in types])[T] * S
    st["types_without_height"] = sum(t not in hr for t in types)
    g = lite.terrain_at(P[:, 0], P[:, 1])
    sel = np.flatnonzero(plant & (P[:, 2] + H < g - UNDER))
    low = np.full(len(sel), np.inf)
    for r in (0.5, 1.0):
        for a in np.arange(8) * np.pi / 4:
            low = np.minimum(low, lite.terrain_at(P[sel, 0] + np.cos(a) * R[sel] * r, P[sel, 1] + np.sin(a) * R[sel] * r))
    m = np.zeros(len(P), bool)
    m[sel[P[sel, 2] + H[sel] < low - UNDER]] = True
    drop("under_the_terrain", m)
    # in the lake: the water blocks lie at the lake's level, wet where the ground is lower
    lake = [(np.array(o["position"], float), np.array(o["scale"], float)) for o in objs if o.get("class") == "WaterBlock"]
    wet, level = np.zeros(len(P), bool), np.full(len(P), -np.inf)
    for p, s in lake:
        i = (np.abs(P[:, 0] - p[0]) < s[0] / 2) & (np.abs(P[:, 1] - p[1]) < s[1] / 2) & (g < p[2])
        wet |= i
        level[i] = p[2]
    st["standing_in_the_lake"] = int(wet.sum())
    shore = np.zeros(len(P))
    if wet.any():
        step = 2                                            # every second terrain post: 3 m
        dry = lite.H[::step, ::step] >= max(p[2] for p, _ in lake)
        D = distance_transform_edt(~dry).astype(np.float32) * step * TER_SQUARE
        w = np.flatnonzero(wet)
        c = np.clip(np.round((P[w, 0] - TER_X0) / TER_SQUARE / step).astype(int), 0, D.shape[1] - 1)
        r = np.clip(np.round((P[w, 1] - TER_Y0) / TER_SQUARE / step).astype(int), 0, D.shape[0] - 1)
        shore[w] = D[r, c]
        del D
    deep = level - g
    top = P[:, 2] + np.where(np.isfinite(H), H, 1e9)
    drop("under_water", wet & ((plant & (top < level)) | (prop & (level - P[:, 2] > PROP_DEPTH))))
    drop("trees_standing_in_the_lake", wet & plant & (deep > LAKE_DEPTH) & (shore > SHORE))
    m = plant & in_carriageway(lv, statics, P)
    st["rooted_on_road_asphalt"] = int(m.sum())
    m[m] = in_lane(objs, P[m])
    drop("in_a_driven_lane", m)

    for f, L, a in zip(files, lines, start):
        bad = dead[a:a + len(L)]
        if bad.any():
            lite.write(f, "".join(l for l, b in zip(L, bad) if not b).encode())
    st["removed"] = int(dead.sum())
    return P[~dead], [types[k] for k in T[~dead]]


def empty_types(lv, st):
    """Forest files without items, their item types and the shapes only they named."""
    f = f"{lv}/art/forest/managedItemData.json"
    with open(f) as fo:
        items = json.load(fo)
    n = {os.path.basename(p)[:-len(".forest4.json")]: p for p in glob.glob(f"{lv}/forest/*.forest4.json")}
    full = {t for t, p in n.items() if os.path.getsize(p) > 2}
    rest = "\n".join(open(p, errors="replace").read() for p in texts(lv) if p != f)
    words = set(re.findall(r"[\w.+-]+", rest))
    gone = [t for t in items if t not in full and t not in words]
    keep = {t: o for t, o in items.items() if t not in gone}
    for t in gone:
        if t in n:
            os.remove(n[t])
        s = items[t].get("shapeFile", "")
        base = os.path.basename(s)
        own = f"{lv}/art/shapes/{s.split(f'/{LEVEL_NAME}/art/shapes/')[-1]}"
        if f"/{LEVEL_NAME}/" in s and base not in rest and all(o.get("shapeFile") != s for o in keep.values()) \
                and os.path.exists(own):
            os.remove(own)
            st["shapes_removed"] += 1
    st["empty_item_types_removed"] = len(gone)
    if gone:
        lite.write(f, json.dumps(keep, indent=1).encode())
    return gone


# --- materials and textures ------------------------------------------------------------------------------------------
def texts(lv):
    """Every text file that can name something, but the forest items (type names only)."""
    root = os.path.dirname(os.path.dirname(lv))
    out = [p for p in glob.glob(f"{root}/**/*", recursive=True)
           if p.lower().endswith((".json", ".lua", ".dae", ".cs", ".prefab", ".ini", ".txt", ".html", ".js"))]
    return sorted(p for p in out if not p.endswith(".forest4.json") and os.path.isfile(p))


def body(o):
    return json.dumps({k: v for k, v in o.items() if k not in ("name", "mapTo", "persistentId")}, sort_keys=True)


def picture(path):
    """The pixels of a picture, whatever its compression; of a DDS the file."""
    if not path.lower().endswith(".dds"):
        try:
            from PIL import Image
            with Image.open(path) as im:
                return hashlib.md5(repr((im.size, im.mode, sorted(im.info.get("transparency", b"")
                                         if isinstance(im.info.get("transparency"), bytes) else [])
                                         )).encode() + (im.convert("RGBA") if im.mode == "P" else im).tobytes()).hexdigest()
        except Exception:
            pass
    with open(path, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()


def pixels(path):
    from PIL import Image
    try:
        with Image.open(path) as im:
            return im.size[0] * im.size[1]
    except Exception:
        return 0


def read_materials(lv):
    M = {}
    for f in sorted(glob.glob(f"{lv}/**/*.materials.json", recursive=True)):
        with open(f) as fo:
            M[f] = json.load(fo)
    return M


def same_textures(lv, M, st):
    """Files with the same picture used the same way: the materials point at the first."""
    slots = collections.defaultdict(set)

    def walk(x, key):
        if isinstance(x, dict):
            for k, v in x.items():
                walk(v, k)
        elif isinstance(x, list):
            for v in x:
                walk(v, key)
        elif isinstance(x, str) and x.lower().endswith(IMAGE):
            slots[x.lstrip("/")].add("colour" if key in COLOUR_SLOTS else "data" if key.endswith("Map") else key)
    walk(list(M.values()), "")
    root = os.path.dirname(os.path.dirname(lv))
    first, dup = {}, {}
    for p in sorted(slots):
        if not os.path.exists(f"{root}/{p}"):
            continue
        m = re.search(r"\.(color|data|normal)\.\w+$", p)
        key = (picture(f"{root}/{p}"), m.group(1) if m else "", tuple(sorted(slots[p])))
        if first.setdefault(key, p) != p:
            dup[p] = first[key]

    def point(x):
        if isinstance(x, dict):
            return {k: point(v) for k, v in x.items()}
        if isinstance(x, list):
            return [point(v) for v in x]
        if isinstance(x, str) and x.lstrip("/") in dup:
            return ("/" if x.startswith("/") else "") + dup[x.lstrip("/")]
        return x
    st["textures_same_picture"] = len(dup)
    st["textures_same_picture_pixels"] = sum(pixels(f"{root}/{p}") for p in dup)
    return {f: point(m) for f, m in M.items()}


def one_name_each(lv, M, used_in, st, notes):
    """A name defined differently in two files: the second set gets a name of its own, when each set dresses only the
    shapes of its folder. Equal definitions: the second goes."""
    where = collections.defaultdict(list)
    for f, m in M.items():
        for k, o in m.items():
            if o.get("class") == "Material":
                where[k].append(f)
    rename = {}
    for k, fs in sorted(where.items()):
        if len(fs) < 2:
            continue
        folders = [os.path.basename(os.path.dirname(f)) for f in fs]
        if len({body(M[f][k]) for f in fs}) == 1:
            for f in fs[1:]:
                del M[f][k]
            st["materials_defined_twice_removed"] += len(fs) - 1
        elif len(set(folders)) == len(fs) and used_in[k] <= set(folders):
            for f, d in list(zip(fs, folders))[1:]:
                o = M[f].pop(k)
                new = f"{k}_{d}"
                M[f][new] = dict(o, name=new, mapTo=new, persistentId=str(uuid.uuid5(uuid.NAMESPACE_URL, new)))
                rename[(d, k)] = new
        else:
            notes.append(f"{k}: defined differently in {[os.path.relpath(f, lv) for f in fs]}, used in {sorted(used_in[k])}")
    st["materials_two_definitions_renamed"] = len(rename)
    return rename


def drop_unused(lv, M, used, st, notes):
    """The mp_ materials (names of this pipeline) nothing uses, then the textures nothing names any more."""
    mfiles = set(M)
    other = "\n".join(open(p, errors="replace").read() for p in texts(lv) if p not in mfiles)
    words = set(re.findall(r"[\w.+-]+", other)) | used
    words |= {w[:-4] for w in words if w.endswith("-mat")}
    gone = 0
    for f, m in M.items():
        for k in [k for k, o in m.items() if o.get("class") == "Material" and k not in words]:
            if k.startswith("mp_"):
                del m[k]
                gone += 1
            else:
                notes.append(f"material {k} ({os.path.relpath(f, lv)}): named by no file of the level, "
                             "maybe by a shape of the game: kept")
    st["materials_unused_removed"] = gone
    named = other + "\n".join(json.dumps(m) for m in M.values())
    n = 0
    for dirpath, _, fs in os.walk(lv):
        for f in sorted(fs):
            p = os.path.join(dirpath, f)
            stem = re.sub(r"(\.(color|data|normal))?\.\w+$", "", f)
            if not f.lower().endswith(IMAGE) or ".dae.imposter" in f or stem in named:
                continue
            st["textures_removed_pixels"] += pixels(p)
            st["textures_removed_bytes"] += os.path.getsize(p)
            os.remove(p)
            n += 1
    st["textures_removed"] = n


def write_materials(M, old):
    for f, m in M.items():
        if f not in old or m == old[f]:
            continue
        if m:
            lite.write(f, json.dumps(m, indent=1).encode())
        else:
            os.remove(f)


# --- counted only ----------------------------------------------------------------------------------------------------
def outside(lv, objs, st, notes):
    """TSStatics wholly or partly off the terrain, and pairs that show the same shape at the same place."""
    end = TER_SIZE * TER_SQUARE
    seen = collections.Counter()
    for o in objs:
        r = lite.rel_shape(o) if o.get("class") == "TSStatic" else None
        if not r or not r.endswith(".cdae"):
            continue
        p = np.array(o["position"], float)
        seen[(r, tuple(np.round(p, 2)), str(o.get("rotationMatrix")))] += 1
        b = np.array(cdae.read(f"{lv}/art/shapes/{r}")["bounds"], float)
        if o.get("rotationMatrix") or o.get("scale"):
            e = np.abs(b).max() * max(o.get("scale") or [1])
            b = np.array([-e] * 3 + [e] * 3)
        lo, hi = p + b[:3], p + b[3:]
        if hi[0] < TER_X0 or lo[0] > TER_X0 + end or hi[1] < TER_Y0 or lo[1] > TER_Y0 + end:
            st["statics_outside_terrain"] += 1
            notes.append(f"{r} is outside the terrain")
        elif lo[0] < TER_X0 or hi[0] > TER_X0 + end or lo[1] < TER_Y0 or hi[1] > TER_Y0 + end:
            st["statics_across_the_border"] += 1
            notes.append(f"{r} reaches over the border of the terrain (kept)")
    st["statics_same_shape_same_place"] = sum(n - 1 for n in seen.values())


def far_from_roads(lv, objs, P, types):
    """What lies more than FAR_ROAD m from the roads (every surfaced road and trail; carriageways only)."""
    from scipy.spatial import cKDTree
    pts = {"any_road_or_trail": [], "carriageways": []}
    shapes = []
    for o in objs:
        r = lite.rel_shape(o) if o.get("class") == "TSStatic" else None
        if not r or not r.endswith(".cdae") or r.startswith("backdrop"):
            continue
        d = cdae.read(f"{lv}/art/shapes/{r}")
        p = np.array(o["position"], float)
        top = [m for l, _, s, i in drawn_meshes(d) if l == 0 for m in [d["meshes"][i]]]
        if not r.endswith("_col.cdae"):
            shapes.append((r, *(p[:2] + np.array(d["center"][:2])), sum(m["indices"][0] // 3 for m in top)))
        if re.match(ROAD_SHAPES, r) and not r.endswith("_col.cdae"):
            names = [m["name"] for m in d["materials"]]
            for m in top:
                W, I, tm = vec(m, "verts", "<f4", 3) + p, vec(m, "indices", "<u4", 3), tri_materials(m)
                for key, rx in (("any_road_or_trail", r"mp_(road|path)_(?!wall)"), ("carriageways", CARRIAGE)):
                    ok = np.array([bool(re.match(rx, n)) for n in names])
                    v = np.unique(I[ok[tm]])
                    pts[key].append(np.unique(np.round(W[v, :2] / 8).astype(np.int64), axis=0) * 8.0)
    out = {}
    for key, L in pts.items():
        t = cKDTree(np.unique(np.concatenate(L), axis=0))
        far = t.query(P[:, :2])[0] > FAR_ROAD
        sf = t.query(np.array([s[1:3] for s in shapes]))[0] > FAR_ROAD
        tris = collections.Counter()
        for s, f in zip(shapes, sf):
            tris[s[0].split("/")[0]] += s[3] * int(f)
        fam = collections.Counter(family(types[i]) for i in np.flatnonzero(far))
        out[key] = {"forest_items": int(far.sum()), "by_family": dict(fam.most_common()),
                    "shapes": int(sf.sum()), "finest_triangles": int(sum(tris.values())),
                    "triangles_by_folder": {k: v for k, v in tris.most_common() if v}}
    return out


# --- the step --------------------------------------------------------------------------------------------------------
def clean_step(root, report=None, workers=None):
    workers = workers or tilepool.workers()
    t0 = time.time()
    lv = os.path.join(os.path.abspath(root), "levels", LEVEL_NAME)
    if os.path.exists(f"{lv}/{MARK}"):
        print("clean: this level was already cleaned", flush=True)
        return {}
    said = lambda s: print(f"clean: {s} ({time.time() - t0:.0f} s)", flush=True)
    rep = {k: collections.Counter() for k in ("outside", "forest", "materials", "shapes", "between_shapes")}
    notes, places = [], {}
    objs = [json.loads(l) for f in lite.items_files(lv) for l in open(f) if l.strip()]
    statics = [o for o in objs if o.get("class") == "TSStatic"]
    outside(lv, objs, rep["outside"], notes)
    said(f"outside {dict(rep['outside'])}")

    lite.H, _ = lite.read_terrain(lv)
    P, types = clean_forest(lv, objs, statics, rep["forest"], places)
    lite.H = None
    rep["forest"]["empty"] = len(empty_types(lv, rep["forest"]))
    said(f"forest {dict(rep['forest'])}")

    # materials: textures first (two materials may become one definition), then names, then the shapes
    shapes = sorted(glob.glob(f"{lv}/art/shapes/**/*.cdae", recursive=True))
    old = read_materials(lv)
    M = same_textures(lv, old, rep["materials"])
    M = {f: dict(m) for f, m in M.items()}
    used_in = collections.defaultdict(set)
    for p in shapes:
        for m in cdae.read(p)["materials"]:
            used_in[m["name"]].add(os.path.basename(os.path.dirname(p)))
    rename = one_name_each(lv, M, used_in, rep["materials"], notes)
    defs = {k: o for m in M.values() for k, o in m.items() if o.get("class") == "Material"}
    # translucent layers are drawn in the order of their names' slots: never joined
    canon = {k: hashlib.md5(body(o).encode()).hexdigest() for k, o in defs.items() if not o.get("translucent")}
    rep["materials"]["same_definition"] = len(canon) - len(set(canon.values()))
    missing = sorted(set(used_in) - set(defs) - {k for _, k in rename})
    if missing:
        notes.append(f"materials used by shapes and defined nowhere in the level: {missing}")
    said(f"materials {dict(rep['materials'])}")

    with ProcessPoolExecutor(max(1, workers), initializer=_init, initargs=(canon, rename)) as ex:
        for _, st in ex.map(clean_shape, shapes, chunksize=16):
            rep["shapes"].update(st)
        said(f"shapes {dict(rep['shapes'])}")
        between_shapes(lv, statics, ex, rep["between_shapes"])
        said(f"between shapes {dict(rep['between_shapes'])}")

    used = {m["name"] for p in shapes for m in cdae.read(p)["materials"]}
    write_materials(M, old)
    drop_unused(lv, M, used, rep["materials"], notes)
    write_materials(M, read_materials(lv))
    said(f"materials {dict(rep['materials'])}")

    there = {lite.rel_shape(o) for o in statics if f"/{LEVEL_NAME}/" in str(o.get("shapeName"))}
    lost = [r for r in there if r and not os.path.exists(f"{lv}/art/shapes/{r}")]
    if lost:
        raise RuntimeError(f"clean: TSStatic without a shape: {lost[:5]}")
    idle = [os.path.relpath(p, lv) for p in shapes if os.path.relpath(p, f"{lv}/art/shapes") not in there]
    rep["shapes"]["unreferenced"] = len(idle)
    notes += [f"{p}: no TSStatic uses it (kept)" for p in idle]
    out = {k: dict(v) for k, v in rep.items()}
    out["far_from_roads"] = far_from_roads(lv, objs, P, types)
    said(f"far from roads {out['far_from_roads']}")
    out.update(notes=notes, places=places, seconds=round(time.time() - t0))
    lite.write(f"{lv}/{MARK}", json.dumps({k: out[k] for k in rep}).encode())
    if report:
        lite.write(report, json.dumps(out, indent=1).encode())
    return out


if __name__ == "__main__":
    clean_step(sys.argv[1], report=sys.argv[2] if len(sys.argv) > 2 else None,
               workers=int(os.environ.get("PATCH_WORKERS", "1")))
