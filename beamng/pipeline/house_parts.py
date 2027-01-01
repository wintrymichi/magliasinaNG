"""The parts of the generated houses modelled in Blender, and the rules that put them on (part of the step house_looks, 2026-12-31, michi:
"usa Blender per le case, fai delle case un po' più carine, quelle generate proceduralmente, quelle modellate manualmente no").

The kit is dati/case_pezzi/parts.npz, made by beamng/blender/house_parts.py (Blender is not needed here): quads with a class and a baked
occlusion. All of it is drawn with the window atlas of house_looks, which gets a cell per class (cells()), so the parts cost no draw call of
their own; the tone of the house, its roof and its woodwork go into the vertex colours.

A house gets its type from what the build knows of it (house_type): rustico (walls of rubble), village (shutters), palazzo (shutters, tall and
wide), villa and block (modern windows), shed. By type:
- chimney heads on the stacks the build put up: slabs, canal tiles, pots, a steel cowl, cement louvres;
- dormers and roof windows on slopes long enough, clear of stacks and solar panels;
- a canopy over the doors, a lantern and a letterbox beside them;
- stone brackets (wooden on a rustico) under the balconies of old houses, sun awnings over those of blocks and villas;
- grilles before ground floor windows, stone hoods, string courses and a moulding under the eaves of a palazzo, corner stones of a
  rustico, a frame round garage doors, the unit of an air conditioner on some recent houses.
Three levels: the small parts (SMALL) up to house_looks.DRAW_SMALL, the others up to DRAW, plain heads, stacks and dormers up to DRAW_FAR.
No collision and no shadow: Lugano has no room for more (53 fps in the worst 1 % on a RTX 4070 before the parts, 2026-12-31).
"""
import hashlib, math, os
import numpy as np
import shapely
import house_face
from config import PROJECT
from house_photos import MEANS

FILE = os.path.join(PROJECT, "dati", "case_pezzi", "parts.npz")
SMALL = ("pot", "bin", "bench", "grille", "lamp", "letterbox", "corbel", "corbel_wood", "hood", "band", "garage_frame", "canopy_stone", "condenser", "cornice", "skylight",
         "quoin0", "quoin1", "quoin2", "quoin3")
CELL = 1000                     # px of a cell in the atlas of 4096
# class of the kit -> (cell, metres across it)
AREA = {"stone": ("granite", 2.0), "plaster": ("lime", 2.44), "wall": ("lime", 2.44), "wood": ("planks", 1.95), "piode": ("slabs", 2.93),
        "clay": ("lime", 2.44), "cloth": ("cloth", 2.0), "tegole": ("tiles", 3.9), "coppi": ("canal", 3.9), "leaf": ("leaves", 1.4)}
CELLS = ("granite", "lime", "planks", "slabs", "tiles", "canal", "cloth", "gate", "glazing", "leaves")          # nine of CELL px, then those of SMALL_CELL in a fourth column
SMALL_CELL = 960
GRANITE, IRON, CLAY = (158, 156, 150), (52, 52, 54), (176, 104, 74)
SHUT = (232, 230, 224)
AWNINGS = ((206, 118, 52), (196, 160, 92), (92, 122, 88), (150, 60, 52), (212, 200, 172), (96, 112, 138))


def _u(key, salt=""):
    return int.from_bytes(hashlib.md5(f"{salt}:{key}".encode()).digest()[:4], "little") / 2 ** 32


def cell_box(name):
    """(x0, y0) px from the lower left corner of the atlas: free of case_auto's cells (over 3232) and of the white spot in the corner."""
    i = CELLS.index(name)
    if i > 8:
        return 64 + 3 * (CELL + 16), 64 + (i - 9) * (SMALL_CELL + 16)
    return 64 + i % 3 * (CELL + 16), 64 + i // 3 * (CELL + 16)


def cell_size(name):
    return CELL if CELLS.index(name) < 9 else SMALL_CELL


def cell_uv(name, size=4096):
    """Corners of a whole cell, from the lower left one, as the atlas of case_auto gives its own."""
    x, y = cell_box(name)
    a, b, c, d = (x + 2) / size, (y + 2) / size, (x + cell_size(name) - 2) / size, (y + cell_size(name) - 2) / size
    return np.array([(a, b), (c, b), (c, d), (a, d)])


def cells(photos):
    """{cell: (colour, roughness, height or normal (h, w, 3))} of the new cells, CELL px square."""
    from PIL import Image
    out = {}
    pic = lambda n, end, mode, s: np.asarray(Image.open(os.path.join(photos, f"t_casa_{n}_{end}.jpg")).convert(mode).resize((s, s), Image.LANCZOS),
                                             np.float32)[:CELL, :CELL] / 255
    for c, n, s in (("lime", "plaster_trowel", 2048), ("planks", "wood", 1024), ("slabs", "piode", 1024), ("tiles", "tegole", 1024),
                    ("canal", "coppi", 1024)):
        out[c] = pic(n, "b", "RGB", s), pic(n, "r", "L", s), pic(n, "nm", "RGB", s)
    from scipy.ndimage import gaussian_filter
    rng = np.random.default_rng(31)
    grain = sum(w * (lambda a: a / a.std())(gaussian_filter(rng.standard_normal((CELL, CELL)).astype(np.float32), s, mode="wrap"))
                for w, s in ((0.045, 0.8), (0.035, 2.2), (0.03, 9), (0.03, 60)))
    g = np.clip(0.72 + grain, 0.3, 1)[..., None] * np.array([1.0, 0.99, 0.965], np.float32)
    flat = np.full((CELL, CELL, 3), (0.5, 0.5, 1.0), np.float32)
    nm = flat.copy()
    nm[..., 0] -= (np.roll(grain, -1, 1) - np.roll(grain, 1, 1)) * 0.8
    nm[..., 1] += (np.roll(grain, -1, 0) - np.roll(grain, 1, 0)) * 0.8
    out["granite"] = g, np.full((CELL, CELL), 0.8, np.float32), nm
    x = np.arange(CELL) / CELL * 2.0                              # m: stripes of 16 cm, a thin one beside
    st = np.where(x % 0.32 < 0.16, 1.0, 0.62) * np.where(np.abs(x % 0.32 - 0.20) < 0.012, 1.5, 1)
    weave = 1 + 0.03 * np.sin(np.arange(CELL) * 2.1)
    out["cloth"] = np.clip(st[None, :, None] * weave[:, None, None], 0, 1).astype(np.float32) * np.ones(3, np.float32), \
        np.full((CELL, CELL), 0.9, np.float32), flat
    out["gate"], out["glazing"], out["leaves"] = gate_cell(), glazing_cell(), house_face.leaf_cell(SMALL_CELL)
    return out


def _bumps(h, k):
    nm = np.full((*h.shape, 3), (0.5, 0.5, 1.0), np.float32)
    nm[..., 0] -= (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * k
    nm[..., 1] += (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * k
    return np.clip(nm, 0, 1)


def gate_cell():
    """The sectional gate of a workshop, tinted by its colour: seven panels of ribbed sheet, the fourth from the ground of glass."""
    from scipy.ndimage import gaussian_filter
    y, x = np.mgrid[0:CELL, 0:CELL].astype(np.float32) / CELL
    row, v = np.divmod((1 - y) * 7, 1)
    c = np.full((CELL, CELL), 0.86, np.float32)
    rib = np.where(np.abs((v * 4) % 1 - 0.5) < 0.09, 1.0, 0.0)
    c *= 1 - 0.12 * gaussian_filter(rib, 1.2)
    h = -rib
    seam = v < 0.035
    c[seam] *= 0.45
    h[seam] = -2
    u = (x * 5) % 1
    glass = (row == 3) & (u > 0.07) & (u < 0.93) & (v > 0.16) & (v < 0.86)
    c *= 0.94 + 0.06 * gaussian_filter(np.random.default_rng(5).standard_normal((CELL, CELL)).astype(np.float32), (90, 12)) * 30
    c *= 1 - 0.25 * np.clip(1 - (1 - y) * 14, 0, 1)                    # dirt at the foot
    col = np.clip(c, 0, 1)[..., None] * np.ones(3, np.float32)
    col[glass] = np.array([0.10, 0.12, 0.14]) * (1 + 0.8 * (x[glass] * 3 % 1)[:, None])
    return col.astype(np.float32), np.where(glass, 0.08, 0.5).astype(np.float32), _bumps(gaussian_filter(np.where(glass, -2, h), 1.0), 0.12)


def glazing_cell():
    """Two tall panes of the front of a shop or an office: a dim room with a counter and lamps, no name, no goods."""
    from scipy.ndimage import gaussian_filter
    y, x = np.mgrid[0:CELL, 0:CELL].astype(np.float32) / CELL
    z = 1 - y
    room = np.array([0.13, 0.135, 0.14]) * (0.6 + 0.6 * z)[..., None]
    room[z < 0.12] = (0.17, 0.155, 0.14)                                  # the floor
    counter = (z > 0.10) & (z < 0.33) & (x > 0.58) & (x < 0.9)
    room[counter] = (0.22, 0.20, 0.18)
    for a in (0.18, 0.42, 0.66, 0.88):
        room += 0.30 * np.exp(-((x - a) ** 2 / 0.0012 + (z - 0.86) ** 2 / 0.00012))[..., None] * np.array([1.0, 0.95, 0.85])
    room = gaussian_filter(room, (3, 3, 0))
    room += (0.05 + 0.10 * np.clip(1.6 * (x * 0.7 + z - 0.75), 0, 1))[..., None] * np.array([0.75, 0.9, 1.05])     # the sky in the panes
    frame = (np.abs(x - 0.5) < 0.012) | (np.abs(z - 0.78) < 0.008) | (z < 0.02)
    room[frame] = (0.2, 0.205, 0.215)
    return np.clip(room, 0, 1).astype(np.float32), np.where(frame, 0.4, 0.06).astype(np.float32), _bumps(gaussian_filter(frame.astype(np.float32) * 2, 1.5), 0.12)


MEAN = {"granite": (184, 182, 177), "lime": MEANS["plaster"], "planks": MEANS["wood"], "slabs": MEANS["piode"], "tiles": MEANS["tegole"],
        "canal": MEANS["coppi"], "cloth": (255, 255, 255), "gate": (255, 255, 255), "glazing": (255, 255, 255), "leaves": (165, 172, 150)}


class Kit:
    """The parts, ready to be put down: put(quads, part, origin, axes, scale, colours)."""

    def __init__(self, uv_window, uv_pane, atlas, lit, size=4096):
        z = np.load(FILE)
        self.cls = [str(c) for c in z["classes"]]
        self.atlas, self.lit, self.S = atlas, lit, size
        self.window, self.pane = [np.array(u, float) for u in uv_window], np.array(uv_pane, float)
        self.parts = {}
        for k in sorted({n.rsplit(".", 1)[0] for n in z.files if n != "classes"}):
            q, c, a = z[f"{k}.q"].astype(float), z[f"{k}.k"], z[f"{k}.a"].astype(float) / 255
            n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
            n /= np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
            t = np.c_[-n[:, 1], n[:, 0], np.zeros(len(n))]           # level, in the face
            flat = np.hypot(n[:, 0], n[:, 1]) < 0.05
            t[flat] = (1, 0, 0)
            e = np.stack([q[:, 1] - q[:, 0], q[:, 2] - q[:, 1]], 1)
            ln = np.linalg.norm(e, axis=2)
            w = c == self.cls.index("wood")
            t[w] = e[np.arange(len(q)), ln.argmax(1)][w]                # the grain runs along a beam
            t /= np.linalg.norm(t, axis=1)[:, None]
            self.parts[k] = (q, c, a, t, np.cross(n, t))
        self.cls += [c for c in ("leaf", "clay", "paint", "stone") if c not in self.cls]
        for k, faces in house_face.parts().items():
            q = np.array([f[0] for f in faces], float)
            n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
            n /= np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
            t = np.c_[-n[:, 1], n[:, 0], np.zeros(len(n))]
            t[np.hypot(n[:, 0], n[:, 1]) < 0.05] = (1, 0, 0)
            t /= np.linalg.norm(t, axis=1)[:, None]
            self.parts[k] = (q, np.array([self.cls.index(f[1]) for f in faces]), np.array([f[2] for f in faces], float), t, np.cross(n, t))
        self.height = {k: float(v[0][..., 2].max()) for k, v in self.parts.items()}

    def put(self, out, part, o, ex, ey, ez, scale=(1, 1, 1), tone=None, roof="tegole", key="", far=False):
        """tone: {class: colour (0..255, as it should look)}. ex, ey, ez: the part's axes in the level (right-handed)."""
        q, c, a, t, b = self.parts[part]
        q = q * np.asarray(scale, float)
        P = np.asarray(o, float) + q @ np.array([ex, ey, ez], float)
        uv = np.stack([(q * t[:, None]).sum(2), (q * b[:, None]).sum(2)], 2)
        n = len(q)
        rnd = np.random.default_rng(int(_u(f"{part}:{key}", "uv") * 2 ** 32)).random((n, 2))
        U = np.zeros((n, 4, 2))
        C = np.full((n, 4, 4), 255.0)
        M = np.zeros(n, int)
        lit = _u(key, "lit") < 0.25
        for i in np.unique(c):
            s = np.flatnonzero(c == i)
            name = self.cls[i]
            col = np.array((tone or {}).get(name, {"stone": GRANITE, "metal": IRON, "clay": CLAY, "wood": (104, 78, 56)}.get(name, SHUT)), float)
            if name in ("window", "glass"):
                box = self.window[int(_u(key, "pane") * len(self.window))] if name == "window" else self.pane
                lo, hi = uv[s].min((1), keepdims=True), uv[s].max((1), keepdims=True)
                U[s] = box[:2] + (uv[s] - lo) / np.maximum(hi - lo, 1e-6) * (box[2:] - box[:2])
                col = np.array([255.0] * 3)
                M[s] = lit and name == "window"
            elif name in ("paint", "metal"):
                U[s] = 0.004
            else:
                cell, m = AREA[roof if name == "roof" else name]
                lo = uv[s].min(1, keepdims=True)
                ext = uv[s].max(1, keepdims=True) - lo
                k = np.minimum(1.0, m / np.maximum(ext, 1e-6))
                x = (uv[s] - lo) * k + rnd[s][:, None] * (m - ext * k)
                U[s] = (np.array(cell_box(cell)) + 2 + x / m * (cell_size(cell) - 4)) / self.S
                col = col / np.array(MEAN[cell], float) * 255
            C[s, :, :3] = np.clip(col, 0, 255)[None, None] * a[s][..., None]
        for v, mat in ((0, self.atlas), (1, self.lit)):
            s = M == v
            if s.any():
                out.block(mat, P[s], U[s], np.round(C[s]).astype(np.uint8), 2 if far else 0 if part in SMALL else 1)
        return n


    def piece(self, cell, uv, tone, shade, P):
        """(uvs in the atlas, colours) of quads P with uvs in metres: each laid on another part of the cell."""
        m = {"granite": 2.0, "lime": 2.44}[cell]
        ext = uv.max(1, keepdims=True)
        k = np.minimum(1.0, m / np.maximum(ext, 1e-6))
        u = np.abs(P[:, 0] * (12.9898, 78.233, 37.719)).sum(1, keepdims=True) % 1
        move = np.stack([u, u * 7.31 % 1], -1) * (m - ext * k)
        U = (np.array(cell_box(cell)) + 2 + (uv * k + move) / m * (CELL - 4)) / self.S
        c = np.clip(np.asarray(tone, float) / np.array(MEAN[cell], float) * 255 * shade, 0, 255)
        return U, np.broadcast_to(np.round(np.r_[c, 255]).astype(np.uint8), (len(P), 4, 4)).copy()

    def glass(self, out, P, level):
        """Dark glass on the quads P."""
        a, b, c, d = self.pane
        out.block(self.atlas, P, np.broadcast_to(np.array([(a, b), (c, b), (c, d), (a, d)]), (len(P), 4, 2)).copy(), np.full((len(P), 4, 4), 255, np.uint8), level)


# ------------------------------------------------------------------ what a house is
def house_type(stone, age, area, tall, windows, flat):
    if stone:
        return "rustico"
    if age == "shed" or windows < 2:
        return "shed"
    if age == "old":
        return "palazzo" if tall > 8.5 and area > 130 else "village"
    return "block" if (area > 260 and tall > 7.5) or tall > 10.5 else "villa"


def planes(t, n, tol=0.12):
    """Rows of the triangles that lie in one plane (upright walls: angle 6 degrees; tol m)."""
    ang = np.round(np.degrees(np.arctan2(n[:, 1], n[:, 0])) / 6).astype(int) % 60
    if not len(t):
        return []
    # from a point of the house: 40 km from the origin the last digits of a normal are metres
    off = np.round((n * (t[:, 0] - t[0, 0])).sum(1) / tol).astype(int)
    _, inv = np.unique(np.c_[ang, off], axis=0, return_inverse=True)
    inv = inv.ravel()
    return [np.flatnonzero(inv == i) for i in range(inv.max() + 1)]


def at_height(tt, e, z):
    """[(u0, u1)]: where the wall made of these triangles exists at the height z, along e."""
    seg = []
    for tri in tt:
        u, h, cut = tri @ e, tri[:, 2] - z, []
        for i in range(3):
            j = (i + 1) % 3
            if (h[i] > 0) != (h[j] > 0):
                cut.append(u[i] + (u[j] - u[i]) * h[i] / (h[i] - h[j]))
        if len(cut) == 2:
            seg.append(sorted(cut))
    runs = []
    for a, b in sorted(seg):
        if runs and a <= runs[-1][1] + 0.03:
            runs[-1][1] = max(runs[-1][1], b)
        else:
            runs.append([a, b])
    return runs


def without(runs, holes):
    for a, b in holes:
        runs = [r for u, v in runs for r in ((u, min(v, a)), (max(u, b), v)) if r[1] - r[0] > 0.25]
    return runs


class House:
    """One house: t, n its upright wall triangles and outward normals; roof: (triangles, kind, tone); op: its openings (P, N, S, K, C)."""

    def __init__(self, kit, out, key, kind, t, n, hull, wall, roof, op, balconies, stacks, busy, ground, roofed, wood):
        self.kit, self.out, self.key, self.kind = kit, out, key, kind
        self.t, self.n, self.hull, self.op, self.bal, self.stacks, self.busy = t, n, hull, op, balconies, stacks, busy
        self.ground, self.roofed = ground, roofed
        self.roof = roof
        self.zt = t[:, :, 2].max() if len(t) else 0
        pale = tuple(np.clip(np.array(wall) * 0.45 + 255 * 0.52, 0, 250))
        self.tone = {"wall": wall if kind != "rustico" else (150, 146, 138), "plaster": pale, "roof": roof[2] if roof else (140, 132, 126), "wood": wood,
                     "piode": (140, 138, 134)}
        self.rk = roof[1] if roof and roof[1] in AREA else "tegole"
        self.count = {}

    def put(self, part, o, ex, ey, ez, scale=(1, 1, 1), tone=None, far=False):
        self.kit.put(self.out, part, o, ex, ey, ez, scale, {**self.tone, **(tone or {})}, self.rk, f"{self.key}:{o[0]:.1f}:{o[1]:.1f}:{o[2]:.1f}", far)
        k = part.split("_")[0].rstrip("0123456789")
        if not far:
            self.count[k] = self.count.get(k, 0) + 1

    def on_wall(self, part, c, n, scale=(1, 1, 1), tone=None):
        self.put(part, c, (-n[1], n[0], 0), (-n[0], -n[1], 0), (0, 0, 1), scale, tone)

    def wall_at(self, c, n):
        """Is there a wall of this house right behind the point?"""
        e = np.array([-n[1], n[0], 0.0])
        s = (self.n @ n > 0.97) & (np.abs(((self.t[:, 0] - c) * n).sum(1)) < 0.15)
        return any(a - 0.02 <= c @ e <= b + 0.02 for a, b in at_height(self.t[s], e, c[2]))

    def free(self, c, n, w, h, skip=-1):
        """No opening within the box w x h round the point on the wall, no balcony."""
        P, N, S, K = self.op[:4]
        if len(P):
            d = P - c
            e = np.array([-n[1], n[0], 0.0])
            hit = (N @ n > 0.9) & (np.abs(d @ n) < 0.5) & (np.abs(d @ e) < (S[:, 0] + w) / 2) & (np.abs(d[:, 2]) < (S[:, 1] + h) / 2)
            if skip >= 0:
                hit[skip] = False
            if hit.any():
                return False
        for m, bn, L, D in self.bal:
            d = m - c
            if bn @ n > 0.9 and abs(d @ np.array([-n[1], n[0], 0.0])) < (L + w) / 2 and -0.25 - h / 2 < d[2] < h / 2 and abs(d @ n) < 0.6 + D:
                return False
        return True

    # ---------------- the roof
    def chimneys(self):
        for c, ex, w, d in self.stacks:
            u = _u(f"{c[0]:.1f}:{c[1]:.1f}", "head")
            slabby = self.rk == "piode"
            part = {"rustico": "head_slabs", "village": "head_slabs" if slabby and u < .7 else "head_pots" if u > .8 else "head_coppi",
                    "palazzo": "head_pots" if u < .4 else "head_coppi", "block": "head_rings", "shed": "head_slabs",
                    "villa": "head_cowl" if u < .45 else "head_rings" if u < .75 else "head_coppi"}[self.kind]
            ex = np.array([ex[0], ex[1], 0.0])
            ey = np.array([-ex[1], ex[0], 0.0])
            z = float(np.clip(1.5 * (w + d) / 2, 0.55, 0.95))
            tone = {"clay": tuple(np.clip(np.array(self.tone["roof"]) * (1.05, .82, .68), 0, 255))} if part == "head_coppi" and self.rk != "piode" else {}
            self.put(part, c, ex, ey, (0, 0, 1), (w, d, z), tone)
            self.put("far_head", c, ex, ey, (0, 0, 1), (w, d, z), far=True)

    def more_stacks(self):
        """A pitched roof of a house people live in has a chimney: the build gave one to few of them."""
        if self.stacks or self.kind == "shed" or _u(self.key, "smoke") > 0.85:
            return
        for nn, e, up, down, o, shape in sorted(self.slopes(), key=lambda s: -s[5].area)[:2]:
            u0, v0, u1, v1 = shape.bounds
            w, d = {"rustico": (.7, .6), "village": (.6, .5), "palazzo": (.8, .5), "villa": (.5, .45), "block": (.9, .55)}[self.kind]
            for i in range(2 if u1 - u0 > 13 else 1):
                want = (0.22 + 0.56 * i) if u1 - u0 > 13 else 0.25 + 0.5 * _u(self.key, "along")
                for a, b in ((want, 0.0), (want, 0.7), (1 - want, 0.0), (0.5, 0.0), (0.5, 0.7), (want, 1.5), (0.5, 1.5)):
                    u, v = u0 + (u1 - u0) * a, v1 - 0.75 - 0.5 * _u(self.key, "down") - b
                    p = o + e * u + up * v
                    if shape.contains(shapely.box(u - .6, v - .6, u + .6, v + .4)) and not self.busy(p, 0.6) and all(
                            math.hypot(*(p - c)[:2]) > 2.5 for c, *_ in self.stacks):
                        break
                else:
                    continue
                foot = p[2] - 0.45
                top = max(p[2] + 0.75, (o + up * v1)[2] + 0.55)
                for part, far in (("stack", False), ("far_stack", True)):
                    self.put(part, [p[0], p[1], foot], e, -down, (0, 0, 1), (w, d, top - foot), far=far)
                self.stacks.append((np.array([p[0], p[1], top - 0.03]), e, w, d))
            if self.stacks:
                break

    def slopes(self):
        """[(normal, e along the eave, up the slope, origin, outline in (e, up), triangles)] of the wide planes of the roof."""
        if not self.roof:
            return
        T = self.roof[0]
        n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        ln = np.maximum(np.linalg.norm(n, axis=1), 1e-9)
        n = n / ln[:, None]
        n[n[:, 2] < 0] *= -1
        left = np.ones(len(T), bool)
        while left.any():
            big = int(np.where(left, ln, 0).argmax())
            s = left & (n @ n[big] > 0.9985) & (np.abs((T - T[big, 0]) @ n[big]).max(1) < 0.12)
            s[big] = True
            left &= ~s
            nn = (n[s] * ln[s, None]).sum(0)
            nn /= np.linalg.norm(nn)
            if ln[s].sum() / 2 < 14 or not 0.75 < nn[2] < 0.975:
                continue
            down = np.array([nn[0], nn[1], 0.0]) / math.hypot(nn[0], nn[1])
            e = np.array([-down[1], down[0], 0.0])                # to the right for who looks at the slope from outside
            up = np.cross(nn, e)
            o = T[s][0, 0]
            uv = np.stack([(T[s] - o) @ e, (T[s] - o) @ up], -1)
            yield nn, e, up, down, o, shapely.union_all(shapely.polygons(uv).tolist()).buffer(0.01)

    def clear(self, p, r):
        return not any(math.hypot(*(p[:2] - c[:2])) < r for c, *_ in self.stacks) and not self.busy(p, r)

    def on_roof(self):
        share = {"rustico": 0.0, "village": 0.35, "palazzo": 0.6, "villa": 0.35, "block": 0.4, "shed": 0.0}[self.kind]
        done = 0
        for i, (nn, e, up, down, o, shape) in enumerate(self.slopes()):
            k = f"{self.key}:{i}"
            u0, v0, u1, v1 = shape.bounds
            tan = math.hypot(nn[0], nn[1]) / nn[2]
            taken = []
            wide = self.kind in ("block", "villa") and _u(k, "wide") < 0.6
            part, half, reach = ("dormer_shed", 1.45, 1.40 / max(tan - 0.12, 0.05)) if wide else ("dormer_gable", 0.85, 1.75 / tan)
            level = lambda run: run / nn[2]                                       # m up the slope for a level run
            room = shape.buffer(-0.35)
            if share and _u(k, "dormer") < share and reach < 5.2:
                y = max(1.0, (reach + 0.15) / 3.4)
                m = min(3, int((u1 - u0 - 2.0) / (2 * half + 1.6)))
                for j in range(m):
                    u = u0 + (u1 - u0) * (j + 0.5) / m
                    v = v0 + level(1.15)
                    p = o + e * u + up * v
                    if not room.contains(shapely.box(u - half, v - 0.5, u + half, v + level(reach) + 0.1)) or not self.clear(p - down * reach / 2, reach / 2 + 0.9):
                        continue
                    c = p + np.array([0, 0, 0.28])
                    self.put(part, c, e, -down, (0, 0, 1), (1, y, .84))
                    self.put("far_dormer", c, e, -down, (0, 0, 1), (1.7 if wide else 1, y, .84), far=True)
                    taken.append(shapely.box(u - half - 0.4, v - 1, u + half + 0.4, v + level(reach) + 0.5))
                    done += 1
            if self.kind not in ("shed", "rustico") and self.rk != "coppi" and _u(k, "light") < 0.22 and v1 - v0 > 2.8:
                for j in range(1 + int(_u(k, "lights") * 2.4)):
                    u, v = u0 + (u1 - u0) * (0.2 + 0.6 * _u(f"{k}:{j}", "su")), v0 + (v1 - v0) * (0.45 + 0.1 * int(_u(k, "sv") * 2))
                    b = shapely.box(u - 0.6, v - 0.8, u + 0.6, v + 0.8)
                    p = o + e * u + up * v
                    if room.contains(b) and not any(b.intersects(x) for x in taken) and self.clear(p, 1.3):
                        self.put("skylight", p, e, up, nn)
                        taken.append(b.buffer(0.3))

    # ---------------- the walls
    def doors(self):
        P, N, S, K = self.op[:4]
        for i in [i for i in range(len(K)) if str(K[i]).startswith("door") and i not in getattr(self, "portals", ())][:4]:
            n, (w, h) = N[i], S[i]
            e = np.array([-n[1], n[0], 0.0])
            k = f"{self.key}:{P[i][0]:.1f}:{P[i][1]:.1f}"
            low = P[i][2] - h / 2
            if low - self.ground(*(P[i] + n * 0.6)[:2]) > 1.2:             # the door of a balcony
                continue
            top = P[i] + [0, 0, h / 2 + 0.10]
            part, need = {"rustico": ("canopy_stone", .5), "shed": ("canopy_stone", .3), "palazzo": ("canopy_glass", 1.0), "block": ("canopy_slab", .5),
                          "village": ("canopy_wood", .85) if _u(k, "type") < .7 else ("canopy_stone", .5),
                          "villa": ("canopy_glass", 1.0) if _u(k, "type") < .5 else ("canopy_slab", .5)}[self.kind]
            over = top + [0, 0, need / 2]
            if (_u(k, "canopy") < 0.7 and h > 1.7 and self.wall_at(top + [0, 0, need], n) and self.free(over, n, w + 1.0, need, i)
                    and self.roofed.share(np.array([(P[i] + n * d + e * s)[:2] for d in (1.8, 2.6) for s in (-.8, .8)])) < 0.5):
                self.on_wall(part, top + n * 0.005, n, ((w + 0.75) / 1.75, 1, 1))
            if self.kind != "shed":
                for salt, part, s, z, share in (("lamp", "lamp", -1, h - 0.15, 0.6), ("box", "letterbox", 1, 1.25, 0.45)):
                    c = P[i] + e * s * (w / 2 + 0.38)
                    c[2] = low + z
                    if _u(k, salt) < share and self.wall_at(c, n) and self.free(c, n, 0.4, 0.45, i):
                        self.on_wall(part, c + n * 0.005, n, tone={"metal": IRON if part == "lamp" else ((150, 152, 152), (90, 60, 40), IRON)[int(_u(k, "bc") * 3)]})

    def balconies(self):
        old = self.kind in ("village", "palazzo", "rustico")
        shade = self.kind in ("block", "villa") and _u(self.key, "shade") < (0.6 if self.kind == "block" else 0.35)
        col = AWNINGS[int(_u(self.key, "cloth") * len(AWNINGS))]
        put, shades = [], []                                       # slabs of two flats meet or lie over each other: one bracket, one awning
        for m, n, L, D in self.bal:                                # m: middle of the slab's lower side
            e = np.array([-n[1], n[0], 0.0])
            back = m - n * D / 2
            if old:
                k = max(2, int(round(L / 1.15)) + 1) if L > 0.9 else 1
                for i in range(k):
                    c = back + e * ((i / (k - 1) - 0.5) * (L - 0.35) if k > 1 else 0)
                    if any(np.abs(c - p).max() < 0.62 for p in put):
                        continue
                    if self.wall_at(c - [0, 0, 0.2], n) and self.free(c - [0, 0, 0.27], n, 0.24, 0.3):
                        self.on_wall("corbel_wood" if self.kind == "rustico" else "corbel", c, n, (1, min(0.92, D * 0.88), 1))
                        put.append(c)
            elif shade and _u(f"{m[0]:.1f}:{m[1]:.1f}:{m[2]:.1f}", "out") < 0.6 and D > 0.7:
                c = back + [0, 0, 2.42]
                w = min(L - 0.1, 4.5)
                if w > 1.2 and self.wall_at(c + [0, 0, 0.12], n) and all(self.wall_at(c + e * s * (w / 2 - .1), n) for s in (-1, 1)):
                    above = [b for b in self.bal if b[1] @ n > .9 and abs((b[0] - c) @ e) < (b[2] + w) / 2 and -0.1 < b[0][2] - c[2] < 0.12]
                    if not above and not any(abs((p - c) @ e) < (w + q) / 2 and abs(p[2] - c[2]) < 0.8 and abs((p - c) @ n) < 1.5 for p, q in shades):
                        shades.append((c, w))
                        self.on_wall("awning", c - e * w / 2 + n * 0.005, n, (w, float(np.clip(D / 1.1, .8, 1.25)), 1), {"cloth": col, "paint": (222, 220, 214)})

    def windows(self):
        P, N, S, K = self.op[:4]
        win = [i for i in range(len(K)) if str(K[i]).startswith("window")]
        shut = np.array([k in ("louvre",) for k in K], bool)
        bars = self.kind in ("village", "palazzo", "rustico") and _u(self.key, "bars") < 0.35
        hoods = self.kind == "palazzo" and _u(self.key, "hoods") < 0.65
        for i in win:
            n, (w, h) = N[i], S[i]
            e = np.array([-n[1], n[0], 0.0])
            low = P[i] - [0, 0, h / 2]
            if bars and h < 1.8 and low[2] - self.ground(*(P[i] + n * 0.6)[:2]) < 2.3:
                d = P[shut] - P[i]
                if not (np.abs(d @ e) + np.abs(d[:, 2]) < w * 0.45).any():       # not behind closed shutters
                    self.on_wall("grille", low - e * w / 2 + n * 0.01, n, (w, 1, h))
            if hoods and h < 2.6:
                c = low + [0, 0, h + 0.07]
                if self.wall_at(c + [0, 0, 0.35], n) and self.free(c + [0, 0, 0.14], n, w + 0.3, 0.2, i):
                    self.on_wall("hood", c, n, (w + 0.36, 1, 1))
        for i in [i for i in range(len(K)) if K[i] == "garage"]:
            if S[i][0] > 2.0 and self.wall_at(P[i] + [0, 0, S[i][1] / 2 + 0.2], N[i]):
                self.on_wall("garage_frame", P[i] - [0, 0, S[i][1] / 2], N[i], (S[i][0], 1, S[i][1]))
        if self.kind in ("block", "villa") and win and _u(self.key, "clima") < 0.16:
            for i in win[:12]:
                n, (w, h) = N[i], S[i]
                c = P[i] + np.array([-n[1], n[0], 0.0]) * (w / 2 + 0.75) - [0, 0, h / 2]
                if c[2] - self.ground(*(c + n)[:2]) > 2.4 and self.wall_at(c + [0, 0, .6], n) and self.wall_at(c, n) and self.free(c + [0, 0, .25], n, 1.0, 1.1):
                    self.on_wall("condenser", c, n)
                    break

    def mouldings(self):
        """String courses and the moulding under the eaves of a palazzo (and of some village houses)."""
        rich = self.kind == "palazzo"
        if not rich and not (self.kind == "village" and _u(self.key, "rich") < 0.22):
            return
        P, N, S, K = self.op[:4]
        win = np.array([str(k).startswith("window") for k in K], bool)
        if win.sum() < 4:                                          # a barn
            return
        lv = np.sort(P[win][:, 2] - S[win][:, 1] / 2) if win.any() else np.zeros(0)
        rows = [float(np.median(g)) for g in np.split(lv, np.flatnonzero(np.diff(lv) > 1.2) + 1) if len(g) >= 2]
        low = self.t[:, :, 2].min()
        for s in planes(self.t, self.n):
            tt, n = self.t[s], self.n[s].mean(0)
            n = np.array([n[0], n[1], 0.0]) / math.hypot(n[0], n[1])
            e = np.array([-n[1], n[0], 0.0])
            o = float(np.median(tt.reshape(-1, 3) @ n))
            near = (N @ n > 0.9) & (np.abs(P @ n - o) < 0.5) if len(P) else np.zeros(0, bool)

            def run(part, z, runs, pad):
                for a, b in runs:
                    k = max(1, math.ceil((b - a + 2 * pad) / 4.4))
                    for j in range(k):
                        w = (b - a + 2 * pad) / k
                        self.put(part, n * (o + 0.002) + e * (a - pad + w * j) + [0, 0, z], e, -n, (0, 0, 1), (w, 1, 1))
            top = tt[:, :, 2].max()
            if top - low < 4 or np.ptp(tt @ e) < 2.0:
                continue
            under = at_height(tt, e, top - 0.05)
            if rich and sum(b - a for a, b in under) > 0.9 * sum(b - a for a, b in at_height(tt, e, top - 0.6)) > 1.5:    # level eaves
                holes = [(P[i] @ e - S[i][0] / 2 - .1, P[i] @ e + S[i][0] / 2 + .1) for i in np.flatnonzero(near) if P[i][2] + S[i][1] / 2 > top - .5]
                run("cornice", top, without(under, holes), 0.0)
            for z in rows[1:]:
                z -= 0.62
                if z > top - 1.5:
                    continue
                holes = [(P[i] @ e - S[i][0] / 2 - .12, P[i] @ e + S[i][0] / 2 + .12) for i in np.flatnonzero(near) if abs(P[i][2] - z) < S[i][1] / 2 + .16]
                whole, cut = at_height(tt, e, z), without(at_height(tt, e, z), holes)
                if sum(b - a for a, b in cut) < 0.8 * sum(b - a for a, b in whole):              # windows at another height: no pieces of a band
                    continue
                holes = [(m @ e - L / 2, m @ e + L / 2) for m, bn, L, D in self.bal if bn @ n > .9 and abs(m[2] - z) < 0.4]
                run("band", z, without(cut, holes), 0.0)

    def corners(self):
        """The big stones at the corners of a rustico."""
        if self.kind != "rustico" or not len(self.t):
            return
        T, n = self.t, self.n
        E = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
        En, Ec = np.tile(n, (3, 1)), np.tile(T.mean(1), (3, 1))
        s = (np.abs(E[:, 0, :2] - E[:, 1, :2]).max(1) < 0.03) & (np.abs(E[:, 0, 2] - E[:, 1, 2]) > 0.5)
        E, En, Ec = E[s], En[s], Ec[s]
        if not len(E):
            return
        _, at = np.unique(np.round(E[:, 0, :2] / 0.12).astype(int), axis=0, return_inverse=True)
        for g in range(at.max() + 1):
            i = np.flatnonzero(at.ravel() == g)
            for a in i:
                e = np.array([-En[a][1], En[a][0], 0.0])
                b = [j for j in i if En[j] @ -e > 0.96]                      # the other wall looks to the left of this one
                if not b or (Ec[a] - E[a, 0]) @ e < 0.05 or (Ec[b[0]] - E[a, 0]) @ -En[a] < 0.05:
                    continue
                z0 = max(E[a, :, 2].min(), E[b][:, :, 2].min())
                z1 = min(E[a, :, 2].max(), E[b][:, :, 2].max()) - 0.12
                p = E[a, 0].copy()
                z = max(z0, self.ground(*(p + En[a] * .3 - e * .3)[:2]) - 0.25)
                j = int(_u(f"{self.key}:{g}", "q") * 4)
                while z + 0.36 < z1:
                    v = j % 4
                    f = 0.9 + 0.2 * _u(f"{p[0]:.1f}:{z:.1f}", "stone")
                    self.put(f"quoin{v}", [p[0], p[1], z], e, -En[a], (0, 0, 1), tone={"stone": tuple(np.array((146, 143, 135)) * f)})
                    z += (.30, .27, .33, .29)[v]
                    j += 1
                break

    def dress(self):
        self.more_stacks()
        self.chimneys()
        self.on_roof()
        if len(self.t):
            self.doors()
            self.balconies()
            self.windows()
            self.mouldings()
            self.corners()
        return self.count
