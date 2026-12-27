"""Data for tuning crossings_photo.py and the lake front, run by strisce_dati.yml (the cloud session cannot reach swisstopo).

    python dati.py OUT [x0 y0 x1 y1]
crossings_<zone>.npz: rgb (n, 260, 260, 3) uint8, windows of the 10 cm SWISSIMAGE round the crossings of OSM, row 0 = north, level
coordinates; xy (n, 2) their centres; tags. osm_<zone>.json.gz: the OSM extract of the zone.
shore_<zone>.npz / .jpg: laser points that are neither ground nor house, and the photo, of the box.
"""
import glob, gzip, json, os, shutil, sys, zipfile
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "pipeline"))
import osm
import ortho10
import download_swisstopo as ds
from config import DATA, ZONE, local_to_lv95, lv95_to_local

HALF = 13.0


def window(x0, y0, x1, y1):
    nx, ny = int(round((x1 - x0) * 10)), int(round((y1 - y0) * 10))
    X, Y = np.meshgrid(x0 + (np.arange(nx) + 0.5) / 10, y1 - (np.arange(ny) + 0.5) / 10)
    return np.nan_to_num(ortho10.sample(X, Y)).clip(0, 255).astype(np.uint8).reshape(ny, nx, 3)


def main(out, box=None):
    z = ZONE["name"]
    _, nodes = osm.load()
    x0, y0, x1, y1 = ZONE["core_local"]
    N = [n for n in nodes if n["tags"].get("highway") == "crossing" and x0 <= n["x"] <= x1 and y0 <= n["y"] <= y1]
    ortho10.tile_index()
    with ThreadPoolExecutor(8) as ex:
        W = list(ex.map(lambda n: window(n["x"] - HALF, n["y"] - HALF, n["x"] + HALF, n["y"] + HALF), N))
    np.savez_compressed(f"{out}/crossings_{z}.npz", rgb=np.array(W), xy=np.array([(n["x"], n["y"]) for n in N]),
                        id=np.array([n["id"] for n in N]), tags=json.dumps([n["tags"] for n in N]))
    print(z, len(N), "crossings", flush=True)
    with open(osm.source(), "rb") as f, gzip.open(f"{out}/osm_{z}.json.gz", "wb") as g:
        shutil.copyfileobj(f, g)
    if not box:
        return
    x0, y0, x1, y1 = box
    im = np.vstack([window(x0, max(y0, b - 50), x1, b) for b in np.arange(y1, y0, -50)])
    Image.fromarray(im).save(f"{out}/shore_{z}.jpg", quality=93, subsampling=0)
    import laspy
    ce = [local_to_lv95(x, y) for x in (x0, x1) for y in (y0, y1)]
    lo, hi = np.min(ce, 0), np.max(ce, 0)
    items = ds.latest_per_tile(ds.stac_items("ch.swisstopo.swisssurface3d", *lo, *hi))
    d = os.path.join(DATA, "lidar")
    os.makedirs(d, exist_ok=True)
    P = []
    for t, f in sorted(items.items()):
        e, n = (int(v) * 1000 for v in t.split("-"))
        if e > hi[0] or e + 1000 < lo[0] or n > hi[1] or n + 1000 < lo[1]:
            continue
        url = next(a["href"] for k, a in f["assets"].items() if k.endswith(".las.zip"))
        zp = os.path.join(d, os.path.basename(url))
        ds.fetch(url, zp)
        with zipfile.ZipFile(zp) as zf:
            las = zf.extract(next(q for q in zf.namelist() if q.endswith(".las")), d)
        print(t, f["id"], flush=True)
        with laspy.open(las) as r:
            for ch in r.chunk_iterator(4_000_000):
                x, y = lv95_to_local(np.asarray(ch.x), np.asarray(ch.y))
                c = np.asarray(ch.classification)
                k = (x > x0) & (x < x1) & (y > y0) & (y < y1) & (c != 6) & (c != 0)
                P.append(np.column_stack([x, y, np.asarray(ch.z), c, np.asarray(ch.intensity)])[k].astype(np.float32))
        os.remove(las)
    P = np.concatenate(P)
    print("points", len(P), {int(c): int((P[:, 3] == c).sum()) for c in np.unique(P[:, 3])}, flush=True)
    np.savez_compressed(f"{out}/shore_{z}.npz", p=P)


if __name__ == "__main__":
    main(sys.argv[1], [float(v) for v in sys.argv[2:6]] or None)
