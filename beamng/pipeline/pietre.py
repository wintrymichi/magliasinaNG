"""Stones and boards drawn by code, for the hand-made villages of the Alpine valleys (mogno_kit.py, rustici_kit.py): seamless noise,
a picture and its normal map, courses of blocks, whitewashed rubble, old boards, a roof of split slabs of gneiss (piode).

No materials here: each kit names its own, so that two villages in one process do not change each other's colours.
"""
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from scipy.spatial import cKDTree


def cloud(rng, n, s, a, m=None):
    """Smooth noise, seamless: spread a, spots of s px (down, across)."""
    g = ndi.gaussian_filter(rng.normal(0, 1, (m or n, n)), s, mode="wrap")
    return g / g.std() * a


def picture(v, warm=0.0):
    """Grey values and their warmth (red up, blue down) as a picture."""
    return Image.fromarray(np.clip(np.stack([v + warm, v, v - warm], -1), 0, 255).astype(np.uint8))


def normal(H, k=1.0):
    """The normal map of the heights H (px); y as the level's other maps have it."""
    dx, dy = (np.roll(H, 1, 1) - np.roll(H, -1, 1)) / 2 * k, (np.roll(H, 1, 0) - np.roll(H, -1, 0)) / 2 * k
    N = np.stack([dx, -dy, np.ones_like(dx)], -1)
    N /= np.linalg.norm(N, axis=-1, keepdims=True)
    return Image.fromarray(np.clip(N * 127.5 + 127.5, 0, 255).astype(np.uint8))


def bricks(rng, w, h, rows, long, joint, wild=0.35):
    """Courses of blocks on w x h px. rows: their heights in px; long: the mean length of each course's blocks.
    -> (number of the block, distance to its edge in px)."""
    ids, edge, k, y = np.zeros((h, w), int), np.zeros((h, w)), 0, 0
    for r, lm in zip(rows, long):
        cuts = [0]
        while w - cuts[-1] > lm * 1.6:
            cuts.append(cuts[-1] + int(lm * rng.uniform(1 - wild, 1 + wild)))
        cuts.append(w)
        s = int(rng.integers(0, w))
        for a, b in zip(cuts[:-1], cuts[1:]):
            k += 1
            X = (np.arange(a, b) + s) % w
            d = np.minimum(np.minimum(np.arange(b - a), np.arange(b - a)[::-1])[None], np.minimum(np.arange(r), np.arange(r)[::-1])[:, None])
            ids[np.ix_(range(y, y + r), X)], edge[np.ix_(range(y, y + r), X)] = k, d
        y += r
    return ids, np.clip(edge / joint, 0, 1)


def calce(rng, n=1024):
    """3 m of rubble under old whitewash: bumps, bare stones here and there."""
    big = cloud(rng, n, 16, 1.0)
    bare = 0.55 * np.clip((cloud(rng, n, (14, 26), 1.0) + 0.7 * cloud(rng, n, 7, 1.0) - 2.1) * 1.6, 0, 1)
    v = (206 + 5 * big + 7 * cloud(rng, n, 70, 1.0) + cloud(rng, n, 1.5, 3)) * (1 - bare) + bare * (138 + 14 * cloud(rng, n, (4, 12), 1.0))
    return picture(v, 7.0), normal(big * 3.2 - bare * 3 + cloud(rng, n, 4, 0.8), 0.8)


def assi(rng, n=512, k=11):
    """2 m of old upright boards."""
    c = np.arange(n) * k // n
    v = 118 + rng.normal(0, 11, k)[c][None] + cloud(rng, n, (40, 1.2), 8)
    v = v * np.where(np.arange(n) * k % n < k * 3, 0.45, 1.0)[None]
    return Image.fromarray(np.clip(np.stack([v * 1.1, v * 0.88, v * 0.7], -1), 0, 255).astype(np.uint8))


def piode(rng, n=1024):
    """3 m of a roof of split slabs of gneiss: no two alike, ragged lower edges, each course throwing its shadow on the next."""
    e = np.round(np.linspace(0, n, 13)).astype(int)
    ids, _ = bricks(rng, n, n, list(np.diff(e)), [115] * 12, 2.0, 0.5)
    y, x = np.mgrid[0:n, 0:n]
    j = (y + ndi.gaussian_filter1d(rng.normal(0, 1, (12, n)), 6, axis=1, mode="wrap")[np.searchsorted(e, y, side="right") - 1, x] * 14).round().astype(int) % n
    ids = ids[j, x]
    row = np.searchsorted(e, j, side="right") - 1
    t = (j - e[row]) / np.diff(e)[row]                            # 0 under the course above, 1 at the slab's own lower edge
    side = np.minimum.reduce([(ids == np.roll(ids, s, 1)) for s in (1, 2, -1)])
    split = cloud(rng, n, (3, 11), 1.0)
    v = 134 + 13 * rng.normal(0, 1, ids.max() + 1)[ids] + 7 * split + 6 * cloud(rng, n, 50, 1.0)
    v = v * (0.5 + 0.5 * np.clip(t / 0.16, 0, 1)) * np.where(side, 1.0, 0.6) + 16 * np.clip((t - 0.9) * 10, 0, 1)
    return picture(v, 1.5), normal(t * 9 + split * 0.6, 0.8)


def secco(rng, n=1024, stones=250, flat=4.0):
    """A dry wall of split stones as they came: long flat ones of every size, none in a course.
    -> (grey values, joints 0..1 open..stone, number of the stone), seamless."""
    p = rng.random((stones, 2)) * n
    P = np.concatenate([p + (i * n, j * n) for i in (-1, 0, 1) for j in (-1, 0, 1)])
    y, x = np.mgrid[0:n, 0:n].astype(np.float32)
    y = y + cloud(rng, n, (9, 60), 5.0) + cloud(rng, n, 5, 1.6)
    x = x + cloud(rng, n, 14, 6.0)
    d, k = cKDTree(P * (flat, 1.0)).query(np.stack([y * flat, x], -1).reshape(-1, 2), k=2)
    ids = (k[:, 0] % stones).reshape(n, n)
    edge = ndi.gaussian_filter(np.clip((d[:, 1] - d[:, 0]) / 26, 0, 1).reshape(n, n), 1.0, mode="wrap")
    split = cloud(rng, n, (1.4, 10), 1.0) + 0.7 * cloud(rng, n, (5, 30), 1.0)
    return 166 + rng.normal(0, 17, stones)[ids] + 9 * split, edge, ids
