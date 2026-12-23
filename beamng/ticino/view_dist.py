"""How far each streamed shape is meant to be drawn: the field "v" (m) of its tile entry.

The radius "r" of a tile entry is its whole group's (houses' reliefs: 6 tiles, 2.3 km), but the shapes' detail sizes were
made for a distance (optimize_level.PIX_K: radius * PIX_K / size of the last detail; a facade's relief: ~110 m). In the
centre of Lugano 9,600 objects were alive (PC flight 2026-12-23), and half of them were meant for less than their distance.
objects.lua takes the smaller radius when objects.VIEW_K > 0 (off by default); without it the field does nothing.

The game draws them farther than planned: a far tree changed detail at 5.6 to 7.9 times the plan (perf_stream.py). So
"v" is NOT where a shape stops being drawn in the game; perf_stream.py takes the same planned distance in the Malcantone.

The houses themselves (group "buildings") get none: the far houses (farbld.py) stand in for them from one radius on.

    python view_dist.py OUT.zip SLICE.zip [SLICE.zip ...]      only the tile files of made slices, with "v" (a test)
"""
import json
import math
import os
import re
import sys
import zipfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "pipeline")]
import cdae  # noqa: E402

PIX_K = 1000.0               # px of 1 m at 1 m (optimize_level.PIX_K)
NONE = ("buildings",)        # groups without the field
TILE = re.compile(r"levels/ticino/tiles/o_(-?\d+)_(-?\d+)\.json$")


def head(d):
    """(planned distance in m, or None when it has no end; centre) of a decoded shape."""
    det = np.frombuffer(d["details"][2], "<i4").reshape(-1, 13)
    sizes = np.frombuffer(d["details"][2], "<f4").reshape(-1, 13)[:, 3]
    objs = np.frombuffer(d["objects"][2], "<i4").reshape(-1, 6)
    drawn = [float(s) for s, k in zip(sizes, det[:, 2]) if s > 0 and any(
        k < o[1] and d["meshes"][o[2] + k]["type"] == 0 and _triangles(d["meshes"][o[2] + k]) > 1 for o in objs)]
    last = max(min(drawn), float(d["smallestVisibleSize"])) if drawn else 0.0
    return (float(d["radius"]) * PIX_K / last if last > 0 else None), [float(c) for c in d["center"]]


def _triangles(mesh):
    """More than one: a level left empty by the cuts keeps one triangle of no area (cdae_cut.write_kept)."""
    return len(cdae.mesh_arrays(mesh)["indices"]) // 3


def distance(e, hd, tile_xy, origin, tile_m):
    """"v" of the entry e of tile tile_xy: the planned distance, plus how far the shape's centre lies out of the tile."""
    v, c = hd
    if v is None:
        return None
    s = np.asarray(e.get("s", [1, 1, 1]), float)
    c = np.asarray(c) * s
    if "q" in e:
        import collision
        c = c @ np.asarray(collision.quat_matrix(e["q"])).T
    out = 0.0
    for k in (0, 1):
        lo = origin[k] + tile_xy[k] * tile_m
        w = e["p"][k] + c[k]
        out = max(out, lo - w, w - lo - tile_m)
    return int(math.ceil(v * float(np.abs(s).max()) + out))


def mark(objs, tile_xy, origin, tile_m, shape_head):
    """Writes "v" into the entries of a tile; shape_head(shapeName) -> head() or None. Returns how many got one."""
    n = 0
    for e in objs:
        e.pop("v", None)
        if e.get("class") != "TSStatic" or e.get("g") in NONE:
            continue
        hd = shape_head(str(e.get("shapeName", "")))
        v = distance(e, hd, tile_xy, origin, tile_m) if hd else None
        if v is not None:
            e["v"] = v
            n += 1
    return n


def mark_tiles(tiles, dst, level, grid):
    """region_slice: the zone's own shapes, compiled, are under dst."""
    pre, cache = f"/levels/{level}/", {}

    def shape_head(name):
        if name not in cache:
            p = os.path.join(dst, *name[len(pre):].split("/"))
            ok = name.startswith(pre) and name.endswith(".cdae") and os.path.exists(p)
            cache[name] = head(cdae.read(p)) if ok else None
        return cache[name]

    return sum(mark(objs, k, (grid.x0, grid.y0), grid.cell_m, shape_head) for k, objs in tiles.items())


def main():
    import tempfile
    import blocks
    import region
    grid = blocks.Zone(json.load(open(region.GRID_CFG)))
    zips = [zipfile.ZipFile(p) for p in sys.argv[2:]]
    where = {"/" + n: z for z in zips for n in z.namelist()}
    cache, n, total = {}, 0, 0
    with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(sys.argv[1], "w", zipfile.ZIP_DEFLATED) as out:
        def shape_head(name):
            if name not in cache:
                cache[name] = None
                if name in where and name.endswith(".cdae"):
                    p = os.path.join(tmp, "s.cdae")
                    with open(p, "wb") as f:
                        f.write(where[name].read(name[1:]))
                    cache[name] = head(cdae.read(p))
            return cache[name]
        for z in zips:
            for f in z.namelist():
                m = TILE.search(f)
                if m:
                    objs = json.loads(z.read(f))
                    n += mark(objs, (int(m[1]), int(m[2])), (grid.x0, grid.y0), grid.cell_m, shape_head)
                    total += len(objs)
                    out.writestr(f, json.dumps(objs, separators=(",", ":")))
    print(f"{n} of {total} objects with a distance, {len(cache)} shapes")


if __name__ == "__main__":
    main()
