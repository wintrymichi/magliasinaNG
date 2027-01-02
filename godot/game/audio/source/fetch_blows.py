#!/usr/bin/env python3
"""Recordings of crashes and of things that break, for audio/make_blows.py. Runs in godot_blow_sounds.yml: the cloud container cannot
reach the sites. Two sources, both free also for a game that is sold:

  archive.org    the USC sound effect libraries (Gold, Red, Sunset Editorial), CC0 1.0: an item is taken only when its own data say so
  gamesounds.xyz a mirror of the GDC bundles of Sonniss with single files. Their licence: royalty free, personal and commercial projects,
                 games named, no attribution; the sounds may not be sold as they are, only as part of a work (License.pdf in each bundle)

    python3 godot/game/audio/source/fetch_blows.py OUT

fetch_blows.json: {"list": true or false, "archive": [[item, file]...], "sonniss": [path...]}. "list" only writes what there is
(OUT/found_blows.json). OUT/sources_blows.json has licence, address and sha256 of every file taken.
"""
import concurrent.futures as cf
import hashlib
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse as up
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
GS = "https://gamesounds.xyz/"
CC0 = "creativecommons.org/publicdomain/zero/1.0"
WORDS = re.compile(r"crash|impact|metal|glass|wood|debris|destr|explo|break|smash|rock|stone|brick|concrete|rubble|scrap|junk|collision|"
                   r"foley|prop|wreck|collaps|crush|hit|slam|demol|fall|drop|shatter|bullet|thunder|car\b|cars|vehicle|garbage|door|plastic|tree|scrape|stress", re.I)
LIMIT = 120 * 2 ** 20


def allowed(url):
    u = up.urlsplit(url)
    h = u.hostname or ""
    return u.scheme == "https" and (h in ("gamesounds.xyz", "archive.org") or h.endswith(".archive.org"))


class Redirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not allowed(newurl):
            raise ValueError(f"redirect to a host that is not allowed: {newurl}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


OPEN = urllib.request.build_opener(Redirects)


def get(url):
    if not allowed(url):
        raise ValueError(f"host not allowed: {url}")
    for k in range(4):
        try:
            time.sleep(0.5)
            with OPEN.open(urllib.request.Request(url, headers={"User-Agent": "free-sound-fetch/1.0"}), timeout=90) as r:
                b = r.read(LIMIT + 1)
            if len(b) > LIMIT:
                raise ValueError(f"over {LIMIT} bytes: {url}")
            return b
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            if isinstance(e, urllib.error.HTTPError) and e.code not in (429, 500, 502, 503) or k == 3:
                raise
            time.sleep(5 * 2 ** k)


def text(url):
    return get(url).decode("utf-8", "replace")


def folder(path):
    """Folders and files of one page of gamesounds.xyz."""
    page = text(GS + ("?dir=" + up.quote(path) if path else ""))
    dirs, files = set(), set()
    for h in re.findall(r"""href=["']([^"']+)""", page):
        u = up.urlsplit(up.urljoin(GS, html.unescape(h)))
        if u.hostname != "gamesounds.xyz":
            continue
        q = up.parse_qs(u.query).get("dir")
        if q and q[0].startswith(path) and q[0] != path:
            dirs.add(q[0])
        elif re.search(r"\.(wav|mp3|ogg|flac|csv|txt|pdf)$", u.path, re.I):
            files.add(up.unquote(u.path).lstrip("/"))
    return sorted(dirs), sorted(files)


def listing():
    out = {"sonniss": {}, "folders": {}, "archive": {}, "errors": []}

    def look(d):
        try:
            return d, folder(d)
        except Exception as e:
            out["errors"].append(f"{d}: {e}")
            return d, ([], [])

    tops, _ = folder("")
    with cf.ThreadPoolExecutor(4) as pool:
        todo = [d for d in tops if "onniss" in d or "enney" in d]
        for depth in range(3):
            new = []
            for d, (dirs, files) in pool.map(look, todo):
                out["folders"][d] = dirs if depth == 0 else len(dirs)
                if files:
                    out["sonniss"][d] = files
                new += [x for x in dirs if depth != 0 or WORDS.search(x.rsplit("/", 1)[-1])]
            todo = new
    q = up.urlencode({"q": 'title:("SSE Library" OR "Red Library" OR "Gold Tape" OR "Gold Library") AND mediatype:audio', "rows": 300, "output": "json"})
    rows = json.loads(text("https://archive.org/advancedsearch.php?" + q + "&fl[]=identifier&fl[]=title&fl[]=licenseurl"))["response"]["docs"]
    out["items"] = rows
    for r in rows:
        if WORDS.search(r["title"]):
            m = json.loads(text("https://archive.org/metadata/" + r["identifier"]))
            out["archive"][r["identifier"]] = {"licence": m["metadata"].get("licenseurl"), "files": [[f["name"], f.get("length"), f.get("size")]
                                               for f in m["files"] if f["name"].lower().endswith((".wav", ".flac", ".aif"))]}
    return out


def main():
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(HERE, "fetch_blows.json")) as fh:
        want = json.load(fh)
    if want.get("list"):
        with open(os.path.join(out, "found_blows.json"), "w") as fh:
            json.dump(listing(), fh, ensure_ascii=False, indent=0)
    sources, bad, lic = {}, [], {}

    def take(job):
        kind, a, name = job
        try:
            if kind == "archive":
                url = f"https://archive.org/download/{a}/{up.quote(name)}"
                about = {"licence": "CC0 1.0", "author": "USC School of Cinematic Arts, restored by Craig Smith", "page": "https://archive.org/details/" + a}
            else:
                url = GS + up.quote(name)
                about = {"licence": "Sonniss GDC Game Audio Bundle licence (royalty free, commercial use, no attribution)", "author": name.split("/")[1].split(" - ")[0],
                         "page": GS + "?dir=" + up.quote(name.rsplit("/", 1)[0])}
            b = get(url)
            if b[:4] not in (b"RIFF", b"fLaC", b"FORM", b"RF64", b"OggS", b"ID3\x03"):
                raise ValueError("not a sound file")
            n = re.sub(r"[^A-Za-z0-9.]+", "_", (a + "__" if kind == "archive" else "sonniss__" + about["author"] + "__") + name.rsplit("/", 1)[-1])
            with open(os.path.join(out, n), "wb") as fh:
                fh.write(b)
            sources[n] = {**about, "url": url, "title": name.rsplit("/", 1)[-1], "sha256": hashlib.sha256(b).hexdigest()}
        except Exception as e:
            bad.append(f"{name}: {e}")

    jobs = []
    for a, name in want.get("archive", []):
        if a not in lic:
            lic[a] = json.loads(text("https://archive.org/metadata/" + a))["metadata"].get("licenseurl") or ""
        if CC0 in lic[a]:
            jobs.append(("archive", a, name))
        else:
            bad.append(f"{a}: licence {lic[a] or 'not named'}")
    jobs += [("sonniss", "", n) for n in want.get("sonniss", [])]
    with cf.ThreadPoolExecutor(4) as pool:
        list(pool.map(take, jobs))
    if jobs:
        with open(os.path.join(out, "sources_blows.json"), "w") as fh:
            json.dump(dict(sorted(sources.items())), fh, indent=1, ensure_ascii=False)
    for b in bad:
        print("::warning::not taken:", b)
    print(len(sources), "taken")


if __name__ == "__main__":
    main()
