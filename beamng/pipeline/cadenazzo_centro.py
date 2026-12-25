"""Cadenazzo by hand, middle part: the blocks before the Centro roundabout, the roundabout's island with the giant
flowers, the car showroom and the glass building behind it (cadenazzo.py). Every company name is a parody."""
import math

import cadenazzo_kit as k
import case_kit as ck
import numpy as np
import stazioni_kit as sk
from cadenazzo_kit import (
    CUT,
    INTER_B,
    LEAF,
    METAL,
    PLASTER,
    Side,
    awning,
    balcony,
    bx,
    ccw,
    chimney,
    facing,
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
from stazioni_kit import WHITE
from cadenazzo_ovest import comuni, totem
from PIL import Image, ImageDraw, ImageFilter
from shapely.geometry import Point, Polygon, box

C = (661.0, 26.0)            # the middle of the roundabout


def palazzo_arancio(m, d, A, z):
    """The orange-brown block of five storeys with green and white parapets, and the low bank before it."""
    g = z(555, 21.5)
    P = sk.box_outline(544.2, 565.4, -11.8, 11.6)
    n, h = 5, 2.95
    zt = g + n * h + 0.7
    i, iw, ie = facing(P, "N"), facing(P, "W"), facing(P, "E")
    col = (206, 122, 66)
    op = {i: [q for f in range(1, n) for q in ([(rect(3.0, g + h * f + 0.15, 2.4, 2.2), "gi_pf"), (rect(7.3, g + h * f + 0.95, 1.5, 1.4), "gi_a"), (rect(10.6, g + h * f + 0.95, 0.9, 1.4), "gi_b"),
                                                (rect(13.9, g + h * f + 0.95, 1.5, 1.4), "gi_c"), (rect(18.2, g + h * f + 0.15, 2.4, 2.2), "gi_pf")])]}
    for s in (iw, ie):
        op[s] = [q for f in range(n) for q in ([(rect(3.2, g + h * f + 0.95, 1.5, 1.4), "gi_a"), (rect(8.6, g + h * f + 0.15, 2.4, 2.2), "gi_pf"), (rect(14.8, g + h * f + 0.15, 2.4, 2.2), "gi_pf"),
                                                (rect(20.2, g + h * f + 0.95, 1.5, 1.4), ["gi_b", "gi_a"][f % 2])])]
    S = house(m, d, A, P, g - 3.0, zt, col, op, auto=lambda s, j: [q for f in range(n) for q in row(s.L, 5, g + h * f + 0.95, 1.5, 1.4, "gi_a")], plinth=(g + 0.4, (132, 120, 108)))
    for f in range(1, n):
        zz = g + h * f + 0.1
        c = (84, 128, 92) if f % 2 else (236, 234, 226)
        for a, b in ((0.9, 5.3), (16.0, 20.4)):
            balcony(m, d, A, S[i], a, b, zz, 1.35, 1.0, panel=c, side_walls=True)
            if f in (2, 4):
                awning(d, S[i], a + 0.15, b - 0.15, zz + 2.55, 1.5, 0.75, (226, 112, 44))
        for s in (S[iw], S[ie]):
            balcony(m, d, A, s, 6.6, 16.9, zz, 1.3, 1.0, panel=c)
            if f in (3, 4):
                awning(d, s, 12.6, 16.8, zz + 2.55, 1.45, 0.75, (226, 112, 44))
        for s in S:
            s.box(d, 0, s.L, zz - 0.18, zz - 0.02, pl((226, 208, 186)), 0.025)
    flat(m, P, zt, 0.45, (224, 206, 184))
    m.box(PLASTER, 551, 557, -4, 2, zt, zt + 2.3, pl((226, 208, 186)), 4.0, skip=("-z",))
    flat(m, sk.box_outline(551, 557, -4, 2), zt + 2.3, 0.0)
    # the bank
    Q = sk.box_outline(545.0, 565.4, 11.6, 19.4)
    i = facing(Q, "N")
    S = house(m, d, A, Q, g - 3.0, g + 3.8, (244, 244, 240), {i: [*row(20.4, 6, g + 0.1, 2.3, 2.75, "vet_scura", 0.6, 14.6), (rect(16.6, g + 0.05, 2.2, 2.8), "porta_vetro")],
                                                             facing(Q, "W"): row(7.8, 2, g + 0.6, 2.4, 2.1, "vet_scura"), facing(Q, "E"): row(7.8, 2, g + 0.6, 2.4, 2.1, "vet_scura")})
    flat(m, Q, g + 3.8, over=0.55, slab=0.38, edge=(248, 248, 246), roof=(150, 150, 146))
    flat_sign(m, d, A, S[i], 6.4, g + 2.98, 6.6, 0.72, "raffaisen", 0.1)
    p = (569.2, 24.2)
    zp = z(*p)
    m.tube(METAL, [m.F.W(*p, zp - 0.2), m.F.W(*p, zp + 5.0)], 0.07, (214, 216, 218), 8)
    sk.two_faced(m, d, A, "raffa_palo", p[0], p[1], zp + 3.7, 1.3, 1.3, th=0.16, col=(248, 248, 246))
    rng = np.random.default_rng(8)
    k.shrubs(m, [(546.0 + 1.5 * j, 21.0 + 0.3 * rng.random()) for j in range(5)], z, rng, 0.55)


def casa_beige(m, d, A, z):
    g = z(575, 22.4)
    B = (226, 206, 168)
    P = sk.box_outline(570.4, 581.4, 9.9, 20.9)
    i = facing(P, "N")
    win = lambda L, n=3: [*row(L, n, g + 0.95, 1.0, 1.45, ["pe_a", "pe_a", "pe_b"]), *row(L, n, g + 3.9, 1.0, 1.45, ["pe_b", "pe_a", "pe_a"])]
    op = {i: [(rect(2.0, g + 0.95, 1.0, 1.45), "pe_a"), (rect(5.5, g + 0.05, 1.2, 2.3), "porta_l"), (rect(9.0, g + 0.95, 1.0, 1.45), "pe_a"),
              (rect(2.0, g + 3.9, 1.0, 1.45), "pe_a"), (rect(5.5, g + 3.15, 1.2, 2.2), "pe_a"), (rect(9.0, g + 3.9, 1.0, 1.45), "pe_b")]}
    S = house(m, d, A, P, g - 2.5, g + 6.0, B, op, auto=lambda s, j: win(s.L), plinth=(g + 0.5, (150, 138, 122)), frame=((242, 232, 210), 0.12))
    persiane_aperte(d, A, S, op, win, g)
    balcony(m, d, A, S[i], 3.9, 7.1, g + 3.1, 1.0, 0.95, panel=(96, 64, 48), rail=True)
    tile_roof(m, d, P, g + 6.0, g + 8.8, (128, 88, 66), over=0.85, kind="hip", trim=(112, 78, 56))
    chimney(m, 578.0, 13.0, g + 7.0, g + 9.5)
    Q = sk.box_outline(581.4, 586.4, 9.7, 16.0)
    house(m, d, A, Q, g - 2.5, g + 2.8, B, {facing(Q, "N"): [(rect(2.5, g + 0.05, 2.7, 2.2), "tapp")]}, plinth=(g + 0.3, (150, 138, 122)))
    flat(m, Q, g + 2.8, over=0.3, slab=0.2, edge=(236, 226, 204))
    k.car(m, d, A, 590.6, 13.0, z(590.6, 13), 2, (178, 182, 186))
    k.car(m, d, A, 593.6, 13.2, z(593.6, 13), 182, (28, 52, 104))


def persiane_aperte(d, A, S, op, win, g):
    """The open shutters beside the windows that show glass ('pe_a')."""
    for j, s in enumerate(S):
        for o, c in op.get(j) or win(s.L):
            if c == "pe_a":
                a, zz, b, zt = o.bounds
                for x in (a - 0.3, b + 0.3):
                    s.box(d, x - 0.26, x + 0.26, zz, zt, (108, 66, 44), 0.09, 0.03, METAL)
                    s.fill(d, A, "persiana", box(x - 0.25, zz + 0.01, x + 0.25, zt - 0.01), 0.1)


def palazzi_triangoli(m, d, A, z):
    """The white blocks with the great red and blue triangles over the white ground floor with the chemist."""
    g = z(618, 9)
    B = [(599.6, 7.0), (599.4, -18.7), (631.6, -21.0), (632.2, -13.2), (637.2, -11.2), (637.9, 4.4)]
    W = (242, 243, 242)
    S0 = sides(B)
    i = facing(B, "N")
    ie, iw = facing(B, "E"), facing(B, "W")
    L = S0[i].L
    op = {i: [*row(L, 9, g + 0.1, 2.9, 2.75, ["vet_scura", "fa_vet", "vet_scura"], 0.8, 30.2), (rect(32.4, g + 0.05, 2.4, 2.8), "porta_vetro"), (rect(36.0, g + 0.1, 2.6, 2.75), "fa_vet")],
          ie: row(S0[ie].L, 4, g + 0.1, 2.8, 2.75, ["fa_vet", "vet_scura"]), iw: row(S0[iw].L, 5, g + 0.8, 2.2, 1.7, "gi_c")}
    S = house(m, d, A, B, g - 3.5, g + 4.0, W, op, auto=lambda s, j: row(s.L, max(1, int(s.L / 5)), g + 0.9, 1.8, 1.5, "gi_b"))
    flat(m, B, g + 4.0, 0.55, W, roof=(150, 148, 142))
    flat_sign(m, d, A, S[i], 8.2, g + 3.05, 8.6, 0.8, "farmacia", 0.12, (28, 128, 74))
    flat_sign(m, d, A, S[i], 24.0, g + 3.05, 7.0, 0.8, "chicco_banda", 0.12, (190, 28, 34))
    # the cross of the chemist
    e = S[i].uv(1.0, 0.9)
    for c, w, h in (((40, 176, 96), 1.0, 0.32), ((40, 176, 96), 0.32, 1.0)):
        m.box(METAL, e[0] - 0.07, e[0] + 0.07, e[1] - w / 2, e[1] + w / 2, g + 4.3 - h / 2, g + 4.3 + h / 2, c)
    n, h = 5, 2.9
    for t, (u0, u1, tri) in enumerate(((600.4, 615.6, "tri_blu"), (620.6, 636.2, "tri_rosso"))):
        P = sk.box_outline(u0, u1, -18.4 if t == 0 else -10.8, 1.2)
        zb = g + 4.0
        zt = zb + n * h + 0.7
        i, iw, ie = facing(P, "N"), facing(P, "W"), facing(P, "E")
        w = u1 - u0
        op = {i: [q for f in range(n) for q in ((rect(w - 2.4, zb + h * f + 0.15, 2.5, 2.2), "gi_pf"), (rect(w - 6.0, zb + h * f + 0.95, 1.4, 1.35), ["gi_a", "gi_b", "gi_c"][f % 3]))]}
        for s in (iw, ie):
            D = 19.6 if t == 0 else 12.0
            op[s] = [q for f in range(n) for q in ((rect(D * 0.24, zb + h * f + 0.95, 1.5, 1.35), ["gi_b", "gi_a"][f % 2]), (rect(D * 0.62, zb + h * f + 0.15, 2.4, 2.2), "gi_pf"), (rect(D * 0.87, zb + h * f + 0.95, 1.2, 1.35), "gi_a"))]
        S = house(m, d, A, P, zb - 0.2, zt, W, op, auto=lambda s, j: [q for f in range(n) for q in row(s.L, 4, zb + h * f + 0.95, 1.5, 1.35, "gi_a")])
        # the picture: triangles from the ground floor to the top, over the closed part of the front
        a, b = 0.3, w - 7.2
        T = [((214, 30, 38), [(a, zb + 0.6), (b, zb + 0.6), (a, zt - 1.0)]), ((26, 76, 158), [(b, zb + 1.7), (b, zt - 0.4), (a + 0.7, zt - 0.4)])]
        if t:
            T = [((26, 76, 158), T[0][1]), ((214, 30, 38), T[1][1])]
        for c, q in T:
            S[i].panel(d, PLASTER, Polygon(q), pl(c), 0.03)
        S[i].fill(d, A, "lettera_b", box(b - 2.6, zt - 3.6, b - 0.5, zt - 0.9), 0.045, CUT)
        for f in range(n):
            zz = zb + h * f + 0.1
            balcony(m, d, A, S[i], w - 4.4, w - 0.1, zz, 1.3, 1.0, panel=(226, 228, 228), side_walls=True)
            for s in (S[iw], S[ie]):
                balcony(m, d, A, s, D * 0.46, D * 0.78, zz, 1.25, 1.0, panel=(226, 228, 228))
                if f % 2:
                    awning(d, s, D * 0.47, D * 0.77, zz + 2.5, 1.4, 0.7, (212, 214, 216))
        flat(m, P, zt, 0.45, W)
    # the stone garden and the car park along the pavement
    rng = np.random.default_rng(70)
    for j in range(12):
        u, v = 601.5 + 2.3 * j + rng.uniform(-0.5, 0.5), 25.5 - 0.085 * j + rng.uniform(-0.35, 0.35)
        zz = z(u, v)
        if j % 3 == 0:
            r = rng.uniform(0.22, 0.38)
            m.blob("mp_kit_sasso", m.F.W(u, v, zz + r * 0.3), (r * 1.2, r, r * 0.9), (150, 148, 142), rng, k=6)
        else:
            k.shrubs(m, [(u, v)], z, rng, 0.3, ((92, 112, 60), (120, 62, 58), (70, 100, 52))[j % 3])
    k.bins(m, 597.0, 24.4, z(598, 24), n=2)
    totem(m, d, A, 640.6, 14.6, z(640.6, 14.6), 1.5, 4.6, "chicco_totem", (236, 236, 232), heading=95)
    for j, c in enumerate(((186, 28, 32), (232, 234, 236), (44, 46, 50), (120, 128, 136))):
        k.car(m, d, A, 604.4 + 5.2 * j, 16.2, z(604.4 + 5.2 * j, 16.2), 2 if j % 2 else 182, c)


def casa_rosa(m, d, A, z):
    """The pink house behind the tall hedge south of the roundabout."""
    g = z(665, -6.8)
    P = [(658.4, -18.6), (670.6, -19.4), (671.3, -9.4), (659.0, -8.4)]
    i = facing(P, "N")
    pink = (232, 176, 164)
    win = lambda L, n=4: [*row(L, n, g + 0.95, 1.0, 1.4, ["pe_a", "pe_b"]), *row(L, n, g + 3.8, 1.0, 1.4, ["pe_a", "pe_a", "pe_b"])]
    op = {i: win(12.2)}
    S = house(m, d, A, P, g - 3.0, g + 6.0, pink, op, auto=lambda s, j: win(s.L, 3), plinth=(g + 0.45, (150, 136, 128)), frame=((244, 232, 222), 0.12))
    persiane_aperte(d, A, S, op, lambda L: win(L, 3), g)
    tile_roof(m, d, P, g + 6.0, g + 8.6, (142, 86, 66), over=0.8, kind="hip", trim=(120, 84, 62))
    chimney(m, 667.5, -15.0, g + 7.0, g + 9.3)
    rng = np.random.default_rng(75)
    k.hedge(m, [(655.6, 5.6), (663.0, 2.6), (676.0, -4.6)], z, 2.3, rng, 1.2, (48, 78, 40))


# ------------------------------------------------------------------ the showroom and the glass building
def concessionaria(m, d, A, z):
    """The low showroom with the rounded nose towards the roundabout: glass, wood and silver louvres under a silver fascia."""
    # its outline with the nose rounded: north front, nose, Via Monte Ceneri side
    nose = Point(691.2, 12.4)
    arc = [(nose.x + 5.0 * math.cos(t), nose.y + 5.0 * math.sin(t)) for t in np.linspace(math.radians(93), math.radians(232), 10)]
    P = ccw([(716.2, 18.0), *arc, (718.6, -13.4), (725.8, -3.4), (717.0, 12.6)])
    g = z(700, 19.5) + 0.05
    zf, zt = g + 3.7, g + 5.3
    S = sides(P)
    op = {}
    glass_ = [j for j, s in enumerate(S) if s.n[1] > 0.5 or s.n[0] < -0.3 or s.L < 2.5]
    for j in glass_:
        n = max(1, int(round(S[j].L / 2.6)))
        w = S[j].L / n
        op[j] = [(rect((q + 0.5) * w, g + 0.06, w - (0.12 if S[j].L > 2.5 else 0.03), 3.55), "auto_vet%d" % ((q + j) % 3)) for q in range(n)]
    house(m, d, A, P, g - 3.6, zf, (70, 73, 78), op, auto=lambda s, j: row(s.L, max(1, int(s.L / 4)), g + 1.0, 2.4, 1.6, "vet_scura"), reveal=0.1)
    # the fascia stands out of the glass; louvres of wood and silver along Via Monte Ceneri
    Q = ccw(Polygon(P).buffer(1.1, join_style="round", quad_segs=4).simplify(0.05).exterior.coords[:-1])
    m.ring(METAL, Q, zf, zt, (204, 208, 212))
    m.poly_flat(METAL, Q, zf, False, (222, 224, 224))
    m.flat_roof(Q, zt, (146, 146, 142), parapet=0.0)
    for s in sides(Q):
        for h_ in (0.0, 0.52, 1.05):
            s.box(d, -0.02, s.L + 0.02, zf + h_, zf + h_ + 0.05, (160, 165, 170), 0.03, 0.0, METAL)
        if s.L > 8 and s.n[0] < -0.3:
            for j in range(9):
                c = (154, 108, 70) if j % 3 else (206, 210, 212)
                s.box(m, 1.0, s.L - 0.6, zf - 0.12 + 0.19 * j, zf - 0.02 + 0.19 * j, c, 0.32, 0.12, METAL)
            for x in np.arange(1.4, s.L - 1, 3.0):
                s.box(d, x, x + 0.08, zf - 0.2, zt + 0.1, (90, 94, 98), 0.12, 0.0, METAL)
            letters3d(d, A, s, s.L * 0.42, zf + 0.35, 7.6, 0.95, "tarciso_l", 0.36)
        if s.L > 15 and s.n[1] > 0.9:
            letters3d(d, A, s, 21.0, zf + 0.3, 9.0, 1.1, "tarciso_l", 0.1)
            letters3d(d, A, s, 6.0, zf + 0.28, 6.4, 0.9, "marche", 0.1)
    # the round sign on the nose
    a = math.radians(160)
    c = np.array([nose.x, nose.y]) + 6.15 * np.array([math.cos(a), math.sin(a)])
    s = Side(c + 1.5 * np.array([math.cos(a + math.pi / 2), math.sin(a + math.pi / 2)]), c + 1.5 * np.array([math.cos(a - math.pi / 2), math.sin(a - math.pi / 2)]))
    s = s if s.n @ np.array([math.cos(a), math.sin(a)]) > 0 else Side(s.b, s.a)
    bx(m, s, 0.0, 3.0, zf + 0.12, zf + 2.9, (24, 26, 30), 0.08, -0.08)
    s.fill(d, A, "cinquanta", box(0.05, zf + 0.17, 2.95, zf + 2.85), 0.095)
    # cars behind the road's edge, white pylons of the makes
    for j, (c, low) in enumerate((((200, 30, 34), True), ((236, 120, 26), True), ((232, 234, 236), False), ((40, 44, 52), True), ((26, 92, 60), True), ((176, 180, 184), False))):
        u = 695.0 + 4.1 * j
        k.car(m, d, A, u, 21.3 - 0.05 * j, z(u, 21.3), 325, c, low=low)
    for (u, v), cell in (((685.6, 21.2), "astor"), ((722.0, 23.0), "mclaven")):
        totem(m, d, A, u, v, z(u, v), 1.25, 5.0, cell, (244, 245, 246), foot=0.25, th=0.3, heading=95)


def palazzo_vetro(m, d, A, z):
    """Three storeys of glass with grey bands under a curved roof that hangs over on trusses."""
    P = ccw([(726.1, 17.2), (751.0, -20.6), (767.6, -20.9), (743.2, 17.4)])
    g = z(745, 19.5)
    S = sides(P)
    n, h = 3, 3.7
    zt = g + n * h
    op = {}
    for j, s in enumerate(S):
        c = max(1, int(round(s.L / 2.9)))
        w = s.L / c
        op[j] = [(rect((q + 0.5) * w, g + h * f + (0.15 if f == 0 else 0.62), w - 0.1, h - (0.75 if f == 0 else 1.05)), f"vetro{(q * 3 + f + j) % 4}") for f in range(n) for q in range(c)]
    S = house(m, d, A, P, g - 4.5, zt, (150, 155, 160), op, reveal=0.07)
    for s in S:
        for f in range(1, n + 1):
            s.box(m, -0.1, s.L + 0.1, g + h * f - 0.42, g + h * f + 0.5 * (f < n), (170, 175, 180), 0.12, 0.0, METAL)
        c = max(1, int(round(s.L / 2.9)))
        for q in range(c + 1):
            s.box(d, q * s.L / c - 0.045, q * s.L / c + 0.045, g, zt, (92, 97, 102), 0.06, -0.06, METAL)
    # the curved roof, along the length: a barrel over trusses
    a, b = np.array([734.6, 17.3]), np.array([759.3, -20.7])
    t = (b - a) / np.hypot(*(b - a))
    nn = np.array([-t[1], t[0]])
    L, R = float(np.hypot(*(b - a))), 9.6
    W = lambda x, y, zz: (*(a + x * t + y * nn), zz)
    ys = np.linspace(-R, R, 13)
    zr = lambda y: zt + 0.7 + 2.3 * (1 - (y / R) ** 2)
    for y0, y1 in zip(ys[:-1], ys[1:]):
        k_ = (zr(y1) - zr(y0)) / (y1 - y0)
        up = (*(-k_ * nn), 1.0)
        m.face(METAL, W(-1.8, y0, zr(y0)), W(L + 1.8, y0, zr(y0)), W(L + 1.8, y1, zr(y1)), W(-1.8, y1, zr(y1)), up, (186, 191, 195))
        m.face(METAL, W(-1.8, y0, zr(y0) - 0.22), W(L + 1.8, y0, zr(y0) - 0.22), W(L + 1.8, y1, zr(y1) - 0.22), W(-1.8, y1, zr(y1) - 0.22), tuple(-np.array(up)), (208, 210, 210))
        for x, q in ((-1.8, -1), (L + 1.8, 1)):
            m.face(METAL, W(x, y0, zr(y0) - 0.22), W(x, y1, zr(y1) - 0.22), W(x, y1, zr(y1)), W(x, y0, zr(y0)), (*(q * t), 0), (128, 134, 140))
        for x, q in ((0.0, -1), (L, 1)):                      # glass under the barrel at both ends
            if abs(y0) < 8.3 and abs(y1) < 8.9:
                m.face(METAL, W(x, y0, zt), W(x, y1, zt), W(x, y1, zr(y1) - 0.2), W(x, y0, zr(y0) - 0.2), (*(q * t), 0), (62, 74, 84))
    for x in (-1.5, *np.linspace(3.0, L - 3.0, 7), L + 1.5):
        q = [m.F.W(*W(x, y, zr(y) - 0.3)) for y in ys]
        m.tube(METAL, q, 0.07, (120, 126, 132), 5)
        m.tube(METAL, [m.F.W(*W(x, -R + 0.6, zt + 0.35)), m.F.W(*W(x, R - 0.6, zt + 0.35))], 0.06, (120, 126, 132), 5)
        for j, y in enumerate(ys[1:-1]):
            m.tube(METAL, [m.F.W(*W(x, y, zr(y) - 0.3)), m.F.W(*W(x, y + (1.6 if j < 5 else -1.6) * (abs(y) > 0.1), zt + 0.35))], 0.035, (120, 126, 132), 4)
    s = max(S, key=lambda q: (q.n[1] > 0.8) * q.L)
    flat_sign(m, d, A, s, s.L / 2, g + h - 0.36, 7.5, 0.8, "carrozz", 0.2, (222, 226, 228))


# ------------------------------------------------------------------ the island of the roundabout
def isola(m, d, A, z):
    """Mown grass, lavender and sage, an agave, the letters ISOLE DI BRISSAGO and three giant flowers."""
    W = m.F.W
    cu, cv = C
    rng = np.random.default_rng(1885)
    H = lambda r: 0.55 * (1 - (r / 6.9) ** 2)                # a low mound over the island's grass
    low = min(z(cu + 6.6 * math.cos(t), cv + 6.6 * math.sin(t)) for t in np.linspace(0, 6.28, 9))
    zz = lambda u, v: max(low, z(u, v)) + max(0.0, H(math.hypot(u - cu, v - cv)))
    th = np.linspace(0, 2 * math.pi, 33)
    rs = (0.0, 2.2, 4.4, 6.0, 6.9, 7.3)
    pt = lambda r, t: (cu + r * math.cos(t), cv + r * math.sin(t))
    for r0, r1 in zip(rs[:-1], rs[1:]):
        for t0, t1 in zip(th[:-1], th[1:]):
            q = [(*pt(r, t), zz(*pt(r, t)) - (0.3 if r > 7 else 0)) for r, t in ((r0, t0), (r1, t0), (r1, t1), (r0, t1))]
            c = (86, 118, 52) if r0 >= 4.4 else (98, 84, 62)
            m.face(LEAF, *q, (0, 0, 1), c, 1.0)
    # the beds: lavender, sage, white stones, an agave
    for _ in range(120):
        r, t = 4.3 * math.sqrt(rng.random()), rng.uniform(0, 6.28)
        u, v = pt(r, t)
        c = ((128, 108, 168), (124, 140, 112), (112, 92, 156), (150, 158, 124))[int(rng.integers(0, 4))]
        q = rng.uniform(0.2, 0.38)
        m.blob(LEAF, W(u, v, zz(u, v) + q * 0.6), (q, q, q * 1.1), c, rng, k=5)
    for u, v, r in ((cu - 2.9, cv - 3.2, 1.0), (cu + 3.4, cv + 2.4, 0.85), (cu + 1.8, cv - 3.7, 0.75)):
        for i in range(15):
            t, q = 2 * math.pi * i / 15 + rng.uniform(-0.1, 0.1), rng.uniform(0.75, 1.1) * r
            e = np.array([math.cos(t), math.sin(t)])
            o = np.array([-e[1], e[0]]) * 0.09
            b = zz(u, v)
            up = 0.55 + 0.5 * (i % 3) / 2
            tip = (u + e[0] * q, v + e[1] * q, b + q * up)
            for f in (1, -1):
                m.tri(METAL, [W(u + o[0], v + o[1], b), W(u - o[0], v - o[1], b), W(*tip)], (-e[0] * f, -e[1] * f, 0.8 * f), [(0, 0)] * 3, (118, 146, 126))
    tulipano(m, W, cu + 0.3, cv + 0.2, zz(cu, cv), 5.6)
    fiore_lilla(m, W, cu - 2.6, cv + 1.7, zz(cu - 2.6, cv + 1.7), 4.0)
    rosa(m, W, cu + 2.5, cv - 1.4, zz(cu + 2.5, cv - 1.4), 3.0)
    # the letters on both halves of the island, for the drivers from the west and from the east
    for a0, txt in ((math.radians(205), "ISOLE DI BRISSAGO"), (math.radians(25), "ISOLE DI BRISSAGO")):
        R, n = 5.35, len(txt)
        for i, ch in enumerate(txt):
            if ch == " ":
                continue
            t = a0 + (i - (n - 1) / 2) * 0.108
            p = np.array(pt(R, t))
            o = np.array([math.cos(t), math.sin(t)])
            e = np.array([-o[1], o[0]])
            s = Side(p - e * 0.26, p + e * 0.26)
            s = s if s.n @ o > 0 else Side(s.b, s.a)
            b = zz(*p)
            for q in (0.0, 0.05, 0.1):
                s.fill(d, A, f"L_{ch}", box(0.0, b - 0.02, 0.52, b + 0.72), q, CUT, WHITE if q == 0.1 else (150, 152, 152))
            r = Side(s.b, s.a)
            r.fill(d, A, "L_retro", box(0.05, b, 0.47, b + 0.1), 0.0, CUT)


def _petal(m, W, base, tip, width, curl, col, n=6):
    """A petal: a curved leaf from base to tip, `width` wide, bulging outwards by curl."""
    base, tip = np.asarray(base, float), np.asarray(tip, float)
    ax = tip - base
    out = np.array([ax[0], ax[1], 0.0])
    o = out / max(np.linalg.norm(out), 1e-6) if np.linalg.norm(out) > 1e-3 else np.array([1.0, 0, 0])
    sd = np.cross([0, 0, 1.0], o)
    R = []
    for i in range(n + 1):
        f = i / n
        c = base + ax * f + o * curl * math.sin(math.pi * f)
        w = width / 2 * math.sin(math.pi * min(1.0, 0.18 + 0.82 * f)) ** 0.7 if i < n else 0.02
        R.append([c - sd * w - o * w * 0.35, c + o * w * 0.12, c + sd * w - o * w * 0.35])
    for i in range(n):
        for j in range(2):
            q = [R[i][j], R[i][j + 1], R[i + 1][j + 1], R[i + 1][j]]
            nn = np.cross(q[1] - q[0], q[3] - q[0])
            if np.linalg.norm(nn) < 1e-9:
                continue
            nn = nn if nn @ (o + [0, 0, 0.05]) > 0 else -nn
            k_ = 0.86 + 0.14 * i / n
            c = tuple(int(v * k_) for v in col)
            P = [W(*x) for x in q]
            m.quad(METAL, P, nn, [(0, 0)] * 4, c)
            m.quad(METAL, P, -nn, [(0, 0)] * 4, tuple(int(v * 0.72) for v in c))


def _stelo(m, W, u, v, z, h, r, lean, leaves):
    P = [(u + lean[0] * f * f, v + lean[1] * f * f, z + h * f) for f in np.linspace(0, 1, 7)]
    m.tube(METAL, [W(*p) for p in P], r, (66, 128, 58), 8)
    for f, a, L in leaves:
        p = np.array(P[int(f * 6)])
        e = np.array([math.cos(a), math.sin(a), 0.0])
        _petal(m, W, p, p + e * L + [0, 0, L * 0.75], L * 0.34, L * 0.22, (78, 142, 66))
    return np.array(P[-1])


def tulipano(m, W, u, v, z, h):
    top = _stelo(m, W, u, v, z, h * 0.7, 0.075, (0.25, 0.1), ((0.17, 0.4, 1.7), (0.17, 3.4, 1.5), (0.34, 5.2, 1.3)))
    for ring, (r, c) in enumerate(((0.12, (222, 36, 40)), (0.16, (202, 24, 34)))):
        for i in range(3):
            a = 2 * math.pi * (i + 0.5 * ring) / 3
            e = np.array([math.cos(a), math.sin(a), 0])
            _petal(m, W, top + e * 0.05, top + e * r + [0, 0, h * 0.3], 1.0, 0.45, c, 8)


def fiore_lilla(m, W, u, v, z, h):
    top = _stelo(m, W, u, v, z, h * 0.86, 0.06, (-0.3, 0.1), ((0.17, 2.6, 1.2), (0.34, 5.6, 1.0)))
    for ring, (r, up, c) in enumerate(((1.0, 0.35, (176, 132, 206)), (0.75, 0.6, (196, 156, 220)))):
        for i in range(8):
            a = 2 * math.pi * (i + 0.5 * ring) / 8
            e = np.array([math.cos(a), math.sin(a), 0])
            _petal(m, W, top + e * 0.08, top + e * r + [0, 0, up], 0.55, 0.08, c, 5)
    m.blob(METAL, W(top[0], top[1], top[2] + 0.18), (0.26, 0.26, 0.24), (244, 204, 60), np.random.default_rng(3), k=6)


def rosa(m, W, u, v, z, h):
    top = _stelo(m, W, u, v, z, h * 0.72, 0.055, (0.15, -0.1), ((0.34, 1.0, 0.8), (0.5, 4.0, 0.7)))
    for ring, (n, r, w, cu) in enumerate(((3, 0.06, 0.42, 0.16), (4, 0.14, 0.52, 0.26), (5, 0.3, 0.56, 0.3))):
        for i in range(n):
            a = 2 * math.pi * (i + 0.37 * ring) / n
            e = np.array([math.cos(a), math.sin(a), 0])
            _petal(m, W, top + e * 0.04, top + e * r + [0, 0, h * (0.27 - 0.03 * ring)], w, cu, ((236, 110, 150), (228, 88, 134), (242, 134, 168))[ring], 5)


BUILDINGS = [
    ("Arancio", [(543.6, -12.4), (566.0, -12.4), (566.0, 19.9), (543.6, 19.9)], 201.0, 226.0, palazzo_arancio),
    ("Beige", [(569.4, 9.2), (587.2, 9.2), (587.2, 21.4), (569.4, 21.4)], 201.0, 218.0, casa_beige),
    ("Triangoli", [(598.4, -21.6), (638.4, -21.6), (638.4, 7.6), (598.4, 7.6)], 201.0, 228.0, palazzi_triangoli),
    ("Rosa", [(657.4, -20.0), (672.0, -20.0), (672.0, -7.8), (657.4, -7.8)], 202.0, 217.0, casa_rosa),
    ("Concessionaria", [(685.0, 14.0), (686.0, 12.2), (719.0, -13.9), (726.4, -3.3), (717.4, 12.8), (716.4, 18.4), (686.4, 17.2)], 203.0, 217.0, concessionaria),
    ("Vetro", [(725.4, 18.4), (738.0, -2.0), (751.0, -21.8), (768.2, -21.8), (769.6, -20.9), (743.6, 18.4)], 203.0, 224.0, palazzo_vetro),
    ("Isola", [(660.0, 25.0), (662.0, 25.0), (662.0, 27.0), (660.0, 27.0)], 230.0, 231.0, isola),
]


# ------------------------------------------------------------------ pictures
def textures():
    rng = np.random.default_rng(2612)
    A = ck.dr.Atlas(4096)
    k.segnali(A)
    comuni(A, rng)
    f = font
    A.put("persiana", sk.louvre(100, 145, (108, 66, 44), 7).crop((0, 0, 50, 145)))
    im = Image.new("RGBA", (120, 230), (92, 58, 40, 255))
    q = ImageDraw.Draw(im)
    for y0, y1 in ((14, 100), (116, 214)):
        q.rectangle([16, y0, 104, y1], outline=(62, 38, 26), width=5)
    A.put("porta_l", im)
    A.put("raffaisen", testo("RAFFAISEN", 760, 84, (246, 246, 244, 255), (196, 26, 36), 68, INTER_BL))
    im = Image.new("RGBA", (260, 260), (250, 250, 248, 255))
    q = ImageDraw.Draw(im)
    q.rectangle([20, 20, 240, 170], fill=(196, 26, 36))
    q.line([(70, 60), (190, 130)], fill=WHITE, width=16)
    q.line([(190, 60), (70, 130)], fill=WHITE, width=16)
    q.text((130, 214), "RAFFAISEN", font=f(INTER_BL, 38), fill=(196, 26, 36), anchor="mm")
    A.put("raffa_palo", im)
    im = testo("FARMACIA CENTRALINA", 1000, 92, (28, 128, 74, 255), WHITE, 66, INTER_BL)
    A.put("farmacia", im)
    A.put("chicco_banda", testo("CAFFÈ  CHICCO D'ORZO", 860, 96, (190, 28, 34, 255), (250, 214, 120), 62, INTER_BL))
    A.put("fa_vet", vetrina(300, 280, rng, (232, 234, 234), 2, posters=(((0.08, 0.3, 0.42, 0.85), (60, 140, 96)), ((0.58, 0.36, 0.92, 0.8), (190, 60, 60)))))
    A.put("lettera_b", testo("B", 200, 260, (0, 0, 0, 0), (250, 250, 250, 255), 270, INTER_BL))
    im = Image.new("RGBA", (300, 920), (246, 246, 242, 255))
    q = ImageDraw.Draw(im)
    q.rectangle([0, 0, 300, 260], fill=(190, 28, 34))
    q.ellipse([84, 24, 216, 156], fill=(110, 62, 30), outline=(250, 214, 120), width=8)
    q.text((150, 206), "Chicco\nd'Orzo", font=f(INTER_BL, 40), fill=(250, 214, 120), anchor="mm", align="center")
    for j, (t, c) in enumerate((("FARMACIA", (28, 128, 74)), ("RAFFAISEN", (196, 26, 36)), ("STUDIO MEDICO", (30, 76, 150)), ("PARRUCCHIERA", (120, 60, 120)))):
        q.rectangle([14, 280 + 156 * j, 286, 420 + 156 * j], fill=c)
        q.text((150, 350 + 156 * j), t, font=f(INTER_BL, 32), fill=WHITE, anchor="mm")
    A.put("chicco_totem", im)
    # the showroom
    for j in range(3):
        A.put(f"auto_vet{j}", _vetrina_auto(rng, j))
    A.put("tarciso_l", testo("TARCISO PASTINA", 1240, 150, (0, 0, 0, 0), (30, 32, 36, 255), 128, INTER_BL))
    A.put("marche", testo("ASTOR  ·  McLAVEN  ·  LOTTO", 1080, 130, (0, 0, 0, 0), (60, 64, 70, 255), 62, INTER_B))
    im = Image.new("RGBA", (300, 280), (24, 26, 30, 255))
    q = ImageDraw.Draw(im)
    q.text((150, 104), "50", font=f(INTER_BL, 170), fill=(222, 178, 82), anchor="mm")
    q.text((150, 214), "TARCISO\nPASTINA", font=f(INTER_BL, 38), fill=WHITE, anchor="mm", align="center")
    A.put("cinquanta", im)
    for n, t1, c in (("astor", "ASTOR\nMARTINO", (22, 92, 66)), ("mclaven", "McLaven", (240, 120, 24))):
        im = Image.new("RGBA", (250, 1000), (246, 247, 248, 255))
        q = ImageDraw.Draw(im)
        q.polygon([(20, 130), (125, 90), (230, 130), (125, 170)], fill=c)
        q.text((125, 280), t1, font=f(INTER_BL, 48 if n == "astor" else 54), fill=(30, 32, 36), anchor="mm", align="center")
        q.line([(30, 380), (220, 380)], fill=c, width=8)
        q.text((125, 900), "Tarciso\nPastina", font=f(INTER_B, 42), fill=(90, 94, 98), anchor="mm", align="center")
        A.put(n, im)
    for j in range(4):
        A.put(f"vetro{j}", ck.curtain_cell(290, 270, rng, (92, 97, 102), 2, base=((70, 92, 108), (84, 106, 120), (58, 78, 92), (96, 116, 126))[j], sky=64))
    A.put("carrozz", testo("CARROZZERIA  ·  VENDITA  ·  SERVIZIO", 1000, 104, (222, 226, 228, 255), (40, 44, 50), 50))
    for ch in sorted(set("ISOLEDIBRISSAGO")):
        A.put(f"L_{ch}", _lettera(ch))
    im = Image.new("RGBA", (40, 10), (150, 152, 152, 255))
    A.put("L_retro", im)
    lane_cells(A)
    return k.files_of(A, rng), A


def _lettera(ch, w=104, h=144):
    im = Image.new("RGBA", (400, 400), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((200, 200), ch, font=font(INTER_BL, 200), fill=(226, 228, 226, 255), anchor="mm")
    im = im.crop(im.getbbox())
    q = min(w / im.size[0], 1.0) if ch != "I" else 0.4
    im = im.resize((int(max(30, min(w, im.size[0] * h / im.size[1]))) if ch != "I" else 40, h))
    out = Image.new("RGBA", (w, h), (226, 228, 226, 0))
    out.paste(im, ((w - im.size[0]) // 2, 0), im)
    return out if q else im


def _vetrina_auto(rng, j):
    """The showroom's glass by day: the lights of the hall, and behind the reflections the dim shapes of the cars."""
    im = k.vetrina(260, 355, rng, (60, 64, 70), 1, inside=None, base=(50, 58, 66), sky=50)
    over = Image.new("RGBA", im.size)
    q = ImageDraw.Draw(over)
    for x in range(20 + 9 * j, 250, 60):
        q.rectangle([x, 34, x + 34, 38], fill=(226, 230, 226, 170))
    q.rectangle([6, 300, 254, 349], fill=(112, 114, 116, 120))
    c = ((116, 60, 62), (150, 152, 154), (66, 80, 104))[j]
    x = 26 * j - 40
    q.polygon([(x, 306), (x + 4, 276), (x + 60, 266), (x + 104, 240), (x + 176, 240), (x + 222, 268), (x + 262, 278), (x + 264, 306)], fill=(*c, 130))
    q.polygon([(x + 74, 265), (x + 108, 245), (x + 170, 245), (x + 204, 267)], fill=(30, 36, 42, 150))
    im = Image.alpha_composite(im.convert("RGBA"), over.filter(ImageFilter.GaussianBlur(1.6)))
    q = ImageDraw.Draw(im)
    q.line([(0, 90), (260, 90)], fill=(60, 64, 70), width=5)
    return im


def lane_cells(A):
    """The blue signs over the lanes and at the roundabout (Mapillary, August 2026)."""
    A.put("c_bellinzona", k.cartello_corsia(430, 280, [("num", ("E35", "2")), ("t", "Bellinzona")], "giu", 0.5))
    A.put("c_lugano", k.cartello_corsia(430, 280, [("num", ("2",)), ("t", "Lugano")], "giu", 0.5))
    im = Image.new("RGBA", (520, 600), (0, 80, 158, 255))                 # the advance sign with the ring
    q = ImageDraw.Draw(im)
    q.rectangle([5, 5, 514, 594], outline=WHITE, width=7)
    q.arc([170, 250, 350, 430], 0, 360, fill=WHITE, width=26)
    q.line([(260, 425), (260, 560)], fill=WHITE, width=34)
    q.line([(345, 340), (430, 340)], fill=WHITE, width=26)
    q.polygon([(424, 306), (424, 374), (478, 340)], fill=WHITE)
    q.line([(325, 405), (372, 452)], fill=WHITE, width=26)
    q.polygon([(396, 428), (350, 474), (412, 490)], fill=WHITE)
    x = k.pill(q, 40, 40, "E35", 54, (0, 130, 70))
    k.pill(q, x, 40, "2", 54, (0, 80, 158))
    q.text((40, 140), "Bellinzona", font=font(INTER_B, 66), fill=WHITE, anchor="lm")
    q.text((40, 214), "Lugano  ↘", font=font(INTER_B, 56), fill=WHITE, anchor="lm")
    A.put("preavviso", im)
    im = Image.new("RGBA", (560, 520), (0, 80, 158, 255))                 # the block on the east splitter
    q = ImageDraw.Draw(im)
    q.rectangle([4, 4, 555, 515], outline=WHITE, width=6)
    x = k.pill(q, 28, 24, "E35", 50, (0, 130, 70))
    k.pill(q, x, 24, "2", 50, (0, 80, 158))
    k.freccia(q, 500, 56, 60, "dx")
    for y, t, a in ((132, "Bellinzona", "dx"), (216, "Stazione  P+R", "dx"), (318, "Locarno", "sx"), (392, "Gambarogno", "sx")):
        q.text((28 if a == "dx" else 110, y), t, font=font(INTER_B, 56), fill=WHITE, anchor="lm")
        k.freccia(q, 500 if a == "dx" else 56, y, 60, a)
        if y in (216, 392):
            q.line([(4, y + 46), (555, y + 46)], fill=WHITE, width=5)
    q.rectangle([10, 442, 550, 510], fill=(120, 70, 34))
    q.text((280, 476), "Gran Tur della Svizzera", font=font(INTER_B, 38), fill=WHITE, anchor="mm")
    A.put("blocco_est", im)
    im = Image.new("RGBA", (460, 120), (0, 80, 158, 255))
    q = ImageDraw.Draw(im)
    q.rectangle([4, 4, 455, 115], outline=WHITE, width=5)
    q.text((36, 60), "Lugano", font=font(INTER_B, 74), fill=WHITE, anchor="lm")
    k.freccia(q, 396, 60, 84, "dx")
    A.put("fr_lugano", im)
    im = Image.new("RGBA", (420, 520), (0, 80, 158, 255))                 # the lane sign before Al Ponte
    q = ImageDraw.Draw(im)
    q.rectangle([4, 4, 415, 515], outline=WHITE, width=6)
    q.line([(210, 20), (210, 500)], fill=WHITE, width=4)
    k.freccia(q, 105, 130, 170, "su_sx")
    k.freccia(q, 315, 130, 170, "su")
    q.text((105, 300), "P+R", font=font(INTER_BL, 60), fill=WHITE, anchor="mm")
    q.text((105, 390), "Stazione", font=font(INTER_B, 38), fill=WHITE, anchor="mm")
    q.text((315, 300), "Bellin-\nzona", font=font(INTER_B, 46), fill=WHITE, anchor="mm", align="center")
    q.text((315, 420), "Giubiasco", font=font(INTER_B, 34), fill=WHITE, anchor="mm")
    A.put("corsie_ponte", im)
    im = Image.new("RGBA", (560, 420), (0, 80, 158, 255))                 # the pass sign at the Monte Ceneri exit
    q = ImageDraw.Draw(im)
    q.rectangle([4, 4, 555, 415], outline=WHITE, width=6)
    q.text((280, 64), "Passo", font=font(INTER_B, 56), fill=WHITE, anchor="mm")
    q.text((280, 136), "Monte Ceneri", font=font(INTER_B, 66), fill=WHITE, anchor="mm")
    q.rectangle([40, 196, 520, 390], fill=(18, 20, 22))
    for y, t in ((230, "aperto"), (292, "ouvert"), (354, "open")):
        q.text((280, y), t, font=font(INTER_B, 50), fill=(120, 240, 130), anchor="mm")
    A.put("passo", im)
