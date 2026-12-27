"""The white boulders in the two arms of the Ticino at Giornico (step "giornico"): where they lie and how large they are, read once
from swisstopo's orthophoto and height model (find -> dati/giornico_sassi.json, only positions and widths, no picture); put
into the level as BeamNG's own rocks (stones).

    python giornico_sassi.py find SURVEY.npz DIR...   # DIR: a photo set of foto_libere.py with ortho.jpg / ortho.json
"""
import json
import math
import os
import sys

import numpy as np
from config import LEVEL_NAME
from scipy import ndimage as ndi

DATA = os.path.join(os.path.dirname(__file__), "..", "dati", "giornico_sassi.json")
CELL = 0.125                                    # m: the picture is read at this
WIDE = (0.7, 5.0)                               # m, the widths that count
OVER, REACH = 2.4, 22.0                         # m: a stone lies less than OVER above the lowest ground within REACH of it, in the river bed
TOP = 383.4                                     # and lower than this: the island's lane and the roads are higher


def low_ground(npz):
    """Whether a level point lies in the river bed, from the survey's ground."""
    z = np.load(npz)
    x0, y0, _, _ = z["box"]
    h = z["dtm"]
    bed = h < ndi.minimum_filter(h, int(2 * REACH / 0.5) + 1) + OVER
    bed &= h < TOP
    return lambda x, y: bed[np.clip(((y - y0) / 0.5).astype(int), 0, h.shape[0] - 1), np.clip(((x - x0) / 0.5).astype(int), 0, h.shape[1] - 1)]


def find(npz, dirs):
    """[x, y, width] of the stones in all the pictures: the middles of the pale grey patches, the widest first."""
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    bed, out = low_ground(npz), []
    for d in dirs:
        o = json.load(open(os.path.join(d, "ortho.json")))
        n, m = round((o["x1"] - o["x0"]) / CELL), round((o["y1"] - o["y0"]) / CELL)
        a = np.asarray(Image.open(os.path.join(d, "ortho.jpg")).convert("RGB").resize((n, m), Image.BOX), np.float32)[::-1]
        v = ndi.gaussian_filter(a.mean(2), 0.7)
        pale = (v > 150) & (v > ndi.uniform_filter(v, 41) - 4) & ((a.max(2) - a.min(2)) / (a.max(2) + 1) < 0.2)
        r = ndi.distance_transform_edt(pale) * CELL
        top = (r == ndi.maximum_filter(r, 5)) & (r > WIDE[0] / 2)
        for j, i in sorted(zip(*np.nonzero(top)), key=lambda p: -r[p]):
            x, y, w = o["x0"] + (i + 0.5) * CELL, o["y0"] + (j + 0.5) * CELL, min(2.2 * float(r[j, i]), WIDE[1])
            if all(math.hypot(x - p, y - q) > 0.5 * (w + s) for p, q, s in out) and bed(np.array([x]), np.array([y]))[0]:
                out.append((x, y, w))
    return [[round(x, 1), round(y, 1), round(w, 1)] for x, y, w in sorted(out)]


def stones(root, ground, keep_out):
    """The stones of the data file as items of the forest; ground(x, y): the terrain; keep_out: a plan polygon without them."""
    import bng
    import shapely
    from gottardo_rocce import KINDS
    from lugano_lago import _replace
    rng = np.random.default_rng(1167)
    fo = os.path.join(root, "levels", LEVEL_NAME, "forest")
    add, n = {}, 0
    for x, y, w in json.load(open(DATA))["stones"]:
        if shapely.contains_xy(keep_out, x, y):
            continue
        near = [q for q in KINDS if 0.55 < w / q[1] < 1.7] or [min(KINDS, key=lambda q: abs(math.log(w / q[1])))]
        kind, size = near[int(rng.integers(len(near)))]
        s = float(np.clip(w / size, 0.45, 2.0))
        q = 0.4 * s * size
        foot = min(ground(x + a, y + b) for a, b in ((0, 0), (q, 0), (-q, 0), (0, q), (0, -q))) + 0.16 * s
        add.setdefault(kind, []).append({"ctxid": 1, "pos": [x, y, round(foot, 3)], "rotationMatrix": bng.rot_local_x_to(float(rng.uniform(0, 2 * math.pi))),
                                         "scale": round(s, 3), "type": kind})
    for kind, rows in add.items():
        f = os.path.join(fo, f"{kind}.forest4.json")
        if os.path.exists(f):                                     # a level without this rock goes without it
            _replace(f, open(f).read().rstrip("\n") + "\n" + "".join(json.dumps(o, separators=(",", ":")) + "\n" for o in rows))
            n += len(rows)
    return n


if __name__ == "__main__":
    if sys.argv[1:2] != ["find"] or len(sys.argv) < 4:
        sys.exit(__doc__)
    S = find(sys.argv[2], sys.argv[3:])
    with open(DATA, "w") as f:
        json.dump({"source": "SWISSIMAGE, swissALTI3D (swisstopo), read by giornico_sassi.py find", "stones": S}, f, separators=(",", ":"))
    print(len(S), "stones")
