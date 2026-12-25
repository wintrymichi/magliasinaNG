"""The pieces shared by the technical school of Locarno and the buildings round it, modelled by hand (cpt_locarno.py).

Every building has a frame of its own along its walls: u along the short side, v along the long one, z absolute.
Outlines and heights come from the elevation survey (swissALTI3D / swissSURFACE3D, 0.5 m), not from the map outlines,
which stand up to 2.5 m off the tall buildings here (they were drawn on the leaning roofs of an aerial photo).
"""
import math

import cadenazzo_kit as k
import case_kit as ck
import numpy as np
import shapely
from case_kit import PLASTER, Frame
from PIL import Image, ImageDraw, ImageFilter
from shapely.geometry import Polygon, box
from stazioni_kit import METAL, Side, pl

BASE = (-6600.0, 19000.0)          # what the survey was read in: level = BASE + (x, y)


def frame(o, a):
    """The frame with its origin at o and u towards a (both counted from BASE)."""
    return Frame((BASE[0] + o[0], BASE[1] + o[1]), (BASE[0] + a[0], BASE[1] + a[1]))


def edificio(name, F, P, zlo, zhi, draw, cut=2.6, prop=3.0):
    """The class case_kit.run_step wants: the outline P in the frame F, the old pieces within `cut` m of it cut away
    between zlo and zhi, draw(m, d, A, z) with z(u, v) the terrain."""
    class E:
        ZLO, ZHI = zlo, zhi

        def outline(self):
            return Polygon(P).buffer(cut, join_style="mitre")

        def prop_outline(self):
            return Polygon(P).buffer(prop, join_style="mitre")

        def build(self, A, g):
            draw(self.m, self.d, A, lambda u, v: g(*self.F.W(u, v, 0)[:2]))
    E.F = F
    E.PLAN = P
    E.__name__ = name
    return E


def level_outline(E):
    """The outline of a building in level coordinates."""
    return Polygon([tuple(E.F.W(u, v, 0)[:2]) for u, v in E.PLAN])


# ------------------------------------------------------------------ facades
def wall(m, s, z0, z1, col, holes, reveal=0.22, s0=0.0, s1=None, mat=PLASTER, reveal_col=None):
    """The wall of the side s with the holes (boxes) cut out and their reveals, nothing in them."""
    s1 = s.L if s1 is None else s1
    g = box(s0, z0, s1, z1)
    c = pl(col) if mat == PLASTER else col
    if holes:
        g = g.difference(shapely.union_all(holes))
    s.panel(m, mat, g, c)
    for h in holes:
        r = (pl(reveal_col) if mat == PLASTER else reveal_col) if reveal_col else c
        s.rims(m, mat, box(*h.buffer(1.0).bounds).difference(h), r, -reveal, 0.0, holes_only=True)


def panes(m, A, s, h, cells, n, o=-0.22, rows=1):
    """The hole h filled with n x rows pictures side by side (`cells`: names, taken in turn; or f(i, j))."""
    s0, z0, s1, z1 = h.bounds
    w, t = (s1 - s0) / n, (z1 - z0) / rows
    for j in range(rows):
        for i in range(n):
            c = cells(i, j) if callable(cells) else cells[(i + j * 3) % len(cells)]
            s.fill(m, A, c, box(s0 + i * w, z0 + j * t, s0 + (i + 1) * w, z0 + (j + 1) * t), o)


def bars(d, s, h, n, rows=1, col=(196, 199, 202), w=0.07, o0=-0.22, o1=-0.1, edge=True):
    """The metal grid before the panes of the hole h."""
    s0, z0, s1, z1 = h.bounds
    for i in range(0 if edge else 1, n + 1 if edge else n):
        x = s0 + (s1 - s0) * i / n
        a, b = max(s0, x - w / 2), min(s1, x + w / 2)
        s.box(d, a, b, z0, z1, col, o1, o0, METAL)
    for j in range(0 if edge else 1, rows + 1 if edge else rows):
        z = z0 + (z1 - z0) * j / rows
        s.box(d, s0, s1, max(z0, z - w / 2), min(z1, z + w / 2), col, o1 + 0.005, o0, METAL)


def coping(m, P, z, h, inside, out, col, soffit=True):
    """A flat band round a roof: its top at z + h, `inside` wide within the walls, `out` beyond them."""
    p = Polygon(P)
    o = p.buffer(out, join_style="mitre")
    i = p.buffer(-inside, join_style="mitre")
    ring = o.difference(i)
    c = pl(col)
    m.ring(PLASTER, np.array(o.exterior.coords)[:-1], z, z + h, c, 4.0)
    m.ring(PLASTER, np.array(i.exterior.coords)[:-1], z - 0.6, z + h, c, 4.0, inward=True)
    for zz, up, g in ((z + h, True, ring),) + (((z, False, o.difference(p)),) if soffit and out > 0 else ()):
        for t in shapely.constrained_delaunay_triangles(g).geoms:
            q = np.array(t.exterior.coords)[:3]
            m.tri(PLASTER, [m.F.W(a, b, zz) for a, b in q], (0, 0, 1 if up else -1), [(a / 4, b / 4) for a, b in q], c)


def slab(m, P, z, h, mat, col, tile=1.0):
    """A paved slab with its sides."""
    m.prism(mat, k.ccw(P), z - h, z, col, tile)


def slant(m, mat, Q, col, tile=1.0, up=1):
    """A flat piece through frame points (u, v, z), facing up (or down)."""
    W = [np.asarray(m.F.W(*q), float) for q in Q]
    n = np.cross(W[1] - W[0], W[2] - W[0])
    n = n if n[2] * up > 0 else -n
    a = (W[1] - W[0]) / max(np.linalg.norm(W[1] - W[0]), 1e-9)
    b = np.cross(n / np.linalg.norm(n), a)
    for j in range(1, len(W) - 1):
        T = [W[0], W[j], W[j + 1]]
        m.tri(mat, T, n, [(float((t - W[0]) @ a) / tile, float((t - W[0]) @ b) / tile) for t in T], col)


def skylight(m, d, u, v, z, w=1.1, L=1.1, h=0.4):
    m.box(METAL, u - w / 2, u + w / 2, v - L / 2, v + L / 2, z, z + h, (206, 208, 208), skip=("-z",))
    d.box(METAL, u - w / 2 + 0.1, u + w / 2 - 0.1, v - L / 2 + 0.1, v + L / 2 - 0.1, z + h, z + h + 0.03, (150, 164, 174), skip=("-z",))


# ------------------------------------------------------------------ pictures
def grain(w, h, rng, col, sd=5, blur=1.2):
    """A slightly uneven surface of a colour."""
    a = rng.normal(0, sd * (1 + blur), (h, w)).astype(np.float32)
    a = np.asarray(Image.fromarray(np.clip(a + 128, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(blur)), np.float32) - 128
    return Image.fromarray(np.clip(a[..., None] + np.array(col, np.float32), 0, 255).astype(np.uint8)).convert("RGBA")


def concrete(w, h, rng, col=(150, 145, 136), board=14):
    """Exposed concrete off board forms, with run marks from the top."""
    im = grain(w, h, rng, col, 7, 1.6)
    a = np.asarray(im)[..., :3].astype(np.float32)
    for x in range(0, w, board):
        a[:, x:x + board] += rng.normal(0, 4)
        a[:, x:x + 1] -= 13
    for _ in range(w // 16):
        x, n, t = int(rng.integers(0, w - 4)), int(rng.integers(h // 5, h)), int(rng.integers(2, 7))
        a[:n, x:x + t] -= np.linspace(15, 0, n)[:, None, None]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")


def interno(d, size, rng):
    """A lit school room behind the glass: ceiling lamps, a darker floor zone, people-high furniture."""
    w, h = size
    d.rectangle([0, 0, w, int(h * 0.1)], fill=(122, 128, 130))
    for x in range(int(rng.integers(4, 20)), w, 64):
        d.rectangle([x, int(h * 0.06), x + 40, int(h * 0.08)], fill=(226, 228, 220))
    y = int(h * 0.74)
    x = int(rng.integers(0, 20))
    while x < w:
        q = int(rng.integers(14, 38))
        d.rectangle([x, y + int(rng.integers(-8, 8)), x + q, h], fill=tuple(int(c) for c in np.array([72, 74, 72]) + rng.integers(-14, 12) + rng.integers(-3, 4, 3)))
        x += q + int(rng.integers(6, 30))


def vetro(w, h, rng, frame=(188, 192, 196), base=(46, 58, 66), sky=52, mull=2, trans=0.0, inside=None):
    return ck.curtain_cell(w, h, rng, frame=frame, mull=mull, trans=trans or None, base=base, sky=sky, inside=inside)


def nastro(w, h, rng, blind=0.0, frame=(182, 186, 190)):
    """A pane of a strip window: two leaves, an outside blind of slats let down by `blind`."""
    return k.finestra(w, h, rng, frame=frame, leaves=2, blind=blind, blind_col=(206, 208, 208), base=(48, 58, 66), sky=58, bar=5)


def portone(w, h, col, rows=5, glass=1, rng=None):
    """A sectional door, one row of it glazed."""
    im = Image.new("RGBA", (w, h), (*col, 255))
    d = ImageDraw.Draw(im)
    dk = tuple(int(c * 0.72) for c in col)
    for j in range(rows):
        y0, y1 = h * j // rows, h * (j + 1) // rows
        if glass and j in ((1,) if glass == 1 else tuple(range(1, 1 + glass))):
            g = ck.glass(w - 24, y1 - y0 - 14, rng, base=(44, 52, 58), sky=40)
            im.paste(g, (12, y0 + 7))
            for i in range(1, 4):
                d.rectangle([12 + (w - 24) * i // 4 - 3, y0 + 5, 12 + (w - 24) * i // 4 + 3, y1 - 5], fill=(*col, 255))
        d.line([(0, y1), (w, y1)], fill=dk, width=3)
    d.rectangle([0, 0, w - 1, h - 1], outline=dk, width=4)
    return im


def steel(w, h, rng, col=(170, 174, 176), rib=12, vertical=True):
    """A ribbed metal sheet."""
    im = grain(w, h, rng, col, 2, 2.0)
    d = ImageDraw.Draw(im)
    a, b = tuple(int(c * 0.8) for c in col), tuple(min(255, int(c * 1.1)) for c in col)
    for x in range(0, w if vertical else h, rib):
        for q, c in ((0, a), (2, b)):
            d.line([(x + q, 0), (x + q, h)] if vertical else [(0, x + q), (w, x + q)], fill=c, width=2)
    return im


def tables(m, u, v, z, a, col=(228, 230, 228)):
    """A terrace table with four stools."""
    W = m.F.W
    m.tube(METAL, [W(u, v, z), W(u, v, z + 0.7)], 0.05, (150, 152, 154), 6)
    c = [(u + 0.55 * math.cos(q), v + 0.55 * math.sin(q)) for q in np.linspace(0, 2 * math.pi, 11)[:-1]]
    m.prism(METAL, c, z + 0.7, z + 0.75, col, bottom=True)
    for q in range(4):
        x, y = u + 1.0 * math.cos(a + q * math.pi / 2), v + 1.0 * math.sin(a + q * math.pi / 2)
        m.box(METAL, x - 0.2, x + 0.2, y - 0.2, y + 0.2, z + 0.42, z + 0.46, col)
        m.tube(METAL, [W(x, y, z), W(x, y, z + 0.42)], 0.04, (150, 152, 154), 5)


def bench(m, u, v, z, t, L=2.0, col=(170, 168, 162)):
    """A block bench of concrete along the direction t."""
    t = np.asarray(t, float) / np.hypot(*t)
    p = np.array([u, v])
    n = np.array([-t[1], t[0]])
    c = [tuple(p + a * t * L / 2 + b * n * 0.24) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    m.prism("mp_kit_stone", k.ccw(c), z - 0.05, z + 0.45, col)


def sides(P):
    return [Side(P[i], P[(i + 1) % len(P)]) for i in range(len(P))]
