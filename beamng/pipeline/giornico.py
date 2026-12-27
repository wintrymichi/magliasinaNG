"""Giornico by hand (2026-12-27, michi: "vai falli tutti", number 7 of the second list), FINISH step "giornico": the church of
San Nicolao (giornico_nicolao.py), the two medieval bridges and the one of Via Stazione (giornico_ponti.py), the chapel and the
grotto's terrace on the island (giornico_isola.py), houses (giornico_paese.py), the boulders of the river (giornico_sassi.py). Zone ti_0_6; nothing elsewhere, nothing on a level that has it."""
import json
import os
import sys

import case_kit as ck
import cadenazzo_kit as cz
import giornico_kit as gg
import giornico_paese
import giornico_sassi
import luoghi
import numpy as np
import shapely
from biasca import bell, leaded
from config import LEVEL_NAME
from da_renato import Atlas
from PIL import Image, ImageDraw

GROUP = gg.GROUP


def studded(w, h, rng, base=(52, 38, 32), rows=9):
    """A door of dark planks with rows of nails between iron bands."""
    im = Image.new("RGBA", (w, h), (*base, 255))
    k = ImageDraw.Draw(im)
    for x in range(0, w, 26):
        c = int(rng.integers(-8, 9))
        k.rectangle([x, 0, x + 24, h], fill=(*(v + c for v in base), 255))
    for i in range(rows):
        y = (i + 0.5) * h / rows
        k.rectangle([0, y - 3, w, y + 3], fill=(34, 28, 27, 255))
        for x in range(10, w, 20):
            k.ellipse([x - 4, y - 4, x + 4, y + 4], fill=(96, 90, 86, 255))
    k.rectangle([w // 2 - 2, 0, w // 2 + 2, h], fill=(18, 15, 14, 255))
    return im


def nicchia(w, h, rng):
    """The inside of the chapel behind its grate: a wall painted light blue, a wooden crucifix, flowers."""
    im = Image.new("RGBA", (w, h), (104, 140, 162, 255))
    k = ImageDraw.Draw(im)
    k.rectangle([0, 0, w, h * 0.3], fill=(84, 118, 140, 255))
    k.rectangle([0, h * 0.8, w, h], fill=(158, 154, 144, 255))
    wood, body = (62, 42, 30, 255), (150, 112, 84, 255)
    k.rectangle([w * 0.47, h * 0.1, w * 0.53, h * 0.74], fill=wood)
    k.rectangle([w * 0.28, h * 0.22, w * 0.72, h * 0.27], fill=wood)
    k.line([(w * 0.31, h * 0.21), (w * 0.5, h * 0.29), (w * 0.69, h * 0.21)], fill=body, width=9)
    k.line([(w * 0.5, h * 0.28), (w * 0.49, h * 0.47), (w * 0.51, h * 0.66)], fill=body, width=17)
    k.ellipse([w * 0.46, h * 0.19, w * 0.54, h * 0.28], fill=body)
    for x in (0.2, 0.8):
        for _ in range(60):
            a, b = rng.normal(x * w, 13), rng.normal(h * 0.68, 11)
            c = [(196, 60, 74), (226, 210, 190), (74, 104, 58)][int(rng.integers(3))]
            k.ellipse([a - 5, b - 5, a + 5, b + 5], fill=(*c, 255))
    return im


def textures():
    rng = np.random.default_rng(1168)
    A = Atlas(2048)
    A.put("nero", Image.new("RGBA", (24, 48), (24, 24, 26, 255)))
    A.put("feritoia", leaded(60, 200, rng, ((66, 74, 84), (80, 84, 86)), 12))
    A.put("campana", bell(110, 300))
    A.put("nicchia", nicchia(300, 350, rng))
    r = Image.new("RGBA", (256, 110), (0, 0, 0, 0))              # two metres of railing
    for x in range(8, 256, 16):
        ImageDraw.Draw(r).rectangle([x, 0, x + 2, 110], fill=(150, 154, 156, 255))
    A.put("ringhiera", r)
    A.put("portale", studded(240, 390, rng, (84, 60, 46)))
    A.put("porta_c", studded(200, 360, rng))
    giornico_paese.pictures(A, rng)
    return gg.files_of(A, rng), A


def pieces():
    import giornico_isola
    import giornico_nicolao
    import giornico_ponti
    return [*giornico_ponti.PIECES, *giornico_isola.PIECES, *giornico_nicolao.PIECES, *giornico_paese.PIECES]


def giornico_step(root, report=None):
    """The whole place; report: a json file for what was done."""
    if not luoghi.places("giornico") or os.path.isdir(os.path.join(root, "levels", LEVEL_NAME, "art", "shapes", GROUP)):
        print("giornico: not in this level, or there already: nothing done", flush=True)
        return None
    import bng
    import lavertezzo_kit as lk
    from cadenazzo_strada import write
    from giornico_ponti import old_bridges
    lv = f"levels/{LEVEL_NAME}"
    zi = bng.LevelFiles(root)
    new, gone = lk.clean(zi, lv, old_bridges, centre=gg.ORIGIN, reach=900.0)
    write(zi, new)
    rep = {"old_pieces": gone}
    B = pieces()
    giornico_paese.GIORNICO.made.update(b.N for b in B if getattr(b, "N", None) is not None)
    rep["triangles"] = ck.run_step(GROUP, B, textures, root, None, origin_z=385.0, near=90.0, mats=gg.materials)
    G = ck.Ground(root, lv)
    made = [b() for b in B]
    keep = shapely.unary_union([gg.level(b, b.feet() if hasattr(b, "feet") else None) for b in made])
    rep["stones"] = giornico_sassi.stones(root, G, keep)
    if report:
        json.dump(rep, open(report, "w"), indent=1, default=str)
    return rep


if __name__ == "__main__":
    giornico_step(sys.argv[1])
