"""The centre of Faido by hand (2026-12-27, michi: "vai falli tutti", number 6 of the second list), FINISH step "faido": the churches of
Sant'Andrea, San Bernardino and San Francesco (faido_chiese.py), Casa Selvini and the houses with a face of their own, Piazza
Franscini with its monument (faido_case.py), the houses along Via San Gottardo (faido_paese.py), the plane trees before the
church. Zone ti_m1_7; nothing elsewhere, nothing on a level that has them."""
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
from faido_kit import FAIDO, ciottoli, corsi, materials, tronchi
from facciate import panel_door
from PIL import Image, ImageDraw, ImageFilter
from shapely import contains_xy
from shapely.geometry import Polygon

cz = airolo.cz
GROUP = "faido"
# the plane trees before the church and the trees of the square: level x, y, height
PLATANI = [(-6457.6, 54035.9, 6.6), (-6451.7, 54034.7, 6.8), (-6445.8, 54033.5, 6.5), (-6440.0, 54033.0, 6.4)]
PLATANO = ("tree_oak_sml_b", 9.0)               # the level's nearest shape and about its height


def relief(kind, w=180, h=160):
    """The carved panels of Casa Selvini: worn wood, the figures only as light and shade."""
    im = Image.new("RGB", (w, h), (104, 80, 60))
    d = ImageDraw.Draw(im)
    lit, dark = (156, 124, 94), (66, 48, 36)

    def man(x, y, s, c=lit):
        d.ellipse([x - 0.1 * s, y - s, x + 0.1 * s, y - 0.8 * s], fill=c)
        d.polygon([(x - 0.13 * s, y - 0.78 * s), (x + 0.13 * s, y - 0.78 * s), (x + 0.2 * s, y), (x - 0.2 * s, y)], fill=c)
        d.line([(x + 0.13 * s, y - 0.76 * s), (x + 0.21 * s, y)], fill=dark, width=3)
    if kind == "magi":
        for x, s in ((0.18, 0.72), (0.38, 0.74), (0.58, 0.66)):
            man(w * x, h * 0.94, h * s)
        man(w * 0.83, h * 0.94, h * 0.6)
        d.polygon([(w * 0.7, h * 0.3), (w * 0.85, h * 0.12), (w, h * 0.3)], fill=lit)
    elif kind == "crocifisso":
        d.rectangle([w * 0.48, h * 0.06, w * 0.52, h * 0.95], fill=lit)
        d.rectangle([w * 0.28, h * 0.2, w * 0.72, h * 0.26], fill=lit)
        d.polygon([(w * 0.44, h * 0.24), (w * 0.56, h * 0.24), (w * 0.53, h * 0.8), (w * 0.47, h * 0.8)], fill=(176, 142, 108))
        man(w * 0.2, h * 0.95, h * 0.6)
        man(w * 0.8, h * 0.95, h * 0.6)
    elif kind == "madonna":
        man(w * 0.5, h * 0.95, h * 0.84)
        d.ellipse([w * 0.52, h * 0.34, w * 0.62, h * 0.48], fill=(176, 142, 108))
        man(w * 0.16, h * 0.95, h * 0.62)
        man(w * 0.84, h * 0.95, h * 0.62)
    else:                                                         # Saint Martin on his horse
        d.ellipse([w * 0.24, h * 0.5, w * 0.7, h * 0.74], fill=lit)
        for x in (0.3, 0.38, 0.6, 0.66):
            d.line([(w * x, h * 0.68), (w * x, h * 0.95)], fill=lit, width=7)
        d.polygon([(w * 0.62, h * 0.56), (w * 0.8, h * 0.3), (w * 0.9, h * 0.38), (w * 0.72, h * 0.62)], fill=lit)
        man(w * 0.46, h * 0.64, h * 0.52, (176, 142, 108))
    d.rectangle([0, 0, w - 1, h - 1], outline=dark, width=6)
    return im.filter(ImageFilter.GaussianBlur(1.2)).convert("RGBA")


def carved(w=1200, h=44):
    """The carved band under the first floor: discs, teeth, a twisted rope."""
    im = Image.new("RGBA", (w, h), (84, 62, 46, 255))
    d = ImageDraw.Draw(im)
    for x in range(0, w, 44):
        d.ellipse([x + 7, 6, x + 35, 34], outline=(146, 112, 82), width=4)
        d.line([(x + 21, 8), (x + 21, 32)], fill=(146, 112, 82), width=3)
        d.line([(x + 9, 20), (x + 33, 20)], fill=(146, 112, 82), width=3)
    for x in range(0, w, 11):
        d.polygon([(x, h), (x + 5, h - 8), (x + 10, h)], fill=(52, 38, 30))
    return im


def statue(w=130, h=280):
    """A niche of the church's front: a stone saint before the shaded shell."""
    im = Image.new("RGB", (w, h), (188, 178, 152))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, w * 0.2, h], fill=(150, 140, 118))
    d.ellipse([w * 0.4, h * 0.2, w * 0.6, h * 0.32], fill=(226, 222, 212))
    d.polygon([(w * 0.34, h * 0.34), (w * 0.66, h * 0.34), (w * 0.72, h * 0.92), (w * 0.28, h * 0.92)], fill=(218, 214, 204))
    d.polygon([(w * 0.52, h * 0.34), (w * 0.66, h * 0.34), (w * 0.72, h * 0.92), (w * 0.56, h * 0.92)], fill=(178, 174, 164))
    d.rectangle([w * 0.2, h * 0.92, w * 0.8, h], fill=(206, 200, 188))
    return im.filter(ImageFilter.GaussianBlur(1.4)).convert("RGBA")


def inscription(w=300, h=290):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    f = cz.font(SERIF, 23)
    for i, t in enumerate(("STEFANO", "FRANSCINI", "", "IL POPOLO TICINESE", "AL PADRE DELLA", "SUA EDUCAZIONE", "", "MDCCCXCVI")):
        d.text((w / 2, 26 + 33 * i), t, font=cz.font(SERIF, 34) if i < 2 else f, fill=(96, 90, 82, 255), anchor="mm")
    return im


def churches(A, rng):
    biasca.churches(A, rng)
    for k in ("rosone", "vetrata", "portale", "portale_c", "loggia5", "loggia3", "bifora"):
        A.pop(k)
    A.put("oculo", biasca.leaded(150, 150, rng, ((74, 84, 94), (90, 96, 98)), 25))
    A.put("vetrata_s", biasca.leaded(120, 240, rng, ((74, 84, 94), (92, 98, 100)), 24))
    A.put("vetrata_v", cz.finestra(190, 320, rng, frame=(92, 106, 98), leaves=3, trans=0.3, base=(52, 70, 66)))
    A.put("portone_s", panel_door(200, 410, (44, 66, 56)))
    A.put("statua", statue())
    A.put("affresco_l", biasca.fresco(200, 260, rng))
    s = Image.new("RGBA", (90, 134), (168, 150, 126, 255))
    k = ImageDraw.Draw(s)
    k.ellipse([10, 26, 80, 120], fill=(196, 178, 150), outline=(116, 100, 82), width=5)
    k.ellipse([30, 44, 60, 74], outline=(116, 100, 82), width=5)
    k.line([(45, 76), (45, 106)], fill=(116, 100, 82), width=5)
    k.ellipse([32, 4, 58, 28], fill=(196, 178, 150), outline=(116, 100, 82), width=4)
    A.put("stemma", s)


def signs(A, rng):
    """Shop signs, every name a parody (michi: all company names), and the windows of the special houses."""
    def board(n, t, w, h, bg, fg, s, fnt=INTER_B, **kw):
        A.put(n, cz.testo(t, w, h, (*bg, 255) if len(bg) == 3 else bg, (*fg, 255), s, fnt, **kw))
    W, K = (240, 240, 234), (40, 38, 36)
    v = Image.new("RGBA", (100, 430), (246, 244, 238, 255))
    k = ImageDraw.Draw(v)
    for i, c in enumerate("HOTEL"):
        k.text((50, 44 + 76 * i), c, font=cz.font(INTER_B, 72), fill=(196, 34, 38), anchor="mm")
    k.rectangle([0, 390, 100, 430], fill=(196, 34, 38))
    k.text((50, 410), "BARONDO", font=cz.font(INTER_B, 19), fill=W, anchor="mm")
    A.put("hotel", v)
    o = Image.new("RGBA", (190, 126), (0, 0, 0, 0))
    k = ImageDraw.Draw(o)
    k.ellipse([2, 2, 187, 123], fill=(36, 92, 58, 255), outline=(226, 206, 140, 255), width=5)
    k.multiline_text((95, 62), "CASA\nSELVINA", font=cz.font(SERIF, 32), fill=(238, 226, 180), anchor="mm", align="center")
    A.put("selvini", o)
    board("avio", "AVIO", 420, 100, (240, 240, 236), (206, 24, 34), 84)
    board("grotto", "RISTORANTE PIOTTINELLO", 620, 104, (248, 208, 40), (150, 30, 30), 46)
    board("gastro", "CAFFÈ LEVENTINETTA", 560, 84, (96, 44, 36), W, 48, SERIF)
    board("ottica", "OTTICA VISTABELLA", 560, 88, W, (36, 74, 128), 54)
    board("farmacia", "FARMACIA PIUMOGNETTA", 600, 88, (232, 238, 230), (24, 120, 66), 46)
    board("libreria", "LIBRI E FUMETTI", 380, 80, (92, 62, 46), (240, 226, 190), 42, SERIF)
    board("fiori_s", "FIORI FRESCHINI", 500, 88, (226, 240, 214), (52, 112, 58), 52, SERIF)
    board("ricambi", "RADIO TIVÙ LEPONTI", 480, 88, (30, 32, 40), W, 42)
    board("tremola", "ARREDI TREMOLETTA", 640, 84, (176, 38, 40), W, 56)
    board("sport", "SPORT DAZZIO GRANDO", 560, 100, (28, 74, 140), W, 44)
    board("raiffeison", "RAIFFAISEN", 640, 84, (214, 34, 40), W, 60)
    board("elettro", "ELETTRO LEVANTINA", 560, 96, (244, 206, 40), K, 50)
    board("edicola", "EDICOLA TABACCHINI", 480, 92, (32, 84, 150), W, 42)
    board("parrucchiere", "SALONE FORBICINA", 460, 86, (38, 36, 40), (232, 206, 150), 44, SERIF)
    board("pasticceria", "PASTICCERIA LUCCHINI & C.", 660, 92, (244, 232, 206), (120, 48, 40), 46, SERIF)
    board("artigiano", "BOTTEGA DEL LEGNO", 460, 72, (82, 58, 42), (240, 220, 170), 40, SERIF)
    board("festivo", "ORATORIO FESTIVO", 700, 80, (226, 176, 132), (110, 62, 44), 54, SERIF, spacing=6)
    board("comunale", "CASA COMUNALE", 520, 50, (206, 196, 174), (72, 64, 56), 40, SERIF, spacing=4)
    board("statto", "BANCA STATTO", 620, 84, (112, 48, 44), W, 62)
    board("pedroni", "CAFFÈ  BAR  PEDRONI", 900, 70, (246, 240, 222), (110, 60, 40), 52, spacing=5)
    board("albergo", "ALBERGO FAIDINO", 900, 86, (238, 232, 216), (150, 40, 38), 66, SERIF, spacing=8)
    board("posta", "LA PASTA", 480, 100, (250, 204, 20), (28, 28, 28), 66)
    board("pretura", "PRETURA", 480, 60, (236, 236, 230), (70, 74, 78), 46, spacing=10)
    board("migrus", "MIGRUS", 620, 106, (255, 102, 0), W, 92, spacing=8)
    A.put("eterea", etere())
    b = Image.new("RGBA", (180, 180), (158, 32, 34, 255))
    k = ImageDraw.Draw(b)
    k.ellipse([2, 2, 177, 177], fill=(140, 26, 28, 255), outline=(236, 220, 160, 255), width=8)
    k.text((90, 90), "KARDINAL", font=cz.font(INTER_B, 32), fill=W, anchor="mm")
    A.put("birra", b)
    f = Image.new("RGBA", (160, 160), (196, 34, 42, 255))
    A.put("bandiera_bi", f)
    A.put("fin_g", cz.finestra(150, 170, rng, frame=(196, 194, 186), leaves=2, curtain=0.16))
    A.put("fin_v", cz.finestra(110, 170, rng, frame=(52, 78, 70), leaves=2, base=(34, 52, 50)))
    A.put("persiana_b", airolo.sk.louvre(110, 150, col=(112, 80, 58)))
    A.put("tapparella_b", airolo.sk.louvre(240, 150, col=(226, 224, 216)))
    A.put("vetrata_b", cz.vetrina(220, 200, rng, frame=(206, 200, 186), panes=3, trans=0.25))
    A.put("arco_v", cz.vetrina(200, 340, rng, frame=(72, 50, 42), panes=3, trans=0.42))
    A.put("arco_b", cz.finestra(130, 220, rng, frame=(222, 218, 206), leaves=2, trans=0.3))
    A.put("portone_v", panel_door(280, 240, (134, 100, 70)))
    A.put("nastro", cz.vetrina(430, 130, rng, frame=(70, 72, 76), panes=4))
    A.put("vetrina_t", cz.vetrina(340, 270, rng, frame=(38, 150, 150), panes=2))
    g = Image.new("RGBA", (360, 230), (28, 104, 84, 255))         # the green shop front with its blind
    k = ImageDraw.Draw(g)
    k.rectangle([84, 16, 346, 176], fill=(116, 170, 158))
    for y in range(18, 176, 7):
        k.line([(84, y), (346, y)], fill=(94, 146, 136), width=2)
    k.rectangle([12, 16, 72, 214], fill=(44, 58, 56), outline=(150, 134, 92), width=4)
    k.rectangle([84, 16, 346, 176], outline=(98, 72, 52), width=5)
    A.put("vetrina_v", g)
    q = Image.new("RGBA", (300, 230), (150, 144, 132, 255))       # the shaded back wall of a loggia
    k = ImageDraw.Draw(q)
    k.rectangle([0, 0, 300, 46], fill=(112, 108, 100))
    k.rectangle([40, 60, 120, 230], fill=(58, 64, 68), outline=(206, 202, 192), width=5)
    k.rectangle([160, 70, 270, 160], fill=(188, 186, 178), outline=(206, 202, 192), width=5)
    A.put("loggia_s", q)
    A.put("magi", relief("magi"))
    A.put("crocifisso", relief("crocifisso"))
    A.put("madonna", relief("madonna"))
    A.put("san_martino", relief("martino"))
    A.put("intaglio", carved())
    A.put("lapide", inscription())


def etere():
    """The letters over the green shop: dark, each on a white square."""
    t = "ETEREA"
    im = Image.new("RGBA", (92 * len(t), 84), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for i, c in enumerate(t):
        d.rectangle([92 * i + 4, 4, 92 * i + 80, 80], fill=(242, 242, 238, 255))
        d.text((92 * i + 42, 42), c, font=cz.font(INTER_B, 64), fill=(38, 38, 52), anchor="mm")
    return im


def textures():
    rng = np.random.default_rng(1582)
    A = airolo.Pictures()
    airolo.finestre(A, rng)
    churches(A, rng)
    signs(A, rng)
    A, k = airolo.pack(A)
    print(f"faido: pictures at {k:.2f} of their size", flush=True)
    f = gk.files_of(A, rng)
    f["beton"] = ap.beton(rng)
    f["corsi"] = corsi(rng)
    f["legno"] = tronchi(rng)
    f["ciottoli"] = ciottoli(rng)
    return f, A


def buildings():
    import faido_case
    import faido_chiese
    import faido_paese
    return [faido_chiese.SantAndrea, *faido_chiese.CASE, *faido_case.CASE, *faido_paese.CASE, *faido_case.PROPS]


def _replace(path, text):
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(path + ".tmp", path)


def green(root, B):
    """The level's meadow and bushes go from the paved island, trees out of the walls; the plane trees come before the church."""
    import bng
    from breno import Ground
    from shapely import unary_union
    from shapely.affinity import translate
    import faido_case
    lvl = os.path.join(root, "levels", LEVEL_NAME)
    paved = Polygon(faido_case.Piazza.ISLAND).buffer(1.3)
    walls = []
    for b in B:
        if getattr(b, "P", None) is not None and b.__name__ not in ("Piazza", "Tavolini"):
            q = b()
            walls.append(Polygon([q.F.W(*p, 0)[:2] for p in q.P]).buffer(0.4) if q.F is not FAIDO.frame else translate(Polygon(q.P).buffer(0.6), *FAIDO.origin))
    walls = unary_union(walls)
    gone = 0
    for f in glob.glob(os.path.join(lvl, "forest", "*.forest4.json")):
        t = os.path.basename(f).split(".")[0]
        small = t.startswith(("edge_", "fluffy", "generi", "skin_"))
        tree = t.startswith(("tree_", "holm", "cypress"))
        if not small and not tree:
            continue
        with open(f, encoding="utf-8") as h:
            L = [x for x in h.read().splitlines() if x.strip()]
        P = np.array([json.loads(x)["pos"] for x in L], float).reshape(-1, 3)
        bad = contains_xy(walls, P[:, 0], P[:, 1]) | contains_xy(paved if small else paved.buffer(-0.5), P[:, 0], P[:, 1])
        if bad.any():
            gone += int(bad.sum())
            _replace(f, "".join(x + "\n" for x, b in zip(L, bad) if not b))
    g, rng = Ground(root, f"levels/{LEVEL_NAME}"), np.random.default_rng(1830)
    t, h0 = PLATANO
    f = os.path.join(lvl, "forest", f"{t}.forest4.json")
    with open(f, encoding="utf-8") as h:
        old = h.read()
    new = [json.dumps({"ctxid": 1, "pos": [x, y, round(float(g(x, y)) - 0.1, 3)], "rotationMatrix": bng.rot_local_x_to(rng.uniform(0, 2 * np.pi)),
                       "scale": round(h1 / h0, 4), "type": t}, separators=(",", ":")) for x, y, h1 in PLATANI]
    _replace(f, old.rstrip("\n") + "\n" + "\n".join(new) + "\n")
    print(f"faido: {gone} plants out of the paving and the walls, {len(new)} trees before the church", flush=True)


def faido_step(root, report=None):
    """report: a json file for what was done."""
    if not luoghi.places("faido") or os.path.isdir(os.path.join(root, "levels", LEVEL_NAME, "art", "shapes", GROUP)):
        print("faido: not in this level, or there already: nothing done", flush=True)
        return None
    B = buildings()
    FAIDO.made.update(b.N for b in B if b.N is not None)
    r = ck.run_step(GROUP, B, textures, root, report, origin_z=712.0, near=90.0, mats=materials)
    green(root, B)
    return r


if __name__ == "__main__":
    faido_step(sys.argv[1])
