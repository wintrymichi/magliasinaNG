"""What the castles of Montebello and Sasso Corbaro at Bellinzona share (2026-12-27, step "castelli_bellinzona"): walls of thin
courses of gneiss, bare or under the rest of their limewash, corbels, battlements of two kinds, stone window frames, and the
survey's own walls, which luoghi.py had written in the big blocks of a field wall, taken out of that shape to be written again.

Frame of a wall as in facciate.py: u along a to b with the outside on the LEFT, v out of the wall, z absolute.
"""
import json
import math
import numpy as np
import shapely
from shapely.geometry import Polygon, box
from PIL import Image, ImageDraw
import bellinzona_kit as bk
import bld_textures
import bng
import case_kit as kit
import da_renato as dr
import facade_relief as fr
import facciate as fc
from buildings_mesh import WALL_TWO_SIDED, roof_uvs, wall_uvs
from case_auto import components
from case_kit import Frame
from config import LEVEL_NAME
from facciate import DEPTH, STONE, rect

WALL, WALL_TILE = "mp_kit_muro", 3.4                     # bare: thin courses of gneiss, hardly a joint
LIME, LIME_TILE = "mp_kit_pietrame", 3.2                 # the same under worn limewash
TILE = {WALL: WALL_TILE, LIME: LIME_TILE}
METAL, WOOD, PLANK = "mp_kit_metal", (84, 58, 40), "mp_kit_legno"
GREY, DAMP, WARM = (232, 228, 220), (168, 166, 162), (240, 237, 229)
FRAME = (176, 176, 172)                                  # dressed gneiss round windows and doors
OLD = "mp_luoghi_stone"
OLD_TOO = ("bld_plinth", "bld_openings", "bld_openings_lit", "bld_landmark", "bld_landmark_lit", "bld_iron")
ITEMS = "main/MissionGroup/buildings/luoghi/items.level.json"
DRESSING = ("details", "extras", "relief")                # groups of buildings/ that hung gutters, shutters, flower boxes on the palace
ROOFS = ("bld_roof_piode", "bld_roof_tegole", "bld_roof_metal")


# ------------------------------------------------------------------ the survey's walls
def take_stone(root, area, roofs=ROOFS):
    """The stone of luoghi.py inside the plan polygon `area`, with the house windows on it, out of its shapes, and what the
    house stages hung on it; `roofs`: roof materials that go with it. -> {material: (k, 3, 3) world triangles}, the stone without its merlons."""
    zi, lv = bng.LevelFiles(root), f"levels/{LEVEL_NAME}"
    back = (OLD, *roofs)
    new, out, n = {}, {m: [np.zeros((0, 3, 3))] for m in back}, 0
    files = [f"{lv}/{ITEMS}", *(f"{lv}/main/MissionGroup/buildings/{g}/items.level.json" for g in DRESSING)]
    for hung, ln in [(f != files[0], x) for f in files if f in zi.NameToInfo for x in zi.read(f).decode("utf-8").splitlines()]:
        o = json.loads(ln) if ln.strip() else {}
        sn = o.get("shapeName", "").lstrip("/")
        if o.get("class") != "TSStatic" or not sn.endswith(".dae") or sn not in zi.NameToInfo:
            continue
        pos = np.asarray(o.get("position", [0, 0, 0]), float)
        text = zi.read(sn).decode("utf-8")
        V, _, _, _, parts, _ = fr.parse_near(text)
        W = V + pos

        def cut(C, mat, hung=hung):
            return shapely.contains_xy(area, C[:, 0], C[:, 1]) if hung or mat in back or mat in OLD_TOO else np.zeros(len(C), bool)
        if not shapely.contains_xy(area, W[:, 0], W[:, 1]).any():
            continue
        for mat, ix in parts if not (hung or sn.endswith(bk.COL)) else ():
            if mat in back:
                tri = W[ix[:, 0]].reshape(-1, 3, 3)
                out[mat].append(tri[cut(tri.mean(1), mat)])
        text, k, _ = dr.rewrite_dae(text, pos, cut, by_mat=True)
        if k:
            new[sn], n = text.encode("utf-8"), n + k
    bk._rewrite(zi, new)
    out = {m: np.concatenate(t) for m, t in out.items()}
    out[OLD] = out[OLD][~merlons(out[OLD])]
    print("castelli: %d triangles of old walls taken out, %d of them come back" % (n, sum(map(len, out.values()))), flush=True)
    return out


def merlons(tri):
    """Which triangles are a merlon of luoghi.battlements: a piece on its own of 14 triangles, 1.5 m high."""
    if not len(tri):
        return np.zeros(0, bool)
    lab = components(tri)
    n = lab.max() + 1
    lo, hi = np.full((n, 3), np.inf), np.full((n, 3), -np.inf)
    np.minimum.at(lo, lab, tri.min(1))
    np.maximum.at(hi, lab, tri.max(1))
    s = hi - lo
    small = (np.bincount(lab) == 14) & (np.hypot(s[:, 0], s[:, 1]) < 1.75) & (np.abs(s[:, 2] - 1.5) < 0.06)
    return small[lab]


def again(mesh, tri, colour, mat=WALL):
    """The survey's triangles written in the stone `mat`; colour(corners (n, 3), normals (n, 3)) -> (n, 3) of 0..255."""
    if not len(tri):
        return
    N = bng.flat_normals_soup(tri.reshape(-1, 3))
    uv = wall_uvs(tri).reshape(-1, 2) / TILE[mat]
    flat = np.abs(N[:, 2]) > 0.7
    uv[flat] = tri.reshape(-1, 3)[flat, :2] / TILE[mat]
    c = np.clip(np.asarray(colour(tri.reshape(-1, 3), N), float) / 255.0, 0, 1)
    P, NN, T, C = mesh.parts.setdefault(mat, ([], [], [], []))
    P.extend(tri)
    NN.extend(N.reshape(-1, 3, 3))
    T.extend(uv.reshape(-1, 3, 2))
    C.extend(np.c_[c, np.ones(len(c))].reshape(-1, 3, 4))


# ------------------------------------------------------------------ one wall
class Side:
    """One wall of a castle: a Front whose outer face lies on a->b (outside on the left); its pieces go into the meshes of b."""

    def __init__(self, b, A, p, q, z0, z1):
        p, q = np.asarray(p, float), np.asarray(q, float)
        L = float(np.hypot(*(q - p)))
        T = (q - p) / L
        back = np.array([-T[1], T[0]]) * DEPTH
        F = Frame(tuple(p - back), tuple(q - back))
        self.b, self.f = b, fc.Front(kit.Mesh(F), kit.Mesh(F), A, L, z0, z1)

    def __enter__(self):
        return self.f

    def __exit__(self, *e):
        bk.merge(self.b.m, self.f.m)
        bk.merge(self.b.d, self.f.d)


def wall(f, z0, z1, col, holes=(), mat=WALL, bare=None, seed=0):
    """The masonry from z0 to z1 with its openings. bare: up to about this height the limewash is gone (a ragged line)."""
    if bare is None or mat == WALL:
        f.wall(z0, z1, col, mat, holes, tile=TILE[mat])
        return
    rng = np.random.default_rng(seed + int(f.L * 7))
    n = max(4, int(f.L / 0.55))
    us = np.linspace(0, f.L, n + 1)
    zs = bare + np.interp(us, np.linspace(0, f.L, max(3, int(f.L / 4) + 1)), rng.uniform(-0.6, 0.6, max(3, int(f.L / 4) + 1))) + rng.uniform(-0.2, 0.2, n + 1)
    low = Polygon([(0, z0), (f.L, z0), *zip(us[::-1], zs[::-1])]).buffer(0).intersection(box(0, z0, f.L, z1))
    cuts = shapely.unary_union([h for h, _ in holes]) if holes else Polygon()
    f.plate(f.m, WALL, low.difference(cuts), DEPTH, tuple(int(c * 0.93) for c in col), WALL_TILE)
    f.plate(f.m, mat, box(0, z0, f.L, z1).difference(low).difference(cuts), DEPTH, col, TILE[mat])
    for u, s in ((0.0, -1), (f.L, 1)):
        f.m.face(mat, (u, 0, z0), (u, DEPTH, z0), (u, DEPTH, z1), (u, 0, z1), (s, 0, 0), col, TILE[mat])
    for h, cell in holes:
        f.rim(f.m, mat, h.exterior.coords, fc.GLASS, DEPTH, col, inward=True)
        if cell:
            f.pane(h, cell)


def framed(f, u, z, w, h, cell="f_pietra", cross=False, w_frame=0.17, col=FRAME, applied=False):
    """What stands round a rectangular window: four dressed stones, with cross a mullion and a transom. applied: the wall has
    no hole there, the pane goes on it. -> the hole."""
    r = rect(u, z, w, h)
    v = DEPTH
    a, b = u - w / 2 - w_frame, u + w / 2 + w_frame
    out = 0.09 if applied else 0.035
    for box_ in ((a, b, z + h, z + h + w_frame), (a, b, z - w_frame, z), (a, u - w / 2, z, z + h), (u + w / 2, b, z, z + h)):
        f.d.box(STONE, box_[0], box_[1], v - 0.25 * (not applied), v + out, box_[2], box_[3], col, 2.0, skip=("-v",))
    if applied:
        f.d.picture("mp_kit_atlas", u, v, z, w, h, "+v", f.A, cell, off=0.03)
    if cross:
        f.d.box(STONE, u - 0.07, u + 0.07, fc.GLASS, v + out - 0.02, z, z + h, col, 2.0, skip=("-v", "-z", "+z"))
        if cross != "due":
            f.d.box(STONE, u - w / 2, u + w / 2, fc.GLASS, v + out - 0.02, z + h * 0.6, z + h * 0.6 + 0.13, col, 2.0, skip=("-v",))
    return r


def loop(f, u, z, w=0.14, h=0.7, v=DEPTH):
    """An arrow slit in a wall that has no hole: the dark and its lintel."""
    f.d.picture("mp_kit_atlas", u, v, z, w, h, "+v", f.A, "buio", off=0.02)
    f.d.box(STONE, u - w / 2 - 0.14, u + w / 2 + 0.14, v - 0.02, v + 0.035, z + h, z + h + 0.13, FRAME, 2.0, skip=("-v",))


def putlogs(f, z0, z1, rng, share=0.12, holes=()):
    """The holes the scaffold beams left, in rows 1.7 m apart."""
    used = shapely.unary_union([h for h, _ in holes]).buffer(0.4) if holes else Polygon()
    for z in np.arange(z0, z1, 1.7):
        for u in np.arange(1.2, f.L - 0.8, 2.6):
            q = (u + rng.uniform(-0.25, 0.25), z + rng.uniform(-0.1, 0.1))
            if rng.random() > share * 5 or used.contains(shapely.Point(q)):
                continue
            f.d.picture("mp_kit_atlas", q[0], DEPTH, q[1], 0.13, 0.15, "+v", f.A, "buio", off=0.012)


# ------------------------------------------------------------------ battlements
def swallow(u, w, z0, z1, notch=0.5):
    """A Ghibelline merlon: two horns, the cut between them round."""
    k = np.linspace(-1, 1, 7)
    cut = [(u - x * w * 0.36, z1 - notch * (1 - x * x) ** 0.8) for x in k]
    return Polygon([(u - w / 2, z0), (u + w / 2, z0), (u + w / 2, z1), *cut, (u - w / 2, z1)])


def slab(f, shape, v, thick, col, mat=WALL):
    """A wall of any outline in the (u, z) plane, `thick` deep behind v, seen from all sides."""
    tile = TILE[mat]
    for g in getattr(shape, "geoms", [shape]):
        f.plate(f.m, mat, g, v, col, tile)
        for i, r in enumerate((g.exterior, *g.interiors)):
            f.rim(f.m, mat, r.coords, v - thick, v, col, inward=i > 0, tile=tile)
        for t in shapely.constrained_delaunay_triangles(g).geoms:
            q = np.array(t.exterior.coords)[:3]
            f.m.tri(mat, [f.m.F.W(x[0], v - thick, x[1]) for x in q], (*(-f.m.F.N), 0), [(x[0] / tile, x[1] / tile) for x in q], col)


def crenels(f, u0, u1, z0, zg, z1, pitch, w, col, v=DEPTH, thick=0.45, mat=WALL, tail=True, loops=0, phase=0.5, slope=0.0, notch=0.5):
    """A parapet from z0 to zg with merlons up to z1 every `pitch` m, `thick` deep, its outer face at v. tail: swallow-tailed,
    else square with a flat cap stone. loops: every so many merlons one has a square hole. slope: m the top climbs along u."""
    n = max(1, int(round((u1 - u0) / pitch)))
    p = (u1 - u0) / n
    up = lambda u: slope * (u - u0)
    P, holes = [], []
    for i in range(n + (phase == 0)):
        u = u0 + (i + phase) * p
        dz = up(u)
        P.append(swallow(u, w, zg - 0.3 + dz, z1 + dz, notch) if tail else box(u - w / 2, zg - 0.3 + dz, u + w / 2, z1 + dz))
        if loops and i % loops == 0:
            holes.append(rect(u, zg + 0.18 + dz, 0.3, 0.3))
    run = Polygon([(u0, z0 + up(u0)), (u1, z0 + up(u1)), (u1, zg + up(u1)), (u0, zg + up(u0))])
    body = shapely.unary_union([run, *P]).intersection(box(u0, -1e4, u1, 1e4))
    if holes:
        body = body.difference(shapely.unary_union(holes))
    slab(f, body, v, thick, col, mat)
    if not tail:
        for m in P:
            a, _, b, t = m.bounds
            f.d.box(STONE, a - 0.05, b + 0.05, v - thick - 0.05, v + 0.05, t, t + 0.07, FRAME, 2.0, skip=("-z",))


def row(f, top, tail=True, pitch=2.1, w=1.2, h=1.35, d=0.45, col=DAMP, mat=WALL):
    """Merlons standing on the top of a wall whose outer edge is the line of f, each on the height top(x, y) of its own foot."""
    n = max(1, int(round(f.L / pitch)))
    w = min(w, f.L * 0.8)
    for i in range(n):
        u = f.L * (i + 0.5) / n
        z = [top(*f.m.F.W(x, DEPTH - d / 2, 0.0)[:2]) for x in (u - w * 0.4, u, u + w * 0.4)]
        z = [t for t in z if t is not None]
        if not z:
            continue
        z0, z1 = min(z) - 0.15, max(z) + h
        slab(f, swallow(u, w, z0, z1) if tail else box(u - w / 2, z0, u + w / 2, z1), DEPTH, d, col, mat)
        if not tail:
            f.d.box(STONE, u - w / 2 - 0.05, u + w / 2 + 0.05, DEPTH - d - 0.05, DEPTH + 0.05, z1, z1 + 0.07, FRAME, 2.0, skip=("-z",))


class Tops:
    """The height of the tops of the walls `tri` over a point."""

    def __init__(self, tri):
        n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        a = np.linalg.norm(n, axis=1)
        k = (np.abs(n[:, 2]) > 0.4 * a) & (np.abs(n[:, 2]) > 0.004)
        self.t, self.n = tri[k], n[k]
        self.tree = shapely.STRtree(shapely.polygons(self.t[:, [0, 1, 2, 0], :2]))

    def __call__(self, x, y):
        best = None
        for i in self.tree.query(shapely.Point(x, y), predicate="dwithin", distance=0.3):
            z = self.t[i, 0, 2] - ((x - self.t[i, 0, 0]) * self.n[i, 0] + (y - self.t[i, 0, 1]) * self.n[i, 1]) / self.n[i, 2]
            z = float(np.clip(z, self.t[i, :, 2].min(), self.t[i, :, 2].max()))
            best = z if best is None else max(best, z)
        return best


def on_wall(tri, a, b, z0, z1, reach=1.2):
    """The line a->b (outside on the left) moved onto the wall of `tri` that stands nearest to it: windows go on it."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = np.hypot(*(b - a))
    t = (b - a) / L
    n = np.array([-t[1], t[0]])
    N = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    A = np.linalg.norm(N, axis=1)
    u, v = (tri[:, :, :2] - a) @ t, ((tri[:, :, :2] - a) @ n)
    k = (A > 0.3) & (np.abs(N[:, :2] @ n) > 0.985 * A) & (np.abs(v.mean(1)) < reach) & (u.max(1) > L * 0.25) & (u.min(1) < L * 0.75) \
        & (tri[:, :, 2].max(1) > z0) & (tri[:, :, 2].min(1) < z1)
    if not k.any():
        return tuple(a), tuple(b)
    # the outermost of the big faces: a wall has two
    d = max(v.mean(1)[k][A[k] > 0.3 * A[k].max()])
    return tuple(a + n * d), tuple(b + n * d)


def corbels(f, u0, u1, z, h, out, col, pitch=0.62, v=DEPTH, arches=False, stone=(150, 148, 142), mat=WALL):
    """The brackets under a parapet that stands `out` m proud of the wall: three stones each growing outwards from z to z + h.
    arches: small round arches between them, else a slab across."""
    n = max(1, int(round((u1 - u0) / pitch)))
    p = (u1 - u0) / n
    for i in range(n + 1):
        u = u0 + i * p
        a, b = max(u0, u - p * 0.2), min(u1, u + p * 0.2)
        for k in range(3):
            f.d.box(STONE, a, b, v - 0.03, v + out * (k + 1) / 3, z + h * k / 3, z + h * (k + 1) / 3, stone, 2.0, skip=("-v",) if k else ("-v", "+z"))
    top = z + h
    if arches:
        r = p * 0.3
        band = box(u0, top - r, u1, top + 0.02).difference(shapely.unary_union([fc.lunette(u0 + (i + 0.5) * p, top - r, r * 0.95, 7) for i in range(n)]))
        f.plate(f.d, mat, band, v + out, col, TILE[mat])
    f.d.face(METAL, (u0, v, top), (u1, v, top), (u1, v + out, top), (u0, v + out, top), (0, 0, -1), (58, 56, 53))


def slopes(mesh, tri):
    """The survey's roofs in slabs of stone, their rims darker."""
    if not len(tri):
        return
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    a = np.maximum(np.linalg.norm(n, axis=1), 1e-9)
    steep = np.abs(n[:, 2]) < 0.2 * a
    n = n / a[:, None] * np.where(steep | (n[:, 2] > 0), 1, -1)[:, None]
    P, N, T, C = mesh.parts.setdefault("mp_kit_piode", ([], [], [], []))
    P.extend(tri)
    N.extend(np.repeat(n[:, None], 3, 1))
    T.extend(np.asarray(roof_uvs(tri, 3.0), float).reshape(-1, 3, 2))
    C.extend(np.repeat(np.where(steep, 0.5, 0.86)[:, None, None] * np.array([1, 1, 1, 0.0]) + np.array([0, 0, 0, 1.0]), 3, 1))


def floor(m, F, pts, z, col=DAMP, mat=WALL):
    """A flat piece of masonry (world points) at height z."""
    u, v = F.uv(np.c_[np.asarray(pts, float), np.zeros(len(pts))])
    m.poly_flat(mat, np.c_[u, v], z, True, col, TILE[mat])


def roof(b, P, over=None, mat="mp_kit_piode", tile=3.0, col=(214, 212, 208), thick=0.14):
    """A slab of stone tiles over four world corners [(x, y, z)], the first two along the eaves; its underside and edges."""
    P = [np.asarray(p, float) for p in P]
    n = np.cross(P[1] - P[0], P[3] - P[0])
    n = n / np.linalg.norm(n) * (1 if n[2] > 0 else -1)
    e = (P[1] - P[0]) / np.linalg.norm(P[1] - P[0])
    s = np.cross(n, e)
    uv = [(float(p @ e) / tile, float(p @ s) / tile) for p in P]
    b.d.quad(mat, P, n, uv, col)
    Q = [p - n * thick for p in P]
    b.d.quad(METAL, Q, -n, uv, (74, 56, 42))
    c = np.mean(P, 0)
    for i in range(4):
        j = (i + 1) % 4
        o = np.cross(P[j] - P[i], n)
        o = o if o @ (P[i] - c) > 0 else -o
        b.d.quad(METAL, [Q[i], Q[j], P[j], P[i]], o, [(0, 0), (1, 0), (1, 1), (0, 1)], (112, 110, 106))


def chimney(d, u, v, z0, z1, w=0.6):
    """A rubble chimney under a little gable of stone slabs."""
    h = w / 2
    d.box(LIME, u - h, u + h, v - h, v + h, z0, z1, GREY, LIME_TILE)
    for x in (-1, 1):
        d.box(LIME, u + x * h * 0.7 - 0.06, u + x * h * 0.7 + 0.06, v - h, v + h, z1, z1 + 0.32, GREY, LIME_TILE)
        d.face(STONE, (u + x * (h + 0.12), v - h - 0.1, z1 + 0.28), (u + x * (h + 0.12), v + h + 0.1, z1 + 0.28), (u, v + h + 0.1, z1 + 0.58), (u, v - h - 0.1, z1 + 0.58),
               (x * 0.7, 0, 0.7), (128, 126, 122), 2.0)
    d.box(METAL, u - h * 0.5, u + h * 0.5, v - h * 0.8, v + h * 0.8, z1, z1 + 0.28, (30, 28, 26))


def table(d, u, v, z, chairs=((0.0, 0.75), (0.0, -0.75)), col=(148, 142, 132)):
    """A café table with its iron chairs: chairs = offsets from its middle."""
    d.box(METAL, u - 0.45, u + 0.45, v - 0.35, v + 0.35, z + 0.71, z + 0.75, col)
    for a in (-0.38, 0.38):
        for c in (-0.28, 0.28):
            d.box(METAL, u + a - 0.02, u + a + 0.02, v + c - 0.02, v + c + 0.02, z, z + 0.71, (52, 52, 54), skip=("-z", "+z"))
    for a, c in chairs:
        x, y = u + a, v + c
        d.box(METAL, x - 0.22, x + 0.22, y - 0.22, y + 0.22, z + 0.43, z + 0.46, (60, 60, 62))
        for p in (-0.2, 0.2):
            for q in (-0.2, 0.2):
                d.box(METAL, x + p - 0.013, x + p + 0.013, y + q - 0.013, y + q + 0.013, z, z + 0.43, (60, 60, 62), skip=("-z", "+z"))
        s = np.sign(c) if abs(c) > abs(a) else 0
        t = np.sign(a) if not s else 0
        if s:
            d.box(METAL, x - 0.22, x + 0.22, y + s * 0.21 - 0.012, y + s * 0.21 + 0.012, z + 0.55, z + 0.86, (60, 60, 62))
        else:
            d.box(METAL, x + t * 0.21 - 0.012, x + t * 0.21 + 0.012, y - 0.22, y + 0.22, z + 0.55, z + 0.86, (60, 60, 62))


def flood(d, u, v, z, h=4.2, turn=1):
    """A pole with two floodlights."""
    W = d.F.W
    d.tube(METAL, [W(u, v, z - 0.3), W(u, v, z + h)], 0.05, (92, 96, 98), k=6)
    d.box(METAL, u - 0.55, u + 0.55, v - 0.03, v + 0.03, z + h, z + h + 0.06, (92, 96, 98))
    for s in (-1, 1):
        d.box(METAL, u + s * 0.35 - 0.2, u + s * 0.35 + 0.2, v + turn * 0.03, v + turn * 0.2, z + h + 0.05, z + h + 0.38, (70, 72, 74))


# ------------------------------------------------------------------ pictures
def clouds(rng, n, ky, kx):
    """Smooth noise of ky x kx cells over n x n pixels, -0.5..0.5, without a seam when it is tiled."""
    a = np.pad(rng.random((ky, kx)).astype(np.float32), 2, mode="wrap")
    my, mx = 2 * n // ky + 1, 2 * n // kx + 1
    big = Image.fromarray(a).resize((round(a.shape[1] * n / kx), round(a.shape[0] * n / ky)), Image.BICUBIC)
    return np.asarray(big)[my:my + n, mx:mx + n] - 0.5


def courses(rng, n=1024, rows=46, cols=18, limewash=0.0):
    """WALL_TILE m of gneiss rubble as it is laid here: flat, uneven stones 5 to 18 cm high and 15 to 50 cm long, grey with
    rusty and dark ones between; the joints are shadow and a little lime. -> (colour, normal map)"""
    up = lambda k, a, kx=None: clouds(rng, n, k, kx or k) * a
    ch, cw = n / rows, n / cols
    jx, jy = rng.uniform(-0.45, 0.45, (2, rows, cols))
    big = rng.uniform(0.75, 1.5, (rows, cols))               # some stones take the room of their neighbours
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    X, Y = xx + up(60, 13) + up(170, 5), yy + up(24, 11) + up(90, 6) + up(200, 3)
    ci, ri = np.floor(X / cw).astype(int), np.floor(Y / ch).astype(int)
    d1 = np.full((n, n), 1e9, np.float32)
    d2, key = d1.copy(), np.zeros((n, n), np.int32)
    for dy in (-2, -1, 0, 1, 2):
        for dx in (-1, 0, 1):
            r, c = (ri + dy) % rows, (ci + dx) % cols
            px, py = (ci + dx + 0.5 + jx[r, c] + 0.5 * (r % 2)) * cw, (ri + dy + 0.5 + jy[r, c]) * ch
            ax, ay = np.abs(X - px) / big[r, c], np.abs(Y - py) * 3.0 / big[r, c]
            q = (ax ** 3 + ay ** 3) ** (1 / 3)               # between a lozenge and a box: flat stones with blunt ends
            new = q < d1
            d2 = np.where(new, d1, np.minimum(d2, q))
            key = np.where(new, r * cols + c, key)
            d1 = np.minimum(d1, q)
    edge = d2 - d1
    r = np.clip((edge - 1.5) / 7.0, 0, 1)
    pal = np.array([(150, 148, 142), (134, 133, 130), (166, 161, 150), (118, 118, 118), (152, 142, 126), (134, 118, 102), (172, 170, 163), (100, 102, 104)], np.float32)
    pw = np.array([5, 5, 4, 3, 2.4, 1.0, 2, 1.8])
    col = pal[rng.choice(len(pal), rows * cols, p=pw / pw.sum())] * rng.uniform(0.86, 1.12, (rows * cols, 1)).astype(np.float32)
    tone = rng.random(rows * cols).astype(np.float32)
    fine = up(256, 26, 90) + up(70, 22) + up(120, 16, 40) + rng.normal(0, 6, (n, n))
    im = col[key] * (0.36 + 0.64 * r[..., None] ** 0.7) * (1 + fine[..., None] / 150) * (1 + up(5, 0.18)[..., None])
    lime = np.clip((1 - r) * np.clip(up(9, 1.4) + 0.35, 0, 1) * 0.55 + np.clip(up(7, 1.0) + up(26, 0.7) - 0.4, 0, 0.35), 0, 0.7)[..., None]
    im = im * (1 - lime) + np.array([186, 180, 166], np.float32) * lime
    if limewash:                                             # what is left of the wash: it lies in the joints and over most stones
        w = np.clip((up(6, 1.0) + up(19, 0.9) + up(60, 0.8) + limewash - 0.35 * r + (tone[key] - 0.5) * 0.8) * 1.3, 0, 0.88)[..., None]
        im = im * (1 - w) + (np.array([194, 190, 180], np.float32) + fine[..., None] * 0.6 + 34 * up(9, 1.0)[..., None]) * w
    hgt = r ** 0.6 * (0.7 + 0.5 * rng.random(rows * cols).astype(np.float32)[key]) + fine / 160
    return Image.fromarray(np.clip(im * 1.12, 0, 255).astype(np.uint8)), Image.fromarray(bld_textures.normal_map(hgt * 2.2, 1.0))


def slabs(rng, n=512):
    """3 m of roof slabs of gneiss (piode) in overlapping rows, rows down."""
    im = np.zeros((n, n, 3), np.float32)
    rows = 14
    for i in range(rows):
        y0, y1 = n * i // rows, n * (i + 1) // rows
        w = rng.uniform(0.6, 1.6, 9)
        xs = np.round(np.cumsum(np.r_[0, w]) / w.sum() * n).astype(int)
        off = int(rng.integers(0, n))
        for x0, x1 in zip(xs[:-1], xs[1:]):
            s = rng.uniform(112, 168)
            c = np.array([s, s - 1, s - 5 + rng.uniform(-6, 4)])
            X = (np.arange(x0, x1) + off) % n
            im[y0:y1, X] = c
            im[y0:y1, X[:2]] *= 0.55
        im[y1 - 4:y1] *= 0.42
        im[y0:y0 + 3] *= 0.8
    im += rng.normal(0, 7, (n, n, 1))
    return Image.fromarray(np.clip(im, 0, 255).astype(np.uint8))


def planks(rng, n=256):
    """1 m of weathered boards, upright; vertex coloured."""
    yy, xx = np.mgrid[0:n, 0:n]
    s = 206 + (rng.random(8)[xx * 8 // n] - 0.5) * 44 + np.repeat(rng.normal(0, 8, (1, n)), n, 0) + rng.normal(0, 5, (n, n))
    s = np.where(xx % (n // 8) < 3, s * 0.45, s)
    return Image.fromarray(np.clip(np.repeat(s[..., None], 3, -1), 0, 255).astype(np.uint8))


def pane(w, h, rng, bars=2, frame=(66, 50, 40)):
    return fc.window(w, h, rng, frame=frame, bars=bars, curtain=False, sky=58)


def board_door(w, h, col=(92, 62, 42), studs=True):
    """A door of upright boards with iron bands."""
    im = Image.new("RGBA", (w, h), col + (255,))
    d = ImageDraw.Draw(im)
    for x in range(0, w, max(8, w // 7)):
        d.line([(x, 0), (x, h)], fill=tuple(int(c * 0.55) for c in col), width=3)
    for y in (0.18, 0.5, 0.82):
        d.rectangle([0, h * y - 4, w, h * y + 4], fill=(44, 40, 38))
        for x in range(8, w, 22) if studs else ():
            d.ellipse([x - 3, h * y - 3, x + 3, h * y + 3], fill=(92, 88, 84))
    return im




def base_cells(A, rng):
    A.put("f_pietra", pane(110, 150, rng))
    A.put("f_alta", pane(110, 200, rng, 3))
    A.put("f_luce", pane(110, 150, rng, 2, frame=(200, 200, 196)))
    A.put("buio", Image.new("RGBA", (64, 64), (24, 23, 23, 255)))
    A.put("portone", board_door(180, 300))
    A.put("ferro", fc.ironwork())


def files(rng):
    (muro, muro_nm), (washed, washed_nm) = courses(rng), courses(rng, limewash=0.62)
    return {**fc.files(rng), "pietrame": washed, "pietrame_nm.normal": washed_nm, "muro": muro, "muro_nm.normal": muro_nm, "piode": slabs(rng), "legno": planks(rng)}


def materials(group, rel):
    t = lambda k: f"/levels/{LEVEL_NAME}/{rel}/t_{group}_{k}.png"
    m = lambda k, **kw: bng.material(f"mp_{group}_{k}", color_map=t(k), vert_color=True, extra=WALL_TWO_SIDED, **{"roughness": 0.95, "ground_type": "ASPHALT", **kw})
    return fc.materials(group, rel) + [m("pietrame", normal_map=t("pietrame_nm.normal")), m("muro", normal_map=t("muro_nm.normal")), m("piode", roughness=0.85), m("legno", ground_type="WOOD")]


def bars_door(w, h, rng):
    """An iron gate: upright bars on the dark of the passage."""
    im = Image.new("RGBA", (w, h), (30, 29, 28, 255))
    d = ImageDraw.Draw(im)
    for x in range(8, w, 18):
        d.line([(x, 0), (x, h)], fill=(96, 92, 88, 255), width=4)
    for y in range(20, h, 60):
        d.line([(0, y), (w, y)], fill=(96, 92, 88, 255), width=5)
    return im
