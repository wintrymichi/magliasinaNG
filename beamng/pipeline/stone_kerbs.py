"""Granite kerb stones and an asphalt of their own for the pavements of the Ticino zones (2026-12-31, michi: "puoi fare qualcosa
anche per i marciapiedi? perche' fanno un po' schifo ora").

sidewalks.py gave the pavements a height: a top in the road's asphalt and a flat upright band round it, 12 cm high, in small pieces, each
of which begins its picture anew. So a pavement looked like a piece of road with a grey line. Here, on the finished level:
- along every carriageway the edge becomes a kerb stone as in Ticino: STONE m of granite on top, level with the pavement, a rounded
  edge of EDGE m, the face down to the road, stones of 1 m with joints that go on round the bends (kerb_textures.py);
- the pavement ends at the stone: its vertices near the edge move inwards (squeezed), so no face is cut and the outline of
  the pavement stays where the survey has it. Where a pavement is too narrow the stone gets narrower;
- the other edges (yards, gardens, walls) keep their plain face, in one piece where it was in many;
- the vertices that lie on a straight edge go (collapse()): fewer triangles in the tops, to pay for the stones;
- the asphalt is that of a pavement: finer and darker than the road's.
Heights, lowered kerbs, what stands on the pavements, the places made by hand (groups of their own) stay as they are.

Two levels of detail: the stone up to NEAR m, beyond it a plain face and top in the same pictures.

A finish step for the Ticino zones, on .cdae shapes: it runs on a finished zone too (swap_buildings.py). A level that has the
stones is left alone.
    python stone_kerbs.py <folder that holds levels/> [report.json]
"""
import json
import os
import sys
import time

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

import bng
import kerb_textures as kt
import low_kerbs as lk
from config import LEVEL_NAME
from level_shapes import LevelShapes, Terrain, mended, on_faces, write_files
from road_mesh import TriSurface

GROUP = "roads/sidewalks"
TOP, KERB = "mp_sidewalk", "mp_sidewalk_kerb"               # what sidewalks.py made
WALK, STONE = "mp_walk_asphalt", "mp_kerb_stone"
ROADS = ("roads/surfaces", "roads/roundabouts")
CARRIAGE = ("mp_road_asphalt", "mp_road_asphalt_fresh", "mp_road_sett", "mp_road_cobble")
PAVED = CARRIAGE + ("mp_hard_asphalt", "mp_yard_asphalt", "mp_hard_sett", "mp_hard_cobble", "mp_path_paved", "mp_path_sett", "mp_path_cobble", "mp_piazza")
WIDTH = kt.TOP_M + 0.012          # m: the top of the stone with the half of the rounded edge that lies on it
EDGE = 0.02                       # m of the rounded edge, inwards and downwards
SQUEEZE = 0.45                    # m from the edge: the vertices of the pavement up to here move inwards
WELD = 0.004                      # m
PROBE = (0.12, 0.3)               # m beyond the edge: what lies there
UNDER = -0.10, 0.45               # m the edge may lie over the road beside it
SHORT = 1.2                       # m: a shorter run of another kind between two alike becomes like them
STRAIGHT = 0.004, 0.005           # m sideways, m in height: a vertex this near the line of its neighbours goes ...
LONGEST = 8.0                     # ... up to edges this long
BEND = 0.75                       # cosine between two edges: a sharper corner has two normals
HUMP = 0.7                        # m of earth over the new top of a low wall that goes
NEAR = 90.0                       # m: beyond it no rounded edge


def cross2(a, b):
    return a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]


def area2(P, F):
    return cross2(P[F[:, 1], :2] - P[F[:, 0], :2], P[F[:, 2], :2] - P[F[:, 0], :2])


def weld(P, r=WELD):
    """(number of its place for every point, the places)."""
    p = cKDTree(P).query_pairs(r, output_type="ndarray")
    n, lab = connected_components(coo_matrix((np.ones(len(p), bool), (p[:, 0], p[:, 1])), shape=(len(P),) * 2), directed=False)
    first = np.full(n, len(P))
    np.minimum.at(first, lab, np.arange(len(P)))
    return lab, P[first].copy()


def rim(F, n):
    """The open edges of the faces F: (a, b) with the face on the left, and its face."""
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    f = np.tile(np.arange(len(F)), 3)
    k = np.sort(e, 1)
    _, first, cnt = np.unique(k[:, 0] * n + k[:, 1], return_index=True, return_counts=True)
    i = first[cnt == 1]
    return e[i], f[i]


def feet(P, E, K):
    """The height of the foot of the kerb face under both ends of every edge E (nan: no face there). K: faces of the kerbs (k, 3, 3)."""
    out = np.full((len(E), 2), np.nan)
    if not len(K):
        return out
    mid = K.mean(1)
    n = np.cross(K[:, 1] - K[:, 0], K[:, 2] - K[:, 0])
    n = n[:, :2] / np.maximum(np.linalg.norm(n[:, :2], axis=1), 1e-9)[:, None]
    lo = K[:, :, 2].min(1)
    c = K[np.arange(len(K))[:, None], np.argsort(K[:, :, 2], 1)]                   # corners from the lowest up
    a, b = P[E[:, 0]], P[E[:, 1]]
    d = b[:, :2] - a[:, :2]
    ln = np.maximum(np.linalg.norm(d, axis=1), 1e-9)
    out_n = np.c_[d[:, 1], -d[:, 0]] / ln[:, None]
    # the faces lie on the edge in plan: look at the nearest ones to the edge's middle
    dist, i = cKDTree(mid[:, :2]).query((a[:, :2] + b[:, :2]) / 2, k=min(8, len(K)))
    dist, i = dist.reshape(len(E), -1), i.reshape(len(E), -1)
    ok = dist < ln[:, None] * 0.5 + 0.02
    ok &= np.abs((n[i] * out_n[:, None]).sum(-1)) > 0.98
    ok &= np.abs(((mid[i][..., :2] - a[:, None, :2]) * out_n[:, None]).sum(-1)) < 0.01
    top = c[i][:, :, 2, 2]
    zm = np.maximum(a[:, 2], b[:, 2])[:, None]
    ok &= (np.abs(top - zm) < 0.03 + 0.2 * ln[:, None]) & (lo[i] < zm - 0.003)
    for s, q in enumerate((a, b)):
        near = np.linalg.norm(c[i][:, :, :2, :2] - q[:, None, None, :2], axis=-1) < 0.012
        z = np.where(ok[..., None] & near, c[i][:, :, :2, 2], np.inf)
        z = np.where(z < q[:, None, None, 2] - 0.003, z, np.inf).min((1, 2))
        out[:, s] = np.where(np.isfinite(z), z, np.nan)
    one = np.isfinite(out).any(1)
    for s in (0, 1):                                              # one foot found: as deep at the other end
        k = one & np.isnan(out[:, s])
        out[k, s] = P[E[k, s], 2] - (P[E[k, 1 - s], 2] - out[k, 1 - s])
    return out


def beside(P, E, road):
    """Which edges have a carriageway beside them."""
    a, b = P[E[:, 0]], P[E[:, 1]]
    d = b[:, :2] - a[:, :2]
    ln = np.maximum(np.linalg.norm(d, axis=1), 1e-9)
    n = np.c_[d[:, 1], -d[:, 0]] / ln[:, None]
    hit = np.zeros(len(E), bool)
    for f in (0.3, 0.7):
        for o in PROBE:
            q = a + f * (b - a)
            q[:, :2] += o * n
            hit |= on_faces(q, road, *UNDER)[0] >= 0
    return hit


def chains(E):
    """The edges in runs: [(edges in order, closed)]. At a vertex with more than one way on the run ends."""
    nxt, cnt_in, cnt_out = {}, {}, {}
    for i, (a, b) in enumerate(E.tolist()):
        cnt_out[a] = cnt_out.get(a, 0) + 1
        cnt_in[b] = cnt_in.get(b, 0) + 1
        nxt[a] = i
    through = lambda v: cnt_in.get(v) == 1 and cnt_out.get(v) == 1
    done, out = np.zeros(len(E), bool), []
    starts = [i for i in range(len(E)) if not through(int(E[i, 0]))]
    for i in starts + list(range(len(E))):
        if done[i]:
            continue
        run, j = [], i
        while not done[j]:
            done[j] = True
            run.append(j)
            v = int(E[j, 1])
            if not through(v):
                break
            j = nxt[v]
        out.append((np.array(run), bool(E[run[-1], 1] == E[run[0], 0])))
    return out


def smooth(kind, ln, runs):
    """Short runs of one kind between two of the other take the kind of their neighbours."""
    kind = kind.copy()
    for run, closed in runs:
        k = kind[run]
        if k.all() or not k.any():
            continue
        r = np.roll(np.arange(len(run)), -int(np.flatnonzero(k != np.roll(k, 1))[0])) if closed else np.arange(len(run))
        for want in (True, False):                               # first the gaps in the stones, then lone stones
            k = kind[run[r]]
            cut = np.r_[0, np.flatnonzero(np.diff(k.astype(int))) + 1, len(k)]
            for j, (a, b) in enumerate(zip(cut[:-1], cut[1:])):
                inside = closed or 0 < j < len(cut) - 2
                if k[a] != want and inside and ln[run[r[a:b]]].sum() < SHORT:
                    kind[run[r[a:b]]] = want
    return kind


def collapse(P, F, kind, E, foot_of):
    """Vertices on a straight edge go: a vertex of the rim between two edges of the same kind, on the line between its neighbours, moves
    onto one of them. The new faces."""
    F = F.copy()
    n = len(P)
    prv, nxt, k_in, k_out = (np.full(n, -1) for _ in range(4))
    deg_in, deg_out = np.bincount(E[:, 1], minlength=n), np.bincount(E[:, 0], minlength=n)
    nxt[E[:, 0]], prv[E[:, 1]] = E[:, 1], E[:, 0]
    k_out[E[:, 0]], k_in[E[:, 1]] = kind, kind
    ok = (deg_in == 1) & (deg_out == 1) & (k_in == k_out)
    fan = [[] for _ in range(n)]
    for i, t in enumerate(F.tolist()):
        for v in t:
            fan[v].append(i)
    alive = np.ones(len(F), bool)
    Q, foot = P.tolist(), foot_of.tolist()
    gone = 0
    F_ = F.tolist()

    def flat(v, a, b):
        ax, ay, az = Q[a]
        dx, dy, dz = Q[b][0] - ax, Q[b][1] - ay, Q[b][2] - az
        ln = (dx * dx + dy * dy) ** 0.5
        if ln > LONGEST or ln < 1e-6:
            return False
        vx, vy, vz = Q[v][0] - ax, Q[v][1] - ay, Q[v][2] - az
        t = (vx * dx + vy * dy) / (ln * ln)
        if not 0 < t < 1 or abs(vx * dy - vy * dx) / ln > STRAIGHT[0] or abs(vz - t * dz) > STRAIGHT[1]:
            return False
        fa, fv, fb = foot[a], foot[v], foot[b]
        if fa != fa or fv != fv or fb != fb:                       # without a face: all three
            return fa != fa and fv != fv and fb != fb
        return abs(fv - fa - t * (fb - fa)) < 4 * STRAIGHT[1]
    skipped = {}
    for v in np.flatnonzero(ok).tolist():
        a, b = int(prv[v]), int(nxt[v])
        if a == b or not flat(v, a, b):
            continue
        # the vertices taken out before must stay near the line, too
        if any(not flat(w, a, b) for w in skipped.get((a, v), []) + skipped.get((v, b), [])):
            continue
        for to in (a, b):
            good, dead = True, []
            for i in fan[v]:
                t = F_[i]
                if to in t:
                    dead.append(i)
                    continue
                p = [Q[to] if w == v else Q[w] for w in t]
                ar = (p[1][0] - p[0][0]) * (p[2][1] - p[0][1]) - (p[1][1] - p[0][1]) * (p[2][0] - p[0][0])
                side = max((p[j][0] - p[j - 1][0]) ** 2 + (p[j][1] - p[j - 1][1]) ** 2 for j in range(3))
                if ar < 2e-4 or ar < 0.02 * side:
                    good = False
                    break
            if good and len(dead) == 1:
                break
        else:
            continue
        for i in fan[v]:
            if i in dead:
                alive[i] = False
                for w in F_[i]:
                    if w != v:
                        fan[w].remove(i)
            else:
                F_[i] = [to if w == v else w for w in F_[i]]
                fan[to].append(i)
        fan[v] = []
        nxt[a], prv[b] = b, a
        skipped[(a, b)] = skipped.pop((a, v), []) + [v] + skipped.pop((v, b), [])
        gone += 1
    return np.array(F_, np.int64).reshape(-1, 3)[alive], alive, gone


WALLED = ("buildings", "buildings/case_auto", "walls")      # groups whose upright faces end a pavement
AT_WALL = 0.3                     # m from the edge to such a face
TURN = 15.0                       # degrees: the joints of the pavement's picture lie square to its kerb, to so much
PATCH = 20.0                      # m2 that lie one way at least


def walled(P, E, L):
    """Which of the edges E have a house front or a wall right behind them, that stands on beside and over the pavement."""
    hit = np.zeros(len(E), bool)
    if not len(E):
        return hit
    a, b = P[E[:, 0]], P[E[:, 1]]
    S = np.concatenate([a + f * (b - a) for f in (0.2, 0.5, 0.8)])
    n = np.maximum(np.ceil(np.linalg.norm((b - a)[:, :2], axis=1)), 1).astype(int)
    r = np.repeat(np.arange(len(E)), n)
    f = (np.arange(len(r)) - np.repeat(np.cumsum(n) - n, n) + 0.5) / n[r]
    near, lo, hi = cKDTree((a[r] + f[:, None] * (b - a)[r])[:, :2]), S.min(0), S.max(0)
    faces = [np.zeros((0, 4, 2))]
    for s in L.shapes:
        if s.group not in WALLED:
            continue
        q = L.bounds(s)
        if q is None or (q[0][:2] > hi[:2] + 1).any() or (q[1][:2] < lo[:2] - 1).any():
            continue
        for _, t in L.tris(s):
            m = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
            t = t[(np.abs(m[:, 2]) < 0.2 * np.linalg.norm(m, axis=1)) & (np.ptp(t[:, :, 2], axis=1) > 0.4)]
            if not len(t):
                continue
            d = np.stack([np.linalg.norm((t[:, i] - t[:, j])[:, :2], axis=1) for i, j in ((0, 1), (1, 2), (2, 0))], 1)
            k, i = np.arange(len(t)), d.argmax(1)                 # its line on the map
            p0, p1 = t[k, i, :2], t[k, (i + 1) % 3, :2]
            far = near.query((p0 + p1) / 2, distance_upper_bound=float(d.max()) / 2 + 1.5)[0]
            ok = far < d.max(1) / 2 + 1.5
            faces.append(np.stack([p0[ok], p1[ok], np.c_[t[ok][:, :, 2].min(1), t[ok][:, :, 2].max(1)], np.zeros((int(ok.sum()), 2))], 1))
    W = np.concatenate(faces)
    if not len(W):
        return hit
    n = np.maximum(np.ceil(np.linalg.norm(W[:, 1] - W[:, 0], axis=1) / 0.2), 1).astype(int) + 1
    r = np.repeat(np.arange(len(W)), n)
    f = (np.arange(len(r)) - np.repeat(np.cumsum(n) - n, n)) / (n[r] - 1)
    d, i = cKDTree(W[r, 0] + f[:, None] * (W[r, 1] - W[r, 0])).query(S[:, :2], k=16, distance_upper_bound=AT_WALL)
    z = np.r_[W[r, 2], [[np.nan, np.nan]]][np.minimum(i, len(r))]
    ok = (z[..., 0] < S[:, None, 2] + 0.45) & (z[..., 1] > S[:, None, 2] + 0.45)
    # the triangles over one place together: the lower half and the upper half of a front
    return ok.any(1).reshape(3, -1).sum(0) >= 2


def turns(P, F, E, stone):
    """Which way the pavement runs at every face: the direction of the kerb near it, in steps of TURN degrees (radians)."""
    if not stone.any():
        return np.zeros(len(F))
    a, b = P[E[stone, 0], :2], P[E[stone, 1], :2]
    ln = np.linalg.norm(b - a, axis=1)
    n = np.maximum(np.ceil(ln), 1).astype(int)
    r = np.repeat(np.arange(len(a)), n)
    f = (np.arange(len(r)) - np.repeat(np.cumsum(n) - n, n) + 0.5) / n[r]
    z = np.exp(4j * np.arctan2(*(b - a)[r].T[::-1]))              # square to the kerb or along it is one
    d, i = cKDTree(a[r] + f[:, None] * (b - a)[r]).query(P[F].mean(1)[:, :2], k=min(40, len(r)))
    d, i = d.reshape(len(F), -1), i.reshape(len(F), -1)
    t = np.angle((z[i] / (1 + d)).sum(1)) / 4
    # along the kerb and not across: the nearest piece decides
    t0 = np.arctan2(*(b - a)[r[i[:, 0]]].T[::-1])
    t += np.round((t0 - t) / (np.pi / 2)) * (np.pi / 2)
    k = np.round(t / np.radians(TURN)).astype(int) % int(round(180 / TURN))
    # a patch smaller than PATCH goes with the neighbour it shares the longest border with
    e = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1)
    f = np.tile(np.arange(len(F)), 3)
    o = np.lexsort((e[:, 1], e[:, 0]))
    e, f = e[o], f[o]
    two = np.flatnonzero((e[1:] == e[:-1]).all(1))
    x, y, ln = f[two], f[two + 1], np.linalg.norm((P[e[two, 0]] - P[e[two, 1]])[:, :2], axis=1)
    A = area2(P, F) / 2
    for _ in range(12):
        same = k[x] == k[y]
        n, lab = connected_components(coo_matrix((np.ones(int(same.sum()), bool), (x[same], y[same])), shape=(len(F),) * 2), directed=False)
        small = np.bincount(lab, A, n) < PATCH
        a, b = np.r_[lab[x[~same]], lab[y[~same]]], np.r_[lab[y[~same]], lab[x[~same]]]
        w = np.tile(ln[~same], 2)
        size = np.bincount(lab, A, n)
        go = small[a] & ((size[b] > size[a]) | (size[b] == size[a]) & (b > a))             # never two that change places
        if not go.any():
            break
        pair, i = np.unique(a[go] * n + b[go], return_inverse=True)
        w = np.bincount(i, w[go])
        o = np.lexsort((w, pair // n))
        last = np.r_[pair[o][1:] // n != pair[o][:-1] // n, True]
        kind = np.zeros(n, int)
        kind[lab] = k
        to = kind.copy()
        to[pair[o][last] // n] = kind[pair[o][last] % n]
        k = to[lab]
    return k * np.radians(TURN)


def inset(P, F, E, width, plain=None):
    """Where every vertex goes so that a band along the edges E is free, as wide as `width` says for each: (n, 2) displacement. plain: the edges without
    stones; where the band along a wall ends among them it keeps its width up to its last corner and runs out on the next edge."""
    n = len(P)
    D = np.zeros((n, 2))
    stone = width > 0
    if not stone.any():
        return D
    d = P[E[:, 1], :2] - P[E[:, 0], :2]
    ln = np.maximum(np.linalg.norm(d, axis=1), 1e-9)
    inw = np.c_[-d[:, 1], d[:, 0]] / ln[:, None]
    # on the rim: the corner of the two edges moved in by their widths
    e_in, e_out = np.full(n, -1), np.full(n, -1)
    e_in[E[:, 1]], e_out[E[:, 0]] = np.arange(len(E)), np.arange(len(E))
    on = np.unique(E)
    i, j = e_in[on], e_out[on]
    ok = (i >= 0) & (j >= 0)
    on, i, j = on[ok], i[ok], j[ok]
    wi, wj = width[i], width[j]
    a, b = inw[i], inw[j]
    det = cross2(a, b)
    x = np.stack([wi * b[:, 1] - wj * a[:, 1], a[:, 0] * wj - b[:, 0] * wi], 1) / np.where(np.abs(det) > 0.25, det, 1)[:, None]
    m = a + b
    m /= np.maximum((m * m).sum(1), 0.3)[:, None] / 2
    w = np.minimum(wi, wj)                                          # nearly straight: both or none
    if plain is not None:
        w = np.where(plain[i] & plain[j], np.maximum(wi, wj), w)
    along = w[:, None] * m
    x = np.where((np.abs(det) > 0.25)[:, None], x, along)
    size = np.linalg.norm(x, axis=1)
    x *= np.minimum(1, 2.2 * np.maximum(wi, wj) / np.maximum(size, 1e-9))[:, None]
    D[on] = x
    # inside: less the further from the edge
    free = np.ones(n, bool)
    free[E] = False
    v = np.flatnonzero(free)
    s = np.flatnonzero(stone)
    m = np.maximum(np.ceil(ln[s] / 0.1), 1).astype(int)
    r = np.repeat(s, m)
    f = (np.arange(len(r)) - np.repeat(np.cumsum(m) - m, m) + 0.5) / np.repeat(m, m)
    S = P[E[r, 0]] + f[:, None] * (P[E[r, 1]] - P[E[r, 0]])
    dist, q = cKDTree(S * [1, 1, 0.5]).query(P[v] * [1, 1, 0.5], distance_upper_bound=SQUEEZE + 0.1)
    k = np.isfinite(dist)
    v, e = v[k], r[q[k]]
    h = ((P[v, :2] - P[E[e, 0], :2]) * inw[e]).sum(1)
    k = (h > 0) & (h < SQUEEZE)
    D[v[k]] = inw[e[k]] * (width[e[k]] * (1 - h[k] / SQUEEZE))[:, None]
    # no face may turn over or shrink to nothing: its corners move less
    a0 = area2(P, F)
    w = np.ones(n)
    Q = P.copy()
    for turn in range(14):
        Q[:, :2] = P[:, :2] + D * w[:, None]
        bad = area2(Q, F) < np.minimum(0.12 * a0, 0.004)
        if not bad.any():
            break
        c = np.unique(F[bad])
        w[c] = np.where(w[c] < 0.1, 0, w[c] * 0.7) if turn < 12 else 0
    return D * w[:, None]


class Soup:
    """Vertices, faces and materials that become one level of a shape."""

    def __init__(self):
        self.p, self.n, self.u, self.t, self.m, self.count = [], [], [], [], [], 0

    def add(self, mat, P, N, U, T):
        if len(T):
            self.p.append(P), self.n.append(N), self.u.append(U)
            self.t.append(T + self.count), self.m.append(np.full(len(T), mat))
            self.count += len(P)

    def quads(self, mat, P, N, U):
        """P (k, 4, 3): corners counter-clockwise."""
        T = (np.arange(len(P)) * 4)[:, None, None] + np.array([[0, 1, 2], [0, 2, 3]])
        self.add(mat, P.reshape(-1, 3), N.reshape(-1, 3), U.reshape(-1, 2), T.reshape(-1, 3))

    def arrays(self, origin):
        P, N, U = np.concatenate(self.p) - origin, np.concatenate(self.n), np.concatenate(self.u)
        T = np.concatenate(self.t)
        key = np.c_[np.round(P * 1000), np.round(N * 50), np.round(U * 500)].astype(np.int64)
        _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
        T = inv.ravel()[T]
        ok = (T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 0] != T[:, 2])
        return dict(positions=P[first], normals=N[first], uvs=U[first], tris=T[ok], tri_materials=np.concatenate(self.m)[ok])


def vertex_normals(P, F):
    n = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    N = np.zeros_like(P)
    for i in range(3):
        np.add.at(N, F[:, i], n)
    return N / np.maximum(np.linalg.norm(N, axis=1), 1e-12)[:, None]


def materials():
    d = f"/levels/{LEVEL_NAME}/art/shapes/roads/"
    return [bng.material(STONE, d + "t_kerb_stone_b.color.png", d + "t_kerb_stone_nm.normal.png", d + "t_kerb_stone_r.data.png",
                         ground_type="CONCRETE"),
            bng.material(WALK, d + "t_walk_b.color.png", d + "t_walk_nm.normal.png", d + "t_walk_r.data.png", d + "t_walk_ao.data.png",
                         ground_type="ASPHALT")]


def build(tops, kerbs, road, L=None):
    """The new pavements out of the tops (k, 3, 3), the faces of their kerbs and the carriageways: a dict of what draw() needs."""
    lab, P = weld(tops.reshape(-1, 3))
    F = lab.reshape(-1, 3)
    src = np.arange(len(F))
    good = area2(P, F) > 1e-7
    F, src = F[good], src[good]
    _, first = np.unique(np.sort(F, 1), axis=0, return_index=True)      # a face twice
    F, src = F[np.sort(first)], src[np.sort(first)]
    E, _ = rim(F, len(P))
    ln = np.linalg.norm(P[E[:, 1], :2] - P[E[:, 0], :2], axis=1)
    foot = feet(P, E, kerbs)
    stone = beside(P, E, road)
    stone = smooth(stone, ln, chains(E))
    fv = np.full(len(P), np.nan)                                  # the foot under a vertex: the lower of its two edges
    for s in (0, 1):
        k = np.isfinite(foot[:, s])
        cur = fv[E[k, s]]
        fv[E[k, s]] = np.fmin(cur, foot[k, s])
    before = len(E)
    F, alive, gone = collapse(P, F, stone.astype(int), E, fv)
    src = src[alive]
    kinds = {(int(a), int(b)): bool(s) for (a, b), s in zip(E, stone)}
    out_kind = np.full(len(P), -1)
    out_kind[E[:, 0]] = stone
    E, face = rim(F, len(P))
    stone = np.array([kinds.get((int(a), int(b)), bool(out_kind[a] == 1)) for a, b in E], bool).reshape(-1)
    wall = np.zeros(len(E), bool)
    if L is not None:
        wall[~stone] = walled(P, E[~stone], L)
    width = np.where(stone, WIDTH, np.where(wall, kt.GUTTER_M, 0.0))
    D = inset(P, F, E, width, ~stone)
    # the height of the pavement where a vertex goes: on its old faces
    Q = P.copy()
    mv = np.flatnonzero(np.linalg.norm(D, axis=1) > 1e-6)
    Q[mv, :2] += D[mv]
    if len(mv):
        f, _, over = on_faces(Q[mv], P[F], -0.15, 0.15)
        k = f >= 0
        Q[mv[k], 2] -= over[k]
    return dict(P=P, Q=Q, F=F, src=src, E=E, face=face, stone=stone, wall=wall, turn=turns(P, F, E, stone), foot=fv, edges=(before, len(E)), gone=gone)


def corners(P, E, runs):
    """The outward normals at both ends of every edge: smooth round a bend, sharp at a corner; u along the runs, the
    lengths, and which ends are the end of a run."""
    d = P[E[:, 1], :2] - P[E[:, 0], :2]
    ln = np.maximum(np.linalg.norm(d, axis=1), 1e-9)
    n = np.c_[d[:, 1], -d[:, 0]] / ln[:, None]
    na, nb, u, ends = n.copy(), n.copy(), np.zeros(len(E)), np.zeros((len(E), 2), bool)
    for run, closed in runs:
        s = np.cumsum(ln[run])
        # the picture begins by the place, not always with the same stone; round a closed kerb the stones fit without a rest
        a = P[E[run[0], 0]]
        begin = float(int(abs(a[0] * 13.7 + a[1] * 7.3)) % kt.STONES)
        u[run] = begin + np.r_[0, s[:-1]]
        i, j = (run, np.roll(run, -1)) if closed else (run[:-1], run[1:])
        k = (n[i] * n[j]).sum(1) > BEND
        m = n[i[k]] + n[j[k]]
        m /= np.linalg.norm(m, axis=1)[:, None]
        nb[i[k]], na[j[k]] = m, m
        if not closed:
            ends[run[0], 0] = ends[run[-1], 1] = True
    return na, nb, u, ln, ends


def draw(M, of, near):
    """The shape files' pieces: {number of the old shape: Soup}. of: which shape every top face came from."""
    P, Q, F, E = M["P"], M["Q"], M["F"], M["E"]
    N = vertex_normals(Q, F)
    own = of[M["src"]]
    out = {int(k): Soup() for k in np.unique(own)}
    # the pavement
    for w in np.unique(M["turn"]):
        c, z = np.cos(w), np.sin(w)
        uv = np.c_[Q[:, 1] * c - Q[:, 0] * z, Q[:, 0] * c + Q[:, 1] * z] / kt.WALK_M          # v along the kerb
        for k, s in out.items():
            f = F[(own == k) & (M["turn"] == w)]
            if len(f):
                v, t = np.unique(f, return_inverse=True)
                s.add(1, Q[v], N[v], uv[v] - np.floor(uv[v].min(0)), t.reshape(-1, 3))
    # the edges
    has = np.isfinite(M["foot"][E]).all(1)
    e_own = own[M["face"]]
    for want in (True, False):
        sel = np.flatnonzero(M["stone"] == want)
        if not len(sel):
            continue
        e = E[sel]
        na, nb, u, ln, ends = corners(P, e, chains(e))
        a, b = P[e[:, 0]], P[e[:, 1]]
        nz = np.c_[na, 0 * u], np.c_[nb, 0 * u]
        face = has[sel]
        foot = M["foot"][e]
        foot = np.where(np.isfinite(foot), foot, np.c_[a[:, 2], b[:, 2]])
        ha, hb = a[:, 2] - foot[:, 0], b[:, 2] - foot[:, 1]
        up = np.array([0, 0, 1.0])
        span = kt.SPAN_M
        U = lambda x, v: np.stack([x / (kt.STONES * kt.STONE_M), 1 - v / span], -1)
        if want:
            # near: face, rounded edge, top. The edge is lower where the kerb is lowered
            qa, qb = Q[e[:, 0]], Q[e[:, 1]]
            wa, wb = np.linalg.norm((qa - a)[:, :2], axis=1), np.linalg.norm((qb - b)[:, :2], axis=1)
            r = EDGE if near else 0.0
            ca = np.where(face, np.minimum(r, np.minimum(0.25 * ha, 0.4 * wa)), 0)
            cb = np.where(face, np.minimum(r, np.minimum(0.25 * hb, 0.4 * wb)), 0)
            ca, cb = np.where(ends[:, 0], 0, ca), np.where(ends[:, 1], 0, cb)       # no gap where the stones end
            ia = a + (qa - a) * (ca / np.maximum(wa, 1e-9))[:, None]
            ib = b + (qb - b) * (cb / np.maximum(wb, 1e-9))[:, None]
            la, lb = a - ca[:, None] * up, b - cb[:, None] * up
            tilt = lambda m, s: (lambda v: v / np.linalg.norm(v, axis=1)[:, None])(m * s + up * (1 - s))
            t0, t1 = kt.TOP_M, kt.TOP_M + kt.EDGE_M
            flat = (N[e[:, 0]], N[e[:, 1]])
            wide = (wa > 0.004) | (wb > 0.004)
            low, high = (0.75, 0.25) if near else (1.0, 0.0)
            tops = np.stack([ia, ib, qb, qa], 1), np.stack([tilt(nz[0], high), tilt(nz[1], high), flat[1], flat[0]], 1), \
                np.stack([U(u, np.full(len(u), t0)), U(u + ln, np.full(len(u), t0)), U(u + ln, np.maximum(t0 - wb, 0)), U(u, np.maximum(t0 - wa, 0))], 1)
            edge = np.stack([la, lb, ib, ia], 1), np.stack([tilt(nz[0], low), tilt(nz[1], low), tilt(nz[1], high), tilt(nz[0], high)], 1), \
                np.stack([U(u, np.full(len(u), t1)), U(u + ln, np.full(len(u), t1)), U(u + ln, np.full(len(u), t0)), U(u, np.full(len(u), t0))], 1)
            parts = [(tops, wide)] + ([(edge, face & ((ca > 0.002) | (cb > 0.002)))] if near else [])
        else:
            la, lb, t1, low = a, b, kt.TOP_M + kt.EDGE_M, 1.0
            tilt = lambda m, s: m
            # along a wall the strip with the dirt of the corner
            qa, qb = Q[e[:, 0]], Q[e[:, 1]]
            wa, wb = (np.minimum(np.linalg.norm((q - p)[:, :2], axis=1), kt.GUTTER_M) for q, p in ((qa, a), (qb, b)))
            end = kt.GUTTER_AT + kt.GUTTER_M
            strip = np.stack([a, b, qb, qa], 1), np.stack([N[e[:, 0]], N[e[:, 1]], N[e[:, 1]], N[e[:, 0]]], 1), \
                np.stack([U(u, np.full(len(u), end)), U(u + ln, np.full(len(u), end)), U(u + ln, end - wb), U(u, end - wa)], 1)
            parts = [(strip, (wa > 0.004) | (wb > 0.004))]
        deep = lambda h: np.minimum(t1 + h, kt.FACE_M - 0.005)
        parts.append(((np.stack([np.c_[a[:, :2], foot[:, 0]], np.c_[b[:, :2], foot[:, 1]], lb, la], 1),
                       np.stack([nz[0], nz[1], tilt(nz[1], low), tilt(nz[0], low)], 1),
                       np.stack([U(u, deep(ha)), U(u + ln, deep(hb)), U(u + ln, np.full(len(u), t1)), U(u, np.full(len(u), t1))], 1)), face))
        for (p, n, t), ok in parts:
            for k, s in out.items():
                m = ok & (e_own[sel] == k)
                s.quads(0, p[m], n[m], t[m])
    return out


def wall_tops(L):
    return np.concatenate([np.zeros((0, 3, 3))] + [t for s in L.shapes if s.group.startswith("walls") and s.file.endswith(".cdae")
                                                   for _, t in L.tris(s, lambda m: m.startswith("mp_wall") and m.endswith("_top"))])


def floors(L, groups, names):
    """The faces of these materials that look up."""
    out = [np.zeros((0, 3, 3))]
    for s in L.shapes:
        if s.group in groups:
            for _, t in L.tris(s, lambda m: m.startswith(names)):
                n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
                out.append(t[n[:, 2] > 0.5 * np.linalg.norm(n, axis=1)])
    return np.concatenate(out)


def low_walls(zi, L, walks):
    """The low walls of the survey as kerbs, the gaps between pavements and walls (low_kerbs.py): (files of the walls without them, their pieces, strips
    of pavement, figures)."""
    walls = [s for s in L.shapes if s.group.startswith("walls") and s.file.endswith(".cdae")]
    none = np.zeros((0, 3, 3))
    tops = wall_tops(L)
    if not len(tops):
        return {}, [], none, {}
    paving = floors(L, ROADS, PAVED)
    of, n, rep = lk.find(tops, np.concatenate([paving, walks]))
    rep = {"low": n, **rep}
    strips = lk.fill(walks, tops[of < 0], np.concatenate([paving, tops[of >= 0]]), Terrain(zi, f"levels/{LEVEL_NAME}"))
    rep["strips_m2"] = round(float(lk.flat_area(strips).sum()))
    if not n:
        return {}, [], strips, rep
    mine = tops[of >= 0]
    lo, hi = mine.reshape(-1, 3).min(0)[:2] - 1, mine.reshape(-1, 3).max(0)[:2] + 1
    tree = cKDTree(mine.reshape(-1, 3)[:, :2])
    corners_, out, gone, low = [], {}, 0, lk.corners_of(tops, of)
    for s in walls:
        b = L.bounds(s)
        if b is None or (b[0][:2] > hi).any() or (b[1][:2] < lo).any():
            continue
        if not np.isfinite(tree.query(np.array([(b[0][:2] + b[1][:2]) / 2]), distance_upper_bound=float(np.hypot(*(b[1] - b[0])[:2])) / 2 + 1)[0]).any():
            continue

        def change(W, T, mats, finest, N, U):
            nonlocal gone
            t = W[T]
            drop = lk.faces_of(W, T, low)                          # a coarser level has some of the same corners
            if finest:
                gone += int(drop.sum())
                corners_.append(t[drop].reshape(-1, 3))
            return (np.zeros(len(W)), None, ~drop, None) if drop.any() else None
        data = mended(zi, s, change)
        if data is not None:
            out[s.file] = data
    c = np.concatenate([np.zeros((0, 3))] + corners_)
    if not len(c):
        c = mine.reshape(-1, 3) - [0, 0, 0.4]
    pieces = [w for w in lk.kerbs(tops, of, n, (cKDTree(c[:, :2]), c[:, 2]), TriSurface(np.concatenate([paving, walks]))) if w]
    rep["triangles"] = [gone, sum(len(p[4]) for w in pieces for p in w)]
    return out, pieces, strips, rep


def ground_under(ter, low):
    """The heights of the terrain without the earth that stands over the new tops of the low walls, and figures: the old tops went up and down with the
    ground, an even one has the humps of the ground on it (the car park of Ponte Tresa). More than HUMP m is a slope, no hump: it stays."""
    from road_humps import cap_terrain
    T = [P[F] for wall in low for _, P, N, _, F in wall for F in [F[N[F][:, :, 2].min(1) > 0.7]] if len(F)]
    q = ter.q.copy()
    if not T:
        return q, {"terrain_lowered": 0, "terrain_max": 0.0}
    T = np.concatenate(T).astype(np.float64)
    p = np.stack([T[:, 0], T[:, 1], T[:, 2], T.mean(1), (T[:, 0] + T[:, 1]) / 2, (T[:, 1] + T[:, 2]) / 2, (T[:, 2] + T[:, 0]) / 2], 1)
    over = (ter.at(p[:, :, 0].ravel(), p[:, :, 1].ravel()) - p[:, :, 2].ravel()).reshape(-1, 7).max(1)
    T = T[over < HUMP]
    rep = cap_terrain(ter, q, T + [0, 0, 1.0], T)
    low_ = np.maximum(ter.q.astype(np.int64) - int(HUMP / ter.maxh * 65535), 0)
    return np.maximum(q, low_).astype(q.dtype), {**rep, "terrain_max": min(rep["terrain_max"], HUMP)}      # no pit beside a stone


def faults(root):
    """For fault_count: low walls still built of rough stone, and the faces of kerbs without their granite."""
    zi = bng.LevelFiles(root)
    L = LevelShapes(zi, f"levels/{LEVEL_NAME}")
    tops, n = wall_tops(L), 0
    if len(tops):
        of = lk.find(tops, floors(L, ROADS + (GROUP,), PAVED + (TOP, WALK)))[0]
        # (needles that stay where two walls met are none)
        n = int((np.bincount(of[of >= 0], lk.flat_area(tops[of >= 0])) > 0.5).sum())
    grey = sum(len(t) for s in L.shapes if s.group == GROUP for _, t in L.tris(s, lambda m: m == KERB))
    return {"rough_low_walls": n, "grey_kerb_faces": grey}


def stone_kerbs_step(root, report=None):
    import cdae
    import optimize_level
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    L = LevelShapes(zi, lv)
    shapes = [s for s in L.shapes if s.group == GROUP]
    if not shapes:
        print("stone_kerbs: no pavement in the level", flush=True)
        return 0
    if any(STONE in L.materials(s) for s in shapes):
        print("stone_kerbs: the level has the stones already, nothing done", flush=True)
        return 0
    # a level pavement under its road, or far too high over it, goes to its road first: stones do not hide that
    import pavements
    fins = {}
    if pavements.pavements_step(root, flat=True).get("moved"):
        import calm_lines                      # a pavement that went down beside one that stayed up: no fin between them
        zi = bng.LevelFiles(root)
        fins = calm_lines.calm_pavements(zi, LevelShapes(zi, lv))
        zi = bng.LevelFiles(root)
        L = LevelShapes(zi, lv)
        shapes = [s for s in L.shapes if s.group == GROUP]
    tops, of, kerbs, rest, was = [], [], [], {}, 0
    for i, s in enumerate(shapes):
        if not s.file.endswith(".cdae"):
            raise SystemExit(f"stone_kerbs: {s.file} is not compiled (compile_shapes runs before)")
        for m, t in L.tris(s):
            was += len(t)
            if m == TOP:
                up = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
                up = up[:, 2] > 0.05 * np.linalg.norm(up, axis=1)
                tops.append(t[up])
                of.append(np.full(int(up.sum()), i))
                if (~up).any():                                   # upright: a face like the others
                    kerbs.append(t[~up])
                    rest.setdefault(i, []).append(t[~up])
            elif m == KERB:
                kerbs.append(t)
            else:
                raise SystemExit(f"stone_kerbs: {s.file} has the material {m}")
    tops, of = np.concatenate(tops), np.concatenate(of)
    kerbs = np.concatenate(kerbs) if kerbs else np.zeros((0, 3, 3))
    tree = cKDTree(tops[:, 0, :2])
    road = [np.zeros((0, 3, 3))]
    lo, hi = tops.reshape(-1, 3).min(0)[:2] - 3, tops.reshape(-1, 3).max(0)[:2] + 3
    for s in L.shapes:
        b = L.bounds(s) if s.group in ROADS else None
        if b is None or (b[0][:2] > hi).any() or (b[1][:2] < lo).any():
            continue
        for _, t in L.tris(s, lambda m: m in CARRIAGE):
            n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
            t = t[n[:, 2] > 0.5 * np.linalg.norm(n, axis=1)]
            r = np.linalg.norm(np.ptp(t[:, :, :2], axis=1), axis=1).max(initial=0) + 3
            road.append(t[np.isfinite(tree.query(t.mean(1)[:, :2], distance_upper_bound=min(r, 12.0))[0])])
    out_walls, low, strips, low_rep = low_walls(zi, L, tops)
    if len(strips):
        to = cKDTree(tops.mean(1)[:, :2]).query(strips.mean(1)[:, :2])[1]
        tops, of = np.concatenate([tops, strips]), np.concatenate([of, of[to]])
    M = build(tops, kerbs, np.concatenate(road), L)
    fine, plain_ = draw(M, of, True), draw(M, of, False)
    mid = np.array([tops[of == i].reshape(-1, 3).mean(0)[:2] if i in fine else [1e9, 1e9] for i in range(len(shapes))])
    for wall in low:                                              # they go with the pavements next to them
        c = wall[0][1][0, :2]
        i = int(np.argmin(np.hypot(*(mid - c).T)))
        for piece in wall:
            fine[i].add(*piece), plain_[i].add(*piece)
    out, now, far = {}, 0, 0
    mats = [STONE, WALK]
    for i, s in enumerate(shapes):
        if i not in fine:
            continue
        a, b = fine[i].arrays(s.pos), plain_[i].arrays(s.pos)
        r = 0.5 * float(np.linalg.norm(np.ptp(a["positions"], axis=0))) * optimize_level.PIX_K
        out[s.file] = cdae.encode_details([(max(4, round(r / NEAR)), a), (2, b)], mats, "sidewalks_a")
        now += len(a["tris"])
        far += len(b["tris"])
    d = f"{lv}/art/shapes/roads/"
    for name, data in pictures().items():
        out[d + name] = data
    mf = d + "main.materials.json"
    defs = json.loads(zi.read(mf))
    defs.update({m["name"]: m for m in materials()})
    out[mf] = json.dumps(defs, indent=1).encode("utf-8")
    out.update(out_walls)
    ter = Terrain(zi, lv)
    q, low_rep["ground"] = ground_under(ter, low)
    if low_rep["ground"]["terrain_lowered"]:
        out[ter.name] = ter.file(q)
    write_files(zi, out)
    E, st = M["E"], M["stone"]
    ln = np.linalg.norm(M["P"][E[:, 1], :2] - M["P"][E[:, 0], :2], axis=1)
    w = np.linalg.norm((M["Q"] - M["P"])[E[st, 0], :2], axis=1)
    rep = {"shapes": len(shapes), "fins": fins, "stone_m": round(float(ln[st].sum())), "plain_m": round(float(ln[~st].sum())),
           "wall_m": round(float(ln[M["wall"]].sum())), "narrow_m": round(float(ln[st][w < 0.6 * WIDTH].sum())), "edges": M["edges"], "triangles": {"before": was, "near": now, "far": far}, "low_walls": low_rep,
           "seconds": round(time.time() - t0)}
    print("stone_kerbs:", json.dumps(rep), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        with open(report, "w", encoding="utf-8") as f:
            json.dump(rep, f, indent=1)
    return 0


def pictures():
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        kt.build(tmp)
        out = {}
        for n in sorted(os.listdir(tmp)):
            with open(os.path.join(tmp, n), "rb") as f:
                out[n] = f.read()
        return out


if __name__ == "__main__":
    stone_kerbs_step(os.path.abspath(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else None)
