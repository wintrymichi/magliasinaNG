"""Piazza Luini and the Riva Vela at Lugano by hand from free photos (2026-12-25): the hotel with the dome and the brown
house with the rounded corner opposite the LAC, then every house of the lake road up to Piazza Rezzonico.

From the photos (docs/lugano_foto.md): the yellow hotel with dark red shutters and a lead dome on its round corner; the
house of brown stone and red brick, balconies bent round its corner, dark eaves; the long grey palace with white balconies;
the pale house with red shutters; round Piazza Battaglini the ochre palace on a glazed stone base and the orange one; the
beige house with battlements; the yellow tower house with an open loggia under wide eaves; the flats of the sixties with
rows of pale green glass; the new house of beige stone; the ochre hotel at the landing stage. Company names are parodies.
"""
import numpy as np
from PIL import Image, ImageDraw
import case_kit as kit
import facciate as fc
import lugano_riva as lr
from facciate import DEPTH, PLASTER, RUST, STONE, arch, rect
from lugano_riva import METAL, Row, bow, eaves, even, floors, street, turret, wrap

WHITE = (234, 232, 224)
# ---------------------------------------------------------------- the hotel with the dome, Piazza Luini
HOTEL, HTRIM = (250, 204, 130), (236, 234, 226)
H_ROWS = [Row(shut="persiana_rossa", cell="f_blu"), Row(shut="persiana_rossa", cell="f_blu"), Row(shut="persiana_rossa", cell="f_blu"),
          Row(shut="persiana_rossa", cell="f_blu"), Row(h=0.95, shut="persiana_rossa", cell="f_blu")]


def hotel_long(f):
    G = 273.0
    z = street(f, 4.2, (214, 210, 200), [(s, 2.0, 3.0, "vetrina") for s in even(8)], PLASTER, HTRIM, G, (112, 40, 38), ("hotel_basso", 0.3, 7.0))
    ax = even(8)
    rows = [H_ROWS[0]._replace(run=(0.02, 0.98, "stone")), *[r._replace(stone=(1, 2, 4, 6), bw=2.3) for r in H_ROWS[1:4]], H_ROWS[4]]
    floors(f, z, f.z1 - 0.5, ax, rows, HOTEL, HTRIM)
    f.cornice(f.z1 - 0.5, 0.5, 0.9, HTRIM, dentil=0.7)
    f.d.box(METAL, 1.5, f.L - 4.5, -0.2, -0.1, f.z1 + 0.35, f.z1 + 0.45, (90, 92, 94))
    f.sign("hotel", f.L * 0.47, f.z1 + 0.45, 17.0, 1.7, -0.2)
    for u in np.linspace(2, f.L - 5, 7):
        f.d.tube(METAL, [f.d.F.W(u, -0.25, f.z1 - 0.2), f.d.F.W(u, -0.25, f.z1 + 2.0)], 0.04, (90, 92, 94), k=4)


def hotel_corner(f):
    z = street(f, 4.2, (214, 210, 200), [(0.5, 1.7, 3.0, "vetrina")], PLASTER, None, 273.0, (112, 40, 38)) + 0.3
    f.band(z - 0.3, 0.3, 0.2, HTRIM)
    floors(f, z, f.z1, [0.5], [r._replace(w=1.5, shut=None, cell="f_rossa") for r in H_ROWS[:4]], HOTEL, HTRIM)


def hotel_side(f):
    z = street(f, 4.2, (214, 210, 200), [(s, 1.6, 2.8, "vetrina") for s in even(3)], PLASTER, HTRIM, 273.0)
    floors(f, z, f.z1 - 0.5, even(3), [r._replace(stone=(1,)) for r in H_ROWS], HOTEL, HTRIM)
    f.cornice(f.z1 - 0.5, 0.5, 0.9, HTRIM, dentil=0.7)


ARC_H = [(6190.42, 1060.6), (6189.2, 1057.8), (6186.8, 1056.55), (6184.1, 1056.75)]
HZ = [277.5 + (293.3 - 277.5) / 4 * (i + 0.2) for i in range(4)]

# ---------------------------------------------------------------- the brown house with the round corner, Via Nassa 31
BROWN, BTRIM, BRICK = (206, 178, 132), (190, 164, 122), (172, 100, 72)


def _brown_rows(c=False, stone=()):
    w = 1.7 if c else 1.1
    return [Row(1.0, w, 0.62, 0.16, "arch", "f_scura", 0.24, panel=None if c else BRICK),
            Row(1.0, w, 0.6, 0.16, "arch" if c else "rect", "f_scura", 0.24, hat=None if c else "flat", panel=None if c else BRICK),
            Row(0.95, 1.2 if c else 1.0, 0.6, 0.12, "arch", "f_scura", 0.2),
            Row(0.95, 1.3 if c else 1.0, 0.6, 0.12, "rect", "f_blu", 0.18),
            Row(0.4, 0.9, 0.5, 0.25, "rect", "f_piccola", 0.08, sill=0, band=False)]


def brown(n, signs):
    def draw(f):
        G = 272.4
        n0 = max(1, int(f.L / 2.9))
        z = street(f, 4.6, (196, 186, 164), [(s, f.L / n0 - 0.95, 3.4, "vetrina_b") for s in even(n0)], RUST, None, G)
        for s in np.arange(n0 + 1) / n0:
            u = min(max(f.x(s), 0.3), f.L - 0.3)
            f.d.box(STONE, u - 0.27, u + 0.27, DEPTH, DEPTH + 0.14, G, G + 3.5, (188, 180, 160), 2.0, skip=("-v",))
        f.band(z - 0.15, 0.95, 0.18, (222, 204, 164))
        for i in range(int(f.L / 0.55)):                     # the pierced parapet over the shops
            f.d.box(STONE, i * 0.55 + 0.15, i * 0.55 + 0.42, DEPTH + 0.17, DEPTH + 0.2, z + 0.05, z + 0.6, BTRIM, skip=("-v",))
        for name, s, w in signs:
            f.sign(name, f.x(s), z - 0.78, w, 0.45, DEPTH + 1.55)
        floors(f, z + 0.8, f.z1 - 0.2, even(n), _brown_rows(n == 1), BROWN, BTRIM)
    return draw


ARC_B = [(6219.42, 1075.6), (6218.95, 1072.4), (6216.7, 1070.75), (6214.4, 1070.53)]
BROWN_LINE = [(6219.58, 1085.47), *ARC_B, (6202.03, 1070.67)]
BZ = lambda i: 277.8 + (293.8 - 277.8) / 4.3 * i
# ---------------------------------------------------------------- the long grey palace
GREY, GTRIM = (150, 156, 156), (222, 220, 212)


def grey(f):
    L, G = f.L, 272.2
    n = 11
    z = street(f, 4.8, (212, 208, 198), [(s, 2.15, 3.6, "vetrina_b" if i % 4 == 3 else "vetrina_c") for i, s in enumerate(even(n))], RUST, GTRIM, G)
    f.sign("vittone", f.x(0.5), G + 3.85, 4.4, 0.5)
    ax = even(n)
    rows = [Row(1.0, 1.25, 0.6, 0.14, stone=(0, 1, 3, 5, 7, 9, 10), bw=2.3, frame=0.22, hat="flat", cell="f_scura"),
            Row(1.05, 1.2, 0.62, 0.14, "arch", stone=(0, 3, 5, 7, 10), bw=2.3, frame=0.24, cell="f_scura"),
            Row(0.95, 1.15, 0.6, 0.16, stone=(1, 5, 9), hat="flat", frame=0.2, cell="f_scura"),
            Row(0.9, 1.15, 0.58, 0.16, stone=(0, 3, 7, 10), frame=0.2, cell="f_scura")]
    floors(f, z, f.z1 - 0.6, ax, rows, GREY, GTRIM)
    for s in (0.0, 2 / n, 9 / n, 1.0):                       # the white strips of blocks between the wings
        u = f.x(s)
        f.quoins(z, f.z1 - 0.7, GTRIM, ((min(u, L - 0.01), -1),) if s == 0 else ((u, 1),) if s == 1 else ((u, 1), (u, -1)), w=0.75)
    f.cornice(f.z1 - 0.6, 0.6, 0.8, GTRIM, dentil=0.6)


def grey_attic(f):
    floors(f, f.z0, f.z1 - 0.4, even(7), [Row(1, 1.2, 0.55, 0.2, cell="f_scura", frame=0.18)], GREY, GTRIM)
    f.cornice(f.z1 - 0.4, 0.4, 0.6, GTRIM)


# ---------------------------------------------------------------- the pale house with red shutters
def pale(n, balconies, awn):
    P, S = (226, 206, 178), (214, 200, 176)
    def draw(f):
        G = 272.3
        z = street(f, 4.2, (206, 196, 178), [(s, f.L / n - 1.1, 3.1, "vetrina") for s in even(n)], RUST, S, G)
        for s in awn:
            f.awning(f.x(s), G + 3.6, f.L / n - 0.7, 1.3, (232, 230, 222), 0.6)
        rows = [Row(1, 1.15, shut="persiana_rossa", frame=0.14), Row(1.05, 1.15, 0.6, 0.17, "arch", shut=None, frame=0.24, stone=balconies, bw=2.2),
                Row(1, 1.15, shut="persiana_rossa", frame=0.14, hat="flat", iron=balconies), Row(0.95, 1.1, shut="persiana_rossa", frame=0.14)]
        floors(f, z, f.z1 - 1.0, even(n), rows, P, S)
        for i in range(int((f.z1 - z - 1.5) / 1.4)):         # the plaster is drawn in broad bands
            f.band(z + 0.6 + i * 1.4, 0.06, 0.015, (204, 180, 150), 0.0, f.L)
        f.cornice(f.z1 - 1.0, 0.6, 0.8, S, dentil=0.6)
        lr_parapet(f, f.z1 - 0.4, S)
    return draw


def lr_parapet(f, z, col):
    f.d.box(STONE, 0, f.L, 0.0, DEPTH, z, z + 0.75, col, 2.0)
    for u in np.linspace(0.4, f.L - 0.4, max(2, int(f.L / 4))):
        f.d.box(STONE, u - 0.3, u + 0.3, -0.1, DEPTH + 0.1, z, z + 1.0, col, 2.0)
        f.d.blob(STONE, f.d.F.W(u, 0.1, z + 1.35), (0.28, 0.28, 0.4), col, np.random.default_rng(2), k=6)


# ---------------------------------------------------------------- Piazza Battaglini
OCHRE, OTRIM = (232, 190, 112), (212, 204, 188)


def ochre(n):
    def draw(f):
        G = 272.3
        z = street(f, 4.3, (204, 200, 190), [(s, f.L / n - 0.9, 3.3, "vetrina_b") for s in even(n)], RUST, OTRIM, G)
        f.sign("bucherone", f.x(0.5), G + 3.5, 3.6, 0.5)
        n2 = n * 2
        rows = [Row(1, f.L / n2 - 0.4, 0.68, 0.12, cell="f_blu", frame=0.12, sill=0)]
        floors(f, z, z + 3.2, even(n2), rows, (206, 202, 192), OTRIM)
        rows = [Row(1, 1.2, 0.62, 0.14, hat="tri", frame=0.2, run=(0.0, 1.0, "stone")), Row(1, 1.2, 0.62, 0.14, hat="flat", frame=0.2, stone=tuple(range(0, n, 2)), bw=2.4),
                Row(0.9, 1.15, 0.6, 0.16, frame=0.18)]
        floors(f, z + 3.2, f.z1 - 0.6, even(n), rows, OCHRE, OTRIM)
        f.cornice(f.z1 - 0.6, 0.6, 1.0, OTRIM, dentil=0.6)
    return draw


def ochre_attic(f):
    floors(f, f.z0, f.z1 - 0.3, even(5), [Row(1, 1.5, 0.6, 0.12, cell="f_blu", frame=0.1)], OCHRE, OTRIM)
    f.cornice(f.z1 - 0.3, 0.3, 0.7, OTRIM)


MODERN_LINE = [(6231.71, 1197.48), (6229.72, 1184.16), (6213.16, 1186.68)]

# ---------------------------------------------------------------- the orange house with the veranda
ORANGE = (240, 150, 46)


def orange(n, front):
    S = (214, 208, 194)
    def draw(f):
        L, G = f.L, 272.2
        z = street(f, 4.0, (202, 198, 188), [(s, L / n - 0.8, 3.0, "vetrina") for s in even(n)], RUST, S, G)
        ax = even(n)
        rows = [Row(1, 1.2, 0.6, 0.16, stone=(1, 3, 5) if front else (), bw=2.4, hat="flat", frame=0.2),
                Row(1.05, 1.2, 0.6, 0.16, stone=(3,) if front else (), run=(0.44, 0.84, "stone") if front else (), hat="tri", frame=0.2),
                Row(0.95, 1.15, 0.6, 0.18, stone=(1, 5) if front else (), hat="flat", frame=0.18)]
        top = f.z1 - 2.1
        floors(f, z, top, ax, rows, ORANGE, S)
        f.quoins(z, top, S, ((0, 1), (L, -1)), w=0.7)
        f.band(top, 0.25, 0.14, S)                           # the open row of windows under the eaves
        m = n * 2
        f.wall(top, f.z1, (222, 208, 180), PLASTER, [(rect(f.x(s), top + 0.45, L / m - 0.45, 1.3), "f_scura") for s in even(m)])
        eaves(f, f.z1 - 0.1, 0.9, 0.14, (122, 102, 84), (150, 126, 100))
        if not front:
            return
        f.sign("farmacia", f.x(0.14), G + 3.32, 3.0, 0.6)
        f.d.box(METAL, f.x(0.14) - 0.6, f.x(0.14) + 0.6, DEPTH, DEPTH + 0.9, G + 2.6, G + 3.2, (30, 120, 84), 2.0)
        for s in (0.36, 0.5):
            f.awning(f.x(s), G + 3.6, 3.0, 1.6, (44, 44, 46), 0.8)
        a, b, v = f.x(0.98), f.x(0.58), DEPTH + 2.3          # the dark glass veranda of the snack bar on the pavement
        f.m.box(METAL, a, b, 0.0, v, G - 0.6, G + 0.35, (38, 40, 42), 2.0)
        f.m.box(METAL, a - 0.12, b + 0.12, 0.0, v + 0.15, G + 2.95, G + 3.35, (38, 40, 42), 2.0)
        k = 5
        w = (b - a) / k
        for i in range(k):
            f.d.picture("mp_kit_atlas", a + (i + 0.5) * w, v - 0.05, G + 0.35, w, 2.6, "+v", f.A, "veranda", off=0.0)
        for i in range(k + 1):
            u = min(max(a + i * w, a + 0.05), b - 0.05)
            f.m.box(METAL, u - 0.05, u + 0.05, v - 0.12, v, G + 0.35, G + 2.95, (30, 32, 34))
        for u, s in ((a, "-u"), (b, "+u")):
            f.d.picture("mp_kit_atlas", u, v / 2, G + 0.35, v, 2.6, s, f.A, "veranda", off=-0.05)
        f.sign("snack", (a + b) / 2, G + 0.6, 2.6, 0.34, v)
    return draw


# ---------------------------------------------------------------- the house with battlements and its shop strip
def battlements(f):
    C, S = (228, 212, 180), (212, 198, 170)
    rows = [Row(1, 1.05, 0.56, 0.2, shut="persiana_beige", frame=0.12), Row(1, 1.05, 0.56, 0.2, shut="persiana_beige", frame=0.12, iron=(2,)),
            Row(1, 1.05, 0.56, 0.2, shut="persiana_beige", frame=0.12), Row(0.85, 1.0, 0.56, 0.2, shut="persiana_beige", frame=0.12)]
    floors(f, f.z0, f.z1 - 0.3, even(5), rows, C, S)
    f.cornice(f.z1 - 0.3, 0.3, 0.35, S)
    f.d.box(STONE, 0, f.L, 0.0, DEPTH, f.z1, f.z1 + 0.6, C, 2.0)
    n = 9
    for i in range(n):
        u = f.L * (i + 0.5) / n
        f.d.box(STONE, u - 0.5, u + 0.5, 0.0, DEPTH + 0.04, f.z1 + 0.6, f.z1 + 1.35, C, 2.0)
        f.d.box(STONE, u - 0.58, u + 0.58, -0.05, DEPTH + 0.1, f.z1 + 1.35, f.z1 + 1.5, S, 2.0)


def shop_strip(n, sign, awn):
    """The low row of shops built on before the houses: dark fascia, glass, sun blinds."""
    def draw(f):
        L, G = f.L, 272.2
        w = L / n
        f.wall(f.z0, f.z1 - 0.75, (66, 68, 70), PLASTER, [(rect(f.x(s), G + 0.15, w - 0.25, f.z1 - 1.05 - G), "vetrina_b") for s in even(n)])
        f.m.box(METAL, -0.05, L + 0.05, 0.0, DEPTH + 0.5, f.z1 - 0.75, f.z1 + 0.05, (50, 54, 58), 2.0)
        for name, s, wd in sign:
            f.sign(name, f.x(s), f.z1 - 0.65, wd, 0.6, DEPTH + 0.5)
        for s in even(n):
            f.awning(f.x(s), f.z1 - 0.8, w - 0.15, 1.6, awn, 0.75)
    return draw


# ---------------------------------------------------------------- the yellow house with the loggia, Via Nassa 17
YEL, YT = (250, 200, 126), (226, 220, 204)


def loggia_house(n, z_low, only_top=False):
    def draw(f):
        L, T = f.L, f.z1
        top = 292.6
        ax = even(n, 0.02, 0.98)
        if not only_top:
            rows = [Row(1.05, 1.15, 0.6, 0.16, hat="tri", frame=0.22, run=(0.04, 0.96, "iron") if n > 2 else (), cell="f_scura"),
                    Row(1, 1.15, 0.6, 0.16, hat="curve", frame=0.22, stone=((n - 1) // 2,), bw=2.6, cell="f_scura"),
                    Row(1, 1.15, 0.6, 0.16, hat="flat", frame=0.2, iron=(0, n - 1), bw=1.7, cell="f_scura"),
                    Row(0.95, 1.1, 0.6, 0.16, frame=0.2, iron=(1,), bw=1.7, cell="f_scura")]
            floors(f, z_low, top - 0.7, ax, rows, YEL, YT)
            f.quoins(z_low, top - 0.8, YT, ((0, 1), (L, -1)), w=0.6)
            f.cornice(top - 0.7, 0.7, 0.6, YT, dentil=0.42)
        else:
            f.cornice(f.z0, top - f.z0, 0.5, YT)
        m = max(3, int(round(L / 2.9)))                      # the open loggia: arches on posts, a balustrade
        w = L / m
        f.wall(top, T - 0.4, (240, 200, 130), PLASTER, [(arch(f.x(s), top + 0.3, w - 0.75, T - top - 1.1), "loggia") for s in even(m)])
        for i in range(m + 1):
            u = min(max(i * w, 0.3), L - 0.3)
            f.d.box(STONE, u - 0.26, u + 0.26, DEPTH, DEPTH + 0.12, top, T - 1.6, YT, 2.0, skip=("-v",))
        f.balustrade(0.4, L - 0.4, top, 0.85, DEPTH + 0.2, YT, step=0.34)
        f.band(T - 1.65, 0.16, 0.1, YT)
        eaves(f, T - 0.4, 1.7, 0.22, (150, 112, 72), (232, 190, 110))
    return draw


TOWER_LINE = [(6235.52, 1257.74), (6245.96, 1254.28), (6241.35, 1240.32), (6230.61, 1243.67)]

# ---------------------------------------------------------------- the flats with the green glass
def flats(f):
    L, G, T = f.L, 272.2, f.z1
    z0 = G + 3.9
    n = 7
    w = L / n
    f.wall(f.z0, z0 - 0.35, (208, 210, 206), PLASTER, [(rect(f.x(s), G + 0.1, w - 0.5, 3.1), "veranda") for s in even(n)])
    H = (T - 0.3 - z0) / 6
    f.wall(z0 - 0.35, T, (226, 230, 226), PLASTER,
           [(rect(f.x(s), z0 + i * H + 0.12, w - 0.3, H - 0.5), ("tapparella", "vetrata")[(i * 3 + k * 5) % 4 == 0]) for i in range(6) for k, s in enumerate(even(n))])
    v = DEPTH + 1.05
    for i in range(7):
        z = z0 + i * H
        f.d.box(STONE, 0.0, L, DEPTH, v, z - 0.22, z, (236, 238, 234), 2.0, skip=("-v",))
        if i < 6:
            for k in range(n):
                f.d.box(METAL, k * w + 0.06, (k + 1) * w - 0.06, v - 0.06, v - 0.02, z + 0.08, z + 0.98, (164, 208, 196))
            f.d.box(METAL, 0.0, L, v - 0.08, v, z + 0.98, z + 1.03, (206, 212, 210))
    for u in (0.08, *[k * w for k in range(2, n, 2)], L - 0.08):
        f.d.box(STONE, u - 0.08, u + 0.08, v - 0.2, v, G - 0.4, T, (236, 238, 234), 2.0)
    f.d.box(STONE, 0.1, L - 0.1, DEPTH, v + 0.7, z0 - 0.9, z0 - 0.75, (70, 74, 76), 2.0)
    f.sign("lungolago", f.x(0.3), z0 - 0.72, 4.0, 0.45, v + 0.1)


def flats_side(f):
    f.wall(f.z0, 276.0, (150, 150, 146), PLASTER, [(rect(f.x(0.25), 272.3, 2.4, 2.8), "vetrina")])
    f.wall(276.0, f.z1, (204, 112, 78), PLASTER, [(rect(f.x(0.75), 276.6 + i * 2.75, 0.9, 1.3), "f_piccola") for i in range(6)])
    f.band(f.z1 - 0.25, 0.25, 0.2, (236, 238, 234))


# ---------------------------------------------------------------- the new house of beige stone
def new_stone(n, m=5):
    C = (216, 204, 182)
    def draw(f):
        L, G, T = f.L, 272.3, f.z1
        w = L / n
        z0 = G + 3.8
        H = (T - 0.6 - z0) / m
        f.wall(f.z0, z0, C, PLASTER, [(rect(f.x(s), G, w - 0.7, 3.2), "vetrata") for s in even(n)])
        f.wall(z0, T, C, STONE, [(rect(f.x(s), z0 + i * H + 0.35, w - 0.95, H - 0.75), "vetrata") for i in range(m) for s in even(n)])
        for i in range(m):
            f.band(z0 + i * H - 0.1, 0.3, 0.06, (224, 214, 194))
            for s in even(n):
                f.d.box(METAL, f.x(s) - w / 2 + 0.5, f.x(s) + w / 2 - 0.5, 0.2, 0.24, z0 + i * H + 0.35, z0 + i * H + 1.2, (150, 170, 172))
        f.band(T - 0.3, 0.3, 0.12, (196, 186, 166))
    return draw


# ---------------------------------------------------------------- the ochre hotel at the landing stage
WALT, WT = (248, 196, 110), (226, 222, 208)


def ochre_hotel(n, glazed, sign=None, passage=None, sloping=False):
    def draw(f):
        L, G, T = f.L, 272.3, f.z1
        w = L / n
        doors = [(s, w - 0.8, 3.0, "vetrina") for s in even(n)]
        if passage is not None:
            doors[passage] = (even(n)[passage], 2.7, 3.4, "scura", "segment")
        z = street(f, 4.0, (238, 214, 150), doors, PLASTER, WT, G)
        k = Row(1, w - 0.5 if glazed else 1.15, 0.6 if glazed else 0.58, 0.2, cell="tenda_righe" if glazed else "f_blu", frame=0.1 if glazed else 0.16, sill=0.08)
        rows = [k, Row(1, 1.15, 0.6, 0.16, cell="f_blu", iron=tuple(range(0, n, 2)), bw=2.1, hat="flat"),
                Row(1, 1.15, 0.58, 0.18, cell="f_blu", iron=tuple(range(1, n, 2)), bw=2.1), Row(0.95, 1.1, 0.56, 0.2, cell="f_blu")]
        top = T - 1.9
        floors(f, z, top, even(n), rows, WALT, WT)
        for u in (0.35, L - 0.35):
            f.d.box(STONE, u - 0.35, u + 0.35, DEPTH, DEPTH + 0.06, z, top, (218, 214, 204), 2.0, skip=("-v",))
        f.d.box(STONE, 0, L, DEPTH, DEPTH + 0.8, top - 0.25, top, WT, 2.0, skip=("-v",))
        nb = max(1, int(L / 1.2))
        for i in range(nb):                                  # the terrace under the white eaves
            f.sheet((i * L / nb, DEPTH + 0.74), ((i + 1) * L / nb, DEPTH + 0.74), top, top + 0.95, f.A.cells["ferro"])
        f.wall(top, T, WALT, PLASTER, [(rect(f.x(s), top + 0.15, 1.3, 1.45), "f_scura") for s in even(n)])
        eaves(f, T - 0.1, 1.15, 0.2, (232, 230, 220))
        if glazed:
            f.awning(L / 2, G + 3.7, L - 0.5, 2.0, (168, 36, 38), 0.8, sign="ristorante")
        else:
            f.awning(f.x(0.75), G + 3.5, w - 0.4, 1.3, (228, 224, 208), 0.6)
        if sign:
            f.d.box(METAL, L / 2 - 6.4, L / 2 + 6.4, -0.6, -0.5, T + 0.5, T + 2.0, (52, 54, 58))
            f.sign(sign, L / 2, T + 0.62, 12.0, 1.25, -0.5)
    return draw


def flag(f):
    d, u = f.d, f.L * 0.5
    a, b = d.F.W(u, DEPTH, 281.0), d.F.W(u, DEPTH + 2.4, 283.2)
    d.tube(METAL, [a, b], 0.035, (230, 230, 226), k=5)
    P = [d.F.W(u, DEPTH + 0.9, 280.0), d.F.W(u, DEPTH + 2.3, 280.9), d.F.W(u, DEPTH + 2.3, 283.1), d.F.W(u, DEPTH + 0.9, 281.8)]
    d.quad("mp_kit_cloth", P, (*d.F.T, 0), f.A.uv("svizzera"), (255, 255, 255))


def hotel_mid(f):
    ochre_hotel(3, True)(f)
    flag(f)


def plain_side(f):
    ochre_hotel(max(2, int(f.L / 3.6)), False)(f)


B = fc.building
FACADES = (
    *wrap("Internazionale", [(6193.17, 1089.12), *ARC_H], 270.4, 296.3, [hotel_long, None, None, None]),
    *wrap("InternazionaleAngolo", ARC_H, 270.4, 293.3, [hotel_corner] * 3),
    B("InternazionaleFunicolare", ARC_H[-1], (6173.42, 1057.91), 271.0, 296.7, hotel_side),
    bow("InternazionaleBalconi", ARC_H, [(z - 0.03, 0.2, 0.8, HTRIM, "stone") for z in HZ] + [(293.4, 0.35, 0.7, HTRIM, None)]),
    turret("InternazionaleCupola", (6186.4, 1060.8), [(2.85, 293.3, 300.7, 12, HOTEL, "f_rossa", 0.95, 2.1)], (3.05, 300.7, 3.5, (132, 142, 142))),
    *wrap("Bruna", BROWN_LINE, 269.6, 294.0,
          [brown(3, [("vittone_o", 0.5, 3.0)]), brown(1, []), brown(1, [("santanna", 0.5, 2.6)]), brown(1, []), brown(4, [("vittone_o", 0.3, 3.0)])]),
    bow("BrunaBalconi", BROWN_LINE[1:5], [(BZ(z), 0.22, 1.0, BTRIM, "iron") for z in (2.12, 3.08)]),
    bow("BrunaTettoia", BROWN_LINE, [(276.35, 0.1, 1.5, (46, 52, 52), None), (276.75, 0.5, 1.45, (46, 52, 52), None)][:1]
        + [(294.2, 0.2, 1.5, (84, 66, 54), None)]),
    B("Grigio", (6224.33, 1119.01), (6222.07, 1085.48), 269.5, 294.2, grey),
    B("GrigioAttico", (6223.87, 1113.34), (6222.46, 1092.29), 294.3, 298.4, grey_attic),
    *wrap("Chiara", [(6204.02, 1138.61), (6225.48, 1136.51), (6224.61, 1123.51)], 269.5, 294.2,
          [pale(6, (1, 4), (0.25, 0.42, 0.58, 0.75)), pale(4, (0, 3), (0.12, 0.88))], keep_above=0.5),
    *wrap("Ocra", MODERN_LINE, 269.6, 291.0, [ochre(4), ochre(5)]),
    B("OcraAttico", (6226.80, 1184.60), (6213.16, 1186.68), 291.0, 294.4, ochre_attic),
    bow("OcraTettoia", MODERN_LINE, [(276.75, 0.12, 1.9, (74, 92, 92), None)]),
    *wrap("Arancio", [(6217.57, 1226.77), (6236.86, 1220.32), (6231.71, 1197.48)], 269.7, 288.7, [orange(5, False), orange(7, True)]),
    B("Merli", (6238.24, 1238.84), (6234.02, 1224.39), 276.0, 289.9, battlements, -2.0),
    B("MerliNegozi", (6242.02, 1237.60), (6237.57, 1223.19), 269.6, 276.0, shop_strip(5, [("benettone", 0.2, 3.6)], (70, 72, 74))),
    *wrap("Loggia", TOWER_LINE[:3], 276.6, 298.0, [loggia_house(3, 276.6), loggia_house(4, 276.6)], keep_above=-0.5),
    B("LoggiaSud", TOWER_LINE[2], TOWER_LINE[3], 292.1, 298.0, loggia_house(3, 0, True), -0.5),
    B("LoggiaNegozi", (6246.17, 1252.73), (6242.65, 1241.24), 269.6, 276.6,
      shop_strip(4, [("profumeria", 0.2, 3.2), ("douglone", 0.5, 2.6), ("profumeria", 0.8, 3.2)], (58, 58, 60))),
    *wrap("Verde", [(6229.40, 1292.51), (6255.21, 1285.58), (6246.20, 1256.64)], 269.5, 292.6, [flats_side, flats]),
    *wrap("Pietra", [(6244.28, 1320.98), (6265.6, 1314.7), (6257.75, 1289.14), (6237.79, 1294.79)], 269.7, 292.6,
          [new_stone(6), new_stone(7), new_stone(5)]),
    *wrap("Waltero", [(6280.08, 1364.77), (6287.65, 1361.02), (6280.36, 1345.54)], 269.6, 291.1, [plain_side, ochre_hotel(5, False, passage=0)]),
    B("WalteroMezzo", (6281.07, 1344.14), (6276.85, 1335.34), 269.6, 291.1, hotel_mid),
    *wrap("WalteroSud", [(6275.26, 1335.06), (6267.29, 1318.81), (6259.14, 1321.45)], 269.6, 291.1,
          [ochre_hotel(5, True, "waltero"), plain_side]),
)


# ------------------------------------------------------------------ pictures
def pictures(A, rng):
    A.put("persiana_rossa", fc.louvre(60, 230, (128, 40, 42)))
    A.put("persiana_beige", fc.louvre(60, 230, (170, 156, 128)))
    A.put("vetrina_c", _boxed_shop(rng))
    im = fc.window(150, 250, rng, frame=(128, 40, 42), bars=2)
    ImageDraw.Draw(im).rectangle([0, 0, 150, 96], fill=(128, 40, 42))
    A.put("f_rossa", im)
    im = Image.new("RGBA", (240, 330), (84, 62, 42, 255))    # inside the loggia: warm shade and a door
    d = ImageDraw.Draw(im)
    d.rectangle([0, 90, 240, 330], fill=(178, 136, 84))
    d.rectangle([80, 130, 160, 330], fill=(52, 48, 44))
    A.put("loggia", im)
    im = Image.new("RGBA", (300, 220), (150, 158, 156, 255))  # blinds, half down, of the flats
    d = ImageDraw.Draw(im)
    for y in range(4, 220, 9):
        d.line([(0, y), (300, y)], fill=(116, 124, 124), width=2)
    im.paste(kit.glass(140, 212, rng, base=(46, 60, 64), sky=60), (155, 4))
    d.rectangle([146, 0, 154, 220], fill=(226, 230, 226))
    A.put("tapparella", im)
    A.put("vetrata", kit.curtain_cell(300, 220, rng, frame=(92, 96, 98), mull=3, base=(66, 86, 96), sky=62))
    A.put("veranda", kit.curtain_cell(200, 260, rng, frame=(30, 32, 34), mull=1, base=(28, 34, 38), sky=34))
    im = Image.new("RGBA", (260, 190), (90, 84, 72, 255))    # the striped blinds of the first floor
    d = ImageDraw.Draw(im)
    im.paste(kit.glass(248, 90, rng, base=(48, 54, 58), sky=40), (6, 94))
    for x in range(0, 260, 20):
        d.polygon([(x, 0), (x + 10, 0), (x + 10, 100), (x, 100)], fill=(236, 226, 196))
        d.polygon([(x + 10, 0), (x + 20, 0), (x + 20, 100), (x + 10, 100)], fill=(212, 176, 96))
    for x in (0, 85, 170, 254):
        d.rectangle([x, 0, x + 6, 190], fill=(236, 230, 214))
    A.put("tenda_righe", im)
    im = Image.new("RGBA", (140, 140), (206, 30, 38, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([56, 28, 84, 112], fill=(255, 255, 255))
    d.rectangle([28, 56, 112, 84], fill=(255, 255, 255))
    A.put("svizzera", im)
    T = lr.text
    T(A, "hotel", "INTERNAZIONALONE", 1150, 116, (84, 88, 90), 108, kit.SERIF, 6)
    T(A, "hotel_basso", "HOTEL INTERNAZIONALONE AU LAC", 800, 62, (238, 222, 170), 40, kit.SERIF, 2)
    T(A, "vittone", "LUIGI VITTONE", 520, 60, (40, 38, 36), 48, sp=8)
    T(A, "vittone_o", "LUIGI VITTONE", 420, 62, (238, 234, 222), 44, sp=6)
    T(A, "santanna", "ISTITUTO SANT'ANNONA", 420, 70, (240, 238, 230), 34)
    T(A, "bucherone", "BUCHERONE", 460, 64, (46, 44, 40), 52, kit.SERIF, 8)
    T(A, "farmacia", "FARMACIA", 380, 76, (20, 126, 84), 62, sp=4)
    T(A, "snack", "SNACK BAR VELONA", 460, 60, (226, 228, 228), 44)
    T(A, "benettone", "BENETTONE", 420, 70, (240, 240, 238), 58, sp=2)
    T(A, "profumeria", "PROFUMERIA", 400, 74, (244, 244, 242), 56, sp=2)
    im = Image.new("RGBA", (330, 76), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((165, 34), "Douglone", font=kit.font(kit.SERIF, 68), fill=(120, 214, 208), anchor="mm")
    A.put("douglone", im)
    T(A, "lungolago", "Ristorante Lungolago", 520, 58, (72, 78, 80), 42)
    T(A, "ristorante", "RISTORANTE  Waltero  BAR", 520, 40, (250, 238, 220), 30)
    T(A, "waltero", "HOTEL WALTERO AU LAC", 1100, 114, (244, 244, 240), 84, sp=4)


def _boxed_shop(rng):
    """The show windows of the long palace: a pale panel with one lit case."""
    im = Image.new("RGBA", (220, 360), (44, 46, 48, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([10, 10, 210, 350], fill=(188, 206, 206))
    d.rectangle([62, 120, 158, 260], fill=(236, 226, 204))
    d.ellipse([92, 150, 128, 186], fill=(150, 104, 70))
    d.rectangle([84, 186, 136, 252], fill=(116, 78, 52))
    return im


def textures():
    rng = np.random.default_rng(1908)
    return fc.files(rng), lr.atlas(rng, lr.cells, pictures)


def vela_step(root, report=None):
    return kit.run_step("lugano_vela", FACADES, textures, root, report, origin_z=272.0, near=60.0, mats=fc.materials)
