import zipfile, json, sys, math
z = zipfile.ZipFile(sys.argv[1])
pts = [tuple(map(float, p.split(':'))) for p in sys.argv[2:]]
R = 6.0
hits = {p: [] for p in pts}
for n in z.namelist():
    if not n.startswith('levels/magliaso_pura/') or not n.endswith('.json'): continue
    if not ('items.level.json' in n or 'forest4.json' in n): continue
    data = z.read(n).decode('utf-8', 'replace')
    for line in data.splitlines():
        line = line.strip().rstrip(',')
        if not line.startswith('{'): continue
        try: o = json.loads(line)
        except Exception: continue
        pos = o.get('position') or o.get('pos')
        if not pos or len(pos) < 2: continue
        for p in pts:
            d = math.hypot(pos[0] - p[0], pos[1] - p[1])
            if d < R:
                hits[p].append((round(d, 1), o.get('class') or 'forest', o.get('name') or o.get('type') or '', o.get('shapeName') or o.get('type') or '', [round(x, 1) for x in pos[:3]], n.split('magliaso_pura/')[1][:70]))
for p, h in hits.items():
    print('==', p)
    for x in sorted(h)[:12]: print('  ', x)
