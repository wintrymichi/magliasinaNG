"""Wikimedia Commons photos round one site (geosearch), for modelling buildings by hand (v3.2, centro di Novaggio).
Run on GitHub (Commons is blocked from the cloud session); the photos keep their own licences (mostly CC BY-SA):
kept for the modelling only, never in git.
    python commons_photos.py OUT_DIR X Y [RADIUS]        (X, Y level coordinates)
"""
import json, os, sys
import requests
from pyproj import Transformer

E0, N0, K = 2710830.0, 1094360.0, 1.0001374973449562
UA = {"User-Agent": "MagliasinaNG map pipeline (github.com/wintrymichi/magliasinaNG)"}


def main():
    out, x, y = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
    radius = int(float(sys.argv[4])) if len(sys.argv) > 4 else 200
    os.makedirs(out, exist_ok=True)
    lon, lat = Transformer.from_crs("EPSG:2056", "EPSG:4326", always_xy=True).transform(E0 + x * K, N0 + y * K)
    s = requests.Session()
    s.headers.update(UA)
    r = s.get("https://commons.wikimedia.org/w/api.php", params={
        "action": "query", "format": "json", "generator": "geosearch", "ggscoord": f"{lat}|{lon}",
        "ggsradius": min(radius, 10000), "ggslimit": 200, "ggsnamespace": 6, "prop": "imageinfo|coordinates",
        "iiprop": "url|extmetadata", "iiurlwidth": 1600}, timeout=60)
    r.raise_for_status()
    meta = []
    for p in (r.json().get("query", {}).get("pages", {}) or {}).values():
        ii = (p.get("imageinfo") or [{}])[0]
        u = ii.get("thumburl") or ii.get("url")
        if not u:
            continue
        em = ii.get("extmetadata", {})
        name = "c_%d.jpg" % p["pageid"]
        try:
            d = s.get(u, timeout=60)
            d.raise_for_status()
            open(os.path.join(out, name), "wb").write(d.content)
        except Exception as e:
            print("skip", p["title"], e)
            continue
        c = (p.get("coordinates") or [{}])[0]
        meta.append({"file": name, "title": p["title"], "lat": c.get("lat"), "lon": c.get("lon"),
                     "artist": em.get("Artist", {}).get("value"), "licence": em.get("LicenseShortName", {}).get("value"),
                     "page": ii.get("descriptionurl")})
    json.dump(meta, open(os.path.join(out, "commons.json"), "w"), indent=1, ensure_ascii=False)
    print(len(meta), "commons photos")


if __name__ == "__main__":
    main()
