"""Cadenazzo by hand, west part: the road from the station junction to the blocks before the Centro roundabout
(cadenazzo.py). Read off street photos (Mapillary, 2021-2026): colours, storeys, openings, what stands before the houses.
Every company name is a parody."""
import math

import cadenazzo_kit as k
import case_kit as ck
import numpy as np
import stazioni_kit as sk
from cadenazzo_kit import (
    CUT,
    INTER_B,
    METAL,
    PLASTER,
    Side,
    balcony,
    bx,
    ccw,
    chimney,
    facing,
    finestra,
    flat,
    flat_sign,
    font,
    house,
    letters3d,
    pl,
    rect,
    row,
    sides,
    testo,
    tile_roof,
    vetrina,
)
from case_kit import INTER_BL
from stazioni_kit import ATLAS, STONE_M, WHITE
from PIL import Image, ImageDraw
from shapely.geometry import Polygon, box

ORANGE, RED = (240, 122, 24), (206, 30, 36)
COUNT = {}


def edificio(name, P, zlo, zhi, draw, prop=2.5):
    """The class case_kit.run_step wants: outline P (cut away between zlo and zhi), draw(m, d, A, z)."""
    class E:
        F = k.FRAME
        ZLO, ZHI = zlo, zhi

        def outline(self):
            return Polygon(P).buffer(0.9, join_style="mitre")

        def prop_outline(self):
            return Polygon(P).buffer(prop, join_style="mitre")

        def build(self, A, g):
            draw(self.m, self.d, A, GROUND[0])
    E.__name__ = name
    return E


GROUND = [None]                    # cadenazzo.py puts the height function here


# ------------------------------------------------------------------ the R&B house with the giant whisk
def erre_bi(m, d, A, z):
    g = 205.45
    W, E = (244.4, 268.7, 21.4, 34.8), (268.7, 295.9, 14.0, 34.2)
    # the low cream house, its gable to the west
    P = sk.box_outline(W[0], W[1], W[2], W[3])
    cream, ze, zr = (238, 230, 206), g + 3.7, g + 7.0
    iw, inn = facing(P, "W"), facing(P, "N")
    L = sides(P)[inn].L
    op = {iw: row(13.4, 2, g + 1.0, 1.7, 1.5, "tapp", 2.0, 11.4),
          inn: [(rect(2.6, g + 0.1, 3.6, 2.7), "vet_rossa"), (rect(7.2, g + 0.1, 3.6, 2.7), "vet_rossa"), (rect(11.0, g + 0.05, 1.5, 2.6), "porta_vetro"),
                *row(L, 3, g + 1.0, 1.6, 1.4, "win_t", 13.4, L - 0.5)]}
    S = house(m, d, A, P, g - 2.5, ze, cream, op, plinth=(g + 0.35, (120, 116, 110)))
    tile_roof(m, d, P, ze, zr, (112, 100, 92), over=0.6, gable=cream, trim=(236, 232, 222))
    letters3d(d, A, S[iw], S[iw].L / 2, ze + 0.75, 2.5, 1.35, "eb_logo", 0.05)
    flat_sign(m, d, A, S[iw], S[iw].L / 2, ze - 0.95, 5.6, 0.72, "eb_verde")
    flat_sign(m, d, A, S[inn], 4.9, g + 2.95, 8.4, 0.55, "eb_banda")
    # the tall one: three storeys under a dark roof
    P = sk.box_outline(E[0], E[1], E[2], E[3])
    grey, ze = (224, 225, 222), g + 9.6
    inn, ie, iw = facing(P, "N"), facing(P, "E"), facing(P, "W")
    L = sides(P)[inn].L
    small = lambda n, zz, a=None, b=None: row(L, n, zz, 1.0, 1.25, ["win_d", "win_d", "win_db"], a, b)
    op = {inn: [*[(rect(x, g + 0.1, 3.0, 2.7), "vet_scura") for x in (2.4, 6.0, 9.6, 17.6, 21.2, 24.8)], (rect(13.6, g + 0.05, 2.0, 2.75), "porta_vetro"),
                *small(8, g + 4.1), *small(8, g + 7.0)],
          ie: [*row(20, 5, g + 4.1, 1.0, 1.25, "win_d"), *row(20, 5, g + 7.0, 1.0, 1.25, "win_db")]}
    S = house(m, d, A, P, g - 2.5, ze, grey, op, auto=lambda s, i: [*row(s.L, 5, g + 7.0, 1.0, 1.25, "win_d")], plinth=(g + 0.55, (74, 76, 80)))
    for x in np.linspace(L / 16, L - L / 16, 8):
        for zz in (g + 4.1, g + 7.0):
            S[inn].box(d, x - 0.6, x + 0.6, zz - 0.07, zz, pl((170, 170, 166)), 0.09)
    balcony(m, d, A, S[inn], 11.9, 15.4, g + 3.75, 1.1, 1.0, panel=(62, 64, 68), rail=True)
    flat_sign(m, d, A, S[inn], 4.6, g + 3.0, 6.8, 0.6, "eb_banda")
    flat_sign(m, d, A, S[inn], 21.2, g + 3.0, 6.8, 0.6, "eb_casa")
    S[inn].fill(d, A, "eb_logo", box(24.2, g + 6.4, 26.6, g + 7.7), 0.05, CUT)
    tile_roof(m, d, P, ze, g + 13.0, (84, 80, 78), over=1.1, kind="hip", trim=(74, 66, 60))
    chimney(m, 277.0, 22.0, g + 10.5, g + 13.6)
    chimney(m, 288.0, 27.0, g + 10.5, g + 13.2)
    # the show-room pavilion under its dark steel canopy, up to the footbridge
    P = sk.box_outline(296.2, 308.6, 20.5, 32.2)
    n = facing(P, "N")
    house(m, d, A, P, g - 2.0, g + 3.6, (96, 98, 102), {n: row(12.4, 4, g + 0.08, 2.95, 3.3, "vet_scura"), facing(P, "E"): row(11.7, 4, g + 0.08, 2.7, 3.3, "vet_scura")}, reveal=0.08)
    P = [(295.9, 19.8), (310.0, 19.8), (310.0, 35.0), (295.9, 35.0)]
    m.ring(METAL, ccw(P), g + 3.6, g + 4.05, (50, 53, 58))
    m.poly_flat(METAL, P, g + 4.05, True, (92, 94, 98))
    m.poly_flat(METAL, P, g + 3.6, False, (70, 73, 78))
    for u in (297.0, 301.2, 305.4, 309.6):
        m.box(METAL, u - 0.07, u + 0.07, 34.6, 34.74, z(u, 34.6) - 0.2, g + 3.6, (50, 53, 58), skip=("-z", "+z"))
    s = Side((310.0, 35.0), (295.9, 35.0))
    for x in (3.2, 10.6):
        s.fill(d, A, "eb_ovale", box(x - 1.35, g + 3.68, x + 1.35, g + 4.75), 0.06, CUT)
        Side(s.b, s.a).panel(d, METAL, _oval(s.L - x, g + 4.215, 1.3, 0.5), (206, 208, 208), -0.05)
    whisk(m, 241.6, 32.6, z(241.6, 32.6))
    k.pole(m, d, A, k.Way((241.0, 35.0), 90), z, [("clienti", 0.62, 0.8)], h=2.5)


def _oval(x, zc, a, b):
    t = np.linspace(0, 2 * math.pi, 25)[:-1]
    return Polygon([(x + a * math.cos(q), zc + b * math.sin(q)) for q in t])


def whisk(m, u, v, z, H=6.4):
    """The giant kitchen whisk that leans before the house: a handle and eight steel hoops."""
    W = m.F.W
    top, foot = np.array([u + 2.6, v + 0.4, z + H]), np.array([u, v, z])
    ax = (top - foot) / np.linalg.norm(top - foot)
    e1 = np.cross(ax, [0, 1.0, 0])
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(ax, e1)
    h = H * 0.36
    P = lambda a, r, t: foot + ax * a + r * (math.cos(t) * e1 + math.sin(t) * e2)
    steel = (206, 210, 214)
    LL = np.linalg.norm(top - foot)
    m.tube(METAL, [W(*(foot + ax * (LL - h))), W(*top)], 0.17, steel, 12)
    m.tube(METAL, [W(*(foot + ax * (LL - h - 0.25))), W(*(foot + ax * (LL - h + 0.1)))], 0.24, (120, 124, 128), 12)
    s = np.linspace(0, 1, 13)
    for i in range(8):
        t = 2 * math.pi * i / 8
        # from the handle out to the belly and down to the round foot
        r = 1.05 * np.sin(math.pi * np.clip(s * 1.04, 0, 1)) ** 0.75
        a = (LL - h) * (1 - s) + 0.05
        m.tube(METAL, [W(*P(a[j], r[j] if j < 12 else 0.0, t)) for j in range(13)], 0.032, steel, 5)


# ------------------------------------------------------------------ the bar on the bank
def bar_gazebo(m, d, A, z):
    P = [(299.0, 48.8), (312.6, 48.7), (312.6, 57.7), (299.0, 58.2)]
    g, zt = 206.9, 212.0
    i, ie, iw = facing(P, "S"), facing(P, "E"), facing(P, "W")
    fl = g + 0.75
    S = house(m, d, A, P, g - 3.2, zt, (236, 236, 230),
              {i: [*row(13.6, 5, fl + 0.55, 2.2, 1.9, ["bg_a", "bg_b", "bg_c", "bg_b", "bg_a"], 0.5, 13.1)],
               iw: [(rect(2.4, fl, 1.2, 2.3), "bg_porta"), *row(9, 2, fl + 0.55, 2.0, 1.9, "bg_b", 3.6, 8.8)],
               ie: [(rect(6.4, fl + 0.9, 1.6, 1.3), "bg_b")]},
              zones=[(g - 3.2, fl + 0.3, (238, 238, 234)), (fl + 0.3, zt, (238, 238, 232))], frame=((38, 92, 168), 0.09))
    S[ie].panel(m, PLASTER, box(0, g - 1, S[ie].L, zt).difference(rect(6.4, fl + 0.9, 1.6, 1.3)), pl((226, 88, 42)), 0.03)
    S[i].box(d, -0.06, 13.66, fl + 2.62, fl + 2.95, (38, 92, 168), 0.1, 0.0, METAL)
    flat_sign(m, d, A, S[i], 6.8, fl + 3.05, 6.4, 0.95, "bg_insegna", 0.14, (240, 196, 30))
    flat_sign(m, d, A, S[ie], 3.0, fl + 2.6, 3.4, 0.8, "bg_insegna", 0.1, (240, 196, 30))
    flat(m, P, zt, over=0.85, slab=0.32, edge=(66, 62, 60), roof=(88, 86, 84))
    # the terrace towards the road: slab, railing, tables under red parasols
    T = [(298.6, 45.6), (311.0, 45.6), (311.0, 48.7), (298.6, 48.7)]
    m.prism(STONE_M, T, g - 2.4, fl - 0.05, (176, 172, 164))
    sk.rail(m, d, [(298.7, 48.6), (298.7, 45.7), (310.9, 45.7), (310.9, 48.6)], fl - 0.05, 1.0, (40, 92, 166), post=1.5)
    for u in (301.0, 304.8, 308.6):
        sk.umbrella(m, u, 47.2, fl - 0.05, 1.3, (206, 44, 40))
        m.tube(METAL, [m.F.W(u, 47.2, fl + 0.62), m.F.W(u, 47.2, fl + 0.66)], 0.42, (236, 236, 232), 10)
        for a in (0.5, 2.6, 4.7):
            cu, cv = u + 0.75 * math.cos(a), 47.2 + 0.75 * math.sin(a)
            m.box(METAL, cu - 0.2, cu + 0.2, cv - 0.2, cv + 0.2, fl + 0.36, fl + 0.41, (90, 60, 44))
            m.box(METAL, cu - 0.17, cu + 0.17, cv - 0.17, cv + 0.17, fl - 0.05, fl + 0.36, (60, 60, 62), skip=("-z", "+z"))


# ------------------------------------------------------------------ the footbridge of the station
def passerella(m, d, A, z):
    """Grey box girders at u = 312 from the pavement in the south up to the platforms, lattice piers, zigzag stairs."""
    st, lt = (128, 134, 138), (206, 210, 212)
    u, w, zf = 312.3, 1.15, z(312, 41) + 5.75
    v0, v1 = 31.0, 49.0
    for q in (-1, 1):
        x = u + q * w
        m.box(METAL, x - 0.09, x + 0.09, v0, v1, zf - 0.62, zf + 0.14, st)
        # the light railing: rails and slim bars, a closed plate behind them
        for h in (0.55, 0.95, 1.3):
            m.box(METAL, x - 0.03, x + 0.03, v0, v1, zf + h - 0.03, zf + h + 0.03, lt)
        for v in np.arange(v0, v1 + 0.01, 1.5):
            m.box(METAL, x - 0.035, x + 0.035, v - 0.035, v + 0.035, zf, zf + 1.33, lt, skip=("-z",))
        for v in np.arange(v0 + 0.15, v1, 0.15):
            d.box(METAL, x - 0.01, x + 0.01, v - 0.01, v + 0.01, zf + 0.14, zf + 1.28, lt, skip=("-z", "+z"))
    m.box(METAL, u - w, u + w, v0, v1, zf - 0.06, zf + 0.03, (140, 142, 142))
    for v in np.arange(v0 + 1.5, v1, 3.0):
        m.box(METAL, u - w, u + w, v - 0.05, v + 0.05, zf - 0.4, zf - 0.06, st, skip=("+z",))
    for v in (33.2, 47.6):                                     # the lattice piers
        zg = z(u, v)
        for a in (-0.95, 0.95):
            for b in (-0.55, 0.55):
                m.box(METAL, u + a - 0.07, u + a + 0.07, v + b - 0.07, v + b + 0.07, zg - 0.4, zf - 0.5, st, skip=("+z",))
        n = 4
        h = (zf - 0.6 - zg) / n
        for i in range(n):
            za, zb = zg + i * h, zg + (i + 1) * h
            for b in (-0.55, 0.55):
                m.tube(METAL, [m.F.W(u - 0.95, v + b, za), m.F.W(u + 0.95, v + b, zb)], 0.035, st, 5)
                m.tube(METAL, [m.F.W(u + 0.95, v + b, za), m.F.W(u - 0.95, v + b, zb)], 0.035, st, 5)
                m.box(METAL, u - 0.95, u + 0.95, v + b - 0.04, v + b + 0.04, zb - 0.04, zb + 0.04, st)
            for a in (-0.95, 0.95):
                m.tube(METAL, [m.F.W(u + a, v - 0.55, za), m.F.W(u + a, v + 0.55, zb)], 0.035, st, 5)
    stair(m, d, (u + 1.3, 32.0), (1, 0), z, zf, st, lt)          # south: down to the east, back to the west
    stair(m, d, (u - 1.3, 48.0), (-1, 0), z, zf, st, lt, turn=1)
    # the bins under the south stairs
    k.bins(m, u + 2.4, 31.9, z(u + 4, 32), n=3)


def stair(m, d, top, dr, z, zf, st, lt, turn=-1, w=1.5):
    """Two flights with a landing: from the bridge along dr, then back beside the first."""
    e = np.array(dr, float)
    n = np.array([-e[1], e[0]]) * turn
    p = np.array(top, float)
    zg = z(*(p + n * 1.7 + e * 0.6))
    H = zf - zg
    ns = int(round(H / 2 / 0.17))
    r, t = H / 2 / ns, 0.29
    F = lambda a, b, zz: (*(p + e * a + n * b), zz)

    def flight(a0, sg, b0, z0):
        """Steps down from height z0 at a0 in the direction sg."""
        for i in range(ns):
            a, zz = a0 + sg * i * t, z0 - (i + 1) * r
            q = [F(a, b0, zz), F(a + sg * t, b0, zz), F(a + sg * t, b0 + w, zz), F(a, b0 + w, zz)]
            for s in (1, -1):
                m.face(METAL, *q, (0, 0, s), (150, 152, 152))
            rr = [F(a, b0, zz), F(a, b0 + w, zz), F(a, b0 + w, zz + r), F(a, b0, zz + r)]
            for s in (1, -1):
                d.face(METAL, *rr, (*(s * sg * e), 0), (120, 124, 126))
        a1, z1 = a0 + sg * ns * t, z0 - ns * r
        for b in (b0, b0 + w):
            q = [F(a0, b, z0 - 0.32), F(a1, b, z1 - 0.32), F(a1, b, z1 + 0.05), F(a0, b, z0 + 0.05)]
            for s in (1, -1):
                m.face(METAL, *q, (*(s * n), 0), st)
            for h in (0.55, 1.0):
                m.tube(METAL, [m.F.W(*F(a0, b, z0 + h)), m.F.W(*F(a1, b, z1 + h))], 0.025, lt, 5)
            for i in range(0, ns + 1, 5):
                f = i / ns
                aa, zz = a0 + (a1 - a0) * f, z0 + (z1 - z0) * f
                m.tube(METAL, [m.F.W(*F(aa, b, zz)), m.F.W(*F(aa, b, zz + 1.0))], 0.022, lt, 5)
        return a1, z1
    a1, z1 = flight(0.0, 1, -w / 2, zf)
    q = [F(a1, -w / 2, z1), F(a1 + 1.4, -w / 2, z1), F(a1 + 1.4, 1.5 * w + 0.2, z1), F(a1, 1.5 * w + 0.2, z1)]
    for s in (1, -1):
        m.face(METAL, *q, (0, 0, s), (150, 152, 152))
    sk.rail(m, d, [F(a1, -w / 2, 0)[:2], F(a1 + 1.4, -w / 2, 0)[:2], F(a1 + 1.4, 1.5 * w + 0.2, 0)[:2], F(a1, 1.5 * w + 0.2, 0)[:2]], z1, 1.0, lt)
    for b in (-w / 2 + 0.1, 1.5 * w + 0.1):
        c = F(a1 + 1.25, b, 0)
        m.box(METAL, c[0] - 0.08, c[0] + 0.08, c[1] - 0.08, c[1] + 0.08, zg - 0.4, z1, st, skip=("+z",))
    flight(a1, -1, w / 2 + 0.2, z1)


# ------------------------------------------------------------------ the two petrol stations
def pumps(m, d, A, u, v, z, cell, col, along="u"):
    """An island with a pump: kerb, body, display."""
    m.box(STONE_M, u - 2.2, u + 2.2, v - 0.55, v + 0.55, z - 0.3, z + 0.14, (196, 194, 188), skip=("-z",))
    for x in (-0.9, 0.9):
        m.box(METAL, u + x - 0.5, u + x + 0.5, v - 0.28, v + 0.28, z + 0.14, z + 1.95, (232, 234, 236), skip=("-z",))
        m.box(METAL, u + x - 0.52, u + x + 0.52, v - 0.3, v + 0.3, z + 1.55, z + 1.98, col)
        for f, q in (("+v", 1), ("-v", -1)):
            d.picture(ATLAS, u + x, v + q * 0.28, z + 0.3, 0.92, 1.24, f, A, cell, off=0.012)
            for j in (-0.36, 0.36):
                d.tube(METAL, [m.F.W(u + x + j, v + q * 0.31, z + 1.3), m.F.W(u + x + j, v + q * 0.44, z + 0.55), m.F.W(u + x + j * 0.6, v + q * 0.31, z + 0.32)], 0.022, (24, 24, 26), 5)


def totem(m, d, A, u, v, z, w, h, cell, col, foot=0.6, th=0.28, heading=90, back=None):
    """A price pylon that stands across the road, its picture for both directions of travel."""
    way = k.Way((u, v), heading)
    s = way.side(0.0, -w / 2, w / 2)
    bx(m, s, 0.1, w - 0.1, z - 0.3, z + foot, tuple(int(c * 0.6) for c in col), th / 2 - 0.05, -th / 2 + 0.05)
    bx(m, s, 0, w, z + foot, z + foot + h, col, th / 2, -th / 2)
    s.box(d, 0, w, z + foot + h - 0.001, z + foot + h, col, th / 2, -th / 2, METAL)
    g = box(0.03, z + foot + 0.03, w - 0.03, z + foot + h - 0.03)
    s.fill(d, A, cell, g, th / 2 + 0.012)
    Side(s.b, s.a).fill(d, A, back or cell, g, th / 2 + 0.012)


def coup(m, d, A, z):
    """The COUP Pronto: white canopy with orange and grey stripes and the big orange letters on it, the shop behind."""
    g = z(348, 26)
    P = sk.box_outline(334.2, 363.4, 8.6, 17.6)
    i = facing(P, "N")
    S = house(m, d, A, P, g - 2.0, g + 3.9, (236, 236, 232),
              {i: [*row(29.2, 7, g + 0.08, 2.7, 2.75, ["cp_vet", "cp_vet2"], 0.6, 20.4), (rect(22.0, g + 0.05, 2.4, 2.75), "porta_vetro"), *row(29.2, 2, g + 0.08, 2.7, 2.75, "cp_vet", 23.4, 29.0)],
               facing(P, "W"): row(9, 2, g + 1.0, 1.8, 1.4, "win_t"), facing(P, "E"): row(9, 2, g + 1.0, 1.8, 1.4, "win_t")})
    flat_sign(m, d, A, S[i], 14.6, g + 3.0, 28.8, 0.75, "cp_banda", 0.1)
    flat(m, P, g + 3.9, 0.3, (236, 236, 232))
    # canopy
    zb, zt = g + 4.75, g + 5.75
    Q = ccw(sk.box_outline(332.8, 363.8, 17.9, 32.4))
    m.poly_flat(METAL, Q, zb, False, (244, 244, 242))
    m.poly_flat(METAL, Q, zt, True, (206, 206, 204))
    m.ring(METAL, Q, zb, zt, (244, 244, 242))
    for s in sides(Q):
        s.box(d, -0.03, s.L + 0.03, zb + 0.18, zb + 0.44, ORANGE, 0.03, 0.0, METAL)
        s.box(d, -0.03, s.L + 0.03, zb + 0.52, zb + 0.62, (128, 132, 136), 0.03, 0.0, METAL)
    n = sides(Q)[facing(Q, "N")]
    for x0, sd in ((7.0, n), (24.0, n)):
        zl = zt + 0.12
        sd.fill(d, A, "coup", box(x0 - 3.6, zl, x0 + 3.6, zl + 1.75), -0.1, CUT)
        r = Side(sd.b, sd.a)
        r.fill(d, A, "coup", box(sd.L - x0 - 3.6, zl, sd.L - x0 + 3.6, zl + 1.75), 0.35, CUT)
        for x in (-3.0, 0.0, 3.0):
            sd.box(m, x0 + x - 0.04, x0 + x + 0.04, zt, zl + 0.8, (150, 152, 154), -0.16, -0.24, METAL)
    e = sides(Q)[facing(Q, "E")]
    w = sides(Q)[facing(Q, "W")]
    for sd in (e, w):
        sd.fill(d, A, "coup", box(sd.L / 2 - 3.0, zt + 0.1, sd.L / 2 + 3.0, zt + 1.55), -0.1, CUT)
    for u in np.arange(336, 363, 4.2):
        for v in (21.5, 25.0, 28.5):
            d.box(METAL, u - 0.35, u + 0.35, v - 0.35, v + 0.35, zb - 0.02, zb + 0.01, (255, 255, 250), skip=("+z",))
    for u in (339.0, 348.3, 357.6):
        zg = z(u, 25)
        for q in (-1.55, 1.55):
            m.box(METAL, u + q - 0.16, u + q + 0.16, 24.85, 25.15, zg - 0.3, zb, (236, 236, 234), skip=("-z", "+z"))
            m.box(METAL, u + q - 0.17, u + q + 0.17, 24.84, 25.16, zg, zg + 0.9, ORANGE, skip=("-z",))
        pumps(m, d, A, u, 25.0, zg, "pompa", ORANGE)
    totem(m, d, A, 329.4, 32.2, z(329.4, 32.2), 1.75, 5.2, "cp_totem", (244, 244, 242))


def sokar(m, d, A, z):
    """The SOKAR station: silver patterned fascia, dark columns, the shop with its red awnings, the tall dark pylon."""
    g = z(476, 24)
    P = [(463.0, 7.9), (490.2, 7.9), (492.0, 10.0), (492.0, 15.4), (463.0, 15.4)]
    i, ie = facing(P, "N"), facing(P, "E")
    S = house(m, d, A, P, g - 2.4, g + 4.0, (214, 216, 218),
              {i: [*row(29, 3, g + 0.08, 2.7, 2.7, "cp_vet2", 0.4, 9.4), (rect(11.2, g + 0.05, 2.4, 2.7), "porta_vetro"), *row(29, 5, g + 0.08, 2.7, 2.7, ["cp_vet", "cp_vet2"], 13.2, 28.6)],
               ie: row(5.4, 1, g + 0.6, 3.6, 2.1, "cp_vet")})
    flat_sign(m, d, A, S[i], 7.0, g + 2.95, 9.0, 0.9, "migrusino", 0.14)
    flat_sign(m, d, A, S[i], 22.0, g + 2.95, 9.6, 0.9, "piccadelli", 0.14)
    for a in np.arange(13.4, 27.8, 2.9):
        k.awning(d, S[i], a, a + 2.7, g + 2.85, 1.2, 0.5, (200, 34, 36))
    flat(m, P, g + 4.0, 0.3, (206, 208, 210))
    zb, zt = g + 4.7, g + 5.75
    Q = ccw(sk.box_outline(462.8, 489.6, 15.8, 28.4))
    m.poly_flat(METAL, Q, zb, False, (240, 242, 242))
    m.poly_flat(METAL, Q, zt, True, (190, 192, 194))
    for s in sides(Q):
        n = max(1, int(round(s.L / 6.4)))
        for j in range(n):
            s.fill(m, A, "sk_fascia", box(j * s.L / n, zb, (j + 1) * s.L / n, zt), 0.0)
        s.box(d, -0.02, s.L + 0.02, zb, zb + 0.1, (222, 34, 38), 0.03, 0.0, METAL)
    for f in ("N", "W", "E"):
        s = sides(Q)[facing(Q, f)]
        s.fill(d, A, "sokar", box(s.L / 2 - 2.4, zb + 0.14, s.L / 2 + 2.4, zt - 0.06), 0.05)
    for u in (469.0, 476.2, 483.4):
        zg = z(u, 22)
        for q in (-1.5, 1.5):
            m.box(METAL, u + q - 0.15, u + q + 0.15, 21.9, 22.2, zg - 0.3, zb, (46, 48, 52), skip=("-z", "+z"))
        pumps(m, d, A, u, 22.05, zg, "pompa", (214, 34, 38))
        for v in (19.0, 25.4):
            d.box(METAL, u - 0.5, u + 0.5, v - 0.3, v + 0.3, zb - 0.02, zb + 0.01, (255, 255, 250), skip=("+z",))
    totem(m, d, A, 459.6, 29.2, z(459.6, 29.2), 1.9, 7.4, "sk_totem", (40, 42, 48))
    zp = z(468, 31.4)
    m.prism(STONE_M, sk.box_outline(463.6, 474.0, 30.7, 32.0), zp - 0.3, zp + 0.42, (168, 164, 156))
    rng = np.random.default_rng(4)
    k.shrubs(m, [(464.4 + 0.95 * j, 31.35 + 0.15 * (-1) ** j) for j in range(10)], lambda u, v: zp + 0.35, rng, 0.52, (92, 104, 48))


# ------------------------------------------------------------------ the blocks
def casa_gialla(m, d, A, z):
    """Pale yellow, four storeys, white roller blinds, a flat roof that stands out."""
    P = sk.box_outline(373.2, 393.0, 3.4, 22.6)
    g = z(383, 24.5)
    zt = g + 12.3
    i, iw, ie = facing(P, "N"), facing(P, "W"), facing(P, "E")
    L = 19.8
    op = {i: [*row(L, 2, g + 1.0, 1.7, 1.3, ["gi_a", "gi_b"], 0.6, 6.6), (rect(9.9, g + 0.05, 1.9, 2.4), "porta_vetro"), *row(L, 2, g + 1.0, 1.7, 1.3, ["gi_b", "gi_a"], 13.2, 19.2)]}
    for f in range(1, 4):
        zz = g + 3.0 * f
        op[i] += [(rect(2.2, zz + 0.95, 1.7, 1.45), ["gi_a", "gi_b", "gi_c"][f % 3]), (rect(6.0, zz + 0.15, 2.3, 2.25), "gi_pf"), (rect(9.9, zz + 0.95, 1.1, 1.45), "gi_a"),
                  (rect(13.8, zz + 0.15, 2.3, 2.25), "gi_pf"), (rect(17.6, zz + 0.95, 1.7, 1.45), ["gi_c", "gi_a", "gi_b"][f % 3])]
    for s in (iw, ie):
        op[s] = [q for f in range(4) for q in row(19.2, 4, g + 3.0 * f + 0.95, 1.5, 1.4, ["gi_a", "gi_b", "gi_c", "gi_a"][f % 2:] + ["gi_b"])]
    S = house(m, d, A, P, g - 2.5, zt, (242, 226, 164), op, auto=lambda s, j: [q for f in range(4) for q in row(s.L, 5, g + 3.0 * f + 0.95, 1.5, 1.4, "gi_a")],
              plinth=(g + 0.5, (150, 146, 138)))
    for f in range(1, 4):
        for a in (4.0, 11.8):
            balcony(m, d, A, S[i], a, a + 4.0, g + 3.0 * f + 0.1, 1.35, 0.98, panel=(246, 240, 214))
        for s in (S[i], S[iw], S[ie]):
            s.box(d, 0, s.L, g + 3.0 * f - 0.08, g + 3.0 * f + 0.06, pl((250, 246, 226)), 0.03)
    S[i].box(m, 8.4, 11.4, g + 2.6, g + 2.75, pl((236, 232, 214)), 1.3)
    flat(m, P, zt, over=0.95, slab=0.3, edge=(236, 234, 224), roof=(140, 138, 132))
    m.box(PLASTER, 380, 386, 9, 14, zt + 0.3, zt + 2.4, pl((236, 226, 180)), 4.0, skip=("-z",))
    flat(m, sk.box_outline(380, 386, 9, 14), zt + 2.4, 0.0)
    way = k.Way((370.4, 33.4), 90)
    k.pole(m, d, A, way, z, [("parch", 0.6, 0.6)], h=2.7)
    k.billboard(m, d, A, 398.2, 30.6, z(398.2, 30.6), 90, "poster_blu")
    k.bins(m, 394.4, 30.4, z(396, 30.4), n=4)
    k.billboard(m, d, A, 402.6, 31.6, z(402.6, 31.6), 90, "lombarda", 2.2, 1.0, 0.6)


def casa_rossa(m, d, A, z):
    P = sk.box_outline(410.0, 421.4, -1.6, 27.4)
    g = z(415, 29)
    zt = g + 6.4
    op = {facing(P, "N"): [*row(11.4, 3, g + 0.9, 1.5, 1.4, "gi_b"), *row(11.4, 3, g + 3.9, 1.5, 1.5, ["gi_a", "gi_c"])]}
    S = house(m, d, A, P, g - 2.5, zt, (192, 84, 58), op, auto=lambda s, j: [*row(s.L, 7, g + 0.9, 1.6, 1.4, ["gi_a", "gi_b"]), *row(s.L, 7, g + 3.9, 1.6, 1.5, ["gi_b", "gi_c", "gi_a"])],
              plinth=(g + 0.45, (120, 112, 104)), frame=((236, 230, 220), 0.1))
    for s in S:
        s.box(d, 0, s.L, g + 3.1, g + 3.28, pl((226, 214, 200)), 0.04)
    flat(m, P, zt, over=0.5, slab=0.28, edge=(224, 218, 208), roof=(140, 134, 128))
    k.billboard(m, d, A, 426.2, 29.6, z(426.2, 29.6), 90, "poster_giallo")


def palazzina_retro(m, d, A, z):
    """The grey block behind the SOKAR."""
    P = sk.box_outline(459.8, 482.6, -16.6, -2.8)
    g = z(471, -1)
    n = 5
    zt = g + n * 2.85 + 0.6
    i = facing(P, "N")
    op = {i: [q for f in range(n) for q in ([*row(22.8, 2, g + 2.85 * f + 0.15, 2.3, 2.2, "gi_pf", 1.0, 9.0), (rect(11.4, g + 2.85 * f + 1.0, 1.0, 1.2), "gi_a"), *row(22.8, 2, g + 2.85 * f + 0.15, 2.3, 2.2, "gi_pf", 13.8, 21.8)])]}
    S = house(m, d, A, P, g - 2.5, zt, (216, 210, 198), op, auto=lambda s, j: [q for f in range(n) for q in row(s.L, 4, g + 2.85 * f + 0.95, 1.5, 1.3, ["gi_a", "gi_b"])], plinth=(g + 0.4, (150, 144, 136)))
    for f in range(n):
        for a in (0.9, 13.7):
            balcony(m, d, A, S[i], a, a + 8.2, g + 2.85 * f + 0.1, 1.4, 0.95, panel=(176, 96, 70))
    flat(m, P, zt, 0.45, (206, 200, 190))


def casa_giovanora(m, d, A, z):
    """The pink-brown house with its gables behind the green fence."""
    g = z(521, 23.4)
    A1 = sk.box_outline(513.5, 529.5, 11.2, 21.6)
    A2 = sk.box_outline(513.5, 529.0, -3.9, 11.2)
    pink = (206, 160, 138)
    for P, h, hr in ((A2, 5.4, 8.8), (A1, 5.8, 9.6)):
        i = facing(P, "N")
        op = {i: [*row(16, 4, g + 0.9, 1.1, 1.4, ["pe_a", "pe_b"]), *row(16, 4, g + 3.7, 1.1, 1.4, ["pe_b", "pe_a"])]}
        if P is A2:
            op[i] = []
        S = house(m, d, A, P, g - 2.5, g + h, pink, op, auto=lambda s, j: [*row(s.L, 3, g + 0.9, 1.1, 1.4, "pe_a"), *row(s.L, 3, g + 3.7, 1.1, 1.4, ["pe_b", "pe_a"])],
                  plinth=(g + 0.5, (146, 132, 120)), frame=((236, 226, 212), 0.12))
        tile_roof(m, d, P, g + h, g + hr, (150, 88, 66), over=0.7, gable=pink)
    S = sides(A1)
    for s in (S[facing(A1, "W")], S[facing(A1, "E")]):
        s.fill(d, A, "pe_a", rect(s.L / 2, g + 6.4, 0.9, 1.2), 0.03)
    chimney(m, 517.5, 14.2, g + 7.6, g + 10.0)
    chimney(m, 526.0, 14.2, g + 7.6, g + 9.9)
    # the site fence with the green cloth, the banners along the pavement
    F = [(508.6, 31.2), (509.8, 29.8), (538.0, 28.4)]
    for a, b in zip(F[:-1], F[1:]):
        s = Side(b, a)
        n = max(1, int(s.L / 2.6))
        for j in range(n):
            x0, x1 = j * s.L / n, (j + 1) * s.L / n
            zg = z(*s.uv((x0 + x1) / 2))
            for x in (x0 + 0.04, x1 - 0.04):
                m.tube(METAL, [m.F.W(*s.P(x, zg - 0.2, 0)), m.F.W(*s.P(x, zg + 2.02, 0))], 0.025, (160, 164, 166), 5)
            bx(m, s, x0 + 0.06, x1 - 0.06, zg + 0.08, zg + 1.98, (52, 110, 66), 0.012, -0.012)
            if j in (3, 7):
                s.fill(d, A, "giovanora", box(x0 + 0.1, zg + 0.55, x1 + 1.4, zg + 1.75), 0.03)
            if j == 5:
                s.fill(d, A, "ce", box(x0 + 0.5, zg + 0.5, x1 - 0.5, zg + 1.8), 0.03)


def scalo(m, d, A, z):
    """The freight hall north of Via Al Pian: a white wall of numbered docks under a long dark steel canopy on trusses."""
    P = [(333.7, 86.2), (333.4, 57.2), (452.6, 54.0), (453.0, 68.2), (513.4, 66.4), (513.5, 78.0), (453.4, 80.0), (453.5, 82.0)]
    P = ccw(P)
    g = 207.65
    zt = g + 7.6
    S = sides(P)
    long_ = [j for j, s in enumerate(S) if s.L > 100 and s.n[1] < 0][0]
    op, L = {}, S[long_].L
    n = 22
    op[long_] = [(rect((j + 0.5) * L / n, g + 1.05, 3.1, 3.0), f"dock{j % 6}") for j in range(n)]
    second = [j for j, s in enumerate(S) if 55 < s.L < 70 and s.n[1] < 0][0]
    op[second] = row(S[second].L, 12, g + 4.0, 3.0, 1.1, "nastro")
    S = house(m, d, A, P, g - 3.0, zt, (232, 232, 226), op, auto=lambda s, j: row(s.L, max(1, int(s.L / 5)), g + 4.6, 2.6, 1.0, "nastro"), plinth=(g + 1.0, (128, 126, 120)))
    flat(m, P, zt, 0.4, (206, 206, 202), roof=(120, 118, 114))
    s = S[long_]
    # the canopy: purlins, a truss over every column, the dark fascia
    zc, out = g + 5.1, 6.0
    f = [s.P(0, zc + 0.35, 0.0), s.P(L, zc + 0.35, 0.0), s.P(L, zc, out), s.P(0, zc, out)]
    m.face(METAL, *f, (*(s.n * 0.06), 1), (86, 84, 82))
    m.face(METAL, *f, (*(-s.n * 0.06), -1), (112, 108, 104))
    s.box(m, 0, L, zc - 0.42, zc + 0.04, (70, 66, 64), out + 0.06, out - 0.06, METAL)
    Side(s.b, s.a).panel(m, METAL, box(0, zc - 0.42, L, zc + 0.04), (70, 66, 64), -(out - 0.06))
    nc = 15
    for j in range(nc + 1):
        x = 0.3 + j * (L - 0.6) / nc
        p = s.uv(x, out - 0.5)
        zg = z(*p)
        m.box(METAL, p[0] - 0.12, p[0] + 0.12, p[1] - 0.12, p[1] + 0.12, zg - 0.3, zc - 0.05, (74, 70, 68), skip=("-z", "+z"))
        q0 = s.uv(x, 0.0)
        m.tube(METAL, [m.F.W(*q0, zc - 0.75), m.F.W(*p, zc - 0.75)], 0.05, (74, 70, 68), 5)
        for i in range(4):
            a, b = s.uv(x, (out - 0.5) * i / 4), s.uv(x, (out - 0.5) * (i + 1) / 4)
            m.tube(METAL, [m.F.W(*a, zc - (0.75 if i % 2 else 0.05)), m.F.W(*b, zc - (0.05 if i % 2 else 0.75))], 0.035, (74, 70, 68), 5)
    for j in range(nc):
        x0, x1 = 0.3 + j * (L - 0.6) / nc, 0.3 + (j + 1) * (L - 0.6) / nc
        for q in range(4):
            a, b = x0 + (x1 - x0) * q / 4, x0 + (x1 - x0) * (q + 1) / 4
            m.tube(METAL, [m.F.W(*s.P(a, zc - (1.0 if q % 2 else 0.4), out - 0.5)), m.F.W(*s.P(b, zc - (0.4 if q % 2 else 1.0), out - 0.5))], 0.035, (74, 70, 68), 5)
        m.tube(METAL, [m.F.W(*s.P(x0, zc - 1.0, out - 0.5)), m.F.W(*s.P(x1, zc - 1.0, out - 0.5))], 0.045, (74, 70, 68), 5)
    # what waits before the docks: trailers and yellow post buses
    for x, cell, c in ((16.0, "camion_g", (244, 204, 40)), (34.0, "camion_b", (240, 240, 236)), (60.0, "camion_g", (244, 204, 40)), (88.0, "camion_b", (240, 240, 236))):
        p = s.uv(x, out + 2.6)
        k.trailer(m, d, A, p[0], p[1], z(*p), 92, cell, c)


def stazione(m, d, A, z):
    """The station building: grey-green upper storeys over a red-orange ground floor, a hipped roof."""
    P = sk.box_outline(264.6, 314.6, 67.6, 82.6)
    Q = sk.box_outline(276.0, 303.0, 67.4, 82.8)
    g = z(290, 65.5)
    for O, h, c in ((sk.box_outline(264.6, 276.0, 68.6, 82.6), 4.3, 0), (sk.box_outline(303.0, 314.6, 68.6, 82.6), 4.3, 0), (Q, 10.4, 1)):
        i = facing(O, "S")
        L = sides(O)[i].L
        n = max(2, int(L / 3.4))
        op = {i: row(L, n, g + 0.15, 1.5, 2.6, "st_arco")}
        if c:
            op[i] += [*row(L, n, g + 4.6, 1.2, 1.8, "pe_b"), *row(L, n, g + 7.7, 1.2, 1.6, "pe_a")]
        au = (lambda s, j: [*row(s.L, 4, g + 4.6, 1.2, 1.8, "pe_b"), *row(s.L, 4, g + 7.7, 1.2, 1.6, "pe_a")]) if c else (lambda s, j: row(s.L, 3, g + 0.9, 1.3, 1.7, "pe_a"))
        S = house(m, d, A, O, g - 2.5, g + h, (196, 200, 188), op, auto=au, zones=[(g - 2.5, g + 3.7, (206, 92, 58)), (g + 3.7, g + h, (188, 194, 182))], plinth=(g + 0.5, (140, 134, 126)),
                  frame=((232, 230, 220), 0.14))
        for s in S:
            s.box(d, 0, s.L, g + 3.6, g + 3.85, pl((230, 228, 218)), 0.09)
        tile_roof(m, d, O, g + h, g + h + (3.6 if c else 1.6), (126, 84, 66), over=0.9 if c else 0.5, kind="hip", trim=(110, 82, 62))
    s = sides(P)[facing(P, "S")]
    flat_sign(m, d, A, Side((276.0, 67.4), (303.0, 67.4)), 13.5, g + 6.65, 5.4, 0.85, "st_nome", 0.1, (24, 44, 122))
    k.car(m, d, A, 270, 61, z(270, 61), 0, (150, 24, 30))


BUILDINGS = [
    ("ErreBi", [(244.2, 13.4), (296.4, 13.4), (296.4, 35.2), (244.2, 35.2)], 201.0, 222.0, erre_bi),
    ("BarGazebo", [(298.8, 48.5), (312.8, 48.5), (312.8, 58.4), (298.8, 58.4)], 202.0, 214.0, bar_gazebo),
    ("Passerella", [(310.4, 30.0), (314.4, 30.0), (314.4, 47.5), (310.4, 47.5)], 206.5, 218.0, passerella),
    ("Coup", [(332.4, 7.8), (363.9, 7.8), (363.9, 31.8), (332.4, 31.8)], 201.0, 215.0, coup),
    ("CasaGialla", [(372.5, 2.2), (393.5, 2.2), (393.5, 23.2), (372.5, 23.2)], 201.0, 222.0, casa_gialla),
    ("CasaRossa", [(409.3, -1.8), (421.9, -1.8), (421.9, 27.9), (409.3, 27.9)], 200.0, 213.0, casa_rossa),
    ("Sokar", [(462.6, 7.4), (492.7, 7.4), (492.7, 27.9), (462.6, 27.9)], 201.0, 215.0, sokar),
    ("Retro", [(459.4, -17.7), (482.9, -17.7), (482.9, -2.4), (459.4, -2.4)], 200.0, 222.0, palazzina_retro),
    ("Giovanora", [(512.6, -4.2), (529.9, -4.2), (529.9, 22.0), (512.6, 22.0)], 201.0, 217.0, casa_giovanora),
    ("Scalo", [(332.7, 87.0), (332.7, 56.4), (452.8, 53.4), (453.2, 67.8), (513.8, 65.8), (513.8, 78.4), (453.8, 80.4), (453.8, 82.4)], 201.0, 220.0, scalo),
    ("Stazione", [(263.9, 66.6), (315.4, 66.6), (315.4, 83.5), (263.9, 83.5)], 201.0, 224.0, stazione),
]


# ------------------------------------------------------------------ pictures
def textures():
    rng = np.random.default_rng(2611)
    A = ck.dr.Atlas(4096)
    k.segnali(A)
    comuni(A, rng)
    f = font
    # the house with the whisk: "R&B" is a real name, here "P&Bi"
    im = Image.new("RGBA", (500, 270), (0, 0, 0, 0))
    q = ImageDraw.Draw(im)
    q.ellipse([4, 4, 496, 266], fill=(250, 250, 248, 255), outline=(44, 116, 78), width=12)
    q.text((250, 118), "R&P", font=f(INTER_BL, 128), fill=(44, 116, 78), anchor="mm")
    q.text((250, 212), "tutto per la cucina", font=f(INTER_B, 32), fill=(60, 60, 62), anchor="mm")
    A.put("eb_logo", im)
    im = Image.new("RGBA", (560, 220), (0, 0, 0, 0))
    q = ImageDraw.Draw(im)
    q.ellipse([4, 4, 556, 216], fill=(250, 250, 248, 255), outline=(150, 152, 152), width=8)
    q.text((280, 84), "R&P", font=f(INTER_BL, 92), fill=(196, 30, 36), anchor="mm")
    q.text((280, 160), "show-rumm", font=f(INTER_B, 44), fill=(50, 52, 54), anchor="mm")
    A.put("eb_ovale", im)
    A.put("eb_verde", testo("R&P  FORNITURE ALBERGHIERE", 1000, 130, (70, 128, 96, 255), WHITE, 60))
    A.put("eb_banda", testo("CASALINGHI   ·   GASTRONOMIA   ·   R&P", 1200, 84, (190, 30, 36, 255), WHITE, 46))
    A.put("eb_casa", testo("tutto per la casa  e  la cucina", 1000, 90, (240, 240, 236, 255), (60, 62, 64), 54))
    A.put("vet_rossa", vetrina(480, 360, rng, (160, 30, 34), 3, posters=(((0.06, 0.5, 0.28, 0.92), (200, 40, 44)), ((0.7, 0.45, 0.94, 0.9), (236, 200, 60)))))
    im = Image.new("RGBA", (190, 246), (24, 84, 160, 255))
    q = ImageDraw.Draw(im)
    q.text((95, 96), "P", font=f(INTER_BL, 170), fill=WHITE, anchor="mm")
    q.rectangle([0, 186, 190, 246], fill=WHITE)
    q.text((95, 216), "Clienti", font=f(INTER_B, 44), fill=(20, 20, 22), anchor="mm")
    A.put("clienti", im)
    # Bar Gazebo
    blu = (38, 92, 168)
    for n, ps in (("a", (((0.04, 0.05, 0.46, 0.95), (226, 40, 44)), ((0.54, 0.05, 0.96, 0.95), (250, 214, 40)))), ("b", ()), ("c", (((0.52, 0.1, 0.96, 0.9), (30, 120, 70)),))):
        A.put(f"bg_{n}", vetrina(300, 260, rng, blu, 2, posters=ps))
    A.put("bg_porta", vetrina(180, 330, rng, blu, 1))
    im = testo("BAR GAZIBO", 1000, 150, (250, 206, 34, 255), (28, 66, 140), 116, INTER_BL)
    ImageDraw.Draw(im).ellipse([28, 26, 126, 124], fill=(206, 34, 38))
    ImageDraw.Draw(im).text((77, 76), "SL", font=f(INTER_BL, 50), fill=WHITE, anchor="mm")
    A.put("bg_insegna", im)
    # COUP
    A.put("coup", testo("COUP", 1100, 268, (0, 0, 0, 0), ORANGE + (255,), 330, INTER_BL))
    A.put("cp_banda", _banda_coup())
    A.put("cp_vet", vetrina(400, 400, rng, (232, 232, 230), 2, trans=0.22, sky=24))
    A.put("cp_vet2", vetrina(400, 400, rng, (232, 232, 230), 2, trans=0.22, sky=24, posters=(((0.06, 0.4, 0.44, 0.9), ORANGE), ((0.56, 0.5, 0.94, 0.92), (240, 240, 236)))))
    im = Image.new("RGBA", (350, 1040), (248, 248, 246, 255))
    q = ImageDraw.Draw(im)
    q.rectangle([0, 0, 350, 230], fill=ORANGE)
    q.text((175, 90), "COUP", font=f(INTER_BL, 110), fill=WHITE, anchor="mm")
    q.text((175, 182), "pronti", font=f(INTER_B, 72), fill=WHITE, anchor="mm")
    for j, (t, p) in enumerate((("95", "1.78"), ("98", "1.89"), ("Diesel", "1.86"))):
        y = 260 + 190 * j
        q.rectangle([20, y, 330, y + 165], fill=(28, 28, 30))
        q.text((34, y + 30), t, font=f(INTER_B, 40), fill=WHITE, anchor="lm")
        q.text((316, y + 104), p, font=f(INTER_BL, 104), fill=(255, 60, 40), anchor="rm")
    q.text((175, 890), "6 - 22", font=f(INTER_BL, 84), fill=(60, 62, 64), anchor="mm")
    q.text((175, 975), "7 giorni su 7", font=f(INTER_B, 42), fill=(60, 62, 64), anchor="mm")
    A.put("cp_totem", im.resize((280, 832)))
    # SOKAR
    im = Image.new("RGBA", (900, 150), (206, 210, 214, 255))
    q = ImageDraw.Draw(im)
    for x in range(-150, 900, 42):
        q.line([(x, 150), (x + 150, 0)], fill=(188, 193, 198), width=9)
        q.line([(x + 150, 150), (x, 0)], fill=(220, 224, 227), width=5)
    A.put("sk_fascia", im)
    im = Image.new("RGBA", (800, 144), (236, 238, 240, 255))
    q = ImageDraw.Draw(im)
    _fiamma(q, 86, 72, 60)
    q.text((160, 74), "SOKAR", font=f(INTER_BL, 118), fill=(24, 60, 128), anchor="lm")
    A.put("sokar", im)
    A.put("migrusino", testo("migrusino", 1000, 100, (242, 110, 28, 255), WHITE, 84, INTER_BL))
    A.put("piccadelli", testo("PICCADELLI", 1060, 100, (196, 26, 34, 255), WHITE, 78, INTER_BL))
    im = Image.new("RGBA", (330, 1290), (36, 38, 44, 255))
    q = ImageDraw.Draw(im)
    q.rectangle([0, 0, 330, 270], fill=(238, 240, 242))
    _fiamma(q, 165, 100, 80)
    q.text((165, 222), "SOKAR", font=f(INTER_BL, 78), fill=(24, 60, 128), anchor="mm")
    for j, (t, p) in enumerate((("Bleifrei 95", "1.79"), ("Nitro 98", "1.91"), ("Diesel", "1.87"))):
        y = 300 + 180 * j
        q.text((20, y + 24), t, font=f(INTER_B, 36), fill=WHITE, anchor="lm")
        q.text((310, y + 106), p, font=f(INTER_BL, 104), fill=(255, 176, 40), anchor="rm")
        q.line([(16, y + 170), (314, y + 170)], fill=(96, 98, 104), width=3)
    q.rectangle([0, 860, 330, 1030], fill=(242, 110, 28))
    q.text((165, 945), "migrusino", font=f(INTER_BL, 60), fill=WHITE, anchor="mm")
    q.rectangle([0, 1040, 330, 1200], fill=(196, 26, 34))
    q.text((165, 1120), "PICCADELLI", font=f(INTER_BL, 50), fill=WHITE, anchor="mm")
    A.put("sk_totem", im.resize((264, 1032)))
    im = Image.new("RGBA", (200, 270), (206, 210, 212, 255))
    q = ImageDraw.Draw(im)
    q.rectangle([16, 14, 184, 104], fill=(26, 30, 34))
    for y, t in ((36, "0.00"), (76, "0.00")):
        q.text((172, y), t, font=f(INTER_B, 38), fill=(180, 230, 190), anchor="rm")
    for j, c in enumerate(((30, 130, 60), (240, 190, 40), (24, 24, 26))):
        q.rectangle([20 + 56 * j, 122, 68 + 56 * j, 166], fill=c)
        q.rectangle([30 + 56 * j, 180, 58 + 56 * j, 256], fill=(44, 46, 50))
    A.put("pompa", im)
    # boards and banners
    A.put("parch", testo("P", 180, 180, (24, 84, 160, 255), WHITE, 150, INTER_BL, border=(255, 255, 255)))
    A.put("poster_blu", poster(rng, (30, 96, 176), "Più vicini a te", "BANCA DELLO STATISTA", (250, 210, 40)))
    A.put("poster_giallo", poster(rng, (24, 82, 158), "L'estate in piscina", "SPLISH & SPLASH", (250, 206, 30)))
    A.put("lombarda", testo("Lombarda pasta\nfresca", 440, 200, (246, 246, 242, 255), (30, 90, 56), 62))
    A.put("giovanora", testo("GIOVANARA GIARDINI", 1000, 300, (244, 246, 240, 255), (32, 112, 58), 88, INTER_BL))
    A.put("ce", testo("C'È\nPOSTO", 300, 260, (226, 40, 60, 255), WHITE, 96, INTER_BL))
    # the freight hall
    for j in range(6):
        im = Image.new("RGBA", (310, 300), (196, 200, 200, 255))
        q = ImageDraw.Draw(im)
        for y in range(0, 300, 25):
            q.line([(0, y), (310, y)], fill=(172, 176, 178), width=3)
        for x in (0, 294):
            q.rectangle([x, 0, x + 16, 300], fill=(40, 40, 42))
        q.rectangle([110, 20, 200, 100], fill=(250, 250, 246))
        q.text((155, 60), str(11 + j), font=f(INTER_BL, 66), fill=(24, 24, 26), anchor="mm")
        if j in (2, 5):
            q.rectangle([16, 130, 294, 300], fill=(48, 50, 54))
        A.put(f"dock{j}", im.resize((155, 150)))
    A.put("nastro", k.finestra(300, 110, rng, (96, 98, 100), 3))
    for n, c, t1, t2 in (("camion_g", (244, 204, 40), (200, 30, 34), (30, 30, 32)), ("camion_b", (242, 242, 238), (24, 74, 150), (200, 30, 34))):
        im = Image.new("RGBA", (1260, 265), c + (255,))
        q = ImageDraw.Draw(im)
        for x in range(0, 1260, 90):
            q.line([(x, 0), (x, 265)], fill=tuple(int(v * 0.93) for v in c), width=3)
        q.text((630, 110), "CAMIONE TRASPORTI" if n == "camion_g" else "GOTTARDO CARGHI", font=f(INTER_BL, 96), fill=t1, anchor="mm")
        q.text((630, 210), "Ticino · Svizzera · Europa", font=f(INTER_B, 44), fill=t2, anchor="mm")
        A.put(n, im.resize((630, 132)))
    A.put("st_arco", k.finestra(150, 260, rng, (96, 60, 44), 2, trans=0.25))
    A.put("st_nome", testo("Cadenazzo", 640, 100, (24, 44, 122, 255), WHITE, 76))
    road_cells(A)
    return k.files_of(A, rng), A


def _fiamma(q, x, y, r):
    for s, c in ((1.0, (214, 34, 38)), (0.62, (246, 150, 34)), (0.32, (24, 60, 128))):
        q.polygon([(x, y - r * s), (x + r * 0.62 * s, y + r * 0.1 * s), (x + r * 0.42 * s, y + r * 0.72 * s), (x, y + r * s * 0.9), (x - r * 0.42 * s, y + r * 0.72 * s), (x - r * 0.62 * s, y + r * 0.1 * s)], fill=c)


def _banda_coup():
    im = Image.new("RGBA", (2400, 64), (246, 246, 244, 255))
    q = ImageDraw.Draw(im)
    q.rectangle([0, 44, 2400, 64], fill=ORANGE)
    for x in (300, 1200, 2100):
        q.text((x, 22), "coup pronti", font=font(INTER_BL, 40), fill=ORANGE, anchor="mm")
    return im


def poster(rng, col, t1, t2, acc):
    im = Image.new("RGBA", (660, 324), col + (255,))
    q = ImageDraw.Draw(im)
    for _ in range(5):
        x, y, r = rng.integers(0, 660), rng.integers(0, 324), rng.integers(40, 150)
        q.ellipse([x - r, y - r, x + r, y + r], fill=tuple(int(min(255, c * rng.uniform(0.85, 1.25))) for c in col))
    q.polygon([(0, 324), (0, 236), (660, 190), (660, 324)], fill=acc)
    q.text((330, 100), t1, font=font(INTER_BL, 66), fill=WHITE, anchor="mm")
    q.text((330, 268), t2, font=font(INTER_BL, 44), fill=(24, 26, 40), anchor="mm")
    return im


def comuni(A, rng):
    """The windows and doors all three parts use."""
    A.put("win_t", finestra(170, 150, rng, blind=0.32))
    A.put("tapp", finestra(170, 150, rng, blind=1.0, blind_col=(206, 204, 196)))
    A.put("win_d", finestra(100, 125, rng, (52, 54, 58), 1, base=(34, 40, 48), sky=36))
    A.put("win_db", finestra(100, 125, rng, (52, 54, 58), 1, blind=0.45, blind_col=(120, 122, 124), base=(34, 40, 48), sky=36))
    A.put("gi_a", finestra(160, 145, rng, blind=0.55, blind_col=(244, 244, 240)))
    A.put("gi_b", finestra(160, 145, rng, blind=1.0, blind_col=(244, 244, 240)))
    A.put("gi_c", finestra(160, 145, rng, blind=0.12, blind_col=(244, 244, 240), curtain=0.2))
    A.put("gi_pf", finestra(230, 225, rng, blind=0.3, blind_col=(244, 244, 240)))
    A.put("pe_a", persiane(rng, 1))
    A.put("pe_b", persiane(rng, 0))
    A.put("porta_vetro", vetrina(200, 270, rng, (64, 66, 70), 2, sky=26))
    A.put("vet_scura", vetrina(300, 280, rng, (46, 48, 52), 2, base=(40, 46, 52), sky=34))


def persiane(rng, open_, col=(108, 66, 44)):
    """A window with its louvred shutters inside the opening: open on the glass (1) or closed (0)."""
    im = finestra(120, 150, rng, curtain=0.22 if open_ else 0.0)
    if not open_:
        im = sk.louvre(120, 150, col, 7)
    return im


def road_cells(A):
    """The big signs of the station junction."""
    im = Image.new("RGBA", (640, 420), (0, 80, 158, 255))
    q = ImageDraw.Draw(im)
    q.rectangle([4, 4, 635, 415], outline=WHITE, width=6)
    x = k.pill(q, 190, 34, "E35", 54, (0, 130, 70))
    x = k.pill(q, x, 34, "2", 54, (0, 80, 158))
    x = k.pill(q, x, 34, "E43", 54, (0, 130, 70))
    k.pill(q, x, 34, "13", 54, (0, 80, 158))
    q.text((190, 140), "Lugano", font=font(INTER_B, 72), fill=WHITE, anchor="lm")
    q.text((190, 222), "Bellinzona", font=font(INTER_B, 72), fill=WHITE, anchor="lm")
    k.freccia(q, 96, 146, 190, "su")
    q.rectangle([10, 288, 630, 410], fill=WHITE)
    k.freccia(q, 82, 349, 92, "sx", (20, 20, 22))
    _bus(q, 190, 349)
    _treno(q, 330, 349)
    q.rectangle([430, 306, 610, 392], fill=(0, 80, 158))
    q.text((520, 349), "P+R", font=font(INTER_BL, 62), fill=WHITE, anchor="mm")
    A.put("ffs_blu", im)
    A.put("cadenazzo", testo("Cadenazzo", 420, 84, (250, 250, 248, 255), (18, 18, 20), 62, border=(18, 18, 20)))
    A.put("no_dx_testo", testo("eccetto\nservizio", 200, 110, (250, 250, 248, 255), (18, 18, 20), 40, border=(18, 18, 20)))


def _bus(q, x, y, c=(20, 20, 22)):
    q.rounded_rectangle([x - 52, y - 32, x + 52, y + 26], 10, fill=c)
    for i in range(4):
        q.rectangle([x - 44 + 23 * i, y - 22, x - 27 + 23 * i, y - 2], fill=WHITE)
    for dx in (-30, 30):
        q.ellipse([x + dx - 11, y + 16, x + dx + 11, y + 38], fill=c, outline=WHITE, width=3)


def _treno(q, x, y, c=(20, 20, 22)):
    q.rounded_rectangle([x - 34, y - 42, x + 34, y + 28], 12, fill=c)
    q.rectangle([x - 24, y - 30, x + 24, y - 6], fill=WHITE)
    for dx in (-20, 20):
        q.ellipse([x + dx - 6, y + 6, x + dx + 6, y + 18], fill=WHITE)
    q.line([(x - 26, y + 42), (x - 14, y + 28)], fill=c, width=6)
    q.line([(x + 26, y + 42), (x + 14, y + 28)], fill=c, width=6)
