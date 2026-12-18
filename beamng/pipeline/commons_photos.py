"""Open photos round a site from Wikimedia Commons (geotagged files, any free licence) and KartaView (CC BY-SA 4.0),
where Mapillary and Panoramax have nothing (v3.2, Coop and Raiffeisen of Caslano: site_photos.py found 0 photos
within 140 m and the street catalogue none within 500 m). Run on GitHub (the cloud session cannot reach either):
the zip goes to a DRAFT release and never into git (kept for the modelling only; licences listed in index.json).
    python commons_photos.py OUT_DIR X Y [RADIUS]        (X, Y level coordinates of the site's middle)
"""
import io, json, math, os, sys, time
import requests
from PIL import Image
from site_photos import wgs, local, UA


def commons(s, lon, lat, radius):
    out = []
    r = s.get("https://commons.wikimedia.org/w/api.php", params={
        "action": "query", "format": "json", "generator": "geosearch", "ggscoord": f"{lat}|{lon}",
        "ggsradius": int(min(radius, 10000)), "ggslimit": 500, "ggsnamespace": 6, "prop": "imageinfo|coordinates",
        "iiprop": "url|extmetadata|size", "iiurlwidth": 1600}, timeout=120)
    r.raise_for_status()
    for p in (r.json().get("query", {}).get("pages") or {}).values():
        ii = (p.get("imageinfo") or [{}])[0]
        c = (p.get("coordinates") or [{}])[0]
        if not ii.get("thumburl") or "lat" not in c:
            continue
        md = ii.get("extmetadata", {})
        out.append({"src": "commons", "id": str(p["pageid"]), "title": p["title"], "lon": c["lon"], "lat": c["lat"],
                    "url": ii["thumburl"], "page": ii.get("descriptionurl"),
                    "licence": (md.get("LicenseShortName") or {}).get("value"),
                    "creator": (md.get("Artist") or {}).get("value"),
                    "date": ((md.get("DateTimeOriginal") or {}).get("value") or "")[:10]})
    return out


def kartaview(s, lon, lat, radius):
    out = []
    d = radius / 111320.0
    r = s.get("https://api.openstreetcam.org/2.0/photo/", params={
        "tLeft": f"{lat + d},{lon - d * 1.45}", "bRight": f"{lat - d},{lon + d * 1.45}", "itemsPerPage": 500,
        "zoomLevel": 18}, timeout=120)
    if r.status_code != 200:
        print("kartaview", r.status_code, r.text[:200])
        return out
    for p in (r.json().get("result", {}) or {}).get("data", []):
        url = p.get("fileurlProc") or p.get("fileurl") or p.get("fileurlLTh")
        if not url:
            continue
        out.append({"src": "kartaview", "id": str(p["id"]), "lon": float(p["lng"]), "lat": float(p["lat"]),
                    "url": url, "angle": p.get("heading"), "date": (p.get("shotDate") or "")[:10],
                    "licence": "CC BY-SA 4.0", "creator": p.get("username")})
    return out


def main():
    out, cx, cy = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
    radius = float(sys.argv[4]) if len(sys.argv) > 4 else 300.0
    os.makedirs(out, exist_ok=True)
    lon, lat = wgs(cx, cy)
    s = requests.Session(); s.headers.update(UA)
    cand = []
    for name, fn in (("commons", commons), ("kartaview", kartaview)):
        try:
            got = fn(s, lon, lat, radius)
            print(name, len(got), flush=True)
            cand += got
        except Exception as e:
            print(name, "failed", e, flush=True)
    meta = []
    for p in cand:
        p["x"], p["y"] = local(p["lon"], p["lat"])
        p["dist"] = round(math.hypot(p["x"] - cx, p["y"] - cy), 1)
        if p["dist"] > radius:
            continue
        dst = os.path.join(out, "%s_%s.jpg" % (p["src"][:3], p["id"]))
        for k in range(3):
            try:
                r = s.get(p["url"], timeout=120)
                if r.status_code != 200:
                    time.sleep(3 * (k + 1)); continue
                im = Image.open(io.BytesIO(r.content)); im.thumbnail((1600, 1600))
                im.convert("RGB").save(dst, quality=88)
                p["file"] = os.path.basename(dst)
                meta.append(p)
                break
            except Exception as e:
                print("retry", p["id"], e); time.sleep(3 * (k + 1))
        time.sleep(0.5)
    meta.sort(key=lambda p: p["dist"])
    json.dump({"site": [cx, cy], "photos": meta}, open(os.path.join(out, "index_extra.json"), "w"), indent=0)
    print(len(meta), "photos saved")


if __name__ == "__main__":
    main()
