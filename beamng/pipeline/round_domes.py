"""Domes on round towers, made round (part of house_looks).

The roofs come from swissBUILDINGS3D: a dome there is a cone with a knee, two or three rings of flat facets, and the roof steps lay tiles on
them (the round tower at the Pensilina in Lugano, michi 2026-12-31). Here such a roof is found by its height seen from above: the same in all directions round
its top, out to a rim of 1.7 to 8 m, and bulging over the straight line from rim to top. A straight cone (a spire) has no bulge and stays.
In its place comes a smooth dome of dark metal with standing seams and a ball on the top."""
import math

import numpy as np
from scipy.spatial import cKDTree

R_MIN, R_MAX = 1.7, 8.0        # m of the rim
RISE = (0.75, 2.2)             # height of the roof over its radius
BULGE = 0.15                   # of the height over the straight cone
P_MIN = 1.75                   # of the superellipse |r|^p + |z|^p = 1 (2: a half ball)
STEP = 0.15                    # m between the samples of the height
SIDES, RINGS, SEAMS = 48, 10, 16
TONE = (104, 110, 114)         # of the vertices, over the metal's own picture
MATERIAL = "bld_roof_metal"
DIRS = 24


def samples(t):
    """Points on triangles t (k, 3, 3), no further apart than STEP or so."""
    out = []
    m = np.clip(np.ceil(np.linalg.norm(t - np.roll(t, 1, 1), axis=2).max(1) / STEP), 1, 60).astype(int)
    for k in np.unique(m):
        a, b = np.meshgrid(np.arange(k + 1), np.arange(k + 1))
        s = a + b <= k
        w = np.c_[a[s], b[s], k - a[s] - b[s]] / k
        out.append(np.einsum("pc,tcx->tpx", w, t[m == k]).reshape(-1, 3))
    return np.concatenate(out)


def profile(t, c):
    """The height round c at each radius: (radii, median, spread between directions, share of directions with a roof)."""
    p = samples(t)
    r = np.hypot(p[:, 0] - c[0], p[:, 1] - c[1])
    a = ((np.arctan2(p[:, 1] - c[1], p[:, 0] - c[0]) / (2 * math.pi) % 1) * DIRS).astype(int) % DIRS
    n = int((R_MAX + 1) / 0.25)
    i = (r / 0.25).astype(int)
    ok = i < n
    z = np.full((DIRS, n), np.nan)
    o = np.argsort(p[ok, 2])
    z[a[ok][o], i[ok][o]] = p[ok, 2][o]                          # the highest wins
    z[:, :2] = np.nanmax(z[:, :2]) if np.isfinite(z[:, :2]).any() else np.nan
    with np.errstate(all="ignore"):
        have = np.isfinite(z).mean(0)
        z[:, have == 0] = -1e6
        q = np.nanpercentile(z, [15, 50, 85], axis=0)
    return (np.arange(n) + 0.5) * 0.25, q[1], q[2] - q[0], have


def find(V, T, roof):
    """Domes among the triangles of roofs of a shape: [(x, y, z of the rim, radius, height, p of the superellipse)]."""
    t = V[T[roof]]
    if not len(t):
        return []
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    a = np.linalg.norm(n, axis=1)
    t, n, a = t[a > 1e-4], n[a > 1e-4], a[a > 1e-4]
    n = n / a[:, None] * np.sign(n[:, 2:] + 1e-9)
    c = t.mean(1)
    steep = (n[:, 2] > 0.15) & (n[:, 2] < 0.97)
    if steep.sum() < 8:
        return []
    top = t.reshape(-1, 3)
    top = top[np.argsort(-top[:, 2], kind="stable")]            # (unique keeps the first of a cell: the highest)
    top = top[np.unique(np.round(top[:, :2] / 0.3).astype(int), axis=0, return_index=True)[1]]
    tree = cKDTree(top[:, :2])
    faces = cKDTree(c[steep][:, :2])
    cs, ns, As = c[steep], n[steep], a[steep]
    out = []
    for i in np.argsort(-top[:, 2]):
        p = top[i]
        if any(math.hypot(p[0] - d[0], p[1] - d[1]) < d[3] + 0.5 for d in out):
            continue
        if top[tree.query_ball_point(p[:2], R_MIN), 2].max() > p[2] + 0.02:
            continue
        j = faces.query_ball_point(p[:2], 3.0)
        if len(j) < 8:
            continue
        d, m, w = cs[j][:, :2] - p[:2], ns[j][:, :2], As[j]
        j = (d * m).sum(1) > 0.6 * np.linalg.norm(d, axis=1) * np.linalg.norm(m, axis=1)          # facing away from the top
        if w[j].sum() < 0.6 * w.sum() or len(np.unique((np.arctan2(d[j, 1], d[j, 0]) / (2 * math.pi) % 1 * 8).astype(int))) < 7:
            continue
        near = np.hypot(c[:, 0] - p[0], c[:, 1] - p[1]) < R_MAX + 3
        r, z, spread, have = profile(t[near], p)
        good = (have > 0.8) & (spread < 0.25 + 1.2 * np.minimum(np.abs(np.gradient(z)), 1.0))    # (within one step of r a steep roof has its own spread)
        good[:2] = True
        k = len(good) if good.all() else int(np.argmin(good))
        drop = np.flatnonzero(np.diff(z[:k]) < -1.6)                                             # a lower roof round its foot is not the dome
        k = int(drop[0]) + 1 if len(drop) else k
        rise = np.flatnonzero(np.diff(z[:k]) > 0.03)
        k = int(rise[0]) + 1 if len(rise) else k
        R = r[k - 1] + 0.125
        z0, h = z[k - 1], p[2] - z[k - 1]
        if k < 5 or not R_MIN <= R <= R_MAX or not RISE[0] * R <= h <= RISE[1] * R:
            continue
        x, y = np.maximum(r[:k] - 0.125, 0) / R, (z[:k] - z0) / h
        b = y - (1 - x)
        if b.max() < BULGE:
            continue
        i = int(b.argmax())                                                                     # the knee lies on the new curve
        ps = np.linspace(P_MIN, 2.3, 25)
        q = ps[np.argmin(np.abs(x[i] ** ps + y[i] ** ps - 1))]
        out.append((float(p[0]), float(p[1]), float(z0), float(R), float(h), float(q)))
    return out


def inside(V, T, dome):
    """Triangles of a roof that the dome takes the place of."""
    x, y, z0, R, h, _ = dome
    t = V[T]
    return ((np.hypot(t[..., 0] - x, t[..., 1] - y) < R + 0.35) & (t[..., 2] > z0 - 0.5)).all(1)


def build(dome, fine=True):
    """(vertices, normals, uvs in metres / 2, triangles counter-clockwise from outside) of a dome."""
    x, y, z0, R, h, p = dome
    s = SIDES if fine else 20
    t = np.linspace(0, math.pi / 2, RINGS + 1 if fine else 6)
    rr, zz = np.cos(t) ** (2 / p), np.sin(t) ** (2 / p)
    rr[-1] = 0.0
    rr, zz = rr * (R + 0.06), zz * h
    rr, zz = np.r_[R + 0.12, R + 0.12, rr], np.r_[-0.16, 0.0, zz]                     # its edge stands over the wall
    a = np.arange(s + 1) * 2 * math.pi / s
    ca, sa = np.cos(a), np.sin(a)
    dr, dz = np.gradient(rr), np.gradient(zz)
    dr[:2], dz[:2] = 0, 1
    nr, nz = dz / np.hypot(dr, dz), -dr / np.hypot(dr, dz)
    nr[-1], nz[-1] = 0, 1
    V = np.stack([rr[:, None] * ca, rr[:, None] * sa, np.repeat(zz[:, None], s + 1, 1)], -1)
    N = np.stack([nr[:, None] * ca, nr[:, None] * sa, np.repeat(nz[:, None], s + 1, 1)], -1)
    arc = np.r_[0, np.cumsum(np.hypot(np.diff(rr), np.diff(zz)))]
    UV = np.stack(np.broadcast_arrays(a * R, arc[:, None]), -1) / 2.0
    i, j = np.meshgrid(np.arange(len(rr) - 1), np.arange(s), indexing="ij")
    q = (i * (s + 1) + j).ravel()
    T = np.concatenate([np.c_[q, q + 1, q + s + 2], np.c_[q, q + s + 2, q + s + 1]])
    parts = [(V.reshape(-1, 3), N.reshape(-1, 3), UV.reshape(-1, 2), T)]
    c = np.stack([ca, sa, 0 * ca], -1)
    U = np.concatenate([c * (R + 0.12), c * max(R - 0.7, 0.5)]) - [0, 0, 0.16]          # its underside, in to the wall
    q = np.arange(s)
    parts.append((U, np.tile([0, 0, -1.0], (len(U), 1)), U[:, :2] / 2, np.concatenate([np.c_[q, q + s + 2, q + 1], np.c_[q, q + s + 1, q + s + 2]])))
    if fine:
        for k in range(SEAMS):                                                        # a seam: a flat ridge 3 cm high
            b = (k + 0.5) * 2 * math.pi / SEAMS
            e, f = np.array([math.cos(b), math.sin(b), 0]), np.array([-math.sin(b), math.cos(b), 0])
            m = slice(2, len(rr) - 1)
            c = rr[m, None] * e + zz[m, None] * [0, 0, 1]
            o = nr[m, None] * e + nz[m, None] * [0, 0, 1]
            P = np.stack([c - f * 0.028, c - f * 0.018 + o * 0.035, c + f * 0.018 + o * 0.035, c + f * 0.028], 1)
            M = np.stack([-f + o * 0.3, o - f * 0.4, o + f * 0.4, f + o * 0.3], 1)
            M /= np.linalg.norm(M, axis=2, keepdims=True)
            g = len(P)
            i, j = np.meshgrid(np.arange(g - 1), np.arange(3), indexing="ij")
            q = (i * 4 + j).ravel()
            parts.append((P.reshape(-1, 3), M.reshape(-1, 3), np.stack(np.broadcast_arrays(np.arange(4) * 0.02, arc[m, None] / 2), -1).reshape(-1, 2),
                          np.concatenate([np.c_[q, q + 1, q + 5], np.c_[q, q + 5, q + 4]])))
        r1 = 0.05 * R                                                                # the ball on its stem
        t = np.linspace(-math.pi / 2, math.pi / 2, 7)
        pr = [(0.10 * R, 0.0), (0.035 * R, 0.05 * R), (0.03 * R, 0.16 * R)] + [(max(r1 * math.cos(v), 1e-3), 0.16 * R + r1 * (1 + math.sin(v))) for v in t[1:]]
        pr = np.array(pr)
        a = np.arange(13) * 2 * math.pi / 12
        d = np.gradient(pr, axis=0)
        V = np.stack([pr[:, :1] * np.cos(a), pr[:, :1] * np.sin(a), np.repeat(h - 0.03 + pr[:, 1:], 13, 1)], -1)
        L = np.hypot(d[:, 0], d[:, 1])[:, None]
        N = np.stack([d[:, 1:] / L * np.cos(a), d[:, 1:] / L * np.sin(a), np.repeat(-d[:, :1] / L, 13, 1)], -1)
        i, j = np.meshgrid(np.arange(len(pr) - 1), np.arange(12), indexing="ij")
        q = (i * 13 + j).ravel()
        parts.append((V.reshape(-1, 3), N.reshape(-1, 3), np.zeros((V.shape[0] * 13, 2)), np.concatenate([np.c_[q, q + 1, q + 14], np.c_[q, q + 14, q + 13]])))
    n = np.cumsum([0] + [len(v[0]) for v in parts])
    return (np.concatenate([v[0] for v in parts]) + [x, y, z0], np.concatenate([v[1] for v in parts]), np.concatenate([v[2] for v in parts]),
            np.concatenate([v[3] + k for v, k in zip(parts, n)]))
