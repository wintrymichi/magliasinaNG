"""The grain of the granite on the kerb stones (michi's picture of Melide, 2027-01-02: seen close, or some metres off as black and white specks, the tops of
the low walls and of the kerbs along the lawns are drawn out in streaks). Part of the step lawn_kerbs, which is the last one that makes kerb stones.

low_kerbs.one() cuts a narrow top into triangles with all corners on its outline, and across the stone the picture goes by the distance to the outline:
0 at every corner, so one row of the picture is drawn over the whole width; along it the picture goes by the way round the outline, which
is another number on the other side. Its faces end where the stone in the picture ends, 0.3 m down, and a face that goes deeper is drawn out to its foot.
Only the texture coordinates change here:
- a narrow top: along it the way along one of its two long sides, across it the distance to that side;
- a face: as far down in the picture as on the wall. Under 0.3 m comes the strip of asphalt and earth of the same picture.
Nothing changes the second time."""
import json
import sys

import numpy as np
import shapely

import kerb_textures as kt
import low_kerbs as lk
from level_shapes import New, mended

STONE = "mp_kerb_stone"
TOP = kt.TOP_M / kt.SPAN_M                            # v of a narrow top at the outline
EDGE = (kt.TOP_M + kt.EDGE_M) / kt.SPAN_M             # v where a face begins
DEEP = (kt.FACE_M - 0.02) / kt.SPAN_M                 # v: no top reaches farther into the picture
ALONG = kt.STONES * kt.STONE_M


def grain(P, U):
    """(smallest, largest) metres of picture in a metre of stone, of the triangles P (k, 3, 3) with the coordinates U (k, 3, 2)."""
    a, b = P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]
    n = np.cross(a, b)
    x = a / np.maximum(np.linalg.norm(a, axis=1), 1e-9)[:, None]
    y = np.cross(n / np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None], x)
    E = np.stack([np.c_[(a * x).sum(1), (a * y).sum(1)], np.c_[(b * x).sum(1), (b * y).sum(1)]], 1)
    E[np.abs(np.linalg.det(E)) < 1e-7] = np.eye(2)
    M = U * [ALONG, kt.SPAN_M]
    s = np.linalg.svd(np.linalg.solve(E, np.stack([M[:, 1] - M[:, 0], M[:, 2] - M[:, 0]], 1)), compute_uv=False)
    return s[:, 1], s[:, 0]


def chains(i):
    """Strips of triangles that lie side by side: [(their numbers, left corners, right corners)], of the corners i (k, 3). A triangle with three
    neighbours ends a strip and is one by itself."""
    k = len(i)
    e = np.sort(np.stack([i, np.roll(i, -1, 1)], 2).reshape(-1, 2), 1)
    _, name, count = np.unique(e, axis=0, return_inverse=True, return_counts=True)
    name = name.ravel()
    order = np.argsort(name, kind="stable")
    first = np.r_[0, np.cumsum(count)]
    beside = [[] for _ in range(k)]
    for j in np.flatnonzero(count == 2):
        p, q = order[first[j]], order[first[j] + 1]
        t, u = int(p // 3), int(q // 3)
        if t != u:
            pair = tuple(int(c) for c in e[p])
            beside[t].append((u, pair)), beside[u].append((t, pair))
    forks = [len(b) > 2 for b in beside]
    beside = [[] if forks[t] else [n for n in b if not forks[n[0]]] for t, b in enumerate(beside)]
    done, out = [False] * k, []
    for begin in [*(t for t in range(k) if len(beside[t]) < 2), *range(k)]:          # then the rings, from anywhere
        if done[begin]:
            continue
        run, gates, t = [begin], [], begin
        done[begin] = True
        while True:
            n = next((n for n in beside[t] if not done[n[0]]), None)
            if n is None:
                break
            t = n[0]
            done[t] = True
            run.append(t), gates.append(n[1])
        out.append((run, gates))
    return out


def sides(run, gates, i, q):
    """The corners along one side of a strip and along the other, in order. i: the corners of the triangles, q (n, 2): where they are."""
    far = lambda c, d: float(np.hypot(*(q[c] - q[d])))
    if not gates:                                                   # one triangle: its longest edge, and the corner across
        t = [int(c) for c in i[run[0]]]
        a, b, c = max((t, t[1:] + t[:1], t[2:] + t[:2]), key=lambda r: far(r[0], r[1]))
        return [a, b], [c]
    a, b = gates[0]
    c = next(int(c) for c in i[run[0]] if c not in gates[0])
    left, right = ([c, a], [b]) if far(c, a) > far(c, b) else ([a], [c, b])
    for t, g in zip(run[1:], [*gates[1:], None]):
        c = next(int(c) for c in i[t] if c not in (a, b))
        on_left = b in g if g else far(c, a) > far(c, b)            # which of the two corners the strip leaves behind
        if on_left:
            left.append(c)
            a = c
        else:
            right.append(c)
            b = c
    return left, right


def tops(P, U):
    """New coordinates (k, 3, 2) of the narrow tops among the flat triangles P (k, 3, 3), and which ones (k,) bool are new."""
    U, new = U.copy(), np.zeros(len(P), bool)
    flat = np.flatnonzero((np.abs(U[:, :, 1] - TOP) < 2e-3).all(1) & (lk.flat_area(P) > 1e-6))
    if not len(flat):
        return U, new
    q, i = lk.weld(P[flat])
    q = q[:, :2]
    for run, gates in chains(i):
        line, other = sides(run, gates, i, q)
        if len(other) > 1 and np.hypot(*np.diff(q[other], axis=0).T).sum() > np.hypot(*np.diff(q[line], axis=0).T).sum():
            line = other
        if len(line) < 2:
            continue
        line, at = shapely.LineString(q[line]), shapely.points(q[i[run]].reshape(-1, 2))
        across = shapely.distance(line, at)
        across *= min(1.0, DEEP * kt.SPAN_M / max(np.quantile(across, 0.95), 1e-6))
        begin = int(abs(q[i[run[0]][0]] @ [13.7, 7.3])) % kt.STONES / kt.STONES      # the same stone not at the same place everywhere
        f = flat[run]
        U[f] = np.c_[begin + shapely.line_locate_point(line, at) / ALONG, np.minimum(across / kt.SPAN_M, DEEP)].reshape(-1, 3, 2)
        new[f] = True
    return U, new


def faces(P, U):
    """The same for the steep triangles."""
    U = U.copy()
    q, z, v = P.reshape(-1, 3), P[:, :, 2].ravel(), U[:, :, 1].ravel()
    key = np.round(q[:, :2] * 200).astype(np.int64)
    _, i = np.unique(key, axis=0, return_inverse=True)
    i = i.ravel()
    begin = np.abs(v - EDGE) < 2e-3
    top = np.full(i.max(initial=-1) + 1, -np.inf)
    np.maximum.at(top, i[begin], z[begin])
    down = top[i] - z
    ok = (v > EDGE - 2e-3) & np.isfinite(down) & (down >= 0)
    w = np.where(ok, EDGE + down / kt.SPAN_M, v)
    return np.stack([U[:, :, 0], w.reshape(-1, 3)], 2), (np.abs(w - v) > 2e-3).reshape(-1, 3).any(1)


def change(W, T, M, finest, N, U):
    """For level_shapes.mended."""
    k = np.flatnonzero(M == STONE)
    if not len(k):
        return None
    P, u = W[T[k]], U[T[k]].astype(np.float64)
    n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    flat = np.abs(n[:, 2]) > 0.7 * np.linalg.norm(n, axis=1)
    out, keep, new, hit = np.array(U, np.float64), np.ones(len(T), bool), None, False
    if flat.any():
        fresh, which = tops(P[flat], u[flat])
        if which.any():                                             # corners of their own: two strips meet in one
            hit = True
            f = np.flatnonzero(flat)[which]
            t, c = T[k[f]], fresh[which]
            q = W[t]
            along = np.stack([(c[:, (j + 1) % 3, 0] - c[:, j, 0]) / np.maximum(np.linalg.norm(q[:, (j + 1) % 3] - q[:, j], axis=1), 1e-9) for j in range(3)], 1)
            r = (np.argmax(along, 1)[:, None] + np.arange(3)) % 3      # the first edge goes along the stone: New makes the tangent of it
            row = np.arange(len(t))[:, None]
            t, c, q = t[row, r], c[row, r], q[row, r]
            src = t.ravel()
            new = New(src, q.reshape(-1, 3), N[src], c.reshape(-1, 2), np.arange(len(src)).reshape(-1, 3), k[f], corners=3)
            keep[k[f]] = False
    if (~flat).any():
        fresh, which = faces(P[~flat], u[~flat])
        if which.any():
            hit = True
            out[T[k[~flat][which]].ravel()] = fresh[which].reshape(-1, 2)
    return (np.zeros(len(W)), out, keep, new) if hit else None


def lay(zi, L, group, out):
    """Every shape of the group with kerb stones; out: {file: data}, what is in it counts and the new data goes there."""
    class Files:
        def read(self, name):
            return out[name] if name in out else zi.read(name)
    done = 0
    for s in L.shapes:
        if s.group != group or STONE not in {m.split("__")[0] for m in L.materials(s)} and s.file not in out:
            continue
        data = mended(Files(), s, change)
        if data is not None:
            out[s.file] = data
            done += 1
    return {"grain_shapes": done}


def main(root):
    import bng
    from config import LEVEL_NAME
    from level_shapes import LevelShapes, write_files
    zi, out = bng.LevelFiles(root), {}
    rep = lay(zi, LevelShapes(zi, f"levels/{LEVEL_NAME}"), "roads/sidewalks", out)
    write_files(zi, out)
    print("kerb_grain:", json.dumps(rep), flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
