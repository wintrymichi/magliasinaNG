"""Where the car can stand when the player touches any point of the M map (michi, 2026-12-29: "poter trasportarti dove vuoi, non solo nei
landmark"): a free lane about every STEP metres along every road of Ticino, so the car lands on the road nearest to the touch.

A point is kept when spawns.check passes there (the road under all four wheels, nothing in the car's box, no wall, no tree) and
nothing stands over it (no tunnel, no house, no deck). Checking all of Ticino reads every collision cell beside a road (1.7 GB) and
takes some ten minutes on 4 cores: too long for every base. So it is done once and frozen in dati/landings.bin; a base only drops the
points that no longer lie on one of its AI roads (install). New roads or new houses at a road: run `make` again.

    python landings.py make BASE TAG [zone ...]     # BASE: levels/ticino of a base, TAG: the release with the slices

File, read by ticino/landings.lua (little endian): "TML1", int32 x0, int32 y0, uint16 cell (m), uint16 nx, uint16 ny, uint32 count, uint32
first[nx * ny + 1] (record number, cell (i, j) at j * nx + i), then 7 bytes a record: uint16 x, y (dm from the cell's corner), uint16 z (dm), uint8
heading (256 = a full turn, counterclockwise from east).
"""
import collections
import json
import math
import os
import struct
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import spawns  # noqa: E402

FROZEN = os.path.join(HERE, "dati", "landings.bin")
FILE = "landings.bin"           # in the level's map folder
CELL = 512
STEP = 40.0
MIN_DRIVE = 0.3                 # below: footpaths
OVER_M = (2.2, 40.0)            # something this high over the road: a tunnel, a house, a deck
EDGE_M = 8.0                    # from the border of a zone's core: half of the cells there are another zone's
REC = np.dtype([("x", "<u2"), ("y", "<u2"), ("z", "<u2"), ("h", "u1")])
HEAD = "<4siiHHHI"


# ------------------------------------------------------------------ the file
def pack(P):
    """The file of the points P (k, 4): x, y, z, heading."""
    P = np.asarray(P, float).reshape(-1, 4)
    x0, y0 = (math.floor(P[:, k].min() / CELL) * CELL if len(P) else 0 for k in (0, 1))
    ci, cj = ((P[:, 0] - x0) // CELL).astype(int), ((P[:, 1] - y0) // CELL).astype(int)
    nx, ny = (int(c.max()) + 1 if len(P) else 1 for c in (ci, cj))
    c = cj * nx + ci
    o = np.lexsort((P[:, 1], P[:, 0], c))
    R = np.zeros(len(P), REC)
    R["x"], R["y"] = np.round((P[o, 0] - x0 - ci[o] * CELL) * 10), np.round((P[o, 1] - y0 - cj[o] * CELL) * 10)
    R["z"], R["h"] = np.round(P[o, 2] * 10), np.round(P[o, 3] / (2 * math.pi) * 256).astype(int) % 256
    first = np.searchsorted(c[o], np.arange(nx * ny + 1)).astype("<u4")
    return struct.pack(HEAD, b"TML1", x0, y0, CELL, nx, ny, len(P)) + first.tobytes() + R.tobytes()


def unpack(b):
    """The points (k, 4) of a file."""
    _, x0, y0, cell, nx, ny, n = struct.unpack_from(HEAD, b)
    at = struct.calcsize(HEAD)
    first = np.frombuffer(b, "<u4", nx * ny + 1, at)
    R = np.frombuffer(b, REC, n, at + 4 * len(first))
    c = np.repeat(np.arange(nx * ny), np.diff(first))
    return np.column_stack([x0 + (c % nx) * cell + R["x"] / 10, y0 + (c // nx) * cell + R["y"] / 10, R["z"] / 10,
                            R["h"] / 256 * 2 * math.pi])


# ------------------------------------------------------------------ the points
def candidates(road):
    """[[(x, y, z of the road, heading), ...], ...]: every STEP metres along a road the places to try, the best first."""
    n = np.array([q[:4] for q in road["nodes"]], float)
    if len(n) < 2 or float(road.get("drivability", 1) or 0) < MIN_DRIVE or "tunnel" in road.get("name", ""):
        return []
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(n[:, :2], axis=0).T))]
    if s[-1] < 2 * spawns.END_M:
        return []
    out, k = [], max(1, int(round(s[-1] / STEP)))
    ways = (0.0,) if road.get("oneWay") in (True, 1, "1", "true") else (0.0, math.pi)
    for m in range(k):
        mid, tries = (m + 0.5) * s[-1] / k, []
        for d in (0.0, 8.0, -8.0):
            q = mid + d
            if not spawns.END_M <= q <= s[-1] - spawns.END_M:
                continue
            i = min(int(np.searchsorted(s, q, side="right")) - 1, len(n) - 2)
            t = (q - s[i]) / max(s[i + 1] - s[i], 1e-9)
            x, y, z, w = n[i] + t * (n[i + 1] - n[i])
            th = math.atan2(n[i + 1, 1] - n[i, 1], n[i + 1, 0] - n[i, 0])
            tries += [(*spawns.lane(road, x, y, z, w, th + a)[:2], z, th + a) for a in ways]
        out.append(tries)
    return out


def covered(ground, x, y, z):
    """True when a face stands over the point."""
    P = np.array([[x, y]])
    for _, Q in ground.tris(x, y, 0.1):
        h = spawns._heights(Q, P)
        if ((h > z + OVER_M[0]) & (h < z + OVER_M[1])).any():
            return True
    return False


def free(ground, tries):
    """(x, y, z, heading) of the first free place of tries, or None."""
    for x, y, z, th in tries:
        ok, _, zs = spawns.check(ground, x, y, z, th, spawns.TRACK_SURFACES | {"default"})
        if ok and not covered(ground, x, y, zs):
            return x, y, zs, th
    return None


def zone_points(job):
    """The points of one zone: (zone, places tried, [points])."""
    zone, core, roads, st, tag = job
    import collision
    import zipremote
    import region_base
    sl = region_base.Slices(folder="none")
    sl.folder, sl.ids = None, {zone: tag}
    places = []
    for o in roads:
        for tries in candidates(o):
            tries = [t for t in tries if core[0] + EDGE_M < t[0] < core[2] - EDGE_M and core[1] + EDGE_M < t[1] < core[3] - EDGE_M]
            if tries:
                places.append(tries)
    (x0, y0), cm, tm = st["origin"], collision.CELL_M, st["cell"] * st["square"]
    r = spawns.CAR_L + 1
    cells, tiles = set(), set()
    for tries in places:
        for x, y, _, _ in tries:
            cells |= {(int((x + a - x0) // cm), int((y + b - y0) // cm)) for a in (-r, r) for b in (-r, r)}
            tiles |= {(int((x + a - x0) // tm), int((y + b - y0) // tm)) for a in (-r, r) for b in (-r, r)}
    want = {f"levels/ticino/col/c_{i}_{j}.bin": (0, i, j) for i, j in cells}
    want.update({f"levels/ticino/tiles/t_{i}_{j}.trees.json": (1, i, j) for i, j in tiles})
    got = {}
    for aid in tag:                                             # in the order of the file: one long read, not 3,000 short ones
        zf = zipremote.open_zip(aid)
        for e in sorted((e for e in zf.infolist() if e.filename in want), key=lambda e: e.header_offset):
            k, b = want[e.filename], zf.read(e)
            got[k] = np.array([q[1:4] for q in json.loads(b)], float).reshape(-1, 3) if k[0] else b
    types = st["colGroundTypes"]

    def cell(i, j):
        b = got.get((0, i, j))
        return [(types[g], P, T) for g, P, T in collision.read_cell(b, x0 + i * cm, y0 + j * cm)] if b else []

    ground = spawns.Ground(cell, (x0, y0), cm, lambda i, j: got.get((1, i, j), ()), tm)
    out = []
    for tries in sorted(places, key=lambda t: (t[0][0] // 256, t[0][1])):
        if len(ground.cache) > 400:
            ground.cache.clear()
        p = free(ground, tries)
        if p:
            out.append(p)
    return zone, len(places), out


def make(base, tag, only=()):
    from multiprocessing import Pool
    import races
    import region_base
    with open(os.path.join(base, "stream.json"), encoding="utf-8") as f:
        st = json.load(f)
    st = {k: st[k] for k in ("origin", "cell", "square", "colGroundTypes", "zoneCores")}
    by, cores = collections.defaultdict(list), st["zoneCores"]
    for o in races.read_roads(os.path.join(base, "ai", "roads.json")):
        z = {k for n in o["nodes"] for k, c in cores.items() if c[0] <= n[0] < c[2] and c[1] <= n[1] < c[3]}
        for k in z:
            by[k].append(o)
    ids = region_base.Slices(tag=tag).ids
    jobs = [(z, cores[z], by[z], st, ids[z]) for z in sorted(by, key=lambda z: -len(by[z])) if z in ids and (not only or z in only)]
    pts, tried = [], 0
    with Pool(4, maxtasksperchild=1) as pool:
        for z, n, got in pool.imap_unordered(zone_points, jobs, chunksize=1):
            tried += n
            pts += got
            print(z, "%d of %d" % (len(got), n), flush=True)
    print("landings: %d of %d places free" % (len(pts), tried), flush=True)
    if not only:
        with open(FROZEN, "wb") as f:
            f.write(pack(sorted(pts)))
    return pts


# ------------------------------------------------------------------ into the base
def install(roads, dst, log=print, src=FROZEN):
    """The frozen points that still lie on an AI road of this base, into dst/landings.bin; their number."""
    with open(src, "rb") as f:
        P = unpack(f.read())
    R = spawns.Roads([o for o in roads if "tunnel" not in o.get("name", "")])
    keep = np.zeros(len(P), bool)
    for k, (x, y, z, _) in enumerate(P):
        idx = R.near(x, y, 6.0)
        if len(idx):
            d, t = R.closest(x, y, idx)
            zr = R.S[idx, 4] + t * (R.S[idx, 5] - R.S[idx, 4])
            keep[k] = ((d < 4.5) & (np.abs(zr - z) < 0.8)).any()
    with open(os.path.join(dst, FILE), "wb") as f:
        f.write(pack(P[keep]))
    log("landings of the M map: %d of %d still on a road" % (keep.sum(), len(P)))
    return int(keep.sum())


if __name__ == "__main__":
    if len(sys.argv) > 3 and sys.argv[1] == "make":
        make(sys.argv[2], sys.argv[3], sys.argv[4:])
    else:
        sys.exit(__doc__)
