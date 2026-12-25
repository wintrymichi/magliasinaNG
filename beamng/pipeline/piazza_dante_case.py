"""The houses round Piazza Dante at Lugano that keep the level's walls and get a new front (see piazza_dante.py): the
yellow house beside the department store, the red one with the arcade, the granite palace, the dark ornate one, the front
of Sant'Antonio Abate, the houses at the mouth of Via Pretorio, the grey office house and the white bank to the north and
the cream houses on the side street. Names are parodies. Photos: docs/lugano_foto.md.
"""
import math
import numpy as np
import shapely
from shapely.geometry import Polygon, box
from PIL import Image, ImageDraw
import case_kit as kit
import facciate as fc
import lugano_riva as lr
import piazza_dante as pd
from facciate import DEPTH, PLASTER, RUST, STONE, arch, rect
from lugano_riva import METAL, Row, even, floors, street, wrap


# ---------------------------------------------------------------- the yellow house, beside the department store
YELLOW, YT = (240, 204, 124), (232, 226, 208)


def loggia(f, z0, z1, n):
    """The open arches under the roof."""
    f.wall(z0, z1, YELLOW, PLASTER, [(arch(f.x(s), z0 + 0.5, f.L / n - 0.55, z1 - z0 - 0.95), "scura") for s in even(n)])
    f.balustrade(0.15, f.L - 0.15, z0 + 0.1, 0.85, DEPTH + 0.05, YT)
    f.band(z0 - 0.1, 0.2, 0.12, YT, 0.0, f.L)


SHOPS = ("vetrina", "tavoli", "libri", "vetrina_b", "moda", "libri", "tavoli")


def shops(n, k=0):
    """n shop windows in turn, from the k-th on."""
    return [(s, SHOPS[(i + k) % len(SHOPS)]) for i, s in enumerate(even(n))]


def yellow(kind):
    def draw(f):
        L, G = f.L, 274.45
        n = {"front": 3, "turret": 1, "via": 3, "back": 3}[kind]
        doors = [(s, L / n - 0.5, 3.0, c) for s, c in shops(n, 3)] if kind != "via" else [(s, L / n - 0.6, 3.1, c, "segment") for s, c in shops(n)]
        z = street(f, 3.9, (206, 198, 182), doors, RUST, YT, G)
        if kind == "front":
            f.awning(L / 2, G + 3.8, L - 0.4, 1.5, (52, 58, 62), 0.6, sign="minor_t")
        k = Row(1, 1.15, 0.62, 0.14, frame=0.2, cell="f_media")
        ax = even(n)
        if kind == "front":
            rows = [k._replace(hat="flat", run=(0.05, 0.95, "iron")), k._replace(iron=(1,), hat="tri"), k._replace(iron=(0, 2)), k._replace(h=0.9)]
        elif kind == "turret":
            rows = [k._replace(iron=(0,), hat="curve"), k._replace(iron=(0,), hat="flat"), k, k]
        else:
            rows = [k._replace(shut="persiana", iron=(1,)), k._replace(shut="persiana"), k._replace(shut="persiana", iron=(1,)), k._replace(shut="persiana", h=0.9)]
        top = f.z1 - (0.45 if kind == "back" else 3.0)
        floors(f, z, top, ax, rows, YELLOW, YT)
        if kind != "back":
            loggia(f, top, f.z1 - 0.4, max(2, n))
        f.quoins(z, top, YT, ((0, 1), (L, -1)), w=0.5)
        f.cornice(f.z1 - 0.4, 0.4, 0.75, YT, dentil=0.5)
    return draw


YL = [(6294.9, 1581.5), (6293.0, 1574.0), (6295.4, 1572.2), (6292.2, 1564.8), (6288.5, 1557.0)]
GIALLA = [*wrap("Gialla", YL, 273.0, 292.0, [yellow("front"), None, None, None], balconies=True),
          *wrap("Gialla", YL, 273.0, 295.6, [None, yellow("turret"), None, None], balconies=True),
          *wrap("Gialla", YL, 273.0, 292.6, [None, None, yellow("via"), None], balconies=True),
          *wrap("Gialla", YL, 273.0, 291.4, [None, None, None, yellow("back")], balconies=True)]


# ---------------------------------------------------------------- the red house with the arcade
RED, RT = (208, 104, 88), (236, 224, 200)


def red(n, rows, G=274.1, sign=None, fresco=False, corner=()):
    def draw(f):
        L = f.L
        w = L / n
        z = street(f, 4.15, (228, 214, 188), [(s, w - 0.75, 3.55, "portico", "segment") for s in even(n)], PLASTER, RT, G)
        for i in range(n + 1):                               # the feet and the heads of the pillars
            u = min(max(i * w, 0.38), L - 0.38)
            f.d.box(STONE, u - 0.42, u + 0.42, DEPTH, DEPTH + 0.07, G - 0.6, G + 0.75, (176, 168, 156), 2.0, skip=("-v",))
            f.d.box(STONE, u - 0.42, u + 0.42, DEPTH, DEPTH + 0.07, G + 2.5, G + 2.68, RT, 2.0, skip=("-v",))
        k = Row(1, 1.1, 0.6, 0.16, frame=0.19, cell="f_media", band=False)
        R = [k._replace(h=1.1, k=0.68, up=0.06, hat="flat", iron=tuple(range(0, n, 2)), bw=1.9, band=True)] + [k] * (rows - 2) + [k._replace(h=0.85, k=0.52)]
        us = floors(f, z, f.z1 - 0.4, even(n), R, RED, RT)
        if fresco:                                           # a painted sun dial between two windows
            H = (f.z1 - 0.4 - z) / (rows + 0.95 - 1)
            f.sign("meridiana", (us[0] + us[1]) / 2, z + 1.35 * H, 1.05, 1.5, mat="mp_kit_atlas")
        f.quoins(z, f.z1 - 0.4, RT, corner and [(0 if c == 0 else L, 1 if c == 0 else -1) for c in corner], w=0.6)
        if sign:
            f.awning(f.x(0.5), G + 4.0, L * 0.55, 1.3, (242, 240, 234), 0.55, sign=sign)
        f.cornice(f.z1 - 0.4, 0.4, 0.75, (216, 204, 180), dentil=0.55)
    return draw


RL = [(6298.1, 1569.7), (6306.9, 1577.2), (6314.1, 1583.4), (6318.6, 1573.4), (6326.7, 1554.5)]
ROSSA = [*wrap("Rossa", RL, 273.0, 287.3, [red(4, 3, corner=(1,)), None, None, None]),
         *wrap("Rossa", RL, 273.0, 289.7, [None, red(3, 4, sign="en", fresco=True, corner=(0, 1)), None, None]),
         *wrap("Rossa", RL, 273.0, 289.6, [None, None, red(4, 4, 273.95, corner=(0, 1)), None]),
         *wrap("Rossa", RL, 273.0, 287.9, [None, None, None, red(7, 3, 273.95)])]


# ---------------------------------------------------------------- the granite palace
GR, GT = (128, 138, 131), (158, 168, 160)


def granite(n, front):
    """Smooth slabs, wide windows set deep, a wedge of stone leaning out over each of them."""
    def draw(f):
        L, G, S, d = f.L, 273.95, "mp_kit_lastre", f.d
        w = L / n
        z = G + 4.3
        f.wall(f.z0, z, (112, 122, 116), S, [(rect(f.x(s), G + 0.1, w - 0.95, 3.0), "tavoli" if front else c) for s, c in shops(n, 3)])
        if front:
            f.sign("pepper", f.x(0.5 / n), G + 3.35, 2.1, 0.42)
        m = 5
        H = (f.z1 - 0.35 - z) / m
        holes = [(rect(f.x(s), z + i * H + 0.55, w - 0.8, 1.5), "f_gran") for i in range(m) for s in even(n)]
        f.wall(z, f.z1, GR, S, holes, v=DEPTH + 0.1)
        v = DEPTH + 0.1
        for h, _ in holes:
            a, b, c, e = h.bounds
            top = min(e + 1.0, f.z1 - 0.3)
            P = [(a, v + 0.62, e + 0.08), (c, v + 0.62, e + 0.08), (c, v + 0.02, top), (a, v + 0.02, top)]
            d.face(S, *P, (0, 0.8, 0.6), GT, 2.0)
            d.face(S, (a, v + 0.62, e - 0.06), (c, v + 0.62, e - 0.06), (c, v + 0.62, e + 0.08), (a, v + 0.62, e + 0.08), (0, 1, 0), GT, 2.0)
            d.face(S, (a, v, e - 0.06), (c, v, e - 0.06), (c, v + 0.62, e - 0.06), (a, v + 0.62, e - 0.06), (0, 0, -1), GT, 2.0)
            for x, s in ((a, -1), (c, 1)):
                d.tri(S, [d.F.W(x, v, e - 0.06), d.F.W(x, v + 0.62, e), d.F.W(x, v, top)], (*(s * d.F.T), 0), [(0, 0), (0.3, 0), (0, 0.5)], GT)
            d.box(S, a - 0.05, c + 0.05, v, v + 0.12, b - 0.14, b, GT, 2.0, skip=("-v",))
        for i in range(n + 1):                               # flat piers between the bays
            u = min(max(i * w, 0.2), L - 0.2)
            d.box(S, u - 0.2, u + 0.2, v, v + 0.16, G - 0.5, f.z1, GR, 2.0, skip=("-v",))
        f.band(f.z1 - 0.12, 0.2, 0.2, GT)
    return draw


GRANITO = wrap("Granito", [(6324.9, 1577.6), (6320.8, 1588.6), (6337.0, 1597.1)], 272.8, 293.9, [granite(4, False), granite(6, True)])


# ---------------------------------------------------------------- the dark house with the rich windows
def ornate(f):
    L, G = f.L, 274.0
    C, S = (150, 138, 122), (186, 176, 158)
    n = 9
    z = street(f, 4.3, (128, 120, 108), [(s, L / n - 0.7, 3.5, c, "segment") for s, c in shops(n, 1)], RUST, S, G)
    k = Row(1, 1.2, 0.62, 0.14, frame=0.24, cell="f_scura")
    rows = [k._replace(hat="tri", run=(0.36, 0.64, "stone")), k._replace(hat="curve", iron=(1, 7)), k._replace(hat="flat", iron=(4,)), k._replace(h=0.85, shape="arch")]
    floors(f, z, f.z1 - 0.9, even(n), rows, C, S)
    for i in (0, 3, 6, 9):
        f.pilaster(min(max(i * L / n, 0.4), L - 0.4), z, f.z1 - 0.9, 0.6, S, 0.12, S)
    f.cornice(f.z1 - 0.9, 0.9, 1.0, S, dentil=0.6)


ORNATA = [fc.building("Ornata", (6334.3, 1551.9), (6324.9, 1577.6), 272.8, 293.7, ornate)]


# ---------------------------------------------------------------- Sant'Antonio Abate
BRICK, CT = (238, 228, 212), (204, 190, 166)
MATT = "mp_kit_mattoni"


def church(front):
    """Old brick on a stone foot, giant pilasters with carved heads, a cornice on brackets; the front has its gable, the
    stone portal and the wide window over it, the sides two arched windows."""
    def draw(f):
        L, G = f.L, 273.95
        foot, top = G + 2.1, f.z1
        c = L / 2
        if front:
            door = rect(c, G + 0.25, 2.0, 3.7)
            big = shapely.union(rect(c, G + 7.0, 5.0, 0.7), fc.lunette(c, G + 7.7, 2.5))
            low, high = [(door, None)], [(door, None), (big, None)]
            f.pane(door, "portone")
            f.pane(big, "termale")
        else:
            wins = [arch(L * q, G + 6.2, 1.9, 4.4) for q in ((0.28, 0.72) if L > 15 else (0.5,))]
            low, high = [], [(w, "termale") for w in wins]
        clip = lambda hs, z0, z1: [(h.intersection(box(-99, z0, 199, z1)), k) for h, k in hs if h.bounds[1] < z1]
        f.wall(f.z0, foot, CT, "mp_kit_lastre", clip(low, G - 1, foot))
        f.wall(foot, top, BRICK, MATT, clip(high, foot, 999))
        f.band(foot - 0.25, 0.3, 0.16, CT, 0.0, L)
        f.band(G + 1.0, 0.14, 0.1, CT, 0.0, L)
        rng = np.random.default_rng(6)
        W, d = f.d.F.W, f.d
        P = [0.65, 2.15, L - 2.15, L - 0.65] if L > 9 else [0.65, L - 0.65]
        for u in P:                                          # the pilasters: brick, with leaves and a slab on top
            d.box(MATT, u - 0.48, u + 0.48, DEPTH, DEPTH + 0.18, foot + 0.3, top - 2.3, BRICK, 2.0, skip=("-v",))
            d.box(STONE, u - 0.58, u + 0.58, DEPTH, DEPTH + 0.28, foot, foot + 0.35, CT, 2.0, skip=("-v",))
            d.box(STONE, u - 0.44, u + 0.44, DEPTH, DEPTH + 0.2, top - 2.3, top - 1.15, CT, 2.0, skip=("-v",))
            for k in range(3):
                d.blob(STONE, W(u + (k - 1) * 0.34, DEPTH + 0.24, top - 1.95), (0.18, 0.12, 0.3), CT, rng, k=6)
                d.blob(STONE, W(u + (k - 1) * 0.42, DEPTH + 0.28, top - 1.45), (0.2, 0.14, 0.24), CT, rng, k=6)
            d.box(STONE, u - 0.62, u + 0.62, DEPTH, DEPTH + 0.36, top - 1.18, top - 1.0, CT, 2.0, skip=("-v",))
        f.cornice(top - 0.75, 0.75, 0.75, CT, 0.0, L, dentil=0.95)
        if not front:
            for w in wins:
                f.surround(w, CT, 0.34, 0.12, sill=0.25)
                e = w.bounds[3]
                d.box(STONE, (w.bounds[0] + w.bounds[2]) / 2 - 0.22, (w.bounds[0] + w.bounds[2]) / 2 + 0.22, DEPTH, DEPTH + 0.24, e - 0.1, e + 0.6, CT, 2.0, skip=("-v",))
            return
        f.surround(big, CT, 0.42, 0.16, sill=0.3)
        for x in (-0.95, 0.95):                              # the little temple inside the wide window
            d.box(STONE, c + x - 0.17, c + x + 0.17, fc.GLASS, DEPTH + 0.05, G + 7.0, G + 9.4, CT, 2.0, skip=("-v",))
        d.box(STONE, c - 1.25, c + 1.25, fc.GLASS, DEPTH + 0.1, G + 9.3, G + 9.5, CT, 2.0, skip=("-v",))
        d.blob(STONE, W(c, DEPTH + 0.2, G + 10.6), (0.42, 0.24, 0.6), CT, rng, k=8)
        f.surround(door, CT, 0.42, 0.22, sill=0)             # the portal with its curved pediment
        for x in (-1.55, 1.55):
            d.box(STONE, c + x - 0.26, c + x + 0.26, DEPTH, DEPTH + 0.42, G, G + 4.4, CT, 2.0, skip=("-v",))
        d.box(STONE, c - 2.0, c + 2.0, DEPTH, DEPTH + 0.62, G + 4.4, G + 4.75, CT, 2.0, skip=("-v",))
        t = np.linspace(-1, 1, 11)
        f.relief(Polygon([(c + x * 2.0, G + 4.75 + 1.0 * (1 - x * x)) for x in t]).difference(box(c - 0.5, G + 4.9, c + 0.5, G + 9)), DEPTH, DEPTH + 0.55, CT)
        d.blob(STONE, W(c, DEPTH + 0.35, G + 5.45), (0.45, 0.3, 0.6), CT, rng, k=8)
        for q in (3.95, L - 3.95):                           # the carved tablets
            f.relief(rect(q, G + 8.6, 1.0, 1.7), DEPTH, DEPTH + 0.12, CT)
            d.blob(STONE, W(q, DEPTH + 0.12, G + 10.5), (0.42, 0.14, 0.24), CT, rng, k=6)
        tip = 293.6                                          # the gable
        f.relief(Polygon([(-0.2, top), (L + 0.2, top), (c, tip)]), 0.0, DEPTH, BRICK, mat=MATT, mesh=f.m)
        for s in (-1, 1):
            a = np.array([c + s * (L / 2 + 0.8), top - 0.05])
            e = np.array([c, tip + 0.3])
            up = np.array([0.0, 0.32])
            f.relief(Polygon([a, e, e + up, a + up]), 0.0, DEPTH + 0.75, CT)
            for k in np.linspace(0.08, 0.95, 10):
                p = a + (e - a) * k
                d.box(STONE, p[0] - 0.16, p[0] + 0.16, DEPTH, DEPTH + 0.62, p[1] - 0.34, p[1] + 0.02, CT, 2.0, skip=("-v",))
        r = np.linspace(0, 2 * math.pi, 15)[:-1]
        f.relief(Polygon(np.c_[c + 0.75 * np.cos(r), top + 1.75 + 0.9 * np.sin(r)]), DEPTH, DEPTH + 0.14, CT)
        d.blob(STONE, W(c, DEPTH + 0.14, top + 1.75), (0.45, 0.16, 0.58), CT, rng, k=8)
    return draw


CHIESA = wrap("Chiesa", [(6341.2, 1594.2), (6339.3, 1599.9), (6357.1, 1605.6), (6365.6, 1579.2)], 272.8, 289.1,
              [church(False), church(True), church(False)])
CHIESA[0].ZLO = CHIESA[0].ZHI = 1e6                           # the house that abuts there keeps its walls and windows
del CHIESA[0].push_back


# ---------------------------------------------------------------- the two houses at the mouth of Via Pretorio
def munn(f):
    G, C, S = 274.0, (232, 222, 200), (206, 198, 182)
    z = street(f, 4.0, (112, 104, 96), [(0.5, f.L - 1.0, 3.0, "vetrina_b")], RUST, S, G, sign=("munn", 0.5, 2.6))
    k = Row(1, 1.15, 0.6, 0.16, frame=0.18, shut="persiana", cell="f_media")
    floors(f, z, f.z1 - 0.4, even(2), [k._replace(hat="flat", run=(0.12, 0.88, "iron")), k, k, k._replace(h=0.85)], C, S)
    f.cornice(f.z1 - 0.4, 0.4, 0.7, S, dentil=0.5)


WHITE, WT = (232, 222, 198), (214, 204, 180)


def pretorio(n, corner=False):
    def draw(f):
        L, G = f.L, 273.95
        z = street(f, 4.3, (208, 202, 190), [(s, L / n - 0.6, 3.6, c if n > 1 else "porta", "arch") for s, c in shops(n, n)], RUST, WT, G)
        k = Row(1, 1.15, 0.62, 0.14, frame=0.22, cell="f_scura")
        each, bw = tuple(range(n)), min(2.0, L / n - 0.5)
        rows = [k._replace(hat="curve", run=(0.03, 0.97, "stone") if n < 3 else (), stone=(1, 3, 5) if n > 2 else (), bw=bw),
                k._replace(hat="tri", iron=each, bw=bw), k._replace(hat="flat", iron=each, bw=bw), k._replace(h=0.8)]
        us = floors(f, z, f.z1 - 0.8, even(n), rows, WHITE, WT)
        rng = np.random.default_rng(44)
        for u in us:                                         # garlands under the cornice
            f.d.blob(STONE, f.d.F.W(u, DEPTH, f.z1 - 1.25), (0.5, 0.1, 0.2), WT, rng, k=6)
        if corner:
            f.figure(L / 2, DEPTH + 0.35, z + 0.3, 1.7)
        f.quoins(z, f.z1 - 0.8, WT, ((0, 1), (L, -1)), w=0.5)
        f.cornice(f.z1 - 0.8, 0.8, 0.9, WT, dentil=0.45)
    return draw


PRETORIO = [fc.building("Munn", (6342.2, 1613.2), (6336.0, 1612.4), 272.9, 289.1, munn),
            *wrap("Pretorio", [(6357.1, 1639.6), (6351.5, 1616.4), (6349.5, 1614.5), (6342.2, 1613.2)], 272.8, 290.6,
                  [pretorio(7), pretorio(1, True), pretorio(2)])]


# ---------------------------------------------------------------- the grey house north of the street, and the bank
PALE, RIBBON = (190, 190, 184), (92, 96, 98)


def ribbons(n, m, awn):
    """Bands of windows with their blinds between pale bands."""
    def draw(f):
        L, G = f.L, 274.85
        z = G + 4.0
        f.wall(f.z0, z, (122, 122, 118), "mp_kit_lastre", [(rect(f.x(s), G, L / n - 0.5, 3.1), c) for s, c in shops(n, n)])
        for i, s in enumerate(even(n)):
            if awn and i < awn:
                f.awning(f.x(s), G + 3.75, L / n - 0.3, 1.5, (72, 104, 148), 0.65)
        H = (f.z1 - 0.3 - z) / m
        bays = n * 2
        holes = [(rect(L / 2, z + i * H + 0.95, L - 0.5, H - 1.15), None) for i in range(m)]
        f.wall(z, f.z1, PALE, PLASTER, holes)
        for i in range(m):
            for j in range(bays):
                w = (L - 0.5) / bays
                f.d.picture("mp_kit_atlas", 0.25 + (j + 0.5) * w, 0.0, z + i * H + 0.95, w, H - 1.15, "+v", f.A, ("nastro_a", "nastro_b", "nastro_c")[(i * 5 + j * 3) % 7 % 3], off=fc.GLASS)
            for j in range(1, bays):
                f.d.box(METAL, 0.25 + j * w - 0.05, 0.25 + j * w + 0.05, fc.GLASS, DEPTH - 0.04, z + i * H + 0.95, z + (i + 1) * H - 0.2, RIBBON, skip=("-v",))
            f.band(z + i * H + 0.8, 0.15, 0.1, (212, 212, 206), 0.0, L)
        f.band(f.z1 - 0.2, 0.25, 0.12, (150, 150, 146), 0.0, L)
    return draw


def bank(n):
    def draw(f):
        L, G = f.L, 274.65
        C = (236, 236, 230)
        w = L / n
        H = (f.z1 - 0.4 - G - 4.0) / 5
        holes = [(rect(f.x(s), G, w - 0.7, 3.3), "vetrata") for s in even(n)]
        holes += [(rect(f.x(s), G + 4.0 + i * H + 0.7, w - 0.75, H - 1.0), "f_tre") for i in range(5) for s in even(n)]
        f.wall(f.z0, f.z1, C, STONE, holes, v=DEPTH + 0.06)
        if n == 3:
            f.sign("banca", f.x(0.5), G + 3.42, 3.6, 0.5, DEPTH + 0.06)
        f.band(G + 3.95, 0.16, 0.12, (206, 206, 200), 0.0, L)
        f.band(f.z1 - 0.1, 0.18, 0.3, (190, 190, 184))
    return draw


NORD = [*wrap("Nord", [(6287.9, 1637.5), (6288.9, 1620.5), (6277.7, 1619.7)], 273.2, 297.2, [ribbons(5, 6, 0), ribbons(3, 6, 3)]),
        fc.building("Nord2a", (6277.6, 1621.4), (6269.9, 1621.05), 273.3, 297.2, ribbons(2, 6, 2)),
        fc.building("Nord2b", (6269.9, 1621.05), (6264.3, 1620.8), 273.3, 293.5, ribbons(2, 5, 0)),
        *wrap("Banca", [(6295.4, 1649.9), (6296.1, 1638.1), (6287.9, 1637.5)], 273.0, 294.1, [bank(4), bank(3)])]


# ---------------------------------------------------------------- the cream houses across the side street
def cream(k, col, trim, shut, n=4):
    def draw(f):
        L, G = f.L, 274.6
        z = street(f, 4.0, (200, 190, 172), [(s, L / n - 0.6, 3.1, c) for s, c in shops(n, 2 + 3 * k)], RUST, trim, G)
        r = Row(1, 1.1, 0.6, 0.16, frame=0.17, shut=shut, cell="f_media")
        rows = [r._replace(hat="flat", iron=(1, 2)), r._replace(iron=(k, 3 - k)), r, r._replace(h=0.85)]
        floors(f, z, f.z1 - 0.4, even(n), rows, col, trim)
        if k:
            f.awning(f.x(0.5), G + 3.75, L * 0.5, 1.4, (150, 44, 44), 0.6, sign="pasticceria")
        f.cornice(f.z1 - 0.4, 0.4, 0.75, trim, dentil=0.6)
    return draw


CREMA = [fc.building("Crema1", (6303.0, 1636.7), (6303.7, 1626.2), 273.0, 289.4, cream(0, (238, 224, 190), (222, 212, 190), "persiana")),
         fc.building("Crema2", (6302.4, 1648.9), (6303.0, 1636.7), 273.0, 289.4, cream(1, (230, 206, 172), (218, 206, 186), "persiana_grigia"))]

FACADES = (*GIALLA, *ROSSA, *GRANITO, *ORNATA, *CHIESA, *PRETORIO, *NORD, *CREMA)


# ---------------------------------------------------------------- pictures
def ribbon(w, h, rng, blind):
    """A pane of the band windows, its blind let down by the share `blind`."""
    im = pd.pane(w, h, (96, 116, 124), (52, 62, 68), rng, (80, 84, 86))
    d = ImageDraw.Draw(im)
    for y in range(3, int(h * blind), 5):
        d.rectangle([3, y, w - 4, y + 3], fill=(206, 204, 196))
    return im


def thermal(w, h, rng):
    im = pd.pane(w, h, (120, 136, 146), (70, 82, 90), rng, (90, 84, 76))
    d = ImageDraw.Draw(im)
    for x in (0.33, 0.67):
        d.rectangle([w * x - 5, 0, w * x + 5, h], fill=(206, 194, 172))
    for x in range(0, w, 18):
        d.line([(x, 0), (x, h)], fill=(74, 78, 80), width=1)
    for y in range(0, h, 18):
        d.line([(0, y), (w, y)], fill=(74, 78, 80), width=1)
    return im


def sundial(w=130, h=186):
    """The painting on the red house, drawn anew as a sun dial."""
    im = Image.new("RGBA", (w, h), (232, 214, 172, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([5, 5, w - 6, h - 6], outline=(150, 92, 60), width=4)
    c = (w / 2, 56)
    d.ellipse([c[0] - 16, 40, c[0] + 16, 72], fill=(226, 158, 52))
    for k in range(12):
        a = math.pi * k / 6
        d.line([(c[0] + 20 * math.cos(a), 56 + 20 * math.sin(a)), (c[0] + 29 * math.cos(a), 56 + 29 * math.sin(a))], fill=(226, 158, 52), width=4)
    for k in range(9):
        a = math.pi * (0.1 + 0.1 * k)
        d.line([(c[0] + 36 * math.cos(a), 56 + 36 * math.sin(a)), (c[0] + 105 * math.cos(a) * 0.5, 56 + 105 * math.sin(a))], fill=(120, 74, 54), width=2)
    d.rectangle([5, 5, w - 6, h - 6], outline=(150, 92, 60), width=4)
    return im


def pictures(A, rng):
    lr.cells(A, rng)
    for k in ("tavoli", "libri", "moda"):
        A.put(k, pd.shop_dark(300, 330, rng, k))
    A.put("portico", lr.dark(300, 330, rng))
    A.put("persiana", fc.louvre(60, 230, (86, 112, 84)))
    A.put("persiana_grigia", fc.louvre(60, 230, (142, 142, 136)))
    for k, b in (("a", 0.12), ("b", 0.55), ("c", 0.95)):
        A.put("nastro_" + k, ribbon(170, 180, rng, b))
    A.put("f_tre", pd.triple(270, 172, rng))
    A.put("vetrata", kit.curtain_cell(280, 300, rng, frame=(70, 72, 74), mull=3, trans=0.22, base=(56, 62, 64), sky=34, inside=kit.office_inside))
    A.put("f_gran", pd.triple(300, 160, rng, frame=(70, 78, 76), glass=((112, 134, 138), (46, 58, 60))))
    A.put("portone", fc.panel_door(190, 340, (104, 74, 50)))
    A.put("termale", thermal(340, 170, rng))
    A.put("meridiana", sundial())
    T = lr.text
    T(A, "minor_t", "MINOR", 340, 34, (240, 240, 238), 28, sp=4)
    T(A, "en", "E&N", 160, 34, (200, 36, 40), 30)
    T(A, "pepper", "PEPPER", 320, 66, (196, 40, 44), 56)
    T(A, "munn", "MUNN", 320, 66, (238, 232, 216), 54, kit.SERIF, sp=6)
    T(A, "banca", "BANCA DEL CERVESIO", 440, 60, (62, 78, 92), 42)
    T(A, "pasticceria", "PASTICCERIA DANTINO", 380, 34, (244, 236, 222), 26, kit.SERIF)


def textures():
    rng = np.random.default_rng(1321)
    return pd.files(rng), pd.packed(rng, pictures)


def case_step(root, report=None):
    return kit.run_step("piazza_dante_case", FACADES, textures, root, report, origin_z=pd.G, near=60.0, mats=pd.materials)
