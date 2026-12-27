"""Service and rest areas of the motorways of Ticino in OpenStreetMap, with their level coordinates (runs on GitHub)."""
import json, sys, time
sys.path.insert(0, "beamng/pipeline")
import requests
from site_photos import local
q = """[out:json][timeout:120];(nwr["highway"~"^(services|rest_area)$"](45.8,8.6,46.7,9.35);nwr["amenity"="fuel"](45.83,8.95,45.875,9.05);
nwr["amenity"="fuel"](46.14,8.95,46.22,9.06););out geom tags;"""
for k in range(9):
    u = ("https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter", "https://overpass.private.coffee/api/interpreter")[k % 3]
    try:
        r = requests.post(u, data={"data": q}, headers={"User-Agent": "map-survey-reference/1.0 (python-requests)"}, timeout=180)
        if r.status_code == 200:
            break
    except Exception as e:
        print(e)
    time.sleep(10)
for e in r.json()["elements"]:
    b = e.get("bounds") or {"minlon": e["lon"], "minlat": e["lat"], "maxlon": e["lon"], "maxlat": e["lat"]}
    p, s = local(b["minlon"], b["minlat"]), local(b["maxlon"], b["maxlat"])
    print("AREA", [round(v) for v in (*p, *s)], json.dumps(e.get("tags", {}), ensure_ascii=False), e["type"], e["id"], flush=True)
