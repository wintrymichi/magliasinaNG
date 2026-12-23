"""Piazza della Riforma at Lugano by hand from free photos (2026-12-23, michi: "cerca un po' di foto libere a lugano"):
the Palazzo Civico (town hall, 1844) and the fronts round the square, in relief on the survey's own buildings (facciate.py).

Photos (draft release foto-lugano, never in git): Wikimedia Commons, all freely licensed, above all "Palazzo Civico
Lugano (2026)", "Credit Suisse in Lugano", "Piazza Riforma a Lugano", "Piazza Riforma, Lugano 3 / 6 / 7", "Via Nassa 3 a
Lugano, facciata su Piazza della Riforma (2026)"; Mapillary 2019-2024 for the lake side and the lane west of the town hall.
Everything is drawn here: no photo is used as a texture. Company names are parodies.

From the photos: the town hall is a yellow neoclassical palace on a base of grey granite and white blocks, three arched
halls between columns, a pediment with a clock and statues; round the square, clockwise: the white bank with the arcade
of pink columns and the red geraniums, the narrow rose tower with balconies, the yellow restaurant with grey shutters and a
diamond band, the pink café, the ochre and rose houses to the east, the white palace towards the lake; to the west the
marble house of 1902 with its wrought iron balconies and the red one with its frames of stucco.
"""
import numpy as np
from shapely.geometry import Polygon, box
from PIL import Image, ImageDraw
import case_kit as kit
import facciate as fc
from facciate import DEPTH, GLASS, STONE, RUST, PLASTER, arch, lunette, rect, segment_arch

GRANITE, WHITE, YELLOW = (172, 172, 174), (232, 228, 216), (248, 200, 132)
TRIM, COLUMN = (206, 202, 194), (190, 182, 182)


# ------------------------------------------------------------------ the town hall
def civico_front(f):
    """The front on the square, placed on the photo "Palazzo Civico Lugano (2026)" (pixels of 1600 x 1200)."""
    L, G, T = f.L, 273.0, 290.0
    X = lambda px: L * (1 - (px - 62) / 1468.0)
    Z = lambda py: G + (1005 - py) / 780.0 * (T - G)
    W = lambda px: px / 1468.0 * L
    d = f.d
    R = lambda x0, x1, y0, y1: box(X(x1), Z(y1), X(x0), Z(y0))
    # the base: granite below, white blocks above
    low = [(R(735, 862, 748, 1010).intersection(arch(X(798), Z(1010), W(127), Z(748) - Z(1010))), "portone"),
           (R(602, 662, 862, 1010), "cancello"), (R(938, 1000, 862, 1010), "cancello"), (R(1100, 1200, 845, 1010), "vetrina"),
           (R(1335, 1435, 842, 1010), "porta_scura"), (R(400, 500, 845, 1010), "vetrina"), (R(165, 265, 845, 1010), "vetrina")]
    door = low[0][0]
    f.wall(f.z0, Z(815), GRANITE, RUST, [(h, c) for h, c in low])
    small = [(R(cx - 24, cx + 24, 755, 805), "f_piccola") for cx in (212, 450, 1148, 1384)]
    f.wall(Z(815), Z(690), WHITE, RUST, [(door, None), *small])
    f.band(Z(835), Z(815) - Z(835), 0.08, TRIM, X(735), X(62) + 0.08)
    f.band(Z(835), Z(815) - Z(835), 0.08, TRIM, X(1530) - 0.08, X(862))
    for cx in (212, 450, 1148, 1384):
        o = lunette(X(cx), Z(815), W(82))
        f.relief(o.difference(lunette(X(cx), Z(815), W(66))), DEPTH, DEPTH + 0.07, TRIM)
        f.relief(lunette(X(cx), Z(815), W(66)).difference(rect(X(cx), Z(805), W(62), Z(748) - Z(805))), DEPTH, DEPTH + 0.02,
                 (246, 212, 140))
        f.relief(rect(X(cx), Z(752), W(22), 0.6), DEPTH, DEPTH + 0.14, TRIM)
    f.relief(arch(X(798), Z(1010), W(160), Z(732) - Z(1010)).difference(door), DEPTH, DEPTH + 0.1, TRIM)
    for cx in (628, 967):                                    # the trophies either side of the portal
        d.blob(STONE, d.F.W(X(cx), DEPTH, Z(757)), (0.5, 0.18, 0.62), TRIM, np.random.default_rng(3), k=7)
    f.cornice(Z(690), Z(668) - Z(690), 0.35, TRIM)
    # the main floor: yellow, three halls with a door window and a fanlight, two rows of windows at the ends
    halls = [457, 795, 1138]
    holes = []
    for cx in halls:
        holes += [(R(cx - 48, cx + 48, 483, 640), "f_alta"), (lunette(X(cx), Z(447), W(60)), "f_lunetta")]
    niches = [(arch(X(cx), Z(597), W(46), Z(488) - Z(597)), None) for cx in (630, 962)]
    ends = []
    for cx in (217, 1372):
        ends += [(R(cx - 24, cx + 24, 340, 430), "f_media"), (R(cx - 26, cx + 26, 530, 632), "f_media")]
    f.wall(Z(668), T, YELLOW, PLASTER, holes + niches + ends)
    for h, _ in niches:
        f.plate(d, STONE, h, GLASS, (216, 170, 84))
    for cx in (630, 962):
        f.figure(X(cx), DEPTH * 0.72, Z(597), Z(497) - Z(597))
        f.relief(R(cx - 30, cx + 30, 373, 421), DEPTH, DEPTH + 0.07, TRIM)
        d.blob(STONE, d.F.W(X(cx), DEPTH + 0.05, Z(397)), (0.45, 0.1, 0.4), (186, 182, 174), np.random.default_rng(8), k=7)
    for cx in halls:
        c = X(cx)
        f.relief(R(cx - 88, cx + 88, 445, 640).difference(R(cx - 50, cx + 50, 483, 640)), DEPTH, DEPTH + 0.05, TRIM)
        f.relief(lunette(c, Z(447), W(90)).difference(lunette(c, Z(447), W(62))), DEPTH, DEPTH + 0.1, TRIM)
        f.band(Z(450), 0.16, 0.12, TRIM, c - W(90), c + W(90))
        f.balustrade(c - W(72), c + W(72), Z(668), Z(632) - Z(668), DEPTH + 0.16, TRIM)
        d.box(STONE, c - W(70), c + W(70), DEPTH, DEPTH + 0.02, Z(343), Z(326), TRIM, skip=("-v",))
    for i, cx in enumerate((217, 1372)):
        f.surround(ends[2 * i][0], TRIM, 0.2, 0.07)
        f.surround(ends[2 * i + 1][0], TRIM, 0.2, 0.08, hat="flat")
        f.balustrade(X(cx) - W(36), X(cx) + W(36), Z(668), Z(635) - Z(668), DEPTH + 0.1, TRIM)
    for cx in (101, 341, 1251, 1490):
        f.pilaster(X(cx), Z(632), Z(305), W(36), COLUMN)
    for cx in (564, 695, 898, 1027):
        f.pilaster(X(cx), Z(632), Z(305), W(32), COLUMN, out=0.3, round_=True)
    for a, b in ((62, 122), (318, 365), (530, 595), (668, 720), (873, 922), (1005, 1065), (1228, 1290), (1470, 1530)):
        d.box(STONE, X(b), X(a), DEPTH, DEPTH + 0.3, Z(668), Z(632), TRIM, 2.0, skip=("-v",))
    # architrave, frieze with the inscription, cornice
    f.band(Z(305), Z(284) - Z(305), 0.16, TRIM)
    f.band(Z(305), Z(284) - Z(305), 0.62, TRIM, X(1042), X(545))
    d.box(PLASTER, X(1042), X(545), DEPTH, DEPTH + 0.5, Z(284), Z(250), kit.tint(YELLOW, kit.PLASTER_MEAN), 2.0, skip=("-v",))
    f.sign("iscrizione", X(793), Z(280), W(460), W(18), DEPTH + 0.47)
    f.cornice(Z(250), T - Z(250), 0.75, TRIM, dentil=0.55)
    # the pediment with the clock, the statues and the arms of the town
    a, b, m, z, top = X(1078), X(502), X(790), T, Z(97)
    tri = Polygon([(a, z), (b, z), (m, top)])
    inner = Polygon([(a + 1.7, z + 0.32), (b - 1.7, z + 0.32), (m, top - 0.62)])
    f.relief(inner, 0.2, DEPTH + 0.5, YELLOW, RUST)
    f.relief(tri.difference(inner), 0.2, DEPTH + 1.0, TRIM)
    f.sign("orologio", m, Z(214), W(58), W(58), DEPTH + 0.5)
    for s in (-1, 1):
        d.blob(STONE, d.F.W(m + s * 1.55, DEPTH + 0.55, Z(203)), (0.95, 0.2, 0.36), TRIM, np.random.default_rng(5), k=7)
        f.figure(m + s * W(236), DEPTH + 0.4, Z(178), 2.3)
        f.figure(m + s * W(68), DEPTH + 0.4, Z(130), 1.6)
    f.relief(Polygon([(m - .6, Z(92)), (m + .6, Z(92)), (m + .7, Z(40)), (m, Z(5)), (m - .7, Z(40))]), DEPTH + 0.2, DEPTH + 0.6, TRIM)
    # the shield of the town over the portal, the flagpole
    f.sign("stemma", X(797), Z(722), W(62), W(84), DEPTH + 0.3)
    d.tube("mp_kit_metal", [d.F.W(X(797), DEPTH + 0.35, Z(640)), d.F.W(X(790), DEPTH + 2.3, Z(445))], 0.04, (150, 40, 40), k=6)


def civico_side(n_axes, awnings=False):
    """The other three sides: the same base and yellow floors, plain windows with green-grey shutters."""
    def draw(f):
        L, G, T = f.L, 272.4, 290.0
        us = [L * (i + 0.5) / n_axes for i in range(n_axes)]
        low, mezz = [], []
        for i, u in enumerate(us):
            shape = arch(u, G, 1.9, 3.7) if i % 4 == 2 else rect(u, G + (0.0 if i % 4 == 0 else 1.2), 1.5, 3.4 if i % 4 == 0 else 2.0)
            low.append((shape, "porta_scura" if i % 4 in (0, 2) else "cancello"))
            mezz.append((arch(u, G + 5.4, 1.5, 1.5), "f_piccola"))
        f.wall(f.z0, G + 1.0, GRANITE, RUST, low)
        f.wall(G + 1.0, G + 7.7, WHITE, RUST, low + mezz)
        for h, _ in mezz:
            f.relief(fc.around(h, 0.16), DEPTH, DEPTH + 0.05, TRIM)
        f.cornice(G + 7.7, 0.55, 0.3, TRIM)
        up = [(rect(u, z, 1.15, h), "f_media") for u in us for z, h in ((G + 9.3, 2.3), (G + 13.2, 1.7))]
        f.wall(G + 8.25, T, YELLOW, PLASTER, up)
        for i, (h, _) in enumerate(up):
            f.surround(h, TRIM, 0.16, 0.06, hat="flat" if i % 2 == 0 else None)
            f.shutters(h, "persiana_verde")
        f.quoins(G + 8.3, T - 0.8, TRIM, ((0, 1), (L, -1)))
        f.cornice(T - 0.85, 0.85, 0.7, TRIM, dentil=0.6)
        if awnings:
            for k in range(3):
                f.awning(L * (k + 0.5) / 3, G + 3.9, L / 3 - 0.6, 2.4, (176, 40, 36), sign="olimpia")
    return draw


def civico_attic(f):
    """The set back top floor over the pediment, plain yellow."""
    f.wall(f.z0, f.z1, YELLOW, PLASTER, [])
    f.cornice(f.z1 - 0.3, 0.3, 0.5, TRIM)


# ------------------------------------------------------------------ the bank with the arcade
ICE, SAND = (232, 234, 236), (222, 212, 194)


def _bank_low(f, G, holes):
    f.wall(f.z0, G + 5.6, (188, 190, 190), RUST, holes)
    f.cornice(G + 5.6, 0.75, 0.35, (176, 178, 178))


def bank_arcade(f):
    """South front on the lane to Via Nassa and the square: eight arches on columns of pink granite."""
    L, G, T = f.L, 272.7, f.z1
    n = 8
    w = (L - 1.6) / n
    us = [0.8 + w * (i + 0.5) for i in range(n)]
    arches = [(arch(u, G, w - 0.42, 4.6), "portico") for u in us]
    _bank_low(f, G, arches)
    for i, u in enumerate(us):
        f.relief(lunette(u, G + 4.6 - (w - 0.42) / 2, w / 2 - 0.02).difference(lunette(u, G + 4.6 - (w - 0.42) / 2, w / 2 - 0.23)),
                 DEPTH, DEPTH + 0.08, (206, 206, 204))
        if i:
            x = u - w / 2
            f.d.tube(STONE, [f.d.F.W(x, DEPTH + 0.05, G + 0.3), f.d.F.W(x, DEPTH + 0.05, G + 2.85)], 0.24, (204, 160, 144), k=12)
            for z, r in ((G, 0.34), (G + 2.85, 0.33)):
                f.d.box(STONE, x - r, x + r, DEPTH - 0.1, DEPTH + 0.05 + r, z, z + 0.3, (196, 176, 166), 2.0)
    f.sign("banca", L / 2, G + 5.05, 4.6, 0.6)
    _bank_up(f, G, T, 7, 14, {0: (1, 1), 2: (0, 1), 3: (1, 0), 4: (0, 1), 5: (0, 1), 6: (1, 0)})


def _bank_up(f, G, T, n, ntop, balconies):
    L = f.L
    us = [1.0 + (L - 2.0) * (i + 0.5) / n for i in range(n)]
    k = (T - G - 6.35) / 14.6                                # three floors and the row of windows under the eaves
    z = [G + 6.35 + k * v for v in (0.75, 4.55, 8.3, 11.9)]
    holes = [(rect(u, z[j], 1.15, k * h), "f_blu") for j, h in ((0, 2.5), (1, 2.5), (2, 2.0)) for u in us]
    top = [(rect(1.0 + (L - 2.0) * (i + 0.5) / ntop, z[3], (L - 2.0) / ntop - 0.45, k * 1.75), "f_blu") for i in range(ntop)]
    f.wall(G + 6.35, T, ICE, PLASTER, holes + top)
    for i, (h, _) in enumerate(holes):
        f.surround(h, SAND, 0.2, 0.09, hat="flat" if i < 2 * n else None)
    for h, _ in top:
        f.surround(h, SAND, 0.1, 0.05, sill=0.08)
        f.flowers((h.bounds[0] + h.bounds[2]) / 2, z[3] - 0.05, h.bounds[2] - h.bounds[0], DEPTH + 0.16, 0.42)
    for u in us:
        f.flowers(u, z[0] - 0.1, 1.3, DEPTH + 0.2, 0.5)
    for i, (hi, lo) in balconies.items():
        if lo:
            f.iron_balcony(us[i], z[1] - 0.05, (L - 2) / n - 0.1, flowers=True)
        if hi:
            f.iron_balcony(us[i], z[2] - 0.05, 2.3, flowers=True)
    f.quoins(G + 6.4, T - 0.5, SAND, ((0, 1), (L, -1)), w=0.85)
    f.band(z[3] - 0.55, 0.2, 0.08, SAND)
    f.cornice(T - 0.5, 0.5, 0.75, (226, 222, 212))


def bank_east(f):
    """The short front on the square: one wide arch, then three arched windows."""
    L, G, T = f.L, 272.7, f.z1
    # seen from the square the wide arch is on the left: high u
    big = arch(f.x(0.18), G, 3.3, 4.6)
    wins = [arch(f.x(s), G + 0.7, 1.4, 3.6) for s in (0.47, 0.68, 0.88)]
    _bank_low(f, G, [(big, "portico"), *[(w, "f_alta") for w in wins]])
    for h in (big, *wins):
        f.relief(fc.around(h, 0.2), DEPTH, DEPTH + 0.08, (206, 206, 204))
    f.sign("banca", f.x(0.55), G + 5.05, 3.6, 0.5)
    _bank_up(f, G, T, 4, 7, {3: (1, 1)})


# ------------------------------------------------------------------ the three houses of the north side
def tower(f):
    L, G, T = f.L, 272.8, f.z1
    ROSE, S = (222, 196, 184), (208, 190, 176)
    us = (L * 0.3, L * 0.7)
    f.wall(f.z0, G + 4.3, (120, 104, 98), RUST, [(rect(L / 2, G, L - 1.2, 3.4), "vetrina")])
    f.awning(L / 2, G + 3.9, L - 0.4, 2.6, (172, 34, 40), sign="sasso")
    f.cornice(G + 4.3, 0.4, 0.3, S)
    k = (T - G - 4.7) / 13.4
    z = [G + 4.7 + k * v for v in (0.5, 4.4, 8.3)]
    holes = [(rect(u, z[0], 1.15, 2.6 * k), "f_blu") for u in us] + [(rect(u, z[1], 1.15, 2.6 * k), "f_blu") for u in us] \
        + [(arch(u, z[2], 1.15, 2.9 * k), "f_blu") for u in us]
    f.wall(G + 4.7, T, ROSE, RUST, holes)
    for h, _ in holes:
        f.surround(h, S, 0.17, 0.1, sill=0, hat="curve" if h.bounds[1] < z[2] - 0.1 else None)
    f.d.box(STONE, 0.1, L - 0.1, DEPTH, DEPTH + 1.0, z[0] - 0.28, z[0] - 0.05, S, 2.0, skip=("-v",))
    f.balustrade(0.1, L - 0.1, z[0] - 0.05, 0.95, DEPTH + 0.9, S)
    f.sign("ubp", L / 2, z[0] + 0.12, 4.6, 0.5, DEPTH + 1.0)
    for u in us:
        f.iron_balcony(u, z[1] - 0.05, 2.0, slab=S)
        f.d.blob(STONE, f.d.F.W(u, DEPTH + 0.05, z[2] + 3.15 * k), (0.4, 0.14, 0.3), S, np.random.default_rng(4), k=6)
    f.iron_balcony(L / 2, z[2] - 0.05, L - 0.5, slab=S)
    f.quoins(G + 4.8, T - 1.0, S, ((0, 1), (L, -1)), w=0.6)
    f.cornice(T - 0.8, 0.8, 0.85, S, dentil=0.4)
    f.d.box(STONE, 0.2, L - 0.2, 0.0, DEPTH + 0.35, T, T + 1.0, S, 2.0)          # the attic with its two urns
    for u in (0.5, L - 0.5):
        f.d.box(STONE, u - 0.35, u + 0.35, 0.0, DEPTH + 0.45, T, T + 1.35, S, 2.0)
        f.d.blob(STONE, f.d.F.W(u, 0.25, T + 1.8), (0.38, 0.38, 0.6), S, np.random.default_rng(6), k=7)
        f.d.blob(STONE, f.d.F.W(u, 0.25, T + 2.35), (0.17, 0.17, 0.24), S, np.random.default_rng(6), k=5)


def federale(f):
    L, G, T = f.L, 272.8, f.z1
    C = (250, 220, 142)
    us = [L * s for s in (0.17, 0.5, 0.83)]
    lows = [(segment_arch(u, G, L / 3 - 0.55, 3.2, 0.9), "portico") for u in us]
    f.wall(f.z0, G + 3.9, (244, 216, 146), PLASTER, lows)
    for u in (L / 3, 2 * L / 3):
        f.d.tube(STONE, [f.d.F.W(u, DEPTH, G), f.d.F.W(u, DEPTH, G + 2.2)], 0.27, (186, 184, 180), k=10)
        f.d.box(STONE, u - 0.36, u + 0.36, DEPTH - 0.3, DEPTH + 0.36, G + 2.2, G + 2.5, (206, 202, 190), 2.0)
    f.awning(L / 2, G + 3.95, L - 0.3, 3.0, (34, 36, 58), sign="federale_t")
    k = (T - G - 3.9) / 9.8
    z = [G + 3.9 + k * v for v in (0.7, 4.0, 7.2)]
    holes = [(rect(u, z[j], 1.2, k * h), "f_media") for j, h in ((0, 1.9), (1, 2.0), (2, 1.7)) for u in us]
    f.wall(G + 3.9, T, C, PLASTER, holes)
    for h, _ in holes:
        f.shutters(h, "persiana_grigia")
        f.d.box(STONE, h.bounds[0] - 0.1, h.bounds[2] + 0.1, DEPTH, DEPTH + 0.12, h.bounds[1] - 0.1, h.bounds[1], (214, 206, 186), 2.0)
    for a, b in ((0, us[0] - 1.3), (us[0] + 1.3, us[1] - 1.3), (us[1] + 1.3, us[2] - 1.3), (us[2] + 1.3, L)):
        n = max(1, int(round((b - a) / 1.6)))                # the band of diamonds
        for i in range(n):
            f.sign("rombi", a + (b - a) * (i + 0.5) / n, z[0], (b - a) / n, k * 2.0, DEPTH - 0.03, "mp_kit_atlas")
    f.sign("federale", L / 2, z[0] + k * 2.35, 3.6, 0.85, DEPTH)
    f.cornice(T - 0.25, 0.25, 0.6, (150, 120, 92))


def vanini(f):
    L, G, T = f.L, 272.8, f.z1
    PINK, S = (240, 152, 146), (236, 226, 214)
    us = (L * 0.27, L * 0.73)
    f.wall(f.z0, G + 3.8, (92, 40, 40), PLASTER, [(rect(L / 2, G, L - 1.0, 3.2), "vetrina")])
    f.awning(L / 2, G + 3.8, L + 0.6, 3.4, (196, 30, 42), sign="vanini_t")
    f.band(G + 3.8, 1.0, 0.06, S, 0.0, L)
    f.sign("vanini", L / 2, G + 4.0, 3.0, 0.6, DEPTH + 0.06)
    f.cornice(G + 4.8, 0.3, 0.25, S)
    k = (T - G - 5.1) / 9.9
    z = [G + 5.1 + k * v for v in (0.3, 3.5, 6.8)]
    holes = [(rect(u, z[j], 1.2, k * h), "f_blu") for j, h in ((0, 2.3), (1, 2.5), (2, 2.2)) for u in us]
    f.wall(G + 5.1, T, PINK, PLASTER, holes)
    for h, _ in holes:
        f.surround(h, S, 0.24, 0.08, sill=0.1, hat="flat")
    for u in us:
        f.iron_balcony(u, z[1] - 0.05, 3.1, slab=S)
        f.iron_balcony(u, z[2] - 0.05, 1.8, 0.45, slab=S)
    f.quoins(G + 5.2, T - 0.9, S, ((0, 1), (L, -1)), w=0.6)
    f.relief(box(0, T - 0.95, L, T - 0.35), DEPTH, DEPTH + 0.05, S)
    f.cornice(T - 0.35, 0.35, 0.7, S)


# ------------------------------------------------------------------ the west side
def nassa_front(f):
    """Via Nassa 3 (1902): blocks of white marble, a band of reliefs, iron balconies, four arches."""
    L, G, T = f.L, 272.7, f.z1
    M, S = (238, 226, 214), (226, 212, 196)
    us = [f.x(s) for s in (0.12, 0.33, 0.55, 0.81)]
    ar = [(f.x(0.12), 2.6), (f.x(0.33), 2.7), (f.x(0.555), 2.9), (f.x(0.82), 4.0)]
    f.wall(f.z0, G + 3.9, (240, 224, 206), PLASTER, [(segment_arch(u, G, w, 3.45, 0.95), "portico_chiaro") for u, w in ar])
    f.relief(box(0, G + 3.9, L, G + 4.75), 0, DEPTH + 0.06, (146, 128, 92))
    for i in range(int(L / 1.2)):                            # the frieze
        f.d.blob(STONE, f.d.F.W(0.6 + i * 1.2, DEPTH + 0.06, G + 4.32), (0.46, 0.07, 0.3), (164, 146, 108), np.random.default_rng(i), k=5)
    k = (T - G - 4.75) / 12.9
    z = [G + 4.75 + k * v for v in (0.2, 3.2, 5.95, 8.85, 11.1)]
    holes = [(rect(u, z[j], 0.95, k * h), "f_blu") for j, h in ((0, 1.75), (1, 1.75), (2, 1.9), (3, 1.9), (4, 1.05)) for u in us]
    f.wall(G + 4.75, T, M, RUST, holes)
    for i, (h, _) in enumerate(holes):
        f.surround(h, S, 0.2, 0.07, sill=0 if i // 4 in (2, 3) else 0.1, hat="curve" if i // 4 < 3 else None)
    f.iron_balcony((us[1] + us[2]) / 2, z[1] - 0.05, us[1] - us[2] + 1.9, slab=S)
    for u in us:
        f.iron_balcony(u, z[2] - 0.05, 2.0, 0.6, slab=S)
        f.iron_balcony(u, z[3] - 0.05, 2.0, 0.6, slab=S)
    f.quoins(G + 4.8, T - 1.2, S, ((0, 1), (L, -1)), w=0.8)
    f.cornice(T - 0.7, 0.7, 0.9, (240, 214, 176), dentil=0.75)


def nassa_side(f):
    """Its long side on Via Nassa: salmon plaster, five arches."""
    L, G, T = f.L, 272.9, f.z1
    C, S = (244, 188, 160), (232, 206, 184)
    f.wall(f.z0, G + 3.9, (240, 224, 206), PLASTER,
           [(segment_arch(L * (i + 0.5) / 6, G, L / 6 - 0.9, 3.4, 0.8), "portico_chiaro") for i in range(6)])
    f.relief(box(0, G + 3.9, L, G + 4.75), 0, DEPTH + 0.06, (146, 128, 92))
    k = (T - G - 4.75) / 12.9
    us = [L * (i + 0.5) / 7 for i in range(7)]
    holes = [(rect(u, G + 4.75 + k * v, 0.95, k * h), "f_media") for v, h in ((0.2, 1.75), (3.2, 1.75), (5.95, 1.9), (8.85, 1.9), (11.1, 1.05)) for u in us]
    f.wall(G + 4.75, T, C, PLASTER, holes)
    for h, _ in holes:
        f.surround(h, S, 0.13, 0.05, sill=0.08)
    for u, v in ((us[2], 3.2), (us[2], 5.95), (us[4], 3.2)):
        f.iron_balcony(u, G + 4.7 + k * v, 2.2, 0.6, slab=S)
    f.quoins(G + 4.8, T - 1.2, S, ((0, 1), (L, -1)), w=0.8)
    f.cornice(T - 0.7, 0.7, 0.9, (240, 214, 176), dentil=0.75)


def red_house(n, main):
    def draw(f):
        L, G, T = f.L, 273.2, f.z1
        C, S = (206, 82, 56), (222, 208, 182)
        us = [L * (i + 0.5) / n for i in range(n)]
        low = [(rect(u, G, L / n - 1.0, 2.9), "vetrina") for u in us]
        f.wall(f.z0, G + 3.7, (224, 220, 204), PLASTER, low)
        if main:
            f.sign("stato", L / 2, G + 3.02, 3.6, 0.55)
        f.cornice(G + 3.7, 0.35, 0.25, S)
        k = (T - G - 4.05) / 8.6
        z = [G + 4.05 + k * v for v in (0.45, 3.35, 6.1)]
        holes = [(rect(u, z[j], 1.05, k * h), "f_blu") for j, h in ((0, 1.95), (1, 1.8), (2, 1.5)) for u in us]
        f.wall(G + 4.05, T, C, PLASTER, holes)
        for i, (h, _) in enumerate(holes):
            f.surround(h, S, 0.2, 0.08, hat=("tri", "curve", None)[i // n])
        f.band(z[1] - 0.45, 0.2, 0.08, S, 0.0, L)
        if main:
            f.d.box(STONE, us[1] - 0.9, us[-2] + 0.9, DEPTH, DEPTH + 0.8, z[0] - 0.25, z[0] - 0.05, S, 2.0)
            f.balustrade(us[1] - 0.9, us[-2] + 0.9, z[0] - 0.05, 0.85, DEPTH + 0.7, S)
            for u in (us[0], us[-1]):
                f.iron_balcony(u, z[1] - 0.05, 1.8, 0.6, slab=S)
        f.quoins(G + 4.1, T - 0.7, S, ((0, 1), (L, -1)), w=0.55)
        f.cornice(T - 0.5, 0.5, 0.65, S, dentil=0.5)
    return draw


# ------------------------------------------------------------------ the east side
def plain_house(col, n, floors, ground=272.8, shutters="persiana_grigia", hats=(), balconies=(), trim=(222, 212, 196),
                low=(214, 208, 196), sign=None, attic=False):
    """A town house: shops below, `floors` rows of n windows."""
    def draw(f):
        L, G, T = f.L, ground, f.z1
        us = [L * (i + 0.5) / n for i in range(n)]
        f.wall(f.z0, G + 3.9, low, RUST, [(rect(u, G, L / n - 0.9, 3.0), "vetrina") for u in us])
        if sign:
            f.sign(sign, L / 2, G + 3.15, 3.4, 0.6)
        f.cornice(G + 3.9, 0.3, 0.2, trim)
        h = (T - 0.6 - G - 4.2) / floors
        holes = [(rect(u, G + 4.2 + h * j + h * 0.22, 1.1, h * 0.58), "f_media") for j in range(floors) for u in us]
        f.wall(G + 4.2, T, col, PLASTER, holes)
        for i, (o, _) in enumerate(holes):
            j = i // n
            f.surround(o, trim, 0.15, 0.06, hat=hats[j] if j < len(hats) else None)
            if shutters:
                f.shutters(o, shutters, 0.5)
            if (j, i % n) in balconies:
                f.iron_balcony(us[i % n], o.bounds[1] - 0.05, 2.0, 0.7)
        f.quoins(G + 4.3, T - 0.6, trim, ((0, 1), (L, -1)), w=0.6)
        f.cornice(T - 0.55, 0.55, 0.65, trim, dentil=0.55)
    return draw


# ------------------------------------------------------------------ Riva Albertolli, the houses with the arcades
def arcade_house(col, n, trim=(214, 208, 198), high=281.0, attic=True):
    """Two floors of grey stone, arches on twin columns up to the cornice; plaster above with n window axes."""
    def draw(f):
        L, G, T = f.L, 272.0, f.z1
        w = (L - 1.2) / n
        us = [0.6 + w * (i + 0.5) for i in range(n)]
        S = (206, 200, 190)
        top = high - G - 1.3
        ar = [(arch(u, G, w - 0.75, top - 0.5), "portico") for u in us]
        f.wall(f.z0, high - 0.9, S, RUST, ar)
        for i, u in enumerate(us):
            r = (w - 0.75) / 2
            f.relief(lunette(u, G + top - 0.5 - r, r + 0.24).difference(lunette(u, G + top - 0.5 - r, r)), DEPTH, DEPTH + 0.1, trim)
            f.relief(rect(u, G + top - 0.55, 0.42, 0.75), DEPTH, DEPTH + 0.18, trim)
        for i in range(n + 1):
            x = min(max(0.6 + w * i, 0.45), L - 0.45)
            f.pilaster(x, G, G + top - 0.4 - (w - 0.75) / 2, 0.52, trim, out=0.26, round_=True)
        f.cornice(high - 0.9, 0.9, 0.7, trim, dentil=0.6)
        for u in us[::2]:
            f.balustrade(u - w * 0.44, u + w * 0.44, high, 0.8, DEPTH + 0.6, trim)
        if T - high < 4:
            return
        k = (T - high) / 11.0
        z = [high + k * v for v in (0.35, 4.0, 7.3)]
        holes = [(rect(u + s * w * 0.0, z[j], 1.15, k * h), "f_media") for j, h in ((0, 2.5), (1, 2.2), (2, 1.9)) for u in us for s in (0,)]
        f.wall(high, T, col, PLASTER, holes)
        for i, (h, _) in enumerate(holes):
            f.surround(h, trim, 0.2, 0.08, hat=("tri", "flat", None)[i // n])
            f.shutters(h, "persiana_grigia", 0.5)
        for i, u in enumerate(us):
            if i % 2 == 0:
                f.iron_balcony(u, z[1] - 0.05, 2.0, 0.7, slab=trim)
        f.band(z[1] - 0.6, 0.22, 0.08, trim)
        f.band(z[2] - 0.5, 0.18, 0.07, trim)
        f.quoins(high + 0.1, T - 0.8, trim, ((0, 1), (L, -1)), w=0.8)
        f.cornice(T - 0.7, 0.7, 0.9, trim, dentil=0.5)
    return draw


def palazzo_riva(f):
    """The old stone palace: two rows of framed windows over a plain ground floor, a deep cornice."""
    L, G, T = f.L, 272.0, f.z1
    C, S = (212, 188, 150), (196, 184, 164)
    n = 8
    us = [L * (i + 0.5) / n for i in range(n)]
    low = [(arch(u, G, L / n - 0.8, 3.4), "portico") if i > 5 else (rect(u, G + 1.2, 1.1, 1.8), "cancello") for i, u in enumerate(us)]
    f.wall(f.z0, G + 4.2, S, RUST, low)
    f.cornice(G + 4.2, 0.35, 0.25, S)
    holes = [(rect(u, G + z, 1.2, h), "f_media") for z, h in ((5.3, 2.4), (9.2, 2.0)) for u in us]
    top = [(rect(u, G + 12.3, 0.9, 0.8), "f_piccola") for u in us]
    f.wall(G + 4.55, T, C, PLASTER, holes + top)
    for i, (h, _) in enumerate(holes):
        f.surround(h, S, 0.22, 0.1, hat="curve" if i < n else "flat")
    for h, _ in top:
        f.surround(h, S, 0.14, 0.05)
    f.quoins(G + 4.6, T - 0.7, S, ((0, 1), (L, -1)))
    f.cornice(T - 0.6, 0.6, 0.9, S, dentil=0.7)


B = fc.building
FACADES = (
    B("CivicoPiazza", (6323.02, 1435.03), (6353.45, 1447.16), 269.6, 290.2, civico_front, -4.0),
    B("CivicoSera", (6341.93, 1389.76), (6323.96, 1433.1), 269.6, 290.0, civico_side(13)),
    B("CivicoLago", (6372.6, 1401.12), (6341.93, 1389.2), 269.6, 289.9, civico_side(9, awnings=True)),
    B("CivicoAlberi", (6353.73, 1446.74), (6372.35, 1402.2), 269.6, 290.0, civico_side(13)),
    B("BancaPortico", (6316.93, 1471.1), (6295.14, 1467.66), 270.5, 292.2, bank_arcade),
    B("BancaPiazza", (6314.47, 1486.82), (6316.95, 1471.13), 270.5, 292.2, bank_east),
    B("Torre", (6327.0, 1484.14), (6320.2, 1483.55), 270.4, 291.0, tower, -3.0),
    B("Federale", (6338.41, 1485.54), (6327.0, 1484.14), 270.4, 286.4, federale),
    B("Vanini", (6347.03, 1486.5), (6338.41, 1485.54), 270.4, 287.9, vanini),
    B("NassaPiazza", (6298.16, 1463.63), (6306.65, 1450.08), 270.2, 290.2, nassa_front),
    B("NassaLunga", (6279.22, 1451.77), (6298.16, 1463.63), 270.2, 290.2, nassa_side),
    B("RossaPiazza", (6292.56, 1461.32), (6279.98, 1458.93), 270.8, 285.3, red_house(5, True)),
    B("RossaLato", (6290.78, 1470.81), (6292.58, 1461.36), 270.8, 285.3, red_house(3, False)),
    B("EstOcra", (6358.05, 1483.9), (6356.44, 1497.22), 270.0, 288.0,
      plain_house((234, 184, 92), 5, 4, balconies=((1, 1), (1, 3)))),
    B("EstRosa", (6359.12, 1475.04), (6358.05, 1483.9), 270.0, 288.0, plain_house((226, 178, 158), 3, 4, sign="farmacia")),
    B("EstRosaLago", (6374.67, 1479.3), (6359.12, 1475.04), 270.0, 287.0,
      plain_house((226, 178, 158), 5, 4, sign="farmacia", balconies=((0, 2),))),
    B("EstBianca", (6383.42, 1455.07), (6372.66, 1475.21), 269.7, 292.0,
      plain_house((238, 238, 234), 7, 5, shutters=None, hats=("tri", "flat", "flat"), balconies=((0, 3),), low=(204, 204, 200))),
    B("EstBiancaLago", (6396.37, 1463.23), (6383.42, 1455.07), 269.7, 292.0,
      plain_house((238, 238, 234), 5, 5, shutters=None, hats=("tri", "flat", "flat"), balconies=((0, 2),), low=(204, 204, 200))),
    B("CivicoAttico", (6329.13, 1436.63), (6347.58, 1444.01), 290.6, 294.2, civico_attic),
    B("PalazzoRiva", (6527.12, 1451.4), (6500.14, 1450.85), 269.6, 286.3, palazzo_riva),
    B("RivaGialla", (6555.34, 1453.08), (6536.88, 1450.04), 269.6, 292.0, arcade_house((248, 208, 152), 6), balconies=True),
    B("RivaTerrazza", (6562.31, 1454.23), (6555.34, 1453.08), 269.6, 281.0, arcade_house((236, 200, 180), 1), balconies=True),
    B("RivaRosa", (6595.32, 1459.77), (6562.31, 1454.26), 269.6, 291.4, arcade_house((238, 200, 178), 10), balconies=True),
    B("RivaPassaggio", (6602.39, 1460.96), (6595.32, 1459.77), 269.6, 281.0, arcade_house((236, 200, 180), 1), balconies=True),
    B("RivaOro", (6620.95, 1464.14), (6602.39, 1460.96), 269.6, 292.2, arcade_house((248, 206, 146), 6), balconies=True),
)


# ------------------------------------------------------------------ pictures
def pictures(A, rng):
    A.put("portone", _portal(rng))
    A.put("f_alta", fc.window(190, 320, rng, bars=5))
    A.put("f_lunetta", fc.fanlight(240, 120, rng))
    A.put("f_media", fc.window(120, 230, rng, frame=(196, 188, 170)))
    A.put("f_blu", fc.window(120, 250, rng, frame=(92, 82, 74), bars=2, sky=88))
    A.put("f_piccola", fc.window(110, 120, rng, bars=2, curtain=False))
    A.put("vetrina", fc.shop(300, 330, rng))
    A.put("porta_scura", fc.panel_door(200, 340, (52, 44, 40)))
    im = kit.glass(150, 320, rng, base=(26, 26, 28), sky=14).convert("RGBA")
    d = ImageDraw.Draw(im)
    for x in range(0, 150, 14):
        d.line([(x, 0), (x, 320)], fill=(12, 12, 14), width=4)
    for y in (8, 90, 200, 310):
        d.line([(0, y), (150, y)], fill=(12, 12, 14), width=6)
    A.put("cancello", im)
    A.put("portico", _porch(rng, (70, 68, 62), (168, 158, 134)))
    A.put("portico_chiaro", _porch(rng, (120, 108, 92), (206, 188, 158)))
    A.put("persiana_verde", fc.louvre(60, 230, (92, 104, 84)))
    A.put("persiana_grigia", fc.louvre(60, 220, (124, 130, 136)))
    A.put("ferro", fc.ironwork())
    im = Image.new("RGBA", (200, 200), (250, 222, 146, 255))
    d = ImageDraw.Draw(im)
    for i in range(5):
        for j in range(5):
            x, y = 40 * i + 20, 40 * j + 20
            d.polygon([(x, y - 20), (x + 20, y), (x, y + 20), (x - 20, y)], fill=(240, 180, 84))
    A.put("rombi", im)
    clear = (0, 0, 0, 0)
    T = lambda s, w, h, col, size, fnt=kit.SERIF, sp=0: kit.letters(s, w, h, clear, col + (255,), fnt, size, spacing=sp)
    A.put("iscrizione", T("AERE CIVIVM CONDITVM ANNO MDCCCXXXXIV", 1150, 46, (84, 72, 56), 38, sp=7))
    A.put("banca", T("CREDITO SVIZZO", 560, 74, (52, 54, 58), 60))
    A.put("ubp", T("Union Bancarie Privè", 560, 62, (246, 244, 238), 50))
    A.put("federale", T("Federala", 420, 100, (84, 122, 104), 88))
    A.put("federale_t", T("BAR  Federala  RISTORANTE", 520, 40, (244, 240, 226), 30))
    A.put("vanini", T("VANONI", 340, 68, (250, 246, 236), 58, sp=8))
    A.put("vanini_t", T("Vanoni        Vanoni", 420, 36, (250, 232, 210), 30))
    A.put("sasso", T("RISTORANTE  Sasso Caffè", 420, 36, (246, 232, 214), 28))
    A.put("stato", T("Banca Statale di Mezzo", 420, 60, (180, 34, 36), 38, kit.INTER_B))
    A.put("farmacia", T("FARMACIA", 380, 66, (176, 30, 34), 56, kit.INTER_B, 6))
    A.put("olimpia", T("BAR  Olimpio  PIZZERIA", 420, 36, (250, 240, 226), 28))
    im = Image.new("RGBA", (200, 200), clear)                # the clock
    d = ImageDraw.Draw(im)
    d.ellipse([0, 0, 199, 199], fill=(150, 146, 138))
    d.ellipse([14, 14, 185, 185], fill=(240, 238, 228))
    for i in range(12):
        a = np.pi * i / 6
        d.line([(100 + 62 * np.sin(a), 100 - 62 * np.cos(a)), (100 + 78 * np.sin(a), 100 - 78 * np.cos(a))], fill=(24, 40, 70), width=9)
    d.line([(100, 100), (146, 86)], fill=(24, 24, 30), width=10)
    d.line([(100, 100), (100, 34)], fill=(24, 24, 30), width=7)
    A.put("orologio", im)
    im = Image.new("RGBA", (150, 204), clear)                # the arms of the town: a white cross on red
    d = ImageDraw.Draw(im)
    d.polygon([(6, 24), (75, 4), (144, 24), (144, 120), (75, 200), (6, 120)], fill=(26, 44, 104))
    d.ellipse([18, 56, 132, 170], fill=(244, 242, 236))
    d.ellipse([25, 63, 125, 163], fill=(196, 28, 36))
    d.rectangle([69, 63, 81, 163], fill=(244, 242, 236))
    d.rectangle([25, 107, 125, 119], fill=(244, 242, 236))
    for s, x, y in (("L", 54, 90), ("V", 97, 90), ("G", 54, 136), ("A", 97, 136)):
        d.text((x, y), s, font=kit.font(kit.SERIF, 30), fill=(244, 242, 236), anchor="mm")
    d.text((75, 36), "MUNICIPIO", font=kit.font(kit.INTER_B, 17), fill=(226, 190, 90), anchor="mm")
    A.put("stemma", im)


def _portal(rng):
    """The passage to the court: dark vault, the lit yard and the lake through the second arch."""
    im = Image.new("RGBA", (260, 520), (40, 36, 32, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([50, 150, 210, 520], fill=(222, 178, 96))
    d.rectangle([64, 180, 86, 520], fill=(196, 188, 176))
    d.rectangle([174, 180, 196, 520], fill=(196, 188, 176))
    d.ellipse([88, 230, 172, 314], fill=(150, 190, 220))
    d.rectangle([88, 272, 172, 420], fill=(150, 190, 220))
    d.rectangle([88, 400, 172, 520], fill=(120, 112, 100))
    d.polygon([(0, 520), (260, 520), (210, 455), (50, 455)], fill=(98, 92, 86))
    for x in range(8, 260, 16):
        d.line([(x, 60), (x, 128)], fill=(16, 16, 18), width=3)
    d.rectangle([0, 120, 260, 128], fill=(16, 16, 18))
    return im


def _porch(rng, dark, light):
    """What is seen through an arcade: the vault, the wall behind with a lit door."""
    im = Image.new("RGBA", (260, 460), dark + (255,))
    d = ImageDraw.Draw(im)
    for r in range(200, 40, -20):
        c = tuple(int(dark[i] + (light[i] - dark[i]) * (200 - r) / 220) for i in range(3))
        d.ellipse([130 - r, 40 - r // 3, 130 + r, 40 + r], fill=c)
    d.rectangle([0, 150, 260, 460], fill=tuple(int(c * 0.86) for c in dark))
    im.paste(kit.glass(130, 250, rng, base=(34, 38, 42), sky=36), (65, 180))
    d.rectangle([65, 180, 195, 430], outline=(60, 74, 68), width=7)
    d.line([(130, 180), (130, 430)], fill=(60, 74, 68), width=6)
    d.rectangle([0, 430, 260, 460], fill=tuple(int(c * 0.7) for c in light))
    return im


def textures():
    rng = np.random.default_rng(1844)
    A = kit.dr.Atlas(2048)
    pictures(A, rng)
    return fc.files(rng), A


def riforma_step(root, report=None):
    return kit.run_step("lugano_riforma", FACADES, textures, root, report, origin_z=272.0, near=60.0, mats=fc.materials)
