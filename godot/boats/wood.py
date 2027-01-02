"""Paints the three pictures of wood: python3 wood.py   (numpy only, our own; they close on all four sides).
Across (u) 1.2 m, along (v) 4.8 m; planks run along v."""
import os

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates

from materials import MODELS

W, H = 1024, 2048


def noise(rng, sx, sy):
    n = gaussian_filter(rng.standard_normal((H, W)), (sy, sx), mode="wrap")
    return n / n.std()


def grain(rng, rings):
    """Year rings cut lengthwise: lines along the plank that wander, with pores."""
    y, x = np.mgrid[0:H, 0:W].astype(float)
    bend = noise(rng, 60, 260) * 16 + noise(rng, 18, 120) * 4
    base = gaussian_filter(rng.standard_normal((1, W)), (0, 1.1), mode="wrap")
    wide = gaussian_filter(rng.standard_normal((1, W)), (0, rings), mode="wrap")
    line = np.repeat(base / base.std() * .45 + wide / wide.std(), H, 0)
    g = map_coordinates(line, [y, x + bend], order=1, mode="grid-wrap")
    return g, noise(rng, .6, 14)


def planks(seed, count, tones, seam, seam_w, spread, rings=5, butt=True):
    rng = np.random.default_rng(seed)
    g, pore = grain(rng, rings)
    out = np.zeros((H, W, 3))
    w = W / count
    x = np.arange(W)
    y = np.arange(H)
    for i in range(count):
        sel = (x / w).astype(int) == i
        roll = rng.integers(0, H)
        gi, po = np.roll(g, roll, 0)[:, sel], np.roll(pore, roll, 0)[:, sel]
        tone = rng.normal(0, spread)
        cut = rng.integers(0, H)
        t = np.where(((y - cut) % H < H * .5)[:, None], tone, tone + rng.normal(0, spread) * butt)
        k = np.clip(.5 + .17 * gi + t, 0, 1)[..., None]
        c = np.array(tones[0]) * (1 - k) + np.array(tones[1]) * k
        c *= 1 - .22 * np.clip(po - .9, 0, 1.5)[..., None]
        out[:, sel] = c
        if butt:
            for at in (cut, (cut + H // 2) % H):
                d = np.abs((y - at + H / 2) % H - H / 2)
                out[:, sel] = np.where((d < 1.5)[:, None, None], np.array(seam), out[:, sel])
    d = np.abs((x + w / 2) % w - w / 2)                       # distance from a seam
    a = np.clip(seam_w / 2 + .5 - d, 0, 1)[None, :, None]
    shade = (1 - .25 * np.exp(-np.maximum(d - seam_w / 2, 0) / 2.0))[None, :, None]
    return out * shade * (1 - a) + np.array(seam) * a


def save(name, linear):
    c = np.clip(linear, 0, 1)
    s = np.where(c <= .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055)
    Image.fromarray((s * 255 + .5).astype(np.uint8)).save(os.path.join(MODELS, name + ".png"), optimize=True)


if __name__ == "__main__":
    os.makedirs(MODELS, exist_ok=True)
    save("wood_deck", planks(3, 12, ((.10, .024, .008), (.33, .095, .030)), (.62, .55, .42), 4.0, .10))
    save("wood_hull", planks(5, 6, ((.11, .026, .009), (.30, .082, .026)), (.030, .009, .004), 1.6, .07, 8))
    save("wood_teak", planks(8, 20, ((.26, .15, .075), (.48, .31, .17)), (.012, .011, .010), 4.0, .09))
