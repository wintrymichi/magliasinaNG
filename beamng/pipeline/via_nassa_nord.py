"""Via Nassa at Lugano from Piazza della Riforma to the little square of Via Cioccaro (2026-12-26): the bank with its white
front on the square, the four narrow houses beside it, the pale blue corner house, the long orange palace on nine arches and
the yellow one after it; opposite, the yellow house over the one wide arch, the granite one with the street clock, the house
with the plain balconies and the two that follow. Every name on the shops is made up. Photos: docs/lugano_foto.md.

Part of the finishing step "via_nassa" (via_nassa.py).
"""
import math
import numpy as np
from PIL import Image, ImageDraw
import case_kit as kit
import facciate as fc
import lugano_riva as lr
import piazza_dante as pd
from facciate import DEPTH, PLASTER, RUST, STONE
from lugano_riva import Row, even, floors
from portici import Arcade, Party, brackets, house

METAL = "mp_kit_metal"
WHITE, GRANITE, ROSE = (228, 224, 214), (142, 137, 129), (190, 158, 142)


# ------------------------------------------------------------------ the bank on the square
def bank(self, f, i):
    """Wall 0 looks on the street, plain and rose; wall 1 on the square, white stone with quoins and bowed balconies."""
    L, z0, z1 = f.L, self.ARC.top, self.Z1 - 0.15
    f.wall(z0, z0 + 0.7, (118, 112, 74), STONE)              # the carved green frieze
    for u in np.arange(0.35, L, 0.55):
        f.d.blob(STONE, f.d.F.W(u, DEPTH + 0.01, z0 + 0.35 + 0.1 * math.sin(u * 3)), (0.2, 0.05, 0.17), (142, 134, 92), np.random.default_rng(int(u * 9)), k=5)
    f.band(z0 + 0.7, 0.12, 0.1, WHITE, 0.0, L)
    z = z0 + 0.82
    top = Row(0.72, 0.85, 0.52, 0.3, frame=0.12, sill=0, band=False)
    if i == 1:
        r = Row(1, 1.0, 0.62, 0.16, frame=0.13, hat="curve", cell="f_scura", band=False)
        rows = [r, r._replace(run=(0.3, 0.62, "iron")), r._replace(iron=(0, 1, 2, 3), bw=2.0, hat=None), r._replace(iron=(0, 1, 2, 3), bw=2.0), top]
        floors(f, z, z1, (0.13, 0.36, 0.58, 0.86), rows, (226, 224, 218), WHITE)
        f.quoins(z, z1 - 0.6, WHITE, ((0.0, 1), (L, -1)), 0.62, 0.42, 0.07)
    else:
        r = Row(1, 0.85, 0.62, 0.16, frame=0, cell="f_scura", band=False)
        rows = [r, r._replace(iron=(1, 4), bw=1.9), r._replace(iron=(2,), bw=1.9), r, top]
        floors(f, z, z1, even(6, 0.03, 0.97), rows, (232, 184, 160), WHITE)
    H = (z1 - z) / 4.72
    f.band(z1 - 0.72 * H + 0.1, 0.1, 0.05, WHITE, 0.0, L)
    f.cornice(z1 - 0.1, 0.35, 0.95, (222, 196, 170))
    brackets(f, z1 - 0.1, 0.8, 0.5, (222, 196, 170), 0.8)
    if i == 1:
        f.sign("depositini", L * 0.24, self.ARC.top - 0.42, 4.6, 0.3)


def arancio(self, f, i):
    r = Row(1, 1.0, 0.6, 0.17, frame=0.12, shut="persiana_bruna", band=False)
    floors(f, self.ARC.top, self.Z1 - 0.2, even(2, 0.08, 0.92), [r._replace(iron=(0, 1), bw=1.7), r, r, r, r._replace(h=0.7)], (226, 152, 66), (214, 196, 160))
    lr.eaves(f, self.Z1 - 0.2, 1.0, 0.16, (92, 78, 66), (150, 122, 92))


def bianca(self, f, i):
    r = Row(1, 0.95, 0.55, 0.22, frame=0.0, cell="f_scura", band=False)
    floors(f, self.ARC.top, self.Z1 - 0.2, even(4, 0.04, 0.96), [r, r, r, r, r], (232, 232, 230), WHITE)
    f.d.box(PLASTER, -0.05, f.L + 0.05, 0, DEPTH + 1.25, self.Z1 - 0.2, self.Z1 + 0.05, kit.tint((226, 220, 208), kit.PLASTER_MEAN), 2.0)


def rossa(self, f, i):
    r = Row(1, 1.0, 0.6, 0.16, frame=0.1, cell="f_scura", band=False)
    floors(f, self.ARC.top, self.Z1 - 0.2, even(2, 0.06, 0.94), [r._replace(iron=(0, 1), bw=1.6), r._replace(iron=(0, 1), bw=1.6), r, r, r._replace(h=0.7)], (192, 72, 48), (206, 178, 156))
    lr.eaves(f, self.Z1 - 0.2, 0.9, 0.16, (92, 78, 66), (120, 74, 56))


# ------------------------------------------------------------------ the pale blue house at the corner of the lane
def azzurra(self, f, i):
    L, top = f.L, self.ARC.top
    n = {0: 2, 1: 3, 2: 1}[i]
    ax = even(n) if n > 1 else (0.5,)
    zm = top + 3.6
    f.band(top, 0.28, 0.22, (196, 200, 200), 0.0, L)
    r = Row(1, 1.0, 0.56, 0.24, frame=0.14, shut="persiana_chiara", cell="f_scura", sill=0.12)
    floors(f, top + 0.28, zm, ax, [r], (218, 220, 218), WHITE, mat=RUST)
    f.band(zm - 0.1, 0.2, 0.1, WHITE, 0.0, L)
    b = r._replace(h=1, k=0.66, up=0.1, hat="curve", band=False)
    own = tuple(range(n))
    floors(f, zm + 0.1, self.Z1 - 0.2, ax, [b, b._replace(iron=own[:2], bw=2.0), b._replace(hat="flat", iron=own[1:2], bw=2.4)], (184, 208, 224), WHITE)
    for u in ((0.28, L - 0.28) if i == 1 else ()):           # the slim columns at the corners
        f.pilaster(u, zm + 0.1, self.Z1 - 0.2, 0.42, (206, 218, 226), 0.12, WHITE, round_=True)
    lr.eaves(f, self.Z1 - 0.2, 1.05, 0.2, (84, 80, 78), WHITE)
    if i == 1:
        f.sign("turbiglione", L * 0.5, top - 0.5, 3.2, 0.42)
    if i == 2:
        f.sign("gabriellini", L * 0.5, top + 1.25, 0.95, 0.6)


# ------------------------------------------------------------------ the orange palace on nine arches
def palazzo(self, f, i):
    L, z0, z1 = f.L, self.ARC.top, self.Z1 - 0.2
    col, trim = (232, 160, 66), (222, 206, 176)
    if i == 2:                                               # the lane: courses of plaster below, three plain floors
        z = lr.street(f, 4.4, (224, 152, 70), [(0.2, 1.0, 2.6, "porta"), (0.55, 1.0, 1.9, "f_piccola"), (0.82, 1.0, 1.9, "f_piccola")], RUST, trim, self.G)
        floors(f, z, z1, even(3), [Row(1, 1.0, 0.56, 0.18, frame=0.12, sill=0.1)] * 4, col, trim)
        f.cornice(z1 - 0.1, 0.35, 0.8, trim)
        return
    f.band(z0 - 0.1, 0.2, 0.12, trim, 0.0, L)
    r = Row(1, 1.12, 0.64, 0.13, frame=0.2, cell="f_scura", sill=0.14, band=True)
    if i == 0:
        ax = [s / 9 + 1 / 18 for s in range(9)]
        rows = [r._replace(hat="flat", run=(0.24, 0.76, "stone"), stone=(0, 8), bw=2.6),
                r._replace(hat="curve", iron=(0, 2, 4, 6, 8), bw=2.1), r._replace(hat="flat", iron=(1, 3, 5, 7), bw=2.1), r._replace(h=0.82, k=0.62)]
        floors(f, z0 + 0.1, z1 - 0.55, ax, rows, col, trim)
        for s in (0.0, 3 / 9, 6 / 9, 1.0):                   # flat pale strips part the front
            u = min(max(f.x(s), 0.3), L - 0.3)
            f.pilaster(u, z0 + 0.1, z1 - 0.55, 0.5, trim, 0.08, trim)
    else:
        floors(f, z0 + 0.1, z1 - 0.55, (0.5,), [r._replace(shut="persiana_verde", hat="flat"), r._replace(shut="persiana_verde"), r._replace(shut="persiana_verde"), r._replace(h=0.82, k=0.62)], col, trim)
        f.quoins(z0 + 0.1, z1 - 0.6, trim, ((0.0, 1),), 0.6, 0.45, 0.07)
    f.wall(z1 - 0.55, z1, trim, STONE)
    f.cornice(z1 - 0.2, 0.42, 1.0, trim)
    brackets(f, z1 - 0.2, 0.85, 0.5, trim, 0.7)


def gialla(self, f, i):
    """The yellow palace with the green frames."""
    L, z0, z1 = f.L, self.ARC.top, self.Z1 - 0.2
    col, trim = (226, 176, 84), (204, 198, 160)
    r = Row(1, 1.05, 0.62, 0.14, frame=0.18, cell="f_media", shut="persiana_oliva", sill=0.12)
    if i == 1:                                               # towards the little square of the lake side
        z = lr.street(f, 4.5, (214, 164, 80), [(s, 1.7, 2.9, c) for s, c in zip(even(6), ("borse", "vetrina_b", "porta", "scarpe", "gioie", "uomo"))], RUST, trim, self.G)
        floors(f, z, z1, even(6), [r._replace(hat="flat"), r, r, r._replace(h=0.8)], col, trim)
    else:
        f.band(z0 - 0.1, 0.2, 0.12, trim, 0.0, L)
        rows = [r._replace(hat="flat", run=(0.0, 0.36, "stone"), iron=(4, 5), bw=2.1), r._replace(hat="flat", iron=(0, 2, 4), bw=2.0),
                r._replace(iron=(1, 3, 5), bw=2.0), r._replace(h=0.8)]
        floors(f, z0 + 0.1, z1 - 0.4, even(6), rows, col, trim)
        f.wall(z1 - 0.4, z1, col)
    f.quoins(z0 + 0.1, z1 - 0.4, (214, 164, 80), ((0.0, 1), (L, -1)), 0.7, 0.45, 0.07)
    f.cornice(z1 - 0.15, 0.36, 0.95, (222, 198, 140))
    brackets(f, z1 - 0.15, 0.8, 0.45, (222, 198, 140), 0.66)


# ------------------------------------------------------------------ the other side of the street
def crema(self, f, i):
    """One wide arch, a long balcony on two big brackets, yellow above."""
    L, z0, z1 = f.L, self.ARC.top, self.Z1 - 0.2
    r = Row(1, 1.15, 0.64, 0.12, frame=0.2, cell="f_scura", sill=0.12)
    floors(f, z0, z1, even(2, 0.06, 0.94), [r._replace(run=(0.02, 0.98, "iron"), hat="flat"), r._replace(hat="curve"), r._replace(iron=(0, 1), bw=1.9), r, r._replace(h=0.72, k=0.56)],
           (240, 202, 104), WHITE)
    for u in (0.9, L - 0.9):
        f.d.box(STONE, u - 0.2, u + 0.2, DEPTH, DEPTH + 0.85, z0 - 0.3, z0 + 0.32, ROSE, 2.0, skip=("-v",))
        f.d.box(STONE, u - 0.2, u + 0.2, DEPTH, DEPTH + 0.45, z0 - 0.7, z0 - 0.3, ROSE, 2.0, skip=("-v",))
    f.cornice(z1 - 0.1, 0.32, 0.8, WHITE)
    f.sign("montebianco", L * 0.3, z0 - 0.85, 2.4, 0.4)


PINK = (204, 178, 160)


def granito(self, f, i):
    """Smooth rose granite with tall slots of windows, two orange floors, a wide dark roof edge."""
    L, z0, z1 = f.L, self.ARC.top, self.Z1 - 0.2
    if i == 2:
        z = lr.street(f, z0 - self.G, PINK, [(s, 2.0, 2.9, c) for s, c in zip(even(5), ("scarpe", "vetrina_b", "scura", "borse", "vetrina"))], STONE, None, self.G)
    else:
        z = z0
    n = {0: 5, 1: 1, 2: 7}[i]
    zm = z + 5.6
    ax = even(n) if n > 1 else (0.5,)
    r = Row(1, 1.1, 0.74, 0.14, frame=0.0, cell="f_scura", sill=0, band=False)
    f.band(z, 0.16, 0.1, PINK, 0.0, L)
    floors(f, z + 0.16, zm, ax, [r, r], PINK, PINK, mat=STONE)
    for a in ax:                                             # raised jambs from the foot to the head of both rows
        for s in (-1, 1):
            f.d.box(STONE, f.x(a) + s * 0.72 - 0.14, f.x(a) + s * 0.72 + 0.14, DEPTH, DEPTH + 0.1, z + 0.2, zm - 0.2, (214, 190, 172), 2.0, skip=("-v",))
    f.band(zm - 0.1, 0.2, 0.1, PINK, 0.0, L)
    floors(f, zm + 0.1, z1, ax, [r._replace(k=0.6, frame=0.14), r._replace(k=0.6, frame=0.14)], (222, 134, 82), (206, 184, 166))
    lr.eaves(f, z1, 0.9, 0.2, (88, 74, 66), (150, 104, 74))


def orologio(self):
    a, b = self.LINE[0], self.LINE[1]
    with self.on(a, b) as f:                                 # on the pier at the corner of the lane
        self.clock(f, f.L - 0.2, self.ARC.top + 0.4, 0.48)
        f.sign("ermetico", f.L * 0.62, self.ARC.top - 0.55, 2.2, 0.42)


def balconi(self, f, i):
    """The plastered house of the fifties: travertine arches, plain windows, a stack of plain balconies at the corner."""
    L, z0, z1 = f.L, self.ARC.top, self.Z1 - 0.2
    col, trav = (238, 194, 128), (206, 186, 164)
    r = Row(1, 1.1, 0.58, 0.22, frame=0.0, cell="f_scura", sill=0.08, band=False)
    if i == 0:
        z = lr.street(f, z0 - self.G, trav, [(0.82, 2.2, 2.9, "gioie"), (0.55, 1.1, 2.4, "porta"), (0.25, 2.2, 2.9, "scura")], "mp_kit_lastre", None, self.G)
        floors(f, z, z1, even(4, 0.03, 0.97), [r] * 4, col, trav)
        f.sign("sassello", L * 0.88, z0 - 1.1, 1.0, 0.44, mat="mp_kit_atlas")
    else:
        floors(f, z0, z1, [0.1, *even(5, 0.2, 1.0)], [r] * 4, col, trav)
        H = (z1 - z0) / 4
        for k in range(4):
            self.slab(f, f.x(0.1), z0 + k * H + 0.12, 2.9, 1.25, (230, 190, 130))
        f.sign("omegone", L * 0.4, z0 - 0.62, 2.0, 0.4)
    lr.eaves(f, z1, 0.75, 0.16, (120, 108, 96), None)


def crema2(self, f, i):
    L, z0, z1 = f.L, self.ARC.top, self.Z1 - 0.2
    r = Row(1, 1.05, 0.6, 0.17, frame=0.14, cell="f_media", shut="persiana_bruna", sill=0.12)
    f.band(z0 - 0.1, 0.2, 0.1, WHITE, 0.0, L)
    floors(f, z0 + 0.1, z1, even(6), [r._replace(hat="flat", iron=(1, 4), bw=2.0), r._replace(iron=(1, 4), bw=2.0), r, r._replace(h=0.85)], (238, 218, 170), WHITE)
    lr.eaves(f, z1, 0.8, 0.18, (110, 92, 78), (150, 128, 104))
    f.sign("guccioli", L * 0.5, z0 - 0.62, 1.9, 0.42)


def grigia(self, f, i):
    """The tall pale house at the little square."""
    L, z0, z1 = f.L, self.ARC.top, self.Z1 - 0.2
    r = Row(1, 1.1, 0.62, 0.15, frame=0.14, cell="f_scura", sill=0.1)
    if i == 1:
        z = lr.street(f, z0 - self.G, (206, 204, 198), [(0.5, 3.8, 3.0, "uomo")], STONE, None, self.G)
        floors(f, z, z1, (0.25, 0.75), [r] * 5, (232, 230, 222), WHITE)
    else:
        floors(f, z0, z1, even(3), [r._replace(run=(0.1, 0.9, "iron")), r, r._replace(iron=(1,), bw=2.2), r, r], (232, 230, 222), WHITE)
    f.cornice(z1 - 0.1, 0.32, 0.7, WHITE)


# ------------------------------------------------------------------ the houses
A = Arcade()
P_BANK = Party((6296.6, 1435.8), (6305.7, 1422.1), [(0, 293.4), (0.25, 295.8), (0.59, 295.9), (1, 292.1)], 277.3)
P_ARAN = Party((6291.5, 1432.4), (6303.8, 1413.2), [(0, 291.4), (0.1, 291.4), (0.13, 295.1), (0.25, 296.1), (0.94, 296.1), (0.97, 293.3), (1, 293.3)], 277.2)
P_BIAN = Party((6283.7, 1427.2), (6297.0, 1406.9), [(0, 291.4), (0.1, 291.4), (0.13, 295.2), (0.25, 295.9), (0.34, 297), (0.38, 295.9), (0.72, 295.9), (0.75, 297.7), (1, 294.7)], 277.2)
P_BLU = Party((6279.0, 1424.0), (6290.8, 1406.9), [(0, 290.4), (0.13, 290.4), (0.16, 294.5), (0.41, 297), (0.44, 295.7), (0.84, 295.6), (0.94, 296.8), (1, 296.4)], 277.0)
P_BLU2 = Party((6274.9, 1420.9), (6281.5, 1411.0), [(0, 292.3), (0.19, 293.7), (0.22, 294.3), (0.72, 297.1), (0.75, 295.7), (1, 294.7)], 277.0)
P_W01 = Party((6270.0, 1439.5), (6263.4, 1441.1), [(0, 291), (0.22, 291.4), (0.29, 292.3), (0.9, 294.3), (1, 294.3)], 277.2)
P_W23 = Party((6257.8, 1403.5), (6243.1, 1406.9), [(0, 291.6), (0.07, 291.9), (0.1, 294.8), (0.53, 296.5), (1, 294.9)], 277.3)
P_W34 = Party((6252.5, 1385.9), (6238.8, 1389.1), [(0, 293), (0.13, 293.1), (0.16, 295.8), (0.5, 297.5), (1, 295.2)], 277.3)

CASE = (
    house("Depositi", [(6296.6, 1435.8), (6310.1, 1445.0), (6318.2, 1432.4)], (5, 4), 293.3,
          A._replace(top=277.6, spring=2.55, rise=1.5, post="pier", r=0.33, wall=(230, 222, 208), stone=(168, 160, 150), end=0.4, shops=("porta_ottone", "scura", "vetrina_b"), back=(214, 206, 190), close="b"),
          bank, [P_BANK], G=272.7),
    house("Arancio", [(6291.5, 1432.4), (6296.6, 1435.8)], (1,), 291.3, A._replace(top=277.8, spring=2.6, rise=1.7, wall=(226, 152, 66), post="pier"), arancio, [P_ARAN], G=272.7),
    house("Bianca", [(6283.7, 1427.2), (6291.5, 1432.4)], (2,), 290.4, A._replace(top=277.8, spring=2.6, rise=1.6, wall=(232, 232, 230), post="pier", r=0.3, stone=(176, 170, 162)), bianca, [P_BIAN], G=272.8),
    house("Rossa", [(6279.0, 1424.0), (6283.7, 1427.2)], (1,), 290.4, A._replace(top=277.8, spring=2.6, rise=1.7, wall=(192, 72, 48), post="pier", stone=ROSE), rossa, [], G=272.8),
    house("Azzurra", [(6273.4, 1408.5), (6268.6, 1414.0), (6274.9, 1420.9), (6279.0, 1424.0)], (2, 3, 1), 292.2,
          A._replace(top=277.35, spring=3.05, rise=0.95, post="leaf", r=0.27, wall=(214, 218, 220), mat=STONE, stone=(204, 152, 138), cap=(222, 214, 198), ring=WHITE, key=True,
                     shops=("turbo", "gioie", "turbo"), back=(36, 36, 38), close="a"), azzurra, [P_BLU, P_BLU2], G=272.8),
    lr.bow("AzzurraBalcone", [(6270.6, 1411.7), (6268.6, 1414.0), (6272.6, 1418.4)], [(281.15, 0.2, 1.05, (206, 206, 200), "iron")]),
    house("Arcate", [(6256.6, 1380.0), (6267.9, 1408.0), (6271.7, 1405.0), (6278.0, 1400.0)], (9, 1, None), 292.6,
          A._replace(top=278.1, spring=3.1, rise=1.5, r=0.3, wall=(232, 160, 66), stone=(150, 144, 134), ring=(222, 206, 176), key=True, ceil=(236, 190, 110),
                     shops=("felippo", "gioie", "felippo", "borse"), back=(196, 116, 48), close="ab"), palazzo, [], G=273.0),
    house("Gialla", [(6247.3, 1357.3), (6255.0, 1376.3), (6274.2, 1367.3)], (6, None), 290.4,
          A._replace(top=277.9, spring=2.95, rise=1.45, r=0.29, wall=(226, 176, 84), stone=(158, 150, 138), ring=(214, 200, 150), key=True, ceil=(232, 206, 140), close="ab", back=(150, 116, 66)), gialla, [], G=273.1),
    house("Crema", [(6271.6, 1446.3), (6270.0, 1439.5)], (1,), 290.8, A._replace(top=278.2, spring=2.5, rise=1.9, r=0.35, end=0.45, wall=(236, 210, 154), post="col", stone=ROSE, shops=("ermete", "ermete"), back=(40, 36, 34), close="a"),
          crema, [P_W01], G=273.4),
    house("Granito", [(6270.0, 1439.5), (6267.8, 1428.9), (6264.4, 1429.6), (6249.0, 1432.7)], (3, 1, None), 291.0,
          A._replace(top=278.6, spring=2.9, rise=1.5, r=0.36, end=0.5, wall=PINK, mat=STONE, stone=(214, 186, 164), key=True, shops=("ermete", "borse", "ermete"), back=(52, 46, 42), close="b"),
          granito, [], G=273.4, more=orologio),
    house("Balconi", [(6247.3, 1424.6), (6262.3, 1421.5), (6257.8, 1403.5)], (None, 5), 291.4,
          A._replace(top=278.0, spring=2.8, rise=1.5, post="pier", r=0.34, wall=(206, 186, 164), mat="mp_kit_lastre", stone=(206, 186, 164), close="a"), balconi, [P_W23], G=273.2),
    house("Crema2", [(6257.8, 1403.5), (6252.5, 1385.9)], (5,), 292.2, A._replace(top=277.9, spring=2.8, rise=1.45, r=0.29, wall=(232, 214, 174), stone=(138, 136, 134), shops=("guccio", "scarpe", "guccio", "borse")), crema2, [P_W34], G=273.1),
    house("Grigia", [(6252.5, 1385.9), (6250.3, 1378.2), (6243.9, 1380.0)], (2, None), 295.2, A._replace(top=277.9, spring=2.75, rise=1.4, r=0.38, wall=(226, 224, 218), stone=(124, 124, 126), shops=("guccio", "guccio"), close="b"),
          grigia, [], G=273.2),
)


# ------------------------------------------------------------------ pictures
def round_clock(s=220):
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([2, 2, s - 3, s - 3], fill=(86, 88, 92, 255))
    d.ellipse([14, 14, s - 15, s - 15], fill=(240, 240, 236, 255))
    c, fnt = s / 2, kit.font(kit.INTER_B, 26)
    for i in range(1, 13):
        a = math.radians(30 * i)
        d.text((c + math.sin(a) * s * 0.34, c - math.cos(a) * s * 0.34), str(i), font=fnt, fill=(30, 30, 32), anchor="mm")
    for deg, r, w in ((95, 0.22, 9), (42, 0.32, 6)):
        a = math.radians(deg)
        d.line([(c, c), (c + math.sin(a) * r * s, c - math.cos(a) * r * s)], fill=(24, 24, 26), width=w)
    return im


def named(rng, name, frame, light, size=30, font=kit.INTER_B, warm=(150, 96, 44), kind="gioie"):
    """A dark shop front with its name over the window."""
    im = shop(rng, kind, frame)
    im = Image.blend(im, Image.new("RGBA", im.size, warm + (255,)), 0.16)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 300, 44], fill=frame)
    d.rectangle([0, 296, 300, 330], fill=frame)
    d.text((150, 23), name, font=kit.font(font, size), fill=light, anchor="mm")
    return im


def shop(rng, kind, frame, wall=(188, 172, 146)):
    """A show window with goods: "borse" bags, "scarpe" shoes, "gioie" jewellery on busts, "uomo" suits, "libri" books."""
    w, h = 300, 330
    im = Image.new("RGBA", (w, h), frame + (255,))
    g = Image.new("RGB", (w - 16, h - 24), wall)
    d = ImageDraw.Draw(g)
    W, H = g.size
    for y in range(H):
        t = 0.62 + 0.42 * (1 - y / H)
        d.line([(0, y), (W, y)], fill=tuple(min(255, int(c * t)) for c in wall))
    pick = lambda P: P[int(rng.integers(len(P)))]
    if kind in ("borse", "scarpe", "libri"):
        rows = {"borse": 3, "scarpe": 4, "libri": 5}[kind]
        for r in range(rows):
            y = int(H * (0.3 + 0.62 * (r + 1) / rows)) - 14
            x = 12
            while x < W - 30:
                c = pick(((112, 58, 34), (36, 34, 36), (150, 34, 40), (206, 178, 132), (54, 74, 92), (228, 220, 206)))
                if kind == "borse":
                    e = int(rng.integers(34, 52))
                    d.arc([x + e * 0.25, y - 44, x + e * 0.75, y - 12], 180, 360, fill=c, width=3)
                    d.polygon([(x + 3, y - 28), (x + e - 3, y - 28), (x + e, y), (x, y)], fill=c)
                    d.rectangle([x + e / 2 - 3, y - 20, x + e / 2 + 3, y - 14], fill=(214, 184, 104))
                    x += e + int(rng.integers(14, 34))
                elif kind == "scarpe":
                    d.polygon([(x, y - 18), (x + 9, y - 17), (x + 17, y - 9), (x + 30, y - 4), (x + 30, y), (x + 12, y - 1), (x + 5, y - 7), (x + 3, y), (x, y)], fill=c)
                    x += int(rng.integers(38, 52))
                else:
                    e = int(rng.integers(18, 30))
                    d.rectangle([x, y - 34, x + e, y], fill=c)
                    d.rectangle([x + 4, y - 27, x + e - 4, y - 21], fill=(236, 230, 214))
                    x += e + int(rng.integers(3, 16))
            d.rectangle([4, y, W - 4, y + 4], fill=(236, 226, 204))
    elif kind == "gioie":
        d.rectangle([0, 0, W, H * 0.34], fill=tuple(int(c * 0.55) for c in wall))
        d.rectangle([0, H * 0.72, W, H], fill=(46, 42, 40))
        for i in range(5):
            x, y = 30 + i * 56, H * (0.72 - 0.05 * (i % 2))
            d.ellipse([x - 7, y - 66, x + 7, y - 46], fill=(40, 40, 46))
            d.polygon([(x - 5, y - 50), (x + 5, y - 50), (x + 21, y - 30), (x + 17, y), (x - 17, y), (x - 21, y - 30)], fill=(40, 40, 46))
            d.arc([x - 12, y - 52, x + 12, y - 22], 0, 180, fill=(246, 226, 160), width=3)
        for i in range(9):
            d.ellipse([14 + i * 31, H * 0.78, 24 + i * 31, H * 0.78 + 8], fill=(238, 214, 140))
    else:
        for x, c in ((52, (44, 50, 66)), (142, (92, 84, 74)), (228, (36, 36, 38))):
            d.polygon([(x - 30, 104), (x - 10, 92), (x + 10, 92), (x + 30, 104), (x + 26, 190), (x - 26, 190)], fill=c)
            d.polygon([(x - 8, 92), (x + 8, 92), (x, 128)], fill=(236, 236, 232))
            d.line([(x, 96), (x, 126)], fill=(140, 40, 44), width=3)
            d.rectangle([x - 20, 190, x - 3, 278], fill=c)
            d.rectangle([x + 3, 190, x + 20, 278], fill=c)
            d.ellipse([x - 9, 64, x + 9, 90], fill=(222, 212, 198))
        d.rectangle([0, 278, W, H], fill=(108, 92, 76))
    for x in range(20, W, 44):
        d.ellipse([x, 6, x + 10, 12], fill=(255, 248, 226))
    sky = kit.glass(W, H, rng, base=(60, 72, 84), sky=80)
    im.paste(Image.blend(g, sky.convert("RGB"), 0.2), (8, 16))
    return im


def shops(A, rng):
    """The show windows of the street, so that the same one does not stand beside itself."""
    for k, frame, wall in (("borse", (34, 32, 32), (204, 186, 156)), ("scarpe", (96, 90, 82), (214, 204, 186)), ("gioie", (30, 40, 36), (178, 150, 116)),
                           ("uomo", (44, 34, 28), (176, 158, 132)), ("libri", (58, 72, 62), (188, 168, 138))):
        A.put(k, shop(rng, k, frame, wall))


def pictures(A, rng):
    lr.cells(A, rng)
    shops(A, rng)
    for k, c in (("bruna", (96, 72, 54)), ("chiara", (206, 206, 206)), ("verde", (74, 96, 78)), ("oliva", (128, 134, 100))):
        A.put("persiana_" + k, fc.louvre(60, 230, c))
    A.put("orologio_tondo", round_clock())
    A.put("porta_ottone", fc.panel_door(200, 330, (176, 124, 52)))
    A.put("turbo", named(rng, "TURBIGLIONE", (22, 24, 28), (206, 182, 122), 34, kit.SERIF))
    A.put("felippo", named(rng, "PATEK FELIPPO", (26, 42, 34), (214, 196, 140), 28, kit.SERIF, (214, 92, 20)))
    A.put("ermete", named(rng, "ERMETICO", (24, 22, 22), (222, 188, 104), 32, kit.SERIF, (220, 90, 40), "borse"))
    A.put("guccio", named(rng, "GUCCIOLI", (34, 32, 30), (244, 226, 176), 34, kit.SERIF, kind="borse"))
    im = Image.new("RGBA", (120, 100), (0, 0, 0, 0))         # a plain railing
    d = ImageDraw.Draw(im)
    for x in range(3, 120, 11):
        d.rectangle([x, 0, x + 3, 100], fill=(84, 86, 88, 255))
    d.rectangle([0, 92, 120, 99], fill=(84, 86, 88, 255))
    A.put("sbarre", im)
    im = Image.new("RGBA", (170, 72), (236, 234, 228, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([3, 3, 166, 68], outline=(90, 90, 92), width=2)
    for y, t in ((24, "CONTRADA"), (48, "DI SASSELLO")):
        d.text((85, y), t, font=kit.font(kit.INTER_B, 20), fill=(50, 50, 54), anchor="mm")
    A.put("sassello", im)
    im = Image.new("RGBA", (150, 96), (236, 196, 60, 255))
    d = ImageDraw.Draw(im)
    d.text((75, 36), "GABRIELLINI", font=kit.font(kit.SERIF, 21), fill=(30, 30, 30), anchor="mm")
    d.text((75, 66), "abiti d'altri tempi", font=kit.font(kit.SERIF, 14), fill=(30, 30, 30), anchor="mm")
    A.put("gabriellini", im)
    T = lr.text
    T(A, "depositini", "BANCA DEI DEPOSITINI", 460, 34, (46, 44, 42), 32)
    T(A, "turbiglione", "TURBIGLIONE", 340, 50, (150, 138, 108), 46, kit.SERIF)
    T(A, "ermetico", "ERMETICO", 260, 50, (70, 52, 38), 44, kit.SERIF, sp=2)
    T(A, "montebianco", "MONTEBIANCO", 280, 48, (40, 38, 38), 38, kit.SERIF)
    T(A, "omegone", "OMEGONE", 240, 48, (150, 34, 34), 42, kit.SERIF)
    T(A, "guccioli", "GUCCIOLI", 230, 48, (60, 50, 40), 42, kit.SERIF)


def textures():
    rng = np.random.default_rng(1404)
    return pd.files(rng), pd.packed(rng, pictures)


def nord_step(root, report=None):
    return kit.run_step("nassa_nord", CASE, textures, root, report, origin_z=273.0, near=60.0, mats=pd.materials)


