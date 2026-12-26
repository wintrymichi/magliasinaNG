"""Via Nassa at Lugano from the little square of Via Cioccaro to the hotel at its south end (2026-12-26): the church of San
Carlo Borromeo, the department store beside it, the shops of both sides, the house that stands over the pavement with a
passage under it, the arcade of the pharmacy, the grey palace with its iron balconies. The white hotel at the end is in lugano_vela.py.

Seen in a photo: San Carlo, numbers 42, 44 and 46, the house over the passage, the pharmacy's arcade, the grey and the ochre
palace. The others have the height, the width and the floors of the survey and a plain front of the street's kind.
Every name on the shops is made up. Photos: docs/lugano_foto.md. Part of the finishing step "via_nassa" (via_nassa.py).
"""
import numpy as np
from shapely.geometry import Polygon
from PIL import Image, ImageDraw
import case_kit as kit
import facciate as fc
import lugano_riva as lr
import piazza_dante as pd
from breno import Frame
from facciate import DEPTH, PLASTER, RUST, STONE, arch, rect
from lugano_riva import Row, even, floors, wrap
from portici import Arcade, Party, brackets, house
from via_nassa_nord import named, pictures as nord_pictures

METAL = "mp_kit_metal"
WHITE, GRANITE, GREY = (228, 224, 214), (146, 142, 134), (150, 150, 148)
R = Row(1, 1.05, 0.6, 0.17, frame=0.14, sill=0.11)


def casa(col, trim, n, rows, doors, G, low=(210, 204, 194), mat=STONE, h=4.0, edge="eaves", sign=None, quoins=False):
    """A flat front: shops up to h, rows of n windows, a roof edge. doors: atlas cells from the viewer's left."""
    def draw(f):
        L, m = f.L, len(doors)
        z1 = f.z1 - 0.2
        z = lr.street(f, h, low, [((i + 0.5) / m, L / m - 0.7, min(3.05, h - 0.75), c) for i, c in enumerate(doors)], mat, trim, G)
        us = even(n) if n > 1 else (0.5,)
        floors(f, z, z1, us, rows, col, trim)
        if quoins:
            f.quoins(z, z1 - 0.3, trim, ((0.0, 1), (L, -1)), 0.55, 0.45, 0.06)
        if edge == "eaves":
            lr.eaves(f, z1, 0.8, 0.16, (104, 88, 76), (150, 128, 104))
        else:
            f.cornice(z1 - 0.15, 0.36, 0.8, trim, dentil=0.6 if edge == "dentil" else 0.0)
        if sign:
            f.sign(sign, L * 0.5, G + h - 0.62, min(L * 0.5, 3.4), 0.42)
    return draw


# ------------------------------------------------------------------ the church of San Carlo Borromeo
def san_carlo(f):
    """Pale plaster: broad pilasters below with a frieze of coins and triglyphs, fluted ones above, a pair of arched
    windows, the gable; the door in its baroque frame with a carved shield."""
    L, G, d, W = f.L, 273.2, f.d, f.d.F.W
    C, S = (226, 222, 214), (214, 210, 202)
    c = L / 2
    z1, z2, top = G + 9.3, G + 10.9, f.z1 - 1.6              # the lower cornice, the upper order, the gable's foot
    door = arch(c, G + 0.45, 2.0, 4.3, 9)
    wins = [arch(c + s * 0.62, z2 + 0.55, 1.0, 3.3, 9) for s in (-1, 1)]
    f.wall(f.z0, top, C, PLASTER, [(door, "portone_carlo"), *[(w, "f_chiesa") for w in wins]])
    rng = np.random.default_rng(16)
    for u in (0.75, L - 0.75):                               # the lower order, in two steps
        d.box(STONE, u - 0.75, u + 0.75, DEPTH, DEPTH + 0.14, G - 1, z1 - 1.5, S, 2.0, skip=("-v",))
        d.box(STONE, u - 0.5, u + 0.5, DEPTH, DEPTH + 0.3, G - 1, z1 - 1.5, S, 2.0, skip=("-v",))
        d.box(STONE, u - 0.85, u + 0.85, DEPTH, DEPTH + 0.4, G - 1, G + 0.9, S, 2.0, skip=("-v",))
        for k in range(3):
            d.box(STONE, u - 0.6 - 0.1 * k, u + 0.6 + 0.1 * k, DEPTH, DEPTH + 0.36 + 0.08 * k, z1 - 2.1 + 0.2 * k, z1 - 1.9 + 0.2 * k, S, 2.0, skip=("-v",))
    f.band(z1 - 1.5, 0.35, 0.16, S, 0.0, L)
    for i, u in enumerate(np.linspace(0.6, L - 0.6, 13)):    # the frieze: a coin, three strips, a coin
        if i % 2:
            f.relief(rect(u, z1 - 1.05, 0.42, 0.5), DEPTH, DEPTH + 0.07, S)
        else:
            d.blob(STONE, W(u, DEPTH + 0.01, z1 - 0.8), (0.24, 0.09, 0.24), S, rng, k=6)
    f.cornice(z1 - 0.42, 0.5, 0.85, S, 0.0, L, dentil=0.42)
    f.band(z1 + 0.08, 0.35, 0.05, S, 0.0, L)
    for u in (0.6, 1.95, L - 1.95, L - 0.6):                 # the fluted order
        w = 0.42
        d.box(STONE, u - w, u + w, DEPTH, DEPTH + 0.1, z1 + 0.43, top - 1.0, S, 2.0, skip=("-v",))
        for k in range(5):
            x = u - w + 0.1 + k * (2 * w - 0.2) / 4
            d.box(STONE, x - 0.04, x + 0.04, DEPTH + 0.1, DEPTH + 0.16, z1 + 0.9, top - 1.3, S, 2.0, skip=("-v", "-z", "+z"))
        d.box(STONE, u - w - 0.08, u + w + 0.08, DEPTH, DEPTH + 0.22, z1 + 0.43, z1 + 0.85, S, 2.0, skip=("-v",))
        d.box(STONE, u - w - 0.12, u + w + 0.12, DEPTH, DEPTH + 0.26, top - 1.3, top - 1.0, S, 2.0, skip=("-v",))
    for w in wins:
        f.surround(w, S, 0.14, 0.09, sill=0.14)
    big = arch(c, z2 + 0.4, 2.9, 4.4, 13)
    f.relief(fc.around(big, 0.2), DEPTH - 0.01, DEPTH + 0.1, S)
    f.band(top - 1.0, 0.5, 0.12, S, 0.0, L)
    f.cornice(top - 0.45, 0.45, 0.7, S, 0.0, L, dentil=0.42)
    f.relief(Polygon([(0, top), (L, top), (c, f.z1 + 0.6)]), 0.0, DEPTH, C, mesh=f.m)
    for s in (-1, 1):                                        # the sloping cornice of the gable
        a, e = np.array([c + s * (L / 2 + 0.75), top - 0.02]), np.array([c, f.z1 + 0.85])
        f.relief(Polygon([a, e, e + (0, 0.34), a + (0, 0.34)]), 0.0, DEPTH + 0.72, S)
    # the door
    f.surround(door, S, 0.3, 0.2, sill=0)
    e = G + 4.75
    for s in (-1, 1):
        d.box(STONE, c + s * 1.55 - 0.24, c + s * 1.55 + 0.24, DEPTH, DEPTH + 0.36, G, e, S, 2.0, skip=("-v",))
        d.box(STONE, c + s * 1.65 - 0.42, c + s * 1.65 + 0.42, DEPTH, DEPTH + 0.62, e, e + 0.3, S, 2.0, skip=("-v",))
        d.blob(STONE, W(c + s * 1.7, DEPTH + 0.35, e + 0.55), (0.42, 0.26, 0.32), S, rng, k=6)
    t = np.linspace(-1, 1, 11)
    bow = [(c + 1.6 * x, e + 0.25 + 0.55 * (1 - x * x)) for x in t]
    f.relief(Polygon([*bow, *[(u, z - 0.28) for u, z in bow[::-1]]]), DEPTH, DEPTH + 0.5, S)
    f.relief(Polygon([(c - 0.75, e + 0.8), (c + 0.75, e + 0.8), (c + 0.95, e + 1.5), (c + 0.5, e + 2.1), (c, e + 2.35), (c - 0.5, e + 2.1), (c - 0.95, e + 1.5)]), DEPTH, DEPTH + 0.2, S)
    d.blob(STONE, W(c, DEPTH + 0.22, e + 1.45), (0.5, 0.14, 0.5), S, rng, k=7)
    for i, out in enumerate((1.1, 0.7)):
        f.m.box(STONE, c - 1.9 - 0.4 * (1 - i), c + 1.9 + 0.4 * (1 - i), 0, DEPTH + out, G - 0.6, G + 0.2 * (i + 1), (190, 186, 178), 2.0)
    for u in (c - 2.5, c + 2.5):
        pot(f, u, DEPTH + 0.75, G, 0.9)


def pot(f, u, v, z, h=0.75, flowers=True):
    """A terracotta tub with a shrub."""
    d, W = f.d, f.d.F.W
    d.tube(STONE, [W(u, v, z - 0.1), W(u, v, z + 0.5)], 0.3, (176, 104, 76), k=10)
    d.tube(STONE, [W(u, v, z + 0.42), W(u, v, z + 0.54)], 0.36, (186, 112, 82), k=10)
    d.blob("mp_kit_leaf", W(u, v, z + 0.55 + h * 0.3), (0.42, 0.42, h * 0.42), (62, 92, 50) if not flowers else (84, 104, 66), np.random.default_rng(int(abs(u) * 7)), k=6)


# ------------------------------------------------------------------ houses with a front of their own
def coof(f):
    """The department store: slabs of pale stone, tall strips of windows, a canopy of dark metal."""
    L, G = f.L, 273.3
    z = lr.street(f, 4.3, (72, 74, 76), [((i + 0.5) / 5, L / 5 - 0.5, 3.1, c) for i, c in enumerate(("gioie", "scura", "libri", "scarpe", "uomo"))], METAL, None, G)
    f.d.box(METAL, -0.05, L + 0.05, DEPTH, DEPTH + 1.3, z - 0.35, z - 0.12, (58, 60, 62), 2.0, skip=("-v",))
    f.sign("coof", L * 0.5, z - 0.1, 5.0, 0.95, DEPTH + 0.1)
    z += 0.95
    rows = [Row(1, 1.5, 0.74, 0.13, frame=0.0, cell="f_scura", sill=0, band=False, panel=None)] * 3
    floors(f, z, f.z1, even(9), rows, (218, 210, 194), (206, 198, 182), mat="mp_kit_lastre")
    f.d.box(METAL, -0.1, L + 0.1, 0, DEPTH + 0.25, f.z1 - 0.05, f.z1 + 0.2, (120, 116, 110), 2.0)


def coof_side(f):
    """Its long side on the little square: the same stone and strips of windows, no sign."""
    L, n = f.L, max(3, round(f.L / 2.6))
    m = max(2, n // 2)
    z = lr.street(f, 5.2, (206, 198, 182), [((i + 0.5) / m, L / m - 1.0, 3.1, ("scura", "borse", "libri", "uomo")[i % 4]) for i in range(m)], "mp_kit_lastre", None, 273.3)
    floors(f, z, f.z1, even(n), [Row(1, 1.5, 0.74, 0.13, frame=0.0, cell="f_scura", sill=0, band=False, panel=None)] * 3, (218, 210, 194), (206, 198, 182), mat="mp_kit_lastre")
    f.d.box(METAL, -0.1, L + 0.1, 0, DEPTH + 0.25, f.z1 - 0.05, f.z1 + 0.2, (120, 116, 110), 2.0)


def bally(f):
    """Number 42: yellow, blocks of plaster, pairs of windows behind low railings, arched ones on top."""
    L, G, z1 = f.L, 273.3, f.z1 - 0.2
    col, trim = (232, 188, 106), (216, 204, 176)
    z = lr.street(f, 4.3, (178, 168, 150), [(0.14, 1.7, 3.2, "porta"), (0.42, 3.4, 3.4, "balli"), (0.77, 3.4, 3.4, "balli")], STONE, trim, G)
    for s in (0.24, 0.6, 0.95, 0.03):
        f.pilaster(f.x(s), G - 0.5, G + 4.3, 0.55, (186, 176, 158), 0.2, trim)
    H = (z1 - 0.4 - z) / 3.7
    ax = [0.16, 0.24, 0.46, 0.54, 0.76, 0.84]
    low = Row(1, 1.0, 0.68, 0.12, frame=0.14, cell="f_blu", sill=0.1, iron=(), band=True)
    floors(f, z, z + H, ax, [low], col, trim, mat=RUST)
    for s in (0.2, 0.5, 0.8):
        f.iron_balcony(f.x(s), z + 0.12 * H, 2.4, 0.28, 0.75, trim)
    floors(f, z + H, z1 - 0.4, ax, [low._replace(hat="flat", run=(0.38, 0.62, "stone")), low, low._replace(h=0.7, shape="arch", k=0.66)], col, trim)
    f.wall(z1 - 0.4, z1, trim, STONE)
    f.cornice(z1 - 0.15, 0.4, 0.95, trim)
    brackets(f, z1 - 0.15, 0.8, 0.45, trim, 0.7)


def pravda(f):
    """Number 44: white with grey green shutters over two floors of shop in a black steel frame."""
    L, G, z1 = f.L, 273.3, f.z1 - 0.2
    m = max(1, round(L / 3.4))
    f.wall(f.z0, G + 3.7, (34, 36, 38), METAL, [(rect(f.x((i + 0.5) / m), G + 0.1, L / m - 0.35, 3.3), "pravda") for i in range(m)])
    f.wall(G + 3.7, G + 6.7, (34, 36, 38), METAL, [(rect(f.x((i + 0.5) / m), G + 4.5, L / m - 0.35, 1.95), "f_tripla") for i in range(m)])
    for i in range(m):
        f.sheet((f.x((i + 1) / m) + 0.2, DEPTH - 0.05), (f.x(i / m) - 0.2, DEPTH - 0.05), G + 4.5, G + 5.35, f.A.cells["ferro"])
    for u in (0.2, L - 0.2):
        f.d.box(STONE, u - 0.2, u + 0.2, DEPTH, DEPTH + 0.1, G - 0.6, G + 6.7, (204, 198, 186), 2.0, skip=("-v",))
    f.cornice(G + 6.7, 0.35, 0.3, WHITE)
    n = 4 if L > 7 else 3
    r = R._replace(shut="persiana_grigioverde", k=0.62)
    floors(f, G + 7.05, z1, even(n), [r._replace(iron=(1,), bw=2.6), r._replace(iron=(1, n - 1), bw=1.9), r], (234, 230, 216), WHITE)
    lr.eaves(f, z1, 0.7, 0.16, (104, 88, 76), (150, 128, 104))


def curva(f):
    """Number 46, that follows the bend of the street: yellow, arched windows on the first floor, pediments, a deep cornice."""
    L, G, z1 = f.L, 273.2, f.z1 - 0.2
    col, trim = (234, 194, 112), (222, 208, 178)
    n = max(1, round(L / 2.7))
    m = max(1, round(L / 3.6))
    z = lr.street(f, 3.7, (222, 196, 140), [((i + 0.5) / m, L / m - 0.7, 2.9, ("vetrina_b", "vetrina", "borse")[i % 3]) for i in range(m)], STONE, trim, G)
    r = Row(1, 1.0, 0.64, 0.14, frame=0.16, cell="f_media", sill=0.1)
    mid = n // 2
    rows = [r._replace(h=0.9, w=1.5, shape="arch", k=0.74, up=0.1, hat=None), r._replace(hat="tri", stone=(mid,) if L > 9 else (), bw=2.8), r._replace(hat="flat"), r._replace(h=0.72, shape="arch")]
    floors(f, z, z1 - 0.4, even(n) if n > 1 else (0.5,), rows, col, trim)
    f.wall(z1 - 0.4, z1, trim, STONE)
    f.cornice(z1 - 0.15, 0.42, 1.0, trim, 0.0, L)
    brackets(f, z1 - 0.15, 0.85, 0.5, trim, 0.7)


def cinquanta(f):
    """Dark shops and grey brown plaster, big stone balconies: number 50."""
    casa((186, 172, 154), (206, 198, 184), 3, [R._replace(stone=(1,), bw=2.8, hat="flat", shut="persiana_turchese"), R._replace(stone=(1,), bw=2.8, shut="persiana_turchese"),
         R._replace(shut="persiana_turchese"), R._replace(h=0.85, shut="persiana_turchese")], ("gioie", "libri"), 273.1, (44, 42, 40), METAL, 4.1, "cornice")(f)


def lavanda(f):
    """The grey palace: white pilasters, panels, black iron balconies on every floor, a course of shops with blinds."""
    L, G, z1 = f.L, 273.05, f.z1 - 0.2
    col, trim = (176, 176, 190), (232, 230, 226)
    z = lr.street(f, 4.3, (196, 192, 188), [((i + 0.5) / 9, L / 9 - 0.8, 3.1, c) for i, c in enumerate(("scarpe", "uomo", "antoniolo", "vetrina_b", "porta", "vetrina", "antoniolo", "borse", "gioie"))], STONE, trim, G)
    r = Row(1, 1.05, 0.68, 0.12, frame=0.16, cell="f_scura", shut="persiana_perla", sill=0.1)
    rows = [r._replace(hat="flat", iron=(1, 4, 7, 10), bw=2.3), r._replace(iron=(0, 2, 5, 7, 9, 11), bw=2.3), r._replace(iron=(1, 4, 7, 10), bw=2.3), r._replace(h=0.9, iron=(0, 11), bw=2.3)]
    floors(f, z, z1 - 0.5, even(12), rows, col, trim)
    for s in (0.0, 0.25, 0.5, 0.75, 1.0):
        f.pilaster(min(max(f.x(s), 0.32), L - 0.32), z, z1 - 0.5, 0.5, trim, 0.1, trim)
    f.wall(z1 - 0.5, z1, trim, STONE)
    f.cornice(z1 - 0.15, 0.45, 0.8, trim, dentil=0.55)
    for i in range(5):
        f.awning(L * (0.1 + 0.2 * i), G + 3.6, L / 9 - 0.3, 1.3, (212, 208, 198), 0.6)
    for x in np.linspace(L * 0.06, L * 0.94, 9):             # round dormers in the zinc roof
        f.d.box(PLASTER, x - 0.75, x + 0.75, -1.6, 0.05, z1 + 0.25, z1 + 1.7, kit.tint(trim, kit.PLASTER_MEAN), 2.0, skip=("-v", "+z"))
        f.d.picture("mp_kit_atlas", x, 0.05, z1 + 0.4, 1.0, 1.25, "+v", f.A, "f_scura", off=0.02)
        t = np.linspace(0, np.pi, 8)
        for p, q in zip(t[:-1], t[1:]):
            P = [(x + 0.9 * np.cos(p), z1 + 1.65 + 0.55 * np.sin(p)), (x + 0.9 * np.cos(q), z1 + 1.65 + 0.55 * np.sin(q))]
            f.d.face(METAL, (P[0][0], 0.2, P[0][1]), (P[1][0], 0.2, P[1][1]), (P[1][0], -1.7, P[1][1]), (P[0][0], -1.7, P[0][1]), (0, 0, 1), (112, 92, 88))
        f.plate(f.d, METAL, Polygon([(x + 0.9 * np.cos(a), z1 + 1.65 + 0.55 * np.sin(a)) for a in t]), 0.2, (222, 218, 212))


def ocra(f):
    """The ochre palace beside it: arched windows under the roof."""
    L, z1 = f.L, f.z1 - 0.2
    col, trim = (222, 188, 134), (212, 196, 166)
    n = max(2, round(L / 3.0))
    m = max(1, round(L / 4.0))
    z = lr.street(f, 4.3, (200, 188, 168), [((i + 0.5) / m, L / m - 0.8, 3.1, ("libri", "scarpe")[i % 2]) for i in range(m)], RUST, trim, 272.9)
    r = Row(1, 1.05, 0.64, 0.14, frame=0.16, cell="f_media", sill=0.1)
    floors(f, z, z1 - 0.4, even(n), [r._replace(hat="flat", iron=(1,), bw=2.2), r._replace(hat="curve", iron=(0, n - 1), bw=2.0), r, r._replace(h=0.85, shape="arch", k=0.7)], col, trim)
    f.quoins(z, z1 - 0.5, trim, ((0.0, 1), (L, -1)), 0.6, 0.45, 0.06)
    f.wall(z1 - 0.4, z1, trim, STONE)
    f.cornice(z1 - 0.15, 0.4, 0.9, trim)
    brackets(f, z1 - 0.15, 0.8, 0.45, trim, 0.75)


def tettoia(f):
    """The perfumery: carved pale stone behind a long canopy of glass on copper brackets."""
    L, G, z1 = f.L, 273.4, f.z1 - 0.2
    col, trim = (238, 208, 140), (224, 216, 198)
    z = lr.street(f, 5.0, (204, 194, 180), [((i + 0.5) / 5, L / 5 - 0.7, 3.2, ("profumi", "vetrina", "profumi", "borse", "profumi")[i]) for i in range(5)], STONE, trim, G)
    r = Row(1, 1.1, 0.64, 0.14, frame=0.17, cell="f_media", sill=0.1)
    floors(f, z, z1, even(6), [r._replace(hat="flat", run=(0.32, 0.68, "stone")), r._replace(iron=(1, 4), bw=2.1), r, r], col, trim)
    f.cornice(z1 - 0.1, 0.36, 0.8, trim, dentil=0.7)
    a, b, y = 0.3, L - 0.3, G + 3.9
    f.d.face("mp_kit_tenda", (a, DEPTH, y + 0.75), (b, DEPTH, y + 0.75), (b, DEPTH + 2.3, y), (a, DEPTH + 2.3, y), (0, 0.3, 1), (150, 146, 132))
    for u in np.linspace(a, b, 13):
        f.d.tube(METAL, [f.d.F.W(u, DEPTH, y + 0.78), f.d.F.W(u, DEPTH + 2.3, y + 0.03)], 0.03, (120, 84, 62), k=4)
    f.d.tube(METAL, [f.d.F.W(a, DEPTH + 2.34, y - 0.03), f.d.F.W(b, DEPTH + 2.34, y - 0.03)], 0.075, (164, 104, 72), k=6)
    f.d.box(METAL, L - 1.9, L - 0.4, DEPTH + 1.2, DEPTH + 1.3, y - 0.65, y - 0.1, (24, 24, 26))
    f.d.picture("mp_kit_cut", L - 1.15, DEPTH + 1.3, y - 0.62, 1.4, 0.48, "+v", f.A, "dogless", off=0.02)
    f.d.picture("mp_kit_cut", L - 1.15, DEPTH + 1.2, y - 0.62, 1.4, 0.48, "-v", f.A, "dogless", off=0.02)


# ------------------------------------------------------------------ the arcades of the lake side
def celeste(self, f, i):
    """Pale blue; the end towards the palace is a blank wall."""
    if i == 0:
        r = R._replace(cell="f_scura", frame=0.1)
        floors(f, self.ARC.top, self.Z1 - 0.2, even(4), [r._replace(iron=(0, 2), bw=2.2), r._replace(iron=(1, 3), bw=2.2), r, r._replace(h=0.8)], (206, 220, 228), WHITE)
    else:
        f.wall(self.G - 1.2, self.Z1 - 0.2, (206, 220, 228))
    lr.eaves(f, self.Z1 - 0.2, 0.8, 0.16, (108, 104, 102), (170, 172, 172))


def sopra(self, f, i):
    """The house over the pavement: plain cream plaster and grey shutters; one goes under it."""
    n = {0: 1, 1: 4, 2: 1}[i]
    r = R._replace(shut="persiana_perla", k=0.56)
    if n == 1:
        r = r._replace(shut=None, w=0.95)
    floors(f, self.ARC.top, self.Z1 - 0.2, even(n) if n > 1 else (0.5,), [r, r, r, r._replace(h=0.85)], (238, 222, 178), WHITE)
    lr.eaves(f, self.Z1 - 0.2, 0.7, 0.16, (104, 88, 76), (150, 128, 104))
    if i == 0:
        f.sign("fiduciaria", f.L / 2, self.ARC.top + 0.15, 1.9, 0.3)


def farmacia(self, f, i):
    """Rose grey plaster over a row of tall arches; the green cross of the pharmacy."""
    r = R._replace(cell="f_media", hat="flat", frame=0.16)
    n = 8 if f.L > 20 else 5
    f.band(self.ARC.top - 0.1, 0.22, 0.14, (178, 170, 158), 0.0, f.L)
    floors(f, self.ARC.top + 0.12, self.Z1 - 0.2, even(n), [r._replace(stone=(1, n - 2), bw=2.5), r._replace(hat="curve"), r._replace(iron=(1, n - 2), bw=2.0), r._replace(h=0.85, hat=None)], self.COL, (206, 198, 184))
    f.cornice(self.Z1 - 0.3, 0.38, 0.8, (206, 198, 184), dentil=0.65)
    if n == 8:
        u, z = f.L * 0.45, self.ARC.top + 0.6
        f.d.box(METAL, u - 0.05, u + 0.05, DEPTH, DEPTH + 0.35, z + 0.6, z + 0.66, (60, 62, 64))
        for s, c in ((1, "+u"), (-1, "-u")):
            f.d.picture("mp_kit_cut", u + s * 0.08, DEPTH + 0.95, z, 1.25, 1.25, c, f.A, "croce", off=0.0)


A = Arcade()
P_E98 = Party((6217.9, 1244.8), (6236.3, 1239.5), [(0, 290.1), (0.13, 290.5), (0.16, 292.6), (0.59, 295.4), (0.97, 292.2), (1, 290.5)], None)
P_E1110 = Party((6214.8, 1201.3), (6231.7, 1197.5), [(0, 294.4), (0.84, 294.4), (0.87, 291.1), (1, 291.1)], 278.0)
P_CEL = Party((6239.5, 1336.9), (6253.8, 1332.4), [(0, 289.9), (0.4, 291.0), (0.6, 293.0), (1, 291.6)], None)
OPEN = (
    house("Celeste", [(6239.5, 1336.9), (6244.0, 1350.9), (6248.3, 1349.7)], (4, None), 289.9,
          A._replace(top=277.6, spring=2.8, rise=1.35, r=0.27, wall=(222, 226, 226), stone=GRANITE, close="ab"), celeste, [P_CEL], G=273.3),
    house("Sopra", [(6218.0, 1229.8), (6215.6, 1230.6), (6217.95, 1244.8), (6220.4, 1244.15)], (1, 4, 1), 289.9,
          A._replace(top=277.0, spring=2.35, rise=1.2, r=0.24, end=0.3, wall=(238, 222, 178), stone=(150, 142, 130), deep=2.4, ceil=(236, 232, 222), shops=("gioie", "libri", "scarpe")), sopra, [], G=273.1),
    house("Farmacia", [(6214.8, 1201.3), (6217.6, 1226.8)], (8,), 294.3, A._replace(top=278.1, spring=2.9, rise=1.5, r=0.27, wall=(196, 184, 172), stone=(136, 130, 122), ring=(206, 198, 184), key=True, shops=("farma", "uomo", "farma")),
          farmacia, [P_E1110], G=273.05),
    house("Ventitre", [(6213.2, 1186.7), (6214.8, 1201.3)], (4,), 294.3, A._replace(top=278.1, spring=2.9, rise=1.5, r=0.3, wall=(214, 204, 186), stone=(150, 144, 136), ring=(206, 198, 184), close="a"), farmacia, [], G=273.0),
)
OPEN[1].TUNNEL = True
OPEN[1].BAY = (((6216.4, 1230.9), (6216.6, 1235.2)),)      # the old front bends inward here
OPEN[2].COL, OPEN[3].COL = (204, 186, 172), (226, 214, 190)

r_ = R._replace
FLAT = [
    *wrap("Stretta", [(6236.0, 1327.0), (6237.8, 1332.0), (6239.5, 1336.9)], 272.0, 289.4,
          [casa((236, 206, 172), WHITE, 2, [r_(shut="persiana_verde")] * 4, ("vetrina_b",), 273.3), casa((222, 176, 150), WHITE, 2, [r_(shut="persiana_perla", iron=(0,)), *[r_(shut="persiana_perla")] * 3], ("vetrina",), 273.3)]),
    *wrap("Nove", [(6229.1, 1297.3), (6235.6, 1323.5)], 272.0, 290.4,
          [casa((236, 218, 178), WHITE, 9, [r_(hat="flat", iron=(1, 4, 7), bw=2.0, shut="persiana_oliva"), r_(iron=(1, 4, 7), bw=2.0, shut="persiana_oliva"), r_(shut="persiana_oliva"), r_(h=0.85, shut="persiana_oliva")],
                ("borse", "gioie", "scura", "libri", "scarpe", "uomo", "vetrina_b"), 273.4, sign="bulgheri", edge="dentil")]),
    *wrap("Quindici", [(6221.8, 1261.7), (6229.4, 1292.5)], 272.0, 292.2,
          [casa((226, 222, 212), (206, 200, 188), 10, [Row(1, 1.9, 0.6, 0.2, frame=0.06, cell="f_tripla", sill=0.06, band=True)] * 5, ("vetrina", "borse", "gioie", "scura", "libri", "scarpe", "uomo", "vetrina_b"), 273.4,
                (92, 88, 84), STONE, 4.1, "cornice", sign="cartierino")]),
    *wrap("Profumeria", [(6220.6, 1244.3), (6224.0, 1261.2)], 272.0, 292.4, [tettoia]),
    *wrap("Coof", [(6204.8, 1371.4), (6215.3, 1368.4), (6215.4, 1368.0), (6242.8, 1359.7), (6235.7, 1337.3), (6231.5, 1338.6)], 272.0, 289.3, [coof_side, None, coof_side, coof, coof_side]),
    fc.building("SanCarlo", (6232.1, 1337.2), (6229.2, 1328.3), 272.2, 290.6, san_carlo, keep_above=0.0),
    *wrap("Carlino", [(6227.3, 1326.9), (6225.9, 1317.8), (6224.9, 1311.3)], 272.0, 290.0,
          [casa((232, 214, 170), WHITE, 4, [r_(shut="persiana_bruna")] * 5, ("vetrina", "porta", "borse"), 273.3, h=3.6, sign="carlino"),
           casa((214, 160, 132), WHITE, 3, [r_(shut="persiana_verde", iron=(1,)), *[r_(shut="persiana_verde")] * 3], ("gioie", "libri"), 273.3)]),
    *wrap("Trentadue", [(6224.5, 1309.2), (6222.7, 1298.6), (6221.9, 1293.7)], 272.0, 289.5,
          [casa((240, 226, 190), WHITE, 4, [r_(shut="persiana_perla", hat="flat", iron=(1, 2), bw=1.9), r_(shut="persiana_perla"), r_(shut="persiana_perla"), r_(shut="persiana_perla", h=0.85)], ("scarpe", "uomo", "vetrina_b"), 273.4, sign="zadigo"),
           casa((240, 226, 190), WHITE, 2, [r_(shut="persiana_perla")] * 4, ("vetrina",), 273.4)]),
    *wrap("Trentotto", [(6223.5, 1293.4), (6220.5, 1281.3), (6218.4, 1272.4), (6215.6, 1263.0)], 272.0, 290.6,
          [casa((226, 160, 132), WHITE, 5, [r_(shut="persiana_bruna", iron=(1, 3)), r_(shut="persiana_bruna"), r_(shut="persiana_bruna"), r_(shut="persiana_bruna", h=0.85)], ("borse", "gioie", "libri"), 273.4),
           casa((236, 232, 220), WHITE, 4, [r_(shut="persiana_bruna")] * 4, ("scarpe", "uomo"), 273.4, sign="ventuno"),
           casa((232, 172, 140), WHITE, 4, [r_(hat="flat", iron=(1, 2), bw=1.9), r_(iron=(1, 2), bw=1.9), r_(), r_(h=0.85)], ("vetrina_b", "vetrina"), 273.3, edge="dentil")]),
    *wrap("Balli", [(6215.6, 1263.0), (6213.2, 1249.4)], 272.0, 290.8, [bally]),
    *wrap("Pravda", [(6213.2, 1249.4), (6212.0, 1244.0), (6211.3, 1236.5)], 272.0, 291.0, [pravda, pravda]),
    *wrap("Curva", [(6211.3, 1236.5), (6211.9, 1231.1), (6211.5, 1218.2)], 272.0, 291.9, [curva, curva]),
    *wrap("Cinquanta", [(6211.5, 1218.2), (6211.0, 1208.8)], 272.0, 291.2, [cinquanta]),
    *wrap("Cinquantadue", [(6211.0, 1208.8), (6210.6, 1203.9), (6207.3, 1188.7)], 272.0, 289.2,
          [casa((150, 136, 122), (184, 174, 160), 2, [r_(shut="persiana_bruna")] * 4, ("borse",), 273.0, (40, 38, 36), METAL),
           casa((168, 150, 134), (190, 180, 166), 6, [r_(shut="persiana_bruna", iron=(1, 4)), r_(shut="persiana_bruna"), r_(shut="persiana_bruna"), r_(shut="persiana_bruna")],
                ("gioie", "libri", "scura", "scarpe"), 273.0, (40, 38, 36), METAL, sign="montebianco")]),
    *wrap("Cinquantasei", [(6203.1, 1189.7), (6201.4, 1181.0), (6199.5, 1171.3)], 272.0, 293.0,
          [casa((232, 206, 150), WHITE, 3, [r_(shut="persiana_verde", iron=(1,)), *[r_(shut="persiana_verde")] * 3, r_(h=0.8)], ("uomo", "porta", "vetrina_b"), 273.6),
           casa((238, 224, 196), WHITE, 4, [r_(iron=(0, 3)), r_(iron=(0, 3)), r_(iron=(0, 3)), r_(), r_(h=0.8)], ("vetrina", "borse"), 273.6, edge="dentil")]),
    *wrap("Sessanta", [(6197.8, 1162.6), (6196.2, 1154.6)], 272.0, 289.4, [casa((222, 150, 112), WHITE, 3, [r_(shut="persiana_perla")] * 4, ("gioie", "porta"), 273.6, sign="hotel")]),
    *wrap("Sessantaquattro", [(6196.7, 1135.0), (6196.2, 1128.4), (6195.4, 1118.8)], 272.0, 291.8,
          [casa((236, 232, 214), WHITE, 2, [r_(iron=(0, 1), bw=1.9, cell="f_scura")] * 5, ("libri",), 273.1, h=3.7), casa((236, 232, 214), WHITE, 3, [r_(iron=(0, 2), bw=2.0, cell="f_scura")] * 5, ("scarpe", "uomo"), 273.1, h=3.7)]),
    *wrap("Sessantasei", [(6195.4, 1118.7), (6194.0, 1095.4), (6193.2, 1089.1)], 272.0, 291.8,
          [casa((230, 190, 156), WHITE, 7, [r_(shut="persiana_verde", hat="flat"), r_(shut="persiana_verde", iron=(1, 3, 5)), r_(shut="persiana_verde"), r_(shut="persiana_verde")], ("vetrina_b", "vetrina", "antoniolo", "porta", "borse", "gioie"), 273.1),
           casa((230, 190, 156), WHITE, 2, [r_(shut="persiana_verde")] * 4, ("libri",), 273.1)]),
    *wrap("Lavanda", [(6202.2, 1090.3), (6203.0, 1126.1)], 272.0, 294.0, [lavanda]),
    *wrap("Ocra", [(6203.0, 1126.1), (6204.0, 1138.6), (6211.9, 1137.8), (6225.5, 1136.5)], 272.0, 294.0, [ocra, ocra, ocra]),
]


class Arredo(lr.Extra):
    """The tubs before the arcades and the lamps that hang over the street on wires."""
    F = Frame((6217.6, 1226.8), (6214.8, 1201.3))

    def build(self, A, g):
        f = fc.Front(self.m, self.d, A, 1.0, 0, 0)
        spots = [(6215.6, 1224.5), (6215.2, 1220.0), (6214.7, 1215.6), (6214.3, 1211.5), (6214.0, 1229.0), (6217.2, 1247.0), (6266.9, 1417.8), (6269.4, 1427.2), (6254.0, 1379.0)]
        for x, y in spots:
            u, v = self.F.uv(np.array([x, y, 0.0]))
            pot(f, float(u), float(v), g(x, y))
        for a, b in (((6278.0, 1424.5), (6270.6, 1436.0)), ((6266.3, 1404.5), (6259.8, 1409.0)), ((6259.8, 1388.5), (6253.7, 1389.8)), ((6250.0, 1364.0), (6243.0, 1359.8)), ((6241.2, 1341.5), (6237.2, 1342.0)),
                     ((6232.3, 1310.0), (6224.8, 1310.4)), ((6225.6, 1277.0), (6219.6, 1277.4)), ((6222.0, 1252.0), (6213.8, 1252.6)), ((6216.0, 1222.0), (6211.8, 1222.0)), ((6202.7, 1112.0), (6195.2, 1112.0))):
            a, b = np.array(a), np.array(b)
            m = (a + b) / 2
            z = g(*m) + 8.6
            for p in (a, b):
                self.d.tube(METAL, [(*p, z + 0.35), (*m, z)], 0.012, (60, 62, 64), k=3)
            self.d.tube(METAL, [(*m, z), (*m, z - 0.3)], 0.08, (90, 94, 96), k=6)
            n = 12
            for i in range(n):
                p, q = 2 * np.pi * i / n, 2 * np.pi * (i + 1) / n
                P = [(m[0] + r * np.cos(t), m[1] + r * np.sin(t), h) for r, h, t in ((0.1, z - 0.28, p), (0.1, z - 0.28, q), (0.42, z - 0.46, q), (0.42, z - 0.46, p))]
                self.d.quad(METAL, P, (np.cos((p + q) / 2), np.sin((p + q) / 2), 1.5), [(0, 0), (1, 0), (1, 1), (0, 1)], (120, 126, 128))
            self.d.poly_flat(METAL, [tuple(np.array(self.F.uv(np.array([m[0] + 0.4 * np.cos(t), m[1] + 0.4 * np.sin(t), 0.0])), float)) for t in np.arange(8) * np.pi / 4], z - 0.46, False, (250, 240, 212))


CASE = (*OPEN, *FLAT, Arredo)


# ------------------------------------------------------------------ pictures
def pictures(A, rng):
    nord = {}

    class Keep:                                              # the shared windows and shutters of the north part
        def put(self, k, im):
            nord[k] = im
    nord_pictures(Keep(), rng)
    for k in ("borse", "scarpe", "gioie", "uomo", "libri", "f_media", "f_scura", "f_blu", "vetrina", "vetrina_b", "porta", "ferro", "scura", "persiana_bruna", "persiana_verde", "persiana_oliva"):
        A.put(k, nord[k])
    for k, c in (("perla", (172, 174, 180)), ("grigioverde", (142, 160, 150)), ("turchese", (112, 148, 148))):
        A.put("persiana_" + k, fc.louvre(60, 230, c))
    A.put("f_tripla", pd.triple(270, 172, rng, frame=(70, 72, 74), glass=((92, 112, 124), (48, 58, 66))))
    A.put("f_chiesa", fc.window(110, 330, rng, frame=(120, 124, 128), bars=6, curtain=False, sky=96))
    A.put("portone_carlo", fc.panel_door(200, 430, (92, 46, 38)))
    for k, n, c, t, goods in (("balli", "BALLI", (36, 24, 18), (232, 220, 190), "scarpe"), ("pravda", "PRAVDA", (20, 20, 22), (236, 236, 230), "borse"),
                              ("profumi", "PROFUMERIA", (190, 184, 172), (60, 56, 52), "libri"), ("farma", "FARMACIA", (38, 74, 56), (240, 240, 232), "libri"),
                              ("antoniolo", "ANTONIOLO", (30, 30, 32), (230, 226, 214), "uomo")):
        A.put(k, named(rng, n, c, t, 32, kit.SERIF, kind=goods))
    im = Image.new("RGBA", (140, 140), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for q in ((46, 2, 94, 138), (2, 46, 138, 94)):
        d.rectangle(q, fill=(20, 134, 88, 255), outline=(210, 236, 220, 255), width=4)
    d.rectangle((49, 49, 91, 91), fill=(20, 134, 88, 255))
    d.line([(70, 20), (70, 120)], fill=(230, 244, 236), width=6)
    d.arc((52, 40, 88, 76), 90, 300, fill=(230, 244, 236), width=5)
    d.arc((54, 72, 86, 104), 270, 120, fill=(230, 244, 236), width=5)
    A.put("croce", im)
    T = lr.text
    T(A, "coof", "COOF CITTÀ", 420, 74, (238, 130, 30), 66)
    T(A, "bulgheri", "BULGHERI", 280, 46, (60, 48, 36), 40, kit.SERIF, sp=3)
    T(A, "cartierino", "CARTIERINO", 300, 46, (226, 206, 150), 42, kit.SERIF)
    T(A, "carlino", "HOTEL SAN CARLINO", 340, 40, (52, 50, 48), 32)
    T(A, "zadigo", "ZADIGO & VOLTA", 320, 42, (40, 40, 42), 34)
    T(A, "ventuno", "SH 22", 180, 44, (40, 40, 42), 40)
    T(A, "montebianco", "MONTEBIANCO", 300, 46, (226, 216, 190), 38, kit.SERIF)
    T(A, "hotel", "HOTEL NASSINA", 280, 42, (240, 236, 224), 34)
    T(A, "dogless", "Dogless", 200, 60, (120, 206, 240), 48, kit.SERIF)
    T(A, "fiduciaria", "fiduciariaMiga", 240, 36, (40, 132, 72), 32)


def textures():
    rng = np.random.default_rng(1640)
    return pd.files(rng), pd.packed(rng, pictures)


def sud_step(root, report=None):
    n = kit.run_step("nassa_sud", CASE, textures, root, report, origin_z=273.0, near=60.0, mats=pd.materials)
    lr.clear_trees(root, FLAT)
    return n

