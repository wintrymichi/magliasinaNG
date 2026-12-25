"""The southern halls of Grancia by hand: the white furniture store with parking on its roof and the curved ramp up to it,
the two barrel-roofed halls behind it, the shopping park with its covered ramp, its boards and flags (lugano_sud.py)."""
import math

import cadenazzo_kit as k
import lugano_sud_kit as c
import lugano_sud_tondo as t_
import numpy as np
import shapely
import stazioni_kit as sk
from cadenazzo_kit import bx, row, sides
from case_kit import INTER_B, INTER_BL, PLASTER
from lugano_sud_kit import LAMIERA, METAL, PIEGA, RED, WHITE, lato, pl
from PIL import Image, ImageDraw
from shapely.geometry import Polygon, box
from stazioni_kit import CUT, rect

# the furniture store: its roof is a car park
MOBILI = [(4477.4, -2122.6), (4512.8, -2143.3), (4488.8, -2186.4), (4435.8, -2158.2), (4455.4, -2122.0), (4471.0, -2131.0)]
TETTO_M = 305.7
SALITA = [(4514.5, -2136.4, 0.0), (4506.0, -2131.6, 296.0), (4497.0, -2126.4, 297.9), (4488.0, -2121.0, 299.8), (4479.5, -2116.4, 301.5), (4470.5, -2114.0, 303.0),
          (4463.6, -2116.8, 304.1), (4461.4, -2122.4, 305.0), (4462.8, -2128.6, 305.7), (4464.2, -2132.6, 305.72)]
CAP_N = [(4427.8, -2106.8), (4455.0, -2121.8), (4434.6, -2158.6), (4404.8, -2142.6)]
CAP_S = [(4400.4, -2151.4), (4467.6, -2187.8), (4449.8, -2222.4), (4384.0, -2187.6)]
FASCIA = [(4404.8, -2142.6), (4435.8, -2158.6), (4488.0, -2187.0), (4467.8, -2187.8), (4400.4, -2151.4)]
# the shopping park
PARCO = [(4379.2, -2225.0), (4431.4, -2252.6), (4437.4, -2245.2), (4456.0, -2255.2), (4478.8, -2272.6), (4455.6, -2316.4), (4354.6, -2268.8)]
PARCO_E = [(4468.8, -2234.4), (4497.6, -2250.4), (4483.8, -2275.0), (4455.4, -2258.6)]
TESTA = [(4484.4, -2209.4), (4512.2, -2223.4), (4503.0, -2239.0), (4474.6, -2222.2)]
SALITA_P = [(4440.5, -2239.6, 0.0), (4433.0, -2235.6, 296.4), (4422.0, -2229.8, 298.0), (4410.0, -2223.6, 299.7), (4398.0, -2217.6, 301.3), (4388.0, -2213.6, 302.5), (4378.0, -2213.0, 303.6),
            (4370.0, -2217.0, 304.5), (4365.6, -2224.6, 305.3), (4365.4, -2233.0, 306.1), (4368.6, -2240.4, 306.7)]
ARANCIO = (240, 104, 28)
CHIARO = (214, 218, 220)


def mobili(m, d, A, z):
    """The white store, the red portal in its front, the big red letters; the roof with its bays and a few cars."""
    S = sides(MOBILI)
    for s in S:
        s.panel(m, PLASTER, box(0, 291.0, s.L, 295.7), pl((150, 152, 154)))
        c.pelle(m, s, 295.7, TETTO_M + 0.95, (250, 250, 248), PIEGA, tile=(8.0, 5.6))
        c.coping(m, s, TETTO_M, TETTO_M + 0.95, (196, 200, 202))
    m.poly_flat(sk.ASPHALT, MOBILI, TETTO_M, True, (232, 228, 216), 4.0)
    f = lato((4488.8, -2186.4), (4512.8, -2143.3))
    g = max(z(*f.uv(x, 2)) for x in (6, 25, 44))
    f.box(m, 1.2, 11.4, 297.0, 306.2, (214, 18, 30), 0.35, 0.0, METAL)
    f.fill(d, A, "reparti", box(1.6, 297.4, 11.0, 305.8), 0.37)
    k.letters3d(d, A, f, 29.5, 301.6, 30.0, 4.2, "comfo_l", 0.3)
    # the portal: two red legs and a beam with round corners, glass behind
    x0, x1, h = 23.5, 35.5, g + 5.4
    outer, inner = box(x0, g - 0.4, x1, h), box(x0 + 1.5, g - 0.5, x1 - 1.5, h - 1.9).buffer(-0.6).buffer(0.6)
    f.plate(m, outer.difference(inner.union(box(x0 + 1.5, g - 1, x1 - 1.5, g + 1))), (214, 18, 30), 0.0, 1.9, METAL)
    f.fill(d, A, "porta4", box(x0 + 1.5, g + 0.05, x1 - 1.5, h - 1.9), 0.05)
    f.fill(d, A, "comfo_s", box(x0 + 2.2, h - 1.55, x1 - 2.2, h - 0.4), 1.92)
    c.vetrine(m, d, A, f, g + 0.4, 3.0, ("v0", "s0", "v2", "v5"), 38.0, 48.6, 3.4)
    c.vetrine(m, d, A, f, g + 0.4, 3.0, ("v4", "s0", "v1"), 13.0, 22.6, 3.2)
    n = lato((4512.8, -2143.3), (4477.4, -2122.6))
    k.letters3d(d, A, n, 11.0, 301.8, 17.0, 2.5, "comfo_l", 0.2)
    n.box(m, 24.0, 40.0, 304.4, 308.4, (222, 222, 218), 0.0, -4.0, LAMIERA)                        # the lift house
    c.tetto(m, [tuple(n.uv(24, 0)), tuple(n.uv(40, 0)), tuple(n.uv(40, -4)), tuple(n.uv(24, -4))], 308.4)
    lato(n.uv(40, -4), n.uv(24, -4)).panel(m, LAMIERA, box(0, TETTO_M, 16, 308.4), (206, 206, 202))
    # the bays on the roof
    u, v = f.d, -f.n
    for r in (5.0, 21.0, 26.0, 42.0):
        for i in range(12):
            p = f.uv(6.0 + i * 2.6, -r)
            c.strisce(d, [(p, p + v * 5.0)], TETTO_M)
    rng = np.random.default_rng(4)
    for i, (r, j) in enumerate(((21, 3), (21, 6), (26, 4), (26, 7), (26, 8), (42, 1), (42, 2), (42, 5), (5, 9))):
        p = f.uv(7.3 + j * 2.6, -r - 2.5)
        k.car(m, d, A, *p, TETTO_M, math.degrees(math.atan2(v[0], v[1])) + 180 * (i % 2), ((206, 208, 210), (40, 44, 52), (168, 24, 30), (236, 236, 234), (90, 98, 108))[i % 5], rng=rng)
    pts = [(x, y, zz or z(x, y) + 0.03) for x, y, zz in SALITA]
    c.rampa(m, c.liscia(pts, 4), 6.4, 0.5, 1.0, (206, 202, 192), foot=z, ends=(3, 4))
    # the roof over the way in from the south
    s = lato((4467.8, -2187.8), (4488.0, -2187.0))
    c.scatola(m, [(4470.4, -2186.6), (4484.6, -2193.8), (4477.6, -2204.4), (4464.2, -2197.2)], 300.4, 301.2, (190, 194, 196), METAL)
    for x, y in ((4484.0, -2193.8), (4477.4, -2203.6), (4465.0, -2197.0)):
        m.tube(METAL, [m.F.W(x, y, z(x, y) - 0.4), m.F.W(x, y, 300.4)], 0.14, (214, 216, 218), 8)


def capannoni(m, d, A, z):
    """The two grey halls with low barrel roofs and the strip of solar panels between them."""
    for P, a, b, D, n in ((CAP_N, CAP_N[3], CAP_N[2], 41.6, 3), (CAP_S, CAP_S[3], CAP_S[2], 40.4, 4)):
        a, b = np.array(a), np.array(b)
        for i, s in enumerate(sides(P)):
            c.pelle(m, s, 296.3, 301.3, (214, 218, 220), LAMIERA, tile=(1.0, 1.0))
            s.panel(m, PLASTER, box(0, 291.0, s.L, 296.3), pl((166, 164, 156)))
            s.box(m, 0, s.L, 301.0, 301.35, (120, 126, 130), 0.12, 0.0, METAL)
            if s.L > 30:
                for x in np.arange(5, s.L - 4, 9.0):
                    s.box(d, x, x + 4.4, 298.6, 299.7, (70, 86, 100), 0.05, 0.0, METAL)
                for x in np.arange(9, s.L - 6, 18.0):
                    g = z(*s.uv(x, 1.5))
                    s.box(d, x - 2, x + 2, g, g + 3.9, (128, 136, 144), 0.07, 0.0, LAMIERA)
        t = (b - a) / np.hypot(*(b - a))
        w = np.array(P[0]) - a
        D = abs(w @ np.array([-t[1], t[0]]))
        c.volta(m, a, b, D, 301.3, 303.0, n, (216, 220, 222), (206, 210, 212), 301.0)
    c.scatola(m, FASCIA, 291.5, 304.4, (200, 204, 206), LAMIERA)
    s = lato(FASCIA[4], FASCIA[3])
    c.solare(m, s.uv(1.0, -0.8), s.d, s.L - 4, 7.6, 304.2, 4, 4.0)
    k.flat_sign(m, d, A, lato(CAP_S[2], CAP_S[1]), 18.0, 298.0, 12.0, 2.2, "jumbu")


def parco(m, d, A, z):
    """The shopping park: grey sheet, white bands with the names, the solar roof, the red frames, the covered ramp."""
    for P, top, col in ((PARCO, 308.6, (190, 196, 200)), (PARCO_E, 311.0, (180, 186, 190)), (TESTA, 304.9, (188, 192, 196))):
        for s in sides(P):
            c.pelle(m, s, 295.8, top + 0.4, col, LAMIERA, tile=(1.0, 1.0))
            s.panel(m, PLASTER, box(0, 291.0, s.L, 295.8), pl((140, 142, 144)))
            c.coping(m, s, top, top + 0.4, (226, 230, 232))
        c.tetto(m, P, top, (206, 206, 200))
    n = lato(PARCO[2], PARCO[1])
    a, b = np.array(PARCO[6]), np.array(PARCO[5])
    t = (b - a) / np.hypot(*(b - a))
    q = np.array([-t[1], t[0]])
    for i in range(9):
        L = 9.6
        c.solare(m, a + t * (3.0 + i * 11.6) + q * 1.6, t, L, 44.0 if i < 8 else 34.0, 308.6, 20, 4.0)
    f = lato(PARCO_E[2], PARCO_E[1])                                                        # towards the road
    e = lato(TESTA[2], TESTA[1])
    r = lato(PARCO[5], PARCO[4])
    g = min(z(*f.uv(10, 2)), z(*e.uv(8, 2)))
    f.box(m, -0.3, f.L + 0.3, 308.5, 311.4, (244, 246, 246), 1.5, 0.0, METAL)
    for x, w, cell in ((6.5, 10.5, "maisons"), (15.4, 4.6, "jysp"), (22.0, 6.4, "jysp"),):
        c.insegna(m, d, A, f, x, 308.8, w, 2.2, cell, 1.62)
    f.box(m, 0.0, 3.6, 291.0, 308.5, (150, 156, 162), 1.5, 0.0, LAMIERA)
    c.vetrine(m, d, A, f, 304.4, 3.4, ("s0", "s1"), 5.0, f.L - 0.8, 3.4)
    c.vetrine(m, d, A, f, g + 5.4, 2.9, ("s1", "s0"), 5.0, f.L - 0.8, 3.4)
    c.vetrine(m, d, A, f, g + 0.3, 3.1, ("st0", "v2", "st0", "v0"), 5.0, f.L - 0.8, 4.4)
    e.box(m, 0.0, e.L, 300.7, 301.0, (226, 230, 232), 1.6, 0.0, METAL)
    c.vetrine(m, d, A, e, 301.5, 2.0, ("s0", "s1"), 1.0, e.L - 1.0, 4.0)
    c.vetrine(m, d, A, e, g + 0.3, 3.1, ("st0", "s1", "st0"), 1.0, e.L - 1.0, 4.4)
    # the face with the many boards at the south-east
    gr = z(*r.uv(20, 2))
    names = ("migrus_b", "jumbu", "quali", "fusto", "maisons", "jysp", "noves_b", "tolly", "migrus", "divano", "scarpa", "otto")
    r.box(m, 20.0, 44.0, 299.4, 309.4, (236, 238, 238), 0.3, 0.0, METAL)
    for i, cell in enumerate(names):
        r.fill(d, A, cell, box(20.4 + 5.9 * (i % 4), 306.2 - 3.3 * (i // 4), 26.0 + 5.9 * (i % 4), 309.2 - 3.3 * (i // 4)), 0.32)
    c.vetrine(m, d, A, r, gr + 0.2, 3.3, ("v0", "s0", "v3", "v5"), 2.0, r.L - 2.0, 4.0)
    c.lettere(d, A, r.uv(6, -0.6), r.uv(27, -0.6), 309.3, 312.4, "grancia_l")
    # the head: the big picture with the orange frame, the blue foot with the hours, the names behind on red steel
    h = lato(TESTA[1], TESTA[0])
    gh = z(*h.uv(12, 2))
    bx(m, h, 0.6, 25.0, 299.0, 306.8, ARANCIO, 0.6, -0.1)
    h.fill(d, A, "grancia_xl", box(1.0, 299.4, 24.6, 306.4), 0.612)
    h.box(m, 0.6, 25.0, gh - 0.4, 299.0, (26, 44, 120), 0.4, 0.0, METAL)
    h.fill(d, A, "orari", box(1.4, gh + 0.4, 5.6, 298.7), 0.42)
    c.vetrine(m, d, A, h, gh + 0.2, 2.9, ("porta", "v1", "v3"), 8.0, 24.0, 3.8, o=0.5)
    w = lato(PARCO_E[1], PARCO_E[0])
    for i, (cell, wd) in enumerate((("maisons", 8.6), ("quali", 8.0), ("fusto", 7.4), ("cigno", 6.6))):
        x = 0.4 + (0, 8.8, 17.0, 24.6)[i] + wd / 2
        c.insegna(m, d, A, w, x, 307.4, wd, 3.3, cell, 1.2)
    RS = (178, 40, 34)
    top = 309.0
    pa, pb = lato(PARCO_E[1], PARCO_E[0]), lato(TESTA[2], TESTA[3])
    for x in np.linspace(0.6, 31.6, 7):
        p, o = pa.uv(x, 1.0), pa.uv(x, 11.5)
        k.tube(m, [m.F.W(*p, top), m.F.W(*o, top)], 0.17, RS, 6)
        k.tube(m, [m.F.W(*o, 304.8), m.F.W(*o, top)], 0.17, RS, 6)
        k.tube(d, [m.F.W(*o, 305.0), m.F.W(*pa.uv(x, 6.0), top)], 0.1, RS, 6)
    for o in (1.0, 6.2, 11.5):
        k.tube(m, [m.F.W(*pa.uv(0.6, o), top), m.F.W(*pa.uv(31.6, o), top)], 0.17, RS, 6)
    P = [tuple(pa.uv(0.2, 0)), tuple(pa.uv(0.2, 11.8)), tuple(pa.uv(32.6, 11.8)), tuple(pa.uv(32.6, 0))]
    c.scatola(m, P, 291.0, 304.3, (184, 188, 192), LAMIERA)
    c.scatola(m, [(4364.4, -2240.4), (4354.0, -2262.0), (4358.4, -2270.0), (4370.0, -2245.0)], 290.5, 306.0, (184, 190, 194), LAMIERA)      # the low wing by the river
    c.scatola(m, [(4386.4, -2283.6), (4380.6, -2295.4), (4390.4, -2300.2), (4396.4, -2288.4)], 290.5, 301.0, (170, 176, 180), LAMIERA)       # the loading docks
    # the front to the yard: the way into the food shop
    s = lato(PARCO[1], PARCO[0])
    gy = z(*s.uv(6, 3))
    c.vetrine(m, d, A, s, gy + 0.2, 3.4, ("v0", "porta", "v1", "v4", "s0"), 1.0, 40.0, 4.0)
    s.box(m, 0.4, 41.0, gy + 3.9, gy + 4.3, (240, 240, 238), 3.0, 0.0, METAL)
    k.flat_sign(m, d, A, s, 16.0, 303.6, 15.0, 3.0, "migrus")
    k.flat_sign(m, d, A, s, 34.0, 303.8, 11.0, 2.6, "jumbu")
    # the ramp under its solar roof
    pts = c.liscia([(x, y, zz or z(x, y) + 0.03) for x, y, zz in SALITA_P], 4)
    c.rampa(m, pts, 6.8, 0.5, 1.0, (222, 222, 216), foot=z, ends=(3, 1))
    T = np.gradient(pts[:, :2], axis=0)
    T /= np.hypot(*T.T)[:, None]
    R = np.stack([T[:, 1], -T[:, 0]], 1)
    for i in range(5, len(pts) - 1):
        q = [(*(pts[j, :2] + sg * R[j] * 3.7), pts[j, 2] + 3.2) for j, sg in ((i, 1), (i + 1, 1), (i + 1, -1), (i, -1))]
        m.face(METAL, *q, (0, 0, 1), (232, 234, 234))
        m.face(METAL, *[(u, v, zz - 0.35) for u, v, zz in q], (0, 0, -1), (214, 216, 216))
        for a_, b_, sg in ((q[0], q[1], 1), (q[3], q[2], -1)):
            m.face(METAL, (*a_[:2], a_[2] - 0.35), (*b_[:2], b_[2] - 0.35), b_, a_, (*(sg * R[i]), 0), (238, 240, 240))
        f_ = [(*(pts[j, :2] + sg * R[j] * 3.0), pts[j, 2] + 3.28) for j, sg in ((i, 1), (i + 1, 1), (i + 1, -1), (i, -1))]
        L = math.dist(pts[i, :2], pts[i + 1, :2])
        m.face(c.PV, *f_, (0, 0, 1), WHITE, uvs=[(0, 0), (L / 1.7, 0), (L / 1.7, 3), (0, 3)])
        if i % 2 == 0:
            for sg in (-1, 1):
                p = pts[i, :2] + sg * R[i] * 3.35
                k.tube(m, [m.F.W(*p, pts[i, 2]), m.F.W(*p, pts[i, 2] + 2.9)], 0.09, (206, 210, 212), 6)


def insegne(m, d, A, z):
    """The flags of the shops along the car park, by the road."""
    dr = (0.45, 0.89)
    for (u0, v0), (u1, v1), n, cell in (((4553.6, -2149.6), (4545.6, -2166.0), 6, "b_comfo"), ((4543.0, -2171.4), (4534.6, -2188.6), 5, "b_jumbu"), ((4528.4, -2203.4), (4519.0, -2222.6), 5, "b_migrus")):
        for i in range(n):
            f = i / (n - 1)
            u, v = u0 + (u1 - u0) * f, v0 + (v1 - v0) * f
            c.bandiera(m, d, A, u, v, z(u, v), 9.2, cell, WHITE, dr, 1.35, 5.4)
    u, v = 4524.0, -2215.0
    g = z(u, v)
    c.bifacciale(m, d, A, (u - 0.8, v + 0.45), (u + 0.8, v - 0.45), g + 1.0, g + 6.4, "st_ingresso", 0.3)


_via = lambda P, w: list(shapely.LineString([p[:2] for p in P[1:]]).buffer(w, cap_style="flat").exterior.coords)[:-1]
BUILDINGS = [
    ("Mobili", c.impronta(MOBILI, _via(SALITA, 3.4), [(4455.4, -2122.0), (4458.0, -2117.0), (4480.0, -2117.0), (4477.4, -2122.6), (4471, -2131.0)], vecchi=[(4444, -2124, 4458, -2117)]), 291.0, 320.0, mobili),
    ("Capannoni", c.impronta(CAP_N, CAP_S, FASCIA, vecchi=[(4460, -2208.5, 4484.5, -2186), (4449, -2224.5, 4459.5, -2208)]), 291.0, 312.0, capannoni),
    ("Parco", c.impronta(PARCO, PARCO_E, TESTA, [(4470.0, -2233.4), (4476.0, -2222.0), (4503.8, -2238.0), (4497.6, -2250.4)], _via(SALITA_P, 3.6), [(4365.0, -2224.0), (4380.0, -2224.0), (4372.0, -2242.0), (4364.0, -2242.0)],
                         vecchi=[(4422.6, -2250, 4440.6, -2230), (4369.6, -2297.4, 4396, -2276), (4352, -2271, 4365, -2238)]),
     291.0, 325.0, parco),
    ("Insegne", [(4553, -2149), (4554, -2150), (4520, -2223), (4519, -2222)], 293.0, 306.0, insegne),
]


# ------------------------------------------------------------------ pictures
def textures():
    rng = np.random.default_rng(2252)

    def fill(A, rng):
        ros, blu = (214, 18, 30), (28, 44, 140)
        A.put("comfo_l", c.scritta("Comforama", 1000, 150, (206, 18, 28, 0), (206, 18, 28), 176, INTER_BL, pad=0.0))
        A.put("comfo_s", c.scritta("Comforama", 420, 64, ros, WHITE, 50, INTER_BL))
        im = Image.new("RGBA", (300, 268), ros + (255,))
        q = ImageDraw.Draw(im)
        for i, t in enumerate(("DECO", "MOBILI", "TV HI-FI", "ELETTRO", "CUCINE")):
            q.text((24, 34 + i * 38), t, font=k.font(INTER_BL, 32), fill=WHITE, anchor="lm")
        for i in range(4):
            q.rounded_rectangle([24 + i * 62, 216, 70 + i * 62, 252], 6, outline=WHITE, width=5)
        A.put("reparti", im)
        A.put("porta4", k.vetrina(360, 140, rng, frame=(80, 84, 90), panes=6))
        A.put("maisons", c.scritta("CASA DEL\nMONTE", 330, 120, (36, 34, 40), WHITE, 50, INTER_B))
        A.put("jysp", c.scritta("JYSP", 260, 104, (22, 48, 120), WHITE, 70, INTER_BL))
        A.put("quali", c.scritta("QUALIPAT", 330, 126, (222, 208, 20), (0, 122, 90), 64, INTER_BL))
        A.put("fusto", c.scritta("Fusto", 320, 130, WHITE, (220, 20, 30), 96, INTER_BL))
        A.put("jumbu", c.scritta("JUMBU", 440, 100, (250, 206, 0), (226, 70, 10), 84, INTER_BL))
        A.put("migrus", c.scritta("MIGRUS", 440, 100, WHITE, (255, 102, 0), 84, INTER_BL))
        A.put("migrus_b", c.scritta("MIGRUS", 260, 130, (255, 102, 0), WHITE, 58, INTER_BL))
        A.put("noves_b", c.scritta("NOVE'S", 260, 130, (206, 22, 30), WHITE, 58, INTER_BL))
        A.put("tolly", c.scritta("Tolly\nWeil", 260, 130, (210, 226, 236), (30, 70, 140), 52, INTER_B))
        A.put("divano", c.scritta("divani\n& divan", 260, 130, (120, 24, 40), WHITE, 48, INTER_B))
        A.put("scarpa", c.scritta("BATTA", 260, 130, WHITE, (220, 20, 30), 62, INTER_BL))
        A.put("otto", c.scritta("OTTICO", 260, 130, (90, 30, 120), WHITE, 52, INTER_BL))
        im = Image.new("RGBA", (260, 130), (240, 238, 230, 255))
        q = ImageDraw.Draw(im)
        q.ellipse([60, 62, 190, 112], fill=(24, 36, 70)), q.line([(176, 84), (196, 48), (180, 26), (206, 24)], fill=(24, 36, 70), width=13, joint="curve"), q.polygon([(204, 18), (226, 27), (204, 32)], fill=(224, 90, 30))
        A.put("cigno", im)
        A.put("grancia_xl", t_.grancia(900, 264))
        A.put("grancia_l", c.scritta("GRANCIA", 700, 100, (28, 44, 140, 0), (28, 44, 140), 116, INTER_BL, pad=0.0, spacing=8))
        im = c.scritta("GRANCIA", 220, 150, WHITE, blu, 40, INTER_BL)
        ImageDraw.Draw(im).rectangle([0, 120, 220, 150], fill=blu)
        A.put("st0", im)
        im = Image.new("RGBA", (210, 180), (26, 44, 120, 255))
        q = ImageDraw.Draw(im)
        q.text((105, 24), "APERTI PER VOI", font=k.font(INTER_B, 20), fill=WHITE, anchor="mm")
        for i, t in enumerate(("Lu-Me", "Gio", "Ve", "Sa")):
            q.text((18, 58 + i * 28), t, font=k.font(INTER_B, 17), fill=(250, 206, 0), anchor="lm"), q.text((192, 58 + i * 28), ("8-19", "8-21", "8-19", "8-18")[i], font=k.font(INTER_B, 17), fill=WHITE, anchor="rm")
        A.put("orari", im)
        for n, t, bg, fg in (("b_comfo", "Comforama", ros, WHITE), ("b_jumbu", "JUMBU", (222, 22, 32), WHITE), ("b_migrus", "MIGRUS", WHITE, (255, 102, 0)), ("st_ingresso", "INGRESSO", (28, 60, 150), WHITE)):
            A.put(n, c.scritta(t, 460, 112, bg, fg, 82, INTER_BL).rotate(90, expand=True))
    A = c.atlante(rng, c.negozi, fill)
    return c.files_of(A, rng), A
