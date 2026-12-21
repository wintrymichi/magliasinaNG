"""Fewer forest items: the single verge plants joined two by two, and the clumps drawn as far as the singles (v3.5).

verge_grass lays 3.3 million grass plants along the road edges. Where four of a row lie straight on even ground they are
one forest item (a clump), all others are items of their own: 910,000 of the level's 2.36 million, and the game keeps a
record in memory for each. A single road edge bends too much for a clump, but any two plants can share an item.

PAIRS: two single plants close to each other become one item of a two-plant shape. Two plants differ from every other
two in their distance, their kinds, their sizes and the turn of each about its own stem, so one shape can only stand
for many pairs if something gives. What may give, and what may not:
- kept exactly: the number of plants, the kind of each, the blades of each kind (cut out of the level's own .dae),
  upright blades (the item is only turned about the vertical, not tilted along the slope as a clump is);
- kept within TOL m: the place of every plant, sideways and in height, each on its own, and none is raised by more
  than LIFT, so that no blade leaves the ground. The rest stay single;
- kept within SCALE_TOL: the size of every plant (the two share the mean of theirs, so the sum stays the same);
- NOT kept: the turn of a plant about its stem. The blades of a plant stand scattered at random round it, so it is the
  same plant seen from another side, but a picture taken before and after is not the same pixel for pixel. Keeping
  the turn as well (to 3 cm at the blades) would take a shape for nearly every pair, which saves nothing.
Only the MAX_SHAPES shapes that stand for the most pairs are made, and none for fewer than MIN_ITEMS: every shape is a
mesh and a draw call of its own.

CLUMPS stay as they are but for one number. verge_grass gives them the detail size of a shape of 1.4 m radius; theirs is
1.2 m, so they went out at 27-31 m while the single plants beside them stay to 36-50 m, and the verge thinned out
between. They get the size that shows them as far as the mean of their own plants. A pair goes as far as the farther of
its two. (Distances by the project's rule radius * 1000 / size at 1000 px per metre at 1 m.)
Two clumps in one item (8 plants) was tried and left out: a clump has 8 layouts and lies either way round, so to keep
the kinds and 3 cm, 5,050 pairs of clumps would need 150 more shapes.

ROTATIONS of all forest items are written with 6 decimals instead of up to 17: 0.01 mm at the edge of a 10 m crown.

The pairs are named edge_tall_pair_* and edge_tuft_pair_* (after the first of the two), so that the steps that know the
plants by the start of their names take them for the same: lite thins them, perf_clean counts them as verge plants.

The shapes are .dae like those of all forest items: dae2cdae leaves these uncompiled, since the forest was only ever
tested with .dae. Runs after perf_clean (which knows the plants by their single names) and before package. Do not run
verge_grass.tufts_step afterwards: it lays all plants anew and does not know the pairs. Idempotent: art/perf_forest.json
marks a level that had it. Alone: python perf_forest.py LEVELROOT [REPORT.json]
"""
import glob, json, os, re, sys, tempfile, time, uuid, zlib
import numpy as np
from scipy.spatial import cKDTree
import bng
import lod
from config import LEVEL_NAME

PIX_K = 1000.0               # px of 1 m at 1 m (optimize_level.PIX_K)
SINGLE = r"edge_(?:tuft|tall|lawn)_[a-z]"
CLUMP = r"edge_clump_[a-z0-9]+_\d+"
TOL = 0.029                  # m a plant may move, in plan and in height (3 cm with the rounding of the items)
LIFT = 0.02                  # m the lower of the two may be raised: the blades' feet stand 2.4-3.6 cm in the ground
SCALE_TOL = 0.1              # of the size 1 of a plant (they run from 0.8 to 1.2)
FIRST, STEP, BINS = 0.20, 0.115, 8       # m: distance of the two plants in the shapes; a step is 2 TOL each way
MAX_SHAPES, MIN_ITEMS = 64, 300
MARK = "art/perf_forest.json"
GC = "art/shapes/groundcover"
_LINE = re.compile(rb'"pos":\s*\[([^\]]*)\],\s*"rotationMatrix":\s*\[([^\]]*)\],\s*"scale":\s*([^,}\s]*)')
_ROT = re.compile(rb'("rotationMatrix":\s*\[)([^\]]*)')
_LONG = re.compile(rb"-?\d+\.\d{7,}(?:[eE][-+]?\d+)?|-?\d+(?:\.\d+)?[eE][-+]?\d+")


def _six(m):
    s = (b"%.6f" % float(m[0])).rstrip(b"0").rstrip(b".")
    return b"0" if s in (b"-0", b"") else s


def short(text):
    """Forest lines with the numbers of rotationMatrix cut to 6 decimals; everything else byte for byte."""
    return _ROT.sub(lambda m: m[1] + _LONG.sub(_six, m[2]), text)


def read_items(path):
    """(k, 4) x, y, z, scale of the items of a forest file, one per line."""
    out = []
    with open(path, "rb") as f:
        for line in f:
            m = _LINE.search(line)
            if m:
                out.append([float(v) for v in m[1].split(b",")] + [float(m[3])])
            elif line.strip():
                o = json.loads(line)
                out.append(list(o["pos"]) + [o.get("scale", 1.0)])
            else:
                raise SystemExit(f"perf_forest: empty line in {path}")
    return np.array(out, np.float64).reshape(-1, 4)


def match(a, b, cost, n):
    """Pairs (rows of a, b) that share no plant: round after round every pair that is the best of both its plants. Best
    is a plant with few other partners left, then the lowest cost (0-9)."""
    left, out = np.arange(len(a)), []
    while len(left):
        p, q = a[left], b[left]
        deg = np.bincount(p, minlength=n) + np.bincount(q, minlength=n)
        o = np.lexsort((left, np.minimum(deg[p], deg[q]) * 10.0 + cost[left]))
        rank = np.empty(len(o), np.int64)
        rank[o] = np.arange(len(o))
        best = np.full(n, len(o), np.int64)
        np.minimum.at(best, p, rank)
        np.minimum.at(best, q, rank)
        g = (best[p] == rank) & (best[q] == rank)
        out.append(left[g])
        used = np.zeros(n, bool)
        used[p[g]] = used[q[g]] = True
        left = left[~(used[p] | used[q])]
    return np.sort(np.concatenate(out)) if out else left


def choose(X, T, nk):
    """The pairs of the plants X (k, 4: x, y, z, scale) of kinds T: (a, b, shape), shape = (kind a * nk + kind b) *
    BINS + distance bin, kind a <= kind b."""
    pr = cKDTree(X[:, :2]).query_pairs((FIRST + (BINS - 1) * STEP + 2 * TOL) * 1.25, output_type="ndarray")
    pr = pr[np.abs(X[pr[:, 0], 2] - X[pr[:, 1], 2]) <= 2 * TOL]
    pr.sort(1)
    pr = pr[np.lexsort((pr[:, 1], pr[:, 0]))]                # the same choice whatever the tree's order
    a, b = pr[:, 0], pr[:, 1]
    sw = T[a] > T[b]
    a, b = np.where(sw, b, a), np.where(sw, a, b)
    s = np.round((X[a, 3] + X[b, 3]) / 2, 3)
    d = np.hypot(X[a, 0] - X[b, 0], X[a, 1] - X[b, 1])
    k = np.clip(np.rint((d / s - FIRST) / STEP), 0, BINS - 1).astype(np.int64)
    D = s * (FIRST + k * STEP)
    ep, ez = np.abs(d - D), np.abs(X[a, 2] - X[b, 2])
    low = lower(ez, d, D)
    es = np.abs(X[a, 3] - X[b, 3]) / 2
    ok = (ep <= 2 * TOL) & (ez / 2 + low <= TOL) & (es <= SCALE_TOL)
    a, b, ep, ez, es = a[ok], b[ok], ep[ok], ez[ok], es[ok]
    key = (T[a] * nk + T[b]) * BINS + k[ok]
    cost = (ep + ez) * 5 + es * 3
    n = len(X)
    while True:                                              # the poorest shapes go, their plants look for others
        w = match(a, b, cost, n)
        u, c = np.unique(key[w], return_counts=True)
        if not len(u) or (len(u) <= MAX_SHAPES and c.min() >= MIN_ITEMS):
            return a[w], b[w], key[w]
        c = c * (c >= MIN_ITEMS)
        m = max(min(MAX_SHAPES, len(u) - 1), int(len(u) * 0.75)) if len(u) > MAX_SHAPES else len(u)
        keep = u[np.argsort(-c, kind="stable")][:m]
        keep = keep[c[np.searchsorted(u, keep)] > 0]
        g = np.isin(key, keep)
        a, b, cost, key = a[g], b[g], cost[g], key[g]


def lower(h, d, D):
    """m to put an item under the middle of its two plants, h m apart in height and d in plan, that it sets D apart: the
    lower one, raised by h / 2 and a little more where it moves on down the slope, comes up LIFT m at most."""
    return np.maximum(h / 2 * np.maximum(D / d, 1.0) - LIFT, 0.0)


def shape(path):
    """The blades of a plant's .dae: [(material, corners (k, 3), uv (k, 2), normals (k, 3), triangles)], its detail size
    and the distance it is drawn to."""
    with open(path, encoding="utf-8") as f:
        t = f.read()
    parts = []
    for mat, P, U, N, _ in lod.parse_geom(t, "g"):
        r, inv = np.unique(np.concatenate([P, U, N], 2).reshape(-1, 8), axis=0, return_inverse=True)
        parts.append((mat, r[:, :3], r[:, 3:5], r[:, 5:], inv.reshape(-1, 3)))
    size = int(re.search(r'<node id="[^"]*_a(\d+)"', t)[1])
    return parts, size, radius([p[1] for p in parts]) * PIX_K / size


def radius(Ps):
    """Half the diagonal of the box, as the game takes a shape's radius."""
    P = np.concatenate(Ps)
    return float(np.linalg.norm(P.max(0) - P.min(0)) / 2)


def turned(P, yaw, x):
    c, s = np.cos(yaw), np.sin(yaw)
    return P @ np.array([[c, s, 0], [-s, c, 0], [0, 0, 1.0]]) + [x, 0, 0]


def pair_dae(path, name, two, dist):
    """Two plants, dist m apart along local x, each turned by an angle of its own. Returns the size it is drawn from."""
    rng = np.random.default_rng(zlib.crc32(name.encode()))
    mb, Ps = bng.MeshBuilder(), []
    for x, (parts, _, _) in zip((-dist / 2, dist / 2), two):
        yaw = rng.uniform(0, 2 * np.pi)
        for mat, P, U, N, T in parts:
            Ps.append(turned(P, yaw, x))
            mb.add(mat, Ps[-1], U, turned(N, yaw, 0), tris=T)
    size = max(int(radius(Ps) * PIX_K / max(t[2] for t in two)), 1)
    mb.write_dae(path, name="edgepair", detail=size, weld=False)
    return size


def clump_sizes(lv, dist, st):
    """The clumps' detail size: as far as the mean of their plants (the kinds of the group, else all)."""
    for p in sorted(glob.glob(f"{lv}/{GC}/edge_clump_*.dae")):
        name = os.path.basename(p)[:-4]
        if not re.fullmatch(CLUMP, name):
            continue
        parts, old, far = shape(p)
        kinds = [k for k in dist if k.startswith("edge_lawn") == ("_lawn_" in name)
                 and (k.startswith("edge_tuft") or "_r0_" not in name)]
        if not kinds:
            continue
        new = int(round(old * far / np.mean([dist[k] for k in kinds])))
        if new >= old:
            continue
        with open(p, encoding="utf-8") as f:
            t = f.read()
        t2 = re.sub(r'(<(?:node|geometry|instance_geometry)[^>]*)', lambda m: m[1].replace(f'_a{old}"', f'_a{new}"'), t)
        _write(p, t2.encode("utf-8"))
        st["clump_shapes"][name] = [old, new, round(far, 1), round(old * far / new, 1)]


def forest_step(root, report=None, workers=1):
    t0 = time.time()
    lv = root if os.path.isdir(os.path.join(root, "forest")) else os.path.join(root, "levels", LEVEL_NAME)
    if os.path.exists(os.path.join(lv, MARK)):
        print("perf_forest: already run on this level (%s): nothing done" % MARK, flush=True)
        return {"skipped": "already run"}
    files = sorted(glob.glob(f"{lv}/forest/*.forest4.json"))
    mdn = f"{lv}/art/forest/managedItemData.json"
    if not files or not os.path.exists(mdn):
        print("perf_forest: no forest in this level: nothing done", flush=True)
        return {"skipped": "no forest"}
    with open(mdn, encoding="utf-8") as f:
        managed = json.load(f)
    kinds = [k for k in (os.path.basename(p)[:-len(".forest4.json")] for p in files)
             if re.fullmatch(SINGLE, k) and k in managed and os.path.exists(f"{lv}/{GC}/{k}.dae")]
    st = dict(files=len(files), items_before=0, items_after=0, bytes_before=0, bytes_after=0, singles_before={},
              singles_after={}, pairs=0, pair_shapes={}, clump_shapes={})
    plants = {k: shape(f"{lv}/{GC}/{k}.dae") for k in kinds}
    XX = [read_items(f"{lv}/forest/{k}.forest4.json") for k in kinds]
    start = np.cumsum([0] + [len(x) for x in XX])
    X = np.concatenate(XX) if XX else np.zeros((0, 4))
    T = np.repeat(np.arange(len(kinds)), [len(x) for x in XX])
    del XX
    if len(X) > 1:
        a, b, key = choose(X, T, len(kinds))
    else:
        a = b = key = np.zeros(0, np.int64)
    joined = np.zeros(len(X), bool)
    joined[a] = joined[b] = True
    assert int(joined.sum()) == 2 * len(a)
    err = [0.0, 0.0, 0.0]
    for q in np.unique(key):
        g = np.flatnonzero(key == q)
        ka, kb, i = kinds[q // BINS // len(kinds)], kinds[q // BINS % len(kinds)], int(q % BINS)
        dist = FIRST + i * STEP
        name = "%s_pair_%s_%s_%d" % (ka[:9], ka[5:].replace("_", ""), kb[5:].replace("_", ""), i)
        A, B = X[a[g]], X[b[g]]
        if ka == kb:                                         # either way round, so that they do not all look alike
            f = (np.rint(A[:, 0] * 1000).astype(np.int64) + np.rint(A[:, 1] * 1000).astype(np.int64)) % 2 == 1
            A, B = np.where(f[:, None], B, A), np.where(f[:, None], A, B)
        C, u = (A[:, :3] + B[:, :3]) / 2, B[:, :2] - A[:, :2]
        s, d = np.round((A[:, 3] + B[:, 3]) / 2, 3), np.linalg.norm(u, axis=1)
        C[:, 2] -= lower(np.abs(A[:, 2] - B[:, 2]), d, s * dist)
        C, u = np.round(C, 3), np.round(u / d[:, None], 6) + 0.0
        for sg, Q in ((-1, A), (1, B)):                      # where the written item puts the two plants
            D = C[:, :2] + sg * (s * dist / 2)[:, None] * u - Q[:, :2]
            err = [max(err[0], float(np.hypot(*D.T).max())), max(err[1], float(np.abs(C[:, 2] - Q[:, 2]).max())),
                   max(err[2], float(np.abs(s - Q[:, 3]).max()))]
        with tempfile.TemporaryDirectory() as td:
            size = pair_dae(os.path.join(td, "x.dae"), name, (plants[ka], plants[kb]), dist)
            with open(os.path.join(td, "x.dae"), "rb") as f:
                _write(f"{lv}/{GC}/{name}.dae", f.read())
        num = lambda v: "%g" % v if v == int(v) else repr(float(v))
        text = "".join('{"ctxid":1,"pos":[%s],"rotationMatrix":[%s,%s,0,%s,%s,0,0,0,1],"scale":%s,"type":"%s"}\n' % (
            ",".join(repr(float(v)) for v in c), num(x), num(y), num(-y + 0.0), num(x), num(z), name)
            for c, (x, y), z in zip(C, u, s)).encode()
        _write(f"{lv}/forest/{name}.forest4.json", text)
        managed[name] = {"name": name, "internalName": name, "class": "TSForestItemData",
                         "persistentId": str(uuid.uuid5(uuid.NAMESPACE_URL, f"/levels/{LEVEL_NAME}/{name}")),
                         "radius": 0.6, "shapeFile": f"/levels/{LEVEL_NAME}/{GC}/{name}.dae"}
        st["pairs"] += len(g)
        st["items_after"] += len(g)
        st["bytes_after"] += len(text)
        st["pair_shapes"][name] = [len(g), size]
    if st["pairs"]:
        _write(mdn, json.dumps(managed, indent=1).encode("utf-8"))
        assert err[0] <= 0.03 and err[1] <= 0.03, err
        st["max_plan_height_scale_error"] = [round(v, 4) for v in err]
    clump_sizes(lv, {k: p[2] for k, p in plants.items()}, st)
    changed = 0
    for p in files:
        with open(p, "rb") as f:
            old = f.read()
        k = os.path.basename(p)[:-len(".forest4.json")]
        lines = old.splitlines(True)
        n = len(lines)
        if k in kinds:
            o = start[kinds.index(k)]
            lines = [l for l, j in zip(lines, joined[o:o + n]) if not j]
            st["singles_before"][k], st["singles_after"][k] = n, len(lines)
        new = short(b"".join(lines))
        st["items_before"] += n
        st["items_after"] += len(lines)
        st["bytes_before"] += len(old)
        st["bytes_after"] += len(new)
        if new != old:
            _write(p, new)
            changed += 1
    st["files_changed"] = changed
    if not (changed or st["pairs"] or st["clump_shapes"]):
        print("perf_forest: nothing to join, to shorten or to correct: nothing done", flush=True)
        return {"skipped": "nothing to do"}
    assert st["items_before"] == st["items_after"] + st["pairs"]
    st["seconds"] = round(time.time() - t0)
    _write(os.path.join(lv, MARK), json.dumps(st, indent=1).encode())
    print("perf_forest:", json.dumps(st), flush=True)
    if report:
        _write(report, json.dumps(st, indent=1).encode())
    return st


def _write(path, data):
    """A new file in the place of the old one: the level may be a hard-linked copy (cp -al)."""
    with open(path + ".tmp", "wb") as f:
        f.write(data)
    os.replace(path + ".tmp", path)


if __name__ == "__main__":
    forest_step(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
