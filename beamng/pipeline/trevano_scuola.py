"""Trevano by hand, the lower secondary school of Canobbio (with the school of the health professions) north of the campus:
four white cubes on a low concrete plate, a ribbon of windows in every storey (trevano.py).

Frame F: u along the front over the meadow (north-east), v to the main road, its origin the south corner. Survey: the ground
345.7 at the front and 349.0 behind, the low roofs 353.3, the cubes 360.5.
"""
import da_renato as dr
import numpy as np
import trevano_kit as t
from stazioni_kit import PLASTER
from trevano_kit import METAL, WHITE_C, box, lati, pl, rett

F = t.frame(210.8, 519.7, 57.2)
H = 3.7
Z = 345.75                                 # the lower ground floor on the meadow side
CUBES = (rett(0, 21.3, -21.7, -0.9), rett(42.5, 63.6, -21.7, -0.9), rett(22.0, 42.9, 25.2, 46.0), rett(64.4, 85.7, 25.2, 46.0))
LOW = (rett(21.3, 42.5, -21.7, -0.9), rett(63.6, 86.0, -21.7, 0.6), rett(42.9, 64.4, 24.6, 46.0), rett(41.4, 90.4, 0.0, 24.6))
ROOF = (106, 107, 108)


def body(P, storeys, shared=""):
    """storeys over Z; shared: the sides that stand against the next body (windows only over its roof)."""
    def draw(m, d, A, z):
        rng = np.random.default_rng(int(P[0][0] * 3 + P[0][1] + 200))
        top = Z + storeys * H
        for k, s in lati(P).items():
            low = min(z(*s.uv(x, 0.8)) for x in np.linspace(0.5, s.L - 0.5, 7))
            s.panel(m, PLASTER, box(0, low - 2.0, s.L, top), pl(WHITE_C))
            n = max(1, int(round(s.L / 4.2)))
            b = s.L / n
            for j in range(storeys):
                y = Z + j * H
                if y + 0.9 < low or (k in shared and j < 2):
                    continue
                t.campate(m, A, s, 0.12, s.L - 0.12, n, [(y + 1.0, y + 2.85)], lambda i, jj: f"nastro{int(rng.integers(6))}", 0.012, z)
                s.box(m, 0, s.L, y + 2.85, y + 3.0, pl(WHITE_C), 0.16, 0.0, PLASTER)
                s.box(m, 0, s.L, y + 0.86, y + 1.0, pl(WHITE_C), 0.16, 0.0, PLASTER)
            ys = [y for y in (Z + j * H for j in range(storeys)) if y + 0.9 >= low and not (k in shared and y < Z + 2 * H - 0.1)]
            if ys:
                t.montanti(m, s, [min(max(i * b, 0.1), s.L - 0.1) for i in range(n + 1)], ys[0] + 0.9, top, 0.2, 0.18, pl(WHITE_C), PLASTER)
        t.tetto(m, P, top - 0.25, ROOF, 0.3, WHITE_C, PLASTER)
        c = P.mean(0)
        t.lucernario(m, c[0] - 5.0, c[1] + 5.5, top - 0.25, 1.1, 1.1)
        if storeys == 2:
            t.sfiato(m, c[0] + 3.0, c[1] - 4.0, top - 0.25)
    return draw


def plate(m, d, A, z):
    """The hall in the middle: its dome lights, the doors on both sides."""
    body(LOW[3], 2, "S")(m, d, A, z)
    for u in np.arange(49.0, 88.0, 2.4):
        if int((u - 49) / 2.4) % 4 != 3:
            for v in (17.0, 19.4):
                t.lucernario(m, u, v, Z + 2 * H - 0.25, 1.5, 1.5)
    s = lati(LOW[3])["W"]
    s.box(m, 3.0, 17.0, 351.9, 352.3, pl(WHITE_C), 3.2, 0.0, PLASTER)
    for x in (3.4, 16.6):
        s.box(m, x - 0.12, x + 0.12, 348.4, 351.9, pl(WHITE_C), 3.0, 2.76, PLASTER)
    for i in range(3):
        s.fill(d, A, "porta", box(5.4 + 3.2 * i, z(*s.uv(10, 1.0)) + 0.02, 8.2 + 3.2 * i, z(*s.uv(10, 1.0)) + 2.7), 0.2)


def passage(m, d, A, z):
    """The dark way through under the second cube, from the meadow to the car park."""
    s = lati(CUBES[1])["S"]
    s.box(m, 4.4, 8.4, Z - 0.1, Z + 2.85, (44, 48, 52), 0.2, 0.0, METAL)
    s.fill(d, A, "porta", box(4.9, Z, 7.9, Z + 2.7), 0.21)


def cube2(m, d, A, z):
    body(CUBES[1], 4, "NEW")(m, d, A, z)
    passage(m, d, A, z)


def textures():
    rng = np.random.default_rng(40)
    A = dr.Atlas()
    fr = (150, 158, 164)
    for i in range(6):
        im = t.telaio(420, 185, rng, 4, (0.72,), fr, 6, base=(52, 62, 70), sky=60)
        if i in (1, 2, 4):                                                 # the blinds, down over part of the bay
            q = im.crop((0, 0, 210 if i < 4 else 420, 185))
            im.paste(t.tenda_giu(q, (180, 96, 178)[(1, 2, 4).index(i)], (176, 184, 192), 9), (210 if i == 2 else 0, 0))
        A.put(f"nastro{i}", im)
    im = t.telaio(280, 270, rng, 3, (0.22,), (96, 104, 110), 8, base=(34, 40, 46), sky=34)
    A.put("porta", im)
    return t.files_of(A, rng), A


BUILDINGS = [
    t.edificio("Cubo1", F, [CUBES[0]], 340.0, 366.0, body(CUBES[0], 4, "E"), cut=1.8),
    t.edificio("Cubo2", F, [CUBES[1]], 340.0, 366.0, cube2, cut=1.8),
    t.edificio("Cubo3", F, [CUBES[2]], 340.0, 366.0, body(CUBES[2], 4, "E"), cut=1.8),
    t.edificio("Cubo4", F, [CUBES[3]], 340.0, 366.0, body(CUBES[3], 4, "W"), cut=1.8),
    t.edificio("Basso1", F, [LOW[0]], 340.0, 366.0, body(LOW[0], 2, "EW"), cut=1.8),
    t.edificio("Basso2", F, [LOW[1]], 340.0, 366.0, body(LOW[1], 2, "W"), cut=1.8),
    t.edificio("Basso3", F, [LOW[2]], 340.0, 366.0, body(LOW[2], 2, "EWS"), cut=1.8),
    t.edificio("Atrio", F, [LOW[3]], 340.0, 366.0, plate, cut=4.8),
]
GROUND_PARTS = []
