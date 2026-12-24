"""Download Ticino cadastral survey (Misurazione ufficiale, MOpublic) layers for the map
from the geodienste.ch WFS (open data, attribution required):
  LCSF  copertura del suolo (road, sidewalk, island, building, garden, forest, water ...)
  SOSF / SOLI / SOPT  oggetti singoli as surfaces / lines / points (walls, stairs, bridges ...)
over the playable area (area.py) + MARGIN, in TILE m requests paged by COUNT features.
Saved as GeoJSON (LV95) in data/av/.
With MAGLIASO_AV_GPKG=<file> the layers come from the canton's export of the same survey (GeoPackage, LV95, one file for
the whole canton, downloaded once by hand from geodienste.ch) and no request is made.
"""
import json, os, time
import numpy as np
import requests
import shapely
import shapely.geometry
from config import DATA
import area

WFS = "https://geodienste.ch/db/av_0/ita"
LAYERS = ["LCSF", "SOSF", "SOLI", "SOPT"]
TILE = 1024.0
MARGIN = 100.0
COUNT = 5000
PAUSE = 1.0   # s between requests: geodienste.ch refuses (403) addresses that ask too much


def fetch(layer, bbox, start=0):
    params = dict(SERVICE="WFS", VERSION="2.0.0", REQUEST="GetFeature", TYPENAMES=f"ms:{layer}",
                  OUTPUTFORMAT="application/json; subtype=geojson", SRSNAME="EPSG:2056",
                  BBOX=",".join(f"{v:.1f}" for v in bbox) + ",urn:ogc:def:crs:EPSG::2056",
                  COUNT=str(COUNT), STARTINDEX=str(start))
    for attempt in range(6):
        try:
            time.sleep(PAUSE)
            r = requests.get(WFS, params=params, timeout=300)
            if r.status_code == 403:   # fair-use ban of this address: more requests only make it longer
                raise SystemExit("geodienste.ch refuses this address (403, fair use): try again some hours later")
            r.raise_for_status()
            return r.json()["features"]
        except Exception as e:
            print("retry", layer, bbox, start, e, flush=True)
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"failed {layer} {bbox}")


def one_part(g):
    """The export stores everything as multi geometries, the WFS gave the plain ones."""
    return g.geoms[0] if hasattr(g, "geoms") and len(g.geoms) == 1 else g


def from_gpkg(path, out_dir, bounds):
    import pyogrio
    names = {n.lower(): n for n, _ in pyogrio.list_layers(path)}
    for layer in LAYERS:
        meta, fids, geoms, cols = pyogrio.raw.read(path, layer=names[layer.lower()], bbox=bounds, force_2d=True, return_fids=True)
        fields = list(meta["fields"])
        assert "Genere" in fields, f"{layer}: no field Genere in {fields}"
        feats = []
        for k, wkb in enumerate(geoms):
            g = shapely.from_wkb(wkb) if wkb is not None else None
            if g is None or g.is_empty:
                continue
            props = {f: (None if c[k] is None or c[k] != c[k] else c[k].item() if hasattr(c[k], "item") else c[k])
                     for f, c in zip(fields, cols)}
            feats.append({"type": "Feature", "id": int(fids[k]), "properties": props,
                          "geometry": shapely.geometry.mapping(one_part(g))})
        if layer == "LCSF" and not feats:
            raise SystemExit(f"no land cover of {path} in {bounds}")
        dest = os.path.join(out_dir, f"{layer}.geojson")
        with open(dest + ".part", "w") as fh:
            json.dump({"type": "FeatureCollection", "features": feats}, fh, default=str)
        os.replace(dest + ".part", dest)
        print(layer, len(feats), "features from", os.path.basename(path), flush=True)
        if layer == "LCSF":   # the survey of the canton is not complete: say how much of the area it covers
            box = shapely.box(*bounds)
            cover = sum(shapely.area(shapely.intersection(shapely.geometry.shape(f["geometry"]), box)) for f in feats
                        if shapely.is_valid(shapely.geometry.shape(f["geometry"])))
            print("land cover on %.1f %% of the area's box" % (100 * cover / box.area), flush=True)


def main():
    out_dir = os.path.join(DATA, "av")
    os.makedirs(out_dir, exist_ok=True)
    g = area.lv95_polygon(MARGIN)
    shapely.prepare(g)
    e0, n0, e1, n1 = g.bounds
    gpkg = os.environ.get("MAGLIASO_AV_GPKG")
    if gpkg:
        return from_gpkg(gpkg, out_dir, (e0, n0, e1, n1))
    boxes = [(e, n, min(e + TILE, e1), min(n + TILE, n1)) for e in np.arange(e0, e1, TILE) for n in np.arange(n0, n1, TILE)]
    boxes = [b for b in boxes if g.intersects(shapely.box(*b))]
    for layer in LAYERS:
        dest = os.path.join(out_dir, f"{layer}.geojson")
        if os.path.exists(dest):
            print(layer, "exists", flush=True)
            continue
        feats, seen = [], set()
        for b in boxes:
            start = 0
            while True:
                page = fetch(layer, b, start)
                for f in page:
                    fid = f.get("id") or json.dumps(f["properties"], sort_keys=True) + str(f["geometry"])[:200]
                    if fid not in seen:
                        seen.add(fid)
                        feats.append(f)
                if len(page) < COUNT:
                    break
                start += COUNT
        json.dump({"type": "FeatureCollection", "features": feats}, open(dest + ".part", "w"))
        os.replace(dest + ".part", dest)
        print(layer, len(feats), "features", flush=True)


if __name__ == "__main__":
    main()
