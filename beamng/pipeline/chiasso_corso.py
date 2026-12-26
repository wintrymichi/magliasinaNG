"""Corso San Gottardo at Chiasso, the pedestrian street from Piazza Indipendenza to the border, by hand from free photos (2026-12-26).

North side from the square: the yellow block of the sixties on steel piers, the small neoclassical oratory of the Madonna di
Fatima on its steps, the dark steel and glass offices, the yellow corner house with its long wavy balconies, the cream palazzo with the
striped blinds and the clock, the low glass boutique at its corner, the white medical centre with the glass balcony, the white
bank with the green glass box behind. South side: the concrete grid on blue columns, the white house with olive shutters, the pink ones
with their flowers, the inn, the white one with grey shutters, the pharmacy, the one with the metal canopy. The paving is the red
one of the Corso with its dark bars, granite before the houses to the south; over it the rows of blue light tubes.

Photos (draft release foto-chiasso, never in git; docs/chiasso_foto.md): Mapillary 2018, 2024, Wikimedia Commons 68541594, 143969489.
Everything is drawn here, no photo is a texture. Company names are parodies.
"""
import math
import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon, box
from PIL import Image, ImageDraw
import bellinzona_kit as bk
import case_kit as kit
import chiasso_kit as ck
import facciate as fc
from bellinzona_piazza import cafe
from case_kit import PLASTER
from chiasso_kit import COTTO, P
from facciate import DEPTH, IRON, RUST, STONE, rect
from lugano_riva import METAL, Row, atlas, boutique, eaves, even, floors, stone_balcony, street, text, wrap

GROUP = "chiasso_corso"
GRANITO = "mp_kit_granito"
T = np.array([0.8894, -0.4571])          # along the Corso, towards the border
N = np.array([-T[1], T[0]])              # across it, to the north-east
G = 230.65                               # m: the street is level within 20 cm


# ------------------------------------------------------------------ north side
def piloti(f, h, back, col, n, cells, w=0.36, dp=0.4):
    """A ground floor of shop windows behind a row of piers: the glass sits in the wall's line, the piers stand before it."""
    ws = f.L / n
    f.wall(f.z0, G + h, back, STONE, [(box(i * ws + 0.12, G + 0.12, (i + 1) * ws - 0.12, G + h - 0.75), cells[i % len(cells)]) for i in range(n)])
    f.d.box(METAL, 0.0, f.L, DEPTH, DEPTH + 0.5, G + h - 0.32, G + h, (206, 206, 200), 2.0, skip=("-v",))
    for i in range(n + 1):
        u = min(max(i * ws, w / 2), f.L - w / 2)
        f.m.box(METAL, u - w / 2, u + w / 2, DEPTH + 0.12, DEPTH + 0.12 + dp, f.z0, G + h - 0.3, col, 2.0, skip=("-z", "+z"))


def giallo(f):
    """The block of the sixties: steel piers below, a grey ribbon of windows, yellow parapets and loggias above."""
    Y = (232, 196, 104)
    if f.L < 25 and f.d.F.T[0] > 0:                          # the end towards the square: broad windows, round balconies at the north corner
        f.wall(f.z0, G + 4.6, (40, 42, 44), STONE, [(box(0.4, G + 0.6, f.L / 2 - 0.2, G + 3.6), "v_scura"), (box(f.L / 2 + 0.2, G + 0.6, f.L - 0.4, G + 3.6), "v_ottico")])
        for u in np.linspace(0.3, f.L - 0.3, 5):
            f.m.box(METAL, u - 0.2, u + 0.2, DEPTH + 0.1, DEPTH + 0.5, f.z0, G + 4.3, (186, 176, 164), 2.0, skip=("-z", "+z"))
        f.d.box(METAL, 0.0, f.L, DEPTH, DEPTH + 0.6, G + 4.3, G + 4.65, (206, 206, 200), 2.0, skip=("-v",))
        zs = [G + 5.4 + 3.05 * k for k in range(5)]
        f.wall(G + 4.6, f.z1, Y, PLASTER, [(rect(f.x(s), z, 2.0 if s > 0.5 else 1.7, 1.5), "f_nastro" if (k + int(9 * s)) % 3 else "f_nastro_b") for k, z in enumerate(zs) for s in (0.36, 0.6)])
        for s in (0.78, 0.84, 0.9):                          # the ribs in the brickwork
            f.d.box(PLASTER, f.x(s) - 0.12, f.x(s) + 0.12, DEPTH, DEPTH + 0.14, G + 4.7, f.z1 - 0.2, Y, 2.0, skip=("-v",))
        for z in zs:
            f.pane(rect(f.x(0.1), z - 0.7, 1.6, 2.2), "f_nastro")
            bow = [(f.x(0.1) + 1.5 * math.cos(t), DEPTH + 1.25 * math.sin(t)) for t in np.linspace(0.0, math.pi, 9)]
            f.m.prism(STONE, bow, z - 0.95, z + 0.12, (240, 212, 130), 2.0, bottom=True)
        f.band(f.z1 - 0.3, 0.3, 0.3, (206, 198, 176))
        return
    if f.L < 25:                                             # the blind end of yellow brick
        f.wall(f.z0, f.z1, (226, 200, 132), PLASTER, [(rect(f.L / 2, 236 + 3 * k, 1.0, 1.5), "f_nastro") for k in range(5)])
        return
    piloti(f, 3.9, (40, 42, 44), (186, 176, 164), 11, ["v_ottico", "v_ottico", "v_scura", "v_ottico", "v_scura"])
    z = G + 3.9
    f.wall(z, z + 0.7, Y)
    n = 26
    w = (f.L - 0.3) / n
    f.wall(z + 0.7, z + 3.2, (150, 154, 158), STONE, [(box(0.15, z + 0.85, f.L - 0.15, z + 3.05), None)])
    for i in range(n):
        f.d.picture(ck.ATLAS, 0.15 + (i + 0.5) * w, 0.0, z + 0.85, w, 2.2, "+v", f.A, "f_nastro" if i % 5 else "f_nastro_b", off=0.14)
        f.d.box(METAL, 0.15 + i * w - 0.05, 0.15 + i * w + 0.05, 0.1, DEPTH + 0.06, z + 0.8, z + 3.1, (164, 168, 172), 2.0, skip=("-v",))
    z += 3.2
    fl = 5
    h = (f.z1 - 0.3 - z) / fl
    bays = 9
    bw = f.L / bays
    holes = [(box(i * bw + 0.2, z + j * h + 1.05, (i + 1) * bw - 0.2, z + (j + 1) * h - 0.22), "loggia_b" if (i * 2 + j) % 5 == 0 else "loggia") for j in range(fl) for i in range(bays)]
    f.wall(z, f.z1 - 0.3, Y, PLASTER, holes)
    for j in range(fl):
        f.d.box(STONE, 0.0, f.L, DEPTH, DEPTH + 0.28, z + j * h + 0.05, z + j * h + 0.98, (240, 212, 130), 2.0, skip=("-v",))
        f.d.box(METAL, 0.0, f.L, DEPTH + 0.2, DEPTH + 0.26, z + j * h + 1.08, z + j * h + 1.13, (150, 150, 148), 2.0)
    f.band(f.z1 - 0.3, 0.3, 0.4, (206, 198, 176))


CREAM, SAND = (238, 214, 150), (232, 224, 202)


def fatima(f):
    """The oratory: four pilasters on a stone base, an entablature with triglyphs, the pediment with its dentils and a cross."""
    B, E = 231.45, 240.0                                     # top of the steps, eaves
    us = [f.x(s) for s in (0.07, 0.335, 0.665, 0.93)]
    door, side = rect(f.L / 2, B, 1.35, 3.1), [rect(f.x(s), B + 1.55, 0.85, 2.3) for s in (0.2, 0.8)]
    f.wall(f.z0, B, SAND, STONE)
    ap = 242.4
    front = Polygon([(-0.25, B), (f.L + 0.25, B), (f.L + 0.25, E), (f.L / 2, ap), (-0.25, E)])
    bk.outline_wall(f, front, [(door, "p_oratorio"), *[(h, "grata") for h in side]], kit.tint(CREAM, kit.PLASTER_MEAN), PLASTER, back=-0.2, top=E)
    for u in us:
        f.d.box(STONE, u - 0.5, u + 0.5, DEPTH, DEPTH + 0.2, B, B + 1.45, SAND, 2.0, skip=("-v",))
        f.d.box(STONE, u - 0.46, u + 0.46, DEPTH, DEPTH + 0.17, B + 1.45, B + 1.7, SAND, 2.0, skip=("-v",))
        f.d.box(STONE, u - 0.36, u + 0.36, DEPTH, DEPTH + 0.13, B + 1.7, E - 1.5, SAND, 2.0, skip=("-v",))
        for k, (a, o) in enumerate(((1.5, 0.05), (1.34, 0.12), (1.22, 0.18))):
            f.d.box(STONE, u - 0.36 - o, u + 0.36 + o, DEPTH, DEPTH + 0.13 + o, E - a, E - a + 0.12, SAND, 2.0, skip=("-v",))
    f.band(E - 1.1, 0.12, 0.14, SAND)
    for u in np.arange(0.3, f.L, 0.72):                      # triglyphs and dentils
        f.d.box(STONE, u - 0.14, u + 0.14, DEPTH, DEPTH + 0.07, E - 0.95, E - 0.42, SAND, 2.0, skip=("-v",))
    f.cornice(E - 0.4, 0.4, 0.5, SAND, dentil=0.3)
    for s in (-1, 1):                                        # the slanting cornices
        a, b = np.array([f.L / 2 + s * (f.L / 2 + 0.75), E]), np.array([f.L / 2, ap + 0.35])
        t = (b - a) / np.hypot(*(b - a))
        q = np.array([-t[1], t[0]]) * (1 if s > 0 else -1)
        q = q if q[1] < 0 else -q
        f.relief(Polygon([a, b, b + q * 0.34, a + q * 0.34]).buffer(0), 0.0, DEPTH + 0.5, SAND)
        f.relief(Polygon([a - q * 0.08, b - q * 0.08, b, a]).buffer(0), -0.2, DEPTH + 0.56, (74, 74, 70), METAL)
    f.surround(door, SAND, 0.3, 0.12, sill=0)
    f.d.box(STONE, f.L / 2 - 1.35, f.L / 2 + 1.35, DEPTH, DEPTH + 0.5, B + 3.75, B + 3.98, SAND, 2.0, skip=("-v",))
    for u in (f.L / 2 - 1.05, f.L / 2 + 1.05):
        f.d.box(STONE, u - 0.13, u + 0.13, DEPTH, DEPTH + 0.36, B + 3.0, B + 3.75, SAND, 2.0, skip=("-v",))
    for h in side:
        f.surround(h, SAND, 0.12, 0.05)
    f.relief(rect(f.L / 2, B + 4.55, 2.0, 1.5), DEPTH - 0.01, DEPTH + 0.05, SAND)
    f.sign("lapide", f.L / 2, B + 4.68, 1.75, 1.24, DEPTH + 0.02, ck.ATLAS)
    for s in (0.2, 0.8):                                     # the round niches
        f.relief(fc.around(Point(f.x(s), B + 5.6).buffer(0.42), 0.1, True), DEPTH - 0.01, DEPTH + 0.05, SAND)
        f.plate(f.d, STONE, Point(f.x(s), B + 5.6).buffer(0.42), DEPTH + 0.01, (190, 170, 124))
    W, d = f.d.F.W, f.d
    d.blob(STONE, W(f.L / 2, 0.15, ap + 0.5), (0.18, 0.18, 0.2), SAND, np.random.default_rng(1), k=6)
    d.box(METAL, f.L / 2 - 0.05, f.L / 2 + 0.05, 0.1, 0.2, ap + 0.6, ap + 1.75, IRON)
    d.box(METAL, f.L / 2 - 0.36, f.L / 2 + 0.36, 0.1, 0.2, ap + 1.2, ap + 1.3, IRON)


def fianco_oratorio(f):
    f.wall(f.z0, 239.9, (232, 216, 170), PLASTER, [(fc.lunette(f.x(0.5), 236.4, 0.75), "f_nastro")])
    f.cornice(239.6, 0.35, 0.4, SAND)


def gradini(m, d, A, g):
    """The five steps of the oratory with their rounded ends, the oleanders beside them."""
    c = (np.array(P(12972.2, -17375.84)) + np.array(P(12964.72, -17371.83))) / 2
    t = np.array([-0.8815, 0.4722])
    n = np.array([-t[1], t[0]])
    if n[1] > 0:
        n = -n
    def plan(i):
        w, dp, r = 5.6 + 0.42 * i, 2.6 + 0.42 * i, 0.9
        q = Polygon([c - t * w - n * 0.5, c + t * w - n * 0.5, c + t * w + n * dp, c - t * w + n * dp])
        return shapely.geometry.polygon.orient(q.buffer(-r, join_style="mitre").buffer(r, quad_segs=4))
    bk.steps(m, STONE, plan, 5, 231.45, 0.16, (198, 192, 178))
    rng = np.random.default_rng(4)
    for k, s in enumerate((-8.2, -9.6, 7.9, 9.2)):
        p = c + t * s + n * (0.6 + 0.5 * (k % 2))
        z = g(*p)
        ck.block(m, *p, math.atan2(t[1], t[0]), 1.3, 1.1, z, z + 0.6, (150, 98, 66))
        for j in range(3):
            q = p + rng.uniform(-0.25, 0.25, 2)
            d.tube("mp_kit_bark", [d.F.W(*q, z + 0.5), d.F.W(*(q + rng.uniform(-0.3, 0.3, 2)), z + 2.0)], 0.04, (110, 96, 78), k=4)
        for j in range(5):
            q = p + rng.uniform(-0.6, 0.6, 2)
            d.blob("mp_kit_leaf", d.F.W(*q, z + rng.uniform(1.9, 2.8)), (0.6, 0.6, 0.5), (76, 104, 62) if j else (196, 92, 126), rng, k=6)


def scuro(f):
    """The offices of dark steel: aluminium piers below, bands of glass and anthracite above."""
    A_ = (62, 66, 74)
    n = max(3, int(round(f.L / 2.4)))
    piloti(f, 3.9, (34, 36, 40), (196, 198, 200), max(2, n // 2 + 1), ["v_scura"], 0.2, 0.2)
    z, fl = G + 3.9, 6
    top = 253.8
    h = (top - z) / fl
    f.wall(z, top, A_, STONE, [(box(0.08, z + j * h + 1.15, f.L - 0.08, z + (j + 1) * h - 0.12), None) for j in range(fl)])
    w = (f.L - 0.16) / n
    for j in range(fl):
        z0 = z + j * h
        for i in range(n):
            f.d.picture(ck.ATLAS, 0.08 + (i + 0.5) * w, 0.0, z0 + 1.15, w, h - 1.27, "+v", f.A, "f_uff" if (i * 2 + j) % 3 else "f_lamelle", off=0.12)
        f.d.box(METAL, 0.0, f.L, DEPTH, DEPTH + 0.08, z0 + 1.0, z0 + 1.15, (200, 202, 204), 2.0, skip=("-v",))
    for i in range(0, n + 1, 2):
        u = min(max(0.08 + i * w, 0.1), f.L - 0.1)
        f.d.box(METAL, u - 0.07, u + 0.07, DEPTH, DEPTH + 0.3, z - 0.1, top, (44, 46, 52), 2.0, skip=("-v",))
    f.band(top, 0.25, 0.1, (190, 192, 194), mat=METAL)


def angolo(f):
    """The yellow corner house: ashlar shops with striped blinds, three rows of long iron balconies, stucco frames."""
    Y, S, G_ = (240, 200, 104), (222, 214, 196), (176, 172, 164)
    long_ = f.L > 16
    k = 5 if long_ else 4
    axes = even(k, 0.02, 0.98)
    z = street(f, 4.3, G_, [(s, 1.9, 3.2, "vetrina" if i % 2 else "vetrina_b") for i, s in enumerate(axes)], RUST, S, G)
    if not long_:
        for s in axes:
            f.awning(f.x(s), G + 3.75, 2.5, 1.1, (228, 206, 158), 0.75)
    us = floors(f, z, 245.7, axes, [Row(1.05, 1.15, 0.66, 0.08, cell="f_balcone", frame=0.2, hat="curve"), Row(1.0, 1.15, 0.66, 0.08, cell="f_balcone", frame=0.2, hat="flat"),
                                    Row(0.95, 1.15, 0.62, 0.1, cell="f_balcone", frame=0.18)], Y, S)
    unit = (245.7 - z) / 3.0
    for j, zz in enumerate((z + 0.08, z + 1.05 * unit + 0.08, z + 2.05 * unit + 0.08)):
        if j < 2 or not long_:
            for a, b in ([(0, 1), (2, 3)] if j else [(0, k - 1)]):
                f.iron_balcony((us[a] + us[b]) / 2, zz, abs(us[b] - us[a]) + 2.3, 0.95 if not long_ else 0.6, slab=S, flowers=(j + a) % 3 == 1)
    f.cornice(245.7, 0.55, 0.7, S, dentil=0.6)
    f.quoins(z, 245.6, S, ((0.0, 1), (f.L, -1)), 0.7, 0.5, 0.06)


def crema(f):
    """The cream palazzo: a brown ground floor with arched shops and striped blinds, stone balconies in the middle."""
    C, S, B = (226, 216, 190), (232, 226, 208), (212, 170, 104)
    k = 8 if f.L > 30 else 10
    front = f.L < 34 and f.L > 30
    k = 8 if front else max(3, int(f.L / 4.0))
    axes = even(k, 0.02, 0.98)
    z = street(f, 4.1, B, [(s, 2.1, 3.1, ("vetrina", "vetrina_b", "p_ferro")[i % 3], "segment") for i, s in enumerate(axes)], STONE, S, G)
    f.wall(f.z0, G + 0.6, (178, 170, 158), RUST, v=DEPTH + 0.05)
    for i, s in enumerate(axes):
        if i % 3 != 2:
            f.awning(f.x(s), G + 3.7, 2.9, 1.25, (224, 214, 196), 0.85)
    us = floors(f, z, 243.0, axes, [Row(1.08, 1.15, 0.6, 0.18, frame=0.18, hat="flat", cell="f_media", shut="g_crema"), Row(0.92, 1.15, 0.6, 0.18, frame=0.16, cell="f_media", shut="g_crema")], C, S)
    if front:
        for j, zz in ((2, z + 0.75), (5, z + 0.75)):
            stone_balcony(f, us[j], zz, 2.6, S)
    f.cornice(243.0, 0.45, 0.65, S, dentil=0.7)
    f.sign("s_sigari", f.x(0.94) if front else f.x(0.07), G + 0.72, 2.0, 0.42)


def boutique_bassa(m, d, A, g):
    """The one-storey glass shop at the west corner of the cream palazzo, its blind of brown metal."""
    o = np.array(P(13006.6, -17395.6))
    q = lambda s, w: o + T * s + N * w
    pts = [q(-0.4, 1.0), q(5.2, -1.6), q(5.2, 1.0), q(-0.4, 9.0), q(-3.6, 9.0), q(-3.6, -1.6)]
    pts = [q(-3.6, -1.6), q(2.4, -1.6), q(2.4, 0.4), q(-0.2, 0.4), q(-0.2, 9.0), q(-3.6, 9.0)]
    z = G
    m.ring(METAL, pts, z - 0.4, z + 3.1, (52, 46, 44), 2.0)
    ck.slab(m, Polygon(pts).buffer(0.35, join_style="mitre"), z + 3.1, z + 4.0, (78, 62, 58))
    for a, b in ((pts[0], pts[1]), (pts[1], pts[2]), (pts[5], pts[0])):
        t = b - a
        ln = float(np.hypot(*t))
        t = t / ln
        n = np.array([t[1], -t[0]])
        k = max(1, int(round(ln / 2.8)))
        for i in range(k):
            p, e = a + t * ln * i / k + n * 0.03, a + t * ln * (i + 1) / k + n * 0.03
            d.quad(ck.ATLAS, [d.F.W(*p, z + 0.45), d.F.W(*e, z + 0.45), d.F.W(*e, z + 2.75), d.F.W(*p, z + 2.75)], (*n, 0), A.uv("vetrina" if i % 2 else "vetrina_b"), (255, 255, 255))
        p, e = a + n * 0.36, b + n * 0.36
        o1, o2 = p + n * 1.2, e + n * 1.2
        d.quad("mp_kit_tenda", [d.F.W(*p, z + 3.2), d.F.W(*e, z + 3.2), d.F.W(*o2, z + 2.6), d.F.W(*o1, z + 2.6)], (*n, 1.0), [(0, 0)] * 4, (214, 208, 196))
    c = (pts[0] + pts[1]) / 2 - N * 0.05
    ck.sheet(d, A, *c, z + 2.78, math.atan2(-N[1], -N[0]), 3.0, 0.3, "s_boutique", back=None)
    ck.sheet(d, A, *(np.array(P(13035.9, -17411.2)) - N * 1.2), z + 3.2, math.atan2(T[1], T[0]), 0.95, 0.95, "orologio", back=(230, 230, 230))
    d.tube(METAL, [d.F.W(*P(13035.6, -17410.4), z + 3.7), d.F.W(*(np.array(P(13035.9, -17411.2)) - N * 0.8), z + 3.7)], 0.05, (200, 200, 200), k=5)


def bianco_medico(f):
    """The white medical centre: smooth walls, ribbon windows, on the street a balcony with a glass parapet."""
    W = (236, 236, 236)
    if f.L < 21:
        k = 3 if f.L > 20 else 2
    street_ = f.L < 21 and f.x(0) > 0 and abs(f.d.F.T[0]) > 0.7
    f.wall(f.z0, G + 0.5, (176, 178, 182), STONE)
    if street_:
        f.wall(G + 0.5, G + 3.9, W, PLASTER, [(rect(f.x(s), G + 0.7, 2.6, 2.4), c) for s, c in ((0.12, "v_medico"), (0.3, "v_medico"), (0.62, "v_medico"), (0.86, "v_medico"))] + [(rect(f.x(0.46), G + 0.5, 1.7, 2.7), "p_vetro")])
        f.wall(G + 3.9, 242.0, W, PLASTER, [(rect(f.x(s), z, 2.4, 1.7), "v_medico") for s in (0.15, 0.4, 0.65, 0.88) for z in (G + 5.3, G + 8.6)])
        f.m.box(STONE, 0.3, f.L - 0.3, DEPTH, DEPTH + 1.9, G + 3.9, G + 4.35, W, 2.0)
        for a, b in (((0.4, DEPTH + 1.82), (f.L - 0.4, DEPTH + 1.82)), ((0.4, DEPTH), (0.4, DEPTH + 1.82)), ((f.L - 0.4, DEPTH), (f.L - 0.4, DEPTH + 1.82))):
            q = [f.d.F.W(*a, G + 4.35), f.d.F.W(*b, G + 4.35), f.d.F.W(*b, G + 5.35), f.d.F.W(*a, G + 5.35)]
            t = np.subtract(b, a)
            f.d.quad("mp_kit_cloth", q, (*(-t[1] * f.d.F.T + t[0] * f.d.F.N), 0), f.A.uv("vetro_verde"), (255, 255, 255))
        f.sign("s_medico", f.x(0.8), G + 3.3, 3.4, 0.42)
    else:
        f.wall(G + 0.5, 242.0, W, PLASTER, [(rect(f.x(s), z, 1.5, 1.4), "v_medico") for s in even(max(2, int(f.L / 4.5))) for z in (G + 1.4, G + 5.0, G + 8.4)])
    f.band(242.0, 0.3, 0.1, (206, 208, 210), mat=METAL)


def banca(f):
    """The white palazzo of the bank: smooth blocks above a grey base, stucco hats, a stone balcony over the black door."""
    W, S = (232, 234, 234), (240, 240, 238)
    front = f.L > 17
    f.wall(f.z0, G + 0.75, (92, 96, 100), RUST)
    axes = even(5, 0.03, 0.97) if front else even(4, 0.04, 0.96)
    holes = [(rect(f.x(s), G + (0.1 if front and i == 1 else 1.5), 1.5, 3.4 if front and i == 1 else 2.0), "p_nera" if front and i == 1 else "v_medico") for i, s in enumerate(axes)]
    f.wall(G + 0.1 if False else G + 0.75, G + 4.2, W, RUST, [(h.intersection(box(0, G + 0.75, f.L, G + 9)), c) for h, c in holes])
    f.cornice(G + 4.2, 0.35, 0.3, S)
    us = floors(f, G + 4.55, 243.6, axes, [Row(1.1, 1.15, 0.6, 0.16, frame=0.18, hat="tri" if front else "flat", cell="f_media"), Row(0.95, 1.15, 0.56, 0.2, frame=0.16, cell="f_media")], W, S)
    f.quoins(G + 4.55, 243.5, S, ((0.0, 1), (f.L, -1)), 0.7, 0.5, 0.06)
    if front:
        stone_balcony(f, us[1], G + 5.3, 3.2, S, out=1.0)
        f.sign("s_banca", f.x(0.62), G + 3.62, 3.2, 0.4)
    f.cornice(243.6, 0.5, 0.75, S, dentil=0.55)


def scatola(f):
    """The green box behind the bank: slats of green glass and a great dark arrow."""
    f.wall(f.z0, G + 1.2, (180, 178, 172), RUST)
    f.wall(G + 1.2, 244.6, (58, 96, 86), STONE)
    for z in np.arange(G + 1.5, 244.4, 0.62):
        f.d.box(METAL, 0.05, f.L - 0.05, DEPTH, DEPTH + 0.12, z, z + 0.42, (96, 158, 140) if int(z * 1.6) % 3 else (84, 146, 128), 2.0, skip=("-v",))
    if f.L > 14:
        f.sign("freccia", f.x(0.7), 237.6, 4.4, 5.2, DEPTH + 0.12)


# ------------------------------------------------------------------ south side
def griglia(f):
    """The concrete block: deep square coffers over a gallery on round blue columns."""
    C = (206, 198, 184)
    n = max(3, int(round(f.L / 4.0)))
    if f.L > 36:
        n = 10
    ws = f.L / n
    f.wall(f.z0, G + 4.2, (32, 34, 36), STONE, [(box(i * ws + 0.1, G + 0.15, (i + 1) * ws - 0.1, G + 3.4), ("v_scura", "vetrina_b", "v_ottico")[i % 3]) for i in range(n)])
    f.d.box(STONE, 0.0, f.L, DEPTH, DEPTH + 1.6, G + 3.75, G + 4.2, (222, 220, 212), 2.0, skip=("-v",))
    for i in range(n):
        u = (i + 0.5) * ws
        f.m.tube(METAL, [f.m.F.W(u, DEPTH + 1.1, f.z0), f.m.F.W(u, DEPTH + 1.1, G + 3.8)], 0.36, (96, 126, 156), k=12)
    z, fl = G + 4.2, 5
    top = 251.6
    h = (top - z) / fl
    nb = max(4, int(round(f.L / 3.3)))
    bw = f.L / nb
    f.wall(z, top, C, STONE, [(box(i * bw + 0.16, z + j * h + 1.15, (i + 1) * bw - 0.16, z + (j + 1) * h - 0.3), "loggia_c" if (i + j) % 4 else "loggia") for i in range(nb) for j in range(fl)], tile=1.2)
    for j in range(fl):                                      # the parapets with their little openings, the ribs
        z0 = z + j * h
        f.d.box(STONE, 0.0, f.L, DEPTH, DEPTH + 0.5, z0 + 0.1, z0 + 1.0, C, 1.2, skip=("-v",))
        for i in range(nb * 3):
            u = (i + 0.5) * bw / 3
            f.d.box(METAL, u - 0.3, u + 0.3, DEPTH + 0.5, DEPTH + 0.505, z0 + 0.35, z0 + 0.75, (112, 106, 98), 2.0, skip=("-v",))
        f.d.box(STONE, 0.0, f.L, DEPTH, DEPTH + 0.4, z0 + h - 0.3, z0 + h - 0.12, C, 1.2, skip=("-v",))
    for i in range(nb + 1):
        u = min(max(i * bw, 0.16), f.L - 0.16)
        f.d.box(STONE, u - 0.16, u + 0.16, DEPTH, DEPTH + 0.5, z, top, C, 1.2, skip=("-v",))
    f.band(top, 0.75, 0.3, C)
    if f.L < 36:
        f.sign("s_farmacia_i", f.x(0.12), G + 3.45, 3.4, 0.4, DEPTH + 0.05)


def oliva(f):
    """The white house with olive shutters: smooth blocks, the exchange office's shop window, a small iron balcony."""
    W, S = (238, 238, 232), (226, 224, 214)
    long_ = f.L > 20
    axes = even(9 if long_ else 3, 0.0, 1.0)
    shops = [(0.1, 2.6, 2.7, "vetrina_c"), (0.23, 1.1, 2.5, "p_vetro"), (0.42, 1.6, 2.0, "v_medico"), (0.6, 1.3, 2.7, "p_ferro"), (0.76, 1.6, 2.0, "v_medico"), (0.92, 1.2, 2.0, "v_medico")] if long_ else [(0.5, 1.6, 2.0, "v_medico")]
    z = street(f, 3.7, W, shops, RUST, None, G)
    us = floors(f, z, 240.3, axes, [Row(1.0, 1.05, 0.54, 0.24, frame=0.1, shut="g_oliva", cell="f_media", iron=(5,) if long_ else (), bw=2.4, band=True), Row(0.95, 1.05, 0.52, 0.24, frame=0.1, shut="g_oliva", cell="f_media")], W, S)
    eaves(f, 240.3, 0.7, 0.18, (112, 92, 76), (168, 146, 120))
    if long_:
        f.d.box(METAL, f.x(0.29), f.x(0.03), DEPTH, DEPTH + 0.12, G + 2.85, G + 3.35, (246, 246, 242), 2.0, skip=("-v",))
        f.sign("s_cambio2", f.x(0.16), G + 2.88, 5.2, 0.44, DEPTH + 0.12)
        f.flowers(us[2], z + 1.6, 1.2, DEPTH + 0.14, 0.3)


def rosa(f):
    """The pink houses: grey shutters, iron balconies full of geraniums, the furrier's sign."""
    a = f.L > 12
    C, S = ((232, 186, 164), (214, 206, 190)) if a else ((224, 170, 150), (210, 200, 186))
    k = 5 if a else 3
    axes = even(k)
    z = street(f, 3.6, (226, 206, 180), [(s, 1.9, 2.6, ("vetrina", "vetrina_b", "p_ferro", "vetrina_c", "vetrina")[i]) for i, s in enumerate(axes)], STONE, None, G)
    us = floors(f, z, 240.4, axes, [Row(1.05, 1.05, 0.58, 0.18, frame=0.1, shut="g_grigia", cell="f_media", iron=(1, 3) if a else (1,), bw=2.1), Row(0.95, 1.05, 0.52, 0.22, frame=0.1, shut="g_grigia", cell="f_media")], C, S)
    eaves(f, 240.4, 0.75, 0.18, (112, 88, 72), (164, 132, 106))
    for i, u in enumerate(us):
        if i % 2 == 0:
            f.flowers(u, z + 0.75, 1.3, DEPTH + 0.18, 0.34)
    if a:
        f.d.box(METAL, f.x(0.55), f.x(0.05), DEPTH, DEPTH + 0.1, G + 2.75, G + 3.2, (52, 54, 58), 2.0, skip=("-v",))
        f.sign("s_pelle", f.x(0.3), G + 2.78, 4.2, 0.38, DEPTH + 0.1)


def osteria(f):
    C, S = (240, 222, 170), (206, 190, 160)
    z = street(f, 3.3, C, [(0.12, 1.3, 2.0, "f_legno"), (0.33, 1.3, 2.0, "f_legno"), (0.55, 1.2, 2.5, "p_ferro"), (0.8, 1.7, 2.0, "f_legno")], PLASTER, None, G)
    floors(f, z, 240.4, even(4), [Row(1.0, 1.05, 0.56, 0.2, frame=0.1, shut="g_marrone", cell="f_media"), Row(0.95, 1.05, 0.52, 0.22, frame=0.1, shut="g_marrone", cell="f_media")], (228, 180, 156), S)
    eaves(f, 240.4, 0.75, 0.18, (112, 88, 72), (164, 132, 106))
    f.sign("s_osteria", f.x(0.5), G + 2.8, 4.4, 0.4)
    f.flowers(f.L / 2, G + 3.35, f.L - 1.0, DEPTH + 0.2, 0.3)


def grigie(f):
    """The white house with grey shutters and little iron balconies over a modern shop front."""
    W, S = (240, 240, 238), (214, 216, 218)
    if f.L < 6:
        f.wall(f.z0, 240.4, W)
        return
    axes = even(4)
    z = street(f, 3.9, (232, 232, 230), [(0.2, 3.4, 2.4, "v_medico"), (0.52, 1.2, 2.9, "p_vetro"), (0.8, 3.0, 2.4, "v_medico")], STONE, None, G)
    f.d.box(METAL, 0.1, f.L - 0.1, DEPTH, DEPTH + 0.95, G + 3.5, G + 3.62, (224, 224, 222), 2.0, skip=("-v",))
    floors(f, z, 240.4, axes, [Row(1.0, 1.05, 0.62, 0.14, frame=0.12, shut="g_grigia", cell="f_media", iron=(1,), bw=2.0), Row(0.95, 1.05, 0.56, 0.18, frame=0.12, shut="g_grigia", cell="f_media", iron=(3,), bw=1.8)], W, S)
    eaves(f, 240.4, 0.6, 0.18, (96, 84, 76))


def farmacia(f):
    """The pharmacy: black shop windows between white pillars, stucco windows above a balustrade."""
    W, S, K = (238, 240, 240), (228, 230, 230), (30, 32, 34)
    if f.L < 8 or f.L < 11.5:
        floors(f, f.z0, 241.0, even(3), [Row(cell="f_media", frame=0.12, up=0.3)] * 3, W, S)
        return
    n = 4
    f.wall(f.z0, G + 0.35, (170, 170, 166), STONE)
    axes = even(n, 0.03, 0.97)
    f.wall(G + 0.35, G + 4.0, W, STONE, [(rect(f.x(s), G + 0.35, 3.0, 3.2), "v_farmacia" if i != 2 else "v_farmacia_p") for i, s in enumerate(axes)])
    f.d.box(METAL, 0.2, f.L - 0.2, DEPTH, DEPTH + 0.3, G + 3.55, G + 4.05, K, 2.0, skip=("-v",))
    for i in range(n + 1):
        u = f.L * (0.03 + 0.94 * i / n)
        f.d.box(METAL, u - 0.16, u + 0.16, DEPTH, DEPTH + 0.1, G + 0.35, G + 3.6, K, 2.0, skip=("-v",))
    for i in range(n):
        f.balustrade(f.L * (0.06 + 0.94 * i / n), f.L * (0.94 * (i + 1) / n), G + 4.15, 0.7, DEPTH + 0.1, S)
    floors(f, G + 4.05, 241.0, even(6), [Row(1.0, 1.1, 0.46, 0.26, frame=0.18, hat="flat", cell="f_media"), Row(0.55, 0.9, 0.5, 0.25, frame=0.12, cell="f_media", band=False)], W, S)
    f.cornice(241.0, 0.45, 0.8, S, dentil=0.6)
    f.sign("s_farmacia", f.x(0.45), G + 3.6, 5.0, 0.4, DEPTH + 0.3)


def pensilina(f):
    """The white house with grey shutters, its shops under one long metal canopy; the low half towards the crossing ends in bamboo."""
    W, S = (240, 240, 236), (212, 214, 214)
    n = 7
    z = street(f, 3.8, (226, 224, 216), [(s, 2.4, 2.7, ("vetrina_b", "p_ferro", "vetrina_c", "vetrina", "p_vetro", "vetrina_b", "vetrina_c")[i]) for i, s in enumerate(even(n))], STONE, None, G)
    hi = f.L * 0.5
    axes = [s for s in even(4, 0.01, 0.5)]
    f.wall(z, 243.0, W, PLASTER, u0=0.0, u1=0.01)
    us = [f.x(s) for s in axes]
    rows = [(z + 0.9, 1.7), (z + 4.0, 1.6)]
    holes = [(rect(u, zz, 1.05, h), "f_media") for u in us for zz, h in rows]
    f.wall(z, 240.7, W, PLASTER, holes, u0=f.L - hi, u1=f.L)
    for h, _ in holes:
        f.surround(h, S, 0.1, 0.05)
        f.shutters(h, "g_grigia", 0.5)
    f.d.box(METAL, f.L - hi - 0.3, f.L + 0.3, 0.0, DEPTH + 0.6, 240.7, 240.88, (104, 92, 84), 2.0)
    f.m.box(METAL, 0.1, f.L - 0.1, DEPTH, DEPTH + 1.8, G + 3.5, G + 3.72, (214, 214, 210), 2.0)
    f.sign("s_tatuaggi", f.x(0.86), G + 3.0, 2.6, 0.4)
    f.sign("s_cambio3", f.x(0.66), G + 3.0, 2.2, 0.4)
    rng = np.random.default_rng(3)
    for u in np.arange(0.6, f.L - hi - 0.4, 0.8):            # the bamboo on the terrace
        ck.bush(f.d, u, DEPTH + 1.0 + rng.uniform(-0.3, 0.3), z + 0.35, 0.85, (150, 168, 78), rng, 2)


# ------------------------------------------------------------------ the street
CORSO = Polygon([(12950.8, -17366.2), (12959.2, -17370.8), (12963.0, -17364.0), (12981.0, -17374.0), (12977.0, -17380.4), (13000.9, -17394.0), (13006.4, -17395.6), (13035.5, -17411.0), (13046.2, -17414.8),
                 (13064.0, -17424.2), (13069.5, -17426.7), (13086.9, -17435.9), (13091.5, -17440.0), (13090.0, -17452.2), (13080.0, -17447.1), (13067.1, -17440.3), (13061.6, -17437.1),
                 (13048.3, -17430.3), (13045.9, -17428.3), (13032.0, -17423.0), (13029.5, -17422.0), (13018.4, -17418.0), (13005.0, -17412.0), (12978.7, -17397.5), (12951.4, -17378.8), (12948.6, -17374.0)])
# the line between the red tiles and the granite of the south side
EDGE = [(12952.6, -17376.2), (12981.5, -17391.8), (13002.0, -17403.6), (13020.0, -17412.6), (13034.0, -17418.6), (13049.0, -17425.6), (13066.0, -17434.6), (13091.0, -17447.6)]


class Cotto(ck.Paving):
    POLY, MAT, TILE, AXIS = CORSO, COTTO, 2.0, tuple(T)
    TAKES = ("mp_road_asphalt", "mp_road_sett", "mp_hard_sett", "mp_hard_asphalt", "mp_path_paved")
    ALONG = ((12951.5, -17372.0), (13088.5, -17445.0))


def pavimento(m, d, A, g):
    """The granite before the houses to the south, its dark border, the dark bars of the north half."""
    h = ck.Surface(Cotto.parts, g)
    corso = shapely.transform(CORSO, lambda c: c - np.array(ck.ORIGIN))
    e = np.array([P(*q) for q in EDGE])
    south = Polygon([*e, *(e[::-1] - N * 14.0)]).intersection(corso)
    ck.drape(m, south, h, GRANITO, 0.03, node=1.0, tile=2.0)
    ck.drape(m, LineString(e).buffer(0.55, single_sided=False, cap_style="flat").intersection(corso), h, STONE, 0.04, (72, 72, 74), node=1.0)
    line = LineString(e)
    s = 1.0
    while s < line.length - 1.0:
        p = np.array(line.interpolate(s).coords[0])
        bar = LineString([p + N * 5.2, p + N * 16.0]).buffer(0.13, cap_style="flat").intersection(corso)
        parts = [q for q in getattr(bar, "geoms", [bar]) if q.geom_type == "Polygon" and q.area > 0.05]
        if parts:
            ck.drape(d, min(parts, key=lambda q: q.distance(Point(p))), h, STONE, 0.03, (70, 72, 76), node=1.0)
        s += 2.9


TERRA, BLU, TURCHESE = (198, 132, 108), (104, 142, 190), (60, 170, 206)


def arredo(m, d, A, g):
    h = ck.Surface(Cotto.parts, g)
    rng = np.random.default_rng(9)
    line = LineString([P(*q) for q in EDGE])
    at = lambda s, w: np.array(line.interpolate(s).coords[0]) + N * w
    a = math.atan2(T[1], T[0])
    for i, s in enumerate(np.arange(6.0, line.length - 6.0, 14.5)):
        p = at(s, -0.75)
        z = h(*p)
        ck.block(m, *p, a, 0.55, 0.55, z, z + 0.32, (40, 40, 42))
        m.tube(METAL, [m.F.W(*p, z + 0.3), m.F.W(*p, z + 4.9)], 0.055, (140, 142, 144), k=6)
        bk.lathe(d, METAL, *p, [(0.07, z + 4.2), (0.13, z + 4.5), (0.12, z + 4.9)], (52, 52, 54), 8)
        q = p + N * 0.35
        ck.block(d, *q, a, 0.5, 0.9, z + 4.98, z + 5.06, (206, 206, 202), METAL)
    for i, s in enumerate((3.0, 9.5, 12.5, 16.5, 23.0, 26.0)):    # terracotta tubs by the grid block
        p = at(s, -1.5)
        ck.planter(m, d, *p, h(*p), a, 1.25, 0.75, 0.62, TERRA, (92, 118, 70), rng)
    for s in (41.0, 47.5, 54.0, 61.0):                        # blue ones by the white house
        p = at(s, -1.45)
        ck.planter(m, d, *p, h(*p), a, 1.0, 1.0, 0.75, BLU, (96, 128, 66), rng)
    for s in (34.5, 72.5):                                    # the round beds with a bench
        p = at(s, -2.4)
        ck.planter(m, d, *p, h(*p), a, 4.2, 1.5, 0.5, (70, 70, 72), (110, 126, 66), rng)
        ck.block(m, *(p + N * 1.15), a, 2.0, 0.45, h(*p), h(*p) + 0.45, (86, 84, 82), METAL)
    for x, y in ((13067.2, -17428.7), (13060.2, -17433.4)):   # the turquoise drums
        u, v = P(x, y)
        z = h(u, v)
        bk.lathe(m, STONE, u, v, [(0.85, z - 0.05), (0.88, z + 0.95), (0.8, z + 1.05), (0.0, z + 1.06)], TURCHESE, 16)
        m.tube(METAL, [m.F.W(u, v, z + 1.0), m.F.W(u, v, z + 7.6)], 0.1, (150, 154, 156), k=8)
    for i, (s, w) in enumerate(((44.5, -3.6), (50.5, -3.2), (57.5, -3.6))):      # the bronze figures
        p = at(s, w)
        z = h(*p)
        ck.block(m, *p, a, 1.0, 0.8, z, z + 0.62, (176, 176, 170))
        bk.statue(d, *p, z + 0.6, 2.4, (84, 98, 88), arm=0)
    for s in (11.0, 14.0, 20.0):                              # closed white sunshades
        p = at(s, -2.6)
        z = h(*p)
        m.tube(METAL, [m.F.W(*p, z), m.F.W(*p, z + 3.0)], 0.035, (150, 150, 150), k=5)
        bk.lathe(d, "mp_kit_tenda", *p, [(0.22, z + 1.2), (0.16, z + 2.1), (0.05, z + 2.95)], (236, 234, 226), 8)
    # signs at both ends of the pedestrian zone
    for s, look in ((1.0, a + math.pi), (line.length - 2.0, a)):
        p = at(s, -1.2)
        q = p + np.array(ck.ORIGIN)
        ck.road_sign(m, d, A, *q, g, "c_zona", look, 0.9, 1.1, 1.5)
    for i in range(5):                                        # the black posts towards the crossing
        p = np.array([13088.6, -17451.0]) + N * 3.0 * i + T * 1.2
        ck.post(m, *p, g, 1.05, 0.07, (36, 36, 38), (232, 232, 230))


def luci(m, d, A, g):
    """The rows of blue and light blue tubes over the whole Corso, each pair on its cable between the houses."""
    line = LineString([P(*q) for q in EDGE])
    a = math.atan2(N[1], N[0])
    for i, s in enumerate(np.arange(4.0, line.length - 8.0, 2.0)):
        p = np.array(line.interpolate(s).coords[0]) + N * 3.9
        z = 239.4 + 0.25 * math.sin(i * 0.9)
        col = ((52, 74, 186), (58, 190, 222), (44, 60, 160), (70, 150, 214))[i % 4]
        for w in ((-1.9, 1.4), (-1.3, 2.0))[i % 2]:
            ck.block(d, *(p + N * w), a, 2.5, 0.07, z, z + 0.07, col, METAL)
        if i % 4 == 0:
            d.tube(METAL, [d.F.W(*(p - N * 7.6), z + 0.5), d.F.W(*p, z + 0.08), d.F.W(*(p + N * 5.4), z + 0.5)], 0.012, (60, 60, 62), k=3)


# ------------------------------------------------------------------ pictures
def _bay(w, h, rng, frame, base, inside=None, mull=2, trans=0.24, sky=40):
    return kit.curtain_cell(w, h, rng, frame=frame, mull=mull, trans=trans, base=base, sky=sky, inside=inside)


def loggia(w, h, rng, wall, glass_):
    """The depth of a loggia: shade, a window with its blind, the far wall."""
    im = Image.new("RGBA", (w, h), wall + (255,))
    d = ImageDraw.Draw(im)
    for y in range(h // 3):
        t = 1 - y / (h / 3) * 0.5
        d.line([(0, y), (w, y)], fill=tuple(int(c * (1 - 0.55 * t)) for c in wall) + (255,))
    g = kit.glass(int(w * 0.62), int(h * 0.82), rng, base=glass_, sky=50)
    im.paste(g, (int(w * 0.1), int(h * 0.18)))
    d.rectangle([int(w * 0.1), int(h * 0.18), int(w * 0.72), int(h * 0.18) + int(h * rng.uniform(0.1, 0.45))], fill=(206, 204, 196, 255))
    d.line([(int(w * 0.41), int(h * 0.18)), (int(w * 0.41), h)], fill=(220, 218, 208, 255), width=5)
    return im


def cells(A, rng):
    A.put("f_media", fc.window(105, 175, rng, frame=(230, 228, 218)))
    A.put("f_balcone", fc.window(110, 230, rng, frame=(222, 214, 196)))
    A.put("f_legno", fc.window(130, 190, rng, frame=(118, 74, 46), bars=2, curtain=False))
    A.put("f_nastro", _bay(110, 200, rng, (168, 172, 176), (92, 102, 112), mull=1, trans=None))
    A.put("f_nastro_b", fc.louvre(110, 200, (150, 154, 158)))
    A.put("f_uff", _bay(150, 170, rng, (52, 54, 60), (48, 58, 72), mull=1, trans=None, sky=80))
    A.put("f_lamelle", fc.louvre(150, 170, (142, 146, 152)))
    A.put("loggia", loggia(230, 150, rng, (214, 192, 140), (64, 74, 82)))
    A.put("loggia_b", loggia(230, 150, rng, (196, 176, 134), (86, 96, 104)))
    A.put("loggia_c", loggia(230, 150, rng, (150, 144, 134), (42, 50, 58)))
    A.put("v_ottico", _bay(260, 280, rng, (40, 42, 44), (54, 60, 66), kit.shop_inside, 2, 0.16))
    A.put("v_scura", _bay(260, 280, rng, (34, 36, 40), (38, 42, 48), kit.office_inside, 2, 0.2))
    A.put("v_medico", _bay(180, 150, rng, (196, 200, 202), (104, 128, 140), None, 2, None, 90))
    A.put("v_farmacia", _bay(280, 300, rng, (28, 30, 32), (62, 88, 82), kit.shop_inside, 1, 0.24))
    A.put("v_farmacia_p", _bay(280, 300, rng, (28, 30, 32), (50, 64, 62), kit.shop_inside, 3, 0.24))
    A.put("vetrina", boutique(260, 290, rng, (96, 90, 82)))
    A.put("vetrina_b", boutique(260, 290, rng, (32, 32, 34)))
    A.put("vetrina_c", fc.shop(260, 290, rng))
    A.put("p_vetro", _bay(130, 260, rng, (60, 62, 66), (70, 80, 88), None, 2, 0.2))
    A.put("p_nera", fc.panel_door(150, 330, (38, 34, 36)))
    A.put("p_ferro", fc.panel_door(140, 280, (84, 78, 72)))
    im = Image.new("RGBA", (130, 300), (206, 148, 62, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([8, 0, 122, 88], fill=(62, 70, 62, 255))
    for y in range(96, 300, 17):
        d.rectangle([12, y, 118, y + 11], fill=(166, 100, 40, 255))
    A.put("p_oratorio", im)
    im = Image.new("RGBA", (90, 240), (30, 30, 34, 255))
    d = ImageDraw.Draw(im)
    for x in range(-240, 90, 15):
        d.line([(x, 0), (x + 240 * 0.4, 240)], fill=(104, 104, 104, 255), width=3)
        d.line([(x + 240 * 0.4, 0), (x, 240)], fill=(104, 104, 104, 255), width=3)
    A.put("grata", im)
    im = Image.new("RGBA", (260, 184), (164, 164, 156, 255))
    d = ImageDraw.Draw(im)
    for i, y in enumerate(range(26, 164, 15)):
        w = 50 + (i * 37) % 46
        d.line([(130 - w, y), (130 + w, y)], fill=(74, 72, 68, 255), width=5)
    A.put("lapide", im)
    A.put("vetro_verde", Image.new("RGBA", (40, 40), (150, 196, 190, 255)))
    for k, c in (("g_oliva", (128, 122, 84)), ("g_grigia", (150, 156, 164)), ("g_crema", (206, 202, 188)), ("g_marrone", (106, 78, 60))):
        A.put(k, fc.louvre(64, 190, c))
    A.put("ferro", fc.ironwork())
    im = Image.new("RGBA", (220, 260), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.polygon([(30, 130), (130, 20), (200, 20), (110, 130), (200, 240), (130, 240)], fill=(36, 50, 48, 255))
    A.put("freccia", im)
    im = Image.new("RGBA", (180, 220), (240, 240, 238, 255))
    d = ImageDraw.Draw(im)
    kit.ctext(d, (0, 6, 180, 46), "ZONA", kit.font(kit.INTER_B, 34), (26, 26, 28, 255))
    d.ellipse([32, 56, 148, 172], fill=(24, 84, 170, 255))
    for x, s in ((74, 1.0), (108, 0.75)):
        d.ellipse([x - 8 * s, 78, x + 8 * s, 78 + 16 * s], fill=(250, 250, 250, 255))
        d.polygon([(x - 10 * s, 98), (x + 10 * s, 98), (x + 14 * s, 152), (x + 2, 124), (x - 14 * s, 152)], fill=(250, 250, 250, 255))
    kit.ctext(d, (0, 178, 180, 214), "pedonale", kit.font(kit.INTER_B, 24), (26, 26, 28, 255))
    A.put("c_zona", im)


def words(A, rng):
    text(A, "s_banca", "BancaStatica", 420, 60, (60, 70, 74), 46)
    text(A, "s_medico", "centro mediko", 420, 60, (70, 150, 190), 44)
    text(A, "s_sigari", "Sigari Cubisti e Tabacchi", 420, 56, (250, 246, 236), 34, font=kit.SERIF, bg=(170, 34, 40, 255))
    text(A, "s_boutique", "BOUTIQUE PELUCHINI", 460, 48, (230, 222, 206), 34, sp=2, bg=(40, 34, 32, 255))
    text(A, "s_farmacia", "FARMACIA SAN GOTTARDINO", 640, 52, (214, 226, 220), 38, sp=3)
    text(A, "s_farmacia_i", "FARMACIA INTERSTELLARE", 520, 56, (90, 66, 30), 38, sp=1, bg=(238, 214, 120, 255))
    text(A, "s_cambio2", "CAMBIO - SCAMBIO - WECHSELSTUBE", 760, 60, (30, 30, 32), 44, sp=2)
    text(A, "s_cambio3", "cambiamo", 300, 56, (246, 246, 244), 44, bg=(196, 40, 60, 255))
    text(A, "s_tatuaggi", "TATTOOPO", 330, 56, (244, 244, 242), 42, sp=2, bg=(24, 30, 48, 255))
    text(A, "s_pelle", "PELLICCERIA FINTA PELLE", 620, 50, (240, 240, 236), 38, sp=2)
    text(A, "s_osteria", "Osteria del Contrabbandiere", 600, 56, (120, 58, 40), 42, font=kit.SERIF)
    ck.signs(A)


def textures():
    rng = np.random.default_rng(1882)
    return ck.files(rng, "cotto", "granito"), atlas(rng, cells, words)


# ------------------------------------------------------------------ the list
Z0 = 228.5
NORD = [
    *wrap("Giallo", [(12967.25, -17355.73), (12959.07, -17370.31), (12926.75, -17352.0), (12934.92, -17337.42)], Z0, 251.7, [giallo] * 3, balconies=True),
    *wrap("Fatima", [(12976.31, -17368.18), (12972.2, -17375.84), (12964.72, -17371.83), (12968.83, -17364.16)], Z0, 240.4, [fianco_oratorio, fatima, fianco_oratorio]),
    ck.loose("Gradini", gradini),
    fc.building("Scuro", (12987.6, -17386.6), (12975.9, -17380.0), Z0, 254.2, scuro, balconies=True),
    fc.building("ScuroFianco", (12975.9, -17380.0), (12987.48, -17358.98), Z0, 254.2, scuro, balconies=True),
    *wrap("Angolo", [(13011.68, -17372.54), (13000.7, -17393.65), (12987.6, -17386.6)], Z0, 246.6, [angolo] * 2, balconies=True),
    *wrap("Crema", [(13056.13, -17371.69), (13035.48, -17410.53), (13006.37, -17395.1)], Z0, 243.8, [crema] * 2, balconies=True),
    ck.loose("Boutique", boutique_bassa),
    *wrap("Medico", [(13074.14, -17404.88), (13064.2, -17423.7), (13046.2, -17414.2), (13056.19, -17395.42)], Z0, 242.4, [bianco_medico] * 3, balconies=True),
    *wrap("Banca", [(13093.51, -17422.14), (13086.75, -17435.4), (13069.52, -17426.34)], Z0, 244.5, [banca] * 2, balconies=True),
    fc.building("Scatola", (13098.49, -17406.32), (13090.88, -17420.76), Z0, 244.7, scatola, balconies=True)]
SUD = [
    *wrap("Griglia", [(12932.11, -17419.3), (12951.37, -17379.08), (12980.32, -17395.58)], Z0, 252.4, [griglia] * 2, balconies=True),
    fc.building("Oliva", (12978.67, -17397.79), (13000.83, -17410.08), Z0, 240.8, oliva, balconies=True),
    fc.building("RosaA", (13005.98, -17412.44), (13012.52, -17415.91), Z0, 240.8, rosa, balconies=True),
    fc.building("RosaB", (13009.95, -17414.23), (13023.18, -17419.69), Z0, 240.8, rosa, balconies=True),
    fc.building("Osteria", (13023.3, -17419.95), (13029.6, -17422.33), Z0, 240.8, osteria, balconies=True),
    fc.building("Grigie", (13031.99, -17423.22), (13045.88, -17428.42), Z0, 240.8, grigie, balconies=True),
    *wrap("Farmacia", [(13044.88, -17437.13), (13048.35, -17430.3), (13061.58, -17437.35), (13057.26, -17447.25)], Z0, 241.5, [farmacia] * 3, balconies=True),
    fc.building("Pensilina", (13067.16, -17440.6), (13090.06, -17452.5), Z0, 241.0, pensilina, balconies=True)]
TAVOLI = [cafe("TavoliOsteria", (13036.5, -17420.9), (13021.5, -17414.6), 2, 6, (120, 84, 56), [(150, 110, 74)], [(3.4, 1.9, 3.8, (222, 214, 202)), (10.6, 1.9, 3.8, (222, 214, 202))]),
          cafe("TavoliGriglia", (12976.0, -17390.9), (12966.0, -17385.5), 1, 5, (206, 206, 202), [(236, 236, 234)], [])]
BUILDINGS = [*NORD, *SUD, Cotto, ck.loose("Pavimento", pavimento), ck.loose("Arredo", arredo), ck.loose("Luci", luci), *TAVOLI]
FACADES = [b for b in NORD + SUD if hasattr(b, "push_back")]


def corso_step(root, report=None):
    if not bk.has(root, GROUP):
        Cotto.take(root)
        Cotto.fill(root)
        bk.clear_plants(root, [CORSO])
    return kit.run_step(GROUP, BUILDINGS, textures, root, report, origin_z=230.0, near=60.0, mats=ck.materials("cotto", "granito"))
