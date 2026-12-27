"""What the hand-made places of Alpe Foppa on Monte Tamaro share (2026-12-27, michi: "vai falli tutti", number 9 of the second
list; step "foppa"): slabs of masonry between two planes with openings cut through, the same bent round a cylinder, voussoirs,
the split porphyry of Botta's church and its paving.

Frames, all right-handed, z absolute: CHIESA has its origin in the middle of the church's cylinder, u along the walkway towards
the valley, v to its left; ALBERGO the restaurant's south-west corner; STAZIONE the hill side of the gondola's hall. All three
were fitted to the survey (0.5 m), not to the orthophoto, where everything above the ground leans.
"""
import math

import bng
import generoso_kit as gg
import gottardo_kit as gk
import numpy as np
import rivera_kit as rv
import shapely
import stazioni_kit as sk
from breno import Frame
from config import LEVEL_NAME
from gottardo_case import Casa as _Casa
from gottardo_kit import METAL, SMOOTH, hue
from PIL import Image, ImageFilter
from shapely.geometry import Polygon, box
from stazioni_kit import Side

PORFIDO, LASTRE, LAMIERA = "mp_kit_porfido", "mp_kit_lastre", "mp_kit_lamiera"
WOOD, CONCRETE, GLASS, GRAVEL = gg.WOOD, gg.CONCRETE, gg.GLASS, gg.GRAVEL
gk.MEAN.update({PORFIDO: (150.0, 129.0, 118.0), LASTRE: (152.0, 143.0, 134.0), LAMIERA: (214.0, 214.0, 214.0)})
gk.TILE.update({PORFIDO: 3.0, LASTRE: 4.0, LAMIERA: 2.0})
STONE, FLOOR = gk.MEAN[PORFIDO], gk.MEAN[LASTRE]             # the textures as they are
COPING, VOUSSOIR, IRON = (146, 130, 116), (150, 130, 120), (44, 46, 50)


CHIESA = Frame((1668.685, 14053.681), (1668.685 + math.cos(math.radians(60.427)), 14053.681 + math.sin(math.radians(60.427))))
ALBERGO = Frame((1590.3, 13985.4), (1608.0, 14016.5))
STAZIONE = Frame((1628.9, 13921.6), (1650.2, 13932.8))


class Casa(_Casa):
    """A building of the step in its own frame F; g(u, v) is the level's terrain under a frame point."""
    F = CHIESA
    FLOORS = ()                                          # [(polygon, z)]: paving that replaces the level's own
    SUNK = ()                                            # the same where the ground itself has to go under the floor
    ZLO, ZHI = 1515.0, 1547.0
    GROW = 1.1

    def outline(self):
        return shapely.unary_union([Polygon(p).buffer(self.GROW) for p in (self.P, *self.MORE)] + [Polygon(p) for p in self.OLD])

    def build(self, A, g):
        F = self.F
        self.g = lambda u, v: g(*F.W(u, v, 0)[:2])
        self.A = A
        self.draw(self.m, self.d, A)


class Cosa(Casa):
    """A piece that stands free: nothing of the level is cut."""
    AT = (0.0, 0.0)

    def outline(self):
        return shapely.Point(*self.AT).buffer(0.05)

    def prop_outline(self):
        return self.outline()


# ------------------------------------------------------------------ masonry
def _flip(geom):
    return shapely.affinity.scale(geom, -1.0, 1.0, origin=(0, 0))


def _edges(m, s, mat, geom, col, o0, o1, tile):
    """The edges of `geom` on the Side s; the courses of stone lie flat on the upright ones (Side.rims stands them on end)."""
    for poly in sk._polys(geom):
        poly = shapely.geometry.polygon.orient(poly)
        for ring in [poly.exterior, *poly.interiors]:
            X = np.array(ring.coords)
            for p, q in zip(X[:-1], X[1:]):
                e = q - p
                L = np.hypot(*e)
                if L < 1e-6:
                    continue
                W = [m.F.W(*s.P(*x, o)) for x, o in ((p, o0), (q, o0), (q, o1), (p, o1))]
                if abs(e[1]) > 0.98 * L:
                    U = [(o / tile, x[1] / tile) for x, o in ((p, o0), (q, o0), (q, o1), (p, o1))]
                else:
                    U = [(0, o0 / tile), (L / tile, o0 / tile), (L / tile, o1 / tile), (0, o1 / tile)]
                m.quad(mat, W, s._world(m, (e[1] / L, 0, -e[0] / L)), U, col)


def along(m, mat, geom, v0, v1, col, ends=True, sides="-+"):
    """A wall between the planes v0 < v1, its face `geom` in (u, z)."""
    c, T = hue(mat, col), gk.TILE.get(mat, 4.0)
    front, back = Side((0, v0), (1, v0)), Side((0, v1), (-1, v1))
    if "-" in sides:
        front.panel(m, mat, geom, c, 0.0, T)
    if "+" in sides:
        back.panel(m, mat, _flip(geom), c, 0.0, T)
    if ends:
        _edges(m, front, mat, geom, c, v0 - v1, 0.0, T)


def across(m, mat, geom, u0, u1, col, ends=True, sides="-+"):
    """A wall between the planes u0 < u1, its face `geom` in (v, z)."""
    c, T = hue(mat, col), gk.TILE.get(mat, 4.0)
    front, back = Side((u0, 0), (u0, -1)), Side((u1, 0), (u1, 1))
    if "-" in sides:
        front.panel(m, mat, _flip(geom), c, 0.0, T)
    if "+" in sides:
        back.panel(m, mat, geom, c, 0.0, T)
    if ends:
        _edges(m, back, mat, geom, c, u0 - u1, 0.0, T)


def voussoirs(d, s, c, R, a0, a1, width, n, o=0.03, rng=None, flip=False, back=0.0):
    """The stones round an arch on the Side s: centre c (s, z), inner radius R, from the angle a0 to a1 (rad, 0 = up)."""
    a = np.linspace(a0, a1, n + 1)
    g = 0.006 / max(R, 0.2)
    for i in range(n):
        k = 0.86 + 0.2 * (rng.random() if rng is not None else 0.5)
        w = width * (0.94 + 0.12 * (rng.random() if rng is not None else 0.5))
        P = [(c[0] + r * math.sin(t), c[1] + r * math.cos(t)) for r, t in ((R, a[i] + g), (R, a[i + 1] - g), (R + w, a[i + 1] - g), (R + w, a[i] + g))]
        geom = Polygon(P)
        s.plate(d, _flip(geom) if flip else geom, hue(SMOOTH, tuple(min(255, int(x * k)) for x in VOUSSOIR)), back, o, SMOOTH, 1.0)


# ------------------------------------------------------------------ round a cylinder
def _soft(m, mat, P, N, UV, col):
    """Triangles of frame points with a normal at every corner."""
    P, N = np.asarray(P, float), np.asarray(N, float)
    F = m.F
    W = F.W(P[..., 0], P[..., 1], P[..., 2])
    n = N[..., :1] * np.array([*F.T, 0.0]) + N[..., 1:2] * np.array([*F.N, 0.0]) + N[..., 2:] * np.array([0.0, 0.0, 1.0])
    D = m.parts.setdefault(mat, ([], [], [], []))
    C = np.repeat(np.asarray([[*col, 255]], float) / 255.0, 3, 0)
    for w, q, t in zip(W, n, np.asarray(UV, float)):
        x = np.cross(w[1] - w[0], w[2] - w[0])
        if np.linalg.norm(x) < 1e-7:
            continue
        k = [0, 1, 2] if x @ q.sum(0) > 0 else [0, 2, 1]
        for a, b in zip(D, (w[k], q[k], t[k], C)):
            a.append(b)


def bent(m, mat, geom, R, col, inward=False, c=(0.0, 0.0), step=4.0, flat=False):
    """The face `geom` (angle in degrees, z) of a cylinder of radius R round c."""
    T, h = gk.TILE.get(mat, 4.0), hue(mat, col)
    a0, _, a1, _ = geom.bounds
    P, N, UV = [], [], []
    for i in range(int(math.floor(a0 / step)), int(math.ceil(a1 / step))):
        for poly in sk._polys(geom.intersection(box(i * step, -1e5, (i + 1) * step, 1e5))):
            for t in shapely.constrained_delaunay_triangles(poly).geoms:
                X = np.array(t.exterior.coords)[:3]
                a = np.radians(X[:, 0])
                q = np.radians(np.full(3, (i + 0.5) * step)) if flat else a
                P.append(np.c_[c[0] + R * np.cos(a), c[1] + R * np.sin(a), X[:, 1]])
                N.append(np.c_[np.cos(q), np.sin(q), 0 * a] * (-1 if inward else 1))
                UV.append(np.c_[a * R / T, X[:, 1] / T])
    if P:
        _soft(m, mat, P, N, UV, h)


def bent_rims(m, mat, geom, R0, R1, col, c=(0.0, 0.0), step=4.0, holes_only=False, top=None):
    """The edges of `geom` (degrees, z) between the radii R0 < R1; top (material, colour): for the edges that look up."""
    P, N, UV = {}, {}, {}
    at = lambda a, z, r: (c[0] + r * math.cos(math.radians(a)), c[1] + r * math.sin(math.radians(a)), z)
    for poly in sk._polys(geom):
        poly = shapely.geometry.polygon.orient(poly)
        for ring in ([] if holes_only else [poly.exterior]) + list(poly.interiors):
            X = np.array(ring.coords)
            for p, q in zip(X[:-1], X[1:]):
                n = max(1, int(math.ceil(abs(q[0] - p[0]) / step)))
                for i in range(n):
                    a, b = p + (q - p) * i / n, p + (q - p) * (i + 1) / n
                    da, dz = math.radians(b[0] - a[0]) * R1, b[1] - a[1]
                    L = math.hypot(da, dz)
                    if L < 1e-6:
                        continue
                    t = math.radians((a[0] + b[0]) / 2)
                    nn = (dz / L * -math.sin(t), dz / L * math.cos(t), -da / L)
                    k = top if top and nn[2] > 0.3 else (mat, col)
                    T = gk.TILE.get(k[0], 4.0)
                    Q = [at(*a, R0), at(*b, R0), at(*b, R1), at(*a, R1)]
                    s0 = math.radians(a[0]) * R1 if abs(da) > abs(dz) else a[1]
                    U = [(s0 / T, R0 / T), ((s0 + L) / T, R0 / T), ((s0 + L) / T, R1 / T), (s0 / T, R1 / T)]
                    if abs(da) <= abs(dz):                         # an upright edge: its courses lie flat
                        U = [(R0 / T, a[1] / T), (R0 / T, b[1] / T), (R1 / T, b[1] / T), (R1 / T, a[1] / T)]
                    for j in ((0, 1, 2), (0, 2, 3)):
                        P.setdefault(k, []).append([Q[x] for x in j])
                        N.setdefault(k, []).append([nn] * 3)
                        UV.setdefault(k, []).append([U[x] for x in j])
    for (mt, cl) in P:
        _soft(m, mt, P[mt, cl], N[mt, cl], UV[mt, cl], hue(mt, cl))


# ------------------------------------------------------------------ textures
def _noise(rng, n, k, amp):
    q = np.asarray(Image.fromarray((rng.random((k, k)) * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC), np.float32)
    return (q / 255 - 0.5) * 2 * amp


REDS = np.array([(146, 116, 106), (152, 122, 110), (140, 110, 102), (158, 132, 118), (146, 130, 122), (154, 142, 131), (160, 134, 112), (136, 120, 115), (148, 120, 113)], float)


def porfido(rng, n=2048):
    """3 m of split porphyry: courses of 8 - 17 cm, long stones from red-brown to grey, light joints. Each stone's face is
    broken: brighter along its upper edge, darker at its foot."""
    H = []
    while sum(H) < n - 60:
        H.append(int(rng.choice([56, 64, 76, 88, 100, 116], p=[0.12, 0.2, 0.24, 0.2, 0.15, 0.09])))
    H[-1] += n - sum(H)
    im = np.empty((n, n, 3), np.float32)
    im[:] = (174, 164, 152)
    rough = _noise(rng, n, 170, 9) + _noise(rng, n, 420, 8)
    y = 0
    for h in H:
        x, off = 0, int(rng.integers(0, 200))
        while x < n:
            w = int(rng.integers(90, 330) * (0.8 + h / 200))
            w = n - x if n - x - w < 90 else w
            c = REDS[rng.integers(len(REDS))] + rng.normal(0, 7)
            j = int(rng.integers(2, 5))
            X = (np.arange(x + j, x + w - 2) + off) % n
            Y = np.arange(y + 3, y + h - 2)
            t = np.linspace(0, 1, len(Y))[:, None, None]
            tilt = np.linspace(-1, 1, len(X))[None, :, None] * rng.normal(0, 5)
            im[np.ix_(Y, X)] = c + 13 - 24 * t ** 1.6 + tilt
            im[np.ix_(Y[-3:], X)] *= 0.72                            # the shadow of the joint below
            x += w
        y += h
    im += rough[..., None] + rng.normal(0, 4, (n, n, 1)).astype(np.float32)
    im = Image.fromarray(np.clip(im, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8))
    return _to_mean(im, gk.MEAN[PORFIDO]).resize((1024, 1024), Image.LANCZOS)


def lastre(rng, n=1024):
    """4 m of the paving: bands of 20 - 37 cm of long slabs in grey, sand and pale red."""
    C = np.array([(156, 147, 137), (164, 154, 142), (146, 136, 128), (136, 127, 120), (154, 141, 131), (160, 152, 143)], float)
    im = np.full((n, n, 3), 120.0, np.float32)
    y = 0
    while y < n:
        h = int(rng.integers(52, 94))
        h = n - y if n - y - h < 52 else h
        x, off = 0, int(rng.integers(0, 200))
        while x < n:
            w = int(rng.integers(100, 260))
            w = n - x if n - x - w < 100 else w
            im[np.ix_(np.arange(y + 1, y + h - 1), (np.arange(x + 1, x + w - 1) + off) % n)] = C[rng.integers(len(C))] + rng.normal(0, 5)
            x += w
        y += h
    im += (_noise(rng, n, 90, 6) + _noise(rng, n, 14, 4))[..., None] + rng.normal(0, 3, (n, n, 1))
    return _to_mean(Image.fromarray(np.clip(im, 0, 255).astype(np.uint8)), gk.MEAN[LASTRE])


def _to_mean(im, mean):
    a = np.asarray(im, np.float32)
    return Image.fromarray(np.clip(a * (np.array(mean) / a.reshape(-1, 3).mean(0)), 0, 255).astype(np.uint8))


KEEP = ("doghe", "cemento", "sasso")


def files_of(A, rng, stone=True):
    out = gg.files_of(A, rng)
    for k in ("gneis", "conci", "opus", "muro", "scaglie"):
        out.pop(k, None)
    if stone:
        out.update(porfido=porfido(rng), lastre=lastre(rng))
    else:
        out["lamiera"] = rv.lamiera(rng)
    return out


def materials_of(stone=True):
    def materials(group, rel):
        t = lambda k: f"/levels/{LEVEL_NAME}/{rel}/t_{group}_{k}.png"
        drop = tuple(f"mp_{group}_{k}" for k in ("gneis", "conci", "opus", "muro", "scaglie"))
        out = [x for x in gg.materials(group, rel) if x["name"] not in drop]
        if stone:
            return out + [bng.material(f"mp_{group}_porfido", color_map=t("porfido"), roughness=0.9, vert_color=True, ground_type="ASPHALT"),
                          bng.material(f"mp_{group}_lastre", color_map=t("lastre"), roughness=0.85, vert_color=True, ground_type="ASPHALT")]
        return out + [bng.material(f"mp_{group}_lamiera", color_map=t("lamiera"), roughness=0.7, vert_color=True, ground_type="METAL")]
    return materials


__all__ = ["METAL", "SMOOTH", "Polygon", "Side", "box", "hue"]
