"""The gorge of the Verzasca at Lavertezzo (step "lavertezzo"): the pale banded gneiss and the green pools round the
Ponte dei Salti, from the two files lavertezzo_dati.py wrote. The rock is one surface of the survey's own points, dense
where it is rough (a right-angled triangulation of the 0.5 m grid), under swisstopo's orthophoto; at its edge it goes
under the ground of the level. The ground below is lowered and becomes Rock, the old river, the loose rocks and the
plants in the gorge go."""
import json
import os

import bng
import cdae
import numpy as np
import shapely
from config import LEVEL_NAME
from lavertezzo_dati import AREA, CELL, DATA, LENGTH, N, PICTURE, WIDTH, X0, Y0, along
from PIL import Image
from scipy import ndimage as ndi

GROUP = "lavertezzo_gola"
REL = f"art/shapes/{GROUP}"
ERROR = 0.09                                    # m: how far the rock may lie from the survey's points
RIM = 1.8                                       # m: over this it comes up from under the ground
SINK = 0.45
TILE = 128.0                                    # m: the squares the shapes are cut into
ROCK, CLIFF, WATER = "mp_lavertezzo_roccia", "mp_lavertezzo_parete", "mp_lavertezzo_acqua"
STEEP = 0.62                                    # the upward part of the normal under which a face is a cliff
BANDS = (6.0, 4.0)                              # m of one repeat of the cliffs' picture
GNEISS = 172.0                                  # its mean


# ------------------------------------------------------------------ the surface
def _corners(level, n):
    """The triangles (a, b, c: grid points as [x, y]) of one level of the right-angled triangulation of n x n cells;
    a-b is the long side."""
    T = np.array([[[0, 0], [n, n], [n, 0]], [[n, n], [0, 0], [0, n]]])
    for _ in range(level):
        T = split(T)
    return T


def split(T):
    a, b, c = T[:, 0], T[:, 1], T[:, 2]
    m = (a + b) // 2
    return np.concatenate([np.stack([c, a, m], 1), np.stack([b, c, m], 1)])


def errors(z, sharp, weight=1.0):
    """What each grid point would be off if it were left out, never less than that of the points that hang on it."""
    n = len(z) - 1
    top = 2 * int(np.log2(n)) - 1
    E = np.where(sharp, 1e6, 0.0)
    L = [_corners(0, n)]
    for _ in range(top):
        L.append(split(L[-1]))
    for lev in range(top, -1, -1):
        T = L[lev]
        a, b, c = T[:, 0], T[:, 1], T[:, 2]
        m = (a + b) // 2
        e = np.abs((z[a[:, 1], a[:, 0]] + z[b[:, 1], b[:, 0]]) / 2 - z[m[:, 1], m[:, 0]])
        if np.ndim(weight):
            e = e * weight[m[:, 1], m[:, 0]]
        if lev < top:
            l, r = (a + c) // 2, (b + c) // 2
            e = np.maximum(e, np.maximum(E[l[:, 1], l[:, 0]], E[r[:, 1], r[:, 0]]))
        np.maximum.at(E, (m[:, 1], m[:, 0]), e)
    return E


def triangulate(z, inside, err, weight=1.0):
    """(k, 3, 2) grid points [x, y] of the triangles over the cells of `inside`, turned up. weight: what a point's height counts
    (less than 1 on a cliff, whose heights jump: foroglio_cascata.py)."""
    edge = ndi.binary_dilation(inside) & ~ndi.binary_erosion(inside, iterations=2)
    E = errors(np.where(inside, z, 0.0), edge, weight)
    T, out = _corners(0, len(z) - 1), []
    while len(T):
        m = (T[:, 0] + T[:, 1]) // 2
        fine = np.abs(T[:, 0] - T[:, 1]).max(1) > 1
        cut = fine & (E[m[:, 1], m[:, 0]] > err)
        out.append(T[~cut])
        T = split(T[cut])
    T = np.concatenate(out)
    k = inside[T[..., 1], T[..., 0]].all(1)
    T = T[k]
    e1, e2 = T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]
    flip = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0] < 0
    T[flip] = T[flip][:, [0, 2, 1]]
    return T


class Gorge:
    """The rock as it stands in the level: z at the grid points, inside: which of them it has. Another place (foroglio_cascata.py)
    has its own AREA, square of the survey (its corner AT), materials and pictures."""
    AREA, AT = AREA, (X0, Y0)
    ROCK, CLIFF, WATER, STEEP, RIM = ROCK, CLIFF, WATER, STEEP, RIM
    weight = 1.0

    def __init__(self, ground):
        """ground(x, y): the level's own ground."""
        h, self.w = self.read()
        q = (np.arange(len(h)) + 0.5) * CELL
        self.X, self.Y = np.meshgrid(self.AT[0] + q, self.AT[1] + q)
        self.inside = shapely.contains_xy(self.AREA, self.X, self.Y) & (h > 0)
        self.d = ndi.distance_transform_edt(self.inside) * CELL
        t = np.clip(self.d / self.RIM, 0, 1)
        t = t * t * (3 - 2 * t)
        g = ground(self.X, self.Y)
        self.z = np.where(self.inside, h * t + (g - SINK) * (1 - t), g)

    @staticmethod
    def read():
        d = np.load(DATA)
        return d["h"] / 100.0, d["w"] / 100.0

    @staticmethod
    def along(x, y):
        return along(x, y)

    def at(self, x, y):
        """The height of the rock at level points, nan outside."""
        c = [(np.asarray(y) - self.AT[1]) / CELL - 0.5, (np.asarray(x) - self.AT[0]) / CELL - 0.5]
        z = ndi.map_coordinates(self.z, c, order=1)
        return np.where(ndi.map_coordinates(self.inside.astype(float), c, order=1) > 0.99, z, np.nan)

    def colour(self, x, y, z=None):
        """The colour of the orthophoto round level points over that of the cliffs' picture, without its deep shadows."""
        if not hasattr(self, "pic"):
            a = np.asarray(Image.open(PICTURE).resize((1024, 256), Image.BOX), float)
            self.pic = np.stack([ndi.gaussian_filter(a[..., c], 1.5) for c in range(3)], -1)
        u, v = along(x, y)
        h, w = self.pic.shape[:2]
        c = np.stack([ndi.map_coordinates(self.pic[..., k], [(1 - v) * h - 0.5, u * w - 0.5], order=1, mode="nearest") for k in range(3)], -1)
        m = c.mean(1, keepdims=True)
        grey = np.clip(m, 92, 190)
        c = grey * (0.5 + 0.5 * np.clip(c / np.maximum(m, 1), 0.85, 1.15))
        return np.clip(c * 1.04 / GNEISS, 0.3, 1.0)

    def meshes(self):
        """{shape name: (MeshBuilder, origin)}."""
        gy, gx = np.gradient(ndi.gaussian_filter(self.z, 0.7), CELL)
        nr = np.stack([-gx, -gy, np.ones_like(gx)], -1)
        nr /= np.linalg.norm(nr, axis=-1, keepdims=True)
        sy, sx = np.gradient(ndi.gaussian_filter(self.z, 1.8), CELL)
        smooth = np.stack([-sx, -sy, np.ones_like(sx)], -1)
        smooth /= np.linalg.norm(smooth, axis=-1, keepdims=True)
        out = {}
        wet = self.w > 0
        parts = [("roccia", self.ROCK, triangulate(self.z, self.inside, ERROR, self.weight), self.z, nr)]
        if wet.any():
            parts.append(("acqua", self.WATER, triangulate(self.w, wet & self.inside & (self.d > 0.6), 0.02), self.w, None))
        for kind, mat, T, z, nn in parts:
            c = T.mean(1) * CELL
            key = np.floor(c / TILE).astype(int)
            for k in sorted({tuple(x) for x in key}):
                t = T[(key == k).all(1)]
                mb, seen = bng.MeshBuilder(), []
                at = np.rint(t.mean(1)).astype(int)
                fn = smooth[at[:, 1], at[:, 0]]              # of the rock at large, or single faces speckle
                steep = (fn[:, 2] < self.STEEP) & (kind == "roccia")
                for use, q in ((mat, ~steep), (self.CLIFF + "x", steep & (np.abs(fn[:, 0]) > np.abs(fn[:, 1]))),
                               (self.CLIFF + "y", steep & (np.abs(fn[:, 0]) <= np.abs(fn[:, 1])))):
                    if not q.any():
                        continue
                    p, ix = np.unique(t[q].reshape(-1, 2), axis=0, return_inverse=True)
                    x, y = self.X[p[:, 1], p[:, 0]], self.Y[p[:, 1], p[:, 0]]
                    V = np.c_[x, y, z[p[:, 1], p[:, 0]]]
                    seen.append(V)
                    col = None
                    if kind == "acqua":
                        uv = np.c_[x, y] / 7.0
                    elif use == self.ROCK:
                        uv = np.stack(self.along(x, y), -1)
                    else:                                    # the beds dip a little downstream
                        side = y if use[-1] == "x" else x
                        uv = np.c_[side / BANDS[0], (V[:, 2] + 0.12 * (x - y)) / BANDS[1]]
                        col = np.c_[self.colour(x, y, V[:, 2]), np.ones(len(x))]
                    normals = nn[p[:, 1], p[:, 0]] if nn is not None else np.tile([0, 0, 1.0], (len(V), 1))
                    mb.add(use.rstrip("xy") if use != mat else use, V, uvs=uv, normals=normals, tris=ix.reshape(-1, 3), colors=col)
                V = np.concatenate(seen)
                o = np.array([*np.round(V[:, :2].mean(0)), round(float(V[:, 2].min()))])
                out[f"{kind}_{k[0]}_{k[1]}"] = (mb, o)
        return out


def materials():
    from rock_faces import PIECE_DETAIL
    t = f"/levels/{LEVEL_NAME}/{REL}/t_{GROUP}"
    detail = {"detailMap": PIECE_DETAIL + "b.data.png", "detailNormalMap": PIECE_DETAIL + "nm.normal.png", "detailBaseColorMapStrength": 0.35,
              "detailNormalMapStrength": 1.3, "detailScale": [round(LENGTH / 3.2), round(WIDTH / 3.2)]}
    rock = bng.material(ROCK, color_map=f"{t}_b.png", roughness=0.85, ground_type="ROCK", detail=detail)
    cliff = bng.material(CLIFF, color_map=f"{t}_parete.png", roughness=0.85, ground_type="ROCK", vert_color=True, detail={
        "detailNormalMap": PIECE_DETAIL + "nm.normal.png", "detailNormalMapStrength": 1.3, "detailScale": [2, 2]})
    water = bng.material(WATER, color_map=f"{t}_acqua.png", roughness=0.05, extra={
        "castShadows": False, "translucent": True, "translucentBlendOp": "LerpAlpha", "translucentZWrite": False})
    water["Stages"][0].update(baseColorFactor=[1.0, 1.0, 1.0, 0.5], opacityFactor=0.5)
    return [rock, cliff, water]


def gneiss(n=1024):
    """The cliffs' picture: thin beds of pale and dark gneiss with cracks between them, repeating on both sides."""
    rng = np.random.default_rng(47)
    bend = ndi.gaussian_filter(rng.random((n, n)), (60, 110), mode="wrap")
    bend = (bend - bend.mean()) / bend.std() * 9
    beds = np.zeros((n, n))
    for sy, sx, a in ((1.6, 60, 9), (5, 120, 13), (16, 220, 13), (45, 200, 8)):
        q = ndi.gaussian_filter(rng.random((n, n)), (sy, sx), mode="wrap")
        beds += a * (q - q.mean()) / q.std()
    crack = ndi.gaussian_filter(rng.random((n, n)), (1.2, 90), mode="wrap")
    crack = np.clip((np.percentile(crack, 6) - crack) / crack.std() * 3.0, 0, 1)
    y, x = np.mgrid[0:n, 0:n]
    at = [(y + bend) % n, x]
    beds, crack = (ndi.map_coordinates(q, at, order=1, mode="wrap") for q in (beds, crack))
    grain = ndi.gaussian_filter(rng.normal(0, 1, (n, n)), 0.8, mode="wrap") * 11
    v = GNEISS + beds * 0.9 + grain - 62 * ndi.gaussian_filter(crack, 0.7, mode="wrap")
    v += GNEISS - v.mean()
    warm = ndi.gaussian_filter(rng.random((n, n)), (12, 100), mode="wrap")
    warm = (warm - warm.mean()) / warm.std() * 3.5
    return Image.fromarray(np.clip(np.stack([v + warm, v, v - warm - 3], -1), 0, 255).astype(np.uint8))


def water_colour(n=256):
    """Emerald, a little uneven."""
    rng = np.random.default_rng(11)
    a = ndi.gaussian_filter(rng.random((n, n)), 9, mode="wrap")
    a = (a - a.mean()) / a.std()
    c = np.array([18, 112, 104])[None, None] + a[..., None] * np.array([4, 9, 8])
    return Image.fromarray(np.clip(c, 0, 255).astype(np.uint8))


# ------------------------------------------------------------------ the level
def ground_of(ter, at=(X0, Y0), n=N):
    r, c, X, Y, H = ter.window((at[0] - 6, at[1] - 6, at[0] + n * CELL + 8, at[1] + n * CELL + 8))
    H = H.copy()
    return lambda x, y: ndi.map_coordinates(H, [(np.asarray(y) - Y[0, 0]) / ter.sq, (np.asarray(x) - X[0, 0]) / ter.sq], order=1, mode="nearest")


def lower(ter, gorge):
    """The ground under the rock goes down, its paint becomes Rock. Returns the vertices changed."""
    r, c, X, Y, H = ter.window(gorge.AREA.bounds)
    k = int(round(ter.sq / CELL))
    low = ndi.minimum_filter(np.where(gorge.inside, gorge.z, 1e4), size=2 * k + 1)
    j, i = np.rint((Y - gorge.AT[1]) / CELL - 0.5).astype(int), np.rint((X - gorge.AT[0]) / CELL - 0.5).astype(int)
    d, new = gorge.d[j, i], low[j, i] - 0.3
    down = (d > 0.4) & (new < H)
    q = np.round((np.where(down, new, H) - ter.z0) / ter.maxh * 65535).clip(0, 65535).astype("<u2")
    ter.q[r, c] = np.where(down, q, ter.q[r, c])
    if "Rock" in ter.names:
        ter.lay[r, c] = np.where(d > 0.4, ter.names.index("Rock"), ter.lay[r, c])
    return int(down.sum())


def old_river(zi, lv, area=AREA, near=(-3000.0, 29650.0)):
    """{file: bytes} of the level's river without what lies in the gorge."""
    import da_renato as dr
    from perf_joints import drop
    f = f"{lv}/main/MissionGroup/level_objects/Water/items.level.json"
    new, n = {}, 0
    if f not in zi.NameToInfo:
        return new, n
    area = area.buffer(1.0)
    for o in [json.loads(s) for s in zi.read(f).decode("utf-8").splitlines() if s.strip()]:
        sn, pos = o.get("shapeName", "").lstrip("/"), np.asarray(o.get("position", [0, 0, 0]), float)
        if o.get("class") != "TSStatic" or "/water/" not in sn or sn not in zi.NameToInfo or np.hypot(*(pos[:2] - near)) > 900:
            continue
        cut = lambda c: shapely.contains_xy(area, c[..., 0], c[..., 1])
        if sn.endswith(".dae"):
            s, k, _ = dr.rewrite_dae(zi.read(sn).decode("utf-8"), pos, cut)
            data = s.encode("utf-8")
        else:
            d, k = cdae.decode(zi.read(sn)), 0
            for i, m in enumerate(d["meshes"]):
                if m["type"] != 0:
                    continue
                a = cdae.mesh_arrays(m)
                gone = cut(a["verts"][np.asarray(a["indices"]).reshape(-1, 3)].mean(1) + pos)
                k += int(gone.sum())
                if gone.all():
                    d["meshes"][i] = {"type": 4}
                elif gone.any():
                    drop(m, gone)
            data = cdae.encode_raw(d) if k else b""
        if k:
            new[sn] = data
            n += k
    return new, n


def plants(zi, lv, gorge):
    """The loose rocks of the gorge go, and the plants but those on its banks, which stand on the new ground."""
    new, gone, kept = {}, 0, 0
    for f in zi.namelist():
        if not (f.startswith(f"{lv}/forest/") and f.endswith(".forest4.json")):
            continue
        L = [s for s in zi.read(f).decode("utf-8").splitlines() if s.strip()]
        if not L:
            continue
        P = np.array([json.loads(s)["pos"] for s in L], float).reshape(-1, 3)
        k = shapely.contains_xy(AREA, P[:, 0], P[:, 1])
        if not k.any():
            continue
        rock = os.path.basename(f).startswith("italy_rockface")
        out = []
        for i, s in enumerate(L):
            if not k[i]:
                out.append(s)
                continue
            x, y = P[i, :2]
            z = float(gorge.at([x], [y])[0])
            d = AREA.boundary.distance(shapely.Point(x, y))
            if rock or d > 5.0 or np.isnan(z) or wet(gorge, x, y):
                gone += 1
                continue
            o = json.loads(s)
            if d > 0.6:
                o["pos"][2] = round(z - 0.08, 3)
            kept += 1
            out.append(json.dumps(o, separators=(",", ":")))
        new[f] = "".join(s + "\n" for s in out).encode("utf-8")
    return new, gone, kept


def wet(gorge, x, y):
    j, i = int((y - Y0) / CELL - 0.5), int((x - X0) / CELL - 0.5)
    return bool((gorge.w[max(j - 1, 0):j + 3, max(i - 1, 0):i + 3] > 0).any())


def gorge_in(root):
    """The gorge in the level at root; returns its report."""
    import io
    import tempfile

    import stazione_ponte_tresa as spt
    from cadenazzo_strada import write
    zi, lv = bng.LevelFiles(root), f"levels/{LEVEL_NAME}"
    ter = spt.Terrain(zi, lv)
    g = Gorge(ground_of(ter))
    rep = {"ground": lower(ter, g)}
    new, rep["old_river"] = old_river(zi, lv)
    more, rep["plants_out"], rep["plants_kept"] = plants(zi, lv, g)
    new.update(more)
    new[ter.name] = bytes(ter.data)
    items = []
    with tempfile.TemporaryDirectory() as tmp:
        for name, (mb, o) in g.meshes().items():
            p = os.path.join(tmp, name + ".dae")
            mb.write_dae(p, name=name, origin=o, detail=2)
            new[f"{lv}/{REL}/{name}.dae"] = open(p, "rb").read()
            rep.setdefault("triangles", {})[name] = mb.triangle_count()
            row = bng.tsstatic(f"/{lv}/{REL}/{name}.dae", o, collision=name.startswith("roccia"))
            row["__parent"] = GROUP
            items.append(row)
        p = os.path.join(tmp, "m.json")
        bng.write_materials(p, materials())
        new[f"{lv}/{REL}/{GROUP}.materials.json"] = open(p, "rb").read()
    for key, im in (("b", Image.open(PICTURE)), ("parete", gneiss()), ("acqua", water_colour())):
        b = io.BytesIO()
        im.save(b, "PNG")
        new[f"{lv}/{REL}/t_{GROUP}_{key}.png"] = b.getvalue()
    props = f"{lv}/main/MissionGroup/props/items.level.json"
    rows = [json.loads(s) for s in zi.read(props).decode("utf-8").splitlines() if s.strip()]
    if GROUP not in {x.get("name") for x in rows}:
        rows.append({"name": GROUP, "class": "SimGroup", "persistentId": bng.pid(), "__parent": "props"})
        new[props] = ("\n".join(json.dumps(x, separators=(",", ":")) for x in rows) + "\n").encode("utf-8")
    new[f"{lv}/main/MissionGroup/props/{GROUP}/items.level.json"] = ("\n".join(json.dumps(o, separators=(",", ":")) for o in items) + "\n").encode("utf-8")
    write(zi, new)
    print("lavertezzo: gorge", rep, flush=True)
    return rep
