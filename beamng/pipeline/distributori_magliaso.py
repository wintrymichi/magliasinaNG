"""The three petrol stations on the Via Cantonale of Magliaso between Da Renato and the McDonald's, modelled by hand
from the open street photos (v3.2, 2026-12-18, michi: "dove c'è il mc ... anche i distributori che ci sono in quella
zona"): the AVIA with the Pit Stop bar, the Eni at Via Cantonale 23 and the ANFRA with the tyre shop Planet Gomme.
The fourth one of the strip, the Coop Pronto, is negozi_magliaso's.

None of the three is an amenity=fuel of OpenStreetMap (the Eni only has its charging point), so fuel_stations.py never
built them: the level had the survey's canopies as bare slabs on roof_posts' concrete posts over empty forecourts,
and nothing that says petrol station. The photos (68 Mapillary images 2016-2021, CC BY-SA 4.0, draft release
foto-distributori; SWISSIMAGE for the roofs) show:

- AVIA (south side, opposite the football ground): a square canopy 11 x 10.8 m, white fascia with a red band and the
  red letters on a white box, grey square posts, two pump islands along the road, the price totem with the red
  header and the red LED prices at the road east of it, green bins, the grey "PIT STOP BAR" panel by the bar;
- Eni (south-east side, by the FLP stop Magliaso Paese): a big canopy 21.6 x 11.5 m running back from the road, white
  fascia with the yellow band on top and the lettering with the six-legged dog at its corners, round white pillars,
  two long islands, the shop behind it (grey panels, yellow band, glazing, the "shop" sign) joined to it by a glass
  roof, the tall totem at the road corner (yellow head with the dog, grey body, LED prices), the blue "qui GPL" board;
- ANFRA (west side, by the Coop Pronto): a small canopy against the tyre shop, blue fascia with the white name of the
  shop, orange posts, one island with two pumps, the shop's front white over a blue plinth with an orange band and
  shop windows, the ANFRA totem (white head with the red A, blue panel with the two prices), the tyre brand board and
  the yellow flags.

The signs use look-alike names, as every brand of the map (fuel_stations.BRANDS: "Avya", "Ene"; "ANFRO", "PIRELLO",
"FOLDA"); independent names are turned like shopfronts.parody_name does ("PIT STAP BAR", "PLANIT GOMME").

Each station is placed by hand in a frame of its own: u along T (azimuth AZ), v to the right of it (towards the road),
z up, from the corners of the survey's canopy measured on the built level. The old canopy, its posts and coping and
any fuel_stations piece there are cut out of the merged shapes by triangle centroid (da_renato.rewrite_dae). Two
shapes: the solid parts with collision, the signs, letters and small parts without. Every dispenser side is a refuel
point of the game (BeamNGGameplayArea + pump icon, facilities.facilities.json, a zone in facilities.sites.json).

A finishing step (after negozi_magliaso, before lod); alone: python build_level.py --finish distributori_magliaso.
Not idempotent: it refuses a level that has the shapes already.
"""
import json, math, os, time, zipfile, zlib
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import bng
import optimize_level
import da_renato as dr
import fuel_stations as fs
import signs_before
from config import LEVEL_NAME

GROUP = "distributori_magliaso"
INTER_B, INTER_BL = "/usr/share/fonts/opentype/inter/Inter-Bold.otf", "/usr/share/fonts/opentype/inter/Inter-Black.otf"
INTER_BI = "/usr/share/fonts/opentype/inter/Inter-BlackItalic.otf"

WHITE = (240, 240, 236)
RED = (214, 26, 34)
GREY = (150, 152, 154)
DARK = (52, 54, 56)
STEEL = (196, 198, 200)
YELLOW = (255, 206, 0)
ENI_GREY = (184, 186, 186)
BLUE = (22, 70, 150)
LIGHT_BLUE = (40, 150, 210)
ORANGE = (240, 120, 20)
CONCRETE = (182, 180, 174)
GREEN = (60, 120, 60)


class Frame:
    """u along T (compass azimuth az), v to the right of it, from the level point O."""

    def __init__(self, O, az):
        self.O = np.asarray(O, float)
        a = math.radians(az)
        self.T = np.array([math.sin(a), math.cos(a)])
        self.N = np.array([self.T[1], -self.T[0]])
        self.az = az

    def W(self, u, v, z):
        u, v, z = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float), np.asarray(z, float))
        xy = self.O + u[..., None] * self.T + v[..., None] * self.N
        return np.concatenate([xy, z[..., None]], -1)

    def uv(self, P):
        d = np.asarray(P)[..., :2] - self.O
        return d @ self.T, d @ self.N


# frames from the corners of the survey canopies (measured on the built level, see the docstring)
AVIA = Frame((1316.4, -936.1), -101.0)      # canopy u 0..11.0, v -10.8..0 (v = 0 its edge by the road)
ENI = Frame((1576.0, -890.1), -55.44)       # canopy u 2.2..23.8, v 0..11.5; shop u 6.4..18.9, v 16.2..29.1
ANFRA = Frame((1692.6, -643.5), 34.5)       # tyre shop's road face v = 0, u 0..19.4; canopy u 6.8..13.0, v 0..5.7

RIGHT = {"+v": (1.0, 0.0), "-v": (-1.0, 0.0), "+u": (0.0, -1.0), "-u": (0.0, 1.0)}   # seen from outside
NORM = {"+v": (0, 1, 0), "-v": (0, -1, 0), "+u": (1, 0, 0), "-u": (-1, 0, 0)}
BACK = {"+v": "-v", "-v": "+v", "+u": "-u", "-u": "+u"}


class Mesh(dr.Mesh):
    """da_renato's mesh in a station's frame."""

    def __init__(self, F):
        super().__init__()
        self.F = F

    def face(self, mat, a, b, c, d, nf, col, tile=1.0, uvs=None):
        F = self.F
        Fp = [F.W(*p) for p in (a, b, c, d)]
        n2 = nf[0] * F.T + nf[1] * F.N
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
        for i in range(1, len(pts) - 1):
            q = (pts[0], pts[i], pts[i + 1])
            self.tri(mat, [self.F.W(p[0], p[1], z) for p in q], (0, 0, 1 if up else -1),
                     [(p[0] / tile, p[1] / tile) for p in q], col)

    def wall(self, mat, a, b, z0, z1, out, col, tile=1.0):
        self.face(mat, (a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1), (out[0], out[1], 0), col, tile)

    def sign(self, mat, cu, cv, z0, w, h, facing, A, cell, off=0.0, col=(255, 255, 255)):
        """A picture of the atlas on a vertical quad centred at (cu, cv) facing '+v', '-v', '+u' or '-u'; its right
        edge on the viewer's right (the frame is left-handed: RIGHT, checked from both sides)."""
        r = np.array(RIGHT[facing])
        nf = NORM[facing]
        c = np.array([cu, cv]) + off * np.array(nf[:2])
        a, b = c - r * w / 2, c + r * w / 2
        self.face(mat, (a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z0 + h), (a[0], a[1], z0 + h), nf, col,
                  uvs=A.uv(cell))

    def rbox(self, mat, cu, cv, hu, hv, z0, z1, col, tile=1.0, skip=("-z",)):
        self.box(mat, cu - hu, cu + hu, cv - hv, cv + hv, z0, z1, col, tile=tile, skip=skip)

    def cyl(self, mat, cu, cv, r, z0, z1, col, k=12):
        self.tube(mat, [self.F.W(cu, cv, z0), self.F.W(cu, cv, z1)], r, col, k=k)
        c = self.F.W(cu, cv, z1)
        ring = [self.F.W(cu + r * math.cos(2 * math.pi * i / k), cv + r * math.sin(2 * math.pi * i / k), z1) for i in range(k)]
        for i in range(k):
            self.tri(mat, [c, ring[i], ring[(i + 1) % k]], (0, 0, 1), [(0, 0), (1, 0), (1, 1)], col)


# ------------------------------------------------------------------ the ground
class Ground:
    """The terrain's height + 0.1 m (the forecourts are meshed 10 cm over it)."""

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

    def xy(self, x, y):
        fx, fy = (x - self.x0) / self.sq, (y - self.y0) / self.sq
        c, r = int(fx), int(fy)
        a, b = fx - c, fy - r
        h = np.asarray(self.q[r:r + 2, c:c + 2], np.float64) / 65535.0 * self.maxh + self.z0
        return float((h[0, 0] * (1 - a) + h[0, 1] * a) * (1 - b) + (h[1, 0] * (1 - a) + h[1, 1] * a) * b) + 0.1


# ------------------------------------------------------------------ textures
def _ctext(d, box, s, font, fill, spacing=0):
    dr._ctext(d, box, s, font, fill, spacing)


def _dog(d, box, col):
    """The six-legged dog breathing fire (the look-alike of the brand's mark: fuel_stations.emblem 'creature')."""
    signs_before.emblem(d, "creature", box, col, (215, 40, 25))


def _led(d, box, s, col, font):
    x0, y0, x1, y1 = box
    d.rectangle(box, fill=(16, 16, 18))
    d.text((x1 - (x1 - x0) * 0.05, (y0 + y1) / 2), s, font=font, fill=col, anchor="rm")


class Cells:
    """Collects the pictures, then packs them into the atlas tallest first (in the order drawn a 4096 atlas ran out
    of rows: the ANFRO totem was cut off at the atlas' bottom and its lower half showed the AVYA box)."""

    def __init__(self):
        self.ims = {}

    def put(self, name, im):
        self.ims[name] = im

    def pack(self, size=4096):
        A = dr.Atlas(size)
        for name, im in sorted(self.ims.items(), key=lambda kv: -kv[1].size[1]):
            A.put(name, im)
            if A.y + im.size[1] > size:
                raise ValueError("distributori_magliaso: atlas full at " + name)
        return A


def textures():
    A = Cells()
    F = dr._font
    # ---- AVIA: the letters (red on white box), the totem, the Pit Stop panel
    im = Image.new("RGBA", (1100, 300), (250, 250, 250, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 1099, 299], outline=(225, 225, 225), width=6)
    _ctext(d, (0, 0, 1100, 300), "AVYA", F(INTER_BL, 230), RED + (255,), spacing=18)
    A.put("avya_box", im)
    im = Image.new("RGBA", (600, 1500), (246, 246, 244, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 599, 330], fill=RED)
    _ctext(d, (0, 0, 600, 330), "AVYA", F(INTER_BL, 170), (255, 255, 255), spacing=8)
    rows = (("Senza piombo", "1.75"), ("Super plus", "1.86"), ("Diesel", "1.84"))
    for i, (g, p) in enumerate(rows):
        y = 380 + 250 * i
        d.text((30, y + 30), g, font=F(INTER_B, 46), fill=(40, 40, 40))
        _led(d, (40, y + 95, 560, y + 225), p, (255, 50, 30), F(INTER_B, 120))
    d.rectangle([0, 1160, 599, 1499], fill=(236, 236, 234))
    _ctext(d, (0, 1180, 600, 1290), "credit cards", F(INTER_B, 56), (40, 40, 40))
    d.rounded_rectangle([170, 1320, 430, 1440], 20, fill=(0, 90, 170))
    _ctext(d, (170, 1320, 430, 1440), "reko", F(INTER_BI, 78), (255, 255, 255))
    A.put("avya_totem", im)
    im = Image.new("RGBA", (1000, 700), (120, 124, 128, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 999, 699], outline=(230, 230, 230), width=12)
    for k in range(6):                                   # the chequered flag
        for j in range(4):
            if (k + j) % 2 == 0:
                d.rectangle([40 + 34 * k, 80 + 34 * j, 74 + 34 * k, 114 + 34 * j], fill=(30, 30, 30))
            else:
                d.rectangle([40 + 34 * k, 80 + 34 * j, 74 + 34 * k, 114 + 34 * j], fill=(245, 245, 245))
    d.text((280, 150), "PIT STAP", font=F(INTER_BI, 130), fill=(250, 250, 250), anchor="lm")
    d.text((880, 150), "BAR", font=F(INTER_B, 100), fill=(250, 250, 250), anchor="rm")
    d.rectangle([20, 340, 979, 680], fill=(250, 250, 250))
    d.rectangle([50, 380, 250, 640], fill=(20, 70, 160))
    _ctext(d, (50, 380, 250, 640), "P", F(INTER_BL, 200), (255, 255, 255))
    d.text((300, 460), "RISERVATO", font=F(INTER_B, 70), fill=(30, 30, 30), anchor="lm")
    d.text((300, 560), "AI CLIENTI", font=F(INTER_B, 70), fill=(30, 30, 30), anchor="lm")
    A.put("pitstop", im)
    # ---- Eni: the lettering with the dog, the totem, the GPL board, the shop sign
    im = Image.new("RGBA", (1200, 300), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle([20, 20, 300, 280], fill=YELLOW + (255,))
    _dog(d, (40, 50, 280, 260), (20, 20, 20))
    d.text((340, 150), "ene", font=F(INTER_BL, 230), fill=(25, 25, 25, 255), anchor="lm")
    A.put("ene_letters", im)
    im = Image.new("RGBA", (500, 1800), ENI_GREY + (255,))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 499, 460], fill=YELLOW)
    _dog(d, (60, 60, 440, 420), (20, 20, 20))
    rows = (("95", (0, 150, 70), "1.78"), ("98", (0, 150, 70), "1.89"), ("diesel", (230, 190, 0), "1.86"),
            ("gpl", (20, 110, 200), "0.95"))
    for i, (g, c, p) in enumerate(rows):
        y = 520 + 230 * i
        d.rectangle([30, y, 170, y + 170], fill=c)
        _ctext(d, (30, y, 170, y + 170), g, F(INTER_B, 50 if len(g) > 3 else 70), (255, 255, 255))
        _led(d, (190, y, 480, y + 170), p, (250, 200, 40) if g != "95" and g != "98" else (90, 230, 90), F(INTER_B, 112))
    d.rectangle([20, 1480, 479, 1560], fill=(245, 245, 245))
    for k, c in enumerate(((240, 180, 0), (40, 40, 40), (200, 30, 30), (20, 90, 170))):
        d.rectangle([40 + 110 * k, 1495, 130 + 110 * k, 1545], fill=c)
    A.put("ene_totem", im)
    im = Image.new("RGBA", (500, 800), (30, 110, 190, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 499, 799], outline=(245, 245, 245), width=14)
    d.text((60, 200), "qui", font=F(INTER_B, 110), fill=(255, 255, 255), anchor="lm")
    _ctext(d, (0, 300, 500, 560), "GPL", F(INTER_BL, 210), (255, 255, 255))
    A.put("gpl", im)
    im = Image.new("RGBA", (800, 200), (250, 250, 250, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 180, 199], fill=YELLOW)
    _dog(d, (15, 30, 165, 175), (20, 20, 20))
    d.text((220, 100), "ene shop", font=F(INTER_B, 110), fill=(30, 30, 30), anchor="lm")
    A.put("ene_shop", im)
    # ---- ANFRA: the fascia of the canopy, the totem, the tyre board, the flags
    im = Image.new("RGBA", (2000, 220), BLUE + (255,))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 1999, 219], outline=(230, 230, 230), width=8)
    _ctext(d, (0, 0, 2000, 220), "PLANIT GOMME", F(INTER_BL, 150), (250, 250, 250), spacing=10)
    A.put("planit", im)
    im = Image.new("RGBA", (500, 1500), (245, 245, 245, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 499, 1499], outline=(200, 200, 200), width=6)
    d.polygon([(250, 40), (380, 330), (310, 330), (250, 190), (190, 330), (120, 330)], fill=(220, 30, 40))
    d.rectangle([90, 230, 410, 270], fill=(30, 60, 150))
    _ctext(d, (0, 350, 500, 470), "ANFRO", F(INTER_BL, 120), (30, 60, 150))
    _ctext(d, (0, 470, 500, 540), "carburanti", F(INTER_B, 56), (30, 60, 150))
    d.rectangle([20, 580, 479, 1480], fill=(20, 60, 150))
    for i, (g, p) in enumerate((("SENZA PIOMBO 95", "1.40"), ("DIESEL", "1.55"))):
        y = 610 + 430 * i
        _ctext(d, (20, y, 480, y + 80), g, F(INTER_B, 44), (255, 255, 255))
        d.rectangle([60, y + 100, 440, y + 360], fill=(245, 245, 245))
        _ctext(d, (60, y + 100, 440, y + 360), p, F(INTER_BL, 190), (20, 40, 110))
    A.put("anfro_totem", im)
    im = Image.new("RGBA", (1600, 400), (255, 215, 0, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 799, 399], fill=(250, 215, 0))
    _ctext(d, (0, 40, 800, 260), "PIRELLO", F(INTER_BI, 170), (20, 20, 20))
    d.rectangle([800, 0, 1599, 399], fill=(0, 70, 150))
    _ctext(d, (800, 40, 1600, 260), "FOLDA", F(INTER_BL, 190), (255, 210, 0))
    d.rectangle([0, 300, 1599, 399], fill=(250, 250, 250))
    _ctext(d, (0, 300, 1600, 399), "Pneumatici  -  Cerchi  -  Servizio gomme", F(INTER_B, 56), (30, 30, 30))
    A.put("tyres", im)
    im = Image.new("RGBA", (220, 860), (255, 214, 0, 255))
    A.put("flag_pirello", _vtext(im, "PIRELLO", F(INTER_BI, 150), (25, 25, 25)))
    # shop windows: tyres and wheels on racks behind glass, a counter
    rng = np.random.default_rng(7)
    im = Image.new("RGBA", (600, 400), (205, 212, 218, 255))
    d = ImageDraw.Draw(im)
    for r in range(3):
        y = 60 + 110 * r
        d.rectangle([0, y + 88, 599, y + 94], fill=(120, 120, 120))
        for k in range(9):
            x = 20 + 64 * k + int(rng.integers(-6, 6))
            d.ellipse([x, y, x + 56, y + 86], fill=(28, 28, 30))
            d.ellipse([x + 14, y + 20, x + 42, y + 66], fill=(160, 162, 166) if r == 0 else (40, 40, 42))
    A.put("tyre_window", im.filter(ImageFilter.GaussianBlur(1.0)))
    # the Eni shop's windows: shelves and fridges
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
    A.put("shop_window", im.filter(ImageFilter.GaussianBlur(0.8)))
    # pump faces: (header colour, header text colour, name)
    for key, bg, fg, name in (("avya", RED, (255, 255, 255), "AVYA"), ("ene", YELLOW, (20, 20, 20), "ene"),
                              ("anfro", (245, 245, 245), BLUE, "ANFRO")):
        im = Image.new("RGBA", (300, 640), (236, 236, 234, 255))
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, 299, 110], fill=bg)
        _ctext(d, (0, 0, 300, 110), name, F(INTER_BL, 64), fg)
        d.rectangle([30, 150, 270, 300], fill=(24, 28, 30))
        d.text((250, 190), "CHF 58.40", font=F(INTER_B, 34), fill=(120, 230, 120), anchor="rm")
        d.text((250, 250), "LT 31.74", font=F(INTER_B, 34), fill=(120, 230, 120), anchor="rm")
        for i, c in enumerate(((0, 150, 70), (20, 80, 170), (25, 25, 25))):
            d.rectangle([40 + 80 * i, 340, 100 + 80 * i, 390], fill=c)
        for r in range(4):
            for c in range(3):
                d.rectangle([90 + 44 * c, 420 + 36 * r, 122 + 44 * c, 446 + 36 * r], fill=(70, 72, 75))
        d.rectangle([0, 600, 299, 639], fill=(110, 110, 110))
        A.put(f"pump_{key}", im)
    A = A.pack()
    files = {"t_distributori_atlas.png": A.im}
    # tiling: canopy ceiling (white panels, recessed lights), grey panels of the Eni shop, the bins
    n = 256
    im = Image.new("RGB", (n, n), (238, 238, 236))
    d = ImageDraw.Draw(im)
    for k in range(0, n, n // 4):
        d.line([k, 0, k, n], fill=(214, 215, 213), width=2)
    d.rectangle([n * 0.36, n * 0.42, n * 0.64, n * 0.58], fill=(255, 255, 250), outline=(180, 180, 178), width=3)
    files["t_distributori_ceiling.png"] = im
    y, x = np.mgrid[0:512, 0:512]
    pn = np.full((512, 512), 226.0)
    pn[(x % 128) < 3] = 170
    pn[(y % 256) < 3] = 180
    files["t_distributori_panel.png"] = Image.fromarray(np.repeat(np.clip(pn, 0, 255)[..., None], 3, -1).astype(np.uint8))
    files["t_distributori_white.png"] = Image.new("RGB", (8, 8), (255, 255, 255))
    gl = np.zeros((64, 64, 3), np.float32) + [38, 44, 50]
    gl += np.linspace(16, -6, 64)[:, None, None]
    files["t_distributori_glass.png"] = Image.fromarray(np.clip(gl, 0, 255).astype(np.uint8))
    files["t_distributori_bands.png"] = fs.bands_image()
    means = {"panel": float(np.asarray(files["t_distributori_panel.png"].convert("L"), np.float32).mean())}
    return files, A, means


def _vtext(im, text, font, fill, pad=20):
    w, h = im.size
    t = Image.new("RGBA", (h - 2 * pad, w), (0, 0, 0, 0))
    dr._ctext(ImageDraw.Draw(t), (0, 0, h - 2 * pad, w), text, font, fill)
    im.alpha_composite(t.rotate(90, expand=True), (0, pad))
    return im


# ------------------------------------------------------------------ the parts every station has
class Station:
    def __init__(self, F, ground, A, means, key):
        self.F, self.ground, self.A, self.key = F, ground, A, key
        self.m = Mesh(F)          # with collision
        self.d = Mesh(F)          # decor, no collision
        self.pumps = []           # (world xy, world unit direction along the island, z)
        self.rng = np.random.default_rng(zlib.crc32(key.encode()))
        self.P = lambda rgb: dr.tint(rgb, means["panel"])

    def g(self, u, v):
        x, y = self.F.W(u, v, 0)[:2]
        return self.ground.xy(x, y)

    def gmax(self, pts):
        return max(self.g(u, v) for u, v in pts)

    def canopy(self, u0, u1, v0, v1, zc, fascia, base, bands):
        """Slab, ceiling (lights), the fascia all round in the base colour with bands [(z0, z1, colour)] over its
        height (from its bottom)."""
        m, d = self.m, self.d
        zt = zc + fascia
        ring = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
        d.poly_flat("mp_distributori_ceiling", ring[::-1], zc, False, (255, 255, 255), tile=2.5)
        m.poly_flat("mp_distributori_metal", ring, zt - 0.05, True, (170, 172, 172))
        e = 0.06
        sides = (((u0, v0), (u1, v0), (0, -1)), ((u1, v0), (u1, v1), (1, 0)), ((u1, v1), (u0, v1), (0, 1)),
                 ((u0, v1), (u0, v0), (-1, 0)))
        for a, b, o in sides:
            o2 = np.array(o, float)
            a2, b2 = np.array(a) + o2 * e, np.array(b) + o2 * e
            m.wall("mp_distributori_metal", a2, b2, zc, zt, o, base)
            for z0, z1, col in bands:
                m.wall("mp_distributori_metal", a2 + o2 * 0.012, b2 + o2 * 0.012, zc + z0, zc + z1, o, col)
        for a, b, o in sides:                  # the top edge of the fascia
            o2 = np.array(o, float)
            m.face("mp_distributori_metal", (a[0], a[1], zt), (b[0], b[1], zt), (b[0] + o2[0] * e, b[1] + o2[1] * e, zt),
                   (a[0] + o2[0] * e, a[1] + o2[1] * e, zt), (0, 0, 1), base)

    def island(self, u0, u1, vc, n_pumps, pump_cell, posts=(), post_kind="square", post_col=STEEL, zc=None,
               along="u", w=1.2):
        """A raised island with yellow and black bollards at its ends, dispensers (both faces), posts up to zc."""
        m, d, A = self.m, self.d, self.A
        g = min(self.g(u, vc) for u in np.linspace(u0, u1, 5))
        zi = g + 0.15
        m.box("mp_distributori_conc", u0, u1, vc - w / 2, vc + w / 2, g - 0.3, zi, CONCRETE)
        for ue in (u0 + 0.3, u1 - 0.3):
            m.cyl("mp_distributori_bands", ue, vc, 0.08, zi, zi + 0.95, (255, 255, 255), k=10)
        L = u1 - u0
        spots = [u0 + L * (k + 0.5) / n_pumps for k in range(n_pumps)] if n_pumps > 1 else [(u0 + u1) / 2]
        for uc in spots:
            m.rbox("mp_distributori_metal", uc, vc, 0.55, 0.27, zi, zi + 1.9, (236, 236, 234))
            m.rbox("mp_distributori_metal", uc, vc, 0.58, 0.29, zi + 1.9, zi + 2.15, (210, 210, 208))
            for f, sv in (("+v", vc + 0.27), ("-v", vc - 0.27)):
                d.sign("mp_distributori_atlas", uc, sv, zi + 0.1, 1.1, 2.0, f, A, pump_cell, off=0.01)
                s = 1 if f == "+v" else -1
                for k in range(3):                      # nozzles in their holsters
                    d.rbox("mp_distributori_metal", uc - 0.3 + 0.3 * k, sv + s * 0.06, 0.04, 0.05, zi + 1.0, zi + 1.3,
                           [(0, 140, 70), (20, 80, 170), (30, 30, 30)][k], skip=())
                d.tube("mp_distributori_metal", [self.F.W(uc + 0.45 * s, sv + s * 0.08, zi + 1.6),
                                                  self.F.W(uc + 0.5 * s, sv + s * 0.35, zi + 0.6),
                                                  self.F.W(uc + 0.4 * s, sv + s * 0.12, zi + 0.2)], 0.018, (20, 20, 20), k=6)
                p = self.F.W(uc, vc + s * (0.27 + fs.PUMP_OFF), 0)[:2]
                self.pumps.append((p, self.F.T.copy(), zi - 0.15))
        for uc in posts:
            if post_kind == "round":
                m.cyl("mp_distributori_metal", uc, vc, 0.2, zi, zc, post_col, k=14)
            else:
                m.rbox("mp_distributori_metal", uc, vc, 0.18, 0.18, zi, zc, post_col, skip=("-z", "+z"))
        return zi

    def totem(self, u, v, w, h, cell, facing=("+u", "-u"), depth=0.35, col=(230, 230, 228), plinth=0.4):
        m, d, A = self.m, self.d, self.A
        g = self.g(u, v)
        across = facing[0] in ("+u", "-u")
        hu, hv = (depth / 2, w / 2) if across else (w / 2, depth / 2)
        m.rbox("mp_distributori_conc", u, v, hu + 0.15, hv + 0.15, g - 0.3, g + 0.2, CONCRETE)
        m.rbox("mp_distributori_metal", u, v, hu, hv, g + 0.2, g + h, col)
        for f in facing:
            off = depth / 2
            d.sign("mp_distributori_atlas", u, v, g + plinth, w * 0.94, h - plinth - 0.1, f, A, cell, off=off + 0.01)
        return g

    def flag(self, u, v, cell, h=7.0, facing="+u"):
        z0 = self.g(u, v) - 0.3
        self.m.tube("mp_distributori_metal", [self.F.W(u, v, z0), self.F.W(u, v, z0 + 0.3 + h)], 0.05, (236, 236, 236), k=8)
        r = np.array(RIGHT[facing])
        top = z0 + 0.3 + h - 0.25
        for f in (facing, BACK[facing]):
            self.d.sign("mp_distributori_cloth", u + 0.5 * r[0], v + 0.5 * r[1], top - 3.2, 0.85, 3.2, f, self.A, cell,
                        off=0.012)

    def bin(self, u, v, col=(40, 120, 60)):
        g = self.g(u, v)
        self.m.rbox("mp_distributori_metal", u, v, 0.6, 0.5, g, g + 1.2, col)
        self.m.rbox("mp_distributori_metal", u, v, 0.63, 0.53, g + 1.2, g + 1.32, tuple(int(c * 0.8) for c in col))

    def board(self, u, v, w, h, z0, cell, facing, two_sided=True, posts=True):
        """A panel on two posts (both faces printed unless two_sided is False: then a grey back)."""
        m, d, A = self.m, self.d, self.A
        g = self.g(u, v)
        r = np.array(RIGHT[facing])
        if posts:
            for s in (-1, 1):
                c = np.array([u, v]) + r * s * (w / 2 - 0.15)
                m.cyl("mp_distributori_metal", c[0], c[1], 0.05, g - 0.3, g + z0 + h, (90, 92, 94), k=8)
        across = facing in ("+u", "-u")
        hu, hv = (0.04, w / 2) if across else (w / 2, 0.04)
        m.rbox("mp_distributori_metal", u, v, hu, hv, g + z0, g + z0 + h, (200, 200, 200), skip=())
        d.sign("mp_distributori_atlas", u, v, g + z0, w, h, facing, A, cell, off=0.05)
        if two_sided:
            d.sign("mp_distributori_atlas", u, v, g + z0, w, h, BACK[facing], A, cell, off=0.05)

    def glazing(self, a, b, z0, z1, out, cell=None, mull=1.5, mesh=None):
        m = mesh or self.m
        a, b = np.asarray(a, float), np.asarray(b, float)
        L = np.linalg.norm(b - a)
        t = (b - a) / L
        o = np.asarray(out, float)
        k = max(1, int(round(L / mull)))
        facing = {(0, 1): "+v", (0, -1): "-v", (1, 0): "+u", (-1, 0): "-u"}[tuple(int(round(x)) for x in out)]
        for i in range(k):
            p, q = a + t * L * i / k, a + t * L * (i + 1) / k
            c = (p + q) / 2 + o * 0.03
            if cell:
                m.sign("mp_distributori_atlas", c[0], c[1], z0, L / k, z1 - z0, facing, self.A, cell)
            else:
                m.wall("mp_distributori_glass", p + o * 0.03, q + o * 0.03, z0, z1, out, (255, 255, 255))
        for i in range(k + 1):
            p = a + t * L * i / k + o * 0.06
            m.rbox("mp_distributori_metal", p[0], p[1], 0.04 if abs(t[0]) > 0.5 else 0.04, 0.04, z0 - 0.05, z1 + 0.05,
                   (70, 72, 74), skip=("-z",))
        for z in (z0 - 0.08, z1):
            q0, q1 = a + o * 0.06, b + o * 0.06
            m.box("mp_distributori_metal", min(q0[0], q1[0]) - 0.04, max(q0[0], q1[0]) + 0.04, min(q0[1], q1[1]) - 0.04,
                  max(q0[1], q1[1]) + 0.04, z, z + 0.08, (70, 72, 74))

    def tyres(self, u, v, n=4):
        """A stack of tyres (a short black ring tube per tyre)."""
        g = self.g(u, v)
        for k in range(n):
            z = g + 0.11 + 0.22 * k
            pts = [self.F.W(u + 0.3 * math.cos(a), v + 0.3 * math.sin(a), z) for a in np.linspace(0, 2 * math.pi, 13)]
            self.d.tube("mp_distributori_metal", pts, 0.1, (26, 26, 28), k=6)


# ------------------------------------------------------------------ the three stations
def avia(st):
    m, d, A = st.m, st.d, st.A
    u0, u1, v0, v1 = 0.0, 11.0, -10.8, 0.0
    g = st.gmax([(u0, v1), (u1, v1), (u0, v0 + 2), (u1, v0 + 2)])
    zc = g + 4.6
    st.canopy(u0, u1, v0, v1, zc, 0.95, WHITE, [(0.08, 0.5, RED)])
    # the letters on a white box, over the red band: road side and both ends
    for (cu, cv, f) in (((u0 + u1) / 2, v1 + 0.07, "+v"), (u0 - 0.07, (v0 + v1) / 2, "-u"), (u1 + 0.07, (v0 + v1) / 2, "+u")):
        d.sign("mp_distributori_atlas", cu, cv, zc - 0.05, 3.4, 3.4 * 300 / 1100, f, A, "avya_box", off=0.04)
    # two islands along the road, posts on them
    st.island(2.6, 8.4, -3.2, 1, "pump_avya", posts=(2.95, 8.05), zc=zc)
    st.island(2.6, 8.4, -7.6, 1, "pump_avya", posts=(2.95, 8.05), zc=zc)
    # the totem at the road east of the canopy, its faces to both directions of the road
    st.totem(-3.2, 1.2, 1.5, 6.2, "avya_totem", facing=("+u", "-u"), plinth=0.7)
    # the Pit Stop bar's panel and the bins
    st.board(-1.6, -2.4, 2.9, 2.0, 0.8, "pitstop", "+u", two_sided=False)
    st.bin(-5.6, -0.4)
    st.bin(-6.9, -0.4)
    return g


def eni(st):
    m, d, A = st.m, st.d, st.A
    u0, u1, v0, v1 = 2.2, 23.8, 0.0, 11.5
    g = st.gmax([(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
    zc = g + 4.7
    st.canopy(u0, u1, v0, v1, zc, 1.0, WHITE, [(0.84, 1.0, YELLOW)])
    # the dog and the letters at the road end and on both long sides near it
    for (cu, cv, f) in ((u1 + 0.07, (v0 + v1) / 2, "+u"), (u1 - 3.2, v0 - 0.07, "-v"), (u1 - 3.2, v1 + 0.07, "+v"),
                        (u0 + 3.2, v0 - 0.07, "-v")):
        d.sign("mp_distributori_cut", cu, cv, zc + 0.08, 2.8, 0.7, f, A, "ene_letters", off=0.04)
    # two long islands, round white pillars
    for vc in (3.0, 8.5):
        st.island(6.0, 20.0, vc, 2, "pump_ene", posts=(6.5, 19.5), post_kind="round", post_col=(236, 236, 234), zc=zc)
    # the glass roof between the canopy and the shop, on two pillars
    zg = zc + 0.2
    m.poly_flat("mp_distributori_glass", [(6.4, 11.5), (18.9, 11.5), (18.9, 16.2), (6.4, 16.2)], zg, True, (255, 255, 255))
    d.poly_flat("mp_distributori_ceiling", [(6.4, 16.2), (18.9, 16.2), (18.9, 11.5), (6.4, 11.5)], zg - 0.02, False,
                (230, 230, 230), tile=2.5)
    for uu in (6.7, 18.6):
        m.cyl("mp_distributori_metal", uu, 15.8, 0.12, st.g(uu, 15.8), zg, (236, 236, 234))
    # the shop: grey panels, a yellow band at the top, glazing to the forecourt and the road, its sign
    su0, su1, sv0, sv1 = 6.4, 18.9, 16.2, 29.1
    gs = st.gmax([(su0, sv0), (su1, sv0)])
    top = gs + 4.0
    P = st.P
    m.box("mp_distributori_panel", su0, su1, sv0, sv1, gs - 0.5, top - 0.45, P((200, 202, 202)), tile=3.0, skip=("-z", "+z"))
    m.box("mp_distributori_metal", su0 - 0.05, su1 + 0.05, sv0 - 0.05, sv1 + 0.05, top - 0.45, top, YELLOW, skip=("-z",))
    m.box("mp_distributori_metal", su0 - 0.07, su1 + 0.07, sv0 - 0.07, sv1 + 0.07, top, top + 0.06, (160, 160, 160), skip=("-z",))
    st.glazing((su1 - 0.3, sv0), (su0 + 0.3, sv0), gs + 0.1, gs + 2.7, (0, -1), cell="shop_window", mull=1.5)
    st.glazing((su1, sv0 + 0.5), (su1, sv0 + 6.5), gs + 0.1, gs + 2.7, (1, 0), mull=1.5)
    d.sign("mp_distributori_atlas", (su0 + su1) / 2, sv0, gs + 2.95, 3.2, 0.8, "-v", A, "ene_shop", off=0.06)
    d.sign("mp_distributori_atlas", su1, sv0 + 3.5, gs + 2.95, 3.2, 0.8, "+u", A, "ene_shop", off=0.06)
    # a dark awning over the shop's front to the road
    m.box("mp_distributori_metal", su1, su1 + 1.2, sv0 + 0.3, sv0 + 6.7, gs + 2.85, gs + 2.95, (60, 62, 64))
    # the totem at the road corner, the GPL board
    st.totem(25.0, -1.0, 1.4, 7.0, "ene_totem", facing=("+v", "-v"), col=ENI_GREY, plinth=0.6)
    st.board(24.6, 3.6, 1.0, 1.6, 0.2, "gpl", "+u", two_sided=True)
    return g


def anfra(st):
    m, d, A = st.m, st.d, st.A
    u0, u1, v0, v1 = 6.8, 13.0, 0.05, 5.7
    g = st.gmax([(u0, v1), (u1, v1)])
    zc = g + 4.2
    st.canopy(u0, u1, v0, v1, zc, 0.85, BLUE, [])
    # the name on the road side and on both ends
    d.sign("mp_distributori_atlas", (u0 + u1) / 2, v1 + 0.07, zc + 0.05, 6.0, 0.66, "+v", A, "planit", off=0.03)
    for (cu, f) in ((u0 - 0.07, "-u"), (u1 + 0.07, "+u")):
        d.sign("mp_distributori_atlas", cu, (v0 + v1) / 2, zc + 0.05, 5.4, 0.6, f, A, "planit", off=0.03)
    # orange posts at the road side, one island with two pumps
    for uu in (u0 + 0.4, u1 - 0.4):
        m.rbox("mp_distributori_metal", uu, v1 - 0.4, 0.17, 0.17, st.g(uu, v1 - 0.4) - 0.2, zc, ORANGE, skip=("-z", "+z"))
    st.island(7.8, 12.0, 2.9, 2, "pump_anfro")
    # the shop's front: blue plinth, orange band, shop windows and a glass door under the canopy, the name over them
    gw = min(st.g(u, 0.3) for u in (1, 6, 12, 18))
    m.box("mp_distributori_metal", 0.3, 19.1, 0.0, 0.07, gw - 0.3, gw + 0.95, BLUE, skip=("-z",))
    m.box("mp_distributori_metal", 0.3, 19.1, 0.0, 0.08, gw + 2.55, gw + 2.8, ORANGE, skip=("-z",))
    st.glazing((1.2, 0.0), (6.2, 0.0), gw + 0.95, gw + 2.45, (0, 1), cell="tyre_window", mull=1.7)
    st.glazing((13.8, 0.0), (18.4, 0.0), gw + 0.95, gw + 2.45, (0, 1), cell="tyre_window", mull=1.55)
    st.glazing((8.4, 0.0), (10.4, 0.0), gw + 0.05, gw + 2.45, (0, 1), mull=1.0)
    # the totem at the road, north-east of the canopy; the tyre board, flags, tyres
    st.totem(16.2, 7.4, 1.3, 6.0, "anfro_totem", facing=("+u", "-u"), col=(240, 240, 240), plinth=1.6)
    st.board(21.0, 6.6, 3.6, 0.9, 1.0, "tyres", "+v", two_sided=False)
    for uu in (23.5, 24.6, 25.7):
        st.flag(uu, 6.0, "flag_pirello", h=6.0, facing="-u")
    for uu, vv in ((14.6, 1.0), (15.4, 1.0), (16.2, 1.0), (4.6, 1.0)):
        st.tyres(uu, vv, n=int(st.rng.integers(3, 6)))
    return g


SITES = (("avia", AVIA, avia, "Avya"), ("eni", ENI, eni, "Ene"), ("anfra", ANFRA, anfra, "Anfro"))


# ------------------------------------------------------------------ cutting the old pieces out
def cut_avia(c):
    u, v = AVIA.uv(c)
    z = c[..., 2]
    r = (u > -0.4) & (u < 11.4) & (v > -9.5) & (v < 0.4) & (z < 293.6)
    r |= (u > -0.4) & (u < 11.4) & (v >= -11.2) & (v <= -9.5) & (z > 292.0) & (z < 293.6)
    return r


def cut_eni(c):
    u, v = ENI.uv(c)
    z = c[..., 2]
    return (u > -0.4) & (u < 24.3) & (v > -0.4) & (v < 29.5) & (z < 291.0)


def cut_anfra(c):
    u, v = ANFRA.uv(c)
    z = c[..., 2]
    return (u > 6.4) & (u < 13.4) & (v > 0.15) & (v < 6.1) & (z < 283.5)


def cut_rule(c):
    return cut_avia(c) | cut_eni(c) | cut_anfra(c)


CUT_GROUPS = ("buildings", "props/shopfronts", "props/fuel")


def materials(rel):
    L = f"/levels/{LEVEL_NAME}/{rel}"
    import italy_mats as it
    return [
        it.material("mp_distributori_conc", "m_concrete_old", ground_type="CONCRETE"),
        bng.material("mp_distributori_metal", color_map=f"{L}/t_distributori_white.png", roughness=0.45, metallic=0.3,
                     vert_color=True, ground_type="METAL"),
        bng.material("mp_distributori_panel", color_map=f"{L}/t_distributori_panel.png", roughness=0.55, vert_color=True,
                     ground_type="METAL"),
        bng.material("mp_distributori_glass", color_map=f"{L}/t_distributori_glass.png", roughness=0.05, metallic=0.6,
                     ground_type="METAL"),
        bng.material("mp_distributori_ceiling", color_map=f"{L}/t_distributori_ceiling.png", roughness=0.4,
                     ground_type="METAL"),
        bng.material("mp_distributori_bands", color_map=f"{L}/t_distributori_bands.png", roughness=0.5,
                     ground_type="METAL"),
        bng.material("mp_distributori_atlas", color_map=f"{L}/t_distributori_atlas.png", roughness=0.5,
                     ground_type="METAL"),
        bng.material("mp_distributori_cut", color_map=f"{L}/t_distributori_atlas.png", roughness=0.4, alpha_test=60,
                     ground_type="METAL"),
        bng.material("mp_distributori_cloth", color_map=f"{L}/t_distributori_atlas.png", roughness=0.8,
                     ground_type="METAL"),
    ]


def refuel(zi, lv, stations, new_files):
    """The stations as gas stations of the game (as fuel_stations.refuel_points): a stop area and a pump icon for
    every side of every dispenser, the station in facilities.facilities.json and its zone in facilities.sites.json."""
    objs = []
    fac_p, sites_p = f"{lv}/facilities/facilities.facilities.json", f"{lv}/facilities.sites.json"
    fac = json.loads(zi.read(fac_p)) if fac_p in zi.NameToInfo else {"gasStations": []}
    sites = json.loads(zi.read(sites_p)) if sites_p in zi.NameToInfo else {
        "description": "The petrol stations of the map", "dir": f"/levels/{LEVEL_NAME}/", "filename": "facilities.sites.json",
        "name": "facilities.sites.json", "locations": {}, "parkingSpots": [], "zones": []}
    old_id = max([z.get("oldId", 0) for z in sites.get("zones", [])] + [0])
    for key, title, st, F, rect in stations:
        node = f"distributore_{key}"
        pl = []
        for k, (p, u, z) in enumerate(st.pumps, 1):
            rot = [round(v, 6) for v in bng.rot_local_x_to(math.atan2(u[1], u[0]))]
            area, icon = f"{node}_pump_area_{k}", f"{node}_pump_icon_{k}"
            objs.append({"name": icon, "class": "BeamNGPointOfInterest", "persistentId": bng.pid(), "__parent": GROUP,
                         "position": [round(float(p[0]), 3), round(float(p[1]), 3), round(float(z) + 1.75, 3)],
                         "rotationMatrix": rot, "scale": [0.1, 0.1, 0.1]})
            objs.append({"name": area, "class": "BeamNGGameplayArea", "persistentId": bng.pid(), "__parent": GROUP,
                         "position": [round(float(p[0]), 3), round(float(p[1]), 3), round(float(z), 3)],
                         "rotationMatrix": rot, "scale": fs.PUMP_AREA})
            pl.append([area, icon])
        fac.setdefault("gasStations", []).append({"name": title + " Magliaso", "description": "Benzina, diesel",
                                                  "preview": "fuel.jpg", "energyTypes": ["gasoline", "diesel", "unknown"],
                                                  "pumps": pl})
        old_id += 1
        Z = float(np.median([z for _, _, z in st.pumps]))
        sites.setdefault("zones", []).append({
            "name": node, "oldId": old_id, "color": [1, 1, 1],
            "customFields": {"values": {}, "names": {}, "tags": {}, "types": {}},
            "bot": {"active": False, "normal": [0, 0, -1], "pos": [0, 0, -10]},
            "top": {"active": False, "normal": [0, 0, 1], "pos": [0, 0, 10]},
            "vertices": [[round(float(x), 3), round(float(y), 3), round(Z, 3)] for x, y, _ in
                         (F.W(a, b, 0) for a, b in rect)]})
    new_files[fac_p] = json.dumps(fac, indent=1).encode("utf-8")
    new_files[sites_p] = json.dumps(sites, indent=1).encode("utf-8")
    if f"{lv}/facilities/fuel.jpg" not in zi.NameToInfo:
        import io
        b = io.BytesIO()
        Image.new("RGB", (256, 256), (240, 200, 0)).save(b, "JPEG")
        new_files[f"{lv}/facilities/fuel.jpg"] = b.getvalue()
    return objs


RECTS = {"avia": [(-1, 1), (12, 1), (12, -11), (-1, -11)], "eni": [(1, -1), (25, -1), (25, 13), (1, 13)],
         "anfra": [(6, 0.2), (14, 0.2), (14, 6.5), (6, 6.5)]}


def distributori_magliaso_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    rel = f"art/shapes/{GROUP}"
    if f"{lv}/{rel}/{GROUP}.materials.json" in zi.NameToInfo:
        print("distributori_magliaso: the level has the stations already, nothing done", flush=True)
        return 0
    new_files, stats = {}, {"removed": {}}
    gone, drop = set(), {}
    centres = [F.W(10, 0, 0)[:2] for _, F, _, _ in SITES]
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
            if not any((np.hypot(V[:, 0] - c[0], V[:, 1] - c[1]) < 60).any() for c in centres):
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
    print("distributori_magliaso: old pieces removed %s, emptied shapes dropped %s" % (stats["removed"],
          stats["objects_dropped"]), flush=True)
    files, A, means = textures()
    ground = Ground(root, lv)
    built = []
    import tempfile
    tmpd = tempfile.mkdtemp(prefix="distr_")
    items = []
    for key, F, fn, title in SITES:
        st = Station(F, ground, A, means, key)
        g = fn(st)
        stats[key] = {"ground": round(g, 2), "pumps": len(st.pumps)}
        origin = np.array([*F.W(10, 0, 0)[:2], round(g, 1)])
        for mesh, kind, col in ((st.m, "", True), (st.d, "_decor", False)):
            name = f"distributore_{key}{kind}"
            mb = mesh.builder(origin)
            stats[key]["triangles" + kind] = mb.triangle_count()
            p = os.path.join(tmpd, name + ".dae")
            mb.write_dae(p, name=name, origin=origin, detail=2, orient=False)
            sp = f"{lv}/{rel}/{name}.dae"
            new_files[sp] = open(p, "rb").read()
            o = bng.tsstatic("/" + sp, origin, collision=col)
            o["__parent"] = GROUP
            items.append(o)
        built.append((key, title, st, F, RECTS[key]))
    items += refuel(zi, lv, built, new_files)
    for fn_, im in files.items():
        p = os.path.join(tmpd, fn_)
        im.save(p)
        new_files[f"{lv}/{rel}/{fn_}"] = open(p, "rb").read()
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
                zo.keep(inf)
        now = time.localtime()[:6]
        for name, data in sorted(new_files.items()):
            zo.writestr(zipfile.ZipInfo(name, now), data)
    print("distributori_magliaso: %s, written in %.0f s" % (
        {k: v for k, v in stats.items() if k in ("avia", "eni", "anfra")}, time.time() - t0), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(stats, open(report, "w"), indent=1)
    return 0


if __name__ == "__main__":
    import sys
    distributori_magliaso_step(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
