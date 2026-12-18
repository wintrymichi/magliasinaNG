"""Wikimedia Commons photos round one site, for modelling a building by hand (v3.2, "Albergo Gardenia di Caslano":
Mapillary and Panoramax had no picture within 130 m). Geosearch of the File namespace round the site, plus a text
search, a 1600 px copy of each with its licence and author. Run on GitHub (Commons is blocked from the cloud
session); the zip goes to a DRAFT release and never into git (licences vary: CC BY / BY-SA, kept for modelling only).
    python commons_photos.py OUT_DIR LAT LON [RADIUS_M] [SEARCH TEXT]
"""
import io, json, os, sys, time
import requests
from PIL import Image

API = "https://commons.wikimedia.org/w/api.php"
UA = {"User-Agent": "MagliasinaNG map pipeline (github.com/wintrymichi/magliasinaNG)"}


def main():
    out, lat, lon = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
    radius = int(float(sys.argv[4])) if len(sys.argv) > 4 else 500
    text = " ".join(sys.argv[5:])
    os.makedirs(out, exist_ok=True)
    s = requests.Session(); s.headers.update(UA)
    titles = []
    r = s.get(API, params={"action": "query", "list": "geosearch", "gscoord": f"{lat}|{lon}", "gsradius": min(radius, 10000),
                           "gsnamespace": 6, "gslimit": 500, "format": "json"}, timeout=60).json()
    geo = {g["title"]: g["dist"] for g in r.get("query", {}).get("geosearch", [])}
    titles += list(geo)
    if text:
        r = s.get(API, params={"action": "query", "list": "search", "srsearch": text, "srnamespace": 6, "srlimit": 100,
                               "format": "json"}, timeout=60).json()
        titles += [x["title"] for x in r.get("query", {}).get("search", []) if x["title"] not in geo]
    print(len(geo), "near,", len(titles), "in all")
    meta = []
    for i in range(0, len(titles), 40):
        r = s.get(API, params={"action": "query", "titles": "|".join(titles[i:i + 40]), "prop": "imageinfo",
                               "iiprop": "url|extmetadata|size", "iiurlwidth": 1600, "format": "json"}, timeout=60).json()
        for p in r.get("query", {}).get("pages", {}).values():
            ii = (p.get("imageinfo") or [{}])[0]
            url = ii.get("thumburl") or ii.get("url")
            if not url or not url.lower().split("?")[0].endswith((".jpg", ".jpeg", ".png")):
                continue
            em = ii.get("extmetadata", {})
            fn = "com_%03d.jpg" % len(meta)
            for k in range(4):
                try:
                    b = s.get(url, timeout=120)
                    if b.status_code == 200:
                        Image.open(io.BytesIO(b.content)).convert("RGB").save(os.path.join(out, fn), quality=88)
                        break
                    time.sleep(3 * (k + 1))
                except Exception as e:
                    print("retry", p["title"], e); time.sleep(3 * (k + 1))
            else:
                continue
            meta.append({"file": fn, "title": p["title"], "dist": geo.get(p["title"]),
                         "licence": (em.get("LicenseShortName") or {}).get("value"),
                         "artist": (em.get("Artist") or {}).get("value"), "page": ii.get("descriptionurl"),
                         "date": (em.get("DateTimeOriginal") or {}).get("value")})
    json.dump({"source": "Wikimedia Commons", "photos": meta}, open(os.path.join(out, "commons.json"), "w"), indent=0)
    print(len(meta), "photos saved")


if __name__ == "__main__":
    main()
