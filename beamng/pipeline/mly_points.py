"""Billboards and advertising signs that Mapillary found in its photos (map features object--billboard,
object--sign--advertisement): their positions are triangulated from several photos, so they are real objects,
not guesses. Output: dati/billboards_mly.json (id, kind, local x, y, first/last seen). Read by the billboards step.

Mapillary is blocked from the cloud sessions: runs in .github/workflows/mly_points.yml (MAPILLARY_TOKEN secret).

Run: python mly_points.py [lon0 lat0 lon1 lat1]   (default: the Malcantone level's AI roads + 50 m)
     python mly_points.py --ticino                (dati/ticino_mly.json.gz: every zone of beamng/ticino/zones/ti)
"""
import json, os, sys, time
import numpy as np
from config import wgs_to_local

DATI = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dati")
OUT = os.path.join(DATI, "billboards_mly.json")
MLY = "https://graph.mapillary.com/map_features"
VALUES = ("object--billboard", "object--sign--advertisement")
# all of Ticino in one file for the zone builds (zone_data.py takes the points of its zone): the billboards, and the
# manholes and gullies asphalt_survey.py mapillary fetches for the Malcantone
TICINO = os.path.join(DATI, "ticino_mly.json.gz")
TICINO_VALUES = VALUES + ("object--manhole", "object--catch-basin")
TILE = 0.01
BBOX = (8.78605, 45.95783, 8.92887, 46.05538)       # the Malcantone level (AI roads + 50 m)


def fetch(bbox, token, values=VALUES):
    import requests
    s = requests.Session()
    seen, out = set(), []

    def box(a, b, c, d, depth=0):
        params = {"access_token": token, "fields": "id,object_value,geometry,first_seen_at,last_seen_at",
                  "bbox": f"{a},{b},{c},{d}", "object_values": ",".join(values), "limit": 2000}
        j = None
        for k in range(5):
            try:
                r = s.get(MLY, params=params, timeout=90)
                if r.status_code == 200:
                    j = r.json()
                    break
                print("mapillary", r.status_code, r.text[:200], flush=True)
            except Exception as e:
                print("mapillary retry", e, flush=True)
            time.sleep(4 * (k + 1))
        if j is None:
            raise RuntimeError("mapillary failed")
        data = j.get("data", [])
        if len(data) >= 1900 and depth < 4:
            mx, my = (a + c) / 2, (b + d) / 2
            for q in ((a, b, mx, my), (mx, b, c, my), (a, my, mx, d), (mx, my, c, d)):
                box(*q, depth + 1)
            return
        for f in data:
            if f["id"] in seen or f.get("object_value") not in values:
                continue
            seen.add(f["id"])
            lon, lat = f["geometry"]["coordinates"]
            x, y = wgs_to_local(lat, lon)
            out.append({"id": f["id"], "v": f["object_value"].split("--")[-1], "x": round(float(x), 2),
                        "y": round(float(y), 2), "first": f.get("first_seen_at"), "last": f.get("last_seen_at")})
    lo0, la0, lo1, la1 = bbox
    for a in np.arange(lo0, lo1, TILE):
        for b in np.arange(la0, la1, TILE):
            box(round(a, 6), round(b, 6), round(min(a + TILE, lo1), 6), round(min(b + TILE, la1), 6))
    out.sort(key=lambda o: (o["v"], o["x"], o["y"]))
    return out


def ticino(token):
    """The points of every zone of the Ticino grid, zone by zone (a rectangle of the whole canton is half Italy)."""
    import glob, gzip
    from config import lv95_to_wgs
    seen, out = set(), []
    for f in sorted(glob.glob(os.path.join(os.path.dirname(DATI), "ticino", "zones", "ti", "ti_*.json"))):
        e0, n0, e1, n1 = json.load(open(f))["area_lv95"]
        ll = [lv95_to_wgs(e, n) for e in (e0, e1) for n in (n0, n1)]
        got = fetch((min(p[1] for p in ll), min(p[0] for p in ll), max(p[1] for p in ll), max(p[0] for p in ll)), token,
                    TICINO_VALUES)
        new = [p for p in got if p["id"] not in seen]
        seen.update(p["id"] for p in new)
        out += [{k: p[k] for k in ("v", "x", "y")} for p in new]
        print(os.path.basename(f), len(got), "points", flush=True)
    out.sort(key=lambda p: (p["v"], p["x"], p["y"]))
    with gzip.open(TICINO, "wt") as fo:
        json.dump(out, fo, separators=(",", ":"))
    from collections import Counter
    print("mapillary points of Ticino:", dict(Counter(p["v"] for p in out)))


if __name__ == "__main__":
    token = os.environ.get("MAPILLARY_TOKEN", "").strip()
    if not token:
        sys.exit("MAPILLARY_TOKEN missing")
    if "--ticino" in sys.argv:
        ticino(token)
        sys.exit()
    bbox = tuple(map(float, sys.argv[1:5])) if len(sys.argv) >= 5 else BBOX
    out = fetch(bbox, token)
    json.dump(out, open(OUT, "w"), indent=0)
    from collections import Counter
    print("mapillary billboards:", dict(Counter(o["v"] for o in out)))
