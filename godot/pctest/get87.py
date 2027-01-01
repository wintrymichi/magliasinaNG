# get87.py <out>: draft 506201591 by id, each file against list16.txt and GitHub's own sum; 3 at a time; files already right are kept
import hashlib, os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
R = "repos/wintrymichi/magliasinaNG/releases"; out = sys.argv[1]; os.makedirs(out, exist_ok=True)
want = {}
for l in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "list16.txt"), encoding="utf8"):
    m = re.match(r"([0-9a-f]{64})\s+\*?(\S+)(?:\s+\d+)?\s*$", l)
    if m: want[os.path.basename(m[2])] = m[1]
t = subprocess.run(["gh", "api", "--paginate", f"{R}/506201591/assets?per_page=100", "--jq", r'.[]|"\(.size)\t\(.digest)\t\(.id)\t\(.name)"'], capture_output=True, text=True, check=True).stdout
A = [l.split("\t") for l in t.splitlines()]
names = {a[3] for a in A}
print("release", len(A), "files,", sum(int(a[0]) for a in A) / 1e9, "GB; list", len(want), "| only in list", sorted(set(want) - names)[:9], "| only in release", sorted(names - set(want))[:9], flush=True)
def digest(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while b := f.read(1 << 22): h.update(b)
    return h.hexdigest()
def one(a):
    s, d, i, n = a
    if not re.fullmatch(r"[\w.\-]+", n): return "BAD name " + repr(n)
    p = os.path.join(out, n); w = want.get(n) or d.removeprefix("sha256:")
    for k in range(4):
        if os.path.exists(p) and os.path.getsize(p) == int(s) and digest(p) == w and d == "sha256:" + w: return f"ok {n}"
        with open(p, "wb") as f: subprocess.run(["gh", "api", "-H", "Accept: application/octet-stream", f"{R}/assets/{i}"], stdout=f, creationflags=0x40)
    return f"BAD {n}"
with ThreadPoolExecutor(6) as e:
    for r in e.map(one, sorted(A, key=lambda a: (not a[3].endswith(".pck"), "textures" not in a[3] and "far" not in a[3], -int(a[0])))): print(r, flush=True)
print("DONE")
