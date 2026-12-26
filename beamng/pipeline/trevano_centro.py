"""Trevano by hand, the former Centro studi of 1963-75 on the terrace of the old castle: the school block on columns with the
tall classroom bar behind it, the assembly hall, the canteen wing over the slope, the pavilion on the main road (trevano.py).
Exposed concrete with the marks of its boards, red window frames, blue-green fins on the ground floor of the plaza.

Frame F: u to the east, v to the north, turned 4.4 degrees, its origin in the plaza. Survey: plaza 344.0, roofs 352.7 (block),
361.1 (bar), 353.4 (hall), 348.6 and 352.9 (canteen), 345.6 (pavilion); the ground falls to 331-337 behind the buildings.
"""
import da_renato as dr
import numpy as np
import trevano_kit as t
from trevano_kit import CEM, GREY, METAL, WHITE_C, Image, ImageDraw, Polygon, Side, box, cem, font, lati, pl, rett
from stazioni_kit import PLASTER
from trevano_cpt import lampione

F = t.frame(75.0, 40.0, 4.4)
RED = (166, 56, 52)
GREEN = (96, 200, 60)                      # the campus signs
GRAVEL = (100, 101, 102)
GL = 344.0

BLOCK = rett(21.6, 48.5, -31.4, 30.0)
BARRA = rett(33.4, 44.1, -55.2, 1.2)
SCALE = (rett(44.1, 50.1, -15.6, -9.3), rett(44.1, 47.6, -9.3, -5.0))
SALA = rett(-17.2, 8.6, -64.6, -38.0)
SCALEA = rett(-9.2, 3.4, -38.0, -29.6)
ALA_S, ALA_N = rett(-36.8, -21.5, 8.7, 47.0), rett(-36.6, -21.5, 47.0, 71.0)
MENSA, TORRE = rett(-26.6, 4.0, 46.5, 62.8), rett(-41.8, -36.7, 46.8, 52.0)
BASSA = (rett(-43.9, -26.4, 71.0, 96.0), rett(-43.9, -36.6, 53.0, 71.0))      # the kitchen's yard on the road below
PENSILINA = rett(-37.0, -28.2, 121.2, 129.2)
PADIGLIONE, ANNESSO = rett(-28.2, -9.7, 118.4, 180.8), rett(-22.4, 0.0, 184.0, 194.0)


def low_ground(z, s, off=1.0):
    return min(z(*s.uv(x, off)) for x in np.linspace(0.5, s.L - 0.5, 9))


def sockel(m, z, P, top=GL, skip="", col=(150, 148, 140)):
    """The concrete under the ground floor down into the slope."""
    for n, s in lati(P).items():
        if n not in skip:
            s.panel(m, CEM, box(0, low_ground(z, s) - 2.0, s.L, top), cem(col))


# ------------------------------------------------------------------ the school block
def block(m, d, A, z):
    """The lower block: first floor behind a red ribbon of windows under a deep concrete fascia, the ground floor set back
    behind the columns; its three bays on the left are open."""
    rng = np.random.default_rng(31)
    S, n = lati(BLOCK), 9
    top, z1, z2 = 352.7, GL + 4.6, GL + 6.5
    sockel(m, z, BLOCK)
    for k, s in S.items():
        s.panel(m, CEM, box(0, z2, s.L, top), cem())
        s.panel(m, CEM, box(0, GL + 3.9, s.L, z1), cem())
        s.box(m, 0, s.L, z2, z2 + 0.12, cem((150, 148, 142)), 0.1, 0.0, CEM)       # the drip under the fascia
        q = int(round(s.L / 1.7))
        blank = {q // 2 - 1, q // 2} if k == "W" else ()
        t.campate(m, A, s, 0, s.L, q, [(z1, z2)], lambda i, j: "nastro_b" if i in blank else f"nastro{int(rng.integers(4))}")
        t.montanti(d, s, [s.L / q * i for i in range(q + 1)], z1, z2, 0.09, 0.07, RED)
    s = S["W"]
    b = s.L / n
    m.poly_flat(CEM, rett(21.6, 27.6, -31.4, 30.0), GL + 3.9, False, cem((166, 164, 158)), 4.0)
    for i in range(n + 1):                                                 # columns with the heads of the beams
        x = min(max(i * b, 0.3), s.L - 0.3)
        s.box(m, x - 0.27, x + 0.27, GL - 0.4, GL + 3.35, cem(), 0.0, -0.45, CEM)
        s.box(m, x - 0.2, x + 0.2, GL + 3.35, GL + 3.95, cem((158, 156, 150)), 0.28, -6.0 if i <= 3 else -0.6, CEM)
    front = Side(s.uv(3 * b, -0.6), s.uv(s.L, -0.6))                       # six bays with the fins, 60 cm behind the columns
    front.panel(m, PLASTER, box(0, GL - 0.3, front.L, GL + 3.9), pl((196, 200, 196)))
    for i in range(6):
        front.fill(d, A, "lamelle", box(i * b + 0.8, GL + 0.1, (i + 1) * b - 0.8, GL + 3.1), 0.03)
        for x in np.arange(i * b + 1.0, (i + 1) * b - 0.9, 0.62):
            front.box(d, x, x + 0.06, GL + 0.1, GL + 3.1, (132, 172, 178), 0.22, 0.03, METAL)
    back = Side(s.uv(0, -5.6), s.uv(3 * b, -5.6))                          # the open hall and its red windows
    back.panel(m, PLASTER, box(0, GL - 0.3, back.L, GL + 3.9), pl((120, 60, 54)))
    for i in range(3):
        back.fill(d, A, "nastro0" if i % 2 else "nastro2", box(i * b + 0.8, GL + 1.0, (i + 1) * b - 0.8, GL + 2.3), 0.02)
    w = Side(s.uv(3 * b, -5.6), s.uv(3 * b, -0.6))
    w.panel(m, CEM, box(0, GL - 0.3, w.L, GL + 3.9), cem())
    m.poly_flat(CEM, rett(21.6, 27.3, 30 - 3 * b, 30.0), GL + 0.05, True, cem((150, 146, 140)), 4.0)
    S["N"].panel(m, CEM, box(0, GL - 0.5, S["N"].L - 5.6, GL + 3.9), cem())
    S["N"].fill(d, A, "vetrata", box(2.0, GL + 0.3, 9.0, GL + 3.2), 0.03)
    S["N"].fill(d, A, "vetrata", box(10.0, GL + 0.3, 17.0, GL + 3.2), 0.03)
    for k in "SE":
        q = S[k]
        q.panel(m, CEM, box(0, GL - 0.5, q.L, GL + 3.9), cem())
        c = int(q.L / 6.8)
        for i in range(c):
            if k == "S" or not 29.5 < (i + 0.5) * q.L / c < 45.0:
                q.fill(d, A, "vetrata", box(i * q.L / c + 0.7, GL + 0.4, (i + 1) * q.L / c - 0.7, GL + 3.3), 0.03)
        t.montanti(m, q, [i * q.L / c for i in range(c + 1)], GL - 3, z1, 0.45, 0.22, cem(), CEM)
    t.tetto(m, BLOCK, top - 0.35, GRAVEL, 0.35)
    for i, v in enumerate(np.linspace(-28.0, 26.8, 12)):                    # the grid of dome lights
        for u in np.linspace(25.2, 45.6, 5):
            if not (32.4 < u < 45.2 and v < 2.6):
                t.lucernario(m, u, v, top - 0.35, 1.9, 0.9)
    lastre(m, d, A, S["W"], 3 * b + 0.05, "A")


def bar(m, d, A, z):
    """The classrooms: five storeys between concrete pilasters, red windows over sloping sills."""
    rng = np.random.default_rng(32)
    top, h, n = 361.0, 3.4, 11
    sockel(m, z, BARRA)
    for k, s in lati(BARRA).items():
        s.panel(m, CEM, box(0, GL - 0.5, s.L, top), cem())
        if k in "SN":
            t.montanti(m, s, (0.25, s.L - 0.25), GL - 0.5, top, 0.5, 0.25, cem(), CEM)
            continue
        b = s.L / n
        t.montanti(m, s, [min(max(i * b, 0.2), s.L - 0.2) for i in range(n + 1)], low_ground(z, s) - 1.0 if k == "E" else GL - 0.5, top - 0.15, 0.4, 0.42, cem((172, 170, 162)), CEM)
        for j in range(5):
            y = GL + 0.95 + j * h
            for i in range(n):
                x0, x1 = i * b + 0.3, (i + 1) * b - 0.3
                if k == "E" and 39.0 < (i + 0.5) * b < 51.0:               # the stair towers stand here
                    continue
                s.fill(m, A, f"aula{int(rng.integers(4))}", box(x0, y, x1, y + 2.0), 0.012)
                P = [(x0, 0.0, y), (x1, 0.0, y), (x1, 0.34, y - 0.3), (x0, 0.34, y - 0.3)]
                m.face(CEM, *[s.P(a, c, o) for a, o, c in P], (*(s.n * 0.6), 0.8), cem((160, 158, 150)))
                s.panel(m, CEM, box(x0, y - 1.1, x1, y - 0.3), cem((172, 170, 162)), 0.34)
        s.box(m, 0, s.L, top - 0.3, top + 0.3, cem(), 0.46, 0.0, CEM)
    t.tetto(m, BARRA, top, GRAVEL, 0.3)
    for u, v in ((37.0, -12.0), (40.5, -25.0), (37.0, -38.0), (40.0, -48.0)):
        t.sfiato(m, u, v, top)
    t.cassone(m, 41.0, -2.0, top, 2.4, 2.4, 1.4, (196, 194, 186))
    # the steel fire stairs at the south end
    s = lati(BARRA)["S"]
    foot = low_ground(z, s, 3.0)
    for x in (2.2, 8.6):
        for o in (0.3, 3.3):
            p = s.uv(x, o)
            m.tube(METAL, [F.W(*p, foot - 0.5), F.W(*p, top + 1.0)], 0.07, (150, 156, 160), 6)
    for j in range(5):
        y = GL + j * h
        t.k.bx(m, s, 2.2, 8.6, y - 0.12, y, (166, 172, 176), 1.6, 0.3, METAL)
        t.k.bx(m, s, 2.2, 8.6, y + 0.95, y + 1.0, (150, 156, 160), 1.62, 1.57, METAL)
        if j < 4:
            q = 1 if j % 2 else -1
            a, b = (2.4, 8.4) if q > 0 else (8.4, 2.4)
            for f in (1, -1):
                m.face(METAL, s.P(a, y, 1.8), s.P(a, y, 3.1), s.P(b, y + h, 3.1), s.P(b, y + h, 1.8), (0, 0, f), (166, 172, 176))


def stairs(m, d, A, z):
    for i, P in enumerate(SCALE):
        sockel(m, z, P)
        t.corpo(m, P, GL - 0.1, 362.7 + 0.8 * i)
        t.tetto(m, P, 362.6 + 0.8 * i, GRAVEL, 0.2)
    s = lati(SCALE[0])["E"]
    s.fill(d, A, "scala", box(s.L - 1.9, 340.0, s.L - 0.5, 361.5), 0.03)


def lastre(m, d, A, s, x, letter):
    """The green signs of the campus with a letter, by the entrances."""
    p = s.uv(x, 0.9)
    m.box(METAL, p[0] - 0.12, p[0] + 0.12, p[1] - 0.42, p[1] + 0.42, GL - 0.1, GL + 2.5, GREEN)
    for f, q in (("+u", 1), ("-u", -1)):
        d.picture("mp_kit_atlas", p[0] + q * 0.12, p[1], GL + 0.1, 0.8, 2.35, f, A, f"lastra{letter}")


# ------------------------------------------------------------------ the assembly hall
def hall(m, d, A, z):
    """A white box that stands out over a band of glass; wide steps and a terrace before the doors."""
    rng = np.random.default_rng(33)
    top, g0, g1 = 353.4, GL + 2.35, GL + 5.0
    S = lati(SALA)
    inner = rett(-14.6, 6.0, -62.0, -40.6)
    sockel(m, z, inner, GL + 1.2)
    m.poly_flat(PLASTER, SALA, GL + 1.2, False, pl((190, 190, 184)), 4.0)
    for k, s in S.items():
        s.panel(m, PLASTER, box(0, g1, s.L, top), pl(WHITE_C))
        s.panel(m, PLASTER, box(0, GL + 1.2, s.L, g0), pl(WHITE_C))
        n = int(round(s.L / 2.15))
        t.campate(m, A, s, 0, s.L, n, [(g0, g1)], lambda i, j: f"sala{int(rng.integers(3))}")
        for zz in (g1 + 1.4, g1 + 2.8):                                    # the joints of the formwork under the paint
            s.box(d, 0, s.L, zz, zz + 0.03, pl((196, 196, 188)), 0.008, 0.0, PLASTER)
    t.tetto(m, SALA, top - 0.3, (126, 120, 112), 0.3, WHITE_C, PLASTER)
    for u in (-13.1, 4.6):                                                 # the two beams over the roof
        m.box(PLASTER, u - 0.75, u + 0.75, -65.0, -37.3, top - 0.6, top + 0.55, pl((210, 208, 200)), 4.0)
    m.pv_rows(-10.5, 3.2, -60.5, -43.0, top - 0.3, 7)
    for u, v in ((-15.5, -62.0), (-15.5, -47.0), (7.0, -62.0), (7.0, -47.0)):
        t.sfiato(m, u, v, top - 0.3, 0.3, 0.8)
    # the way in: steps from the plaza, the terrace between white parapets, the canopy
    u0, u1 = SCALEA[0][0], SCALEA[1][0]
    v0 = -38.0
    n, rise, tread = 6, 0.17, 0.36
    zt = GL + 0.1 + n * rise
    for i in range(n):
        v1 = -29.6 - i * tread
        m.box(CEM, u0, u1, v0, v1, GL + 0.1 + i * rise - (1.6 if i == 0 else 0.02), GL + 0.1 + (i + 1) * rise, cem((168, 172, 168)), 2.0, skip=("-z",))
    for u in (u0, u1):
        m.box(PLASTER, u - 0.14, u + 0.14, v0, -29.4, GL - 1.5, zt + 1.0, pl(WHITE_C), 4.0, skip=("-z",))
        t.k.sk.rail(m, d, [(u, -31.6), (u, -37.9)], zt + 1.0, 0.12)
    e = S["N"]
    x0, x1 = SALA[1][0] - u1, SALA[1][0] - u0
    e.panel(m, PLASTER, box(x0, zt - 0.1, x1, g1), pl((70, 78, 78)), 0.02)
    for i in range(4):
        e.fill(d, A, "sala_porta", box(x0 + 0.6 + i * 2.9, zt, x0 + 3.3 + i * 2.9, zt + 2.5), 0.04)
    m.box(PLASTER, u0, u1, -38.0, -34.9, GL + 4.6, GL + 5.35, pl(WHITE_C), 4.0)
    m.poly_flat(t.FLAT_MAT, rett(u0 + 0.2, u1 - 0.2, -38.0, -35.1), GL + 5.37, True, t.tint((92, 86, 80), t.k.ck.FLAT_MEAN), 4.0)
    p = e.uv(x0 - 1.0, 9.0)
    m.box(METAL, p[0] - 0.42, p[0] + 0.42, p[1] - 0.12, p[1] + 0.12, GL - 0.1, GL + 2.5, GREEN)
    for f, q in (("+v", 1), ("-v", -1)):
        d.picture("mp_kit_atlas", p[0], p[1] + q * 0.12, GL + 0.1, 0.8, 2.35, f, A, "lastraD")


# ------------------------------------------------------------------ the canteen and the wings over the slope
def wing(P, plaza):
    """A concrete wing: one storey to the plaza, three more down the slope."""
    def draw(m, d, A, z):
        rng = np.random.default_rng(int(P[0][1]) + 90)
        top = 348.6
        for k, s in lati(P).items():
            low = low_ground(z, s)
            s.panel(m, CEM, box(0, low - 2.0, s.L, top), cem())
            if k not in plaza + "W":
                continue
            n = int(round(s.L / 3.8))
            b = s.L / n
            t.montanti(m, s, [min(max(i * b, 0.2), s.L - 0.2) for i in range(n + 1)], low - 1.0, top - 1.0, 0.36, 0.3, cem((170, 168, 160)), CEM)
            for y in np.arange(GL + 0.95, low, -3.5):
                for i in range(n):
                    if z(*s.uv((i + 0.5) * b, 1.0)) < y + 0.5:
                        s.fill(m, A, f"nastro_l{int(rng.integers(3))}", box(i * b + 0.3, y, (i + 1) * b - 0.3, y + 2.1), 0.012)
            s.box(m, 0, s.L, top - 1.0, top + 0.4, cem(), 0.36, 0.0, CEM)
        t.tetto(m, P, top, (168, 164, 154), 0.4)
        for v in np.arange(P[0][1] + 5.0, P[2][1] - 1.0, 5.6):              # the beams over the terrace
            m.box(CEM, P[0][0] + 0.3, P[1][0] - 0.3, v - 0.2, v + 0.2, top, top + 0.32, cem(), 4.0, skip=("-z",))
    return draw


def mensa(m, d, A, z):
    rng = np.random.default_rng(35)
    top = 352.9
    S = lati(MENSA)
    sockel(m, z, MENSA)
    for k, s in S.items():
        s.panel(m, CEM, box(0, GL - 0.5, s.L, top), cem())
        n = int(round(s.L / 3.8))
        b = s.L / n
        for y, h in ((GL + 0.3, 2.9), (GL + 5.0, 1.9)):
            for i in range(n):
                s.fill(m, A, f"nastro_l{int(rng.integers(3))}" if h < 2.5 else "vetrata", box(i * b + 0.3, y, (i + 1) * b - 0.3, y + h), 0.012)
        t.montanti(m, s, [min(max(i * b, 0.2), s.L - 0.2) for i in range(n + 1)], GL - 0.5, top - 1.6, 0.36, 0.3, cem((170, 168, 160)), CEM)
        s.box(m, 0, s.L, GL + 3.6, GL + 4.5, cem(), 0.36, 0.0, CEM)
        s.box(m, 0, s.L, top - 1.6, top + 0.35, cem(), 0.36, 0.0, CEM)
    t.tetto(m, MENSA, top, (160, 154, 142), 0.35)
    t.cassone(m, -19.0, 57.5, top, 5.0, 3.0, 1.3)
    t.cassone(m, -8.0, 54.0, top, 1.2, 1.2, 0.9)
    for k, a in (("S", 13.6), ("N", 7.0)):                                 # the canopies of the two doors
        s = S[k]
        s.box(m, a, a + 11.5, GL + 3.0, GL + 3.35, cem((166, 164, 156)), 2.9, 0.36, CEM)
        for x in (a + 0.4, a + 11.1):
            s.box(m, x - 0.13, x + 0.13, GL - 0.2, GL + 3.0, cem(), 2.7, 2.44, CEM)
        s.fill(d, A, "sala_porta", box(a + 4.4, GL + 0.05, a + 7.1, GL + 2.5), 0.05)
        s.fill(d, A, "mensa", box(a + 3.6, GL + 3.05, a + 7.9, GL + 3.3), 2.92)


def torre(m, d, A, z):
    sockel(m, z, TORRE, 345.0, col=GREY)
    t.corpo(m, TORRE, 344.9, 350.2)
    t.tetto(m, TORRE, 350.0, (176, 174, 166), 0.2)
    s = lati(TORRE)["W"]
    s.fill(d, A, "scala", box(s.L / 2 - 0.8, 334.0, s.L / 2 + 0.8, 349.0), 0.03)


def bassa(m, d, A, z):
    """The low body at the foot of the wings: its roof stands out over the ramp on concrete posts."""
    top, u1 = 336.75, -41.4
    P = Polygon(BASSA[0]).union(Polygon(BASSA[1]))
    R = np.array(P.exterior.coords)[:-1]
    m.ring(CEM, R, 335.55, top, cem(), 4.0)
    m.poly_flat(CEM, R, 335.55, False, cem((166, 164, 158)), 4.0)
    t.m_flat(m, t.FLAT_MAT, P, top - 0.3, t.tint((112, 110, 104), t.FLAT_MEAN), 4.0)
    m.ring(CEM, np.array(P.buffer(-0.3, join_style="mitre").exterior.coords)[:-1], top - 0.3, top, cem(), 4.0, inward=True)
    t.m_flat(m, METAL, P.difference(P.buffer(-0.3, join_style="mitre")), top, (196, 198, 198))
    for a, b in (((u1, 96.0), (u1, 53.0)), ((-26.4, 96.0), (u1, 96.0)), ((-26.4, 71.0), (-26.4, 96.0)), ((u1, 53.0), (-36.6, 53.0))):
        s = Side(a, b)
        s.panel(m, CEM, box(0, low_ground(z, s) - 2.0, s.L, 335.6), cem((160, 158, 152)))
        if s.L > 30:
            for i in range(9):
                y = low_ground(z, s) if i % 4 == 1 else 333.4
                s.fill(d, A, "sala_porta" if i % 4 == 1 else f"nastro_l{i % 3}", box(1.6 + 4.7 * i, y, 4.6 + 4.7 * i, y + 2.0 + 0.4 * (i % 4 == 1)), 0.03)
    for v in np.arange(53.6, 96.0, 6.0):
        m.box(CEM, -43.6, -43.2, v - 0.2, v + 0.2, min(z(-43.4, v), 335.0) - 0.6, 335.55, cem(), 4.0)
    for v in (76.0, 83.0, 88.0):
        t.cassone(m, -33.0, v, top - 0.3, 1.8, 2.6, 1.1)
        t.sfiato(m, -38.5, v + 1.5, top - 0.3)


def pensilina(m, d, A, z):
    """The canopy of the lower door of the pavilion, towards the road."""
    m.box(CEM, -37.0, -28.2, 121.2, 129.2, 336.0, 336.45, cem(), 4.0)
    for v in (121.7, 128.7):
        m.box(CEM, -36.7, -36.4, v - 0.15, v + 0.15, z(-36.5, v) - 0.6, 336.0, cem(), 4.0)


# ------------------------------------------------------------------ the pavilion on the main road
def pavilion(m, d, A, z):
    """One storey towards the park, two over the car park on the road: a deep concrete fascia that stands out, under it white
    panels in a grey metal grid and a ribbon of windows with their blinds."""
    rng = np.random.default_rng(36)
    top, f0 = 345.5, 343.95
    body = np.array(Polygon(PADIGLIONE).buffer(-1.0, join_style="mitre").exterior.coords)[:-1]
    body = rett(body[:, 0].min(), body[:, 0].max(), body[:, 1].min(), body[:, 1].max())
    for s in lati(PADIGLIONE).values():
        s.panel(m, CEM, box(0, f0, s.L, top), cem())
    m.poly_flat(PLASTER, PADIGLIONE, f0, False, pl((188, 188, 182)), 4.0)
    for k, s in lati(body).items():
        low = low_ground(z, s, 1.2)
        n = int(round(s.L / 3.6))
        b = s.L / n
        s.panel(m, CEM, box(0, low - 2.0, s.L, f0), cem((150, 148, 142)))
        for lvl, (y0, y1) in enumerate(((340.55, f0), (337.0, 340.35))):
            if y0 < low - 1.5:
                continue
            for i in range(n):
                if z(*s.uv((i + 0.5) * b, 1.0)) > y0 + 1.6:
                    continue
                door = k == "E" and lvl == 0 and i == n // 2
                s.fill(m, A, "pad_porta" if door else f"pad{int(rng.integers(4))}", box(i * b, y0, (i + 1) * b, y1), 0.03)
        t.montanti(d, s, [i * b for i in range(n + 1)], max(low, 337.0), f0, 0.09, 0.09, (150, 148, 142))
    t.tetto(m, PADIGLIONE, top - 0.25, (96, 92, 84), 0.28, GREY, CEM, coping=(214, 216, 216))
    m.box(METAL, -20.6, -18.6, 158.0, 179.0, top - 0.2, top + 0.6, (204, 208, 210), skip=("-z",))
    m.box(METAL, -20.6, -15.0, 176.6, 179.0, top - 0.2, top + 0.6, (204, 208, 210), skip=("-z",))
    t.cassone(m, -14.9, 167.5, top - 0.25, 3.4, 5.0, 1.8, (120, 126, 130))
    t.cassone(m, -13.0, 162.0, top - 0.25, 4.4, 2.6, 1.9, (120, 126, 130))
    for v in (122.0, 125.5, 129.0, 143.0, 147.0, 151.5, 155.0):
        t.lucernario(m, -18.2, v, top - 0.25, 0.8, 0.8)


def annex(m, d, A, z):
    top = 343.7
    for k, s in lati(ANNESSO).items():
        s.panel(m, CEM, box(0, low_ground(z, s) - 2.0, s.L, top), cem())
        if s.L > 15:
            t.campate(m, A, s, 1.0, s.L - 1.0, 5, [(340.6, 342.6)], lambda i, j: f"nastro_l{i % 3}", 0.012)
    t.tetto(m, ANNESSO, top - 0.25, (96, 92, 84), 0.28)
    for u in (-17.0, -13.0, -9.0):
        t.sfiato(m, u, 185.6, top - 0.25, 0.3, 0.8)


# ------------------------------------------------------------------ the plaza
def px(P):
    """Pixels of the plan the plaza was drawn on (5 cm) to the frame F."""
    P = np.asarray(P, float)
    return np.column_stack(F.uv(np.column_stack([7049.9 + 0.05 * P[:, 0], 4085.1 - 0.05 * P[:, 1]])))


LINES = [((97, 60), (105, 480)), ((490, 60), (520, 650)), ((695, 100), (705, 410)), ((325, 690), (345, 1085)), ((518, 650), (540, 1060)), ((715, 650), (760, 1440)),
         ((215, 690), (225, 1085)), ((150, 1060), (155, 1290)), ((345, 1085), (352, 1280)), ((235, 1190), (245, 1470)), ((540, 1075), (548, 1180)),
         ((110, 65), (480, 60)), ((500, 270), (700, 260)), ((500, 360), (700, 352)), ((120, 378), (315, 375)), ((390, 665), (725, 650)), ((150, 785), (325, 778)),
         ((535, 765), (715, 752)), ((210, 882), (720, 855)), ((345, 970), (530, 960)), ((60, 1088), (745, 1058)), ((150, 1188), (345, 1180)), ((60, 1310), (530, 1275)),
         ((630, 1260), (755, 1250))]
SETTS = [[(352, 982), (425, 980), (432, 1062), (355, 1064)], [(450, 978), (525, 974), (532, 1056), (455, 1060)], [(530, 675), (605, 672), (608, 748), (535, 752)],
         [(628, 670), (708, 666), (712, 744), (632, 747)]]


def plaza(m, d, A, z):
    """The slabs of concrete that divide the asphalt of the plaza, fields of setts between them, benches, the park lamps."""
    g = t.shapely.union_all([t.striscia(px(q), 0.85) for q in LINES])
    t.posa(m, CEM, g, z, cem((198, 194, 180)), 0.045, 4.0, 3.0)
    for q in SETTS:
        t.posa(m, "mp_kit_porfido", Polygon(px(q)).difference(g), z, (190, 200, 206), 0.04, 2.5, 3.0)
    for q in ((440, 325), (440, 430), (135, 320), (140, 425), (150, 20), (430, 20)):
        u, v = px([q])[0]
        for e in (-0.75, 0.0, 0.75):
            t.panca(m, u, v + e, z(u, v), 2.1, 0.42, 0.74 if e == 0 else 0.45)
    for q in ((707, 705), (707, 783), (712, 845), (716, 908)):
        u, v = px([q])[0]
        t.panca(m, u, v, z(u, v), 0.45, 1.8, 0.45, (110, 108, 102))
    for q in ((757, 703), (65, 368), (300, 1112), (60, 1292)):
        lampione(m, *px([q])[0], z)


# ------------------------------------------------------------------ pictures
def rosso(rng, i, w, h, cols, trans=0.64):
    """Red steel windows: panes, a bar low down, here and there a blue curtain."""
    im = t.telaio(w, h, rng, cols, (trans,), RED, 6, base=(48, 56, 64), sky=62)
    d = ImageDraw.Draw(im)
    if i % 2:
        x = w * int(rng.integers(cols)) // cols + 6
        for q in range(0, w // cols - 14, 6):
            c = int(rng.integers(-14, 14))
            d.rectangle([x + q, 6, x + q + 5, h - 6], fill=(90 + c, 122 + c, 152 + c))
        d.rectangle([0, int(h * trans) - 3, w, int(h * trans) + 3], fill=RED)
    return im


def pad_cell(rng, i, w=360, h=340):
    """A bay of the pavilion: white panels under a ribbon of windows; blinds in grey slats."""
    im = Image.new("RGBA", (w, h), (226, 226, 222, 255))
    d = ImageDraw.Draw(im)
    f = (150, 146, 138)
    y1 = int(h * (0.62 if i == 3 else 0.36))
    im.paste(t.telaio(w, y1, rng, 4, (0.5,) if i == 3 else (), f, 7, base=(40, 50, 52), sky=50), (0, 0))
    if i in (1, 2):
        x0 = 0 if i == 1 else w // 2
        d.rectangle([x0, 0, x0 + w // 2, y1 - 4], fill=(96, 92, 86))
        for y in range(3, y1 - 4, 6):
            d.line([(x0, y), (x0 + w // 2, y)], fill=(66, 63, 59), width=2)
    for q in range(5):
        d.rectangle([w * q // 4 - 3, y1, w * q // 4 + 2, h], fill=f)
    for y in (y1, int(h * 0.72), h - 4):
        d.rectangle([0, y - 3, w, y + 3], fill=f)
    return im


def textures():
    rng = np.random.default_rng(30)
    A = dr.Atlas()
    for i in range(4):
        A.put(f"nastro{i}", rosso(rng, i, 170, 190, 2))
    im = Image.new("RGBA", (170, 190), RED + (255,))
    ImageDraw.Draw(im).rectangle([6, 6, 163, 183], fill=(214, 208, 192))
    A.put("nastro_b", im)
    for i in range(4):
        A.put(f"aula{i}", rosso(rng, i, 430, 190, 3))
    for i in range(3):
        A.put(f"nastro_l{i}", rosso(rng, i + 1, 300, 190, 3))
    for i in range(3):
        im = t.telaio(210, 260, rng, 1, (), (92, 104, 102), 8, base=(36, 48, 50), sky=56)
        A.put(f"sala{i}", im)
    im = Image.new("RGBA", (520, 300), (64, 76, 80, 255))                  # the fins and the dark glass between them
    d = ImageDraw.Draw(im)
    for x in range(0, 520, 58):
        c = int(rng.integers(-8, 8))
        d.rectangle([x, 0, x + 30, 300], fill=(112 + c, 158 + c, 166 + c))
        d.rectangle([x + 31, 0, x + 34, 300], fill=(30, 36, 40))
    A.put("lamelle", im)
    A.put("vetrata", t.telaio(520, 290, rng, 5, (0.3,), (70, 72, 72), 7, base=(40, 46, 50), sky=44))
    A.put("scala", t.telaio(110, 430, rng, 2, tuple(np.linspace(0.1, 0.9, 9)), (110, 116, 118), 4, base=(70, 100, 122), sky=60))
    im = t.telaio(270, 250, rng, 2, (0.18,), (60, 70, 70), 8, base=(30, 38, 40), sky=36)
    d = ImageDraw.Draw(im)
    for x in (122, 142):
        d.rectangle([x, 110, x + 5, 170], fill=(200, 202, 200))
    A.put("sala_porta", im)
    for i in range(4):
        A.put(f"pad{i}", pad_cell(rng, i))
    im = pad_cell(rng, 3)
    d = ImageDraw.Draw(im)
    d.rectangle([90, 0, 268, 336], fill=(34, 38, 40))
    d.rectangle([180, 40, 262, 336], fill=(54, 60, 62), outline=(150, 146, 138), width=5)
    A.put("pad_porta", im)
    for c, x in (("A", "Blocco A\nAule"), ("D", "Blocco D\nAula magna")):
        im = Image.new("RGBA", (140, 412), GREEN + (255,))
        d = ImageDraw.Draw(im)
        d.text((70, 60), c, font=font(t.INTER_B, 96), fill=(255, 255, 255), anchor="mm")
        d.rectangle([14, 130, 126, 210], fill=(244, 244, 240))
        d.multiline_text((70, 170), x, font=font(t.INTER_B, 20), fill=(30, 34, 30), anchor="mm", align="center")
        A.put(f"lastra{c}", im)
    im = Image.new("RGBA", (430, 26), (60, 62, 62, 255))
    ImageDraw.Draw(im).text((215, 13), "M E N S A", font=font(t.INTER_B, 22), fill=(244, 244, 238), anchor="mm")
    A.put("mensa", im)
    return t.files_of(A, rng), A


BUILDINGS = [
    t.edificio("Blocco", F, [BLOCK], 326.0, 366.0, block, cut=1.8),
    t.edificio("Barra", F, [BARRA], 328.0, 366.0, bar, cut=1.8),
    t.edificio("Scale", F, list(SCALE), 326.0, 366.0, stairs, cut=1.8),
    t.edificio("Sala", F, [SALA, SCALEA], 330.0, 357.0, hall, cut=1.8),
    t.edificio("AlaSud", F, [ALA_S], 326.0, 353.0, wing(ALA_S, "ES"), cut=3.0),
    t.edificio("AlaNord", F, [ALA_N], 326.0, 353.0, wing(ALA_N, "NE"), cut=1.8),
    t.edificio("Mensa", F, [MENSA], 330.0, 357.0, mensa, cut=4.0),
    t.edificio("Bassa", F, list(BASSA), 326.0, 340.0, bassa, cut=1.8),
    t.edificio("Pensilina", F, [PENSILINA], 326.0, 338.5, pensilina, cut=2.5),
    t.edificio("Torre", F, [TORRE], 326.0, 354.0, torre),
    t.edificio("Padiglione", F, [PADIGLIONE], 330.0, 350.0, pavilion, cut=2.0),
    t.edificio("Annesso", F, [ANNESSO], 332.0, 349.0, annex, cut=1.8),
]
GROUND_PARTS = [t.edificio("Piazza", F, [rett(0, 1, 0, 1)], 0.0, 0.1, plaza)]
