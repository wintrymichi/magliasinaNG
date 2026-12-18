"""Cut the exported landscape into n x n tiles that Unreal imports one by one.

    python -m ue_export.tiles <export folder> [--n 4]

UE 5.9 ran out of memory (31 GB RAM, 58 GB committed) importing the first weightmap of the whole 8161 x 8161
landscape in one go (2026-12-18). Tiles of the same grid share their border row/column, so the landscapes meet
without a seam: 8161 = 4 x 2040 + 1, each tile 2041 x 2041 = 8 components x 1 section x 255 quads.
Writes <export>/terrain/tiles/<col>_<row>/heightmap.png, weights/<layer>.png (layers with any weight only) and
tiles.json (per tile: centre in cm, layout, layers).
"""
import argparse
import json
import os

import numpy as np
from PIL import Image


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("export")
    ap.add_argument("--n", type=int, default=4)
    a = ap.parse_args(argv)
    tdir = os.path.join(a.export, "terrain")
    meta = json.load(open(os.path.join(tdir, "landscape.json"), encoding="utf-8"))
    size = meta["size"]
    quads = size - 1
    if quads % a.n:
        raise SystemExit(f"{size} - 1 is not divisible by {a.n}")
    tq = quads // a.n                                   # quads per tile side
    for comps, sections, q in ((tq // 255, 1, 255), (tq // 254, 2, 127), (tq // 126, 1, 126), (tq // 63, 1, 63)):
        if comps * sections * q == tq and comps <= 16:
            layout = {"components": comps, "sections_per_component": sections, "quads_per_section": q}
            break
    else:
        raise SystemExit(f"no landscape layout for {tq} quads")
    ue = meta["ue"]
    sx, sy = ue["scale"][0], ue["scale"][1]
    corner = ue["location_cm"]
    hm = np.array(Image.open(os.path.join(tdir, ue["heightmap"])))
    if hm.shape != (size, size):
        raise SystemExit(f"heightmap {hm.shape}, expected {size}")
    weights = {}
    for e in meta["layers"]:
        weights[e["name"]] = (e["file"], np.array(Image.open(os.path.join(tdir, e["file"]))))
    out = {"n": a.n, "size": tq + 1, "layout": layout, "scale": ue["scale"], "tiles": []}
    for j in range(a.n):
        for i in range(a.n):
            r0, c0 = j * tq, i * tq
            name = f"{i}_{j}"
            d = os.path.join(tdir, "tiles", name)
            os.makedirs(os.path.join(d, "weights"), exist_ok=True)
            Image.fromarray(hm[r0:r0 + tq + 1, c0:c0 + tq + 1].astype(np.uint16)).save(os.path.join(d, "heightmap.png"))
            layers = []
            for lname, (f, w) in weights.items():
                part = w[r0:r0 + tq + 1, c0:c0 + tq + 1]
                if part.max() == 0:
                    continue
                Image.fromarray(part).save(os.path.join(d, "weights", os.path.basename(f)))
                layers.append({"name": lname, "file": "weights/" + os.path.basename(f)})
            centre = [corner[0] + (c0 + tq / 2) * sx, corner[1] + (r0 + tq / 2) * sy, ue["centre_cm"][2]]
            out["tiles"].append({"name": name, "col": i, "row": j, "centre_cm": centre, "dir": "tiles/" + name,
                                 "layers": layers})
            print(name, len(layers), "layers", flush=True)
    with open(os.path.join(tdir, "tiles", "tiles.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)


if __name__ == "__main__":
    main()
