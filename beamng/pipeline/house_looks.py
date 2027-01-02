"""The generated houses of the Ticino zones as they look in the street (2026-12-31, michi: "a livello grafico sarebbe bello il più
realistico possibile, per tipo le case ... che dopo cambia anche in BeamNG").

facades.py and case_auto.py put the right windows, shutters, doors and balconies on a house. What still looked like a model:
walls of one flat colour, half of them neon orange, pink or yellow; roofs of stone slabs like a patchwork of grey and beige cards;
eaves with nothing under them; no dirt anywhere; whole fronts without an opening. This step, on the finished shapes:
- surfaces: plaster in three kinds (fine for recent houses, trowelled, old and stained), dry stone, slabs, canal and flat tiles
  from CC0 photos (house_photos.py, pictures in dati/case_foto). Same uvs, same mean colours;
- colours: the strong tones calmed to what lime and mineral paints give (calm()): the hue of the house stays, and no two houses
  become alike. White and cream houses keep their tone. One function of the colour, so the balconies, corner stones, far levels
  and far houses change with their wall without being looked up;
- eaves: boards on the sloped undersides, and rafters under them;
- dirt: under the eaves, over the foot of the walls, under the window sills;
- windows: on blank fronts wide enough of houses that have windows elsewhere, away from neighbours (blank_fronts);
- parts modelled in Blender, put on by the type of the house (house_parts.py): chimney heads, dormers, roof windows, canopies, brackets
  and awnings of balconies, grilles, hoods, mouldings, corner stones;
- no windows inside garage doors (half of the garages had one, with its shutters and flower box: Openings.gone);
- the window atlas of case_auto with a roughness and a normal map: the panes reflect, frames and shutters do not.

What it leaves alone: the houses made by hand (case_auto.skip_regions: luoghi_ticino.json, edifici_veri.json, stations; they are
in groups of their own anyway) and the houses of citta.py (their own group, walls and tones; only their slits are closed). Roofs and
collision shapes stay as they are. The walls of the near level get holes for the openings that go back into them (deep_windows.py), thick
plinths (plinths.py) and strips over their slits (close_walls.py); a level with the first version of the step can be made again (undo).

New pieces: MissionGroup/buildings/house_looks, two shapes per TILE m (tile_work: the parts and frames up to DRAW m, the
panes and flat shutters up to DRAW_FAR), no collision nor shadow. The second uv of
every vertex is the mark of its house: the house's plan centre in metres from the shape's origin (east, north), the same
for all its pieces, so a game that breaks one house can hide them.

A finish step for the Ticino zones, after compile_shapes and citta: it reads and writes .cdae only, so it runs on a finished zone
too (zone_patch.yml). Not idempotent: it refuses a level that has its group.
    python build_level.py --finish house_looks
"""
import hashlib, json, math, os, pickle, re, shutil, struct, time, zlib
import numpy as np
import shapely
from PIL import Image
from scipy.spatial import cKDTree
import area
import blind_fronts
import bng
import building_register
import case_auto as ca
import cdae
import close_walls
import deep_windows
import house_face
import house_parts
import optimize_level
import plinths
import pura_cantonale as pc
import relief_tiles
import round_domes
import steep_roofs
import tilepool
import undressed
from config import LEVEL_NAME, PROJECT, ZONE
from house_photos import MEANS, UV_M
from level_shapes import plain

GROUP = "house_looks"
D = "art/shapes/buildings/house_looks"
PHOTOS = os.path.join(PROJECT, "dati", "case_foto")
TILE, DRAW_SMALL, DRAW, DRAW_FAR = 128.0, 75.0, 130.0, 600.0     # m; rafters, dirt and small parts up to DRAW_SMALL, window frames and big parts
                                                # up to DRAW, panes and shutters up to DRAW_FAR
SURFACES = {"plaster_fine": "bld_plaster_fine", "plaster_trowel": "bld_plaster_trowel", "plaster_old": "bld_plaster_old",
            "stone": "bld_stone_dry", "piode": "bld_roof_piode_f", "coppi": "bld_roof_coppi_f", "tegole": "bld_roof_tegole_f",
            "wood": "bld_wood_boards"}
SAME = {"bld_stone": "stone", "bld_roof_piode": "piode", "bld_roof_coppi": "coppi", "bld_roof_tegole": "tegole"}
WALLS = ("bld_plaster", "bld_stone")
VERSION = 4             # 4: calm fronts (shutters, stone frames), round domes; 3: the big strokes of house_face.py; 2: fronts by use, slits, steep roofs, openings set back, plinths, the Malcantone too
GRIME, ATLAS, LIT = "bld_house_grime", "bld_house_atlas", "bld_house_lit"
OLD_NAMES = {**{v: "bld_plaster" for k, v in SURFACES.items() if k.startswith(("plaster", "wood"))}, **{SURFACES[v]: k for k, v in SAME.items()},
             ATLAS: "mp_auto_atlas", LIT: "mp_auto_lit"}
LEAST = 12.0        # m, radius of a shape: 20 px at DRAW_FAR (a single window in a tile was gone at 68 m)
TRIM_SIDE = "trim_side"     # their outer sides, 5 cm: up to DRAW_SMALL
TRIM = "trim"       # frames and sills until they are written: near level only, on the atlas (framed)
FAR = "mp_far_blur"
FAR_TOP, FAR_FOOT = 0.88, 0.62      # the walls of the far level, which has no shadows, frames or plinths: their mean light, darker at the foot (as farbld.py)
BLD = r"/buildings/bld_[^/]*(?<!_col)\.cdae$"
WALLED = r"/buildings/(citta/)?bld_[^/]*(?<!_col)\.cdae$"           # with the town blocks of citta.py
# the strongest saturation (max - min) / max a plaster keeps, by hue in degrees
CHROMA = ((0, 0.23), (15, 0.33), (28, 0.42), (45, 0.42), (58, 0.35), (75, 0.22), (120, 0.16), (200, 0.15), (250, 0.14), (320, 0.15), (360, 0.22))
RAFTER_STEP, RAFTER_W, RAFTER_H = 0.85, 0.09, 0.13        # m
EAVE = (0.28, 1.7)              # m: runs of an underside down the slope that get rafters
EAVE_DIRT, FOOT_DIRT, SILL_DIRT = 0.9, 0.75, 0.95         # m: heights of the strips
BLANK_MIN, BLANK_HOUSE = 4.0, 45.0       # m of front, m2 of plan: smaller ones stay blank
BAY = 3.1                       # m of front per window at least
FREE = (2.4, 3.4)               # m in front of a blank wall that must not be roofed (a neighbour)
SLABS_ABOVE, GREY = 450.0, 0.15         # m of altitude; saturation: a grey tiled roof up there (or on an old house) is stone slabs
FRAME, GRANITE = (232, 230, 224), (150, 148, 142)
OUT = 0.012                     # m: the dirt stands this far in front of the wall


def _u(key, salt=""):
    return int.from_bytes(hashlib.md5(f"{salt}:{key}".encode()).digest()[:4], "little") / 2 ** 32


# ------------------------------------------------------------------ colours
def calm(c):
    """Plaster colours (n, 3) 0..1: the saturation bent under the limit of its hue, the light kept. White and cream stay.
    The same for a colour and its darkened copies at the foot of a wall, so the shading of a wall stays too."""
    c = np.asarray(c, np.float64)
    hi, lo = c.max(1), c.min(1)
    d = np.maximum(hi - lo, 1e-9)
    s = d / np.maximum(hi, 1e-9)
    r, g, b = c.T
    h = np.where(hi == r, ((g - b) / d) % 6, np.where(hi == g, (b - r) / d + 2, (r - g) / d + 4)) * 60
    top = np.interp(h, *np.array(CHROMA, float).T)
    knee = 0.55 * top                              # up to here as it is
    s2 = np.where(s <= knee, s, knee + (top - knee) * (1 - np.exp(-(s - knee) / (top - knee) * 0.8)))
    k = np.where(s > 1e-6, s2 / np.maximum(s, 1e-6), 1.0)
    out = hi[:, None] - (hi[:, None] - c) * k[:, None]
    w = np.array([0.30, 0.59, 0.11])
    light = (c @ w) / np.maximum(out @ w, 1e-9)
    return np.clip(out * (light ** 0.72)[:, None], 0, 1)


# ------------------------------------------------------------------ meshes of a compiled shape
def corners(m):
    """(vertices, normals, uvs, colours or None, triangles (k, 3) as stored, material number of each) of a decoded mesh."""
    a = cdae.mesh_arrays(m)
    T = a["indices"].astype(np.int64).reshape(-1, 3)
    M = np.full(len(T), -1, np.int64)
    for s, c, f in a["primitives"]:
        if not f & cdae.PRIM_NO_MATERIAL:
            M[s // 3:(s + c) // 3] = f & cdae.PRIM_MATERIAL_MASK
    n, e, data = m["colors"]
    C = np.frombuffer(data, np.uint8).reshape(n, e).copy() if n else None
    return a["verts"], a["norms"], a["tverts"].copy(), C, T, M


def put_back(m, T, M, C, UV):
    """The mesh with other materials, colours and uvs; the triangles sorted by material, one primitive each."""
    order = np.argsort(M, kind="stable")
    T, M = T[order], M[order]
    prim, n = b"", 0
    for k in np.unique(M):
        i = np.flatnonzero(M == k)
        prim += struct.pack("<3i", int(i[0]) * 3, len(i) * 3, cdae.PRIM_TRIANGLES | cdae.PRIM_INDEXED | int(k))
        n += 1
    m["primitives"] = (n, 12, prim)
    m["indices"] = (T.size, 4, T.astype("<u4").tobytes())
    if C is not None:
        m["colors"] = (len(C), C.shape[1], C.tobytes())
    m["tverts"] = (len(UV), 8, UV.astype("<f4").tobytes())


class Names:
    """The material list of a shape: number(name) adds one that is not there."""

    def __init__(self, d):
        self.d = d
        self.names = [m["name"] for m in d["materials"]]

    def number(self, name):
        if name not in self.names:
            i = len(self.names)
            self.names.append(name)
            self.d["materials"].append({"name": name, "flags": cdae.MAT_S_WRAP | cdae.MAT_T_WRAP, "reflectanceMap": i,
                                        "bumpMap": 0xFFFFFFFF, "detailMap": 0xFFFFFFFF, "detailScale": 1.0, "reflectionAmount": 1.0})
        return self.names.index(name)


# ------------------------------------------------------------------ what stands on the walls already
class Openings:
    """The windows, doors, shutters and blinds case_auto put on the walls: middle, outward direction, width, height, kind."""

    def __init__(self, level, cells):
        rows = _rows(os.path.join(level, "main/MissionGroup/buildings/case_auto/items.level.json"))
        keys = list(cells)
        box = np.array([cells[k] for k in keys])
        P, N, K, S, Cc, B = [], [], [], [], [], []
        for o in rows:
            f = _file(level, o.get("shapeName", ""))
            if not f.endswith(".cdae") or not os.path.exists(f):
                continue
            d = cdae.read(f)
            mats = [plain(m["name"]) for m in d["materials"]]
            pos = np.asarray(o["position"], float)
            for m in cdae.finest_meshes(d):
                V, Nm, UV, C, T, M = corners(m)
                on = np.array([k >= 0 and mats[k] == "mp_auto_plaster" for k in M], bool)
                U = T[on]
                U = U[Nm[U[:, 0], 2] < -0.95]
                for a, b in zip(U[:-1], U[1:]):                              # the undersides of the balcony slabs
                    if len(set(a) & set(b)) == 2:
                        B.append(V[np.unique(np.r_[a, b])] + pos)
                on = np.array([k >= 0 and mats[k] in ("mp_auto_atlas", "mp_auto_lit") for k in M], bool)
                T = T[on]
                if len(T) < 2:
                    continue
                uv = UV[T].mean(1)
                uv[:, 1] = 1 - uv[:, 1]
                hit = ((box[None, :, 0] <= uv[:, None, 0]) & (uv[:, None, 0] <= box[None, :, 2])
                       & (box[None, :, 1] <= uv[:, None, 1]) & (uv[:, None, 1] <= box[None, :, 3]))
                kind = np.where(hit.any(1), hit.argmax(1), -1)
                n = Nm[T[:, 0]]
                # two triangles of a quad follow each other
                for t in range(0, len(T) - 1):
                    if kind[t] < 0 or kind[t] != kind[t + 1] or len(set(T[t]) & set(T[t + 1])) != 2 or abs(n[t][2]) > 0.3:
                        continue
                    Q = V[np.unique(T[t:t + 2])] + pos
                    e = np.array([-n[t][1], n[t][0], 0.0])
                    s = np.ptp(Q @ e)
                    P.append(Q.mean(0)), N.append(n[t]), K.append(keys[kind[t]]), S.append((s, np.ptp(Q[:, 2]))), Cc.append(C[T[t][0], :3])
        self.P, self.N, self.S = np.array(P).reshape(-1, 3), np.array(N).reshape(-1, 3), np.array(S).reshape(-1, 2)
        self.C = np.array(Cc).reshape(-1, 3)
        self.K = np.array(K) if K else np.zeros(0, "U8")
        self.gone = self._in_garages()
        for k in "PNSCK":
            setattr(self, k, getattr(self, k)[self.gone < 0])
        self.gone = self.boxes
        self.gone_tree = cKDTree(self.gone[0]) if len(self.gone[0]) else None
        self.tree = cKDTree(self.P[:, :2]) if len(self.P) else None
        self._balconies(B)

    def _in_garages(self):
        """The windows drawn over a garage door: self.boxes (middle, direction, size) of those to take away; per opening 0 or -1."""
        out = np.full(len(self.P), -1)
        g = np.flatnonzero(self.K == "garage")
        w = np.flatnonzero([str(k).startswith("window") for k in self.K])
        if len(g) and len(w):
            for i, near in zip(g, cKDTree(self.P[w]).query_ball_point(self.P[g], 2.6)):
                for j in w[near]:
                    d, n = self.P[j] - self.P[i], self.N[i]
                    e = np.array([-n[1], n[0], 0.0])
                    if (n @ self.N[j] > 0.95 and abs(d @ n) < 0.4 and (self.S[i, 0] + self.S[j, 0]) / 2 - abs(d @ e) > 0.1
                            and (self.S[i, 1] + self.S[j, 1]) / 2 - abs(d[2]) > 0.1):
                        out[j] = 0
        self.boxes = self.P[out == 0], self.N[out == 0], self.S[out == 0]
        self.doors = self.P[g], self.N[g], self.S[g]
        # the shutters and the blind of such a window go too
        for j in np.flatnonzero((self.K == "louvre") | (self.K == "roller")):
            if len(self.boxes[0]) and self._inside(self.P[j][None])[0]:
                out[j] = 0
        return out

    def _inside(self, X, tree=None):
        """Which points lie in the box of a window that goes: its frame, open shutters, sill and flower box."""
        P, N, S = self.boxes
        hit = np.zeros(len(X), bool)
        for i, near in enumerate((tree or cKDTree(P)).query_ball_point(X, 2.0)):
            for j in near:
                d, n = X[i] - P[j], N[j]
                hit[i] |= bool(abs(d @ np.array([-n[1], n[0], 0.0])) < S[j, 0] + 0.15 and -0.1 < d @ n < 0.65
                               and -S[j, 1] / 2 - 0.35 < d[2] < S[j, 1] / 2 + 0.45)
        return hit

    def leaves(self, V, T):
        """Triangles of a mesh (level coordinates) that belong to a window that goes."""
        if self.gone_tree is None or not len(T):
            return np.zeros(len(T), bool)
        d, _ = self.gone_tree.query(V, distance_upper_bound=2.0)
        near = np.isfinite(d)
        hit = np.zeros(len(V), bool)
        if near.any():
            hit[near] = self._inside(V[near], self.gone_tree)
        span = np.ptp(V[T], axis=1)
        door = (np.hypot(span[:, 0], span[:, 1]) > 2.1) & (span[:, 2] > 1.9)             # the garage door itself
        return hit[T].all(1) & ~door

    def before_doors(self, V, T):
        """Triangles right in front of a garage door: flower boxes there have no window, also where none was drawn over the door."""
        P, N, S = self.doors
        hit = np.zeros(len(V), bool)
        if not len(P) or not len(T):
            return np.zeros(len(T), bool)
        d, near = cKDTree(P).query(V, k=min(4, len(P)), distance_upper_bound=3.5)
        for D, j in zip(d.reshape(len(V), -1).T, near.reshape(len(V), -1).T):
            ok = np.isfinite(D)
            i, q = j[ok], V[ok] - P[j[ok]]
            hit[ok] |= ((np.abs(q[:, 1] * N[i, 0] - q[:, 0] * N[i, 1]) < S[i, 0] / 2 + 0.2) & (np.abs((q * N[i]).sum(1) - 0.3) < 0.4)
                        & (np.abs(q[:, 2]) < S[i, 1] / 2 + 0.05))
        return hit[T].all(1)

    def also_in(self, boxes, doors):
        """More windows that go and more garage doors: those of the plain facades (garage_windows)."""
        self.doors = tuple(np.concatenate([a, b]) for a, b in zip(self.doors, doors))
        if len(boxes[0]):
            self.boxes = tuple(np.concatenate([a, b]) for a, b in zip(self.boxes, boxes))
            self.gone = self.boxes
            self.gone_tree = cKDTree(self.gone[0])

    def slabs(self, X):
        """Which points belong to a balcony slab."""
        hit = np.zeros(len(X), bool)
        if self.slab_tree is not None and len(X):
            m, n, L, D = self.bal_box
            _, near = self.slab_tree.query(X * (1, 1, 3), k=min(10, len(m)))        # (the floors lie over each other)
            for j in np.reshape(near, (len(X), -1)).T:
                d = X - m[j]
                hit |= ((np.abs(d[:, 0] * -n[j, 1] + d[:, 1] * n[j, 0]) < L[j] / 2 + 0.05) & (np.abs((d * n[j]).sum(1)) < D[j] / 2 + 0.05)
                        & (d[:, 2] > -0.05) & (d[:, 2] < 0.32))
        return hit

    def _balconies(self, B):
        """self.bal: (middle of the lower side, outward direction, length, depth) of the balcony slabs."""
        self.bal, slab = [], []
        walls = cKDTree(self.P) if len(self.P) else None
        for q in B if walls is not None else ():
            c = q.mean(0)
            f = q[np.argsort(np.linalg.norm(q - q[0], axis=1))]
            a, b = f[1] - f[0], f[2] - f[0]                                  # the two sides of the rectangle
            la, lb = np.linalg.norm(a), np.linalg.norm(b)
            if len(q) == 4 and 0.45 < la < 3.0 and lb > 0.8:
                slab.append((c, a / la, lb, la))
            d, i = walls.query(c + [0, 0, 1.2], k=min(4, len(self.P)))
            i = np.atleast_1d(i)[np.atleast_1d(d) < 3.5]
            for j in i:
                n = self.N[j]
                e = np.array([-n[1], n[0], 0.0])
                L, D = np.ptp(q @ e), np.ptp(q @ n)
                back = (q @ n).min() - self.P[j] @ n
                if abs(back) < 0.35 and L > 0.8 and 0.45 < D < 3.0 and abs(L * D - 2 * np.linalg.norm(np.cross(q[1] - q[0], q[2] - q[0])) / 2) < 0.3 * L * D:
                    self.bal.append((c, n, float(L), float(D)))
                    break
        self.bal_box = [np.array(v) for v in zip(*slab)] if slab else None         # every slab, on a wall of the list or not
        self.slab_tree = cKDTree(self.bal_box[0] * (1, 1, 3)) if slab else None
        self.bal_tree = cKDTree([b[0][:2] for b in self.bal]) if self.bal else None

    def on(self, poly):
        """Numbers of the openings on a house (its plan)."""
        if self.tree is None:
            return np.zeros(0, int)
        x0, y0, x1, y1 = poly.bounds
        i = np.array(self.tree.query_ball_point(((x0 + x1) / 2, (y0 + y1) / 2), math.hypot(x1 - x0, y1 - y0) / 2 + 0.5), int)
        if not len(i):
            return i
        return i[shapely.distance(poly, shapely.points(self.P[i, :2])) < 0.35]


def _rows(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(ln) for ln in f if ln.strip()]


def _file(level, shape):
    """The path of a shape of the level (/levels/<name>/art/...)."""
    p = str(shape).lstrip("/").split("/")
    return os.path.join(level, *p[2:])


# ------------------------------------------------------------------ new pieces
class Quads:
    """Quads by material: corners counter-clockwise seen from their normal. mark: the plan centre of the house they hang on."""

    def __init__(self, mark=(0.0, 0.0)):
        self.q, self.mark, self.later = {}, mark, []
        self.b = {}                 # {(level, material): [(corners (k, 4, 3), uvs, colours, mark)]}: whole parts, level 0 small, 1 big, 2 far,
                                    # 3 seen alike from everywhere (a shutter's front), 4 the same until DRAW

    def block(self, mat, P, uv, c, level=0):
        self.b.setdefault((level, mat), []).append((P, uv, c, self.mark))

    def add(self, mat, P, uv, c=(255, 255, 255, 255)):
        self.q.setdefault(mat, []).append((np.asarray(P, float), np.asarray(uv, float), c, self.mark))

    def merge(self, other):
        for k, v in other.q.items():
            self.q.setdefault(k, []).extend(v)
        for k, v in other.b.items():
            self.b.setdefault(k, []).extend(v)
        self.later += other.later

    def packed(self):
        """What a worker sends back: the parts of a zone lie packed until their tile is written (as they are, those of Lugano take 4 GB and no
        machine of 16 has room for the workers beside them, 2026-12-31)."""
        return zlib.compress(pickle.dumps((self.q, self.b), 5), 1), self.later

    @classmethod
    def unpacked(cls, packs):
        out = cls()
        for data, _ in packs:
            x = cls()
            x.q, x.b = pickle.loads(zlib.decompress(data))
            out.merge(x)
        return out

    def materials(self):
        return {m for m in self.q} | {m for _, m in self.b}

    def arrays(self, origin, mats, only=None, levels=(0, 1)):
        P, U, H, C, N, TM = [], [], [], [], [], []
        for i, m in enumerate(mats):
            if only is not None and not only(m):
                continue
            for q, uv, c, mark in self.q.get(m, ()):
                n = np.cross(q[1] - q[0], q[2] - q[0])
                ln = np.linalg.norm(n)
                if ln < 1e-9:
                    continue
                P.append(q - origin), U.append(uv), C.append([c] * 4), N.append([n / ln] * 4), TM.append(i)
                H.append([(mark[0] - origin[0], 1.0 - (mark[1] - origin[1]))] * 4)          # (cdae stores 1 - v)
        P, U, C, N, H, TM = [np.array(P, float).reshape(-1, 3)], [np.array(U, float).reshape(-1, 2)], [np.array(C, float).reshape(-1, 4)], \
            [np.array(N, float).reshape(-1, 3)], [np.array(H, float).reshape(-1, 2)], [np.array(TM, int)]
        for i, m in enumerate(mats):
            for q, uv, c, mark in (b for v in levels for b in self.b.get((v, m), ())):
                n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
                n /= np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
                P.append((q - origin).reshape(-1, 3)), U.append(uv.reshape(-1, 2)), C.append(c.reshape(-1, 4)), N.append(np.repeat(n, 4, 0))
                TM.append(np.full(len(q), i))
                H.append(np.tile((mark[0] - origin[0], 1.0 - (mark[1] - origin[1])), (4 * len(q), 1)))
        TM = np.concatenate(TM)
        k = len(TM)
        if not k:
            return None
        T = (np.arange(k)[:, None, None] * 4 + np.array([[0, 1, 2], [0, 2, 3]])[None]).reshape(-1, 3)
        P, TM = np.concatenate(P), np.repeat(TM, 2)
        full = (T[:, 1:] != T[:, :-1]).all(1) & (np.abs(P[T[:, 1]] - P[T[:, 2]]).max(1) > 1e-6)          # a triangle of the kit: a quad with two equal corners
        T, TM = T[full], TM[full]
        return dict(positions=P, tris=T, tri_materials=TM, uvs=np.concatenate(U),
                    uvs2=np.concatenate(H), normals=np.concatenate(N), colors=np.concatenate(C).astype(np.uint8))


def framed(q, sides=True):
    """What q has beside its panes and flat shutters (those are in the tile's other shape), the frames and sills (TRIM) on a white spot of
    the window atlas: a material less in every tile. sides: their outer sides too."""
    out = Quads()
    out.q = {m: list(v) for m, v in q.q.items() if m not in (TRIM, TRIM_SIDE, ATLAS, LIT)}
    out.b = q.b
    white = np.array([(0.004, 0.004), (0.008, 0.004), (0.008, 0.008), (0.004, 0.008)])
    trim = q.q.get(TRIM, []) + (q.q.get(TRIM_SIDE, []) if sides else [])
    if trim:
        out.q[ATLAS] = [(P, white, c, mark) for P, _, c, mark in trim]
    return out


def rafters(tris, tint, out):
    """Rafters under the sloped undersides (k, 3, 3) of a roof, down the slope every RAFTER_STEP m."""
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]
    n[n[:, 2] > 0] *= -1
    key = np.c_[np.round(n * 25), np.round((n * (tris[:, 0] - tris[0, 0])).sum(1) / 0.06)].astype(int)
    count = 0
    for k in np.unique(key, axis=0):
        t = tris[(key == k).all(1)]
        nn = n[(key == k).all(1)][0]
        e = np.array([-nn[1], nn[0], 0.0])
        e /= np.linalg.norm(e)
        s = np.cross(e, nn)
        s = s if s[2] < 0 else -s                                 # down the slope
        o = t[0, 0]
        uv = np.stack([(t - o) @ e, (t - o) @ s], -1)              # (k, 3, 2)
        u0, u1 = uv[..., 0].min(), uv[..., 0].max()
        for u in np.arange(math.ceil((u0 + 0.12) / RAFTER_STEP), (u1 - 0.12) / RAFTER_STEP) * RAFTER_STEP:
            seg = []
            for a in uv[(uv[..., 0].min(1) < u) & (uv[..., 0].max(1) > u)]:
                cut = []
                for i in range(3):
                    p, q = a[i], a[(i + 1) % 3]
                    if (p[0] - u) * (q[0] - u) < 0:
                        cut.append(p[1] + (q[1] - p[1]) * (u - p[0]) / (q[0] - p[0]))
                if len(cut) == 2:
                    seg.append(sorted(cut))
            runs = []
            for a, b in sorted(seg):
                if runs and a <= runs[-1][1] + 0.02:
                    runs[-1][1] = max(runs[-1][1], b)
                else:
                    runs.append([a, b])
            for a, b in runs:
                if not EAVE[0] <= b - a <= EAVE[1]:
                    continue
                b -= 0.05
                p = o + e * (u - RAFTER_W / 2) + s * a
                L, W, H = s * (b - a), e * RAFTER_W, nn * RAFTER_H
                ln = b - a
                v = 0.0675 * (1 + int(_u(f"{p[0]:.1f}{p[1]:.1f}") * 12))        # one board of the picture
                for q, w in (((p + H, p + H + L, p + H + L + W, p + H + W), RAFTER_W), ((p, p + L, p + L + H, p + H), RAFTER_H),
                             ((p + W + H, p + W + H + L, p + W + L, p + W), RAFTER_H)):
                    out.add(SURFACES["wood"], q, [(0, v), (ln / 2, v), (ln / 2, v + w / 2), (0, v + w / 2)], tint)
                out.add(SURFACES["wood"], (p + L + H, p + L, p + L + W, p + L + W + H), [(0, v), (0.06, v), (0.06, v + 0.04), (0, v + 0.04)], tint)
                count += 1
    return count


# the dirt picture: rows (v from the bottom, 0..1) and the number of streak cells
EAVE_V, FOOT_V, SILL_V, SILLS = (0.75, 1.0), (0.5, 0.75), (0.0, 0.5), 4


def grime_picture(size=1024):
    """Dirt by its own opacity: a run under the eaves, splashes over the ground, streaks under sills. Drawn here."""
    from scipy.ndimage import gaussian_filter
    rng = np.random.default_rng(31)
    H, W = size // 4, size

    def n(h, w, sy, sx):
        a = gaussian_filter(rng.standard_normal((h, w)), (sy, sx), mode=("nearest", "wrap"))
        return a / a.std()
    y = np.linspace(0, 1, H)[:, None]                          # 0 at the top of the strip
    streak = n(H, W, 60, 3.0) * 0.6 + n(H, W, 80, 14) * 0.6
    eave = np.clip((1 - y) ** 1.6 * (0.40 + 0.16 * streak + 0.05 * n(H, W, 3, 3)), 0, 0.62) * np.clip((1 - y) * 6, 0, 1)
    edge = 0.55 + 0.16 * n(H, W, 1, 30)[:1] + 0.07 * n(H, W, 1, 8)[:1]            # how far up the splashes reach
    foot = np.clip((y - (1 - edge)) / np.maximum(edge, 0.1), 0, 1) ** 1.3 * (0.46 + 0.10 * n(H, W, 6, 6) + 0.05 * n(H, W, 2, 2))
    foot = np.clip(foot, 0, 0.66)
    y2 = np.linspace(0, 1, 2 * H)[:, None]
    sill = np.zeros((2 * H, W))
    cw = W // SILLS
    x = np.linspace(-1, 1, cw)[None]
    for k in range(SILLS):
        a = np.zeros((2 * H, cw))
        for side in (-0.80, 0.80):                              # most of the water runs off the ends of the sill
            for _ in range(5):
                c, w, ln, s = side + rng.normal(0, 0.07), rng.uniform(0.015, 0.05), rng.uniform(0.35, 1.0), rng.uniform(0.18, 0.42)
                a = np.maximum(a, s * np.exp(-((x - c) / w) ** 2) * np.clip(1 - y2 / ln, 0, 1) ** 0.9)
        for _ in range(9):
            c, w, ln, s = rng.uniform(-0.75, 0.75), rng.uniform(0.02, 0.09), rng.uniform(0.15, 0.6), rng.uniform(0.05, 0.18)
            a = np.maximum(a, s * np.exp(-((x - c) / w) ** 2) * np.clip(1 - y2 / ln, 0, 1))
        sill[:, k * cw:(k + 1) * cw] = np.clip(gaussian_filter(a, (4, 1.2)), 0, 0.5) * np.clip((1 - np.abs(x)) * 12, 0, 1)
    A = np.concatenate([eave, foot, sill], 0)
    col = np.zeros((4 * H, W, 3))
    col[:H], col[H:2 * H], col[2 * H:] = (62, 60, 54), (74, 70, 56), (66, 64, 58)
    col[H:2 * H] += np.clip(n(H, W, 20, 30), -1, 1)[..., None] * np.array([-8, 3, -10])          # a little green in places
    return Image.fromarray(np.dstack([np.clip(col, 0, 255), A * 255]).round().astype(np.uint8), "RGBA")


def dirt(tris, nrm, foot, sills, out, holes):
    """The strips of one house. tris: its walls (k, 3, 3), nrm their outward normals; foot: the plinth's triangles; sills: (middle
    of the lower edge, outward direction, width) of its windows; holes: its openings that go back into the wall (deep_windows.Holes)."""
    if not len(tris):
        return
    zlow = tris[:, :, 2].min()
    # upper edges: used by one triangle only, the triangle under them
    E = np.concatenate([tris[:, [0, 1, 2]], tris[:, [1, 2, 0]], tris[:, [2, 0, 1]]])
    En = np.tile(nrm, (3, 1))
    a = np.sort(np.round(E[:, :2] / 0.02).astype(np.int64) @ np.array([1, 1 << 21, 1 << 42]), axis=1)
    _, inv, cnt = np.unique(a, axis=0, return_inverse=True, return_counts=True)
    top = (cnt[inv.ravel()] == 1) & (E[:, 2, 2] < np.minimum(E[:, 0, 2], E[:, 1, 2]) - 0.3) & (np.abs(En[:, 2]) < 0.1)
    for (p, q, _), n in zip(E[top], En[top]):
        ln = float(np.hypot(*(q - p)[:2]))
        if ln < 0.5 or min(p[2], q[2]) - zlow < 2.0:
            continue
        o = n * OUT
        if np.cross(q - p, [0, 0, 1.0]) @ n < 0:
            p, q = q, p
        h = np.array([0, 0, EAVE_DIRT])
        u = p[:2] @ np.array([1.0, 1.0]) / 4 % 1
        for t0, t1 in holes.runs(p, q, -EAVE_DIRT, 0):
            a, b, ua, ub = p + (q - p) * t0, p + (q - p) * t1, u + ln / 4 * t0, u + ln / 4 * t1
            out.add(GRIME, (a - h + o, b - h + o, b + o, a + o), [(ua, EAVE_V[0] + 0.004), (ub, EAVE_V[0] + 0.004),
                                                                  (ub, EAVE_V[1] - 0.004), (ua, EAVE_V[1] - 0.004)])
    for t in foot:                                             # the band of plinth: its upper edges
        n = np.cross(t[1] - t[0], t[2] - t[0])
        ln = np.linalg.norm(n)
        if ln < 1e-6 or abs(n[2]) > 0.1 * ln:
            continue
        n /= ln
        i = int(np.argmin(t[:, 2]))
        p, q = t[(i + 1) % 3], t[(i + 2) % 3]
        L = float(np.hypot(*(q - p)[:2]))
        if L < 0.25 or min(p[2], q[2]) - t[i, 2] < 0.08:
            continue
        o = n * 0.004
        if np.cross(q - p, [0, 0, 1.0]) @ n < 0:
            p, q = q, p
        d = np.array([0, 0, 0.30])                             # over the band too
        h = np.array([0, 0, FOOT_DIRT - 0.30])
        u = (p[:2] @ np.array([n[1], -n[0]])) / 4 % 1 * -1
        v0, v1 = FOOT_V[0] + 0.004, FOOT_V[1] - 0.004
        vm = v0 + (v1 - v0) * 0.30 / FOOT_DIRT
        s = n * plinths.OUT                                    # the band stands out by the end of the step
        for low, high, out_by, va, vb in ((-d, 0 * d, o + s, v0, vm), (0 * d, h, o, vm, v1)):
            for t0, t1 in holes.runs(p, q, low[2], high[2]):
                a, b, ua, ub = p + (q - p) * t0 + out_by, p + (q - p) * t1 + out_by, u + L / 4 * t0, u + L / 4 * t1
                out.add(GRIME, (a + low, b + low, b + high, a + high), [(ua, va), (ub, va), (ub, vb), (ua, vb)])
    for c, n, w in sills:
        k = _u(f"{c[0]:.1f}:{c[1]:.1f}:{c[2]:.1f}", "sill")
        if k > 0.7:
            continue
        i = int(k / 0.7 * SILLS)
        e = np.array([-n[1], n[0], 0.0]) * (w / 2 + 0.10)
        z = np.array([0, 0, SILL_DIRT])
        if holes.runs(c - e, c + e, -SILL_DIRT, -0.05) != [(0.0, 1.0)]:       # a door right below
            continue
        c = c + n * OUT
        out.add(GRIME, (c - e - z, c + e - z, c + e, c - e), [((i + 0.01) / SILLS, 0.004), ((i + 0.99) / SILLS, 0.004),
                                                             ((i + 0.99) / SILLS, 0.496), ((i + 0.01) / SILLS, 0.496)])


class Roofed:
    """What is under a roof, on a grid of 1 m of the zone: a wall with a roof in front of it faces a neighbour. top: the height of that roof."""

    def __init__(self, jobs):
        from PIL import ImageDraw
        b = area.zone_box().bounds if ZONE else (-5e3, -5e3, 5e3, 5e3)
        self.o = np.floor(b[:2])
        im = Image.new("F", (int(b[2] - b[0]) + 2, int(b[3] - b[1]) + 2), -1e4)
        d = ImageDraw.Draw(im)
        tris, high = [np.zeros((0, 6))], [np.zeros(0)]
        for f, pos in jobs:
            s = cdae.read(f)
            for m in cdae.finest_meshes(s):
                V, _, _, _, T, M = corners(m)
                on = np.array([k >= 0 and s["materials"][k]["name"].startswith("bld_roof_") for k in M], bool)
                tris.append((V[T[on]][..., :2] + np.asarray(pos[:2]) - self.o).round(1).reshape(-1, 6))
                high.append(V[T[on]][..., 2].max(1) + pos[2])
        tris, high = np.concatenate(tris), np.concatenate(high)
        k = np.argsort(high, kind="stable")                       # the highest last
        for t, z in zip(tris[k].tolist(), high[k].tolist()):
            d.polygon(t, fill=z)
        self.top = np.asarray(im)
        self.a = self.top > -9e3

    def over(self, P, z):
        """Share of the points with a roof higher than z."""
        i = np.round(P - self.o).astype(int)
        ok = (i >= 0).all(1) & (i[:, 0] < self.a.shape[1]) & (i[:, 1] < self.a.shape[0])
        return float((self.top[i[ok, 1], i[ok, 0]] > z).mean()) if ok.any() else 0.0

    def share(self, P):
        i = np.round(P - self.o).astype(int)
        ok = (i >= 0).all(1) & (i[:, 0] < self.a.shape[1]) & (i[:, 1] < self.a.shape[0])
        return float(self.a[i[ok, 1], i[ok, 0]].mean()) if ok.any() else 0.0


def window(q, c, n, w, h, style, k):
    """A window for draw_window, once it is known whether the wall has room for it (new_windows)."""
    q.later.append((np.asarray(c, float), np.asarray(n, float), w, h, style, k, q.mark))


def draw_window(q, c, n, w, h, style, k, deep):
    """A window on a wall as case_auto builds it. c: the middle of its lower edge on the wall; style: shutter colour or None (a
    roller blind), frame, sill; deep: m the pane goes behind the wall."""
    X = CTX
    e = np.array([-n[1], n[0], 0.0])
    z = np.array([0, 0, 1.0])
    white = (255, 255, 255, 255)

    def box(mat, u0, u1, z0, z1, d0, d1, col, faces, seen):
        p = lambda u, zz, d: c + e * u + z * zz + n * d
        f = [(p(u0, z0, d1), p(u1, z0, d1), p(u1, z1, d1), p(u0, z1, d1)), (p(u1, z0, d1), p(u1, z0, d0), p(u1, z1, d0), p(u1, z1, d1)),
             (p(u0, z0, d0), p(u0, z0, d1), p(u0, z1, d1), p(u0, z1, d0)), (p(u0, z1, d1), p(u1, z1, d1), p(u1, z1, d0), p(u0, z1, d0)),
             (p(u0, z0, d0), p(u1, z0, d0), p(u1, z0, d1), p(u0, z0, d1))]
        for i in faces:
            q.add(mat if i in seen else TRIM_SIDE, f[i], [(0, 0), (1, 0), (1, 1), (0, 1)], tuple(col) + (255,))
    g = lambda u, zz, d: c + e * u + z * zz + n * d
    uvs = X.uv
    pane = OUT if not deep else 0.03 - deep
    lit = _u(k, "lit") < 0.25
    cell = style.get("cell")
    if cell:
        lit = lit and cell == "door_glass"
    q.add(LIT if lit else ATLAS, (g(-w / 2, 0, pane), g(w / 2, 0, pane), g(w / 2, h, pane), g(-w / 2, h, pane)),
          uvs[cell or "window%d" % int(_u(k, "pane") * 4)], tuple(style.get("tone", white[:3])) + (255,))
    r, back = 0.07, min(0.0, pane)
    for u0, u1, z0, z1, faces, seen in ((-w / 2 - r, -w / 2, -r, h + r, (0, 1, 2), (0, 1)), (w / 2, w / 2 + r, -r, h + r, (0, 1, 2), (0, 2)),
                                        (-w / 2, w / 2, h, h + r, (0, 3, 4), (0, 4))):          # seen: the front and the side to the pane
        box(TRIM, u0, u1, z0, z1, back, 0.05, style["frame"], faces, seen)      # (front, sides or top and underside: the others meet)
    if style["sill"] is not None:
        box(TRIM, -w / 2 - 0.08, w / 2 + 0.08, -0.07, 0.0, back, 0.12, style["sill"], (0, 1, 2, 3, 4), (0, 3))
    if style["sh"] is not None:
        for side in (-1, 1):
            t = 180.0 if style.get("closed") else house_face.turn_of(k if _u(k, "half") < 0.8 else f"{k}:{side}", True)
            hinge = c + e * side * (w / 2 + (r + house_face.JAMB if t < 90 else 0.0)) + n * (0.018 if t < 90 else 0.05) - z * 0.02
            house_face.leaf(q, ATLAS, np.asarray(uvs["louvre"], float), hinge, e * side, n, w / 2, h + 0.04, t, style["sh"])
    elif style["blind"] is not None:
        dn = h * (0.15, 0.35, 0.6, 0.0)[int(_u(k, "down") * 4)]
        if dn:
            q.add(ATLAS, (g(-w / 2, h - dn, back + 0.02), g(w / 2, h - dn, back + 0.02), g(w / 2, h, back + 0.02), g(-w / 2, h, back + 0.02)), uvs["roller"],
                  tuple(style["blind"]) + (255,))


def redraw(X, q, mine, ops, key):
    """The flat pictures of a house (numbers mine in X.op) as windows and doors of their own."""
    op = X.op
    sh = house_face.tone_of(op, ops, key)
    blind = ((236, 234, 228), (206, 204, 198), (150, 146, 140), (118, 92, 70))[int(_u(key, "blind") * 4)]
    frame = (150, 148, 142) if sh and _u(key, "granite") < 0.4 else (232, 230, 224) if sh or _u(key, "frame") < 0.7 else (92, 90, 88)
    wood = ((92, 62, 42), (70, 84, 66), (110, 78, 50), (86, 88, 90))[int(_u(key, "wood door") * 4)]
    for j in mine:
        p, n, (w, h), kind, own, closed, lit, name, *_ = X.old.F[op.own[j]]
        c = p - np.array([0, 0, h / 2]) - n * 0.026
        k = f"{key}:{p[0]:.1f}:{p[1]:.1f}:{p[2]:.1f}"
        style = dict(sh=sh if own else None, blind=blind if not own and kind in ("win", "tall") else None, frame=frame, sill=GRANITE, closed=closed and _u(k, "shut") < 0.35)
        if kind in ("door", "garage"):
            metal = "metal" in name or "grey" in name or "modern" in name
            style.update(cell="garage" if kind == "garage" else "door_glass" if "glass" in name else "door_metal" if metal and "door_metal" in X.uv else "door",
                         tone=((124, 88, 58), (112, 114, 114), (206, 204, 196), (84, 92, 88))[int(_u(key, "gate") * 4)] if kind == "garage" else (130, 132, 132) if metal else wood,
                         blind=None, sill=None, frame=GRANITE if kind == "door" else frame)
        window(q, c, n, w, h, style, k)


def blank_fronts(t, n, hull, others, ops, q, key):
    """Windows on the fronts of a house that have none. t, n: its upright walls and their outward normals; others: middles of the
    drawn openings of the shape (barns, vents, shops); ops: its numbers in CTX.op. -> how many."""
    X = CTX
    zt, zb = t[:, :, 2].max(), t[:, :, 2].min()
    if hull.area < BLANK_HOUSE or hull.area > 700:
        return 0
    K, P, S = X.op.K[ops], X.op.P[ops], X.op.S[ops]
    win = np.array([k.startswith("window") for k in K], bool)
    lived = win.sum() >= 2
    if lived:
        size = np.median(S[win], 0)
        w, h = float(np.clip(size[0], 0.8, 1.4)), float(np.clip(np.median(S[win][:, 1]), 1.0, 1.5))
        sills = P[win][:, 2] - S[win][:, 1] / 2
        lv = np.sort(sills)
        levels = [float(np.median(g)) for g in np.split(lv, np.flatnonzero(np.diff(lv) > 1.2) + 1)]
        lou, rol = K == "louvre", K == "roller"
        sh = tuple(int(v) for v in np.median(X.op.C[ops][lou], 0)) if lou.sum() >= 2 else None
        bl = tuple(int(v) for v in np.median(X.op.C[ops][rol], 0)) if rol.any() else None
        style = dict(sh=sh, blind=bl, frame=GRANITE if sh and _u(key, "granite") < 0.5 else FRAME, sill=GRANITE)
    else:
        w, h, levels = 0.75, 0.75, None
        style = dict(sh=None, blind=None, frame=GRANITE, sill=GRANITE)
    ang = np.round(np.degrees(np.arctan2(n[:, 1], n[:, 0])) / 6).astype(int) % 60
    off = np.round((n * (t[:, 0] - t[0, 0])).sum(1) / 0.35).astype(int)
    done = 0
    for a in np.unique(np.c_[ang, off], axis=0):
        s = (ang == a[0]) & (off == a[1])
        tt, nn = t[s], n[s].mean(0)
        nn[2] = 0
        nn /= np.linalg.norm(nn)
        e = np.array([-nn[1], nn[0], 0.0])
        o = float((tt[:, 0] @ nn).max())
        U = tt @ e
        u0, u1 = U.min(), U.max()
        L = u1 - u0
        if L < BLANK_MIN:
            continue
        on = lambda Q: (np.abs(Q @ nn - o) < 0.8) & (Q @ e > u0 - 0.2) & (Q @ e < u1 + 0.2)
        if (len(P) and on(P).any()) or (len(others) and on(others).any()):
            continue
        us = np.linspace(u0 + 0.5, u1 - 0.5, max(3, int(L)))
        base = nn * o
        if X.roofed.share(np.concatenate([(base + nn * d)[None, :2] + us[:, None] * e[None, :2] for d in FREE])) > 0.12:
            continue
        nb = max(1, int((L - 0.8) / BAY))
        k = f"{key}:{a[0]}:{a[1]}"
        if _u(k, "none") < (0.12 if lived else 0.35):                    # some gables are blank
            continue
        for b in range(nb):
            uc = u0 + L * (b + 0.5) / nb
            if nb > 1 and _u(f"{k}:{b}", "bay") < 0.22:
                continue
            reach = w / 2 + (w / 2 + 0.12 if style["sh"] else 0.15)
            tops, lows = [], []
            for uu in (uc - reach, uc, uc + reach):                       # the wall there: from its lowest to its highest point
                zz = []
                for tri, U3 in zip(tt, U):
                    if U3.min() <= uu <= U3.max():
                        for i in range(3):
                            j = (i + 1) % 3
                            if (U3[i] - uu) * (U3[j] - uu) <= 0 and abs(U3[i] - U3[j]) > 1e-6:
                                f = (uu - U3[i]) / (U3[j] - U3[i])
                                zz.append(tri[i, 2] + f * (tri[j, 2] - tri[i, 2]))
                if not zz:
                    break
                tops.append(max(zz)), lows.append(min(zz))
            if len(tops) < 3:
                continue
            top, low = min(tops), max(lows)
            c = base + e * uc
            g = max(X.ground(*(c + nn * 0.6 + e * v)[:2]) for v in (-w / 2, w / 2))
            zs = levels if levels is not None else [top - 0.45 - h - 2.8 * i for i in range(3)]
            for z in zs:
                if z + h + 0.25 > top or z < max(low + 0.2, g + 0.85) or (z + h + 0.1 > top - 0.1):
                    continue
                window(q, np.array([c[0], c[1], z]) + nn * 0.004, nn, w, h, style, f"{k}:{b}:{z:.1f}")
                done += 1
    return done


# ------------------------------------------------------------------ one building shape
class Ctx:
    pass


def slab_roofs(G, near, mats, pos, wtree, lab, house):
    """{mesh: its triangles of tiles that are stone slabs}: the build knows a roof's colour only, and a grey one became tiles.
    High up, or on an old house, it is slabs."""
    out, x = {}, "bld_roof_tegole"
    for k, (m, (V, N, UV, C, T, M)) in enumerate(G):
        if id(m) not in near or x not in mats or C is None:
            continue
        j = np.flatnonzero(M == mats.index(x))
        if not len(j):
            continue
        P = V[T[j]].astype(float) + pos
        h = lab[wtree.query(P.mean(1))[1]]
        tone = C[T[j, 0], :3] * np.array(MEANS["tegole"])
        s = 1 - tone.min(1) / np.maximum(tone.max(1), 1e-6)
        keep = []
        for a in np.unique(h):
            i, kind = np.flatnonzero(h == a), house.get(a)
            old = (kind[0] if isinstance(kind, tuple) else kind) == "old"
            if kind is not None and np.median(s[i]) < GREY and (old or P[i, :, 2].mean() > SLABS_ABOVE):
                keep.append(j[i])
        if keep:
            out[k] = np.concatenate(keep)
    return out


def roofs_of(G, near, mats, pos, hulls, slabs):
    """{house: (triangles facing up, covering, tone 0..255)}, the covering most of the roof has.
    hulls: {house: its plan}. A piece of roof belongs to the largest house under its middle, or to the nearest (the nearest wall
    triangle is no guide: a big slope has its middle far from its own walls)."""
    ids = list(hulls)
    tree = shapely.STRtree([hulls[h] for h in ids])
    size = np.array([hulls[h].area for h in ids])

    def owner(P):
        c = shapely.points(P.mean(1)[:, :2])
        out = np.full(len(c), -1)
        a, b = tree.query(c, predicate="within")
        for i in np.argsort(size[b], kind="stable"):
            out[a[i]] = b[i]
        no = np.flatnonzero(out < 0)
        if len(no):
            out[no] = tree.nearest(c[no])
        return np.array(ids)[out]
    T3, H, K, C3 = [], [], [], []
    kinds = list(MEANS) + ["metal", "flat"]
    for k, (m, (V, N, UV, C, T, M)) in enumerate(G):
        if id(m) not in near:
            continue
        for i in np.unique(M):
            x = mats[i][9:] if i >= 0 and mats[i].startswith("bld_roof_") else None
            if x not in kinds:
                continue
            j = np.flatnonzero(M == i)
            P = V[T[j]].astype(float) + pos
            n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
            j, P = j[np.abs(n[:, 2]) > 0.3 * np.linalg.norm(n, axis=1)], P[np.abs(n[:, 2]) > 0.3 * np.linalg.norm(n, axis=1)]
            if not len(j):
                continue
            kk = np.full(len(j), kinds.index(x))
            if k in slabs:
                kk[np.isin(j, slabs[k])] = kinds.index("piode")
            T3.append(P), K.append(kk), H.append(owner(P))
            C3.append((C[T[j, 0], :3] / 255.0 if C is not None else np.ones((len(j), 3))) * np.array(MEANS.get(x, (150, 150, 150))))
    if not T3:
        return {}
    T3, H, K, C3 = map(np.concatenate, (T3, H, K, C3))
    out = {}
    order = np.argsort(H, kind="stable")
    for r in np.split(order, np.flatnonzero(np.diff(H[order])) + 1):
        a = np.linalg.norm(np.cross(T3[r][:, 1] - T3[r][:, 0], T3[r][:, 2] - T3[r][:, 0]), axis=1)
        k = int(np.bincount(K[r], weights=a).argmax())
        out[H[r[0]]] = T3[r], kinds[k], tuple(np.median(C3[r][K[r] == k], 0))
    return out


def stack_top(t):
    """(middle of the top, its direction, width, depth) of a chimney stack."""
    P = t.reshape(-1, 3)
    z = P[:, 2].max()
    r = shapely.MultiPoint(P[:, :2]).minimum_rotated_rectangle
    q = np.array(r.exterior.coords)[:4]
    a, b = q[1] - q[0], q[2] - q[1]
    c = q.mean(0)
    return np.array([c[0], c[1], z]), a / max(np.linalg.norm(a), 1e-9), float(np.linalg.norm(a)), float(np.linalg.norm(b))


def dress_house(h, key, hull, age, t, n, at, ops, q, stacks, roof, G, mats, look, new=()):
    """The parts of the kit on one house. new: the openings blind_fronts gave it. -> {part: how many}"""
    X = CTX
    stone, tone = 0, []
    for k, j in at[:: max(1, len(at) // 40)]:
        V, N, UV, C, T, M = G[k][1]
        stone += mats[M[j]] == "bld_stone"
        if C is not None and mats[M[j]] == "bld_plaster":
            tone.append(C[T[j, 0], :3] / 255.0)
    wall = house_face.lime(calm(np.median(tone, 0)[None]))[0] * np.array(MEANS["plaster"]) if tone else np.array((205, 200, 188.0))
    stone = stone > 0.5 * len(at[:: max(1, len(at) // 40)])
    op = X.op
    P, N, S, K = op.P[ops], op.N[ops], op.S[ops], op.K[ops]
    board = np.r_[op.board[ops], np.array([v[3] == "window_s" for v in new], bool)]
    if new:
        a, b, c, d = zip(*new)
        P, N, S, K = np.r_[P, a], np.r_[N, b], np.r_[S, c], np.r_[K.astype("U12"), np.array(d, "U12")]
    win = sum(str(k).startswith(("window", "ribbon")) for k in K)
    tall = float(np.ptp(t[:, :, 2])) if len(t) else 0.0
    kind = house_parts.house_type(stone, age, hull.area, tall, win, roof is None or roof[1] == "flat")
    x0, y0, x1, y1 = hull.bounds
    bal = [op.bal[i] for i in op.bal_tree.query_ball_point(((x0 + x1) / 2, (y0 + y1) / 2), math.hypot(x1 - x0, y1 - y0) / 2 + 2)
           if hull.distance(shapely.Point(op.bal[i][0][:2] - op.bal[i][1][:2] * op.bal[i][3] / 2)) < 0.4] if op.bal_tree is not None else []
    wood = tuple(v * 0.45 for v in look[1][:3]) if isinstance(look, tuple) else (112, 86, 64)
    H = house_parts.House(X.kit, q, key, kind, t, n, hull, tuple(wall), roof, (P, N, S, K, None, board), bal, stacks,
                          X.panels, X.ground, X.roofed, wood)
    year = X.register.of(hull)[2]
    old = 0 < year < 1946 or not year and (age == "old" or stone)
    house_face.dress(H, X, old, kind == "palazzo" and (old or not year) and _u(key, "courses") < 0.7 or kind == "village" and old and tall > 7.5 and _u(key, "courses") < 0.25,
                     tuple(wall), ATLAS)
    out = H.dress()
    out["is_" + kind] = 1
    return out


def blind(X, key, hull, t, n, stone, ops, others, size, q):
    """blind_fronts.Front of a house whose openings cover next to nothing of its walls, None of one that has its openings.
    others, size: middles and areas of the plain openings of the shape."""
    wall = np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1).sum() / 2
    on = shapely.contains_xy(hull.buffer(0.5), others[:, 0], others[:, 1])
    kinds = X.op.K[ops]
    s = [j for j, k in zip(ops, kinds) if str(k) not in ("louvre", "roller")]
    if (X.op.S[s].prod(1).sum() if s else 0) + size[on].sum() > blind_fronts.BLIND * wall:
        return None
    return blind_fronts.Front(X, q, key, hull, t, n, np.r_[X.op.P[s].reshape(-1, 3), others[on]], *X.register.of(hull), stone, ATLAS, LIT, TRIM)


def shape_work(job):
    """(new bytes of a building shape, {tile: Quads}, counts)."""
    X, f, pos = CTX, job[0], np.asarray(job[1], float)
    d = cdae.read(f)
    rep = dict(houses=0, left=0, rafters=0, boards=0, old=0, trowel=0, fine=0, windows=0, slabs=0, gaps=0, leaves=0)
    rep["redrawn"] = set()
    nm = Names(d)
    mats = [plain(x) for x in nm.names]
    near = {id(m) for m in cdae.finest_meshes(d)}
    G = [(m, corners(m)) for m in d["meshes"] if m["type"] == 0]
    # the houses, from the nearest meshes together
    W, WN, at = [], [], []
    rep["blind"] = []
    plinth, others, sacred = [], [np.zeros((0, 3))], [np.zeros((0, 3))]
    size = [np.zeros(0)]
    for k, (m, (V, N, UV, C, T, M)) in enumerate(G):
        if id(m) not in near:
            continue
        P = V.astype(float) + pos
        for i in np.unique(M):
            sel = np.flatnonzero(M == i)
            if i >= 0 and mats[i] in WALLS:
                W.append(P[T[sel]][:, ::-1]), WN.append(N[T[sel, 0]].astype(float)), at.append(np.c_[np.full(len(sel), k), sel])
            elif i >= 0 and mats[i] == "bld_plinth":
                plinth.append(P[T[sel]][:, ::-1])
            elif i >= 0 and mats[i].startswith("bld_openings"):
                p = P[T[sel]]
                others.append(p.mean(1)), size.append(np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1) / 2)
            elif i >= 0 and mats[i].startswith("bld_landmark"):
                sacred.append(P[T[sel]].mean(1))
    tiles, todo, stacks, plates = {}, [], [], []
    house = {}
    if W:
        W, WN, at = np.concatenate(W), np.concatenate(WN), np.concatenate(at)
        lab = ca.components(W)
        others, sacred, size = np.concatenate(others), np.concatenate(sacred), np.concatenate(size)
        wtree = cKDTree(W.mean(1))
        plinth = np.concatenate(plinth) if plinth else np.zeros((0, 3, 3))
        pl_of = np.full(len(plinth), -1)
        if len(plinth):
            dist, k = wtree.query(plinth.mean(1))
            pl_of = np.where(dist < 6.0, lab[k], -1)
        order = np.argsort(lab, kind="stable")
        starts = np.flatnonzero(np.r_[True, np.diff(lab[order]) > 0])
        for rows in np.split(order, starts[1:]):
            h = lab[rows[0]]
            t = W[rows]
            hull = shapely.MultiPoint(t.reshape(-1, 3)[:, :2]).convex_hull
            if np.ptp(t[:, :, 2]) < 0.6 and not X.leave(hull):
                plates.append(at[rows])                          # a balcony slab of the survey: a body of its own, with a tone of its own
            if hull.area < 4.0:
                house[h] = "trowel"
                if 0.08 < hull.area < 1.2 and np.ptp(t[:, :, 2]) > 0.5:
                    stacks.append((hull.centroid, t))
                continue
            c = hull.centroid
            key = f"{c.x:.0f}:{c.y:.0f}"
            i = X.op.on(hull)
            n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
            ln = np.linalg.norm(n, axis=1)
            n = n / np.maximum(ln, 1e-9)[:, None]
            up = np.abs(n[:, 2]) < 0.1
            n[(n * WN[rows]).sum(1) < 0] *= -1
            wall = up & (ln > 1e-6)
            q = Quads((round(c.x * 4) / 4, round(c.y * 4) / 4))
            holy = bool(len(sacred) and shapely.contains_xy(hull.buffer(1.0), sacred[:, 0], sacred[:, 1]).any())
            front, new, more = None, [], []
            if wall.any() and not holy:
                stone = np.mean([mats[G[k][1][5][j]] == "bld_stone" for k, j in at[rows]]) > 0.5
                front = blind(X, key, hull, t[wall], n[wall], stone, i, others, size, q)
            if front is not None:
                hand = X.by_hand.intersects(hull)
                new = [] if hand else front.draw()
                rep["blind"].append((front.kind, round(c.x, 1), round(c.y, 1), round(front.zb, 1), round(hull.area), round(front.zt - front.zb, 1), front.use,
                                     len(new), "hand" if hand else ""))
            if X.leave(hull):
                rep["left"] += 1
                house[h] = None
                if new:                                          # the Malcantone keeps its houses, only the blind ones get a front
                    tiles.setdefault((int(c.x // TILE), int(c.y // TILE)), Quads()).merge(q)
                continue
            rep["houses"] += 1
            kinds = X.op.K[i]
            leaves = int((kinds == "louvre").sum()) + 2 * int(X.op.board[i].sum())
            wide = [j for j in i if str(X.op.K[j]).startswith("window")]
            age = "old" if leaves >= 2 else "new" if len(wide) >= 2 else "shed"
            if new and front.kind not in ("farm", "store", "tech", "garage"):
                age = "old" if 0 < front.year < 1946 else "new"
            u = _u(key, "plaster")
            kind = {"old": "old" if u < 0.45 else "trowel", "new": "fine" if u < 0.7 else "trowel",
                    "shed": "old" if u < 0.4 else "trowel"}[age]
            house[h] = kind
            rep[kind] += 1
            sills = [(X.op.P[j] - [0, 0, X.op.S[j, 1] / 2 + 0.07], X.op.N[j], X.op.S[j, 0]) for j in wide]
            sills += [(p - [0, 0, s[1] / 2 + 0.07], m, s[0]) for p, m, s, k in new if k.startswith("window")]
            dirt(t[wall], n[wall], plinth[pl_of == h], sills, q, deep_windows.Holes(*(v[i[X.op.deep[i]]] for v in (X.op.P, X.op.N, X.op.S))))
            if wall.any() and not holy and front is None:
                rep["windows"] += blank_fronts(t[wall], n[wall], hull, others, i, q, key)
                more = house_face.gaps(X, t[wall], n[wall], i, key, lambda *a, q=q: window(q, *a), house_parts.planes, house_parts.at_height, house_parts.without)
                rep["gaps"] += len(more)
            mine = [int(j) for j in i if X.op.own[j] >= 0]
            if mine and not holy:
                redraw(X, q, mine, i, key)
                rep["redrawn"].update(int(X.op.own[j]) for j in mine)
            rep["leaves"] += house_face.leaves(q, X.op, X.leaves, i, key, ATLAS, X.uv["louvre"])
            under = (n[:, 2] < -0.25) & (np.abs(n[:, 2]) < 0.995) & (ln > 1e-6)
            if under.any() and not (kind == "fine" and _u(key, "eaves") < 0.4):
                g = 0.62 + 0.38 * _u(key, "wood")
                tint = tuple(int(255 * g * v) for v in (1.0, 0.97, 0.93)) + (255,)
                house[h] = (kind, tint)
                rep["boards"] += int(under.sum())
                rep["rafters"] += rafters(t[under], tint, q)
            todo.append((h, key, hull, age, t[wall], n[wall], rows, i, q, holy, new + more))
    # one smooth plaster a shape, fine or trowelled, the one most of its houses have: every material is a draw call more
    kinds = [v[0] if isinstance(v, tuple) else v for v in house.values()]
    much, less = ("fine", "trowel") if kinds.count("fine") > kinds.count("trowel") else ("trowel", "fine")
    house = {h: (much,) + v[1:] if isinstance(v, tuple) and v[0] == less else much if v == less else v for h, v in house.items()}
    slabs = slab_roofs(G, near, mats, pos, wtree, lab, house) if len(W) else {}
    if todo:
        roofs = roofs_of(G, near, mats, pos, {x[0]: x[2] for x in todo}, slabs)
        tops = [stack_top(t) for _, t in stacks]
        at_stack = shapely.STRtree([c for c, _ in stacks]) if stacks else None
        for h, key, hull, age, t, n, rows, i, q, church, new in todo:
            c = hull.centroid
            if not church:
                mine = [tops[k] for k in at_stack.query(hull.buffer(0.3), predicate="contains")] if stacks else []
                for k, v in dress_house(h, key, hull, age, t, n, at[rows], i, q, mine, roofs.get(h), G, mats, house[h], new).items():
                    rep["p_" + k] = rep.get("p_" + k, 0) + v
            tiles.setdefault((int(c.x // TILE), int(c.y // TILE)), Quads()).merge(q)
    # the meshes: materials of the near ones by house, colours everywhere
    of_house = {}
    if len(at):
        for (k, j), h in zip(at, lab):
            of_house.setdefault(k, []).append((j, h))
    for k, (m, (V, N, UV, C, T, M)) in enumerate(G):
        P = V.astype(float) + pos
        M0, T0 = M.copy(), T
        for i, x in enumerate(mats):
            if x in SAME and (M0 == i).any():
                keep = X.left_at(P[T[M0 == i]].mean(1)) if X.some_left else False
                M[np.flatnonzero(M0 == i)[~keep if X.some_left else slice(None)]] = nm.number(SURFACES[SAME[x]])
        if k in slabs:
            j = slabs[k][M[slabs[k]] == nm.number(SURFACES["tegole"])]
            M[j] = nm.number(SURFACES["piode"])
            v = np.unique(T[j])
            UV[v] *= UV_M["tegole"] / UV_M["piode"]
            if C is not None:
                C[v, :3] = np.clip(np.round(C[v, :3] * np.divide(MEANS["tegole"], MEANS["piode"])), 0, 255).astype(np.uint8)
            rep["slabs"] += len(j)
        wood = np.zeros(len(V), bool)
        for j, h in of_house.get(k, ()):
            s = house.get(h)
            if s is None or mats[M0[j]] != "bld_plaster":
                continue
            kind, tint = s if isinstance(s, tuple) else (s, None)
            nn = N[T[j, 0]]
            if tint is not None and -0.995 < nn[2] < -0.25:
                M[j] = nm.number(SURFACES["wood"])
                e = np.array([-nn[1], nn[0], 0.0]) / math.hypot(nn[0], nn[1])
                Q = P[T[j]]
                UV[T[j]] = np.c_[Q @ e / 2.0, Q @ np.cross(e, nn) / 2.0]
                C[T[j]] = tint
                wood[T[j]] = True
            else:
                M[j] = nm.number(SURFACES[f"plaster_{kind}"])
        if C is not None:
            pl = np.zeros(len(V), bool)
            for i, x in enumerate(mats):
                if x == "bld_plaster":
                    pl[T[M0 == i]] = True
                elif x == FAR:
                    t = T[M0 == i]
                    pl[t[np.abs(N[t[:, 0], 2]) < 0.35]] = True
            pl &= ~wood
            if X.some_left and pl.any():
                pl[np.flatnonzero(pl)[X.left_at(P[pl])]] = False
            fresh = pl.copy()
            fresh[np.flatnonzero(pl)[X.coloured(P[pl])]] = False
            C[fresh, :3] = np.round(calm(C[fresh, :3] / 255.0) * 255).astype(np.uint8)
            C[pl, :3] = np.round(house_face.lime(C[pl, :3] / 255.0) * 255).astype(np.uint8)
            if FAR in mats:
                t = T[M0 == mats.index(FAR)]
                t = t[np.abs(N[t[:, 0], 2]) < 0.35]
                w = np.zeros(len(V), bool)
                w[t] = True
                w &= pl
                foot = w.copy()
                foot[t[V[t, 2] > V[t, 2].min(1, keepdims=True) + 0.3]] = False
                C[w, :3] = np.round(C[w, :3] * np.where(foot[w], FAR_FOOT, FAR_TOP)[:, None]).astype(np.uint8)
            j = np.concatenate([np.zeros(0, int)] + [a[a[:, 0] == k, 1] for a in plates])
            v = np.unique(T0[j[np.isin(M0[j], [i for i, x in enumerate(mats) if x == "bld_plaster"])]])
            cement(C, v[~X.coloured(P[v])])
        glass = np.array([i >= 0 and mats[i].startswith("bld_openings") for i in M0], bool)
        off = X.op.leaves(P, T) & glass
        if id(m) in near and rep["redrawn"] and glass.any():
            b = X.old.boxes(sorted(rep["redrawn"]))
            j = np.flatnonzero(glass)
            off[j] |= undressed.on_pictures(b, cKDTree(b[0]), P[T[j]])
        if off.any() and not off.all():
            T, M = T[~off], M[~off]
        put_back(m, T, M, C, UV)
    return cdae.encode_raw(d), {k: q.packed() for k, q in tiles.items()}, rep


def cement(C, v):
    """The vertices v of a slab in the grey of cement, a little of their tone left."""
    if len(v):
        grey = C[v, :3].mean(1, keepdims=True)
        C[v, :3] = np.round(grey * np.array([1.0, 0.985, 0.95]) * 0.80 + C[v, :3] * 0.17).astype(np.uint8)


def dress_work(job):
    """A shape of case_auto or of the flower boxes: its plaster calmed, the window atlas on the new material, no windows in garage doors."""
    X, f, pos = CTX, job[0], np.asarray(job[1], float)
    d = cdae.read(f)
    for m in d["meshes"]:
        if m["type"] != 0:
            continue
        V, N, UV, C, T, M = corners(m)
        for i, x in enumerate(d["materials"]):
            if plain(x["name"]) == "mp_auto_plaster" and C is not None and (M == i).any():
                v = np.unique(T[M == i])
                if X.some_left:
                    v = v[~X.left_at(V[v] + pos)]
                w = v
                v = v[~X.coloured(V[v].astype(float) + pos)]
                C[v, :3] = np.round(calm(C[v, :3] / 255.0) * 255).astype(np.uint8)
                C[w, :3] = np.round(house_face.lime(C[w, :3] / 255.0) * 255).astype(np.uint8)
                v = v[X.op.slabs(V[v].astype(float) + pos)]                # balconies of cement, not of a tone their house does not have
                cement(C, v)
        off = X.op.leaves(V.astype(float) + pos, T) | house_face.gone(X.leaves, X.op, V.astype(float) + pos, UV, T, box_of(X.uv["louvre"]))
        if "/extras/" in f.replace(os.sep, "/"):
            off |= X.op.before_doors(V.astype(float) + pos, T)
        if X.old_tree is not None and "/relief/" in f.replace(os.sep, "/"):
            j = np.flatnonzero(np.isin(M, [i for i, x in enumerate(d["materials"]) if plain(x["name"]).startswith("bld_openings")]))
            off[j] |= undressed.on_pictures(X.old_boxes, X.old_tree, V[T[j]].astype(float) + pos)
        if off.any() and not off.all():
            T, M = T[~off], M[~off]
        elif off.all() and len(off):
            T = np.zeros_like(T[:1])                            # (an empty mesh is not a mesh)
            M = M[:1]
        put_back(m, T, M, C, UV)
    for x in d["materials"]:
        x["name"] = {"mp_auto_atlas": ATLAS, "mp_auto_lit": LIT}.get(plain(x["name"]), x["name"])
    return cdae.encode_raw(d)


def gables_work(job):
    """The steep gables that trees made in a shape of houses (steep_roofs.py)."""
    f, pos = job[0], np.asarray(job[1], float)
    d = cdae.read(f)
    on = [i for i, m in enumerate(d["materials"]) if "roof" in plain(m["name"])]
    out = []
    for m in cdae.finest_meshes(d):
        V, _, _, _, T, M = corners(m)
        V = V.astype(float) + pos
        out += [g for g in steep_roofs.find(V, T, np.isin(M, on)) if steep_roofs.wanted(V, T, g)]
    return [(g.c, g.n, g.h, g.e, g.r, g.foot) for g in out]


def press_work(job):
    """A shape with the steep gables of its place pressed down; None if it has none of their triangles."""
    f, pos, gables, whole = job[0], np.asarray(job[1], float), job[2], job[3]
    d, changed = cdae.read(f), False
    for m in d["meshes"]:
        if m["type"] != 0:
            continue
        V, N, UV, C, T, M = corners(m)
        if not len(T):
            continue
        lo, hi = V.min(0) + pos, V.max(0) + pos
        P, n, stay = V.astype(float) + pos, N.astype(float), np.ones(len(T), bool)
        opening = np.array([plain(x["name"]).startswith("bld_openings") for x in d["materials"]] + [False], bool)
        for g in gables:
            if (g.c + 60 < lo[:2]).any() or (g.c - 60 > hi[:2]).any():
                continue
            P, n, s = steep_roofs.press(P, n, T, M, g, opening[M], whole)
            stay &= s
        if stay.all() and np.array_equal(P, V.astype(float) + pos):
            continue
        changed = True
        T, M = (T[stay], M[stay]) if stay.any() else (np.zeros_like(T[:1]), M[:1])      # (an empty mesh is not a mesh)
        m["verts"] = (len(P), 12, (P - pos).astype("<f4").tobytes())
        m["norms"] = (len(n), 12, n.astype("<f4").tobytes())
        put_back(m, T, M, C, UV)
    return cdae.encode_raw(d) if changed else None


def close_work(job):
    """A shape of walls with the slits between them closed (close_walls.py): (new bytes or None, how many, pieces of plinth saved)."""
    f, pos = job
    d = cdae.read(f)
    k = close_walls.close(d, np.asarray(pos, float), corners, plain)
    a, b = plinths.fewer(d, corners, put_back, plain)
    return (cdae.encode_raw(d) if k or a > b else None), k, a - b


def low_roofs(g, level, pick, n):
    """Presses down the steep gables that trees gave to small buildings; their number."""
    every = _rows(f"{g}/items.level.json")
    gables = [steep_roofs.Gable(*a) for part in tilepool.pmap(gables_work, pick(every, BLD), n, label="house_looks, steep roofs") for a in part]
    core = left_alone()
    gables = [x for x in gables if not core.intersects(x.foot)]
    if gables:
        jobs = [(f, p, gables, False) for f, p in pick(every, r"\.cdae$")]
        jobs += [(f, p, gables, True) for k in ("case_auto", "details", "extras", "relief") for f, p in pick(_rows(f"{g}/{k}/items.level.json"), r"\.cdae$")]
        for (f, *_), data in zip(jobs, tilepool.pmap(press_work, jobs, n, label="house_looks, steep roofs")):
            if data is not None:
                _put(f, data)
    return gables


def domes_work(job):
    """The domes in a shape of houses (round_domes.py)."""
    f, pos = job[0], np.asarray(job[1], float)
    d = cdae.read(f)
    on = [i for i, m in enumerate(d["materials"]) if "roof" in plain(m["name"])]
    return [x for m in cdae.finest_meshes(d) for V, _, _, _, T, M in [corners(m)] for x in round_domes.find(V.astype(float) + pos, T, np.isin(M, on))]


def round_work(job):
    """A shape of houses with the domes of its place made round; None if it has none of their triangles."""
    f, pos, domes = job[0], np.asarray(job[1], float), job[2]
    d, changed = cdae.read(f), False
    on = [i for i, m in enumerate(d["materials"]) if "roof" in plain(m["name"])]
    fine = [id(m) for m in cdae.finest_meshes(d)]
    for m in d["meshes"]:
        if m["type"] != 0:
            continue
        V, N, UV, C, T, M = corners(m)
        for x in domes:
            out = np.isin(M, on) & round_domes.inside(V.astype(float) + pos, T, x)
            if not out.any():
                continue
            P, n, uv, t = round_domes.build(x, id(m) in fine)
            t = t[:, ::-1].ravel()                                                  # (stored the other way round)
            tone = np.tile(np.array(round_domes.TONE + (255,), np.uint8)[:C.shape[1]], (len(t), 1)) if C is not None else None
            deep_windows.grow(m, P[t] - pos, n[t], uv[t], tone)
            T = np.concatenate([T[~out], len(V) + np.arange(len(t)).reshape(-1, 3)])
            T, M = deep_windows.lean(m, T, np.r_[M[~out], np.full(len(t) // 3, Names(d).number(round_domes.MATERIAL))])
            V, N, UV, C = corners(m)[:4]
            put_back(m, T, M, C, UV)
            changed = True
    return cdae.encode_raw(d) if changed else None


def round_roofs(g, pick, n):
    """Makes the domes of the level round; their number."""
    jobs = pick(_rows(f"{g}/items.level.json"), BLD)
    core = left_alone()
    domes = [x for part in tilepool.pmap(domes_work, jobs, n, label="house_looks, domes") for x in part if not core.intersects(shapely.Point(x[:2]))]
    if domes:
        for (f, *_), data in zip(jobs, tilepool.pmap(round_work, [(f, p, domes) for f, p in jobs], n, label="house_looks, domes")):
            if data is not None:
                _put(f, data)
    return len(domes)


def clear_glass(level, folder):
    """The glass of case_auto's balconies see-through and shining (michi, 2027-01-01: it was a dark sheet of metal)."""
    f = os.path.join(level, "art/shapes/buildings/case_auto/case_auto.materials.json")
    if not os.path.isfile(f):
        return
    with open(f, encoding="utf-8") as h:
        d = json.load(h)
    for k, m in d.items():
        if plain(k) == "mp_auto_glass":
            Image.new("RGB", (8, 8), (168, 188, 186)).save(os.path.join(folder, "t_looks_glass.color.png"))
            Image.new("L", (8, 8), 80).save(os.path.join(folder, "t_looks_glass_o.data.png"))
            m["Stages"][0].update(metallicFactor=0.0, roughnessFactor=0.05, baseColorMap=f"/levels/{LEVEL_NAME}/{D}/t_looks_glass.color.png",
                                  opacityMap=f"/levels/{LEVEL_NAME}/{D}/t_looks_glass_o.data.png")
            m.update(translucent=True, translucentBlendOp="LerpAlpha", translucentZWrite=False, castShadows=False)
    _put(f, json.dumps(d, indent=1).encode())


# ------------------------------------------------------------------ pictures and materials
def atlas_maps(A):
    """(colour, roughness, normal) of case_auto's window atlas: the same cells, the panes deeper, the wood with its grain."""
    from scipy.ndimage import gaussian_filter
    S = A.S
    im = np.asarray(A.im.convert("RGB"), np.float32) / 255
    rough = np.full((S, S), 0.55, np.float32)
    hgt = np.zeros((S, S), np.float32)
    wood = np.asarray(Image.open(os.path.join(PHOTOS, "t_casa_wood_b.jpg")).convert("L"), np.float32) / 255
    wood = wood / gaussian_filter(wood, 60, mode="wrap")
    out = im.copy()
    for k, (u0, v0, u1, v1) in A.cells.items():
        x0, x1, y0, y1 = round(u0 * S), round(u1 * S), round((1 - v1) * S), round((1 - v0) * S)
        c = im[y0:y1, x0:x1]
        h, w = c.shape[:2]
        L = c.mean(-1)
        if k.startswith("window") or k == "door_glass":
            pane = L < 0.42
            cloth = (L < 0.80) & ~pane if k.startswith("window") else np.zeros_like(pane)
            y, x = np.mgrid[0:h, 0:w] / np.array([h, w])[:, None, None]
            # the room behind: dark, lighter at the sill, and the sky low in the pane's upper part
            room = np.array([0.075, 0.085, 0.095]) + 0.05 * (1 - y)[..., None] * np.array([0.8, 1.0, 1.2])
            room = room + 0.03 * np.clip(1 - np.abs(x - 0.35) * 5, 0, 1)[..., None]
            c = np.where(pane[..., None], room, c)
            fold = 1 + 0.10 * np.sin(x * 60 + 2 * np.sin(y * 3)) * cloth
            c = np.where(cloth[..., None], c * 0.72 * fold[..., None], c)
            rough[y0:y1, x0:x1] = np.where(pane, 0.06, np.where(cloth, 0.12, 0.45))
            hgt[y0:y1, x0:x1] = np.where(pane | cloth, 0, 4.0)
            edge = gaussian_filter((~(pane | cloth)).astype(np.float32), 4)
            c = c * np.where((pane | cloth)[..., None], 1 - 0.55 * np.clip(edge, 0, 1)[..., None], 1)     # the frame's shadow
        elif k in ("louvre", "door", "garage", "door_metal", "roller"):
            g = wood[:h, :w] if k != "louvre" else wood.T[:h, :w]
            if k != "roller" and k != "door_metal":
                c = c * (0.55 + 0.45 * g[..., None])
            hgt[y0:y1, x0:x1] = gaussian_filter(L, 0.7) * 5
            rough[y0:y1, x0:x1] = 0.62 if k in ("louvre", "door", "garage") else 0.42
        out[y0:y1, x0:x1] = c
    new = house_parts.cells(PHOTOS)
    dx = (np.roll(hgt, -1, 1) - np.roll(hgt, 1, 1)) / 2
    dy = (np.roll(hgt, -1, 0) - np.roll(hgt, 1, 0)) / 2
    v = np.stack([-dx * 0.8, dy * 0.8, np.ones_like(hgt)], -1)
    v /= np.linalg.norm(v, axis=-1, keepdims=True)
    v = v * 0.5 + 0.5
    for k, (c, r, nm) in new.items():
        x, y = house_parts.cell_box(k)
        y = S - y - len(c)
        g = 6                                                  # px round a cell, for the small mips
        wide = lambda a: np.pad(a, ((g, g), (g, g)) + ((0, 0),) * (a.ndim - 2), mode="edge")
        for a, b in ((out, c), (rough, r), (v, nm)):
            a[y - g:y + len(c) + g, x - g:x + len(c) + g] = wide(b)
    pic = lambda a: Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8))
    return pic(out), pic(rough), pic(v)


def pictures(folder):
    """Every picture of the step into the folder. -> cells of the window atlas are not changed by it."""
    os.makedirs(folder, exist_ok=True)
    for n in SURFACES:
        for end, new in (("b", "b.color"), ("nm", "nm.normal"), ("r", "r.data")):
            im = Image.open(os.path.join(PHOTOS, f"t_casa_{n}_{end}.jpg"))
            im.convert("L" if end == "r" else "RGB").save(os.path.join(folder, f"t_casa_{n}_{new}.png"))
    g = grime_picture()
    g.convert("RGB").save(os.path.join(folder, "t_casa_grime_b.color.png"))
    g.split()[3].save(os.path.join(folder, "t_casa_grime_o.data.png"))
    col, ro, nm = atlas_maps(pc.textures({"houses": []})[1])
    half = lambda im: im.resize((2048, 2048), Image.LANCZOS)
    col.save(os.path.join(folder, "t_casa_atlas_b.color.png"))
    half(ro).save(os.path.join(folder, "t_casa_atlas_r.data.png"))
    half(nm).save(os.path.join(folder, "t_casa_atlas_nm.normal.png"))
    files, _ = ca.textures()
    files["t_pura_lit.png"].save(os.path.join(folder, "t_casa_atlas_e.color.png"))


def materials():
    L = f"/levels/{LEVEL_NAME}/{D}"
    out = []
    for n, name in SURFACES.items():
        out.append(bng.material(name, color_map=f"{L}/t_casa_{n}_b.color.png", normal_map=f"{L}/t_casa_{n}_nm.normal.png",
                                roughness_map=f"{L}/t_casa_{n}_r.data.png", vert_color=True, double_sided=True,
                                extra={"invertBackFaceNormals": True}))
    for name in (ATLAS, LIT):
        m = bng.material(name, color_map=f"{L}/t_casa_atlas_b.color.png", normal_map=f"{L}/t_casa_atlas_nm.normal.png",
                         roughness_map=f"{L}/t_casa_atlas_r.data.png", vert_color=True, ground_type="METAL",
                         extra={"castShadows": False})
        if name == LIT:
            m["Stages"][0].update(emissiveMap=f"{L}/t_casa_atlas_e.color.png", emissiveFactor=[1, 1, 1], instanceEmissive=True)
        out.append(m)
    g = bng.material(GRIME, color_map=f"{L}/t_casa_grime_b.color.png", roughness=0.95,
                     extra={"translucent": True, "translucentZWrite": False, "translucentBlendOp": "LerpAlpha",
                            "castShadows": False})
    g["Stages"][0]["opacityMap"] = f"{L}/t_casa_grime_o.data.png"
    out.append(g)
    for m in out:                                              # the same in every zone and every run
        m["persistentId"] = "%s-%s-4%s-8%s-%s" % (lambda h: (h[:8], h[8:12], h[13:16], h[17:20], h[20:32]))(
            hashlib.md5(m["name"].encode()).hexdigest())
    return out


# ------------------------------------------------------------------ the step
CTX = None


def walls_work(job):
    """A finished shape of houses: its plinths made thick, the holes for the openings that go back: (new bytes or None, plinths, triangles of holes)."""
    X, f, pos, H = CTX, job[0], np.asarray(job[1], float), job[2]
    d = cdae.read(f)
    b = np.asarray(d["bounds"], float)
    H = H.around(b[:3] + pos - 1, b[3:] + pos + 1)
    k = plinths.thicken(d, pos, corners, put_back, plain, X.ground, X.left_at if X.some_left else lambda P: np.zeros(len(P), bool), H)
    more = deep_windows.cut(d, pos, H, corners, put_back)
    if k or more:
        cdae.split_oversize(d)
    return (cdae.encode_raw(d) if k or more else None), k, more


def made(level):
    """0: a level without this step, 1: with the first version of it (up to 31.12.2026; it can be made again), VERSION: with this one."""
    folder = os.path.join(level, *D.split("/"))
    if not os.path.isdir(folder):
        return 0
    try:
        with open(os.path.join(folder, "version.json"), encoding="utf-8") as f:
            return json.load(f)["house_looks"]
    except FileNotFoundError:
        return 1


def undo_work(f):
    """A shape of version 1 with the names its materials had before the step; None if it has none of them."""
    d, hit = cdae.read(f), False
    for m in d["materials"]:
        old = OLD_NAMES.get(plain(m["name"]))
        if old:
            m["name"], hit = old, True
    return cdae.encode_raw(d) if hit else None


def undo(level, g, n):
    """Takes version 1 off a level: its group and the names of its surfaces. What stays done: the calmer colours and the grey of the balcony
    slabs (Context.done), roofs of stone slabs, windows that stood in garage doors. All of it is what the step would do again."""
    files = sorted({_file(level, o["shapeName"]) for k in ("", "case_auto", "extras", "relief") for o in _rows(os.path.join(g, k, "items.level.json"))
                    if o.get("shapeName", "").endswith(".cdae") and (k or re.search(BLD, o["shapeName"]))})
    for f, data in zip(files, tilepool.pmap(undo_work, files, n, label="house_looks, version 1 off")):
        if data is not None:
            _put(f, data)
    shutil.rmtree(os.path.join(level, *D.split("/")))
    shutil.rmtree(os.path.join(g, GROUP), ignore_errors=True)


def deep_openings(X, shapes, n):
    """The openings of case_auto that can go back into their wall (deep_windows.Holes); X.op.deep: which of X.op."""
    op = X.op
    k = np.flatnonzero([str(v).startswith(deep_windows.KINDS) for v in op.K])
    k = k[op.own[k] < 0]
    k = k[~shapely.contains_xy(X.region, op.P[k, 0], op.P[k, 1])] if len(k) else k
    H = deep_windows.Holes(op.P[k], op.N[k], op.S[k])
    cover, bad = np.zeros(len(k)), np.zeros(len(k), bool)
    for c, b in tilepool.pmap(deep_windows.test_work, [(f, np.asarray(p, float), H, corners) for f, p in shapes], n, label="house_looks, recesses"):
        for i, v in c.items():
            cover[i] += v
        bad[b] = True
    k = k[(cover > deep_windows.COVER) & ~bad]
    op.deep = np.zeros(len(op.P), bool)
    op.deep[k] = True
    op.deep |= op.own >= 0              # most of these get room for theirs (new_windows)
    return deep_windows.Holes(op.P[k], op.N[k], op.S[k])


def new_windows(tiles, shapes, deep, n):
    """Which of the windows of blank_fronts and house_face.gaps have room back in the wall. tiles: {tile: [Quads.packed()]}. -> (every opening that
    gets a hole, {tile: [has room]}, how many have)"""
    new = [(t, w) for t, packs in sorted(tiles.items()) for _, later in packs for w in later]
    if not new:
        return deep, {}, 0
    H = deep_windows.Holes(np.array([c + [0, 0, h / 2] + m * 0.03 for _, (c, m, w, h, *_) in new]), np.array([w[1] for _, w in new]),
                           np.array([w[2:4] for _, w in new], float))
    cover, bad = np.zeros(len(new)), np.zeros(len(new), bool)
    for c, b in tilepool.pmap(deep_windows.test_work, [(f, np.asarray(p, float), H, corners) for f, p in shapes], n, label="house_looks, new windows"):
        for i, v in c.items():
            cover[i] += v
        bad[b] = True
    ok = (cover > deep_windows.COVER) & ~bad
    room = {}
    for (t, _), x in zip(new, ok):
        room.setdefault(t, []).append(bool(x))
    return deep_windows.Holes(np.concatenate([deep.P, H.P[ok]]), np.concatenate([deep.N, H.N[ok]]), np.concatenate([deep.S, H.S[ok]])), room, int(ok.sum())


def tile_work(job):
    """A tile of the group: its shapes {name's end: cdae} and how many triangles they have, None if there is nothing in it.
    Two shapes, so that the streamer of the BeamNG level, which goes by the last distance of a shape, holds the parts only round the car:
    "" the parts and frames, up to DRAW; "_far" the panes, blinds and flat shutters, up to DRAW_FAR, from DRAW on with the plain heads."""
    (tx, ty), packs, room = job
    q = Quads.unpacked(packs)
    for (c, m, w, h, style, k, mark), deep in zip((x for _, later in packs for x in later), room):
        q.mark = mark
        draw_window(q, c, m, w, h, style, k, deep_windows.DEPTH if deep else 0.0)
    if not q.q and not q.b:
        return None
    origin = np.array([(tx + 0.5) * TILE, (ty + 0.5) * TILE, 0.0])
    near, mid = framed(q), framed(q, sides=False)
    mats, panes = sorted(near.materials()), [ATLAS, LIT]
    glass = lambda m: m in (ATLAS, LIT)
    out, n = {}, 0
    for end, mats, levels in (("", mats, [(DRAW_SMALL, near.arrays(origin, mats)), (DRAW, mid.arrays(origin, mats, only=glass, levels=(1,)))]),
                              ("_far", panes, [(DRAW, q.arrays(origin, panes, levels=(3, 4))), (DRAW_FAR, q.arrays(origin, panes, levels=(2, 3)))])):
        levels = [(d, a) for d, a in levels if a is not None]
        if not levels:
            continue
        r = max(LEAST, 0.5 * float(np.linalg.norm(np.ptp(np.concatenate([a["positions"] for _, a in levels]), axis=0)))) * optimize_level.PIX_K
        sizes = [max(2, round(r / d)) for d, _ in levels]
        if len(sizes) == 2 and sizes[0] <= sizes[1]:
            sizes[0] = sizes[1] + 1
        out[end] = cdae.encode_details([(s, a) for s, (_, a) in zip(sizes, levels)], mats, "looks_a", least_radius=LEAST)
        n += len(levels[0][1]["tris"])
    return (out, n) if out else None


def garage_windows(jobs):
    """(middles, directions, sizes) of the windows over a garage door, and of the garage doors, among the openings case_auto did not dress (bld_openings)."""
    P, N, S = [], [], []
    for f, pos in jobs:
        d = cdae.read(f)
        on = [i for i, m in enumerate(d["materials"]) if plain(m["name"]).startswith("bld_openings")]
        for m in cdae.finest_meshes(d) if on else ():
            V, Nm, _, _, T, M = corners(m)
            T = T[np.isin(M, on)]
            pair = np.array([len(set(a) & set(b)) == 2 for a, b in zip(T[:-1], T[1:])], bool)
            Q = V[np.concatenate([T[:-1], T[1:]], 1)[pair]] + np.asarray(pos, float) if pair.any() else np.zeros((0, 6, 3))
            if not len(Q):
                continue
            n = Nm[T[:-1][pair][:, 0]]
            e = np.c_[-n[:, 1], n[:, 0], np.zeros(len(n))]
            P.append((Q.min(1) + Q.max(1)) / 2), N.append(n), S.append(np.c_[np.ptp((Q * e[:, None]).sum(2), axis=1), np.ptp(Q[..., 2], axis=1)])
    out = (np.zeros((0, 3)), np.zeros((0, 3)), np.zeros((0, 2)))
    if not P:
        return out, out
    P, N, S = map(np.concatenate, (P, N, S))
    big = np.flatnonzero((S[:, 0] > 2.2) & (S[:, 1] > 2.0) & (S[:, 1] < 3))
    small = np.flatnonzero((S[:, 0] < 2.6) & (S[:, 1] < 1.9))
    doors = P[big], N[big], S[big]
    if not len(big) or not len(small):
        return out, doors
    go = set()
    for i, near in zip(big, cKDTree(P[small]).query_ball_point(P[big], 1.9)):
        go |= {j for j in small[near] if N[i] @ N[j] > 0.95 and abs((P[j] - P[i]) @ N[i]) < 0.3
               and abs((P[j] - P[i]) @ np.array([-N[i][1], N[i][0], 0])) < (S[i, 0] + S[j, 0]) / 2 - 0.1}
    go = sorted(go)
    return (P[go], N[go], S[go] * (0.5, 1.0)), doors                    # (their module holds the shutters, the size asked for is the glass)


def box_of(uv):
    return (*np.min(uv, 0), *np.max(uv, 0))


def solar_panels(level):
    """busy(p, r): are there solar panels within r m of the point?"""
    P = [np.zeros((0, 2))]
    for o in _rows(os.path.join(level, "main/MissionGroup/buildings/details/items.level.json")):
        f = _file(level, o.get("shapeName", ""))
        if not f.endswith(".cdae") or not os.path.exists(f):
            continue
        d = cdae.read(f)
        on = [i for i, m in enumerate(d["materials"]) if plain(m["name"]).startswith("mp_house_pv")]
        for m in cdae.finest_meshes(d) if on else ():
            V, _, _, _, T, M = corners(m)
            P.append((V[T[np.isin(M, on)]].mean(1) + np.asarray(o["position"], float))[:, :2])
    tree = cKDTree(np.concatenate(P)) if sum(map(len, P)) else None
    return lambda p, r: tree is not None and tree.query(p[:2])[0] < r + 0.8


def left_alone():
    """The area of the places made by hand. (The generated houses of the Malcantone too are made new since michi's word on the picture of
    Magliaso, 2026-12-31: "also all the houses textures".)"""
    return ca.skip_regions() or shapely.Polygon()


def roads(level):
    """The middles of the roads, a point every 5 m at most."""
    P = []
    for o in _rows(os.path.join(level, "main/MissionGroup/AIRoads/items.level.json")):
        a = np.array([p[:2] for p in o.get("nodes", ())], float)
        for p, q in zip(a[:-1], a[1:]):
            m = max(1, int(np.hypot(*(q - p)) / 5))
            P.append(p + (q - p) * np.arange(m)[:, None] / m)
    return cKDTree(np.concatenate(P)) if P else None


class Context:
    def __init__(self, root, level, shapes, again=False, n=1):
        # version 1 calmed the colours already, all but those of the Malcantone, which it left alone
        self.done = shapely.box(-1e6, -1e6, 1e6, 1e6) if again else shapely.Polygon()
        if again and ZONE:
            self.done = self.done.difference(area.malcantone())
        shapely.prepare(self.done)
        A = pc.textures({"houses": []})[1]
        self.uv = {k: A.uv(k) for k in A.cells}
        self.op = Openings(level, A.cells)
        self.op.also_in(*garage_windows(shapes))
        self.old = undressed.Set(self.op, tilepool.pmap(undressed.find, [(f, np.asarray(p, float), corners) for f, p in shapes], n, label="house_looks, flat windows"),
                                 lambda p, r=left_alone(): shapely.contains_xy(r, p[0], p[1]))
        self.op.tree = cKDTree(self.op.P[:, :2]) if len(self.op.P) else None
        self.old_boxes, self.old_tree = None, None
        self.ground = pc.Ground(root, f"levels/{LEVEL_NAME}")
        self.roofed = Roofed(shapes)
        self.panels = solar_panels(level)
        u = self.uv["window_plain"]
        lo, hi = np.min(u, 0), np.max(u, 0)
        self.kit = house_parts.Kit([box_of(self.uv[f"window{i}"]) for i in range(4)], (*(lo + (hi - lo) * (0.12, 0.2)), *(lo + (hi - lo) * (0.4, 0.8))),
                                   ATLAS, LIT, A.S)
        self.leaves = house_face.plan(self.op)
        self.new_uv = {k: house_parts.cell_uv(k, A.S) for k in ("gate", "glazing")}
        self.register = building_register.Register()
        self.roads = roads(level)
        self.by_hand = ca.skip_regions() or shapely.Polygon()
        self.region = core = left_alone()
        shapely.prepare(core)
        self.some_left = not core.is_empty

    def road_at(self, c):
        """The direction from a point to the nearest road, None where there is none within 80 m."""
        if self.roads is None:
            return None
        d, i = self.roads.query(c)
        return (self.roads.data[i] - c) / max(d, 0.1) if d < 80 else None

    def leave(self, hull):
        return self.some_left and self.region.intersects(hull)

    def coloured(self, P):
        """Which points have the colours of this step from an earlier version of it."""
        return shapely.contains_xy(self.done, P[:, 0], P[:, 1])

    def left_at(self, P):
        """Which points are inside what stays as it is."""
        return shapely.contains_xy(self.region, P[:, 0], P[:, 1])


def house_looks_step(root, report=None, only=None):
    """only: a function (x, y) -> bool of the shapes' places (a try on one village)."""
    global CTX
    t0 = time.time()
    level = os.path.join(root, "levels", LEVEL_NAME)
    before = made(level)
    if before >= VERSION:
        print("house_looks: the level has it already, nothing done", flush=True)
        return 0
    if before > 1:
        # versions 2 and 3 took the flat pictures of the windows away and cut the walls open there: made again, the walls keep holes without panes
        raise SystemExit(f"house_looks: the level has version {before} of this step; version {VERSION} needs the level as the last full build left it")
    g = os.path.join(level, "main/MissionGroup/buildings")
    if before:
        undo(level, g, tilepool.level_workers(bng.LevelFiles(root)))
    pick = lambda rows, rx: [(_file(level, o["shapeName"]), o["position"]) for o in rows
                             if o.get("class") == "TSStatic" and re.search(rx, o.get("shapeName", ""))
                             and (only is None or only(*o["position"][:2]))]
    every = _rows(f"{g}/items.level.json")
    n = tilepool.level_workers(bng.LevelFiles(root))
    low, slits, joined = low_roofs(g, level, pick, n), 0, 0
    domes = round_roofs(g, pick, n)
    jobs = pick(every, WALLED)
    for (f, _), (data, k, b) in zip(jobs, tilepool.pmap(close_work, jobs, n, label="house_looks, slits")):
        if data is not None:
            _put(f, data)
        slits += k
        joined += b
    jobs = pick(every, BLD)
    dressed = pick(_rows(f"{g}/case_auto/items.level.json"), r"\.cdae$")
    boxes = [j for k in ("extras", "relief") for j in pick(_rows(f"{g}/{k}/items.level.json"), r"\.cdae$")]
    CTX = Context(root, level, pick(every, BLD), bool(before), n)
    print("house_looks: %d openings, %d windows in garage doors, %d balconies, %.0f s" % (len(CTX.op.P), len(CTX.op.boxes[0]), len(CTX.op.bal), time.time() - t0), flush=True)
    deep = deep_openings(CTX, jobs, n)
    CTX.leaves = {j: v for j, v in CTX.leaves.items() if not CTX.left_at(CTX.op.P[j][None])[0]}
    rep, tiles, blinds = {"steep_roofs": len(low), "domes": domes, "slits": slits, "plinths_joined": joined, "set_back": len(deep.P)}, {}, []
    drawn = set()
    for (f, _), (data, new, r) in zip(jobs, tilepool.pmap(shape_work, jobs, n, label="house_looks, shapes")):
        _put(f, data)
        blinds += r.pop("blind")
        drawn |= r.pop("redrawn")
        for k, v in r.items():
            rep[k] = rep.get(k, 0) + v
        for k, q in new.items():
            tiles.setdefault(k, []).append(q)
    rep["redrawn"] = len(drawn)
    if drawn:
        CTX.old_boxes = CTX.old.boxes(sorted(drawn))
        CTX.old_tree = cKDTree(CTX.old_boxes[0])
    deep, room, rep["new_set_back"] = new_windows(tiles, jobs, deep, n)
    rep["plinths"], rep["hole_triangles"] = 0, 0
    for (f, _), (data, k, more) in zip(jobs, tilepool.pmap(walls_work, [(f, p, deep) for f, p in jobs], n, label="house_looks, walls")):
        if data is not None:
            _put(f, data)
        rep["plinths"] += k
        rep["hole_triangles"] += more
    for (f, _), data in zip(dressed, tilepool.pmap(deep_windows.push_work, [(f, p, deep, corners) for f, p in dressed], n, label="house_looks, set back")):
        if data is not None:
            _put(f, data)
    dressed += boxes
    for (f, _), data in zip(dressed, tilepool.pmap(dress_work, dressed, n, label="house_looks, case_auto")):
        _put(f, data)
    enc = lambda x: ("\n".join(json.dumps(o, separators=(",", ":")) for o in x) + "\n").encode()
    small = relief_tiles.retile(level, LEVEL_NAME, _rows, _file, corners, plain, _put) if only is None else None
    if small:
        _put(os.path.join(g, "relief/items.level.json"), enc(small[0]))
        rep["relief"] = small[1]
    objs, ntri = [], 0
    folder = os.path.join(level, *D.split("/"))
    os.makedirs(folder, exist_ok=True)
    jobs2 = [(t, packs, room.get(t, ())) for t, packs in sorted(tiles.items())]
    for ((tx, ty), *_), made_of in zip(jobs2, tilepool.pmap(tile_work, jobs2, n, label="house_looks, tiles")):
        if made_of is None:
            continue
        name = f"looks_{tx:+03d}_{ty:+03d}"
        for end, data in made_of[0].items():
            _put(os.path.join(folder, name + end + ".cdae"), data)
            o = bng.tsstatic(f"/levels/{LEVEL_NAME}/{D}/{name}{end}.cdae", np.array([(tx + 0.5) * TILE, (ty + 0.5) * TILE, 0.0]), collision=False)
            o["__parent"] = GROUP
            objs.append(o)
        ntri += made_of[1]
    pictures(folder)
    clear_glass(level, folder)
    _put(os.path.join(folder, "version.json"), json.dumps({"house_looks": VERSION}).encode())
    bng.write_materials(os.path.join(folder, GROUP + ".materials.json"), materials())
    items = os.path.join(g, "items.level.json")
    rows = [o for o in _rows(items) if o.get("name") != GROUP]
    rows.append({"name": GROUP, "class": "SimGroup", "persistentId": bng.pid(), "__parent": "buildings"})
    _put(items, enc(rows))
    _put(os.path.join(g, GROUP, "items.level.json"), enc(objs))
    by = {}
    for b in blinds:
        k = "by hand" if b[8] else b[0] if b[7] or b[0][0] == "-" else "nothing fits"
        by[k] = by.get(k, 0) + 1
    rep["blind_fronts"] = dict(sorted(by.items()))
    rep.update(shapes=len(jobs), tiles=len(jobs2), triangles=ntri, seconds=round(time.time() - t0))
    print("house_looks:", rep, flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        with open(report, "w") as f:
            json.dump({**rep, "blind": blinds}, f, indent=1)
    return 0


def _put(path, data):
    """A new file in the place of the old one: the level may be a hard-linked copy."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "wb") as f:
        f.write(data)
    os.replace(path + ".tmp", path)


if __name__ == "__main__":
    import sys
    box = None
    if len(sys.argv) > 2:
        x0, y0, x1, y1 = map(float, sys.argv[2].split(","))
        box = lambda x, y: x0 <= x <= x1 and y0 <= y <= y1
    sys.exit(house_looks_step(sys.argv[1], only=box))
