"""The lake front of Morcote by hand from free photos, the middle part (2026-12-26): the arcaded houses from the old post by the car
park to the tower of the Paleari. Measured on Mapillary panoramas set square on the walls of the survey; docs/morcote_foto.md.

Coordinates go from the viewer's left to the right (the viewer stands at the lake). All names are parodies.
"""
import functools
import numpy as np
import shapely
from shapely.geometry import box
import bellinzona_kit as bk
import case_kit as kit
import facciate as fc
import morcote_kit as mk
from case_kit import PLASTER
from facciate import DEPTH, RUST, STONE, arch, rect
from lugano_riva import METAL, text
from morcote_kit import CREAM, WHITE, Row, arcade, casa, left, lettering, roof_edge, rows

RED, PINK, OCHRE, TERRA = (166, 78, 64), (232, 186, 168), (218, 178, 112), (202, 138, 108)
STONES, BEIGE, SALMON = (214, 210, 200), (214, 198, 166), (232, 196, 162)
ORANGE, GREY = (226, 184, 136), (198, 196, 182)
PEACH, WOODEN = (232, 178, 146), (134, 96, 66)


# ------------------------------------------------------------------ the post and the yellow restaurant
def posta(f):
    """The hotel: barred arches below, a long balcony, the wooden loggia under the roof."""
    G, T, L = f.G, f.z1, f.L
    z, wood = G + 3.5, z_loggia(f)
    ax = (1.5, 3.9, 6.4, 8.6)
    f.wall(f.z0, z, PEACH, PLASTER, [(arch(left(f, a), G + 0.9, 1.1, 1.7), "f_grata") for a in (1.5, 3.9, 6.4)] + [(rect(left(f, 8.6), G, 1.2, 2.5), "vetrata")])
    f.band(z - 0.1, 0.2, 0.08, CREAM)
    rows(f, z, wood, PEACH, CREAM, (Row(ax, 1.0, 1.05, 0.62, 0.06, shape="arch", frame=0.12, shut="p_salvia", run=(0.3, L - 0.3), flowers=True), Row(ax, 0.9, 1.0, 0.46, 0.12, frame=0.12, shut="p_salvia")))
    f.wall(wood, T, WOODEN, STONE, [(rect(L * (i + 0.5) / 7, wood + 0.35, L / 7 - 0.3, T - wood - 0.65), "f_legno") for i in range(7)])
    f.band(wood - 0.06, 0.18, 0.16, (112, 78, 54))
    roof_edge(f, 1.1)
    lettering(f, "s_posta", L / 2, wood - 0.72, 7.4, 0.5)


def z_loggia(f):
    return f.z1 - 2.1


def gialla(f):
    """The restaurant with its low annex in front, a terrace on top."""
    G, T = f.G, f.z1
    z = G + 3.7
    f.wall(f.z0, z, (236, 202, 140), PLASTER, [(arch(left(f, 1.7), G, 1.6, 2.7), "vetrata"), (arch(left(f, 12.4), G, 1.6, 2.7), "vetrata")])
    ax = (1.5, 4.3, 7.1, 9.9, 12.6)
    rows(f, z, T, (236, 202, 140), CREAM, (Row(ax, 1.0, 1.0, 0.56, 0.22, frame=0.15, shut="p_verde", hat="flat"), Row(ax, 1.0, 1.0, 0.52, 0.2, frame=0.15, shut="p_verde")))
    lettering(f, "s_risto", 7.0, z + 3.05, 9.6, 0.62)
    f.band(z - 0.08, 0.18, 0.07, CREAM)
    roof_edge(f)
    # the annex: 3.6 m deep, two windows, a door, the railing round its roof
    a, b, v = left(f, 11.0), left(f, 2.9), DEPTH + 3.2
    m, d = f.m, f.d
    c = kit.tint((242, 234, 212), kit.PLASTER_MEAN)
    m.box(PLASTER, a, b, DEPTH, v, G - 1.2, G + 3.25, c, 2.0, skip=("-v", "-z"))
    m.box(STONE, a - 0.12, b + 0.12, DEPTH, v + 0.12, G + 3.25, G + 3.42, WHITE, 2.0, skip=("-v",))
    for k, (s, w, cell) in enumerate(((0.2, 1.7, "sala"), (0.52, 1.7, "sala"), (0.84, 1.1, "vetrata"))):
        u = b - (b - a) * s
        d.picture("mp_kit_atlas", u, v, G + (0.05 if k == 2 else 0.75), w, 2.3 if k == 2 else 1.6, "+v", f.A, cell, off=0.03)
        if k < 2:
            striped(f, u, G + 2.75, 2.1, 1.1, v + 0.04)
    n = int((b - a) / 1.2)
    for i in range(n):
        f.sheet((a + (b - a) * i / n, v), (a + (b - a) * (i + 1) / n, v), G + 3.42, G + 4.4, f.A.cells["ferro"])
    for x in (a, b):
        for i in range(3):
            f.sheet((x, DEPTH + (v - DEPTH) * i / 3), (x, DEPTH + (v - DEPTH) * (i + 1) / 3), G + 3.42, G + 4.4, f.A.cells["ferro"])


def striped(f, u, z, w, out, v, a=(196, 52, 46), b=(240, 236, 226), step=0.35, drop=0.55):
    n = max(2, int(round(w / step)))
    for i in range(n):
        f.awning(u - w / 2 + (i + 0.5) * w / n, z, w / n, out, a if i % 2 else b, drop, v=v)


def nicchia(f):
    G, T = f.G, f.z1
    f.wall(f.z0, T, (236, 202, 140), PLASTER, [(arch(f.L / 2, G, 1.8, 2.9), "passaggio"), (rect(f.L / 2, G + 5.0, 1.0, 1.7), "f_media"), (rect(f.L / 2, G + 8.3, 1.0, 1.6), "f_media")])
    roof_edge(f, 0.7)


# ------------------------------------------------------------------ B, C, D: red, pink, cream, peach
def rossa(f):
    G, T, L = f.G, f.z1, f.L
    z = G + 4.4
    arcade(f, z, ((1.6, 2.4), (6.4, 3.1, 1.9), (11.2, 2.9)), BEIGE, ("negozio_a", "sala", "negozio_b"), 2.0, ring=(228, 214, 184))
    f.band(z - 0.06, 0.2, 0.08, CREAM)
    ax = (1.4, 3.9, 5.7, 8.1, 10.3, 12.6)
    ax = tuple(a for a in ax if a < L - 0.6)
    H = "curve"
    rows(f, z, T, RED, CREAM, (Row(ax, 1.05, 1.0, 0.6, 0.12, cell=("f_scura", "chiusa_bruna", "f_scura", "f_scura", "f_scura", "f_scura"), frame=0.17, hat=H, shut="p_scura", iron=(0, 3), bw=1.9),
                               Row(ax, 1.0, 1.0, 0.56, 0.17, cell=("f_scura", "f_scura", "f_scura", "chiusa_bruna", "f_scura", "f_scura"), frame=0.17, hat=H, shut="p_scura", iron=(0,), bw=1.9),
                               Row(ax, 0.9, 1.0, 0.5, 0.2, cell="f_scura", frame=0.15, shut="p_scura")), slab=(196, 188, 172))
    f.quoins(z + 0.2, T - 0.4, CREAM, ((L, -1), (L - 3.0, 1), (0.0, 1)), w=0.5, h=0.38, out=0.05)
    f.cornice(T - 0.35, 0.33, 0.3, CREAM)
    roof_edge(f)


def rosa(f):
    G, T = f.G, f.z1
    z = G + 4.0
    arcade(f, z, ((2.2, 3.5), (6.9, 3.5)), BEIGE, ("bar", "negozio_a"), 2.0, "segment", rise=1.0)
    ax = tuple(f.L * s for s in (0.11, 0.36, 0.62, 0.88))
    rows(f, z, T, PINK, (238, 214, 196), (Row(ax, 1.0, 1.0, 0.6, 0.1, shut="p_bruna", iron=(0, 1, 2, 3), bw=1.7), Row(ax, 0.95, 1.0, 0.55, 0.18, shut="p_bruna", iron=(1, 2), bw=1.7)))
    f.band(z - 0.06, 0.16, 0.06, CREAM)
    roof_edge(f)


def oculi(f):
    G, T, L = f.G, f.z1, f.L
    z = G + 4.0
    col, fr = (238, 216, 192), (224, 196, 178)
    arcade(f, z, ((1.9, 2.6), (5.1, 2.6)), col, ("negozio_b", "sala"), 2.0, ring=(226, 212, 186), columns=(0,))
    ax = (1.1, L / 2, L - 1.1)
    t = z + (T - z) * 0.52
    rows(f, z, t, col, fr, (Row(ax, 1.0, 1.05, 0.62, 0.1, shut="p_viola", hat="flat", run=(L / 2 - 1.6, L / 2 + 1.6)),))
    rows(f, t, T, col, fr, (Row((1.7, L - 1.7), 1.0, 1.05, 0.52, 0.14, shut="p_viola"),))
    f.relief(box(0, T - 1.15, L, T - 0.2), DEPTH - 0.01, DEPTH + 0.03, fr)
    for s in (0.27, 0.73):
        for r0, r1, v, c in ((0.42, 0.0, 0.07, CREAM), (0.28, 0.0, 0.09, (58, 62, 66))):
            f.relief(shapely.Point(L * s, T - 0.68).buffer(r0, quad_segs=5), DEPTH, DEPTH + v, c)
    f.band(z - 0.06, 0.16, 0.06, CREAM)
    roof_edge(f)


def pesca(f):
    G, T = f.G, f.z1
    z = G + 4.0
    arcade(f, z, ((f.L / 2, 3.8),), (240, 208, 172), ("sala",), 2.1, "segment", rise=1.0)
    ax = (1.5, f.L - 1.5)
    rows(f, z, T, (240, 206, 178), CREAM, (Row(ax, 1.0, 1.05, 0.6, 0.1, shut="p_viola", run=(0.5, f.L - 0.5)), Row(ax, 1.0, 1.05, 0.55, 0.18, shut="p_viola")))
    roof_edge(f)


# ------------------------------------------------------------------ E, F: the white quoins, the ivory palace
def bugne(f):
    G, T, L = f.G, f.z1, f.L
    z = G + 4.1
    arcade(f, z, ((1.7, 2.4), (4.7, 2.4)), (232, 228, 218), ("negozio_a", "negozio_b"), 2.0, mat=RUST, ring=(236, 232, 222))
    f.band(z - 0.08, 0.24, 0.12, WHITE)
    ax = (1.75, L - 1.75)
    rows(f, z, T, (240, 206, 178), WHITE, (Row(ax, 1.0, 1.05, 0.62, 0.1, shut="p_ruggine", hat="flat", iron=(0, 1), bw=2.3), Row(ax, 1.0, 1.05, 0.55, 0.16, shut="p_ruggine", hat="flat")))
    f.quoins(z + 0.2, T - 0.3, WHITE, ((0.0, 1), (L, -1)), w=0.65, h=0.42)
    roof_edge(f)


def _avorio(f, spans, ax, run, arms):
    G, T, L = f.G, f.z1, f.L
    z = G + 4.3
    arcade(f, z, spans, (224, 220, 206), ("negozio_b", "bar"), 2.1, mat=STONE, ring=(238, 234, 222))
    f.band(z - 0.1, 0.26, 0.12, WHITE)
    rows(f, z, T, (234, 220, 196), WHITE, (Row(ax, 1.0, 1.15, 0.64, 0.1, "arch", "chiusa_bianca", 0.15, run=run), Row(ax, 0.92, 1.15, 0.58, 0.18, "arch", "chiusa_bianca", 0.15)), slab=STONES)
    f.cornice(T - 0.4, 0.38, 0.4, WHITE, dentil=0.5)
    roof_edge(f, 0.8, (120, 96, 78))
    if arms:
        mk.cartouche(f, arms, z + 3.9, 1.3, WHITE)
    for s in spans[:1]:
        mk.lantern(f, s[0] + s[1] / 2 + 0.45, G + 2.9)


def avorio_a(f):
    _avorio(f, ((1.9, 2.3), (5.1, 2.3)), (1.3, 3.4, 5.4), (4.2, f.L), None)


def avorio_b(f):
    _avorio(f, ((2.2, 2.9), (6.4, 2.9)), (1.2, 3.4, 5.5, 7.6), (0.0, 4.4), 4.45)


# ------------------------------------------------------------------ G: the terracotta palace
def terracotta(f):
    G, T, L = f.G, f.z1, f.L
    z = G + 4.3
    w = L - 2.0                                              # the narrow house at the left, 2 m
    Q = (232, 214, 186)
    at = lambda s: 2.0 + w * s
    arcade(f, z, [(at(s), 2.8) for s in (0.135, 0.375, 0.615, 0.855)], (228, 212, 184), ("negozio_a", "sala", "bar", "negozio_b"), 2.05, mat=RUST, ring=(236, 222, 196), u1=L - 2.0)
    f.wall(f.z0, z, (188, 128, 102), PLASTER, [(arch(left(f, 1.0), G, 1.3, 2.7), "passaggio")], u0=L - 2.0)
    f.m.face(PLASTER, (L - 2.0, -0.1, f.z0), (L, -0.1, f.z0), (L, -0.1, z), (L - 2.0, -0.1, z), (0, 1, 0), (90, 80, 72), 2.0)      # solid behind the drawn passage
    f.band(z - 0.1, 0.28, 0.14, Q, 0.0, L - 2.0)
    ax = tuple(at(s) for s in (0.1, 0.3, 0.5, 0.7, 0.9))
    rows(f, z, T, TERRA, Q, (Row(ax, 1.05, 1.1, 0.6, 0.1, hat=("tri", "curve", "tri", "curve", "tri"), frame=0.18, iron=(0, 2, 4), bw=2.1, cell="f_media"),
                             Row(ax, 0.95, 1.1, 0.54, 0.16, hat="flat", frame=0.18, cell="f_media")), u1=L - 2.0)
    f.wall(z, T, (194, 132, 104), PLASTER, [(rect(left(f, 1.0), z + 1.2, 0.8, 1.2), "f_piccola"), (rect(left(f, 1.0), z + 4.6, 0.8, 1.2), "f_piccola")], u0=L - 2.0)
    f.quoins(z + 0.3, T - 0.5, Q, ((0.0, 1), (L - 2.0, -1)), w=0.75, h=0.45)
    f.cornice(T - 0.5, 0.48, 0.45, Q, 0.0, L - 2.0)
    roof_edge(f, 1.2, (74, 56, 46))
    f.arcade = True


# ------------------------------------------------------------------ H, I: the orange restaurant
def _arancio(f, spans, shops, ax, run, second):
    G, T, L = f.G, f.z1, f.L
    z = G + 4.1
    arcade(f, z, spans, (232, 184, 128), shops, 2.0, ring=GREY)
    f.band(z - 0.08, 0.2, 0.08, GREY)
    top = T - 1.6
    rows(f, z, top, ORANGE, GREY, (Row(ax, 1.0, 1.0, 0.64, 0.08, shut="p_grigia", frame=0.15, hat="flat", run=run), Row(ax, 0.95, 1.0, 0.56, 0.14, shut="p_grigia", frame=0.15, iron=second, bw=2.0)))
    f.wall(top, T, (222, 200, 162), PLASTER, [(rect(left(f, a), top + 0.45, 0.85, 0.7), "f_piccola") for a in ax])
    f.band(top - 0.07, 0.16, 0.08, GREY)
    U = sorted(left(f, a) for a in ax)
    for p, q in zip([-0.45, *U], [*U, L + 0.45]):            # grey scrolls between the small windows
        if q - p > 1.5:
            m = (p + q) / 2
            for s in (-1, 1):
                r = min(0.36, (q - p - 1.0) / 5)
                f.relief(shapely.Point(m + s * r * 1.05, top + 0.8).buffer(r, quad_segs=4).difference(shapely.Point(m + s * r * 1.05, top + 0.8).buffer(r * 0.6, quad_segs=4)), DEPTH - 0.01, DEPTH + 0.03, (150, 148, 140))
    roof_edge(f, 1.0)


def arancio_a(f):
    _arancio(f, ((2.7, 3.2), (7.1, 3.2)), ("sala", "sala"), (1.9, 4.9, 7.9), (0.4, f.L), (1,))
    lettering(f, "s_ristorante", 2.7, f.G + 3.55, 2.6, 0.42)
    lettering(f, "s_pizzeria", 7.1, f.G + 3.55, 2.3, 0.42)


def arancio_b(f):
    _arancio(f, ((1.5, 2.4), (4.5, 2.4)), ("sala", "bar"), (1.2, 4.6), (0.0, f.L - 0.4), (1,))


# ------------------------------------------------------------------ J, K: sgraffito, salmon, ochre
def graffito(f):
    G, T, L = f.G, f.z1, f.L
    z = G + 4.0
    arcade(f, z, ((1.7, 2.4), (4.4, 2.2), (7.3, 2.5)), OCHRE, ("sala", "sala", "negozio_a"), 1.95, ring=(232, 206, 140))
    f.band(z - 0.08, 0.2, 0.08, (206, 196, 172))
    fr = (212, 200, 174)
    ax = (1.5, 4.2, 7.3)
    rows(f, z, T, (236, 232, 224), fr, (Row(ax, 1.0, 1.05, 0.62, 0.08, shut="p_bruna", hat="flat", frame=0.17, run=(0.4, 5.4)), Row(ax, 0.95, 1.05, 0.56, 0.16, shut="p_bruna", hat="flat", frame=0.17)), mat=mk.GRAFFITO)
    f.d.box(METAL, left(f, 5.75), left(f, 5.63), DEPTH, DEPTH + 0.12, G, T, (120, 82, 58))
    roof_edge(f)
    lettering(f, "s_battello", 3.0, G + 3.45, 4.0, 0.42)


def salmone(f):
    G, T, L = f.G, f.z1, f.L
    z = G + 4.2
    arcade(f, z, ((L / 2 - 0.3, 3.6),), (228, 200, 170), ("negozio_b",), 2.0)
    ax = (1.6, L - 1.6)
    rows(f, z, T, SALMON, CREAM, (Row(ax, 1.0, 1.05, 0.64, 0.08, shut="p_salvia", run=(0.4, L - 0.4)), Row(ax, 1.0, 1.05, 0.55, 0.16, shut="p_salvia"), Row(ax, 0.62, 0.8, 0.5, 0.2, cell="f_piccola"))[:3])
    roof_edge(f)


def tondi(f):
    """The ochre house with the painted roundels between its floors."""
    G, T, L = f.G, f.z1, f.L
    z = G + 4.2
    arcade(f, z, ((2.1, 3.2), (6.0, 3.2)), (222, 184, 122), ("sala", "negozio_a"), 1.9, ring=(236, 214, 166))
    ax = (1.5, 4.1, 6.7)
    rows(f, z, T, (222, 184, 126), (238, 218, 176), (Row(ax, 1.0, 1.05, 0.58, 0.08, shut="p_bruna", run=(0.4, 5.2), flowers=True), Row(ax, 1.0, 1.05, 0.5, 0.18, shut="p_bruna"), Row(ax, 0.62, 0.8, 0.5, 0.2, cell="f_piccola")))
    H = (T - z) / 2.62
    for k in (0.93, 1.93):
        for a in (0.45, 2.8, 5.4, L - 0.45):
            p = shapely.Point(left(f, a), z + k * H)
            f.relief(p.buffer(0.34, quad_segs=5), DEPTH - 0.01, DEPTH + 0.02, (176, 96, 70))
            f.relief(p.buffer(0.2, quad_segs=5), DEPTH + 0.01, DEPTH + 0.03, (238, 218, 176))
    f.band(z - 0.06, 0.16, 0.06, (238, 218, 176))
    roof_edge(f, 1.2, (92, 64, 46))


# ------------------------------------------------------------------ L: the palace of the Paleari
RUSTIC, PALE = (196, 148, 126), (210, 204, 192)


def paleari(f):
    G, T, L = f.G, f.z1, f.L
    z = G + 4.7
    arcade(f, z, ((2.6, 2.9, 1.9), (7.0, 2.9, 1.9), (11.3, 2.9, 1.9)), PALE, ("bar", "negozio_b", "negozio_a"), 1.9, mat=RUST, ring=(224, 218, 206), ring_w=0.5)
    f.band(z - 0.12, 0.32, 0.18, (222, 216, 204))
    ax = (1.8, 5.4, 9.0, 12.4)
    rows(f, z, T, RUSTIC, PALE, (Row(ax, 1.0, 1.15, 0.58, 0.12, hat="tri", frame=0.2, cell="f_legno", iron=(1, 2), bw=2.4), Row(ax, 1.0, 1.15, 0.54, 0.16, hat="tri", frame=0.2, cell="f_legno")), slab=PALE)
    f.quoins(z + 0.3, T - 0.5, PALE, ((0.0, 1), (L, -1)), w=0.8, h=0.5)
    f.cornice(T - 0.5, 0.48, 0.5, PALE, dentil=0.45)
    mk.cartouche(f, 7.2, z + (T - z) * 0.44, 1.7, (226, 220, 208), (188, 130, 106))
    rng = np.random.default_rng(5)
    for i in range(60):                                      # the wisteria on its balcony
        u, zz = left(f, rng.uniform(4.0, 10.6)), z + 0.7 + rng.uniform(-0.3, 0.55)
        q = rng.uniform(0.18, 0.34)
        f.d.blob("mp_kit_leaf", f.d.F.W(u, DEPTH + rng.uniform(0.6, 0.95), zz), (q, q, q * 0.8), (80, 118, 58) if i % 5 else (150, 126, 184), rng, k=5)
    roof_edge(f, 0.9)


def torre(f):
    """Its side to the lane: the bare stone of the old tower, a frieze of brick teeth."""
    G, T, L = f.G, f.z1, f.L
    w = [(arch(L / 2, G, 1.7, 3.0), "passaggio"), (rect(L * 0.3, G + 5.2, 0.7, 1.1), "f_grata"), (rect(L * 0.7, G + 8.0, 0.7, 1.1), "f_grata")]
    f.wall(f.z0, T, (206, 198, 184), mk.CONCIO, w, tile=4.0)
    f.relief(fc.around(w[0][0], 0.35), DEPTH - 0.01, DEPTH + 0.05, PALE)
    for i, u in enumerate(np.arange(0.2, L, 0.34)):
        f.d.box(STONE, u - 0.09, u + 0.09, DEPTH, DEPTH + 0.16, T - 0.6, T - 0.36, (178, 112, 84), 2.0, skip=("-v",))
    f.band(T - 0.36, 0.14, 0.18, (178, 112, 84))
    roof_edge(f, 0.7)


portico = functools.partial(casa, inset=1.0)              # the walls inside the arcades go
FACADES = (
    portico("Posta", (3749.1, -7623.4), (3758.5, -7620.3), 283.4, posta), casa("Gialla", (3762.6, -7614.3), (3775.1, -7607.8), 283.7, gialla),
    portico("Nicchia", (3772.5, -7603.7), (3775.9, -7602.0), 283.7, nicchia), casa("Rossa", (3775.9, -7602.0), (3788.6, -7597.1), 286.2, rossa, inset=0.6),
    portico("Rosa", (3788.6, -7597.1), (3798.0, -7596.0), 283.8, rosa), casa("Oculi", (3798.0, -7596.0), (3804.9, -7595.0), 283.8, oculi),
    portico("Pesca", (3804.9, -7595.0), (3810.6, -7594.7), 283.8, pesca), casa("Bugne", (3810.6, -7594.7), (3816.8, -7595.6), 283.8, bugne),
    portico("AvorioA", (3816.8, -7595.6), (3823.5, -7595.1), 284.4, avorio_a), casa("AvorioB", (3823.5, -7595.1), (3832.0, -7592.9), 284.4, avorio_b),
    portico("Terracotta", (3832.0, -7592.9), (3847.5, -7587.5), 284.4, terracotta), casa("ArancioA", (3849.7, -7587.3), (3858.3, -7582.6), 284.65, arancio_a),
    portico("ArancioB", (3858.3, -7582.6), (3863.3, -7579.1), 284.6, arancio_b), casa("Graffito", (3863.3, -7579.1), (3870.8, -7574.3), 284.4, graffito),
    portico("Salmone", (3870.8, -7574.3), (3876.3, -7570.8), 285.4, salmone, inset=0.6), casa("Tondi", (3876.3, -7570.8), (3883.1, -7566.3), 285.8, tondi),
    portico("Paleari", (3883.1, -7566.3), (3895.0, -7558.8), 285.5, paleari), casa("Torre", (3895.0, -7558.8), (3891.4, -7552.5), 285.5, torre),
)


def pictures(A, rng):
    text(A, "s_posta", "ALBERGO HOTEL CARIOCA", 560, 44, (150, 88, 60), 36, kit.SERIF, sp=4)
    text(A, "s_risto", "RISTORANTE DELLA POSTINA", 900, 60, (112, 46, 36), 50, kit.SERIF, sp=8)
    text(A, "s_ristorante", "RISTORANTE", 300, 48, (70, 60, 52), 36, kit.SERIF, sp=3)
    text(A, "s_pizzeria", "PIZZERIA", 260, 48, (70, 60, 52), 36, kit.SERIF, sp=3)
    text(A, "s_battello", "BAR DEL BATTELLINO", 420, 46, (96, 52, 36), 34, kit.SERIF, sp=2)


def centro_step(root, report=None):
    return bk.step("morcote_centro", FACADES, mk.textures(1926, pictures), root, report, origin_z=272.0, near=60.0, mats=mk.materials)
