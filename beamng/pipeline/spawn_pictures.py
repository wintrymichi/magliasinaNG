"""Draws the pictures of the spawn points (beamng/dati/spawn_previews) with perf_view.py, without the game.

Not a build step: run it by hand after the level or the spawn points changed, look at the pictures, and keep one of the
two directions of each point: python spawn_pictures.py LEVELROOT OUTDIR [name,name]
Against perf_view: the crowns near the camera are rounder and uneven, and the trees right in front of it are left out.
"""
import glob
import json
import os
import sys

import numpy as np

import perf_view

SIZE = (960, 540)
BACK, UP, AHEAD = 34.0, 19.0, 50.0       # m: the eye behind and over the spawn point, the place it looks at beyond it
CLEAR = 40.0                             # m: no tree this near to the eye


def crown():
    """A crown of 1280 triangles, lumpy: the vertices of a subdivided sphere moved by a few waves."""
    v, t = perf_view._crowns()[0]
    v, t = np.asarray(v, float), np.asarray(t)
    tri = v[t] / np.linalg.norm(v[t], axis=2, keepdims=True)
    for _ in range(3):
        a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
        ab, bc, ca = (a + b) / 2, (b + c) / 2, (c + a) / 2
        tri = np.concatenate([np.stack(q, 1) for q in ((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca))])
        tri /= np.linalg.norm(tri, axis=2, keepdims=True)
    p, inv = np.unique(tri.reshape(-1, 3).round(6), axis=0, return_inverse=True)
    r = 1 + 0.09 * np.sin(p @ [7, 5, 6]) + 0.07 * np.sin(p @ [-9, 11, 4] + 1) + 0.05 * np.sin(p @ [17, -13, 19] + 2)
    return p * r[:, None], inv.reshape(-1, 3)


def views(level):
    out = []
    for f in glob.glob(f"{level}/main/**/items.level.json", recursive=True):
        with open(f, encoding="utf-8") as h:
            for line in h:
                o = json.loads(line) if '"SpawnSphere"' in line else {}
                if o.get("class") != "SpawnSphere":
                    continue
                p, m = np.array(o["position"], float), o["rotationMatrix"]
                for tag, s in (("start", -1), ("back", 1)):             # the car starts along its -y axis
                    d = s * np.array([m[3], m[4], 0.0])
                    out.append((o["name"], tag, p - d * BACK + [0, 0, UP], p + d * AHEAD))
    return out


def main(root, out, only=""):
    os.makedirs(out, exist_ok=True)
    level = perf_view.Level(perf_view.level_dir(root))
    near = crown()
    old = perf_view._crowns()
    perf_view._crowns = lambda: [near, old[1]]
    perf_view.TREE_FULL = 260.0
    whole = level.forest
    for name, tag, eye, look in views(perf_view.level_dir(root)):
        if only and name not in only.split(","):
            continue

        def forest(eye=eye):
            for nm, own, size, A in whole():
                keep = np.linalg.norm(A[:, :2] - eye[:2], axis=1) > CLEAR if not nm.startswith("edge_") else slice(None)
                yield nm, own, size, A[keep]
        level.forest = forest
        v = perf_view.View(level, eye, look, 50.0, SIZE)
        v.render()
        v.image().convert("RGB").save(os.path.join(out, f"{name}.{tag}.jpg"), quality=88)
        print(name, tag, flush=True)
        perf_view._TEX.clear(), level.tex.clear(), level.stage.clear()


if __name__ == "__main__":
    main(*sys.argv[1:4])
