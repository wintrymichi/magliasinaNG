"""The plinth bands of the generated houses as real plinths (part of house_looks).

facades.py lays a band 1.5 cm before the foot of a wall, 2 m at a time along the ground: a stripe of another colour. Here it stands OUT m before
the wall with an upper edge that catches the light, meets round the corners of the house, and goes at least DOWN m into the ground (where the ground
falls away between two points the band ended above it and a dark gap showed). Two triangles a piece of band; near level only."""
import numpy as np
from scipy.spatial import cKDTree

import cdae
import deep_windows

OUT = 0.045             # m further out than facades.PLINTH_OFF
BACK = 0.065            # m from the new face back to behind the wall's face
DOWN = 0.15             # m
EVEN = 0.04             # m: how far a joined band may leave the ground line
SAME = 0.05             # m: ends of bands nearer than this meet at a corner


def fewer(d, corners, put_back, plain):
    """Joins the 2 m pieces of a band where the ground between them is even; (pieces before, after). Finest level."""
    on = [i for i, m in enumerate(d["materials"]) if plain(m["name"]) == "bld_plinth"]
    n0 = n1 = 0
    for m in cdae.finest_meshes(d) if on else ():
        V, N, UV, C, T, M = corners(m)
        t = np.flatnonzero(np.isin(M, on))
        if len(t) < 4:
            continue
        # a piece: two triangles one after the other with four corners, two and two over each other
        pieces, gone, i = [], np.zeros(len(T), bool), 0
        while i + 1 < len(t):
            a, b = t[i], t[i + 1]
            i += 1
            if b != a + 1:
                continue
            v = np.unique(np.r_[T[a], T[b]])
            if len(v) not in (4, 5, 6):
                continue
            n = N[T[a, 0]]
            if abs(n[2]) > 0.1:
                continue
            e = np.array([-n[1], n[0], 0.0])
            x, z = V[v] @ e, V[v, 2]
            left = x < (x.min() + x.max()) / 2
            if np.ptp(x) < 0.02 or np.ptp(x[left]) > 0.01 or np.ptp(x[~left]) > 0.01:
                continue
            c = [v[k][z[k].argmin()] for k in (left, ~left)] + [v[k][z[k].argmax()] for k in (left, ~left)]      # low left, low right, top left, top right
            pieces.append((tuple(np.round(n, 2)), round(float(V[c[0]] @ n), 2), x.min(), x.max(), c, a))
            i += 1
        rows = {}
        for p in pieces:
            rows.setdefault(p[:2], []).append(p)
        new, mats = [], []
        for L in rows.values():
            L.sort(key=lambda p: p[2])
            k = 0
            while k < len(L):
                j = k
                while j + 1 < len(L) and abs(L[j + 1][2] - L[j][3]) < 0.02 and _even(V, UV, C, L[k:j + 2]):
                    j += 1
                if j > k:
                    a, b, c, e = L[k][4][0], L[j][4][1], L[j][4][3], L[k][4][2]                  # counter-clockwise from outside
                    new += [(a, c, b), (a, e, c)]                                                     # stored the other way round
                    mats += [M[L[k][5]]] * 2
                    for p in L[k:j + 1]:
                        gone[p[5]:p[5] + 2] = True
                n0 += j - k + 1
                n1 += 1
                k = j + 1
        if new:
            T2, M2 = np.concatenate([T[~gone], np.array(new)]), np.concatenate([M[~gone], np.array(mats)])
            T2, M2 = deep_windows.lean(m, T2, M2)
            c2 = corners(m)
            put_back(m, T2, M2, c2[3], c2[2])
    return n0, n1


def _even(V, UV, C, L):
    """Can these pieces side by side be one: edges and pictures within a hair of straight lines, one colour?"""
    x0, x1 = L[0][2], L[-1][3]
    for lo, hi in ((0, 1), (2, 3)):
        a, b = L[0][4][lo], L[-1][4][hi]
        for p, q in zip(L[:-1], L[1:]):
            for v, x in ((p[4][hi], p[3]), (q[4][lo], q[2])):
                w = (x - x0) / (x1 - x0)
                if abs(V[a, 2] + (V[b, 2] - V[a, 2]) * w - V[v, 2]) > EVEN or np.abs(UV[a] + (UV[b] - UV[a]) * w - UV[v]).max() > 0.05:
                    return False
                if C is not None and np.abs(C[v].astype(int) - C[a]).max() > 6:
                    return False
    return True


def shift(P, n):
    """How each point P (k, 3) of a band moves out, n its band's direction: at a corner so that both bands meet."""
    out = n * OUT
    if len(P) < 2:
        return out
    pairs = cKDTree(P * (1, 1, 0.2)).query_pairs(SAME, output_type="ndarray")
    i, j = np.r_[pairs[:, 0], pairs[:, 1]], np.r_[pairs[:, 1], pairs[:, 0]]
    c = (n[i] * n[j]).sum(1)
    k = (c < 0.97) & (c > -0.5)
    # only one other direction counts, the first: three walls in a point are rare
    out[i[k]] = (n[i[k]] + n[j[k]]) / (1 + c[k])[:, None] * OUT
    return out


def thicken(d, pos, corners, put_back, plain, ground, left, holes):
    """The bands of a decoded shape made thick; how many pieces. ground(x, y): height; left(points): which stay as they are;
    holes: deep_windows.Holes, the doors that stay free (they cut the bands themselves later)."""
    on = [i for i, m in enumerate(d["materials"]) if plain(m["name"]) == "bld_plinth"]
    count = 0
    for m in cdae.finest_meshes(d) if on else ():
        V, N, UV, C, T, M = corners(m)
        t = np.flatnonzero(np.isin(M, on))
        t = t[np.abs(N[T[t, 0], 2]) < 0.1]
        if len(t):
            t = t[~left(V[T[t]].mean(1) + pos)]
        if not len(t):
            continue
        v = np.unique(T[t])
        P, n = V[v].astype(float) + pos, N[v].astype(float)
        n[:, 2] = 0
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        Q = P + shift(P, n)
        # upper edges: of two corners high in their triangle, used by it alone
        at = np.zeros(len(V), int)
        at[v] = np.arange(len(v))
        E = np.concatenate([T[t][:, [0, 1, 2]], T[t][:, [1, 2, 0]], T[t][:, [2, 0, 1]]])
        z = V[:, 2]
        high = (z[E[:, 2]] < np.minimum(z[E[:, 0]], z[E[:, 1]]) - 0.1) & (np.hypot(*(V[E[:, 0]] - V[E[:, 1]])[:, :2].T) > 0.05)
        E = E[high]
        is_top = np.zeros(len(V), bool)
        is_top[E[:, :2]] = True
        low = ~is_top[v]
        g = np.array([ground(x, y) for x, y in P[low, :2]], float)
        g = np.where(np.isfinite(g), g, P[low, 2])
        # not deeper than the band is tall: a hole in the terrain is no foot of a house
        Q[low, 2] = np.minimum(Q[low, 2], np.maximum(g - DOWN, Q[low, 2] - 1.0))
        W = V.copy()
        W[v] = Q - pos
        m["verts"] = (len(W), 12, W.astype("<f4").tobytes())
        mine = np.tile(np.arange(len(t)), 3)[high]
        q, up, uv, col, mat = [], [], [], [], []
        for (a, b), k in zip(E[:, :2], mine):
            back = -N[a] * BACK
            for t0, t1 in holes.runs(W[a] + pos, W[b] + pos, -0.05, 0.0):
                w = np.array([t0, t1, t1, t0])[:, None]
                c = W[a] + (W[b] - W[a]) * w + np.array([0, 0, 1, 1])[:, None] * back
                f = UV[a] + (UV[b] - UV[a]) * w + np.array([0, 0, 1, 1])[:, None] * (0, BACK)
                if np.cross(c[1] - c[0], c[3] - c[0])[2] > 0:              # stored clockwise seen from above
                    c, f, w = c[::-1], f[::-1], w[::-1]
                q.append(c), uv.append(f), mat.append(M[t[k]])
                if C is not None:
                    col.append(C[a] + (C[b].astype(float) - C[a]) * w)
        T2, M2 = T, M
        if q:
            tri = np.array([[0, 1, 2], [0, 2, 3]]) + (len(V) + 4 * np.arange(len(q)))[:, None, None]
            deep_windows.grow(m, np.concatenate(q), np.tile((0.0, 0.0, 1.0), (4 * len(q), 1)), np.concatenate(uv), np.concatenate(col) if col else None)
            T2, M2 = np.concatenate([T, tri.reshape(-1, 3)]), np.concatenate([M, np.repeat(mat, 2)])
        c2 = corners(m)
        put_back(m, T2, M2, c2[3], c2[2])
        count += len(E)
    return count
