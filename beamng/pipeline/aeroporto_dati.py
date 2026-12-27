"""The data of the airport of Agno (aeroporto.py) out of the open surveys, run once by hand; its results are in git:

    python aeroporto_dati.py SURVEY.npz MOSAIC.npy

SURVEY.npz: the heights of site_survey.py ("dtm" 0.5 m, "box" x0 y0 x1 y1, row 0 at y0). MOSAIC.npy: the SWISSIMAGE of the
place at 0.1 m, BGR, its corner (north-west) at MOSAIC_NW. Both come from .github/workflows/foto_aeroporto.yml.

Writes dati/aeroporto.json (the outline of the asphalt) and dati/aeroporto.npz (its height, smoothed, every 2 m, and how
light it is, every 1.5 m, without the planes, the paint and the cars). Sources: swisstopo swissALTI3D and SWISSIMAGE.
"""
import json
import os
import sys

import numpy as np
import shapely
from scipy import ndimage as nd
from shapely.geometry import Polygon

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "dati", "aeroporto")
MOSAIC_NW = (2800.0, 2750.0)
BOX = (2870.0, 800.0, 3460.0, 2190.0)
O, E = np.array([2986.8, 816.5]), np.array([3417.4, 2161.9])        # the axis of the runway, south to north
T = (E - O) / np.hypot(*(E - O))
N = np.array([-T[1], T[0]])
RUNWAY = (-1.0, 1413.6, -15.2, 14.7)                                 # u0, u1, v0, v1 on that axis
ZSTEP, LSTEP = 2.0, 1.5

# where the grey ground may be asphalt of the airport
REGION = [(2972, 800), (3010, 795), (3110, 1120), (3290, 1660), (3445, 2140), (3392, 2165), (3366, 2100), (3318, 1935), (3245, 1700),
          (3190, 1530), (3096, 1512), (3075, 1545), (3058, 1517), (3080, 1490), (3062, 1475), (3035, 1441), (3029.8, 1444),
          (2941.5, 1318.5), (2951.5, 1303), (2947.5, 1290), (2929.8, 1214.8), (2911, 1153.6), (2894, 1140.5), (2884.5, 1112),
          (2925, 1100), (2955, 1094), (2978, 1130), (3035, 1125)]
# drawn by hand on the orthophoto: where cars, shadows or the edge of the region spoil it. The pieces along the houses reach under them.
MORE = [
    [(2968, 819.5), (2996, 810.5), (3003.5, 809), (2999, 801.5), (2996, 803), (2966, 813)],                       # the end of the runway, south
    [(3082, 1066), (3114, 1056), (3117, 1050.5), (3134.5, 1049), (3129.5, 1030), (3113.5, 977), (3102.5, 979.5), (3119, 1041), (3115.5, 1050), (3080, 1061)],
    [(3381.5, 2100), (3378, 2116), (3377, 2128), (3389.5, 2172), (3417.4, 2162), (3405, 2100)],               # turn pad, north
    [(3381, 2114), (3372, 2122), (3360, 2130.5), (3351, 2137.5), (3355, 2142.5), (3361.5, 2137), (3378, 2128)],   # gate on the roundabout
    [(3408, 2101), (3414, 2099.5), (3425, 2091), (3436, 2083), (3448, 2068), (3445.5, 2064.5), (3433, 2081), (3411, 2093.5)],
    [(3268, 1645), (3271, 1652), (3275, 1655), (3284, 1656), (3297, 1652), (3310, 1647), (3319.5, 1643), (3320.5, 1633), (3318, 1618),
     (3311, 1597), (3318, 1597), (3333, 1640), (3340.5, 1641), (3334, 1646.5), (3323, 1650.5), (3305, 1657), (3285, 1664.5), (3277.5, 1675.5)],   # east hangar
    [(2881, 1113.5), (2886.5, 1111), (2928, 1099.5), (2954, 1094.5), (2962, 1120), (2920, 1190), (2908, 1160), (2905, 1154), (2892.5, 1141.5)],
    [(2908, 1155), (2923, 1212), (2944, 1291), (2960, 1300), (2950, 1190)],
    [(2944, 1290), (2949, 1303), (2939, 1318.5), (2975, 1369.5), (3027.5, 1445), (3037, 1441), (3020, 1405), (2965, 1300)],
]
LESS = [[(3050.5, 1511), (3058.2, 1524), (3062, 1522), (3056.5, 1511.5)]]
# the four helicopter stands and their path
PADS = [[(3062.5, 1450.6), (3065.8, 1460.6), (3075.6, 1457.7), (3079.2, 1469), (3069.3, 1471.8), (3072.5, 1481.6), (3082.5, 1478.6), (3087.5, 1495),
         (3090.3, 1493), (3077, 1442), (3073, 1442), (3074.8, 1447.6)]]


def outline(mos):
    """The asphalt on the orthophoto: grey ground in the region, with the pieces drawn by hand."""
    x0, y0, x1, y1 = BOX
    im = np.array(mos[int((MOSAIC_NW[1] - y1) * 10):int((MOSAIC_NW[1] - y0) * 10), int((x0 - MOSAIC_NW[0]) * 10):int((x1 - MOSAIC_NW[0]) * 10)])
    im = im[:len(im) // 2 * 2, :im.shape[1] // 2 * 2].astype(np.float32)
    im = (im[::2, ::2] + im[1::2, ::2] + im[::2, 1::2] + im[1::2, 1::2]) / 4
    b, g, r = im[..., 0], im[..., 1], im[..., 2]
    X, Y = np.meshgrid(x0 + (np.arange(im.shape[1]) + 0.5) * 0.2, y1 - (np.arange(im.shape[0]) + 0.5) * 0.2)
    m = (2 * g - r - b < 14) & (nd.uniform_filter(g, 5) > 70) & shapely.contains_xy(Polygon(REGION), X, Y)
    disc = lambda k: np.hypot(*np.mgrid[-k:k + 1, -k:k + 1]) <= k + 0.3
    m = nd.binary_opening(nd.binary_closing(m, disc(4)), disc(6))
    lab, n = nd.label(m)
    m = np.isin(lab, 1 + np.flatnonzero(nd.sum(m, lab, range(1, n + 1)) > 3000))
    lab, n = nd.label(~m)
    m |= np.isin(lab, 1 + np.flatnonzero(nd.sum(~m, lab, range(1, n + 1)) < 8000))
    rows = []
    for i in range(len(m)):                                         # the mask as rows of boxes: no image library needed
        d = np.flatnonzero(np.diff(np.r_[False, m[i], False]))
        rows += [shapely.box(x0 + a * 0.2, y1 - (i + 1) * 0.2, x0 + c * 0.2, y1 - i * 0.2) for a, c in d.reshape(-1, 2)]
    A = shapely.union_all(rows, grid_size=0.01).buffer(0.8).buffer(-1.6).buffer(0.8).simplify(0.25)
    u0, u1, v0, v1 = RUNWAY
    pista = Polygon([O + u * T + v * N for u, v in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))])
    A = shapely.union_all([A] + [Polygon(p).buffer(0) for p in MORE]).difference(shapely.union_all([Polygon(p) for p in LESS]))
    # the edges of the runway are straight: grass and signs beside it leave no teeth
    strip = Polygon([O + u * T + v * N for u, v in ((u0, v0 - 2.5), (u1, v0 - 2.5), (u1, v1 + 2.5), (u0, v1 + 2.5))]).difference(pista)
    core = A.difference(strip)
    side = shapely.union_all([p for p in shapely.get_parts(A.intersection(strip)) if p.area > 25])
    A = shapely.union_all([core, side, pista, *[Polygon(p) for p in PADS]]).buffer(0.3, join_style="mitre").buffer(-0.3, join_style="mitre")
    A = shapely.set_precision(A.simplify(0.12), 0.01)
    A = max(shapely.get_parts(A), key=lambda p: p.area)
    return Polygon(A.exterior, [h for h in A.interiors if Polygon(h).area > 40]), im, X, Y


def main(survey, mosaic):
    A, im, X, Y = outline(np.load(mosaic, mmap_mode="r"))
    json.dump({"asfalto": [[[round(x, 2), round(y, 2)] for x, y in r.coords[:-1]] for r in (A.exterior, *A.interiors)]},
              open(OUT + ".json", "w"), separators=(",", ":"))
    S = np.load(survey)
    bx, dtm = S["box"].astype(float), S["dtm"].astype(float)
    x0, y0, x1, y1 = BOX
    q = dtm[int((y0 - bx[1]) * 2):int((y1 - bx[1]) * 2), int((x0 - bx[0]) * 2):int((x1 - bx[0]) * 2)]
    gx, gy = np.meshgrid(x0 + (np.arange(q.shape[1]) + 0.5) / 2, y0 + (np.arange(q.shape[0]) + 0.5) / 2)
    w = shapely.contains_xy(A.buffer(-0.7), gx, gy).astype(float)
    far = nd.distance_transform_edt(w == 0, return_indices=True)[1]
    z = nd.gaussian_filter(np.where(w > 0, q, 0) * w, 5.0) / np.maximum(nd.gaussian_filter(w, 5.0), 1e-9)      # sigma 2.5 m
    z = z[tuple(far)]
    zx, zy = np.arange(x0, x1 + 0.1, ZSTEP), np.arange(y0, y1 + 0.1, ZSTEP)
    Z = nd.map_coordinates(z, [((zy[:, None] - y0) * 2 - 0.5 + 0 * zx[None]).ravel(), ((zx[None] - x0) * 2 - 0.5 + 0 * zy[:, None]).ravel()],
                           order=1, mode="nearest").reshape(len(zy), len(zx))
    f = nd.map_coordinates(Z, [((gy - y0) / ZSTEP).ravel(), ((gx - x0) / ZSTEP).ravel()], order=1, mode="nearest").reshape(gx.shape)
    d = (f - q)[shapely.contains_xy(A.buffer(-1.0), gx, gy)]
    print("height against the survey: mean %.3f, 99%% within %.3f m" % (d.mean(), np.percentile(np.abs(d), 99)))
    # how light the asphalt is: the median of what is grey, asphalt-dark and in the outline, over 3.4 m
    L = im.mean(-1)
    grey = (np.ptp(im, axis=-1) < 22) & (L > 92) & (L < 196) & shapely.contains_xy(A, X, Y)
    k = 5
    h, wd = L.shape[0] // k * k, L.shape[1] // k * k
    c = np.where(grey, L, np.nan)[:h, :wd].reshape(h // k, k, wd // k, k).transpose(0, 2, 1, 3).reshape(h // k, wd // k, k * k)
    with np.errstate(all="ignore"):
        import warnings
        warnings.simplefilter("ignore")
        c = np.where(np.isfinite(c).sum(-1) > 8, np.nanmedian(c, -1), np.nan)          # 1 m cells, row 0 north
    ok = np.isfinite(c)
    c = c[tuple(nd.distance_transform_edt(~ok, return_indices=True)[1])]
    c = nd.gaussian_filter(nd.median_filter(c, 3), 0.7)[::-1]
    lx, ly = np.arange(x0, x1, LSTEP), np.arange(y1 - h * 0.2, y1, LSTEP)
    G = nd.map_coordinates(c, [((ly[:, None] - ly[0]) - 0.5 + 0 * lx[None]).ravel(), ((lx[None] - x0) - 0.5 + 0 * ly[:, None]).ravel()],
                           order=1, mode="nearest").reshape(len(ly), len(lx))
    on = shapely.contains_xy(A.buffer(4), *np.meshgrid(lx, ly))
    G = np.where(on, np.clip(np.round(G), 90, 200), 150).astype(np.uint8)
    on = shapely.contains_xy(A.buffer(8), *np.meshgrid(zx, zy))
    Z = np.where(on, np.round((Z - 270) * 1000), 0).clip(0, 65535).astype(np.uint16)
    np.savez_compressed(OUT + ".npz", z=Z, luce=G, zx=[x0, y0, ZSTEP], lx=[x0, float(ly[0]), LSTEP])
    print("asphalt %.0f m2, %d points; light %s" % (A.area, len(shapely.get_coordinates(A)), np.percentile(G[G != 150], [1, 50, 99])),
          os.path.getsize(OUT + ".npz"), os.path.getsize(OUT + ".json"))


if __name__ == "__main__":
    main(*sys.argv[1:3])
