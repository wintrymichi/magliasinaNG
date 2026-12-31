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
- the window atlas of case_auto with a roughness and a normal map: the panes reflect, frames and shutters do not.

What it leaves alone: the houses made by hand (case_auto.skip_regions: luoghi_ticino.json, edifici_veri.json, stations; they are
in groups of their own anyway), everything inside the Malcantone level (area.malcantone()), and the houses of citta.py (their own
group, walls and tones). Walls, roofs, collision shapes and the numbers of triangles of the building shapes stay as they are.

New pieces: MissionGroup/buildings/house_looks, a shape per TILE m, drawn up to DRAW m, no collision. The second uv of
every vertex is the mark of its house: the house's plan centre in metres from the shape's origin (east, north), the same
for all its pieces, so a game that breaks one house can hide them.

A finish step for the Ticino zones, after compile_shapes and citta: it reads and writes .cdae only, so it runs on a finished zone
too (zone_patch.yml). Not idempotent: it refuses a level that has its group.
    python build_level.py --finish house_looks
"""
import hashlib, json, math, os, re, struct, time
import numpy as np
import shapely
from PIL import Image
from scipy.spatial import cKDTree
import area
import bng
import case_auto as ca
import cdae
import optimize_level
import pura_cantonale as pc
import tilepool
from config import LEVEL_NAME, PROJECT, ZONE
from house_photos import MEANS, UV_M
from level_shapes import plain

GROUP = "house_looks"
D = "art/shapes/buildings/house_looks"
PHOTOS = os.path.join(PROJECT, "dati", "case_foto")
TILE, DRAW, DRAW_FAR = 128.0, 130.0, 600.0     # m; rafters, dirt and window frames up to DRAW, panes and shutters up to DRAW_FAR
SURFACES = {"plaster_fine": "bld_plaster_fine", "plaster_trowel": "bld_plaster_trowel", "plaster_old": "bld_plaster_old",
            "stone": "bld_stone_dry", "piode": "bld_roof_piode_f", "coppi": "bld_roof_coppi_f", "tegole": "bld_roof_tegole_f",
            "wood": "bld_wood_boards"}
SAME = {"bld_stone": "stone", "bld_roof_piode": "piode", "bld_roof_coppi": "coppi", "bld_roof_tegole": "tegole"}
WALLS = ("bld_plaster", "bld_stone")
GRIME, ATLAS, LIT = "bld_house_grime", "bld_house_atlas", "bld_house_lit"
TRIM = "trim"       # frames and sills until they are written: near level only, on the atlas (framed)
FAR = "mp_far_blur"
BLD = r"/buildings/bld_[^/]*(?<!_col)\.cdae$"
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
        P, N, K, S, Cc = [], [], [], [], []
        for o in rows:
            f = _file(level, o.get("shapeName", ""))
            if not f.endswith(".cdae") or not os.path.exists(f):
                continue
            d = cdae.read(f)
            mats = [plain(m["name"]) for m in d["materials"]]
            pos = np.asarray(o["position"], float)
            for m in cdae.finest_meshes(d):
                V, Nm, UV, C, T, M = corners(m)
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
        self.tree = cKDTree(self.P[:, :2]) if len(self.P) else None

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
        self.q, self.mark = {}, mark

    def add(self, mat, P, uv, c=(255, 255, 255, 255)):
        self.q.setdefault(mat, []).append((np.asarray(P, float), np.asarray(uv, float), c, self.mark))

    def merge(self, other):
        for k, v in other.q.items():
            self.q.setdefault(k, []).extend(v)

    def arrays(self, origin, mats, only=None):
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
        if not P:
            return None
        k = len(P)
        T = (np.arange(k)[:, None, None] * 4 + np.array([[0, 1, 2], [0, 2, 3]])[None]).reshape(-1, 3)
        return dict(positions=np.concatenate(P), tris=T, tri_materials=np.repeat(TM, 2), uvs=np.concatenate(U),
                    uvs2=np.concatenate(H), normals=np.concatenate(N), colors=np.concatenate(C).astype(np.uint8))


def framed(q):
    """The same quads, the frames and sills (TRIM) on a white spot of the window atlas: a material less in every tile."""
    out = Quads()
    out.q = {m: list(v) for m, v in q.q.items() if m != TRIM}
    white = np.array([(0.004, 0.004), (0.008, 0.004), (0.008, 0.008), (0.004, 0.008)])
    if TRIM in q.q:
        out.q.setdefault(ATLAS, []).extend((P, white, c, mark) for P, _, c, mark in q.q[TRIM])
    return out


def rafters(tris, tint, out):
    """Rafters under the sloped undersides (k, 3, 3) of a roof, down the slope every RAFTER_STEP m."""
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]
    n[n[:, 2] > 0] *= -1
    key = np.c_[np.round(n * 25), np.round((n * tris[:, 0]).sum(1) / 0.06)].astype(int)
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


def dirt(tris, nrm, foot, sills, out):
    """The strips of one house. tris: its walls (k, 3, 3), nrm their outward normals; foot: the plinth's triangles; sills: (middle
    of the lower edge, outward direction, width) of its windows."""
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
        out.add(GRIME, (p - h + o, q - h + o, q + o, p + o), [(u, EAVE_V[0] + 0.004), (u + ln / 4, EAVE_V[0] + 0.004),
                                                              (u + ln / 4, EAVE_V[1] - 0.004), (u, EAVE_V[1] - 0.004)])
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
        out.add(GRIME, (p - d + o, q - d + o, q + h + o, p + h + o), [(u, FOOT_V[0] + 0.004), (u + L / 4, FOOT_V[0] + 0.004),
                                                                     (u + L / 4, FOOT_V[1] - 0.004), (u, FOOT_V[1] - 0.004)])
    for c, n, w in sills:
        k = _u(f"{c[0]:.1f}:{c[1]:.1f}:{c[2]:.1f}", "sill")
        if k > 0.7:
            continue
        i = int(k / 0.7 * SILLS)
        e = np.array([-n[1], n[0], 0.0]) * (w / 2 + 0.10)
        z = np.array([0, 0, SILL_DIRT])
        c = c + n * OUT
        out.add(GRIME, (c - e - z, c + e - z, c + e, c - e), [((i + 0.01) / SILLS, 0.004), ((i + 0.99) / SILLS, 0.004),
                                                             ((i + 0.99) / SILLS, 0.496), ((i + 0.01) / SILLS, 0.496)])


class Roofed:
    """What is under a roof, on a grid of 1 m of the zone: a wall with a roof in front of it faces a neighbour."""

    def __init__(self, jobs):
        from PIL import ImageDraw
        b = area.zone_box().bounds if ZONE else (-5e3, -5e3, 5e3, 5e3)
        self.o = np.floor(b[:2])
        im = Image.new("L", (int(b[2] - b[0]) + 2, int(b[3] - b[1]) + 2))
        d = ImageDraw.Draw(im)
        for f, pos in jobs:
            s = cdae.read(f)
            for m in cdae.finest_meshes(s):
                V, _, _, _, T, M = corners(m)
                on = np.array([k >= 0 and s["materials"][k]["name"].startswith("bld_roof_") for k in M], bool)
                for t in (V[T[on]][..., :2] + np.asarray(pos[:2]) - self.o).round(1).reshape(-1, 6).tolist():
                    d.polygon(t, fill=1)
        self.a = np.asarray(im)

    def share(self, P):
        i = np.round(P - self.o).astype(int)
        ok = (i >= 0).all(1) & (i[:, 0] < self.a.shape[1]) & (i[:, 1] < self.a.shape[0])
        return float(self.a[i[ok, 1], i[ok, 0]].mean()) if ok.any() else 0.0


def window(q, c, n, w, h, style, k):
    """A window on a wall as case_auto builds it. c: the middle of its lower edge on the wall; style: shutter colour or None (a
    roller blind), frame, sill."""
    X = CTX
    e = np.array([-n[1], n[0], 0.0])
    z = np.array([0, 0, 1.0])
    white = (255, 255, 255, 255)

    def box(mat, u0, u1, z0, z1, d0, d1, col, uv=None):
        p = lambda u, zz, d: c + e * u + z * zz + n * d
        f = [(p(u0, z0, d1), p(u1, z0, d1), p(u1, z1, d1), p(u0, z1, d1)), (p(u1, z0, d1), p(u1, z0, d0), p(u1, z1, d0), p(u1, z1, d1)),
             (p(u0, z0, d0), p(u0, z0, d1), p(u0, z1, d1), p(u0, z1, d0)), (p(u0, z1, d1), p(u1, z1, d1), p(u1, z1, d0), p(u0, z1, d0)),
             (p(u0, z0, d0), p(u1, z0, d0), p(u1, z0, d1), p(u0, z0, d1))]
        for i, g in enumerate(f):
            if uv is None:
                q.add(mat, g, [(0, 0), (1, 0), (1, 1), (0, 1)], tuple(col) + (255,))
            elif i < 3:                                        # a leaf: its edges take a line of the picture
                q.add(mat, g, uv if i == 0 else [uv[0], uv[0], uv[3], uv[3]], tuple(col) + (255,))
    g = lambda u, zz, d: c + e * u + z * zz + n * d
    uvs = X.uv
    lit = _u(k, "lit") < 0.25
    q.add(LIT if lit else ATLAS, (g(-w / 2, 0, OUT), g(w / 2, 0, OUT), g(w / 2, h, OUT), g(-w / 2, h, OUT)),
          uvs["window%d" % int(_u(k, "pane") * 4)], white)
    r = 0.07
    for u0, u1, z0, z1 in ((-w / 2 - r, -w / 2, -r, h + r), (w / 2, w / 2 + r, -r, h + r), (-w / 2, w / 2, h, h + r)):
        box(TRIM, u0, u1, z0, z1, 0, 0.05, style["frame"])
    box(TRIM, -w / 2 - 0.08, w / 2 + 0.08, -0.07, -0.01, 0, 0.12, style["sill"])
    if style["sh"] is not None:
        if _u(k, "state") < 0.2:
            leaves = ((-w / 2, 0.0, 0.06), (0.0, w / 2, 0.06))
        else:
            leaves = ((-w - r, -w / 2 - r, 0.03), (w / 2 + r, w + r, 0.03))
        for u0, u1, d in leaves:
            box(ATLAS, u0, u1, -0.02, h + 0.02, d, d + 0.03, style["sh"], uvs["louvre"])
    elif style["blind"] is not None:
        dn = h * (0.15, 0.35, 0.6, 0.0)[int(_u(k, "down") * 4)]
        if dn:
            q.add(ATLAS, (g(-w / 2, h - dn, 0.025), g(w / 2, h - dn, 0.025), g(w / 2, h, 0.025), g(-w / 2, h, 0.025)), uvs["roller"],
                  tuple(style["blind"]) + (255,))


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
    off = np.round((n * t[:, 0]).sum(1) / 0.35).astype(int)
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


def shape_work(job):
    """(new bytes of a building shape, {tile: Quads}, counts)."""
    X, f, pos = CTX, job[0], np.asarray(job[1], float)
    d = cdae.read(f)
    rep = dict(houses=0, left=0, rafters=0, boards=0, old=0, trowel=0, fine=0, windows=0, slabs=0)
    nm = Names(d)
    mats = [plain(x) for x in nm.names]
    near = {id(m) for m in cdae.finest_meshes(d)}
    G = [(m, corners(m)) for m in d["meshes"] if m["type"] == 0]
    # the houses, from the nearest meshes together
    W, WN, at = [], [], []
    plinth, others, sacred = [], [np.zeros((0, 3))], [np.zeros((0, 3))]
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
                others.append(P[T[sel]].mean(1))
            elif i >= 0 and mats[i].startswith("bld_landmark"):
                sacred.append(P[T[sel]].mean(1))
    tiles = {}
    house = {}
    if W:
        W, WN, at = np.concatenate(W), np.concatenate(WN), np.concatenate(at)
        lab = ca.components(W)
        others, sacred = np.concatenate(others), np.concatenate(sacred)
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
            if hull.area < 4.0:
                house[h] = "trowel"
                continue
            c = hull.centroid
            if X.leave(hull):
                rep["left"] += 1
                house[h] = None
                continue
            rep["houses"] += 1
            key = f"{c.x:.0f}:{c.y:.0f}"
            i = X.op.on(hull)
            kinds = X.op.K[i]
            leaves = int((kinds == "louvre").sum())
            wide = [j for j in i if str(X.op.K[j]).startswith("window")]
            age = "old" if leaves >= 2 else "new" if len(wide) >= 2 else "shed"
            u = _u(key, "plaster")
            kind = {"old": "old" if u < 0.45 else "trowel", "new": "fine" if u < 0.7 else "trowel",
                    "shed": "old" if u < 0.4 else "trowel"}[age]
            house[h] = kind
            rep[kind] += 1
            q = Quads((round(c.x * 4) / 4, round(c.y * 4) / 4))
            n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
            ln = np.linalg.norm(n, axis=1)
            n = n / np.maximum(ln, 1e-9)[:, None]
            up = np.abs(n[:, 2]) < 0.1
            n[(n * WN[rows]).sum(1) < 0] *= -1
            sills = [(X.op.P[j] - [0, 0, X.op.S[j, 1] / 2 + 0.07], X.op.N[j], X.op.S[j, 0]) for j in wide]
            dirt(t[up & (ln > 1e-6)], n[up & (ln > 1e-6)], plinth[pl_of == h], sills, q)
            wall = up & (ln > 1e-6)
            if wall.any() and not (len(sacred) and shapely.contains_xy(hull.buffer(1.0), sacred[:, 0], sacred[:, 1]).any()):
                rep["windows"] += blank_fronts(t[wall], n[wall], hull, others, i, q, key)
            under = (n[:, 2] < -0.25) & (np.abs(n[:, 2]) < 0.995) & (ln > 1e-6)
            if under.any() and not (kind == "fine" and _u(key, "eaves") < 0.4):
                g = 0.62 + 0.38 * _u(key, "wood")
                tint = tuple(int(255 * g * v) for v in (1.0, 0.97, 0.93)) + (255,)
                house[h] = (kind, tint)
                rep["boards"] += int(under.sum())
                rep["rafters"] += rafters(t[under], tint, q)
            tiles.setdefault((int(c.x // TILE), int(c.y // TILE)), Quads()).merge(q)
    # one smooth plaster a shape, fine or trowelled, the one most of its houses have: every material is a draw call more
    kinds = [v[0] if isinstance(v, tuple) else v for v in house.values()]
    much, less = ("fine", "trowel") if kinds.count("fine") > kinds.count("trowel") else ("trowel", "fine")
    house = {h: (much,) + v[1:] if isinstance(v, tuple) and v[0] == less else much if v == less else v for h, v in house.items()}
    slabs = slab_roofs(G, near, mats, pos, wtree, lab, house) if len(W) else {}
    # the meshes: materials of the near ones by house, colours everywhere
    of_house = {}
    if len(at):
        for (k, j), h in zip(at, lab):
            of_house.setdefault(k, []).append((j, h))
    for k, (m, (V, N, UV, C, T, M)) in enumerate(G):
        P = V.astype(float) + pos
        M0 = M.copy()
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
            C[pl, :3] = np.round(calm(C[pl, :3] / 255.0) * 255).astype(np.uint8)
        put_back(m, T, M, C, UV)
    return cdae.encode_raw(d), tiles, rep


def dress_work(job):
    """A shape of case_auto: its plaster calmed, the window atlas on the new material."""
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
                C[v, :3] = np.round(calm(C[v, :3] / 255.0) * 255).astype(np.uint8)
        put_back(m, T, M, C, UV)
    for x in d["materials"]:
        x["name"] = {"mp_auto_atlas": ATLAS, "mp_auto_lit": LIT}.get(plain(x["name"]), x["name"])
    return cdae.encode_raw(d)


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
    dx = (np.roll(hgt, -1, 1) - np.roll(hgt, 1, 1)) / 2
    dy = (np.roll(hgt, -1, 0) - np.roll(hgt, 1, 0)) / 2
    v = np.stack([-dx * 0.8, dy * 0.8, np.ones_like(hgt)], -1)
    v /= np.linalg.norm(v, axis=-1, keepdims=True)
    pic = lambda a: Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8))
    return pic(out), pic(rough), pic(v * 0.5 + 0.5)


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
                         roughness_map=f"{L}/t_casa_atlas_r.data.png", vert_color=True, ground_type="METAL")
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


class Context:
    def __init__(self, root, level, shapes):
        A = pc.textures({"houses": []})[1]
        self.uv = {k: A.uv(k) for k in A.cells}
        self.op = Openings(level, A.cells)
        self.ground = pc.Ground(root, f"levels/{LEVEL_NAME}")
        self.roofed = Roofed(shapes)
        parts = [ca.skip_regions()]
        if ZONE:
            parts.append(area.malcantone())
        core = shapely.union_all([p for p in parts if p is not None])
        self.region = core
        shapely.prepare(core)
        self.some_left = not core.is_empty

    def leave(self, hull):
        return self.some_left and self.region.intersects(hull)

    def left_at(self, P):
        """Which points are inside what stays as it is."""
        return shapely.contains_xy(self.region, P[:, 0], P[:, 1])


def house_looks_step(root, report=None, only=None):
    """only: a function (x, y) -> bool of the shapes' places (a try on one village)."""
    global CTX
    t0 = time.time()
    level = os.path.join(root, "levels", LEVEL_NAME)
    if os.path.isdir(os.path.join(level, *D.split("/"))):
        print("house_looks: the level has it already, nothing done", flush=True)
        return 0
    g = os.path.join(level, "main/MissionGroup/buildings")
    pick = lambda rows, rx: [(_file(level, o["shapeName"]), o["position"]) for o in rows
                             if o.get("class") == "TSStatic" and re.search(rx, o.get("shapeName", ""))
                             and (only is None or only(*o["position"][:2]))]
    every = _rows(f"{g}/items.level.json")
    jobs = pick(every, BLD)
    dressed = pick(_rows(f"{g}/case_auto/items.level.json"), r"\.cdae$")
    CTX = Context(root, level, pick(every, BLD))
    print("house_looks: %d openings, %.0f s" % (len(CTX.op.P), time.time() - t0), flush=True)
    n = tilepool.level_workers(bng.LevelFiles(root))
    rep, tiles = {}, {}
    for (f, _), (data, new, r) in zip(jobs, tilepool.pmap(shape_work, jobs, n, label="house_looks, shapes")):
        _put(f, data)
        for k, v in r.items():
            rep[k] = rep.get(k, 0) + v
        for k, q in new.items():
            tiles.setdefault(k, Quads()).merge(q)
    for (f, _), data in zip(dressed, tilepool.pmap(dress_work, dressed, n, label="house_looks, case_auto")):
        _put(f, data)
    objs, ntri = [], 0
    folder = os.path.join(level, *D.split("/"))
    os.makedirs(folder, exist_ok=True)
    for (tx, ty), q in sorted(tiles.items()):
        if not q.q:
            continue
        near = framed(q)
        mats = sorted(near.q)
        origin = np.array([(tx + 0.5) * TILE, (ty + 0.5) * TILE, 0.0])
        a = near.arrays(origin, mats)
        if a is None:
            continue
        r = 0.5 * float(np.linalg.norm(np.ptp(a["positions"], axis=0))) * optimize_level.PIX_K
        lods = [(max(3, round(r / DRAW)), a)]
        far = q.arrays(origin, mats, only=lambda m: m in (ATLAS, LIT))
        if far is not None:
            lods.append((max(2, round(r / DRAW_FAR)), far))
        name = f"looks_{tx:+03d}_{ty:+03d}"
        _put(os.path.join(folder, name + ".cdae"), cdae.encode_details(lods, mats, "looks_a"))
        o = bng.tsstatic(f"/levels/{LEVEL_NAME}/{D}/{name}.cdae", origin, collision=False)
        o["__parent"] = GROUP
        objs.append(o)
        ntri += len(a["tris"])
    pictures(folder)
    bng.write_materials(os.path.join(folder, GROUP + ".materials.json"), materials())
    items = os.path.join(g, "items.level.json")
    rows = [o for o in _rows(items) if o.get("name") != GROUP]
    rows.append({"name": GROUP, "class": "SimGroup", "persistentId": bng.pid(), "__parent": "buildings"})
    enc = lambda x: ("\n".join(json.dumps(o, separators=(",", ":")) for o in x) + "\n").encode()
    _put(items, enc(rows))
    _put(os.path.join(g, GROUP, "items.level.json"), enc(objs))
    rep.update(shapes=len(jobs), tiles=len(objs), triangles=ntri, seconds=round(time.time() - t0))
    print("house_looks:", rep, flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        with open(report, "w") as f:
            json.dump(rep, f, indent=1)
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
