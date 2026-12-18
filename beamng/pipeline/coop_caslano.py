"""The Coop supermarket and the Raiffeisen bank with the post office in the centre of Caslano, modelled by hand
(v3.3, 2026-12-18, michi: one thread per building of the hand-modelling list; "Coop/Raiffeisen (853,-2001)").

No open street photo shows them: Mapillary and Panoramax have nothing within 400 m of the centre looking at the
site, Wikimedia Commons only lake and church views, KartaView failed (foto_coop_caslano.yml, draft release
foto-coop-caslano). The shapes come from the level's own buildings (swissBUILDINGS3D roofs, measured per roof), the
SWISSIMAGE orthophoto of the site (shifted 27 m west / 1 m north to match the level), the building register (GWR:
Coop egid 11136876, 5 storeys with flats over the shop; Raiffeisen egid 11136883, "Banca Raiffeisen della
Magliasina", 3 storeys, 1987) and OSM (Coop n742375127, bank n3928701137, post office n3928701143). The look is what
a Coop and a Raiffeisen branch of the Ticino of the 1980s-2010s are like, not a copy of the real facades.

The level had them as plastered boxes with the generic house windows on every floor (the supermarket a one-storey
house with shutters), the shopfronts' parody signs, and a slanting bar of a roof parapet (facade_relief) running
from the store roof up the five-storey block. Here:

- Coop (frame F1, azimuth 51 deg from (850, -2000); +u towards the car park and the Via Cantonale, +v south-east):
  the one-storey store in light grey panels with a dark plinth, a glazed front on the car park with the sliding
  doors, a glass canopy on posts along it (the ribbed strip of the orthophoto), the orange "coup" letters on the
  fascia over the canopy and on the south-east end, a lit box sign at the car park entrance corner, posters, trolley
  rows; the ground floor of the five-storey block on the car park becomes shop glazing; gravel roof with coping and
  roof units.
- The bank (F2, azimuth 51 deg from (915, -1975)): the ground floor of the dark three-storey block on the forecourt
  and on the street gets a dark stone band, glazing, the entrance with a flat canopy, the cash machine, the
  "RAIFFBEISEN" fascia with the red gable mark, and a totem on the forecourt.
- The post office (F3, azimuth 33 deg from (922, -1968)): the south-west front of the block with the solar roof gets
  the yellow "LA PASTA" sign with the fork mark, a glazed entrance and the post box; the roof the rows of solar panels
  of the orthophoto.

The signs use the level's look-alike names (shopfronts.BRANDS: "coup", "RAIFFBEISEN", "LA PASTA"), as every other
shop of the map, and the cash machine says "Bankomatt" (michi 2026-12-18: every company name is a parody, never the
real one); shopfronts.HANDMADE leaves the three OSM places out.

The old pieces are cut out of the merged shapes (buildings, their details/relief/extras and the shopfronts' props)
by triangle: with the material and all three corners, since the building walls are single triangles from the foot
to the eaves (a ground-floor cut by centroid cannot work there): only openings, plinths and relief under the
ground-floor height are cut on the shop fronts, the plaster stays and the new fronts stand 5-8 cm in front of it.
Two shapes: the buildings, canopies and posts with collision, the signs, letters, panels and roof units without.

A finishing step (after negozi_magliaso, before lod); alone: python build_level.py --finish coop_caslano.
Not idempotent: it refuses a level that has the shapes already.
"""
import json, math, os, re, time, zipfile
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import bng
import optimize_level
import da_renato as dr
from config import LEVEL_NAME

GROUP = "coop_caslano"
OSM_IDS = ("n742375127", "n3928701137", "n3928701143")   # Coop, Banca Raiffeisen, Posta

INTER_B = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
INTER_BL = "/usr/share/fonts/opentype/inter/Inter-Black.otf"

ORANGE = (232, 96, 22)
WHITE = (238, 238, 234)
PANEL = (204, 204, 200)
DARK = (70, 72, 74)
ALU = (150, 152, 154)
STONE = (82, 80, 78)
RRED = (225, 0, 25)
YELLOW = (255, 204, 0)
CONCRETE = (186, 184, 178)


class Frame:
    """u along T (azimuth az from north), v along N = (T.y, -T.x) (left-handed, as negozi_magliaso), z up."""

    def __init__(self, ox, oy, az):
        a = math.radians(az)
        self.O = np.array([ox, oy], float)
        self.T = np.array([math.sin(a), math.cos(a)])
        self.N = np.array([self.T[1], -self.T[0]])

    def W(self, u, v, z):
        u, v, z = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float), np.asarray(z, float))
        xy = self.O + u[..., None] * self.T + v[..., None] * self.N
        return np.concatenate([xy, z[..., None]], -1)

    def uv(self, P):
        d = np.asarray(P)[..., :2] - self.O
        return d @ self.T, d @ self.N


F1 = Frame(850.0, -2000.0, 51.0)      # Coop
F2 = Frame(915.0, -1975.0, 51.0)      # the bank's dark block
F3 = Frame(922.0, -1968.0, 33.0)      # the block with the solar roof, post office on its south-west front

# --- measured on the level's roofs (frame coordinates)
STORE = [(-13.7, -7.3), (-10.6, -7.3), (-10.6, -5.8), (1.1, -5.8), (1.1, -6.8), (5.3, -6.8), (5.4, -12.0), (7.3, -12.0),
         (7.4, -11.6), (11.8, -11.6), (11.8, -13.7), (14.2, -13.7), (14.2, 15.9), (-8.9, 15.9), (-8.9, 1.0), (-13.7, 1.0)]
STORE_TOP = 284.5
ANNEX = [(0.9, -22.2), (9.5, -22.2), (9.5, -21.7), (7.9, -21.7), (7.9, -20.0), (3.3, -19.7), (3.3, -18.0), (1.1, -18.0),
         (1.1, -16.8), (0.9, -16.8)]
ANNEX_TOP = 285.5
TALL_NE = (14.1, -22.2, -13.7)        # the five-storey block's face on the car park: u, v0, v1
CANOPY = (14.2, 16.9, -21.9, 15.6)    # u0, u1, v0, v1
BANK_SE = (3.9, -19.2, -5.0)          # F2: v of the forecourt face, u0, u1
BANK_SW = (-19.2, -7.0, 3.9)          # F2: u of the street face, v0, v1
BANK_TOP = 289.0
POST_SW = (-12.0, 1.0, 10.8)          # F3: u of the post office front, v0, v1
SOLAR = [(-18.9, -1.0), (-15.6, -0.1), (-14.7, -3.1), (-10, -2.8), (-9.2, -5.3), (-8.3, -5.0), (-8.1, -1.4), (11.5, -1.2),
         (11.4, 11.0), (-12, 10.8), (-11.9, 1.0)]
SOLAR_TOP = 286.0

RIGHT = {"+v": (1.0, 0.0), "-v": (-1.0, 0.0), "+u": (0.0, -1.0), "-u": (0.0, 1.0)}   # seen from outside
NORM = {"+v": (0, 1, 0), "-v": (0, -1, 0), "+u": (1, 0, 0), "-u": (-1, 0, 0)}


class Mesh(dr.Mesh):
    """da_renato's mesh in a frame of this site (set .f before adding parts)."""
    f = F1

    def face(self, mat, a, b, c, d, nf, col, tile=1.0, uvs=None):
        f = self.f
        Fp = [f.W(*p) for p in (a, b, c, d)]
        n2 = nf[0] * f.T + nf[1] * f.N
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

    def poly_flat(self, mat, pts, z, up, col, tile=1.0):
        import shapely
        from shapely.ops import triangulate
        pg = shapely.Polygon(pts)
        for t in triangulate(pg):
            if pg.contains(t.representative_point()):
                q = np.array(t.exterior.coords)[:3]
                self.tri(mat, [self.f.W(p[0], p[1], z) for p in q], (0, 0, 1 if up else -1),
                         [(p[0] / tile, p[1] / tile) for p in q], col)

    def wall(self, mat, a, b, z0, z1, out, col, tile=1.0):
        self.face(mat, (a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1), (out[0], out[1], 0), col, tile)

    def sign(self, mat, cu, cv, z0, w, h, facing, A, cell, off=0.0, col=(255, 255, 255)):
        """A picture of the atlas on a vertical quad facing '+v', '-v', '+u' or '-u': the picture's right edge on the
        viewer's right (text never mirrored)."""
        r = np.array(RIGHT[facing])
        nf = NORM[facing]
        c = np.array([cu, cv]) + off * np.array(nf[:2])
        a, b = c - r * w / 2, c + r * w / 2
        self.face(mat, (a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z0 + h), (a[0], a[1], z0 + h), nf, col,
                  uvs=A.uv(cell))

    def prism(self, mat, poly, z0, z1, col, tile=1.0, top=None):
        P = np.asarray(poly, float)
        area = 0.5 * np.sum(P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1])
        for i in range(len(P)):
            a, b = P[i], P[(i + 1) % len(P)]
            e = b - a
            out = np.array([e[1], -e[0]]) if area > 0 else np.array([-e[1], e[0]])
            out /= max(np.linalg.norm(out), 1e-9)
            self.wall(mat, a, b, z0, z1, out, col, tile)
        if top:
            self.poly_flat(top[0], [tuple(p) for p in P], z1, True, top[1], tile=top[2])

    def ring(self, mat, poly, z0, z1, w, col):
        """A coping: an upstand of width w on the edge of a flat roof (outer and inner faces, top)."""
        import shapely
        pg = shapely.Polygon(poly)
        inner = pg.buffer(-w, join_style=2)
        self.prism(mat, list(pg.exterior.coords)[:-1], z0, z1, col)
        if not inner.is_empty and inner.geom_type == "Polygon":
            P = np.array(inner.exterior.coords)[:-1]
            area = 0.5 * np.sum(P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1])
            for i in range(len(P)):
                a, b = P[i], P[(i + 1) % len(P)]
                e = b - a
                o = -(np.array([e[1], -e[0]]) if area > 0 else np.array([-e[1], e[0]]))
                o /= max(np.linalg.norm(o), 1e-9)
                self.wall(mat, a, b, z0, z1, o, col)
            from shapely.ops import triangulate
            band = pg.difference(inner)
            for t in triangulate(band):
                if band.contains(t.representative_point()):
                    q = np.array(t.exterior.coords)[:3]
                    self.tri(mat, [self.f.W(p[0], p[1], z1) for p in q], (0, 0, 1), [(p[0], p[1]) for p in q], col)


# ------------------------------------------------------------------ the ground
class Ground:
    """The terrain's height (+10 cm: the yards are meshed over it)."""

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

    def __call__(self, f, u, v):
        x, y = f.W(u, v, 0)[:2]
        fx, fy = (x - self.x0) / self.sq, (y - self.y0) / self.sq
        c, r = int(fx), int(fy)
        a, b = fx - c, fy - r
        h = np.asarray(self.q[r:r + 2, c:c + 2], np.float64) / 65535.0 * self.maxh + self.z0
        return float((h[0, 0] * (1 - a) + h[0, 1] * a) * (1 - b) + (h[1, 0] * (1 - a) + h[1, 1] * a) * b) + 0.1


# ------------------------------------------------------------------ textures
def _gable(d, box, red=RRED, white=(255, 255, 255)):
    """The parody of the bank's mark (shopfronts.icon 'gable'): a red square, two crossed white gable boards."""
    x0, y0, x1, y1 = box
    s = min(x1 - x0, y1 - y0)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    U = lambda u, v: (cx + (u - 0.5) * s, cy + (v - 0.5) * s)
    d.rectangle([*U(0.0, 0.0), *U(1.0, 1.0)], fill=red)
    w = int(s * 0.1)
    d.line([U(0.22, 0.85), U(0.78, 0.25)], fill=white, width=w)
    d.line([U(0.78, 0.85), U(0.22, 0.25)], fill=white, width=w)
    d.polygon([U(0.78, 0.25), U(0.86, 0.14), U(0.7, 0.18)], fill=white)
    d.polygon([U(0.22, 0.25), U(0.14, 0.14), U(0.3, 0.18)], fill=white)


def _fork(d, box, red=(220, 0, 20), white=(255, 255, 255)):
    """The parody of the post's mark (shopfronts.fork_logo)."""
    x0, y0, x1, y1 = box
    s = min(x1 - x0, y1 - y0)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    U = lambda u, v: (cx + (u - 0.5) * s, cy + (v - 0.5) * s)
    d.rectangle([*U(0.0, 0.0), *U(1.0, 1.0)], fill=red)
    d.rectangle([*U(0.3, 0.16), *U(0.7, 0.5)], fill=white)
    for u in (0.38, 0.48, 0.58):
        d.rectangle([*U(u, 0.16), *U(u + 0.04, 0.38)], fill=red)
    d.rectangle([*U(0.45, 0.48), *U(0.55, 0.86)], fill=white)


def _shelves(rng, w=512, h=300, bg=(236, 238, 240)):
    im = Image.new("RGBA", (w, h), bg + (255,))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, w - 1, 26], fill=(250, 250, 248))
    for k in range(4):
        x = 8 + (w // 4) * k
        d.rectangle([x, 50, x + w // 4 - 16, h - 6], fill=(214, 216, 220), outline=(150, 152, 156), width=3)
        for r in range(5):
            y = 62 + ((h - 70) // 5) * r
            for i in range(11):
                c = tuple(int(v) for v in rng.integers(60, 245, 3))
                d.rectangle([x + 6 + 10 * i, y, x + 13 + 10 * i, y + (h - 70) // 5 - 14], fill=c)
            d.rectangle([x + 3, y + (h - 70) // 5 - 12, x + w // 4 - 19, y + (h - 70) // 5 - 8], fill=(176, 176, 176))
    return im.filter(ImageFilter.GaussianBlur(0.9))


def textures():
    rng = np.random.default_rng(2018)
    A = dr.Atlas(4096)
    F = dr._font
    # ---- Coop
    im = Image.new("RGBA", (1100, 330), (0, 0, 0, 0))
    dr._ctext(ImageDraw.Draw(im), (0, 0, 1100, 330), "coup", F(INTER_BL, 300), ORANGE + (255,), spacing=-8)
    A.put("coup_letters", im)
    im = Image.new("RGBA", (700, 700), ORANGE + (255,))
    d = ImageDraw.Draw(im)
    dr._ctext(d, (0, 0, 700, 700), "coup", F(INTER_BL, 250), (255, 255, 255), spacing=-6)
    A.put("coup_box", im)
    A.put("coop_inside", _shelves(rng))
    im = Image.new("RGBA", (512, 300), (60, 62, 64, 255))           # the glass doors: the lit hall behind them
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 511, 40], fill=(245, 245, 240))
    d.rectangle([60, 60, 450, 300], fill=(222, 224, 226))
    for i in range(6):
        d.rectangle([80 + 62 * i, 170, 120 + 62 * i, 300], fill=tuple(int(v) for v in rng.integers(90, 230, 3)))
    d.rectangle([250, 0, 262, 300], fill=(90, 92, 94))
    A.put("coop_doors", im.filter(ImageFilter.GaussianBlur(1.0)))
    offers = (("Frutta e verdura", (60, 140, 40)), ("Pane fresco", (180, 120, 50)), ("Azione -30%", ORANGE))
    for k, (txt, col) in enumerate(offers):
        im = Image.new("RGBA", (420, 600), (250, 250, 246, 255))
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, 419, 90], fill=ORANGE)
        dr._ctext(d, (0, 0, 420, 90), "coup", F(INTER_BL, 76), (255, 255, 255))
        for _ in range(26):
            r = int(rng.integers(20, 46))
            x, y = int(rng.integers(30, 390)), int(rng.integers(130, 440))
            c = tuple(int(min(255, max(0, v + rng.integers(-30, 30)))) for v in col)
            d.ellipse([x - r, y - r, x + r, y + r], fill=c, outline=tuple(int(v * 0.8) for v in c), width=2)
        dr._ctext(d, (0, 470, 420, 590), txt, F(INTER_B, 48 if len(txt) > 12 else 58), (60, 60, 60))
        A.put(f"coop_poster{k}", im)
    # ---- Raiffeisen: the fascia (white, black letters, red mark at the left), the totem, the cash machine
    im = Image.new("RGBA", (2400, 300), (250, 250, 250, 255))
    d = ImageDraw.Draw(im)
    _gable(d, (30, 30, 270, 270))
    dr._ctext(d, (300, 0, 2380, 300), "RAIFFBEISEN", F(INTER_B, 210), (20, 20, 20))
    A.put("raiff_fascia", im)
    im = Image.new("RGBA", (500, 1500), (248, 248, 248, 255))
    d = ImageDraw.Draw(im)
    _gable(d, (90, 80, 410, 400))
    t = Image.new("RGBA", (1000, 260), (0, 0, 0, 0))
    dr._ctext(ImageDraw.Draw(t), (0, 0, 1000, 260), "RAIFFBEISEN", F(INTER_B, 120), (20, 20, 20, 255))
    im.alpha_composite(t.rotate(90, expand=True), (120, 460))
    d.rectangle([0, 1420, 499, 1499], fill=(60, 60, 62))
    A.put("raiff_totem", im)
    im = Image.new("RGBA", (400, 600), (70, 72, 76, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 399, 90], fill=RRED)
    dr._ctext(d, (0, 0, 400, 90), "Bankomatt", F(INTER_B, 52), (255, 255, 255))
    d.rectangle([70, 140, 330, 320], fill=(40, 90, 130))
    d.rectangle([90, 160, 310, 300], fill=(90, 160, 200))
    for i in range(4):
        for j in range(3):
            d.rectangle([110 + 60 * j, 360 + 40 * i, 150 + 60 * j, 390 + 40 * i], fill=(200, 200, 204))
    d.rectangle([260, 360, 330, 380], fill=(20, 20, 20))
    d.rectangle([120, 530, 280, 545], fill=(20, 20, 20))
    A.put("atm", im)
    im = Image.new("RGBA", (512, 300), (52, 56, 60, 255))           # the bank hall behind the glass
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 511, 34], fill=(240, 240, 236))
    d.rectangle([30, 170, 480, 230], fill=(200, 196, 186))
    d.rectangle([30, 230, 480, 300], fill=(150, 120, 90))
    for x in (90, 250, 410):
        d.rectangle([x, 120, x + 50, 170], fill=(30, 30, 30))
    d.rectangle([400, 40, 500, 160], fill=RRED)
    A.put("bank_inside", im.filter(ImageFilter.GaussianBlur(1.2)))
    # ---- the post office
    im = Image.new("RGBA", (1800, 360), YELLOW + (255,))
    d = ImageDraw.Draw(im)
    _fork(d, (36, 36, 324, 324))
    dr._ctext(d, (360, 0, 1780, 360), "LA PASTA", F(INTER_B, 230), (20, 20, 20))
    A.put("pasta_sign", im)
    im = Image.new("RGBA", (300, 420), YELLOW + (255,))
    d = ImageDraw.Draw(im)
    d.rectangle([60, 90, 240, 120], fill=(30, 30, 30))
    _fork(d, (110, 200, 190, 280))
    d.rectangle([0, 400, 299, 419], fill=(120, 110, 40))
    A.put("postbox", im)
    im = Image.new("RGBA", (512, 300), (60, 60, 58, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 511, 34], fill=(244, 244, 238))
    d.rectangle([20, 180, 492, 240], fill=YELLOW)
    d.rectangle([20, 240, 492, 300], fill=(90, 90, 92))
    for i in range(5):
        d.rectangle([30 + 92 * i, 60, 100 + 92 * i, 150], fill=tuple(int(v) for v in rng.integers(100, 240, 3)))
    A.put("post_inside", im.filter(ImageFilter.GaussianBlur(1.2)))
    files = {"t_coopc_atlas.png": A.im}

    # ---- tiling textures
    n = 512
    y, x = np.mgrid[0:n, 0:n]

    def noise(scale, amp, seed):
        r = np.random.default_rng(seed)
        g = r.standard_normal((n // scale + 2, n // scale + 2))
        im = Image.fromarray(((g - g.min()) / np.ptp(g) * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC)
        return (np.asarray(im, np.float32) / 255 - 0.5) * 2 * amp

    # sandwich panels: 3 m per tile, horizontal joints every 1 m, a vertical joint every 3 m
    pn = 228 + noise(64, 3, 21)
    pn[(y % 171) < 2] = 180
    pn[x < 2] = 186
    files["t_coopc_panel.png"] = Image.fromarray(np.clip(np.repeat(pn[..., None], 3, -1), 0, 255).astype(np.uint8))
    # dark stone slabs (the bank's band): 3 m per tile, slabs 1.0 x 0.6 m, honed with a little grain
    st = 120 + noise(8, 10, 22) + rng.normal(0, 7, (n, n))
    st += np.random.default_rng(23).normal(0, 6, (3, 5))[(x // 171) % 3, (y // 103) % 5]
    st[(x % 171) < 2] = 70
    st[(y % 103) < 2] = 70
    files["t_coopc_stone.png"] = Image.fromarray(np.clip(np.stack([st, st * 0.98, st * 0.95], -1), 0, 255).astype(np.uint8))
    rf = 150 + noise(16, 10, 24) + rng.normal(0, 16, (n, n))
    peb = rng.random((n, n))
    rf[peb > 0.985] += 40
    rf[peb < 0.02] -= 35
    files["t_coopc_roof.png"] = Image.fromarray(np.clip(np.stack([rf, rf * 0.99, rf * 0.96], -1), 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.5))
    pv = np.zeros((n, n, 3), np.float32) + [30, 44, 78]
    pv[(x % 21) < 1] = [150, 160, 175]
    pv[(y % 26) < 1] = [150, 160, 175]
    pv[(x % 256) < 5] = [190, 192, 196]
    pv[(y % 435) < 5] = [190, 192, 196]
    files["t_coopc_pv.png"] = Image.fromarray(np.clip(pv, 0, 255).astype(np.uint8))
    files["t_coopc_white.png"] = Image.new("RGB", (8, 8), (255, 255, 255))
    gl = np.zeros((64, 64, 3), np.float32) + [38, 44, 50]
    gl += np.linspace(16, -6, 64)[:, None, None]
    files["t_coopc_glass.png"] = Image.fromarray(np.clip(gl, 0, 255).astype(np.uint8))
    # the canopy's glass seen from below and above: light, a little green, translucent look
    cg = np.zeros((64, 64, 3), np.float32) + [178, 196, 196]
    cg += np.linspace(8, -8, 64)[None, :, None]
    files["t_coopc_canopy.png"] = Image.fromarray(np.clip(cg, 0, 255).astype(np.uint8))
    means = {k: float(np.asarray(files[k].convert("L"), np.float32).mean())
             for k in ("t_coopc_panel.png", "t_coopc_stone.png")}
    return files, A, means


# ------------------------------------------------------------------ the buildings
class Site:
    def __init__(self, ground, A, means):
        self.g = ground
        self.A = A
        self.m = Mesh()          # with collision
        self.d = Mesh()          # decor, no collision
        self.rng = np.random.default_rng(51)
        self.P = lambda rgb: dr.tint(rgb, means["t_coopc_panel.png"])
        self.S = lambda rgb: dr.tint(rgb, means["t_coopc_stone.png"])

    def frame(self, f):
        self.f = self.m.f = self.d.f = f

    def zg(self, pts):
        return max(self.g(self.f, u, v) for u, v in pts)

    def unit(self, u, v, w, dd, h, z, col=(232, 232, 228)):
        self.d.box("mp_coopc_metal", u - w / 2, u + w / 2, v - dd / 2, v + dd / 2, z, z + h, col, skip=("-z",))
        self.d.box("mp_coopc_metal", u - w / 2 + 0.1, u + w / 2 - 0.1, v - dd / 2 + 0.1, v + dd / 2 - 0.1, z + h,
                   z + h + 0.06, (90, 92, 94), skip=("-z",))

    def glazing(self, a, b, z0, z1, out, cell=None, mull=1.5, transom=None, mesh=None, off=0.05):
        """A shop window from frame point a to b on a facade facing out (a frame axis): the view inside (atlas) or
        dark glass, aluminium mullions every `mull` m, a frame round it; off: how far in front of the wall."""
        m = mesh or self.m
        a, b = np.asarray(a, float), np.asarray(b, float)
        o = np.asarray(out, float) * off
        L = np.linalg.norm(b - a)
        t = (b - a) / L
        k = max(1, int(round(L / mull)))
        facing = {(0, 1): "+v", (0, -1): "-v", (1, 0): "+u", (-1, 0): "-u"}[tuple(int(round(x)) for x in out)]
        for i in range(k):
            p, q = a + t * L * i / k, a + t * L * (i + 1) / k
            c = (p + q) / 2 + o
            if cell:
                m.sign("mp_coopc_atlas", c[0], c[1], z0, L / k, z1 - z0, facing, self.A, cell)
            else:
                m.wall("mp_coopc_glass", p + o, q + o, z0, z1, out, (255, 255, 255))
        fo = np.asarray(out, float) * 0.07
        for i in range(k + 1):
            p = a + t * L * i / k + o
            self._bar(p - t * 0.04, p + t * 0.04, fo, z0 - 0.04, z1 + 0.04, m, skip=("-z", "+z"))
        for z in ([z0 - 0.08, z1] + ([transom] if transom else [])):
            self._bar(a + o, b + o, fo, z, z + 0.08, m)

    def _bar(self, pa, pb, fo, z0, z1, m, col=ALU, skip=()):
        q = [pa, pb, pb + fo, pa + fo]
        u0, u1 = min(p[0] for p in q), max(p[0] for p in q)
        v0, v1 = min(p[1] for p in q), max(p[1] for p in q)
        m.box("mp_coopc_metal", u0, u1, v0, v1, z0, z1, col, skip=skip)

    def roof(self, poly, z, coping=0.25, w=0.3, tile=3.0, col=(150, 152, 154)):
        self.m.poly_flat("mp_coopc_roof", poly, z, True, (255, 255, 255), tile=tile)
        if coping:
            self.m.ring("mp_coopc_metal", poly, z - 0.05, z + coping, w, col)

    # -- Coop
    def coop(self):
        self.frame(F1)
        m, d, A, P = self.m, self.d, self.A, self.P
        g = self.zg([(14.2, -13.7), (14.2, 0), (14.2, 15.9), (0, 15.9), (-8.9, 15.9)])
        foot = g - 0.8
        top = STORE_TOP
        # body: light grey panels on a dark plinth, the coping round the roof
        m.prism("mp_coopc_panel", STORE, foot + 0.8 + 0.45, top, P(PANEL), tile=3.0)
        m.prism("mp_coopc_metal", STORE, foot, foot + 0.8 + 0.45, DARK)
        self.roof(STORE, top, coping=0.35, w=0.3)
        m.prism("mp_coopc_panel", ANNEX, foot, ANNEX_TOP, P(PANEL), tile=3.0)
        self.roof(ANNEX, ANNEX_TOP, coping=0.25, w=0.25)
        # roof units (a row of boxes and a big plant on the back half), skylights
        for uu, vv in ((-4.0, -2.0), (-4.0, 1.5), (-1.0, -2.0)):
            self.unit(uu, vv, 1.8, 1.6, 1.0, top)
        self.unit(2.5, 9.0, 3.4, 2.2, 1.4, top, (190, 192, 194))
        for uu in (2.0, 6.0, 10.0):
            for vv in (-2.0, 4.0, 10.0):
                d.box("mp_coopc_glass", uu - 0.8, uu + 0.8, vv - 0.8, vv + 0.8, top, top + 0.3, (255, 255, 255), skip=("-z",))
        # the front on the car park (+u, u 14.2): glazing, the doors at v -1.5..2.5, the fascia over the canopy
        u = 14.2
        zc = g + 3.0                     # the canopy's underside
        self.glazing((u, -13.4), (u, -3.0), g + 0.15, zc - 0.25, (1, 0), cell="coop_inside", mull=1.75)
        self.glazing((u, -3.0), (u, 3.0), g + 0.02, zc - 0.25, (1, 0), cell="coop_doors", mull=1.5, transom=g + 2.3)
        self.glazing((u, 3.0), (u, 9.0), g + 0.15, zc - 0.25, (1, 0), cell="coop_inside", mull=1.5)
        for k, vv in enumerate((10.4, 12.2, 14.0)):          # the posters on the panels at the south end
            d.sign("mp_coopc_atlas", u, vv, g + 0.5, 1.3, 1.3 * 600 / 420, "+u", A, f"coop_poster{k}", off=0.06)
        # the fascia rises 1.4 m over the roof on this front (the letters stand on it, clear of the canopy)
        m.box("mp_coopc_metal", u, u + 0.14, -13.7, 15.9, zc - 0.25, top + 1.45, (232, 232, 228), skip=("-z",))
        m.box("mp_coopc_metal", u - 0.02, u + 0.16, -13.7, 15.9, top + 1.45, top + 1.52, ALU, skip=("-z",))
        d.sign("mp_coopc_cut", u + 0.15, 2.0, top - 0.05, 4.6, 4.6 * 330 / 1100, "+u", A, "coup_letters")
        # the ground floor of the five-storey block on the car park: shop glazing in front of the plaster
        ut, v0, v1 = TALL_NE
        gt = self.zg([(ut, v0), (ut, v1)])
        m.box("mp_coopc_metal", ut - 0.02, ut + 0.1, v0, v1, gt - 0.6, gt + 0.15, DARK, skip=("-u", "-z"))
        self.glazing((ut, v0 + 0.4), (ut, v1), gt + 0.15, gt + 2.75, (1, 0), cell="coop_inside", mull=1.7, off=0.11)
        m.box("mp_coopc_metal", ut - 0.02, ut + 0.12, v0, v1, gt + 2.75, zc + 0.35, (232, 232, 228), skip=("-u", "-z"))
        # the canopy: glass on steel ribs, a fascia on its outer edge, posts every 5 m
        u0, u1, cv0, cv1 = CANOPY
        zg_ = g + 0.0
        m.box("mp_coopc_metal", u1 - 0.18, u1, cv0, cv1, zc, zc + 0.35, (232, 232, 228))
        d.box("mp_coopc_canopy", u0 + 0.05, u1 - 0.18, cv0, cv1, zc + 0.2, zc + 0.24, (255, 255, 255), skip=("-u", "+u", "-v", "+v"))
        for vv in np.arange(cv0 + 0.2, cv1, 1.5):
            m.box("mp_coopc_metal", u0, u1 - 0.18, vv - 0.04, vv + 0.04, zc + 0.05, zc + 0.2, (120, 122, 124))
        for vv in np.linspace(cv0 + 0.4, cv1 - 0.4, 8):
            zp = self.g(F1, u1 - 0.25, vv)
            m.box("mp_coopc_metal", u1 - 0.34, u1 - 0.18, vv - 0.08, vv + 0.08, zp - 0.3, zc, (120, 122, 124))
        # the trolleys under the canopy at the south end
        for i in range(9):
            vv = 11.0 + 0.32 * i
            d.box("mp_coopc_metal", 15.0, 16.0, vv, vv + 0.26, zg_ + 0.15, zg_ + 0.95, (176, 178, 180), skip=("-z",))
            d.box("mp_coopc_metal", 16.0, 16.15, vv, vv + 0.26, zg_ + 0.85, zg_ + 0.95, ORANGE, skip=("-z",))
        # the south-east end (+v, v 15.9): the letters on the fascia, the box sign at the car park corner
        v = 15.9
        d.sign("mp_coopc_cut", 3.0, v + 0.06, top - 1.45, 4.4, 4.4 * 330 / 1100, "+v", A, "coup_letters")
        for k, uu in enumerate((-5.5, -3.6)):
            d.sign("mp_coopc_atlas", uu, v, g + 0.6, 1.3, 1.3 * 600 / 420, "+v", A, f"coop_poster{k + 1}", off=0.06)
        # the box sign on a post at the corner of the car park (seen from the Via Cantonale)
        cu, cvv = 19.0, 15.0
        zp = self.g(F1, cu, cvv)
        m.box("mp_coopc_metal", cu - 0.1, cu + 0.1, cvv - 0.1, cvv + 0.1, zp - 0.3, zp + 3.0, (90, 92, 94))
        d.box("mp_coopc_metal", cu - 0.12, cu + 0.12, cvv - 0.8, cvv + 0.8, zp + 3.0, zp + 4.6, ORANGE)
        d.sign("mp_coopc_atlas", cu + 0.12, cvv, zp + 3.0, 1.6, 1.6, "+u", A, "coup_box", off=0.005)
        d.sign("mp_coopc_atlas", cu - 0.12, cvv, zp + 3.0, 1.6, 1.6, "-u", A, "coup_box", off=0.005)
        return g

    # -- the bank
    def bank(self):
        self.frame(F2)
        m, d, A, S = self.m, self.d, self.A, self.S
        v, u0, u1 = BANK_SE
        g = self.zg([(u0, v), (u1, v), ((u0 + u1) / 2, v)])
        zb = g + 3.6                          # top of the stone band (the ground floor)
        # the stone band round the two fronts, 8 cm proud, with the openings cut in front of it
        m.box("mp_coopc_stone", u0 - 0.08, u1, v - 0.4, v + 0.08, g - 0.5, zb, S(STONE), tile=3.0, skip=("-v", "-z", "+u"))
        su, sv0, sv1 = BANK_SW
        m.box("mp_coopc_stone", su - 0.08, su + 0.4, sv0, sv1 + 0.08, g - 0.5, zb, S(STONE), tile=3.0, skip=("+u", "-z", "+v"))
        m.box("mp_coopc_metal", u0 - 0.12, u1 + 0.02, v - 0.4, v + 0.14, zb, zb + 0.08, ALU, skip=("-v", "-z"))
        # forecourt front: glazing, the entrance with a flat canopy at the OSM point (u -11.7), the cash machine
        self.glazing((u0 + 1.0, v), (-13.4, v), g + 0.5, g + 2.9, (0, 1), cell="bank_inside", mull=1.4, off=0.1)
        self.glazing((-13.4, v), (-10.0, v), g + 0.02, g + 2.9, (0, 1), mull=1.7, transom=g + 2.3, off=0.1)
        self.glazing((-8.6, v), (u1 - 0.6, v), g + 0.5, g + 2.9, (0, 1), cell="bank_inside", mull=1.2, off=0.1)
        m.box("mp_coopc_metal", -10.0, -8.6, v + 0.08, v + 0.4, g, g + 2.9, (60, 62, 64), skip=("-v",))
        d.sign("mp_coopc_atlas", -9.3, v + 0.4, g + 0.7, 0.8, 1.2, "+v", A, "atm", off=0.005)
        m.box("mp_coopc_metal", -14.2, -9.2, v + 0.08, v + 2.0, g + 3.0, g + 3.22, (60, 62, 64))
        # the fascia over the band, on the forecourt and on the street
        d.sign("mp_coopc_atlas", (u0 + u1) / 2 - 1.0, v + 0.16, zb + 0.2, 7.2, 0.9, "+v", A, "raiff_fascia")
        d.sign("mp_coopc_atlas", su - 0.16, (sv0 + sv1) / 2, zb + 0.2, 7.2, 0.9, "-u", A, "raiff_fascia")
        # street front: glazing between stone piers
        self.glazing((su, sv0 + 0.8), (su, sv1 - 0.8), g + 0.6, g + 2.9, (-1, 0), cell="bank_inside", mull=1.6, off=0.1)
        # the totem on the forecourt by the street corner
        tu, tv = -17.0, 8.5
        zt = self.g(F2, tu, tv)
        m.box("mp_coopc_metal", tu - 0.42, tu + 0.42, tv - 0.14, tv + 0.14, zt - 0.2, zt + 2.6, (248, 248, 248))
        d.sign("mp_coopc_atlas", tu, tv + 0.14, zt + 0.0, 0.84, 2.52, "+v", A, "raiff_totem", off=0.005)
        d.sign("mp_coopc_atlas", tu, tv - 0.14, zt + 0.0, 0.84, 2.52, "-v", A, "raiff_totem", off=0.005)
        return g

    # -- the post office and the solar roof
    def post(self):
        self.frame(F3)
        m, d, A = self.m, self.d, self.A
        u, v0, v1 = POST_SW
        g = self.zg([(u, v0), (u, v1), (u, (v0 + v1) / 2)])
        m.box("mp_coopc_metal", u - 0.1, u + 0.2, v0, v1, g - 0.5, g + 0.4, DARK, skip=("+u", "-z"))
        self.glazing((u, v0 + 0.5), (u, 4.8), g + 0.4, g + 2.8, (-1, 0), cell="post_inside", mull=1.45, off=0.1)
        self.glazing((u, 4.8), (u, 7.6), g + 0.02, g + 2.8, (-1, 0), mull=1.4, transom=g + 2.25, off=0.1)
        self.glazing((u, 7.6), (u, v1 - 0.5), g + 0.4, g + 2.8, (-1, 0), cell="post_inside", mull=1.6, off=0.1)
        m.box("mp_coopc_metal", u - 0.12, u + 0.1, v0, v1, g + 2.8, g + 3.7, (236, 236, 232), skip=("+u", "-z"))
        d.sign("mp_coopc_atlas", u - 0.13, 6.2, g + 2.9, 3.6, 0.72, "-u", A, "pasta_sign")
        m.box("mp_coopc_metal", u - 1.6, u - 0.1, 4.4, 8.0, g + 2.9, g + 3.1, (236, 236, 232))
        # the post box by the door
        pu, pv = u - 0.45, 9.4
        zp = self.g(F3, pu, pv)
        m.box("mp_coopc_metal", pu - 0.2, pu + 0.2, pv - 0.3, pv + 0.3, zp - 0.2, zp + 0.7, (90, 90, 92))
        m.box("mp_coopc_metal", pu - 0.2, pu + 0.2, pv - 0.3, pv + 0.3, zp + 0.7, zp + 1.55, YELLOW)
        d.sign("mp_coopc_atlas", pu - 0.2, pv, zp + 0.7, 0.6, 0.84, "-u", A, "postbox", off=0.005)
        # solar rows on the roof (the orthophoto: rows across the block, a walkway round them)
        import shapely
        pg = shapely.Polygon(SOLAR).buffer(-1.0, join_style=2)
        z = SOLAR_TOP + 0.25
        nrow = 0
        for vv in np.arange(-4.6, 11.0, 1.9):
            for uu in np.arange(-18.5, 11.5, 1.05):
                if pg.contains(shapely.box(uu, vv, uu + 1.0, vv + 1.6)):
                    d.face("mp_coopc_pv", (uu, vv + 1.6, z), (uu + 1.0, vv + 1.6, z), (uu + 1.0, vv, z + 0.32),
                           (uu, vv, z + 0.32), (0, 0.2, 1.0), (255, 255, 255), uvs=[(0, 0), (0.5, 0), (0.5, 0.85), (0, 0.85)])
                    d.box("mp_coopc_metal", uu, uu + 1.0, vv - 0.02, vv + 0.02, z - 0.25, z + 0.32, (150, 152, 154), skip=("-z",))
                    nrow += 1
        self.m.ring("mp_coopc_metal", SOLAR, SOLAR_TOP - 0.05, SOLAR_TOP + 0.3, 0.3, (170, 172, 172))
        return g, nrow


def materials(rel):
    L = f"/levels/{LEVEL_NAME}/{rel}"
    return [
        bng.material("mp_coopc_panel", color_map=f"{L}/t_coopc_panel.png", roughness=0.6, vert_color=True,
                     ground_type="METAL"),
        bng.material("mp_coopc_stone", color_map=f"{L}/t_coopc_stone.png", roughness=0.4, vert_color=True,
                     ground_type="ROCK"),
        bng.material("mp_coopc_metal", color_map=f"{L}/t_coopc_white.png", roughness=0.45, metallic=0.3,
                     vert_color=True, ground_type="METAL"),
        bng.material("mp_coopc_glass", color_map=f"{L}/t_coopc_glass.png", roughness=0.05, metallic=0.6,
                     ground_type="METAL"),
        bng.material("mp_coopc_canopy", color_map=f"{L}/t_coopc_canopy.png", roughness=0.1, metallic=0.3,
                     ground_type="METAL"),
        bng.material("mp_coopc_roof", color_map=f"{L}/t_coopc_roof.png", roughness=0.95, ground_type="GRAVEL"),
        bng.material("mp_coopc_pv", color_map=f"{L}/t_coopc_pv.png", roughness=0.15, metallic=0.5, ground_type="METAL"),
        bng.material("mp_coopc_atlas", color_map=f"{L}/t_coopc_atlas.png", roughness=0.5, ground_type="METAL"),
        bng.material("mp_coopc_cut", color_map=f"{L}/t_coopc_atlas.png", roughness=0.4, alpha_test=60,
                     ground_type="METAL"),
    ]


# ------------------------------------------------------------------ cutting the old pieces out
def _in(poly, u, v, buf=0.0):
    import shapely
    from shapely import contains_xy
    pg = shapely.Polygon(poly)
    if buf:
        pg = pg.buffer(buf, join_style=2)
    return contains_xy(pg, u, v)


def cut_building(P, mat, kind):
    """P (n, 3, 3) the corners of the triangles of a building piece, mat its material, kind the shape's prefix."""
    C = P.mean(1)
    zmax, zmin = P[..., 2].max(1), P[..., 2].min(1)
    r = np.zeros(len(P), bool)
    other = mat != "bld_plaster"              # openings, plinth, relief: the plaster walls stay
    # Coop: the store and its back annex, everything under their roofs (+ the coping)
    u, v = F1.uv(C)
    r |= _in(STORE, u, v, 0.5) & (zmax < STORE_TOP + 0.4)
    r |= _in(ANNEX, u, v, 0.5) & (zmax < ANNEX_TOP + 0.4)
    # the five-storey block's ground floor on the car park: openings, plinth, relief
    ut, v0, v1 = TALL_NE
    r |= other & (abs(u - ut) < 0.9) & (v > v0 - 0.4) & (v < v1 + 0.4) & (zmax < 283.6)
    # the slanting bars of facade_relief's parapets over the whole site
    L = np.max(np.linalg.norm(P - np.roll(P, 1, 1), axis=2), 1)
    dz = zmax - zmin
    slant = (kind.startswith("relief") & (L > 6)) & (dz > 1.2) & (dz < L * 0.9)
    r |= slant & (u > -20) & (u < 20) & (v > -26) & (v < 20)
    # the bank: ground-floor openings and plinth on the forecourt and the street
    u, v = F2.uv(C)
    vb, bu0, bu1 = BANK_SE
    su, sv0, sv1 = BANK_SW
    gf = zmax < 279.4 + 3.7
    r |= other & gf & (abs(v - vb) < 0.8) & (u > bu0 - 0.8) & (u < bu1 + 0.6)
    r |= other & gf & (abs(u - su) < 0.8) & (v > sv0 - 0.6) & (v < sv1 + 0.8)
    r |= slant & (u > -22) & (u < 3) & (v > -10) & (v < 6)
    # the post office front, and the roof clutter where the solar rows go
    u, v = F3.uv(C)
    pu, pv0, pv1 = POST_SW
    r |= other & (zmax < 279.4 + 3.6) & (abs(u - pu) < 0.8) & (v > pv0 - 0.5) & (v < pv1 + 0.5)
    if not mat.startswith("bld_"):              # roof units, parapets and boxes of the relief/extras steps
        r |= _in(SOLAR, u, v, 0.4) & (zmin > SOLAR_TOP - 0.6)
    r |= slant & (u > -21) & (u < 13) & (v > -7) & (v < 13)
    return r


def cut_shopfront(P, mat, kind):
    C = P.mean(1)
    u, v = F1.uv(C)
    r = (u > -16) & (u < 21) & (v > -25) & (v < 19)
    u, v = F2.uv(C)
    r |= (u > -23) & (u < 2) & (v > -10) & (v < 10)
    u, v = F3.uv(C)
    r |= (u > -16) & (u < 13) & (v > -2) & (v < 13)
    return r


def rewrite_dae(s, pos, cut, kind):
    """The DAE text without the triangles cut(P, material, kind) takes (every geometry, the far one of lod too)."""
    removed = 0
    out, last = [], 0
    for gm in re.finditer(r'<geometry id="([^"]+)".*?</geometry>', s, re.S):
        gid = gm.group(1)
        G = gm.group(0)
        pa = re.search(r'<float_array id="%s-pa"[^>]*>([^<]*)</float_array>' % re.escape(gid), G)
        if not pa:
            continue
        V = np.array(pa.group(1).split(), np.float64).reshape(-1, 3) + pos
        Gs, lastg = [], 0
        for b in re.finditer(r'<triangles material="([^"]+)" count="(\d+)">(.*?)<p>([^<]*)</p>\s*</triangles>', G, re.S):
            mat, body = b.group(1), b.group(3)
            stride = len(re.findall(r'<input ', body))
            idx = np.array(b.group(4).split(), np.int64).reshape(-1, 3, stride)
            kill = cut(V[idx[:, :, 0]], mat[:-4] if mat.endswith("-mat") else mat, kind)
            removed += int(kill.sum())
            keep = idx[~kill]
            Gs.append(G[lastg:b.start()])
            if len(keep):
                Gs.append('<triangles material="%s" count="%d">%s<p>%s</p></triangles>'
                          % (mat, len(keep), body, " ".join(map(str, keep.ravel()))))
            lastg = b.end()
        Gs.append(G[lastg:])
        out.append(s[last:gm.start()])
        out.append("".join(Gs))
        last = gm.end()
    out.append(s[last:])
    return "".join(out), removed


PREFIXES = ("bld_", "house_extras", "house_details", "relief_", "roof_", "shop_")


def coop_caslano_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    rel = f"art/shapes/{GROUP}"
    shape, dshape = f"{lv}/{rel}/coop_caslano.dae", f"{lv}/{rel}/coop_caslano_decor.dae"
    if shape in zi.NameToInfo:
        print("coop_caslano: the level has the shops already, nothing done", flush=True)
        return 0
    new_files, stats = {}, {"removed": {}}
    gone, drop = set(), {}
    centre = np.array([885.0, -1990.0])
    for f in zi.namelist():
        if not f.endswith("items.level.json") or "/MissionGroup/" not in f or "terrain_skin" in f or "/forest" in f:
            continue
        for l in zi.read(f).decode("utf-8").splitlines():
            if not l.strip():
                continue
            o = json.loads(l)
            sn = o.get("shapeName", "").lstrip("/")
            base = sn.rsplit("/", 1)[-1]
            if o.get("class") != "TSStatic" or not base.startswith(PREFIXES) or not sn.endswith(".dae") \
                    or sn not in zi.NameToInfo:
                continue
            pos = np.asarray(o.get("position", [0, 0, 0]), np.float64)
            if any(abs(x) > 1e-6 for x in (o.get("rotationMatrix") or [1, 0, 0, 0, 1, 0, 0, 0, 1])[1:4]):
                continue
            s = zi.read(sn).decode("utf-8")
            V = optimize_level.parse(s)[0] + pos
            if not (np.hypot(V[:, 0] - centre[0], V[:, 1] - centre[1]) < 80).any():
                continue
            rule = cut_shopfront if base.startswith("shop_") else cut_building
            s2, nrem = rewrite_dae(s, pos, rule, base)
            if nrem:
                stats["removed"][base] = stats["removed"].get(base, 0) + nrem
                if "<triangles" in s2:
                    new_files[sn] = s2.encode("utf-8")
                else:
                    gone.add(sn)
                    drop.setdefault(f, set()).add(o.get("persistentId"))
    for f, ids in drop.items():
        keep = [l for l in zi.read(f).decode("utf-8").splitlines() if l.strip() and json.loads(l).get("persistentId") not in ids]
        new_files[f] = ("\n".join(keep) + "\n").encode("utf-8")
    stats["objects_dropped"] = sorted(g.rsplit("/", 1)[1] for g in gone)
    print("coop_caslano: old pieces removed %s, emptied shapes dropped %s" % (stats["removed"], stats["objects_dropped"]),
          flush=True)
    files, A, means = textures()
    site = Site(Ground(root, lv), A, means)
    gp, nsolar = site.post()
    stats["ground"] = {"coop": round(site.coop(), 2), "bank": round(site.bank(), 2), "post": round(gp, 2)}
    stats["solar_panels"] = nsolar
    tmpd = os.path.join(os.environ.get("TEMP", "/tmp"), f"coopc_{os.getpid()}")
    os.makedirs(tmpd, exist_ok=True)
    for fn, im in files.items():
        p = os.path.join(tmpd, fn)
        im.save(p)
        new_files[f"{lv}/{rel}/{fn}"] = open(p, "rb").read()
    origin = np.array([885.0, -1990.0, 280.0])
    items = []
    for mesh, sp, name, col in ((site.m, shape, "coop_caslano", True), (site.d, dshape, "coop_caslano_decor", False)):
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
    print("coop_caslano: %d + %d triangles, written in %.0f s" % (stats["triangles_coop_caslano"],
          stats["triangles_coop_caslano_decor"], time.time() - t0), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(stats, open(report, "w"), indent=1)
    return 0


if __name__ == "__main__":
    import sys
    coop_caslano_step(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
