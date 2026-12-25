"""Centro Lugano Sud at Grancia by hand: the long shopping centre along the Cantonale (lugano_sud.py).

One building 290 m long with one roof (311 m, swisstopo's surface model), four faces: the pleated white panels of the
north block with the glass bulge in its red steel cage; the white front of the middle with the boards of the big shops over
the dark ground floor, the grey cylinder between the two; the open plaza under the lattice roof on tree-like columns; the
blue furniture store to the south. Photos: docs/lugano_sud_foto.md. Every name on it is a parody.
"""
import math

import cadenazzo_kit as k
import lugano_sud_kit as c
import numpy as np
import stazioni_kit as sk
from cadenazzo_kit import bx, sides
from case_kit import INTER_B, INTER_BL, PLASTER
from lugano_sud_kit import BLU, LAMIERA, METAL, PIEGA, WHITE, lato, pl
from PIL import Image, ImageDraw
from shapely.geometry import Polygon, box

TOP, ROOF = 311.35, 310.85                 # the parapet and the roof
BASE = 300.7                               # over the ground floor
SOTTO = 292.0
MAGENTA = (204, 28, 78)
GIALLO = (250, 196, 24)
SCURO = (56, 62, 76)
BULGE = (4571.4, -1815.6, 16.2)


def _bulge(r=None, n=16):
    cx, cy, r0 = BULGE
    r = r or r0
    return [(cx + r * math.cos(a), cy + r * math.sin(a)) for a in np.radians(np.linspace(58, -74, n + 1))]


# the outline of the roof, clockwise from the north-west corner
CONTORNO = [(4509.0, -1770.5), (4581.6, -1780.5), (4580.0, -1801.6), *_bulge(), (4575.6, -1832.0), (4570.8, -1870.0), (4567.5, -1872.6), (4566.0, -1880.4),
            (4569.0, -1885.2), (4553.0, -1940.8), (4522.6, -1933.6), (4521.0, -1934.2), (4508.8, -1977.8), (4531.0, -1984.8), (4518.5, -2031.0),
            (4514.5, -2042.3), (4507.2, -2043.4), (4501.8, -2054.0), (4487.8, -2050.5), (4483.0, -2057.2), (4453.4, -2049.0), (4458.2, -2025.2),
            (4441.5, -2018.2), (4452.2, -1980.6), (4463.6, -1979.6), (4492.0, -1878.8), (4497.6, -1870.6), (4497.0, -1852.5)]
TETTOIA = [(4522.4, -1933.8), (4561.6, -1946.8), (4548.2, -1987.9), (4509.0, -1976.4)]
BANCHINA = [(4463.4, -1952.6), (4469.0, -1955.0), (4492.2, -1877.6), (4486.0, -1876.4)]          # the loading docks, west
BASSO = [(4443.6, -2020.0), (4458.2, -2025.4), (4453.6, -2040.6), (4438.4, -2035.2)]             # the low blue wing, south-west
FRONTE = [(4569.0, -1885.2), (4573.0, -1884.0), (4572.4, -1879.0), (4567.0, -1879.0)]
CENTRO_FP = c.impronta(CONTORNO, TETTOIA, BANCHINA, BASSO, FRONTE, [(4569.0, -1885.2), (4572.8, -1885.2), (4558.8, -1945.2), (4553.0, -1944.8)],
                       vecchi=[(4434.4, -2050, 4449, -2036), (4506.4, -2050, 4515, -2042), (4528, -1998, 4546.6, -1984)])


def _near(s, a, b, tol=0.6):
    return math.dist(s.a, a) < tol and math.dist(s.b, b) < tol


def _kind(s):
    """What clads a side of the outline: 'curva', 'nord', 'blu' or 'interno' (under the lattice roof)."""
    mx, my = (s.a + s.b) / 2
    cx, cy, r = BULGE
    if abs(math.hypot(mx - cx, my - cy) - r) < 0.4 and s.L < 4 and mx > cx:
        return "curva"
    if my < -1977.9 or (mx < 4470 and my < -1976):
        return "blu"
    if -1978 < my < -1933 and 4508 < mx < 4553:
        return "interno"
    return "nord"


def centro(m, d, A, z):
    for s in sides(CONTORNO):
        mx, my = (s.a + s.b) / 2
        kind = _kind(s)
        east = s.n[0] > 0.6
        if kind == "curva":
            _curva(m, d, A, s, z)
            continue
        if kind == "blu":
            c.pelle(m, s, BASE, TOP, BLU, LAMIERA, tile=(1.6, 1.6))
            s.panel(m, PLASTER, box(0, SOTTO, s.L, BASE), pl((34, 44, 82)))
            c.coping(m, s, ROOF, TOP, (24, 84, 176))
            if s.L > 9 and (east or s.n[1] < -0.6):
                g = z(*s.uv(s.L / 2, 1.5))
                c.vetrine(m, d, A, s, g + 0.1, 3.0, ("s0", "s1"), 1.0, s.L - 1.0, 4.0)
            continue
        if kind == "interno":
            _interno(m, d, A, s, z)
            continue
        c.pelle(m, s, BASE, TOP, (246, 248, 248))
        s.panel(m, PLASTER, box(0, SOTTO, s.L, BASE), pl(SCURO))
        c.coping(m, s, ROOF, TOP, (208, 212, 214))
        if s.L > 8 and (east or s.n[1] > 0.6):
            g = max(z(*s.uv(x, 1.5)) for x in (2, s.L / 2, s.L - 2))
            c.vetrine(m, d, A, s, g + 0.1, BASE - g - 0.75, ("s0", "s1", "v1", "s1", "v3"), 1.0, s.L - 1.0, 4.2)
            s.box(m, 0, s.L, BASE - 0.32, BASE, (70, 76, 90), 0.12, 0.0, METAL)
        elif s.L > 30:                                                          # the back: doors and louvres
            for x in np.arange(6, s.L - 5, 11.0):
                g = z(*s.uv(x, 1.0))
                s.box(m, x - 1.6, x + 1.6, g, g + 3.4, (168, 172, 176), 0.05, 0.0, LAMIERA)
    _roof(m, d, A)
    _boards(m, d, A, z)
    _middle(m, d, A, z)
    _plaza(m, d, A, z)
    _blue(m, d, A, z)
    _docks(m, d, A, z)


def _curva(m, d, A, s, z):
    """The bulge at the north-east corner: glass behind a cage of red steel, plain panels further round."""
    cx, cy, r = BULGE
    mid = (s.a + s.b) / 2
    a = math.degrees(math.atan2(mid[1] - cy, mid[0] - cx))
    c.coping(m, s, ROOF, TOP, (208, 212, 214))
    if a < -38:
        c.pelle(m, s, BASE, TOP, (244, 224, 218))
        s.panel(m, PLASTER, box(0, SOTTO, s.L, BASE), pl(SCURO))
        return
    s.panel(m, PLASTER, box(0, SOTTO, s.L, TOP), pl((70, 74, 82)))
    g = z(*s.uv(s.L / 2, 1.2))
    lv = [g + 0.1, 300.6, 304.1, 307.6, 311.0]
    for i, (a0, a1) in enumerate(zip(lv[:-1], lv[1:])):
        s.fill(d, A, "vetro_curva" if i else "v1", box(0, a0, s.L, a1 - 0.15), 0.05)
    # the cage, a metre and a bit before the glass
    q = 1.15
    k0, k1 = s.uv(0, q), s.uv(s.L, q)
    e = lato(k0, k1)
    k.tube(m, [m.F.W(*k0, g - 0.4), m.F.W(*k0, 313.0)], 0.21, MAGENTA, 8)
    for zz in (*lv[1:], 312.9):
        bx(m, e, -0.05, e.L + 0.05, zz - 0.16, zz + 0.16, MAGENTA, 0.13, -0.13)
    for zz in lv[1:4]:
        k.tube(d, [m.F.W(*k0, zz), m.F.W(*s.uv(0, 0.0), zz)], 0.07, MAGENTA, 6)
    bx(d, e, e.L / 2 - 0.05, e.L / 2 + 0.05, g, 311.0, MAGENTA, 0.05, -0.05)


def _roof(m, d, A):
    c.tetto(m, CONTORNO, ROOF, (214, 206, 188))
    n1, n2 = (0.985, 0.17), (0.275, 0.961)                        # along the two halves of the building (east, north)
    for P, col, top in (([(4522.6, -1824.8), (4547.0, -1827.6), (4551.4, -1800.2), (4526.2, -1796.6)], (168, 174, 178), 316.2),
                        ([(4498.2, -1918.4), (4523.2, -1925.2), (4531.2, -1898.6), (4506.4, -1890.8)], (168, 174, 178), 316.2),
                        ([(4473.4, -2004.6), (4498.0, -2011.6), (4505.6, -1985.4), (4481.4, -1978.0)], (24, 92, 190), 316.2)):
        c.scatola(m, P, ROOF, top, col, LAMIERA, (140, 142, 142))
        s = max(sides(P), key=lambda q: q.n[0])
        for x in np.arange(3, s.L - 2, 5.2):
            s.box(d, x, x + 3.0, 312.4, 314.6, tuple(int(q * 0.72) for q in col), 0.06, 0.0, sk.RIB)
    P = [(4533.2, -1917.6), (4540.6, -1919.8), (4545.4, -1904.2), (4538.2, -1902.0)]                 # the lantern
    c.scatola(m, P, ROOF, 313.4, (222, 224, 222), PIEGA)
    for s in sides(P):
        for x in np.arange(0.6, s.L - 1.4, 1.9):
            s.box(d, x, x + 1.5, 311.6, 312.8, (28, 92, 180), 0.05, 0.0, METAL)
            s.box(d, x + 0.12, x + 1.38, 311.72, 312.68, (150, 176, 196), 0.06, 0.0, METAL)
    for a, along, L, D, r in (((4512, -1794), n1, 12, 16, 8), ((4531, -1794), n1, 40, 9, 4), ((4553, -1826), n1, 14, 24, 11), ((4503, -1850), n1, 60, 19, 9),
                              ((4501, -1868), n1, 62, 15, 7), ((4548, -1897), (0.961, -0.275), 14, 18, 8), ((4495, -1889), (0.961, -0.275), 9, 7, 3),
                              ((4478, -1946), (0.961, -0.275), 26, 20, 9), ((4473, -1970), (0.961, -0.275), 30, 20, 9), ((4506, -2010), (0.961, -0.275), 15, 22, 10),
                              ((4466, -2042), (0.961, -0.275), 36, 24, 11), ((4500, -2041), (0.961, -0.275), 11, 26, 12), ((4450, -2008), (0.961, -0.275), 17, 14, 6)):
        c.solare(m, a, along, L, D, ROOF, r)
    # the ducts and the machines
    for p, q, r in (((4545, -1799), (4538, -1791), 0.45), ((4532, -1798), (4531, -1790), 0.45), ((4522, -1805), (4511, -1802), 0.7), ((4522, -1809), (4511, -1807), 0.7),
                    ((4499, -1911), (4487, -1907), 0.7), ((4498, -1916), (4486, -1911), 0.9), ((4481, -1980), (4467, -1976), 0.8), ((4505, -1927), (4493, -1970), 0.45)):
        m.tube(METAL, [m.F.W(*p, ROOF + 1.0), m.F.W(*q, ROOF + 1.0)], r, (186, 190, 192), 10)
    for u, v, w, h in ((4507, -1813, 6, 3.6), (4573.5, -1815.5, 5.5, 2.9), (4483.5, -1927, 3.0, 2.6), (4458, -2014, 9, 2.4), (4470, -2028, 7, 3.0), (4513, -2038, 5, 2.0),
                       (4454, -1986, 4, 2.0)):
        c.scatola(m, c.rett((u, v), (0.961, 0.275), w, 4.2), ROOF, ROOF + h, (180, 184, 188))
    for y in (-1845.5, -1849.5, -1853.5, -1857.5, -1861.5, -1865.5):
        m.box(METAL, 4566.4, 4568.0, y - 0.8, y + 0.8, ROOF, ROOF + 1.5, (206, 208, 208), skip=("-z",))


def _boards(m, d, A, z):
    f = lato((4553.0, -1940.8), (4569.0, -1885.2))
    c.insegna(m, d, A, f, 12.0, 306.9, 15.0, 3.0, "medio", 0.35)
    c.insegna(m, d, A, f, 36.4, 306.9, 17.4, 3.5, "coup", 0.35)
    n = lato((4570.8, -1870.0), (4575.6, -1832.0))
    c.insegna(m, d, A, n, 6.6, 301.6, 9.6, 9.2, "loghi", 0.3)
    # the grey cylinder in the notch between the two blocks
    u, v = 4566.9, -1876.4
    m.tube(METAL, [m.F.W(u, v, SOTTO), m.F.W(u, v, 312.1)], 3.5, (98, 104, 112), 32)
    m.poly_flat(METAL, [(u + 3.5 * math.cos(a), v + 3.5 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 33)[:-1]], 312.1, True, (120, 124, 130))
    for zz in (300.7, 304.5, 308.3, 311.7):
        d.tube(METAL, [m.F.W(u, v, zz), m.F.W(u, v, zz + 0.12)], 3.54, (76, 82, 90), 32)
    # the red sign on the corner of the bulge
    cx, cy, r = BULGE
    for a in (18.0,):
        t = np.array([-math.sin(math.radians(a)), math.cos(math.radians(a))])
        p = np.array([cx, cy]) + (r + 1.0) * np.array([math.cos(math.radians(a)), math.sin(math.radians(a))])
        c.bifacciale(m, d, A, p - 4.2 * t, p + 4.2 * t, 313.1, 316.6, "centro_rosso", 0.5, (190, 24, 40))
        for q in (-3, 3):
            w = p + q * t
            m.box(METAL, w[0] - 0.12, w[0] + 0.12, w[1] - 0.12, w[1] + 0.12, 310.8, 313.2, MAGENTA)


def _middle(m, d, A, z):
    """The street front of the middle block: canopy, letters and flags over the dark ground floor."""
    f = lato((4553.0, -1940.8), (4569.0, -1885.2))
    f.box(m, 0.0, f.L, BASE - 0.45, BASE + 0.05, (238, 240, 240), 2.7, 0.0, METAL)
    f.box(d, 0.0, f.L, BASE - 0.30, BASE - 0.12, (30, 78, 170), 2.73, 2.6, METAL)
    for x in np.arange(3.5, f.L, 7.0):
        p = f.uv(x, 2.3)
        g = z(*p)
        m.tube(METAL, [m.F.W(*p, g - 0.4), m.F.W(*p, BASE - 0.4)], 0.13, (222, 224, 226), 8)
    s = lato(f.uv(41, 2.5), f.uv(52, 2.5))
    c.lettere(d, A, s.a, s.b, BASE + 0.15, BASE + 2.55, "ikae_giallo")
    s.box(m, 0.4, s.L - 0.4, BASE + 0.05, BASE + 0.15, (40, 44, 60), 0.06, -0.06, METAL)


def _interno(m, d, A, s, z):
    """The walls under the lattice roof: glass on two floors, yellow above the store, white above the shops."""
    west = s.n[0] > 0.5
    up = 304.4
    if west:
        s.panel(m, PLASTER, box(0, up, s.L, 308.0), pl(BLU))
        s.panel(m, PLASTER, box(0, 308.0, s.L, TOP), pl(GIALLO))
        s.box(m, s.L * 0.18, s.L * 0.72, 306.3, TOP + 0.3, GIALLO, 1.3, 0.0, METAL)
    else:
        c.pelle(m, s, up, TOP, (244, 246, 246))
    s.panel(m, PLASTER, box(0, SOTTO, s.L, up), pl(SCURO))
    c.coping(m, s, ROOF, TOP, GIALLO if west else (208, 212, 214))
    if s.L > 6:
        g = z(*s.uv(s.L / 2, 1.5))
        c.vetrine(m, d, A, s, g + 0.1, 3.5, ("v1", "porta", "v0", "v3", "s0"), 0.6, s.L - 0.6, 4.2)
        c.vetrine(m, d, A, s, PIANO + 0.1, 3.2, ("s0", "v2", "v5", "porta", "v4"), 0.6, s.L - 0.6, 4.2, seed=3)


PIANO = 300.4                                  # the terrace on the first floor


def _plaza(m, d, A, z):
    """The lattice roof, its columns, the terrace and the escalators under it."""
    P = k.ccw(TETTOIA)
    poly = Polygon(P)
    zb, zt = 306.1, 308.2
    sk.m_flat(m, sk.RIB, poly, zt - 0.02, (206, 200, 186), 1.0, up=False)
    m.ring(METAL, P, zt, zt + 0.45, (176, 44, 40))
    inn = np.array(k.ccw(poly.buffer(-0.5, join_style="mitre").exterior.coords[:-1]))
    c.prato(m, inn, zt + 0.3)
    sk.m_flat(m, METAL, poly.difference(Polygon(inn)), zt + 0.45, (176, 44, 40))
    m.ring(METAL, inn, zt + 0.3, zt + 0.45, (150, 40, 36), inward=True)
    a, b, e, w = (np.array(q) for q in TETTOIA)                                 # north-west, north-east, south-east, south-west
    at = lambda i, j: (a + (b - a) * i) * (1 - j) + (w + (e - w) * i) * j
    c.lucernari(m, [at((i + 0.5) / 4, (j + 0.5) / 4) for i in range(4) for j in range(4)], zt + 0.3, b - a)
    for i in range(9):
        t = min(max(i / 8, 0.004), 0.996)
        sk.girder(d, A, "grata", at(t, 0), at(t, 1), zb, zt)
        sk.girder(d, A, "grata", at(0, t), at(1, t), zb, zt)
    for q in ([at(0, 0), at(1, 0)], [at(1, 0), at(1, 1)], [at(1, 1), at(0, 1)], [at(0, 1), at(0, 0)]):
        for zz in (zb, zt - 0.1):
            k.tube(m, [m.F.W(*q[0], zz), m.F.W(*q[1], zz)], 0.09, (206, 198, 178), 6)
    for i in (0.17, 0.5, 0.83):
        for j in (0.17, 0.5, 0.83):
            p = at(i, j)
            g = z(*p)
            m.tube(PLASTER, [m.F.W(*p, g - 0.5), m.F.W(*p, 303.9)], 0.42, pl((186, 182, 174)), 12)
            m.tube(PLASTER, [m.F.W(*p, 303.9), m.F.W(*p, 304.2)], 0.55, pl((170, 166, 158)), 12)
            for x, y in ((-0.075, -0.075), (0.075, -0.075), (0.075, 0.075), (-0.075, 0.075)):
                k.tube(m, [m.F.W(*p, 304.0), m.F.W(*at(i + x, j + y), zb + 0.05)], 0.13, (214, 208, 192), 6)
    # the sign on the south-east corner, over the car park
    s = lato(e, b)
    c.bifacciale(m, d, A, s.uv(3.0, 0.5), s.uv(12.0, 0.5), 306.0, 309.6, "centro_rosso", 0.5, (190, 24, 40))
    # the terrace: along both walls, its blue edge and glass
    T = [tuple(at(0.0, 0.0)), tuple(at(0.80, 0.0)), tuple(at(0.80, 0.24)), tuple(at(0.30, 0.24)), tuple(at(0.30, 0.96)), tuple(at(0.0, 0.96))]
    TP = Polygon(T).buffer(0)
    sk.m_flat(m, sk.STONE_M, TP, PIANO, (188, 184, 176))
    sk.m_flat(m, PLASTER, TP, PIANO - 0.5, pl((214, 214, 210)), up=False)
    m.ring(METAL, k.ccw(T), PIANO - 0.55, PIANO + 0.02, (26, 66, 150))
    for p, q in ((T[1], T[2]), (T[2], T[3]), (T[3], T[4]), (T[4], T[5])):
        r = lato(p, q)
        for q0, q1 in ((0.0, r.L),) if q != T[4] else ((0.0, r.L * 0.36), (r.L * 0.62, r.L)):
            bx(m, r, q0, q1, PIANO, PIANO + 1.0, (92, 140, 190), 0.03, -0.03)
            bx(d, r, q0, q1, PIANO + 1.0, PIANO + 1.07, (210, 214, 218), 0.05, -0.05)
    for i, j in ((0.55, 0.22), (0.76, 0.22), (0.28, 0.40), (0.28, 0.85)):
        p = at(i, j)
        m.tube(PLASTER, [m.F.W(*p, z(*p) - 0.4), m.F.W(*p, PIANO - 0.5)], 0.3, pl((196, 194, 188)), 10)
    # two escalators side by side, up to the terrace's edge
    r = lato(T[3], T[4])
    foot = at(0.30 + 0.30, 0.0) - at(0.30, 0.0)
    for x in (0.42, 0.52):
        hi = r.uv(r.L * x)
        lo = hi + foot
        g = z(*lo)
        t = (lo - hi) / np.hypot(*(lo - hi))
        n = np.array([-t[1], t[0]])
        for w0, zu, col in ((0.62, 0.0, (74, 78, 84)),):
            q = [(*(lo - n * w0), g + zu), (*(lo + n * w0), g + zu), (*(hi + n * w0), PIANO + zu), (*(hi - n * w0), PIANO + zu)]
            sl = (PIANO - g) / np.hypot(*(lo - hi))
            m.face(sk.RIB, *q, (*(t * sl), 1.0), col)
            m.face(METAL, *[(u, v, zz - 0.7) for u, v, zz in q], (*(-t * sl), -1.0), (196, 200, 204))
        for sg in (-1, 1):
            q0, q1 = lo + sg * n * 0.72, hi + sg * n * 0.72
            for f in (1, -1):
                m.face(METAL, (*q0, g - 0.6), (*q1, PIANO - 0.7), (*q1, PIANO + 0.95), (*q0, g + 0.95), (*(f * sg * n), 0), (170, 176, 182))
            k.tube(d, [m.F.W(*q0, g + 0.98), m.F.W(*q1, PIANO + 0.98)], 0.06, (24, 24, 26), 6)


def _blue(m, d, A, z):
    """The furniture store: the lighter corrugated bay, the picture, the yellow letters on the roof, the way in."""
    e = lato((4518.5, -2031.0), (4531.0, -1984.8))
    P = [tuple(e.uv(14, 0)), tuple(e.uv(14, 1.5)), tuple(e.uv(38, 1.5)), tuple(e.uv(38, 0))]
    c.scatola(m, P, 298.6, 310.2, (40, 108, 206), LAMIERA, (40, 90, 170))
    m.poly_flat(METAL, k.ccw(P), 298.6, False, (30, 80, 160))
    for x in np.arange(14, 38.1, 4.8):
        e.box(d, x - 0.08, x + 0.08, 298.6, 310.2, (18, 66, 150), 1.6, 1.5, METAL)
    c.lettere(d, A, (4513.4, -2017.0), (4518.2, -1999.4), 311.5, 316.2, "ikae_giallo")
    for t in np.linspace(0.05, 0.95, 5):
        u, v = 4513.4 + 4.8 * t, -2017.0 + 17.6 * t
        k.tube(m, [m.F.W(u, v, 310.8), m.F.W(u, v, 315.2)], 0.09, (120, 124, 130), 6)
        k.tube(m, [m.F.W(u - 1.9, v + 0.5, 310.8), m.F.W(u, v, 314.0)], 0.07, (120, 124, 130), 6)
    b = lato((4531.0, -1984.8), (4508.8, -1977.8))
    c.insegna(m, d, A, b, 6.8, 299.4, 11.6, 6.6, "quadro", 0.25, (30, 78, 170))
    k.letters3d(d, A, e, 6.0, 304.6, 9.6, 2.9, "ikae_giallo", 0.12)
    # the canopy over the way in
    C = [(4529.6, -1985.4), (4546.4, -1989.2), (4543.6, -1996.8), (4528.0, -1996.0)]
    m.poly_flat(METAL, k.ccw(C), 301.5, True, (226, 226, 222))
    m.poly_flat(sk.RIB, k.ccw(C), 301.0, False, (232, 232, 228))
    m.ring(METAL, k.ccw(C), 301.0, 301.5, (24, 84, 176))
    for u, v in ((4543.0, -1989.6), (4541.4, -1995.4), (4535.4, -1995.6)):
        m.tube(METAL, [m.F.W(u, v, z(u, v) - 0.4), m.F.W(u, v, 301.0)], 0.15, (222, 224, 226), 8)
    # the low wing at the south-west corner and its canopy over the lorries
    c.scatola(m, BASSO, SOTTO, 306.3, BLU, LAMIERA, (168, 170, 170), (24, 84, 176))
    P = [(4438.6, -2035.8), (4448.4, -2039.2), (4445.6, -2048.4), (4435.8, -2045.2)]
    c.scatola(m, P, 300.0, 300.8, (24, 84, 176), METAL, (178, 180, 180))
    m.poly_flat(METAL, k.ccw(P), 300.0, False, (220, 222, 222))
    for u, v in ((4436.6, -2044.6), (4445.2, -2047.4), (4440.8, -2046.2)):
        m.tube(METAL, [m.F.W(u, v, z(u, v) - 0.4), m.F.W(u, v, 300.0)], 0.14, (210, 212, 214), 8)


def _docks(m, d, A, z):
    P = BANCHINA
    c.scatola(m, P, SOTTO, 300.3, (214, 216, 214), PIEGA, (150, 152, 152))
    s = max((q for q in sides(P) if q.n[0] < -0.5), key=lambda q: q.L)
    for i, x in enumerate(np.arange(5, s.L - 3, 6.2)):
        g = z(*s.uv(x, 1.5))
        s.box(d, x - 1.9, x + 1.9, g + 0.9, g + 4.3, (34, 36, 40), 0.35, 0.0, METAL)
        s.box(d, x - 1.5, x + 1.5, g + 1.0, g + 3.9, (190, 194, 198), 0.38, 0.0, LAMIERA)
        s.box(d, x - 1.8, x + 1.8, g + 0.3, g + 0.9, (234, 190, 20), 0.36, 0.0, METAL)
    for i, x in enumerate((17.4, 42.2)):
        p = s.uv(x, 7.6)
        k.trailer(m, d, A, *p, z(*p), math.degrees(math.atan2(s.n[0], s.n[1])), "rimorchio" if i else "rimorchio2", L=12.6)


def insegne(m, d, A, z):
    """The totem at the way in from the Cantonale and the flags before the plaza."""
    p, q = (4602.6, -1883.6), (4609.8, -1885.9)
    g = z(4606.2, -1884.8)
    c.totem(m, d, A, p, q, g, [(14.4, 2.5, "t_centro", 0.4), (11.6, 2.6, "t_ikae", 1.0), (9.5, 1.95, "t_medio", 0.94), (7.5, 1.85, "t_coup", 0.94), (5.5, 1.85, "t_moda", 0.94), (3.5, 1.85, "t_moda2", 0.94)])
    dr = (0.42, 0.91)
    cols = ("b_ikae", (24, 84, 190), "b_ikae2", (222, 40, 70), "b_ikae", (250, 200, 30), "b_ikae2")
    for i, col in enumerate(cols):
        u, v = 4562.5 - i * 1.15, -1956.0 - i * 3.6
        c.bandiera(m, d, A, u, v, z(u, v), 9.0, col if isinstance(col, str) else None, col if not isinstance(col, str) else WHITE, dr)


BUILDINGS = [("Centro", CENTRO_FP, SOTTO, 330.0, centro), ("Insegne", [(4602, -1883), (4610, -1885), (4609, -1887), (4602, -1885)], 293.0, 320.0, insegne)]


# ------------------------------------------------------------------ pictures
def textures():
    rng = np.random.default_rng(1871)

    def fill(A, rng):
        A.put("grata", c.grata())
        A.put("medio", c.scritta("Media Murkt", 760, 150, WHITE, (214, 14, 22), 104, INTER_BL))
        A.put("coup", c.scritta("coup", 620, 125, WHITE, (232, 96, 22), 112, INTER_BL, spacing=6))
        A.put("ikae_giallo", c.scritta("IKAE", 560, 186, (250, 200, 24, 0), (250, 200, 24), 190, INTER_BL, pad=0.01, spacing=12))
        # the board with the shops of the centre
        im = Image.new("RGBA", (420, 402), (250, 250, 250, 255))
        q = ImageDraw.Draw(im)
        names = [("coup", (232, 96, 22)), ("H&N", (214, 14, 22)), ("D'UOMO", (20, 20, 20)), ("OCHSEN", (30, 30, 30)), ("ZARRA", (20, 20, 20)), ("GEUSS", (30, 30, 30)), ("ONLI", (20, 20, 20)),
                 ("C&B", (200, 20, 40)), ("batta", (214, 14, 22)), ("sald.", (20, 20, 20)), ("Swotch", (30, 30, 30)), ("KIKU", (90, 60, 120)), ("Tolly", (30, 90, 160)), ("OVSI", (20, 20, 20)),
                 ("Visilabo", (20, 120, 90)), ("FOOT L.", (190, 30, 40)), ("Pandura", (90, 90, 90)), ("chicca", (20, 60, 140))]
        for i, (t, col) in enumerate(names):
            x, y = 70 + 140 * (i % 3), 40 + 64 * (i // 3)
            s = 34
            while q.textlength(t, font=k.font(INTER_B, s)) > 118:
                s -= 2
            q.text((x, y), t, font=k.font(INTER_B, s), fill=col, anchor="mm")
        A.put("loghi", im)
        # the red sign of the centre: a small house with a heart, the name
        im = Image.new("RGBA", (460, 200), (206, 24, 38, 255))
        q = ImageDraw.Draw(im)
        q.line([(34, 96), (84, 46), (134, 96), (134, 154), (34, 154), (34, 96)], fill=WHITE, width=10, joint="curve")
        q.ellipse([62, 92, 86, 116], fill=WHITE), q.ellipse([82, 92, 106, 116], fill=WHITE), q.polygon([(63, 108), (105, 108), (84, 136)], fill=WHITE)
        q.text((300, 78), "CENTRO", font=k.font(INTER_BL, 70), fill=WHITE, anchor="mm")
        q.text((300, 146), "LUGANO SUD", font=k.font(INTER_B, 43), fill=WHITE, anchor="mm")
        A.put("centro_rosso", im)
        A.put("t_centro", im.crop((10, 26, 160, 176)))
        blu, gia = (10, 62, 150), (250, 200, 24)
        A.put("t_ikae", c.scritta("IKAE", 420, 150, blu, gia, 140, INTER_BL, spacing=8))
        A.put("t_medio", c.scritta("Media Murkt", 420, 112, WHITE, (214, 14, 22), 66, INTER_BL))
        A.put("t_coup", c.scritta("coup", 420, 108, WHITE, (232, 96, 22), 92, INTER_BL))
        im = Image.new("RGBA", (420, 108), WHITE + (255,))
        q = ImageDraw.Draw(im)
        q.text((100, 54), "H&N", font=k.font(INTER_BL, 66), fill=(214, 14, 22), anchor="mm")
        q.text((306, 54), "OCHSEN\nSPURT", font=k.font(INTER_B, 38), fill=(30, 60, 120), anchor="mm", align="center")
        A.put("t_moda", im)
        im = Image.new("RGBA", (420, 108), (24, 24, 26, 255))
        q = ImageDraw.Draw(im)
        q.text((110, 54), "ZARRA", font=k.font(INTER_B, 50), fill=WHITE, anchor="mm")
        q.ellipse([262, 8, 354, 100], fill=WHITE), q.text((308, 54), "C&B", font=k.font(INTER_BL, 40), fill=(24, 24, 26), anchor="mm")
        A.put("t_moda2", im)
        for n, bg, fg in (("b_ikae", blu, gia), ("b_ikae2", gia, blu)):
            A.put(n, c.scritta("IKAE", 400, 100, bg, fg, 84, INTER_BL).rotate(90, expand=True))
        # the picture on the blue wall: a living room, drawn
        w, h = 520, 296
        im = Image.new("RGBA", (w, h), (236, 214, 168, 255))
        q = ImageDraw.Draw(im)
        q.rectangle([0, 212, w, h], fill=(176, 128, 84))
        q.rectangle([20, 24, 180, 150], fill=(250, 250, 246)), q.rectangle([30, 34, 170, 140], fill=(120, 176, 210))
        q.rectangle([200, 146, 420, 214], fill=(28, 92, 150)), q.rectangle([188, 168, 214, 238], fill=(20, 74, 130)), q.rectangle([408, 168, 434, 238], fill=(20, 74, 130))
        q.rectangle([200, 200, 420, 232], fill=(36, 108, 172)), q.rectangle([226, 160, 270, 204], fill=(244, 190, 40)), q.rectangle([350, 160, 394, 204], fill=(214, 70, 60))
        q.line([(468, 236), (468, 70)], fill=(40, 40, 40), width=5), q.polygon([(440, 92), (496, 92), (482, 46), (454, 46)], fill=(250, 236, 180))
        q.ellipse([60, 170, 140, 250], fill=(120, 150, 70)), q.rectangle([84, 230, 116, 262], fill=(230, 230, 226))
        q.rectangle([230, 20, 420, 92], fill=blu), q.text((325, 56), "Ciao casa!", font=k.font(INTER_BL, 36), fill=gia, anchor="mm")
        A.put("quadro", im)
        A.put("rimorchio", c.scritta("IKAE  tutto in piano", 620, 130, blu, gia, 60, INTER_BL))
        A.put("rimorchio2", c.scritta("coup  ogni giorno", 620, 130, WHITE, (232, 96, 22), 66, INTER_BL))
        im = k.vetrina(230, 190, rng, frame=(196, 36, 76), panes=2, base=(64, 84, 104), sky=60, trans=0.5)
        A.put("vetro_curva", im)
    A = c.atlante(rng, c.negozi, fill)
    return c.files_of(A, rng), A
