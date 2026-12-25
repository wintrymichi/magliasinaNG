"""Centro Centro at Grancia by hand: the round shopping centre with its ring of parking on the roof, the grey portal, the
low hall with the row of chimneys beside it (lugano_sud.py). The ramp and the parking ring can be driven."""
import math

import cadenazzo_kit as k
import lugano_sud_kit as c
import numpy as np
import shapely
import stazioni_kit as sk
from cadenazzo_kit import bx, facing, row, sides
from case_kit import INTER_B, INTER_BL, PLASTER
from lugano_sud_kit import METAL, RED, WHITE, lato, pl
from PIL import Image, ImageDraw
from shapely.geometry import Point, Polygon, box
from stazioni_kit import CUT, arch, rect

C, R = (4545.8, -2069.2), 27.3
SEG = 48
DECK, ANELLO, TAMBURO = 299.25, 303.55, 307.0          # the parking ring, the roof of the ring in the middle, of the drum
GIALLO = (250, 200, 20)
BIANCO = (240, 240, 236)
CHIARO = (206, 208, 208)
RAMPA = [(4488.0, -2076.6), (4494.0, -2076.0), (4501.0, -2075.0), (4508.0, -2074.0), (4514.5, -2073.0), (4519.6, -2072.2)]


def _ring(r, n=SEG, a0=0.0):
    return [(C[0] + r * math.cos(a), C[1] + r * math.sin(a)) for a in a0 + np.linspace(0, 2 * math.pi, n + 1)[:-1]]


def _ang(s):
    p = (s.a + s.b) / 2 - np.array(C)
    return math.degrees(math.atan2(p[1], p[0]))


def tondo(m, d, A, z):
    g = z(4575.0, -2069.0)
    W = ("n0", "n1", "n2", "n3", "n4", "n5", "v0", "v2", "v4")
    # the ground floor under the parking ring, its red band, the white parapet with the boards of the shops
    for i, s in enumerate(sides(_ring(R))):
        a = _ang(s)
        ramp = abs(abs(a) - 175) < 9
        gz = z(*s.uv(s.L / 2, 1.2))
        s.panel(m, PLASTER, box(0, 291.0, s.L, 297.3), pl((226, 226, 222)))
        if -80 < a < 38 or a < -120:
            s.fill(d, A, W[i * 5 % len(W)], box(0.12, gz + 0.12, s.L - 0.12, 296.7), 0.04)
        s.box(m, 0, s.L, 296.95, 297.3, RED, 0.16, 0.0, METAL)
        s.panel(m, PLASTER, box(0, 297.3, s.L, DECK if ramp else 300.2), pl(BIANCO))
        if not ramp:
            t = lato(s.b, s.a)
            t.panel(m, PLASTER, box(0, DECK, t.L, 300.2), pl(CHIARO), -0.22)
            m.face(METAL, s.P(0, 300.2, 0.05), s.P(s.L, 300.2, 0.05), s.P(s.L, 300.2, -0.25), s.P(0, 300.2, -0.25), (0, 0, 1), (190, 192, 192))
    ring = Polygon(_ring(R)).difference(Polygon(_ring(16.2)))
    sk.m_flat(m, sk.ASPHALT, ring, DECK, WHITE, 4.0)
    for i in range(72):                                                                        # the bays on the deck
        a = 2 * math.pi * i / 72
        if abs(math.degrees(math.atan2(math.sin(a), math.cos(a)))) > 158 or 38 < math.degrees(a) < 66:
            continue
        q = np.array([math.cos(a), math.sin(a)])
        c.strisce(d, [(np.array(C) + q * 21.9, np.array(C) + q * 26.8)], DECK)
    # the first floor: black windows with the yellow discs of the pet shop, the yellow band over them
    for i, s in enumerate(sides(_ring(16.2, 32))):
        s.panel(m, PLASTER, box(0, DECK - 0.3, s.L, ANELLO), pl(BIANCO))
        if -100 < _ang(s) < 40:
            s.fill(d, A, ("p0", "p1", "p2")[i % 3], box(0, DECK + 0.35, s.L, 302.6), 0.04)
        s.box(m, -0.1, s.L + 0.1, 302.75, 303.9, GIALLO, 1.0, -0.2, METAL)
        m.face(METAL, s.P(-0.1, 303.9, 1.0), s.P(s.L + 0.1, 303.9, 1.0), s.P(s.L + 0.1, 303.9, -0.2), s.P(-0.1, 303.9, -0.2), (0, 0, 1), GIALLO)
        m.face(METAL, s.P(-0.1, 302.75, 1.0), s.P(s.L + 0.1, 302.75, 1.0), s.P(s.L + 0.1, 302.75, -0.0), s.P(-0.1, 302.75, -0.0), (0, 0, -1), (236, 236, 230))
        if 6 <= (i + 4) % 32 <= 31:
            c.solare(m, s.uv(s.L * 0.26, -0.6), s.d, s.L * 0.48, 4.4, ANELLO, 2, 6.0)
    sk.m_flat(m, sk.STONE_M, Polygon(_ring(16.0, 32)).difference(Polygon(_ring(9.8, 32))), ANELLO, (170, 168, 160))
    # the drum
    for i, s in enumerate(sides(_ring(10.0, 28))):
        s.panel(m, PLASTER, box(0, ANELLO - 0.3, s.L, TAMBURO + 1.0), pl(BIANCO))
        if i % 3 != 2:
            s.fill(d, A, "s1", box(0.1, 304.2, s.L - 0.1, 305.6), 0.03)
        s.box(m, -0.1, s.L + 0.1, 306.0, 308.1, (196, 200, 202), 0.9, -0.25, c.LAMIERA)
        m.face(METAL, s.P(-0.1, 308.1, 0.9), s.P(s.L + 0.1, 308.1, 0.9), s.P(s.L + 0.1, 308.1, -0.25), s.P(-0.1, 308.1, -0.25), (0, 0, 1), (206, 210, 212))
        m.face(METAL, s.P(-0.1, 306.0, 0.9), s.P(s.L + 0.1, 306.0, 0.9), s.P(s.L + 0.1, 306.0, 0.0), s.P(-0.1, 306.0, 0.0), (0, 0, -1), (214, 216, 216))
    c.tetto(m, _ring(9.8, 28), TAMBURO, (160, 158, 152))
    for u, v, w, h in ((4541.0, -2066.0, 3.4, 1.8), (4542.0, -2071.5, 4.2, 2.3), (4547.5, -2073.0, 2.6, 1.4)):
        c.scatola(m, c.rett((u, v), (1, 0.4), w, 3.0), TAMBURO, TAMBURO + h, (186, 190, 192))
    # the stair on the south-west
    P = [(4530.5, -2081.5), (4527.4, -2085.6), (4532.6, -2089.6), (4537.6, -2082.6)]
    c.scatola(m, P, DECK - 0.2, ANELLO, BIANCO, c.PIEGA)
    # boards on the parapet and the yellow one of the drum
    for a, w, cell in ((-66, 7.4, "tigata"), (-47, 6.0, "noves"), (-32, 5.0, "jeans"), (-18, 5.0, "podere"), (2, 6.4, "arche"), (20, 5.0, "tigata"), (-104, 6.0, "arche"), (-126, 6.4, "noves")):
        t = math.radians(a)
        q, e = np.array([math.cos(t), math.sin(t)]), np.array([-math.sin(t), math.cos(t)])
        p = np.array(C) + q * (R + 0.1)
        c.insegna(m, d, A, lato(p - e * w / 2, p + e * w / 2), w / 2, 297.75, w, 2.0, cell, 0.34)
    for a in (-12, -150):
        t = math.radians(a)
        q, e = np.array([math.cos(t), math.sin(t)]), np.array([-math.sin(t), math.cos(t)])
        p = np.array(C) + q * 10.9
        c.insegna(m, d, A, lato(p - e * 3.6, p + e * 3.6), 3.6, 306.1, 7.2, 1.9, "arche", 0.35)
    # the ramp from the yard up to the deck
    zz = [z(*RAMPA[0]) + 0.03, 296.3, 297.35, 298.35, 299.0, DECK]
    c.rampa(m, c.liscia([(*p, q) for p, q in zip(RAMPA, zz)], 3), 6.6, 0.5, 0.95, (188, 186, 178), foot=z, ends=(3, 0))
    _portale(m, d, A, z)


def _portale(m, d, A, z):
    """The grey portal at the north-east: concave corners, the big arch, small red windows, the red bow over the way in."""
    a, b = (4572.4, -2054.6), (4556.8, -2041.2)
    s = lato(a, b)
    L, g = s.L, z(*s.uv(s.L / 2, 3))
    top = 305.3
    P = [tuple(s.uv(0, 0)), tuple(s.uv(L, 0)), tuple(s.uv(L, -5.5)), tuple(s.uv(0, -5.5))]
    ar = arch(L / 2, 297.7, 5.2, 4.9)
    full = box(0, 291.0, L, top)
    s.wall(m, d, A, [(291.0, 297.0, (234, 234, 230)), (297.0, top, (244, 244, 240))],
           [(ar, "arcone"), (rect(L / 2, g + 0.05, 5.0, 2.5), "porta"), (rect(3.4, g + 0.1, 3.6, 2.4), "v2"), (rect(L - 3.4, g + 0.1, 3.6, 2.4), "v4")], reveal=0.35)
    grey = full.intersection(box(0, 298.4, L, top))
    for x in (1.2, L - 1.2):
        grey = grey.difference(Point(x, 297.6).buffer(6.3, 24))
    s.plate(m, grey.difference(ar.buffer(0.02)), pl((132, 136, 142)), 0.0, 0.3)
    for e in sides(P):
        if e.n @ s.n < 0.9:
            e.panel(m, PLASTER, box(0, 291.0, e.L, top), pl((214, 214, 210)))
    c.tetto(m, P, top, (150, 150, 146))
    for x in np.linspace(2.2, L - 2.2, 8):
        s.box(d, x - 0.52, x + 0.52, 303.2, 304.24, (244, 244, 240), 0.4, 0.3, METAL)
        s.box(d, x - 0.34, x + 0.34, 303.38, 304.06, (186, 22, 40), 0.42, 0.3, METAL)
    # the bow, a third of a circle that hangs between two red posts
    n = 14
    x = np.linspace(1.0, L - 1.0, n + 1)
    y = 298.9 - 1.9 * (1 - ((x - L / 2) / (L / 2 - 1)) ** 2)
    out = 0.6 + 3.2 * (1 - ((x - L / 2) / (L / 2 - 1)) ** 2) ** 0.5
    for i in range(n):
        q = [s.P(x[i], y[i], 0.3), s.P(x[i + 1], y[i + 1], 0.3), s.P(x[i + 1], y[i + 1], out[i + 1]), s.P(x[i], y[i], out[i])]
        up = lambda e, h: (e[0], e[1], e[2] + h)
        m.face(METAL, *[up(e, 0.3) for e in q], (0, 0, 1), RED)
        m.face(METAL, *q, (0, 0, -1), (178, 20, 32))
        m.face(METAL, q[3], q[2], up(q[2], 0.3), up(q[3], 0.3), (*s.n, 0), RED)
    for x0 in (2.0, L - 2.0):
        p = s.uv(x0, 1.2)
        m.box(METAL, p[0] - 0.4, p[0] + 0.4, p[1] - 0.4, p[1] + 0.4, g - 0.4, 300.4, RED, skip=("-z",))
    # CENTRO and its mirror image on the roof
    for x0, x1, cell in ((0.4, L / 2 - 0.3, "centro_l"), (L / 2 + 0.3, L - 0.4, "centro_r")):
        c.lettere(d, A, s.uv(x0, 0.1), s.uv(x1, 0.1), top + 0.35, top + 2.35, cell)
        bx(m, s, x0, x1, top, top + 0.35, (120, 26, 34), 0.16, 0.04)
    # the three boards to its right
    e = lato(s.uv(L + 0.5, -0.4), s.uv(L + 6.3, -1.8))
    bx(m, e, 0, e.L, 296.6, 303.4, (222, 222, 218), 0.0, -0.4)
    for i, cell in enumerate(("dinner", "sunset", "tigata")):
        c.insegna(m, d, A, e, e.L / 2, 296.8 + i * 2.2, e.L - 0.3, 2.0, cell, 0.15)


CAPANNONE_O = [(4493.8, -2084.6), (4519.8, -2101.2), (4505.0, -2124.4), (4479.0, -2107.8)]
CAPANNONE_E = [(4513.0, -2111.9), (4520.6, -2116.8), (4528.0, -2105.8), (4558.8, -2126.4), (4544.2, -2148.6), (4505.0, -2124.4)]
RACCORDO = [(4519.8, -2101.2), (4527.4, -2106.7), (4520.6, -2116.8), (4513.0, -2111.9)]


def camini(m, d, A, z):
    """The two-storey hall with the solar roofs: long rows of small windows in yellow and blue, blind frames under them, the
    outside stair, the chimneys on the ridge, the blue corner tower of the discount shop by the road."""
    col = (178, 172, 160)
    for P, top in ((CAPANNONE_O, 307.4), (CAPANNONE_E, 304.7), (RACCORDO, 301.2)):
        for i, s in enumerate(sides(P)):
            op = []
            if s.L > 12 and top != 301.2:
                g = z(*s.uv(s.L / 2, 1.5))
                op = row(s.L, int(s.L / 5.2), top - 2.35, 3.6, 1.15, ("f_gb", "f_blu", "f_gb"), 2.0, s.L - 1.0)
                op += row(s.L, int(s.L / 5.2), g + 3.6, 2.2, 1.5, "f_cieca", 2.0, s.L - 1.0)
                if s.n[1] < 0:
                    op += [(rect(x, g + 0.05, 3.4, 3.0), "serranda") for x in np.arange(5.0, s.L - 3, 10.4)]
            s.wall(m, d, A, [(291.0, 295.8, tuple(int(q * 0.86) for q in col)), (295.8, top, col)], op, reveal=0.14)
        over = k.ccw(Polygon(P).buffer(0.7, join_style="mitre").exterior.coords[:-1])
        m.ring(METAL, over, top, top + 0.55, (70, 78, 76))
        m.poly_flat(METAL, over, top, False, (120, 122, 120))
        c.tetto(m, over, top + 0.55, (92, 102, 98))
    e = np.array([0.842, -0.539])
    n = np.array([0.539, 0.842])
    for a, L, D, r, zz in (((4481.6, -2107.0), 28.4, 25.2, 12, 307.95), ((4508.0, -2123.4), 43.2, 13.6, 6, 305.25), ((4523.6, -2116.6), 34.2, 9.8, 4, 305.25)):
        c.solare(m, a, e, L, D, zz, r, 5.0)
    for i in range(15):                                                                       # the chimneys along the ridge
        p = np.array([4521.6, -2116.9]) + e * (1.0 + i * 2.45)
        m.tube(METAL, [m.F.W(*p, 305.0), m.F.W(*p, 306.7)], 0.24, (214, 216, 214), 8)
        m.tube(METAL, [m.F.W(*p, 306.7), m.F.W(*p, 306.95)], 0.36, (180, 184, 184), 8)
    # the outside stair on the north-east side
    s = lato((4558.8, -2126.4), (4528.0, -2105.8))
    g = z(*s.uv(14, 2))
    pts = [(*s.uv(6.0, 1.0), 300.6), (*s.uv(15.0, 1.0), g + 0.1)]
    n_, t_ = s.n, s.d
    for i in range(18):
        t = (i + 0.5) / 18
        q = s.uv(6.0 + 9.0 * t, 1.0)
        zz = 300.6 + (g + 0.1 - 300.6) * t
        bx(d, s, 6.0 + 9.0 * t - 0.25, 6.0 + 9.0 * t + 0.25, zz - 0.05, zz, (70, 74, 78), 1.6, 0.35)
    for o in (0.35, 1.6):
        p, q = s.uv(6.0, o), s.uv(15.0, o)
        k.tube(m, [m.F.W(*p, 300.45), m.F.W(*q, g)], 0.09, (62, 66, 70), 6)
        k.tube(d, [m.F.W(*p, 301.6), m.F.W(*q, g + 1.1)], 0.03, (62, 66, 70), 6)
    bx(m, s, 4.0, 6.2, 300.45, 300.6, (70, 74, 78), 1.65, 0.0)
    # the corner tower by the road: grey piers, the blue band, the oval sign, the upright picture
    t = lato((4544.2, -2148.6), (4558.8, -2126.4))
    x0, x1 = t.L - 9.6, t.L + 0.4
    g = z(*t.uv(t.L - 4, 2.5))
    Q = [tuple(t.uv(x0, 0)), tuple(t.uv(x0, 1.9)), tuple(t.uv(x1, 1.9)), tuple(t.uv(x1, -8.0)), tuple(t.uv(x0, -8.0))]
    for i, e_ in enumerate(sides(Q)):
        e_.panel(m, PLASTER, box(0, 291.0, e_.L, 303.4), pl((186, 180, 170)))
        e_.box(m, -0.12, e_.L + 0.12, 303.4, 306.0, (22, 88, 176), 0.12, 0.0, METAL)
    c.tetto(m, Q, 306.0, (150, 150, 148))
    f = lato(t.uv(x0, 1.9), t.uv(x1, 1.9))
    h = lato(t.uv(x1, 1.9), t.uv(x1, -8.0))
    for s_, cell in ((f, "aperti"), (h, "aperti")):
        c.insegna(m, d, A, s_, s_.L / 2, 303.7, s_.L * 0.86, 1.5, cell, 0.18, (22, 88, 176))
    for i, x in enumerate((1.4, 8.6)):
        bx(m, f, x - 0.6, x + 0.6, g - 0.4, 303.4, (150, 146, 138), 0.5, 0.0, PLASTER)
    f.fill(d, A, "iper_v", box(2.4, 297.6, 3.8, 303.0), 0.05)
    f.fill(d, A, "quadro_iper", box(4.6, 296.6, 7.6, 303.0), 0.05)
    f.fill(d, A, "porta", box(2.6, g + 0.05, 7.6, g + 2.6), 0.04)
    p, q = t.uv(x1 + 0.6, 2.4), t.uv(x1 + 0.6, 2.4)
    mid = t.uv(x1, 1.9)
    ax = (t.n * 0.3 + t.d) / np.hypot(*(t.n * 0.3 + t.d))
    r = np.array([-ax[1], ax[0]])
    for sg in (1, -1):
        e_ = lato(mid - sg * r * 3.4, mid + sg * r * 3.4)
        e_.fill(d, A, "ovale", box(0, 304.6, 6.8, 309.2), 0.12, CUT)
    for x in (-1.6, 1.6):
        w = mid + r * x
        m.box(METAL, w[0] - 0.1, w[0] + 0.1, w[1] - 0.1, w[1] + 0.1, 305.5, 307.0, (90, 94, 98))
    # the low red and coloured front of the shop towards the round centre
    s = lato((4519.8, -2101.2), (4493.8, -2084.6))
    g = z(*s.uv(s.L / 2, 2))
    s.box(m, 1.0, s.L - 1.0, g + 3.3, g + 3.7, (214, 90, 30), 1.4, 0.0, METAL)
    c.vetrine(m, d, A, s, g + 0.1, 3.0, ("n0", "v1", "n3", "v3", "n5"), 1.2, s.L - 1.2, 3.4)


def chiosco(m, d, A, z):
    """The workshop between the river and the ramp: a grey roof over white walls, two gates."""
    P = [(4422.6, -2083.4), (4442.8, -2101.6), (4453.4, -2089.4), (4433.8, -2071.0)]
    g = z(4455.0, -2092.0)
    for i, s in enumerate(sides(P)):
        op = row(s.L, max(1, int(s.L / 6)), g + 0.05, 4.0, 3.6, ("serranda", "v1"), 1.0, s.L - 1.0) if s.L > 10 else []
        s.wall(m, d, A, [(291.0, 301.0, (226, 224, 216))], op, reveal=0.2)
    s = lato(P[0], P[1])
    c.volta(m, s.uv(-0.5, 0.6), s.uv(s.L + 0.5, 0.6), 17.4, 300.9, 302.2, 1, (134, 136, 134), (226, 224, 216), 300.6)


def insegne(m, d, A, z):
    """The white totem of the shopping park and the banners before the round centre."""
    p, q = (4589.0, -2024.6), (4594.6, -2027.2)
    g = z(4592.0, -2026.0)
    c.totem(m, d, A, p, q, g, [(11.6, 1.2, "g_ing", 1.0), (9.7, 1.85, "g_grancia", 1.0), (7.8, 1.65, "g_jumbo", 0.98), (6.1, 1.5, "g_comfo", 0.98), (4.5, 1.4, "g_fusto", 0.98),
                                (3.0, 1.35, "g_migrus", 0.98), (1.7, 1.15, "g_quali", 0.98)])
    for u, v, cell in ((4581.0, -2087.0, "st_grancia"), (4577.6, -2098.6, "st_centro")):
        g = z(u, v)
        c.bifacciale(m, d, A, (u - 0.9, v + 0.4), (u + 0.9, v - 0.4), g + 0.8, g + 7.2, cell, 0.3)
        m.box(METAL, u - 0.5, u + 0.5, v - 0.12, v + 0.12, g - 0.4, g + 0.8, (120, 124, 128))


BUILDINGS = [
    ("CentroCentro", c.impronta(Point(C).buffer(R + 3.6, 24).exterior.coords, shapely.LineString(RAMPA[1:]).buffer(3.6, cap_style="flat").exterior.coords,
                                [(4573.2, -2055.2), (4556.4, -2040.4), (4549.6, -2036.6), (4546.0, -2046.0), (4566.0, -2060.0)]), 291.0, 320.0, tondo),
    ("Camini", c.impronta(CAPANNONE_O, CAPANNONE_E, RACCORDO, vecchi=[(4517, -2141, 4526, -2130), (4484, -2123, 4498, -2112)]), 291.0, 320.0, camini),
    ("Chiosco", [(4422.6, -2083.4), (4442.8, -2101.6), (4453.4, -2089.4), (4433.8, -2071.0)], 291.0, 312.0, chiosco),
    ("Insegne", [(4588, -2024), (4595, -2027), (4594, -2029), (4588, -2026)], 292.0, 315.0, insegne),
]


# ------------------------------------------------------------------ pictures
def pannello(rng, col, w=190, h=150):
    """A shop window covered by a coloured poster."""
    im = Image.new("RGBA", (w, h), (46, 50, 56, 255))
    q = ImageDraw.Draw(im)
    q.rectangle([6, 6, w - 7, h - 7], fill=col)
    lt = tuple(min(255, v + 56) for v in col)
    for _ in range(3):
        x, y, r = rng.uniform(20, w - 20), rng.uniform(20, h - 20), rng.uniform(12, 40)
        q.ellipse([x - r, y - r, x + r, y + r], fill=lt)
    q.rectangle([20, h * 0.62, w * rng.uniform(0.55, 0.85), h * 0.74], fill=WHITE)
    q.rectangle([20, h * 0.8, w * rng.uniform(0.35, 0.6), h * 0.86], fill=WHITE)
    return im


def _animale(q, x, y, s, kind):
    """A white dog, cat or rabbit, drawn."""
    w = (244, 244, 240)
    q.ellipse([x - s * 0.5, y - s * 0.55, x + s * 0.42, y], fill=w)
    q.ellipse([x + s * 0.18, y - s * 1.05, x + s * 0.72, y - s * 0.5], fill=w)
    for t in (-0.38, -0.2, 0.12, 0.3):
        q.rectangle([x + s * t, y - s * 0.2, x + s * (t + 0.1), y + s * 0.42], fill=w)
    if kind == 0:
        q.polygon([(x + s * 0.22, y - s * 0.95), (x + s * 0.12, y - s * 0.5), (x + s * 0.36, y - s * 0.7)], fill=(200, 200, 196))
    elif kind == 1:
        for t in (0.24, 0.52):
            q.polygon([(x + s * t, y - s * 0.95), (x + s * (t + 0.08), y - s * 1.3), (x + s * (t + 0.18), y - s * 0.95)], fill=w)
        q.line([(x - s * 0.45, y - s * 0.3), (x - s * 0.8, y - s * 0.9)], fill=w, width=int(s * 0.1))
    else:
        for t in (0.3, 0.46):
            q.ellipse([x + s * t, y - s * 1.6, x + s * (t + 0.13), y - s * 0.9], fill=w)


def grancia(w, h):
    """The mark of the shopping park: an orange disc over a blue wave, the name of the place."""
    im = Image.new("RGBA", (w, h), WHITE + (255,))
    q = ImageDraw.Draw(im)
    r = h * 0.36
    x, y = h * 0.52, h * 0.5
    q.ellipse([x - r, y - r, x + r, y + r], fill=(240, 104, 28))
    q.chord([x - r, y - r, x + r, y + r], 10, 190, fill=(28, 44, 140))
    q.polygon([(x - r * 0.99, y + r * 0.16), (x - r * 0.2, y - r * 0.3), (x + r * 0.5, y + r * 0.35), (x + r * 0.99, y + r * 0.1), (x, y + r)], fill=(28, 44, 140))
    s = int(h * 0.5)
    while q.textlength("GRANCIA", font=k.font(INTER_BL, s)) > w - h * 1.1:
        s -= 1
    q.text((h * 1.0, y + h * 0.08), "GRANCIA", font=k.font(INTER_BL, s), fill=(28, 44, 140), anchor="lm")
    q.text((h * 1.0, h * 0.2), "PARCO COMMERCIALE", font=k.font(INTER_B, max(8, int(s * 0.36))), fill=(240, 104, 28), anchor="lm")
    return im


def textures():
    rng = np.random.default_rng(2069)

    def fill(A, rng):
        for i, col in enumerate(((228, 40, 40), (40, 170, 150), (246, 178, 20), (120, 70, 160), (236, 90, 140), (30, 120, 200))):
            A.put(f"n{i}", pannello(rng, col))
        for i in range(3):                                                                # the black windows with yellow discs
            im = Image.new("RGBA", (220, 200), (22, 24, 26, 255))
            q = ImageDraw.Draw(im)
            for _ in range(4):
                x, y, r = rng.uniform(20, 200), rng.uniform(16, 90), rng.uniform(8, 22)
                q.ellipse([x - r, y - r, x + r, y + r], fill=(246, 196, 20))
            _animale(q, 100, 150, 74, i)
            q.rectangle([0, 0, 5, 200], fill=(60, 62, 66))
            A.put(f"p{i}", im)
        A.put("tigata", c.scritta("Tigatà", 340, 110, (0, 150, 126), WHITE, 78, INTER_BL))
        A.put("noves", c.scritta("NOVE'S", 330, 110, WHITE, (206, 22, 30), 80, INTER_BL))
        A.put("jeans", c.scritta("JEANS SCIOP", 300, 110, (236, 234, 228), (140, 40, 44), 60, INTER_B))
        A.put("podere", c.scritta("Vecchio\nPodere", 300, 110, (62, 62, 66), (232, 216, 180), 46, INTER_B))
        A.put("arche", c.scritta("NOEPLANET.", 380, 100, (250, 204, 24), (24, 24, 26), 66, INTER_BL))
        A.put("dinner", c.scritta("DINNER", 380, 130, (206, 18, 30), WHITE, 92, INTER_BL))
        A.put("sunset", c.scritta("Sunset", 380, 130, WHITE, (206, 22, 40), 88, INTER_B))
        im = c.scritta("CENTRO", 560, 130, (190, 24, 34, 0), (190, 24, 34), 128, INTER_BL, pad=0.01, spacing=6)
        A.put("centro_l", im)
        A.put("centro_r", im.transpose(Image.FLIP_LEFT_RIGHT))
        im = k.vetrina(240, 230, rng, frame=(60, 64, 70), panes=4, base=(28, 34, 40), sky=26, trans=0.45)
        A.put("arcone", im)
        for n, a, b in (("f_gb", (238, 190, 40), (60, 90, 150)), ("f_blu", (52, 84, 150), (74, 108, 170))):
            im = Image.new("RGBA", (240, 80), (74, 78, 84, 255))
            q = ImageDraw.Draw(im)
            for i in range(4):
                q.rectangle([4 + i * 59, 5, 57 + i * 59, 74], fill=a if i % 3 != 1 else b)
                q.line([(4 + i * 59, 40), (57 + i * 59, 40)], fill=(60, 62, 68), width=2)
            A.put(n, im)
        im = Image.new("RGBA", (120, 82), (150, 146, 136, 255))
        ImageDraw.Draw(im).rectangle([8, 8, 111, 73], fill=(170, 164, 152))
        A.put("f_cieca", im)
        im = Image.new("RGBA", (170, 150), (196, 198, 198, 255))
        q = ImageDraw.Draw(im)
        for y in range(0, 150, 10):
            q.line([(0, y), (170, y)], fill=(150, 154, 156), width=2)
        A.put("serranda", im)
        A.put("aperti", c.scritta("APERTI SEMPRE", 520, 90, (250, 210, 30), (24, 60, 140), 56, INTER_BL))
        A.put("iper_v", c.scritta("I\nP\nE\nR", 90, 340, (186, 180, 170), (250, 250, 248), 76, INTER_BL))
        im = Image.new("RGBA", (180, 384), (24, 84, 176, 255))
        q = ImageDraw.Draw(im)
        for i, t in enumerate(("CASA", "GIOCHI", "BRICO", "MODA", "CUCINA")):
            q.rectangle([12, 14 + i * 73, 168, 76 + i * 73], fill=(250, 210, 30) if i % 2 == 0 else WHITE)
            q.text((90, 45 + i * 73), t, font=k.font(INTER_BL, 32), fill=(24, 60, 140) if i % 2 == 0 else (206, 22, 40), anchor="mm")
        A.put("quadro_iper", im)
        im = Image.new("RGBA", (460, 310), (24, 84, 176, 0))
        q = ImageDraw.Draw(im)
        q.ellipse([4, 70, 456, 306], fill=WHITE + (255,)), q.ellipse([14, 80, 446, 296], fill=(40, 150, 220, 255))
        q.rounded_rectangle([110, 6, 300, 92], 20, fill=WHITE + (255,)), q.text((205, 48), "IPER", font=k.font(INTER_BL, 66), fill=(206, 22, 40), anchor="mm")
        for dx, col in ((4, (24, 40, 110)), (0, (252, 214, 30))):
            q.text((230 + dx, 164 + dx), "Risparmia", font=k.font(INTER_BL, 72), fill=col, anchor="mm"), q.text((230 + dx, 234 + dx), "Cosa", font=k.font(INTER_BL, 72), fill=col, anchor="mm")
        A.put("ovale", im)
        A.put("g_ing", c.scritta("↑ Ingresso 1   200 m", 420, 88, (28, 60, 140), WHITE, 38, INTER_B))
        A.put("g_grancia", grancia(420, 138))
        A.put("g_jumbo", c.scritta("JUMBU", 420, 118, WHITE, (30, 60, 150), 84, INTER_BL))
        A.put("g_comfo", c.scritta("Comforama", 420, 108, (150, 20, 50), WHITE, 64, INTER_BL))
        A.put("g_fusto", c.scritta("FUSTO", 420, 100, WHITE, (220, 20, 30), 80, INTER_BL))
        A.put("g_migrus", c.scritta("MIGRUS", 420, 96, (226, 60, 20), WHITE, 72, INTER_BL))
        A.put("g_quali", c.scritta("QUALIPAT", 420, 84, (250, 210, 30), (0, 130, 70), 58, INTER_BL))
        A.put("st_grancia", grancia(520, 140).rotate(90, expand=True))
        A.put("st_centro", c.scritta("CENTRO CENTRO", 520, 140, (222, 60, 30), WHITE, 62, INTER_BL).rotate(90, expand=True))
    A = c.atlante(rng, c.negozi, fill)
    return c.files_of(A, rng), A
