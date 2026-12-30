"""v3.2: no terrain teeth in front of the walls. A finishing step of build_level.py (FINISH, after wall_gaps), on the
built level; it patches a nightly zip as it is (nightly_patch.yml).

The terrain is a grid of 1.5 m squares, each split into two triangles. walls.carve_terrain lowers the vertices on the
low side of a wall to its foot and leaves those on the high side at the ground behind it, so every terrain triangle
with corners on both sides rises from the foot to the ground behind within one square. Along a wall that runs
across the grid (diagonal to it) the part of those triangles in front of the face stands up as a row of green
pyramids one square apart, up to the top of the wall: the "saw" at the foot of the dry stone walls on the meadows
(michi, nightly v3.1.2, 2026-12-13; 0328/0091 of the v3.1 visual check). Measured on that nightly: 22 % of the foot
of the exposed wall faces had terrain more than 0.5 m over the foot in front of them, 6.6 % more than 1 m.

The step samples the foot of every exposed wall face (a steep face whose ground 2.5 m out lies low) every SAMPLE m,
just in front of it, and lowers the terrain vertices of the triangle there (on the game's split of the square) until
the terrain at that point is no higher than the foot (or the ground FAR m out, the higher) + TOL. The lowered
vertices lie behind the face, inside the wall or under the ground behind it: the wall hides them from the low side;
from above, a narrow dip behind the top of a tall wall shows instead of a tooth in front of it.
Held: a vertex of a square with a road, building or railway face in it goes no lower than the lowest point of those
meshes in the square (else one would see under their edge: a road's skirt, a house's plinth), unless their up faces
cover the square whole; a vertex with a skin vertex within one square does not move (the skin lies on the terrain at
its edge); none more than MAX_DROP down. The trees and plants that stood on lowered ground go down with it (forest).
On the v3.1.2 nightly (2026-12-13, 3.5 min): 220,728 vertices lowered (median 0.26 m), foot samples with terrain more
than 0.5 m over the foot 263,752 -> 63,550, more than 1 m 79,914 -> 14,840 (the rest held by roads and houses).
Not idempotent: lowering the ground behind a face makes more faces "exposed" for a second run. Run it once on a zip.
"""
import json, os, re, time, zipfile
import numpy as np
import bng
import optimize_level
from config import LEVEL_NAME, TER_X0, TER_Y0, TER_SQUARE

SAMPLE = 0.25          # m between the samples along the foot of a face
OUT = (0.05, 0.4)      # m in front of the face where the terrain is held down
FAR = 1.6              # m out: the ground in front of the wall, beyond the square that crosses it
EXPOSED_OUT = 2.5      # m out: a face is exposed when the ground there is under foot + EXPOSED_SHARE of its height
EXPOSED_SHARE = 0.4
TOL = 0.08             # m the terrain may stand over the foot in front of a face (the grass hides it)
STEEP_NZ = 0.35        # |normal z| of a wall face
MIN_FACE_H = 0.3       # m, faces lower than this are skirts and caps
MAX_DROP = 6.0         # m, never lower a vertex more than this
KEEP_GROUPS = ("roads/surfaces", "roads/sidewalks", "roads/roundabouts", "roads/islands", "buildings", "railway",
               "bridges")
PAVED = ("roads/surfaces", "roads/sidewalks")
PAVED_BEHIND = 2.2     # m (the diagonal of a square) behind a wall: paving that reaches up to it
FOREST_ON = 0.6        # m: a forest item stood on the ground if its foot was within this of it


def read_items(zi, name):
    return [json.loads(l) for l in zi.read(name).decode("utf-8").splitlines() if l.strip()]


def faces(zi, lv):
    """Samples of the foot of the exposed wall faces: P (k, 3) on the foot, O (k, 2) outward unit vectors."""
    Ps, Os = [], []
    for o in read_items(zi, f"{lv}/main/MissionGroup/walls/items.level.json"):
        sn = o.get("shapeName", "").lstrip("/")
        if o.get("class") != "TSStatic" or "/art/shapes/walls/" not in "/" + sn or "backfill" in sn \
                or sn not in zi.NameToInfo:
            continue
        V, _, _, _, parts, _ = optimize_level.parse(zi.read(sn).decode("utf-8"))
        W = V + np.asarray(o.get("position", [0, 0, 0]), np.float64)
        for mat, idx in parts:
            if mat.endswith("_top"):
                continue
            t = W[idx[:, 0]].reshape(-1, 3, 3)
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
            keep = (np.abs(a[:, 2] - b[:, 2]) < 0.3) & (seg > 0.02)
            a, b, out, seg = a[keep], b[keep], out[keep], seg[keep]
            k = np.maximum(np.ceil(seg / SAMPLE).astype(np.int64), 1)
            rep = np.repeat(np.arange(len(a)), k + 1)
            start = np.repeat(np.cumsum(k + 1) - (k + 1), k + 1)
            f = (np.arange(len(rep)) - start) / k[rep]
            Ps.append(a[rep] + f[:, None] * (b[rep] - a[rep]))
            Os.append(out[rep])
    if not Ps:
        return np.zeros((0, 3)), np.zeros((0, 2))
    return np.concatenate(Ps), np.concatenate(Os)


def corners(x, y, n):
    """The corners (r, c) (k, 3, 2) and weights (k, 3) of the terrain triangle under every point, on the game's split
    (even squares along 00-11, odd ones along 10-01; rivers.terrain_at)."""
    c = (x - TER_X0) / TER_SQUARE
    r = (y - TER_Y0) / TER_SQUARE
    c0 = np.clip(np.floor(c).astype(np.int64), 0, n - 2)
    r0 = np.clip(np.floor(r).astype(np.int64), 0, n - 2)
    fx, fy = np.clip(c - c0, 0, 1), np.clip(r - r0, 0, 1)
    even = ((r0 ^ c0) & 1) == 0
    k = len(x)
    R = np.zeros((k, 3), np.int64)
    C = np.zeros((k, 3), np.int64)
    Wt = np.zeros((k, 3))
    # even, fx >= fy: 00, 10, 11 with weights 1 - fx, fx - fy, fy
    m = even & (fx >= fy)
    R[m] = np.c_[r0[m], r0[m], r0[m] + 1]; C[m] = np.c_[c0[m], c0[m] + 1, c0[m] + 1]
    Wt[m] = np.c_[1 - fx[m], fx[m] - fy[m], fy[m]]
    # even, fx < fy: 00, 01, 11 with weights 1 - fy, fy - fx, fx
    m = even & (fx < fy)
    R[m] = np.c_[r0[m], r0[m] + 1, r0[m] + 1]; C[m] = np.c_[c0[m], c0[m], c0[m] + 1]
    Wt[m] = np.c_[1 - fy[m], fy[m] - fx[m], fx[m]]
    # odd, fx + fy <= 1: 00, 10, 01 with weights 1 - fx - fy, fx, fy
    m = ~even & (fx + fy <= 1)
    R[m] = np.c_[r0[m], r0[m], r0[m] + 1]; C[m] = np.c_[c0[m], c0[m] + 1, c0[m]]
    Wt[m] = np.c_[1 - fx[m] - fy[m], fx[m], fy[m]]
    # odd, fx + fy > 1: 11, 01, 10 with weights fx + fy - 1, 1 - fx, 1 - fy
    m = ~even & (fx + fy > 1)
    R[m] = np.c_[r0[m] + 1, r0[m] + 1, r0[m]]; C[m] = np.c_[c0[m] + 1, c0[m], c0[m] + 1]
    Wt[m] = np.c_[fx[m] + fy[m] - 1, 1 - fx[m], 1 - fy[m]]
    return R, C, Wt


def height(H, x, y):
    R, C, Wt = corners(x, y, H.shape[0])
    return (H[R, C] * Wt).sum(1)


SUB = 6                # samples across a terrain square (0.25 m) for the cover of the meshes over it
UP_NZ = 0.5            # normal z of a face that covers the ground from above


def behind_a_wall(tree, P, O, Q):
    """Which of the mesh points Q stand behind the face of an exposed wall (its foot: P, outward O), over its foot? One looks under
    their edge from the low side only, and there the wall stands: a square paved up to the top of a retaining wall held the ground
    under it, and its corner came out of the wall as a spike 3 m high (Lugano, 5974, 1790; michi's picture, 2026-12-30)."""
    d, j = tree.query(Q[:, :2], distance_upper_bound=PAVED_BEHIND)
    out = np.isfinite(d)
    j = j[out]
    out[out] = (((Q[out, :2] - P[j, :2]) * O[j]).sum(1) < 0.05) & (Q[out, 2] > P[j, 2] + MIN_FACE_H)
    return out


def floors(zi, lv, n, cand, feet=None):
    """(n, n) float: how low every candidate vertex may go (-inf: no limit, +inf: not at all).
    A square with a face of KEEP_GROUPS in it that its up faces do not cover whole: no lower than the lowest point of
    those meshes in it (else one would look under their edge: a road's skirt, a house's plinth). A square covered
    whole from above: no limit (the terrain under it is never seen). A vertex with a skin vertex within one square:
    not at all (the skin lies on the terrain at its edge). feet: (P, O) of the exposed walls: paving behind them holds nothing."""
    import forest_mosaic, lod
    from scipy.ndimage import binary_dilation
    from scipy.spatial import cKDTree
    tree = cKDTree(feet[0][:, :2]) if feet is not None and len(feet[0]) else None
    near = binary_dilation(cand, np.ones((5, 5), bool))           # the squares of the candidates and one more
    low = np.full(n * n, np.inf, np.float32)            # by flat square id r * n + c: the lowest mesh point in it
    cov = np.zeros(n * n, np.uint64)                     # bits of the SUB x SUB parts covered by an up face
    for g in KEEP_GROUPS:
        f = f"{lv}/main/MissionGroup/{g}/items.level.json"
        if f not in zi.NameToInfo:
            continue
        for o in read_items(zi, f):
            sn = o.get("shapeName", "").lstrip("/")
            if o.get("class") != "TSStatic" or sn not in zi.NameToInfo:
                continue
            pos = np.asarray(o.get("position", [0, 0, 0]), np.float64)
            for _, P, _, _, _ in lod.parse_geom(zi.read(sn).decode("utf-8")):
                t = P + pos
                cc = np.floor((t.mean(1)[:, 0] - TER_X0) / TER_SQUARE).astype(np.int64)
                rr = np.floor((t.mean(1)[:, 1] - TER_Y0) / TER_SQUARE).astype(np.int64)
                ok = (rr >= 0) & (rr < n) & (cc >= 0) & (cc < n)
                ok[ok] = near[rr[ok], cc[ok]]
                t = t[ok]
                if not len(t):
                    continue
                nz = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
                nz = nz[:, 2] / np.maximum(np.linalg.norm(nz, axis=1), 1e-12)
                e = np.stack([np.linalg.norm(t[:, a, :2] - t[:, b, :2], axis=1) for a, b in ((0, 1), (1, 2), (2, 0))], 1)
                k = np.maximum(np.ceil(e.max(1) / (TER_SQUARE / SUB / 2)).astype(np.int64), 1)
                for kk in np.unique(k):
                    i, j = np.meshgrid(np.arange(kk + 1), np.arange(kk + 1))
                    m = i + j <= kk
                    u, v = i[m] / kk, j[m] / kk
                    sel = k == kk
                    tt = t[sel]
                    Q = (tt[:, None, 0] * (1 - u - v)[None, :, None] + tt[:, None, 1] * u[None, :, None]
                         + tt[:, None, 2] * v[None, :, None]).reshape(-1, 3)
                    up = np.repeat(nz[sel] > UP_NZ, len(u))
                    fc = (Q[:, 0] - TER_X0) / TER_SQUARE
                    fr = (Q[:, 1] - TER_Y0) / TER_SQUARE
                    c0, r0 = np.floor(fc).astype(np.int64), np.floor(fr).astype(np.int64)
                    ok = (r0 >= 0) & (r0 < n - 1) & (c0 >= 0) & (c0 < n - 1)
                    cell = r0 * n + c0
                    sub = (np.clip(((fr - r0) * SUB).astype(np.int64), 0, SUB - 1) * SUB
                           + np.clip(((fc - c0) * SUB).astype(np.int64), 0, SUB - 1))
                    hold = ok.copy()
                    if tree is not None and g in PAVED:
                        hold[ok] = ~behind_a_wall(tree, *feet, Q[ok])
                    np.minimum.at(low, cell[hold], Q[hold, 2].astype(np.float32))
                    o2 = ok & up
                    np.bitwise_or.at(cov, cell[o2], np.left_shift(np.uint64(1), sub[o2].astype(np.uint64)))
    fl = np.full((n, n), -np.inf)
    whole = cov == np.uint64((1 << (SUB * SUB)) - 1)
    sq = np.where(np.isfinite(low) & ~whole, low.astype(np.float64) - 0.02, -np.inf)
    del low, cov, whole
    S = sq.reshape(n, n)[:n - 1, :n - 1]
    fl[:-1, :-1] = np.maximum(fl[:-1, :-1], S)
    fl[1:, :-1] = np.maximum(fl[1:, :-1], S)
    fl[:-1, 1:] = np.maximum(fl[:-1, 1:], S)
    fl[1:, 1:] = np.maximum(fl[1:, 1:], S)
    del sq, S
    fl[binary_dilation(forest_mosaic.skin_cells(zi, lv, n), np.ones((3, 3), bool))] = np.inf
    return fl


def exposed_faces(H, P, O):
    """Which of the samples P of the feet of the walls, outward O, have the ground low in front of them?"""
    zb = P[:, 2]
    out = height(H, P[:, 0] + EXPOSED_OUT * O[:, 0], P[:, 1] + EXPOSED_OUT * O[:, 1])
    # the height of the face over this foot is not known per sample: the ground behind (1 m in) stands for it
    behind = height(H, P[:, 0] - 1.0 * O[:, 0], P[:, 1] - 1.0 * O[:, 1])
    return out < zb + EXPOSED_SHARE * np.maximum(behind - zb, 0.0) + 0.2


def solve(H, P, O, floor=None):
    """New heights (a copy of H) and statistics."""
    n = H.shape[0]
    zb = P[:, 2]
    far = height(H, P[:, 0] + FAR * O[:, 0], P[:, 1] + FAR * O[:, 1])
    exposed = exposed_faces(H, P, O)
    lim = np.maximum(zb, far) + TOL
    ub = np.full(H.shape, np.inf)
    stats = {"foot_samples": int(len(P)), "exposed": int(exposed.sum())}
    before = []
    for d in OUT:
        x, y = P[exposed, 0] + d * O[exposed, 0], P[exposed, 1] + d * O[exposed, 1]
        R, C, Wt = corners(x, y, n)
        z = H[R, C]
        L = lim[exposed][:, None]
        e = z - L
        hv = (Wt * e).sum(1)
        before.append(hv)
        viol = hv > 0
        pos = np.where(e > 0, Wt * e, 0.0).sum(1)
        neg = np.where(e <= 0, Wt * e, 0.0).sum(1)
        s = np.clip(-neg / np.maximum(pos, 1e-9), 0.0, 1.0)
        prop = L + s[:, None] * e
        m = viol[:, None] & (e > 0)
        np.minimum.at(ub, (R[m], C[m]), np.broadcast_to(prop, e.shape)[m])
    tooth = np.maximum.reduce(before)
    for th in (0.3, 0.5, 1.0):
        stats[f"teeth_over_{th}m_before"] = int((tooth > th).sum())
    want = np.isfinite(ub) & (ub < H)
    if floor is None:
        return want
    lowest = np.maximum(floor, H - MAX_DROP)
    target = np.maximum(ub, lowest)
    down = want & (target < H)
    new = H.copy()
    new[down] = target[down]
    stats["vertices_lowered"] = int(down.sum())
    stats["vertices_held_by_meshes"] = int((want & (floor > ub)).sum())
    dz = (H - new)[down]
    stats["drop_m_p50_p90_max"] = [round(float(np.percentile(dz, 50)), 2), round(float(np.percentile(dz, 90)), 2),
                                   round(float(dz.max()), 2)] if len(dz) else [0, 0, 0]
    after = []
    for d in OUT:
        x, y = P[exposed, 0] + d * O[exposed, 0], P[exposed, 1] + d * O[exposed, 1]
        after.append(height(new, x, y) - lim[exposed])
    tooth = np.maximum.reduce(after)
    for th in (0.3, 0.5, 1.0):
        stats[f"teeth_over_{th}m_after"] = int((tooth > th).sum())
    return new, stats


def forest_changes(zi, lv, H0, H1):
    """{name: bytes} of the forest files with items on lowered ground, lowered with it; count."""
    n = H0.shape[0]
    out, moved = {}, 0
    d = H1 - H0
    rows, cols = np.nonzero(d < 0)
    if not len(rows):
        return out, 0
    for name in zi.namelist():
        if not re.fullmatch(rf"{lv}/forest/[^/]+\.forest4\.json", name):
            continue
        lines = zi.read(name).decode("utf-8").splitlines()
        objs = [json.loads(l) for l in lines if l.strip()]
        if not objs:
            continue
        p = np.array([o["pos"] for o in objs], np.float64)
        c = (p[:, 0] - TER_X0) / TER_SQUARE
        r = (p[:, 1] - TER_Y0) / TER_SQUARE
        near = (c >= cols.min() - 1) & (c <= cols.max() + 1) & (r >= rows.min() - 1) & (r <= rows.max() + 1)
        if not near.any():
            continue
        idx = np.flatnonzero(near)
        g0 = height(H0, p[idx, 0], p[idx, 1])
        g1 = height(H1, p[idx, 0], p[idx, 1])
        m = (g1 < g0 - 0.005) & (np.abs(p[idx, 2] - g0) < FOREST_ON)
        if not m.any():
            continue
        for i, dz in zip(idx[m], (g1 - g0)[m]):
            objs[i]["pos"][2] = round(objs[i]["pos"][2] + float(dz), 3)
        moved += int(m.sum())
        out[name] = ("\n".join(json.dumps(o, separators=(",", ":")) for o in objs) + "\n").encode("utf-8")
    return out, moved


def wall_teeth_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    blk = next(o for o in read_items(zi, f"{lv}/main/MissionGroup/level_objects/terrain/items.level.json")
               if o.get("class") == "TerrainBlock")
    Z0, MAXH = float(blk["position"][2]), float(blk["maxHeight"])
    ter_name = f"{lv}/theTerrain.ter"
    data = zi.read(ter_name)
    n = int(np.frombuffer(data[1:5], "<u4")[0])
    q = np.frombuffer(data, "<u2", n * n, 5).reshape(n, n)
    H = Z0 + q.astype(np.float64) / 65535.0 * MAXH
    P, O = faces(zi, lv)
    print("wall_teeth: %d foot samples (%.0f s)" % (len(P), time.time() - t0), flush=True)
    e = exposed_faces(H, P, O)
    floor = floors(zi, lv, n, solve(H, P, O), (P[e], O[e]))
    print("wall_teeth: meshes over the ground read (%.0f s)" % (time.time() - t0), flush=True)
    new, stats = solve(H, P, O, floor)
    del floor
    print("wall_teeth: %s (%.0f s)" % (stats, time.time() - t0), flush=True)
    nq = q.copy()
    ch = new < H
    nq[ch] = np.clip(np.floor((new[ch] - Z0) / MAXH * 65535.0), 0, 65535).astype("<u2")
    new_ter = data[:5] + nq.astype("<u2").tobytes() + data[5 + 2 * n * n:]
    assert len(new_ter) == len(data)
    Hq = Z0 + nq.astype(np.float64) / 65535.0 * MAXH
    forest, moved = forest_changes(zi, lv, H, Hq)
    stats["forest_items_lowered"] = moved
    stats["forest_files"] = len(forest)
    print("wall_teeth: %d forest items lowered in %d files" % (moved, len(forest)), flush=True)
    with zi.writer() as zo:
        now = time.localtime()[:6]
        for i in zi.infolist():
            nm = i.filename
            if nm == ter_name:
                ni = zipfile.ZipInfo(nm, now)        # a new date: the game converts the terrain again
                ni.compress_type, ni.external_attr = i.compress_type, i.external_attr
                zo.writestr(ni, new_ter)
            elif nm in forest:
                zo.writestr(i, forest[nm], compress_type=i.compress_type)
            else:
                zo.keep(i)
    stats["seconds"] = round(time.time() - t0)
    print("wall_teeth: written in %.0f s" % (time.time() - t0), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(stats, open(report, "w"), indent=1)
    return 0


if __name__ == "__main__":
    import sys
    wall_teeth_step(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
