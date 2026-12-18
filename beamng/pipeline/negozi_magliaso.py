"""The shopping strip of Magliaso on the Via Cantonale (Centro Autop): McDonald's, Denner, the Coop Pronto with its
fuel canopy, and the Coop sign across the road, modelled by hand from the open street photos (v3.2, 2026-12-17,
michi: "denner coop mcdonalds a magliaso, guarda le foto e modella a mano").

The level had them as swissBUILDINGS3D boxes with the generic house facades: McDonald's and the Coop Pronto were
two- and three-storey houses with shutters, the fuel canopy a grey slab on thin posts, Denner a plastered house with
the parody sign of shopfronts.py. The photos (34 Mapillary images 2016-2021 along the road, CC BY-SA 4.0, draft
release foto-negozi; SWISSIMAGE for the roofs) show:

- McDonald's (u 9.8-28.6): a box of light grey metal cassettes with a darker attic band, a glazed ground floor with
  sun louvres on its south-west part, the terrace with umbrellas and a glass balustrade at its south-west end, the
  lettering over the glass and the yellow humps high on the road front and the north-east end, roof units;
- Denner (u 30-59): one storey, a red fascia all round, frosted glass under it, shop windows with fruit posters and
  red panels, the rounded north-east corner with the glazed entrance and a flat canopy, the red box sign with white
  border on the corner and on the north-east end, skylights on the roof, three red flags at the road;
- the Coop Pronto (u 69.5-83.8): a tall white box with a dark top band, the big opening-hours poster on its south-west
  end (seen from the whole road), the glazed shop front with the fridges and the orange sign under the canopy;
- the fuel canopy (u 81.2-105.9): white fascia with an orange and a yellow-orange stripe, the orange lowercase
  letters standing on it at the north-east end and over the road, four posts, two pump islands, solar panels on top
  (orthophoto), two flags at the road;
- the pylon "Centro Autop" between Denner and the shop: the humps on top, then the centre's name, the Denner, Coop
  Pronto, car wash, price LED and McDonald's panels on both faces;
- across the road the orange letters on the roof of the long cream building where the Coop is (its south-west end)
  and three Coop flags.

The signs use the level's look-alike names (shopfronts.BRANDS: "DINNER", "coup", "McDonnell's", humps instead of
the trademarked logo), as every other shop of the map; the centre's own name is turned like any independent name.

Everything is placed by hand in a frame along the road: u along the Cantonale towards Agno (azimuth 35.2 deg) from
O, v across it towards the road (the shops' fronts face +v), z up. The old pieces are cut out of the merged shapes
(buildings and their details/relief/extras, edifici_veri's signs, shopfronts, fuel) by triangle centroid, on every
geometry of a DAE. shopfronts.py leaves the four OSM places out (shopfronts.HANDMADE). Two shapes: the buildings,
posts and pylon with collision, the signs, letters, banners and roof units without (decor, collisionType None).

A finishing step (after da_renato, before lod); alone: python build_level.py --finish negozi_magliaso. Not idempotent:
it refuses a level that has the shapes already.
"""
import json, math, os, re, time, zipfile
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import bng
import optimize_level
import da_renato as dr
from config import LEVEL_NAME

GROUP = "negozi_magliaso"
O = np.array([1600.0, -760.0])
AZ = math.radians(35.2)
T = np.array([math.sin(AZ), math.cos(AZ)])          # along the road, towards Agno
N = np.array([T[1], -T[0]])                         # across it, towards the road (south-east)
OSM_IDS = ("n368593532", "n7090622976", "n7945556110", "w706650863")   # McDonald's, Denner, Coop Pronto, Coop

# footprints (frame) of the survey buildings, measured on the built level
MCD = (9.8, 28.6, -3.4, 9.7)
MCD_TOP = 286.3
DENNER = [(29.97, 9.42), (29.99, -5.78), (56.64, -5.76), (56.66, -0.75), (58.23, 1.59), (58.94, 4.67), (58.46, 6.9),
          (57.02, 9.14), (54.31, 11.1), (51.63, 11.78), (49.01, 11.3), (47.02, 9.44)]
DEN_TOP = 283.75
SHOP = (69.5, 81.2, -10.1, 11.3)
SHOP_BACK = (81.2, 83.8, -10.1, -4.66)
SHOP_TOP = 286.7
CANOPY = (81.2, 105.9, -2.85, 11.39)
COOP_ROOF = 285.19                                   # the long building across the road, at its south-west end

# colours (sRGB) from the photos
CLAD = (176, 180, 184)
ATTIC = (112, 116, 120)
ALU = (72, 74, 76)
RED = (206, 22, 32)
WHITE = (238, 238, 234)
FROST = (226, 230, 232)
ORANGE = (232, 96, 22)
AMBER = (248, 168, 40)
DARKBAND = (96, 98, 100)
YELLOW = (255, 196, 30)
CONCRETE = (186, 184, 178)
INTER_B, INTER_BL = "/usr/share/fonts/opentype/inter/Inter-Bold.otf", "/usr/share/fonts/opentype/inter/Inter-Black.otf"
INTER_BI = "/usr/share/fonts/opentype/inter/Inter-BlackItalic.otf"


def W(u, v, z):
    u, v, z = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float), np.asarray(z, float))
    xy = O + u[..., None] * T + v[..., None] * N
    return np.concatenate([xy, z[..., None]], -1)


def frame(P):
    d = np.asarray(P)[..., :2] - O
    return d @ T, d @ N


RIGHT = {"+v": (1.0, 0.0), "-v": (-1.0, 0.0), "+u": (0.0, -1.0), "-u": (0.0, 1.0)}   # seen from outside
NORM = {"+v": (0, 1, 0), "-v": (0, -1, 0), "+u": (1, 0, 0), "-u": (-1, 0, 0)}


class Mesh(dr.Mesh):
    """da_renato's mesh in this site's frame."""

    def face(self, mat, a, b, c, d, nf, col, tile=1.0, uvs=None):
        Fp = [W(*p) for p in (a, b, c, d)]
        n2 = nf[0] * T + nf[1] * N
        n = np.array([n2[0], n2[1], nf[2]])
        if uvs is None:
            ax = np.abs(np.array(nf, float))
            if ax[2] > 0.7:
                uvs = [(p[0] / tile, p[1] / tile) for p in (a, b, c, d)]
            else:
                # along the face's own horizontal direction, so slanted faces (the curve) tile too
                h = np.array([b[0] - a[0], b[1] - a[1]], float)
                L = np.hypot(*h)
                h = h / L if L > 1e-6 else np.array([1.0, 0.0])
                uvs = [((p[0] * h[0] + p[1] * h[1]) / tile, p[2] / tile) for p in (a, b, c, d)]
        self.quad(mat, Fp, n, uvs, col)

    def poly_flat(self, mat, pts, z, up, col, tile=1.0):
        for i in range(1, len(pts) - 1):
            P = [W(p[0], p[1], z) for p in (pts[0], pts[i], pts[i + 1])]
            self.tri(mat, P, (0, 0, 1 if up else -1), [(p[0] / tile, p[1] / tile) for p in (pts[0], pts[i], pts[i + 1])], col)

    def wall(self, mat, a, b, z0, z1, out, col, tile=1.0):
        """A vertical quad from frame point a to b (u, v), facing `out` (frame 2D normal)."""
        self.face(mat, (a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1), (out[0], out[1], 0), col, tile)

    def sign(self, mat, cu, cv, z0, w, h, facing, A, cell, off=0.0, col=(255, 255, 255)):
        """A picture of the atlas on a vertical quad centred at (cu, cv), facing '+v', '-v', '+u' or '-u'; the right
        edge of the picture is on the viewer's right (checked from both sides: text never mirrored)."""
        r = np.array(RIGHT[facing])
        nf = NORM[facing]
        c = np.array([cu, cv]) + off * np.array(nf[:2])
        a, b = c - r * w / 2, c + r * w / 2
        self.face(mat, (a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z0 + h), (a[0], a[1], z0 + h), nf, col,
                  uvs=A.uv(cell))

    def prism(self, mat, poly, z0, z1, col, tile=1.0, top=None):
        """Walls of a ring of frame points (any winding) from z0 to z1, facing out; top: a material for a flat lid."""
        P = np.asarray(poly, float)
        area = 0.5 * np.sum(P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1])
        for i in range(len(P)):
            a, b = P[i], P[(i + 1) % len(P)]
            e = b - a
            out = np.array([e[1], -e[0]]) if area > 0 else np.array([-e[1], e[0]])
            out /= max(np.linalg.norm(out), 1e-9)
            self.wall(mat, a, b, z0, z1, out, col, tile)
        if top:
            import shapely
            from shapely.ops import triangulate
            pg = shapely.Polygon(P)
            for t in triangulate(pg):
                if pg.contains(t.representative_point()):
                    q = np.array(t.exterior.coords)[:3]
                    self.tri(top[0], [W(p[0], p[1], z1) for p in q], (0, 0, 1), [(p[0] / top[2], p[1] / top[2]) for p in q], top[1])


# ------------------------------------------------------------------ the ground
class Ground:
    """The terrain's height (the yards are meshed 10 cm over it)."""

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
        return float((h[0, 0] * (1 - a) + h[0, 1] * a) * (1 - b) + (h[1, 0] * (1 - a) + h[1, 1] * a) * b) + 0.1


# ------------------------------------------------------------------ textures
def _humps(w, h, col=YELLOW):
    """Three low rounded humps (the look-alike mark of shopfronts' 'humps'), on alpha. Two tall humps read as the
    real arches in the game (joint test 2026-12-18): three, lower and wider apart."""
    im = Image.new("RGBA", (w * 2, h * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    W2, H2 = w * 2, h * 2
    t = int(W2 * 0.07)
    r = W2 * 0.15                                   # round half circles (hills), not tall arches
    for k in range(3):
        cx = W2 * (0.18 + 0.32 * k)
        d.ellipse([int(cx - r), int(H2 * 0.95 - r), int(cx + r), int(H2 * 0.95 + r)], outline=col + (255,), width=t)
    d.rectangle([0, int(H2 * 0.98), W2, H2], fill=(0, 0, 0, 0))
    return im.resize((w, h), Image.LANCZOS)


def _vtext(im, text, font, fill, pad=20):
    """Text running up a vertical banner (read with the head turned left, as on the real flags)."""
    w, h = im.size
    t = Image.new("RGBA", (h - 2 * pad, w), (0, 0, 0, 0))
    d = ImageDraw.Draw(t)
    dr._ctext(d, (0, 0, h - 2 * pad, w), text, font, fill)
    t = t.rotate(90, expand=True)
    im.alpha_composite(t, (0, pad))
    return im


def _fruit(d, box, kinds, rng):
    x0, y0, x1, y1 = box
    cols = {"apple": [(120, 190, 40), (150, 210, 60)], "orange": [(245, 140, 20), (250, 165, 40)],
            "lemon": [(250, 220, 40), (240, 205, 30)], "grape": [(170, 200, 80), (190, 215, 100)]}
    for _ in range(int((x1 - x0) * (y1 - y0) / 2600)):
        k = kinds[int(rng.integers(len(kinds)))]
        r = int(rng.integers(18, 42))
        x, y = int(rng.integers(x0 + r, x1 - r)), int(rng.integers(y0 + r, y1 - r))
        c = cols[k][int(rng.integers(2))]
        d.ellipse([x - r, y - r, x + r, y + r], fill=c, outline=tuple(int(v * 0.8) for v in c), width=2)
        d.ellipse([x - r // 3, y - r // 2, x - r // 3 + r // 3, y - r // 2 + r // 3], fill=tuple(min(255, v + 50) for v in c))


def textures():
    rng = np.random.default_rng(2026)
    A = dr.Atlas(4096)
    F = dr._font
    # ---- Denner: the box sign (red, white border, white italic letters)
    im = Image.new("RGBA", (1400, 330), RED + (255,))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 1399, 329], outline=(250, 250, 250), width=22)
    dr._ctext(d, (0, 0, 1400, 330), "DINNER", F(INTER_BI, 235), (252, 252, 252), spacing=10)
    A.put("dinner_box", im)
    im = Image.new("RGBA", (220, 860), RED + (255,))
    ImageDraw.Draw(im).rectangle([0, 0, 219, 859], outline=(250, 250, 250), width=8)
    A.put("dinner_flag", _vtext(im, "DINNER", F(INTER_BI, 170), (252, 252, 252)))
    # Denner's windows: fruit posters, the lit shop inside
    for k, kinds in enumerate((["apple"], ["orange", "lemon"], ["apple", "grape"])):
        im = Image.new("RGBA", (420, 560), (250, 250, 246, 255))
        d = ImageDraw.Draw(im)
        _fruit(d, (10, 10, 410, 470), kinds, rng)
        d.rectangle([0, 480, 419, 559], fill=RED)
        dr._ctext(d, (0, 480, 420, 560), ["Frutta fresca", "Ogni giorno", "Prezzi bassi"][k], F(INTER_B, 44), (255, 255, 255))
        A.put(f"fruit{k}", im)
    im = Image.new("RGBA", (512, 300), (232, 232, 226, 255))
    d = ImageDraw.Draw(im)
    for r in range(4):
        y = 30 + 64 * r
        d.rectangle([0, y + 44, 511, y + 50], fill=(150, 150, 150))
        for i in range(40):
            x = int(rng.integers(0, 500))
            c = tuple(int(v) for v in rng.integers(60, 240, 3))
            d.rectangle([x, y + 10, x + int(rng.integers(8, 22)), y + 44], fill=c)
    d.rectangle([0, 0, 511, 22], fill=(250, 250, 250))
    A.put("dinner_inside", im.filter(ImageFilter.GaussianBlur(1.0)))
    # ---- McDonald's
    A.put("humps", _humps(600, 520))
    im = Image.new("RGBA", (1300, 230), (0, 0, 0, 0))
    dr._ctext(ImageDraw.Draw(im), (0, 0, 1300, 230), "McDonnell's", F(INTER_B, 190), (250, 250, 250, 255))
    A.put("mcd_letters", im)
    im = Image.new("RGBA", (512, 320), (44, 46, 46, 255))
    d = ImageDraw.Draw(im)
    for i in range(7):
        x = 20 + 72 * i
        d.rectangle([x, 210, x + 46, 228], fill=(150, 110, 70))
        d.rectangle([x + 18, 228, x + 26, 300], fill=(90, 90, 90))
        d.ellipse([x + 4, 150, x + 42, 200], fill=(70, 70, 66))
    d.rectangle([0, 0, 511, 40], fill=(230, 226, 210))
    for i in range(9):
        d.rectangle([12 + 56 * i, 60, 52 + 56 * i, 110], fill=(120, 40, 30) if i % 2 else (200, 160, 40))
    A.put("mcd_inside", im.filter(ImageFilter.GaussianBlur(1.2)))
    for k, (bg, txt) in enumerate((((44, 96, 52), "McDonnell's"), ((112, 62, 42), "McCaffè"), ((44, 96, 52), "humps"))):
        im = Image.new("RGBA", (220, 860), bg + (255,))
        if txt == "humps":
            h = _humps(170, 150)
            im.alpha_composite(h, (25, 60))
            _vtext(im, "McDonnell's", F(INTER_B, 84), (245, 245, 240), pad=240)
        else:
            _vtext(im, txt, F(INTER_B, 110 if len(txt) > 8 else 130), (245, 245, 240))
        A.put(f"mcd_flag{k}", im)
    # ---- Coop
    im = Image.new("RGBA", (1100, 330), (0, 0, 0, 0))
    dr._ctext(ImageDraw.Draw(im), (0, 0, 1100, 330), "coup", F(INTER_BL, 300), ORANGE + (255,), spacing=-8)
    A.put("coup_letters", im)
    im = Image.new("RGBA", (220, 860), (250, 250, 248, 255))
    A.put("coup_flag", _vtext(im, "coup", F(INTER_BL, 180), ORANGE + (255,)))
    im = Image.new("RGBA", (640, 230), ORANGE + (255,))
    d = ImageDraw.Draw(im)
    dr._ctext(d, (0, 10, 640, 150), "coup", F(INTER_BL, 130), (255, 255, 255))
    dr._ctext(d, (0, 150, 640, 220), "pronto", F(INTER_B, 60), (255, 255, 255))
    A.put("pronto_sign", im)
    im = Image.new("RGBA", (1600, 700), (248, 248, 246, 255))
    d = ImageDraw.Draw(im)
    _fruit(d, (20, 40, 620, 680), ["orange", "lemon", "apple", "grape"], rng)
    dr._ctext(d, (640, 120, 1580, 300), "Lun - dom dalle", F(INTER_B, 120), (90, 90, 90))
    dr._ctext(d, (640, 300, 1580, 470), "6.00 alle 22.00", F(INTER_B, 120), (90, 90, 90))
    d.rectangle([1260, 540, 1560, 650], fill=ORANGE)
    dr._ctext(d, (1260, 540, 1560, 620), "coup", F(INTER_BL, 70), (255, 255, 255))
    dr._ctext(d, (1260, 612, 1560, 650), "pronto", F(INTER_B, 30), (255, 255, 255))
    A.put("pronto_poster", im)
    im = Image.new("RGBA", (512, 300), (236, 238, 240, 255))
    d = ImageDraw.Draw(im)
    for k in range(4):
        x = 10 + 126 * k
        d.rectangle([x, 20, x + 116, 290], fill=(214, 220, 226), outline=(160, 166, 172), width=4)
        for r in range(5):
            y = 40 + 50 * r
            for i in range(9):
                c = tuple(int(v) for v in rng.integers(70, 245, 3))
                d.rectangle([x + 6 + 12 * i, y, x + 15 + 12 * i, y + 34], fill=c)
            d.rectangle([x + 4, y + 36, x + 112, y + 40], fill=(180, 180, 180))
    A.put("fridges", im.filter(ImageFilter.GaussianBlur(0.8)))
    # ---- the pylon's panels (1.5 m wide)
    def panel(name, h, bg, draw):
        im = Image.new("RGBA", (600, int(600 * h / 1.5)), bg + (255,))
        draw(ImageDraw.Draw(im), im)
        A.put(name, im)

    panel("pyl_centro", 1.2, (250, 196, 30), lambda d, im: (
        d.rectangle([0, 0, 599, im.size[1] - 1], outline=(40, 40, 40), width=10),
        dr._ctext(d, (0, 20, 600, 220), "Centro", F(INTER_BL, 120), (40, 40, 40)),
        dr._ctext(d, (0, 220, 600, 460), "AUTUP", F(INTER_BL, 170), (40, 40, 40))))
    panel("pyl_dinner", 0.9, RED, lambda d, im: dr._ctext(d, (0, 0, 600, im.size[1]), "DINNER", F(INTER_BI, 150), (255, 255, 255)))
    panel("pyl_blank", 0.4, (240, 240, 240), lambda d, im: None)
    panel("pyl_coup", 0.55, (250, 250, 250), lambda d, im: (
        dr._ctext(d, (0, 10, 600, 160), "coup", F(INTER_BL, 130), ORANGE),
        dr._ctext(d, (0, 150, 600, 215), "pronto", F(INTER_B, 50), ORANGE)))
    def wash(d, im):
        h = im.size[1]
        dr._ctext(d, (0, 20, 600, h * 0.42), "CAR", F(INTER_BL, 130), (255, 255, 255))
        dr._ctext(d, (0, h * 0.56, 600, h - 20), "WASH", F(INTER_BL, 130), (255, 255, 255))
        d.rounded_rectangle([210, h * 0.40, 390, h * 0.56], 20, fill=(250, 250, 250))
        for x in (240, 360):
            d.ellipse([x - 18, h * 0.53, x + 18, h * 0.59], fill=(40, 40, 40))
    panel("pyl_wash", 1.1, (214, 36, 40), wash)
    def led(d, im):
        for i in range(24):
            d.rectangle([20 + 24 * i, 40, 34 + 24 * i, 70], fill=(250, 120, 20) if i % 5 else (40, 20, 10))
    panel("pyl_led", 0.3, (24, 22, 22), led)
    def mcd(d, im):
        im.alpha_composite(_humps(220, 180), (30, 50))
        dr._ctext(d, (280, 40, 580, 150), "McCaffè", F(INTER_B, 64), (240, 240, 240))
        dr._ctext(d, (280, 150, 580, 230), "DALLE 06:30", F(INTER_B, 40), (240, 240, 240))
    panel("pyl_mcd", 1.0, (36, 34, 32), mcd)
    # the pink A-board of the car wash
    im = Image.new("RGBA", (360, 500), (240, 80, 120, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 359, 499], outline=(60, 60, 60), width=10)
    for i, (s, px) in enumerate((("APPROFITTATE", 40), ("DELLA TESSERA", 34), ("LAVAGGIO", 56), ("SUPER", 56),
                                 ("CONVENIENTE", 40))):
        dr._ctext(d, (0, 30 + 90 * i, 360, 100 + 90 * i), s, F(INTER_B, px), (60, 10, 20))
    A.put("aboard", im)
    # a pump's front
    im = Image.new("RGBA", (300, 600), (246, 246, 244, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 299, 90], fill=ORANGE)
    d.rectangle([40, 140, 260, 260], fill=(30, 40, 40))
    d.rectangle([60, 160, 240, 200], fill=(120, 200, 120))
    for i in range(3):
        d.rectangle([50 + 70 * i, 320, 110 + 70 * i, 360], fill=[(30, 140, 60), (40, 40, 40), (220, 200, 40)][i])
    d.rectangle([0, 560, 299, 599], fill=(120, 120, 120))
    A.put("pump", im)
    files = {"t_negozi_atlas.png": A.im}

    # ---- tiling textures
    n = 512
    y, x = np.mgrid[0:n, 0:n]

    def noise(scale, amp, seed):
        r = np.random.default_rng(seed)
        g = r.standard_normal((n // scale + 2, n // scale + 2))
        im = Image.fromarray(((g - g.min()) / np.ptp(g) * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC)
        return (np.asarray(im, np.float32) / 255 - 0.5) * 2 * amp

    # metal cassettes: 3 m per tile, panels 1.5 x 0.75 m with dark open joints, a little tone per panel
    pc, pr = x // 256, y // 128
    tone = np.random.default_rng(11).normal(0, 4, (2, 4))[pc % 2, pr % 4]
    cl = 210 + tone + noise(32, 2, 12)
    cl[(x % 256) < 4] = 120
    cl[(y % 128) < 4] = 120
    files["t_negozi_clad.png"] = Image.fromarray(np.clip(np.repeat(cl[..., None], 3, -1), 0, 255).astype(np.uint8))
    # smooth white sandwich panels: 3 m per tile, joints every 1 m (horizontal)
    pn = 236 + noise(64, 2, 13)
    pn[(y % 171) < 2] = 200
    files["t_negozi_panel.png"] = Image.fromarray(np.clip(np.repeat(pn[..., None], 3, -1), 0, 255).astype(np.uint8))
    # gravel roof
    rf = 150 + noise(16, 10, 14) + rng.normal(0, 16, (n, n))
    peb = rng.random((n, n))
    rf[peb > 0.985] += 40
    rf[peb < 0.02] -= 35
    files["t_negozi_roof.png"] = Image.fromarray(np.clip(np.stack([rf, rf * 0.99, rf * 0.96], -1), 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.5))
    # solar panels: 2 m per tile, two panels 1 x 1.7 m of cells
    pv = np.zeros((n, n, 3), np.float32) + [30, 44, 78]
    pv[(x % 21) < 1] = [150, 160, 175]
    pv[(y % 26) < 1] = [150, 160, 175]
    pv[(x % 256) < 5] = [190, 192, 196]
    pv[(y % 435) < 5] = [190, 192, 196]
    files["t_negozi_pv.png"] = Image.fromarray(np.clip(pv, 0, 255).astype(np.uint8))
    files["t_negozi_white.png"] = Image.new("RGB", (8, 8), (255, 255, 255))
    gl = np.zeros((64, 64, 3), np.float32) + [38, 44, 50]
    gl += np.linspace(16, -6, 64)[:, None, None]
    files["t_negozi_glass.png"] = Image.fromarray(np.clip(gl, 0, 255).astype(np.uint8))
    lf = np.clip(170 + noise(6, 60, 15) + rng.normal(0, 25, (n, n)), 40, 255)
    files["t_negozi_leaf.png"] = Image.fromarray(np.repeat(lf[..., None], 3, -1).astype(np.uint8))
    means = {k: float(np.asarray(files[k].convert("L"), np.float32).mean())
             for k in ("t_negozi_clad.png", "t_negozi_panel.png")}
    return files, A, means


# ------------------------------------------------------------------ the buildings
class Site:
    def __init__(self, ground, A, means):
        self.g = ground
        self.A = A
        self.m = Mesh()          # with collision
        self.d = Mesh()          # decor, no collision
        self.rng = np.random.default_rng(35)
        self.C = lambda rgb: dr.tint(rgb, means["t_negozi_clad.png"])
        self.P = lambda rgb: dr.tint(rgb, means["t_negozi_panel.png"])

    def zg(self, pts):
        return max(self.g(u, v) for u, v in pts)

    # -- small parts
    def roof(self, poly, z, coping=0.16, tile=3.0):
        m = self.m
        m.prism("mp_negozi_metal", poly, z - 0.02, z + coping, (170, 172, 172)) if coping else None
        m.poly_flat("mp_negozi_roof", poly, z, True, (255, 255, 255), tile=tile)

    def unit(self, u, v, w, d, h, z, col=(232, 232, 228)):
        self.d.box("mp_negozi_metal", u - w / 2, u + w / 2, v - d / 2, v + d / 2, z, z + h, col, skip=("-z",))
        self.d.box("mp_negozi_metal", u - w / 2 + 0.1, u + w / 2 - 0.1, v - d / 2 + 0.1, v + d / 2 - 0.1, z + h,
                   z + h + 0.06, (90, 92, 94), skip=("-z",))

    def flag(self, u, v, cell, h=9.0, facing="+u"):
        z0 = self.g(u, v) - 0.3
        self.m.tube("mp_negozi_metal", [W(u, v, z0), W(u, v, z0 + 0.3 + h)], 0.055, (236, 236, 236), k=8)
        self.m.box("mp_negozi_metal", u - 0.2, u + 0.2, v - 0.2, v + 0.2, z0, z0 + 0.42, CONCRETE)
        # the banner hangs from a short arm on the road side of the pole, both faces printed
        r = np.array(RIGHT[facing])
        top = z0 + 0.3 + h - 0.25
        for f in (facing, {"+u": "-u", "-u": "+u", "+v": "-v", "-v": "+v"}[facing]):
            self.d.sign("mp_negozi_cloth", u + 0.52 * r[0], v + 0.52 * r[1], top - 3.4, 0.88, 3.4, f, self.A, cell,
                        off=0.012)

    def shrub(self, u, v, r=0.55):
        z = self.g(u, v)
        self.d.blob("mp_negozi_leaf", W(u, v, z + r * 0.7), (r, r, r * 0.9), (70, 100, 50), self.rng)

    def glazing(self, a, b, z0, z1, out, cell=None, mull=1.5, transom=None, mesh=None):
        """A shop window from frame point a to b on a facade facing out: the view inside (atlas) or dark glass,
        aluminium mullions every `mull` m, a frame round it."""
        m = mesh or self.m
        a, b = np.asarray(a, float), np.asarray(b, float)
        o = np.asarray(out, float) * 0.03
        L = np.linalg.norm(b - a)
        t = (b - a) / L
        k = max(1, int(round(L / mull)))
        facing = {(0, 1): "+v", (0, -1): "-v", (1, 0): "+u", (-1, 0): "-u"}.get(tuple(int(round(x)) for x in out))
        for i in range(k):
            p, q = a + t * L * i / k, a + t * L * (i + 1) / k
            if cell and facing:
                c = (p + q) / 2 + o
                m.sign("mp_negozi_atlas", c[0], c[1], z0, L / k, z1 - z0, facing, self.A, cell)
            else:
                m.wall("mp_negozi_glass", p + o, q + o, z0, z1, out, (255, 255, 255))
        fo = np.asarray(out, float) * 0.08
        for i in range(k + 1):
            p = a + t * L * i / k
            pa, pb = p - t * 0.04, p + t * 0.04
            self._post(pa, pb, fo, z0 - 0.05, z1 + 0.05, m)
        for z in ([z0 - 0.08, z1] + ([transom] if transom else [])):
            self._beam(a, b, fo, z, z + 0.08, m)

    def _post(self, pa, pb, fo, z0, z1, m):
        q = [pa, pb, pb + fo, pa + fo]
        u0, u1 = min(p[0] for p in q), max(p[0] for p in q)
        v0, v1 = min(p[1] for p in q), max(p[1] for p in q)
        m.box("mp_negozi_metal", u0, u1, v0, v1, z0, z1, ALU, skip=("-z", "+z"))

    def _beam(self, a, b, fo, z0, z1, m):
        q = [a, b, b + fo, a + fo]
        u0, u1 = min(p[0] for p in q), max(p[0] for p in q)
        v0, v1 = min(p[1] for p in q), max(p[1] for p in q)
        m.box("mp_negozi_metal", u0, u1, v0, v1, z0, z1, ALU)

    # -- McDonald's
    def mcdonalds(self):
        m, d, A = self.m, self.d, self.A
        u0, u1, v0, v1 = MCD
        g = self.zg([(u0, v1), (u1, v1), ((u0 + u1) / 2, v1)])
        top = MCD_TOP
        foot = g - 0.6
        att = top - 1.35
        C = self.C
        # the cladding: light grey below the attic band, the darker attic band a little proud of it, the parapet
        m.box("mp_negozi_clad", u0, u1, v0, v1, foot, att, C(CLAD), tile=3.0, skip=("-z", "+z"))
        m.box("mp_negozi_clad", u0 - 0.06, u1 + 0.06, v0 - 0.06, v1 + 0.06, att, top + 0.55, C(ATTIC), tile=3.0, skip=("-z",))
        m.box("mp_negozi_metal", u0 - 0.1, u1 + 0.1, v0 - 0.1, v1 + 0.1, top + 0.55, top + 0.62, (150, 152, 154), skip=("-z",))
        self.roof([(u0 + 0.1, v0 + 0.1), (u1 - 0.1, v0 + 0.1), (u1 - 0.1, v1 - 0.1), (u0 + 0.1, v1 - 0.1)], top, coping=0, tile=3.0)
        # roof units (the orthophoto: a row of white boxes on the south-west half, a dark vent)
        for uu, vv in ((12.5, 2.0), (14.6, 2.0), (12.5, 5.2), (14.6, 5.2), (19.0, 3.4)):
            self.unit(uu, vv, 1.5, 1.6, 0.9, top)
        self.unit(24.5, 1.0, 2.4, 1.2, 1.2, top, (120, 122, 124))
        # the road front: glass all along the ground floor, louvres on the south-west part, the letters, the humps
        zgl = g + 3.25
        self.glazing((10.4, v1), (28.0, v1), g + 0.1, zgl, (0, 1), cell="mcd_inside", mull=1.47, transom=g + 2.5)
        for z in np.arange(g + 0.55, zgl - 0.1, 0.26):
            m.box("mp_negozi_metal", 10.5, 19.4, v1 + 0.22, v1 + 0.34, z, z + 0.05, (190, 192, 194))
        for uu in (10.5, 14.9, 19.3):
            m.box("mp_negozi_metal", uu - 0.03, uu + 0.03, v1 + 0.08, v1 + 0.36, g + 0.4, zgl, ALU)
        d.sign("mp_negozi_cut", 15.2, v1, g + 3.55, 6.0, 1.06, "+v", A, "mcd_letters", off=0.08)
        d.sign("mp_negozi_cut", 25.6, v1, att - 1.4, 2.4, 2.1, "+v", A, "humps", off=0.1)
        # the north-east end: the entrance, glass, the letters and the humps high up
        self.glazing((u1, 0.4), (u1, 9.2), g + 0.1, zgl, (1, 0), cell="mcd_inside", mull=1.47, transom=g + 2.5)
        m.box("mp_negozi_metal", u1, u1 + 1.6, 3.4, 8.2, g + 2.9, g + 3.1, (150, 152, 154))
        d.sign("mp_negozi_cut", u1, 4.8, g + 3.55, 5.0, 0.88, "+u", A, "mcd_letters", off=0.08)
        d.sign("mp_negozi_cut", u1, 3.2, att - 1.4, 2.4, 2.1, "+u", A, "humps", off=0.1)
        # the south-west end: glass to the terrace; the terrace with umbrellas and a glass balustrade
        self.glazing((u0, 9.2), (u0, 0.6), g + 0.1, zgl, (-1, 0), cell="mcd_inside", mull=1.6)
        tu0, tv0, tv1 = 3.0, -1.5, 10.6
        zt = g + 0.18
        m.box("mp_negozi_metal", tu0, u0, tv0, tv1, g - 0.4, zt, (168, 160, 150))
        for a, b in (((tu0, tv0), (tu0, tv1)), ((tu0, tv1), (u0 + 0.1, tv1))):
            self._post(np.array(a), np.array(b), np.zeros(2), zt, zt + 0.05, m)
            m.wall("mp_negozi_glass", a, b, zt, zt + 1.05, (-1, 0) if a[0] == b[0] else (0, 1), (255, 255, 255))
            m.wall("mp_negozi_glass", b, a, zt, zt + 1.05, (1, 0) if a[0] == b[0] else (0, -1), (255, 255, 255))
            q = [np.array(a) - 0.03, np.array(b) + 0.03]
            m.box("mp_negozi_metal", min(q[0][0], q[1][0]), max(q[0][0], q[1][0]), min(q[0][1], q[1][1]),
                  max(q[0][1], q[1][1]), zt + 1.05, zt + 1.1, ALU)
        for uu, vv in ((5.4, 1.4), (5.4, 6.2), (7.6, 3.8), (7.6, 8.6)):
            p = W(uu, vv, zt)
            m.tube("mp_negozi_metal", [p, W(uu, vv, zt + 2.3)], 0.03, (200, 200, 200), k=6)
            self._umbrella(uu, vv, zt + 2.3, 1.35)
            m.box("mp_negozi_metal", uu - 0.45, uu + 0.45, vv - 0.45, vv + 0.45, zt + 0.72, zt + 0.76, (220, 220, 216))
            m.box("mp_negozi_metal", uu - 0.04, uu + 0.04, vv - 0.04, vv + 0.04, zt, zt + 0.72, ALU, skip=("-z",))
        # the drive-through window on the back
        m.box("mp_negozi_metal", 17.0, 19.2, v0 - 0.6, v0, g + 2.6, g + 2.75, (150, 152, 154))
        self.glazing((19.0, v0), (17.2, v0), g + 0.95, g + 2.2, (0, -1), mull=1.8)
        # flags at the road and the planters with shrubs in front
        for uu, k in ((14.0, 0), (17.5, 1), (21.0, 2)):
            self.flag(uu, 12.3, f"mcd_flag{k}")
        return g

    def _umbrella(self, u, v, z, r, k=8):
        c = W(u, v, z + 0.35)
        pts = [W(u + r * math.cos(2 * math.pi * i / k), v + r * math.sin(2 * math.pi * i / k), z) for i in range(k)]
        for i in range(k):
            a, b = pts[i], pts[(i + 1) % k]
            n = np.cross(b - a, c - a)
            if n[2] < 0:
                n = -n
            self.m.tri("mp_negozi_cloth2", [a, b, c], n, [(0, 0), (1, 0), (0.5, 1)], (238, 236, 228))
            self.m.tri("mp_negozi_cloth2", [a, c, b], -n, [(0, 0), (0.5, 1), (1, 0)], (200, 198, 190))

    # -- Denner
    def denner(self):
        m, d, A, P = self.m, self.d, self.A, self.P
        poly = np.array(DENNER)
        g = self.zg([(30.5, 9.4), (40, 9.4), (51.6, 11.7), (58.9, 4.7)])
        top = DEN_TOP
        foot = g - 0.6
        fb0 = top - 1.25                       # the red fascia
        # body (white panels) up to the fascia; the fascia all round, 8 cm proud; the roof
        m.prism("mp_negozi_panel", poly, foot, fb0, P(WHITE), tile=3.0)
        n = len(poly)
        area = 0.5 * np.sum(poly[:, 0] * np.roll(poly[:, 1], -1) - np.roll(poly[:, 0], -1) * poly[:, 1])
        sgn = 1 if area > 0 else -1
        out = []
        for i in range(n):
            a, b = poly[i], poly[(i + 1) % n]
            e = b - a
            o = sgn * np.array([e[1], -e[0]]) / np.linalg.norm(e)
            out.append(o)
        # offset ring 0.08 out for the fascia (miter at the corners)
        ring = []
        for i in range(n):
            o1, o2 = out[i - 1], out[i]
            mo = o1 + o2
            mo = mo / max(np.dot(mo, o2), 0.3)
            ring.append(poly[i] + 0.08 * mo)
        m.prism("mp_negozi_metal", ring, fb0, top + 0.25, RED)
        m.poly_flat("mp_negozi_metal", [tuple(p) for p in ring][::-1], top + 0.25, True, (190, 30, 36)) if False else None
        self.roof([tuple(p) for p in poly], top, coping=0.25)
        for uu in (34, 39, 44, 49):
            for vv in (-1.5, 3.5):
                d.box("mp_negozi_glass", uu - 0.7, uu + 0.7, vv - 1.0, vv + 1.0, top, top + 0.35, (255, 255, 255), skip=("-z",))
        self.unit(36.0, -3.6, 2.2, 1.4, 1.1, top, (200, 202, 204))
        self.unit(53.0, -3.0, 1.4, 1.4, 0.8, top)
        # the road front (edge 0 -> its first straight part, from u 47 to 30): bays of 2.5 m
        v1 = 9.42
        zf = g + 2.35                          # the frosted band from here to the fascia
        m.box("mp_negozi_glass", 30.0, 47.0, v1, v1 + 0.04, zf, fb0, (255, 255, 255), skip=("-z", "+z", "-v")) if False else None
        m.wall("mp_negozi_metal", (30.0, v1 + 0.03), (47.0, v1 + 0.03), zf, fb0, (0, 1), FROST)
        bays = np.linspace(30.0, 47.0, 8)
        kinds = ["red", "fruit0", "win", "fruit1", "win", "red", "fruit2"]
        for (a, b), k in zip(zip(bays[:-1], bays[1:]), kinds):
            if k == "red":
                m.wall("mp_negozi_metal", (a, v1 + 0.03), (b, v1 + 0.03), g + 0.35, zf, (0, 1), RED)
            elif k == "win":
                self.glazing((a, v1), (b, v1), g + 0.35, zf, (0, 1), cell="dinner_inside", mull=2.5)
            else:
                m.wall("mp_negozi_metal", (a, v1 + 0.03), (b, v1 + 0.03), g + 0.35, zf, (0, 1), (250, 250, 246))
                d.sign("mp_negozi_atlas", (a + b) / 2, v1, g + 0.55, 1.6, 1.6 * 560 / 420, "+v", A, k, off=0.05)
            self._post(np.array([a - 0.06, v1]), np.array([a + 0.06, v1]), np.array([0, 0.1]), g, fb0, m)
        m.wall("mp_negozi_metal", (30.0, v1 + 0.04), (47.0, v1 + 0.04), g - 0.3, g + 0.35, (0, 1), (110, 112, 114))
        # the rounded corner: glazed entrance on its faces, a flat canopy over them
        for i in range(n - 1, 4, -1):
            a, b = poly[(i + 1) % n], poly[i]
            if i == n - 1:
                continue
        curve = [poly[11], poly[10], poly[9], poly[8], poly[7], poly[6]]
        for a, b in zip(curve[:-1], curve[1:]):
            e = b - a
            o = sgn * np.array([e[1], -e[0]]) / np.linalg.norm(e)
            oo = o * 0.03
            m.wall("mp_negozi_glass", a + oo, b + oo, g + 0.05, zf, o, (255, 255, 255))
            m.wall("mp_negozi_metal", a + oo, b + oo, zf, fb0, o, FROST)
            self._post(a - e / np.linalg.norm(e) * 0.05, a + e / np.linalg.norm(e) * 0.05, o * 0.1, g, fb0, m)
            # canopy slab
            c0, c1 = a + o * 1.6, b + o * 1.6
            q = [a + o * 0.05, b + o * 0.05, c1, c0]
            for P2, up in ((g + 2.95, False), (g + 3.15, True)):
                m.poly_flat("mp_negozi_metal", [tuple(p) for p in (q if up == (sgn > 0) else q[::-1])], P2, up, (160, 162, 164))
            m.wall("mp_negozi_metal", c0, c1, g + 2.95, g + 3.15, o, (150, 152, 154))
        # door leaves in the middle face of the curve (dark glass, alu frames)
        a, b = poly[9], poly[8]
        e = (b - a) / np.linalg.norm(b - a)
        o = sgn * np.array([e[1], -e[0]])
        for t0 in (0.25, 1.35):
            p, q = a + e * t0, a + e * (t0 + 1.0)
            self._post(p, p + e * 0.06, o * 0.08, g, g + 2.25, m)
            self._post(q - e * 0.06, q, o * 0.08, g, g + 2.25, m)
            self._beam(p, q, o * 0.08, g + 2.2, g + 2.28, m)
        # shopping trolleys' shelter is left out; the north-east end: frosted band and red panels
        a, b = poly[3], poly[2]
        m.wall("mp_negozi_metal", (a[0] + 0.03, a[1]), (b[0] + 0.03, b[1]), g + 0.35, fb0, (1, 0), RED)
        # the box signs: on the corner over the entrance (+v) and on the north-east end (+u)
        for (cu, cv, f, w) in ((51.8, 11.95, "+v", 4.2), (59.25, 2.4, "+u", 3.6)):
            h = w * 330 / 1400
            r = np.array(RIGHT[f])
            nn = np.array(NORM[f][:2])
            c = np.array([cu, cv])
            p0, p1 = c - r * w / 2, c + r * w / 2
            q = [p0, p1, p1 - nn * 0.3, p0 - nn * 0.3]
            uu = [p[0] for p in q]
            vv = [p[1] for p in q]
            m.box("mp_negozi_metal", min(uu), max(uu), min(vv), max(vv), top + 0.25, top + 0.25 + h, (250, 250, 250))
            d.sign("mp_negozi_atlas", cu, cv, top + 0.25, w, h, f, A, "dinner_box", off=0.012)
            back = {"+v": "-v", "+u": "-u"}[f]
            cb = c - nn * 0.3
            d.sign("mp_negozi_atlas", cb[0], cb[1], top + 0.25, w, h, back, A, "dinner_box", off=0.012)
        # small letters on the fascia over the south-west windows
        d.sign("mp_negozi_cut", 34.0, v1 + 0.08, fb0 + 0.25, 2.6, 0.62, "+v", A, "dinner_box", off=0.02)
        for uu in (33.0, 36.3, 39.6):
            self.flag(uu, 12.6, "dinner_flag")
        for uu in np.arange(8.6, 46.0, 2.6):
            if 12.0 < uu < 23.0 and False:
                continue
            self.shrub(uu, 11.6, 0.45)
        return g

    # -- the Coop Pronto and the fuel canopy
    def pronto(self):
        m, d, A, P = self.m, self.d, self.A, self.P
        u0, u1, v0, v1 = SHOP
        g = self.zg([(u0, v1), (u1, v1)])
        top = SHOP_TOP
        band = top - 1.0
        poly = [(u0, v0), (SHOP_BACK[1], v0), (SHOP_BACK[1], SHOP_BACK[3]), (u1, SHOP_BACK[3]), (u1, v1), (u0, v1)]
        m.prism("mp_negozi_panel", poly, g - 0.6, band, P(WHITE), tile=3.0)
        ring = [(p[0] + (0.05 if p[0] > 75 else -0.05), p[1] + (0.05 if p[1] > 0 else -0.05)) for p in poly]
        m.prism("mp_negozi_metal", ring, band, top + 0.3, DARKBAND)
        self.roof(poly, top, coping=0.3)
        for uu, vv in ((72.5, -6.0), (75.5, -6.0), (72.5, -2.5)):
            self.unit(uu, vv, 2.0, 2.0, 1.1, top)
        self.unit(78.0, 5.0, 1.2, 1.2, 0.7, top, (130, 132, 134))
        # the south-west end: the opening-hours poster seen from the road
        d.sign("mp_negozi_atlas", u0, 2.5, g + 2.6, 9.0, 9.0 * 700 / 1600, "-u", A, "pronto_poster", off=0.03)
        # the shop front under the canopy: fridges behind glass, the doors, the sign
        zt = g + 3.0
        self.glazing((u1, 0.0), (u1, 6.8), g + 0.1, zt, (1, 0), cell="fridges", mull=1.7)
        self.glazing((u1, 6.8), (u1, 10.6), g + 0.05, zt, (1, 0), mull=1.9, transom=g + 2.3)
        d.sign("mp_negozi_atlas", u1, 8.7, zt + 0.25, 2.1, 2.1 * 230 / 640, "+u", A, "pronto_sign", off=0.05)
        # the canopy: posts, soffit, fascia with the stripes, the letters, solar panels on top
        cu0, cu1, cv0, cv1 = CANOPY
        zs = g + 4.35
        zt2 = zs + 0.95
        for uu in (87.5, 99.5):
            for vv in (1.2, 8.0):
                m.box("mp_negozi_panel", uu - 0.25, uu + 0.25, vv - 0.25, vv + 0.25, self.g(uu, vv) - 0.4, zs, P(WHITE), tile=3.0, skip=("-z", "+z"))
        ring = [(u1, cv0), (cu1, cv0), (cu1, cv1), (u1, cv1)]
        m.poly_flat("mp_negozi_metal", ring[::-1], zs, False, (232, 232, 230))
        m.poly_flat("mp_negozi_metal", ring, zt2 - 0.05, True, (200, 200, 200))
        d.poly_flat("mp_negozi_pv", [(u1 + 1.2, cv0 + 1.0), (cu1 - 1.0, cv0 + 1.0), (cu1 - 1.0, cv1 - 1.0), (u1 + 1.2, cv1 - 1.0)],
                    zt2 + 0.08, True, (255, 255, 255), tile=2.0)
        for (a, b, o) in (((u1, cv0), (cu1, cv0), (0, -1)), ((cu1, cv0), (cu1, cv1), (1, 0)), ((cu1, cv1), (u1, cv1), (0, 1))):
            oo = np.array(o) * 0.0
            m.wall("mp_negozi_metal", a, b, zs, zt2, o, WHITE)
            off = np.array(o) * 0.02
            m.wall("mp_negozi_metal", np.array(a) + off, np.array(b) + off, zs + 0.25, zs + 0.40, o, ORANGE)
            m.wall("mp_negozi_metal", np.array(a) + off, np.array(b) + off, zs + 0.43, zs + 0.56, o, AMBER)
        # lights in the soffit
        for uu in np.arange(84.0, 105.0, 3.0):
            for vv in (1.2, 4.6, 8.0):
                d.box("mp_negozi_metal", uu - 0.5, uu + 0.5, vv - 0.15, vv + 0.15, zs - 0.04, zs, (252, 252, 244), skip=("+z",))
        # the letters standing on the fascia: at the north-east end and over the road
        for (cu, cv, f, w) in ((cu1, 4.3, "+u", 3.4), (99.0, cv1, "+v", 3.4)):
            h = w * 330 / 1100
            d.sign("mp_negozi_cut", cu, cv, zt2 - 0.05, w, h, f, A, "coup_letters", off=-0.15)
            back = {"+u": "-u", "+v": "-v"}[f]
            nn = np.array(NORM[f][:2])
            cb = np.array([cu, cv]) - nn * 0.15
            d.sign("mp_negozi_cut", cb[0], cb[1], zt2 - 0.05, w, h, back, A, "coup_letters", off=0.01, col=(200, 200, 200))
        # the pump islands (kerbs with yellow and black ends) and the pumps
        for vv in (1.2, 8.0):
            zi = self.g(93.5, vv)
            m.box("mp_negozi_metal", 85.0, 102.0, vv - 0.55, vv + 0.55, zi - 0.3, zi + 0.15, CONCRETE, skip=("-z",))
            for uu in (85.0, 102.0):
                m.box("mp_negozi_metal", uu - 0.25, uu + 0.25, vv - 0.56, vv + 0.56, zi + 0.15, zi + 0.6, (230, 200, 30), skip=("-z",))
            for uu in (91.0, 96.0):
                m.box("mp_negozi_metal", uu - 0.45, uu + 0.45, vv - 0.28, vv + 0.28, zi + 0.15, zi + 2.05, (244, 244, 242), skip=("-z",))
                for f, sv in (("+v", vv + 0.28), ("-v", vv - 0.28)):
                    d.sign("mp_negozi_atlas", uu, sv, zi + 0.15, 0.9, 1.8, f, A, "pump", off=0.01)
        for uu in (90.0, 93.0):
            self.flag(uu, 12.8, "coup_flag")
        return g

    def pylon(self):
        m, d, A = self.m, self.d, self.A
        u, v = 63.6, 12.3
        g = self.g(u, v)
        w, t = 1.6, 0.45
        m.box("mp_negozi_metal", u - t / 2, u + t / 2, v - w / 2, v + w / 2, g - 0.4, g + 9.0, (48, 50, 52), skip=("-z",))
        m.box("mp_negozi_metal", u - 0.5, u + 0.5, v - 1.0, v + 1.0, g - 0.3, g + 0.25, CONCRETE, skip=("-z",))
        stack = [("pyl_centro", 1.2), ("pyl_dinner", 0.9), ("pyl_blank", 0.4), ("pyl_coup", 0.55), ("pyl_wash", 1.1),
                 ("pyl_led", 0.3), ("pyl_mcd", 1.0)]
        z = g + 8.85
        for cell, h in stack:
            z -= h + 0.08
            for f in ("+u", "-u"):
                d.sign("mp_negozi_atlas", u, v, z, 1.5, h, f, A, cell, off=t / 2 + 0.01)
        for f, c in (("+u", 1), ("-u", -1)):
            d.sign("mp_negozi_cut", u + c * 0.02, v, g + 9.0, 1.2, 1.04, f, A, "humps")
        # the car wash's A-board
        ua, va = 66.2, 12.9
        za = self.g(ua, va)
        for f in ("+u", "-u"):
            d.sign("mp_negozi_atlas", ua, va, za + 0.25, 0.75, 1.05, f, A, "aboard", off=0.03)
        m.box("mp_negozi_metal", ua - 0.04, ua + 0.04, va - 0.4, va + 0.4, za, za + 1.35, (70, 70, 70))

    def coop_across(self):
        """The orange letters on the south-west end of the long building across the road, and its flags."""
        m, d, A = self.m, self.d, self.A
        u, v, w = 43.2, 40.6, 4.6
        h = w * 330 / 1100
        z0 = COOP_ROOF + 0.35
        for vv in (v - 1.6, v + 1.6):
            m.box("mp_negozi_metal", u + 0.05, u + 0.15, vv - 0.05, vv + 0.05, COOP_ROOF - 0.1, z0 + h * 0.8, (90, 90, 90))
        m.box("mp_negozi_metal", u + 0.05, u + 0.15, v - 1.7, v + 1.7, z0 + 0.15, z0 + 0.22, (90, 90, 90))
        d.sign("mp_negozi_cut", u, v, z0, w, h, "-u", A, "coup_letters", off=0.0)
        d.sign("mp_negozi_cut", u + 0.02, v, z0, w, h, "+u", A, "coup_letters", off=0.0, col=(200, 200, 200))
        for uu in (58.0, 60.0, 62.0):
            self.flag(uu, 33.6, "coup_flag", facing="-u")


def materials(rel):
    L = f"/levels/{LEVEL_NAME}/{rel}"
    return [
        bng.material("mp_negozi_clad", color_map=f"{L}/t_negozi_clad.png", roughness=0.45, metallic=0.4, vert_color=True,
                     ground_type="METAL"),
        bng.material("mp_negozi_panel", color_map=f"{L}/t_negozi_panel.png", roughness=0.6, vert_color=True,
                     ground_type="METAL"),
        bng.material("mp_negozi_metal", color_map=f"{L}/t_negozi_white.png", roughness=0.45, metallic=0.3,
                     vert_color=True, ground_type="METAL"),
        bng.material("mp_negozi_glass", color_map=f"{L}/t_negozi_glass.png", roughness=0.05, metallic=0.6,
                     ground_type="METAL"),
        bng.material("mp_negozi_roof", color_map=f"{L}/t_negozi_roof.png", roughness=0.95, ground_type="GRAVEL"),
        bng.material("mp_negozi_pv", color_map=f"{L}/t_negozi_pv.png", roughness=0.15, metallic=0.5, ground_type="METAL"),
        bng.material("mp_negozi_atlas", color_map=f"{L}/t_negozi_atlas.png", roughness=0.5, ground_type="METAL"),
        bng.material("mp_negozi_cut", color_map=f"{L}/t_negozi_atlas.png", roughness=0.4, alpha_test=60,
                     ground_type="METAL"),
        bng.material("mp_negozi_cloth", color_map=f"{L}/t_negozi_atlas.png", roughness=0.8, ground_type="METAL"),
        bng.material("mp_negozi_cloth2", color_map=f"{L}/t_negozi_white.png", roughness=0.8, vert_color=True,
                     ground_type="METAL"),
        bng.material("mp_negozi_leaf", color_map=f"{L}/t_negozi_leaf.png", roughness=0.9, vert_color=True,
                     ground_type="GRASS"),
    ]


# ------------------------------------------------------------------ cutting the old pieces out
CUT_GROUPS = ("buildings", "props/shopfronts", "props/fuel")


def cut_rule(c):
    u, v = frame(c)
    z = c[..., 2]
    import shapely
    from shapely import contains_xy
    den = shapely.Polygon(DENNER).buffer(0.6)
    r = (u > 9.0) & (u < 29.4) & (v > -4.2) & (v < 10.4) & (z < MCD_TOP + 3)
    r |= contains_xy(den, u, v) & (z < DEN_TOP + 3)
    r |= (u > 69.0) & (u < 106.6) & (v > -10.7) & (v < 12.0) & (z < SHOP_TOP + 3)
    return r


def cut_shopfront(c):
    """shopfronts' props in front of the four shops (signs, parasols, boards on the forecourts)."""
    u, v = frame(c)
    return cut_rule(c) | ((u > 1.5) & (u < 107.0) & (v > -4.0) & (v < 14.5))


def negozi_magliaso_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    rel = f"art/shapes/{GROUP}"
    shape, dshape = f"{lv}/{rel}/negozi.dae", f"{lv}/{rel}/negozi_decor.dae"
    if shape in zi.NameToInfo:
        print("negozi_magliaso: the level has the shops already, nothing done", flush=True)
        return 0
    new_files, stats = {}, {"removed": {}}
    gone, drop = set(), {}
    centre = O + 55 * T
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
            if not (np.hypot(V[:, 0] - centre[0], V[:, 1] - centre[1]) < 90).any():
                continue
            rule = cut_shopfront if "/props/shopfronts/" in f else cut_rule
            s2, nrem, _ = dr.rewrite_dae(s, pos, rule)
            if nrem:
                stats["removed"][sn.rsplit("/", 1)[1]] = nrem
                if "<triangles" in s2:
                    new_files[sn] = s2.encode("utf-8")
                else:                            # nothing left (edifici_veri's sign of the shop): drop the object
                    gone.add(sn)
                    drop.setdefault(f, set()).add(o.get("persistentId"))
    for f, ids in drop.items():
        keep = [l for l in zi.read(f).decode("utf-8").splitlines() if l.strip() and json.loads(l).get("persistentId") not in ids]
        new_files[f] = ("\n".join(keep) + "\n").encode("utf-8")
    stats["objects_dropped"] = sorted(g.rsplit("/", 1)[1] for g in gone)
    print("negozi_magliaso: old pieces removed %s, emptied shapes dropped %s" % (stats["removed"], stats["objects_dropped"]),
          flush=True)
    files, A, means = textures()
    site = Site(Ground(root, lv), A, means)
    stats["ground"] = {"mcdonalds": round(site.mcdonalds(), 2), "denner": round(site.denner(), 2),
                       "pronto": round(site.pronto(), 2)}
    site.pylon()
    site.coop_across()
    tmpd = os.path.join(os.environ.get("TEMP", "/tmp"), f"neg_{os.getpid()}")
    os.makedirs(tmpd, exist_ok=True)
    for fn, im in files.items():
        p = os.path.join(tmpd, fn)
        im.save(p)
        new_files[f"{lv}/{rel}/{fn}"] = open(p, "rb").read()
    origin = np.array([*(O + 55 * T + 2 * N), 280.0])
    items = []
    for mesh, sp, name, col in ((site.m, shape, "negozi", True), (site.d, dshape, "negozi_decor", False)):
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
    print("negozi_magliaso: %d + %d triangles, written in %.0f s" % (stats["triangles_negozi"],
          stats["triangles_negozi_decor"], time.time() - t0), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(stats, open(report, "w"), indent=1)
    return 0
