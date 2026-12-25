"""The school of commerce of Bellinzona by hand (icec.py): the tall house of 1960 with its salmon-pink bands, the new dark
wing on its concrete V legs, the wings to the north-east, the south pavilion, the two halls and the paved yard."""
import cadenazzo_kit as cad
import case_kit as ck
import icec_kit as k
import numpy as np
import shapely
import stazioni_kit as sk
from cadenazzo_kit import bx, chimney, finestra, rect, row, testo
from icec_kit import CONC, CONCRETE, SEDUM, SLABS, ZINC, Bar
from PIL import Image, ImageDraw
from shapely.geometry import Polygon, box
from stazioni_kit import METAL, PLASTER, Side, pl

SALMON, CREAM, GABLE = (232, 166, 142), (214, 205, 180), (202, 196, 176)
TILES, NEW_TILES = (124, 82, 66), (204, 108, 66)
GREY_ROOF = (124, 122, 118)

A_ = Bar((10646.8, 22707.0), (10682.1, 22797.7))            # the tall house and the new wing beside it
D_ = Bar((10669.6, 22818.2), (10743.7, 22797.4))            # the two-storey wing
G_ = Bar((10770.4, 22790.6), (10786.5, 22825.8))            # the grey house behind it
S_ = Bar((10617.6, 22657.6), (10634.3, 22692.1))            # the south pavilion
H_ = Bar((10774.5, 22772.6), (10797.9, 22823.5))            # the white hall
L_ = Bar((10813.5, 22739.7), (10842.2, 22803.6))            # the low hall
C_ = Bar((10674.6, 22737.4), (10684.3, 22762.4))            # the containers with classrooms


# ------------------------------------------------------------------ the tall house
A0, A1 = 3.0, 99.2                                          # its gables
E, WE, WP = 1.3, 19.6, 23.1                                 # its walls: to the yard, to the river, the stair blocks
FLOOR = [227.9, 231.6, 235.3, 239.0]
TOP = 242.7
STAIRS = ((6.9, 13.7), (87.0, 93.8))
ze_low = lambda w: 242.9 + (w - 0.4) * 0.28
ze_high = lambda w: 247.6 - (w - 9.8) * 0.283


def grid(m, d, A, s, bays, n, zt, wins, w, h, sill=1.32, rows=FLOOR, pillar=0.36, tail=None):
    """The frame of cream concrete: pillars between the bays, a beam at every floor, pink parapets, n windows a bay."""
    op, bay = [], s.L / bays
    for i, z in enumerate(rows):
        for b in range(bays):
            for q in range(n):
                x = b * bay + pillar / 2 + (q + 0.5) * (bay - pillar) / n
                op.append((rect(x, z + sill, w, h), wins[(7 * b + 3 * i + 5 * q + b * i) % len(wins)]))
    if tail:
        z, hh, cell = tail
        for b in range(bays):
            for q in range(n):
                op.append((rect(b * bay + pillar / 2 + (q + 0.5) * (bay - pillar) / n, z, w, hh), cell))
    s.wall(m, d, A, [(rows[0], zt, SALMON)], op, reveal=0.14)
    c = pl(CREAM)
    for z in (*rows, TOP):
        s.box(m, 0, s.L, z - 0.34, z + 0.06, c, 0.1)
    for z in rows:                                          # the strips between the windows of a bay
        for b in range(bays):
            for q in range(n + 1):
                x = b * bay + pillar / 2 + q * (bay - pillar) / n
                s.box(d, x - 0.09, x + 0.09, z + sill, z + sill + h, c, 0.05)
        s.box(d, 0, s.L, z + sill - 0.07, z + sill, pl((176, 170, 156)), 0.09)
        s.box(d, 0, s.L, z + sill + h, z + 3.36, c, 0.06)
    for b in range(bays + 1):
        x = b * bay
        s.box(m, max(0, x - pillar / 2), min(s.L, x + pillar / 2), rows[0] - 0.34, zt, c, 0.2)
        if b % 3 == 0 and 0 < b < bays:
            cad.downpipe(d, Side(s.uv(0, 0.18), s.uv(s.L, 0.18)), x + 0.3, 224.4, zt, (120, 104, 92))


def torre(m, d, A, z):
    a = A_
    g = 224.55
    wins = ["bl_a", "bl_b", "bl_c", "bl_b", "bl_d", "bl_c"]
    c, cg = pl(CREAM), pl(GABLE)
    # to the yard: four floors over the open ground floor
    s = Side(a.p(A0, E), a.p(A1, E))
    grid(m, d, A, s, 14, 4, ze_low(E) - 0.2, wins, 1.42, 1.98)
    x = 13.5 * s.L / 14                                      # the inscription over the last bay of the portico
    s.box(m, x - 3.0, x + 3.0, FLOOR[0] - 0.36, FLOOR[0] + 0.16, pl((226, 224, 214)), 0.26, 0)
    s.fill(d, A, "scritta", box(x - 2.9, FLOOR[0] - 0.31, x + 2.9, FLOOR[0] + 0.11), 0.272)
    x0, x1, back = A0, A1, 6.2
    for b in range(15):
        x = np.clip(b * s.L / 14, 0.22, s.L - 0.22)
        s.box(m, x - 0.22, x + 0.22, g - 2.5, FLOOR[0] - 0.3, c, 0.2, -0.45)
        Side(s.b, s.a).panel(m, PLASTER, box(s.L - x - 0.22, g - 2.5, s.L - x + 0.22, FLOOR[0] - 0.3), c, 0.45)
    m.poly_flat(PLASTER, a.quad(x0, x1, E, back), FLOOR[0] - 0.34, False, pl((226, 224, 216)))
    gf = Side(a.p(x0, back), a.p(x1, back))
    n = 66
    st = gf.L / n
    gf.wall(m, d, A, [(g - 2.5, FLOOR[0] - 0.3, (150, 152, 152))],
            [(box(i * st + 0.05, g + 0.16, (i + 1) * st - 0.05, FLOOR[0] - 0.45), "port_door" if i in (4, 5, 33, 34, 60, 61) else ("port_a", "port_b", "port_a", "port_c")[i % 4])
             for i in range(n)], reveal=0.06, mat=METAL)
    m.poly_flat(SLABS, a.quad(x0, x1, E - 0.9, back), g + 0.03, True, (232, 232, 228), 4.0)
    m.ring(CONCRETE, a.quad(x0, x1, E - 0.9, back), g - 1.5, g + 0.03, CONC, 2.0)
    # to the river, between the stair blocks: five floors and the strip under the eaves
    zt = ze_high(WE) - 0.25
    w = Side(a.p(STAIRS[1][0], WE), a.p(STAIRS[0][1], WE))
    low = [(rect((i + 0.5) * w.L / 28, 224.85, 1.9, 0.62), "cantina") for i in range(28)]
    w.wall(m, d, A, [(221.0, FLOOR[0], CREAM)], [*low, *[(rect((i + 0.5) * w.L / 28, 225.75, 2.05, 1.75), wins[(3 * i) % 6]) for i in range(28)]], reveal=0.14)
    for b in range(15):
        x = b * w.L / 14
        w.box(m, max(0, x - 0.18), min(w.L, x + 0.18), 221.5, FLOOR[0], c, 0.2)
    grid(m, d, A, w, 14, 2, zt, wins, 2.05, 1.98, tail=(243.15, 1.2, "bl_e"))
    # the last bay at each end, the recess with the round glass stairs, the blank stair block
    for q, (p0, p1) in enumerate(STAIRS):
        far = q == 1
        e0, e1 = (p1 + 1.9, A1) if far else (A0, p0 - 1.9)
        w = Side(a.p(e1, WE), a.p(e0, WE))
        grid(m, d, A, w, 1, 1, zt, wins[q:], w.L - 0.9, 1.98, rows=[224.2, *FLOOR], tail=(243.15, 1.2, "bl_e"))
        w.wall(m, d, A, [(221.0, 224.3, CREAM)], [])
        r0, r1 = (p1, e0) if far else (e1, p0)
        Side(a.p(r1, WE), a.p(r0, WE)).wall(m, d, A, [(221.0, zt, CREAM)], [])
        w = Side(a.p(p1, WP), a.p(p0, WP))
        zp = ze_high(WP) - 0.25
        w.wall(m, d, A, [(221.0, zp, CREAM)], [(rect(w.L / 2, 225.0, 1.4, 2.3), "port_door")])
        for k_, sp in ((1, p1), (-1, p0)):
            sd, G = a.gable(m, sp, k_, WE - 0.05, WP, 221.0, [(WE - 0.05, zt), (WP, zp)], CREAM)
            sd.panel(m, PLASTER, G, c)
        # the round stairs: glass between bands of concrete, landing by landing
        cs, dr = (p1, 1) if far else (p0, -1)
        t = np.linspace(-np.pi / 2, np.pi / 2, 9)
        ring = [a.p(cs + dr * 1.85 * np.cos(x) * 1.0, WE + 1.75 + 1.75 * np.sin(x) * 1.0) for x in t]
        if far:
            ring = ring[::-1]
        ring = ring[::-1]
        for i, (u, v) in enumerate(zip(ring[:-1], ring[1:])):
            sd = Side(u, v)
            if sd.n @ (dr * a.t) < -0.05:
                sd = Side(v, u)
            for f in range(5):
                zz = [224.2, *FLOOR][f] + 1.0
                sd.panel(m, PLASTER, box(0, zz - 1.3, sd.L, zz), c, 0.0)
                sd.fill(d, A, "scala_a" if (i + f) % 3 else "scala_b", box(0, zz, sd.L, zz + 2.4), -0.02)
            sd.panel(m, PLASTER, box(0, FLOOR[3] + 3.4, sd.L, zt), c)
            sd.panel(m, METAL, box(0, 225.2, sd.L, FLOOR[3] + 3.5), (52, 58, 64), -0.05)
    # the gables: four tall windows one over the other, battens under the roof
    for s_, k_ in ((A1, 1), (A0, -1)):
        ln = [(E, ze_low(E) - 0.2), (9.8, ze_low(9.8) - 0.2), (9.81, 247.4), (WE, zt)]
        sd, G = a.gable(m, s_, k_, E, WE, FLOOR[0] - 0.34, ln, GABLE, d, (TOP + 0.1, (178, 172, 154)))
        x = (12.6 - E) if k_ > 0 else (WE - 12.6)
        op = [rect(x, z + 0.55, 2.2, 2.75) for z in FLOOR]
        sd.panel(m, PLASTER, G.difference(shapely.union_all(op)), cg)
        for o in op:
            sd.rims(m, PLASTER, box(*o.buffer(1).bounds).difference(o), cg, -0.2, 0, holes_only=True)
            sd.fill(m, A, "gable_win", o, -0.2)
            sd.plate(d, o.buffer(0.12, join_style="mitre").difference(o), pl(CREAM), 0, 0.05)
        for z in (*FLOOR, TOP):
            sd.box(d, 0, sd.L, z - 0.05, z + 0.0, pl((172, 166, 148)), 0.015)
        lo = Side(a.p(s_, back), a.p(s_, WE)) if k_ > 0 else Side(a.p(s_, WE), a.p(s_, back))
        lo.wall(m, d, A, [(221.0, FLOOR[0] - 0.3, GABLE)], [])
    # the roof: old tiles, the northern bay in new ones
    lo, hi = ((0.4, 242.75), (9.9, ze_low(9.9))), ((WE + 0.75, ze_high(WE + 0.75)), (9.6, 247.62))
    s0, s1 = A0 - 0.55, A1 + 0.5
    a.stepped_roof(m, d, s0, s1, lo, hi, TILES, chunks=[(s0, 93.9, TILES), (93.9, s1, NEW_TILES)])
    for p0, p1 in STAIRS:
        a.slope(m, p0 - 0.35, p1 + 0.35, WP + 0.6, ze_high(WP + 0.6), WE + 0.7, ze_high(WE + 0.7), TILES)
        q = (p1 + 0.3, p1 + 2.1) if p0 > 50 else (p0 - 2.1, p0 - 0.3)
        a.slope(m, *q, WP + 0.1, ze_high(WP + 0.1), WE + 0.7, ze_high(WE + 0.7), TILES)
    for s_, w_, ww in ((73.0, 12.6, 1.1), (77.4, 12.0, 0.9), (14.0, 11.8, 0.8)):
        u, v = a.p(s_, w_)
        chimney(m, u, v, 245.6, 248.6, ww, (170, 154, 138))
    for i, s_ in enumerate(np.arange(8, 97, 6.4)):         # skylights and vents in the tiles
        w_ = 4.4 + 1.6 * (i % 2)
        a.plane(d, METAL, [(s_, w_, ze_low(w_) + 0.12), (s_ + 0.8, w_, ze_low(w_) + 0.12), (s_ + 0.8, w_ + 0.9, ze_low(w_ + 0.9) + 0.12), (s_, w_ + 0.9, ze_low(w_ + 0.9) + 0.12)], (118, 136, 150))


# ------------------------------------------------------------------ the new wing
W0, W1 = 29.3, 44.8
S0, S1 = -11.8, 118.6
SOF, ROOF_Z, BEND = 227.05, 231.75, 100.0
LEAN = 1.3
top_z = lambda s: ROOF_Z + max(0.0, s - BEND) * 4.85 / (S1 + LEAN - BEND)


def seams(d, s, G, step, col, o=0.0, x0=0.25):
    """The standing seams of a metal wall over the outline G."""
    for x in np.arange(x0, s.L, step):
        h = G.intersection(box(x - 0.005, -999, x + 0.005, 999))
        if not h.is_empty:
            s.box(d, x - 0.018, x + 0.018, h.bounds[1], h.bounds[3], col, o + 0.045, o, METAL)


def ala_nuova(m, d, A, z):
    a = A_
    lt, dk = (196, 198, 198), tuple(int(c * 0.72) for c in ZINC)
    Ltot = S1 - S0
    # the long sides. x runs from the left of who looks at them
    for west in (True, False):
        w = W1 if west else W0
        s = Side(a.p(S1, w), a.p(S0, w)) if west else Side(a.p(S0, w), a.p(S1, w))
        X = (lambda q: S1 - q) if west else (lambda q: q - S0)
        sgn = -1 if west else 1
        band = lambda lo, hi: Polygon([(X(S0), lo(S0)), (X(BEND), lo(BEND)), (X(S1 + LEAN * (lo(S1) - SOF) / 9.6), lo(S1)), (X(S1 + LEAN * (hi(S1) - SOF) / 9.6), hi(S1)), (X(BEND), hi(BEND)), (X(S0), hi(S0))]).buffer(0)
        sill = band(lambda q: SOF, lambda q: SOF + 0.62)
        mid = band(lambda q: SOF + 0.62, lambda q: top_z(q) - 0.85)
        top = band(lambda q: top_z(q) - 0.85, lambda q: top_z(q) + 0.12)
        jamb = shapely.union_all([box(X(S0) if west else 0, SOF, X(S0) + (-0.55 if west else 0.55), 260).intersection(mid) if west else box(0, SOF, 0.55, 260).intersection(mid),
                                  (box(-2, SOF, 0.55, 260) if west else box(Ltot - 0.55, SOF, Ltot + 2, 260)).intersection(mid)])
        mid = mid.difference(jamb)
        s.plate(m, shapely.union_all([sill, top, jamb]), ZINC, -0.3, 0.0, METAL)
        for G in (sill, top):
            seams(d, s, G, 0.62, dk)
        ops, pan = [], []
        n = 60
        mod = (Ltot - 1.6) / n
        for i in range(n):
            q = S1 - 0.8 - (i + 0.5) * mod                   # along the wing, from the north
            x = X(q)
            if q > BEND - 6:                                 # the hall: glass between twin fins
                o = rect(x, SOF + 0.72, 1.25, 2.45)
                ops.append((o, "aula" if i % 3 else "aula_b"))
            elif west or not (-2 < q < 8 or 84 < q < 98):
                o = rect(x, SOF + 0.66, 1.62, 3.1)
                ops.append((o, ("lama", "lama", "lama", "lama_ap", "lama")[(i * 3 + i // 7) % 5]))
            else:
                continue
            pan.append(x)
        s.panel(m, METAL, mid.difference(shapely.union_all([o for o, _ in ops])), lt, -0.22)
        for o, c in ops:
            s.fill(m, A, c, o, -0.3)
            x0, z0, x1, z1 = o.bounds
            for x in (x0 - 0.13, x1 + 0.03):
                bx(d, s, x, x + 0.1, z0 - 0.04, z1 + 0.12, (206, 208, 208), 0.0, -0.22)
    # the ends: dark seams, the south one with its square window
    zs, zn = ROOF_Z + 0.12, top_z(S1 + LEAN) + 0.12
    s = Side(a.p(S0, W1), a.p(S0, W0))
    win = rect(s.L * 0.47, 228.35, 2.9, 2.45)
    G = box(0, SOF, s.L, zs).difference(win)
    s.panel(m, METAL, G, ZINC)
    s.rims(m, METAL, box(*win.buffer(1).bounds).difference(win), dk, -0.55, 0.0, holes_only=True)
    s.fill(m, A, "finestrone", win, -0.55)
    s.plate(d, win.buffer(0.07, join_style="mitre").difference(win), (120, 122, 126), 0, 0.05, METAL)
    seams(d, s, box(0, SOF, s.L, 228.35).union(G.difference(box(win.bounds[0], 0, win.bounds[2], 999))), 0.5, dk)
    seams(d, s, box(win.bounds[0], win.bounds[3], win.bounds[2], zs), 0.5, dk, x0=win.bounds[0] + 0.2)
    P = lambda q, w, zz: a.P(q, w, zz)
    m.face(METAL, P(S1, W0, SOF), P(S1, W1, SOF), P(S1 + LEAN, W1, zn), P(S1 + LEAN, W0, zn), (*(a.t * 1.0), -0.13), ZINC)
    for w in np.arange(W0 + 0.25, W1, 0.5):
        for o in (0.0,):
            m_ = 0.018
            lo, hi = (S1 + 0.045, SOF), (S1 + LEAN + 0.045, zn)
            d.face(METAL, P(lo[0], w - m_, lo[1]), P(lo[0], w + m_, lo[1]), P(hi[0], w + m_, hi[1]), P(hi[0], w - m_, hi[1]), (*a.t, -0.1), dk)
            for q in (-1, 1):
                d.face(METAL, P(S1, w + q * m_, lo[1]), P(lo[0], w + q * m_, lo[1]), P(hi[0], w + q * m_, hi[1]), P(S1 + LEAN, w + q * m_, hi[1]), (*(q * a.n), 0), dk)
    # under it: the soffit, the legs, the concrete cores
    m.poly_flat(CONCRETE, a.quad(S0, S1, W0, W1), SOF, False, (214, 211, 203), 4.0)
    n = 18
    for row_w in (W1 - 1.1, W1 - 9.4):
        for i in range(n):
            q = S0 + 3.0 + i * (Ltot - 7.0) / (n - 1)
            if row_w < W1 - 5 and 1 < i < n - 2:
                continue
            k_ = -1 if i >= n / 2 else 1
            zg = z(*a.p(q, row_w)) - 0.4
            for e0, e1, t0, t1 in ((0.0, 0.5, 0.0, 0.5), (0.2, 0.75, 1.25, 1.95)):
                for y0, y1 in ((-0.24, 0.24),):
                    c = [(q + k_ * e0, zg), (q + k_ * e1, zg), (q + k_ * t1, SOF), (q + k_ * t0, SOF)]
                    for yy, sg in ((y0, -1), (y1, 1)):
                        m.face(CONCRETE, *[P(c_[0], row_w + yy, c_[1]) for c_ in c], (*(sg * a.n), 0), CONC, 2.0)
                    for (i0, i1), sg in (((1, 2), k_), ((0, 3), -k_)):
                        m.face(CONCRETE, P(c[i0][0], row_w + y0, c[i0][1]), P(c[i0][0], row_w + y1, c[i0][1]), P(c[i1][0], row_w + y1, c[i1][1]), P(c[i1][0], row_w + y0, c[i1][1]),
                               (*(sg * a.t), 0), CONC, 2.0)
    for q0, q1, w0, w1 in ((-6.0, 17.0, W0 + 0.6, W0 + 4.6), (24.0, 48.0, W0 + 0.6, W0 + 3.4), (56.0, 78.0, W0 + 0.6, W0 + 3.4), (84.0, 106.0, W0 + 0.6, W0 + 4.6)):
        a.box(m, q0, q1, w0, w1, 221.5, SOF, CONC, CONCRETE, top=False)
        s = Side(a.p(q1, w1), a.p(q0, w1))
        for x in (3.0, s.L * 0.55, s.L - 4.0):
            s.plate(d, box(x, 224.0, x + 1.9, 226.3), (150, 153, 156), 0, 0.03, METAL)
    # the roof: sedum, then the grey metal that rises over the hall
    a.plane(m, SEDUM, [(S0 + 0.3, W0 + 0.3, ROOF_Z), (BEND, W0 + 0.3, ROOF_Z), (BEND, W1 - 0.3, ROOF_Z), (S0 + 0.3, W1 - 0.3, ROOF_Z)], (255, 255, 255), 5.0)
    zt = top_z(S1 + LEAN)
    a.plane(m, METAL, [(BEND, W0 + 0.3, ROOF_Z), (S1 + LEAN - 0.3, W0 + 0.3, zt), (S1 + LEAN - 0.3, W1 - 0.3, zt), (BEND, W1 - 0.3, ROOF_Z)], (122, 128, 134))
    for w in np.arange(W0 + 0.8, W1 - 0.4, 0.55):
        for q in (-1, 1):
            d.face(METAL, P(BEND, w + q * 0.02, ROOF_Z), P(S1 + LEAN - 0.3, w + q * 0.02, zt), P(S1 + LEAN - 0.3, w, zt + 0.05), P(BEND, w, ROOF_Z + 0.05), (*(q * a.n), 0.5), (100, 106, 112))
    for w0, w1 in ((W0, W0 + 0.3), (W1 - 0.3, W1)):         # the capping of the edges
        for q0, q1 in ((S0, BEND), (BEND, S1 + LEAN)):
            a.plane(m, METAL, [(q0, w0, top_z(q0) + 0.12), (q1, w0, top_z(q1) + 0.12), (q1, w1, top_z(q1) + 0.12), (q0, w1, top_z(q0) + 0.12)], (112, 116, 120))
            wi = w1 if w0 == W0 else w0
            m.face(METAL, P(q0, wi, top_z(q0) - 0.02), P(q1, wi, top_z(q1) - 0.02), P(q1, wi, top_z(q1) + 0.12), P(q0, wi, top_z(q0) + 0.12), (*((1 if w0 == W0 else -1) * a.n), 0), (112, 116, 120))
    a.box(m, S0, S0 + 0.3, W0, W1, ROOF_Z - 0.02, ROOF_Z + 0.12, (112, 116, 120))
    a.plane(m, METAL, [(S1 + LEAN - 0.3, W0, zt + 0.12), (S1 + LEAN, W0, zt + 0.12), (S1 + LEAN, W1, zt + 0.12), (S1 + LEAN - 0.3, W1, zt + 0.12)], (112, 116, 120))
    for i in range(12):                                     # skylights, solar panels, vents
        q = -4.4 + 8.05 * i
        a.box(d, q - 0.75, q + 0.75, 33.1, 34.6, ROOF_Z, ROOF_Z + 0.32, (196, 198, 200), top=False)
        a.box(d, q - 0.8, q + 0.8, 33.05, 34.65, ROOF_Z + 0.32, ROOF_Z + 0.38, (126, 146, 162))
    a.box(d, -8.2, 22.4, 38.6, 42.8, ROOF_Z, ROOF_Z + 0.06, (176, 172, 164), PLASTER)
    for i in range(18):
        q = -7.6 + 1.68 * i
        a.plane(d, "mp_kit_pv", [(q, 38.9, ROOF_Z + 0.12), (q + 1.05, 38.9, ROOF_Z + 0.34), (q + 1.05, 42.5, ROOF_Z + 0.34), (q, 42.5, ROOF_Z + 0.12)], (255, 255, 255), 1.0)
    for q in (12.0, 97.0):
        u, v = a.p(q, 31.0)
        m.tube(METAL, [m.F.W(u, v, ROOF_Z), m.F.W(u, v, ROOF_Z + 1.1)], 0.55, (196, 200, 202), 12)
        m.poly_flat(METAL, [(u + 0.55 * np.cos(t), v + 0.55 * np.sin(t)) for t in np.linspace(0, 2 * np.pi, 13)[:-1]], ROOF_Z + 1.1, True, (210, 214, 216))


def collegamenti(m, d, A, z):
    """The two glazed bridges from the tall house to the new wing."""
    a = A_
    zf, zr = 227.6, 232.3
    for q0, q1, face in ((3.2, 6.8, "s"), (94.0, 97.6, "n")):
        for sd in a.sides(q0, q1, WE, W0):
            if abs(sd.n @ a.t) < 0.5:
                continue
            n = 6
            st = sd.L / n
            sd.box(m, 0, sd.L, zf - 0.35, zf + 0.12, (196, 198, 198), 0.02, 0, METAL)
            sd.box(m, 0, sd.L, zr - 0.75, zr + 0.1, (196, 198, 198), 0.02, 0, METAL)
            for i in range(n):
                sd.fill(m, A, "ponte_vetro", box(i * st + 0.04, zf + 0.12, (i + 1) * st - 0.04, zr - 0.75), -0.05)
                bx(d, sd, i * st - 0.04, i * st + 0.04, zf, zr - 0.7, (178, 181, 183), 0.03, -0.05)
        P = a.quad(q0, q1, WE, W0)
        m.poly_flat(CONCRETE, P, zf - 0.35, False, CONC, 2.0)
        m.flat_roof(P, zr, (170, 162, 150), parapet=0.1, coping=0.15, wall_col=(196, 198, 198))
    # the strip of the courtyard between the houses: a terrace of gravel with its beds
    zt = 224.35
    m.poly_flat(PLASTER, a.quad(14.0, 86.8, WE, W0), zt, True, pl((172, 164, 150)))
    rng = np.random.default_rng(7)
    for q in np.arange(18, 86, 7.5):
        u, v = a.p(q, 25.4 + rng.uniform(-1.5, 1.5))
        m.blob("mp_kit_leaf", m.F.W(u, v, zt + 0.7), (1.0, 1.0, 1.1), (78, 100, 52), rng, k=6)


# ------------------------------------------------------------------ the other houses
def due_piani(m, d, A, z):
    """The two-storey wing: white upright battens, pink panels between the windows, tiles; the low link to the tall house."""
    a = D_
    g, zf = 224.4, 227.3
    white = (226, 226, 220)
    wl, wh, s1 = 1.7, 22.3, 75.4
    lo, hi = ((1.1, 229.95), (9.3, 232.2)), ((23.0, 230.85), (9.0, 234.75))
    zl, zh = 230.0, 230.95
    for s, zt in ((Side(a.p(0.4, wl), a.p(s1, wl)), zl), (Side(a.p(s1, wh), a.p(0.4, wh)), zh)):
        n = 26
        st = s.L / n
        op = [(rect((i + 0.5) * st, f + 0.95, 1.5, 1.35), ("bl_b", "bl_a", "bl_c")[(i + (f > 226)) % 3]) for f in (g, zf) for i in range(n)]
        for i in ((3, 17) if zt == zl else (2, 14, 22)):
            op[i] = (rect((i + 0.5) * st, g + 0.08, 1.7, 2.35), "port_door")
        s.wall(m, d, A, [(221.5, zt, white)], op, reveal=0.12)
        for f in (g, zf):
            for i in range(n):
                s.plate(d, box((i + 0.5) * st - 0.75, f + 0.12, (i + 0.5) * st + 0.75, f + 0.9), pl(SALMON), 0, 0.03)
        for x in np.arange(st / 2 - 1.0, s.L, st):
            for q in (0, st - 1.0 + 0.4):
                s.box(d, x + q - 0.05, x + q + 0.05, g, zt, pl((206, 206, 200)), 0.07)
        s.box(d, 0, s.L, zf - 0.1, zf + 0.1, pl(CREAM), 0.06)
    for q, k_ in ((s1, 1), (0.4, -1)):
        sd, G = a.gable(m, q, k_, wl, wh, 221.5, [(wl, zl), (9.15, 232.0), (9.16, 234.5), (wh, zh)], white, d, (g, (206, 206, 200)))
        op = [rect(x, f + 0.95, 1.5, 1.35) for f in (g, zf) for x in (4.5, 10.3, 16.1)]
        sd.panel(m, PLASTER, G.difference(shapely.union_all(op)), pl(white))
        for o in op:
            sd.fill(m, A, "bl_b", o, -0.02)
    a.stepped_roof(m, d, -0.2, s1 + 0.6, lo, hi, (120, 80, 66))
    for i in range(12):
        q = 3.5 + 6.1 * i
        w = 11.5
        zz = 234.75 - (w - 9.0) * 0.279
        a.plane(d, METAL, [(q, w, zz + 0.1), (q + 1, w, zz + 0.1), (q + 1, w + 1.2, zz - 0.235), (q, w + 1.2, zz - 0.235)], (120, 140, 156))
    for q in (33.0, 60.0):
        chimney(m, *a.p(q, 13.0), 232.6, 235.4, 0.8, (176, 160, 146))
    # the link: a dark flat roof on a low wall with windows
    P = a.quad(0.2, 12.4, -13.4, wl)
    zr = 229.1
    for s in k.cad.sides(P):
        n = max(2, int(s.L / 2.6))
        s.wall(m, d, A, [(221.5, zr - 0.3, white)], [(rect((i + 0.5) * s.L / n, g + 0.95, 1.7, 1.5), "bl_b") for i in range(n)], reveal=0.1)
        for i in range(n):
            s.plate(d, box((i + 0.5) * s.L / n - 0.85, g + 0.15, (i + 0.5) * s.L / n + 0.85, g + 0.9), pl(SALMON), 0, 0.03)
    Q = a.quad(-0.4, 12.9, -13.9, wl)
    m.ring(METAL, Q, zr - 0.3, zr, (92, 90, 88))
    m.poly_flat(PLASTER, Q, zr - 0.3, False, pl((190, 184, 172)))
    m.flat_roof(Q, zr, (104, 98, 90), parapet=0.0)
    # the ramp from the yard, with its railing
    s = Side(a.p(26.6, -14.0), a.p(26.6, wl))
    zg = z(*s.uv(0, 0)) if z else g
    for i in range(6):
        x0, x1 = i * s.L / 6, (i + 1) * s.L / 6
        f0 = zg + (zf - zg) * i / 6
        f1 = zg + (zf - zg) * (i + 1) / 6
        m.face(CONCRETE, s.P(x0, f0, -1.0), s.P(x1, f1, -1.0), s.P(x1, f1, 1.0), s.P(x0, f0, 1.0), (0, 0, 1), CONC, 2.0)
        for o, sg in ((1.0, 1), (-1.0, -1)):
            m.face(CONCRETE, s.P(x0, f0 - 0.25, o), s.P(x1, f1 - 0.25, o), s.P(x1, f1, o), s.P(x0, f0, o), (*(sg * s.n), 0), CONC, 2.0)
            sk.rail(d, d, [tuple(s.uv(x0, o)), tuple(s.uv(x1, o))], (f0 + f1) / 2, 1.0)


def casa_grigia(m, d, A, z):
    a = G_
    g, wl, wh, s0, s1 = 224.6, 0.6, 15.4, 0.6, 38.8
    zl, zh = 233.0, 233.1
    col = (214, 210, 198)
    for s, zt in ((Side(a.p(s0, wl), a.p(s1, wl)), zl), (Side(a.p(s1, wh), a.p(s0, wh)), zh)):
        s.wall(m, d, A, [(221.5, zt, col)], [q for f in range(3) for q in row(s.L, 11, g + 0.2 + 2.75 * f + 0.9, 2.2, 1.35, ["bl_a", "bl_b", "bl_c"][f:])], reveal=0.12)
        for f in range(1, 3):
            s.box(d, 0, s.L, g + 0.1 + 2.75 * f, g + 0.35 + 2.75 * f, pl(CREAM), 0.05)
    for q, k_ in ((s1, 1), (s0, -1)):
        sd, G = a.gable(m, q, k_, wl, wh, 221.5, [(wl, zl), (6.9, 234.3), (6.91, 235.5), (wh, zh)], col)
        op = [rect(x, g + 0.2 + 2.75 * f + 0.9, 1.4, 1.35) for f in range(3) for x in (5.0, 10.0)]
        sd.panel(m, PLASTER, G.difference(shapely.union_all(op)), pl(col))
        for o in op:
            sd.fill(m, A, "bl_a", o, -0.02)
    a.stepped_roof(m, d, s0 - 0.6, s1 + 0.6, ((0.0, 232.95), (7.0, 234.5)), ((16.0, 232.95), (6.8, 235.8)), GREY_ROOF, step=(130, 128, 122))
    # the low glazed link to the next house
    P = a.quad(3.6, 12.6, wh, 27.5)
    for s in k.cad.sides(P):
        n = max(2, int(s.L / 1.9))
        s.wall(m, d, A, [(221.5, 228.6, (150, 152, 152))], [(rect((i + 0.5) * s.L / n, g + 0.2, s.L / n - 0.12, 3.3), "port_a") for i in range(n)], reveal=0.06, mat=METAL)
    m.flat_roof(P, 228.6, (150, 146, 138), parapet=0.3, wall_col=(176, 178, 178))


def padiglione(m, d, A, z):
    """The south pavilion: cream walls with rows of small windows, new orange tiles; the flat canopy to the tall house."""
    a = S_
    g, wl, wh, s0, s1 = 224.4, 1.6, 15.2, 4.0, 38.2
    ze, col = 235.2, (222, 212, 188)
    fl = (g + 0.4, g + 3.9, g + 7.3)
    for s in (Side(a.p(s0, wl), a.p(s1, wl)), Side(a.p(s1, wh), a.p(s0, wh))):
        n = 11
        op = [q for f in fl for q in row(s.L, n, f + 0.95, 1.25, 1.55, ["pav_a", "pav_b", "pav_a", "pav_c"])]
        s.wall(m, d, A, [(221.5, ze, col)], op, reveal=0.16)
        for f in fl:
            for i in range(n):
                x = (i + 0.5) * s.L / n
                s.plate(d, box(x - 0.62, f + 0.05, x + 0.62, f + 0.92), pl(SALMON), 0, 0.02)
            s.box(d, 0, s.L, f + 2.95, f + 3.2, pl((206, 198, 176)), 0.05)
    for q, k_ in ((s1, 1), (s0, -1)):
        sd, G = a.gable(m, q, k_, wl, wh, 221.5, [(wl, ze), (8.4, 236.85), (wh, ze)], col)
        sd.panel(m, PLASTER, G, pl(col))
    for w0, w1 in ((0.7, 8.4), (16.1, 8.4)):
        a.slope(m, s0 - 0.7, s1 + 0.7, w0, 235.05, w1, 237.0, NEW_TILES, trim=(222, 214, 196))
        a.gutter(d, s0 - 0.7, s1 + 0.7, w0, 234.95, (150, 100, 74))
    d.tube(k.ROOF, [d.F.W(*a.P(s0 - 0.7, 8.4, 237.0)), d.F.W(*a.P(s1 + 0.7, 8.4, 237.0))], 0.1, NEW_TILES, 6)
    for q, w in ((9.0, 6.4), (16.0, 10.2), (25.0, 6.6), (32.0, 9.8), (35.0, 6.4)):
        chimney(m, *a.p(q, w), 235.8, 237.7, 0.55, (190, 176, 160))
    # the canopy over the way to the tall house
    P = [a.p(38.2, 2.2), a.p(38.2, 14.2), A_.p(2.9, 19.2), A_.p(2.9, 7.4)]
    P = k.cad.ccw(P)
    zr = 229.25
    m.ring(CONCRETE, P, zr - 0.45, zr, (206, 200, 186), 2.0)
    m.poly_flat(PLASTER, P, zr - 0.45, False, pl((224, 220, 208)))
    m.flat_roof(P, zr, (164, 156, 144), parapet=0.0)
    ax, bx_ = np.array(P[0]), None
    for i in range(2):
        for w in (3.0, 13.4):
            p = np.array(a.p(38.2, w)) * (1 - (0.3 + 0.45 * i)) + np.array(A_.p(2.9, 8.0 + (w - 3.0) * 1.0)) * (0.3 + 0.45 * i)
            m.box(CONCRETE, p[0] - 0.2, p[0] + 0.2, p[1] - 0.2, p[1] + 0.2, 221.5, zr - 0.45, CONC, 2.0, skip=("-z", "+z"))


def palestra(m, d, A, z):
    """The white hall: closed upright panels, a band of glass under the flat roof."""
    a = H_
    g = 224.5
    P = a.quad(0.4, 55.6, 0.4, 38.6)
    for i, s in enumerate(k.cad.sides(P)):
        n = int(s.L / 4.0)
        st = s.L / n
        s.wall(m, d, A, [(221.5, 237.4, (222, 222, 216))], [(box(j * st + 0.2, 234.6, (j + 1) * st - 0.2, 236.8), "nastro") for j in range(n)]
               + ([(rect(s.L * 0.5, g + 0.05, 3.6, 2.7), "port_door")] if i in (0, 3) else []), reveal=0.12)
        s.box(m, 0, s.L, 221.5, g + 0.9, CONC, 0.05, 0, CONCRETE)
        for j in range(n + 1):
            s.box(m, max(0, j * st - 0.2), min(s.L, j * st + 0.2), 221.5, 237.4, pl((196, 194, 186)), 0.22)
        for x in np.arange(0.5, s.L, 1.0):
            s.box(d, x - 0.02, x + 0.02, g + 0.9, 234.6, pl((190, 190, 184)), 0.03)
        s.box(m, -0.3, s.L + 0.3, 237.0, 238.1, (206, 206, 200), 0.3, 0, METAL)
    m.flat_roof(a.quad(0.1, 55.9, 0.1, 38.9), 237.9, (226, 224, 216), parapet=0.2, wall_col=(206, 206, 200))
    for q in np.arange(6, 54, 9.0):
        for w in (10.0, 28.0):
            a.box(d, q - 0.9, q + 0.9, w - 0.9, w + 0.9, 237.9, 238.5, (206, 210, 212))


def sala_bassa(m, d, A, z):
    a = L_
    g = 224.5
    for s in k.cad.sides(a.quad(0.3, 69.7, 0.3, 25.4)):
        n = int(s.L / 3.2)
        s.wall(m, d, A, [(221.5, 231.5, (206, 202, 190))], row(s.L, n, g + 3.4, 2.7, 2.0, ["nastro"]) + [(rect(s.L * 0.3, g + 0.05, 3.0, 2.8), "port_door")], reveal=0.12)
        s.box(d, 0, s.L, g + 3.1, g + 3.35, pl(CREAM), 0.06)
        s.box(m, -0.1, s.L + 0.1, 231.0, 231.75, (150, 150, 146), 0.12, 0, METAL)
    m.flat_roof(a.quad(0.3, 69.7, 0.3, 25.4), 231.5, (158, 154, 146), parapet=0.25, wall_col=(150, 150, 146))
    for q in np.arange(8, 66, 11.0):
        a.box(d, q - 1.2, q + 1.2, 8.0, 10.0, 231.5, 232.1, (190, 194, 196))
        a.box(d, q - 0.8, q + 0.8, 17.0, 18.6, 231.5, 232.4, (190, 194, 196))


def container(m, d, A, z):
    """The classrooms in white containers on the lawn, two storeys, with the outside stairs."""
    a = C_
    g, col = 224.55, (232, 232, 228)
    L, W = 26.6, 12.6
    for i, s in enumerate(a.sides(0, L, 0, W)):
        n = max(4, round(s.L / 3.0))
        st = s.L / n
        op = [(rect((j + 0.5) * st, g + 0.15 + 2.9 * f + 0.9, 1.7, 1.2), ("bl_b", "bl_a", "bl_c")[(j + f) % 3]) for f in (0, 1) for j in range(n)] if i in (0, 2) else []
        s.wall(m, d, A, [(222.0, 230.35, col)], op, reveal=0.05, mat=METAL)
        for f in (0, 1):
            for j in range(n + 1):
                s.box(d, max(0, j * st - 0.09), min(s.L, j * st + 0.09), g + 2.9 * f, g + 2.9 * f + 2.88, (206, 208, 206), 0.03, 0, METAL)
            s.box(d, 0, s.L, g + 2.9 * f + 2.72, g + 2.9 * f + 2.92, (190, 194, 194), 0.05, 0, METAL)
    m.flat_roof(a.quad(-0.1, L + 0.1, -0.1, W + 0.1), 230.35, (214, 206, 190), parapet=0.08, wall_col=(190, 194, 194))
    for j in range(1, 9):
        a.box(d, j * L / 9 - 0.06, j * L / 9 + 0.06, 0, W, 230.35, 230.45, (180, 186, 190))
    a.box(m, 17.0, 20.0, W, W + 3.2, 222.0, 230.0, (214, 216, 214))


YARD = [(82.6, 91.0), (92.6, 103.0), (92.0, 108.4), (95.6, 106.6), (116.4, 78.8), (121.5, 72.0), (118.0, 66.0), (99.6, 74.6), (77.0, 81.0), (70.0, 62.0),
        (47.2, 4.6), (46.0, 5.0), (47.4, 8.6)]


def paved():
    """The hard ground of the school: under and beside the new wing, the court between the houses, the yard."""
    return [Polygon(A_.quad(S0 - 1.0, S1 + 16.0, 20.0, W1 + 0.4)), Polygon(YARD).buffer(0)]


def piazzale(m, d, A, z):
    """The yard of broken gneiss slabs, the bay lines beside and under the new wing."""
    a = A_
    keep = Polygon(YARD).buffer(0).difference(shapely.union_all([Polygon(a.quad(A0, A1, E - 0.95, WE)), Polygon(D_.quad(-1, 77, 0, 24))]))
    for q in sk._polys(keep):
        k.drape(d, q.exterior.coords[:-1], z, SLABS, (246, 246, 242), up=0.05, node=2.0, tile=2.6)
    for s in np.arange(S0 + 2.0, S1, 2.5):
        k.line(d, a.p(s, W1 - 5.4), a.p(s, W1 - 0.3), z)
    k.line(d, a.p(S0 + 2.0, W1 - 5.4), a.p(S1 - 2.1, W1 - 5.4), z)


def outline(*bars):
    return shapely.union_all([Polygon(q) for q in bars]).buffer(0.05, join_style="mitre")


BUILDINGS = [
    ("Torre", outline(A_.quad(-0.5, 100.0, 0.2, 20.4), A_.quad(5.0, 14.3, 19, 23.6), A_.quad(86.4, 96.0, 19, 23.6)), 219.0, 252.0, torre),
    ("AlaNuova", A_.quad(S0 - 0.3, S1 + 1.6, W0 - 0.1, W1 + 0.2), 219.0, 240.0, ala_nuova),
    ("Ponti", A_.quad(-0.4, 100.0, 19.0, 30.0), 219.0, 240.0, collegamenti),
    ("DuePiani", outline(D_.quad(-0.4, 76.8, 0.4, 23.2), D_.quad(-0.6, 13.0, -14.2, 1.0)), 219.0, 238.0, due_piani),
    ("Grigia", outline(G_.quad(-0.4, 39.8, -0.3, 16.4), G_.quad(3.0, 13.0, 15, 28.4)), 219.0, 239.0, casa_grigia),
    ("Padiglione", outline(S_.quad(3.0, 39.2, 0.4, 16.4), S_.quad(38.0, 50.0, 2.0, 14.4)), 219.0, 241.0, padiglione),
    ("Palestra", H_.quad(0, 56, 0, 39), 219.0, 243.0, palestra),
    ("SalaBassa", L_.quad(-0.2, 70.3, -0.1, 26), 219.0, 236.0, sala_bassa),
    ("Container", outline(A_.quad(4.5, 60.0, -13.2, -1.5)), 219.0, 234.0, container),
    ("Piazzale", [(60, 60), (60.4, 60), (60.4, 60.4), (60, 60.4)], 0.0, 1.0, piazzale),
]


def textures():
    rng = np.random.default_rng(1960)
    A = k.atlas()
    fr = (106, 104, 100)
    A.put("scritta", testo("Istituto cantonale di economia e commercio", 1160, 84, (226, 224, 214, 255), (58, 58, 60), 50))
    A.put("bl_a", finestra(256, 200, rng, fr, 2, blind=0.0, base=(46, 54, 60)))
    A.put("bl_b", finestra(256, 200, rng, fr, 2, blind=0.98, blind_col=(196, 194, 186)))
    A.put("bl_c", finestra(256, 200, rng, fr, 2, blind=0.45, blind_col=(196, 194, 186)))
    A.put("bl_d", finestra(256, 200, rng, fr, 2, blind=0.2, blind_col=(196, 194, 186), curtain=0.12))
    A.put("bl_e", finestra(256, 128, rng, fr, 2, base=(38, 42, 46)))
    A.put("cantina", finestra(230, 80, rng, (120, 118, 112), 2, base=(30, 32, 36), sky=20))
    A.put("gable_win", _gable(rng))
    for n_, t in (("port_a", 0.0), ("port_b", 0.0), ("port_c", 0.3)):
        A.put(n_, _portico(rng, t))
    A.put("port_door", finestra(200, 280, rng, (112, 114, 114), 2, base=(34, 40, 46), sky=40, trans=0.25))
    A.put("scala_a", finestra(110, 300, rng, (70, 72, 74), 1, base=(42, 50, 58), sky=80, trans=0.5))
    A.put("scala_b", finestra(110, 300, rng, (70, 72, 74), 1, base=(58, 68, 78), sky=90, trans=0.5))
    A.put("lama", k.louvre(200, 380))
    A.put("lama_ap", k.louvre(200, 380, open_=0.55))
    A.put("aula", finestra(150, 300, rng, (190, 192, 192), 1, base=(72, 50, 36), sky=36))
    A.put("aula_b", finestra(150, 300, rng, (190, 192, 192), 1, base=(56, 52, 46), sky=60))
    A.put("finestrone", finestra(420, 360, rng, (96, 98, 100), 1, base=(48, 52, 46), sky=60, bar=9))
    A.put("ponte_vetro", finestra(240, 420, rng, (176, 180, 182), 1, base=(56, 70, 78), sky=90))
    A.put("pav_a", finestra(170, 210, rng, (232, 230, 222), 2, blind=0.0))
    A.put("pav_b", finestra(170, 210, rng, (232, 230, 222), 2, blind=0.8, blind_col=(208, 204, 192)))
    A.put("pav_c", finestra(170, 210, rng, (232, 230, 222), 2, blind=0.35, blind_col=(208, 204, 192)))
    A.put("nastro", finestra(420, 230, rng, (140, 144, 146), 4, base=(70, 84, 92), sky=70))
    return k.files_of(A, rng), A


def _gable(rng):
    im = finestra(230, 290, rng, (100, 98, 94), 2, base=(48, 50, 50), sky=46, trans=0.62)
    d = ImageDraw.Draw(im)
    d.rectangle([115, 180, 119, 290], fill=(100, 98, 94))
    return im


def _portico(rng, red):
    """A pane of the glazed ground floor: the corridor behind it with its lamps and brick wall, a grey panel below."""
    im = Image.new("RGBA", (150, 330), (112, 114, 114, 255))
    g = ck.glass(134, 214, rng, base=(44, 42, 42), sky=30)
    q = ImageDraw.Draw(g)
    q.rectangle([0, 120, 134, 214], fill=(74, 46, 38))
    for y in range(120, 214, 9):
        q.line([(0, y), (134, y)], fill=(56, 36, 30))
    q.rectangle([20, 34, 104, 41], fill=(214, 218, 212))
    if red:
        q.rectangle([30, 128, 96, 176], fill=(204, 206, 204))
    im.paste(g, (8, 8))
    q = ImageDraw.Draw(im)
    q.rectangle([8, 170, 142, 176], fill=(112, 114, 114))
    q.rectangle([8, 230, 142, 322], fill=(136, 138, 138), outline=(90, 92, 92))
    return im
