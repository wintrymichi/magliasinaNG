"""FINISH step "corippo" (2026-12-27, michi: "vai falli tutti", number 13 of the second list): the village of Corippo in Val Verzasca,
the church, the bell tower, the house of the burghers, the inn and all the stone houses (corippo_case.py). Zone ti_0_3; nothing
elsewhere, nothing on a level that has it. Only shapes: no ground, no roads, no AI.
"""
import os
import sys

import case_kit as ck
import corippo_case as cc
import luoghi
import numpy as np
import rustici_kit as rk
from airolo import Pictures, pack
from case_kit import INTER_B, SERIF, letters
from config import LEVEL_NAME
from facciate import panel_door
from lavertezzo import orologio
from PIL import Image, ImageDraw

GROUP = "corippo"


def portico(w=230, h=295):
    """The porch of the burghers' house from outside: a door and two boards with notices on its back wall."""
    im = Image.new("RGBA", (w, h), (112, 104, 90, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, w, 70], fill=(78, 72, 62, 255))
    d.rectangle([88, 118, 146, 262], fill=(64, 46, 36, 255))
    d.rectangle([94, 126, 140, 256], fill=(78, 56, 42, 255))
    for x in (18, 160):
        d.rectangle([x, 128, x + 54, 178], fill=(98, 70, 48, 255))
        for i, c in enumerate(((228, 226, 216), (206, 216, 226), (232, 220, 190))):
            d.rectangle([x + 5 + i * 16, 134, x + 18 + i * 16, 170], fill=(*c, 255))
    d.rectangle([0, 262, w, h], fill=(140, 134, 122, 255))
    return im


def textures():
    rng = np.random.default_rng(1883)
    P = Pictures()
    rk.pictures(P, rng)
    none = (0, 0, 0, 0)
    P.put("portico", portico())
    P.put("portale", panel_door(200, 350, (74, 58, 48)))
    P.put("fresco", rk.madonna(rng))
    P.put("orologio", orologio().resize((300, 300), Image.LANCZOS))
    P.put("albergo", letters("Corippi  ALBERGO CONFUSO", 760, 104, none, (66, 52, 44, 255), INTER_B, 54))
    P.put("patriziale", letters("CASA\nPARTIZIALE", 330, 154, none, (96, 88, 76, 255), SERIF, 56))
    n = Image.new("RGBA", (90, 112), (104, 78, 56, 255))
    d = ImageDraw.Draw(n)
    d.rectangle([7, 7, 82, 104], fill=(234, 232, 224, 255))
    for y in range(20, 96, 9):
        d.line([(14, y), (int(rng.integers(46, 76)), y)], fill=(96, 98, 104, 255), width=2)
    P.put("avviso", n)
    A, _ = pack(P)
    return rk.files_of(A, rng), A


def corippo_step(root, report=None):
    """The whole village; report: a json file for what was done."""
    if not luoghi.places("corippo"):
        print("corippo: not in this level, nothing done", flush=True)
        return None
    if os.path.isdir(os.path.join(root, "levels", LEVEL_NAME, "art", "shapes", GROUP)):
        print("corippo: the level has the place already, nothing done", flush=True)
        return None
    return ck.run_step(GROUP, cc.CASE, textures, root, report, origin_z=566.0, near=130.0, mats=rk.materials)


if __name__ == "__main__":
    corippo_step(sys.argv[1])
