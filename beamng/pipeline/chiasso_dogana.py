"""The road crossing Chiasso-Strada by hand from free photos (2026-12-26): the steel canopy over the lanes with its booth, the Swiss
customs house with its granite portico, the houses before it on the Swiss side, the Italian customs with their round towers and
oval canopy, the old slab paving between the two and the first stretch of Ponte Chiasso, where the level had only a lawn.

Photos (draft release foto-chiasso, never in git; docs/chiasso_foto.md): Wikimedia Commons 7341070, 56334505, 121319592, Mapillary
2015-2026. Everything is drawn here, no photo is a texture. Company names are parodies.
"""
import json
import math
import os
import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon, box
from PIL import Image, ImageDraw
import bellinzona_kit as bk
import case_kit as kit
import chiasso_kit as ck
import facciate as fc
from case_kit import PLASTER, tint
from chiasso_kit import ASPHALT, BLACK, CONC, LASTRE, P
from facciate import DEPTH, RUST, STONE, rect
from lugano_riva import METAL, Row, atlas, boutique, eaves, even, floors, street, text, wrap

GROUP = "chiasso_dogana"
T = np.array([0.8853, -0.4650])          # along the main street, towards Italy
N = np.array([-T[1], T[0]])              # across it, to the north-east
HERE = os.path.dirname(os.path.abspath(__file__))


# ------------------------------------------------------------------ the canopy over the Swiss lanes
SQ1 = Polygon([(13147.0, -17441.5), (13168.5, -17453.0), (13157.0, -17474.0), (13136.5, -17462.5)])
SQ2 = Polygon([(13150.5, -17454.5), (13173.0, -17465.0), (13162.0, -17488.0), (13139.5, -17477.5)])
ROOFS = shapely.unary_union([SQ1, SQ2])
BOOTH = Polygon([(13159.4, -17452.9), (13161.0, -17450.6), (13170.2, -17455.9), (13172.0, -17462.4), (13166.6, -17471.6), (13163.9, -17470.0)])
TOP, EDGE = 238.9, 0.55                  # m: the roof's top, its rim
COLUMNS = [(13149.9, -17448.9), (13143.9, -17460.0), (13154.4, -17464.4), (13150.6, -17473.6), (13159.0, -17480.0), (13165.4, -17474.6)]
STEEL = (58, 54, 50)


def depth(q):
    """How far the frame hangs under the roof at the plan points q (k,2): thin at the rim, 1.7 m inside."""
    return 0.3 + np.minimum(1.4, 0.3 * shapely.distance(ROOFS.boundary, shapely.points(q)))


def tettoia(m, d, A, g):
    F = m.F
    roof = shapely.transform(ROOFS, lambda c: c - np.array(ck.ORIGIN))
    ring = np.array(shapely.geometry.polygon.orient(roof).exterior.coords)[:-1]
    m.poly_flat(METAL, ring, TOP, True, (150, 148, 142), 2.0)
    d.poly_flat(METAL, ring, TOP - EDGE, False, (84, 80, 74), 2.0)
    m.ring(METAL, ring, TOP - EDGE, TOP, (196, 192, 178), 2.0)
    for a, b in zip(ring, np.roll(ring, -1, 0)):              # the corrugated sheet of the rim
        ln = float(np.hypot(*(b - a)))
        t = (b - a) / ln
        o = np.array([t[1], -t[0]]) * 0.03
        for s in np.arange(0.2, ln, 0.8):
            p, q = a + t * s + o, a + t * (s + 0.4) + o
            d.quad(METAL, [F.W(*p, TOP - EDGE), F.W(*q, TOP - EDGE), F.W(*q, TOP - 0.06), F.W(*p, TOP - 0.06)], (*(o / 0.03), 0), [(0, 0)] * 4, (176, 172, 160))
    # the space frame: a net of bars under the roof, a deeper one below it, slanting bars between them
    c0, st = np.array(ROOFS.centroid.coords[0]), 2.45
    inner, nodes = ROOFS.buffer(-0.7), {}
    for i in range(-12, 13):
        for j in range(-12, 13):
            q = c0 + T * i * st + N * j * st
            if inner.contains(Point(q)):
                nodes[i, j] = q
    zb = {k: TOP - EDGE - float(depth(q[None])[0]) for k, q in nodes.items()}
    W3 = lambda q, z: F.W(q[0] - ck.ORIGIN[0], q[1] - ck.ORIGIN[1], z)
    bar = lambda a, b, r: d.tube(METAL, [a, b], r, STEEL, k=3)
    for (i, j), q in nodes.items():
        for e in ((i + 1, j), (i, j + 1)):
            if e in nodes:
                bar(W3(q, zb[i, j]), W3(nodes[e], zb[e]), 0.045)
        for a, b in ((0.5, 0.5), (-0.5, 0.5), (-0.5, -0.5), (0.5, -0.5)):
            t = q + T * a * st + N * b * st
            if ROOFS.contains(Point(t)):
                bar(W3(q, zb[i, j]), W3(t, TOP - EDGE - 0.02), 0.032)
    for x, y in COLUMNS:                                     # steel trees: four pipes, then branches to the nodes
        u, v = P(x, y)
        z = g(u, v)
        isle = LineString([np.array([u, v]) - T * 0.8, np.array([u, v]) + T * 0.8]).buffer(0.55, quad_segs=4)
        ck.slab(m, isle, z - 0.2, z + 0.16, CONC, STONE)
        for a in range(4):
            t = math.pi * (a + 0.5) / 2
            p = (u + 0.2 * math.cos(t), v + 0.2 * math.sin(t))
            m.tube(METAL, [F.W(*p, z), F.W(*p, 234.6)], 0.075, STEEL, k=6)
        ck.banded(m, u, v, z + 0.16, 0.34, 1.35)
        m.tube(METAL, [F.W(u, v, 234.45), F.W(u, v, 234.7)], 0.34, STEEL, k=8)
        near = sorted(nodes, key=lambda k: np.hypot(*(nodes[k] - (x, y))))[:12]
        for k in near:
            q = nodes[k] - (x, y)
            mid = F.W(u + q[0] * 0.42, v + q[1] * 0.42, 236.0)
            d.tube(METAL, [F.W(u + 0.2 * np.sign(q[0]), v + 0.2 * np.sign(q[1]), 234.6), mid, W3(nodes[k], zb[k])], 0.05, STEEL, k=4)
    # the glazed pyramid with its lantern
    a, z1 = 5.2, 241.5
    c = np.array(P(13155.0, -17463.2))
    C = [c + T * a * s + N * a * r for s, r in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    m.ring(METAL, C, TOP, TOP + 0.35, (188, 190, 186), 2.0)
    C2 = [c + (q - c) * 0.16 for q in C]
    for i in range(4):
        p, q, r, s = C[i], C[(i + 1) % 4], C2[(i + 1) % 4], C2[i]
        n = (p + q) / 2 - c
        m.quad(METAL, [F.W(*p, TOP + 0.35), F.W(*q, TOP + 0.35), F.W(*r, z1), F.W(*s, z1)], (*n, a * 2), [(0, 0)] * 4, (176, 190, 192))
        for k in range(9):
            t = k / 8
            d.tube(METAL, [F.W(*(p + (q - p) * t), TOP + 0.37), F.W(*(s + (r - s) * t), z1 + 0.02)], 0.035, (216, 216, 210), k=3)
    m.prism(METAL, C2, z1 - 0.1, z1 + 0.45, (206, 206, 200), 2.0)
    # lamps under the frame, the clock, the sign towards Italy
    for i, j in nodes:
        if i % 3 == 0 and j % 3 == 1:
            u, v = P(*nodes[i, j])
            d.box(METAL, u - 0.28, u + 0.28, v - 0.28, v + 0.28, zb[i, j] - 0.22, zb[i, j] - 0.08, (240, 240, 226))
    p = np.array(P(13150.6, -17473.6))
    to_it, to_ch = math.atan2(*T[::-1]), math.atan2(*(-T)[::-1])
    c = np.array(P(*(np.array(SQ2.centroid.coords[0]) + T * 9.4 + N * 2.5)))
    ck.sheet(d, A, *c, 235.4, to_it, 5.6, 0.52, "s_strada", back=(60, 58, 54), mat=ck.ATLAS)
    for s in (-2.6, 2.6):
        q = c - T * 0.05 + N * s
        d.tube(METAL, [F.W(*q, 235.4), F.W(*q, 237.2)], 0.03, STEEL, k=4)
    q = np.array(P(13143.9, -17460.0)) - T * 0.45
    ck.sheet(d, A, *q, 235.0, to_ch, 0.8, 0.8, "orologio", back=BLACK)
    for x, y in COLUMNS[1:5]:
        q = np.array(P(x, y)) + T * 0.4
        ck.sheet(d, A, *q, g(*q) + 2.0, to_it, 0.6, 0.6, "c_obbligo")
    # the booth of brown brick with its wooden windows and flat roof
    b = shapely.geometry.polygon.orient(shapely.transform(BOOTH, lambda c: c - np.array(ck.ORIGIN)))
    B = np.array(b.exterior.coords)[:-1]
    z, h = 231.05, 3.2
    m.ring(RUST, B, z - 0.8, z + h, (172, 116, 92), 1.0)
    ck.slab(m, b.buffer(0.75, join_style="mitre"), z + h, z + h + 0.42, (90, 70, 60))
    m.poly_flat(kit.FLAT_MAT, B, z + h + 0.43, True, tint((150, 148, 142), kit.FLAT_MEAN), 4.0)
    for a, e in zip(B, np.roll(B, -1, 0)):
        t = e - a
        ln = float(np.hypot(*t))
        t = t / ln
        nn = np.array([t[1], -t[0]])
        k = max(1, int(ln / 2.1))
        for i in range(k):
            s = ln * (i + 0.5) / k
            w, cell, z0, hh = (1.0, "d_legno", z + 0.05, 2.15) if i == k // 2 and ln > 8 else (min(1.7, ln / k - 0.3), "f_legno", z + 0.95, 1.35)
            p, q = a + t * (s - w / 2) + nn * 0.04, a + t * (s + w / 2) + nn * 0.04
            d.quad(ck.ATLAS, [F.W(*p, z0), F.W(*q, z0), F.W(*q, z0 + hh), F.W(*p, z0 + hh)], (*nn, 0), A.uv(cell), (255, 255, 255))
    ck.flag(m, d, A, 13170.0, -17471.6, lambda u, v: z, 6.4, "b_ch", 0.4)


# ------------------------------------------------------------------ the Swiss customs house
GREEN, PIETRA, SEAL = (188, 212, 164), (150, 148, 142), (236, 238, 230)


def verde_strada(f):
    z0, z1 = 235.4, 244.4
    f.z0 = z0
    axes = even(11, 0.015, 0.985)
    bal = (1, 4, 6, 9)
    floors(f, z0, z1, axes, [Row(0.92, 1.45, 0.56, 0.3, cell="f_bianca", frame=0.09, sill=0.08, band=False),
                             Row(1.0, 1.45, 0.56, 0.26, cell="f_tapparella", frame=0.09, sill=0.08, iron=bal, bw=2.4, band=False),
                             Row(1.0, 1.45, 0.56, 0.26, cell="f_bianca", frame=0.09, sill=0.08, iron=bal, bw=2.4, band=False)], GREEN, SEAL, iron="ringhiera")
    eaves(f, z1, 0.75, 0.22, (74, 66, 60))


def verde_fianco(f, mural=False):
    z0, z1 = f.z0, 244.4
    k = 3 if f.L < 15 else 11
    floors(f, 235.4, z1, even(k, 0.02, 0.98), [Row(cell="f_bianca", w=1.3, k=0.56, up=0.28, frame=0.09, sill=0.08, band=False)] * 3, GREEN, SEAL)
    f.wall(z0, 235.4, PIETRA, RUST, [(rect(f.x(s), 231.6, 1.1, 1.3), "f_bianca") for s in even(k, 0.05, 0.95)])
    eaves(f, z1, 0.75, 0.22, (74, 66, 60))
    if mural:                                                # the stone figure near the corner to the street
        f.d.picture(ck.CUT, f.x(0.17), DEPTH, 236.6, 2.6, 6.6, "+v", f.A, "mosaico", off=0.03)


def portico(m, d, A, g):
    """Granite piers with tall dark windows between them under a thin roof that comes far out on three sides."""
    F = m.F
    pts = [P(13138.69, -17493.26), P(13141.37, -17488.41), P(13166.23, -17502.14), P(13163.51, -17506.96)]
    for a, b in zip(pts[:-1], pts[1:]):
        a, b = np.array(a), np.array(b)
        ln = float(np.hypot(*(b - a)))
        t = (b - a) / ln
        nn = np.array([-t[1], t[0]])
        n = max(2, int(round(ln / 2.35)))
        for i in range(n):
            p, q = a + t * ln * i / n, a + t * ln * (i + 1) / n
            cell = "d_vetro" if n > 4 and i in (0, 6) else "f_dogana"
            d.quad(ck.ATLAS, [F.W(*(q + nn * 0.05), 231.75), F.W(*(p + nn * 0.05), 231.75), F.W(*(p + nn * 0.05), 234.75), F.W(*(q + nn * 0.05), 234.75)], (*nn, 0), A.uv(cell), (255, 255, 255))
        for i in range(n + 1):
            c = a + t * ln * i / n
            ck.block(m, *(c + nn * 0.13), math.atan2(t[1], t[0]), 0.62, 0.5, 230.2, 235.0, (138, 134, 128), RUST)
        c = (a + b) / 2 + nn * 0.08
        ck.block(m, *c, math.atan2(t[1], t[0]), ln, 0.3, 230.2, 231.75, (128, 126, 122), RUST)
    line = LineString(pts)
    roof = Polygon(pts).convex_hull.union(line.buffer(2.0, single_sided=True, join_style="mitre")).buffer(0.05)
    ck.slab(m, roof.simplify(0.05), 235.05, 235.42, (206, 202, 190), STONE)
    ck.slab(d, roof.simplify(0.05).buffer(0.06, join_style="mitre"), 235.34, 235.46, (66, 62, 58))
    a, b = np.array(pts[1]), np.array(pts[2])
    t = (b - a) / np.hypot(*(b - a))
    nn = np.array([-t[1], t[0]])
    for s in np.arange(2.0, 27.5, 3.2):
        ck.block(d, *(a + t * s + nn * 1.2), math.atan2(t[1], t[0]), 1.3, 0.16, 234.97, 235.05, (246, 246, 236), METAL)
    e = np.array(P(13138.69, -17493.26)) * 0.35 + a * 0.65
    w = np.array([-t[0], -t[1]])
    ck.sheet(d, A, *(e + w * 0.5), 232.6, math.atan2(w[1], w[0]), 0.6, 0.9, "c_ufficio")


# ------------------------------------------------------------------ the houses on the Swiss side
def gialla(f):
    Y, z = (240, 204, 96), f.z0
    G = 231.0
    z = street(f, 3.6, (214, 184, 104), [(s, 1.3, 2.3, "f_grigia") for s in even(max(2, int(f.L / 2.9)))], PLASTER, None, G)
    k = max(2, int(f.L / 2.9))
    axes = even(k)
    floors(f, z, 245.2, axes, [Row(1.0, 1.15, 0.58, 0.2, cell="f_grigia", frame=0.12, iron=(1,) if k > 3 else (), bw=2.2),
                               Row(1.0, 1.15, 0.58, 0.22, cell="f_grigia", frame=0.12, iron=(k - 2,) if k > 3 else (), bw=2.2),
                               Row(0.95, 1.15, 0.56, 0.24, cell="f_grigia", frame=0.12)], Y, (214, 206, 186), iron="ringhiera")
    eaves(f, 245.2, 0.7, 0.22, (110, 92, 78), (150, 128, 108))


def crema(f):
    """The cream house of the exchange office: four rows, pairs of windows with grey shutters and iron balconies."""
    C, S, G = (232, 212, 164), (206, 194, 168), 230.8
    long_ = f.L > 11
    z = street(f, 4.3, (206, 190, 160), [(0.13, 1.9, 3.0, "vetrina_b"), (0.38, 1.9, 3.0, "vetrina"), (0.62, 1.5, 3.0, "porta"), (0.86, 1.9, 3.0, "vetrina_b")] if long_ else
               [(0.25, 1.9, 2.8, "vetrina"), (0.75, 1.9, 2.8, "vetrina_b")], STONE, None, G)
    axes = [0.14, 0.38, 0.62, 0.86] if long_ else [0.25, 0.75]
    iron = (1, 3) if long_ else ()
    floors(f, z, 245.9, axes, [Row(1.0, 1.1, 0.6, 0.16, frame=0.1, shut="g_grigia", iron=iron, bw=1.9, band=False, cell="f_media")] * 3, C, S)
    eaves(f, 245.9, 0.85, 0.2, (120, 96, 78), (164, 138, 112))
    if long_:
        f.d.box(METAL, 0.1, f.L - 0.1, DEPTH, DEPTH + 1.1, G + 3.72, G + 3.86, (196, 176, 140), 2.0, skip=("-v",))
        f.sign("s_cambio", f.x(0.42), G + 3.3, 3.2, 0.42)
        for s in (0.1, 0.5, 0.9):                            # the climbing plants over the shops
            ck.bush(f.d, f.x(s), DEPTH + 0.5, G + 4.0, 0.85, (196, 110, 142), np.random.default_rng(int(s * 100)), 4)


def mattone(f):
    """The dark red block: rows of white roller blinds, a travertine ground floor under a thin canopy."""
    R, G = (158, 74, 66), 230.8
    k = max(1, int(round(f.L / 2.65)))
    shops = ["vetrina_c", "porta_c", "vetrina_b", "vetrina_c"]
    street(f, 4.0, (208, 192, 164), [(s, min(1.9, f.L / k - 0.5), 2.7, shops[i % 4]) for i, s in enumerate(even(k))] if f.L > 3 else [], STONE, None, G)
    axes = even(k)
    w = min(1.5, f.L / k - 0.5)
    floors(f, G + 4.0, 246.0, axes, [Row(1.0, w, 0.54, 0.28, cell=c, frame=0.06, sill=0.08, band=False) for c in ("f_sprossi", "f_tapparella", "f_tapparella", "f_bianca")] if w > 0.7 else [],
           R, (196, 176, 160)) if w > 0.7 else f.wall(G + 4.0, 246.0, R)
    f.band(246.0, 0.35, 0.2, (92, 70, 62), mat=METAL)


def _mattone_bow():
    pts = [(13107.92, -17461.52), (13125.88, -17471.66), (13127.06, -17475.09), (13125.34, -17477.79), (13122.22, -17478.73)]
    from lugano_riva import bow
    return bow("MattoneTetto", pts, [(234.75, 0.2, 1.5, (120, 100, 90), None)])


def vetri(f):
    """The glass offices: dark panes, slim white uprights that jump from floor to floor, black bands at the slabs."""
    z0, z1 = f.z0 + 1.5, 253.6
    n, d = max(3, int(round(f.L / 1.42))), f.d
    f.wall(f.z0, z1, (40, 44, 50), STONE, [(box(0.1, z0 + 0.6, f.L - 0.1, z1 - 0.7), None)])
    fl = 7
    h = (z1 - 0.7 - z0 - 0.6) / fl
    w = (f.L - 0.2) / n
    for j in range(fl):
        z = z0 + 0.6 + j * h
        for i in range(n):
            d.picture(ck.ATLAS, 0.1 + (i + 0.5) * w, 0.0, z, w, h, "+v", f.A, ("u_scuro", "u_chiaro", "u_scuro", "u_tenda", "u_scuro")[(i * 3 + j * 2) % 5], off=0.16)
            if (i + j) % 2 == 0:
                u = 0.1 + i * w
                d.box(METAL, u - 0.13, u + 0.13, 0.1, DEPTH + 0.14, z + 0.06, z + h - 0.02, (236, 238, 238), 2.0, skip=("-v",))
        d.box(METAL, 0.1, f.L - 0.1, 0.1, DEPTH + 0.05, z - 0.14, z + 0.14, (30, 34, 40), 2.0, skip=("-v",))
    f.band(z1 - 0.7, 0.75, 0.12, (52, 58, 66), mat=METAL)


# ------------------------------------------------------------------ the Italian side
OLIVA, BUGNE, MARMO = (176, 170, 128), (222, 210, 182), (228, 220, 200)


def oliva(f):
    """The palazzo of the 19th century: a rusticated base two metres of plinth high, olive plaster above, brown shutters."""
    G = 231.2
    k = 5 if f.L > 20 else 4
    axes = even(k, 0.03, 0.97)
    door = 1 if f.L > 20 else 9
    f.wall(f.z0, G + 1.1, (196, 190, 176), RUST)
    holes = [(rect(f.x(s), G + (0.2 if i == door else 1.75), 1.35, 3.6 if i == door else 2.1), "porta" if i == door else "f_persiana") for i, s in enumerate(axes)]
    f.wall(G + 1.1, G + 5.4, BUGNE, RUST, holes)
    for h, _ in holes:
        f.surround(h, MARMO, 0.2, 0.08)
    f.cornice(G + 5.4, 0.35, 0.22, MARMO)
    mid = (2,) if f.L > 20 else ()
    us = floors(f, G + 5.75, 245.4, axes, [Row(1.12, 1.25, 0.56, 0.17, cell="f_persiana", frame=0.24, hat="flat"), Row(1.0, 1.25, 0.52, 0.24, cell="f_persiana", frame=0.2)], OLIVA, MARMO)
    if mid:
        from lugano_riva import stone_balcony
        stone_balcony(f, (us[1] + us[2]) / 2, G + 5.95, 8.4, MARMO, out=1.0)
    f.quoins(G + 5.75, 245.3, MARMO, ((0.0, 1), (f.L, -1)), 0.6, 0.5, 0.05)
    f.cornice(245.4, 0.5, 0.6, (206, 190, 160), dentil=0.8)


SERP, BIANCO = (108, 118, 104), (228, 224, 212)      # green stone, white travertine


def ala(f, G=231.7, top=None, tall=True, posts=False):
    """The long wings of the Italian customs: pale stone below with blue-green windows, green stone above, a white rim."""
    top = top or f.z1 - 0.1
    k = max(2, int(round(f.L / 3.1)))
    ax = even(k)
    cut = G + 4.5
    f.wall(f.z0, cut, BIANCO, STONE, [(rect(f.x(s), G + 0.9, 1.7, 2.5), "f_acqua") for s in ax])
    if top > cut + 2:
        f.wall(cut, top - 0.6, SERP, RUST, [(rect(f.x(s), cut + 1.35, 1.35, min(1.9, top - cut - 2.5)), "f_acqua") for s in ax] if tall else ())
        f.wall(top - 0.6, top, BIANCO, STONE)
    f.d.box(STONE, -0.2, f.L + 0.2, 0.0, DEPTH + 1.5, cut - 0.12, cut + 0.16, BIANCO, 2.0)
    f.band(top, 0.16, 0.2, (150, 148, 140), mat=METAL)


def alto(f):
    """The blocks that carry the towers, over the roofs of the wings."""
    f.wall(236.0, f.z1 - 0.7, SERP, RUST, [(rect(f.x(s), 238.6, 1.2, 2.0), "f_acqua") for s in even(max(1, int(f.L / 3.6)))] if f.L > 4 else ())
    f.wall(f.z1 - 0.7, f.z1, BIANCO, STONE)


def torre(name, c, r, a0, a1, z1, door=True):
    """A round front of green stone between the angles a0 and a1 (degrees, going clockwise so that the outside is on the left), a white
    frame two floors high with its tall windows in the middle, a white canopy running round."""
    def draw(m, d, A, g):
        u, v = P(*c)
        arc = lambda p, q, n: [(u + r * math.cos(math.radians(t)), v + r * math.sin(math.radians(t))) for t in np.linspace(p, q, n)]
        am = (a0 + a1) / 2
        z = 230.5
        ck.skin(m, RUST, arc(a0, a1, 14), 0.12, z, z1, SERP, 1.0)
        ck.skin(m, STONE, arc(a0, a1, 14), 0.2, z, 236.3, BIANCO)
        ck.skin(m, STONE, arc(a0, a1, 14), 0.26, z1 - 0.7, z1 + 0.3, BIANCO, top=(196, 192, 180))
        s = 38 if a1 > a0 else -38
        fr = arc(am - s, am + s, 8)
        ck.skin(m, STONE, fr, 0.34, 236.3, z1 - 1.0, BIANCO)
        gl = arc(am - s * 0.72, am + s * 0.72, 7)
        ck.panes(d, A, "f_torre", gl, 0.37, 237.2, z1 - 1.7, 3)
        ck.panes(d, A, "f_torre", gl, 0.23, 231.9, 235.2, 3)
        ring = LineString(arc(a0, a1, 22)).buffer(2.3, single_sided=True, join_style="mitre")
        ck.slab(m, ring, 236.05, 236.42, (232, 228, 216), STONE)
    return ck.loose(name, draw)


def tettoia_verde(m, d, A, g):
    """The flat glass canopy on slim sea-green posts beside the north tower."""
    a, b = np.array(P(13207.6, -17489.0)), np.array(P(13215.6, -17473.4))
    t = (b - a) / np.hypot(*(b - a))
    n = np.array([-t[1], t[0]])
    ck.slab(m, Polygon([a, a + n * 4.6, b + n * 4.6, b]).buffer(0).convex_hull, 235.2, 235.42, (150, 172, 160))
    for s in np.linspace(0.6, float(np.hypot(*(b - a))) - 0.6, 5):
        p = a + t * s + n * 4.2
        z = g(*p)
        m.tube(METAL, [m.F.W(*p, z), m.F.W(*p, 235.2)], 0.09, (112, 168, 148), k=8)
        q = a + t * s
        d.tube(METAL, [d.F.W(*p, 235.12), d.F.W(*q, 235.12)], 0.07, (112, 168, 148), k=4)


OVAL = (13226.0, -17514.6)


def ovale(m, d, A, g):
    """The canopy over the Italian lanes: a thin oval plate on a glazed booth and two rows of posts, the names of the countries on it."""
    c = np.array(P(*OVAL))
    t = np.linspace(0, 2 * math.pi, 41)[:-1]
    oval = lambda a, b: Polygon([c + T * a * math.cos(x) + N * b * math.sin(x) for x in t])
    z = g(*c)
    ck.slab(m, oval(14.5, 5.6), 236.55, 237.0, (222, 218, 204), STONE)
    ck.slab(d, oval(14.6, 5.7), 236.92, 237.08, (150, 146, 136))
    d.poly_flat(METAL, np.array(oval(12.6, 4.0).exterior.coords)[:-1], 236.53, False, (240, 238, 226), 2.0)
    booth = oval(6.2, 1.55)
    B = np.array(booth.exterior.coords)[:-1]
    m.ring(STONE, B, z - 0.5, z + 0.95, (170, 176, 166), 2.0)
    d.ring(METAL, B, z + 3.0, 236.55, (206, 204, 192), 2.0)
    m.ring(METAL, np.array(booth.buffer(-0.08).exterior.coords)[:-1], z, 236.55, (70, 88, 92), 2.0)
    for i in range(0, 40, 2):
        a, b = B[i], B[(i + 2) % 40]
        n = (a + b) / 2 - c
        d.quad(ck.ATLAS, [d.F.W(*a, z + 0.95), d.F.W(*b, z + 0.95), d.F.W(*b, z + 3.0), d.F.W(*a, z + 3.0)], (*n, 0), A.uv("f_torre"), (255, 255, 255))
    isle = oval(12.6, 2.3)
    ck.slab(m, isle, z - 0.4, z + 0.16, CONC, STONE)
    for s in (-10.4, -8.0, 8.0, 10.4):
        p = c + T * s
        m.tube(STONE, [m.F.W(*p, z), m.F.W(*p, 236.55)], 0.2, (214, 208, 192), k=10)
    it, ch = math.atan2(T[1], T[0]), math.atan2(-T[1], -T[0])
    for k, (cell, w) in enumerate((("c_italia", 2.7), ("c_como", 2.4))):
        ck.sheet(d, A, *(c - T * (13.0 + 0.0) + N * (1.6 - 3.0 * k)), 235.5, ch, w, 0.85, cell, back=(120, 122, 124))
    ck.sheet(d, A, *(c + T * 13.0), 235.5, it, 2.9, 0.85, "c_svizzera", back=(120, 122, 124))
    q = c - T * 6.6
    ck.sheet(d, A, *q, 234.7, ch, 0.9, 0.9, "orologio", back=BLACK)
    for s, cell in ((-1, "b_it"), (1, "b_eu")):
        x, y = np.array(OVAL) + T * 13.4 + N * s * 1.2
        ck.flag(m, d, A, x, y, g, 8.0, cell, 0.5)


# ------------------------------------------------------------------ the ground between the two customs, Ponte Chiasso
VIA = [(13196.0, -17505.5), (13226.0, -17521.3), (13247.0, -17530.5), (13262.2, -17537.6), (13269.0, -17541.8), (13310.7, -17566.7), (13335.2, -17581.6), (13356.3, -17593.5),
       (13390.5, -17613.4), (13426.4, -17634.0)]
HOUSES = [Polygon([(13191.6, -17487.5), (13179.8, -17476.4), (13192.1, -17463.5), (13211.7, -17466.6), (13204.0, -17475.0)]),
          Polygon([(13209.2, -17488.7), (13217.5, -17472.6), (13231.8, -17478.2), (13238.8, -17485.3), (13246.5, -17492.8), (13264.7, -17487.5), (13253.0, -17509.7), (13224.3, -17494.2),
                   (13219.4, -17494.7), (13217.9, -17495.9), (13213.7, -17496.2), (13211.8, -17492.8)]),
          Polygon([(13181.3, -17510.7), (13197.0, -17519.0), (13201.0, -17516.0), (13204.9, -17519.8), (13207.8, -17524.1), (13226.2, -17535.3), (13221.4, -17544.3), (13179.5, -17524.0)])]
PIAZZALE = Polygon([(13174.6, -17477.5), (13177.0, -17471.5), (13180.5, -17474.5), (13192.0, -17486.0), (13211.0, -17466.0), (13218.0, -17472.0), (13209.0, -17488.0), (13226.0, -17496.0), (13253.0, -17511.0), (13264.0, -17519.0),
                    (13266.0, -17530.0), (13262.0, -17541.0), (13247.0, -17543.0), (13227.0, -17536.0), (13205.0, -17523.0), (13181.0, -17511.0), (13172.0, -17503.0), (13176.0, -17492.0)])


BEDS = [LineString([(13102.0, -17453.4), (13121.5, -17463.4)]).buffer(2.4), LineString([(13097.0, -17439.4), (13112.0, -17447.2)]).buffer(2.6)]


def ponte():
    return json.load(open(os.path.join(HERE, "..", "dati", "chiasso_ponte.json")))["houses"]


ROADS = [Polygon()]                      # the level's own paved area there, read by dogana_step


def grounds():
    """(slabs, asphalt, pavements) as plan polygons in level coordinates."""
    solid = shapely.unary_union([h.buffer(-0.4) for h in HOUSES] + [Polygon(h["pts"]).buffer(-0.3) for h in ponte()])
    via = LineString(VIA[2:]).buffer(5.6, cap_style="flat").union(Point(13254, -17531).buffer(13.0))
    slabs = PIAZZALE.difference(via).difference(ROADS[0]).difference(solid).buffer(0)
    walks = LineString(VIA[3:]).buffer(8.3, cap_style="flat").difference(via).difference(solid).buffer(0)
    return slabs, via.difference(solid).buffer(0), walks


def confine(m, d, A, g):
    loc = lambda q: shapely.transform(q, lambda c: c - np.array(ck.ORIGIN))
    slabs, via, walks = map(loc, grounds())
    ck.drape(m, slabs, g, LASTRE, 0.06, node=1.5)
    ck.drape(m, via, g, ASPHALT, 0.065, node=1.5)
    ck.drape(m, walks, g, ck.WALK, 0.15, node=2.0)
    for part in getattr(walks, "geoms", [walks]):            # the kerb: the edge of the pavement towards the road
        c = np.array(part.exterior.coords)
        for a, b in zip(c[:-1], c[1:]):
            if via.boundary.distance(Point((a + b) / 2)) < 0.05:
                k = max(1, int(np.hypot(*(b - a)) / 4))
                for i in range(k):
                    p, q = a + (b - a) * i / k, a + (b - a) * (i + 1) / k
                    n = np.array([-(b - a)[1], (b - a)[0]])
                    n = n if via.contains(Point((a + b) / 2 + n / np.hypot(*n) * 0.3)) else -n
                    m.quad(STONE, [m.F.W(*p, g(*p)), m.F.W(*q, g(*q)), m.F.W(*q, g(*q) + 0.15), m.F.W(*p, g(*p) + 0.15)], (*n, 0), [(0, 0)] * 4, CONC)
    W = (234, 234, 230)
    v = [np.array(P(*q)) for q in VIA[4:]]
    for a, b in zip(v[:-1], v[1:]):                          # the broken line in the middle, the edge lines
        ln = float(np.hypot(*(b - a)))
        t = (b - a) / ln
        n = np.array([-t[1], t[0]])
        for s in np.arange(0.5, ln - 2.0, 5.0):
            ck.strip(d, a + t * s, a + t * (s + 2.6), 0.13, g, METAL, W, 0.085)
        for e in (-5.1, 5.1):
            ck.strip(d, a + n * e, b + n * e, 0.12, g, METAL, W, 0.085)
    c = np.array(P(13254.0, -17531.0))                       # the little roundabout
    z = g(*c)
    ck.slab(m, Point(c).buffer(4.0, quad_segs=8), z - 0.4, z + 0.18, CONC, STONE)
    ck.slab(d, Point(c).buffer(3.5, quad_segs=8), z, z + 0.3, (84, 120, 60), "mp_kit_leaf")
    rng = np.random.default_rng(12)
    for i in range(7):
        t = 2 * math.pi * i / 7
        ck.bush(d, c[0] + 2.2 * math.cos(t), c[1] + 2.2 * math.sin(t), z + 0.25, 0.6, ((150, 72, 66), (84, 112, 62), (170, 142, 82))[i % 3], rng, 2)


PASTELS = [(226, 196, 150), (232, 222, 200), (214, 164, 130), (236, 214, 164), (206, 206, 200), (222, 186, 160), (238, 230, 214), (200, 178, 148)]


def case_ponte(m, d, A, g):
    """The houses of Ponte Chiasso along Via Bellinzona: footprints and heights of the survey, plain fronts."""
    for i, h in enumerate(ponte()):
        q = shapely.transform(Polygon(h["pts"]).simplify(1.0), lambda c: c - np.array(ck.ORIGIN))
        q = shapely.geometry.polygon.orient(q)
        pts = np.array(q.exterior.coords)[:-1]
        z = min(g(*p) for p in pts)
        H = min(h["h"][1], 21.0)
        low = H < 5.5
        n = 0 if low else max(1, int(round((H - 4.3) / 3.1)))
        ck.house(m, d, A, pts, z, n, PASTELS[i % 8], (("f_media", "f_tapparella"), ("f_persiana",), ("f_tapparella", "f_bianca", "f_media"))[i % 3],
                 ["vetrina", "vetrina_b", "f_media", "porta", "vetrina_c"], base=max(2.6, H - 0.3) if low else 4.0, trim=(214, 206, 190), roof="tile" if H < 17 else "flat")


# ------------------------------------------------------------------ what stands in the street
def arredo(m, d, A, g):
    rng = np.random.default_rng(7)
    G = lambda x, y: g(*P(x, y))
    west, east = math.atan2(-T[1], -T[0]), math.atan2(T[1], T[0])
    # the beds of the forecourt: grass and red shrubs, a boulder, the flags
    for a, b, w in (((13105.6, -17455.2), (13120.6, -17462.7), 1.5), ((13098.6, -17440.2), (13110.4, -17446.4), 1.9)):
        a, b = np.array(P(*a)), np.array(P(*b))
        bed = LineString([a, b]).buffer(w, quad_segs=3)
        z = g(*((a + b) / 2))
        ck.slab(m, bed, z - 0.4, z + 0.2, CONC, STONE)
        ck.slab(d, bed.buffer(-0.18), z, z + 0.24, (88, 116, 60), "mp_kit_leaf")
        for i in range(16):
            t = rng.uniform(0.02, 0.98)
            p = a + (b - a) * t + rng.uniform(-w, w, 2) * 0.55
            if np.hypot(*(p - np.array(P(13107.5, -17455.0)))) < 3.2:
                continue                                     # nothing before the letters
            ck.bush(d, *p, z + 0.22, rng.uniform(0.35, 0.7), ((112, 58, 62), (92, 118, 66), (78, 102, 58), (166, 134, 84))[i % 4], rng, 2)
    u, v = P(13111.4, -17458.0)
    m.blob("mp_kit_gravel", m.F.W(u, v, g(u, v) + 0.95), (0.55, 0.32, 1.0), (206, 204, 198), rng, k=9)
    for i, cell in enumerate(("b_ch", "b_ti", "b_citta")):
        ck.flag(m, d, A, 13116.4 + 1.7 * i, -17460.4 - 0.85 * i, g, 10.5, cell, 0.35)
    u, v = P(13107.5, -17456.2)                              # the red letters of the town
    ck.sheet(d, A, u, v, g(u, v) + 0.45, math.atan2(N[1], N[0]), 5.0, 1.05, "s_chiasso", back=None)
    # the gantry with the traffic light, dark: the level has no signal there
    x, y = 13129.6, -17468.6
    u, v = P(x, y)
    z = g(u, v)
    m.tube(METAL, [m.F.W(u, v, z), m.F.W(u, v, z + 6.2)], 0.12, (150, 156, 158), k=8)
    e = np.array([u, v]) + (T * 0.45 + N * 0.89) * 4.6
    d.tube(METAL, [d.F.W(u, v, z + 6.0), d.F.W(*e, z + 6.2)], 0.09, (150, 156, 158), k=6)
    for s in (0.55, 0.95):
        q = np.array([u, v]) + (e - (u, v)) * s
        ck.block(d, *q, east, 0.24, 0.34, z + 5.0, z + 6.0, BLACK, METAL)
        for k, c in enumerate(((70, 190, 90), (236, 176, 40), (190, 40, 36))):
            ck.block(d, *(q - T * 0.13), east, 0.05, 0.2, z + 5.08 + 0.31 * k, z + 5.3 + 0.31 * k, tuple(int(x * 0.55) for x in c), METAL)
    ck.road_sign(m, d, A, x, y, g, "c_divieto", west, z=3.4, pole=False)
    ck.road_sign(m, d, A, 13133.2, -17480.2, g, "c_pedoni", math.atan2(N[1], N[0]))
    ck.road_sign(m, d, A, 13174.8, -17500.6, g, "c_dogana", west, 0.75, 0.75)
    ck.road_sign(m, d, A, 13176.0, -17478.4, g, "c_dogana", east, 0.75, 0.75)
    # posts between the lanes and the pavement before the glass offices
    for i in range(12):
        ck.post(m, 13128.0 + 2.5 * i, -17431.5 - 1.34 * i + (0.0 if i < 11 else -0.6), g)
    # red and white barriers and cones before the portico
    for i in range(3):
        a = np.array([13150.0, -17490.9]) + T * 5.2 * i
        u, v = P(*a)
        z = g(u, v)
        for s in (-1.0, 1.0):
            ck.block(m, *(np.array([u, v]) + T * s), east, 0.3, 0.6, z, z + 0.12, (70, 70, 72), METAL)
        ck.block(m, u, v, east, 2.1, 0.06, z + 0.12, z + 1.05, (240, 240, 238), METAL)
        ck.sheet(d, A, *(np.array([u, v]) + N * 0.05), z + 0.62, math.atan2(N[1], N[0]), 2.1, 0.42, "barriera", back=None, mat=ck.ATLAS)
    for x, y in ((13166.9, -17499.7), (13169.9, -17501.3), (13173.0, -17502.9), (13176.4, -17491.0)):
        u, v = P(x, y)
        z = g(u, v)
        bk.lathe(d, METAL, u, v, [(0.24, z), (0.24, z + 0.05), (0.15, z + 0.06), (0.1, z + 0.36)], (220, 60, 36), 8)
        bk.lathe(d, METAL, u, v, [(0.1, z + 0.36), (0.07, z + 0.52)], (240, 240, 238), 8)
        bk.lathe(d, METAL, u, v, [(0.07, z + 0.52), (0.02, z + 0.78), (0.0, z + 0.78)], (220, 60, 36), 8)
    # café tables behind the hedge of the red block
    for i in range(4):
        a = np.array([13112.6, -17462.2]) + np.array([0.871, -0.491]) * 3.0 * i
        u, v = P(*(a + N * 0.4))
        z = g(u, v) + 0.12
        bk.lathe(d, METAL, u, v, [(0.36, z + 0.72), (0.36, z + 0.75), (0.0, z + 0.752)], (210, 210, 206), 10)
        d.tube(METAL, [d.F.W(u, v, z), d.F.W(u, v, z + 2.5)], 0.03, (210, 210, 206), k=5)
        bk.lathe(d, "mp_kit_tenda", u, v, [(1.35, z + 2.05), (0.0, z + 2.6)], (206, 24, 34), 8)
        for t in (0.4, 3.4):
            ck.block(d, u + 0.7 * math.cos(t), v + 0.7 * math.sin(t), t, 0.42, 0.42, z, z + 0.46, (150, 70, 76), METAL)
    G(0 + 13100, -17450)


# ------------------------------------------------------------------ pictures
def _grid_glass(w, h, rng, frame, cols, rows, base, sky=70):
    im = kit.glass(w, h, rng, base=base, sky=sky).convert("RGBA")
    d = ImageDraw.Draw(im)
    for i in range(cols + 1):
        x = min(w - 5, int(w * i / cols))
        d.rectangle([x, 0, x + 5, h], fill=frame + (255,))
    for j in range(rows + 1):
        y = min(h - 5, int(h * j / rows))
        d.rectangle([0, y, w, y + 5], fill=frame + (255,))
    return im


def blind(w, h, rng, share, frame=(232, 232, 226), col=(214, 212, 204)):
    """A white window with its roller blind down by `share`."""
    im = fc.window(w, h, rng, frame=frame, bars=1, curtain=False, sky=60)
    d = ImageDraw.Draw(im)
    y1 = int(h * share)
    for y in range(6, y1, 7):
        d.rectangle([6, y, w - 7, y + 5], fill=col)
        d.line([(6, y + 6), (w - 7, y + 6)], fill=tuple(int(c * 0.72) for c in col))
    return im


def mosaic(rng, w=130, h=330):
    """The stone relief on the side of the customs house: a tall figure of grey splinters."""
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for _ in range(620):
        y = rng.uniform(0, h)
        half = w * (0.16 + 0.24 * abs(math.sin(y / h * 7.0)) + 0.1 * (y / h))
        x = w / 2 + rng.uniform(-half, half) + 10 * math.sin(y / 40)
        s = rng.uniform(4, 11)
        g = int(rng.integers(70, 168))
        d.polygon([(x - s, y), (x + rng.uniform(0, 4), y - s), (x + s, y + rng.uniform(-3, 3)), (x, y + s)], fill=(g, g, int(g * 0.96), 255))
    return im


def cells(A, rng):
    A.put("f_media", fc.window(110, 190, rng, frame=(224, 220, 208)))
    A.put("f_bianca", fc.window(140, 160, rng, frame=(236, 236, 230), bars=1))
    A.put("f_tapparella", blind(140, 160, rng, 0.8))
    A.put("f_sprossi", _grid_glass(150, 150, rng, (222, 218, 208), 3, 1, (62, 78, 88)))
    A.put("f_grigia", fc.window(115, 180, rng, frame=(150, 156, 160)))
    A.put("f_persiana", fc.louvre(120, 210, (92, 62, 48)))
    A.put("f_legno", fc.window(170, 135, rng, frame=(140, 84, 50), bars=1, curtain=False))
    A.put("d_legno", fc.panel_door(100, 215, (128, 74, 44), 1))
    A.put("f_dogana", _grid_glass(180, 260, rng, (74, 76, 74), 1, 3, (84, 104, 96), 60))
    A.put("d_vetro", _grid_glass(180, 260, rng, (120, 116, 106), 2, 2, (70, 88, 84), 60))
    A.put("f_acqua", _grid_glass(150, 210, rng, (214, 216, 206), 3, 3, (72, 104, 124), 90))
    A.put("f_torre", _grid_glass(110, 300, rng, (220, 220, 210), 2, 5, (64, 96, 122), 90))
    A.put("u_scuro", kit.curtain_cell(130, 270, rng, frame=(44, 48, 54), mull=1, base=(36, 44, 56), sky=60))
    A.put("u_chiaro", kit.curtain_cell(130, 270, rng, frame=(44, 48, 54), mull=1, base=(60, 72, 84), sky=100))
    A.put("u_tenda", kit.curtain_cell(130, 270, rng, frame=(44, 48, 54), mull=1, base=(70, 76, 82), sky=40, inside=kit.office_inside))
    A.put("vetrina", boutique(260, 290, rng, (96, 90, 82)))
    A.put("vetrina_b", boutique(260, 290, rng, (32, 32, 34)))
    A.put("vetrina_c", fc.shop(260, 290, rng))
    A.put("porta", fc.panel_door(150, 300, (70, 50, 38)))
    A.put("porta_c", _grid_glass(150, 280, rng, (120, 92, 56), 2, 2, (64, 74, 78)))
    A.put("g_grigia", fc.louvre(64, 200, (150, 152, 150)))
    A.put("ferro", fc.ironwork())
    im = Image.new("RGBA", (240, 190), (70, 72, 74, 0))
    d = ImageDraw.Draw(im)
    for x in range(0, 240, 14):
        d.rectangle([x, 0, x + 3, 190], fill=(70, 72, 74, 255))
    for y in (0, 182):
        d.rectangle([0, y, 240, y + 8], fill=(70, 72, 74, 255))
    A.put("ringhiera", im)
    A.put("mosaico", mosaic(rng))
    im = Image.new("RGBA", (320, 64), (240, 240, 238, 255))
    d = ImageDraw.Draw(im)
    for x in range(-60, 340, 64):
        d.polygon([(x, 64), (x + 32, 64), (x + 64, 0), (x + 32, 0)], fill=(206, 30, 36, 255))
    A.put("barriera", im)
    im = Image.new("RGBA", (120, 180), (244, 244, 242, 255))
    d = ImageDraw.Draw(im)
    d.ellipse([16, 14, 104, 102], fill=(24, 84, 170, 255))
    d.polygon([(26, 58), (60, 30), (60, 48), (94, 48), (94, 68), (60, 68), (60, 86)], fill=(250, 250, 250, 255))
    kit.ctext(d, (0, 112, 120, 172), "Ufficio", kit.font(kit.INTER_B, 24), (30, 30, 32, 255))
    A.put("c_ufficio", im)


def words(A, rng):
    text(A, "s_cambio", "CAMBIO BALORDO", 480, 62, (52, 44, 38), 46, sp=2)
    text(A, "s_chiasso", "CHIASSO", 760, 160, (206, 26, 34), 150, sp=8)
    ck.flags(A)
    ck.signs(A)


def textures():
    rng = np.random.default_rng(1612)
    return ck.files(rng, "lastre"), atlas(rng, cells, words)


# ------------------------------------------------------------------ the list
CUT = ROOFS.union(BOOTH).buffer(1.0, join_style="mitre")
SVIZZERA = [
    ck.cleared("Tettoia", CUT, 227.0, 245.0, tettoia),
    *wrap("Verde", [(13131.7, -17501.9), (13137.16, -17491.57), (13169.87, -17509.34), (13164.24, -17519.71), (13131.7, -17501.9)], 228.5, 244.8,
          [lambda f: verde_fianco(f, True), verde_strada, verde_fianco, verde_fianco], balconies=True),
    ck.cleared("Portico", Polygon([(13138.0, -17493.6), (13140.9, -17486.0), (13170.0, -17501.8), (13166.2, -17507.6), (13163.4, -17505.7), (13139.3, -17492.6)]), 228.5, 235.3, portico),
    *wrap("Gialla", [(13098.21, -17505.37), (13110.79, -17501.55), (13131.39, -17512.65), (13124.5, -17525.52)], 228.5, 245.8, [gialla] * 3, balconies=True),
    fc.building("Crema", (13094.95, -17455.23), (13107.85, -17461.5), 228.5, 246.5, crema, balconies=True),
    fc.building("Mattone", (13107.95, -17461.55), (13125.6, -17471.45), 228.5, 246.5, mattone, balconies=True),
    *wrap("MattoneCurva", [(13125.75, -17471.55), (13127.08, -17475.06), (13125.34, -17477.79), (13122.22, -17478.73)], 228.5, 246.5, [mattone] * 3),
    _mattone_bow(),
    *wrap("Vetri", [(13169.26, -17418.79), (13161.57, -17433.35), (13121.58, -17411.69), (13129.39, -17397.3)], 229.5, 253.7, [vetri] * 3, balconies=True)]
ITALIA = [
    *wrap("Oliva", [(13211.46, -17466.64), (13191.61, -17487.46), (13180.1, -17476.49), (13192.16, -17463.83)], 229.5, 246.1, [oliva] * 3, balconies=True),
    fc.building("AlaNord", (13253.05, -17509.58), (13224.6, -17494.2), 229.0, 241.6, ala),
    fc.building("AlaNordOvest", (13209.31, -17488.5), (13217.45, -17472.62), 229.0, 237.8, lambda f: ala(f, top=237.6)),
    fc.building("AlaNordEst", (13260.0, -17497.3), (13253.05, -17509.58), 229.0, 241.6, ala),
    fc.building("AlaSud", (13207.4, -17525.36), (13226.16, -17535.29), 229.0, 242.0, ala),
    fc.building("AlaSudEst", (13226.16, -17535.29), (13221.43, -17544.23), 229.0, 242.0, ala),
    fc.building("AlaSudGola", (13204.4, -17522.4), (13207.7, -17524.15), 229.0, 242.0, lambda f: ala(f, tall=False)),
    *wrap("AlaSudTesta", [(13183.06, -17523.58), (13179.51, -17514.07), (13181.2, -17510.9)], 229.0, 238.0, [lambda f: ala(f, top=237.8)] * 2),
    fc.building("AlaSudRetro", (13221.43, -17544.23), (13189.9, -17527.6), 229.0, 243.5, ala),
    fc.building("AlaSudOvest", (13181.27, -17510.73), (13196.6, -17518.9), 229.0, 238.0, lambda f: ala(f, top=237.8)),
    *[fc.building(f"Alto{i}", a, b, 235.6, z, alto, keep_above=0.0) for i, (a, b, z) in enumerate((
        ((13212.25, -17490.65), (13216.81, -17482.31), 243.5), ((13223.83, -17486.15), (13219.26, -17494.46), 243.5), ((13216.81, -17482.31), (13224.76, -17486.66), 243.5),
        ((13189.65, -17532.58), (13198.03, -17517.14), 243.6), ((13204.51, -17521.85), (13198.98, -17532.04), 243.6)))],
    torre("TorreNord", (13215.1, -17492.85), 3.45, 325.0, 160.0, 243.5),
    torre("TorreSud", (13201.2, -17519.6), 3.8, 145.0, -25.0, 243.6),
    # the posts an earlier step set under the canopies: the real ones carry themselves
    *[ck.cleared(f"Pali{i}", h.buffer(4.5).difference(h.buffer(2.0).buffer(-1.2)), 230.9, 235.9, lambda m, d, A, g: None) for i, h in enumerate(HOUSES[1:])],
    ck.loose("TettoiaVerde", tettoia_verde), ck.loose("Ovale", ovale)]
FACADES = [b for b in SVIZZERA + ITALIA if hasattr(b, "push_back")]
BUILDINGS = SVIZZERA + ITALIA + [ck.loose("Confine", confine), ck.loose("CasePonte", case_ponte), ck.loose("Arredo", arredo)]


def dogana_step(root, report=None):
    if not bk.has(root, GROUP):
        ROADS[0] = ck.paved_area(root, PIAZZALE)
        slabs, via, walks = grounds()
        ck.paint_terrain(root, [slabs.buffer(0.6), via, walks, *[Polygon(h["pts"]).buffer(1.0) for h in ponte()]])
        bk.clear_plants(root, [PIAZZALE.buffer(1.5), via, walks, ROOFS, *BEDS, *[Polygon(h["pts"]).buffer(2.0) for h in ponte()]])
    return kit.run_step(GROUP, BUILDINGS, textures, root, report, origin_z=230.0, near=60.0, mats=ck.materials("lastre"))
