"""Tools for the car models: surfaces as signed distance fields, a mesher, cuts along curves, panels with real gaps.

Everything is numpy, in Godot's axes: x right, y up, -z forwards, metres. Only the last part (`to_object`) needs Blender.
"""
import numpy as np

# --- curves and fields ---------------------------------------------------------------------------------------------


class Curve:
    """A smooth curve (natural cubic, no jump in curvature) through (t, value) points; straight on beyond the ends."""

    def __init__(self, *pts):
        p = np.array(pts, float)
        self.t, self.v = p[:, 0], p[:, 1]
        n = len(p)
        h = np.diff(self.t)
        a = np.eye(n)
        b = np.zeros(n)
        for i in range(1, n - 1):
            a[i, i - 1:i + 2] = h[i - 1], 2 * (h[i - 1] + h[i]), h[i]
            b[i] = 6 * ((self.v[i + 1] - self.v[i]) / h[i] - (self.v[i] - self.v[i - 1]) / h[i - 1])
        self.m = np.linalg.solve(a, b)
        self.h = h
        self.s0 = (self.v[1] - self.v[0]) / h[0] - h[0] * self.m[1] / 6
        self.s1 = (self.v[-1] - self.v[-2]) / h[-1] + h[-1] * self.m[-2] / 6

    def __call__(self, x):
        x = np.asarray(x, float)
        c = np.clip(x, self.t[0], self.t[-1])
        i = np.clip(np.searchsorted(self.t, c) - 1, 0, len(self.h) - 1)
        h = self.h[i]
        a = (self.t[i + 1] - c) / h
        b = 1 - a
        y = a * self.v[i] + b * self.v[i + 1] + ((a ** 3 - a) * self.m[i] + (b ** 3 - b) * self.m[i + 1]) * h * h / 6
        return y + np.minimum(x - self.t[0], 0) * self.s0 + np.maximum(x - self.t[-1], 0) * self.s1


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * t * (t * (t * 6 - 15) + 10)


def smax(a, b, r, p=2.35):
    """Both at once (cut), with an edge rounded by about r whose curvature starts softly."""
    u, v = a + r, b + r
    return np.minimum(np.maximum(u, v), 0) + (np.maximum(u, 0) ** p + np.maximum(v, 0) ** p) ** (1 / p) - r


def smin(a, b, r, p=2.35):
    return -smax(-a, -b, r, p)


def poly(pts, r=0.0):
    """Distance to a closed polygon, negative inside, with corners rounded by r."""
    a = np.array(pts, float)
    if r > 0:
        a = _inset(a, r)
    b = np.roll(a, -1, 0)

    def f(u, v):
        u, v = np.asarray(u, float), np.asarray(v, float)
        shape = np.broadcast(u, v).shape
        q = np.stack([np.broadcast_to(u, shape).ravel(), np.broadcast_to(v, shape).ravel()], 1)
        best = np.full(len(q), 1e9)
        inside = np.zeros(len(q), bool)
        for i in range(len(a)):
            e = b[i] - a[i]
            w = q - a[i]
            t = np.clip(w @ e / (e @ e + 1e-18), 0, 1)
            best = np.minimum(best, ((w - t[:, None] * e) ** 2).sum(1))
            c = (a[i][1] > q[:, 1]) != (b[i][1] > q[:, 1])
            if e[1] != 0:
                inside ^= c & (q[:, 0] < e[0] * (q[:, 1] - a[i][1]) / e[1] + a[i][0])
        d = np.sqrt(best)
        return (np.where(inside, -d, d) - r).reshape(shape)
    return f


def _inset(a, r):
    area = 0.5 * np.sum(a[:, 0] * np.roll(a[:, 1], -1) - np.roll(a[:, 0], -1) * a[:, 1])
    s = np.sign(area)
    e0 = a - np.roll(a, 1, 0)
    e1 = np.roll(a, -1, 0) - a
    e0 /= np.linalg.norm(e0, axis=1)[:, None]
    e1 /= np.linalg.norm(e1, axis=1)[:, None]
    n0 = s * np.stack([-e0[:, 1], e0[:, 0]], 1)
    n1 = s * np.stack([-e1[:, 1], e1[:, 0]], 1)
    m = n0 + n1
    m /= np.maximum((m * n0).sum(1), 0.25)[:, None]
    return a + m * r


def loop(pts, n=14, closed=True):
    """Points on a smooth curve through pts (Catmull-Rom)."""
    p = np.array(pts, float)
    k = len(p)
    out = []
    for i in range(k if closed else k - 1):
        g = (lambda j: p[j % k]) if closed else (lambda j: p[min(max(j, 0), k - 1)])
        a, b, c, d = g(i - 1), g(i), g(i + 1), g(i + 2)
        for t in np.arange(n) / n:
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    if not closed:
        out.append(p[-1])
    return np.array(out)


# solids: P is (n, 3)
def box(P, c, half, r=0.0, rot=None):
    q = P - np.asarray(c, float)
    if rot is not None:
        q = q @ rot
    q = np.abs(q) - (np.asarray(half, float) - r)
    return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0) - r


def ball(P, c, rad):
    """Ellipsoid (about a distance)."""
    q = P - np.asarray(c, float)
    rad = np.asarray(rad, float) * np.ones(3)
    k0 = np.linalg.norm(q / rad, axis=1)
    k1 = np.linalg.norm(q / rad ** 2, axis=1)
    return k0 * (k0 - 1) / np.maximum(k1, 1e-9)


def rod(P, a, b, r, r2=None):
    a, b = np.asarray(a, float), np.asarray(b, float)
    t = np.clip((P - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)
    return np.linalg.norm(P - a - t[:, None] * (b - a), axis=1) - (r if r2 is None else r + (r2 - r) * t)


def rot(ax=0.0, ay=0.0, az=0.0):
    """Turn about x, then y, then z (degrees)."""
    ax, ay, az = np.radians([ax, ay, az])
    x = np.array([[1, 0, 0], [0, np.cos(ax), -np.sin(ax)], [0, np.sin(ax), np.cos(ax)]])
    y = np.array([[np.cos(ay), 0, np.sin(ay)], [0, 1, 0], [-np.sin(ay), 0, np.cos(ay)]])
    z = np.array([[np.cos(az), -np.sin(az), 0], [np.sin(az), np.cos(az), 0], [0, 0, 1]])
    return z @ y @ x


# --- meshes --------------------------------------------------------------------------------------------------------


def gradient(f, P, e=4e-4):
    k = np.array([[1, -1, -1], [-1, -1, 1], [-1, 1, -1], [1, 1, 1]], float)
    g = sum(d * f(P + d * e)[:, None] for d in k)
    return g / (4 * e)


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def project(f, P, steps=4, keep_x=None):
    P = P.copy()
    for _ in range(steps):
        g = gradient(f, P)
        if keep_x is not None:
            g[keep_x, 0] = 0
        P -= np.clip(f(P) / np.maximum((g * g).sum(1), 0.05), -0.02, 0.02)[:, None] * g
    return P


def nets(f, lo, hi, h, half=False, relax=3):
    """Mesh of f = 0 (surface nets, then every point is put on the surface). half: only x >= 0, open at x = 0."""
    lo, hi = np.array(lo, float), np.array(hi, float)
    if half:
        lo[0] = -h / 2
    n = np.ceil((hi - lo) / h).astype(int) + 1
    n = ((n + 3) // 4) * 4 + 1
    ax = [lo[i] + h * np.arange(n[i]) for i in range(3)]
    # only where the surface is near
    nb = (n - 1) // 4
    c = np.stack(np.meshgrid(*[lo[i] + h * (4 * np.arange(nb[i]) + 2) for i in range(3)], indexing="ij"), -1).reshape(-1, 3)
    near = (np.abs(f(c)) < h * 2 * 1.75 * 1.7).reshape(nb)
    m = np.zeros(n, bool)
    for i, j, k in np.ndindex(5, 5, 5):
        m[i:i + 4 * nb[0]:4, j:j + 4 * nb[1]:4, k:k + 4 * nb[2]:4] |= near
    I = np.argwhere(m)
    v = np.full(n, np.nan)
    v[m] = f(np.stack([ax[d][I[:, d]] for d in range(3)], 1))
    s = v < 0
    # cells the surface passes through
    corners = [(i, j, k) for i in (0, 1) for j in (0, 1) for k in (0, 1)]
    sl = lambda c: tuple(slice(c[d], n[d] - 1 + c[d]) for d in range(3))
    cnt = sum(s[sl(c)].astype(int) for c in corners)
    ok = ~np.isnan(sum(v[sl(c)] for c in corners))
    cell = ok & (cnt > 0) & (cnt < 8)
    ci = np.argwhere(cell)
    idx = np.full(n - 1, -1)
    idx[cell] = np.arange(len(ci))
    P = np.zeros((len(ci), 3))
    w = np.zeros(len(ci))
    for a in corners:
        for d in range(3):
            if a[d]:
                continue
            b = list(a)
            b[d] = 1
            va = v[tuple((ci + a).T)]
            vb = v[tuple((ci + b).T)]
            x = (va < 0) != (vb < 0)
            t = np.where(x, va / np.where(x, va - vb, 1), 0)
            p = np.tile(np.array(a, float), (len(ci), 1))
            p[:, d] = t
            P += p * x[:, None]
            w += x
    P = lo + h * (ci + P / w[:, None])
    quads = []
    for d in range(3):
        u, q = (d + 1) % 3, (d + 2) % 3
        a = [slice(None)] * 3
        b = [slice(None)] * 3
        a[d], b[d] = slice(0, -1), slice(1, None)
        for r in (u, q):
            a[r] = b[r] = slice(1, -1)
        sa, sb = s[tuple(a)], s[tuple(b)]
        good = (sa != sb) & ~np.isnan(v[tuple(a)] + v[tuple(b)])
        e = np.argwhere(good)
        flip = sb[good]
        e[:, u] += 1
        e[:, q] += 1
        cs = []
        for du, dq in ((-1, -1), (0, -1), (0, 0), (-1, 0)):
            k = e.copy()
            k[:, u] += du
            k[:, q] += dq
            cs.append(idx[tuple(k.T)])
        cs = np.stack(cs, 1)
        cs[flip] = cs[flip][:, ::-1]
        if half:
            cs = cs[~(ci[cs, 0] == 0).all(1)]
        quads.append(cs)
    Q = np.concatenate(quads)
    Q = Q[(Q >= 0).all(1)]
    mid = ci[:, 0] == 0 if half else None
    if half:
        P[mid, 0] = 0
    P = project(f, P, 4, mid)
    T = tri(P, Q)
    for _ in range(relax):
        P = slide(f, P, T, mid)
    T = tri(P, Q)
    return P, T


def tri(P, Q):
    a = ((P[Q[:, 0]] - P[Q[:, 2]]) ** 2).sum(1) <= ((P[Q[:, 1]] - P[Q[:, 3]]) ** 2).sum(1)
    A, B = Q[a], Q[~a]
    return np.concatenate([A[:, [0, 1, 2]], A[:, [0, 2, 3]], B[:, [0, 1, 3]], B[:, [1, 2, 3]]])


def slide(f, P, T, mid=None, k=0.5):
    """Evens the triangles out without leaving the surface."""
    s = np.zeros_like(P)
    w = np.zeros(len(P))
    for a, b in ((0, 1), (1, 2), (2, 0)):
        for i, j in ((a, b), (b, a)):
            np.add.at(s, T[:, i], P[T[:, j]])
            np.add.at(w, T[:, i], 1)
    d = s / np.maximum(w, 1)[:, None] - P
    if mid is not None:
        d[mid, 0] = 0
    return project(f, P + d * k, 2, mid)


class Shell:
    """The skin of the car's half with a label for every triangle; `cut` gives a part of it another label."""

    def __init__(self, f, lo, hi, h, first="body", half=True):
        self.f = f
        self.P, self.T = nets(f, lo, hi, h, half=half)
        self.L = np.array([first] * len(self.T), dtype=object)
        self.locked = np.zeros(len(self.P), bool)

    def normals(self, P=None):
        return unit(gradient(self.f, self.P if P is None else P))

    def cut(self, label, field, among=None, snap=0.22):
        P, T = self.P, self.T
        allowed = np.ones(len(T), bool) if among is None else np.isin(self.L, among if isinstance(among, (list, tuple)) else [among])
        s = field(P)
        s[np.abs(s) < 1e-7] = 0
        E = np.sort(np.concatenate([T[allowed][:, [0, 1]], T[allowed][:, [1, 2]], T[allowed][:, [2, 0]]]), 1)
        if len(E) == 0:
            return
        E = np.unique(E, axis=0)
        x = E[s[E[:, 0]] * s[E[:, 1]] < 0]
        if len(x):
            t = self._root(field, P[x[:, 0]], P[x[:, 1]])
            # points close to the curve move onto it
            cand = np.concatenate([np.stack([x[:, 0], x[:, 1], t], 1)[t < snap], np.stack([x[:, 1], x[:, 0], 1 - t], 1)[t > 1 - snap]])
            if len(cand):
                cand = cand[np.argsort(cand[:, 2])]
                i, j = cand[:, 0].astype(int), cand[:, 1].astype(int)
                free = ~self.locked[i] & ~((P[i, 0] == 0) & (P[j, 0] != 0))
                cand, i, j = cand[free], i[free], j[free]
                _, first = np.unique(i, return_index=True)
                i, j, t = i[first], j[first], cand[first, 2]
                P[i] = project(self.f, P[i] + (P[j] - P[i]) * t[:, None], 1, P[i, 0] == 0)
                s[i] = 0
                self.locked[i] = True
            x = E[s[E[:, 0]] * s[E[:, 1]] < 0]
        if len(x):
            t = self._root(field, P[x[:, 0]], P[x[:, 1]])[:, None]
            new = P[x[:, 0]] * (1 - t) + P[x[:, 1]] * t
            both = (P[x[:, 0], 0] == 0) & (P[x[:, 1], 0] == 0)
            new = project(self.f, new, 1, both)
            P, T, src = split_edges(P, T, x, new)
            self.P, self.T, self.L, allowed = P, T, self.L[src], allowed[src]
            s = np.concatenate([s, np.zeros(len(new))])
            self.locked = np.concatenate([self.locked, np.ones(len(new), bool)])
        st = s[T]
        side = np.where(np.abs(st).max(1) > 0, st[np.arange(len(T)), np.abs(st).argmax(1)], field(P[T].mean(1)))
        self.L[allowed & (side < 0)] = label

    @staticmethod
    def _root(field, A, B):
        a, b = np.zeros(len(A)), np.ones(len(A))
        fa = field(A)
        for _ in range(12):
            m = (a + b) / 2
            fm = field(A + (B - A) * m[:, None])
            left = (fm < 0) == (fa < 0)
            a = np.where(left, m, a)
            b = np.where(left, b, m)
        return (a + b) / 2

    def part(self, labels):
        """(P, T) of the triangles with these labels, points renumbered. Slivers stay: without them there would be cracks."""
        labels = [labels] if isinstance(labels, str) else labels
        t = self.T[np.isin(self.L, labels)]
        u, inv = np.unique(t, return_inverse=True)
        return self.P[u], inv.reshape(-1, 3)


def border(T):
    """Edges with a triangle on one side only, along that triangle's direction."""
    e = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
    n = int(T.max()) + 1 if len(T) else 1
    k = e[:, 0].astype(np.int64) * n + e[:, 1]
    r = e[:, 1].astype(np.int64) * n + e[:, 0]
    return e[~np.isin(k, r)]


def inward(P, N, T):
    """For the points on the border: the direction into the part, in the surface; and the border's edges."""
    b = border(T)
    b = b[~((np.abs(P[b[:, 0], 0]) < 1e-9) & (np.abs(P[b[:, 1], 0]) < 1e-9))]       # the car's middle is no border
    d = np.zeros_like(P)
    e = P[b[:, 1]] - P[b[:, 0]]
    for k in (0, 1):
        np.add.at(d, b[:, k], unit(np.cross(N[b[:, k]], e)))
    onmid = np.abs(P[:, 0]) < 1e-9
    d[onmid, 0] = 0
    ln = np.linalg.norm(d, axis=1)
    d = unit(d) * np.clip(2 / np.maximum(ln, 1e-6), 1, 1.35)[:, None]
    return d, b


class Mesh:
    """Triangles with normals, by material."""

    def __init__(self):
        self.items = []                       # (material, P, N, T, uv or None)

    def add(self, mat, P, N, T, uv=None):
        if len(T):
            self.items.append((mat, np.asarray(P, float), np.asarray(N, float), np.asarray(T, int), uv))
        return self

    def merge(self, other, M=None, at=(0, 0, 0), mats=None):
        M = np.eye(3) if M is None else np.asarray(M, float)
        for m, P, N, T, uv in other.items:
            T2 = T[:, ::-1] if np.linalg.det(M) < 0 else T
            self.items.append(((mats or {}).get(m, m), P @ M.T + np.asarray(at, float), unit(N @ np.linalg.inv(M)), T2, uv))
        return self

    def mirrored(self):
        """This and its mirror image on the other side of the car."""
        out = Mesh()
        out.items = list(self.items)
        return out.merge(self, np.diag([-1.0, 1, 1]))

    def count(self):
        return sum(len(i[3]) for i in self.items)

    def by_material(self):
        out = {}
        for m, P, N, T, uv in self.items:
            o = out.setdefault(m, [[], [], [], [], 0])
            o[0].append(P)
            o[1].append(N)
            o[2].append(T + o[4])
            o[3].append(np.column_stack([.5 + P[:, 2] * 1e-3, .985 + (P[:, 1] + P[:, 0]) * 1e-3]) if uv is None else uv)
            o[4] += len(P)
        return {m: tuple(np.concatenate(o[i]) for i in range(4)) for m, o in out.items()}


def panel(mesh, mat, P, T, f, gap=0.0017, soft=0.0022, depth=0.016, floor=0.007, dark="gap", sink=0.0, mapped=None, shade=None):
    """A piece of sheet metal: its border moves back from the cut, is rounded and goes down into the gap.
    shade: the place in the picture for the turned-in edge."""
    N = unit(gradient(f, P))
    P = P - N * sink
    d, b = inward(P, N, T)
    on = np.zeros(len(P), bool)
    on[b] = True
    Q = P.copy()
    Q[on] += d[on] * (gap + soft)
    if mapped:
        mapped(mesh, mat, Q, N, T)
    else:
        mesh.add(mat, Q, N, T)
    ids = np.flatnonzero(on)
    if not len(ids):
        return
    re = np.full(len(P), -1)
    re[ids] = np.arange(len(ids))
    p, n, dd = P[ids], N[ids], d[ids]
    u = unit(dd)
    strip(mesh, mat, [(p + dd * (gap + soft), n), (p + dd * gap - n * soft, unit(n * .25 - u))], re[b], shade)
    rings = [(p + dd * gap - n * soft, -u), (p + dd * gap - n * depth, -u)]
    if floor:
        rings += [(p - dd * floor - n * depth, unit(n - u))]
    strip(mesh, dark, rings, re[b])


def strip(mesh, mat, rings, b, at=None):
    """Joins rings of points (P, N) along the border edges b."""
    k = len(rings[0][0])
    P = np.concatenate([r[0] for r in rings])
    N = np.concatenate([r[1] for r in rings])
    T = []
    for i in range(len(rings) - 1):
        a, c = b[:, 0] + i * k, b[:, 1] + i * k
        T += [np.stack([a, a + k, c], 1), np.stack([c, a + k, c + k], 1)]
    T = np.concatenate(T)
    mesh.add(mat, P, N, orient(P, N, T), None if at is None else np.tile(np.asarray(at, float), (len(P), 1)))


def orient(P, N, T):
    g = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
    bad = (g * N[T].sum(1)).sum(1) < 0
    T = T.copy()
    T[bad] = T[bad][:, ::-1]
    return T


def reduce(P, T, f, turn=9.0, longest=.075, straight=.0006, rounds=110, seed=1, L=None):
    """Fewer triangles by joining neighbouring points. It stops where the surface turns more than `turn` degrees between
    two points or an edge would be longer than `longest`: so reflections stay true, and dents can bend the part.
    With L, a number for each triangle, the line between two numbers is kept like a border; returns (P, T, L)."""
    P, T = P.copy(), T.copy()
    N = unit(gradient(f, P))
    rnd = np.random.default_rng(seed)
    cosmax = np.cos(np.radians(turn))
    idle = 0
    # points on a line of the bodywork stay on it: a ragged crease shows from far away
    line = np.full(len(P), -1)
    for k, q in enumerate(getattr(f, "lines", ())):
        line[(np.abs(q(P)) < 5e-4) & (np.abs(N[:, 1]) < .75)] = k
    fails = np.zeros(len(P))
    for _ in range(rounds):
        n = len(P)
        e = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
        E, back, cnt = np.unique(np.sort(e, 1), axis=0, return_inverse=True, return_counts=True)
        isb = cnt == 1
        rim = np.zeros(n, bool)
        rim[E[isb]] = True
        if L is not None:
            lo, hi, l3 = np.full(len(E), 1 << 30), np.full(len(E), -1), np.tile(L, 3)
            np.minimum.at(lo, back.ravel(), l3)
            np.maximum.at(hi, back.ravel(), l3)
            isb |= lo != hi
        be = E[isb]
        onb = np.zeros(n, int)
        np.add.at(onb, be.ravel(), 1)
        # along the border: how far a point lies from the line between its two neighbours
        v = np.concatenate([be, be[:, ::-1]])
        v = v[np.argsort(v[:, 0], kind="stable")]
        first = np.searchsorted(v[:, 0], np.arange(n))
        last = np.searchsorted(v[:, 0], np.arange(n), side="right") - 1
        two = onb == 2
        sag = np.zeros(n)
        A, B = P[v[first[two], 1]], P[v[last[two], 1]]
        w = P[two] - A
        d = unit(B - A)
        sag[two] = np.linalg.norm(w - (w * d).sum(1)[:, None] * d, axis=1)
        far = np.linalg.norm(P[E[:, 0]] - P[E[:, 1]], axis=1)
        c = (N[E[:, 0]] * N[E[:, 1]]).sum(1)
        ok = (far < longest) & (c > cosmax) & (cnt <= 2)
        cand = []
        for i, j in ((0, 1), (1, 0)):                 # j goes into i
            J = E[:, j]
            free = np.where(onb[J] == 0, True, isb & (onb[J] == 2) & (sag[J] < straight))
            q = ok & free & ((line[J] < 0) | (line[J] == line[E[:, i]]))
            cand.append(np.column_stack([E[q][:, i], J[q], np.flatnonzero(q)]))
        cand = np.concatenate(cand)
        if not len(cand):
            break
        k = cand[:, 2]
        rank = (far[k] + .0005) * (1 + ((1 - c[k]) / (1 - cosmax)) * 2) * rnd.uniform(.75, 1.33, len(k)) * (1 + fails[cand[:, 1]])
        order = np.argsort(rank)
        cand = cand[order]
        rk = np.arange(len(cand))
        # only those that are the best round about, so that no two touch
        v = np.full(n, len(cand))
        np.minimum.at(v, cand[:, 1], rk)
        np.minimum.at(v, cand[:, 0], rk)
        for _ in range(1):
            w = v.copy()
            np.minimum.at(w, E[:, 0], v[E[:, 1]])
            np.minimum.at(w, E[:, 1], v[E[:, 0]])
            v = w
        pick = cand[v[cand[:, 1]] == rk]
        # the triangles round j after the move
        to = np.arange(n)
        to[pick[:, 1]] = pick[:, 0]
        touched = to[T] != T
        tr = np.flatnonzero(touched.any(1))
        old = T[tr]
        new = to[old]
        dead = (new[:, 0] == new[:, 1]) | (new[:, 1] == new[:, 2]) | (new[:, 2] == new[:, 0])
        g = np.cross(P[new[:, 1]] - P[new[:, 0]], P[new[:, 2]] - P[new[:, 0]])
        ed = np.stack([np.linalg.norm(P[new[:, a]] - P[new[:, b]], axis=1) for a, b in ((0, 1), (1, 2), (2, 0))], 1).max(1)
        g0 = np.cross(P[old[:, 1]] - P[old[:, 0]], P[old[:, 2]] - P[old[:, 0]])
        ed0 = np.stack([np.linalg.norm(P[old[:, a]] - P[old[:, b]], axis=1) for a, b in ((0, 1), (1, 2), (2, 0))], 1).max(1)
        ln = np.linalg.norm(g, axis=1)
        q1, q0 = ln / np.maximum(ed, 1e-9) ** 2, np.linalg.norm(g0, axis=1) / np.maximum(ed0, 1e-9) ** 2
        mn = unit(N[new].sum(1))
        bad = ~dead & (((g * mn).sum(1) < .75 * ln) | ((q1 < .16) & (q1 < q0)) | (ed > longest * 1.12))
        who = old[np.arange(len(tr)), touched[tr].argmax(1)]
        no = np.zeros(n, bool)
        no[who[bad]] = True
        # exactly the triangles of the edge may vanish
        gone = np.zeros(n, int)
        np.add.at(gone, who[dead], 1)
        no |= gone > np.where(rim, 1, 2)
        fails[no] = fails[no] * 2 + 1
        pick = pick[~no[pick[:, 1]]]
        if len(pick) < max(2, n // 2000):
            idle += 1
            if idle > 12:
                break
        if not len(pick):
            continue
        to = np.arange(n)
        to[pick[:, 1]] = pick[:, 0]
        T = to[T]
        whole = (T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 2] != T[:, 0])
        T = T[whole]
        L = None if L is None else L[whole]
        u, inv = np.unique(T, return_inverse=True)
        P, N, T, fails, line = P[u], N[u], inv.reshape(-1, 3), fails[u], line[u]
    return (P, T) if L is None else (P, T, L)


def split_edges(P, T, x, new):
    """Puts a new point on every edge of x; returns points, triangles and from which old triangle each comes."""
    k0 = len(P)
    P = np.concatenate([P, new])
    key = x[:, 0].astype(np.int64) * 10_000_000 + x[:, 1]
    order = np.argsort(key)
    key = key[order]

    def mid(a, b):
        k = np.minimum(a, b).astype(np.int64) * 10_000_000 + np.maximum(a, b)
        p = np.clip(np.searchsorted(key, k), 0, len(key) - 1)
        return np.where(key[p] == k, k0 + order[p], -1)
    M = np.stack([mid(T[:, 0], T[:, 1]), mid(T[:, 1], T[:, 2]), mid(T[:, 2], T[:, 0])], 1)
    n = (M >= 0).sum(1)
    who = np.arange(len(T))
    out, src = [T[n == 0]], [who[n == 0]]
    for r in range(3):
        a, b, c = r, (r + 1) % 3, (r + 2) % 3
        q = (n == 1) & (M[:, a] >= 0)
        A, B, C, m = T[q, a], T[q, b], T[q, c], M[q, a]
        out += [np.stack([A, m, C], 1), np.stack([m, B, C], 1)]
        src += [who[q]] * 2
        q = (n == 2) & (M[:, b] < 0)
        A, B, C, m, k = T[q, a], T[q, b], T[q, c], M[q, a], M[q, c]
        sh = ((P[m] - P[C]) ** 2).sum(1) < ((P[B] - P[k]) ** 2).sum(1)
        out += [np.stack([A, m, k], 1), np.where(sh[:, None], np.stack([m, B, C], 1), np.stack([m, B, k], 1)),
                np.where(sh[:, None], np.stack([m, C, k], 1), np.stack([B, C, k], 1))]
        src += [who[q]] * 3
    q = n == 3
    A, B, C = T[q].T
    m, k, l = M[q].T
    out += [np.stack(v, 1) for v in ((A, m, l), (m, B, k), (l, k, C), (m, k, l))]
    src += [who[q]] * 4
    return P, np.concatenate(out), np.concatenate(src)


def solid(mat, f, lo, hi, h, mesh=None, half=False, relax=2, turn=20.0, longest=.2):
    """A part from its distance field."""
    P, T = nets(f, lo, hi, h, half, relax)
    P, T = reduce(P, T, f, turn, longest)
    m = mesh if mesh is not None else Mesh()
    return m.add(mat, P, unit(gradient(f, P)), T)


def lathe(mat, prof, n, mesh=None, smooth_deg=35.0, axis=0):
    """A profile [(along the axle, radius)] turned round the x axis; edges sharper than smooth_deg stay edges."""
    p = np.array(prof, float)
    m = mesh if mesh is not None else Mesh()
    seg = np.diff(p, axis=0)
    ns = unit(np.stack([-seg[:, 1], seg[:, 0]], 1))          # outward for a profile that runs along +x on the outside
    a = np.arange(n + 1) / n * 2 * np.pi
    ca, sa = np.cos(a), np.sin(a)
    for i in range(len(seg)):
        if np.allclose(seg[i], 0):
            continue
        nn = []
        for j, k in ((i - 1, i), (i + 1, i)):
            v = ns[i]
            if 0 <= j < len(seg) and ns[j] @ ns[i] > np.cos(np.radians(smooth_deg)):
                v = unit(ns[i] + ns[j])
            nn.append(v)
        P, N = [], []
        for q, v in ((p[i], nn[0]), (p[i + 1], nn[1])):
            P.append(np.stack([np.full(n + 1, q[0]), q[1] * ca, q[1] * sa], 1))
            N.append(np.stack([np.full(n + 1, v[0]), v[1] * ca, v[1] * sa], 1))
        P, N = np.concatenate(P), np.concatenate(N)
        k = np.arange(n)
        T = np.concatenate([np.stack([k, k + 1, k + n + 1], 1), np.stack([k + 1, k + n + 2, k + n + 1], 1)])
        uv = np.stack([np.tile(a / (2 * np.pi), 2), np.repeat([0.0, 1.0], n + 1)], 1)
        ar = np.linalg.norm(np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]), axis=1)
        T = T[ar > 1e-12]
        m.add(mat, P, N, orient(P, N, T), uv)
    return m


def tube(mat, path, r, n=10, mesh=None, closed=False, caps=True):
    """A round bar along points; r may be one number or one for each point."""
    p = np.array(path, float)
    r = np.broadcast_to(np.asarray(r, float), (len(p),))
    if closed:
        t = unit(np.roll(p, -1, 0) - np.roll(p, 1, 0))
    else:
        t = unit(np.gradient(p, axis=0))
    u = np.zeros_like(p)
    ref = np.array([0, 1.0, 0]) if abs(t[0][1]) < 0.9 else np.array([1.0, 0, 0])
    u[0] = unit(np.cross(t[0], ref))
    for i in range(1, len(p)):
        u[i] = unit(u[i - 1] - t[i] * (u[i - 1] @ t[i]))
    v = np.cross(t, u)
    a = np.arange(n) / n * 2 * np.pi
    N = (u[:, None] * np.cos(a)[None, :, None] + v[:, None] * np.sin(a)[None, :, None])
    P = p[:, None] + N * r[:, None, None]
    k = len(p)
    T = []
    for i in range(k if closed else k - 1):
        for j in range(n):
            q = [i * n + j, i * n + (j + 1) % n, ((i + 1) % k) * n + (j + 1) % n, ((i + 1) % k) * n + j]
            T += [[q[0], q[1], q[2]], [q[0], q[2], q[3]]]
    m = mesh if mesh is not None else Mesh()
    P, N, T = P.reshape(-1, 3), N.reshape(-1, 3), np.array(T)
    m.add(mat, P, N, orient(P, N, T))
    if caps and not closed:
        for e, s in ((0, -1), (k - 1, 1)):
            Pc = np.concatenate([p[e][None], P[e * n:e * n + n]])
            Nc = np.tile(t[e] * s, (n + 1, 1))
            Tc = np.array([[0, 1 + j, 1 + (j + 1) % n] for j in range(n)])
            m.add(mat, Pc, Nc, orient(Pc, Nc, Tc))
    return m


def slab(mat, c, half, r=0.004, R=None, mesh=None, seg=1, front=True):
    """A box with bevelled edges whose shading makes them look round (44 triangles); without `front` its +z side is open."""
    half = np.asarray(half, float)
    r = min(r, half.min() * 0.9)
    P, N, idx = [], [], {}
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                s = np.array([sx, sy, sz])
                for ax in range(3):
                    p = s * (half - r)
                    p[ax] = s[ax] * half[ax]
                    n = np.zeros(3)
                    n[ax] = s[ax]
                    idx[(sx, sy, sz, ax)] = len(P)
                    P.append(p)
                    N.append(n)
    T = []
    for ax in range(3):
        u, v = (ax + 1) % 3, (ax + 2) % 3
        for s in (-1, 1):
            if ax == 2 and s == 1 and not front:
                continue
            q = []
            for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                k = [0, 0, 0]
                k[ax], k[u], k[v] = s, a, b
                q.append(idx[(*k, ax)])
            T += [[q[0], q[1], q[2]], [q[0], q[2], q[3]]]
        for a in (-1, 1):                               # the edges along ax
            for b in (-1, 1):
                k0, k1 = [0, 0, 0], [0, 0, 0]
                k0[ax], k1[ax] = -1, 1
                k0[u] = k1[u] = a
                k0[v] = k1[v] = b
                q = [idx[(*k0, u)], idx[(*k1, u)], idx[(*k1, v)], idx[(*k0, v)]]
                T += [[q[0], q[1], q[2]], [q[0], q[2], q[3]]]
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                T.append([idx[(sx, sy, sz, ax)] for ax in range(3)])
    P, N, T = np.array(P), np.array(N), np.array(T)
    T = orient(P, N, T)
    R = np.eye(3) if R is None else R
    out = mesh if mesh is not None else Mesh()
    return out.add(mat, P @ R.T + np.asarray(c, float), N @ R.T, T)


def march(f, O, D, far=3.0):
    """Where rays from outside first meet the surface."""
    O = np.atleast_2d(np.asarray(O, float))
    D = unit(np.broadcast_to(np.asarray(D, float), O.shape))
    t = np.zeros(len(O))
    for _ in range(160):
        t += np.clip(f(O + D * t[:, None]), -0.05, 0.1) * 0.6
        t = np.minimum(t, far)
    return O + D * t[:, None]


# --- Blender -------------------------------------------------------------------------------------------------------


def to_object(name, mesh, materials, collection=None, at=(0, 0, 0)):
    """Makes a Blender object (its axes: x right, y forwards, z up) whose origin is `at`."""
    import bpy
    items = mesh.by_material()
    P, N, T, U, mi = [], [], [], [], []
    k = 0
    names = [m for m in items]
    for i, m in enumerate(names):
        p, n, t, u = items[m]
        P.append(p)
        N.append(n)
        T.append(t + k)
        U.append(u)
        mi.append(np.full(len(t), i))
        k += len(p)
    P, N, T, U, mi = (np.concatenate(a) for a in (P, N, T, U, mi))
    _, once = np.unique(np.sort(T, 1), axis=0, return_index=True)      # no triangle twice
    once.sort()
    T, mi = T[once], mi[once]
    to = lambda a: np.stack([a[:, 0], -a[:, 2], a[:, 1]], 1)
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(P))
    me.vertices.foreach_set("co", to(P - np.asarray(at, float)).astype(np.float32).ravel())
    me.loops.add(len(T) * 3)
    me.loops.foreach_set("vertex_index", T.astype(np.int32).ravel())
    me.polygons.add(len(T))
    me.polygons.foreach_set("loop_start", np.arange(0, len(T) * 3, 3, dtype=np.int32))
    me.polygons.foreach_set("material_index", mi.astype(np.int32))
    for m in names:
        me.materials.append(materials(m))
    uv = me.uv_layers.new(name="UVMap")
    uv.data.foreach_set("uv", U[T.ravel()].astype(np.float32).ravel())
    me.update(calc_edges=True)
    me.polygons.foreach_set("use_smooth", np.ones(len(T), bool))
    me.normals_split_custom_set_from_vertices(to(unit(N)).astype(np.float32))
    o = bpy.data.objects.new(name, me)
    o.location = (at[0], -at[2], at[1])
    (collection or bpy.context.scene.collection).objects.link(o)
    return o
