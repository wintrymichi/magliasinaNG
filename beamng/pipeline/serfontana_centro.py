"""The shopping centre itself (serfontana.py) as the renovation of 2025 and 2026 leaves it: the hall of 1974 in terracotta red, in
front of its south side a white steel frame with a net full of climbing plants, the shops' boards on top of it, the long white
canopy with the name over the glass front, the red tower with its new head, the planted roofs, the car park on the roof with the
bridge that leads up to it, the upper delivery deck to the east. michi chose it on 2026-12-27 instead of the white and black look
of before (git history: aa1feba7). Outline and heights from swisstopo's orthophoto and surface model; the new faces after the
pictures of the project in the press (docs/serfontana_foto.md), looked at only. Every name on it is a parody.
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
from lugano_sud_kit import LAMIERA, METAL, lato
from PIL import Image, ImageDraw
from serfontana_kit import CEM, GIALLO, GRIGIO, PAN, RAMPI, RETE, SCURO, SOL, WHITE
from shapely.geometry import LineString, Point, Polygon, box

SOTTO, BANDA0, BANDA1, TETTO, PARAPETTO = 252.5, 258.7, 260.2, 269.4, 270.2
ROSSO, ROSSO_S, CREMA = (182, 118, 104), (156, 98, 86), (244, 240, 230)      # the walls, their caps, the steel and the canopy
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


def pannelli(m, s, z0, z1, col=ROSSO, x0=0.0, x1=None):
    """The red wall: panels 2.4 m wide, the whole height of it."""
    x1 = s.L if x1 is None else x1
    n = max(1, int(round((x1 - x0) / 2.4)))
    s.panel(m, PAN, box(x0, z0, x1, z1), col, 0.0, uvs=lambda x, z: ((x - x0) / (x1 - x0) * n / 2, (z - z1) / 10.0))


def fascia(m, s, x0, x1, ends=(False, False)):
    """The white band at the first floor: its face, its top and its soffit."""
    o = SPORGE
    e0, e1 = x0 - (o * 0.42 if ends[0] else 0), x1 + (o * 0.42 if ends[1] else 0)
    s.panel(m, METAL, box(e0, BANDA0, e1, BANDA1), CREMA, o, uvs=lambda x, z: (x / 5.0, (z - BANDA1) / 5.0))
    P = lambda x, z, q: s.P(x, z, q)
    m.face(METAL, P(x0, BANDA1, 0), P(x1, BANDA1, 0), P(e1, BANDA1, o), P(e0, BANDA1, o), (0, 0, 1), CREMA, 5.0)
    m.face(METAL, P(x0, BANDA0, 0), P(x1, BANDA0, 0), P(e1, BANDA0, o), P(e0, BANDA0, o), (0, 0, -1), SCURO, 5.0)
    for x, sg, q in ((e0, -1, ends[0]), (e1, 1, ends[1])):
        if not q:
            m.face(METAL, P(x, BANDA0, 0), P(x, BANDA0, o), P(x, BANDA1, o), P(x, BANDA1, 0), (*(sg * s.d), 0), CREMA, 5.0)


def parapetto(m, s, x0=0.0, x1=None):
    """The roof's edge: the wall goes on up to it, inside and on top a metal cap."""
    t = lato(s.uv(x0), s.uv(s.L if x1 is None else x1))
    c.coping(m, t, TETTO - 0.05, PARAPETTO, ROSSO_S, 0.35, 0.05)


FINESTRE = (44, 48, 52)


def piano_terra(m, d, A, s, x0, x1, z, doors=()):
    """The ground floor under the band: red plaster, a dark strip of windows under the soffit, gates and doors at `doors` [(x, w, h, cell)]."""
    op = [(sk.rect(x, z(*s.uv(x, 1.0)) + 0.04 + up, w, h), cell) for x, w, h, cell, up in doors]
    s.wall(m, d, A, [(SOTTO, BANDA0, ROSSO)], op, reveal=0.2, s0=x0, s1=x1)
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
    s.wall(m, d, A, [(SOTTO, BANDA1, ROSSO)], [], s0=x_in[0], s1=x_in[1])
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
    t.wall(m, d, A, [(SOTTO, BANDA0, ROSSO)], k.row(t.L, 8, z(*t.uv(12, 1)) + 0.3, 3.3, 2.5, cells, 1.4, t.L - 1.0), reveal=0.12)
    # --- the wall behind the upper delivery deck, three storeys at the east block
    for a in CONTORNO[2:8]:
        e = s_of(a)
        top = EST[1] if a != CONTORNO[2] else PARAPETTO
        if e.L > 3:
            e.wall(m, d, A, [(CORTILE - 1.0, CORTILE + 0.7, (150, 148, 142))], [], mat=PLASTER)
            pannelli(m, e, CORTILE + 0.7, top)
        else:
            e.panel(m, PAN, box(0, CORTILE - 1.0, e.L, top), ROSSO)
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
        sf.cemento(m, e, base, base + 1.9)
        cut = _bocca(e) if a == CONTORNO[15] else None                          # the gap where the ramp comes in
        for x0, x1, h in ((0.0, e.L, top),) if cut is None else ((0.0, cut[0], top), (*cut, TETTO), (cut[1], e.L, top)):
            if x1 - x0 > 0.05:
                pannelli(m, e, base + 1.9, h, x0=x0, x1=x1)
        for x, w, h, cell in doors:
            g = z(*e.uv(x, 1.0)) + 0.03
            bx(m, e, x - w / 2 - 0.15, x + w / 2 + 0.15, g, g + h + 0.15, (70, 74, 78), 0.1, 0.0)
            e.fill(d, A, cell, box(x - w / 2, g, x + w / 2, g + h), 0.12)
        if cut is not None:
            x0, x1 = cut
            parapetto(m, e, 0, x0)
            if e.L - x1 > 0.3:
                parapetto(m, e, x1, e.L)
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
    _tetto(m, d, A, z)
    _telaio(m, d, A)
    _ingresso(m, d, A, z)


def _bocca(e):
    """Where the carriageway of the ramp goes through the side e of the roof: from .. to along it."""
    p, q = np.array(RAMPA[0][:2]), np.array(RAMPA[1][:2])
    t = (q - p) / np.hypot(*(q - p))
    n = np.array([t[1], -t[0]]) * (RAMPA_W / 2 - 0.05)
    x = [np.linalg.solve(np.column_stack([e.d, -t]), p + n * sg - e.a)[0] for sg in (1, -1)]
    return max(0.0, min(x)), min(e.L, max(x))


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
    lam = (140, 84, 72)
    rng = np.random.default_rng(26)
    for (q, top), kind in zip(blocks, ("n", "m", "e", "s", "s", "l")):
        for e in sides(q):
            mid = (e.a + e.b) / 2
            if kind in "es" and LineString(CONTORNO + CONTORNO[:1]).distance(LineString([e.a, e.b]).centroid) < 0.6:
                if any(LineString([CONTORNO[i], CONTORNO[i + 1]]).distance(Point(mid)) < 0.6 for i in (11, 15)):      # that wall stops at the parapet
                    pannelli(m, e, PARAPETTO, top)
                c.coping(m, e, top - 0.3, top, ROSSO_S, 0.35, 0.05)             # the hall's own wall goes on up
                continue
            if kind == "e":
                pannelli(m, e, TETTO, top)
            else:
                c.pelle(m, e, TETTO, top, lam if kind != "l" else (58, 62, 68), LAMIERA, tile=(1.6, 1.6))
            c.coping(m, e, top - 0.3, top, ROSSO_S, 0.35, 0.05)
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
        if kind in "nme":
            c.prato(m, q, top - 0.3, (118, 122, 66))                                    # planted, red and yellow in autumn
            _sedum(d, q, top - 0.3, rng)
        else:
            c.tetto(m, q, top - 0.3, (150, 116, 104))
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


def _sedum(d, q, z, rng):
    """Low cushions of plants on a roof."""
    g = Polygon(q).buffer(-1.2)
    u0, v0, u1, v1 = g.bounds
    for _ in range(int(g.area / 26)):
        p = rng.uniform((u0, v0), (u1, v1))
        if g.contains(Point(p)):
            r = rng.uniform(0.5, 1.3)
            d.blob("mp_kit_leaf", d.F.W(*p, z + 0.02), (r, r * rng.uniform(0.6, 1.0), 0.14), ((112, 122, 58), (142, 92, 52), (96, 112, 52), (150, 122, 60))[rng.integers(4)], rng, k=4)


# ------------------------------------------------------------------ the green front
FILO = 1.72                                        # the frame stands on the edge of the white band
CIMA = 273.1
RIGHE = (BANDA1 + 0.12, 264.4, 268.7, CIMA)
MARCHI = ["w_douglas", "w_berska", "w_mmn", "w_hn", "w_coup", "w_pull", "w_cb", "w_ubz", "w_tigata", "w_fusto", "w_dosen", "w_disconto", "w_noeplanet", "w_fai"]


def _filo(o):
    """The line of the south and west fronts, o metres out of the wall, from the tower round to the delivery deck."""
    P = [CONTORNO[24], CONTORNO[25], *CONTORNO[:3]]
    return list(LineString(P).offset_curve(-o, join_style="mitre", mitre_limit=6).coords)


def _telaio(m, d, A):
    """White steel posts and rails with the net between them, the climbing plants on it, the green ledge at the top back to the roof."""
    rng, F, R = np.random.default_rng(74), _filo(FILO), _filo(-2.4)
    n_board = 0
    for i, (a, b) in enumerate(zip(F[:-1], F[1:])):
        s = lato(a, b)
        n = max(1, int(round(s.L / 7.2)))
        w = s.L / n
        s.panel(d, RETE, box(0, RIGHE[0], s.L, CIMA), WHITE, 0.0, uvs=lambda x, z: (x / 2.0, z / 2.0))
        for zz in RIGHE:
            bx(m, s, 0, s.L, zz - 0.07, zz + 0.07, CREMA, 0.08, -0.08)
        for j in range(n + 1):
            x = min(max(j * w, 0.1), s.L - 0.1)
            bx(m, s, x - 0.09, x + 0.09, BANDA1 - 0.02, CIMA + 0.07, CREMA, 0.13, -0.09)
            if 0 < j < n and j % 2 == 0:                                       # thin struts back to the wall
                k.tube(m, [(*s.uv(x, 0.0), RIGHE[2]), (*s.uv(x, -FILO), RIGHE[2])], 0.05, CREMA, 6)
                k.tube(m, [(*s.uv(x, 0.0), CIMA), (*s.uv(x, -FILO), PARAPETTO - 0.1)], 0.05, CREMA, 6)
        # the plants, in two layers; each with its own piece of the picture, so that nothing repeats at once
        for o, h, q in ((0.16, CIMA + 0.35, 13.0), (-0.42, CIMA + 0.2, 12.4)):
            for j in range(n):
                u = rng.uniform(0, 1)
                s.panel(d, RAMPI, box(j * w, BANDA1, (j + 1) * w, h), WHITE, o, uvs=lambda x, z, u=u, j=j, q=q: (u + (x - j * w) / 12.0, (z - BANDA1) / q))
        for j in range(n):                                                      # the boards of the shops, on every other bay
            if i and j % 2 == (i % 2) and w > 5:
                x = (j + 0.5) * w
                c.insegna(m, d, A, s, x, CIMA - 2.0, 4.7, 1.75, MARCHI[n_board % len(MARCHI)], 0.32)
                n_board += 1
        # the ledge of green over the first bays of the roof
        r0, r1 = np.array(R[i]), np.array(R[i + 1])
        for zz, sg in ((CIMA + 0.02, 1), (CIMA - 0.01, -1)):
            d.face(RAMPI, (*a, zz), (*b, zz), (*r1, zz + 0.1), (*r0, zz + 0.1), (0, 0, sg), WHITE, uvs=[(0, 0.72), (s.L / 9.0, 0.72), (s.L / 9.0, 0.99), (0, 0.99)])
        t = lato(R[i], R[i + 1])
        bx(m, t, 0, t.L, CIMA + 0.0, CIMA + 0.12, CREMA, 0.06, -0.06)
        for j in range(0, n + 1, 1):
            x = min(max(j * w, 0.1), s.L - 0.1)
            p, q = s.uv(x), t.uv(np.clip((s.uv(x) - t.a) @ t.d, 0.1, t.L - 0.1))
            k.tube(m, [(*p, CIMA), (*q, CIMA + 0.06)], 0.05, CREMA, 6)
            if j % 2 == 0:
                m.box(METAL, q[0] - 0.07, q[0] + 0.07, q[1] - 0.07, q[1] + 0.07, TETTO, CIMA + 0.05, CREMA, skip=("-z", "+z"))


PENSILINA = [(97.0, 0.6), (97.0, -7.6), (128.4, -7.6), (128.4, 3.0)]


def _ingresso(m, d, A, z):
    """The way in: the long white canopy with the name standing on it, the glass front of the restaurant and of the doors under it, the
    terrace, two big planters whose climbers go up to the net."""
    P = k.ccw(PENSILINA)
    zu, zo = 259.35, BANDA1 + 0.05
    for e in sides(P):
        if e.n[1] < 0.9:
            bx(m, e, 0, e.L, zu, zo, CREMA, 0.0, -0.2)
    m.poly_flat(METAL, P, zo - 0.02, True, (206, 204, 196))
    m.poly_flat(METAL, P, zu + 0.02, False, (238, 236, 228))
    for u in np.arange(99.5, 128.0, 3.0):                                       # lights in the soffit
        for v in (-6.4, -5.2):
            d.box(sf.LAMP, u - 0.12, u + 0.12, v - 0.12, v + 0.12, zu - 0.01, zu + 0.02, (255, 250, 236), skip=("+z",))
    f = _verso_sud(P)
    u0, h = f.L / 2, 2.3
    for s in (f, lato(f.b, f.a)):                                               # the name: letters that stand free on the edge
        s.fill(d, A, "nome", box(u0 - 11.6, zo + 0.02, u0 + 11.6, zo + h), -0.35 if s is f else 0.45, sk.CUT)
    for x in np.linspace(u0 - 10.4, u0 + 10.4, 8):
        k.tube(m, [(*f.uv(x, -0.5), zo - 0.05), (*f.uv(x, -0.5), zo + 1.5)], 0.03, (210, 208, 200), 5)
    # the glass box of the restaurant and its neighbours
    V = k.ccw(VETRO)
    for e in sides(V):
        if e.n[1] > 0.5:
            continue
        gz = z(*e.uv(e.L / 2, 1.0))
        c.vetrine(m, d, A, e, gz + 0.1, zu - gz - 0.2, ("ristoro", "s1", "ristoro2"), 0.05, e.L - 0.05, 2.7, 0.1)
        bx(m, e, -0.05, e.L + 0.05, zu - 0.12, zu + 0.1, CREMA, 0.08, 0.0)
        e.box(m, 0, e.L, gz - 1.0, gz + 0.12, SCURO, 0.0, -0.1, CEM)
    c.insegna(m, d, A, _verso_sud(V), 7.0, zu - 0.75, 5.0, 0.62, "bistro", 0.12)
    # the terrace: low walls, cream rails, red umbrellas
    for a, b in zip(TERRAZZA[:-1], TERRAZZA[1:]):
        sf.muretto(m, a, b, z(*a), z(*b), 0.45, 0.25)
    sf.ringhiera(m, [np.array(p) + (0.0, 0.12) for p in TERRAZZA], lambda u, v: z(u, v) + 0.45, 0.62, CREMA, bars=(1.0, 0.5), r=0.035, step=2.0)
    for u, v in ((104.5, -8.7), (109.0, -8.7), (112.4, -8.5)):
        sk.umbrella(m, u, v, z(u, v), 1.6, (178, 52, 44))
    rng = np.random.default_rng(3)
    for u, v in ((99.0, -9.4), (127.2, -9.4)):                                   # planters, a white post in each, the plants round it
        g = z(u, v)
        sf.blocco(m, [(u - 0.9, v - 0.9), (u + 0.9, v - 0.9), (u + 0.9, v + 0.9), (u - 0.9, v + 0.9)], g - 0.4, g + 0.75, CREMA)
        m.box(METAL, u - 0.09, u + 0.09, v - 0.09, v + 0.09, g + 0.7, 263.6, CREMA, skip=("-z",))
        for a in (0.0, 60.0, 120.0):
            t = np.array([math.cos(math.radians(a)), math.sin(math.radians(a))])
            for sg in (1, -1):
                e = lato(np.array([u, v]) - sg * t * 1.5, np.array([u, v]) + sg * t * 1.5)
                x = rng.uniform(0, 1)
                e.panel(d, RAMPI, Polygon([(1.0, g + 0.75), (2.0, g + 0.75), (3.0, 264.2), (0.0, 264.2)]), WHITE, 0.0, uvs=lambda s_, zz, x=x: (x + s_ / 12.0, 0.45 + (zz - g) / 18.0))


def _verso_sud(P):
    return max((e for e in sides(P) if e.n[1] < -0.9), key=lambda e: e.L)


def torre(m, d, A, z):
    """The tower: a six-sided red shaft, the white ring, the red head that was put back in September 2026."""
    cx, cy = TORRE
    hexa = lambda r: [(cx + r * math.cos(math.radians(60 * i)), cy + r * math.sin(math.radians(60 * i))) for i in range(6)]
    A0, B0 = sides(hexa(FUSTO)), sides(hexa(ANELLO))
    for e, f in zip(A0, B0):
        e.panel(m, PAN, box(0, 254.5, e.L, 280.6), ROSSO, uvs=lambda x, zz: (x / e.L * 0.5, (zz - 280.6) / 10.0))
        # the corbel under the head
        m.face(METAL, (*e.a, 280.6), (*e.b, 280.6), (*f.b, 281.8), (*f.a, 281.8), (*e.n, -1.0), ROSSO_S)
        bx(m, f, 0, f.L, 281.8, 284.4, CREMA, 0.0, -0.3)
        f.panel(m, PAN, box(0, 284.4, f.L, 289.6), ROSSO, uvs=lambda x, zz: (x / f.L * 0.5, (zz - 289.6) / 10.0))
        c.coping(m, f, 289.4, 289.75, ROSSO_S, 0.35, 0.05)
    m.poly_flat(METAL, hexa(ANELLO), 289.5, True, (120, 84, 76))
    for a, r, h in ((0.3, 0.0, 293.8), (1.4, 1.2, 292.0), (3.4, 1.2, 292.0), (5.4, 1.2, 292.0)):
        p = (cx + r * math.cos(a), cy + r * math.sin(a))
        k.tube(m, [(*p, 289.5), (*p, h)], 0.07, (150, 154, 156), 7)
        if r:
            m.box(METAL, p[0] - 0.13, p[0] + 0.13, p[1] - 0.13, p[1] + 0.13, 290.4, h - 0.1, (226, 228, 228))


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
    # the bridge meets the roof at a slant: the corner between its square end and the edge of the roof, with its parapet
    t = np.array(P[1][:2]) - np.array(P[0][:2])
    t /= np.hypot(*t)
    left, mid, h = np.array(P[0][:2]) + np.array([-t[1], t[0]]) * RAMPA_W / 2, np.array(P[0][:2]), P[0][2]
    q = np.array(CONTORNO[16]) + (0.0, -0.1)
    for zz, up, mat in ((h, 1, sk.ASPHALT), (h - 0.55, -1, CEM)):
        m.poly_flat(mat, [left, q, mid], zz, up, (255, 255, 255), 4.0)
    e = lato(left, q)
    e = e if e.n @ (mid - left) < 0 else lato(q, left)
    bx(m, e, 0, e.L, h - 0.55, h + 0.95, (196, 192, 182), 0.0, -0.2, CEM)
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
    for (P, top), col in ((ANNESSO, (176, 108, 94)), (PUNTA, (176, 108, 94))):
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
        A.put("nome", _nome())
        for key, text, fg, size in (("w_douglas", "Douglass", (0, 150, 160), 66), ("w_berska", "Berska", (40, 40, 42), 70), ("w_mmn", "MMN MIGRUS", (236, 104, 16), 52), ("w_hn", "H&N", (206, 20, 34), 84),
                                    ("w_coup", "coup", (240, 104, 16), 92), ("w_pull", "PULL&BEER", (36, 36, 38), 54), ("w_cb", "C&B", (196, 30, 44), 82), ("w_ubz", "UBZ", (196, 24, 34), 84),
                                    ("w_tigata", "Tigatà", (0, 112, 176), 76), ("w_fusto", "Fusto", (222, 36, 40), 84), ("w_dosen", "DOSENBECK", (12, 96, 72), 50),
                                    ("w_disconto", "Inter Disconto", (204, 22, 34), 42), ("w_noeplanet", "NOEPLANET", (120, 84, 50), 52), ("w_fai", "FAI+GIARDINO", (30, 120, 60), 42)):
            A.put(key, c.scritta(text, 330, 123, (250, 250, 247), fg, size, INTER_BL))
        A.put("mmm", c.scritta("MMN MIGRUS", 330, 100, WHITE, (240, 122, 20), 62, INTER_BL))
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
        c.negozi(A, rng)
    A = c.atlante(rng, fill)
    files = sf.files_of(A, rng)
    files["rampi"], files["rete"] = sf.rampicanti_im(rng), sf.rete_im()
    return files, A


def _nome():
    """The name in wide white letters, their grey sides below and to the right."""
    im = Image.new("RGBA", (1560, 156), (214, 212, 206, 0))
    q = ImageDraw.Draw(im)
    f = k.font(INTER_BL, 158)
    w = [q.textlength(ch, font=f) for ch in "SERFONTENA"]
    gap = (1540 - sum(w)) / 9
    for dx, col in ((5, (150, 150, 146, 255)), (0, (252, 252, 249, 255))):
        x = 4.0
        for ch, a in zip("SERFONTENA", w):
            q.text((x + dx, 78 + dx), ch, font=f, fill=col, anchor="lm")
            x += a + gap
    return im


def _p_tetto():
    im = Image.new("RGBA", (180, 150), (16, 62, 156, 255))
    q = ImageDraw.Draw(im)
    q.rectangle([5, 5, 174, 144], outline=(255, 255, 255), width=3)
    q.text((52, 74), "P", font=k.font(INTER_BL, 104), fill=(255, 255, 255), anchor="mm")
    q.text((126, 54), "TETTO", font=k.font(INTER_B, 23), fill=(255, 255, 255), anchor="mm")
    q.polygon([(126, 76), (150, 104), (134, 104), (134, 130), (118, 130), (118, 104), (102, 104)], fill=(255, 255, 255))
    return im
