"""Which streamed shapes of a slice cost a long frame when they are made: a table by triangles, materials and textures.

    python heavy_shapes.py <slice's levels/ticino> <base's levels/ticino> [--csv out.csv] [--top 15]

For every .cdae under z/: file size, detail levels, triangles, materials, the PNG textures its materials name (decoded in the
frame that makes it) and the megabytes of its .dds textures that the start neither keeps (keep_mats.json) nor loads
ahead (roll_mats.json). Measured in the game (PC 2026-12-23): ~20 ms per MB of a house piece, ~30 ms per PNG of 2048 px.
"""
import argparse
import csv
import glob
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "pipeline")]          # HERE first: package.py is in both
import cdae  # noqa: E402
import textures_dds  # noqa: E402

LEVEL = "/levels/ticino/"
MS_MB, MS_MPX = 20.0, 8.0


def rows(slice_dir, base_dir):
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    tex, known = {}, set()
    for p in textures_dds.material_files(base_dir):
        for name, m in json.load(open(p, encoding="utf-8")).items():
            if isinstance(m, dict):
                tex.setdefault(name, set()).update(v for st in m.get("Stages") or [] for v in st.values()
                                                   if isinstance(v, str) and v.startswith(LEVEL))
    for f in ("keep_mats.json", "roll_mats.json"):
        p = os.path.join(base_dir, f)
        for m in json.load(open(p)) if os.path.exists(p) else []:
            known |= tex.get(m, set())
    cache = {}

    def weigh(t):
        """(megapixels as PNG, MB as DDS) of a texture."""
        if t not in cache:
            p = os.path.join(base_dir, *t[len(LEVEL):].split("/"))
            if not os.path.isfile(p):
                cache[t] = (0.0, 0.0)
            elif p.lower().endswith(".png"):
                w, h = Image.open(p).size
                cache[t] = (w * h / 1e6, 0.0)
            else:
                cache[t] = (0.0, os.path.getsize(p) / 1e6)
        return cache[t]
    for p in sorted(glob.glob(os.path.join(slice_dir, "z", "**", "*.cdae"), recursive=True)):
        d = cdae.read(p)
        mats = [m["name"] for m in d["materials"]]
        ts = set().union(*(tex.get(m, set()) for m in mats)) if mats else set()
        mpx = sum(weigh(t)[0] for t in ts)
        mb = os.path.getsize(p) / 1e6
        yield dict(shape=os.path.relpath(p, os.path.join(slice_dir, "z")).replace(os.sep, "/"), mb=round(mb, 3),
                   levels=d["details"][0], tris=sum(m["indices"][0] // 3 for m in d["meshes"] if m["type"] == 0),
                   materials=len(mats), png=sum(weigh(t)[0] > 0.2 for t in ts), png_mpx=round(mpx, 1),
                   dds_mb_not_ahead=round(sum(weigh(t)[1] for t in ts - known), 1),
                   guess_ms=round(mb * MS_MB + mpx * MS_MPX))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slice")
    ap.add_argument("base")
    ap.add_argument("--csv")
    ap.add_argument("--top", type=int, default=15)
    a = ap.parse_args()
    R = sorted(rows(a.slice, a.base), key=lambda r: -r["guess_ms"])
    if a.csv:
        with open(a.csv, "w", newline="") as f:
            w = csv.DictWriter(f, list(R[0]))
            w.writeheader()
            w.writerows(R)
    for r in R[:a.top]:
        print(" ".join(f"{k} {v}" for k, v in r.items()))
    g = np.array([r["guess_ms"] for r in R])
    print("shapes", len(R), {f">{t} ms": int((g > t).sum()) for t in (20, 40, 60, 100, 200)},
          "with a PNG of 2 Mpx or more:", sum(r["png_mpx"] >= 2 for r in R))


if __name__ == "__main__":
    main()
