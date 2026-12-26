"""FINISH step "lavertezzo" (2026-12-26, michi: number 4 of the Ticino places by hand): the Ponte dei Salti
(lavertezzo_ponte.py), the gorge of the Verzasca with its pale rock and green pools (lavertezzo_gola.py), the church, its
tower and the stone houses of the village (lavertezzo_chiesa.py, lavertezzo_case.py). Zone ti_0_4; nothing elsewhere,
nothing on a level that has it."""
import json
import os
import sys

import bng
import cadenazzo_kit as cz
import case_kit as ck
import lavertezzo_kit as lk
import luoghi
import numpy as np
from case_kit import INTER_B, SERIF
from config import LEVEL_NAME
from da_renato import Atlas
from facciate import panel_door
from PIL import Image, ImageDraw, ImageFilter

GROUP = lk.GROUP


def boards(k, w, h, rng, base):
    for x in range(0, w, 20):
        c = int(rng.integers(-9, 9))
        k.rectangle([x, 0, x + 18, h], fill=(*(v + c for v in base), 255))


def textures():
    rng = np.random.default_rng(4)
    A = Atlas(2048)
    brown, white, none = (98, 66, 46), (226, 222, 212), (0, 0, 0, 0)
    A.put("fin", cz.finestra(170, 240, rng, frame=brown, leaves=2, trans=0.4, curtain=0.25))
    A.put("fin_s", cz.finestra(120, 140, rng, frame=(82, 60, 46), leaves=1, base=(34, 34, 34), sky=14))
    A.put("fin_b", cz.finestra(170, 240, rng, frame=white, leaves=2, trans=0.4, curtain=0.3))
    A.put("vetrata", cz.vetrina(220, 370, rng, frame=brown, panes=2, trans=0.24, inside=None, base=(44, 46, 48), sky=20))
    A.put("porta", panel_door(180, 370, (92, 62, 44), leaves=1))
    A.put("portone", panel_door(260, 480, (84, 44, 34)))
    A.put("vetro", ck.glass(200, 240, rng, base=(38, 40, 44), sky=18))
    p = Image.new("RGBA", (260, 370), (*brown, 255))
    boards(ImageDraw.Draw(p), 260, 370, rng, (100, 72, 52))
    A.put("porta_l", p)
    A.put("affresco", affresco(rng))
    A.put("madonna", madonna(rng))
    A.put("orologio", orologio())
    A.put("grata", grata(rng))
    A.put("ins_posta", cz.testo("RISTORANTE DELLA PASTA", 900, 100, none, (92, 50, 36, 255), 64, SERIF, spacing=4))
    A.put("ins_osteria", cz.testo("OSTERIA SCONFITTA", 860, 100, none, (84, 46, 34, 255), 68, SERIF, spacing=6))
    A.put("ins_grotto", cz.testo("GROTTO AL TUFFO", 700, 130, (112, 80, 56, 255), (240, 230, 206, 255), 72, SERIF, border=(70, 48, 34, 255)))
    A.put("ins_lana", cz.testo("CASA DELLA RANA", 520, 100, (58, 56, 54, 255), (226, 224, 216, 255), 46, INTER_B).rotate(90, expand=True))
    A.put("cartello", cartello())
    f = Image.new("RGBA", (180, 180), (214, 30, 38, 255))
    k = ImageDraw.Draw(f)
    k.rectangle([74, 36, 106, 144], fill="white")
    k.rectangle([36, 74, 144, 106], fill="white")
    A.put("bandiera_ch", f)
    return lk.files_of(A, rng), A


def cartello():
    """The board by the bridge: the river can rise at once (in our own words)."""
    im = Image.new("RGBA", (420, 420), (246, 246, 240, 255))
    k = ImageDraw.Draw(im)
    k.rectangle([4, 4, 415, 415], outline=(196, 30, 34), width=12)
    k.polygon([(210, 36), (300, 186), (120, 186)], fill=(250, 206, 40), outline=(30, 30, 30))
    k.line([(168, 150), (190, 138), (212, 150), (234, 138), (256, 150)], fill=(30, 30, 30), width=8)
    k.line([(210, 80), (210, 118)], fill=(30, 30, 30), width=9)
    im.alpha_composite(cz.testo("PERICOLO!\nIl fiume sale\nall'improvviso", 400, 200, (0, 0, 0, 0), (30, 30, 34, 255), 48, INTER_B), (10, 204))
    return im


def soft(rng, w, h, cols, n=70):
    """Clouds of faded paint."""
    im = Image.new("RGB", (w, h), cols[0])
    k = ImageDraw.Draw(im)
    for _ in range(n):
        x, y, r = rng.integers(0, w), rng.integers(0, h), rng.integers(w // 14, w // 4)
        k.ellipse([x - r, y - r * 0.7, x + r, y + r * 0.7], fill=tuple(int(v) for v in np.array(cols[rng.integers(len(cols))]) + rng.integers(-8, 8)))
    return im.filter(ImageFilter.GaussianBlur(w / 40))


def figure(k, x, y, s, robe, veil):
    k.ellipse([x - 0.16 * s, y - 0.2 * s, x + 0.16 * s, y + 0.16 * s], fill=veil)
    k.ellipse([x - 0.1 * s, y - 0.12 * s, x + 0.1 * s, y + 0.13 * s], fill=(214, 172, 140))
    k.polygon([(x - 0.14 * s, y + 0.13 * s), (x + 0.14 * s, y + 0.13 * s), (x + 0.42 * s, y + 1.0 * s), (x - 0.42 * s, y + 1.0 * s)], fill=robe)


def affresco(rng):
    """The faded fresco of the lunette: the Madonna among angels and clouds."""
    im = soft(rng, 420, 340, [(206, 196, 176), (188, 184, 176), (216, 190, 160), (196, 170, 146), (170, 178, 184)])
    k = ImageDraw.Draw(im)
    figure(k, 210, 110, 170, (176, 122, 104), (132, 142, 154))
    for x, y in ((90, 200), (330, 200), (130, 110), (296, 112)):
        k.ellipse([x - 15, y - 16, x + 15, y + 16], fill=(212, 174, 144))
        k.ellipse([x - 32, y + 12, x + 32, y + 64], fill=(196, 160, 118))
    im = im.filter(ImageFilter.GaussianBlur(5))
    a = np.asarray(im, float) + rng.normal(0, 7, (340, 420, 1))
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")


def madonna(rng):
    im = soft(rng, 260, 400, [(212, 150, 70), (222, 178, 96), (196, 120, 60)])
    k = ImageDraw.Draw(im)
    k.ellipse([70, 30, 190, 150], fill=(238, 206, 110))
    figure(k, 130, 96, 260, (156, 40, 46), (40, 64, 120))
    figure(k, 160, 190, 100, (226, 206, 170), (150, 100, 60))
    im = im.filter(ImageFilter.GaussianBlur(1.6)).convert("RGBA")
    ImageDraw.Draw(im).rectangle([0, 0, 259, 399], outline=(150, 70, 56, 255), width=14)
    return im


def orologio():
    """The dial of the tower with its Roman figures."""
    import math
    S = 480
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    k = ImageDraw.Draw(im)
    k.ellipse([4, 4, S - 5, S - 5], fill=(226, 218, 200, 255), outline=(66, 58, 50, 255), width=8)
    k.ellipse([104, 104, S - 105, S - 105], outline=(120, 108, 94, 255), width=4)
    for i, t in enumerate(("XII", "I", "II", "III", "IIII", "V", "VI", "VII", "VIII", "IX", "X", "XI")):
        g = cz.testo(t, 110, 70, (0, 0, 0, 0), (52, 44, 38, 255), 46, SERIF).rotate(-30 * i, expand=True, resample=Image.BICUBIC)
        a = math.radians(30 * i)
        im.alpha_composite(g, (int(S / 2 + 184 * math.sin(a) - g.width / 2), int(S / 2 - 184 * math.cos(a) - g.height / 2)))
    for h, r, w in ((10.17, 120, 14), (2.0, 176, 9)):
        a = math.radians(30 * h)
        k.line([(S / 2 - 26 * math.sin(a), S / 2 + 26 * math.cos(a)), (S / 2 + r * math.sin(a), S / 2 - r * math.cos(a))], fill=(40, 34, 30, 255), width=w)
    k.ellipse([S / 2 - 14, S / 2 - 14, S / 2 + 14, S / 2 + 14], fill=(40, 34, 30, 255))
    return im


def grata(rng):
    """The niche of the ossuary: a painting in the arch, a wooden lattice under it."""
    im = Image.new("RGBA", (400, 440), (54, 48, 44, 255))
    im.paste(affresco(rng).resize((400, 190)), (0, 0))
    k = ImageDraw.Draw(im)
    for i in range(-12, 26):
        k.line([(i * 34, 190), (i * 34 + 250, 440)], fill=(120, 74, 52, 255), width=7)
        k.line([(i * 34, 190), (i * 34 - 250, 440)], fill=(108, 66, 46, 255), width=7)
    k.rectangle([0, 182, 400, 198], fill=(112, 70, 50, 255))
    return im


def pieces():
    import lavertezzo_case
    import lavertezzo_chiesa
    import lavertezzo_ponte
    return [*lavertezzo_ponte.PIECES, *lavertezzo_chiesa.PIECES, *lavertezzo_case.PIECES]


def lavertezzo_step(root, report=None):
    """The whole place; report: a json file for what was done."""
    if not luoghi.places("lavertezzo"):
        print("lavertezzo: not in this level, nothing done", flush=True)
        return None
    lv = f"levels/{LEVEL_NAME}"
    if os.path.isdir(os.path.join(root, lv, "art", "shapes", GROUP)):
        print("lavertezzo: the level has the place already, nothing done", flush=True)
        return None
    from cadenazzo_strada import write
    from lavertezzo_gola import gorge_in
    from lavertezzo_chiesa import lower, old_square
    from lavertezzo_ponte import old_bridge
    rep = {"gorge": gorge_in(root)}
    rep["ground_square"] = lower(root)
    zi = bng.LevelFiles(root)
    new, rep["old_pieces"] = lk.clean(zi, lv, lambda c, grp: old_bridge(c, grp) | old_square(c, grp))
    write(zi, new)
    rep["triangles"] = ck.run_step(GROUP, pieces(), textures, root, None, origin_z=540.0, near=90.0, mats=lk.materials)
    if report:
        json.dump(rep, open(report, "w"), indent=1, default=str)
    return rep


if __name__ == "__main__":
    lavertezzo_step(sys.argv[1])
