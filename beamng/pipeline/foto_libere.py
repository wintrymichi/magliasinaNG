"""Freely licensed photos of one place, for modelling it by hand (Lugano, 2026-12-23): Wikimedia Commons (by position and
by category, only CC / public domain files), then site_photos.py (Mapillary, Panoramax, KartaView and the SWISSIMAGE crop).
Run on GitHub (foto_lugano.yml): the zip goes to a DRAFT release and never into git. Author, licence and page of every
Commons photo stay in its index_commons.json.
    python foto_libere.py OUT_DIR X Y RADIUS ORTHO_HALF [Commons category | search:words | wiki:de:Article | File:Title ...]      (X, Y level coordinates)
"""
import html, io, json, os, re, sys, time
from concurrent.futures import ThreadPoolExecutor
import requests
from PIL import Image
import site_photos as sp

API = "https://commons.wikimedia.org/w/api.php"
sp.UA["User-Agent"] = "map-photo-reference/1.0 (python-requests)"      # no names in the header
FREE = re.compile(r"^(cc|public domain|pd|attribution|fal|gfdl)", re.I)
SIDE = int(os.environ.get("FOTO_SIDE") or 1600)      # px, the long side of a saved copy


def ask(s, api=API, **par):
    """One answer of the API, asked again when it says 429 Too Many Requests (several jobs at once, many categories)."""
    for k in range(6):
        r = s.get(api, params={"action": "query", "format": "json", **par}, timeout=120)
        fault = r.json().get("error") if r.status_code == 200 else None
        if r.status_code != 429 and not fault:
            break
        print("commons says", r.status_code, fault, flush=True)          # a refusal can also come as an "error" in a good answer
        time.sleep(min(90, int(r.headers.get("Retry-After") or 0) or 10 * (k + 1)))
    r.raise_for_status()
    return r.json()


def of_article(s, lang, title):
    """The Commons pages of the pictures of one Wikipedia article (wiki:<language>:<title>)."""
    j = ask(s, f"https://{lang}.wikipedia.org/w/api.php", titles=title, prop="images", imlimit=200, redirects=1)
    names = ["File:" + i["title"].split(":", 1)[1] for p in j.get("query", {}).get("pages", {}).values() for i in p.get("images", [])]
    return [p for k in range(0, len(names), 40) for p in query(s, titles="|".join(names[k:k + 40]))]


def query(s, **par):
    """All pages of a generator query with their picture, licence and position."""
    out, more = {}, {}
    while True:
        j = ask(s, prop="imageinfo|coordinates", colimit="max", iiprop="url|extmetadata|mime", iiurlwidth=SIDE, **par, **more)
        for k, p in (j.get("query", {}).get("pages") or {}).items():
            old = out.setdefault(k, {})
            old.update(p)
        more = j.get("continue")
        if not more:
            return list(out.values())


def with_subcategories(s, name, depth=3):
    """The category and the ones under it, each once."""
    seen, level = [name], [name]
    for _ in range(depth):
        found = []
        for c in level:
            j = ask(s, list="categorymembers", cmtitle="Category:" + c, cmtype="subcat", cmlimit=200)
            found += [m["title"].split(":", 1)[1] for m in j.get("query", {}).get("categorymembers", [])]
        level = [c for c in dict.fromkeys(found) if c not in seen]
        seen += level
    return seen


def plain(md, key):
    return html.unescape(re.sub(r"<[^>]+>", "", (md.get(key) or {}).get("value") or "")).strip()


def commons(s, x, y, radius, categories):
    lon, lat = sp.wgs(x, y)
    pages = query(s, generator="geosearch", ggscoord=f"{lat}|{lon}", ggsradius=int(radius), ggslimit=300, ggsnamespace=6)
    print("commons near:", len(pages), flush=True)
    for c in [k for c in categories for k in (with_subcategories(s, c[:-1]) if c.endswith("+") else [c])]:
        if c.startswith("search:"):                          # words of the title or description instead of a category
            got = query(s, generator="search", gsrsearch=c[7:], gsrnamespace=6, gsrlimit=200)
        elif c.startswith("File:"):                          # one picture by its title
            got = query(s, titles=c)
        elif c.startswith("wiki:"):
            got = of_article(s, *c[5:].split(":", 1))
        else:
            got = query(s, generator="categorymembers", gcmtitle="Category:" + c, gcmtype="file", gcmlimit=200)
        print("commons category", c, len(got), flush=True)
        pages += got
    out = {}
    for p in pages:
        ii = (p.get("imageinfo") or [{}])[0]
        md = ii.get("extmetadata", {})
        lic = plain(md, "LicenseShortName")
        if not ii.get("thumburl") or not ii.get("mime", "").startswith("image/") or not FREE.match(lic):
            continue
        c = (p.get("coordinates") or [{}])[0]
        d = {"id": p["pageid"], "title": p["title"], "page": ii.get("descriptionurl"), "url": ii["thumburl"], "licence": lic,
             "author": plain(md, "Artist")[:200], "date": plain(md, "DateTimeOriginal")[:10],
             "text": plain(md, "ImageDescription")[:300]}
        if "lat" in c:
            d["x"], d["y"] = (round(v, 1) for v in sp.local(c["lon"], c["lat"]))
        out[p["pageid"]] = d
    return list(out.values())


def save(s, p, out):
    for k in range(5):
        try:
            r = s.get(p["url"], timeout=120)
            if r.status_code == 200:
                im = Image.open(io.BytesIO(r.content))
                im.thumbnail((SIDE, SIDE))
                p["file"] = "com_%d.jpg" % p["id"]
                im.convert("RGB").save(os.path.join(out, p["file"]), quality=88)
                return p
            time.sleep(4 * (k + 1))
        except Exception as e:
            print("retry", p["id"], e, flush=True)
            time.sleep(3)
    print("lost", p["title"], flush=True)


def main():
    out, x, y, radius, half = sys.argv[1], *map(float, sys.argv[2:6])
    os.makedirs(out, exist_ok=True)
    s = requests.Session()
    s.headers.update(sp.UA)
    found = commons(s, x, y, radius, sys.argv[6:])
    with ThreadPoolExecutor(3) as ex:
        got = [p for p in ex.map(lambda p: save(s, p, out), found) if p]
    json.dump(got, open(os.path.join(out, "index_commons.json"), "w"), indent=1, ensure_ascii=False)
    print(len(got), "of", len(found), "commons photos saved", flush=True)
    if half <= 0:                                             # only Commons: ORTHO_HALF 0
        return
    sys.argv = [sys.argv[0], out, str(x), str(y), str(radius), str(half)]
    sp.main()


if __name__ == "__main__":
    main()
