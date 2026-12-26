"""The north of the centre of Chiasso by hand from free photos (2026-12-26): the church of San Vitale with its neo-baroque front
(columns under a great arched hood, statues, the green dome), the pink town hall and Piazza Bernasconi with its pink fields between bands
of green granite, the plane trees, the lamps of five globes and the monument to Colonel Bernasconi, the houses round the square, and
the Corso from there to the bank: the yellow house with green frames, the red one with its passage, the purple one, the white
and cream ones, the striped pink ground floor, the pink palazzo with half columns, the dark steel offices.

Photos (draft release foto-chiasso, never in git; docs/chiasso_foto.md): Mapillary 2018, Wikimedia Commons 143969317, 128579716, 20627654,
60561032, 107033844, 181669659, 181669665, 181669666, 181669668. Everything is drawn here, no photo is a texture. Company
names are parodies.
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
from case_kit import Frame, PLASTER, tint
from chiasso_corso import GRANITO, _bay
from chiasso_kit import COTTO, P
from facciate import DEPTH, IRON, RUST, STONE, arch, rect, segment_arch
from lugano_riva import METAL, Row, atlas, boutique, eaves, even, floors, stone_balcony, street, text, wrap

GROUP = "chiasso_nord"
WHITE = (255, 255, 255)
PIETRA, SCURA = (234, 226, 210), (70, 76, 72)            # the stone of the church, its dark capitals

# ------------------------------------------------------------------ San Vitale
A0, B0 = (12600.53, -17158.58), (12618.05, -17169.41)
SOGLIA = 238.95                                          # top of the steps


class Vitale(bk.Reskin):
    """The church behind the front: the survey's walls again in its own grey stone."""
    poly = Polygon([(12600.2, -17157.4), (12619.2, -17169.0), (12605.6, -17191.5), (12609.2, -17194.0), (12597.0, -17213.6), (12568.0, -17202.0), (12566.5, -17197.0), (12571.5, -17190.0), (12582.0, -17177.6), (12586.2, -17180.0)])
    F = Frame(A0, B0)
    COL = (226, 218, 203)


def vitale(f):
    """The front: Corinthian pilasters and two free columns below, the great arched hood, the narrower upper storey between
    its sloping shoulders, the pediment, bronze saints on the corners."""
    S, B, c, L = PIETRA, SOGLIA, f.L / 2, f.L
    E, U, T = 248.4, 249.3, 255.6                         # entablature, foot of the upper storey, its cornice
    w = 5.75
    k = np.linspace(0, 1, 6)
    left = [(0.55 + (c - w - 0.55) * t, U + 0.75 + 2.3 * t * t) for t in k]
    shape = Polygon([(-0.1, f.z0), (L + 0.1, f.z0), (L + 0.1, U), *[(L - u, z) for u, z in left], (c + w, T + 0.5), (c, T + 3.0), (c - w, T + 0.5), *left[::-1], (-0.1, U)])
    door = rect(c, B, 2.4, 4.6)
    sides = [rect(f.x(s), B, 1.45, 2.95) for s in (0.135, 0.865)]
    win = segment_arch(c, U + 0.9, 1.7, 3.0, 0.7)
    bk.outline_wall(f, shape.buffer(0), [(door, "portale"), *[(h, "portina") for h in sides], (win, "vetrata")], S, STONE, back=-0.4, top=246.0)
    for z in np.arange(B + 0.9, E - 1.6, 0.92):            # the joints of the courses
        f.d.box(METAL, 0.0, L, DEPTH, DEPTH + 0.004, z, z + 0.03, (150, 144, 134), 2.0, skip=("-v", "-u", "+u")) if not (B < z < B + 5.6) else None
    for s in (0.035, 0.235, 0.765, 0.965):
        f.pilaster(f.x(s), B, E - 0.1, 0.95, S, 0.24, (224, 216, 200))
    f.band(E - 0.1, 0.35, 0.2, S)
    f.cornice(E + 0.45, 0.5, 0.75, S, dentil=0.55)
    f.surround(door, S, 0.34, 0.16, sill=0)
    f.relief(Polygon([(c - 2.0, B + 5.3), (c + 2.0, B + 5.3), (c, B + 6.3)]), DEPTH, DEPTH + 0.5, S)
    f.d.box(STONE, c - 2.1, c + 2.1, DEPTH, DEPTH + 0.55, B + 5.08, B + 5.32, S, 2.0, skip=("-v",))
    for h in sides:
        f.surround(h, S, 0.24, 0.12, sill=0, hat="curve")
    f.sign("s_vitale", c, B + 7.0, 4.6, 0.95, DEPTH + 0.02)
    # the hood on its two columns
    W, v1 = f.d.F.W, DEPTH + 1.55
    for s in (-1, 1):
        u = c + s * 2.95
        f.m.box(STONE, u - 0.62, u + 0.62, DEPTH, v1 + 0.62, B - 0.02, B + 0.35, (150, 150, 146), 2.0)
        bk.lathe(f.m, STONE, u, v1, [(0.58, B + 0.35), (0.62, B + 0.5), (0.47, B + 0.68), (0.45, B + 3.0), (0.4, B + 7.0)], (176, 178, 180), 14)
        bk.lathe(f.d, STONE, u, v1, [(0.4, B + 7.0), (0.5, B + 7.3), (0.46, B + 7.45), (0.68, B + 7.95), (0.7, B + 8.05)], SCURA, 12)
        f.d.box(STONE, u - 0.6, u + 0.6, DEPTH, v1 + 0.6, B + 8.05, E + 0.45, S, 2.0)
        f.d.box(STONE, u - 0.85, u + 0.85, DEPTH, v1 + 0.95, E + 0.45, E + 0.95, S, 2.0)
        f.relief(rect(c + s * 2.95, B, 1.0, E - B - 0.1), DEPTH - 0.01, DEPTH + 0.1, S)
    t = np.linspace(-1, 1, 13)
    out, inn = [(c + 4.1 * x, E + 0.95 + 1.75 * (1 - x * x)) for x in t], [(c + 3.6 * x, E + 0.55 + 1.65 * (1 - x * x)) for x in t]
    f.relief(Polygon([*out, *inn[::-1]]).buffer(0), 0.0, v1 + 1.05, S)
    f.relief(Polygon([*[(u, z + 0.1) for u, z in out], *out[::-1]]).buffer(0), 0.0, v1 + 1.15, (112, 92, 82), METAL)
    # the upper storey
    for s in (-1, 1):
        for e in (w - 0.6, w - 2.05):
            f.pilaster(c + s * e, U + 0.7, T - 0.55, 0.72, S, 0.18, (224, 216, 200))
        u = c + s * (L / 2 - 0.75)                       # the outer saints on their pedestals
        f.m.box(STONE, u - 0.65, u + 0.65, -0.3, DEPTH + 0.35, U, U + 1.25, S, 2.0)
        f.d.box(STONE, u - 0.78, u + 0.78, -0.4, DEPTH + 0.48, U + 1.2, U + 1.36, S, 2.0)
        bk.statue(f.d, u, 0.05, U + 1.35, 2.9, (62, 70, 64), arm=1 if s > 0 else 0)
        u = c + s * (w - 0.35)                           # the urns
        bk.lathe(f.d, STONE, u, 0.1, [(0.42, T + 0.75), (0.42, T + 1.25), (0.2, T + 1.4), (0.52, T + 1.8), (0.4, T + 2.1), (0.12, T + 2.2), (0.26, T + 2.5), (0.0, T + 2.8)], (176, 168, 152), 10)
    f.surround(win, S, 0.24, 0.12, sill=0.16, hat="curve")
    f.d.box(STONE, c - 1.5, c + 1.5, DEPTH, DEPTH + 0.4, U + 4.45, U + 4.65, S, 2.0, skip=("-v",))
    f.sign("s_dom", c, T - 0.42, 2.2, 0.3, DEPTH + 0.01)
    f.band(T - 0.5, 0.12, 0.12, S, c - w, c + w)
    f.cornice(T, 0.55, 0.8, S, c - w - 0.5, c + w + 0.5, dentil=0.5)
    for s in (-1, 1):                                    # the slanting cornices
        a, b = np.array([c + s * (w + 0.85), T + 0.5]), np.array([c, T + 3.45])
        e = (b - a) / np.hypot(*(b - a))
        q = np.array([-e[1], e[0]])
        q = q if q[1] < 0 else -q
        f.relief(Polygon([a, b, b + q * 0.42, a + q * 0.42]).buffer(0), -0.2, DEPTH + 0.75, S)
    f.relief(Point(c, T + 1.5).buffer(0.62), DEPTH, DEPTH + 0.22, (224, 216, 200))
    f.m.box(STONE, c - 0.8, c + 0.8, -0.5, 0.7, T + 3.2, T + 4.1, (150, 148, 140), 2.0)
    bk.statue(f.d, c, 0.1, T + 4.05, 3.4, (62, 70, 64), arm=1)
    f.d.box(METAL, c - 0.75, c - 0.63, 0.1, 0.22, T + 6.2, T + 8.6, (62, 70, 64))
    f.d.box(METAL, c - 1.2, c - 0.18, 0.1, 0.22, T + 7.75, T + 7.88, (62, 70, 64))


def scale(m, d, A, g):
    """The four broad steps before the front, returning at both ends."""
    a, b = np.array(P(*A0)), np.array(P(*B0))
    t = (b - a) / np.hypot(*(b - a))
    n = np.array([-t[1], t[0]])

    def plan(i):
        e = 0.42 * i
        return shapely.geometry.polygon.orient(Polygon([a - t * (0.6 + e), b + t * (0.6 + e), b + t * (0.6 + e) + n * (3.3 + e), a - t * (0.6 + e) + n * (3.3 + e)]))
    bk.steps(m, STONE, plan, 5, SOGLIA, 0.155, (196, 192, 180))


def fianco(f):
    """An aisle's flank: pilaster strips, arched windows, the cornice under the tiles."""
    n = 5
    G, top = 238.1, 245.3
    for i in range(n + 1):
        u = min(max(i * f.L / n, 0.4), f.L - 0.4)
        f.d.box(STONE, u - 0.38, u + 0.38, 0.0, 0.22, G - 0.6, top, PIETRA, 2.0, skip=("-v",))
    for i in range(n):
        u = (i + 0.5) * f.L / n
        h = arch(u, G + 3.1, 1.1, 2.7)
        for q in [h.bounds]:
            f.d.picture(ck.ATLAS, u, 0.0, q[1], q[2] - q[0], q[3] - q[1], "+v", f.A, "vetrata", off=0.03)
        f.relief(fc.around(h, 0.2, True), 0.0, 0.12, PIETRA)
        f.d.box(STONE, u - 0.85, u + 0.85, 0.0, 0.2, G + 2.94, G + 3.1, PIETRA, 2.0, skip=("-v",))
    f.d.box(STONE, 0.0, f.L, 0.0, 0.1, G - 0.6, G + 0.8, (178, 172, 160), 2.0, skip=("-v",))
    f.d.box(STONE, -0.1, f.L + 0.1, 0.0, 0.3, top, top + 0.3, PIETRA, 2.0, skip=("-v",))


def dipinto(name, a, b, z0, z1, draw):
    """A facade that only adds to a wall and cuts nothing."""
    a, b = np.asarray(a, float), np.asarray(b, float)

    class Sopra(ck.Extra):
        F = Frame(tuple(a), tuple(b))

        def build(self, A, g):
            draw(fc.Front(self.m, self.d, A, float(np.hypot(*(b - a))), z0, z1))
    Sopra.__name__ = name
    return Sopra


CUPOLA, CAMPANILE = (12592.13, -17191.62), (12572.75, -17196.3)
RAME = (122, 172, 148)


def cupola(m, d, A, g):
    """The green copper dome over the survey's own, its ribs and lantern, windows in the drum; the belfry's arches."""
    u, v = P(*CUPOLA)
    prof = [(5.75 * math.cos(t), 263.0 + 6.9 * math.sin(t)) for t in np.linspace(0, math.pi / 2 * 0.86, 9)]
    bk.lathe(m, METAL, u, v, prof, RAME, 28)
    bk.lathe(d, STONE, u, v, [(5.6, 262.2), (6.15, 262.5), (6.2, 262.95), (5.75, 263.05)], PIETRA, 28)
    for i in range(14):
        t = 2 * math.pi * i / 14
        q = [d.F.W(u + r * 1.01 * math.cos(t), v + r * 1.01 * math.sin(t), z + 0.03) for r, z in prof]
        d.tube(METAL, q, 0.07, tuple(int(c * 0.86) for c in RAME), k=4)
    z = 269.6
    bk.lathe(d, STONE, u, v, [(1.45, z - 0.3), (1.5, z + 0.1), (1.1, z + 0.2), (1.05, z + 2.0), (1.4, z + 2.15), (1.35, z + 2.3)], PIETRA, 16)
    bk.lathe(d, METAL, u, v, [(1.35, z + 2.3), (1.1, z + 2.9), (0.5, z + 3.35), (0.12, z + 3.5), (0.12, z + 4.0), (0.0, z + 4.1)], RAME, 16)
    d.tube(METAL, [d.F.W(u, v, z + 4.0), d.F.W(u, v, z + 5.6)], 0.05, IRON, k=4)
    d.tube(METAL, [d.F.W(u - 0.4, v, z + 5.0), d.F.W(u + 0.4, v, z + 5.0)], 0.05, IRON, k=4)
    for i in range(8):
        t = 2 * math.pi * i / 8 + 0.02
        for e in (-0.2, 0.2):
            p = np.array([u + 5.42 * math.cos(t + e), v + 5.42 * math.sin(t + e)])
            ck.block(d, *p, t + e + math.pi / 2, 0.36, 0.2, 257.2, 262.2, PIETRA)
        ck.sheet(d, A, u + 5.46 * math.cos(t), v + 5.46 * math.sin(t), 258.4, t, 1.15, 2.3, "finestra", back=None, mat=ck.ATLAS)
    c = np.array(P(*CAMPANILE))
    base = math.atan2(B0[1] - A0[1], B0[0] - A0[0])
    for i in range(4):
        t = base + i * math.pi / 2
        n = np.array([math.cos(t), math.sin(t)])
        ck.sheet(d, A, *(c + n * 2.95), 272.4, t, 1.9, 4.0, "cella", back=None, mat=ck.ATLAS)
        w = np.array([-n[1], n[0]])
        for s in (-1, 1):
            ck.block(d, *(c + n * 2.95 + w * s * 1.35), t + math.pi / 2, 0.45, 0.35, 271.4, 277.0, PIETRA)
    sq = lambda r: Polygon([c + r * math.sqrt(2) * np.array([math.cos(base + math.pi / 4 + i * math.pi / 2), math.sin(base + math.pi / 4 + i * math.pi / 2)]) for i in range(4)])
    for z, r, h in ((270.9, 3.05, 0.35), (277.0, 3.2, 0.4), (277.4, 3.4, 0.25)):
        ck.slab(d, sq(r), z, z + h, PIETRA, STONE)
    bk.lathe(d, METAL, *c, [(2.75, 278.3), (2.75, 279.0), (2.35, 280.6), (1.3, 281.9), (0.35, 282.4), (0.0, 282.5)], (84, 96, 100), 16)


# ------------------------------------------------------------------ the town hall and the houses round the square
def municipio(f):
    """Pink over a grey-banded ground floor, white corner strips, light blue shutters, flower boxes; the portal and the balcony."""
    C, S, W_ = (232, 170, 160), (216, 220, 206), (206, 214, 220)
    G, top = 237.2, 251.75
    front = f.d.F.T[0] > 0 and f.d.F.T[1] < 0
    n = 7 if f.L > 22 else 5
    axes = even(n, 0.025, 0.975)
    z1 = G + 5.0
    k = n // 2
    low = [(rect(f.x(s), G + 1.6, 1.15, 2.2), "f_grata") for i, s in enumerate(axes) if not (front and i == k)]
    f.wall(f.z0, G + 0.95, (170, 174, 178), STONE)
    door = rect(f.x(axes[k]), G + 0.45, 1.9, 3.3)
    f.wall(G + 0.95, z1, C, PLASTER, low + ([(door.intersection(box(0, G + 0.95, f.L, 300)), "p_legno")] if front else []))
    for z in np.arange(G + 1.45, z1 - 0.3, 0.62):          # grey bands round the windows of the ground floor
        for i, s in enumerate(axes):
            for e in (-0.95, 0.95):
                f.d.box(STONE, f.x(s) + e - 0.2, f.x(s) + e + 0.2, DEPTH, DEPTH + 0.05, z, z + 0.3, W_, 2.0, skip=("-v",))
    for h, _ in low:
        f.surround(h, W_, 0.14, 0.07, sill=0.14, hat="flat")
        f.shutters(h, "g_azzurra", 0.55)
    f.cornice(z1, 0.35, 0.28, S)
    if front:
        f.surround(door, W_, 0.3, 0.14, sill=0)
        for i in range(3):
            f.m.box(STONE, f.x(axes[k]) - 1.7 - 0.3 * i, f.x(axes[k]) + 1.7 + 0.3 * i, DEPTH, DEPTH + 1.3 - 0.35 * (2 - i) + 0.2, G - 0.6, G + 0.45 - 0.15 * i, (184, 184, 180), 2.0, skip=("-v",))
    us = floors(f, z1 + 0.35, top, axes, [Row(1.0, 1.12, 0.52, 0.22, frame=0.16, hat="flat", cell="f_media", shut="g_azzurra"), Row(1.0, 1.12, 0.5, 0.2, frame=0.16, cell="f_media", shut="g_azzurra")], C, S)
    H = (top - z1 - 0.35) / 2
    for i, u in enumerate(us):
        for j in range(2):
            if not (front and i == k and j == 0):
                f.flowers(u, z1 + 0.35 + j * H + (0.22 if not j else 0.2) * H + 0.02, 1.2, DEPTH + 0.24, 0.36)
    strips = [0.022, 0.978] + ([(axes[k - 1] + axes[k]) / 2 + 0.012, (axes[k] + axes[k + 1]) / 2 - 0.012] if front else [])
    for s in strips:
        f.d.box(PLASTER, f.x(s) - 0.34, f.x(s) + 0.34, DEPTH, DEPTH + 0.09, z1 + 0.35, top, S, 2.0, skip=("-v",))
    eaves(f, top, 0.95, 0.2, (96, 82, 74), (214, 210, 200))
    if front:
        stone_balcony(f, us[k], z1 + 0.95, 3.6, (178, 178, 172), out=1.1)
        f.sign("s_stemma", us[k], z1 + 1.0, 0.8, 0.9, DEPTH + 1.12, ck.CUT)
        for e, c in ((-1.5, "b_ch"), (0.0, "b_citta"), (1.5, "b_ti")):
            u, x, W = us[k] + e, f.A.cells[c], f.d.F.W
            f.d.tube(METAL, [W(u, DEPTH + 1.05, z1 + 1.6), W(u, DEPTH + 2.3, z1 + 3.9)], 0.03, (210, 206, 196), k=5)
            q = [W(u, DEPTH + 1.4, z1 + 1.0), W(u, DEPTH + 2.25, z1 + 1.5), W(u, DEPTH + 2.2, z1 + 3.7), W(u, DEPTH + 1.4, z1 + 2.2)]
            f.d.quad(ck.CLOTH, q, (*f.d.F.T, 0), [(x[0], x[1]), (x[2], x[1]), (x[2], x[3]), (x[0], x[3])], WHITE)


def casa(G, h, top, col, trim, n, rows, low, shop=("vetrina", "vetrina_b", "p_ferro"), width=1.9, high=2.7, lowmat=STONE, fascia=None, sign=None, tents=None, roof="eaves", ends=(0.01, 0.99)):
    """A house of the Corso: n axes, its ground floor in `low` up to h over the street G, rows of windows, eaves or cornice."""
    def draw(f):
        k = n if n else max(1, int(round(f.L / 3.2)))
        axes = even(k, *ends)
        w = min(width, f.L / k * 0.78)
        z = street(f, h, low, [(s, w, high, shop[i % len(shop)]) for i, s in enumerate(axes)], lowmat, trim, G)
        if fascia:
            f.d.box(METAL, 0.1, f.L - 0.1, DEPTH, DEPTH + 0.14, G + h - 0.72, G + h - 0.08, fascia, 2.0, skip=("-v",))
        for i, s in enumerate(axes):
            if tents and i in tents[1]:
                f.awning(f.x(s), G + high + 0.25, w + 0.5, 1.2, tents[0], 0.75)
        floors(f, z, top, axes, rows, col, trim)
        if roof == "eaves":
            eaves(f, top, 0.8, 0.2, (112, 88, 72), (176, 150, 124))
        else:
            f.cornice(top, 0.45, 0.7, trim, dentil=0.6)
        if sign:
            f.sign(sign[0], f.x(sign[1]), G + h - 0.66, min(sign[2], f.L - 0.4), 0.5, DEPTH + 0.16)
    return draw


R2 = lambda shut, **k: [Row(1.0, 1.05, 0.54, 0.24, frame=0.1, shut=shut, cell="f_media", **k), Row(0.95, 1.05, 0.52, 0.24, frame=0.1, shut=shut, cell="f_media")]
R3 = lambda shut, **k: [Row(1.05, 1.05, 0.56, 0.22, frame=0.12, shut=shut, cell="f_media", **k), Row(1.0, 1.05, 0.54, 0.24, frame=0.1, shut=shut, cell="f_media"), Row(0.95, 1.05, 0.52, 0.24, frame=0.1, shut=shut, cell="f_media")]


def verdegiallo(f):
    """The yellow house, every opening framed in green, its corners banded in both."""
    Y, V = (236, 206, 40), (34, 120, 70)
    z = street(f, 3.9, Y, [(0.27, 1.9, 2.8, "p_verde"), (0.72, 1.9, 2.4, "vetrina_c")], PLASTER, None, 236.2)
    f.d.box(METAL, 0.0, f.L, DEPTH, DEPTH + 0.1, z - 0.55, z - 0.12, V, 2.0, skip=("-v",))
    f.sign("s_giallo", f.L / 2, z - 0.53, 3.4, 0.38, DEPTH + 0.1)
    us = floors(f, z, 246.8, even(2, 0.06, 0.94), [Row(1.0, 1.0, 0.55, 0.22, cell="f_verde2"), Row(1.0, 1.0, 0.55, 0.22, cell="f_verde2")], Y, V)
    for u in us:
        for j in range(2):
            f.relief(fc.around(rect(u, z + (246.8 - z) / 2 * (j + 0.22), 1.0, (246.8 - z) / 2 * 0.55), 0.24), DEPTH - 0.01, DEPTH + 0.06, V)
    for zz in np.arange(236.5, z - 0.7, 0.6):
        for a, b in ((0.0, 0.42), (f.L - 0.42, f.L)):
            f.d.box(STONE, a, b, DEPTH, DEPTH + 0.05, zz, zz + 0.3, V, 2.0, skip=("-v",))
    eaves(f, 246.8, 0.9, 0.18, (112, 88, 72), (120, 90, 66))


def rossa(f):
    """The red house: grooved ground floor with the arched passage of number 59."""
    R = (206, 70, 84)
    G = 236.0
    gate = segment_arch(f.x(0.7), G + 0.02, 2.9, 3.3, 0.55)
    f.wall(f.z0, G + 0.9, (176, 172, 172), STONE, [(gate.intersection(box(0, 0, f.L, G + 0.9)), None)])
    f.wall(G + 0.9, G + 4.2, R, PLASTER, [(gate.intersection(box(0, G + 0.9, f.L, 300)), None), (rect(f.x(0.22), G + 0.9, 1.7, 2.1), "vetrina_b")])
    f.d.picture(ck.ATLAS, gate.centroid.x, 0.0, G + 0.02, 2.9, 3.3, "+v", f.A, "passaggio", off=0.05)
    f.surround(gate, (222, 206, 196), 0.24, 0.09, sill=0)
    for z in np.arange(G + 1.5, G + 4.1, 0.62):
        for a, b in ((0.0, gate.bounds[0] - 0.3), (gate.bounds[2] + 0.3, f.x(0.22) - 1.0), (f.x(0.22) + 1.0, f.L)):
            if b - a > 0.2:
                f.d.box(METAL, a, b, DEPTH, DEPTH + 0.005, z, z + 0.05, (150, 44, 58), 2.0, skip=("-v", "-u", "+u"))
    f.band(G + 4.2, 0.22, 0.12, (222, 206, 196))
    floors(f, G + 4.42, 248.6, even(4), [Row(1.0, 1.05, 0.54, 0.24, frame=0.18, cell="f_media"), Row(0.95, 1.05, 0.52, 0.24, frame=0.18, cell="f_media")], R, (214, 214, 212))
    eaves(f, 248.6, 0.8, 0.2, (112, 88, 72), (176, 150, 124))


def rigata(f):
    """The ochre palazzo over a ground floor striped in pink and cream, a stone balcony over the portal."""
    C, S = (224, 200, 150), (206, 186, 150)
    G = 235.6
    k = 7
    axes = even(k, 0.01, 0.99)
    doors = [(rect(f.x(s), G + 0.05, 1.5, 2.9), "vetrina_b") if i != 3 else (arch(f.x(s), G + 0.05, 1.7, 3.5), "p_grande") for i, s in enumerate(axes)]
    f.wall(f.z0, G + 0.55, (170, 166, 160), STONE, [(h.intersection(box(0, 0, f.L, G + 0.55)), None) for h, _ in doors])
    f.wall(G + 0.55, G + 4.3, (240, 226, 208), PLASTER, [(h.intersection(box(0, G + 0.55, f.L, 300)), c) for h, c in doors])
    edge = sorted([(h.bounds[0] - 0.12, h.bounds[2] + 0.12) for h, _ in doors])
    for j, z in enumerate(np.arange(G + 0.6, G + 4.2, 0.62)):
        cur = 0.0
        for a, b in edge + [(f.L, f.L)]:
            if a - cur > 0.15:
                f.d.box(PLASTER, cur, a, DEPTH, DEPTH + 0.012, z, z + 0.31, (226, 150, 150), 2.0, skip=("-v", "-u", "+u"))
            cur = b
    f.surround(doors[3][0], S, 0.3, 0.16, sill=0)
    f.cornice(G + 4.3, 0.3, 0.35, S)
    us = floors(f, G + 4.6, 252.4, axes, [Row(1.05, 1.15, 0.58, 0.2, frame=0.2, hat="curve", cell="f_balcone"), Row(1.0, 1.15, 0.56, 0.2, frame=0.18, hat="flat", cell="f_balcone"), Row(0.8, 1.05, 0.52, 0.22, frame=0.14, cell="f_media")], C, S)
    stone_balcony(f, us[3], G + 5.5, 2.9, S, out=1.05)
    f.cornice(252.4, 0.5, 0.9, S, dentil=0.6)


def rosacolonne(f):
    """The pink palazzo: grey piers round old shop windows, a loggia of half columns with a bowed balcony."""
    C, S = (228, 182, 176), (212, 204, 196)
    G = 235.85
    z = street(f, 4.3, (176, 170, 164), [(0.17, 2.2, 3.2, "vetrina_b"), (0.5, 2.2, 3.2, "vetrina"), (0.84, 2.0, 3.5, "passaggio")], STONE, S, G)
    us = floors(f, z, 252.2, even(4), [Row(1.1, 1.15, 0.6, 0.18, frame=0.18, hat="flat", cell="f_balcone"), Row(1.0, 1.15, 0.58, 0.18, frame=0.18, hat="tri", cell="f_balcone"), Row(0.9, 1.05, 0.54, 0.22, "arch", frame=0.14, cell="f_media")], C, S)
    for a, b in zip(us[:-1], us[1:]):
        f.pilaster((a + b) / 2, z + 0.1, z + 8.4, 0.5, S, 0.2, S, round_=True)
    stone_balcony(f, (us[1] + us[2]) / 2, z + 0.9, 5.0, S, out=1.1)
    f.cornice(252.2, 0.5, 0.9, S, dentil=0.6)


def uffici(G, h, top, fl, frame, glass, piers, sign=None, w=2.0, slats=False):
    """Offices of steel and glass over an open ground floor on piers."""
    def draw(f):
        n = max(2, int(round(f.L / w)))
        k = max(1, n // 2)
        ws = f.L / k
        z = G + h
        f.wall(f.z0, z, (52, 50, 50), STONE, [(box(i * ws + 0.15, G + 0.15, (i + 1) * ws - 0.15, G + h - 0.9), ("v_scura", "vetrina_b")[i % 2]) for i in range(k)])
        f.d.box(METAL, 0.0, f.L, DEPTH, DEPTH + 0.55, G + h - 0.7, z, tuple(int(c * 1.15) for c in frame), 2.0, skip=("-v",))
        for i in range(k + 1):
            u = min(max(i * ws, 0.2), f.L - 0.2)
            f.m.box(METAL, u - 0.17, u + 0.17, DEPTH + 0.1, DEPTH + 0.45, f.z0, G + h - 0.65, piers, 2.0, skip=("-z", "+z"))
        H = (top - z) / fl
        f.wall(z, top, frame, METAL, [(box(0.08, z + j * H + 0.95, f.L - 0.08, z + (j + 1) * H - 0.1), None) for j in range(fl)])
        for j in range(fl):
            for i in range(n):
                f.d.picture(ck.ATLAS, 0.08 + (i + 0.5) * (f.L - 0.16) / n, 0.0, z + j * H + 0.95, (f.L - 0.16) / n, H - 1.05, "+v", f.A, glass[(i * 2 + j) % len(glass)], off=0.12)
        for i in range((2 * n if slats else n) + 1):
            u = min(max(i * f.L / (2 * n if slats else n), 0.05), f.L - 0.05)
            f.d.box(METAL, u - 0.05, u + 0.05, DEPTH, DEPTH + 0.18, z, top, tuple(int(c * 0.8) for c in frame), 2.0, skip=("-v",))
        f.band(top, 0.35, 0.15, frame, mat=METAL)
        if sign:
            f.sign(sign[0], f.x(sign[1]), G + h - 0.62, min(sign[2], f.L - 0.4), 0.52, DEPTH + 0.56)
    return draw


def torre_uffici(f):
    """The grey block at the crossing: panels of concrete, ribbons of windows, the first floor out on tall piers."""
    G, z, top, C = 236.4, 241.0, 264.0, (176, 176, 168)
    n = max(3, int(round(f.L / 3.0)))
    ws = f.L / n
    f.wall(f.z0, z, (64, 62, 60), STONE, [(box(i * ws + 0.1, G + 0.15, (i + 1) * ws - 0.1, G + 3.6), ("vetrina_b", "v_scura", "vetrina_c")[i % 3]) for i in range(n)])
    f.d.box(STONE, 0.0, f.L, DEPTH, DEPTH + 1.2, z - 0.5, z, C, 2.0, skip=("-v",))
    for i in range(n + 1):
        u = min(max(i * ws, 0.25), f.L - 0.25)
        f.m.box(STONE, u - 0.22, u + 0.22, DEPTH + 0.6, DEPTH + 1.05, f.z0, z - 0.45, (196, 194, 184), 2.0, skip=("-z", "+z"))
    fl = 7
    H = (top - z) / fl
    f.wall(z, top, C, STONE, [(rect((i + 0.5) * ws, z + j * H + 0.95, ws * 0.8, H - 1.2), "f_nastro" if (i + 2 * j) % 4 else "f_nastro_b") for i in range(n) for j in range(fl)])
    for j in range(fl + 1):
        f.d.box(METAL, 0.0, f.L, DEPTH, DEPTH + 0.05, z + j * H - 0.06, z + j * H + 0.06, (140, 142, 136), 2.0, skip=("-v",))


def corten(f):
    """The rust-red offices beside the church: bands of glass between broad steel aprons that stand further out at each floor."""
    G, top = 237.6, 261.4
    n = max(2, int(round(f.L / 3.0)))
    fl = 6 if f.z1 > 255 else 3
    top = min(top, f.z1 - 0.4)
    H = (top - G) / fl
    f.wall(f.z0, top, (86, 42, 32), METAL, [(box(0.1, G + j * H + 0.25, f.L - 0.1, G + (j + 1) * H - 1.2), None) for j in range(fl)])
    for j in range(fl):
        for i in range(n):
            f.d.picture(ck.ATLAS, 0.1 + (i + 0.5) * (f.L - 0.2) / n, 0.0, G + j * H + 0.25, (f.L - 0.2) / n, H - 1.45, "+v", f.A, "f_corten" if j else "vetrina_b", off=0.1)
        f.d.box(METAL, -0.2, f.L + 0.2, 0.1, DEPTH + 0.9, G + (j + 1) * H - 1.2, G + (j + 1) * H - 0.1, (166, 68, 44), 2.0)


def rigaverde(f):
    """The pale green house by the crossing, its ground floor of cream and grey-green courses with arched windows."""
    C, S, V = (222, 228, 208), (206, 208, 196), (142, 146, 126)
    G = 237.7
    n = 6 if f.L > 15 else 3
    axes = even(n, 0.02, 0.98)
    hs = [(arch(f.x(s), G + 1.2, 1.25, 2.4), "f_grata") for s in axes]
    f.wall(f.z0, G + 0.9, (172, 176, 180), STONE)
    f.wall(G + 0.9, G + 4.5, (236, 224, 186), PLASTER, hs)
    edge = sorted([(h.bounds[0] - 0.1, h.bounds[2] + 0.1) for h, _ in hs])
    for z in np.arange(G + 1.0, G + 4.3, 0.86):
        cur = 0.0
        for a, b in edge + [(f.L, f.L)]:
            if a - cur > 0.1:
                f.d.box(PLASTER, cur, a, DEPTH, DEPTH + 0.015, z, z + 0.43, V, 2.0, skip=("-v", "-u", "+u"))
            cur = b
    f.cornice(G + 4.5, 0.3, 0.25, S)
    floors(f, G + 4.8, 251.6, axes, [Row(1.0, 1.1, 0.54, 0.22, frame=0.14, shut="g_azzurra", cell="f_media", iron=(n // 2,), bw=2.4), Row(0.95, 1.1, 0.52, 0.24, frame=0.12, shut="g_azzurra", cell="f_media")], C, S)
    eaves(f, 251.6, 0.8, 0.2, (96, 82, 74), (204, 196, 180))


# ------------------------------------------------------------------ the ground
PIAZZA = Polygon([(12586.0, -17148.6), (12599.2, -17125.4), (12628.0, -17143.4), (12655.0, -17160.4), (12661.6, -17167.0), (12660.8, -17172.0), (12653.4, -17186.6), (12634.6, -17172.4), (12632.0, -17176.0), (12618.6, -17168.6), (12600.0, -17157.2)])
CORSO = Polygon([(12693.2, -17191.6), (12699.8, -17181.0), (12744.8, -17216.2), (12791.6, -17252.0), (12797.4, -17246.4), (12819.4, -17274.6), (12809.6, -17283.4), (12787.6, -17264.6), (12757.6, -17241.8), (12723.0, -17214.0), (12700.0, -17197.0)])
SUD = [(12695.6, -17191.4), (12719.4, -17209.8), (12757.8, -17240.0), (12787.8, -17263.0), (12809.0, -17280.4)]      # the south side of the Corso


class Sagrato(ck.Paving):
    POLY, REACH, MAT, TILE, AXIS = PIAZZA, 0.5, GRANITO, 2.0, (0.85, -0.53)
    TAKES = ("mp_road_sett", "mp_hard_sett", "mp_hard_asphalt")


class CottoLungo(ck.Paving):
    POLY, REACH, MAT, TILE, AXIS = CORSO, 2.5, COTTO, 2.0, (0.79, -0.61)
    TAKES = ("mp_road_sett", "mp_hard_sett", "mp_path_paved", "mp_road_asphalt")


ROSA, VERDE = (226, 196, 182), (132, 152, 142)


def terra(m, d, A, g):
    """The square's grid of green granite round pink fields; the granite side of the Corso with its dark border, the bars of the other."""
    h = ck.Surface([p for c in (Sagrato, CottoLungo) for p in c.parts], g)
    loc = lambda q: shapely.transform(q, lambda c: c - np.array(ck.ORIGIN))
    piazza, corso = loc(PIAZZA).buffer(-0.4), loc(CORSO)
    a, b = np.array(P(*A0)), np.array(P(*B0))
    t = (b - a) / np.hypot(*(b - a))
    n = np.array([-t[1], t[0]])
    o = (a + b) / 2 + n * 6.4
    q = lambda u0, u1, v0, v1: Polygon([o + t * u0 + n * v0, o + t * u1 + n * v0, o + t * u1 + n * v1, o + t * u0 + n * v1]).intersection(piazza)
    cols, rows, w, dp = range(-3, 5), range(0, 3), 6.0, 5.2
    ck.drape(m, q(-3 * w - 0.5, 5 * w + 0.5, -0.5, 3 * dp + 0.5), h, STONE, 0.025, VERDE, node=1.5)
    for i in cols:
        for j in rows:
            f = q(i * w + 0.45, (i + 1) * w - 0.45, j * dp + 0.45, (j + 1) * dp - 0.45)
            if f.area > 0.5:
                ck.drape(m, f, h, GRANITO, 0.04, (250, 204, 186), node=1.5, tile=2.0)
    e = np.array([P(*x) for x in SUD])
    line = LineString(e)
    north = Polygon([*line.offset_curve(8.6).coords, *list(line.offset_curve(16.0).coords)[::-1]]).buffer(0).intersection(corso)
    west = Polygon([P(12690, -17170), P(12793, -17252), P(12782, -17266), P(12684, -17192)])      # not across the side street
    ck.drape(m, north.intersection(west), h, GRANITO, 0.03, node=1.0, tile=2.0)
    ck.drape(m, line.offset_curve(8.4).buffer(0.45, cap_style="flat").intersection(corso), h, STONE, 0.04, (70, 70, 72), node=1.0)
    for s in np.arange(1.5, line.length - 1.0, 2.9):
        p, r = (np.array(line.interpolate(x).coords[0]) for x in (s, s + 0.1))
        k = (r - p) / 0.1
        k = np.array([-k[1], k[0]])
        bar = LineString([p - k * 1.0, p + k * 4.4]).buffer(0.13, cap_style="flat").intersection(corso)
        if bar.area > 0.1:
            ck.drape(d, bar, h, STONE, 0.03, (70, 72, 76), node=1.0)


def lampada(m, d, u, v, z):
    """The black post with five white globes."""
    K = (26, 28, 30)
    m.tube(METAL, [m.F.W(u, v, z), m.F.W(u, v, z + 0.8)], 0.11, K, k=8)
    m.tube(METAL, [m.F.W(u, v, z + 0.8), m.F.W(u, v, z + 3.7)], 0.055, K, k=6)
    rng = np.random.default_rng(1)
    pts = [(0.0, 0.0, 4.05)] + [(0.62 * math.cos(t), 0.62 * math.sin(t), 3.65) for t in np.arange(4) * math.pi / 2 + 0.4]
    for a, b, h in pts:
        if a or b:
            d.tube(METAL, [d.F.W(u, v, z + 3.3), d.F.W(u + a, v + b, z + 3.4)], 0.03, K, k=4)
        bk.lathe(d, METAL, u + a, v + b, [(0.02, z + h - 0.23), (0.17, z + h - 0.16), (0.23, z + h), (0.17, z + h + 0.16), (0.0, z + h + 0.23)], (246, 246, 242), 9)
    del rng


PLATANI = [(12604.5, -17131.4), (12611.0, -17135.4), (12617.5, -17139.4), (12640.0, -17153.6), (12646.0, -17157.4), (12652.0, -17161.4), (12656.4, -17166.6), (12655.4, -17174.6), (12652.6, -17180.2),
           (12592.4, -17146.2), (12596.2, -17139.4), (12627.0, -17175.4), (12622.6, -17180.8), (12592.8, -17155.0)]


def arredo(m, d, A, g):
    h = ck.Surface([p for c in (Sagrato, CottoLungo) for p in c.parts], g)
    rng = np.random.default_rng(31)
    for x, y in ((12600.4, -17150.6), (12607.6, -17155.0), (12616.0, -17160.2), (12624.6, -17165.8), (12633.4, -17170.6), (12643.4, -17177.4), (12650.6, -17182.6), (12606.0, -17139.0), (12622.0, -17149.2), (12636.4, -17158.2), (12648.0, -17166.0)):
        u, v = P(x, y)
        lampada(m, d, u, v, h(u, v))
    for x, y, k in ((12598.8, -17152.6, "b_ch"), (12601.2, -17154.0, "b_ti"), (12620.6, -17166.2, "b_ti"), (12622.8, -17167.6, "b_ch")):
        ck.flag(m, d, A, x, y, h, 8.6, k, -0.55)
    # the monument to the colonel: pink granite, the mourning figure with his portrait
    u, v = P(12650.6, -17170.4)
    z, a = h(u, v), 2.55
    for w, z0, z1 in ((2.3, -0.1, 1.05), (1.9, 1.05, 1.3), (1.6, 1.3, 1.65), (1.2, 1.65, 3.6), (1.35, 3.6, 3.75)):
        ck.block(m, u, v, a, w, w, z + z0, z + z1, (196, 172, 166))
    bk.statue(d, u - 0.1, v, z + 3.7, 2.1, (84, 138, 120), arm=0)
    p = np.array([u, v]) + 0.55 * np.array([math.cos(a), math.sin(a)])
    d.blob(STONE, d.F.W(p[0] + 0.3, p[1] + 0.35, z + 4.2), (0.5, 0.5, 0.62), (74, 126, 110), rng, k=7)
    ck.sheet(d, A, *(np.array([u, v]) + 0.63 * np.array([math.cos(a), math.sin(a)])), z + 1.9, a, 1.0, 1.4, "epigrafe", back=None, mat=ck.CUT)
    # the low wall along the road with its gaps, stone posts and chains before the crossing
    wall = LineString([P(*q) for q in ((12600.6, -17127.2), (12620.6, -17139.7))]), LineString([P(*q) for q in ((12636.4, -17149.6), (12654.6, -17161.2), (12660.2, -17167.4))])
    for w in wall:
        c = np.array(w.coords)
        for p, q in zip(c[:-1], c[1:]):
            mid, ln = (p + q) / 2, float(np.hypot(*(q - p)))
            z = min(h(*p), h(*q), h(*mid))
            ck.block(m, *mid, math.atan2(*(q - p)[::-1]), ln, 0.42, z - 0.3, z + 1.0, (142, 136, 126))
            ck.block(m, *mid, math.atan2(*(q - p)[::-1]), ln + 0.1, 0.52, z + 1.0, z + 1.12, (170, 164, 154))
    last = None
    for x, y in ((12622.6, -17141.0), (12626.0, -17143.1), (12629.4, -17145.2), (12632.8, -17147.4)):
        u, v = P(x, y)
        z = h(u, v)
        bk.lathe(m, STONE, u, v, [(0.24, z - 0.1), (0.2, z + 0.7), (0.23, z + 0.75), (0.2, z + 0.92), (0.0, z + 1.0)], (186, 182, 172), 10)
        if last:
            d.tube(METAL, [d.F.W(*last[:2], last[2] + 0.72), d.F.W((last[0] + u) / 2, (last[1] + v) / 2, (last[2] + z) / 2 + 0.45), d.F.W(u, v, z + 0.72)], 0.025, (70, 72, 74), k=4)
        last = (u, v, z)
    for x, y in ((12609.4, -17138.2), (12611.6, -17139.6), (12640.6, -17157.0), (12657.6, -17171.2), (12590.8, -17149.6)):
        u, v = P(x, y)
        z = h(u, v)
        bk.lathe(m, STONE, u, v, [(0.6, z - 0.05), (0.7, z + 0.55), (0.0, z + 0.55)], (206, 158, 134), 14)
        ck.bush(d, u, v, z + 0.5, 0.75, (92, 124, 66), rng, 4)
        d.blob("mp_kit_leaf", d.F.W(u, v, z + 1.35), (0.45, 0.45, 0.35), (206, 88, 118), rng, k=6)
    for x, y, a in ((12613.4, -17137.8, -0.56), (12644.0, -17157.4, -0.56), (12650.2, -17161.4, -0.56), (12654.0, -17177.4, 1.1), (12594.4, -17142.6, 1.05)):
        u, v = P(x, y)
        z = h(u, v)
        for s in (-0.7, 0.7):
            ck.block(m, u + s * math.cos(a), v + s * math.sin(a), a, 0.12, 0.5, z, z + 0.42, (120, 120, 118))
        for k in range(3):
            ck.block(d, u - 0.16 * (k - 1) * math.sin(a), v + 0.16 * (k - 1) * math.cos(a), a, 2.0, 0.13, z + 0.42, z + 0.47, (146, 98, 62))
    # the Corso: lamps on their black feet, blue tubs, the bollard, signs, the tubes of light
    line = LineString([P(*q) for q in SUD])
    lamps = line.offset_curve(8.2)
    ax = math.atan2(-0.61, 0.79)
    for s in np.arange(4.0, lamps.length - 14.0, 14.5):
        u, v = lamps.interpolate(s).coords[0]
        z = h(u, v)
        ck.block(m, u, v, ax, 0.55, 0.55, z, z + 0.32, (40, 40, 42))
        m.tube(METAL, [m.F.W(u, v, z + 0.3), m.F.W(u, v, z + 4.9)], 0.055, (140, 142, 144), k=6)
        bk.lathe(d, METAL, u, v, [(0.07, z + 4.2), (0.13, z + 4.5), (0.12, z + 4.9)], (52, 52, 54), 8)
        ck.block(d, u - 0.2, v - 0.3, ax, 0.9, 0.5, z + 4.98, z + 5.06, (206, 206, 202), METAL)
    tubs = line.offset_curve(3.0)
    for s in (22.0, 34.5, 47.0, 61.0, 82.0, 97.0, 112.0):
        u, v = tubs.interpolate(s).coords[0]
        ck.planter(m, d, u, v, h(u, v), ax, 1.05, 1.05, 0.78, (104, 142, 190), (86, 118, 62), rng)
        for _ in range(3):
            d.blob("mp_kit_leaf", d.F.W(u + rng.uniform(-0.25, 0.25), v + rng.uniform(-0.25, 0.25), h(u, v) + rng.uniform(1.2, 1.7)), (0.3, 0.3, 0.42), (92, 126, 66), rng, k=5)
    u, v = P(12699.4, -17189.2)
    z = h(u, v)
    m.tube(METAL, [m.F.W(u, v, z), m.F.W(u, v, z + 1.3)], 0.14, (90, 92, 96), k=10)
    ck.banded(d, u, v, z + 0.2, 0.15, 0.7, 6)
    ck.road_sign(m, d, A, 12699.6, -17182.6, h, "c_transito", ax + math.pi, 0.75, 1.1, 2.0)
    ck.road_sign(m, d, A, 12788.4, -17254.2, h, "c_transito", ax, 0.75, 1.1, 2.0)
    for x, y in ((12697.4, -17193.0), (12699.6, -17194.6), (12701.8, -17196.2)):        # bamboo before the bar
        u, v = np.array(P(x, y)) + 2.2 * np.array([0.61, 0.79])
        z = h(u, v)
        ck.block(m, u, v, ax, 2.1, 0.6, z, z + 0.85, (58, 42, 46))
        for k in range(5):
            d.blob("mp_kit_leaf", d.F.W(u + (k - 2) * 0.42 * math.cos(ax), v + (k - 2) * 0.42 * math.sin(ax), z + rng.uniform(1.0, 1.4)), (0.42, 0.42, 0.45), (120, 156, 62), rng, k=6)
    axis = line.offset_curve(5.0)
    w = np.array([0.61, 0.79])
    an = math.atan2(w[1], w[0])
    for i, s in enumerate(np.arange(5.0, axis.length - 26.0, 2.0)):
        p = np.array(axis.interpolate(s).coords[0])
        zz = h(*p) + 9.2 + 0.25 * math.sin(i * 0.9)
        col = ((52, 74, 186), (58, 190, 222), (44, 60, 160), (70, 150, 214))[i % 4]
        for k in ((-1.9, 1.4), (-1.3, 2.0))[i % 2]:
            ck.block(d, *(p + w * k), an, 2.5, 0.07, zz, zz + 0.07, col, METAL)
        if i % 4 == 0:
            d.tube(METAL, [d.F.W(*(p - w * 5.4), zz + 0.5), d.F.W(*p, zz + 0.08), d.F.W(*(p + w * 5.4), zz + 0.5)], 0.012, (60, 60, 62), k=3)


# ------------------------------------------------------------------ pictures
def cells(A, rng):
    A.put("f_media", fc.window(105, 175, rng, frame=(230, 228, 218)))
    A.put("f_balcone", fc.window(110, 230, rng, frame=(222, 214, 196)))
    A.put("f_grata", fc.window(105, 190, rng, frame=(206, 206, 200)))
    A.put("f_verde2", fc.window(100, 175, rng, frame=(34, 110, 64)))
    A.put("f_nastro", _bay(110, 140, rng, (168, 172, 176), (92, 102, 112), mull=1, trans=None))
    A.put("f_nastro_b", fc.louvre(110, 140, (166, 170, 176)))
    A.put("f_bronzo", _bay(120, 170, rng, (74, 62, 54), (72, 62, 54), mull=1, trans=None, sky=60))
    A.put("f_bronzo_b", _bay(120, 170, rng, (74, 62, 54), (44, 44, 46), mull=1, trans=None, sky=46))
    A.put("f_corten", _bay(160, 130, rng, (92, 52, 40), (56, 62, 66), mull=2, trans=None, sky=60))
    A.put("v_scura", _bay(230, 240, rng, (34, 36, 40), (38, 42, 48), kit.office_inside, 2, 0.2))
    A.put("vetrina", boutique(230, 270, rng, (96, 90, 82)))
    A.put("vetrina_b", boutique(230, 270, rng, (32, 32, 34)))
    A.put("vetrina_c", fc.shop(230, 270, rng))
    A.put("p_ferro", fc.panel_door(130, 260, (84, 78, 72)))
    A.put("p_legno", fc.panel_door(150, 260, (112, 72, 46)))
    A.put("p_verde", fc.panel_door(140, 230, (34, 104, 62)))
    A.put("p_grande", fc.panel_door(150, 290, (76, 92, 94)))
    A.put("portina", fc.panel_door(140, 280, (62, 48, 42)))
    im = fc.panel_door(230, 430, (58, 74, 66))                   # the bronze doors with their reliefs
    d = ImageDraw.Draw(im)
    for i in range(2):
        for j in range(4):
            x, y = 18 + i * 112, 22 + j * 100
            d.rectangle([x, y, x + 82, y + 82], fill=(66, 84, 74), outline=(34, 44, 40), width=4)
            for _ in range(5):
                a, b = x + rng.uniform(12, 66), y + rng.uniform(18, 58)
                d.ellipse([a - 6, b - 14, a + 6, b + 16], fill=(92, 116, 102))
    A.put("portale", im)
    A.put("vetrata", fc.window(120, 210, rng, frame=(70, 78, 88), bars=5, curtain=False, sky=50))
    A.put("finestra", fc.window(90, 180, rng, frame=(150, 142, 128), bars=3, curtain=False, sky=60))
    im = Image.new("RGBA", (120, 250), (206, 198, 184, 255))      # the opening of the belfry with its bell
    d = ImageDraw.Draw(im)
    d.pieslice([10, 6, 110, 106], 180, 360, fill=(46, 48, 52, 255))
    d.rectangle([10, 56, 110, 250], fill=(46, 48, 52, 255))
    d.polygon([(42, 130), (78, 130), (92, 186), (28, 186)], fill=(98, 94, 74, 255))
    d.rectangle([14, 100, 106, 110], fill=(74, 66, 58, 255))
    A.put("cella", im)
    im = Image.new("RGBA", (200, 230), (58, 54, 54, 255))         # a passage to the courtyard
    d = ImageDraw.Draw(im)
    for i in range(10):
        k = i / 10
        d.rectangle([k * 50, k * 40, 200 - k * 50, 230 - k * 14], fill=tuple(int(c * (0.7 + 0.35 * k)) for c in (150, 142, 136)) + (255,))
    d.rectangle([50, 40, 150, 216], fill=(150, 176, 150, 255))
    d.rectangle([50, 150, 150, 216], fill=(176, 172, 164, 255))
    A.put("passaggio", im)
    A.put("ferro", fc.ironwork())
    for k, c in (("g_azzurra", (176, 192, 206)), ("g_porpora", (112, 40, 58)), ("g_grigia", (150, 156, 164)), ("g_verde", (58, 92, 70)), ("g_marrone", (112, 84, 64))):
        A.put(k, fc.louvre(64, 175, c))
    im = Image.new("RGBA", (120, 140), (0, 0, 0, 0))               # the arms of the town, simplified
    d = ImageDraw.Draw(im)
    d.polygon([(10, 6), (110, 6), (110, 84), (60, 134), (10, 84)], fill=(244, 244, 240, 255), outline=(60, 40, 40, 255), width=5)
    d.rectangle([48, 10, 72, 118], fill=(198, 34, 42, 255))
    A.put("s_stemma", im)
    im = Image.new("RGBA", (180, 250), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for i, s in enumerate(("AL COLONNELLO", "COSTANTINO", "BERNASCONI", "SINDACO", "DI CHIASSO", "MCMXIII")):
        kit.ctext(d, (0, 10 + i * 38, 180, 42 + i * 38), s, kit.font(kit.INTER_B, 20), (76, 60, 58, 255))
    A.put("epigrafe", im)
    im = Image.new("RGBA", (120, 170), (246, 246, 244, 255))
    d = ImageDraw.Draw(im)
    d.ellipse([14, 8, 106, 100], fill=ck.RED + (255,))
    d.ellipse([30, 24, 90, 84], fill=(250, 250, 250, 255))
    kit.ctext(d, (4, 112, 116, 140), "Eccezione", kit.font(kit.INTER_B, 19), (30, 30, 32, 255))
    kit.ctext(d, (4, 138, 116, 164), "bici", kit.font(kit.INTER_B, 19), (30, 30, 32, 255))
    A.put("c_transito", im)
    ck.flags(A)


def words(A, rng):
    im = Image.new("RGBA", (520, 110), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    kit.ctext(d, (0, 0, 520, 40), "IN HONOREM", kit.font(kit.SERIF, 26), (106, 98, 88, 255))
    kit.ctext(d, (0, 40, 520, 104), "SANCTI VITALIS MARTYRIS", kit.font(kit.SERIF, 36), (106, 98, 88, 255))
    A.put("s_vitale", im)
    text(A, "s_dom", "D   O   M", 240, 40, (112, 104, 94), 32, font=kit.SERIF)
    text(A, "s_snack", "SNEAK BAR", 260, 50, (90, 94, 98), 38, sp=3)
    text(A, "s_giallo", "Trattoria Canarino", 380, 46, (246, 240, 210), 34, font=kit.SERIF)
    text(A, "s_farmacia", "Farmacia Chiusa", 420, 52, (24, 130, 74), 42)
    text(A, "s_merceria", "Bianca  -  MERCERIA", 420, 52, (170, 60, 130), 38, bg=(244, 244, 240, 255))
    text(A, "s_kodak", "KODIAK", 240, 52, (190, 40, 36), 44, sp=4, bg=(246, 190, 40, 255))
    text(A, "s_banco", "BANCAROTTA", 360, 52, (40, 130, 80), 42, sp=2)
    text(A, "s_uffici", "OTTICA MIOPE", 380, 52, (238, 238, 232), 42, sp=2)
    text(A, "s_caffe", "Caffè Ristretto", 330, 48, (240, 230, 208), 38, font=kit.SERIF, bg=(84, 52, 36, 255))


def textures():
    rng = np.random.default_rng(1935)
    f = {**bk.files(rng), **ck.files(rng, "cotto", "granito")}
    return f, atlas(rng, cells, words)


# ------------------------------------------------------------------ the list
Z0 = 231.0
CHIESA = [fc.building("VitaleFronte", A0, B0, 236.5, 250.2, vitale, keep_above=1.2),
          Vitale, ck.loose("VitaleScale", scale), ck.loose("VitaleCupola", cupola),
          dipinto("VitaleEst", (12617.81, -17168.91), (12605.9, -17188.4), 236.5, 246.0, fianco), dipinto("VitaleOvest", (12587.0, -17180.4), (12600.6, -17158.5), 236.5, 246.0, fianco)]
INTORNO = [*wrap("Municipio", [(12642.2, -17202.76), (12622.6, -17188.1), (12634.14, -17173.19), (12653.45, -17187.5), (12642.2, -17202.76)], Z0, 252.4, [municipio] * 4, balconies=True),
           *wrap("Rigaverde", [(12646.07, -17138.93), (12628.6, -17127.95), (12634.19, -17119.51)], Z0, 252.4, [rigaverde] * 2, balconies=True),
           fc.building("RosaPiazza", (12666.89, -17151.85), (12651.58, -17142.35), Z0, 250.3, casa(237.2, 3.9, 249.7, (236, 200, 190), (222, 208, 200), 5, R3("g_azzurra", iron=(1, 3), bw=2.0), (232, 226, 218), ("vetrina_b", "p_ferro", "vetrina_b"), fascia=(66, 40, 44), sign=("s_caffe", 0.4, 4.2)), balconies=True),
           fc.building("BiancaPiazza", (12622.14, -17124.08), (12610.8, -17117.04), Z0, 249.2, casa(238.2, 3.6, 248.8, (242, 242, 240), (230, 230, 228), 3, [Row(1, 1.3, 0.6, 0.2, cell="f_nastro_b", band=False)] * 2, (238, 238, 236), ("vetrina_b",)), balconies=True),
           *wrap("TorreUffici", [(12693.7, -17172.7), (12672.99, -17157.09), (12677.03, -17142.62)], Z0, 264.4, [torre_uffici] * 2, balconies=True),
           fc.building("GiallaPiazza", (12659.36, -17193.74), (12670.62, -17178.83), Z0, 251.2, casa(236.7, 4.2, 250.7, (240, 218, 158), (214, 204, 184), 6, [Row(1, 1.15, 0.55, 0.22, frame=0.08, cell="f_nastro")] * 3, (226, 224, 218), ("vetrina_b", "vetrina_b", "p_ferro"), 2.0), balconies=True),
           fc.building("CortenEst", (12576.13, -17135.04), (12555.64, -17166.75), Z0, 261.7, corten, balconies=True), fc.building("CortenNord", (12548.03, -17110.98), (12563.66, -17111.66), Z0, 261.7, corten, balconies=True),
           fc.building("CortenAngolo", (12566.74, -17118.18), (12576.28, -17118.07), Z0, 261.7, corten, balconies=True),
           fc.building("CortenGiunto", (12563.64, -17111.56), (12566.75, -17118.18), Z0, 261.7, corten, balconies=True), fc.building("CortenPunta", (12576.71, -17122.56), (12572.44, -17128.75), Z0, 261.7, corten, balconies=True),
           fc.building("CortenGomito", (12572.44, -17128.75), (12576.13, -17135.04), Z0, 261.7, corten, balconies=True),
           *wrap("CortenBasso", [(12562.14, -17156.51), (12565.82, -17163.33), (12559.52, -17173.48)], Z0, 248.2, [corten] * 2)]
SUDCASE = [fc.building("CremaAngolo", (12676.32, -17178.06), (12690.2, -17188.7), Z0, 251.4, casa(236.6, 4.0, 250.9, (232, 210, 170), (214, 196, 168), 5, R3("g_marrone", iron=(1, 3), bw=2.0), (206, 196, 180), sign=("s_merceria", 0.3, 4.0)), balconies=True),
           fc.building("SnackBianca", (12690.2, -17188.7), (12694.9, -17192.3), Z0, 251.4, casa(236.4, 3.6, 247.4, (242, 242, 240), (232, 232, 230), 2, [Row(1, 1.0, 0.55, 0.22, cell="f_nastro_b", band=False)] * 2, (240, 240, 238), ("vetrina_c", "p_ferro"), 1.6, fascia=(196, 198, 200), sign=("s_snack", 0.5, 2.8)), balconies=True),
           fc.building("Verdegialla", (12694.9, -17192.3), (12700.34, -17196.42), Z0, 251.4, verdegiallo, balconies=True),
           fc.building("Rossa59", (12700.14, -17196.69), (12704.45, -17199.89), Z0, 244.9, casa(236.1, 3.6, 244.5, (206, 70, 84), (214, 214, 212), 1, [Row(1, 1.05, 0.55, 0.2, frame=0.18, cell="f_media")], (206, 70, 84), ("vetrina_c",)), balconies=True),
           fc.building("Rossa", (12704.61, -17199.68), (12711.4, -17204.88), Z0, 249.3, rossa, balconies=True),
           fc.building("Porpora", (12711.4, -17204.88), (12716.96, -17209.13), Z0, 249.3, casa(235.9, 4.0, 248.6, (158, 144, 154), (176, 164, 172), 3, R2("g_porpora"), (190, 58, 76), ("vetrina_b", "p_ferro"), 1.5), balconies=True),
           fc.building("BiancaCorso", (12717.0, -17208.93), (12723.64, -17213.55), Z0, 250.1, casa(235.8, 3.9, 249.5, (242, 242, 240), (226, 226, 224), 3, R3("g_grigia"), (74, 72, 74), ("vetrina_b", "vetrina", "vetrina_b"), 1.9, fascia=(52, 50, 52), sign=("s_farmacia", 0.5, 4.0)), balconies=True),
           fc.building("CremaFarmacia", (12723.64, -17213.55), (12733.3, -17221.95), Z0, 250.7, casa(235.7, 4.1, 250.1, (240, 222, 182), (206, 200, 190), 4, R3("g_marrone"), (174, 170, 166), ("vetrina_c", "vetrina", "vetrina_c"), 1.3, 2.4, fascia=(110, 104, 100), sign=("s_farmacia", 0.7, 3.6)), balconies=True),
           fc.building("CremaMerceria", (12733.3, -17221.95), (12756.63, -17240.41), Z0, 250.7, casa(235.4, 4.1, 250.1, (240, 222, 182), (206, 200, 190), 9, R3(None), (174, 170, 166), ("vetrina", "vetrina_b", "p_ferro"), 1.7, 2.6, fascia=(110, 104, 100), sign=("s_merceria", 0.75, 4.4)), balconies=True),
           fc.building("GrigiaVicolo", (12763.02, -17245.24), (12774.6, -17254.08), Z0, 245.9, casa(234.9, 3.7, 245.4, (206, 196, 176), (190, 180, 162), 4, R2("g_grigia"), (196, 186, 166), ("vetrina_c", "vetrina_b", "p_ferro"), 1.9, tents=((178, 40, 44), (1,))), balconies=True),
           fc.building("OcraQuadri", (12774.6, -17254.08), (12787.08, -17263.61), Z0, 245.9, casa(234.5, 4.0, 245.4, (240, 194, 72), (226, 214, 188), 4, R2("g_marrone"), (214, 196, 160), ("vetrina", "vetrina_b", "p_ferro"), 1.7, lowmat=RUST), balconies=True)]
NORDCASE = [fc.building("Bronzo", (12791.02, -17252.98), (12777.0, -17242.28), Z0, 253.8, uffici(234.3, 4.0, 253.2, 5, (92, 78, 68), ("f_bronzo", "f_bronzo", "f_bronzo_b"), (84, 74, 66), ("s_banco", 0.3, 4.2), 1.5), balconies=True),
            fc.building("KodiakRossa", (12777.0, -17242.28), (12768.0, -17235.41), Z0, 253.8, casa(234.7, 4.0, 252.6, (240, 238, 232), (214, 210, 204), 3, R3("g_grigia", iron=(1,), bw=2.2), (150, 44, 44), ("vetrina_b", "p_ferro"), 1.9, sign=("s_kodak", 0.4, 3.0)), balconies=True),
            fc.building("Salvia", (12768.0, -17235.41), (12752.5, -17223.58), Z0, 253.8, casa(235.0, 4.6, 252.6, (190, 204, 192), (176, 188, 178), 5, [Row(1, 1.35, 0.52, 0.24, frame=0.06, cell="f_nastro", band=False)] * 4, (150, 148, 150), ("vetrina_b", "v_scura", "v_scura"), 2.3, 3.0), balconies=True),
            fc.building("Rigata", (12752.5, -17223.58), (12730.6, -17206.1), Z0, 253.3, rigata, balconies=True),
            fc.building("RosaColonne", (12730.6, -17206.1), (12718.6, -17197.0), Z0, 253.0, rosacolonne, balconies=True),
            fc.building("UfficiScuri", (12718.6, -17197.0), (12703.77, -17185.77), Z0, 252.9, uffici(236.0, 4.4, 252.3, 4, (104, 90, 84), ("f_bronzo_b", "f_bronzo_b", "f_bronzo"), (58, 46, 46), ("s_uffici", 0.6, 4.2), 1.8, True), balconies=True)]
TAVOLI = [cafe("TavoliSnack", (12692.6, -17186.8), (12698.8, -17191.6), 2, 3, (60, 60, 62), [(196, 190, 178)], [(3.4, 1.6, 3.4, (228, 222, 208))])]
FACADES = [b for b in CHIESA + INTORNO + SUDCASE + NORDCASE if hasattr(b, "push_back")]
# the survey has a second flat roof over the street in front of the office tower, 3 m under the real one, on no walls
FALDA = Polygon([(12664.0, -17156.2), (12672.0, -17143.9), (12703.3, -17168.2), (12694.8, -17179.8)]).difference(
    shapely.LineString([(12694.2, -17171.0), (12698.6, -17153.0)]).buffer(0.6))


def gronda(m, d, A, g):
    """The eave of the office tower, whose roof ended in a spike 7 m long."""
    ring = [ck.P(*q) for q in ((12672.4, -17157.6), (12693.9, -17174.5), (12673.2, -17156.4))]
    m.poly_flat(kit.FLAT_MAT, ring, 264.48, True, tint((150, 148, 142), kit.FLAT_MEAN), 4.0)
    m.poly_flat(kit.PLASTER, ring, 264.3, False, (150, 148, 142), 4.0)


BUILDINGS = [*CHIESA, *INTORNO, *SUDCASE, *NORDCASE, Sagrato, CottoLungo,
             ck.cleared("Panche", PIAZZA.buffer(1.0).difference(shapely.union_all([Polygon(q).buffer(1.2) for q in (((12634.6, -17172.4), (12653.4, -17186.6), (12648.0, -17196.0), (12626.0, -17180.0)), (A0, B0, (12612.0, -17178.0), (12594.0, -17167.0)))])), 235.0, 240.2, terra),
             ck.cleared("Falda", FALDA, 261.4, 262.45, lambda m, d, A, g: None),
             ck.cleared("Punta", Polygon([(12677.2, -17160.8), (12678.2, -17160.8), (12678.2, -17161.8), (12677.2, -17161.8)]), 264.0, 265.0, gronda),
             ck.loose("Arredo", arredo), *TAVOLI]


def nord_step(root, report=None):
    if not bk.has(root, GROUP):
        bk.take(root, [Vitale])
        for c in (Sagrato, CottoLungo):
            c.take(root)
            c.fill(root)
        ck.cut_walls(root, PIAZZA.buffer(3.0))
        bk.clear_plants(root, [PIAZZA, CORSO])
        bk.plant(root, [(x, y, 0.0) for x, y in PLATANI[:11]], "tree_oak_sml_a", 0.9)
        bk.plant(root, [(x, y, 0.0) for x, y in PLATANI[11:]], "tree_oak_sml_b", 0.8)
    mats = lambda group, rel: list({repr(m): m for m in (*ck.materials("cotto", "granito")(group, rel), *bk.materials(group, rel))}.values())
    return kit.run_step(GROUP, BUILDINGS, textures, root, report, origin_z=236.0, near=60.0, mats=mats)
