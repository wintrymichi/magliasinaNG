"""The west end of Piazza Grande at Locarno by hand from free photos (2026-12-26): the white palace with its bent front and its
loggias, the mauve and the yellow house beside it, the pink one, the three green ones, the little cream house and the coral
store with the cinema.

Photos (draft release foto-locarno-piazza, never in git; docs/locarno_foto.md): Wikimedia Commons "Piazza Grande 22-28 in Locarno",
"Piazza Grande (Locarno)", "Locarno Piazza Grande". Everything is drawn here, no photo is a texture. Company names are parodies.
"""
import math
import numpy as np
import shapely
from shapely.geometry import Polygon, box
from PIL import Image, ImageDraw
import bellinzona_kit as bk
import case_kit as kit
import facciate as fc
from case_kit import Frame, PLASTER
from facciate import DEPTH, STONE, arch, rect
from locarno_case import PALE, WHITE, corners, house, portico, shared_cells, shared_textures, materials
from lugano_riva import METAL, Row, atlas, eaves, even, floors, stone_balcony, text

SALMON, YELLOW, MAUVE, GREENISH, CREAM, CORAL = (244, 196, 172), (234, 198, 112), (182, 146, 152), (216, 224, 186), (246, 226, 180), (240, 172, 158)
CLEAR = (240, 240, 240)
PIETRAME, TENDA = "mp_kit_pietrame", "mp_kit_tenda"
TURN = -35.0                                              # degrees, how the clock tower is turned
SHADE = (196, 192, 184)


def back(a, b, d):
    """The line a->b moved d m inwards: the survey's walls stand behind the edge of their roofs."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    t = (b - a) / np.hypot(*(b - a))
    n = np.array([-t[1], t[0]])
    return tuple(a - n * d), tuple(b - n * d)


def dentils(f, z, out, col, step=0.62, h=0.28, w=0.2):
    """The close row of brackets under a wide eave."""
    n = max(2, int(round(f.L / step)))
    for i in range(n):
        u = f.L * (i + 0.5) / n
        f.d.box(STONE, u - w / 2, u + w / 2, DEPTH, DEPTH + out, z - h, z, col, 2.0, skip=("-v", "+z"))


def ears(f, h, col, w=0.16):
    """A stucco frame with ears at the top corners and a drop in its middle."""
    a, b, c, t = h.bounds
    f.relief(fc.around(h, w), DEPTH - 0.01, DEPTH + 0.05, col)
    for u in (a - w, c + w):
        f.relief(box(u - 0.09, t - 0.2, u + 0.09, t + w), DEPTH - 0.01, DEPTH + 0.06, col)
    f.relief(box((a + c) / 2 - 0.16, t + w * 0.4, (a + c) / 2 + 0.16, t + w + 0.12), DEPTH, DEPTH + 0.08, col)
    f.d.box(STONE, a - w - 0.05, c + w + 0.05, DEPTH, DEPTH + 0.12, b - 0.12, b, col, 2.0, skip=("-v",))


def leaf(f, u, z, w, col):
    """A little stucco crest over a window."""
    f.relief(Polygon([(u - w / 2, z), (u + w / 2, z), (u + w * 0.3, z + 0.1), (u + 0.12, z + 0.16), (u, z + 0.42), (u - 0.12, z + 0.16), (u - w * 0.3, z + 0.1)]), DEPTH, DEPTH + 0.07, col)


# ------------------------------------------------------------------ the white palace
def _palazzo(f, n, arches, wide, ends=(True, True)):
    """n bays: arches on granite columns, a stone balcony all along, windows with curved hats, a loggia of `wide` lights in each
    bay under the red painted frieze."""
    T, d, W = f.z1, f.d, CLEAR
    G = f.G
    z1 = G + 4.75
    portico(f, z1, arches, W, ["negozio_b", "negozio_a"] * (arches // 2 or 1), spring=2.7, pier=0.75, column=0.24, ring=(226, 224, 218))
    H = T - 1.0 - z1
    za, zb, zc = z1 + 0.35, z1 + H * 0.375, z1 + H * 0.70       # the three floors
    us = [f.L * (i + 0.5) / n for i in range(n)]
    one = [rect(u, za + 0.25, 1.1, H * 0.235) for u in us]
    two = [rect(u, zb + 0.35, 1.1, H * 0.21) for u in us]
    lw = f.L / n - 1.0
    q = lw / wide
    log = [arch(u + q * (i - (wide - 1) / 2), zc + 0.12, q - 0.24, H * 0.225) for u in us for i in range(wide)]
    f.wall(z1, T, W, PLASTER, [*[(h, "f_media") for h in one], *[(h, "f_rolle" if i % 2 else "f_media") for i, h in enumerate(two)], *[(h, "f_loggia") for h in log]])
    k = int((zc - 0.4 - za) / 0.42)
    for i in range(1, k):                                    # the grooves of the wall
        z = za + (zc - 0.4 - za) * i / k
        cut = [h.bounds for h in (*one, *two) if h.bounds[1] - 0.5 < z < h.bounds[3] + 0.75]
        e = [0.0, *[x for b in sorted(cut) for x in (b[0] - 0.32, b[2] + 0.32)], f.L]
        for a, b in zip(e[::2], e[1::2]):
            if b - a > 0.1:
                f.relief(box(a, z, b, z + 0.025), DEPTH, DEPTH + 0.005, SHADE)
    for h in one:
        a, b, c, t = h.bounds
        u = (a + c) / 2
        f.surround(h, W, 0.16, 0.06, 0.1)
        for s in (-1, 1):
            d.box(STONE, u + s * 0.82 - 0.09, u + s * 0.82 + 0.09, DEPTH, DEPTH + 0.24, t - 0.35, t + 0.2, W, 2.0, skip=("-v",))
        x = np.linspace(-1, 1, 9)
        f.relief(Polygon([(u - 1.0, t + 0.2)] + [(u + 1.0 * s, t + 0.36 + 0.42 * math.sqrt(max(0.0, 1 - s * s))) for s in x] + [(u + 1.0, t + 0.2)]), DEPTH, DEPTH + 0.26, W)
        f.relief(fc.lunette(u, t + 0.32, 0.62), DEPTH + 0.26, DEPTH + 0.28, SHADE)
        leaf(f, u, t + 0.8, 0.7, (214, 210, 202))
    for h in two:
        f.surround(h, W, 0.17, 0.06, 0.16, hat="flat")
    f.band(zc - 0.32, 0.2, 0.1, W)
    f.band(zb - 0.1, 0.18, 0.07, W)
    for u in us:                                             # the loggias: little columns, a balustrade before each
        a, b = u - lw / 2, u + lw / 2
        f.relief(box(a, zc - 0.1, b, zc + 0.12), DEPTH, DEPTH + 0.16, W)
        f.balustrade(a + 0.05, b - 0.05, zc + 0.12, 0.72, DEPTH + 0.07, W, step=0.22)
        for i in range(wide + 1):
            x = a + q * i
            r = 0.09
            bk.lathe(d, STONE, x, DEPTH + 0.02, [(r * 1.6, zc + 0.1), (r, zc + 0.2), (r, zc + H * 0.225 - q / 2), (r * 1.9, zc + H * 0.225 - q / 2 + 0.16)], PALE, 7)
    m = max(1, int(round(f.L / 2.4)))                        # the painted frieze under the eaves
    for i in range(m):
        d.picture("mp_kit_atlas", f.L * (i + 0.5) / m, DEPTH, T - 0.98, f.L / m, 0.62, "+v", f.A, "fregio", off=0.02)
    qs = [(0.0, 1)] * ends[0] + [(f.L, -1)] * ends[1]
    f.quoins(za, T - 1.0, W, qs, w=0.75, h=0.42, out=0.08)
    stone_balcony(f, f.L / 2, z1 + 0.12, f.L - 0.1, W, out=1.05, h=0.95)
    for u in np.arange(0.5, f.L, 1.9):
        f.flowers(u, z1 + 1.0, 1.3, DEPTH + 1.0, 0.34) if int(u * 10) % 3 else None
    dentils(f, T - 0.06, 0.95, W)
    eaves(f, T - 0.06, 1.05, 0.14, (120, 116, 110))


def palazzo_lato(f):
    _palazzo(f, 5, 8, 4, (True, True))


def palazzo_destra(f):
    _palazzo(f, 2, 2, 3, (True, True))
    f.d.picture("mp_kit_cut", f.L - 0.15, DEPTH + 0.05, f.z1 - 6.6, 1.0, 2.4, "+v", f.A, "stemma", off=0.12)


def palazzo_sinistra(f):
    _palazzo(f, 2, 2, 3, (True, True))


# ------------------------------------------------------------------ mauve, yellow, pink
def malva(f):
    G, T, R, W = f.G, f.z1, MAUVE, WHITE
    z = G + 3.95
    portico(f, z, 2, (206, 200, 190), ["bar"], spring=2.3, pier=0.6, column=0.2)
    axes = [0.28, 0.74]
    H = (T - 0.5 - z) / 3
    us, hs = [f.x(s) for s in axes], []
    for i in range(3):
        hs += [rect(u, z + i * H + 0.18, 1.05, H - 0.95) for u in us]
    f.wall(z, T, R, PLASTER, [(h, "f_scura") for h in hs])
    for i, h in enumerate(hs):
        a, b, c, t = h.bounds
        f.surround(h, W, 0.17, 0.06, 0)
        f.relief(box(a - 0.25, t + 0.17, c + 0.25, t + 0.27), DEPTH, DEPTH + 0.13, W)
        if i < 4:
            leaf(f, (a + c) / 2, t + 0.27, 0.8, W)
        if i > 1:
            f.iron_balcony((a + c) / 2, b - 0.05, 1.95, 0.72, slab=PALE)
    f.iron_balcony(f.L / 2, z + 0.12, f.L - 0.2, 0.85, slab=PALE)
    f.cornice(T - 0.42, 0.42, 0.5, W)
    u = f.x(0.47)                                            # the dormer with its gable
    f.m.box(PLASTER, u - 1.0, u + 1.0, -2.6, DEPTH, T, T + 2.3, kit.tint(W, kit.PLASTER_MEAN), 2.0)
    f.d.picture("mp_kit_atlas", u, DEPTH, T + 0.1, 1.1, 2.0, "+v", f.A, "f_scura", off=0.03)
    f.relief(Polygon([(u - 1.25, T + 2.3), (u + 1.25, T + 2.3), (u, T + 3.15)]), DEPTH - 0.4, DEPTH + 0.14, W)
    for s in (-1, 1):
        f.m.face("mp_kit_tenda", (u + s * 1.35, DEPTH + 0.2, T + 2.28), (u, DEPTH + 0.2, T + 3.22), (u, -3.4, T + 3.22), (u + s * 1.35, -3.4, T + 2.28), (s * 0.55, 0, 0.8), (156, 84, 62))
    f.iron_balcony(u, T + 0.1, 1.9, 0.4, slab=PALE)


def gialla(f):
    G, T, Y, W = f.G, f.z1, YELLOW, WHITE
    z = G + 3.95
    portico(f, z, 2, (206, 200, 190), ["bar"], spring=2.3, pier=0.6, column=0.2)
    us = [f.x(s) for s in (0.27, 0.73)]
    top = T - 3.55
    H = (top - z) / 3.05
    low = [arch(u, z + 0.15, 1.65, H * 0.98, 11) for u in us]
    mid = [rect(u, z + H * (1.12 + i) + 0.1, 1.0, H - 0.85) for i in (0, 1) for u in us]
    c = f.L / 2
    tri = [arch(c, top + 0.55, 1.2, 2.1, 9), arch(c - 1.35, top + 0.62, 0.95, 1.7, 9), arch(c + 1.35, top + 0.62, 0.95, 1.7, 9)]
    f.wall(z, T - 0.35, Y, PLASTER, [*[(h, "arco_ferro") for h in low], *[(h, "f_scura") for h in mid], *[(h, "f_scura") for h in tri]])
    for h in low:
        f.relief(fc.around(h, 0.2), DEPTH - 0.01, DEPTH + 0.08, W)
        leaf(f, (h.bounds[0] + h.bounds[2]) / 2, h.bounds[3] + 0.1, 0.5, W)
    f.iron_balcony(c, z + 0.1, f.L - 0.1, 0.9, slab=PALE)
    for i, h in enumerate(mid):
        a, b, e, t = h.bounds
        f.surround(h, W, 0.18, 0.06, 0)
        f.iron_balcony((a + e) / 2, b - 0.05, 2.0, 0.75, slab=PALE)
        if i < 2:
            leaf(f, (a + e) / 2, t + 0.2, 0.8, W)
    f.cornice(top - 0.32, 0.36, 0.28, W)
    for h in tri:
        f.relief(fc.around(h, 0.16, True), DEPTH - 0.01, DEPTH + 0.07, W)
    f.iron_balcony(c, top + 0.5, 1.7, 0.4, slab=PALE)
    f.pilaster(0.22, z, T - 0.4, 0.42, W, 0.07, W)
    f.pilaster(f.L - 0.22, z, T - 0.4, 0.42, W, 0.07, W)
    f.cornice(T - 0.4, 0.4, 0.75, W, dentil=0.8)
    f.m.box(PLASTER, 0, f.L, -0.25, 0.25, T, T + 0.35, kit.tint(W, kit.PLASTER_MEAN), 2.0)
    for u in (0.3, f.L - 0.3):
        f.d.box(STONE, u - 0.28, u + 0.28, -0.25, 0.3, T, T + 1.25, W, 2.0)
    x = np.linspace(-1, 1, 11)                               # the curved screen of the roof terrace
    g = f.L / 2 - 0.6
    f.plate(f.d, METAL, Polygon([(c - g, T + 0.35), *[(c + g * s, T + 0.9 + 0.65 * (1 - s * s)) for s in x], (c + g, T + 0.35)]), 0.05, (176, 184, 188))
    f.plate(f.d, METAL, Polygon([(c - g, T + 0.35), *[(c + g * s, T + 0.9 + 0.65 * (1 - s * s)) for s in x], (c + g, T + 0.35)]).exterior.buffer(0.05), 0.07, (110, 112, 114))


def rosa(f):
    """Salmon between white lesenes, blinds behind white frames, a stone balcony at every window."""
    G, T, W = f.G, f.z1, (242, 236, 228)
    z = G + 4.0
    portico(f, z, 5, (222, 212, 200), ["bar", "bar", "negozio_a"], spring=2.75, pier=0.7, kind="rect", signs=[(None, 0, 0), ("s_pizzeria", 2.6, 0.36), (None, 0, 0)])
    axes = [0.155, 0.4, 0.6, 0.86]
    us = [f.x(s) for s in axes]
    H = T - 0.35 - z
    one = [rect(u, z + 0.35, 1.2, H * 0.27) for u in us]
    two = [rect(u, z + H * 0.375 + 0.1, 1.2, H * 0.235) for u in us]
    tre = [rect(u, z + H * 0.765, 1.0, H * 0.175) for u in us]
    f.wall(z, T, SALMON, PLASTER, [*[(h, "g_rolle") for h in (*one, *two)], *[(h, "f_media") for h in tre]])
    for h in (*one, *two, *tre):
        ears(f, h, W)
    for u0, u1 in ((0.0, 0.028), (0.262, 0.298), (0.48, 0.52), (0.70, 0.74), (0.972, 1.0)):      # flat white pilasters with a panel
        a, b = f.x(u1), f.x(u0)
        if u0 != 0.48:
            f.relief(box(a, z, b, T - 0.4), DEPTH, DEPTH + 0.06, W)
            for q0, q1 in ((z + 0.5, z + H * 0.66), (z + H * 0.74, T - 0.7)):
                f.relief(box(a, q0, b, q1).buffer(-0.09, join_style="mitre").exterior.buffer(0.02), DEPTH + 0.06, DEPTH + 0.075, SHADE)
    f.cornice(z + H * 0.69, 0.3, 0.2, W)
    stone_balcony(f, f.L / 2, z + 0.1, f.L - 0.2, PALE, out=0.95)
    for u in us:
        stone_balcony(f, u, z + H * 0.375, 2.0, PALE, out=0.8)
    f.sign("s_monotti", f.x(0.5), z + 0.42, 5.4, 0.42, DEPTH + 1.02)
    f.awning(f.x(0.3), z - 0.35, 7.6, 3.2, (216, 196, 160), drop=1.0, sign="s_gelato")
    f.awning(f.x(0.76), z - 0.35, 6.6, 3.2, (226, 218, 200), drop=1.0, sign="s_crepes")
    f.cornice(T - 0.35, 0.35, 0.4, W)
    eaves(f, T, 0.55, 0.1, (112, 76, 62))


# ------------------------------------------------------------------ the three green houses
def _verde(f, u0, u1, T, run=None, solid=()):
    """One house of three axes between u0 and u1 (from the viewer's right): green shutters, white frames, iron balconies."""
    G, W, S = f.G, WHITE, "g_verde"
    z, L = G + 3.95, u1 - u0
    us = [u1 - L * s for s in (0.2, 0.52, 0.82)]
    H = (T - 0.3 - z) / 3
    hs = [(rect(u, z + i * H + (0.2 if k == 1 and (i < 2 or run) else 0.7), 1.05, (H * 0.56 if i < 2 else H * 0.5) + (0.5 if k == 1 and (i < 2 or run) else 0.0)), i, k)
          for i in range(3) for k, u in enumerate(us)]
    f.wall(z, T, GREENISH, PLASTER, [(h, "f_media") for h, _, _ in hs], u0=u0, u1=u1)
    for h, i, k in hs:
        f.surround(h, W, 0.13, 0.05, 0.1 if k != 1 else 0, hat="flat" if i == 0 else None)
        if (i, k) in solid:
            f.d.picture("mp_kit_atlas", (h.bounds[0] + h.bounds[2]) / 2, 0.0, h.bounds[1], 1.05, h.bounds[3] - h.bounds[1], "+v", f.A, S, off=0.2)
        else:
            f.shutters(h, S, 0.5)
    for i in range(3):
        if i < 2 or run:
            f.iron_balcony(us[1], z + i * H + 0.12, (3.4 if i == 0 and not run else 2.6) if not (run and i == 0) else L - 0.4, 0.85, slab=PALE)
    f.band(z - 0.1, 0.22, 0.1, W, u0, u1)
    f.cornice(T - 0.32, 0.32, 0.42, W, u0, u1)
    for u, s in ((u0, 1), (u1, -1)):
        q = sorted((u, u + s * 0.36))
        f.relief(box(q[0], z, q[1], T - 0.3), DEPTH, DEPTH + 0.05, W)
        f.d.tube(METAL, [f.d.F.W(u + s * 0.42, DEPTH + 0.07, G), f.d.F.W(u + s * 0.42, DEPTH + 0.07, T - 0.3)], 0.05, (92, 56, 46), k=5)


def verdi(f):
    T, z, L = f.z1, f.G + 3.95, f.L
    portico(f, z, 9, WHITE, ["bar", "bar", "negozio_b", "negozio_a"], spring=2.95, pier=0.6, kind="rect", signs=[("s_contrada", 3.4, 0.5), (None, 0, 0), (None, 0, 0), (None, 0, 0)])
    a, b = L * 0.355, L * 0.675
    _verde(f, 0, a, T, solid=((1, 0), (1, 1), (1, 2)))
    _verde(f, a, b, T + 0.0, run=True)
    _verde(f, b, L, T)
    c = (a + b) / 2                                          # the raised front of the middle one with two gilded brackets
    f.m.box(PLASTER, a, b, -0.3, DEPTH, T, T + 1.9, kit.tint(GREENISH, kit.PLASTER_MEAN), 2.0)
    f.cornice(T + 1.35, 0.6, 0.55, WHITE, a, b)
    f.relief(box(a, T - 0.1, b, T + 0.35), DEPTH, DEPTH + 0.06, WHITE)
    for u in (a + 0.3, b - 0.3):
        f.d.box(STONE, u - 0.15, u + 0.15, DEPTH, DEPTH + 0.35, T - 0.7, T + 1.4, (206, 152, 74), 2.0, skip=("-v",))
    f.d.tube(METAL, [f.d.F.W(c, 0, T + 1.9), f.d.F.W(c, 0, T + 2.2)], 0.3, (150, 92, 70), k=6)
    for s, w, sg in ((0.52, 10.0, "s_contrada"),):
        f.awning(f.x(s), z - 0.25, w, 3.0, (84, 58, 48), drop=0.75, sign=sg)
    f.awning(f.x(0.875), z - 0.25, 6.6, 3.4, (214, 196, 160), drop=0.9, sign="s_gelato")


def verdi_lato(f):
    """The side in the lane."""
    G, T = f.G, f.z1
    f.wall(f.z0, G + 3.95, WHITE, PLASTER, [(rect(f.x(0.8), G + 0.6, 1.6, 2.2), "negozio_a")])
    floors(f, G + 3.95, T, [0.2, 0.5, 0.84], [Row(1.0, 1.05, 0.56, 0.2, frame=0.12, shut="g_verde")] * 3, (212, 220, 184), WHITE)
    f.quoins(G + 3.95, T, WHITE, ((f.L, -1),), w=0.8, h=0.45, out=0.05)
    f.cornice(T - 0.3, 0.3, 0.4, WHITE)


def crema(f):
    G, T = f.G, f.z1
    z = G + 3.95
    portico(f, z, 2, CREAM, ["negozio_a", "negozio_b"], spring=2.05, pier=0.7, column=0.24)
    us = floors(f, z, T, [0.28, 0.7], [Row(1.0, 0.95, 0.66, 0.12, frame=0.1, shut="g_bruno", sill=None)] * 2, CREAM, (238, 226, 196))
    H = (T - z) / 2
    for i in (0, 1):
        for u in us:
            f.iron_balcony(u, z + i * H + 0.12 * H - 0.05, 1.3, 0.22, h=0.9, slab=PALE)
    f.cornice(T - 0.24, 0.24, 0.35, (238, 226, 196))
    eaves(f, T, 0.5, 0.08, (112, 74, 60))


def corallo(f):
    """The store in the coral house: seven arches, long iron balconies, the cinema's letters down the corner."""
    G, T = f.G, f.z1
    z = G + 3.75
    portico(f, z, 7, (236, 168, 154), ["super", "super", "negozio_a", "super"], spring=1.95, pier=0.75, column=0.26, wall_in=(226, 190, 160))
    axes = even(8, 0.01, 0.97)
    floors(f, z, T - 0.35, axes, [Row(1.0, 1.0, 0.6, 0.14, cell="f_grigia", frame=0.11, iron=(6,), run=(0.04, 0.48, "iron"), sill=None), Row(1.0, 1.0, 0.6, 0.14, cell="f_grigia", frame=0.11, iron=(1, 6), run=(0.5, 0.72, "iron")),
                                  Row(0.95, 1.0, 0.56, 0.16, cell="f_grigia", frame=0.11)], CORAL, (212, 200, 190))
    f.sign("s_coup", f.x(0.72), z + 0.1, 2.6, 0.8, DEPTH + 0.1)
    f.d.box(METAL, f.x(0.955) - 0.3, f.x(0.955) + 0.3, DEPTH + 0.05, DEPTH + 0.2, z + 3.0, T - 0.6, (28, 26, 28), 2.0)
    f.d.picture("mp_kit_atlas", f.x(0.955), DEPTH + 0.2, z + 3.0, 0.56, T - 3.6 - z, "+v", f.A, "s_cinema", off=0.02)
    dentils(f, T - 0.1, 0.7, (96, 74, 64), step=0.9, h=0.2, w=0.12)
    eaves(f, T - 0.1, 0.85, 0.12, (84, 66, 58))


def rossa(f):
    """The narrow red house south of the lane: white frames, blue-grey shutters, two arches."""
    G, T = f.G, f.z1
    z = G + 3.9
    portico(f, z, 2, (206, 130, 116), ["negozio_a", "negozio_b"], spring=2.15, pier=0.65, column=0.22)
    floors(f, z, T, [0.27, 0.73], [Row(1.0, 1.0, 0.62, 0.12, frame=0.14, shut="g_grigio", run=(0.1, 0.9, "iron"), sill=None), Row(1.0, 1.0, 0.62, 0.12, frame=0.14, shut="g_grigio", iron=(0, 1), sill=None),
                                   Row(0.95, 1.0, 0.56, 0.16, frame=0.14, shut="g_grigio")], (206, 112, 98), WHITE)
    f.cornice(T - 0.3, 0.3, 0.45, WHITE)


def logge(f):
    """The pale blue house whose two upper floors are open loggias of three arches on slim columns."""
    G, T, C, W = f.G, f.z1, (186, 200, 222), (238, 240, 242)
    z = G + 3.6
    portico(f, z, 3, W, ["negozio_b", "negozio_a"], spring=2.0, pier=0.55, column=0.2, wall_in=(200, 208, 222))
    H, p = (T - 0.35 - z) / 2, (f.L - 0.5) / 3
    for i in (0, 1):
        q = z + i * H
        us = [0.25 + p * (k + 0.5) for k in range(3)]
        hs = [arch(u, q + 0.12, p - 0.5, H - 0.62, 11) for u in us]
        body = box(0, q, f.L, q + H).difference(shapely.unary_union(hs))
        f.plate(f.m, PLASTER, body, DEPTH, kit.tint(C if i else W, kit.PLASTER_MEAN))
        for h in hs:
            f.rim(f.m, PLASTER, h.exterior.coords, -0.05, DEPTH, kit.tint(W, kit.PLASTER_MEAN), inward=True)
            f.relief(fc.around(h, 0.12, True), DEPTH - 0.01, DEPTH + 0.03, W)
        for k, u in enumerate(us):                           # the wall at the back of the loggia with its doors
            f.d.picture("mp_kit_atlas", u, -2.2, q + 0.1, 1.2, H - 1.0, "+v", f.A, "f_scura", off=0.03)
        c = kit.tint((206, 214, 226), kit.PLASTER_MEAN)
        f.m.face(PLASTER, (0, -2.2, q), (f.L, -2.2, q), (f.L, -2.2, q + H), (0, -2.2, q + H), (0, 1, 0), c)
        f.m.face(PLASTER, (0, -2.2, q + H - 0.1), (f.L, -2.2, q + H - 0.1), (f.L, 0, q + H - 0.1), (0, 0, q + H - 0.1), (0, 0, -1), c)
        f.m.face(STONE, (0, -2.2, q + 0.1), (f.L, -2.2, q + 0.1), (f.L, 0.1, q + 0.1), (0, 0.1, q + 0.1), (0, 0, 1), PALE)
        for u, s in ((0.0, 1), (f.L, -1)):
            f.m.face(PLASTER, (u, -2.2, q), (u, 0, q), (u, 0, q + H), (u, -2.2, q + H), (s, 0, 0), c)
        f.sheet((0.2, DEPTH - 0.1), (f.L - 0.2, DEPTH - 0.1), q + 0.1, q + 1.05, f.A.cells["ferro"])
        f.band(q - 0.08, 0.18, 0.08, W)
    f.cornice(T - 0.35, 0.35, 0.45, W)


def dipinta(f):
    """The old house with painted scrolls on its brown-red plaster, low wide arches, one loggia arch over them."""
    G, T, C = f.G, f.z1, (206, 158, 132)
    z = G + 4.1
    portico(f, z, 3, (196, 176, 156), ["negozio_a", "bar", "negozio_b"], spring=2.0, pier=0.8, column=0.27)
    floors(f, z, T - 0.55, [0.16, 0.5, 0.84], [Row(1.0, 1.05, 0.64, 0.14, frame=0.14, iron=(0, 2), stone=(1,), bw=2.0, sill=None), Row(1.0, 1.05, 0.58, 0.16, frame=0.14, iron=(1,), sill=None)],
           C, (226, 208, 184))
    m = max(1, int(round(f.L / 2.4)))
    for i in range(m):
        for q in (z + 0.02, T - 0.55):
            f.d.picture("mp_kit_atlas", f.L * (i + 0.5) / m, DEPTH, q, f.L / m, 0.5, "+v", f.A, "fregio", off=0.03)
    f.cornice(T - 0.1, 0.12, 0.5, (150, 120, 100))


TOWER = Frame((-6170.85, 19644.95), (-6170.85 + math.cos(math.radians(TURN)), 19644.95 + math.sin(math.radians(TURN))))


class Torre(bk.Reskin):
    """The town's tower with its clock, seen over the green roofs: field stones, an open belfry, a slate hat."""
    H = 2.1
    F = TOWER
    poly = Polygon([TOWER.W(x, y, 0)[:2] for x, y in ((-2.6, -2.6), (2.6, -2.6), (2.6, 2.6), (-2.6, 2.6))])
    DROP = (*bk.Reskin.DROP, "bld_roof_flat", "bld_roof_metal")

    @classmethod
    def takes(cls, c, mat):
        return super().takes(c, mat) & (c[:, 2] > 212.0)

    def build(self, A, g):
        m, d, h = self.m, self.d, self.H
        grey, zb, zt = (214, 208, 196), 226.6, 229.4
        m.box(PIETRAME, -h, h, -h, h, 200.0, zb, grey, 3.2)
        for x in (-1, 1):
            for y in (-1, 1):
                m.box(PIETRAME, *sorted((x * h, x * (h - 0.85))), *sorted((y * h, y * (h - 0.85))), zb, zt, grey, 3.2)
        d.box(METAL, -h + 0.9, h - 0.9, -h + 0.9, h - 0.9, zb, zb + 0.05, (60, 56, 52))
        d.box(METAL, -h, h, -h, h, zt, zt + 0.12, (92, 84, 78))
        e = h + 0.55
        Q = [(-e, -e), (e, -e), (e, e), (-e, e)]
        for p, q in zip(Q, Q[1:] + Q[:1]):
            n = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
            m.tri(TENDA, [self.F.W(*p, zt), self.F.W(*q, zt), self.F.W(0, 0, zt + 2.0)], (*(n[0] * self.F.T + n[1] * self.F.N), e * 1.4), [(0, 0), (1, 0), (0.5, 1)], (116, 112, 106))
        d.picture("mp_kit_cut", h, 0.0, 222.2, 3.5, 3.5, "+u", A, "orologio", off=0.05)


P1, P2, P3, P4 = (-6052.9, 19719.6), (-6047.5, 19692.7), (-6056.2, 19689.8), (-6062.2, 19685.1)
_w = lambda s: (-6062.2 - 13.9 * s / 27.8, 19685.0 - 24.0 * s / 27.8)
_v = lambda s: (-6075.8 - 14.2 * s / 30.7, 19658.9 - 27.2 * s / 30.7)
PALACE = corners("Palazzo", [P1, P2, P3, P4], 195.5, 213.8, [palazzo_lato, palazzo_destra, palazzo_sinistra], back=1.0)
ROW = [house("Malva", *back(_w(0.0), _w(5.45), 0.15), 195.5, 213.8, malva, back=1.1),
       house("Gialla", *back(_w(5.45), _w(11.0), 0.3), 195.5, 216.7, gialla, back=1.1),
       house("Rosa", *back(_w(11.0), _w(27.8), 0.7), 195.5, 212.8, rosa, back=0.8),
       *corners("Verdi", [(-6090.7, 19666.2), (-6076.3, 19658.8), (-6090.5, 19631.8)], 195.5, 211.4, [verdi_lato, verdi], back=0.9),
       house("Crema", *back((-6090.0, 19631.7), (-6093.1, 19626.1), 0.5), 195.5, 208.3, crema, back=0.9),
       house("Corallo", *back((-6093.1, 19626.1), (-6101.7, 19607.5), 0.45), 195.5, 212.3, corallo, back=0.9)]
SOUTH = [house("Rossa", *back((-6102.6, 19605.2), (-6105.4, 19598.4), 0.1), 195.5, 210.9, rossa, back=0.9),
         house("Logge", *back((-6105.4, 19598.4), (-6109.0, 19589.6), 0.1), 195.5, 208.1, logge, back=0.9),
         house("Dipinta", *back((-6109.4, 19587.4), (-6114.7, 19574.3), 0.1), 195.5, 208.6, dipinta, back=0.9)]
BUILDINGS = [*PALACE, *ROW, *SOUTH, Torre]


# ------------------------------------------------------------------ pictures
def signs(A, rng):
    from bellinzona_piazza import scroll_band
    A.put("fregio", scroll_band(380, 100, (232, 226, 214), (150, 58, 56), (74, 88, 150)))
    A.put("arco_ferro", iron_arch())
    A.put("stemma", crest())
    A.put("orologio", clock())
    A.put("g_grigio", fc.louvre(56, 180, (134, 148, 164)))
    text(A, "s_monotti", "MONOPOLI PUTTANESCA SA", 620, 54, (222, 178, 70), 42, bg=(38, 34, 34, 255))
    text(A, "s_pizzeria", "RISTORANTE PORTIKO", 420, 60, (240, 230, 206), 40, font=kit.SERIF)
    text(A, "s_gelato", "Bar Gelateria Piadone", 420, 42, (178, 52, 40), 32, font=kit.SERIF)
    text(A, "s_crepes", "RISTORANTE PIZZERIA GELATI CREPES", 620, 42, (52, 74, 60), 30)
    text(A, "s_contrada", "CONTRARIA  CAFFÈ BAR", 440, 60, (236, 206, 150), 40, font=kit.SERIF)
    text(A, "s_coup", "coup", 260, 84, (240, 110, 30), 76)
    s = "CINEMA TREX"
    col = Image.new("RGBA", (60, 62 * len(s)), (28, 26, 28, 255))
    for i, ch in enumerate(s):
        if ch != " ":
            col.paste(kit.letters(ch, 60, 62, (240, 238, 232, 255), (28, 26, 28, 255), kit.INTER_B, 46), (0, 62 * i))
    A.put("s_cinema", col)


def iron_arch(w=170, h=280):
    """The tall arched window of the yellow house: dark glass with leaded circles, a wooden frame."""
    im = Image.new("RGBA", (w, h), (44, 54, 58, 255))
    d = ImageDraw.Draw(im)
    for y in range(24, 100, 26):
        for x in range(14, w, 28):
            d.ellipse([x - 13, y - 13, x + 13, y + 13], outline=(108, 122, 118, 255), width=2)
    for x in (4, w // 3, 2 * w // 3, w - 5):
        d.line([(x, 0), (x, h)], fill=(70, 60, 50, 255), width=6)
    for y in (104, h - 60, h - 4):
        d.line([(0, y), (w, y)], fill=(70, 60, 50, 255), width=6)
    return im


def crest(w=110, h=260):
    """The painted coat of arms on the bend of the palace."""
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    R, B = (176, 58, 44, 255), (70, 110, 168, 255)
    c = w // 2
    d.ellipse([c - 14, 4, c + 14, 32], fill=R)
    d.ellipse([c - 26, 40, c + 26, 66], outline=R, width=9)
    d.ellipse([c - 46, 70, c + 46, 214], fill=R)
    d.ellipse([c - 30, 88, c + 30, 196], fill=(214, 176, 90, 255))
    d.ellipse([c - 24, 96, c + 24, 188], fill=B)
    d.ellipse([c - 9, 112, c + 9, 172], fill=(236, 232, 222, 255))
    d.polygon([(c - 22, 208), (c + 22, 208), (c, 254)], fill=R)
    return im


def clock(n=260):
    """The dial painted on the plaster of the tower, with Roman numerals as strokes."""
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c, r = n / 2, n / 2 - 2
    d.ellipse([2, 2, n - 3, n - 3], fill=(214, 206, 190, 255), outline=(70, 62, 54, 255), width=5)
    d.ellipse([c - r * 0.62, c - r * 0.62, c + r * 0.62, c + r * 0.62], outline=(120, 108, 92, 255), width=2)
    for k, w in enumerate((3, 1, 2, 3, 2, 1, 2, 3, 4, 2, 1, 2)):
        a = math.radians(30 * k)
        for j in range(w):
            t = a + (j - (w - 1) / 2) * 0.075
            s, q = math.sin(t), -math.cos(t)
            d.line([(c + r * 0.66 * s, c + r * 0.66 * q), (c + r * 0.92 * s, c + r * 0.92 * q)], fill=(48, 42, 38, 255), width=5)
    for a, ln, w in ((100, 0.5, 9), (310, 0.78, 6)):
        t = math.radians(a)
        d.line([(c - 0.12 * r * math.sin(t), c + 0.12 * r * math.cos(t)), (c + ln * r * math.sin(t), c - ln * r * math.cos(t))], fill=(36, 32, 30, 255), width=w)
    return im


def textures():
    rng = np.random.default_rng(1922)
    return shared_textures(rng), atlas(rng, shared_cells, signs)


def ovest_step(root, report=None):
    return bk.step("locarno_ovest", BUILDINGS, textures, root, report, origin_z=200.0, mats=materials)
