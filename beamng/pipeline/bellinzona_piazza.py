"""The houses round Piazza Collegiata at Bellinzona, its porphyry setts and its café tables, by hand from free photos (2026-12-26).

Photos (draft release foto-bellinzona-centro, never in git; docs/bellinzona_foto.md): Wikimedia Commons 161082956 (west and
north side), 181921771 (south-east side), Mapillary 2018-2026. Everything is drawn here, no photo is a texture. Company
names are parodies.

Round the square from the south-west: a grey house with a round arch, the narrow jeweller's house full of little iron balconies, the
pale yellow house with white stucco and an arched portal, the painted house (brick-red bands, a saint, a painted window), the
yellow one with green shutters and painted friezes, the terracotta bar on the corner of the lane; north the palace of the old
post with its granite arcade; east the ochre house with blue-grey shutters behind the church; south-east the cream house with
stucco and oval windows, the pink one with a painted net, a glass front of the seventies and the grey and yellow draper's.
"""
import math
import numpy as np
import shapely
import shapely.affinity
from shapely.geometry import Polygon, box
from PIL import Image, ImageDraw
import bng
import bellinzona_kit as bk
import case_kit as kit
import facciate as fc
from case_kit import Frame, PLASTER
from config import LEVEL_NAME
from facciate import DEPTH, IRON, RUST, STONE, arch, rect, segment_arch
from lugano_riva import METAL, Extra, Row, atlas, boutique, eaves, even, floors, stone_balcony, street, text, wrap

WHITE, GREY, GRANITE = (236, 232, 222), (176, 174, 168), (186, 186, 184)
GREEN = "g_verde"
RETE = "mp_kit_rete"     # the painted net of the pink house
PORFIDO = "mp_kit_porfido"   # setts laid in fans


def frieze(f, z, h, cell, u0=0.0, u1=None, n=None):
    """A painted band: the atlas picture `cell` again and again along the wall."""
    u1 = f.L if u1 is None else u1
    n = n or max(1, int(round((u1 - u0) / (h * 3.2))))
    w = (u1 - u0) / n
    for i in range(n):
        f.d.picture("mp_kit_atlas", u0 + (i + 0.5) * w, DEPTH, z, w, h, "+v", f.A, cell, off=0.02)


def painted(f, share, z, w, h, cell, off=0.02):
    f.d.picture("mp_kit_cut", f.x(share), DEPTH, z, w, h, "+v", f.A, cell, off=off)


def brackets(f, z, out, col, step=1.0, h=0.34, w=0.2):
    """The wooden or stone brackets under wide eaves."""
    n = max(2, int(round(f.L / step)))
    for i in range(n):
        u = f.L * (i + 0.5) / n
        f.d.box(STONE, u - w / 2, u + w / 2, DEPTH, DEPTH + out, z - h, z, col, 2.0, skip=("-v",))
        f.d.box(STONE, u - w / 2, u + w / 2, DEPTH, DEPTH + out * 0.55, z - h * 1.7, z - h, col, 2.0, skip=("-v", "+z"))


# ------------------------------------------------------------------ west side
def casa_arco(f):
    """Grey plaster, white shutters, a wide arch and a round iron balcony (corner of the lane to the south)."""
    G, T = 229.2, f.z1
    z = street(f, 3.7, (214, 212, 206), [(0.2, 3.6, 3.2, "scura", "segment"), (0.52, 1.8, 2.7, "vetrina_b", "arch"), (0.72, 1.0, 1.3, "f_scura"),
                                         (0.9, 1.5, 2.6, "vetrina_b", "arch")], PLASTER, GREY, G)
    f.band(G - 1, 1.9, 0.05, GRANITE)
    floors(f, z, T, even(6, 0.03, 0.97), [Row(1.0, 1.1, 0.56, 0.18, frame=0.1, shut="g_bianco", iron=(2,), bw=2.2),
                                          Row(0.9, 1.1, 0.56, 0.2, frame=0.1, shut="g_bianco", iron=(4,), bw=2.0)], (212, 210, 204), GREY)


def gioielliere(f):
    """The jeweller's: grey-beige, two axes of tall windows with an iron balcony each, a loggia of posts under the eaves."""
    G, T = 229.1, f.z1
    z = street(f, 3.5, (92, 88, 84), [(0.28, 2.7, 2.7, "vetrina_b"), (0.76, 2.4, 2.7, "vetrina")], STONE, None, G, fascia=(40, 38, 38), sign=("s_tetti", 0.5, 3.6))
    top = T - 1.75
    axes = even(3, 0.02, 0.98)
    floors(f, z, top, axes, [Row(1.0, 1.05, 0.74, 0.08, cell="f_scura", frame=0.09, iron=(0, 1, 2), bw=1.7, sill=None)] * 3, (206, 196, 186), (222, 216, 206))
    f.wall(top, T, (206, 196, 186), PLASTER, [(rect(f.x(s), top + 0.3, 0.9, 1.15), "scura") for s in even(5, 0.02, 0.98)])
    f.band(top, 0.16, 0.1, (222, 216, 206))
    eaves(f, T - 0.1, 0.9, 0.14, (82, 74, 66), (120, 104, 88))


def stucco(f):
    """Pale yellow with white lesenes and shell hats over the windows; the portal, a balcony over it on both floors."""
    G, T, d = 229.1, f.z1, f.d
    Y, W = (250, 230, 190), WHITE
    c = f.x(0.42)
    z = G + 3.75
    portal = arch(c, G, 1.75, 3.1)
    f.wall(f.z0, z, W, PLASTER, [(rect(f.x(0.16), G + 0.55, 3.5, 2.3), "vetrina_b"), (portal, "portone"), (rect(f.x(0.76), G + 0.1, 4.6, 2.8), "vetrina_b")])
    for s, w, sg in ((0.16, 3.7, "s_viaggi"), (0.76, 4.8, "s_chiosco")):
        d.box(METAL, f.x(s) - w / 2, f.x(s) + w / 2, DEPTH, DEPTH + 0.1, G + 2.85, G + 3.45, (52, 52, 54), 2.0, skip=("-v",))
        f.sign(sg, f.x(s), G + 2.95, 1.9, 0.4, DEPTH + 0.1)
    f.relief(arch(c, G, 2.5, 3.5).difference(portal), DEPTH, DEPTH + 0.16, (206, 202, 192))
    f.relief(rect(c, G + 2.95, 0.34, 0.66), DEPTH, DEPTH + 0.26, (206, 202, 192))
    axes = [0.1, 0.27, 0.42, 0.6, 0.83]
    H = (T - 0.25 - z) / 2
    us, holes = [f.x(s) for s in axes], []
    for i in (0, 1):
        holes += [(rect(u, z + i * H + (0.35 if k == 2 else 0.95), 1.0, H * 0.47 + (0.6 if k == 2 else 0.0)), "f_media") for k, u in enumerate(us)]
    f.wall(z, T, Y, PLASTER, holes)
    for h, _ in holes:
        a, b, e, t = h.bounds
        u = (a + e) / 2
        f.surround(h, W, 0.17, 0.05, 0.12)
        x = np.linspace(-1, 1, 9)                            # the stucco hat: a wave with a shell
        f.relief(Polygon([(u - 0.72, t + 0.2)] + [(u + 0.72 * q, t + 0.36 + 0.3 * math.cos(q * math.pi / 2) ** 2) for q in x] + [(u + 0.72, t + 0.2)]),
                 DEPTH, DEPTH + 0.09, W)
        f.relief(shapely.Point(u, t + 0.45).buffer(0.17, quad_segs=2), DEPTH + 0.09, DEPTH + 0.15, W)
        f.relief(Polygon([(u - 0.4, b - 0.12), (u + 0.4, b - 0.12), (u, b - 0.42)]), DEPTH, DEPTH + 0.05, W)
    for s in (0.0, 0.345, 0.5, 1.0):                         # lesenes with waisted ends
        u = f.x(s)
        a, b = max(0.0, u - 0.28), min(f.L, u + 0.28)
        f.relief(box(a, z, b, T - 0.25), DEPTH, DEPTH + 0.05, W)
        for q in (z + 0.15, z + H, T - 0.75):
            f.relief(shapely.Point(min(max(u, 0.36), f.L - 0.36), q + 0.2).buffer(0.36, quad_segs=2), DEPTH, DEPTH + 0.07, W)
    f.band(z - 0.12, 0.24, 0.1, W)
    f.iron_balcony(us[2], z + 0.35, 2.0, 0.8, slab=(206, 202, 192))
    stone_balcony(f, us[2], z + H + 0.35, 1.7, W, out=0.6, h=0.85)
    f.band(T - 0.25, 0.25, 0.12, W)
    eaves(f, T, 0.75, 0.12, (84, 78, 72), W)


def dipinta(f):
    """The painted house: arches below, brick-red bands and panels, a saint and a leaded window painted at its right end."""
    G, T, d = 229.0, f.z1, f.d
    BRICK, SAND, W = (196, 112, 90), (238, 214, 188), WHITE
    z1 = G + 3.35
    f.wall(f.z0, z1, W, PLASTER, [(segment_arch(f.x(0.2), G, 2.5, 2.75, 0.55), "vetrina"), (segment_arch(f.x(0.52), G, 2.5, 2.75, 0.55), "vetrina_b"),
                                  (rect(f.x(0.85), G, 1.05, 2.4), "porta")])
    f.band(G - 1, 1.75, 0.06, GRANITE)
    f.sign("s_te", f.x(0.36), G + 2.82, 2.9, 0.42)
    f.band(z1, 0.26, 0.09, BRICK)
    axes = [0.14, 0.4, 0.655]
    us = [f.x(s) for s in axes]
    m, top = z1 + (T - z1) * 0.51, T - 0.5
    low = [(rect(u, z1 + 0.95, 1.1, 1.75), "f_media") for u in us]
    up = [(rect(u, m + 0.75, 1.1, 1.8), "f_media") for u in us]
    f.wall(z1, T, SAND, PLASTER, low + up)
    a = f.x(0.785)
    f.relief(box(a, z1 + 0.26, f.L, z1 + 0.75), DEPTH, DEPTH + 0.03, BRICK)
    f.relief(box(a, m - 0.05, f.L, m + 0.62), DEPTH, DEPTH + 0.07, BRICK)
    for i in range(26):                                      # the little columns of the false balustrade
        u = a + 0.25 + (f.L - a - 0.4) * i / 25
        f.relief(box(u - 0.045, m + 0.08, u + 0.045, m + 0.5), DEPTH + 0.07, DEPTH + 0.1, (222, 150, 124))
    for u, (h, _) in zip(us, low):
        f.surround(h, W, 0.12, 0.05, 0.1)
        f.relief(fc.lunette(u, h.bounds[3] + 0.08, 0.68), DEPTH, DEPTH + 0.06, BRICK)
        f.relief(fc.lunette(u, h.bounds[3] + 0.08, 0.45), DEPTH + 0.06, DEPTH + 0.09, SAND)
        f.relief(rect(u, h.bounds[3] + 0.5, 0.2, 0.42), DEPTH + 0.06, DEPTH + 0.14, W)
    for u, (h, _) in zip(us, up):
        f.surround(h, W, 0.12, 0.05, 0.1)
    for s in (0.015, 0.265, 0.53):                           # red piers with a painted candelabra between the windows
        u = f.x(s)
        b0, b1 = max(u - 0.42, a), min(u + 0.42, f.L)
        for q0, q1 in ((z1 + 0.85, m - 0.15), (m + 0.72, top - 0.3)):
            f.relief(box(b0, q0, b1, q1), DEPTH, DEPTH + 0.03, BRICK)
            f.relief(box(b0 + 0.13, q0 + 0.12, b1 - 0.13, q1 - 0.12), DEPTH + 0.03, DEPTH + 0.045, (240, 224, 206))
    f.relief(box(0, z1 + 0.26, a, T), DEPTH, DEPTH + 0.04, W)
    f.relief(box(a - 0.1, z1 + 0.26, a + 0.1, T), DEPTH, DEPTH + 0.06, BRICK)
    painted(f, 0.895, m + 0.55, 1.05, 2.05, "santo", 0.05)
    painted(f, 0.895, z1 + 0.95, 1.05, 2.15, "vetro_dipinto", 0.05)
    frieze(f, m - 0.42, 0.42, "fregio", 0.05, a - 0.1, 2)
    f.balustrade(0.25, a - 0.25, z1 + 0.3, 0.6, DEPTH + 0.06, W)
    brackets(f, T - 0.05, 0.75, W, step=0.95, h=0.3, w=0.18)
    eaves(f, T, 0.95, 0.13, (72, 66, 62))


def verde(f):
    """Yellow, green shutters, painted friezes between the floors, the long iron balcony under the roof."""
    G, T = 228.85, f.z1
    Y, W = (246, 212, 132), WHITE
    z = G + 4.0
    f.wall(f.z0, z, (238, 204, 128), PLASTER, [(rect(f.x(0.2), G + 0.35, 1.95, 2.85), "vetrina_b"), (rect(f.x(0.5), G, 1.35, 3.2), "scura"),
                                               (rect(f.x(0.8), G + 0.35, 1.85, 2.85), "vetrina_b")])
    for i in range(9):                                       # the grooves of the ground floor
        f.relief(box(0, G + 0.3 + i * 0.42, f.L, G + 0.325 + i * 0.42), DEPTH, DEPTH + 0.006, (196, 172, 104))
    f.sign("s_moda", f.x(0.2), G + 0.45, 1.5, 0.3, 0.1)
    f.sign("s_moda", f.x(0.8), G + 0.45, 1.5, 0.3, 0.1)
    axes = [0.24, 0.52, 0.79]
    rows = [Row(1.0, 1.05, 0.64, 0.17, frame=0.12, shut=GREEN, iron=(1,), bw=2.1), Row(1.0, 1.05, 0.66, 0.16, frame=0.12, shut=GREEN, iron=(0, 2), bw=1.35),
            Row(0.8, 0.95, 0.72, 0.1, cell=GREEN, frame=0.1, run=(0.17, 0.87, "iron"), sill=None)]
    floors(f, z, T, axes, rows, Y, W)
    u = (T - z) / 2.8
    for q, h in ((z - 0.02, 0.5), (z + u - 0.1, 0.55), (T - 0.62, 0.45)):
        frieze(f, q, h, "fregio")
    f.sign("s_assic", f.x(0.97), z + 0.7, 0.55, 2.4, DEPTH + 0.1)
    brackets(f, T, 0.7, (150, 122, 86), step=1.05, h=0.2, w=0.16)
    eaves(f, T, 0.9, 0.12, (86, 72, 60))


def codebar(f):
    """The bar on the corner: terracotta and sand, three axes, oval holes under the eaves."""
    G, T = 228.7, f.z1
    B, S, W = (206, 140, 108), (228, 178, 142), (236, 214, 186)
    z = street(f, 3.3, (176, 118, 94), [(0.22, 1.6, 2.5, "porta_b"), (0.55, 2.1, 2.3, "vetrina"), (0.86, 1.0, 1.7, "f_scura")], PLASTER, None, G)
    f.d.box(METAL, 0.1, f.L - 0.1, DEPTH, DEPTH + 0.05, z - 0.62, z - 0.12, (226, 208, 184), 2.0, skip=("-v",))
    f.sign("s_bar", f.x(0.5), z - 0.6, 5.6, 0.46, DEPTH + 0.05)
    f.awning(f.x(0.52), z - 0.68, 5.6, 1.5, (112, 30, 38), drop=0.55, sign="s_nino")
    floors(f, z, T - 0.8, even(3), [Row(1.0, 0.95, 0.62, 0.2, frame=0.13, band=False), Row(1.05, 0.95, 0.64, 0.16, "rect", "f_scura", 0.1, iron=(0, 1, 2), bw=1.3),
                                    Row(1.05, 0.95, 0.66, 0.14, frame=0.13)], S, W)
    H = (T - 0.8 - z) / 3.1
    for i in (1, 2):
        f.relief(shapely.Point(f.x(i / 3), z + 1.5 * H).buffer(0.24, quad_segs=3), DEPTH, DEPTH + 0.04, B)
    for s in (0.0, 1.0):
        u = f.x(s)
        f.relief(box(max(0, u - 0.35), z, min(f.L, u + 0.35), T - 0.8), DEPTH, DEPTH + 0.05, B)
    f.wall(T - 0.8, T, B, PLASTER, [(shapely.Point(f.x(s), T - 0.42).buffer(0.21, quad_segs=3).simplify(0.02), "scura") for s in even(3)])
    frieze(f, z + 0.98 * H, 0.32, "fregio")
    eaves(f, T, 0.85, 0.12, (92, 70, 56), (120, 90, 70))


# ------------------------------------------------------------------ north: the palace of the old post
def _posta(f, arcs, balcony=False):
    G, T, d = 228.75, f.z1, f.d
    Y, W = (250, 216, 164), (226, 224, 216)
    n = arcs
    z1, zs = G + 4.75, G + 2.75
    p = f.L / n
    holes = [(arch(p * (i + 0.5), G + 0.02, p - 0.62, 4.05, 11), "portico") for i in range(n)]
    f.wall(f.z0, z1, (214, 214, 212), STONE, holes)
    for i in range(n + 1):                                   # the granite columns and the ring of each arch
        u = min(max(p * i, 0.3), f.L - 0.3)
        end = i in (0, n)
        if end:
            d.box(STONE, u - 0.3, u + 0.3, DEPTH, DEPTH + 0.1, G - 1, zs, GRANITE, 2.0, skip=("-v",))
        else:
            bk.lathe(d, STONE, u, DEPTH - 0.02, [(0.36, G - 0.6), (0.36, G + 0.25), (0.29, G + 0.32), (0.25, zs - 0.35), (0.27, zs - 0.28), (0.34, zs - 0.18)], GRANITE, 10)
        d.box(STONE, u - 0.42, u + 0.42, 0.05, DEPTH + 0.16, zs - 0.18, zs + 0.02, GRANITE, 2.0, skip=("-v",))
    for h, _ in holes:
        r = h.buffer(0.22, join_style="mitre").intersection(box(-9, zs, 99, 999)).difference(h)
        f.relief(r, DEPTH, DEPTH + 0.05, (200, 200, 198))
    f.cornice(z1, 0.34, 0.22, W)
    z2 = z1 + 0.34
    m = z2 + (T - 0.75 - z2) * 0.535
    us = [p * (i + 0.5) for i in range(n)]
    one = [(rect(u, z2 + 0.95, 1.15, 2.2), "f_griglia") for u in us]
    two = [(arch(u, m + 0.7, 1.15, 2.0), "f_griglia") for u in us]
    f.wall(z2, T, Y, PLASTER, one + two)
    f.band(z2, 0.8, 0.05, W)
    f.band(m, 0.2, 0.1, W)
    for u, (h, _) in zip(us, one):
        f.surround(h, W, 0.2, 0.08, 0.14, hat="tri")
        f.relief(rect(u, z2 + 0.12, 1.2, 0.5).difference(rect(u, z2 + 0.2, 1.04, 0.34)), DEPTH + 0.05, DEPTH + 0.08, W)
        f.relief(Polygon([(u - 0.35, z2 + 0.37), (u, z2 + 0.24), (u + 0.35, z2 + 0.37), (u, z2 + 0.5)]), DEPTH + 0.05, DEPTH + 0.09, (206, 204, 196))
    for h, _ in two:
        f.surround(h, W, 0.2, 0.07, 0.12)
    f.quoins(z2 + 0.8, m, (186, 188, 192), ((0.0, 1), (f.L, -1)), w=0.85, h=0.5)
    for u, s in ((0.0, 1), (f.L, -1)):
        q = sorted((u, u + s * 0.75))
        f.relief(box(q[0], m + 0.2, q[1], T - 0.75), DEPTH, DEPTH + 0.06, W)
    if balcony:
        stone_balcony(f, us[n // 2], z2 + 0.4, 3.0, W, out=1.0)
    f.band(T - 0.75, 0.22, 0.1, W)
    for u in np.arange(0.35, f.L, 1.02):                     # carved brackets under the eaves
        d.box(STONE, u - 0.13, u + 0.13, DEPTH, DEPTH + 0.8, T - 0.34, T - 0.04, W, 2.0, skip=("-v",))
        d.box(STONE, u - 0.13, u + 0.13, DEPTH, DEPTH + 0.42, T - 0.53, T - 0.34, W, 2.0, skip=("-v", "+z"))
    eaves(f, T - 0.04, 1.0, 0.16, (196, 190, 180))


def posta_sud(f):
    _posta(f, 7, balcony=True)


def posta_est(f):
    _posta(f, 5)


def posta_ovest(f):
    _posta(f, 4)


# ------------------------------------------------------------------ east: the ochre house behind the church
def _ocra(f, n, rows):
    G, T = 228.5, f.z1
    Y, W = (240, 184, 78), WHITE
    z = street(f, 4.4, (206, 202, 194), [(s, f.L / n - 0.9, 3.3, "vetrina" if i % 2 else "vetrina_b") for i, s in enumerate(even(n))], STONE, WHITE, G)
    floors(f, z, T - 0.35, even(n, 0.01, 0.99), rows, Y, W)
    f.band(T - 2.9, 0.4, 0.08, W)
    f.quoins(z, T - 0.4, W, ((0.0, 1), (f.L, -1)), w=0.6, h=0.5, out=0.04)
    f.cornice(T - 0.38, 0.38, 0.3, W)


def ocra_ovest(f):
    _ocra(f, 6, [Row(1.0, 1.1, 0.6, 0.15, frame=0.12, shut="g_azzurro", run=(0.4, 0.75, "iron")), Row(1.0, 1.1, 0.6, 0.15, frame=0.12, shut="g_azzurro", iron=(1,)),
                 Row(0.72, 0.9, 0.5, 0.3, cell="f_piccola", frame=0.1, shut="g_azzurro")])


def ocra_sud(f):
    _ocra(f, 4, [Row(1.0, 1.1, 0.66, 0.12, "arch", frame=0.12, shut="g_azzurro"), Row(1.0, 1.1, 0.6, 0.15, frame=0.12, shut="g_azzurro"),
                 Row(0.72, 0.9, 0.5, 0.3, cell="f_piccola", frame=0.1, shut="g_azzurro")])


# ------------------------------------------------------------------ south-east side
def _ovali(f, axes, bal, G, shops):
    """Cream with white stucco: tall windows, ovals over them, small windows under the brackets of the eaves."""
    T, d = f.z1, f.d
    C, W, S = (234, 230, 210), (246, 243, 232), (220, 206, 186)
    z = G + 3.95
    f.wall(f.z0, z, (228, 224, 206), PLASTER, shops(f, G))
    for i in range(8):
        f.relief(box(0, G + 0.35 + i * 0.45, f.L, G + 0.375 + i * 0.45), DEPTH, DEPTH + 0.006, (186, 182, 166))
    f.band(z - 0.1, 0.24, 0.1, S)
    us, H = [f.x(s) for s in axes], T - z
    one = [(rect(u, z + H * (0.045 if i in bal else 0.075), 1.12, H * (0.31 if i in bal else 0.28)), "f_media") for i, u in enumerate(us)]
    oval = [(shapely.affinity.scale(shapely.Point(u, z + H * 0.505).buffer(0.5, quad_segs=4), 0.86, 1.16), "ovale") for u in us]
    two = [(rect(u, z + H * (0.665 if i in bal else 0.70), 1.08, H * (0.215 if i in bal else 0.18)), "f_media") for i, u in enumerate(us)]
    f.wall(z, T, C, PLASTER, one + oval + two)
    for i, u in enumerate(us):
        f.surround(one[i][0], S, 0.14, 0.05, 0 if i in bal else 0.1)
        f.relief(shapely.affinity.scale(oval[i][0], 1.3, 1.24).difference(oval[i][0]), DEPTH, DEPTH + 0.07, W)
        for s in (-1, 1):                                    # the scrolls that hold the oval
            q = z + H * 0.505
            f.relief(Polygon([(u + s * 0.62, q + 0.55), (u + s * 0.98, q + 0.42), (u + s * 0.82, q + 0.05), (u + s * 1.0, q - 0.4),
                              (u + s * 0.6, q - 0.58), (u + s * 0.66, q - 0.1)][::s]), DEPTH, DEPTH + 0.045, W)
        f.relief(Polygon([(u - 0.5, q + 0.78), (u + 0.5, q + 0.78), (u + 0.24, q + 1.0), (u - 0.24, q + 1.0)]), DEPTH, DEPTH + 0.08, W)
        f.surround(two[i][0], W, 0.12, 0.05, 0 if i in bal else 0.1)
        if i in bal:
            f.iron_balcony(u, z + H * 0.045, 1.75, 0.75, slab=S)
            f.iron_balcony(u, z + H * 0.665, 1.55, 0.65, slab=S)
        else:
            for k in range(6):
                f.relief(rect(u - 0.42 + k * 0.168, z + H * 0.645, 0.09, 0.42), DEPTH, DEPTH + 0.04, W)
    e = sorted([0.0, f.L] + [(a + b) / 2 for a, b in zip(sorted(us)[:-1], sorted(us)[1:])])
    for u in e:                                              # stucco panels between the axes
        a, b = max(0.05, u - 0.22), min(f.L - 0.05, u + 0.22)
        for q0, q1 in ((z + 0.4, z + H * 0.36), (z + H * 0.68, z + H * 0.9)):
            f.relief(box(a, q0, b, q1).difference(box(a, q0, b, q1).buffer(-0.07, join_style="mitre")), DEPTH, DEPTH + 0.035, W)
    f.band(T - 0.42, 0.16, 0.08, W)
    for u in np.arange(0.4, f.L, 0.78):
        d.box(STONE, u - 0.09, u + 0.09, DEPTH, DEPTH + 0.68, T - 0.26, T, W, 2.0, skip=("-v",))
        d.box(STONE, u - 0.09, u + 0.09, DEPTH, DEPTH + 0.36, T - 0.42, T - 0.26, W, 2.0, skip=("-v", "+z"))
    eaves(f, T, 0.85, 0.13, (92, 86, 80))


def ovali(f):
    shops = lambda f, G: [(rect(f.x(s), G + (0.0 if c != "vetrina" else 0.55), w, h), c) for s, w, h, c in
                          ((0.07, 1.2, 2.5, "porta"), (0.25, 1.35, 2.2, "vetrina"), (0.42, 1.35, 2.2, "vetrina"), (0.58, 1.35, 2.2, "vetrina"),
                           (0.755, 2.1, 3.0, "vetrina_b"), (0.93, 1.2, 2.9, "vetrina_b"))]
    _ovali(f, [0.075, 0.25, 0.42, 0.585, 0.755, 0.93], (1, 4), 229.48, shops)


def ovali_fianco(f):
    shops = lambda f, G: [(rect(f.x(0.5), G + 1.6, 1.2, 1.5), "f_media")]
    _ovali(f, [0.2, 0.5, 0.8], (), 229.9, shops)


def rete(f):
    """Pink with a painted net and ochre friezes, green shutters over flower boxes, four axes."""
    G, T = 229.37, f.z1
    S, W = (222, 196, 158), (232, 214, 186)
    z = G + 3.6
    f.wall(f.z0, z, (190, 170, 138), PLASTER, [(rect(f.x(0.13), G, 1.3, 2.6), "scura"), (rect(f.x(0.4), G + 0.5, 1.25, 1.95), "vetrina_b"),
                                               (rect(f.x(0.62), G + 0.5, 1.25, 1.95), "vetrina_b"), (rect(f.x(0.87), G, 1.5, 2.55), "vetrina_b")])
    f.relief(fc.around(rect(f.x(0.87), G, 1.5, 2.55), 0.22), DEPTH, DEPTH + 0.1, GREY)
    f.d.box(STONE, f.x(0.87) - 1.1, f.x(0.87) + 1.1, DEPTH, DEPTH + 0.26, G + 2.8, G + 2.95, GREY, 2.0, skip=("-v",))
    axes = even(4, 0.02, 0.98)
    us, H = [f.x(s) for s in axes], (T - z) / 2.75
    top = z + 2 * H
    low = [(rect(u, z + i * H + 0.85, 1.1, 1.75), "f_media") for i in (0, 1) for u in us]
    f.wall(z, top, (255, 255, 255), RETE, low)
    f.wall(top, T, S, PLASTER, [(rect(u, top + 0.55, 0.95, 1.4), "f_media") for u in us])
    for h, _ in low:
        f.surround(h, W, 0.1, 0.03, 0.1)
        f.shutters(h, GREEN, 0.56)
        a, b, c, _ = h.bounds
        f.flowers((a + c) / 2, b - 0.05, 1.15, DEPTH + 0.2, 0.36)
    for u in us:
        f.surround(rect(u, top + 0.55, 0.95, 1.4), W, 0.12, 0.05, 0.1)
        fr = f
        fr.sheet((u - 0.5, DEPTH + 0.05), (u + 0.5, DEPTH + 0.05), top + 0.55, top + 1.1, f.A.cells["ferro"])
        for s in (-1, 1):
            painted(f, 1 - (u + s * 0.95) / f.L, top + 0.45, 0.5, 1.55, "candelabro")
    frieze(f, z, 0.55, "fregio_o")
    frieze(f, top - 0.2, 0.45, "fregio_o")
    frieze(f, T - 0.55, 0.45, "fregio_o")
    eaves(f, T, 0.8, 0.12, (96, 82, 66), (150, 124, 92))


def vetro(f):
    """The glass front of the seventies: aluminium grid over a bank's window."""
    G, T, A = 229.28, f.z1, (152, 156, 160)
    z = G + 4.1
    f.wall(f.z0, T, A, STONE, [(rect(f.L / 2, G + 0.15, f.L - 1.2, 3.0), None), (box(0.12, z, f.L - 0.12, T - 0.25), None)])
    n, d = 5, f.d
    for i in range(3):
        d.picture("mp_kit_atlas", 0.6 + (f.L - 1.2) * (i + 0.5) / 3, 0.0, G + 0.15, (f.L - 1.2) / 3, 3.0, "+v", f.A, "banca", off=fc.GLASS)
    f.sign("s_banca", f.L / 2, G + 3.35, 3.4, 0.42)
    w, H = (f.L - 0.24) / n, (T - 0.25 - z) / 3
    for j in range(3):
        for i in range(n):
            d.picture("mp_kit_atlas", 0.12 + (i + 0.5) * w, 0.0, z + j * H, w, H, "+v", f.A, "specchio_b" if (i + j) % 3 else "specchio", off=fc.GLASS + 0.08)
        d.box(METAL, 0.12, f.L - 0.12, 0.1, DEPTH + 0.03, z + j * H - 0.12, z + j * H + 0.12, (74, 78, 84), 2.0, skip=("-v",))
    for i in range(n + 1):
        u = 0.12 + i * w
        d.box(METAL, u - 0.045, u + 0.045, 0.1, DEPTH + 0.05, z, T - 0.25, A, 2.0, skip=("-v", "-z", "+z"))


def monne(f):
    """The draper's of 1900: grey stone below and round the windows, yellow between, heavy cornices."""
    G, T = 229.2, f.z1
    S, Y = (196, 194, 186), (238, 202, 112)
    axes = [0.18, 0.5, 0.82]
    z = street(f, 4.5, S, [(s, 2.3, 3.5, "vetrina_b") for s in axes], RUST, S, G)
    f.d.box(METAL, 0.4, f.L - 0.4, DEPTH, DEPTH + 0.08, G + 3.55, G + 4.1, (40, 42, 44), 2.0, skip=("-v",))
    f.sign("s_monne", f.x(0.5), G + 3.62, 2.6, 0.42, DEPTH + 0.08)
    us = floors(f, z, T - 0.9, axes, [Row(1.1, 1.3, 0.62, 0.14, frame=0.24, hat="tri", stone=(1,), bw=2.6), Row(1.0, 1.3, 0.62, 0.14, frame=0.24, hat="flat", iron=(0, 2), bw=2.0),
                                      Row(0.9, 1.3, 0.6, 0.16, frame=0.24, hat="flat")], Y, S)
    for u in (0.35, (us[0] + us[1]) / 2, (us[1] + us[2]) / 2, f.L - 0.35):
        f.pilaster(u, z, T - 0.9, 0.6, S, 0.12, S)
    f.wall(T - 0.9, T, S, STONE)
    f.cornice(T - 0.55, 0.5, 0.75, S, dentil=0.7)


W_ = [(11492.0, 22474.9), (11491.4, 22464.3)]
WEST = [
    fc.building("CasaArco", (11485.4, 22440.1), (11480.8, 22426.1), 227.0, 239.5, casa_arco, balconies=True),
    fc.building("Gioielliere", (11487.75, 22447.6), (11485.4, 22440.1), 227.0, 243.4, gioielliere, balconies=True),
    fc.building("Stucco", (11491.5, 22463.9), (11488.1, 22448.6), 227.0, 242.2, stucco, balconies=True),
    fc.building("Dipinta", *W_, 227.0, 240.6, dipinta, balconies=True),
    fc.building("Verde", (11490.9, 22485.9), (11490.8, 22475.2), 227.0, 243.3, verde, balconies=True),
    fc.building("CodeBar", (11489.3, 22497.5), (11489.2, 22489.9), 227.0, 243.0, codebar, balconies=True)]
NORTH = wrap("Posta", [(11526.1, 22503.5), (11519.8, 22483.7), (11495.1, 22489.9), (11495.3, 22504.5)], 227.0, 244.5, [posta_est, posta_sud, posta_ovest])
EAST = wrap("Ocra", [(11547.9, 22474.5), (11537.6, 22484.0), (11548.2, 22494.5)], 226.5, 244.0, [ocra_sud, ocra_ovest])
_s = lambda t: tuple(np.array([11482.4, 22419.2]) + t * (np.array([11494.7, 22431.5]) - np.array([11482.4, 22419.2])))
SOUTH = [*wrap("Ovali", [(11502.95, 22438.65), (11515.1, 22449.65), (11523.3, 22444.4)], 227.0, 243.9, [ovali, ovali_fianco]),
         fc.building("Rete", (11494.75, 22431.5), (11502.95, 22438.65), 227.0, 243.8, rete, balconies=True),
         fc.building("Vetro", _s(0.63), _s(1.0), 227.0, 244.2, vetro, balconies=True),
         fc.building("Monne", _s(0.0), _s(0.625), 227.0, 246.6, monne, balconies=True)]


# ------------------------------------------------------------------ the square
SQUARE = Polygon([(11400, 22350), (11400, 22425), (11470, 22440), (11470, 22505), (11530, 22505), (11548, 22495), (11530, 22470), (11530, 22445), (11500, 22400), (11470, 22350)])


class Porfido(Extra):
    """The setts of red porphyry laid in fans: the paved triangles of the level's own road surface, in the drawn material."""
    F = Frame((11505.0, 22460.0), (11506.0, 22460.0))
    TAKES = ("mp_road_sett", "mp_road_asphalt", "mp_hard_sett", "mp_hard_asphalt")
    parts = ()
    TILE = 3.2

    def build(self, A, g):
        for tri in self.parts:
            P, N, T, C = self.m.parts.setdefault(PORFIDO, ([], [], [], []))
            n = bng.flat_normals_soup(tri.reshape(-1, 3)).reshape(-1, 3, 3)
            P.extend(tri)
            N.extend(np.where(n[..., 2:] < 0, -n, n))
            T.extend(tri[:, :, :2] / self.TILE)
            C.extend(np.ones((len(tri), 3, 4)))


def chair(d, u, v, z, a, col):
    """A café chair looking along the angle a: seat, back, four legs."""
    c, s = math.cos(a), math.sin(a)
    p = lambda x, y, q: (u + x * c - y * s, v + x * s + y * c, z + q)
    d.face("mp_kit_tenda", p(-0.22, -0.22, 0.45), p(0.22, -0.22, 0.45), p(0.22, 0.22, 0.45), p(-0.22, 0.22, 0.45), (0, 0, 1), col)
    d.face("mp_kit_tenda", p(-0.22, -0.22, 0.45), p(-0.22, 0.22, 0.45), p(-0.28, 0.2, 0.86), p(-0.28, -0.2, 0.86), (c, s, 0), col)
    W = d.F.W
    for x in (-0.2, 0.2):
        for y in (-0.2, 0.2):
            d.tube(METAL, [W(*p(x, y, 0.0)), W(*p(x, y, 0.45))], 0.013, (70, 62, 54), k=3)


def cafe(name, a, b, rows, cols, seat, top, parasols, g0=None):
    """Tables with two or four chairs in rows along a->b, under big square sunshades (u, v, side)."""
    class Cafe(Extra):
        F = Frame(a, b)

        def build(self, A, g):
            d, W, rng = self.d, self.F.W, np.random.default_rng(5)
            L = float(np.hypot(b[0] - a[0], b[1] - a[1]))
            gz = lambda u, v: g(*W(u, v, 0)[:2]) + 0.03
            for r in range(rows):
                for i in range(cols):
                    u, v = L * (i + 0.5) / cols + rng.uniform(-0.2, 0.2), 1.0 + r * 1.95 + rng.uniform(-0.15, 0.15)
                    z = gz(u, v)
                    bk.lathe(d, METAL, u, v, [(0.36, z + 0.72), (0.36, z + 0.75), (0.0, z + 0.752)], top[(i + r) % len(top)], 10)
                    d.tube(METAL, [W(u, v, z), W(u, v, z + 0.72)], 0.03, (90, 90, 92), k=5)
                    bk.lathe(d, METAL, u, v, [(0.24, z), (0.05, z + 0.05)], (90, 90, 92), 6)
                    for t in ((0.0, math.pi) if (i + r) % 3 else (0.0, math.pi / 2, math.pi, -math.pi / 2)):
                        t += rng.uniform(-0.3, 0.3)
                        cu, cv = u - 0.62 * math.cos(t), v - 0.62 * math.sin(t)
                        chair(d, cu, cv, gz(cu, cv), t, seat)
            for u, v, s, col in parasols:
                z, h = gz(u, v), s / 2
                self.m.tube(METAL, [W(u, v, z - 0.1), W(u, v, z + 3.5)], 0.055, (112, 86, 62), k=6)
                d.box(STONE, u - 0.45, u + 0.45, v - 0.45, v + 0.45, z, z + 0.12, GREY, 2.0)
                C = [(u - h, v - h), (u + h, v - h), (u + h, v + h), (u - h, v + h)]
                zt, ze = z + 3.55, z + 2.55
                for (p, q) in zip(C, C[1:] + C[:1]):
                    m = np.subtract(((p[0] + q[0]) / 2, (p[1] + q[1]) / 2), (u, v))
                    P = [W(*p, ze), W(*q, ze), W(u, v, zt)]
                    d.tri("mp_kit_tenda", P, (*(m[0] * self.F.T + m[1] * self.F.N), h * h), [(0, 0), (1, 0), (0.5, 1)], col)
                    d.face("mp_kit_tenda", (*p, ze - 0.26), (*q, ze - 0.26), (*q, ze), (*p, ze), (*m, 0), col)
    Cafe.__name__ = name
    return Cafe


TAUPE, CREAM = (150, 136, 122), (232, 226, 212)
CAFES = [cafe("TavoliOvest", (11495.6, 22480.5), (11493.6, 22457.5), 3, 11, (150, 108, 66), [(196, 60, 60), (236, 236, 232)],
              [(3.2, 3.0, 5.6, TAUPE), (9.2, 3.0, 5.6, TAUPE), (15.2, 3.0, 5.6, TAUPE)]),
         cafe("TavoliNord", (11514.5, 22483.4), (11499.0, 22487.3), 2, 7, (52, 62, 92), [(236, 236, 234)], [(3.0, 2.0, 3.6, CREAM), (12.5, 2.0, 3.6, CREAM)])]


class Panchine(Extra):
    """The wooden benches before the houses of the south-east side, and the bin."""
    F = Frame((11493.4, 22433.4), (11512.6, 22450.2))

    def build(self, A, g):
        m, W = self.m, self.F.W
        for u in (3.5, 8.2, 14.0, 19.0):
            z = g(*W(u, 0.6, 0)[:2]) + 0.05
            for x in (-0.95, 0.95):
                m.box(METAL, u + x - 0.03, u + x + 0.03, 0.35, 0.8, z - 0.1, z + 0.43, IRON)
                m.box(METAL, u + x - 0.03, u + x + 0.03, 0.3, 0.36, z + 0.4, z + 0.85, IRON)
            for i in range(4):
                m.box(STONE, u - 1.15, u + 1.15, 0.38 + i * 0.115, 0.48 + i * 0.115, z + 0.43, z + 0.47, (104, 70, 44), 2.0)
            for i in range(3):
                m.box(STONE, u - 1.15, u + 1.15, 0.3, 0.33, z + 0.53 + i * 0.12, z + 0.63 + i * 0.12, (104, 70, 44), 2.0)


FACADES = [*WEST, *NORTH, *EAST, *SOUTH]
BUILDINGS = [*FACADES, Porfido, *CAFES, Panchine]


# ------------------------------------------------------------------ pictures
def scroll_band(w, h, bg, ink, leaf):
    """A painted acanthus scroll, one period."""
    im = Image.new("RGBA", (w, h), bg + (255,))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, w, 4], fill=ink)
    d.rectangle([0, h - 5, w, h], fill=ink)
    r = h * 0.3
    for k in range(3):
        cx, up = w * (k + 0.5) / 3, 1 if k % 2 else -1
        for q, c in ((1.0, ink), (0.62, leaf), (0.3, ink)):
            d.arc([cx - r * q, h / 2 - r * q, cx + r * q, h / 2 + r * q], 0 if up > 0 else 180, 270 if up > 0 else 450, fill=c, width=max(4, h // 16))
        for i in range(5):
            a = math.pi * 2 * i / 5 + k
            x, y = cx + r * 1.15 * math.cos(a), h / 2 + r * 1.05 * math.sin(a)
            d.ellipse([x - h * 0.07, y - h * 0.05, x + h * 0.07, y + h * 0.05], fill=leaf)
        d.ellipse([cx - 6, h / 2 - 6, cx + 6, h / 2 + 6], fill=ink)
    return im


def saint(w=130, h=250):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.pieslice([4, 4, w - 5, w - 5], 180, 360, fill=(150, 172, 196, 255))
    d.rectangle([4, w // 2, w - 5, h - 5], fill=(150, 172, 196, 255))
    d.rectangle([4, h - 60, w - 5, h - 5], fill=(120, 132, 88, 255))
    c = w / 2
    d.polygon([(c - 20, 92), (c + 22, 92), (c + 34, h - 42), (c - 30, h - 42)], fill=(206, 124, 58, 255))
    d.polygon([(c - 20, 92), (c - 40, 130), (c - 26, 196), (c - 6, 160)], fill=(176, 60, 46, 255))
    d.line([(c + 18, 100), (c + 38, 128), (c + 20, 150)], fill=(226, 190, 160, 255), width=9)
    for k in range(4):
        d.line([(c - 12 + 11 * k, 120), (c - 18 + 15 * k, h - 46)], fill=(160, 88, 40, 255), width=3)
    d.ellipse([c - 14, 56, c + 14, 92], fill=(230, 196, 168, 255))
    d.arc([c - 24, 44, c + 24, 92], 170, 370, fill=(236, 204, 96, 255), width=4)
    d.pieslice([c - 16, 50, c + 16, 84], 180, 360, fill=(110, 70, 40, 255))
    d.arc([2, 2, w - 3, w - 3], 180, 360, fill=(222, 204, 176, 255), width=8)
    d.rectangle([2, w // 2, 9, h - 3], fill=(222, 204, 176, 255))
    d.rectangle([w - 10, w // 2, w - 3, h - 3], fill=(222, 204, 176, 255))
    d.rectangle([2, h - 10, w - 3, h - 3], fill=(222, 204, 176, 255))
    return im


def leaded(w=130, h=260):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.pieslice([0, 0, w - 1, w - 1], 180, 360, fill=(168, 104, 78, 255))
    d.rectangle([0, w // 2, w - 1, h - 1], fill=(168, 104, 78, 255))
    d.pieslice([14, 14, w - 15, w - 15], 180, 360, fill=(104, 112, 156, 255))
    d.rectangle([14, w // 2, w - 15, h - 14], fill=(104, 112, 156, 255))
    for y in range(40, h - 20, 26):
        for x in range(20, w - 34, 24):
            d.ellipse([x + 1, y, x + 22, y + 23], fill=(150, 162, 196, 255), outline=(66, 62, 74, 255), width=2)
    d.rectangle([w // 2 - 4, 14, w // 2 + 4, h - 14], fill=(168, 104, 78, 255))
    d.rectangle([14, h // 2, w - 15, h // 2 + 8], fill=(168, 104, 78, 255))
    return im


def candelabra(w=60, h=180):
    im = Image.new("RGBA", (w, h), (236, 216, 182, 255))
    d = ImageDraw.Draw(im)
    ink = (176, 120, 86, 255)
    d.rectangle([3, 3, w - 4, h - 4], outline=(206, 170, 124, 255), width=3)
    d.line([(w / 2, 14), (w / 2, h - 14)], fill=ink, width=4)
    for i, y in enumerate(range(24, h - 20, 24)):
        r = 14 if i % 2 else 9
        d.arc([w / 2 - 2 * r, y - r, w / 2, y + r], 270, 450, fill=ink, width=4)
        d.arc([w / 2, y - r, w / 2 + 2 * r, y + r], 90, 270, fill=ink, width=4)
        d.ellipse([w / 2 - 5, y - 5, w / 2 + 5, y + 5], fill=(190, 86, 70, 255))
    return im


def net(rng, n=512):
    """2 m of the painted net: a broken meander on pink plaster with small flowers in its meshes."""
    im = Image.new("RGB", (n, n), (238, 198, 182))
    d = ImageDraw.Draw(im)
    ink, q = (186, 124, 116), n // 4
    for j in range(4):
        for i in range(4):
            x, y = i * q, j * q
            s = q // 2 if j % 2 else 0
            for ox in (-n, 0):
                X = x + s + ox
                d.line([(X, y + 16), (X + q * 0.62, y + 16), (X + q * 0.62, y + 44), (X + q, y + 44)], fill=ink, width=7)
                d.line([(X + q * 0.2, y + 16), (X + q * 0.2, y + 80), (X + q * 0.5, y + 80), (X + q * 0.5, y + 128)], fill=ink, width=5)
                d.ellipse([X + q * 0.78 - 7, y + 88 - 7, X + q * 0.78 + 7, y + 88 + 7], fill=(204, 140, 122))
    a = np.asarray(im, np.float32) + rng.normal(0, 3.5, (n, n, 1))
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def setts(rng, n=1024):
    """Porfido.TILE m of porphyry setts, 10 cm, in fans: each fan's arcs are circles round its foot, the rows half a fan apart."""
    fw = n // 2                                              # two fans across, their rows fw / 2 high
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    best = np.full((n, n), 1e9, np.float32)
    rad, ang = np.zeros((n, n), np.float32), np.zeros((n, n), np.float32)
    fan = np.zeros((n, n), np.int32)
    R = fw / math.sqrt(2)                                    # a fan is what of the disc round its foot no later row covers
    for row in range(-1, 6):
        cy = row * fw / 2
        for k in range(-1, 4):
            cx = k * fw + (row % 2) * fw / 2
            dx, dy = xx - cx, yy - cy
            r = np.hypot(dx, dy)
            inside = (r < R) & (dy > -1) | (r < 2)
            take = inside & (cy < best)                      # the row that starts higher covers the ones below it
            rad[take], ang[take], best[take] = r[take], np.arctan2(dx, dy + 1e-3)[take], cy
            fan[take] = (row % 4) * 7 + (k % 2)
    step = n / 32.0                                          # 10 cm
    ring = np.floor(rad / step)
    fr = rad / step - ring
    count = np.maximum(3, np.round((ring + 0.5) * math.pi / 1.05))
    a = (ang / math.pi + 0.5) * count + (ring % 2) * 0.5
    fa = a - np.floor(a)
    wide = (ring + 0.5) * step * math.pi / count
    edge = np.minimum(np.minimum(fr, 1 - fr) * step, np.minimum(fa, 1 - fa) * wide)
    key = (ring.astype(np.int64) * 131 + np.floor(a).astype(np.int64) * 17 + fan * 977) % 4096
    shade = rng.normal(0, 1, 4096).astype(np.float32)[key]
    hue = rng.normal(0, 1, 4096).astype(np.float32)[(key * 7 + 3) % 4096]
    col = np.stack([166 + 11 * shade + 4 * hue, 124 + 10 * shade - 1 * hue, 110 + 9 * shade - 3 * hue], -1)
    col += rng.normal(0, 5, (n, n, 1))
    j = np.clip((edge - 1.4) / 2.2, 0, 1)[..., None]
    col = col * j + np.array([96, 82, 74], np.float32) * (1 - j)
    return Image.fromarray(np.clip(col, 0, 255).astype(np.uint8))


def arcade(w, h, rng):
    """What one sees through an arch of the arcade: the yellow back wall in the shade, a shop window, a paved floor."""
    im = Image.new("RGBA", (w, h), (176, 146, 92, 255))
    d = ImageDraw.Draw(im)
    for y in range(h):
        t = y / h
        d.line([(0, y), (w, y)], fill=(int(120 + 72 * t), int(98 + 62 * t), int(62 + 40 * t), 255))
    s = boutique(int(w * 0.62), int(h * 0.55), rng, (54, 56, 58))
    im.paste(s, (int(w * 0.2), int(h * 0.33)))
    d.rectangle([0, int(h * 0.9), w, h], fill=(120, 116, 110, 255))
    d.rectangle([0, 0, int(w * 0.09), h], fill=(96, 80, 56, 255))
    return im


def mirror(w, h, rng, tone):
    im = kit.glass(w, h, rng, base=tone, sky=110).convert("RGBA")
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, w - 1, h - 1], outline=(120, 124, 130, 255), width=5)
    d.line([(0, int(h * 0.72)), (w, int(h * 0.72))], fill=(120, 124, 130, 255), width=5)
    return im


def cells(A, rng):
    A.put("f_media", fc.window(120, 220, rng, frame=(226, 224, 216)))
    A.put("f_scura", fc.window(110, 240, rng, frame=(88, 62, 48), bars=2, sky=60))
    A.put("f_griglia", fc.window(120, 230, rng, frame=(202, 210, 208), bars=4))
    A.put("f_piccola", fc.window(100, 110, rng, frame=(226, 224, 216), bars=2, curtain=False))
    A.put("vetrina", boutique(260, 290, rng, (96, 90, 82)))
    A.put("vetrina_b", boutique(260, 290, rng, (32, 32, 34)))
    A.put("portico", arcade(300, 400, rng))
    A.put("porta", fc.panel_door(130, 260, (74, 50, 36)))
    A.put("porta_b", fc.panel_door(160, 250, (112, 120, 128)))
    A.put("portone", fc.panel_door(180, 310, (70, 44, 30)))
    A.put("scura", Image.new("RGBA", (120, 200), (38, 34, 32, 255)))
    A.put("ovale", fc.window(100, 130, rng, frame=(120, 104, 86), bars=2, curtain=False, sky=60))
    A.put("banca", kit.curtain_cell(200, 300, rng, frame=(150, 154, 158), mull=1, base=(86, 128, 126), sky=60, inside=kit.office_inside))
    A.put("specchio", mirror(130, 290, rng, (96, 118, 142)))
    A.put("specchio_b", mirror(130, 290, rng, (74, 92, 112)))
    A.put(GREEN, fc.louvre(64, 200, (74, 108, 58)))
    A.put("g_bianco", fc.louvre(64, 200, (214, 212, 208)))
    A.put("g_azzurro", fc.louvre(64, 200, (128, 142, 154)))
    A.put("ferro", fc.ironwork())
    A.put("santo", saint())
    A.put("vetro_dipinto", leaded())
    A.put("candelabro", candelabra())
    A.put("fregio", scroll_band(380, 110, (232, 220, 196), (168, 120, 104), (120, 140, 118)))
    A.put("fregio_o", scroll_band(380, 110, (222, 196, 154), (170, 122, 84), (196, 152, 104)))


def signs(A, rng):
    text(A, "s_tetti", "TETTAMENTI", 420, 66, (222, 196, 120), 50, font=kit.SERIF, sp=4)
    text(A, "s_viaggi", "KUANTI", 260, 60, (240, 214, 60), 50)
    text(A, "s_chiosco", "kakao kiosk", 300, 60, (236, 90, 40), 48)
    text(A, "s_te", "Tea Room Peperelli", 420, 60, (120, 52, 44), 46, font=kit.SERIF)
    text(A, "s_moda", "DIVARIESE", 220, 44, (236, 232, 224), 36, font=kit.SERIF)
    text(A, "s_bar", "BAR   CODABORGO   CAFFÉ", 720, 60, (120, 66, 50), 44, font=kit.SERIF, sp=2)
    text(A, "s_nino", "DA NINETTO", 300, 46, (240, 232, 216), 34, sp=4)
    text(A, "s_banca", "BANCARELLA PRIVATA", 460, 56, (70, 74, 80), 40)
    text(A, "s_monne", "MONNE", 260, 60, (232, 196, 96), 50, font=kit.SERIF, sp=6)
    im = kit.letters("valdese", 300, 66, (250, 250, 248, 255), (40, 140, 96, 255), kit.INTER_B, 46)
    A.put("s_assic", im.rotate(90, expand=True))


def textures():
    rng = np.random.default_rng(1604)
    return {**bk.files(rng), "rete": net(rng), "porfido": setts(rng)}, atlas(rng, cells, signs)


def materials(group, rel):
    t = lambda k: f"/levels/{LEVEL_NAME}/{rel}/t_{group}_{k}.png"
    return bk.materials(group, rel) + [
        bng.material(f"mp_{group}_rete", color_map=t("rete"), roughness=0.9, vert_color=True, ground_type="ASPHALT"),
        bng.material(f"mp_{group}_porfido", color_map=t("porfido"), roughness=0.75, vert_color=True, ground_type="COBBLESTONE")]


def piazza_step(root, report=None):
    if not bk.has(root, "bellinzona_piazza"):
        Porfido.parts = bk.take_ground(root, SQUARE, Porfido.TAKES)
    return bk.step("bellinzona_piazza", BUILDINGS, textures, root, report, mats=materials)

