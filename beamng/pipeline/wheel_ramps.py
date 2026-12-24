"""No edge that cuts a tyre (issue #15; michi 2026-12-24: "risolvi per una volta per tutte anche le gomme bucate").

In BeamNG a tyre goes flat when one of its beams breaks (vehicle/beamstate.lua, beamBroken -> deflateTire): a node of
the tread meets a vertical face at speed. The map is full of low vertical faces beside and on the asphalt, each from
another step: the skirt under the edge of a road or yard, the step between two pieces, pavements, traffic islands, low
wall caps, the bridges. road_seams, road_lips and perf_joints each took one kind away and left the others.

This step looks at the finished level only, at what the PHYSICS collides with, whoever made it: every border of a face
one can stand on where the ground just beyond is LIP_MIN..LIP_MAX lower gets a RAMP: an invisible collision-only strip
from that border down to the ground (or to the wall, or the next surface) at a slope of TAN. A wheel then rolls or
slides over the kerb instead of hitting its side. Nothing that is drawn changes, no other shape is touched.
- Where the bank falls away steeper than TAN the ramp goes to the point of the bank where its slope is the gentlest
  (at most STEEP), so it lies on the bank like a taut sheet.
- A thing standing on the asphalt (kerb, island, wall) higher than KERB_MAX is left: it is a wall and looks like one.
  Between two pieces of carriageway the limit is LIP_MAX.
- Convex corners get a fan, the free end of a row of ramps a quarter cone: no open side a node could get under.
- Only near paved ground (NEAR m).

Shapes: art/shapes/roads/ramps/ramps_<i>_<j>_col.cdae (TILE m tiles, "Collision Mesh"), scene group roads/ramps. Runs after
everything that moves ground, roads, walls or collision shapes (one_ground, perf_collision, perf_joints). Idempotent:
the ramps of an earlier run are taken out first. scan() alone (python wheel_ramps.py <level root>) measures a level."""
import collections, json, os, shutil, sys, time, uuid
from concurrent.futures import ProcessPoolExecutor
import multiprocessing as mp
import numpy as np
import cdae
import level_shapes
import lite
import perf_collision as pc
from config import LEVEL_NAME, TER_X0, TER_Y0

LIP_MIN = 0.02         # m: a smaller step is no edge for a tyre
LIP_MAX = 0.45         # m: a higher one is a wall, a road on a wall, a step between two levels
KERB_MAX = 0.20        # m: the same for what stands on paved ground and is no carriageway itself
TAN = 0.45             # slope of a ramp (24 degrees, as road_lips)
STEEP = 1.2            # the steepest one, on a bank that falls away
DROP_MAX = 0.9         # m from the border to the foot
BURY = 0.03            # m: the foot goes this far under the ground
OFF = 0.03             # m beyond the border where the step is measured
RUNS = np.r_[0.06, np.arange(0.1, 1.2001, 0.05)]   # m: the places looked at for the foot
UP_NZ = 0.5            # a face one can stand on (flatter than 60 degrees)
COVER = 1.5            # m over the border: a face up to this high beyond it is a wall the ramp ends at
PIECE = 1.25           # m, longest piece of a ramp along the border
NEAR = 1.0             # m from paved ground
STRAIGHT = 0.9         # cosine: two pieces that go on as one
THIN = 0.008           # m: the strips are thinned within this
RIM = 0.002            # m: their upper line within this: more is a crack along the kerb
TILE = 512.0           # m
GROUP = "roads/ramps"
DIR = "art/shapes/roads/ramps"
FILE = "ramps_"

UP = FACES = None      # shared with the workers by fork


# --- reading ---------------------------------------------------------------------------------------------------------
def rows(lv):
    """[(scene group, row)] of every TSStatic that collides, the ramps left out."""
    out = []
    top = os.path.join(lv, "main", "MissionGroup")
    for d, _, files in os.walk(top):
        if "items.level.json" not in files:
            continue
        g = os.path.relpath(d, top).replace(os.sep, "/")
        with open(os.path.join(d, "items.level.json"), encoding="utf-8") as f:
            for ln in f:
                if ln.strip():
                    o = json.loads(ln)
                    if o.get("class") == "TSStatic" and o.get("collisionType", "Collision Mesh") != "None":
                        out.append((g, o))
    return [r for r in out if r[0] != GROUP]


def mesh(root, o):
    """(world vertices, triangles clockwise from above as the engine stores them, material per triangle, names)."""
    f = os.path.join(root, o["shapeName"].lstrip("/"))
    if not os.path.exists(f):
        return None                          # one of the game's own shapes
    if f.endswith(".cdae"):
        P, T, TM, mats = pc.tile_mesh(f)
    else:
        with open(f, "rb") as h:
            parts = level_shapes.parts_of(h.read(), f)
        if not parts:
            return None
        P, T, TM, mats, n = [], [], [], [], 0
        for k, (m, V, t) in enumerate(parts):
            P.append(V), T.append(t[:, ::-1] + n), TM.append(np.full(len(t), k)), mats.append(m)
            n += len(V)
        P, T, TM = np.concatenate(P), np.concatenate(T), np.concatenate(TM)
    if not len(T):
        return None
    s = level_shapes.Shape(f, o.get("position"), o.get("rotationMatrix"), o.get("scale"), "", "", False)
    P, T, ok = pc.weld(s.world(P), T, 1e-3)
    return P, T, TM[ok], mats


def borders(P, T, TM):
    """The border lines of the faces one can stand on: (a, b, outward normal (2), material index)."""
    up = lite.face_normals(P, T)[:, 2] < -UP_NZ
    T, TM = T[up], TM[up]
    if not len(T):
        return None
    e = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
    c = np.concatenate([T[:, 2], T[:, 0], T[:, 1]])
    k = np.minimum(e[:, 0], e[:, 1]) * len(P) + np.maximum(e[:, 0], e[:, 1])
    _, first, cnt = np.unique(k, return_index=True, return_counts=True)
    i = first[cnt == 1]
    a, b, c, m = P[e[i, 0]], P[e[i, 1]], P[c[i]], np.tile(TM, 3)[i]
    d = b[:, :2] - a[:, :2]
    L = np.hypot(*d.T)
    ok = L > 0.02
    a, b, c, m, d, L = a[ok], b[ok], c[ok], m[ok], d[ok], L[ok]
    n = np.stack([d[:, 1], -d[:, 0]], 1) / L[:, None]
    n[((c - a)[:, :2] * n).sum(1) > 0] *= -1
    return a, b, n, m


def ground(x, y, z):
    """The highest surface at (x, y) not more than COVER over z (terrain higher than that counts as well)."""
    return np.maximum(lite.terrain_at(x, y), UP.below(x, y, z + COVER))


def profile(p, n, limit):
    """For border points p (k, 3) with outward normals n: (step (m; <= 0 flush or covered), foot distance, foot height);
    the distance is nan where there is no edge to take away or no foot for a ramp. limit: highest step."""
    q = p[:, :2] + n * OFF
    step = p[:, 2] - ground(q[:, 0], q[:, 1], p[:, 2])
    run, foot = np.full(len(p), np.nan), np.full(len(p), np.nan)
    i = np.flatnonzero((step >= LIP_MIN) & (step <= limit))
    open_ = np.ones(len(i), bool)
    best = np.full(len(i), np.inf)
    for r in RUNS:
        w = np.flatnonzero(open_)
        if not len(w):
            break
        k = i[w]
        q = p[k, :2] + n[k] * r
        g = ground(q[:, 0], q[:, 1], p[k, 2])
        line = p[k, 2] - TAN * r
        hit = g >= line
        run[k[hit]], foot[k[hit]] = r, line[hit]
        open_[w[hit]] = False
        w, k, g = w[~hit], k[~hit], g[~hit]
        s = (p[k, 2] - g) / r                                       # not reached yet: the gentlest so far
        better = (s < best[w] - 1e-6) & (s <= STEEP) & (p[k, 2] - g <= DROP_MAX)
        best[w[better]] = s[better]
        run[k[better]], foot[k[better]] = r, g[better]
    return step, run, foot


def job(args):
    """One shape: its pieces of ramp (m, 4, 3) [a, b, foot b, foot a], material names per piece, and the lengths (m) of
    its steps by height."""
    root, g, o = args
    d = mesh(root, o)
    if d is None:
        return g, None, [], np.zeros((2, len(BINS) - 1))
    P, T, TM, mats = d
    k, Q, m, hist = pieces(P, T, TM, g)
    return g, Q, [mats[i] for i in m], hist


def pieces(P, T, TM, g):
    """The pieces of ramp of one mesh (world, stored clockwise) of scene group g: see job()."""
    B = borders(P, T, TM)
    if B is None:
        return None, np.zeros((0, 4, 3)), np.zeros(0, np.int64), np.zeros((2, len(BINS) - 1))
    a, b, n, m = B
    near = pc.dist_paved((a + b) / 2) <= NEAR
    a, b, n, m = a[near], b[near], n[near], m[near]
    L = np.linalg.norm(b - a, axis=1)
    cnt = np.maximum(np.ceil(L / PIECE).astype(np.int64), 1)
    j = np.repeat(np.arange(len(a)), cnt)
    u = (np.arange(len(j)) - np.repeat(np.cumsum(cnt) - cnt, cnt)).astype(np.float64)
    d = b - a
    a, b = a[j] + d[j] * (u / cnt[j])[:, None], a[j] + d[j] * ((u + 1) / cnt[j])[:, None]
    n, m, L = n[j], m[j], L[j] / cnt[j]
    limit = np.full(len(a), LIP_MAX)
    if not g.startswith(("roads/surfaces", GROUP)):                        # on asphalt: a kerb; beside it: any border
        c = (a + b) / 2
        q = c[:, :2] + n * OFF
        low = UP.below(q[:, 0], q[:, 1], c[:, 2] + COVER) > lite.terrain_at(q[:, 0], q[:, 1])
        limit[low] = KERB_MAX
    f = np.minimum(0.03, 0.01 / np.maximum(L, 0.01))[:, None]       # just inside the ends: a corner belongs to two borders
    st, run, foot = zip(*(profile(a + (b - a) * w, n, limit) for w in (f, 0.5, 1 - f)))
    st, run, foot = np.stack(st, 1), np.stack(run, 1), np.stack(foot, 1)
    hist = np.stack([np.histogram(st[:, 1], BINS, weights=L)[0],
                     np.histogram(st[:, 1], BINS, weights=L * np.isfinite(run[:, 1]))[0]])
    k = np.flatnonzero(np.isfinite(run).any(1))
    a, b, n, m, st, run, foot = a[k], b[k], n[k], m[k], st[k], run[k], foot[k]
    ends = []
    for e, p in ((0, a), (2, b)):
        # an end without a step of its own: the ramp closes to nothing there, or goes on as in the middle when the end
        # is too high or has no foot
        flush = st[:, e] < LIP_MIN
        r, z = run[:, e].copy(), foot[:, e].copy()
        o_ = 2 - e
        mid = np.where(np.isfinite(run[:, 1]), run[:, 1], run[:, o_])
        lost = ~np.isfinite(r)
        r[lost] = np.where(flush[lost], OFF, mid[lost])
        q = p[:, :2] + n * r[:, None]
        z[lost] = np.minimum(p[lost, 2] - 0.005, ground(q[lost, 0], q[lost, 1], p[lost, 2] - COVER))
        z[lost] = np.maximum(z[lost], p[lost, 2] - DROP_MAX)
        z = np.minimum(z - BURY, p[:, 2] - BURY)
        ends.append(np.c_[p[:, :2] + n * (r + BURY)[:, None], z])
    Q = np.stack([a, b, ends[1], ends[0]], 1) if len(k) else np.zeros((0, 4, 3))
    return k, Q, m, hist


# --- corners ---------------------------------------------------------------------------------------------------------
def joints(Q):
    """Q with one foot where two pieces of ramp go on straight: the ramps of a border are one strip there."""
    Q = Q.copy()
    p = np.concatenate([Q[:, 0], Q[:, 1]])
    foot = np.concatenate([Q[:, 3], Q[:, 2]])
    along = np.concatenate([Q[:, 1] - Q[:, 0], Q[:, 0] - Q[:, 1]])[:, :2]
    along /= np.maximum(np.hypot(*along.T), 1e-9)[:, None]
    _, v, cnt = np.unique(np.round(p / 0.005).astype(np.int64), axis=0, return_inverse=True, return_counts=True)
    o = np.argsort(v.ravel(), kind="stable")
    s = (np.cumsum(cnt) - cnt)[cnt == 2]
    A, B = o[s], o[s + 1]
    off = foot - p
    r = np.hypot(*off[:, :2].T)
    k = ((along[A] * along[B]).sum(1) < -STRAIGHT) \
        & ((off[A, :2] * off[B, :2]).sum(1) > STRAIGHT * r[A] * r[B])
    A, B = A[k], B[k]
    f = (foot[A] + foot[B]) / 2
    f[:, 2] = np.minimum(foot[A, 2], foot[B, 2])
    f[:, 2] = np.maximum(np.minimum(f[:, 2], ground(f[:, 0], f[:, 1], p[A, 2]) - BURY), p[A, 2] - DROP_MAX)
    foot[A] = foot[B] = f
    Q[:, 3], Q[:, 2] = foot[:len(Q)], foot[len(Q):]
    return Q


def corners(Q, mat):
    """The triangles that close the corners: a fan where two pieces of ramp meet at a convex corner, a quarter cone at
    the free end of a row. Q (m, 4, 3); -> (triangles (k, 3, 3), material index per triangle)."""
    p = np.concatenate([Q[:, 0], Q[:, 1]])                          # the ends of the pieces on the border
    foot = np.concatenate([Q[:, 3], Q[:, 2]])
    along = np.concatenate([Q[:, 1] - Q[:, 0], Q[:, 0] - Q[:, 1]])[:, :2]
    along /= np.maximum(np.hypot(*along.T), 1e-9)[:, None]
    M = np.r_[mat, mat]
    key = np.round(p / 0.005).astype(np.int64)
    _, v, cnt = np.unique(key, axis=0, return_inverse=True, return_counts=True)
    v = v.ravel()
    o = np.argsort(v, kind="stable")
    start = np.cumsum(cnt) - cnt
    tri, tm = [], []
    out = foot - p
    closed = np.zeros(len(p), bool)
    for i in range(3):
        for j in range(i + 1, 3):
            s = np.flatnonzero(cnt > j)
            A, B = o[start[s] + i], o[start[s] + j]
            # B's border runs back from A's ramp: a gap between the two
            gap = (out[A, :2] * along[B]).sum(1) < -1e-3
            go = (along[A] * along[B]).sum(1) < 0.98                # not the two sides of one border
            closed[A[go]] = closed[B[go]] = True
            A, B = A[gap & go], B[gap & go]
            tri.append(np.stack([p[A], foot[A], foot[B]], 1)), tm.append(M[A])       # empty where they share a foot
    f = np.flatnonzero(~closed)                                     # free ends
    if len(f):
        r = np.hypot(*out[f, :2].T)
        x = p[f].copy()
        x[:, :2] -= along[f] * r[:, None]
        g = ground(x[:, 0], x[:, 1], p[f, 2])
        # nothing to close where the ground beyond the end is as high as the border
        k = (g < p[f, 2] - LIP_MIN) & (g > p[f, 2] - DROP_MAX)
        x[:, 2] = np.maximum(np.minimum(g, p[f, 2]), foot[f, 2]) - BURY
        f, x = f[k], x[k]
        s = 0.7071 * (foot[f, :2] - p[f, :2]) + 0.7071 * (x[:, :2] - p[f, :2])
        y = np.c_[p[f, :2] + s, np.minimum(foot[f, 2], x[:, 2])]
        tri += [np.stack([p[f], foot[f], y], 1), np.stack([p[f], y, x], 1)]
        tm += [M[f], M[f]]
    if not tri:
        return np.zeros((0, 3, 3)), np.zeros(0, np.int64)
    return np.concatenate(tri), np.concatenate(tm)


def triangles(Q, mat):
    """All the triangles of the ramps, normal up, without the empty ones."""
    if not len(Q):
        return np.zeros((0, 3, 3)), np.zeros(0, np.int64)
    Q = joints(Q)
    c, cm = corners(Q, mat)
    T = np.concatenate([Q[:, [0, 1, 2]], Q[:, [0, 2, 3]], c])
    M = np.concatenate([mat, mat, cm])
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    T[n[:, 2] < 0] = T[n[:, 2] < 0][:, ::-1]
    ok = np.abs(n[:, 2]) > 1e-5
    return T[ok], M[ok]


# --- the step --------------------------------------------------------------------------------------------------------
BINS = np.array([0.02, 0.05, 0.1, 0.2, 0.45, 1e9])


def prepare(root, objs):
    """The shared tables: terrain, the faces one can stand on, the distance to paved ground."""
    global UP, FACES
    from scipy import ndimage as ndi
    lv = os.path.join(root, "levels", LEVEL_NAME)
    lite.H, _ = lite.read_terrain(lv)
    tri, size = [], int(np.ceil(lite.H.shape[0] * pc.TER_SQUARE / pc.GRID)) + 1
    R = np.zeros((size, size), bool)
    for g, o in objs:
        d = mesh(root, o)
        if d is None:
            continue
        P, T, _, _ = d
        W = P[T[lite.face_normals(P, T)[:, 2] < -UP_NZ]]
        if not len(W):
            continue
        tri.append(W.astype(np.float32))
        if g.startswith("roads/surfaces"):
            q, _ = pc._samples(W)
            R[np.clip(((q[:, 1] - TER_Y0) / pc.GRID).astype(np.int64), 0, size - 1),
              np.clip(((q[:, 0] - TER_X0) / pc.GRID).astype(np.int64), 0, size - 1)] = True
    FACES = np.concatenate(tri)
    UP = pc.UpFaces(FACES)
    pc.DIST = (ndi.distance_transform_edt(~R) * pc.GRID).astype(np.float32)


def scan(root, objs, workers=1):
    """(pieces of ramp, material names, {group: (2, bins) km of steps: all, those a ramp takes away})."""
    jobs = [(root, g, o) for g, o in objs]
    ex = ProcessPoolExecutor(workers, mp_context=mp.get_context("fork")) if workers > 1 else None
    Q, names, hist = [], [], collections.defaultdict(lambda: np.zeros((2, len(BINS) - 1)))
    for g, q, m, h in (ex.map(job, jobs, chunksize=4) if ex else map(job, jobs)):
        hist["/".join(g.split("/")[:2])] += h / 1000
        if q is not None and len(q):
            Q.append(q)
            names += m
    if ex:
        ex.shutdown()
    return (np.concatenate(Q) if Q else np.zeros((0, 4, 3))), names, dict(hist)


def second(args):
    """The ramps of the open sides the first ramps left (a hollow in the middle of a piece, a cut end), and the ramps
    of the tile thinned: (triangles, material index)."""
    tile, T, M = args
    P, F, ok = pc.weld(T.reshape(-1, 3), np.arange(len(T) * 3).reshape(-1, 3), 1e-3)
    M = M[ok]
    _, Q, m, _ = pieces(P, F[:, ::-1], M, GROUP)
    T2, M2 = triangles(Q, m)
    F, M = pc.decimate(P, F, M, np.full(len(P), THIN), np.full(len(P), RIM), 0.95)
    return tile, np.concatenate([P[F], T2]), np.concatenate([M, M2]), len(Q)


def table(hist):
    out = {g: {"km": [round(float(x), 2) for x in h[0]], "ramped_km": [round(float(x), 2) for x in h[1]]}
           for g, h in sorted(hist.items(), key=lambda x: -x[1][0].sum()) if h[0].sum() > 0.005}
    t = sum(hist.values(), np.zeros((2, len(BINS) - 1)))
    out["total"] = {"km": [round(float(x), 2) for x in t[0]], "ramped_km": [round(float(x), 2) for x in t[1]]}
    return out


def wheel_ramps_step(root, report=None, workers=None):
    t0 = time.time()
    workers = workers or int(os.environ.get("OPT_WORKERS", "3"))
    lv = os.path.join(root, "levels", LEVEL_NAME)
    shutil.rmtree(os.path.join(lv, DIR), ignore_errors=True)        # the ramps of an earlier run
    shutil.rmtree(os.path.join(lv, "main", "MissionGroup", GROUP), ignore_errors=True)
    objs = rows(lv)
    prepare(root, objs)
    print(f"wheel ramps: {len(objs)} shapes, {len(UP.tri)} faces ({time.time() - t0:.0f} s)", flush=True)
    Q, names, hist = scan(root, objs, workers)
    stats = {"steps_2_5_10_20_45_cm": table(hist), "pieces": len(Q)}
    if len(Q):
        mats = sorted(set(names))
        T, M = triangles(Q, np.array([mats.index(n) for n in names], np.int64))
        stats["triangles_first"] = len(T)
        tiles, stats["pieces_second"] = finish(T, M, workers)
        stats["triangles"] = sum(len(t) for _, t, _ in tiles)
        stats["shapes"] = write(lv, tiles, mats)
    stats["seconds"] = round(time.time() - t0)
    short = {k: v for k, v in stats.items() if k != "steps_2_5_10_20_45_cm"}
    print("wheel ramps:", json.dumps(short), json.dumps(stats["steps_2_5_10_20_45_cm"]["total"]), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        with open(report, "w") as f:
            json.dump(stats, f, indent=1)
    return stats


def finish(T, M, workers):
    """The ramps by tile, each with its second ramps and thinned: ([(tile, triangles, material index)], second pieces)."""
    global UP
    UP = pc.UpFaces(np.concatenate([FACES, T[:, ::-1].astype(np.float32)]))
    tiles, inv = np.unique(np.floor(T[:, :, :2].mean(1) / TILE).astype(np.int64), axis=0, return_inverse=True)
    o = np.argsort(inv.ravel(), kind="stable")
    cut = np.flatnonzero(np.diff(inv.ravel()[o])) + 1
    jobs = [(tuple(t), T[i], M[i]) for t, i in zip(tiles, np.split(o, cut))]
    if workers > 1:
        with ProcessPoolExecutor(workers, mp_context=mp.get_context("fork")) as ex:
            out = list(ex.map(second, jobs))
    else:
        out = [second(j) for j in jobs]
    return [r[:3] for r in out], sum(r[3] for r in out)


def write(lv, tiles, mats):
    """One collision shape per tile and their rows in the scene."""
    out = []
    for d in (DIR, "main/MissionGroup/" + GROUP):
        os.makedirs(os.path.join(lv, *d.split("/")), exist_ok=True)
    for (i, j), T, M in tiles:
        pos = np.array([(i + 0.5) * TILE, (j + 0.5) * TILE, 0.0])
        P = np.round((T - pos).reshape(-1, 3) * 1024) / 1024         # whole 1/1024 m: exact in a float, small in the zip
        P, F = np.unique(P, axis=0, return_inverse=True)
        F = F.reshape(-1, 3)
        ok = (F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])
        F, M = F[ok], M[ok]
        name = f"{FILE}{i:+03d}_{j:+03d}_col.cdae"
        lite.write(os.path.join(lv, DIR, name),
                   cdae.encode(P, F, material=mats, tri_materials=M, collision_only=True))
        sn = f"/levels/{LEVEL_NAME}/{DIR}/{name}"
        out.append({"class": "TSStatic", "persistentId": str(uuid.uuid5(uuid.NAMESPACE_URL, sn)),
                    "position": pos.tolist(), "shapeName": sn, "useInstanceRenderData": True,
                    "collisionType": "Collision Mesh", "decalType": "None", "__parent": "ramps"})
    lite.write(os.path.join(lv, "main", "MissionGroup", GROUP, "items.level.json"),
               "".join(json.dumps(o, separators=(",", ":")) + "\n" for o in out).encode())
    parent = os.path.join(lv, "main", "MissionGroup", *GROUP.split("/")[:-1], "items.level.json")
    with open(parent, encoding="utf-8") as f:
        have = f.read()
    if '"name":"ramps"' not in have:
        row = {"class": "SimGroup", "name": "ramps", "__parent": GROUP.split("/")[0],
               "persistentId": str(uuid.uuid5(uuid.NAMESPACE_URL, GROUP))}
        lite.write(parent, (have.rstrip("\n") + "\n" + json.dumps(row, separators=(",", ":")) + "\n").encode())
    return len(out)


if __name__ == "__main__":
    _objs = rows(os.path.join(sys.argv[1], "levels", LEVEL_NAME))
    prepare(sys.argv[1], _objs)
    _Q, _n, _h = scan(sys.argv[1], _objs, int(os.environ.get("OPT_WORKERS", "3")))
    print(json.dumps(table(_h), indent=1))
