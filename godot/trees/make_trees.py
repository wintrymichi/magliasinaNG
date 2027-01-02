"""The trees of the Ticino map: skeletons grown in a crown's shape, bark tubes and leafy branch cards.

  blender --background --factory-startup --python godot/trees/make_trees.py -- <out folder> [variant ...]

Every variant is one file <name>.tree (JSON header and raw arrays) for godot/game/tools/build_trees.gd. Axes: Godot's (y up).
Every vertex knows its anchor (the foot of its card, or the middle of its branch) and a rank from 0 to 1: with the distance
the shader draws in the cards of high rank to their anchor and makes the others bigger, one by one. So a coarser mesh, which has only the
low ranks, looks the same as the finer one where it takes over, and nothing jumps.
"""
import json
import math
import os
import sys

import numpy as np

UP = np.array([0.0, 1.0, 0.0])

# name: species, height, crown width, crown foot (share of the height), trunk radius at 1 m, cards, card length (m), and extras
V = {
    "chestnut_a": ("chestnut", 17, 13.5, 0.15, 0.42, 760, 1.55, dict(lobes=9)),
    "chestnut_b": ("chestnut", 14, 11.0, 0.13, 0.34, 640, 1.45, dict(lobes=7)),
    "chestnut_c": ("chestnut", 12, 8.0, 0.20, 0.13, 560, 1.35, dict(lobes=6, stems=4)),
    "chestnut_f": ("chestnut", 19, 7.6, 0.42, 0.21, 430, 1.50, dict(lobes=5)),
    "chestnut_g": ("chestnut", 16, 6.6, 0.38, 0.17, 380, 1.45, dict(lobes=4)),
    "beech_a": ("beech", 20, 13.5, 0.16, 0.40, 800, 1.50, dict(lobes=8, up=0.25)),
    "beech_b": ("beech", 11, 7.0, 0.12, 0.15, 520, 1.25, dict(lobes=5, up=0.25)),
    "beech_f": ("beech", 22, 7.8, 0.42, 0.22, 450, 1.50, dict(lobes=5, up=0.3)),
    "beech_g": ("beech", 18, 6.8, 0.40, 0.17, 390, 1.45, dict(lobes=4, up=0.3)),
    "birch_a": ("birch", 15, 6.8, 0.24, 0.14, 520, 1.30, dict(lobes=6, hang=0.75, slim=True)),
    "birch_b": ("birch", 11, 5.0, 0.20, 0.10, 400, 1.15, dict(lobes=5, hang=0.65, slim=True)),
    "birch_c": ("birch", 18, 7.0, 0.36, 0.16, 480, 1.35, dict(lobes=6, hang=0.75, slim=True)),
    "oak_a": ("oak", 16, 14.0, 0.18, 0.45, 760, 1.45, dict(lobes=10, wild=0.5)),
    "oak_b": ("oak", 12, 10.0, 0.18, 0.30, 600, 1.30, dict(lobes=8, wild=0.5)),
    "oak_f": ("oak", 17, 7.4, 0.40, 0.21, 420, 1.40, dict(lobes=5, wild=0.4)),
    "robinia_a": ("robinia", 15, 8.8, 0.30, 0.20, 480, 1.45, dict(lobes=7, wild=0.45, airy=True)),
    "robinia_b": ("robinia", 11, 7.0, 0.26, 0.14, 400, 1.30, dict(lobes=6, wild=0.45, airy=True)),
    "robinia_f": ("robinia", 17, 6.4, 0.46, 0.17, 340, 1.45, dict(lobes=5, wild=0.45, airy=True)),
    "spruce_a": ("spruce", 22, 7.2, 0.05, 0.24, 780, 1.70, {}),
    "spruce_b": ("spruce", 16, 5.8, 0.04, 0.18, 640, 1.55, {}),
    "spruce_c": ("spruce", 9, 4.2, 0.03, 0.11, 460, 1.25, {}),
    "spruce_f": ("spruce", 26, 6.2, 0.30, 0.24, 640, 1.65, {}),
    "larch_a": ("larch", 20, 7.4, 0.14, 0.25, 620, 1.70, {}),
    "larch_b": ("larch", 14, 5.8, 0.10, 0.18, 500, 1.50, {}),
    "larch_f": ("larch", 24, 6.4, 0.34, 0.24, 540, 1.65, {}),
    "cypress_a": ("cypress", 12, 2.1, 0.055, 0.15, 620, 1.05, dict(lobes=9)),
    "cypress_b": ("cypress", 8, 1.9, 0.055, 0.11, 470, 0.95, dict(lobes=8)),
    "cypress_c": ("cypress", 5, 1.55, 0.05, 0.07, 320, 0.80, dict(lobes=7)),
    "palm_a": ("palm", 6.4, 2.6, 0.0, 0.115, 44, 1.45, {}),
    "palm_b": ("palm", 4.2, 2.5, 0.0, 0.105, 38, 1.40, {}),
    # undergrowth and garden bushes: they borrow the leaves of a tree (TreeLibrary.LOOKS)
    "bramble_a": ("bramble", 1.1, 2.1, 0.02, 0.014, 95, 0.52, dict(lobes=5, stems=6, wild=0.6, hang=0.45)),
    "hazel_a": ("hazel", 3.6, 3.3, 0.06, 0.035, 210, 0.80, dict(lobes=6, stems=7, up=0.35)),
    "laurel_a": ("laurel", 2.2, 2.0, 0.02, 0.030, 170, 0.62, dict(lobes=4, stems=4, up=0.2)),
}


FINER = 3.2                        # more and smaller leafy branches than the table says, on the same skeleton


def norm(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-9)


class Out:
    """Vertices of one part; two of them (near and coarse) travel as a pair."""

    def __init__(self):
        self.p, self.n, self.t, self.uv, self.c, self.a, self.i = [], [], [], [], [], [], []
        self.count = 0
        self.far = None                # the same cards flat, two triangles each, for 50 m and more and for the shadow

    def add(self, p, n, t, uv, c, anchor, idx):
        k = len(p)
        self.p.append(p), self.n.append(n), self.t.append(t), self.uv.append(uv)
        self.c.append(np.broadcast_to(c, (k, 4))), self.a.append(anchor)
        self.i.append(np.asarray(idx) + self.count)
        self.count += k


def tubes(out, chains, rng, rep, coarse=None):
    """chains: (points, radii, rank, v). Bark runs `rep` metres a repeat; the anchor of a vertex is the axis. `coarse` gets the
    same boughs with fewer sides and rings, for the levels from 42 m on."""
    if coarse:
        tubes(coarse, [(P[k], r[k], rank, v) for P, r, rank, v in chains
                       for k in [np.unique(np.r_[0, np.arange(1, len(P) - 1, 3), len(P) - 1])]], rng, rep, False)
    for P, r, rank, v0 in chains:
        n = len(P)
        if n < 2:
            continue
        big = r[0]
        sides = (6 if big > 0.16 else 4 if big > 0.06 else 3) if coarse is False else 10 if big > 0.20 else 7 if big > 0.08 else 4 if big > 0.032 else 3
        d = norm(np.gradient(P, axis=0))
        ref = np.cross(d[0], UP if abs(d[0][1]) < 0.9 else np.array([1.0, 0, 0]))
        X = np.empty_like(P)
        x = ref
        for j in range(n):                                    # carried along, so the bark does not twist
            x = x - d[j] * (x @ d[j])
            x = x / max(np.linalg.norm(x), 1e-9)
            X[j] = x
        Y = np.cross(d, X)
        a = np.linspace(0, 2 * np.pi, sides + 1)
        R = np.cos(a)[None, :, None] * X[:, None] + np.sin(a)[None, :, None] * Y[:, None]
        p = P[:, None] + R * r[:, None, None]
        turns = max(1, round(2 * np.pi * big / rep))
        L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]) / rep + v0
        uv = np.stack([np.broadcast_to(a / (2 * np.pi) * turns, (n, sides + 1)), np.broadcast_to(-L[:, None], (n, sides + 1))], -1)
        tang = np.concatenate([-np.sin(a)[None, :, None] * X[:, None] + np.cos(a)[None, :, None] * Y[:, None],
                               np.ones((n, sides + 1, 1))], -1)
        anchor = np.concatenate([np.broadcast_to(P[:, None], p.shape), np.full((n, sides + 1, 1), rank)], -1)
        j, k = np.meshgrid(np.arange(n - 1), np.arange(sides), indexing="ij")
        q = (j * (sides + 1) + k).ravel()
        s = sides + 1
        # clockwise from outside
        idx = np.stack([q, q + s, q + 1, q + 1, q + s, q + s + 1], 1).ravel()
        sway = np.clip(P[:, 1] / 25.0, 0, 1)
        c = np.ones((n, s, 4))
        c[..., 3] = sway[:, None]
        out.add(p.reshape(-1, 3), R.reshape(-1, 3), tang.reshape(-1, 4), uv.reshape(-1, 2), c.reshape(-1, 4), anchor.reshape(-1, 4), idx)


ROWS = np.array([0.0, 0.42, 1.0])
WIDE = np.array([0.55, 1.0, 0.62])


def card(out, foot, along, face, length, cell, rank, shade, crown_n, bend=0.18, soft=0.42, sway=0.5):
    """A leafy branch: foot in the middle of the lower edge of its cell, two bent pieces."""
    along = norm(along)
    side = np.cross(along, face)
    if np.linalg.norm(side) < 1e-3:
        side = np.cross(along, [1.0, 0.1, 0.0])
    side = norm(side)
    face = np.cross(side, along)
    p, n, uv, tg = [], [], [], []
    for s, w in zip(ROWS, WIDE):
        m = foot + along * length * s - face * length * bend * (s ** 2)
        fn = norm(face + along * 2 * bend * s)
        for k in (-0.5, 0.5):
            p.append(m + side * k * w * length)
            nn = norm(norm(crown_n + side * k * 0.7) * soft + (fn if fn @ crown_n >= 0 else -fn) * (1 - soft))
            n.append(nn)
            # cell 0 lies at the lower left; v = 0 is the top of the picture
            uv.append(((cell % 2 + 0.5 + k * w) / 2, 1 - (cell // 2 + s) / 2))
            tg.append(np.append(side, -1.0))
    c = np.array([shade[0], shade[1], shade[2], sway])
    anchor = np.tile(np.append(foot, rank), (6, 1))
    out.add(np.array(p), np.array(n), np.array(tg), np.array(uv), c, anchor, [0, 2, 1, 1, 2, 3, 2, 4, 3, 3, 4, 5])
    if out.far:
        p = [foot + along * length * s - face * length * bend * s * 0.7 + side * k * 0.94 * length for s in (0.0, 1.0) for k in (-0.5, 0.5)]
        uv = [((cell % 2 + 0.5 + k * 0.94) / 2, 1 - (cell // 2 + s) / 2) for s in (0.0, 1.0) for k in (-0.5, 0.5)]
        out.far.add(np.array(p), np.array([n[2], n[3], n[2], n[3]]), np.array(tg[:4]), np.array(uv), c, anchor[:4], [0, 2, 1, 1, 2, 3])


# ---------------------------------------------------------------- broadleaves
def crown_points(rng, H, W, bare, lobes, slim, n):
    """Points in a crown made of lobes: rounded masses round a middle one, as real crowns have."""
    zb, h = bare * H, H * (1 - bare)
    L = [(np.array([0, zb + h * 0.52, 0]), np.array([W * 0.25, h * 0.42, W * 0.25]))]
    for i in range(lobes):
        a = 2.4 * i + rng.uniform(-0.5, 0.5)
        t = (i + 0.5) / lobes
        y = zb + h * (0.20 + 0.66 * t + rng.uniform(-0.06, 0.06))
        env = math.sin(math.pi * min(max((0.12 + 0.80 * t), 0), 1)) ** 0.6 if not slim else (1 - t) ** 0.7 * 0.9 + 0.1
        r = W * 0.5 * env
        s = W * rng.uniform(0.17, 0.27) * (0.8 if slim else 1)
        c = np.array([math.cos(a) * max(r - s * 0.9, 0), y, math.sin(a) * max(r - s * 0.9, 0)])
        L.append((c, np.array([s, s * rng.uniform(0.75, 1.15) * (1.4 if slim else 1), s])))
    pts = []
    vol = np.array([np.prod(s) for _, s in L]) ** 0.75
    for (c, s), k in zip(L, (vol / vol.sum() * n).astype(int) + 6):
        u = norm(rng.normal(size=(k, 3)))
        pts.append(c + u * s * (rng.random((k, 1)) ** 0.42))                 # more of them near the outside
    P = np.concatenate(pts)
    return P[(P[:, 1] > zb * 0.85) & (P[:, 1] < H - min(0.3, 0.06 * H))], L


def grow(rng, H, pts, starts, step, reach, wild, up):
    """Space colonisation (Runions 2007): every point draws its nearest branch end, reached points go."""
    N, par = [np.array(s[0], float) for s in starts], [s[1] for s in starts]
    pts = pts.copy()
    for _ in range(160):
        if not len(pts):
            break
        A = np.array(N)
        d = np.linalg.norm(pts[:, None] - A[None], axis=2)
        near = d.argmin(1)
        dist = d[np.arange(len(pts)), near]
        ok = dist < reach
        if not ok.any():
            reach *= 1.4
            if reach > 40:
                break
            continue
        fresh = []
        for i in np.unique(near[ok]):
            g = norm(pts[ok & (near == i)] - A[i]).sum(0)
            g = norm(g) + rng.normal(0, wild * 0.35, 3) + UP * up
            back = norm(A[i] - A[par[i]]) if par[i] >= 0 else UP
            g = norm(norm(g) + back * 0.35)
            q = A[i] + g * step
            if np.linalg.norm(A - q, axis=1).min() > step * 0.35:
                fresh.append((q, i))
        if not fresh:
            pts = pts[dist > dist.min() + 1e-6]
            continue
        for q, i in fresh:
            N.append(q)
            par.append(int(i))
        F = np.array([q for q, _ in fresh])
        pts = pts[np.linalg.norm(pts[:, None] - F[None], axis=2).min(1) > step * 1.25]
    return np.array(N), np.array(par)


def broadleaf(name, rng, wood, green):
    sp, H, W, bare, r1, cards, size, x = V[name]
    pts, lobes = crown_points(rng, H, W, bare, x["lobes"], x.get("slim"), int(cards * (1.9 if not x.get("airy") else 1.5)))
    cards, size = int(cards * FINER), size / FINER ** 0.5
    step = 0.42 if H > 13 else 0.34 if H > 4 else 0.075 * H + 0.04
    starts, stems = [], x.get("stems", 1)
    for s in range(stems):
        a = 2 * np.pi * s / stems + rng.uniform(-0.4, 0.4)
        off = np.array([math.cos(a), 0, math.sin(a)]) * (0.0 if stems == 1 else 0.28 if H > 4 else 0.10)
        lean = np.array([math.cos(a), 0, math.sin(a)]) * (rng.uniform(0.0, 0.05) if stems == 1 else rng.uniform(0.12, 0.24))
        top = bare * H + (0.18 if not x.get("slim") else 0.55) * H * (1 - bare)
        n = max(int(top / step), 3)
        w1, w2 = rng.uniform(0, 6, 2)
        for i in range(n + 1):
            y = top * i / n
            sway = np.array([math.sin(y * 0.55 + w1), 0, math.sin(y * 0.45 + w2)]) * 0.035 * min(y, 4.0) * (0.6 + x.get("wild", 0.2))
            starts.append((off + lean * y + sway + UP * y, -1 if i == 0 else len(starts) - 1))
    # branches may leave the trunk only inside the crown
    N, par = grow(rng, H, pts, starts, step, reach=W * 0.55, wild=x.get("wild", 0.25), up=x.get("up", 0.1))
    n = len(N)
    kids = [[] for _ in range(n)]
    for i in range(n):
        if par[i] >= 0:
            kids[par[i]].append(i)
    r = np.zeros(n)
    e = 2.35
    for i in range(n - 1, -1, -1):                            # a parent always comes before its children
        r[i] = (sum(r[k] ** e for k in kids[i]) ** (1 / e)) if kids[i] else 0.010
    roots = [i for i in range(n) if par[i] < 0]
    r = 0.010 + (r - 0.010) * (r1 - 0.010) / max(max(r[i] for i in roots) - 0.010, 1e-6)
    foot = np.exp(-N[:, 1] / 0.45) * 0.55                   # the foot of the trunk spreads
    trunk = np.zeros(n, bool)
    trunk[: len(starts)] = True
    r = np.where(trunk, r * (1 + foot), r)
    # lines from the root: the thickest child goes on
    chains = []
    todo = [(i, None) for i in roots]
    while todo:
        i, frm = todo.pop()
        line = [frm] if frm is not None else []
        while True:
            line.append(i)
            ks = sorted(kids[i], key=lambda q: -r[q])
            if not ks:
                break
            for q in ks[1:]:
                todo.append((q, i))
            i = ks[0]
        P, rr = N[line].copy(), r[line].copy()
        if frm is not None:
            rr[0] = min(rr[1] * 1.15, r[frm] * 0.9)
        if rr.max() < 0.022 and len(line) < 7:
            continue
        if len(P) > 4:
            Q = P.copy()
            Q[1:-1] = (P[:-2] + 2 * P[1:-1] + P[2:]) / 4
            P = Q
        thin = rr[min(1, len(rr) - 1)]
        if thin < 0.05 and len(P) > 4:                        # fewer rings on thin wood
            keep = np.unique(np.r_[0, 1, np.arange(3, len(P) - 1, 2), len(P) - 1])
            P, rr = P[keep], rr[keep]
        chains.append((P, rr, thin, rng.random()))
    order = np.argsort([-c[2] for c in chains])
    chains = [(chains[j][0], chains[j][1], 0.0 if chains[j][2] > 0.13 else 0.10 + 0.88 * q / len(chains), chains[j][3]) for q, j in enumerate(order)]
    chains[0] = (np.vstack([chains[0][0][0] - UP * 0.5, chains[0][0]]), np.r_[chains[0][1][0], chains[0][1]], 0.0, 0.0)
    tubes(wood[0], chains, rng, 1.1, wood[1])
    # leafy branches on the thin wood
    thin = np.nonzero((r < 0.030) & (N[:, 1] > bare * H * 0.8) & (par >= 0))[0]
    tips = np.array([i for i in thin if not kids[i]], int)
    more = np.array([i for i in thin if kids[i]], int)
    rng.shuffle(more)
    pick = np.concatenate([tips, more])
    if len(pick) < cards:
        pick = np.concatenate([pick, rng.choice(pick, cards - len(pick))])
    elif len(tips) > cards:
        pick = rng.permutation(tips)
    pick = pick[:cards]
    mid = np.array([0, bare * H + H * (1 - bare) * 0.45, 0])
    half = np.array([W / 2, H * (1 - bare) * 0.55, W / 2])
    ranks = rng.permutation((np.arange(cards) + 0.5) / cards)
    hang = x.get("hang", 0.18)
    for j, i in enumerate(pick):
        d = norm(N[i] - N[par[i]])
        out = norm((N[i] - mid) / half)
        end = not kids[i]
        a = norm(d * (0.9 if end else 0.4) + out * 0.55 + rng.normal(0, 0.45, 3) - UP * hang * (0.5 + rng.random()))
        face = norm(UP * 0.75 + out * 0.5 + rng.normal(0, 0.60, 3))
        deep = np.clip(np.linalg.norm((N[i] - mid) / half), 0, 1.1)
        light = np.clip(0.26 + 0.74 * deep ** 2.0 + 0.14 * out[1], 0.22, 1.0) * rng.uniform(0.80, 1.0)
        # unequal sprays round the twig and not all from its end: equal ones on one point made every bough a ball
        L = size * rng.uniform(0.62, 1.38)
        at = N[i] + rng.normal(0, 0.30, 3) * size * (0.5 if end else 1.0) + (N[par[i]] - N[i]) * rng.random()
        card(green, at - a * 0.12 * L, a, face, L, int(rng.integers(4)), ranks[j], (light,) * 3, norm(out + UP * 0.25),
             bend=rng.uniform(0.05, 0.28) + 0.2 * hang, sway=0.35 + 0.65 * min(N[i][1] / 20, 1))
    return n


# ---------------------------------------------------------------- conifers
def conifer(name, rng, wood, green):
    sp, H, W, bare, r1, cards, size, _ = V[name]
    larch = sp == "larch"
    cards, size = int(cards * 3.3), size * 0.72
    n = int(H / 0.5)
    y = np.linspace(-0.5, H * 0.985, n)
    w1, w2 = rng.uniform(0, 6, 2)
    lean = 0.10 if not larch else 0.22
    axis = np.column_stack([np.sin(y * 0.18 + w1) * lean * np.clip(y / H, 0, 1), y, np.sin(y * 0.15 + w2) * lean * np.clip(y / H, 0, 1)])
    r = r1 * (1 - np.clip(y / H, 0, 1)) ** 0.85 + 0.012
    r = r * (1 + 0.45 * np.exp(-np.maximum(y, 0) / 0.4))
    chains = [(axis, r, 0.0, 0.0)]
    zb = bare * H
    spots = []
    yy = zb + 0.3
    i = 0
    while yy < H * 0.975:
        q = (yy - zb) / (H - zb)
        gap = (0.62 if not larch else 0.70) * (1 - 0.55 * q)
        ring = 6 if not larch else 5
        for k in range(ring):
            a = 2 * np.pi * k / ring + 2.4 * i + rng.uniform(-0.3, 0.3)
            shape = (1 - q) ** (0.80 if not larch else 0.70) * min(1.0, 0.55 + q * 6)
            L = W / 2 * shape * rng.uniform(0.74, 1.08) + 0.25
            spots.append((yy + rng.uniform(-0.12, 0.12) * gap, a, L, q))
        yy += gap
        i += 1
    # dead stubs under the crown of a tree of the closed wood
    for k in range(int(zb / 0.45)):
        yk = rng.uniform(1.5, max(zb, 1.6))
        a = rng.uniform(0, 6.28)
        d = np.array([math.cos(a), rng.uniform(-0.25, 0.1), math.sin(a)])
        o = np.array([np.interp(yk, y, axis[:, 0]), yk, np.interp(yk, y, axis[:, 2])])
        if zb > 2:
            chains.append((np.array([o, o + d * rng.uniform(0.3, 1.1)]), np.array([0.02, 0.006]), 0.30 + 0.6 * rng.random(), 0.0))
    todo = []
    for yk, a, L, q in spots:
        o = np.array([np.interp(yk, y, axis[:, 0]), yk, np.interp(yk, y, axis[:, 2])])
        h = np.array([math.cos(a), 0, math.sin(a)])
        s = np.linspace(0, 1, 5)
        # lower boughs hang and turn up at their end, the upper ones rise
        rise = (0.55 * q - 0.30) if not larch else (0.35 * q - 0.12)
        P = o + h * (L * s)[:, None] + UP * (L * (rise * s - 0.16 * np.sin(np.pi * s) + (0.10 if not larch else 0.16) * s ** 3))[:, None]
        rr = np.linspace(0.010 + 0.012 * L, 0.006, 5)
        if L > 0.7:
            chains.append((P[[0, 2, 4]], rr[[0, 2, 4]], 0.12 + 0.75 * rng.random(), 0.0))
        m = max(1, int(round(L / (0.62 * size))))
        for c in range(m):
            f = 1 - (c + 0.55) / m if m > 1 else 0.25
            todo.append((P, f, h, L, q, c))
    rng.shuffle(todo)
    first = [t for t in todo if t[5] == 0]
    rest = [t for t in todo if t[5]]
    todo = (first + rest)
    while len(todo) < cards:
        todo.append(todo[int(rng.integers(len(todo)))])
    todo = todo[:max(cards, len(first))]
    ranks = rng.permutation((np.arange(len(todo)) + 0.5) / len(todo))
    for (P, f, h, L, q, c), rank in zip(todo, ranks):
        g = f * 4
        j = min(int(g), 3)
        p = P[j] + (P[j + 1] - P[j]) * (g - j)
        d = norm(P[j + 1] - P[j])
        side = np.cross(h, UP)
        a = norm(d + side * (rng.normal(0, 0.42)) - UP * (0.10 if not larch else 0.20) * rng.random())
        face = norm(UP + side * rng.normal(0, 0.55) + h * 0.25)
        ln = min(size, max(0.55 * size, L * 0.75 + 0.2)) * rng.uniform(0.85, 1.12)
        deep = np.clip(f + 0.12, 0, 1)
        light = (0.30 + 0.70 * deep ** 1.5) * rng.uniform(0.82, 1.0)
        card(green, p - a * 0.20 * ln, a, face, ln, int(rng.integers(4)), rank, (light,) * 3, norm(h * 0.8 + UP * (0.45 + 0.4 * q)),
             bend=rng.uniform(0.05, 0.22), soft=0.40, sway=0.15 + 0.5 * p[1] / 26)
    # the leader
    for k in range(3):
        a = 2.1 * k
        card(green, axis[-1] - UP * size * 0.55, UP + 0.05 * rng.normal(size=3), np.array([math.cos(a), 0, math.sin(a)]), size * 0.75, k, 0.02 * k, (1, 1, 1),
             norm(np.array([math.cos(a), 0.6, math.sin(a)])), bend=0.02, soft=0.5, sway=0.6)
    tubes(wood[0], chains, rng, 1.1, wood[1])
    return len(spots)


def cypress(name, rng, wood, green):
    """The narrow cypress: steep boughs close to the trunk, each a flame of its own, so that the outline is not a turned one."""
    _, H, W, bare, r1, cards, size, x = V[name]
    cards, size = int(cards * 3.0), size * 0.62
    zb = bare * H
    n = int(H / 0.4)
    y = np.linspace(-0.5, H * 0.97, n)
    w1, w2 = rng.uniform(0, 6, 2)
    bow = lambda h: np.stack([np.sin(h * 0.35 + w1) * 0.05 * h / H, h * 0, np.sin(h * 0.28 + w2) * 0.05 * h / H], -1)
    axis = bow(y) + UP * y[:, None]
    r = (r1 * (1 - np.clip(y / H, 0, 1)) ** 0.9 + 0.01) * (1 + 0.5 * np.exp(-np.maximum(y, 0) / 0.3))
    chains = [(axis, r, 0.0, 0.0)]

    def reach(q):                                             # widest at a third of the crown, a point at the top
        return W / 2 * np.clip(q / 0.10 + 0.45, 0, 1) * np.clip(1 - np.clip((q - 0.30) / 0.72, 0, 1) ** 1.7, 0.02, 1)

    flames = []
    for k in range(x["lobes"] * 3):                           # (angle, foot, top, how far out)
        f = rng.uniform(0.0, 0.62) if k >= x["lobes"] else 0.0
        flames.append((2.39996 * k + rng.uniform(-0.3, 0.3), f, min(f + rng.uniform(0.28, 0.55), 0.98), rng.uniform(0.82, 1.14)))
    for a, f, t, k in flames[::2]:
        s = np.linspace(0, 1, 5)
        h = zb + (H - zb) * (f + (t - f) * 0.7 * s)
        d = np.array([math.cos(a), 0, math.sin(a)])
        P = bow(h) + UP * h[:, None] + d * (reach((h - zb) / (H - zb)) * 0.62 * np.minimum(s * 2.2, 1))[:, None]
        chains.append((P, np.linspace(0.028, 0.006, 5), 0.15 + 0.7 * rng.random(), 0.0))
    ranks = rng.permutation((np.arange(cards) + 0.5) / cards)
    for i in range(cards):
        q = (i + rng.random()) / cards
        q = 1 - (1 - q) ** 0.80                               # as many on every metre of the skin, and a full tip
        a = rng.uniform(0, 2 * np.pi)
        out = 0.0
        for fa, f, t, k in flames:                            # the outline of the flame that stands out the most here
            if f - 0.04 < q < t:
                u = (q - f) / (t - f)
                da = (a - fa + np.pi) % (2 * np.pi) - np.pi
                out = max(out, k * math.exp(-(da / 0.62) ** 2) * min(1, 0.72 + 1.2 * u) * (1 - u ** 4))
        R = float(reach(q)) * max(out, 0.66)
        deep = 0.50 + 0.50 * rng.random() ** 0.55
        d = np.array([math.cos(a), 0, math.sin(a)])
        h = zb + (H - zb) * q
        L = size * rng.uniform(0.70, 1.25) * (1 - 0.35 * q)
        lean = rng.uniform(0.05, 0.42)
        side = np.cross(UP, d)
        al = norm(UP + d * lean + side * rng.normal(0, 0.22))
        p = bow(np.array([h]))[0] + UP * h + d * R * deep - al * 0.55 * L
        p[1] = max(p[1], 0.10)
        face = norm(d + side * rng.normal(0, 0.55) + UP * 0.15)
        light = (0.34 + 0.66 * ((deep - 0.5) * 2) ** 1.4 * (0.70 + 0.30 * min(R / max(float(reach(q)), 1e-3), 1))) * rng.uniform(0.80, 1.0)
        card(green, p, al, face, L, int(rng.integers(4)), ranks[i], (light,) * 3, norm(d + UP * 0.12 + side * rng.normal(0, 0.2)),
             bend=rng.uniform(-0.04, 0.14), soft=0.60, sway=0.15 + 0.6 * h / 20)
    for k in range(4):                                        # the tip
        a = 1.57 * k
        card(green, axis[-1] - UP * size * 0.60, UP + 0.06 * rng.normal(size=3), np.array([math.cos(a), 0, math.sin(a)]), size * 0.72, k, 0.02 * k, (1, 1, 1),
             norm(np.array([math.cos(a), 0.4, math.sin(a)])), bend=0.02, soft=0.6, sway=0.6)
    tubes(wood[0], chains, rng, 0.8, wood[1])
    return len(flames)


def palm(name, rng, wood, green):
    _, H, W, _, r1, cards, size, _ = V[name]
    top = H - 1.0
    y = np.linspace(-0.4, top, 14)
    w = rng.uniform(0, 6)
    P = np.column_stack([0.12 * np.sin(y * 0.5 + w), y, 0.12 * np.sin(y * 0.42 + 1.7 * w)])
    r = r1 * (0.80 + 0.28 * np.clip(y / top, 0, 1)) * (1 + 0.35 * np.exp(-np.maximum(y, 0) / 0.25))
    r[-1] *= 0.6
    tubes(wood[0], [(P, r, 0.0, 0.0)], rng, 0.55, wood[1])
    dead = int(cards * 0.24)
    for i in range(cards):
        a = 2.39996 * i + rng.uniform(-0.15, 0.15)
        h = np.array([math.cos(a), 0, math.sin(a)])
        if i < dead:                                          # last year's leaves hang against the trunk
            e = rng.uniform(-1.35, -1.0)
            foot = P[-1] - UP * rng.uniform(0.15, 0.55)
        else:
            t = (i - dead) / (cards - dead)
            e = -0.75 + 2.1 * t + rng.normal(0, 0.08)
            foot = P[-1] - UP * 0.25 * (1 - t)
        al = h * math.cos(e) + UP * math.sin(e)
        face = norm(UP * math.cos(e) - h * math.sin(e) + np.cross(h, UP) * rng.normal(0, 0.35))
        light = 0.62 + 0.38 * (i / cards)
        L = size * rng.uniform(0.9, 1.08) * (0.85 if i < dead else 1)
        n0 = green.count
        card(green, foot, al, face, L, 3 if i < dead else int(rng.integers(3)), 0.0, (light,) * 3, norm(h * 0.7 + UP * 0.7),
             bend=rng.uniform(0.12, 0.34), soft=0.35, sway=0.9)
        # a fan is as wide at its foot as higher up: the whole cell
        q = green.p[-1]
        green.uv[-1] = np.array([((c % 2 + 0.5 + k) / 2, 1 - (c // 2 + s) / 2) for s in ROWS for k in (-0.5, 0.5)
                                 for c in (int(3 if i < dead else (green.uv[-1][0][0] * 2 // 1) + 2 * ((1 - green.uv[-1][2][1]) * 2 // 1)),)])
        sd = norm(q[3] - q[2])
        for row in range(3):
            m = (q[2 * row] + q[2 * row + 1]) / 2
            q[2 * row], q[2 * row + 1] = m - sd * 0.5 * L, m + sd * 0.5 * L
        assert green.count == n0 + 6
    return cards


def write(path, name, wood, green, extra):
    blob, head = bytearray(), {"name": name, "species": V[name][0], "height": V[name][1], "width": V[name][2], **extra, "parts": {}}
    for part, o in (("wood", wood[0]), ("wood_far", wood[1]), ("green", green), ("green_far", green.far or green)):
        arr = {"pos": np.concatenate(o.p), "normal": np.concatenate(o.n), "tangent": np.concatenate(o.t), "uv": np.concatenate(o.uv),
               "color": np.concatenate(o.c), "anchor": np.concatenate(o.a), "index": np.concatenate(o.i)}
        h = {"verts": len(arr["pos"]), "indices": len(arr["index"])}
        for k, a in arr.items():
            h[k] = len(blob)
            blob.extend(np.ascontiguousarray(a).astype("<i4" if k == "index" else "<f4").tobytes())
        head["parts"][part] = h
    j = json.dumps(head).encode()
    j += b" " * (-len(j) % 4)
    with open(path, "wb") as f:
        f.write(len(j).to_bytes(4, "little") + j + bytes(blob))
    return head


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:]
    os.makedirs(a[0], exist_ok=True)
    for name in a[1:] or V:
        rng = np.random.default_rng(sum((i + 1) * ord(c) for i, c in enumerate(name)))
        wood, green = (Out(), Out()), Out()
        if V[name][0] != "palm":                              # its fans are laid out anew after card()
            green.far = Out()
        f = {"spruce": conifer, "larch": conifer, "palm": palm, "cypress": cypress}.get(V[name][0], broadleaf)
        k = f(name, rng, wood, green)
        P = np.concatenate(wood[0].p + green.p)
        h = write(os.path.join(a[0], name + ".tree"), name, wood, green, {"top": float(P[:, 1].max()), "reach": float(np.abs(P[:, [0, 2]]).max())})
        print(f"{name}: {k} nodes, wood {h['parts']['wood']['indices'] // 3} and leaves {h['parts']['green']['indices'] // 3} triangles, "
              f"top {h['top']:.1f} m, reach {h['reach']:.1f} m")
