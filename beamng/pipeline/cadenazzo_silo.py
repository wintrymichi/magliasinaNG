"""Cadenazzo by hand, the west end: the concrete silo that closes the view towards Locarno, the white house at its foot and
the workshop with the round windows at the station junction (cadenazzo.py). Every company name is a parody."""
import cadenazzo_kit as k
import case_kit as ck
import numpy as np
import stazioni_kit as sk
from cadenazzo_kit import (
    INTER_B,
    METAL,
    PLASTER,
    awning,
    bx,
    ccw,
    facing,
    finestra,
    flat,
    flat_sign,
    font,
    house,
    letters3d,
    pl,
    rect,
    row,
    sides,
    testo,
    tile_roof,
    tube,
    vetrina,
)
from cadenazzo_ovest import poster
from case_kit import INTER_BL
from PIL import Image, ImageDraw
from shapely.geometry import Point

CONCRETE, SEAM = (176, 172, 160), (120, 117, 108)
PEBBLE = (172, 160, 134)                                 # exposed aggregate, warm grey
SHEET = (150, 156, 160)
GREEN = (34, 92, 58)


def _ribs(m, s, z0, z1, step, w=0.16, o=0.09, a=0.0):
    for x in np.arange(a, s.L + 0.01, step):
        s.box(m, max(x - w / 2, 0.0), min(x + w / 2, s.L), z0, z1, SEAM, o, 0.0, METAL)


def silo(m, d, A, z):
    """The tower of 51 m with the big poster on its east face, the lower bins beside it, the mill behind and the grey sheet
    hall along the road. Heights from the roofs of swissBUILDINGS3D."""
    g = 205.0
    T = ccw([(55.9, 55.8), (64.6, 58.3), (61.8, 67.9), (52.9, 65.3)])
    top, S = 256.5, sides(T)
    n, e, s_, w = (facing(T, q) for q in "NESW")
    slits = lambda s: [(rect(x, top - 1.5, 0.75, 0.9), "sl_f") for x in (1.4, s.L / 2, s.L - 1.4)]
    house(m, d, A, T, g - 3, top, CONCRETE, {i: slits(S[i]) for i in (n, e, s_, w)}, reveal=0.2)
    flat(m, T, top, 0.5, CONCRETE, (128, 126, 118))
    for i in (n, s_, w):
        _ribs(m, S[i], g, top - 2.2, S[i].L / 4)
    E = S[e]
    _ribs(m, E, g, top - 2.2, E.L)
    flat_sign(m, d, A, E, E.L / 2, 221.4, 9.1, 23.6, "sl_telo", 0.16, (40, 60, 70))
    letters3d(d, A, E, E.L * 0.55, 249.0, 4.6, 1.75, "sl_fiela", 0.16)
    flat_sign(m, d, A, E, 2.1, 217.6, 3.5, 1.5, "sl_mega", 0.12)
    sk.rail(m, d, [tuple(p + (np.mean(T, 0) - p) * 0.06) for p in [*T, T[0]]], top + 0.4, 1.1, (150, 152, 150), post=2.2)
    c = np.mean(T, 0)
    m.box(PLASTER, c[0] - 1.6, c[0] + 1.6, c[1] - 1.6, c[1] + 1.6, top, top + 2.4, pl(CONCRETE))
    for q, h in ((0.0, 6.4), (0.8, 4.6), (-3.2, 5.4)):
        tube(d, [(c[0] + q, c[1] + q * 0.3, top), (c[0] + q, c[1] + q * 0.3, top + h)], 0.07, (190, 192, 192))
    for q in (-0.35, 0.35):
        d.box(METAL, c[0] + q - 0.12, c[0] + q + 0.12, c[1] - 0.12, c[1] + 0.12, top + 4.2, top + 6.2, (226, 228, 228))
    # the lower bins on the west side
    L = ccw([(46.8, 53.0), (55.5, 55.6), (52.5, 65.4), (51.0, 69.4), (42.6, 66.7)])
    SL = sides(L)
    i = facing(L, "S")
    house(m, d, A, L, g - 3, 232.6, CONCRETE, {i: [(rect(2.2, 229.2, 1.5, 0.9), "sl_f"), (rect(5.4, 230.4, 1.5, 0.9), "sl_f")]})
    flat(m, L, 232.6, 0.4, CONCRETE, (128, 126, 118))
    for s in SL:
        if s.L > 6:
            _ribs(m, s, g, 231.8, s.L / max(2, round(s.L / 2.9)))
    # the mill behind: a band of windows under a thin roof
    M = ccw([(19.3, 44.9), (46.8, 53.0), (42.9, 66.9), (15.3, 58.7)])
    house(m, d, A, M, g - 3, 218.6, (190, 184, 168), {}, auto=lambda s, j: [q for zz in (208.0, 212.6, 216.2) for q in row(s.L, max(2, int(s.L / 3.4)), zz, 2.6, 1.3, "sl_b")])
    flat(m, M, 218.6, over=0.8, slab=0.35, edge=(150, 146, 136), roof=(134, 130, 122))
    # the hall of grey sheet along the road, on a low concrete wall
    H = ccw([(39.7, 33.2), (69.8, 41.9), (64.6, 58.3), (34.7, 49.7)])
    zh = 212.9
    for s in sides(H):
        s.wall(m, d, A, [(g - 3, 206.1, (186, 184, 176))], [])
        s.wall(m, d, A, [(206.1, zh, SHEET)], [], mat=METAL)
        for q in np.arange(206.25, zh - 0.1, 0.3):       # the corrugation, large enough to be seen from the road
            s.box(d, 0.0, s.L, q, q + 0.13, (184, 190, 194), 0.05, 0.0, METAL)
        s.box(d, -0.04, s.L + 0.04, zh - 0.12, zh + 0.12, (96, 102, 106), 0.08, 0.0, METAL)
    m.flat_roof(H, zh, (140, 142, 142), parapet=0.0)
    he = sides(H)[facing(H, "E")]
    flat_sign(m, d, A, he, 3.4, 206.7, 4.8, 2.5, "sl_auto", 0.14)
    # the green store at its end and the parts to the north
    G = ccw([(30.6, 49.0), (35.0, 50.3), (39.5, 34.7), (35.1, 33.6)])
    house(m, d, A, G, g - 3, 210.6, GREEN, {}, auto=lambda s, j: [])
    flat(m, G, 210.6, 0.2, GREEN, (90, 96, 92))
    N = ccw([(27.4, 61.3), (24.1, 71.7), (58.1, 81.5), (62.2, 67.7), (53.5, 65.4), (52.3, 69.5)])
    house(m, d, A, N, g - 3, 212.0, (196, 190, 174), {}, auto=lambda s, j: row(s.L, max(1, int(s.L / 5)), 208.0, 2.6, 1.3, "sl_b") if s.L > 6 else [])
    flat(m, N, 212.0, 0.3, (196, 190, 174), (134, 130, 122))
    # the pylon of the shop by the road
    u, v = 32.6, 31.4
    zp = z(u, v)
    m.box(PLASTER, u - 1.0, u + 1.0, v - 0.5, v + 0.5, zp - 0.4, zp + 0.9, pl((150, 146, 136)))
    s = k.Side((u + 0.05, v - 0.85), (u + 0.05, v + 0.85))
    bx(m, s, 0.0, 1.7, zp + 0.9, zp + 4.6, GREEN, 0.16, -0.16, METAL)
    disc = Point(0.85, zp + 5.9).buffer(1.25)
    for q, o in ((s, 0.18), (k.Side(s.b, s.a), 0.18)):
        q.panel(m, METAL, disc, (244, 246, 244), o)
        q.fill(d, A, "sl_disco", disc, o + 0.012)
        q.fill(d, A, "sl_shop", rect(0.85, zp + 1.5, 1.4, 2.6), o + 0.012)


def casa_bianca(m, d, A, z):
    """The white house at the foot of the silo: brick below, a dark hipped roof, three bare flagpoles."""
    P = ccw([(85.6, 48.6), (97.9, 52.3), (94.9, 62.9), (82.4, 59.1)])
    g = 205.0
    e, s_ = facing(P, "E"), facing(P, "S")
    S = sides(P)
    op = {s_: [*row(S[s_].L, 4, g + 3.9, 1.0, 1.25, "bi_f", 0.8), *row(S[s_].L, 3, g + 1.0, 1.0, 1.2, "bi_f", 1.4)],
          e: [*row(S[e].L, 2, g + 3.7, 1.5, 1.5, "bi_g"), (rect(S[e].L * 0.55, g + 0.1, 3.4, 2.4), "bi_v")]}
    house(m, d, A, P, g - 3, 211.6, (236, 236, 232), op, auto=lambda s, j: [q for f in (1.0, 3.9) for q in row(s.L, 3, g + f, 1.0, 1.25, "bi_f")],
          plinth=(g + 0.5, (170, 166, 156)))
    tile_roof(m, d, P, 211.5, 214.1, (92, 76, 66), over=1.1, kind="hip", trim=(110, 104, 96))
    s = S[e]
    s.box(m, S[e].L * 0.55 - 2.2, S[e].L * 0.55 + 2.2, g + 2.75, g + 2.9, (212, 212, 206), 1.3, 0.0)
    for q in range(4):
        u, v = 86.5 + 3.3 * q, 44.8 + 1.0 * q
        zz = z(u, v)
        tube(d, [(u, v, zz - 0.2), (u, v, zz + 8.4)], 0.045, (206, 210, 212))
    k.hedge(m, [(84.6, 47.0), (91.5, 49.0)], z, 1.3, np.random.default_rng(8), 0.9, (44, 66, 40))


def officina(m, d, A, z):
    """The long pebble-dashed building north of the junction: round windows above, the pizzeria's boards on the corner, the
    restaurant with its sun blinds on the east front."""
    lo, hi = 209.7, 211.8
    B = ccw([(114.6, 54.2), (156.0, 56.3), (155.2, 72.7), (113.8, 70.6)])
    W = ccw([(107.5, 53.9), (114.9, 54.25), (114.05, 70.7), (155.25, 72.8), (155.0, 76.8), (106.5, 74.4)])
    g = min(z(120, 52), z(152, 54), z(158, 60))
    S = sides(B)
    s_, e = facing(B, "S"), facing(B, "E")
    zw = hi - 2.05                                       # the middle of the round windows
    ob = lambda x, r=0.8: (Point(x, zw).buffer(r, quad_segs=5), "of_ob")
    L = S[s_].L
    op = {s_: [*[ob(2.4 + 3.55 * j) for j in range(11)],
               *[(rect(x, g + 0.95, 0.9, 1.7), "of_f") for x in (4.5, 7.2, 16.5, 18.0, 23.0, 24.6)],
               (rect(28.6, g + 0.05, 1.1, 2.25), "of_p"), (rect(31.5, g + 0.4, 1.5, 2.1), "of_v"), (rect(35.6, g + 0.3, 1.5, 2.2), "of_v"), (rect(12.0, g + 0.05, 1.1, 2.25), "of_p")],
          e: [*[ob(x, 0.95) for x in (2.6, 8.2, 13.8)], *row(S[e].L, 4, g + 0.1, 2.3, 2.4, "of_v", 1.0, S[e].L - 3.2), (rect(S[e].L - 1.9, g + 0.05, 1.3, 2.4), "of_p")]}
    rest = lambda s, j: [q for q in row(s.L, max(1, int(s.L / 4.2)), g + 1.1, 1.4, 1.5, "of_f")] if s.L > 6 else []
    house(m, d, A, B, g - 3, hi, PEBBLE, op, auto=rest, frame=((110, 104, 92), 0.07))
    tile_roof(m, d, B, hi, 213.2, (134, 128, 118), over=0.06, kind="gable", gable=PEBBLE, trim=(110, 84, 62))
    house(m, d, A, W, g - 3, lo, PEBBLE, {}, auto=lambda s, j: row(s.L, max(1, int(s.L / 5)), g + 1.1, 1.2, 1.5, "of_f") if s.L > 6 else [])
    flat(m, W, lo, 0.25, PEBBLE, (142, 138, 128))
    s = S[s_]
    s.box(d, 0.0, L, hi - 0.16, hi + 0.04, (110, 84, 62), 0.08, 0.0, METAL)
    for x in np.arange(4.2, L - 4, 7.1):                 # the joints between the panels
        s.box(d, x, x + 0.05, g, hi - 0.2, (128, 118, 98), 0.012, 0.0)
    # the corner: a lattice with the boards, the steel flue of the pizza oven
    x1 = L - 0.35
    for j in range(5):
        for x in (x1 - 2.6, x1):
            s.box(d, x - 0.03, x + 0.03, g + 2.9, hi + 0.3, (74, 72, 68), 0.42, 0.36, METAL)
        a, b = g + 5.2 + j * 0.4, g + 5.6 + j * 0.4
        d.tube(METAL, [d.F.W(*s.P(x1 - 2.6, a if j % 2 else b, 0.39)), d.F.W(*s.P(x1, b if j % 2 else a, 0.39))], 0.025, (74, 72, 68), 5)
    for j, c in enumerate(("of_celeste", "of_pizza", "of_fredo")):
        flat_sign(m, d, A, s, x1 - 1.3, g + 2.4 + 0.92 * j, 2.6, 0.88, c, 0.46)
    d.tube(METAL, [d.F.W(*s.P(L - 3.6, g + 2.3, 0.1)), d.F.W(*s.P(L - 3.6, g + 2.5, 0.5)), d.F.W(*s.P(L - 3.6, hi + 1.5, 0.5))], 0.17, (186, 190, 192), 10)
    d.tube(METAL, [d.F.W(*s.P(L - 3.6, hi + 1.5, 0.5)), d.F.W(*s.P(L - 3.6, hi + 1.8, 0.5))], 0.27, (60, 62, 64), 10)
    awning(d, s, 27.8, 29.4, g + 2.75, 0.8, 0.3, (112, 38, 34), 0.12)
    for x, zz in ((30.6, g + 3.0), (14.6, g + 3.1)):
        bx(m, s, x, x + 1.0, zz, zz + 1.1, (232, 232, 226), 0.5, 0.0, METAL)
    flat_sign(m, d, A, s, 9.4, g + 2.9, 3.2, 0.75, "of_banda", 0.1)
    flat_sign(m, d, A, s, 5.6, g + 2.4, 1.6, 1.3, "of_uffici", 0.1)
    # the restaurant
    s = S[e]
    for a in (0.9, 5.0, 9.1):
        awning(d, s, a, a + 3.9, g + 3.05, 2.2, 0.6, (206, 212, 218), 0.25)
    flat_sign(m, d, A, s, 6.6, g + 3.15, 4.6, 0.62, "of_ristorante", 0.12, (70, 62, 50))
    way = k.Way((157.6, 54.2), 268)
    k.billboard(m, d, A, 157.8, 53.9, z(157.8, 53.9), 285, "of_poster", 5.0, 2.3, 1.5)
    # the wire fence along the pavement
    F = [(100.5, 50.4), (112.0, 50.9), (124.0, 51.5), (136.0, 52.1), (148.0, 52.7)]
    pts = []
    for (u0, v0), (u1, v1) in zip(F[:-1], F[1:]):
        for t in np.arange(0, 1, 0.25):
            pts.append((u0 + (u1 - u0) * t, v0 + (v1 - v0) * t))
    pts.append(F[-1])
    P = [(u, v, z(u, v)) for u, v in pts]
    for p in P:
        tube(d, [(p[0], p[1], p[2] - 0.2), (p[0], p[1], p[2] + 1.35)], 0.032, (150, 152, 148))
    for h in (0.12, 0.5, 0.9, 1.3):
        tube(d, [(p[0], p[1], p[2] + h) for p in P], 0.008, (140, 142, 138), 4)
    del way


BUILDINGS = [
    ("Silo", [(15.3, 58.7), (19.3, 44.9), (30.8, 48.3), (35.1, 33.6), (39.7, 33.2), (69.8, 41.9), (62.2, 67.7), (58.1, 81.5), (65.8, 82.1), (65.9, 86.4), (57.0, 84.2), (24.1, 71.7), (26.8, 62.1)],
     200.0, 262.0, silo),
    ("CasaBianca", [(84.9, 47.2), (99.2, 51.6), (95.4, 64.2), (80.9, 59.8)], 200.0, 216.0, casa_bianca),
    ("Officina", [(107.4, 53.6), (156.2, 56.1), (155.2, 77.0), (106.2, 74.6)], 200.0, 215.0, officina),
]


# ------------------------------------------------------------------ pictures
def _telo(rng):
    """The poster on the silo: a snowy village under its mountains (drawn, a made-up valley)."""
    w, h = 460, 1190
    im = Image.new("RGB", (w, h), (92, 150, 206))
    q = ImageDraw.Draw(im)
    q.rectangle([0, 0, w, 170], fill=(58, 122, 188))
    q.text((22, 24), "Vivi l'inverno\na San Bernardo", font=font(INTER_B, 54), fill="white", spacing=12)
    for base, amp, c in ((430, 150, (226, 234, 242)), (520, 100, (176, 192, 208)), (610, 70, (92, 112, 118))):
        x = np.linspace(0, w, 24)
        y = base - amp * np.abs(np.sin(x / 61 + base)) - rng.uniform(0, 26, 24)
        q.polygon([(0, h), *zip(x, y), (w, h)], fill=c)
    q.rectangle([0, 640, w, h], fill=(228, 234, 240))
    for _ in range(150):                                 # roofs and firs
        x, y = rng.uniform(0, w), rng.uniform(640, 850)
        s = 9 + (y - 640) * 0.09
        if rng.random() < 0.55:
            q.polygon([(x, y - s), (x + s, y), (x - s, y)], fill=(250, 250, 252))
            q.rectangle([x - s * 0.75, y, x + s * 0.75, y + s * 0.8], fill=((120, 84, 58), (170, 150, 128), (196, 178, 150))[int(rng.integers(3))])
        else:
            q.polygon([(x, y - 2 * s), (x + s * 0.6, y + s * 0.6), (x - s * 0.6, y + s * 0.6)], fill=(52, 78, 70))
    q.rectangle([0, 870, w, h], fill=(44, 66, 78))
    q.text((w / 2, 912), "I nuovi appartamenti in vendita su", font=font(INTER_B, 22), fill="white", anchor="mm")
    q.text((w / 2, 944), "sanbernardo.example", font=font(INTER_B, 22), fill="white", anchor="mm")
    q.line([(110, 1052), (180, 1010), (222, 1034), (262, 1002), (352, 1052)], fill="white", width=6, joint="curve")
    q.text((w / 2, 1088), "SAN BERNARDO", font=font(INTER_B, 48), fill="white", anchor="mm")
    q.text((w - 40, 1132), "SWISS ALPS", font=font(INTER_B, 20), fill="white", anchor="rm")
    return im


def textures():
    rng = np.random.default_rng(2614)
    A = ck.dr.Atlas(2048)
    A.put("sl_telo", _telo(rng))
    green = (22, 120, 72)
    A.put("sl_fiela", testo("fiela", 240, 92, (0, 0, 0, 0), green, 84, INTER_BL))
    A.put("sl_mega", testo("Primafiela\nMEGAPOSTER", 250, 108, (28, 28, 30), (240, 240, 238), 38))
    A.put("sl_auto", poster(rng, (232, 190, 30), "La nuova Zippa", "Provala in garage", (40, 40, 44)))
    A.put("sl_disco", testo("fiela", 240, 240, (246, 248, 246), green, 88, INTER_BL))
    A.put("sl_shop", testo("shop\n>>", 140, 260, (246, 190, 40), green, 46))
    A.put("sl_f", finestra(80, 60, rng, (110, 108, 100), 1, base=(40, 46, 52)))
    A.put("sl_b", finestra(200, 100, rng, (120, 116, 106), 3, base=(52, 62, 70)))
    A.put("bi_f", finestra(100, 125, rng, (240, 240, 236), 2, curtain=0.1))
    A.put("bi_g", finestra(150, 150, rng, (150, 152, 152), 2, curtain=0.0))
    A.put("bi_v", vetrina(240, 170, rng, (226, 228, 228), 4))
    A.put("of_ob", finestra(170, 170, rng, (52, 46, 42), 2, base=(66, 82, 94), sky=60))
    A.put("of_f", finestra(100, 150, rng, (70, 58, 48), 1, blind=0.0, base=(44, 48, 52)))
    A.put("of_p", vetrina(110, 230, rng, (92, 40, 36), 1))
    A.put("of_v", vetrina(200, 220, rng, (60, 52, 46), 2, posters=[((0.1, 0.12, 0.45, 0.5), (190, 60, 50))]))
    A.put("of_fredo", testo("FREDDO\nCibi & Delizie", 300, 100, (232, 238, 244), (40, 70, 140), 40))
    A.put("of_pizza", testo("PIZZA da asporto", 300, 100, (244, 242, 236), (186, 40, 36), 32))
    A.put("of_celeste", testo("CELESTINO\npollo alla brace", 300, 100, (250, 250, 248), (200, 70, 30), 32))
    A.put("of_banda", testo("FERRAMENTA TUTTOFARE", 330, 78, (120, 40, 34), (244, 236, 220), 25))
    A.put("of_uffici", testo("Affittasi\nuffici e depositi", 170, 138, (236, 242, 248), (30, 80, 150), 20))
    A.put("of_ristorante", testo("RISTORANTE  BINARIO 3", 460, 64, (78, 68, 52), (240, 226, 188), 32))
    A.put("of_poster", poster(rng, (214, 120, 90), "Test drive?", "Chiama il garage", (250, 250, 250)))
    return k.files_of(A, rng), A
