"""The paint of a whole level as the 10 cm aerial photo shows it, written as beamng/dati/strisce_orto/<zone>.json.gz (2026-12-30).

    python lines_survey.py LEVELFOLDER ZONE OUT.json.gz [--box x0 y0 x1 y1] [--procs 4]

LEVELFOLDER holds levels/<name>/. The asphalt, the islands and the AI roads come from the level itself, the photo of the latest flight
and of the one before from ortho10.py. Windows of 100 m with asphalt are read in parallel (lines_photo.look), then the pieces are
chained (lines_chain) and the arrows, bars and teeth found (lines_symbols). Needs swisstopo, so .github/workflows/strisce_orto.yml
runs it; for a trial without the network MAGLIASO_ORTHO_TILES names two folders of tiles (ortho10.py).

Data: level metres, the same frame in every level. "lines": [{"c", "w", "k", "p", "on"}], "polys": [{"c", "t", "p"}], "seen": the
road asphalt that lies open to the photo, one bit a square metre (seen_mask reads it back)."""
import argparse
import base64
import gzip
import json
import os
import re
import resource
import sys
import tempfile
import time
import zlib
from multiprocessing import get_context

for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS"):       # before numpy: every process has its own core
    os.environ.setdefault(_k, "1")
import numpy as np

UNDER = 2.5            # m: asphalt so far under the terrain is a tunnel: the photo shows what lies on top
CELL = 20.0            # m, the buckets of the triangles
EDGE = 40.0            # m read beyond the core of a zone (the slices cut at the core)
OPEN = 0.6             # share of the asphalt of a square metre that must lie open
DARK = 45 * np.log(40)   # of the canvas: under trees in deep shade the photo is noise, it does not say that no paint lies there
ISLANDS = {"roads/islands": ("mp_island_top", "mp_island_kerb"), "roads/sidewalks": ("mp_sidewalk", "mp_sidewalk_kerb")}


def seen_mask(d):
    """(mask (h, w) bool, row 0 = south, x0, y0, cell) of the "seen" of a data file."""
    b = np.frombuffer(zlib.decompress(base64.b64decode(d["bits"])), np.uint8)
    return np.unpackbits(b, count=d["w"] * d["h"]).reshape(d["h"], d["w"]).astype(bool), d["x0"], d["y0"], d["cell"]


def pack_mask(m, x0, y0, cell=1.0):
    return {"x0": x0, "y0": y0, "cell": cell, "w": int(m.shape[1]), "h": int(m.shape[0]),
            "bits": base64.b64encode(zlib.compress(np.packbits(m).tobytes(), 9)).decode()}


class Buckets:
    """Plan triangles (k, 3, 2) found by place."""
    def __init__(self, T, box):
        T = T.reshape(-1, 3, 2)
        c = T.mean(1)
        T = T[((c > np.array(box[:2]) - 30) & (c < np.array(box[2:]) + 30)).all(1)].astype(np.float32)
        self.x0, self.y0 = box[0] - 40, box[1] - 40
        self.nx, self.ny = int((box[2] + 40 - self.x0) / CELL) + 1, int((box[3] + 40 - self.y0) / CELL) + 1
        i = ((T.mean(1) - [self.x0, self.y0]) / CELL).astype(np.int64)
        key = i[:, 1] * self.nx + i[:, 0]
        o = np.argsort(key, kind="stable")
        self.T = T[o]
        self.at = np.searchsorted(key[o], np.arange(self.nx * self.ny + 1))

    def near(self, x0, y0, x1, y1, m=8.0):
        """The triangles whose centre lies in the box widened by m."""
        i0, i1 = (int(np.clip((v - self.x0) / CELL, 0, self.nx - 1)) for v in (x0 - m, x1 + m))
        j0, j1 = (int(np.clip((v - self.y0) / CELL, 0, self.ny - 1)) for v in (y0 - m, y1 + m))
        return np.concatenate([self.T[self.at[j * self.nx + i0]:self.at[j * self.nx + i1 + 1]] for j in range(j0, j1 + 1)])

    def fill(self, im, x0, y1, value=1):
        """Draws the triangles into im, 0.1 m a pixel, whose upper left corner is (x0, y1)."""
        import cv2
        h, w = im.shape
        P = self.near(x0, y1 - h * .1, x0 + w * .1, y1)
        q = np.round(np.stack([(P[..., 0] - x0) * 160 - 8, (y1 - P[..., 1]) * 160 - 8], -1)).astype(np.int32)
        for t in q:
            cv2.fillConvexPoly(im, t, value, cv2.LINE_8, 4)


def read_level(root, zone):
    """(asphalt (k, 3, 2), islands (k, 3, 2), AI roads as lines_chain.Axes wants them) of the level."""
    import bng
    import straight_lines as sl
    from level_shapes import LevelShapes
    from markings_net import CARRIAGE_MATS
    from road_lips import Ground
    zi = bng.LevelFiles(root)
    lv = next(n for n in zi.namelist() if n.endswith("/theTerrain.ter")).rsplit("/", 1)[0]
    L = LevelShapes(zi, lv)
    road, isl = [], []
    for s in L.shapes:
        if s.group == "roads/surfaces":
            road += [T.astype(np.float32) for _, T in L.tris(s, keep=lambda m: m in CARRIAGE_MATS)]
        elif s.group in ISLANDS:
            isl += [T[:, :, :2].astype(np.float32) for _, T in L.tris(s, keep=lambda m, g=ISLANDS[s.group]: m in g)]
    if not road:
        raise SystemExit(0)                                # no road, no file
    road = np.concatenate(road)
    c = road.mean(1)
    road = road[c[:, 2] > Ground(zi, lv).terrain(c[:, 0], c[:, 1]) - UNDER][:, :, :2]
    rows = [json.loads(ln) for ln in zi.read(f"{lv}/main/MissionGroup/AIRoads/items.level.json").decode().splitlines() if ln.strip()]
    roads = [dict(X=r.X, T=r.T, s=r.s, z=r.z, w=r.w, name=r.name, one=r.oneway, drive=r.drive) for r in sl.long_roads(rows)]
    return road, np.concatenate(isl) if isl else np.zeros((0, 3, 2), np.float32), roads


G = {}                 # what the processes share: road, isl (Buckets), cv (Canvas)


def photo(x0, y1, w, h, before=False):
    """BGR of w x h pixels from the upper left corner (x0, y1); None where the photo has nothing."""
    import ortho10
    X, Y = np.meshgrid(x0 + (np.arange(w) + .5) * .1, y1 - (np.arange(h) + .5) * .1)
    for k in range(4):
        try:
            v = ortho10.sample(X, Y, before)
            break
        except Exception as e:                             # the network: the file is opened anew
            if k == 3:
                raise
            print(f"photo at {x0:.0f}, {y1:.0f}: {e}", flush=True)
            time.sleep(5 * 4 ** k)
            ortho10._local.ds = {}
    v = np.nan_to_num(v).clip(0, 255).astype(np.uint8).reshape(h, w, 3)
    return v[:, :, ::-1].copy() if v.any() else None


def one(a):
    """A window: its pieces of paint, clipped to it, in level metres, and the open square metres; the canvas is written on the way."""
    import cv2
    import lines_photo as lp
    cv2.setNumThreads(1)
    cv, (i, j) = G["cv"], a
    p, n = int(round(lp.PAD * 10)), int(round(lp.WIN * 10))
    col, row = i * n, j * n                                # the upper left pixel of what is read (the canvas is PAD wider)
    x0, y1 = cv.x0 + col * .1, cv.y1 - row * .1
    m = np.zeros((n + 2 * p, n + 2 * p), np.uint8)
    G["road"].fill(m, x0, y1)
    if not m[p:-p, p:-p].any():
        return None
    m = cv2.dilate(m, np.ones((7, 7), np.uint8))
    o = np.zeros_like(m)
    G["isl"].fill(o, x0, y1)
    m[cv2.erode(o, np.ones((7, 7), np.uint8)) > 0] = 0             # the painted outline of an island lies at its kerb
    # only the rectangle with roads, whole metres
    ys, xs = np.flatnonzero(m[p:-p, p:-p].any(1)), np.flatnonzero(m[p:-p, p:-p].any(0))
    if not len(ys):
        return None
    r0, r1, c0, c1 = ys[0] // 10 * 10, (ys[-1] // 10 + 1) * 10, xs[0] // 10 * 10, (xs[-1] // 10 + 1) * 10
    m = m[r0:r1 + 2 * p, c0:c1 + 2 * p] > 0
    col, row = col + int(c0), row + int(r0)
    x0, y1 = cv.x0 + col * .1, cv.y1 - row * .1
    h, w = m.shape
    im = photo(x0, y1, w, h)
    if im is None:
        return None
    P, T = lp.look(im, m, photo(x0, y1, w, h, True), G["soft"].get((i // VOTE, j // VOTE)))
    cv.put(P, col, row, m)
    out = []
    for t, f in T:
        ins = (t[:, 0] >= p - .5) & (t[:, 0] < w - p - .5) & (t[:, 1] >= p - .5) & (t[:, 1] < h - p - .5)
        e = np.flatnonzero(np.diff(np.r_[0, ins.astype(int), 0]))
        g = np.column_stack([x0 + (t[:, 0] + .5) * .1, y1 - (t[:, 1] + .5) * .1, t[:, 2]])
        out += [(g[u:v], f) for u, v in zip(e[::2], e[1::2]) if v - u >= 3]
    q = np.asarray(cv.q[row + p:row + h - p, col + p:col + w - p])
    sq = lambda b: b.reshape(b.shape[0] // 10, 10, b.shape[1] // 10, 10).sum((1, 3))
    road, open_ = sq(q > 127), sq((q > 127) & ((q & 127) > 70) & (np.asarray(cv.lg[row + p:row + h - p, col + p:col + w - p]) > DARK))
    return out, (row + p) // 10, (col + p) // 10, (road > 20) & (open_ > OPEN * road)


VOTE = 5                 # windows: the kind of photo is found for squares of 500 m


def soft(b):
    """lines_photo.is_soft of the window b, None without a photo."""
    import lines_photo as lp
    n = int(lp.WIN / .1)
    im = photo(G["cv"].x0 + lp.PAD + b[0] * lp.WIN, G["cv"].y1 - lp.PAD - b[1] * lp.WIN, n, n)
    return None if im is None else lp.is_soft(im.astype(np.float32).mean(-1) + 6)


def kinds(todo, pool):
    """{square of VOTE windows: whether its photo is a coarse one}, by the vote of four windows of it and of each square round it: a single
    window with little in it but shade or bright concrete can look coarse in a sharp photo."""
    Q = {}
    for b in todo:
        Q.setdefault((b[0] // VOTE, b[1] // VOTE), []).append(b)
    ask = [(q, b) for q, B in Q.items() for b in B[::max(len(B) // 4, 1)][:4]]
    got = {}
    for (q, _), v in zip(ask, pool.map(soft, [b for _, b in ask], chunksize=4)):
        if v is not None:
            got.setdefault(q, []).append(v)
    V = {q: [v for i in (-1, 0, 1) for j in (-1, 0, 1) for v in got.get((q[0] + i, q[1] + j), [])] for q in Q}
    return {q: bool(np.mean(got.get(q, v) + v) > .5) for q, v in V.items() if v}


def flights(tiles):
    """"2024+2021": the years of most tiles."""
    from collections import Counter
    years = [Counter(re.findall(r"dop10_(\d{4})_", " ".join(d.values()))).most_common(1) for d in tiles]
    return "+".join(y[0][0] for y in years if y)


BLOCK, ROUND = 800.0, 80.0         # m: the lines are chained in blocks, with what lies round them


def chain(b):
    """The exported lines of the block with the lower left corner b: chained with the pieces round it, cut at its border."""
    import lines_chain as lc
    x, y = b
    M = G["mid"]
    k = np.flatnonzero((M[:, 0] > x - ROUND) & (M[:, 0] < x + BLOCK + ROUND) & (M[:, 1] > y - ROUND) & (M[:, 1] < y + BLOCK + ROUND))
    R = lc.lines([G["T"][i] for i in k], G["cv"], G["axes"])
    out = []
    for r in lc.export(R, G["cv"], G["axes"], (x - ROUND, y - ROUND, x + BLOCK + ROUND, y + BLOCK + ROUND)):
        P = np.asarray(r["p"], float)
        L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
        on = []
        for a, e in r["on"]:
            s = np.linspace(a, e, max(int((e - a) / .1), 1) + 1)
            q = np.column_stack([np.interp(s, L, P[:, i]) for i in (0, 1)])
            ins = (q[:, 0] >= x) & (q[:, 0] < x + BLOCK) & (q[:, 1] >= y) & (q[:, 1] < y + BLOCK)
            c = np.flatnonzero(np.diff(np.r_[0, ins.astype(int), 0]))
            on += [[round(float(s[i]), 2), round(float(s[min(j, len(s) - 1)]), 2)] for i, j in zip(c[::2], c[1::2])]
        on = [v for v in on if v[1] - v[0] > .05]
        if on:
            out.append({**r, "on": on})
    return out, R if G["keep"] else len(R)


def survey(root, zone, box=None, procs=4, keep=None, log=print):
    """The data of a level; keep: a folder for the pieces and the canvas (trials)."""
    import pickle

    import area
    import config
    import lines_chain as lc
    import lines_photo as lp
    import lines_symbols
    import lines_words
    import ortho10
    t = time.time()
    say = lambda s: log(f"{time.time() - t:6.0f} s  {s}", flush=True)
    tiles = ortho10.tile_index(), ortho10.before_index()          # found once, before the processes start
    road, isl, roads = read_level(root, zone)
    if box is None:
        core = config.ZONE["core_local"] if getattr(config, "ZONE", None) else area.bounds(0.0)
        lo, hi = np.maximum(road.min((0, 1)), np.array(core[:2]) - EDGE), np.minimum(road.max((0, 1)), np.array(core[2:]) + EDGE)
        box = [*np.floor(lo), *np.ceil(hi)]
    nx, ny = (int(np.ceil((box[k + 2] - box[k]) / lp.WIN)) for k in (0, 1))
    if nx < 1 or ny < 1:                                  # ti_1_9: all of its road lies outside of its core, a neighbour reads it
        say(f"{zone}: no road inside the zone, nothing to read")
        raise SystemExit(0)
    x0, y0 = float(np.floor(box[0])), float(np.floor(box[1]))
    x1, y1 = x0 + nx * lp.WIN, y0 + ny * lp.WIN
    say(f"{zone}: {len(road):,} faces of road, {len(roads):,} AI roads, {nx} x {ny} windows")
    G["road"], G["isl"] = Buckets(road, (x0, y0, x1, y1)), Buckets(isl, (x0, y0, x1, y1))
    del road, isl
    B = G["road"]
    todo = [(i, j) for j in range(ny) for i in range(nx)
            if len(B.near(x0 + i * lp.WIN, y1 - (j + 1) * lp.WIN, x0 + (i + 1) * lp.WIN, y1 - j * lp.WIN, 2.0))]
    with tempfile.TemporaryDirectory(prefix="lines_") as tmp:
        P = lp.PAD                                         # whole metres: the squares of the mask lie on it
        cv = G["cv"] = lp.Canvas((x0 - P, y0 - P, x1 + P, y1 + P), keep or tmp)         # sparse files: only the windows take room
        with get_context("fork").Pool(procs) as pool:
            G["soft"] = kinds(todo, pool)
        say(f"the photo is a coarse one in {sum(G['soft'].values())} of {len(G['soft'])} squares")
        seen, T, n = np.zeros((cv.h // 10, cv.w // 10), bool), [], 0
        # each process reads its row of windows from left to right: the photo's blocks are in its cache
        with get_context("fork").Pool(procs, maxtasksperchild=200) as pool:
            for k, r in enumerate(pool.imap_unordered(one, todo, chunksize=4)):
                if k % 200 == 199:
                    say(f"{k + 1} of {len(todo)} windows")
                if r is not None:
                    T += r[0]
                    seen[r[1]:r[1] + r[3].shape[0], r[2]:r[2] + r[3].shape[1]] = r[3]
                    n += 1
        say(f"{n} windows with road, {len(T):,} pieces")
        if not n:
            print(f"{zone}: no road in the photo, no file")
            raise SystemExit(0)
        if keep:
            pickle.dump(((cv.x0, cv.y0, cv.x1, cv.y1), T), open(os.path.join(keep, "t.pkl"), "wb"))
        A = lc.Axes(roads)
        G.update(T=T, axes=A, mid=np.array([t[len(t) // 2, :2] for t, _ in T]), keep=bool(keep))
        blocks = sorted({(float(i), float(j)) for i, j in np.floor((G["mid"] - [x0, y0]) / BLOCK) * BLOCK + [x0, y0]})
        with get_context("fork").Pool(procs, maxtasksperchild=4) as pool:
            got = pool.map(chain, blocks, chunksize=1)
        lines = [r for g, _ in got for r in g]
        say(f"{len(lines):,} lines in {len(blocks)} blocks")
        if keep:
            pickle.dump([r for _, R in got for r in R], open(os.path.join(keep, "l.pkl"), "wb"))
        S = lines_symbols.sane(lines_symbols.symbols(cv, T, None, A, procs=procs), lines, A)
        # the names of places stand by arrows; ZONA 30 is laid by markings_net, lines_orto keeps it
        W = lines_words.words(cv, None, A, procs, [np.mean(p["p"], 0) for p in S if p["t"] == "arrow"])
        W = [w for w in W if w["s"] not in (*lines_words.ZONES, *lines_words.SPEEDS)]
        S += W
        say(f"{len({(w['s'], tuple(w['at'])) for w in W})} words")
        say(f"{len(S):,} symbols")
    seen = seen[::-1]                                      # row 0 = south
    ys, xs = np.flatnonzero(seen.any(1)), np.flatnonzero(seen.any(0))
    a, b = (int(ys[0]), int(xs[0])) if len(ys) else (0, 0)
    seen = seen[a:ys[-1] + 1, b:xs[-1] + 1] if len(ys) else seen[:1, :1]
    out = {"zone": zone, "photo": flights(tiles), "lines": lc.without(lines, S), "polys": S,
           "seen": pack_mask(seen, x0 - P + b, y0 - P + a)}
    mem = [resource.getrusage(w).ru_maxrss / 2 ** 20 for w in (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN)]
    say(f"{len(out['lines']):,} lines, {int(seen.sum()):,} m2 of open road; peak {mem[0]:.1f} GB, a process {mem[1]:.1f} GB")
    return out


def write(out, path):
    """Byte for byte the same for the same data."""
    with open(path, "wb") as f, gzip.GzipFile(filename="", mode="wb", fileobj=f, mtime=0) as z:
        z.write(json.dumps(out, separators=(",", ":")).encode())


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("level")
    ap.add_argument("zone")
    ap.add_argument("out")
    ap.add_argument("--box", type=float, nargs=4)
    ap.add_argument("--procs", type=int, default=4)
    ap.add_argument("--keep")
    q = ap.parse_args()
    if q.keep:
        os.makedirs(q.keep, exist_ok=True)
    write(survey(q.level, q.zone, q.box, q.procs, q.keep), q.out)
    print(q.out, os.path.getsize(q.out) // 1024, "KB", file=sys.stderr)
