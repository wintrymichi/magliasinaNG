"""What the parts of the centre of Chiasso modelled by hand share (chiasso.py): one frame for the things that belong to no
facade, sheets of paving that follow the ground, walls round a curve, simple houses, flags, bollards, planters, trees in pots.

Facades are the ones of facciate.py and lugano_riva.py: u along a to b with the outside on the LEFT, v out of the wall, z absolute.
The free pieces stand in the frame FRAME: u = level x - 13000, v = level y + 17400; P(x, y) turns level coordinates into it.
"""
import json
import math
import numpy as np
import shapely
from shapely.geometry import LineString, Polygon, box
from PIL import Image, ImageDraw, ImageFilter
import bng
import bellinzona_kit as bk
import case_kit as kit
import da_renato as dr
import facade_relief as fr
import facciate as fc
from breno import Ground
from case_kit import Frame, PLASTER, PLASTER_MEAN, ROOF, ROOF_TILE, TEGOLE_MEAN, tint
from config import LEVEL_NAME
from facciate import STONE
from lugano_riva import METAL, Extra, text

ORIGIN = (13000.0, -17400.0)
FRAME = Frame(ORIGIN, (ORIGIN[0] + 1.0, ORIGIN[1]))
ATLAS, CUT, CLOTH = "mp_kit_atlas", "mp_kit_cut", "mp_kit_cloth"
LASTRE = "mp_kit_lastre"     # big worn granite slabs, 4 m
COTTO = "mp_kit_cotto"       # the red paving of the Corso, 2 m
ASPHALT, WALK = "mp_road_asphalt", "mp_sidewalk"      # the level's own road surfaces
RED, BLACK, YELLOW, CONC = (196, 28, 34), (34, 34, 36), (236, 206, 40), (188, 186, 180)


def P(x, y):
    return (x - ORIGIN[0], y - ORIGIN[1])


def loose(name, draw):
    """A piece in FRAME that cuts nothing: draw(m, d, A, g), m solid, d without collision, g(u, v) the height of the ground."""
    class Loose(Extra):
        F = FRAME

        def build(self, A, g):
            draw(self.m, self.d, A, lambda u, v: float(g(u + ORIGIN[0], v + ORIGIN[1])))
    Loose.__name__ = name
    return Loose


def cleared(name, poly, zlo, zhi, draw):
    """A piece in FRAME in the place of the level's own one: all the old pieces inside `poly` (level coordinates) go."""
    class Cleared:
        F = FRAME
        ZLO, ZHI = zlo, zhi

        def outline(self):
            return shapely.transform(poly, lambda c: c - np.array(ORIGIN))

        def build(self, A, g):
            draw(self.m, self.d, A, lambda u, v: float(g(u + ORIGIN[0], v + ORIGIN[1])))
    Cleared.__name__ = name
    return Cleared


# ------------------------------------------------------------------ pieces
def drape(m, poly, g, mat, up, col=(255, 255, 255), node=3.0, tile=4.0):
    """A sheet over the ground inside poly (frame coordinates), `up` m above it, on a grid of `node` m."""
    x0, y0, x1, y1 = poly.bounds
    shapely.prepare(poly)
    for x in np.arange(math.floor(x0 / node) * node, x1, node):
        for y in np.arange(math.floor(y0 / node) * node, y1, node):
            c = box(x, y, x + node, y + node)
            if not poly.intersects(c):
                continue
            q = c if poly.contains(c) else poly.intersection(c)
            for part in getattr(q, "geoms", [q]):
                if part.geom_type != "Polygon" or part.area < 1e-3:
                    continue
                for t in shapely.constrained_delaunay_triangles(part).geoms:
                    C = np.array(t.exterior.coords)[:3]
                    m.tri(mat, [m.F.W(a, b, g(a, b) + up) for a, b in C], (0, 0, 1), [(a / tile, b / tile) for a, b in C], col)


def strip(m, a, b, w, g, mat, col, up=0.06, tile=4.0):
    """A painted line w wide from a to b on the ground."""
    drape(m, LineString([a, b]).buffer(w / 2, cap_style="flat"), g, mat, up, col, tile=tile)


def skin(m, mat, pts, off, z0, z1, col, tile=2.0, top=None):
    """A wall `off` m outside the line pts (frame points, the outside on the LEFT) from z0 to z1; top: a coping of that colour."""
    line = LineString(pts)
    e = np.array(line.offset_curve(off, join_style="mitre").coords)
    s = 0.0
    for a, b in zip(e[:-1], e[1:]):
        t = b - a
        ln = float(np.hypot(*t))
        if ln < 1e-3:
            continue
        m.quad(mat, [m.F.W(*a, z0), m.F.W(*b, z0), m.F.W(*b, z1), m.F.W(*a, z1)], (*(-t[1] * m.F.T + t[0] * m.F.N), 0),
               [(-s / tile, z0 / tile), (-(s + ln) / tile, z0 / tile), (-(s + ln) / tile, z1 / tile), (-s / tile, z1 / tile)], col)
        s += ln
    if top:
        ring = line.buffer(off + 0.12, single_sided=True, join_style="mitre")
        for r in getattr(ring, "geoms", [ring]):
            m.prism(METAL, np.array(r.exterior.coords)[:-1], z1 - 0.12, z1 + 0.06, top, 2.0, bottom=True)


def panes(d, A, cell, pts, off, z0, z1, n):
    """n equal pictures along the line pts (frame points, the outside on the left)."""
    line = LineString(pts).offset_curve(off, join_style="mitre")
    q = [np.array(line.interpolate(i / n, normalized=True).coords[0]) for i in range(n + 1)]
    for a, b in zip(q[:-1], q[1:]):
        t = b - a
        d.quad(ATLAS, [d.F.W(*b, z0), d.F.W(*a, z0), d.F.W(*a, z1), d.F.W(*b, z1)], (*(-t[1] * d.F.T + t[0] * d.F.N), 0), A.uv(cell), (255, 255, 255))


def slab(m, poly, z0, z1, col, mat=METAL):
    """A flat plate of any outline."""
    for q in getattr(poly, "geoms", [poly]):
        m.prism(mat, np.array(shapely.geometry.polygon.orient(q).exterior.coords)[:-1], z0, z1, col, 2.0, bottom=True)


def block(m, u, v, a, w, dp, z0, z1, col, mat=STONE):
    """A box w long and dp deep turned by the angle a."""
    t, n = np.array([math.cos(a), math.sin(a)]) * w / 2, np.array([-math.sin(a), math.cos(a)]) * dp / 2
    c = np.array([u, v])
    m.prism(mat, [c - t - n, c + t - n, c + t + n, c - t + n], z0, z1, col, 2.0)


def house(m, d, A, pts, z, floors, col, cells=("f_media",), shops=None, fh=3.1, base=4.0, roof="tile", step=2.9, over=0.7, skip=(), window=(1.15, 1.6), trim=None):
    """A plain house over the outline pts (frame, counterclockwise): plaster, rows of drawn windows, shop windows below.
    What stands beyond the places one drives to: no relief, but its own colour, height and roof."""
    pts = [np.asarray(p, float) for p in pts]
    n, H = len(pts), z + base + fh * floors + 0.3
    c = tint(col, PLASTER_MEAN)
    m.ring(PLASTER, pts, z - 1.0, H, c, 2.0)
    if trim:
        slab(d, Polygon(pts).buffer(0.08, join_style="mitre"), z + base - 0.15, z + base + 0.08, trim, STONE)
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        t = b - a
        ln = float(np.hypot(*t))
        if ln < 2.6 or i in skip:
            continue
        t = t / ln
        nn = np.array([t[1], -t[0]])                          # outwards of a counterclockwise outline
        k = max(1, int(round(ln / step)))

        def pic(s, z0, w, h, cell, off=0.04, mat=ATLAS):
            p, q = a + t * (s - w / 2) + nn * off, a + t * (s + w / 2) + nn * off
            d.quad(mat, [d.F.W(*p, z0), d.F.W(*q, z0), d.F.W(*q, z0 + h), d.F.W(*p, z0 + h)], (*(nn[0] * d.F.T + nn[1] * d.F.N), 0), A.uv(cell), (255, 255, 255))
        for j in range(k):
            s = ln * (j + 0.5) / k
            for f in range(floors):
                pic(s, z + base + f * fh + 0.85, *window, cells[(j * 3 + f) % len(cells)])
            pic(s, z + 0.1, min(ln / k * 0.82, 2.4), base * 0.72, shops[(i + j) % len(shops)] if shops else "f_scura")
    if roof == "tile" and n == 4:
        e = [np.hypot(*(pts[(i + 1) % 4] - pts[i])) for i in range(4)]
        if e[0] < e[1]:
            pts = pts[1:] + pts[:1]
            e = e[1:] + e[:1]
        q = np.array(Polygon(pts).buffer(over, join_style="mitre").exterior.coords)[:-1]
        o = [q[np.argmin(np.hypot(*(q - p).T))] for p in pts]    # the eaves over each corner
        w = (e[1] + e[3]) / 4 + over
        ax = (o[1] - o[0] + o[2] - o[3]) / 2
        ax = ax / np.hypot(*ax)
        r0, r1 = (o[0] + o[3]) / 2 + ax * w, (o[1] + o[2]) / 2 - ax * w
        zr = H + w * 0.42
        rc = tint((168, 104, 78), TEGOLE_MEAN)
        for L in ((o[0], o[1], r1, r0), (o[1], o[2], r1), (o[2], o[3], r0, r1), (o[3], o[0], r0)):
            Q = [np.array(m.F.W(*p, zr if any(p is r for r in (r0, r1)) else H)) for p in L]
            nz = np.cross(Q[1] - Q[0], Q[2] - Q[0])
            nz = nz if nz[2] > 0 else -nz
            x = (Q[1] - Q[0]) / np.linalg.norm(Q[1] - Q[0])
            y = np.cross(nz / np.linalg.norm(nz), x)
            U = [(float((p - Q[0]) @ x) / ROOF_TILE, float((p - Q[0]) @ y) / ROOF_TILE) for p in Q]
            for j in range(1, len(Q) - 1):
                m.tri(ROOF, [Q[0], Q[j], Q[j + 1]], nz, [U[0], U[j], U[j + 1]], rc)
        slab(d, Polygon(pts).buffer(over, join_style="mitre"), H - 0.16, H - 0.01, (150, 132, 112), STONE)
    else:
        m.flat_roof(pts, H, (150, 148, 142), parapet=0.5, wall_col=col)


def flag(m, d, A, x, y, g, h, cell, turn=0.0):
    """A long upright flag on a white pole."""
    u, v = P(x, y)
    z = g(u, v)
    m.tube(METAL, [m.F.W(u, v, z), m.F.W(u, v, z + h)], 0.06, (226, 226, 224), k=6)
    c, s = math.cos(turn), math.sin(turn)
    x0, y0, x1, y1 = A.cells[cell]
    q = [(0.08, 0.0), (0.62, 0.09), (1.2, -0.04)]
    for (a, e), (b, f) in zip(q[:-1], q[1:]):
        ua, ub = x0 + (x1 - x0) * a / 1.2, x0 + (x1 - x0) * b / 1.2
        W = lambda r, o, zz: d.F.W(u + r * c - o * s, v + r * s + o * c, zz)
        d.quad(CLOTH, [W(a, e, z + h - 4.3), W(b, f, z + h - 4.3), W(b, f, z + h - 0.2), W(a, e, z + h - 0.2)], (-s, c, 0),
               [(ua, y0), (ub, y0), (ub, y1), (ua, y1)], (255, 255, 255))


def banded(m, u, v, z, r, h, n=6, a=YELLOW, b=BLACK):
    """The yellow and black sleeve of a post."""
    for i in range(n):
        m.tube(METAL, [m.F.W(u, v, z + h * i / n), m.F.W(u, v, z + h * (i + 1) / n)], r, a if i % 2 else b, k=8)


def post(m, x, y, g, h=1.0, r=0.06, col=(70, 72, 74), ring=(220, 236, 40)):
    u, v = P(x, y)
    z = g(u, v)
    m.tube(METAL, [m.F.W(u, v, z), m.F.W(u, v, z + h)], r, col, k=6)
    if ring:
        m.tube(METAL, [m.F.W(u, v, z + h * 0.72), m.F.W(u, v, z + h * 0.86)], r * 1.15, ring, k=6)


def bush(d, u, v, z, r, col, rng, n=3):
    for _ in range(n):
        d.blob("mp_kit_leaf", d.F.W(u + rng.uniform(-r, r) * 0.6, v + rng.uniform(-r, r) * 0.6, z + r * rng.uniform(0.35, 0.6)),
               (r * 0.75, r * 0.75, r * 0.62), tuple(int(c * rng.uniform(0.85, 1.12)) for c in col), rng, k=6)


def planter(m, d, u, v, z, a, w, dp, h, col, leaf, rng):
    """A trough of any colour with shrubs or flowers in it."""
    block(m, u, v, a, w, dp, z - 0.05, z + h, col)
    n = max(1, int(round(w / 0.7)))
    for i in range(n):
        s = (i + 0.5) / n * w - w / 2
        bush(d, u + s * math.cos(a), v + s * math.sin(a), z + h - 0.12, 0.42, leaf, rng, 2)


def lamp_post(m, d, u, v, z, h=5.6, col=(44, 46, 48), heads=2, a=0.0):
    """The lamps of the Corso: a black foot, a slim post, glass heads."""
    m.tube(METAL, [m.F.W(u, v, z), m.F.W(u, v, z + 0.9)], 0.13, col, k=8)
    m.tube(METAL, [m.F.W(u, v, z + 0.9), m.F.W(u, v, z + h)], 0.06, col, k=6)
    for s in ((-1, 1) if heads == 2 else (1,)):
        p, q = u + s * 0.55 * math.cos(a), v + s * 0.55 * math.sin(a)
        d.tube(METAL, [d.F.W(u, v, z + h - 0.15), d.F.W(p, q, z + h - 0.02)], 0.03, col, k=4)
        bk.lathe(d, METAL, p, q, [(0.05, z + h - 0.42), (0.17, z + h - 0.12), (0.15, z + h - 0.05)], (240, 236, 220), 8)
        bk.lathe(d, METAL, p, q, [(0.24, z + h - 0.05), (0.1, z + h + 0.07), (0.0, z + h + 0.09)], col, 8)


def ball(d, u, v, z, r, h, col, rng, k=9):
    """A trimmed round bush or crown of box, r wide and h high, its foot at z."""
    d.blob("mp_kit_leaf", d.F.W(u, v, z + h * 0.5), (r, r, h * 0.56), tuple(int(c * rng.uniform(0.92, 1.06)) for c in col), rng, k=k)


def bench(m, d, u, v, z, a, w=2.0, col=(196, 194, 188)):
    """A granite block to sit on."""
    block(m, u, v, a, w, 0.5, z, z + 0.45, col)


def road_sign(m, d, A, x, y, g, cell, look, w=0.6, h=0.6, z=2.2, pole=True):
    """A sign on its pole, facing the angle `look` (radians, level axes)."""
    u, v = P(x, y)
    zz = g(u, v)
    if pole:
        m.tube(METAL, [m.F.W(u, v, zz), m.F.W(u, v, zz + z + h)], 0.035, (150, 152, 154), k=5)
    sheet(d, A, u + 0.05 * math.cos(look), v + 0.05 * math.sin(look), zz + z, look, w, h, cell)


def sheet(d, A, u, v, z, look, w, h, cell, back=(128, 130, 132), mat=CUT):
    """An upright picture seen from the side `look`, with a plain back."""
    n = np.array([math.cos(look), math.sin(look)])
    t = np.array([-n[1], n[0]])                              # to the right of the one who looks at it
    c = np.array([u, v])
    a, b = c - t * w / 2, c + t * w / 2
    d.quad(mat, [d.F.W(*a, z), d.F.W(*b, z), d.F.W(*b, z + h), d.F.W(*a, z + h)], (*n, 0), A.uv(cell), (255, 255, 255))
    if back:
        a, b = a - n * 0.02, b - n * 0.02
        d.quad(METAL, [d.F.W(*b, z), d.F.W(*a, z), d.F.W(*a, z + h), d.F.W(*b, z + h)], (*(-n), 0), [(0, 0), (1, 0), (1, 1), (0, 1)], back)


# ------------------------------------------------------------------ pictures
def flags(A):
    """Switzerland, the Ticino, Chiasso, Italy and Europe as long upright flags."""
    def new():
        im = Image.new("RGBA", (120, 410), (212, 26, 34, 255))
        return im, ImageDraw.Draw(im)
    im, d = new()
    d.rectangle([50, 90, 70, 170], fill=(255, 255, 255))
    d.rectangle([20, 120, 100, 140], fill=(255, 255, 255))
    A.put("b_ch", im)
    im, d = new()
    d.rectangle([60, 0, 120, 410], fill=(36, 74, 160))
    A.put("b_ti", im)
    im, d = new()
    d.rectangle([0, 0, 120, 410], fill=(244, 244, 242))
    d.rectangle([0, 0, 38, 410], fill=(200, 34, 40))
    d.rectangle([82, 0, 120, 410], fill=(200, 34, 40))
    A.put("b_citta", im)
    im, d = new()
    d.rectangle([0, 0, 40, 410], fill=(20, 134, 70))
    d.rectangle([40, 0, 80, 410], fill=(244, 244, 242))
    A.put("b_it", im)
    im, d = new()
    d.rectangle([0, 0, 120, 410], fill=(24, 58, 150))
    for i in range(12):
        t = 2 * math.pi * i / 12
        x, y = 60 + 38 * math.cos(t), 120 + 38 * math.sin(t)
        d.ellipse([x - 5, y - 5, x + 5, y + 5], fill=(250, 210, 40))
    A.put("b_eu", im)


def signs(A):
    """The traffic signs of the crossing."""
    def new(w=120, h=120, bg=(0, 0, 0, 0)):
        im = Image.new("RGBA", (w, h), bg)
        return im, ImageDraw.Draw(im)
    im, d = new()
    d.ellipse([2, 2, 118, 118], fill=RED + (255,))
    d.ellipse([20, 20, 100, 100], fill=(250, 250, 250, 255))
    d.rectangle([20, 54, 100, 66], fill=BLACK + (255,))
    A.put("c_dogana", im)
    im, d = new()
    d.ellipse([2, 2, 118, 118], fill=RED + (255,))
    d.rectangle([22, 50, 98, 70], fill=(250, 250, 250, 255))
    A.put("c_divieto", im)
    im, d = new()
    d.rectangle([2, 2, 118, 118], fill=(24, 84, 170, 255))
    d.polygon([(60, 14), (106, 104), (14, 104)], fill=(250, 250, 250, 255))
    d.ellipse([54, 36, 66, 48], fill=BLACK + (255,))
    d.polygon([(60, 48), (70, 72), (78, 96), (66, 96), (58, 76), (50, 96), (40, 96), (52, 66)], fill=BLACK + (255,))
    A.put("c_pedoni", im)
    im, d = new()
    d.ellipse([2, 2, 118, 118], fill=(24, 84, 170, 255))
    d.line([(34, 34), (80, 80)], fill=(250, 250, 250, 255), width=14)
    d.polygon([(94, 94), (54, 88), (88, 54)], fill=(250, 250, 250, 255))
    A.put("c_obbligo", im)
    A.put("c_italia", kit.letters("ITALIA", 360, 110, (28, 40, 120, 255), (255, 255, 255, 255), kit.INTER_B, 64, (255, 255, 255, 255), 3))
    A.put("c_como", kit.letters("COMO", 330, 110, (246, 246, 244, 255), (20, 20, 22, 255), kit.INTER_B, 66, (20, 20, 22, 255), 5))
    A.put("c_svizzera", kit.letters("SVIZZERA", 380, 110, (28, 40, 120, 255), (255, 255, 255, 255), kit.INTER_B, 58, (255, 255, 255, 255), 2))
    im = kit.letters("DOGANA CHIASSO-STRADA", 760, 70, (60, 58, 54, 255), (240, 238, 230, 255), kit.INTER_B, 42, None, 3)
    d = ImageDraw.Draw(im)
    for x, c in ((8, (20, 134, 70)), (24, (244, 244, 242)), (40, (206, 32, 40))):
        d.rectangle([x, 16, x + 16, 54], fill=c + (255,))
    d.rectangle([704, 14, 746, 56], fill=RED + (255,))
    d.rectangle([721, 21, 729, 49], fill=(255, 255, 255, 255))
    d.rectangle([711, 31, 739, 39], fill=(255, 255, 255, 255))
    A.put("s_strada", im)
    im = Image.new("RGBA", (120, 120), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([2, 2, 118, 118], fill=BLACK + (255,))
    d.ellipse([9, 9, 111, 111], fill=(246, 246, 240, 255))
    for i in range(12):
        t = math.pi * i / 6
        d.line([(60 + 40 * math.sin(t), 60 - 40 * math.cos(t)), (60 + 48 * math.sin(t), 60 - 48 * math.cos(t))], fill=BLACK + (255,), width=5)
    d.line([(60, 60), (60, 22)], fill=BLACK + (255,), width=5)
    d.line([(60, 60), (86, 72)], fill=BLACK + (255,), width=7)
    A.put("orologio", im)


def _noise(n, rng, blur):
    a = Image.fromarray((rng.random((n, n)) * 255).astype(np.uint8))
    b = Image.new("L", (3 * n, 3 * n))
    for i in range(9):
        b.paste(a, ((i % 3) * n, (i // 3) * n))
    f = np.asarray(b.filter(ImageFilter.GaussianBlur(blur)).crop((n, n, 2 * n, 2 * n)), np.float32)
    return (f - f.mean()) / max(float(f.std()), 1e-6)


def lastre(rng, n=1024, rows=8):
    """4 m of the old Italian road: granite slabs in courses, ochre and grey, worn round at their edges."""
    im = np.zeros((n, n, 3), np.float32)
    h = n // rows
    yy = np.arange(n) % h
    for r in range(rows):
        cuts = np.sort((np.arange(5) * n / 5 + rng.uniform(-50, 50, 5)).astype(int) % n)
        xx = np.arange(n)
        who = np.searchsorted(cuts, xx, side="right") % 5
        gap = np.min([np.minimum(np.abs(xx - c), n - np.abs(xx - c)) for c in cuts], axis=0)
        tone = np.array([176, 166, 146.0]) + rng.uniform(-20, 14, (5, 1)) + rng.uniform(-1, 1, (5, 1)) * np.array([6, 0, -10.0])
        c = tone[who]
        for y in range(h):
            e = np.minimum(gap, min(yy[y], h - 1 - yy[y]))
            k = np.where(e < 3, 0.5, np.where(e < 9, 0.88, 1.0))
            im[r * h + y] = c * k[:, None]
    im += (5 * _noise(n, rng, 1.0) + 6 * _noise(n, rng, 14))[..., None]
    return Image.fromarray(np.clip(im, 0, 255).astype(np.uint8))


def cotto(rng, n=1024, rows=8, cols=4):
    """2 m of the tiles of the Corso, 50 x 25 cm: brick red and salmon, each with its own shade, thin joints."""
    h, w = n // rows, n // cols
    im = np.zeros((n, n, 3), np.float32)
    x = np.arange(n)
    for r in range(rows):
        q = (x + (r % 2) * w // 2) % n
        t = np.array([186, 112, 92.0]) + rng.uniform(-13, 13, (cols, 1)) + rng.uniform(-1, 1, (cols, 1)) * np.array([4, 8, 6.0])
        e = np.minimum(q % w, w - 1 - q % w)
        row = t[q // w] * np.where(e < 2, 0.74, 1.0)[:, None]
        im[r * h:(r + 1) * h] = row
        im[r * h:r * h + 3] *= 0.76
    im += (4 * _noise(n, rng, 0.8) + 5 * _noise(n, rng, 20))[..., None]
    return Image.fromarray(np.clip(im, 0, 255).astype(np.uint8))


def granito(rng, n=512):
    """2 m of light granite flags."""
    im = np.full((n, n, 3), (196, 194, 188), np.float32) + (9 * _noise(n, rng, 0.7) + 4 * _noise(n, rng, 10))[..., None]
    for a in range(0, n, 256):
        im[a:a + 3] *= 0.72
        im[(a // 2):(a // 2) + 3, :] *= 1.0
    for r in range(2):
        x = (r * 128) % n
        im[r * 256:(r + 1) * 256, x:x + 3] *= 0.72
        im[r * 256:(r + 1) * 256, (x + 256) % n:(x + 256) % n + 3] *= 0.72
    return Image.fromarray(np.clip(im, 0, 255).astype(np.uint8))


def rosso(rng, n=512):
    """2 m of the reddish road round the square: asphalt with red, white and dark chips."""
    im = np.full((n, n, 3), (142, 96, 90), np.float32) + (7 * _noise(n, rng, 9))[..., None]
    chip = _noise(n, rng, 1.1)
    for lo, hi, c in ((1.1, 9, (196, 172, 160)), (0.55, 1.1, (176, 104, 92)), (-9, -1.0, (84, 62, 64))):
        im[(chip > lo) & (chip <= hi)] = c
    im += (6 * _noise(n, rng, 0.7))[..., None]
    return Image.fromarray(np.clip(im, 0, 255).astype(np.uint8))


def travertino(rng, n=1024, rows=20):
    """2 m of the honey stone of the Palazzo Chiesa: thin flat courses, each in several shades of brown and pink."""
    im, h = np.zeros((n, n, 3), np.float32), n // rows
    im[:] = (216, 182, 144)
    for r in range(rows):
        cuts = np.sort(rng.integers(0, n, 4))
        tone = rng.uniform(-15, 13, (4, 1)) + rng.uniform(-1, 1, (4, 1)) * np.array([3, 5, 9.0])
        row = np.array([216, 182, 144.0]) + tone[np.searchsorted(cuts, np.arange(n), side="right") % 4]
        for c in cuts:
            row[c:c + 3] *= 0.86
        im[r * h:(r + 1) * h] = row
        im[r * h:r * h + 4] *= 0.8
    vein = np.repeat(_noise(n, rng, 2.0)[::6], 6, 0)[:n]
    im += (5 * vein + 4 * _noise(n, rng, 0.8))[..., None]
    return Image.fromarray(np.clip(im, 0, 255).astype(np.uint8))


def strisce(rng, n=1024):
    """2 m of the bank's walls: bands of dark granite, 37 cm, and of white, 13 cm."""
    im = np.zeros((n, n, 3), np.float32)
    h = n // 4
    y = np.arange(n) % h
    im[y < 188] = (104, 112, 124)
    im[y >= 188] = (208, 208, 204)
    im[(y < 3) | ((y >= 186) & (y < 189))] *= 0.7
    for r in range(4):
        for x in ((r * 230 + 90) % n, (r * 230 + 602) % n):
            im[r * h:r * h + 188, x:x + 3] *= 0.75
    im += (11 * _noise(n, rng, 0.7) + 4 * _noise(n, rng, 12))[..., None]
    return Image.fromarray(np.clip(im, 0, 255).astype(np.uint8))


def files(rng, *extra):
    make = {"lastre": lastre, "cotto": cotto, "granito": granito, "rosso": rosso, "travertino": travertino, "strisce": strisce}
    return {**fc.files(rng), **{k: make[k](rng) for k in extra}}


def materials(*extra):
    def mats(group, rel):
        t = lambda k: f"/levels/{LEVEL_NAME}/{rel}/t_{group}_{k}.png"
        return fc.materials(group, rel) + [
            bng.material(f"mp_{group}_{k}", color_map=t(k), roughness=0.8, vert_color=True, ground_type="ASPHALT") for k in extra]
    return mats


class Paving(Extra):
    """The level's own paved triangles inside POLY (level coordinates), laid again in another paving at the same height.
    take(root) must come before the kit's run_step."""
    F = FRAME
    TAKES = ("mp_road_asphalt", "mp_road_sett", "mp_hard_sett", "mp_hard_asphalt")
    MAT, TILE, AXIS, POLY = LASTRE, 4.0, (1.0, 0.0), None
    REACH = 0.0                       # m: the same all round, where POLY's own ends do not matter
    ALONG = None                      # (a, b): between these two points POLY reaches under the houses beside the street
    parts = ()

    @classmethod
    def take(cls, root):
        """The big triangles of the old paving go under the houses: cut at the facade their old half would stay and shine
        through, so between ALONG's ends everything within 3 m of POLY is taken too."""
        poly = cls.POLY.buffer(cls.REACH)
        if cls.ALONG:
            poly = poly.union(poly.buffer(3.0).intersection(LineString(cls.ALONG).buffer(30.0, cap_style="flat")))
        cls.parts = bk.take_ground(root, poly, cls.TAKES)

    @classmethod
    def fill(cls, root, up=0.05, node=1.0, others=()):
        """What of POLY the level (and the pavings `others`) leaves to the bare terrain is paved too, `up` m above the ground."""
        have = [p for c in (cls, *others) for p in c.parts if len(p)]
        q = shapely.polygons(np.concatenate(have)[:, [0, 1, 2, 0], :2]) if have else []
        rest = cls.POLY.difference(shapely.unary_union(q).buffer(0.01)) if len(q) else cls.POLY
        m, g = kit.Mesh(Frame((0.0, 0.0), (1.0, 0.0))), Ground(root, f"levels/{LEVEL_NAME}")
        drape(m, rest, lambda x, y: float(g(x, y)), cls.MAT, up, node=node)
        if cls.MAT in m.parts:
            cls.parts = [*cls.parts, np.asarray(m.parts[cls.MAT][0], float).reshape(-1, 3, 3)]

    def build(self, A, g):
        t = np.array(self.AXIS) / np.hypot(*self.AXIS)
        R = np.array([[t[0], -t[1]], [t[1], t[0]]])
        for tri in self.parts:
            Q, N, T, C = self.m.parts.setdefault(self.MAT, ([], [], [], []))
            n = bng.flat_normals_soup(tri.reshape(-1, 3)).reshape(-1, 3, 3)
            Q.extend(tri)
            N.extend(np.where(n[..., 2:] < 0, -n, n))
            T.extend((tri[:, :, :2] - np.array(ORIGIN)) @ R / self.TILE)
            C.extend(np.ones((len(tri), 3, 4)))


class Surface:
    """The height of the paving triangles `parts` (Paving.parts) in FRAME, of the ground g where there is none."""

    def __init__(self, parts, g):
        self.T = np.concatenate([p for p in parts if len(p)]) if any(len(p) for p in parts) else np.zeros((0, 3, 3))
        self.g = g
        self.tree = shapely.STRtree(shapely.polygons(self.T[:, [0, 1, 2, 0], :2] - np.array(ORIGIN)) if len(self.T) else [])

    def __call__(self, u, v):
        z = [self.g(u, v)]
        for i in self.tree.query(shapely.Point(u, v), predicate="intersects"):
            t = self.T[i]
            n = np.cross(t[1] - t[0], t[2] - t[0])
            if abs(n[2]) > 1e-6:
                h = t[0, 2] - ((u + ORIGIN[0] - t[0, 0]) * n[0] + (v + ORIGIN[1] - t[0, 1]) * n[1]) / n[2]
                if abs(h - z[0]) < 1.5:
                    z.append(float(h))
        return max(z)


def paved_area(root, poly, mats=("mp_road_asphalt", "mp_road_sett", "mp_hard_asphalt", "mp_hard_sett", "mp_sidewalk")):
    """The plan area inside poly (level coordinates) the level's own road surfaces cover."""
    zi = bng.LevelFiles(root)
    out = []
    for f in zi.namelist():
        if not f.endswith("items.level.json") or "/MissionGroup/roads/" not in f:
            continue
        for ln in zi.read(f).decode("utf-8").splitlines():
            o = json.loads(ln) if ln.strip() else {}
            sn = o.get("shapeName", "").lstrip("/")
            pos = np.asarray(o.get("position", [0, 0, 0]), float)
            if o.get("class") != "TSStatic" or not sn.endswith(".dae") or sn.endswith(bk.COL) or sn not in zi.NameToInfo or poly.distance(shapely.Point(pos[:2])) > 800.0:
                continue
            V, _, _, _, parts, _ = fr.parse_near(zi.read(sn).decode("utf-8"))
            for mat, ix in parts:
                if mat in mats:
                    tri = (V + pos)[ix[:, 0]].reshape(-1, 3, 3)[:, [0, 1, 2, 0], :2]
                    q = shapely.polygons(tri)
                    out.extend(q[(shapely.area(q) > 1e-6) & shapely.intersects(q, poly)])
    return shapely.unary_union([shapely.make_valid(q) for q in out]).buffer(0.02) if out else Polygon()


def cut_walls(root, poly):
    """The low walls of the survey (group walls, which the kit's run_step leaves alone) inside poly, drawn and collision shapes."""
    zi, new, n = bng.LevelFiles(root), {}, 0
    for f in zi.namelist():
        if not f.endswith("/MissionGroup/walls/items.level.json"):
            continue
        for ln in zi.read(f).decode("utf-8").splitlines():
            o = json.loads(ln) if ln.strip() else {}
            sn = o.get("shapeName", "").lstrip("/")
            pos = np.asarray(o.get("position", [0, 0, 0]), float)
            if o.get("class") != "TSStatic" or not sn.endswith(".dae") or sn not in zi.NameToInfo or poly.distance(shapely.Point(pos[:2])) > 800.0:
                continue
            text, k, _ = dr.rewrite_dae(zi.read(sn).decode("utf-8"), pos, lambda c: shapely.contains_xy(poly, c[..., 0], c[..., 1]))
            if k:
                new[sn], n = text.encode("utf-8"), n + k
    bk._rewrite(zi, new)
    print(f"chiasso: {n} triangles of the survey's low walls taken out", flush=True)
    return n


def paint_terrain(root, polys, layer="Asphalt"):
    """The terrain's `layer` under the plan polygons (level coordinates): no grass grows through what is laid there."""
    import walls as pw
    from cadenazzo_strada import write
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    name = f"{lv}/theTerrain.ter"
    if name not in zi.NameToInfo:
        return 0
    g = Ground(root, lv)
    data = zi.read(name)
    n, _, lay, names = pw.read_ter(data)
    if layer not in names:
        return 0
    lay, k = np.array(lay).reshape(n, n), 0
    for poly in polys:
        a, b, c, d = poly.bounds
        i0, i1, j0, j1 = int((a - g.x0) / g.sq), int((c - g.x0) / g.sq) + 2, int((b - g.y0) / g.sq), int((d - g.y0) / g.sq) + 2
        yy, xx = np.mgrid[max(j0, 0):min(j1, n), max(i0, 0):min(i1, n)]
        on = shapely.contains_xy(poly, xx * g.sq + g.x0, yy * g.sq + g.y0)
        lay[yy[on], xx[on]] = names.index(layer)
        k += int(on.sum())
    p = 5 + 2 * n * n
    write(zi, {name: data[:p] + lay.astype(np.uint8).tobytes() + data[p + n * n:]})
    print(f"chiasso: {k} squares of terrain paved", flush=True)
    return k


__all__ = ["text"]
