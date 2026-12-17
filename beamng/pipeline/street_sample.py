"""A sample of the open street photos along the roads for a visual review of the level (v3.2 "dettagli dalle foto"):
one Mapillary photo every SPACING m (the newest with a known heading), a 1280 px copy of each, and of a 360 degree
panorama its forward view (100 degrees). Run on GitHub (the cloud session cannot reach Mapillary): the zip goes to the
draft release "foto-strada" and never into git (the photos are CC BY-SA 4.0: kept for the review only).
    python street_sample.py OUT_DIR [SPACING] [MAX]
"""
import gzip, json, os, sys, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import requests
from PIL import Image

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAT = os.path.join(REPO, "verifica", "street", "catalog.json.gz")
UA = {"User-Agent": "MagliasinaNG map pipeline (github.com/wintrymichi/magliasinaNG)"}


def pick(photos, spacing, cap):
    ok = [p for p in photos if p["src"] == "mapillary" and p.get("angle") not in (None, 0) and p.get("computed")
          and p.get("camera") in ("perspective", "equirectangular", "spherical")]
    # newest first, panoramas before narrow photos of the same year
    ok.sort(key=lambda p: (p.get("date", "")[:4], p.get("pano", False)), reverse=True)
    took, xy = [], []
    for p in ok:
        if xy:
            d = np.min(np.hypot(np.array(xy)[:, 0] - p["x"], np.array(xy)[:, 1] - p["y"]))
            if d < spacing:
                continue
        took.append(p)
        xy.append((p["x"], p["y"]))
        if len(took) >= cap:
            break
    return took


def forward(img, fov=100.0, w=1280, h=800):
    """The forward view (image centre = heading) of an equirectangular panorama."""
    a = np.asarray(img.convert("RGB"))
    H, W = a.shape[:2]
    f = (w / 2) / np.tan(np.radians(fov / 2))
    u, v = np.meshgrid(np.arange(w) - w / 2 + 0.5, np.arange(h) - h / 2 + 0.5)
    lon = np.arctan2(u, f)
    lat = -np.arctan2(v, np.hypot(u, f))
    x = ((lon / (2 * np.pi) + 0.5) * W).astype(int) % W
    y = np.clip(((0.5 - lat / np.pi) * H).astype(int), 0, H - 1)
    return Image.fromarray(a[y, x])


def fetch(p, out, s):
    token = os.environ["MAPILLARY_TOKEN"].strip()
    dst = os.path.join(out, p["id"] + ".jpg")
    for k in range(4):
        try:
            r = s.get("https://graph.mapillary.com/" + p["id"],
                      params={"fields": "thumb_2048_url,computed_compass_angle", "access_token": token}, timeout=60)
            if r.status_code != 200:
                time.sleep(3 * (k + 1)); continue
            j = r.json()
            r = s.get(j["thumb_2048_url"], timeout=120)
            if r.status_code != 200:
                time.sleep(3 * (k + 1)); continue
            import io
            im = Image.open(io.BytesIO(r.content))
            if p.get("pano"):
                im = forward(im)
            else:
                im.thumbnail((1280, 1280))
            im.convert("RGB").save(dst, quality=85)
            return True
        except Exception as e:
            print("retry", p["id"], e)
            time.sleep(3 * (k + 1))
    return False


def main():
    out = sys.argv[1]
    spacing = float(sys.argv[2]) if len(sys.argv) > 2 else 140.0
    cap = int(sys.argv[3]) if len(sys.argv) > 3 else 600
    os.makedirs(out, exist_ok=True)
    took = pick(json.load(gzip.open(CAT))["photos"], spacing, cap)
    print(len(took), "photos picked")
    s = requests.Session()
    s.headers.update(UA)
    with ThreadPoolExecutor(6) as ex:
        res = list(ex.map(lambda p: fetch(p, out, s), took))
    keep = [{k: p.get(k) for k in ("id", "x", "y", "angle", "date", "pano", "creator", "seq")}
            for p, r in zip(took, res) if r]
    json.dump({"licence": "CC BY-SA 4.0, Mapillary contributors (creator ids)", "photos": keep},
              open(os.path.join(out, "index.json"), "w"), indent=0)
    print(len(keep), "photos saved")


if __name__ == "__main__":
    main()
