"""No mounds over shallow tunnels (2026-12-31). Ticino zones only, before clean_ground.

tunnels.py gives every tube the height of its kind (a track's vault ends 6.3 m to 7.3 m over the ballast, the funicular's too) and
raises the ground COVER_MIN over the shell where the tube is not deep enough (tunnels.mound). In a town that made hills on flat
squares: 2 m of rock on the tracks' side of the station of Lugano and in front of the cathedral San Lorenzo, 6 m along the
funicular below it (michi, 2026-12-30: "il terreno che salta fuori ogni tanto").

The ground without the mound is the opening of the ground over a window wider than the mound (a slope stays as it is). Where the tube
stands into it and the mound buries a street, a square or a pavement, the tube of a track is pressed: heights over the floor shrink in
proportion, never to less than CLEAR (a road tunnel keeps its height, and a hillside its mound).
The mound goes down to the old ground, or to the pressed shell where that still stands out, and the cap over the holes
with it. A second run finds the tubes low enough.
    python low_tubes.py LEVELROOT [--level ti_1_0] [--report x.json]"""
import argparse, json, os, re, time
import numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
import level_shapes as ls

WINDOW = 15            # squares: wider than a tube and its mound (22.5 m)
ROUND = 30             # squares looked at round a tube
MOUND = 0.4            # m of ground over the opened one that is a mound
COVER = 0.3            # m of ground over the pressed shell
SHELL = 0.5            # m, tunnels.SHELL
CLEAR = 3.6            # m of clear height that stay over a track
CABLE, STEEP = 2.7, 0.12   # ... and of a funicular, whose track climbs more than STEEP
NEAR = 8.0             # m round the floor where a buried street or square is looked for
ROADS = ("roads/surfaces", "roads/sidewalks", "roads/islands")
REACH = 12.0           # m beside the floor's middle that belong to the mound
SMOOTH = 8.0           # m along which the pressing comes and goes
NO_FLOOR = re.compile(r"tunnel_|steep_bank|rail_|sleeper|guide|paint|walk")


def pressed(floor, top, target, clear):
    """The factor for the heights over the floor so that the shell's top comes COVER under target, at least clear + SHELL high."""
    h = np.maximum(top - floor, 0.1)
    return np.clip(np.maximum(target - COVER - floor, clear + SHELL) / h, 0, 1)


def climb(F):
    """How steep the floor points F lie, from end to end."""
    if len(F) < 3:
        return 0.0
    A = np.column_stack([F[:, :2] - F[:, :2].mean(0), np.ones(len(F))])
    return float(np.linalg.norm(np.linalg.lstsq(A, F[:, 2], rcond=0.05)[0][:2]))


def buried(L, ter, H, box):
    """The points of the roads, squares and pavements in the box that lie under the ground."""
    out = [np.zeros((0, 3))]
    for s in L.shapes:
        if not s.group.startswith(ROADS):
            continue
        lo, hi = L.bounds(s)
        if lo[0] > box[2] or lo[1] > box[3] or hi[0] < box[0] or hi[1] < box[1]:
            continue
        for _, T in L.tris(s):
            P = np.concatenate([T.reshape(-1, 3), T.mean(1)])
            P = P[(P[:, 0] > box[0]) & (P[:, 1] > box[1]) & (P[:, 0] < box[2]) & (P[:, 1] < box[3])]
            out.append(P[ground_at(ter, H, P) > P[:, 2] + MOUND] if len(P) else P)
    return np.concatenate(out)


def ground_at(ter, A, P):
    """The values of the ground's array A at the points P."""
    return ndi.map_coordinates(A, [(P[:, 1] - ter.y0) / ter.sq, (P[:, 0] - ter.x0) / ter.sq], order=1, mode="nearest")


def tube(ter, H, parts, L):
    """(floor points (k, 2), their heights, factors) of a tube that has to be pressed, or None."""
    fl = [T for m, T in parts.items() if not NO_FLOOR.search(m)]
    shell = [T for m, T in parts.items() if re.search(r"tunnel_(wall|base|panel)", m)]
    if not fl or not shell or not any("ballast" in m for m in parts):
        return None
    F = np.concatenate(fl).mean(1)
    _, i = np.unique(np.floor(F[:, :2]), axis=0, return_index=True)      # one point per square metre is enough
    F = F[i]
    W = np.concatenate(shell).reshape(-1, 3)
    near = cKDTree(W[:, :2]).query_ball_point(F[:, :2], 5.0)
    top = np.array([W[j, 2].max() if len(j) else np.nan for j in near])
    r, c = ((F[:, 1] - ter.y0) / ter.sq).astype(int), ((F[:, 0] - ter.x0) / ter.sq).astype(int)
    ok = np.isfinite(top) & (r >= 0) & (c >= 0) & (r < ter.n) & (c < ter.n)
    F, top, r, c = F[ok], top[ok], r[ok], c[ok]
    if not len(F):
        return None
    a, b = max(r.min() - ROUND, 0), max(c.min() - ROUND, 0)
    G = H[a:r.max() + ROUND + 1, b:c.max() + ROUND + 1]
    O = ndi.grey_opening(G, size=(WINDOW, WINDOW))
    g, o = G[r - a, c - b], O[r - a, c - b]
    cov = (g > top - 0.3) & (g > o + MOUND)                 # under a mound; the floor in front of a portal is not
    if not cov.any():
        return None
    # on a hillside the mound is the slope tunnels.py mended; here only one that buries a street or a square goes
    B = buried(L, ter, H, (F[:, 0].min() - NEAR, F[:, 1].min() - NEAR, F[:, 0].max() + NEAR, F[:, 1].max() + NEAR))
    if not len(B):
        return None
    d, j = cKDTree(B[:, :2]).query(F[:, :2])
    cov &= (d < NEAR) & (B[j, 2] > F[:, 2] - 1.0)
    if not cov.any():
        return None
    k = np.where(cov, pressed(F[:, 2], top, o, CABLE if climb(F) > STEEP else CLEAR), 1.0)
    roof = g > top - 0.3                                     # inside the hill: a deep stretch keeps its height
    d, j = cKDTree(F[roof, :2]).query(F[:, :2])
    k = np.where(roof, k, k[roof][j])                      # the portal is as high as the tube behind it
    near = cKDTree(F[:, :2]).query_ball_point(F[:, :2], SMOOTH / 2)
    k = np.array([k[q].mean() for q in near])
    return (F, k, (a, b), O) if k.min() < 0.98 else None


class Press:
    """How far the points P of one tube go down: heights over its floor points F times their factors k."""

    def __init__(self, F, k):
        self.F, self.k, self.tree = F, k, cKDTree(F[:, :2])

    def __call__(self, P):
        d, j = self.tree.query(P[:, :2], k=min(4, len(self.F)))
        d, j = d.reshape(len(P), -1), j.reshape(len(P), -1)
        w = 1 / (d + 0.5) ** 2
        w /= w.sum(1)[:, None]
        f, q = (self.F[j, 2] * w).sum(1), (self.k[j] * w).sum(1)
        return np.where(P[:, 2] > f + 0.3, (q - 1) * (P[:, 2] - f - 0.3), 0.0)


def low_tubes_step(root, report=None, level=None):
    import bng
    from config import LEVEL_NAME
    from clean_ground import forest_changes
    t0 = time.time()
    level = level or LEVEL_NAME
    zi, lv = bng.LevelFiles(root), f"levels/{level}"
    L, ter = ls.LevelShapes(zi, lv), ls.Terrain(zi, lv)
    H = ter.z0 + ter.q.astype(np.float64) * (ter.maxh / 65535)
    new, out, rep = H.copy(), {}, {"tubes": 0, "vertices": 0, "most_m": 0.0, "list": []}
    caps = []
    for s in L.shapes:
        if s.group != "tunnels" or "/tunnel_" not in s.file:
            continue
        parts = {}
        for m, T in L.tris(s):
            parts.setdefault(m, []).append(T)
        parts = {m: np.concatenate(v) for m, v in parts.items()}
        t = tube(ter, H, parts, L)
        if t is None:
            continue
        F, k, (a, b), O = t
        lower = Press(F, k)
        tree = lower.tree
        # the ground: the old one, or the shell and 1:1 down from it
        n, m = O.shape
        top = np.full((n, m), -np.inf)
        for mat, T in parts.items():
            if "tunnel_" in mat or "sleeper" in mat:
                P = T.reshape(-1, 3)
                z = P[:, 2] + lower(P)
                q = np.stack([z, z, z, z], 1).ravel()
                r, c = (P[:, 1] - ter.y0) / ter.sq - a, (P[:, 0] - ter.x0) / ter.sq - b
                rr = np.stack([np.floor(r), np.floor(r), np.ceil(r), np.ceil(r)], 1).ravel().astype(int)
                cc = np.stack([np.floor(c), np.ceil(c), np.floor(c), np.ceil(c)], 1).ravel().astype(int)
                ok = (rr >= 0) & (cc >= 0) & (rr < n) & (cc < m)
                np.maximum.at(top, (rr[ok], cc[ok]), q[ok])
        top = ndi.maximum_filter(top, 3) + 0.1
        v, u = np.mgrid[-5:6, -5:6]
        cone = np.hypot(u, v) * -ter.sq
        side = ndi.grey_dilation(np.where(np.isfinite(top), top, -1e4), structure=cone)
        want = np.maximum(O, side)
        rr, cc = np.mgrid[a:a + n, b:b + m]
        d, j = tree.query(np.stack([ter.x0 + cc * ter.sq, ter.y0 + rr * ter.sq], -1).reshape(-1, 2))
        zone = ((d < REACH) & (k[j] < 0.98)).reshape(n, m)
        G = new[a:a + n, b:b + m]
        G[zone] = np.minimum(G, want)[zone]
        cap = [T for mat, T in parts.items() if "steep_bank" in mat]
        caps.append((s, lower, cKDTree(np.concatenate(cap).reshape(-1, 3)) if cap else None))
        rep["tubes"] += 1
        rep["list"].append({"file": os.path.basename(s.file), "at": F[k.argmin(), :2].round().tolist(), "factor": round(float(k.min()), 2)})
    q = np.minimum(ter.q, np.clip(np.round((new - ter.z0) / ter.maxh * 65535), 0, 65535).astype(ter.q.dtype))
    new = ter.z0 + q * (ter.maxh / 65535)
    drop = H - new

    for s, lower, cap in caps:
        def change(W, finest, N, U):
            dz = lower(W)
            if cap is not None:
                on = cap.query(W, distance_upper_bound=0.01)[0] < 0.01
                on &= ground_at(ter, H, W) - W[:, 2] < 1.0                   # a cap's own foot in the tube goes with the tube
                dz[on] = -ground_at(ter, drop, W[on])
            return dz
        data = ls.moved(zi, s, change)
        if data is not None:
            out[s.file] = data
    rep["vertices"], rep["most_m"] = int((drop > 0).sum()), round(float(drop.max()), 2)
    if rep["vertices"]:
        fo, rep["forest_items"] = forest_changes(zi, lv, ter, H, new)
        out.update(fo)
        out[ter.name] = ter.file(q)
    if out:
        ls.write_files(zi, out)
    if report:
        with open(report, "w") as f:
            json.dump(rep, f, indent=1)
    print("low_tubes:", json.dumps(rep), "%.0f s" % (time.time() - t0), flush=True)
    return rep


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root")
    ap.add_argument("--level", help="the level's folder name; or else that of the configuration")
    ap.add_argument("--report")
    a = ap.parse_args()
    low_tubes_step(os.path.abspath(a.root), a.report, a.level)
