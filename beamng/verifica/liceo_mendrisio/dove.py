"""Level coordinates of the Liceo of Mendrisio from the address search of swisstopo (the first address of its street)."""
import json, sys
import requests
sys.path.insert(0, "beamng/pipeline")
import site_photos as sp

out = {}
for q in ("Liceo cantonale Mendrisio", "Via Agostino Maspoli Mendrisio", "Via Pier Francesco Mola Mendrisio"):
    r = requests.get("https://api3.geo.admin.ch/rest/services/api/SearchServer", headers=sp.UA, timeout=60,
                     params={"searchText": q, "type": "locations", "sr": 2056, "limit": 20})
    for a in (h["attrs"] for h in r.json().get("results", [])):
        x, y = sp.local(a["lon"], a["lat"])
        out.setdefault(q, []).append([a["label"], round(x, 1), round(y, 1)])
json.dump(out, open(sys.argv[1], "w"), indent=1, ensure_ascii=False)
print(json.dumps(out, indent=1, ensure_ascii=False), file=sys.stderr)
best = [p for p in out["Via Agostino Maspoli Mendrisio"] if "Maspoli" in p[0]]
print(round(sum(p[1] for p in best) / len(best)), round(sum(p[2] for p in best) / len(best)))
