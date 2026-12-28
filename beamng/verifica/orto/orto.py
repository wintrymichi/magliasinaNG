"""Small crops of the SWISSIMAGE orthophoto (swisstopo, open data) round places of the Malcantone map, to check the shape of a road.
list.txt: name x y half-width in metres of the map, one place a line. Run by .github/workflows/orto_ritaglio.yml (the cloud container
cannot reach swisstopo)."""
import os
import time
import requests

E0, N0, K = 2710830.0, 1094360.0, float(os.environ.get("K", "1"))
HERE = os.path.dirname(os.path.abspath(__file__))
for ln in open(os.path.join(HERE, "list.txt"), encoding="utf-8"):
    p = ln.split()
    if len(p) != 4 or ln.startswith("#"):
        continue
    x, y, h = map(float, p[1:])
    e, n, r = E0 + x * K, N0 + y * K, h * K
    q = dict(SERVICE="WMS", VERSION="1.3.0", REQUEST="GetMap", LAYERS="ch.swisstopo.swissimage", STYLES="", CRS="EPSG:2056",
             BBOX=f"{e - r},{n - r},{e + r},{n + r}", WIDTH=1000, HEIGHT=1000, FORMAT="image/jpeg")
    for t in range(3):
        a = requests.get("https://wms.geo.admin.ch/", params=q, timeout=60)
        if a.ok and a.headers.get("content-type", "").startswith("image/"):
            break
        time.sleep(5)
    else:
        raise SystemExit(f"{p[0]}: {a.status_code} {a.text[:200]}")
    with open(os.path.join(HERE, p[0] + ".jpg"), "wb") as f:
        f.write(a.content)
    print(p[0], len(a.content))
