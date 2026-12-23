"""Lighter collision, the same drive (performance round of 2026-12-21; owner: "optimise the whole map").

The level gave the physics 31.4 M triangles (skin 12.5 M, carriageways 11.55 M, walls 2.9 M, buildings 2.8 M): the
engine keeps its own copy of every one of them. Most carriageways, walls and buildings collided with the mesh that is
drawn ("Visible Mesh Final"). This step gives them a collision shape of their own (x_col.cdae under a second TSStatic,
"Collision Mesh"; the drawn one collides no more), as the terrain skin has since v3.2. What goes:
- ROADS: a skirt (vertical face under the edge of a surface) goes only where the ground on BOTH its sides (terrain,
  other carriageways, pavements) is at most LIP m under its top. lite.py dropped every skirt whose top is within 25 cm
  of the terrain; measured, the median skirt stands 7 cm proud of the verge: without it a wheel that comes back on
  the road meets the edge of a sheet instead of a kerb. Faces wholly under the terrain go (not near a hole of the .ter, prepare).
  The rest is thinned under a hard bound of ROAD_TOL m of height (LOOSE_TOL m unpaved), borders and lines between
  ground types included.
- BUILDINGS: openings and plinths laid on a wall (within OVERLAY m of it) go, small parts out of reach and the strips
  of the eaves (THIN m wide, over EAVES m) go; what is left is thinned within LOW_TOL m up to REACH m over the ground, HIGH_TOL m above. The ground is the highest terrain or
  road within 6 m, so a roof beside a higher road counts as in reach.
- WALLS: wholly buried faces go; WALL_TOL m near anything paved, WALL_FAR m away from it.
- SKIN: SKIN_TOL m up to SKIN_NEAR m from anything paved, growing to SKIN_FAR m; what lies under the terrain goes.
- HOUSE EXTRAS: only what stands on the ground (the woodpiles) collides; flower boxes do not.
Everything else (railway: 0.55 M, only 2 % of it could go within 3 mm; pavements, roundabouts, islands, bridges with their own shape, landmarks, signs) is left as it is.

The ground types survive: triangles are only joined with triangles of the same groundType, and every type is written
under the material that covers most of it.

Winding: cdae.levels / mesh_arrays give the triangles as stored (clockwise from outside) and cdae.encode turns what it
gets round, so they are handed over turned ([:, ::-1]). lite.py does not do that: its collision shapes are inside out.

Run it BEFORE a step that coarsens the drawn carriageways, buildings or walls: the collision is made from the finest
drawn level. Refuses a second run (MARK). Needs scipy.
"""
import glob, json, os, re, sys, time, uuid
from concurrent.futures import ProcessPoolExecutor
import multiprocessing as mp
import numpy as np
import cdae
import lite
import tilepool
from lod import unique_rows
from config import LEVEL_NAME, TER_X0, TER_Y0, TER_SQUARE

MARK = "art/perf_collision.json"
ROAD_TOL = 0.003        # m, height of the hard surfaces
LOOSE_TOL = 0.006       # m, height of the unpaved ones (groundType in LOOSE)
LOOSE = ("DIRT", "GRAVEL", "GRASS")
SIDE = 4.0              # a skirt may be this many times farther off, sideways
DEEP = 0.2              # m under the terrain: the foot of a skirt or wall, thinned on its own within FOOT_TOL m
FOOT_TOL = 0.05
LIP = 0.01              # m, a skirt goes when the ground on both its sides is at most this under its top
LIP_OFF = (0.05, 0.2, 0.45)   # m from the skirt: where the ground is looked at
COVER = 0.5             # m over a skirt's top: anything higher is a bridge, not ground
VERTICAL = 0.3          # |normal z| under this
BURIED = 0.05           # m under the terrain at every sample
OVERLAY = 0.15          # m from the wall behind
REACH = 4.5             # m over the ground a vehicle can touch
LOW_TOL, HIGH_TOL = 0.04, 0.4
THIN, EAVES = 0.35, 2.5   # m: vertical faces narrower than this (eaves boards, gutters) over this height go
SMALL = 2.5             # m, a separate part smaller than this and out of reach goes
WALL_TOL, WALL_FAR = 0.01, 0.06
SKIN_TOL, SKIN_NEAR, SKIN_FAR, SKIN_RAMP = 0.01, 3.0, 0.3, 0.05   # m, m, m, m per m
SEAM_TOL = 0.05         # m, the border of a skin tile (its neighbour is thinned on its own)
GRID = 2.0              # m, distance raster
CELL = 2.0              # m, cells of the up-face index
KINDS = (("road", r"roads/road_(m3_)?[-+]\d+_[-+]\d+\.cdae$"), ("bld", r"buildings/bld_(m3_)?[-+]\d+_[-+]\d+\.cdae$"),
         ("wall", r"walls/r?walls_(m3_)?[-+]\d+_[-+]\d+\.cdae$"),         ("extras", r"buildings/extras/house_extras_.*\d\.cdae$"), ("skin", r"terrain_skin/skin_.*_col\.cdae$"))
GROUND = r"roads/(road_|sidewalks|roundabouts\.|islands_)"
OVERLAYS = ("bld_openings", "bld_openings_lit", "bld_plinth")

DIST = TOP = UP = GTYPE = None        # shared with the workers by fork



def weld(P, T, q=1e-4):
    """Vertices at the same place (q m) made one, triangles collapsed by it dropped: (P, T, kept triangle mask)."""
    first, inv = unique_rows(np.round(P / q).astype(np.int64))
    G = inv[T]
    ok = (G[:, 0] != G[:, 1]) & (G[:, 1] != G[:, 2]) & (G[:, 0] != G[:, 2])
    return P[first], G[ok], ok


def _edges(T):
    return np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])


def _feature(P, T, G):
    """(directed feature edges (a, b) both ways, their number per vertex, locked vertices, vertices on the rim). A feature edge has one triangle, or two of different
    ground groups, or two folded back on each other (under about 78 degrees: two walls on one foot line lie face to
    face; without this a foot climbed up between them and the wall lost its lower part, 160,4571); a vertex on an edge of three or more triangles, or where other than 0 or 2 feature edges meet, is
    locked."""
    n = len(P)
    e = np.sort(_edges(T), 1)
    g = np.tile(G, 3)
    k = e[:, 0] * n + e[:, 1]
    o = np.argsort(k, kind="stable")
    k, g = k[o], g[o]
    tip = np.concatenate([T[:, 2], T[:, 0], T[:, 1]])[o]
    start = np.flatnonzero(np.r_[True, k[1:] != k[:-1]])
    cnt = np.diff(np.r_[start, len(k)])
    feat = (cnt == 1) | (g[start] != g[start + cnt - 1])
    a, b = k[start] // n, k[start] % n
    two = np.flatnonzero(cnt == 2)
    d = P[b[two]] - P[a[two]]
    d /= np.maximum(np.sqrt((d * d).sum(1)), 1e-12)[:, None]
    w = []
    for j in (0, 1):
        x = P[tip[start[two] + j]] - P[a[two]]
        x = x - d * (x * d).sum(1)[:, None]
        w.append(x / np.maximum(np.sqrt((x * x).sum(1)), 1e-12)[:, None])
    feat[two] |= (w[0] * w[1]).sum(1) > 0.2
    lock = np.zeros(n, bool)
    lock[a[cnt > 2]] = lock[b[cnt > 2]] = True
    fa, fb = np.r_[a[feat], b[feat]], np.r_[b[feat], a[feat]]
    deg = np.bincount(fa, minlength=n)
    lock |= (deg != 0) & (deg != 2)
    rim = np.zeros(n, bool)
    rim[a[cnt == 1]] = rim[b[cnt == 1]] = True
    return fa, fb, deg, lock, rim


def _ranges(start, cnt):
    """Concatenated arange(start, start + cnt), and the row each element belongs to."""
    row = np.repeat(np.arange(len(cnt)), cnt)
    off = np.arange(len(row)) - np.repeat(np.cumsum(cnt) - cnt, cnt)
    return start[row] + off, row


def _cross(a, b):
    return np.stack([a[:, 1] * b[:, 2] - a[:, 2] * b[:, 1], a[:, 2] * b[:, 0] - a[:, 0] * b[:, 2],
                     a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]], 1)


def _dot(a, b=None):
    """(a * b).sum(1) of rows of three, to the last bit (numpy adds up short rows one by one: ten times slower)."""
    b = a if b is None else b
    return a[:, 0] * b[:, 0] + a[:, 1] * b[:, 1] + a[:, 2] * b[:, 2]


def decimate(P, T, G, tol, btol=None, min_cos=0.8, side=1.0, only=None, rounds=60):
    """Half-edge collapses under a hard error bound: a vertex v moves onto a neighbour u only when every triangle that
    changes stays within the tolerance (tol, per vertex, m; btol: the same for the border lines) of the surface it stood
    for. The error of a triangle is
    the sum of the distances from the removed vertices to its successive planes, never an average, so tol bounds the
    result. Vertices kept do not move. The border of the mesh and the lines between ground groups (G, per triangle)
    only lose vertices that lie on the line within the same tolerance. side: vertical faces may be this many times
    farther off (sideways). only: the vertices that may go (default all); then only their own tolerance counts, not
    that of the corners the triangles keep. -> (T, G) on the same P."""
    from scipy import sparse
    n = len(P)
    T, G = T.astype(np.int64), G.astype(np.int64)
    btol = tol if btol is None else btol
    E = np.zeros(len(T))                    # error of every triangle so far
    B = np.zeros(n)                         # error of the border at a vertex so far
    active = np.zeros(n, bool)
    active[T.ravel()] = True
    for _ in range(rounds):
        if len(T) < 2:
            break
        m = len(T)
        fa, fb, deg, lock, rim = _feature(P, T, G)
        if only is not None:
            lock |= ~only
        bt = np.where(rim, btol, tol)
        # triangles round every vertex
        vt = T.ravel()
        order = np.argsort(vt, kind="stable")
        tri_of = order // 3
        cnt = np.bincount(vt, minlength=n)
        ptr = np.cumsum(cnt) - cnt
        # candidates v -> u
        e = _edges(T)
        a, b = np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]]
        s = active[a] & ~lock[a] & (deg[a] == 0)
        k = np.unique(a[s] * n + b[s])
        s2 = active[fa] & ~lock[fa] & (deg[fa] == 2)
        fo = np.lexsort((fb, fa))
        fA, fB = fa[fo], fb[fo]
        fptr = np.searchsorted(fA, np.arange(n))
        k2 = np.unique(fa[s2] * n + fb[s2])
        nk = len(k)
        k = np.r_[k, k2]
        if not len(k):
            break
        v, u = k // n, k % n
        cost = np.zeros(len(k))
        good = np.ones(len(k), bool)
        eb = np.zeros(len(k))
        if len(k2):                         # the border: v on the line u - w (w its other border neighbour)
            v2, u2 = v[nk:], u[nk:]
            p = fptr[v2]
            w = np.where(fB[p] == u2, fB[p + 1], fB[p])
            d = P[w] - P[u2]
            L2 = np.maximum((d * d).sum(1), 1e-18)
            t = ((P[v2] - P[u2]) * d).sum(1) / L2
            off = P[u2] + d * t[:, None] - P[v2]
            db = np.sqrt((off * off).sum(1)) + np.maximum(np.maximum(B[v2], B[u2]), B[w])
            lim = bt[v2] if only is not None else np.minimum(np.minimum(bt[v2], bt[u2]), bt[w])
            good[nk:] = (t > 0) & (t < 1) & (db <= lim) & (w != u2)
            cost[nk:] = db / lim
            eb[nk:] = db
        # link condition: the common neighbours of u and v are only the tips of their shared triangles
        A = sparse.csr_matrix((np.ones(len(e) * 2, np.int32), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (n, n))
        A.data[:] = 1
        i = np.flatnonzero(good)
        common = np.asarray(A[v[i]].multiply(A[u[i]]).sum(1)).ravel()
        ok = (i >= nk) | (common == 2)
        good[i[~ok]] = False
        # (on a border line the shared triangles are counted below)
        i, common = i[ok], common[ok]
        if not len(i):
            break
        el, row = _ranges(ptr[v[i]], cnt[v[i]])
        tri = tri_of[el]
        c = T[tri]
        U, V = u[i][row], v[i][row]
        shared = (c[:, 0] == U) | (c[:, 1] == U) | (c[:, 2] == U)
        if len(k2):
            ns = np.bincount(row[shared], minlength=len(i))
            good[i[ns != common]] = False
        r, tr, c, U, V = row[~shared], tri[~shared], c[~shared], U[~shared], V[~shared]
        nc = np.where(c == V[:, None], U[:, None], c)
        p0, p1, p2 = P[c[:, 0]], P[c[:, 1]], P[c[:, 2]]
        n0 = _cross(p1 - p0, p2 - p0)
        q0, q1, q2 = P[nc[:, 0]], P[nc[:, 1]], P[nc[:, 2]]
        n1 = _cross(q1 - q0, q2 - q0)
        l0, l1 = np.sqrt(_dot(n0)), np.sqrt(_dot(n1))
        long2 = np.maximum(np.maximum(_dot(q1 - q0), _dot(q2 - q1)), _dot(q0 - q2))
        h = np.abs(_dot(P[V] - q0, n1)) / np.maximum(l1, 1e-12) + E[tr]
        lim = tol[V] if only is not None else np.minimum(np.minimum(np.minimum(tol[nc[:, 0]], tol[nc[:, 1]]),
                                                                    tol[nc[:, 2]]), tol[V])
        lim = np.where(np.abs(n0[:, 2]) < VERTICAL * l0, lim * side, lim)
        bad = (l1 < 1e-5) | (l1 < 0.02 * long2) | (_dot(n0, n1) < min_cos * l0 * l1) | (h > lim)
        # a sliver may stay a sliver, never become a worse one
        good[i[np.unique(r[bad])]] = False
        np.maximum.at(cost, i[r], h / lim)
        i = np.flatnonzero(good)
        nxt = np.zeros(n, bool)
        if not len(i):
            break
        # each vertex its best neighbour, then collapses of vertices that are not neighbours
        ln = np.sqrt(((P[v[i]] - P[u[i]]) ** 2).sum(1))
        o = i[np.lexsort((ln, np.round(cost[i], 3), v[i]))]
        o = o[np.r_[True, v[o][1:] != v[o][:-1]]]
        nxt[v[o]] = True
        ln = np.sqrt(((P[v[o]] - P[u[o]]) ** 2).sum(1))
        # the hash spreads the picks: on a flat mesh every cost is 0
        o = o[np.lexsort(((v[o] * 2654435761) % 4294967296, np.round(cost[o] * 8)))]
        el, row = _ranges(ptr[v[o]], cnt[v[o]])
        ring = T[tri_of[el]]
        gone = np.zeros(n, bool)
        left = np.ones(len(o), bool)
        for _i in range(4):                 # no two neighbours in one round: a triangle changes one corner at most
            left &= np.bincount(row, gone[ring].any(1), len(o)) == 0
            rk = np.full(n, len(o), np.int64)
            rk[v[o[left]]] = np.flatnonzero(left)
            win = left & (np.bincount(row, rk[ring].min(1) != row, len(o)) == 0)
            if not win.any():
                break
            gone[v[o[win]]] = True
            left &= ~win
        chosen = gone[v[o]]
        o = o[chosen]
        to = np.arange(n)
        to[v[o]] = u[o]
        B[u[o]] = np.maximum(B[u[o]], eb[o])
        # new error of the moved triangles
        hit = to[T] != T
        ht = np.flatnonzero(hit.any(1))
        nt = to[T[ht]]
        vv = T[ht][np.arange(len(ht)), hit[ht].argmax(1)]
        q0, q1, q2 = P[nt[:, 0]], P[nt[:, 1]], P[nt[:, 2]]
        n1 = _cross(q1 - q0, q2 - q0)
        E[ht] += np.abs(((P[vv] - q0) * n1).sum(1)) / np.maximum(np.sqrt((n1 * n1).sum(1)), 1e-12)
        T[ht] = nt
        ok = (T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 0] != T[:, 2])
        nxt[nt.ravel()] = True              # only what changed (or waited its turn) is looked at again
        T, G, E = T[ok], G[ok], E[ok]
        active = nxt
        if m - len(T) < max(2, 0.004 * m):
            break
    return T, G


# --- the ground ------------------------------------------------------------------------------------------------------
def tile_mesh(path):
    """(positions, triangles as stored, material per triangle, material names) of what a shape collides with now."""
    d = cdae.read(path)
    mats = [m["name"] for m in d["materials"]]
    lv = lite.levels(d)
    if lv:
        return lv[0][1], lv[0][2], lv[0][3], mats
    P, T, TM, o = [], [], [], 0                      # a collision-only shape
    for m in d["meshes"]:
        if m["type"] != 0:
            continue
        a = cdae.mesh_arrays(m)
        I = a["indices"].reshape(-1, 3).astype(np.int64)
        tm = np.zeros(len(I), np.int64)
        for s, c, f in a["primitives"]:
            tm[s // 3:(s + c) // 3] = f & cdae.PRIM_MATERIAL_MASK
        P.append(a["verts"].astype(np.float64)), T.append(I + o), TM.append(tm)
        o += len(a["verts"])
    return np.concatenate(P), np.concatenate(T), np.concatenate(TM), mats


class UpFaces:
    """The faces of every carriageway and pavement that look up, in cells of CELL m seen from above."""

    def __init__(self, tri):
        self.tri = tri                               # (m, 3, 3) float32, world
        lo = np.floor(tri[:, :, :2].min(1) / CELL).astype(np.int64)
        hi = np.floor(tri[:, :, :2].max(1) / CELL).astype(np.int64)
        self.o = lo.min(0)
        self.nx = int((hi[:, 0] - self.o[0]).max()) + 1
        self.ny = int((hi[:, 1] - self.o[1]).max()) + 1
        w = hi - lo + 1
        off, row = _ranges(np.zeros(len(tri), np.int64), w[:, 0] * w[:, 1])
        cx = lo[row, 0] - self.o[0] + off % w[row, 0]
        cy = lo[row, 1] - self.o[1] + off // w[row, 0]
        k = cy * self.nx + cx
        o = np.argsort(k, kind="stable")
        self.face = row[o].astype(np.int32)
        self.cnt = np.bincount(k, minlength=self.nx * self.ny).astype(np.int32)
        self.ptr = np.cumsum(self.cnt, dtype=np.int64) - self.cnt

    def below(self, x, y, z):
        """The highest up face at (x, y) that is not over z; -inf where there is none."""
        out = np.full(len(x), -np.inf)
        cx = np.floor(x / CELL).astype(np.int64) - self.o[0]
        cy = np.floor(y / CELL).astype(np.int64) - self.o[1]
        ok = (cx >= 0) & (cy >= 0) & (cx < self.nx) & (cy < self.ny)
        k = np.where(ok, cy * self.nx + cx, 0)
        n = np.where(ok, self.cnt[k], 0)
        for a in range(0, len(x), 20000):
            s = slice(a, a + 20000)
            el, row = _ranges(self.ptr[k[s]], n[s])
            if not len(el):
                continue
            t = self.tri[self.face[el]].astype(np.float64)
            px, py = x[s][row], y[s][row]
            x0, y0 = t[:, 0, 0], t[:, 0, 1]
            ax, ay, bx, by = t[:, 1, 0] - x0, t[:, 1, 1] - y0, t[:, 2, 0] - x0, t[:, 2, 1] - y0
            det = ax * by - ay * bx
            det = np.where(np.abs(det) < 1e-12, np.inf, det)
            u = ((px - x0) * by - (py - y0) * bx) / det
            w = (ax * (py - y0) - ay * (px - x0)) / det
            zz = t[:, 0, 2] + u * (t[:, 1, 2] - t[:, 0, 2]) + w * (t[:, 2, 2] - t[:, 0, 2])
            hit = (u >= -1e-6) & (w >= -1e-6) & (u + w <= 1 + 1e-6) & (zz <= z[s][row])
            np.maximum.at(out, a + row[hit], zz[hit])
        return out


def _samples(W, step=1.0):
    """Points on the triangles W (m, 3, 3), step m apart or closer: (points, row)."""
    L = np.sqrt(((W - np.roll(W, 1, 1)) ** 2).sum(2)).max(1)
    k = np.clip(np.ceil(L / step).astype(np.int64), 2, 40)
    pts, rows = [], []
    for n in np.unique(k):
        i = np.flatnonzero(k == n)
        a, b = np.meshgrid(np.arange(n + 1), np.arange(n + 1), indexing="ij")
        s = a + b <= n
        w = np.stack([a[s], b[s], n - a[s] - b[s]], 1) / n
        pts.append(np.einsum("sk,mkj->msj", w, W[i]).reshape(-1, 3))
        rows.append(np.repeat(i, len(w)))
    return np.concatenate(pts), np.concatenate(rows)


def buried(W):
    """(m,) the triangles whose every point is BURIED m or more under the terrain (a height field: nothing gets
    there but at a hole, whose ground prepare() sets very low)."""
    out = np.zeros(len(W), bool)
    low = np.flatnonzero((W[:, :, 2] < lite.terrain_at(W[:, :, 0], W[:, :, 1]) - BURIED).all(1))
    if len(low):
        p, r = _samples(W[low])
        over = p[:, 2] > lite.terrain_at(p[:, 0], p[:, 1]) - BURIED
        out[low] = np.bincount(r, over, len(low)) == 0
    return out


def hidden_skirts(W, nrm):
    """(m,) the vertical faces with ground on both sides at most LIP m under their top."""
    out = np.zeros(len(W), bool)
    v = np.flatnonzero(np.abs(nrm[:, 2]) < VERTICAL)
    if not len(v):
        return out
    w = W[v]
    top = w[:, :, 2].max(1)
    nh = nrm[v, :2] / np.maximum(np.sqrt((nrm[v, :2] ** 2).sum(1)), 1e-9)[:, None]
    # along the face seen from above: its middle and near both ends
    al = np.stack([-nh[:, 1], nh[:, 0]], 1)
    s = (w[:, :, 0] * al[:, None, 0] + w[:, :, 1] * al[:, None, 1])
    c = w[:, :, :2].mean(1)
    sc = (c * al).sum(1)
    ok = np.ones(len(v), bool)
    for f in (0.08, 0.5, 0.92):
        q = c + al * (s.min(1) + f * np.ptp(s, axis=1) - sc)[:, None]
        # the top of the face there, not its highest corner: a skirt follows the slope of its road
        ztop = _top_at(w, al, s.min(1) + f * np.ptp(s, axis=1))
        for side in (1, -1):
            for off in LIP_OFF:
                i = np.flatnonzero(ok)
                p = q[i] + side * off * nh[i]
                g = lite.terrain_at(p[:, 0], p[:, 1])
                miss = g < ztop[i] - LIP
                if miss.any():
                    j = np.flatnonzero(miss)
                    g[j] = np.maximum(g[j], UP.below(p[j, 0], p[j, 1], ztop[i][j] + COVER))
                ok[i[g < ztop[i] - LIP]] = False
    out[v] = ok
    return out


def _top_at(w, al, s0):
    """The height of the upper edge of the vertical triangles w at the place s0 along them."""
    s = w[:, :, 0] * al[:, None, 0] + w[:, :, 1] * al[:, None, 1]
    z = w[:, :, 2]
    best = np.full(len(w), -np.inf)
    for a, b in ((0, 1), (1, 2), (2, 0)):
        d = s[:, b] - s[:, a]
        t = (s0 - s[:, a]) / np.where(np.abs(d) < 1e-9, 1e-9, d)
        in_ = (t >= 0) & (t <= 1)
        best = np.where(in_, np.maximum(best, z[:, a] + t * (z[:, b] - z[:, a])), best)
    return np.where(np.isfinite(best), best, z.max(1))


def dist_paved(W):
    ix = np.clip(((W[:, 0] - TER_X0) / GRID).astype(np.int64), 0, DIST.shape[1] - 1)
    iy = np.clip(((W[:, 1] - TER_Y0) / GRID).astype(np.int64), 0, DIST.shape[0] - 1)
    return np.maximum(DIST[iy, ix].astype(np.float64) - GRID * 0.75, 0)


def over_ground(W):
    """Height over the highest terrain or carriageway within 6 m."""
    n = TOP.shape[0]
    c = np.clip(np.rint((W[:, 0] - TER_X0) / TER_SQUARE).astype(np.int64), 0, n - 1)
    r = np.clip(np.rint((W[:, 1] - TER_Y0) / TER_SQUARE).astype(np.int64), 0, n - 1)
    return W[:, 2] - TOP[r, c]


# --- the kinds -------------------------------------------------------------------------------------------------------
def parts(T, n):
    """The separate part of every triangle, and how many there are."""
    from scipy.sparse import csr_matrix
    from scipy.sparse.csgraph import connected_components
    e = np.concatenate([T[:, [0, 1]], T[:, [1, 2]]])
    k, lab = connected_components(csr_matrix((np.ones(len(e), np.int8), (e[:, 0], e[:, 1])), (n, n)), directed=False)
    return lab[T[:, 0]], k


def point_mesh(q, A, limit):
    """(k,) the distance of the points q to the triangles A (m, 3, 3), inf over limit m."""
    out = np.full(len(q), np.inf)
    lo = np.floor((A[:, :, :2].min(1) - limit) / CELL).astype(np.int64)
    hi = np.floor((A[:, :, :2].max(1) + limit) / CELL).astype(np.int64)
    w = hi - lo + 1
    off, row = _ranges(np.zeros(len(A), np.int64), w[:, 0] * w[:, 1])
    M = 1 << 20
    k = (lo[row, 0] + off % w[row, 0] + M // 2) * M + lo[row, 1] + off // w[row, 0] + M // 2
    o = np.argsort(k, kind="stable")
    k, row = k[o], row[o]
    c = np.floor(q[:, :2] / CELL).astype(np.int64)
    kq = (c[:, 0] + M // 2) * M + c[:, 1] + M // 2
    a, b = np.searchsorted(k, kq), np.searchsorted(k, kq, side="right")
    alo, ahi = A.min(1) - limit - 1e-6, A.max(1) + limit + 1e-6
    An = _cross(A[:, 1] - A[:, 0], A[:, 2] - A[:, 0])
    An /= np.maximum(np.sqrt(_dot(An)), 1e-12)[:, None]
    for s in range(0, len(q), 5000):
        el, r = _ranges(a[s:s + 5000], (b - a)[s:s + 5000])
        if not len(el):
            continue
        j, p = row[el], q[s:s + 5000][r]
        z = ((p >= alo[j]) & (p <= ahi[j]))
        z = np.flatnonzero(z[:, 0] & z[:, 1] & z[:, 2])
        j, p, r = j[z], p[z], r[z]
        t, n = A[j], An[j]
        h = _dot(p - t[:, 0], n)
        inside = np.ones(len(p), bool)
        d2 = np.full(len(p), np.inf)
        for i in range(3):
            e, f = t[:, (i + 1) % 3] - t[:, i], p - t[:, i]
            inside &= _dot(_cross(e, f), n) >= 0
            u = np.clip(_dot(e, f) / np.maximum(_dot(e), 1e-12), 0, 1)
            d2 = np.minimum(d2, _dot(f - e * u[:, None]))
        np.minimum.at(out, s + r, np.where(inside, np.abs(h), np.sqrt(d2)))
    return np.where(out <= limit, out, np.inf)


def groups(TM, mats):
    """(ground group per triangle, names: the most used material of each group)."""
    types = [GTYPE.get(m) for m in mats]
    names = sorted({str(t) for t in types})
    g = np.array([names.index(str(t)) for t in types], np.int64)[TM]
    cnt = np.bincount(TM, minlength=len(mats))
    rep = []
    for k in range(len(names)):
        own = [i for i in range(len(mats)) if str(types[i]) == names[k]]
        rep.append(mats[max(own, key=lambda i: (cnt[i], -i))])
    return g, rep


def make(args):
    kind, path, pos = args
    P, T, TM, mats = tile_mesh(path)
    st = {"tri": len(T)}
    pos = np.asarray(pos, np.float64)
    P, T, ok = weld(P, T)
    TM = TM[ok]
    W = P + pos
    g, rep = groups(TM, mats)
    keep, side = ~buried(W[T]), 1.0
    st["buried"] = int((~keep).sum())
    if kind == "road":
        sk = hidden_skirts(W[T], lite.face_normals(P, T)) & keep
        st["skirts"] = int(sk.sum())
        keep &= ~sk
        soft = np.array([GTYPE.get(m) in LOOSE for m in mats])[TM]
        tol = np.full(len(P), LOOSE_TOL)
        tol[T[~soft].ravel()] = ROAD_TOL
        btol, cos, side = np.full(len(P), ROAD_TOL), 0.95, SIDE
    elif kind == "bld":
        up = over_ground(W)
        lay = np.array([m in OVERLAYS for m in mats])[TM]
        if lay.any() and not lay.all():
            # a face goes when the wall is behind all of it (points 0.5 m apart), not only behind its corners: some
            # stand over a gap of the wall
            i = np.flatnonzero(lay & keep)
            if len(i):                          # (none left: the only ones of a small tile of a Ticino zone are buried)
                q, r = _samples(W[T[i]], 0.5)
                open_ = np.bincount(r, ~np.isfinite(point_mesh(q, W[T[~lay & keep]], OVERLAY)), len(i)) > 0
                keep[i[~open_]] = False
                st["overlays"] = int((~open_).sum())
        # eaves boards and gutters: strips round a roof whose sheet stays; the ones lying flat only out of reach
        w = W[T]
        f = _cross(w[:, 1] - w[:, 0], w[:, 2] - w[:, 0])
        l = np.sqrt((f * f).sum(1))
        wide = l / np.maximum(np.sqrt(((w - np.roll(w, 1, 1)) ** 2).sum(2)).max(1), 1e-9)
        hgt = up[T].min(1)
        thin = keep & (wide < THIN) & (hgt > np.where(np.abs(f[:, 2]) < VERTICAL * l, EAVES, REACH))
        st["thin"] = int(thin.sum())
        keep &= ~thin
        i = np.flatnonzero(keep)
        if len(i):
            lab, n = parts(T[i], len(P))
            c = W[T[i]]
            lo, hi = np.full((n, 3), np.inf), np.full((n, 3), -np.inf)
            np.minimum.at(lo, lab, c.min(1)), np.maximum.at(hi, lab, c.max(1))
            low = np.full(n, np.inf)
            np.minimum.at(low, lab, up[T[i]].min(1))
            away = (low > REACH) & ((hi - lo).max(1) < SMALL)
            keep[i[away[lab]]] = False
            st["small_high"] = int(away[lab].sum())
        tol = np.interp(up, [REACH, REACH + 1.5], [LOW_TOL, HIGH_TOL])
        btol, cos = tol, 0.6
    elif kind == "wall":
        tol = np.interp(dist_paved(W), [5.0, 12.0], [WALL_TOL, WALL_FAR])
        btol, cos = tol, 0.8
    elif kind == "extras":
        lab, n = parts(T, len(P))
        dz = W[:, 2] - lite.terrain_at(W[:, 0], W[:, 1])
        low = np.full(n, np.inf)
        np.minimum.at(low, lab, dz[T].min(1))
        keep &= low[lab] < 0.4
        tol = np.full(len(P), 0.01)
        btol, cos = tol, 0.8
    else:
        d = dist_paved(W)
        tol = np.clip(SKIN_TOL + (d - SKIN_NEAR) * SKIN_RAMP, SKIN_TOL, SKIN_FAR)
        btol, cos = np.minimum(tol, SEAM_TOL), 0.7
    T, g = T[keep], g[keep]
    if len(T):
        T, g = decimate(P, T, g, tol, btol, cos, side)
    if len(T) and kind in ("road", "bld", "wall"):
        # the feet: the open lower edge of skirts and walls, under the terrain. Its vertices fold together, which
        # leaves one triangle per step of the upper edge in place of two; the part over the ground hardly tilts.
        W[:, 2] += DEEP
        deep = W[:, 2] < lite.terrain_at(W[:, 0], W[:, 1])
        T, g = decimate(P, T, g, np.full(len(P), FOOT_TOL), None, 0.95, 1.0, deep)
    st["col"] = len(T)
    dst = path if kind == "skin" else path[:-5] + "_col.cdae"
    if len(T):
        P, T = lite.compact(P, T)
        lite.write(dst, cdae.encode(P, T[:, ::-1], material=rep, tri_materials=g, collision_only=True))
    elif kind == "skin":
        os.remove(path)
    return path, st


def prepare(lv, statics):
    """The shared tables: terrain, up faces, distance to paved ground, highest ground within 6 m, ground types."""
    global DIST, TOP, UP, GTYPE
    from scipy import ndimage as ndi
    with open(f"{lv}/theTerrain.ter", "rb") as f:
        n = int(np.frombuffer(f.read(5)[1:5], "<u4")[0])
        f.seek(5 + n * n * 2)
        hole = np.frombuffer(f.read(n * n), np.uint8).reshape(n, n) == 255
    lite.H, _ = lite.read_terrain(lv)
    if hole.any():
        # tunnel mouths (Ticino zones): one sees and drives under the terrain there. A vertex of a hole and its
        # neighbours count as very low ground, so nothing near is "buried" and every skirt there stays
        lite.H = np.where(ndi.binary_dilation(hole, np.ones((3, 3), bool)), np.float32(-1e4), lite.H)
    GTYPE = {}
    for f in sorted(glob.glob(f"{lv}/art/**/*materials.json", recursive=True)):
        with open(f) as h:
            for k, m in json.load(h).items():
                if isinstance(m, dict):
                    GTYPE[m.get("mapTo") or m.get("name") or k] = m.get("groundType")
    TOP = lite.H.copy()
    size = int(np.ceil(lite.H.shape[0] * TER_SQUARE / GRID)) + 1
    R = np.zeros((size, size), bool)

    def ground(o):
        """(up faces, their highest point per terrain corner, the cells they cover) of one shape."""
        P, T, _, _ = tile_mesh(f"{lv}/art/shapes/{lite.rel_shape(o)}")
        W = (P + np.asarray(o.get("position", [0, 0, 0]), np.float64))[T]
        W = W[lite.face_normals(P, T)[:, 2] < -VERTICAL]          # stored clockwise: up is negative
        if not len(W):
            return None
        p, _ = _samples(W)
        k = (np.clip(np.rint((p[:, 1] - TER_Y0) / TER_SQUARE).astype(np.int64), 0, n - 1) * n
             + np.clip(np.rint((p[:, 0] - TER_X0) / TER_SQUARE).astype(np.int64), 0, n - 1))
        z = p[:, 2].astype(np.float32)
        o = np.lexsort((z, k))
        o = o[np.r_[k[o][1:] != k[o][:-1], True]]
        return W.astype(np.float32), k[o], z[o], np.unique(
            np.clip(((p[:, 1] - TER_Y0) / GRID).astype(np.int64), 0, size - 1) * size
            + np.clip(((p[:, 0] - TER_X0) / GRID).astype(np.int64), 0, size - 1))
    shapes = [o for o in statics for r in [lite.rel_shape(o)] if r and re.match(GROUND, r) and not r.endswith("_col.cdae")
              and o.get("collisionType") != "None"]
    tri = []
    for got in tilepool.pmap(ground, shapes, tilepool.workers(), chunksize=2, label="ground"):
        if got:
            tri.append(got[0])
            TOP.ravel()[got[1]] = np.maximum(TOP.ravel()[got[1]], got[2])
            R.ravel()[got[3]] = True
    UP = UpFaces(np.concatenate(tri))
    # the highest within 4 squares, along the columns, then along the rows of that, in threads
    T1, top = np.empty_like(TOP), np.empty_like(TOP)
    tilepool.by_rows(lambda x, y: ndi.maximum_filter1d(x, 9, 1, output=y), 512, TOP.T, T1.T)
    tilepool.by_rows(lambda x, y: ndi.maximum_filter1d(x, 9, 1, output=y), 512, T1, top)
    TOP = top
    DIST = (ndi.distance_transform_edt(~R) * GRID).astype(np.float32)


def collision_step(root, report=None, workers=None):
    workers = workers or tilepool.workers()
    t0 = time.time()
    lv = os.path.join(root, "levels", LEVEL_NAME)
    if os.path.exists(f"{lv}/{MARK}"):
        print("perf_collision: already done on this level", flush=True)
        return {}
    files = lite.items_files(lv)
    objs = {}
    for f in files:
        with open(f) as h:
            objs[f] = [json.loads(l) for l in h if l.strip()]
    statics = [o for f in files for o in objs[f] if o.get("class") == "TSStatic"]
    uses = {}
    for o in statics:
        r = lite.rel_shape(o)
        if r:
            uses[r] = uses.get(r, 0) + 1
    prepare(lv, statics)
    print(f"perf_collision: tables ({time.time() - t0:.0f} s)", flush=True)
    jobs, turned = [], 0
    for o in statics:
        r = lite.rel_shape(o)
        kind = next((k for k, p in KINDS if r and re.match(p, r)), None)
        if not kind or o.get("collisionType", "Visible Mesh Final") != ("Collision Mesh" if kind == "skin" else "Visible Mesh Final"):
            continue
        if uses[r] != 1 or o.get("rotationMatrix") or o.get("scale", [1, 1, 1]) != [1, 1, 1]:
            turned += 1                              # the tables are in world coordinates: only shapes placed once, plain
            continue
        jobs.append((kind, f"{lv}/art/shapes/{r}", o.get("position", [0, 0, 0])))
    stats, done = {"left_as_they_are": turned}, {}
    order = [k for k, _ in KINDS]
    jobs.sort(key=lambda j: (order.index(j[0]), j[1]))
    ex = ProcessPoolExecutor(workers, mp_context=mp.get_context("fork")) if workers > 1 else None
    last = None
    for (kind, _, _), (path, st) in zip(jobs, ex.map(make, jobs, chunksize=2) if ex else map(make, jobs)):
        if last and last != kind:
            print(f"perf_collision: {last} {stats[last]} ({time.time() - t0:.0f} s)", flush=True)
        last = kind
        done[path] = (kind, st["col"])
        s = stats.setdefault(kind, {"tiles": 0})
        s["tiles"] += 1
        for k, x in st.items():
            s[k] = s.get(k, 0) + x
    if ex:
        ex.shutdown()
    if last:
        print(f"perf_collision: {last} {stats[last]} ({time.time() - t0:.0f} s)", flush=True)
    for f in files:
        out, changed = [], False
        for o in objs[f]:
            r = lite.rel_shape(o) if o.get("class") == "TSStatic" else None
            kind, n = done.get(f"{lv}/art/shapes/{r}", (None, 0)) if r else (None, 0)
            if not kind or (kind == "skin" and n):
                out.append(o)
                continue
            changed = True
            if kind == "skin":                       # nothing left of the tile
                continue
            out.append(dict(o, collisionType="None"))
            if n:
                c = dict(o, shapeName=o["shapeName"][:-5] + "_col.cdae", collisionType="Collision Mesh", decalType="None")
                c["persistentId"] = str(uuid.uuid5(uuid.NAMESPACE_URL, c["shapeName"]))
                for k in ("name", "internalName", "annotation", "nightEmissive", "nightEmissiveColor", "instanceColor"):
                    c.pop(k, None)
                out.append(c)
        if changed:
            lite.write(f, "".join(json.dumps(o, separators=(",", ":")) + "\n" for o in out).encode())
    stats["before"] = sum(s["tri"] for s in stats.values() if isinstance(s, dict))
    stats["after"] = sum(s["col"] for s in stats.values() if isinstance(s, dict))
    stats["seconds"] = round(time.time() - t0)
    lite.write(f"{lv}/{MARK}", json.dumps(stats, indent=1).encode())
    if report:
        with open(report, "w") as fo:
            json.dump(stats, fo, indent=1)
    print("perf_collision:", stats, flush=True)
    return stats


if __name__ == "__main__":
    collision_step(sys.argv[1], report=sys.argv[2] if len(sys.argv) > 2 else None,
                   workers=int(os.environ.get("PATCH_WORKERS", "1")))
