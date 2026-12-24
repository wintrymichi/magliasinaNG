"""v3.6: no humps, dips or teeth in the road surfaces (a finishing step of build_level.py, FINISH; alone:
python road_humps.py ROOT [REPORT]). It works on a build (.dae) and on a released level (.cdae with its details, far copies
and collision shapes).

michi, 2026-12-22 and 2026-12-24: "ci sono poligoni sulla Magliasina dopo Pura sulla strada, tipo triangoli". The meshes of the
roads (network_mesh, corridor) give every vertex the height of the cells round it. Where two lines, two polygons or a road
and a wall meet, a few vertices near the outline got the height of the other one, and road_seams' ramps and lifts stop at
some of them: single vertices, or a few in a row, stand 5-60 cm over or under the road's plane, and every face round them
is a tilted triangle: a shark fin at the edge of the asphalt, felt by the wheels too. After Pura (-151,-168) five vertices are
0.32 m too high and at (-150,-160) one is 0.6 m too high.

How a wrong vertex is told from a road that really bends:
1. the top faces of all the surfaces (carriageways, yards, paths; the lips of road_lips have another texture mapping and
   are no top faces) are welded into one mesh, across the tiles and the materials;
2. for every vertex at a crease the plane most of its surroundings agree on (4.5 m along the surface; a vertex counts by
   the area round it; the best of many planes through three of them, then a fit to those within 3 cm). A vertex further
   than OFF from it is a candidate, if more than half of the surroundings agree;
3. the candidates that touch are moved together onto their planes, and only if that really smooths the surface: the
   creases round them (length times the square of the change of gradient) must fall to less than KEEP of what they were.
   Roads that bend, junctions and ramps fail this test and stay as they are;
4. road_steps then closes the steps between two pieces of road and smooths the rows of teeth where two slopes meet.
What lies on or hangs from a moved face goes with it: the lips and the skirts, paint, wear, the coarser details, the far
copies and the collision shapes; the terrain is lowered where the new surface would lie under it."""
import json, sys, time
import numpy as np
from scipy.sparse import coo_matrix, csr_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
import bng
import road_steps
from config import LEVEL_NAME
from level_shapes import FaceIndex, LevelShapes, Terrain, moved, normals_of, on_faces, write_files

GROUP = "roads/surfaces"
NOT_TOP = ("mp_wear", "mp_road_wall", "mp_bridge_parapet", "mp_hard_bank", "mp_sidewalk", "mp_road_paint")
LOOK_AT = ("mp_road_", "mp_hard_")     # the carriageways and the yards; a path in the wood may be bumpy
CARRIAGEWAY = ("mp_road_asphalt", "mp_road_cobble", "mp_road_sett")
WELD = 0.004           # m: corners this near are one vertex
UP = 0.3               # z of the normal of a top face, at least
CREASE = 0.05          # change of gradient over an edge from which its two vertices are looked at
REACH = 4.5            # m along the surface: the surroundings of a vertex
MOST = 48              # surrounding vertices looked at (those that count most)
TRIES = 48             # planes tried
AGREE = 0.03           # m from the plane: this vertex agrees with it
SHARE = 0.5            # of the surroundings must agree
OFF = 0.04             # m from the plane: a wrong vertex
MAX_OFF = 1.0          # m: further away is another level
WIDE = 0.5             # m: the creases of narrower faces count for less
KEEP = 0.5             # of the creases may be left round moved vertices, or they stay where they were
ROUNDS = 3


# ---------------------------------------------------------------- the welded mesh of the top faces
def _planar(p, u):
    """Which triangles (k, 3, 3) have the texture mapping of a top face: the texture lies on the map, north up."""
    e, f = p[:, 1, :2] - p[:, 0, :2], p[:, 2, :2] - p[:, 0, :2]
    det = e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0]
    ok = np.abs(det) > 1e-6
    d = np.where(ok, det, 1.0)
    a, b = u[:, 1] - u[:, 0], u[:, 2] - u[:, 0]
    gx = (a * f[:, 1:2] - b * e[:, 1:2]) / d[:, None]               # d(u, v) / dx
    gy = (b * e[:, 0:1] - a * f[:, 0:1]) / d[:, None]               # d(u, v) / dy
    s = np.maximum(np.abs(gx[:, 0]), 1e-9)
    # float32 texture coordinates of a sliver say nothing: those within their rounding pass
    noise = 1e-4 * np.maximum(np.abs(e).max(1), np.abs(f).max(1)) / np.abs(d) + 0.02 * s
    return ok & (np.abs(gx[:, 1]) < noise) & (np.abs(gy[:, 0]) < noise) & (np.abs(np.abs(gy[:, 1]) - s) < noise)


def _faces_uv(data, name):
    """[(material, V, T, UV of the corners (k, 3, 2))] of the finest detail of a shape's file."""
    out = []
    if name.endswith(".cdae"):
        import cdae
        d = cdae.decode(data)
        mats = [m["name"] for m in d["materials"]]
        for m in cdae.finest_meshes(d):
            a = cdae.mesh_arrays(m)
            idx = a["indices"].astype(np.int64)
            for st, cnt, f in a["primitives"]:
                t = idx[st:st + cnt].reshape(-1, 3)[:, ::-1]
                out.append((mats[int(f) & cdae.PRIM_MATERIAL_MASK], a["verts"].astype(np.float64), t,
                            a["tverts"].astype(np.float64)[t]))
        return out
    import optimize_level
    text = data.decode("utf-8")
    if "<triangles" in text:
        V, _, UV, _, parts, _ = optimize_level.parse(text)
        for mat, idx in parts:
            out.append((mat, V, idx[:, 0].reshape(-1, 3), UV[idx[:, 2]].reshape(-1, 3, 2)))
    return out


def top_faces(L):
    """The top faces of the road surfaces in world coordinates (k, 3, 3), which are to be smooth (LOOK_AT), and which are
    carriageways."""
    out, look, road = [np.zeros((0, 3, 3))], [np.zeros(0, bool)], [np.zeros(0, bool)]
    for s in L.shapes:
        if s.group != GROUP:
            continue
        for mat, V, T, U in _faces_uv(L.zi.read(s.file), s.file):
            if len(T) and not mat.startswith(NOT_TOP):
                p = s.world(V)[T]
                n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
                p = p[(n[:, 2] > UP * np.maximum(np.linalg.norm(n, axis=1), 1e-12)) & _planar(p, U)]
                out.append(p)
                look.append(np.full(len(p), mat.startswith(LOOK_AT)))
                road.append(np.full(len(p), mat.startswith(CARRIAGEWAY)))
    return np.concatenate(out), np.concatenate(look), np.concatenate(road)


def pavement_faces(L):
    """The top faces of the pavements in world coordinates (k, 3, 3)."""
    out = [np.zeros((0, 3, 3))]
    for s in L.shapes:
        if s.group.startswith("roads") and any(m.startswith("mp_sidewalk") for m in L.materials(s)):
            for mat, T in L.tris(s):
                if mat.startswith("mp_sidewalk"):
                    out.append(T[normals_of(T)[:, 2] > 0.7])
    return np.concatenate(out)


class Mesh:
    """The faces T (k, 3, 3) welded: vertices V, faces F, the inner edges with the two faces of each, the rim with its one."""

    def __init__(self, T, look, road=None):
        P = T.reshape(-1, 3)
        k = np.round(P * 1000).astype(np.int64)
        key = (k * np.array([0x1F3D5B79A2C4E681, 0x5851F42D4C957F2D, 0x2545F4914F6CDD1D])).sum(1)       # a hash (it wraps)
        _, first, inv = np.unique(key, return_index=True, return_inverse=True)
        U = P[first]
        pr = cKDTree(U).query_pairs(WELD, output_type="ndarray")
        n, lab = connected_components(coo_matrix((np.ones(len(pr), bool), (pr[:, 0], pr[:, 1])), shape=(len(U),) * 2),
                                      directed=False)
        w = np.bincount(lab, minlength=n)
        self.V = np.stack([np.bincount(lab, U[:, i], n) / w for i in range(3)], 1)
        F = lab[inv.ravel()].reshape(-1, 3).astype(np.int64)                 # (int32 overflows in the keys of the edges)
        ok = (F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])
        F, look = F[ok], look[ok]
        q = self.V[F]
        a, b = q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]
        a = (a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]) / 2
        self.F, self.A = F[a > 1e-7], a[a > 1e-7]
        self.road = np.zeros(len(self.F), bool) if road is None else road[ok][a > 1e-7]
        self.look = np.zeros(len(self.V), bool)
        self.look[self.F[look[a > 1e-7]].ravel()] = True
        E = np.sort(np.concatenate([self.F[:, [0, 1]], self.F[:, [1, 2]], self.F[:, [2, 0]]]), 1)
        f = np.tile(np.arange(len(self.F)), 3)
        key = E[:, 0] * len(self.V) + E[:, 1]
        o = np.argsort(key, kind="stable")
        key, f, E = key[o], f[o], E[o]
        first = np.r_[True, key[1:] != key[:-1]]
        cnt = np.diff(np.r_[np.flatnonzero(first), len(key)])
        st = np.flatnonzero(first)
        two = st[cnt == 2]
        self.E, self.EF = E[two], np.stack([f[two], f[two + 1]], 1)
        self.rim_edges, self.rim_face = E[st[cnt == 1]], f[st[cnt == 1]]
        self.rim = np.zeros(len(self.V), bool)
        self.rim[self.rim_edges.ravel()] = True
        self.len = np.linalg.norm(self.V[self.E[:, 0], :2] - self.V[self.E[:, 1], :2], axis=1)
        # a crease along a sliver counts by its width: a millimetre there is a steep face, and nobody sees it
        self.wide = np.minimum(self.A[self.EF].min(1) * 2 / np.maximum(self.len, 1e-6), WIDE) / WIDE
        self.share = np.bincount(self.F.ravel(), np.repeat(self.A / 3, 3), len(self.V))
        i, j = np.concatenate([E, E[:, ::-1]]).T
        n = len(self.V)
        self.adj = csr_matrix((np.ones(len(i), np.float32), (i, j)), shape=(n, n)) + csr_matrix(
            (np.ones(n, np.float32), (np.arange(n), np.arange(n))), shape=(n, n))

    def gradients(self, z, f=None):
        F, A = (self.F, self.A) if f is None else (self.F[f], self.A[f])
        q, h = self.V[F][:, :, :2], z[F]
        a, b = q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]
        d1, d2 = h[:, 1] - h[:, 0], h[:, 2] - h[:, 0]
        return np.stack([d1 * b[:, 1] - d2 * a[:, 1], d2 * a[:, 0] - d1 * b[:, 0]], 1) / (2 * A)[:, None]

    def creases(self, z):
        """The change of gradient over every inner edge."""
        g = self.gradients(z)
        return np.linalg.norm(g[self.EF[:, 0]] - g[self.EF[:, 1]], axis=1)


def surroundings(M, c, reach=REACH, hops=10):
    """(row, vertex) pairs: the vertices within reach m of the vertices c, going along the surface."""
    R = csr_matrix((np.ones(len(c), np.float32), (np.arange(len(c)), c)), shape=(len(c), len(M.V)))
    n = 0
    for _ in range(hops):
        R = (R @ M.adj).tocoo()
        d = M.V[R.col, :2] - M.V[c[R.row], :2]
        near = (d ** 2).sum(1) < reach ** 2
        R = csr_matrix((np.ones(near.sum(), np.float32), (R.row[near], R.col[near])), shape=R.shape)
        if R.nnz == n:
            break
        n = R.nnz
    R = R.tocoo()
    return R.row, R.col


def agreed_planes(M, z, c, rng):
    """For the vertices c: how far each is over the plane most of its surroundings agree on, and their share."""
    off, share = np.full(len(c), np.nan), np.zeros(len(c))
    for s in range(0, len(c), 20000):
        cc = c[s:s + 20000]
        r, v = surroundings(M, cc)
        keep = v != cc[r]
        r, v = r[keep], v[keep]
        d = M.V[v] - M.V[cc[r]]
        w = np.clip(M.share[v], 0.02, 3.0) / (1 + (d[:, 0] ** 2 + d[:, 1] ** 2) / 4)
        o = np.lexsort((-w, r))
        r, v, w = r[o], v[o], w[o]
        cnt = np.bincount(r, minlength=len(cc))
        rank = np.arange(len(r)) - np.repeat(np.cumsum(cnt) - cnt, cnt)
        top = rank < MOST
        m, K = len(cc), MOST
        W, X, Y, Z = (np.zeros((m, K)) for _ in range(4))
        W[r[top], rank[top]] = w[top]
        X[r[top], rank[top]] = M.V[v[top], 0] - M.V[cc[r[top]], 0]
        Y[r[top], rank[top]] = M.V[v[top], 1] - M.V[cc[r[top]], 1]
        Z[r[top], rank[top]] = z[v[top]] - z[cc[r[top]]]
        tot = np.maximum(W.sum(1), 1e-9)
        best, P = np.zeros(m), np.zeros((m, 3))
        logw = np.log(np.maximum(W, 1e-30))
        rows = np.arange(m)[:, None]
        for _ in range(TRIES):
            g = logw + rng.gumbel(size=(m, K))
            g[W == 0] = -np.inf
            t = np.argpartition(-g, 2, axis=1)[:, :3]
            x, y, h = X[rows, t], Y[rows, t], Z[rows, t]
            x1, x2, y1, y2 = x[:, 1] - x[:, 0], x[:, 2] - x[:, 0], y[:, 1] - y[:, 0], y[:, 2] - y[:, 0]
            det = x1 * y2 - x2 * y1
            ok = np.abs(det) > 0.15
            dd = np.where(ok, det, 1.0)
            h1, h2 = h[:, 1] - h[:, 0], h[:, 2] - h[:, 0]
            a, b = (h1 * y2 - h2 * y1) / dd, (h2 * x1 - h1 * x2) / dd
            c0 = h[:, 0] - a * x[:, 0] - b * y[:, 0]
            e = Z - c0[:, None] - a[:, None] * X - b[:, None] * Y
            n = ((np.abs(e) < AGREE) * W).sum(1) * ok
            up = n > best
            best[up] = n[up]
            P[up] = np.stack([c0, a, b], 1)[up]
        for _ in range(3):                                         # the fit to those that agree
            e = Z - P[:, :1] - P[:, 1:2] * X - P[:, 2:3] * Y
            q = W * (np.abs(e) < AGREE)
            A = np.stack([np.ones_like(X), X, Y], -1)
            N = np.einsum("nk,nki,nkj->nij", q, A, A) + np.diag([1e-9, 1e-6, 1e-6])
            P = np.linalg.solve(N, np.einsum("nk,nki,nk->ni", q, A, Z)[..., None])[..., 0]
        e = Z - P[:, :1] - P[:, 1:2] * X - P[:, 2:3] * Y
        share[s:s + len(cc)] = ((np.abs(e) < AGREE) * W).sum(1) / tot
        off[s:s + len(cc)] = np.where(cnt >= 4, -P[:, 0], np.nan)
    return off, share


def wrong_vertices(M, z, rng):
    """(vertices, how far each is over its surroundings' plane): first those at creases, then what touches a wrong one,
    until no more are found (in the middle of a hump there is no crease)."""
    off, seen = np.zeros(len(M.V)), ~M.look
    c = np.unique(M.E[M.creases(z) * M.wide > CREASE])
    n = 0
    while True:
        c = c[~seen[c]]
        if not len(c):
            break
        seen[c] = True
        n += len(c)
        o, share = agreed_planes(M, z, c, rng)
        bad = np.isfinite(o) & (np.abs(o) > OFF) & (np.abs(o) < MAX_OFF) & (share > SHARE)
        off[c[bad]] = o[bad]
        c = np.unique(M.adj[c[bad]].indices)
    b = np.flatnonzero(off)
    return b, off[b], n


def correct(M, log=print):
    """dz (n,): the way of every wrong vertex to the surface round it, and figures."""
    z0, z, rng = M.V[:, 2], M.V[:, 2].copy(), np.random.default_rng(1)
    rep = []
    for k in range(ROUNDS):
        b, d, looked = wrong_vertices(M, z, rng)
        if not len(b):
            break
        new = z.copy()
        new[b] -= d
        # the wrong vertices that touch are judged together
        num = np.full(len(M.V), -1, np.int64)
        num[b] = np.arange(len(b))
        q = num[M.E]
        both = (q >= 0).all(1)
        n, lab = connected_components(coo_matrix((np.ones(both.sum(), bool), (q[both, 0], q[both, 1])),
                                                 shape=(len(b),) * 2), directed=False)
        e1, e2 = (M.len * np.minimum(M.creases(h) * M.wide, 1.0) ** 2 for h in (z, new))
        # an inner edge counts for the groups that have a vertex of its two faces
        fv = num[M.F]
        fg = np.where(fv >= 0, lab[np.maximum(fv, 0)], -1)
        was, now = np.zeros(n), np.zeros(n)
        pair = np.concatenate([fg[M.EF[:, 0]], fg[M.EF[:, 1]]], 1)
        pair.sort(1)
        for i in range(6):
            g = pair[:, i]
            ok = (g >= 0) & (np.ones(len(g), bool) if i == 0 else g != pair[:, i - 1])
            was += np.bincount(g[ok], e1[ok], n)
            now += np.bincount(g[ok], e2[ok], n)
        good = now < KEEP * was
        mv = good[lab]
        z[b[mv]] = new[b[mv]]
        rep.append({"looked_at": looked, "wrong": len(b), "groups": int(n), "moved_groups": int(good.sum()),
                    "moved": int(mv.sum()), "crease_before": round(float(was[good].sum()), 1),
                    "crease_after": round(float(now[good].sum()), 1)})
        log(f"road_humps: round {k + 1}: {rep[-1]}", flush=True)
        if not mv.any():
            break
    return z - z0, rep


# ---------------------------------------------------------------- the shapes and the terrain that go with it
SAME = 0.006           # m: a corner of a shape this near a vertex of the mesh is that vertex
UNDER, OVER = -0.15, 0.25    # m over a moved face: what lies on it (paint, wear) or follows it (coarser details)
FOOT = 1.05            # m: the foot of a lip is at most this far from its edge (road_lips.RUN_MAX) ...
FOOT_DOWN = 0.6        # ... and this far under it
GROUPS = ("roads",)
CLEAR = 0.04           # m: the terrain stays this far under a moved face (its height step is 2.2 cm)


class Lift:
    """How far a place goes up or down with the vertices of the mesh M that move by dz (n,)."""

    def __init__(self, M, dz):
        self.M, self.dz = M, dz
        mv = dz != 0
        self.tree = cKDTree(M.V)
        self.mv = np.flatnonzero(mv)
        self.plan = cKDTree(M.V[self.mv, :2])
        self.f = np.flatnonzero(mv[M.F].any(1))
        self.T = M.V[M.F[self.f]]
        self.index = FaceIndex(self.T)
        self.T2 = self.T + np.stack([np.zeros_like(dz[M.F[self.f]])] * 2 + [dz[M.F[self.f]]], -1)
        # the normals round the moved vertices
        z = M.V[:, 2] + dz
        near = np.zeros(len(M.V), bool)
        near[M.F[self.f].ravel()] = True
        f = np.flatnonzero(near[M.F].any(1))
        g = M.gradients(z, f)
        n = np.stack([-g[:, 0], -g[:, 1], np.ones(len(g))], 1)
        n /= np.linalg.norm(n, axis=1, keepdims=True)
        N = np.zeros((len(M.V), 3))
        for c in range(3):
            for i in range(3):
                N[:, i] += np.bincount(M.F[f, c], n[:, i] * M.A[f], len(M.V))
        self.N = np.full((len(M.V), 3), np.nan)
        k = near & (N[:, 2] > 0)
        self.N[k] = N[k] / np.linalg.norm(N[k], axis=1, keepdims=True)
        # samples along the moved rim, for the feet of the lips
        e = M.rim_edges[(mv[M.rim_edges]).any(1)]
        u = np.linspace(0, 1, 9)[:, None, None]
        P = np.concatenate([M.V, dz[:, None]], 1)
        self.edge = ((1 - u) * P[e[:, 0]] + u * P[e[:, 1]]).reshape(-1, 4)
        self.edge_tree = cKDTree(self.edge[:, :2]) if len(self.edge) else None
        self.box = self.T.reshape(-1, 3)[:, :2].min(0) - FOOT, self.T.reshape(-1, 3)[:, :2].max(0) + FOOT

    def touches(self, b):
        """Has a shape with the bounds b (min, max) anything near a moved vertex?"""
        if b is None or not len(self.mv):
            return False
        c, r = (b[0][:2] + b[1][:2]) / 2, np.linalg.norm(b[1][:2] - b[0][:2]) / 2 + 5
        i = self.plan.query_ball_point(c, r)
        p = self.M.V[self.mv[i], :2]
        return bool(((p > b[0][:2] - 5) & (p < b[1][:2] + 5)).all(1).any())

    def at(self, W, feet):
        """(dz, new normals (nan: as they are)) of the points W (n, 3); feet: may they belong to a lip."""
        dz, N = np.zeros(len(W)), np.full((len(W), 3), np.nan)
        d, i = self.plan.query(W[:, :2], distance_upper_bound=5.0)
        k = np.flatnonzero(np.isfinite(d))
        if not len(k):
            return dz, N
        P = W[k]
        d, i = self.tree.query(P, distance_upper_bound=SAME)
        own = np.isfinite(d)
        out, nrm = np.zeros(len(k)), np.full((len(k), 3), np.nan)
        out[own] = self.dz[i[own]]
        nrm[own] = self.N[i[own]]
        r = np.flatnonzero(~own)
        d, i = self.plan.query(P[r, :2], k=4, distance_upper_bound=SAME)     # under a moved vertex: a skirt
        i = np.where(np.isfinite(d), i, 0)
        z = self.M.V[self.mv[i], 2] - P[r, 2:3]
        z[~(np.isfinite(d) & (z > 0) & (z < 6))] = np.inf              # (of several over it the lowest)
        sk = np.isfinite(z).any(1)
        i = i[np.arange(len(r)), z.argmin(1)]
        out[r[sk]] = np.minimum(self.dz[self.mv[i[sk]]], 0)
        r = r[~sk]
        near = self.index.near(P.min(0) - 1, P.max(0) + 1)
        f, w, _ = on_faces(P[r], self.T[near], UNDER, OVER, 0.02)
        on = f >= 0
        f[on] = near[f[on]]
        w = np.clip(w[on], 0, None)
        w /= w.sum(1, keepdims=True)
        v = self.M.F[self.f[f[on]]]
        out[r[on]] = (self.dz[v] * w).sum(1)
        r = r[~on]
        if feet and len(r) and self.edge_tree is not None:
            d, i = self.edge_tree.query(P[r, :2], distance_upper_bound=FOOT)
            i = np.where(np.isfinite(d), i, 0)
            h = self.edge[i, 2] - P[r, 2]
            ft = np.isfinite(d) & (h > 0) & (h < FOOT_DOWN)
            out[r[ft]] = np.minimum(self.edge[i[ft], 3], 0)
        dz[k], N[k] = out, nrm
        return dz, N


def write_shapes(L, lift, out):
    """The files of the road shapes (every detail, far copies and collision) with their vertices moved."""
    rep = {"shapes": 0, "corners": 0}
    for s in L.shapes + L.others:
        if s.group.split("/")[0] not in GROUPS or not lift.touches(L.bounds(s)):
            continue
        roads = s.group == GROUP

        def change(W, finest, N, U):
            dz, n = lift.at(W, roads)
            rep["corners"] += int((dz != 0).sum())
            new = None
            if N is not None and roads:
                k = np.isfinite(n[:, 0]) & (N[:, 2] > UP)            # (not those of the skirts)
                if k.any():
                    new = np.where(k[:, None], n, N)
            return dz, new, None
        data = moved(L.zi, s, change)
        if data is not None:
            out[s.file] = data
            rep["shapes"] += 1
    return rep


def cap_terrain(ter, q, T, T2, clear=CLEAR, step=0.25, passes=12):
    """The heights q (uint16) of the terrain ter lowered where it stands over the faces T (k, 3, 3), less clear m, that went
    down to T2. The four corners of a square share it by their weights (the least change)."""
    down = (T2[:, :, 2] < T[:, :, 2] - 0.005).any(1)
    T, T2 = T[down], np.concatenate([T2[down], T[down][:, :, 2:]], 2)
    P = [np.zeros((0, 4))]
    e = np.linalg.norm(T[:, [1, 2, 0], :2] - T[:, :, :2], axis=2).max(1)
    n = np.clip(np.ceil(e / step), 1, 40).astype(int)
    for k in np.unique(n):
        i, j = np.meshgrid(np.arange(k + 1), np.arange(k + 1), indexing="ij")
        i, j = i[i + j <= k] / k, j[i + j <= k] / k
        w = np.stack([1 - i - j, i, j], 1)
        P.append(np.einsum("sc,tci->tsi", w, T2[n == k]).reshape(-1, 4))
    P = np.concatenate(P)
    P = P[P[:, 2] < P[:, 3] - 0.005]
    x, y = (P[:, 0] - ter.x0) / ter.sq, (P[:, 1] - ter.y0) / ter.sq
    c, r = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64)
    ok = (c >= 0) & (r >= 0) & (c < q.shape[1] - 1) & (r < q.shape[0] - 1)
    P, x, y, c, r = P[ok], x[ok], y[ok], c[ok], r[ok]
    u, v = x - c, y - r
    W = np.stack([(1 - u) * (1 - v), u * (1 - v), (1 - u) * v, u * v], 1)
    I = np.stack([r * q.shape[1] + c, r * q.shape[1] + c + 1, (r + 1) * q.shape[1] + c, (r + 1) * q.shape[1] + c + 1], 1)
    at, inv = np.unique(I, return_inverse=True)
    inv = inv.reshape(-1, 4)
    h0 = q.ravel()[at] / 65535.0 * ter.maxh + ter.z0
    h, lim = h0.copy(), P[:, 2] - clear
    for _ in range(passes):
        over = (h[inv] * W).sum(1) - lim
        k = over > 0.002
        if not k.any():
            break
        d = np.zeros(len(at))
        np.maximum.at(d, inv[k], over[k][:, None] * W[k] / (W[k] ** 2).sum(1, keepdims=True))
        h -= d
    low = h < h0 - 0.005
    new = np.floor((h[low] - ter.z0) / ter.maxh * 65535.0)
    q.ravel()[at[low]] = np.clip(new, 0, 65535).astype(q.dtype)
    return {"terrain_lowered": int(low.sum()), "terrain_max": round(float((h0 - h).max(initial=0)), 2)}


def road_humps_step(root, report=None):
    """The step on a level's folder."""
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    L = LevelShapes(zi, lv)
    M = Mesh(*top_faces(L))
    print(f"road_humps: {len(M.F)} faces, {len(M.V)} vertices ({time.time() - t0:.0f} s)", flush=True)
    dz, rounds = correct(M)
    ter = Terrain(zi, lv)
    more, steps = road_steps.close(M, M.V[:, 2] + dz, pavement_faces(L), ter.at)
    dz += more
    rep = {"moved": int((dz != 0).sum()), "up": int((dz > 0).sum()), "max": round(float(np.abs(dz).max(initial=0)), 2),
           "rounds": rounds, "steps": steps}
    out = {}
    if rep["moved"]:
        lift = Lift(M, dz)
        rep.update(write_shapes(L, lift, out))
        q = ter.q.copy()
        rep.update(cap_terrain(ter, q, lift.T, lift.T2))
        out[ter.name] = ter.file(q)
        write_files(zi, out)
    rep["seconds"] = round(time.time() - t0)
    print("road_humps:", {k: v for k, v in rep.items() if k not in ("rounds", "steps")}, flush=True)
    if report:
        json.dump(rep, open(report, "w"), indent=1)
    return rep


if __name__ == "__main__":
    road_humps_step(*sys.argv[1:3])
