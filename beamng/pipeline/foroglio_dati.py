"""The waterfall of Foroglio, its cliffs and the boulders below it out of swisstopo's survey (surface and terrain model of 0.5 m)
and its orthophoto, once, into two small files (2026-12-27; read by foroglio_cascata.py):

    dati/foroglio_cascata.npz   heights of the bare rock (cm over 600 m), where plants stand, the two boulders of the village
    dati/foroglio_cascata.jpg   the orthophoto of the square PIC, 0.10 m a pixel, its shadows lifted

    python foroglio_dati.py SURVEY.npz ORTHO_DIR     # both from the workflow foto_foroglio.yml
"""
import json
import os
import sys

import numpy as np
import shapely
from scipy import ndimage as ndi

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "dati")
DATA, PICTURE = os.path.join(HERE, "foroglio_cascata.npz"), os.path.join(HERE, "foroglio_cascata.jpg")
X0, Y0, N, CELL = -25765.0, 41640.0, 512, 0.5             # the square of the survey that is read
BASE = 600.0
PIC, WIDE, PX = (-25759.0, 41683.0), 208.0, 2048           # corner and side of the picture, its pixels
# the rock, level coordinates: the mouth of the hanging valley, the cliffs at both sides, the boulders down to the Bavona
AREA = shapely.Polygon([
    (-25745, 41790), (-25722, 41802), (-25700, 41806), (-25690, 41812), (-25684, 41826), (-25668, 41841), (-25646, 41854), (-25622, 41868),
    (-25600, 41881), (-25583, 41889), (-25568, 41888), (-25563, 41876), (-25572, 41862), (-25590, 41855), (-25598, 41842), (-25602, 41822),
    (-25612, 41806), (-25625, 41790), (-25642, 41784), (-25655, 41774), (-25655, 41757), (-25650, 41744), (-25632, 41736), (-25612, 41737),
    (-25596, 41730), (-25590, 41712), (-25592, 41696), (-25600, 41684), (-25612, 41686), (-25632, 41698), (-25655, 41712), (-25672, 41726),
    (-25688, 41742), (-25700, 41745), (-25715, 41741), (-25735, 41732), (-25742, 41740), (-25728, 41754), (-25722, 41764), (-25740, 41768),
    (-25747, 41776)])
# the fall: its axis on plan, (m along it, height of the water, width)
P, Q = np.array([-25722.0, 41743.0]), np.array([-25664.0, 41795.0])
FALL = np.array([(14, 833, 2.0), (18, 824.5, 2.0), (21, 819.8, 2.2), (24, 814, 2.6), (27, 805.5, 3.0), (30, 800, 3.4), (33, 795, 3.8), (36, 791, 4.2),
                 (39, 786.5, 4.6), (42, 779, 5.6), (44, 772, 6.6), (46, 763, 7.6), (48, 755, 8.6), (50, 745, 9.6), (52, 737, 10.4), (54, 730.5, 11.2),
                 (56, 727.5, 11.8), (58, 726.6, 12.0)])
# the white water through the boulders, from the pool at the foot to the Bavona
STREAM = ((-25676, 41784), (-25673, 41800), (-25666.7, 41812), (-25653, 41812), (-25645, 41821), (-25641, 41831.5), (-25637, 41842), (-25628, 41854),
          (-25612.5, 41859.5), (-25597, 41868), (-25586, 41872), (-25572, 41880), (-25563, 41872))
BOULDERS = ((-24.5, -34.4, 6.0), (50.6, 7.2, 5.0))         # of the village, in its frame, and how far round them


def axis(x, y):
    """(m along the fall, m to the left of it) of level points."""
    t = (Q - P) / np.hypot(*(Q - P))
    dx, dy = np.asarray(x) - P[0], np.asarray(y) - P[1]
    return dx * t[0] + dy * t[1], -dx * t[1] + dy * t[0]


def line(points, step=1.0):
    """The way through the points, one every `step` m, its corners rounded."""
    ln = shapely.LineString(points)
    s = np.arange(0, ln.length, step)
    c = np.array([ln.interpolate(x).coords[0] for x in s])
    return ndi.gaussian_filter1d(c, 2.0 / step, axis=0, mode="nearest")


def falling(z):
    """The nearest heights that never rise along the way (pool adjacent violators)."""
    run = []
    for a in z:
        run.append([a, 1])
        while len(run) > 1 and run[-1][0] > run[-2][0]:
            (a1, n1), (a2, n2) = run[-2:]
            run[-2:] = [[(a1 * n1 + a2 * n2) / (n1 + n2), n1 + n2]]
    return np.concatenate([[a] * n for a, n in run])


def take(im, o, x, y):
    s = im.shape[1] / (o["x1"] - o["x0"])
    j, i = ((x - o["x0"]) * s).astype(int), ((o["y1"] - y) * s).astype(int)
    return im[np.clip(i, 0, im.shape[0] - 1), np.clip(j, 0, im.shape[1] - 1)]


def main(survey, ortho):
    from PIL import Image, ImageFilter
    Image.MAX_IMAGE_PIXELS = None
    f = np.load(survey)
    b, dsm0, dtm0 = f["box"], f["dsm"], f["dtm"]
    i0, j0 = int(round((Y0 - b[1]) / CELL)), int(round((X0 - b[0]) / CELL))
    dsm, dtm = (q[i0:i0 + N + 1, j0:j0 + N + 1].astype(float) for q in (dsm0, dtm0))
    X, Y = np.meshgrid(X0 + (np.arange(N + 1) + 0.5) * CELL, Y0 + (np.arange(N + 1) + 0.5) * CELL)
    o = json.load(open(os.path.join(ortho, "ortho.json")))
    im = Image.open(os.path.join(ortho, "ortho.jpg")).convert("RGB")
    C = take(np.asarray(im.filter(ImageFilter.BoxBlur(2))), o, X, Y).astype(float)
    R, G, B = np.moveaxis(C, 2, 0)
    inside = shapely.contains_xy(AREA.buffer(1.5), X, Y)
    # what stands over the terrain model is a boulder where it is pale and grey, else a plant
    high = dsm - dtm > 0.5
    pale = ndi.binary_opening(high & (C.mean(2) > 105) & (np.abs(G - R) < 9), iterations=2)
    boulder = ndi.binary_dilation(pale, iterations=4) & high
    green = ndi.binary_opening((G > R + 6) & (G > B + 6), iterations=2)
    plant = ndi.binary_dilation((high & ~boulder) | green, iterations=1) & ~boulder
    rock = np.where(boulder & (dsm - dtm < 9), dsm, dtm)
    # the falling water stands in the survey as spikes: the rock behind it is what lies open round them
    s, a = axis(X, Y)
    near = (s > 8) & (s < 64) & (np.abs(a) < 11)
    smooth = ndi.gaussian_filter(ndi.grey_opening(rock, size=(11, 11)), 1.0)
    t = np.clip((11 - np.abs(a)) / 4, 0, 1) * near
    rock = rock * (1 - t) + np.minimum(rock, smooth) * t
    zf, w = np.interp(s, FALL[:, 0], FALL[:, 1]), np.interp(s, FALL[:, 0], FALL[:, 2])
    on = (s > 13) & (s < 58.5) & (np.abs(a) < w / 2 + 1.5)
    rock = np.where(on, np.minimum(rock, zf - 0.6 + 2.0 * np.clip(np.abs(a) - w / 2, 0, 9)), rock)
    # the stream finds its way between the boulders: its surface is the low rock across it, and never rises
    c = line(STREAM)
    e = np.gradient(c, axis=0)
    e /= np.linalg.norm(e, axis=1)[:, None]
    at = lambda q: ndi.map_coordinates(rock, [(q[..., 1] - Y0) / CELL - 0.5, (q[..., 0] - X0) / CELL - 0.5], order=1, mode="nearest")
    acr = np.array([-2.5, -1.8, -1.2, 0.0, 1.2, 1.8, 2.5])
    z = np.percentile(at(c[:, None] + acr[None, :, None] * np.stack([-e[:, 1], e[:, 0]], -1)[:, None]), 35, axis=1)
    z[:6] = 726.0
    z = ndi.gaussian_filter1d(falling(z), 1.5, mode="nearest")
    d = np.full(X.shape, 1e9)
    k = np.zeros(X.shape, int)
    for i, p in enumerate(c):
        q = np.hypot(X - p[0], Y - p[1])
        k, d = np.where(q < d, i, k), np.minimum(d, q)
    half = np.interp(np.arange(len(c)), [0, 6, 14, len(c)], [5.5, 5.0, 2.2, 2.8])
    bed = z[k] - 0.55 + 1.4 * np.clip(d - half[k], 0, 9) ** 1.2
    rock = np.where(d < half[k] + 3, np.minimum(rock, bed), rock)
    plant &= ~on & (d > half[k])
    # the bare rock near the water gets broken up a little: the terrain model is smooth where the wood was taken off it
    H = np.where(inside, np.round((rock - BASE) * 100), 0).clip(0, 65535).astype(np.uint16)
    out = {"h": H, "plant": np.packbits(plant & inside), "way": np.c_[c, z].astype(np.float32)}
    for n, (u, v, r) in enumerate(BOULDERS):
        cx, cy = u - 25540.0, v + 42060.0
        i, j = int((cy - r - b[1]) / CELL), int((cx - r - b[0]) / CELL)
        m = int(2 * r / CELL) + 1
        q = dtm0[i:i + m, j:j + m].astype(float)
        yy, xx = np.mgrid[0:m, 0:m]
        rim = np.concatenate([q[0], q[-1], q[:, 0], q[:, -1]])
        A = lambda x, y: np.stack([x, y, np.ones(np.shape(x))], -1)
        e_ = np.r_[np.arange(m), np.arange(m), np.zeros(m), np.full(m, m - 1)], np.r_[np.zeros(m), np.full(m, m - 1), np.arange(m), np.arange(m)]
        plane = A(xx, yy) @ np.linalg.lstsq(A(*e_), rim, rcond=None)[0]
        up = ndi.binary_opening(q - plane > 0.35, iterations=1)
        lab, nn = ndi.label(up)
        up = lab == 1 + int(np.argmax(ndi.sum_labels(up, lab, np.arange(1, nn + 1))))
        up = ndi.binary_dilation(up, iterations=1)
        out[f"masso{n}"] = np.where(up, np.round(q * 100), 0).astype(np.int32)
        out[f"masso{n}_at"] = np.array([b[0] + (j + 0.5) * CELL + 25540.0, b[1] + (i + 0.5) * CELL - 42060.0])
        print("boulder", n, "cells", int(up.sum()), "height", round(float((q - plane).max()), 1))
    np.savez_compressed(DATA, **out, source="swissSURFACE3D / swissALTI3D (swisstopo), read by foroglio_dati.py")
    # ---- the picture
    q = (np.arange(PX) + 0.5) * WIDE / PX
    x, y = np.meshgrid(PIC[0] + q, PIC[1] + WIDE - q)
    p = take(np.asarray(im), o, x, y).astype(np.float32)
    lum = p.mean(2, keepdims=True)
    lift = np.where(lum < 125, 58 + 0.536 * lum, lum)
    dark = np.clip((125 - lum) / 80, 0, 1)
    plain = np.clip(1 - (p[..., 1:2] - p[..., 0:1]) / 14, 0, 1)
    p = p * lift / np.maximum(lum, 1) * plain + p * (1 + 0.6 * dark) * (1 - plain)
    p += (p.mean(2, keepdims=True) * np.array([1.02, 1.0, 0.95]) - p) * dark * plain * 0.75
    rng = np.random.default_rng(12)
    grain = sum(a * g / g.std() for a, g in ((a, ndi.gaussian_filter(rng.normal(0, 1, (PX, PX)), k)) for a, k in ((0.06, 0.7), (0.05, 2.2), (0.04, (1, 9)))))
    p *= 1 + grain[..., None]
    Image.fromarray(np.clip(p, 0, 255).astype(np.uint8)).save(PICTURE, quality=90)
    print(json.dumps({"area_m2": round(AREA.area), "stream": [round(float(z[0]), 1), round(float(z[-1]), 1), len(c)], "plants_share": round(float(plant[inside].mean()), 2),
                      "boulders": int((boulder & inside).sum()), "bytes": [os.path.getsize(p) for p in (DATA, PICTURE)]}))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])
