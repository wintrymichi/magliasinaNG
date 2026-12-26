"""What the hand-made pieces of the Madonna del Sasso share (2026-12-26, step "madonna_sasso"): walls placed in the plan of a
building, open galleries on columns, rows of stone arches, roofs from corner points, the pictures and materials.

A building is drawn in its own plan: (u, v) metres in a Frame F, z absolute. Pianta.side(p, q) is the wall from p to q with the outside
on the LEFT, as a facciate.Front whose outer face lies on the line.
"""
import math
import numpy as np
import shapely
from shapely.geometry import Polygon, box
from PIL import Image, ImageDraw
import bellinzona_kit as bk
import facciate as fc
import locarno_case as lc
from breno import ROOF, ROOF_TILE, TEGOLE_MEAN
from case_kit import PLASTER, PLASTER_MEAN, tint
from facciate import DEPTH, STONE, arch, rect
from locarno_castello import RUBBLE, RUBBLE_TILE, Side, rubble

METAL, ATLAS, CUT, COBBLES = "mp_kit_metal", "mp_kit_atlas", "mp_kit_cut", "mp_kit_ciottoli"
OCHRE, PALE_OCHRE, CREAM, ROSSO = (232, 190, 108), (232, 214, 160), (246, 240, 224), (196, 92, 60)
WHITE, GRANITE, GNEISS, COPPER = (236, 233, 224), (200, 197, 190), (206, 202, 192), (128, 172, 160)
TILE_RED, TILE_BROWN, IRON = (176, 104, 78), (150, 92, 72), (44, 44, 46)


class Pianta:
    """Mixin of a building class with F, m, d, A: walls by their corners in the plan."""

    def side(self, p, q, z1=400.0):
        return Side(self, self.A, self.F.W(*p, 0)[:2], self.F.W(*q, 0)[:2], z1)

    def roof(self, *faces, col=TILE_RED, mat=ROOF, under=True):
        """Roof planes, each a list of (u, v, z) corners in order round; seen from below they are dark boards."""
        c = tint(col, TEGOLE_MEAN) if mat == ROOF else col
        for f in faces:
            P = [self.F.W(*p) for p in f]
            n = np.cross(P[1] - P[0], P[2] - P[0])
            if n[2] < 0:
                n = -n
            n = n / np.linalg.norm(n)
            down = n[:2] / max(np.hypot(*n[:2]), 1e-6)
            along = np.array([-down[1], down[0]])
            uv = [(float(p[:2] @ along) / ROOF_TILE, float(p[:2] @ down) / max(n[2], 0.3) / ROOF_TILE) for p in P]
            for i in range(1, len(P) - 1):
                self.m.tri(mat, [P[0], P[i], P[i + 1]], n, [uv[0], uv[i], uv[i + 1]], c)
                if under:
                    self.d.tri(METAL, [p - [0, 0, 0.14] for p in (P[0], P[i], P[i + 1])], -n, [(0, 0), (1, 0), (1, 1)], (104, 78, 58))

    def eave(self, a, b, drop=0.16, col=(96, 70, 54), gutter=True):
        """The board and the gutter along an eave from a to b (u, v, z)."""
        P, Q = self.F.W(*a), self.F.W(*b)
        n = np.array([-(Q - P)[1], (Q - P)[0], 0.0])
        self.d.quad(METAL, [P - [0, 0, drop], Q - [0, 0, drop], Q, P], n, [(0, 0), (1, 0), (1, 1), (0, 1)], col)
        if gutter:
            o = n / np.linalg.norm(n) * 0.07
            self.d.tube(METAL, [P + o - [0, 0, 0.05], Q + o - [0, 0, 0.05]], 0.07, (84, 62, 50), k=5)


def back_face(f, poly, v, col, mat=PLASTER, tile=2.0):
    """A shape of the (u, z) plane looking away from the front."""
    for g in getattr(poly, "geoms", [poly]):
        if g.geom_type == "Polygon" and g.area > 1e-4:
            for t in shapely.constrained_delaunay_triangles(g).geoms:
                P = np.array(t.exterior.coords)[:3]
                f.m.tri(mat, [f.m.F.W(q[0], v, q[1]) for q in P], (*(-f.m.F.N), 0), [(q[0] / tile, q[1] / tile) for q in P], col)


def column(f, u, v, z0, z1, r, col=GRANITE, k=10, plinth=0.0):
    """A round column with base and square capital; plinth: a square pedestal this high under it."""
    if plinth:
        w = r * 1.75
        f.d.box(STONE, u - w, u + w, v - w, v + w, z0, z0 + plinth, col, 2.0, skip=("-z",))
        f.d.box(STONE, u - w - 0.05, u + w + 0.05, v - w - 0.05, v + w + 0.05, z0 + plinth - 0.1, z0 + plinth, col, 2.0)
        z0 += plinth
    h = z1 - z0
    bk.lathe(f.d, STONE, u, v, [(r * 1.4, z0), (r * 1.4, z0 + 0.08), (r * 1.05, z0 + 0.18), (r, z0 + 0.2 + h * 0.1), (r * 0.88, z1 - r * 1.5), (r * 1.05, z1 - r * 1.4),
                                (r * 1.3, z1 - r * 0.7)], col, k)
    w = r * 1.5
    f.d.box(STONE, u - w, u + w, v - w, v + w, z1 - r * 0.7, z1, col, 2.0)


def gallery(f, u0, u1, z0, z1, n, floor, sill, spring, col, deep=1.6, inner=(232, 216, 176), pillar=0.24, r=0.11, ring=None, mat=PLASTER, cells=(), stone=GRANITE,
            end=0.35, windows=()):
    """An open gallery: the wall from z0 to z1 with n round arches between u0 and u1 on slender columns that stand on the parapet `sill`; behind it the
    floor, the back wall with pictures `cells` {bay from the viewer's left: (cell, w, h)} and the ceiling."""
    p = (u1 - u0 - 2 * end + pillar) / n
    w = p - pillar
    us = [u0 + end - pillar / 2 + p * (i + 0.5) for i in range(n)]
    holes = [arch(u, sill, w, spring - sill + w / 2, 9) for u in us]
    body = box(u0, z0, u1, z1).difference(shapely.unary_union([*holes, *(h for h, _ in windows)]))
    c = tint(col, PLASTER_MEAN) if mat == PLASTER else col
    ci = tint([k * 0.8 for k in inner], PLASTER_MEAN)
    f.plate(f.m, mat, body, DEPTH, c)
    back_face(f, body.intersection(box(u0, floor, u1, z1)), 0.0, ci)
    for h in holes:
        f.rim(f.m, mat, h.exterior.coords, 0.0, DEPTH, c, inward=True)
    for h, cell in windows:
        f.rim(f.m, mat, h.exterior.coords, fc.GLASS, DEPTH, c, inward=True)
        f.pane(h, cell)
    for u, s in ((u0, -1), (u1, 1)):
        f.m.face(mat, (u, 0, z0), (u, DEPTH, z0), (u, DEPTH, z1), (u, 0, z1), (s, 0, 0), c, 2.0)
        f.m.face(PLASTER, (u, -deep, floor), (u, 0, floor), (u, 0, z1), (u, -deep, z1), (-s, 0, 0), ci, 2.0)
    f.m.face(PLASTER, (u0, -deep, floor), (u1, -deep, floor), (u1, -deep, z1), (u0, -deep, z1), (0, 1, 0), ci, 2.0)
    f.m.face(PLASTER, (u0, -deep, z1 - 0.05), (u1, -deep, z1 - 0.05), (u1, 0, z1 - 0.05), (u0, 0, z1 - 0.05), (0, 0, -1), ci, 2.0)
    f.m.face(STONE, (u0, -deep, floor), (u1, -deep, floor), (u1, DEPTH, floor), (u0, DEPTH, floor), (0, 0, 1), (164, 150, 132), 2.0)
    for i in range(n + 1):
        u = us[0] - p / 2 + p * i
        if 0 < i < n:
            column(f, u, DEPTH / 2, sill + 0.08, spring, r, stone, 8)
    if ring:
        f.relief(shapely.unary_union([h.buffer(0.13, quad_segs=3) for h in holes]).difference(shapely.unary_union(holes)).intersection(box(u0, spring, u1, z1)),
                 DEPTH - 0.01, DEPTH + 0.05, ring)
    f.d.box(STONE, us[0] - p / 2, us[-1] + p / 2, -0.06, DEPTH + 0.1, sill - 0.04, sill + 0.08, stone, 2.0)
    for i, (cell, cw, ch, dz) in dict(cells).items():
        f.d.picture(ATLAS, us[::-1][i], -deep, floor + dz, cw, ch, "+v", f.A, cell, off=0.03)
    return us


def stone_arches(f, u0, u1, z0, z1, holes, col=GNEISS, deep=1.5, back=(120, 116, 108), ring=(226, 222, 212), floor=None):
    """A rough wall with deep blind arches (shapes in the wall's plane): the rock at their back."""
    body = box(u0, z0, u1, z1)
    cut = shapely.unary_union(holes) if holes else None
    f.plate(f.m, RUBBLE, body.difference(cut) if cut else body, DEPTH, col, RUBBLE_TILE)
    for h in holes:
        f.rim(f.m, RUBBLE, h.exterior.coords, DEPTH - deep, DEPTH, col, inward=True, tile=RUBBLE_TILE)
        f.plate(f.m, RUBBLE, h, DEPTH - deep, back, RUBBLE_TILE)
        zs = h.bounds[3] - (h.bounds[2] - h.bounds[0]) / 2
        f.relief(h.buffer(0.32, quad_segs=3).difference(h).intersection(box(u0, zs, u1, z1)), DEPTH - 0.01, DEPTH + 0.03, ring, RUBBLE, tile=1.1)
    for u, s in ((u0, -1), (u1, 1)):
        f.m.face(RUBBLE, (u, 0, z0), (u, DEPTH, z0), (u, DEPTH, z1), (u, 0, z1), (s, 0, 0), col, RUBBLE_TILE)


def trim(f, h, w, col, out=0.05, foot=False):
    f.relief(fc.around(h, w, foot), DEPTH - 0.01, DEPTH + out, col)


def red_window(f, h, col=ROSSO, frame=CREAM, sill=True):
    """The windows of the church's flanks: white frame, red band round it."""
    trim(f, h, 0.24, col, 0.03, True)
    trim(f, h, 0.1, frame, 0.06, True)
    if sill:
        a, b, c, _ = h.bounds
        f.d.box(STONE, a - 0.16, c + 0.16, DEPTH, DEPTH + 0.14, b - 0.12, b, frame, 2.0, skip=("-v",))


def twin(f, u, z, w, h, cell, col=CREAM, red=None):
    """What stands round and in a window of two small arches: column, tracery; returns the opening."""
    q, r = w * 0.225, w / 4
    H = shapely.unary_union([arch(u + s * r, z, 2 * q, h, 9) for s in (-1, 1)])
    f.relief(shapely.unary_union([g.buffer(0.14, quad_segs=3) for g in H.geoms]).union(box(u - w / 2, z, u + w / 2, z + h - q)).difference(H), DEPTH - 0.01, DEPTH + 0.06, col)
    if red:
        f.relief(shapely.unary_union([g.buffer(0.3, quad_segs=3) for g in H.geoms]).difference(shapely.unary_union([g.buffer(0.14, quad_segs=3) for g in H.geoms]).convex_hull),
                 DEPTH - 0.01, DEPTH + 0.03, red)
    column(f, u, DEPTH - 0.02, z, z + h - q, 0.06, col, 6)
    f.d.box(STONE, u - w / 2 - 0.16, u + w / 2 + 0.16, DEPTH, DEPTH + 0.14, z - 0.12, z, col, 2.0, skip=("-v",))
    return [(g, cell) for g in H.geoms]


def cross(d, u, v, z, h=1.5, r=0.035, col=(52, 60, 56), ball=0.0):
    """An iron cross on a ball, broad to the front."""
    W = d.F.W
    if ball:
        bk.lathe(d, METAL, u, v, [(0.02, z), (ball, z + ball), (0.02, z + 2 * ball)], col, 8)
        z += 2 * ball - 0.04
    d.tube(METAL, [W(u, v, z), W(u, v, z + h)], r, col, k=4)
    d.tube(METAL, [W(u - h * 0.3, v, z + h * 0.66), W(u + h * 0.3, v, z + h * 0.66)], r, col, k=4)


def rail(d, pts, z, h=1.05, col=(150, 154, 152), step=1.6, bars=(0.55,), r=0.024):
    """A steel railing along frame points; z: one height or one per point."""
    W = d.F.W
    zs = [z] * len(pts) if np.isscalar(z) else list(z)
    for (a, za), (b, zb) in zip(zip(pts, zs), zip(pts[1:], zs[1:])):
        for k in (*bars, h):
            d.tube(METAL, [W(*a, za + k), W(*b, zb + k)], r if k < h else r * 1.3, col, k=4)
        n = max(1, int(round(math.dist(a, b) / step)))
        for i in range(n + 1):
            t = i / n
            p = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
            d.tube(METAL, [W(*p, za + (zb - za) * t), W(*p, za + (zb - za) * t + h)], r, col, k=4)


def vault(f, u0, u1, v0, v1, spring, top, col, k=8, mat=PLASTER, uv=None):
    """A groin vault over a bay of the front's frame: seen from below, darker towards the corners; uv: an atlas cell painted on it."""
    U, V = np.linspace(u0, u1, k + 1), np.linspace(v0, v1, k + 1)
    a = lambda x: np.sqrt(np.clip(1 - x * x, 0, 1))
    X, Y = np.linspace(-1, 1, k + 1), np.linspace(-1, 1, k + 1)
    Z = np.array([[spring + (top - spring) * max(a(x), a(y)) for y in Y] for x in X])
    if uv:
        x0, y0, x1, y1 = f.A.cells[uv]
    for i in range(k):
        for j in range(k):
            P = [f.m.F.W(U[p], V[q], Z[p, q]) for p, q in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]
            g = 1.0 - 0.18 * (max(abs(X[i] + X[i + 1]), abs(Y[j] + Y[j + 1])) / 2) ** 4
            t = [(p / k, q / k) for p, q in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]
            if uv:
                t = [(x0 + (x1 - x0) * p, y0 + (y1 - y0) * q) for p, q in t]
            n = np.cross(P[1] - P[0], P[2] - P[0])
            f.d.quad(mat, P, -n if n[2] > 0 else n, t, tuple(int(c * g) for c in col))


# ------------------------------------------------------------------ pictures
def fresco(w, h, rng, kind):
    """The painted wall of the portico: ochre and red fields, a grey plinth, painted columns; kind: what stands in it."""
    im = Image.new("RGBA", (w, h), (178, 142, 92, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([int(w * 0.12), int(h * 0.16), int(w * 0.88), int(h * 0.86)], fill=(192, 156, 102, 255))
    if kind == "finestra":
        d.rectangle([int(w * 0.3), int(h * 0.58), int(w * 0.7), int(h * 0.8)], fill=(168, 82, 58, 255))
        for x in range(int(w * 0.33), int(w * 0.68), 16):
            d.ellipse([x, int(h * 0.62), x + 9, int(h * 0.76)], fill=(202, 152, 112, 255))
        d.pieslice([int(w * 0.22), int(h * 0.05), int(w * 0.78), int(h * 0.3)], 180, 360, fill=(160, 84, 62, 255))
    else:
        d.pieslice([int(w * 0.14), int(h * 0.02), int(w * 0.86), int(h * 0.42)], 180, 360, fill=(112, 112, 122, 255))
        for i in range(40):
            x, y = rng.uniform(0.24, 0.76) * w, rng.uniform(0.07, 0.2) * h
            c = [(196, 150, 116), (150, 72, 56), (92, 104, 132), (214, 196, 158)][int(rng.integers(0, 4))]
            d.ellipse([x - 5, y - 6, x + 5, y + 6], fill=(*(int(0.55 * q + 0.45 * 118) for q in c), 255))
    for x in (0.02, 0.9):                                     # painted columns at the sides
        d.rectangle([int(w * x), int(h * 0.2), int(w * (x + 0.08)), int(h * 0.86)], fill=(206, 184, 140, 255))
        d.line([(int(w * (x + 0.02)), int(h * 0.2)), (int(w * (x + 0.02)), int(h * 0.86))], fill=(160, 134, 96, 255), width=3)
        d.rectangle([int(w * x), int(h * 0.17), int(w * (x + 0.08)), int(h * 0.2)], fill=(222, 206, 168, 255))
    d.rectangle([0, int(h * 0.87), w, h], fill=(132, 136, 136, 255))
    a = np.asarray(im).astype(np.float32)
    n = np.asarray(Image.fromarray((rng.random((14, 14)) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC), np.float32) / 255
    a[..., :3] *= (0.84 + 0.3 * n)[..., None]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")


def frieze(w, h, rng):
    """Painted scrolls on ochre."""
    im = Image.new("RGBA", (w, h), (224, 190, 118, 255))
    d = ImageDraw.Draw(im)
    for k in range(4):
        x = w * (k + 0.5) / 4
        for s, c in ((1, (176, 100, 70)), (-1, (120, 120, 104))):
            for r in (0.34, 0.2):
                d.arc([x - w / 8 * (1 if s > 0 else 0), h * (0.5 - r), x + w / 8 * (0 if s > 0 else 1), h * (0.5 + r)], 0, 330, fill=(*c, 255), width=5)
    d.rectangle([0, 0, w, 4], fill=(196, 160, 100, 255))
    d.rectangle([0, h - 5, w, h], fill=(196, 160, 100, 255))
    return im


def painting(w, h, rng):
    """The panel over the front: a figure in a red robe with a child, one kneeling, clouds."""
    im = Image.new("RGBA", (w, h), (206, 182, 142, 255))
    d = ImageDraw.Draw(im)
    for i in range(30):
        x, y = rng.uniform(0, w), rng.uniform(0, h)
        d.ellipse([x - 26, y - 12, x + 26, y + 12], fill=(214 + int(rng.integers(-10, 12)), 196, 164, 255))
    cx = w * 0.56
    d.polygon([(cx - 22, h * 0.94), (cx - 13, h * 0.3), (cx + 13, h * 0.3), (cx + 24, h * 0.94)], fill=(158, 82, 66, 255))
    d.polygon([(cx - 24, h * 0.94), (cx - 14, h * 0.4), (cx - 2, h * 0.5), (cx - 6, h * 0.94)], fill=(110, 116, 136, 255))
    d.ellipse([cx - 9, h * 0.14, cx + 9, h * 0.32], fill=(216, 176, 144, 255))
    d.ellipse([cx - 27, h * 0.36, cx - 13, h * 0.5], fill=(220, 182, 150, 255))
    d.polygon([(w * 0.76, h * 0.94), (w * 0.8, h * 0.56), (w * 0.86, h * 0.56), (w * 0.95, h * 0.94)], fill=(108, 84, 66, 255))
    d.ellipse([w * 0.795, h * 0.42, w * 0.855, h * 0.58], fill=(206, 164, 132, 255))
    d.rectangle([0, 0, w - 1, h - 1], outline=(186, 152, 110, 255), width=6)
    return im


def sky_vault(w, h, rng):
    """The painted vault before the main door: clouds and angels in reds and blues."""
    im = Image.new("RGBA", (w, h), (186, 170, 138, 255))
    d = ImageDraw.Draw(im)
    for i in range(70):
        x, y, r = rng.uniform(0, w), rng.uniform(0, h), rng.uniform(8, 26)
        c = [(150, 82, 66), (96, 108, 134), (212, 190, 150), (170, 134, 100)][int(rng.integers(0, 4))]
        d.ellipse([x - r, y - r * 0.6, x + r, y + r * 0.6], fill=(*c, 255))
    d.ellipse([w * 0.2, h * 0.2, w * 0.8, h * 0.8], outline=(206, 178, 124, 255), width=6)
    return im


def lead_window(w, h, rng):
    """Glass in small leaded panes."""
    im = fc.window(w, h, rng, frame=(60, 60, 62), bars=6, curtain=False, sky=58)
    d = ImageDraw.Draw(im)
    for x in range(w // 4, w, w // 4):
        d.line([(x, 0), (x, h)], fill=(52, 54, 58, 255), width=2)
    return im


def bars(w, h, rng):
    im = fc.window(w, h, rng, frame=(70, 60, 54), bars=2, curtain=False, sky=42)
    d = ImageDraw.Draw(im)
    for x in range(10, w, 17):
        d.line([(x, 0), (x, h)], fill=(30, 30, 32, 255), width=3)
    for y in range(12, h, 22):
        d.line([(0, y), (w, y)], fill=(30, 30, 32, 255), width=3)
    return im


def studded(w, h, col=(64, 44, 36)):
    """The bronze-brown doors with their rows of nails."""
    im = fc.panel_door(w, h, col)
    d = ImageDraw.Draw(im)
    for y in range(14, h - 8, 20):
        for x in range(12, w - 6, 16):
            d.ellipse([x, y, x + 4, y + 4], fill=(108, 86, 68, 255))
    return im


def court_porch(w, h, rng, col=(150, 142, 126)):
    """What one sees through an arch of the court: a vaulted passage in the shade with a small door."""
    im = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(im)
    for y in range(h):
        t = 0.45 + 0.5 * y / h
        d.line([(0, y), (w, y)], fill=(*(int(c * t) for c in col), 255))
    d.rectangle([0, int(h * 0.9), w, h], fill=(104, 98, 88, 255))
    d.pieslice([int(w * 0.34), int(h * 0.38), int(w * 0.66), int(h * 0.62)], 180, 360, fill=(40, 34, 30, 255))
    d.rectangle([int(w * 0.34), int(h * 0.5), int(w * 0.66), int(h * 0.9)], fill=(40, 34, 30, 255))
    return im


def sundial(w, h):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([4, 4, w - 5, h - 5], fill=(232, 220, 190, 255), outline=(178, 96, 66, 255), width=8)
    for k in range(9):
        a = math.pi * (0.06 + 0.11 * k)
        d.line([(w / 2, h * 0.36), (w / 2 + w * 0.38 * math.cos(a), h * 0.36 + h * 0.42 * math.sin(a))], fill=(120, 92, 70, 255), width=3)
    d.line([(w / 2, h * 0.36), (w * 0.62, h * 0.7)], fill=(40, 38, 36, 255), width=4)
    return im


def cells(A, rng):
    A.put("aff_porta", fresco(300, 400, rng, "porta"))
    A.put("aff_finestra", fresco(300, 400, rng, "finestra"))
    A.put("fregio", frieze(420, 70, rng))
    A.put("quadro", painting(420, 130, rng))
    A.put("volta", sky_vault(240, 240, rng))
    A.put("f_piombo", lead_window(90, 230, rng))
    A.put("f_alta", fc.window(120, 380, rng, frame=(196, 196, 190), bars=6, curtain=False, sky=88))
    A.put("f_bianca", fc.window(100, 170, rng, frame=(214, 212, 204), bars=3))
    A.put("f_scura", fc.window(100, 170, rng, frame=(70, 58, 50), bars=3, curtain=False, sky=62))
    A.put("f_luna", fc.fanlight(170, 90, rng, frame=(198, 196, 188)))
    A.put("grata", bars(100, 210, rng))
    A.put("porta", studded(150, 280))
    A.put("porta_legno", fc.panel_door(110, 220, (84, 58, 42)))
    A.put("persiana", fc.louvre(56, 150, (104, 66, 50)))
    A.put("atrio", court_porch(180, 260, rng))
    A.put("buio", Image.new("RGBA", (64, 64), (34, 32, 30, 255)))
    A.put("meridiana", sundial(180, 180))
    A.put("ferro", fc.ironwork())


def flat_stones(rng):
    """Walls of split gneiss: the rubble of the castle with its stones twice as long as high."""
    im = rubble(rng)
    n = im.width
    half = im.resize((n, n // 2), Image.LANCZOS)
    out = Image.new("RGB", (n, n))
    out.paste(half, (0, 0))
    out.paste(half.transpose(Image.FLIP_LEFT_RIGHT), (0, n // 2))
    return out


def shared(rng):
    return {**fc.files(rng), "ciottoli": lc.cobbles(rng), "pietrame": flat_stones(rng)}


materials = lc.materials
