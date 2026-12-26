"""The outlet centre of Mendrisio by hand (mendrisio.py): the salmon wings on Via Maspoli with the striped tower and the
waterfall, the glass galleries, the north wing behind its sail cloths, the plaza under the white beams, the east building
with its bridge, and the casino in its Roman dress (mendrisio_casino.py). Read off street photos of 2017-2025
(docs/mendrisio_foto.md), the orthophoto and the surface model. Every company name is a parody ("FoxTawn").

Frame: u along the front on Via Maspoli (east-north-east), v to the motorway, z absolute; the ground falls from 317 on Via
Maspoli to 310 on the motorway side. Outlines are counterclockwise, so on a Side s runs from left to right for who looks.
"""
import math

import cadenazzo_kit as k
import case_kit as ck
import numpy as np
import shapely
import stazioni_kit as sk
from cadenazzo_kit import METAL, PLASTER, Side, bx, finestra, flat, font, letters3d, pl, rect, sides, testo, vetrina
from case_kit import INTER_B, INTER_BL, SERIF, Frame
from PIL import Image, ImageDraw
from shapely.geometry import Polygon, box
from stazioni_kit import ATLAS, RIB, STONE_M, WHITE

FRAME = Frame((8804.6, -12903.9), (8900.8, -12855.4))
PEACH, PEACH_LIGHT, CREAM = (226, 166, 124), (238, 196, 156), (234, 216, 186)
JOINT, STEEL = (176, 124, 90), (120, 124, 128)
VELO = (176, 166, 154)                       # the sail cloths
GRAVEL = (150, 148, 142)

SUD = [(-14.9, 22.5), (-7.4, 22.5), (-7.4, 15.1), (0, 15.1), (0, 0), (107.7, 0), (107.7, 25.2), (92.4, 25.2), (92.4, 40.2), (-14.9, 40.2)]
OVEST = [(-26.7, 46.0), (2, 46.0), (2, 95.8), (4.6, 95.8), (4.6, 116.4), (-35, 116.4), (-35, 60.8), (-30, 60.8), (-30, 52.4), (-26.7, 52.4)]
RACCORDO = [(-13.7, 40.0), (-9.7, 40.0), (-9.7, 46.2), (-13.7, 46.2)]
CENTRO = [(13, 43.5), (85, 43.5), (85, 63.2), (92.8, 63.2), (92.8, 82.2), (10.5, 82.2), (10.5, 60), (13, 60)]
MEZZO = [(2.0, 40.0), (74.0, 40.0), (74.0, 43.7), (2.0, 43.7)]       # the low link behind the south wing
GALLERIA = [(1.8, 82.0), (94.4, 82.0), (94.4, 95.9), (1.8, 95.9)]
NORD = [(4.6, 95.8), (104.5, 95.8), (104.5, 142.2), (79.3, 142.2), (79.3, 123.6), (29.7, 123.6), (29.7, 142.2), (4.6, 142.2)]
EST = [(129.0, 109.5), (110.0, 42.7), (153.0, 30.3), (180.1, 125.1), (137.1, 137.5)]
PONTE = [(104.4, 105.6), (125.8, 97.0), (129.2, 109.5), (104.4, 112.9)]
TORRE = (45.3, 54.8)                         # the striped tower on Via Maspoli
VELE = 143.7                                 # the line of the sail cloths before the north wing
PASSO = 2.92                                 # m between two of them


def outline():
    """What the centre takes the place of (frame polygon), the casino and the east building included."""
    from mendrisio_casino import PORTICO
    P = [Polygon(p).buffer(0.9, join_style="mitre") for p in (SUD, OVEST, RACCORDO, CENTRO, MEZZO, GALLERIA, NORD)]
    P += [Polygon(EST).buffer(0.9, join_style="mitre"), Polygon(PONTE).buffer(2.2, join_style="mitre")]
    return shapely.unary_union([*P, box(44.6, -3, 55.5, 1), box(-20.8, 22, -14, 46), box(8.8, 40, 86, 84), box(1.0, 116, 106, 145), PORTICO.buffer(0.5)]).buffer(0.01)


def giunti(d, s, z0, z1, step=1.55, holes=None, a=0.0, b=None):
    s.joints(d, z0, z1, step, pl(JOINT), holes, a, b, w=0.05)


def nastro(a, b, z, h, w=2.4, first=0):
    """A ribbon of windows from a to b: panes about w wide, some with the poster of a shop, as [(outline, cell)]."""
    n = max(1, int(round((b - a) / w)))
    st = (b - a) / n
    pick = ("fin_a", "fin_b", "neg0", "fin_a", "neg1", "neg1", "fin_c", "neg2", "fin_b", "neg3", "fin_a", "neg4", "neg5", "fin_c")
    return [(box(a + i * st + 0.06, z, a + (i + 1) * st - 0.06, z + h), pick[(i + first) % len(pick)]) for i in range(n)]


def cornicione(m, P, z, col=CREAM, skip=()):
    """The double cornice of the salmon wings, 1.5 m high, its top at z; under it the string course."""
    sk.moulding(m, P, [(0, z - 1.55), (0.12, z - 1.5), (0.12, z - 1.05), (0.34, z - 0.85), (0.34, z - 0.55), (0.62, z - 0.3), (0.66, z - 0.02), (0, z)],
                pl(col), skip=skip)


def arco_cieco(d, s, x, z0, h, w):
    """A blind arch: a light field with its flat archivolt."""
    s.panel(d, PLASTER, sk.arch(x, z0, w, h), pl(PEACH_LIGHT), 0.03)
    s.plate(d, sk.head_ring(x, z0, w, h, 0.28, 10), pl(CREAM), 0.0, 0.07)


def ala_sud(m, d, A):
    """The wing on Via Maspoli and its steps round the west corner."""
    z0, zt = 310.5, 326.9
    S = sides(SUD)
    i0 = next(i for i, s in enumerate(S) if s.L > 105 and s.n[1] < 0)          # the long front, s = u
    for i, s in enumerate(S):
        op, zn = [], [(z0, zt - 0.05, PEACH)]
        if i == i0:
            for a, b in ((30.0, 44.6), (55.6, 105.6)):
                op += nastro(a, b, 323.15, 1.25, first=int(a)) + nastro(a, b, 320.25, 1.25, first=int(a) + 5)
        elif s.L > 100:                                                          # the yard side
            for z in (314.6, 318.4, 322.6):
                op += nastro(3.0, s.L - 3.0, z, 1.2, 4.2, first=int(z))
        elif s.n[0] > 0.9 or s.n[1] > 0.9:
            op += nastro(2.0, s.L - 2.0, 322.9, 1.25) + nastro(2.0, s.L - 2.0, 318.9, 1.25, first=3)
        s.wall(m, d, A, zn, op, reveal=0.2)
        holes = shapely.unary_union([o for o, _ in op]) if op else None
        giunti(d, s, 312.0 if i != i0 else 315.4, zt - 1.6, holes=holes)
        if i == i0:
            for x in [4.0 + 6.4 * j for j in range(7)] + [58.6 + 6.4 * j for j in range(8)]:
                arco_cieco(d, s, x, 315.0, 4.3, 4.6)
            for z in (320.0, 321.75):                                            # string courses of the ribbon floors
                for a, b in ((28.5, TORRE[0]), (TORRE[1], s.L)):
                    s.box(d, a, b, z - 0.09, z + 0.09, pl(CREAM), 0.09)
    cornicione(m, SUD, zt)
    flat(m, SUD, 326.35, zt - 326.35, CREAM, GRAVEL)
    # signs: the fox on the west corner, the casino beside it, shops along the front
    w = next(s for s in S if s.n[0] < -0.9 and 14 < s.L < 16)
    letters3d(d, A, w, w.L * 0.5, 319.2, 6.9, 5.2, "volpe", 0.16)
    c = next(s for s in S if s.n[1] < -0.9 and 7 < s.L < 8 and s.a[1] < 16)
    letters3d(d, A, c, c.L * 0.5, 321.2, 5.6, 2.1, "casino_bordo", 0.14)
    f = S[i0]
    for x, z, ww, h, cell in ((7.0, 322.5, 9.2, 1.4, "l_tomi"), (21.0, 322.2, 6.4, 1.5, "l_riplay"), (37.0, 321.88, 5.4, 1.1, "l_adidos"), (63.5, 321.88, 3.2, 1.1, "l_naik"),
                              (74.0, 321.9, 6.0, 1.05, "l_burbero"), (88.0, 321.9, 5.0, 1.1, "l_guchi"), (100.0, 321.9, 5.4, 1.1, "l_versage")):
        letters3d(d, A, f, x, z, ww, h, cell, 0.15)
    e = next(s for s in S if s.n[0] > 0.9 and s.L > 20)
    letters3d(d, A, e, e.L * 0.5, 320.6, 6.0, 4.5, "volpe", 0.16)
    # the way in to the car park: the red board before the corner
    z = GROUND[0](-2.5, 7.0)
    b = Side((-1.6, 13.6), (-1.6, 6.8))
    bx(d, b, 0, b.L, z + 0.55, z + 1.55, (196, 22, 30), 0.04, -0.02)
    b.fill(d, A, "entrata", box(0, z + 0.55, b.L, z + 1.55), 0.052)
    for x in (0.4, b.L / 2, b.L - 0.4):
        bx(m, b, x - 0.04, x + 0.04, z - 0.2, z + 1.6, STEEL, -0.03, -0.11)


def torre(m, d, A):
    """The entrance tower: bands of dark and light slate, the white crown with its row of openings, the fox."""
    u0, u1 = TORRE
    P = [(u0, -1.25), (u1, -1.25), (u1, 11.0), (u0, 11.0)]
    S = sides(P)
    n, z0, z1 = 15, 316.9, 327.4
    for s in S:
        for i in range(n):
            a, b = z0 + (z1 - z0) * i / n, z0 + (z1 - z0) * (i + 1) / n
            s.wall(m, d, A, [(a if i else 311.0, b, (72, 73, 77) if i % 2 == 0 else (212, 210, 206))], [], reveal=0.1)
        # the crown: a light frame with openings under a wide slab
        k_ = max(3, int(round(s.L / 1.05)))
        op = [(rect((j + 0.5) * s.L / k_, 327.75, s.L / k_ - 0.24, 0.72), "corona") for j in range(k_)]
        s.wall(m, d, A, [(z1, 328.8, (228, 226, 218))], op, reveal=0.25)
        s.box(m, -0.3, s.L + 0.3, 327.32, 327.5, pl((228, 226, 218)), 0.3)
    sk.moulding(m, P, [(0, 328.7), (0.25, 328.85), (0.5, 329.15), (0.55, 329.35), (0, 329.4)], pl((230, 228, 220)))
    m.poly_flat(PLASTER, P, 329.4, True, pl((160, 158, 152)))
    f = S[0]
    letters3d(d, A, f, f.L / 2, 322.9, 5.3, 4.0, "volpe", 0.16)
    letters3d(d, A, f, f.L / 2, 321.95, 5.6, 0.75, "l_stores", 0.16)
    # the entrance at the foot, half hidden by the garden
    s = Side((u0 + 0.2, -1.25), (u1 - 0.2, -1.25))
    for x in (1.6, s.L - 1.6):
        s.fill(d, A, "neg_porta", rect(x, 316.55, 1.9, 2.4), 0.02)
    m.box(METAL, 38.0, 44.0, 3.0, 9.0, 326.4, 328.3, (176, 180, 182), skip=("-z",))
    m.box(METAL, 56.0, 60.5, 4.0, 9.0, 326.4, 328.0, (176, 180, 182), skip=("-z",))


def lucernario(m, d, u0, u1, v0, v1, ze, zr, A):
    """A ridge of glass on a flat roof."""
    vm, n = (v0 + v1) / 2, max(1, int(round((u1 - u0) / 5)))
    q = A.uv("vetro_tetto")
    for i in range(n):
        a, b = u0 + (u1 - u0) * i / n, u0 + (u1 - u0) * (i + 1) / n
        for v, s in ((v0, -1), (v1, 1)):
            m.face(ATLAS, (a, v, ze), (b, v, ze), (b, vm, zr), (a, vm, zr), (0, s * (zr - ze), abs(vm - v)), WHITE, uvs=q)
    for u, s in ((u0, -1), (u1, 1)):
        m.tri(METAL, [m.F.W(u, v0, ze), m.F.W(u, v1, ze), m.F.W(u, vm, zr)], (*(s * m.F.T), 0), [(0, 0)] * 3, (196, 200, 202))


def tetti(m, d, A):
    """Skylights, solar rows, machines."""
    lucernario(m, d, 26.0, 77.0, 17.0, 23.0, 326.4, 328.4, A)
    m.pv_rows(2.0, 90.0, 27.0, 38.5, 326.4, 7)
    m.pv_rows(66.0, 105.0, 2.0, 14.0, 326.4, 7)
    m.pv_rows(4.0, 34.0, 3.0, 13.0, 326.4, 6)
    for u0, u1, v0, v1, z0, z1 in ((-7.0, -1.0, 17.0, 24.0, 326.4, 328.6), (-15.5, 9.5, 100.0, 108.5, 326.1, 330.0), (73.0, 90.0, 117.0, 122.5, 325.9, 329.1),
                                   (87.0, 97.0, 108.5, 112.0, 325.9, 328.0), (8.0, 14.0, 128.0, 133.0, 325.9, 327.8), (-28.0, -21.0, 56.0, 59.0, 326.1, 327.4)):
        m.box(METAL, u0, u1, v0, v1, z0, z1, (188, 191, 192), skip=("-z",))
        for v, q in ((v0, "-v"), (v1, "+v")):
            for i in range(int((u1 - u0) // 3)):
                d.picture(ATLAS, u0 + 1.6 + 3 * i, v, z0 + 0.4, 2.4, z1 - z0 - 0.8, q, A, "griglia", off=0.015)
    # the glass pyramid over the casino's hall
    c, r = (-16.5, 87.0), 5.2
    q = A.uv("vetro_tetto")
    P = [(c[0] - r, c[1] - r), (c[0] + r, c[1] - r), (c[0] + r, c[1] + r), (c[0] - r, c[1] + r)]
    for i in range(4):
        a, b = P[i], P[(i + 1) % 4]
        n = np.array([b[1] - a[1], a[0] - b[0]]) / (2 * r)
        m.tri(ATLAS, [m.F.W(*a, 326.1), m.F.W(*b, 326.1), m.F.W(*c, 329.0)], (*(n[0] * m.F.T + n[1] * m.F.N), 1.6), [q[0], q[1], ((q[2][0] + q[3][0]) / 2, q[2][1])], WHITE)


def centro(m, d, A):
    """The low hall between the wings, the link beside the casino, the barrel-vaulted glass gallery."""
    for P, z0, zt, col in ((CENTRO, 309.0, 320.9, (206, 204, 198)), (RACCORDO, 310.0, 325.4, PEACH), (MEZZO, 309.0, 316.9, (206, 204, 198))):
        for s in sides(P):
            op = nastro(1.0, s.L - 1.0, 316.2, 2.6, 3.4, first=2) if s.L > 8 and P is CENTRO else []
            s.wall(m, d, A, [(z0, zt, col)], op, reveal=0.15)
        flat(m, P, zt - 0.5, 0.5, col, GRAVEL)
    for v in (49.0, 56.0, 63.0, 70.0, 76.0):
        lucernario(m, d, 18.0, 82.0, v - 1.1, v + 1.1, 320.42, 321.3, A)
    u0, u1, v0, v1, zs, zr = 1.8, 94.4, 82.0, 95.9, 325.6, 329.3
    for s in sides(GALLERIA):
        s.wall(m, d, A, [(309.0, zs, (214, 214, 210))], [(box(0.4 + j * (s.L - 0.8) / 4, 312.4, 0.2 + (j + 1) * (s.L - 0.8) / 4, 325.0), "vetrata") for j in range(4)]
               if s.n[0] > 0.9 else [], reveal=0.15)
    a = np.linspace(math.pi, 0, 11)
    prof = [((v0 + v1) / 2 + (v1 - v0) / 2 * math.cos(t), zs + (zr - zs) * math.sin(t)) for t in a]
    q = A.uv("vetro_tetto")
    n = 18
    for (va, za), (vb, zb) in zip(prof[:-1], prof[1:]):
        nn = (0, za - zb, vb - va)
        for i in range(n):
            x0, x1 = u0 + (u1 - u0) * i / n, u0 + (u1 - u0) * (i + 1) / n
            m.face(ATLAS, (x0, va, za), (x1, va, za), (x1, vb, zb), (x0, vb, zb), nn, WHITE, uvs=q)
    for u, s in ((u0, -1), (u1, 1)):
        for (va, za), (vb, zb) in zip(prof[:-1], prof[1:]):
            m.face(METAL, (u, va, zs), (u, vb, zs), (u, vb, zb), (u, va, za), (s, 0, 0), (150, 172, 182))


def ala_nord(m, d, A):
    """The wing to the motorway: salmon walls with ribbon windows, behind the sail cloths and round the plaza."""
    z0, zt = 304.0, 326.3
    S = sides(NORD)
    for s in S:
        op = []
        if s.n[1] > 0.9 or abs(s.n[0]) > 0.9:
            a, b = 1.4, s.L - 1.4
            if s.n[0] < -0.9 and s.uv(0)[0] < 10:
                b = 25.0                                       # the rest stands against the casino
            wide = b - a > 40
            for z, h in ((314.6, 1.35), (318.3, 1.35), (322.0, 1.35)):
                if not wide:
                    op += nastro(a, b, z, h, 2.9, first=int(z))
                else:
                    op += nastro(a, 21.0, z, h, 2.9, first=int(z)) + nastro(29.5, b, z, h, 2.9, first=int(z) + 4)
        s.wall(m, d, A, [(z0, zt - 0.05, PEACH)], op, reveal=0.2)
        if op:
            holes = shapely.unary_union([o for o, _ in op])
            giunti(d, s, 310.5, 325.0, 1.8, holes)
            for z in (314.35, 318.05, 321.75):
                s.box(d, 0, s.L, z - 0.08, z + 0.08, pl(CREAM), 0.08)
        if s.n[1] > 0.9 and s.L > 40:                          # the back of the plaza: arches, glass doors, the grey tower
            for x in (3.2, 8.4, 13.6, 18.8, 32.0, 37.2, 42.4, 47.0):
                g = sk.arch(x, 310.6, 3.6, 3.4)
                s.panel(d, PLASTER, sk.head_ring(x, 310.6, 3.6, 3.4, 0.25, 10), pl(CREAM), 0.05)
                s.fill(d, A, "neg_vetrina", g, 0.03)
            T = Side(s.uv(21.6, 1.3), s.uv(28.9, 1.3))
            for i in range(26):
                a, b = 310.0 + i * 0.62, 310.0 + (i + 1) * 0.62
                bx(m, T, 0, T.L, a + 0.03, b, pl((132, 134, 138)), 0.0, -1.35, PLASTER)
                bx(d, T, 0.03, T.L - 0.03, a, a + 0.03, pl((70, 72, 76)), -0.03, -1.35, PLASTER)
            T.box(m, -0.3, T.L + 0.3, 326.1, 327.1, pl((150, 152, 156)), 0.4, -1.8)
            m.poly_flat(PLASTER, k.ccw([tuple(T.uv(x, o)) for x, o in ((-0.3, 0.4), (T.L + 0.3, 0.4), (T.L + 0.3, -1.8), (-0.3, -1.8))]), 327.1, True, pl((150, 152, 156)))
            T.fill(d, A, "neg_ingresso", rect(T.L / 2, 310.65, 4.6, 3.2), 0.02)
            letters3d(d, A, T, T.L / 2, 320.0, 5.4, 4.05, "volpe", 0.12)
    cornicione(m, NORD, zt)
    flat(m, NORD, 325.75, zt - 325.75, CREAM, GRAVEL)


def vela(m, d, s, x, z0, z1, wide=2.15, foot=0.34):
    """One sail cloth on its post: a triangle standing on its point, the post along its left edge."""
    g = Polygon([(x, z0 + 0.55), (x + foot, z0 + 0.55), (x + wide, z1), (x, z1)])
    s.panel(d, "mp_kit_cloth", g, WHITE, 0.06, uvs=lambda q, z: TELO(q - x, z))
    bx(m, s, x - 0.07, x + 0.05, z0 - 0.4, z1 + 0.15, STEEL, 0.05, -0.12)


TELO = None


def vele(m, d, A):
    """The row of cloths before the north wing and round its two corners, their frame, the white beams over the plaza."""
    global TELO
    u0, v0, u1, v1 = A.uv("telo")[0] + A.uv("telo")[2]
    TELO = lambda q, z: (u0 + (u1 - u0) * min(max(q / 2.3, 0), 1), v0 + (v1 - v0) * (z - 304.0) / 23.0)
    zt = 326.35
    lines = [Side((106.0, VELE), (3.2, VELE)), Side((3.2, VELE), (3.2, 118.6)), Side((106.0, 131.0), (106.0, VELE))]
    for s in lines:
        n = int(s.L / PASSO)
        for i in range(n):
            x = 0.15 + i * PASSO
            g = GROUND[0](*s.uv(x, 0.3))
            vela(m, d, s, x, min(g, 311.5), zt)
            for z in (318.0, 322.2, 325.9):                    # the arms back to the wall
                s.box(d, x - 0.05, x + 0.03, z, z + 0.08, STEEL, -0.1, -1.45 if s is not lines[0] or not 26.5 < x < 76.5 else -0.4, METAL)
        for z in (318.0, 322.2, zt):
            bx(d, s, 0, s.L, z, z + 0.12, STEEL, -0.06, -0.16)
        bx(d, s, 0, s.L, zt + 0.35, zt + 0.42, STEEL, -0.06, -0.14)
        for i in range(n * 2):                                 # the lattice of the top beam
            x = 0.15 + i * PASSO / 2
            a, b = (zt + 0.1, zt + 0.38) if i % 2 else (zt + 0.38, zt + 0.1)
            d.tube(METAL, [d.F.W(*s.uv(x, -0.1), a), d.F.W(*s.uv(min(x + PASSO / 2, s.L), -0.1), b)], 0.025, STEEL, 4)
    # the plaza: a white tapered blade from each post to the wall, steel purlins across
    for i in range(17):
        u = 31.2 + i * PASSO
        if u > 78.0:
            break
        for q in (1, -1):
            d.face(METAL, (u - 1.15, 124.0, 325.55), (u + 1.15, 124.0, 325.55), (u + 0.16, VELE - 0.2, 326.0), (u - 0.16, VELE - 0.2, 326.0), (0, 0, q), (236, 237, 236))
        d.box(METAL, u - 0.06, u + 0.06, 123.6, VELE, 325.1, 325.5, (190, 193, 195))
    for v in np.arange(126.5, 143.0, 3.3):
        d.box(METAL, 29.7, 79.3, v - 0.05, v + 0.05, 325.0, 325.12, STEEL)


def piazza(m, d, A):
    """Tables, closed parasols and the black posts with white rings along the lane."""
    z = GROUND[0]
    for u in np.arange(34.0, 76.0, 6.0):
        for v in (128.0, 132.5):
            zz = z(u, v)
            d.tube(METAL, [d.F.W(u, v, zz), d.F.W(u, v, zz + 0.72)], 0.04, (90, 92, 94), 6)
            d.box(METAL, u - 0.4, u + 0.4, v - 0.4, v + 0.4, zz + 0.72, zz + 0.76, (224, 222, 214))
            for a, b in ((-0.8, 0.0), (0.8, 0.0), (0, 0.8)):
                d.box(METAL, u + a - 0.2, u + a + 0.2, v + b - 0.2, v + b + 0.2, zz + 0.4, zz + 0.45, (232, 232, 228))
                d.box(METAL, u + a * 1.24 - 0.02, u + a * 1.24 + 0.02, v + b - 0.2, v + b + 0.2, zz, zz + 0.85, (232, 232, 228), skip=("-z",))
        zz = z(u + 3, 130.2)
        W = d.F.W
        d.tube(METAL, [W(u + 3, 130.2, zz), W(u + 3, 130.2, zz + 1.1)], 0.03, (170, 160, 140), 6)
        d.tube("mp_kit_tenda", [W(u + 3, 130.2, zz + 1.1), W(u + 3, 130.2, zz + 2.7)], 0.13, (206, 188, 158), 8)
    for u in np.arange(30.0, 103.0, 3.4):
        zz = z(u, 146.4)
        W = m.F.W
        for a, b, c in ((-0.2, 0.62, (30, 31, 33)), (0.62, 0.7, (240, 240, 238)), (0.7, 0.8, (30, 31, 33)), (0.8, 0.88, (240, 240, 238)), (0.88, 1.0, (30, 31, 33))):
            m.tube(METAL, [W(u, 146.4, zz + a), W(u, 146.4, zz + b)], 0.07, c, 8)


def cubo(m, d, A):
    """The black sign box of the casino over the north-west corner, the fox on its steel tower over the north-east one."""
    P = [(3.6, 138.4), (8.9, 138.4), (8.9, 143.4), (3.6, 143.4)]
    for s in sides(P):
        s.box(m, 0, s.L, 326.9, 329.5, (18, 19, 21), 0.0, -0.05, METAL)
        s.fill(d, A, "cubo", box(0.1, 327.0, s.L - 0.1, 329.4), 0.012)
        for x in (0.3, s.L - 0.3):
            bx(m, s, x - 0.06, x + 0.06, 325.8, 326.95, STEEL, -0.1, -0.22)
    m.poly_flat(METAL, P, 329.5, True, (18, 19, 21))
    m.poly_flat(METAL, P, 326.9, False, (18, 19, 21))
    c, r = (106.8, 141.2), 0.85
    zb = GROUND[0](*c)
    Q = [(c[0] + a * r, c[1] + b * r) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    for i in range(4):
        a, b = Q[i], Q[(i + 1) % 4]
        W = m.F.W
        m.box(METAL, a[0] - 0.06, a[0] + 0.06, a[1] - 0.06, a[1] + 0.06, zb - 0.3, 327.0, STEEL, skip=("-z",))
        n = 9
        for j in range(n):
            z0, z1 = zb + (327.0 - zb) * j / n, zb + (327.0 - zb) * (j + 1) / n
            p, q = (a, b) if j % 2 else (b, a)
            d.tube(METAL, [W(*p, z0), W(*q, z1)], 0.03, STEEL, 4)
            d.tube(METAL, [W(*a, z1), W(*b, z1)], 0.03, STEEL, 4)
    for s in (Side((c[0] + 0.05, c[1] - 3.0), (c[0] + 0.05, c[1] + 3.0)), Side((c[0] - 0.05, c[1] + 3.0), (c[0] - 0.05, c[1] - 3.0))):
        letters3d(d, A, s, 3.0, 327.1, 5.6, 4.2, "volpe", 0.05)


def edificio_est(m, d, A):
    """The building across the yard: grey corrugated sheet, its north-east part in bordeaux with the green glass."""
    z0, zt = 307.0, 324.9
    lamiera, bordo = (178, 184, 188), (116, 40, 54)
    for s in sides(EST):
        long = s.n[1] > 0.9
        op = []
        if long:
            op = [(box(18.6, 314.6, 26.6, 323.4), "vetro_verde")]
            op += [(rect(x, 318.8, 2.0, 1.2), "fin_b") for x in (30.5, 35.5)]
        elif s.L > 30:
            op = [(rect(6 + 7.0 * i, 319.6, 2.6, 1.2), "fin_b") for i in range(int((s.L - 9) // 7))]
            op += [(rect(9 + 14.0 * i, 312.0, 4.2, 3.4), "serranda") for i in range(int((s.L - 12) // 14))]
        holes = shapely.unary_union([o for o, _ in op]) if op else Polygon()
        s.wall(m, d, A, [(z0, 311.4, (168, 166, 160))], [], reveal=0.1)
        for a, b, mat, col in ((0, 26.8, PLASTER, pl(bordo)), (26.8, s.L, RIB, lamiera)) if long else ((0, s.L, RIB, lamiera),):
            s.panel(m, mat, box(a, 311.4, b, zt).difference(holes), col, 0.0, 1.0 if mat == RIB else 4.0)
        s.wall(m, d, A, [(zt, zt + 0.001, lamiera)], op, reveal=0.15, reveal_col=(90, 94, 98))
        s.box(m, -0.05, s.L + 0.05, zt - 0.35, zt, (150, 156, 160), 0.08, 0.0, METAL)
        if long:
            for x in np.arange(5.0, 18.0, 5.0):
                s.box(d, x - 0.02, x + 0.02, 311.4, zt - 0.35, pl((86, 28, 40)), 0.012)
            for z in (315.6, 320.0):
                s.box(d, 0, 18.4, z - 0.02, z + 0.02, pl((86, 28, 40)), 0.012)
    flat(m, EST, 324.3, 0.6, (176, 182, 186), GRAVEL)
    # the solar field, in the frame's axes inside the slanted roof
    R = Polygon(k.ccw(EST)).buffer(-3.0)
    for v in np.arange(36.0, 134.0, 2.3):
        g = R.intersection(shapely.LineString([(100, v), (190, v)])).intersection(shapely.LineString([(100, v), (190, v)]))
        if g.length > 9:
            m.pv_rows(g.bounds[0] + 1, g.bounds[2] - 1, v, v + 1.3, 324.3, 1)


def ponte(m, d, A):
    """The glazed bridge over the yard to the east building."""
    P = k.ccw(PONTE)
    zb, zt = 318.3, 324.7
    m.ring(METAL, P, zb, zb + 0.75, (196, 199, 200))
    m.poly_flat(METAL, P, zb, False, (170, 172, 172))
    m.ring(METAL, P, zt - 0.6, zt, (196, 199, 200))
    m.poly_flat(METAL, P, zt, True, (176, 178, 178))
    for s in sides(P):
        if s.L < 14:
            continue
        n = int(round(s.L / 3.2))
        for i in range(n):
            g = box(i * s.L / n, zb + 0.75, (i + 1) * s.L / n, zt - 0.6)
            s.panel(m, METAL, g, (70, 80, 86), -0.02)
            s.fill(d, A, "vetrata", g, 0.0)
            a, b = (0, 1) if i % 2 else (1, 0)
            g0, g1 = s.uv((i + a) * s.L / n, 0.05), s.uv((i + b) * s.L / n, 0.05)
            d.tube(METAL, [d.F.W(*g0, zb + 0.75), d.F.W(*g1, zt - 0.6)], 0.09, (232, 232, 226), 6)
    for u, v in ((112.0, 105.5), (112.0, 108.5)):
        m.tube(METAL, [m.F.W(u, v, 308.0), m.F.W(u, v, zb)], 0.28, (222, 222, 216), 10)


# ------------------------------------------------------------------ the garden on Via Maspoli
def monte(u, v, top=3.0):
    """The rockery's height over the garden at (u, v): steep to the basin, flat behind the fox, low at its two ends."""
    a = max(0.0, 1 - (abs(u - 50.05) / 6.4) ** 1.6)
    b = min(1.0, max(0.0, (v + 6.0) / 2.6)) if v < -3.4 else 1.0
    return top * a * b


def cascata(m, d, A):
    """The basin and the water of the fall before the tower; its rocks are the game's own (mendrisio.py PIANTE)."""
    c = 50.05
    z = min(GROUND[0](c, -8.6), GROUND[0](c, -4.0))
    a = np.linspace(0, 2 * math.pi, 25)[:-1]
    P = [(c + 4.6 * math.cos(t), -6.9 + 1.9 * math.sin(t)) for t in a]
    I = [(c + 4.25 * math.cos(t), -6.9 + 1.6 * math.sin(t)) for t in a]
    m.ring(STONE_M, P, z - 0.6, z + 0.55, (168, 160, 148))
    m.ring(STONE_M, I, z, z + 0.55, (150, 143, 132), inward=True)
    sk.m_flat(m, STONE_M, Polygon(P).difference(Polygon(I)), z + 0.55, (186, 178, 166))
    m.poly_flat(METAL, I, z + 0.38, True, (96, 128, 136))
    # three steps of water between the boulders
    for v0, v1, za, zb, w in ((-3.75, -3.95, 2.95, 2.45, 0.7), (-3.95, -5.0, 2.45, 1.3, 1.1), (-5.0, -6.0, 1.3, 0.35, 1.6)):
        d.face("mp_kit_cloth", (c - w, v1, z + zb), (c + w, v1, z + zb), (c + w * 0.8, v0, z + za), (c - w * 0.8, v0, z + za), (0, -1, 0.7), WHITE, uvs=A.uv("acqua"))
    rng = np.random.default_rng(1995)                           # the bank the game's boulders lie on
    U, V = np.linspace(c - 6.4, c + 6.4, 23), np.linspace(-6.0, -1.3, 11)
    H = np.array([[monte(u, v) + (rng.uniform(-0.16, 0.16) if 0.05 < monte(u, v) and abs(u - c) > 1.2 else -0.06) for v in V] for u in U])
    for i in range(len(U) - 1):
        for j in range(len(V) - 1):
            P = [m.F.W(U[a], V[b], z + H[a, b] - (0.25 if H[a, b] < 0.05 else 0)) for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]
            g = int(rng.integers(-14, 15))
            for t in ((0, 1, 2), (0, 2, 3)):
                n = np.cross(P[t[1]] - P[t[0]], P[t[2]] - P[t[0]])
                m.tri(STONE_M, [P[q] for q in t], n if n[2] > 0 else -n, [(0, 0)] * 3, (136 + g, 126 + g, 110 + g))
    m.box(STONE_M, c - 0.75, c + 0.75, -3.75, -2.3, z + 2.6, z + 3.0, (158, 150, 136))
    volpe_bronzo(d, c, -3.05, z + 3.0)


def volpe_bronzo(d, u, v, z, col=(74, 70, 64)):
    """The walking bronze fox."""
    W = d.F.W
    t = lambda pts, r, n=8: d.tube(METAL, [W(u + a, v + b, z + c) for a, b, c in pts], r, col, n)
    t([(-0.55, 0, 0.5), (0.0, 0, 0.52), (0.45, 0, 0.5)], 0.13)
    t([(0.4, 0, 0.52), (0.68, 0, 0.66)], 0.09)
    t([(0.62, 0, 0.66), (0.86, 0, 0.62)], 0.085)
    t([(0.84, 0, 0.62), (1.02, 0, 0.58)], 0.04, 6)
    t([(-0.5, 0, 0.5), (-0.85, 0, 0.42), (-1.35, 0, 0.36)], 0.09)
    for a, b, k_ in ((0.4, 0.07, 0.12), (0.34, -0.07, -0.1), (-0.45, 0.07, -0.12), (-0.5, -0.07, 0.12)):
        t([(a, b, 0.46), (a + k_, b, 0.02)], 0.035, 5)
    for b in (0.05, -0.05):
        t([(0.68, b, 0.72), (0.66, b * 1.3, 0.86)], 0.03, 4)


def esterni(m, d, A):
    """The pylon of the grill, the red parasols at the corner, the flags along Via Maspoli and the car park."""
    z = GROUND[0]
    u, v = 14.5, -8.8
    zz = z(u, v)
    for s in (Side((u, v + 0.7), (u, v - 0.7)), Side((u, v - 0.7), (u, v + 0.7))):
        bx(m, s, 0, 1.4, zz, zz + 4.6, (242, 190, 24), 0.12, -0.12)
        s.fill(d, A, "grill", box(0.03, zz + 1.0, 1.37, zz + 4.55), 0.135)
    for a, b in ((-10.5, 3.5), (-6.8, 4.5), (-9.0, 8.0), (-5.0, 9.5)):
        sk.umbrella(m, a, b, z(a, b), 1.5, (190, 24, 34))
        d.box(METAL, a - 0.5, a + 0.5, b - 0.5, b + 0.5, z(a, b) + 0.7, z(a, b) + 0.76, (110, 78, 54))
    for i, (u, v) in enumerate(BANDIERE):
        zz, H = z(u, v), 7.4
        W = m.F.W
        m.tube(METAL, [W(u, v, zz - 0.3), W(u, v, zz + H)], 0.05, (220, 222, 224), 6)
        s = Side((u + 0.06, v), (u + 1.25, v + 0.35))
        for q in (s, Side(s.b, s.a)):
            q.fill(d, A, f"band{i % 2}", box(0, zz + H - 4.1, q.L, zz + H - 0.1), 0.004, "mp_kit_cloth")


# (u, v) of the flag poles: two by the tower, the row at the edge of the car park over the motorway
BANDIERE = [(41.5, -8.6), (59.0, -8.6), (36.0, 171.0), (46.0, 175.0), (56.0, 179.5), (66.0, 184.5), (76.0, 189.5), (86.0, 194.0)]
GROUND = [None]                              # height(u, v) of the ground; mendrisio.py


class Foxtown:
    F = FRAME
    ZLO, ZHI = 302.0, 345.0

    def outline(self):
        return outline()

    def prop_outline(self):
        return outline().buffer(1.6)

    def build(self, A, g):
        import mendrisio_casino as cas
        F = self.F
        GROUND[0] = GROUND[0] or (lambda u, v: float(g(*F.W(u, v, 0)[:2])))
        cas.GROUND[0] = GROUND[0]
        for part in (ala_sud, torre, centro, ala_nord, vele, piazza, cubo, edificio_est, ponte, tetti, cascata, esterni, cas.casino):
            part(self.m, self.d, A)


# ------------------------------------------------------------------ pictures
def volpe(w=800, h=600):
    """The sign of the centre: a fox's head over the name, the tail under it."""
    S = 2
    im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    p = lambda *L: [(x * S * w / 800, y * S * h / 600) for x, y in L]
    white, orange, dark, wine = (250, 250, 248, 255), (238, 128, 30, 255), (52, 34, 28, 255), (150, 24, 44, 255)
    head = p((60, 30), (150, 100), (240, 96), (330, 14), (338, 170), (262, 262), (206, 318), (150, 266), (62, 180))
    d.line(head + head[:2], fill=white, width=26 * S, joint="curve")
    d.polygon(head, fill=orange, outline=dark, width=7 * S)
    d.polygon(p((78, 62), (138, 112), (92, 140)), fill=white)
    d.polygon(p((318, 48), (258, 106), (316, 134)), fill=white)
    d.polygon(p((72, 190), (150, 196), (196, 262), (206, 312), (150, 262)), fill=white)
    d.polygon(p((336, 176), (256, 196), (214, 262), (208, 312), (262, 258)), fill=white)
    d.polygon(p((184, 286), (228, 286), (207, 320)), fill=dark)
    for x in (142, 262):
        d.polygon(p((x - 22, 172), (x + 20, 178), (x, 196)), fill=dark)
    tail = p((520, 470), (600, 400), (700, 372), (788, 300), (770, 440), (690, 540), (560, 566), (470, 540))
    d.line(tail + tail[:2], fill=white, width=22 * S, joint="curve")
    d.polygon(tail, fill=orange, outline=dark, width=7 * S)
    d.polygon(p((476, 536), (520, 476), (566, 500), (604, 556), (560, 562)), fill=white)
    f = font(INTER_BL, int(172 * S * h / 600))
    for t, x, y in (("FOX", 545, 200), ("TAWN", 400, 372)):
        d.text((x * S * w / 800, y * S * h / 600), t, font=f, fill=wine, anchor="mm", stroke_width=9 * S, stroke_fill=white)
    im = im.resize((w, h), Image.LANCZOS)
    return im


def lettere(text, w, h, fg, size, fnt=INTER_BL, spacing=0):
    """Cut-out letters, the size taken down until every line fits the picture (a name ran over its edges)."""
    lines = text.split("\n")
    while size > 12 and max(font(fnt, size).getlength(t) + spacing * (len(t) - 1) for t in lines) > w - 24:
        size -= 2
    return testo(text, w, h, (*fg[:3], 0), fg, size, fnt, spacing)


def atlante(size=4096):
    """An atlas with clear gaps: the kit's are white, and a cut-out picture then has a white line at its edge."""
    A = ck.dr.Atlas(size)
    A.im = Image.new("RGBA", (size, size), (255, 255, 255, 0))
    return A


def telo(w=128, h=1024):
    """The cloth: a fine mesh with its seams."""
    y, x = np.mgrid[0:h, 0:w]
    c = np.array(VELO)[None, None] * (1 - 0.10 * ((x // 2 + y // 2) % 2)[..., None])
    c[(y % 170) < 4] *= 1.12
    c[(y % 170) == 5] *= 0.8
    return Image.fromarray(np.clip(c, 0, 255).astype(np.uint8)).convert("RGBA")


def textures():
    import mendrisio_casino as cas
    rng = np.random.default_rng(6850)
    A = atlante()
    A.put("volpe", volpe())
    A.put("telo", telo())
    al = (206, 206, 200)
    A.put("fin_a", finestra(256, 136, rng, al, 2, base=(70, 86, 96), sky=70))
    A.put("fin_b", finestra(256, 136, rng, al, 2, base=(52, 64, 74), sky=60))
    A.put("fin_c", finestra(256, 136, rng, al, 2, blind=0.45, blind_col=(214, 212, 204)))
    for i, (t, bg, fg) in enumerate((("POLINI", (196, 214, 220), (40, 42, 46)), ("SPORTIFF", (190, 40, 60), WHITE), ("DIORE", (206, 214, 216), (30, 30, 32)),
                                     ("BALLI", (36, 38, 42), WHITE), ("SANSONITE", (30, 60, 120), WHITE), ("LINT", (110, 70, 40), (244, 214, 130)))):
        im = finestra(256, 136, rng, al, 1)
        q = ImageDraw.Draw(im)
        q.rectangle([7, 7, 248, 128], fill=bg)
        q.text((128, 68), t, font=font(INTER_B, 40), fill=fg, anchor="mm")
        A.put(f"neg{i}", im)
    A.put("neg_porta", vetrina(240, 300, rng, (190, 192, 190), 2))
    A.put("neg_vetrina", vetrina(360, 340, rng, (60, 62, 64), 3))
    A.put("neg_ingresso", vetrina(520, 360, rng, (60, 62, 64), 4, posters=(((0.03, 0.3, 0.2, 0.8), (190, 24, 34)), ((0.8, 0.3, 0.97, 0.8), (238, 128, 30)))))
    A.put("corona", ck.glass(90, 70, rng, base=(120, 134, 142), sky=60).convert("RGBA"))
    A.put("vetrata", ck.curtain_cell(360, 460, rng, frame=(196, 200, 200), mull=3, trans=0.33, base=(70, 90, 100), sky=80))
    im = ck.curtain_cell(500, 500, rng, frame=(30, 84, 84), mull=5, base=(24, 92, 94), sky=60)
    q = ImageDraw.Draw(im)
    for i in range(1, 6):
        q.line([(0, i * 500 // 6), (500, i * 500 // 6)], fill=(26, 70, 72), width=5)
    A.put("vetro_verde", im)
    im = Image.new("RGBA", (400, 200), (132, 158, 170, 255))
    q = ImageDraw.Draw(im)
    for i in range(0, 401, 50):
        q.rectangle([i - 3, 0, i + 3, 200], fill=(224, 228, 228))
    for i in range(0, 201, 50):
        q.rectangle([0, i - 2, 400, i + 2], fill=(206, 212, 214))
    A.put("vetro_tetto", im)
    A.put("griglia", sk.louvre(240, 160, (166, 169, 170)))
    A.put("serranda", sk.louvre(260, 210, (196, 198, 198), 12))
    im = Image.new("RGBA", (256, 512), (206, 222, 226, 255))
    q = ImageDraw.Draw(im)
    for _ in range(260):
        x, y = int(rng.integers(0, 256)), int(rng.integers(0, 512))
        c = int(rng.integers(150, 256))
        q.line([(x, y), (x + int(rng.integers(-4, 5)), y + int(rng.integers(30, 120)))], fill=(c - 20 if c > 170 else c, c, c, 255), width=int(rng.integers(2, 7)))
    A.put("acqua", im)
    A.put("casino_bordo", lettere("CASINÒ\nAMMIRALIO", 700, 262, (120, 24, 34), 118, SERIF))
    navy, wine, blk, wht = (24, 34, 84), (132, 26, 34), (28, 28, 30), (246, 246, 242)
    for n, t, w, c, sz, fn in (("tomi", "TOMI HILFINGO", 1000, navy, 118, INTER_BL), ("riplay", "RIPLAY", 640, wine, 150, SERIF), ("adidos", "adidos", 540, blk, 128, INTER_BL),
                               ("naik", "NAIK", 340, blk, 124, INTER_BL), ("burbero", "BURBERO", 640, blk, 120, SERIF), ("guchi", "GUCHI", 500, blk, 126, SERIF),
                               ("versage", "VERSAGE", 620, blk, 118, SERIF)):
        A.put(f"l_{n}", lettere(t, w, 150, c, sz, fn))
    im = Image.new("RGBA", (1000, 150), (196, 22, 30, 255))
    q = ImageDraw.Draw(im)
    q.text((560, 75), "ENTRATA", font=font(INTER_BL, 112), fill=wht, anchor="mm")
    for x in (270, 850):
        q.rectangle([x - 46, 28, x + 46, 122], fill=(24, 84, 160), outline=wht, width=5)
        q.text((x, 75), "P", font=font(INTER_BL, 84), fill=wht, anchor="mm")
    q.polygon([(40, 75), (110, 25), (110, 57), (190, 57), (190, 93), (110, 93), (110, 125)], fill=wht)
    A.put("entrata", im)
    im = Image.new("RGBA", (270, 710), (242, 190, 24, 255))
    q = ImageDraw.Draw(im)
    q.rectangle([10, 10, 260, 210], fill=wht)
    q.text((135, 70), "VOLPE", font=font(INTER_BL, 66), fill=wine, anchor="mm")
    q.text((135, 150), "GRILL", font=font(INTER_BL, 74), fill=wine, anchor="mm")
    for i, t in enumerate(("Pasta", "Pizze", "Insalate", "Dolci")):
        q.rectangle([20, 236 + 114 * i, 250, 330 + 114 * i], fill=(252, 220, 90), outline=(170, 126, 10), width=3)
        q.text((135, 283 + 114 * i), t, font=font(INTER_B, 48), fill=(60, 40, 20), anchor="mm")
    A.put("grill", im)
    for i, (t, bg, fg) in enumerate((("OUTLET", (200, 22, 36), wht), ("FOXTAWN", wht, (196, 22, 44)))):
        im = Image.new("RGBA", (800, 250), bg + (255,))
        ImageDraw.Draw(im).text((400, 125), t, font=font(INTER_BL, 150), fill=fg, anchor="mm")
        A.put(f"band{i}", im.rotate(90, expand=True))
    A.put("l_stores", lettere("FACTORY STORES", 840, 112, wht, 92, SERIF))
    cas.pictures(A, rng)
    return k.files_of(A, rng), A
