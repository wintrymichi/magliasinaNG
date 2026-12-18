"""The Tresa Bay Hotel on the lake front of Ponte Tresa (Via Lugano), modelled by hand from the open street photos
(v3.2, 2026-12-18, michi: "tutti quelli che mi hai proposto, 1 thread per edificio").

The level had it as the swissBUILDINGS3D box with the generic house facades and edifici_veri's rose tone (e08): a
red block without windows on the lake, a flat grey roof, a box for the restaurant under the terrace. The photos (25
Mapillary images 2016-2017 along Via Lugano and from the Tresa bridge, CC BY-SA 4.0, draft release foto-tresa-bay;
SWISSIMAGE for the roof and the terrace) show:

- a long four-storey block in salmon-rose plaster along the road, a grey plinth, rows of small white-framed windows,
  a dark brown hipped tile roof with a cream fascia and a brown gutter;
- on the south-west end the tall silver letters hotel name (parody "TRESO BAY HOTEL") running up the wall with a light blue wave beside
  them, no windows;
- on the lake front three floors of balconies along the whole block, grey metal railings, white slab edges, white
  dividers between the rooms, blue awnings over the doors; at the south-west corner the balconies run round the
  corner with a rounded end;
- under the block, towards the lake, the restaurant (Baia) one floor lower: a glazed front with rose pillars, blue
  awnings, its roof the hotel's terrace at about the road's level with tables, white sunshades, planters and a
  railing;
- on the road the entrance canopy with the hotel's name on its fascia and the "HÔTEL" plate on top, the restaurant's
  sign pylon and its banner at the south-west corner, a hedge along the corner.

Every company name is a parody, as in the rest of the level (michi, 2026-12-18): the hotel and the restaurant take
shopfronts.parody_name of their OSM names (Treso Bay Hotel, Baio); the coffee brand of the pylon is left out.

Placed by hand in a frame along the road front: u along Via Lugano towards Lugano (azimuth 53.8 deg) from the
road-front corner O, v across it towards the lake, z up. The old pieces are cut out of the merged shapes (buildings
and their details/relief/extras, shopfronts) by triangle centroid on every geometry of a DAE (da_renato.rewrite_dae).
shopfronts.py leaves the two OSM places out (shopfronts.HANDMADE). Two shapes: the building with collision, the
signs, railings, awnings, furniture and plants without (decor).

A finishing step (after negozi_magliaso, before lod); alone: python build_level.py --finish tresa_bay. Not
idempotent: it refuses a level that has the shapes already.
"""
import json, math, os, time, zipfile
import numpy as np
import shapely
from shapely import contains_xy
from PIL import Image, ImageDraw, ImageFilter
import bng
import optimize_level
import da_renato as dr
import shopfronts
from config import LEVEL_NAME

GROUP = "tresa_bay"
O = np.array([-574.47, -2441.12])                     # the south-west corner of the straight road front
T = np.array([0.80727733, 0.59017227])                # along the road, towards Lugano
N = np.array([T[1], -T[0]])                           # across it, towards the lake
OSM_IDS = ("n302383759", "n5686249422")               # the hotel, the restaurant Baia
HOTEL = shopfronts.parody_name("Tresa Bay Hotel", OSM_IDS[0]).upper()     # TRESO BAY HOTEL
REST = shopfronts.parody_name("Baia", OSM_IDS[1]).upper()                 # BAIO

# the survey outline (level coordinates; edifici_veri e08)
OUTLINE = [(-580.14, -2456.63), (-580.49, -2456.58), (-584.08, -2451.36), (-584.12, -2451.1), (-574.47, -2441.12),
           (-565.72, -2433.82), (-540.67, -2416.41), (-540.31, -2416.49), (-535.71, -2423.24), (-533.94, -2422.11),
           (-528.33, -2430.19), (-556.0, -2449.5), (-570.87, -2455.47), (-573.42, -2451.89)]
# the block (frame), measured on the built level: road front in three pieces, the lake wall straight
MAIN = [(-13.75, 2.45), (0.0, 0.0), (11.37, -0.73), (41.95, 0.10), (41.80, 10.30), (-13.75, 9.17)]
# the restaurant under the terrace
POD = [(-5.50, 9.30), (-5.56, 13.71), (9.96, 17.67), (43.70, 18.41), (43.94, 8.57), (41.84, 8.44)]
FLOORS = (276.5, 279.3, 282.1, 284.9)                 # the floors (the lake side's ground floor = the terrace)
EAVE = 287.50                                         # the walls' top
RIDGE = 289.35
ROOF_OUT = 0.55                                       # the eaves' overhang
TERRACE = 276.5
REST_FLOOR = 271.6                                    # the restaurant's floor, towards the lake
BAL_D = 1.7                                           # balcony depth
CANOPY = (9.5, 16.5, 3.9)                             # entrance canopy: u from, to, depth towards the road
FONT_B = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
FONT_BL = "/usr/share/fonts/opentype/inter/Inter-Black.otf"
FONT_M = "/usr/share/fonts/opentype/inter/Inter-Medium.otf"
FONT_SERIF = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
FONT_SYM = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

# colours (sRGB) from the photos
ROSE = (236, 150, 146)                                # the plaster, salmon pink (sunlit SW end in the photos: 240 160 156)
PLINTH = (150, 148, 144)
CREAM = (234, 230, 220)
WHITE = (236, 236, 232)
RAIL = (150, 154, 158)
BLUE = (36, 70, 156)
GUTTER = (92, 60, 44)
ROOF = (104, 84, 74)
PAVING = (196, 190, 178)
LEAF = (78, 108, 52)


def W(u, v, z):
    u, v, z = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float), np.asarray(z, float))
    xy = O + u[..., None] * T + v[..., None] * N
    return np.concatenate([xy, z[..., None]], -1)


def frame(P):
    d = np.asarray(P, float)[..., :2] - O
    return d @ T, d @ N


def unit(a):
    a = np.asarray(a, float)
    return a / max(np.linalg.norm(a), 1e-12)


class Mesh(dr.Mesh):
    """da_renato's mesh with this site's frame, and quads placed on any wall edge."""

    def face(self, mat, a, b, c, d, nf, col, tile=1.0, uvs=None):
        Fp = [W(*p) for p in (a, b, c, d)]
        n2 = nf[0] * T + nf[1] * N
        n = np.array([n2[0], n2[1], nf[2]])
        if uvs is None:
            if abs(nf[2]) > 0.7:
                uvs = [(p[0] / tile, p[1] / tile) for p in (a, b, c, d)]
            else:
                h = np.array([b[0] - a[0], b[1] - a[1]], float)
                L = np.hypot(*h)
                h = h / L if L > 1e-6 else np.array([1.0, 0.0])
                uvs = [((p[0] * h[0] + p[1] * h[1]) / tile, p[2] / tile) for p in (a, b, c, d)]
        self.quad(mat, Fp, n, uvs, col)

    def wall(self, mat, a, b, z0, z1, out, col, tile=1.0):
        self.face(mat, (a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1), (out[0], out[1], 0), col, tile)

    def flat(self, mat, poly, z, up, col, tile=1.0):
        """A flat polygon (frame points, any shape) at height z."""
        from shapely.ops import triangulate
        pg = shapely.Polygon(poly)
        for t in triangulate(pg):
            if pg.contains(t.representative_point()):
                q = np.array(t.exterior.coords)[:3]
                self.tri(mat, [W(p[0], p[1], z) for p in q], (0, 0, 1 if up else -1),
                         [(p[0] / tile, p[1] / tile) for p in q], col)

    def prism(self, mat, poly, z0, z1, col, tile=1.0, top=None, bottom=None, sides=True):
        """Walls round a ring of frame points from z0 (a number or one per edge) to z1, facing out; top / bottom:
        (material, colour, tile) for flat lids."""
        P = np.asarray(poly, float)
        area = 0.5 * np.sum(P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1])
        for i in range(len(P) if sides else 0):
            a, b = P[i], P[(i + 1) % len(P)]
            e = b - a
            out = np.array([e[1], -e[0]]) if area > 0 else np.array([-e[1], e[0]])
            out /= max(np.linalg.norm(out), 1e-9)
            zz = z0[i] if np.ndim(z0) else z0
            self.wall(mat, a, b, zz, z1, out, col, tile)
        if top:
            self.flat(top[0], P, z1, True, top[1], top[2])
        if bottom:
            self.flat(bottom[0], P, z0 if not np.ndim(z0) else min(z0), False, bottom[1], bottom[2])

    def on_edge(self, mat, a, b, out, s, w, z0, h, uv, col, off=0.03):
        """A picture (atlas uvs) on the wall a-b (frame points), centred s m from a, w wide, from z0 to z0 + h,
        off m in front of it; the picture's right edge on the viewer's right (never mirrored)."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        e = unit(b - a)
        nw = unit(out[0] * T + out[1] * N)                 # outward normal, world
        r = np.array([-nw[1], nw[0]])                      # the viewer's right (looking against nw), world
        c = O + (a + e * s)[0] * T + (a + e * s)[1] * N + nw * off
        p0, p1 = c - r * w / 2, c + r * w / 2
        P = [np.array([*p0, z0]), np.array([*p1, z0]), np.array([*p1, z0 + h]), np.array([*p0, z0 + h])]
        self.quad(mat, P, np.array([*nw, 0.0]), uv, col)

    def slab_edge_box(self, mat, a, b, out, s0, s1, z0, z1, depth, col):
        """A box standing out of the wall a-b from s0 to s1 (m from a), depth m out."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        e = unit(b - a)
        o = unit(out)
        q0, q1 = a + e * s0, a + e * s1
        ring = [q0, q1, q1 + o * depth, q0 + o * depth]
        self.prism(mat, ring, z0, z1, col, top=(mat, col, 1.0), bottom=(mat, col, 1.0))


def out_normals(poly):
    """Outward unit normals (frame) of the edges of a ring."""
    P = np.asarray(poly, float)
    area = 0.5 * np.sum(P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1])
    res = []
    for i in range(len(P)):
        e = P[(i + 1) % len(P)] - P[i]
        o = np.array([e[1], -e[0]]) if area > 0 else np.array([-e[1], e[0]])
        res.append(unit(o))
    return res


def offset_ring(poly, d):
    """A convex ring moved d m outwards (mitred corners), same vertex order."""
    P = np.asarray(poly, float)
    no = out_normals(P)
    res = []
    for i in range(len(P)):
        n0, n1 = no[i - 1], no[i]
        m = n0 + n1
        res.append(P[i] + m * d / max(1.0 + float(n0 @ n1), 1e-6))
    return np.array(res)


# ------------------------------------------------------------------ the ground
class Ground:
    """The terrain's height at level points (bilinear)."""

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

    def low(self, a, b, n=8):
        """The lowest ground along the frame segment a-b."""
        return min(self(*(np.asarray(a) + (np.asarray(b) - np.asarray(a)) * t)) for t in np.linspace(0, 1, n))


# ------------------------------------------------------------------ textures
def _noise(n, scale, amp, seed):
    g = np.random.default_rng(seed).standard_normal((n // scale + 2, n // scale + 2))
    im = Image.fromarray(((g - g.min()) / np.ptp(g) * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC)
    return (np.asarray(im, np.float32) / 255 - 0.5) * 2 * amp


def _window(w, h, panes=2, curtain=True, seed=0):
    """A window seen from outside: white frame, dark glass with the sky's reflection, a curtain."""
    r = np.random.default_rng(seed)
    im = Image.new("RGBA", (w, h), (246, 246, 242, 255))
    d = ImageDraw.Draw(im)
    f = max(6, w // 18)
    g = np.zeros((h - 2 * f, w - 2 * f, 3), np.float32) + [44, 52, 60]
    g += np.linspace(30, -8, h - 2 * f)[:, None, None]
    gi = Image.fromarray(np.clip(g, 0, 255).astype(np.uint8))
    im.paste(gi, (f, f))
    if curtain:
        cw = int((w - 2 * f) * r.uniform(0.2, 0.4))
        side = r.integers(2)
        x0 = f if side == 0 else w - f - cw
        d.rectangle([x0, f, x0 + cw, h - f], fill=(214, 206, 190, 255))
        for k in range(x0, x0 + cw, 7):
            d.line([(k, f), (k, h - f)], fill=(190, 182, 166, 255), width=2)
    for k in range(1, panes):
        x = f + (w - 2 * f) * k // panes
        d.rectangle([x - f // 2, f, x + f // 2, h - f], fill=(246, 246, 242, 255))
    d.rectangle([0, 0, w - 1, h - 1], outline=(220, 220, 216, 255), width=2)
    return im


def _letters_up(text, h_px, font, fill, shade, spacing):
    """Text reading upwards (turned a quarter left), on alpha, with a darker edge (the silver letters' depth)."""
    tw = int(sum(ImageDraw.Draw(Image.new("L", (1, 1))).textlength(c, font=font) for c in text) + spacing * len(text)) + 40
    im = Image.new("RGBA", (tw, h_px), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for dx, col in ((6, shade), (0, fill)):
        x = 20
        for c in text:
            d.text((x + dx, h_px // 2 + dx), c, font=font, fill=col, anchor="lm")
            x += d.textlength(c, font=font) + spacing
    return im.rotate(90, expand=True)


def textures():
    """{file: PIL image}, the atlas and the means of the tiling textures."""
    rng = np.random.default_rng(1983)
    A = dr.Atlas(4096)               # the letters strip is 2.6k px tall
    # windows
    A.put("win", _window(224, 288, 2, True, 1))
    A.put("win2", _window(224, 288, 2, True, 2))
    A.put("win_small", _window(160, 192, 1, False, 3))
    A.put("french", _window(320, 448, 2, True, 4))
    A.put("french2", _window(320, 448, 2, True, 5))
    # the entrance: glass doors in an aluminium frame, the lobby lit behind
    im = Image.new("RGBA", (512, 512), (150, 152, 154, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([14, 14, 497, 497], fill=(64, 70, 74))
    d.rectangle([60, 300, 450, 497], fill=(150, 130, 100))
    d.rectangle([90, 230, 200, 330], fill=(220, 200, 150))
    for x in (176, 256, 336):
        d.rectangle([x - 6, 14, x + 6, 497], fill=(150, 152, 154))
    d.rectangle([14, 110, 497, 120], fill=(150, 152, 154))
    A.put("entry", im.filter(ImageFilter.GaussianBlur(0.8)))
    # the restaurant's glazing: dark glass, tables and lamps behind, thin mullions
    im = Image.new("RGBA", (512, 448), (40, 46, 52, 255))
    d = ImageDraw.Draw(im)
    for k in range(5):
        x = 30 + 100 * k
        d.rectangle([x, 300, x + 60, 316], fill=(226, 222, 210))
        d.rectangle([x + 26, 316, x + 34, 380], fill=(80, 70, 60))
        d.ellipse([x + 15, 60, x + 45, 90], fill=(230, 210, 160))
    d.rectangle([0, 0, 511, 40], fill=(70, 72, 74))
    im = im.filter(ImageFilter.GaussianBlur(2.0))
    d = ImageDraw.Draw(im)
    for x in (0, 255, 511):
        d.rectangle([x - 5, 0, x + 5, 447], fill=(88, 90, 92))
    d.rectangle([0, 0, 511, 8], fill=(88, 90, 92))
    d.rectangle([0, 439, 511, 447], fill=(88, 90, 92))
    A.put("glazing", im)
    # the letters on the south-west end (silver, reading upwards) and the blue wave beside them
    f = dr._font(FONT_SERIF, 200)
    A.put("letters", _letters_up(HOTEL, 260, f, (206, 208, 212, 255), (110, 104, 104, 255), 10))
    wave = Image.new("RGBA", (90, 1720), (0, 0, 0, 0))
    d = ImageDraw.Draw(wave)
    pts = [(45 + 26 * math.sin(y / 1720 * 2.6 * math.pi + 0.6), y) for y in range(10, 1710, 6)]
    d.line(pts, fill=(140, 186, 226, 255), width=16, joint="curve")
    A.put("wave", wave)
    # the canopy's fascia (white, the name in blue) and the "HÔTEL" plate
    im = Image.new("RGBA", (1280, 180), (244, 244, 240, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 150, 1279, 179], fill=(120, 170, 214))
    dr._ctext(d, (0, 0, 1280, 150), HOTEL, dr._font(FONT_SERIF, 104), (40, 64, 120), spacing=8)
    A.put("canopy", im)
    im = Image.new("RGBA", (720, 170), (246, 246, 244, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 719, 169], outline=(190, 192, 196), width=6)
    d.text((300, 88), "HÔTEL", font=dr._font(FONT_SERIF, 112), fill=(40, 44, 52), anchor="mm")
    d.text((590, 64), "★★★", font=dr._font(FONT_SYM, 44), fill=(40, 44, 52), anchor="mm")
    A.put("plate", im)
    # the restaurant's pylon (1.2 x 1.7 m)
    im = Image.new("RGBA", (480, 680), (248, 248, 246, 255))
    d = ImageDraw.Draw(im)
    d.pieslice([10, 10, 470, 250], 180, 360, fill=(248, 248, 246), outline=(200, 200, 200), width=4)
    dr._ctext(d, (0, 60, 480, 190), REST, dr._font(FONT_BL, 120), (40, 96, 150), spacing=6)
    d.arc([150, 150, 330, 210], 20, 160, fill=(90, 180, 210), width=8)
    dr._ctext(d, (0, 205, 480, 245), "RISTORANTE PANORAMICO", dr._font(FONT_M, 28), (60, 70, 80))
    d.rectangle([0, 262, 479, 352], fill=(196, 30, 36))
    dr._ctext(d, (0, 262, 480, 352), "CAFFÈ · BAR", dr._font(FONT_BL, 56), (255, 238, 200))
    dr._ctext(d, (0, 370, 480, 420), "Da giovedì a lunedì", dr._font(FONT_B, 34), (40, 40, 40))
    dr._ctext(d, (0, 420, 480, 466), "anche la sera", dr._font(FONT_B, 34), (40, 40, 40))
    d.ellipse([110, 486, 370, 660], fill=(226, 170, 80), outline=(180, 110, 50), width=8)
    for _ in range(14):
        x, y = rng.integers(150, 330), rng.integers(520, 630)
        d.ellipse([x - 14, y - 10, x + 14, y + 10], fill=(190, 40, 30))
    A.put("pylon", im)
    # the banner on the wall (2.6 x 0.85 m)
    im = Image.new("RGBA", (1040, 340), (250, 250, 248, 255))
    d = ImageDraw.Draw(im)
    dr._ctext(d, (0, 4, 1040, 64), "Ristorante al lago aperto!", dr._font(FONT_B, 46), (40, 40, 40))
    sky = np.zeros((220, 1000, 3), np.float32) + [214, 200, 170]
    sky[:90] = [196, 218, 236]
    ph = Image.fromarray(sky.astype(np.uint8))
    dp = ImageDraw.Draw(ph)
    for k in range(9):
        x = 40 + 110 * k
        dp.rectangle([x, 70, x + 8, 220], fill=(240, 240, 236))
        dp.ellipse([x + 20, 150, x + 90, 175], fill=(245, 245, 240))
        dp.rectangle([x + 30, 175, x + 40, 215], fill=(150, 110, 70))
    d.rectangle([18, 70, 1022, 292], fill=(220, 220, 220))
    im.paste(ph.filter(ImageFilter.GaussianBlur(1.0)), (20, 72))
    dr._ctext(d, (0, 296, 1040, 338), "Pranzi, cene, feste di famiglia, matrimoni ... fino a 120 posti",
              dr._font(FONT_M, 26), (50, 50, 50))
    A.put("banner", im)
    # the balcony and terrace railing: a grey frame and bars on alpha (1 m high, 2 m a repeat)
    im = Image.new("RGBA", (256, 128), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    g = (172, 176, 180, 255)
    d.rectangle([0, 0, 255, 9], fill=g)
    d.rectangle([0, 112, 255, 121], fill=g)
    for x in range(6, 256, 13):
        d.rectangle([x, 0, x + 3, 121], fill=g)
    A.put("railing", im)
    # the stair tower's glass blocks beside the entrance (a grid of light green-grey squares, 20 cm)
    im = Image.new("RGBA", (128, 1024), (150, 156, 154, 255))
    d = ImageDraw.Draw(im)
    for y in range(0, 1024, 16):
        for x in range(0, 128, 16):
            c = 196 + int(rng.integers(-14, 15))
            d.rectangle([x + 2, y + 2, x + 13, y + 13], fill=(c - 12, c, c - 4, 255))
    A.put("glassblock", im)
    files = {"t_tresa_atlas.png": A.im}
    n = 512
    pl = 230 + _noise(n, 64, 6, 1) + _noise(n, 8, 3, 2) + rng.normal(0, 3, (n, n))
    files["t_tresa_plaster.png"] = Image.fromarray(np.clip(np.repeat(pl[..., None], 3, -1), 0, 255).astype(np.uint8))
    # roof tiles: rows of 0.33 m, tiles 0.25 m wide, darker joints (2 m a repeat)
    y, x = np.mgrid[0:n, 0:n]
    row = y // 85
    xs = (x + (row % 2) * 32) % 64
    t = 150 + _noise(n, 16, 10, 3) + rng.normal(0, 5, (n, n))
    t += np.random.default_rng(4).normal(0, 9, 64)[(row * 8 + (x + (row % 2) * 32) // 64) % 64]
    t -= 50 * np.clip(1 - (y % 85) / 14.0, 0, 1)
    t -= 22 * (np.abs(xs - 32) / 32.0) ** 3
    t[(y % 85) < 3] *= 0.55
    files["t_tresa_tiles.png"] = Image.fromarray(np.clip(np.repeat(t[..., None], 3, -1), 0, 255).astype(np.uint8))
    # terrace paving: 0.5 m slabs (2 m a repeat)
    p = 200 + _noise(n, 32, 6, 5) + rng.normal(0, 4, (n, n))
    p += np.random.default_rng(6).normal(0, 6, 16)[((y // 128) * 4 + x // 128) % 16]
    p[(y % 128 < 3) | (x % 128 < 3)] *= 0.72
    files["t_tresa_paving.png"] = Image.fromarray(np.clip(np.repeat(p[..., None], 3, -1), 0, 255).astype(np.uint8))
    files["t_tresa_white.png"] = Image.new("RGB", (8, 8), (255, 255, 255))
    lf = np.clip(170 + _noise(n, 6, 60, 8) + rng.normal(0, 25, (n, n)), 40, 255)
    files["t_tresa_leaf.png"] = Image.fromarray(np.repeat(lf[..., None], 3, -1).astype(np.uint8))
    cl = np.clip(225 + _noise(256, 32, 8, 9) + rng.normal(0, 3, (256, 256)), 0, 255)
    files["t_tresa_cloth.png"] = Image.fromarray(np.repeat(cl[..., None], 3, -1).astype(np.uint8))
    means = {"plaster": float(pl.mean()), "tiles": float(np.clip(t, 0, 255).mean()), "paving": float(np.clip(p, 0, 255).mean()),
             "leaf": float(lf.mean()), "cloth": float(cl.mean())}
    return files, A, means


def tint(rgb, mean):
    return tuple(int(min(255, c * 255 / mean)) for c in rgb)


# ------------------------------------------------------------------ the hotel
class Site:
    def __init__(self, ground, A, means):
        self.g, self.A, self.mn = ground, A, means
        self.m = Mesh()                   # with collision
        self.d = Mesh()                   # decor
        self.rng = np.random.default_rng(1830)
        self.stats = {}

    def P(self, rgb):
        return tint(rgb, self.mn["plaster"])

    # -------------------------------------------------------------- the block
    def block(self):
        m, g = self.m, self.g
        R = np.asarray(MAIN, float)
        no = out_normals(R)
        ground = [g.low(R[i], R[(i + 1) % len(R)]) - 0.5 for i in range(len(R))]
        self.stats["ground_road"] = round(min(ground[:3]) + 0.5, 2)
        m.prism("mp_tresa_plaster", R, ground, EAVE, self.P(ROSE), tile=2.0)
        # the grey plinth along the road front and the south-west end
        for i in (5, 0, 1, 2, 3):
            a, b = R[i], R[(i + 1) % len(R)]
            z1 = max(g(*a), g(*b)) + 0.6
            o = no[i] * 0.04
            m.wall("mp_tresa_plaster", a + o, b + o, ground[i], z1, no[i], self.P(PLINTH), 2.0)
        # downpipes
        for (u, v) in ((-13.6, 2.25), (-0.15, -0.2), (24.0, -0.45), (41.7, -0.12), (-13.95, 9.0)):
            gz = g(u, v)
            self.d.tube("mp_tresa_metal", [W(u, v, gz + 0.1), W(u, v, EAVE - 0.1)], 0.05, GUTTER, k=6)

    def windows(self):
        m, A, R = self.m, self.A, np.asarray(MAIN, float)
        no = out_normals(R)
        n = 0
        # the road front: one window a room (3.7 m), a few small ones (bathrooms, stairs)
        for i in (0, 1, 2):
            a, b = R[i], R[i + 1]
            L = float(np.linalg.norm(b - a))
            k = max(1, int(round((L - 1.6) / 3.7)))
            step = (L - 1.6) / k
            for j in range(k):
                s = 0.8 + step * (j + 0.5)
                u = a + unit(b - a) * s
                if i == 2 and CANOPY[0] - 0.8 < u[0] < CANOPY[1] + 0.8:
                    continue
                for fi, f in enumerate(FLOORS):
                    if i == 0 and fi == 0:
                        continue                    # behind the hedge: the restaurant's banner
                    small = (j + fi) % 5 == 3
                    w, h = (0.75, 0.85) if small else (1.05, 1.35)
                    zs = f + (1.25 if small else 0.9)
                    cell = "win_small" if small else ("win" if (j + fi) % 2 else "win2")
                    m.on_edge("mp_tresa_atlas", a, b, no[i], s, w, zs, h, A.uv(cell), (255, 255, 255))
                    m.on_edge("mp_tresa_metal", a, b, no[i], s, w + 0.1, zs - 0.06, 0.06, [(0, 0)] * 4,
                              (226, 224, 218), off=0.08)
                    n += 1
        # the entrance under the canopy
        a, b = R[2], R[3]
        s = (CANOPY[0] + CANOPY[1]) / 2 - a[0]
        gz = self.g(CANOPY[0] + 3.5, -1.0)
        m.on_edge("mp_tresa_atlas", a, b, no[2], s, 3.4, gz + 0.05, 2.6, A.uv("entry"), (255, 255, 255))
        for fi, f in enumerate(FLOORS[1:]):
            for ds in (-1.8, 1.8):
                m.on_edge("mp_tresa_atlas", a, b, no[2], s + ds, 1.05, f + 0.9, 1.35, A.uv("win"), (255, 255, 255))
                n += 1
        # the north-east end: one window a floor
        a, b = R[3], R[4]
        for f in FLOORS:
            m.on_edge("mp_tresa_atlas", a, b, no[3], 3.0, 1.05, f + 0.9, 1.35, A.uv("win2"), (255, 255, 255))
            n += 1
        # the lake front: a balcony door and a window a room, on every floor over the terrace
        a, b = R[4], R[5]                     # from the north-east end to the south-west
        L = float(np.linalg.norm(b - a))
        k = 15
        step = L / k
        for j in range(k):
            s = step * (j + 0.5)
            for fi, f in enumerate(FLOORS):
                u = (a + unit(b - a) * s)[0]
                if fi == 0 and u < POD[0][0]:
                    zs = f + 0.9
                    m.on_edge("mp_tresa_atlas", a, b, no[4], s, 1.05, zs, 1.35, A.uv("win"), (255, 255, 255))
                    continue
                m.on_edge("mp_tresa_atlas", a, b, no[4], s - 0.55, 1.45, f + 0.02, 2.3,
                          A.uv("french" if (j + fi) % 2 else "french2"), (255, 255, 255))
                m.on_edge("mp_tresa_atlas", a, b, no[4], s + 1.1, 0.8, f + 0.9, 1.4, A.uv("win_small"), (255, 255, 255))
                n += 2
        # the lake front's lower floor south-west of the restaurant
        for s in (L - 2.5, L - 6.0):
            gz = max(self.g(*(a + unit(b - a) * s + no[4] * 1.5)), 271.0)
            m.on_edge("mp_tresa_atlas", a, b, no[4], s, 1.05, max(gz + 1.0, 272.6), 1.35, A.uv("win"), (255, 255, 255))
        self.stats["windows"] = n

    def roof(self):
        """A hipped roof over the block (exact for a convex outline: each eave's face is where it is the
        nearest eave), a cream fascia, a soffit and a gutter."""
        m, d = self.m, self.d
        Rw = np.asarray(MAIN, float)
        Ro = offset_ring(Rw, ROOF_OUT)
        z0 = EAVE - 0.12                                  # the roof's edge, over the fascia
        no = out_normals(Ro)
        ni = [-x for x in no]
        poly = shapely.Polygon(Ro)
        lines = [(Ro[i], ni[i]) for i in range(len(Ro))]

        def dist(p, i):
            return float((np.asarray(p) - lines[i][0]) @ lines[i][1])

        # the slope from the highest point (where the nearest eave is farthest)
        xs = np.linspace(Ro[:, 0].min(), Ro[:, 0].max(), 400)
        ys = np.linspace(Ro[:, 1].min(), Ro[:, 1].max(), 120)
        X, Y = np.meshgrid(xs, ys)
        inside = contains_xy(poly, X, Y)
        Dm = np.min([(X - a[0]) * n[0] + (Y - a[1]) * n[1] for a, n in lines], 0)
        rmax = float(Dm[inside].max())
        k = (RIDGE - z0) / rmax
        self.stats["roof_pitch_deg"] = round(math.degrees(math.atan(k)), 1)
        big = 500.0
        col = tint(ROOF, self.mn["tiles"])
        nt = 0
        for i in range(len(Ro)):
            reg = poly
            for j in range(len(Ro)):
                if j == i:
                    continue
                # half-plane d_i <= d_j:  (n_i - n_j) . p <= n_i . a_i - n_j . a_j
                c = lines[i][1] - lines[j][1]
                if np.linalg.norm(c) < 1e-9:
                    continue
                rhs = lines[i][1] @ lines[i][0] - lines[j][1] @ lines[j][0]
                cu = unit(c)
                p0 = cu * (rhs / np.linalg.norm(c))
                tdir = np.array([-cu[1], cu[0]])
                hp = shapely.Polygon([p0 + tdir * big, p0 + tdir * big - cu * big, p0 - tdir * big - cu * big,
                                      p0 - tdir * big])
                reg = reg.intersection(hp)
                if reg.is_empty:
                    break
            if reg.is_empty or reg.area < 1e-3:
                continue
            Q = np.array(reg.exterior.coords)[:-1]
            nrm2 = ni[i]
            nw = -k * (nrm2[0] * T + nrm2[1] * N)
            nworld = np.array([nw[0], nw[1], 1.0])
            for t in range(1, len(Q) - 1):
                tri = [Q[0], Q[t], Q[t + 1]]
                P3 = [W(p[0], p[1], z0 + k * dist(p, i)) for p in tri]
                # uvs along the eave (rows of tiles parallel to it)
                e = unit(np.array([-nrm2[1], nrm2[0]]))
                uv = [((p @ e) / 2.0, (dist(p, i) * math.sqrt(1 + k * k)) / 2.0) for p in tri]
                m.tri("mp_tresa_tiles", P3, nworld, uv, col)
                nt += 1
        self.stats["roof_triangles"] = nt
        # fascia, soffit, gutter
        cw = self.P(CREAM)
        for i in range(len(Ro)):
            a, b = Ro[i], Ro[(i + 1) % len(Ro)]
            m.wall("mp_tresa_plaster", a, b, z0 - 0.25, z0 + 0.02, no[i], cw, 1.0)
            wa, wb = Rw[i], Rw[(i + 1) % len(Rw)]
            m.face("mp_tresa_plaster", (wa[0], wa[1], z0 - 0.25), (wb[0], wb[1], z0 - 0.25), (b[0], b[1], z0 - 0.25),
                   (a[0], a[1], z0 - 0.25), (0, 0, -1), cw)
            go = no[i] * 0.09
            d.tube("mp_tresa_metal", [W(*(a + go), z0 - 0.08), W(*(b + go), z0 - 0.08)], 0.075, GUTTER, k=6)
        # a few roof vents and two chimneys (the orthophoto's light boxes)
        for (u, v, s, h) in ((-6.0, 4.0, 0.6, 0.9), (6.5, 6.2, 0.6, 0.8), (21.0, 4.0, 0.9, 1.1), (30.5, 6.5, 0.6, 0.8),
                             (36.0, 4.2, 0.6, 0.9), (13.5, 3.2, 0.8, 1.4)):
            zb = self.roof_z(u, v, lines, k, z0) - 0.1
            m.box("mp_tresa_plaster", u - s / 2, u + s / 2, v - s / 2, v + s / 2, zb, zb + h + 0.2, self.P(CREAM))
            m.box("mp_tresa_metal", u - s / 2 - 0.06, u + s / 2 + 0.06, v - s / 2 - 0.06, v + s / 2 + 0.06, zb + h + 0.2,
                  zb + h + 0.28, (120, 120, 118))

    @staticmethod
    def roof_z(u, v, lines, k, z0):
        return z0 + k * min(float((np.array([u, v]) - a) @ n) for a, n in lines)

    # -------------------------------------------------------------- balconies
    def balconies(self):
        m, d, A = self.m, self.d, self.A
        a, b = np.asarray(MAIN[5], float), np.asarray(MAIN[4], float)     # the lake wall, south-west to north-east
        e = unit(b - a)
        n = np.array([e[1], -e[0]])
        if n[1] < 0:
            n = -n                                                        # out, towards the lake
        L = float(np.linalg.norm(b - a))
        Wr, R, back = 1.25, 1.5, 3.6                                     # round the south-west corner

        def F(s, t):
            return a + e * s + n * t

        arc = [(-Wr + R + R * math.cos(th), BAL_D - R + R * math.sin(th)) for th in np.linspace(math.pi / 2, math.pi, 7)]
        st = [(L, 0.0), (L, BAL_D)] + arc + [(-Wr, -back), (0.0, -back), (0.0, 0.0)]
        ring = [F(*p) for p in st]
        rail_path = [F(*p) for p in [(L, 0.0), (L, BAL_D)] + arc + [(-Wr, -back), (0.0, -back)]]
        wcol = self.P(WHITE)
        bays = 15
        step = L / bays
        for f in FLOORS[1:]:
            zs = f - 0.04
            m.prism("mp_tresa_plaster", ring, zs - 0.2, zs, wcol, top=("mp_tresa_paving", tint((170, 168, 160), self.mn["paving"]), 2.0),
                    bottom=("mp_tresa_plaster", wcol, 1.0))
            self.railing(rail_path, zs, 1.0)
            # dividers between the rooms
            for j in range(1, bays):
                s = L - step * j
                q0, q1 = F(s - 0.06, 0.0), F(s + 0.06, 0.0)
                ring2 = [q0, q1, q1 + n * (BAL_D - 0.05), q0 + n * (BAL_D - 0.05)]
                m.prism("mp_tresa_plaster", ring2, zs, zs + 1.9, wcol, top=("mp_tresa_plaster", wcol, 1.0))
            # awnings, out over most doors
            for j in range(bays):
                if self.rng.random() < 0.3:
                    continue
                s = L - step * (j + 0.5) - 0.55
                zt = f + 2.42
                p0, p1 = F(s - 1.0, 0.02), F(s + 1.0, 0.02)
                q0, q1 = F(s - 1.0, 1.25), F(s + 1.0, 1.25)
                P = [np.array([*p0, zt]), np.array([*p1, zt]), np.array([*q1, zt - 0.5]), np.array([*q0, zt - 0.5])]
                nw = np.array([*(n[0] * T + n[1] * N) * 0.4, 1.0])
                for side in (1, -1):
                    d.quad("mp_tresa_cloth", P if side > 0 else P[::-1], nw * side, [(0, 0), (2, 0), (2, 1.2), (0, 1.2)],
                           tint(BLUE, self.mn["cloth"]))
        self.stats["balcony_floors"] = len(FLOORS) - 1

    def railing(self, path, z, h, top=True):
        """A railing (alpha-tested bars, both sides) along frame points from z to z + h, a round top rail."""
        d, A = self.d, self.A
        u0, v0, u1, v1 = A.cells["railing"]
        e = 1.5 / A.S
        for p, q in zip(path[:-1], path[1:]):
            L = float(np.linalg.norm(np.asarray(q) - np.asarray(p)))
            if L < 1e-3:
                continue
            P = [W(p[0], p[1], z), W(q[0], q[1], z), W(q[0], q[1], z + h), W(p[0], p[1], z + h)]
            ed = unit(np.asarray(q) - np.asarray(p))
            nf = np.array([ed[1], -ed[0]])
            nw = nf[0] * T + nf[1] * N
            reps = max(1, int(round(L / 2.0)))
            uv = [(u0 + e, v0 + e), (u0 + e + (u1 - u0 - 2 * e) * reps, v0 + e), (u0 + e + (u1 - u0 - 2 * e) * reps, v1 - e),
                  (u0 + e, v1 - e)]
            # the bars repeat: the cell is 2 m wide, so tile it by splitting the quad
            for r in range(reps):
                t0, t1 = r / reps, (r + 1) / reps
                pa = np.asarray(p) + (np.asarray(q) - np.asarray(p)) * t0
                pb = np.asarray(p) + (np.asarray(q) - np.asarray(p)) * t1
                Q = [W(pa[0], pa[1], z), W(pb[0], pb[1], z), W(pb[0], pb[1], z + h), W(pa[0], pa[1], z + h)]
                cuv = [(u0 + e, v0 + e), (u1 - e, v0 + e), (u1 - e, v1 - e), (u0 + e, v1 - e)]
                d.quad("mp_tresa_rail", Q, np.array([*nw, 0.0]), cuv, (255, 255, 255))
            if top:
                d.tube("mp_tresa_metal", [W(p[0], p[1], z + h + 0.02), W(q[0], q[1], z + h + 0.02)], 0.03, RAIL, k=6)

    # -------------------------------------------------------------- the restaurant and its terrace
    def restaurant(self):
        m, g, A = self.m, self.g, self.A
        R = np.asarray(POD, float)
        no = out_normals(R)
        ground = [min(g.low(R[i], R[(i + 1) % len(R)]), REST_FLOOR) - 0.5 for i in range(len(R))]
        m.prism("mp_tresa_plaster", R, ground, TERRACE - 0.02, self.P(ROSE), tile=2.0,
                top=("mp_tresa_paving", tint(PAVING, self.mn["paving"]), 2.0))
        cream = self.P(CREAM)
        # the lake fronts: glazing between rose pillars, a cream band over it, a grey plinth under it
        for i in (1, 2):
            a, b = R[i], R[i + 1]
            L = float(np.linalg.norm(b - a))
            k = max(1, int(round(L / 3.0)))
            step = L / k
            o = no[i] * 0.05
            m.wall("mp_tresa_plaster", a + o, b + o, TERRACE - 1.05, TERRACE + 0.02, no[i], cream, 2.0)
            m.wall("mp_tresa_plaster", a + o, b + o, ground[i], REST_FLOOR, no[i], self.P(PLINTH), 2.0)
            for j in range(k):
                s = step * (j + 0.5)
                m.on_edge("mp_tresa_atlas", a, b, no[i], s, step - 0.4, REST_FLOOR, TERRACE - 1.05 - REST_FLOOR,
                          A.uv("glazing"), (255, 255, 255), off=0.02)
            for j in range(k + 1):
                m.slab_edge_box("mp_tresa_plaster", a, b, no[i], max(0.0, step * j - 0.2), min(L, step * j + 0.2),
                                REST_FLOOR, TERRACE - 1.05, 0.12, self.P(ROSE))
            # awnings over the glazing
            if True:
                e = unit(b - a)
                nn = no[i]
                for j in range(k):
                    if self.rng.random() < 0.35:
                        continue
                    s0, s1 = step * j + 0.25, step * (j + 1) - 0.25
                    p0, p1 = a + e * s0, a + e * s1
                    zt = TERRACE - 1.12
                    P = [W(*p0, zt), W(*p1, zt), W(*(p1 + nn * 1.6), zt - 0.6), W(*(p0 + nn * 1.6), zt - 0.6)]
                    nw = np.array([*(nn[0] * T + nn[1] * N) * 0.37, 1.0])
                    for side in (1, -1):
                        self.d.quad("mp_tresa_cloth", P if side > 0 else P[::-1], nw * side,
                                    [(0, 0), (2, 0), (2, 1.2), (0, 1.2)], tint(BLUE, self.mn["cloth"]))
        # the south-west side: plaster with a glass door
        a, b = R[0], R[1]
        m.on_edge("mp_tresa_atlas", a, b, no[0], 2.2, 1.8, REST_FLOOR + 1.0, 2.3, A.uv("glazing"), (255, 255, 255))
        # the terrace: railing on the lake fronts and the south-west side, planters, tables, sunshades
        rail = [R[0] + np.array([0.0, 0.05]), R[1], R[2], R[3]]
        rail = [p + (np.asarray(p) - R.mean(0)) * 0 for p in rail]
        self.railing([np.asarray(p) - nn * 0.0 for p, nn in zip(rail, [no[0], no[1], no[2], no[2]])], TERRACE, 1.05)
        self.terrace()

    def terrace(self):
        m, d, rng = self.m, self.d, self.rng
        pg = shapely.Polygon(POD).difference(shapely.Polygon(MAIN).buffer(BAL_D + 0.2))
        pg = pg.buffer(-0.7)
        leaf = tint(LEAF, self.mn["leaf"])
        nt = nu = 0
        # sunshades over tables on the south-west half (the orthophoto's white sails), loungers further on
        for (u, v) in ((-2.0, 12.2), (2.2, 13.3), (6.4, 14.4), (10.5, 15.4), (14.8, 15.6), (19.0, 15.7), (23.5, 15.8)):
            if not pg.contains(shapely.Point(u, v)):
                continue
            z = TERRACE
            self.sunshade(u, v, z)
            nu += 1
            for du, dv in ((-0.9, -0.5), (0.9, 0.5)):
                self.table(u + du, v + dv, z)
                nt += 1
        for (u, v) in ((30.0, 15.5), (33.0, 15.6), (36.0, 15.7), (39.0, 15.8)):
            if pg.contains(shapely.Point(u, v)):
                self.table(u, v, TERRACE)
                nt += 1
        # planters with shrubs along the railing
        a, b = np.asarray(POD[2], float), np.asarray(POD[3], float)
        e = unit(b - a)
        nn = out_normals(POD)[2]
        for s in np.arange(1.5, float(np.linalg.norm(b - a)) - 1.0, 4.5):
            p = a + e * s - nn * 0.55
            m.box("mp_tresa_plaster", p[0] - 0.35, p[0] + 0.35, p[1] - 0.35, p[1] + 0.35, TERRACE, TERRACE + 0.55,
                  self.P((120, 116, 110)))
            c = W(p[0], p[1], TERRACE + 1.0)
            d.blob("mp_tresa_leaf", c, (0.55, 0.55, 0.6), leaf, rng, k=5)
        a, b = np.asarray(POD[1], float), np.asarray(POD[2], float)
        e = unit(b - a)
        nn = out_normals(POD)[1]
        for s in np.arange(2.0, float(np.linalg.norm(b - a)) - 1.0, 4.0):
            p = a + e * s - nn * 0.55
            m.box("mp_tresa_plaster", p[0] - 0.35, p[0] + 0.35, p[1] - 0.35, p[1] + 0.35, TERRACE, TERRACE + 0.55,
                  self.P((120, 116, 110)))
            d.blob("mp_tresa_leaf", W(p[0], p[1], TERRACE + 1.0), (0.55, 0.55, 0.6), leaf, rng, k=5)
        # a palm at the south-west corner (the photos)
        p = np.array([-4.6, 12.9])
        d.tube("mp_tresa_metal", [W(*p, TERRACE), W(*p, TERRACE + 2.6)], 0.12, (110, 92, 70), k=6)
        for th in np.linspace(0, 2 * math.pi, 9)[:-1]:
            q = p + 1.3 * np.array([math.cos(th), math.sin(th)])
            d.blob("mp_tresa_leaf", (W(*p, TERRACE + 2.7) + W(*q, TERRACE + 2.3)) / 2, (0.7, 0.7, 0.25), leaf, rng, k=4)
        self.stats["tables"], self.stats["sunshades"] = nt, nu

    def table(self, u, v, z):
        d, w = self.d, self.P(WHITE)
        d.box("mp_tresa_metal", u - 0.4, u + 0.4, v - 0.4, v + 0.4, z + 0.71, z + 0.75, (238, 238, 234))
        d.box("mp_tresa_metal", u - 0.04, u + 0.04, v - 0.04, v + 0.04, z, z + 0.71, (90, 92, 94))
        for du, dv in ((-0.7, 0), (0.7, 0)):
            d.box("mp_tresa_metal", u + du - 0.22, u + du + 0.22, v + dv - 0.22, v + dv + 0.22, z + 0.43, z + 0.47, (70, 72, 74))
            d.box("mp_tresa_metal", u + du + (0.18 if du > 0 else -0.22), u + du + (0.22 if du > 0 else -0.18),
                  v + dv - 0.22, v + dv + 0.22, z + 0.47, z + 0.9, (70, 72, 74))
            d.box("mp_tresa_metal", u + du - 0.02, u + du + 0.02, v + dv - 0.02, v + dv + 0.02, z, z + 0.43, (70, 72, 74))

    def sunshade(self, u, v, z):
        """A square white parasol, 3 m, on a pole."""
        d = self.d
        col = tint(WHITE, self.mn["cloth"])
        d.box("mp_tresa_metal", u - 0.04, u + 0.04, v - 0.04, v + 0.04, z, z + 2.7, (200, 200, 196))
        top = W(u, v, z + 2.75)
        h = 1.5
        corners = [W(u + du, v + dv, z + 2.25) for du, dv in ((-h, -h), (h, -h), (h, h), (-h, h))]
        for i in range(4):
            p, q = corners[i], corners[(i + 1) % 4]
            nn = np.cross(q - p, top - p)
            if nn[2] < 0:
                nn = -nn
            for side in (1, -1):
                tri = [p, q, top] if side > 0 else [q, p, top]
                d.tri("mp_tresa_cloth", tri, nn * side, [(0, 0), (1, 0), (0.5, 1)], col)

    # -------------------------------------------------------------- signs and the road side
    def south_west_end(self):
        m, A = self.m, self.A
        a, b = np.asarray(MAIN[5], float), np.asarray(MAIN[0], float)       # lake to road
        no = out_normals(MAIN)[5]
        L = float(np.linalg.norm(b - a))
        # the letters read upwards near the road corner, the wave on their lake side
        m.on_edge("mp_tresa_cut", a, b, no, L - 1.85, 1.25, 277.4, 9.3, A.uv("letters"), (255, 255, 255), off=0.07)
        m.on_edge("mp_tresa_cut", a, b, no, L - 3.0, 0.55, 277.0, 10.0, A.uv("wave"), (255, 255, 255), off=0.05)

    def road_side(self):
        m, d, A, g = self.m, self.d, self.A, self.g
        R = np.asarray(MAIN, float)
        no = out_normals(R)
        # the entrance canopy: a slab with a curved front over the drop-off, two posts, the name on both ends
        u0, u1, dep = CANOPY
        vw = float(np.interp((u0 + u1) / 2, [R[1][0], R[2][0], R[3][0]], [R[1][1], R[2][1], R[3][1]]))
        gz = g((u0 + u1) / 2, vw - 2.0)
        zt = gz + 3.95
        front = [(u, vw - dep + 0.0 - 0.7 * math.sin(math.pi * (u - u0) / (u1 - u0))) for u in np.linspace(u0, u1, 9)]
        ring = [(u0, vw + 0.1)] + front + [(u1, vw + 0.1)]
        m.prism("mp_tresa_metal", ring, zt - 0.55, zt, (232, 232, 230), top=("mp_tresa_metal", (200, 200, 198), 1.0),
                bottom=("mp_tresa_metal", (226, 226, 222), 1.0))
        # the name on the two ends (faces -u and +u)
        for (p, q, nf) in (((u0, vw - dep), (u0, vw), (-1, 0)), ((u1, vw), (u1, vw - dep), (1, 0))):
            m.on_edge("mp_tresa_atlas", p, q, nf, dep / 2, dep - 0.1, zt - 0.53, 0.5, A.uv("canopy"), (255, 255, 255),
                      off=0.02)
        # the plate on top, facing the road
        uc = (u0 + u1) / 2
        vf = vw - dep - 0.7
        m.on_edge("mp_tresa_atlas", (uc + 1, vf + 0.6), (uc - 1, vf + 0.6), (0, -1), 1.0, 2.2, zt, 0.52, A.uv("plate"),
                  (255, 255, 255), off=0.0)
        m.on_edge("mp_tresa_atlas", (uc - 1, vf + 0.66), (uc + 1, vf + 0.66), (0, 1), 1.0, 2.2, zt, 0.52, A.uv("plate"),
                  (255, 255, 255), off=0.0)
        # the stair tower's glass-block strip above the canopy's north-east end (photo map_846139379311852)
        m.on_edge("mp_tresa_atlas", (u1 - 1.6, vw), (u1 - 0.2, vw), (0, -1), 0.7, 1.0, zt + 0.3, EAVE - 0.8 - zt - 0.3,
                  A.uv("glassblock"), (255, 255, 255), off=0.05)
        for u in (u0 + 0.4, u1 - 0.4):
            v = float(np.interp(u, [p[0] for p in front], [p[1] for p in front])) + 0.35
            m.box("mp_tresa_metal", u - 0.07, u + 0.07, v - 0.07, v + 0.07, g(u, v) - 0.2, zt - 0.5, (200, 202, 204))
        # the restaurant's pylon at the corner and its banner on the wall
        pu, pv = -15.4, 0.9
        pz = g(pu, pv)
        for du in (-0.66, 0.66):
            m.box("mp_tresa_metal", pu + du - 0.05, pu + du + 0.05, pv - 0.05, pv + 0.05, pz - 0.2, pz + 3.05, (190, 192, 194))
        # the panel faces the road both ways along it
        q0, q1 = np.array([pu - 0.6, pv]), np.array([pu + 0.6, pv])
        m.box("mp_tresa_metal", pu - 0.61, pu + 0.61, pv - 0.04, pv + 0.04, pz + 1.3, pz + 3.0, (240, 240, 238))
        m.on_edge("mp_tresa_atlas", q1, q0, (0, -1), 0.6, 1.2, pz + 1.32, 1.68, A.uv("pylon"), (255, 255, 255), off=0.045)
        m.on_edge("mp_tresa_atlas", q0, q1, (0, 1), 0.6, 1.2, pz + 1.32, 1.68, A.uv("pylon"), (255, 255, 255), off=0.045)
        a, b = R[0], R[1]
        L = float(np.linalg.norm(b - a))
        m.on_edge("mp_tresa_atlas", a, b, no[0], 4.0, 2.6, g(*(a + unit(b - a) * 4.0)) + 1.25, 0.85, A.uv("banner"),
                  (255, 255, 255), off=0.06)
        # the hedge along the south-west road front
        leaf = tint(LEAF, self.mn["leaf"])
        e = unit(b - a)
        for s in np.arange(0.8, L - 1.5, 1.1):
            p = a + e * s + no[0] * 0.75
            d.blob("mp_tresa_leaf", W(p[0], p[1], g(*p) + 0.65), (0.7, 0.55, 0.75), leaf, self.rng, k=5)


def materials(rel):
    L = f"/levels/{LEVEL_NAME}/{rel}"
    return [
        bng.material("mp_tresa_plaster", color_map=f"{L}/t_tresa_plaster.png", roughness=0.9, vert_color=True,
                     ground_type="ASPHALT"),
        bng.material("mp_tresa_tiles", color_map=f"{L}/t_tresa_tiles.png", roughness=0.85, vert_color=True,
                     ground_type="ROCK"),
        bng.material("mp_tresa_paving", color_map=f"{L}/t_tresa_paving.png", roughness=0.8, vert_color=True,
                     ground_type="ASPHALT"),
        bng.material("mp_tresa_metal", color_map=f"{L}/t_tresa_white.png", roughness=0.45, metallic=0.3,
                     vert_color=True, ground_type="METAL"),
        bng.material("mp_tresa_atlas", color_map=f"{L}/t_tresa_atlas.png", roughness=0.5, ground_type="METAL"),
        bng.material("mp_tresa_cut", color_map=f"{L}/t_tresa_atlas.png", roughness=0.35, metallic=0.5, alpha_test=60,
                     ground_type="METAL"),
        bng.material("mp_tresa_rail", color_map=f"{L}/t_tresa_atlas.png", roughness=0.4, metallic=0.4, alpha_test=60,
                     double_sided=True, ground_type="METAL"),
        bng.material("mp_tresa_cloth", color_map=f"{L}/t_tresa_cloth.png", roughness=0.85, vert_color=True,
                     ground_type="METAL"),
        bng.material("mp_tresa_leaf", color_map=f"{L}/t_tresa_leaf.png", roughness=0.9, vert_color=True,
                     ground_type="GRASS"),
    ]


# ------------------------------------------------------------------ cutting the old pieces out
CUT_GROUPS = ("buildings", "props/shopfronts")
_CUT = shapely.Polygon(OUTLINE).buffer(0.7)
_CUT_F = shapely.Polygon(MAIN).buffer(ROOF_OUT + 0.3).union(shapely.Polygon(POD).buffer(0.4))


def cut_rule(c):
    """The old block, its roof, its details and the restaurant box (centroids, level coordinates)."""
    u, v = frame(c)
    z = c[..., 2]
    return (contains_xy(_CUT, c[..., 0], c[..., 1]) | contains_xy(_CUT_F, u, v)) & (z < RIDGE + 3.0)


def cut_shopfront(c):
    """shopfronts' props of the hotel and the restaurant (signs, awnings, boards on the pavement)."""
    u, v = frame(c)
    return cut_rule(c) | ((u > -20.0) & (u < 45.0) & (v > -6.0) & (v < 21.0))


def tresa_bay_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    rel = f"art/shapes/{GROUP}"
    shape, dshape = f"{lv}/{rel}/tresa_bay.dae", f"{lv}/{rel}/tresa_bay_decor.dae"
    if shape in zi.NameToInfo:
        print("tresa_bay: the level has the hotel already, nothing done", flush=True)
        return 0
    new_files, stats = {}, {"removed": {}}
    gone, drop = set(), {}
    centre = O + 15 * T + 8 * N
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
            if not (np.hypot(V[:, 0] - centre[0], V[:, 1] - centre[1]) < 60).any():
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
    print("tresa_bay: old pieces removed %s, emptied shapes dropped %s" % (stats["removed"], stats["objects_dropped"]),
          flush=True)
    files, A, means = textures()
    site = Site(Ground(root, lv), A, means)
    site.block()
    site.windows()
    site.roof()
    site.balconies()
    site.restaurant()
    site.south_west_end()
    site.road_side()
    stats.update(site.stats)
    tmpd = os.path.join(os.environ.get("TEMP", "/tmp"), f"tresa_{os.getpid()}")
    os.makedirs(tmpd, exist_ok=True)
    for fn, im in files.items():
        p = os.path.join(tmpd, fn)
        im.save(p)
        new_files[f"{lv}/{rel}/{fn}"] = open(p, "rb").read()
    origin = np.array([*(O + 15 * T + 8 * N), 280.0])
    items = []
    for mesh, sp, name, col in ((site.m, shape, "tresa_bay", True), (site.d, dshape, "tresa_bay_decor", False)):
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
    print("tresa_bay: %d + %d triangles, written in %.0f s" % (stats["triangles_tresa_bay"],
          stats["triangles_tresa_bay_decor"], time.time() - t0), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(stats, open(report, "w"), indent=1)
    return 0
