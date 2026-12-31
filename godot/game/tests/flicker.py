"""Counts flicker in the raw frames of tests/bench.gd --jitter: python flicker.py <width> <height> <out.png> <file.raw> ...

A pixel flickers when it goes up (or down) by more than 8 of 255 levels and straight back in the next frame. The picture shows the
lower half of every spot: grey the last frame, red where it flickers.
"""
import sys

import numpy as np
from PIL import Image

w, h, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
rows = []
for f in sys.argv[4:]:
    a = np.fromfile(f, np.uint8).reshape(-1, h, w)[:, h * 45 // 100:].astype(np.int16)
    up, back = a[1:-1] - a[:-2], a[1:-1] - a[2:]
    j = np.where(up * back > 0, np.minimum(abs(up), abs(back)), 0).max(0)
    print(f.replace("\\", "/").split("/")[-1], "over 8: %.3f %%, over 20: %.3f %%, worst %d" % (100 * (j > 8).mean(), 100 * (j > 20).mean(), j.max()))
    g = a[-1].astype(np.uint8)
    rgb = np.stack([g, g, g], -1)
    m = j > 8
    m = m | np.roll(m, 1, 0) | np.roll(m, 1, 1)
    rgb[m] = [255, 0, 0]
    rows.append(rgb)
Image.fromarray(np.concatenate(rows)).save(out)
