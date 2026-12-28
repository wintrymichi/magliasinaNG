"""No tree in a house (2026-12-28, michi: "ogni tanto ci sono degli alberi sulle case direttamente").

trees.py measures no tree on a building, but clearance.clear_network and canopy.run then move the trees that stand too close to a
road, up to 3 m away from it, and up to this date they did not see that the free place was the inside of the house beside it. The
trees that fill the woods outside the survey (forest_fill) knew no houses at all, and the houses made by hand or by rule came after
the trees. The models are also wider than the crowns measured beside a wall. canopy.py now refuses a place under a roof; this step
puts right what is left, on the finished level, whatever made it:

- a tree whose trunk stands under a roof goes, unless it is a potted one (POT m at most) that fits under that roof (a canopy); a
  shrub, a hedge or a fern goes only where it comes out through the roof (under the eaves they are right);
- a tree beside a house whose crown reaches more than TOUCH m in under the edge of the roof takes a narrower model of its kind
  at the same height, else a smaller scale; it goes when neither is enough.

A roof is any face of a house that lies OVER m or more over the ground, a disc of 1.5 m wide at least (no railing, pole or
cable). Trees on a roof terrace stay: the roof is under them, not over them. Only the lines of the changed trees are written; no
new forest type, no change of the ground or of a house. Idempotent. Runs after every step that builds houses (citta), in the zones
of the Ticino and in the Malcantone; swap_buildings.py runs it on a finished level.
    python trees_off_houses.py LEVELROOT [--report x.json]
"""
import argparse, glob, json, os, re, sys, time
import cv2
import numpy as np
import bng
import canopy
import level_shapes as ls
import tilepool
from config import LEVEL_NAME

NOT_HOUSES = re.compile(r"^(roads|vineyards|water|terrain_skin|backdrop|walls|fences|railway|signs|lake|shore|tunnels|props|trees|groundcover"
                        r"|photo_details|croce_bedigliora|buildings/(case_auto|relief|details|catene|extras))(/|$)")
NOT_ROOF = re.compile(r"leaf|bark|fiori|erba|grass|water|acqua")    # plants and water of the hand-made places
NOT_TREES = re.compile(r"^(edge_|prop_|italy_guardrail|italy_rock|skin_)")
OVER = 2.0               # m over the ground from which a face is a roof
HEAD = 1.0               # m over the foot of the tree from which a roof is over it
OPEN = 3                 # cells: a roof is at least this wide both ways
TOUCH = 1.0              # m a crown may reach in under the edge of a roof
POT = 3.5                # m, the tallest tree that may stand under a canopy
FIT = 0.2                # m left between the top of a tree and the roof over it
SCALES = (0.85, 0.7, 0.6)   # of the size of the tree, tried after the narrower models
RES, TILE = canopy.RES, canopy.TILE
MARGIN = canopy.MAX_R + 2.0


def roof_faces(L, ter):
    """(k, 3, 3) the faces of the houses that lie OVER m or more over the ground."""
    todo = [s for s in L.shapes if not NOT_HOUSES.match("/".join(s.file.split("/")[4:-1]))]

    def one(s):
        out = []
        for _, t in L.tris(s, lambda m: not NOT_ROOF.search(m)):
            n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
            t = t[np.abs(n[:, 2]) > np.maximum(0.2 * np.linalg.norm(n, axis=1), 1e-6)]
            c = t.mean(1)
            if len(t):
                out.append(t[c[:, 2] - ter.at(c[:, 0], c[:, 1]) > OVER].astype(np.float32))
        return np.concatenate(out) if out else np.zeros((0, 3, 3), np.float32)
    got = list(tilepool.pmap(one, todo, tilepool.workers(), chunksize=8, label="roofs"))
    return np.concatenate(got).astype(np.float64) if got else np.zeros((0, 3, 3))


class Roofs:
    """The roofs round a tile: top and low (m, NaN where there is none) of every cell, thin things left out."""

    def __init__(self, tri, x0, y0, side):
        self.x0, self.y1, n = x0, y0 + side, int(round(side / RES))
        self.n = n
        self.top = canopy.raster_max_heights(tri, x0, self.y1, (n, n))
        flip = tri * [1, 1, -1]
        self.low = -canopy.raster_max_heights(flip, x0, self.y1, (n, n))
        on = cv2.morphologyEx(np.isfinite(self.top).astype(np.uint8), cv2.MORPH_OPEN, np.ones((OPEN, OPEN), np.uint8))
        self.top[on == 0] = self.low[on == 0] = np.nan

    def over(self, x, y, z):
        """The lowest and the highest roof over a foot at (x, y, z), None where there is none."""
        r, c = int((self.y1 - y) / RES), int((x - self.x0) / RES)
        if not (0 <= r < self.n and 0 <= c < self.n) or not self.top[r, c] > z + HEAD:
            return None
        low = self.low[r, c]
        return (low if low > z + HEAD else z + HEAD), self.top[r, c]

    def reach(self, x, y, z, kind, h, r):
        """How far (m) the crown of a tree at (x, y, z) reaches in under the edge of a roof."""
        k = int(np.ceil(r / RES)) + 1
        r0, c0 = int((self.y1 - y) / RES), int((x - self.x0) / RES)
        a, b = slice(max(r0 - k, 0), r0 + k + 1), slice(max(c0 - k, 0), c0 + k + 1)
        rr, cc = np.nonzero(self.top[a, b] > z + HEAD)
        if not len(rr):
            return 0.0
        rr, cc = rr + a.start, cc + b.start
        d = np.hypot(self.x0 + (cc + 0.5) * RES - x, self.y1 - (rr + 0.5) * RES - y) - RES / 2
        return float((canopy.crown_radius(kind, h, r, np.zeros(len(d)), self.top[rr, cc] - z) - d).max())


def family(types, sizes):
    """{kind: the tree types of vegetation.py this level has}: no type is ever added."""
    import vegetation
    out = {"broadleaf": [], "conifer": []}
    for cls, kind in (("deciduous_small", "broadleaf"), ("deciduous_narrow", "broadleaf"), ("deciduous_large", "broadleaf"),
                      ("conifer", "conifer")):
        for p in vegetation.MODELS[cls]:
            n = os.path.splitext(os.path.basename(p))[0]
            if n in types and n in sizes and n not in out[kind]:
                out[kind].append(n)
    return out


def put_right(roofs, sizes, fam, name, x, y, z, s):
    """What becomes of a tree: None (as it is), "out", or its new (type, scale)."""
    kind = canopy.kind_of(name)
    H0, R0 = sizes[name][:2]
    h, r = H0 * s, min(R0 * s, canopy.MAX_R)
    over = roofs.over(x, y, z)
    plant = kind in ("bush", "hedge") or "fern" in name
    if over is not None:
        return "out" if h > (over[1] - z if plant else min(over[0] - z - FIT, POT)) else None
    if plant or roofs.reach(x, y, z, kind, h, r) <= TOUCH:
        return None
    options = []
    if not name.startswith("far_"):
        for n in fam[kind] if name in fam[kind] else ():
            q = h / sizes[n][0]
            if n != name and canopy.SWAP_MIN <= q <= canopy.SWAP_MAX and sizes[n][1] * q < r - 0.05:
                options.append((n, q))
        options.sort(key=lambda o: -sizes[o[0]][1] * o[1])       # the widest that fits
    options += [(name, s * f) for f in SCALES]
    for n, q in options:
        if roofs.reach(x, y, z, kind, sizes[n][0] * q, min(sizes[n][1] * q, canopy.MAX_R)) <= TOUCH:
            return n, round(q, 4)
    return "out"


def _put(path, lines):
    with open(path + ".tmp", "w", encoding="utf-8", newline="\n") as f:
        f.write("".join(ln + "\n" for ln in lines))
    os.replace(path + ".tmp", path)                              # the level may be a hard-linked copy


def trees_off_houses_step(root, report=None):
    t0 = time.time()
    lv = f"levels/{LEVEL_NAME}"
    zi = bng.LevelFiles(root)
    tri = roof_faces(ls.LevelShapes(zi, lv), ls.Terrain(zi, lv))
    sizes = canopy.model_sizes()
    files = {}
    for f in sorted(glob.glob(os.path.join(root, *lv.split("/"), "forest", "*.forest4.json"))):
        n = os.path.basename(f)[:-len(".forest4.json")]
        if n in sizes and not NOT_TREES.match(n):
            with open(f, encoding="utf-8") as g:
                files[n] = (f, [ln for ln in g.read().splitlines() if ln.strip()])
    names, rows = sorted(files), []
    for k, n in enumerate(names):
        for j, ln in enumerate(files[n][1]):
            o = json.loads(ln)
            rows.append((*o["pos"], float(o.get("scale", 1.0)), k, j))
    A = np.array(rows, np.float64).reshape(-1, 6)
    fam = family(set(names), sizes)
    B = canopy.Bins(tri)
    key = np.floor(A[:, :2] / TILE).astype(np.int64)
    tiles = {}
    for i, t in enumerate(map(tuple, key.tolist())):
        tiles.setdefault(t, []).append(i)

    def tile(t):
        near = B.near(*t)
        if not len(near):
            return []
        x0, y0, side = t[0] * TILE - MARGIN, t[1] * TILE - MARGIN, TILE + 2 * MARGIN
        T = tri[near]
        lo, hi = T[:, :, :2].min(1), T[:, :, :2].max(1)
        T = T[(hi[:, 0] > x0) & (lo[:, 0] < x0 + side) & (hi[:, 1] > y0) & (lo[:, 1] < y0 + side)]
        if not len(T):
            return []
        roofs, out = Roofs(T, x0, y0, side), []
        for i in tiles[t]:
            x, y, z, s, k, _ = A[i]
            got = put_right(roofs, sizes, fam, names[int(k)], x, y, z, s)
            if got is not None:
                out.append((i, got))
        return out
    todo = sorted(tiles)
    found = [r for rs in tilepool.pmap(tile, todo, tilepool.workers(), chunksize=4, label="trees by the houses") for r in rs]
    lines = {n: list(files[n][1]) for n in names}
    changed, places = set(), []
    count = {"trees": len(A), "roof_faces": len(tri), "out": 0, "narrower": 0, "smaller": 0}
    for i, got in found:
        n, j = names[int(A[i, 4])], int(A[i, 5])
        ln, lines[n][j] = lines[n][j], None
        changed.add(n)
        what = "out" if got == "out" else "smaller" if got[0] == n else "narrower"
        count[what] += 1
        places.append([round(float(A[i, 0]), 1), round(float(A[i, 1]), 1), n, what])
        if got != "out":
            o = json.loads(ln)
            o["type"], o["scale"] = got
            new = json.dumps(o, separators=(",", ":"))
            if got[0] == n:
                lines[n][j] = new
            else:
                lines[got[0]].append(new)
                changed.add(got[0])
    for n in sorted(changed):
        _put(files[n][0], [ln for ln in lines[n] if ln is not None])
    print("trees_off_houses: %d trees, %d out of houses, %d with a narrower model, %d smaller (%.0f s)"
          % (count["trees"], count["out"], count["narrower"], count["smaller"], time.time() - t0), flush=True)
    if report:
        f = report if isinstance(report, (str, os.PathLike)) else None
        if f:
            with open(f, "w", encoding="utf-8") as g:
                json.dump({**count, "places": places}, g)
    return count


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("root")
    ap.add_argument("--report")
    a = ap.parse_args()
    trees_off_houses_step(a.root, a.report)
    sys.exit(0)
