"""The plants along the roads that are no trees: clipped hedges, and the small trees and flowers in the pots of the squares.

  blender --background --factory-startup --python godot/trees/make_plants.py -- <out folder> [name ...]

Every thing is one file <name>.plant for godot/game/tools/build_plants.gd: a JSON header and raw arrays, one list of surfaces a detail level. The
leaves are cards with the pictures of make_twigs.py. Axes: Godot's (y up). Colour of a leaf: shade, metres to its foot, 1 for the
dark inside of a hedge, sway. Sizes and places are those of the packages' own models, whose place they take (world/road_plants.gd).
"""
import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_trees import UP, Out, card, norm, tubes  # noqa: E402


class Part(Out):
    def quad_grid(self, P, N, C, flip=False):
        """A sheet of points (rows, columns, 3)."""
        r, c = P.shape[:2]
        j, k = np.meshgrid(np.arange(r - 1), np.arange(c - 1), indexing="ij")
        q = (j * c + k).ravel()
        idx = np.stack([q, q + c, q + 1, q + 1, q + c, q + c + 1], 1)
        idx = (idx[:, ::-1] if flip else idx).ravel()
        u, v = np.meshgrid(np.linspace(0, 1, c), np.linspace(0, 1, r))
        n = r * c
        t = np.gradient(P, axis=1).reshape(-1, 3)
        C = np.broadcast_to(C, (r, c, 4)).reshape(-1, 4)
        self.add(P.reshape(-1, 3), np.broadcast_to(N, P.shape).reshape(-1, 3), np.column_stack([norm(t), np.ones(n)]), np.stack([u, v], -1).reshape(-1, 2), C,
                 np.column_stack([P.reshape(-1, 3), np.zeros(n)]), idx)


def lathe(part, prof, n, colour, rough=0.0, rng=None):
    """Turned round the upright axis: prof [(radius, height)], from the inside of the foot outwards and up."""
    prof = np.array(prof, float)
    a = np.linspace(0, 2 * np.pi, n + 1)
    d = np.gradient(prof, axis=0)
    nr = norm(np.stack([d[:, 1], -d[:, 0]], 1))
    P = np.stack([prof[:, :1] * np.cos(a), np.repeat(prof[:, 1:], n + 1, 1), prof[:, :1] * np.sin(a)], -1)
    N = np.stack([nr[:, :1] * np.cos(a), np.repeat(nr[:, 1:], n + 1, 1), nr[:, :1] * np.sin(a)], -1)
    C = np.ones((len(prof), n + 1, 4))
    C[..., :3] = colour
    if rng is not None:
        C[..., :3] *= 1 + rough * rng.uniform(-1, 1, (len(prof), n + 1, 1))
        C[:, -1] = C[:, 0]
    # rain and dust: darker at the foot
    C[..., :3] *= np.interp(prof[:, 1], (0, 0.15), (0.6, 1.0))[:, None, None]
    part.quad_grid(P, N, C, flip=True)


# ---------------------------------------------------------------- hedges
LONG, WIDE, TALL = 3.0, 1.14, 1.66          # of the packages' hedge, which is scaled to what stands there


def skin(s, x, seed):
    """A point of a clipped hedge's surface and its outward direction: s 0 to 1 from one foot over the top to the other. The bumps
    repeat every LONG metres, so the pieces of a row go over into each other."""
    half, r = WIDE / 2, 0.16
    side, top = TALL - r, WIDE - 2 * r
    arc = math.pi / 2 * r
    L = 2 * side + 2 * arc + top
    t = np.asarray(s) * L
    z, y, nz, ny = (np.zeros_like(t) for _ in range(4))
    m = t < side
    z[m], y[m], nz[m] = -half, t[m], -1
    q = t - side
    m = (q >= 0) & (q < arc)
    a = q[m] / r
    z[m], y[m], nz[m], ny[m] = -half + r - r * np.cos(a), side + r * np.sin(a), -np.cos(a), np.sin(a)
    q = q - arc
    m = (q >= 0) & (q < top)
    z[m], y[m], ny[m] = -half + r + q[m], TALL, 1
    q = q - top
    m = (q >= 0) & (q < arc)
    a = q[m] / r
    z[m], y[m], nz[m], ny[m] = half - r + r * np.sin(a), side + r * np.cos(a), np.sin(a), np.cos(a)
    q = q - arc
    m = q >= 0
    z[m], y[m], nz[m] = half, np.maximum(side - q[m], 0), 1
    w = 2 * np.pi * np.asarray(x) / LONG
    bump = 0.030 * np.sin(w + 5 * s + seed) + 0.022 * np.sin(2 * w - 9 * s + 2 * seed) + 0.016 * np.sin(5 * w + 13 * s)
    # a clipped foot is a little narrower and bare
    z = z * (1 - 0.10 * np.clip(1 - y / 0.35, 0, 1))
    return np.stack([np.broadcast_to(x, t.shape), y + ny * bump, z + nz * bump], -1), np.stack([np.zeros_like(t), ny, nz], -1)


def hedge(rng):
    levels = []
    for cards, size, far in ((1150, 0.30, False), (560, 0.39, True), (165, 0.64, True)):
        g = Part()
        g.far = Out() if far else None
        k = 1 if far else 2
        xs, ss = np.linspace(-LONG / 2, LONG / 2, 6 * k + 1), np.linspace(0, 1, 9 * k + 1)
        # the dark inside, as the twigs leave it
        P = np.empty((len(ss), len(xs), 3))
        N = np.empty_like(P)
        for j, x in enumerate(xs):
            P[:, j], N[:, j] = skin(ss, np.full(len(ss), x), 1.0)
        C = np.empty(P.shape[:2] + (4,))
        C[..., 0], C[..., 1], C[..., 2], C[..., 3] = np.interp(P[..., 1], (0, TALL), (0.35, 0.8)), 0, 1, 0
        P = P - N * 0.085
        P[..., 1] = np.where(P[..., 1] < 0.05, -0.25, P[..., 1])
        g.quad_grid(P, N, C)
        if far:
            g.far.quad_grid = Part.quad_grid.__get__(g.far)
            g.far.quad_grid(P, N, C)
        for e, sx in ((0, -1), (-1, 1)):                      # its two ends
            ring = P[:, e]
            deep = ring - np.array([sx * 0.07, 0.0, 0.0])       # behind the leaves of the end; its rim stays, so nothing shows through a joint
            mid = np.broadcast_to(deep.mean(0), ring.shape)
            ends = np.stack([ring, mid + (deep - mid) * 0.9, mid], 1)
            for o in (g, g.far) if far else (g,):
                Part.quad_grid(o, ends, np.array([sx, 0.0, 0.0]), np.stack([C[:, e]] * 3, 1), flip=sx < 0)
        # leafy twigs: evenly over the skin, in front of each other like tiles, clipped to one depth
        n_end = cards // 11
        u = (np.arange(cards) * 0.7548776662 + rng.uniform(0, 1)) % 1
        v = (np.arange(cards) * 0.5698402910 + rng.uniform(0, 1)) % 1
        for i in range(cards + 2 * n_end):
            if i < cards:
                p, n = skin(np.array([v[i]]), np.array([(u[i] - 0.5) * LONG]), 1.0)
                p, n = p[0], n[0]
            else:
                sx = 1 if i % 2 else -1
                q, _ = skin(np.array([rng.random()]), np.array([sx * LONG / 2]), 1.0)
                f = 0.90 * rng.random() ** 0.5                # not at the edges: in a row they would stand out of the joint, turned the wrong way
                p = np.array([sx * (LONG / 2 + 0.01), min(q[0, 1], 0.93 * TALL) * (1 if q[0, 1] < 0.9 * TALL else rng.random() ** 0.5), q[0, 2] * f])
                n = np.array([sx, 0.0, 0.0])
            L = size * rng.uniform(0.72, 1.28)
            flat = rng.normal(size=3)
            flat = norm(flat - n * (flat @ n) + UP * (0.9 - 0.9 * abs(n[1])))
            out = rng.uniform(0.10, 0.62)
            a = norm(flat + n * out)
            face = norm(n + 0.30 * rng.normal(size=3) - flat * out)
            light = np.interp(p[1], (0, 0.5 * TALL, TALL), (0.50, 0.80, 1.0)) * rng.uniform(0.72, 1.0)
            foot = p - n * (0.05 + out * 0.45 * L * rng.uniform(0.7, 1.1)) - flat * 0.45 * L
            if foot[1] < 0.02:
                foot[1] = 0.02 + 0.05 * rng.random()
            card(g, foot, a, face, L, int(rng.integers(4)), 0.0, (light, light, 0.0), n, bend=rng.uniform(-0.05, 0.12), soft=0.62, sway=0.15)
        levels.append([("leaf", g.far if far else g)])
    # from 150 m on only its skin, in the mean colour of the leaves (blue 0.4: shaders/plants.gdshaderinc)
    g = Part()
    ss = np.array([0.0, 0.36, 0.42, 0.58, 0.64, 1.0])
    P, N = (np.stack(a, 1) for a in zip(*(skin(ss, np.full(len(ss), x), 1.0) for x in (-LONG / 2, LONG / 2))))
    C = np.empty(P.shape[:2] + (4,))
    C[..., 0], C[..., 1], C[..., 2], C[..., 3] = np.interp(P[..., 1], (0, TALL), (0.55, 1.0)), 0, 0.4, 0
    g.quad_grid(P, N, C)
    for e, sx in ((0, -1), (-1, 1)):
        ring = P[:, e]
        g.quad_grid(np.stack([ring, np.broadcast_to(ring.mean(0), ring.shape)], 1), np.array([sx, 0.0, 0.0]), np.stack([C[:, e]] * 2, 1), flip=sx < 0)
    levels.append([("leaf", g)])
    return levels


# ---------------------------------------------------------------- pots
def ball(g, rng, c, half, cards, size, droop=0.15, low=-0.55, near=0.62, cells=4):
    """A clipped or grown crown: leafy twigs from the middle outwards, most of them at its surface."""
    for i in range(cards):
        y = 1 - 2 * (i + 0.5) / cards
        d = norm(np.array([math.cos(2.39996 * i) * math.sqrt(1 - y * y), y, math.sin(2.39996 * i) * math.sqrt(1 - y * y)]) + rng.normal(0, 0.10, 3))
        if d[1] < low:
            d = norm(d + UP * (low - d[1] + 0.2))
        deep = near + (1 - near) * rng.random() ** 0.6
        lump = 1 + 0.07 * math.sin(4 * math.atan2(d[2], d[0]) + 3 * d[1]) + 0.05 * math.sin(7 * d[0] + 5 * d[2])
        L = size * rng.uniform(0.75, 1.2)
        side = rng.normal(size=3)
        side = norm(side - d * (side @ d))
        a = norm(d * rng.uniform(0.45, 1.0) + side * 0.75 + UP * 0.15 - UP * droop * rng.random())
        foot = c + d * half * lump * deep - a * 0.62 * L
        face = norm(d + 0.35 * rng.normal(size=3))
        light = np.clip(0.30 + 0.70 * deep ** 2 * (0.72 + 0.28 * d[1]), 0.25, 1) * rng.uniform(0.82, 1.0)
        card(g, foot, a, face, L, int(rng.integers(cells)), 0.0, (light, light, 0.0), norm(d + UP * 0.15), bend=rng.uniform(0.0, 0.22), soft=0.55, sway=0.5)


def stem(part, rng, lines, sides=None):
    w = (Out(), Out())
    tubes(w[0], [(np.array(P, float), np.array(r, float), 0.0, 0.0) for P, r in lines], rng, 0.5, w[1])
    for k in ("p", "n", "t", "uv", "c", "a"):
        getattr(part, k).extend(getattr(w[0], k))
    part.i.extend(np.asarray(i) + part.count for i in w[0].i)
    part.count += w[0].count


def bent(rng, p0, p1, r0, r1, n=6, wild=0.03):
    s = np.linspace(0, 1, n)[:, None]
    P = np.array(p0) * (1 - s) + np.array(p1) * s + np.sin(np.pi * s) * rng.normal(0, wild, 3)
    return P, np.linspace(r0, r1, n)


def tub(rng, lod):
    """A wide bowl with a small camellia tree, clipped round, and geraniums at its foot."""
    solid, bark, leaf, flower = Part(), Part(), Part(), Part()
    n = (40, 20, 10)[lod]
    dark = (0.060, 0.062, 0.066)
    bowl = [(0.50, 0.0), (0.535, 0.015), (0.66, 0.17), (0.755, 0.34), (0.815, 0.50), (0.832, 0.565), (0.836, 0.595), (0.828, 0.615), (0.808, 0.622), (0.785, 0.612), (0.772, 0.58), (0.760, 0.50)]
    lathe(solid, bowl if lod == 0 else [bowl[k] for k in (0, 3, 6, 8, 11)], n, dark, 0.05, rng)
    lathe(solid, [(0.77, 0.535), (0.55, 0.555), (0.28, 0.565), (0.01, 0.57)], n, (0.050, 0.036, 0.026), 0.35, rng)
    top = np.array([0.03, 1.66, 0.02])
    lines = [bent(rng, (0.0, 0.45, 0.0), top, 0.046, 0.032, 8, 0.02)]
    boughs = 9 if lod == 0 else 4 if lod == 1 else 0
    for i in range(boughs):
        a = 2.4 * i
        d = np.array([math.cos(a), 0, math.sin(a)])
        start = top - UP * 0.10 * (i % 3)
        end = np.array([0, 2.35, 0]) + d * rng.uniform(0.35, 0.55) + UP * rng.uniform(-0.25, 0.40)
        lines.append(bent(rng, start, end, 0.019, 0.006, 5, 0.03))
    stem(bark, rng, lines)
    c = np.array([0.0, 2.33, 0.0])
    ball(leaf, rng, c, np.array([0.80, 0.70, 0.80]), (330, 110, 34)[lod], (0.36, 0.52, 0.80)[lod])
    for i in range((9, 7, 0)[lod]):
        a = 2 * np.pi * i / (9, 7, 1)[lod] + rng.normal(0, 0.15)
        at = np.array([math.cos(a) * 0.53, 0.62, math.sin(a) * 0.53])
        ball(flower, rng, at, np.array([0.21, 0.15, 0.21]) * rng.uniform(0.85, 1.15), (12, 5, 1)[lod], (0.24, 0.34, 0.4)[lod], low=-0.1)
    return [("solid", solid), ("bark", bark), ("leaf", leaf), ("flower", flower)]


def small_pot(solid, rng, lod, r, h):
    clay = (0.42, 0.175, 0.095)
    n = (32, 16, 8)[lod]
    prof = [(r * .62, 0), (r * .68, .01), (r * .92, h * .74), (r * .935, h * .79), (r * 1.05, h * .80), (r * 1.085, h * .83), (r * 1.085, h * .95), (r * 1.06, h), (r * .97, h * 1.005), (r * .93, h * .97), (r * .90, h * .86)]
    lathe(solid, prof if lod == 0 else [prof[k] for k in (0, 2, 4, 7, 8, 10)], n, clay, 0.10, rng)
    lathe(solid, [(r * .92, h * .90), (r * .5, h * .925), (0.01, h * .935)], n, (0.050, 0.036, 0.026), 0.35, rng)


def camellia(rng, lod):
    solid, bark, leaf = Part(), Part(), Part()
    small_pot(solid, rng, lod, .33, .52)
    lines = [bent(rng, (0, .42, 0), (0, 1.0, 0), .024, .015, 6, .015)]
    for i in range((6, 3, 0)[lod]):
        a = 2.4 * i
        lines.append(bent(rng, (0, .72 + .05 * i, 0), (.28 * math.cos(a), 1.0 + .09 * i, .28 * math.sin(a)), .010, .004, 4, .01))
    stem(bark, rng, lines)
    ball(leaf, rng, np.array([0, 1.20, 0]), np.array([.41, .58, .41]), (190, 64, 20)[lod], (.27, .40, .64)[lod], low=-0.85)
    return [("solid", solid), ("bark", bark), ("leaf", leaf)]


def oleander(rng, lod):
    solid, bark, leaf = Part(), Part(), Part()
    small_pot(solid, rng, lod, .36, .50)
    lines = []
    for i in range((9, 5, 2)[lod]):
        a = 2.4 * i
        q = .10 + .36 * ((i + .5) / 9) ** .5
        lines.append(bent(rng, (.05 * math.cos(a), .42, .05 * math.sin(a)), (q * math.cos(a), 1.5 - .4 * q, q * math.sin(a)), .013, .005, 5, .03))
    stem(bark, rng, lines)
    ball(leaf, rng, np.array([0, 1.36, 0]), np.array([.52, .66, .52]), (180, 62, 20)[lod], (.38, .54, .80)[lod], droop=-0.5, low=-0.7, near=0.45)
    return [("solid", solid), ("bark", bark), ("leaf", leaf)]


def planter(rng, lod):
    """Only the geraniums: the granite trough of the packages is good."""
    leaf = Part()
    xs = (-.46, -.27, -.09, .09, .28, .46) if lod < 2 else (-.3, .3)
    for x in xs:
        ball(leaf, rng, np.array([x, .58, rng.uniform(-.03, .03)]), np.array([.17, .20, .22]) * rng.uniform(.9, 1.12), (20, 8, 5)[lod], (.25, .36, .50)[lod], low=-0.1)
    return [("leaf", leaf)]


THINGS = {"hedge": hedge, "tub": tub, "camellia": camellia, "oleander": oleander, "planter": planter}


def write(path, name, levels):
    blob, head = bytearray(), {"name": name, "levels": []}
    for parts in levels:
        row = []
        for what, o in parts:
            if not o.p:
                continue
            arr = {"pos": np.concatenate(o.p), "normal": np.concatenate(o.n), "tangent": np.concatenate(o.t), "uv": np.concatenate(o.uv),
                   "color": np.concatenate(o.c), "anchor": np.concatenate(o.a), "index": np.concatenate(o.i)}
            h = {"what": what, "verts": len(arr["pos"]), "indices": len(arr["index"])}
            if what == "leaf" or what == "flower":
                inside = arr["color"][:, 2] > 0.5
                arr["color"] = np.array(arr["color"])
                arr["color"][:, 1] = np.where(inside, 0, np.linalg.norm(arr["pos"] - arr["anchor"][:, :3], axis=1))
            for k, a in arr.items():
                h[k] = len(blob)
                blob.extend(np.ascontiguousarray(a).astype("<i4" if k == "index" else "<f4").tobytes())
            row.append(h)
        head["levels"].append(row)
    j = json.dumps(head).encode()
    j += b" " * (-len(j) % 4)
    with open(path, "wb") as f:
        f.write(len(j).to_bytes(4, "little") + j + bytes(blob))
    print(name, [[(h["what"], h["indices"] // 3) for h in row] for row in head["levels"]])


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:]
    os.makedirs(a[0], exist_ok=True)
    for name in a[1:] or THINGS:
        seed = sum((i + 1) * ord(c) for i, c in enumerate(name))
        f = THINGS[name]
        write(os.path.join(a[0], name + ".plant"), name, f(np.random.default_rng(seed)) if name == "hedge" else [f(np.random.default_rng(seed), lod) for lod in range(3)])
