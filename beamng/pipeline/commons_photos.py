"""Wikimedia Commons photos of one place, for modelling a building by hand (v3.2, Agno FLP station): every file of
the given categories (and their subcategories, one level) plus a full-text search, as 1600 px copies with their
author and licence in index.json. Run on GitHub (the cloud session cannot reach Commons); the zip goes to a DRAFT
release and never into git (the photos keep their own CC licences).
    python commons_photos.py OUT_DIR "Category:A|Category:B" "search terms|more terms" [MAX]
"""
import json, os, sys, time
import requests

API = "https://commons.wikimedia.org/w/api.php"
UA = {"User-Agent": "MagliasinaNG map pipeline (github.com/wintrymichi/magliasinaNG; modelling reference)"}


def q(s, **p):
    p.update(action="query", format="json")
    for k in range(5):
        r = s.get(API, params=p, timeout=60)
        if r.status_code == 429:
            time.sleep(5 * (k + 1))
            continue
        r.raise_for_status()
        return r.json()
    r.raise_for_status()


def members(s, cat, kind):
    out, cont = [], {}
    while True:
        d = q(s, list="categorymembers", cmtitle=cat, cmtype=kind, cmlimit=500, **cont)
        out += [m["title"] for m in d.get("query", {}).get("categorymembers", [])]
        if "continue" not in d:
            return out
        cont = {"cmcontinue": d["continue"]["cmcontinue"]}


def main():
    out, cats, terms = sys.argv[1], sys.argv[2], sys.argv[3]
    mx = int(sys.argv[4]) if len(sys.argv) > 4 else 80
    os.makedirs(out, exist_ok=True)
    s = requests.Session()
    s.headers.update(UA)
    files = []
    for c in filter(None, cats.split("|")):
        files += members(s, c, "file")
        for sub in members(s, c, "subcat"):
            files += members(s, sub, "file")
    for t in filter(None, terms.split("|")):
        d = q(s, list="search", srsearch=t, srnamespace=6, srlimit=50)
        files += [m["title"] for m in d.get("query", {}).get("search", [])]
    files = [f for f in dict.fromkeys(files) if f.lower().rsplit(".", 1)[-1] in ("jpg", "jpeg", "png")][:mx]
    print("commons: %d files" % len(files), flush=True)
    idx = []
    for i in range(0, len(files), 40):
        d = q(s, titles="|".join(files[i:i + 40]), prop="imageinfo", iiprop="url|extmetadata|size",
              iiurlwidth=1600)
        for p in d.get("query", {}).get("pages", {}).values():
            ii = (p.get("imageinfo") or [{}])[0]
            url = ii.get("thumburl") or ii.get("url")
            if not url:
                continue
            md = ii.get("extmetadata", {})
            fn = "wm_%03d.jpg" % len(idx)
            r = s.get(url, timeout=120)
            if r.status_code != 200:
                continue
            open(os.path.join(out, fn), "wb").write(r.content)
            idx.append({"src": "commons", "title": p["title"], "file": fn, "page": ii.get("descriptionurl"),
                        "author": md.get("Artist", {}).get("value", ""), "licence": md.get("LicenseShortName", {}).get("value", ""),
                        "date": md.get("DateTimeOriginal", {}).get("value", ""),
                        "desc": md.get("ImageDescription", {}).get("value", "")[:300]})
            time.sleep(0.5)
    json.dump(idx, open(os.path.join(out, "commons.json"), "w"), indent=1, ensure_ascii=False)
    print("commons: %d downloaded" % len(idx), flush=True)


if __name__ == "__main__":
    main()
