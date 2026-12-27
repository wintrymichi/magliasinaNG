"""Giornico by hand (2026-12-27, michi: "vai falli tutti", number 7 of the second list), FINISH step "giornico": the church of
San Nicolao (giornico_nicolao.py), the two medieval bridges (giornico_ponti.py). Zone ti_0_6; nothing elsewhere, nothing on a level that has it."""
import json
import os
import sys

import case_kit as ck
import cadenazzo_kit as cz
import giornico_kit as gg
import luoghi
import numpy as np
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


def textures():
    rng = np.random.default_rng(1168)
    A = Atlas(2048)
    A.put("nero", Image.new("RGBA", (24, 48), (24, 24, 26, 255)))
    A.put("feritoia", leaded(60, 200, rng, ((66, 74, 84), (80, 84, 86)), 12))
    A.put("campana", bell(110, 300))
    A.put("portale", studded(240, 390, rng, (84, 60, 46)))
    A.put("porta_c", studded(200, 360, rng))
    return gg.files_of(A, rng), A


def pieces():
    import giornico_nicolao
    import giornico_ponti
    return [*giornico_ponti.PIECES, *giornico_nicolao.PIECES]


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
    rep["triangles"] = ck.run_step(GROUP, pieces(), textures, root, None, origin_z=385.0, near=90.0, mats=gg.materials)
    if report:
        json.dump(rep, open(report, "w"), indent=1, default=str)
    return rep


if __name__ == "__main__":
    giornico_step(sys.argv[1])
