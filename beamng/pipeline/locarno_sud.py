"""The south side of Piazza Grande at Locarno by hand from free photos (2026-12-26): the yellow palace of the electricity company
over its grey arches, the narrow house of rusticated stone, the long one with green shutters, the post of granite fins, and the
square itself: river cobbles with the two strips of granite slabs and the old tram rails, the benches, the stacked stones, the
café tables, the lamps on their wires.

Photos (docs/locarno_foto.md): Wikimedia Commons 2005-2026, Mapillary 2023. Everything is drawn here, no photo is a texture. Company
names are parodies.
"""
import math
import numpy as np
import shapely
from shapely.geometry import LineString, Polygon, box
import bng
import bellinzona_kit as bk
import case_kit as kit
import facciate as fc
from bellinzona_piazza import cafe
from case_kit import Frame, PLASTER
from facciate import DEPTH, STONE, arch, rect
from locarno_case import CIOTTOLI, GRANITE, PALE, WHITE, corners, inset, materials, shared_cells, shared_textures
from locarno_nord import grooves
from locarno_ovest import SHADE
from lugano_riva import METAL, Extra, Row, atlas, eaves, even, floors, stone_balcony, text

YELLOW, STEEL, PEACH, RED = (242, 218, 156), (198, 198, 194), (240, 216, 176), (212, 128, 100)
CLEAR, SLAB, RAIL = (238, 236, 228), (214, 212, 206), (92, 84, 78)
NZ = 195.0


# ------------------------------------------------------------------ the palace of the electricity company
def _arches(f, z, n, u0, u1, cells, w, spring):
    """The holes of a row of n arches between u0 and u1."""
    p = (u1 - u0) / n
    return [(arch(u0 + p * (i + 0.5), f.G, w, spring + w / 2, 11), cells[(n - 1 - i) % len(cells)]) for i in range(n)]


def _rings(f, holes, col):
    for h, _ in holes:
        a, b, c, t = h.bounds
        f.relief(fc.around(h, 0.24).intersection(box(-9, f.G + 0.02, 999, t + 1)), DEPTH - 0.01, DEPTH + 0.05, col)
        f.relief(Polygon([((a + c) / 2 - 0.16, t - 0.03), ((a + c) / 2 + 0.16, t - 0.03), ((a + c) / 2 + 0.24, t + 0.42), ((a + c) / 2 - 0.24, t + 0.42)]), DEPTH, DEPTH + 0.12, col)


def _coping(f, T):
    f.cornice(T - 0.55, 0.55, 0.7, CLEAR, dentil=0.55)
    f.m.box(STONE, -0.05, f.L + 0.05, -0.3, 0.2, T, T + 0.75, CLEAR, 2.0)
    f.d.box(STONE, -0.1, f.L + 0.1, -0.35, 0.26, T + 0.75, T + 0.87, SHADE, 2.0)


def ses(f):
    G, T, d, L = f.G, f.z1, f.d, f.L
    z = G + 4.95
    c = L / 2
    bank, bar = ["negozio_b"], ["bar"]                       # the bank is on the viewer's right
    holes = [*_arches(f, z, 4, 0.7, c - 3.4, bank, 2.7, 2.35), *_arches(f, z, 4, c + 3.4, L - 0.7, bar, 2.7, 2.35), (rect(c, G, 2.6, 3.7), "portone")]
    f.wall(f.z0, z, STEEL, STONE, holes)
    grooves(f, G + 0.9, z - 0.5, 0, L, 0.5, [h.buffer(0.26) for h, _ in holes] + [box(c - 2.9, 0, c + 2.9, 999)])
    _rings(f, holes[:-1], (190, 190, 186))
    f.relief(fc.around(holes[-1][0], 0.3), DEPTH, DEPTH + 0.1, (196, 196, 192))
    for s in (-1, 1):                                        # the portal: two columns, the slab with its lattice rail
        u = c + s * 2.15
        d.box(STONE, u - 0.42, u + 0.42, DEPTH + 0.35, DEPTH + 1.19, G - 0.6, G + 0.5, STEEL, 2.0)
        bk.lathe(f.m, STONE, u, DEPTH + 0.77, [(0.36, G + 0.5), (0.31, G + 0.6), (0.27, z - 0.85), (0.36, z - 0.68), (0.4, z - 0.6)], (196, 196, 192), 12)
        d.box(STONE, u - 0.42, u + 0.42, DEPTH + 0.35, DEPTH + 1.19, z - 0.6, z - 0.45, STEEL, 2.0)
    f.m.box(STONE, c - 2.8, c + 2.8, DEPTH, DEPTH + 1.35, z - 0.45, z + 0.1, (196, 196, 192), 2.0)
    f.sign("s_ses", c, z - 0.38, 4.6, 0.34, DEPTH + 1.35)
    f.band(z - 0.02, 0.34, 0.16, (196, 196, 192))
    top = T - 0.55
    a, b = c - 11.0, c + 11.0                                # the middle part comes forward between its pilasters
    us = [c + (i - 2) * 4.15 for i in range(5)]
    tall = [rect(u, z + 1.05, 1.5, 3.6) for u in us]
    outer = [f.L - u for u in (2.6, 6.9)] + [6.9, 2.6]
    small = [rect(u, z + k, 1.15, 2.0) for k in (0.95, 5.1) for u in outer]
    f.wall(z, T, YELLOW, PLASTER, [*[(h, "f_rolle") for h in tall], *[(h, "f_rolle") for h in small]])
    for h in tall:
        x0, z0, x1, t = h.bounds
        u = (x0 + x1) / 2
        f.surround(h, CLEAR, 0.2, 0.08, 0)
        f.relief(box(u - 0.8, t + 0.25, u + 0.8, t + 0.95), DEPTH, DEPTH + 0.05, CLEAR)
        for s in (-1, 1):
            f.relief(shapely.Point(u + s * 0.42, t + 0.6).buffer(0.2, quad_segs=3), DEPTH + 0.05, DEPTH + 0.1, SHADE)
        d.box(STONE, u - 1.15, u + 1.15, DEPTH, DEPTH + 0.34, t + 0.95, t + 1.13, CLEAR, 2.0, skip=("-v",))
        f.relief(Polygon([(u - 1.15, t + 1.13), (u + 1.15, t + 1.13), (u, t + 1.68)]), DEPTH, DEPTH + 0.3, CLEAR)
        f.balustrade(x0 - 0.35, x1 + 0.35, z + 0.34, 0.72, DEPTH + 0.09, CLEAR, step=0.24)
    for h in small:
        f.surround(h, CLEAR, 0.17, 0.06, 0.12, hat="flat")
    for i in range(6):                                       # Ionic pilasters
        u = c + (i - 2.5) * 4.15
        f.pilaster(u, z + 0.32, top - 0.75, 0.62, CLEAR, 0.16, CLEAR)
        for s in (-1, 1):
            f.relief(shapely.Point(u + s * 0.32, top - 0.86).buffer(0.17, quad_segs=3), DEPTH + 0.14, DEPTH + 0.28, CLEAR)
    d.box(STONE, a, b, DEPTH, DEPTH + 0.22, top - 0.72, top, CLEAR, 2.0, skip=("-v",))
    f.band(z + 4.35, 0.2, 0.07, CLEAR, 0.0, a - 0.1)
    f.band(z + 4.35, 0.2, 0.07, CLEAR, b + 0.1, L)
    _coping(f, T)
    bk.baluster_row(d, a, b, T + 0.87, 0.95, -0.02, CLEAR, step=0.36, piers=4.15)
    for i in range(6):
        bk.lathe(d, STONE, c + (i - 2.5) * 4.15 * (a - b + 0.32) / (a - b), -0.02, [(0.16, T + 1.82), (0.08, T + 1.95), (0.2, T + 2.2), (0.0, T + 2.5)], CLEAR, 7)
    f.awning(f.x(0.24), z - 0.6, 15.6, 3.0, (240, 238, 230), drop=0.7, sign="s_verbano")
    f.sign("s_cler", f.x(0.88), z - 0.42, 2.2, 0.36)


def ses_lato(f):
    G, T = f.G, f.z1
    z = G + 4.95
    n = max(5, int(round(f.L / 5.0)))
    holes = _arches(f, z, n, 0.7, f.L - 0.7, ["f_vetrina", "negozio_a"], 2.5, 2.35)
    f.wall(f.z0, z, STEEL, STONE, holes)
    grooves(f, G + 0.9, z - 0.5, 0, f.L, 0.5, [h.buffer(0.26) for h, _ in holes])
    _rings(f, holes, (190, 190, 186))
    f.band(z - 0.02, 0.34, 0.16, (196, 196, 192))
    floors(f, z + 0.3, T - 0.5, even(n * 2, 0.02, 0.98), [Row(1.0, 1.15, 0.5, 0.22, cell="f_rolle", frame=0.17, hat="flat"), Row(1.0, 1.15, 0.5, 0.2, cell="f_rolle", frame=0.17, hat="flat")], YELLOW, CLEAR)
    f.wall(T - 0.5, T, YELLOW)
    _coping(f, T)


SES_RING = inset([(-6021.2, 19645.8), (-5981.9, 19655.4), (-5972.8, 19616.2), (-6011.7, 19606.7)], 0.35)
SES = corners("Elettrica", [*SES_RING, SES_RING[0]], NZ, 211.7, [ses, ses_lato, ses_lato, ses_lato], back=0.9)


# ------------------------------------------------------------------ the narrow house of rusticated stone
def _bugnata(f, ground, axes):
    G, T, d = f.G, f.z1, f.d
    z = G + 5.0
    f.wall(f.z0, z, STEEL, STONE, ground)
    cut = [h.buffer(0.22) for h, _ in ground]
    grooves(f, G + 0.8, z - 0.35, 0, f.L, 0.46, cut)
    _rings(f, [g for g in ground if g[1] != "portone"], (194, 194, 190))
    e = min(1.5, f.L * 0.12)                                 # the grey corners go up to the eaves
    H = T - 0.6 - z
    us = [f.x(s) for s in axes]
    one = [rect(u, z + 0.5, 1.25, H * 0.27) for u in us]
    two = [arch(u, z + H * 0.43, 1.25, H * 0.27, 9) for u in us]
    tre = [rect(u, z + H * 0.8, 1.05, H * 0.13) for u in us]
    f.wall(z, T, RED, PLASTER, [*[(h, "f_rolle") for h in one], *[(h, "f_scura") for h in two], *[(h, "f_media") for h in tre]])
    for u0, u1 in ((0.0, e), (f.L - e, f.L)):
        f.relief(box(u0, z, u1, T - 0.4), DEPTH - 0.01, DEPTH + 0.05, STEEL)
        grooves(f, z + 0.2, T - 0.6, u0, u1, 0.46)
    for h in one:
        f.surround(h, CLEAR, 0.18, 0.08, 0, hat="flat")
    for h in two:
        f.relief(fc.around(h, 0.24), DEPTH - 0.01, DEPTH + 0.08, CLEAR)
        x0, b, x1, _t = h.bounds
        f.iron_balcony((x0 + x1) / 2, b - 0.04, 2.0, 0.55, slab=PALE)
    for h in tre:
        f.surround(h, CLEAR, 0.14, 0.06, 0.1)
    for u in [(p + q) / 2 for p, q in zip(us, us[1:])]:
        f.pilaster(u, z + 0.35, T - 0.7, 0.5, CLEAR, 0.1, CLEAR)
    f.band(z + H * 0.75, 0.22, 0.1, CLEAR)
    f.band(z - 0.02, 0.3, 0.16, (196, 196, 192))
    f.cornice(T - 0.5, 0.5, 0.85, CLEAR, dentil=0.7)
    eaves(f, T, 1.0, 0.12, (104, 84, 72))


def bugnata(f):
    G = f.G
    _bugnata(f, [(arch(f.x(0.19), G + 0.55, 2.5, 3.1, 11), "f_vetrina"), (rect(f.x(0.5), G, 1.9, 3.3), "portone"), (arch(f.x(0.81), G + 0.55, 2.5, 3.1, 11), "f_vetrina")], [0.24, 0.5, 0.76])
    z = G + 5.0
    stone_balcony(f, f.L / 2, z + 0.25, f.L * 0.76, (200, 200, 196), out=1.0)
    for i in range(5):
        f.flowers(f.L * (0.18 + 0.16 * i), z + 1.1, 1.6, DEPTH + 0.95, 0.4)
    f.sign("s_efg", f.x(0.5), G + 3.75, 2.4, 0.6)


def bugnata_lato(f):
    n = 3
    _bugnata(f, [(arch(f.x((i + 0.5) / n), f.G + 0.55, 2.3, 3.0, 11), "f_vetrina") for i in range(n)], [(i + 0.5) / n for i in range(n)])


BUGNATA = corners("Bugnata", inset([(-6038.2, 19626.8), (-6041.5, 19641.2), (-6026.4, 19645.0), (-6022.3, 19626.3)], 0.6), NZ, 212.8, [bugnata_lato, bugnata, bugnata_lato], back=1.1)


# ------------------------------------------------------------------ the house with the green shutters
def _persiane(f, axes, holes, run):
    G, T = f.G, f.z1
    z = G + 4.3
    f.wall(f.z0, z, STEEL, STONE, holes)
    f.d.box(STONE, 0, f.L, DEPTH, DEPTH + 0.06, f.z0, G + 0.5, GRANITE, 2.0, skip=("-v",))
    floors(f, z, T - 0.2, axes, [Row(1.0, 1.0, 0.58, 0.2, frame=0.1, shut="g_verde2"), Row(1.0, 1.0, 0.62, 0.14, frame=0.1, shut="g_verde2", run=run, sill=None)], PEACH, (232, 222, 200))
    f.band(z - 0.05, 0.25, 0.12, (196, 196, 192))
    f.wall(T - 0.2, T, PEACH)
    eaves(f, T, 0.8, 0.12, (98, 84, 76), under=(150, 130, 110))


def persiane_nord(f):
    G = f.G
    _persiane(f, even(5), [(rect(f.x(s), G + 1.2, 1.0, 1.2), "f_scura") for s in (0.1, 0.3, 0.9)] + [(rect(f.x(0.6), G, 3.2, 2.8), "negozio_a")], (0.02, 0.98, "iron"))


def persiane_ovest(f):
    G = f.G
    _persiane(f, even(10), [(rect(f.x(s), G + (0.0 if i % 3 == 1 else 0.35), 3.6, 3.0 - (0.0 if i % 3 == 1 else 0.35)), ("negozio_a", "negozio_b", "bar")[i % 3]) for i, s in enumerate(even(6))], (0.02, 0.3, "iron"))
    f.awning(f.x(0.25), G + 3.7, 9.0, 1.6, (120, 60, 48), drop=0.5)
    f.sign("s_orol", f.x(0.58), G + 3.35, 3.4, 0.6)


def rossiccia(f):
    """The house beside it, brick red roof, the same height of floors."""
    G, T, C = f.G, f.z1, (236, 226, 204)
    z = G + 4.2
    f.wall(f.z0, z, (206, 202, 194), STONE, [(rect(f.x(s), G, 3.4, 2.9), c) for s, c in ((0.16, "negozio_b"), (0.42, "bar"), (0.84, "negozio_a"))] + [(rect(f.x(0.63), G, 1.2, 2.5), "porta")])
    floors(f, z, T, even(5), [Row(1.0, 1.0, 0.56, 0.2, frame=0.12, shut="g_bruno", iron=(2,)), Row(1.0, 1.0, 0.56, 0.2, frame=0.12, shut="g_bruno"), Row(0.85, 1.0, 0.5, 0.22, frame=0.12, shut="g_bruno")][:2 if T - z < 9 else 3], C, WHITE)
    f.band(z - 0.05, 0.22, 0.1, WHITE)
    eaves(f, T, 0.8, 0.12, (120, 84, 66), under=(150, 110, 84))


PERSIANE = corners("Persiane", inset([(-6078.8, 19600.0), (-6070.8, 19615.0), (-6051.7, 19639.0), (-6042.7, 19629.0), (-6062.0, 19606.0)], 0.6)[1:4], NZ, 208.3, [persiane_ovest, persiane_nord], back=1.1)
ROSSICCIA = corners("Rossiccia", inset([(-6078.8, 19600.0), (-6070.8, 19615.0), (-6058.0, 19608.0), (-6067.0, 19593.0)], 0.6)[:2], NZ, 209.2, [rossiccia], back=1.1)


def basso(f):
    """The low glass front of the modern block at the mouth of the street."""
    n = max(2, int(round(f.L / 3.4)))
    f.wall(f.z0, f.z1, (222, 218, 208), PLASTER, [(rect(f.L * (i + 0.5) / n, f.G, f.L / n - 0.5, 3.0), "f_vetrina" if i % 2 else "negozio_a") for i in range(n)])
    f.d.box(METAL, 0.0, f.L, DEPTH, DEPTH + 0.9, f.G + 3.25, f.G + 3.45, (120, 118, 114), 2.0)


def moderno(f):
    """The block itself: bands of windows between light parapets."""
    z, T = f.G + 6.0, f.z1
    n, H = max(2, int(round(f.L / 2.6))), (T - z) / 3
    holes = [(rect(f.L * (i + 0.5) / n, z + H * k + 0.95, f.L / n - 0.42, 1.65), "f_grigia") for k in range(3) for i in range(n)]
    f.wall(f.z0, T, (226, 220, 206), PLASTER, holes)
    for k in range(3):
        f.band(z + H * k + 0.72, 0.18, 0.12, (196, 190, 178))
    f.cornice(T - 0.3, 0.3, 0.25, (196, 190, 178))


# ------------------------------------------------------------------ the post
def posta(f):
    """Six floors of glass in shallow points between fins of light granite, over a dark ground floor set back."""
    G, T, m, d, A = f.G, f.z1, f.m, f.d, f.A
    z = G + 3.1
    f.arcade = True                                          # its own wall stands 1.2 m back
    n = max(4, int(round(f.L / 5.0)))
    p, w = (f.L - 0.9) / n, 0.9
    f.plate(m, STONE, box(0, f.z0, f.L, z), -1.2, (74, 72, 70))
    for i in range(n):
        d.picture("mp_kit_atlas", 0.45 + p * (i + 0.5), -1.2, G, p - 1.2, 2.7, "+v", A, "f_vetrina", off=0.03)
    d.face(STONE, (0, -1.2, z), (f.L, -1.2, z), (f.L, DEPTH, z), (0, DEPTH, z), (0, 0, -1), (90, 88, 86))
    for u in np.arange(0, f.L, 3.0):                         # the paving runs in under the building
        e = min(u + 3.0, f.L)
        V = [(u, -1.2), (e, -1.2), (e, 1.75), (u, 1.75)]
        d.quad(STONE, [d.F.W(a, v, max(f.g(a, v), f.g(a, 0.5)) + 0.09) for a, v in V], (0, 0, 1), [(a / 2, v / 2) for a, v in V], (178, 176, 170))
    for i in range(n + 1):
        u = w / 2 + p * i
        m.box(STONE, u - w / 2, u + w / 2, -0.3, DEPTH + 0.5, G - 0.8 if i % 2 == 0 else z - 0.25, T + 0.5, (236, 234, 230), 2.0)
    q = (T - z) / 6
    x0, y0, x1, y1 = A.cells["f_posta"]
    xm = (x0 + x1) / 2
    out = 0.75
    for i in range(n):
        a, c, b = w + p * i, 0.45 + p * (i + 0.5), p * (i + 1)
        for k in range(6):
            zb = z + q * k
            for (ua, va, ub, vb, s, xa, xb) in ((a, 0.05, c, out, -1, x0, xm), (c, out, b, 0.05, 1, xm, x1)):
                nf = (s * (out - 0.05), abs(ub - ua), 0)
                m.face(STONE, (ua, va, zb - 0.05), (ub, vb, zb - 0.05), (ub, vb, zb + q * 0.46), (ua, va, zb + q * 0.46), nf, (214, 210, 204), 2.0)
                m.face("mp_kit_atlas", (ua, va, zb + q * 0.46), (ub, vb, zb + q * 0.46), (ub, vb, zb + q), (ua, va, zb + q), nf, (255, 255, 255), uvs=[(xa, y0), (xb, y0), (xb, y1), (xa, y1)])
        for zz, s in ((z - 0.05, -1), (T, 1)):                # the points' under and upper sides
            d.tri(STONE, [d.F.W(a, 0.05, zz), d.F.W(b, 0.05, zz), d.F.W(c, out, zz)], (0, 0, s), [(a / 2, 0), (b / 2, 0), (c / 2, out / 2)], (150, 148, 144))
    d.box(STONE, 0, f.L, -0.3, 0.06, T - 0.05, T + 0.3, (150, 148, 144), 2.0)


def posta_nord(f):
    posta(f)
    f.d.box(METAL, f.x(0.66) - 2.6, f.x(0.66) + 2.6, 0.45, 0.6, f.z1 + 0.6, f.z1 + 0.68, (70, 70, 72), 2.0)
    f.sign("s_posta", f.x(0.66), f.z1 + 0.68, 5.0, 1.05, 0.55)
    f.sign("s_zurigo", f.x(0.2), f.z1 + 0.6, 4.2, 0.8, 0.55)


POSTA_RING = inset([(-5974.4, 19656.1), (-5935.8, 19665.6), (-5927.8, 19631.1), (-5966.7, 19622.2)], 0.35)
POSTA = corners("Posta", [*POSTA_RING, POSTA_RING[0]], NZ, 213.7, [posta_nord, posta, posta, posta], back=1.0)
MODERNO = [*corners("Moderno", [(-6094.0, 19587.15), (-6090.1, 19595.65), (-6069.75, 19586.25)], NZ, 213.1, [moderno, moderno], back=1.9),
           *corners("Basso", [(-6092.65, 19590.65), (-6089.25, 19598.65), (-6078.7, 19593.65)], NZ, 201.0, [basso, basso], back=0.7)]
FACADES = [*SES, *BUGNATA, *PERSIANE, *ROSSICCIA, *MODERNO, *POSTA]


# ------------------------------------------------------------------ the paving
SQUARE = Polygon([(-6107, 19588), (-6095, 19588), (-6079, 19599), (-6070.5, 19615), (-6051.5, 19639.2), (-6041.7, 19641), (-6026, 19645), (-6021, 19646), (-5982, 19655.5), (-5974.5, 19656),
                  (-5958, 19661), (-5953, 19688.6), (-5962, 19691), (-5979, 19692), (-5983.5, 19690), (-5995.5, 19688), (-6017.5, 19688), (-6019, 19697.6), (-6028.7, 19697), (-6042, 19695.5),
                  (-6045, 19698), (-6062.5, 19685), (-6076.5, 19661), (-6104, 19607), (-6110, 19590)])
LINE_A = LineString([(-6041, 19692), (-6041, 19689), (-6038.3, 19678), (-6033.3, 19670.5), (-6026.7, 19665), (-6016.7, 19659.4)])
LINE_B = LineString([(-6096, 19597.5), (-6085.7, 19610.7), (-6072.9, 19625), (-6058.6, 19640), (-6047.9, 19645), (-6030, 19649.3), (-6016, 19655.5), (-5985, 19663), (-5959, 19669.5)])


def _smooth(line, k=2):
    """Corner cutting, so that the strips bend like the tram did."""
    P = np.array(line.coords)
    for _ in range(k):
        Q = np.empty((2 * len(P) - 2, 2))
        Q[0::2], Q[1::2] = P[:-1] * 0.75 + P[1:] * 0.25, P[:-1] * 0.25 + P[1:] * 0.75
        P = np.r_[P[:1], Q[1:-1], P[-1:]]
    return LineString(P)


def _beside(line, d, w):
    return line.offset_curve(d, join_style="mitre").buffer(w / 2, cap_style="flat", join_style="mitre")


A_, B_ = _smooth(LINE_A), _smooth(LINE_B)
SLABS = shapely.unary_union([_beside(x, s * 1.05, 0.9) for x in (A_, B_) for s in (-1, 1)])
RAILS = shapely.unary_union([_beside(B_, s, 0.07) for s in (2.3, 3.3)]).difference(SLABS)
JOINT = 1.25                                              # m, the length of a granite slab


class Ciottoli(Extra):
    """The square's own road surface in river cobbles; the strips of slabs and the rails are cut out of its triangles."""
    F = Frame((-6000.0, 19670.0), (-5999.0, 19670.0))
    TAKES = ("mp_road_cobble", "mp_road_asphalt", "mp_hard_asphalt", "mp_road_sett", "mp_hard_sett", "mp_hard_cobble")
    TILE = 4.0
    parts = ()

    def put(self, mat, tri, col, uv=None):
        P, N, T, C = self.m.parts.setdefault(mat, ([], [], [], []))
        n = bng.flat_normals_soup(tri.reshape(-1, 3)).reshape(-1, 3, 3)
        P.extend(tri)
        N.extend(np.where(n[..., 2:] < 0, -n, n))
        T.extend(tri[:, :, :2] / self.TILE if uv is None else uv)
        C.extend(np.tile(np.array([*[c / 255 for c in col], 1.0]), (len(tri), 3, 1)))

    def build(self, A, g):
        shapely.prepare(both := shapely.union(SLABS, RAILS))
        for tri in self.parts:
            P = shapely.polygons(tri[:, [0, 1, 2, 0], :2])
            hit = shapely.intersects(both, P)
            self.put(CIOTTOLI, tri[~hit], (255, 255, 255))
            for t, p in zip(tri[hit], P[hit]):
                nn = np.cross(t[1] - t[0], t[2] - t[0])
                if abs(nn[2]) < 1e-9:
                    continue
                for shape, mat, col in ((p.difference(both), CIOTTOLI, (255, 255, 255)), (p.intersection(SLABS), STONE, SLAB), (p.intersection(RAILS), STONE, RAIL)):
                    L = [np.array(shapely.geometry.polygon.orient(h).exterior.coords)[:3] for g_ in getattr(shape, "geoms", [shape]) if g_.geom_type == "Polygon" and g_.area > 1e-4
                         for h in shapely.constrained_delaunay_triangles(g_).geoms]
                    if L:
                        q = np.array(L)
                        z = t[0, 2] - ((q - t[0, :2]) @ nn[:2]) / nn[2]
                        self.put(mat, np.concatenate([q, z[..., None]], 2), col)
        self.joints(g)

    def joints(self, g):
        """The dark joints between the slabs."""
        for line in (A_, B_):
            for s in np.arange(JOINT, line.length - 0.2, JOINT):
                p, q = np.array(line.interpolate(s - 0.05).coords[0]), np.array(line.interpolate(s + 0.05).coords[0])
                t = (q - p) / np.hypot(*(q - p))
                n = np.array([-t[1], t[0]])
                for o in (-1.05, 1.05):
                    c = (p + q) / 2 + n * o
                    if not SQUARE.contains(shapely.Point(c)):
                        continue
                    e = [c + n * i * 0.44 + t * j * 0.012 for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                    self.d.quad(STONE, [(*x, g(*x) + 0.022) for x in e], (0, 0, 1), [(0, 0), (0.4, 0), (0.4, 0.02), (0, 0.02)], (110, 106, 100))


# ------------------------------------------------------------------ what stands on it
BENCHES = [(-6051.0, 19650.6, 10), (-6046.5, 19653.6, 10), (-6041.6, 19650.7, 12), (-6037.4, 19654.0, 14), (-6034.4, 19656.8, 10)]
POTS = [(-6057.6, 19676.8), (-6016.6, 19684.6), (-5984.0, 19658.6), (-6066.4, 19626.2)]
WIRES = [((-6088.0, 19636.5, 207.6), (-6052.2, 19638.0, 207.6)), ((-6068.5, 19673.0, 208.4), (-6034.5, 19642.4, 208.0)), ((-6035.5, 19696.8, 208.0), (-6021.0, 19645.2, 209.6)),
         ((-6010.0, 19688.0, 209.6), (-6002.0, 19650.0, 210.2)), ((-5989.0, 19689.6, 208.2), (-5987.0, 19653.8, 210.2)), ((-5970.0, 19696.2, 209.6), (-5967.0, 19657.8, 211.0))]


class Arredo(Extra):
    """Stone benches, the stacked stones on their plinth, red flower pots, lamps on wires across the square."""
    F = Frame((-6042.0, 19641.2), (-6041.0, 19641.45))

    def build(self, A, g):
        m, d, F, rng = self.m, self.d, self.F, np.random.default_rng(24)
        for x, y, a in BENCHES:
            z, c, s = g(x, y), math.cos(math.radians(a)), math.sin(math.radians(a))
            slab = lambda u0, u1, v0, v1, z0, z1, col: m.prism(STONE, np.c_[F.uv(np.array([[x + u * c - v * s, y + u * s + v * c, 0] for u, v in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))]))], z0, z1, col, 2.0)
            slab(-1.3, 1.3, -0.24, 0.24, z + 0.36, z + 0.5, PALE)
            for e in (-1, 1):
                slab(*sorted((e * 1.02, e * 1.2)), -0.22, 0.22, z - 0.2, z + 0.36, GRANITE)
        z = g(-6042.0, 19641.2)
        m.box(STONE, -0.75, 0.75, -0.75, 0.75, z - 0.3, z + 0.32, GRANITE, 2.0)
        h = z + 0.32
        for r, t in ((0.5, 0.42), (0.62, 0.4), (0.42, 0.3), (0.58, 0.44), (0.4, 0.28), (0.52, 0.36), (0.36, 0.3), (0.44, 0.34)):
            u, v = rng.uniform(-0.07, 0.07, 2)
            bk.lathe(m, STONE, u, v, [(r * 0.45, h), (r * 0.92, h + t * 0.25), (r, h + t * 0.5), (r * 0.9, h + t * 0.78), (r * 0.4, h + t)], (58, 58, 60), 10, 0.86)
            h += t * 0.94
        for x, y in POTS:
            u, v = (float(q) for q in np.ravel(F.uv(np.array([[x, y, 0.0]]))))
            z = g(x, y)
            bk.lathe(m, STONE, u, v, [(0.42, z - 0.1), (0.62, z + 0.85), (0.68, z + 0.85), (0.68, z + 1.0), (0.55, z + 1.0), (0.0, z + 0.94)], (188, 34, 32), 12)
            for i in range(9):
                a, r = rng.uniform(0, 2 * math.pi), rng.uniform(0.0, 0.42)
                d.blob("mp_kit_fiori", F.W(u + r * math.cos(a), v + r * math.sin(a), z + rng.uniform(1.1, 1.6)), (0.34, 0.34, 0.3), (255, 255, 255), rng, k=6)
        for p, q in WIRES:
            p, q = np.array(p), np.array(q)
            t = np.linspace(0, 1, 9)
            L = p + (q - p) * t[:, None] - np.c_[0 * t, 0 * t, 2.8 * t * (1 - t)]
            d.tube(METAL, L, 0.02, (50, 50, 52), k=3)
            u, v = (float(x) for x in np.ravel(F.uv(L[4:5])))
            zz = L[4][2]
            bk.lathe(d, METAL, u, v, [(0.24, zz - 0.62), (0.24, zz - 0.5), (0.1, zz - 0.25), (0.03, zz - 0.2), (0.03, zz)], (196, 198, 200), 9)
            bk.lathe(d, METAL, u, v, [(0.0, zz - 0.8), (0.17, zz - 0.72), (0.23, zz - 0.62)], (244, 240, 222), 9)


CREMA_T, VERDE_T, BLU_T = (236, 230, 214), (70, 112, 84), (60, 92, 150)
CAFES = [cafe("TavoliVerdi", (-6077.6, 19658.0), (-6089.6, 19634.2), 3, 11, (196, 92, 40), [(232, 230, 224), (196, 92, 40)], [(4.0, 6.6, 3.6, CREMA_T), (9.4, 6.6, 3.6, CREMA_T), (14.8, 6.6, 3.6, CREMA_T), (20.2, 6.6, 3.6, CREMA_T)]),
         cafe("TavoliRosa", (-6063.6, 19682.6), (-6075.4, 19662.6), 3, 9, (176, 60, 44), [(236, 236, 232)], [(4.0, 6.4, 3.4, CREMA_T), (9.5, 6.4, 3.4, VERDE_T), (15.0, 6.4, 3.4, CREMA_T)]),
         cafe("TavoliBanca", (-6029.4, 19696.6), (-6037.4, 19695.2), 2, 4, (60, 60, 64), [(214, 212, 206)], [(2.2, 2.4, 2.9, CREMA_T), (6.0, 2.4, 2.9, CREMA_T)]),
         cafe("TavoliVerbano", (-6001.0, 19651.0), (-5986.4, 19654.6), 2, 7, (96, 76, 56), [(236, 236, 232)], [])]
BUILDINGS = [*FACADES, Ciottoli, *CAFES, Arredo]


# ------------------------------------------------------------------ pictures
def bay(w, h, rng):
    """The dark mirror glass of the post, two panes a side."""
    from PIL import Image, ImageDraw
    y = np.linspace(0, 1, h)[:, None, None]
    im = np.array((58, 84, 108), float) * (1 - y) + np.array((34, 46, 56), float) * y + rng.normal(0, 3, (h, w, 1))
    im = Image.fromarray(np.clip(im, 0, 255).astype(np.uint8)).convert("RGBA")
    d = ImageDraw.Draw(im)
    for x in range(0, w + 1, w // 4):
        d.line([(x, 0), (x, h)], fill=(20, 22, 24, 255), width=4)
    d.rectangle([w * 0.55, 0, w * 0.72, h], fill=(172, 178, 180, 255))
    d.rectangle([0, 0, w, 4], fill=(26, 28, 30, 255))
    return im


def cells(A, rng):
    shared_cells(A, rng)
    A.put("g_verde2", fc.louvre(56, 180, (52, 78, 58)))
    A.put("f_vetrina", kit.curtain_cell(220, 260, rng, frame=(60, 60, 60), mull=2, base=(66, 74, 78), sky=50, inside=kit.office_inside))
    A.put("portone", fc.panel_door(150, 260, (120, 122, 122)))
    A.put("f_posta", bay(300, 90, rng))


def signs(A, rng):
    text(A, "s_ses", "SOCIETÀ ELETTRIZZANTE SOPRACENERINA", 620, 44, (70, 70, 70), 32, font=kit.SERIF)
    text(A, "s_verbano", "GRAN CAFFÈ VERBANINO", 480, 36, (120, 40, 34), 28, font=kit.SERIF)
    text(A, "s_cler", "BANCA KLER", 300, 48, (40, 60, 110), 38)
    text(A, "s_efg", "EFFEGI", 240, 60, (64, 66, 70), 48, font=kit.SERIF, sp=6)
    text(A, "s_orol", "OREFICERIA TICTÀC", 420, 70, (92, 72, 40), 44, font=kit.SERIF)
    text(A, "s_posta", "LA POSTINA", 420, 88, (250, 206, 30), 74)
    text(A, "s_zurigo", "ZURIGHESE", 360, 70, (36, 70, 140), 56)


def textures():
    rng = np.random.default_rng(1908)
    return shared_textures(rng), atlas(rng, cells, signs)


def sud_step(root, report=None):
    if not bk.has(root, "locarno_sud"):
        Ciottoli.parts = bk.take_ground(root, SQUARE, Ciottoli.TAKES, wear=("mp_wear_", "mp_road_paint"))
        bk.clear_plants(root, [SQUARE.buffer(3.0), Polygon(POSTA_RING).buffer(2.6), Polygon([(-5958, 19661), (-5953, 19691), (-5896, 19695), (-5896, 19690), (-5950, 19684)])])
    return bk.step("locarno_sud", BUILDINGS, textures, root, report, origin_z=200.0, mats=materials)
