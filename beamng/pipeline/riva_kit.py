"""What the hand-made places of Riva San Vitale share (2026-12-27, michi: "vai falli tutti", number 15 of the second list; step
"riva"): the village's frame and survey data for airolo_kit, the textures of its rubble walls and paving, bodies of revolution.

The village: u = level x - 8060 (east), v = level y + 9460 (north), z absolute. The baptistery and the two churches have frames of
their own along their axes (riva_battistero.py, riva_chiese.py).
"""
import math

import airolo_kit as ak
import airolo_portale as ap
import bng
import gottardo_kit as gk
import numpy as np
import shapely
from biasca_kit import CORSI, corsi
from biasca_kit import Casa as _Casa
from breno import Frame
from config import LEVEL_NAME
from faido_kit import ACCIOTTOLATO, ciottoli, drape
from PIL import Image, ImageDraw, ImageFilter

RIVA = ak.Paese((8060.0, -9460.0), "riva_case.json")
uv = RIVA.uv
PIETRA = "mp_kit_pietra"                    # limestone rubble, the walls of the baptistery and the church
LASTRE = "mp_kit_lastre"                    # large irregular slabs of gneiss, the paving round the baptistery
gk.MEAN[PIETRA] = (190.0, 182.0, 168.0)
gk.TILE[PIETRA] = 3.0
gk.MEAN[LASTRE] = (150.0, 150.0, 146.0)
gk.TILE[LASTRE] = 4.0
SASSI = "mp_kit_sassi"                      # river pebbles with moss between them, the yard before the baptistery
gk.MEAN[SASSI] = (132.0, 134.0, 112.0)
gk.TILE[SASSI] = 2.0
TOP = 0.115                                 # m over the ground: the asphalt of a zone lies 0.04 to 0.09 over it, its worn patches up to 0.10
GNEISS = (164, 162, 156)


def pave(m, geom, g, col, mat, up=TOP, step=1.5):
    """A paving over the level's asphalt, closed at its edge down to the ground."""
    drape(m, geom, g, col, mat, up=up, step=step)
    for p in getattr(geom, "geoms", [geom]):
        for r in (p.exterior, *p.interiors) if p.geom_type == "Polygon" else ():
            R = np.array(shapely.segmentize(r, step).coords)
            for a, b in zip(R[:-1], R[1:]):
                e = b - a
                n = np.array([e[1], -e[0]]) * (1 if r.is_ccw else -1)
                m.face(gk.SMOOTH, (*a, g(*a) - 0.1), (*b, g(*b) - 0.1), (*b, g(*b) + up), (*a, g(*a) + up), (*n, 0), gk.hue(gk.SMOOTH, (150, 150, 146)), 2.0)


def tegole(col):
    """The colour to ask of the level's roof tiles for tiles that look like col: their picture is paler than gottardo_kit.MEAN has it."""
    return tuple(c * a / b for c, a, b in zip(col, gk.MEAN[ak.TILES], (187.0, 176.0, 167.0)))


COPPI = tegole((160, 130, 108))             # the old hand-made tiles of nearly every roof


def pietra(rng, n=1024):
    """3 m of rubble in rough courses: limestone of 8 to 20 cm, now and then a brick or a dark stone, broad pale mortar."""
    im = np.empty((n, n, 3), np.float32)
    im[:] = (196, 188, 174)
    px = n / 3.0
    tones = np.array([(202, 196, 184), (188, 182, 172), (210, 202, 184), (172, 166, 156), (194, 178, 150), (170, 128, 102), (132, 126, 118)], np.float32)
    share = (0.27, 0.22, 0.18, 0.14, 0.1, 0.05, 0.04)
    pic = Image.new("RGB", (n, n), (198, 190, 176))
    d = ImageDraw.Draw(pic)
    y = 0
    while y < n:
        h = int(rng.uniform(0.075, 0.19) * px)
        h = n - y if n - y - h < 0.07 * px else h
        x, off = 0, int(rng.integers(0, n))
        while x < n:
            w = int(h * rng.uniform(0.9, 2.7))
            w = n - x if n - x - w < 0.09 * px else w
            c = tones[rng.choice(len(tones), p=share)] + rng.normal(0, 7)
            j = rng.uniform(1.5, 6, 4)
            k = rng.uniform(0.12, 0.34, 4) * min(h, w)
            x0, y0, x1, y1 = x + off + j[0], y + j[1], x + off + w - j[2], y + h - j[3]
            P = [(x0 + k[0], y0), (x1 - k[1], y0 + rng.uniform(0, 3)), (x1, y0 + k[1]), (x1 - rng.uniform(0, 4), y1 - k[2]), (x1 - k[2], y1), (x0 + k[3], y1 - rng.uniform(0, 3)),
                 (x0, y1 - k[3]), (x0 + rng.uniform(0, 4), y0 + k[0])]
            for s in (0, -n):                                     # the picture repeats
                q = [(a + s, b) for a, b in P]
                d.polygon([(a + 2, b + 4) for a, b in q], fill=tuple(int(v * 0.62) for v in c))
                d.polygon(q, fill=tuple(int(np.clip(v, 0, 255)) for v in c))
            x += w
        y += h
    im = np.asarray(pic, np.float32)
    lo = np.asarray(Image.fromarray((rng.random((9, 9)) * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC), np.float32) - 128
    im = im + (lo * 0.14 + rng.normal(0, 6, (n, n)))[..., None]
    im += np.array(gk.MEAN[PIETRA]) - im.reshape(-1, 3).mean(0)
    return Image.fromarray(np.clip(im, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8))


def cells(rng, n, k):
    """k x k irregular cells on a picture of n px that repeats: (cell of every second pixel, how far it is from the joint, cells)."""
    P = np.array([((i + 0.5 + rng.uniform(-0.36, 0.36)) * n / k, (j + 0.5 + rng.uniform(-0.36, 0.36)) * n / k) for i in range(k) for j in range(k)])
    Q = np.concatenate([P + (a * n, b * n) for a in (-1, 0, 1) for b in (-1, 0, 1)])
    y, x = np.mgrid[0:n:2, 0:n:2].astype(np.float32)
    best, second, who = np.full(x.shape, 1e9, np.float32), np.full(x.shape, 1e9, np.float32), np.zeros(x.shape, int)
    for i, (a, b) in enumerate(Q):
        e = np.hypot(x - a, y - b)
        near = e < best
        second = np.where(near, best, np.minimum(second, e))
        who, best = np.where(near, i % len(P), who), np.where(near, e, best)
    return who, second - best, len(P)


def sassi(rng, n=1024):
    """2 m of pebbles, 6 to 10 cm, half sunk in moss."""
    who, edge, k = cells(rng, n, 24)
    tones = np.array([(158, 154, 142), (142, 140, 130), (170, 162, 146), (124, 124, 118)], np.float32)
    im = (tones[rng.integers(0, 4, k)] + rng.normal(0, 8, (k, 1)))[who] * (0.8 + 0.28 * np.clip(edge / 26.0, 0, 1))[..., None]
    lo = np.asarray(Image.fromarray((rng.random((7, 7)) * 255).astype(np.uint8)).resize(who.shape, Image.BICUBIC), np.float32) / 255
    im = np.where((edge < 5 + 13 * lo)[..., None], np.array((96, 108, 62), np.float32) + rng.normal(0, 13, who.shape)[..., None], im)
    im += np.array(gk.MEAN[SASSI]) - im.reshape(-1, 3).mean(0)
    return Image.fromarray(np.clip(im, 0, 255).astype(np.uint8)).resize((n, n), Image.BILINEAR)


def lastre(rng, n=1024):
    """4 m of a paving of irregular slabs, 0.4 to 0.9 m, with thin dark joints."""
    who, edge, k = cells(rng, n, 6)
    shade = np.array([(152, 152, 148)] * k, np.float32) + rng.normal(0, 9, (k, 1)) + rng.normal(0, 3, (k, 3))
    im = shade[who]
    im[edge < 5] = (92, 94, 84)
    im = np.asarray(Image.fromarray(np.clip(im, 0, 255).astype(np.uint8)).resize((n, n), Image.BILINEAR), np.float32)
    im = im + rng.normal(0, 6, (n, n))[..., None]
    im += np.array(gk.MEAN[LASTRE]) - im.reshape(-1, 3).mean(0)
    return Image.fromarray(np.clip(im, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.7))


def siepe(rng, n=512):
    """1.6 m of a clipped laurel hedge: leaves over darkness."""
    im = Image.new("RGB", (n, n), (26, 34, 20))
    d = ImageDraw.Draw(im)
    for k in range(2600):
        x, y, a = rng.uniform(0, n), rng.uniform(0, n), rng.uniform(0, math.pi)
        r, w = rng.uniform(9, 19), rng.uniform(4, 8)
        t = 0.45 + 0.75 * k / 2600 * rng.uniform(0.6, 1.0)
        c = tuple(int(v * t) for v in (92, 122, 62))
        e, f = np.array([math.cos(a), math.sin(a)]) * r, np.array([-math.sin(a), math.cos(a)]) * w
        for sx in (0, -n, n):
            for sy in (0, -n, n):
                q = np.array([x + sx, y + sy])
                if -20 < q[0] < n + 20 and -20 < q[1] < n + 20:
                    d.polygon([tuple(p) for p in (q + e, q + f, q - e, q - f)], fill=c)
    return im


def materials(group, rel):
    t = lambda k: f"/levels/{LEVEL_NAME}/{rel}/t_{group}_{k}.png"
    return ap.materials(group, rel) + [
        bng.material(f"mp_{group}_{k}", color_map=t(k), roughness=0.9, vert_color=True, ground_type="ASPHALT") for k in ("corsi", "pietra", "lastre", "ciottoli", "sassi", "siepe")]


class Casa(_Casa):
    """A building of Riva. With a Frame of its own F the ground is asked there."""
    V = RIVA
    F = RIVA.frame
    ZLO, ZHI = 262.0, 335.0


def frame(o, deg):
    """The frame at the level point o, its u axis turned by deg from the east."""
    a = math.radians(deg)
    return Frame(o, (o[0] + math.cos(a), o[1] + math.sin(a)))


def ngon(c, r, k=8, turn=22.5):
    """The corners of a regular outline, r the distance of its sides from the centre."""
    t = np.radians(turn + np.arange(k) * 360.0 / k)
    q = r / math.cos(math.pi / k)
    return [(c[0] + q * math.cos(a), c[1] + q * math.sin(a)) for a in t]


def turned(m, mat, c, rings, col, k=8, turn=22.5, tile=None):
    """A body with k sides round the plan point c through the rings [(r, z)], from the foot to the top; col: one colour or one each."""
    T = tile or gk.TILE.get(mat, 4.0)
    cols = col if isinstance(col, list) else [col] * (len(rings) - 1)
    c = np.asarray(c, float)
    for (r0, z0), (r1, z1), cl in zip(rings[:-1], rings[1:], cols):
        A, B = ngon(c, max(r0, 0.01), k, turn), ngon(c, max(r1, 0.01), k, turn)
        for i in range(k):
            p, q, r, s = A[i], A[(i + 1) % k], B[(i + 1) % k], B[i]
            o = np.array(p) + q - 2 * c if r0 >= r1 else np.array(r) + s - 2 * c
            o = o / max(np.hypot(*o), 1e-6)
            m.face(mat, (*p, z0), (*q, z0), (*r, z1), (*s, z1), (*(o * (z1 - z0)), r0 - r1), gk.hue(mat, cl), T)


__all__ = ["ACCIOTTOLATO", "COPPI", "CORSI", "Casa", "GNEISS", "LASTRE", "PIETRA", "RIVA", "ciottoli", "corsi", "drape", "frame", "lastre", "materials", "ngon", "pietra", "siepe", "tegole", "turned", "uv"]
