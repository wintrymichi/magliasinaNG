"""Grass, flowers, clover and ferns for the game: patches of 4 x 4 m, every plant modelled from its blades.

  blender --background --factory-startup --python godot/trees/make_grass.py -- <out folder>

meadow, wood and tall (<name>_<level>.patch: JSON header and raw arrays) go to godot/game/tools/build_grass.gd. A patch is a height of 1: the shader
(godot/game/shaders/grass.gdshader) makes it as high as the ground below wants. Of every vertex it knows
  pos    its place on the blade's middle line, from the blade's foot (x east, y up, z north), for a plant 1 m high
  side   from the middle line to the edge, in metres: with the distance the blades get wider, not longer
  root   foot in the patch (-2 to 2), rank 0 to 1 (the farther, the fewer ranks are drawn), seed
  color  petals' colour, and how much the vertex is a petal
  along  0 at the ground, 1 at the tip
"""
import json
import os
import sys

import numpy as np

SIDE = 4.0
# how many ranks each coarser level keeps; what `keep` in the shader still wants where the level begins, and a little more
KEPT = [1.0, 0.62, 0.22, 0.12, 0.046]
FLAT = 2                       # from this level on a blade is one triangle; the levels after it differ only in KEPT


class Out:
    def __init__(self):
        self.v = {k: [] for k in ("pos", "side", "root", "color", "along", "normal")}
        self.i, self.n = [], 0

    def strip(self, mid, half, normal, along, root, color, petal=0.0):
        """A ribbon round the points `mid`; its last point is a tip when `half` ends with 0."""
        P, S, A = [], [], []
        for m, h, a in zip(mid, half, along):
            for s in ((0.0,) if np.abs(h).sum() < 1e-9 else (-1.0, 1.0)):
                P.append(m), S.append(np.asarray(h) * s), A.append(a)
        k = len(P)
        self.v["pos"].append(P), self.v["side"].append(S), self.v["along"].append(A)
        self.v["root"].append(np.tile(root, (k, 1)))
        self.v["color"].append(np.tile(np.r_[color, petal], (k, 1)))
        self.v["normal"].append(np.tile(normal, (k, 1)))
        for t in range(k - 2):
            self.i += [self.n + t, self.n + t + 1, self.n + t + 2] if t % 2 == 0 else [self.n + t + 1, self.n + t, self.n + t + 2]
        self.n += k

    def write(self, f, head):
        blob, h = bytearray(), dict(head)
        for k, a in self.v.items():
            h[k] = len(blob)
            blob.extend(np.concatenate([np.asarray(x, "<f4").reshape(len(x), -1) for x in a]).astype("<f4").tobytes())
        h.update(verts=self.n, index=len(blob), indices=len(self.i))
        blob.extend(np.asarray(self.i, "<i4").tobytes())
        j = json.dumps(h).encode()
        j += b" " * (-len(j) % 4)
        f.write(len(j).to_bytes(4, "little") + j + bytes(blob))


GREEN = np.zeros(3)


def blade(o, rng, foot, rank, seed, high, wide, lean, way, segs, at=(0, 0, 0), color=GREEN, petal=0.0):
    """One leaf that bends over; `segs` pieces."""
    d = np.array([np.cos(way), 0, np.sin(way)])
    turn = way + np.pi / 2 + rng.normal(0, 0.5)
    side = np.array([np.cos(turn), 0, np.sin(turn)])
    t = np.linspace(0, 1, segs + 1)
    mid = np.asarray(at) + np.outer(high * (t - 0.22 * lean * t ** 2), [0, 1, 0]) + np.outer(high * lean * t ** 1.9, d)
    half = np.outer(wide / 2 * np.where(t < 1, (1 - t ** 2.2) * (0.72 + 0.55 * np.sin(np.pi * min(0.5, 1) * t)), 0), side)
    n = np.cross(side, np.array([0, 1, 0]) + d * lean)
    n = n / max(np.linalg.norm(n), 1e-6)
    o.strip(mid, half, n if n[1] >= 0 else -n, np.clip(mid[:, 1], 0, 1.2), np.r_[foot, rank, seed], color, petal)


def disc(o, foot, rank, seed, at, r, color, k=5):
    """A flower's head: k petals round its middle, seen from every side as a flat star."""
    for j in range(k):
        a = 2 * np.pi * j / k + seed * 6
        d = np.array([np.cos(a), 0.35, np.sin(a)])
        s = np.array([-np.sin(a), 0, np.cos(a)])
        # petals keep their size: the way out is part of `side`
        o.v["pos"].append([at, at, at])
        o.v["side"].append([d * 0.0, d * r + s * r * 0.42, d * r - s * r * 0.42])
        o.v["along"].append([1.0, 1.0, 1.0])
        o.v["root"].append(np.tile(np.r_[foot, rank, seed], (3, 1)))
        o.v["color"].append(np.tile(np.r_[color, 1.0], (3, 1)))
        o.v["normal"].append(np.tile([0, 1.0, 0], (3, 1)))
        o.i += [o.n, o.n + 1, o.n + 2]
        o.n += 3


def spread(rng, n, tufts, tight):
    """Feet of n plants: in tufts, but over the whole patch."""
    q = int(np.ceil(np.sqrt(tufts)))
    g = np.stack(np.meshgrid(np.arange(q), np.arange(q)), -1).reshape(-1, 2)
    c = (g + rng.uniform(0.05, 0.95, g.shape)) / q * SIDE - SIDE / 2
    p = c[rng.integers(len(c), size=n)] + rng.normal(0, tight, (n, 2))
    return (p + SIDE / 2) % SIDE - SIDE / 2


# colours as in linear light
FLOWERS = [([0.80, 0.78, 0.70], 0.013), ([0.78, 0.55, 0.03], 0.011), ([0.30, 0.10, 0.42], 0.011), ([0.62, 0.20, 0.32], 0.010)]


def meadow(level, seed=3):
    rng = np.random.default_rng(seed)
    kept, level = KEPT[level], min(level, FLAT)
    o, n = Out(), 3600
    foot = spread(rng, n, 420, 0.065)
    rank = rng.permutation((np.arange(n) + 0.5) / n) * 0.94
    for k in range(n):
        r = np.random.default_rng(seed * 100003 + k)          # the same blade in every level
        s, way = r.random(), r.uniform(0, 2 * np.pi)
        tall = r.uniform(0.55, 1.0)
        lean = r.uniform(0.15, 0.75)
        if rank[k] > kept:
            continue
        kind = r.random()
        if kind < 0.018:                                      # a flower on its stalk
            c, size = FLOWERS[int(r.integers(len(FLOWERS)))]
            blade(o, r, foot[k], rank[k], s, tall, 0.004, 0.10, way, 1)
            disc(o, foot[k], rank[k], s, np.array([np.cos(way) * 0.10 * tall, tall * 0.97, np.sin(way) * 0.10 * tall]), size * 1.5, np.array(c),
                 5 if level == 0 else 3)
        elif kind < 0.05:                                    # a stalk with seeds
            blade(o, r, foot[k], rank[k], s, 1.18 * tall, 0.004, 0.22, way, 2 if level == 0 else 1)
            top = np.array([np.cos(way) * 0.14 * tall, 0.98 * tall, np.sin(way) * 0.14 * tall])
            blade(o, r, foot[k], rank[k], s, 0.22 * tall, 0.013, 0.5, way, 2 if level == 0 else 1, top, np.array([0.34, 0.27, 0.13]), 0.8)
        elif kind < 0.13:                                     # broad low leaves: clover, plantain
            for j in range(3):
                blade(o, r, foot[k], rank[k], s, 0.32 * tall, 0.024, 0.9, way + 2.1 * j, 2 if level == 0 else 1)
        else:
            blade(o, r, foot[k], rank[k], s, tall, r.uniform(0.010, 0.018), lean, way, [2, 1, 1][level])
    return o


def fern(o, r, foot, rank, s, level):
    fronds = 7
    for j in range(fronds):
        way = 2 * np.pi * j / fronds + r.uniform(-0.3, 0.3)
        d = np.array([np.cos(way), 0, np.sin(way)])
        side = np.array([-np.sin(way), 0, np.cos(way)])
        L = r.uniform(1.4, 2.0)
        t = np.linspace(0, 1, [11, 7, 4][level])
        mid = np.outer(L * (0.95 * t - 0.62 * t ** 2.2), [0, 1, 0]) + np.outer(L * 0.95 * t ** 1.25, d)
        nn = np.array([0, 1, 0]) - d * 0.3
        if level == 2:
            half = np.outer(0.15 * L * np.sin(np.pi * np.clip(t * 0.86 + 0.14, 0, 1)) ** 0.8, side)
            half[-1] = 0
            o.strip(mid, half, nn, np.clip(mid[:, 1] + 0.35, 0, 1), np.r_[foot, rank, s], GREEN)
            continue
        for a, m in zip(t[1:], mid[1:]):                      # a pair of leaflets at every step
            w = 0.21 * L * np.sin(np.pi * (0.16 + 0.80 * a)) ** 0.8
            for q in (-1, 1):
                tip = side * q * w + d * 0.35 * w - np.array([0, 0.18 * w, 0])
                b = d * (0.030 if level == 0 else 0.048) * L
                o.v["pos"].append([m, m, m + tip])
                o.v["side"].append([b, -b, b * 0])
                o.v["along"].append(np.clip([0.45 + 0.4 * a, 0.45 + 0.4 * a, 0.6 + 0.4 * a], 0, 1))
                o.v["root"].append(np.tile(np.r_[foot, rank, s], (3, 1)))
                o.v["color"].append(np.zeros((3, 4)))
                o.v["normal"].append(np.tile(nn + side * q * 0.25, (3, 1)))
                o.i += [o.n, o.n + 1, o.n + 2]
                o.n += 3


def wood(level, seed=8):
    """The floor of a wood: ferns, saplings' leaves, thin grass."""
    rng = np.random.default_rng(seed)
    kept, level = KEPT[level], min(level, FLAT)
    o, n = Out(), 480
    foot = spread(rng, n, 60, 0.16)
    rank = rng.permutation((np.arange(n) + 0.5) / n) * 0.94
    for k in range(n):
        r = np.random.default_rng(seed * 100003 + k)
        s, way, kind = r.random(), r.uniform(0, 2 * np.pi), r.random()
        if rank[k] > kept:
            continue
        if kind < 0.045:
            fern(o, r, foot[k], rank[k], s, level)
        elif kind < 0.35:                                     # broad leaves low on the ground: ivy, periwinkle, seedlings
            for j in range(4):
                blade(o, r, foot[k] + r.normal(0, 0.05, 2), rank[k], s, r.uniform(0.18, 0.40), 0.045, 0.8, way + 1.6 * j, 2 if level == 0 else 1)
        else:
            blade(o, r, foot[k], rank[k], s, r.uniform(0.3, 0.75), 0.013, r.uniform(0.4, 0.9), way, [3, 2, 1][level])
    return o


def tall(level, seed=21):
    """Grass that nobody mows: long blades and stalks with loose seed heads, in tufts of mixed length."""
    rng = np.random.default_rng(seed)
    kept, level = KEPT[level], min(level, FLAT)
    o, n = Out(), 2100
    foot = spread(rng, n, 260, 0.085)
    rank = rng.permutation((np.arange(n) + 0.5) / n) * 0.94
    seeds = np.array([0.42, 0.33, 0.17])
    for k in range(n):
        r = np.random.default_rng(seed * 100003 + k)
        s, way, kind = r.random(), r.uniform(0, 2 * np.pi), r.random()
        if rank[k] > kept:
            continue
        if kind < 0.62:
            blade(o, r, foot[k], rank[k], s, r.uniform(0.5, 0.95), r.uniform(0.009, 0.016), r.uniform(0.25, 0.8), way, [3, 2, 1][level])
            continue
        h, lean = r.uniform(0.7, 1.12), r.uniform(0.08, 0.28)
        blade(o, r, foot[k], rank[k], s, h, 0.0045, lean, way, [2, 1, 1][level])
        d = np.array([np.cos(way), 0, np.sin(way)])
        on = lambda t: np.array([0, 1, 0]) * h * (t - 0.22 * lean * t ** 2) + d * h * lean * t ** 1.9
        if level == 2:                                        # the whole head as one slip
            blade(o, r, foot[k], rank[k], s, 0.26, 0.022, 0.6, way, 1, on(0.80), seeds, 0.85)
            continue
        for j in range([7, 4][level]):                        # spikelets that hang from both sides of the stalk
            t = 0.74 + 0.26 * (j + 1) / [7, 4][level]
            a = way + (j % 2) * np.pi + r.uniform(-0.8, 0.8)
            out = np.array([np.cos(a), 0, np.sin(a)])
            m = on(t)
            tip = m + out * 0.045 + np.array([0, r.uniform(-0.015, 0.05), 0])
            b = np.array([-out[2], 0.6, out[0]]) * [0.0055, 0.009][level]
            o.v["pos"].append([m, tip, tip])
            o.v["side"].append([b * 0, b, -b])
            o.v["along"].append([min(m[1], 1.2)] * 3)
            o.v["root"].append(np.tile(np.r_[foot[k], rank[k], s], (3, 1)))
            o.v["color"].append(np.tile(np.r_[seeds, 0.85], (3, 1)))
            o.v["normal"].append(np.tile([0, 1.0, 0], (3, 1)))
            o.i += [o.n, o.n + 1, o.n + 2]
            o.n += 3
    return o


if __name__ == "__main__":
    out = sys.argv[sys.argv.index("--") + 1]
    os.makedirs(out, exist_ok=True)
    for name, make in (("meadow", meadow), ("wood", wood), ("tall", tall)):
        for level in range(len(KEPT)):
            o = make(level)
            with open(os.path.join(out, f"{name}_{level}.patch"), "wb") as f:
                o.write(f, {"name": name, "level": level})
            print(name, level, len(o.i) // 3, "triangles")
