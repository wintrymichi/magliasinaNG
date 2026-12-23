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
The coarser levels of a skin tile have one material (mp_steep_bank_far) and carry the rock only in their vertex colours,
made for the pale texture: coarse_rock() brings those down by the same ratio, or every rock face would turn twice as
bright (2.06 times on average over 1.24 km2 of rock, measured 2026-12-22) where the far copy takes over.

After the placing, settle() goes over the pieces with the exact triangles: a piece with a part over a road, pavement,
yard or footpath is left out, and so is one that is wholly under the terrain or behind the skin; one that touches
neither is let down. It draws no random number, so the other pieces stay where they were.

Idempotent: a second run first removes the items it wrote (the types of MODELS) and lays the same again (fixed seed).
Works on .dae and .cdae skin shapes (a released level has .cdae).
"""
import functools, glob, json, os, re, time
import numpy as np
import bng
import tilepool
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
ROCK_GAIN = 121 / 180         # mean sRGB of ROCK_TEX over that of the skin's textures (steep_skin.TEX_MEAN)
ROCK_NEAR = 48                # finest triangles round a coarse vertex that give its share of rock
MARK = "art/rock_faces.json"  # the coarse levels had their gain (a second one would darken them again)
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
HIDE_SCALE = 1.1     # a piece is hidden when the ellipsoid of its bounding box, this much larger, shows nowhere (the
#                      meshes are the game's and not here to measure: the rocks are a little fuller than the ellipsoid)
SINK = 0.1           # m a floating piece is let down below the point where it touches

SKIN = "art/shapes/terrain_skin"
SKIN_ITEMS = "main/MissionGroup/level_objects/terrain_skin/items.level.json"
CLEAR_GROUPS = ("roads/surfaces", "roads/sidewalks", "roads/islands", "roads/roundabouts", "walls", "buildings",
                "railway")
CLEAR_MATS = re.compile(r"asphalt|road|sidewalk|kerb|island|sett|cobble|paved|concrete|gravel|wall|bld|rail|ballast|plinth")
PAVED_GROUPS = ("roads/surfaces", "roads/sidewalks", "roads/islands", "roads/roundabouts")
PAVED_MATS = re.compile(r"^mp_(?:road_(?!wall)|hard_(?!bank)|path_|sidewalk|island_(?:top|kerb))")   # with the footpaths
#                      (mp_path_dirt), which CLEAR_MATS does not know: adding them there would move every later piece
SKIN_MATS = re.compile(r"^mp_steep_(?:rock|bank)$")


# ------------------------------------------------------------------------------------------------ shapes

def _cdae_parts(path, want):
    """[(material, triangles (k, 3, 3) in the shape frame)] of the finest detail of a .cdae, of the materials
    want(name)."""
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
            if mi & cdae.PRIM_NO_MATERIAL or not want(mats[mi & cdae.PRIM_MATERIAL_MASK]):
                continue
            idx = I[st:st + cnt].reshape(-1, 3)[:, [0, 2, 1]]      # the engine's winding is the DAE's reversed
            out.append((mats[mi & cdae.PRIM_MATERIAL_MASK], V[idx]))
    return out


_TRI = re.compile(r'<triangles material="([^"]+?)(?:-mat)?" count="\d+">((?:\s*<input[^>]*/>)+)\s*<p>([^<]*)</p>')


def _dae_parts(path, want):
    """[(material, triangles (k, 3, 3))] of the first (finest) geometry of a DAE written by bng.MeshBuilder, the
    materials want(name)."""
    s = open(path, encoding="utf-8").read()
    g0 = s.find("<geometry ")
    g = s[g0:s.find("</geometry>", g0)]
    m = re.search(r'<float_array id="[^"]*-pa" count="\d+">([^<]*)</float_array>', g)
    found = [t for t in _TRI.finditer(g) if want(t.group(1))] if m else []
    if not found:
        return []
    V = np.fromstring(m.group(1), np.float64, sep=" ").reshape(-1, 3)
    out = []
    for t in found:
        nin = t.group(2).count("<input")
        idx = np.fromstring(t.group(3), np.int64, sep=" ").reshape(-1, nin)[:, 0].reshape(-1, 3)
        out.append((t.group(1), V[idx]))
    return out


def shape_parts(path, want=lambda mat: True):
    return (_cdae_parts if path.lower().endswith(".cdae") else _dae_parts)(path, want)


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

def _rock_of(o_p):
    """One skin tile's part of rock_faces."""
    o, p = o_p
    C, N, A = [np.zeros((0, 3))], [np.zeros((0, 3))], [np.zeros(0)]
    for _, T in shape_parts(p, lambda mat: mat == ROCK_MAT):
        W = T @ _frame(o) + np.asarray(o.get("position", [0, 0, 0]), np.float64)
        n = np.cross(W[:, 1] - W[:, 0], W[:, 2] - W[:, 0])
        a = np.linalg.norm(n, axis=1)
        ok = a > 1e-9
        C.append(W[ok].mean(1))
        N.append(n[ok] / a[ok, None])
        A.append(a[ok] / 2)
    return np.concatenate(C), np.concatenate(N), np.concatenate(A)


def _shapes(lvl, groups):
    """[(item, path of its shape)] of the statics of the groups, without the collision shapes."""
    L = [(o, _local(lvl, o["shapeName"])) for g in groups for o in _statics(lvl, g)]
    return [(o, p) for o, p in L if p is not None and "_col." not in p]


def _pmap(fn, items):
    return tilepool.pmap(fn, items, tilepool.workers(), chunksize=4, label="rock_faces")


def rock_faces(lvl):
    """(centres (k, 3), unit normals (k, 3), areas (k,)) of the skin's rock triangles in the world."""
    none = np.zeros((0, 3)), np.zeros((0, 3)), np.zeros(0)
    C, N, A = (np.concatenate(v) for v in zip(none, *_pmap(_rock_of, _shapes(lvl, ("level_objects/terrain_skin",)))))
    N[N[:, 2] < 0] *= -1                     # a cut face looks up and out
    return C, N, A


class Clearance:
    """Cells (CELL m) of the surfaces nothing may stand in: the roads, pavements, yards, walls, buildings and the
    railway. n: how many; key, low: the cells within ROAD_CLEAR of one, sorted, and the lowest z of a surface there."""

    COARSE = 4.0

    def __init__(self, lvl, C):
        """C: the rock face points; only surfaces within REACH m of them are kept."""
        self.n, self.key, self.low = 0, np.zeros(0, np.int64), np.zeros(0)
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
        todo = []
        for g in CLEAR_GROUPS:
            for o in _statics(lvl, g):
                pos = np.asarray(o.get("position", [0, 0, 0]), np.float64)
                if (pos[:2] < lo - 600).any() or (pos[:2] > hi + 600).any():
                    continue                    # merged shapes sit at a corner or the middle of a chunk of <= 384 m
                p = _local(lvl, o["shapeName"])
                if p is not None:
                    todo.append((o, p))
        got = [c for cells in _pmap(self._cells_of, todo) for c in cells]
        if not got:
            return
        key, low, first = self._lowest(*(np.concatenate(v) for v in zip(*got)))
        self.n = len(key)
        ok = ~np.isnan(first)                   # a wall with nan for heights that got to the cell first blocks nothing
        key, low = key[ok], low[ok]
        r = int(np.ceil(ROAD_CLEAR / CELL))
        for step in (1 << 32, 1):               # grown by r cells in x, then in y
            key = np.concatenate([key + d * step for d in range(-r, r + 1)])
            key, low, _ = self._lowest(key, np.tile(low, 2 * r + 1))
        self.key, self.low = key, low

    def _cells_of(self, o_p):
        """[(cell keys, lowest z)] of one shape, material by material."""
        o, p = o_p
        out = []
        for _, T in shape_parts(p, CLEAR_MATS.search):
            if not len(T):
                continue
            W = T @ _frame(o) + np.asarray(o.get("position", [0, 0, 0]), np.float64)
            kk = (np.floor(W.mean(1)[:, :2] / self.COARSE) - self.o).astype(np.int64)
            ok = (kk >= 0).all(1) & (kk[:, 0] < self.mask.shape[0]) & (kk[:, 1] < self.mask.shape[1])
            ok[ok] = self.mask[kk[ok, 0], kk[ok, 1]]
            if ok.any():
                W = W[ok]
                # every triangle at its corners, edge middles and centre (the meshes are cut fine: road tiles ~1 m)
                P = np.concatenate([W, (W[:, [0, 1, 2]] + W[:, [1, 2, 0]]) / 2, W.mean(1, keepdims=True)], 1)
                P = P.reshape(-1, 3)
                out.append(self._lowest(self._key(P), P[:, 2])[:2])
        return out

    @staticmethod
    def _key(P):
        k = np.floor(P[:, :2] / CELL).astype(np.int64)
        return (k[:, 0] << 32) + k[:, 1]

    @staticmethod
    def _lowest(key, z):
        """(the keys once, sorted, the lowest z of each that is a number, the first z of each)"""
        order = np.argsort(key, kind="stable")
        key, z = key[order], z[order]
        s = np.flatnonzero(np.r_[True, key[1:] != key[:-1]][:len(key)])
        return key[s], np.fmin.reduceat(z, s) if len(s) else z, z[s]

    def blocked(self, P):
        """True if any point of P (n, 3) lies within ROAD_CLEAR m (in plan) of a surface cell and over its lowest
        point less ROAD_DZ (a piece may go on under a road or yard in the ground, not through it or over it)."""
        if not len(self.key):
            return False
        k = self._key(P)
        i = np.minimum(np.searchsorted(self.key, k), len(self.key) - 1)
        return bool(((self.key[i] == k) & (P[:, 2] > self.low[i] - ROAD_DZ)).any())


# ------------------------------------------------------------------------------------------------ placing

@functools.lru_cache(None)
def _box(name):
    lo, hi, _ = MODELS[name]
    return np.array([[a, b, d] for a in (lo[0], (lo[0] + hi[0]) / 2, hi[0]) for b in (lo[1], (lo[1] + hi[1]) / 2, hi[1])
                     for d in (lo[2], (lo[2] + hi[2]) / 2, hi[2])])


def _box_points(name, R, s, c):
    """Corners, edge middles and face centres of a piece's bounding box in the world (R: rows = local axes)."""
    return _box(name) * s @ R + c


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
    zs, degs = C[:, 2].copy(), np.degrees(np.arccos(np.clip(N[:, 2], -1, 1)))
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
        near = np.array(tree.query_ball_point(p[:2], TALL_WIN), np.int64)
        hz = np.ptp(zs[near]) if len(near) else 0.0
        u = rng.random()
        prot_max = PROTRUDE[1]
        deg = degs[near].mean() if len(near) else 50.0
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


def _tris_of(o, p, mats):
    """The triangles (k, 3, 3) in the world of the materials mats of one shape."""
    T = [t for _, t in shape_parts(p, mats.search)]
    return np.concatenate([np.zeros((0, 3, 3)), *T]) @ _frame(o) + np.asarray(o.get("position", [0, 0, 0]), np.float64)


def _tris(lvl, groups, mats):
    """The triangles (k, 3, 3) in the world of the materials mats, shape by shape."""
    for o, p in _shapes(lvl, groups):
        T = _tris_of(o, p, mats)
        if len(T):
            yield T


def crossings(P, T, cell=1.0):
    """(index of the point, height of the triangle there) of every triangle of T (k, 3, 3) on the vertical through a
    point of P (n, 2 or 3)."""
    none = np.zeros(0, np.int64), np.zeros(0)
    if not len(P) or not len(T):
        return none
    P = P[:, :2]
    lo, hi = T[:, :, :2].min(1), T[:, :, :2].max(1)
    u, v = T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]
    det = u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]
    k = (np.abs(det) > 1e-9) & (hi >= P.min(0)).all(1) & (lo <= P.max(0)).all(1)
    if not k.any():
        return none
    lo, hi, u, v, det, a = lo[k], hi[k], u[k], v[k], det[k], T[k, 0]
    o = P.min(0)
    kp = np.floor((P - o) / cell).astype(np.int64)
    w = int(kp[:, 1].max()) + 1
    c0 = np.maximum(np.floor((lo - o) / cell).astype(np.int64), 0)
    c1 = np.minimum(np.floor((hi - o) / cell).astype(np.int64), kp.max(0))
    ny = c1[:, 1] - c0[:, 1] + 1
    num = (c1[:, 0] - c0[:, 0] + 1) * ny
    t = np.repeat(np.arange(len(a)), num)                    # one row per triangle and cell of its bounding box
    q = np.arange(len(t)) - np.repeat(np.cumsum(num) - num, num)
    tkey = (c0[t, 0] + q // ny[t]) * w + c0[t, 1] + q % ny[t]
    pkey = kp[:, 0] * w + kp[:, 1]
    order = np.argsort(pkey, kind="stable")
    s, e = np.searchsorted(pkey[order], tkey), np.searchsorted(pkey[order], tkey, "right")
    out_i, out_z = [], []
    ends = np.cumsum(e - s)
    r0 = 0
    while r0 < len(t):                                       # about a million pairs at a time
        r1 = max(r0 + 1, int(np.searchsorted(ends, (ends[r0 - 1] if r0 else 0) + 1000000, "right")))
        n = (e - s)[r0:r1]
        j = np.repeat(t[r0:r1], n)
        i = order[np.arange(n.sum()) - np.repeat(np.cumsum(n) - n, n) + np.repeat(s[r0:r1], n)]
        d = P[i] - a[j, :2]
        f = (d[:, 0] * v[j, 1] - d[:, 1] * v[j, 0]) / det[j]
        g = (u[j, 0] * d[:, 1] - u[j, 1] * d[:, 0]) / det[j]
        k = (f >= -1e-6) & (g >= -1e-6) & (f + g <= 1 + 1e-6)
        out_i.append(i[k])
        out_z.append((a[j, 2] + f * u[j, 2] + g * v[j, 2])[k])
        r0 = r1
    return np.concatenate(out_i), np.concatenate(out_z)


def terrain(lvl):
    """The terrain height as a function of x, y (None without a terrain)."""
    f = os.path.join(lvl, "main", "MissionGroup", "level_objects", "terrain", "items.level.json")
    ter = os.path.join(lvl, "theTerrain.ter")
    if not os.path.exists(f) or not os.path.exists(ter):
        return None
    b = next(o for o in map(json.loads, filter(str.strip, open(f, encoding="utf-8"))) if o["class"] == "TerrainBlock")
    n = int(np.fromfile(ter, "<u4", 1, offset=1)[0])
    q = np.memmap(ter, "<u2", "r", 5, (n, n))
    sq = float(b.get("squareSize", 1))

    def z(x, y):
        c, r = (x - b["position"][0]) / sq, (y - b["position"][1]) / sq
        c0, r0 = (np.clip(np.floor(v).astype(np.int64), 0, n - 2) for v in (c, r))
        fc, fr = np.clip(c - c0, 0, 1), np.clip(r - r0, 0, 1)
        h = (q[r0, c0] * (1 - fc) + q[r0, c0 + 1] * fc) * (1 - fr) + (q[r0 + 1, c0] * (1 - fc) + q[r0 + 1, c0 + 1] * fc) * fr
        return b["position"][2] + h / 65535.0 * float(b["maxHeight"])
    return z


@functools.lru_cache(None)
def _samples(name, ellipsoid):
    """Points on a piece's surface in its frame: on its bounding box, or on the ellipsoid in it."""
    lo, hi = (np.array(v) for v in MODELS[name][:2])
    if ellipsoid:
        a, b = np.meshgrid((np.arange(9) + 0.5) / 9 * np.pi, np.arange(12) / 6 * np.pi)
        g = np.stack([np.sin(a) * np.cos(b), np.sin(a) * np.sin(b), np.cos(a)], -1).reshape(-1, 3)
    else:
        g = np.stack(np.meshgrid(*[np.linspace(-1, 1, 7)] * 3), -1).reshape(-1, 3)
        g = g[np.abs(g).max(1) > 0.99]
    return (lo + hi) / 2 + g * (hi - lo) / 2


def _world(pieces, idx, ellipsoid, grow=1.0):
    """(len(idx), m, 3) sample points of the pieces idx in the world."""
    loc = {}
    for n in {pieces[i][0] for i in idx}:
        mid = (np.array(MODELS[n][0]) + MODELS[n][1]) / 2
        loc[n] = mid + (_samples(n, ellipsoid) - mid) * grow
    return np.array([loc[n] * s @ R + c for n, R, s, c in (pieces[i] for i in idx)])


def settle(lvl, pieces):
    """The pieces without those over a paved surface or a footpath and those that show nowhere, the floating ones let
    down (see the module doc), and the counts."""
    st = {"over_paved": 0, "hidden": 0, "lowered": 0}
    if not pieces:
        return pieces, st
    c = np.array([p[3] for p in pieces])
    reach = np.array([np.abs(np.array(MODELS[n][:2])).max(0) @ np.ones(3) * s for n, _, s, _ in pieces])

    def near(T):
        return np.flatnonzero(((c[:, :2] + reach[:, None] >= T[:, :, :2].min((0, 1)))
                               & (c[:, :2] - reach[:, None] <= T[:, :, :2].max((0, 1)))).all(1))

    def paved(o_p):                                          # the pieces over this shape
        T = _tris_of(*o_p, PAVED_MATS)
        idx = near(T) if len(T) else ()
        if not len(idx):
            return np.zeros(0, np.int64)
        W = _world(pieces, idx, False)
        i, z = crossings(W.reshape(-1, 3), T)
        return np.unique(idx[i[W.reshape(-1, 3)[i, 2] > z] // W.shape[1]])

    keep = np.ones(len(pieces), bool)
    for i in _pmap(paved, _shapes(lvl, PAVED_GROUPS)):
        keep[i] = False
    st["over_paved"] = int((~keep).sum())
    ground = terrain(lvl)
    if ground is None:
        return [p for p, k in zip(pieces, keep) if k], st
    # the ground a sample point is over: the terrain or the skin, whichever is higher there; for the grown piece and for
    # the piece itself
    grows = HIDE_SCALE, 1.0
    chunks = [np.arange(a, min(a + 2000, len(pieces))) for a in range(0, len(pieces), 2000)]

    def on_terrain(idx):
        return [ground(W[..., 0], W[..., 1]) for W in (_world(pieces, idx, True, g) for g in grows)]

    def on_skin(o_p):                                        # [(pieces, the skin over their points or -inf)]
        T = _tris_of(*o_p, SKIN_MATS)
        idx = near(T) if len(T) else np.zeros(0, np.int64)
        idx = idx[keep[idx]]
        out = []
        for a in range(0, len(idx), 2000):
            k = idx[a:a + 2000]
            G = []
            for g in grows:
                W = _world(pieces, k, True, g)
                G.append(np.full(W.shape[:2], -np.inf))
                i, z = crossings(W.reshape(-1, 3), T)
                np.maximum.at(G[-1].reshape(-1), i, z)
            out.append((k, G))
        return out

    over = [np.concatenate(v) for v in zip(*_pmap(on_terrain, chunks))]
    for part in _pmap(on_skin, _shapes(lvl, ("level_objects/terrain_skin",))):
        for k, G in part:
            for a, g in zip(over, G):
                a[k] = np.maximum(a[k], g)

    def show(idx):                                           # does a piece show nowhere, how far over the ground is it
        grown, own = (_world(pieces, idx, True, g)[:, :, 2] for g in grows)
        return (grown <= over[0][idx]).all(1), (own - over[1][idx]).min(1)

    hidden, gaps = (np.concatenate(v).tolist() for v in zip(*_pmap(show, chunks)))
    out = []
    for i, (n, R, s, p) in enumerate(pieces):
        if not keep[i]:
            continue
        if hidden[i]:
            st["hidden"] += 1
            continue
        if gaps[i] > 0:
            p = p - np.array([0, 0, gaps[i] + SINK])
            st["lowered"] += 1
        out.append((n, R, s, p))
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


# Italy's own definition of the rock pieces' material (levels/italy/art/shapes/rocks/main.materials.json, read from the
# installed 0.41.0 on 2026-12-22). A material defined in another level's folder is loaded only with that level: the
# v3.5 nightly drew every piece with the game's orange "NO-MATERIAL" (20 errors "Unable to find material mapping to:
# italy_rocksface" in beamng.log). Its textures are in /assets (global), so the level carries the definition itself.
PIECE_MAT = "italy_rocksface"
PIECE_TEX = "/assets/materials/tileable/stone/m_marble_cut/t_italy_rocksface_"
PIECE_DETAIL = "/assets/materials/baked_props/t_italy_rocksface_detail/t_italy_rocksface_detail_"
PIECE_MATERIAL = {
    "name": PIECE_MAT, "mapTo": PIECE_MAT, "class": "Material", "version": 1.5,
    "Stages": [{"ambientOcclusionMap": PIECE_TEX + "ao.data.png", "baseColorMap": PIECE_TEX + "b.color.png",
                "baseColorFactor": [0.933333397, 0.933333397, 0.933333397, 0.00800000038],
                "normalMap": PIECE_TEX + "nm.normal.png", "roughnessMap": PIECE_TEX + "r.data.png",
                "detailMap": PIECE_DETAIL + "b.data.png", "detailNormalMap": PIECE_DETAIL + "nm.normal.png",
                "detailBaseColorMapStrength": 0.25, "detailNormalMapStrength": 1.5, "detailScale": [22, 22],
                "vertColor": True}, {}, {}, {}],
    "annotation": "ROCK", "groundType": "ROCK", "materialTag0": "beamng", "materialTag1": "Natural",
    "translucentBlendOp": "None"}
FOREST_MATS = "art/forest/main.materials.json"


def piece_material(lvl):
    """Puts Italy's italy_rocksface into the level's forest materials (see PIECE_MATERIAL). Idempotent."""
    mf = os.path.join(lvl, *FOREST_MATS.split("/"))
    d = json.load(open(mf)) if os.path.exists(mf) else {}
    if PIECE_MAT in d:
        return False
    m = dict(PIECE_MATERIAL)
    m["persistentId"] = bng.pid()
    d[PIECE_MAT] = m
    os.makedirs(os.path.dirname(mf), exist_ok=True)
    json.dump(d, open(mf + ".tmp", "w"), indent=1)
    os.replace(mf + ".tmp", mf)
    return True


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


def _rock_gain(X, rock, V):
    """Gain (k,) of the coarse vertices V: ROCK_GAIN where the finest triangles X (n, 3, 3) round them are rock (n,)."""
    from scipy.spatial import cKDTree
    a = np.linalg.norm(np.cross(X[:, 1] - X[:, 0], X[:, 2] - X[:, 0]), axis=1) + 1e-9
    _, i = cKDTree(X.mean(1)).query(V, k=min(ROCK_NEAR, len(X)))
    i = i.reshape(len(V), -1)
    share = (a[i] * rock[i]).sum(1) / a[i].sum(1)
    return 1 - (1 - ROCK_GAIN) * share


def _coarse_cdae(path, gain):
    import cdae
    d = cdae.read(path)
    n = 0
    for _, nmesh, start, *_ in np.frombuffer(d["objects"][2], "<i4").reshape(-1, 6):
        for m in d["meshes"][start + 1:start + nmesh]:
            k, size, data = m.get("colors", (0, 0, b"")) if m["type"] == 0 else (0, 0, b"")
            if not k:
                continue
            c = np.frombuffer(data, np.uint8).reshape(-1, 4).copy()
            c[:, :3] = np.round(c[:, :3] * gain(cdae.mesh_arrays(m)["verts"].astype(np.float64))[:, None])
            m["colors"] = (k, size, c.tobytes())
            n += k
    return cdae.encode_raw(d), n


def _coarse_dae(path, gain):
    s = open(path, encoding="utf-8").read()
    n = 0
    for gid in re.findall(r'<geometry id="([^"]+)"', s)[1:]:
        V, C = (re.search(r'<float_array id="%s-%sa" count="\d+">([^<]*)</float_array>' % (re.escape(gid), k), s) for k in "pc")
        if not V or not C:
            continue
        c = np.fromstring(C.group(1), np.float64, sep=" ").reshape(-1, 4)
        c[:, :3] *= gain(np.fromstring(V.group(1), np.float64, sep=" ").reshape(-1, 3))[:, None]
        s = s[:C.start(1)] + " ".join(["%.4g"] * c.size) % tuple(c.ravel().tolist()) + s[C.end(1):]
        n += len(c)
    return s.encode("utf-8"), n


def _coarse_of(p):
    """One skin tile of coarse_rock: the vertices changed; the new shape waits beside the old one as .tmp (a tile that a
    dead worker leaves is done again from the old one)."""
    L = [(mat, T) for mat, T in shape_parts(p, SKIN_MATS.search) if len(T)]
    if not any(mat == ROCK_MAT for mat, _ in L):
        return 0
    X, rock = np.concatenate([T for _, T in L]), np.concatenate([np.full(len(T), mat == ROCK_MAT) for mat, T in L])
    data, n = (_coarse_cdae if p.lower().endswith(".cdae") else _coarse_dae)(p, lambda V: _rock_gain(X, rock, V))
    if n:
        with open(p + ".tmp", "wb") as f:
            f.write(data)
    return int(n)


def coarse_rock(lvl):
    """The vertex colours of the skin's coarser levels where they are rock (see the module doc), once per level."""
    mark = os.path.join(lvl, *MARK.split("/"))
    st = {"tiles": 0, "vertices": 0}
    if os.path.exists(mark):
        return st
    tiles = sorted({p for _, p in _shapes(lvl, ("level_objects/terrain_skin",))})
    for p, n in zip(tiles, _pmap(_coarse_of, tiles)):
        if n:
            os.replace(p + ".tmp", p)
            st["tiles"] += 1
            st["vertices"] += n
    os.makedirs(os.path.dirname(mark), exist_ok=True)
    with open(mark + ".tmp", "w") as f:
        json.dump(st, f)
    os.replace(mark + ".tmp", mark)
    return st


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
    st["clear_cells"] = clear.n
    pieces, pst = place(C, N, A, clear, np.random.default_rng(SEED))
    st.update(pst)
    pieces, pst = settle(lvl, pieces)
    st.update(pst)
    st["items"] = write_items(lvl, pieces)
    st["piece_material_added"] = piece_material(lvl)
    st["rock_material"] = rock_material(lvl)
    if st["rock_material"]:
        st["coarse_rock"] = coarse_rock(lvl)
    st["seconds"] = round(time.time() - t0)
    print("rock_faces:", json.dumps(st), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(st, open(report, "w"), indent=1)
    return 0


if __name__ == "__main__":
    import sys
    rock_faces_step(sys.argv[1], box=tuple(map(float, sys.argv[2:6])) if len(sys.argv) >= 6 else None)
