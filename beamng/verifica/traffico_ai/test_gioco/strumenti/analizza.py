"""Analisi CSV del test traffico AI. Uso: python -I analizza.py <cartella traffico_test> <out.md> <eventi.csv>"""
import csv, json, math, sys, os, glob
from collections import defaultdict

src, out_md, out_ev = sys.argv[1], sys.argv[2], sys.argv[3]
DT_TELE = 25.0  # m tra due campioni = teletrasporto/respawn

def wrap(a):
    while a > 180: a -= 360
    while a < -180: a += 360
    return a

def segdist(px, py, a, b):
    ax, ay, bx, by = a[0], a[1], b[0], b[1]
    dx, dy = bx - ax, by - ay
    L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)

def load_segments(nav, pred):
    segs = []
    for k, n in nav.items():
        for o, l in n['links'].items():
            if o in nav and pred(k, o, l):
                segs.append((n['pos'], nav[o]['pos'], max(n['radius'], nav[o]['radius'])))
    return segs

def road_of(n, m=''):
    if m:
        i = 0
        while i < min(len(n), len(m)) and n[i] == m[i]: i += 1
        n = n[:i]
    return n.rstrip('0123456789_') or n

def runs(flags):
    """indici [i0,i1] di tratti consecutivi True"""
    res, i0 = [], None
    for i, f in enumerate(flags):
        if f and i0 is None: i0 = i
        if not f and i0 is not None: res.append((i0, i - 1)); i0 = None
    if i0 is not None: res.append((i0, len(flags) - 1))
    return res

ONEWAY_SAMPLES = {}
points = json.load(open(os.path.join(src, 'points.json')))
events = []
summary = {}
for path in sorted(glob.glob(os.path.join(src, 'traffic_*.csv'))):
    pname = os.path.basename(path)[8:-4]
    nav = json.load(open(os.path.join(src, f'nav_{pname}.json')))
    cars = defaultdict(list)
    for r in csv.DictReader(open(path)):
        for k in ('t', 'x', 'y', 'z', 'yaw_deg', 'speed', 'damage', 'road_dist'):
            r[k] = float(r[k])
        r['oneway'] = int(r['oneway']); r['wrongway'] = int(r['wrongway'])
        # il gioco tiene il link su un solo nodo: ricalcolo senso unico/contromano dal grafo salvato
        a, b = r['n1'], r['n2']
        l = (nav.get(a, {}).get('links', {}).get(b)) or (nav.get(b, {}).get('links', {}).get(a))
        if l and l['oneWay'] and l['inNode'] in nav and l['outNode'] in nav:
            pi, po = nav[l['inNode']]['pos'], nav[l['outNode']]['pos']
            hy = math.radians(r['yaw_deg'])
            r['oneway'] = 1
            r['wrongway'] = 1 if r['speed'] > 1 and ((po[0] - pi[0]) * math.cos(hy) + (po[1] - pi[1]) * math.sin(hy)) < 0 else 0
            ONEWAY_SAMPLES[pname] = ONEWAY_SAMPLES.get(pname, 0) + 1
        cars[r['id']].append(r)
    vicolo = None
    cant = None
    if pname.startswith('B_'):
        vicolo = load_segments(nav, lambda a, b, l: a.startswith('tlm_1052') or b.startswith('tlm_1052'))
        cant = load_segments(nav, lambda a, b, l: a.startswith('strada_cantonale') and b.startswith('strada_cantonale'))
    S = dict(cars=len(cars), samples=sum(len(v) for v in cars.values()), teleports=0, sharp=0, uturn=0, reverse=0,
             zigzag=0, wrongway=0, stopped20=0, offroad=0, crash=0, vicolo=0, moving_share=0.0)
    mv = tot = 0
    def ev(kind, car, r, extra=''):
        events.append(dict(point=pname, kind=kind, id=car, t=round(r['t'], 1), x=round(r['x'], 1), y=round(r['y'], 1),
                           speed=round(r['speed'], 1), road=road_of(r['n1'], r['n2']), n1=r['n1'], n2=r['n2'], note=extra))
    for car, rs in cars.items():
        rs.sort(key=lambda r: r['t'])
        # spezza ai teletrasporti
        segs, cur = [], [rs[0]]
        for a, b in zip(rs, rs[1:]):
            if math.hypot(b['x'] - a['x'], b['y'] - a['y']) > DT_TELE:
                S['teleports'] += 1; segs.append(cur); cur = [b]
            else:
                cur.append(b)
        segs.append(cur)
        for r in rs:
            tot += 1; mv += r['speed'] > 1
        for sg in segs:
            n = len(sg)
            if n < 3: continue
            # yaw non avvolto
            uy = [sg[0]['yaw_deg']]
            for a, b in zip(sg, sg[1:]): uy.append(uy[-1] + wrap(b['yaw_deg'] - a['yaw_deg']))
            # svolte brusche: >60 gradi in <1 s a >5 m/s
            last = -99
            j = 0
            for i in range(n):
                while sg[i]['t'] - sg[j]['t'] > 1.0: j += 1
                if i > j and abs(uy[i] - uy[j]) > 60 and min(r['speed'] for r in sg[j:i + 1]) > 5 and sg[i]['t'] - last > 2:
                    S['sharp'] += 1; last = sg[i]['t']; ev('svolta_brusca', car, sg[i], f'{abs(uy[i]-uy[j]):.0f} gradi in {sg[i]["t"]-sg[j]["t"]:.1f} s')
            # inversioni: l'auto ripassa entro 5 m da dove era 4..30 s prima, con prua opposta (>135 gradi),
            # dopo essersi allontanata di almeno 10 m (esclude rotonde, dove si torna con la stessa prua, e tornanti)
            last = -99
            for i in range(n):
                if sg[i]['speed'] < 1.5 or sg[i]['t'] - last < 15: continue
                for k in range(i - 1, -1, -1):
                    dtk = sg[i]['t'] - sg[k]['t']
                    if dtk > 30: break
                    if dtk < 4: continue
                    if math.hypot(sg[i]['x'] - sg[k]['x'], sg[i]['y'] - sg[k]['y']) < 5 and abs(wrap(sg[i]['yaw_deg'] - sg[k]['yaw_deg'])) > 135 \
                       and sg[k]['speed'] > 1.5 and max(math.hypot(r['x'] - sg[k]['x'], r['y'] - sg[k]['y']) for r in sg[k:i]) > 10:
                        S['uturn'] += 1; last = sg[i]['t']
                        ev('inversione', car, sg[i], f'ripassa in senso opposto dopo {dtk:.1f} s'); break
            # retromarcia: moto opposto alla prua per >1.5 s
            back = []
            for a, b in zip(sg, sg[1:]):
                mx, my = b['x'] - a['x'], b['y'] - a['y']
                hy = math.radians(b['yaw_deg'])
                back.append(b['speed'] > 1 and (mx * math.cos(hy) + my * math.sin(hy)) < 0)
            for i0, i1 in runs(back):
                if sg[i1 + 1]['t'] - sg[i0 + 1]['t'] > 1.5:
                    S['reverse'] += 1; ev('retromarcia', car, sg[i0 + 1], f'{sg[i1+1]["t"]-sg[i0+1]["t"]:.1f} s')
            # zig-zag: >=3 cambi di segno della velocita di imbardata (>20 gradi/s) in 4 s a >5 m/s
            rate = [0.0]
            for a, b, ya, yb in zip(sg, sg[1:], uy, uy[1:]):
                dt = max(b['t'] - a['t'], 1e-3); rate.append((yb - ya) / dt)
            last = -99
            for i in range(n):
                win = [k for k in range(i, n) if sg[k]['t'] - sg[i]['t'] <= 4.0]
                sgn = [1 if rate[k] > 20 else -1 for k in win if abs(rate[k]) > 20 and sg[k]['speed'] > 5]
                ch = sum(1 for a, b in zip(sgn, sgn[1:]) if a != b)
                if ch >= 3 and sg[i]['t'] - last > 6:
                    S['zigzag'] += 1; last = sg[i]['t']; ev('zigzag', car, sg[i], f'{ch} cambi di direzione in 4 s')
            # gira in tondo / manovre confuse: >270 gradi di rotazione totale in 15 s restando entro 15 m
            last = -99; j = 0
            for i in range(n):
                while sg[i]['t'] - sg[j]['t'] > 15.0: j += 1
                if sg[i]['t'] - last < 15 or i - j < 10: continue
                rot = sum(abs(uy[k + 1] - uy[k]) for k in range(j, i))
                spread = max(math.hypot(r['x'] - sg[j]['x'], r['y'] - sg[j]['y']) for r in sg[j:i + 1])
                if rot > 270 and spread < 15:
                    S['circling'] = S.get('circling', 0) + 1; last = sg[i]['t']
                    ev('gira_su_se_stessa', car, sg[i], f'{rot:.0f} gradi di rotazione in 15 s entro {spread:.0f} m')
            # contromano su senso unico >1 s
            for i0, i1 in runs([r['wrongway'] == 1 and r['road_dist'] < 6 for r in sg]):
                if sg[i1]['t'] - sg[i0]['t'] >= 1.0:
                    S['wrongway'] += 1; ev('contromano', car, sg[i0], f'{sg[i1]["t"]-sg[i0]["t"]:.1f} s')
            # ferme > 20 s
            for i0, i1 in runs([r['speed'] < 0.5 for r in sg]):
                d = sg[i1]['t'] - sg[i0]['t']
                if d > 20:
                    S['stopped20'] += 1; ev('ferma_20s', car, sg[i0], f'{d:.0f} s ferma')
            # fuori strada: >10 m dal centro della strada AI piu vicina per >1 s
            for i0, i1 in runs([r['road_dist'] > 10 for r in sg]):
                if sg[i1]['t'] - sg[i0]['t'] >= 1.0:
                    S['offroad'] += 1; ev('fuori_strada', car, sg[i0], f'{max(r["road_dist"] for r in sg[i0:i1+1]):.1f} m dal grafo, {sg[i1]["t"]-sg[i0]["t"]:.1f} s')
            # incidenti: aumento danno > 100 in <1 s
            j = 0; last = -99
            for i in range(n):
                while sg[i]['t'] - sg[j]['t'] > 1.0: j += 1
                if sg[i]['damage'] - sg[j]['damage'] > 100 and sg[i]['t'] - last > 3:
                    S['crash'] += 1; last = sg[i]['t']
                    # auto piu vicina in quell'istante e tipo di urto
                    best = None
                    for c2, rs2 in cars.items():
                        if c2 == car: continue
                        for r2 in rs2:
                            if abs(r2['t'] - sg[i]['t']) < 0.15:
                                dd = math.hypot(r2['x'] - sg[i]['x'], r2['y'] - sg[i]['y'])
                                if best is None or dd < best[0]: best = (dd, c2, r2)
                    kind = 'nessuna auto entro 8 m (muro/ostacolo?)'
                    if best and best[0] < 8:
                        dy = abs(wrap(best[2]['yaw_deg'] - sg[i]['yaw_deg']))
                        kind = f"con auto {best[1]} a {best[0]:.1f} m, " + ('frontale' if dy > 135 else 'tamponamento' if dy < 45 else 'laterale') + f' ({dy:.0f} gradi)'
                    ev('urto', car, sg[i], f'danno {sg[j]["damage"]:.0f} -> {sg[i]["damage"]:.0f}; {kind}')
            # vicolo (solo B)
            if vicolo:
                inv = []
                for r in sg:
                    dv = min(segdist(r['x'], r['y'], a, b) for a, b, _ in vicolo)
                    dc = min(segdist(r['x'], r['y'], a, b) - rad for a, b, rad in cant)
                    inv.append(dv < 2.5 and dc > 1.5)
                for i0, i1 in runs(inv):
                    if sg[i1]['t'] - sg[i0]['t'] >= 1.0:
                        S['vicolo'] += 1; ev('nel_vicolo', car, sg[i0], f'{sg[i1]["t"]-sg[i0]["t"]:.1f} s nel vicolo tlm_1052x')
    S['oneway_samples'] = ONEWAY_SAMPLES.get(pname, 0)
    S['moving_share'] = round(100.0 * mv / max(tot, 1), 1)
    # auto in movimento ogni 30 s
    mov = []
    for t0 in range(0, 240, 30):
        last = {}
        for car, rs in cars.items():
            for r in rs:
                if t0 <= r['t'] < t0 + 1: last[car] = r['speed']
        mov.append(f"{sum(1 for v in last.values() if v > 1)}/{len(last)}")
    S['moving_every_30s'] = ' '.join(mov)
    S['final_damage'] = {c: rs[-1]['damage'] for c, rs in cars.items() if rs[-1]['damage'] > 0}
    roads = defaultdict(int)
    for rs in cars.values():
        for r in rs: roads[road_of(r['n1'], r['n2'])] += 1
    S['top_roads'] = sorted(roads.items(), key=lambda x: -x[1])[:6]
    summary[pname] = S

with open(out_ev, 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=['point', 'kind', 'id', 't', 'x', 'y', 'speed', 'road', 'n1', 'n2', 'note'])
    w.writeheader(); w.writerows(events)
json.dump(summary, open(out_ev[:-4] + '_summary.json', 'w'), indent=1)
for p, S in summary.items():
    print(p, {k: v for k, v in S.items() if k not in ('top_roads', 'final_damage')})
    print('   danni finali', S['final_damage'], ' strade', S['top_roads'])
kinds = defaultdict(lambda: defaultdict(int))
for e in events: kinds[e['point']][e['kind']] += 1
print(json.dumps(kinds, indent=1))
