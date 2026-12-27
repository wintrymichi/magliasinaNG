"""FINISH step "gurin" (2026-12-27, michi: "vai falli tutti", number 14 of the second list): the Walser village of Bosco Gurin, the church
with its tower (gurin_chiesa.py) and every house and barn round it (gurin_case.py). Zone ti_m4_4; nothing elsewhere, nothing on a level
that has it. Only houses: the ground, the lanes and the roads stay as they are.
"""
import json
import os
import sys

import cadenazzo_kit as cz
import case_kit as ck
import gurin_case as gc
import gurin_chiesa as gh
import gurin_kit as gn
import luoghi
import mogno_case as mh
import numpy as np
from airolo import Pictures, finestre, pack
from case_kit import SERIF
from config import LEVEL_NAME
from PIL import Image, ImageDraw

GROUP = gn.GROUP
PARTS = [gh.Chiesa, *gc.CASE]


def boards(w, h, col, rng, n=7, bars=(0.16, 0.76), handle=True):
    im = Image.new("RGBA", (w, h), tuple(int(c * 0.5) for c in col) + (255,))
    d = ImageDraw.Draw(im)
    for i in range(n):
        q = int(rng.integers(-12, 12))
        d.rectangle([i * w / n, 0, (i + 1) * w / n - 3, h], fill=tuple(int(c + q) for c in col) + (255,))
    for b in bars:
        d.rectangle([4, h * b, w - 4, h * b + 14], fill=tuple(int(c * 0.78) for c in col) + (255,))
    if handle:
        d.rectangle([w - 20, h * 0.5, w - 13, h * 0.62], fill=(38, 38, 40, 255))
    return im


def pictures(P, rng):
    mh.pictures(P, rng)
    white = (236, 234, 228)
    P.put("f_legno", cz.finestra(120, 130, rng, frame=white, leaves=2, curtain=0.24, trans=0.5, bar=7))      # white sashes in dark walls
    P.put("f_legno_b", cz.finestra(120, 130, rng, frame=white, leaves=2, trans=0.36, bar=7, curtain=0.18))
    P.put("f_bianca", cz.finestra(110, 124, rng, frame=white, leaves=2, trans=0.5, bar=7))
    P.put("p_stalla", boards(120, 210, (112, 88, 66), rng))
    P.put("p_fieno", boards(130, 160, (98, 74, 56), rng, 8, (0.12, 0.82), False))
    P.put("p_garage", boards(260, 210, (126, 104, 84), rng, 13, (0.02, 0.5), False))
    P.put("nero_g", Image.new("RGBA", (16, 40), (22, 22, 24, 255)))
    v = Image.new("RGBA", (110, 240), (58, 66, 74, 255))                       # the church's windows: small panes in lead
    d = ImageDraw.Draw(v)
    for y in range(0, 240, 20):
        for x in range(0, 110, 22):
            c = int(rng.integers(-14, 16))
            d.rectangle([x + 1, y + 1, x + 20, y + 18], fill=(92 + c, 104 + c, 112 + c, 255))
    P.put("vetri", v)
    P.put("rosone_g", v.crop((0, 0, 110, 110)))
    c = Image.new("RGBA", (120, 280), (26, 24, 24, 255))                       # a bell in the dark of the tower
    d = ImageDraw.Draw(c)
    d.rectangle([0, 92, 120, 104], fill=(70, 52, 38, 255))
    d.polygon([(44, 106), (76, 106), (84, 170), (96, 196), (24, 196), (36, 170)], fill=(128, 98, 54, 255))
    d.ellipse([53, 192, 67, 208], fill=(84, 66, 40, 255))
    P.put("campana", c)
    q = Image.new("RGBA", (260, 260), (222, 178, 106, 255))                    # the painted dial: a sun in a ring on an ochre square
    d = ImageDraw.Draw(q)
    d.rectangle([5, 5, 254, 254], outline=(150, 62, 48, 255), width=6)
    d.ellipse([18, 18, 242, 242], fill=(240, 234, 216, 255), outline=(140, 58, 46, 255), width=8)
    d.ellipse([42, 42, 218, 218], outline=(120, 70, 58, 255), width=3)
    for i in range(24):
        a = i * np.pi / 12
        d.line([(130, 130), (130 + 52 * np.sin(a), 130 - 52 * np.cos(a))], fill=(214, 166, 92, 255), width=5)
        if i % 2 == 0:
            d.line([(130 + 92 * np.sin(a), 130 - 92 * np.cos(a)), (130 + 108 * np.sin(a), 130 - 108 * np.cos(a))], fill=(60, 44, 42, 255), width=8 if i % 6 == 0 else 4)
    d.line([(130, 130), (130 + 84 * np.sin(5.3), 130 - 84 * np.cos(5.3))], fill=(34, 30, 32, 255), width=10)
    P.put("orologio", q)
    q = Image.new("RGBA", (150, 270), (206, 160, 132, 255))                    # the sundial: a brown drawing on pink ochre
    d = ImageDraw.Draw(q)
    d.rectangle([4, 4, 145, 265], outline=(142, 94, 74, 255), width=4)
    d.polygon([(20, 110), (52, 52), (72, 88), (98, 40), (130, 110)], outline=(158, 108, 86, 255), width=3)
    d.ellipse([18, 122, 132, 236], outline=(116, 70, 56, 255), width=11)
    for i in range(13):
        a = np.pi * i / 12
        d.line([(75, 168), (75 + 44 * np.cos(a), 168 + 44 * np.sin(a))], fill=(130, 84, 66, 255), width=2)
    d.line([(75, 168), (92, 214)], fill=(40, 36, 36, 255), width=4)
    P.put("meridiana", q)
    P.put("nicchia", Image.new("RGBA", (40, 100), (232, 218, 206, 255)))
    # what is written on the houses: a trade, or a parody of the name
    W, K = (238, 236, 228, 255), (60, 40, 30, 255)
    P.put("forno", cz.testo("Bäckerei-Panetteria", 420, 70, W, (176, 50, 44, 255), 40))
    P.put("albergo", cz.testo("HOTEL WALZER", 520, 74, (226, 218, 200, 255), K, 54, SERIF))
    P.put("osteria", cz.testo("OSTERIA DELLE ALPACHE", 760, 74, (226, 218, 200, 255), K, 48, SERIF))
    P.put("rovina", cz.testo("RISTORANTE ROVINA", 560, 74, (226, 218, 200, 255), K, 48, SERIF))
    P.put("museo", cz.testo("Walserhaus  1386", 360, 60, (112, 84, 62, 255), (236, 226, 204, 255), 38, SERIF))
    P.put("spaccio", cz.testo("COUP  alimentari", 380, 64, (226, 92, 40, 255), (250, 246, 238, 255), 42))
    p = boards(200, 340, (96, 62, 42), rng, 8, (), False)
    d = ImageDraw.Draw(p)
    for x in (14, 108):
        for y0, y1 in ((60, 170), (190, 320)):
            d.rectangle([x, y0, x + 78, y1], outline=(62, 38, 26, 255), width=7)
    d.rectangle([97, 0, 103, 340], fill=(48, 30, 22, 255))
    P.put("portale", p)


def textures():
    rng = np.random.default_rng(1253)
    P = Pictures()
    finestre(P, rng)
    pictures(P, rng)
    A, _ = pack(P)
    return gn.files_of(A, rng), A


def gurin_step(root, report=None):
    """The whole village; report: a json file for what was done."""
    if not luoghi.places("gurin"):
        print("gurin: not in this level, nothing done", flush=True)
        return None
    if os.path.isdir(os.path.join(root, "levels", LEVEL_NAME, "art", "shapes", GROUP)):
        print("gurin: the level has the place already, nothing done", flush=True)
        return None
    ck.run_step(GROUP, PARTS, textures, root, report, origin_z=1500.0, near=130.0, mats=gn.materials)
    return json.load(open(report)) if report else {}


if __name__ == "__main__":
    gurin_step(sys.argv[1])
