"""Airolo by hand (2026-12-26, michi: "vai tutti", number 5 of the list), two FINISH steps: "airolo", the village
(airolo_paese.py), and "airolo_portale", the south portal of the Gotthard road tunnel (airolo_portale.py), after "tunnels":
it is fitted to the two mouths it finds in the level. Zone ti_m3_7; nothing elsewhere, nothing on a level that has them."""
import os
import sys

import airolo_portale as ap
import cadenazzo_kit as cz
import case_kit as ck
import gottardo_kit as gk
import luoghi
import numpy as np
from airolo_dintorni import DINTORNI
from case_kit import INTER_B, SERIF
from config import LEVEL_NAME
from da_renato import Atlas
from PIL import Image, ImageDraw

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
    return None


if __name__ == "__main__":
    airolo_step(sys.argv[1])
    portale_step(sys.argv[1])
