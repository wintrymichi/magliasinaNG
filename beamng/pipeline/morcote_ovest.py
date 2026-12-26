"""The lake front of Morcote by hand from free photos, the west part (2026-12-26): from the Casa Comunale to the hotel. The houses here
have no arcades: stone garden walls, green shutters, iron balconies. Photos: docs/morcote_foto.md. Coordinates from the viewer's left
to the right (the viewer stands at the lake); names are parodies.
"""
import numpy as np
from shapely.geometry import box
import bellinzona_kit as bk
import case_kit as kit
import facciate as fc
import morcote_kit as mk
from case_kit import PLASTER
from facciate import DEPTH, STONE, arch, rect
from lugano_riva import text
from morcote_est import ground
from morcote_kit import CONCIO, CREAM, WHITE, Row, casa, lantern, left, lettering, roof_edge, rows

PEACH, SALMON, CORAL = (238, 220, 192), (234, 180, 146), (230, 164, 130)
PALE, STUCCO, OCHRE = (226, 222, 204), (240, 236, 226), (226, 172, 108)
STRIPES = ((214, 186, 152), (190, 152, 122))


def pesco(f):
    """The tall pale house at the end: small barred windows, a red garage door."""
    L = f.L
    z = ground(f, 4.2, PEACH, ((2.0, 1.0, 1.1, "f_grata", 1.5), (4.8, 1.0, 1.1, "f_grata", 1.5), (8.9, 2.6, 2.5, "s_rimessa")), dado=(206, 200, 188))
    ax = tuple(L * (i + 0.5) / 4 for i in range(4))
    rows(f, z, f.z1, PEACH, CREAM, (Row(ax, 1.0, 1.0, 0.5, 0.2, frame=0.14, hat="flat", shut="p_bruna"), Row(ax, 1.0, 1.0, 0.46, 0.2, frame=0.14, shut="p_bruna"), Row(ax, 0.8, 0.95, 0.46, 0.2, frame=0.12, shut="p_bruna")))
    f.quoins(z, f.z1 - 0.3, CREAM, ((0.0, 1), (L, -1)), w=0.5, h=0.45, out=0.03)
    roof_edge(f, 0.7)


def giardino(f):
    """Set back behind its garden: scratched plaster, a wide arch, dark shutters under deep eaves."""
    L, G = f.L, f.G
    z = G + 4.6
    f.wall(f.z0, z, PALE, PLASTER, [(arch(left(f, 4.0), G, 3.4, 3.7), "passaggio"), (rect(left(f, 9.0), G + 1.0, 1.1, 1.7), "f_grata"), (rect(left(f, 11.8), G + 1.0, 1.1, 1.7), "f_grata")])
    f.band(z - 0.12, 0.22, 0.05, CREAM)
    ax = tuple(L * (i + 0.5) / 5 for i in range(5))
    rows(f, z, f.z1, (232, 226, 206), CREAM, (Row(ax, 1.0, 1.0, 0.54, 0.18, shut="p_scura"), Row(ax, 0.9, 1.0, 0.48, 0.2, shut="p_scura")), mat=PLASTER)
    for k in (z + 0.35, z + (f.z1 - z) * 0.55):              # the scratched bands
        f.relief(box(0.2, k, L - 0.2, k + 0.4), DEPTH - 0.01, DEPTH + 0.02, (222, 214, 196), mk.GRAFFITO)
    roof_edge(f, 1.2, (62, 48, 40))


def grigia(f):
    L = f.L
    z = ground(f, 3.8, (222, 218, 204), ((1.7, 1.8, 2.5, "saracinesca"), (4.4, 1.2, 2.5, "porta"), (7.2, 2.0, 2.5, "saracinesca")), dado=(196, 192, 182))
    ax = tuple(L * (i + 0.5) / 3 for i in range(3))
    rows(f, z, f.z1, (228, 224, 210), CREAM, (Row(ax, 1.0, 1.0, 0.62, 0.08, shut="p_scura", iron=(0, 2), bw=1.6), Row(ax, 1.0, 1.0, 0.56, 0.1, shut="p_scura", iron=(1,), bw=1.6), Row(ax, 0.85, 1.0, 0.5, 0.18, shut="p_scura")))
    roof_edge(f)


def tenda_verde(f):
    """The shop house: roller shutters under a long striped blind."""
    from morcote_centro import striped
    L = f.L
    z = ground(f, 3.7, (222, 222, 198), ((1.9, 2.8, 2.5, "saracinesca"), (4.5, 1.0, 2.4, "porta"), (6.6, 2.4, 2.5, "s_verdura")), trim=CREAM)
    ax = tuple(L * (i + 0.5) / 3 for i in range(3))
    rows(f, z, f.z1, (228, 226, 198), CREAM, (Row(ax, 1.0, 1.0, 0.64, 0.08, shut="p_salvia", iron=(0, 1, 2), bw=1.9), Row(ax, 1.0, 1.0, 0.56, 0.08, shut="p_salvia", iron=(1,), bw=1.9), Row(ax, 0.85, 1.0, 0.5, 0.18, shut="p_salvia")))
    roof_edge(f)
    striped(f, L / 2, f.G + 3.15, L - 0.6, 1.4, DEPTH, (92, 132, 92), (238, 234, 218), 0.45)


def palazzo(f):
    """The white palazzo: a ground floor of smooth blocks with arches behind iron fans, long balconies on brackets."""
    L, G = f.L, f.G
    z = G + 4.3
    n = 5
    ax = tuple(L * (i + 0.5) / n for i in range(n))
    holes = [(arch(left(f, a), G if i == 2 else G + 1.1, 1.5, 3.1 if i == 2 else 2.0), "vetrata" if i == 2 else "f_grata") for i, a in enumerate(ax)]
    f.wall(f.z0, z, STUCCO, CONCIO, holes, tile=4.0)
    for h, _ in holes:
        f.surround(h, CREAM, 0.16, 0.06, sill=0)
    f.band(z - 0.1, 0.24, 0.1, WHITE)
    rows(f, z, f.z1, STUCCO, WHITE, (Row(ax, 1.05, 1.05, 0.64, 0.08, frame=0.15, hat="flat", shut="p_grigia", run=(1.2, L - 1.2)), Row(ax, 1.0, 1.05, 0.58, 0.08, frame=0.14, shut="p_grigia", iron=(1, 3), bw=2.1),
                                     Row(ax, 0.7, 0.95, 0.46, 0.2, frame=0.12, shut="p_grigia")))
    f.quoins(z + 0.2, f.z1 - 0.3, WHITE, ((0.0, 1), (L, -1)), w=0.5, h=0.4, out=0.03)
    roof_edge(f)
    lantern(f, L * 0.4, G + 2.9)


def pizzeria(f):
    """The orange house with the arched windows; a low terrace with its wisteria before it."""
    L, G = f.L, f.G
    z = ground(f, 3.4, CORAL, ((1.8, 1.4, 2.4, "vetrata", 0.0, "arch"), (4.7, 1.4, 2.4, "vetrata", 0.0, "arch"), (7.6, 1.4, 2.4, "vetrata", 0.0, "arch")), trim=CREAM)
    ax = tuple(L * (i + 0.5) / 3 for i in range(3))
    rows(f, z, f.z1, CORAL, CREAM, (Row(ax, 1.0, 1.05, 0.62, 0.1, shape="arch", frame=0.16, shut="p_salvia", iron=(1,), bw=2.0), Row(ax, 0.9, 1.0, 0.5, 0.2, frame=0.14, shut="p_salvia")))
    f.quoins(z + 0.2, f.z1 - 0.3, CREAM, ((0.0, 1), (L, -1)), w=0.45, h=0.4, out=0.03)
    roof_edge(f)
    d, rng = f.d, np.random.default_rng(4)
    a, b, v = 0.5, L - 0.5, DEPTH + 1.7
    d.box(CONCIO, a, b, v - 0.3, v, G - 0.8, G + 0.75, (150, 146, 138), 4.0)
    d.box(STONE, a - 0.05, b + 0.05, v - 0.35, v + 0.05, G + 0.75, G + 0.83, mk.GRANITE, 2.0)
    d.box("mp_kit_metal", L / 2 - 1.5, L / 2 + 1.5, v - 0.05, v + 0.03, G + 0.95, G + 1.75, (44, 52, 56))
    f.sign("s_pizza", L / 2, G + 1.1, 2.4, 0.5, v + 0.03)
    for u in np.arange(a + 0.2, b, 1.55):
        d.tube("mp_kit_metal", [d.F.W(u, v - 0.15, G + 0.8), d.F.W(u, v - 0.15, G + 2.9)], 0.03, fc.IRON, k=5)
    for u in np.arange(a, b, 0.7):                           # the wisteria on its frame
        d.blob("mp_kit_sasso", d.F.W(u + rng.uniform(-0.2, 0.2), v - rng.uniform(0.1, 1.2), G + 2.95 + rng.uniform(-0.15, 0.2)), (0.6, 0.6, 0.34),
               tuple(int(c * rng.uniform(0.85, 1.1)) for c in (104, 122, 62)), rng, k=6)


def annesso(f):
    """The first house of the hotel: a grey door in its frame, one wide arched window with a basket of iron."""
    L, G = f.L, f.G
    z = ground(f, 3.9, SALMON, ((1.6, 0.9, 1.7, "f_media", 1.0), (4.0, 1.2, 2.5, "porta", 0.0, "arch"), (7.0, 1.9, 2.5, "vetrata", 0.7, "arch"), (10.4, 1.2, 1.7, "f_media", 1.0)), trim=CREAM)
    ax = (1.9, 4.9, 7.6, 10.4)
    rows(f, z, f.z1, SALMON, CREAM, (Row(ax, 1.0, 1.05, 0.62, 0.08, frame=0.15, hat="flat", shut="p_salvia", iron=(1, 2), bw=2.0), Row(ax, 0.9, 1.0, 0.52, 0.2, frame=0.14, shut="p_salvia")))
    f.quoins(z + 0.2, f.z1 - 0.3, CREAM, ((0.0, 1), (L, -1)), w=0.5, h=0.4, out=0.03)
    f.iron_balcony(left(f, 7.0), G + 0.66, 2.1, 0.25, slab=CREAM)
    roof_edge(f)
    lantern(f, 5.5, G + 2.7)


def basso(f):
    """The low annexe with plants on its roof."""
    L, G = f.L, f.G
    z = f.z1
    f.wall(f.z0, z, SALMON, PLASTER, [(rect(L / 2, G + 0.9, 1.3, 1.7), "f_grata")])
    f.surround(rect(L / 2, G + 0.9, 1.3, 1.7), CREAM, 0.15, 0.06, sill=0.1)
    f.d.box(STONE, -0.1, L + 0.1, 0.0, DEPTH + 0.25, z - 0.15, z + 0.1, CREAM, 2.0)
    lettering(f, "s_ristorante", L / 2, G + 3.0, 2.8, 0.42)
    rng = np.random.default_rng(6)
    for u in np.arange(0.4, L, 0.6):
        f.d.blob("mp_kit_sasso", f.d.F.W(u, 0.0, z + 0.45), (0.45, 0.45, 0.5), tuple(int(c * rng.uniform(0.8, 1.1)) for c in (74, 104, 52)), rng, k=6)


def comune(f):
    """The Casa Comunale: ochre, grey arched doors in a striped base, a painted frieze under the roof."""
    L, G = f.L, f.G
    n = max(3, int(round(L / 3.4)))
    ax = tuple(L * (i + 0.5) / n for i in range(n))
    z = ground(f, 4.5, STRIPES[0], [(a, 1.9, 3.2, "s_portone", 0.0, "arch") for a in ax], trim=CREAM)
    holes = [arch(left(f, a), G, 1.9, 3.2).buffer(0.16) for a in ax]
    for k in range(4):
        zz = G + 0.35 + k * 1.0
        g = box(0, zz, L, zz + 0.5)
        for h in holes:
            g = g.difference(h)
        f.relief(g, DEPTH - 0.01, DEPTH + 0.02, STRIPES[1])
    rows(f, z, f.z1 - 0.9, OCHRE, CREAM, (Row(ax, 1.1, 1.15, 0.58, 0.16, frame=0.18, hat="flat", shut="p_bruna", iron=(n // 2,), bw=2.6), Row(ax, 1.0, 1.1, 0.5, 0.2, frame=0.16, shut="p_bruna")))
    f.wall(f.z1 - 0.9, f.z1, (236, 214, 176))
    for u in np.arange(0.4, L, 0.9):
        f.relief(box(u - 0.18, f.z1 - 0.72, u + 0.18, f.z1 - 0.3), DEPTH - 0.01, DEPTH + 0.03, (178, 112, 74))
    f.band(f.z1 - 0.98, 0.14, 0.08, CREAM)
    f.quoins(z + 0.2, f.z1 - 1.1, CREAM, ((0.0, 1), (L, -1)), w=0.6, h=0.45, out=0.04)
    roof_edge(f, 1.0)


def comune_lago(f):
    comune(f)
    lettering(f, "s_comune", f.L / 2, f.G + 3.78, 5.0, 0.42)
    for s, stripes in ((-1, ((206, 40, 40), (240, 238, 230))), (1, ((206, 40, 40), (52, 92, 160)))):      # two flags
        u = f.L / 2 + s * 1.0
        W = f.d.F.W
        f.d.tube("mp_kit_metal", [W(u, DEPTH, f.G + 5.3), W(u, DEPTH + 1.7, f.G + 6.9)], 0.03, (214, 210, 200), k=5)
        for i, c in enumerate(stripes):
            a, b = 0.4 + i * 0.6, 1.0 + i * 0.6
            P = [W(u, DEPTH + a, f.G + 5.3 + a * 0.94), W(u, DEPTH + b, f.G + 5.3 + b * 0.94), W(u, DEPTH + b, f.G + 4.1 + b * 0.94), W(u, DEPTH + a, f.G + 4.1 + a * 0.94)]
            for q, nn in ((P, 1), (P[::-1], -1)):
                f.d.quad("mp_kit_metal", q, (*(nn * f.d.F.T), 0), [(0, 0)] * 4, c)


FACADES = (
    casa("ComuneLago", (3581.08, -7625.62), (3597.66, -7631.87), 285.4, comune_lago), casa("ComuneEst", (3597.66, -7631.87), (3602.2, -7619.41), 285.4, comune),
    casa("Pesco", (3639.8, -7640.0), (3651.3, -7637.1), 285.1, pesco), casa("Giardino", (3661.9, -7628.7), (3675.6, -7626.0), 284.9, giardino),
    casa("Grigia", (3676.2, -7627.4), (3685.1, -7625.6), 285.7, grigia), casa("TendaVerde", (3686.1, -7629.0), (3694.7, -7628.2), 284.8, tenda_verde),
    casa("Palazzo", (3694.7, -7628.2), (3709.2, -7627.3), 285.7, palazzo), casa("Pizzeria", (3709.2, -7624.4), (3718.6, -7623.6), 282.2, pizzeria),
    casa("Annesso", (3719.1, -7627.9), (3731.3, -7626.3), 283.2, annesso), casa("Basso", (3737.3, -7621.2), (3741.4, -7620.5), 279.0, basso),
)


def pictures(A, rng):
    A.put("saracinesca", fc.louvre(220, 240, (150, 150, 140)))
    A.put("s_rimessa", fc.louvre(240, 230, (158, 60, 48)))
    A.put("s_verdura", fc.shop(230, 240, rng, frame=(66, 98, 70)))
    A.put("s_portone", fc.louvre(180, 300, (150, 152, 148)))
    text(A, "s_pizza", "PIZZERIA DA UGO", 330, 66, (236, 234, 226), 40)
    text(A, "s_ristorante", "RISTORANTE", 300, 46, (150, 88, 60), 36, kit.SERIF)
    text(A, "s_comune", "CASA COMUNALE", 420, 40, (120, 74, 48), 34, kit.SERIF, sp=4)


def ovest_step(root, report=None):
    return bk.step("morcote_ovest", FACADES, mk.textures(1911, pictures), root, report, origin_z=272.0, near=60.0, mats=mk.materials)
