"""v3.6: no step between two pieces of road (the second half of road_humps, on its welded mesh of the top faces).

michi, 2026-12-22 and 2026-12-24: "ci sono poligoni sulla Magliasina dopo Pura sulla strada, tipo triangoli". At
(-694, 936) two pieces of the Cantonale overlap for 25 m. One leans to the left, the other to the right: where the first ends
the lane drops by 0.35 m within a metre, and what is left of the second stands as a narrow strip along both edges, 0.4 m
over the road on one side and under it on the other. road_seams makes a ramp of the steps up to 0.30 m and leaves the higher
ones, as another level; road_humps finds single wrong vertices, and here both pieces are right by themselves.

1. A step: the rim of a piece of carriageway has another piece BESIDE it, STEP m higher or lower. Steps that touch are judged
   together: one that grows to more than STEP[1] is a road at another level (a ramp that leaves, a road by a wall) and stays.
2. The vertices round a step (the further, the higher it is) get new heights, all in one system of equations: the pieces
   meet without a step and with one slope (TIE), the surface bends as little as it can (a plate), and every vertex stays as near to
   its old height as that allows, by its area. So a narrow strip goes to the road, not the road to the strip, and a drop
   within a metre becomes a slope of SPREAD m."""
import numpy as np
from scipy.sparse import coo_matrix, csr_matrix, diags
from scipy.sparse.csgraph import connected_components
from scipy.sparse.linalg import spsolve
from scipy.spatial import cKDTree
from level_shapes import FaceIndex, on_faces

BESIDE = 0.12          # m beyond the rim: the other piece is looked for there
STEP = (0.03, 0.70)    # m: the steps between two pieces of one road
LEVELS = 1.5           # m: so far up and down the other piece is looked for
EVERY = 0.25           # m between the samples of a rim
TOUCH = 0.6            # m: steps this near are one
SPREAD, PER_M = (2.5, 8.0), 16.0   # m round a step whose vertices move: so many for each m of step, within these
PLATE = 3.0            # m: a bend in the surface goes over about so much, round a step ...
TOOTH = 0.08           # change of slope over an edge of a carriageway: a tooth, if a ridge and a valley meet there ...
TEETH = 2.0            # ... and the vertices within so many m of it move
FINE = 1.5             # m: PLATE there
SOFT, PASSES = 0.15, 6 # m: a vertex further from the plate than this holds little to its height (so many passes), ...
MOST, ROUND = 0.5, 7.0 # ... if at least this share of the road within so many m of it stays: a hole, a strip
LEAST = 1e-3
FAR = (0.6, 2.2)       # m: a vertex that would have to move further is part of another level: it stays, ...
NEAR, LARGE = 8.0, 0.25    # ... (the first within so many m of another level or of a step higher than this, ...
ON_GROUND, OUTSIDE = 0.5, (1.1, 1.6)   # ... and at a rim with the terrain so near its height, so many m outside, ...
WILD = 1.0             # ... and no face near it steeper than this), ...
KERB = 0.12            # ... or, at a pavement, further than this, ...
SHARP = 0.15           # ... and so does a place where a crease sharper than this would come or grow, ...
STEEPER = 0.1          # ... or a face would be so much steeper than every face there was, ...
KEPT = 4.0             # ... with the surface within so many m of it
ROUNDS = 4
THIN = 0.05            # m: a face counts as at least so wide (the slope of a sliver is noise)
TIE = 30.0             # weight of the pieces' meeting
ABOVE = 0.005          # m: the piece that was higher stays so much higher (where they overlap, no flicker)
BLOCK = 256.0          # m


def outward(M, E, f):
    """The directions (n, 2) out of the surface at the edges E of its rim, whose faces are f."""
    d = M.V[E[:, 1], :2] - M.V[E[:, 0], :2]
    out = np.stack([d[:, 1], -d[:, 0]], 1) / np.maximum(np.hypot(*d.T), 1e-9)[:, None]
    out[((M.V[M.F[f], :2].mean(1) - M.V[E[:, 0], :2]) * out).sum(1) > 0] *= -1
    return out


def samples(M, z):
    """Points every EVERY m on the rims of the carriageways with another top face beside them: the edge of the mesh, the place on it,
    the face beside, the weights of its corners, how far the rim is over it, and the points (x, y, z)."""
    k = np.flatnonzero(M.road[M.rim_face])
    E, f = M.rim_edges[k], M.rim_face[k]
    a, d = M.V[E[:, 0], :2], M.V[E[:, 1], :2] - M.V[E[:, 0], :2]
    out = outward(M, E, f)
    c = np.maximum(1, np.ceil(np.hypot(*d.T) / EVERY)).astype(np.int64)
    e = np.repeat(np.arange(len(E)), c)
    u = (np.arange(c.sum()) - np.repeat(np.cumsum(c) - c, c) + 0.5) / c[e]
    P = np.c_[a[e] + d[e] * u[:, None], z[E[e, 0]] * (1 - u) + z[E[e, 1]] * u]
    Q = np.c_[P[:, :2] + out[e] * BESIDE, P[:, 2]]
    roads = np.flatnonzero(M.road)
    T = M.V[M.F[roads]]
    T[:, :, 2] = z[M.F[roads]]
    idx = FaceIndex(T, 32.0)
    face, W, over = np.full(len(Q), -1, np.int64), np.zeros((len(Q), 3)), np.zeros(len(Q))
    b = np.floor(Q[:, :2] / BLOCK).astype(np.int64)
    o = np.lexsort((b[:, 1], b[:, 0]))
    cut = np.flatnonzero(np.r_[True, (b[o][1:] != b[o][:-1]).any(1), True]) if len(o) else np.zeros(1, np.int64)
    for i, j in zip(cut[:-1], cut[1:]):
        q = o[i:j]
        near = idx.near(Q[q].min(0) - 1, Q[q].max(0) + 1)
        t, w, d = on_faces(Q[q], T[near], -LEVELS, LEVELS, 0.002)
        g = t >= 0
        face[q[g]], W[q[g]], over[q[g]] = roads[near[t[g]]], w[g], d[g]
    g = face >= 0
    return E[e[g]], u[g], f[e[g]], face[g], W[g], over[g], P[g]


def bends(M, k):
    """For the inner edges k: the four vertices (its two ends, those opposite), the factors that make of their heights the change of
    slope at right angles to the edge (more than 0: a valley, less: a ridge), and how wide the two faces are there."""
    i, j = M.E[k].T
    opp = [M.F[M.EF[k, s]].sum(1) - i - j for s in (0, 1)]
    a, d, ln = M.V[i, :2], M.V[j, :2] - M.V[i, :2], np.maximum(M.len[k], 1e-6)
    coef, h = np.zeros((len(k), 4)), np.zeros((len(k), 2))
    for s in (0, 1):
        p = M.V[opp[s], :2] - a
        t = (p * d).sum(1) / ln ** 2
        h[:, s] = np.maximum(np.abs(p[:, 0] * d[:, 1] - p[:, 1] * d[:, 0]) / ln, THIN)
        coef[:, 0] -= (1 - t) / h[:, s]
        coef[:, 1] -= t / h[:, s]
        coef[:, 2 + s] += 1 / h[:, s]
    return np.stack([i, j, *opp], 1), coef, h


def teeth(M, z, c):
    """The inner edges of the carriageways where a ridge and a valley sharper than TOOTH (c: the creases) meet at a corner. One line
    where the whole road bends is no tooth."""
    k = np.flatnonzero((c > TOOTH / 2) & M.road[M.EF].all(1))
    ids, coef, _ = bends(M, k)
    up = (coef * z[ids]).sum(1) > 0
    at = np.zeros((2, len(z)), bool)
    for s, m in enumerate((up, ~up)):
        at[s, M.E[k[m]].ravel()] = True
    return k[(c[k] > TOOTH) & (at[0] & at[1])[M.E[k]].any(1)]


def beside(M, z, T, lo, hi):
    """Which vertices of the rim have a face of T (k, 3, 3) within BESIDE m of them, over which they are lo..hi m."""
    r = np.flatnonzero(M.rim)
    out = np.zeros(len(z), bool)
    if not len(T):
        return out
    idx = FaceIndex(T, 32.0)
    for q in np.array_split(r[np.lexsort((np.floor(M.V[r, 1] / BLOCK), np.floor(M.V[r, 0] / BLOCK)))], max(1, len(r) // 5000)):
        for a in np.linspace(0, 2 * np.pi, 8, endpoint=False):
            p = np.c_[M.V[q, :2] + BESIDE * np.array([np.cos(a), np.sin(a)]), z[q]]
            near = idx.near(p.min(0) - 1, p.max(0) + 1)
            if len(near):
                out[q[on_faces(p, T[near], lo, hi, 0.0)[0] >= 0]] = True
    return out


def close(M, z, pavements=np.zeros((0, 3, 3)), ground=None, log=print):
    """dz (n,): how far every vertex of the mesh M (heights z) moves so that no step and no teeth are left, and figures. The rim stays
    at the pavements' faces (k, 3, 3) that it meets; ground(x, y): the height of the terrain."""
    E, u, fa, fb, W, gap, P = S = samples(M, z)
    st = np.flatnonzero(np.abs(gap) > STEP[0])
    dz, rep = np.zeros(len(z)), {"steps_m": round(len(st) * EVERY, 1), "places": 0, "closed": 0, "moved": 0, "max": 0.0}
    pr = cKDTree(P[st] * [1, 1, 0.5]).query_pairs(TOUCH, output_type="ndarray") if len(st) else np.zeros((0, 2), int)
    n, lab = connected_components(coo_matrix((np.ones(len(pr), bool), (pr[:, 0], pr[:, 1])), shape=(len(st),) * 2), directed=False)
    big = np.zeros(n)
    np.maximum.at(big, lab, np.abs(gap[st]))
    good = big <= STEP[1]
    rep["places"], rep["closed"] = int(n), int(good.sum())
    st, lab = st[good[lab]], lab[good[lab]]
    c = M.creases(z) * M.wide
    tooth = teeth(M, z, c)
    rep["teeth_m"] = round(float(M.len[tooth].sum()), 1)
    # the vertices that may move, and over how much the surface bends there
    tree = cKDTree(np.c_[M.V[:, :2], z * 2.0])
    plate, free = np.full(len(z), FINE), np.zeros(len(z), bool)
    mid = (M.V[M.E[tooth, 0], :2] + M.V[M.E[tooth, 1], :2]) / 2
    for Q, r, wide in ((np.c_[mid, z[M.E[tooth]].mean(1) * 2.0], np.full(len(tooth), TEETH), FINE),
                       (P[st] * [1, 1, 2.0], np.clip(big[lab] * PER_M, *SPREAD), PLATE)):
        for q in np.array_split(np.arange(len(Q)), max(1, len(Q) // 20000)):
            for v in tree.query_ball_point(Q[q], r[q]):
                free[v], plate[v] = True, wide
    # the steepest broad face round every vertex, as it is
    broad = np.flatnonzero(M.A > 0.1)
    most = np.zeros(len(z))
    np.maximum.at(most, M.F[broad].ravel(), np.repeat(np.linalg.norm(M.gradients(z, broad), axis=1), 3))
    # a road at another level stays as it is, and so does what would have to move too far or would leave a new step
    high = P[np.setdiff1d(np.flatnonzero(np.abs(gap) > STEP[0]), st)]
    most_far = np.full(len(z), FAR[1])
    for Q in (high, P[st[big[lab] > LARGE]]):
        for q in np.array_split(np.arange(len(Q)), max(1, len(Q) // 20000)):
            for v in tree.query_ball_point(Q[q] * [1, 1, 2.0], NEAR):
                most_far[v] = FAR[0]
    kerb = beside(M, z, pavements, -0.3, 0.05)
    if ground is not None:                              # a rim that lies on the ground does not leave it far
        r = np.flatnonzero(M.rim & free)
        out = outward(M, M.rim_edges, M.rim_face)
        out = np.stack([np.bincount(M.rim_edges.ravel(), np.repeat(out[:, i], 2), len(z)) for i in (0, 1)], 1)[r]
        out /= np.maximum(np.hypot(*out.T), 1e-9)[:, None]
        h = np.stack([np.abs(ground(*(M.V[r, :2] + out * d).T) - z[r]) for d in OUTSIDE])
        wild = np.zeros(len(z), bool)                   # (but a face no road has is a fault, whatever lies outside)
        for v in tree.query_ball_point(tree.data[(most > WILD) & M.rim & free], 2 * TEETH):
            wild[v] = True
        most_far[r[(h < ON_GROUND).any(0) & ~wild[r]]] = FAR[0]
    v = np.flatnonzero(free)
    W2 = np.c_[M.V[:, :2], z * 0.5]
    near = cKDTree(W2[v]).sparse_distance_matrix(cKDTree(W2), ROUND, output_type="coo_matrix")
    near = csr_matrix((np.ones(near.nnz, np.float32), (v[near.row], near.col)), shape=(len(z),) * 2)
    for k in range(ROUNDS):
        for q in np.array_split(np.arange(len(high)), max(1, len(high) // 20000)):
            for v in tree.query_ball_point(high[q] * [1, 1, 2.0], KEPT):
                free[v] = False
        dz, hold = np.zeros(len(z)), 1.0
        if not free.any():
            break
        for _ in range(PASSES):                         # what lies far from the bent plate (a hole, a strip) loses its hold on it
            dz = solve(M, z, free, plate, hold, S, st)
            loose = np.maximum(1 / (1 + (dz / SOFT) ** 2) ** 2, LEAST)
            v = np.flatnonzero(free)
            alone = (near[v] @ (M.share * loose)) > MOST * (near[v] @ M.share)      # (most of the road round it stays)
            hold = np.ones(len(z))
            hold[v[alone]] = loose[v[alone]]
        g = after(M, z + dz, S)
        worse = np.abs(g) > np.maximum(np.abs(gap) + 0.01, STEP[0])
        far = np.flatnonzero(np.abs(dz) > np.where(kerb, KERB, most_far))
        bent = M.E[M.creases(z + dz) * M.wide > np.maximum(c, SHARP) + 0.05].ravel()
        steep = M.F[broad[np.linalg.norm(M.gradients(z + dz, broad), axis=1) > most[M.F[broad]].max(1) + STEEPER]].ravel()
        far = np.unique(np.r_[far, bent, steep])
        high = np.concatenate([P[worse], np.c_[M.V[far, :2], z[far]]])
        if not len(high):
            break
        if k == ROUNDS - 1:                             # still not right: the whole piece of the surface stays
            i, j = np.concatenate([M.E, np.stack([E[:, 0], M.F[fb, 0]], 1)]).T
            m = free[i] & free[j]
            _, lab = connected_components(coo_matrix((np.ones(m.sum(), bool), (i[m], j[m])), shape=(len(z),) * 2), directed=False)
            bad = np.unique(np.r_[lab[far], lab[E[worse]].ravel(), lab[M.F[fb[worse]]].ravel()])
            dz[np.isin(lab, bad)] = 0.0
    dz[np.abs(dz) < 0.002] = 0.0
    rep.update(moved=int((dz != 0).sum()), max=round(float(np.abs(dz).max()), 2), rounds=k + 1,
               left_m=round(float((np.abs(after(M, z + dz, S)) > STEP[0]).sum() * EVERY), 1),
               teeth_left_m=round(float(M.len[teeth(M, z + dz, M.creases(z + dz) * M.wide)].sum()), 1))
    log("road_humps: steps between two pieces and teeth:", rep, flush=True)
    return dz, rep


def after(M, z, S):
    """How far the rim is over the piece beside it at the samples S, with the heights z."""
    E, u, _, fb, W, _, _ = S
    return z[E[:, 0]] * (1 - u) + z[E[:, 1]] * u - (z[M.F[fb]] * W).sum(1)


def solve(M, z, free, plate, hold, S, st):
    """dz (n,) of the vertices free: the pieces meet at the samples st of S, and the surface bends little (over plate m);
    hold: how much a vertex holds to its old height."""
    E, u, fa, fb, W, gap, P = S
    dz = np.zeros(len(z))
    num = np.full(len(z), -1, np.int64)
    num[free] = np.arange(free.sum())
    R, C, X, rhs, rows = [], [], [], [], 0

    def add(ids, coef, w, right=None):
        """Rows: sum(coef * z[ids]) = right, with the weight w."""
        nonlocal rows
        k = (num[ids] >= 0).any(1)
        ids, coef, w = ids[k], coef[k] * w[k][:, None], w[k]
        b = (right[k] if right is not None else 0.0) * w - np.where(num[ids] < 0, coef * z[ids], 0).sum(1)
        i = np.repeat(np.arange(len(ids)), ids.shape[1]).reshape(ids.shape) + rows
        m = num[ids] >= 0
        R.append(i[m])
        C.append(num[ids][m])
        X.append(coef[m])
        rhs.append(b)
        rows += len(ids)
    # the plate: over every inner edge the slope at right angles to it changes as little as possible
    k = np.flatnonzero(free[M.F[M.EF[:, 0]]].any(1) | free[M.F[M.EF[:, 1]]].any(1))
    ids, coef, h = bends(M, k)
    add(ids, coef, np.sqrt(np.maximum(M.len[k], 1e-6) / (h.sum(1) / 3)))
    # the pieces meet: at one height (what lay flush stays as it was), and with one slope across the seam
    keep = np.abs(gap) <= STEP[0]
    keep[st] = True
    keep &= free[E].any(1) | free[M.F[fb]].any(1)
    e, v, g = E[keep], u[keep], gap[keep]
    fine = np.abs(g) <= STEP[0]
    add(np.concatenate([e, M.F[fb[keep]]], 1), np.concatenate([np.stack([1 - v, v], 1), -W[keep]], 1),
        np.full(len(e), TIE * EVERY ** 0.5), np.where(fine, g, np.sign(g) * ABOVE))
    d = M.V[e[:, 1], :2] - M.V[e[:, 0], :2]
    q = np.stack([d[:, 1], -d[:, 0]], 1) / np.maximum(np.hypot(*d.T), 1e-9)[:, None]
    slope, wide = [], []
    for f in (fa[keep], fb[keep]):
        t = M.V[M.F[f], :2]
        x, y = t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]
        det = x[:, 0] * y[:, 1] - x[:, 1] * y[:, 0]
        c1, c2 = (q[:, 0] * y[:, 1] - q[:, 1] * y[:, 0]) / det, (q[:, 1] * x[:, 0] - q[:, 0] * x[:, 1]) / det
        ext = np.ptp(((t - t[:, :1]) * q[:, None]).sum(2), axis=1)
        s = np.minimum(ext / THIN, 1.0)
        slope.append(np.stack([-c1 - c2, c1, c2], 1) * s[:, None])
        wide.append(np.maximum(ext, THIN))
    add(np.concatenate([M.F[fa[keep]], M.F[fb[keep]]], 1), np.concatenate([slope[0], -slope[1]], 1),
        np.sqrt(EVERY / ((wide[0] + wide[1]) / 3)))
    # and all stay near where they were
    v = np.flatnonzero(free)
    add(v[:, None], np.ones((len(v), 1)), np.sqrt(np.maximum(M.share[v], 1e-3) * (hold[v] if np.ndim(hold) else hold)) / plate[v] ** 2, z[v])
    A = coo_matrix((np.concatenate(X), (np.concatenate(R), np.concatenate(C))), shape=(rows, len(v))).tocsr()
    N = (A.T @ A + diags(np.full(len(v), 1e-9))).tocsc()
    dz[v] = spsolve(N, A.T @ np.concatenate(rhs)) - z[v]
    return dz
