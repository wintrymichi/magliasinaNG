"""v3.6: straight tops for the retaining walls along the road Magliaso - Pura (a finishing step of build_level.py, FINISH;
alone: python wall_tops.py ROOT [REPORT]; on a build and on a released level).

The walls 'rwalls_*' take their height from the terrain survey: foot plus measured height, smoothed over a few metres
(walls.roadside_runs). The top of a real wall is a straight line, or a few of them; these went up and down by half a metre
every 5-10 m, and one stood in the bend after Pura (-205,-93) like the back of a whale (michi's screenshots of 2026-12-24).

straight_top() replaces the line of a top by straight pieces, at least SHORT m long, that stay near it (EPS); the two ends
keep their height. walls.roadside_runs() uses it, so a new build has straight walls from the start, and this step does the same
to a level that has the old ones: only heights change, by a few decimetres. The corners of the faces between foot and top go
in proportion, the stones keep their size (the texture goes on with the height), and a fence on a wall goes with its top."""
import json, os, sys, time
import numpy as np
from scipy.spatial import cKDTree
import bng
from config import LEVEL_NAME, PROJECT, WORK
from level_shapes import LevelShapes, moved, on_faces, texture_goes_on, write_files

EPS = 0.45             # m: a straight piece leaves the measured line by about this at most
SHORT = 5.0            # m: the shortest piece
STEP = 0.5             # m between the stations of a run
WIDE = 2.1             # m behind the face: the cap (1.75 m) and a little
FRONT = 0.4            # m in front of it
SEEN = 0.03            # m: a smaller change is none
ON_TOP = ("roads/fences", "roads/guardrails")


def straight_top(s, z, eps=EPS, short=SHORT):
    """The heights z at the places s (m along the wall) as a line of straight pieces."""
    s, z = np.asarray(s, np.float64), np.asarray(z, np.float64)

    def split(a, b):
        if s[b] - s[a] < 2 * short:
            return []
        e = np.abs(z[a:b + 1] - z[a] - (z[b] - z[a]) * (s[a:b + 1] - s[a]) / (s[b] - s[a]))
        e[(s[a:b + 1] - s[a] < short) | (s[b] - s[a:b + 1] < short)] = -1
        k = a + int(np.argmax(e))
        return split(a, k) + [k] + split(k, b) if e.max() >= eps else []

    def fit(k):
        """The heights of the knots (the ends fixed, the others by least squares) and the squares left."""
        A = np.stack([np.interp(s, s[k], np.eye(len(k))[i]) for i in range(len(k))], 1)
        h = np.r_[z[0], np.zeros(len(k) - 2), z[-1]]
        if len(k) > 2:
            h[1:-1] = np.linalg.lstsq(A[:, 1:-1], z - A[:, [0, -1]] @ h[[0, -1]], rcond=None)[0]
        return h, float(((A @ h - z) ** 2).sum())
    k = [0] + split(0, len(s) - 1) + [len(s) - 1]
    h, best = fit(k)
    for _ in range(8):                                             # the knots slide to where the line fits best
        was = best
        for i in range(1, len(k) - 1):
            for d in (-6, -3, -1, 1, 3, 6):
                q = list(k)
                q[i] = min(max(q[i] + d, 0), len(s) - 1)
                if s[q[i]] - s[q[i - 1]] >= short and s[q[i + 1]] - s[q[i]] >= short:
                    g, r = fit(q)
                    if r < best - 1e-9:
                        k, h, best = q, g, r
        if best >= was - 1e-9:
            break
    return np.interp(s, s[k], h)


def along(xy):
    return np.r_[0, np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))]


def runs_of(zi, L):
    """The walls as they stand: stations (n, 2), the direction away from the road (n, 2), the heights of foot and top."""
    import walls
    f = next((p for p in (os.path.join(d, "roadside_walls.json") for d in (WORK, os.path.join(PROJECT, "dati")))
              if os.path.exists(p)), None)
    S = [s for s in L.shapes if s.group == "walls" and "/rwalls_" in s.file]
    if f is None or not S:
        return [], S
    P, C = [], []
    for s in S:
        for mat, t in L.tris(s):
            P.append(t.reshape(-1, 3))
            if mat.endswith("_top"):
                C.append(t)
    if not C:                                                      # (zone ti_0_m1: three pieces of a wall without a top)
        return [], S
    P, C = np.concatenate(P), np.concatenate(C)
    tree = cKDTree(P[:, :2])
    out = []
    with open(f) as g:
        runs = walls.roadside_runs(json.load(g))
    for r in runs:
        xy = np.asarray(r["pts"])[:, :2]
        T = np.gradient(xy, axis=0)
        T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
        away = r["side"] * np.stack([-T[:, 1], T[:, 0]], 1)
        # the top: the cap over a point a little behind the face (the ends: over the wall, not beside it)
        q = xy + away * 0.6
        q[0], q[-1] = q[0] + T[0] * 0.05, q[-1] - T[-1] * 0.05
        face, w, _ = on_faces(np.c_[q, np.full(len(q), 1e4)], C, 0, 2e4)
        ok = face >= 0
        if ok.mean() < 0.8:
            continue
        s = along(xy)
        top = np.interp(s, s[ok], (C[face[ok], :, 2] * w[ok]).sum(1))
        near = tree.query_ball_point(xy, 0.6)
        foot = np.array([P[i, 2].min() if i else np.nan for i in near])
        k = np.isfinite(foot)
        out.append((xy, away, np.interp(s, s[k], foot[k]), top, straight_top(s, top)))
    return out, S


def wall_tops_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    L = LevelShapes(zi, f"levels/{LEVEL_NAME}")
    runs, S = runs_of(zi, L)
    rep = {"walls": len(runs), "changed": 0, "metres": 0.0, "up_max": 0.0, "down_max": 0.0, "files": 0}
    runs = [r for r in runs if np.abs(r[4] - r[3]).max() > SEEN]
    if not runs:
        print("wall_tops: no roadside walls, or they are straight", rep, flush=True)
        return rep
    X, A, F, Z, N = (np.concatenate([r[i] for r in runs]) for i in range(5))
    rep.update(changed=len(runs), metres=round(len(X) * STEP), up_max=round(float((N - Z).max()), 2),
               down_max=round(float((Z - N).max()), 2))
    tree = cKDTree(X)

    def lift(W, on_top):
        """dz of the points W: in proportion between foot and top; on_top: only what stands on the wall."""
        dz = np.zeros(len(W))
        d, i = tree.query(W[:, :2], k=3, distance_upper_bound=WIDE + 0.5)
        best = np.full(len(W), np.inf)
        for c in range(3):                                         # of the three nearest stations the one it is square to
            j = np.where(np.isfinite(d[:, c]), i[:, c], 0)
            v = W[:, :2] - X[j]
            off = (v * A[j]).sum(1)
            side = np.abs(v[:, 0] * A[j, 1] - v[:, 1] * A[j, 0])
            t = (W[:, 2] - F[j]) / np.maximum(Z[j] - F[j], 0.1)
            ok = np.isfinite(d[:, c]) & (off > -FRONT) & (off < WIDE) & (side < 0.6) & (side < best)
            ok &= (W[:, 2] > Z[j] - 0.1) & (W[:, 2] < Z[j] + 3) if on_top else t < 1.2
            best[ok] = side[ok]
            dz[ok] = ((N - Z)[j] * np.clip(t, 0, 1))[ok]
        return dz
    out = {}

    def wall(W, finest, Nr, U):
        dz = lift(W, False)
        return dz, None, texture_goes_on(W, Nr, U, dz) if Nr is not None and U is not None else None
    lo, hi = X.min(0) - WIDE - 1, X.max(0) + WIDE + 1
    for s in S + [s for s in L.others if "/rwalls_" in s.file]:
        data = moved(zi, s, wall)
        if data is not None:
            out[s.file] = data
    for s in L.shapes + L.others:
        if s.group in ON_TOP and (s.rot is None or np.allclose(s.rot, np.eye(3))):
            b = L.bounds(s)
            if b is not None and (b[0][:2] < hi).all() and (b[1][:2] > lo).all():
                data = moved(zi, s, lambda W, finest, Nr, U: lift(W, True))
                if data is not None:
                    out[s.file] = data
                    rep["fences"] = rep.get("fences", 0) + 1
    write_files(zi, out)
    rep.update(files=len(out), seconds=round(time.time() - t0))
    print("wall_tops:", rep, flush=True)
    if report:
        with open(report, "w") as f:
            json.dump(rep, f, indent=1)
    return rep


if __name__ == "__main__":
    wall_tops_step(*sys.argv[1:3])
