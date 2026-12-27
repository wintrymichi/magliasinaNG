"""FINISH step "sonogno" (2026-12-27, michi: "vai falli tutti", number 13 of the second list): the village of Sonogno at the head of Val
Verzasca, the church, the bell tower, the square with the museum and its paving, the oven, all the houses (sonogno_case.py). Zone
ti_m1_5; nothing elsewhere, nothing on a level that has it. Only shapes: no ground, no roads, no AI.
"""
import os
import sys

import cadenazzo_kit as cz
import case_kit as ck
import luoghi
import numpy as np
import rustici_kit as rk
import sonogno_case as sc
import stazioni_sotto as ss
from airolo import Pictures, pack
from case_kit import INTER_B, SERIF, letters
from config import LEVEL_NAME
from facciate import panel_door
from lavertezzo import orologio
from PIL import Image, ImageDraw

GROUP = "sonogno"


def forno(w=150, h=120):
    """The iron door of the oven between sooty stones."""
    im = Image.new("RGBA", (w, h), (52, 47, 44, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([14, 12, w - 15, h - 13], fill=(92, 62, 50, 255), outline=(30, 28, 27, 255), width=5)
    d.rectangle([w - 46, h // 2 - 4, w - 24, h // 2 + 4], fill=(34, 32, 31, 255))
    for y in (28, h - 32):
        d.rectangle([14, y, 56, y + 7], fill=(44, 40, 38, 255))
    return im


def textures():
    rng = np.random.default_rng(918)
    P = Pictures()
    rk.pictures(P, rng)
    none = (0, 0, 0, 0)
    P.put("portale", panel_door(200, 350, (74, 58, 48)))
    P.put("fresco", rk.madonna(rng))
    P.put("orologio", orologio().resize((300, 300), Image.LANCZOS))
    P.put("forno", forno())
    P.put("vetrata", cz.vetrina(260, 230, rng, frame=(52, 50, 48), panes=2))
    P.put("museo", letters("MUSEO", 230, 52, (40, 38, 37, 255), (232, 228, 218, 255), INTER_B, 38))
    P.put("artigiano", letters("ARTIGIANGATTO", 460, 70, (58, 48, 42, 255), (236, 230, 214, 255), INTER_B, 46))
    P.put("ristorante", letters("RISTORANTE ALPINISTA", 760, 90, none, (84, 46, 34, 255), SERIF, 58))
    P.put("osteria", letters("OSTERIA SPORTICCIA", 700, 90, none, (84, 46, 34, 255), SERIF, 58))
    A, _ = pack(P)
    return rk.files_of(A, rng), A


def sonogno_step(root, report=None):
    """The whole village; report: a json file for what was done."""
    if not luoghi.places("sonogno"):
        print("sonogno: not in this level, nothing done", flush=True)
        return None
    if os.path.isdir(os.path.join(root, "levels", LEVEL_NAME, "art", "shapes", GROUP)):
        print("sonogno: the level has the place already, nothing done", flush=True)
        return None
    sc.Piazza.TOP = ss.Top(root, f"levels/{LEVEL_NAME}", (-7105, 39715, -7040, 39752))
    return ck.run_step(GROUP, sc.CASE, textures, root, report, origin_z=917.0, near=130.0, mats=rk.materials)


if __name__ == "__main__":
    sonogno_step(sys.argv[1])
