"""What the parts of the lake front of Ascona share (ascona_ovest, ascona_centro, ascona_est, ascona_riva; 2026-12-26).

On top of the facade kit of Lugano (facciate.py, lugano_riva.py): a plain house front from a few numbers, the side walls of
a house along the outline of the survey's own wall, open loggias with their railing, striped awnings, wisteria, flags. The
fronts are pushed over the walls of the level as in Lugano: the shells and the roofs of the survey stay.
"""
import numpy as np
from shapely.geometry import Polygon
from PIL import Image, ImageDraw
import case_kit as kit
import facciate as fc
import lugano_riva as lr
from facciate import DEPTH, PLASTER, arch, rect
from lugano_riva import METAL

WHITE, GRANITE = (238, 236, 230), (190, 188, 182)
LEAF, WISTERIA = (74, 116, 52), (150, 124, 190)


def striped_awning(f, u, z, w, out, a, b, drop=0.7, step=0.45):
    """A sun blind in stripes of two colours."""
    n = max(2, int(round(w / step)))
    for i in range(n):
        f.awning(u - w / 2 + (i + 0.5) * w / n, z, w / n, out, a if i % 2 else b, drop)


def vine(f, pts, r=0.45, step=0.6, seed=3, flowers=0.0, v=DEPTH + 0.2):
    """A climbing plant along the points (u, z) of the front; flowers: the share of its tufts in wisteria blue."""
    rng = np.random.default_rng(seed)
    P = np.asarray(pts, float)
    for a, b in zip(P[:-1], P[1:]):
        n = max(1, int(np.hypot(*(b - a)) / step))
        for i in range(n):
            u, z = a + (b - a) * (i + rng.random() * 0.8) / n
            q = r * rng.uniform(0.7, 1.25)
            col = WISTERIA if rng.random() < flowers else tuple(int(c * rng.uniform(0.85, 1.15)) for c in LEAF)
            f.d.blob("mp_kit_leaf", f.d.F.W(u, v + rng.uniform(-0.1, 0.25), z), (q, q, q * 0.8), col, rng, k=5)


def rail(f, u, z, w, v=DEPTH - 0.05, h=0.95):
    """A railing across an opening."""
    n = max(1, int(round(w / 1.2)))
    for i in range(n):
        f.sheet((u - w / 2 + i * w / n, v), (u - w / 2 + (i + 1) * w / n, v), z, z + h, f.A.cells["ringhiera"])


def loggias(f, z0, z1, axes, w, h, up, col, shape=arch, cell="loggia", mat=PLASTER, frame=None):
    """A storey of open arches (or square openings) with their railings."""
    us = [f.x(s) for s in axes]
    hs = [shape(u, z0 + up, w, h) for u in us]
    f.wall(z0, z1, col, mat, [(o, cell) for o in hs])
    for u, o in zip(us, hs):
        rail(f, u, z0 + up, w)
        if frame:
            f.surround(o, frame, 0.12, 0.05, sill=0)


def side(name, a, b, prof, z0, col, wins=(), corner=None, shut=None, trim=WHITE, cell="f_media", quoins=None, band=None):
    """The side of a house from a to b (the outside on the left) under the outline prof [(m from a, z)] of the wall the
    level has there. wins: (share from the viewer's left, sill, width, height). corner: "a" or "b", the end where the front stands,
    which this wall then reaches."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    L0 = float(np.hypot(*(b - a)))
    t = (b - a) / L0
    off = DEPTH if corner == "a" else 0.0
    if corner:
        a, b = (a - t * DEPTH, b) if corner == "a" else (a, b + t * DEPTH)
    top = max(z for _, z in prof)

    def draw(f):
        P = [(u + off, z - 0.12) for u, z in prof]
        P[0], P[-1] = (0.0, P[0][1]), (f.L, P[-1][1])
        poly = Polygon([(0.0, z0), (f.L, z0), *P[::-1]]).buffer(0)
        c = kit.tint(col, kit.PLASTER_MEAN)
        holes = [rect(f.x(s), z, w, h) for s, z, w, h in wins]
        body = poly
        for h in holes:
            body = body.difference(h)
        f.plate(f.m, PLASTER, body, DEPTH, c)
        f.rim(f.m, PLASTER, poly.exterior.coords, 0.0, DEPTH, c, inward=False)
        for h in holes:
            f.rim(f.m, PLASTER, h.exterior.coords, fc.GLASS, DEPTH, c, inward=True)
            f.pane(h, cell)
            f.surround(h, trim, 0.13, 0.05, sill=0.08)
            if shut:
                f.shutters(h, shut)
        if quoins:
            f.quoins(z0 + 2.5, min(z for _, z in prof) - 0.4, quoins, ((0.0, 1),) if corner == "a" else ((f.L, -1),))
    return fc.building(name, a, b, z0, top, draw)


def flag(f, u, z, cell, h=1.5, w=2.1):
    """A flag on a pole leaning out of the wall."""
    W = f.d.F.W
    f.d.tube(METAL, [W(u, DEPTH, z), W(u, DEPTH + 1.8, z + 1.9)], 0.035, (226, 226, 222), k=5)
    P = [W(u, DEPTH + 0.5, z - 0.9), W(u, DEPTH + 1.5, z - 0.4), W(u, DEPTH + 1.75, z + 1.75), W(u, DEPTH + 0.75, z + 0.75)]
    f.d.quad("mp_kit_cloth", P, (*f.d.F.T, 0), f.A.uv(cell), (255, 255, 255))


def shutters_closed(w, h, col):
    im = Image.new("RGBA", (w, h), col + (255,))
    im.paste(fc.louvre(w // 2, h, col), (0, 0))
    im.paste(fc.louvre(w - w // 2, h, col), (w // 2, 0))
    return im


def railing(w=240, h=190, col=(40, 42, 44)):
    """A plain railing of bars, for the many small balconies of the piazza."""
    im = Image.new("RGBA", (w, h), col + (0,))
    d = ImageDraw.Draw(im)
    c = col + (255,)
    d.rectangle([0, 0, w, 10], fill=c)
    d.rectangle([0, h - 14, w, h - 4], fill=c)
    for x in range(0, w, 24):
        d.rectangle([x, 0, x + 6, h], fill=c)
    return im


def flag_picture(kind):
    im = Image.new("RGBA", (140, 140), (206, 30, 38, 255))
    d = ImageDraw.Draw(im)
    if kind == "svizzera":
        d.rectangle([56, 28, 84, 112], fill=(255, 255, 255))
        d.rectangle([28, 56, 112, 84], fill=(255, 255, 255))
    elif kind == "ticino":
        d.rectangle([70, 0, 140, 140], fill=(34, 82, 160))
    return im


def cells(A, rng):
    """The windows, shutters and openings of the piazza."""
    A.put("f_media", fc.window(120, 230, rng, frame=(232, 230, 224), bars=2))
    A.put("f_scura", fc.window(120, 230, rng, frame=(92, 66, 48), bars=2, sky=60))
    A.put("f_piccola", fc.window(110, 120, rng, frame=(230, 228, 220), bars=2, curtain=False))
    A.put("vetrina", lr.boutique(300, 330, rng, (70, 66, 60)))
    A.put("sala", sala(300, 300, rng))
    A.put("porta", fc.panel_door(200, 340, (74, 50, 38)))
    A.put("scura", lr.dark(220, 330, rng))
    A.put("loggia", loggia_picture(rng))
    A.put("ferro", railing())
    A.put("ringhiera", railing())
    for k, col in SHUTTERS.items():
        A.put(k, fc.louvre(60, 230, col))
        A.put(k + "_chiusa", shutters_closed(120, 230, col))
    A.put("svizzera", flag_picture("svizzera"))
    A.put("ticino", flag_picture("ticino"))


SHUTTERS = {"p_bianca": (228, 228, 222), "p_verde": (26, 92, 66), "p_turchese": (50, 158, 152), "p_bordeaux": (128, 44, 42),
            "p_marrone": (92, 58, 44), "p_grigia": (136, 142, 152)}


def loggia_picture(rng, w=240, h=300):
    """The back of an open loggia: warm shade, a french window."""
    im = Image.new("RGBA", (w, h), (120, 108, 94, 255))
    d = ImageDraw.Draw(im)
    for y in range(h):
        k = 0.55 + 0.45 * y / h
        d.line([(0, y), (w, y)], fill=(int(196 * k), int(182 * k), int(160 * k)))
    im.paste(kit.glass(92, 210, rng, base=(46, 54, 62), sky=54), (74, 86))
    d.rectangle([72, 84, 168, 299], outline=(226, 222, 212), width=6)
    d.rectangle([117, 84, 123, 299], fill=(226, 222, 212))
    d.rectangle([0, h - 6, w, h], fill=(120, 104, 90))
    return im


def sala(w, h, rng):
    """The open front of a restaurant: a dark room with lamps, bottles, tables."""
    im = Image.new("RGBA", (w, h), (52, 42, 34, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, w, 26], fill=(94, 72, 50))
    d.rectangle([w * 0.55, 60, w * 0.95, 160], fill=(122, 84, 52))
    for r in (84, 112, 140):
        for x in range(int(w * 0.57), int(w * 0.93), 11):
            d.rectangle([x, r - 16, x + 6, r], fill=tuple(int(v) for v in rng.integers(60, 210, 3)))
    for x in range(30, w, 70):
        d.line([(x, 26), (x, 62)], fill=(20, 18, 16), width=2)
        d.ellipse([x - 9, 58, x + 9, 76], fill=(255, 224, 150))
    for x in range(14, w, 62):
        d.rectangle([x, 226, x + 44, 236], fill=(226, 220, 206))
        d.rectangle([x + 20, 236, x + 25, 296], fill=(30, 26, 24))
        d.rectangle([x - 8, 204, x - 2, 296], fill=(70, 46, 32))
    for x in (0, w // 2 - 3, w - 6):
        d.rectangle([x, 0, x + 6, h], fill=(62, 52, 44))
    return im


def textures(seed, pictures):
    rng = np.random.default_rng(seed)
    return fc.files(rng), lr.atlas(rng, cells, pictures)
