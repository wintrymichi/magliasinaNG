"""The pictures of public web pages and PDF documents that show one place, as a guide to model it by hand where no freely
licensed photo exists (Trevano, 2026-12-26). They are looked at only: they stay on a DRAFT release, never in git, in the mod
or in a texture. A page that refuses is left alone.
    python reference_pages.py OUT_DIR < list of addresses, one a line
"""
import hashlib, html, io, json, os, re, sys
from urllib.parse import urljoin
import requests
from PIL import Image

UA = {"User-Agent": "Mozilla/5.0 (compatible; map-photo-reference/1.0)"}
MIN_SIDE = 380           # px, smaller pictures are icons


def pictures(page, text):
    """Addresses of the pictures of an HTML page: the share picture, then every img and srcset."""
    out = re.findall(r'<meta[^>]+(?:og:image|twitter:image)[^>]+content="([^"]+)"', text)
    out += re.findall(r'<img[^>]+?(?:data-src|src)="([^"]+)"', text)
    for s in re.findall(r'srcset="([^"]+)"', text):
        out.append(s.split(",")[-1].split()[0])
    seen = {}
    for u in out:
        seen.setdefault(urljoin(page, html.unescape(u)), None)
    return [u for u in seen if u.startswith("https://")]


def main():
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    index = []
    for page in [ln.strip() for ln in sys.stdin if ln.strip()]:
        try:
            r = requests.get(page, headers=UA, timeout=60)
            r.raise_for_status()
        except Exception as e:
            print("refused", page, e, flush=True)
            continue
        kind = r.headers.get("content-type", "")
        if "pdf" in kind:
            name = hashlib.md5(page.encode()).hexdigest()[:8] + ".pdf"
            open(os.path.join(out, name), "wb").write(r.content)
            index.append({"file": name, "page": page})
            continue
        urls = [page] if kind.startswith("image/") else pictures(page, r.text)[:40]
        n = 0
        for u in urls:
            try:
                im = Image.open(io.BytesIO(requests.get(u, headers=UA, timeout=60).content)).convert("RGB")
            except Exception:
                continue
            if min(im.size) < MIN_SIDE:
                continue
            im.thumbnail((2000, 2000))
            name = hashlib.md5(u.encode()).hexdigest()[:8] + ".jpg"
            im.save(os.path.join(out, name), quality=88)
            index.append({"file": name, "page": page, "url": u})
            n += 1
        print(page, n, "pictures", flush=True)
    json.dump(index, open(os.path.join(out, "index.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
