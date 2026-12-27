"""Open survey data of one place for modelling it by hand (stations of Ticino, 2026-12-23): surface and terrain model
(swissSURFACE3D raster, swissALTI3D, 0.5 m) and the OpenStreetMap objects (tracks, platforms, buildings, canopies).
Run on GitHub (foto_stazioni_ticino.yml): the cloud session cannot reach swisstopo or Overpass.
    python site_survey.py OUT_DIR X Y HALF_X HALF_Y      (level coordinates; writes survey.npz and osm.json)
survey.npz: dsm, dtm on the 0.5 m level grid, row 0 = y0, column 0 = x0; box = x0, y0, x1, y1.
"""
import json, os, sys, time
import numpy as np
import rasterio
import requests
from rasterio.transform import Affine
from rasterio.warp import Resampling, reproject
from site_photos import E0, K, N0, wgs

STAC = "https://data.geo.admin.ch/api/stac/v0.9/collections/%s/items"
UA = {"User-Agent": "map-survey-reference/1.0 (python-requests)"}
OVERPASS = ("https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter",
            "https://overpass.private.coffee/api/interpreter")
RES = 0.5


def tiles(coll, box):
    """Newest GeoTIFF of every 1 km tile that touches the box."""
    (lo0, la0), (lo1, la1) = wgs(box[0], box[1]), wgs(box[2], box[3])
    url, par, best = STAC % coll, {"bbox": f"{lo0},{la0},{lo1},{la1}", "limit": 100}, {}
    while url:
        r = requests.get(url, params=par, headers=UA, timeout=120)
        r.raise_for_status()
        j = r.json()
        for f in j["features"]:
            _, year, tile = f["id"].rsplit("_", 2)
            for a in f["assets"].values():
                if a["href"].endswith(".tif") and "_0.5_" in a["href"] and year > best.get(tile, ("",))[0]:
                    best[tile] = (year, a["href"])
        url, par = next((l["href"] for l in j.get("links", []) if l["rel"] == "next"), None), None
    return best


def grid(coll, box):
    w, h = int((box[2] - box[0]) / RES), int((box[3] - box[1]) / RES)
    tr = Affine(RES * K, 0, E0 + box[0] * K, 0, RES * K, N0 + box[1] * K)
    out = np.full((h, w), np.nan, np.float32)
    for tile, (year, href) in sorted(tiles(coll, box).items()):
        print(coll, tile, year, flush=True)
        with rasterio.open("/vsicurl/" + href) as s:
            part = np.full((h, w), np.nan, np.float32)
            reproject(rasterio.band(s, 1), part, dst_transform=tr, dst_crs="EPSG:2056", dst_nodata=np.nan,
                      resampling=Resampling.bilinear)
        out = np.where(np.isnan(out), part, out)
    return out


def osm(box):
    (lo0, la0), (lo1, la1) = wgs(box[0], box[1]), wgs(box[2], box[3])
    b = f"({la0},{lo0},{la1},{lo1})"
    keys = ("railway", "building", "building:part", "public_transport", "man_made", "highway", "amenity", "shop", "barrier",
            "natural", "historic", "tourism", "parking", "area:highway", "aeroway")
    q = "[out:json][timeout:120];(" + "".join(f'nwr["{k}"]{b};' for k in keys) + ");out geom;"
    for k in range(9):
        try:
            r = requests.post(OVERPASS[k % len(OVERPASS)], data={"data": q}, headers=UA, timeout=180)
            if r.status_code == 200:
                return r.json()
            print("overpass", r.status_code, flush=True)
        except Exception as e:
            print("overpass", e, flush=True)
        time.sleep(10)
    raise RuntimeError("no Overpass server answered")


def main():
    out = sys.argv[1]
    x, y, hx, hy = map(float, sys.argv[2:6])
    box = (x - hx, y - hy, x + hx, y + hy)
    os.makedirs(out, exist_ok=True)
    json.dump(osm(box), open(os.path.join(out, "osm.json"), "w"))
    np.savez_compressed(os.path.join(out, "survey.npz"), box=np.array(box), dsm=grid("ch.swisstopo.swisssurface3d-raster", box),
                        dtm=grid("ch.swisstopo.swissalti3d", box))


if __name__ == "__main__":
    main()
