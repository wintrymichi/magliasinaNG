#!/usr/bin/env python3
"""Downloads the recordings named in fetch.json, with their licence. Runs in godot_sounds.yml: the cloud container
cannot reach the two sites.

    python3 godot/game/audio/source/fetch.py OUT [LIST.json]        # fetch.json if none is named

fetch.json: {"commons_search": ["words"...], "commons_video_search": ["words"...] (their sound is what counts), "commons": ["File:..."], "bigsoundbank_search": ["words"...],
"bigsoundbank": ["car-interior-80km-h-s0505", ...]}. A search only lists what
it finds (OUT/found.json: title, licence, author, seconds); files are taken only by name. A Commons file is taken only when the
site's own data give a licence in ALLOWED, a BigSoundBank one only when its page says that it is free. OUT/sources.json has author, licence, address and sha256 of every file.
"""
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
HOSTS = ("commons.wikimedia.org", "upload.wikimedia.org", "bigsoundbank.com")
ALLOWED = re.compile(r"^(cc0|cc-zero|cc-by-[0-9.]+|pd|public domain)\b(?!.*\b(nc|nd|sa)\b)", re.I)
AGENT = {"User-Agent": "free-sound-fetch/1.0"}
LIMIT = 90 * 2 ** 20


def allowed(url):
    u = urllib.parse.urlsplit(url)
    return u.scheme == "https" and u.hostname in HOSTS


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
            # one at a time and slowly: these are free services, and Wikimedia answers 429 to a download a second
            time.sleep(25 if "upload.wikimedia.org" in url else 1.5)
            with OPEN.open(urllib.request.Request(url, headers=AGENT), timeout=60) as r:
                b = r.read(LIMIT + 1)
            if len(b) > LIMIT:
                raise ValueError(f"over {LIMIT} bytes: {url}")
            return b
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503) or k == 3:
                raise
            time.sleep(min(int(e.headers.get("Retry-After") or 0) or 60 * 2 ** k, 300))
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if k == 3:
                raise
            time.sleep(3 * 2 ** k)


def commons(**q):
    base = {"action": "query", "format": "json", "prop": "imageinfo", "iiprop": "url|size|mime|sha1|extmetadata"}
    d = json.loads(get("https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode({**base, **q})))
    out = []
    for p in d.get("query", {}).get("pages", {}).values():
        if "imageinfo" not in p:
            continue
        i = p["imageinfo"][0]
        m = {k: re.sub(r"<[^>]+>", "", str(v.get("value", ""))).strip() for k, v in i.get("extmetadata", {}).items()}
        out.append({"title": p["title"], "licence": m.get("License") or m.get("LicenseShortName", ""), "author": m.get("Artist", ""),
                    "credit": m.get("Credit", ""), "seconds": i.get("duration"), "bytes": i["size"], "url": i["url"], "page": i["descriptionurl"]})
    return out


def main():
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(HERE, sys.argv[2] if len(sys.argv) > 2 else "fetch.json")) as fh:
        want = json.load(fh)
    found, sources, bad = {}, {}, []

    def keep(name, data, **about):
        with open(os.path.join(out, name), "wb") as fh:
            fh.write(data)
        sources[name] = {**about, "sha256": hashlib.sha256(data).hexdigest()}

    for q in want.get("commons_search", []):
        found[q] = commons(generator="search", gsrsearch="filetype:audio " + q, gsrnamespace=6, gsrlimit=50)
    for q in want.get("commons_video_search", []):
        found["video " + q] = commons(generator="search", gsrsearch="filetype:video " + q, gsrnamespace=6, gsrlimit=50)
    for q in want.get("bigsoundbank_search", []):
        page = get("https://bigsoundbank.com/search?" + urllib.parse.urlencode({"q": q})).decode("utf-8", "replace")
        found["bsb " + q] = sorted(set(re.findall(r"[a-z0-9-]+-s\d{4}(?=\.html)", page)))
    for t in want.get("commons", []):
        rows = commons(titles=t)
        if not rows or not ALLOWED.search(rows[0]["licence"]):
            bad.append(f"{t}: {rows[0]['licence'] if rows else 'not there'}")
            continue
        r = rows[0]
        if r["bytes"] > LIMIT:
            bad.append(f"{t}: {r['bytes']} bytes")
            continue
        name = re.sub(r"[^A-Za-z0-9.]+", "_", t.split(":", 1)[1])
        try:
            data = get(r["url"])
        except urllib.error.HTTPError as e:         # refused still after the waits: leave the site alone
            bad.append(f"{t} and the rest of Commons: {e.code}")
            break
        keep(name, data, licence=r["licence"], author=r["author"], page=r["page"], title=r["title"])
    for n in want.get("bigsoundbank", []):
        try:
            url = f"https://bigsoundbank.com/{n}.html"
            page = get(url).decode("utf-8", "replace")
            if not re.search(r"CC0|royalty[- ]free", page, re.I):
                bad.append(f"{n}: its page names no free licence")
                continue
            keep(n + ".mp3", get(f"https://bigsoundbank.com/UPLOAD/mp3/{n[-4:]}.mp3"), licence="CC0 1.0 (or equivalent, bigsoundbank.com/droit.html)",
                 author="Joseph Sardin (BigSoundBank)", page=url, title=n)
        except urllib.error.HTTPError as e:
            bad.append(f"bigsoundbank {n}: {e.code}")
    for f, d in (("found.json", found), ("sources.json", sources)):
        with open(os.path.join(out, f), "w") as fh:
            json.dump(d, fh, indent=1, ensure_ascii=False)
    for b in bad:
        print("::warning::not taken:", b)


if __name__ == "__main__":
    main()
