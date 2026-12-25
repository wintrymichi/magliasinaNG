"""North of Centro Lugano Sud by hand: the sports hall on Via alla Roggia, the black office tower, the brown sofa shop, the
flat canopy and the builder's long sheds along the Cantonale, the charging posts in the car park (lugano_sud.py)."""
import math

import cadenazzo_kit as k
import lugano_sud_kit as c
import numpy as np
import shapely
import stazioni_kit as sk
from cadenazzo_kit import bx, row, sides
from case_kit import INTER_B, INTER_BL, PLASTER
from lugano_sud_kit import LAMIERA, METAL, PIEGA, WHITE, lato, pl
from PIL import Image, ImageDraw
from shapely.geometry import Polygon, box
from stazioni_kit import rect

SPORT = [(4540.6, -1717.9), (4613.4, -1723.0), (4611.2, -1754.0), (4538.5, -1749.2)]
SPORT_E = [(4613.4, -1723.0), (4627.8, -1724.0), (4625.7, -1755.3), (4611.2, -1754.0)]
SPORT_O = [(4534.6, -1720.2), (4540.6, -1720.6), (4538.7, -1746.6), (4533.0, -1746.2)]
TORRE = [(4626.4, -1696.8), (4639.4, -1696.8), (4639.4, -1682.0), (4626.4, -1682.0)]
TORRE_B = [(4621.6, -1702.6), (4643.0, -1702.6), (4643.0, -1680.8), (4621.6, -1680.8)]
DIVANI = [(4587.6, -1838.6), (4604.3, -1842.0), (4599.2, -1871.8), (4581.0, -1868.4)]
PENSILINA = [(4617.4, -1783.6), (4631.4, -1785.2), (4628.2, -1812.2), (4614.2, -1810.4)]
SALMONE = (222, 178, 146)
LX, NX = np.array([-0.1243, -0.9922]), np.array([0.9922, -0.1243])         # along the sheds (south), to their east
O_CAP = np.array([4647.0, -1799.2])


def _cap(x0, x1, w):
    """A stretch of the builder's sheds: x0..x1 along the road from the north end, w deep."""
    q = [O_CAP + LX * x0, O_CAP + LX * x1, O_CAP + LX * x1 + NX * w, O_CAP + LX * x0 + NX * w]
    return [tuple(p) for p in q]


CAP_A, CAP_T, CAP_C = _cap(0.0, 49.0, 16.6), _cap(49.0, 70.0, 17.0), _cap(70.0, 111.0, 10.8)
CAP_D = [(4659.4, -1723.5), (4660.9, -1775.6), (4676.6, -1774.9), (4675.2, -1722.9)]


def sport(m, d, A, z):
    """The sports hall: light panels over a grey foot, the higher glazed end with red frames, the open roof before it."""
    for P, top in ((SPORT, 302.6), (SPORT_O, 301.4)):
        for s in sides(P):
            c.pelle(m, s, 298.4, top, (232, 236, 238), PIEGA)
            s.panel(m, PLASTER, box(0, 293.0, s.L, 298.4), pl((150, 156, 162)))
            c.coping(m, s, top - 0.3, top, (24, 104, 176))
            if s.L > 20:
                for x in np.arange(6.0, s.L - 4, 11.0):
                    g = z(*s.uv(x, 1.5))
                    s.box(d, x - 1.8, x + 1.8, g, g + 3.6, (196, 200, 204), 0.06, 0.0, LAMIERA)
        c.tetto(m, P, top - 0.3, (196, 198, 196))
    n = np.array([0.0703, -0.9975])
    t = np.array([0.9975, 0.0703]) * np.array([1, -1])
    P = [(4591.6, -1721.5), (4613.4, -1723.0), (4611.2, -1754.0), (4589.4, -1752.5)]
    for s in sides(P):
        s.panel(m, PLASTER, box(0, 301.5, s.L, 304.9), pl((232, 234, 236)))
        s.box(m, -0.1, s.L + 0.1, 304.2, 305.0, (24, 104, 176), 0.12, 0.0, METAL)
    c.tetto(m, P, 304.7, (186, 188, 186))
    e = lato(SPORT[2], SPORT[1])
    g = z(*e.uv(15, 5))
    e.panel(m, PLASTER, box(0, 293.0, e.L, 301.6), pl((226, 230, 232)), 0.03)
    e.box(m, 0.6, e.L - 0.6, g + 0.05, g + 5.2, (190, 26, 36), 0.12, 0.03, METAL)
    for i in range(6):
        for j in range(2):
            e.fill(d, A, ("v1", "s0", "porta", "v3", "s1", "v5")[i] if j == 0 else "s0", box(0.9 + i * 4.92, g + 0.25 + j * 2.5, 5.5 + i * 4.92, g + 2.55 + j * 2.5), 0.14)
    for s, x, w in ((e, e.L / 2, 17.0), (lato(P[3], P[2]), 10.8, 15.0), (lato(P[1], P[0]), 10.8, 15.0)):
        c.insegna(m, d, A, s, x, 301.75 if s is not e else 301.8, w, 2.3, "decath", 0.3, (0, 110, 176))
    # the open roof
    Q = k.ccw(Polygon(SPORT_E).exterior.coords[:-1])
    m.poly_flat(sk.RIB, Q, 301.2, False, (222, 224, 222))
    c.tetto(m, Q, 301.9, (190, 192, 190))
    m.ring(METAL, Q, 301.2, 301.95, (226, 230, 232))
    s = lato(SPORT_E[2], SPORT_E[1])
    for o in (-0.8, -7.2):
        for x in np.linspace(1.0, s.L - 1.0, 6):
            p = s.uv(x, o)
            m.tube(METAL, [m.F.W(*p, z(*p) - 0.5), m.F.W(*p, 301.2)], 0.13, (190, 26, 36), 8)
    c.solare(m, (4541.0, -1746.5), (0.9975, -0.0703), 46.0, 24.0, 302.35, 11, 5.0)


def torre(m, d, A, z):
    """The black office tower on its grey foot, with the antennas on its core."""
    for s in sides(TORRE_B):
        g = z(*s.uv(s.L / 2, 1.0))
        s.panel(m, PLASTER, box(0, 293.0, s.L, 306.3), pl((66, 70, 76)))
        for j in range(2):
            c.vetrine(m, d, A, s, 299.6 + j * 3.3, 2.9, ("nero", "nero2"), 0.6, s.L - 0.6, 3.4, 0.12)
        c.coping(m, s, 305.9, 306.3, (90, 96, 102))
        if s.n[0] > 0.5 or s.n[1] < -0.5:
            s.box(m, 1.0, s.L - 1.0, 299.0, 299.5, (200, 30, 40), 0.5, 0.0, METAL)
    c.tetto(m, TORRE_B, 305.9)
    for s in sides(TORRE):
        s.panel(m, PLASTER, box(0, 305.5, s.L, 313.4), pl((44, 48, 54)))
        for j in range(2):
            c.vetrine(m, d, A, s, 306.5 + j * 3.4, 3.1, ("nero", "nero2"), 0.3, s.L - 0.3, 3.0, 0.1)
        c.coping(m, s, 313.0, 313.4, (60, 64, 70))
    c.tetto(m, TORRE, 313.0)
    P = [(4622.4, -1692.6), (4627.2, -1692.6), (4627.2, -1686.0), (4622.4, -1686.0)]
    for s in sides(P):
        s.panel(m, PLASTER, box(0, 293.0, s.L, 315.2), pl((170, 168, 162)))
    c.tetto(m, P, 315.2, (150, 150, 146))
    for u, v, h in ((4623.4, -1691.6, 4.4), (4626.2, -1691.6, 3.6), (4623.4, -1687.0, 3.8), (4626.2, -1687.0, 4.4)):
        m.tube(METAL, [m.F.W(u, v, 315.2), m.F.W(u, v, 315.2 + h)], 0.05, (190, 192, 194), 6)
        m.box(METAL, u - 0.16, u + 0.16, v - 0.1, v + 0.1, 315.2 + h - 1.9, 315.2 + h - 0.1, (226, 228, 228))
    e = lato(TORRE_B[1], TORRE_B[2])
    c.bifacciale(m, d, A, e.uv(4.0, 1.4), e.uv(6.4, 1.4), 299.9, 305.7, "st_uffici", 0.3)


def divani(m, d, A, z):
    """The sofa shop: a dark brown box with its red square and white name, glass at the foot, banners by the road."""
    g = min(z(x + 0.0, y) for x, y in ((4603.5, -1857.0), (4590.0, -1873.0), (4584.0, -1852.0)))
    top = 302.3
    for s in sides(DIVANI):
        s.panel(m, PLASTER, box(0, 292.5, s.L, top), pl((66, 44, 38)))
        s.box(m, -0.05, s.L + 0.05, g + 3.5, top + 0.35, (66, 44, 38), 0.35, 0.0, METAL)
        for x in np.arange(0, s.L, 3.0):
            s.box(d, x - 0.02, x + 0.02, g + 3.5, top + 0.35, (46, 30, 26), 0.36, 0.0, METAL)
        c.vetrine(m, d, A, s, g + 0.25, 3.0, ("divano0", "s1", "divano1", "divano0"), 0.8, s.L - 0.8, 3.6)
        c.coping(m, s, top - 0.2, top + 0.35, (84, 60, 52), 0.3, 0.36)
        x = s.L * 0.5
        w = 14.0 if s.L > 20 else 11.0
        s.fill(d, A, "poltrona", box(x - w / 2, g + 3.7, x + w / 2, top + 0.2), 0.372)
    c.tetto(m, DIVANI, top - 0.2, (150, 150, 148))
    s = lato(DIVANI[2], DIVANI[1])
    c.solare(m, s.uv(2.0, -2.0), s.d, s.L - 4.0, 13.4, top - 0.2, 6, 6.0)
    for i in range(4):
        u, v = 4608.6 - i * 0.55, -1851.5 - i * 4.4
        c.bandiera(m, d, A, u, v, z(u, v), 6.4, "b_poltrona", WHITE, (0.17, 0.98), 1.2, 4.6, (60, 60, 64))
    u, v = 4609.6, -1874.4
    gg = z(u, v)
    c.bifacciale(m, d, A, (u - 0.75, v + 0.3), (u + 0.75, v - 0.3), gg, gg + 7.4, "t_poltrona", 0.45, (40, 30, 30))


def pensilina(m, d, A, z):
    """The long flat canopy of the old filling station."""
    m.poly_flat(sk.RIB, PENSILINA, 299.5, False, (232, 234, 232))
    c.tetto(m, PENSILINA, 300.1, (206, 208, 206))
    P = k.ccw(PENSILINA)
    m.ring(METAL, P, 299.5, 300.2, (176, 180, 184))
    a, b, c_, d_ = (np.array(q) for q in PENSILINA)
    for t in (0.14, 0.5, 0.86):
        for w in (0.25, 0.75):
            p = (a + (b - a) * w) * (1 - t) + (d_ + (c_ - d_) * w) * t
            m.box(METAL, p[0] - 0.14, p[0] + 0.14, p[1] - 0.14, p[1] + 0.14, z(*p) - 0.5, 299.5, (196, 200, 202), skip=("-z", "+z"))
    for w in (0.25, 0.75):
        p, q = a + (b - a) * w, d_ + (c_ - d_) * w
        for x in np.arange(2.0, math.dist(p, q) - 1, 3.4):
            u = p + (q - p) / math.dist(p, q) * x
            d.box(METAL, u[0] - 0.12, u[0] + 0.12, u[1] - 0.6, u[1] + 0.6, 299.42, 299.5, (250, 250, 240), skip=("+z",))
    K = [(4619.6, -1792.0), (4625.0, -1792.7), (4624.2, -1799.6), (4618.8, -1799.0)]
    for s in sides(K):
        s.panel(m, PLASTER, box(0, 293.5, s.L, 299.5), pl((214, 212, 204)))
        c.vetrine(m, d, A, s, z(*s.uv(2, 0.8)) + 0.4, 2.3, ("s1", "v3"), 0.5, s.L - 0.5, 2.4)


def _falda(m, P, ze, zr, col=(168, 164, 154), over=0.8):
    """A two-pitched roof of corrugated fibre cement, its ridge along the first side of P."""
    a, b, c0, d0 = (np.array(q, float) for q in P)
    t, n = (b - a) / np.hypot(*(b - a)), (d0 - a) / np.hypot(*(d0 - a))
    D = float(np.hypot(*(d0 - a)))
    k_ = (zr - ze) / (D / 2)
    a, b = a - t * 0.5, b + t * 0.5
    L = float(np.hypot(*(b - a)))
    for y0, y1, z0, z1 in ((-over, D / 2, ze - k_ * over, zr), (D / 2, D + over, zr, ze - k_ * over)):
        q = [(*(a + n * y0), z0), (*(b + n * y0), z0), (*(b + n * y1), z1), (*(a + n * y1), z1)]
        f = math.hypot(y1 - y0, z1 - z0)
        nn = (*(-n * (z1 - z0)), y1 - y0)
        m.face(LAMIERA, *q, nn, col, uvs=[(0, 0), (L, 0), (L, f), (0, f)])
        m.face(METAL, *[(u, v, w - 0.12) for u, v, w in q], tuple(-v for v in nn), (96, 84, 72))
        for i, j, o in ((0, 1, -n), (1, 2, t), (2, 3, n), (3, 0, -t)):
            if (y0 < 0 and i == 2) or (y0 > 0 and i == 0):
                continue
            u, v = q[i], q[j]
            m.face(METAL, (*u[:2], u[2] - 0.12), (*v[:2], v[2] - 0.12), v, u, (*o, 0), (120, 112, 100))


def _timpano(m, P, ze, zr, col):
    a, b, c0, d0 = P
    for p, q in ((a, d0), (b, c0)):
        s = lato(p, q)
        g = Polygon([(0, ze - 0.05), (s.L, ze - 0.05), (s.L / 2, zr - 0.05)])
        s.panel(m, PLASTER, g, pl(col))
        r = lato(q, p)
        r.panel(m, PLASTER, g, pl(col))


def capannoni(m, d, A, z):
    """The builder's sheds: salmon plaster on concrete blocks, blue-grey barred windows, the open timber roof between."""
    for P, ze, zr, n in ((CAP_A, 301.3, 302.6, 9), (CAP_C, 299.5, 300.95, 9), (CAP_D, 302.2, 303.4, 6)):
        for i, s in enumerate(sides(P)):
            g = z(*s.uv(s.L / 2, 1.0)) if s.n[0] < -0.5 else 296.4
            op = []
            if s.n[0] < -0.5:
                op = row(s.L, n, g + 1.5, 1.15, 2.0, "f_sbarre", 2.0, s.L - 1.5)
            elif s.L < 20:
                op = [(rect(s.L * 0.5, g + 0.2, 4.2, 3.6), "portone")] if ze > 300 else [(rect(s.L * 0.22, g + 0.2, 2.6, 2.4), "portone"), (rect(s.L * 0.8, g + 0.1, 1.2, 2.2), "portone")]
            s.wall(m, d, A, [(292.0, ze, SALMONE)], op, reveal=0.2)
            if s.n[0] < -0.5:
                for x in (0.4, s.L * 0.5, s.L - 0.4):
                    k.downpipe(d, s, x, g, ze - 0.4, (120, 140, 156))
        _timpano(m, P, ze, zr, SALMONE)
        _falda(m, P, ze, zr)
    # the wing that joins the north shed to the long one
    P = [(4671.0, -1775.4), (4678.6, -1775.2), (4670.8, -1804.4), (4661.4, -1802.6)]
    for s in sides(P):
        s.panel(m, PLASTER, box(0, 292.0, s.L, 301.6), pl(SALMONE))
        s.box(m, -0.3, s.L + 0.3, 301.6, 301.8, (150, 144, 134), 0.3, 0.0, METAL)
    m.poly_flat(LAMIERA, k.ccw(P), 301.8, True, (168, 164, 154))
    # the open part: steel posts, painted blue, a trussed roof
    a, b, c0, d0 = (np.array(q) for q in CAP_T)
    _falda(m, CAP_T, 302.6, 304.0)
    for t in (0.02, 0.34, 0.66, 0.98):
        p, q = a + (b - a) * t, d0 + (c0 - d0) * t
        for w in (p, q):
            g = z(*w)
            m.box(METAL, w[0] - 0.15, w[0] + 0.15, w[1] - 0.15, w[1] + 0.15, g - 0.5, 302.5, (70, 110, 150), skip=("-z",))
        r = (p + q) / 2
        for u, v in (((*p, 302.4), (*q, 302.4)), ((*p, 302.4), (*r, 303.7)), ((*q, 302.4), (*r, 303.7)), ((*r, 302.4), (*r, 303.7)), ((*(p * 0.75 + q * 0.25), 302.4), (*(p * 0.75 + q * 0.25), 303.0)),
                     ((*(p * 0.25 + q * 0.75), 302.4), (*(p * 0.25 + q * 0.75), 303.0))):
            k.tube(m, [m.F.W(*u), m.F.W(*v)], 0.08, (74, 60, 48), 6)
    # stacks in the open part: red formwork, grey scaffolding, planks
    rng = np.random.default_rng(3)
    for i, (t, w, col) in enumerate(((0.12, 5.5, (186, 60, 40)), (0.12, 9.0, (186, 60, 40)), (0.30, 6.5, (150, 152, 152)), (0.30, 10.5, (176, 140, 90)), (0.50, 5.8, (150, 152, 152)),
                                     (0.52, 10.0, (176, 140, 90)), (0.74, 6.2, (186, 60, 40)), (0.76, 10.6, (150, 152, 152)))):
        p = a + (b - a) * t + NX * w
        g = z(*p)
        for j in range(3 + i % 3):
            P = c.rett(p + rng.uniform(-0.1, 0.1, 2), LX, 3.0, 1.3)
            m.ring(METAL, P, g + j * 0.5, g + j * 0.5 + 0.42, tuple(int(q * rng.uniform(0.85, 1.1)) for q in col))
            m.poly_flat(METAL, P, g + j * 0.5 + 0.42, True, col)
    # the board of the firm on the south gable
    s = lato(CAP_C[1], CAP_C[2])
    c.insegna(m, d, A, s, s.L * 0.5, 297.0, 4.6, 2.4, "impresa", 0.06)


def ricarica(m, d, A, z):
    """Twelve charging posts, white with a red inner loop, and their two cabinets."""
    a, b = np.array([4604.2, -1782.6]), np.array([4600.2, -1813.6])
    t = (b - a) / np.hypot(*(b - a))
    n = np.array([-t[1], t[0]])
    for i in range(12):
        p = a + (b - a) * i / 11
        g = z(*p)
        for w in (-0.24, 0.24):
            q = p + t * w
            m.box(METAL, q[0] - 0.075, q[0] + 0.075, q[1] - 0.075, q[1] + 0.075, g - 0.2, g + 1.75, (240, 240, 238), skip=("-z",))
        m.box(METAL, p[0] - 0.1, p[0] + 0.1, p[1] - 0.32, p[1] + 0.32, g + 1.75, g + 1.95, (240, 240, 238))
        d.box(METAL, p[0] - 0.05, p[0] + 0.05, p[1] - 0.17, p[1] + 0.17, g + 0.25, g + 1.72, (176, 20, 34))
        k.tube(d, [m.F.W(*(p + n * 0.1), g + 1.2), m.F.W(*(p + n * 0.3 + t * 0.1), g + 0.5), m.F.W(*(p + n * 0.12 + t * 0.2), g + 1.0)], 0.02, (24, 24, 26), 5)
    for x in (4603.4, 4602.9):
        y = -1816.6 if x > 4603 else -1819.4
        g = z(x, y)
        m.box(METAL, x - 0.6, x + 0.6, y - 0.9, y + 0.9, g - 0.2, g + 2.3, (236, 238, 238), skip=("-z",))


BUILDINGS = [
    ("Sport", c.impronta(SPORT, SPORT_E, SPORT_O, vecchi=[(4614, -1771, 4621, -1755)]), 293.0, 312.0, sport),
    ("Torre", c.impronta(TORRE_B), 293.0, 325.0, torre),
    ("Divani", c.impronta(DIVANI, grow=1.4), 292.5, 310.0, divani),
    ("Pensilina", c.impronta(PENSILINA, [(4617.3, -1783.2), (4612.7, -1818.6), (4624.5, -1820.1), (4625.6, -1811.5)]), 293.5, 306.0, pensilina),
    ("Capannoni", c.impronta(CAP_A, CAP_T, CAP_C, vecchi=[(4655, -1826, 4673.4, -1799)]), 291.5, 310.0, capannoni),
    ("CapannoneNord", c.impronta(CAP_D, [(4660.9, -1775.6), (4664.3, -1801.2), (4668.4, -1804.5), (4678.3, -1775.1), (4677.0, -1722.8), (4675.2, -1722.8)]), 292.0, 312.0, lambda m, d, A, z: None),
    ("Ricarica", [(4604.6, -1782.0), (4605.2, -1782.2), (4601.0, -1814.0), (4600.4, -1814.0)], 294.0, 299.0, ricarica),
]


# ------------------------------------------------------------------ pictures
def textures():
    rng = np.random.default_rng(1732)

    def fill(A, rng):
        A.put("decath", c.scritta("DECATHLAN", 760, 116, (0, 118, 186), WHITE, 92, INTER_BL))
        for i in range(2):
            im = Image.new("RGBA", (190, 160), (24, 26, 30, 255))
            im.paste(k.finestra(182, 152, rng, frame=(30, 33, 38), leaves=2, base=(30, 40, 54), sky=54, trans=0.7 if i else 0.0), (4, 4))
            A.put("nero" + ("2" if i else ""), im)
        A.put("st_uffici", c.scritta("CENTRO UFFICI", 480, 180, WHITE, (30, 40, 60), 60, INTER_B).rotate(90, expand=True))
        im = Image.new("RGBA", (900, 176), (66, 44, 38, 255))
        q = ImageDraw.Draw(im)
        q.rectangle([10, 8, 170, 168], fill=(206, 24, 34))
        q.polygon([(66, 130), (92, 44), (126, 36), (112, 78), (92, 138)], fill=WHITE)
        q.text((520, 88), "poltronasofà", font=k.font(INTER_B, 104), fill=WHITE, anchor="mm")
        A.put("poltrona", im)
        for n, w in (("b_poltrona", 112), ("t_poltrona", 100)):
            im = c.scritta("poltronasofà", 430, w, (44, 30, 30), WHITE, 58, INTER_B)
            ImageDraw.Draw(im).rectangle([430 - 34, 0, 430, w], fill=(206, 24, 34))
            A.put(n, im.rotate(90, expand=True))
        for i, col in enumerate(((180, 60, 50), (70, 110, 130))):
            im = k.vetrina(230, 170, rng, frame=(50, 40, 38), panes=2)
            q = ImageDraw.Draw(im)
            q.rounded_rectangle([40, 96, 190, 134], 10, fill=col), q.rounded_rectangle([30, 108, 54, 146], 8, fill=col), q.rounded_rectangle([176, 108, 200, 146], 8, fill=col)
            A.put(f"divano{i}", im)
        im = k.finestra(120, 200, rng, frame=(60, 74, 96), leaves=2, base=(34, 40, 50), sky=30)
        q = ImageDraw.Draw(im)
        for x in range(10, 120, 14):
            q.line([(x, 0), (x, 200)], fill=(54, 66, 88), width=4)
        for y in (30, 100, 170):
            q.line([(0, y), (120, y)], fill=(54, 66, 88), width=4)
        A.put("f_sbarre", im)
        im = Image.new("RGBA", (200, 170), (92, 104, 116, 255))
        q = ImageDraw.Draw(im)
        for x in range(0, 200, 16):
            q.line([(x, 0), (x, 170)], fill=(70, 80, 92), width=3)
        q.line([(100, 0), (100, 170)], fill=(40, 46, 54), width=5)
        A.put("portone", im)
        A.put("impresa", c.scritta("IMPRESA\nCOSTRUZIONI\nGRANCIA", 330, 172, (240, 238, 230), (40, 40, 40), 46, INTER_B))
    A = c.atlante(rng, c.negozi, fill)
    return c.files_of(A, rng), A
