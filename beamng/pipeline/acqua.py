"""Real water in the lakes and rivers of a finished level (2026-12-28; michi: "non era neanche acqua, potevi andarci dentro").

What was wrong, measured on the finished Malcantone and on ti_0_0:
- the lake's WaterBlocks were 1 m high (water.py THICK). The surface of a WaterBlock is its position, its height only says how far the
  water reaches, half of it down: 0.5 m. 99.9 % of the lake is deeper, 6 m for the most part: a car fell through a skin of water into
  air and drove away on the bed, a camera under the surface saw no water;
- the rivers were sheets of a see-through material, nothing a car can feel;
- small lakes (Muzzano, Origlio, ponds) had no water at all: water.build fills only the largest one of a zone.

What this step does:
1. lakes: every WaterBlock reaches UNDER m under the deepest ground of its lake (blocks_down);
2. small lakes and ponds: a bed and WaterBlocks (gottardo_laghi.lakes, over the whole level) where none lie yet;
3. river beds without a sheet (dry_beds): rivers.py left the water out wherever a rectangle of the lake's blocks passes, also far over the
   lake's level (the last kilometre of the Magliasina and of the Vedeggio), and the survey stops at the border (the Tresa);
   rivers at least RIVER_W m wide: the game's own class River (flowing water, with buoyancy and current) along the middle of the old
   sheet, as wide as the ground leaves it (Stem, sections); the sheet under it goes, and stays where no River fits: narrow brooks,
   steep torrents, side pools;
4. the beds of those rivers go down with the distance from the bank (deepen), not at roads and bridges nor in the places built by hand.

The rivers are found in the level itself (the sheets of rivers.py), so the step needs none of the survey's data. A finishing step of
build_level.py (FINISH), and the last one of swap_buildings.py on a finished level ("ti_1_3 steps=acqua"); alone:
python acqua.py LEVELROOT [--report x.json]. A second run finds the rivers of the first and does nothing.
"""
import argparse, glob, json, math, os, time
import numpy as np
import shapely
from scipy import ndimage as ndi
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree
import bng
import cdae
import stazione_ponte_tresa as spt
from config import LEVEL_NAME, ZONE
from gottardo_laghi import LONG, STILL_AREA, bodies, still, whole

UNDER = 2.0              # m of water under the deepest ground of a lake
DEEPEST = 60.0           # m: ground further down than this is a fault of the terrain, not a bed
NAME = "Fiume"
POND = "Laghetto"
CELL = 1.0               # m of the raster the rivers are found on
RIVER_W = 4.0            # m, width of a stretch to become a River
RIVER_W_ZONE = 6.0       # m, in the zones of the Ticino: their Rivers all stand in the one base scene
BEDS = ("Gravel", "Mud")
HOLLOW, HOLLOW_R = 0.6, 13        # m a bed lies under its surroundings, vertices to look round
BESIDE = 20.0            # m
GAP, WIDE = 45.0, 5.0    # m
LOW_R = 2                # vertices: the water of a dry bed lies OVER m on the lowest ground this near (rivers.py)
OVER = 0.12
STEM_MIN = 60.0          # m, shorter stretches stay sheets
STEEP = 0.12             # slope over which a torrent stays a sheet (it follows the stones)
STEP = 4.0               # m between the cross-sections
BANK = 2.5               # m past the old sheet the water may reach, up to the ground
MARGIN = 0.4             # m the ribbon goes into the bank
ARMS = 80                # of one piece of water
LIFT = 0.6               # m the ground of a bed may stand over its water and still be dug
PIECE = 600.0            # m, longest River
DEPTH0, DEPTH_K = 0.35, 0.12     # m of water at the bank, and more per metre from it
BRIDGE = 9.0             # m round the middle of a road where the bed stays
CLIMB, SPILL = 0.7, 0.6  # m: the ground of the way off the falling water; the water over its bank
PLACE = 5e5              # m2 of a box of zone_steps.PLACES that names a place
SCREE = 0.3              # slope of the ground (over 30 m) where gravel is no bed
POOL_HALF = 20.0         # m, half width from which a flat patch under a sheet is a lake
VOLUME = 0.5             # m of water under the lowest bed

LOOK = {
    "baseColor": [52, 82, 74, 255], "clarity": 0.45, "depthGradientMax": 4, "waterFogDensity": 0.7, "wetDepth": 0.3, "wetDarkening": 0.35,
    "fresnelBias": 0.10, "fresnelPower": 6, "reflectivity": 0.5, "specularPower": 200, "fullReflect": False,
    "overallRippleMagnitude": 0.6, "overallWaveMagnitude": 0.0, "overallFoamOpacity": 0.25,
    "Ripples (texture animation)": [{"rippleDir": [0, 1], "rippleMagnitude": 0.5, "rippleSpeed": 0.05, "rippleTexScale": [9, 9]},
                                    {"rippleDir": [0.2, 1], "rippleMagnitude": 0.4, "rippleSpeed": 0.09, "rippleTexScale": [4, 4]},
                                    {"rippleDir": [-0.2, 1], "rippleMagnitude": 0.3, "rippleSpeed": 0.12, "rippleTexScale": [1.7, 1.7]}],
}
FROM_LAKE = ("cubemap", "depthGradientTex", "foamTex", "rippleTex")
TEXTURES = {"cubemap": "cubemap_italy_reflection",
            "depthGradientTex": "/assets/materials/tileable/water/depthcolor_ramp/depthcolor_ramp_italy_muddy_b.png",
            "foamTex": "/assets/materials/tileable/water/water_effects/foam2_b.color.dds",
            "rippleTex": "/assets/materials/tileable/water/water_effects/ripple_nm.normal.dds"}


# ------------------------------------------------------------------ the level
def items_file(root):
    return os.path.join(root, "levels", LEVEL_NAME, "main", "MissionGroup", "level_objects", "Water", "items.level.json")


def water_group(path):
    """The group Water in the scene of a zone that has none (no lake, no river sheet)."""
    if os.path.exists(path):
        return
    up = os.path.join(os.path.dirname(os.path.dirname(path)), "items.level.json")
    with open(up, encoding="utf-8") as f:
        rows = f.read()
    if '"name":"Water"' not in rows:
        put(up, (rows.rstrip("\n") + "\n" + json.dumps({"name": "Water", "class": "SimGroup", "persistentId": bng.pid(), "__parent": "level_objects"},
                                                        separators=(",", ":")) + "\n").lstrip("\n").encode("utf-8"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    put(path, b"")


def rows_of(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(s) for s in f if s.strip()]


def put(path, data):
    """A new file in the place of the old one: the level may be a hard-linked copy."""
    with open(path + ".tmp", "wb") as f:
        f.write(data)
    os.replace(path + ".tmp", path)


class Ground:
    """The heights of the terrain, read and written in windows."""

    def __init__(self, ter):
        self.t = ter

    def at(self, x, y):
        t = self.t
        fx = np.clip((np.asarray(x, float) - t.x0) / t.sq, 0, t.n - 1.001)
        fy = np.clip((np.asarray(y, float) - t.y0) / t.sq, 0, t.n - 1.001)
        c, r = fx.astype(int), fy.astype(int)
        a, b = fx - c, fy - r
        q = lambda i, j: t.q[i, j].astype(np.float64)
        h = (q(r, c) * (1 - a) + q(r, c + 1) * a) * (1 - b) + (q(r + 1, c) * (1 - a) + q(r + 1, c + 1) * a) * b
        return h / 65535.0 * t.maxh + t.z0


# ------------------------------------------------------------------ 1. the lakes
def blocks_down(rows, ter):
    """The height of every WaterBlock so that its water reaches the bed. Returns the number changed."""
    blocks = [o for o in rows if o.get("class") == "WaterBlock"]
    deep = {}
    for o in blocks:
        (x, y, z), (sx, sy, _) = o["position"], o["scale"]
        x0, y0, x1, y1 = max(x - sx / 2, ter.x0), max(y - sy / 2, ter.y0), min(x + sx / 2, ter.x0 + ter.n * ter.sq), min(y + sy / 2, ter.y0 + ter.n * ter.sq)
        k = round(z, 1)
        deep.setdefault(k, 6.0)
        if x1 > x0 and y1 > y0:
            q = ter.q[int((y0 - ter.y0) / ter.sq):int(math.ceil((y1 - ter.y0) / ter.sq)) + 1,
                      int((x0 - ter.x0) / ter.sq):int(math.ceil((x1 - ter.x0) / ter.sq)) + 1]
            if q.size:
                deep[k] = max(deep[k], min(z - (float(q.min()) / 65535.0 * ter.maxh + ter.z0), DEEPEST))
    n = 0
    for o in blocks:
        high = round(2 * (deep[round(o["position"][2], 1)] + UNDER), 1)
        if o["scale"][2] < high:
            o["scale"] = [o["scale"][0], o["scale"][1], high]
            n += 1
    return n


# ------------------------------------------------------------------ 3. the rivers
class Sheets:
    """The old river sheets of the level: their shapes, and all their triangles in level metres."""

    def __init__(self, root, rows):
        self.items, self.tris = [], []
        for o in rows:
            s = o.get("shapeName", "")
            p = os.path.join(root, *s.lstrip("/").split("/"))
            if o.get("class") != "TSStatic" or "/shapes/water/river" not in s or not s.endswith(".cdae") or not os.path.exists(p):
                continue
            d, pos = cdae.read(p), np.asarray(o["position"], float)
            fin = [a["verts"][a["indices"].astype(np.int64).reshape(-1, 3)] + pos for a in map(cdae.mesh_arrays, cdae.finest_meshes(d))
                   if len(a["indices"])]
            if fin:
                self.items.append((o, p, d, pos))
                self.tris += fin
        self.tris = np.concatenate(self.tris) if self.tris else np.zeros((0, 3, 3))

    def cut(self, area):
        """The sheets without what lies in area (a prepared polygon). Returns (shapes gone, m2 gone)."""
        from perf_joints import drop
        gone_ids, m2 = set(), 0.0
        for o, p, d, pos in self.items:
            n = left = 0
            fin = {id(m) for m in cdae.finest_meshes(d)}
            for k, m in enumerate(d["meshes"]):
                if m["type"] != 0 or not m["verts"][0]:
                    continue
                a = cdae.mesh_arrays(m)
                T = a["verts"][a["indices"].astype(np.int64).reshape(-1, 3)] + pos
                c = T.mean(1)
                gone = shapely.contains_xy(area, c[:, 0], c[:, 1])
                m2 += float(plan_area(T[gone]).sum()) if id(m) in fin else 0.0
                n += int(gone.sum())
                left += int((~gone).sum())
                if gone.all():
                    d["meshes"][k] = {"type": 4}
                elif gone.any():
                    drop(m, gone)
            if n and left:
                put(p, cdae.encode_raw(d))
            elif n:
                os.remove(p)
                gone_ids.add(id(o))
        return gone_ids, m2


def plan_area(T):
    a, b = T[:, 1, :2] - T[:, 0, :2], T[:, 2, :2] - T[:, 0, :2]
    return 0.5 * np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0])


def dry_beds(ter, sheets, rows):
    """(points (n, 3) on the water, one a vertex) of the river beds that have none: ground of BEDS in a hollow, joined to a sheet, or a
    long flat patch of Mud (the Tresa on the Italian side), over the lakes' level where a lake is."""
    H = ter.q.astype(np.float32) * np.float32(ter.maxh / 65535.0) + np.float32(ter.z0)
    n = ter.n
    bed = np.isin(ter.lay, [ter.names.index(b) for b in BEDS if b in ter.names])
    if "Gravel" in ter.names:                                # neither a lake with a gravel bottom nor the scree of a mountain side
        gravel = ter.lay == ter.names.index("Gravel")
        bed &= ~still(H, gravel, ter.sq)
        S = ndi.uniform_filter(H[::2, ::2], 11)
        steep = np.hypot(*np.gradient(S, 2 * ter.sq)) > SCREE
        bed &= ~(gravel & steep.repeat(2, 0).repeat(2, 1)[:n, :n])
        del gravel, S, steep
    lake = np.zeros((n, n), bool)
    for o in rows:
        if o.get("class") == "WaterBlock":
            (x, y, z), (sx, sy, _) = o["position"], o["scale"]
            r0, r1 = (int(np.clip((v - ter.y0) / ter.sq, 0, n)) for v in (y - sy / 2, y + sy / 2))
            c0, c1 = (int(np.clip((v - ter.x0) / ter.sq, 0, n)) for v in (x - sx / 2, x + sx / 2))
            bed[r0:r1 + 1, c0:c1 + 1] &= H[r0:r1 + 1, c0:c1 + 1] > z + 0.05
            lake[r0:r1 + 1, c0:c1 + 1] |= H[r0:r1 + 1, c0:c1 + 1] < z - 0.05
    wet = np.zeros((n, n), bool)
    if len(sheets.tris):
        P = np.concatenate([sheets.tris.mean(1), sheets.tris.reshape(-1, 3)])
        i, j = np.round((P[:, 1] - ter.y0) / ter.sq).astype(int), np.round((P[:, 0] - ter.x0) / ter.sq).astype(int)
        k = (i >= 0) & (j >= 0) & (i < n) & (j < n)
        wet[i[k], j[k]] = True
        wet = ndi.binary_dilation(wet)
    size = 2 * HOLLOW_R + 1
    rim = ndi.minimum_filter(ndi.maximum_filter(H, size), size)          # a hollow narrower than size filled up
    bed &= (rim - H > HOLLOW) & ~wet
    del rim
    bed = ndi.binary_closing(bed, iterations=1) & ~wet
    if len(sheets.tris):                                     # beside a sheet: a gravel bank, unless it lies as low as the water
        W = sheets.tris.mean(1)
        i, j = np.nonzero(bed & ndi.binary_dilation(wet, iterations=int(BESIDE / ter.sq)))
        far, k = cKDTree(W[:, :2]).query(np.column_stack([ter.x0 + j * ter.sq, ter.y0 + i * ter.sq]), distance_upper_bound=BESIDE)
        hit = np.isfinite(far)
        bank = np.zeros(len(i), bool)
        bank[hit] = H[i[hit], j[hit]] > W[k[hit], 2] + 0.15
        bed[i[bank], j[bank]] = False
        bed = ndi.binary_opening(bed, iterations=1)
    lab, m = ndi.label(bed, np.ones((3, 3)))
    if not m:
        return np.zeros((0, 3))
    area = np.bincount(lab.ravel()) * ter.sq ** 2
    mud = ter.lay == ter.names.index("Mud")
    sls = ndi.find_objects(lab)
    big = [i for i in range(1, m + 1) if area[i] >= STEM_MIN * RIVER_W]
    half = np.zeros(m + 1)
    for i in big:
        half[i] = float(ndi.distance_transform_edt(np.pad(lab[sls[i - 1]] == i, 1)).max()) * ter.sq
    # joined to a sheet or a lake, or to a bed that is; a wide one also across a bridge (GAP), a narrow one could be a track or a railway
    joined = np.zeros(m + 1, bool)
    seen = wet | lake
    del lake
    while True:
        new = []
        for i in big:
            if not joined[i]:
                g = int((GAP if half[i] >= WIDE else 4.5) / ter.sq)
                at = tuple(slice(max(q.start - g, 0), q.stop + g) for q in sls[i - 1])
                if (ndi.distance_transform_edt(lab[at] != i)[seen[at]] <= g).any():
                    new.append(i)
        if not new:
            break
        for i in new:
            joined[i] = True
            seen[sls[i - 1]] |= lab[sls[i - 1]] == i
    del seen
    out = []
    for i in big:
        sl = sls[i - 1]
        at = tuple(slice(max(s.start - LOW_R - 3, 0), s.stop + LOW_R + 3) for s in sl)
        k = lab[at] == i
        muddy = mud[at][k].mean() > 0.6
        if muddy and area[i] / half[i] ** 2 < LONG and np.abs(H[at][k] - np.median(H[at][k])).mean() < 0.15:
            continue                                         # a lake: gottardo_laghi
        if not joined[i] and (area[i] / half[i] ** 2 < LONG or not muddy):
            continue
        z = ndi.gaussian_filter(ndi.minimum_filter(H[at], 2 * LOW_R + 1), 1.0) + OVER
        r, c = np.nonzero(k)
        out.append(np.column_stack([ter.x0 + (c + at[1].start) * ter.sq, ter.y0 + (r + at[0].start) * ter.sq, z[r, c]]))
    return np.concatenate(out) if out else np.zeros((0, 3))


def pools(ter, sheets):
    """The lakes a river sheet covers (Origlio, with its brooks), as one polygon, None without any: they get the water of a lake."""
    if not len(sheets.tris):
        return None
    found, (_, _, X, Y, _) = bodies(ter, whole(ter))
    c = sheets.tris.mean(1)
    size = plan_area(sheets.tris)
    out = []
    for w, _z, at in found:
        half = float(ndi.distance_transform_edt(np.pad(w, 1)).max())
        if w.sum() * ter.sq ** 2 < STILL_AREA or half * ter.sq < POOL_HALF or w.sum() / half ** 2 >= LONG:
            continue
        rows = []
        for i in np.flatnonzero(w.any(1)):                   # a box for each run of a row
            e = np.flatnonzero(np.diff(np.r_[0, w[i].astype(np.int8), 0]))
            x, y = X[at][i], Y[at][i, 0]
            rows += [(x[a] - ter.sq / 2, y - ter.sq / 2, x[b - 1] + ter.sq / 2, y + ter.sq / 2) for a, b in zip(e[::2], e[1::2])]
        p = shapely.union_all(shapely.box(*np.array(rows).T)).buffer(3.0)
        shapely.prepare(p)
        if size[shapely.contains_xy(p, c[:, 0], c[:, 1])].sum() > 0.3 * p.area:
            out.append(p)
    return shapely.union_all(out) if out else None


def raster(T, dots=(), sq=1.5):
    """(mask, x0, y0): the cells of CELL m the triangles and the squares round the dots cover, small gaps (the edges of the 128 m chunks)
    closed. Row 0 is south."""
    from rasterio import features
    from rasterio.transform import Affine
    V = np.concatenate([T.reshape(-1, 3), dots]) if len(dots) else T.reshape(-1, 3)
    x0, y0 = np.floor(V[:, :2].min(0)) - 4
    x1, y1 = np.ceil(V[:, :2].max(0)) + 4
    shape = int((y1 - y0) / CELL), int((x1 - x0) / CELL)
    polys = list(shapely.polygons(T[plan_area(T) > 1e-4][:, [0, 1, 2, 0], :2]))
    if len(dots):
        polys += list(shapely.box(dots[:, 0] - sq / 2, dots[:, 1] - sq / 2, dots[:, 0] + sq / 2, dots[:, 1] + sq / 2))
    m = features.rasterize(((p, 1) for p in polys), out_shape=shape, transform=Affine(CELL, 0, x0, 0, CELL, y0), dtype=np.uint8)
    return ndi.binary_closing(m > 0, iterations=2), x0, y0


def stems(mask):
    """The middle lines of one piece of water, as lists of (row, col): the longest way through it, then the arms. A way keeps to the
    middle, where the distance from the bank is greatest."""
    d = ndi.distance_transform_edt(np.pad(mask, 1))[1:-1, 1:-1]
    rr, cc = np.nonzero(mask)
    n = len(rr)
    num = np.full(mask.shape, -1, np.int64)
    num[rr, cc] = np.arange(n)
    I, J, W = [], [], []
    for dr, dc in ((0, 1), (1, 0), (1, 1), (1, -1)):
        r, c = rr + dr, cc + dc
        ok = (r < mask.shape[0]) & (c < mask.shape[1]) & (c >= 0)
        a = np.flatnonzero(ok)
        b = num[r[a], c[a]]
        a, b = a[b >= 0], b[b >= 0]
        big = max(float(d.max()), 1.0)
        w = math.hypot(dr, dc) * (1 + 8 * (1 - (d[rr[a], cc[a]] + d[rr[b], cc[b]]) / (2 * big)) ** 2)
        I.append(a), J.append(b), W.append(w)
    G = coo_matrix((np.concatenate(W), (np.concatenate(I), np.concatenate(J))), (n, n)).tocsr()

    def way(end, pred):
        out = [end]
        while pred[out[-1]] >= 0:
            out.append(int(pred[out[-1]]))
        return out[::-1]
    far = lambda s: np.where(np.isfinite(s), s, -1)
    a = int(np.argmax(far(dijkstra(G, False, 0))))
    s, pred = dijkstra(G, False, a, return_predecessors=True)
    main = way(int(np.argmax(far(s))), pred)
    out = [main]
    taken = list(main)
    for _ in range(ARMS):                                    # the arms: what lies far from the ways found so far
        s, pred, _ = dijkstra(G, False, taken, return_predecessors=True, min_only=True)
        end = int(np.argmax(far(s)))
        w = way(end, pred)
        k = w[0]
        clear = d[rr[k], cc[k]] * CELL
        if len(w) * CELL < STEM_MIN + clear:
            break
        out.append(w)
        taken += w
    lines = []
    for i, w in enumerate(out):                              # a way runs into a corner at its end: back to the middle
        e = d[rr[w], cc[w]]
        full, most = 0.7 * float(np.median(e)), int(2.0 * np.median(e)) + 1
        a = next((k for k in range(min(most, len(w) // 3)) if e[k] >= full), 0) if i == 0 else 0
        b = next((k for k in range(min(most, len(w) // 3)) if e[-1 - k] >= full), 0)
        P = np.column_stack([rr[w], cc[w]]).astype(float)[a:len(w) - b]
        for end in ((0, 1) if i == 0 else (1,)):             # and straight on to the end of the water
            Q = P[::-1] if end == 0 else P
            if len(Q) < 12:
                continue
            u = Q[-1] - Q[-min(len(Q), 12)]
            u /= max(np.hypot(*u), 1e-9)
            q = Q[-1] + u * np.arange(1, 2 * most + 2)[:, None]
            r, c = np.round(q).astype(int).T
            k = (r >= 0) & (c >= 0) & (r < mask.shape[0]) & (c < mask.shape[1])
            k[k] = mask[r[k], c[k]]
            Q = np.vstack([Q, q[:len(k) if k.all() else int(np.argmin(k))]])
            P = Q[::-1] if end == 0 else Q
        lines.append(P)
    return lines


def smooth(P, sigma):
    """The line P (n, 2) with points every STEP m, bends shorter than sigma metres rounded, its ends where they were."""
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    n = max(int(round(s[-1])), 2)
    t = np.linspace(0, s[-1], n + 1)
    Q = np.column_stack([np.interp(t, s, P[:, k]) for k in (0, 1)])
    ends = 2 * Q[0], 2 * Q[-1]
    k = min(int(3 * sigma), n)
    R = np.vstack([ends[0] - Q[k:0:-1], Q, ends[1] - Q[-2:-k - 2:-1]])
    R = ndi.gaussian_filter1d(R, sigma, axis=0)[k:k + n + 1]
    return R[np.unique(np.r_[np.arange(0, n, int(STEP)), n])]


def falling(z):
    """The non-increasing line nearest to z (pool adjacent violators): water never climbs."""
    out = []
    for v in z:
        out.append([v, 1])
        while len(out) > 1 and out[-2][0] < out[-1][0]:
            v2, n2 = out.pop()
            v1, n1 = out.pop()
            out.append([(v1 * n1 + v2 * n2) / (n1 + n2), n1 + n2])
    return np.concatenate([np.full(n, v) for v, n in out])


def valley(P, z):
    """The line cut at its lowest point: the longest way through a net of streams comes down one and climbs another."""
    q = ndi.gaussian_filter1d(ndi.median_filter(z, 5, mode="nearest"), 2, mode="nearest")
    k = int(np.argmin(q))
    if min(q[0], q[-1]) - q[k] < 0.4 or min(k, len(P) - 1 - k) < 5:
        return [(P, z)]
    return [(P[:k + 1], z[:k + 1]), (P[k:], z[k:])]


def sections(P, z, inside, ground, reach):
    """The water across the line at every point: (middle, width, share of it that is wet). It goes from the middle to where the ground
    comes out of the water, at most BANK m past the old sheet; a low field beyond the sheet stays dry."""
    t = np.gradient(P, axis=0)
    t /= np.maximum(np.linalg.norm(t, axis=1), 1e-9)[:, None]
    n = np.column_stack([-t[:, 1], t[:, 0]])
    r = np.arange(0, reach + BANK, 0.5)
    ends, wet = [], []
    for side in (1, -1):
        X = P[:, None, :] + side * n[:, None, :] * r[None, :, None]
        m = inside(X[..., 0], X[..., 1])
        g = ground(X[..., 0], X[..., 1])
        dry = ~m & (g > z[:, None] - 0.02)
        # the last cell of the sheet reached without crossing BANK m that are not of it
        gap = np.cumsum(~m, axis=1)
        last = np.zeros(len(P), int)
        for i in range(len(P)):
            k = np.flatnonzero(m[i])
            if len(k):
                q = np.flatnonzero(np.diff(k) > int(BANK / 0.5))
                last[i] = k[q[0]] if len(q) else k[-1]
        stop = np.array([next((j for j in range(last[i], min(last[i] + int(BANK / 0.5) + 1, len(r))) if dry[i, j]), -1) for i in range(len(P))])
        e = np.where(stop >= 0, r[np.maximum(stop, 0)] + MARGIN, r[last])
        ends.append(e)
        wet.append((((g < z[:, None] - 0.03) | (m & (g < z[:, None] + LIFT))) & (r[None] <= e[:, None])).sum(1))
    a, b = ends
    mid = P + n * ((a - b) / 2)[:, None]
    return mid, a + b, (wet[0] + wet[1]) * 0.5 / np.maximum(a + b, 0.5)


def spill(P, w, z, ground):
    """How far the water stands over the higher ground within 6 m of its edge, on the worse side."""
    t = np.gradient(P, axis=0)
    n = np.column_stack([-t[:, 1], t[:, 0]]) / np.maximum(np.linalg.norm(t, axis=1), 1e-9)[:, None]
    r = w[:, None] / 2 + np.arange(0, 7, 2.0)
    side = [z - ground(P[:, :1] + q * n[:, :1] * r, P[:, 1:] + q * n[:, 1:] * r).max(1) for q in (1, -1)]
    return np.maximum(np.maximum(*side), 0)


def even(v, k=5):
    """v without single jumps, then rounded: the bank of the ribbon runs calm."""
    k = min(k, len(v) if len(v) % 2 else len(v) - 1)
    return ndi.gaussian_filter1d(ndi.median_filter(v, size=max(k, 1), mode="nearest"), 1.0, mode="nearest")


def thin(P, w, z):
    """The numbers of the points that become nodes: closer in bends and falls, never closer than half the width."""
    keep, last = [0], 0
    for i in range(1, len(P) - 1):
        gap = np.hypot(*(P[i] - P[last]))
        line = P[last] + (P[min(i + 1, len(P) - 1)] - P[last]) * 0.5
        bent = np.hypot(*(P[(last + i) // 2] - line)) > 1.0
        fall = abs(z[i] - z[last]) > 0.5
        if gap >= max(0.5 * w[i], STEP) and (gap >= max(20.0, w[i]) or bent or fall):
            keep.append(i)
            last = i
    if len(keep) > 1 and np.hypot(*(P[-1] - P[keep[-1]])) < 0.4 * w[-1]:
        keep.pop()
    return keep + [len(P) - 1]


def ribbon(P, w):
    """The polygon of the water along the line."""
    t = np.gradient(P, axis=0)
    t /= np.maximum(np.linalg.norm(t, axis=1), 1e-9)[:, None]
    n = np.column_stack([-t[:, 1], t[:, 0]]) * (w / 2)[:, None]
    q = [shapely.convex_hull(shapely.multipoints(np.array([P[i] + n[i], P[i] - n[i], P[i + 1] + n[i + 1], P[i + 1] - n[i + 1]]))) for i in range(len(P) - 1)]
    return shapely.union_all(q)


def runs(ok, least):
    """[(first, last)] of the stretches where ok holds, gaps of two points filled."""
    ok = ndi.binary_closing(np.pad(ok, 3, mode="edge"), iterations=2)[3:-3] | ok
    lab, _ = ndi.label(ok)
    return [(s[0].start, s[0].stop - 1) for s in ndi.find_objects(lab) if s[0].stop - s[0].start >= least]


def rivers(sheets, ground, dots=(), least=RIVER_W):
    """([{P, w, z}] of the Rivers, flowing the way the points run; their area; m2 of water in the level; its raster). dots: the water of
    beds without a sheet; least: m of width."""
    T = sheets.tris
    if not len(T) and not len(dots):
        return [], shapely.Polygon(), 0.0, None
    mask, x0, y0 = raster(T, dots)
    V = np.concatenate([T.reshape(-1, 3), dots]) if len(dots) else T.reshape(-1, 3)
    near = cKDTree(V[:, :2])
    lab, n = ndi.label(mask, np.ones((3, 3)))
    size = np.bincount(lab.ravel())
    out = []

    def inside(x, y):
        i, j = ((y - y0) / CELL).astype(int), ((x - x0) / CELL).astype(int)
        k = (i >= 0) & (j >= 0) & (i < mask.shape[0]) & (j < mask.shape[1])
        return np.where(k, mask[np.clip(i, 0, mask.shape[0] - 1), np.clip(j, 0, mask.shape[1] - 1)], False)
    for i, sl in enumerate(ndi.find_objects(lab), 1):
        if size[i] * CELL ** 2 < STEM_MIN * least:
            continue
        m = lab[sl] == i
        wide = float(ndi.distance_transform_edt(np.pad(m, 1)).max()) * CELL
        if 2 * wide < least:
            continue
        ways = []
        for w in stems(m):
            P = np.column_stack([x0 + (w[:, 1] + sl[1].start + 0.5) * CELL, y0 + (w[:, 0] + sl[0].start + 0.5) * CELL])
            if len(P) * CELL < STEM_MIN:
                continue
            P = smooth(P, 5.0)
            z = np.median(V[near.query(P, k=5)[1], 2], axis=1)
            ways += valley(P, z)
        for P, z in ways:
            if len(P) * STEP < STEM_MIN:
                continue
            if z[:3].mean() < z[-3:].mean():
                P, z = P[::-1], z[::-1]
            raw = ndi.median_filter(z, 5, mode="nearest")
            z = ndi.gaussian_filter1d(falling(z), 0.7, mode="nearest")
            mid, wd, wet = sections(P, z, inside, ground.at, 1.5 * wide + 4)
            nrm = np.column_stack([-np.gradient(P[:, 1]), np.gradient(P[:, 0])])
            nrm /= np.maximum(np.linalg.norm(nrm, axis=1), 1e-9)[:, None]
            off = ((mid - P) * nrm).sum(1)
            P, wd = P + nrm * even(off)[:, None], even(wd)
            slope = np.abs(np.gradient(ndi.gaussian_filter1d(z, 3, mode="nearest"))) / STEP
            calm = ndi.gaussian_filter1d(wd, 3, mode="nearest")
            good = (calm >= 0.6 * least) & (slope < STEEP) & (ndi.uniform_filter1d(wet, 5) > 0.45)
            # a slope of scree is no river: its ground climbs along the way, and the water would hang over its low side
            good &= (ndi.uniform_filter1d(np.abs(z - raw), 5) < CLIMB) & (ndi.uniform_filter1d(spill(P, wd, z, ground.at), 5) < np.maximum(SPILL, 0.05 * wd))
            for a, b in runs(good, int(STEM_MIN / STEP)):
                if np.median(calm[a:b + 1]) < least:         # narrow for the most part
                    continue
                out.append({"P": P[a:b + 1], "w": wd[a:b + 1], "z": z[a:b + 1]})
    # an arm starts in the water of the river it leaves: cut it there
    done, last = [], []
    for r in sorted(out, key=lambda r: -len(r["P"])):
        inn = np.zeros(len(r["P"]), bool)
        for q in last:
            inn |= shapely.contains_xy(q, r["P"][:, 0], r["P"][:, 1])
        for a, b in [(s[0].start, s[0].stop) for s in ndi.find_objects(ndi.label(~inn)[0]) if s[0].stop - s[0].start >= STEM_MIN / STEP]:
            done.append({k: v[a:b] for k, v in r.items()})
            last.append(ribbon(done[-1]["P"], done[-1]["w"]))
            shapely.prepare(last[-1])
    area = shapely.union_all(last) if last else shapely.Polygon()
    return done, area, float(mask.sum()) * CELL ** 2, (mask, x0, y0)


def look(rows):
    lake = next((o for o in rows if o.get("class") == "WaterBlock"), {})
    return dict(LOOK, **{k: lake.get(k, TEXTURES[k]) for k in FROM_LAKE})


def objects(found, ground, style):
    """The River objects: a node [x, y, z, width, depth, normal] where the line bends or falls, pieces of PIECE m that share a node."""
    out = []
    for r in found:
        P, w, z = r["P"], r["w"], r["z"]
        keep = thin(P, w, z)
        run = float(np.hypot(*np.diff(P, axis=0).T).sum())
        fall = max(float(z[0] - z[-1]), 0.0) / max(run, 1.0)
        # the bed under the whole width at each node
        t = np.gradient(P, axis=0)
        t /= np.maximum(np.linalg.norm(t, axis=1), 1e-9)[:, None]
        n = np.column_stack([-t[:, 1], t[:, 0]])
        f = np.linspace(-0.45, 0.45, 9)
        X = P[:, None] + n[:, None] * (w[:, None] * f[None])[..., None]
        deep = z - ground.at(X[..., 0], X[..., 1]).min(1)
        nodes = []
        for i, k in enumerate(keep):
            a, b = keep[max(i - 1, 0)], keep[min(i + 1, len(keep) - 1)]
            nodes.append([round(float(P[k, 0]), 2), round(float(P[k, 1]), 2), round(float(z[k]), 3), round(float(w[k]), 2),
                          round(float(np.clip(deep[a:b + 1].max() + VOLUME, 1.0, 12.0)), 2), 0, 0, 1])
        speed = round(float(np.clip(12.0 * math.sqrt(fall), 0.3, 3.0)), 2)
        i = 0
        while i < len(nodes) - 1:
            j, s = i + 1, 0.0
            while j < len(nodes) - 1 and s < PIECE:
                s += math.dist(nodes[j][:2], nodes[j + 1][:2])
                j += 1
            if j == len(nodes) - 2:
                j += 1
            out.append(dict({"name": f"{NAME}_{len(out):03d}", "class": "River", "persistentId": bng.pid(), "position": nodes[i][:3],
                             "SegmentLength": 10, "SubdivideLength": 5, "LowLODDistance": 60, "FlowMagnitudePhysics": speed},
                            **style, nodes=nodes[i:j + 1], __parent="Water"))
            i = j
    return out


# ------------------------------------------------------------------ 4. the beds
def keep_beds(root):
    """Where the bed stays as it is: round the roads (bridges, fords) and in the places built by hand."""
    import zone_steps
    pts = []
    for f in glob.glob(os.path.join(root, "levels", LEVEL_NAME, "main", "**", "items.level.json"), recursive=True):
        with open(f, encoding="utf-8") as fh:
            for s in fh:
                if '"DecalRoad"' in s:
                    o = json.loads(s)
                    N = np.array([q[:4] for q in o.get("nodes", [])], float).reshape(-1, 4)
                    if len(N) > 1:
                        pts.append(shapely.LineString(N[:, :2]).buffer(float(np.median(N[:, 3])) / 2 + BRIDGE - 3.0, quad_segs=2))
    # (benzinai and ristoranti have one box over half the Malcantone, for a dozen houses)
    boxes = [shapely.box(*b).buffer(20) for b in sum(zone_steps.PLACES.values(), []) if (b[2] - b[0]) * (b[3] - b[1]) < PLACE]
    return pts, boxes


def deepen(ter, found, mask_of, stay):
    """The ground under the Rivers lowered with the distance from the bank. Returns (vertices, greatest depth added)."""
    tree = shapely.STRtree(stay)
    n, most = 0, 0.0
    for r in found:
        P, w, z = r["P"], r["w"], r["z"]
        area = ribbon(P, w)
        x0, y0, x1, y1 = area.bounds
        rs, cs, X, Y, H = ter.window((max(x0, ter.x0 + 9), max(y0, ter.y0 + 9), min(x1, ter.x0 + (ter.n - 9) * ter.sq), min(y1, ter.y0 + (ter.n - 9) * ter.sq)))
        if X.size == 0 or X.shape[0] < 3 or X.shape[1] < 3:
            continue
        ins = mask_of(X, Y)
        shapely.prepare(area)
        ins[ins] = shapely.contains_xy(area, X[ins], Y[ins])
        for k in tree.query(area, predicate="intersects"):
            j = np.flatnonzero(ins)
            ins.flat[j[shapely.contains_xy(stay[k], X.flat[j], Y.flat[j])]] = False
        if not ins.any():
            continue
        i = cKDTree(P).query(np.column_stack([X[ins], Y[ins]]))[1]
        d = ndi.distance_transform_edt(ins)[ins] * ter.sq
        cap = np.clip(0.4 + 0.05 * w[i], 0.4, 1.6)
        bed = z[i] - np.minimum(DEPTH0 + DEPTH_K * d, cap)
        old = H[ins]
        go = (old < z[i] + LIFT) & (bed < old)               # an island or a boulder of the ground stays
        new = H.copy()
        v = old.copy()
        v[go] = bed[go]
        new[ins] = v
        m = np.zeros(H.shape, bool)
        m[ins] = go
        ter.set(rs, cs, new, m)
        n += int(go.sum())
        if go.any():
            most = max(most, float((old - v).max()))
    return n, most


# ------------------------------------------------------------------ the step
def acqua_step(root, report=None):
    import gottardo_laghi
    t0 = time.time()
    f, lv = items_file(root), f"levels/{LEVEL_NAME}"
    water_group(f)
    rows = rows_of(f)
    if any(o.get("class") == "River" for o in rows):
        print("acqua: the level has its rivers already", flush=True)
        return None
    rep = {}
    ter = spt.Terrain(bng.LevelFiles(root), lv)
    ground = Ground(ter)
    sheets = Sheets(root, rows)
    lake = pools(ter, sheets)
    if lake is not None:
        shapely.prepare(lake)
        gone = sheets.cut(lake)[0]
        rows = [o for o in rows if id(o) not in gone]
        put(f, "".join(json.dumps(o, separators=(",", ":")) + "\n" for o in rows).encode("utf-8"))
        c = sheets.tris.mean(1)
        sheets.tris = sheets.tris[~shapely.contains_xy(lake, c[:, 0], c[:, 1])]
    dots = dry_beds(ter, sheets, rows)
    found, area, m2, grid = rivers(sheets, ground, dots, RIVER_W_ZONE if ZONE else RIVER_W)
    rep["dry_beds_ha"] = round(len(dots) * ter.sq ** 2 / 1e4, 1)
    rep.update(sheet_ha=round(m2 / 1e4, 1), rivers=0, river_km=0.0, river_ha=0.0, bed_vertices=0)
    gone = set()
    if found:
        mask, x0, y0 = grid

        def mask_of(x, y):
            i, j = ((y - y0) / CELL).astype(int), ((x - x0) / CELL).astype(int)
            k = (i >= 0) & (j >= 0) & (i < mask.shape[0]) & (j < mask.shape[1])
            return k & mask[np.clip(i, 0, mask.shape[0] - 1), np.clip(j, 0, mask.shape[1] - 1)]
        roads, boxes = keep_beds(root)
        rep["bed_vertices"], most = deepen(ter, found, mask_of, roads + boxes)
        rep["bed_lowered_m"] = round(most, 2)
        put(os.path.join(root, *ter.name.split("/")), bytes(ter.data))
        new = objects(found, ground, look(rows))
        cut = area.buffer(1.5)                               # with the slivers along the banks
        shapely.prepare(cut)
        gone, cut_m2 = sheets.cut(cut)
        rep.update(rivers=len(new), nodes=sum(len(o["nodes"]) for o in new), river_ha=round(area.area / 1e4, 1), sheet_gone_ha=round(cut_m2 / 1e4, 1),
                   river_km=round(sum(float(np.hypot(*np.diff(r["P"], axis=0).T).sum()) for r in found) / 1000, 1), sheets_gone=len(gone))
        rows = [o for o in rows if id(o) not in gone] + new
        put(f, "".join(json.dumps(o, separators=(",", ":")) + "\n" for o in rows).encode("utf-8"))
    rep["small"] = gottardo_laghi.lakes(root, None, POND)    # after the rivers: a wide reach of one is no lake
    rows = rows_of(f)
    rep["blocks_deeper"] = blocks_down(rows, spt.Terrain(bng.LevelFiles(root), lv))
    put(f, "".join(json.dumps(o, separators=(",", ":")) + "\n" for o in rows).encode("utf-8"))
    rep["seconds"] = round(time.time() - t0)
    print("acqua:", json.dumps(rep), flush=True)
    if report:
        with open(report, "w", encoding="utf-8") as fh:
            json.dump(rep, fh, indent=1)
    return rep


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("root")
    ap.add_argument("--report")
    a = ap.parse_args()
    acqua_step(os.path.abspath(a.root), a.report)
