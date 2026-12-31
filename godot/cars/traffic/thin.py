"""Thins a mesh to a wanted number of triangles (quadric errors, each point goes into a neighbour, so all points stay on the true
surface and keep its true normals). The lines between two labels stay lines, and points on the car's middle stay there."""
import heapq

import numpy as np


def thin(P, T, N, L, want, weight=None, bend=.12, flip=.35):
    """P, T, normals N, a label for each triangle. weight: label -> how much its shape matters."""
    P, N = np.asarray(P, float), np.asarray(N, float)
    T = [tuple(int(i) for i in t) for t in T]
    L = [int(i) for i in L]
    n = len(P)
    at = [set() for _ in range(n)]
    for k, t in enumerate(T):
        for i in t:
            at[i].add(k)
    a, b, c = (P[[t[j] for t in T]] for j in range(3))
    g = np.cross(b - a, c - a)
    size = np.linalg.norm(g, axis=1)
    g = g / np.maximum(size, 1e-15)[:, None]
    w = size / 2 * np.array([1.0 if weight is None else weight.get(i, 1.0) for i in L])
    q4 = np.concatenate([g, -(g * a).sum(1)[:, None]], 1)
    Qt = q4[:, :, None] * q4[:, None, :] * w[:, None, None]
    Q = np.zeros((n, 4, 4))
    area = np.zeros(n)
    for j in range(3):
        idx = np.array([t[j] for t in T])
        np.add.at(Q, idx, Qt / 3)
        np.add.at(area, idx, w / 3)
    # lines between labels, and the border
    side = {}
    for k, t in enumerate(T):
        for i, j in ((0, 1), (1, 2), (2, 0)):
            side.setdefault((min(t[i], t[j]), max(t[i], t[j])), []).append(k)
    line = [set() for _ in range(n)]
    for (i, j), ks in side.items():
        if len(ks) == 1 or L[ks[0]] != L[ks[1]] or len(ks) > 2:
            line[i].add(j)
            line[j].add(i)
            e = P[j] - P[i]
            ln = np.linalg.norm(e)
            if ln < 1e-9:
                continue
            m = np.cross(e / ln, g[ks[0]])
            m /= max(np.linalg.norm(m), 1e-9)
            v = np.append(m, -m @ P[i])
            K = np.outer(v, v) * ln * ln * 1.5 * max(1.0 if weight is None else weight.get(L[k], 1.0) for k in ks)
            Q[i] += K
            Q[j] += K
    alive = [True] * len(T)
    dead = [False] * n
    stamp = [0] * n
    near = [set() for _ in range(n)]
    for t in T:
        for i in t:
            near[i].update(t)
            near[i].discard(i)
    P_, N_ = P.tolist(), N.tolist()

    def cost(j, i):
        """Point j goes into i."""
        if line[j] and (i not in line[j] or len(line[j]) != 2):
            return None
        if abs(P_[j][0]) < 1e-9 and abs(P_[i][0]) > 1e-9:
            return None
        v = np.array([*P_[i], 1.0])
        d2 = sum((x - y) ** 2 for x, y in zip(P_[i], P_[j]))
        turn = max(0.0, 1 - sum(x * y for x, y in zip(N_[i], N_[j])))
        if turn > .8:
            return None
        return max(float(v @ Q[j] @ v), 0.0) + area[j] * d2 * (turn * bend * 2 + 2e-6)

    heap = []

    def push(j):
        best = None
        for i in near[j]:
            c_ = cost(j, i)
            if c_ is not None and (best is None or c_ < best[0]):
                best = (c_, i)
        if best:
            heapq.heappush(heap, (best[0], j, best[1], stamp[j]))
    barred = {}

    def can(j, i):
        common = near[j] & near[i]
        both = at[j] & at[i]
        if len(common) != len(both):
            return False
        pi = P_[i]
        for k in at[j] - both:
            t = T[k]
            o = [x for x in t if x != j]
            if t[1] == j:
                o = o[::-1]
            p, q, r = P_[j], P_[o[0]], P_[o[1]]

            def nrm(z):
                e = [q[x] - z[x] for x in range(3)]
                f = [r[x] - z[x] for x in range(3)]
                return (e[1] * f[2] - e[2] * f[1], e[2] * f[0] - e[0] * f[2], e[0] * f[1] - e[1] * f[0]), max(sum(x * x for x in e), sum(x * x for x in f))
            (x0, y0, z0), _ = nrm(p)
            (x1, y1, z1), long = nrm(pi)
            l0, l1 = (x0 * x0 + y0 * y0 + z0 * z0) ** .5, (x1 * x1 + y1 * y1 + z1 * z1) ** .5
            if l1 < 1e-9 or l1 / long < .03 and l1 / long < l0 / max(long, 1e-12):
                return False
            # against the true surface, not only against what it was
            m = [N_[i][x] + N_[o[0]][x] + N_[o[1]][x] for x in range(3)]
            lm = (m[0] ** 2 + m[1] ** 2 + m[2] ** 2) ** .5
            if x1 * m[0] + y1 * m[1] + z1 * m[2] < flip * l1 * lm or x1 * x0 + y1 * y0 + z1 * z0 < .2 * l0 * l1:
                return False
        return True
    for j in range(n):
        if near[j]:
            push(j)
    left = len(T)
    while left > want and heap:
        c_, j, i, s = heapq.heappop(heap)
        if dead[j] or s != stamp[j] or dead[i]:
            continue
        if not can(j, i):
            # the next best neighbour
            bad = barred.setdefault((j, s), set())
            bad.add(i)
            best = None
            for q in near[j] - bad:
                k = cost(j, q)
                if k is not None and (best is None or k < best[0]):
                    best = (k, q)
            if best:
                heapq.heappush(heap, (best[0], j, best[1], s))
            continue
        for k in list(at[j]):
            t = T[k]
            for x in t:
                at[x].discard(k)
            if i in t:
                alive[k] = False
                left -= 1
                continue
            t = tuple(i if x == j else x for x in t)
            T[k] = t
            for x in t:
                at[x].add(k)
        Q[i] += Q[j]
        area[i] += area[j]
        if line[j]:
            line[i].discard(j)
            for x in line[j]:
                line[x].discard(j)
                if x != i:
                    line[x].add(i)
                    line[i].add(x)
        ring = (near[j] | near[i]) - {j}
        for x in near[j]:
            near[x].discard(j)
        dead[j] = True
        for x in ring:
            near[x] = {y for k in at[x] for y in T[k]} - {x}
        for x in ring:
            stamp[x] += 1
            push(x)
    keep = [k for k in range(len(T)) if alive[k]]
    T, L = np.array([T[k] for k in keep]), np.array([L[k] for k in keep])
    u, inv = np.unique(T, return_inverse=True)
    return P[u], inv.reshape(-1, 3), N[u], L


def turn_edges(P, T, N, L, normal, passes=4):
    """Turns edges inside one label where the other diagonal follows the true surface's shading better. normal(points) -> true normals."""
    T = np.array(T)

    def bad(i, j):
        m = N[i] + N[j]
        m /= np.maximum(np.linalg.norm(m, axis=1), 1e-9)[:, None]
        d = P[j] - P[i]
        # the shading half way, and how far the edge leaves the surface, seen as an angle
        return np.linalg.norm(m - normal((P[i] + P[j]) / 2), axis=1) + .5 * np.abs(((N[i] - N[j]) * d).sum(1)) / np.maximum(np.linalg.norm(d, axis=1), 1e-9)
    for _ in range(passes):
        side = {}
        for k, t in enumerate(T.tolist()):
            for q in range(3):
                side[(t[q], t[(q + 1) % 3])] = (k, t[(q + 2) % 3])
        E = [(i, j, k, o, *side[(j, i)]) for (i, j), (k, o) in side.items() if i < j and (j, i) in side]
        E = np.array([e for e in E if L[e[2]] == L[e[4]] and (e[3], e[5]) not in side and (e[5], e[3]) not in side and e[3] != e[5]])
        i, j, k, o, l, p = E.T
        gain = bad(i, j) - bad(o, p)
        # both new triangles must face outwards and not be slivers
        ok = gain > .004
        for a, b, d in ((i, p, o), (p, j, o)):
            g = np.cross(P[b] - P[a], P[d] - P[a])
            s = np.linalg.norm(g, axis=1)
            n = N[a] + N[b] + N[d]
            long = np.max([((P[b] - P[a]) ** 2).sum(1), ((P[d] - P[a]) ** 2).sum(1), ((P[b] - P[d]) ** 2).sum(1)], axis=0)
            ok &= ((g * n).sum(1) > .8 * s * np.linalg.norm(n, axis=1)) & (s > .06 * long)
        used = np.zeros(len(T), bool)
        done = 0
        for e in np.argsort(-gain):
            if ok[e] and not used[k[e]] and not used[l[e]]:
                T[k[e]] = (i[e], p[e], o[e])
                T[l[e]] = (p[e], j[e], o[e])
                used[k[e]] = used[l[e]] = True
                done += 1
        if not done:
            break
    return T
