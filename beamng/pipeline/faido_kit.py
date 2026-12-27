"""What the hand-made places of Faido share (2026-12-27, michi: "vai falli tutti", number 6 of the second list; step "faido"): the
village's frame and survey data for airolo_kit, the textures of its log walls and cobbles, small pieces.

The village: u = level x + 6300 (east), v = level y - 53950 (north), z absolute. The parish church has a frame of its own along its
nave (faido_chiese.py).
"""
import airolo_kit as ak
import airolo_portale as ap
import bng
import gottardo_kit as gk
import numpy as np
import shapely
from biasca_kit import CORSI, corsi
from biasca_kit import Casa as _Casa
from config import LEVEL_NAME
from PIL import Image, ImageFilter

FAIDO = ak.Paese((-6300.0, 53950.0), "faido_case.json")
uv = FAIDO.uv
LEGNO = "mp_kit_legno"                      # squared logs, dark with age
ACCIOTTOLATO = "mp_kit_ciottoli"            # the cobbles of the square and of the church's terrace
gk.MEAN[LEGNO] = (150.0, 122.0, 98.0)
gk.TILE[LEGNO] = 3.0
gk.MEAN[ACCIOTTOLATO] = (168.0, 162.0, 152.0)
gk.TILE[ACCIOTTOLATO] = 2.4
GNEISS = (168, 162, 150)


def tronchi(rng, n=1024):
    """3 m of a log wall: 15 squared logs, each with its own shade, long grain, dark joints, a few knots and cracks."""
    im = np.empty((n, n, 3), np.float32)
    k = 15
    grain = np.asarray(Image.fromarray((rng.random((n // 2, n // 64)) * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC), np.float32) - 128
    fine = np.asarray(Image.fromarray((rng.random((n, n // 24)) * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC), np.float32) - 128
    for i in range(k):
        y0, y1 = i * n // k, (i + 1) * n // k
        base = np.array([150, 122, 98.0]) * rng.uniform(0.84, 1.14) + np.array([rng.normal(0, 5), 0, -rng.normal(0, 4)])
        im[y0:y1] = base
        t = np.linspace(-1, 1, y1 - y0)[:, None, None]
        im[y0:y1] *= 1.05 - 0.2 * np.abs(t) ** 3
        im[y1 - 6:y1] *= 0.32
        im[y0:y0 + 2] *= 0.7
        for _ in range(3):                                        # cracks along the grain
            x, w, y = int(rng.integers(0, n)), int(rng.integers(90, 330)), int(rng.integers(y0 + 10, y1 - 14))
            im[y:y + 2, np.arange(x, x + w) % n] *= 0.55
    im *= (1 + grain * 0.0016 + fine * 0.0012)[..., None]
    im += np.array(gk.MEAN[LEGNO]) - im.reshape(-1, 3).mean(0)
    return Image.fromarray(np.clip(im, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6))


def ciottoli(rng, n=768):
    """2.4 m of granite setts in rows, sand in the joints."""
    im = np.full((n, n, 3), (118, 112, 102), np.float32)
    k = 24
    for i in range(k):
        y0, y1 = i * n // k, (i + 1) * n // k
        off = int(rng.integers(0, n))
        for j in range(k - 2):
            x0, x1 = j * n // (k - 2), (j + 1) * n // (k - 2)
            im[y0 + 3:y1 - 1, (np.arange(x0 + 2, x1 - 2) + off) % n] = np.array([174, 168, 158]) + rng.normal(0, 13) + np.array([rng.normal(0, 4), 0, rng.normal(0, 4)])
    im += rng.normal(0, 6, (n, n))[..., None]
    im += np.array(gk.MEAN[ACCIOTTOLATO]) - im.reshape(-1, 3).mean(0)
    return Image.fromarray(np.clip(im, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8))


def materials(group, rel):
    t = lambda k: f"/levels/{LEVEL_NAME}/{rel}/t_{group}_{k}.png"
    return ap.materials(group, rel) + [
        bng.material(f"mp_{group}_{k}", color_map=t(k), roughness=0.9, vert_color=True, ground_type="ASPHALT") for k in ("corsi", "legno", "ciottoli")]


class Casa(_Casa):
    """A building of Faido. With a Frame of its own F the ground is asked there."""
    V = FAIDO
    F = FAIDO.frame
    ZLO, ZHI = 690.0, 770.0


def drape(m, geom, g, col, mat=ACCIOTTOLATO, up=0.04, step=1.5, kerb=None):
    """A paving over the ground: the plan polygon geom in squares of `step`, `up` over the height g(u, v); kerb: the colour of
    the stone round it."""
    x0, y0, x1, y1 = geom.bounds
    T, c = gk.TILE[mat], gk.hue(mat, col)
    for x in np.arange(x0, x1, step):
        for y in np.arange(y0, y1, step):
            q = shapely.box(x, y, x + step, y + step).intersection(geom)
            for p in getattr(q, "geoms", [q]):
                if p.geom_type != "Polygon" or p.area < 1e-3:
                    continue
                for t in shapely.constrained_delaunay_triangles(p).geoms:
                    P = np.array(t.exterior.coords)[:3]
                    m.tri(mat, [m.F.W(*a, g(*a) + up) for a in P], (0, 0, 1), [a / T for a in P], c)
    if kerb:
        for p in getattr(geom, "geoms", [geom]):
            R = np.array(shapely.segmentize(shapely.geometry.polygon.orient(p).exterior, step).coords)
            for a, b in zip(R[:-1], R[1:]):
                e = (b - a) / max(np.hypot(*(b - a)), 1e-9)
                nn = np.array([e[1], -e[0]])
                i, j = a - nn * 0.22, b - nn * 0.22
                h = up + 0.05
                za, zb = g(*a) + h, g(*b) + h
                k = gk.hue(gk.SMOOTH, kerb)
                m.face(gk.SMOOTH, (*a, za - 0.35), (*b, zb - 0.35), (*b, zb), (*a, za), (*nn, 0), k, 2.0)
                m.face(gk.SMOOTH, (*a, za), (*b, zb), (*j, zb), (*i, za), (0, 0, 1), k, 2.0)


def loft(m, mat, rings, col, n=14):
    """A body through ellipses [(u, v, z, ru, rv)] from bottom to top."""
    t = np.linspace(0, 2 * np.pi, n + 1)
    P = [np.array([(u + a * np.cos(q), v + b * np.sin(q), z) for q in t]) for u, v, z, a, b in rings]
    for A, B in zip(P[:-1], P[1:]):
        c = (A.mean(0) + B.mean(0)) / 2
        for i in range(n):
            q = [A[i], A[i + 1], B[i + 1], B[i]]
            w = np.mean(q, 0) - c
            m.quad(mat, [m.F.W(*p) for p in q], np.array([*m.F.W(w[0], w[1], 0)[:2], 0]) - np.array([*m.F.W(0, 0, 0)[:2], 0]) + (0, 0, 0.05), [(0, 0), (.1, 0), (.1, .1), (0, .1)], col)
    top = P[-1]
    for i in range(n):
        m.tri(mat, [m.F.W(*top[i]), m.F.W(*top[i + 1]), m.F.W(*top[:-1].mean(0))], (0, 0, 1), [(0, 0), (.1, 0), (0, .1)], col)


__all__ = ["ACCIOTTOLATO", "CORSI", "Casa", "FAIDO", "GNEISS", "LEGNO", "ciottoli", "corsi", "drape", "loft", "materials", "tronchi", "uv"]
