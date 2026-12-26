"""Melide by hand, the buildings round the miniature park (melide.py): its entrance (the blue house with the big sign, the
chalet, the low wings along the pond), the railway maintenance centre with its long canopy, the three brick houses and the
brown residence with the bar and the shop along the Cantonale, the park's sheds, the tennis house.

Outlines of OpenStreetMap, heights of the survey, facades from free photos (docs/melide_foto.md). Company names are parodies."""
import numpy as np
from PIL import Image, ImageDraw
from shapely.geometry import Polygon, box

import cadenazzo_kit as k
import case_kit as ck
from breno import Frame
from cadenazzo_kit import (INTER_B, METAL, PLASTER, Side, awning, bx, ccw, finestra, flat, flat_sign, font, house, pl, rect, row, sides, testo,
                           tile_roof, vetrina)
from case_kit import INTER_BL

ORIGIN = (6410.0, -4120.0)
FRAME = Frame(ORIGIN, (ORIGIN[0] + 1.0, ORIGIN[1]))
BLUE, WOODR, WOODD, BEAM = (206, 220, 228), (142, 74, 58), (92, 62, 50), (54, 48, 46)
RED = (190, 30, 58)


def loc(P):
    """Level coordinates to the frame's."""
    return [(round(x - ORIGIN[0], 3), round(y - ORIGIN[1], 3)) for x, y in P]


def longest(P, t):
    """The index of the longest side of the outline that looks towards t."""
    t = np.asarray(t, float) / np.hypot(*t)
    return int(np.argmax([s.L if s.n @ t > 0.85 else 0.0 for s in sides(P)]))


def metal_roof(m, P, z, col, over=0.6, th=0.22, edge=BEAM):
    """A low roof: a slab standing out of the walls, its top in sheet metal."""
    Q = ccw(Polygon(P).buffer(over, join_style="mitre").exterior.coords[:-1])
    m.ring(PLASTER, Q, z, z + th, pl(edge))
    m.poly_flat(PLASTER, Q, z, False, pl(tuple(min(255, c + 30) for c in edge)))
    m.poly_flat(METAL, Q, z + th, True, col)


def panels(m, a, b, w0, w1, z, rows):
    """Rows of solar panels flat on a roof, along a-b, between w0 and w1 to the left of it."""
    s = Side(a, b)
    st = (w1 - w0) / rows
    for i in range(rows):
        P = [m.F.W(*s.uv(q, -w), z) for q, w in ((0, w0 + i * st + 0.1), (s.L, w0 + i * st + 0.1), (s.L, w0 + (i + 1) * st - 0.1), (0, w0 + (i + 1) * st - 0.1))]
        m.quad("mp_kit_pv", P, (0, 0, 1), [(0, 0), (s.L / 1.7, 0), (s.L / 1.7, 1), (0, 1)], (255, 255, 255))


# ------------------------------------------------------------------ the entrance
BLU = loc([(6352.0, -4068.2), (6361.5, -4075.1), (6369.2, -4063.6), (6360.8, -4056.6)])
CHALET = loc([(6369.4, -4064.4), (6376.2, -4066.4), (6378.6, -4058.2), (6371.8, -4056.2)])
BOTTEGA = loc([(6361.9, -4075.4), (6358.2, -4081.4), (6362.8, -4085.0), (6374.4, -4070.4), (6375.3, -4065.6), (6369.6, -4063.6)])
BASSA = loc([(6376.2, -4066.0), (6375.2, -4069.4), (6376.0, -4074.1), (6382.8, -4079.1), (6389.4, -4070.1), (6394.8, -4068.0), (6393.4, -4063.1), (6391.5, -4062.1), (6381.0, -4054.7), (6377.4, -4058.4)])
ALA = loc([(6351.8, -4069.0), (6351.0, -4076.1), (6345.9, -4096.0), (6354.8, -4098.4), (6358.8, -4082.5), (6358.2, -4081.4), (6361.5, -4075.4)])


def ingresso_blu(m, d, A, z):
    """The blue-white house with the mascot sign and the painted train under it."""
    g, zt = 272.7, 279.1
    i = longest(BLU, (0.63, 0.77))
    o = longest(BLU, (-0.77, 0.63))
    L = sides(BLU)[o].L
    op = {i: [], o: [(rect(3.0, g + 0.1, 1.6, 2.5), "vet"), *row(L, 2, g + 1.0, 2.6, 1.4, "fin", 5.0, L), *row(L, 3, g + 4.2, 1.7, 1.3, "fin", 1, L - 1)]}
    S = house(m, d, A, BLU, g - 3, zt, BLUE, op, auto=lambda s, j: row(s.L, 3, g + 4.0, 2.4, 1.5, "fin_v"), plinth=(g + 0.35, (120, 120, 122)))
    s = S[i]
    s.fill(d, A, "murale", box(0.25, g + 0.05, s.L - 0.25, g + 2.95), 0.03)
    flat_sign(m, d, A, s, s.L / 2 + 0.9, g + 3.45, 5.7, 2.69, "insegna", 0.14, BEAM)
    for x in (0.08, s.L - 0.08, s.L / 2 - 2.1, s.L / 2 + 3.9):
        s.box(m, x - 0.09, x + 0.09, g - 0.2, zt, pl(BEAM), 0.1)
    for q in S:
        q.box(m, -0.1, q.L + 0.1, g + 3.02, g + 3.32, pl(BEAM), 0.22)
    for x in (1.4, s.L / 2 + 0.9, s.L - 1.0):
        s.box(m, x - 0.12, x + 0.12, zt - 0.28, zt - 0.08, (200, 202, 204), 0.6, 0.0, METAL)
    metal_roof(m, BLU, zt, (112, 106, 104), 0.45, 0.32)


def chalet(m, d, A, z):
    """The old black-brown timber chalet, its gable with the carved date to the car park."""
    g = 272.9
    S = sides(CHALET)
    i = longest(CHALET, (0.27, 0.96))
    x = S[i].L / 2
    op = {i: [(rect(x - 2.0, g + 0.15, 1.3, 2.3), "vet_g"), (rect(x + 1.2, g + 0.9, 1.5, 1.4), "vet_g"), (rect(x - 1.9, g + 3.55, 1.0, 1.05), "fin_c"), (rect(x + 1.9, g + 3.55, 1.0, 1.05), "fin_c")]}
    S = house(m, d, A, CHALET, g - 3, g + 4.6, WOODD, op, auto=lambda s, j: row(s.L, 2, g + 3.5, 1.0, 1.0, "fin_c"), plinth=(g + 0.5, (110, 106, 102)))
    s = S[i]
    for zz in np.arange(g + 0.7, g + 4.5, 0.34):
        for q in S:
            q.box(d, 0, q.L, zz, zz + 0.035, pl((58, 38, 30)), 0.02)
    s.box(m, -0.3, s.L + 0.3, g + 2.78, g + 2.98, pl(BEAM), 1.1)
    for a in np.arange(0.2, s.L - 0.2, 0.62):                     # the cantons' little flags along the beam
        s.fill(d, A, "bandierine", box(a, g + 2.35, a + 0.5, g + 2.78), 1.12)
    s.fill(d, A, "data", box(x - 0.5, g + 4.75, x + 0.5, g + 5.15), 0.03)
    tile_roof(m, d, CHALET, g + 4.6, g + 6.3, (120, 92, 78), 0.95, "u", "gable", WOODD, (70, 48, 40))


def bottega(m, d, A, z):
    """The low red-brown wing along the pond: shop windows, deck chairs' terrace, panels on the roof."""
    g = 273.0
    i = longest(BOTTEGA, (0.78, -0.62))
    L = sides(BOTTEGA)[i].L
    op = {i: [(rect(1.6, g + 0.95, 2.6, 1.35), "vet_l"), (rect(4.9, g + 0.95, 2.6, 1.35), "vet_l"), (rect(8.2, g + 0.05, 1.8, 2.35), "vet"), (rect(11.0, g + 0.05, 1.8, 2.35), "vet"),
              *([(rect(15.2, g + 0.95, 2.6, 1.35), "vet_l")] if L > 17.5 else [])]}
    S = house(m, d, A, BOTTEGA, g - 3, g + 2.95, WOODR, op, auto=lambda s, j: [], plinth=(g + 0.35, (122, 116, 110)))
    boards(d, S, g, g + 2.9)
    metal_roof(m, BOTTEGA, g + 2.95, (112, 98, 92), 0.7)
    s = S[i]
    panels(d, tuple(s.uv(0.6, -0.4)), tuple(s.uv(L - 1.2, -0.4)), 0.2, 5.6, g + 3.24, 4)
    # the brick-coloured pyramid over the passage
    Q = loc([(6370.4, -4068.0), (6375.0, -4068.6), (6375.6, -4064.0), (6371.0, -4063.4)])
    tile_roof(m, d, Q, g + 3.2, g + 5.3, (190, 128, 96), 0.5, "u", "hip", WOODR, (96, 62, 50))
    for x in np.arange(5.0, 8.0, 0.8):                            # deck chairs
        a = s.uv(x, 1.4)
        for q, c in ((0.0, (70, 120, 186)), (0.28, (236, 236, 232))):
            P = [d.F.W(a[0] + q * s.d[0] + o * s.n[0], a[1] + q * s.d[1] + o * s.n[1], g + h) for o, h in ((0, 0.95), (0.95, 0.32))]
            e = 0.28 * np.array([*s.d, 0.0])
            for sg in (1, -1):
                n = np.array([*s.n, 1.4]) * sg
                d.quad("mp_kit_tenda", [P[0], P[0] + e, P[1] + e, P[1]], n, [(0, 0)] * 4, c)


def boards(d, S, z0, z1, col=(104, 50, 40), step=0.3):
    """The joints of the horizontal boards."""
    for s in S:
        if s.L > 1.0:
            for zz in np.arange(z0 + 0.45, z1, step):
                s.box(d, 0, s.L, zz, zz + 0.03, pl(col), 0.012)


def bassa(m, d, A, z):
    """The low white building at the gate with the long banner standing on its roof."""
    g = 273.3
    i = longest(BASSA, (0.57, 0.82))
    j = longest(BASSA, (-0.6, -0.8))
    L = sides(BASSA)[i].L
    op = {i: [(rect(2.0, g + 0.95, 1.6, 1.4), "fin"), (rect(5.0, g + 0.95, 3.4, 1.5), "vet_l"), (rect(9.4, g + 0.05, 1.3, 2.3), "porta")],
          j: [(rect(1.6, g + 0.05, 1.5, 2.3), "vet"), (rect(4.4, g + 0.9, 2.2, 1.3), "vet_l")]}
    S = house(m, d, A, BASSA, g - 3, g + 3.0, (232, 234, 236), op, auto=lambda s, q: row(s.L, 1, g + 1.0, 1.4, 1.2, "fin") if s.L > 6 else [], plinth=(g + 0.3, (120, 120, 122)),
              zones=None)
    s = S[j]                                                        # the wood of the pond side
    s.box(m, 0, 1.0, g, g + 2.95, pl(WOODR), 0.03)
    s.fill(d, A, "cartellone", box(max(0.2, s.L - 5.2), g + 0.35, s.L - 0.6, g + 2.5), 0.05)
    metal_roof(m, BASSA, g + 3.0, (128, 108, 100), 0.7)
    s = S[i]
    panels(d, tuple(s.uv(1.0, -4.6)), tuple(s.uv(L - 1.5, -4.6)), 0.0, 6.0, g + 3.28, 3)
    a, b = L / 2 - 4.6, L / 2 + 4.6
    bx(m, s, a, b, g + 3.7, g + 5.45, (232, 232, 230), -0.5, -0.62, METAL)
    s.fill(d, A, "striscione", box(a + 0.05, g + 3.75, b - 0.05, g + 5.4), -0.485)
    for x in np.arange(a + 0.4, b, 1.9):
        bx(m, s, x - 0.04, x + 0.04, g + 3.2, g + 5.2, (120, 124, 128), -0.62, -0.7, METAL)
        P = s.uv(x, -0.7), s.uv(x, -1.9)
        d.tube(METAL, [d.F.W(*P[0], g + 5.0), d.F.W(*P[1], g + 3.25)], 0.025, (120, 124, 128), 4)
    # flags at the gate
    for x, cols in ((13.0, [(210, 30, 40), (250, 250, 248)]), (14.6, [(60, 100, 180), (210, 40, 50)]), (16.2, [(250, 250, 248), (210, 40, 50)])):
        p = s.uv(min(x, L + 2.5), 2.2)
        k.flag(m, d, p[0], p[1], g - 0.2, 8.0, cols, tuple(s.d))


def ala(m, d, A, z):
    """The long wing to the west: the restaurant in dark red boards under a brown metal roof."""
    g = 272.3
    i = longest(ALA, (0.97, -0.24))
    o = longest(ALA, (-0.97, 0.24))
    L, M = sides(ALA)[i].L, sides(ALA)[o].L
    op = {i: [*row(L, 4, g + 0.9, 2.4, 1.4, "vet_l", 0.8, L - 3.2), (rect(L - 2.0, g + 0.05, 1.5, 2.3), "vet")],
          o: [*row(M, 5, g + 1.0, 1.8, 1.3, "fin", 1.0, M - 1.0)]}
    S = house(m, d, A, ALA, g - 3, g + 3.1, WOODR, op, auto=lambda s, j: [], plinth=(g + 0.35, (122, 116, 110)))
    boards(d, S, g, g + 3.0)
    metal_roof(m, ALA, g + 3.1, (122, 104, 98), 0.75)
    m.box(PLASTER, -58.2, -57.4, 28.4, 29.2, g + 3.2, g + 4.3, pl((150, 146, 142)), 4.0)


# ------------------------------------------------------------------ the park's sheds
CAPANNA = loc([(6430.1, -4170.6), (6442.4, -4170.5), (6442.4, -4164.2), (6452.9, -4164.1), (6452.9, -4175.6), (6430.1, -4175.7)])
TETTO_O = loc([(6342.1, -4126.6), (6350.3, -4126.6), (6350.3, -4143.9), (6342.1, -4144.6)])
TETTO_S = loc([(6347.2, -4151.4), (6350.0, -4143.9), (6366.6, -4149.7), (6363.8, -4157.3)])
TENNIS = loc([(6469.8, -4165.1), (6468.4, -4170.2), (6467.1, -4175.6), (6487.5, -4180.9), (6490.3, -4170.1)])
CAMPO = loc([(6474.4, -4100.8), (6470.0, -4103.4), (6472.4, -4108.4), (6475.6, -4109.3), (6474.3, -4114.8), (6478.4, -4116.0), (6481.5, -4104.8), (6477.5, -4103.6)])


def capanna(m, d, A, z):
    """The wooden snack bar in the south."""
    g = 273.2
    i = longest(CAPANNA, (0, 1))
    L = sides(CAPANNA)[i].L
    op = {i: [(rect(1.0, g + 0.95, 2.6, 1.3), "vet_l"), (rect(4.4, g + 0.05, 1.7, 2.3), "vet"), *([(rect(L - 3.2, g + 0.95, 2.4, 1.3), "vet_l")] if L > 9.8 else [])]}
    S = house(m, d, A, CAPANNA, g - 3, g + 2.6, (150, 96, 66), op, auto=lambda s, j: row(s.L, 2, g + 1.0, 1.4, 1.1, "fin") if s.L > 9 else [], plinth=(g + 0.3, (120, 116, 110)))
    boards(d, S, g, g + 2.6, (112, 70, 48))
    metal_roof(m, CAPANNA, g + 2.6, (160, 162, 166), 0.6)


def tettoia(P, g, h):
    def draw(m, d, A, z):
        """An open roof of pale corrugated sheet on steel posts, picnic tables under it."""
        metal_roof(m, P, g + h, (214, 212, 206), 0.1, 0.16, (170, 172, 174))
        for s in sides(P):
            n = max(1, int(s.L / 4.2))
            for i in range(n):
                x = 0.25 + i * (s.L - 0.5) / n
                bx(m, s, x - 0.06, x + 0.06, g - 0.4, g + h, (150, 154, 158), -0.2, -0.32, METAL)
        c = np.array(Polygon(P).centroid.coords[0])
        e = Side(*max(((s.a, s.b) for s in sides(P)), key=lambda q: np.hypot(*(q[1] - q[0]))))
        for i in (-1.5, -0.5, 0.5, 1.5):
            for j in (-1, 1):
                p = c + e.d * i * 3.4 + e.n * j * 1.8
                q = Side(p - e.n * 0.9, p + e.n * 0.9)
                for o, w, h0 in ((-0.36, 0.72, 0.72), (-0.85, 0.28, 0.42), (0.57, 0.28, 0.42)):
                    bx(m, q, 0, 1.8, g + h0, g + h0 + 0.05, pl((168, 122, 82)), o + w, o, PLASTER)
                for x in (0.3, 1.45):
                    bx(m, q, x, x + 0.06, g, g + 0.72, pl((130, 92, 62)), 0.3, -0.3, PLASTER)
    return draw


def tennis(m, d, A, z):
    """The low white house of the tennis club with its bar."""
    g = 273.2
    i = longest(TENNIS, (0.25, 0.97))
    L = sides(TENNIS)[i].L
    S = house(m, d, A, TENNIS, g - 3, g + 3.1, (230, 228, 220), {i: [*row(L, 3, g + 0.1, 3.0, 2.3, "vet", 2.0, L - 6), *row(L, 2, g + 1.2, 1.2, 0.9, "fin", L - 6, L)]},
              auto=lambda s, j: row(s.L, max(1, int(s.L / 4)), g + 1.1, 1.4, 1.1, "fin"), plinth=(g + 0.3, (130, 130, 128)))
    awning(d, S[i], 2.0, L - 6.2, g + 2.75, 2.2, 0.55, (206, 92, 48))
    flat_sign(m, d, A, S[i], L - 3.2, g + 2.35, 4.6, 0.62, "bar_tennis")
    flat(m, TENNIS, g + 3.1, 0.35, (230, 228, 220))


def campo(m, d, A, z):
    """The plain storehouse beside the clay courts."""
    g = 273.2
    house(m, d, A, CAMPO, g - 3, g + 3.6, (196, 192, 184), {}, auto=lambda s, j: [(rect(s.L / 2 - 1.2, g + 0.05, 2.4, 2.4), "porta")] if s.L > 10 else [], plinth=(g + 0.3, (130, 130, 128)))
    flat(m, CAMPO, g + 3.6, 0.25, (196, 192, 184))


# ------------------------------------------------------------------ the railway maintenance centre
FFZ = loc([(6519.2, -4044.0), (6515.8, -4053.3), (6564.6, -4072.0), (6568.0, -4063.0)])
TETTOIA_FFZ = loc([(6489.1, -4032.6), (6519.2, -4044.0), (6569.6, -4063.6), (6572.3, -4056.5), (6491.5, -4025.8)])


def centro_ffz(m, d, A, z):
    """The white hall in upright panels on its dark ground floor, ribbon windows out of line, the red emblem at the end."""
    g, zb, zt = 274.5, 277.4, 282.3
    P = ccw(FFZ)
    base = ccw(Polygon(P).buffer(-0.35, join_style="mitre").exterior.coords[:-1])
    a = longest(P, (-0.36, -0.93))
    L = sides(P)[a].L
    D = lambda s, j: [(rect(x, g + 0.35, 2.4, 2.0), "griglia") for x in np.arange(6.0, s.L - 4, 9.0)] if s.L > 20 else [(rect(s.L / 2 - 0.6, g + 0.1, 1.2, 2.2), "porta")]
    B = house(m, d, A, base, g - 3, zb, (62, 66, 70), {}, auto=D)
    for s in B:
        for x in np.arange(0.3, s.L, 0.42):
            s.box(d, x, x + 0.05, g - 0.2, zb, pl((48, 51, 54)), 0.03)
    W = (6.4, 1.35)
    op = {a: [(rect(x, zb + h, w, W[1]), "nastro") for x, h, w in ((3.4, 1.5, 6.4), (15.0, 2.3, 6.4), (27.0, 1.5, 6.4), (39.5, 2.3, 7.4))]}
    n = longest(P, (0.36, 0.93))
    op[n] = [(rect(x, zb + 2.0, 6.4, W[1]), "nastro") for x in (6.0, 20.0, 34.0)]
    S = house(m, d, A, P, zb, zt, (226, 230, 232), op, auto=lambda s, j: [(rect(1.4, zb + 2.0, 2.4, 2.2), "griglia_b")], frame=((246, 248, 248), 0.12))
    m.poly_flat(PLASTER, P, zb, False, pl((170, 172, 174)))
    for i, s in enumerate(S):
        H = [o.buffer(0.14) for o, _ in op.get(i, [])]
        for x in np.arange(0.9, s.L, 0.95):                        # the ribs of the panels
            q = box(x, zb + 0.2, x + 0.05, zt - 0.05)
            for h in H:
                q = q.difference(h)
            s.plate(d, q, (206, 210, 212), 0.0, 0.03, METAL)
        s.box(m, -0.06, s.L + 0.06, zb - 0.06, zb + 0.18, (240, 242, 242), 0.08, 0.0, METAL)
        s.box(m, -0.06, s.L + 0.06, zt - 0.16, zt + 0.22, (240, 242, 242), 0.08, 0.0, METAL)
    s = S[a]
    flat_sign(m, d, A, s, 6.6, zt - 1.15, 5.6, 0.78, "ffz", 0.1)
    e = S[longest(P, (0.93, -0.36))]
    flat_sign(m, d, A, e, e.L - 2.6, zt - 1.15, 4.2, 0.62, "ffz", 0.1)
    flat(m, P, zt, 0.2, (240, 242, 242), (120, 122, 124))
    panels(d, tuple(s.uv(4, -1.2)), tuple(s.uv(L - 6, -1.2)), 0.0, 7.0, zt + 0.25, 4)


def tettoia_ffz(m, d, A, z):
    """The long canopy over the rescue trains, on a row of steel posts."""
    g = 274.5
    Q = ccw(TETTOIA_FFZ)
    m.ring(METAL, Q, 280.75, 281.2, (212, 216, 218))
    m.poly_flat(METAL, Q, 280.75, False, (196, 200, 204))
    m.poly_flat(METAL, Q, 281.2, True, (188, 192, 196))
    q = Side(loc([(6490.6, -4028.4)])[0], loc([(6571.6, -4059.0)])[0])
    for x in np.arange(1.0, q.L, 8.0):
        bx(m, q, x - 0.13, x + 0.13, g - 0.6, 280.8, (150, 156, 160), 0.13, -0.13, METAL)
        d.tube(METAL, [d.F.W(*q.uv(x, 0), 278.9), d.F.W(*q.uv(x, 3.0), 280.7)], 0.06, (150, 156, 160), 5)
        d.tube(METAL, [d.F.W(*q.uv(x, 0), 278.9), d.F.W(*q.uv(x, -2.2), 280.7)], 0.06, (150, 156, 160), 5)


# ------------------------------------------------------------------ the brick houses
CASE = [loc([(6538.4, -4121.5), (6536.4, -4140.1), (6559.3, -4142.5), (6561.3, -4123.8)]), loc([(6573.0, -4125.3), (6571.0, -4143.9), (6593.9, -4146.3), (6595.9, -4127.7)]),
        loc([(6607.6, -4128.6), (6605.7, -4147.2), (6628.6, -4149.6), (6630.5, -4130.9)])]
BRACCI = [loc([(6561.3, -4125.2), (6559.7, -4139.7), (6571.4, -4140.9), (6572.9, -4126.7)]), loc([(6595.8, -4129.0), (6594.3, -4143.2), (6605.9, -4144.5), (6607.5, -4130.2)])]
COTTO = (204, 170, 157)


def casa_cotto(P):
    def draw(m, d, A, z):
        """Four storeys of rose-coloured blocks, a joint at every floor, ribbon windows, loggias cut into the corners."""
        g, h, zt = 273.9, 2.72, 284.7
        n = 4

        def auto(s, j):
            out = []
            wide = s.L > 21
            for f in range(n):
                zz = g + h * f + 0.75
                if f == 0 and wide:
                    out += [(rect(s.L * 0.5 - 0.8, g + 0.05, 1.8, 2.3), "vet")] if j == longest(P, (0.1, 1)) else row(s.L, 2, zz, 3.6, 1.45, "nastro_c", 5, s.L - 5)
                    continue
                out.append((rect(0.45, zz - 0.35, 1.55, 1.95), "loggia_c"))
                out.append((rect(s.L - 2.0, zz - 0.35, 1.55, 1.95), "loggia_c"))
                out += [(rect(x, zz, 4.4, 1.5), ("nastro_c", "nastro_d")[(f + i + j) % 2]) for i, x in enumerate((4.4, s.L - 8.8) if wide else (s.L / 2 - 2.2,))]
            return out
        S = house(m, d, A, P, g - 3, zt, COTTO, {}, auto=auto, reveal=0.5)
        for s in S:
            for f in range(1, n):
                H = [box(0.45, g + h * f - 2.6, 2.0, g + h * f + 2.6), box(s.L - 2.0, g + h * f - 2.6, s.L - 0.45, g + h * f + 2.6)] if f > 1 else []
                q = box(0, g + h * f - 0.03, s.L, g + h * f + 0.03)
                for b in H:
                    q = q.difference(b)
                s.panel(d, PLASTER, q, pl((150, 104, 94)), 0.012)
            s.box(m, -0.05, s.L + 0.05, zt + 0.25, zt + 0.37, pl((176, 128, 116)), 0.06)
        flat(m, P, zt, 0.35, COTTO, (166, 150, 142))
        s = S[longest(P, (0.1, 1))]                                # the stair tower at the middle of the road side
        T = [tuple(s.uv(s.L / 2 + x, o)) for x, o in ((-2.4, 0.9), (2.4, 0.9), (2.4, -5.4), (-2.4, -5.4))]
        house(m, d, A, T, g - 3, zt + 2.45, COTTO, {}, auto=lambda q, j: [(rect(q.L / 2 - 0.3, g + h * f + 0.6, 0.6, 1.5), "fin_s") for f in range(1, 4)] if abs(q.n @ s.n) > 0.9 and q.n @ s.n > 0 else [],
              reveal=0.2)
        flat(m, T, zt + 2.45, 0.2, COTTO, (150, 140, 134))
        c = np.array(Polygon(P).centroid.coords[0])
        k.chimney(m, c[0] + 5.5, c[1] - 3.0, zt, zt + 1.3, 0.8, (176, 178, 180))
    return draw


def braccio(P):
    def draw(m, d, A, z):
        """The low wing between two of the houses."""
        g = 274.0
        house(m, d, A, P, g - 3, g + 2.9, COTTO, {}, auto=lambda s, j: row(s.L, 2, g + 0.5, 3.4, 1.9, "nastro_c", 0.6, s.L - 0.6) if s.L < 12.5 else [], reveal=0.3)
        flat(m, P, g + 2.9, 0.35, COTTO, (140, 142, 120))
    return draw


# ------------------------------------------------------------------ the brown residence with the shops
RESIDENZA = loc([(6298.4, -4021.3), (6306.6, -4020.7), (6306.5, -4018.2), (6311.4, -4017.7), (6311.6, -4020.1), (6314.8, -4019.9), (6318.3, -4017.0), (6319.4, -4014.2), (6317.0, -4013.5),
                 (6318.5, -4008.4), (6321.0, -4009.2), (6323.6, -4001.5), (6337.9, -4006.4), (6328.5, -4033.8), (6299.8, -4036.3)])
BETON = (188, 172, 138)


def residenza(m, d, A, z):
    """The L of washed concrete: a grid of loggias on three floors with lime green blinds, shops with awnings below."""
    g, h0, h, zt = 273.7, 4.1, 2.95, 286.6
    P = RESIDENZA
    E, S_ = longest(P, (0.95, -0.32)), longest(P, (-0.09, -1.0))
    N = longest(P, (0.32, 0.95))
    S = sides(P)
    op = {}
    for i in (E, S_):
        L = S[i].L
        n = int(round(L / 3.0))
        w = (L - 0.5) / n
        op[i] = [(rect(0.42 + j * w, g + 0.35 if (j + i) % 4 else g + 0.05, w - 0.34, 2.75), "vet_n") for j in range(n)]
        op[i] += [(rect(0.42 + j * w, g + h0 + f * h + 0.12, w - 0.34, h - 0.42), f"loggia_{(j * 5 + f * 3 + i) % 4}") for f in range(3) for j in range(n)]
    L = S[N].L
    op[N] = [(rect(L * 0.45 + j * 0.62, g + h0 + f * h + 0.9, 0.3, 1.35), "fin_s") for f in range(3) for j in range(6)] + [(rect(L * 0.6, g + 0.3, 3.0, 2.6), "vet_n")]
    H = house(m, d, A, P, g - 3, zt, BETON, op, auto=lambda s, j: [(rect(s.L / 2 - 0.8, g + h0 + f * h + 0.8, 1.6, 1.4), "fin_v") for f in range(3)] if s.L > 4 else [], reveal=0.85)
    r = np.random.default_rng(15)
    for i in (E, S_):
        s = H[i]
        n = int(round(s.L / 3.0))
        w = (s.L - 0.5) / n
        for f in range(3):
            zz = g + h0 + f * h + 0.12
            s.box(m, -0.05, s.L + 0.05, zz - 0.32, zz - 0.02, pl((196, 180, 142)), 0.16)
            for x in (0.35, 0.7, 1.02):
                s.box(d, 0.3, s.L - 0.2, zz + x - 0.02, zz + x + 0.02, (150, 154, 150), -0.05, -0.09, METAL)
            for j in range(n):
                if r.random() < 0.4:
                    q = 0.3 if r.random() < 0.6 else 1.4
                    s.box(d, 0.44 + j * w, 0.06 + (j + 1) * w, zz + h - 0.42 - q, zz + h - 0.42, pl((172, 196, 72)), -0.02, -0.07)
    s = H[E]
    awning(d, s, s.L - 17.0, s.L - 8.8, g + 3.35, 2.2, 0.85, (40, 88, 178), 0.4)
    s.fill(d, A, "bar", box(s.L - 14.8, g + 2.12, s.L - 11.0, g + 2.48), 2.22)
    awning(d, s, s.L - 7.6, s.L - 0.4, g + 3.35, 2.2, 0.85, (204, 40, 50), 0.4)
    s.fill(d, A, "spesa", box(s.L - 5.6, g + 2.12, s.L - 2.6, g + 2.48), 2.22)
    q = H[S_]
    awning(d, q, 2.0, 11.0, g + 3.35, 2.0, 0.8, (214, 206, 190), 0.35)
    flat_sign(m, d, A, s, 4.2, g + 3.15, 4.6, 0.62, "ristorante", 0.12)
    flat(m, P, zt, 0.25, BETON, (150, 146, 134))
    metal_roof(m, P, zt + 0.25, (120, 112, 96), 0.35, 0.14, (110, 100, 84))
    c = np.array([-88.0, 90.5])
    m.box(PLASTER, c[0] - 3, c[0] + 3, c[1] - 2, c[1] + 2, zt + 0.3, zt + 2.4, pl(BETON), 4.0, skip=("-z",))
    m.poly_flat(PLASTER, [(c[0] - 3, c[1] - 2), (c[0] + 3, c[1] - 2), (c[0] + 3, c[1] + 2), (c[0] - 3, c[1] + 2)], zt + 2.4, True, pl((150, 146, 134)))


# ------------------------------------------------------------------ pictures
def striscia(w, h, rng, n, frame, base, blinds=()):
    """A ribbon window of n panes, some behind blinds."""
    im = finestra(w, h, rng, frame, n, base=base, sky=44, bar=6, curtain=0.05)
    d = ImageDraw.Draw(im)
    for i, q, c in blinds:
        x0, x1 = w * i // n + 7, w * (i + 1) // n - 7
        d.rectangle([x0, 6, x1, int(6 + (h - 12) * q)], fill=c)
        for y in range(10, int(6 + (h - 12) * q), 6):
            d.line([(x0, y), (x1, y)], fill=tuple(int(v * 0.88) for v in c))
    return im


def murale(rng):
    """The painted red train of the entrance wall, its windows full of the park's sights."""
    w, h = 1400, 450
    im = Image.new("RGBA", (w, h), (188, 208, 218, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 130, w, 400], fill=(196, 34, 42))
    d.rectangle([0, 290, w, 306], fill=(236, 214, 120))
    d.rectangle([0, 400, w, h], fill=(70, 70, 74))
    for i in range(6):
        x = 40 + i * 232
        d.rounded_rectangle([x, 70, x + 170, 270], 14, fill=(214, 226, 232), outline=(240, 242, 242), width=7)
        d.rectangle([x + 10, 200, x + 160, 262], fill=(96, 130, 84))
        if i % 3 == 0:
            d.polygon([(x + 20, 210), (x + 80, 100), (x + 150, 210)], fill=(236, 238, 240), outline=(120, 126, 136))
        elif i % 3 == 1:
            d.rectangle([x + 40, 130, x + 130, 230], fill=(202, 190, 168))
            d.polygon([(x + 32, 130), (x + 85, 90), (x + 138, 130)], fill=(150, 80, 62))
        else:
            for q in range(4):
                d.rectangle([x + 20 + q * 34, 140, x + 44 + q * 34, 230], fill=(226, 222, 212))
    for x in range(60, w, 170):
        d.ellipse([x, 372, x + 62, 434], fill=(40, 40, 44), outline=(150, 150, 154), width=5)
    d.text((1010, 345), "Swissminiaturbo Express", font=font(INTER_B, 26), fill=(250, 250, 248), anchor="mm")
    return im


def insegna(w=1100, h=520):
    """The big sign: a red arch, a little castle and a squirrel's tail of a mascot, the parody of the park's name."""
    im = Image.new("RGBA", (w, h), (246, 246, 244, 255))
    d = ImageDraw.Draw(im)
    d.arc([250, 30, 850, 630], 180, 360, fill=RED, width=16)
    d.polygon([(620, 300), (620, 170), (650, 170), (650, 130), (668, 90), (686, 130), (686, 190), (720, 190), (720, 120), (742, 70), (764, 120), (764, 300)], fill=(150, 60, 82))
    for x, y in ((636, 210), (730, 160), (660, 160)):
        d.rectangle([x, y, x + 14, y + 26], fill=(246, 246, 244))
    grey = (112, 88, 116)                                             # the squirrel in his tail coat
    d.ellipse([330, 110, 470, 330], fill=(134, 100, 128))
    d.ellipse([372, 160, 452, 290], fill=(188, 160, 180))
    d.ellipse([470, 100, 590, 215], fill=grey)
    d.polygon([(480, 130), (486, 60), (522, 108)], fill=grey)
    d.polygon([(580, 130), (574, 60), (540, 108)], fill=grey)
    for x in (506, 546):
        d.ellipse([x - 9, 142, x + 9, 164], fill=(250, 250, 250))
        d.ellipse([x - 4, 148, x + 4, 160], fill=(30, 30, 34))
    d.ellipse([505, 166, 555, 206], fill=(232, 220, 226))
    d.ellipse([523, 166, 537, 178], fill=(40, 34, 40))
    d.polygon([(470, 330), (484, 214), (576, 214), (600, 330)], fill=(40, 44, 66))
    d.polygon([(512, 214), (548, 214), (530, 300)], fill=(248, 248, 246))
    d.rectangle([190, 330, 910, 474], fill=RED)
    d.text((550, 388), "SwissMiniaTurbo", font=font(INTER_BL, 82), fill=(252, 250, 248), anchor="mm")
    d.text((550, 450), "SINCE 1959½", font=font(INTER_B, 26), fill=(252, 250, 248), anchor="mm")
    return im


def textures():
    rng = np.random.default_rng(1959)
    A = ck.dr.Atlas(4096)
    P = A.put
    P("insegna", insegna())
    P("murale", murale(rng))
    s = testo("SwissMiniaTurbo", 1300, 240, (240, 240, 238, 255), RED, 112, INTER_BL)
    d = ImageDraw.Draw(s)
    for x in (90, 1210):
        d.polygon([(x - 50, 190), (x - 50, 120), (x - 36, 90), (x - 22, 120), (x - 22, 140), (x + 10, 140), (x + 10, 90), (x + 26, 50), (x + 42, 90), (x + 42, 190)], fill=(150, 60, 82))
    P("striscione", s)
    P("ffz", testo("CIF  SBR FFZ  Intervento", 1000, 130, (246, 246, 244, 255), (212, 24, 34), 66, INTER_BL))
    P("bar", testo("IL GRANDE FRITELLO", 760, 72, (40, 88, 178, 255), (246, 246, 244), 56, INTER_B))
    P("spesa", testo("DINNER", 560, 68, (204, 40, 50, 255), (250, 250, 248), 58, INTER_BL))
    P("ristorante", testo("RISTORANTE PIZZERIA", 900, 120, (44, 42, 44, 255), (240, 236, 226), 62, INTER_B))
    P("bar_tennis", testo("BAR SET & MATTO", 800, 108, (56, 108, 66, 255), (246, 246, 244), 68, INTER_BL))
    P("data", testo("1959", 120, 48, (112, 78, 60, 255), (228, 208, 170), 38, INTER_B))
    b = Image.new("RGBA", (128, 110), (240, 240, 236, 255))
    d = ImageDraw.Draw(b)
    d.rectangle([0, 0, 60, 110], fill=(206, 40, 48))
    d.rectangle([68, 0, 128, 54], fill=(60, 100, 170))
    d.rectangle([68, 56, 128, 110], fill=(236, 200, 60))
    P("bandierine", b)
    c = Image.new("RGBA", (460, 216), (206, 222, 232, 255))
    d = ImageDraw.Draw(c)
    d.polygon([(0, 216), (120, 90), (200, 160), (300, 60), (460, 216)], fill=(244, 246, 248))
    d.text((230, 34), "LA SVIZZERA IN UN'ORA", font=font(INTER_B, 27), fill=(40, 70, 110), anchor="mm")
    P("cartellone", c)
    P("fin", finestra(200, 150, rng, (236, 238, 238), 2, blind=0.25))
    P("fin_v", finestra(240, 150, rng, (70, 112, 92), 3, curtain=0.12))
    P("fin_c", finestra(120, 125, rng, (76, 52, 42), 2, curtain=0.32, base=(34, 36, 40), sky=20))
    P("fin_s", finestra(60, 200, rng, (66, 66, 64), 1, base=(36, 42, 48), sky=26))
    P("vet", vetrina(220, 280, rng, (92, 52, 42), 2, sky=26))
    P("vet_g", vetrina(180, 240, rng, (70, 48, 40), 2, base=(150, 118, 52), sky=20))
    P("vet_l", vetrina(330, 170, rng, (110, 58, 46), 4, sky=30))
    P("vet_n", vetrina(340, 340, rng, (78, 76, 72), 2, base=(50, 58, 64), sky=34))
    p = Image.new("RGBA", (130, 240), (196, 200, 202, 255))
    d = ImageDraw.Draw(p)
    d.rectangle([5, 5, 125, 235], outline=(130, 134, 138), width=5)
    d.rectangle([98, 118, 112, 126], fill=(70, 72, 74))
    P("porta", p)
    A.x, A.y, A.row = 0, A.y + A.row + 4, 0
    P("nastro", striscia(760, 160, rng, 6, (236, 240, 240), (54, 66, 74), ((0, 1.0, (226, 230, 230)), (1, 1.0, (226, 230, 230)), (4, 0.4, (226, 230, 230)))))
    P("nastro_c", striscia(620, 210, rng, 4, (74, 60, 56), (42, 50, 56), ((2, 0.5, (206, 196, 184)),)))
    P("nastro_d", striscia(620, 210, rng, 4, (74, 60, 56), (42, 50, 56), ((3, 1.0, (96, 130, 92)), (0, 0.3, (206, 196, 184)))))
    P("loggia_c", finestra(170, 215, rng, (70, 58, 54), 1, curtain=0.3, base=(36, 44, 50), sky=30))
    for n, col in (("griglia", (44, 48, 52)), ("griglia_b", (120, 126, 130))):
        q = Image.new("RGBA", (200, 170), col + (255,))
        d = ImageDraw.Draw(q)
        for y in range(6, 170, 9):
            d.line([(0, y), (200, y)], fill=tuple(int(v * 1.5) for v in col), width=3)
        P(n, q)
    for i in range(4):
        q = finestra(300, 280, rng, (92, 84, 70), 3, blind=(0.0, 0.35, 0.0, 0.8)[i], blind_col=(214, 206, 184), curtain=(0.2, 0.0, 0.1, 0.0)[i], base=(46, 52, 56), sky=40)
        d = ImageDraw.Draw(q)
        if i in (1, 2):
            for x in range(16, 290, 22):
                y = int(rng.integers(210, 240))
                d.ellipse([x, y, x + 24, 279], fill=(66, 104 + int(rng.integers(0, 30)), 52))
        P(f"loggia_{i}", q)
    return k.files_of(A, np.random.default_rng(7)), A


# ------------------------------------------------------------------ the list
def building(name, P, zlo, zhi, draw, prop=1.5, cut=0.9):
    """The class case_kit.run_step wants: outline P (cut away between zlo and zhi), draw(m, d, A, z)."""
    class E:
        F = FRAME
        ZLO, ZHI = zlo, zhi

        def outline(self):
            return Polygon(P).buffer(cut, join_style="mitre")

        def prop_outline(self):
            return Polygon(P).buffer(prop, join_style="mitre")

        def build(self, A, g):
            draw(self.m, self.d, A, g)
    E.__name__ = name
    return E


BUILDINGS = [("Blu", BLU, 268, 285, ingresso_blu), ("Chalet", CHALET, 268, 285, chalet), ("Bottega", BOTTEGA, 268, 285, bottega), ("Bassa", BASSA, 268, 285, bassa), ("Ala", ALA, 268, 285, ala),
             ("Capanna", CAPANNA, 268, 282, capanna), ("TettoOvest", TETTO_O, 268, 282, tettoia(TETTO_O, 272.4, 2.9)), ("TettoSud", TETTO_S, 268, 282, tettoia(TETTO_S, 272.7, 2.4)),
             ("Tennis", TENNIS, 268, 285, tennis), ("Campo", CAMPO, 268, 285, campo),
             ("CentroFFZ", FFZ, 270, 292, centro_ffz), ("TettoiaFFZ", TETTOIA_FFZ, 270, 292, tettoia_ffz), ("Residenza", RESIDENZA, 268, 300, residenza),
             *[(f"Cotto{i}", P, 268, 298, casa_cotto(P)) for i, P in enumerate(CASE)], *[(f"Braccio{i}", P, 268, 290, braccio(P)) for i, P in enumerate(BRACCI)]]


def outlines():
    """The outlines in level coordinates."""
    return [Polygon([(u + ORIGIN[0], v + ORIGIN[1]) for u, v in b[1]]) for b in BUILDINGS]
