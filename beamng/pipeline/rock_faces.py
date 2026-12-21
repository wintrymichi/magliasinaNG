"""Finish step rock_faces (2026-12-21): the rock of the cut slopes made of BeamNG's own rock meshes, as the vanilla levels
build their cliffs.

michi's screenshots of the Cantonale Magliaso - Pura (nightly/v3.4, 2026-12-21) showed the rock faces of the steep skin
(steep_skin, mp_steep_rock) as pale blue-grey sheets with a flagstone pattern over whole slopes, about three times as
bright as the dark mossy ground round them (sampled in the screenshot: 130,144,160 against 39,59,32), with hard edges.
michi: "guarda come sono costruite tipo cliff di BeamNG e prendi spunto". Italy (the level the map takes its look from)
builds its cliffs out of ~30,000 rock meshes laid as forest items on the terrain's steep faces: italy_rockface_tall_wide
(13 x 5 x 13 m), _tall_narrow, _short_wide, the boulders and the small pieces, turned every way, scaled 0.8-1.5 and
mostly sunk in the slope, so a cliff is a heap of real rock with the terrain showing between the pieces.

This step does the same on the skin's rock: it samples the mp_steep_rock triangles of every skin tile, and on each
patch of rock lays one of Italy's rockface meshes, its thin side along the face's normal (the slabs) or turned at random
(the boulders), sunk so that only PROTRUDE m stands out of the face, as forest items (the game's own shapes, materials,
LODs and collision; the types are declared in art/forest/managedItemData.json as vanilla_plants does). Nothing of a
piece may come within ROAD_CLEAR m of a road, pavement or yard surface over it, nor into a wall or a building.
The skin's own rock material under the pieces takes the game's t_dirt_rocky (the terrain's Rock layer) instead of the
pale procedural rock texture: with the same vertex colours it comes out about as dark as the ground (121 against 180
mean), so the gaps between the pieces read as rocky earth (steep_skin.materials writes the same for a new build).

Idempotent: a second run first removes the items it wrote (the types of MODELS) and lays the same again (fixed seed).
Works on .dae and .cdae skin shapes (a released level has .cdae).
"""
import glob, json, os, re, time
import numpy as np
import bng
from config import LEVEL_NAME

IT = "/levels/italy/art/shapes/rocks/"
# name: (finest-detail bounding box min, max in the shape's frame, measured on italy.zip of BeamNG 0.41, kind)
MODELS = {
    "italy_rockface_tall_wide": ((-6.53, -1.86, -2.26), (6.38, 3.26, 10.98), "slab"),
    "italy_rockface_tall_narrow": ((-2.85, -1.28, -1.83), (2.88, 3.24, 11.07), "slab"),
    "italy_rockface_short_wide": ((-5.27, -1.48, -1.46), (5.24, 1.44, 1.42), "slab"),
    "italy_rockface_boulder_1": ((-1.38, -1.48, -1.47), (1.37, 1.87, 1.65), "boulder"),
    "italy_rockface_boulder_2": ((-1.32, -1.21, -0.90), (1.44, 1.17, 1.23), "boulder"),
    "italy_rockface_boulder_3": ((-1.44, -0.95, -0.60), (1.38, 1.12, 1.16), "boulder"),
    "italy_rockface_boulder_4": ((-1.06, -0.62, -0.44), (0.93, 0.61, 0.60), "boulder"),
    "italy_rockface_small_1": ((-0.58, -0.40, -0.30), (0.58, 0.34, 0.42), "boulder"),
    "italy_rockface_small_2": ((-0.47, -0.46, -0.36), (0.35, 0.60, 0.43), "boulder"),
    "italy_rockface_small_3": ((-0.35, -0.39, -0.23), (0.37, 0.39, 0.24), "boulder"),
}
ROCK_MAT = "mp_steep_rock"
ROCK_TEX = "/assets/materials/terrain/rock/t_dirt_rocky/t_dirt_rocky_b.png"      # the terrain's Rock layer
ROCK_NM = "/assets/materials/terrain/rock/t_dirt_rocky/t_dirt_rocky_nm.png"
CELL = 0.75          # m, raster of the rock faces (area, mean normal and height per cell)
SEED_M = 3.2         # m, one piece per square of this side with enough rock
MIN_AREA = 3.0       # m2 of rock face in a seed square for a piece
TALL_H = 5.0         # m of rock face height round a seed (within TALL_WIN m) before a tall piece is used
TALL_WIN = 7.0
PROTRUDE = (0.15, 0.55)   # m, how far the front of a piece stands out of the face
BOULDER_OUT = (0.5, 1.2)  # m for the boulders (sunk deeper they vanished in the face, preview of 2026-12-21)
SLAB_DEG = 56        # mean slope (deg, within TALL_WIN) under which only boulders are laid: slabs on it read as plates
TALL_DEG = 64        # and over which the tall pieces may be used
ROAD_CLEAR = 0.9     # m: no part of a piece over a road surface within this distance (and higher than ROAD_DZ under it)
ROAD_DZ = 0.25
SEED = 2112

SKIN = "art/shapes/terrain_skin"
SKIN_ITEMS = "main/MissionGroup/level_objects/terrain_skin/items.level.json"
CLEAR_GROUPS = ("roads/surfaces", "roads/sidewalks", "roads/islands", "roads/roundabouts", "walls", "buildings",
                "railway")
CLEAR_MATS = re.compile(r"asphalt|road|sidewalk|kerb|island|sett|cobble|paved|concrete|gravel|wall|bld|rail|ballast|plinth")


# ------------------------------------------------------------------------------------------------ shapes

def _cdae_parts(path):
    """[(material, triangles (k, 3, 3) in the shape frame)] of the finest detail of a .cdae."""
    import cdae
    s = cdae.read(path)
    mats = [m["name"] for m in s["materials"]]
    n, _, data = s["objects"]
    out = []
    for j in range(n):
        _, nmesh, start, _, _, _ = np.frombuffer(data, "<i4", 6, 24 * j)
        if nmesh < 1:
            continue
        m = s["meshes"][int(start)]
        if m.get("type") != 0:
            continue
        a = cdae.mesh_arrays(m)
        V, I = a["verts"].astype(np.float64), a["indices"].astype(np.int64)
        for st, cnt, mi in a["primitives"]:
            if mi & cdae.PRIM_NO_MATERIAL:
                continue
            idx = I[st:st + cnt].reshape(-1, 3)[:, [0, 2, 1]]      # the engine's winding is the DAE's reversed
            out.append((mats[mi & cdae.PRIM_MATERIAL_MASK], V[idx]))
    return out


_TRI = re.compile(r'<triangles material="([^"]+?)(?:-mat)?" count="\d+">((?:\s*<input[^>]*/>)+)\s*<p>([^<]*)</p>')


def _dae_parts(path):
    """[(material, triangles (k, 3, 3))] of the first (finest) geometry of a DAE written by bng.MeshBuilder."""
    s = open(path, encoding="utf-8").read()
    g0 = s.find("<geometry ")
    g = s[g0:s.find("</geometry>", g0)]
    m = re.search(r'<float_array id="[^"]*-pa" count="\d+">([^<]*)</float_array>', g)
    if not m:
        return []
    V = np.array(m.group(1).split(), np.float64).reshape(-1, 3)
    out = []
    for t in _TRI.finditer(g):
        nin = t.group(2).count("<input")
        idx = np.array(t.group(3).split(), np.int64).reshape(-1, nin)[:, 0].reshape(-1, 3)
        out.append((t.group(1), V[idx]))
    return out


def shape_parts(path):
    return _cdae_parts(path) if path.lower().endswith(".cdae") else _dae_parts(path)


def _frame(o):
    R = np.asarray(o.get("rotationMatrix", [1, 0, 0, 0, 1, 0, 0, 0, 1]), np.float64).reshape(3, 3)
    s = np.broadcast_to(np.asarray(o.get("scale", 1.0), np.float64).ravel(), (3,)) \
        if np.size(o.get("scale", 1.0)) in (1, 3) else np.ones(3)
    return R * s[:, None]


def _statics(lvl, group):
    out = []
    for f in glob.glob(os.path.join(lvl, "main", "MissionGroup", *group.split("/"), "**", "items.level.json"),
                       recursive=True):
        for line in open(f, encoding="utf-8"):
            if line.strip() and '"TSStatic"' in line:
                out.append(json.loads(line))
    return out


def _local(lvl, shape):
    pref = f"/levels/{LEVEL_NAME}/"
    if not shape.lower().startswith(pref.lower()):
        return None
    p = os.path.join(lvl, *shape[len(pref):].split("/"))
    return p if os.path.exists(p) else None


# ------------------------------------------------------------------------------------------------ rock and clearance

def rock_faces(lvl):
    """(centres (k, 3), unit normals (k, 3), areas (k,)) of the skin's rock triangles in the world."""
    C, N, A = [], [], []
    for o in _statics(lvl, "level_objects/terrain_skin"):
        p = _local(lvl, o["shapeName"])
        if p is None or "_col." in p:
            continue
        pos = np.asarray(o.get("position", [0, 0, 0]), np.float64)
        M = _frame(o)
        for mat, T in shape_parts(p):
            if mat != ROCK_MAT or not len(T):
                continue
            W = T @ M + pos
            n = np.cross(W[:, 1] - W[:, 0], W[:, 2] - W[:, 0])
            a = np.linalg.norm(n, axis=1)
            ok = a > 1e-9
            C.append(W[ok].mean(1))
            N.append(n[ok] / a[ok, None])
            A.append(a[ok] / 2)
    if not C:
        return np.zeros((0, 3)), np.zeros((0, 3)), np.zeros(0)
    C, N, A = np.concatenate(C), np.concatenate(N), np.concatenate(A)
    N[N[:, 2] < 0] *= -1                     # a cut face looks up and out
    return C, N, A


class Clearance:
    """Cells (CELL m) of the surfaces nothing may stand in: {cell: (lowest z, highest z)} of the roads, pavements,
    yards, walls, buildings and the railway."""

    COARSE = 4.0

    def __init__(self, lvl, C):
        """C: the rock face points; only surfaces within REACH m of them are kept."""
        self.cells = {}
        if not len(C):
            return
        self.o = np.floor(C[:, :2].min(0) / self.COARSE) - 8
        k = (np.floor(C[:, :2] / self.COARSE) - self.o).astype(np.int64)
        self.mask = np.zeros(tuple(k.max(0) + 9), bool)
        self.mask[k[:, 0], k[:, 1]] = True
        from scipy.ndimage import binary_dilation
        self.mask = binary_dilation(self.mask, iterations=5)
        lo = (self.o * self.COARSE)
        hi = lo + np.array(self.mask.shape) * self.COARSE
        for g in CLEAR_GROUPS:
            for o in _statics(lvl, g):
                pos = np.asarray(o.get("position", [0, 0, 0]), np.float64)
                if (pos[:2] < lo - 600).any() or (pos[:2] > hi + 600).any():
                    continue                    # merged shapes sit at a corner or the middle of a chunk of <= 384 m
                p = _local(lvl, o["shapeName"])
                if p is None:
                    continue
                M = _frame(o)
                for mat, T in shape_parts(p):
                    if not CLEAR_MATS.search(mat) or not len(T):
                        continue
                    W = T @ M + pos
                    kk = (np.floor(W.mean(1)[:, :2] / self.COARSE) - self.o).astype(np.int64)
                    ok = (kk >= 0).all(1) & (kk[:, 0] < self.mask.shape[0]) & (kk[:, 1] < self.mask.shape[1])
                    ok[ok] = self.mask[kk[ok, 0], kk[ok, 1]]
                    if ok.any():
                        self._add(W[ok])

    def _add(self, W):
        # sample every triangle at its corners, edge middles and centre (the meshes are cut fine: road tiles ~1 m)
        P = np.concatenate([W, (W[:, [0, 1, 2]] + W[:, [1, 2, 0]]) / 2, W.mean(1, keepdims=True)], 1).reshape(-1, 3)
        key = np.floor(P[:, :2] / CELL).astype(np.int64)
        order = np.lexsort((P[:, 2], key[:, 1], key[:, 0]))
        key, z = key[order], P[order, 2]
        brk = np.r_[True, (np.diff(key, axis=0) != 0).any(1)]
        starts = np.flatnonzero(brk)
        ends = np.r_[starts[1:], len(z)]
        for s_, e_ in zip(starts, ends):
            kk = (int(key[s_, 0]), int(key[s_, 1]))
            lo, hi = float(z[s_]), float(z[e_ - 1])
            if kk in self.cells:
                a, b = self.cells[kk]
                self.cells[kk] = (min(a, lo), max(b, hi))
            else:
                self.cells[kk] = (lo, hi)

    def blocked(self, P):
        """True if any point of P (n, 3) lies within ROAD_CLEAR m (in plan) of a surface cell and over its lowest
        point less ROAD_DZ (a piece may go on under a road or yard in the ground, not through it or over it)."""
        r = int(np.ceil(ROAD_CLEAR / CELL))
        key = np.floor(P[:, :2] / CELL).astype(np.int64)
        for (cx, cy), z in zip(key, P[:, 2]):
            for dx in range(-r, r + 1):
                for dy in range(-r, r + 1):
                    c = self.cells.get((int(cx) + dx, int(cy) + dy))
                    if c is not None and z > c[0] - ROAD_DZ:
                        return True
        return False


# ------------------------------------------------------------------------------------------------ placing

def _box_points(name, R, s, c):
    """Corners, edge middles and face centres of a piece's bounding box in the world (R: rows = local axes)."""
    lo, hi, _ = MODELS[name]
    g = [np.array([a, b, d]) for a in (lo[0], (lo[0] + hi[0]) / 2, hi[0]) for b in (lo[1], (lo[1] + hi[1]) / 2, hi[1])
         for d in (lo[2], (lo[2] + hi[2]) / 2, hi[2])]
    return np.array(g) * s @ R + c


def _rot_from(y_axis, up, roll):
    """Rows (x, y, z) of a frame whose y row is y_axis and whose z row is up as near as it can be, turned by roll
    about y."""
    y = y_axis / np.linalg.norm(y_axis)
    z = up - y * np.dot(up, y)
    if np.linalg.norm(z) < 1e-6:
        z = np.array([1.0, 0, 0]) - y * y[0]
    z /= np.linalg.norm(z)
    x = np.cross(y, z)
    c, s_ = np.cos(roll), np.sin(roll)
    x, z = c * x + s_ * z, -s_ * x + c * z
    return np.array([x, y, z])


def _random_rot(rng):
    q = rng.normal(size=4)
    q /= np.linalg.norm(q)
    w, x, y, z = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y + w * z), 2 * (x * z - w * y)],
                     [2 * (x * y - w * z), 1 - 2 * (x * x + z * z), 2 * (y * z + w * x)],
                     [2 * (x * z + w * y), 2 * (y * z - w * x), 1 - 2 * (x * x + y * y)]])


def place(C, N, A, clear, rng):
    """[(model name, rotation rows (3, 3), scale, centre (3,))] of the pieces on the rock faces."""
    if not len(C):
        return [], {}
    cell = np.floor(C[:, :2] / SEED_M).astype(np.int64)
    order = np.lexsort((cell[:, 1], cell[:, 0]))
    cell, Cs, Ns, As = cell[order], C[order], N[order], A[order]
    brk = np.r_[True, (np.diff(cell, axis=0) != 0).any(1)]
    starts = np.flatnonzero(brk)
    ends = np.r_[starts[1:], len(Cs)]
    from scipy.spatial import cKDTree
    tree = cKDTree(C[:, :2])
    out, st = [], {"seeds": 0, "blocked": 0, "small_area": 0}
    names_slab_tall = ["italy_rockface_tall_wide", "italy_rockface_tall_narrow"]
    boulders = [n for n, v in MODELS.items() if v[2] == "boulder" and "small" not in n]
    smalls = [n for n in MODELS if "small_" in n]
    for s_, e_ in zip(starts, ends):
        a = As[s_:e_].sum()
        if a < MIN_AREA:
            st["small_area"] += 1
            continue
        st["seeds"] += 1
        w = As[s_:e_] / a
        j = s_ + rng.choice(e_ - s_, p=w)
        p, n = Cs[j], Ns[j]
        near = tree.query_ball_point(p[:2], TALL_WIN)
        hz = np.ptp(C[near, 2]) if near else 0.0
        u = rng.random()
        prot_max = PROTRUDE[1]
        deg = np.degrees(np.arccos(np.clip(N[near, 2], -1, 1))).mean() if near else 50.0
        if deg < SLAB_DEG:                     # a gentle rock face: slabs lie on it as plates, boulders read as rock
            u = 0.6 + 0.4 * u
        if hz > TALL_H and u < 0.35 and deg > TALL_DEG:
            name = names_slab_tall[int(rng.random() < 0.45)]
            s = float(np.clip(hz / 11.0 * rng.uniform(0.6, 0.9), 0.3, 0.8))
        elif u < 0.6:
            name = "italy_rockface_short_wide"
            s = float(rng.uniform(0.35, 0.7))
            prot_max = 0.35
        elif u < 0.88:
            name = boulders[rng.integers(len(boulders))]
            s = float(rng.uniform(0.8, 1.6))
            prot_max = BOULDER_OUT[1]
        else:
            name = smalls[rng.integers(len(smalls))]
            s = float(rng.uniform(1.0, 2.2))
        lo, hi, kind = MODELS[name]
        lo, hi = np.array(lo), np.array(hi)
        prot = rng.uniform(BOULDER_OUT[0] if prot_max == BOULDER_OUT[1] else PROTRUDE[0], prot_max)
        for attempt in range(3):
            if kind == "slab":
                yax = -n * (1 if rng.random() < 0.5 else -1)
                R = _rot_from(yax, np.array([0, 0, 1.0]), rng.uniform(-0.6, 0.6) + np.pi * (rng.random() < 0.5))
                front = -lo[1] if yax @ n < 0 else hi[1]          # extent of the piece out of the face, along n
                mid = (lo + hi) / 2
                mid[1] = 0.0
                c = p + n * (prot - front * s) - (mid * s) @ R
            else:
                R = _random_rot(rng)
                ext = np.abs(R @ n) @ ((hi - lo) / 2)               # half size of the piece along n
                c = p + n * (prot - ext * s) - (((lo + hi) / 2) * s) @ R
            if not clear.blocked(_box_points(name, R, s, c)):
                out.append((name, R, s, c))
                break
            s *= 0.7
            prot *= 0.7
        else:
            st["blocked"] += 1
    return out, st


def write_items(lvl, pieces):
    """The pieces as forest items (one file per type, written new: a second run replaces them)."""
    by = {}
    for name, R, s, c in pieces:
        by.setdefault(name, []).append({"ctxid": 1, "pos": [round(float(v), 3) for v in c],
                                        "rotationMatrix": [round(float(v), 6) for v in R.ravel()],
                                        "scale": round(float(s), 4), "type": name})
    md = os.path.join(lvl, "art", "forest", "managedItemData.json")
    managed = json.load(open(md)) if os.path.exists(md) else {}
    for name in MODELS:
        f = os.path.join(lvl, "forest", f"{name}.forest4.json")
        L = by.get(name, [])
        if not L:
            if os.path.exists(f):
                os.remove(f)
            continue
        tmp = f + ".tmp"
        with open(tmp, "w") as fo:
            for it in L:
                fo.write(json.dumps(it, separators=(",", ":")) + "\n")
        os.replace(tmp, f)
        if name not in managed:
            lo, hi, _ = MODELS[name]
            managed[name] = {"name": name, "internalName": name, "class": "TSForestItemData", "persistentId": bng.pid(),
                             "radius": round(0.5 * min(hi[0] - lo[0], hi[1] - lo[1]), 2), "shapeFile": IT + name + ".dae"}
    os.makedirs(os.path.dirname(md), exist_ok=True)
    tmp = md + ".tmp"
    json.dump(managed, open(tmp, "w"), indent=1)
    os.replace(tmp, md)
    return {k: len(v) for k, v in by.items()}


def rock_material(lvl):
    """The skin's rock on the game's rocky earth texture (see the module doc). Returns True if the material was found."""
    for mf in glob.glob(os.path.join(lvl, SKIN, "*.materials.json")):
        d = json.load(open(mf))
        m = d.get(ROCK_MAT)
        if not m:
            continue
        st = m["Stages"][0]
        st["baseColorMap"] = ROCK_TEX
        st["normalMap"] = ROCK_NM
        tmp = mf + ".tmp"
        json.dump(d, open(tmp, "w"), indent=1)
        os.replace(tmp, mf)
        return True
    return False


def rock_faces_step(root, report=None, box=None):
    """Finish step (see the module doc). box: (x0, y0, x1, y1) to work on a part of the map only (previews)."""
    t0 = time.time()
    lvl = os.path.join(root, "levels", LEVEL_NAME)
    C, N, A = rock_faces(lvl)
    if box is not None:
        k = (C[:, 0] > box[0]) & (C[:, 0] < box[2]) & (C[:, 1] > box[1]) & (C[:, 1] < box[3])
        C, N, A = C[k], N[k], A[k]
    st = {"rock_triangles": int(len(C)), "rock_area_m2": round(float(A.sum()))}
    clear = Clearance(lvl, C)
    st["clear_cells"] = len(clear.cells)
    pieces, pst = place(C, N, A, clear, np.random.default_rng(SEED))
    st.update(pst)
    st["items"] = write_items(lvl, pieces)
    st["rock_material"] = rock_material(lvl)
    st["seconds"] = round(time.time() - t0)
    print("rock_faces:", json.dumps(st), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(st, open(report, "w"), indent=1)
    return 0


if __name__ == "__main__":
    import sys
    rock_faces_step(sys.argv[1], box=tuple(map(float, sys.argv[2:6])) if len(sys.argv) >= 6 else None)
