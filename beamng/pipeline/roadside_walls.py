"""Retaining walls beside the Strada Cantonale Magliaso - Pura that the cadastral survey does not have, from the 0.5 m
terrain model alone.

From the edge of the carriageway (road_profile.py) the terrain is read outwards every D_STEP m. A step that begins
within START m of the edge, rises at STEEP degrees or more and is at least MIN_H m high is the face of a wall: soil
does not stand that steep, and the terrain model smears a vertical face over one or two of its cells, so a wall of
2 m still shows 60 degrees. A run of such stations (gaps up to GAP_S m closed) at least MIN_RUN m long becomes a wall;
nothing where the survey has one already (0.6 m around it) nor beside an open edge (a junction, a yard).
work/roadside_walls.json: [{side, s0, s1, pts [[x, y, z foot, z crest], ...]}], read by walls.py (roadside_runs smooths
and joins the runs), fences.py and wall_tops.py; written on demand (load()).
"""
import json, os, pickle
import numpy as np
import shapely
from scipy.ndimage import binary_closing, gaussian_filter1d, label, median_filter
from config import WORK
from geo import Grid
import road_profile

D_STEP = 0.25            # m between the samples across
REACH = 4.0              # m from the edge
START = 2.0              # m from the edge: the face begins within it
STEEP, FOLLOW = 60.0, 45.0       # degrees: where a face begins, and as long as it goes on
MIN_H, MAX_H = 1.2, 8.0  # m
GAP_S = 3.0              # m along the road
MIN_RUN = 8.0            # m
FILE = "roadside_walls.json"


def step_of(z):
    """(offset index, foot over the edge, height) of the steep step in one profile z (from the edge outwards), or None."""
    slope = np.gradient(z, D_STEP)
    steep = slope > np.tan(np.radians(STEEP))
    if not steep[:int(START / D_STEP) + 1].any():
        return None
    a = b = int(np.argmax(steep))
    while b + 1 < len(z) and slope[b + 1] > np.tan(np.radians(FOLLOW)):
        b += 1
    a = max(a - 1, 0)                                # the gradient sees the step one sample early
    h = z[b] - z[a]
    return (a, z[a] - z[0], min(h, MAX_H)) if h >= MIN_H else None


def runs_beside(rp, height, taken=None):
    """The walls beside the profile rp (road_profile) on the terrain `height`(x, y); taken: ground of known walls."""
    s, C, N = rp["s"], rp["C"], rp["N"]
    off = np.arange(0.0, REACH + 1e-6, D_STEP)
    out = []
    for side, edge, opened in ((1, rp["tL"], rp["openL"]), (-1, rp["tR"], rp["openR"])):
        xy = C[:, None, :] + N[:, None, :] * (edge[:, None] + side * off[None])[..., None]
        z = np.asarray(height(xy[..., 0].ravel(), xy[..., 1].ravel()), float).reshape(xy.shape[:2])
        hit = np.zeros(len(s), bool)
        face, foot, high = (np.full(len(s), np.nan) for _ in range(3))
        for i in np.flatnonzero(~np.asarray(opened, bool) & np.isfinite(z).all(1)):
            st = step_of(z[i])
            if st is None:
                continue
            p = xy[i, st[0]]
            if taken is not None and shapely.contains_xy(taken, p[0], p[1]):
                continue
            hit[i], face[i], foot[i], high[i] = True, off[st[0]], z[i, 0] + st[1], st[2]
        lab, n = label(binary_closing(hit, structure=np.ones(int(GAP_S / road_profile.STEP) | 1)) | hit)
        for q in range(1, n + 1):
            ii = np.flatnonzero(lab == q)
            ok = hit[ii]
            if s[ii[-1]] - s[ii[0]] < MIN_RUN or ok.sum() < 3:
                continue
            f, b, h = (np.interp(s[ii], s[ii][ok], v[ii][ok]) for v in (face, foot, high))
            f = median_filter(f, 7, mode="nearest")
            h = gaussian_filter1d(median_filter(h, 17, mode="nearest"), 3, mode="nearest")     # the crest follows the wall
            P = C[ii] + N[ii] * (edge[ii] + side * f)[:, None]
            out.append({"side": side, "s0": float(s[ii[0]]), "s1": float(s[ii[-1]]),
                        "pts": np.column_stack([P, b, b + h]).round(3).tolist()})
    return out


def main():
    av = pickle.load(open(os.path.join(WORK, "av_local.pkl"), "rb"))
    known = shapely.union_all([g.buffer(0.6) for k in ("SOSF", "SOLI") for g, _ in av[k].get("muro", [])])
    shapely.prepare(known)
    runs = runs_beside(road_profile.load(), Grid.load(os.path.join(WORK, "dtm05.npz")).sample, known)
    tmp = os.path.join(WORK, f"roadside_walls_{os.getpid()}.json")
    with open(tmp, "w") as f:
        json.dump(runs, f)
    os.replace(tmp, os.path.join(WORK, FILE))
    print("walls beside the Strada Cantonale in the terrain model: %d, %.0f m"
          % (len(runs), sum(r["s1"] - r["s0"] for r in runs)), flush=True)


def load():
    """The runs of work/roadside_walls.json, measured now when the file is not there."""
    f = os.path.join(WORK, FILE)
    if not os.path.exists(f):
        main()
    with open(f) as h:
        return json.load(h)


if __name__ == "__main__":
    main()
