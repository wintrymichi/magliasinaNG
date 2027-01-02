"""Broken rock for the mountains (textures/crag.png, laid by shaders/mountain.gdshaderinc). Ours, drawn here, no photograph.

  python3 godot/game/tools/make_crag.py            (numpy, Pillow; 20 s)

One picture that closes at its edges: slope of the rock x, y (0.5: none), light that is left in the clefts (0.5: as the open face), and the
number of the block (its own tone). Blocks of four sizes lie in beds that dip a little; each face is tilted its own way.
"""
import os

import numpy as np
from PIL import Image

N = 1024
SIZE_M = 12.0
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "textures", "crag.png")


def noise(m, octaves, gain, seed):
    """Soft noise, m cells over the picture, closes at the edges."""
    out, amp, top = np.zeros((N, N)), 1.0, 0.0
    for o in range(octaves):
        k = m << o
        if k * 2 > N:
            break
        g = np.random.default_rng(seed * 101 + o).uniform(-1, 1, (k, k))
        p = (np.arange(N) + 0.5) / N * k
        i = p.astype(int)
        f = p - i
        f = f * f * (3 - 2 * f)
        j = (i + 1) % k
        row = g[:, i] * (1 - f) + g[:, j] * f
        out += amp * (row[i] * (1 - f)[:, None] + row[j] * f[:, None])
        top, amp = top + amp, amp * gain
    return out / top


def blocks(u, v, mx, my, seed):
    """Cells, mx by my over the picture: how high the tilted face of each is, how near the next one, a number of its own."""
    r = np.random.default_rng(seed)
    px, py = r.uniform(0.08, 0.92, (2, my, mx))
    tilt = r.normal(0, 1, (3, my, mx))
    own = r.uniform(0, 1, (my, mx))
    a, b = (u % 1) * mx, (v % 1) * my
    i, j = np.floor(a).astype(int), np.floor(b).astype(int)
    f1, f2 = np.full((N, N), 9.0), np.full((N, N), 9.0)
    h, num = np.zeros((N, N)), np.zeros((N, N))
    for dj in (-1, 0, 1):
        for di in (-1, 0, 1):
            ci, cj = (i + di) % mx, (j + dj) % my
            x, y = a - (i + di + px[cj, ci]), b - (j + dj + py[cj, ci])
            d = np.maximum(np.abs(x) * 0.8 + np.abs(y) * 0.45, np.abs(y) * 0.9 + np.abs(x) * 0.25)      # corners, not soap bubbles
            new = d < f1
            f2 = np.where(new, f1, np.minimum(f2, d))
            f1 = np.where(new, d, f1)
            h = np.where(new, tilt[0, cj, ci] * 0.55 + tilt[1, cj, ci] * x + tilt[2, cj, ci] * y, h)
            num = np.where(new, own[cj, ci], num)
    return h, f2 - f1, num


def blur(a, px):
    k = np.fft.fftfreq(N)
    g = np.exp(-2 * (np.pi * px) ** 2 * (k[:, None] ** 2 + k[None, :] ** 2))
    return np.fft.ifft2(np.fft.fft2(a) * g).real


def main():
    g = np.arange(N) / N
    u, v = np.meshgrid(g, g)
    bend = [0.020 * noise(5, 5, 0.55, s) for s in (1, 2)]
    fine = [0.006 * noise(24, 4, 0.55, s) for s in (3, 4)]
    a, b = u + bend[0] + fine[0], v + bend[1] + fine[1]
    b = b + a * 1.0                                            # the beds dip; a whole number, so that the edges meet
    h = np.zeros((N, N))
    number = np.zeros((N, N))
    for mx, my, high, cleft, wide, seed in ((4, 7, 0.34, 0.20, 0.10, 11), (9, 17, 0.15, 0.10, 0.11, 12), (21, 41, 0.062, 0.035, 0.13, 13), (52, 96, 0.022, 0.010, 0.16, 14)):
        f, edge, num = blocks(a, b, mx, my, seed)
        part = np.clip(noise(6, 3, 0.5, seed + 30) * 2.2 + 0.75, 0.15, 1)      # here whole faces, there rubble
        h += part * (high * f - cleft * (1 - np.clip(edge / wide, 0, 1)) ** 1.5)
        number += {11: 0.35, 12: 0.35, 13: 0.2, 14: 0.1}[seed] * num
    h += 0.10 * noise(4, 7, 0.55, 51) + 0.012 * noise(64, 4, 0.7, 52)

    px = SIZE_M / N
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * px)
    gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / (2 * px)
    soft = lambda s: s / np.sqrt(1 + (s / 1.1) ** 2)            # no slope over 1.1: it would turn away from every light
    # what lies lower than its surroundings has less of the sky
    deep = sum(w * np.clip((h - blur(h, r)) / (r * px), -1.2, 0.7) for r, w in ((3, 0.5), (9, 0.8), (26, 0.9)))
    deep = np.clip(0.5 + 0.30 * deep, 0.03, 0.80)
    number = np.clip((number - number.mean()) / number.std() * 0.2 + 0.5, 0, 1)
    out = np.stack([0.5 - soft(gx) / 2.4, 0.5 + soft(gy) / 2.4, deep, number], -1)
    Image.fromarray((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA").save(OUT, optimize=True)
    print(OUT, "mean", out.reshape(-1, 4).mean(0).round(3), "spread", out.reshape(-1, 4).std(0).round(3))


main()
