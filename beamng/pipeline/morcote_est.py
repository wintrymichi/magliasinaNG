"""The lake front of Morcote by hand from free photos, the east part (2026-12-26): from the restaurant beside the tower to the pale
houses at the end of the arcades. Photos: docs/morcote_foto.md. Coordinates from the viewer's left to the right; names are parodies.
"""
import shapely
from shapely.geometry import box
import bellinzona_kit as bk
import case_kit as kit
import facciate as fc
import morcote_kit as mk
from case_kit import PLASTER
from facciate import DEPTH, STONE, arch, rect
from lugano_riva import text
from morcote_centro import striped
from morcote_kit import CREAM, WHITE, Row, casa, left, lettering, roof_edge, rows

SAGE, ROSE, MINT, PALE_YELLOW = (178, 184, 160), (232, 200, 188), (176, 212, 192), (236, 218, 180)


def ground(f, h, col, doors, mat=PLASTER, dado=None, trim=None):
    """A closed ground floor h m high. doors: (metres from the viewer's left, width, height, cell[, sill[, "arch"]])."""
    G = f.G
    holes = [((arch if len(d) > 5 else rect)(left(f, d[0]), G + (d[4] if len(d) > 4 else 0.0), d[1], d[2]), d[3]) for d in doors if d[0] + d[1] / 2 < f.L - 0.15]
    f.wall(f.z0, G + h, col, mat, holes)
    if dado:                                                 # the painted foot of the wall, open at the doors
        f.relief(box(0, G - 0.6, f.L, G + 0.9).difference(shapely.unary_union([q.buffer(0.05) for q, _ in holes])), DEPTH - 0.01, DEPTH + 0.02, dado)
    if trim:
        for q, _ in holes:
            f.surround(q, trim, 0.14, 0.05, sill=0)
        f.band(G + h - 0.08, 0.18, 0.07, trim)
    return G + h


def della_torre(f):
    """The restaurant beside the tower: arched doors in stone rings, a long balcony on its brackets."""
    L, T = f.L, f.z1
    D = [(L * s, 1.9, 2.9, "vetrata", 0.0, "arch") for s in (0.09, 0.27, 0.45, 0.63, 0.81, 0.94)]
    z = ground(f, 4.0, (238, 224, 200), D[:-1] + [(L - 1.2, 1.2, 2.5, "porta")], dado=SAGE, trim=(206, 198, 182))
    ax = tuple(L * (i + 0.5) / 7 for i in range(7))
    C = (238, 222, 198)
    rows(f, z, T, C, WHITE, (Row(ax, 1.0, 1.0, 0.64, 0.08, shut="p_grigia", run=(0.4, L - 0.4)), Row(ax, 1.0, 1.0, 0.54, 0.18, shut="p_grigia"), Row(ax, 0.95, 1.0, 0.5, 0.18, shut="p_grigia")), slab=(198, 194, 184))
    roof_edge(f)
    lettering(f, "s_torre", L * 0.36, z - 0.62, 5.4, 0.46)
    for s in (0.18, 0.54):
        mk.lantern(f, L * s, f.G + 2.6)


def bianca(f):
    z = ground(f, 3.7, (236, 230, 216), ((1.3, 1.8, 2.4, "negozio_a"), (f.L - 1.1, 1.1, 2.5, "porta")), trim=WHITE)
    ax = (1.3, f.L - 1.3)
    rows(f, z, f.z1, (236, 228, 212), WHITE, (Row(ax, 1.0, 0.95, 0.6, 0.1, shut="p_bruna", iron=(0, 1), bw=1.6), Row(ax, 1.0, 0.95, 0.52, 0.2, shut="p_bruna"), Row(ax, 0.8, 0.95, 0.48, 0.2, shut="p_bruna")))
    roof_edge(f)


def tenda(f):
    L = f.L
    z = ground(f, 3.9, (240, 226, 204), ((2.2, 3.0, 2.6, "negozio_b"), (6.2, 3.0, 2.6, "negozio_a"), (9.0, 1.1, 2.5, "porta"), (11.8, 2.8, 2.6, "bar")), trim=(222, 212, 192))
    ax = tuple(L * (i + 0.5) / 5 for i in range(5))
    rows(f, z, f.z1, (240, 224, 202), WHITE, (Row(ax, 1.0, 1.0, 0.62, 0.1, shut="p_verde", iron=(1, 3), bw=2.0), Row(ax, 1.0, 1.0, 0.54, 0.18, shut="p_verde", iron=(2,), bw=2.0), Row(ax, 0.85, 1.0, 0.5, 0.2, shut="p_verde")))
    roof_edge(f)
    striped(f, left(f, 4.2), f.G + 3.3, 7.4, 1.5, DEPTH, (222, 214, 196), (128, 144, 120), 0.5)


def rosa_pallida(f):
    L = f.L
    z = ground(f, 3.7, (232, 210, 198), ((1.9, 2.6, 2.5, "negozio_a"), (5.2, 2.6, 2.5, "negozio_b"), (7.5, 1.1, 2.5, "porta"), (10.0, 2.2, 2.5, "negozio_a")), trim=WHITE)
    ax = tuple(L * (i + 0.5) / 4 for i in range(4))
    rows(f, z, f.z1, ROSE, WHITE, (Row(ax, 1.0, 1.0, 0.62, 0.08, shut="p_rossa", iron=(0, 1, 2, 3), bw=1.8), Row(ax, 1.0, 1.0, 0.55, 0.18, shut="p_rossa", iron=(1, 2), bw=1.8), Row(ax, 0.9, 1.0, 0.5, 0.2, shut="p_rossa")))
    roof_edge(f)
    lettering(f, "s_borsette", 3.6, z - 0.62, 3.2, 0.4)


def verdina(f):
    z = ground(f, 3.5, (226, 228, 208), ((1.6, 2.0, 2.4, "negozio_b"), (4.2, 1.1, 2.4, "porta"), (6.1, 1.4, 1.5, "f_grata", 0.9)), trim=WHITE)
    ax = (1.4, 3.7, 6.0)
    rows(f, z, f.z1, (228, 226, 204), WHITE, (Row(ax, 1.0, 1.0, 0.6, 0.12, shut="p_bianca", iron=(1,), bw=2.0), Row(ax, 1.0, 1.0, 0.54, 0.2, shut="p_bianca")))
    roof_edge(f)


def paglia(f):
    z = ground(f, 3.6, PALE_YELLOW, ((1.4, 1.1, 1.3, "f_grata", 0.9), (3.6, 1.6, 2.5, "vetrata"), (6.0, 1.1, 1.3, "f_grata", 0.9)), dado=(196, 190, 176))
    ax = (1.3, 3.7, 6.1)
    rows(f, z, f.z1, PALE_YELLOW, WHITE, (Row(ax, 1.0, 1.0, 0.62, 0.08, shut="p_bianca", run=(0.4, f.L - 0.4)), Row(ax, 1.0, 1.0, 0.54, 0.2, shut="p_bianca")))
    roof_edge(f)


def paglia_scura(f):
    L = f.L
    z = ground(f, 3.6, (232, 212, 172), ((1.5, 2.0, 2.4, "negozio_a"), (4.7, 1.1, 2.4, "porta"), (7.4, 2.6, 2.4, "negozio_b")), dado=(196, 188, 170))
    ax = tuple(L * (i + 0.5) / 4 for i in range(4))
    rows(f, z, f.z1, (236, 214, 176), WHITE, (Row(ax, 1.0, 1.0, 0.6, 0.12, shut="p_bruna", iron=(1, 2), bw=1.9), Row(ax, 1.0, 1.0, 0.54, 0.2, shut="p_bruna")))
    roof_edge(f)


def menta(f):
    """The mint green house, turquoise shop front, white panels at its foot."""
    L = f.L
    z = ground(f, 3.5, (234, 234, 226), ((L / 2 - 0.9, 2.2, 2.5, "s_turchese"), (L - 0.9, 0.95, 2.3, "porta")), trim=WHITE)
    ax = (1.3, L - 1.3)
    rows(f, z, f.z1, MINT, WHITE, (Row(ax, 1.0, 1.0, 0.62, 0.08, shut="p_turchese", iron=(0, 1), bw=1.8), Row(ax, 1.0, 1.0, 0.54, 0.18, shut="p_turchese")))
    roof_edge(f)


def lago(f):
    """The cream restaurant with the curved white balconies."""
    L, T = f.L, f.z1
    n = max(2, int(round(L / 2.9)))
    z = ground(f, 3.8, (238, 224, 198), [(L * (i + 0.5) / n, min(2.3, L / n - 0.5), 2.6, "sala") for i in range(n)], dado=(206, 198, 180))
    ax = tuple(L * (i + 0.5) / n for i in range(n))
    rows(f, z, T, (240, 224, 196), WHITE, (Row(ax, 1.0, 1.05, 0.62, 0.08, shut="p_bruna"), Row(ax, 1.0, 1.05, 0.55, 0.12, shut="p_bruna"), Row(ax, 0.75, 0.95, 0.5, 0.2, shut="p_bruna")))
    H = (T - z) / 2.75
    for k in (0, 1):                                         # rounded parapets of white plaster
        for a in ax[: max(1, n - 1)]:
            f.d.box(PLASTER, left(f, a) - 1.2, left(f, a) + 1.2, DEPTH, DEPTH + 0.8, z + k * H - 0.1, z + k * H + 0.85, kit.tint(WHITE, kit.PLASTER_MEAN), 2.0, skip=("-v",))
            f.d.box(STONE, left(f, a) - 0.7, left(f, a) + 0.7, DEPTH, DEPTH + 1.05, z + k * H - 0.1, z + k * H + 0.85, WHITE, 2.0, skip=("-v",))
    roof_edge(f, 1.1, (72, 56, 46))


def lago_b(f):
    lago(f)
    lettering(f, "s_lago", f.L / 2, f.G + 3.0, 3.2, 0.5)


def gebbi(f):
    """The pink grocer's with green shutters and white trim."""
    L = f.L
    z = ground(f, 3.6, (232, 186, 170), ((2.2, 3.2, 2.5, "super"), (5.6, 1.1, 2.4, "porta"), (8.8, 3.2, 2.5, "super")), trim=WHITE)
    ax = tuple(L * (i + 0.5) / 4 for i in range(4))
    rows(f, z, f.z1, (234, 184, 168), WHITE, (Row(ax, 1.0, 1.0, 0.62, 0.08, shut="p_verde", iron=(0, 3), bw=1.9), Row(ax, 1.0, 1.0, 0.54, 0.18, shut="p_verde", iron=(1, 2), bw=1.9)))
    f.quoins(z + 0.2, f.z1 - 0.3, WHITE, ((0.0, 1), (L, -1)), w=0.5, h=0.4, out=0.04)
    roof_edge(f)
    for a in (2.2, 8.8):
        striped(f, left(f, a), f.G + 3.15, 3.6, 1.3, DEPTH, (56, 112, 72), (236, 234, 226))
    lettering(f, "s_gebbi", 5.6, z + 0.08, 3.6, 0.42)


def oliva(f):
    L = f.L
    z = ground(f, 3.6, (226, 218, 186), ((1.7, 2.2, 2.4, "negozio_a"), (4.4, 1.1, 2.4, "porta"), (6.4, 1.6, 2.4, "negozio_b")), trim=WHITE)
    ax = tuple(L * (i + 0.5) / 3 for i in range(3))
    rows(f, z, f.z1, (226, 216, 180), WHITE, (Row(ax, 1.0, 1.0, 0.62, 0.08, shut="p_beige", iron=(0, 1, 2), bw=1.8), Row(ax, 1.0, 1.0, 0.54, 0.18, shut="p_beige", iron=(1,), bw=1.8)))
    roof_edge(f)


def banca(f):
    L = f.L
    z = ground(f, 3.8, (222, 214, 206), ((2.0, 2.6, 2.6, "negozio_b"), (5.0, 1.4, 2.6, "vetrata"), (8.1, 2.6, 2.6, "negozio_b")), mat=STONE, trim=WHITE)
    f.d.box("mp_kit_metal", left(f, 9.6), left(f, 0.5), DEPTH, DEPTH + 0.1, z - 0.85, z - 0.3, (30, 30, 32), 2.0, skip=("-v",))
    f.sign("s_banca", left(f, 5.0), z - 0.8, 4.0, 0.45, DEPTH + 0.1)
    ax = tuple(L * (i + 0.5) / 4 for i in range(4))
    rows(f, z, f.z1, (232, 180, 164), WHITE, (Row(ax, 1.0, 1.0, 0.62, 0.08, shut="p_verde", iron=(0, 1, 2, 3), bw=1.7, flowers=True), Row(ax, 1.0, 1.0, 0.54, 0.18, shut="p_verde"), Row(ax, 0.5, 0.7, 0.5, 0.2, cell="f_piccola")))
    roof_edge(f)


def grigioverde(f):
    L = f.L
    n = max(2, int(round(L / 2.8)))
    z = ground(f, 3.6, (222, 222, 210), [(L * (i + 0.5) / n, min(2.0, L / n - 0.6), 2.4, ("negozio_a", "bar")[i % 2]) for i in range(n)], trim=WHITE)
    ax = tuple(L * (i + 0.5) / n for i in range(n))
    rows(f, z, f.z1, (214, 218, 202), WHITE, (Row(ax, 1.0, 1.0, 0.6, 0.1, shut="p_scura", iron=(0,), bw=1.8), Row(ax, 1.0, 1.0, 0.54, 0.18, shut="p_scura")))
    roof_edge(f)
    striped(f, L / 2, f.G + 3.1, L - 1.0, 1.4, DEPTH, (210, 198, 170), (238, 234, 224), 0.5)


def rosata(f):
    L = f.L
    z = ground(f, 3.7, (230, 204, 190), ((1.8, 2.4, 2.5, "negozio_b"), (5.0, 1.2, 2.5, "porta"), (7.0, 1.8, 2.5, "negozio_a")), trim=WHITE)
    ax = tuple(L * (i + 0.5) / 3 for i in range(3))
    rows(f, z, f.z1, (232, 200, 184), WHITE, (Row(ax, 1.0, 1.0, 0.62, 0.08, shut="p_grigia", iron=(0, 2), bw=1.8), Row(ax, 1.0, 1.0, 0.54, 0.18, shut="p_grigia", iron=(1,), bw=1.8), Row(ax, 0.8, 1.0, 0.5, 0.2, shut="p_grigia")))
    roof_edge(f)


FACADES = (
    casa("DellaTorre", (3893.8, -7551.9), (3912.1, -7538.1), 287.6, della_torre), casa("Bianca", (3912.1, -7538.1), (3916.1, -7535.1), 285.1, bianca),
    casa("Tenda", (3916.1, -7535.1), (3928.2, -7527.8), 286.4, tenda), casa("RosaPallida", (3931.0, -7526.6), (3940.9, -7520.5), 284.5, rosa_pallida),
    casa("Verdina", (3940.9, -7520.5), (3946.5, -7515.8), 283.0, verdina), casa("Paglia", (3947.4, -7514.9), (3952.9, -7510.0), 283.1, paglia),
    casa("PagliaScura", (3952.9, -7510.0), (3960.2, -7504.1), 283.2, paglia_scura), casa("MentaA", (3962.0, -7503.1), (3966.2, -7500.4), 282.4, menta),
    casa("MentaB", (3966.2, -7500.4), (3970.5, -7496.0), 282.4, menta), casa("LagoA", (3970.5, -7496.0), (3973.0, -7493.2), 284.0, lago),
    casa("LagoB", (3973.0, -7493.2), (3979.0, -7488.3), 284.0, lago_b), casa("Gebbi", (3978.5, -7485.1), (3986.9, -7476.7), 282.65, gebbi),
    casa("Oliva", (3987.1, -7473.8), (3991.8, -7467.7), 283.1, oliva), casa("Banca", (3992.0, -7467.5), (3998.3, -7459.2), 283.5, banca),
    casa("Grigioverde", (3999.1, -7457.9), (4003.2, -7452.9), 283.4, grigioverde), casa("RosataA", (4001.6, -7451.5), (4007.4, -7445.3), 285.0, rosata),
    casa("RosataB", (4007.4, -7445.3), (4013.5, -7439.4), 285.0, rosata),
)


def pictures(A, rng):
    A.put("s_turchese", fc.shop(220, 250, rng, frame=(48, 142, 146)))
    text(A, "s_torre", "RISTORANTE DELLA TORTA", 560, 48, (92, 58, 40), 38, kit.SERIF, sp=3)
    text(A, "s_borsette", "BORSETTE & CO.", 330, 44, (120, 40, 40), 34, kit.SERIF)
    text(A, "s_lago", "AL LAGHETTO", 330, 50, (168, 40, 34), 40, kit.SERIF)
    text(A, "s_gebbi", "ALIMENTARI GEBBI", 380, 44, (40, 86, 56), 36)
    text(A, "s_banca", "BANCA RAFFAZZEN", 420, 46, (232, 196, 60), 36)


def est_step(root, report=None):
    return bk.step("morcote_est", FACADES, mk.textures(1927, pictures), root, report, origin_z=272.0, near=60.0, mats=mk.materials)
