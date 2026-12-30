"""Normal maps from the distance fields: the light runs over the few triangles as over the true surface.

The map holds only the small difference from the mesh's own normals, enlarged: it is used with a normal scale of DEPTH.
"""
import numpy as np

import carlib as c

DEPTH = .35
Z = 4.24                                    # metres that fit the width
SPAN = {0: (-2.12, .10, 1.42, 0.0), 1: (-2.12, -.02, 1.02, 1.42), 2: (-.02, .10, 1.42, 2.44), 3: (-.02, .10, 1.42, 2.44)}


def axes(chart):
    """Which coordinates run along u and v."""
    return {0: (2, 1), 1: (2, 0), 2: (0, 1), 3: (0, 1)}[chart]


def charts(N, T):
    n = N[T].sum(1)
    a = np.abs(n) * np.array([1.0, 1.0, 1.15])
    k = a.argmax(1)
    return np.where(k == 0, 0, np.where(k == 1, 1, np.where(n[:, 2] < 0, 2, 3)))


def body_uv(P, chart):
    u0, v0, _, row = SPAN[chart]
    a, b = axes(chart)
    return np.stack([(P[:, a] - u0 + (2.12 if chart == 3 else 0)) / Z, (P[:, b] - v0 + row) / Z], 1)


def add_mapped(mesh, mat, P, N, T, uv_of=body_uv, chart_of=charts):
    """Adds a surface cut into its charts."""
    ch = chart_of(N, T)
    for k in np.unique(ch):
        t = T[ch == k]
        u, inv = np.unique(t, return_inverse=True)
        mesh.add(mat, P[u], N[u], inv.reshape(-1, 3), uv_of(P[u], k))


def tangent(N, v_axis):
    """The direction of growing u where v stands still, in the surface."""
    a = np.zeros(3)
    a[v_axis] = 1
    return c.unit(np.cross(a, N))


def bake(items, f, path, size=2048, frame=None):
    """items: (P, N, T, uv, chart). Writes the map."""
    import bpy
    pos = np.zeros((size, size, 3), np.float32)
    nor = np.zeros((size, size, 3), np.float32)
    who = np.full((size, size), -1, np.int8)
    for P, N, T, uv, ch in items:
        q = uv * size - .5
        for t in T:
            a, b, d = q[t]
            x0, y0 = np.floor(np.minimum(np.minimum(a, b), d) - 1).astype(int)
            x1, y1 = np.ceil(np.maximum(np.maximum(a, b), d) + 1).astype(int)
            x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, size - 1), min(y1, size - 1)
            det = (b[0] - a[0]) * (d[1] - a[1]) - (d[0] - a[0]) * (b[1] - a[1])
            if abs(det) < 1e-6 or x1 < x0 or y1 < y0:
                continue
            X, Y = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
            w1 = ((X - a[0]) * (d[1] - a[1]) - (d[0] - a[0]) * (Y - a[1])) / det
            w2 = ((b[0] - a[0]) * (Y - a[1]) - (X - a[0]) * (b[1] - a[1])) / det
            w0 = 1 - w1 - w2
            lo = np.minimum(np.minimum(w0, w1), w2)
            inside = lo >= 0
            # a little over the edge too, where nothing else is
            near = (lo > -1.5 / max(np.sqrt(abs(det)), 1)) & (who[y0:y1 + 1, x0:x1 + 1] < 0)
            m = inside | near
            if not m.any():
                continue
            W = np.stack([w0[m], w1[m], w2[m]], 1)
            yy, xx = Y[m], X[m]
            pos[yy, xx] = W @ P[t]
            nor[yy, xx] = W @ N[t]
            who[yy, xx] = ch
    # some points more round every piece, so that nothing foreign is mixed in at its edge
    for _ in range(5):
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            w2 = np.roll(who, (dy, dx), (0, 1))
            m = (who < 0) & (w2 >= 0)
            who[m] = w2[m]
            pos[m] = np.roll(pos, (dy, dx), (0, 1))[m]
            nor[m] = np.roll(nor, (dy, dx), (0, 1))[m]
    out = np.zeros((size, size, 4), np.float32)
    out[..., 0:2] = .5
    out[..., 2:] = 1
    worst = 0
    for ch in np.unique(who[who >= 0]):
        m = who == ch
        p = pos[m].astype(float)
        n = c.unit(nor[m].astype(float))
        real = np.empty_like(p)
        for i in range(0, len(p), 200000):
            s = slice(i, i + 200000)
            real[s] = c.unit(c.gradient(f, c.project(f, p[s], 1), 6e-4))
        au, av = (axes(ch) if frame is None else frame)
        t = tangent(n, av)
        t *= np.sign(t[:, au])[:, None]
        b = np.cross(n, t)
        b *= np.sign(b[:, av])[:, None]
        z = np.maximum((real * n).sum(1), .3)
        r = np.stack([(real * t).sum(1), (real * b).sum(1)], 1) / z[:, None]
        r *= np.minimum(1, .45 / np.maximum(np.linalg.norm(r, axis=1), 1e-9))[:, None]
        worst = max(worst, float(np.quantile(np.linalg.norm(r, axis=1), .99)))
        s = r / DEPTH
        for _ in range(8):
            s = r * (1 - DEPTH + DEPTH * np.sqrt(np.maximum(1 - (s ** 2).sum(1), 0)))[:, None] / DEPTH
            s *= np.minimum(1, .999 / np.maximum(np.linalg.norm(s, axis=1), 1e-9))[:, None]
        out[..., :2][m] = s * .5 + .5
    im = bpy.data.images.new("bake", size, size, alpha=False, float_buffer=False)
    im.colorspace_settings.name = "Non-Color"
    im.pixels.foreach_set(out.ravel())
    im.filepath_raw = path
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)
    return float(np.degrees(np.arctan(worst)))
