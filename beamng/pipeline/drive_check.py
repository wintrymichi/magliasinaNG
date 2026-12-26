"""Can every road of a finished level be driven? A report, nothing is changed (Ticino v3.8).

michi, 2026-12-24: "tutte le strade devono essere percorribili". check_level.py and drive_test.py compare the level with
the network of the build (work/): they do not see tunnels, nor what the finish steps did later. This one looks at the
level alone, a folder or a zip, at what a car collides with (the shapes of the scene that collide, and the ground but for
its holes), along every AI road: every STEP m, on the middle and on both sides.

- void: nothing to stand on within DOWN m under the road's height (the car falls);
- step: the floor jumps by more than JUMP m between two stations (STEP m apart);
- ground: the terrain lies over the road, more than OVER m;
- low: something hangs less than CLEAR m over the road;
- wall: an upright face crosses the lane KNEE m over the floor;
- narrow: the floor is missing or falls away EDGE m inside the edge of the road.
Stations of one kind that touch make one event. Output: <level>/drive_check.json (or --out) with every event (kind, road, place, length,
worst value), counts and km by kind, and the worst ones on the console. Trees and posts of the forest are not looked at.
    python drive_check.py <folder with levels/ or zip> [--out file.json]"""
import json, os, sys, time
import numpy as np
import level_shapes as ls
import tilepool

STEP = 0.5
DOWN, UP = 1.5, 1.0         # m under and over the height of the AI road: the floor is looked for there
JUMP = 0.22
OVER = 0.10
CLEAR = 2.3
SHIFTS = (-0.5, 0.5, -1.0, 1.0)    # m beside the line: a fault that is gone there is none
SLANT = 3                   # stations a slanting wall may move by at a shift (45 degrees and a bit at 1 m)
KNEE = 0.45
EDGE = 0.6
DROP = 0.35                 # m the floor may fall towards the edge of the road
END = 3.0                   # m at the open end of a road that do not count
BLOCK = 256.0               # m, side of the squares worked on one after the other
KINDS = ("void", "step", "ground", "low", "wall", "narrow")


def stations(objs):
    """Points every STEP m on the AI roads: P (n, 3), right (n, 2), half width, road index, m along, metres to the ends."""
    out = []
    for i, o in enumerate(objs):
        N = np.asarray(o["nodes"], np.float64)
        d = np.linalg.norm(np.diff(N[:, :2], axis=0), axis=1)
        N = N[np.r_[True, d > 1e-3]]
        if len(N) < 2:
            continue
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(N[:, :2], axis=0), axis=1))]
        q = np.arange(0.0, s[-1], STEP)
        A = np.stack([np.interp(q, s, N[:, k]) for k in range(4)], 1)
        t = np.stack([np.interp(q + 0.5, s, N[:, k]) - np.interp(q - 0.5, s, N[:, k]) for k in (0, 1)], 1)
        t /= np.maximum(np.linalg.norm(t, axis=1), 1e-9)[:, None]
        out.append(np.c_[A, t[:, 1], -t[:, 0], np.full(len(q), i), q, np.minimum(q, s[-1] - q)])
    return np.concatenate(out) if out else np.zeros((0, 9))


def levels_over(P, T, ter, hole):
    """All the heights of the faces T and of the ground over and under the points: (point index, height, is ground)."""
    p, t = ls.pairs(P, T, 0.005)
    q = T[t]
    e, f, r = q[:, 1] - q[:, 0], q[:, 2] - q[:, 0], P[p] - q[:, 0]
    det = e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0]
    z = q[:, 0, 2] + (r[:, 0] * f[:, 1] - r[:, 1] * f[:, 0]) / det * e[:, 2] + (e[:, 0] * r[:, 1] - e[:, 1] * r[:, 0]) / det * f[:, 2]
    g = np.flatnonzero(~hole)
    return np.r_[p, g], np.r_[z, ter[g]], np.r_[np.zeros(len(p), bool), np.ones(len(g), bool)]


def solid(data, name, kind):
    """[(material, V, T)] of what a shape collides with. "Collision Mesh" is the collision detail alone: parts_of reads the
    finest drawn one, a null mesh in the x_col.cdae of perf_collision.py, so on a finished level the roads were not there
    at all and the check drove on the ground under them: every bridge a "void", a step at every stone (2026-12-25, ti_m3_9)."""
    if kind != "Collision Mesh" or not name.endswith(".cdae"):
        return ls.parts_of(data, name)
    import cdae
    d = cdae.decode(data)
    mats = [m["name"] for m in d["materials"]]
    det = np.frombuffer(d["details"][2], "<i4").reshape(-1, 13)
    out = []
    for k in [int(r[2]) for r in det if str(d["names"][r[0]]).lower().startswith("col")]:
        for ob in np.frombuffer(d["objects"][2], "<i4").reshape(-1, 6):
            if k >= ob[1] or d["meshes"][ob[2] + k]["type"] != 0:
                continue
            a = cdae.mesh_arrays(d["meshes"][ob[2] + k])
            V, I = a["verts"].astype(np.float64), a["indices"].astype(np.int64)
            for st, cnt, f in a["primitives"]:
                m = int(f) & cdae.PRIM_MATERIAL_MASK
                named = not f & cdae.PRIM_NO_MATERIAL and m < len(mats)
                out.append((mats[m] if named else "?", V, I[st:st + cnt].reshape(-1, 3)[:, ::-1]))
    return out


def nearest(p, z, ref, n, lo, hi):
    """For every point the height nearest to ref[p] within lo..hi of it (nan: none)."""
    d = z - ref[p]
    k = np.flatnonzero((d >= lo) & (d <= hi))
    k = k[np.lexsort((np.abs(d[k]), p[k]))]
    first = np.r_[True, p[k][1:] != p[k][:-1]] if len(k) else np.zeros(0, bool)
    out = np.full(n, np.nan)
    out[p[k[first]]] = z[k[first]]
    return out


def crossed(A, B, T, cell=2.0):
    """Which segments A-B (n, 3) cross a face of T."""
    hit = np.zeros(len(A), bool)
    if not len(A) or not len(T):
        return hit
    lo, hi = np.minimum(A, B).min(0), np.maximum(A, B).max(0)
    T = T[(T.min(1) <= hi).all(1) & (T.max(1) >= lo).all(1)]
    if not len(T):
        return hit
    a = np.floor(T[:, :, :2].min(1) / cell - 0.5).astype(np.int64)         # half a cell more on every side: the ends of a segment
    w = np.floor(T[:, :, :2].max(1) / cell + 0.5).astype(np.int64) - a + 1
    cnt = w[:, 0] * w[:, 1]
    tri = np.repeat(np.arange(len(T)), cnt)
    k = np.arange(cnt.sum()) - np.repeat(np.cumsum(cnt) - cnt, cnt)
    key = (a[tri, 0] + k % w[tri, 0]) * 4_000_003 + a[tri, 1] + k // w[tri, 0]
    o = np.argsort(key, kind="stable")
    key, tri = key[o], tri[o]
    c = np.floor((A + B)[:, :2] / 2 / cell).astype(np.int64)
    ck = c[:, 0] * 4_000_003 + c[:, 1]
    s = np.searchsorted(key, ck, "left")
    n = np.searchsorted(key, ck, "right") - s
    p = np.repeat(np.arange(len(A)), n)
    q = T[tri[np.repeat(s, n) + np.arange(n.sum()) - np.repeat(np.cumsum(n) - n, n)]]
    D = (B - A)[p]
    e, f = q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]
    h = np.cross(D, f)
    det = (e * h).sum(1)
    ok = np.abs(det) > 1e-9
    inv = 1 / np.where(ok, det, 1)
    r = A[p] - q[:, 0]
    u = (r * h).sum(1) * inv
    g = np.cross(r, e)
    v = (D * g).sum(1) * inv
    m = (f * g).sum(1) * inv
    hit[p[ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (m >= 0) & (m <= 1)]] = True
    return hit


def look(S, T, up, ter_at):
    """Every kind of fault at the stations S of one square: {kind: (n,) value, 0 where all is well}. T: faces, up: the ones
    one can stand on or hang under (not upright); ter_at(x, y) -> (height, is a hole)."""
    n, out = len(S), {k: np.zeros(len(S)) for k in KINDS}
    hw, R = S[:, 3] / 2, S[:, 4:6]
    side = np.maximum(hw - EDGE, 0.0)
    lane = np.minimum(np.maximum(hw * 0.5, 0.0), 1.9)
    offs = [np.zeros(n), -lane, lane, -side, side]
    P = np.concatenate([np.c_[S[:, :2] + R * o[:, None], S[:, 2]] for o in offs])
    ter, hole = ter_at(P[:, 0], P[:, 1])
    p, z, g = levels_over(P, T[up], ter, hole)
    fl = nearest(p, z, P[:, 2], len(P), -DOWN, UP)
    fl = np.where(np.isfinite(fl), fl, nearest(p, z, P[:, 2], len(P), -DOWN, UP + 0.5))
    k = np.flatnonzero((z > fl[p]) & (z < fl[p] + 0.6))         # the ground under a road is nearer to the line than the road now and then
    np.maximum.at(fl, p[k], z[k])
    fl = fl.reshape(5, n)
    mid = fl[0]
    solid = nearest(p[~g], z[~g], np.tile(mid, 5), len(P), -0.6, 0.6).reshape(5, n)       # the road itself, not the ground
    terr = np.where(hole, np.nan, ter).reshape(5, n)
    same = np.r_[(np.diff(S[:, 6]) == 0) & (np.abs(np.diff(S[:, 7]) - STEP) < 0.01), False]
    inside = S[:, 8] > END
    out["void"] = np.where(np.isfinite(fl[:3]).all(0) | ~inside, 0.0, 1.0)
    d = np.nan_to_num(np.abs(np.roll(fl[:3], -1, 1) - fl[:3])).max(0)
    out["step"] = np.where(same & (d > JUMP), d, 0.0)
    with np.errstate(invalid="ignore"):
        over = np.nan_to_num(terr[:3] - solid[:3]).max(0)
        out["ground"] = np.where((over > OVER) & (over < 2.5), over, 0.0)
        near = np.where(np.isfinite(fl[3:]), np.nan_to_num(mid - fl[3:]) - 0.12 * side, 9.0).max(0)     # a cross slope is no fall
        out["narrow"] = np.where(np.isfinite(mid) & (near > DROP) & inside, near, 0.0)
        h = z - np.tile(mid, 5)[p]
        k = np.flatnonzero((h > OVER + 0.2) & (h < CLEAR) & (p < 3 * n) & ~g)
    low = np.full(n, 9.0)
    np.minimum.at(low, p[k] % n, h[k])
    out["low"] = np.where(low < CLEAR, low, 0.0)
    a = np.flatnonzero(same & np.isfinite(mid) & np.isfinite(np.roll(mid, -1)))
    wall = np.zeros(n, bool)
    up_t = T[~up]
    for o in offs[:3]:
        Q = np.c_[S[:, :2] + R * o[:, None], mid + KNEE]
        wall[a] |= crossed(Q[a], Q[a + 1], up_t)
    out["wall"] = wall.astype(float)
    return out


def beside_too(S, T, up, ter_at, r):
    """The faults r of look() at the stations S that a car cannot pass a little beside the line either."""
    bad = np.flatnonzero(np.any([v > 0 for v in r.values()], axis=0))
    if not len(bad):
        return r
    near = np.zeros(len(S), bool)                           # a line of swissTLM3D runs up to a metre beside the middle of its road
    for j in range(-SLANT - 1, SLANT + 2):
        near[np.clip(bad + j, 0, len(S) - 1)] = True
    m = np.flatnonzero(near)
    worst = np.max([r[q] > 0 for q in KINDS], axis=0).astype(float)
    for shift in SHIFTS:
        M = S[m].copy()
        M[:, :2] += M[:, 4:6] * np.minimum(shift, M[:, 3] / 4)[:, None] if shift > 0 else M[:, 4:6] * np.maximum(shift, -M[:, 3] / 4)[:, None]
        q = look(M, T, up, ter_at)
        w = q["wall"] > 0                                   # a slanting wall is crossed a station or two further on beside the line:
        for j in range(1, SLANT + 1):                       # it is still there
            w[j:] |= q["wall"][:-j] > 0
            w[:-j] |= q["wall"][j:] > 0
        well = ~w & (np.max([v > 0 for v in q.values()], axis=0) == 0)
        worst[m[well]] = 0
    return {kind: np.where(worst > 0, r[kind], 0) for kind in KINDS}


def events(S, objs, res):
    """The stations with a fault, joined: one event for those of a road and kind less than 2 m apart."""
    ev = []
    for kind in KINDS:
        v = res[kind]
        k = np.flatnonzero(v)
        if not len(k):
            continue
        cut = np.flatnonzero((np.diff(S[k, 6]) != 0) | (np.diff(S[k, 7]) > 2.0)) + 1
        for g in np.split(k, cut):
            w = v[g].min() if kind == "low" else v[g].max()
            o = objs[int(S[g[0], 6])]
            c = S[g[len(g) // 2]]
            ev.append({"kind": kind, "road": o.get("name", "?"), "at": [round(float(x), 1) for x in c[:3]],
                       "length": round(float(S[g[-1], 7] - S[g[0], 7]) + STEP, 1), "value": round(float(w), 2),
                       "width": round(float(c[3]), 1), "speed": o.get("speedLimit")})
    return sorted(ev, key=lambda e: (KINDS.index(e["kind"]), -e["length"]))


def pieces(objs, tol=1.5):
    """Km of the roads that hang together, the longest piece first (a node of one is within tol m of an end of the other)."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    from scipy.spatial import cKDTree
    N = [np.asarray(o["nodes"], np.float64)[:, :3] for o in objs]
    if not N:
        return []
    P, r = np.concatenate(N), np.repeat(np.arange(len(N)), [len(a) for a in N])
    E = np.concatenate([a[[0, -1]] for a in N])
    hit = cKDTree(P).query_ball_point(E, tol)
    a = np.repeat(np.repeat(np.arange(len(N)), 2), [len(h) for h in hit])
    b = r[np.concatenate([np.asarray(h, np.int64) for h in hit])]
    lab = connected_components(coo_matrix((np.ones(len(a)), (a, b)), (len(N), len(N))), False)[1]
    km = np.array([np.linalg.norm(np.diff(a[:, :2], axis=0), axis=1).sum() for a in N]) / 1000
    return sorted((round(float(k), 2) for k in np.bincount(lab, km)), reverse=True)


def check(zi, lv):
    objs = [o for n in zi.NameToInfo if n.startswith((f"{lv}/main/MissionGroup/AIRoads/", f"{lv}/main/MissionGroup/tunnels/")) and n.endswith("items.level.json")
            for o in ls.read_rows(zi, n) if o.get("class") == "DecalRoad" and len(o.get("nodes", [])) > 1]
    S = stations(objs)
    ter = ls.Terrain(zi, lv)
    L = np.array([ter.x0, ter.y0]) + 2
    S = S[((S[:, :2] > L) & (S[:, :2] < L + (ter.n - 5) * ter.sq)).all(1)]
    names = zi.NameToInfo
    rows = [o for n in names if n.startswith(f"{lv}/main/") and n.endswith("items.level.json") for o in ls.read_rows(zi, n)
            if o.get("class") == "TSStatic" and o.get("collisionType", "Visible Mesh Final") != "None"
            and o.get("shapeName", "").lstrip("/") in names]
    keys = np.unique(np.floor(S[:, :2] / 16).astype(np.int64), axis=0)
    near = {(a + i, b + j) for a, b in keys for i in (-1, 0, 1) for j in (-1, 0, 1)}
    near = np.array([a * 4_000_003 + b for a, b in sorted(near)])
    near.sort()

    def read(o):
        s = ls.Shape(o["shapeName"].lstrip("/"), o.get("position"), o.get("rotationMatrix"), o.get("scale"), "", None, None)
        t = [s.world(V)[T] for _, V, T in solid(zi.read(s.file), s.file, o.get("collisionType")) if len(T)]
        if not t:
            return np.zeros((0, 3, 3), np.float32)
        t = np.concatenate(t)
        big = (t[:, :, :2].max(1) - t[:, :, :2].min(1)).max(1) > 16
        c = np.floor(t[:, :, :2].mean(1) / 16).astype(np.int64)
        return t[big | np.isin(c[:, 0] * 4_000_003 + c[:, 1], near)]
    T = [t for t in tilepool.pmap(read, rows, tilepool.level_workers(zi), chunksize=4, label="drive_check") if len(t)]
    T = np.concatenate(T) if T else np.zeros((0, 3, 3))
    nrm = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    ln = np.linalg.norm(nrm, axis=1)
    T, nrm, ln = T[ln > 1e-9], nrm[ln > 1e-9], ln[ln > 1e-9]
    up = np.abs(nrm[:, 2]) / ln > 0.35
    index = ls.FaceIndex(T, BLOCK / 4)

    def ter_at(x, y):
        c = np.clip(((x - ter.x0) / ter.sq).astype(np.int64), 0, ter.n - 1)
        r = np.clip(((y - ter.y0) / ter.sq).astype(np.int64), 0, ter.n - 1)
        return ter.at(x, y), ter.lay[r, c] == 255
    res = {k: np.zeros(len(S)) for k in KINDS}
    b = np.floor(S[:, :2] / BLOCK).astype(np.int64)
    _, b = np.unique(b[:, 0] * 100_003 + b[:, 1], return_inverse=True)
    order = np.argsort(b, kind="stable")
    for k in np.split(order, np.flatnonzero(np.diff(b[order])) + 1) if len(S) else ():       # a zone without a road (ti_m3_1)
        f = index.near(S[k, :2].min(0) - 12, S[k, :2].max(0) + 12)
        r = look(S[k], T[f], up[f], ter_at)
        r = beside_too(S[k], T[f], up[f], ter_at, r)
        for kind, v in r.items():
            res[kind][k] = v
    ev = events(S, objs, res)
    km = {k: round(float((res[k] > 0).sum() * STEP / 1000), 3) for k in KINDS}
    return {"km": round(len(S) * STEP / 1000, 1), "roads": len(objs), "faces": len(T), "bad_km": km,
            "count": {k: sum(e["kind"] == k for e in ev) for k in KINDS}, "pieces_km": pieces(objs)[:12], "events": ev}


def drive_check_step(root, report=None, out=None):
    """Finish step: the check of the level in `root`, written into it."""
    import bng
    from config import LEVEL_NAME
    t0, lv = time.time(), f"levels/{LEVEL_NAME}"
    rep = check(bng.LevelFiles(root), lv)
    with open(out or os.path.join(root, lv, "drive_check.json"), "w") as f:
        json.dump(rep, f, separators=(",", ":"))
    show(rep)
    return {k: v for k, v in rep.items() if k != "events"} | {"seconds": round(time.time() - t0)}


def show(rep, each=6):
    print("drive_check:", json.dumps({k: v for k, v in rep.items() if k != "events"}), flush=True)
    for kind in KINDS:
        for e in [e for e in rep["events"] if e["kind"] == kind][:each]:
            print("  ", json.dumps(e), flush=True)


if __name__ == "__main__":
    import zipfile
    import bng
    a = sys.argv[1:]
    zi = bng.LevelFiles(a[0]) if os.path.isdir(a[0]) else zipfile.ZipFile(a[0])
    lv = next(n for n in zi.NameToInfo if n.endswith("/theTerrain.ter")).rsplit("/", 1)[0]
    rep = check(zi, lv)
    if "--out" in sys.argv:
        with open(sys.argv[sys.argv.index("--out") + 1], "w") as f:
            json.dump(rep, f)
    show(rep, 12)
