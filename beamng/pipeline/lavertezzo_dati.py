"""The gorge of the Verzasca at Lavertezzo out of swisstopo's survey (surface and terrain model of 0.5 m) and its
orthophoto, once, into two small files (2026-12-26; read by lavertezzo_gola.py):

    dati/lavertezzo_gola.npz   heights of the bare rock in cm, the bed of the pools, the level of the green water
    dati/lavertezzo_gola.jpg   the orthophoto laid along the river, 0.122 m a pixel

    python lavertezzo_dati.py SURVEY.npz ORTHO_DIR     # both from the workflow foto_lavertezzo.yml
"""
import json
import math
import os
import sys

import numpy as np
import shapely
from scipy import ndimage as ndi

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "dati")
DATA, PICTURE = os.path.join(HERE, "lavertezzo_gola.npz"), os.path.join(HERE, "lavertezzo_gola.jpg")
X0, Y0, N, CELL = -3192.0, 29460.0, 1024, 0.5              # the square of the survey that is read
# the gorge, level coordinates: from above the bridge down to the mouth of the stream of the village
GORGE = shapely.Polygon([
    (-3180, 29838), (-3166, 29832), (-3151, 29822), (-3131, 29805), (-3114, 29792), (-3089, 29784.5), (-3083, 29783),
    (-3069, 29774), (-3057, 29766), (-3043, 29757), (-3026, 29749), (-3009, 29737), (-2992, 29720), (-2974, 29704),
    (-2955, 29691), (-2938, 29680), (-2925, 29663), (-2923, 29649), (-2934, 29634), (-2934, 29617), (-2923, 29597),
    (-2909, 29574), (-2891, 29557), (-2880, 29543), (-2863, 29523), (-2849, 29511), (-2837, 29531), (-2823, 29534),
    (-2811, 29520), (-2817, 29503), (-2829, 29489), (-2843, 29480), (-2894, 29480), (-2899, 29506), (-2906, 29526),
    (-2923, 29546), (-2937, 29563), (-2954, 29571), (-2969, 29594), (-2980, 29611), (-2991, 29626), (-2997, 29640),
    (-3011, 29654), (-3020, 29666), (-3023, 29689), (-3034, 29703), (-3051, 29717), (-3069, 29731), (-3083, 29748),
    (-3094, 29755), (-3103, 29760), (-3114, 29771), (-3129, 29789), (-3151, 29803), (-3166, 29810), (-3180, 29817)])
# the stream of the village over the road bridge: its slabs and the pool
STREAM = shapely.Polygon([
    (-2826, 29555), (-2818, 29555), (-2813, 29558), (-2806, 29564), (-2799, 29573), (-2796, 29583), (-2791, 29596), (-2788, 29602), (-2778, 29602),
    (-2776, 29593), (-2778, 29580), (-2774, 29573), (-2772, 29564), (-2778, 29556), (-2784, 29546), (-2788, 29536), (-2792, 29530), (-2799, 29535.5),
    (-2806, 29540.5), (-2816, 29547), (-2823, 29551)])
AREA = shapely.union(GORGE, STREAM)
BRIDGE = ((-3109.29, 29750.96), (-3085.46, 29789.50))       # its axis, south-west to north-east
# the picture lies along the river: u from A towards B, v to the left of it
A, B, LENGTH, WIDTH = (-3194.7, 29825.7), (-2838.0, 29466.0), 499.712, 124.928
PX = LENGTH / 4096
MIDDLE = 25.0                                               # m: where the middle of the picture lies left of the line


# the stream lies in a free corner of the picture: from this point, in this direction, at these metres of the picture
POOL = 528.12                                               # m: the water of its pool by the road bridge
CORNER, TOWARDS, AT = (-2792.0, 29530.0), (0.5609, 0.8279), (87.5, 3.0)


def along(x, y):
    """(u, v) of the picture in 0-1, v from its lower edge, of level points."""
    L = math.hypot(B[0] - A[0], B[1] - A[1])
    tx, ty = (B[0] - A[0]) / L, (B[1] - A[1]) / L
    x, y = np.asarray(x, float), np.asarray(y, float)
    dx, dy = x - A[0], y - A[1]
    a, b = dx * tx + dy * ty, -dx * ty + dy * tx - MIDDLE + WIDTH / 2
    (cx, cy), (sx, sy) = CORNER, TOWARDS
    up = shapely.contains_xy(STREAM.buffer(3.0), x, y)
    a = np.where(up, AT[0] + (x - cx) * sx + (y - cy) * sy, a)
    b = np.where(up, AT[1] - (x - cx) * sy + (y - cy) * sx, b)
    return a / LENGTH, b / WIDTH


def back(u, v):
    """Level points of the picture's (u, v)."""
    L = math.hypot(B[0] - A[0], B[1] - A[1])
    tx, ty = (B[0] - A[0]) / L, (B[1] - A[1]) / L
    a, b = u * LENGTH, (v - 0.5) * WIDTH + MIDDLE
    x, y = A[0] + a * tx - b * ty, A[1] + a * ty + b * tx
    (cx, cy), (sx, sy) = CORNER, TOWARDS
    a, b = u * LENGTH - AT[0], v * WIDTH - AT[1]
    x2, y2 = cx + a * sx - b * sy, cy + a * sy + b * sx
    up = shapely.contains_xy(STREAM.buffer(2.5), x2, y2)
    return np.where(up, x2, x), np.where(up, y2, y)


def sample(im, o, x, y):
    s = im.shape[1] / (o["x1"] - o["x0"])
    j, i = ((x - o["x0"]) * s).astype(int), ((o["y1"] - y) * s).astype(int)
    return im[np.clip(i, 0, im.shape[0] - 1), np.clip(j, 0, im.shape[1] - 1)]


def levels(mask, z, X, Y):
    """The height of the water: flat across the river, falling along it."""
    L = math.hypot(B[0] - A[0], B[1] - A[1])
    s = (X * (B[0] - A[0]) + Y * (B[1] - A[1])) / L
    s = np.where(shapely.contains_xy(STREAM, X, Y), -X * TOWARDS[0] - Y * TOWARDS[1], s)
    out = np.zeros(mask.shape)
    lab, n = ndi.label(mask, np.ones((3, 3)))
    for k in range(1, n + 1):
        m = lab == k
        q, i = np.unique(np.round(s[m] / 2).astype(int), return_inverse=True)
        lv = np.array([np.percentile(z[m][i == j], 30) for j in range(len(q))])
        w = np.bincount(i).astype(float)
        run = [[lv[0], w[0], 1]]                             # falling (pool adjacent violators)
        for a, b in zip(lv[1:], w[1:]):
            run.append([a, b, 1])
            while len(run) > 1 and run[-1][0] > run[-2][0]:
                a2, b2, c2 = run.pop()
                a1, b1, c1 = run.pop()
                run.append([(a1 * b1 + a2 * b2) / (b1 + b2), b1 + b2, c1 + c2])
        lv = np.concatenate([[a] * c for a, _, c in run])
        lv = ndi.gaussian_filter1d(lv, 1.0, mode="nearest")
        out[m] = np.interp(s[m] / 2, q, lv)
    return out


def main(survey, ortho):
    from PIL import Image, ImageFilter
    Image.MAX_IMAGE_PIXELS = None
    z = np.load(survey)
    b = z["box"]
    i0, j0 = int(round((Y0 - b[1]) / CELL)), int(round((X0 - b[0]) / CELL))
    dsm, dtm = (z[k][i0:i0 + N + 1, j0:j0 + N + 1].astype(float) for k in ("dsm", "dtm"))
    X, Y = np.meshgrid(X0 + (np.arange(N + 1) + 0.5) * CELL, Y0 + (np.arange(N + 1) + 0.5) * CELL)
    o = json.load(open(os.path.join(ortho, "ortho.json")))
    im = Image.open(os.path.join(ortho, "ortho.jpg")).convert("RGB")
    C = sample(np.asarray(im.filter(ImageFilter.BoxBlur(2))), o, X, Y).astype(float)
    R, G, Bl = np.moveaxis(C, 2, 0)
    inside = shapely.contains_xy(AREA.buffer(1.5), X, Y)
    deck = shapely.contains_xy(shapely.LineString(BRIDGE).buffer(2.2, cap_style="flat"), X, Y)
    teal = (Bl > R + 12) & (G > R + 8) & (R < 110) & inside & ~deck & (dsm - dtm < 0.8)
    teal |= shapely.contains_xy(STREAM, X, Y) & (np.abs(dsm - POOL) < 0.13) & (C.mean(2) < 105)     # the stream's pool lies in the shade
    teal |= ndi.binary_dilation(teal, iterations=6) & deck & (dtm < 533.0)     # the pool goes on under the bridge
    teal = ndi.binary_opening(ndi.binary_closing(teal, iterations=3), iterations=1)
    teal = ndi.binary_fill_holes(teal) & inside
    lab, n = ndi.label(teal, np.ones((3, 3)))
    teal &= ndi.sum_labels(teal, lab, np.arange(n + 1))[lab] > 90              # pools of more than 22 m2
    # what stands over the terrain model is a boulder where it is pale and grey, else a plant
    high = dsm - dtm > 0.6
    pale = ndi.binary_opening(high & (C.mean(2) > 112) & (np.abs(G - R) < 9), iterations=2)
    boulder = ndi.binary_dilation(pale, iterations=5) & high
    lab, n = ndi.label(boulder)
    boulder &= (ndi.sum_labels(pale, lab, np.arange(n + 1)) > 0.45 * ndi.sum_labels(boulder, lab, np.arange(n + 1)))[lab]
    plant = ndi.binary_dilation(high & ~boulder, iterations=2) & (dsm - dtm > 0.25) & ~boulder & ~deck
    teal &= ~plant
    lab, n = ndi.label(teal, np.ones((3, 3)))
    for k in range(1, n + 1):                                # the shadows of the wood on a slope are no water
        m = lab == k
        if m.sum() < 90 or np.percentile(dtm[m], 85) - np.percentile(dtm[m], 15) > 0.05 * math.sqrt(m.sum()) + 0.35:
            print("no water:", round(m.sum() * CELL ** 2), "m2 at", X[m].mean().round(), Y[m].mean().round(), np.percentile(dtm[m], [15, 85]).round(1))
            teal &= ~m
        else:
            print("water:", round(m.sum() * CELL ** 2), "m2 at", X[m].mean().round(), Y[m].mean().round(), np.percentile(dtm[m], [15, 85]).round(1))
    rock = np.where(plant | deck, dtm, dsm)
    wl = levels(teal, np.where(plant | deck, dtm, dsm), X, Y)
    far = ndi.distance_transform_edt(teal) * CELL
    # the water reaches 1.5 m into the banks, so that its edge is the rock's own
    near, idx = ndi.distance_transform_edt(~teal, return_indices=True)
    surf = np.where(near * CELL <= 1.6, wl[idx[0], idx[1]], 0)
    deep = 0.25 + 3.6 * (1 - np.exp(-far / 3.2))
    bed = np.where(teal, wl - deep, rock)
    bed = np.where(teal, ndi.gaussian_filter(bed, 1.0), bed)
    np.savez_compressed(DATA, h=np.where(inside, np.round(bed * 100), 0).astype(np.uint16), w=np.where(inside, np.round(surf * 100), 0).astype(np.uint16),
                        source="swissSURFACE3D / swissALTI3D (swisstopo), read by lavertezzo_dati.py")
    # the picture along the river
    u, v = np.meshgrid((np.arange(round(LENGTH / PX)) + 0.5) * PX / LENGTH, 1 - (np.arange(round(WIDTH / PX)) + 0.5) * PX / WIDTH)
    x, y = back(u, v)
    P = sample(np.asarray(im), o, x, y).astype(np.float32)
    at = [(y - Y0) / CELL - 0.5, (x - X0) / CELL - 0.5]
    under = shapely.contains_xy(shapely.LineString(BRIDGE).buffer(2.6, cap_style="flat"), x, y)
    k = ndi.distance_transform_edt(under, return_distances=False, return_indices=True)
    P = P[k[0], k[1]]                                       # the bridge's own picture goes: the nearest colour beside it
    P = np.where(under[..., None], np.stack([ndi.gaussian_filter(P[..., c], 3) for c in range(3)], -1), P)
    # the bathers' towels go; the deep shadows are lifted, the game casts its own
    M = np.stack([ndi.zoom(ndi.median_filter(P[::4, ::4, c], 7), 4, order=1) for c in range(3)], -1)
    gay = (P.max(2) - P.min(2) > 42) & (P[..., 1] < P.max(2) - 6) & (np.abs(P - M).max(2) > 26)
    gay = ndi.gaussian_filter(ndi.binary_dilation(gay, iterations=3).astype(np.float32), 1.0)[..., None]
    P = P * (1 - gay) + M * gay
    lum = P.mean(2, keepdims=True)
    lift = np.where(lum < 125, 62 + 0.504 * lum, lum)
    dark = np.clip((125 - lum) / 80, 0, 1)
    plain = np.clip(1 - (P[..., 1:2] - P[..., 0:1]) / 14, 0, 1)                  # not the green
    P = P * lift / np.maximum(lum, 1) * plain + P * (1 + 0.5 * dark) * (1 - plain)
    P += (P.mean(2, keepdims=True) * np.array([1.02, 1.0, 0.96]) - P) * dark * plain * 0.75
    # the beds of the gneiss run along the river: streaks finer than the picture's own pixels show
    rng = np.random.default_rng(7)
    streaks = lambda *size: ndi.gaussian_filter(rng.normal(0, 1, u.shape), size)
    beds = lambda *sizes: sum(a * q / q.std() for a, q in ((a, streaks(*z)) for a, z in zip((0.055, 0.045, 0.04), sizes)))
    bed = np.where((u < 0.36) & (v < 0.40), beds((7, 0.7), (26, 2), (0.6, 0.6)), beds((0.7, 7), (2, 26), (0.6, 0.6)))     # across the stream
    P = P * (1 + bed[..., None] * (0.35 + 0.65 * plain))
    # the pools: the pale rock seen through emerald water, dark where it is deep
    t = np.clip(ndi.map_coordinates(teal.astype(float), at, order=1), 0, 1)[..., None]
    d = np.clip(ndi.map_coordinates(np.where(teal, deep, 0), at, order=1) / 3.6, 0, 1)[..., None]
    P0 = P.mean(2, keepdims=True)
    green = np.array([112, 176, 158]) * (1 - d) + np.array([12, 104, 98]) * d
    P = P * (1 - t) + green * np.clip(0.8 + (P0 - 50) / 260, 0.7, 1.3) * t
    out = ~shapely.contains_xy(shapely.union(GORGE.buffer(4.0), STREAM.buffer(2.5)), x, y)
    P[out] = (112, 116, 96)
    Image.fromarray(np.clip(P, 0, 255).astype(np.uint8)).save(PICTURE, quality=92)
    ok = shapely.contains_xy(AREA, X, Y)
    uu, vv = along(X[ok], Y[ok])
    print(json.dumps({"gorge_m2": round(AREA.area), "u": [uu.min(), uu.max()], "v": [vv.min(), vv.max()], "pools_m2": float(teal.sum() * CELL ** 2),
                      "water": [float(wl[teal].min()), float(wl[teal].max())], "plants_share": float(plant[ok].mean()),
                      "bytes": [os.path.getsize(p) for p in (DATA, PICTURE)]}))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])
