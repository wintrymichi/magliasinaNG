"""The Albergo Gardenia (Villa Garni Gardenia, Via Valle 20, Caslano), modelled by hand (v3.2, 2026-12-18, michi:
"tutti quelli che mi hai proposto, 1 thread per edificio").

The level had it as a swissBUILDINGS3D box with the generic house facades: a pink three-storey house with a few
shuttered windows and shopfronts' parody banner. There is no open street photo of it (Mapillary and Panoramax: none
within 400 m on 2026-12-18; Wikimedia Commons: only far views of Caslano), so the shape comes from the survey roof
(LiDAR) and the SWISSIMAGE orthophoto, the look from the hotel's own website photos, used only as a guide (michi's
rule for the official sites: looked at, never downloaded nor put into a texture). They show a white villa of the
19th century:

- a symmetric south front of seven bays towards Via Valle: the ground floor rusticated (white blocks with grey
  joints) on a grey plinth, a grey string course, the piano nobile in smooth white plaster, a dark grey frieze and
  wide eaves; grey quoined pilaster strips at the corners and between the outer bays and the middle five, plain grey
  pilasters between the middle bays; tall windows with grey surrounds and sills and white louvred shutters; on the
  ground floor the entrance in the middle under a white awning with "Albergo" and the name (as a parody, NAME), two windows with small white
  awnings, two blind arches; lanterns beside the door;
- over the three middle bays an attic with three lunettes and its own short roof (the photo from the road);
- the roof (survey): hips at the front corners, a flat roof behind the attic (the name painted on it, orthophoto),
  two roof terraces at the back corners at the eaves' height with glass canopies and loungers;
- the garden falls about 3.3 m to the back (north): there a lower floor shows; the lawn with white loungers and a
  pergola; palms (Trachycarpus) in the front garden, a small terrace with a yellow and white umbrella.

Frame: u along the front towards the east (azimuth 88.8 deg) from the south-west corner O, v across it towards the
road (the front faces +v), z up. The old pieces are cut out of the merged building shapes (buildings, relief,
details, extras) and shopfronts' banner by triangle centroid; shopfronts.HANDMADE leaves the OSM hotel out. Two
shapes: the villa with collision, the windows, shutters, signs, plants and furniture without (decor).

A finishing step (after negozi_magliaso, before lod); alone: python build_level.py --finish gardenia_caslano.
Not idempotent: it refuses a level that has the shapes already.
"""
import json, math, os, time, zipfile
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import bng
import optimize_level
import da_renato as dr
import shopfronts
from config import LEVEL_NAME

GROUP = "gardenia_caslano"
O = np.array([795.05, -2366.45])
T = np.array([26.05, 0.55]) / np.hypot(26.05, 0.55)    # along the front, towards the east
N = np.array([T[1], -T[0]])                            # out of the front, towards the road (south)
# michi 2026-12-18: every company name in the level is a parody, never the real one (shopfronts.parody_name:
# Gardenia -> Gardenio)
NAME = shopfronts.parody_name("Gardenia", "n661105441")
OSM_IDS = ("n661105441",)

# the survey block (frame): front v = 0, back v = BACK; the hips meet the flat top at (HIP_U0 | HIP_U1, HIP_V)
L, BACK = 26.1, -16.3
HIP_U0, HIP_U1, HIP_V = 5.4, 20.4, -6.84
EAVE, TOP, TERRACE = 290.4, 293.3, 289.8              # survey heights (m)
F1 = 285.7                                             # the string course over the ground floor
QUOINS = (0.0, 4.55, 20.75, L - 0.8)                   # left edges of the 0.8 m quoined strips of the front
BAYS = (2.65, 6.86, 9.88, 12.9, 15.92, 18.94, 23.45)   # window axes of the front
PILASTERS = (8.37, 11.39, 14.41, 17.43)                # plain pilasters of the piano nobile
SIDE_BAYS = (-2.6, -6.3, -10.1, -13.8)                 # window axes of the side fronts
ATT = (7.6, 18.2, -1.6)                                # the attic: u from, to, its front wall at v

WHITE = (240, 239, 234)
GREY = (128, 130, 131)
DARK = (82, 84, 86)
STONE = (150, 151, 150)
INTER_B = "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"
SERIF = "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf"
SERIF_I = "/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf"


def W(u, v, z):
    u, v, z = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float), np.asarray(z, float))
    xy = O + u[..., None] * T + v[..., None] * N
    return np.concatenate([xy, z[..., None]], -1)


def frame(P):
    d = np.asarray(P)[..., :2] - O
    return d @ T, d @ N


class Mesh(dr.Mesh):
    """da_renato's mesh in this site's frame."""

    def face(self, mat, a, b, c, d, nf, col, tile=1.0, uvs=None):
        Fp = [W(*p) for p in (a, b, c, d)]
        n2 = nf[0] * T + nf[1] * N
        n = np.array([n2[0], n2[1], nf[2]])
        if uvs is None:
            if abs(nf[2]) > 0.7:
                uvs = [(p[0] / tile, p[1] / tile) for p in (a, b, c, d)]
            else:
                h = np.array([b[0] - a[0], b[1] - a[1]], float)
                Lh = np.hypot(*h)
                h = h / Lh if Lh > 1e-6 else np.array([1.0, 0.0])
                uvs = [((p[0] * h[0] + p[1] * h[1]) / tile, p[2] / tile) for p in (a, b, c, d)]
        self.quad(mat, Fp, n, uvs, col)

    def ftri(self, mat, pts, col, tile=1.0, n=None):
        """A triangle of frame points (u, v, z), uvs projected on its dominant plane."""
        P = np.array([W(*p) for p in pts])
        nn = np.cross(P[1] - P[0], P[2] - P[0]) if n is None else np.asarray(n, float)
        a = np.abs(nn)
        if a[2] >= max(a[0], a[1]):
            uv = [(p[0] / tile, p[1] / tile) for p in pts]
        else:
            uv = [(p[0] / tile + p[1] / tile, p[2] / tile) for p in pts]
        self.tri(mat, P, nn, uv, col)

    def poly_flat(self, mat, pts, z, up, col, tile=1.0):
        for i in range(1, len(pts) - 1):
            P = [W(p[0], p[1], z) for p in (pts[0], pts[i], pts[i + 1])]
            self.tri(mat, P, (0, 0, 1 if up else -1), [(p[0] / tile, p[1] / tile) for p in (pts[0], pts[i], pts[i + 1])], col)

    def wall(self, mat, a, b, z0, z1, out, col, tile=1.0):
        self.face(mat, (a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1), (out[0], out[1], 0), col, tile)

    def pic(self, mat, a, b, z0, z1, out, A, cell, off=0.02, col=(255, 255, 255)):
        """A picture of the atlas on the wall from a to b (left to right seen from outside), off m proud of it."""
        o = np.asarray(out, float) * off
        a, b = np.asarray(a, float) + o, np.asarray(b, float) + o
        self.face(mat, (a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1), (out[0], out[1], 0),
                  col, uvs=A.uv(cell))

    def pbox(self, mat, a, b, out, depth, z0, z1, col, tile=1.0, skip=("-z",)):
        """A box standing on the wall line from a to b, reaching depth m out of it."""
        a, b, o = np.asarray(a, float), np.asarray(b, float), np.asarray(out, float) * depth
        u0, u1 = min(a[0], b[0], a[0] + o[0], b[0] + o[0]), max(a[0], b[0], a[0] + o[0], b[0] + o[0])
        v0, v1 = min(a[1], b[1], a[1] + o[1], b[1] + o[1]), max(a[1], b[1], a[1] + o[1], b[1] + o[1])
        self.box(mat, u0, u1, v0, v1, z0, z1, col, tile, skip=skip)


class Ground:
    """The terrain's height under a frame point (negozi_magliaso.Ground in this frame)."""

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

    def __call__(self, u, v):
        x, y = W(u, v, 0)[:2]
        fx, fy = (x - self.x0) / self.sq, (y - self.y0) / self.sq
        c, r = int(fx), int(fy)
        a, b = fx - c, fy - r
        h = np.asarray(self.q[r:r + 2, c:c + 2], np.float64) / 65535.0 * self.maxh + self.z0
        return float((h[0, 0] * (1 - a) + h[0, 1] * a) * (1 - b) + (h[1, 0] * (1 - a) + h[1, 1] * a) * b)


# ------------------------------------------------------------------ textures
def _noise(n, scale, amp, seed):
    g = np.random.default_rng(seed).standard_normal((n // scale + 2, n // scale + 2))
    im = Image.fromarray(((g - g.min()) / np.ptp(g) * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC)
    return (np.asarray(im, np.float32) / 255 - 0.5) * 2 * amp


def textures():
    rng = np.random.default_rng(1890)
    files = {}
    n = 512
    y, x = np.mgrid[0:n, 0:n]
    # smooth white plaster, 2 m a tile
    pl = 236 + _noise(n, 32, 3, 1) + _noise(n, 4, 1.5, 2) + rng.normal(0, 1.2, (n, n))
    files["t_gard_plaster.png"] = Image.fromarray(np.clip(np.stack([pl, pl * 0.997, pl * 0.985], -1), 0, 255).astype(np.uint8))
    # the rustication of the ground floor: courses 0.45 m, blocks 0.9 m staggered, V joints in grey; 3.6 m a tile
    # (512 px: 142 px a metre)
    ppm = n / 3.6
    ch, bw = 0.45 * ppm, 0.9 * ppm
    row = (y / ch).astype(int)
    xs = (x + (row % 2) * bw / 2) % bw
    ys = y % ch
    rs = 234 + _noise(n, 32, 3, 3) + rng.normal(0, 1.2, (n, n))
    jy = np.clip(1 - np.abs(ys - 0) / 5.0, 0, 1) + np.clip(1 - np.abs(ys - ch) / 5.0, 0, 1)
    jx = np.clip(1 - np.abs(xs) / 4.0, 0, 1) + np.clip(1 - np.abs(xs - bw) / 4.0, 0, 1)
    rs = rs - 105 * np.clip(np.maximum(jy, jx), 0, 1)
    rs = rs - 10 * np.clip(1 - np.abs(ys - 6) / 4.0, 0, 1)                  # the shadow under each course
    files["t_gard_rust.png"] = Image.fromarray(np.clip(np.stack([rs, rs * 0.997, rs * 0.985], -1), 0, 255).astype(np.uint8))
    # grey stone (bands, quoins, surrounds): fine granular, 2 m a tile
    st = 190 + _noise(n, 16, 6, 4) + rng.normal(0, 7, (n, n))
    files["t_gard_stone.png"] = Image.fromarray(np.clip(np.repeat(st[..., None], 3, -1), 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6))
    # the roof: dark interlocking tiles, courses 0.36 m, tiles 0.3 m; 3.6 m a tile (u across the slope, v up it)
    cw, cr = 0.3 * ppm, 0.36 * ppm
    rr = (y / cr).astype(int)
    tx = (x + (rr % 2) * cw / 2) % cw
    ty = y % cr
    tone = rng.normal(0, 7, (int(n / cr) + 2, int(n / cw) + 2))[rr, ((x + (rr % 2) * cw / 2) // cw).astype(int) % int(n / cw)]
    rf = 92 + tone + 22 * np.sin(np.pi * tx / cw) - 40 * (ty > cr - 7) + 14 * (ty / cr) + _noise(n, 64, 6, 5)
    files["t_gard_tiles.png"] = Image.fromarray(np.clip(np.stack([rf * 1.02, rf * 0.96, rf * 0.92], -1), 0, 255).astype(np.uint8))
    files["t_gard_gravel.png"] = dr.gravel_roof(1024, 31)
    # terrace slabs (terracotta, the pool photo), 2 m a tile, slabs 0.4 m
    s4 = 0.4 * n / 2.0
    tt = 168 + rng.normal(0, 8, (6, 6))[(y // s4).astype(int) % 6, (x // s4).astype(int) % 6] + _noise(n, 16, 5, 6)
    tt[(x % s4 < 2) | (y % s4 < 2)] = 120
    files["t_gard_slabs.png"] = Image.fromarray(np.clip(np.stack([tt * 1.0, tt * 0.72, tt * 0.56], -1), 0, 255).astype(np.uint8))
    files["t_gard_white.png"] = Image.new("RGB", (8, 8), (255, 255, 255))
    gl = np.zeros((64, 64, 3), np.float32) + [46, 54, 60]
    gl += np.linspace(18, -8, 64)[:, None, None]
    files["t_gard_glass.png"] = Image.fromarray(np.clip(gl, 0, 255).astype(np.uint8))
    lf = np.clip(170 + _noise(n, 6, 60, 7) + rng.normal(0, 25, (n, n)), 40, 255)
    files["t_gard_leaf.png"] = Image.fromarray(np.repeat(lf[..., None], 3, -1).astype(np.uint8))

    A = dr.Atlas(2048)
    F = dr._font
    # a window: grey frame, two casements of three panes, a curtain behind (1.25 x 2.3 m: 250 x 460 px)
    for name, lit in (("win", False), ("win_b", True)):
        im = Image.new("RGBA", (250, 460), (226, 226, 222, 255))
        d = ImageDraw.Draw(im)
        for k in range(2):
            x0 = 14 + k * 113
            for r in range(3):
                y0 = 14 + r * 146
                glass = (64, 72, 80) if not lit else (88, 92, 96)
                d.rectangle([x0, y0, x0 + 108, y0 + 138], fill=glass)
                d.rectangle([x0 + (60 if k == 0 else 0), y0, x0 + (108 if k == 0 else 48), y0 + 138],
                            fill=(214, 206, 188) if r < 2 else (190, 182, 166))       # the curtains drawn half
        d.rectangle([122, 0, 128, 459], fill=(200, 200, 196))
        A.put(name, im.filter(ImageFilter.GaussianBlur(0.5)))
    # a small window of the lower floor at the back (1.0 x 1.4 m)
    im = Image.new("RGBA", (200, 280), (220, 220, 216, 255))
    d = ImageDraw.Draw(im)
    for k in range(2):
        d.rectangle([12 + k * 91, 12, 12 + k * 91 + 84, 266], fill=(58, 66, 72))
    A.put("win_s", im)
    # a white louvred shutter (0.62 x 2.3 m)
    im = Image.new("RGBA", (124, 460), (236, 236, 232, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 123, 459], outline=(214, 214, 210), width=7)
    for yy in range(14, 446, 9):
        d.line([(9, yy), (114, yy)], fill=(188, 188, 184), width=2)
        d.line([(9, yy + 2), (114, yy + 2)], fill=(250, 250, 248), width=1)
    d.rectangle([0, 222, 123, 236], fill=(226, 226, 222))
    A.put("shutter", im)
    # the entrance: a dark green-grey glazed door with a transom (1.5 x 2.9 m)
    im = Image.new("RGBA", (300, 580), (70, 78, 74, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([20, 20, 279, 120], fill=(54, 62, 68))
    for k in range(2):
        x0 = 20 + k * 134
        d.rectangle([x0, 140, x0 + 126, 400], fill=(52, 60, 66))
        d.rectangle([x0 + 10, 420, x0 + 116, 560], outline=(90, 98, 94), width=6)
    d.rectangle([146, 140, 152, 579], fill=(96, 104, 100))
    A.put("door", im)
    # a lunette of the attic (semicircle, 1.1 x 0.55 m) on alpha
    im = Image.new("RGBA", (440, 220), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.pieslice([0, 0, 439, 439], 180, 360, fill=(150, 152, 152, 255))
    d.pieslice([26, 26, 413, 413], 180, 360, fill=(52, 60, 66, 255))
    for a in (225, 270, 315):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        d.line([(220, 220), (220 + 200 * c, 220 + 200 * s)], fill=(210, 210, 206), width=8)
    A.put("lunette", im)
    # a blind arch: a shallow white niche with its shade (1.3 x 2.6 m)
    im = Image.new("RGBA", (260, 520), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.pieslice([0, 0, 259, 259], 180, 360, fill=(206, 206, 202, 255))
    d.rectangle([0, 130, 259, 519], fill=(206, 206, 202, 255))
    d.pieslice([16, 16, 243, 243], 180, 360, fill=(228, 228, 224, 255))
    d.rectangle([16, 130, 243, 519], fill=(228, 228, 224, 255))
    A.put("arch", im)
    # the awning over the door: white canvas, "Albergo" over the parody NAME in grey serif (2.0 x 0.9 m)
    im = Image.new("RGBA", (800, 360), (244, 244, 240, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 799, 359], outline=(214, 214, 210), width=6)
    dr._ctext(d, (0, 30, 800, 120), "Albergo", F(SERIF_I, 74), (120, 122, 124))
    dr._ctext(d, (0, 130, 800, 330), NAME.upper(), F(SERIF, 150), (110, 112, 114), spacing=6)
    A.put("awning_sign", im)
    im = Image.new("RGBA", (256, 128), (244, 244, 240, 255))
    ImageDraw.Draw(im).rectangle([0, 0, 255, 127], outline=(214, 214, 210), width=4)
    A.put("awning", im)
    # the name painted on the flat roof (orthophoto), read from the south
    im = Image.new("RGBA", (1400, 260), (0, 0, 0, 0))
    dr._ctext(ImageDraw.Draw(im), (0, 0, 1400, 260), NAME.upper(), F(SERIF, 210), (222, 222, 216, 255), spacing=10)
    A.put("roof_name", im)
    # the umbrella: yellow and white sectors
    im = Image.new("RGBA", (256, 256), (250, 250, 246, 255))
    d = ImageDraw.Draw(im)
    for k in range(0, 256, 32):
        d.rectangle([k, 0, k + 15, 255], fill=(246, 206, 60))
    A.put("umbrella", im)
    # a palm frond (Trachycarpus fan) on alpha; the clear pixels carry the leaf colour, or a scaled-down
    # atlas blends the thin leaves with black (dark flecks in the renders)
    im = Image.new("RGBA", (256, 256), (92, 134, 62, 0))
    d = ImageDraw.Draw(im)
    for k in range(25):
        a = math.radians(200 + k * 140 / 24)
        d.line([(128, 250), (128 + 128 * math.cos(a) * 0.98, 250 + 240 * math.sin(a))], fill=(92, 134, 62, 255), width=9)
    A.put("frond", im.filter(ImageFilter.GaussianBlur(0.6)))
    # the lantern (0.4 x 0.7 m)
    im = Image.new("RGBA", (80, 140), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.polygon([(10, 30), (70, 30), (60, 120), (20, 120)], fill=(34, 36, 38, 255))
    d.polygon([(20, 40), (60, 40), (54, 110), (26, 110)], fill=(230, 214, 160, 255))
    d.polygon([(4, 30), (76, 30), (40, 4)], fill=(34, 36, 38, 255))
    A.put("lantern", im)
    files["t_gard_atlas.png"] = A.im
    means = {k: float(np.asarray(files[k].convert("L"), np.float32).mean())
             for k in ("t_gard_plaster.png", "t_gard_rust.png", "t_gard_stone.png", "t_gard_tiles.png")}
    return files, A, means


# ------------------------------------------------------------------ the villa
OUT = {"front": (0, 1), "back": (0, -1), "west": (-1, 0), "east": (1, 0)}


class Villa:
    def __init__(self, ground, A, means):
        self.g = ground
        self.A = A
        self.m = Mesh()
        self.d = Mesh()
        self.rng = np.random.default_rng(20)
        self.P = lambda rgb: dr.tint(rgb, means["t_gard_plaster.png"])
        self.R = lambda rgb: dr.tint(rgb, means["t_gard_rust.png"])
        self.S = lambda rgb: dr.tint(rgb, means["t_gard_stone.png"])
        self.front_g = float(np.median([ground(u, 2.0) for u in np.arange(1.0, L, 2.0)]))
        self.back_g = float(np.median([ground(u, BACK - 3.0) for u in np.arange(1.0, L, 2.0)]))
        self.G0 = self.front_g + 0.05                     # the ground floor's sill line (the entrance step)
        self.foot = min(self.back_g, self.front_g) - 0.6

    # -- the walls
    def edges(self, z):
        """The outline (frame points, counter-clockwise from the south-west corner) of the villa at height z."""
        if z < TERRACE:
            return [(0, BACK), (L, BACK), (L, 0), (0, 0)][::-1]
        if z < EAVE:
            return [(0, 0), (L, 0), (L, HIP_V), (HIP_U1, HIP_V), (HIP_U1, BACK), (HIP_U0, BACK), (HIP_U0, HIP_V), (0, HIP_V)]
        return [(HIP_U0, HIP_V), (HIP_U1, HIP_V), (HIP_U1, BACK), (HIP_U0, BACK)]

    def band(self, z0, z1, mat, col, tile, ring=None):
        """Walls of the outline at that height from z0 to z1, facing out; over the eaves only the attic storey's back
        and sides (its front is under the front slope)."""
        for a, b, out in self._sides(ring or self.edges((z0 + z1) / 2)):
            if z1 > EAVE and out[1] > 0.5:
                continue
            self.m.wall(mat, a, b, z0, z1, out, col, tile)

    def walls(self):
        m, P, R, S = self.m, self.P, self.R, self.S
        G0 = self.G0
        self.band(self.foot, G0 + 0.4, "mp_gard_stone", S(STONE), 2.0)          # the plinth
        self.band(G0 + 0.4, F1 - 0.25, "mp_gard_rust", R(WHITE), 3.6)          # the rusticated ground floor
        self.band(F1 - 0.25, F1 + 0.1, "mp_gard_stone", S(GREY), 2.0)           # string course (flush part)
        self.band(F1 + 0.1, TERRACE, "mp_gard_plaster", P(WHITE), 2.0)
        self.band(TERRACE, EAVE - 0.6, "mp_gard_plaster", P(WHITE), 2.0)
        self.band(EAVE - 0.6, EAVE, "mp_gard_stone", S(DARK), 2.0)             # the frieze under the eaves
        self.band(EAVE, TOP, "mp_gard_plaster", P(WHITE), 2.0)                   # the back of the attic storey
        # the string course proud of the wall all round, the frieze's moulding on the front block
        ring = [(0, BACK), (L, BACK), (L, 0), (0, 0)]
        for a, b, out in self._sides(ring):
            m.pbox("mp_gard_stone", a, b, out, 0.12, F1 - 0.22, F1 + 0.06, S(GREY), 2.0, skip=())
        for a, b, out in self._sides([(0, HIP_V), (L, HIP_V), (L, 0), (0, 0)]):
            if out[1] < -0.5:
                continue
            m.pbox("mp_gard_stone", a, b, out, 0.1, EAVE - 0.62, EAVE - 0.5, S(DARK), 2.0, skip=())
        # the wings' parapets round the terraces
        for (u0, u1) in ((0, HIP_U0), (HIP_U1, L)):
            m.box("mp_gard_stone", u0, u1, BACK, BACK + 0.25, TERRACE, TERRACE + 0.28, S(GREY), 2.0, skip=("-z",))
            uu = u0 if u0 == 0 else u1 - 0.25
            m.box("mp_gard_stone", uu, uu + 0.25, BACK, HIP_V, TERRACE, TERRACE + 0.28, S(GREY), 2.0, skip=("-z",))
            m.poly_flat("mp_gard_slabs", [(u0, BACK), (u1, BACK), (u1, HIP_V), (u0, HIP_V)], TERRACE + 0.02, True,
                        (255, 255, 255), tile=2.0)
        # the back of the attic over the flat roof: a parapet with a stone coping
        m.box("mp_gard_stone", HIP_U0, HIP_U1, BACK, BACK + 0.25, TOP, TOP + 0.35, S(GREY), 2.0, skip=("-z",))
        for uu in (HIP_U0, HIP_U1 - 0.25):
            m.box("mp_gard_stone", uu, uu + 0.25, BACK, HIP_V, TOP, TOP + 0.35, S(GREY), 2.0, skip=("-z",))
        # the wings' gable ends under the hips (v = HIP_V, facing the terraces)
        for u0, u1, hi in ((0, HIP_U0, HIP_U0), (HIP_U1, L, HIP_U1)):
            lo = u0 if hi == u1 else u1
            m.ftri("mp_gard_plaster", [(lo, HIP_V, EAVE), (hi, HIP_V, TOP), (hi, HIP_V, EAVE)], P(WHITE), 2.0,
                   n=(-N[0], -N[1], 0))
        # the quoined strips: blocks alternately 0.8 and 0.55 m wide, 0.45 m high, proud 0.08 m
        for u0 in QUOINS:
            self._quoins("front", u0, 0.8)
        for k, v0 in enumerate((-0.8, BACK + 0.0)):
            self._quoins("west", v0, 0.8)
            self._quoins("east", v0, 0.8)
        self._quoins("back", 0.0, 0.8)
        self._quoins("back", L - 0.8, 0.8)
        # plain pilasters between the middle bays of the piano nobile
        for u in PILASTERS:
            m.box("mp_gard_stone", u - 0.22, u + 0.22, -0.02, 0.07, F1 + 0.06, EAVE - 0.62, S(GREY), 2.0, skip=("-z", "+z"))

    def _sides(self, ring):
        P = np.asarray(ring, float)
        area = 0.5 * np.sum(P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1])
        for i in range(len(P)):
            a, b = P[i], P[(i + 1) % len(P)]
            e = b - a
            out = np.array([e[1], -e[0]]) if area > 0 else np.array([-e[1], e[0]])
            yield a, b, out / np.hypot(*out)

    def _quoins(self, side, s0, w):
        """Quoin blocks on a front: s0 is the strip's start along it (u on front/back, v on the sides)."""
        m, S = self.m, self.S
        z0 = self.G0 + 0.4 if side == "front" else self.foot + 0.6 if side != "back" else self.back_g + 0.4
        z = z0
        k = 0
        while z < EAVE - 0.65:
            z1 = min(z + 0.45, EAVE - 0.62)
            ww = w if k % 2 == 0 else w * 0.7
            if side in ("front", "back"):
                corner_right = s0 > L / 2
                a = s0 + (w - ww) if corner_right and side == "front" else s0
                vv = 0.0 if side == "front" else BACK
                v0, v1 = (vv - 0.02, vv + 0.08) if side == "front" else (vv - 0.08, vv + 0.02)
                m.box("mp_gard_stone", a, a + ww, v0, v1, z + 0.02, z1 - 0.02, S(GREY), 2.0, skip=())
            else:
                uu = 0.0 if side == "west" else L
                u0, u1 = (uu - 0.08, uu + 0.02) if side == "west" else (uu - 0.02, uu + 0.08)
                b0 = -ww if s0 > BACK + 1 else BACK
                m.box("mp_gard_stone", u0, u1, b0, b0 + ww, z + 0.02, z1 - 0.02, S(GREY), 2.0, skip=())
            z = z1
            k += 1

    # -- the openings
    def window(self, side, s, z0, w=1.25, h=2.3, shutters=True, cell="win", sill=True, mesh=None):
        """A window with its grey surround on a front at position s along it (frame u or v), bottom z0."""
        m, d, A, S = self.m, self.d, self.A, self.S
        a, b, out = self._at(side, s, w)
        d.pic("mp_gard_atlas", a, b, z0, z0 + h, out, A, cell, off=0.015)
        t = (b - a) / np.hypot(*(b - a))
        # the surround: 0.16 m wide, proud 0.06
        for p0, p1 in ((a - t * 0.16, a), (b, b + t * 0.16)):
            m.pbox("mp_gard_stone", p0, p1, out, 0.06, z0 - 0.02, z0 + h + 0.16, S(GREY), 2.0, skip=("-z",))
        m.pbox("mp_gard_stone", a - t * 0.16, b + t * 0.16, out, 0.06, z0 + h, z0 + h + 0.16, S(GREY), 2.0)
        if sill:
            m.pbox("mp_gard_stone", a - t * 0.26, b + t * 0.26, out, 0.14, z0 - 0.12, z0, S(GREY), 2.0, skip=())
        if shutters:
            for p0, p1 in ((a - t * 0.8, a - t * 0.18), (b + t * 0.18, b + t * 0.8)):
                d.pic("mp_gard_atlas", p0, p1, z0, z0 + h, out, A, "shutter", off=0.05)
                d.pic("mp_gard_atlas", p1, p0, z0, z0 + h, -np.asarray(out), A, "shutter", off=-0.04,
                      col=(220, 220, 220))

    def _at(self, side, s, w):
        if side == "front":
            return np.array([s - w / 2, 0.0]), np.array([s + w / 2, 0.0]), np.array([0.0, 1.0])
        if side == "back":
            return np.array([s + w / 2, BACK]), np.array([s - w / 2, BACK]), np.array([0.0, -1.0])
        if side == "west":
            return np.array([0.0, s + w / 2]), np.array([0.0, s - w / 2]), np.array([-1.0, 0.0])
        return np.array([L, s - w / 2]), np.array([L, s + w / 2]), np.array([1.0, 0.0])

    def openings(self):
        m, d, A, S, G0 = self.m, self.d, self.A, self.S, self.G0
        zg, zn = G0 + 0.95, F1 + 0.75
        for i, s in enumerate(BAYS):
            self.window("front", s, zn)
            if i == 3:
                self.entrance(s)
            elif i in (1, 5):
                a, b, out = self._at("front", s, 1.4)
                d.pic("mp_gard_cut", a, b, G0 + 0.55, G0 + 3.35, out, A, "arch", off=0.01)
            else:
                self.window("front", s, zg, shutters=i in (0, 6))
                if i in (2, 4):                           # small white awnings, the photos
                    self.awning(s, zg + 2.35, 1.5, 0.7, "awning")
        for side in ("west", "east"):
            for s in SIDE_BAYS:
                self.window(side, s, zn)
                gz = self.g(0 if side == "west" else L, s)
                if gz < zg - 0.5:
                    self.window(side, s, max(gz + 0.9, self.back_g + 0.8), w=1.0, h=1.4, shutters=False, cell="win_s",
                                sill=False)
                if gz < zg - 0.3 and s > -8:
                    continue
                self.window(side, s, zg)
        for s in BAYS:
            self.window("back", s, self.back_g + 0.8, w=1.0, h=1.4, shutters=False, cell="win_s", sill=False)
            self.window("back", s, zg)
            self.window("back", s, zn)
            if HIP_U0 + 1 < s < HIP_U1 - 1:
                self.window("back", s, TERRACE + 0.6, h=2.2, shutters=False, cell="win_b")
        # French windows of the attic storey onto the terraces
        for side_u, out in ((HIP_U0, (-1.0, 0.0)), (HIP_U1, (1.0, 0.0))):
            for vv in (-9.0, -13.0):
                a, b = np.array([side_u, vv + 0.65 * out[0]]), np.array([side_u, vv - 0.65 * out[0]])
                d.pic("mp_gard_atlas", a, b, TERRACE + 0.3, TERRACE + 2.6, out, A, "win_b", off=0.015)

    def entrance(self, s):
        m, d, A, S, G0 = self.m, self.d, self.A, self.S, self.G0
        a, b, out = self._at("front", s, 1.5)
        d.pic("mp_gard_atlas", a, b, G0 + 0.15, G0 + 3.05, out, A, "door", off=0.015)
        t = np.array([1.0, 0.0])
        for p0, p1 in ((a - t * 0.22, a), (b, b + t * 0.22)):
            m.pbox("mp_gard_stone", p0, p1, out, 0.08, G0 + 0.1, G0 + 3.25, S(GREY), 2.0)
        m.pbox("mp_gard_stone", a - t * 0.22, b + t * 0.22, out, 0.08, G0 + 3.05, G0 + 3.3, S(GREY), 2.0)
        # three granite steps out to the garden
        for k in range(3):
            m.box("mp_gard_stone", s - 1.3 + 0.1 * k, s + 1.3 - 0.1 * k, 0.0, 1.2 - 0.35 * k, G0 - 0.6, G0 + 0.15 - 0.15 * (2 - k),
                  S((176, 176, 172)), 2.0, skip=("-z",))
        self.awning(s, G0 + 3.4, 2.1, 1.0, "awning_sign")
        for uu in (s - 1.15, s + 1.15):
            d.pic("mp_gard_cut", (uu - 0.2, 0.0), (uu + 0.2, 0.0), G0 + 2.0, G0 + 2.7, (0, 1), A, "lantern", off=0.18)
            m.box("mp_gard_stone", uu - 0.03, uu + 0.03, 0.0, 0.2, G0 + 2.66, G0 + 2.72, (40, 40, 40))

    def awning(self, s, z, w, depth, cell):
        """A white awning hanging out from the front at u = s: its sloping canvas and the printed valance."""
        d, A = self.d, self.A
        u0, u1 = s - w / 2, s + w / 2
        zt, zb = z + 0.45, z - 0.05
        d.face("mp_gard_cloth", (u0, depth, zb), (u1, depth, zb), (u1, 0.02, zt), (u0, 0.02, zt), (0, 0.6, 0.8),
               (246, 246, 242), uvs=A.uv("awning"))
        d.face("mp_gard_cloth", (u1, depth, zb), (u0, depth, zb), (u0, 0.02, zt), (u1, 0.02, zt), (0, -0.6, -0.8),
               (210, 210, 206), uvs=A.uv("awning"))
        hv = 0.3 if cell == "awning" else 0.55
        d.pic("mp_gard_cloth", (u0, depth), (u1, depth), zb - hv, zb, (0, 1), A, cell, off=0.0)
        d.pic("mp_gard_cloth", (u1, depth), (u0, depth), zb - hv, zb, (0, -1), A, "awning", off=0.0, col=(220, 220, 220))
        for uu in (u0, u1):
            d.face("mp_gard_cloth", (uu, 0.02, zt), (uu, depth, zb), (uu, depth, zb - hv), (uu, 0.02, zb - hv),
                   (1 if uu == u1 else -1, 0, 0), (236, 236, 232), uvs=A.uv("awning"))

    # -- the roofs
    def roofs(self):
        m, d, A, S = self.m, self.d, self.A, self.S
        tile = (255, 255, 255)
        fo = 0.7
        so = fo * HIP_U0 / -HIP_V                         # the side overhang that gives the same eave height
        ze = EAVE - 0.7 * (TOP - EAVE) / -HIP_V
        # front slope (trapezoid) and the two side slopes, eaves 0.7 m out
        A0, A1 = (-so, fo, ze), (L + so, fo, ze)
        B0, B1 = (HIP_U0, HIP_V, TOP), (HIP_U1, HIP_V, TOP)
        m.ftri("mp_gard_tiles", [A0, A1, B1], tile, 3.6)
        m.ftri("mp_gard_tiles", [A0, B1, B0], tile, 3.6)
        m.ftri("mp_gard_tiles", [(-so, HIP_V, ze), A0, B0], tile, 3.6)
        m.ftri("mp_gard_tiles", [A1, (L + so, HIP_V, ze), B1], tile, 3.6)
        # the soffits under the eaves (dark), the gutter edge
        m.face("mp_gard_stone", (-so, fo, ze - 0.02), (0, 0, ze - 0.02), (L, 0, ze - 0.02), (L + so, fo, ze - 0.02),
               (0, 0, -1), S(DARK), 2.0)
        m.face("mp_gard_stone", (-so, HIP_V, ze - 0.02), (0, HIP_V, ze - 0.02), (0, 0, ze - 0.02), (-so, fo, ze - 0.02),
               (0, 0, -1), S(DARK), 2.0)
        m.face("mp_gard_stone", (L, HIP_V, ze - 0.02), (L + so, HIP_V, ze - 0.02), (L + so, fo, ze - 0.02), (L, 0, ze - 0.02),
               (0, 0, -1), S(DARK), 2.0)
        m.box("mp_gard_stone", -so, L + so, fo - 0.12, fo, ze - 0.2, ze + 0.02, S(DARK), 2.0)
        m.box("mp_gard_stone", -so, -so + 0.12, HIP_V, fo, ze - 0.2, ze + 0.02, S(DARK), 2.0)
        m.box("mp_gard_stone", L + so - 0.12, L + so, HIP_V, fo, ze - 0.2, ze + 0.02, S(DARK), 2.0)
        # the gable ends' overhang closes onto the terraces' side: the triangle over the soffit
        for lo, hi in ((-so, HIP_U0), (L + so, HIP_U1)):
            m.ftri("mp_gard_plaster", [(lo, HIP_V, ze), (hi, HIP_V, TOP), (hi, HIP_V, ze)], self.P(WHITE), 2.0,
                   n=(-N[0], -N[1], 0))
        # the flat roof behind (gravel) and the name painted on it
        m.poly_flat("mp_gard_gravel", [(HIP_U0, BACK), (HIP_U1, BACK), (HIP_U1, HIP_V), (HIP_U0, HIP_V)], TOP, True,
                    (255, 255, 255), tile=4.0)
        cu, cv = 13.0, -10.4
        w, h = 7.0, 7.0 * 260 / 1400
        uvq = A.uv("roof_name")
        d.face("mp_gard_cut", (cu - w / 2, cv - h / 2, TOP + 0.02), (cu + w / 2, cv - h / 2, TOP + 0.02),
               (cu + w / 2, cv + h / 2, TOP + 0.02), (cu - w / 2, cv + h / 2, TOP + 0.02), (0, 0, 1), (255, 255, 255),
               uvs=uvq)
        # the stack over the stairs (orthophoto) and the vents at the back
        m.box("mp_gard_plaster", 11.0, 16.0, -8.9, HIP_V + 0.05, TOP, TOP + 1.1, self.P(WHITE), 2.0, skip=("-z",))
        m.box("mp_gard_stone", 10.9, 16.1, -9.0, HIP_V + 0.15, TOP + 1.1, TOP + 1.22, S(GREY), 2.0, skip=("-z",))
        for uu in (7.4, 9.0, 10.6):
            m.box("mp_gard_stone", uu - 0.3, uu + 0.3, BACK + 0.6, BACK + 1.2, TOP, TOP + 0.7, S(DARK), 2.0, skip=("-z",))
        # the attic over the three middle bays: a wall with three lunettes on the front slope, its short roof
        u0, u1, va = ATT
        slope = (TOP - EAVE) / -HIP_V
        zb = EAVE + slope * -va
        za = TOP - 0.7
        vt = va - 0.7 / slope * 1.0
        m.wall("mp_gard_plaster", (u0, va), (u1, va), zb - 0.05, za, (0, 1), self.P(WHITE), 2.0)
        m.box("mp_gard_stone", u0 - 0.05, u1 + 0.05, va, va + 0.12, za - 0.3, za, S(DARK), 2.0, skip=("-z",))
        for uu in (u0, u1):
            out = (-1, 0) if uu == u0 else (1, 0)
            pts = [(uu, va, zb - 0.05), (uu, HIP_V, TOP), (uu, vt, TOP), (uu, va, za)]
            m.face("mp_gard_plaster", *pts, (out[0], 0, 0), self.P(WHITE), 2.0)
        m.face("mp_gard_tiles", (u0 - 0.3, va + 0.45, za - 0.12), (u1 + 0.3, va + 0.45, za - 0.12), (u1 + 0.3, vt, TOP),
               (u0 - 0.3, vt, TOP), (0, 0.6, 0.8), (255, 255, 255), 3.6)
        m.face("mp_gard_tiles", (u0 - 0.3, vt, TOP), (u1 + 0.3, vt, TOP), (u1 + 0.3, HIP_V, TOP), (u0 - 0.3, HIP_V, TOP),
               (0, 0, 1), (255, 255, 255), 3.6)
        for uu in BAYS[2:5]:
            d.pic("mp_gard_cut", (uu - 0.55, va), (uu + 0.55, va), zb + 0.2, zb + 0.75, (0, 1), A, "lunette", off=0.02)
        # the terraces at the back: glass canopies on white posts over the inner half, loungers on the outer
        for (u0, u1) in ((0.3, HIP_U0), (HIP_U1, L - 0.3)):
            inner = (HIP_U0 - 2.6, HIP_U0) if u1 == HIP_U0 else (HIP_U1, HIP_U1 + 2.6)
            zc = TERRACE + 2.5
            m.box("mp_gard_metal", inner[0], inner[1], BACK + 0.3, HIP_V - 0.1, zc, zc + 0.12, (236, 236, 232), skip=())
            d.face("mp_gard_glass", (inner[0] + 0.1, BACK + 0.4, zc + 0.13), (inner[1] - 0.1, BACK + 0.4, zc + 0.13),
                   (inner[1] - 0.1, HIP_V - 0.2, zc + 0.13), (inner[0] + 0.1, HIP_V - 0.2, zc + 0.13), (0, 0, 1),
                   (255, 255, 255), 2.0)
            uo = inner[0] if u1 == HIP_U0 else inner[1]
            for vv in (BACK + 0.4, (BACK + HIP_V) / 2, HIP_V - 0.3):
                m.box("mp_gard_metal", uo - 0.06, uo + 0.06, vv - 0.06, vv + 0.06, TERRACE, zc, (236, 236, 232), skip=("-z",))
            lo = (u0 + inner[0]) / 2 if u1 == HIP_U0 else (inner[1] + u1) / 2
            for vv in (-9.0, -11.5, -14.0):
                self.lounger(lo, vv, TERRACE + 0.02, d)

    def lounger(self, u, v, z, mesh, along_u=False):
        a, b = (0.32, 0.95) if not along_u else (0.95, 0.32)
        mesh.box("mp_gard_metal", u - a, u + a, v - b, v + b, z + 0.28, z + 0.36, (244, 244, 240))
        if along_u:
            mesh.face("mp_gard_metal", (u + a - 0.5, v - b, z + 0.36), (u + a - 0.5, v + b, z + 0.36),
                      (u + a, v + b, z + 0.9), (u + a, v - b, z + 0.9), (-0.7, 0, 0.7), (244, 244, 240))
        else:
            mesh.face("mp_gard_metal", (u + a, v + b - 0.5, z + 0.36), (u - a, v + b - 0.5, z + 0.36),
                      (u - a, v + b, z + 0.9), (u + a, v + b, z + 0.9), (0, -0.7, 0.7), (244, 244, 240))
        for du in (-a + 0.05, a - 0.05):
            for dv in (-b + 0.05, b - 0.05):
                mesh.box("mp_gard_metal", u + du - 0.03, u + du + 0.03, v + dv - 0.03, v + dv + 0.03, z, z + 0.28,
                         (236, 236, 232), skip=("-z", "+z"))

    # -- the gardens
    def palm(self, u, v, h):
        z = self.g(u, v) - 0.2
        top = W(u, v, z + h)
        lean = self.rng.normal(0, 0.15, 2)
        top[:2] += lean[0] * T + lean[1] * N
        self.m.tube("mp_gard_bark", [W(u, v, z), top], 0.16, (255, 255, 255), k=7)
        k = 11
        for i in range(k):
            a = 2 * math.pi * i / k + self.rng.uniform(0, 0.4)
            dirv = np.array([math.cos(a), math.sin(a), 0.0])
            side = np.array([-dirv[1], dirv[0], 0.0])
            droop = self.rng.uniform(-0.25, 0.15)
            c0 = top + np.array([0, 0, 0.05])
            c1 = top + dirv * 1.7 + np.array([0, 0, 0.3 + droop])
            P = [c0 - side * 0.05, c0 + side * 0.05, c1 + side * 0.85, c1 - side * 0.85]
            nrm = np.cross(P[1] - P[0], P[2] - P[0])
            self.d.quad("mp_gard_frond", P, nrm, _fan_uv(self.A), (255, 255, 255))
            self.d.quad("mp_gard_frond", [P[1], P[0], P[3], P[2]], -nrm, _fan_uv(self.A, True), (220, 220, 220))

    def shrub(self, u, v, r, h=None):
        z = self.g(u, v)
        self.d.blob("mp_gard_leaf", W(u, v, z + (h or r) * 0.75), (r, r, (h or r) * 0.9), (64, 96, 48), self.rng)

    def umbrella(self, u, v, r=1.4):
        z = self.g(u, v)
        m, d = self.m, self.d
        m.tube("mp_gard_metal", [W(u, v, z), W(u, v, z + 2.4)], 0.025, (230, 230, 226), k=6)
        c = W(u, v, z + 2.5)
        k = 8
        for i in range(k):
            a0, a1 = 2 * math.pi * i / k, 2 * math.pi * (i + 1) / k
            p0 = W(u + r * math.cos(a0), v + r * math.sin(a0), z + 2.1)
            p1 = W(u + r * math.cos(a1), v + r * math.sin(a1), z + 2.1)
            uvq = self.A.uv("umbrella")
            d.tri("mp_gard_cloth", [c, p0, p1], (0, 0, 1), [uvq[3], uvq[0], uvq[1]], (255, 255, 255))
            d.tri("mp_gard_cloth", [c, p1, p0], (0, 0, -1), [uvq[3], uvq[1], uvq[0]], (220, 220, 220))
        # a round table and two chairs under it
        m.box("mp_gard_metal", u - 0.4, u + 0.4, v - 0.4, v + 0.4, z + 0.72, z + 0.76, (236, 236, 232))
        m.box("mp_gard_metal", u - 0.04, u + 0.04, v - 0.04, v + 0.04, z, z + 0.72, (90, 90, 90), skip=("-z", "+z"))
        for dv in (-0.8, 0.8):
            d.box("mp_gard_metal", u - 0.22, u + 0.22, v + dv - 0.22, v + dv + 0.22, z + 0.42, z + 0.46, (236, 236, 232))
            d.box("mp_gard_metal", u - 0.22, u + 0.22, v + dv + (0.2 if dv > 0 else -0.24), v + dv + (0.24 if dv > 0 else -0.2),
                  z + 0.46, z + 0.9, (236, 236, 232))

    def pergola(self, u0, u1, v0, v1):
        m = self.m
        for uu in (u0, u1):
            for vv in (v0, v1):
                z = self.g(uu, vv)
                m.box("mp_gard_wood", uu - 0.08, uu + 0.08, vv - 0.08, vv + 0.08, z - 0.2, z + 2.4, (255, 255, 255), skip=("-z",))
        z = self.g((u0 + u1) / 2, (v0 + v1) / 2) + 2.4
        for vv in (v0, v1):
            m.box("mp_gard_wood", u0 - 0.3, u1 + 0.3, vv - 0.07, vv + 0.07, z, z + 0.18, (255, 255, 255))
        for uu in np.arange(u0, u1 + 0.01, 0.6):
            self.d.box("mp_gard_wood", uu - 0.04, uu + 0.04, v0 - 0.3, v1 + 0.3, z + 0.18, z + 0.3, (255, 255, 255))
        rng = self.rng
        for _ in range(9):                                # the vine over it
            uu, vv = rng.uniform(u0, u1), rng.uniform(v0, v1)
            self.d.blob("mp_gard_leaf", W(uu, vv, z + 0.4), (0.9, 0.9, 0.3), (70, 104, 52), rng)

    def gardens(self):
        # palms and hedges in the front garden (the photos), the terrace with the umbrella to the east
        for u, v, h in ((1.2, 2.4, 6.5), (4.0, 3.6, 7.2), (8.8, 2.2, 5.8), (17.2, 2.4, 6.2), (21.5, 3.8, 7.0), (24.8, 2.2, 5.4)):
            self.palm(u, v, h)
        for u, v, r in ((6.2, 4.6, 0.9), (10.6, 4.2, 0.7), (15.0, 4.4, 0.8), (19.6, 4.8, 1.0)):
            self.shrub(u, v, r)
        self.umbrella(20.6, 1.9)
        for u, v in ((22.6, 1.8),):
            self.umbrella(u, v, 1.2)
        # the garden behind: white loungers on the lawn and the pergola
        z0 = None
        for u, v in ((9.0, -24.0), (11.2, -24.2), (21.0, -27.0), (23.0, -27.0), (5.0, -30.0)):
            self.lounger(u, v, self.g(u, v), self.d)
        self.pergola(14.0, 18.0, -31.0, -28.5)


def _fan_uv(A, flip=False):
    u0, v0, u1, v1 = A.cells["frond"]
    q = [(0.48, 0.02), (0.52, 0.02), (1.0, 1.0), (0.0, 1.0)]
    if flip:
        q = [q[1], q[0], q[3], q[2]]
    return [(u0 + (u1 - u0) * a, v0 + (v1 - v0) * b) for a, b in q]


def materials(rel):
    Lp = f"/levels/{LEVEL_NAME}/{rel}"
    return [
        bng.material("mp_gard_plaster", color_map=f"{Lp}/t_gard_plaster.png", roughness=0.9, vert_color=True, ground_type="CONCRETE"),
        bng.material("mp_gard_rust", color_map=f"{Lp}/t_gard_rust.png", roughness=0.9, vert_color=True, ground_type="CONCRETE"),
        bng.material("mp_gard_stone", color_map=f"{Lp}/t_gard_stone.png", roughness=0.85, vert_color=True, ground_type="ROCK"),
        bng.material("mp_gard_tiles", color_map=f"{Lp}/t_gard_tiles.png", roughness=0.8, vert_color=True, ground_type="CONCRETE"),
        bng.material("mp_gard_gravel", color_map=f"{Lp}/t_gard_gravel.png", roughness=0.95, ground_type="GRAVEL"),
        bng.material("mp_gard_slabs", color_map=f"{Lp}/t_gard_slabs.png", roughness=0.8, ground_type="CONCRETE"),
        bng.material("mp_gard_metal", color_map=f"{Lp}/t_gard_white.png", roughness=0.4, metallic=0.3, vert_color=True, ground_type="METAL"),
        bng.material("mp_gard_wood", color_map=f"{Lp}/t_gard_white.png", base_color=(0.42, 0.3, 0.2, 1.0), roughness=0.85, ground_type="WOOD"),
        bng.material("mp_gard_bark", color_map=f"{Lp}/t_gard_white.png", base_color=(0.32, 0.26, 0.2, 1.0), roughness=0.95, ground_type="WOOD"),
        bng.material("mp_gard_glass", color_map=f"{Lp}/t_gard_glass.png", roughness=0.05, metallic=0.6, ground_type="METAL"),
        bng.material("mp_gard_atlas", color_map=f"{Lp}/t_gard_atlas.png", roughness=0.5, vert_color=True, ground_type="CONCRETE"),
        bng.material("mp_gard_cut", color_map=f"{Lp}/t_gard_atlas.png", roughness=0.5, alpha_test=60, ground_type="CONCRETE"),
        bng.material("mp_gard_cloth", color_map=f"{Lp}/t_gard_atlas.png", roughness=0.8, vert_color=True, double_sided=False, ground_type="METAL"),
        bng.material("mp_gard_frond", color_map=f"{Lp}/t_gard_atlas.png", roughness=0.8, alpha_test=60, vert_color=True, ground_type="GRASS"),
        bng.material("mp_gard_leaf", color_map=f"{Lp}/t_gard_leaf.png", roughness=0.9, vert_color=True, ground_type="GRASS"),
    ]


# ------------------------------------------------------------------ cutting the old pieces out
CUT_GROUPS = ("buildings", "props/shopfronts")


def cut_rule(c):
    """The survey villa and everything the house steps put on it (the annex to the east stays)."""
    u, v = frame(c)
    return (u > -1.2) & (u < 26.6) & (v > -16.9) & (v < 1.6) & (c[..., 2] > 276.0) & (c[..., 2] < 297.0)


def cut_shopfront(c):
    """shopfronts' banner and awning of the hotel in the front garden."""
    u, v = frame(c)
    return (u > -1.5) & (u < 27.5) & (v > -2.0) & (v < 6.5)


def gardenia_caslano_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    rel = f"art/shapes/{GROUP}"
    shape, dshape = f"{lv}/{rel}/gardenia.dae", f"{lv}/{rel}/gardenia_decor.dae"
    if shape in zi.NameToInfo:
        print("gardenia_caslano: the level has the villa already, nothing done", flush=True)
        return 0
    new_files, stats = {}, {"removed": {}}
    gone, drop = set(), {}
    centre = O + 13 * T - 8 * N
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
            if not (np.hypot(V[:, 0] - centre[0], V[:, 1] - centre[1]) < 40).any():
                continue
            rule = cut_shopfront if "/props/shopfronts/" in f else cut_rule
            s2, nrem, _ = dr.rewrite_dae(s, pos, rule)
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
    print("gardenia_caslano: old pieces removed %s, emptied shapes dropped %s" % (stats["removed"], stats["objects_dropped"]),
          flush=True)
    files, A, means = textures()
    villa = Villa(Ground(root, lv), A, means)
    stats["ground"] = {"front": round(villa.front_g, 2), "back": round(villa.back_g, 2)}
    villa.walls()
    villa.openings()
    villa.roofs()
    villa.gardens()
    tmpd = os.path.join(os.environ.get("TEMP", "/tmp"), f"gard_{os.getpid()}")
    os.makedirs(tmpd, exist_ok=True)
    for fn, im in files.items():
        p = os.path.join(tmpd, fn)
        im.save(p)
        new_files[f"{lv}/{rel}/{fn}"] = open(p, "rb").read()
    origin = np.array([*(O + 13 * T - 8 * N), 280.0])
    items = []
    for mesh, sp, name, col in ((villa.m, shape, "gardenia", True), (villa.d, dshape, "gardenia_decor", False)):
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
            if inf.filename in gone:
                continue
            if inf.filename in new_files:
                zo.writestr(inf, new_files.pop(inf.filename))
            else:
                zo.writestr(inf, zi.read(inf))
        now = time.localtime()[:6]
        for name, data in sorted(new_files.items()):
            zo.writestr(zipfile.ZipInfo(name, now), data)
    print("gardenia_caslano: %d + %d triangles, written in %.0f s" % (stats["triangles_gardenia"],
          stats["triangles_gardenia_decor"], time.time() - t0), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(stats, open(report, "w"), indent=1)
    return 0
