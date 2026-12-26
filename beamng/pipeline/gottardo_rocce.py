"""The granite of the Gotthard Pass: where the bare slabs and the boulders lie, read once from swisstopo's orthophoto
(find -> dati/gottardo_rocce.json, only squares and positions, no picture), and put into the level (rocks): the slabs as
the terrain layer Rock, the boulders as BeamNG's own rocks, the trees that do not grow at 2100 m away.

    python gottardo_rocce.py find DIR...   # DIR: a photo set of foto_libere.py with ortho.jpg / ortho.json
"""
import glob
import json
import math
import os
import sys

import numpy as np
from config import LEVEL_NAME
from scipy import ndimage as ndi

DATA = os.path.join(os.path.dirname(__file__), "..", "dati", "gottardo_rocce.json")
CELL = 0.25                                    # m: the picture is read at this
SQ = 1.5                                       # m: the squares of the slabs (the terrain's)
BLOCK = (1.2, 16.0)                            # m2 seen from above of a boulder
NAKED = ("Grass", "GrassVerge", "GardenGrass", "GardenGrassVerge", "Moss", "Bank", "ForestFloor", "ForestFloorVerge")
TREES = ("tree_", "cypress_", "far_", "skin_generibush", "skin_fluffy_bush")
# BeamNG's boulders, the width of each in m (rock_faces.py has their boxes)
KINDS = (("italy_rockface_small_2", 1.0), ("italy_rockface_small_1", 1.15), ("italy_rockface_boulder_4", 2.0), ("italy_rockface_boulder_3", 2.8),
         ("italy_rockface_boulder_2", 2.75), ("italy_rockface_boulder_1", 2.75))
BOX = (-25100.0, 61500.0, -23700.0, 63200.0)   # where the trees go


def find(dirs):
    """Slabs [[ix, iy]...] on multiples of SQ and boulders [x, y, m2] of all the pictures."""
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    slab, blocks, seen = set(), [], []
    for d in dirs:
        o = json.load(open(os.path.join(d, "ortho.json")))
        n, m = round((o["x1"] - o["x0"]) / CELL), round((o["y1"] - o["y0"]) / CELL)
        a = np.asarray(Image.open(os.path.join(d, "ortho.jpg")).convert("RGB").resize((n, m), Image.BOX), np.float32)[::-1]
        v = a.mean(2)
        k = ndi.binary_opening((v > 135) & ((a.max(2) - a.min(2)) / (a.max(2) + 1) < 0.27))
        lab, c = ndi.label(k)
        size = ndi.sum_labels(k, lab, np.arange(c + 1)) * CELL ** 2
        inside = lambda x, y: any(b[0] <= x < b[2] and b[1] <= y < b[3] for b in seen)
        for i, (y, x) in enumerate(ndi.center_of_mass(k, lab, np.arange(1, c + 1)), 1):
            p = (o["x0"] + x * CELL, o["y0"] + y * CELL)
            if BLOCK[0] <= size[i] <= BLOCK[1] and not inside(*p):
                blocks.append([round(p[0], 1), round(p[1], 1), round(float(size[i]), 1)])
        s = round(SQ / CELL)
        big = (k & (size[lab] > BLOCK[1])).astype(np.float32)
        q = ndi.uniform_filter(big, s)[s // 2::s, s // 2::s]
        for j, i in zip(*np.nonzero(q > 0.5)):
            x, y = o["x0"] + (i + 0.5) * SQ, o["y0"] + (j + 0.5) * SQ
            if not inside(x, y):
                slab.add((math.floor(x / SQ), math.floor(y / SQ)))
        seen.append((o["x0"], o["y0"], o["x1"], o["y1"]))
    return sorted(slab), sorted(blocks)


def pack(slab):
    """Runs [iy, ix0, n] of the squares, row by row."""
    out = []
    for ix, iy in sorted(slab, key=lambda p: (p[1], p[0])):
        if out and out[-1][0] == iy and out[-1][1] + out[-1][2] == ix:
            out[-1][2] += 1
        else:
            out.append([iy, ix, 1])
    return out


def rocks(root, keep_out=None):
    """The slabs and the boulders of the data file in the level; keep_out: a plan polygon without them (the houses)."""
    import bng
    import shapely
    import stazione_ponte_tresa as spt
    from lugano_lago import _replace
    from stazioni_sotto import _replace as put_bytes
    data = json.load(open(DATA))
    lv = f"levels/{LEVEL_NAME}"
    zi = bng.LevelFiles(root)
    ter = spt.Terrain(zi, lv)
    runs = data["slabs"]
    x0, x1 = min(r[1] for r in runs) * SQ, max(r[1] + r[2] for r in runs) * SQ
    y0, y1 = min(r[0] for r in runs) * SQ, max(r[0] for r in runs) * SQ + SQ
    r, c, X, Y, H = ter.window((x0 - 6, y0 - 6, x1 + 6, y1 + 6))
    L = ter.lay[r, c]
    ids = [ter.names.index(n) for n in NAKED if n in ter.names]
    soft = np.isin(L, ids + [ter.names.index("Rock")])
    free = soft & ndi.binary_erosion(soft | (L == ter.names.index("Mud")), iterations=2)       # 3 m from roads and yards, up to the shores
    if keep_out is not None:
        free &= ~shapely.contains_xy(keep_out, X, Y)
    want = np.zeros(X.shape, bool)
    for iy, ix, n in runs:
        j = int(round(((iy + 0.5) * SQ - Y[0, 0]) / ter.sq))
        i = int(round(((ix + 0.5) * SQ - X[0, 0]) / ter.sq))
        want[j, i:i + n] = True
    want &= free
    lab, k = ndi.label(want)
    want &= ndi.sum_labels(want, lab, np.arange(k + 1))[lab] >= 4
    L[want] = ter.names.index("Rock")
    put_bytes(zi.path(ter.name), bytes(ter.data))
    # the boulders, half in the ground, off the roads
    fo = os.path.join(root, lv, "forest")
    rng = np.random.default_rng(2106)
    add, n = {}, 0
    for x, y, m2 in data["boulders"]:
        j, i = int(round((y - Y[0, 0]) / ter.sq)), int(round((x - X[0, 0]) / ter.sq))
        if not (0 <= j < X.shape[0] and 0 <= i < X.shape[1]) or not free[j, i]:
            continue
        w = 1.15 * math.sqrt(m2)
        near = [q for q in KINDS if 0.55 < w / q[1] < 1.7] or [min(KINDS, key=lambda q: abs(math.log(w / q[1])))]
        kind, size = near[int(rng.integers(len(near)))]
        s = float(np.clip(w / size, 0.5, 2.2))
        q = max(1, int(round(0.45 * s * size / ter.sq)))
        foot = float(H[max(j - q, 0):j + q + 1, max(i - q, 0):i + q + 1].min()) + 0.05 * s         # the low side too stays in the ground
        add.setdefault(kind, []).append({"ctxid": 1, "pos": [round(x, 2), round(y, 2), round(foot, 3)],
                                         "rotationMatrix": bng.rot_local_x_to(float(rng.uniform(0, 2 * math.pi))), "scale": round(s, 3), "type": kind})
    for kind, rows in add.items():
        f = os.path.join(fo, f"{kind}.forest4.json")
        if not os.path.exists(f):
            continue                                             # a level without this rock
        _replace(f, open(f).read().rstrip("\n") + "\n" + "".join(json.dumps(o, separators=(",", ":")) + "\n" for o in rows))
        n += len(rows)
    # no trees up here, no grass on the slabs
    out = {"trees": 0, "grass": 0}
    for f in glob.glob(os.path.join(fo, "*.forest4.json")):
        name = os.path.basename(f)
        R = [ln for ln in open(f).read().splitlines() if ln.strip()]
        if not R or name.startswith(("italy_rockface", "prop_")):
            continue
        P = np.array([json.loads(ln)["pos"] for ln in R]).reshape(-1, 3)
        if name.startswith(TREES):
            bad = (P[:, 0] > BOX[0]) & (P[:, 0] < BOX[2]) & (P[:, 1] > BOX[1]) & (P[:, 1] < BOX[3]) & (P[:, 2] > 1950)
            what = "trees"
        else:
            j, i = np.round((P[:, 1] - Y[0, 0]) / ter.sq).astype(int), np.round((P[:, 0] - X[0, 0]) / ter.sq).astype(int)
            bad = (j >= 0) & (i >= 0) & (j < X.shape[0]) & (i < X.shape[1])
            bad[bad] = want[j[bad], i[bad]]
            what = "grass"
        if bad.any():
            _replace(f, "".join(ln + "\n" for ln, b in zip(R, bad) if not b))
            out[what] += int(bad.sum())
    rep = {"slab_m2": round(int(want.sum()) * ter.sq ** 2), "boulders": n, **{f"{k}_out": v for k, v in out.items()}}
    print("gottardo: %(slab_m2)d m2 of bare granite, %(boulders)d boulders, %(trees_out)d trees and %(grass_out)d plants out" % rep, flush=True)
    return rep


if __name__ == "__main__":
    if sys.argv[1:2] != ["find"] or len(sys.argv) < 3:
        sys.exit(__doc__)
    S, B = find(sys.argv[2:])
    json.dump({"source": "SWISSIMAGE (swisstopo), read by gottardo_rocce.py find", "square_m": SQ, "slabs": pack(S), "boulders": B}, open(DATA, "w"),
              separators=(",", ":"))
    print(len(S), "squares of slab,", len(B), "boulders")
