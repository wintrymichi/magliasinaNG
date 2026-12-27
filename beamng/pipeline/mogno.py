"""FINISH step "mogno" (2026-12-27, michi: "vai falli tutti", number 10 of the second list): the church of Mario Botta at Mogno in Val
Lavizzara with its court and square (mogno_chiesa.py) and the houses of the village round it (mogno_case.py). Zone ti_m2_6; nothing
elsewhere, nothing on a level that has it.

First the ground: the terrain goes under the new floors, the old yards and walls are cut along them (stazioni_sotto.clear), plants and
the level's own street objects on them go. Then the shapes (case_kit.run_step).
"""
import json
import os
import sys

import bng
import case_kit as ck
import luoghi
import mogno_case as mh
import mogno_chiesa as mc
import mogno_kit as mk
import numpy as np
import shapely
import stazioni_sotto as ss
from airolo import Pictures, finestre, pack
from config import LEVEL_NAME
from generoso_kit import clear_plants
from PIL import Image, ImageDraw
from shapely.affinity import translate

GROUP = mk.GROUP
PARTS = [*mc.PARTS, *mh.CASE]


def door(w=300, h=360):
    """The glass front of the church under its arches: dark, the chequered apse shows through."""
    im = Image.new("RGBA", (w, h), (16, 17, 19, 255))
    d = ImageDraw.Draw(im)
    for i in range(9):
        for j in range(9):
            if (i + j) % 2:
                d.rectangle([w * 0.36 + i * 9, h * 0.42 + j * 9, w * 0.36 + i * 9 + 8, h * 0.42 + j * 9 + 8], fill=(74, 72, 68, 255))
    for y in range(0, h, 24):
        d.line([(0, y), (w, y)], fill=(44, 45, 48, 255), width=3)
    for x in (0, w * 0.31, w * 0.69, w - 6):
        d.rectangle([x, 0, x + 6, h], fill=(38, 39, 42, 255))
    return im


def shed(w=370, h=280):
    """A garage from outside: the light ends a step behind its mouth."""
    y, x = np.mgrid[0:h, 0:w]
    v = 26 + 40 * np.clip((y - h * 0.72) / (h * 0.28), 0, 1) ** 2 - 8 * (np.abs(x - w / 2) > w * 0.36)
    im = Image.fromarray(np.stack([v * 1.05, v, v * 0.92, np.full_like(v, 255)], -1).clip(0, 255).astype(np.uint8), "RGBA")
    d = ImageDraw.Draw(im)
    for i in range(7):                                            # fire wood at the back
        for j in range(5):
            d.ellipse([30 + i * 18, 168 + j * 13, 44 + i * 18, 180 + j * 13], fill=(66, 54, 42, 255))
    return im


def textures():
    rng = np.random.default_rng(1996)
    P = Pictures()
    finestre(P, rng)
    P.put("porta", door())
    P.put("rimessa", shed())
    mh.pictures(P, rng)
    A, _ = pack(P)
    return mk.files_of(A, rng), A


def decks(z):
    """The new floors for stazioni_sotto: z the square's heights."""
    s = mc.shapes()
    out = [ss.Deck(s["court"].union(s["church"]).buffer(0.25), mc.COURT - 0.05), ss.Deck(s["square"], np.vectorize(z)),
           ss.Deck(s["stairs"], mc.COURT + 0.1), ss.Deck(s["passage"], lambda u, v: mc.COURT + np.clip(((np.stack([u, v], -1) - mc.S0) @ mc.SD - 1.6) / 7.6, 0, 1) * 3.1 - 0.15)]
    for d in out:
        d.hi, d.lo, d.carve, d.close = 6.0, 3.0, 5.0, False                     # the old village walls and yards there all go
    return out


def level(g):
    return translate(g, *mk.MOGNO.origin)


def furniture(root, area):
    """The level's own objects (benches, bins, bags) on `area` (level coordinates) go; their names."""
    zi, gone = bng.LevelFiles(root), []
    for f in zi.namelist():
        if not f.endswith("items.level.json") or "/MissionGroup/" not in f:
            continue
        rows = zi.read(f).decode("utf-8").splitlines()
        keep = []
        for ln in rows:
            o = json.loads(ln) if ln.strip() else {}
            p = o.get("position")
            if o.get("class") == "TSStatic" and p and not o.get("shapeName", "").lstrip("/").startswith(f"levels/{LEVEL_NAME}") and area.contains(shapely.Point(p[:2])):
                gone.append(o["shapeName"].rsplit("/", 1)[-1])
            else:
                keep.append(ln)
        if len(keep) < len(rows):
            ss._replace(zi.path(f), ("\n".join(keep) + "\n").encode("utf-8"))
    return gone


def mogno_step(root, report=None):
    """The whole place; report: a json file for what was done."""
    if not luoghi.places("mogno"):
        print("mogno: not in this level, nothing done", flush=True)
        return None
    if os.path.isdir(os.path.join(root, "levels", LEVEL_NAME, "art", "shapes", GROUP)):
        print("mogno: the level has the place already, nothing done", flush=True)
        return None
    lv = f"levels/{LEVEL_NAME}"
    P = mc.Piazza
    P.ROAD = ss.Top(root, lv, (-16700, 48494, -16676, 48540))
    P.TOP_S = P.ROAD(-16690.0, 48497.6) + 0.02
    D = decks(P().z)
    area = level(P().outline())
    rep = {"plants": clear_plants(root, area), "furniture": furniture(root, area)}
    rep["ground"] = ss.clear(root, lv, mk.MOGNO.frame, D, GROUP)
    ck.run_step(GROUP, PARTS, textures, root, None, origin_z=1182.0, near=130.0, mats=mk.materials)
    if report:
        json.dump(rep, open(report, "w"), indent=1, default=str)
    print("mogno:", rep["plants"], "plants,", rep["furniture"], flush=True)
    return rep


if __name__ == "__main__":
    mogno_step(sys.argv[1])
