"""Every open street photo round one site, for modelling a building by hand (v3.2, "Denner, Coop e McDonald's a
Magliaso"): all Mapillary images and Panoramax pictures within RADIUS m of the site that look towards it, a 1600 px
copy of each (of a 360 degree panorama the 100 degree view towards the site), and a SWISSIMAGE orthophoto crop of
the site. Run on GitHub (the cloud session cannot reach Mapillary, Panoramax or swisstopo): the zip goes to a DRAFT
release and never into git (the photos are CC BY-SA 4.0: kept for the modelling only).
    python site_photos.py OUT_DIR X Y [RADIUS]        (X, Y level coordinates of the site's middle)
"""
import io, json, math, os, sys, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import requests
from PIL import Image
from pyproj import Transformer

E0, N0, K = 2710830.0, 1094360.0, 1.0001374973449562      # config.py (not imported: no pipeline deps here)
UA = {"User-Agent": "MagliasinaNG map pipeline (github.com/wintrymichi/magliasinaNG)"}
to_wgs = Transformer.from_crs("EPSG:2056", "EPSG:4326", always_xy=True)
to_lv = Transformer.from_crs("EPSG:4326", "EPSG:2056", always_xy=True)
to_merc = Transformer.from_crs("EPSG:2056", "EPSG:3857", always_xy=True)


def local(lon, lat):
    e, n = to_lv.transform(lon, lat)
    return (e - E0) / K, (n - N0) / K


def wgs(x, y):
    return to_wgs.transform(E0 + x * K, N0 + y * K)


def view(img, yaw_deg, fov=100.0, w=1600, h=1000, pitch_deg=8.0):
    """A perspective view of an equirectangular panorama, yaw relative to the image centre."""
    a = np.asarray(img.convert("RGB"))
    H, Wd = a.shape[:2]
    f = (w / 2) / np.tan(np.radians(fov / 2))
    u, v = np.meshgrid(np.arange(w) - w / 2 + 0.5, np.arange(h) - h / 2 + 0.5)
    # ray in camera frame (x right, y up, z forward), pitched up a little (buildings)
    p = np.radians(pitch_deg)
    x, y, z = u, -v, np.full_like(u, f)
    y, z = y * np.cos(p) + z * np.sin(p), -y * np.sin(p) + z * np.cos(p)
    lon = np.arctan2(x, z) + np.radians(yaw_deg)
    lat = np.arctan2(y, np.hypot(x, z))
    xi = ((lon / (2 * np.pi) + 0.5) * Wd).astype(int) % Wd
    yi = np.clip(((0.5 - lat / np.pi) * H).astype(int), 0, H - 1)
    return Image.fromarray(a[yi, xi])


def bearing(x0, y0, x1, y1):
    return math.degrees(math.atan2(x1 - x0, y1 - y0)) % 360


def mapillary(s, bbox, token):
    out, url = [], "https://graph.mapillary.com/images"
    params = {"bbox": ",".join("%.6f" % v for v in bbox), "limit": 2000, "access_token": token,
              "fields": "id,captured_at,compass_angle,computed_compass_angle,geometry,computed_geometry,camera_type,"
                        "thumb_2048_url,creator,sequence"}
    r = s.get(url, params=params, timeout=120)
    r.raise_for_status()
    for d in r.json().get("data", []):
        g = (d.get("computed_geometry") or d.get("geometry") or {}).get("coordinates")
        ang = d.get("computed_compass_angle", d.get("compass_angle"))
        if not g or ang is None:
            continue
        out.append({"src": "mapillary", "id": str(d["id"]), "lon": g[0], "lat": g[1], "angle": float(ang),
                    "pano": d.get("camera_type") in ("equirectangular", "spherical"),
                    "date": time.strftime("%Y-%m-%d", time.gmtime(d.get("captured_at", 0) / 1000)),
                    "url": d.get("thumb_2048_url"), "creator": (d.get("creator") or {}).get("username"),
                    "seq": d.get("sequence")})
    return out


def panoramax(s, bbox):
    out = []
    r = s.get("https://api.panoramax.xyz/api/search", params={"bbox": ",".join("%.6f" % v for v in bbox),
                                                                "limit": 1000}, timeout=120)
    if r.status_code != 200:
        print("panoramax", r.status_code)
        return out
    for f in r.json().get("features", []):
        p, g = f.get("properties", {}), f.get("geometry", {}).get("coordinates")
        a = f.get("assets", {})
        href = (a.get("hd") or a.get("sd") or {}).get("href")
        fov = (p.get("pers:interior_orientation") or {}).get("field_of_view")
        if not g or not href or p.get("view:azimuth") is None:
            continue
        out.append({"src": "panoramax", "id": f["id"], "lon": g[0], "lat": g[1], "angle": float(p["view:azimuth"]),
                    "pano": fov == 360, "date": (p.get("datetime") or "")[:10], "url": href,
                    "creator": ",".join(pr.get("name", "") for pr in p.get("providers", [])),
                    "seq": f.get("collection")})
    return out


def kartaview(s, cx, cy, radius):
    """KartaView (CC BY-SA 4.0): the nearby-photos call (as street_catalog.py)."""
    import re
    lon, lat = wgs(cx, cy)
    items = []
    for url in ("https://api.openstreetcam.org/1.0/list/nearby-photos/", "https://kartaview.org/1.0/list/nearby-photos/",
                "https://api.kartaview.org/1.0/list/nearby-photos/"):
        try:
            r = s.post(url, data={"coordinate": "%.6f,%.6f" % (lat, lon), "radius": int(radius)}, timeout=120)
            items = r.json().get("currentPageItems") or []
            print("kartaview", url, r.status_code, len(items))
            break
        except Exception as e:
            print("kartaview", url, e)
    if not items:
        try:
            r = s.get("https://api.openstreetcam.org/2.0/photo/", params={"lat": lat, "lng": lon, "radius": int(radius)},
                      timeout=120, verify=False)
            print("kartaview v2", r.status_code, r.text[:300])
        except Exception as e:
            print("kartaview v2", e)
    out = []
    for o in items:
        try:
            la, lo = float(o["lat"]), float(o["lng"])
        except (KeyError, TypeError, ValueError):
            continue
        url = re.sub(r"^(storage[0-9]+)/", r"https://\1.openstreetcam.org/", o.get("name") or "")
        if not url or o.get("heading") in (None, ""):
            continue
        out.append({"src": "kartaview", "id": str(o.get("id")), "lon": lo, "lat": la, "angle": float(o["heading"]),
                    "pano": False, "date": time.strftime("%Y-%m-%d", time.gmtime(int(o.get("timestamp") or 0))),
                    "url": url, "creator": o.get("username"), "seq": o.get("sequence_id")})
    return out


def commons(s, cx, cy, radius):
    """Wikimedia Commons files geotagged within radius (licences vary, CC BY-SA mostly: reference only)."""
    lon, lat = wgs(cx, cy)
    r = s.get("https://commons.wikimedia.org/w/api.php", params={
        "action": "query", "format": "json", "generator": "geosearch", "ggsnamespace": 6,
        "ggscoord": "%.6f|%.6f" % (lat, lon), "ggsradius": int(min(radius, 10000)), "ggslimit": 100,
        "prop": "imageinfo|coordinates", "iiprop": "url|extmetadata", "iiurlwidth": 1600}, timeout=60)
    out = []
    for pg in (r.json().get("query", {}).get("pages", {}) or {}).values():
        ii = (pg.get("imageinfo") or [{}])[0]
        c = (pg.get("coordinates") or [{}])[0]
        if not ii.get("thumburl") or "lon" not in c:
            continue
        md = ii.get("extmetadata", {})
        out.append({"src": "commons", "id": str(pg["pageid"]), "lon": c["lon"], "lat": c["lat"], "angle": 0.0,
                    "pano": False, "url": ii["thumburl"], "title": pg.get("title"),
                    "creator": (md.get("Artist", {}).get("value") or "")[:200],
                    "licence": md.get("LicenseShortName", {}).get("value"),
                    "date": (md.get("DateTimeOriginal", {}).get("value") or "")[:40], "commons": True})
    return out


def commons_search(s, terms):
    """Commons files found by text (pictures of the site without a geotag): no position, kept whole."""
    out, seen = [], set()
    for q in terms:
        r = s.get("https://commons.wikimedia.org/w/api.php", params={
            "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6, "gsrsearch": q,
            "gsrlimit": 40, "prop": "imageinfo", "iiprop": "url|extmetadata", "iiurlwidth": 1600}, timeout=60)
        for pg in (r.json().get("query", {}).get("pages", {}) or {}).values():
            ii = (pg.get("imageinfo") or [{}])[0]
            if not ii.get("thumburl") or pg["pageid"] in seen or not pg.get("title", "").lower().endswith((".jpg", ".jpeg", ".png")):
                continue
            seen.add(pg["pageid"])
            md = ii.get("extmetadata", {})
            out.append({"src": "commons", "id": "s%d" % pg["pageid"], "lon": None, "lat": None, "angle": 0.0,
                        "pano": False, "url": ii["thumburl"], "title": pg.get("title"), "query": q,
                        "creator": (md.get("Artist", {}).get("value") or "")[:200],
                        "licence": md.get("LicenseShortName", {}).get("value"),
                        "date": (md.get("DateTimeOriginal", {}).get("value") or "")[:40]})
    return out


def fetch(p, out, s, cx, cy, token):
    dst = os.path.join(out, "%s_%s.jpg" % (p["src"][:3], p["id"]))
    for k in range(4):
        try:
            url = p["url"]
            if p["src"] == "mapillary" and not url:
                j = s.get("https://graph.mapillary.com/" + p["id"], params={"fields": "thumb_2048_url",
                                                                          "access_token": token}, timeout=60).json()
                url = j["thumb_2048_url"]
            r = s.get(url, timeout=180)
            if r.status_code != 200:
                time.sleep(3 * (k + 1)); continue
            im = Image.open(io.BytesIO(r.content))
            if p["pano"]:
                yaw = (bearing(p["x"], p["y"], cx, cy) - p["angle"] + 540) % 360 - 180
                im = view(im, yaw)
                p["view_bearing"] = round(bearing(p["x"], p["y"], cx, cy), 1)
            else:
                im.thumbnail((1600, 1600))
            im.convert("RGB").save(dst, quality=88)
            p["file"] = os.path.basename(dst)
            return True
        except Exception as e:
            print("retry", p["id"], e)
            time.sleep(3 * (k + 1))
    return False


def ortho(out, cx, cy, half=110.0, z=20):
    """SWISSIMAGE crop (WMTS, web mercator tiles) of the square of side 2 * half round the site, north up."""
    xs, ys = [cx - half, cx + half], [cy - half, cy + half]
    pts = [to_merc.transform(E0 + x * K, N0 + y * K) for x in xs for y in ys]
    mx0, mx1 = min(p[0] for p in pts), max(p[0] for p in pts)
    my0, my1 = min(p[1] for p in pts), max(p[1] for p in pts)
    R = 20037508.342789244
    res = 2 * R / 256 / 2 ** z
    tx0, tx1 = int((mx0 + R) / res / 256), int((mx1 + R) / res / 256)
    ty0, ty1 = int((R - my1) / res / 256), int((R - my0) / res / 256)
    s = requests.Session(); s.headers.update(UA)
    big = Image.new("RGB", ((tx1 - tx0 + 1) * 256, (ty1 - ty0 + 1) * 256), (255, 255, 255))
    for tx in range(tx0, tx1 + 1):
        for ty in range(ty0, ty1 + 1):
            u = f"https://wmts.geo.admin.ch/1.0.0/ch.swisstopo.swissimage/default/current/3857/{z}/{tx}/{ty}.jpeg"
            r = s.get(u, timeout=60)
            if r.status_code == 200:
                big.paste(Image.open(io.BytesIO(r.content)), ((tx - tx0) * 256, (ty - ty0) * 256))
    # crop to the mercator box (north up, close enough over 220 m)
    ox, oy = tx0 * 256 * res - R, R - ty0 * 256 * res
    box = (int((mx0 - ox) / res), int((oy - my1) / res), int((mx1 - ox) / res), int((oy - my0) / res))
    big.crop(box).save(os.path.join(out, "ortho.jpg"), quality=92)
    json.dump({"x0": cx - half, "y0": cy - half, "x1": cx + half, "y1": cy + half, "zoom": z,
               "note": "SWISSIMAGE (swisstopo), north up, level coordinates of the corners"},
              open(os.path.join(out, "ortho.json"), "w"), indent=1)


def main():
    out, cx, cy = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
    radius = float(sys.argv[4]) if len(sys.argv) > 4 else 130.0
    os.makedirs(out, exist_ok=True)
    try:
        ortho(out, cx, cy)
    except Exception as e:
        print("ortho failed", e)
    lo = [wgs(cx - radius, cy - radius), wgs(cx + radius, cy + radius)]
    bbox = (lo[0][0], lo[0][1], lo[1][0], lo[1][1])
    s = requests.Session(); s.headers.update(UA)
    token = os.environ.get("MAPILLARY_TOKEN", "").strip()
    cand = []
    if token:
        cand += mapillary(s, bbox, token)
    try:
        cand += panoramax(s, bbox)
    except Exception as e:
        print("panoramax failed", e)
    try:
        k = kartaview(s, cx, cy, radius)
        print(len(k), "KartaView photos")
        cand += k
    except Exception as e:
        print("kartaview failed", e)
    try:
        cand += commons(s, cx, cy, radius)
    except Exception as e:
        print("commons failed", e)
    keep = []
    for p in cand:
        p["x"], p["y"] = local(p["lon"], p["lat"])
        d = math.hypot(p["x"] - cx, p["y"] - cy)
        if d > radius:
            continue
        off = abs((bearing(p["x"], p["y"], cx, cy) - p["angle"] + 540) % 360 - 180)
        if not p["pano"] and p["src"] != "commons" and d > 25 and off > 75:
            continue                       # a narrow photo looking away from the site
        p["dist"], p["off"] = round(d, 1), round(off, 1)
        keep.append(p)
    terms = [t.strip() for t in (sys.argv[5] if len(sys.argv) > 5 else "").split("|") if t.strip()]
    if terms:
        try:
            found = commons_search(s, terms)
            for p in found:
                p["x"] = p["y"] = None
                p["dist"], p["off"] = None, None
            keep += found
            print(len(found), "Commons files by text")
        except Exception as e:
            print("commons search failed", e)
    print(len(cand), "found,", len(keep), "near and looking at the site")
    with ThreadPoolExecutor(6) as ex:
        res = list(ex.map(lambda p: fetch(p, out, s, cx, cy, token), keep))
    meta = [{k: p.get(k) for k in ("src", "id", "file", "x", "y", "angle", "view_bearing", "pano", "date", "creator",
                                    "seq", "dist", "off", "title", "licence", "query")} for p, r in zip(keep, res) if r]
    json.dump({"licence": "CC BY-SA 4.0 (Mapillary contributors; Panoramax providers as listed); Commons files as listed", "site": [cx, cy],
               "photos": meta}, open(os.path.join(out, "index.json"), "w"), indent=0)
    print(len(meta), "photos saved")


if __name__ == "__main__":
    main()
