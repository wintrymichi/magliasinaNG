"""Cross-section profile of the Strada Cantonale Magliaso - Pura along its axis (cantonale_axis.py).

For every station s (0.5 m) of the smoothed axis the cadastral carriageway ('strada_sentiero' polygons near it) is cut
across: the stretch of the cut under the axis (the nearest one within REACH m where the axis runs beside the survey)
gives the left and right edge, the width and the middle. Where the paved area goes on beyond MAXW m (junctions,
squares, driveways) the edge is marked as open; stations without any carriageway take the edges of their neighbours.
work/road_profile.npz: s, C (axis xy), T, N (left normal), tL, tR, openL, openR, center (xy), width, z_center.
Written from the survey the build downloads, on demand (load()).
"""
import os, pickle
import numpy as np
import shapely
from scipy.ndimage import gaussian_filter1d, median_filter
from config import WORK
from geo import Grid
import cantonale_axis

STEP = 0.5
MAXW = 9.0
REACH = 4.0              # m from the axis: the carriageway beside it
LEAST = 3.0              # m: a narrower run is a sliver of the survey (the edge of a zone cuts the road askew), no carriageway
FILE = "road_profile.npz"


def edges(inside, tt):
    """(right, left, open right, open left) of the run of inside cells (n, k) at offsets tt under the axis, or the
    nearest one within REACH; NaN where there is none."""
    n, k = inside.shape
    tL, tR = np.full(n, np.nan), np.full(n, np.nan)
    for i in range(n):
        d = np.diff(np.r_[0, inside[i].astype(int), 0])
        a, b = np.flatnonzero(d == 1), np.flatnonzero(d == -1) - 1
        if not len(a):
            continue
        dist = np.maximum(np.maximum(tt[a], -tt[b]), 0.0)          # 0: the run holds the axis
        j = int(np.argmin(dist))
        if dist[j] <= REACH:
            tR[i], tL[i] = tt[a[j]], tt[b[j]]
    return tR, tL, tR <= -MAXW + 0.1, tL >= MAXW - 0.1


def profile(axis, road):
    """The profile of the axis (n, 2) over the carriageway polygons `road` (everything but z_center)."""
    seg = np.linalg.norm(np.diff(axis, axis=0), axis=1)
    s0 = np.concatenate([[0], np.cumsum(seg)])
    s = np.arange(0, s0[-1], STEP)
    X = gaussian_filter1d(np.interp(s, s0, axis[:, 0]), 4, mode="nearest")
    Y = gaussian_filter1d(np.interp(s, s0, axis[:, 1]), 4, mode="nearest")
    C = np.column_stack([X, Y])
    T = np.column_stack([np.gradient(X), np.gradient(Y)])
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    N = np.column_stack([-T[:, 1], T[:, 0]])
    tt = np.arange(-MAXW, MAXW + 0.01, 0.05)
    pts = C[:, None, :] + N[:, None, :] * tt[None, :, None]
    shapely.prepare(road)
    tR, tL, openR, openL = edges(shapely.contains_xy(road, pts[..., 0], pts[..., 1]), tt)
    with np.errstate(invalid="ignore"):
        ok = tL - tR >= LEAST
    if not ok.any():                                 # no survey here (a zone away from the road): 6 m on the axis
        tL, tR = np.full(len(s), 3.0), np.full(len(s), -3.0)
    elif not ok.all():
        tL, tR = np.interp(s, s[ok], tL[ok]), np.interp(s, s[ok], tR[ok])
    tL, tR = median_filter(tL, 5, mode="nearest"), median_filter(tR, 5, mode="nearest")
    # the middle: where one side is open (a junction, a square) half the usual width from the other edge
    width = tL - tR
    closed = ~(openL | openR)
    usual = median_filter(np.interp(s, s[closed], width[closed]), 81, mode="nearest") if closed.any() else width
    mid = np.where(openL & ~openR, tR + usual / 2, np.where(openR & ~openL, tL - usual / 2,
                   np.where(openL & openR, 0.0, 0.5 * (tL + tR))))
    mid = gaussian_filter1d(median_filter(mid, 21, mode="nearest"), 6, mode="nearest")
    return {"s": s, "C": C, "T": T, "N": N, "tL": tL, "tR": tR, "openL": openL, "openR": openR,
            "center": C + N * mid[:, None], "width": np.where(closed, width, usual)}


def main():
    av = pickle.load(open(os.path.join(WORK, "av_local.pkl"), "rb"))
    axis = cantonale_axis.axis()
    track = shapely.LineString(axis)
    road = shapely.union_all([g for g, _ in av["LCSF"].get("strada_sentiero", []) if g.distance(track) < 20]).buffer(0.02)
    p = profile(axis, road)
    p["z_center"] = Grid.load(os.path.join(WORK, "dtm05.npz")).sample(p["center"][:, 0], p["center"][:, 1])
    tmp = os.path.join(WORK, f"road_profile_{os.getpid()}.npz")
    np.savez(tmp, **p)
    os.replace(tmp, os.path.join(WORK, FILE))        # whole or not there: the walls are measured in forked workers
    closed = ~(p["openL"] | p["openR"])
    if closed.any():
        w = p["width"][closed]
        print("Strada Cantonale: %.0f m, carriageway median %.2f m, p10 %.2f, p90 %.2f"
              % (p["s"][-1], np.median(w), np.percentile(w, 10), np.percentile(w, 90)), flush=True)


def load():
    """work/road_profile.npz, written now when it is not there."""
    f = os.path.join(WORK, FILE)
    if not os.path.exists(f):
        main()
    return np.load(f)


if __name__ == "__main__":
    main()
