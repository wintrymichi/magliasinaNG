"""Wikimedia Commons photos round one site (geosearch within RADIUS m + a text search), for modelling a building by
hand where Mapillary and Panoramax have nothing (v3.2, Ospedale Malcantonese at Castelrotto: 0 street photos).
Run on GitHub (Commons is blocked from the cloud session); the files keep their own licences, listed in
commons.json, and never go into git.
    python commons_photos.py OUT_DIR X Y RADIUS "search words" ["more words" ...]
"""
import json, os, sys, time
import requests
from site_photos import wgs, local, UA

API = "https://commons.wikimedia.org/w/api.php"


def main():
    out, cx, cy, radius = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4])
    words = sys.argv[5:]
    os.makedirs(out, exist_ok=True)
    s = requests.Session(); s.headers.update(UA)
    lon, lat = wgs(cx, cy)
    titles = []
    r = s.get(API, params={"action": "query", "list": "geosearch", "gscoord": f"{lat}|{lon}", "gsradius": int(min(radius, 10000)),
                           "gsnamespace": 6, "gslimit": 500, "format": "json"}, timeout=60).json()
    titles += [g["title"] for g in r.get("query", {}).get("geosearch", [])]
    for w in words:
        r = s.get(API, params={"action": "query", "list": "search", "srsearch": w, "srnamespace": 6, "srlimit": 100,
                               "format": "json"}, timeout=60).json()
        titles += [g["title"] for g in r.get("query", {}).get("search", [])]
        r = s.get(API, params={"action": "query", "list": "categorymembers", "cmtitle": "Category:" + w, "cmtype": "file",
                               "cmlimit": 200, "format": "json"}, timeout=60).json()
        titles += [g["title"] for g in r.get("query", {}).get("categorymembers", [])]
    titles = list(dict.fromkeys(titles))
    print(len(titles), "files found")
    meta = []
    for i in range(0, len(titles), 40):
        r = s.get(API, params={"action": "query", "titles": "|".join(titles[i:i + 40]), "prop": "imageinfo|coordinates",
                               "iiprop": "url|extmetadata|size", "iiurlwidth": 1600, "format": "json"}, timeout=60).json()
        for p in r.get("query", {}).get("pages", {}).values():
            ii = (p.get("imageinfo") or [{}])[0]
            em = ii.get("extmetadata", {})
            url = ii.get("thumburl") or ii.get("url")
            if not url or not url.lower().split("?")[0].endswith((".jpg", ".jpeg", ".png")):
                continue
            c = (p.get("coordinates") or [{}])[0]
            xy = local(c["lon"], c["lat"]) if "lon" in c else (None, None)
            fn = "com_%d.jpg" % p["pageid"]
            for k in range(4):
                try:
                    q = s.get(url, timeout=120)
                    if q.status_code == 200:
                        open(os.path.join(out, fn), "wb").write(q.content)
                        break
                except Exception as e:
                    print("retry", p["title"], e)
                time.sleep(3 * (k + 1))
            else:
                continue
            meta.append({"file": fn, "title": p["title"], "x": xy[0], "y": xy[1],
                         "licence": em.get("LicenseShortName", {}).get("value"),
                         "artist": em.get("Artist", {}).get("value"),
                         "date": em.get("DateTimeOriginal", {}).get("value"),
                         "description": (em.get("ImageDescription", {}).get("value") or "")[:300]})
    json.dump({"site": [cx, cy], "photos": meta}, open(os.path.join(out, "commons.json"), "w"), indent=0)
    print(len(meta), "Commons files saved")


if __name__ == "__main__":
    main()
