"""Lighter heavy models: the same look with fewer triangles and vertices (optimisation round of 2026-12-21).

michi: "optimise the whole map ... make it less heavy", without a visible loss near the roads. The census of the level
says where the weight is: the terrain skin is 26 of the 62 M triangles in memory, but what the game DRAWS round a car on
a road is mostly far away: the second level of the carriageways (1.0 M triangles of 3.9 M, drawn from 700 m to 3 km), the
backdrop (0.76 M, always drawn as one object), the second level of the buildings (0.36 M) and the coarsest level of the
skin (0.29 M). This step works on the compiled shapes (.cdae) of a built level:

- weld: vertices that are the same bit for bit (position, normal, uv, colour) become one (the backdrop stored each of
  its vertices twice, the skin 11 %). Lossless.
- SKIN: the three drawn levels of the terrain skin are simplified with quadrics that count the normal, the uv and the
  colour as well as the position (meshoptimizer): SKIN_NEAR within NEAR_KEEP m of anything paved, SKIN_FAR elsewhere.
  Every vertex on an open edge (the tile borders, the foot along the road) stays, and so do the fringe bands (a cut-out
  overlay a few cm over the rock) with the rock under them. A hard limit: every vertex taken out is measured to the new
  surface, and so is the new surface to the terrain under it; where it is off by more than GUARD times the error or
  dips into the terrain, the place is locked and the tile done again.
- BACKDROP: simplified with an error that grows with the distance from the map (never over BACK_PX pixels), then cut
  into tiles round the map, one TSStatic each: the game leaves out the ones behind the camera.
- FAR: a new coarsest level for the big tiles that were drawn with their second one to 3 km (carriageways, buildings)
  and a far level for the ones that had a single one (rivers, railway, pavements). The levels already there keep
  their meshes and their sizes: nothing changes nearer than the new switch. The far level is simplified on its
  positions (a corner takes the uv, colour and normal of the wall it belongs to). The carriageways lose their skirts there
  (vertical faces under the edge of the asphalt, less than SKIRT_H high) and are lifted ROAD_LIFT m, so the terrain does
  not come through.
- left alone: the WEAR of the asphalt (its layers lie 2 mm apart; the smallest error tried moved them by 6 mm at p99 and
  let 7 % of the surface change places with another layer), the groups made of separate quads (case_auto, facade and
  roof relief, vines, house details: nothing to merge at 5 cm), the walls (4 % at 1 cm; a far level of 10 cm lost whole
  thin walls).

A shape is written only when it saves enough (MIN_GAIN) or gets a new level. Needs `pip install meshoptimizer libigl`
(numpy, scipy). Idempotent: art/perf_models.txt marks a level that had it and the step does nothing there.
Alone: python perf_models.py LEVELROOT [REPORT.json]
"""
import ctypes, json, os, re, sys, time, uuid
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import cdae
import lite
import tilepool
from config import LEVEL_NAME, TER_X0, TER_Y0, TER_SIZE, TER_SQUARE

PIX_K = 1000.0               # px of 1 m at 1 m (optimize_level.PIX_K)
MARK = "art/perf_models.txt"
MIN_GAIN = 0.03              # a shape whose vertices and triangles both shrink by less is left as it is
ABSOLUTE = 4                 # meshoptimizer's option: the error in metres (never its PRUNE: whole walls went)

SKIN = r"terrain_skin/skin_[^/]*[0-9]\.cdae$"
FRINGE = "mp_steep_fringe_"
NEAR_KEEP = 10.0             # m from paved ground: SKIN_NEAR
SKIN_NEAR = 0.01             # m, error of the finest level near a road
SKIN_FAR = 0.03              # m, elsewhere
SKIN_MID = 0.08              # m, the second level (drawn from 300 m)
SKIN_LOW = 0.25              # m, the third level (from 850 m)
# the weight of the normal and the colour, per level: the change that counts as much as the error. meshoptimizer averages
# over the area, so they are far under what is seen (measured with 0.004, 0.002: 3 degrees and 6 of 255 at p99)
SKIN_ATTR = ((0.004, 0.002), (0.004, 0.002), (0.03, 0.015))
GUARD = 2.0                  # a removed vertex may end up this many errors off the new surface, never more
DIP = 0.0                    # m, the new skin may not lie lower than this over the terrain where the old one did not
RETRY = 4                    # rounds of the guard; a tile that still fails keeps its old mesh

BACKDROP = r"backdrop/backdrop\.cdae$"
BACK_ERR = [(0.0, 0.5), (1000.0, 1.2), (3000.0, 3.0), (7000.0, 6.0)]     # (m from the map's edge, error m)
BACK_ATTR = (0.05, 0.002)    # weights of the normal and the colour, as SKIN_ATTR
BACK_COLOUR = 24             # of 255, hard limit of the colour (the shores: land streaked the lake without it)
BACK_KEEP = 60.0             # m from the map's edge: as it is (it meets the terrain)

BACK_PX = 1.5                # px, hard limit seen from the map's edge (BACK_VIEW m nearer the middle)
BACK_VIEW = 100.0

RIVER = r"water/river_m3_[^/]*[0-9]\.cdae$"
RIVER_NEAR = 0.005           # m, error of the finest level of the rivers
# regex -> (distance m of the switch to the new level, error m, skirts off, lift m, flat: far_flat instead of far_level)
ROAD_LIFT = 0.10
FAR = [(r"roads/road_m3_[^/]*[0-9]\.cdae$", 1000.0, 0.20, True, ROAD_LIFT, False),
       (r"buildings/bld_[^/]*[0-9]\.cdae$", 1200.0, 0.50, False, 0.0, False),
       (RIVER, 700.0, 0.08, False, 0.0, False),
       (r"railway/rail_[^/]*[0-9]\.cdae$", 700.0, 0.15, False, 0.0, True),
       # (lifted as the carriageways: they lie beside and over them between 1000 m and their end at 1200 m)
       (r"roads/sidewalks_[^/]*[0-9]\.cdae$", 600.0, 0.06, False, ROAD_LIFT, False)]
FAR_GAIN = 0.25              # a new level must have this much fewer triangles than the one before it
SKIRT_NZ, SKIRT_H = 0.3, 0.8

NEAR_R = None                # raster of the paved ground, dilated by NEAR_KEEP


# --- meshoptimizer ----------------------------------------------------------------------------------------------------
_F = None


def _simplify_fn():
    """meshopt_simplifyWithAttributes of the library in the Python package (whose own wrapper of it passes the error as
    a Python float, which ctypes refuses)."""
    global _F
    if _F is None:
        from meshoptimizer._loader import lib
        z, v = ctypes.c_size_t, ctypes.c_void_p
        _F = lib.meshopt_simplifyWithAttributes
        _F.restype = z
        _F.argtypes = [v, v, z, v, z, z, v, z, v, z, v, z, ctypes.c_float, ctypes.c_uint, v]
    return _F


def simplify(P, T, attrs, err, lock, options=ABSOLUTE):
    """Triangles of the mesh (P, T) after edge collapses of at most about `err` m (quadrics; attrs: (n, k) already in
    metres of error). Vertices are never moved: the result indexes the same P. Vertices with one position and several
    numbers are a seam, which stays one."""
    if not len(T):
        return T
    Q = np.ascontiguousarray((P - P.mean(0)).astype(np.float32))
    scale = float(np.ptp(Q, axis=0).max())            # meshopt works in units of the mesh's extent
    A = attrs - attrs.mean(0) if attrs is not None else np.zeros((len(P), 1))
    A = np.ascontiguousarray(A.astype(np.float32))
    W = np.full(A.shape[1], 1.0 / max(scale, 1e-6), np.float32)
    I = np.ascontiguousarray(T.astype(np.uint32)).ravel()
    out = np.zeros(len(I), np.uint32)
    lk = np.ascontiguousarray(lock.astype(np.uint8))
    n = _simplify_fn()(out.ctypes.data, I.ctypes.data, len(I), Q.ctypes.data, len(Q), 12, A.ctypes.data,
                       4 * A.shape[1], W.ctypes.data, A.shape[1], lk.ctypes.data, 0, err, options, None)
    return out[:n].reshape(-1, 3).astype(np.int64)


def levels(d):
    """lite.levels with the triangles counter-clockwise from outside, as cdae.encode_details wants them: the shape
    stores them the other way round, and lite.levels hands them out as stored (encoded again like that, every face
    would look inwards and vanish)."""
    return [(s, P, T[:, ::-1], *rest) for s, P, T, *rest in lite.levels(d)]


# --- meshes -----------------------------------------------------------------------------------------------------------
def rows(a):
    """First index and inverse of the unique rows of a float32 array (bit for bit; -0 is 0)."""
    a = np.ascontiguousarray(a.astype(np.float32) + np.float32(0.0))
    v = a.view(np.dtype((np.void, a.shape[1] * 4))).ravel()
    _, first, inv = np.unique(v, return_index=True, return_inverse=True)
    return first, inv.ravel()


def weld(P, T, TM, N, U, C, split_materials=True):
    """The mesh with its identical vertices made one: (P, T, vertex materials, N, U, C). A vertex of two materials is
    two vertices (split_materials), so that the border of the materials is a seam for the simplifier."""
    nm = int(TM.max()) + 1
    key = T.ravel() * nm + (np.repeat(TM, 3) if split_materials else 0)
    uq, inv = np.unique(key, return_inverse=True)
    vi, vm = uq // nm, uq % nm
    cols = [P[vi], N[vi], U[vi], vm[:, None]] + ([C[vi]] if C is not None else [])
    first, inv2 = rows(np.column_stack(cols))
    s = vi[first]
    return P[s], inv2[inv].reshape(-1, 3), vm[first], N[s], U[s], None if C is None else C[s]


def pos_ids(P):
    return np.unique(np.round(P * 1000).astype(np.int64), axis=0, return_inverse=True)[1].ravel()


def open_edges(P, T, pid=None):
    """(n,) bool: the vertices on an open edge of the surface (by position, so a seam is not one)."""
    pid = pos_ids(P) if pid is None else pid
    return lite.boundary_vertices(pid[T], int(pid.max()) + 1)[pid]


def metres_per_uv(P, T, U, VM):
    """(n,) metres of surface per unit of uv, the median of each material."""
    a = np.linalg.norm(P[T[:, 1]] - P[T[:, 0]], axis=1)
    b = np.linalg.norm(U[T[:, 1]] - U[T[:, 0]], axis=1)
    out, m = np.ones(len(P)), VM[T[:, 0]]
    for k in np.unique(m):
        s = (m == k) & (b > 1e-6)
        if s.any():
            out[VM == k] = np.median(a[s] / b[s])
    return out


def attributes(P, T, VM, N, U, C, err, dn, duv, dc):
    """The attributes in metres of error: a normal off by dn, a colour off by dc (0-1) or a texture that slides by
    err / duv metres count as much as a surface off by err."""
    A = [N * (err / dn), U * metres_per_uv(P, T, U, VM)[:, None] * duv]
    if C is not None:
        A.append(C[:, :3] / 255.0 * (err / dc))
    return np.concatenate(A, 1)


def level(size, P, T, TM, N, U, C):
    """One detail level for cdae.encode_details (uvs back in the Collada convention)."""
    used, inv = np.unique(T, return_inverse=True)
    return (size, dict(positions=P[used], tris=inv.reshape(-1, 3), tri_materials=TM, normals=N[used],
                       uvs=np.stack([U[used, 0], np.float32(1.0) - U[used, 1]], 1),
                       colors=None if C is None else C[used]))


def rejoin(size, P, T, VM, N, U, C):
    """level() of a mesh split by materials, its vertices welded again across them."""
    TM = VM[T[:, 0]]
    P, T, _, N, U, C = weld(P, T, TM, N, U, C, split_materials=False)
    return level(size, P, T, TM, N, U, C)


def surface_distance(Q, P, T):
    import igl
    d = igl.point_mesh_squared_distance(np.ascontiguousarray(Q, np.float64), np.ascontiguousarray(P, np.float64),
                                        np.ascontiguousarray(T, np.int64))[0]
    return np.sqrt(d)


def surface_change(Q, CQ, P, T, C):
    """The distance of the points Q from the mesh, and the largest channel's difference between their colours CQ and
    the mesh's at its nearest point."""
    import igl
    d2, f, c = igl.point_mesh_squared_distance(np.ascontiguousarray(Q, np.float64), np.ascontiguousarray(P, np.float64),
                                              np.ascontiguousarray(T, np.int64))
    t = T[np.asarray(f).ravel()]
    a, e1, e2 = P[t[:, 0]], P[t[:, 1]] - P[t[:, 0]], P[t[:, 2]] - P[t[:, 0]]
    d = np.asarray(c) - a
    A11, A12, A22 = (e1 * e1).sum(1), (e1 * e2).sum(1), (e2 * e2).sum(1)
    det = np.maximum(A11 * A22 - A12 ** 2, 1e-12)
    b1, b2 = (d * e1).sum(1), (d * e2).sum(1)
    v, w = (A22 * b1 - A12 * b2) / det, (A11 * b2 - A12 * b1) / det
    K = np.stack([1 - v - w, v, w], 1)
    return np.sqrt(d2), np.abs((C[t][:, :, :3] * K[:, :, None]).sum(1) - CQ[:, :3]).max(1)


# points of a triangle (barycentric) where the skin is held against the terrain
AT = np.array([[1, 1, 1], [4, 1, 1], [1, 4, 1], [1, 1, 4], [1, 1, 0], [0, 1, 1], [1, 0, 1]], np.float64)
AT /= AT.sum(1, keepdims=True)


def points_on(P, T):
    return np.einsum("kj,tjc->tkc", AT, P[T]).reshape(-1, 3)


def rel_height(Q, pos):
    W = Q + pos
    return W[:, 2] - lite.terrain_at(W[:, 0], W[:, 1])


# --- the groups -------------------------------------------------------------------------------------------------------
def near_paved(W):
    ix = np.clip(((W[:, 0] - TER_X0) / lite.GRID).astype(np.int64), 0, NEAR_R.shape[1] - 1)
    iy = np.clip(((W[:, 1] - TER_Y0) / lite.GRID).astype(np.int64), 0, NEAR_R.shape[0] - 1)
    return NEAR_R[iy, ix]


def skin_level(L, k, mats, pos):
    """A drawn level of the skin simplified; None: it stays as it is."""
    from scipy.spatial import cKDTree
    size, P0, T0, TM0, N0, U0, C0 = L
    P, T, VM, N, U, C = weld(P0, T0, TM0, N0, U0, C0)
    pid = pos_ids(P)
    lock = open_edges(P, T, pid)
    fr = np.array([m.startswith(FRINGE) for m in mats])[VM]
    if fr.any():        # the fringe and the ground under it
        d = cKDTree(P[fr]).query(P[~fr], distance_upper_bound=0.6)[0]
        lock[fr] = True
        lock[np.flatnonzero(~fr)[np.isfinite(d)]] = True
    near = near_paved(P + pos) if k == 0 else np.zeros(len(P), bool)
    err = (SKIN_FAR, SKIN_MID, SKIN_LOW)[min(k, 2)]
    dn, dc = SKIN_ATTR[min(k, 2)]
    lim = np.where(near, SKIN_NEAR, err) * GUARD
    A = attributes(P, T, VM, N, U, C, err, dn, 1.0, dc)
    A0 = attributes(P, T, VM, N, U, C, SKIN_NEAR, dn, 1.0, dc) if k == 0 else None
    dips0 = None
    for _ in range(RETRY):
        Tn = T
        if k == 0:
            Tn = simplify(P, Tn, A0, SKIN_NEAR, lock)
        Tn = simplify(P, Tn, A, err, lock | near)
        if len(Tn) > (1 - MIN_GAIN) * len(T):
            return None
        used = np.zeros(len(P), bool)
        used[Tn.ravel()] = True
        gone = np.flatnonzero(~used)
        d = surface_distance(P[gone], P, Tn)
        bad = P[gone[d > lim[gone]]]
        Q = points_on(P, Tn)
        dip = Q[rel_height(Q, pos) < DIP]
        if len(dip):    # not where the old skin was in the terrain already
            if dips0 is None:
                Q0 = points_on(P, T)
                Q0 = np.concatenate([Q0, P])
                Q0 = Q0[rel_height(Q0, pos) < DIP]
                dips0 = cKDTree(Q0) if len(Q0) else False
            if dips0:
                dip = dip[~np.isfinite(dips0.query(dip, distance_upper_bound=0.5)[0])]
        if not len(bad) and not len(dip):
            return rejoin(size, P, Tn, VM, N, U, C), dict(limit=float(d.max()) if len(d) else 0.0)
        tree = cKDTree(np.concatenate([bad, dip]))
        lock = lock | np.isfinite(tree.query(P, distance_upper_bound=2.5 * (1 + k))[0])
    return None


def far_level(L, size, err, skirts, lift):
    """A coarse level made of `L`, simplified on its positions: a corner takes the vertex (uv, normal, colour) of the
    wall whose normal is nearest to the new face's, the face's own normal where none is near."""
    _, P0, T0, TM0, N0, U0, C0 = L
    if skirts:
        n = lite.face_normals(P0, T0)
        z = P0[T0][:, :, 2]
        keep = ~((np.abs(n[:, 2]) < SKIRT_NZ) & (np.ptp(z, axis=1) <= SKIRT_H))
        if keep.any():
            T0, TM0 = T0[keep], TM0[keep]
    P, T, VM, N, U, C = weld(P0, T0, TM0, N0, U0, C0)
    # one vertex per position, material and colour
    cq = (C[:, :3] >> 4).astype(np.int64) if C is not None else np.zeros((len(P), 3), np.int64)
    key = np.column_stack([np.round(P * 1000).astype(np.int64), VM, cq])
    _, first, g = np.unique(key, axis=0, return_index=True, return_inverse=True)
    g = g.ravel()
    Pg, Mg = P[first], VM[first]
    Tg = g[T]
    ok = (Tg[:, 0] != Tg[:, 1]) & (Tg[:, 1] != Tg[:, 2]) & (Tg[:, 0] != Tg[:, 2])
    Tg = Tg[ok]
    if not len(Tg):
        return None
    A = C[first][:, :3] / 255.0 * (err / 0.12) if C is not None else None
    Tn = simplify(Pg, Tg, A, err, border_lock(Pg, Tg), ABSOLUTE)
    if not len(Tn):
        return None
    TM = Mg[Tn[:, 0]]
    # the wedge of every corner
    order = np.argsort(g, kind="stable")
    cnt = np.bincount(g, minlength=len(Pg))
    start = np.concatenate([[0], np.cumsum(cnt)[:-1]])
    fn = np.repeat(lite.face_normals(Pg, Tn), 3, axis=0)
    c = Tn.ravel()
    rep = np.repeat(np.arange(len(c)), cnt[c])
    off = np.arange(len(rep)) - np.repeat(np.cumsum(cnt[c]) - cnt[c], cnt[c])
    w = order[start[c][rep] + off]
    dot = (N[w] * fn[rep]).sum(1)
    o = np.lexsort((w, -dot, rep))
    best = o[np.concatenate([[True], rep[o][1:] != rep[o][:-1]])]
    wi, wd = w[best], dot[best]
    Nn = np.where((wd > 0.8)[:, None], N[wi], fn)
    Pn = Pg[c] + [0, 0, lift]
    P2, T2, _, N2, U2, C2 = weld(Pn, np.arange(len(c)).reshape(-1, 3), TM, Nn, U[wi], None if C is None else C[wi],
                                 split_materials=False)
    return level(size, P2, T2, TM, N2, U2, C2)


def far_flat(L, size, err):
    """A coarse level of a mesh made of flat walls with hard edges (every wall has vertices of its own, so no edge can
    be collapsed without tearing the seam): simplified as one skin of positions; then every new triangle takes the
    material, the colour and the plane of uv of the old face it lies on, and its own normal."""
    import igl
    _, P0, T0, TM0, N0, U0, C0 = L
    g = pos_ids(P0)
    _, first = np.unique(g, return_index=True)
    Pg, Tg = P0[first], g[T0]
    ok = (Tg[:, 0] != Tg[:, 1]) & (Tg[:, 1] != Tg[:, 2]) & (Tg[:, 0] != Tg[:, 2])
    Tg, T0, TM0 = Tg[ok], np.ascontiguousarray(T0[ok]), TM0[ok]
    if not len(Tg):
        return None
    Tn = simplify(Pg, Tg, None, err, border_lock(Pg, Tg), ABSOLUTE)
    fn = lite.face_normals(Pg, Tn)
    good = np.linalg.norm(fn, axis=1) > 0.5
    Tn, fn = Tn[good], fn[good]
    if not len(Tn):
        return None
    # the old face under the middle of the new one, seen from outside (the soffit of a roof is not its top)
    old_n = lite.face_normals(P0, T0)
    mid = Pg[Tn].mean(1)
    f = np.asarray(igl.point_mesh_squared_distance(mid + fn * 0.3 * err, np.ascontiguousarray(P0), T0)[1]).ravel()
    away = (old_n[f] * fn).sum(1) < 0.3
    if away.any():
        # none of the faces that look elsewhere: the nearest of its own side
        axis = np.argmax(np.abs(fn[away]), 1) * 2 + (np.take_along_axis(fn[away], np.argmax(np.abs(fn[away]), 1)[:, None],
                                                                        1)[:, 0] > 0)
        idx = np.flatnonzero(away)
        for a in np.unique(axis):
            side = np.flatnonzero(old_n[:, a // 2] * (1 if a % 2 else -1) > 0.4)
            if len(side):
                q = idx[axis == a]
                f[q] = side[np.asarray(igl.point_mesh_squared_distance(mid[q], np.ascontiguousarray(P0),
                                                                       T0[side])[1]).ravel()]
    # uv: the old face's plane of uv, at the new corners (kept to the face's own uv range, one repeat over)
    a, b, c = (P0[T0[f, k]] for k in range(3))
    e1, e2 = b - a, c - a
    A11, A12, A22 = (e1 * e1).sum(1), (e1 * e2).sum(1), (e2 * e2).sum(1)
    det = A11 * A22 - A12 ** 2
    det = np.where(det > 1e-9, det, np.inf)
    d = Pg[Tn] - a[:, None]
    b1, b2 = (d * e1[:, None]).sum(2), (d * e2[:, None]).sum(2)
    v = (A22[:, None] * b1 - A12[:, None] * b2) / det[:, None]
    w = (A11[:, None] * b2 - A12[:, None] * b1) / det[:, None]
    uv = [U0[T0[f, k]].astype(np.float64) for k in range(3)]
    U = uv[0][:, None] + v[:, :, None] * (uv[1] - uv[0])[:, None] + w[:, :, None] * (uv[2] - uv[0])[:, None]
    C = None if C0 is None else np.repeat(C0[T0[f]].astype(np.float64).mean(1).round().astype(np.uint8), 3, axis=0)
    P2, T2, _, N2, U2, C2 = weld(Pg[Tn.ravel()], np.arange(3 * len(Tn)).reshape(-1, 3), TM0[f], np.repeat(fn, 3, axis=0),
                                 U.reshape(-1, 2), C, split_materials=False)
    return level(size, P2, T2, TM0[f], N2, U2, C2)


def river_near(L):
    """The finest level of a river: a surface nearly flat, its flat reaches cut into 1 m squares."""
    P, T, VM, N, U, C = weld(*L[1:])
    Tn = simplify(P, T, attributes(P, T, VM, N, U, C, RIVER_NEAR, 0.004, 1.0, 0.002), RIVER_NEAR, open_edges(P, T))
    return rejoin(L[0], P, Tn, VM, N, U, C) if len(Tn) < (1 - MIN_GAIN) * len(T) else None


def rel_is(rel, rx):
    return re.match(rx, rel) is not None


def border_lock(P, T):
    """Nothing is locked on a far level but the vertices on the box of the tile, where the next one begins."""
    lo, hi = P[:, :2].min(0), P[:, :2].max(0)
    return ((np.abs(P[:, :2] - lo) < 0.02) | (np.abs(P[:, :2] - hi) < 0.02)).any(1)


def counts(lv):
    return [[round(float(s), 1), int(len(T)), int(len(P))] for s, P, T, *_ in lv]


def process(args):
    """One shape. -> (path, statistics)."""
    path, rel, pos = args
    d = cdae.read(path)
    mats = [m["name"] for m in d["materials"]]
    lv = levels(d)
    if not lv:
        return path, None
    st = {"group": group(rel), "before": counts(lv), "bytes_before": os.path.getsize(path)}
    out, changed = [], False
    if re.match(SKIN, rel):
        for k, L in enumerate(lv):
            r = skin_level(L, k, mats, pos)
            if r is None:
                P, T, _, N, U, C = weld(*L[1:], split_materials=False)
                changed |= len(P) < (1 - MIN_GAIN) * len(L[1])
                out.append(level(L[0], P, T, L[3], N, U, C))
            else:
                changed = True
                out.append(r[0])
    else:
        rule = next(f for f in FAR if re.match(f[0], rel))
        out = [level(*L) for L in lv]
        if rel_is(rel, RIVER):
            new = river_near(lv[0])
            if new is not None:
                out[0], changed = new, True
        size = d["radius"] * PIX_K / rule[1]
        last = lv[-1]
        # (the switch lies between the old end of the shape and its switch to the second level)
        if len(lv) <= 2 and last[0] * 1.1 < size and (len(lv) == 1 or size < lv[0][0] * 0.95):
            far = far_flat(last, last[0], rule[2]) if rule[5] else far_level(last, last[0], *rule[2:5])
            if far is not None and len(far[1]["tris"]) <= (1 - FAR_GAIN) * len(last[2]):
                # the level that was the last is drawn down to the switch, the new one to the old end
                out[-1] = (float(round(size)), out[-1][1])
                out.append(far)
                changed = True
    if not changed:
        return path, None
    data = cdae.encode_details(out, mats, object_name=d["names"][0], smallest=d["smallestVisibleSize"])
    lite.write(path, data)
    st["after"] = [[round(float(s), 1), int(len(m["tris"])), int(len(m["positions"]))] for s, m in out]
    st["bytes_after"] = len(data)
    return path, st


def group(rel):
    return re.sub(r"[-+_]?[-+]?\d.*", "", rel)


# --- the backdrop -----------------------------------------------------------------------------------------------------
def backdrop(path):
    """The backdrop simplified and cut into tiles: ([(name, bytes)], statistics)."""
    d = cdae.read(path)
    mats = [m["name"] for m in d["materials"]]
    lv = levels(d)
    size, P0, T0, TM0, N0, U0, C0 = lv[0]
    P, T, VM, N, U, C = weld(P0, T0, TM0, N0, U0, C0)
    lo = np.array([TER_X0, TER_Y0])
    hi = lo + (TER_SIZE - 1) * TER_SQUARE
    out = np.maximum(np.maximum(lo - P[:, :2], P[:, :2] - hi), 0)
    r = np.hypot(out[:, 0], out[:, 1])
    lock = open_edges(P, T) | (r < BACK_KEEP)
    from scipy.spatial import cKDTree
    rings = [(r0, err, attributes(P, T, VM, N, U, C, err, BACK_ATTR[0], 1.0, BACK_ATTR[1])) for r0, err in BACK_ERR]
    for _ in range(14):
        Tn = T
        for r0, err, A in rings:
            Tn = simplify(P, Tn, A, err, lock | (r < r0))
        used = np.zeros(len(P), bool)
        used[Tn.ravel()] = True
        e, dc = surface_change(P[~used], C[~used].astype(np.float64), P, Tn, C.astype(np.float64))
        px = e / (r[~used] + BACK_VIEW) * PIX_K
        bad, stain = P[~used][px > BACK_PX], dc > BACK_COLOUR
        if not len(bad) and not stain.any():
            break
        lock[np.flatnonzero(~used)[stain]] = True
        if len(bad):
            lock |= np.isfinite(cKDTree(bad).query(P, distance_upper_bound=150.0)[0])
    st = {"group": "backdrop", "before": counts(lv), "bytes_before": os.path.getsize(path),
          "after": [[size, int(len(Tn)), int(used.sum())]], "error_m": pct(e), "error_px": pct(px),
          "error_colour": pct(dc)}
    c = P[Tn].mean(1)[:, :2]
    third = np.where(c < lo, 0, np.where(c > hi, 2, 1))
    tiles = []
    for ty in range(3):
        for tx in range(3):
            s = (third[:, 0] == tx) & (third[:, 1] == ty)
            if s.any():
                tiles.append((f"backdrop_t{ty}{tx}", cdae.encode_details(
                    [rejoin(size, P, Tn[s], VM, N, U, C)], mats, object_name=d["names"][0], smallest=size)))
    st["bytes_after"] = sum(len(b) for _, b in tiles)
    st["tiles"] = len(tiles)
    return tiles, st


def pct(e):
    return {} if not len(e) else {"p50": round(float(np.percentile(e, 50)), 4), "p99": round(float(np.percentile(e, 99)), 4),
                                  "max": round(float(e.max()), 4)}


# --- the step ---------------------------------------------------------------------------------------------------------
def _init(h, near):
    global NEAR_R
    lite.H, NEAR_R = h, near


def models_step(root, report=None, workers=None):
    workers = workers or tilepool.workers()
    t0 = time.time()
    lv = os.path.join(root, "levels", LEVEL_NAME)
    if os.path.exists(f"{lv}/{MARK}"):
        print("perf_models: this level had the step already")
        return {}
    if os.path.exists(f"{lv}/{MARK}.part"):
        raise SystemExit("perf_models: a run stopped half way on this level: start again from a clean copy")
    lite.write(f"{lv}/{MARK}.part", b"")
    files = lite.items_files(lv)
    objs = {f: [json.loads(l) for l in open(f) if l.strip()] for f in files}
    statics = [o for f in files for o in objs[f] if o.get("class") == "TSStatic"]
    where = {}
    for o in statics:
        r = lite.rel_shape(o)
        if r:
            where.setdefault(r, []).append(o)
    keep0, lite.ROAD_KEEP = lite.ROAD_KEEP, NEAR_KEEP
    near = lite.paved_raster(lv, statics)[0]
    lite.ROAD_KEEP = keep0
    h, _ = lite.read_terrain(lv)
    print(f"perf_models: terrain and paved raster ({time.time() - t0:.0f} s)", flush=True)
    jobs = []
    for r in sorted(where):
        p = f"{lv}/art/shapes/{r}"
        if not r.endswith(".cdae") or not os.path.exists(p):
            continue
        if re.match(SKIN, r) and len(where[r]) > 1:
            continue        # the terrain under a shape used twice is not one
        if re.match(SKIN, r) or any(re.match(f[0], r) for f in FAR):
            jobs.append((p, r, np.asarray(where[r][0].get("position", [0, 0, 0]), np.float64)))
    stats, n = {}, 0

    def add(st):
        s = stats.setdefault(st["group"], {"shapes": 0, "bytes_before": 0, "bytes_after": 0, "before": [], "after": []})
        s["shapes"] += 1
        for w in ("before", "after"):
            s[f"bytes_{w}"] += st[f"bytes_{w}"]
            for k, (_, t, v) in enumerate(st[w]):
                while len(s[w]) <= k:
                    s[w].append([0, 0])
                s[w][k][0] += t
                s[w][k][1] += v
        for k in ("error_m", "error_px", "error_colour", "tiles"):
            if k in st:
                s[k] = st[k]
    with ProcessPoolExecutor(workers, initializer=_init, initargs=(h, near)) as ex:
        # the backdrop beside the shapes, first: one mesh, a third of the step
        backs = {r: ex.submit(backdrop, f"{lv}/art/shapes/{r}") for r in where
                 if re.match(BACKDROP, r) and len(where[r]) == 1}
        for path, st in ex.map(process, jobs, chunksize=4):
            n += 1
            if st:
                add(st)
            if n % 200 == 0:
                print(f"perf_models: {n}/{len(jobs)} shapes ({time.time() - t0:.0f} s)", flush=True)

    # the backdrop, and its TSStatics
    for f in files:
        new = []
        for o in objs[f]:
            r = lite.rel_shape(o) if o.get("class") == "TSStatic" else None
            if not r or not re.match(BACKDROP, r) or len(where[r]) != 1:
                new.append(o)
                continue
            path = f"{lv}/art/shapes/{r}"
            tiles, st = backs[r].result()
            add(st)
            for name, data in tiles:
                lite.write(f"{os.path.dirname(path)}/{name}.cdae", data)
                c = dict(o, shapeName=f"{os.path.dirname(o['shapeName'])}/{name}.cdae")
                c["persistentId"] = str(uuid.uuid5(uuid.NAMESPACE_URL, c["shapeName"]))
                c.pop("name", None)
                new.append(c)
            os.remove(path)
        if len(new) != len(objs[f]):
            lite.write(f, "".join(json.dumps(o, separators=(",", ":")) + "\n" for o in new).encode())
    stats["seconds"] = round(time.time() - t0)
    lite.write(f"{lv}/{MARK}", json.dumps(stats).encode())
    os.remove(f"{lv}/{MARK}.part")
    if report:
        lite.write(report, json.dumps(stats, indent=1).encode())
    for g, s in stats.items():
        print("perf_models:", g, s, flush=True)
    return stats


if __name__ == "__main__":
    models_step(sys.argv[1], report=sys.argv[2] if len(sys.argv) > 2 else None,
                workers=int(os.environ.get("PATCH_WORKERS", "2")))
