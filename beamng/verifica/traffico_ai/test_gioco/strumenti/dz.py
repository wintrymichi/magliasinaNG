import csv, json, glob, os, math, sys
from collections import defaultdict
src = sys.argv[1]
nodes = {}
for f in glob.glob(os.path.join(src, 'nav_*.json')):
    for k, n in json.load(open(f)).items(): nodes[k] = n
res = defaultdict(list)
for path in glob.glob(os.path.join(src, 'traffic_*.csv')):
    for r in csv.DictReader(open(path)):
        a, b = r['n1'], r['n2']
        if a in nodes and b in nodes:
            pa, pb = nodes[a]['pos'], nodes[b]['pos']
            x, y, z = float(r['x']), float(r['y']), float(r['z'])
            dx, dy = pb[0]-pa[0], pb[1]-pa[1]; L = dx*dx+dy*dy
            t = 0 if L == 0 else max(0, min(1, ((x-pa[0])*dx+(y-pa[1])*dy)/L))
            ez = pa[2] + t*(pb[2]-pa[2])
            res[(a, b)].append((z - 0.5 - ez, x, y, float(r['road_dist'])))
out = []
for (a, b), v in res.items():
    dz = sorted(e[0] for e in v)
    med = dz[len(dz)//2]
    if abs(med) > 2.0 and len(v) >= 10:
        out.append((abs(med), a, b, round(med, 1), len(v), round(sum(e[1] for e in v)/len(v), 1), round(sum(e[2] for e in v)/len(v), 1), round(nodes[a]['pos'][2],1), round(nodes[b]['pos'][2],1)))
out.sort(reverse=True)
print('edge n1 n2 | dz mediano (auto - grafo) | campioni | x y medi | z nodi')
for o in out: print(o[1:])
json.dump([dict(n1=o[1], n2=o[2], dz_med=o[3], samples=o[4], x=o[5], y=o[6], z_n1=o[7], z_n2=o[8]) for o in out], open(sys.argv[2], 'w'), indent=1)
