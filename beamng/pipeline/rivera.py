"""Rivera by hand (2026-12-26, michi: "vai tutti", number 12 of the list), FINISH step "rivera": the water park with its
membrane domes (rivera_splash.py) and slides (rivera_scivoli.py), the lower station of the Monte Tamaro gondola
(rivera_stazione.py). The line up the mountain is a step of its own (rivera_linea.py). Zone ti_0_2; nothing elsewhere,
nothing on a level that has them. The names on the signs are parodies."""
import os
import sys

import cadenazzo_kit as cz
import case_kit as ck
import gottardo_kit as gk
import luoghi
import numpy as np
import rivera_kit as rk
from airolo import Pictures, pack
from case_kit import INTER_B
from config import LEVEL_NAME
from PIL import Image, ImageDraw, ImageFilter
from rivera_scivoli import Scivoli
from rivera_splash import Parco
from rivera_stazione import Fermata, Stazione

GROUP = "rivera"
RED, YELLOW, BLUE, GREEN = (206, 40, 40), (240, 170, 40), (40, 130, 200), (70, 160, 80)
NONE = (0, 0, 0, 0)


def monte(w, h, bg, ink=(66, 70, 74)):
    """The station's name, parody: a big hand-painted M, small letters of every colour, "TAMARRO" under them."""
    im = Image.new("RGBA", (w, h), bg)
    d = ImageDraw.Draw(im)
    k = h / 300
    p = [(30, 262), (62, 60), (84, 44), (102, 64), (134, 168), (166, 60), (188, 42), (210, 64), (252, 268)]
    d.line([(x * k, y * k) for x, y in p], fill=(*RED, 255), width=int(42 * k), joint="curve")
    for x, y in p:
        d.ellipse([x * k - 21 * k, y * k - 21 * k, x * k + 21 * k, y * k + 21 * k], fill=(*RED, 255))
    f = cz.font(INTER_B, int(128 * k))
    x = 262 * k
    for c, col, dy in zip("onte", (YELLOW, BLUE, RED, GREEN), (0, 4, -10, 2)):
        d.text((x, (120 + dy) * k), c, font=f, fill=(*col, 255), anchor="lm")
        x += d.textlength(c, font=f) * 1.02
    d.text((274 * k, 228 * k), "TAMARRO", font=cz.font(INTER_B, int(70 * k)), fill=(*ink, 255), anchor="lm")
    return im


def collage(rng, w=1000, h=400):
    """The gable by the road: the name over a wall of small painted views (mountains, lake, bikes, cabins, chapel)."""
    im = Image.new("RGBA", (w, h), (236, 238, 238, 255))
    d = ImageDraw.Draw(im)
    n, r, q = 11, 4, w / 11
    for j in range(r):
        for i in range(n):
            x0, y0 = i * q + 3, h * 0.42 + j * h * 0.145 + (7 if i % 2 else 0)
            x1, y1 = x0 + q - 6, y0 + h * 0.145 - 5
            sky = ((120, 176, 224), (170, 204, 230), (236, 190, 120), (84, 140, 200))[rng.integers(4)]
            d.rectangle([x0, y0, x1, y1], fill=sky)
            a, b = rng.uniform(0.2, 0.8, 2)
            g = ((70, 120, 54), (96, 146, 62), (52, 92, 58))[rng.integers(3)]
            d.polygon([(x0, y1), (x0, y0 + (y1 - y0) * 0.6), (x0 + a * (x1 - x0), y0 + (y1 - y0) * 0.22), (x1, y0 + (y1 - y0) * 0.7), (x1, y1)], fill=g)
            t = rng.integers(5)
            cx, cy = x0 + b * (x1 - x0), y1 - 12
            if t == 0:
                d.rectangle([x0, y1 - 14, x1, y1], fill=(44, 110, 160))
            elif t == 1:
                d.rounded_rectangle([cx - 10, cy - 14, cx + 10, cy + 4], 4, fill=RED)
            elif t == 2:
                d.ellipse([cx - 12, cy - 4, cx - 2, cy + 6], outline=(20, 20, 22), width=2)
                d.ellipse([cx + 4, cy - 4, cx + 14, cy + 6], outline=(20, 20, 22), width=2)
            elif t == 3:
                d.rectangle([cx - 14, cy - 10, cx + 14, cy + 8], fill=(150, 90, 76))
    d.polygon([(0, 0), (w, 0), (w, h * 0.42), (0, h * 0.42)], fill=(240, 241, 240))
    im.alpha_composite(monte(640, 300, NONE).resize((358, 168), Image.LANCZOS), (70, 0))
    d.text((w * 0.76, h * 0.2), "Rivera\nFoppetta  1530 m", font=cz.font(INTER_B, 34), fill=(120, 124, 126), anchor="mm", align="center", spacing=8)
    return im


def splosh(w, h, bg, col, wave=(60, 170, 210)):
    im = Image.new("RGBA", (w, h), bg)
    d = ImageDraw.Draw(im)
    d.text((w * 0.03, h * 0.5), "Splosh", font=cz.font(INTER_B, int(h * 0.7)), fill=(*col, 255), anchor="lm")
    d.text((w * 0.97, h * 0.54), "& SPA", font=cz.font(INTER_B, int(h * 0.42)), fill=(*wave, 255), anchor="rm")
    return im


def banner(text, col, w=110, h=400):
    im = Image.new("RGBA", (h, w), (*col, 255))
    ImageDraw.Draw(im).text((h / 2, w / 2), text, font=cz.font(INTER_B, 62), fill="white", anchor="mm")
    return im.rotate(90, expand=True)


def textures():
    rng = np.random.default_rng(1961)
    A = Pictures()
    A.put("cartello", collage(rng))
    A.put("logo", monte(640, 300, (232, 232, 228, 255)))
    A.put("splosh", splosh(900, 180, (238, 241, 242, 255), (30, 70, 150)))
    A.put("splosh_t", splosh(700, 170, NONE, (40, 90, 170), (90, 170, 210)))
    p = Image.new("RGBA", (420, 300), (196, 120, 84, 255))         # the poster on the technical block: a face, water
    d = ImageDraw.Draw(p)
    d.ellipse([90, 40, 330, 330], fill=(226, 172, 138))
    d.chord([80, 20, 340, 240], 180, 360, fill=(92, 58, 44))
    d.rectangle([0, 230, 420, 300], fill=(60, 160, 190))
    for i in range(24):
        x = int(rng.integers(0, 420))
        y = 222 + int(rng.integers(0, 60))
        d.ellipse([x, y, x + 26, y + 20], fill=(150, 214, 226))
    d.text((210, 264), "TUFFATI!", font=cz.font(INTER_B, 52), fill="white", anchor="mm")
    A.put("poster", p.filter(ImageFilter.GaussianBlur(0.8)))
    A.put("ingresso", cz.vetrina(520, 170, rng, frame=(60, 64, 68), panes=6, trans=0.24))
    A.put("vetrata", cz.vetrina(260, 220, rng, frame=(196, 200, 200), panes=2))
    A.put("cassa", cz.vetrina(260, 200, rng, frame=(92, 90, 88), panes=2))
    A.put("nastro", cz.finestra(400, 80, rng, frame=(120, 122, 120), leaves=3, base=(58, 66, 72), sky=90))
    A.put("scuro", cz.finestra(260, 130, rng, frame=(96, 88, 80), leaves=2, blind=1.0, blind_col=(60, 58, 56)))
    A.put("basculante", cz.finestra(200, 84, rng, frame=(96, 88, 80), leaves=2))
    A.put("porta_t", cz.finestra(110, 220, rng, frame=(96, 98, 98), leaves=1, blind=1.0, blind_col=(124, 126, 124)))
    A.put("cancello", cz.finestra(260, 260, rng, frame=(88, 94, 96), leaves=4, blind=1.0, blind_col=(110, 116, 118)))
    g = Image.new("RGBA", (256, 128), (92, 96, 98, 255))
    d = ImageDraw.Draw(g)
    for y in range(0, 128, 10):
        d.rectangle([0, y, 256, y + 4], fill=(42, 44, 46))
    A.put("griglia", g)
    k = Image.new("RGBA", (110, 200), (222, 158, 28, 255))         # the ticket machine
    d = ImageDraw.Draw(k)
    d.rectangle([14, 26, 96, 84], fill=(34, 46, 60))
    d.rectangle([20, 32, 90, 60], fill=(120, 170, 200))
    d.text((55, 14), "BIGLIETTI", font=cz.font(INTER_B, 15), fill=(24, 24, 26), anchor="mm")
    for y in (98, 122, 146):
        d.rectangle([20, y, 58, y + 14], fill=(60, 58, 54))
        d.rectangle([66, y, 92, y + 14], fill=(236, 232, 220))
    A.put("macchinetta", k)
    for i, (t, c) in enumerate((("Tamarro", (196, 40, 48)), ("Monte", (222, 184, 48)), ("Tamarro", (40, 92, 172)))):
        A.put(f"bandiera_{i}", banner(t, c))
    A.put("bandiera_s", banner("Splosh", (108, 150, 184)))
    A, k = pack(A)
    print(f"rivera: pictures at {k:.2f} of their size", flush=True)
    return {**gk.files_of(A, rng), **rk.files(rng)}, A


def rivera_step(root, report=None):
    """report: a json file for what was done."""
    if not luoghi.places("rivera") or os.path.isdir(os.path.join(root, "levels", LEVEL_NAME, "art", "shapes", GROUP)):
        print("rivera: not in this level, or there already: nothing done", flush=True)
        return None
    return ck.run_step(GROUP, [Parco, Scivoli, Stazione, Fermata], textures, root, report, origin_z=471.0, near=120.0, mats=rk.materials)


if __name__ == "__main__":
    rivera_step(sys.argv[1])
