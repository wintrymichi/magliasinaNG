"""Windows, doors and garage doors set back into the wall (part of house_looks, for zones that are finished).

case_auto.py lays every opening on the wall: a picture 3 cm before it inside a frame that stands 4 cm out. Seen along a street the fronts
are flat. Here the wall gets a hole behind the frame, the picture goes DEPTH into it, and the inner sides of the frame and the top of the sill,
which are there already, are drawn out to it: they become the reveal. A hole has a dark plate behind it in the wall's own material, for the
distance where case_auto ends and the near level of the walls does not. No material, no object more; about ten triangles a window.

    test_work   what stands where the hole would go: a wall that covers the whole opening, nothing across the recess
    cut         the holes in the finest level of the walls (the coarse levels carry windows of their own)
    push_work   the pictures of case_auto's near level moved back"""
import numpy as np
import shapely

import cdae
import close_walls

DEPTH = 0.21                    # m from the wall's face to the picture
PLATE = 0.06                    # m from the picture to the plate behind it
LAYER = (-0.07, 0.035)          # m: the wall the opening lies on, seen from the picture (positive: outwards; mostly 3 to 4 cm behind it)
EDGE = 0.01                     # m the hole is wider than the picture: hidden by the frame
COVER = 0.97                    # of the opening that must be wall
GLASS = (46, 50, 56)            # the plate's tone, over the plaster's picture
KINDS = ("window", "door", "garage")


class Holes:
    """Openings: P middles, N outward directions, S (width, height)."""

    def __init__(self, P, N, S):
        self.P, self.N, self.S = P, N, S
        self.E = np.c_[-N[:, 1], N[:, 0], np.zeros(len(N))]
        self.E /= np.maximum(np.linalg.norm(self.E, axis=1, keepdims=True), 1e-9)
        r = np.c_[np.abs(self.E[:, :2]) * S[:, :1] / 2 + 0.2, S[:, 1] / 2]
        self.lo, self.hi = P - r, P + r

    def local(self, i, X):
        """Points X (..., 3) seen from opening i: along the wall, up, out of the wall."""
        d = X - self.P[i]
        return np.stack([d @ self.E[i], d[..., 2], d @ self.N[i]], -1)

    def around(self, lo, hi):
        """The openings in a box (two corners)."""
        k = (self.hi > lo).all(1) & (self.lo < hi).all(1)
        return Holes(self.P[k], self.N[k], self.S[k])

    def rect(self, i, wider=0.0):
        a, b = self.S[i] / 2 + wider
        return shapely.box(-a, -b, a, b)


    def runs(self, p, q, z0, z1, near=0.12):
        """The parts (from, to: 0..1) of a strip before a wall that no opening interrupts. p, q: ends (3,) of one of its edges, z0, z1: from where
        to where it reaches under and over that edge."""
        out = [(0.0, 1.0)]
        d = q - p
        ln = np.hypot(*d[:2])
        if not len(self.P) or ln < 1e-6:
            return out
        lo, hi = np.minimum(p, q), np.maximum(p, q)
        for i in np.flatnonzero((self.hi > lo + (0, 0, z0)).all(1) & (self.lo < hi + (0, 0, z1)).all(1)):
            a, b = self.local(i, np.stack([p, q]))
            if abs(a[2]) > near or abs(b[2]) > near:
                continue
            w, h = self.S[i] / 2
            t = np.sort((np.array([-w, w]) - a[0]) / (b[0] - a[0])) if abs(b[0] - a[0]) > 1e-6 else (0, 0)
            t0, t1 = np.clip(t, 0, 1)
            z = a[1] + (b[1] - a[1]) * (t0 + t1) / 2                       # the edge in the middle of the opening
            if t1 > t0 and z + z0 < h and z + z1 > -h:
                out = [r for u, v in out for r in ((u, min(v, t0)), (max(u, t1), v)) if r[1] - r[0] > 1e-3]
        return out


def _near(H, P):
    """[(opening, the triangles of P (k, 3, 3) round it)]"""
    if not len(P) or not len(H.P):
        return []
    lo, hi = P.min(1), P.max(1)
    tree = shapely.STRtree(shapely.box(lo[:, 0], lo[:, 1], hi[:, 0], hi[:, 1]))
    i, t = tree.query(shapely.box(H.lo[:, 0], H.lo[:, 1], H.hi[:, 0], H.hi[:, 1]))
    k = (lo[t, 2] < H.hi[i, 2]) & (hi[t, 2] > H.lo[i, 2])
    i, t = i[k], t[k]
    if not len(i):
        return []
    o = np.argsort(i, kind="stable")
    i, t = i[o], t[o]
    cut = np.flatnonzero(np.diff(i)) + 1
    return list(zip(i[np.r_[0, cut]].tolist(), np.split(t, cut)))


def _layers(H, i, P):
    """(which triangles P are walls the hole goes through, those of them the opening lies on, L their corners seen from the opening)."""
    L = H.local(i, P)
    n = np.cross(L[:, 1] - L[:, 0], L[:, 2] - L[:, 0])
    ln = np.maximum(np.linalg.norm(n, axis=1), 1e-12)
    flat = np.abs(n[:, 2]) > 0.985 * ln
    # how far out the plane of the triangle is at the middle of the opening
    out = np.where(flat, (n * L[:, 0]).sum(1) / np.where(flat, n[:, 2], 1.0), 9.0)
    through = flat & (out > -DEPTH - PLATE - 0.01) & (out < LAYER[1])
    return through, through & (out > LAYER[0]), L


def test_work(job):
    """(share of each opening the walls of a shape cover, numbers of the openings with something across their recess).
    job: (file, place, Holes, corners); corners: house_looks'."""
    f, pos, H, corners = job
    d = cdae.read(f)
    P = [np.zeros((0, 3, 3))]
    for m in cdae.finest_meshes(d):
        V, _, _, _, T, M = corners(m)
        P.append(V[T[M >= 0]].astype(float) + pos)
    P = np.concatenate(P)
    cover, blocked = {}, []
    for i, t in _near(H, P):
        through, on, L = _layers(H, i, P[t])
        r = H.rect(i)
        if on.any():
            with np.errstate(all="ignore"):
                poly = shapely.polygons(L[on][:, :, :2])
                a = shapely.area(shapely.intersection(shapely.union_all(shapely.buffer(poly[shapely.area(poly) > 1e-4], 0.004, join_style="mitre")), r))
            if a > 0:
                cover[i] = float(a / r.area)
        rest = L[~through]
        small = r.buffer(-0.03)
        for z in (-0.08, -DEPTH + 0.01):
            A, cut = close_walls.section(rest, z)
            if cut.any() and shapely.intersects(shapely.linestrings(A[cut]), small).any():
                blocked.append(i)
                break
    return cover, blocked


def cut_triangles(P, holes):
    """A triangle P (3, 2) without the rectangles: [(3, 2) triangles], counter-clockwise when P is."""
    left = shapely.difference(shapely.polygons(P), shapely.union_all(holes))
    out = []
    for g in shapely.get_parts(shapely.constrained_delaunay_triangles(left)) if not left.is_empty else ():
        q = np.array(g.exterior.coords)[:3]
        if g.area > 1e-5:
            out.append(q if shapely.is_ccw(g.exterior) else q[::-1])
    return out


def cut(d, pos, H, corners, put_back):
    """The holes cut into the walls of a decoded shape; how many triangles more. corners, put_back: house_looks'."""
    more = 0
    for m in cdae.finest_meshes(d):
        V, N, UV, C, T, M = corners(m)
        if not len(T):
            continue
        P = V[T].astype(float) + pos
        todo, plates = {}, []
        for i, t in _near(H, P):
            through, on, _ = _layers(H, i, P[t])
            through &= M[t] >= 0
            for j in t[through]:
                todo.setdefault(int(j), []).append(i)
            if (on & (M[t] >= 0)).any():
                # the plate has the look of the biggest triangle that carries the opening: one plate a hole, also where two walls lie in one plane
                k = t[on & (M[t] >= 0)]
                a = np.linalg.norm(np.cross(P[k, 1] - P[k, 0], P[k, 2] - P[k, 0]), axis=1)
                plates.append((i, int(k[a.argmax()])))
        if not todo:
            continue
        gone = np.zeros(len(T), bool)
        nv, nn, nu, nc, nt, nm, base = [], [], [], [], [], [], len(V)
        for j, his in todo.items():
            L = H.local(his[0], P[j])
            area = lambda a, b, c: (b[..., 0] - a[..., 0]) * (c[..., 1] - a[..., 1]) - (b[..., 1] - a[..., 1]) * (c[..., 0] - a[..., 0])
            A = area(*L[:, :2])
            if abs(A) < 1e-6:
                continue
            R = []
            for i in his:
                r = H.rect(i, EDGE)
                if i != his[0]:
                    q = H.local(his[0], H.P[i])
                    r = shapely.transform(r, lambda x, q=q: x + q[:2])
                R.append(r)
            if not shapely.intersects(shapely.union_all(R), shapely.polygons(L[:, :2])):
                continue
            tri = L[:, :2] if A > 0 else L[::-1, :2]
            tris = cut_triangles(tri, R)
            gone[j] = True
            v = T[j]
            for q in tris:
                q = q if A > 0 else q[::-1]
                w = np.stack([area(q, L[1, :2], L[2, :2]), area(L[0, :2], q, L[2, :2]), area(L[0, :2], L[1, :2], q)], -1) / A
                nv.append(w @ V[v]), nn.append(np.tile(N[v[0]], (3, 1))), nu.append(w @ UV[v])
                if C is not None:
                    nc.append(np.clip(np.round(w @ C[v].astype(float)), 0, 255))
                nt.append(np.arange(3) + base), nm.append(M[j])
                base += 3
        if not gone.any():
            continue
        for i, j in plates:
            a, b = H.S[i] / 2 + EDGE
            z = -H.N[i] * (DEPTH + PLATE)
            q = np.array([H.P[i] + H.E[i] * x + [0, 0, y] + z for x, y in ((-a, -b), (a, -b), (a, b), (-a, b))]) - pos
            v = T[j][0]
            nv.append(q), nn.append(np.tile(H.N[i], (4, 1))), nu.append(UV[v] + np.array([(0, 0), (a, 0), (a, b), (0, b)]))
            if C is not None:
                nc.append(np.tile((*GLASS, 255)[:C.shape[1]], (4, 1)))
            nt += [np.array([0, 2, 1]) + base, np.array([0, 3, 2]) + base]                 # (stored the other way round)
            nm += [M[j]] * 2
            base += 4
        grow(m, np.concatenate(nv), np.concatenate(nn), np.concatenate(nu), np.concatenate(nc) if C is not None else None)
        T2, M2 = np.concatenate([T[~gone], np.array(nt)]), np.concatenate([M[~gone], np.array(nm)])
        more += len(T2) - len(T)
        T2, M2 = lean(m, T2, M2)
        put_back(m, T2, M2, corners(m)[3], corners(m)[2])
    return more


def grow(m, V, N, UV, C):
    """Vertices added at the end of a decoded mesh."""
    T = np.arange(len(V) // 3 * 3).reshape(-1, 3)
    new = dict(verts=V.astype("<f4"), norms=N.astype("<f4"), tverts=UV.astype("<f4"))
    new["tangents"] = cdae.tangents(new["verts"], new["tverts"], new["norms"], T).astype("<f4")
    if C is not None:
        new["colors"] = C.astype(np.uint8)
    for name in ("verts", "tverts", "tverts2", "colors", "norms", "encodedNorms", "tangents"):
        n, size, data = m[name]
        if n:
            m[name] = (n + len(V), size, data + (new[name].tobytes() if name in new else bytes(size * len(V))))
    m["vertsPerFrame"] = m["verts"][0]


def lean(m, T, M):
    """The mesh without vertices nobody uses, equal ones joined; the triangles with their new numbers."""
    n = m["verts"][0]
    row = np.concatenate([np.frombuffer(m[k][2], np.uint8).reshape(n, -1) for k in ("verts", "tverts", "tverts2", "colors", "norms", "encodedNorms")
                          if m[k][0]], 1)
    used = np.unique(T)
    row = np.ascontiguousarray(row[used])
    _, first, inv = np.unique(row.view([("", np.void, row.shape[1])]).ravel(), return_index=True, return_inverse=True)
    order = np.argsort(first)                               # the vertices stay in their order: near ones lie together
    rank = np.empty(len(order), int)
    rank[order] = np.arange(len(order))
    keep = used[first[order]]
    for k in ("verts", "tverts", "tverts2", "colors", "norms", "encodedNorms", "tangents"):
        c, size, data = m[k]
        if c:
            m[k] = (len(keep), size, np.frombuffer(data, np.uint8).reshape(c, size)[keep].tobytes())
    m["vertsPerFrame"] = len(keep)
    to = np.zeros(n, int)
    to[used] = rank[inv.ravel()]
    return to[T], M


def push_work(job):
    """A shape of case_auto with its pictures moved back, frames and sills drawn out to them: (new bytes or None). Finest level only."""
    f, pos, H, corners = job
    d, changed = cdae.read(f), False
    for m in cdae.finest_meshes(d):
        V, N, _, _, T, _ = corners(m)
        if not len(T):
            continue
        P = V[T].astype(float) + pos
        move = np.zeros((len(V), 3))
        for i, t in _near(H, P):
            L, n = H.local(i, P[t]), N[T[t, 0]].astype(float)
            a, b = H.S[i] / 2
            face, up = n @ H.N[i], n[:, 2]
            x, y, z = L[..., 0], L[..., 1], L[..., 2]
            inside = (np.abs(x) < a + 0.012).all(1) & (np.abs(y) < b + 0.012).all(1)
            pic = (face > 0.95) & inside & (z > -0.02).all(1) & (z < 0.03).all(1)
            side = (np.abs(face) < 0.1) & (np.abs(z) < 0.5).all(1)
            jamb = side & (np.abs(up) < 0.1) & (np.abs(np.abs(x) - a) < 0.012).all(1) & (np.sign(x[:, 0]) * (n @ H.E[i]) < 0)
            head = side & (up < -0.9) & (np.abs(y - b) < 0.012).all(1) & (np.abs(x) < a + 0.012).all(1)
            sill = side & (up > 0.9) & (np.abs(y + b) < 0.03).all(1) & (np.abs(x) < a + 0.2).all(1)
            v = T[t[pic]].ravel()
            move[v] = -H.N[i] * DEPTH
            back = (jamb | head | sill)[:, None] & (z < 0.0) & (z > -0.03)
            # the frame's outer sides end 2 cm before the wall: down to it
            rim = side[:, None] & (z < 0.0) & (z > -0.03) & (np.abs(x) < a + 0.2) & (np.abs(y) < b + 0.25)
            move[T[t][rim]] = -H.N[i] * 0.04
            move[T[t][back]] = -H.N[i] * (DEPTH + 0.005)
        if move.any():
            m["verts"] = (len(V), 12, (V + move).astype("<f4").tobytes())
            changed = True
    return cdae.encode_raw(d) if changed else None
