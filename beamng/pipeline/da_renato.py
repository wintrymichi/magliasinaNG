"""Ristorante Da Renato, Magliaso (Via Cantonale 66): the restaurant as michi's photos show it (v3.2, 2026-12-17).

The level had it as two generic buildings of swissBUILDINGS3D: a one-storey wing along the car park with a sloping
canopy roof on posts and the parody sign "Da Renata" of shopfronts.py, and a pink two-storey house with a balcony at
its north-east end. michi sent three photos of the real place ("rendilo uguale alle foto, vai a fondo"); everything
here is placed by hand in a frame along the façades (u along the front from its south-west corner, v out towards the
car park, z up):

- the wing (u 0.6-24.3): salmon plastered pillars on light grey bases and granite plinths, low cream walls with a
  granite ledge and granite troughs with shrubs between them, dark window bands with a maroon band over them, the
  entrance (red frames, granite steps, a hand rail, a canopy), the light wood panel at the north-east end, a flat
  roof with a grey fascia, the white sign box "DA RENATO / RISTORANTE - PIZZERIA - BAR" on two steel brackets over
  the entrance, the pink take-away poster, the menu case and the wall lamps on the pillars;
- the house (u 26.6-35.5): grey ground floor, pale yellow upper floor, grey corner pilasters and eaves band, the tall
  narrow window and the one with the green roller blind, the glass shop front with its sliding doors, the menu case,
  the vertical letters "DA RENATO" on the right pilaster and the red Swisslos board on the pavement;
- the roofs of both houses take tiles (the photos), not sheet metal.

The old pieces are cut out of the merged building shapes (every geometry of the DAE, also the far ones of lod) by
the centroid of each triangle: the wing below CUT_Z, and in front of the house's front wall. shopfronts.py leaves
the place out (shopfronts.HANDMADE).

A finishing step (after photo_details, before lod); alone: python build_level.py --finish da_renato. Not idempotent
(the cut would find nothing, the new shape would be added again): it refuses a level that has the shape.
"""
import json, math, os, re, time, zipfile
import numpy as np
import shapely
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import bng
import optimize_level
from config import LEVEL_NAME

O = np.array([787.5, -1060.4])           # south-west end of the front line (level coordinates)
T = np.array([0.8192, 0.5736])           # along the front (azimuth 35 deg)
N = np.array([0.5736, -0.8192])          # out of the front, towards the car park
GROUP = "da_renato"
OSM_ID = "n4269527202"                   # the restaurant's point in OSM (named "Da Renata" there)
CUT_Z = 305.5                            # the wing's old pieces under this
WING = (0.6, 24.3)                       # u of the wing
HOUSE = (26.6, 35.5)                     # u of the house's front
ZS = 304.35                              # the wing's soffit
ROOF_TILE = 4.0                         # m per repeat of t_renato_roof
ZR = 304.80                              # the wing's roof top
EAVE = 307.65                            # the house's wall top under the eaves
GROUND = [(0, 301.55), (4, 301.49), (8, 301.39), (12, 301.31), (16, 301.22), (20, 301.13), (24, 301.05),
          (28, 300.95), (32, 300.82), (36, 300.72), (40, 300.6)]
INTER = "/usr/share/fonts/opentype/inter/Inter-Medium.otf"
INTER_L = "/usr/share/fonts/opentype/inter/Inter-Regular.otf"
INTER_B = "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"

# colours (sRGB) from the photos
SALMON = (236, 140, 96)
PILLAR_BASE = (206, 203, 194)
CREAM = (224, 219, 203)
MAROON = (112, 40, 36)
FASCIA = (214, 214, 210)
SOFFIT = (196, 192, 184)
YELLOW = (240, 226, 136)
GREY = (200, 198, 190)
DARK = (58, 60, 62)
ALU = (178, 180, 182)
RED_FRAME = (158, 30, 28)
ROOF = (128, 126, 120)


def gz(u):
    return float(np.interp(u, *zip(*GROUND)))


def W(u, v, z):
    """Level coordinates of frame points."""
    u, v, z = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float), np.asarray(z, float))
    xy = O + u[..., None] * T + v[..., None] * N
    return np.concatenate([xy, z[..., None]], -1)


def _back(u):
    """v of the house's front wall behind the wing (it runs at 15 degrees to the wing's front)."""
    return -6.19 - (u - 3.72) * 0.2803


class Mesh:
    """Quads and boxes in the frame, by material, with colours (sRGB 0-255) and world-scale uvs."""

    def __init__(self):
        self.parts = {}

    def tri(self, mat, P, n, uv, col):
        P = np.asarray(P, float)
        nn = np.cross(P[1] - P[0], P[2] - P[0])
        if np.dot(nn, n) < 0:
            P, uv = P[[0, 2, 1]], np.asarray(uv)[[0, 2, 1]]
        d = self.parts.setdefault(mat, ([], [], [], []))
        d[0].append(P); d[1].append(np.repeat(np.asarray(n, float)[None] / np.linalg.norm(n), 3, 0))
        d[2].append(np.asarray(uv, float)); d[3].append(np.repeat(np.asarray([*col, 255], float)[None] / 255.0, 3, 0))

    def quad(self, mat, P, n, uv, col):
        """P: 4 world corners in order round the quad; n: the outward normal (world)."""
        self.tri(mat, [P[0], P[1], P[2]], n, [uv[0], uv[1], uv[2]], col)
        self.tri(mat, [P[0], P[2], P[3]], n, [uv[0], uv[2], uv[3]], col)

    def face(self, mat, a, b, c, d, nf, col, tile=1.0, uvs=None):
        """A planar quad of frame points (u, v, z); nf the outward normal in the frame; uvs (4, 2) or world uvs."""
        Fp = [W(*p) for p in (a, b, c, d)]
        n2 = nf[0] * T + nf[1] * N
        n = np.array([n2[0], n2[1], nf[2]])
        if uvs is None:
            ax = np.array(nf, float)
            if abs(ax[2]) > 0.7:
                uvs = [(p[0] / tile, p[1] / tile) for p in (a, b, c, d)]
            elif abs(ax[1]) > abs(ax[0]):
                uvs = [(p[0] / tile, p[2] / tile) for p in (a, b, c, d)]
            else:
                uvs = [(p[1] / tile, p[2] / tile) for p in (a, b, c, d)]
        self.quad(mat, Fp, n, uvs, col)

    def box(self, mat, u0, u1, v0, v1, z0, z1, col, tile=1.0, skip=(), front_uv=None, cols=None):
        """An axis box of the frame. skip: faces left out ('-u', '+u', '-v', '+v', '-z', '+z').
        front_uv: (4, 2) uvs of the +v face (u0,z0 u1,z0 u1,z1 u0,z1)."""
        c = lambda k: (cols or {}).get(k, col)
        if "+v" not in skip:
            self.face(mat, (u0, v1, z0), (u1, v1, z0), (u1, v1, z1), (u0, v1, z1), (0, 1, 0), c("+v"), tile, front_uv)
        if "-v" not in skip:
            self.face(mat, (u1, v0, z0), (u0, v0, z0), (u0, v0, z1), (u1, v0, z1), (0, -1, 0), c("-v"), tile)
        if "+u" not in skip:
            self.face(mat, (u1, v1, z0), (u1, v0, z0), (u1, v0, z1), (u1, v1, z1), (1, 0, 0), c("+u"), tile)
        if "-u" not in skip:
            self.face(mat, (u0, v0, z0), (u0, v1, z0), (u0, v1, z1), (u0, v0, z1), (-1, 0, 0), c("-u"), tile)
        if "+z" not in skip:
            self.face(mat, (u0, v0, z1), (u1, v0, z1), (u1, v1, z1), (u0, v1, z1), (0, 0, 1), c("+z"), tile)
        if "-z" not in skip:
            self.face(mat, (u0, v1, z0), (u1, v1, z0), (u1, v0, z0), (u0, v0, z0), (0, 0, -1), c("-z"), tile)

    def poly_flat(self, mat, pts, z, up, col, tile=1.0):
        """A flat convex polygon of frame (u, v) points at height z (fan)."""
        for i in range(1, len(pts) - 1):
            P = [W(p[0], p[1], z) for p in (pts[0], pts[i], pts[i + 1])]
            self.tri(mat, P, (0, 0, 1 if up else -1), [(p[0] / tile, p[1] / tile) for p in (pts[0], pts[i], pts[i + 1])], col)

    def tube(self, mat, pts, r, col, k=8):
        """A round tube along world points."""
        pts = np.asarray(pts, float)
        for a, b in zip(pts[:-1], pts[1:]):
            d = (b - a) / np.linalg.norm(b - a)
            e1 = np.cross(d, [0, 0, 1.0]) if abs(d[2]) < 0.9 else np.cross(d, [1.0, 0, 0])
            e1 /= np.linalg.norm(e1)
            e2 = np.cross(d, e1)
            for i in range(k):
                a0, a1 = 2 * math.pi * i / k, 2 * math.pi * (i + 1) / k
                r0 = r * (math.cos(a0) * e1 + math.sin(a0) * e2)
                r1 = r * (math.cos(a1) * e1 + math.sin(a1) * e2)
                n = (r0 + r1) / 2
                self.quad(mat, [a + r0, b + r0, b + r1, a + r1], n, [(0, 0), (1, 0), (1, 1), (0, 1)], col)

    def blob(self, mat, c, r, col, rng, k=7):
        """A shrub: a lumpy ball (world centre c, radii r)."""
        th = np.linspace(0, math.pi, k)
        ph = np.linspace(0, 2 * math.pi, 2 * k - 1)
        R = 1 + 0.18 * rng.standard_normal((k, 2 * k - 1))
        R[:, -1] = R[:, 0]
        R[0, :], R[-1, :] = R[0, 0], R[-1, 0]
        P = np.stack([np.sin(th)[:, None] * np.cos(ph)[None] * R, np.sin(th)[:, None] * np.sin(ph)[None] * R,
                      np.cos(th)[:, None] * R * 0.8], -1) * np.asarray(r) + np.asarray(c)
        for i in range(k - 1):
            for j in range(2 * k - 2):
                q = [P[i, j], P[i + 1, j], P[i + 1, j + 1], P[i, j + 1]]
                n = np.mean(q, 0) - c
                uv = [(j / 3, i / 3), (j / 3, (i + 1) / 3), ((j + 1) / 3, (i + 1) / 3), ((j + 1) / 3, i / 3)]
                shade = 0.85 + 0.3 * rng.random()
                self.quad(mat, q, n, uv, tuple(min(255, int(x * shade)) for x in col))

    def builder(self, origin):
        mb = bng.MeshBuilder()
        for mat, (P, Nn, UV, C) in self.parts.items():
            if not P:                           # a material asked for and never drawn on (a tile of a Ticino zone)
                continue
            V = np.concatenate(P).reshape(-1, 3)
            mb.add(mat, V, uvs=np.concatenate(UV).reshape(-1, 2), normals=np.concatenate(Nn).reshape(-1, 3),
                   colors=np.concatenate(C).reshape(-1, 4))
        return mb


# ------------------------------------------------------------------ textures
class Atlas:
    """One 2048 px texture with the sign, the poster, the menus, the letters; cells by name -> uv box."""

    def __init__(self, size=2048):
        self.S = size
        self.im = Image.new("RGBA", (size, size), (255, 255, 255, 255))
        self.cells = {}
        self.x = self.y = self.row = 0

    def put(self, name, img):
        w, h = img.size
        if self.x + w > self.S:
            self.x, self.y, self.row = 0, self.y + self.row + 4, 0
        self.im.paste(img, (self.x, self.y))
        S = self.S
        self.cells[name] = (self.x / S, 1 - (self.y + h) / S, (self.x + w) / S, 1 - self.y / S)
        self.x += w + 4
        self.row = max(self.row, h)

    def uv(self, name, flip=False):
        u0, v0, u1, v1 = self.cells[name]
        e = 1.5 / self.S
        u0, v0, u1, v1 = u0 + e, v0 + e, u1 - e, v1 - e
        return [(u1, v0), (u0, v0), (u0, v1), (u1, v1)] if flip else [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]


def _font(path, px):
    try:
        return ImageFont.truetype(path, px)
    except OSError:
        return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", px)


def _ctext(d, box, s, font, fill, spacing=0):
    x0, y0, x1, y1 = box
    if spacing:
        ws = [d.textlength(c, font=font) for c in s]
        tw = sum(ws) + spacing * (len(s) - 1)
        x = (x0 + x1 - tw) / 2
        for c, w in zip(s, ws):
            d.text((x, (y0 + y1) / 2), c, font=font, fill=fill, anchor="lm")
            x += w + spacing
        return
    d.text(((x0 + x1) / 2, (y0 + y1) / 2), s, font=font, fill=fill, anchor="mm")


def _lambda(s):
    """The sign's A has no crossbar."""
    return s.replace("A", "\u039b")


def _feld(d, x, y, s):
    """The small brewery mark at both ends of the sign: two towers over a name."""
    g = (70, 70, 70)
    d.rectangle([x - 10 * s, y - 34 * s, x - 4 * s, y - 16 * s], fill=g)
    d.rectangle([x + 4 * s, y - 34 * s, x + 10 * s, y - 16 * s], fill=g)
    d.polygon([(x - 12 * s, y - 16 * s), (x + 12 * s, y - 16 * s), (x, y - 26 * s)], fill=g)
    d.text((x, y - 6 * s), "FELDSCHLÖSSCHIN", font=_font(INTER_B, int(11 * s)), fill=g, anchor="mm")
    d.line([(x - 46 * s, y + 2 * s), (x + 46 * s, y + 2 * s)], fill=g, width=max(1, int(s)))


def gravel_roof(m=1024, seed=21):
    """Dark roof gravel, 4 m a tile (ROOF_TILE): stones of 1-3 cm in greys and browns over a dark bed, with
    metre-scale stains. The first version (mean 108, 1-pixel speckle over 3 m) read in the game as a light, flat
    slab from above: the speckle averages out in the mip levels and the light grey caught the sky."""
    r = np.random.default_rng(seed)

    def blur_noise(scale, amp, sd):
        g = np.random.default_rng(sd).standard_normal((m // scale + 3, m // scale + 3))
        g = np.concatenate([g[:-3, :-3]] * 2, 0)
        g = np.concatenate([g] * 2, 1)[: m // scale + 1, : m // scale + 1]
        g[-1], g[:, -1] = g[0], g[:, 0]                       # wrap so the tile repeats without a seam
        im = Image.fromarray(((g - g.min()) / np.ptp(g) * 255).astype(np.uint8)).resize((m, m), Image.BICUBIC)
        return (np.asarray(im, np.float32) / 255 - 0.5) * 2 * amp

    img = np.zeros((m, m, 3), np.float32) + [58, 57, 55]
    canvas = Image.fromarray(img.astype(np.uint8))
    d = ImageDraw.Draw(canvas)
    for _ in range(26000):
        cx, cy = r.random(2) * m
        rad = r.uniform(1.8, 4.5)
        t = r.normal(92, 22)
        warm = r.uniform(-6, 8)
        col = tuple(int(np.clip(v, 30, 170)) for v in (t + warm, t + warm * 0.4, t - warm * 0.6))
        for ox in (-m, 0, m):
            for oy in (-m, 0, m):
                if -6 < cx + ox < m + 6 and -6 < cy + oy < m + 6:
                    e = rad * r.uniform(0.7, 1.0)
                    d.ellipse([cx + ox - rad, cy + oy - e, cx + ox + rad, cy + oy + e], fill=col)
    a = np.asarray(canvas.filter(ImageFilter.GaussianBlur(0.7)), np.float32)
    a *= (1 + blur_noise(8, 0.16, seed + 1) + blur_noise(64, 0.06, seed + 2))[..., None]
    a += r.normal(0, 4, (m, m, 1))
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def sign_face(beer=True):
    """The sign face (3.8 x 0.85 m); beer: the brewery's mark at both ends (hand_signs.py draws it without)."""
    sw, sh = 1792, 400
    im = Image.new("RGBA", (sw, sh), (246, 246, 242, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, sw - 1, sh - 1], outline=(208, 208, 204), width=6)
    _ctext(d, (0, 30, sw, 230), _lambda("DA RENATA"), _font(INTER_B, 205), (62, 60, 58), spacing=12)
    _ctext(d, (0, 250, sw, 350), _lambda("RISTORANTE - PIZZERIA - BAR"), _font(INTER_L, 92), (62, 60, 58), spacing=4)
    if beer:
        _feld(d, 130, 330, 1.6)
        _feld(d, sw - 130, 330, 1.6)
    return im


def textures():
    """{file: PIL image} and the atlas cells."""
    rng = np.random.default_rng(66)
    A = Atlas()
    A.put("sign", sign_face())
    # the take-away poster on a pillar (0.62 x 0.95 m)
    im = Image.new("RGBA", (310, 476), (238, 206, 194, 255))
    d = ImageDraw.Draw(im)
    _ctext(d, (0, 20, 310, 60), _lambda("DA RENATA"), _font(INTER_B, 34), (70, 60, 58))
    _ctext(d, (0, 58, 310, 78), "RISTORANTE · PIZZERIA · BAR", _font(INTER_L, 13), (70, 60, 58))
    for i, s in enumerate(["TAKE AWAY", "CONSEGNA", "A DOMICILIO"]):
        _ctext(d, (0, 120 + 58 * i, 310, 170 + 58 * i), s, _font(INTER, 40), (60, 52, 50))
    _ctext(d, (0, 320, 310, 370), "11\u2070\u2070-13\u00b3\u2070   17-21", _font(INTER, 30), (60, 52, 50))
    d.ellipse([135, 410, 175, 450], outline=(90, 80, 78), width=3)
    A.put("poster", im)
    # a menu case (white frame, a printed menu)
    im = Image.new("RGBA", (180, 420), (240, 240, 238, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([12, 12, 168, 408], fill=(250, 250, 248), outline=(150, 150, 150), width=2)
    d.rectangle([30, 26, 150, 52], fill=(60, 60, 60))
    _ctext(d, (30, 26, 150, 52), _lambda("DA RENATA"), _font(INTER_B, 18), (250, 250, 250))
    for i in range(30):
        w = int(rng.integers(50, 110))
        d.line([(30, 70 + 11 * i), (30 + w, 70 + 11 * i)], fill=(110, 110, 110), width=2)
        d.line([(132, 70 + 11 * i), (150, 70 + 11 * i)], fill=(110, 110, 110), width=2)
    A.put("menu", im)
    # the vertical letters on the house (read from the top, letters turned) on alpha
    im = Image.new("RGBA", (1100, 160), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    _ctext(d, (0, 0, 1100, 160), _lambda("DA RENATA"), _font(INTER, 150), (66, 68, 70, 255), spacing=16)
    A.put("letters", im.rotate(-90, expand=True))
    # the Swisslos board
    im = Image.new("RGBA", (200, 420), (214, 30, 36, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([14, 8, 186, 150], fill=(230, 40, 44))
    d.rectangle([20, 14, 180, 44], fill=(250, 220, 30))
    _ctext(d, (20, 14, 180, 44), "Jackpots", _font(INTER_B, 22), (200, 20, 20))
    for i in range(3):
        d.rectangle([24, 56 + 30 * i, 176, 80 + 30 * i], fill=(250, 250, 250))
    _ctext(d, (14, 160, 186, 196), "SWISSLAS", _font(INTER_B, 28), (250, 250, 250))
    d.rectangle([20, 204, 180, 400], fill=(245, 200, 60))
    _ctext(d, (20, 210, 180, 250), "7x 1 milione", _font(INTER_B, 22), (150, 20, 20))
    d.rectangle([40, 260, 160, 380], fill=(90, 150, 80))
    A.put("swisslos", im)
    # the shop front's door stickers: the window seen from outside (dark, a lit room)
    im = Image.new("RGBA", (512, 380), (52, 56, 58, 255))
    d = ImageDraw.Draw(im)
    for i in range(6):
        x = 40 + 75 * i
        d.rectangle([x, 230, x + 40, 330], fill=(170, 165, 150))
        d.rectangle([x - 4, 220, x + 44, 232], fill=(196, 190, 176))
    d.rectangle([0, 0, 511, 60], fill=(70, 72, 72))
    d.ellipse([60, 90, 120, 150], outline=(240, 240, 240), width=4)
    _ctext(d, (140, 160, 380, 200), _lambda("DA RENATA   DA RENATA"), _font(INTER, 22), (230, 230, 230))
    im = im.filter(ImageFilter.GaussianBlur(1.2))
    A.put("shop_inside", im)
    # the red entrance door's inside (dark glass with a red frame painted in the texture)
    im = Image.new("RGBA", (256, 512), (46, 48, 50, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 255, 511], outline=RED_FRAME, width=18)
    d.line([(128, 0), (128, 511)], fill=RED_FRAME, width=14)
    d.rectangle([150, 220, 236, 300], fill=(210, 60, 50))
    A.put("door", im)
    files = {"t_renato_atlas.png": A.im}
    # tiling textures, 1 m (plaster 2 m)
    n = 512
    y, x = np.mgrid[0:n, 0:n]

    def noise(scale, amp, seed):
        r = np.random.default_rng(seed)
        g = r.standard_normal((n // scale + 2, n // scale + 2))
        im = Image.fromarray(((g - g.min()) / np.ptp(g) * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC)
        return (np.asarray(im, np.float32) / 255 - 0.5) * 2 * amp

    pl = 232 + noise(64, 6, 1) + noise(8, 3, 2) + rng.normal(0, 3, (n, n))
    files["t_renato_plaster.png"] = Image.fromarray(np.clip(np.repeat(pl[..., None], 3, -1), 0, 255).astype(np.uint8))
    base = np.array([196, 191, 183], np.float32)
    gr = base + noise(32, 10, 3)[..., None] + rng.normal(0, 7, (n, n, 1))
    spk = rng.random((n, n))
    gr[spk < 0.05] *= 0.45
    gr[spk > 0.97] = [238, 236, 232]
    files["t_renato_granite.png"] = Image.fromarray(np.clip(gr, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6))
    wd = np.zeros((n, n, 3), np.float32)
    board = (y // 77)
    tone = np.random.default_rng(5).normal(0, 9, 8)[np.clip(board, 0, 7)]
    grain = noise(4, 6, 6) * 0.5 + 6 * np.sin(x / 9.0 + noise(16, 3, 7))
    for k, c in enumerate((214, 178, 132)):
        wd[..., k] = c + tone + grain
    wd[(y % 77) < 3] *= 0.6
    files["t_renato_wood.png"] = Image.fromarray(np.clip(wd, 0, 255).astype(np.uint8))
    files["t_renato_roof.png"] = gravel_roof()
    files["t_renato_white.png"] = Image.new("RGB", (8, 8), (255, 255, 255))
    gl = np.zeros((64, 64, 3), np.float32) + [40, 46, 50]
    gl += np.linspace(14, -6, 64)[:, None, None]
    files["t_renato_glass.png"] = Image.fromarray(np.clip(gl, 0, 255).astype(np.uint8))
    lf = np.clip(170 + noise(6, 60, 8) + rng.normal(0, 25, (n, n)), 40, 255)
    files["t_renato_leaf.png"] = Image.fromarray(np.repeat(lf[..., None], 3, -1).astype(np.uint8))
    return files, A


PLASTER_MEAN, GRANITE_MEAN, WOOD_MEAN = 232.0, 190.0, 175.0


def tint(rgb, mean):
    """Vertex colour for a target sRGB colour on a texture of that mean."""
    return tuple(int(min(255, c * 255 / mean)) for c in rgb)


# ------------------------------------------------------------------ the new meshes
def build(A):
    m = Mesh()
    rng = np.random.default_rng(1966)
    P = lambda rgb: tint(rgb, PLASTER_MEAN)
    G = tint((200, 196, 188), GRANITE_MEAN)
    # ---- the wing
    u0, u1 = WING
    zg = gz((u0 + u1) / 2)
    pillars = [(1.2, 0.9), (3.4, 0.9), (5.6, 0.9), (7.8, 0.9), (10.0, 0.9), (13.5, 0.9), (17.4, 0.95), (21.3, 1.1)]
    entrance = (10.45, 13.05)
    VB, VG = -0.30, -0.22                      # the window band's plane, the low wall's back
    # flat roof over the whole wing and its overhang, the fascia, the soffit under the overhang
    roof = [[(u0, 0.95), (3.72, 0.95), (3.72, -5.3), (u0, -5.3)],
            [(3.72, 0.95), (u1 + 0.3, 0.95), (u1 + 0.3, _back(u1 + 0.3)), (3.72, -6.19)]]
    # a gravel roof inside a raised metal coping (the first version was the plaster texture tinted grey: from
    # above it read as a bare concrete slab), two vent units and a flue
    for poly in roof:
        m.poly_flat("mp_renato_roof", poly, ZR, True, (255, 255, 255), tile=ROOF_TILE)
    cop = (176, 178, 178)
    m.box("mp_renato_metal", u0 - 0.01, u1 + 0.31, 0.70, 0.97, ZR, ZR + 0.16, cop, skip=("-z",))
    m.box("mp_renato_metal", u0 - 0.01, u0 + 0.24, -5.3, 0.70, ZR, ZR + 0.16, cop, skip=("-z", "+v"))
    m.box("mp_renato_metal", u1 + 0.06, u1 + 0.31, _back(u1 + 0.3), 0.70, ZR, ZR + 0.16, cop, skip=("-z", "+v"))
    for uc, vc, w, d, h in ((7.0, -2.6, 1.1, 0.8, 0.7), (16.5, -4.2, 0.9, 0.9, 0.55)):
        m.box("mp_renato_metal", uc - w / 2, uc + w / 2, vc - d / 2, vc + d / 2, ZR, ZR + h, (150, 152, 150), skip=("-z",))
        m.box("mp_renato_metal", uc - w / 2 - 0.04, uc + w / 2 + 0.04, vc - d / 2 - 0.04, vc + d / 2 + 0.04, ZR + h,
              ZR + h + 0.05, (120, 122, 122), skip=())
    m.tube("mp_renato_metal", [W(12.6, -3.5, ZR), W(12.6, -3.5, ZR + 1.1)], 0.09, (200, 202, 204), k=10)
    m.box("mp_renato_metal", 12.48, 12.72, -3.62, -3.38, ZR + 1.1, ZR + 1.3, (60, 60, 60))
    m.box("mp_renato_plaster", u0, u1 + 0.3, VB, 0.95, ZS, ZR, P(FASCIA), skip=("-v", "+z"),
          cols={"-z": P(SOFFIT)})
    m.box("mp_renato_metal", u0 - 0.01, u1 + 0.31, 0.92, 0.97, ZR - 0.04, ZR + 0.06, ALU, skip=("-z",))
    # the north-east end wall (the passage to the yard) and the south-west end
    m.face("mp_renato_plaster", (u1, -12.0, gz(u1) - 0.3), (u1, VB, gz(u1) - 0.3), (u1, VB, ZS), (u1, -12.0, ZS),
           (1, 0, 0), P(CREAM), tile=2.0)
    m.face("mp_renato_plaster", (u1 + 0.3, _back(u1 + 0.3), ZS), (u1 + 0.3, 0.95, ZS), (u1 + 0.3, 0.95, ZR),
           (u1 + 0.3, _back(u1 + 0.3), ZR), (1, 0, 0), P(FASCIA), tile=2.0)
    m.face("mp_renato_plaster", (u0, VB, ZS), (u0, 0.95, ZS), (u0, 0.95, ZR), (u0, VB, ZR), (-1, 0, 0), P(FASCIA))
    # pillars: granite plinth, light grey base, salmon shaft
    for uc, w in pillars:
        a, b = uc - w / 2, uc + w / 2
        z0 = gz(uc) - 0.3
        m.box("mp_renato_granite", a - 0.02, b + 0.02, VB, 0.37, z0, gz(uc) + 0.32, G, skip=("-z", "-v"))
        m.box("mp_renato_plaster", a, b, VB, 0.35, gz(uc) + 0.32, gz(uc) + 1.0, P(PILLAR_BASE), skip=("-z", "-v"))
        m.box("mp_renato_plaster", a, b, VB, 0.35, gz(uc) + 1.0, ZS, P(SALMON), skip=("-z", "-v", "+z"))
    # bays between the pillars
    edges = sorted([(uc - w / 2, uc + w / 2) for uc, w in pillars])
    bays = [(edges[i][1], edges[i + 1][0]) for i in range(len(edges) - 1)] + [(edges[-1][1], u1)]
    bays = [(u0, edges[0][0])] + bays
    for a, b in bays:
        if b - a < 0.2:
            continue
        um = (a + b) / 2
        g = gz(um)
        if a >= entrance[0] - 0.05 and b <= entrance[1] + 0.05:
            _entrance(m, a, b, g, A, P, G)
            continue
        wood = a > 21.5
        # low wall, granite ledge, window band or wood panel, maroon band
        m.box("mp_renato_plaster", a, b, VG, 0.05, g - 0.3, g + 0.85, P(CREAM), skip=("-z", "-v", "-u", "+u"))
        m.box("mp_renato_granite", a, b, VG, 0.30, g + 0.85, g + 0.93, G, skip=("-v", "-u", "+u"))
        if wood:
            m.box("mp_renato_wood", a, b, -0.24, -0.20, g + 0.93, ZS, tint((214, 180, 136), WOOD_MEAN),
                  skip=("-v", "-u", "+u", "-z", "+z"), tile=1.0)
        else:
            m.face("mp_renato_glass", (a, VB, g + 0.93), (b, VB, g + 0.93), (b, VB, g + 2.45), (a, VB, g + 2.45),
                   (0, 1, 0), (255, 255, 255), uvs=[(0, 0), (1, 0), (1, 1), (0, 1)])
            m.box("mp_renato_metal", a, b, VB, VB + 0.05, g + 1.72, g + 1.78, ALU, skip=("-v", "-u", "+u"))
            m.box("mp_renato_metal", a, b, VB, VB + 0.06, g + 0.93, g + 0.98, ALU, skip=("-v", "-u", "+u", "-z"))
            m.face("mp_renato_plaster", (a, VB, g + 2.45), (b, VB, g + 2.45), (b, VB, ZS), (a, VB, ZS), (0, 1, 0),
                   P(MAROON))
            m.box("mp_renato_metal", a, b, VB, VB + 0.05, g + 2.40, g + 2.47, ALU, skip=("-v", "-u", "+u"))
        # a granite trough with shrubs on the ledge
        L = min(1.5, b - a - 0.3)
        if L > 0.5:
            ta, tb = um - L / 2, um + L / 2
            m.box("mp_renato_granite", ta, tb, -0.16, 0.28, g + 0.93, g + 1.36, G, skip=("-z", "-v"))
            for k in range(max(1, int(L / 0.55))):
                uu = ta + (k + 0.5) * L / max(1, int(L / 0.55))
                red = wood or rng.random() < 0.3
                col = (110, 40, 48) if red else (70, 98, 46)
                c = W(uu, 0.06, g + 1.36 + 0.22)
                m.blob("mp_renato_leaf", c, (0.32, 0.26, 0.30 if red else 0.22), col, rng)
    # wall lamps on the pillars, the poster, the menu case
    for uc, w in pillars:
        if uc in (10.0, 13.5, 17.4, 21.3):
            m.box("mp_renato_metal", uc - 0.08, uc + 0.08, 0.35, 0.45, ZS - 0.85, ZS - 0.62, (82, 84, 86), skip=("-v",))
    m.face("mp_renato_atlas", (17.4 - 0.31, 0.36, gz(17.4) + 1.35), (17.4 + 0.31, 0.36, gz(17.4) + 1.35),
           (17.4 + 0.31, 0.36, gz(17.4) + 2.30), (17.4 - 0.31, 0.36, gz(17.4) + 2.30), (0, 1, 0), (255, 255, 255),
           uvs=A.uv("poster"))
    mu = 13.5
    m.box("mp_renato_metal", mu - 0.21, mu + 0.21, 0.35, 0.40, gz(mu) + 1.25, gz(mu) + 2.10, (235, 235, 232), skip=("-v",),
          front_uv=None)
    m.face("mp_renato_atlas", (mu - 0.19, 0.405, gz(mu) + 1.27), (mu + 0.19, 0.405, gz(mu) + 1.27),
           (mu + 0.19, 0.405, gz(mu) + 2.08), (mu - 0.19, 0.405, gz(mu) + 2.08), (0, 1, 0), (255, 255, 255),
           uvs=A.uv("menu"))
    # the sign over the entrance on its two brackets
    sc = (entrance[0] + entrance[1]) / 2
    sa, sb = sc - 1.95, sc + 1.95
    zb, zt = ZR + 0.18, ZR + 1.02
    m.box("mp_renato_metal", sa, sb, 0.55, 0.78, zb, zt, (205, 205, 202), skip=())
    m.face("mp_renato_atlas", (sa + 0.03, 0.785, zb + 0.03), (sb - 0.03, 0.785, zb + 0.03), (sb - 0.03, 0.785, zt - 0.03),
           (sa + 0.03, 0.785, zt - 0.03), (0, 1, 0), (255, 255, 255), uvs=A.uv("sign"))
    for ub in (sa + 0.28, sb - 0.28):
        m.box("mp_renato_metal", ub - 0.04, ub + 0.04, 0.40, 0.48, ZS - 0.95, zb + 0.25, (150, 152, 154))
        m.box("mp_renato_metal", ub - 0.035, ub + 0.035, 0.48, 0.56, zb - 0.02, zb + 0.25, (150, 152, 154))
        a3 = W(ub, 0.44, ZS - 0.75)
        b3 = W(ub, 0.60, zb)
        m.tube("mp_renato_metal", [a3, b3], 0.025, (150, 152, 154), k=6)
    # ---- the house
    _house(m, A, P, G, rng)
    return m


def _entrance(m, a, b, g, A, P, G):
    """The entrance bay: a recess with the red door, granite steps, a hand rail and a canopy."""
    depth = -1.1
    floor = g + 0.48
    # steps (three) from the pavement into the recess
    for k in range(3):
        v0 = 0.55 - 0.32 * k
        m.box("mp_renato_granite", a, b, depth, v0, g - 0.2, g + 0.16 * (k + 1), tint((205, 200, 192), GRANITE_MEAN),
              skip=("-v", "-u", "+u"))
    # the recess: side walls, back wall with the door, ceiling = soffit
    m.face("mp_renato_plaster", (a, depth, floor), (a, VB_(), floor), (a, VB_(), ZS), (a, depth, ZS), (1, 0, 0), P(SALMON))
    m.face("mp_renato_plaster", (b, VB_(), floor), (b, depth, floor), (b, depth, ZS), (b, VB_(), ZS), (-1, 0, 0), P(SALMON))
    m.face("mp_renato_plaster", (a, depth, ZS), (b, depth, ZS), (b, 0.95, ZS), (a, 0.95, ZS), (0, 0, -1), P(SOFFIT))
    m.face("mp_renato_plaster", (a, depth, floor + 2.35), (b, depth, floor + 2.35), (b, depth, ZS), (a, depth, ZS),
           (0, 1, 0), P(MAROON))
    dm = (a + b) / 2
    m.face("mp_renato_atlas", (dm - 0.55, depth, floor), (dm + 0.55, depth, floor), (dm + 0.55, depth, floor + 2.25),
           (dm - 0.55, depth, floor + 2.25), (0, 1, 0), (255, 255, 255), uvs=A.uv("door"))
    for s in (a, dm + 0.55):
        e = dm - 0.55 if s == a else b
        m.face("mp_renato_glass", (s, depth, floor), (e, depth, floor), (e, depth, floor + 2.35), (s, depth, floor + 2.35),
               (0, 1, 0), (255, 255, 255), uvs=[(0, 0), (1, 0), (1, 1), (0, 1)])
    for uu in (a + 0.03, dm - 0.58, dm + 0.58, b - 0.03):
        m.box("mp_renato_metal", uu - 0.03, uu + 0.03, depth, depth + 0.06, floor, floor + 2.35, RED_FRAME, skip=("-v", "-z"))
    m.box("mp_renato_metal", a, b, depth, depth + 0.06, floor + 2.29, floor + 2.37, RED_FRAME, skip=("-v",))
    # canopy over the entrance, under the sign
    m.box("mp_renato_plaster", a - 0.4, b + 0.4, 0.95, 1.75, ZS + 0.05, ZS + 0.35, P(FASCIA), cols={"-z": P(SOFFIT)})
    # the hand rail up the steps
    ur = b - 0.25
    pts = [W(ur, 0.75, g + 0.0), W(ur, 0.75, g + 0.9), W(ur, 0.45, g + 0.95), W(ur, -0.35, g + 1.4),
           W(ur, -0.55, g + 1.4), W(ur, -0.6, floor)]
    m.tube("mp_renato_metal", pts, 0.022, (196, 198, 200))


def VB_():
    return -0.30


def _house(m, A, P, G, rng):
    """The house's front: a skin 5 cm in front of the old wall, from the ground to the eaves."""
    h0, h1 = HOUSE
    vf = 0.05
    k = (h1 - h0) / 9.5                          # photo metres -> u
    U = lambda x: h0 + x * k
    g = lambda x: gz(U(x))
    zl = lambda x: g(x) + 3.25                   # the line between the grey ground floor and the yellow
    # wall panels: grey ground floor, yellow upper floor; the openings are cut by building the wall around them
    shop = (4.7, 8.1, 0.12, 2.75)                # x0, x1, z0, z1 over the ground
    menu = (2.7, 3.3, 0.9, 2.45)
    win1 = (2.9, 3.7, 3.4, 5.45)                 # tall narrow (upper floor, absolute over the ground)
    win2 = (6.4, 7.6, 3.7, 5.1)
    pil_l, pil_r = (0.0, 1.4), (8.9, 9.5)
    zb = lambda x: g(x) - 0.3
    col_g, col_y = P(GREY), P(YELLOW)

    def panel(x0, x1, z0f, z1f, col, holes=()):
        """A wall rect from x0..x1, z0f(x)..z1f(x) (absolute heights) with rectangular holes (x0, x1, za, zb absolute)."""
        xs = sorted({x0, x1, *[h[0] for h in holes], *[h[1] for h in holes]})
        xs = [x for x in xs if x0 <= x <= x1]
        for xa, xb in zip(xs[:-1], xs[1:]):
            xm = (xa + xb) / 2
            cuts = sorted([(h[2], h[3]) for h in holes if h[0] <= xm <= h[1]])
            z = z0f(xm)
            for za, zbh in cuts + [(z1f(xm), z1f(xm))]:
                if za > z + 0.005:
                    m.face("mp_renato_plaster", (U(xa), vf, z), (U(xb), vf, z), (U(xb), vf, za), (U(xa), vf, za),
                           (0, 1, 0), col, tile=2.0)
                z = max(z, zbh)

    gh = lambda x: g(x) + 0
    shop_h = (shop[0], shop[1], g(6) + shop[2], g(6) + shop[3])
    menu_h = (menu[0], menu[1], g(3) + menu[2], g(3) + menu[3])
    panel(pil_l[1], pil_r[0], zb, zl, col_g, holes=[shop_h, menu_h])
    w1 = (win1[0], win1[1], g(3) + win1[2], g(3) + win1[3])
    w2 = (win2[0], win2[1], g(7) + win2[2], g(7) + win2[3])
    panel(pil_l[1], pil_r[0], zl, lambda x: EAVE - 0.35, col_y, holes=[w1, w2])
    # eaves band and pilasters (proud of the wall)
    m.box("mp_renato_plaster", U(0), U(9.5), vf, vf + 0.06, EAVE - 0.35, EAVE, col_g, skip=("-v",))
    for xa, xb in (pil_l, pil_r):
        m.box("mp_renato_plaster", U(xa), U(xb), vf - 0.05, vf + 0.06, gz(U(xa)) - 0.3, EAVE - 0.35, col_g,
              skip=("-v", "-z", "+z"))
    # the plinth strip of the ground floor
    m.box("mp_renato_plaster", U(1.4), U(8.9), vf, vf + 0.03, g(5) - 0.3, g(5) + 0.12, P((176, 174, 168)),
          skip=("-v", "-u", "+u"))
    # the shop front: reveal, glass, frames, the sliding doors
    x0, x1, za, zbh = shop_h
    rv = -0.18
    for (pa, pb, n) in (((x0, za, zbh), (x0, za, zbh), (1, 0, 0)), ((x1, za, zbh), (x1, za, zbh), (-1, 0, 0))):
        uu = U(pa[0])
        m.face("mp_renato_plaster", (uu, rv, pa[1]), (uu, vf, pa[1]), (uu, vf, pa[2]), (uu, rv, pa[2]), n, col_g)
    m.face("mp_renato_plaster", (U(x0), rv, zbh), (U(x1), rv, zbh), (U(x1), vf, zbh), (U(x0), vf, zbh), (0, 0, -1), col_g)
    m.face("mp_renato_atlas", (U(x0), rv, za), (U(x1), rv, za), (U(x1), rv, zbh), (U(x0), rv, zbh), (0, 1, 0),
           (255, 255, 255), uvs=A.uv("shop_inside"))
    for xx in (x0 + 0.03, x0 + 0.62, (x0 + x1) / 2 - 0.02, (x0 + x1) / 2 + 0.02, x1 - 0.62, x1 - 0.03):
        m.box("mp_renato_metal", U(xx) - 0.03, U(xx) + 0.03, rv, rv + 0.07, za, zbh, DARK, skip=("-v", "-z"))
    for zz in (za + 0.03, zbh - 0.04):
        m.box("mp_renato_metal", U(x0), U(x1), rv, rv + 0.07, zz - 0.03, zz + 0.03, DARK, skip=("-v",))
    m.box("mp_renato_granite", U(x0) - 0.05, U(x1) + 0.05, rv, vf + 0.25, za - 0.14, za - 0.02,
          tint((90, 90, 92), GRANITE_MEAN), skip=("-v",))
    # the menu case beside it
    x0, x1, za, zbh = menu_h
    m.box("mp_renato_metal", U(x0), U(x1), vf - 0.01, vf + 0.06, za, zbh, (236, 236, 234), skip=("-v",))
    m.face("mp_renato_atlas", (U(x0) + 0.03, vf + 0.065, za + 0.03), (U(x1) - 0.03, vf + 0.065, za + 0.03),
           (U(x1) - 0.03, vf + 0.065, zbh - 0.03), (U(x0) + 0.03, vf + 0.065, zbh - 0.03), (0, 1, 0), (255, 255, 255),
           uvs=A.uv("menu"))
    # upper windows: reveal, glass, white frames, sills; the green blind of the right one
    for (x0, x1, za, zbh), blind in ((w1, False), (w2, True)):
        ua, ub = U(x0), U(x1)
        rv = -0.16
        m.face("mp_renato_plaster", (ua, rv, za), (ua, vf, za), (ua, vf, zbh), (ua, rv, zbh), (1, 0, 0), col_y)
        m.face("mp_renato_plaster", (ub, vf, za), (ub, rv, za), (ub, rv, zbh), (ub, vf, zbh), (-1, 0, 0), col_y)
        m.face("mp_renato_plaster", (ua, rv, zbh), (ub, rv, zbh), (ub, vf, zbh), (ua, vf, zbh), (0, 0, -1), col_y)
        zg_ = za
        if blind:
            zb2 = zbh - 0.38
            m.box("mp_renato_metal", ua, ub, rv, rv + 0.04, zb2, zbh, (82, 128, 92), skip=("-v",))
            for i in range(8):
                zz = zb2 + 0.045 * i
                m.box("mp_renato_metal", ua, ub, rv + 0.04, rv + 0.05, zz, zz + 0.01, (64, 104, 74), skip=("-v",))
            gtop = zb2
        else:
            gtop = zbh
        m.face("mp_renato_glass", (ua, rv, zg_), (ub, rv, zg_), (ub, rv, gtop), (ua, rv, gtop), (0, 1, 0), (255, 255, 255),
               uvs=[(0, 0), (1, 0), (1, 1), (0, 1)])
        fr = (240, 240, 236)
        for uu in (ua + 0.04, (ua + ub) / 2, ub - 0.04):
            m.box("mp_renato_metal", uu - 0.035, uu + 0.035, rv, rv + 0.06, zg_, gtop, fr, skip=("-v", "-z"))
        zmid = zg_ + 0.62 if not blind else (zg_ + gtop) / 2
        for zz in (zg_ + 0.035, zmid, gtop - 0.035):
            m.box("mp_renato_metal", ua, ub, rv, rv + 0.06, zz - 0.035, zz + 0.035, fr, skip=("-v",))
        m.box("mp_renato_granite", ua - 0.06, ub + 0.06, rv, vf + 0.07, za - 0.08, za, tint((210, 206, 198), GRANITE_MEAN),
              skip=("-v",))
    # the vertical letters on the right pilaster, the address plate, the Swisslos board
    xl = (pil_r[0] + pil_r[1]) / 2
    zl0 = g(9) + 2.55
    m.face("mp_renato_letters", (U(xl) - 0.21, vf + 0.075, zl0), (U(xl) + 0.21, vf + 0.075, zl0),
           (U(xl) + 0.21, vf + 0.075, zl0 + 3.5), (U(xl) - 0.21, vf + 0.075, zl0 + 3.5), (0, 1, 0), (255, 255, 255),
           uvs=A.uv("letters"))
    m.box("mp_renato_metal", U(8.5) - 0.12, U(8.5) + 0.12, vf, vf + 0.02, g(8.5) + 2.2, g(8.5) + 2.32, (40, 70, 150), skip=("-v",))
    ux = U(1.9)
    for side, vv in ((1, 1.25), (-1, 0.85)):
        pass
    a, b = W(ux - 0.26, 0.95, g(1.9)), W(ux + 0.26, 0.95, g(1.9))
    c, d = W(ux + 0.26, 1.08, g(1.9) + 1.1), W(ux - 0.26, 1.08, g(1.9) + 1.1)
    nrm = np.cross(b - a, d - a)
    if nrm @ np.array([*N, 0]) < 0:
        nrm = -nrm
    m.quad("mp_renato_atlas", [a, b, c, d], nrm, A.uv("swisslos"), (255, 255, 255))
    a2, b2 = W(ux - 0.26, 1.21, g(1.9)), W(ux + 0.26, 1.21, g(1.9))
    m.quad("mp_renato_metal", [b2, a2, d, c], -nrm * np.array([1, 1, -1]) * 0 + np.array([-N[0], -N[1], 0.1]),
           [(0, 0)] * 4, (200, 30, 34))


def materials(tex_dir):
    L = f"/levels/{LEVEL_NAME}/{tex_dir}"
    return [
        bng.material("mp_renato_plaster", color_map=f"{L}/t_renato_plaster.png", roughness=0.9, vert_color=True,
                     ground_type="ASPHALT"),
        bng.material("mp_renato_granite", color_map=f"{L}/t_renato_granite.png", roughness=0.6, vert_color=True,
                     ground_type="ROCK"),
        bng.material("mp_renato_roof", color_map=f"{L}/t_renato_roof.png", roughness=0.95, ground_type="GRAVEL"),
        bng.material("mp_renato_wood", color_map=f"{L}/t_renato_wood.png", roughness=0.8, vert_color=True,
                     ground_type="WOOD"),
        bng.material("mp_renato_metal", color_map=f"{L}/t_renato_white.png", roughness=0.4, metallic=0.5,
                     vert_color=True, ground_type="METAL"),
        bng.material("mp_renato_glass", color_map=f"{L}/t_renato_glass.png", roughness=0.05, metallic=0.6,
                     ground_type="METAL"),
        bng.material("mp_renato_atlas", color_map=f"{L}/t_renato_atlas.png", roughness=0.5, ground_type="METAL",
                     extra={"emissive": [False, False, False, False]}),
        bng.material("mp_renato_letters", color_map=f"{L}/t_renato_atlas.png", roughness=0.4, alpha_test=60,
                     ground_type="METAL"),
        bng.material("mp_renato_leaf", color_map=f"{L}/t_renato_leaf.png", roughness=0.9, vert_color=True,
                     ground_type="GRASS"),
    ]


# ------------------------------------------------------------------ cutting the old pieces out
def _frame(P):
    d = P[..., :2] - O
    return d @ T, d @ N


def cut_rule(c):
    """True for the triangles (centroids, level coordinates) to remove."""
    u, v = _frame(c)
    z = c[..., 2]
    wing = (u > WING[0]) & (u < WING[1] + 0.25) & (v < 2.6) & (z < CUT_Z) & \
        (v > np.where(u < 3.72, -5.3, _back(u)) - 0.05)
    # the old sloping canopy over the wing reaches up to 306.4: whatever stands in front of the house's wall
    over = (u > WING[0]) & (u < WING[1] + 0.25) & (v < 2.6) & (z < 307.5) & \
        (v > np.where(u < 3.72, -5.3, _back(u)) + 0.8)
    house = (u > HOUSE[0] + 0.05) & (u < HOUSE[1] - 0.05) & (v > 0.008) & (v < 1.6) & (z < EAVE - 0.02) & (z > 299.0)
    return wing | over | house


def retag_rule(c):
    """Roof triangles of the two houses that take tiles."""
    u, v = _frame(c)
    return (u > -7) & (u < HOUSE[1] + 0.5) & (v > -22) & (v < 1.5) & (c[..., 2] > 305.6)


def rewrite_dae(s, pos, cut, retag=None, by_mat=False, corners=False):
    """The DAE text with the triangles whose centroid cut() takes removed (every geometry), and, with retag
    (src material, dst material, rule), those of src that the rule takes moved to dst; by_mat: cut(centroids, material); corners: cut() gets the (n, 3, 3)
    corners in place of the centroids. Returns (text, removed, moved)."""
    removed = moved = 0
    out, last = [], 0
    for gm in re.finditer(r'<geometry id="([^"]+)".*?</geometry>', s, re.S):
        gid = gm.group(1)
        G = gm.group(0)
        pa = re.search(r'<float_array id="%s-pa"[^>]*>([^<]*)</float_array>' % re.escape(gid), G)
        V = np.fromstring(pa.group(1), np.float64, sep=" ").reshape(-1, 3) + pos
        blocks = list(re.finditer(r'<triangles material="([^"]+)" count="(\d+)">(.*?)<p>([^<]*)</p>\s*</triangles>', G, re.S))
        newblocks = {}
        extra = {}
        for b in blocks:
            mat, body = b.group(1), b.group(3)
            stride = len(re.findall(r'<input ', body))
            idx = np.fromstring(b.group(4), np.int64, sep=" ").reshape(-1, 3, stride)
            C = V[idx[:, :, 0]] if corners else V[idx[:, :, 0]].mean(1)
            kill = cut(C, mat.removesuffix("-mat")) if by_mat else cut(C)
            removed += int(kill.sum())
            keep = idx[~kill]
            if retag and mat == retag[0] + "-mat":
                mv = retag[2](V[keep[:, :, 0]].mean(1)) if len(keep) else np.zeros(0, bool)
                extra[retag[1] + "-mat"] = keep[mv]
                keep = keep[~mv]
                moved += int(mv.sum())
            newblocks[b] = keep
        for b in blocks:                                     # moved triangles join their new material's list
            if b.group(1) in extra and len(extra[b.group(1)]):
                newblocks[b] = np.concatenate([newblocks[b], extra.pop(b.group(1))])
        Gs, lastg = [], 0
        for b in blocks:
            keep = newblocks[b]
            Gs.append(G[lastg:b.start()])
            if len(keep):
                Gs.append('<triangles material="%s" count="%d">%s<p>%s</p></triangles>'
                          % (b.group(1), len(keep), b.group(3), " ".join(map(str, keep.ravel()))))
            lastg = b.end()
        Gs.append(G[lastg:])
        out.append(s[last:gm.start()])
        out.append("".join(Gs))
        last = gm.end()
    out.append(s[last:])
    return "".join(out), removed, moved


CUT_GROUPS = ("buildings", "props/shopfronts")


def da_renato_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    rel_dir = f"art/shapes/{GROUP}"
    shape = f"{lv}/{rel_dir}/da_renato.dae"
    if shape in zi.NameToInfo:
        print("da_renato: the level has the restaurant already, nothing done", flush=True)
        return 0
    new_files, stats = {}, {"removed": {}, "retiled": 0}
    centre = O + 18 * T
    for f in zi.namelist():
        if not f.endswith("items.level.json") or not any(f"/MissionGroup/{g}/" in f for g in CUT_GROUPS):
            continue
        for l in zi.read(f).decode("utf-8").splitlines():
            if not l.strip():
                continue
            o = json.loads(l)
            sn = o.get("shapeName", "").lstrip("/")
            if o.get("class") != "TSStatic" or sn not in zi.NameToInfo or not sn.endswith(".dae"):
                continue
            pos = np.asarray(o.get("position", [0, 0, 0]), np.float64)
            if any(abs(x) > 1e-6 for x in (o.get("rotationMatrix") or [1, 0, 0, 0, 1, 0, 0, 0, 1])[1:4]):
                continue
            s = zi.read(sn).decode("utf-8")
            # cheap test: any vertex within 60 m
            V = optimize_level.parse(s)[0] + pos
            if not (np.hypot(V[:, 0] - centre[0], V[:, 1] - centre[1]) < 60).any():
                continue
            retag = ("bld_roof_metal", "bld_roof_tegole", retag_rule) if "/buildings/" in f and "bld_" in sn else None
            s2, nrem, nmov = rewrite_dae(s, pos, cut_rule, retag)
            if nrem or nmov:
                new_files[sn] = s2.encode("utf-8")
                stats["removed"][sn.rsplit("/", 1)[1]] = nrem
                stats["retiled"] += nmov
    print("da_renato: old pieces removed %s, roof triangles to tiles %d" % (stats["removed"], stats["retiled"]), flush=True)
    files, A = textures()
    tmpd = os.path.join(os.environ.get("TEMP", "/tmp"), f"dr_{os.getpid()}")
    os.makedirs(tmpd, exist_ok=True)
    for fn, im in files.items():
        p = os.path.join(tmpd, fn)
        im.save(p)
        new_files[f"{lv}/{rel_dir}/{fn}"] = open(p, "rb").read()
    m = build(A)
    origin = np.array([*(O + 18 * T), 300.0])
    mb = m.builder(origin)
    stats["triangles"] = mb.triangle_count()
    p = os.path.join(tmpd, "da_renato.dae")
    mb.write_dae(p, name="da_renato", origin=origin, detail=2, orient=False)
    new_files[shape] = open(p, "rb").read()
    p = os.path.join(tmpd, "m.json")
    bng.write_materials(p, materials(rel_dir))
    new_files[f"{lv}/{rel_dir}/{GROUP}.materials.json"] = open(p, "rb").read()
    import shutil
    shutil.rmtree(tmpd, ignore_errors=True)
    o = bng.tsstatic(f"/levels/{LEVEL_NAME}/{rel_dir}/da_renato.dae", origin, collision=True)
    o["__parent"] = GROUP
    props_items = f"{lv}/main/MissionGroup/props/items.level.json"
    groups = [json.loads(l) for l in zi.read(props_items).decode("utf-8").splitlines() if l.strip()]
    if GROUP not in {g.get("name") for g in groups}:
        groups.append({"name": GROUP, "class": "SimGroup", "persistentId": bng.pid(), "__parent": "props"})
    new_files[props_items] = ("\n".join(json.dumps(g, separators=(",", ":")) for g in groups) + "\n").encode("utf-8")
    new_files[f"{lv}/main/MissionGroup/props/{GROUP}/items.level.json"] = (json.dumps(o, separators=(",", ":")) + "\n").encode("utf-8")
    with zi.writer() as zo:
        for inf in zi.infolist():
            if inf.filename in new_files:
                zo.writestr(inf, new_files.pop(inf.filename))
            else:
                zo.keep(inf)
        now = time.localtime()[:6]
        for name, data in sorted(new_files.items()):
            ni = zipfile.ZipInfo(name, now)
            zo.writestr(ni, data)
    print("da_renato: %d triangles, written in %.0f s" % (stats["triangles"], time.time() - t0), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(stats, open(report, "w"), indent=1)
    return 0
