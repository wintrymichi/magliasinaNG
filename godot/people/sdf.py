"""Shapes as distance fields (numpy): soft unions make faces, hands and clothes out of a few balls and limbs.

A shape is a function of points (n, 3) -> distance in metres, negative inside. `mesh()` turns one into triangles.
Axes as in Blender: x to the figure's right hand, y the way it looks, z up.
"""
import numpy as np

V = lambda *a: np.array(a, dtype=np.float32)


def ball(c, r):
    c = V(*c)
    return lambda p: np.linalg.norm(p - c, axis=1) - r


def egg(c, r, turn=None):
    """Ellipsoid; `turn`: a 3x3 matrix whose columns are its axes."""
    c, r = V(*c), V(*r)

    def f(p):
        q = p - c
        if turn is not None:
            q = q @ turn
        k0 = np.linalg.norm(q / r, axis=1)
        k1 = np.linalg.norm(q / (r * r), axis=1)
        return k0 * (k0 - 1.0) / np.maximum(k1, 1e-6)
    return f


def limb(a, b, ra, rb, flat=1.0, side=(0, 1, 0)):
    """A tapering stick with round ends. `flat` < 1 presses it together along `side`."""
    a, b = V(*a), V(*b)
    d = b - a
    dd = float(d @ d) + 1e-9
    s = V(*side)
    s = s - d * float(s @ d) / dd
    s = s / (np.linalg.norm(s) + 1e-9)

    def f(p):
        q = p - a
        t = np.clip(q @ d / dd, 0, 1)
        q = q - t[:, None] * d
        if flat != 1.0:
            q = q + (q @ s)[:, None] * s * (1.0 / flat - 1.0)
        return (np.linalg.norm(q, axis=1) - (ra + (rb - ra) * t)) * min(flat, 1.0) ** 0.5
    return f


def path(points, radii, flat=1.0, side=(0, 1, 0)):
    return union(*[limb(points[i], points[i + 1], radii[i], radii[i + 1], flat, side) for i in range(len(points) - 1)])


def box(c, half, r=0.01, turn=None):
    c, half = V(*c), V(*half)

    def f(p):
        q = p - c
        if turn is not None:
            q = q @ turn
        q = np.abs(q) - (half - r)
        return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(axis=1), 0) - r
    return f


def ring(c, big, small, turn=None, stretch=(1, 1, 1)):
    """A torus round the z axis."""
    c, st = V(*c), V(*stretch)

    def f(p):
        q = p - c
        if turn is not None:
            q = q @ turn
        q = q / st
        return np.hypot(np.hypot(q[:, 0], q[:, 1]) - big, q[:, 2]) - small
    return f


def rings(stations):
    """A hull out of flat ovals: [(z, x half, y half, y middle, squareness)], from low to high; open to neither side."""
    s = np.array([(a + (2.0,) if len(a) == 4 else a) for a in stations], np.float32)

    def f(p):
        z = np.clip(p[:, 2], s[0, 0], s[-1, 0])
        i = np.clip(np.searchsorted(s[:, 0], z) - 1, 0, len(s) - 2)
        t = (z - s[i, 0]) / (s[i + 1, 0] - s[i, 0])
        t = t * t * (3 - 2 * t) * 0.5 + t * 0.5
        hx, hy, my, sq = [(s[i, k] + (s[i + 1, k] - s[i, k]) * t) for k in (1, 2, 3, 4)]
        x, y = np.abs(p[:, 0]) / hx, np.abs(p[:, 1] - my) / hy
        n = (x ** sq + y ** sq + 1e-9) ** (1 / sq)
        d = (n - 1) * np.minimum(hx, hy) * 0.92
        over = np.abs(p[:, 2] - z)
        return np.where(over > 0, np.where(d > 0, np.hypot(d, over), np.maximum(d, over)), d)
    return f


def union(*fs):
    return lambda p: np.min([f(p) for f in fs], axis=0)


def soft(k, *fs):
    """Union with the joint filled over about k metres."""
    def f(p):
        d = fs[0](p)
        for g in fs[1:]:
            e = g(p)
            h = np.clip(0.5 + 0.5 * (e - d) / k, 0, 1)
            d = e * (1 - h) + d * h - k * h * (1 - h)
        return d
    return f


def cut(k, f, *gs):
    """f without the gs, the edge rounded over k."""
    def h(p):
        d = f(p)
        for g in gs:
            e = -g(p)
            t = np.clip(0.5 - 0.5 * (e - d) / k, 0, 1)
            d = e * (1 - t) + d * t + k * t * (1 - t)
        return d
    return h


def both(f, *gs):
    return lambda p: np.max([f(p)] + [g(p) for g in gs], axis=0)


def grow(f, r):
    return lambda p: f(p) - r


def shell(f, thick):
    return lambda p: np.abs(f(p)) - thick


def mirror(f):
    return lambda p: np.minimum(f(p), f(p * V(-1, 1, 1)))


def above(z, axis=2):
    return lambda p: z - p[:, axis]


def below(z, axis=2):
    return lambda p: p[:, axis] - z


def bumps(f, g):
    """f with its surface moved out by g(p) metres."""
    return lambda p: f(p) - g(p)


_rng = np.random.default_rng(5)
_grid = _rng.uniform(-1, 1, (32, 32, 32)).astype(np.float32)


def noise(p, size):
    """Smooth, -1..1."""
    q = p / size + 100.0
    i = np.floor(q).astype(int)
    t = q - i
    t = t * t * (3 - 2 * t)
    o = 0
    for c in range(8):
        k = np.array([c & 1, c >> 1 & 1, c >> 2 & 1])
        w = np.prod(np.where(k, t, 1 - t), axis=1)
        j = (i + k) % 32
        o = o + w * _grid[j[:, 0], j[:, 1], j[:, 2]]
    return o


def normals(f, p, e=0.0012):
    g = np.stack([f(p + V(*(e * np.eye(3)[i]))) - f(p - V(*(e * np.eye(3)[i]))) for i in range(3)], 1)
    return g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-9)


def mesh(f, lo, hi, step):
    """Triangles of the surface f = 0 inside the box: (points, faces)."""
    from skimage.measure import marching_cubes
    lo, hi = V(*lo), V(*hi)
    n = np.ceil((hi - lo) / step).astype(int) + 1
    # first a coarse look, then only the blocks near the surface
    ax = [lo[i] + step * np.arange(n[i], dtype=np.float32) for i in range(3)]
    g = np.stack(np.meshgrid(*ax, indexing="ij"), -1)
    val = np.full(tuple(n), 1.0, np.float32)
    B = 8
    c = [np.arange(0, k, B) for k in n]
    mid = np.stack(np.meshgrid(*[lo[i] + step * (c[i] + B / 2) for i in range(3)], indexing="ij"), -1).reshape(-1, 3).astype(np.float32)
    d = f(mid)
    near = np.abs(d) < step * B * 1.5 + 0.022
    val_c = d.reshape([len(k) for k in c])
    val = np.repeat(np.repeat(np.repeat(val_c, B, 0), B, 1), B, 2)[:n[0], :n[1], :n[2]].astype(np.float32).copy()
    mask = np.repeat(np.repeat(np.repeat(near.reshape(val_c.shape), B, 0), B, 1), B, 2)[:n[0], :n[1], :n[2]]
    val[mask] = f(g[mask])
    v, t, _, _ = marching_cubes(val, 0.0, spacing=(step,) * 3)
    return v.astype(np.float32) + lo, t
