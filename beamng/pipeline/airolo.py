"""Airolo by hand (2026-12-26, michi: "vai tutti", number 5 of the list), two FINISH steps: "airolo", the village
(airolo_paese.py), and "airolo_portale", the south portal of the Gotthard road tunnel (airolo_portale.py), after "tunnels":
it is fitted to the two mouths it finds in the level. Zone ti_m3_7; nothing elsewhere, nothing on a level that has them."""
import os
import sys

import airolo_kit as ak
import airolo_portale as ap
import cadenazzo_kit as cz
import case_kit as ck
import gottardo_kit as gk
import luoghi
import numpy as np
import stazioni_kit as sk
from airolo_dintorni import DINTORNI
from case_kit import INTER_B, SERIF
from config import LEVEL_NAME
from da_renato import Atlas
from facciate import panel_door
from PIL import Image, ImageDraw, ImageFilter

GROUP, PORTALE = "airolo", "airolo_portale"


def dots(text, w, h, col, size):
    """A text of lamps on a black panel."""
    im = Image.new("RGBA", (w, h), (16, 17, 18, 255))
    d = ImageDraw.Draw(im)
    d.ellipse([10, 10, w - 11, h - 11], outline=(255, 44, 36), width=13)
    d.text((w / 2, h / 2), text, font=cz.font(INTER_B, size), fill=col, anchor="mm")
    return im


def textures_portale():
    rng = np.random.default_rng(16942)
    A = Atlas(2048)
    A.put("nome", cz.testo("Galleria del San Gottardo\n16 942 m", 612, 180, (236, 236, 232, 255), (20, 20, 22, 255), 46, INTER_B, border=(20, 20, 22, 255)))
    im = Image.new("RGBA", (220, 220), (236, 236, 232, 255))      # the distance between lorries
    d = ImageDraw.Draw(im)
    d.ellipse([0, 0, 219, 219], fill=(206, 28, 34))
    d.ellipse([24, 24, 195, 195], fill=(240, 240, 236))
    d.text((110, 66), "150 m", font=cz.font(INTER_B, 38), fill=(16, 16, 18), anchor="mm")
    for x0, x1, cab in ((30, 88, 88), (132, 190, 132)):
        d.rectangle([x0, 98, x1, 130], fill=(16, 16, 18))
        d.rectangle([cab - 2, 104, cab + 10, 130] if cab == 88 else [cab - 14, 104, cab, 130], fill=(16, 16, 18))
        for x in (x0 + 12, x1 - 8):
            d.ellipse([x - 7, 126, x + 7, 140], fill=(16, 16, 18))
    A.put("dist150", im)
    A.put("led80", dots("80", 180, 180, (250, 250, 240), 78))
    for k, c in (("luce_r", ap.RED), ("luce_v", ap.GREEN)):
        im = Image.new("RGBA", (64, 64), (*c, 255))
        ImageDraw.Draw(im).ellipse([18, 18, 46, 46], fill=tuple(min(255, q + 70) for q in c))
        A.put(k, im)
    A.put("guardiola", cz.finestra(150, 150, rng, frame=(222, 222, 216), leaves=2, base=(60, 70, 78)))
    g = Image.new("RGBA", (256, 128), (74, 76, 74, 255))          # the grille of an air shaft
    d = ImageDraw.Draw(g)
    for y in range(0, 128, 10):
        d.rectangle([0, y, 256, y + 4], fill=(38, 40, 40))
    for x in (0, 84, 168, 250):
        d.rectangle([x, 0, x + 5, 128], fill=(96, 98, 94))
    A.put("griglia", g)
    A.put("cancello", cz.finestra(260, 260, rng, frame=(92, 100, 96), leaves=4, blind=1.0, blind_col=(112, 122, 116)))
    A.put("porta_t", cz.finestra(110, 220, rng, frame=(92, 100, 96), leaves=1, blind=1.0, blind_col=(120, 128, 122)))
    im = Image.new("RGBA", (160, 230), (52, 54, 50, 255))         # Saint Barbara behind her pane
    d = ImageDraw.Draw(im)
    d.polygon([(66, 74), (94, 74), (108, 212), (54, 212)], fill=(112, 44, 42))
    d.polygon([(70, 90), (92, 90), (98, 150), (66, 212), (58, 212)], fill=(188, 172, 140))
    d.ellipse([70, 44, 90, 74], fill=(206, 168, 136))
    d.polygon([(68, 50), (92, 50), (90, 40), (84, 46), (80, 36), (76, 46), (70, 40)], fill=(206, 164, 74))
    for x in (0, 53, 106, 156):
        d.rectangle([x, 0, x + 3, 230], fill=(76, 78, 74))
    for y in (0, 76, 152, 226):
        d.rectangle([0, y, 160, y + 3], fill=(76, 78, 74))
    A.put("barbara", im)
    A.put("ins_barbara", cz.testo("SANTA BARBARA", 260, 60, (226, 208, 164, 255), (62, 96, 124, 255), 28, INTER_B))
    A.put("anni", cz.testo("1969 - 1980", 200, 48, (226, 208, 164, 255), (52, 44, 38, 255), 30, INTER_B))
    A.put("lapide", cz.testo("TRAFORO DEL SAN GOTTARDO\n1970   IN MEMORIA   1980\n\nAI LAVORATORI CADUTI\nNELLA COSTRUZIONE\nDELLA GALLERIA", 420, 410, (30, 32, 36, 255), (196, 198, 200, 255), 25, SERIF))
    A.put("zorzi", cz.testo("FRANCO ZORZI\nMAGISTRATO\n1923 - 1964", 220, 210, (56, 52, 50, 255), (176, 170, 160, 255), 25, INTER_B))
    f = gk.files_of(A, rng)
    f["beton"] = ap.beton(rng)
    return f, A


def picture_vela(w=640, h=500):
    """The relief from afar: the bearers with their lamps, the dead man on the litter, dark bronze."""
    rng = np.random.default_rng(1882)
    im = Image.new("RGB", (w, h), (58, 58, 60))
    d = ImageDraw.Draw(im)
    for _ in range(260):
        x, y, r = rng.integers(0, w), rng.integers(0, h), rng.integers(6, 34)
        c = int(rng.integers(44, 74))
        d.ellipse([x - r, y - r * 0.6, x + r, y + r * 0.6], fill=(c, c, c + 2))
    d.rectangle([0, h * 0.86, w, h], fill=(70, 70, 72))

    def man(x, y, s, lean, col, hat=True):
        lo, hi = tuple(int(c * 0.6) for c in col), tuple(min(255, int(c * 1.35)) for c in col)
        for q, c in ((-0.12, lo), (0.12, col)):                   # legs
            d.line([(x + lean * s * 0.2, y - s * 0.45), (x + q * s, y - s * 0.22), (x + (q * 1.3 - lean * 0.2) * s, y)], fill=c, width=int(s * 0.12), joint="curve")
        d.polygon([(x - 0.15 * s, y - 0.4 * s), (x + 0.15 * s, y - 0.4 * s), (x + (0.17 + lean) * s, y - 0.8 * s), (x + (lean - 0.15) * s, y - 0.82 * s)], fill=col)
        d.line([(x + (lean - 0.1) * s, y - 0.8 * s), (x - 0.12 * s, y - 0.42 * s)], fill=hi, width=4)
        d.line([(x + (lean + 0.1) * s, y - 0.75 * s), (x + (lean + 0.2) * s, y - 0.55 * s), (x + (lean + 0.34) * s, y - 0.47 * s)], fill=hi, width=int(s * 0.07), joint="curve")
        hx, hy = x + lean * 1.25 * s, y - 0.9 * s
        d.ellipse([hx - 0.065 * s, hy - 0.08 * s, hx + 0.065 * s, hy + 0.08 * s], fill=hi)
        d.ellipse([hx - 0.12 * s, hy - 0.09 * s, hx + 0.12 * s, hy - 0.03 * s], fill=lo)
    y = h * 0.93
    man(w * 0.16, y, h * 0.8, 0.16, (92, 92, 94))
    d.polygon([(w * 0.24, h * 0.52), (w * 0.36, h * 0.40), (w * 0.62, h * 0.44), (w * 0.66, h * 0.56), (w * 0.58, h * 0.72), (w * 0.4, h * 0.8), (w * 0.28, h * 0.7)], fill=(104, 104, 106))
    for i in range(9):                                            # the folds of the cloth
        x = w * (0.28 + 0.04 * i)
        d.line([(x, h * 0.48), (x + 10, h * 0.6), (x - 4, h * 0.74)], fill=((74, 74, 76), (128, 128, 130))[i % 2], width=6, joint="curve")
    d.line([(w * 0.2, h * 0.6), (w * 0.86, h * 0.6)], fill=(132, 132, 134), width=9)
    man(w * 0.5, y * 0.98, h * 0.74, 0.02, (76, 76, 78))
    d.polygon([(w * 0.62, y), (w * 0.60, h * 0.34), (w * 0.66, h * 0.13), (w * 0.72, h * 0.13), (w * 0.77, h * 0.36), (w * 0.76, y)], fill=(112, 112, 114))
    d.ellipse([w * 0.655, h * 0.14, w * 0.715, h * 0.27], fill=(60, 60, 62))
    d.line([(w * 0.70, h * 0.32), (w * 0.71, y)], fill=(142, 142, 144), width=6)
    man(w * 0.86, y, h * 0.83, -0.02, (96, 96, 98))
    d.rectangle([4, 4, w - 5, h - 5], outline=(100, 100, 102), width=8)
    return im.filter(ImageFilter.GaussianBlur(1.6)).convert("RGBA")


def pack(pics, size=2048):
    """An Atlas of the pictures {name: image}, the tallest first, all of them made smaller by the same share until they fit."""
    for k in np.arange(1.0, 0.4, -0.04):
        A = Atlas(size)
        small = {n: im if k == 1.0 else im.resize((max(8, round(im.width * k)), max(8, round(im.height * k))), Image.LANCZOS) for n, im in pics.items()}
        x = y = row = 0
        order = sorted(small.items(), key=lambda q: -q[1].height)
        for _, im in order:                                       # the same shelves as Atlas.put
            if x + im.width > size:
                x, y, row = 0, y + row + 4, 0
            x, row = x + im.width + 4, max(row, im.height)
        if y + row <= size:
            for n, im in order:
                A.put(n, im)
            return A, float(k)
    raise ValueError("too many pictures for one atlas")


class Pictures(dict):
    put = dict.__setitem__


def finestre(A, rng):
    """The windows, doors, shop fronts, shutters and flowers of airolo_paese.PIECES and House, and the two flags."""
    none = (0, 0, 0, 0)
    white = (232, 230, 224)
    A.put("fin", cz.finestra(130, 190, rng, frame=white, leaves=2, curtain=0.2))
    A.put("fin_t", cz.finestra(130, 190, rng, frame=white, leaves=2, trans=0.34, curtain=0.26))
    A.put("fin_b", cz.finestra(130, 190, rng, frame=white, leaves=2, blind=0.45, blind_col=(206, 202, 190)))
    A.put("fin_r", cz.finestra(150, 150, rng, frame=white, leaves=2, blind=0.3, blind_col=(216, 206, 176)))
    A.put("fin_r2", cz.finestra(150, 150, rng, frame=white, leaves=2, blind=0.8, blind_col=(222, 204, 140)))
    A.put("fin_p", cz.finestra(100, 140, rng, frame=white, leaves=2))
    A.put("portafin", cz.finestra(130, 300, rng, frame=white, leaves=2, trans=0.3, curtain=0.18))
    v = cz.finestra(130, 180, rng, frame=(196, 190, 178), leaves=2, base=(40, 44, 48), sky=20)
    k = ImageDraw.Draw(v)
    for x in range(16, 130, 20):
        k.rectangle([x, 0, x + 4, 180], fill=(34, 34, 36))
    for y in (30, 90, 150):
        k.rectangle([0, y, 130, y + 4], fill=(34, 34, 36))
    A.put("grata", v)
    A.put("vetrina", cz.vetrina(300, 260, rng, frame=(84, 76, 68), panes=2))
    A.put("vetrina_l", cz.vetrina(420, 270, rng, frame=(70, 72, 74), panes=3))
    A.put("porta_v", cz.vetrina(140, 300, rng, frame=(84, 76, 68), panes=1, trans=0.2))
    A.put("arco", cz.vetrina(200, 320, rng, frame=(106, 84, 66), panes=2, trans=0.34))
    A.put("porta_l", panel_door(150, 300, (104, 72, 52), leaves=1))
    A.put("porta_n", panel_door(200, 360, (74, 54, 44)))
    A.put("portone", panel_door(300, 290, (112, 82, 60)))
    for name, c in (("garage", (150, 154, 152)), ("garage_b", (70, 74, 76))):
        g = Image.new("RGBA", (260, 230), (*c, 255))
        k = ImageDraw.Draw(g)
        for y in range(0, 230, 38):
            k.rectangle([0, y, 260, y + 3], fill=tuple(int(q * 0.7) for q in c))
        A.put(name, g)
    A.put("anta", sk.louvre(120, 220, col=(250, 250, 250)).crop((0, 0, 60, 220)))
    f = Image.new("RGBA", (256, 130), none)
    k = ImageDraw.Draw(f)
    for n, cols in ((900, ((52, 92, 44), (70, 112, 52), (40, 74, 38))), (190, ((206, 52, 70), (226, 96, 128), (214, 60, 48)))):
        for _ in range(n):
            x, y = rng.integers(4, 252), 36 + abs(rng.normal(0, 1)) * 40
            r = rng.integers(3, 7)
            k.ellipse([x - r, y - r, x + r, y + r], fill=(*cols[rng.integers(3)], 255))
    A.put("fiori", f)
    f = Image.new("RGBA", (160, 160), (214, 30, 38, 255))
    k = ImageDraw.Draw(f)
    k.rectangle([66, 32, 94, 128], fill="white")
    k.rectangle([32, 66, 128, 94], fill="white")
    A.put("bandiera_ch", f)
    f = Image.new("RGBA", (160, 160), (206, 32, 40, 255))
    ImageDraw.Draw(f).rectangle([0, 80, 160, 160], fill=(30, 74, 150))
    A.put("bandiera_ti", f)


def textures():
    rng = np.random.default_rng(1175)
    A = Pictures()
    none = (0, 0, 0, 0)
    finestre(A, rng)
    board = lambda n, t, w, h, bg, fg, s, fnt=INTER_B, **kw: A.put(n, cz.testo(t, w, h, (*bg, 255) if len(bg) == 3 else bg, (*fg, 255), s, fnt, **kw))
    W, K = (240, 240, 234), (40, 38, 36)
    board("comunale", "CASA COMUNALE", 620, 74, (222, 222, 214), (70, 68, 64), 52, SERIF)
    board("simone", "BAR SIMONE", 420, 76, (246, 208, 60), (120, 34, 30), 54)
    board("giochi", "GIOCATTOLI", 320, 68, (64, 104, 150), W, 44)
    board("quota", "QUOTA ALTA  SPORT", 560, 90, (44, 48, 54), (232, 134, 44), 54)
    board("angoletto", "L'ANGOLINO", 400, 72, (92, 58, 44), (236, 218, 180), 48, SERIF)
    board("statto", "BANCA DEL STATTO", 760, 88, (26, 72, 128), W, 62)
    board("atelier", "ATELIER", 220, 50, (218, 190, 142), (92, 56, 42), 34, SERIF)
    board("tremolo", "Osteria  TREMOLO SAN GOTTARDO  Pizzeria", 1000, 78, (230, 214, 176), (122, 40, 44), 46, SERIF)
    board("tremolo_b", "TREMOLO\nOsteria", 200, 150, (34, 34, 36), W, 34, SERIF)
    board("guglielmo", "GUGLIELMO  FRUTTA", 560, 98, (44, 112, 66), (246, 226, 90), 50)
    board("alimentari", "ALIMENTARI", 300, 66, (150, 40, 40), W, 42)
    board("motto", "ALBERGO MOTTO", 660, 120, (234, 204, 178), (150, 48, 44), 74, SERIF)
    board("buffa", "PASTICCERIA BUFFA", 700, 92, (222, 220, 212), (176, 60, 60), 60)
    board("borello", "BORELLO  FOTO KODIAK", 560, 118, (246, 196, 44), (176, 30, 36), 44)
    board("cinema", "CINEMA LEVANTINA", 620, 100, (44, 62, 92), W, 58)
    board("forno", "HOTEL FORNE  RISTORANTE", 960, 106, (226, 226, 220), (52, 60, 84), 58, SERIF)
    board("hotel", "H\nO\nT\nE\nL", 90, 400, (28, 56, 120), W, 62)
    board("alpi", "HOTEL DES ALPI", 900, 105, (228, 222, 204), (120, 62, 48), 78, SERIF)
    board("chicco", "CHICCO D'ARGENTO", 760, 94, (244, 206, 40), (152, 30, 34), 64)
    board("caffe", "CAFFE RISTORANTE", 780, 75, (230, 222, 200), (150, 48, 40), 60)
    board("cristallo", "Gelateria Cristallo", 560, 87, (240, 240, 236), (36, 84, 150), 56, SERIF)
    board("dennar", "DENNAR", 460, 90, (206, 26, 36), W, 74)
    board("pub", "CRISTALLO PUB", 480, 93, (30, 34, 58), (238, 196, 74), 54)
    board("panetteria", "PANETTERIA\nPASTICCERIA", 440, 110, (190, 142, 88), (246, 236, 214), 48, SERIF)
    board("raiffeison", "RAIFFEISON", 560, 81, (238, 238, 234), (206, 30, 40), 66)
    board("coup", "coup", 330, 110, none, (232, 104, 32), 118)
    board("scuole", "SCUOLE COMUNALI", 620, 62, (232, 216, 158), (62, 60, 56), 50)
    board("pavimenti", "PAVIMENTI\nGUARISCI", 330, 110, (222, 222, 216), (44, 96, 70), 42, border=(44, 96, 70, 255))
    board("beeeh", "beeeh", 620, 170, none, (34, 44, 58), 160)
    board("yogurt", "Lo yogurt di montagna che fa beeeh", 900, 62, none, (44, 54, 66), 46)
    im = Image.new("RGBA", (580, 104), (32, 44, 104, 255))       # the railway's red panel and the station's name
    k = ImageDraw.Draw(im)
    k.rectangle([0, 0, 210, 104], fill=(214, 28, 38))
    k.text((105, 52), "SBR", font=cz.font(INTER_B, 72), fill="white", anchor="mm")
    k.text((390, 52), "Airolo", font=cz.font(INTER_B, 70), fill="white", anchor="mm")
    A.put("airolo", im)
    A.put("clock", sk.clock_face())
    b = Image.new("RGBA", (300, 165), (44, 46, 48, 255))          # the notice board
    k = ImageDraw.Draw(b)
    for i in range(10):
        x, y = 14 + (i % 5) * 56, 12 + (i // 5) * 76
        k.rectangle([x, y, x + 48, y + 66], fill=((232, 230, 222), (206, 218, 230), (240, 226, 180))[i % 3])
        for j in range(5):
            k.line([(x + 6, y + 14 + 10 * j), (x + 40 - (j * 7) % 13, y + 14 + 10 * j)], fill=(110, 112, 114), width=2)
    A.put("bacheca", b)
    b = Image.new("RGBA", (120, 340), none)                       # three round beer signs, one over the other
    k = ImageDraw.Draw(b)
    for y, bg, t, c in ((4, (240, 196, 44), "BIRRA", K), (116, (34, 62, 120), "LUPPOLO", W), (228, (30, 92, 54), "HEINIKER", W)):
        k.ellipse([4, y, 115, y + 108], fill=(*bg, 255), outline=(236, 236, 230, 255), width=5)
        k.text((60, y + 54), t, font=cz.font(INTER_B, 19), fill=c, anchor="mm")
    A.put("birra", Image.alpha_composite(Image.new("RGBA", b.size, (196, 164, 118, 255)), b))
    t = Image.new("RGBA", (150, 560), (238, 238, 236, 255))
    k = ImageDraw.Draw(t)
    for y, h, bg, s, c, fs in ((0, 70, None, "MOTTO", K, 32), (74, 60, (26, 82, 150), "P", W, 46), (138, 76, None, "coup", (232, 104, 32), 46),
                               (218, 76, None, "ALBERGO\nMOTTO", K, 22), (298, 60, (40, 42, 44), "SOKAR", W, 28), (362, 60, None, "RAIFFEISON", (206, 30, 40), 20),
                               (426, 60, None, "FARMACIA\nBOSCOLINO", (30, 110, 60), 19)):
        if bg:
            k.rectangle([0, y, 150, y + h], fill=bg)
        k.multiline_text((75, y + h / 2), s, font=cz.font(INTER_B, fs), fill=c, anchor="mm", align="center")
        k.line([(0, y + h + 2), (150, y + h + 2)], fill=(170, 172, 172), width=2)
    k.rectangle([62, 496, 88, 552], fill=(24, 128, 60))
    k.rectangle([47, 511, 103, 537], fill=(24, 128, 60))
    A.put("totem", t)
    A.put("vela", picture_vela())
    A.put("vela_scritta", cz.testo("LE VITTIME DEL LAVORO  VELA\nTRAFORO DEL GOTTARDO", 620, 78, none, (92, 80, 60, 255), 34, SERIF))
    A.put("vela_retro", cz.testo("NEL CINQUANTESIMO ANNIVERSARIO\nDELLA GRANDE VIA\nCHE UNISCE LE GENTI\nATTRAVERSO IL GOTTARDO\nAIROLO\nRICORDA E CONSACRA\n"
                                 "L'EROICA FATICA\nDEL LAVORATORE IGNOTO\nMDCCCLXXXII - MCMXXXII", 620, 356, none, (150, 124, 66, 255), 31, SERIF))
    A, k = pack(A)
    print(f"airolo: pictures at {k:.2f} of their size", flush=True)
    f = gk.files_of(A, rng)
    f["beton"] = ap.beton(rng)
    return f, A


def _has(root, group):
    return os.path.isdir(os.path.join(root, "levels", LEVEL_NAME, "art", "shapes", group))


def portale_step(root, report=None):
    """The portal, fitted to the level's two mouths; nothing when the level has other ones than expected."""
    if not luoghi.places("airolo") or _has(root, PORTALE):
        print("airolo_portale: not in this level, or there already: nothing done", flush=True)
        return None
    M = ap.mouths(root)
    if len(M) != 2 or M[1]["a"] - M[0]["b"] < 4.0:
        print(f"airolo_portale: {len(M)} mouths near the portal instead of 2, nothing done", flush=True)
        return None
    ap.Portale.MOUTHS = M
    old = ck.CUT_GROUPS
    ck.CUT_GROUPS = (*old, "walls")                               # the stone walls of the survey round the fin
    try:
        ck.run_step(PORTALE, [ap.Portale, *DINTORNI], textures_portale, root, report, origin_z=1145.0, near=90.0, mats=ap.materials)
    finally:
        ck.CUT_GROUPS = old
    return M


def airolo_step(root, report=None):
    """The village; report: a json file for what was done."""
    if not luoghi.places("airolo") or _has(root, GROUP):
        print("airolo: not in this level, or there already: nothing done", flush=True)
        return None
    from airolo_paese import CASE
    from airolo_stazione import STAZIONE
    B = CASE + STAZIONE
    ak.MADE.update(b.N for b in B if b.N is not None)
    n = ck.run_step(GROUP, B, textures, root, report, origin_z=1160.0, near=90.0, mats=ap.materials)
    return n


if __name__ == "__main__":
    airolo_step(sys.argv[1])
    portale_step(sys.argv[1])
