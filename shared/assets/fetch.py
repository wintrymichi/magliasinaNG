"""Catalogue and download of the CC0 assets of Poly Haven and ambientCG. Runs in godot_assets.yml: the cloud container cannot reach them.

    python shared/assets/fetch.py OUT                  on GitHub
    python shared/assets/fetch.py --release DIR        elsewhere: the files of cc0.json from the draft release, checked by sha256
    python shared/assets/fetch.py --release DIR blender     with the models of beamng/blender/shop_scenes.py (the builds need only its pictures)

The first reads shared/assets/fetch.json: "catalogue" (what to look for: OUT/catalogue.json and one picture of the most used results per
line) and "download" (what to take: OUT/<name>.zip with the original files, sizes and sha256 in OUT/downloads.json).
Both sites publish everything under CC0 1.0. Only names in fetch.json are taken, only from the hosts in HOSTS.
"""
import hashlib
import io
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
HOSTS = ("polyhaven.com", "polyhaven.org", "ambientcg.com", "acg-download.struffelproductions.com", "acg-media.struffelproductions.com",
         "f003.backblazeb2.com")
AGENT = {"User-Agent": "cc0-asset-fetch/1.0"}
LIMIT = 200 * 2 ** 20
TOP = 12


def allowed(url):
    u = urllib.parse.urlsplit(url)
    return u.scheme == "https" and any(u.hostname == h or (u.hostname or "").endswith("." + h) for h in HOSTS)


class Redirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not allowed(newurl):
            raise ValueError(f"redirect to a host not in HOSTS: {newurl}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


OPEN = urllib.request.build_opener(Redirects)


def get(url):
    if not allowed(url):
        raise ValueError(f"host not in HOSTS: {url}")
    for k in range(4):
        try:
            with OPEN.open(urllib.request.Request(url, headers=AGENT), timeout=60) as r:
                b = r.read(LIMIT + 1)
            if len(b) > LIMIT:
                raise ValueError(f"over {LIMIT} bytes: {url}")
            return b
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if k == 3:
                raise
            time.sleep(3 * 2 ** k)


def polyhaven(q):
    d = json.loads(get("https://api.polyhaven.com/assets?" + urllib.parse.urlencode({"type": q["type"], "categories": q["categories"]})))
    rows = sorted(d.items(), key=lambda kv: -kv[1].get("download_count", 0))
    return [{"site": "polyhaven", "id": k, "name": v.get("name"), "authors": sorted(v.get("authors", {})), "tags": v.get("tags"),
             "polycount": v.get("polycount"), "dimensions_mm": v.get("dimensions"), "thumb": v.get("thumbnail_url")} for k, v in rows]


def ambientcg(q):
    d = json.loads(get("https://ambientcg.com/api/v2/full_json?" + urllib.parse.urlencode(
        {"q": q, "sort": "popular", "limit": 40, "include": "imageData,dimensionsData,tagData"})))
    return [{"site": "ambientcg", "id": a["assetId"], "type": a.get("dataType"), "tags": a.get("tags"),
             "dimensions_cm": [a.get("dimensionX"), a.get("dimensionY")], "thumb": (a.get("previewImage") or {}).get("256-JPG-FFFFFF")
             or (a.get("previewImage") or {}).get("256-PNG")} for a in d.get("foundAssets", [])]


def sheet(rows, path):
    from PIL import Image, ImageDraw
    W = Image.new("RGB", (6 * 256, -(-len(rows) // 6) * 280), "white")
    d = ImageDraw.Draw(W)
    for i, r in enumerate(rows):
        x, y = i % 6 * 256, i // 6 * 280
        try:
            im = Image.open(io.BytesIO(get(r["thumb"]))).convert("RGBA")
            im.thumbnail((250, 250))
            W.paste(im, (x, y), im)
        except Exception as e:                            # a missing picture must not cost the catalogue
            print("no picture", r["id"], repr(e)[:200])
        d.text((x + 4, y + 256), f"{r['site'][:2]} {r['id']} {r.get('polycount') or ''}"[:42], "black")
    W.save(path, quality=85)


def polyhaven_files(q):
    d = json.loads(get(f"https://api.polyhaven.com/files/{q['id']}"))
    res = q.get("res", "1k")
    if "gltf" in d:
        g = d["gltf"][res]["gltf"]
        yield q["id"] + ".gltf", g["url"]
        for rel, f in g.get("include", {}).items():
            yield rel, f["url"]
        return
    for k, name in (("Diffuse", "albedo"), ("nor_gl", "normal"), ("arm", "arm"), ("Rough", "rough"), ("AO", "ao"), ("Displacement", "height")):
        if k in d and res in d[k]:
            f = d[k][res].get("jpg") or d[k][res]["png"]
            yield name + os.path.splitext(urllib.parse.urlsplit(f["url"]).path)[1], f["url"]


def download(q, out):
    name = f"{q['site']}_{q['id']}.zip"
    path = os.path.join(out, name)
    if q["site"] == "ambientcg":
        with open(path, "wb") as f:
            f.write(get(f"https://ambientcg.com/get?file={q['id']}_{q.get('res', '1K-JPG')}.zip"))
        zipfile.ZipFile(path).close()
    else:
        with zipfile.ZipFile(path, "w", zipfile.ZIP_STORED) as z:
            for rel, url in polyhaven_files(q):
                if rel.startswith("/") or ".." in rel.split("/"):
                    raise ValueError(rel)
                z.writestr(rel, get(url))
    with open(path, "rb") as f:
        b = f.read()
    print(name, len(b))
    return {**q, "file": name, "bytes": len(b), "sha256": hashlib.sha256(b).hexdigest(), "licence": "CC0-1.0"}


def from_release(out, repo="wintrymichi/magliasinang", tag="godot-free-assets"):
    """A draft release answers only to an account of the repository: through gh."""
    with open(os.path.join(HERE, "cc0.json"), encoding="utf-8") as f:
        want = {v["file"]: v["sha256"] for v in json.load(f).values() if "only" not in v or v["only"] in sys.argv}      # the models of the shop windows: with "blender"
    os.makedirs(out, exist_ok=True)

    def gh(*a):
        return subprocess.run(["gh", "api", *a], capture_output=True, check=True).stdout
    for page in range(1, 11):
        rel = json.loads(gh(f"repos/{repo}/releases?per_page=100&page={page}"))
        hit = next((r for r in rel if r["tag_name"] == tag), None)
        if hit or not rel:
            break
    if not hit:
        raise SystemExit(f"no release {tag}")
    ids = {a["name"]: a["id"] for a in hit["assets"]}
    for name, sha in want.items():
        path = os.path.join(out, name)
        if os.path.exists(path) and hashlib.sha256(open(path, "rb").read()).hexdigest() == sha:
            continue
        b = gh("-H", "Accept: application/octet-stream", f"repos/{repo}/releases/assets/{ids[name]}")
        if hashlib.sha256(b).hexdigest() != sha:
            raise SystemExit(f"{name}: not the file of cc0.json")
        with open(path, "wb") as f:
            f.write(b)
    print(f"{len(want)} files in {out}")
    return 0


def main(out):
    with open(os.path.join(HERE, "fetch.json"), encoding="utf-8") as f:
        want = json.load(f)
    os.makedirs(out, exist_ok=True)
    bad = []
    if want.get("catalogue"):
        cat = {}
        for q in want["catalogue"]:
            rows = []
            for site, fn in (("polyhaven", polyhaven), ("ambientcg", ambientcg)):
                try:
                    r = fn(q[site]) if q.get(site) else []
                    cat[f"{q['key']}/{site}"] = r
                    rows += r[:q.get("top", TOP)]
                    print(q["key"], site, len(r))
                except Exception as e:
                    bad.append(f"{q['key']} {site}: {e!r}"[:300])
            if rows:
                sheet(rows, os.path.join(out, f"sheet_{q['key']}.jpg"))
        with open(os.path.join(out, "catalogue.json"), "w", encoding="utf-8") as f:
            json.dump(cat, f, indent=0)
    if want.get("download"):
        done = []
        for q in want["download"]:
            try:
                done.append(download(q, out))
            except Exception as e:
                bad.append(f"{q['id']}: {e!r}"[:300])
        with open(os.path.join(out, "downloads.json"), "w", encoding="utf-8") as f:
            json.dump(done, f, indent=1)
    for b in bad:
        print("FAILED", b)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(from_release(sys.argv[2]) if sys.argv[1] == "--release" else main(sys.argv[1]))
