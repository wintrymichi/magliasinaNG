"""Cadenazzo by hand, east part: from the car showroom to the Al Ponte junction and the blocks after it (cadenazzo.py).
Every company name is a parody."""
import cadenazzo_kit as k
import case_kit as ck
import numpy as np
import stazioni_kit as sk
from cadenazzo_centro import lane_cells
from cadenazzo_kit import (
    CUT,
    INTER_B,
    METAL,
    PLASTER,
    Side,
    awning,
    bx,
    ccw,
    chimney,
    facing,
    finestra,
    flat,
    flat_sign,
    font,
    house,
    pl,
    rect,
    row,
    sides,
    testo,
    tile_roof,
    vetrina,
)
from case_kit import INTER_BL
from stazioni_kit import WHITE
from cadenazzo_ovest import comuni, poster, totem
from PIL import Image, ImageDraw
from shapely.geometry import box


def casa_vecchia(m, d, A, z):
    """The old house in grey plaster with three chimneys, a tall hedge to its west."""
    P = [(761.3, 20.5), (764.1, -1.0), (772.0, 0.1), (769.2, 21.1)]
    g = z(765, 22.4)
    grey = (176, 172, 164)
    win = lambda L, n: [*row(L, n, g + 0.95, 0.95, 1.35, ["pe_a", "pe_b"]), *row(L, n, g + 3.75, 0.95, 1.35, ["pe_b", "pe_a", "pe_a"])]
    house(m, d, A, P, g - 3.5, g + 5.9, grey, {}, auto=lambda s, j: win(s.L, max(2, int(s.L / 3.4))), plinth=(g + 0.6, (128, 122, 114)))
    tile_roof(m, d, P, g + 5.9, g + 8.0, (124, 92, 74), over=0.65, gable=grey, trim=(104, 80, 62))
    for u, v in ((765.5, 16.0), (767.6, 8.5), (768.6, 2.6)):
        chimney(m, u, v, g + 6.8, g + 9.2, 0.6, (170, 160, 148))
    rng = np.random.default_rng(87)
    k.hedge(m, [(748.4, 19.9), (757.6, 19.6)], z, 2.5, rng, 1.2, (50, 80, 42))
    s = Side((790.0, 19.0), (778.0, 19.4))
    zz = z(784, 19)
    for x in (0.05, 3.0, 6.0, 9.0, 11.9):
        m.tube(METAL, [m.F.W(*s.P(x, zz - 0.3)), m.F.W(*s.P(x, zz + 1.9))], 0.03, (150, 154, 156), 5)
    s.fill(d, A, "bauland", box(2.0, zz + 0.7, 10.0, zz + 1.8), 0.04)
    Side(s.b, s.a).panel(d, METAL, box(2.0, zz + 0.7, 10.0, zz + 1.8), (222, 218, 210), -0.03)
    k.hedge(m, [(777.0, 18.3), (791.0, 17.9)], z, 1.5, rng, 1.0, (66, 92, 48))


def garage(m, d, A, z):
    """The dark grey office building with ribbon windows, louvres over the ground floor, dark shop windows."""
    P = [(807.0, 12.0), (809.5, -3.4), (825.2, -0.7), (823.4, 15.0)]
    g = z(815, 17.2)
    dark = (84, 86, 90)
    n, h = 3, 3.35
    zt = g + n * h + 0.9
    i = facing(P, "N")
    L = sides(P)[i].L
    op = {}
    for j, s in enumerate(sides(P)):
        k_ = max(1, int(s.L / 2.6))
        w = (s.L - 1.2) / k_
        op[j] = [*[(rect(0.6 + (q + 0.5) * w, g + 0.08, w - 0.14, 2.75), "vet_scura") for q in range(k_)],
                 *[(rect(0.6 + (q + 0.5) * w, g + h * f + 1.15, w - 0.05, 1.55), f"ribbon{(q + f) % 3}") for f in (1, 2) for q in range(k_)]]
    S = house(m, d, A, P, g - 4.0, zt, dark, op, reveal=0.12)
    for s in S:
        for q in range(4):
            s.box(m, -0.05, s.L + 0.05, g + 2.95 + 0.2 * q, g + 3.07 + 0.2 * q, (150, 154, 158), 0.22, 0.06, METAL)
        s.box(d, 0, s.L, zt - 0.12, zt + 0.03, (150, 154, 158), 0.06, 0.0, METAL)
    flat(m, P, zt, 0.35, dark)
    m.box(METAL, 813, 818, 3, 8, zt, zt + 1.6, (150, 154, 158), skip=("-z",))
    flat_sign(m, d, A, S[i], L * 0.3, g + 3.92, 6.2, 0.78, "riccio", 0.26, (30, 32, 36))
    flat_sign(m, d, A, S[i], L * 0.76, g + 3.92, 5.0, 0.78, "aliprandin", 0.26, (240, 240, 238))
    flat_sign(m, d, A, S[i], L * 0.5, g + 6.15, 8.4, 0.9, "affittasi", 0.1, (248, 248, 246))
    # the wing behind, along the stream
    Q = [(826.2, 0.8), (829.9, -23.6), (836.4, -22.6), (832.2, 6.6), (829.0, 6.2), (829.4, 1.4)]
    house(m, d, A, Q, g - 4.0, g + 6.8, (150, 150, 148), {}, auto=lambda s, j: [*row(s.L, max(1, int(s.L / 3.6)), g + 1.0, 1.6, 1.4, "gi_a"), *row(s.L, max(1, int(s.L / 3.6)), g + 4.1, 1.6, 1.4, "gi_c")])
    flat(m, Q, g + 6.8, 0.3, (150, 150, 148))
    totem(m, d, A, 801.6, 18.0, z(801.6, 18.0), 1.5, 5.0, "nissin", (28, 30, 34), foot=0.2)
    for j, (u, c) in enumerate(((796.4, (200, 204, 208)), (793.2, (160, 30, 34)), (811.0, (40, 44, 50)), (816.6, (226, 228, 230)))):
        v = 12.0 if j < 2 else 18.4
        k.car(m, d, A, u, v, z(u, v), 5 if j < 2 else 92, c)


def blocco_beige(m, d, A, z):
    """The beige-grey block of four storeys: small windows to the west, wide grey ones to the road; the hoarding on its wall."""
    P = sk.box_outline(884.0, 901.0, 0.8, 12.2)
    g = z(892, 13.4)
    n, h = 4, 2.85
    zt = g + n * h + 0.6
    i, iw = facing(P, "N"), facing(P, "W")
    op = {i: [q for f in range(n) for q in row(17, 4, g + h * f + 0.9, 2.3, 1.45, ["gr_a", "gr_b", "gr_a"][f % 2:])],
          iw: [q for f in range(n) for q in ((rect(3.2, g + h * f + 1.1, 0.8, 1.0), "gr_s"), (rect(8.4, g + h * f + 1.1, 0.8, 1.0), "gr_s"))]}
    S = house(m, d, A, P, g - 3.5, zt, (206, 200, 186), op, auto=lambda s, j: [q for f in range(n) for q in row(s.L, max(2, int(s.L / 4)), g + h * f + 0.95, 1.5, 1.4, ["gr_a", "gr_b"])], plinth=(g + 0.5, (140, 134, 126)))
    for s in S:
        for f in range(1, n):
            s.box(d, 0, s.L, g + h * f - 0.05, g + h * f + 0.05, pl((188, 182, 170)), 0.025)
    flat(m, P, zt, 0.4, (196, 190, 178))
    # stone wall with the white hoarding along the pavement
    s = Side((906.0, 16.2), (874.0, 17.2))
    for j in range(8):
        x0, x1 = 4.0 * j, 4.0 * j + 4.0
        zz = z(*s.uv(x0 + 2, 0.4))
        bx(m, s, x0, x1, zz - 0.6, zz + 0.75, (146, 140, 130), 0.2, -0.2, "mp_kit_sasso")
        bx(m, s, x0 + 0.02, x1 - 0.02, zz + 0.75, zz + 2.55, (240, 241, 240), 0.05, -0.05)
        if j in (1, 4, 6):
            s.fill(d, A, ["maffiedil", "azd"][j % 2], box(x0 + 0.3, zz + 1.1, x1 - 0.3, zz + 2.2), 0.065)


def centro_al_ponte(m, d, A, z):
    """CENTRO AL PONTE: beige, three storeys, rows of red-framed windows, the red letters on the roof, the shop fronts."""
    P = [(865.4, 48.8), (934.6, 41.7), (936.0, 61.0), (916.6, 63.0), (909.8, 63.8), (893.8, 65.4), (887.4, 65.9), (867.8, 67.9)]
    P = ccw(P)
    g = z(885, 44.6)
    n, h = 3, 3.3
    zt = g + n * h + 0.5
    beige, red = (224, 206, 170), (186, 34, 36)
    i = facing(P, "S")
    L = sides(P)[i].L
    j0, j1 = 30.2, 34.6                                    # the glass joint with the stairs
    xs = [x for x in np.arange(2.2, L - 1, 3.05) if not j0 - 1.4 < x < j1 + 1.4]
    shop = [(rect(x, g + 0.1, 2.7, 2.6), ["vet_scura", "fa_sud", "vet_scura"][q % 3]) for q, x in enumerate(xs)]
    up = [(rect(x, g + h * f + 0.75, 1.75, 1.75), ["rosso_a", "rosso_b", "rosso_a"][(q + f) % 3]) for f in (1, 2) for q, x in enumerate(xs)]
    op = {i: [*shop, *up, (box(j0, g + 0.1, j1, zt - 0.6), "scala")]}
    win = lambda s: [*row(s.L, max(1, int(s.L / 3.4)), g + 0.7, 1.75, 1.75, "rosso_a"), *[q for f in (1, 2) for q in row(s.L, max(1, int(s.L / 3.4)), g + h * f + 0.75, 1.75, 1.75, ["rosso_a", "rosso_b"])]]
    S = house(m, d, A, P, g - 4.0, zt, beige, op, auto=lambda s, j: win(s), plinth=(g + 0.1, (140, 130, 118)))
    for j, s in enumerate(S):
        for o, c in op.get(j) or (win(s) if s.L > 3 else []):
            if c.startswith("rosso"):
                a, zz, b, ze = o.bounds
                for x0, x1, z0, z1 in ((a - 0.12, b + 0.12, ze, ze + 0.12), (a - 0.12, b + 0.12, zz - 0.12, zz), (a - 0.12, a, zz, ze), (b, b + 0.12, zz, ze)):
                    s.box(d, x0, x1, z0, z1, red, 0.07, 0.0, METAL)
        s.box(d, 0, s.L, g + h - 0.02, g + h + 0.2, pl((240, 228, 200)), 0.06)
        s.box(d, -0.05, s.L + 0.05, zt - 0.3, zt + 0.02, red, 0.12, 0.0, METAL)
    flat(m, P, zt, 0.5, beige, roof=(148, 144, 136))
    s = S[i]
    s.fill(d, A, "giallo_banner", box(j0 + 0.7, g + 4.2, j1 - 0.7, g + 8.6), -0.05)
    for a, b, cell, c in ((0.6, 9.9, "braceria", (232, 118, 34)), (10.3, 19.0, "griessen", (240, 240, 236)), (19.4, 28.4, "ponte_shop", (232, 118, 34)), (36.4, 46.0, "ponte_shop", (240, 240, 236)),
                          (46.6, 56.0, "griessen", (232, 118, 34)), (56.6, 68.0, "braceria", (240, 240, 236))):
        s.box(m, a, b, g + 2.78, g + 3.24, c, 0.6, 0.0, METAL)
        s.fill(d, A, cell, box((a + b) / 2 - 3.6, g + 2.8, (a + b) / 2 + 3.6, g + 3.22), 0.615)
        awning(d, s, a + 0.2, b - 0.2, g + 2.74, 1.5, 0.45, c, 0.18)
    # the letters on the roof on their frame, for the road from both sides
    way = s
    W = 0.95 * 15
    zl = zt + 0.95
    way.fill(d, A, "ponte_lettere", box(5.0, zl, 5.0 + W, zl + 1.35), -0.6, CUT)
    Side(way.b, way.a).fill(d, A, "ponte_lettere_r", box(way.L - 5.0 - W, zl, way.L - 5.0, zl + 1.35), 0.68, CUT)
    for x in np.arange(5.2, 5.0 + W, 2.3):
        way.box(m, x - 0.04, x + 0.04, zt, zl + 1.2, (120, 122, 124), -0.66, -0.74, METAL)
    way.box(m, 5.0, 5.0 + W, zl - 0.08, zl, (120, 122, 124), -0.6, -0.7, METAL)
    # the red triangle of the building chemist
    p = way.uv(24.5, -2.0)
    for e in ((1.0, 0.0), (0.0, 1.0)):
        q = np.array(e)
        r = Side(p - q * 1.5, p + q * 1.5)
        for t in (r, Side(r.b, r.a)):
            t.fill(d, A, "siga", box(0, zt + 0.5, 3.0, zt + 3.1), 0.02, CUT)
    m.tube(METAL, [m.F.W(*p, zt), m.F.W(*p, zt + 3.2)], 0.06, (120, 122, 124), 6)
    # flags, hedge, bins, tables
    for u, c in ((862.6, ((200, 26, 34), (250, 250, 250), (200, 26, 34))), (864.6, ((30, 70, 150), (30, 70, 150), (206, 30, 36))), (866.6, ((250, 206, 34), (32, 120, 62), (250, 206, 34)))):
        k.flag(m, d, u, 42.8, z(u, 42.8), 7.6, c)
    rng = np.random.default_rng(99)
    k.hedge(m, [(868.0, 38.6), (900.0, 35.6), (932.0, 33.0)], z, 1.05, rng, 0.9, (58, 92, 44))
    k.bins(m, 938.4, 42.0, z(939, 42), n=3)
    for u, c in ((872.0, (200, 204, 208)), (881.0, (30, 60, 120)), (886.0, (38, 40, 44)), (904.0, (178, 30, 32)), (912.5, (236, 238, 240)), (921.0, (90, 96, 102))):
        v = 47.8 - (u - 865.4) * 0.1026 - 5.2
        k.car(m, d, A, u, v, z(u, v), 354 if int(u) % 2 else 174, c)


def rimessa(m, d, A, z):
    """The dark wooden shed with the corrugated roof, and the control cabin on its legs."""
    P = sk.box_outline(770.4, 796.0, 47.8, 62.4)
    g = z(783, 46.4)
    S = house(m, d, A, P, g - 4.0, g + 4.6, (92, 72, 56), {facing(P, "S"): [(rect(6.0, g + 0.05, 4.2, 3.6), "legno_porta"), (rect(18.6, g + 0.05, 4.2, 3.6), "legno_porta"), (rect(12.4, g + 1.6, 2.0, 1.2), "gr_s")]},
              auto=lambda s, j: row(s.L, 3, g + 1.8, 1.8, 1.1, "gr_s"))
    for s in S:
        for x in np.arange(0.2, s.L, 0.42):
            s.box(d, x - 0.02, x + 0.02, g - 0.5, g + 4.6, pl((66, 52, 42)), 0.02)
    W, L, D = tile_roof(m, d, P, g + 4.6, g + 7.2, (150, 152, 152), over=0.9, gable=(92, 72, 56), trim=(110, 112, 112))
    # the signal cabin of the railway
    u, v = 742.0, 53.0
    zz = z(u, v)
    for a in (-1.6, 1.6):
        for b in (-1.6, 1.6):
            m.box(METAL, u + a - 0.12, u + a + 0.12, v + b - 0.12, v + b + 0.12, zz - 0.4, zz + 5.0, (104, 122, 138), skip=("-z",))
    Q = sk.box_outline(u - 2.6, u + 2.6, v - 2.6, v + 2.6)
    house(m, d, A, Q, zz + 5.0, zz + 8.2, (112, 134, 152), {j: row(5.2, 3, zz + 6.1, 1.5, 1.3, "gr_s") for j in range(4)})
    m.poly_flat(PLASTER, Q, zz + 5.0, False, pl((112, 134, 152)))
    flat(m, Q, zz + 8.2, over=0.5, slab=0.22, edge=(86, 96, 106))


BUILDINGS = [
    ("Vecchia", [(760.4, 21.2), (763.4, -1.8), (772.9, -0.4), (770.0, 22.0)], 203.0, 219.5, casa_vecchia),
    ("Garage", [(806.2, 12.6), (808.9, -4.2), (825.8, -1.2), (829.4, -24.4), (837.4, -23.2), (832.8, 7.6), (827.8, 7.0), (824.2, 15.9)], 204.0, 225.5, garage),
    ("Blocco", [(881.8, 0.2), (902.0, 0.2), (902.0, 13.4), (881.8, 13.4)], 205.0, 225.5, blocco_beige),
    ("CentroPonte", [(864.6, 48.2), (935.2, 40.9), (937.0, 61.8), (917.0, 63.8), (916.6, 59.5), (910.4, 64.6), (893.2, 66.2), (887.9, 66.8), (867.2, 68.8)], 204.0, 226.0, centro_al_ponte),
    ("Rimessa", [(769.8, 47.0), (796.4, 47.0), (796.4, 63.2), (769.8, 63.2)], 202.0, 217.0, rimessa),
]


def textures():
    rng = np.random.default_rng(2613)
    A = ck.dr.Atlas(4096)
    k.segnali(A)
    comuni(A, rng)
    lane_cells(A)
    grey = (128, 130, 132)
    A.put("gr_a", finestra(230, 145, rng, grey, 2, blind=0.25, blind_col=(196, 196, 190)))
    A.put("gr_b", finestra(230, 145, rng, grey, 2, blind=0.75, blind_col=(196, 196, 190)))
    A.put("gr_s", finestra(90, 105, rng, grey, 1))
    for j in range(3):
        A.put(f"ribbon{j}", finestra(250, 155, rng, (40, 42, 46), 2, blind=(0.0, 0.35, 0.15)[j], blind_col=(150, 152, 152), base=(44, 54, 64), sky=50))
    red = (186, 34, 36)
    A.put("rosso_a", finestra(175, 175, rng, red, 2, blind=0.0, curtain=0.16))
    A.put("rosso_b", finestra(175, 175, rng, red, 2, blind=0.5, blind_col=(226, 222, 210)))
    A.put("fa_sud", vetrina(270, 260, rng, (190, 60, 40), 2, posters=(((0.08, 0.4, 0.44, 0.9), (232, 118, 34)),)))
    im = Image.new("RGBA", (300, 700), (40, 46, 54, 255))
    im.paste(ck.glass(300, 700, rng, base=(46, 58, 70), sky=60), (0, 0))
    q = ImageDraw.Draw(im)
    for x in (0, 100, 200, 296):
        q.rectangle([x, 0, x + 4, 700], fill=(26, 28, 32))
    for y in range(0, 700, 88):
        q.rectangle([0, y, 300, y + 5], fill=(26, 28, 32))
    A.put("scala", im)
    A.put("giallo_banner", testo("AFFITTASI\nNEGOZI\nUFFICI", 260, 380, (250, 208, 34, 255), (24, 24, 26), 44, INTER_BL))
    A.put("ponte_lettere", testo("CENTRO AL PONTE", 1500, 142, (206, 30, 36, 0), (206, 30, 36, 255), 150, INTER_BL))
    im = A.im.crop(_cellbox(A, "ponte_lettere")).transpose(Image.FLIP_LEFT_RIGHT)
    A.put("ponte_lettere_r", im)
    A.put("braceria", testo("BRACERIA PIZZERIA AL PONTINO", 1080, 64, (0, 0, 0, 255), (250, 214, 120), 50, INTER_BL))
    A.put("griessen", testo("GRIESSEN  tende e avvolgibili", 1080, 64, (246, 246, 242, 255), (196, 30, 36), 46))
    A.put("ponte_shop", testo("MODA  ·  CASA  ·  SPORT", 1080, 64, (246, 246, 242, 255), (40, 60, 120), 46))
    im = Image.new("RGBA", (300, 260), (0, 0, 0, 0))
    q = ImageDraw.Draw(im)
    q.polygon([(150, 4), (296, 256), (4, 256)], fill=(214, 26, 34, 255))
    q.polygon([(150, 34), (270, 240), (30, 240)], outline=(250, 206, 34), width=9)
    q.text((150, 196), "Siga", font=font(INTER_BL, 70), fill=(250, 206, 34), anchor="mm")
    A.put("siga", im)
    A.put("riccio", testo("GARAGE RICCIO", 760, 96, (30, 32, 36, 255), WHITE, 72, INTER_BL))
    A.put("aliprandin", testo("ALIPRANDIN", 620, 96, (240, 240, 238, 255), (30, 80, 150), 74, INTER_BL))
    A.put("affittasi", testo("AFFITTASI DA SUBITO  ·  uffici 120-480 m²", 1100, 118, (248, 248, 246, 255), (206, 30, 36), 48))
    im = Image.new("RGBA", (300, 1000), (28, 30, 34, 255))
    q = ImageDraw.Draw(im)
    q.ellipse([50, 60, 250, 260], outline=(220, 224, 228), width=14)
    q.rectangle([24, 134, 276, 188], fill=(28, 30, 34), outline=(220, 224, 228), width=6)
    q.text((150, 161), "NISSIN", font=font(INTER_BL, 48), fill=(220, 224, 228), anchor="mm")
    q.text((150, 880), "Garage\nRiccio", font=font(INTER_B, 52), fill=WHITE, anchor="mm", align="center")
    A.put("nissin", im)
    A.put("bauland", testo("BAULANDIA  ·  si vende terreno edificabile", 1120, 154, (236, 118, 34, 255), WHITE, 50, INTER_BL))
    A.put("maffiedil", testo("maffiedil", 480, 154, (240, 241, 240, 255), (206, 30, 36), 96, INTER_BL))
    A.put("azd", testo("AZD\ncostruzioni", 480, 154, (240, 241, 240, 255), (24, 74, 150), 62, INTER_BL))
    im = Image.new("RGBA", (420, 360), (82, 62, 48, 255))
    q = ImageDraw.Draw(im)
    for x in range(0, 420, 26):
        q.line([(x, 0), (x, 360)], fill=(56, 42, 32), width=3)
    q.line([(210, 0), (210, 360)], fill=(30, 24, 20), width=6)
    for x0 in (4, 214):
        q.rectangle([x0, 4, x0 + 202, 356], outline=(52, 40, 30), width=10)
        q.line([(x0, 356), (x0 + 202, 4)], fill=(60, 46, 36), width=12)
    A.put("legno_porta", im)
    A.put("poster_c", poster(rng, (30, 120, 84), "Mercato coperto", "OGNI SABATO", (250, 206, 30)))
    return k.files_of(A, rng), A


def _cellbox(A, n):
    u0, v0, u1, v1 = A.cells[n]
    return (round(u0 * A.S), round((1 - v1) * A.S), round(u1 * A.S), round((1 - v0) * A.S))
