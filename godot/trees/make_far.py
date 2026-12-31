"""The flat pictures of the far trees: from the raw ones of godot/game/tools/build_trees.gd to two atlases.

  python godot/trees/make_far.py <raw pictures> <game folder>

far_albedo.webp and far_normal.webp hold 5 x 6 layers, each with 8 sides and 3 heights. Alpha of the first: the tree's
outline; of the second: the shade inside the crown.
"""
import glob
import os
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PIL import Image

RAW, GAME = sys.argv[1:3]
W, H, K = 192 * 8, 256 * 3, 3
COLS, ROWS = 5, 6
Image.MAX_IMAGE_PIXELS = None


def lin(c):
    return np.where(c < 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c < 0.0031308, c * 12.92, 1.055 * np.maximum(c, 1e-6) ** (1 / 2.4) - 0.055)


def small(a):
    return a.reshape(H, K, W, K, -1).mean((1, 3))


def fill(c, a):
    """Outside the tree the colour of what is next to it."""
    c, w = c * a, a.copy()
    out, done = np.where(a > 0.02, c / np.maximum(a, 1e-4), 0), a > 0.02
    ch, cw = H, W
    while cw > 24:
        ch, cw = ch // 2, cw // 2
        c = c.reshape(ch, 2, cw, 2, -1).sum((1, 3))
        w = w.reshape(ch, 2, cw, 2, -1).sum((1, 3))
        f = W // cw
        q = np.repeat(np.repeat(c / np.maximum(w, 1e-6), f, 0), f, 1)
        ok = np.repeat(np.repeat(w > 1e-3, f, 0), f, 1) & ~done
        out = np.where(ok, q, out)
        done |= ok
    m = c.sum((0, 1)) / max(w.sum(), 1e-6)
    return np.where(done, out, m)


def layer(files):
    im = [np.asarray(Image.open(f).convert("RGBA"), np.float32) / 255 for f in files]
    solid = (im[0][..., 3:4] > 0.5).astype(np.float32)
    a = small(solid)
    col = fill(small(lin(im[0][..., :3]) * solid) / np.maximum(a, 1e-4), a)
    n = small((lin(im[1][..., :3]) * 2 - 1) * solid)
    n = fill(n / np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-4) * 0.5 + 0.5, a)
    s = fill(small(lin(im[2][..., :1]) * solid) / np.maximum(a, 1e-4), a)
    return np.dstack([srgb(col), a]), np.dstack([n, s])


names = sorted({f[:-6] for f in glob.glob(os.path.join(RAW, "*_1.png"))})
out = [Image.new("RGBA", (W * COLS, H * ROWS)) for _ in range(2)]
with ThreadPoolExecutor(6) as ex:
    for i, two in enumerate(ex.map(lambda n: layer([f"{n}_{k}.png" for k in (1, 2, 3)]), names)):
        for o, a in zip(out, two):
            o.paste(Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA"), (i % COLS * W, i // COLS * H))
for o, n in zip(out, ("far_albedo", "far_normal")):
    o.save(os.path.join(GAME, "trees", "textures", n + ".webp"), quality=86, method=4, exact=True)
print(len(names), "trees")
