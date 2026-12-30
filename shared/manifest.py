"""What the exported package was made from: hashes per tile of the finished level, to tell which tiles an update must redo.

The exporter stores tile_sources() of every tile it writes under "sources" in its manifest.json. diff() compares only the
kinds that are recorded there, so an exporter that does not use one (say the ground's colour map) leaves it out.
"""
import hashlib
import json
import os

import numpy as np

KINDS = ("terrain", "objects", "trees", "shapes", "col", "ids")
COL_M = 64.0


def _sha(parts):
    h = hashlib.sha256()
    for p in parts:
        h.update(len(p).to_bytes(8, "little"))
        h.update(p)
    return h.hexdigest()


class Hasher:
    """Hashes of a level's files, each read once."""

    def __init__(self, level):
        self.level, self._f = level, {}

    def file(self, rel):
        if rel not in self._f:
            p = os.path.join(self.level.dir, *rel.split("/"))
            if os.path.exists(p):
                with open(p, "rb") as f:
                    self._f[rel] = hashlib.file_digest(f, "sha256").digest()
            else:
                self._f[rel] = b""
        return self._f[rel]

    def tile_sources(self, cx, cy):
        """{kind: sha256} of all that draws tile (cx, cy). terrain has the neighbours' first row and column (the tile closes on
        them); shapes are the pipeline's own ones its objects name; ids the names edits gave (shared_edits.json)."""
        lv, g = self.level, self.level.grid
        x, y = np.meshgrid(np.arange(g.C + 1) + cx * g.C, np.arange(g.C + 1) + cy * g.C)
        x, y = x.ravel(), y.ravel()
        own = sorted({str(o.get("shapeName", "")) for o in lv.tile("object", (cx, cy))})
        own = [s[len("/levels/ticino/"):] for s in own if s.startswith("/levels/ticino/")]
        k = int(round(g.tile_m / COL_M))
        return {
            "terrain": _sha([lv.samples(0, x, y).astype("<i4").tobytes(), lv.samples(1, x, y).astype("<i2").tobytes()]),
            "objects": self.file(lv.path("object", (cx, cy))).hex(),
            "trees": self.file(lv.path("tree", (cx, cy))).hex(),
            "shapes": _sha([v for s in own for v in (s.encode(), self.file(s))]),
            "col": _sha([self.file(f"col/c_{cx * k + i}_{cy * k + j}.bin") for j in range(k) for i in range(k)]),
            "ids": _sha([json.dumps(lv.alias((cx, cy)), sort_keys=True).encode()]),
        }


def tile_sources(level, cx, cy):
    """For one tile; for many make one Hasher (shapes are shared by neighbours)."""
    return Hasher(level).tile_sources(cx, cy)


def diff(old, new):
    """{tile: [kinds that changed]} between two "sources"; a tile only one of them has: ["new"] or ["gone"]."""
    out = {}
    for t in sorted(set(old) | set(new)):
        if t not in old or t not in new:
            out[t] = ["new" if t in new else "gone"]
            continue
        ch = [k for k in old[t] if old[t][k] != new[t].get(k)]
        if ch:
            out[t] = ch
    return out
