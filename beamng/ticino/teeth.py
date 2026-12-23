"""No terrain teeth in front of the walls of a zone (region_slice.py, before its terrain blocks are written).

The zones were built before the Malcantone's finish step wall_teeth (v3.2, beamng/pipeline/wall_teeth.py on main):
walls.carve_terrain lowers the terrain vertices on the low side of a wall to its foot and leaves those on the high side
at the ground behind it, so every terrain triangle with corners on both sides rises from the foot to the ground behind
within one 1.5 m square. Along a wall that runs across the grid the part of those triangles in front of the face stands
up as a row of pyramids one square apart: the "teeth" through the flower bed in front of the retaining wall at
Mendrisio (PC, 2026-12-21, ti_1_m2).

This is wall_teeth's solve on the zone's terrain in memory (the slice's blocks and far ground take the new heights;
the zone zip is not touched): the foot of every exposed wall face is sampled every SAMPLE m just in front of it, and
the corners of the terrain triangle there (on the game's split of the square) are lowered until the terrain at that
point is no higher than the foot (or the ground FAR m out, the higher) + TOL. Held as wall_teeth holds them: a vertex of
a square with a road, building, railway or bridge face in it goes no lower than the lowest point of those meshes in
the square (else one would see under their edge) unless their up faces cover the square whole; a vertex with a skin
vertex within one square does not move; none more than MAX_DROP. The forest items that stood on lowered ground go
down with it (forest_dz).

    fix(s, workers) -> (new uint16 heights or None, stats)      s: region.Src
"""
import json
import math
import os
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np

import cdae_cut
import collision

SAMPLE = 0.25
OUT = (0.05, 0.4)
FAR = 1.6
EXPOSED_OUT = 2.5
EXPOSED_SHARE = 0.4
TOL = 0.08
STEEP_NZ = 0.35
MIN_FACE_H = 0.3
MAX_DROP = 6.0
KEEP_GROUPS = ("roads/surfaces", "roads/sidewalks", "roads/roundabouts", "roads/islands", "buildings", "railway",
               "bridges")
SKIN_GROUP = "level_objects/terrain_skin"
SUB = 6
UP_NZ = 0.5
FOREST_ON = 0.6
BAND = 5.0              # m from a wall foot where the saw is looked for
SAW = 0.3               # m over the 3 x 3 grey opening: a tooth of the saw
NEAR_SHAPE_M = 450.0   # a merged shape whose position (a chunk corner or middle) is farther from every candidate
                       # vertex is not read (the zones' chunks are 384 m at most)


def log(*a):
    print(time.strftime("%H:%M:%S"), "teeth:", *a, flush=True)


class Terrain:
    """The zone's heights (uint16 q, n x n) as metres on the game's split of the squares."""

    def __init__(self, q, z0, maxh, x0, y0, sq):
        self.q, self.z0, self.maxh, self.x0, self.y0, self.sq = q, z0, maxh, x0, y0, sq
        self.n = q.shape[0]

    def h(self, R, C):
        return self.z0 + self.q[R, C].astype(np.float64) / 65535.0 * self.maxh

    def corners(self, x, y):
        """Corners (k, 3) rows, cols and weights of the terrain triangle under every point (wall_teeth.corners)."""
        n = self.n
        c = (x - self.x0) / self.sq
        r = (y - self.y0) / self.sq
        c0 = np.clip(np.floor(c).astype(np.int64), 0, n - 2)
        r0 = np.clip(np.floor(r).astype(np.int64), 0, n - 2)
        fx, fy = np.clip(c - c0, 0, 1), np.clip(r - r0, 0, 1)
        even = ((r0 ^ c0) & 1) == 0
        k = len(x)
        R = np.zeros((k, 3), np.int64)
        C = np.zeros((k, 3), np.int64)
        W = np.zeros((k, 3))
        m = even & (fx >= fy)
        R[m] = np.c_[r0[m], r0[m], r0[m] + 1]
        C[m] = np.c_[c0[m], c0[m] + 1, c0[m] + 1]
        W[m] = np.c_[1 - fx[m], fx[m] - fy[m], fy[m]]
        m = even & (fx < fy)
        R[m] = np.c_[r0[m], r0[m] + 1, r0[m] + 1]
        C[m] = np.c_[c0[m], c0[m], c0[m] + 1]
        W[m] = np.c_[1 - fy[m], fy[m] - fx[m], fx[m]]
        m = ~even & (fx + fy <= 1)
        R[m] = np.c_[r0[m], r0[m], r0[m] + 1]
        C[m] = np.c_[c0[m], c0[m] + 1, c0[m]]
        W[m] = np.c_[1 - fx[m] - fy[m], fx[m], fy[m]]
        m = ~even & (fx + fy > 1)
        R[m] = np.c_[r0[m] + 1, r0[m] + 1, r0[m]]
        C[m] = np.c_[c0[m] + 1, c0[m], c0[m] + 1]
        W[m] = np.c_[fx[m] + fy[m] - 1, 1 - fx[m], 1 - fy[m]]
        return R, C, W

    def height(self, x, y, override=None):
        R, C, W = self.corners(x, y)
        z = self.h(R, C)
        if override is not None:
            ids, vals = override
            k = np.searchsorted(ids, R * self.n + C)
            k = np.clip(k, 0, max(len(ids) - 1, 0))
            hit = (ids[k] == R * self.n + C) if len(ids) else np.zeros(R.shape, bool)
            z = np.where(hit, vals[k] if len(ids) else 0, z)
        return (z * W).sum(1)


# ------------------------------------------------------------------ the meshes
def _shape_objects(s, groups):
    """[(group, shape file, position)] of the TSStatics of the groups."""
    out = []
    for path, objs in s.scene.items():
        rel = path.split("/", 1)[1] if "/" in path else ""
        g = next((g for g in groups if rel == g or rel.startswith(g + "/")), None)
        if g is None:
            continue
        for o in objs:
            if o.get("class") != "TSStatic":
                continue
            f = s.path(str(o.get("shapeName", "")))
            if f and os.path.isfile(f) and not cdae_cut.is_col_name(f):      # (the light collision shape beside it)
                out.append((g, f, [float(v) for v in o.get("position", [0, 0, 0])]))
    return out


def _read(job):
    f, pos = job
    P, T, M = collision.read_top(f)
    if P is None:
        return None
    return P + np.asarray(pos), T, M


def wall_feet(s, workers=4):
    """Samples of the foot of the steep wall faces: P (k, 3), O (k, 2) outward unit vectors."""
    jobs = [(f, pos) for g, f, pos in _shape_objects(s, ("walls",)) if "backfill" not in os.path.basename(f)]
    Ps, Os = [], []
    with ProcessPoolExecutor(workers) as ex:
        for res in ex.map(_read, jobs, chunksize=4):
            if res is None:
                continue
            W, T, M = res
            keep = np.array([not str(m).endswith("_top") for m in M], bool)
            t = W[T[keep]]
            if not len(t):
                continue
            nrm = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
            L = np.linalg.norm(nrm, axis=1)
            ok = L > 1e-9
            t, nrm = t[ok], nrm[ok] / L[ok, None]
            zb, zt = t[:, :, 2].min(1), t[:, :, 2].max(1)
            h = np.linalg.norm(nrm[:, :2], axis=1)
            st = (np.abs(nrm[:, 2]) < STEEP_NZ) & (zt - zb > MIN_FACE_H) & (h > 1e-6)
            t, nrm, h = t[st], nrm[st], h[st]
            if not len(t):
                continue
            out = nrm[:, :2] / h[:, None]
            o2 = np.argsort(t[:, :, 2], axis=1)
            ar = np.arange(len(t))
            a, b = t[ar, o2[:, 0]], t[ar, o2[:, 1]]
            seg = np.linalg.norm((b - a)[:, :2], axis=1)
            k2 = (np.abs(a[:, 2] - b[:, 2]) < 0.3) & (seg > 0.02)
            a, b, out, seg = a[k2], b[k2], out[k2], seg[k2]
            k = np.maximum(np.ceil(seg / SAMPLE).astype(np.int64), 1)
            rep = np.repeat(np.arange(len(a)), k + 1)
            start = np.repeat(np.cumsum(k + 1) - (k + 1), k + 1)
            f = (np.arange(len(rep)) - start) / k[rep]
            Ps.append(a[rep] + f[:, None] * (b[rep] - a[rep]))
            Os.append(out[rep])
    if not Ps:
        return np.zeros((0, 3)), np.zeros((0, 2))
    return np.concatenate(Ps), np.concatenate(Os)


def solve(ter, P, O, floor=None):
    """(ids, new heights) of the vertices to lower (sorted flat ids r * n + c) and statistics; floor: callable
    ids -> lowest allowed height of each (None: only the wanted ids, no statistics)."""
    n = ter.n
    inside = ((P[:, 0] > ter.x0 + 3) & (P[:, 0] < ter.x0 + (n - 3) * ter.sq) & (P[:, 1] > ter.y0 + 3)
              & (P[:, 1] < ter.y0 + (n - 3) * ter.sq))
    P, O = P[inside], O[inside]
    zb = P[:, 2]
    zt_out = ter.height(P[:, 0] + EXPOSED_OUT * O[:, 0], P[:, 1] + EXPOSED_OUT * O[:, 1])
    far = ter.height(P[:, 0] + FAR * O[:, 0], P[:, 1] + FAR * O[:, 1])
    behind = ter.height(P[:, 0] - 1.0 * O[:, 0], P[:, 1] - 1.0 * O[:, 1])
    exposed = zt_out < zb + EXPOSED_SHARE * np.maximum(behind - zb, 0.0) + 0.2
    lim = np.maximum(zb, far) + TOL
    ids_all, props, before = [], [], []
    for d in OUT:
        x, y = P[exposed, 0] + d * O[exposed, 0], P[exposed, 1] + d * O[exposed, 1]
        R, C, W = ter.corners(x, y)
        z = ter.h(R, C)
        L = lim[exposed][:, None]
        e = z - L
        before.append((W * e).sum(1))
        viol = (W * e).sum(1) > 0
        pos = np.where(e > 0, W * e, 0.0).sum(1)
        neg = np.where(e <= 0, W * e, 0.0).sum(1)
        sc = np.clip(-neg / np.maximum(pos, 1e-9), 0.0, 1.0)
        prop = L + sc[:, None] * e
        m = viol[:, None] & (e > 0)
        ids_all.append((R * n + C)[m])
        props.append(np.broadcast_to(prop, e.shape)[m])
    ids_all, props = np.concatenate(ids_all), np.concatenate(props)
    order = np.lexsort((props, ids_all))
    ids_s, props_s = ids_all[order], props[order]
    first = np.r_[True, ids_s[1:] != ids_s[:-1]] if len(ids_s) else np.zeros(0, bool)
    ids, ub = ids_s[first], props_s[first]                 # the lowest proposal of every vertex
    h0 = ter.h(ids // n, ids % n)
    want = ub < h0
    ids, ub, h0 = ids[want], ub[want], h0[want]
    if floor is None:
        return ids, ub
    stats = {"foot_samples": int(len(P)), "exposed": int(exposed.sum())}
    tooth = np.maximum.reduce(before) if before else np.zeros(0)
    for th in (0.3, 0.5, 1.0):
        stats[f"teeth_over_{th}m_before"] = int((tooth > th).sum())
    fl = floor(ids)
    target = np.maximum(ub, np.maximum(fl, h0 - MAX_DROP))
    down = target < h0
    stats["vertices_lowered"] = int(down.sum())
    stats["vertices_held_by_meshes"] = int((fl > ub).sum())
    dz = (h0 - target)[down]
    stats["drop_m_p50_p90_max"] = ([round(float(np.percentile(dz, 50)), 2), round(float(np.percentile(dz, 90)), 2),
                                    round(float(dz.max()), 2)] if len(dz) else [0, 0, 0])
    ids, new = ids[down], target[down]
    after = []
    for d in OUT:
        x, y = P[exposed, 0] + d * O[exposed, 0], P[exposed, 1] + d * O[exposed, 1]
        after.append(ter.height(x, y, (ids, new)) - lim[exposed])
    tooth = np.maximum.reduce(after) if after else np.zeros(0)
    for th in (0.3, 0.5, 1.0):
        stats[f"teeth_over_{th}m_after"] = int((tooth > th).sum())
    return (ids, new), stats


def floors(s, ter, ids, workers=4):
    """Lowest allowed height of the vertices ids (sorted flat ids): wall_teeth.floors on the squares round them."""
    n, sq = ter.n, ter.sq
    r, c = ids // n, ids % n
    # the squares of the candidates and one more round them
    near = np.unique(np.concatenate([(np.clip(r + dr, 0, n - 2)) * n + np.clip(c + dc, 0, n - 2)
                                     for dr in (-2, -1, 0, 1) for dc in (-2, -1, 0, 1)]))
    low = np.full(len(near), np.inf, np.float64)
    cov = np.zeros(len(near), np.uint64)
    cx = ter.x0 + c * sq
    cy = ter.y0 + r * sq
    grid_m = 64.0
    occ = set(zip(np.floor(cx / grid_m).astype(int).tolist(), np.floor(cy / grid_m).astype(int).tolist()))

    def close(pos):
        gx, gy = int(math.floor(pos[0] / grid_m)), int(math.floor(pos[1] / grid_m))
        k = int(NEAR_SHAPE_M // grid_m) + 1
        return any((gx + i, gy + j) in occ for i in range(-k, k + 1) for j in range(-k, k + 1))

    jobs = [(f, pos) for g, f, pos in _shape_objects(s, KEEP_GROUPS) if close(pos)]
    with ProcessPoolExecutor(workers) as ex:
        for res in ex.map(_read, jobs, chunksize=2):
            if res is None:
                continue
            W, T, _ = res
            t = W[T]
            cen = t.mean(1)
            cc = np.floor((cen[:, 0] - ter.x0) / sq).astype(np.int64)
            rr = np.floor((cen[:, 1] - ter.y0) / sq).astype(np.int64)
            ok = (rr >= 0) & (rr < n - 1) & (cc >= 0) & (cc < n - 1)
            sid = rr * n + cc
            k = np.searchsorted(near, sid)
            k = np.clip(k, 0, len(near) - 1)
            ok &= near[k] == sid
            t = t[ok]
            if not len(t):
                continue
            nz = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
            nz = nz[:, 2] / np.maximum(np.linalg.norm(nz, axis=1), 1e-12)
            e = np.stack([np.linalg.norm(t[:, a, :2] - t[:, b, :2], axis=1) for a, b in ((0, 1), (1, 2), (2, 0))], 1)
            kk_all = np.maximum(np.ceil(e.max(1) / (sq / SUB / 2)).astype(np.int64), 1)
            for kk in np.unique(kk_all):
                i, j = np.meshgrid(np.arange(kk + 1), np.arange(kk + 1))
                m = i + j <= kk
                u, v = i[m] / kk, j[m] / kk
                sel = kk_all == kk
                tt = t[sel]
                Q = (tt[:, None, 0] * (1 - u - v)[None, :, None] + tt[:, None, 1] * u[None, :, None]
                     + tt[:, None, 2] * v[None, :, None]).reshape(-1, 3)
                up = np.repeat(nz[sel] > UP_NZ, len(u))
                fc = (Q[:, 0] - ter.x0) / sq
                fr = (Q[:, 1] - ter.y0) / sq
                c0, r0 = np.floor(fc).astype(np.int64), np.floor(fr).astype(np.int64)
                sid = r0 * n + c0
                kq = np.clip(np.searchsorted(near, sid), 0, len(near) - 1)
                okq = (r0 >= 0) & (r0 < n - 1) & (c0 >= 0) & (c0 < n - 1) & (near[kq] == sid)
                sub = (np.clip(((fr - r0) * SUB).astype(np.int64), 0, SUB - 1) * SUB
                       + np.clip(((fc - c0) * SUB).astype(np.int64), 0, SUB - 1))
                np.minimum.at(low, kq[okq], Q[okq, 2])
                o2 = okq & up
                np.bitwise_or.at(cov, kq[o2], np.left_shift(np.uint64(1), sub[o2].astype(np.uint64)))
    whole = cov == np.uint64((1 << (SUB * SUB)) - 1)
    sqfloor = np.where(np.isfinite(low) & ~whole, low - 0.02, -np.inf)
    # a vertex takes the highest floor of its four squares
    fl = np.full(len(ids), -np.inf)
    for dr, dc in ((0, 0), (-1, 0), (0, -1), (-1, -1)):
        sid = np.clip(r + dr, 0, n - 2) * n + np.clip(c + dc, 0, n - 2)
        k = np.clip(np.searchsorted(near, sid), 0, len(near) - 1)
        fl = np.maximum(fl, np.where(near[k] == sid, sqfloor[k], -np.inf))
    # the skin: no vertex with a skin vertex within one square moves
    skin = _skin_vertices(s, ter, close, workers)
    if len(skin):
        held = np.zeros(len(ids), bool)
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                v = np.clip(r + dr, 0, n - 1) * n + np.clip(c + dc, 0, n - 1)
                k = np.clip(np.searchsorted(skin, v), 0, len(skin) - 1)
                held |= skin[k] == v
        fl[held] = np.inf
    return fl


def _skin_job(job):
    f, pos, x0, y0, sq, n = job
    P, _, _ = collision.read_top(f)
    if P is None:
        return np.zeros(0, np.int64)
    c = np.round((P[:, 0] + pos[0] - x0) / sq).astype(np.int64)
    r = np.round((P[:, 1] + pos[1] - y0) / sq).astype(np.int64)
    ok = (r >= 0) & (r < n) & (c >= 0) & (c < n)
    return np.unique(r[ok] * n + c[ok])


def _skin_vertices(s, ter, close, workers):
    jobs = [(f, pos, ter.x0, ter.y0, ter.sq, ter.n) for g, f, pos in _shape_objects(s, (SKIN_GROUP,)) if close(pos)]
    out = []
    with ProcessPoolExecutor(workers) as ex:
        out = list(ex.map(_skin_job, jobs, chunksize=2))
    return np.unique(np.concatenate(out)) if out else np.zeros(0, np.int64)


def saw(ter, P, band=BAND, tile=512):
    """The saw in front of the walls: (sorted flat ids, heights) of the terrain vertices within band m of a wall foot
    that stand more than SAW m over the 3 x 3 grey opening of the terrain (a peak or a ridge one or two vertices wide:
    every second vertex of a row along a wall, the DTM's smear of the wall left between two wall lines). The opening is
    the height they go down to."""
    from scipy import ndimage as ndi
    n = ter.n
    seed = np.zeros((n, n), bool)
    c = np.round((P[:, 0] - ter.x0) / ter.sq).astype(np.int64)
    r = np.round((P[:, 1] - ter.y0) / ter.sq).astype(np.int64)
    ok = (r >= 0) & (r < n) & (c >= 0) & (c < n)
    seed[r[ok], c[ok]] = True
    k = int(math.ceil(band / ter.sq))
    yy, xx = np.mgrid[-k:k + 1, -k:k + 1]
    mask = ndi.binary_dilation(seed, (xx * xx + yy * yy) * ter.sq ** 2 <= band * band)
    del seed
    ids, vals = [], []
    for r0 in range(0, n, tile):
        for c0 in range(0, n, tile):
            m = mask[r0:r0 + tile, c0:c0 + tile]
            if not m.any():
                continue
            ra, rb = max(r0 - 2, 0), min(r0 + tile + 2, n)
            ca, cb = max(c0 - 2, 0), min(c0 + tile + 2, n)
            Hw = ter.z0 + ter.q[ra:rb, ca:cb].astype(np.float64) / 65535.0 * ter.maxh
            op = ndi.grey_opening(Hw, size=(3, 3), mode="nearest")
            sl = (slice(r0 - ra, r0 - ra + m.shape[0]), slice(c0 - ca, c0 - ca + m.shape[1]))
            bad = m & (Hw[sl] - op[sl] > SAW)
            rr, cc = np.nonzero(bad)
            ids.append((rr + r0) * n + cc + c0)
            vals.append(op[sl][bad])
    if not ids:
        return np.zeros(0, np.int64), np.zeros(0)
    ids, vals = np.concatenate(ids), np.concatenate(vals)
    o = np.argsort(ids)
    return ids[o], vals[o]


def feet_done(s):
    """Was the pipeline's own wall_teeth step run on this zone (its record, finish_guard.py)? Zones since 2026-12-22."""
    import finish_guard
    return finish_guard.state(finish_guard.load(s.dir), "wall_teeth") == "done"


def fix(s, workers=4):
    """The zone's heights with no teeth in front of its walls: (uint16 array n x n, or None when nothing moved,
    stats, (ids, metres) of the lowered vertices). A zone whose pipeline ran wall_teeth gets only the saw pass: a second
    run of the first one lowers more and more ground behind the walls (wall_teeth.py: not idempotent)."""
    t0 = time.time()
    ter = Terrain(s.H, s.z0, s.maxh, float(s.tb["position"][0]), float(s.tb["position"][1]), s.grid.sq)
    P, O = wall_feet(s, workers)
    log("%d foot samples of the walls (%.0f s)" % (len(P), time.time() - t0))
    stats = {"foot_samples": int(len(P))}
    if not len(P):
        return None, stats, None
    ids_t, ub_t = (np.zeros(0, np.int64), np.zeros(0)) if feet_done(s) else solve(ter, P, O)
    ids_s, ub_s = saw(ter, P)
    ids = np.union1d(ids_t, ids_s)
    ub = np.full(len(ids), np.inf)
    ub[np.searchsorted(ids, ids_t)] = ub_t
    ks = np.searchsorted(ids, ids_s)
    ub[ks] = np.minimum(ub[ks], ub_s)
    log("%d vertices over a foot, %d saw teeth (%.0f s)" % (len(ids_t), len(ids_s), time.time() - t0))
    stats.update({"wall_foot_vertices": int(len(ids_t)), "saw_vertices": int(len(ids_s))})
    if not len(ids):
        stats["vertices_lowered"] = 0
        return None, stats, None
    n = ter.n
    h0 = ter.h(ids // n, ids % n)
    fl = floors(s, ter, ids, workers)
    target = np.maximum(ub, np.maximum(fl, h0 - MAX_DROP))
    down = target < h0
    stats["vertices_held_by_meshes"] = int((fl > ub).sum())
    stats["vertices_lowered"] = int(down.sum())
    dz = (h0 - target)[down]
    stats["drop_m_p50_p90_max"] = ([round(float(np.percentile(dz, 50)), 2), round(float(np.percentile(dz, 90)), 2),
                                    round(float(dz.max()), 2)] if len(dz) else [0, 0, 0])
    nid, new = ids[down], target[down]
    # the teeth measured at the exposed feet (wall_teeth's measure) and the saw (vertices over the opening) after
    sw = saw_count(ter, ids_s, ub_s)
    stats.update(teeth_counts(ter, P, O, None, "before"))
    stats.update({"saw_over_%sm_before" % k: v for k, v in sw.items()})
    H = np.array(s.H, dtype=np.uint16, copy=True)
    q = np.clip(np.floor((new - s.z0) / s.maxh * 65535.0), 0, 65535).astype(np.uint16)
    H.reshape(-1)[nid] = np.minimum(H.reshape(-1)[nid], q)
    ter1 = Terrain(H, s.z0, s.maxh, ter.x0, ter.y0, ter.sq)
    stats.update(teeth_counts(ter1, P, O, ter, "after"))
    ids2, ub2 = saw(ter1, P)
    stats.update({"saw_over_%sm_after" % k: v for k, v in saw_count(ter1, ids2, ub2).items()})
    stats["seconds"] = round(time.time() - t0)
    log(stats)
    return H, stats, (nid, new)


def saw_count(ter, ids, op):
    n = ter.n
    d = ter.h(ids // n, ids % n) - op if len(ids) else np.zeros(0)
    return {str(th): int((d > th).sum()) for th in (0.5, 1.0)}


def teeth_counts(ter, P, O, ref, tag):
    """wall_teeth's measure: exposed foot samples (on ref's heights, else ter's) with the terrain 0.05 / 0.4 m in
    front more than 0.3 / 0.5 / 1 m over max(foot, ground FAR out) + TOL."""
    base = ref or ter
    zb = P[:, 2]
    zt_out = base.height(P[:, 0] + EXPOSED_OUT * O[:, 0], P[:, 1] + EXPOSED_OUT * O[:, 1])
    far = base.height(P[:, 0] + FAR * O[:, 0], P[:, 1] + FAR * O[:, 1])
    behind = base.height(P[:, 0] - 1.0 * O[:, 0], P[:, 1] - 1.0 * O[:, 1])
    ex = zt_out < zb + EXPOSED_SHARE * np.maximum(behind - zb, 0.0) + 0.2
    lim = np.maximum(zb, far) + TOL
    t = np.maximum.reduce([ter.height(P[ex, 0] + d * O[ex, 0], P[ex, 1] + d * O[ex, 1]) - lim[ex] for d in OUT])
    return {f"teeth_over_{th}m_{tag}": int((t > th).sum()) for th in (0.3, 0.5, 1.0)}


def forest_dz(ter_old, H_new, s, x, y, z):
    """The change of the ground under forest items standing on it (|z - ground| < FOREST_ON): dz per item (0 where
    the ground did not move or the item does not stand on it)."""
    old = Terrain(ter_old, s.z0, s.maxh, float(s.tb["position"][0]), float(s.tb["position"][1]), s.grid.sq)
    new = Terrain(H_new, s.z0, s.maxh, float(s.tb["position"][0]), float(s.tb["position"][1]), s.grid.sq)
    g0, g1 = old.height(x, y), new.height(x, y)
    return np.where((g1 < g0 - 0.005) & (np.abs(z - g0) < FOREST_ON), g1 - g0, 0.0)


def lower_forest(H_old, s, tiles):
    """Forest rows [type, x, y, z, yaw, scale] in tiles {(cx, cy): [rows]} moved down with the ground under them
    (forest_dz); returns how many moved."""
    rows = [r for v in tiles.values() for r in v]
    if not rows:
        return 0
    a = np.array([r[1:4] for r in rows], np.float64)
    dz = forest_dz(H_old, s.H, s, a[:, 0], a[:, 1], a[:, 2])
    for r, d in zip(rows, dz):
        if d:
            r[3] = round(r[3] + float(d), 3)
    return int((dz != 0).sum())


if __name__ == "__main__":
    import argparse
    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import blocks
    import region
    ap = argparse.ArgumentParser()
    ap.add_argument("--zone", required=True)
    ap.add_argument("--src", required=True)
    ap.add_argument("--report")
    a = ap.parse_args()
    s = region.Src(a.zone, a.src, blocks.Zone(json.load(open(region.GRID_CFG))))
    _, st, _ = fix(s)
    if a.report:
        json.dump(st, open(a.report, "w"), indent=1)
