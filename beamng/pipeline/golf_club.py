"""The club house of the Golf Club Lugano at Magliaso (Via Boett), modelled by hand (v3.2, 2026-12-18, michi:
"tutti quelli che mi hai proposto, 1 thread per edificio").

The level had the complex as swissBUILDINGS3D boxes with the generic house facades: three-storey houses with
shutters, the terrace building a plain yellow box with windows, no terrace, no pergola, no stair to the course.
No open street photo shows the club house (Mapillary only has the Via Cantonale, 80 m in front of it, behind the
houses and the car park; Commons has none), so the shapes come from the level itself (the survey's walls and roof
heights), the SWISSIMAGE orthophoto (roofs, solar panels, skylights, awnings, parasols, the curved stair) and, as a
guide only (michi's choice, 2026-12-18), the club's own web pictures (salmon plaster, white window frames, arched
French windows of the restaurant, the stone and red tile hut and the stone wall with the club's letters at the first
tee). Nothing of those pictures is in the level.

Everything is placed in a frame along the survey's walls: u along the north front towards the east (bearing 103.6 deg)
from O, the north-west corner of the west wing, v across it towards the car park (north), z up. The east block
stands 7 degrees off that line: it has its own frame (OE).

- west wing (u 0-17): two storeys, hipped tile roof with two solar arrays, a short wing to the south;
- the one-storey link (u 17-22) with a flat roof;
- the main building (u 22-60): restaurant on the ground floor with arched French windows to the south, a hipped roof
  with a big solar array and skylights, a projecting entrance bay on the car park with the club's name over a flat
  canopy, the south wing (u 42-60) with solar arrays on both slopes;
- the low connector (u 56-77) with a flat roof, and the east block (hipped, two storeys);
- the terrace building (u 43-51, v -20 to -50): one storey, its roof a terrace at the restaurant's upper floor
  with a glass railing, parasols and a bar, the north half under white awnings on a pergola;
- the hut by the terrace (stone walls, red tile roof) and the curved stair down to the course round the putting
  green: a gneiss wall outside, steps inside, the club's parody name in bronze letters on the wall;
- three flags at the entrance.

The old pieces are cut out of the merged shapes (buildings and their details/relief/extras, shopfronts) by triangle
centroid, on every geometry of a DAE. Two shapes: the buildings with collision, the panels, letters, cloth and
plants without.

A finishing step (after negozi_magliaso, before lod); alone: python build_level.py --finish golf_club. Not
idempotent: it refuses a level that has the shapes already.
"""
import json, math, os, time, zipfile
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import bng
import optimize_level
import da_renato as dr
from config import LEVEL_NAME

GROUP = "golf_club"
O = np.array([896.1, -1059.9])
_t = np.array([16.5, -4.0])
T = _t / np.linalg.norm(_t)                     # along the north front, towards the east
N = np.array([-T[1], T[0]])                     # across it, towards the car park (north)
OE = np.array([969.8, -1079.8])                 # the east block's north-west corner
_te = np.array([12.7, -1.5])
TE = _te / np.linalg.norm(_te)
NE_ = np.array([-TE[1], TE[0]])

G0 = 297.55                                     # the floor of the ground storey (terrain round the house 297.1-297.9)
EAVE = 305.2                                    # the survey's eaves (roof tiles from 305.14)
PITCH = math.radians(26.0)
OVER = 0.65                                     # eaves overhang
TERRACE = 300.6                                 # the roof terrace and the pergola deck
ARC_C, ARC_R0, ARC_R1 = np.array([62.4, -50.0]), 11.5, 18.2      # the curved stair (frame), inner and outer radius
ARC_A0, ARC_A1 = math.radians(-172.0), math.radians(-84.0)

# colours (sRGB)
ROSA = (226, 176, 154)
CREAM = (232, 210, 168)
ROSA_E = (230, 186, 164)
WHITE = (244, 243, 238)
STONE = (150, 146, 140)
GRANITE = (196, 192, 186)
ROOF = (150, 96, 72)
ROOF_RED = (168, 82, 56)
BRONZE = (120, 84, 46)
INTER_B = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
INTER = "/usr/share/fonts/opentype/inter/Inter-Medium.otf"
# Every company name in the level is a parody (michi, 2026-12-18): the club as shopfronts.parody_name turns it.
NAME = "GOLF CLUB LUGANA"
GREEN = (40, 110, 70)


class Frame:
    def __init__(self, o, t):
        self.o, self.t = np.asarray(o, float), np.asarray(t, float)
        self.n = np.array([-self.t[1], self.t[0]])

    def W(self, u, v, z):
        u, v, z = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float), np.asarray(z, float))
        xy = self.o + u[..., None] * self.t + v[..., None] * self.n
        return np.concatenate([xy, z[..., None]], -1)

    def local(self, P):
        d = np.asarray(P)[..., :2] - self.o
        return d @ self.t, d @ self.n

    def vec(self, du, dv, dz=0.0):
        h = du * self.t + dv * self.n
        return np.array([h[0], h[1], dz])


F = Frame(O, T)
FE = Frame(OE, TE)


class Mesh(dr.Mesh):
    """da_renato's mesh, with every face given in a frame."""

    def fquad(self, mat, fr, pts, nf, col, uvs=None, tile=1.0):
        """pts: 4 frame points (u, v, z); nf: outward normal in the frame (du, dv, dz)."""
        P = [fr.W(*p) for p in pts]
        n = fr.vec(*nf)
        if uvs is None:
            if abs(nf[2]) > 0.7:
                uvs = [(p[0] / tile, p[1] / tile) for p in pts]
            else:
                h = np.array([pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]], float)
                L = np.hypot(*h)
                h = h / L if L > 1e-6 else np.array([1.0, 0.0])
                uvs = [((p[0] * h[0] + p[1] * h[1]) / tile, p[2] / tile) for p in pts]
        self.quad(mat, P, n, uvs, col)

    def ftri(self, mat, fr, pts, nf, col, uvs):
        self.tri(mat, [fr.W(*p) for p in pts], fr.vec(*nf), uvs, col)

    def fbox(self, mat, fr, u0, u1, v0, v1, z0, z1, col, tile=1.0, skip=()):
        q = self.fquad
        if "+v" not in skip:
            q(mat, fr, [(u0, v1, z0), (u1, v1, z0), (u1, v1, z1), (u0, v1, z1)], (0, 1, 0), col, tile=tile)
        if "-v" not in skip:
            q(mat, fr, [(u1, v0, z0), (u0, v0, z0), (u0, v0, z1), (u1, v0, z1)], (0, -1, 0), col, tile=tile)
        if "+u" not in skip:
            q(mat, fr, [(u1, v1, z0), (u1, v0, z0), (u1, v0, z1), (u1, v1, z1)], (1, 0, 0), col, tile=tile)
        if "-u" not in skip:
            q(mat, fr, [(u0, v0, z0), (u0, v1, z0), (u0, v1, z1), (u0, v0, z1)], (-1, 0, 0), col, tile=tile)
        if "+z" not in skip:
            q(mat, fr, [(u0, v0, z1), (u1, v0, z1), (u1, v1, z1), (u0, v1, z1)], (0, 0, 1), col, tile=tile)
        if "-z" not in skip:
            q(mat, fr, [(u0, v1, z0), (u1, v1, z0), (u1, v0, z0), (u0, v0, z0)], (0, 0, -1), col, tile=tile)

    def fsign(self, mat, fr, a, b, z0, z1, out, A, cell, off=0.02):
        """A picture of the atlas on a vertical quad from frame point a to b (left to right seen from outside)."""
        o = np.asarray(out, float) * off
        a, b = np.asarray(a, float) + o, np.asarray(b, float) + o
        if (b - a) @ np.array([-out[1], out[0]], float) < 0:     # left to right for a viewer facing -out
            a, b = b, a
        self.fquad(mat, fr, [(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1)],
                   (out[0], out[1], 0), (255, 255, 255), uvs=A.uv(cell))


# ------------------------------------------------------------------ textures
def _font(path, px):
    try:
        from PIL import ImageFont
        return ImageFont.truetype(path, px)
    except OSError:
        from PIL import ImageFont
        return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", px)


def _glass(d, box, rng, dark=(58, 70, 80)):
    """Panes: sky reflection over a dark room, a curtain at the sides."""
    x0, y0, x1, y1 = box
    h = y1 - y0
    for i in range(int(h)):
        t = i / max(h - 1, 1)
        c = tuple(int(dark[k] + (1 - t) * (40, 46, 52)[k]) for k in range(3))
        d.line([(x0, y0 + i), (x1, y0 + i)], fill=c)
    w = x1 - x0
    d.rectangle([x0, y0, x0 + w * 0.14, y1], fill=(206, 200, 186))
    d.rectangle([x1 - w * 0.14, y0, x1, y1], fill=(206, 200, 186))


def _window(w, h, arched=False, door=False, rng=None, bars=2):
    """A white painted window (casement, two leaves, transom bars) or French door; arched top on alpha."""
    rng = rng or np.random.default_rng(1)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    fw = max(8, w // 14)
    if arched:
        r = w // 2
        d.ellipse([0, 0, w - 1, 2 * r], fill=WHITE + (255,))
        d.rectangle([0, r, w - 1, h - 1], fill=WHITE + (255,))
        inner = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        di = ImageDraw.Draw(inner)
        _glass(di, (fw, fw, w - fw, h - fw), rng)
        mask = Image.new("L", (w, h), 0)
        dm = ImageDraw.Draw(mask)
        dm.ellipse([fw, fw, w - 1 - fw, 2 * r - fw], fill=255)
        dm.rectangle([fw, r, w - 1 - fw, h - 1 - fw], fill=255)
        im.paste(inner, (0, 0), mask)
        # the fan light's bars and the impost
        d.line([(fw, r), (w - fw, r)], fill=WHITE, width=fw // 2 + 2)
        for a in (30, 60, 90, 120, 150):
            ar = math.radians(a)
            d.line([(r, r), (r + (r - fw) * math.cos(ar), r - (r - fw) * math.sin(ar))], fill=WHITE, width=max(3, fw // 3))
        top = r
    else:
        d.rectangle([0, 0, w - 1, h - 1], fill=WHITE + (255,))
        _glass(d, (fw, fw, w - fw, h - fw), rng)
        top = fw
    # the two leaves and their bars
    d.line([(w // 2, top), (w // 2, h - fw)], fill=WHITE, width=fw)
    rows = bars + 1
    for i in range(1, rows):
        y = top + (h - fw - top) * i / rows
        d.line([(fw, y), (w - fw, y)], fill=WHITE, width=max(3, fw // 3))
    if door:
        d.rectangle([fw, h - fw - (h - top) * 0.18, w - fw, h - fw], fill=WHITE)
        d.line([(w // 2, h - fw - (h - top) * 0.18), (w // 2, h - fw)], fill=(200, 200, 196), width=3)
        d.rectangle([w // 2 - 14, h * 0.55, w // 2 - 8, h * 0.62], fill=(150, 150, 150))
    d.rectangle([0, 0, w - 1, h - 1], outline=(214, 212, 206), width=2) if not arched else None
    return im


def textures():
    rng = np.random.default_rng(23)
    A = dr.Atlas()
    A.put("win", _window(256, 352, rng=rng))
    A.put("win_small", _window(192, 192, rng=rng, bars=1))
    A.put("arch", _window(288, 576, arched=True, door=True, rng=rng))
    A.put("door", _window(320, 512, door=True, rng=rng, bars=1))
    A.put("french", _window(256, 512, door=True, rng=rng))
    # the shop window of the terrace building (pro shop: racks of clubs, bags, a lit room)
    im = Image.new("RGBA", (512, 320), (60, 66, 70, 255))
    d = ImageDraw.Draw(im)
    for i in range(9):
        x = 20 + 54 * i
        d.rectangle([x, 150, x + 30, 300], fill=tuple(int(c) for c in rng.integers(60, 200, 3)))
        for k in range(5):
            d.line([(x + 4 + 5 * k, 150), (x + 2 + 5 * k, 110)], fill=(190, 190, 186), width=2)
    d.rectangle([0, 0, 511, 40], fill=(214, 214, 206))
    A.put("shop", im.filter(ImageFilter.GaussianBlur(1.0)))
    # the club's name over the entrance (dark letters on the plaster: alpha)
    im = Image.new("RGBA", (1600, 180), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    dr._ctext(d, (0, 0, 1600, 180), NAME, _font(INTER_B, 118), (54, 62, 86, 255), spacing=14)
    A.put("name", im)
    # the bronze letters on the curved wall (alpha)
    im = Image.new("RGBA", (1600, 180), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    dr._ctext(d, (0, 0, 1600, 180), NAME, _font(INTER_B, 118), BRONZE + (255,), spacing=14)
    A.put("bronze", im)
    # a shield (blue, white cross) for the entrance and the club's flag
    im = Image.new("RGBA", (256, 300), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.polygon([(8, 8), (248, 8), (248, 160), (128, 292), (8, 160)], fill=GREEN + (255,), outline=(220, 220, 220, 255))
    d.rectangle([110, 40, 122, 220], fill=(250, 250, 250, 255))                      # the pin
    d.polygon([(122, 40), (196, 70), (122, 100)], fill=(250, 250, 250, 255))         # its flag
    d.ellipse([84, 212, 150, 236], fill=(250, 250, 250, 255))                        # the hole
    A.put("shield", im)
    for name, bg, draw in (("flag_ch", (214, 30, 36), "ch"), ("flag_ti", None, "ti"), ("flag_club", (250, 250, 250), "club")):
        im = Image.new("RGBA", (256, 384), (255, 255, 255, 255))
        d = ImageDraw.Draw(im)
        if draw == "ch":
            d.rectangle([0, 0, 255, 383], fill=bg)
            d.rectangle([108, 110, 148, 270], fill=(255, 255, 255))
            d.rectangle([48, 170, 208, 210], fill=(255, 255, 255))
        elif draw == "ti":
            d.rectangle([0, 0, 255, 191], fill=(214, 30, 36))
            d.rectangle([0, 192, 255, 383], fill=(40, 80, 170))
        else:
            d.rectangle([0, 0, 255, 383], fill=bg)
            sh = A.im.crop((0, 0, 1, 1))
            d.polygon([(68, 90), (188, 90), (188, 170), (128, 236), (68, 170)], fill=GREEN)
            d.rectangle([122, 104, 130, 200], fill=(250, 250, 250))
            d.polygon([(130, 104), (166, 120), (130, 136)], fill=(250, 250, 250))
            dr._ctext(d, (0, 260, 256, 320), "GOLF CLUB", _font(INTER_B, 30), GREEN)
            dr._ctext(d, (0, 300, 256, 350), NAME.split()[-1], _font(INTER_B, 30), GREEN)
        A.put(name, im)
    # solar panel: dark blue cells, silver frame (one panel 1.0 x 1.7 m)
    im = Image.new("RGBA", (120, 204), (200, 204, 208, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([4, 4, 115, 199], fill=(28, 36, 62))
    for i in range(1, 6):
        d.line([(4 + 111 * i / 6, 4), (4 + 111 * i / 6, 199)], fill=(58, 66, 92), width=1)
    for i in range(1, 10):
        d.line([(4, 4 + 195 * i / 10), (115, 4 + 195 * i / 10)], fill=(58, 66, 92), width=1)
    A.put("pv", im)
    files = {"t_golf_atlas.png": A.im}
    n = 512

    def noise(scale, amp, seed):
        r = np.random.default_rng(seed)
        g = r.standard_normal((n // scale + 2, n // scale + 2))
        im = Image.fromarray(((g - g.min()) / np.ptp(g) * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC)
        return (np.asarray(im, np.float32) / 255 - 0.5) * 2 * amp

    # plaster, 2 m a tile: a fine trowel grain, soft clouds
    pl = 228 + noise(64, 7, 1) + noise(8, 3, 2) + rng.normal(0, 3.5, (n, n))
    files["t_golf_plaster.png"] = Image.fromarray(np.clip(np.repeat(pl[..., None], 3, -1), 0, 255).astype(np.uint8))
    # granite (sills, plinth, steps), 1 m
    base = np.array([196, 192, 186], np.float32)
    gr = base + noise(32, 9, 3)[..., None] + rng.normal(0, 7, (n, n, 1))
    spk = rng.random((n, n))
    gr[spk < 0.05] *= 0.5
    gr[spk > 0.97] = [236, 234, 230]
    files["t_golf_granite.png"] = Image.fromarray(np.clip(gr, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6))
    # gneiss rubble wall, 2 m: grey stones in rough courses, dark joints
    st = np.zeros((n, n, 3), np.float32)
    y = 0
    r2 = np.random.default_rng(9)
    while y < n:
        h = int(r2.integers(26, 58))
        x = -int(r2.integers(0, 60))
        while x < n:
            w = int(r2.integers(40, 120))
            tone = r2.normal(150, 16)
            tint = r2.normal(0, 2.5, 3)
            st[y:y + h, max(x, 0):x + w] = np.clip([tone + tint[0], tone - 2 + tint[1], tone - 6 + tint[2]], 70, 220)
            if x > 0:
                st[y:y + h, x:min(x + 4, n)] = 64
            x += w
        st[y:min(y + 4, n), :] = 64
        y += h
    st += noise(4, 10, 11)[..., None]
    files["t_golf_stone.png"] = Image.fromarray(np.clip(st, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8))
    # gravel / membrane of the flat roofs, 4 m
    files["t_golf_flat.png"] = dr.gravel_roof()
    # stone flags of the terrace (Ticino gneiss slabs, irregular), 3 m
    fl = np.zeros((n, n, 3), np.float32) + [150, 146, 140]
    im = Image.fromarray(fl.astype(np.uint8))
    d = ImageDraw.Draw(im)
    for _ in range(140):
        cx, cy = r2.integers(0, n, 2)
        rr = int(r2.integers(28, 64))
        k = int(r2.integers(5, 8))
        pts = [(cx + rr * (0.7 + 0.3 * r2.random()) * math.cos(2 * math.pi * j / k + r2.random() * 0.4),
                cy + rr * (0.7 + 0.3 * r2.random()) * math.sin(2 * math.pi * j / k + r2.random() * 0.4)) for j in range(k)]
        t = int(r2.normal(156, 18))
        d.polygon(pts, fill=(t, t - 3, t - 8), outline=(96, 94, 90))
    files["t_golf_flags.png"] = im.filter(ImageFilter.GaussianBlur(0.7))
    files["t_golf_white.png"] = Image.new("RGB", (8, 8), (255, 255, 255))
    files["t_golf_cloth.png"] = Image.fromarray(np.clip(240 + noise(16, 5, 12) + rng.normal(0, 2, (n, n)), 0, 255)
                                                .astype(np.uint8)).convert("RGB")
    gl = np.zeros((64, 64, 3), np.float32) + [92, 116, 124]
    gl += np.linspace(30, -10, 64)[:, None, None]
    files["t_golf_glass.png"] = Image.fromarray(np.clip(gl, 0, 255).astype(np.uint8))
    lf = np.clip(170 + noise(6, 60, 8) + rng.normal(0, 25, (n, n)), 40, 255)
    files["t_golf_leaf.png"] = Image.fromarray(np.repeat(lf[..., None], 3, -1).astype(np.uint8))
    means = {k: float(np.asarray(v.convert("RGB"), np.float32).mean()) for k, v in files.items()}
    return files, A, means


def tint(rgb, mean):
    return dr.tint(rgb, mean)


# ------------------------------------------------------------------ the blocks
class Block:
    """A box of a frame with a hipped roof (or a flat one): u0..u1, v0..v1, walls from z0 to the eaves."""

    def __init__(self, name, fr, u0, u1, v0, v1, eave, col, flat=False, z0=G0, floors=2, pitch=PITCH):
        self.name, self.fr = name, fr
        self.u0, self.u1, self.v0, self.v1 = u0, u1, v0, v1
        self.eave, self.col, self.flat, self.z0, self.floors, self.pitch = eave, col, flat, z0, floors, pitch

    def inside(self, P, pad=0.0):
        """World points (k, 2/3) inside the box (padded)."""
        u, v = self.fr.local(np.atleast_2d(P))
        return (u > self.u0 - pad) & (u < self.u1 + pad) & (v > self.v0 - pad) & (v < self.v1 + pad)

    def ridge_z(self):
        w = min(self.u1 - self.u0, self.v1 - self.v0) / 2 + OVER
        return self.eave - OVER * math.tan(self.pitch) + w * math.tan(self.pitch)


class Site:
    def __init__(self, A, means):
        self.A = A
        self.m = Mesh()       # with collision
        self.d = Mesh()       # decor, no collision
        self.rng = np.random.default_rng(1923)
        self.Pl = lambda rgb: tint(rgb, means["t_golf_plaster.png"])
        self.Gr = lambda rgb: tint(rgb, means["t_golf_granite.png"])
        self.St = lambda rgb: tint(rgb, means["t_golf_stone.png"])
        self.blocks = [
            Block("west", F, 0.0, 17.0, -12.4, 0.0, EAVE, CREAM),
            Block("west_s", F, 12.1, 17.0, -15.4, -8.0, EAVE, CREAM),
            Block("link", F, 17.0, 22.3, -12.0, -1.0, 301.75, ROSA, flat=True, floors=1),
            Block("main", F, 22.3, 46.0, -12.1, 0.0, EAVE, ROSA),
            Block("bay", F, 33.9, 46.0, -4.0, 4.0, EAVE, ROSA),
            Block("south", F, 41.7, 59.5, -20.0, -2.0, EAVE + 0.3, ROSA),
            Block("conn", F, 59.5, 76.4, -15.4, -2.6, 299.2, ROSA_E, flat=True, floors=1),
            Block("east", FE, 0.0, 14.4, -12.4, 0.0, EAVE + 0.4, ROSA_E),
        ]

    # -- walls with their openings
    def _covered(self, b, P):
        return any(o is not b and o.inside(P[None], 0.05)[0] for o in self.blocks)

    def walls(self):
        for b in self.blocks:
            fr = b.fr
            sides = [((b.u0, b.v1), (b.u1, b.v1), (0, 1)), ((b.u1, b.v0), (b.u0, b.v0), (0, -1)),
                     ((b.u1, b.v1), (b.u1, b.v0), (1, 0)), ((b.u0, b.v0), (b.u0, b.v1), (-1, 0))]
            top = b.eave
            for a, c, out in sides:
                a, c = np.array(a), np.array(c)
                L = np.linalg.norm(c - a)
                t = (c - a) / L
                # the stretches of this side outside every other block (sampled every 0.25 m)
                s = np.arange(0.125, L, 0.25)
                pts = fr.W(a[0] + t[0] * s + out[0] * 0.08, a[1] + t[1] * s + out[1] * 0.08, b.z0 + 1)
                free = np.array([not self._covered(b, p[:2]) for p in pts])
                runs, i = [], 0
                while i < len(s):
                    if free[i]:
                        j = i
                        while j + 1 < len(s) and free[j + 1]:
                            j += 1
                        runs.append((s[i] - 0.125, s[j] + 0.125))
                        i = j + 1
                    else:
                        i += 1
                for r0, r1 in runs:
                    p, q = a + t * r0, a + t * r1
                    # plaster from under the ground to the eaves, a granite plinth
                    self.m.fquad("mp_golf_plaster", fr, [(p[0], p[1], b.z0 - 0.6), (q[0], q[1], b.z0 - 0.6),
                                 (q[0], q[1], top), (p[0], p[1], top)], (out[0], out[1], 0), self.Pl(b.col), tile=2.0)
                    o = np.array(out, float) * 0.04
                    self.m.fquad("mp_golf_granite", fr, [(p[0] + o[0], p[1] + o[1], b.z0 - 0.6),
                                 (q[0] + o[0], q[1] + o[1], b.z0 - 0.6), (q[0] + o[0], q[1] + o[1], b.z0 + 0.35),
                                 (p[0] + o[0], p[1] + o[1], b.z0 + 0.35)], (out[0], out[1], 0), self.Gr(GRANITE))
                    self.openings(b, a, t, out, r0, r1)
            if b.flat:
                self.flat_roof(b)
            else:
                self.cornice(b)
                self.hip_roof(b)

    def openings(self, b, a, t, out, r0, r1):
        fr = b.fr
        side = {(0, 1): "N", (0, -1): "S", (1, 0): "E", (-1, 0): "W"}[tuple(out)]
        L = r1 - r0
        if L < 2.4:
            return
        z0 = b.z0
        rows = []
        restaurant = b.name in ("main", "south") and side == "S" or b.name == "south" and side == "E"
        if b.floors == 1:
            rows = [("win", z0 + 0.95, 1.15, 1.45)] if b.name == "link" else [("win", z0 + 0.9, 1.15, 1.3)]
        else:
            if restaurant:
                rows.append(("arch", z0 + 0.05, 1.45, 2.95))
            elif b.name == "bay" and side == "N":
                rows.append(("entrance", z0, 0, 0))
            else:
                rows.append(("win", z0 + 0.95, 1.15, 1.5))
            rows.append(("win", z0 + 4.25, 1.15, 1.45))
            if b.eave - z0 > 7.4:
                rows.append(("win_small", b.eave - 0.95, 0.7, 0.62))
        pitch = 3.0 if not restaurant else 3.1
        k = max(1, int((L - 1.6) // pitch) + 1)
        span = (k - 1) * pitch
        c0 = r0 + (L - span) / 2
        for kind, zs, w, h in rows:
            if kind == "entrance":
                self.entrance(b, a, t, out, r0, r1)
                continue
            for i in range(k):
                s = c0 + i * pitch
                self.window(fr, a + t * s, t, out, zs, w, h, kind)

    def window(self, fr, c, t, out, zs, w, h, kind):
        """A window centred at frame point c on a wall facing out: the painted casement, a white frame round it,
        a granite sill."""
        o = np.array(out, float)
        a, b = c - t * w / 2, c + t * w / 2
        self.m.fsign("mp_golf_atlas", fr, a, b, zs, zs + h, out, self.A, kind, off=0.03)
        fw, fd = 0.1, 0.07
        W_ = self.Pl(WHITE)
        for p, q in ((a - t * fw, a), (b, b + t * fw)):         # jambs
            self._slab(fr, p, q, o, fd, zs, zs + h + (0 if kind != "arch" else 0), W_, "mp_golf_plaster")
        if kind != "arch":
            self._slab(fr, a - t * fw, b + t * fw, o, fd, zs + h, zs + h + fw, W_, "mp_golf_plaster")
        else:                                                   # a keystone band over the arch
            self._slab(fr, c - t * 0.12, c + t * 0.12, o, fd, zs + h - 0.02, zs + h + 0.16, W_, "mp_golf_plaster")
        if kind not in ("arch",):
            self._slab(fr, a - t * 0.14, b + t * 0.14, o, 0.12, zs - 0.06, zs, self.Gr(GRANITE), "mp_golf_granite")

    def _slab(self, fr, p, q, o, depth, z0, z1, col, mat):
        """A thin box on a wall from frame point p to q, standing out by depth along o."""
        P = [p, q, q + o * depth, p + o * depth]
        us, vs = [x[0] for x in P], [x[1] for x in P]
        u0, u1, v0, v1 = min(us), max(us), min(vs), max(vs)
        self.m.fbox(mat, fr, u0, u1, v0, v1, z0, z1, col, skip=("-z",) if z0 > G0 + 0.5 else ("-z", "+z"))

    def entrance(self, b, a, t, out, r0, r1):
        """The club's entrance on the car park: glazed double door, side lights, flat canopy on two posts, the name
        and the shield over it."""
        fr = b.fr
        o = np.array(out, float)
        c = a + t * (r0 + r1) / 2
        z0 = b.z0
        self.m.fsign("mp_golf_atlas", fr, c - t * 1.1, c + t * 1.1, z0, z0 + 2.7, out, self.A, "door", off=0.03)
        for s in (-2.6, 2.6):
            self.m.fsign("mp_golf_atlas", fr, c + t * (s - 0.65), c + t * (s + 0.65), z0 + 0.95, z0 + 2.55, out,
                         self.A, "win", off=0.03)
        # canopy: white slab 5.0 x 2.2 m at 3.1 m, two round posts
        cu = [c + t * -2.5, c + t * 2.5, c + t * 2.5 + o * 2.2, c + t * -2.5 + o * 2.2]
        us, vs = [x[0] for x in cu], [x[1] for x in cu]
        self.m.fbox("mp_golf_metal", fr, min(us), max(us), min(vs), max(vs), z0 + 3.05, z0 + 3.3, self.Pl(WHITE))
        for s in (-2.2, 2.2):
            p = c + t * s + o * 2.0
            self.m.tube("mp_golf_metal", [fr.W(p[0], p[1], z0 - 0.1), fr.W(p[0], p[1], z0 + 3.06)], 0.09, WHITE, k=10)
        # steps / landing of granite
        self.m.fbox("mp_golf_granite", fr, min(us), max(us), min(vs), max(vs), z0 - 0.4, z0 + 0.02, self.Gr(GRANITE),
                    skip=("-z",))
        # the name over the canopy, the shield above it
        self.d.fsign("mp_golf_letters", fr, c - t * 3.6, c + t * 3.6, z0 + 3.5, z0 + 3.5 + 0.81, out, self.A, "name",
                     off=0.03)
        self.d.fsign("mp_golf_letters", fr, c - t * 0.45, c + t * 0.45, z0 + 4.6, z0 + 5.65, out, self.A, "shield",
                     off=0.03)

    def cornice(self, b):
        """A white moulded band under the eaves all round."""
        fr = b.fr
        for (u0, u1, v0, v1) in ((b.u0 - 0.12, b.u1 + 0.12, b.v1, b.v1 + 0.12), (b.u0 - 0.12, b.u1 + 0.12, b.v0 - 0.12, b.v0),
                                 (b.u1, b.u1 + 0.12, b.v0, b.v1), (b.u0 - 0.12, b.u0, b.v0, b.v1)):
            self.m.fbox("mp_golf_plaster", fr, u0, u1, v0, v1, b.eave - 0.32, b.eave, self.Pl(WHITE), skip=("+z",))

    def hip_roof(self, b):
        """A hipped roof over the box grown by the overhang; tiles, the soffit, fascia, ridge and hip caps."""
        fr = b.fr
        u0, u1, v0, v1 = b.u0 - OVER, b.u1 + OVER, b.v0 - OVER, b.v1 + OVER
        tn = math.tan(b.pitch)
        ze = b.eave - OVER * tn
        Lu, Lv = u1 - u0, v1 - v0
        h = min(Lu, Lv) / 2
        zr = ze + h * tn
        col = tint(ROOF, self.roof_mean)
        if Lu >= Lv:
            r0, r1 = (u0 + h, (v0 + v1) / 2), (u1 - h, (v0 + v1) / 2)
            faces = [([(u0, v1), (u1, v1), r1, r0], (0, 1)), ([(u1, v0), (u0, v0), r0, r1], (0, -1)),
                     ([(u1, v1), (u1, v0), r1], (1, 0)), ([(u0, v0), (u0, v1), r0], (-1, 0))]
        else:
            r0, r1 = ((u0 + u1) / 2, v0 + h), ((u0 + u1) / 2, v1 - h)
            faces = [([(u1, v1), (u1, v0), r0, r1], (1, 0)), ([(u0, v0), (u0, v1), r1, r0], (-1, 0)),
                     ([(u0, v1), (u1, v1), r1], (0, 1)), ([(u1, v0), (u0, v0), r0], (0, -1))]
        zs = lambda p: ze if p in ((u0, v0), (u0, v1), (u1, v0), (u1, v1)) else zr
        for pts, out in faces:
            P3 = [(p[0], p[1], zs(p)) for p in pts]
            nf = (out[0] * tn, out[1] * tn, 1.0)
            # uvs: along the eave and up the slope (4 m a tile, like the level's roofs)
            ax = np.array([-out[1], out[0]], float)
            uvs = [((p[0] * ax[0] + p[1] * ax[1]) / 4.0, -(p[0] * out[0] + p[1] * out[1]) / math.cos(b.pitch) / 4.0)
                   for p in pts]
            if len(pts) == 4:
                self.m.fquad("mp_golf_roof", fr, P3, nf, col, uvs=uvs)
            else:
                self.m.ftri("mp_golf_roof", fr, P3, nf, col, uvs)
            # soffit and fascia along this face's eave
            a, c = pts[0], pts[1]
            o = np.array(out, float)
            self.m.fquad("mp_golf_wood", fr, [(a[0], a[1], ze - 0.2), (c[0], c[1], ze - 0.2), (c[0], c[1], ze),
                                              (a[0], a[1], ze)], (out[0], out[1], 0), tint((118, 84, 58), 175.0))
        # the soffit: one flat ring under the overhang
        for (a0, a1, b0, b1) in ((u0, u1, b.v1, v1), (u0, u1, v0, b.v0), (b.u1, u1, b.v0, b.v1), (u0, b.u0, b.v0, b.v1)):
            self.m.fquad("mp_golf_wood", fr, [(a0, b1, ze - 0.2), (a1, b1, ze - 0.2), (a1, b0, ze - 0.2), (a0, b0, ze - 0.2)],
                         (0, 0, -1), tint((140, 104, 74), 175.0))
        # caps on the ridge and the hips
        cap = tint((132, 80, 58), self.roof_mean)
        corners = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
        lines = [(r0, r1)] if np.hypot(r1[0] - r0[0], r1[1] - r0[1]) > 0.05 else []
        for cxy in corners:
            r = r0 if np.hypot(cxy[0] - r0[0], cxy[1] - r0[1]) < np.hypot(cxy[0] - r1[0], cxy[1] - r1[1]) else r1
            lines.append((cxy, r))
        for p, q in lines:
            zp = zr if p in (r0, r1) else ze
            zq = zr if q in (r0, r1) else ze
            self.d.tube("mp_golf_roof", [fr.W(p[0], p[1], zp + 0.05), fr.W(q[0], q[1], zq + 0.05)], 0.12, cap, k=6)
        b.roof = (u0, u1, v0, v1, ze, zr, r0, r1, tn)

    def roof_z(self, b, u, v):
        """The height of b's roof over frame point (u, v) (the face whose plane is lowest there)."""
        u0, u1, v0, v1, ze, zr, r0, r1, tn = b.roof
        d = min(u - u0, u1 - u, v - v0, v1 - v)
        return ze + d * tn

    def flat_roof(self, b):
        fr = b.fr
        z = b.eave
        self.m.fquad("mp_golf_flat", fr, [(b.u0, b.v0, z), (b.u1, b.v0, z), (b.u1, b.v1, z), (b.u0, b.v1, z)], (0, 0, 1),
                     (255, 255, 255), tile=4.0)
        # a sheet metal coping all round
        for (u0, u1, v0, v1) in ((b.u0 - 0.08, b.u1 + 0.08, b.v1 - 0.2, b.v1 + 0.08), (b.u0 - 0.08, b.u1 + 0.08, b.v0 - 0.08, b.v0 + 0.2),
                                 (b.u1 - 0.2, b.u1 + 0.08, b.v0, b.v1), (b.u0 - 0.08, b.u0 + 0.2, b.v0, b.v1)):
            self.m.fbox("mp_golf_metal", fr, u0, u1, v0, v1, z - 0.05, z + 0.32, tint((150, 152, 150), 255.0))

    # -- roof furniture
    def pv(self, b, uu, vv, side):
        """A solar array on one slope of b: uu, vv the frame box it covers (projected), side the slope's facing."""
        fr = b.fr
        tn = b.roof[8]
        pw, ph = 1.02, 1.72
        ax = 0 if side in ((0, 1), (0, -1)) else 1          # the eave runs along u (ax 0) or v
        lo, hi = (uu if ax == 0 else vv)
        across = (vv if ax == 0 else uu)
        cols = int((hi - lo) // pw)
        rows = int((across[1] - across[0]) / ph * 1.0)
        for i in range(cols):
            for j in range(rows):
                s0 = lo + i * pw
                a0 = across[0] + j * ph * math.cos(math.atan(tn))
                a1 = a0 + ph * math.cos(math.atan(tn)) - 0.03
                if ax == 0:
                    q = [(s0, a0), (s0 + pw - 0.02, a0), (s0 + pw - 0.02, a1), (s0, a1)]
                else:
                    q = [(a0, s0), (a1, s0), (a1, s0 + pw - 0.02), (a0, s0 + pw - 0.02)]
                P = [(p[0], p[1], self.roof_z(b, *p) + 0.12) for p in q]
                if any(abs(self.roof_z(b, *p) - self.plane_z(b, side, *p)) > 0.03 for p in q):
                    continue                                 # off this slope (a hip or the ridge)
                nf = (side[0] * tn, side[1] * tn, 1.0)
                uv = self.A.uv("pv")
                if side in ((0, -1), (-1, 0)):
                    P = [P[1], P[0], P[3], P[2]]
                self.d.fquad("mp_golf_atlas", fr, P, nf, (255, 255, 255), uvs=uv)

    def plane_z(self, b, side, u, v):
        u0, u1, v0, v1, ze, zr, r0, r1, tn = b.roof
        d = {(0, 1): v1 - v, (0, -1): v - v0, (1, 0): u1 - u, (-1, 0): u - u0}[side]
        return ze + d * tn

    def skylight(self, b, u, v, side, w=0.8, h=1.1):
        fr = b.fr
        z = self.roof_z(b, u, v)
        self.d.fbox("mp_golf_metal", fr, u - w / 2, u + w / 2, v - h / 2, v + h / 2, z - 0.1, z + 0.22, (70, 72, 74),
                    skip=("-z",))

    def chimney(self, b, u, v):
        z = self.roof_z(b, u, v)
        self.m.fbox("mp_golf_plaster", b.fr, u - 0.4, u + 0.4, v - 0.35, v + 0.35, z - 0.5, z + 1.3, self.Pl(b.col),
                    skip=("-z",))
        self.m.fbox("mp_golf_granite", b.fr, u - 0.48, u + 0.48, v - 0.43, v + 0.43, z + 1.3, z + 1.42, self.Gr(GRANITE))

    # -- the terrace building, the pergola, the hut, the stair
    def terrace(self):
        fr = F
        u0, u1, v0, v1 = 43.4, 51.2, -50.2, -20.0
        z0, z1 = G0 - 0.2, TERRACE
        P = self.Pl(ROSA)
        # walls (the north end is under the south wing's wall: none there)
        for (a, c, out) in (((u1, -20.0), (u1, v0), (1, 0)), ((u1, v0), (u0, v0), (0, -1)), ((u0, v0), (u0, -20.0), (-1, 0))):
            self.m.fquad("mp_golf_plaster", fr, [(a[0], a[1], z0 - 0.5), (c[0], c[1], z0 - 0.5), (c[0], c[1], z1),
                         (a[0], a[1], z1)], (out[0], out[1], 0), P, tile=2.0)
        # the pro shop: glazed front to the course and along the east side
        for s in np.arange(u0 + 0.5, u1 - 1.6, 1.75):
            self.m.fsign("mp_golf_atlas", fr, (s + 1.65, v0), (s, v0), z0 + 0.3, z0 + 2.6, (0, -1), self.A, "shop", off=0.03)
        for s in np.arange(-48.6, -31.0, 2.4):
            self.m.fsign("mp_golf_atlas", fr, (u1, s + 2.2), (u1, s), z0 + 0.2, z0 + 2.55, (1, 0), self.A, "french", off=0.03)
        for s in np.arange(-46.0, -24.0, 3.0):
            self.window(fr, np.array([u0, s]), np.array([0.0, 1.0]), (-1, 0), z0 + 1.0, 1.0, 1.3, "win")
        # terrace floor (stone flags) with a granite edge, glass railing on white posts
        self.m.fquad("mp_golf_flags", fr, [(u0, v0, z1), (u1, v0, z1), (u1, v1, z1), (u0, v1, z1)], (0, 0, 1),
                     (255, 255, 255), tile=3.0)
        self.m.fbox("mp_golf_granite", fr, u0 - 0.1, u1 + 0.1, v0 - 0.1, v1, z1 - 0.3, z1 + 0.04, self.Gr(GRANITE),
                    skip=("+z",))
        rail = [((u0 + 0.05, v1 - 4.5), (u0 + 0.05, v0 + 0.05)), ((u0 + 0.05, v0 + 0.05), (u1 - 0.05, v0 + 0.05)),
                ((u1 - 0.05, v0 + 0.05), (u1 - 0.05, v1 - 0.5))]
        for p, q in rail:
            self.railing(fr, np.array(p), np.array(q), z1)
        # parasols (white, square) and tables
        for (u, v) in ((47.6, -37.0), (47.3, -42.6), (45.4, -33.4)):
            self.parasol(fr, u, v, z1)
        # the bar kiosk at the south-west corner (grey box, a counter)
        self.m.fbox("mp_golf_metal", fr, 44.0, 45.4, -47.6, -45.2, z1, z1 + 2.2, tint((96, 98, 100), 255.0))
        self.m.fbox("mp_golf_granite", fr, 45.4, 45.9, -47.6, -45.2, z1, z1 + 1.1, self.Gr(GRANITE))
        # the pergola over the north part: white posts and beams, three white awnings sloping to the south
        zp = z1 + 2.9
        for u in (43.6, 47.3, 51.0):
            for v in (-20.4, -25.2, -29.9):
                self.m.fbox("mp_golf_metal", fr, u - 0.09, u + 0.09, v - 0.09, v + 0.09, z1, zp, self.Pl(WHITE),
                            skip=("-z",))
        for v in (-20.4, -25.2, -29.9):
            self.m.fbox("mp_golf_metal", fr, 43.4, 51.2, v - 0.08, v + 0.08, zp - 0.22, zp, self.Pl(WHITE))
        for k, (a, c) in enumerate(((-20.2, -23.5), (-23.5, -26.8), (-26.8, -30.1))):
            hi, lo = zp + 0.35 - 0.12 * k, zp + 0.05 - 0.12 * k
            Pq = [(43.4, c, lo), (51.2, c, lo), (51.2, a, hi), (43.4, a, hi)]
            self.d.fquad("mp_golf_cloth", fr, Pq, (0, -0.1, 1), (255, 255, 255), tile=2.0)
            self.d.fquad("mp_golf_cloth", fr, [Pq[1], Pq[0], Pq[3], Pq[2]], (0, 0.1, -1), (230, 230, 228), tile=2.0)
        # tables and chairs under the pergola (white tops)
        for u in (45.0, 48.6):
            for v in (-22.4, -27.4):
                self.table(fr, u, v, z1)

    def railing(self, fr, p, q, z):
        L = np.linalg.norm(q - p)
        t = (q - p) / L
        o = np.array([-t[1], t[0]])
        for s in np.arange(0, L + 0.01, 1.5):
            c = p + t * min(s, L)
            self.m.fbox("mp_golf_metal", fr, c[0] - 0.04, c[0] + 0.04, c[1] - 0.04, c[1] + 0.04, z, z + 1.05,
                        self.Pl(WHITE), skip=("-z",))
        pa, qa = p + o * 0.0, q + o * 0.0
        self.m.fquad("mp_golf_glass", fr, [(pa[0], pa[1], z + 0.08), (qa[0], qa[1], z + 0.08), (qa[0], qa[1], z + 1.0),
                     (pa[0], pa[1], z + 1.0)], (o[0], o[1], 0), (255, 255, 255))
        self.m.fquad("mp_golf_glass", fr, [(qa[0], qa[1], z + 0.08), (pa[0], pa[1], z + 0.08), (pa[0], pa[1], z + 1.0),
                     (qa[0], qa[1], z + 1.0)], (-o[0], -o[1], 0), (255, 255, 255))
        us, vs = sorted([p[0], q[0]]), sorted([p[1], q[1]])
        self.m.fbox("mp_golf_metal", fr, us[0] - 0.05, us[1] + 0.05, vs[0] - 0.05, vs[1] + 0.05, z + 1.0, z + 1.07,
                    self.Pl(WHITE))

    def parasol(self, fr, u, v, z, r=1.6):
        self.d.tube("mp_golf_metal", [fr.W(u, v, z), fr.W(u, v, z + 2.6)], 0.035, (220, 220, 216), k=6)
        top = fr.W(u, v, z + 2.75)
        cs = [fr.W(u + du * r, v + dv * r, z + 2.25) for du, dv in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for i in range(4):
            a, b = cs[i], cs[(i + 1) % 4]
            n = np.cross(b - a, top - a)
            self.d.tri("mp_golf_cloth", [a, b, top], n, [(0, 0), (1, 0), (0.5, 1)], (250, 250, 248))
            self.d.tri("mp_golf_cloth", [b, a, top], -n, [(0, 0), (1, 0), (0.5, 1)], (226, 226, 222))
        self.table(fr, u, v, z)

    def table(self, fr, u, v, z):
        self.m.fbox("mp_golf_metal", fr, u - 0.45, u + 0.45, v - 0.45, v + 0.45, z + 0.72, z + 0.76, self.Pl(WHITE))
        self.m.fbox("mp_golf_metal", fr, u - 0.04, u + 0.04, v - 0.04, v + 0.04, z, z + 0.72, (90, 90, 90), skip=("-z",))
        for du, dv in ((-0.8, 0), (0.8, 0), (0, -0.8), (0, 0.8)):
            cu, cv = u + du, v + dv
            self.d.fbox("mp_golf_metal", fr, cu - 0.22, cu + 0.22, cv - 0.22, cv + 0.22, z + 0.42, z + 0.46, (200, 196, 186),
                        skip=("-z",))
            bu, bv = cu + 0.22 * np.sign(du), cv + 0.22 * np.sign(dv)
            if du:
                self.d.fbox("mp_golf_metal", fr, min(cu + 0.2 * np.sign(du), bu), max(cu + 0.2 * np.sign(du), bu) + 0.03,
                            cv - 0.22, cv + 0.22, z + 0.46, z + 0.9, (200, 196, 186), skip=("-z",))
            else:
                self.d.fbox("mp_golf_metal", fr, cu - 0.22, cu + 0.22, min(cv + 0.2 * np.sign(dv), bv),
                            max(cv + 0.2 * np.sign(dv), bv) + 0.03, z + 0.46, z + 0.9, (200, 196, 186), skip=("-z",))

    def hut(self):
        """The hut beside the terrace: rubble walls, a red tile roof falling to the west."""
        fr = F
        u0, u1, v0, v1 = 38.0, 43.3, -36.0, -30.3
        z0 = G0
        S = self.St((160, 156, 150))
        hi, lo = z0 + 3.1, z0 + 2.4
        self.m.fbox("mp_golf_stone", fr, u0, u1, v0, v1, z0 - 0.5, lo, S, tile=2.0, skip=("+z",))
        # the gable parts over the low eave (east higher)
        for v in (v0, v1):
            out = (0, -1) if v == v0 else (0, 1)
            P3 = [(u0, v, lo), (u1, v, lo), (u1, v, hi)] if v == v1 else [(u1, v, lo), (u0, v, lo), (u1, v, hi)]
            self.m.ftri("mp_golf_stone", fr, P3, (out[0], out[1], 0), S, [(p[0] / 2, p[2] / 2) for p in P3])
        self.m.fquad("mp_golf_stone", fr, [(u1, v1, lo), (u1, v0, lo), (u1, v0, hi), (u1, v1, hi)], (1, 0, 0), S, tile=2.0)
        sl = (hi - lo) / (u1 - u0)
        Pq = [(u0 - 0.4, v0 - 0.4, lo - 0.4 * sl), (u1 + 0.3, v0 - 0.4, hi + 0.3 * sl), (u1 + 0.3, v1 + 0.4, hi + 0.3 * sl),
              (u0 - 0.4, v1 + 0.4, lo - 0.4 * sl)]
        uvs = [(p[1] / 4.0, p[0] / 4.0) for p in Pq]
        self.m.fquad("mp_golf_roof", fr, Pq, (-sl, 0, 1), tint(ROOF_RED, self.roof_mean), uvs=uvs)
        self.m.fquad("mp_golf_wood", fr, [Pq[1], Pq[0], Pq[3], Pq[2]], (sl, 0, -1), tint((120, 86, 60), 175.0))
        # a brown wooden door and the clock on the east wall (to the path)
        self.m.fsign("mp_golf_atlas", fr, (u1, -32.0), (u1, -34.0), z0, z0 + 2.2, (1, 0), self.A, "door", off=0.03)

    def stair(self, ground):
        """The curved stair round the putting green: from the terrace (TERRACE) down to the course; a gneiss wall
        outside (a parapet 1 m over the steps), the steps of granite, a low wall inside with the club's letters."""
        fr = F
        k = 44
        A = np.linspace(ARC_A0, ARC_A1, k + 1)
        g_end = ground(*F.W(*(ARC_C + ARC_R1 * np.array([math.cos(ARC_A1), math.sin(ARC_A1)])), 0)[:2])
        zt = lambda i: TERRACE - (TERRACE - g_end) * min(1.0, i / (k * 0.92))
        S = self.St((158, 154, 148))
        for i in range(k):
            a0, a1 = A[i], A[i + 1]
            e0, e1 = np.array([math.cos(a0), math.sin(a0)]), np.array([math.cos(a1), math.sin(a1)])
            z = zt(i + 0.5)
            ri, ro = ARC_R0, ARC_R1
            pi0, pi1, po0, po1 = ARC_C + ri * e0, ARC_C + ri * e1, ARC_C + ro * e0, ARC_C + ro * e1
            # tread and its riser
            self.m.fquad("mp_golf_granite", fr, [(pi0[0], pi0[1], z), (po0[0], po0[1], z), (po1[0], po1[1], z),
                         (pi1[0], pi1[1], z)], (0, 0, 1), self.Gr(GRANITE))
            if i + 1 < k:
                zn = zt(i + 1.5)
                if z - zn > 0.005:
                    self.m.fquad("mp_golf_granite", fr, [(pi1[0], pi1[1], zn), (po1[0], po1[1], zn), (po1[0], po1[1], z),
                                 (pi1[0], pi1[1], z)], (-math.sin(a1), math.cos(a1), 0),
                                 self.Gr(GRANITE))
            # outer wall (outside face from the ground, inside face over the tread)
            wo0, wo1 = ARC_C + (ro + 0.45) * e0, ARC_C + (ro + 0.45) * e1
            gz = min(ground(*F.W(wo0[0], wo0[1], 0)[:2]), ground(*F.W(wo1[0], wo1[1], 0)[:2]))
            top = z + 1.0
            self.m.fquad("mp_golf_stone", fr, [(wo1[0], wo1[1], gz - 0.5), (wo0[0], wo0[1], gz - 0.5), (wo0[0], wo0[1], top),
                         (wo1[0], wo1[1], top)], (e0[0] + e1[0], e0[1] + e1[1], 0), S, tile=2.0)
            self.m.fquad("mp_golf_stone", fr, [(po0[0], po0[1], z - 0.05), (po1[0], po1[1], z - 0.05), (po1[0], po1[1], top),
                         (po0[0], po0[1], top)], (-(e0[0] + e1[0]), -(e0[1] + e1[1]), 0), S, tile=2.0)
            self.m.fquad("mp_golf_granite", fr, [(po0[0], po0[1], top), (wo0[0], wo0[1], top), (wo1[0], wo1[1], top),
                         (po1[0], po1[1], top)], (0, 0, 1), self.Gr(GRANITE))
            # inner wall: the side of the stair towards the green (from the ground to the tread + 0.4)
            wi0, wi1 = ARC_C + (ri - 0.35) * e0, ARC_C + (ri - 0.35) * e1
            gi = min(ground(*F.W(wi0[0], wi0[1], 0)[:2]), ground(*F.W(wi1[0], wi1[1], 0)[:2]))
            ti = z + 0.45
            self.m.fquad("mp_golf_stone", fr, [(wi0[0], wi0[1], gi - 0.5), (wi1[0], wi1[1], gi - 0.5), (wi1[0], wi1[1], ti),
                         (wi0[0], wi0[1], ti)], (-(e0[0] + e1[0]), -(e0[1] + e1[1]), 0), S, tile=2.0)
            self.m.fquad("mp_golf_stone", fr, [(pi1[0], pi1[1], z - 0.05), (pi0[0], pi0[1], z - 0.05), (pi0[0], pi0[1], ti),
                         (pi1[0], pi1[1], ti)], (e0[0] + e1[0], e0[1] + e1[1], 0), S, tile=2.0)
            self.m.fquad("mp_golf_granite", fr, [(wi1[0], wi1[1], ti), (wi0[0], wi0[1], ti), (pi0[0], pi0[1], ti),
                         (pi1[0], pi1[1], ti)], (0, 0, 1), self.Gr(GRANITE))
            # the end caps
            if i == k - 1:
                for (p, q, ztop) in ((po1, wo1, top), (wi1, pi1, ti)):
                    self.m.fquad("mp_golf_stone", fr, [(q[0], q[1], gz - 0.5), (p[0], p[1], gz - 0.5), (p[0], p[1], ztop),
                                 (q[0], q[1], ztop)], (math.cos(a1 + math.pi / 2), math.sin(a1 + math.pi / 2), 0), S)
        # the letters on the inner wall's green side, in its middle stretch (bronze, standing out 2 cm)
        am = (ARC_A0 + ARC_A1) / 2 + math.radians(6)
        letters = NAME
        span = math.radians(34)
        rr = ARC_R0 - 0.38
        for j, ch in enumerate(letters):
            if ch == " ":
                continue
            aj = am + span / 2 - span * (j + 0.5) / len(letters)
            zl = zt(int((aj - ARC_A0) / (ARC_A1 - ARC_A0) * k) + 1) + 0.04      # under the inner wall's top there
            e = np.array([math.cos(aj), math.sin(aj)])
            tdir = np.array([math.sin(aj), -math.cos(aj)])
            c = ARC_C + rr * e
            self.letter(fr, ch, c - tdir * 0.17, c + tdir * 0.17, zl - 0.05, zl + 0.36, -e)

    def letter(self, fr, ch, a, b, z0, z1, out):
        cell = "L_" + ch
        if cell not in self.A.cells:
            im = Image.new("RGBA", (96, 112), (0, 0, 0, 0))
            dr._ctext(ImageDraw.Draw(im), (0, 0, 96, 112), ch, _font(INTER_B, 100), BRONZE + (255,))
            self.A.put(cell, im)
        self.d.fsign("mp_golf_letters", fr, a, b, z0, z1, out, self.A, cell, off=0.025)

    def flags(self, ground):
        fr = F
        for i, cell in enumerate(("flag_ch", "flag_ti", "flag_club")):
            u, v = 49.5 + 1.8 * i, 7.0
            z0 = ground(*F.W(u, v, 0)[:2]) - 0.3
            self.m.tube("mp_golf_metal", [fr.W(u, v, z0), fr.W(u, v, z0 + 8.3)], 0.05, (236, 236, 236), k=8)
            self.m.fbox("mp_golf_granite", fr, u - 0.2, u + 0.2, v - 0.2, v + 0.2, z0, z0 + 0.4, self.Gr(GRANITE))
            for out, (p, q) in (((0, 1), ((u + 0.06, v), (u + 1.0, v))), ((0, -1), ((u + 1.0, v), (u + 0.06, v)))):
                self.d.fsign("mp_golf_cloth2", fr, p, q, z0 + 6.4, z0 + 8.0, out, self.A, cell, off=0.01)

    def shrubs(self, ground):
        for (u, v, r) in ((14.0, 1.2, 0.6), (20.0, 0.9, 0.55), (31.5, 0.9, 0.7), (47.6, 2.2, 0.6), (55.0, 1.0, 0.6),
                          (42.8, -22.0, 0.7), (42.9, -27.0, 0.6), (52.0, -36.0, 0.8), (52.0, -44.0, 0.7)):
            z = ground(*F.W(u, v, 0)[:2])
            self.d.blob("mp_golf_leaf", F.W(u, v, z + r * 0.7), (r, r, r * 0.9), (64, 96, 48), self.rng)

    def build(self, ground):
        self.walls()
        b = {x.name: x for x in self.blocks}
        # solar arrays (orthophoto): west wing south slope (two), main building south slope, south wing both sides
        self.pv(b["west"], (1.6, 7.8), (-12.4 - OVER + 0.6, -9.2), (0, -1))
        self.pv(b["west"], (8.8, 11.9), (-12.4 - OVER + 0.6, -8.6), (0, -1))
        self.pv(b["main"], (25.2, 38.6), (-12.1 - OVER + 0.7, -7.4), (0, -1))
        self.pv(b["south"], (59.5 + OVER - 5.8, 59.5 + OVER - 0.6), (-17.6, -5.0), (1, 0))
        self.pv(b["south"], (41.7 - OVER + 0.6, 41.7 - OVER + 4.6), (-16.6, -9.6), (-1, 0))
        for (u, v, s) in ((31.0, -9.4, (0, -1)), (44.5, -13.0, (-1, 0)), (50.0, -16.5, (0, -1)), (52.5, -15.0, (0, -1)),
                          (40.0, -2.5, (0, 1)), (27.0, -2.4, (0, 1))):
            for bb in (b["main"], b["south"], b["bay"]):
                if bb.u0 + 1 < u < bb.u1 - 1 and bb.v0 + 1 < v < bb.v1 - 1:
                    self.skylight(bb, u, v, s)
                    break
        self.chimney(b["main"], 36.0, -5.0)
        self.chimney(b["west"], 6.0, -4.2)
        self.terrace()
        self.hut()
        self.stair(ground)
        self.flags(ground)
        self.shrubs(ground)


def materials(rel):
    L = f"/levels/{LEVEL_NAME}/{rel}"
    B = f"/levels/{LEVEL_NAME}/art/shapes/buildings"
    return [
        bng.material("mp_golf_plaster", color_map=f"{L}/t_golf_plaster.png", roughness=0.9, vert_color=True,
                     ground_type="ASPHALT"),
        bng.material("mp_golf_granite", color_map=f"{L}/t_golf_granite.png", roughness=0.6, vert_color=True,
                     ground_type="ROCK"),
        bng.material("mp_golf_stone", color_map=f"{L}/t_golf_stone.png", roughness=0.85, vert_color=True,
                     ground_type="ROCK"),
        bng.material("mp_golf_roof", color_map=f"{B}/t_roof_tegole_b.color.png", normal_map=f"{B}/t_roof_tegole_nm.normal.png",
                     roughness=0.8, vert_color=True, ground_type="ROCK"),
        bng.material("mp_golf_flat", color_map=f"{L}/t_golf_flat.png", roughness=0.95, ground_type="GRAVEL"),
        bng.material("mp_golf_flags", color_map=f"{L}/t_golf_flags.png", roughness=0.8, ground_type="ROCK"),
        bng.material("mp_golf_wood", color_map=f"{L}/t_golf_white.png", roughness=0.8, vert_color=True,
                     ground_type="WOOD"),
        bng.material("mp_golf_metal", color_map=f"{L}/t_golf_white.png", roughness=0.45, metallic=0.3, vert_color=True,
                     ground_type="METAL"),
        bng.material("mp_golf_glass", color_map=f"{L}/t_golf_glass.png", roughness=0.05, metallic=0.6, ground_type="METAL"),
        bng.material("mp_golf_atlas", color_map=f"{L}/t_golf_atlas.png", roughness=0.5, alpha_test=60, ground_type="METAL"),
        bng.material("mp_golf_letters", color_map=f"{L}/t_golf_atlas.png", roughness=0.4, alpha_test=60, ground_type="METAL"),
        bng.material("mp_golf_cloth", color_map=f"{L}/t_golf_cloth.png", roughness=0.85, vert_color=True,
                     ground_type="METAL"),
        bng.material("mp_golf_cloth2", color_map=f"{L}/t_golf_atlas.png", roughness=0.85, double_sided=True,
                     ground_type="METAL"),
        bng.material("mp_golf_leaf", color_map=f"{L}/t_golf_leaf.png", roughness=0.9, vert_color=True, ground_type="GRASS"),
    ]


# ------------------------------------------------------------------ cutting the old pieces out
CUT_GROUPS = ("buildings", "props/shopfronts")
CUT_ZONES = [(F, -1.0, 60.5, -21.0, 5.2), (F, 55.0, 78.0, -17.0, -1.5), (FE, -1.0, 15.4, -13.4, 1.0),
             (F, 37.0, 52.2, -51.2, -19.0)]


def cut_rule(c):
    r = np.zeros(len(c), bool)
    z = c[..., 2]
    for fr, u0, u1, v0, v1 in CUT_ZONES:
        u, v = fr.local(c)
        r |= (u > u0) & (u < u1) & (v > v0) & (v < v1) & (z < 312.5)
    # the curved wall of the survey (along the stair)
    u, v = F.local(c)
    rr = np.hypot(u - ARC_C[0], v - ARC_C[1])
    a = np.arctan2(v - ARC_C[1], u - ARC_C[0])
    r |= (rr > ARC_R0 - 1.2) & (rr < ARC_R1 + 1.5) & (a > ARC_A0 - 0.12) & (a < ARC_A1 + 0.12) & (z < 304)
    return r


class Ground:
    """The terrain's height at a world point (x, y)."""

    def __init__(self, root, lv):
        blk = None
        for l in open(os.path.join(root, lv, "main", "MissionGroup", "level_objects", "terrain", "items.level.json")):
            if l.strip():
                o = json.loads(l)
                if o.get("class") == "TerrainBlock":
                    blk = o
        self.x0, self.y0, self.z0 = blk["position"]
        self.maxh = float(blk["maxHeight"])
        self.sq = float(blk.get("squareSize", 1))
        p = os.path.join(root, lv, "theTerrain.ter")
        n = int(np.fromfile(p, "<u4", count=1, offset=1)[0])
        self.q = np.memmap(p, "<u2", "r", offset=5, shape=(n, n))

    def __call__(self, x, y):
        fx, fy = (x - self.x0) / self.sq, (y - self.y0) / self.sq
        c, r = int(fx), int(fy)
        a, b = fx - c, fy - r
        h = np.asarray(self.q[r:r + 2, c:c + 2], np.float64) / 65535.0 * self.maxh + self.z0
        return float((h[0, 0] * (1 - a) + h[0, 1] * a) * (1 - b) + (h[1, 0] * (1 - a) + h[1, 1] * a) * b)


def golf_club_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    rel = f"art/shapes/{GROUP}"
    shape, dshape = f"{lv}/{rel}/golf_club.dae", f"{lv}/{rel}/golf_club_decor.dae"
    if shape in zi.NameToInfo:
        print("golf_club: the level has the club house already, nothing done", flush=True)
        return 0
    new_files, stats = {}, {"removed": {}}
    gone, drop = set(), {}
    centre = F.W(45.0, -25.0, 0)[:2]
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
            V = optimize_level.parse(s)[0] + pos
            if not (np.hypot(V[:, 0] - centre[0], V[:, 1] - centre[1]) < 110).any():
                continue
            s2, nrem, _ = dr.rewrite_dae(s, pos, cut_rule)
            if nrem:
                stats["removed"][sn.rsplit("/", 1)[1]] = nrem
                if "<triangles" in s2:
                    new_files[sn] = s2.encode("utf-8")
                else:
                    gone.add(sn)
                    drop.setdefault(f, set()).add(o.get("persistentId"))
    for f, ids in drop.items():
        keep = [l for l in zi.read(f).decode("utf-8").splitlines() if l.strip() and json.loads(l).get("persistentId") not in ids]
        new_files[f] = ("\n".join(keep) + "\n").encode("utf-8")
    stats["objects_dropped"] = sorted(g.rsplit("/", 1)[1] for g in gone)
    print("golf_club: old pieces removed %s, emptied shapes dropped %s" % (stats["removed"], stats["objects_dropped"]),
          flush=True)
    files, A, means = textures()
    site = Site(A, means)
    roof_tex = f"{lv}/art/shapes/buildings/t_roof_tegole_b.color.png"
    try:
        import io
        site.roof_mean = float(np.asarray(Image.open(io.BytesIO(zi.read(roof_tex))).convert("RGB"), np.float32).mean())
    except Exception:
        site.roof_mean = 150.0
    ground = Ground(root, lv)
    site.build(ground)
    files["t_golf_atlas.png"] = A.im                 # the letters were added to the atlas while building
    tmpd = os.path.join(os.environ.get("TEMP", "/tmp"), f"golf_{os.getpid()}")
    os.makedirs(tmpd, exist_ok=True)
    for fn, im in files.items():
        p = os.path.join(tmpd, fn)
        im.save(p)
        new_files[f"{lv}/{rel}/{fn}"] = open(p, "rb").read()
    origin = np.array([*F.W(45.0, -20.0, 0)[:2], 290.0])
    items = []
    for mesh, sp, name, col in ((site.m, shape, "golf_club", True), (site.d, dshape, "golf_club_decor", False)):
        mb = mesh.builder(origin)
        stats[f"triangles_{name}"] = mb.triangle_count()
        p = os.path.join(tmpd, name + ".dae")
        mb.write_dae(p, name=name, origin=origin, detail=2, orient=False)
        new_files[sp] = open(p, "rb").read()
        o = bng.tsstatic("/" + sp, origin, collision=col)
        o["__parent"] = GROUP
        items.append(o)
    p = os.path.join(tmpd, "m.json")
    bng.write_materials(p, materials(rel))
    new_files[f"{lv}/{rel}/{GROUP}.materials.json"] = open(p, "rb").read()
    import shutil
    shutil.rmtree(tmpd, ignore_errors=True)
    props_items = f"{lv}/main/MissionGroup/props/items.level.json"
    groups = [json.loads(l) for l in zi.read(props_items).decode("utf-8").splitlines() if l.strip()]
    if GROUP not in {g.get("name") for g in groups}:
        groups.append({"name": GROUP, "class": "SimGroup", "persistentId": bng.pid(), "__parent": "props"})
    new_files[props_items] = ("\n".join(json.dumps(g, separators=(",", ":")) for g in groups) + "\n").encode("utf-8")
    new_files[f"{lv}/main/MissionGroup/props/{GROUP}/items.level.json"] = \
        ("\n".join(json.dumps(o, separators=(",", ":")) for o in items) + "\n").encode("utf-8")
    with zi.writer() as zo:
        for inf in zi.infolist():
            if inf.filename in new_files:
                zo.writestr(inf, new_files.pop(inf.filename))
            else:
                zo.writestr(inf, zi.read(inf))
        now = time.localtime()[:6]
        for name, data in sorted(new_files.items()):
            zo.writestr(zipfile.ZipInfo(name, now), data)
    print("golf_club: %d + %d triangles, written in %.0f s" % (stats["triangles_golf_club"],
          stats["triangles_golf_club_decor"], time.time() - t0), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(stats, open(report, "w"), indent=1)
    return 0
