"""v3.6: a slope at every edge of the asphalt that stands over the ground beside it (a finishing step of build_level.py, FINISH;
alone: python edge_lips.py ROOT [REPORT]). It works on a build (.dae) and on a released level (.cdae, with its collision shapes).

road_lips (v3.5) moved the feet of the upright skirts outwards. A column of them that would fold (the inside of a tight corner,
the round end of the green between two roads) or whose ground it did not reach stayed upright, between neighbours that slope: the
edge looks like teeth, with dark gaps between them. And the ground has changed since: where the terrain skin lay against the
edge, the terrain of one_ground lies a little lower (short gaps deeper than 15 cm in 120 blocks of 96 m: 184 in v3.5, 334 after).

Along the outline of the carriageways, seen from above, every stretch without a slope of its own whose ground lies lower gets one:
the slope and the reach of road_lips, down to the ground as it is now. It is laid before the skirt, which stays behind it. At a
corner two stretches share one foot, so there is no gap between them; towards an old slope the new one goes on for a stretch, a
little under it. An edge stays upright where the ground is not reached (a wall, a bridge, a steep bank) or where another paved
surface lies under the slope.
After one_ground (the ground must be final), before the steps that measure it (bank_ground)."""
import sys
import numpy as np
import shapely
from edge_bites import CELL, LEVEL, PAD, GRID, heights, outward, step
from level_shapes import normals_of, pairs
from road_lips import BURY, RUN_MAX, TAN

BESIDE = 0.05          # m from the edge where the ground is looked at
OPEN = 0.06            # m: ground so much lower there shows the side of the road
PIECE = 0.75           # m: longer stretches of the outline are cut
EVERY = 0.05           # m between the tries along the slope
WALL_UP = 3.0          # m: a wall or a surface up to this over the slope ends it
UNDER = 1.0            # m under the slope: another paved surface there keeps the edge upright
BELOW = 0.015          # m: ... the new slope goes on under an old one
UV_OUT = 1.25          # the picture on a slope is so much longer than on the map: later steps tell slopes from tops by that


def face_heights(P, z, T, lo, hi):
    """(n,) is there a face of T lo..hi m from the height z at the points P (n, 2)."""
    out = np.zeros(len(P), bool)
    i, t = pairs(np.c_[P, z], T, 0.002)
    if len(i):
        n = normals_of(T[t])
        d = T[t, 0, 2] - ((P[i] - T[t, 0, :2]) * n[:, :2]).sum(1) / n[:, 2] - z[i]
        out[i[(d >= lo) & (d <= hi)]] = True
    return out


def feet(F, near, P, z, m):
    """(n,) how far along m (n, 2) the slope from the edge P (n, 2) at the height z meets the ground (0: it does not)."""
    s = np.arange(EVERY, RUN_MAX + 1e-6, EVERY)
    Q = (P[:, None] + m[:, None] * s[None, :, None]).reshape(-1, 2)
    line = (z[:, None] - TAN * s).ravel()
    paved = np.concatenate([near["other"], near["road"]])
    met = (F.ground.at(*Q.T) >= line) | face_heights(Q, line, paved, 0, WALL_UP) | face_heights(Q, line, near["solid"], 0, WALL_UP)
    met = met.reshape(-1, len(s))
    under = face_heights(Q, line, paved, -UNDER, 0).reshape(-1, len(s))
    k = np.where(met.any(1), met.argmax(1), len(s))
    u = np.where(under.any(1), under.argmax(1), len(s))
    return np.where((k < len(s)) & (u >= k), s[np.minimum(k, len(s) - 1)], 0.0)


def lips(F, x0, y0):
    """The slopes that the block at x0, y0 lacks: [(faces (k, 3, 3), the places (k, 3, 2) their picture is taken from, a point of
    the road beside, m)]."""
    lo, hi = np.array([x0, y0]) - PAD, np.array([x0, y0]) + CELL + PAD
    near = {k: F.near(k, lo, hi) for k in ("road", "lips", "other", "solid")}
    A = near["road"]
    if not len(A):
        return []
    U = shapely.union_all(shapely.polygons(A[:, :, :2]), grid_size=GRID)
    out = []
    for p in shapely.get_parts(U):
        p = shapely.geometry.polygon.orient(p)                     # the road on the left of every ring
        for ring in (p.exterior, *p.interiors):
            b = ring.bounds
            if b[0] > x0 + CELL or b[1] > y0 + CELL or b[2] < x0 or b[3] < y0:
                continue
            P = shapely.get_coordinates(shapely.segmentize(ring, PIECE))[:-1]
            P = P[np.hypot(*(P - np.roll(P, 1, 0)).T) > 0.004]
            if len(P) < 3:
                continue
            e = np.stack([P, np.roll(P, -1, 0)], 1)
            n = outward(e)
            mid = e.mean(1)
            here = ((mid >= [x0, y0]) & (mid < [x0 + CELL, y0 + CELL])).all(1)
            z, apart = heights(P, A)
            z[~(apart < LEVEL)] = np.nan
            zz = np.stack([z, np.roll(z, -1)], 1)
            i = np.flatnonzero(here & np.isfinite(zz).all(1))
            if not len(i):
                continue
            f = np.array([0.25, 0.5, 0.75])
            q = (e[i, 0][:, None] * (1 - f[:, None]) + e[i, 1][:, None] * f[:, None] + n[i][:, None] * BESIDE).reshape(-1, 2)
            zq = (zz[i, 0][:, None] * (1 - f) + zz[i, 1][:, None] * f).ravel()
            shut = F.ground.at(*q.T) > zq - OPEN
            for k in ("road", "lips", "other", "solid"):
                shut |= face_heights(q, zq, near[k], -0.1, WALL_UP)
            i = i[(~shut).reshape(-1, 3).sum(1) >= 2]
            if not len(i):
                continue
            # one foot for both stretches at a corner: along the mean of their normals, as far from both edges
            m = n + np.roll(n, 1, 0)
            m /= np.maximum((m * m).sum(1) / 2, 1.0)[:, None]      # (at a sharp corner not all the way)
            run = np.zeros(len(P))
            v = np.unique(np.r_[i - 1, i, i + 1, i + 2] % len(P))
            v = v[np.isfinite(z[v])]
            run[v] = feet(F, near, P[v], z[v], m[v])

            def wide(i):
                j = (i + 1) % len(P)
                return i[(run[i] + run[j] > np.where(np.minimum(run[i], run[j]) > 0, 0.1, 0.15)) & np.isfinite(zz[i]).all(1)]
            i = wide(i)
            more = wide(np.setdiff1d(np.r_[i - 1, i + 1] % len(P), i))
            down = np.r_[np.zeros(len(i)), np.full(len(more), BELOW)]
            i = np.r_[i, more]
            top = np.c_[P, z]
            foot = np.c_[P + m * run[:, None], z - TAN * run - BURY * (run > 0)]
            flat = P + m * run[:, None] * UV_OUT
            j = (i + 1) % len(P)
            at = mid[i] - n[i] * 0.04
            za, _ = heights(at, A)
            for a, b, c, h, dz in zip(i, j, at, za, down):
                if not np.isfinite(h):
                    continue
                fa, fb, ua, ub = foot[a], foot[b], flat[a], flat[b]
                if (fb - fa)[:2] @ (P[b] - P[a]) <= 0:             # the feet cross: one for both
                    fa = fb = (fa + fb) / 2
                    ua = ub = (ua + ub) / 2
                T = np.array([(top[a], fa, fb), (top[a], fb, top[b])])
                uv = np.array([(P[a], ua, ub), (P[a], ub, P[b])])
                k = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1) > 1e-4
                k &= normals_of(T)[:, 2] > 0
                if k.any():
                    out.append((T[k] - [0, 0, dz], uv[k], np.r_[c, h], float(np.hypot(*(P[b] - P[a]))) * (dz == 0)))
    return out


def edge_lips_step(root, report=None, workers=None):
    """The step on a level's folder."""
    return step("edge_lips", root, lips, lambda B: {"metres": round(sum(b[3] for b in B))}, False, report, workers)


if __name__ == "__main__":
    edge_lips_step(*sys.argv[1:3])
