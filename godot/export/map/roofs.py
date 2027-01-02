#!/usr/bin/env python3
"""The houses of the minimap: the outline of every roof with its colour, all Ticino in one file.

    python godot/export/map/roofs.py <zip or folder with farbld/b_<cx>_<cy>.cdae> [--out godot/game/ui/map/roofs.bin] [--jobs 4]

The far houses of the level (beamng/ticino/farbld.py, in ticino_base_4.zip) are one light shape a tile: each house's own roof planes with plain
walls. Seen from above, the roof planes joined together are its outline. Needs numpy and shapely.

File: uint32 size, then gzip of "MROF", int32 version, int32 tiles, and for each tile, in rising order: int16 column, int16 row, int32 first byte
after the table. At that place uint16 pieces, and for each piece: 3 bytes colour (sRGB), 1 byte points, the points as int16 pairs in STEP m from the
tile's corner, x to the east, y to the NORTH. A piece has no hole: a house round a court is cut into several.
"""
import argparse, glob, gzip, os, re, struct, sys, time, zipfile
from concurrent.futures import ProcessPoolExecutor
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "beamng", "pipeline"))
import cdae  # noqa: E402
import shapely  # noqa: E402
from shapely.geometry import box  # noqa: E402

STEP = 0.25
UP = 0.2                              # a roof plane's normal, as in farbld.py
SMALL = 25.0                          # m2: a shed is one pixel
LOOSE = 0.6                           # m an outline may move
COURT = 30.0                          # m2: a smaller court is closed


def whole(g, depth=0):
    """Pieces without holes."""
    if g.is_empty or g.geom_type not in ("Polygon", "MultiPolygon", "GeometryCollection"):
        return []
    if g.geom_type != "Polygon":
        return [p for q in g.geoms for p in whole(q, depth)]
    g = shapely.Polygon(g.exterior, [r for r in g.interiors if shapely.Polygon(r).area >= COURT])
    if not g.interiors or depth > 12:
        return [shapely.Polygon(g.exterior)]
    c = shapely.Polygon(g.interiors[0]).representative_point()
    x0, y0, x1, y1 = g.bounds
    a, b = (box(x0, y0, c.x, y1), box(c.x, y0, x1, y1)) if x1 - x0 > y1 - y0 else (box(x0, y0, x1, c.y), box(x0, c.y, x1, y1))
    return whole(g.intersection(a), depth + 1) + whole(g.intersection(b), depth + 1)


def tile(raw):
    out, n = [], 0
    for m in cdae.finest_meshes(cdae.decode(raw)):
        a = cdae.mesh_arrays(m)
        T = a["indices"].reshape(-1, 3)
        C = np.frombuffer(m["colors"][2], "u1").reshape(m["colors"][0], -1)
        p = a["verts"][T].astype(float)
        k = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
        up = np.abs(k[:, 2]) > UP * (np.linalg.norm(k, axis=1) + 1e-9)
        p, k, c = p[up], np.abs(k[up, 2]) / 2, C[T[up, 0]][:, :3]
        ok = k > 0.05
        p, k, c = p[ok], k[ok], c[ok]
        if not len(p):
            continue
        tri = shapely.polygons(p[:, :, :2])
        u = shapely.union_all(shapely.buffer(tri, 0.15, join_style="mitre", quad_segs=1))
        mid = shapely.points(p[:, :, :2].mean(1))
        for g in (u.geoms if u.geom_type == "MultiPolygon" else [u]):
            if g.area < SMALL:
                continue
            shapely.prepare(g)
            w = shapely.contains(g, mid)
            col = (c[w] * k[w, None]).sum(0) / max(k[w].sum(), 1e-9)
            for q in whole(g.simplify(LOOSE)):
                if q.area < 4.0:
                    continue
                # the steps of the file can fold a narrow corner over: then it cannot be filled any more
                q = shapely.Polygon(np.round(np.array(q.exterior.coords) / STEP))
                for w in [q] if q.is_valid else whole(shapely.make_valid(q)):
                    if w.is_empty or w.area * STEP * STEP < 4.0:
                        continue
                    r = np.round(np.array(w.exterior.coords)[:-1]).astype(int)
                    r = r[np.any(r != np.roll(r, 1, 0), 1)]
                    if 3 <= len(r) <= 255:
                        out.append(struct.pack("<4B", *(int(v) for v in col), len(r)) + r.astype("<i2").tobytes())
                        n += 1
    return n, struct.pack("<H", len(out)) + b"".join(out)


def _job(a):
    return a[0], *tile(a[1])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src")
    ap.add_argument("--out", default=os.path.join(HERE, "..", "..", "game", "ui", "map", "roofs.bin"))
    ap.add_argument("--jobs", type=int, default=4)
    a = ap.parse_args()
    t0, pat = time.time(), re.compile(r"(?:^|/)b_(-?\d+)_(-?\d+)\.cdae$")
    if os.path.isdir(a.src):
        src = [(f.replace(os.sep, "/"), None) for f in glob.glob(os.path.join(a.src, "**", "b_*.cdae"), recursive=True)]
        get = lambda f: open(f, "rb").read()                       # noqa: E731
    else:
        z = zipfile.ZipFile(a.src)
        src = [(f, None) for f in z.namelist()]
        get = z.read
    keys = sorted((int(m[2]), int(m[1]), f) for f, _ in src for m in [pat.search(f)] if m)
    table, body, at, houses = [], [], 0, 0
    with ProcessPoolExecutor(a.jobs) as ex:
        for (x, y), n, b in ex.map(_job, (((x, y), get(f)) for y, x, f in keys), chunksize=16):
            if not n:
                continue
            table.append(struct.pack("<hhi", x, y, at))
            body.append(b)
            at += len(b)
            houses += n
    raw = b"MROF" + struct.pack("<ii", 1, len(table)) + b"".join(table) + b"".join(body)
    with open(a.out, "wb") as f:
        f.write(struct.pack("<I", len(raw)) + gzip.compress(raw, 9, mtime=0))
    print("%d tiles, %d pieces, %.1f MB, %.1f MB in the file, %.0f s" % (len(table), houses, len(raw) / 1e6, os.path.getsize(a.out) / 1e6, time.time() - t0))


if __name__ == "__main__":
    main()
