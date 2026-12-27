"""The buildings of the airport of Agno (aeroporto.py): the terminal with the control tower, the building of general aviation, the
long shed, the hangars, the small hangar on the river side, the masts of the floodlights, the fence.

Outlines: OpenStreetMap and the orthophoto. Heights: swissSURFACE3D. Looks: the aerial photos named in docs/aeroporto_foto.md. The
frame is the level itself (lugano_sud_kit). The names on the signs are parodies.
"""
import math

import case_kit as ck
import cadenazzo_kit as k
import lugano_sud_kit as L
import numpy as np
import shapely
from case_kit import INTER_B, PLASTER
from lugano_sud_kit import FRAME, LAMIERA, PIEGA, WHITE, pelle, scatola
from PIL import Image, ImageDraw
from shapely.geometry import LineString, Polygon, box
from stazioni_kit import CUT, METAL, Side, pl

EST = np.array([0.9524, -0.3048])            # out over the apron
PANNA, VERDE, ROSSO = (228, 226, 216), (70, 150, 100), (186, 58, 50)
GHIAIA, MEMBRANA = (112, 112, 110), (214, 206, 192)
BLU, SCURO, GRIGIO = (92, 112, 170), (34, 40, 50), (92, 98, 110)
ZLO, ZHI = 271.0, 300.0
GROUND = [None]                              # aeroporto.py puts the height function here: the slab, else the terrain


def verso(s):
    """Where a wall looks to: E (the apron), W, S, N of the airport's axis."""
    e, n = s.n @ EST, s.n @ np.array([0.3048, 0.9524])
    return ("E" if e > 0 else "W") if abs(e) > 0.75 else ("N" if n > 0 else "S")


def fila(s, z, h, w, gap, cells, a=0.7, b=0.7, k0=0):
    """A row of openings on the side s: [(outline, cell)]."""
    n = int((s.L - a - b + gap) / (w + gap))
    if n < 1:
        return []
    st = (s.L - a - b) / n
    return [(box(a + (i + 0.5) * st - w / 2, z, a + (i + 0.5) * st + w / 2, z + h), cells[(i + k0) % len(cells)]) for i in range(n)]


def casa(m, d, A, P, z0, z1, col, open_, roof=MEMBRANA, parapet=0.35, bordo=None, plinto=(150, 148, 144)):
    """A house with a flat roof: open_(side, where it looks) gives its openings; bordo(where): the coloured band on top."""
    S = k.sides(P)
    k.house(m, d, A, P, z0 - 1.0, z1, col, {i: open_(s, verso(s)) for i, s in enumerate(S) if s.L > 1.2}, plinth=(z0 + 0.25, plinto))
    k.flat(m, P, z1, parapet, col, roof)
    for s in S:
        c = bordo and bordo(verso(s))
        for i, (h0, h1, cc) in enumerate(c or ()):
            s.box(m, -0.05, s.L + 0.05, z1 + h0, z1 + h1, cc, 0.07 + 0.02 * i, 0.0, METAL)
    return S


# ------------------------------------------------------------------ the terminal and the tower
TERMINAL = [(2877.3, 1163.4), (2891.3, 1159.2), (2892.2, 1162.3), (2895.7, 1161.2), (2894.8, 1158.5), (2910.9, 1153.9), (2929.6, 1214.6), (2909.2, 1221.1), (2883.6, 1184.2)]
ALTA = [(2877.3, 1163.4), (2891.3, 1159.2), (2893.4, 1166), (2896.8, 1167.4), (2899.4, 1178), (2883.4, 1183.5)]
NORD = [(2915.4, 1198.9), (2924.7, 1199.0), (2929.6, 1214.6), (2918.7, 1218.1)]
ROSSA = [(2894.8, 1200.3), (2909.4, 1194.4), (2914.8, 1200.4), (2917.0, 1207.2), (2903.0, 1212.4)]
TORRE = (2917.4, 1184.9)


def ottagono(r, c=TORRE, a0=22.5):
    return [(c[0] + r * math.cos(math.radians(a0 + 45 * i)), c[1] + r * math.sin(math.radians(a0 + 45 * i))) for i in range(8)]


def terminal(m, d, A, g):
    z = 275.1
    corpo = Polygon(TERMINAL).difference(shapely.union_all([Polygon(p) for p in (ALTA, NORD, ROSSA)]).buffer(0.01, join_style="mitre")).buffer(-0.02, join_style="mitre").buffer(0.02, join_style="mitre")
    trim = lambda v: [(-0.12, 0.38, VERDE), (-0.42, -0.12, ROSSO)] if v in "ES" else [(0.0, 0.38, (206, 206, 200))]

    def aperture(s, v):
        if v == "E" and s.L > 8:
            return fila(s, z + 0.12, 2.75, 2.7, 0.35, ("vetr0", "porta", "vetr1", "vetr2"), 0.6, 0.6)
        if v == "S" and s.L > 6:
            return fila(s, z + 0.12, 2.6, 2.3, 0.5, ("vetr1", "vetr0"))
        return fila(s, z + 1.0, 1.5, 1.5, 1.3, ("fin0", "fin1")) if s.L > 3 else []
    for p in shapely.get_parts(corpo):
        if p.area > 4:
            casa(m, d, A, list(p.exterior.coords)[:-1], z, 279.05, PANNA, aperture, MEMBRANA, 0.38, trim)

    def alta(s, v):
        if s.L < 3:
            return []
        if v == "W":
            return fila(s, z + 0.3, 2.9, 1.9, 0.12, ("blu0", "blu1"), 0.4, 0.4) + fila(s, z + 4.0, 2.6, 1.9, 0.12, ("blu1", "blu0"), 0.4, 0.4)
        return fila(s, 279.7, 2.0, 1.7, 0.6, ("fin0", "fin1"))
    casa(m, d, A, ALTA, z, 282.5, (222, 224, 226), alta, GHIAIA, 0.4, lambda v: [(-0.05, 0.42, VERDE)])

    def nord(s, v):
        if v == "E":
            return fila(s, z + 0.15, 2.7, 2.6, 0.4, ("vetr2", "porta", "vetr0")) + fila(s, 279.4, 1.7, 2.1, 0.25, ("fin0", "fin1", "fin0"))
        return fila(s, 279.6, 1.5, 1.5, 0.8, ("fin1", "fin0"))
    casa(m, d, A, NORD, z, 282.1, PANNA, nord, GHIAIA, 0.35, lambda v: [(-0.05, 0.36, VERDE)])
    a, b = np.array(NORD[1]) - EST * 0.9, np.array(NORD[2]) - EST * 0.9                 # the letters stand on the roof, towards the apron
    e = (b - a) / np.hypot(*(b - a))
    L.lettere(d, A, a + e * 0.8, b - e * 0.8, 282.75, 284.05, "scritta")
    for x in np.linspace(1.2, 15, 7):
        p = a + e * x
        m.tube(METAL, [m.F.W(*p, 282.2), m.F.W(*p, 283.2)], 0.04, (70, 72, 76), 5)
    # the old roof of brown sheet, falling to the tennis court
    P = k.ccw(ROSSA)
    c, t = Polygon(P).centroid, np.array([0.93, -0.37])
    zt = lambda p: 280.3 + float((np.asarray(p) - (c.x, c.y)) @ t) * 0.055
    k.house(m, d, A, P, z - 1, 279.6, PANNA, {i: fila(s, z + 1, 1.4, 1.5, 1.2, ("fin0", "fin1")) for i, s in enumerate(k.sides(P)) if verso(s) == "W"})
    for s in k.sides(P):
        za, zb = zt(s.a), zt(s.b)
        m.face(METAL, (*s.a, 279.4), (*s.b, 279.4), (*s.b, zb), (*s.a, za), (*s.n, 0), (150, 144, 136))
    for tri in shapely.constrained_delaunay_triangles(Polygon(P)).geoms:
        q = np.asarray(tri.exterior.coords)[:3]
        m.tri(LAMIERA, [m.F.W(*p, zt(p) + 0.03) for p in q], (-t[0] * 0.055, -t[1] * 0.055, 1), [((p - q[0]) @ np.array([-t[1], t[0]]), (p - q[0]) @ t) for p in q], (118, 72, 62))
    # the canopy of green glass over the doors to the apron: ten small vaults on posts
    e = np.array([0.2945, 0.9556])
    o = np.array([2912.9, 1158.3])
    out = np.array([e[1], -e[0]])
    n, w, prof = 10, 2.36, 4.1
    for i in range(n):
        q = o + e * i * w
        arc = [(w * (1 - math.cos(x)) / 2, 279.05 + 0.62 * math.sin(x)) for x in np.linspace(0, math.pi, 7)]
        for (s0, z0), (s1, z1) in zip(arc[:-1], arc[1:]):
            nn = np.array([z0 - z1, s1 - s0])
            for sg in (1, -1):
                m_ = m if sg > 0 else d
                m_.face(METAL, (*(q + e * s0), z0), (*(q + e * s0 + out * prof), z0), (*(q + e * s1 + out * prof), z1), (*(q + e * s1), z1),
                        (*(sg * nn[0] * e), sg * nn[1]), (62, 108, 96) if sg > 0 else (84, 132, 118))
        for r in (0.1, 0.5, 0.98):
            d.tube(METAL, [m.F.W(*(q + e * s + out * prof * r), zz + 0.03) for s, zz in arc], 0.035, (58, 92, 84), 4)
    for i in range(0, n + 1, 2):
        q = o + e * i * w + out * (prof - 0.15)
        m.tube(METAL, [m.F.W(*q, z - 0.3), m.F.W(*q, 279.1)], 0.07, (58, 92, 84), 8)
    m.tube(METAL, [m.F.W(*(o + out * (prof - 0.15)), 279.05), m.F.W(*(o + e * n * w + out * (prof - 0.15)), 279.05)], 0.07, (58, 92, 84), 6)
    # what stands on the roofs
    for u, v, a, b, h in ((2902, 1190.6, 1.6, 1.2, 1.1), (2905.5, 1189, 1.3, 1.0, 1.0), (2902, 1170.8, 1.5, 1.2, 1.3), (2906.4, 1168.8, 1.7, 1.2, 1.3), (2889, 1172.6, 0.8, 0.8, 0.7),
                          (2885.4, 1176.8, 0.7, 0.7, 0.5), (2921.4, 1212.6, 1.0, 0.8, 0.8), (2919, 1205, 0.8, 0.8, 0.6)):
        zz = 282.5 if Polygon(ALTA).contains(shapely.Point(u, v)) else 282.1 if Polygon(NORD).contains(shapely.Point(u, v)) else 279.05
        scatola(m, L.rett((u, v), e, 2 * a, 2 * b), zz, zz + h, (186, 188, 188), METAL, (170, 172, 172))
    torre(m, d, A, z)


def torre(m, d, A, z):
    """The control tower: an octagon of brown metal and dark glass, two rings to walk on, the glazed cab, the flat roof."""
    F = m.F
    bruno, scuro = (122, 58, 48), (46, 40, 42)
    fusto = k.ccw(ottagono(3.0))
    for i, s in enumerate(k.sides(fusto)):
        s.panel(m, METAL, box(0, z - 1, s.L, 288.2), bruno if i % 2 else scuro)
        if i % 2 == 0:
            for j in range(4):
                s.fill(d, A, "blu0", box(0.25, 279.6 + j * 2.05, s.L - 0.25, 281.4 + j * 2.05), 0.02)
        s.box(m, -0.06, 0.06, z - 1, 288.2, (150, 84, 66), 0.08, 0.0, METAL)
    for zz, r in ((284.0, 3.75), (287.9, 4.35)):                      # the galleries
        P = k.ccw(ottagono(r))
        m.ring(METAL, P, zz, zz + 0.28, (150, 148, 144))
        m.poly_flat(METAL, P, zz, False, (120, 118, 116))
        m.poly_flat(METAL, P, zz + 0.28, True, (156, 154, 150))
        for h in (0.5, 0.95):
            Q = [F.W(*p, zz + 0.28 + h) for p in [*P, P[0]]]
            d.tube(METAL, Q, 0.028, (190, 192, 194), 5)
        for s in k.sides(P):
            for x in np.arange(0, s.L, 0.95):
                d.tube(METAL, [F.W(*s.uv(x), zz + 0.28), F.W(*s.uv(x), zz + 1.23)], 0.022, (190, 192, 194), 4)
    lo, hi = k.ccw(ottagono(3.35)), k.ccw(ottagono(4.05))               # the cab leans out
    zb, zc, zd = 288.18, 289.0, 291.15
    for i in range(8):
        j = (i + 1) % 8
        n = lo[i] + lo[j] - 2 * np.array(TORRE)
        n = n / np.hypot(*n)
        m.face(METAL, (*lo[i], zb), (*lo[j], zb), (*lo[j], zc), (*lo[i], zc), (*n, 0), scuro)
        a, b = (*lo[i], zc), (*lo[j], zc)
        m.face("mp_kit_atlas", a, b, (*hi[j], zd), (*hi[i], zd), (*n, -0.3), WHITE, uvs=A.uv("cabina"))
        d.tube(METAL, [F.W(*a), F.W(*hi[i], zd)], 0.07, (60, 58, 60), 6)
    P = k.ccw(ottagono(4.6))
    m.ring(METAL, P, zd, zd + 0.62, (112, 110, 108))
    m.poly_flat(METAL, P, zd, False, (150, 148, 144))
    m.poly_flat(ck.FLAT_MAT, P, zd + 0.62, True, ck.tint(GHIAIA, ck.FLAT_MEAN), tile=4.0)
    for x, y, h, r in ((0.8, 0.4, 3.4, 0.035), (-1.2, 1.4, 2.6, 0.03), (-0.4, -1.7, 2.1, 0.03), (2.2, 1.8, 1.7, 0.03), (1.6, -1.9, 1.3, 0.05)):
        p = np.array(TORRE) + (x, y)
        d.tube(METAL, [F.W(*p, zd + 0.6), F.W(*p, zd + 0.6 + h)], r, (214, 216, 218), 5)
    m.box(METAL, TORRE[0] - 1.4, TORRE[0] + 0.2, TORRE[1] + 0.2, TORRE[1] + 1.4, zd + 0.6, zd + 1.5, (170, 170, 166))
    p = np.array(TORRE) + (0.8, 0.4)
    m.tube(METAL, [F.W(*p, zd + 0.7), F.W(*p, zd + 1.1)], 0.16, (214, 40, 34), 8)


# ------------------------------------------------------------------ the tall hall and the building of general aviation
SALA = [(2871.5, 1143.6), (2884.9, 1139.7), (2891.3, 1159.2), (2877.3, 1163.4)]
GA = [(2884.9, 1139.7), (2885.4, 1141.2), (2893.7, 1140.3), (2885.6, 1112.7), (2866.3, 1118.7), (2873.6, 1143.0)]
GA_SU = [(2871.6, 1124.7), (2875.6, 1123.4), (2878.4, 1130.8), (2883.6, 1129.4), (2885, 1132.8), (2888.4, 1133.8), (2889.4, 1137.4), (2878.6, 1140.2), (2876, 1138.4)]


def sala(m, d, A, g):
    z, z1 = 275.0, 284.3
    S = k.sides(SALA)
    for s in S:
        v = verso(s)
        s.panel(m, METAL, box(0, z - 1, s.L, z1), SCURO)
        if v in "WS":
            n = max(1, round(s.L / 2.0))
            for r, (h0, h1) in enumerate(((z + 0.2, z + 3.0), (z + 3.1, z + 6.0), (z + 6.1, z1 - 0.15))):
                for i in range(n):
                    s.fill(d, A, f"notte{(i * 3 + r) % 3}", box(i * s.L / n + 0.05, h0, (i + 1) * s.L / n - 0.05, h1), 0.03)
        else:
            pelle(m, s, 279.0, z1, (204, 206, 206), PIEGA, o=0.03)
    P = k.ccw(Polygon(SALA).buffer(0.7, join_style="mitre").exterior.coords[:-1])
    m.ring(METAL, P, z1, z1 + 0.55, (222, 220, 212))
    m.poly_flat(METAL, P, z1, False, (196, 196, 190))
    m.poly_flat(LAMIERA, P, z1 + 0.55, True, (228, 226, 216))
    e = np.array([0.302, 0.953])
    c = np.mean(SALA, 0) + (0.4, 0)
    Q = L.rett(c, e, 13.6, 1.3)                                       # the strip of glass along the ridge
    m.ring(METAL, Q, z1 + 0.5, z1 + 0.85, (170, 170, 166))
    m.poly_flat(METAL, Q, z1 + 0.85, True, (76, 84, 88))


def ga(m, d, A, g):
    z = 275.0

    def su(s, v):
        if s.L < 3:
            return []
        w = ("nastro0", "nastro1")
        if v == "W":
            return fila(s, z + 0.4, 2.7, 2.4, 0.3, ("blu0", "blu1")) + fila(s, z + 4.3, 1.7, 2.6, 0.15, w)
        if v == "E":
            return fila(s, z + 0.12, 2.8, 2.6, 0.9, ("vetr1", "porta", "vetr0")) + fila(s, z + 4.3, 1.7, 2.6, 0.15, w)
        return fila(s, z + 0.5, 2.5, 2.4, 0.5, ("vetr0", "vetr1")) + fila(s, z + 4.3, 1.7, 2.6, 0.15, w)
    S = casa(m, d, A, GA, z, 282.35, (232, 232, 230), su, MEMBRANA, 0.4, lambda v: [(-0.05, 0.42, BLU)])
    casa(m, d, A, GA_SU, 282.35, 285.2, (206, 208, 210), lambda s, v: fila(s, 283.4, 1.3, 1.8, 0.3, ("fin0", "fin1")) if s.L > 3 else [], GHIAIA, 0.25, lambda v: [(-0.05, 0.27, (120, 124, 130))])
    c = [(2876.6 + 2.6 * math.cos(t), 1139.4 + 2.6 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 17)[:-1]]
    m.ring(PLASTER, c, 282.0, 285.6, pl((206, 208, 210)))
    m.flat_roof(c, 285.6, GHIAIA, parapet=0.0)
    s = next(q for q in S if verso(q) == "E" and q.L > 20)
    L.insegna(m, d, A, s, s.L * 0.5, 279.0 - 0.75, 9.0, 1.1, "ga", 0.16)
    s = next(q for q in S if verso(q) == "S" and q.L > 15)
    L.insegna(m, d, A, s, s.L * 0.72, 278.2, 7.5, 0.95, "ga", 0.16)
    # low part between hall and terminal: the outside stair, a pergola
    for i in range(16):
        p = np.array([2896.0, 1154.6]) + EST * i * 0.3
        m.box(METAL, p[0] - 0.5, p[0] + 0.5, p[1] - 0.5, p[1] + 0.5, 275 + i * 0.25, 275.08 + i * 0.25, (110, 114, 118))
    for q in ((2892.6, 1146.8), (2896.6, 1145.6)):
        P = k.ccw(L.rett(q, (0.3, 0.95), 3.9, 3.9))
        for a, b in zip(P, np.roll(P, -1, 0)):
            n = np.array([(b - a)[1], -(b - a)[0]]) / 3.9
            for f in (1, -1):
                d.tri("mp_kit_tenda", [m.F.W(*a, 277.7), m.F.W(*b, 277.7), m.F.W(*q, 278.9)], (*(f * n * 0.6), f), [(0, 0)] * 3, (232, 230, 224))
            m.tube(METAL, [m.F.W(*a, 274.6), m.F.W(*a, 277.7)], 0.035, (170, 172, 174), 5)


# ------------------------------------------------------------------ the long shed
SHED = [(2909.2, 1221.1), (2925.5, 1215.9), (2946.5, 1290.0), (2930.0, 1294.9)]


def capanna(m, d, A, P4, z0, ze, zr, wall, rw, re, cells, mat=LAMIERA, over=0.35, ends=(True, True), wcells=None):
    """A long shed with its ridge along P4[0] -> P4[3] (west side) / P4[1] -> P4[2] (east side)."""
    a, b, c, e = (np.asarray(p, float) for p in P4)
    mid0, mid1 = (a + b) / 2, (e + c) / 2
    m_ = lambda p, z: (float(p[0]), float(p[1]), z)
    for p, q, cl in ((b, c, cells), (e, a, wcells)):
        s = Side(p, q)
        pelle(m, s, z0 - 1, ze, wall, mat, tile=(1.0, 1.0))
        for g, cell in cl(s) if cl else ():
            s.fill(d, A, cell, g, 0.03)
    for p, q, r, on in ((a, b, mid0, ends[0]), (c, e, mid1, ends[1])):
        if on:
            s = Side(p, q)
            pelle(m, s, z0 - 1, ze, wall, mat, tile=(1.0, 1.0))
            m.tri(mat, [m.F.W(*p, ze), m.F.W(*q, ze), m.F.W(*r, zr)], (*s.n, 0), [(0, 0), (s.L, 0), (s.L / 2, zr - ze)], wall)
    for p, q, r0, r1, col in ((e, a, mid1, mid0, rw), (b, c, mid0, mid1, re)):
        s = Side(p, q)
        t = np.array([*s.d, 0.0])
        p, q, r0, r1 = p - s.d * over, q + s.d * over, r0 - s.d * over, r1 + s.d * over
        half = abs((r0 - p) @ s.n)
        dz = (zr - ze) * over / half
        p, q = p + s.n * over, q + s.n * over
        n = (*(s.n * (zr - ze)), half)
        W_ = s.L + 2 * over
        f = math.hypot(half, zr - ze)
        m.face(mat, m_(p, ze - dz), m_(q, ze - dz), m_(r1, zr), m_(r0, zr), n, col, uvs=[(0, 0), (W_, 0), (W_, f), (0, f)])
        m.face(METAL, m_(p, ze - dz - 0.14), m_(q, ze - dz - 0.14), m_(q, ze - dz), m_(p, ze - dz), (*s.n, 0), tuple(int(x * 0.8) for x in col))
        d.face(METAL, m_(p, ze - dz - 0.02), m_(q, ze - dz - 0.02), m_(r1, zr - 0.02), m_(r0, zr - 0.02), tuple(-np.array(n)), (120, 120, 118))


def capannone(m, d, A, g):
    a, b, c, e = (np.array(p, float) for p in SHED)
    at = lambda f: (a + (e - a) * f, b + (c - b) * f)
    cuts = (0.0, 0.2, 0.755, 1.0)
    look = (((226, 226, 222), (232, 232, 228), (236, 236, 232)), ((196, 190, 180), (116, 84, 72), (178, 176, 172)), ((150, 160, 172), (156, 172, 190), (164, 178, 194)))
    cells = lambda s: fila(s, 275.55, 3.1, 3.4, 0.9, ("sez0", "sez1", "vetr1", "sez0"), 0.8, 0.8)
    dietro = lambda s: fila(s, 276.6, 1.1, 1.8, 2.2, ("fin0", "fin1"))
    for i, (w, rw, re) in enumerate(look):
        (p0, q0), (p1, q1) = at(cuts[i]), at(cuts[i + 1])
        up = (0.0, 0.0, 0.12)[i]
        capanna(m, d, A, [p0, q0, q1, p1], 275.4, 279.55 + up, 281.65 + up, w, rw, re, cells, over=0.3, ends=(i == 0 or up > 0, i == 2), wcells=dietro)
    s = Side(b, c)
    L.insegna(m, d, A, s, 8.0, 279.0 - 0.55, 8.4, 0.95, "dogana", 0.3)
    L.insegna(m, d, A, s, 40.0, 279.0 - 0.55, 9.0, 0.95, "scuola", 0.3)


# ------------------------------------------------------------------ the hangars
H0, H1 = np.array([2941.9, 1319.3]), np.array([3029.3, 1445.2])
HT = (H1 - H0) / np.hypot(*(H1 - H0))
HN = np.array([-HT[1], HT[0]])                 # to the channel, west
HANGAR = [(0.0, 17.0, 281.9), (17.0, 61.3, 281.6), (61.3, 104.6, 284.6), (104.6, 153.3, 281.6)]


def hangar(m, d, A, g):
    D = 18.3
    P = lambda s, w: tuple(H0 + HT * s + HN * w)
    for i, (a, b, zt) in enumerate(HANGAR):
        z0 = 275.6 + 0.6 * a / 153
        Q = [P(a, 0), P(b, 0), P(b, D), P(a, D)]
        e, n, w, s = (Side(Q[j], Q[(j + 1) % 4]) for j in range(4))
        for q in (e, n, w, s):
            low = z0 - 1
            pelle(m, q, low, zt, GRIGIO if q is not e else (120, 126, 134), LAMIERA, tile=(1.0, 1.0))
            q.box(m, -0.06, q.L + 0.06, zt - 0.28, zt + 0.12, (206, 208, 208), 0.08, 0.0, METAL)
        zs = lambda x: zt - 0.05 + 0.35 * (1 - abs(2 * x - 1))                # white sheet, almost flat
        for x0, x1 in ((0, 0.5), (0.5, 1)):
            q = [(*P(a, D * x0), zs(x0)), (*P(b, D * x0), zs(x0)), (*P(b, D * x1), zs(x1)), (*P(a, D * x1), zs(x1))]
            if i:
                m.face(LAMIERA, *q, (0, 0, 1), (232, 232, 230), uvs=[(0, 0), (0, b - a), (D / 2, b - a), (D / 2, 0)][:4])
        for q in (n, s):                                                     # the shallow gable
            q.box(m, 0, q.L, zt - 0.02, zt + 0.34, (206, 208, 208), 0.05, -0.05, METAL)
        if i == 0:                                                          # offices with a planted roof
            m.poly_flat(ck.FLAT_MAT, Q, zt - 0.05, True, ck.tint((126, 112, 90), ck.FLAT_MEAN), tile=4.0)
            rng = np.random.default_rng(3)
            for _ in range(40):
                p = P(rng.uniform(1.5, 15.5), rng.uniform(1.5, 16.8))
                m.blob("mp_kit_leaf", m.F.W(*p, zt), (rng.uniform(0.4, 1.1), rng.uniform(0.4, 1.1), 0.12), ((104, 112, 58), (134, 92, 60), (92, 104, 56))[rng.integers(3)], rng, k=4)
            for q in (e, s, w):
                for g_, c in fila(q, z0 + 0.3, 2.3, 2.6, 0.3, ("vetr0", "vetr1")) + fila(q, z0 + 3.4, 1.7, 2.6, 0.3, ("nastro0", "nastro1")):
                    q.fill(d, A, c, g_, 0.03)
            continue
        h = zt - z0 - 1.1                                                    # sliding doors over the whole front
        n_ = round((b - a - 2.4) / 5.2)
        st = (b - a - 2.4) / n_
        for j in range(n_):
            g_ = box(1.2 + j * st + 0.04, z0 + 0.06, 1.2 + (j + 1) * st - 0.04, z0 + h)
            e.fill(d, A, "portone" if (j + i) % 5 != 2 else "portone1", g_, 0.12 + 0.07 * (j % 2))
        e.box(m, 1.0, b - a - 1.0, z0 + 0.0, z0 + h, (84, 88, 94), 0.1, 0.0, METAL)
        e.box(m, 0.8, b - a - 0.8, z0 + h, z0 + h + 0.35, (150, 154, 158), 0.34, 0.0, METAL)
        cx, base, top = w.L * 0.5, 9.0 if i != 2 else 15.0, zt - 0.7          # the white triangle on the side of the fields
        w.panel(d, METAL, Polygon([(cx - base / 2, z0 + 0.5), (cx + base / 2, z0 + 0.5), (cx, top)]), (236, 238, 238), 0.03)
        for x in (3.0, w.L - 4.2):
            w.fill(d, A, "porticina", box(x, z0, x + 1.1, z0 + 2.2), 0.035)
        L.insegna(m, d, A, e, (b - a) / 2, zt - 0.72, 13.0 if i == 2 else 10.0, 0.86, f"hangar{i}", 0.44)
        for x in (5.0, w.L / 2 + 9, w.L - 6):                                # air outlets
            w.box(m, x, x + 0.9, zt - 1.9, zt - 1.2, (150, 152, 154), 0.3, 0.0, METAL)
    # the hut at the north end, the low houses and the white tent at the south one
    capanna(m, d, A, [(3026.0, 1457.6), (3031.6, 1453.9), (3039.6, 1466.1), (3034.0, 1469.8)], 276.4, 278.6, 279.3, (170, 172, 172), (182, 184, 184), (190, 192, 190),
            lambda s: fila(s, 276.5, 1.9, 2.4, 0.4, ("sez1", "vetr1")))
    casa(m, d, A, [(2911.6, 1309.4), (2921.6, 1301.0), (2928.6, 1309.2), (2918.4, 1317.0)], 275.5, 278.7, (206, 202, 192), lambda s, v: fila(s, 276.3, 1.3, 1.5, 0.9, ("fin0", "fin1")), GHIAIA, 0.25)
    casa(m, d, A, [(2922.6, 1300.8), (2927.2, 1297.8), (2933.2, 1306.0), (2929.2, 1308.8)], 275.5, 278.2, (232, 230, 222), lambda s, v: fila(s, 276.3, 1.3, 1.4, 0.9, ("fin1", "fin0")), (226, 224, 214), 0.1)
    q, e = np.array([2934.0, 1311.6]), 4.1
    P4 = k.ccw(L.rett(q, HT, 2 * e, 2 * e))
    for a, b in zip(P4, np.roll(P4, -1, 0)):
        n = np.array([(b - a)[1], -(b - a)[0]]) / (2 * e)
        for f in (1, -1):
            for t0, t1, z0, z1 in ((0, 0.6, 278.3, 279.2), (0.6, 1, 279.2, 281.3)):
                pa, pb, qa, qb = a + (q - a) * t0, b + (q - b) * t0, a + (q - a) * t1, b + (q - b) * t1
                d.face("mp_kit_tenda", (*pa, z0), (*pb, z0), (*qb, z1), (*qa, z1), (*(f * n * (z1 - z0)), f * 2.0), (234, 232, 224))
        m.tube(METAL, [m.F.W(*a, 275), m.F.W(*a, 278.3)], 0.05, (200, 202, 204), 6)


def est(m, d, A, g):
    """The small hangar of the flying club on the river side."""
    P = [(3317.7, 1597.1), (3326.6, 1594.2), (3341.4, 1636.7), (3332.4, 1639.7)]
    z = 277.5
    cells = lambda s: [(o, None) for o, _ in ()]
    capanna(m, d, A, [P[0], P[1], P[2], P[3]], z, 281.2, 281.9, (150, 150, 146), (146, 150, 152), (150, 154, 156), cells, over=0.3,
            wcells=lambda s: fila(s, z + 0.1, 3.0, 3.5, 0.3, ("sez0", "sez1", "sez0", "aperto"), 0.6, 0.6))
    a, t = np.array(P[0]), (np.array(P[3]) - P[0]) / 45.1
    q = np.array(P[1]) - P[0]
    rng = np.random.default_rng(9)
    for x in (2, 8, 14, 17, 24, 27, 33, 39):                              # sheets of another colour on the old roof
        for side in (0.05, 0.55):
            if rng.random() < 0.7:
                w = rng.uniform(1.4, 4.2)
                r = [a + t * x + q * side, a + t * (x + w) + q * side, a + t * (x + w) + q * (side + 0.4), a + t * x + q * (side + 0.4)]
                zz = lambda p: 281.95 - abs(((np.asarray(p) - a) @ q) / (q @ q) - 0.5) * 1.4 + 0.02
                d.face(LAMIERA, *[(*p, zz(p)) for p in r], (0, 0, 1), (222, 214, 196), uvs=[(0, 0), (w, 0), (w, 3), (0, 3)])
    casa(m, d, A, [(3129.4, 1040.0), (3134.0, 1038.6), (3137.2, 1047.4), (3132.4, 1048.8)], 273.6, 276.4, (196, 198, 196), lambda s, v: fila(s, 274.5, 1.1, 1.3, 0.8, ("fin0",)), GHIAIA, 0.15)


def guardiola(m, d, A, g):
    """The fire tender's shelter on the apron and its red and orange boxes."""
    P = k.ccw([(2917.4, 1107.0), (2923.6, 1105.2), (2925.0, 1110.0), (2918.6, 1111.8)])
    z = 274.75
    scatola(m, P, z - 0.3, z + 2.7, (196, 200, 204), LAMIERA, (206, 208, 210), (196, 50, 44))
    s = max(k.sides(P), key=lambda s: s.n @ np.array([0.3, 0.95]))
    s.fill(d, A, "sez0", box(0.6, z, s.L - 0.6, z + 2.4), 0.03)
    for p, q, c in (((2926.4, 1108.4), (1.2, 1.4), (212, 92, 40)), ((2926.2, 1106.2), (1.4, 1.0), (206, 80, 40)), ((2921.6, 1104.4), (1.1, 1.0), (196, 52, 40))):
        scatola(m, L.rett(p, (0.3, 0.95), *q), z - 0.2, z + 1.2, c, METAL, c)


# ------------------------------------------------------------------ masts, fence, what stands in the grass
FARI = [((2925.4, 1217.6), 24.6), ((2978.4, 1368.4), 24.0), ((3037.4, 1459.4), 22.0), ((2908.4, 1153.2), 14.0), ((2948.2, 1291.6), 20.0)]
RETE = [
    [(2885.8, 1112.5), (2898, 1104.2), (2949, 1089.6), (2956.6, 1088.4), (2961.6, 1083), (2962, 1075), (2955.4, 1058), (2936, 990), (2896.4, 856), (2890.4, 838.4)],
    [(3040.6, 1467.6), (3051.7, 1486.6), (3051.9, 1488.2), (3045.7, 1493.2), (3044.8, 1494.6), (3050.3, 1507.5), (3071.9, 1545.8), (3136.5, 1639.7), (3144.2, 1653.8),
     (3151.4, 1668.1), (3153.8, 1673.6), (3159.9, 1690.6), (3170.6, 1722.8), (3174, 1730.2), (3176.2, 1735.8), (3187.3, 1770), (3188.2, 1773.9), (3187.9, 1778.2),
     (3188.3, 1780.2), (3199.1, 1814.5), (3199.6, 1816.4), (3199.5, 1818.6), (3206.8, 1841.4), (3211.8, 1854.5), (3222.6, 1875.9), (3235.6, 1900.7), (3260.3, 1946.5),
     (3281.2, 1978.2), (3299.6, 2001.9), (3303, 2006.8), (3304.9, 2008), (3306, 2009.7), (3309.3, 2014.8), (3314.7, 2025.5), (3317.1, 2031.3), (3319.5, 2039),
     (3348.4, 2134.3)],
    [(3150, 1071), (3169.4, 1125), (3226, 1287), (3249, 1358), (3283.6, 1480), (3299.6, 1520), (3309.4, 1550), (3313.4, 1573), (3327.6, 1590), (3343, 1637), (3345.6, 1665), (3350, 1698)],
]


def fari(m, d, A, g):
    F = m.F
    for (x, y), h in FARI:
        z = g(x, y)
        for a, b, r0 in ((-0.4, 0.4, 0.17), (0.4, 0.75, 0.12), (0.75, 1.0, 0.085)):
            z0, z1 = (z - 0.4, z + 0.4 * h) if a < 0 else (z + a * h, z + b * h)
            m.tube(METAL, [F.W(x, y, z0), F.W(x, y, z1)], r0, (152, 156, 160), 9)
        for dz, w in ((0.1, 1.6), (-0.9, 1.6)):
            e, o = np.array([0.3048, 0.9524]), EST
            d.tube(METAL, [F.W(x - e[0] * w, y - e[1] * w, z + h + dz), F.W(x + e[0] * w, y + e[1] * w, z + h + dz)], 0.05, (140, 144, 148), 5)
            for t in np.linspace(-w, w, 4):
                c = np.array([x, y]) + e * t + o * 0.2
                s = Side(c - e * 0.28, c + e * 0.28)
                k.bx(m, s, 0, 0.56, z + h + dz - 0.2, z + h + dz + 0.22, (90, 94, 98), 0.12, -0.12, METAL)
                s.panel(d, METAL, box(0.05, z + h + dz - 0.16, 0.51, z + h + dz + 0.18), (244, 244, 232), 0.125)
        m.tube(METAL, [F.W(x, y, z + h), F.W(x, y, z + h + 0.5)], 0.07, (206, 40, 34), 6)


def rete(m, d, A, g):
    """The fence round the field: chain link on posts, a wire on top."""
    h, st = 2.4, 3.0
    u0, v0, u1, v1 = A.uv("rete")[0] + A.uv("rete")[2]
    for P in RETE:
        ln = LineString(P)
        n = max(1, round(ln.length / st))
        Q = [np.array(ln.interpolate(i / n, normalized=True).coords[0]) for i in range(n + 1)]
        Z = [g(*q) for q in Q]
        for i, q in enumerate(Q):
            m.tube(METAL, [m.F.W(*q, Z[i] - 0.3), m.F.W(*q, Z[i] + h + 0.08)], 0.03, (96, 116, 100), 4)
            if i == n:
                break
            p, zq, zp = Q[i + 1], Z[i], Z[i + 1]
            e = (p - q) / np.hypot(*(p - q))
            for f, t in ((1, m), (-1, d)):
                t.face(CUT, (*q, zq + 0.03), (*p, zp + 0.03), (*p, zp + h), (*q, zq + h), (*(f * np.array([e[1], -e[0]])), 0), WHITE, uvs=[(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
            d.tube(METAL, [m.F.W(*q, zq + h), m.F.W(*p, zp + h)], 0.012, (110, 124, 112), 3)


def campo(m, d, A, g):
    """Lights and signs of the runway and the taxiways, PAPI, windsock, the boxes of the instruments."""
    from aeroporto_pista import W
    F = m.F
    rng = np.random.default_rng(5)

    def luce(p, glass=(240, 238, 226), h=0.34, base=True):
        z = g(*p)
        if base:
            m.poly_flat("mp_kit_stone", [(p[0] + 0.45 * math.cos(t), p[1] + 0.45 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 9)[:-1]], z + 0.025, True, (166, 164, 158))
        d.tube(METAL, [F.W(*p, z), F.W(*p, z + h * 0.55)], 0.03, (226, 196, 60), 5)
        d.tube(METAL, [F.W(*p, z + h * 0.55), F.W(*p, z + h)], 0.075, glass, 7)
        m.poly_flat(METAL, [(p[0] + 0.075 * math.cos(t), p[1] + 0.075 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 8)[:-1]], z + h, True, glass)
    for u in np.arange(49.4, 1400, 60.1):
        for v in (-17.3, 16.8):
            luce(W(u, v))
    for u in (109.6, 1134.2):
        for v in (*np.arange(17.5, 30, 2.6), *np.arange(-30, -17, 2.6)):
            luce(W(u, v), (70, 190, 110))
    for v in np.arange(-12.5, 13, 5.0):
        luce(W(1414.6, v), (206, 60, 50))
    blu = [(3026.2, 1167), (3026.6, 1158), (3033, 1154.4), (3040, 1152.2), (3050.4, 1150), (3061.4, 1149.4), (3073, 1151.6), (3028.4, 1175.2), (3030.2, 1183.6), (2992, 1137.2), (3003, 1134.6),
           (3018.4, 1131.2), (3026.4, 1130.4), (3034, 1129.4), (3046, 1125), (3055, 1116), (3058.6, 1105), (2973.6, 1132.6), (2966.2, 1124), (2961.2, 1112), (3093, 1470.4), (3118.4, 1452), (3121.6, 1467.4),
           (3127.6, 1473.6), (3133, 1472.4), (3147.6, 1471.4), (3160.6, 1466.8), (3167.8, 1463.4), (3172.8, 1458), (3141.4, 1499.2), (3154.6, 1493.6), (3160.8, 1490.8), (3176.4, 1490), (3183.6, 1493.8), (3112.6, 1507.4),
           (3127.8, 1502.4), (3097.2, 1512.2), (3085.8, 1495.8), (3098, 1487), (3101.4, 1482), (3101.6, 1475.8), (3109.6, 1441), (3100.6, 1412.4), (3091.6, 1383), (3082.4, 1354), (3073.4, 1325), (3064.2, 1296), (3055, 1267),
           (3046, 1238), (3037, 1209)]
    for p in blu:
        luce(p, (64, 96, 200))
    # PAPI: four boxes beside each touch-down
    for base, away in ((np.array([3018.0, 1071.4]), np.array([8.6, -2.76])), (np.array([3332.2, 1797.4]), np.array([8.7, -2.8]))):
        t = np.array([0.3048, 0.9524]) * (-1 if base[1] < 1400 else 1)
        for i in range(4):
            p = base + away * i
            z = g(*p)
            P = L.rett(p, away, 1.7, 1.3)
            m.poly_flat("mp_kit_stone", P, z + 0.05, True, (172, 170, 164))
            s = max(k.sides(L.rett(p, away, 1.05, 0.7)), key=lambda q: q.n @ t)
            k.bx(m, s, 0, s.L, z + 0.25, z + 0.62, (232, 178, 44), 0.0, -0.7, METAL)
            s.panel(d, METAL, box(0.06, z + 0.3, s.L - 0.06, z + 0.56), (40, 42, 46), 0.012)
            m.face(METAL, (*s.uv(0), z + 0.62), (*s.uv(s.L), z + 0.62), (*s.uv(s.L, -0.7), z + 0.62), (*s.uv(0, -0.7), z + 0.62), (0, 0, 1), (232, 178, 44))
            for x in (0.1, s.L - 0.1):
                d.tube(METAL, [F.W(*s.uv(x, -0.35), z), F.W(*s.uv(x, -0.35), z + 0.26)], 0.03, (150, 152, 154), 4)
    # the boards: black on yellow for the way, white on red before the runway
    for a, b, cells in (((3034.6, 1163), (3036, 1169.6), ("c_pista", "c_vie")), ((3034.8, 1172.4), (3041.4, 1170.6), ("c_m", "c_vie")), ((3022.2, 1117.6), (3023.6, 1121), ("c_pista", "c_m")),
                        ((3020.4, 1113.2), (3026.4, 1111.4), ("c_vie", "c_m")), ((2981, 1119.4), (2982, 1122.6), ("c_m", "c_vie")), ((3131.8, 1462), (3133.2, 1465), ("c_pista", "c_n")), ((3126.8, 1460.4), (3131.4, 1458.8), ("c_n", "c_vie")),
                        ((3145, 1507), (3146.4, 1512), ("c_pista", "c_n")), ((3143.8, 1516), (3147.6, 1515), ("c_n", "c_vie"))):
        a, b = np.array(a), np.array(b)
        n = np.hypot(*(b - a))
        a, b = (a + b) / 2 - (b - a) / n * min(n, 3.0) / 2, (a + b) / 2 + (b - a) / n * min(n, 3.0) / 2
        z = g(*((a + b) / 2))
        P = Polygon(LineString([a, b]).buffer(0.8, cap_style="square").exterior)
        m.poly_flat("mp_kit_stone", list(P.exterior.coords)[:-1], z + 0.04, True, (176, 174, 166))
        L.bifacciale(m, d, A, a, b, z + 0.22, z + 0.98, cells[0], 0.24, (44, 46, 50), cells[1])
        for t in (0.15, 0.85):
            p = a + (b - a) * t
            m.tube(METAL, [F.W(*p, z), F.W(*p, z + 0.24)], 0.04, (120, 122, 124), 5)
    # windsock
    p = np.array([3143.7, 1096.5])
    z = g(*p)
    m.tube(METAL, [F.W(*p, z - 0.3), F.W(*p, z + 6.2)], 0.07, (232, 232, 230), 8)
    e = np.array([-0.34, -0.94])
    for i in range(5):
        r0, r1 = 0.42 - i * 0.055, 0.42 - (i + 1) * 0.055
        c0, c1 = F.W(*(p + e * (0.12 + i * 0.66)), z + 6.0 - 0.05 * i * i), F.W(*(p + e * (0.12 + (i + 1) * 0.66)), z + 6.0 - 0.05 * (i + 1) ** 2)
        s = np.array([e[1], -e[0], 0])
        col = (236, 92, 32) if i % 2 == 0 else (238, 238, 234)
        ring = lambda c, r: [c + r * (math.cos(t) * s + math.sin(t) * np.array([0, 0, 1.0])) for t in np.linspace(0, 2 * math.pi, 11)]
        A0, A1 = ring(c0, r0), ring(c1, r1)
        for j in range(10):
            n = (A0[j] + A0[j + 1]) / 2 - c0
            for f in (1, -1):
                d.quad("mp_kit_tenda", [A0[j], A0[j + 1], A1[j + 1], A1[j]], f * n, [(0, 0)] * 4, col)
    # small cabinets and frames of the instruments, the aerials of the localiser
    for x, y in ((3042.8, 1197.4), (3062, 1261.2), (3085.6, 1325), (3104.4, 1391), (3040.8, 1041), (3037, 1063.8), (3159.6, 1446), (3182, 1516), (3297.4, 1845.6), (3329.8, 1968.4)):
        z = g(x, y)
        P = L.rett((x, y), EST, 1.5, 0.8)
        m.poly_flat("mp_kit_stone", L.rett((x, y), EST, 2.4, 1.6), z + 0.05, True, (170, 168, 162))
        scatola(m, P, z, z + 0.95 + rng.uniform(-0.2, 0.3), (226, 228, 226), METAL, (214, 216, 214))


# ------------------------------------------------------------------ the classes for case_kit.run_step
def pezzo(name, outline, draw, wide=False, zlo=ZLO, zhi=ZHI):
    class E:
        F = FRAME
        ZLO, ZHI = zlo, zhi
        WIDE = wide

        def outline(self):
            return outline

        def prop_outline(self):
            return outline

        def build(self, A, g):
            draw(self.m, self.d, A, GROUND[0] or g)
    E.__name__ = name
    return E


def u(*polys, grow=0.9):
    return shapely.union_all([Polygon(p).buffer(grow, join_style="mitre") for p in polys])


def buffer_h():
    return [tuple(H0 - HT * 0.2), tuple(H1 + HT * 0.2), tuple(H1 + HT * 0.2 + HN * 18.5), tuple(H0 - HT * 0.2 + HN * 18.5)]


BASSE = [(2911.6, 1309.4), (2921.6, 1301.0), (2927.2, 1297.8), (2941, 1311), (2934.5, 1318.5), (2926, 1312.5), (2918.4, 1317.0)]
CAPANNO = [(3026.0, 1457.6), (3031.6, 1453.9), (3039.6, 1466.1), (3034.0, 1469.8)]
CLUB = [(3317.7, 1597.1), (3326.6, 1594.2), (3341.4, 1636.7), (3332.4, 1639.7)]


def footprints():
    """What the hand-made houses cover, level coordinates: dati/luoghi_ticino.json holds the same."""
    return [Polygon(TERMINAL).union(Polygon(GA).buffer(0.2)).union(Polygon(SALA).buffer(0.2)).union(Polygon(SHED).buffer(0.2)), Polygon(buffer_h()), Polygon(BASSE), Polygon(CAPANNO), Polygon(CLUB)]


def pezzi(asfalto):
    """asfalto: the outline of the slab; what the level has on it goes, but for its houses (cut one by one)."""
    punto = lambda p: shapely.Point(p).buffer(0.05)
    return [pezzo("Terminal", u(TERMINAL, SALA, GA), lambda *a: (terminal(*a), sala(*a), ga(*a)), True), pezzo("Capannone", u(SHED), capannone, True),
            pezzo("Hangar", u(buffer_h(), BASSE, CAPANNO), hangar, True), pezzo("Est", u(CLUB), est, True),
            pezzo("Piazzale", asfalto.buffer(0.6), lambda *a: (guardiola(*a), fari(*a), campo(*a)), True), pezzo("Rete", punto((3100, 1300)), rete)]


# ------------------------------------------------------------------ pictures
def portone(rng, col, w=200, h=230):
    """A leaf of the hangar doors: ribbed sheet with a strip of glass."""
    im = Image.new("RGBA", (w, h), (*col, 255))
    q = ImageDraw.Draw(im)
    for x in range(0, w, 8):
        q.line([(x, 0), (x, h)], fill=tuple(int(c * 0.88) for c in col), width=2)
    q.rectangle([10, 34, w - 11, 84], fill=(196, 200, 200))
    for i in range(4):
        x = 14 + i * (w - 28) / 4
        q.rectangle([x, 38, x + (w - 28) / 4 - 5, 80], fill=(52, 62, 72))
        q.polygon([(x + 6, 80), (x + 22, 38), (x + 30, 38), (x + 14, 80)], fill=(92, 106, 118))
    q.rectangle([0, 0, w - 1, h - 1], outline=tuple(int(c * 0.6) for c in col), width=4)
    q.rectangle([0, h - 14, w, h], fill=tuple(int(c * 0.7) for c in col))
    return im


def textures():
    rng = np.random.default_rng(1938)
    A = L.atlante(rng)
    A.put("scritta", ck.letters("Lugagno Airport", 1100, 130, (0, 0, 0, 0), (28, 30, 34, 255), INTER_B, 126))
    A.put("cabina", ck.curtain_cell(300, 190, rng, frame=(52, 50, 52), mull=2, base=(40, 64, 66), sky=70))
    for i in range(3):
        a = 0.1 + 0.2 * i
        A.put(f"vetr{i}", k.vetrina(250, 230, rng, frame=(196, 200, 200), panes=2, trans=0.24, posters=[((a, 0.4, a + 0.2, 0.8), ((206, 60, 50), (40, 110, 170), (236, 190, 60))[i])] if i else ()))
        A.put(f"notte{i}", ck.curtain_cell(170, 240, rng, frame=(38, 44, 60), mull=2, base=(24, 34, 62), sky=34 + 10 * i))
    A.put("porta", k.vetrina(240, 230, rng, frame=(70, 78, 84), panes=4, trans=0.2))
    for i in range(2):
        A.put(f"fin{i}", k.finestra(150, 150, rng, frame=(206, 208, 206), leaves=2, blind=0.35 * i))
        A.put(f"blu{i}", ck.curtain_cell(170, 240, rng, frame=(150, 156, 170), mull=2, trans=0.3, base=(38, 58, 104), sky=60 + 16 * i))
        A.put(f"nastro{i}", k.finestra(230, 150, rng, frame=(120, 134, 176), leaves=3, base=(40, 52, 70), sky=80))
        A.put(f"sez{i}", k.finestra(230, 210, rng, frame=((188, 190, 188), (150, 158, 166))[i], leaves=1, blind=1.0, blind_col=((212, 212, 206), (166, 174, 182))[i]))
    A.put("portone", portone(rng, (142, 150, 160)))
    A.put("portone1", portone(rng, (172, 178, 184)))
    A.put("porticina", k.finestra(90, 180, rng, frame=(70, 74, 82), leaves=1, blind=1.0, blind_col=(108, 114, 124)))
    dark = Image.new("RGBA", (200, 170), (30, 31, 33, 255))
    q = ImageDraw.Draw(dark)
    q.rectangle([20, 60, 180, 80], fill=(120, 122, 124))
    q.ellipse([80, 50, 120, 96], fill=(170, 172, 172))
    A.put("aperto", dark)
    T = lambda n, t, w, h, bg, fg, **kw: A.put(n, L.scritta(t, w, h, (*bg, 255), (*fg, 255), **kw))
    T("ga", "SVOLAZZA AVIAZIONE GENERALE", 820, 96, (238, 239, 240), (40, 64, 140))
    T("dogana", "ARRIVI (FORSE)  ·  DOGANINA", 800, 90, (70, 150, 100), (250, 250, 246))
    T("scuola", "Scuola di Volo e di Atterraggio", 860, 90, (238, 238, 234), (170, 40, 40))
    T("hangar1", "ALI DEL LAGHETTO", 820, 70, (92, 98, 110), (240, 241, 242))
    T("hangar2", "JET-LAGO  Private Aviation", 980, 64, (92, 98, 110), (240, 241, 242))
    T("hangar3", "ELI-TICCHIO", 820, 70, (92, 98, 110), (246, 214, 92))
    T("c_pista", "19-01", 240, 76, (200, 34, 36), (250, 250, 248))
    T("c_m", "M", 240, 76, (22, 22, 24), (246, 206, 40), border=(246, 206, 40))
    T("c_n", "N", 240, 76, (22, 22, 24), (246, 206, 40), border=(246, 206, 40))
    T("c_vie", "← APRON", 240, 76, (246, 206, 40), (22, 22, 24))
    r = Image.new("RGBA", (300, 240), (110, 132, 116, 0))
    q = ImageDraw.Draw(r)
    for x in range(-240, 300, 20):
        q.line([(x, 0), (x + 240, 240)], fill=(110, 132, 116, 255), width=3)
        q.line([(x + 240, 0), (x, 240)], fill=(110, 132, 116, 255), width=3)
    A.put("rete", r)
    return L.files_of(A, rng), A
