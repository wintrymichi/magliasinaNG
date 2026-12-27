"""The service areas of Bellinzona by hand (aree_a2.py): Bellinzona Sud (Monte Carasso, northbound) with its hotel, and its
twin Bellinzona Nord on the other side of the motorway. Both have the same filling station with a shop and the same long
restaurant with a food shop under a band of larch slats: one drawing, two plans (aree_a2_kit.Pianta)."""
import math

import aree_a2_kit as a
import cadenazzo_kit as k
import lugano_sud_kit as c
import numpy as np
import shapely
from aree_a2_kit import BIANCO, DOGHE, GIALLO, LEGNO, ONDUL, ROSSO, Pianta
from cadenazzo_kit import bx
from case_kit import INTER_B, INTER_BL, PLASTER
from lugano_sud_kit import METAL, WHITE
from PIL import Image, ImageDraw
from shapely.geometry import box
from stazioni_kit import Side, pl

# the plans, from the corners in swisstopo's surface model
SUD, NORD = Pianta((9833.4, 21334.3), (9808.0, 21292.2)), Pianta((11709.8, 24367.6), (11724.8, 24414.2))
RIST_SUD, RIST_NORD = Pianta((9913.3, 21408.9), (9875.6, 21342.0)), Pianta((11714.8, 24454.0), (11783.0, 24489.5))
ALBERGO = Pianta((9977.6, 21556.3), (9965.2, 21502.2))
CAMION = [(9810.4, 21343.3), (9819.2, 21338.7), (9824.7, 21347.8), (9815.8, 21352.5)]
RL, RD = 76.8, 20.6                     # the restaurant's roof
GRIGIO = (206, 208, 208)
ISOLE = [(u, v) for v in (2.7, 9.5) for u in (6.6, 18.7, 30.7, 42.7)]


def orlo(zc, zt):
    """The canopy's edge from below: a red band, a yellow one, white over them."""
    h = zt - zc
    return [((0.0, zc), (0.22, zc), BIANCO), ((0.22, zc), (0.22, zc + 0.1 * h), BIANCO), ((0.27, zc + 0.1 * h), (0.27, zc + 0.36 * h), ROSSO),
            ((0.27, zc + 0.36 * h), (0.27, zc + 0.66 * h), GIALLO), ((0.27, zc + 0.66 * h), (0.16, zt), BIANCO), ((0.16, zt), (-0.3, zt), BIANCO), ((-0.3, zt), (-0.3, zt - 0.12), BIANCO)]


def tettoia_outline(F):
    return F.poly((0, 0), (49.3, 0), (49.3, 11.1), (36.2, 11.1), (36.2, 15.8), (13.2, 15.8), (13.2, 11.1), (0, 11.1))


def stazione(m, d, A, z, F, zt, key):
    """The filling station: the canopy that widens in the middle to the shop, two rows of islands, the shop of grey sheet."""
    G = float(np.median([z(*F(u, v)) for u in (6, 24, 42) for v in (1, 6, 13)]))
    zc = zt - 1.12
    a.pensilina(m, d, tettoia_outline(F), zc, zt, orlo(zc, zt))
    s = F.side(0, 0, 49.3, 0)
    e0, e1 = F.side(0, 11.1, 0, 0), F.side(49.3, 0, 49.3, 11.1)
    for q, x in ((s, 1.3), (s, 48.0), (e0, 9.6), (e1, 9.6)):
        k.flat_sign(m, d, A, q, x, zc - 0.12, 1.5, 1.5, "shall", 0.4, BIANCO)
    for i, (u, v) in enumerate(ISOLE):
        p = F(u, v)
        g = z(*p)
        a.isola(f"{key}_{i}", F, p, 7.0, z, 2, "pump_b", extras=i % 2 == 0)
        a.pilastro(m, p, g, zc)
        for x in (-4.1, 4.1):
            a.archetto(m, F(u + x, v), F.t, z(*F(u + x, v)))
        for x, q in ((0.24, 1), (-0.24, -1)):
            r = F.side(u + x, v - 0.55 * q, u + x, v + 0.55 * q)
            bx(m, r, 0, 1.1, g + 3.05, g + 3.95, ROSSO, 0.05, -0.02)
            r.fill(d, A, "vpiu", box(0.03, g + 3.08, 1.07, g + 3.92), 0.062)
        n = F.side(u - 0.3, v - 0.24, u + 0.3, v - 0.24)
        n.fill(d, A, f"colonna{i % 4 + 1}", box(0.05, g + 2.1, 0.55, g + 2.9), 0.02)
    negozio(m, d, A, z, F, G, zt)
    return G


def negozio(m, d, A, z, F, G, zt):
    """The shop: corrugated sheet with its waves lying down, a round orange board, the windows under the canopy."""
    u0, u1, v0, v1 = 0.6, 48.7, 15.9, 25.9
    top, roof = zt - 0.6, G + 4.05
    f, b = F.side(u0, v0, u1, v0), F.side(u1, v1, u0, v1)
    l, r = F.side(u0, v1, u0, v0), F.side(u1, v0, u1, v1)
    niche, glass, doors = box(2.2, G, 6.6, G + 2.9), box(13.4, G + 0.02, 30.6, G + 2.95), box(8.6, G + 0.02, 9.8, G + 2.2)
    small = [box(x, G + 1.75, x + 1.7, G + 2.4) for x in (34.0, 37.4, 42.6)]
    holes = shapely.union_all([niche, glass, doors, *small])
    for s, zz, ho in ((f, top, holes), (l, top, None), (r, top, None), (b, roof + 0.45, None)):
        a.veste(m, s, G + 0.35, zz - 0.42, ONDUL, (1.0, 1.0), holes=ho)
        g = box(0, G - 1.6, s.L, G + 0.35)
        s.panel(m, PLASTER, g if ho is None else g.difference(ho), pl((150, 150, 146)))
        c.coping(m, s, zz - 0.45, zz, BIANCO, 0.35, 0.06)
    for s in (l, r, f):                                                     # the back of the high edge, seen from the roof side
        Side(s.uv(s.L, -0.35), s.uv(0, -0.35)).panel(m, METAL, box(0, roof, s.L, top), GRIGIO)
    # the niche with the drinks machines
    n0, n1 = 2.2, 6.6
    f.rims(m, PLASTER, box(1, G - 0.2, 8, G + 4).difference(niche), pl((70, 72, 74)), -1.3, 0.0, holes_only=True)
    f.fill(m, A, "bibite", niche, -1.3)
    m.poly_flat(PLASTER, [tuple(f.uv(x, o)) for x, o in ((n0, 0), (n1, 0), (n1, -1.3), (n0, -1.3))], G + 0.05, True, pl((150, 150, 146)))
    f.fill(d, A, "bancomat", box(10.6, G + 0.6, 12.0, G + 2.5), 0.05)
    f.box(m, 8.55, 9.85, G, G + 2.25, (226, 226, 222), 0.02, 0.0, METAL)
    f.box(m, 11.2 - 3.6, 13.0, G + 2.45, G + 2.95, GIALLO, 0.06, 0.0, METAL)
    for i in range(5):
        x0 = 13.4 + i * 3.44
        f.fill(m, A, "porta" if i == 2 else f"n{i % 3}", box(x0 + 0.04, G + 0.05, x0 + 3.4, G + 2.93), -0.12)
    f.rims(m, METAL, box(12, G - 0.2, 32, G + 4).difference(glass), (50, 52, 56), -0.12, 0.0, holes_only=True)
    for w in small:
        f.fill(m, A, "s0", w, -0.1)
        f.rims(m, METAL, box(*w.buffer(1).bounds).difference(w), (50, 52, 56), -0.1, 0.0, holes_only=True)
    for s, x in ((f, 22.0), (r, 2.2), (l, 7.6)):
        g = shapely.Point(x, G + 4.0 if s is f else G + 3.75).buffer(0.95, quad_segs=6)
        s.plate(m, g, (236, 104, 22), 0.0, 0.12, METAL)
        s.fill(d, A, "mia", g, 0.13)
    d.poly_flat(PLASTER, [tuple(f.uv(x, o)) for x, o in ((0.2, 0.75), (f.L - 0.2, 0.75), (f.L - 0.2, 0.9), (0.2, 0.9))], G + 0.03, True, pl((250, 200, 20)))
    l.fill(d, A, "panino", box(2.0, G + 1.1, 3.4, G + 2.9), 0.04)
    # the roof: moss and gravel, two fields of panels, the white pipe
    c.prato(m, F.rect(u0 + 0.2, v0 + 0.2, u1 - 0.2, v1 - 0.2), roof, (128, 108, 84))
    for x, n in ((13.0, 13.0), (29.5, 7.0)):
        c.solare(m, F(x, v0 + 1.2), F.t, n, 4.6, roof + 0.05, 3, 6.0)
    d.tube(METAL, [m.F.W(*F(u0 + 2, v1 - 2.6), roof + 0.25), m.F.W(*F(u1 - 2, v1 - 2.6), roof + 0.25)], 0.1, (226, 228, 228), 6)
    for x in (18.0, 21.0, 24.0, 28.0):                                      # air conditioners on the back
        bx(m, b, x, x + 1.0, G + 2.5, G + 3.3, (226, 228, 228), 0.45, 0.0)


# ------------------------------------------------------------------ the restaurant
def ristorante(m, d, A, z, F, top, terrace=True, planters=False):
    """The long hall: glass all along the car park, wooden posts and beams, the band of slats with the two names."""
    G = float(np.median([z(*F(u, -1.0)) for u in (8, 24, 40, 56, 70)]))
    zb, roof = top - 3.35, top - 0.95
    band = F.rect(0, 0, RL, RD)
    a.guscio(m, band, zb, top, DOGHE, (2.0, 2.0))
    for s in k.sides(band):
        c.coping(m, s, top - 0.1, top, (118, 112, 104), 0.3, 0.05)
        Side(s.uv(s.L, -0.3), s.uv(0, -0.3)).panel(m, METAL, box(0, roof, s.L, top), (170, 170, 166))
    m.poly_flat(DOGHE, band, zb, False, LEGNO, 2.0)
    gl = (3.6, 2.8, RL - 0.5, RD - 0.6)
    f, b = F.side(gl[0], gl[1], gl[2], gl[1]), F.side(gl[2], gl[3], gl[0], gl[3])
    l, r = F.side(gl[0], gl[3], gl[0], gl[1]), F.side(gl[2], gl[1], gl[2], gl[3])
    for i, x in enumerate(np.linspace(0.3, RL - 0.5, 26)):                  # beams under the eaves, a post at every other one
        q = F.side(x, 0.12, x, gl[1])
        bx(m, q, 0, q.L, zb - 0.36, zb, LEGNO, 0.11, -0.11, PLASTER)
        if i % 2 == 0 and x > gl[0]:
            p = F(x, gl[1] - 0.3)
            m.box(PLASTER, p[0] - 0.13, p[0] + 0.13, p[1] - 0.13, p[1] + 0.13, z(*p) - 0.4, zb, LEGNO, 2.0, skip=("-z", "+z"))
    for v in (0.5, 7.0, 13.6, RD - 0.5):
        p = F(0.5, v)
        m.box(PLASTER, p[0] - 0.17, p[0] + 0.17, p[1] - 0.17, p[1] + 0.17, z(*p) - 0.4, zb, LEGNO, 2.0, skip=("-z", "+z"))
        q = F.side(0.3, v, gl[0], v)
        bx(m, q, 0, q.L, zb - 0.4, zb, LEGNO, 0.13, -0.13, PLASTER)
    bar, shop = ("bar0", "bar1", "bar2"), ("n0", "n1", "n2")
    vet = lambda s, x0, x1, cells, seed=0: c.vetrine(m, d, A, s, G + 0.1, zb - G - 0.1, cells, x0, x1, 2.95, 0.12, 0.04, seed)
    for s in (f, l, r):
        s.panel(m, PLASTER, box(0, G - 2.0, s.L, G + 0.12), pl((168, 166, 160)))
    vet(f, 0.05, 41.0, bar)
    vet(f, 41.0, f.L - 0.05, shop)
    vet(l, 0.05, l.L - 0.05, bar, 1)
    vet(r, 0.05, 6.0, shop, 2)
    r.panel(m, PLASTER, box(6.0, G - 2, r.L, zb), pl((226, 224, 216)))
    if terrace:
        b.panel(m, PLASTER, box(0, G - 2, b.L - 30.0, zb), pl((226, 224, 216)))
        b.panel(m, PLASTER, box(b.L - 30.0, G - 2, b.L, G + 0.12), pl((168, 166, 160)))
        vet(b, b.L - 30.0, b.L - 0.05, bar, 2)
    else:
        b.panel(m, PLASTER, box(0, G - 2, b.L, zb), pl((226, 224, 216)))
    # the two doors, each with its board
    for x, w, cell, col in ((45.0 - gl[0], 4.2, "in_verde", (30, 120, 62)), (62.5 - gl[0], 5.0, "in_coup", (250, 196, 16))):
        f.box(m, x - w / 2, x + w / 2, G - 0.1, G + 3.05, col, 0.22, 0.0, METAL)
        f.fill(d, A, "porta", box(x - w / 2 + 0.25, G + 0.04, x + w / 2 - 0.25, G + 2.6), 0.235)
        k.flat_sign(m, d, A, f, x, G + 3.1, 2.6, 0.72, cell, 0.3)
    s = F.side(0, 0, RL, 0)
    k.letters3d(d, A, s, 48.0, zb + 0.55, 9.0, 2.35, "marcetto", 0.16)
    k.letters3d(d, A, s, 63.5, zb + 0.6, 8.2, 2.2, "coup_l", 0.16)
    k.letters3d(d, A, F.side(0, RD, 0, 0), 14.6, zb + 0.6, 7.6, 2.0, "marcetto", 0.16)
    # on the roof
    c.tetto(m, F.rect(0.25, 0.25, RL - 0.25, RD - 0.25), roof, (150, 150, 146))
    for i in range(15):
        c.solare(m, F(3.75 + i * 2.35, 1.2), F.n, RD - 2.6, 1.7, roof + 0.35, 1, 8.0, 0.05)
    a.tubo(m, F, [(39, 6.0), (56, 6.0), (59, 9.0)], roof)
    a.tubo(m, F, [(40, 13.0), (68, 13.0)], roof, 1.1, 0.8)
    a.condizionatore(m, F.rect(56.5, 2.8, 63.0, 6.4), roof, 1.5)
    a.condizionatore(m, F.rect(59.0, 8.6, 66.5, 12.4), roof, 1.7)
    if planters:
        rng = np.random.default_rng(31)
        for u in (5.0, 13.0, 21.0, 29.0):
            a.fioriera(m, [F(u, 0.9), F(u + 7.0, 0.9)], z, 0.65, rng)
    for i in range(2):
        p = F(-1.2 - 1.8 * i, 2.0 if terrace else 1.6)
        c.bandiera(m, d, A, *p, z(*p), 8.0, "b_marcetto", WHITE, tuple(F.t), 1.2, 4.6)
    return G


def ala_sud(m, d, A, z, F, top):
    """The low wing behind the hall at Bellinzona Sud: kitchens and stores, machines on its roof; the terrace with parasols."""
    P = F.poly((37.5, RD - 0.6), (75.0, RD - 0.6), (75.0, 15.0), (82.0, 15.0), (82.0, 26.3), (37.5, 26.3))
    G = min(z(*q) for q in P)
    zt = top - 3.5
    for s in k.sides(P):
        s.panel(m, PLASTER, box(0, G - 1.2, s.L, zt), pl((222, 220, 212)))
        c.coping(m, s, zt - 0.3, zt, (186, 188, 188), 0.3, 0.05)
    c.tetto(m, P, zt - 0.3, (160, 160, 156))
    s = F.side(82.0, 15.0, 82.0, 26.3)
    s.box(m, 1.2, 5.2, G, G + 3.3, (128, 132, 136), 0.05, 0.0, c.LAMIERA)
    s.box(m, 7.0, 8.0, G, G + 2.2, (110, 114, 118), 0.05, 0.0, METAL)
    b = F.side(82.0, 26.3, 37.5, 26.3)
    for x in np.arange(3, 42, 5.2):
        b.fill(d, A, "s1", box(x, G + 1.5, x + 2.4, G + 2.5), 0.03)
    for u in (50.0, 54.0, 58.0, 62.5):
        a.condizionatore(m, F.rect(u, 22.6, u + 2.6, 24.6), zt - 0.3, 1.1, (196, 198, 200))
    q = F(23, 24)
    zz = z(*q)
    D = F.rect(9.0, RD, 36.5, 27.6)
    m.prism(PLASTER, D, zz - 1.0, zz + 0.1, pl((184, 178, 166)), 4.0)
    for i in range(5):
        a.ombrellone(d, m, *F(12.0 + i * 5.3, 24.2), zz + 0.1, 2.2)
    d_ = F.side(9.0, 27.6, 36.5, 27.6)
    for x in np.arange(0.2, d_.L, 1.9):
        a.paletto(m, *d_.uv(x), zz + 0.1, 0.95, (120, 122, 124))
    k.tube(m, [m.F.W(*d_.uv(0.2), zz + 1.05), m.F.W(*d_.uv(d_.L - 0.2), zz + 1.05)], 0.035, (120, 122, 124), 6)


# ------------------------------------------------------------------ the hotel of Bellinzona Sud
def albergo(m, d, A, z):
    """Like a castle: a front of pointed concrete blocks under a white band with a row of small windows, a round tower and a
    curved wing in the middle; the side to the river Ticino is plain and white."""
    F = ALBERGO
    L, D = F.L, 11.7
    zb, ze, zr = 233.5, 237.1, 239.0
    P = F.rect(0, 0, L, D)
    f, b = F.side(0, 0, L, 0), F.side(L, D, 0, D)
    ends = (F.side(0, D, 0, 0), F.side(L, 0, L, D))
    white, dark = (236, 234, 226), (74, 72, 68)
    base = min(z(*q) for q in P) - 1.2
    f.panel(m, PLASTER, box(0, base, L, zb), pl(dark))
    up = F.side(-0.05, -0.45, L + 0.05, -0.45)
    up.panel(m, PLASTER, box(0, zb, up.L, ze), pl(white))
    m.face(PLASTER, *[(*up.uv(x, o), zb) for x, o in ((0, 0), (up.L, 0), (up.L, -0.45), (0, -0.45))], (0, 0, -1), pl((190, 188, 180)))
    for x in np.arange(1.0, L - 0.8, 1.55):
        if not 17.0 < x < 32.4:
            up.fill(d, A, "fin_h", box(x, 235.1, x + 0.85, 236.0), 0.02)
    # the blocks: their point below the middle, every other row moved by half
    w, h = 1.55, 1.18
    for x0, x1 in ((0.3, 15.8), (32.2, L - 0.3)):
        n = round((x1 - x0) / w)
        st = (x1 - x0) / n
        g = max(z(*f.uv(x0, 0.8)), z(*f.uv(x1, 0.8)))
        rows = int((zb - g - 0.1) / h)
        hh = (zb - g - 0.1) / rows
        for r in range(rows):
            zz = g + 0.1 + r * hh
            for i in range(n + r % 2):
                e0 = x0 + (i - 0.5 * (r % 2)) * st + 0.07
                e1 = min(e0 + st - 0.14, x1)
                e0 = max(e0, x0)
                if e1 - e0 < 0.3:
                    continue
                q = [f.P(e0, zz, 0.0), f.P(e1, zz, 0.0), f.P(e1, zz + hh, 0.0), f.P(e0, zz + hh, 0.0)]
                t = f.P((e0 + e1) / 2, zz + hh * 0.36, 0.62)
                for j in range(4):
                    u, v = np.array(q[j]), np.array(q[(j + 1) % 4])
                    nn = np.cross(v - u, np.array(t) - u)
                    W = [m.F.W(*u), m.F.W(*v), m.F.W(*t)]
                    m.tri(PLASTER, W, nn, [(0, 0), (0.4, 0), (0.2, 0.3)], pl((198, 192, 180)))
    b.panel(m, PLASTER, box(0, base, L, ze), pl(white))
    g = z(*b.uv(L / 2, 0.8))
    for r in range(4):
        for x in np.arange(1.4, L - 1.6, 3.42):
            if 226.0 + r * 2.85 > g + 0.6:
                b.fill(d, A, "fin_h", box(x, 226.0 + r * 2.85, x + 1.0, 227.35 + r * 2.85), 0.02)
    for s in ends:
        s.panel(m, PLASTER, box(0, base, s.L, ze), pl((226, 225, 218)))
    k.tile_roof(m, d, P, ze, zr, (104, 102, 98), 0.85, gable=(226, 225, 218), trim=(212, 208, 198))
    k.letters3d(d, A, ends[0], ends[0].L / 2, 236.55, 6.6, 1.05, "albergo", 0.05)
    k.letters3d(d, A, ends[1], ends[1].L / 2, 236.55, 7.6, 0.9, "bell_sud", 0.05)
    # the tower with its hat and the board of the house
    cx, cy = 28.6, -1.0
    T = [F(cx + 3.35 * math.cos(t), cy + 3.35 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 25)[:-1]]
    zt = 237.9
    m.ring(PLASTER, k.ccw(T), base, zt, pl(white), 4.0)
    hat = k.ccw([F(cx + 3.85 * math.cos(t), cy + 3.85 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 25)[:-1]])
    top = (*F(cx, cy + 0.6), zt + 1.2)
    for i in range(24):
        p, q = hat[i], hat[(i + 1) % 24]
        nn = np.cross(np.array([*q, zt]) - np.array([*p, zt]), np.array(top) - np.array([*p, zt]))
        m.tri(PLASTER, [m.F.W(*p, zt), m.F.W(*q, zt), m.F.W(*top)], nn, [(0, 0), (1, 0), (0.5, 1)], pl((104, 102, 98)))
    m.poly_flat(PLASTER, hat, zt, False, pl((206, 204, 196)))
    for t in np.linspace(200, 340, 8):
        x, y = F(cx + 3.37 * math.cos(math.radians(t)), cy + 3.37 * math.sin(math.radians(t)))
        n = np.array([x, y]) - np.array(F(cx, cy))
        e = np.array([-n[1], n[0]]) / np.hypot(*n) * 0.36
        s = Side((x - e[0], y - e[1]), (x + e[0], y + e[1]))
        for zz in (236.7, 230.4) if int(t) % 40 else (236.7,):
            s.fill(d, A, "fin_h", box(0, zz, s.L, zz + 0.8), 0.05)
    s = F.side(cx - 2.6, cy - 3.45, cx + 2.6, cy - 3.45)
    bx(m, s, 0, 5.2, 234.0, 235.5, (30, 30, 34), 0.08, -0.08)
    s.fill(d, A, "bell_board", box(0.05, 234.05, 5.15, 235.45), 0.092)
    # the curved wing and the porch between the two
    C = [F(16.2, 0.2), F(16.2, -3.4), *[F(16.2 + 7.6 * math.sin(t), -3.4 + 3.6 * (1 - math.cos(t))) for t in np.linspace(0.12, math.pi / 2, 9)]]
    zz = 237.6
    m.ring(PLASTER, k.ccw(C), base, zz, pl(white), 4.0)
    m.poly_flat(PLASTER, k.ccw(C), zz, True, pl((170, 168, 160)))
    f.box(m, 23.0, 26.2, base, 233.0, white, 0.1, 0.0, PLASTER)
    f.fill(d, A, "s0", box(23.2, 230.6, 26.0, 232.6), 0.12)
    f.fill(d, A, "porta", box(22.6, z(*f.uv(24, 1)) + 0.05, 25.4, z(*f.uv(24, 1)) + 2.9), 0.115)
    Q = F.rect(18.6, -9.0, 25.6, -1.4)
    zp = 229.4
    k.tile_roof(m, d, Q, zp, zp + 1.3, (96, 94, 90), 0.5, kind="hip", trim=(222, 220, 212))
    m.poly_flat(PLASTER, k.ccw(Q), zp, False, pl((222, 220, 212)))
    for u, v in ((19.0, -8.6), (25.2, -8.6), (19.0, -4.4), (25.2, -4.4)):
        p = F(u, v)
        m.box(PLASTER, p[0] - 0.2, p[0] + 0.2, p[1] - 0.2, p[1] + 0.2, z(*p) - 0.4, zp, pl(white), 2.0, skip=("-z", "+z"))
    for i in range(3):
        p = F(27.4 + 1.7 * i, -9.4)
        c.bandiera(m, d, A, *p, z(*p), 9.0, "b_hotel", WHITE, tuple(F.t), 1.3, 5.0)


# ------------------------------------------------------------------ what each area has
def sud_stazione(m, d, A, z):
    stazione(m, d, A, z, SUD, 232.35, "sud")
    G = float(np.median([z(*p) for p in CAMION]))
    zt = 231.6
    zc = zt - 0.8
    a.pensilina(m, d, CAMION, zc, zt, orlo(zc, zt))
    q = np.mean(CAMION, 0)
    F = Pianta(q, q + np.array(CAMION[2]) - np.array(CAMION[1]))
    a.pilastro(m, tuple(q), G, zc, BIANCO, 0.6)
    a.isola("sud_camion", F, q, 8.0, z, 2, "pump_a", False)
    for x, s in ((4.6, 1), (-4.6, -1)):
        a.archetto(m, F(x, 0), F.t, z(*F(x, 0)))
    for i in (0, 2):
        s = Side(CAMION[i], CAMION[i + 1])
        k.flat_sign(m, d, A, s, 1.6 if i else s.L - 1.6, zc - 0.05, 1.1, 1.1, "shall", 0.4, BIANCO)
    # the hut beside the shop
    P = c.rett((9857.6, 21325.0), (0.52, 0.86), 5.6, 4.4)
    g = z(9857.6, 21325.0)
    c.scatola(m, P, g - 0.4, g + 2.7, (196, 198, 198), c.LAMIERA)


def sud_ristorante(m, d, A, z):
    ristorante(m, d, A, z, RIST_SUD, 235.1)
    ala_sud(m, d, A, z, RIST_SUD, 235.1)


def sud_insegne(m, d, A, z):
    """The pylon with the three names, the chargers with their cabinets, bins."""
    p, t = np.array([9846.2, 21371.0]), np.array([0.42, 0.9])
    g = z(*p)
    k.tube(m, [m.F.W(*p, g - 0.4), m.F.W(*p, g + 11.6)], 0.17, (196, 198, 200), 12)
    e = np.array([-t[1], t[0]]) * 1.75
    for z0, h, cell in ((9.6, 2.0, "pil_marcetto"), (7.5, 1.95, "pil_hotel"), (5.5, 1.85, "pil_coup")):
        c.bifacciale(m, d, A, tuple(p + e), tuple(p - e), g + z0, g + z0 + h, cell, 0.42)
    cabina = c.rett((9847.6, 21361.2), (0.86, -0.5), 4.6, 2.9)
    c.scatola(m, cabina, z(9847.6, 21361.2) - 0.4, z(9847.6, 21361.2) + 2.5, (188, 180, 160), PLASTER, (180, 174, 158))
    for i in range(2):
        for j in range(3):
            q = np.array([9850.0, 21364.8]) + i * np.array([1.6, 2.9]) + (j - 1) * np.array([1.05, -0.62])
            c.scatola(m, c.rett(q, (0.86, -0.5), 1.1, 2.0), z(*q) - 0.3, z(*q) + 2.15, (236, 238, 238), METAL, (226, 228, 228))
    for i in range(6):
        q = np.array([9854.3, 21369.6]) + i * np.array([-1.37, -2.45])
        a.colonnina(m, d, A, q, (0.87, -0.49), z(*q), "ionicy")
    for q in ((9866.2, 21375.4), (9867.0, 21376.6), (9856.6, 21381.4), (9874.6, 21399.4), (9879.4, 21408.0)):
        a.cestino(m, *q, z(*q))


def nord_stazione(m, d, A, z):
    stazione(m, d, A, z, NORD, 242.4, "nord")


def nord_ristorante(m, d, A, z):
    ristorante(m, d, A, z, RIST_NORD, 246.85, terrace=False, planters=True)


def nord_insegne(m, d, A, z):
    """The chargers of the two rows, the flags of the food shop, bins."""
    for i, x in enumerate((9.6, 12.2, 14.8, 17.4)):
        q = np.array([11708.0, 24432.4]) + x * np.array([0.888, 0.46]) + np.array([-0.46, 0.888]) * 1.2
        a.colonnina(m, d, A, q, (0.46, -0.888) if i % 2 else (-0.46, 0.888), z(*q), "ionicy")
    for q in ((11713.8, 24434.6), (11727.0, 24440.2)):
        a.colonnina(m, d, A, q, (0.46, -0.888), z(*q), "gofest", 1.0, 2.2, 0.8)
    F = RIST_NORD
    for i in range(3):
        p = F(80.5 + 2.2 * i, 7.0 + 0.6 * i)
        c.bandiera(m, d, A, *p, z(*p), 7.6, "b_coup", WHITE, tuple(F.t), 1.2, 4.4)
    for u in (38.6, 40.0, 58.0):
        p = F(u, -7.2)
        a.cestino(m, *p, z(*p))


VECCHI_SUD = [(9915.8, 21363.8, 9922.4, 21375.0)]        # corners of the old restaurant on the terrace side
SUD_B = [
    ("Stazione", c.impronta(SUD.rect(0, 0, 49.3, 25.9)), 224.5, 236.0, sud_stazione),
    ("Camion", CAMION, 225.0, 236.0, lambda m, d, A, z: None),
    ("Ristorante", c.impronta(RIST_SUD.rect(0, 0, RL, RD), RIST_SUD.rect(37.5, 15, 82.0, 26.3), vecchi=VECCHI_SUD), 223.5, 240.0, sud_ristorante),
    ("Albergo", c.impronta(ALBERGO.rect(0, 0, ALBERGO.L, 11.7), ALBERGO.rect(15.5, -9.2, 32.4, 1.0)), 221.0, 243.0, albergo),
    ("Insegne", [(9845, 21370), (9847, 21370), (9847, 21372), (9845, 21372)], 225.0, 240.0, sud_insegne),
]
TORRE_NORD = (11707.4, 24476.6, 11714.6, 24485.6)        # a hut under the trees: the survey took the crown for its roof, 20 m high
NORD_B = [
    ("Stazione", c.impronta(NORD.rect(0, 0, 49.3, 25.9)), 234.0, 246.0, nord_stazione),
    ("Ristorante", c.impronta(RIST_NORD.rect(0, 0, RL, RD), vecchi=[TORRE_NORD]), 235.0, 262.0, nord_ristorante),
    ("Insegne", [(11713, 24434), (11714, 24434), (11714, 24435), (11713, 24435)], 236.0, 240.0, nord_insegne),
]


# ------------------------------------------------------------------ pictures
def textures():
    rng = np.random.default_rng(2017)

    def fill(A, rng):
        verde, arancio = (22, 150, 74), (240, 116, 18)
        A.put("shall", a.stemma("shall"))
        im = Image.new("RGBA", (200, 160), ROSSO + (255,))
        q = ImageDraw.Draw(im)
        q.text((100, 44), "Shall", font=k.font(INTER_B, 34), fill=WHITE, anchor="mm"), q.text((100, 92), "V-Piano", font=k.font(INTER_BL, 42), fill=WHITE, anchor="mm")
        q.rectangle([0, 132, 200, 160], fill=GIALLO)
        A.put("vpiu", im)
        for i in range(1, 5):
            A.put(f"colonna{i}", c.scritta(str(i), 60, 90, (36, 110, 180), WHITE, 60, INTER_BL))
        im = c.scritta("mia", 256, 256, (238, 106, 22), WHITE, 128, INTER_BL)
        ImageDraw.Draw(im).text((128, 186), "da migrulino", font=k.font(INTER_B, 23), fill=WHITE, anchor="mm")
        A.put("mia", im)
        A.put("marcetto", c.scritta("Marcetto", 640, 170, verde + (0,), verde, 150, INTER_BL, pad=0.0))
        A.put("coup_l", c.scritta("coup", 480, 150, arancio + (0,), arancio, 176, INTER_BL, pad=0.0))
        A.put("albergo", c.scritta("ALBERGO", 420, 70, (186, 40, 44, 0), (186, 40, 44), 70, INTER_BL, pad=0.0, spacing=6))
        A.put("bell_sud", c.scritta("BELLINZONA SUD", 520, 62, (184, 134, 70, 0), (184, 134, 70), 56, INTER_BL, pad=0.0))
        A.put("bell_board", c.scritta("BELLINZONA SUD\nHOTEL", 420, 120, (30, 30, 34), (236, 234, 226), 44, INTER_B))
        A.put("in_verde", c.scritta("Marcetto", 220, 62, verde, WHITE, 40, INTER_BL))
        A.put("in_coup", c.scritta("coup pronto", 220, 62, WHITE, arancio, 34, INTER_BL))
        im = Image.new("RGBA", (360, 210), verde + (255,))
        q = ImageDraw.Draw(im)
        q.polygon([(0, 0), (360, 0), (360, 26), (180, 50), (0, 30)], fill=(150, 200, 70)), q.text((180, 108), "Marcetto", font=k.font(INTER_BL, 70), fill=WHITE, anchor="mm"), q.text((180, 172), "ristorante", font=k.font(INTER_B, 34), fill=WHITE, anchor="mm")
        A.put("pil_marcetto", im)
        im = c.scritta("HOTEL", 360, 200, WHITE, (30, 50, 120), 100, INTER_BL)
        ImageDraw.Draw(im).text((180, 172), "Camere · Rooms", font=k.font(INTER_B, 30), fill=(60, 60, 66), anchor="mm")
        A.put("pil_hotel", im)
        im = Image.new("RGBA", (360, 190), WHITE)
        q = ImageDraw.Draw(im)
        q.text((180, 76), "coup", font=k.font(INTER_BL, 96), fill=arancio, anchor="mm"), q.text((180, 156), "pronto", font=k.font(INTER_B, 46), fill=(50, 50, 54), anchor="mm")
        A.put("pil_coup", im)
        A.put("b_marcetto", c.scritta("Marcetto", 480, 126, verde, WHITE, 88, INTER_BL).rotate(90, expand=True))
        A.put("b_coup", c.scritta("coup", 480, 130, WHITE, arancio, 104, INTER_BL).rotate(90, expand=True))
        A.put("b_hotel", c.scritta("HOTEL", 480, 124, (236, 236, 232), (40, 60, 120), 92, INTER_BL).rotate(90, expand=True))
        A.put("ionicy", a.carica("IONICY", (28, 32, 40)))
        A.put("gofest", a.carica("GOFEST", (0, 140, 190)))
        for i in range(3):
            A.put(f"n{i}", a.interno(200, 220, rng, "shop"))
            A.put(f"bar{i}", a.interno(200, 340, rng, "bar", panes=2))
        im = Image.new("RGBA", (300, 200), (54, 56, 60, 255))
        q = ImageDraw.Draw(im)
        for i, col in enumerate(((206, 40, 36), (30, 90, 170), (70, 74, 80))):
            x = 12 + i * 98
            q.rectangle([x, 26, x + 84, 200], fill=col), q.rectangle([x + 8, 48, x + 58, 170], fill=(24, 28, 32))
            for y in range(56, 160, 24):
                for u in range(x + 12, x + 54, 10):
                    q.rectangle([u, y, u + 6, y + 15], fill=tuple(int(v) for v in rng.integers(90, 240, 3)))
        A.put("bibite", im)
        im = Image.new("RGBA", (110, 150), (232, 234, 234, 255))
        q = ImageDraw.Draw(im)
        q.rectangle([0, 0, 110, 34], fill=(20, 70, 150)), q.text((55, 17), "bancomat", font=k.font(INTER_B, 18), fill=WHITE, anchor="mm")
        q.rectangle([20, 50, 90, 96], fill=(30, 60, 80)), q.rectangle([30, 106, 80, 124], fill=(120, 124, 128))
        A.put("bancomat", im)
        im = Image.new("RGBA", (140, 180), (250, 244, 230, 255))
        q = ImageDraw.Draw(im)
        q.ellipse([20, 70, 120, 130], fill=(206, 150, 80)), q.rectangle([22, 98, 118, 108], fill=(110, 160, 60)), q.rectangle([24, 108, 116, 116], fill=(190, 60, 40))
        q.text((70, 34), "Panini", font=k.font(INTER_BL, 32), fill=(190, 40, 30), anchor="mm"), q.text((70, 154), "5.90", font=k.font(INTER_BL, 30), fill=(40, 40, 40), anchor="mm")
        A.put("panino", im)
        A.put("fin_h", k.finestra(70, 80, rng, (70, 62, 54), 1, base=(38, 44, 52)))
    A = a.atlante(rng, c.negozi, fill)
    return a.files_of(A, rng), A

