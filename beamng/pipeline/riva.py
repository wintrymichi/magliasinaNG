"""Riva San Vitale by hand (2026-12-27, michi: "vai falli tutti", number 15 of the second list), FINISH step "riva": the baptistery and its court
(riva_battistero.py), San Vitale and Santa Croce (riva_chiese.py), the houses of Piazza Grande, Via dell'Inglese and the main street
(riva_paese.py), the paving and the small things of the square (riva_piazza.py). Zone ti_1_m2; nothing elsewhere, nothing on a level that
has them."""
import glob
import json
import os
import sys

import airolo
import airolo_portale as ap
import biasca
import case_kit as ck
import gottardo_kit as gk
import luoghi
import numpy as np
from case_kit import INTER_B, SERIF
from config import LEVEL_NAME
from facciate import panel_door
from PIL import Image, ImageDraw, ImageFilter
from riva_kit import RIVA, ciottoli, corsi, lastre, materials, pietra, sassi, siepe
from shapely import contains_xy
from shapely.geometry import Polygon

cz = airolo.cz
GROUP = "riva"


def planks(w=230, h=450):
    """The brown plank door of the baptistery's front: two leaves of boards, nail heads, a worn foot."""
    rng = np.random.default_rng(6)
    im = Image.new("RGB", (w, h), (104, 58, 42))
    d = ImageDraw.Draw(im)
    for y in range(0, h, 45):
        c = int(rng.integers(-12, 13))
        d.rectangle([0, y, w, y + 42], fill=(104 + c, 58 + c, 42 + c // 2))
        d.line([(0, y + 43), (w, y + 43)], fill=(50, 28, 22), width=3)
        for x in (14, 60, 100, w - 100, w - 60, w - 14):
            d.ellipse([x - 3, y + 18, x + 3, y + 24], fill=(52, 34, 28))
    d.line([(w // 2, 0), (w // 2, h)], fill=(40, 24, 20), width=6)
    return im.filter(ImageFilter.GaussianBlur(0.7)).convert("RGBA")


def vitale(w=230, h=400):
    """The relief over the portal: the saint in Roman arms before a pale ground."""
    im = Image.new("RGB", (w, h), (216, 211, 200))
    d = ImageDraw.Draw(im)
    lit, dark = (236, 232, 222), (170, 164, 150)
    for o, c in (((5, 6), dark), ((0, 0), lit)):
        q = lambda *p: [(w * x + o[0], h * y + o[1]) for x, y in p]
        d.ellipse([w * .43 + o[0], h * .16 + o[1], w * .57 + o[0], h * .26 + o[1]], fill=c)
        d.polygon(q((.36, .28), (.64, .28), (.66, .46), (.72, .62), (.3, .62), (.35, .46)), fill=c)
        d.polygon(q((.36, .6), (.47, .6), (.46, .84), (.37, .84)), fill=c)
        d.polygon(q((.53, .6), (.65, .6), (.68, .84), (.58, .84)), fill=c)
        d.line(q((.36, .31), (.24, .42), (.34, .5)), fill=c, width=16, joint="curve")
        d.line(q((.64, .31), (.76, .44), (.7, .56)), fill=c, width=16, joint="curve")
        d.line(q((.76, .3), (.7, .86)), fill=c, width=5)
    d.line([(w * .4, h * .5), (w * .62, h * .5)], fill=dark, width=4)
    d.text((w / 2, h * .9), "S. VITALE M.", font=cz.font(SERIF, 26), fill=(128, 120, 106), anchor="mm")
    return im.filter(ImageFilter.GaussianBlur(1.0)).convert("RGBA")


def carved_door(w=230, h=530):
    """Santa Croce's door: two leaves of dark wood in panels with lions' heads."""
    im = Image.new("RGB", (w, h), (70, 50, 40))
    d = ImageDraw.Draw(im)
    for i in (0, 1):
        x0, x1 = 8 + i * w // 2, w // 2 - 8 + i * w // 2
        d.rectangle([x0 - 6, 4, x1 + 6, h - 4], outline=(38, 26, 22), width=4)
        for y0, y1, head in ((14, 60, 0), (72, 178, 1), (190, 236, 0), (248, 354, 1), (366, 412, 0), (424, h - 14, 1)):
            d.rectangle([x0, y0, x1, y1], fill=(88, 64, 50), outline=(122, 92, 70), width=3)
            c, r = ((x0 + x1) / 2, (y0 + y1) / 2), 26 if head else 11
            d.ellipse([c[0] - r, c[1] - r, c[0] + r, c[1] + r], fill=(116, 86, 64), outline=(48, 34, 28), width=4)
            if head:
                for a in (-9, 9):
                    d.ellipse([c[0] + a - 4, c[1] - 9, c[0] + a + 4, c[1] - 1], fill=(44, 30, 26))
                d.polygon([(c[0] - 6, c[1]), (c[0] + 6, c[1]), (c[0], c[1] + 8)], fill=(64, 44, 34))
                d.ellipse([c[0] - 13, c[1] + 4, c[0] + 13, c[1] + 30], outline=(150, 128, 88), width=4)       # the ring in its mouth
    d.line([(w // 2, 0), (w // 2, h)], fill=(26, 18, 16), width=5)
    return im.filter(ImageFilter.GaussianBlur(0.8)).convert("RGBA")


def scudo(w=150, h=180):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    s = [(6, 6), (w - 7, 6), (w - 7, h * .55), (w * .8, h * .82), (w / 2, h - 6), (w * .2, h * .82), (6, h * .55)]
    d.polygon(s, fill=(44, 74, 140, 255))
    d.polygon([(w / 2, 6), (w - 7, 6), (w - 7, h * .55), (w * .8, h * .82), (w / 2, h - 6)], fill=(196, 42, 44, 255))
    d.line(s + [s[0]], fill=(236, 226, 190, 255), width=5)
    return im


def text_cut(t, w, h, size, col, font=INTER_B, spacing=0):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    f = cz.font(font, size)
    L = sum(d.textlength(c, font=f) + spacing for c in t) - spacing
    x = (w - L) / 2
    for c in t:
        d.text((x, h / 2), c, font=f, fill=(*col, 255), anchor="lm")
        x += d.textlength(c, font=f) + spacing
    return im


def pictures(A, rng):
    """The churches' windows and doors, the signs (every name a parody, michi: all company names), the special houses."""
    def board(n, t, w, h, bg, fg, s, fnt=INTER_B, **kw):
        A.put(n, cz.testo(t, w, h, (*bg, 255), (*fg, 255), s, fnt, **kw))
    W = (240, 240, 234)
    A.put("bat_porta", planks())
    A.put("bat_porta_n", panel_door(210, 410, (92, 44, 38)))
    A.put("bat_fin", biasca.leaded(120, 330, rng, ((58, 62, 66), (74, 80, 82)), 26))
    A.put("vetrata_g", cz.finestra(220, 300, rng, frame=(104, 128, 104), leaves=3, trans=0.3, base=(62, 78, 72)))
    A.put("portone_v2", panel_door(230, 510, (44, 98, 72)))
    A.put("porta_v2", panel_door(200, 400, (52, 104, 78)))
    A.put("portone_c", carved_door())
    A.put("portone_c2", panel_door(190, 400, (62, 44, 36)))
    A.put("fin_t2", cz.finestra(150, 270, rng, frame=(190, 190, 184), leaves=2, trans=0.4, base=(58, 66, 74)))
    A.put("nicchia", Image.new("RGBA", (40, 60), (150, 122, 92, 255)))
    A.put("vitale", vitale())
    A.put("vetrata_i", biasca.leaded(230, 420, rng, ((56, 62, 68), (78, 84, 88)), 30))
    A.put("fin_a", cz.finestra(160, 300, rng, frame=(236, 236, 230), leaves=2, trans=0.3, curtain=0.2))
    A.put("arco_g", cz.vetrina(330, 260, rng, frame=(60, 62, 66), panes=5, trans=0.3))
    A.put("arco_b", cz.finestra(130, 220, rng, frame=(222, 218, 206), leaves=2, trans=0.3))
    A.put("porta_g", panel_door(150, 340, (158, 172, 178)))
    A.put("anta_g", airolo.sk.louvre(180, 320, col=(178, 180, 184)))
    A.put("fin_g", cz.finestra(110, 160, rng, frame=(206, 202, 190), leaves=2, curtain=0.16))
    v = cz.finestra(130, 200, rng, frame=(226, 224, 216), leaves=2, base=(44, 48, 52), sky=20)      # barred
    k = ImageDraw.Draw(v)
    for x in range(14, 130, 25):
        k.rectangle([x, 0, x + 4, 200], fill=(36, 36, 38))
    for y in (24, 74, 124, 174):
        k.rectangle([0, y, 130, y + 4], fill=(36, 36, 38))
    A.put("fin_br", v)
    n = Image.new("RGBA", (190, 230), (236, 236, 232, 255))       # the panel beside the baptistery
    k = ImageDraw.Draw(n)
    k.rectangle([8, 8, 60, 66], fill=(200, 40, 44))
    k.text((70, 34), "RIVA\nSAN VITALE", font=cz.font(INTER_B, 17), fill=(50, 50, 52), anchor="lm")
    k.text((95, 92), "BATTISTERO", font=cz.font(SERIF, 22), fill=(50, 50, 52), anchor="mm")
    for y in range(112, 216, 11):
        k.line([(16, y), (150 + (y * 7) % 26, y)], fill=(150, 150, 150), width=3)
    A.put("bat_info", n)
    n = Image.new("RGBA", (170, 330), (118, 104, 74, 255))        # the steles of the square
    k = ImageDraw.Draw(n)
    k.rectangle([0, 0, 170, 60], fill=(92, 72, 58))
    k.rectangle([112, 0, 170, 60], fill=(208, 42, 36))
    k.rectangle([12, 74, 158, 176], fill=(158, 142, 112))
    k.ellipse([52, 88, 118, 164], fill=(128, 116, 96))
    k.rectangle([52, 126, 118, 176], fill=(176, 164, 138))
    for y in range(192, 316, 11):
        k.line([(14, y), (136 + (y * 5) % 20, y)], fill=(212, 200, 168), width=3)
    A.put("stele", n)
    s = Image.new("RGBA", (110, 134), (184, 176, 160, 255))
    k = ImageDraw.Draw(s)
    k.polygon([(14, 18), (96, 18), (96, 80), (55, 124), (14, 80)], fill=(204, 196, 178), outline=(118, 108, 92))
    k.line([(55, 24), (55, 112)], fill=(118, 108, 92), width=6)
    k.line([(22, 52), (88, 52)], fill=(118, 108, 92), width=6)
    A.put("stemma", s)
    A.put("scudo", scudo())
    A.put("ciliegia", text_cut("Cherribì B&B", 900, 120, 92, (132, 96, 62), SERIF, 10))
    board("freccia", "Battistero", 200, 76, (232, 226, 190), (60, 56, 44), 34, SERIF, border=(60, 56, 44, 255))
    board("comunale", "PALAZZO COMUNALE", 780, 74, (222, 222, 216), (92, 92, 90), 50, SERIF, spacing=5)
    board("caffe_r", "CAFFÈ DELLA PIAZZETTINA", 800, 76, (62, 84, 82), (236, 226, 186), 44, SERIF, spacing=3)
    board("piazzino", "BAR PIAZZINO", 540, 72, (234, 226, 206), (58, 76, 150), 48, spacing=3)
    board("alimentari_r", "ALIMENTARI RIVETTA", 640, 88, (176, 44, 40), W, 50)
    board("lido", "RISTORANTE LIDINO", 640, 92, (238, 232, 214), (44, 84, 124), 50, SERIF, spacing=3)
    A.put("birra", biasca_birra())


def biasca_birra():
    b = Image.new("RGBA", (170, 170), (0, 0, 0, 0))
    k = ImageDraw.Draw(b)
    k.ellipse([2, 2, 167, 167], fill=(28, 92, 62, 255), outline=(236, 220, 160, 255), width=8)
    k.text((85, 85), "KEINEKEN", font=cz.font(INTER_B, 28), fill=(240, 240, 234), anchor="mm")
    return b


def textures():
    rng = np.random.default_rng(1582)
    A = airolo.Pictures()
    airolo.finestre(A, rng)
    biasca.churches(A, rng)
    for k in ("rosone", "vetrata", "portale", "portale_c", "loggia5", "loggia3", "bifora", "affresco", "oculo"):
        A.pop(k, None)
    pictures(A, rng)
    A, k = airolo.pack(A)
    print(f"riva: pictures at {k:.2f} of their size", flush=True)
    f = gk.files_of(A, rng)
    f["beton"] = ap.beton(rng)
    f["corsi"], f["pietra"], f["lastre"], f["ciottoli"], f["siepe"] = corsi(rng), pietra(rng), lastre(rng), ciottoli(rng), siepe(rng)
    f["sassi"] = sassi(rng)
    return f, A


def buildings():
    import riva_battistero
    import riva_chiese
    import riva_paese
    import riva_piazza
    return [riva_battistero.Battistero, *riva_chiese.CHIESE, *riva_paese.CASE, *riva_piazza.CASE]


def _replace(path, text):
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(path + ".tmp", path)


def bare(B):
    """(where no small plant may stand, where no tree may stand), level x, y."""
    from riva_battistero import Battistero
    from riva_piazza import SOUTH, WEST
    from shapely import unary_union
    from shapely.affinity import translate
    walls = []
    for b in B:
        q = b()
        if b.__name__ != "Piazza":
            o = q.outline()
            walls += [Polygon([q.F.W(*p, 0)[:2] for p in g.exterior.coords]) for g in getattr(o, "geoms", [o])] if q.F is not RIVA.frame else [translate(Polygon(q.P).buffer(0.6), *RIVA.origin)]
    court = Polygon([Battistero.F.W(*p, 0)[:2] for p in ((-17, -6.5), (10.6, -8.8), (10.6, 7.6), (-6, 7.2), (-6, 9.8), (-17, 9))])
    walls = unary_union([w.buffer(0) for w in walls])
    return unary_union([walls, court, Polygon(WEST).buffer(0.3), Polygon(SOUTH).buffer(0.3)]), unary_union([walls, court])


def green(root, B):
    """The level's meadow, bushes and trees go from the walls, the court of the baptistery and the paving."""
    small, tall = bare(B)
    gone = 0
    for f in glob.glob(os.path.join(root, "levels", LEVEL_NAME, "forest", "*.forest4.json")):
        t = os.path.basename(f).split(".")[0]
        if t.startswith(("edge_", "fluffy", "generi", "skin_")):
            area = small
        elif t.startswith(("tree_", "holm", "cypress")):
            area = tall
        else:
            continue
        with open(f, encoding="utf-8") as h:
            L = [x for x in h.read().splitlines() if x.strip()]
        P = np.array([json.loads(x)["pos"] for x in L], float).reshape(-1, 3)
        bad = contains_xy(area, P[:, 0], P[:, 1])
        if bad.any():
            gone += int(bad.sum())
            _replace(f, "".join(x + "\n" for x, b in zip(L, bad) if not b))
    print(f"riva: {gone} plants out of the walls, the court and the paving", flush=True)


def riva_step(root, report=None):
    """report: a json file for what was done."""
    if not luoghi.places("riva") or os.path.isdir(os.path.join(root, "levels", LEVEL_NAME, "art", "shapes", GROUP)):
        print("riva: not in this level, or there already: nothing done", flush=True)
        return None
    B = buildings()
    RIVA.made.update(b.N for b in B if b.N is not None)
    r = ck.run_step(GROUP, B, textures, root, report, origin_z=272.0, near=90.0, mats=materials, wide=("roads/sidewalks",))
    green(root, B)
    return r


if __name__ == "__main__":
    riva_step(sys.argv[1])
