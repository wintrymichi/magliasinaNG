"""Makes the 3D model of the home page (web/model/terrain.bin, web/model/objects.bin) from a released level.

What the page draws while you scroll is the level itself, thinned out: the heights and the ground layers of
theTerrain.ter every STEP m, the roof of every building (as one or more gabled boxes), a sample of the trees, the street lamps
of the Cantonale, and the road network of OpenStreetMap that map.svg shows too. Nothing outside area.polygon() is written.

Needs numpy, scipy, shapely and pyproj (as the pipeline), and the released zip:
    MAGLIASO_ROOT=/tmp/bm python web/tools/make_model.py magliaso_pura_vX.Y.Z.zip

A file is gzip data holding: uint32 length of the JSON header, the header ({"arrays": {name: [type, count, offset]},
...}), padding to 8 bytes, the arrays (little-endian, each at a multiple of 8 from the first). home3d.js reads them.
Coordinates are metres from the south-west corner of the grid (x east, y north), heights metres above sea level.
"""
import gzip, io, json, os, re, struct, sys, zipfile
import numpy as np
import scipy.ndimage as ndi
import shapely

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "beamng", "pipeline"))
import area                                    # noqa: E402
import level_shapes                            # noqa: E402
from config import wgs_to_local                # noqa: E402
from make_map import VILLAGES                   # noqa: E402

LV = "levels/magliaso_pura"
OUT = os.path.join(ROOT, "web", "model")
STEP = 8                                       # terrain samples per grid cell (8 x 1.5 m = 12 m)
LAKE = 270.98                                  # m above sea level (the water blocks' top is near it)
PAD = 60.0                                     # m of grid around the area
TREES, TREE_PARTS = 180000, 3
MAJOR = {"motorway", "trunk", "primary", "secondary", "tertiary", "motorway_link", "trunk_link",
         "primary_link", "secondary_link", "tertiary_link"}
MINOR = {"unclassified", "residential", "living_street", "service", "pedestrian"}
TRAIL = {"track", "path", "footway", "steps", "bridleway", "cycleway"}
ROOFS = ["bld_roof_tegole", "bld_roof_coppi", "bld_roof_piode", "bld_roof_metal", "bld_roof_flat"]


def write(path, head, arrays):
    body, dirs = io.BytesIO(), {}
    for k, a in arrays.items():
        a = np.ascontiguousarray(a)
        body.write(b"\0" * (-body.tell() % 8))
        dirs[k] = [a.dtype.str[1:], int(a.size), body.tell()]
        body.write(a.tobytes())
    h = json.dumps({**head, "arrays": dirs}, separators=(",", ":")).encode()
    h += b" " * (-(len(h) + 4) % 8)
    data = gzip.compress(struct.pack("<I", len(h)) + h + body.getvalue(), 9, mtime=0)
    open(path, "wb").write(data)
    print(os.path.basename(path), len(data) // 1024, "kB", {k: v[1] for k, v in dirs.items()})


def ground(T, A, water):
    """The grid: heights in decimetres (delta along the rows), ground class (0 meadow, 1 wood, 2 built, 3 rock, 4 lake).
    The lake is the ground under LAKE inside the level's water blocks: the Tresa valley lies lower than the lake and is dry."""
    x0, y0, x1, y1 = A.bounds
    s = T.sq * STEP
    c0, r0 = int((x0 - PAD - T.x0) // s), int((y0 - PAD - T.y0) // s)
    nx, ny = int((x1 + PAD - T.x0) // s) + 2 - c0, int((y1 + PAD - T.y0) // s) + 2 - r0
    R, C = (r0 + np.arange(ny)) * STEP, (c0 + np.arange(nx)) * STEP
    z = T.z0 + T.q[np.ix_(R, C)].astype(np.float64) * (T.maxh / 65535.0)
    kind = np.zeros(len(T.names), np.uint8)
    for i, n in enumerate(T.names):
        kind[i] = (1 if n.startswith(("ForestFloor", "Moss")) else 2 if n in ("Asphalt", "Concrete", "Gravel")
                   else 3 if n.startswith(("Rock", "Bank", "ForestRock")) else 0)
    # the commonest class of each cell
    lay = kind[T.lay[R[0]:R[-1] + STEP, C[0]:C[-1] + STEP]].reshape(ny, STEP, nx, STEP)
    cls = np.stack([(lay == k).sum((1, 3)) for k in range(4)]).argmax(0).astype(np.uint8)
    ox, oy = T.x0 + C[0] * T.sq, T.y0 + R[0] * T.sq
    X, Y = np.meshgrid(ox + np.arange(nx) * s, oy + np.arange(ny) * s)
    near = shapely.contains_xy(A.buffer(40), X, Y)
    wet = np.any([(X >= a) & (X <= c) & (Y >= b) & (Y <= d) for a, b, c, d in water], 0) & (z < LAKE)
    z[wet], cls[wet] = LAKE, 4
    d = np.round(z * 10).astype(np.int64)
    d[~near] = 0
    # outside: repeat the last height, so the deltas there are zero
    flat = d.ravel()
    idx = np.where(flat > 0, np.arange(flat.size), 0)
    flat = flat[np.maximum.accumulate(idx)]
    cls[~near] = 0
    return ox, oy, s, nx, ny, np.diff(flat, prepend=0).astype(np.int32), cls


def lines(A, ox, oy):
    """The roads in the area: points in half metres, start of each line, class (0 trail, 1 minor, 2 major, 3 river)."""
    osm = json.load(gzip.open(os.path.join(ROOT, "beamng", "dati", "osm_area.json.gz")))
    P, start, cls = [], [0], []
    for e in osm["elements"]:
        t = e.get("tags", {})
        hw = t.get("highway")
        if e["type"] != "way" or "geometry" not in e or not (hw or t.get("waterway") == "river") or t.get("area") == "yes":
            continue
        c = 3 if t.get("waterway") == "river" else 2 if hw in MAJOR else 1 if hw in MINOR else 0 if hw in TRAIL else None
        if c is None or len(e["geometry"]) < 2:
            continue
        g = shapely.LineString([wgs_to_local(p["lat"], p["lon"]) for p in e["geometry"]]).intersection(A).simplify(1.5)
        for part in getattr(g, "geoms", [g]):
            if part.geom_type == "LineString" and part.length > 5:
                P.append(np.asarray(part.coords)[:, :2] - (ox, oy))
                start.append(start[-1] + len(P[-1]))
                cls.append(c)
    Q = np.round(np.concatenate(P) * 2).astype(np.int64)
    return np.diff(Q, axis=0, prepend=0).astype(np.int32), np.diff(start).astype(np.uint16), np.array(cls, np.uint8)


def boxes(mask, z, ang, big, depth=0):
    """[(cx, cy, half length, half width, angle, eave, ridge)] covering the points of a roof (n, 2), long side first."""
    c, s = np.cos(ang), np.sin(ang)
    u, v = mask @ (c, s), mask @ (-s, c)
    lo, hi = np.array([u.min(), v.min()]) - 0.5, np.array([u.max(), v.max()]) + 0.5
    size = hi - lo
    fill = len(mask) / (size[0] * size[1])
    k = int(size[1] > size[0])
    if not big and depth < 9 and (size[k] > 26 or size[1 - k] > 17):   # an old village: joined roofs, cut into houses
        k = k if size[k] > 26 or size[k] / 26 > size[1 - k] / 17 else 1 - k
        w = (u, v)[k]
        parts = max(2, round(size[k] / 14))
        cut = lo[k] + size[k] * (parts // 2) / parts
        a = w < cut
        if a.sum() > 12 and (~a).sum() > 12:
            return boxes(mask[a], z[a], ang, big, depth + 1) + boxes(mask[~a], z[~a], ang, big, depth + 1)
    if fill < 0.8 and depth < 3 and len(mask) > 60:
        best = None
        for k, w in ((0, u), (1, v)):
            for q in np.linspace(lo[k] + 4, hi[k] - 4, 9) if size[k] > 10 else ():
                a = w < q
                if a.sum() < 25 or (~a).sum() < 25:
                    continue
                cost = sum(np.ptp(u[m]) * np.ptp(v[m]) for m in (a, ~a))
                if best is None or cost < best[0]:
                    best = (cost, a)
        if best is not None and best[0] < 0.88 * size[0] * size[1]:
            a = best[1]
            return boxes(mask[a], z[a], ang, big, depth + 1) + boxes(mask[~a], z[~a], ang, big, depth + 1)
    m = (lo + hi) / 2
    if size[0] < size[1]:
        size, m, ang, c, s = size[::-1], np.array([m[1], -m[0]]), ang + np.pi / 2, -s, c
    e, r = np.percentile(z, (6, 97))
    return [(m[0] * c - m[1] * s, m[0] * s + m[1] * c, size[0] / 2, size[1] / 2, ang % np.pi, e, r)]


def buildings(S, A, ox, oy):
    """The roofs of the level, seen from above on a 1 m raster: one patch = one building (or a row of joined ones)."""
    x0, y0, x1, y1 = A.bounds
    W, H = int(x1 - x0) + 1, int(y1 - y0) + 1
    rng = np.random.default_rng(1)
    I, Z, M = [], [], []
    for s in S.shapes:
        if "/buildings/" not in s.file or "/relief" in s.file:
            continue
        for mat, t in S.tris(s, lambda m: m in ROOFS or m == "bld_landmark"):
            n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
            ar = np.linalg.norm(n, axis=1) / 2
            up = (ar > 1e-4) & (n[:, 2] / (2 * ar + 1e-9) > 0.25)
            t, ar = t[up], ar[up]
            k = np.maximum(1, np.ceil(ar * 5)).astype(int)          # about five samples per square metre
            t = np.repeat(t, k, 0)
            a, b = rng.random((2, len(t)))
            f = a + b > 1
            a[f], b[f] = 1 - a[f], 1 - b[f]
            p = t[:, 0] + (t[:, 1] - t[:, 0]) * a[:, None] + (t[:, 2] - t[:, 0]) * b[:, None]
            i, j = (p[:, 0] - x0).astype(int), (p[:, 1] - y0).astype(int)
            ok = (i >= 0) & (i < W) & (j >= 0) & (j < H)
            I.append((j * W + i)[ok])
            Z.append(p[ok, 2])
            M.append(np.full(ok.sum(), ROOFS.index(mat) if mat in ROOFS else 1, np.uint8))
    I, Z, M = map(np.concatenate, (I, Z, M))
    o = np.argsort(Z, kind="stable")
    top, mat = np.zeros(W * H, np.float32), np.zeros(W * H, np.uint8)
    top[I[o]], mat[I[o]] = Z[o], M[o]                               # the highest sample of a cell stays
    top, mat = top.reshape(H, W), mat.reshape(H, W)
    lab, n = ndi.label(top > 0)
    out = []
    for k, sl in enumerate(ndi.find_objects(lab), 1):
        jj, ii = np.nonzero((lab[sl] == k) & (top[sl] > 0))
        if len(jj) < 9:
            continue
        z, m = top[sl][jj, ii], mat[sl][jj, ii]
        P = np.column_stack([ii + sl[1].start + x0 + 0.5, jj + sl[0].start + y0 + 0.5])
        c = P.mean(0)
        if not A.contains(shapely.Point(c)):
            continue
        r = np.asarray(shapely.MultiPoint(P).minimum_rotated_rectangle.exterior.coords)
        e = np.diff(r, axis=0)[:2]
        e = e[np.argmax((e ** 2).sum(1))]
        kind = np.bincount(m, minlength=5).argmax()
        for b in boxes(P - c, z, np.arctan2(e[1], e[0]), kind > 2):
            out.append((b[0] + c[0] - ox, b[1] + c[1] - oy) + b[2:] + (kind,))
    B = np.array(out)
    B = B[np.lexsort((B[:, 0], B[:, 1] // 100))]
    print(n, "roof patches,", len(B), "boxes")
    print("longest", np.sort(B[:, 2])[-5:] * 2)
    q = np.column_stack([B[:, 0] * 4, B[:, 1] * 4, B[:, 2] * 8, B[:, 3] * 8, B[:, 4] / np.pi * 65535, B[:, 5] * 10, B[:, 6] * 10])
    return np.clip(np.round(q), 0, 65535).astype(np.uint16).T, B[:, 7].astype(np.uint8)


def trees(zi, A, ox, oy):
    """An even sample of the level's trees in the area: place in half metres, scale in 1/50, 1 for a conifer."""
    P = []
    for n in zi.namelist():
        m = re.match(LV + r"/forest/((?:tree|far|cypress)_\w+)\.forest4\.json$", n)
        if not m or "bush" in m[1] or "hedge" in m[1]:
            continue
        rows = [json.loads(ln) for ln in zi.read(n).splitlines() if ln.strip()]
        p = np.array([r["pos"][:2] + [np.mean(r.get("scale", 1))] for r in rows if "pos" in r], float)
        p = np.column_stack([p, np.full(len(p), "fir" in m[1] or "cypress" in m[1])])
        P.append(p[shapely.contains_xy(A, p[:, 0], p[:, 1])])
        print(" ", m[1], len(P[-1]))
    P = np.concatenate(P)
    print(len(P), "trees")
    # TREES of them, in TREE_PARTS even samples (a phone draws only the first), each sorted by place to pack better
    P = P[np.random.default_rng(2).permutation(len(P))[:TREES]]
    P = np.concatenate([c[np.lexsort((c[:, 0], c[:, 1] // 60))] for c in np.array_split(P, TREE_PARTS)])
    q = np.round((P[:, :2] - (ox, oy)) * 2).astype(np.uint16)
    return q.T, np.clip(np.round(P[:, 2] * 50), 1, 255).astype(np.uint8), P[:, 3].astype(np.uint8)


def villages(ox, oy):
    """[name, x, y] of the villages, at their bus stops as on map.svg."""
    osm = json.load(gzip.open(os.path.join(ROOT, "beamng", "dati", "osm_area.json.gz")))
    stops = {}
    for e in osm["elements"]:
        t = e.get("tags", {})
        if e["type"] == "node" and t.get("highway") == "bus_stop" and t.get("name"):
            stops.setdefault(t["name"].split(",")[0].strip(), []).append(wgs_to_local(e["lat"], e["lon"]))
    return [[n, *(round(float(v)) for v in np.median(stops[s], 0) - (ox, oy))] for n, s in VILLAGES.items() if s in stops]


def climb(ox, oy):
    """The Strada Cantonale from Magliaso to Pura, one point every 10 m, smoothed (the drive of the last stage)."""
    g = area.route().simplify(1.0)
    p = np.array([g.interpolate(d).coords[0][:2] for d in np.arange(0, g.length, 10.0)])
    p = ndi.gaussian_filter1d(p, 1.0, axis=0, mode="nearest") - (ox, oy)
    return p.astype(np.float32)


def route_lamps(ox, oy, step=30.0, least=6, reach=45.0, off=4.1, height=8.8):
    """The street lamps along that road by the rule of the map (lamps.py): one every 30 m where the building register has
    at least 6 houses within 45 m, beside the carriageway. (n, 4) x, y, 0, height: home3d.js puts them on the ground."""
    from scipy.spatial import cKDTree
    with gzip.open(os.path.join(ROOT, "beamng", "dati", "gwr_area.json.gz")) as f:
        houses = cKDTree([[b["x"], b["y"]] for b in json.load(f)["buildings"] if "x" in b])
    g = area.route()
    out = []
    for d in np.arange(step / 2, g.length, step):
        a, b, p = (np.array(g.interpolate(v).coords[0][:2]) for v in (d - 1, d + 1, d))
        if len(houses.query_ball_point(p, reach)) >= least:
            t = (b - a) / max(np.hypot(*(b - a)), 1e-9)
            out.append((p[0] + off * t[1] - ox, p[1] - off * t[0] - oy, 0.0, height))
    return np.array(out, np.float32)


def main():
    zi = zipfile.ZipFile(sys.argv[1])
    os.makedirs(OUT, exist_ok=True)
    A = area.polygon()
    T, S = level_shapes.Terrain(zi, LV), level_shapes.LevelShapes(zi, LV)
    rows = level_shapes.read_rows(zi, next(n for n in zi.namelist() if n.endswith("items.level.json") and b"WaterBlock" in zi.read(n)))
    # position = the middle of the block's top, scale = its sides
    water = [(o["position"][0] - o["scale"][0] / 2, o["position"][1] - o["scale"][1] / 2,
              o["position"][0] + o["scale"][0] / 2, o["position"][1] + o["scale"][1] / 2) for o in rows if o.get("class") == "WaterBlock"]
    ox, oy, s, nx, ny, dz, cls = ground(T, A, water)
    ring = np.asarray(shapely.segmentize(A.simplify(3.0), 25.0).exterior.coords) - (ox, oy)
    pts, cnt, rc = lines(A, ox, oy)
    write(os.path.join(OUT, "terrain.bin"), {"step": s, "nx": nx, "ny": ny, "lake": LAKE, "villages": villages(ox, oy)}, {
        "dz": dz.astype(np.int16) if abs(dz).max() < 32768 else dz, "cls": cls, "ring": ring.astype(np.float32),
        "line_x": pts[:, 0].astype(np.int32), "line_y": pts[:, 1].astype(np.int32), "line_n": cnt, "line_c": rc, "climb": climb(ox, oy)})
    b, roof = buildings(S, A, ox, oy)
    t, ts, tc = trees(zi, A, ox, oy)
    write(os.path.join(OUT, "objects.bin"), {}, {
        **{k: b[i] for i, k in enumerate(("bx", "by", "bl", "bw", "ba", "be", "br"))}, "roof": roof,
        "tx": t[0], "ty": t[1], "ts": ts, "tc": tc, "lamps": route_lamps(ox, oy)})


if __name__ == "__main__":
    main()
