"""Makes the scene of the browser demo (web/demo/scene.bin, web/demo/tex/*.webp) from a released level.

demo.html lets a visitor drive on the Via Cantonale of Magliaso, by the McDonald's, the Denner and the Coop. The scene is the level's
own: every triangle of the roads, yards, buildings, walls and signs near that road, the heights and ground layers of
theTerrain.ter, the places of the trees and lamps. Beyond it the ground gets coarser and the houses are gabled boxes (from
web/model/objects.bin), up to the mountains on the horizon.

Only things of our own go in: textures from the level's folder (drawn by the pipeline). What the level takes from the game
(asphalt, kerbs, grass, trees, cars, lamps: every path that starts with /assets or another level) is left out or gets a plain
colour here; demo.js draws its own.

Needs numpy, scipy, shapely, pyproj and Pillow, and the released zip:
    MAGLIASO_ROOT=/tmp/bm python web/tools/make_demo.py magliaso_pura_vX.Y.Z.zip
The file has the layout of make_model.py. Positions are 1/Q m from the corner of BOX (x east, y north), heights from Z0.
"""
import gzip, io, json, os, re, struct, sys, zipfile
import numpy as np
import scipy.ndimage as ndi
import shapely
from PIL import Image
from scipy.interpolate import griddata

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "beamng", "pipeline"))
import cdae                                    # noqa: E402
import level_shapes                            # noqa: E402
from config import wgs_to_local                # noqa: E402
from make_model import write, LAKE             # noqa: E402
from demo_car import car                       # noqa: E402

LV = "levels/magliaso_pura"
OUT = os.path.join(ROOT, "web", "demo")
BOX = (1080.0, -1104.0, 1896.0, -300.0)        # the detailed scene, level metres (sides: multiples of 12)
Q, Z0 = 75.0, 262.0                            # steps per metre of the positions; the height of 0
WAYS = (1164713517, 1164713518, 37638936, 1270373738)   # the Via Cantonale in OpenStreetMap
START, END = 1235.0, 1796.0                    # x of the ends of the stretch one may drive
FINE, HOUSES, WALLS = 85.0, 230.0, 130.0       # m from the road: small details, whole houses, walls and tracks
MID, MID_STEP, FAR, FAR_STEP = 2400.0, 12.0, 15000.0, 200.0   # half sides and steps of the ground around
KINDS = ["grass", "forest", "paved", "rock", "gravel", "lake"]
GROUND = {"mp_road_asphalt": 0, "mp_hard_asphalt": 1, "mp_sidewalk": 2, "mp_path_paved": 2, "mp_road_dirt": 3, "mp_path_dirt": 3,
          "mp_ballast": 3, "mp_island_top": 4, "mp_sidewalk_kerb": 4, "mp_island_kerb": 4}
SKIP = re.compile(r"mp_wear_|mp_chainlink|mp_shop_props|backdrop|water|mp_radar_seam")
SMALL = re.compile(r"relief|details|extras|delineator|sleeper|rail_|catenary|cable|fence|vine|hvac|coping|post_|kerb|island|wear")
PLAIN = {"mp_distributori_conc": (0.56, 0.55, 0.52)}
SIZES = {"t_negozi_atlas_p3": 2048, "t_bld_openings_b": 2048, "t_negozi_atlas": 1024, "t_distributori_atlas": 1024, "t_cart_posters": 1024, "t_nc_atlas": 1024,
         "t_flp_atlas": 1024, "t_edmc_atlas": 1024, "t_auto_atlas": 1024}


def s2l(c):
    c = np.asarray(c, float)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def l2s(c):
    c = np.clip(np.asarray(c, float), 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def route():
    osm = json.load(gzip.open(os.path.join(ROOT, "beamng", "dati", "osm_area.json.gz")))
    w = {e["id"]: e for e in osm["elements"] if e["type"] == "way" and e["id"] in WAYS}
    g = shapely.line_merge(shapely.MultiLineString([[wgs_to_local(p["lat"], p["lon"]) for p in w[i]["geometry"]] for i in WAYS]))
    assert g.geom_type == "LineString", g.geom_type
    if g.coords[0][0] > g.coords[-1][0]:
        g = g.reverse()
    return g


def materials(zi):
    M = {}
    for n in zi.namelist():
        if n.endswith(".materials.json"):
            for k, v in json.loads(zi.read(n)).items():
                if isinstance(v, dict):
                    M[v.get("mapTo") or k] = M[k] = v
    return M


def faces(zi, s, cache={}):
    """[(material, places (k, 3, 3), uv (k, 3, 2), colour (k, 3, 3) sRGB)] of a placed shape."""
    if s.file not in cache:
        assert s.file.endswith(".cdae"), s.file
        d = cdae.decode(zi.read(s.file))
        mats, out = [level_shapes.plain(m["name"]) for m in d["materials"]], []
        for m in cdae.finest_meshes(d):
            a = cdae.mesh_arrays(m)
            n = len(a["verts"])
            c = np.ones((n, 3))
            if m["colors"][0] == n:
                c = np.frombuffer(m["colors"][2], np.uint8).reshape(n, 4)[:, :3] / 255.0
            uv = a["tverts"] if len(a["tverts"]) == n else np.zeros((n, 2))
            for st, cnt, f in a["primitives"]:
                if not f & cdae.PRIM_NO_MATERIAL:
                    T = a["indices"][st:st + cnt].reshape(-1, 3)[:, ::-1].astype(np.int64)
                    out.append((mats[int(f) & cdae.PRIM_MATERIAL_MASK], a["verts"].astype(float), uv, c, T))
        cache[s.file] = out
    flip = s.rot is not None and np.linalg.det(s.rot) < 0 or np.prod(s.scale) < 0
    for mat, V, uv, c, T in cache[s.file]:
        T = T[:, ::-1] if flip else T
        yield mat, s.world(V)[T], uv[T], c[T]


def houses_near(A):
    """The boxes of web/model (make_model.py) in level metres: (n, 7) x, y, half length, half width, angle, eave, ridge; roof."""
    def read(n):
        b = gzip.open(os.path.join(ROOT, "web", "model", n)).read()
        k = struct.unpack("<I", b[:4])[0]
        h = json.loads(b[4:4 + k])
        return {**h, **{m: np.frombuffer(b, "<" + t, c, 4 + k + o) for m, (t, c, o) in h["arrays"].items()}}
    o, t = read("objects.bin"), read("terrain.bin")
    x0, y0 = A
    return o, t, np.column_stack([o["bx"] / 4 + x0, o["by"] / 4 + y0, o["bl"] / 8, o["bw"] / 8, o["ba"] / 65535 * np.pi,
                                  o["be"] / 10, o["br"] / 10])


def nearest_box(P, B):
    """The box each point (n, 2) lies in or is nearest to."""
    best, at = np.full(len(P), 1e9), np.zeros(len(P), np.int64)
    c, s = np.cos(B[:, 4]), np.sin(B[:, 4])
    for i, b in enumerate(B):
        d = P - b[:2]
        u, v = np.abs(d[:, 0] * c[i] + d[:, 1] * s[i]) - b[2], np.abs(-d[:, 0] * s[i] + d[:, 1] * c[i]) - b[3]
        q = np.hypot(np.maximum(u, 0), np.maximum(v, 0)) + np.minimum(np.maximum(u, v), 0) * 0.01
        k = q < best
        best[k], at[k] = q[k], i
    return at


def soup(zi, S, R, boxes, keep):
    """{key: [places, uv, colour]} of the detailed scene; key = (texture or None, cut out, two sided) or ("ground", kind)."""
    M, out = materials(zi), {}
    x0, y0, x1, y1 = BOX
    for s in S.shapes:
        b = S.bounds(s)
        if b is None or b[1][0] < x0 or b[0][0] > x1 or b[1][1] < y0 or b[0][1] > y1:
            continue
        house = s.group.startswith("buildings")
        for mat, P, U, C in faces(zi, s):
            if SKIP.search(mat) or SKIP.search(s.group):
                continue
            c = P.mean(1)
            k = (P[:, :, 0].min(1) >= x0) & (P[:, :, 0].max(1) <= x1) & (P[:, :, 1].min(1) >= y0) & (P[:, :, 1].max(1) <= y1)
            far = shapely.distance(R, shapely.points(c[:, :2]))
            if mat in GROUND or "paint" in mat:
                k &= far < (260 if GROUND.get(mat) == 0 else 170)
            else:
                small = bool(SMALL.search(mat) or SMALL.search(s.group)) and mat not in ("bld_openings", "bld_openings_lit", "bld_plaster")
                k &= far < (FINE if small else HOUSES if house else WALLS)
            if house and k.any():
                i = np.flatnonzero(k)
                k[i] = keep[nearest_box(c[i, :2], boxes)]
            if not k.any():
                continue
            m = M.get(mat, {})
            st = (m.get("Stages") or [{}])[0]
            tex, factor = st.get("baseColorMap", ""), np.array(st.get("baseColorFactor", (1, 1, 1))[:3], float)
            two = bool(m.get("doubleSided"))
            if mat in GROUND:
                key = ("ground", GROUND[mat])
            elif "paint" in mat:
                key = ("paint",)
            elif not tex.startswith("/" + LV + "/") or re.search("white|glass", tex):
                key = ("glass",) if "glass" in mat else ("plain", two)
                if mat in PLAIN or tex.startswith(("/assets", "/levels/italy")):
                    factor = s2l(PLAIN.get(mat, (0.55, 0.55, 0.53)))
            else:
                key = (tex[len(LV) + 2:], st.get("opacityMap", "")[len(LV) + 2:], two)
            if mat == "mp_negozi_cut":                              # the name on the McDonnell's: on a dark board, to be read from the road
                u = U.mean(1)
                b = k & (u[:, 0] % 1 > .20) & (u[:, 0] % 1 < .53) & (u[:, 1] % 1 > .59) & (u[:, 1] % 1 < .82)
                if b.any():
                    out.setdefault((key[0], "", two), []).append((P[b], U[b], np.ones(C[b].shape)))
                    k &= ~b
            col = l2s(s2l(C[k]) * factor) if st.get("vertColor") else np.broadcast_to(l2s(factor), C[k].shape)
            out.setdefault(key, []).append((P[k], U[k], col))
    return {k: [np.concatenate(v) for v in zip(*r)] for k, r in out.items()}


def lamps(zi, R):
    """Street lamps of our own where the level has the game's: a post, an arm towards the road and a flat head."""
    P, C = [], []

    def tube(a, b, ra, rb, col, n=8):
        a, b = np.array(a, float), np.array(b, float)
        d = (b - a) / np.linalg.norm(b - a)
        u = np.cross(d, (0, 0, 1) if abs(d[2]) < .9 else (1, 0, 0))
        u /= np.linalg.norm(u)
        w = np.cross(d, u)
        t = np.linspace(0, 2 * np.pi, n + 1)
        o = np.cos(t)[:, None] * u + np.sin(t)[:, None] * w
        lo, hi = a + o * ra, b + o * rb
        f = np.concatenate([np.stack([lo[:-1], lo[1:], hi[1:]], 1), np.stack([lo[:-1], hi[1:], hi[:-1]], 1),
                            np.stack([hi[:-1], hi[1:], np.broadcast_to(b, (n, 3))], 1)])
        P.append(f[:, ::-1])
        C.append(np.broadcast_to(np.array(col, float), f.shape))
    for ln in zi.read(f"{LV}/forest/prop_italy_light_single.forest4.json").splitlines():
        p = np.array(json.loads(ln)["pos"]) if ln.strip() else np.zeros(3)
        if not (BOX[0] < p[0] < BOX[2] and BOX[1] < p[1] < BOX[3]):
            continue
        q = np.array(R.interpolate(R.project(shapely.Point(p[:2]))).coords[0][:2]) - p[:2]
        d = np.array([*(q / np.linalg.norm(q)), 0])
        grey = (.46, .48, .49)
        tube(p, p + (0, 0, 1.2), .10, .10, grey)
        tube(p + (0, 0, 1.2), p + (0, 0, 8.3), .075, .05, grey)
        tube(p + (0, 0, 8.25), p + d * 1.3 + (0, 0, 8.6), .04, .035, grey, 6)
        tube(p + d * 1.2 + (0, 0, 8.58), p + d * 1.95 + (0, 0, 8.66), .11, .09, (.36, .37, .38), 6)
    return np.concatenate(P), None, np.concatenate(C)


def delta(a, dtype):
    """Differences between neighbours, wrapping round: they pack better."""
    return np.diff(np.asarray(a).astype(np.int64), prepend=0).astype(dtype)


def pack(P, U, C, atlas):
    """The arrays of one batch: vertices by first use, places and colours as differences, uv in 1/scale."""
    q = np.clip(np.round((P.reshape(-1, 3) - (BOX[0], BOX[1], Z0)) * Q), 0, 65535).astype(np.int64)
    c = np.clip(np.round(C.reshape(-1, 3) * 255), 0, 255).astype(np.int64)
    scale = 1
    if U is None:
        uv = np.zeros((len(q), 2), np.int64)
    else:
        k = 1 if atlas else 4                                       # a face may take its piece from any repeat of the picture
        U = (U - np.floor(U.min(1, keepdims=True) / k + 1e-3) * k).reshape(-1, 2)
        scale = 65535 if U.max() < 1.01 else 2048
        uv = np.clip(np.round(U * scale), 0, 65535).astype(np.int64)
    key = np.column_stack([q, uv, c])
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    T = inv.reshape(-1, 3)
    a = q[first][T]                                                 # faces without an area go
    n = np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0])
    T = T[np.abs(n).sum(1) > 0]
    m = a[np.abs(n).sum(1) > 0].mean(1)
    T = T[np.lexsort((m[:, 0], m[:, 1] // (40 * Q)))]               # near faces near each other in the file
    use, at = np.unique(T.ravel(), return_index=True)
    order = use[np.argsort(at)]
    new = np.zeros(len(first), np.int64)
    new[order] = np.arange(len(order))
    v = key[first[order]]
    r = {"i": delta(new[T].ravel(), np.int32), **{k: delta(v[:, i], np.uint16) for i, k in enumerate("xyz")}}
    if U is not None:
        r.update(u=delta(v[:, 3], np.uint16), v=delta(v[:, 4], np.uint16))
    if (v[:, 5:] != v[0, 5:]).any():
        r.update({k: delta(v[:, 5 + i], np.uint8) for i, k in enumerate("rgb")})
    return r, scale, [int(x) for x in v[0, 5:]]


def texture(zi, col, op):
    """Writes a texture of the level small enough for the web; its name."""
    name = os.path.basename(col).split(".")[0] + ("_cut" if op else "")
    im = Image.open(io.BytesIO(zi.read(f"{LV}/{col}")))
    im = im.convert("RGB")
    size = next((v for k, v in SIZES.items() if name.startswith(k)), 512)
    f = min(1.0, size / im.size[0])
    to = (max(4, round(im.size[0] * f)), max(4, round(im.size[1] * f)))
    im = im.resize(to, Image.LANCZOS)
    if op:
        a = Image.open(io.BytesIO(zi.read(f"{LV}/{op}"))).convert("L").resize(to, Image.LANCZOS)
        # the colour of the picture goes on a little under the cut-out, so that small mipmaps get no foreign rim
        rgb, h = np.asarray(im).astype(np.uint8), np.asarray(a) > 100
        near = ndi.distance_transform_edt(~h, return_distances=False, return_indices=True)
        im = Image.fromarray(np.dstack([rgb[tuple(near)], np.asarray(a)]), "RGBA")
    path = os.path.join(OUT, "tex", name + ".webp")
    im.save(path, quality=82, method=5, exact=True)
    return name


def kinds(T):
    k = np.zeros(len(T.names), np.uint8)
    for i, n in enumerate(T.names):
        k[i] = (1 if n.startswith(("ForestFloor", "Moss", "BankWood")) else 2 if n in ("Asphalt", "Concrete") else 4 if n in ("Gravel", "Mud")
                else 3 if n.startswith(("Rock", "Bank", "ForestRock")) else 0)
    return k


def grounds(zi, T, R, water, S):
    """The three grids of the ground: every 1.5 m in BOX, every 12 m around it, every 200 m to the horizon."""
    kind, sq, out = kinds(T), T.sq, {}

    def lake(z, k, X, Y):
        wet = np.any([(X >= a) & (X <= c) & (Y >= b) & (Y <= d) for a, b, c, d in water], 0) & (z < LAKE)
        z[wet], k[wet] = LAKE - 0.4, 5

    def grid(x0, y0, x1, y1, step):
        n = round(step / sq)
        c0, r0 = round((x0 - T.x0) / sq), round((y0 - T.y0) / sq)
        C, W = c0 + np.arange(round((x1 - x0) / step) + 1) * n, r0 + np.arange(round((y1 - y0) / step) + 1) * n
        z = T.z0 + T.q[np.ix_(W, C)] * (T.maxh / 65535.0)
        X, Y = np.meshgrid(T.x0 + C * sq, T.y0 + W * sq)
        k = kind[T.lay[np.ix_(W, C)]]
        lake(z, k, X, Y)
        return z, k, X, Y
    z, k, X, Y = grid(*BOX, sq)
    # away from the road the page draws squares of 2 x 2 cells: their edges' middles lie on the line between the corners
    far = shapely.distance(R, shapely.points(X, Y))
    ny, nx = (z.shape[0] - 1) // 2, (z.shape[1] - 1) // 2
    m = far[1:-1:2, 1:-1:2][:ny, :nx] > 105
    J, I = np.nonzero(m)
    J, I = J * 2, I * 2
    for (a, b), (c, d), (e, f) in (((0, 1), (0, 0), (0, 2)), ((2, 1), (2, 0), (2, 2)), ((1, 0), (0, 0), (2, 0)), ((1, 2), (0, 2), (2, 2))):
        z[J + a, I + b] = (z[J + c, I + d] + z[J + e, I + f]) / 2
    out["near"] = (z, k, BOX[0], BOX[1], sq, np.packbits(m, axis=None))
    cx, cy = (BOX[0] + BOX[2]) / 2, (BOX[1] + BOX[3]) / 2
    n = round(MID / MID_STEP)
    ax, ay = BOX[0] - (n - 34) * MID_STEP, BOX[1] - (n - 34) * MID_STEP
    z, k, X, Y = grid(ax, ay, ax + 2 * n * MID_STEP, ay + 2 * n * MID_STEP, MID_STEP)
    out["mid"] = (z, k, ax, ay, MID_STEP, None)
    g = np.arange(-FAR, FAR + 1, FAR_STEP)
    X, Y = np.meshgrid(cx + g, cy + g)
    P = []
    for s in S.shapes:
        if "/backdrop/" in s.file:
            for _, p in S.tris(s):
                P.append(p.reshape(-1, 3)[::7])
    P = np.concatenate(P)
    P = P[(np.abs(P[:, 0] - cx) < FAR + 900) & (np.abs(P[:, 1] - cy) < FAR + 900)]
    P = P[np.unique((P[:, :2] // 90).astype(np.int64), axis=0, return_index=True)[1]]
    z = griddata(P[:, :2], P[:, 2], (X, Y), "linear")
    z = np.where(np.isnan(z), griddata(P[:, :2], P[:, 2], (X, Y), "nearest"), z)
    k = np.ones(z.shape, np.uint8)
    ins = (X > T.x0) & (X < T.x0 + (T.n - 1) * sq) & (Y > T.y0) & (Y < T.y0 + (T.n - 1) * sq)
    c, r = ((X[ins] - T.x0) / sq).astype(int), ((Y[ins] - T.y0) / sq).astype(int)
    z[ins], k[ins] = T.z0 + T.q[r, c] * (T.maxh / 65535.0), kind[T.lay[r, c]]
    lake(z, k, X, Y)
    out["far"] = (z, k, cx - FAR, cy - FAR, FAR_STEP, None)
    return out


# the trees of the level by the shape demo.js draws for them, with the height and the width of the game's model at scale 1
TREES = [(r"douglasfir_large|far_fir", "fir", 20.5, 8.5), (r"douglasfir_small", "fir", 11.5, 6.5), (r"cypress_tree", "cypress", 7.2, 2.0),
         (r"palm", "palm", 9.5, 6.0), (r"beech_large|beech_forest", "broad", 20.5, 11.0), (r"oak_large|oak_forest", "broad", 15, 10.0),
         (r"holm_oak", "broad", 11.9, 11.0), (r"aspen_large", "tall", 10.2, 8.0), (r"aspen_forest", "tall", 15.5, 5.6),
         (r"far_broad", "broad", 16, 10), (r"far_narrow", "tall", 15.5, 7), (r"aspen_small", "tall", 6.4, 3.4), (r"beech_small", "tall", 11, 6),
         (r"oak_sml", "tall", 9, 4.2), (r"beech_bush|oak_bush", "bush", 4.0, 3.6), (r"generibush|fluffy_bush", "bush", 2.1, 3.6)]
SORTS = ["broad", "tall", "fir", "cypress", "palm", "bush"]


def trees(zi, T):
    rows, seen = [], set()
    for n in zi.namelist():
        m = re.match(LV + r"/forest/((?:tree|far|cypress|holm|fanpalm|italy_palm|generibush|fluffy)\w*)\.forest4\.json$", n)
        r = m and next((r for r in TREES if re.search(r[0], m[1])), None)
        if not r or m[1] in seen:
            continue
        seen.add(m[1])
        for ln in zi.read(n).splitlines():
            if ln.strip():
                d = json.loads(ln)
                s = float(np.mean(d.get("scale", 1)))
                rows.append((*d["pos"][:3], r[2] * s, r[3] * s, SORTS.index(r[1])))
    A = np.array(rows)
    cx, cy = (BOX[0] + BOX[2]) / 2, (BOX[1] + BOX[3]) / 2
    d = np.maximum(np.abs(A[:, 0] - cx), np.abs(A[:, 1] - cy))
    rnd = np.random.default_rng(3).random(len(A))
    keep = (d < 420) | (d < MID - 10) & (A[:, 5] != 5) & (rnd < np.where(d < 1000, 1, 0.55))
    A = A[keep]
    A = A[np.lexsort((A[:, 0], A[:, 1] // 60))]
    ox, oy = cx - MID, cy - MID
    print(len(A), "trees,", int((d < 420).sum()), "near")
    return {"x": delta((A[:, 0] - ox) * 10, np.uint16), "y": delta((A[:, 1] - oy) * 10, np.uint16), "z": delta((A[:, 2] - 200) * 20, np.uint16),
            "h": np.clip(A[:, 3] * 8, 1, 255).astype(np.uint8), "w": np.clip(A[:, 4] * 8, 1, 255).astype(np.uint8),
            "s": A[:, 5].astype(np.uint8)}, ox, oy


def main():
    zi = zipfile.ZipFile(sys.argv[1])
    os.makedirs(os.path.join(OUT, "tex"), exist_ok=True)
    for f in os.listdir(os.path.join(OUT, "tex")):
        os.remove(os.path.join(OUT, "tex", f))
    T, S = level_shapes.Terrain(zi, LV), level_shapes.LevelShapes(zi, LV)
    R = route()
    ends = [R.project(shapely.Point(x, next(c[1] for c in R.segmentize(2).coords if c[0] >= x))) for x in (START, END)]
    import area
    b = area.polygon().bounds                                       # the corner of web/model's grid (make_model.ground)
    s = T.sq * 8
    corner = [t0 + int((v - 60 - t0) // s) * 8 * T.sq for v, t0 in ((b[0], T.x0), (b[1], T.y0))]
    obj, _, B = houses_near(corner)
    near_road = shapely.distance(R, shapely.points(B[:, :2])) - B[:, 2]
    in_box = (B[:, 0] > BOX[0] + 25) & (B[:, 0] < BOX[2] - 25) & (B[:, 1] > BOX[1] + 25) & (B[:, 1] < BOX[3] - 25)
    keep = in_box & (near_road < HOUSES - 60)
    close = (np.abs(B[:, 0] - (BOX[0] + BOX[2]) / 2) < 700) & (np.abs(B[:, 1] - (BOX[1] + BOX[3]) / 2) < 700)
    arrays, batches = {}, []
    parts = soup(zi, S, R, B[close], keep[close])
    p, _, c = lamps(zi, R)
    k = ("plain", False)
    parts[k] = [np.concatenate([parts[k][0], p]), None, np.concatenate([parts[k][2], c])]
    for n, (key, (P, U, C)) in enumerate(sorted(parts.items(), key=str)):
        flat = key[0] in ("ground", "plain", "glass", "paint")
        r, scale, c0 = pack(P, None if flat else U, C, not flat and bool(re.search("atlas|openings|panel|posters|plants|landmark|/signs/", key[0])))
        b = {"n": n, "kind": key[0] if flat else "tex", "uv": scale, "c": c0}
        if key[0] == "ground":
            b["g"] = key[1]
        elif key[0] == "plain":
            b["two"] = key[1]
        elif not flat:
            b.update(tex=texture(zi, *key[:2]), cut=bool(key[1]), two=key[2])
        batches.append(b)
        print(b, len(r["i"]) // 3, "triangles", len(r["x"]), "vertices")
        arrays.update({f"{k}{n}": v for k, v in r.items()})
    print(sum(len(v) for k, v in arrays.items() if re.fullmatch(r"i\d+", k)) // 3, "triangles")
    rows = level_shapes.read_rows(zi, next(n for n in zi.namelist() if n.endswith("items.level.json") and b"WaterBlock" in zi.read(n)))
    water = [(o["position"][0] - o["scale"][0] / 2, o["position"][1] - o["scale"][1] / 2, o["position"][0] + o["scale"][0] / 2,
              o["position"][1] + o["scale"][1] / 2) for o in rows if o.get("class") == "WaterBlock"]
    grids = {}
    for k, (z, cls, x, y, step, m) in grounds(zi, T, R, water, S).items():
        ny, nx = z.shape
        grids[k] = {"x": x - BOX[0], "y": y - BOX[1], "step": step, "nx": nx, "ny": ny}
        u = 50 if k == "near" else 10 if k == "mid" else 1
        q = np.round((z - 180) * u).astype(np.int64)
        # what the row before foretells is taken off: the rest is small
        d = np.diff(np.diff(q, axis=0, prepend=0), axis=1, prepend=0)
        arrays[f"gz_{k}"] = d.astype(np.int16 if np.abs(d).max() < 32768 else np.int32).ravel()
        grids[k]["unit"] = u
        arrays[f"gk_{k}"] = cls.ravel()
        if m is not None:
            arrays["coarse"] = m
    t, tx, ty = trees(zi, T)
    arrays.update({f"t{k}": v for k, v in t.items()})
    lo = np.abs(B[:, 0] - tx - MID) < MID - 20
    b = B[~keep & lo & (np.abs(B[:, 1] - ty - MID) < MID - 20)]
    h = obj["roof"][~keep & lo & (np.abs(B[:, 1] - ty - MID) < MID - 20)]
    arrays["boxes"] = np.column_stack([b[:, :2] - BOX[:2], b[:, 2:], h]).astype(np.float32).ravel()
    line = np.array([R.interpolate(d).coords[0] for d in np.arange(0, R.length, 5.0)])[:, :2]
    line = ndi.gaussian_filter1d(line, 1.0, axis=0, mode="nearest") - BOX[:2]
    arrays["route"] = line.astype(np.float32).ravel()
    body, wheel = car()
    for k, v in {**{f"car_{k}": v for k, v in body.items()}, **{f"wheel_{k}": v for k, v in wheel.items()}}.items():
        arrays[k] = v
    write(os.path.join(OUT, "scene.bin"), {"box": [BOX[2] - BOX[0], BOX[3] - BOX[1]], "q": Q, "low": Z0, "lake": LAKE, "batches": batches,
          "grids": grids, "trees": [tx - BOX[0], ty - BOX[1]], "ends": ends, "every": 5, "sorts": SORTS,
          "radar": [1594.9 - BOX[0], -800.3 - BOX[1]]}, arrays)
    print(sum(os.path.getsize(os.path.join(OUT, "tex", f)) for f in os.listdir(os.path.join(OUT, "tex"))) // 1024, "kB of textures")


if __name__ == "__main__":
    main()
