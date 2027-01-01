# get16.py <tag> <out folder>: the Lugano pack and the shared textures of a draft release, size and SHA-256 checked, idle priority
import hashlib, os, re, subprocess, sys
import time
while os.path.exists("TD_ROOT/work/runlock"): time.sleep(2)
REPO = "wintrymichi/magliasinaNG"; tag, out = sys.argv[1:3]; os.makedirs(out, exist_ok=True)
i = subprocess.run(["gh", "api", "--paginate", f"repos/{REPO}/releases?per_page=100", "--jq", f'.[]|select(.tag_name=="{tag}")|.id'], capture_output=True, text=True, check=True).stdout.split()[0]
t = subprocess.run(["gh", "api", "--paginate", f"repos/{REPO}/releases/{i}/assets?per_page=100", "--jq", r'.[]|"\(.size)\t\(.digest)\t\(.id)\t\(.name)"'], capture_output=True, text=True, check=True).stdout
for l in t.splitlines():
    s, d, a, n = l.split("\t")
    if not re.fullmatch(r"(ti_1_0(\.part\d)?\.pck|ti_1_0\.manifest\.json|textures_\d+\.pck)", n): print("left", n, s); continue
    p = os.path.join(out, n)
    with open(p, "wb") as f: subprocess.run(["gh", "api", "-H", "Accept: application/octet-stream", f"repos/{REPO}/releases/assets/{a}"], stdout=f, check=True, creationflags=0x40)
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while b := f.read(1 << 22): h.update(b)
    print("ok" if os.path.getsize(p) == int(s) and "sha256:" + h.hexdigest() == d else "BAD", n, s, flush=True)
