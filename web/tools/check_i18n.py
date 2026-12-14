"""Check web/i18n/*.json against the data-i18n keys of web/index.html: unknown keys, missing keys and links.

A key missing from a language file stays in English on the page (place names, numbers); this lists them so a
new or changed English text is not forgotten. Run: python3 web/tools/check_i18n.py
"""
import glob, json, os, re, sys

WEB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
html = open(os.path.join(WEB, "index.html"), encoding="utf-8").read()
keys = re.findall(r'data-i18n="([^"]+)"', html)
# href lists of each key's English text (the element's content up to its closing tag)
en = {}
for m in re.finditer(r'<(\w+)[^>]*data-i18n="([^"]+)"[^>]*>(.*?)</\1>', html, re.S):
    en[m.group(2)] = sorted(re.findall(r'href="([^"]+)"', m.group(3)))
extra = {"meta.title", "meta.description", "hero.alt"}
bad = 0
for f in sorted(glob.glob(os.path.join(WEB, "i18n", "*.json"))):
    d = json.load(open(f, encoding="utf-8"))
    unknown = sorted(set(d) - set(keys) - extra)
    missing = [k for k in keys if k not in d]
    # every link of the English text must be in the translation too
    links = [k for k, v in d.items() if k in en and sorted(re.findall(r'href="([^"]+)"', v)) != en[k]]
    print(f"{os.path.basename(f)}: {len(d)} keys, unknown {unknown or '-'}, left in English {missing or '-'}, links differ {links or '-'}")
    bad += len(unknown) + len(links)
sys.exit(1 if bad else 0)
