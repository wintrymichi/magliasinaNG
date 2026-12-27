"""The shopping centre itself (serfontana.py): the white hall of 1974 on its concrete band, the black tower with the yellow
letters, the way in under the yellow lattice, the car park on the roof with the bridge that leads up to it, the upper
delivery deck to the east. It is the look from before the renovation of 2025. Outline and heights from swisstopo's
orthophoto and surface model, the faces from photographs (docs/serfontana_foto.md). Every name on it is a parody.
"""
import math

import cadenazzo_kit as k
import lugano_sud_kit as c
import numpy as np
import passaggi as pa
import serfontana_kit as sf
import shapely
import stazioni_kit as sk
from cadenazzo_kit import bx, sides
from case_kit import INTER_B, INTER_BL, PLASTER, curtain_cell
from lugano_sud_kit import LAMIERA, METAL, lato, pl
from PIL import Image, ImageDraw
from serfontana_kit import ANTRACITE, BRUNO, CEM, COPERTINA, GIALLO, GRIGIO, PAN, SCURO, SOL, WHITE
from shapely.geometry import LineString, Point, Polygon, box

SOTTO, BANDA0, BANDA1, TETTO, PARAPETTO = 252.5, 258.7, 260.2, 269.4, 270.2
SPORGE = 1.8                                       # how far the concrete band stands out
CORTILE = 263.6                                    # the upper delivery deck

# the hall, counterclockwise from its south-west corner
CONTORNO = [(50.0, -4.0), (120.0, 3.4), (152.0, 6.5), (157.0, 6.0), (178.0, 8.6), (178.6, 6.0), (184.5, 6.4), (189.0, 17.0), (193.0, 27.3), (184.0, 36.8), (187.0, 46.8),
            (181.0, 52.5), (173.5, 54.0), (160.0, 73.5), (157.0, 79.5), (153.0, 83.0), (119.0, 80.0), (113.0, 72.7), (57.0, 67.0), (52.0, 74.7), (43.0, 72.5),
            (34.0, 54.0), (39.0, 49.0), (36.5, 44.0), (37.0, 31.0), (39.0, 12.0)]
# what the level had there before (OpenStreetMap's outline), a few metres off to the west and north
VECCHIO = [(31.1, 51.8), (34.4, 47.5), (33.5, 44.1), (30.6, 40.0), (31.4, 33.4), (35.6, 31.4), (37.5, 8.9), (47.0, -6.4), (121.7, 1.0), (151.3, 5.4), (156.4, 2.7), (184.5, 6.3),
           (188.9, 16.8), (192.4, 29.0), (199.4, 30.2), (199.1, 32.7), (196.5, 32.4), (180.6, 53.7), (174.0, 52.9), (160.1, 72.3), (163.1, 73.1), (164.7, 75.8), (155.6, 87.6), (152.5, 87.1),
           (151.4, 84.5), (118.8, 81.0), (113.2, 73.6), (52.2, 66.7), (48.3, 73.1), (44.3, 72.1), (38.6, 70.7)]
# and the pieces of it that stood outside that outline: the old tower, the wall along the bridge, the corner on Viale Serfontana
VECCHIA_TORRE = [(23.0, 37.0), (37.0, 37.0), (37.0, 52.5), (23.0, 52.5)]
VECCHIO_NORD = [(36.0, 64.0), (112.0, 70.5), (121.0, 77.5), (150.0, 80.0), (160.0, 74.0), (170.0, 74.0), (160.0, 92.0), (150.0, 91.0), (118.0, 85.5), (108.0, 77.0), (54.0, 71.5), (49.0, 77.0), (36.0, 74.0)]
VECCHIO_EST = [(158.0, 70.0), (173.0, 49.0), (181.0, 46.0), (186.0, 51.0), (182.0, 58.0), (176.0, 57.0), (164.0, 74.0)]
# the blocks on the roof: outline and top
NORD = [(53.0, 62.5), (48.0, 51.5), (55.0, 41.7), (89.0, 45.5), (88.0, 55.5), (107.5, 57.0), (111.0, 68.5)], 273.6
MEZZO = [(60.8, 32.5), (68.3, 22.3), (125.0, 29.0), (127.0, 35.5), (123.5, 39.5), (108.8, 37.6)], 274.6
EST = [(157.0, 6.0), (178.0, 8.6), (178.6, 6.0), (184.5, 6.4), (189.0, 17.0), (193.0, 27.3), (184.0, 36.8), (162.0, 34.0), (162.5, 25.5), (154.0, 24.5)], 274.7
SCALA = [(146.0, 77.0), (153.0, 77.0), (157.0, 79.5), (153.0, 83.0), (146.0, 82.4)], 272.0
CASOTTO = [(177.0, 47.0), (184.6, 38.8), (187.0, 46.8), (181.0, 52.5), (175.0, 53.7)], 271.9
LIFT = [(111.4, 40.2), (115.0, 40.6), (114.4, 47.2), (111.0, 46.8)], 272.6
ANNESSO = [(153.4, 83.4), (157.4, 79.8), (160.6, 73.8), (165.8, 74.4), (158.4, 86.0), (154.0, 86.0)], 268.0       # low, by Viale Serfontana
PUNTA = [(193.3, 27.6), (199.6, 28.6), (199.2, 31.2), (190.4, 38.4), (185.0, 36.6)], 268.9
DECK = [(152.4, 6.5), (153.2, 3.0), (160.0, -5.0), (172.0, -3.8), (187.0, -1.8), (200.0, 0.8), (200.0, 23.0), (192.8, 26.8), (189.0, 17.0), (184.5, 6.4), (178.6, 6.0),
        (178.0, 8.6), (157.0, 6.0)]
TORRE, FUSTO, ANELLO = (36.6, 37.2), 2.95, 4.2
RAMPA = [(123.4, 80.2, 269.42), (124.9, 83.6, 269.3), (128.4, 91.5, 268.75), (131.9, 99.4, 268.0), (135.2, 106.8, 267.3), (137.4, 111.8, None)]
RAMPA_W = 8.0
TETTOIA = [(117.6, 3.2), (117.6, -6.2), (125.4, -6.2), (125.4, 4.0)]
VETRO = [(103.0, 1.6), (103.6, -4.4), (117.4, -4.4), (117.4, 3.2)]
TERRAZZA = [(100.6, -4.6), (101.4, -10.6), (112.0, -10.6), (117.0, -7.0)]
TECNICO = [(28.4, 72.0), (40.6, 72.4), (33.2, 55.0), (31.2, 54.6)]


def pannelli(m, s, z0, z1, col=WHITE, bay=9.6, x0=0.0, x1=None):
    """The white wall: bays of four panels between dark upright strips."""
    x1 = s.L if x1 is None else x1
    L = x1 - x0
    n = max(1, int(round(L / bay)))
    w = L / n
    pan = max(1, int(round((w - 0.5) / 2.25)))
    for i in range(n):
        a, b = x0 + i * w + (0.25 if i else 0.0), x0 + (i + 1) * w - (0.25 if i < n - 1 else 0.0)
        s.panel(m, PAN, box(a, z0, b, z1), col, 0.0, uvs=lambda x, z, a=a, b=b: ((x - a) / (b - a) * pan / 2, (z - z1) / 10.0))
        if i:
            s.box(m, x0 + i * w - 0.25, x0 + i * w + 0.25, z0, z1, BRUNO, -0.1, -0.12, METAL)
            for e in (-0.25, 0.25):
                x = x0 + i * w + e
                m.face(METAL, s.P(x, z0, 0), s.P(x, z1, 0), s.P(x, z1, -0.12), s.P(x, z0, -0.12), (*(-np.sign(e) * s.d), 0), (40, 32, 28))
    return n, w


def fascia(m, s, x0, x1, ends=(False, False)):
    """The concrete band at the first floor: its face, its top and its soffit."""
    o = SPORGE
    e0, e1 = x0 - (o * 0.42 if ends[0] else 0), x1 + (o * 0.42 if ends[1] else 0)
    s.panel(m, CEM, box(e0, BANDA0, e1, BANDA1), GRIGIO, o, uvs=lambda x, z: (x / 5.0, (z - BANDA1) / 5.0))
    P = lambda x, z, q: s.P(x, z, q)
    m.face(CEM, P(x0, BANDA1, 0), P(x1, BANDA1, 0), P(e1, BANDA1, o), P(e0, BANDA1, o), (0, 0, 1), GRIGIO, 5.0)
    m.face(CEM, P(x0, BANDA0, 0), P(x1, BANDA0, 0), P(e1, BANDA0, o), P(e0, BANDA0, o), (0, 0, -1), SCURO, 5.0)
    for x, sg, q in ((e0, -1, ends[0]), (e1, 1, ends[1])):
        if not q:
            m.face(CEM, P(x, BANDA0, 0), P(x, BANDA0, o), P(x, BANDA1, o), P(x, BANDA1, 0), (*(sg * s.d), 0), GRIGIO, 5.0)


def parapetto(m, s, x0=0.0, x1=None):
    """The roof's edge: the wall goes on up to it, inside and on top a metal cap."""
    t = lato(s.uv(x0), s.uv(s.L if x1 is None else x1))
    c.coping(m, t, TETTO - 0.05, PARAPETTO, COPERTINA, 0.35, 0.05)


BEIGE, FINESTRE = (196, 178, 146), (44, 48, 52)


def piano_terra(m, d, A, s, x0, x1, z, doors=()):
    """The ground floor under the band: beige plaster, a dark strip of windows under the soffit, gates and doors at `doors` [(x, w, h, cell)]."""
    op = [(sk.rect(x, z(*s.uv(x, 1.0)) + 0.04 + up, w, h), cell) for x, w, h, cell, up in doors]
    s.wall(m, d, A, [(SOTTO, BANDA0, BEIGE)], op, reveal=0.2, s0=x0, s1=x1)
    for a, b in _liberi(x0 + 0.6, x1 - 0.6, [(x - w / 2 - 0.3, x + w / 2 + 0.3) for x, w, h, _, up in doors if h + up > 2.7]):
        s.box(m, a, b, 257.65, 258.55, FINESTRE, 0.04, 0.0, METAL)
        for x in np.arange(a + 1.2, b - 0.4, 1.2):
            s.box(d, x - 0.03, x + 0.03, 257.65, 258.55, (90, 92, 94), 0.07, 0.04, METAL)


def _liberi(a, b, busy):
    """What is left of a .. b without the pieces `busy`."""
    out, x = [], a
    for p, q in sorted(busy):
        if p > x:
            out.append((x, min(p, b)))
        x = max(x, q)
    return [(p, q) for p, q in out + [(x, b)] if q - p > 0.8]


def insegne(m, d, A, s, L):
    """Boards on a wall: [(x, foot, w, h, cell)]; cell 'c:' letters cut out, without a board."""
    for x, z, w, h, cell in L:
        if cell.startswith("c:"):
            k.letters3d(d, A, s, x, z, w, h, cell[2:], 0.2)
        else:
            c.insegna(m, d, A, s, x, z, w, h, cell, 0.22)


def scala_nera(m, d, s, x, z1, z0, run=6.0, o=2.6, w=1.1):
    """A black steel stair along a wall from the door at x, z1 down to z0, its landing o metres out."""
    n = max(4, int(round((z1 - z0) / 0.19)))
    dark = (44, 46, 50)
    bx(m, s, x - 1.0, x + 1.0, z1 - 0.12, z1, dark, o, 0.0)
    for i in range(n):
        a = x + 1.0 + i * run / n
        bx(m, s, a, a + run / n + 0.03, z1 - (i + 1) * (z1 - z0) / n - 0.05, z1 - (i + 1) * (z1 - z0) / n, dark, o, o - w)
    P = lambda a, zz, q: (*s.uv(a, q), zz)
    for q in (o, o - w):
        k.tube(m, [P(x + 1.0, z1 - 0.1, q), P(x + 1.0 + run, z0, q)], 0.08, dark, 6)
        for h in (1.0, 0.5):
            k.tube(d, [P(x + 1.0, z1 + h, q), P(x + 1.0 + run, z0 + h, q)], 0.028, dark, 5)
    for h in (1.0, 0.5):
        k.tube(d, [P(x - 1.0, z1 + h, 0.0), P(x - 1.0, z1 + h, o), P(x + 1.0, z1 + h, o)], 0.028, dark, 5)
    for a in np.linspace(0, 1, 5):
        k.tube(d, [P(x + 1.0 + a * run, z1 + (z0 - z1) * a, o), P(x + 1.0 + a * run, z1 + (z0 - z1) * a + 1.0, o)], 0.025, dark, 5)


def _lato(i):
    return sides(CONTORNO)[i]


def centro(m, d, A, z):
    P = k.ccw(CONTORNO)
    S = {tuple(np.round(s.a, 2)): s for s in sides(P)}
    s_of = lambda a: S[tuple(np.round(a, 2))]
    # --- south: the loading yard, the way in, the terrace garden
    s = s_of(CONTORNO[0])
    pannelli(m, s, BANDA1, PARAPETTO)
    parapetto(m, s)
    x_in = (53.4, 67.4)                                                        # the open front between the ground floor walls
    fascia(m, s, 0, x_in[0], (True, False))
    fascia(m, s, 75.4 - 0.3, s.L, (False, False))
    dz = 1.1                                                                  # the loading ramp's height
    piano_terra(m, d, A, s, 0, x_in[0], z, [(3.0, 1.1, 2.2, "porta_b", 0), (6.4, 3.4, 3.2, "serranda", 0), (12.0, 1.1, 2.1, "porta_b", dz), (16.5, 3.6, 2.6, "serranda", dz),
                                            (23.0, 3.6, 2.6, "serranda", dz), (29.5, 3.6, 2.6, "serranda", dz), (36.0, 3.6, 2.6, "serranda", dz), (41.0, 1.1, 2.1, "porta_b", dz),
                                            (47.0, 3.4, 3.2, "serranda", 0)])
    g = z(*s.uv(24, 4))
    bx(m, s, 10.0, 43.0, g - 0.6, g + dz, SCURO, 2.6, 0.0, CEM)                      # the loading platform with its edge
    m.face(CEM, s.P(10, g + dz, 0), s.P(43, g + dz, 0), s.P(43, g + dz, 2.6), s.P(10, g + dz, 2.6), (0, 0, 1), GRIGIO, 5.0)
    s.box(d, 10.0, 43.0, g + dz - 0.22, g + dz - 0.02, GIALLO, 2.62, 2.58, METAL)
    _raffreddatori(m, d, A, s, 49.6 - 11.0, g)
    # the entrance: a dark hall behind the glass doors
    a0, a1 = x_in[1] + 0.2, 75.2
    s.wall(m, d, A, [(SOTTO, BANDA1, (120, 116, 108))], [(sk.rect((a0 + a1) / 2, z(*s.uv(71, 1)) + 0.04, 6.4, 2.9), "porta")], reveal=0.25, s0=x_in[1], s1=75.4)
    s.wall(m, d, A, [(SOTTO, BANDA1, BEIGE)], [], s0=x_in[0], s1=x_in[1])
    insegne(m, d, A, s, [(4.6, 266.9, 6.6, 2.3, "mmm"), (4.6, 265.5, 6.6, 1.1, "mercatone"), (4.6, 264.2, 4.6, 1.0, "casami"), (4.6, 262.7, 6.4, 1.2, "dosen"), (14.4, 265.9, 6.4, 1.9, "c:ubz"),
                         (24.0, 266.6, 5.2, 2.0, "disconto"), (24.0, 264.6, 4.4, 1.3, "mondo"), (27.2, 264.4, 1.5, 1.5, "croce"), (33.8, 266.4, 4.8, 1.7, "c:fusto"), (33.8, 264.4, 4.6, 1.1, "viaggi"),
                         (43.0, 266.2, 3.2, 2.2, "cb"), (43.0, 263.4, 4.6, 1.7, "c:coup"), (58.6, 264.9, 19.0, 3.4, "c:grande")])
    for x in (18.6, 39.2):
        zz = 262.6
        s.fill(d, A, "porta_n", box(x - 0.5, zz, x + 0.5, zz + 2.1), 0.02)
        scala_nera(m, d, s, x, zz, BANDA1 + 0.02, 4.2, 1.7)
    # --- south-east: the garden terrace, more boards
    t = s_of(CONTORNO[1])
    pannelli(m, t, BANDA1, PARAPETTO)
    parapetto(m, t)
    fascia(m, t, 0, t.L)
    cells = ["g0", "g1", "g2", "g3"]
    t.wall(m, d, A, [(SOTTO, BANDA0, (150, 146, 136))], k.row(t.L, 8, z(*t.uv(12, 1)) + 0.3, 3.3, 2.5, cells, 1.4, t.L - 1.0), reveal=0.12)
    insegne(m, d, A, t, [(9.6, 266.6, 8.6, 2.0, "tigata"), (9.6, 264.2, 8.6, 2.0, "noeplanet"), (20.6, 266.5, 6.0, 1.9, "c:mmm_o"), (20.6, 265.2, 6.0, 0.95, "c:mercatone_v")])
    # --- the wall behind the upper delivery deck, three storeys at the east block
    for a in CONTORNO[2:8]:
        e = s_of(a)
        top = EST[1] if a != CONTORNO[2] else PARAPETTO
        if e.L > 3:
            e.wall(m, d, A, [(CORTILE - 1.0, CORTILE + 0.7, (150, 148, 142))], [], mat=PLASTER)
            pannelli(m, e, CORTILE + 0.7, top)
        else:
            e.panel(m, PAN, box(0, CORTILE - 1.0, e.L, top), WHITE)
    e = s_of(CONTORNO[3])
    for x in (4.0, 10.0, 16.0):
        g = CORTILE + 0.03
        bx(m, e, x - 2.0, x + 2.0, g, g + 3.7, (70, 74, 78), 0.14, 0.0)
        e.fill(d, A, "serranda", box(x - 1.8, g, x + 1.8, g + 3.5), 0.16)
    bx(m, e, 1.0, 19.0, CORTILE + 4.3, CORTILE + 4.55, (60, 62, 66), 2.2, 0.0)
    e = s_of(CONTORNO[7])
    c.insegna(m, d, A, e, 5.4, 270.4, 8.4, 2.4, "mmm")
    c.insegna(m, d, A, s_of(CONTORNO[6]), 5.6, 270.6, 7.0, 2.2, "fai")
    # --- north and north-east, over the yard and the road
    for a in CONTORNO[8:20]:
        e = s_of(a)
        base = min(z(*e.uv(x, 0.6)) for x in np.linspace(0.2, e.L - 0.2, 5)) - 0.8
        top = EST[1] if a == CONTORNO[8] else CASOTTO[1] if a in (CONTORNO[9], CONTORNO[10]) else SCALA[1] if a == CONTORNO[14] else PARAPETTO
        long_ = a == CONTORNO[17]
        doors = [(6.0, 3.6, 3.4, "serranda"), (12.0, 3.6, 3.4, "serranda"), (18.4, 1.1, 2.2, "porta_n"), (27.0, 3.6, 3.4, "serranda"), (38.0, 3.6, 3.4, "serranda"), (46.0, 1.1, 2.2, "porta_n")] if long_ else []
        sf.cemento(m, e, base, 265.9)
        pannelli(m, e, 265.9, top)
        for x, w, h, cell in doors:
            g = z(*e.uv(x, 1.0)) + 0.03
            bx(m, e, x - w / 2 - 0.15, x + w / 2 + 0.15, g, g + h + 0.15, (70, 74, 78), 0.1, 0.0)
            e.fill(d, A, cell, box(x - w / 2, g, x + w / 2, g + h), 0.12)
        if a == CONTORNO[15]:                                                  # the gap where the ramp comes in
            p = [e.uv(0) @ e.d, *(np.dot(np.array(q), e.d) for q in _bocca())]
            x0, x1 = sorted(q - p[0] for q in p[1:])
            parapetto(m, e, 0, x0)
            parapetto(m, e, x1, e.L)
            GAP[:] = [e, x0, x1]
        elif top == PARAPETTO:
            parapetto(m, e)
    # --- west, by the road
    for a in CONTORNO[20:]:
        e = s_of(a)
        low = a in (CONTORNO[24], CONTORNO[25], CONTORNO[23])
        pannelli(m, e, BANDA1, PARAPETTO)
        parapetto(m, e)
        if low:
            piano_terra(m, d, A, e, 0, e.L, z)
            fascia(m, e, 0, e.L, (a != CONTORNO[23], True))
        else:
            sf.cemento(m, e, 258.0, BANDA1)
    e = s_of(CONTORNO[25])
    insegne(m, d, A, e, [(3.4, 266.6, 4.4, 2.4, "maier"), (3.4, 265.0, 4.6, 1.2, "mondo"), (3.8, 262.9, 1.8, 1.8, "croce"), (9.8, 263.8, 3.6, 2.6, "cb"),
                         (16.0, 266.9, 5.2, 1.9, "c:mmm_o"), (16.0, 265.7, 5.2, 0.9, "c:mercatone_v"), (16.0, 264.4, 3.4, 0.9, "clock"), (16.0, 262.5, 5.0, 1.6, "c:fusto")])
    e = s_of(CONTORNO[24])
    insegne(m, d, A, e, [(5.6, 264.6, 6.4, 2.0, "tigata"), (14.4, 264.4, 5.4, 2.0, "c:coup")])
    _tetto(m, d, A, z)
    _ingresso(m, d, A, z, s)


GAP = [None, 0, 0]


def _bocca():
    """The two edges of the ramp where it reaches the roof."""
    p, q = np.array(RAMPA[0][:2]), np.array(RAMPA[1][:2])
    t = (q - p) / np.hypot(*(q - p))
    n = np.array([t[1], -t[0]]) * (RAMPA_W / 2 - 0.2)
    return p - n, p + n


def _raffreddatori(m, d, A, s, x, g):
    """A row of cooling units with their fans on the loading yard."""
    for i in range(3):
        a = x + i * 1.75
        bx(m, s, a, a + 1.65, g + 0.35, g + 2.5, (214, 216, 214), 1.5, 0.5)
        s.box(m, a, a + 1.65, g + 2.48, g + 2.5, (214, 216, 214), 1.5, 0.5, METAL)
        s.fill(d, A, "ventola", box(a + 0.1, g + 0.6, a + 1.55, g + 2.3), 1.515)
        for q in (0.15, 1.5):
            bx(m, s, a + q - 0.05, a + q + 0.05, g - 0.2, g + 0.35, (90, 92, 94), 1.4, 0.6)


def _tetto(m, d, A, z):
    """The car park on the roof with the blocks that stand on it."""
    blocks = [NORD, MEZZO, EST, SCALA, CASOTTO, LIFT]
    U = Polygon(CONTORNO)
    for q, _ in blocks:
        U = U.difference(Polygon(q).buffer(0.01))
    sk.m_flat(m, SOL, U, TETTO, WHITE, 10.0)
    lam = (172, 182, 192)
    for (q, top), kind in zip(blocks, ("n", "m", "e", "s", "s", "l")):
        for e in sides(q):
            mid = (e.a + e.b) / 2
            if kind in "es" and LineString(CONTORNO + CONTORNO[:1]).distance(LineString([e.a, e.b]).centroid) < 0.6:
                c.coping(m, e, top - 0.3, top, COPERTINA, 0.35, 0.05)             # the hall's own wall goes on up
                continue
            if kind == "e":
                pannelli(m, e, TETTO, top)
            else:
                c.pelle(m, e, TETTO, top, lam if kind != "l" else (58, 62, 68), LAMIERA, tile=(1.6, 1.6))
            c.coping(m, e, top - 0.3, top, COPERTINA, 0.35, 0.05)
            if kind in "nm" and e.L > 9:
                n = int(e.L // 9)
                for i in range(n):
                    x = (i + 0.5) * e.L / n
                    if i % 3 == 1:
                        bx(m, e, x - 1.4, x + 1.4, TETTO, TETTO + 2.6, (70, 74, 78), 0.1, 0.0)
                        e.fill(d, A, "porta", box(x - 1.3, TETTO + 0.03, x + 1.3, TETTO + 2.5), 0.12)
                        bx(m, e, x - 1.9, x + 1.9, TETTO + 2.75, TETTO + 2.87, (60, 62, 66), 1.4, 0.0)
                    else:
                        e.fill(d, A, "s0", box(x - 2.1, TETTO + 1.3, x + 2.1, TETTO + 2.5), 0.05)
            elif kind == "l" and mid[1] < 41:
                e.fill(d, A, "porta_n", box(1.0, TETTO + 0.03, 2.6, TETTO + 2.2), 0.03)
        c.tetto(m, q, top - 0.3, (186, 182, 170))
    # solar rows, the glass lantern, the plants on the blocks
    t = np.array([0.9947, 0.1027])
    for a, L, n in (((55.0, 46.0), 30.0, 8), ((68.0, 57.0), 19.5, 5), ((88.6, 58.6), 17.0, 5)):
        c.solare(m, a, t, L, n * 1.42, NORD[1] - 0.3, n, 8.0)
    for i in range(12):                                                            # the panels of the east block stand in columns
        u = 158.0 + i * 2.3
        v0, v1 = 10.4 + i * 0.12, 24.0 + i * 0.12
        c.solare(m, (u + 2.0, v0), (0.06, 1.0), min(v1, 32.0) - v0, 2.0, EST[1] - 0.3, 1, 6.0)
        if 2 < i < 11:
            c.solare(m, (u + 3.0, v1 + 1.4), (0.06, 1.0), 7.2, 2.0, EST[1] - 0.3, 1, 6.0)
    _lanterna(m, d, A)
    for q, h in (((80.0, 28.6), 1.7), ((86.0, 29.4), 1.2), ((115.0, 33.0), 1.5), ((119.0, 33.4), 1.1)):
        c.scatola(m, c.rett(q, t, 3.4, 2.2), MEZZO[1] - 0.3, MEZZO[1] + h, (196, 200, 202))
    c.scatola(m, c.rett((63.0, 58.6), t, 6.6, 4.6), NORD[1] - 0.3, NORD[1] + 0.8, (176, 178, 176))
    c.scatola(m, c.rett((183.0, 9.6), t, 4.0, 3.0), EST[1] - 0.3, EST[1] + 1.4, (206, 208, 208))
    # the bays, the yellow ways for people, the arrows
    st = lambda a, along, n, **kw: sf.stalli(d, a, along, n, TETTO, **kw)
    S = np.array([0.9944, 0.1057])
    st((53.0, 2.0), S, 38, depth=-5.0)                                               # along the south wall
    st((62.0, 13.0), S, 34, both=True)
    st((62.0 + 34 * 2.5 + 3.0, 8.0), (0.06, 1.0), 6, both=False)
    st((128.0, 51.0), S, 13, both=True)
    st((121.5, 65.0), S, 15, both=True)
    st((92.0, 47.8), S, 7, depth=5.0)
    st((41.2, 14.0), (-0.1, 1.0), 7, side=-1, depth=-5.0)
    for a, b in (((74.0, 6.0), (72.6, 20.4)), ((117.0, 10.0), (115.8, 26.0)), ((128.0, 40.6), (160.0, 44.4)), ((148.4, 27.0), (147.0, 58.0)), ((112.0, 70.6), (145.0, 73.4)), ((123.0, 47.0), (127.0, 60.0))):
        sf.zebra(d, a, b, TETTO, 1.8)
    for p, e in (((120.0, 76.0), (-0.4, -1.0)), ((126.0, 72.0), (0.4, 1.0)), ((60.0, 7.6), (1.0, 0.1)), ((100.0, 19.8), (-1.0, -0.1)), ((134.0, 59.0), (1.0, 0.1)), ((46.0, 30.0), (0.0, -1.0))):
        sf.freccia(d, p, e, TETTO)
    for u, v, o in ((52.0, 20.0, (1, 0)), (96.0, 9.0, (0, 1)), (138.0, 12.0, (0, 1)), (140.0, 46.0, (0, 1)), (165.0, 47.0, (-1, 0)), (134.0, 78.6, (0, -1)), (46.0, 60.0, (1, 0))):
        k.lamp(m, d, u, v, TETTO, 6.0, o, 1.2)
        m.box(CEM, u - 0.4, u + 0.4, v - 0.4, v + 0.4, TETTO, TETTO + 0.5, GRIGIO, skip=("-z",))


def _lanterna(m, d, A):
    """The glass roof over the hall's court, two slopes."""
    P = [(98.6, 26.0), (106.6, 26.9), (105.6, 36.9), (97.6, 35.9)]
    z0, z1 = MEZZO[1] - 0.3, MEZZO[1] + 1.2
    m.ring(METAL, P, z0, z0 + 0.5, (226, 228, 228))
    r0, r1 = (np.array(P[0]) + P[1]) / 2, (np.array(P[3]) + P[2]) / 2
    u0, v0, u1, v1 = A.uv("vetrata")[0] + A.uv("vetrata")[2]
    for a, b, f in ((P[3], P[0], 1), (P[1], P[2], -1)):
        p, q = (r0, r1) if f == 1 else (r1, r0)
        n = np.array([-1.0, -0.1]) * f
        m.face(sk.ATLAS, (*a, z0 + 0.5), (*b, z0 + 0.5), (*p, z1), (*q, z1), (*(n * 0.3), 1.0), WHITE, uvs=[(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
    for a, b, r in ((P[0], P[1], r0), (P[2], P[3], r1)):
        n = np.array([0.1, -1.0]) if r is r0 else np.array([-0.1, 1.0])
        m.tri(METAL, [m.F.W(*a, z0 + 0.5), m.F.W(*b, z0 + 0.5), m.F.W(*r, z1)], (*n, 0), [(0, 0)] * 3, (226, 228, 228))


def _ingresso(m, d, A, z, s):
    """The way in: the lattice roof in yellow, the concrete pylon with its fin, the glass restaurant with its terrace."""
    zt = 260.2
    # the lattice: chords, girders both ways, the grey edge
    x0, y0, x1, y1 = TETTOIA[1][0], TETTOIA[1][1], TETTOIA[2][0], 3.4
    for u in np.linspace(x0 + 0.1, x1 - 0.1, 6):
        sk.girder(d, A, "traliccio", (u, y0), (u, y1), zt - 1.25, zt - 0.3)
    for v in np.linspace(y0 + 0.1, y1 - 0.1, 7):
        sk.girder(d, A, "traliccio", (x0, v), (x1, v), zt - 1.25, zt - 0.3)
    P = k.ccw(TETTOIA)
    for e in sides(P):
        if e.n[1] < 0.9:
            bx(m, e, 0, e.L, zt - 0.35, zt + 0.45, (176, 180, 184), 0.05, -0.15)
    m.poly_flat(METAL, P, zt + 0.05, True, (150, 152, 152))
    m.poly_flat(METAL, P, zt - 0.28, False, (214, 204, 150))
    # the glass box of the restaurant
    V = k.ccw(VETRO)
    for e in sides(V):
        if e.n[1] > 0.5:
            continue
        gz = z(*e.uv(e.L / 2, 1.0))
        c.vetrine(m, d, A, e, gz + 0.1, 259.3 - gz - 0.1, ("ristoro", "s1", "ristoro2"), 0.05, e.L - 0.05, 2.7, 0.1)
        bx(m, e, -0.1, e.L + 0.1, 259.25, 260.25, (178, 182, 186), 0.12, 0.0)
        e.box(m, 0, e.L, gz - 1.0, gz + 0.12, SCURO, 0.0, -0.1, CEM)
    m.poly_flat(METAL, V, 260.2, True, (150, 152, 152))
    c.insegna(m, d, A, _verso_sud(V), 7.0, 259.4, 5.4, 0.7, "bistro", 0.2)
    # the pylon: two concrete slabs, the yellow fin between them
    for u in (125.7, 127.3):
        g1 = z(u, -5.6)
        sf.blocco(m, [(u, -6.6), (u + 0.95, -6.6), (u + 0.95, -4.9), (u, -4.9)], g1 - 0.6, 273.4 if u < 126 else 272.8)
    tri = [(-4.9, 275.2), (-10.6, z(127.0, -10.6) - 0.1), (-4.9, z(127.0, -5.0) - 0.1)]
    for f in (1, -1):
        m.tri(METAL, [m.F.W(126.98 + f * 0.09, v, h) for v, h in tri], (f, 0, 0), [(0, 0)] * 3, (240, 232, 70))
    for (va, za), (vb, zb) in zip(tri[:2], tri[1:]):
        m.face(METAL, (126.89, va, za), (127.07, va, za), (127.07, vb, zb), (126.89, vb, zb), (0, za - zb, abs(vb - va)) if za > zb else (0, 0, -1), (228, 220, 60))
    for i in range(4):                                                           # the stays to the lattice roof
        k.tube(d, [(125.75, -5.6, 272.2 - i * 1.1), (118.4 + i * 1.6, -5.8, zt + 0.45)], 0.025, (60, 62, 64), 5)
    # the terrace: concrete walls, white tube rails, umbrellas
    for a, b in zip(TERRAZZA[:-1], TERRAZZA[1:]):
        za, zb = z(*a), z(*b)
        sf.muretto(m, a, b, za, zb, 1.0, 0.25)
    sf.ringhiera(m, [np.array(p) + (0.0, 0.12) for p in TERRAZZA], lambda u, v: z(u, v) + 1.0, 0.32, bars=(1.0,), r=0.05, step=2.6)
    for u, v in ((104.5, -7.8), (109.0, -7.8), (113.0, -6.9)):
        sk.umbrella(m, u, v, z(u, v), 1.6, (128, 112, 96))


def _verso_sud(P):
    return max((e for e in sides(P) if e.n[1] < -0.9), key=lambda e: e.L)


def torre(m, d, A, z):
    """The black tower of the name, six-sided, with the white ring of boards."""
    cx, cy = TORRE
    hexa = lambda r: [(cx + r * math.cos(math.radians(60 * i)), cy + r * math.sin(math.radians(60 * i))) for i in range(6)]
    for i, e in enumerate(sides(hexa(FUSTO))):
        e.panel(m, METAL, box(0, 254.5, e.L, 290.0), ANTRACITE)
        e.box(d, 0.0, 0.05, 254.5, 290.0, (34, 36, 40), 0.02, 0.0, METAL)
        if i in (0, 3, 4):                                                     # the letters, from the bottom up
            u0, v0, u1, v1 = A.uv("nome")[0] + A.uv("nome")[2]
            x0, z0, w, h = e.L / 2 - 1.12, 262.4, 2.24, 17.2
            e.panel(d, sk.CUT, box(x0, z0, x0 + w, z0 + h), WHITE, 0.06, uvs=lambda x, zz: (u0 + (zz - z0) / h * (u1 - u0), v1 - (x - x0) / w * (v1 - v0)))
    m.poly_flat(METAL, hexa(FUSTO), 290.0, True, (70, 72, 76))
    H = hexa(ANELLO)
    for i, e in enumerate(sides(H)):
        bx(m, e, 0, e.L, 281.0, 284.6, (238, 238, 236), 0.0, -0.3)
        e.fill(d, A, ("cb", "fusto_b", "mmm", "tigata", "coup_b", "dinner")[i], box(0.5, 281.7, e.L - 0.5, 283.9), 0.012)
    m.poly_flat(METAL, H, 284.6, True, (120, 122, 124))
    m.poly_flat(METAL, H, 281.0, False, (60, 62, 66))
    for a, r, h in ((0.3, 0.0, 294.4), (1.4, 1.2, 292.6), (3.4, 1.2, 292.6), (5.4, 1.2, 292.6)):
        p = (cx + r * math.cos(a), cy + r * math.sin(a))
        k.tube(m, [(*p, 290.0), (*p, h)], 0.07, (150, 154, 156), 7)
        if r:
            m.box(METAL, p[0] - 0.13, p[0] + 0.13, p[1] - 0.13, p[1] + 0.13, 290.9, h - 0.1, (226, 228, 228))


def cortile_alto(m, d, A, z):
    """The upper delivery deck, level with the road to the east; under it the garden shop."""
    e_ = lambda v: z(199.9, v)

    def q(u, v):
        t = np.clip((np.asarray(u, float) - 188.0) / 12.0, 0, 1)
        return CORTILE + t * (np.interp(np.asarray(v, float), VV, HH) - CORTILE)
    VV = np.linspace(0.0, 24.0, 13)
    HH = np.array([e_(v) + 0.03 for v in VV])
    poly = shapely.geometry.polygon.orient(Polygon(DECK))
    pieces = [poly.intersection(box(u, -10, u + 3.0, 30)) for u in np.arange(150.0, 201.0, 3.0)]
    for p in pieces:
        for g in sk._polys(p):
            g = shapely.segmentize(g, 2.0)
            pa.surface(m, SOL, g, q, WHITE, tile=10.0)
            pa.surface(m, CEM, g, q, SCURO, up=False, tile=5.0, drop=-0.55)
    S = sides(DECK)
    for e in S:
        if e.n[1] > -0.5 and e.n[0] > -0.4 or e.a[1] > 4 and e.b[1] > 4 and e.a[0] > 153:
            continue
        za, zb = float(q(*e.a)), float(q(*e.b))
        m.face(CEM, (*e.a, za - 1.3), (*e.b, zb - 1.3), (*e.b, zb + 0.25), (*e.a, za + 0.25), (*e.n, 0), GRIGIO, 5.0)
        i0, i1 = e.a - e.n * 0.3, e.b - e.n * 0.3
        m.face(CEM, (*i0, za), (*i1, zb), (*i1, zb + 0.25), (*i0, za + 0.25), (*(-e.n), 0), GRIGIO, 5.0)
        m.face(CEM, (*e.a, za + 0.25), (*e.b, zb + 0.25), (*i1, zb + 0.25), (*i0, za + 0.25), (0, 0, 1), GRIGIO, 5.0)
        sf.ringhiera(m, [e.a - e.n * 0.15, e.b - e.n * 0.15], lambda u, v: float(q(u, v)) + 0.2, 0.9, r=0.045, bars=(1.0, 0.5))
    a, b = np.array(DECK[2]), np.array(DECK[4])
    s = lato(a, b)
    for x in np.arange(2.0, s.L - 0.5, 5.2):                                         # the columns in front
        p = s.uv(x, -0.5)
        g = z(*p)
        m.box(CEM, p[0] - 0.3, p[0] + 0.3, p[1] - 0.3, p[1] + 0.3, g - 0.6, CORTILE - 0.5, GRIGIO, skip=("-z", "+z"))
    t = lato(a - s.n * 3.4, b - s.n * 3.4)                                              # the shop's glass behind them
    g = min(z(*t.uv(x, 1.5)) for x in (3, 10, 18, 24))
    t.panel(m, CEM, box(0, g - 1.5, t.L, CORTILE - 0.5), SCURO)
    c.vetrine(m, d, A, t, g + 0.1, 3.6, ("g0", "g1", "v1", "g2", "v3", "g3"), 0.6, t.L - 0.6, 3.6)
    for o0, o1 in ((DECK[1], DECK[2]), (t.b, b)):
        e = lato(o0, o1)
        e.panel(m, CEM, box(0, g - 1.5, e.L, CORTILE - 0.5), GRIGIO)
        lato(o1, o0).panel(m, CEM, box(0, g - 1.5, e.L, CORTILE - 0.5), GRIGIO)
    c.insegna(m, d, A, s, 9.0, CORTILE - 1.15, 15.0, 1.25, "fai_l", 0.12)


def rampa(m, d, A, z):
    """The bridge from Viale Serfontana to the roof: two lanes, a concrete kerb between them, parapets."""
    P = [(u, v, z(u, v) + 0.03 if h is None else h) for u, v, h in RAMPA]
    P = c.liscia(P, 4)
    c.rampa(m, P, RAMPA_W, 0.55, 0.95, (196, 192, 182), foot=lambda u, v: z(u, v), ends=(1, 5))
    n = len(P)
    for i in range(3, n - 7):
        a, b = P[i], P[i + 1]
        e = lato(a[:2], b[:2])
        for o, sg in ((0.15, 1), (-0.15, -1)):
            m.face(CEM, e.P(0, a[2], o), e.P(e.L, b[2], o), e.P(e.L, b[2] + 0.5, o), e.P(0, a[2] + 0.5, o), (*(sg * e.n), 0), GRIGIO, 5.0)
        m.face(CEM, e.P(0, a[2] + 0.5, 0.15), e.P(e.L, b[2] + 0.5, 0.15), e.P(e.L, b[2] + 0.5, -0.15), e.P(0, a[2] + 0.5, -0.15), (0, 0, 1), GRIGIO, 5.0)
        if i in (3, n - 8):
            j, f = (0, -1) if i == 3 else (e.L, 1)
            h = a[2] if i == 3 else b[2]
            m.face(CEM, e.P(j, h, 0.15), e.P(j, h, -0.15), e.P(j, h + 0.5, -0.15), e.P(j, h + 0.5, 0.15), (*(f * e.d), 0), GIALLO)
    hh = lambda u, v: _quota_rampa(P, u, v)
    t = np.array(P[8][:2]) - np.array(P[5][:2])
    q = np.array([t[1], -t[0]]) / np.hypot(*t) * 2.0
    sf.freccia(d, np.array(P[10][:2]) + q, -t, hh)
    sf.freccia(d, np.array(P[10][:2]) - q, t, hh)
    # the sign at the foot, towards who comes from the road
    a, b = np.array(P[-5][:2]), np.array(P[-1][:2])
    t = (b - a) / np.hypot(*(b - a))
    nrm = np.array([t[1], -t[0]])
    p = b - nrm * 5.0
    g = z(*p)
    s = lato(p - nrm * 0.9, p + nrm * 0.9)
    s = s if s.n @ t > 0 else lato(s.b, s.a)
    k.tube(m, [(*p, g - 0.3), (*p, g + 4.0)], 0.07, (130, 134, 138), 8)
    bx(m, s, 0, s.L, g + 2.5, g + 4.0, (20, 60, 150), 0.12, 0.04)
    s.fill(d, A, "p_tetto", box(0.03, g + 2.53, s.L - 0.03, g + 3.97), 0.13)


def _quota_rampa(P, u, v):
    L = LineString([p[:2] for p in P])
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(np.asarray(P)[:, :2], axis=0).T))]
    return float(np.interp(L.project(Point(u, v)), s, np.asarray(P)[:, 2]))


def annessi(m, d, A, z):
    """The low houses by Viale Serfontana and the cooling yard on the west side."""
    for (P, top), col in ((ANNESSO, (150, 142, 130)), (PUNTA, (176, 172, 162))):
        for e in sides(P):
            base = min(z(*e.uv(x, 0.4)) for x in np.linspace(0.1, e.L - 0.1, 4)) - 0.8
            sf.cemento(m, e, base, top, col=tuple(min(255, int(q * 1.3)) for q in col))
            c.coping(m, e, top - 0.35, top, (120, 116, 108), 0.3, 0.08)
            if e.L > 6 and e.n[0] > 0.3:
                g = z(*e.uv(e.L / 2, 0.8))
                c.vetrine(m, d, A, e, g + 0.15, 2.3, ("v0", "s1", "v2"), 0.8, e.L - 0.8, 2.4)
        c.tetto(m, P, top - 0.3, (150, 132, 112))
    zt = 263.0
    for e in sides(TECNICO):
        sf.cemento(m, e, min(z(*e.a), z(*e.b)) - 0.8, zt + 0.3)
        c.coping(m, e, zt, zt + 0.3, GRIGIO, 0.2, 0.0)
    m.poly_flat(CEM, k.ccw(TECNICO), zt, True, SCURO, 5.0)
    for i in range(5):
        v = 63.2 + i * 1.75
        P = c.rett((31.6 + i * 0.1, v), (1, 0), 2.6, 1.6)
        c.scatola(m, P, zt + 0.3, zt + 2.2, (220, 222, 220), METAL, (200, 202, 200))
        for x in (-0.65, 0.65):
            u0, v0, u1, v1 = A.uv("ventola")[0] + A.uv("ventola")[2]
            q = c.rett((31.6 + i * 0.1 + x, v), (1, 0), 1.15, 1.15)
            d.face(sk.ATLAS, *[(*p, zt + 2.21) for p in q], (0, 0, 1), WHITE, uvs=[(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
    rng = np.random.default_rng(7)
    k.hedge(m, [(27.0, 73.2), (29.6, 54.4)], z, 1.9, rng, 1.0)
    k.hedge(m, [(27.0, 73.2), (41.0, 74.0)], z, 1.7, rng, 0.9)


BUILDINGS = [
    ("Centro", c.impronta(CONTORNO, VECCHIO, [(50.0, -6.0), (120.0, 1.4), (120.0, 3.4), (50.0, -4.0)], [(117.0, -7.2), (128.6, -7.2), (128.6, 5.0), (117.0, 3.0)],
                          grow=0.3),
     SOTTO - 1, 300.0, centro),
    ("Torre", [(TORRE[0] + ANELLO * math.cos(math.radians(60 * i)), TORRE[1] + ANELLO * math.sin(math.radians(60 * i))) for i in range(6)], SOTTO - 1, 300.0, torre),
    ("CortileAlto", DECK, 254.0, 285.0, cortile_alto),
    ("Rampa", list(LineString([p[:2] for p in RAMPA]).buffer(RAMPA_W / 2, cap_style="flat").exterior.coords)[:-1], 250.0, 285.0, rampa),
    ("Annessi", ANNESSO[0], 255.0, 285.0, annessi),
    ("Punta", PUNTA[0], 255.0, 285.0, lambda m, d, A, z: None),
    ("Tecnico", TECNICO, 255.0, 285.0, lambda m, d, A, z: None),
    ("VecchiaTorre", VECCHIA_TORRE, 250.0, 300.0, lambda m, d, A, z: None),
    ("VecchiaPunta", [(24.0, 8.0), (40.0, 8.0), (40.0, 37.0), (24.0, 37.0)], 262.0, 300.0, lambda m, d, A, z: None),
    ("VecchioNord", VECCHIO_NORD, 250.0, 285.0, lambda m, d, A, z: None),
    ("VecchioEst", VECCHIO_EST, 250.0, 285.0, lambda m, d, A, z: None),
]

PLAIN = ()                                         # what has no footprint in the places file


# ------------------------------------------------------------------ pictures
def serranda(rng, w=150, h=140):
    y = np.arange(h)
    g = np.where(y % 9 < 2, 128, 176) + rng.normal(0, 2, h)
    a = np.repeat(np.repeat(g[:, None], w, 1)[..., None], 3, -1) * np.array([0.98, 1.0, 1.02])
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")
    q = ImageDraw.Draw(im)
    q.rectangle([0, 0, w - 1, h - 1], outline=(70, 74, 78, 255), width=4)
    q.rectangle([4, h - 12, w - 5, h - 4], fill=(90, 92, 94, 255))
    return im


def ventola(n=128):
    im = Image.new("RGBA", (n, n), (206, 208, 206, 255))
    q = ImageDraw.Draw(im)
    q.ellipse([6, 6, n - 7, n - 7], fill=(30, 32, 34))
    for i in range(7):
        a = i * 360 / 7
        q.pieslice([14, 14, n - 15, n - 15], a, a + 30, fill=(74, 78, 82))
    for r in (18, 32, 46, 58):
        q.ellipse([n / 2 - r, n / 2 - r, n / 2 + r, n / 2 + r], outline=(168, 172, 172), width=2)
    q.ellipse([n / 2 - 12, n / 2 - 12, n / 2 + 12, n / 2 + 12], fill=(120, 124, 126))
    return im


def fogliame(rng, i, w=190, h=150):
    """A window of the garden shop: pots, bags, tools behind the glass."""
    im = Image.new("RGBA", (w, h), (44, 54, 48, 255))
    q = ImageDraw.Draw(im)
    for _ in range(60):
        x, y, r = rng.uniform(0, w), rng.uniform(h * 0.35, h * 0.85), rng.uniform(4, 14)
        g = int(rng.uniform(80, 150))
        q.ellipse([x - r, y - r, x + r, y + r], fill=(int(g * 0.55), g, int(g * 0.4)))
    for _ in range(12):
        x, y, r = rng.uniform(0, w), rng.uniform(h * 0.4, h * 0.8), rng.uniform(2, 5)
        q.ellipse([x - r, y - r, x + r, y + r], fill=((230, 70, 80), (246, 200, 60), (236, 140, 190), (240, 240, 236))[int(rng.integers(4))])
    for x in range(8, w, 26):
        q.rectangle([x, h * 0.84, x + 18, h * 0.97], fill=(176, 92, 58))
    if i % 2:
        q.rectangle([w * 0.1, h * 0.1, w * 0.62, h * 0.3], fill=(58, 140, 66))
        q.text((w * 0.36, h * 0.2), "VASI -30%", font=k.font(INTER_B, 17), fill=(255, 255, 255), anchor="mm")
    for x in (0, w // 2, w - 5):
        q.rectangle([x, 0, x + 4, h], fill=(70, 74, 78))
    q.rectangle([0, 0, w, 4], fill=(70, 74, 78))
    return im


def textures():
    rng = np.random.default_rng(1974)

    def fill(A, rng):
        A.put("nome", sf.scritta_libera("Serfontena", 1180, 152, GIALLO, (22, 22, 24), 190))
        A.put("grande", sf.scritta_libera("Serfontena", 1240, 222, GIALLO, (24, 24, 26), 226, stroke=7))
        A.put("mmm", c.scritta("MMN MIGRUS", 330, 100, WHITE, (240, 122, 20), 62, INTER_BL))
        A.put("mmm_o", sf.scritta_libera("MMN", 330, 110, (244, 140, 24), (150, 80, 10), 116, stroke=3))
        A.put("mercatone_v", sf.scritta_libera("Mercatone MIGRUS", 380, 60, (20, 130, 92), (12, 84, 60), 42, INTER_B, stroke=2))
        A.put("ubz", sf.scritta_libera("UBZ", 330, 104, (196, 24, 34), (110, 12, 18), 112, INTER_B, stroke=3))
        A.put("mercatone", c.scritta("Mercatone MIGRUS", 380, 64, WHITE, (20, 130, 92), 40, INTER_B))
        A.put("casami", c.scritta("casamì  &  interni", 300, 64, (20, 128, 122), WHITE, 34, INTER_B))
        A.put("dosen", c.scritta("DOSENBECK", 340, 66, WHITE, (12, 96, 72), 46, INTER_B))
        A.put("disconto", c.scritta("Inter\nDisconto", 300, 114, (204, 22, 34), WHITE, 48, INTER_B))
        A.put("mondo", c.scritta("GIRI DEL MONDO", 300, 76, WHITE, (30, 150, 176), 34, INTER_B))
        im = Image.new("RGBA", (96, 96), (244, 246, 244, 255))
        q = ImageDraw.Draw(im)
        q.rectangle([36, 12, 60, 84], fill=(16, 130, 70))
        q.rectangle([12, 36, 84, 60], fill=(16, 130, 70))
        A.put("croce", im)
        A.put("fusto", sf.scritta_libera("Fusto", 330, 110, (232, 40, 40), (130, 16, 20), 112, stroke=3))
        A.put("fusto_b", c.scritta("Fusto", 240, 110, WHITE, (222, 36, 40), 78, INTER_BL))
        A.put("viaggi", c.scritta("KUONO viaggi", 300, 70, (40, 130, 180), WHITE, 38, INTER_B))
        A.put("cb", c.scritta("C&B", 200, 134, (58, 60, 66), WHITE, 82, INTER_BL))
        A.put("coup", sf.scritta_libera("coup", 330, 108, (240, 110, 20), (150, 60, 8), 118, stroke=3))
        A.put("coup_b", c.scritta("coup", 240, 110, WHITE, (240, 104, 16), 84, INTER_BL))
        A.put("tigata", c.scritta("Tigatà", 400, 96, (0, 112, 176), WHITE, 76, INTER_BL))
        A.put("noeplanet", c.scritta("NOEPLANET", 400, 96, (214, 200, 180), (30, 28, 26), 60, INTER_BL))
        A.put("dinner", c.scritta("DINNER", 240, 110, (206, 18, 30), WHITE, 56, INTER_BL))
        A.put("maier", c.scritta("M+G\nMAIER & GAGGIA", 300, 160, WHITE, (30, 54, 130), 56, INTER_B))
        A.put("clock", c.scritta("CLOCKHAUS", 300, 76, WHITE, (40, 42, 48), 40, INTER_B))
        A.put("fai", c.scritta("FAI+GIARDINO", 340, 100, WHITE, (30, 120, 60), 44, INTER_BL))
        A.put("fai_l", c.scritta("FAI + GIARDINO MIGRUS", 820, 68, WHITE, (30, 120, 60), 54, INTER_BL))
        A.put("bistro", c.scritta("RISTORANTE", 400, 52, (60, 64, 70), WHITE, 34, INTER_B))
        A.put("p_tetto", _p_tetto())
        A.put("serranda", serranda(rng))
        A.put("porta_b", c.scritta(" ", 60, 130, (222, 222, 216), (222, 222, 216), 10, border=(120, 120, 116)))
        A.put("porta_n", c.scritta(" ", 60, 130, (70, 74, 78), (70, 74, 78), 10, border=(36, 38, 40)))
        A.put("ventola", ventola())
        A.put("vetrata", curtain_cell(256, 128, rng, frame=(214, 218, 218), mull=9, trans=0.5, base=(92, 130, 118), sky=54))
        A.put("ristoro", k.vetrina(190, 210, rng, frame=(90, 96, 102), panes=2))
        A.put("ristoro2", k.vetrina(190, 210, rng, frame=(90, 96, 102), panes=2))
        for i in range(4):
            A.put(f"g{i}", fogliame(rng, i))
        im = c.grata(1024, 100, 10, GIALLO)
        A.put("traliccio", im)
        c.negozi(A, rng)
    A = c.atlante(rng, fill)
    return sf.files_of(A, rng), A


def _p_tetto():
    im = Image.new("RGBA", (180, 150), (16, 62, 156, 255))
    q = ImageDraw.Draw(im)
    q.rectangle([5, 5, 174, 144], outline=(255, 255, 255), width=3)
    q.text((52, 74), "P", font=k.font(INTER_BL, 104), fill=(255, 255, 255), anchor="mm")
    q.text((126, 54), "TETTO", font=k.font(INTER_B, 23), fill=(255, 255, 255), anchor="mm")
    q.polygon([(126, 76), (150, 104), (134, 104), (134, 130), (118, 130), (118, 104), (102, 104)], fill=(255, 255, 255))
    return im
