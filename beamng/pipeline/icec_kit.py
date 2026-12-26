"""The pieces shared by the parts of the school of commerce of Bellinzona and its surroundings modelled by hand (icec.py).

One frame for everything: u = level x - 10600 (east), v = level y - 22700 (north), z absolute. Every building stands
askew to it, so it is drawn on a Bar: its own line o -> to with s along it and w to its left, both in metres. The
heights are those of the laser survey (swissSURFACE3D), read on the grid of each Bar. Houses, windows and signs come
from cadenazzo_kit and stazioni_kit.
"""
import math

import bng
import cadenazzo_kit as cad
import case_kit as ck
import numpy as np
import shapely
import stazioni_kit as sk
from case_kit import PLASTER, ROOF, ROOF_TILE, TEGOLE_MEAN, Frame, tint
from config import LEVEL_NAME
from PIL import Image, ImageDraw, ImageFilter
from shapely.geometry import Polygon, box
from stazioni_kit import METAL, Side, pl

ORIGIN = (10600.0, 22700.0)
FRAME = Frame(ORIGIN, (ORIGIN[0] + 1.0, ORIGIN[1]))
SEDUM, SLABS, CONCRETE, STONE = "mp_kit_sedum", "mp_kit_lastre", "mp_kit_beton", "mp_kit_sasso"
ZINC = (62, 63, 66)               # the dark standing-seam metal of the new wing
CONC = (186, 182, 172)


class Bar:
    def __init__(self, o, to):
        self.o = np.array(o, float) - ORIGIN
        d = np.array(to, float) - ORIGIN - self.o
        self.t = d / np.hypot(*d)
        self.n = np.array([-self.t[1], self.t[0]])

    def p(self, s, w):
        return tuple(self.o + s * self.t + w * self.n)

    def P(self, s, w, z):
        return (*self.p(s, w), z)

    def quad(self, s0, s1, w0, w1):
        """The outline of a rectangle, counterclockwise."""
        return [self.p(s0, w0), self.p(s1, w0), self.p(s1, w1), self.p(s0, w1)]

    def poly(self, pts):
        return [self.p(*q) for q in pts]

    def sides(self, s0, s1, w0, w1):
        """right (w0, s rises), far end (s1), left (w1, s falls), near end (s0): seen from outside, left to right."""
        c = self.quad(s0, s1, w0, w1)
        return [Side(c[i], c[(i + 1) % 4]) for i in range(4)]

    def box(self, m, s0, s1, w0, w1, z0, z1, col, mat=METAL, top=True, bottom=False):
        P = self.quad(s0, s1, w0, w1)
        m.ring(mat, P, z0, z1, col, 2.0)
        if top:
            m.poly_flat(mat, P, z1, True, col, 2.0)
        if bottom:
            m.poly_flat(mat, P, z0, False, col, 2.0)

    def plane(self, m, mat, pts, col, tile=4.0, down=False):
        """A sloped flat piece of roof over the points (s, w, z)."""
        W = [m.F.W(*self.P(*q)) for q in pts]
        nn = np.cross(W[1] - W[0], W[2] - W[0])
        nn = nn * (1 if (nn[2] > 0) != down else -1)
        sl = math.hypot(1.0, (pts[2][2] - pts[1][2]) / max(abs(pts[2][1] - pts[1][1]), 0.01))
        uv = [(q[0] / tile, q[1] * sl / tile) for q in pts]
        for j in range(1, len(W) - 1):
            m.tri(mat, [W[0], W[j], W[j + 1]], nn, [uv[0], uv[j], uv[j + 1]], col)

    def slope(self, m, s0, s1, w0, z0, w1, z1, col, th=0.2, trim=(104, 84, 70), ends=(True, True)):
        """A tiled pitch from the eaves (w0, z0) up to (w1, z1), with its boards and its underside."""
        q = [(s0, w0, z0), (s1, w0, z0), (s1, w1, z1), (s0, w1, z1)]
        self.plane(m, ROOF, q, tint(col, TEGOLE_MEAN), ROOF_TILE)
        self.plane(m, PLASTER, [(s, w, z - th) for s, w, z in q], pl(trim), down=True)
        c = [self.P(*x) for x in q]
        lo = [self.P(s, w, z - th) for s, w, z in q]
        out = -1 if w1 > w0 else 1
        m.face(PLASTER, lo[0], lo[1], c[1], c[0], (*(out * self.n), 0), pl(trim))
        for e, i, j, k in ((ends[0], 0, 3, -1), (ends[1], 1, 2, 1)):
            if e:
                m.face(PLASTER, lo[i], lo[j], c[j], c[i], (*(k * self.t), 0), pl(trim))

    def gutter(self, d, s0, s1, w, z, col=(112, 92, 78)):
        d.tube(METAL, [d.F.W(*self.P(s0, w, z)), d.F.W(*self.P(s1, w, z))], 0.08, col, 6)

    def stepped_roof(self, m, d, s0, s1, low, high, col, step=(150, 130, 112), chunks=None):
        """The roof of the school's old houses: two pitches that do not meet. low / high: ((w, z) eaves, (w, z) top);
        between their tops the upright strip looks to the low pitch. chunks: [(s0, s1, colour)] of other tiles."""
        cs = chunks or [(s0, s1, col)]
        for i, (a, b, c) in enumerate(cs):
            for (wa, za), (wb, zb) in (low, high):
                self.slope(m, a, b, wa, za, wb, zb, c, ends=(i == 0, i == len(cs) - 1))
        (_, _), (wl, zl) = low
        (we, _), (wh, zh) = high
        k = 1 if we > wh else -1
        m.face(PLASTER, self.P(s0, wh, zl - 0.4), self.P(s1, wh, zl - 0.4), self.P(s1, wh, zh - 0.02), self.P(s0, wh, zh - 0.02), (*(-k * self.n), 0), pl(step))
        d.tube(ROOF, [d.F.W(*self.P(s0, wh, zh)), d.F.W(*self.P(s1, wh, zh))], 0.1, tint(col, TEGOLE_MEAN), 6)
        for w, z in (low[0], high[0]):
            self.gutter(d, s0, s1, w, z - 0.1)

    def gable(self, m, s, k, w0, w1, z0, line, col, d=None, ribs=None, mat=PLASTER):
        """An end wall at s looking along k * t, its top along `line` [(w, z)]; ribs (z, colour): upright battens over z."""
        g = Polygon([(w0, z0), (w1, z0), *[(w, z) for w, z in line[::-1]]]).buffer(0)
        sd = Side(self.p(s, w0), self.p(s, w1)) if k > 0 else Side(self.p(s, w1), self.p(s, w0))
        f = (lambda w: w - w0) if k > 0 else (lambda w: w1 - w)
        G = shapely.transform(g, lambda c: np.stack([f(c[:, 0]), c[:, 1]], 1))
        if d is not None and ribs:
            zr, c = ribs
            top = lambda x: float(G.intersection(box(x - 0.01, z0, x + 0.01, 999)).bounds[3])
            for x in np.arange(0.3, sd.L - 0.1, 0.62):
                if top(x) > zr + 0.2:
                    sd.box(d, x - 0.05, x + 0.05, zr, top(x) - 0.05, pl(c), 0.05)
        return sd, G


def ground(root):
    """height(u, v) of the terrain or of the paved surface on it."""
    import markings_net
    from breno import Ground
    from road_mesh import TriSurface
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    g = Ground(root, lv)
    T = []
    for grp in ("surfaces", "sidewalks"):
        f = f"{lv}/main/MissionGroup/roads/{grp}/items.level.json"
        if f in zi.NameToInfo:
            for t in markings_net.shape_tris(zi, lv, markings_net.read_items(zi, f)).values():
                c = t.mean(1) - np.array([*ORIGIN, 0.0])
                T.append(markings_net.up_faces(t[(c[:, 0] > -330) & (c[:, 0] < 290) & (abs(c[:, 1] + 60) < 220)]))
    S = TriSurface(np.concatenate(T)) if T and sum(map(len, T)) else None

    def height(u, v):
        x, y = ORIGIN[0] + float(u), ORIGIN[1] + float(v)
        z = float(g(x, y))
        if S is not None:
            h = S.height(x, y, "near", np.array([z + 0.3]))[0]
            if np.isfinite(h) and abs(h - z) < 1.6:
                return float(h)
        return z
    return height


def drape(d, P, z, mat, col, up=0.03, node=4.0, tile=4.0):
    """A thin sheet on the ground over the outline P (paving, painted lines), following z(u, v)."""
    g = Polygon(P).buffer(0)
    x0, y0, x1, y1 = g.bounds
    for x in np.arange(math.floor(x0 / node) * node, x1, node):
        for y in np.arange(math.floor(y0 / node) * node, y1, node):
            for q in sk._polys(g.intersection(box(x, y, x + node, y + node))):
                for t in shapely.constrained_delaunay_triangles(q).geoms:
                    c = np.array(t.exterior.coords)[:3]
                    d.tri(mat, [d.F.W(a, b, z(a, b) + up) for a, b in c], (0, 0, 1), [(a / tile, b / tile) for a, b in c], col)


def line(d, a, b, z, w=0.12, col=(236, 236, 232), up=0.045):
    a, b = np.array(a, float), np.array(b, float)
    t = (b - a) / np.hypot(*(b - a))
    n = np.array([-t[1], t[0]]) * w / 2
    drape(d, [a - n, b - n, b + n, a + n], z, METAL, col, up)


# ------------------------------------------------------------------ pictures
def _noise(n, rng, blur):
    a = Image.fromarray((rng.random((n, n)) * 255).astype(np.uint8))
    b = Image.new("L", (3 * n, 3 * n))
    for i in range(9):
        b.paste(a, ((i % 3) * n, (i // 3) * n))
    f = np.asarray(b.filter(ImageFilter.GaussianBlur(blur)).crop((n, n, 2 * n, 2 * n)), float)
    return (f - f.mean()) / max(f.std(), 1e-6)


def sedum_tile(rng, n=512):
    k = 0.6 * _noise(n, rng, 14) + 0.5 * _noise(n, rng, 2.2) + 0.25 * _noise(n, rng, 0.8)
    a = np.array([134, 130, 78.0]) + k[..., None] * np.array([17, 14, 11.0])
    red = np.clip(_noise(n, rng, 8) - 1.1, 0, 1)[..., None]
    return Image.fromarray(np.clip(a * (1 - red * 0.5) + red * 0.5 * np.array([150, 96, 60]), 0, 255).astype(np.uint8))


def slabs_tile(rng, n=1024):
    """Broken gneiss slabs of the yard (opus incertum), 4 m a tile."""
    q = rng.random((34, 2)) * n
    y, x = np.mgrid[0:n, 0:n].astype(np.float32)
    d1, d2, who = np.full((n, n), 1e9, np.float32), np.full((n, n), 1e9, np.float32), np.zeros((n, n), int)
    for i, (a, b) in enumerate(q):
        dx, dy = np.abs(x - a), np.abs(y - b)
        r = np.hypot(np.minimum(dx, n - dx), np.minimum(dy, n - dy))
        near = r < d1
        d2 = np.where(near, d1, np.minimum(d2, r))
        who = np.where(near, i, who)
        d1 = np.minimum(d1, r)
    c = np.array([152, 154, 152.0]) + rng.uniform(-16, 14, (34, 1)) + rng.uniform(-3, 3, (34, 3))
    a = c[who] + 7 * _noise(n, rng, 1.2)[..., None] + 5 * _noise(n, rng, 20)[..., None]
    a[d2 - d1 < 7] = (112, 110, 102)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def concrete_tile(rng, n=512):
    a = np.full((n, n, 3), 232.0) + 5 * _noise(n, rng, 22)[..., None] + 3 * _noise(n, rng, 1.0)[..., None]
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    for y in (0, 256):
        d.line([(0, y), (n, y)], fill=(204, 203, 199), width=2)
    d.line([(0, 0), (0, n)], fill=(204, 203, 199), width=2)
    for x in (128, 384):
        for y in (64, 192, 320, 448):
            d.ellipse([x - 4, y - 4, x + 4, y + 4], fill=(176, 175, 170))
    return im


def louvre(w, h, frame=(196, 198, 200), slat=(170, 173, 176), open_=0.0, step=9):
    """A tall window behind its grey slatted blind, down to `open_` of its height from below."""
    im = Image.new("RGBA", (w, h), (34, 38, 44, 255))
    d = ImageDraw.Draw(im)
    for y in range(0, int(h * (1 - open_)), step):
        d.rectangle([0, y, w, y + step - 4], fill=slat)
        d.line([(0, y), (w, y)], fill=tuple(min(255, c + 22) for c in slat), width=1)
        d.line([(0, y + step - 4), (w, y + step - 4)], fill=tuple(int(c * 0.6) for c in slat), width=1)
    d.rectangle([0, 0, w - 1, h - 1], outline=frame, width=7)
    return im


def files_of(A, rng):
    out = cad.files_of(A, rng)
    out.update(sedum=sedum_tile(rng), lastre=slabs_tile(rng), beton=concrete_tile(rng))
    return out


def materials(group, rel):
    t = lambda k: f"/levels/{LEVEL_NAME}/{rel}/t_{group}_{k}.png"
    return cad.materials(group, rel) + [
        bng.material(f"mp_{group}_sedum", color_map=t("sedum"), roughness=1.0, vert_color=True, ground_type="GRASS"),
        bng.material(f"mp_{group}_lastre", color_map=t("lastre"), roughness=0.85, vert_color=True, ground_type="ASPHALT"),
        bng.material(f"mp_{group}_beton", color_map=t("beton"), roughness=0.9, vert_color=True, ground_type="ASPHALT"),
    ]


def atlas(size=2048):
    return ck.dr.Atlas(size)


# ------------------------------------------------------------------ what icec.py runs
GROUND = [None]                    # icec.py puts the height function here


def geom(P):
    return P if hasattr(P, "geom_type") else Polygon(P)


def edificio(name, P, zlo, zhi, draw, prop=1.5):
    """The class case_kit.run_step wants: outline P (frame, points or a shape; the old pieces between zlo and zhi go), draw(m, d, A, z)."""
    class E:
        F = FRAME
        ZLO, ZHI = zlo, zhi

        def outline(self):
            return geom(P).buffer(0.9, join_style="mitre")

        def prop_outline(self):
            return geom(P).buffer(prop, join_style="mitre")

        def build(self, A, g):
            draw(self.m, self.d, A, GROUND[0])
    E.__name__ = name
    return E
