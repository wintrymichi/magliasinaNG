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
    q = Image.new("RGBA", (260, 260), (244, 242, 236, 255))
    d = ImageDraw.Draw(q)
    d.ellipse([6, 6, 254, 254], outline=(40, 40, 44, 255), width=8)
    for i in range(12):
        a = i * np.pi / 6
        d.line([(130 + 92 * np.sin(a), 130 - 92 * np.cos(a)), (130 + 114 * np.sin(a), 130 - 114 * np.cos(a))], fill=(30, 30, 34, 255), width=11 if i % 3 == 0 else 6)
    for a, r, w in ((np.radians(305), 62, 12), (np.radians(60), 96, 8)):       # ten past ten
        d.line([(130, 130), (130 + r * np.sin(a), 130 - r * np.cos(a))], fill=(24, 24, 28, 255), width=w)
    P.put("orologio", q)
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
