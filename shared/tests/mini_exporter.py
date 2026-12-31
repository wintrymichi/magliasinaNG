"""A stand-in for godot/export/export_zone.py: things, terrain and sources of the made-up zone, in the format of godot/FORMAT.md.
Prints and logs the tiles it wrote."""
import argparse
import json
import os
import shutil
import sys
import tempfile

import numpy as np

sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))]
from conftest import CFG, PLAN, ZONES  # noqa: E402
from shared import ids, manifest  # noqa: E402
from shared.grid import Grid  # noqa: E402
from shared.level import Level  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", action="append")
    ap.add_argument("--out")
    ap.add_argument("--map-version")
    a = ap.parse_args()
    g = Grid(CFG, PLAN, ZONES)
    with tempfile.TemporaryDirectory() as d:
        for s in reversed(a.src):                                       # the first folder wins
            if os.path.isdir(os.path.join(s, "levels")):
                shutil.copytree(s, d, dirs_exist_ok=True)
        export(Level(d, g), a.out, a.map_version)


def export(lv, out, version):
    g = lv.grid
    mp = os.path.join(out, "manifest.json")
    old = json.load(open(mp))["sources"] if os.path.exists(mp) else {}
    h, new, done = manifest.Hasher(lv), {}, []
    for t in [(i, j) for i in range(4) for j in range(4)]:
        key = "%d_%d" % t
        new[key] = h.tile_sources(*t)
        if old.get(key) == new[key]:
            continue
        done.append(key)
        x0, y0 = g.x0 + t[0] * g.tile_m, g.y0 + t[1] * g.tile_m
        at = lambda p: [p[0] - x0, p[2], -(p[1] - y0)]
        inst = {}
        for th in lv.things(t):
            if th.kind == "tree":
                inst.setdefault(lv.asset(th), []).append((th.id, at(th.ref[1:4]) + [0, 0, 0, 1, 1]))
        doc = {"objects": [{"id": th.id, "p": at(th.ref["p"]), "editable": ids.editable(th.id)} for th in lv.things(t) if th.kind == "object"],
               "instances": [{"mesh": k, "ids": [i for i, _ in v], "xf": [x for _, x in v]} for k, v in inst.items()]}
        x, y = np.meshgrid(np.arange(g.C + 1) + t[0] * g.C, np.arange(g.C + 1) + t[1] * g.C)
        m = lv.samples(0, x.ravel(), y.ravel()).reshape(g.C + 1, g.C + 1)
        lay = lv.samples(1, x[:-1, :-1].ravel(), y[:-1, :-1].ravel()).astype("u1")
        for sub in ("tiles", "terrain"):
            os.makedirs(os.path.join(out, sub), exist_ok=True)
        json.dump(doc, open(os.path.join(out, "tiles", key + ".json"), "w"))
        with open(os.path.join(out, "terrain", key + ".bin"), "wb") as f:
            f.write(np.maximum(m, 0).astype("<u2").tobytes() + lay.tobytes())
    man = {"format": 1, "map_version": version, "origin": [g.x0, g.y0], "square": g.sq, "tile_samples": g.C, "z0": g.z0,
           "max_height": g.maxh, "layers": [{"name": n} for n in g.layers], "tiles": {k: {} for k in new}, "sources": new}
    json.dump(man, open(mp, "w"))
    with open(os.path.join(out, "log.txt"), "a") as f:
        f.write(" ".join(done) + "\n")


if __name__ == "__main__":
    main()
