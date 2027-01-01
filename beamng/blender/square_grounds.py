"""The three pavings of the squares, drawn by code (2026-12-31): porphyry setts in arcs, river cobbles, granite slabs. Colour, normals and
roughness as pictures that repeat, into beamng/dati/piazze (pipeline/piazze.py lays them). No photo in them.
    python beamng/blender/square_grounds.py
"""
import math, os
import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt, gaussian_filter
from scipy.spatial import cKDTree

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dati", "piazze")
N = 1024
SIZE = {"porfido": 2.0, "acciottolato": 2.0, "lastre": 4.0}        # m a picture shows


def soft(rng, k, n=N):
    a = np.pad(rng.random((k, k)).astype(np.float32), 3, mode="wrap")
    im = np.asarray(Image.fromarray(a).resize((n * (k + 6) // k,) * 2, Image.BICUBIC))
    o = 3 * n // k
    return im[o:o + n, o:o + n]


def save(name, rgb, h, rough, deep):
    """h: height in m."""
    s = N / SIZE[name]
    gx, gy = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * s / 2 * deep, (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * s / 2 * deep
    l = 1 / np.sqrt(gx * gx + gy * gy + 1)
    png = lambda a: Image.fromarray(np.clip(a + .5, 0, 255).astype(np.uint8))
    png(rgb).save(f"{OUT}/{name}_b.png", optimize=True)
    png((np.stack([-gx * l, gy * l, l], -1) * .5 + .5) * 255).save(f"{OUT}/{name}_nm.png", optimize=True)
    png(rough * 255).resize((512, 512), Image.BOX).save(f"{OUT}/{name}_r.png", optimize=True)
    print(name, rgb.reshape(-1, 3).mean(0).round(), round(float(rough.mean()), 2))


def tiled_edt(mask):
    return distance_transform_edt(np.tile(mask, (3, 3)))[N:2 * N, N:2 * N]


def stones(who, joint, m):
    """Distance to the joint in metres."""
    return tiled_edt(~joint) * m / N


def porfido(rng):
    m = SIZE["porfido"]
    y, x = np.mgrid[0:N, 0:N] / N * m
    W, R, c = 1.0, .72, m / 20                                    # two arcs a picture, setts of 10 cm
    col = np.floor(x / W).astype(int)
    u = x - (col + .5) * W + .012 * np.sin(y * math.pi * 6)
    v = y - (R - np.sqrt(np.maximum(R * R - u * u, 1e-4)))
    row = np.floor(v / c).astype(int)
    th = R * np.arcsin(np.clip(u / R, -1, 1))
    off = np.random.default_rng(4).random(4000)
    s = th / c + off[(row % 20) * 2 + col % 2] * .5 + .25 * (row % 2)
    k = np.floor(s).astype(int)
    who = (row % 20) * 1000 + (k + 40) * 10 + col % 2
    w = who
    e = (w != np.roll(w, 1, 0)) | (w != np.roll(w, 1, 1))
    d = stones(w, e, m)
    ids, at = np.unique(w, return_inverse=True)
    tones = np.array([(134, 104, 94), (118, 98, 94), (146, 122, 108), (112, 104, 102), (126, 92, 82), (150, 134, 122)], float)
    t = tones[rng.choice(6, len(ids), p=(.26, .22, .16, .16, .12, .08))] + rng.normal(0, 6, (len(ids), 1))
    hs = rng.normal(0, .0012, len(ids))
    at = at.reshape(w.shape)
    g = gaussian_filter(rng.normal(0, 1, (N, N)), 1.0, mode="wrap") * 3.2
    top = np.clip(d / .016, 0, 1)
    dome = np.sin(top * math.pi / 2)
    h = dome * .009 + hs[at] + g * .0004
    sand = np.array([112, 106, 94.])
    f = np.clip((d - .0035) / .004, 0, 1)[..., None]
    rgb = (t[at] * (.82 + .2 * dome)[..., None] + g[..., None] * 4) * f + sand * (.72 + .05 * g[..., None]) * (1 - f)
    rgb *= (.9 + .2 * soft(rng, 4))[..., None]
    save("porfido", rgb, h, np.clip(.62 + .28 * (1 - f[..., 0]) + .02 * g, 0, 1), 1.0)


def acciottolato(rng):
    m = SIZE["acciottolato"]
    k = 27
    P = (np.stack(np.meshgrid(np.arange(k), np.arange(k)), -1).reshape(-1, 2) + .5 + rng.uniform(-.34, .34, (k * k, 2)) + [0, 0]) / k * m
    A = rng.uniform(0, math.pi, len(P))
    Q = np.concatenate([P + (a * m, b * m) for a in (-1, 0, 1) for b in (-1, 0, 1)])
    y, x = np.mgrid[0:N, 0:N] / N * m
    X = np.stack([x, y], -1).reshape(-1, 2)
    _, near = cKDTree(Q).query(X, 6)
    a = A[near % len(P)]
    d = X[:, None] - Q[near]
    p, q = d[..., 0] * np.cos(a) + d[..., 1] * np.sin(a), -d[..., 0] * np.sin(a) + d[..., 1] * np.cos(a)
    r = np.hypot(p / 1.18, q * 1.12)
    o = np.sort(r, 1)
    who = (near[np.arange(len(X)), r.argmin(1)] % len(P)).reshape(N, N)
    gap = (o[:, 1] - o[:, 0]).reshape(N, N)
    f = np.clip((gap - .004) / .009, 0, 1)
    dome = np.sqrt(np.clip(1 - (o[:, 0].reshape(N, N) / .062) ** 2, 0, 1))
    tones = np.array([(150, 147, 138), (128, 127, 122), (166, 160, 148), (110, 111, 109), (142, 130, 114), (178, 174, 166)], float)
    t = tones[rng.choice(6, len(P), p=(.28, .24, .16, .14, .1, .08))] + rng.normal(0, 6, (len(P), 1))
    g = gaussian_filter(rng.normal(0, 1, (N, N)), 1.0, mode="wrap") * 3.2
    moss = np.clip(soft(rng, 5) * 2.4 - 1.25, 0, 1)[..., None]
    earth = np.array([98, 90, 76.]) * (1 - moss) + np.array([74, 84, 50.]) * moss
    f3 = f[..., None]
    rgb = (t[who] * (.72 + .34 * dome)[..., None] + g[..., None] * 3) * f3 + earth * (.78 + .08 * g[..., None]) * (1 - f3)
    save("acciottolato", rgb * (.92 + .16 * soft(rng, 3))[..., None], dome * f * .02 + g * .0004, np.clip(.68 + .24 * (1 - f), 0, 1), .8)


def lastre(rng):
    m = SIZE["lastre"]
    who = np.zeros((N, N), int)
    px, n = N / m, 0
    for r in range(8):                                             # rows of 50 cm: the bands use one row of them
        x, cuts = 0.0, []
        while x < m - .35:
            x += rng.uniform(.55, 1.15)
            cuts.append(min(x, m))
        if m - cuts[-1] < .45:
            cuts[-1] = m
        else:
            cuts.append(m)
        o, a = int(rng.integers(0, N)), 0
        for c in cuts:
            i = (np.arange(int(a * px), int(c * px)) + o) % N
            who[r * N // 8:(r + 1) * N // 8, i] = n
            n, a = n + 1, c
    e = (who != np.roll(who, 1, 0)) | (who != np.roll(who, 1, 1))
    d = stones(who, e, m)
    tones = np.array([(164, 163, 158), (150, 150, 147), (176, 174, 167), (136, 139, 141), (160, 154, 144)], float)
    t = tones[rng.choice(5, n, p=(.34, .26, .18, .14, .08))] + rng.normal(0, 3, (n, 1))
    g = gaussian_filter(rng.normal(0, 1, (N, N)), .8, mode="wrap") * 2.6
    f = np.clip((d - .003) / .005, 0, 1)[..., None]
    fleck = -26 * (g < -1.75) + 10 * (g > 1.8)
    dirt = np.clip(soft(rng, 6) * 1.4 - .55, 0, 1) * np.exp(-d / .05)
    rgb = (t[who] + (g * 3.2 + fleck)[..., None] - 26 * dirt[..., None]) * f + np.array([84, 82, 74.]) * (1 - f)
    save("lastre", rgb * (.93 + .14 * soft(rng, 3))[..., None], np.clip(d / .008, 0, 1) * .004 + g * .0006 + rng.normal(0, .0008, n)[who], np.clip(.7 + .2 * (1 - f[..., 0]) - .02 * g, 0, 1), 1.0)


if __name__ == "__main__":
    porfido(np.random.default_rng(1))
    acciottolato(np.random.default_rng(2))
    lastre(np.random.default_rng(3))
