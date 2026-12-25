"""The casino of Mendrisio by hand (mendrisio.py, part of the FoxTown): the west wing in cream stucco dressed as a Roman
palace, with the Corinthian portico, the pediment, the horses on top and the two corner bays. From street photos of
2019-2025 (docs/mendrisio_foto.md). The company name is a parody.

The front looks to the motorway: on its Side s runs from the north-east corner (u 4.6) to the west one (u -35).
"""
import math

import cadenazzo_kit as k
import numpy as np
import shapely
import stazioni_kit as sk
from cadenazzo_kit import METAL, PLASTER, Side, bx, flat, font, letters3d, pl, sides
from case_kit import SERIF
from PIL import Image, ImageDraw
from shapely.geometry import Polygon, box
from stazioni_kit import STONE_M, WHITE

CREMA, CREMA_L, CREMA_D = (226, 205, 168), (227, 213, 184), (204, 180, 140)
PORTICO = box(-23.6, 116.0, -6.8, 123.6)
G, TOP = 310.2, 326.3                        # the ground before the front, the top of the cornice
MID, HW, OUT = 19.8, 7.4, 4.4                # the portico on the front: its axis, half its width, how far it stands out
GROUND = [None]


def colonna(m, s, x, z0, z1, o, r=0.42, col=CREMA_L, n=14):
    """A Corinthian column: plinth, base, shaft, the capital's two rows of leaves and its slab."""
    W, c = m.F.W, pl(col)
    P = lambda z: W(*s.P(x, z, o))
    s.box(m, x - r * 1.5, x + r * 1.5, z0, z0 + r * 0.5, c, o + r * 1.5, o - r * 1.5)
    m.tube(PLASTER, [P(z0 + r * 0.5), P(z0 + r * 0.85)], r * 1.28, c, n)
    m.tube(PLASTER, [P(z0 + r * 0.85), P(z0 + r * 1.1)], r * 1.1, c, n)
    h = r * 2.5
    prof = [(z0 + r * 1.1, r), (z1 - h, r * 0.86), (z1 - h, r * 1.02), (z1 - h + r * 0.2, r * 0.9), (z1 - h * 0.62, r * 1.18), (z1 - h * 0.6, r * 0.95),
            (z1 - h * 0.3, r * 1.34), (z1 - h * 0.28, r * 1.05), (z1 - r * 0.35, r * 1.45)]
    base = s.uv(x, o)
    for (za, ra), (zb, rb) in zip(prof[:-1], prof[1:]):
        for i in range(n):
            a, b = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
            q = [(base[0] + rr * math.cos(t), base[1] + rr * math.sin(t), z) for rr, z, t in ((ra, za, a), (ra, za, b), (rb, zb, b), (rb, zb, a))]
            t = (a + b) / 2
            dz, dr = zb - za, rb - ra
            m.face(PLASTER, *q, (math.cos(t) * max(dz, 0.02), math.sin(t) * max(dz, 0.02), -dr), c)
    s.box(m, x - r * 1.42, x + r * 1.42, z1 - r * 0.36, z1, c, o + r * 1.42, o - r * 1.42)


def lesena(m, s, x, z0, z1, w=0.55, o=0.3):
    """A half column on the wall with its base and capital."""
    c = pl(CREMA_L)
    P = lambda z: m.F.W(*s.P(x, z, 0.12))
    m.tube(PLASTER, [P(z0 + 0.3), P(z1 - 0.5)], w / 2, c, 10)
    for a, b, e in ((z0, z0 + 0.3, 0.1), (z1 - 0.5, z1 - 0.3, 0.05), (z1 - 0.3, z1 - 0.12, 0.12), (z1 - 0.12, z1, 0.18)):
        s.box(m, x - w / 2 - e, x + w / 2 + e, a, b, c, o + e)


def trabeazione(m, s, a, b, z0, z1, o, dent=True):
    """An entablature from a to b standing out by o, with dentils under its slab."""
    c = pl(CREMA_L)
    h = z1 - z0
    s.box(m, a, b, z0, z0 + h * 0.62, c, o)
    s.box(m, a - 0.1, b + 0.1, z0 + h * 0.62, z0 + h * 0.76, c, o + 0.14)
    s.box(m, a - 0.32, b + 0.32, z0 + h * 0.76, z1, c, o + 0.42)
    if dent:
        n = max(1, int((b - a) / 0.42))
        for i in range(n):
            x = a + (i + 0.5) * (b - a) / n
            s.box(m, x - 0.1, x + 0.1, z0 + h * 0.62, z0 + h * 0.76, c, o + 0.3)


def frontone(m, s, a, b, z, h, o, back=0.0):
    """A pediment over [a, b]: the field, the raking cornices, its roof back to `back`."""
    c, x = pl(CREMA_L), (a + b) / 2
    T = Polygon([(a, z), (b, z), (x, z + h)])
    s.panel(m, PLASTER, T, pl(CREMA), o - 0.12)
    f = 0.32
    rim = T.difference(shapely.affinity.scale(T, 1 - 2.2 * f / h * 0.5, 1 - 1.1 * f / h, origin=(x, z)))
    rim = rim.difference(box(a, z - 1, b, z + 0.004))
    s.plate(m, rim, c, o - 0.12, o + 0.42)
    for p, q in (((a - 0.3, z), (x, z + h + 0.14)), ((x, z + h + 0.14), (b + 0.3, z))):
        dx, dz = q[0] - p[0], q[1] - p[1]
        L = math.hypot(dx, dz)
        F = [s.P(*p, o + 0.46), s.P(*q, o + 0.46), s.P(*q, back), s.P(*p, back)]
        n = (-dz / L * s.d[0], -dz / L * s.d[1], dx / L)
        m.face(METAL, *F, n, (206, 200, 176))
        m.face(PLASTER, *[(r[0], r[1], r[2] - 0.12) for r in F], (-n[0], -n[1], -n[2]), c)
        m.face(PLASTER, s.P(p[0], p[1] - 0.14, o + 0.46), s.P(q[0], q[1] - 0.14, o + 0.46), F[1], F[0], (*s.n, 0), c)


def nicchia(d, s, x, z, w, h):
    """A round-headed niche in relief."""
    s.panel(d, PLASTER, sk.arch(x, z, w, h), pl(CREMA_D), 0.015)
    s.plate(d, sk.head_ring(x, z, w, h, 0.2, 10), pl(CREMA_L), 0.0, 0.1)
    for q in (-1, 1):
        s.box(d, x + q * (w / 2 + 0.1) - 0.1, x + q * (w / 2 + 0.1) + 0.1, z, z + h - w / 2, pl(CREMA_L), 0.1)
    s.box(d, x - w / 2 - 0.3, x + w / 2 + 0.3, z - 0.16, z, pl(CREMA_L), 0.18)


def statua(d, s, x, z, h=2.0, o=0.45, col=(232, 230, 222)):
    """A standing marble figure in its gown."""
    W = d.F.W
    b = s.uv(x, o)
    P = lambda a, zz: W(*(b + a * s.d), z + zz * h)
    s.box(d, x - 0.28, x + 0.28, z - 0.3, z, pl(col), o + 0.28, o - 0.28)
    for pts, r in (([(0, 0), (0, 0.3)], 0.2), ([(0, 0.3), (0.02, 0.62)], 0.165), ([(0.02, 0.6), (0.02, 0.8)], 0.185), ([(0.02, 0.8), (0.02, 0.87)], 0.06),
                   ([(-0.2, 0.78), (-0.27, 0.52)], 0.055), ([(0.22, 0.78), (0.34, 0.62)], 0.055), ([(0.34, 0.62), (0.22, 0.52)], 0.05)):
        d.tube(PLASTER, [P(*p) for p in pts], r * h / 2, pl(col), 8)
    d.blob(PLASTER, P(0.02, 0.93), (0.11 * h / 2, 0.11 * h / 2, 0.15 * h / 2), pl(col), Liscio, k=6)


class Liscio:
    """A generator without noise: Mesh.blob then makes a plain ball."""
    standard_normal = staticmethod(lambda size: np.zeros(size))
    random = staticmethod(lambda: 0.5)


def cavallo(d, F0, x, y, z, fwd, h=2.4, up=0.35, phase=0, col=(238, 237, 230)):
    """A prancing horse at the frame point (x, y): fwd its direction in the frame."""
    W, c = d.F.W, pl(col)
    f = np.asarray(fwd, float) / np.hypot(*fwd)
    r = np.array([f[1], -f[0]])
    e = h / 2.4

    def P(a, b, zz):
        q = np.array([x, y]) + (a * f + b * r) * e
        return W(q[0], q[1], z + zz * e)
    t = lambda pts, rad, n=8: d.tube(PLASTER, [P(*p) for p in pts], rad * 1.2 * e, c, n)
    ch = 1.35 + up                                               # the chest rises
    t([(-0.75, 0, 1.2), (0.0, 0, 1.25 + up * 0.4), (0.62, 0, ch)], 0.31, 10)
    d.blob(PLASTER, P(-0.78, 0, 1.2), (0.45 * e, 0.45 * e, 0.52 * e), c, Liscio, k=6)
    d.blob(PLASTER, P(0.62, 0, ch), (0.42 * e, 0.42 * e, 0.52 * e), c, Liscio, k=6)
    t([(0.7, 0, ch + 0.1), (1.0, 0, ch + 0.55), (1.12, 0, ch + 0.86)], 0.185)
    t([(1.08, 0, ch + 0.9), (1.42, 0, ch + 0.62)], 0.125)
    t([(1.4, 0, ch + 0.64), (1.56, 0, ch + 0.5)], 0.09, 6)
    t([(0.62, 0, ch + 0.45), (0.95, 0, ch + 0.95)], 0.07, 5)       # the mane
    for b in (0.07, -0.07):
        t([(1.06, b, ch + 0.95), (1.05, b, ch + 1.13)], 0.035, 4)
    t([(-1.05, 0, 1.35), (-1.35, 0, 1.2), (-1.42, 0, 0.7)], 0.08, 6)
    for b, k_ in ((0.17, phase), (-0.17, 1 - phase)):
        t([(0.62, b, ch - 0.2), (1.1, b, ch - 0.35 - 0.2 * k_), (1.02 + 0.1 * k_, b, ch - 0.85 - 0.15 * k_)], 0.075, 6)
        t([(-0.8, b, 1.05), (-0.98 + 0.25 * k_, b, 0.55), (-0.86 + 0.3 * k_, b, 0.0)], 0.09, 6)


def campata(m, d, A, s, x0, x1):
    """The field between the portico and a corner bay: half-round window, framed panel, blind arch, cellar window."""
    x = (x0 + x1) / 2
    r = 2.3
    s.plate(d, sk.head_ring(x, 321.9 - 0.02, 2 * r, r + 0.02, 0.42, 14), pl(CREMA_L), 0.0, 0.12)
    s.box(d, x - r - 0.5, x + r + 0.5, 321.68, 321.9, pl(CREMA_L), 0.2)
    s.box(d, x - 1.5, x + 1.5, 320.75, 321.1, pl(CREMA_L), 0.42)
    s.box(d, x - 1.3, x + 1.3, 320.5, 320.75, pl(CREMA_L), 0.24)
    s.plate(d, box(x - 1.2, 317.5, x + 1.2, 320.3).difference(box(x - 0.98, 317.72, x + 0.98, 320.08)), pl(CREMA_L), 0.0, 0.11)
    nicchia(d, s, x, 313.1, 1.9, 2.7)
    s.plate(d, sk.head_ring(x, G + 0.1, 3.4, 1.7, 0.34, 12), pl(CREMA_L), 0.0, 0.12)


def fori(x0, x1):
    x = (x0 + x1) / 2
    return [(sk.arch(x, 321.9, 4.6, 2.3), "cas_lunetta"), (sk.arch(x, G + 0.1, 3.4, 1.7), "cas_lunetta")]


def angolo(m, d, A, s, a, b):
    """A corner bay: three orders of half columns, statue niche below, pediment over the cornice."""
    c = pl(CREMA_L)
    s.box(m, a, b, G - 4, 311.4, pl(CREMA_D), 0.5)
    for z0, z1, n in ((311.4, 316.2, 2), (317.0, 320.9, 2), (321.6, 324.9, 4)):
        for i in range(n):
            x = a + 0.4 + (b - a - 0.8) * i / (n - 1)
            lesena(m, s, x, z0, z1, 0.5 if n == 2 else 0.4)
    trabeazione(m, s, a, b, 316.2, 317.0, 0.34, False)
    trabeazione(m, s, a, b, 320.9, 321.6, 0.34, False)
    x = (a + b) / 2
    nicchia(d, s, x, 312.0, 1.3, 3.0)
    statua(d, s, x, 312.1, 2.0, 0.32)
    s.plate(d, box(x - 0.8, 317.7, x + 0.8, 320.3).difference(box(x - 0.62, 317.88, x + 0.62, 320.12)), c, 0.0, 0.1)
    s.box(m, a - 0.05, b + 0.05, 326.2, 327.0, pl(CREMA), 0.36, -3.4)
    frontone(m, s, a - 0.05, b + 0.05, 327.0, 1.35, 0.36, -3.4)
    Side(s.b, s.a).panel(m, PLASTER, Polygon([(s.L - b, 326.2), (s.L - a, 326.2), (s.L - a, 327.0), (s.L - x, 328.3), (s.L - b, 327.0)]), pl(CREMA), 3.4)


def portico(m, d, A, s):
    """The porch: low columns, the balcony with crossed rails, six tall columns, the entablature with the name, the pediment."""
    a, b, c = MID - HW, MID + HW, pl(CREMA_L)
    zg = min(GROUND[0](*s.uv(MID, 5.5)), G + 0.4)
    for i in range(4):                                       # the low order
        colonna(m, s, a + 0.75 + (2 * HW - 1.5) * i / 3, zg - 0.4, 315.1, OUT - 0.75, 0.42)
    s.box(m, a, b, 315.1, 315.75, c, OUT, 0.0)
    s.box(m, a - 0.25, b + 0.25, 315.75, 316.05, c, OUT + 0.3, 0.0)
    # its rail: crosses between posts
    z0, z1 = 316.05, 317.0
    edge = [tuple(s.uv(a, 0.1)), tuple(s.uv(a, OUT)), tuple(s.uv(b, OUT)), tuple(s.uv(b, 0.1))]
    for p, q in zip(edge[:-1], edge[1:]):
        r = Side(p, q) if (Side(p, q).n @ s.n > 0.5 or True) else None
        n = max(2, int(round(r.L / 1.5)))
        bx(m, r, 0, r.L, z1 - 0.12, z1, c, 0.06, -0.06, PLASTER)
        bx(m, r, 0, r.L, z0, z0 + 0.1, c, 0.06, -0.06, PLASTER)
        for i in range(n + 1):
            bx(d, r, i * r.L / n - 0.05, i * r.L / n + 0.05, z0, z1, c, 0.05, -0.05, PLASTER)
            if i < n:
                e0, e1 = r.uv(i * r.L / n), r.uv((i + 1) * r.L / n)
                for x, y in ((z0 + 0.1, z1 - 0.12), (z1 - 0.12, z0 + 0.1)):
                    d.tube(PLASTER, [d.F.W(*e0, x), d.F.W(*e1, y)], 0.035, c, 4)
    for i in range(6):                                       # the tall order
        colonna(m, s, a + 0.7 + (2 * HW - 1.4) * i / 5, 316.05, 324.4, OUT - 0.72, 0.46)
    for x in (a + 0.5, b - 0.5):
        lesena(m, s, x, 316.05, 324.4, 0.7, 0.36)
    # the entablature round the porch, its ceiling
    trabeazione(m, s, a, b, 324.4, 326.2, OUT)
    for x in (a, b):
        q = Side(s.uv(x, 0.0), s.uv(x, OUT)) if x == a else Side(s.uv(x, OUT), s.uv(x, 0.0))
        q.plate(m, box(0, 324.4, q.L, 325.52), c, -0.05, 0.0)
        q.plate(m, box(0, 325.75, q.L + 0.3, 326.2), c, 0.0, 0.32)
    m.poly_flat(PLASTER, k.ccw([tuple(s.uv(x, o)) for x, o in ((a, 0), (b, 0), (b, OUT), (a, OUT))]), 324.4, False, pl(CREMA))
    frontone(m, s, a - 0.3, b + 0.3, 326.2, 2.9, OUT, -6.0)
    s.panel(m, PLASTER, box(a - 0.3, 325.9, b + 0.3, 326.21), pl(CREMA), 0.02)
    r = Side(s.b, s.a)
    r.panel(m, PLASTER, Polygon([(s.L - b - 0.3, 326.0), (s.L - a + 0.3, 326.0), (s.L - MID, 329.2)]), pl(CREMA), 6.0)
    s.fill(d, A, "cas_timpano", box(MID - 3.4, 326.5, MID + 3.4, 328.5), OUT - 0.1, "mp_kit_cut")
    letters3d(d, A, s, MID, 324.42, 11.6, 1.2, "cas_nome", OUT + 0.06)
    # the porch below: the dark glass, the long canopy, the name on it
    for x in (a + 2.6, b - 2.6):
        s.box(m, x - 0.35, x + 0.35, G - 4, 315.1, pl(CREMA), 0.35)
    P = [tuple(s.uv(MID + 6.6 * math.sin(t), 3.0 + 4.6 * math.cos(t))) for t in np.linspace(-math.pi / 2, math.pi / 2, 15)]
    P = k.ccw(P)
    m.ring(METAL, P, 312.95, 313.3, (74, 82, 80))
    m.poly_flat(METAL, P, 313.3, True, (92, 100, 98))
    m.poly_flat(METAL, P, 312.95, False, (150, 154, 150))
    q = Side(s.uv(MID - 3.6, 6.5), s.uv(MID + 3.6, 6.5))
    letters3d(d, A, q, q.L / 2, 313.3, 6.2, 1.45, "cas_casino", 0.0)
    for x in (-3.4, 3.4):
        d.tube(METAL, [d.F.W(*s.P(MID + x, 313.2, 5.6)), d.F.W(*s.P(MID + x, 315.3, OUT))], 0.03, (60, 64, 64), 5)
    # the team of horses on the gable
    f = s.n
    for i, x in enumerate((-2.5, -0.85, 0.85, 2.5)):
        p = s.uv(MID + x, OUT - 1.6 + 0.35 * (1.5 - abs(x) / 1.3))
        z = 326.2 + 2.9 * (1 - (abs(x) + 0.35) / (HW + 0.6)) + 0.1
        cavallo(d, None, p[0], p[1], z, f + 0.16 * x * s.d, 3.0, 0.45, i % 2)
    p = s.uv(MID, OUT - 3.6)
    d.box(PLASTER, p[0] - 0.6, p[0] + 0.6, p[1] - 0.6, p[1] + 0.6, 328.6, 330.0, pl((236, 234, 226)))
    statua(d, s, MID, 330.0, 2.0, OUT - 3.6)


def casino(m, d, A):
    from mendrisio_foxtown import GRAVEL, OVEST, PEACH, cornicione, giunti
    z0 = 303.5
    S = sides(OVEST)
    n = next(i for i, s in enumerate(S) if s.n[1] > 0.9 and s.L > 30)
    w = next(i for i, s in enumerate(S) if s.n[0] < -0.9 and s.L > 50)
    P = k.ccw(OVEST)
    salmon = [i for i in range(len(S)) if i not in (n, w)]
    for i, s in enumerate(S):
        cream = i in (n, w) or (s.n[1] < -0.9 and s.L < 6)
        op = []
        if i == n:
            op = fori(3.8, 12.2) + fori(27.4, 35.8)
            op += [(sk.arch(MID, 316.3, 6.4, 7.3, n=20), "cas_arco"), (box(MID - 4.6, G - 0.4, MID + 4.6, 315.0), "cas_ingresso")]
            op += [(sk.arch(x, z, 1.1, h), None) for x in (MID - 5.2, MID + 5.2) for z, h in ((317.0, 2.1), (320.4, 2.6))]
            op = [(g, c) for g, c in op if c]
        s.wall(m, d, A, [(z0, TOP - 0.05, CREMA if cream else PEACH)], op, reveal=0.35)
        if i == n:
            for x in (MID - 5.2, MID + 5.2):
                for z, h in ((317.0, 2.1), (320.4, 2.6)):
                    nicchia(d, s, x, z, 1.1, h)
            s.plate(d, sk.head_ring(MID, 316.3, 6.4, 7.3, 0.45, 20, 1.5), pl(CREMA_L), 0.0, 0.14)
            for x0, x1 in ((3.8, 12.2), (27.4, 35.8)):
                campata(m, d, A, s, x0, x1)
                for z in (321.1, 316.8, 312.5):
                    if z > 313:
                        s.box(d, x0 - 0.3, x1 + 0.3, z, z + 0.25, pl(CREMA_L), 0.16)
            angolo(m, d, A, s, 0.0, 3.5)
            angolo(m, d, A, s, 36.1, s.L)
            portico(m, d, A, s)
        elif i == w:
            for z in (316.8, 321.1):
                s.box(d, 3.6, s.L, z, z + 0.25, pl(CREMA_L), 0.14)
            angolo(m, d, A, s, 0.0, 3.5)
            for x, z, ww, h, cell in ((8.6, 322.0, 5.4, 1.6, "l_dewar"), (8.6, 318.0, 6.0, 2.6, "cas_muro"), (23.0, 321.9, 6.0, 1.4, "l_burbero"),
                                      (34.0, 321.9, 4.4, 1.5, "l_guchi"), (46.0, 321.9, 6.0, 1.5, "l_versage")):
                letters3d(d, A, s, x, z, ww, h, cell, 0.14)
            for x in np.arange(9.5, s.L, 6.6):                 # the joints of the stucco
                s.box(d, x - 0.02, x + 0.02, 312.0, 324.8, pl(CREMA_D), 0.012)
        elif not cream and s.L > 6:
            giunti(d, s, 312.0, 324.8)
    # the cornice: dentils on the cream part, the salmon one elsewhere
    prof = [(0, 324.9), (0.12, 324.95), (0.12, 325.35), (0.2, 325.4), (0.2, 325.62), (0.6, 325.75), (0.66, 326.22), (0, TOP)]
    sk.moulding(m, P, prof, pl(CREMA_L), skip=salmon)
    sk.modillions(m, P, 325.4, 325.64, 0.2, 0.42, pl(CREMA_L), 0.55, 0.22, skip=salmon)
    cornicione(m, P, TOP, skip=(n, w))
    flat(m, OVEST, 325.75, TOP - 325.75, CREMA, GRAVEL)
    # pots by the entrance
    f = S[n]
    for x in (MID - 8.6, MID + 8.6):
        for o in (1.6, 3.4):
            p = f.uv(x, o)
            z = GROUND[0](*p)
            m.tube(STONE_M, [m.F.W(*p, z), m.F.W(*p, z + 0.7)], 0.42, (222, 220, 212), 12)


# ------------------------------------------------------------------ pictures
def griglia_vetro(w, h, n, rows, base=(38, 36, 34)):
    """Dark glass behind crossed bars."""
    im = Image.new("RGBA", (w, h), base + (255,))
    d = ImageDraw.Draw(im)
    for y in range(h):
        c = tuple(int(q + 26 * (1 - y / h)) for q in base)
        d.line([(0, y), (w, y)], fill=c)
    bar = (92, 82, 66)
    for i in range(n):
        for j in range(rows):
            x0, x1, y0, y1 = w * i / n, w * (i + 1) / n, h * j / rows, h * (j + 1) / rows
            d.line([(x0, y0), (x1, y1)], fill=bar, width=3)
            d.line([(x0, y1), (x1, y0)], fill=bar, width=3)
            d.ellipse([(x0 + x1) / 2 - 6, (y0 + y1) / 2 - 6, (x0 + x1) / 2 + 6, (y0 + y1) / 2 + 6], fill=(150, 130, 90))
    for i in range(n + 1):
        d.line([(w * i / n, 0), (w * i / n, h)], fill=bar, width=5)
    for j in range(rows + 1):
        d.line([(0, h * j / rows), (w, h * j / rows)], fill=bar, width=5)
    return im


def pictures(A, rng):
    from mendrisio_foxtown import lettere as let
    lettere = lambda t, w, h, c, z, sp=0: let(t, w, h, c, z, SERIF, sp)
    A.put("cas_arco", griglia_vetro(560, 640, 5, 6))
    im = griglia_vetro(560, 280, 6, 3)
    q = ImageDraw.Draw(im)
    for x in (187, 373):                                     # the two posts of the half-round window
        q.rectangle([x - 22, 0, x + 22, 280], fill=CREMA_L + (255,))
    A.put("cas_lunetta", im)
    im = griglia_vetro(900, 470, 10, 5, (34, 34, 34))
    q = ImageDraw.Draw(im)
    q.rectangle([330, 200, 570, 470], fill=(70, 78, 80), outline=(190, 186, 170), width=6)
    q.line([(450, 200), (450, 470)], fill=(190, 186, 170), width=6)
    A.put("cas_ingresso", im)
    blk = (34, 34, 36)
    A.put("cas_nome", lettere("CASINÒ AMMIRALIO", 1500, 155, blk, 122, 10))
    A.put("cas_casino", lettere("CASINÒ", 640, 150, blk, 142, 8))
    A.put("cas_muro", lettere("Casinò\nAMMIRALIO", 700, 300, blk, 122))
    A.put("l_dewar", lettere("DIVAR", 520, 154, blk, 142, 8))
    im = Image.new("RGBA", (500, 226), (16, 17, 19, 255))
    q = ImageDraw.Draw(im)
    q.text((250, 66), "Casinò", font=font(SERIF, 66), fill=WHITE, anchor="mm")
    q.text((250, 136), "AMMIRALIO", font=font(SERIF, 76), fill=WHITE, anchor="mm")
    q.text((250, 196), "MENDRISIO", font=font(SERIF, 28), fill=(214, 206, 180), anchor="mm")
    A.put("cubo", im)
    im = Image.new("RGBA", (900, 264), (0, 0, 0, 0))         # the relief of the pediment: a head in a sun and scrolls
    q = ImageDraw.Draw(im)
    lo, hi = (206, 184, 128, 255), (252, 242, 204, 255)
    for off, c in ((4, lo), (0, hi)):
        q.ellipse([400 + off, 70 + off, 500 + off, 180 + off], outline=c, width=12)
        q.ellipse([426 + off, 92 + off, 474 + off, 158 + off], fill=c)
        for t in range(12):
            a = 2 * math.pi * t / 12
            q.line([(450 + off + 58 * math.cos(a), 125 + off + 62 * math.sin(a)), (450 + off + 84 * math.cos(a), 125 + off + 86 * math.sin(a))], fill=c, width=9)
        for sg in (1, -1):
            for i, r in enumerate((58, 46, 34, 24)):
                x, y = 450 + sg * (150 + 86 * i) + off, 150 + 22 * i + off
                q.arc([x - r, y - r, x + r, y + r], 0, 300, fill=c, width=10)
                q.ellipse([x - 9, y - 9, x + 9, y + 9], fill=c)
    A.put("cas_timpano", im)
