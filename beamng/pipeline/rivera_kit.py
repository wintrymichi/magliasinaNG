"""What the hand-made places of Rivera share (2026-12-26, michi: "vai tutti", number 12 of the list: the water park and
the lower station of the Monte Tamaro gondola; steps "rivera" and "tamaro_linea"): smooth surfaces with a normal at every
corner (the membrane domes, the slides), their materials.

One frame for everything: u = level x - 3760 (east), v = level y - 15030 (north), z absolute.
"""
import math

import bng
import gottardo_kit as gk
import numpy as np
from breno import Frame
from config import LEVEL_NAME
from gottardo_case import Casa as _Casa
from PIL import Image, ImageFilter

ORIGIN = (3760.0, 15030.0)
FRAME = Frame(ORIGIN, (ORIGIN[0] + 1.0, ORIGIN[1]))
TELA, TUBO, LAMIERA, ACQUA, VETRO, LEGNO = "mp_kit_tela", "mp_kit_tubo", "mp_kit_lamiera", "mp_kit_acqua", "mp_kit_vetro", "mp_kit_legno"
WHITE = (255, 255, 255)
STEEL = (188, 192, 194)


def uv(*pts):
    """Level points as points of the frame."""
    return [(p[0] - ORIGIN[0], p[1] - ORIGIN[1]) for p in pts]


class Casa(_Casa):
    F = FRAME
    ZLO, ZHI = 466.0, 505.0

    def build(self, A, g):
        self.g = lambda u, v: g(u + ORIGIN[0], v + ORIGIN[1])
        self.A = A
        self.draw(self.m, self.d, A)


class Cosa(Casa):
    """A piece that stands free: nothing of the level is cut."""

    def outline(self):
        import shapely
        return shapely.Point(*self.AT).buffer(0.05)

    def prop_outline(self):
        return self.outline()


# ------------------------------------------------------------------ smooth surfaces
def soft(m, mat, P, N, UV, col, both=False):
    """A grid of points P (i, j, 3) of the frame with their normals N and texture places UV (i, j, 2), drawn smooth.
    col: one colour, or one a point (i, j, 3)."""
    P, N, UV = (np.asarray(a, float) for a in (P, N, UV))
    C = np.broadcast_to(np.asarray(col, float), P.shape) / 255.0
    C = np.concatenate([C, np.ones(P.shape[:2] + (1,))], -1)
    F = m.F
    W = F.W(P[..., 0], P[..., 1], P[..., 2])
    Nw = N[..., :1] * np.array([*F.T, 0.0]) + N[..., 1:2] * np.array([*F.N, 0.0]) + N[..., 2:] * np.array([0.0, 0.0, 1.0])
    Nw = Nw / np.maximum(np.linalg.norm(Nw, axis=-1, keepdims=True), 1e-9)
    q = lambda a: np.stack([a[:-1, :-1], a[1:, :-1], a[1:, 1:], a[:-1, 1:]], 2).reshape(-1, 4, a.shape[-1])
    T = lambda a: q(a)[:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3, a.shape[-1])
    p, n, t, c = T(W), T(Nw), T(UV), T(C)
    x = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    keep = np.linalg.norm(x, axis=1) > 1e-6
    p, n, t, c, x = p[keep], n[keep], t[keep], c[keep], x[keep]
    back = (x * n.sum(1)).sum(1) < 0
    for a in (p, n, t, c):
        a[back] = a[back][:, [0, 2, 1]]
    d = m.parts.setdefault(mat, ([], [], [], []))
    for a, b in zip(d, (p, n, t, c)):
        a.extend(b)
    if both:
        for a, b in zip(d, (p, -n, t, c)):
            a.extend(b[:, [0, 2, 1]])


def curve(pts, step=0.9):
    """A smooth line (Catmull-Rom) through the points, about `step` m between its points."""
    P = np.asarray(pts, float)
    Q = np.concatenate([[2 * P[0] - P[1]], P, [2 * P[-1] - P[-2]]])
    out = []
    for i in range(1, len(Q) - 2):
        a, b, c, d = Q[i - 1:i + 3]
        n = max(1, round(np.linalg.norm(c - b) / step))
        t = np.arange(n)[:, None] / n
        out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    return np.concatenate(out + [P[-1:]])


def frames(P):
    """At every point of a line: its direction, a level vector across it (to its left) and the one that is up from both."""
    t = np.gradient(P, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    s = np.c_[-t[:, 1], t[:, 0], np.zeros(len(t))]
    s[np.linalg.norm(s, axis=1) < 1e-6] = (1.0, 0.0, 0.0)          # an upright one: a chimney
    s /= np.maximum(np.linalg.norm(s, axis=1, keepdims=True), 1e-6)
    return t, s, np.cross(t, s)


def pipe(m, P, r, col, k=10, mat=TUBO, a0=0.0, a1=2 * math.pi, both=False, tile=2.5):
    """A tube along the line P, r: one radius or one a point; a0..a1: only a part of its round (0 = left, pi/2 = up)."""
    P = np.asarray(P, float)
    r = np.broadcast_to(np.asarray(r, float), (len(P),))
    _, s, u = frames(P)
    a = np.linspace(a0, a1, k + 1)
    N = np.cos(a)[None, :, None] * s[:, None] + np.sin(a)[None, :, None] * u[:, None]
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    UV = np.stack(np.broadcast_arrays((a / (2 * math.pi) * 2)[None], (L / tile)[:, None]), -1)
    soft(m, mat, P[:, None] + r[:, None, None] * N, N, UV, col, both)
    return P


def torus(m, c, n, R, r, col, k=18, q=6, mat=TUBO):
    """A ring of radius R round the point c, its axis n."""
    n = np.asarray(n, float) / np.linalg.norm(n)
    e = np.cross(n, (0, 0, 1.0) if abs(n[2]) < 0.9 else (1.0, 0, 0))
    e /= np.linalg.norm(e)
    f = np.cross(n, e)
    a, b = np.linspace(0, 2 * math.pi, k + 1), np.linspace(0, 2 * math.pi, q + 1)
    o = np.cos(a)[:, None] * e + np.sin(a)[:, None] * f
    N = np.cos(b)[None, :, None] * o[:, None] + np.sin(b)[None, :, None] * n
    P = np.asarray(c, float) + R * o[:, None] + r * N
    soft(m, mat, P, N, np.zeros(P.shape[:2] + (2,)) + 0.4, col)


def strut(m, a, b, r=0.05, col=STEEL, k=5, mat=gk.METAL):
    """A round bar between two points of the frame."""
    m.tube(mat, [m.F.W(*a), m.F.W(*b)], r, col, k)


# ------------------------------------------------------------------ textures
def _noise(rng, n, k, amp):
    q = Image.fromarray((rng.random((k, k)) * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC)
    return (np.asarray(q, np.float32) / 255 - 0.5) * 2 * amp


def tela(rng, n=512):
    """One panel of the membrane: its two welded seams at the sides, the cloth paler in the middle, cross welds."""
    x = np.linspace(-1, 1, n)
    im = np.repeat((248 - 16 * np.abs(x) ** 5)[None], n, 0).astype(np.float32)
    im[:, :7] = im[:, -7:] = 200
    im[:, 7:10] = im[:, -10:-7] = 226
    im[: 3] -= 12
    im += _noise(rng, n, 7, 1.5) + rng.normal(0, 1.2, (n, n))
    return Image.fromarray(np.clip(np.stack([im - 1, im, im + 1], -1), 0, 255).astype(np.uint8))


def tubo(rng, n=512):
    """The glass fibre of the slides: a flange every tile, the joint of the two half shells, streaks of the rain."""
    im = np.full((n, n), 236.0, np.float32) + _noise(rng, n, 9, 9)
    im += np.repeat(_noise(rng, n, 60, 5)[:1], n, 0)
    im[:, :6] -= 34
    im[:16] = 176
    im[16:22] = 120
    im[22:30] -= 18
    return Image.fromarray(np.clip(np.repeat(im[..., None], 3, -1), 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.7))


def lamiera(rng, n=512):
    """2 m of a profiled sheet, its ribs upright: ten waves, a shade of its own for each sheet of 1 m."""
    x = np.arange(n) / n * 10 % 1
    g = np.interp(x, (0, 0.1, 0.2, 0.5, 0.6, 0.72, 1), (222, 236, 240, 236, 176, 150, 222))
    im = np.repeat(g[None], n, 0).astype(np.float32)
    im[:, : n // 2] -= 6
    im += _noise(rng, n, 6, 7) + np.repeat(rng.normal(0, 3, n)[None], n, 0)
    return Image.fromarray(np.clip(np.repeat(im[..., None], 3, -1), 0, 255).astype(np.uint8))


def legno(rng, n=512):
    """2.4 m of a deck: sixteen boards, each with its own shade."""
    im = np.zeros((n, n), np.float32)
    w = n // 16
    for i in range(16):
        im[i * w:(i + 1) * w] = 1 + rng.normal(0, 0.06)
        im[i * w:i * w + 3] *= 0.45
    im *= 1 + np.repeat(rng.normal(0, 0.05, (n, 1)), n, 1) + _noise(rng, n, 10, 0.05)
    return Image.fromarray(np.clip(im[..., None] * np.array([132, 104, 86]), 0, 255).astype(np.uint8))


def files(rng):
    return {"legno": legno(rng), "tela": tela(rng), "tubo": tubo(rng), "lamiera": lamiera(rng)}


def materials(group, rel):
    t = lambda k: f"/levels/{LEVEL_NAME}/{rel}/t_{group}_{k}.png"
    n = lambda k: f"mp_{group}_{k}"
    return gk.materials(group, rel) + [
        bng.material(n("tela"), color_map=t("tela"), roughness=0.62, vert_color=True, ground_type="PLASTIC"),
        bng.material(n("tubo"), color_map=t("tubo"), roughness=0.32, vert_color=True, ground_type="PLASTIC"),
        bng.material(n("lamiera"), color_map=t("lamiera"), roughness=0.7, vert_color=True, ground_type="METAL"),
        bng.material(n("legno"), color_map=t("legno"), roughness=0.8, vert_color=True, ground_type="WOOD"),
        bng.material(n("acqua"), color_map=t("white"), roughness=0.06, vert_color=True, ground_type="WATER"),
        bng.material(n("vetro"), color_map=t("white"), roughness=0.08, vert_color=True, ground_type="GLASS"),
    ]
