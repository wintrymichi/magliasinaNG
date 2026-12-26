"""Piazza Indipendenza at Chiasso, by hand from free photos (2026-12-26).

Palazzo Chiesa in honey stone over green arcades, with its clock tower, belfry and bronze figure; the cream palazzo of the bank with
its twin arched windows and the lower wing with the carriage gate; the pink palazzo of Via Bossi with its iron balconies, the red
block with the white frames across the street; the grey slab building of the post, the hotel of black and white bands on its
piers, the striped granite bank with the saw-tooth crown over its terraces, the corner house with orange courses, the grey stone
palazzo beside it and the yellow one with the stucco frames. The crossing is reddish asphalt, the pedestrian square light granite with
its fountain jets, great trimmed trees in concrete troughs, benches, a red kiosk; the Corso to the north goes on in red tiles.

Photos (draft release foto-chiasso, never in git; docs/chiasso_foto.md): Mapillary 2018, 2024, Wikimedia Commons 40594559.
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
from chiasso_corso import GRANITO, _bay, loggia
from chiasso_kit import COTTO, P
from facciate import DEPTH, IRON, RUST, STONE, arch, rect, segment_arch
from lugano_riva import METAL, Row, atlas, boutique, eaves, even, floors, stone_balcony, street, text, wrap

GROUP = "chiasso_piazza"
ROSSO, TRAV, STRI = "mp_kit_rosso", "mp_kit_travertino", "mp_kit_strisce"
WHITE = (255, 255, 255)
Z0 = 227.5
VERDE, BRUNO = (112, 132, 124), (208, 176, 138)          # the green stone of the arcades, the trim of the Palazzo Chiesa


# ------------------------------------------------------------------ Palazzo Chiesa
def arcate(f, g, n, h=4.5, shops=("vetrina_b", "v_scura")):
    """n round arches in green stone on square piers, dark shops behind, a plain frieze with the black line."""
    w = f.L / n
    r = min(w * 0.4, 1.35)
    f.wall(f.z0, g + h, VERDE, STONE, [(arch((i + 0.5) * w, g + 0.02, 2 * r, h - 1.05), shops[i % len(shops)]) for i in range(n)], reveal=(88, 104, 98))
    for i in range(n + 1):
        u = min(max(i * w, 0.35), f.L - 0.35)
        f.d.box(STONE, u - 0.42, u + 0.42, DEPTH, DEPTH + 0.07, f.z0, g + 0.55, (98, 118, 110), 2.0, skip=("-v",))
    f.band(g + h - 0.12, 0.16, 0.12, (46, 50, 50))
    return g + h + 0.04


def file_chiesa(f, z, n, fl, top, balcony=(), bays=(), a=0.0, b=1.0):
    """The rows of upright windows between flat courses, with their stone frames, balconies or closed bays."""
    h = (top - z) / fl
    axes = even(n, a, b)
    holes = [(rect(f.x(s), z + j * h + 1.0, 1.15, 1.65), "f_media" if (i + 2 * j) % 4 else "f_serr") for i, s in enumerate(axes) for j in range(fl)]
    f.wall(z, top, WHITE, TRAV, holes)
    for q, _ in holes:
        f.surround(q, BRUNO, 0.12, 0.05, sill=0.14)
    for j in range(1, fl):
        f.band(z + j * h + 0.1, 0.12, 0.05, BRUNO)
    for i, j in balcony:
        stone_balcony(f, f.x(axes[i]), z + j * h + 0.96, 2.3, BRUNO, out=0.75, h=0.85, step=0.36)
    for i, j in bays:                                        # shallow stone bays under the windows
        u = f.x(axes[i])
        f.d.box(TRAV, u - 1.3, u + 1.3, DEPTH, DEPTH + 0.55, z + j * h + 0.1, z + j * h + 0.96, WHITE, 2.0, skip=("-v",))
        f.d.box(STONE, u - 1.4, u + 1.4, DEPTH, DEPTH + 0.65, z + j * h + 0.94, z + j * h + 1.05, BRUNO, 2.0, skip=("-v",))


def chiesa_gronda(f, top):
    f.cornice(top, 0.55, 0.6, BRUNO)


def chiesa_nord(f):
    z = arcate(f, 231.2, 8, 4.9)
    n = 8
    file_chiesa(f, z, n, 3, 246.75, balcony=[(1, 1), (5, 1), (6, 1)], bays=[(3, 1), (3, 2)])
    chiesa_gronda(f, 246.75)
    f.sign("s_moeven", f.x(0.3), 235.2, 4.6, 0.62)
    f.sign("s_telefoni", f.x(0.86), 235.25, 3.0, 0.5)


def chiesa_curva(f):
    z = 236.14
    f.wall(f.z0, z, VERDE, STONE, [(rect(f.L / 2, 231.3, f.L * 0.62, 3.2), "v_scura")])
    f.wall(z, 246.75, WHITE, TRAV, [(rect(f.L / 2, z + 3.54 * j + 1.0, 1.1, 1.65), "f_media") for j in range(3)] if f.L > 2 else [])
    f.band(z - 0.12, 0.16, 0.12, (46, 50, 50), 0.0, f.L)
    f.cornice(246.75, 0.55, 0.6, BRUNO, 0.0, f.L)


def chiesa_est(f):
    """Via Soldini: a tall green plinth, the shop windows with red blinds, stone everywhere above."""
    G = 230.7
    f.wall(f.z0, G + 1.1, VERDE, STONE)
    axes = even(9, 0.02, 0.98)
    door = 5
    h = [(rect(f.x(s), G + 1.1, 1.9, 2.4), "tenda_rossa") if i != door else (rect(f.x(s), G + 1.1, 1.3, 2.3), "p_legno") for i, s in enumerate(axes)]
    z = G + 4.6
    f.wall(G + 1.1, z, WHITE, TRAV, h)
    fl, top = 4, 249.7
    H = (top - z) / fl
    holes = [(rect(f.x(s), z + j * H + 1.0, 1.35, 1.6), "f_media" if (i + j) % 3 else "f_serr") for i, s in enumerate(axes) for j in range(fl)]
    f.wall(z, top, WHITE, TRAV, holes)
    for q, _ in holes:
        f.surround(q, BRUNO, 0.1, 0.04, sill=0.12)
    f.band(z - 0.1, 0.2, 0.14, BRUNO)
    f.band(z + 3 * H + 0.2, 0.14, 0.06, BRUNO)
    u = f.x(axes[door])
    f.relief(Polygon([(u - 1.2, G + 3.75), (u + 1.2, G + 3.75), (u, G + 4.5)]), DEPTH, DEPTH + 0.25, BRUNO)
    f.sign("s_touring", f.x(0.72), z + 0.2, 4.4, 0.6)
    f.sign("s_moeven", f.x(0.92), z + 0.2, 3.8, 0.55)
    chiesa_gronda(f, top)


def chiesa_ovest(f):
    """Towards the square: arches, three rows, a balcony on each; at the left the corner of the tower."""
    z = arcate(f, 232.2, 5, 3.95)
    file_chiesa(f, z, 6, 3, 246.75, balcony=[(1, 1), (3, 1), (5, 1)])
    chiesa_gronda(f, 246.75)
    f.sign("s_moeven", f.x(0.12), 235.35, 3.6, 0.55)


def ala_piazza(f):
    """The wing towards the post: dark panels and a concrete roof on the ground, five rows, big stone balconies."""
    G, n = 232.35, max(3, int(round(f.L / 3.4)))
    ws = f.L / n
    f.wall(f.z0, G + 3.9, VERDE, STONE, [(box(i * ws + 0.25, G + 0.45, (i + 1) * ws - 0.25, G + 3.1), "v_locale") for i in range(n)])
    top = 249.1
    z = G + 3.9
    fl = 4
    h = (top - z) / fl
    axes = even(n)
    holes = [(rect(f.x(s), z + j * h + 0.95, 1.35, 1.6 if j < 3 else 1.2), "f_media" if (i + j) % 3 else "f_serr") for i, s in enumerate(axes) for j in range(fl)]
    f.wall(z, top, WHITE, TRAV, holes)
    for q, _ in holes:
        f.surround(q, BRUNO, 0.1, 0.05, sill=0.12)
    for i, s in enumerate(axes):
        stone_balcony(f, f.x(s), z + h + 0.9, 2.5, BRUNO, out=0.85, h=0.85, step=0.36)
    f.band(z + 3 * h + 0.12, 0.35, 0.14, BRUNO)
    f.cornice(top, 0.6, 0.65, BRUNO)
    f.sign("s_moeven", f.x(0.35), G + 4.1, 4.2, 0.62)


def pensilina_locale(m, d, A, g):
    """The concrete roof on piers round the west wing, its lamps."""
    a, b, c = (np.array(P(*q)) for q in ((12907.4, -17377.1), (12895.9, -17370.5), (12889.1, -17382.7)))
    line = LineString([c, b, a])
    ring = line.buffer(3.4, single_sided=True, join_style="mitre")
    z = 235.75
    ck.slab(m, ring, z, z + 0.45, (176, 174, 166), STONE)
    edge = line.offset_curve(3.0, join_style="mitre")
    for s in np.arange(0.4, edge.length, 4.2):
        p = np.array(edge.interpolate(s).coords[0])
        ck.block(m, *p, 0.5, 0.5, 0.5, g(*p) - 0.2, z, (98, 118, 110))
    for s in np.arange(2.0, line.length - 1, 3.3):
        p = np.array(line.offset_curve(0.38).interpolate(s).coords[0])
        d.blob(METAL, d.F.W(*p, 234.3), (0.12, 0.12, 0.16), (250, 226, 160), np.random.default_rng(2), k=5)


TORRE = np.array([(12919.75, -17366.45), (12915.35, -17364.1), (12917.45, -17360.25), (12921.75, -17362.5)])     # counterclockwise
TORRE = TORRE if shapely.LinearRing(TORRE).is_ccw else TORRE[::-1]


def torre(m, d, A, g):
    """The clock tower: stone bands and tall slits, the clock on its four sides, the open belfry, the bronze figure."""
    c = TORRE.mean(0) - np.array(ck.ORIGIN)
    q = TORRE - np.array(ck.ORIGIN)
    at = lambda k: c + (q - c) * k
    m.ring(TRAV, at(1.05), 246.2, 251.3, WHITE, 2.0)
    m.poly_flat(STONE, at(1.05), 251.3, True, BRUNO, 2.0)
    for z, k, h in ((247.2, 1.12, 0.2), (250.95, 1.14, 0.22), (251.15, 1.2, 0.2), (252.9, 1.02, 0.18), (255.55, 1.05, 0.2), (255.75, 1.12, 0.18)):
        ck.slab(d, Polygon(at(k)), z, z + h, BRUNO, STONE)
    m.prism(TRAV, at(0.94), 251.3, 252.95, WHITE, 2.0)
    for p in at(0.8):                                        # the piers of the belfry
        ck.block(m, *p, math.atan2(*(q[1] - q[0])[::-1]), 0.7, 0.7, 252.95, 255.6, BRUNO)
    m.prism(STONE, at(0.92), 255.9, 256.35, BRUNO, 2.0, bottom=True)
    for i in range(4):
        a, b = at(1.0)[i], at(1.0)[(i + 1) % 4]
        t = (b - a) / np.hypot(*(b - a))
        n = np.array([t[1], -t[0]])
        look = math.atan2(n[1], n[0])
        mid = (a + b) / 2
        for s in (-1.1, 0.0, 1.1):
            ck.sheet(d, A, *(mid + t * s + n * 0.14), 247.55, look, 0.72, 2.6, "feritoia", back=None, mat=ck.ATLAS)
            for e in (-0.44, 0.44):
                ck.block(d, *(mid + t * (s + e) + n * 0.2), look, 0.16, 0.1, 247.4, 250.3, BRUNO)
        w = (at(0.94)[i] + at(0.94)[(i + 1) % 4]) / 2
        ck.sheet(d, A, *(w + n * 0.06), 251.42, look, 1.36, 1.36, "orologio_q", back=None, mat=ck.ATLAS)
        for s in (-1, 1):                                    # the arches between the piers
            e = (at(0.8)[i] + at(0.8)[(i + 1) % 4]) / 2
            ck.block(d, *(e + t * s * 0.72), look, 0.6, 0.35, 254.9, 255.6, BRUNO)
    bk.lathe(d, METAL, *c, [(0.5, 253.9), (0.42, 254.3), (0.3, 254.7), (0.05, 254.95)], (72, 74, 66), 10)       # the bell
    d.tube(METAL, [d.F.W(*c, 254.9), d.F.W(*c, 255.6)], 0.04, IRON, k=4)
    ck.block(d, *c, 0.4, 1.0, 1.0, 256.3, 256.75, (92, 96, 88))
    bk.statue(d, *c, 256.7, 3.3, (74, 82, 74), arm=1)
    d.tube(METAL, [d.F.W(c[0] + 0.45, c[1], 259.0), d.F.W(c[0] + 0.55, c[1], 260.9)], 0.05, (74, 82, 74), k=5)


# ------------------------------------------------------------------ the cream palazzo of the bank
CREMA, CSTUC = (230, 220, 204), (240, 234, 222)


def bifora(f, u, z, w, h, cell="f_arco"):
    """A twin arched window with its little column, sill and moulded head. -> holes"""
    r = w / 4 - 0.07
    out = [(arch(u + s * (w / 4 + 0.02), z, 2 * r, h), cell) for s in (-1, 1)]
    f.d.box(STONE, u - 0.07, u + 0.07, DEPTH - 0.1, DEPTH + 0.07, z, z + h - r, CSTUC, 2.0, skip=("-v",))
    f.d.box(STONE, u - 0.13, u + 0.13, DEPTH - 0.1, DEPTH + 0.1, z + h - r - 0.12, z + h - r + 0.02, CSTUC, 2.0, skip=("-v",))
    f.d.box(STONE, u - w / 2 - 0.2, u + w / 2 + 0.2, DEPTH, DEPTH + 0.2, z - 0.16, z, CSTUC, 2.0, skip=("-v",))
    for q, _ in out:
        f.relief(fc.around(q, 0.13, True), DEPTH - 0.01, DEPTH + 0.08, CSTUC)
    return out


def bps(f):
    """Smooth jointed ground floor with arched shops, two rows of twin arched windows, little square twins under the eaves."""
    G, top = 232.0, 246.55
    f.wall(f.z0, G + 0.75, (176, 176, 176), STONE)
    n = 4 if f.L > 14 else 3
    axes = even(n, 0.02, 0.98)
    piazza = f.L > 17
    z1 = G + 4.55
    kinds = ("bancomat", "f_verde", "f_verde", "f_verde") if not piazza else ("v_banca", "p_grande", "v_banca", "v_banca")
    holes = []
    for i, s in enumerate(axes):
        u = f.x(s)
        if kinds[i % 4] == "f_verde":
            holes += bifora(f, u, G + 1.25, 1.75, 2.3, "f_verde")
        else:
            q = segment_arch(u, G + 0.75 if kinds[i % 4] != "p_grande" else G + 0.05, 2.1, 3.0 if kinds[i % 4] != "p_grande" else 3.6, 0.4)
            holes.append((q, kinds[i % 4]))
            f.surround(q, CSTUC, 0.22, 0.09, sill=0)
    f.wall(G + 0.75, z1, CREMA, RUST, [(h.intersection(box(0, G + 0.75, f.L, 300)), c) for h, c in holes])
    f.cornice(z1, 0.3, 0.3, CSTUC)
    z = z1 + 0.3
    h = (top - z) / 2.5
    holes = []
    for j in range(2):
        for i, s in enumerate(axes):
            holes += bifora(f, f.x(s), z + j * h + 0.85, 1.7, 2.35)
    for s in axes:
        for e in (-0.42, 0.42):
            holes.append((rect(f.x(s) + e, z + 2 * h + 0.75, 0.62, 0.95), "f_media"))
        f.relief(fc.around(rect(f.x(s), z + 2 * h + 0.75, 1.46, 0.95), 0.12), DEPTH - 0.01, DEPTH + 0.06, CSTUC)
    f.wall(z, top, CREMA, PLASTER, holes)
    for j in (1, 2):
        f.band(z + j * h + 0.05, 0.2, 0.1, CSTUC)
    f.quoins(z, top - 0.2, CSTUC, ((0.0, 1), (f.L, -1)), 0.7, 0.42, 0.06)
    f.cornice(top, 0.55, 0.85, CSTUC, dentil=0.7)
    if piazza:
        f.iron_balcony(f.x(axes[1]), z + 0.8, 3.0, 0.95, slab=CSTUC)
        f.sign("s_bips", f.x(axes[1]), G + 3.75, 1.9, 0.3)
        for e, k in ((-0.7, "b_ch"), (0.7, "b_ti")):       # the flags over the balcony
            u = f.x(axes[1]) + e
            W, x = f.d.F.W, f.A.cells[k]
            f.d.tube(METAL, [W(u, DEPTH + 0.9, z + 1.5), W(u, DEPTH + 2.3, z + 3.6)], 0.035, (210, 206, 196), k=5)
            q = [W(u, DEPTH + 1.3, z + 1.0), W(u, DEPTH + 2.25, z + 1.4), W(u, DEPTH + 2.2, z + 3.4), W(u, DEPTH + 1.3, z + 2.1)]
            f.d.quad(ck.CLOTH, q, (*f.d.F.T, 0), [(x[0], x[1]), (x[2], x[1]), (x[2], x[3]), (x[0], x[3])], WHITE)


def bps_ala(f):
    """The lower wing: the carriage gate, small windows with heavy heads."""
    G, top = 231.7, 243.5
    f.wall(f.z0, G + 0.7, (176, 176, 176), STONE)
    axes = [0.18, 0.5, 0.82]
    gate = arch(f.x(0.2), G + 0.05, 2.5, 3.5)
    holes = [(gate, "androne")]
    for s in (0.55, 0.84):
        holes += bifora(f, f.x(s), G + 1.2, 1.3, 2.0, "f_verde")
    f.wall(G + 0.7, G + 4.1, CREMA, RUST, [(h.intersection(box(0, G + 0.7, f.L, 300)), c) for h, c in holes])
    f.surround(gate, CSTUC, 0.24, 0.1, sill=0)
    f.band(G + 4.1, 0.25, 0.18, CSTUC)
    floors(f, G + 4.35, top, axes, [Row(1.0, 1.05, 0.55, 0.22, frame=0.16, hat="curve", cell="f_media"), Row(0.95, 1.05, 0.55, 0.22, frame=0.16, hat="flat", cell="f_media")], CREMA, CSTUC)
    f.cornice(top, 0.4, 0.6, CSTUC, dentil=0.7)


# ------------------------------------------------------------------ Via Bossi
def rosa_bossi(f):
    """The long pink palazzo: rusticated ground floor, three rows, iron balconies, an attic of arches."""
    C, S, R = (222, 178, 154), (228, 208, 190), (212, 166, 146)
    G = 230.9
    n = 14
    axes = even(n, 0.01, 0.99)
    z = street(f, 4.2, R, [(s, 1.5, 2.9, ("vetrina", "vetrina_b", "p_ferro", "vetrina_c")[i % 4], "segment") for i, s in enumerate(axes)], RUST, S, G)
    iron = tuple(i for i in range(n) if i % 3 == 1)
    floors(f, z, 249.1, axes, [Row(1.05, 1.15, 0.6, 0.18, frame=0.2, hat="curve", cell="f_balcone", iron=iron, bw=2.5), Row(1.0, 1.15, 0.6, 0.18, frame=0.18, hat="tri", cell="f_balcone", iron=iron, bw=2.2),
                               Row(0.95, 1.1, 0.58, 0.2, frame=0.16, cell="f_media", iron=(4, 7, 10), bw=2.0), Row(0.75, 1.0, 0.6, 0.2, "arch", frame=0.14, cell="f_arco")], C, S)
    f.quoins(z, 248.9, S, ((0.0, 1), (f.L, -1)), 0.8, 0.5, 0.07)
    f.cornice(249.1, 0.55, 0.85, S, dentil=0.65)


def rosso_bossi(f):
    """The red block: white uprights over the whole height, broad grey windows, a white lattice at the roof."""
    R, W_ = (196, 88, 64), (232, 232, 228)
    G = 230.3
    n = max(3, int(round(f.L / 3.4)))
    ws = f.L / n
    f.wall(f.z0, G + 4.2, (72, 70, 70), STONE, [(box(i * ws + 0.15, G + 0.2, (i + 1) * ws - 0.15, G + 3.4), ("v_scura", "vetrina_b", "v_ottico")[i % 3]) for i in range(n)])
    f.d.box(METAL, 0.0, f.L, DEPTH, DEPTH + 0.7, G + 3.75, G + 4.2, W_, 2.0, skip=("-v",))
    z, top, fl = G + 4.2, 253.4, 6
    h = (top - z) / fl
    f.wall(z, top, R, PLASTER, [(rect((i + 0.5) * ws, z + j * h + 0.95, ws * 0.62, 1.65), "f_nastro" if (i + j) % 3 else "f_nastro_b") for i in range(n) for j in range(fl)])
    for i in range(n + 1):
        u = min(max(i * ws, 0.12), f.L - 0.12)
        f.d.box(METAL, u - 0.1, u + 0.1, DEPTH, DEPTH + 0.35, z, top + 1.1, W_, 2.0, skip=("-v",))
    for j in range(fl + 1):
        f.d.box(METAL, 0.0, f.L, DEPTH, DEPTH + 0.2, z + j * h - 0.08, z + j * h + 0.06, W_, 2.0, skip=("-v",))
    f.d.box(METAL, 0.0, f.L, DEPTH - 0.1, DEPTH + 0.35, top + 1.0, top + 1.12, W_, 2.0)


# ------------------------------------------------------------------ south-west side
def posta(f):
    """The post: great plates of grey slate, rows of square windows cut sharp, below a recess of concrete and glass."""
    K, G = (142, 152, 168), 232.3
    top, z, fl = 253.2, G + 4.3, 5
    n = max(4, int(round(f.L / 3.0)))
    ws = f.L / n
    front = f.L > 25
    f.wall(f.z0, G + 0.5, (150, 148, 144), STONE)
    low = [(box(i * ws + (0.0 if i else 0.4), G + 0.55, (i + 1) * ws - (0.0 if i < n - 1 else 0.4), G + 3.0), "v_agenzia") for i in range(n)] if not front else \
        [(box(f.x(0.94), G + 0.55, f.x(0.45), G + 3.0), None)]
    f.wall(G + 0.5, z, (176, 172, 164), STONE, low)
    if front:
        a, b = f.x(0.94), f.x(0.45)
        for i in range(5):
            w = (b - a) / 5
            f.d.picture(ck.ATLAS, a + (i + 0.5) * w, 0.0, G + 0.55, w, 2.45, "+v", f.A, "v_ottico" if i % 2 else "v_scura", off=0.1)
        f.sign("s_posta", f.x(0.7), G + 3.35, 4.4, 0.6)
    else:
        f.d.box(METAL, 0.1, f.L - 0.1, DEPTH, DEPTH + 0.35, G + 3.1, G + 3.9, (44, 150, 150), 2.0, skip=("-v",))
        f.sign("s_viaggi", f.x(0.42), G + 3.2, 7.4, 0.6, DEPTH + 0.35)
    h = (top - z) / fl
    holes = [(rect((i + 0.5) * ws, z + j * h + 1.05, 1.5, 1.6), "f_scura" if (3 * i + j) % 5 else "f_nastro_b") for i in range(n) for j in range(fl)]
    f.wall(z, top, K, STONE, holes, tile=3.0)
    for j in range(2 * fl + 1):                              # the joints of the plates
        f.d.box(METAL, 0.0, f.L, DEPTH, DEPTH + 0.006, z + j * h / 2 - 0.02, z + j * h / 2 + 0.02, (104, 112, 126), 2.0, skip=("-v", "-u", "+u")) if j % 2 == 0 else None
    for i in range(n + 1):
        u = min(max(i * ws, 0.03), f.L - 0.03)
        f.d.box(METAL, u - 0.02, u + 0.02, DEPTH, DEPTH + 0.006, z, top, (104, 112, 126), 2.0, skip=("-v", "-z", "+z"))
    f.d.box(METAL, -0.7, f.L + 0.7, -0.3, DEPTH + 0.75, top, top + 0.4, (92, 96, 104), 2.0)


def vetrocemento(f):
    """The low wall along the road to the underpass: panels of glass bricks between concrete piers under a deep eave."""
    G = 231.9
    top = 236.3
    n = 7
    ws = f.L / n
    f.wall(f.z0, top, (150, 142, 128), STONE, [(box(i * ws + 0.3, G + 1.0, (i + 1) * ws - 0.3, G + 3.5), "vetrocemento") for i in range(n)])
    for i in range(n + 1):
        u = min(max(i * ws, 0.2), f.L - 0.2)
        f.d.box(STONE, u - 0.2, u + 0.2, DEPTH, DEPTH + 0.2, f.z0, top, (168, 160, 146), 2.0, skip=("-v",))
    f.d.box(STONE, -0.2, f.L + 0.2, 0.0, DEPTH + 0.8, top, top + 0.35, (118, 108, 98), 2.0)


def albergo(f):
    """The hotel of bands: big white-framed windows, black spandrels, white uprights; an open ground floor on piers."""
    G = 232.1
    n = max(5, int(round(f.L / 2.6)))
    ws = f.L / n
    z, top, fl = G + 4.4, 251.9, 5
    f.wall(f.z0, z, (206, 204, 196), STONE, [(box(i * ws + 0.2, G + 0.35, (i + 1) * ws - 0.2, G + 3.5), "v_scura" if i % 3 else "v_ottico") for i in range(n)])
    h = (top - z) / fl
    f.wall(z, top, (26, 28, 32), METAL, [(box(0.1, z + j * h + 1.0, f.L - 0.1, z + (j + 1) * h - 0.15), None) for j in range(fl)])
    for j in range(fl):
        for i in range(n):
            f.d.picture(ck.ATLAS, 0.1 + (i + 0.5) * (f.L - 0.2) / n, 0.0, z + j * h + 1.0, (f.L - 0.2) / n, h - 1.15, "+v", f.A, "f_albergo" if (i + j) % 4 else "f_albergo_b", off=0.14)
        f.d.box(METAL, 0.0, f.L, DEPTH, DEPTH + 0.08, z + j * h + 0.9, z + j * h + 1.0, (236, 236, 232), 2.0, skip=("-v",))
        f.d.box(METAL, 0.0, f.L, DEPTH, DEPTH + 0.08, z + (j + 1) * h - 0.15, z + (j + 1) * h - 0.05, (236, 236, 232), 2.0, skip=("-v",))
    for i in range(n + 1):
        u = min(max(i * ws, 0.06), f.L - 0.06)
        f.d.box(METAL, u - 0.06, u + 0.06, DEPTH, DEPTH + 0.16, z, top, (226, 226, 222), 2.0, skip=("-v",))
    f.band(top, 0.4, 0.2, (210, 210, 206))


def albergo_portico(m, d, A, g):
    """The white slab round the hotel's foot on round piers, creepers and flags on its edge."""
    pts = [np.array(P(*q)) for q in ((12867.0, -17406.6), (12879.8, -17384.2), (12901.2, -17396.6))]
    line = LineString(pts)
    ring = line.buffer(3.1, single_sided=True, join_style="mitre")
    z = 235.75
    ck.slab(m, ring, z, z + 0.55, (224, 222, 214), STONE)
    edge = line.offset_curve(2.6, join_style="mitre")
    for s in np.arange(1.0, edge.length, 5.4):
        p = np.array(edge.interpolate(s).coords[0])
        zz = g(*p)
        m.tube(STONE, [m.F.W(*p, zz - 0.2), m.F.W(*p, z)], 0.27, (222, 220, 212), k=10)
        d.tube(STONE, [d.F.W(*p, zz - 0.2), d.F.W(*p, zz + 0.55)], 0.3, (146, 144, 138), k=10)
    rng = np.random.default_rng(12)
    out = line.offset_curve(3.0, join_style="mitre")
    for s in np.arange(out.length * 0.52, out.length - 0.3, 0.62):    # towards the square only
        p = np.array(out.interpolate(s).coords[0])
        ck.bush(d, *p, z + 0.25, 0.55, (74, 104, 56), rng, 2)
        if rng.random() < 0.5:
            d.blob("mp_kit_leaf", d.F.W(*p, z + 0.1), (0.3, 0.3, 0.5), (84, 116, 60), rng, k=5)
    for i, k in enumerate(("b_ch", "b_ti", "b_citta", "b_ch")):
        p = np.array(out.interpolate(out.length * 0.56 + i * 4.6).coords[0])
        ck.flag(m, d, A, *(p + np.array(ck.ORIGIN)), lambda u, v: z + 0.3, 5.2, k, 0.6)
    ck.sheet(d, A, *(pts[1] + np.array([-0.3, 0.7])), 240.0, 2.1, 1.0, 9.0, "s_albergo", back=(40, 44, 50))


# ------------------------------------------------------------------ the striped bank
def striscia(f):
    """The bank: bands of dark and white granite, square windows in five rows, a dark arcade at its foot."""
    G, top = 232.4, 253.9
    corso = f.L > 40 and f.d.F.T[1] < -0.3
    n = max(3, int(round(f.L / 3.7)))
    ws = f.L / n
    z = G + 4.6
    f.wall(f.z0, z, WHITE, STRI, [(box(i * ws + 0.35, G + 0.1, (i + 1) * ws - 0.35, G + 3.9), "v_scura" if i % 3 else "vetrina_b") for i in range(n)])
    if corso:
        f.sign("s_debito", f.x(0.86), G + 3.95, 5.4, 0.62)
    fl = 5
    h = (top - z) / fl
    f.wall(z, top, WHITE, STRI, [(rect((i + 0.5) * ws, z + j * h + 0.9, 1.75, 1.75), "f_banca" if (i * 2 + j) % 7 else "f_nastro_b") for i in range(n) for j in range(fl)])
    f.d.box(METAL, -0.1, f.L + 0.1, 0.0, DEPTH + 0.12, top, top + 0.35, (74, 78, 86), 2.0)


def striscia_testa(f):
    """Its end towards the square: a slot of terraces between two striped towers, the black saw-tooth crown."""
    G, top = 232.4, 253.9
    a, b = f.L * 0.27, f.L * 0.73
    zs = [G + 4.7 + 3.35 * k for k in range(5)]
    porta = [(box(a - 1.2, G + 0.05, b + 1.2, G + 3.7), None)]
    f.wall(f.z0, zs[0], WHITE, STRI, porta)
    f.wall(zs[0], top, WHITE, STRI, [(box(a, zs[0] + 0.02, b, zs[4] + 2.6), None)])
    m, d = f.m, f.d
    w = b - a
    d.picture(ck.ATLAS, f.L / 2, 0.0, G + 0.05, w + 2.4, 3.65, "+v", f.A, "bank_porta", off=0.05)
    for s in (-1, 1):                                        # the round steel doors
        u = f.L / 2 + s * 1.7
        d.tube(METAL, [d.F.W(u, 0.0, G - 0.2), d.F.W(u, 0.0, G + 3.4)], 1.1, (150, 158, 166), k=14)
    for k, z in enumerate(zs):
        d.picture(ck.ATLAS, f.L / 2, 0.0, z + 0.02, w, 3.3, "+v", f.A, "terrazza", off=0.05)
        d.box(STRI, a, b, 0.1, DEPTH + 0.75, z - 0.35, z + 0.1, WHITE, 2.0)
        for e in np.arange(0.2, 1.15, 0.19):
            d.box(METAL, a + 0.05, b - 0.05, DEPTH + 0.68, DEPTH + 0.72, z + e, z + e + 0.05, (178, 184, 190), 2.0)
        for u in np.linspace(a + 0.1, b - 0.1, 5):
            d.box(METAL, u - 0.03, u + 0.03, DEPTH + 0.62, DEPTH + 0.68, z + 0.1, z + 1.2, (150, 156, 162), 2.0)
    zz = zs[4] + 2.6
    d.box(METAL, a - 0.2, b + 0.2, 0.1, DEPTH + 0.5, zz, zz + 0.25, (40, 42, 46), 2.0)
    n = 11
    for i in range(n):                                       # the saw teeth
        u = a + (i + 0.5) * w / n
        t = w / n / 2
        f.relief(Polygon([(u - t, zz + 0.25), (u + t, zz + 0.25), (u, zz + 1.25)]), 0.2, DEPTH + 0.45, (30, 32, 36), METAL)
    for s, r in ((0.12, 1), (0.88, 1)):                      # windows of the towers
        for z in zs:
            f.d.box(METAL, f.x(s) - 0.9, f.x(s) + 0.9, DEPTH, DEPTH + 0.02, z + 1.1, z + 1.5, (44, 48, 56), 2.0, skip=("-v",))
    f.sign("s_debito", f.L / 2, G + 3.82, 5.0, 0.62)
    f.sign("vela", f.L / 2 - 3.1, G + 4.3, 1.0, 1.0)
    f.d.box(METAL, -0.1, f.L + 0.1, 0.0, DEPTH + 0.12, top, top + 0.35, (74, 78, 86), 2.0)


# ------------------------------------------------------------------ north side of the Corso
def orologiaio(f):
    """The corner house: courses of orange and grey round the shops, a white fascia, smooth salmon walls above."""
    C, S = (232, 184, 148), (242, 222, 198)
    G, top = 232.4, 251.2
    n = 1 if f.L < 5 else (3 if f.L < 12 else 5)
    ws = f.L / n
    f.wall(f.z0, G + 4.0, (214, 122, 70), STONE, [(rect((i + 0.5) * ws, G + 0.25, min(ws * 0.72, 2.6), 3.1), ("vetrina_b", "p_ferro", "vetrina_b")[i % 3]) for i in range(n)])
    for z in np.arange(G + 0.45, G + 3.4, 0.8):               # grey courses on the piers
        for i in range(n + 1):
            r = (ws - min(ws * 0.72, 2.6)) / 2
            a, b = max(i * ws - r, 0.0), min(i * ws + r, f.L)
            f.d.box(STONE, a, b, DEPTH, DEPTH + 0.05, z, z + 0.4, (150, 146, 142), 2.0, skip=("-v",))
    f.d.box(METAL, -0.05, f.L + 0.05, DEPTH, DEPTH + 0.5, G + 3.65, G + 4.35, (240, 238, 232), 2.0, skip=("-v",))
    if f.L > 5:
        f.sign("s_orologi", f.x(0.5), G + 3.72, min(f.L - 0.6, 7.5), 0.5, DEPTH + 0.5)
        f.awning(f.x(0.3), G + 3.55, min(f.L * 0.5, 4.2), 1.5, (150, 152, 158), 0.8)
    floors(f, G + 4.35, top, even(n), [Row(1.0, 1.25, 0.58, 0.22, frame=0.14, cell="f_serr"), Row(1.0, 1.25, 0.58, 0.22, frame=0.14, cell="f_serr"),
                                       Row(1.0, 1.25, 0.58, 0.22, frame=0.14, cell="f_media"), Row(0.9, 1.25, 0.56, 0.22, frame=0.14, cell="f_serr")], C, S)
    f.cornice(top, 0.45, 0.7, S)


def monn(f):
    """The palazzo of grey stone: bossed walls round the shops, stucco windows, stone balconies."""
    C, S, K = (222, 192, 160), (190, 184, 174), (164, 160, 154)
    G, top = 232.6, 251.2
    axes = even(6, 0.01, 0.99)
    z = street(f, 4.7, K, [(s, 1.75, 3.7, "vetrina" if i != 3 else "p_ferro") for i, s in enumerate(axes)], RUST, S, G)
    z2 = z + 4.0
    f.wall(z, z2, K, RUST, [(rect(f.x(s), z + 0.5, 1.7, 2.7), "vetrina") for s in axes])
    for s in axes:
        f.relief(fc.around(rect(f.x(s), z + 0.5, 1.7, 2.7), 0.2), DEPTH - 0.01, DEPTH + 0.12, S)
    f.cornice(z2, 0.3, 0.3, S)
    us = floors(f, z2 + 0.3, top, axes, [Row(1.05, 1.15, 0.6, 0.2, frame=0.2, hat="curve", cell="f_balcone"), Row(0.95, 1.1, 0.56, 0.22, frame=0.18, hat="flat", cell="f_media")], C, S)
    for i in (1, 4):
        stone_balcony(f, us[i], z2 + 0.95, 2.6, S, out=0.95)
    f.quoins(z2 + 0.3, top - 0.1, S, ((0.0, 1), (f.L, -1)), 0.8, 0.5, 0.08)
    f.cornice(top, 0.55, 0.95, S, dentil=0.6)
    for s in (0.12, 0.5):
        f.sign("s_mun", f.x(s), z - 0.05, 1.7, 0.75, DEPTH + 0.35)


def ocra(f):
    """The next house down the Corso: ochre plaster, red blinds, iron balconies."""
    C, S = (226, 186, 128), (222, 208, 184)
    axes = even(5, 0.01, 0.99)
    z = street(f, 4.0, (196, 186, 172), [(s, 2.0, 2.9, ("vetrina_c", "vetrina", "p_ferro", "vetrina_b", "vetrina_c")[i]) for i, s in enumerate(axes)], STONE, S, 232.8)
    for i in (0, 1, 3):
        f.awning(f.x(axes[i]), 236.3, 2.4, 1.2, (176, 52, 46), 0.75)
    floors(f, z, 251.0, axes, [Row(1.05, 1.1, 0.6, 0.18, frame=0.16, hat="flat", cell="f_balcone", iron=(1, 3), bw=2.2), Row(1.0, 1.1, 0.58, 0.18, frame=0.14, shut="g_grigia", cell="f_media", iron=(2,), bw=2.0),
                               Row(1.0, 1.1, 0.58, 0.18, frame=0.14, shut="g_grigia", cell="f_media")], C, S)
    eaves(f, 251.0, 0.8, 0.2, (112, 88, 72), (164, 132, 106))


def gialla(f):
    """The narrow yellow house with stucco frames, a café below."""
    C, S, Y = (238, 228, 186), (232, 226, 206), (222, 184, 92)
    G, top = 232.3, 247.0
    n = 3 if f.L < 10 else 5
    axes = even(n)
    z = street(f, 4.0, (208, 200, 184), [(s, 1.5, 2.8, ("vetrina_c", "p_ferro", "vetrina")[i % 3], "segment") for i, s in enumerate(axes)], RUST, S, G)
    f.awning(f.L / 2, G + 3.6, min(f.L - 0.8, 7.5), 1.6, (176, 158, 130), 0.7)
    rows = [Row(1.05, 1.0, 0.6, 0.18, frame=0.2, hat="tri", cell="f_serr"), Row(1.0, 1.0, 0.58, 0.18, frame=0.2, hat="curve", cell="f_serr"), Row(0.9, 1.0, 0.56, 0.2, frame=0.18, hat="flat", cell="f_serr")]
    us = floors(f, z, top, axes, rows, C, Y)
    for a, b in zip(us[:-1], us[1:]):
        f.relief(rect((a + b) / 2, z + 0.6, 0.35, top - z - 1.2), DEPTH - 0.01, DEPTH + 0.04, S)
    f.quoins(z, top - 0.1, Y, ((0.0, 1), (f.L, -1)), 0.55, 0.45, 0.06)
    f.cornice(top, 0.45, 0.8, S, dentil=0.55)
    if f.L < 10:
        f.sign("s_caffe", f.L / 2, G + 3.72, 3.6, 0.42)


# ------------------------------------------------------------------ the ground
VIA = ((12950.9, -17366.3), (12948.4, -17374.3))              # where the Corso begins
AREA = Polygon([(12951.0, -17366.0), (12948.4, -17374.2), (12941.0, -17377.0), (12917.0, -17359.0), (12908.0, -17378.0), (12896.0, -17370.0), (12889.0, -17383.5), (12903.0, -17398.5), (12901.5, -17399.5), (12879.0, -17386.0),
                (12871.5, -17398.0), (12858.5, -17397.0), (12871.0, -17377.0), (12881.5, -17362.0), (12852.0, -17345.5), (12847.0, -17355.5), (12840.0, -17348.0), (12820.0, -17349.0), (12819.0, -17339.0), (12845.0, -17338.0), (12856.0, -17319.5),
                (12808.0, -17281.0), (12818.0, -17274.5), (12873.0, -17322.5), (12877.0, -17320.5), (12884.5, -17308.0), (12889.5, -17310.5), (12885.0, -17318.0), (12891.0, -17321.5), (12883.0, -17332.0), (12899.0, -17342.5),
                (12916.0, -17328.0), (12934.5, -17309.0), (12947.0, -17323.0), (12941.5, -17329.0), (12946.5, -17333.5), (12934.0, -17337.0), (12926.0, -17352.0)]).buffer(0)


class Asfalto(ck.Paving):
    """The roads of the crossing."""
    POLY, REACH, MAT, TILE, TAKES = AREA, 3.0, ROSSO, 2.0, ("mp_road_asphalt",)


class Lastricato(ck.Paving):
    """The square and the forecourts."""
    POLY, REACH, MAT, TILE, AXIS, TAKES = AREA, 3.0, GRANITO, 2.0, (0.866, -0.5), ("mp_hard_asphalt", "mp_hard_sett", "mp_path_paved")


class CottoNord(ck.Paving):
    """The Corso north of the square."""
    POLY, REACH, MAT, TILE, AXIS, TAKES = AREA, 3.0, COTTO, 2.0, (0.78, -0.62), ("mp_road_sett",)


PAVINGS = (Asfalto, Lastricato, CottoNord)
NORD = [(12822.0, -17280.2), (12853.0, -17304.4), (12873.6, -17320.9)]             # the north side of the Corso, 1.5 m before the fronts


def terra(m, d, A, g):
    """The tiles before the yellow block with their dark bars, the dark border of the Corso and of the square, painted bays."""
    h = ck.Surface([p for c in PAVINGS for p in c.parts], g)
    area = shapely.transform(AREA, lambda c: c - np.array(ck.ORIGIN))
    a, b = np.array(P(12924.6, -17353.0)), np.array(P(12951.0, -17367.9))
    t = (b - a) / np.hypot(*(b - a))
    n = np.array([-t[1], t[0]])
    strip = Polygon([a - n * 3.4, b - n * 3.0, b + n * 2.0, a + n * 2.0]).intersection(area)
    ck.drape(m, strip, h, COTTO, 0.03, node=1.0, tile=2.0)
    ck.drape(m, LineString([a - n * 3.5, b - n * 3.1]).buffer(0.17, cap_style="flat"), h, STONE, 0.035, (66, 66, 68), node=1.0)
    L = float(np.hypot(*(b - a)))
    for s in np.arange(0.8, L, 2.45):
        ck.drape(d, LineString([a + t * s - n * 3.2, a + t * s + n * 0.3]).buffer(0.13, cap_style="flat"), h, STONE, 0.04, (70, 72, 76), node=1.0)
    # the Corso: the dark curb line towards the bank and the square, the bars before the shops
    e = np.array([P(12812.5, -17284.8), P(12856.6, -17320.2), P(12898.4, -17348.6)])
    ck.drape(m, LineString(e).buffer(0.45, cap_style="flat").intersection(area), h, STONE, 0.035, (70, 70, 72), node=1.0)
    banca = Polygon([*e[:2], e[1] - (6.0, 1.5), P(12855.6, -17319.7), P(12809.3, -17282.0)]).buffer(0).intersection(area)
    ck.drape(m, banca, h, GRANITO, 0.03, node=1.0, tile=2.0)                  # the pale slabs at the foot of the bank
    north = LineString([P(*q) for q in NORD])
    for s in np.arange(1.0, north.length, 2.9):
        p, q = (np.array(north.interpolate(x).coords[0]) for x in (s, s + 0.1))
        w = (q - p) / 0.1
        w = np.array([-w[1], w[0]])
        ck.drape(d, LineString([p + w * 1.4, p - w * 2.4]).buffer(0.13, cap_style="flat").intersection(area), h, STONE, 0.03, (70, 72, 76), node=1.0)
    # yellow bays before the café and by the hotel, white ones before the yellow block
    for p0, p1 in (((12913.0, -17356.6), (12918.6, -17353.6)), ((12893.5, -17370.6), (12890.2, -17376.6)), ((12890.2, -17376.6), (12886.9, -17382.4))):
        p, q = np.array(P(*p0)), np.array(P(*p1))
        w = (q - p) / np.hypot(*(q - p))
        k = np.array([-w[1], w[0]]) * -2.1
        for r, s in ((p, q), (p + k, q + k), (p, p + k), (q, q + k)):
            ck.strip(d, r, s, 0.12, h, METAL, (232, 190, 40), 0.035, 2.0)


BOX_, TROUGH = (60, 88, 48), (176, 174, 168)


def albero(m, d, u, v, z, a, rng, w=3.4, h=0.95, r=1.75, H=3.3, trough=True):
    """A great trimmed evergreen in its concrete trough."""
    if trough:
        ck.block(m, u, v, a, w, w, z - 0.1, z + h, TROUGH)
        ck.block(d, u, v, a, w - 0.3, w - 0.3, z + h, z + h + 0.03, (70, 58, 44))
    z += h if trough else 0.0
    prof = [(r * 0.55, z + 0.15), (r * 0.95, z + H * 0.16), (r, z + H * 0.38), (r * 0.97, z + H * 0.62), (r * 0.78, z + H * 0.84), (r * 0.42, z + H * 0.97), (0.0, z + H)]
    prof = [(x * rng.uniform(0.96, 1.04), y) for x, y in prof]
    bk.lathe(d, "mp_kit_leaf", u, v, prof, tuple(int(c * rng.uniform(0.92, 1.08)) for c in BOX_), 14, tile=0.9)
    for _ in range(20):                                      # twigs that break the outline
        t, y = rng.uniform(0, 2 * math.pi), rng.uniform(0.2, 0.9)
        q = r * (0.93 if y < 0.65 else 0.72)
        d.blob("mp_kit_leaf", d.F.W(u + q * math.cos(t), v + q * math.sin(t), z + H * y), (0.3, 0.3, 0.3), BOX_, rng, k=5)


def panca(d, u, v, z, a, w=2.1):
    """A bench of steel slats with its back."""
    t, n = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)])
    c = np.array([u, v])
    for i in range(6):
        ck.block(d, *(c + n * (0.08 * i - 0.2)), a, w, 0.05, z + 0.43, z + 0.47, (104, 108, 112), METAL)
    for i in range(5):
        ck.block(d, *(c - n * (0.25 + 0.03 * i)), a, w, 0.03, z + 0.52 + 0.09 * i, z + 0.57 + 0.09 * i, (104, 108, 112), METAL)
    for s in (-w / 2 + 0.15, w / 2 - 0.15):
        ck.block(d, *(c + t * s), a, 0.07, 0.5, z, z + 0.43, (74, 78, 82), METAL)
        ck.block(d, *(c + t * s - n * 0.3), a, 0.07, 0.06, z + 0.3, z + 1.0, (74, 78, 82), METAL)


def arredo(m, d, A, g):
    h = ck.Surface([p for c in PAVINGS for p in c.parts], g)
    rng = np.random.default_rng(21)
    ax = math.atan2(-0.55, 0.835)                            # along the square's north edge
    # the pedestrian square before the bank and the post
    for x, y in ((12866.5, -17332.2), (12873.2, -17336.6), (12880.0, -17341.0), (12887.2, -17345.6), (12857.4, -17337.6), (12860.6, -17346.2), (12868.2, -17350.5), (12876.0, -17354.6)):
        u, v = P(x, y)
        albero(m, d, u, v, h(u, v), ax, rng)
    for x, y, t in ((12869.9, -17334.4, 0), (12876.6, -17338.8, 0), (12883.6, -17343.3, 0), (12864.5, -17348.3, math.pi), (12872.0, -17352.5, math.pi), (12858.8, -17342.0, -1.2)):
        u, v = P(x, y)
        panca(d, u, v, h(u, v), ax + t)
    f0 = np.array(P(12870.2, -17342.8))                       # the fountain: a dark wet field with jets
    r = np.array([math.cos(ax), math.sin(ax)])
    s = np.array([-r[1], r[0]])
    ck.drape(d, Polygon([f0 - r * 4 - s * 2, f0 + r * 4 - s * 2, f0 + r * 4 + s * 2, f0 - r * 4 + s * 2]), h, STONE, 0.03, (112, 114, 116), node=1.0)
    for i in range(4):
        for j in range(2):
            p = f0 + r * (2 * i - 3) + s * (2 * j - 1)
            z = h(*p)
            hh = rng.uniform(0.4, 0.75)
            for _ in range(4):
                q = p + rng.uniform(-0.05, 0.05, 2)
                d.tube(METAL, [d.F.W(*p, z), d.F.W(*q, z + hh * rng.uniform(0.75, 1.0))], 0.022, (236, 242, 246), k=3)
            ck.drape(d, Point(p).buffer(0.32, quad_segs=2), h, METAL, 0.036, (206, 216, 222), node=1.0)
    # the low wall with railing and glass along the Corso
    for a, b in (((12861.5, -17327.1), (12868.4, -17331.8)), ((12871.6, -17333.9), (12879.6, -17339.3)), ((12881.8, -17340.8), (12891.0, -17346.9))):
        p, q = np.array(P(*a)), np.array(P(*b))
        c, ln = (p + q) / 2, float(np.hypot(*(q - p)))
        an = math.atan2(*(q - p)[::-1])
        z = h(*c)
        ck.block(m, *c, an, ln, 0.35, z - 0.1, z + 0.34, (84, 84, 86))
        w = (q - p) / ln
        for e in np.arange(0.2, ln, 1.6):
            ck.block(d, *(p + w * e), an, 0.06, 0.06, z + 0.3, z + 1.1, (150, 152, 152), METAL)
        ck.block(d, *c, an, ln, 0.07, z + 1.06, z + 1.12, (164, 166, 166), METAL)
        ck.block(d, *c, an, ln - 0.3, 0.02, z + 0.42, z + 1.0, (170, 190, 188), METAL)
    # the café's terrace between the crossing and the Palazzo Chiesa
    wall = LineString([P(12915.6, -17359.6), P(12909.2, -17363.2), P(12898.6, -17369.2)])
    for a, b in zip(list(wall.coords)[:-1], list(wall.coords)[1:]):
        p, q = np.array(a), np.array(b)
        c, ln = (p + q) / 2, float(np.hypot(*(q - p)))
        z = h(*c)
        ck.block(m, *c, math.atan2(*(q - p)[::-1]), ln, 0.4, z - 0.4, z + 0.62, (150, 146, 122))
        for e in np.arange(0.7, ln, 1.45):
            t = p + (q - p) / ln * e
            bk.lathe(m, METAL, *t, [(0.24, z + 0.6), (0.36, z + 1.05), (0.33, z + 1.06)], (150, 148, 144), 8)
            ck.bush(d, *t, z + 1.0, 0.6, (112, 150, 60) if rng.random() < 0.6 else (84, 118, 58), rng, 2)
    for x, y in ((12911.4, -17364.6), (12907.0, -17367.2), (12902.6, -17369.8)):
        u, v = P(x, y)
        albero(m, d, u, v, h(u, v), ax, rng, 1.7, 0.6, 1.35, 4.0)
    # terracotta pots with box balls, yellow-banded tubs, posts, lamps
    for x, y in ((12924.2, -17349.6), (12921.8, -17353.4), (12935.6, -17353.2), (12941.8, -17356.6), (12860.4, -17312.6), (12866.8, -17318.1), (12848.5, -17303.2)):
        u, v = P(x, y)
        z = h(u, v)
        bk.lathe(m, STONE, u, v, [(0.42, z - 0.05), (0.56, z + 0.72), (0.58, z + 0.78), (0.0, z + 0.7)], (204, 142, 116), 12)
        bk.lathe(d, "mp_kit_leaf", u, v, [(0.2, z + 0.72), (0.5, z + 1.0), (0.52, z + 1.25), (0.32, z + 1.55), (0.0, z + 1.65)], (84, 112, 62), 10, tile=0.6)
    for x, y in ((12901.0, -17345.2), (12905.6, -17338.6), (12913.4, -17333.2)):
        u, v = P(x, y)
        z = h(u, v)
        bk.lathe(m, STONE, u, v, [(0.62, z - 0.05), (0.62, z + 0.3), (0.62, z + 0.36), (0.6, z + 0.62), (0.0, z + 0.6)], (196, 194, 188), 14)
        bk.lathe(d, METAL, u, v, [(0.635, z + 0.3), (0.635, z + 0.44)], (228, 226, 40), 14)
        ck.bush(d, u, v, z + 0.55, 0.5, (92, 120, 66), rng, 3)
    for x, y in ((12893.6, -17350.2), (12896.2, -17352.8), (12889.6, -17357.4), (12886.8, -17361.8), (12884.4, -17366.4)):
        ck.post(m, x, y, lambda u, v: h(u, v), 0.95, 0.055, (150, 152, 154), None)
    lamp = [(12858.0, -17323.4), (12876.4, -17336.9), (12892.4, -17347.8), (12846.0, -17313.6), (12832.0, -17302.4), (12819.0, -17292.0), (12886.2, -17355.6)]
    for x, y in lamp:
        u, v = P(x, y)
        z = h(u, v)
        ck.block(m, u, v, ax, 0.55, 0.55, z, z + 0.32, (40, 40, 42))
        m.tube(METAL, [m.F.W(u, v, z + 0.3), m.F.W(u, v, z + 4.9)], 0.055, (140, 142, 144), k=6)
        bk.lathe(d, METAL, u, v, [(0.07, z + 4.2), (0.13, z + 4.5), (0.12, z + 4.9)], (52, 52, 54), 8)
        ck.block(d, u - 0.2, v - 0.3, ax, 0.9, 0.5, z + 4.98, z + 5.06, (206, 206, 202), METAL)
    # the red kiosk, the bronze figure, the parking meter with its sleeve, signs
    u, v = P(12894.4, -17355.4)
    z = h(u, v)
    ck.block(m, u, v, 0.86, 2.4, 2.0, z, z + 2.35, (150, 22, 34), METAL)
    c, s_ = math.cos(0.86), math.sin(0.86)
    for sg in (-1, 1):
        W = lambda a, b, zz: m.F.W(u + a * c - b * s_, v + a * s_ + b * c, zz)
        m.quad(METAL, [W(-1.4, sg * 1.3, z + 2.25), W(1.4, sg * 1.3, z + 2.25), W(1.4, 0, z + 2.95), W(-1.4, 0, z + 2.95)], (-sg * s_ * 0.5, sg * c * 0.5, 0.85), [(0, 0), (1, 0), (1, 1), (0, 1)], (206, 204, 198))
    for e in (-1.2, 1.2):
        m.tri(METAL, [W(e, -1.0, z + 2.3), W(e, 1.0, z + 2.3), W(e, 0, z + 2.93)], (math.copysign(c, e), math.copysign(s_, e) if c else 0, 0), [(0, 0), (1, 0), (0, 1)], (150, 22, 34))
    u, v = P(12883.6, -17359.4)
    z = h(u, v)
    bk.lathe(m, STONE, u, v, [(0.75, z - 0.05), (0.7, z + 0.75), (0.0, z + 0.76)], (110, 116, 112), 10)
    bk.statue(d, u, v, z + 0.74, 2.9, (92, 100, 92), arm=1)
    u, v = P(12857.0, -17321.8)
    z = h(u, v)
    m.tube(METAL, [m.F.W(u, v, z), m.F.W(u, v, z + 1.55)], 0.17, (150, 152, 156), k=10)
    ck.banded(d, u, v, z + 0.25, 0.18, 0.75, 6)
    for x, y, cell, look, w_, h_ in ((12856.0, -17320.6, "c_transito", -0.67, 0.75, 1.1), (12901.4, -17351.2, "c_senso", -0.6, 0.75, 0.75), (12914.6, -17356.2, "c_parcheggio", 0.8, 0.6, 0.9), (12891.0, -17379.4, "c_parcheggio", 0.8, 0.6, 0.9),
                                     (12938.0, -17325.9, "c_parcheggio", 2.4, 0.6, 0.9)):
        ck.road_sign(m, d, A, x, y, h, cell, look, w_, h_, 2.1)
    # big blue gateways of the slow zone at the mouths of the crossing
    for x, y, look in ((12869.4, -17389.6, -2.08), (12877.6, -17386.2, -2.08), (12921.6, -17322.2, 0.8), (12934.6, -17331.0, 0.8)):
        u, v = P(x, y)
        z = h(u, v)
        bk.lathe(m, STONE, u, v, [(0.62, z - 0.05), (0.6, z + 0.55), (0.0, z + 0.55)], (196, 194, 188), 14)
        bk.lathe(d, METAL, u, v, [(0.635, z + 0.28), (0.635, z + 0.42)], (228, 226, 40), 14)
        ck.block(m, u, v, look + math.pi / 2, 1.0, 0.12, z + 0.5, z + 2.9, (30, 92, 160), METAL)
        for o in (0.0, math.pi):
            q = look + o
            ck.sheet(d, A, u + 0.07 * math.cos(q), v + 0.07 * math.sin(q), z + 0.55, q, 0.98, 2.3, "porta_30", back=None, mat=ck.ATLAS)
    # the hanging lamps over the crossing on their cables
    for a, b, zz in (((12899.5, -17343.0), (12917.0, -17360.0), 240.5), ((12914.0, -17330.0), (12934.0, -17338.0), 240.0), ((12880.8, -17363.0), (12889.4, -17382.0), 240.2)):
        p, q = np.array(P(*a)), np.array(P(*b))
        c = (p + q) / 2
        d.tube(METAL, [d.F.W(*p, zz + 1.0), d.F.W(*c, zz), d.F.W(*q, zz + 1.0)], 0.015, (50, 50, 50), k=3)
        bk.lathe(d, METAL, *c, [(0.0, zz), (0.16, zz - 0.15), (0.3, zz - 0.75), (0.0, zz - 0.72)], (40, 42, 44), 10)
    # the parasols and signs do not hang over the lane; light tubes over the Corso
    line = LineString([P(12815.0, -17280.6), P(12866.0, -17321.4)])
    w = np.array([0.625, 0.78])
    an = math.atan2(w[1], w[0])
    for i, s in enumerate(np.arange(1.0, line.length, 2.0)):
        p = np.array(line.interpolate(s).coords[0])
        zz = 241.6 + 0.25 * math.sin(i * 0.9)
        col = ((52, 74, 186), (58, 190, 222), (44, 60, 160), (70, 150, 214))[i % 4]
        for k in ((-1.9, 1.4), (-1.3, 2.0))[i % 2]:
            ck.block(d, *(p + w * k), an, 2.5, 0.07, zz, zz + 0.07, col, METAL)
        if i % 4 == 0:
            d.tube(METAL, [d.F.W(*(p - w * 5.6), zz + 0.5), d.F.W(*p, zz + 0.08), d.F.W(*(p + w * 5.6), zz + 0.5)], 0.012, (60, 60, 62), k=3)


# ------------------------------------------------------------------ pictures
def cells(A, rng):
    A.put("f_media", fc.window(105, 170, rng, frame=(230, 228, 218)))
    A.put("f_balcone", fc.window(110, 220, rng, frame=(222, 214, 196)))
    A.put("f_serr", fc.louvre(105, 170, (216, 206, 178)))
    A.put("f_arco", fc.window(64, 210, rng, frame=(112, 108, 98), bars=2, curtain=False))
    A.put("f_verde", fc.window(64, 210, rng, frame=(236, 236, 228), bars=2, curtain=False, sky=60))
    im = A_green(fc.window(64, 210, rng, frame=(236, 236, 228), bars=2, curtain=False))
    A.put("f_verde", im)
    A.put("f_scura", _bay(130, 140, rng, (60, 64, 70), (54, 62, 74), mull=2, trans=None, sky=60))
    A.put("f_nastro", _bay(110, 140, rng, (168, 172, 176), (92, 102, 112), mull=1, trans=None))
    A.put("f_nastro_b", fc.louvre(110, 140, (166, 170, 176)))
    A.put("f_albergo", _bay(150, 150, rng, (232, 232, 228), (132, 146, 158), mull=2, trans=None, sky=80))
    A.put("f_albergo_b", _bay(150, 150, rng, (232, 232, 228), (62, 70, 80), mull=2, trans=None, sky=50))
    A.put("f_banca", _bay(130, 130, rng, (46, 50, 58), (34, 40, 50), mull=1, trans=None, sky=56))
    A.put("v_ottico", _bay(230, 240, rng, (40, 42, 44), (54, 60, 66), kit.shop_inside, 2, 0.16))
    A.put("v_scura", _bay(230, 240, rng, (34, 36, 40), (38, 42, 48), kit.office_inside, 2, 0.2))
    A.put("v_locale", _bay(230, 200, rng, (58, 72, 68), (92, 66, 42), kit.shop_inside, 3, None))
    A.put("v_banca", _bay(180, 230, rng, (98, 96, 90), (58, 92, 86), None, 1, 0.2, 60))
    A.put("v_agenzia", _bay(230, 210, rng, (206, 208, 206), (68, 96, 100), kit.shop_inside, 2, None))
    A.put("vetrina", boutique(230, 270, rng, (96, 90, 82)))
    A.put("vetrina_b", boutique(230, 270, rng, (32, 32, 34)))
    A.put("vetrina_c", fc.shop(230, 270, rng))
    A.put("p_ferro", fc.panel_door(130, 260, (84, 78, 72)))
    A.put("p_legno", fc.panel_door(120, 230, (112, 72, 46)))
    A.put("p_grande", fc.panel_door(170, 300, (70, 92, 82)))
    A.put("ferro", fc.ironwork())
    A.put("terrazza", loggia(300, 150, rng, (86, 92, 100), (44, 52, 62)))
    A.put("g_grigia", fc.louvre(64, 170, (150, 156, 164)))
    im = _bay(190, 240, rng, (150, 34, 40), (70, 80, 76), kit.shop_inside, 1, 0.3)
    ImageDraw.Draw(im).rectangle([6, 6, 184, 74], fill=(150, 26, 38, 255))
    A.put("tenda_rossa", im)
    im = Image.new("RGBA", (180, 250), (176, 212, 214, 255))      # the cash machine in its glass wall
    d = ImageDraw.Draw(im)
    d.rectangle([56, 120, 124, 196], fill=(146, 142, 138, 255))
    d.rectangle([66, 128, 114, 158], fill=(52, 70, 110, 255))
    d.rectangle([70, 164, 110, 182], fill=(92, 92, 94, 255))
    kit.ctext(d, (0, 40, 180, 72), "BIPS Bancomatto", kit.font(kit.INTER_B, 17), (60, 72, 78, 255))
    A.put("bancomat", im)
    im = Image.new("RGBA", (200, 260), (62, 58, 52, 255))         # the carriage passage
    d = ImageDraw.Draw(im)
    for i in range(12):
        k = i / 12
        d.rectangle([k * 60, k * 60, 200 - k * 60, 260 - k * 10], fill=tuple(int(c * (0.8 - 0.35 * k)) for c in (196, 178, 158)) + (255,))
    d.rectangle([76, 96, 124, 246], fill=(58, 54, 52, 255))
    A.put("androne", im)
    im = Image.new("RGBA", (60, 210), (70, 74, 78, 255))
    d = ImageDraw.Draw(im)
    for y in (0, 70, 140):
        d.rectangle([5, y + 6, 55, y + 64], fill=(116, 132, 148, 255))
    A.put("feritoia", im)
    im = Image.new("RGBA", (120, 120), (238, 234, 222, 255))
    d = ImageDraw.Draw(im)
    for i in range(12):
        t = math.pi * i / 6
        d.line([(60 + 40 * math.sin(t), 60 - 40 * math.cos(t)), (60 + 50 * math.sin(t), 60 - 50 * math.cos(t))], fill=(30, 30, 30, 255), width=6)
    d.line([(60, 60), (60, 18)], fill=(24, 24, 24, 255), width=5)
    d.line([(60, 60), (34, 74)], fill=(24, 24, 24, 255), width=7)
    A.put("orologio_q", im)
    im = Image.new("RGBA", (220, 170), (96, 92, 84, 255))         # glass bricks
    d = ImageDraw.Draw(im)
    for y in range(0, 170, 17):
        for x in range(0, 220, 17):
            c = int(rng.uniform(70, 130))
            d.rectangle([x + 2, y + 2, x + 15, y + 15], fill=(c - 10, c, c + 14, 255))
            d.ellipse([x + 5, y + 5, x + 12, y + 12], fill=(c + 20, c + 32, c + 44, 255))
    A.put("vetrocemento", im)
    im = Image.new("RGBA", (330, 160), (54, 58, 64, 255))         # the dark hall of the striped bank
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 330, 26], fill=(38, 40, 44, 255))
    for x in (14, 150, 286):
        d.rectangle([x, 34, x + 30, 158], fill=(98, 112, 122, 255))
    A.put("bank_porta", im)
    im = Image.new("RGBA", (150, 350), (30, 92, 160, 255))        # the panel at the entrance of the zone
    d = ImageDraw.Draw(im)
    kit.ctext(d, (0, 16, 150, 66), "ZONA", kit.font(kit.INTER_B, 36), (250, 250, 250, 255))
    for i in range(3):
        d.line([(28 + 34 * i, 96), (50 + 34 * i, 122), (28 + 34 * i, 148)], fill=(250, 250, 250, 255), width=10)
    d.ellipse([27, 182, 123, 278], fill=ck.RED + (255,))
    d.ellipse([41, 196, 109, 264], fill=(250, 250, 250, 255))
    kit.ctext(d, (27, 206, 123, 254), "20", kit.font(kit.INTER_B, 42), (24, 24, 24, 255))
    A.put("porta_30", im)
    im = Image.new("RGBA", (120, 170), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 120, 170], fill=(246, 246, 244, 255))
    d.ellipse([14, 8, 106, 100], fill=ck.RED + (255,))
    d.ellipse([30, 24, 90, 84], fill=(250, 250, 250, 255))
    for y in (114, 130, 146):
        d.rectangle([18, y, 102, y + 6], fill=(60, 60, 62, 255))
    A.put("c_transito", im)
    im = Image.new("RGBA", (120, 120), (24, 84, 170, 255))
    d = ImageDraw.Draw(im)
    d.polygon([(60, 14), (92, 52), (70, 52), (70, 106), (50, 106), (50, 52), (28, 52)], fill=(250, 250, 250, 255))
    A.put("c_senso", im)
    im = Image.new("RGBA", (120, 180), (24, 84, 170, 255))
    d = ImageDraw.Draw(im)
    kit.ctext(d, (0, 4, 120, 108), "P", kit.font(kit.INTER_B, 92), (250, 250, 250, 255))
    d.rectangle([4, 116, 116, 176], fill=(246, 246, 244, 255))
    kit.ctext(d, (4, 120, 116, 172), "max. 15 min", kit.font(kit.INTER_B, 17), (24, 24, 24, 255))
    A.put("c_parcheggio", im)
    im = Image.new("RGBA", (120, 120), (0, 0, 0, 0))
    ImageDraw.Draw(im).polygon([(10, 110), (30, 24), (108, 104)], fill=(90, 170, 214, 255))
    A.put("vela", im)
    im = Image.new("RGBA", (72, 620), (238, 238, 234, 255))
    d = ImageDraw.Draw(im)
    for i, c in enumerate("STIVALE"):
        d.rectangle([4, 6 + i * 88, 68, 84 + i * 88], fill=(44, 48, 54, 255))
        kit.ctext(d, (4, 6 + i * 88, 68, 84 + i * 88), c, kit.font(kit.INTER_B, 52), (244, 244, 240, 255))
    A.put("s_albergo", im)
    ck.flags(A)


def A_green(im):
    """The same window with the teal blinds of the bank behind its glass."""
    a = np.asarray(im.convert("RGB"), np.float32)
    lum = a.mean(-1, keepdims=True)
    k = (a.min(-1, keepdims=True) < 190).astype(np.float32)
    out = a * (1 - k) + k * (np.array([52, 122, 112.0]) * 0.75 + lum * 0.25)
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)).convert("RGBA")


def words(A, rng):
    text(A, "s_moeven", "PINGUINPICK", 460, 62, (168, 30, 42), 52, sp=2)
    text(A, "s_touring", "Albergo Turing", 420, 60, (120, 96, 74), 46, sp=3)
    text(A, "s_telefoni", "svizzcomma  World", 420, 62, (30, 70, 160), 40, bg=(244, 244, 242, 255))
    text(A, "s_bips", "BIPS (SVIZZERA)", 330, 52, (64, 74, 78), 38)
    text(A, "s_posta", "LA PASTA", 420, 62, (36, 36, 38), 50, sp=3, bg=(250, 204, 20, 255))
    text(A, "s_viaggi", "Viaggi, Vacanze, Ritardi", 560, 60, (244, 246, 244), 44, bg=(44, 150, 150, 255))
    text(A, "s_debito", "DEBITO SVIZZERO", 520, 62, (36, 74, 120), 52, font=kit.SERIF, sp=2)
    text(A, "s_orologi", "Orologeria TICTOC  -  ROLLEZ  -  BLANCPANE", 760, 52, (96, 88, 76), 30, font=kit.SERIF, sp=3)
    text(A, "s_mun", "MUNN", 190, 84, (30, 30, 32), 54, font=kit.SERIF, sp=2, bg=(244, 244, 240, 255))
    text(A, "s_caffe", "Bar Indipendente", 400, 52, (246, 240, 226), 38, font=kit.SERIF, bg=(110, 62, 40, 255))


def textures():
    rng = np.random.default_rng(1874)
    return ck.files(rng, "cotto", "granito", "rosso", "travertino", "strisce"), atlas(rng, cells, words)


# ------------------------------------------------------------------ the list
CURVA = [(12938.6, -17372.05), (12940.35, -17373.35), (12941.25, -17375.2), (12941.2, -17377.4)]
CHIESA = [*wrap("Chiesa", [(12919.06, -17398.01), (12889.37, -17382.76), (12896.07, -17370.78), (12907.76, -17377.49)], Z0, 249.9, [ala_piazza] * 3, balconies=True),
          fc.building("ChiesaOvest", (12908.0, -17377.05), (12917.71, -17359.96), Z0, 247.6, chiesa_ovest, balconies=True),
          fc.building("ChiesaNord", (12917.45, -17359.8), CURVA[0], Z0, 247.6, chiesa_nord, balconies=True),
          *[fc.building(f"ChiesaCurva{i}", a, b, Z0, 247.6, chiesa_curva) for i, (a, b) in enumerate(zip(CURVA[:-1], CURVA[1:]))],
          fc.building("ChiesaEst", CURVA[-1], (12926.52, -17406.97), Z0, 250.6, chiesa_est, balconies=True),
          ck.cleared("Torre", Polygon(TORRE).buffer(0.9, join_style="mitre"), 247.75, 262.0, torre),
          ck.loose("PensilinaLocale", pensilina_locale)]
BANCA = [fc.building("BpsAla", (12915.12, -17328.58), (12907.6, -17335.0), Z0, 244.0, bps_ala, balconies=True),
         *wrap("Bps", [(12907.75, -17334.88), (12899.06, -17341.96), (12883.14, -17331.64), (12889.89, -17321.94)], Z0, 247.1, [bps] * 3, balconies=True)]
BOSSI = [fc.building("RosaBossi", (12949.03, -17293.86), (12915.4, -17328.3), Z0, 249.7, rosa_bossi, balconies=True),
         *wrap("RossoBossi", [(12946.33, -17333.07), (12941.97, -17329.02), (12970.8, -17297.99)], Z0, 254.5, [rosso_bossi] * 2, balconies=True)]
OVEST = [*wrap("Posta", [(12843.38, -17361.5), (12852.12, -17346.12), (12881.04, -17362.3), (12872.31, -17378.67)], Z0, 253.7, [posta] * 3, balconies=True),
         fc.building("Vetrocemento", (12868.95, -17387.26), (12856.91, -17408.77), Z0, 236.7, vetrocemento),
         *wrap("Albergo", [(12866.03, -17408.43), (12879.62, -17384.45), (12902.07, -17397.4)], Z0, 252.3, [albergo] * 2, balconies=True),
         ck.loose("AlbergoPortico", albergo_portico),
         fc.building("StrisciaCorso", (12809.4, -17282.0), (12855.51, -17319.62), Z0, 254.3, striscia, balconies=True),
         fc.building("StrisciaTesta", (12855.51, -17319.62), (12844.67, -17338.94), Z0, 254.3, striscia_testa, balconies=True),
         fc.building("StrisciaSud", (12844.68, -17338.94), (12781.0, -17341.05), Z0, 254.3, striscia, balconies=True)]
CASE = [*wrap("Orologiaio", [(12881.04, -17312.97), (12876.26, -17320.75), (12873.18, -17321.32), (12866.1, -17315.8)], Z0, 251.7, [orologiaio] * 3),
        fc.building("Monn", (12866.1, -17315.8), (12848.2, -17301.8), Z0, 251.7, monn, balconies=True),
        fc.building("Ocra", (12848.2, -17301.8), (12832.69, -17289.64), Z0, 251.7, ocra, balconies=True),
        *wrap("GiallaBar", [(12894.61, -17315.48), (12890.73, -17321.15), (12885.17, -17317.74), (12892.73, -17305.46)], Z0, 247.6, [gialla] * 3)]
TAVOLI = [cafe("TavoliChiesa", (12913.4, -17366.4), (12902.0, -17372.6), 2, 5, (120, 84, 56), [(150, 110, 74)], [(4.2, 1.9, 3.6, (226, 220, 206)), (9.6, 1.9, 3.6, (226, 220, 206))]),
          cafe("TavoliBar", (12886.2, -17322.6), (12881.4, -17327.6), 2, 3, (60, 60, 62), [(196, 190, 178)], [])]
FACADES = [b for b in CHIESA + BANCA + BOSSI + OVEST + CASE if hasattr(b, "push_back")]
BUILDINGS = [*CHIESA, *BANCA, *BOSSI, *OVEST, *CASE, *PAVINGS, ck.loose("Terra", terra), ck.loose("Arredo", arredo), *TAVOLI]


def piazza_step(root, report=None):
    if not bk.has(root, GROUP):
        for c in PAVINGS:
            c.take(root)
        kerbs = AREA.difference(ck.paved_area(root, AREA, ("mp_sidewalk",)).buffer(0.8))
        bk.take_ground(root, kerbs, ("mp_sidewalk_kerb", "mp_island_kerb"))         # the square is one flat floor
        Lastricato.fill(root, others=(Asfalto, CottoNord))
        ck.cut_walls(root, AREA.buffer(0.5))
        bk.clear_plants(root, [AREA])
    return kit.run_step(GROUP, BUILDINGS, textures, root, report, origin_z=232.0, near=60.0, mats=ck.materials("cotto", "granito", "rosso", "travertino", "strisce"))
