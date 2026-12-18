"""SWISSIMAGE crops of every car park of OSM on the map, on the level's own grid, for parking.py measure (v3.2,
michi 2026-12-18: "i parcheggi tipo davanti alla coop di magliaso sono tutti sbagliati").

For each amenity=parking / parking_space polygon of the OSM extract: the box round it (MARGIN m more on every side)
at RES m a cell, north up IN LEVEL COORDINATES (each cell is sampled from the web mercator WMTS tiles at its own
position, so the crop is not turned by the grid convergence, about 1 degree here, which is 0.9 m over a 50 m car
park). Run on GitHub (the cloud session cannot reach swisstopo): the zip goes to the DRAFT release "parcheggi-ref"
and never into git.
    python parking_ref.py OUT_DIR
Output: OUT_DIR/<osm id>.jpg and OUT_DIR/index.json [{"id", "x0", "y0", "x1", "y1", "res"}] (corners in level m).
"""
import io, json, os, sys, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import requests
from PIL import Image
from pyproj import Transformer

E0, N0, K = 2710830.0, 1094360.0, 1.0001374973449562      # config.py (not imported: no pipeline deps here)
UA = {"User-Agent": "MagliasinaNG map pipeline (github.com/wintrymichi/magliasinaNG)"}
Z = 20
R = 20037508.342789244
TRES = 2 * R / 256 / 2 ** Z                                # m (mercator) per tile pixel
RES = 0.1                                                  # m per crop cell
MARGIN = 4.0
to_merc = Transformer.from_crs("EPSG:2056", "EPSG:3857", always_xy=True)
_tiles = {}


def tile(s, tx, ty):
    if (tx, ty) not in _tiles:
        u = f"https://wmts.geo.admin.ch/1.0.0/ch.swisstopo.swissimage/default/current/3857/{Z}/{tx}/{ty}.jpeg"
        a = None
        for k in range(4):
            try:
                r = s.get(u, timeout=60)
                if r.status_code == 200:
                    a = np.asarray(Image.open(io.BytesIO(r.content)).convert("RGB"))
                    break
            except requests.RequestException:
                pass
            time.sleep(2 * (k + 1))
        _tiles[(tx, ty)] = a if a is not None else np.full((256, 256, 3), 255, np.uint8)
    return _tiles[(tx, ty)]


def crop(s, x0, y0, x1, y1):
    w, h = int(round((x1 - x0) / RES)), int(round((y1 - y0) / RES))
    xs = x0 + (np.arange(w) + 0.5) * RES
    ys = y1 - (np.arange(h) + 0.5) * RES                    # row 0 is the north edge
    X, Y = np.meshgrid(xs, ys)
    mx, my = to_merc.transform(E0 + X * K, N0 + Y * K)
    px = (np.asarray(mx) + R) / TRES - 0.5
    py = (R - np.asarray(my)) / TRES - 0.5
    tx0, ty0 = int(np.floor(px.min() / 256)), int(np.floor(py.min() / 256))
    tx1, ty1 = int(np.floor((px.max() + 1) / 256)), int(np.floor((py.max() + 1) / 256))
    big = np.zeros(((ty1 - ty0 + 1) * 256, (tx1 - tx0 + 1) * 256, 3), np.uint8)
    keys = [(tx, ty) for tx in range(tx0, tx1 + 1) for ty in range(ty0, ty1 + 1)]
    with ThreadPoolExecutor(8) as ex:
        for (tx, ty), a in zip(keys, ex.map(lambda k: tile(s, *k), keys)):
            big[(ty - ty0) * 256:(ty - ty0 + 1) * 256, (tx - tx0) * 256:(tx - tx0 + 1) * 256] = a
    u, v = px - tx0 * 256, py - ty0 * 256                   # bilinear
    u0, v0 = np.clip(np.floor(u).astype(int), 0, big.shape[1] - 2), np.clip(np.floor(v).astype(int), 0, big.shape[0] - 2)
    fu, fv = (u - u0)[..., None], (v - v0)[..., None]
    B = big.astype(np.float32)
    out = (B[v0, u0] * (1 - fu) * (1 - fv) + B[v0, u0 + 1] * fu * (1 - fv) + B[v0 + 1, u0] * (1 - fu) * fv
           + B[v0 + 1, u0 + 1] * fu * fv)
    return np.clip(out + 0.5, 0, 255).astype(np.uint8)


def main():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import osm
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    ways, _ = osm.load()
    s = requests.Session()
    s.headers.update(UA)
    idx = []
    for w in ways:
        if w["tags"].get("amenity") not in ("parking", "parking_space") or len(w["xy"]) < 4:
            continue
        xy = np.asarray(w["xy"], np.float64)
        x0, y0 = np.floor(xy.min(0) - MARGIN)
        x1, y1 = np.ceil(xy.max(0) + MARGIN)
        name = str(w["id"])
        Image.fromarray(crop(s, x0, y0, x1, y1)).save(os.path.join(out, name + ".jpg"), quality=93)
        idx.append({"id": name, "x0": float(x0), "y0": float(y0), "x1": float(x1), "y1": float(y1), "res": RES})
        if len(_tiles) > 4000:
            _tiles.clear()
    json.dump(idx, open(os.path.join(out, "index.json"), "w"), indent=0)
    print("crops:", len(idx), flush=True)


if __name__ == "__main__":
    main()
