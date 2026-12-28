"""Makes the 3D model of all of Ticino at the top of the home page (web/model/canton.bin) from the published Ticino level.

The heights and the colours are the level's far ground (farlod/l2_*.cdae of ticino_base_2.zip, one point every 48 m), cut along the
border of the canton (ticino_border.json: BFS GEOSTAT, generalised boundaries); the roads are its AI roads, the hill climbs and
rally stages those of its map (ticino_base_1.zip: ai/roads.json, map/map.json).

Needs numpy, scipy and shapely, and the two zips of the release ticino-nightly:
    MAGLIASO_ROOT=/tmp/bm python web/tools/make_canton.py ticino_base_1.zip ticino_base_2.zip
About 10 s. The file has the form of terrain.bin (make_model.write); "at" is where its corner lies in the metres of terrain.bin.
"""
import gzip, json, os, re, struct, sys, zipfile
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import scipy.ndimage as ndi
import shapely

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "..", "beamng", "pipeline")]
import cdae                                                      # noqa: E402
from config import lv95_to_local                                 # noqa: E402
from make_model import LAKE, OUT, villages, write                      # noqa: E402

K, CELL, THIN = 32, 48.0, 2                                      # squares a tile side, their size (m), every THIN-th point is kept
PAD = 300.0
TOWNS = ("Airolo", "Bellinzona", "Biasca", "Chiasso", "Locarno", "Lugano", "Mendrisio")
PLACES = ("Ascona", "Faido", "Olivone", "Cevio", "Sonogno", "Bosco/Gurin", "Giornico", "Morcote", "Tesserete")


def tile(data):
    m = cdae.decode(data)["meshes"][0]
    P = cdae.mesh_arrays(m)["verts"]
    C = np.frombuffer(m["colors"][2], np.uint8).reshape(len(P), -1)[:, :3]
    o = np.argsort(P[:, 2])                                      # a skirt vertex lies under the ground vertex of the same place
    i, j = np.rint(P[o, :2] / CELL).astype(int).T
    ok = (i >= 0) & (i <= K) & (j >= 0) & (j <= K)
    H, G = np.full((K + 1, K + 1), np.nan, np.float32), np.zeros((K + 1, K + 1, 3), np.uint8)
    H[j[ok], i[ok]], G[j[ok], i[ok]] = P[o[ok], 2], C[o[ok]]
    return H, G


def tiles(job):
    z = zipfile.ZipFile(job[0])
    return [(n, *tile(z.read(n))) for n in job[1]]


def ground(path):
    """Heights (NaN: no ground) and colours on one grid, and the place of its corner."""
    names = [n for n in zipfile.ZipFile(path).namelist() if "/farlod/l2_" in n]
    key = {n: tuple(map(int, re.search(r"l2_(-?\d+)_(-?\d+)", n).groups())) for n in names}
    a = np.array(list(key.values()))
    lo, (w, h) = a.min(0), (np.ptp(a, axis=0) + 1) * K + 1
    H, C = np.full((h, w), np.nan, np.float32), np.zeros((h, w, 3), np.uint8)
    with ProcessPoolExecutor(3) as ex:
        for part in ex.map(tiles, [(path, names[i::12]) for i in range(12)]):
            for n, t, g in part:
                x, y = (np.array(key[n]) - lo) * K
                s = H[y:y + K + 1, x:x + K + 1]
                m = np.isnan(s) & ~np.isnan(t)
                s[m] = t[m]
                C[y:y + K + 1, x:x + K + 1][m] = g[m]
    return H, C, lo * K * CELL


def classes(H, C):
    """0 meadow, 1 wood, 2 built (not told apart here), 3 rock, 4 lake: as in terrain.bin."""
    r, g, b = np.moveaxis(C.astype(np.int16), -1, 0)
    F = np.nan_to_num(H, nan=-1.0)
    flat = (ndi.maximum_filter(F, 3) - ndi.minimum_filter(F, 3) < 0.02) & (F > 0)     # the level's lakes have a level bed
    lake = ndi.binary_dilation(ndi.binary_opening(flat & (b >= r) & (g > r), iterations=1), iterations=1)
    grey = (np.maximum(np.maximum(r, g), b) - np.minimum(np.minimum(r, g), b) < 22) & (r + g + b > 285)
    out = np.where(g - r > 14, 0, np.where(grey, 3, 1)).astype(np.uint8)
    out = ndi.median_filter(out, 3)
    out[lake] = 4
    return out


def main():
    z1, H_C = zipfile.ZipFile(sys.argv[1]), ground(sys.argv[2])
    H, C, at = H_C
    at = at + np.array(json.loads(z1.read("levels/ticino/stream.json"))["origin"])   # where the tile (0, 0) lies in the level
    border = json.load(open(os.path.join(HERE, "ticino_border.json")))
    A = shapely.Polygon([lv95_to_local(*p) for p in border["ring"]])
    x0, y0, x1, y1 = A.bounds
    s = CELL * THIN
    i0, j0 = int((x0 - PAD - at[0]) // CELL), int((y0 - PAD - at[1]) // CELL)
    nx, ny = int((x1 - x0 + 2 * PAD) // s) + 2, int((y1 - y0 + 2 * PAD) // s) + 2
    J, I = j0 + np.arange(ny) * THIN, i0 + np.arange(nx) * THIN
    assert J[0] >= 0 and I[0] >= 0 and J[-1] < H.shape[0] and I[-1] < H.shape[1]
    ox, oy = at + np.array([i0, j0]) * CELL
    cls = classes(H, C)[np.ix_(J, I)]
    # a point kept is the mean of its neighbours: smoother slopes at this size, and it packs better
    F = np.where(np.isnan(H), 0, H)
    w = ndi.gaussian_filter((~np.isnan(H)).astype(np.float32), 0.7)
    h = (ndi.gaussian_filter(F, 0.7) / np.maximum(w, 1e-3))[np.ix_(J, I)]
    raw = H[np.ix_(J, I)]
    h = np.where((cls == 4) & ~np.isnan(raw), raw, h)
    X, Y = np.meshgrid(ox + np.arange(nx) * s, oy + np.arange(ny) * s)
    near = shapely.contains_xy(A.buffer(3 * s), X, Y)
    print("grid", nx, ny, "inside", int(near.sum()), "without ground", int((near & np.isnan(raw)).sum()), "classes", np.bincount(cls[near]))
    d = np.round(h / 2).astype(np.int64)                         # steps of 2 m
    f = d.ravel()
    f[0] = d[near][0]
    f = f[np.maximum.accumulate(np.where(near.ravel(), np.arange(f.size), 0))]
    cls[~near] = 0

    # roads: the motorways and main roads of the level, class 2 and 1; the races 0 (climb) and 3 (rally stage)
    P, cnt, rc, km = [], [], [], 0.0

    def add(line, c):
        g = line.intersection(A)
        for part in getattr(g, "geoms", [g]):
            if part.geom_type == "LineString" and part.length > 60:
                P.append(np.asarray(part.coords)[:, :2] - (ox, oy))
                cnt.append(len(P[-1]))
                rc.append(c)
    keep = {1: [], 2: []}
    for ln in z1.read("levels/ticino/ai/roads.json").splitlines():
        r = json.loads(ln)
        g = shapely.LineString(np.array(r["nodes"])[:, :2])
        km += g.length / 1000
        v, q = r.get("speedLimit") or 0, r.get("drivability", 1)
        if q >= 0.95 and v > 13:
            keep[2 if v > 26 else 1].append(g)
    for c, gs in keep.items():
        m = shapely.line_merge(shapely.union_all(gs))
        for g in getattr(m, "geoms", [m]):
            if g.length > 250:
                add(g.simplify(20.0), c)
    mp = json.loads(z1.read("levels/ticino/map/map.json"))
    races, rl = [], []
    for r in mp["races"]:
        p = np.asarray(shapely.LineString(r["line"]).simplify(12.0).coords) - (ox, oy)
        races.append(p)
        rl.append([len(p), int(r["kind"] != "climb")])
    print("roads of the level", round(km), "km;", len(rl), "races;", len(mp["places"]), "places")
    q = np.round(np.concatenate(P) / 4).astype(np.int64)
    names = {}
    for p in mp["places"]:
        if p["label"] in TOWNS + PLACES:
            names[p["label"]] = [p["label"], round(p["x"] - ox), round(p["y"] - oy), int(p["label"] in TOWNS)]
    print("labels", sorted(names), "missing", set(TOWNS + PLACES) - set(names))
    # terrain.bin does not say where its corner is: its villages do
    b = gzip.decompress(open(os.path.join(OUT, "terrain.bin"), "rb").read())
    head = json.loads(b[4:4 + struct.unpack("<I", b[:4])[0]])
    level = {n: (x, y) for n, x, y in villages(0, 0)}
    corner = np.median([(level[n][0] - x, level[n][1] - y) for n, x, y in head["villages"]], 0)
    mal = corner + np.array([head["nx"], head["ny"]]) * head["step"] / 2 - (ox, oy)
    names["Malcantone"] = ["Malcantone", round(float(mal[0])), round(float(mal[1])), 1]
    ring = np.asarray(shapely.segmentize(A.simplify(25.0), 150.0).exterior.coords) - (ox, oy)
    write(os.path.join(OUT, "canton.bin"), {"step": s, "nx": nx, "ny": ny, "unit": 2, "lake": LAKE, "at": [round(float(v), 1) for v in (ox, oy) - corner],
                                            "places": list(names.values())}, {
        "dz": np.diff(f, prepend=0).astype(np.int16), "cls": cls, "ring": ring.astype(np.float32),
        "line_x": np.diff(q[:, 0], prepend=0).astype(np.int16), "line_y": np.diff(q[:, 1], prepend=0).astype(np.int16),
        "line_n": np.array(cnt, np.uint16), "line_c": np.array(rc, np.uint8),
        "race": np.round(np.concatenate(races) / 4).astype(np.uint16).ravel(), "race_n": np.array(rl, np.uint16).ravel()})


if __name__ == "__main__":
    main()
