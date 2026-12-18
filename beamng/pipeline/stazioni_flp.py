"""The two FLP stops of Magliaso modelled by hand from open photos (v3.2, 2026-12-18, michi: "modella a mano le
stazioni FLP di Magliaso", one thread per building of the hand-modelled list).

The level had no platforms at either stop (the tracks ran on their ballast through the grass and the forecourt),
no shelters, signs or lamps, and the station building of Magliaso was two survey boxes with the generic house
facades: a pink box with a flat metal roof for the low west wing, a yellow two-storey house for the old building.
The photos (Mapillary 2012-2021, CC BY-SA 4.0, draft release foto-stazioni; Wikimedia Commons: Moliva 2017/2023,
SBB Historic / H.-R. Berner 2005-2009, CC BY-SA 4.0; G. Gmuer 2018, CC0; SWISSIMAGE for the roofs) show:

Magliaso (two tracks, island-free: platform 1 between the building and track 1, platform 2 between track 2 and the
road to the golf course):
- the old station building, a two-storey Ticino railway house: pale yellow plaster, light grey pilasters at the
  corners, a string course between the floors, a moulded cornice on corbels, tall upper windows with orange-brown
  louvred shutters, ground floor doors and windows in grey frames, a hipped tile roof with a chimney;
- the low west wing (goods shed / waiting room): board-formed concrete walls, windows with iron grilles, a wide
  hipped tile roof; a flat canopy runs along the track side of both over platform 1, the passage between them;
- both platforms raised (P55) with grey concrete pavers, a light coping along the edge, the white safety line and the
  tactile line, the blue "Direzione Lugano 1" / "Direzione Ponte Tresa 2" signs with the clock on platform 1, the
  departure boards, platform lamps, benches, the red vending machine at the wing, the FLP name boards, the glass
  shelter on platform 2, the railing along the road, the stair head of the underpass in the notch of platform 2.

Magliaso Paese (one track, one low platform on its east side): the grey concrete shelter with its windows, the
technical cabinet beside it, the orange FLP totem "Stazione Magliaso Paese" on the lawn, the departure board on its
pole, lamps, the ramp from the road at the south end with its railing.

Each site has a frame: u along the track, v across it, z up. The platforms take their outer edge from OSM (the
platform ways, measured into the frames) and their track edge from the rails of the level (EDGE m from the axis of
the track, read from the rail heads at build time), so they follow the tracks the level really has. Their top is
the rail top + HEIGHT.

The old pieces are cut out of the merged shapes by triangle centroid on every geometry (da_renato.rewrite_dae): the
survey station building (buildings and their details/relief/extras), the road surfaces, pavements, wear and paint
under the platforms; Italy's clutter objects and forest items standing on them go. One shape with collision
(platforms, buildings, shelters, posts) and one without (signs, boards, lamps' heads, railings' bars, paint).

A finishing step (after negozi_magliaso, before lod); alone: python build_level.py --finish stazioni_flp. Not
idempotent: it refuses a level that has the shapes already.
"""
import json, math, os, re, time, zipfile
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import shapely
from shapely.geometry import Polygon, Point
import bng
import optimize_level
import da_renato as dr
from config import LEVEL_NAME

GROUP = "stazioni_flp"
# michi 2026-12-18: every company name in the level is a parody, the railway too (the village names stay real)
BRAND, BRAND_LONG = "FLAP", "FERROVIE LACUSTRI A PONTE"   # FLAP as at Ponte Tresa (stazione_ponte_tresa)
EDGE = 1.45            # m from the track axis to the platform edge (metre gauge, FLP)
INTER_B, INTER_BL = "/usr/share/fonts/opentype/inter/Inter-Bold.otf", "/usr/share/fonts/opentype/inter/Inter-Black.otf"
INTER_M = "/usr/share/fonts/opentype/inter/Inter-Medium.otf"

# colours (sRGB) from the photos
PLASTER_Y = (236, 214, 158)          # the old building
PILASTER = (226, 222, 208)
CORNICE = (214, 210, 198)
SHUTTER = (176, 92, 48)
CONCRETE_W = (206, 196, 176)         # the wing's board-formed concrete
PLINTH = (150, 150, 146)
TILE = (150, 112, 92)                # the old tiles, brown
STEEL = (120, 124, 128)
GALV = (176, 180, 182)
DARK = (46, 48, 50)
BLUE = (28, 62, 132)
FLP_RED = (214, 40, 34)
FLP_ORANGE = (236, 92, 26)
SHELTER_GREY = (150, 152, 152)
WHITE = (244, 244, 240)


# ------------------------------------------------------------------ frames
class Frame:
    def __init__(self, ox, oy, az_deg):
        self.O = np.array([ox, oy], float)
        a = math.radians(az_deg)
        self.T = np.array([math.sin(a), math.cos(a)])
        self.N = np.array([self.T[1], -self.T[0]])

    def W(self, u, v, z):
        u, v, z = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float), np.asarray(z, float))
        xy = self.O + u[..., None] * self.T + v[..., None] * self.N
        return np.concatenate([xy, z[..., None]], -1)

    def uv(self, P):
        d = np.asarray(P, float)[..., :2] - self.O
        return d @ self.T, d @ self.N

    def n(self, nu, nv, nz=0.0):
        w = nu * self.T + nv * self.N
        return np.array([w[0], w[1], nz])


class Mesh(dr.Mesh):
    """da_renato's mesh in a site frame (da_renato's face/poly_flat use its own module frame)."""

    def __init__(self, fr):
        super().__init__()
        self.fr = fr

    def face(self, mat, a, b, c, d, nf, col, tile=1.0, uvs=None):
        Fp = [self.fr.W(*p) for p in (a, b, c, d)]
        n = self.fr.n(*nf)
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
            P = [self.fr.W(p[0], p[1], z) for p in (pts[0], pts[i], pts[i + 1])]
            self.tri(mat, P, (0, 0, 1 if up else -1), [(p[0] / tile, p[1] / tile) for p in (pts[0], pts[i], pts[i + 1])], col)

    def wall(self, mat, a, b, z0, z1, out, col, tile=1.0):
        self.face(mat, (a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1), (out[0], out[1], 0), col, tile)

    def picture(self, mat, c, out, w, h, z0, uvs, col=(255, 255, 255), off=0.0):
        """A picture of the atlas on a vertical quad: c frame (u, v) of its middle, out frame normal (2D), bottom at
        z0. Its right edge is on the viewer's right, whatever the frame's handedness (world vectors)."""
        n = self.fr.n(out[0], out[1])
        n = n / np.linalg.norm(n)
        r = np.array([-n[1], n[0], 0.0])            # viewer looks along -n: right = (-n) x up
        cw = self.fr.W(c[0], c[1], z0) + n * off
        P = [cw - r * w / 2, cw + r * w / 2, cw + r * w / 2 + [0, 0, h], cw - r * w / 2 + [0, 0, h]]
        self.quad(mat, P, n, uvs, col)

    def cyl(self, mat, c, r, z0, z1, col, k=10, top=True):
        """A vertical cylinder at frame point c."""
        for i in range(k):
            a0, a1 = 2 * math.pi * i / k, 2 * math.pi * (i + 1) / k
            p0 = (c[0] + r * math.cos(a0), c[1] + r * math.sin(a0))
            p1 = (c[0] + r * math.cos(a1), c[1] + r * math.sin(a1))
            am = (a0 + a1) / 2
            self.face(mat, (p0[0], p0[1], z0), (p1[0], p1[1], z0), (p1[0], p1[1], z1), (p0[0], p0[1], z1),
                      (math.cos(am), math.sin(am), 0), col, uvs=[(0, 0), (1, 0), (1, 1), (0, 1)])
        if top:
            pts = [(c[0] + r * math.cos(2 * math.pi * i / k), c[1] + r * math.sin(2 * math.pi * i / k)) for i in range(k)]
            self.poly_flat(mat, pts, z1, True, col)


# ------------------------------------------------------------------ the level's ground and rails
class Terrain:
    def __init__(self, zi, lv):
        blk = None
        for l in zi.read(f"{lv}/main/MissionGroup/level_objects/terrain/items.level.json").decode().splitlines():
            if l.strip():
                o = json.loads(l)
                if o.get("class") == "TerrainBlock":
                    blk = o
        self.x0, self.y0, self.z0 = blk["position"]
        self.maxh = float(blk["maxHeight"])
        self.sq = float(blk.get("squareSize", 1))
        p = zi.path(f"{lv}/theTerrain.ter")
        n = int(np.fromfile(p, "<u4", count=1, offset=1)[0])
        self.q = np.memmap(p, "<u2", "r", offset=5, shape=(n, n))

    def __call__(self, x, y):
        fx, fy = (x - self.x0) / self.sq, (y - self.y0) / self.sq
        c, r = int(fx), int(fy)
        a, b = fx - c, fy - r
        h = np.asarray(self.q[r:r + 2, c:c + 2], np.float64) / 65535.0 * self.maxh + self.z0
        return float((h[0, 0] * (1 - a) + h[0, 1] * a) * (1 - b) + (h[1, 0] * (1 - a) + h[1, 1] * a) * b)


def rail_heads(zi, lv, centre, rad):
    """Vertices of the rail heads within rad of centre."""
    out = []
    for l in zi.read(f"{lv}/main/MissionGroup/railway/items.level.json").decode().splitlines():
        if not l.strip():
            continue
        o = json.loads(l)
        sn = o.get("shapeName", "").lstrip("/")
        if "/rail_" not in sn or sn not in zi.NameToInfo:
            continue
        pos = np.asarray(o["position"], float)
        if abs(pos[0] + 256 - centre[0]) > 700 or abs(pos[1] + 256 - centre[1]) > 700:
            continue
        V, _, _, _, parts, _ = optimize_level.parse(zi.read(sn).decode("utf-8"))
        V = V + pos
        for mat, I in parts:
            if mat == "mp_rail_head":
                P = V[np.unique(I[:, 0])]
                out.append(P[np.hypot(P[:, 0] - centre[0], P[:, 1] - centre[1]) < rad])
    return np.concatenate(out) if out else np.zeros((0, 3))


class Track:
    """Axis v(u) and rail top z(u) of one track in a frame, from the rail heads between v0 and v1."""

    def __init__(self, fr, P, v0, v1, u0, u1, step=2.0):
        u, v = fr.uv(P)
        us, vs, zs = [], [], []
        for uu in np.arange(u0, u1 + step / 2, step):
            k = (np.abs(u - uu) < 1.0) & (v > v0) & (v < v1)
            if k.sum() < 4:
                continue
            vv = v[k]
            lo, hi = vv.min(), vv.max()
            if not 0.9 < hi - lo < 1.3:             # both rails (metre gauge, heads ~7 cm wide)
                continue
            us.append(uu); vs.append((lo + hi) / 2); zs.append(np.percentile(P[k, 2], 90))
        if len(us) < 3:
            raise RuntimeError("stazioni_flp: no track between v %.1f and %.1f" % (v0, v1))
        self.us, self.vs, self.zs = np.array(us), np.array(vs), np.array(zs)

    def v(self, u):
        return np.interp(u, self.us, self.vs)

    def z(self, u):
        return np.interp(u, self.us, self.zs)


# ------------------------------------------------------------------ textures
def _noise(rng, n, scale, amp):
    s = max(2, n // scale)
    im = Image.fromarray(rng.integers(0, 256, (s, s), dtype=np.uint8)).resize((n, n), Image.BICUBIC)
    return (np.asarray(im, np.float32) / 255.0 - 0.5) * 2 * amp


def textures():
    rng = np.random.default_rng(1863)
    F = dr._font
    files = {}
    n = 512
    a = 232 + _noise(rng, n, 64, 8) + _noise(rng, n, 8, 5)
    files["t_flp_plaster.png"] = Image.fromarray(np.clip(np.repeat(a[..., None], 3, 2), 0, 255).astype(np.uint8))
    # board-formed concrete: 3 m tile, boards 0.15 m
    a = 214 + _noise(rng, n, 32, 10) + _noise(rng, n, 4, 4)
    for i in range(20):
        y = int(i * n / 20)
        a[y:y + 2] -= 34
        a[y + 2:int((i + 1) * n / 20)] += rng.uniform(-8, 8)
    files["t_flp_concrete.png"] = Image.fromarray(np.clip(np.repeat(a[..., None], 3, 2), 0, 255).astype(np.uint8))
    # coppi, 2 m tile: rows of rounded tiles, 10 courses, 12 tiles across
    im = Image.new("RGB", (1024, 1024), (128, 92, 74))
    d = ImageDraw.Draw(im)
    for r in range(10):
        y0 = r * 102
        for c in range(13):
            x0 = c * 80 - (40 if r % 2 else 0)
            t = rng.uniform(0.75, 1.15)
            base = tuple(int(v * t) for v in (176, 122, 92))
            d.rounded_rectangle([x0 + 4, y0, x0 + 76, y0 + 110], 30, fill=base)
            d.line([x0 + 40, y0 + 6, x0 + 40, y0 + 100], fill=tuple(min(255, int(v * 1.12)) for v in base), width=10)
            d.rectangle([x0 + 4, y0 + 96, x0 + 76, y0 + 110], fill=tuple(int(v * 0.55) for v in base))
    a = np.asarray(im, np.float32) * (1 + _noise(rng, 1024, 96, 0.12)[..., None])
    files["t_flp_tiles.png"] = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8))
    # concrete pavers 30 x 30 cm, 3 m tile
    im = Image.new("RGB", (1024, 1024), (118, 118, 116))
    d = ImageDraw.Draw(im)
    k = 1024 / 10
    for i in range(10):
        for j in range(10):
            g = int(rng.normal(172, 7))
            d.rectangle([int(i * k) + 2, int(j * k) + 2, int((i + 1) * k) - 2, int((j + 1) * k) - 2], fill=(g, g, g - 2))
    a = np.asarray(im, np.float32) + _noise(rng, 1024, 128, 9)[..., None] + _noise(rng, 1024, 4, 5)[..., None]
    files["t_flp_pavers.png"] = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    a = 240 + _noise(rng, 128, 16, 4)
    files["t_flp_white.png"] = Image.fromarray(np.clip(np.repeat(a[..., None], 3, 2), 0, 255).astype(np.uint8))
    g = np.linspace(0, 1, 256)[:, None] * np.ones((1, 256))
    glass = np.stack([120 + 60 * g, 140 + 60 * g, 150 + 60 * g], -1)
    files["t_flp_glass.png"] = Image.fromarray(np.clip(glass, 0, 255).astype(np.uint8))

    A = dr.Atlas(4096)
    # windows
    im = Image.new("RGBA", (400, 800), SHUTTER + (255,))
    d = ImageDraw.Draw(im)
    for x0 in (0, 200):
        d.rectangle([x0 + 6, 6, x0 + 194, 794], outline=tuple(int(v * 0.6) for v in SHUTTER), width=8)
        for y in range(40, 780, 22):
            d.rectangle([x0 + 22, y, x0 + 178, y + 9], fill=tuple(int(v * 0.72) for v in SHUTTER))
        d.rectangle([x0 + 18, 390, x0 + 182, 400], fill=tuple(int(v * 0.62) for v in SHUTTER))
    A.put("win_shut", im)
    im = Image.new("RGBA", (400, 800), (238, 238, 232, 255))
    d = ImageDraw.Draw(im)
    for x0 in (22, 206):
        for y0 in (22, 280, 538):
            d.rectangle([x0, y0, x0 + 172, y0 + 238], fill=(58, 66, 74))
            d.line([x0 + 20, y0 + 230, x0 + 150, y0 + 20], fill=(96, 108, 118), width=14)
    A.put("win_glass", im)
    im = Image.new("RGBA", (600, 500), (40, 42, 44, 255))
    d = ImageDraw.Draw(im)
    for y0 in (20, 260):
        for x0 in (20, 210, 400):
            d.rectangle([x0, y0, x0 + 180, y0 + 220], fill=(66, 74, 80))
    for x in range(30, 600, 56):
        d.rectangle([x, 0, x + 9, 499], fill=(70, 70, 70))
    d.rectangle([0, 238, 599, 250], fill=(70, 70, 70))
    A.put("win_grille", im)
    im = Image.new("RGBA", (420, 900), (120, 78, 48, 255))
    d = ImageDraw.Draw(im)
    for x0 in (24, 216):
        for y0, y1 in ((30, 420), (450, 870)):
            d.rectangle([x0, y0, x0 + 180, y1], outline=(86, 54, 32), width=10)
    A.put("door_wood", im)
    im = Image.new("RGBA", (420, 900), (150, 152, 154, 255))
    d = ImageDraw.Draw(im)
    for x0 in (16, 214):
        d.rectangle([x0, 16, x0 + 190, 884], fill=(48, 54, 60))
        d.rectangle([x0 + 10, 440, x0 + 180, 456], fill=(150, 152, 154))
    A.put("door_glass", im)
    # signs
    im = Image.new("RGBA", (1600, 300), (250, 250, 250, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 420, 299], fill=(252, 252, 252))
    dr._ctext(d, (0, 0, 420, 300), BRAND, F(INTER_BL, 140), FLP_RED)
    d.rectangle([420, 0, 1599, 299], fill=(34, 36, 70))
    dr._ctext(d, (420, 0, 1600, 300), "Magliaso", F(INTER_B, 170), (250, 250, 250))
    A.put("name_magliaso", im)
    im = Image.new("RGBA", (1600, 300), (250, 250, 250, 255))
    d = ImageDraw.Draw(im)
    dr._ctext(d, (0, 0, 420, 300), BRAND, F(INTER_BL, 140), FLP_RED)
    d.rectangle([420, 0, 1599, 299], fill=(34, 36, 70))
    dr._ctext(d, (420, 0, 1600, 300), "Magliaso Paese", F(INTER_B, 128), (250, 250, 250))
    A.put("name_paese", im)
    for key, txt, num in (("dir1", "Direzione\nLugano", "1"), ("dir2", "Direzione\nPonte Tresa", "2")):
        im = Image.new("RGBA", (1000, 300), BLUE + (255,))
        d = ImageDraw.Draw(im)
        d.multiline_text((40, 150), txt, font=F(INTER_B, 92), fill=(250, 250, 250), anchor="lm", spacing=6)
        d.rectangle([720, 30, 960, 270], fill=(250, 250, 250))
        d.rectangle([734, 44, 946, 256], fill=BLUE)
        dr._ctext(d, (734, 44, 946, 256), num, F(INTER_B, 190), (250, 250, 250))
        A.put(key, im)
    # clock (cut-out)
    im = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([4, 4, 507, 507], fill=(60, 62, 64, 255))
    d.ellipse([22, 22, 489, 489], fill=(250, 250, 250, 255))
    for i in range(60):
        a = math.radians(i * 6)
        r0 = 196 if i % 5 else 160
        w = 6 if i % 5 else 22
        d.line([256 + r0 * math.sin(a), 256 - r0 * math.cos(a), 256 + 212 * math.sin(a), 256 - 212 * math.cos(a)],
               fill=(20, 20, 20, 255), width=w)
    for ang, L, w in ((math.radians(10 * 30 + 9), 120, 24), (math.radians(10 * 6), 190, 16)):
        d.line([256 - 30 * math.sin(ang), 256 + 30 * math.cos(ang), 256 + L * math.sin(ang), 256 - L * math.cos(ang)],
               fill=(20, 20, 20, 255), width=w)
    a = math.radians(33 * 6)
    d.line([256, 256, 256 + 150 * math.sin(a), 256 - 150 * math.cos(a)], fill=(200, 20, 20, 255), width=6)
    cx, cy = 256 + 150 * math.sin(a), 256 - 150 * math.cos(a)
    d.ellipse([cx - 16, cy - 16, cx + 16, cy + 16], fill=(200, 20, 20, 255))
    A.put("clock", im)
    # departure board
    im = Image.new("RGBA", (900, 300), (16, 16, 18, 255))
    d = ImageDraw.Draw(im)
    amber = (255, 168, 30)
    d.text((24, 22), "PARTENZE", font=F(INTER_B, 40), fill=(220, 220, 220))
    for i, (t, dst, mn) in enumerate((("S60", "Lugano", "3'"), ("S60", "Ponte Tresa", "11'"), ("425", "Novaggio", "18'"))):
        y = 92 + 66 * i
        d.text((24, y), t, font=F(INTER_B, 46), fill=amber)
        d.text((170, y), dst, font=F(INTER_B, 46), fill=amber)
        d.text((870, y), mn, font=F(INTER_B, 46), fill=amber, anchor="ra")
    A.put("board", im)
    # vending machine front
    im = Image.new("RGBA", (500, 1000), (206, 30, 30, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([30, 120, 380, 760], fill=(60, 66, 72))
    for r in range(6):
        for c in range(6):
            col = tuple(int(v) for v in rng.integers(60, 240, 3))
            d.rectangle([44 + 56 * c, 136 + 104 * r, 84 + 56 * c, 220 + 104 * r], fill=col)
        d.rectangle([36, 226 + 104 * r, 374, 232 + 104 * r], fill=(150, 150, 150))
    d.rectangle([400, 140, 470, 420], fill=(220, 220, 220))
    d.rectangle([30, 30, 470, 100], fill=(30, 30, 30))
    d.rectangle([30, 820, 380, 940], fill=(40, 40, 40))
    A.put("vending", im)
    # ticket machine (FLP orange)
    im = Image.new("RGBA", (400, 900), (236, 110, 40, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([40, 120, 360, 420], fill=(30, 34, 40))
    d.rectangle([60, 140, 340, 400], fill=(70, 110, 150))
    d.rectangle([120, 480, 280, 540], fill=(40, 40, 40))
    d.rectangle([60, 600, 340, 640], fill=(200, 200, 200))
    dr._ctext(d, (0, 20, 400, 100), "Biglietti", F(INTER_B, 56), (255, 255, 255))
    A.put("tickets", im)
    # FLP totem of Magliaso Paese (orange, 0.8 x 1.9 m)
    im = Image.new("RGBA", (420, 1000), FLP_ORANGE + (255,))
    d = ImageDraw.Draw(im)
    dr._ctext(d, (0, 40, 420, 150), BRAND, F(INTER_BL, 110), (255, 255, 255))
    d.line([60, 160, 360, 160], fill=(255, 255, 255), width=6)
    dr._ctext(d, (0, 170, 420, 210), BRAND_LONG, F(INTER_B, 22), (255, 255, 255))
    d.text((60, 330), "Stazione", font=F(INTER_M, 44), fill=(255, 255, 255))
    d.text((60, 390), "Magliaso", font=F(INTER_B, 62), fill=(255, 255, 255))
    d.text((60, 460), "Paese", font=F(INTER_B, 62), fill=(255, 255, 255))
    d.line([60, 600, 360, 600], fill=(255, 255, 255), width=4)
    d.text((60, 640), "S60", font=F(INTER_B, 40), fill=(255, 255, 255))
    A.put("totem", im)
    # timetable poster (yellow departures)
    im = Image.new("RGBA", (400, 560), (250, 222, 60, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 399, 60], fill=(30, 30, 30))
    dr._ctext(d, (0, 0, 400, 60), "Partenze", F(INTER_B, 40), (250, 222, 60))
    for i in range(18):
        y = 80 + 26 * i
        d.rectangle([20, y, 20 + int(rng.uniform(200, 360)), y + 10], fill=(60, 60, 60))
    A.put("timetable", im)
    # railing panel (cut-out): top rail, bottom rail, vertical bars every 12 cm; 1.2 m x 1.1 m
    im = Image.new("RGBA", (512, 470), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    gal = GALV + (255,)
    d.rectangle([0, 0, 511, 22], fill=gal)
    d.rectangle([0, 420, 511, 438], fill=gal)
    for x in range(10, 512, 51):
        d.rectangle([x, 22, x + 9, 469], fill=gal)
    A.put("railing", im)
    # tactile guidance strip (white ribs)
    im = Image.new("RGBA", (256, 256), (236, 236, 232, 255))
    d = ImageDraw.Draw(im)
    for x in range(12, 256, 42):
        d.rectangle([x, 8, x + 20, 247], fill=(252, 252, 250))
        d.line([x + 21, 8, x + 21, 247], fill=(196, 196, 192), width=3)
    A.put("tactile", im)
    # underpass stair: steps fading to dark
    im = Image.new("RGBA", (512, 512), (20, 20, 22, 255))
    d = ImageDraw.Draw(im)
    for i in range(8):
        y = 512 - 60 * i
        g = int(170 - 19 * i)
        d.rectangle([0, y - 44, 511, y - 4], fill=(g, g, g - 2))
        d.rectangle([0, y - 4, 511, y], fill=(max(20, g - 70),) * 3)
    A.put("stair", im.filter(ImageFilter.GaussianBlur(1)))
    # FLP logo panel for the shelter at Paese
    im = Image.new("RGBA", (600, 200), (250, 250, 250, 255))
    d = ImageDraw.Draw(im)
    dr._ctext(d, (0, 0, 220, 200), BRAND, F(INTER_BL, 74), FLP_RED)
    d.rectangle([220, 0, 599, 199], fill=(34, 36, 70))
    dr._ctext(d, (220, 0, 600, 200), "Paese", F(INTER_B, 90), (250, 250, 250))
    A.put("logo_paese", im)
    return files, A


def materials(rel):
    L = f"/levels/{LEVEL_NAME}/{rel}"
    return [
        bng.material("mp_flp_plaster", color_map=f"{L}/t_flp_plaster.png", roughness=0.9, vert_color=True,
                     ground_type="CONCRETE"),
        bng.material("mp_flp_concrete", color_map=f"{L}/t_flp_concrete.png", roughness=0.92, vert_color=True,
                     ground_type="CONCRETE"),
        bng.material("mp_flp_tiles", color_map=f"{L}/t_flp_tiles.png", roughness=0.85, vert_color=True,
                     ground_type="ROCK"),
        bng.material("mp_flp_pavers", color_map=f"{L}/t_flp_pavers.png", roughness=0.88, vert_color=True,
                     ground_type="CONCRETE"),
        bng.material("mp_flp_metal", color_map=f"{L}/t_flp_white.png", roughness=0.45, metallic=0.4, vert_color=True,
                     ground_type="METAL"),
        bng.material("mp_flp_paint", color_map=f"{L}/t_flp_white.png", roughness=0.7, vert_color=True,
                     ground_type="CONCRETE"),
        bng.material("mp_flp_glass", color_map=f"{L}/t_flp_glass.png", roughness=0.05, metallic=0.6,
                     ground_type="METAL"),
        bng.material("mp_flp_atlas", color_map=f"{L}/t_flp_atlas.png", roughness=0.5, ground_type="METAL"),
        bng.material("mp_flp_cut", color_map=f"{L}/t_flp_atlas.png", roughness=0.45, alpha_test=60, double_sided=True,
                     ground_type="METAL"),
    ]


# ------------------------------------------------------------------ shared builders
def facade(m, A, mat, col, a, b, out, z0, z1, holes, tile=2.0, depth=0.18, frame=None, frame_mat="mp_flp_plaster"):
    """A wall from frame point a to b (u, v), facing out, from z0 to z1, with openings
    holes = [(s0, s1, za, zb, cell, sill)] (s along a -> b in m): reveals, the picture at the back, a sill;
    frame: a colour for a plaster surround 12 cm wide."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = float(np.hypot(*(b - a)))
    e = (b - a) / L
    o = np.asarray(out, float)
    P = lambda s, dd=0.0: a + e * s + o * dd
    ss = sorted({0.0, L, *[h[0] for h in holes], *[h[1] for h in holes]})
    for sa, sb in zip(ss[:-1], ss[1:]):
        sm = (sa + sb) / 2
        cuts = sorted([(h[2], h[3]) for h in holes if h[0] <= sm <= h[1]])
        z = z0
        for za, zb in cuts + [(z1, z1)]:
            if za > z + 0.005:
                pa, pb = P(sa), P(sb)
                m.face(mat, (pa[0], pa[1], z), (pb[0], pb[1], z), (pb[0], pb[1], za), (pa[0], pa[1], za),
                       (o[0], o[1], 0), col, tile)
            z = max(z, zb)
    for s0, s1, za, zb, cell, sill in holes:
        p0, p1 = P(s0), P(s1)
        q0, q1 = P(s0, -depth), P(s1, -depth)
        m.face(mat, (q0[0], q0[1], za), (p0[0], p0[1], za), (p0[0], p0[1], zb), (q0[0], q0[1], zb), (e[0], e[1], 0), col)
        m.face(mat, (p1[0], p1[1], za), (q1[0], q1[1], za), (q1[0], q1[1], zb), (p1[0], p1[1], zb), (-e[0], -e[1], 0), col)
        m.face(mat, (q0[0], q0[1], zb), (q1[0], q1[1], zb), (p1[0], p1[1], zb), (p0[0], p0[1], zb), (0, 0, -1), col)
        m.face(mat, (p0[0], p0[1], za), (p1[0], p1[1], za), (q1[0], q1[1], za), (q0[0], q0[1], za), (0, 0, 1), col)
        c = (q0 + q1) / 2
        m.picture("mp_flp_atlas", c, o, s1 - s0, zb - za, za, A.uv(cell))
        if frame is not None:
            for (sa, sb, zz0, zz1) in ((s0 - 0.12, s0, za, zb + 0.12), (s1, s1 + 0.12, za, zb + 0.12),
                                       (s0, s1, zb, zb + 0.12)):
                pa, pb = P(sa, 0.03), P(sb, 0.03)
                m.face(frame_mat, (pa[0], pa[1], zz0), (pb[0], pb[1], zz0), (pb[0], pb[1], zz1), (pa[0], pa[1], zz1),
                       (o[0], o[1], 0), frame)
        if sill:
            pa, pb = P(s0 - 0.08), P(s1 + 0.08)
            pc, pd = P(s1 + 0.08, 0.07), P(s0 - 0.08, 0.07)
            zs = za - 0.06
            m.face("mp_flp_plaster", (pa[0], pa[1], za), (pb[0], pb[1], za), (pc[0], pc[1], za), (pd[0], pd[1], za),
                   (0, 0, 1), CORNICE)
            m.face("mp_flp_plaster", (pd[0], pd[1], zs), (pc[0], pc[1], zs), (pc[0], pc[1], za), (pd[0], pd[1], za),
                   (o[0], o[1], 0), CORNICE)


def hip_roof(m, u0, u1, v0, v1, ze, zr, col, mat="mp_flp_tiles", fascia=0.18, tile=2.0):
    """A hipped roof over the box u0..u1, v0..v1 (eaves included) from the eaves ze to the ridge zr, its ridge along
    the longer side; with a fascia band and a soffit."""
    du, dv = u1 - u0, v1 - v0
    if du >= dv:
        h = dv / 2
        r0, r1 = (u0 + h, (v0 + v1) / 2), (u1 - h, (v0 + v1) / 2)
        faces = [((u0, v0), (u1, v0), r1, r0, (0, -1)), ((u1, v1), (u0, v1), r0, r1, (0, 1)),
                 ((u0, v1), (u0, v0), r0, r0, (-1, 0)), ((u1, v0), (u1, v1), r1, r1, (1, 0))]
    else:
        h = du / 2
        r0, r1 = ((u0 + u1) / 2, v0 + h), ((u0 + u1) / 2, v1 - h)
        faces = [((u1, v0), (u1, v1), r1, r0, (1, 0)), ((u0, v1), (u0, v0), r0, r1, (-1, 0)),
                 ((u0, v0), (u1, v0), r0, r0, (0, -1)), ((u1, v1), (u0, v1), r1, r1, (0, 1))]
    run = h
    for p, q, r, s, nn in faces:
        nz = run / max(zr - ze, 0.01)
        nrm = (nn[0], nn[1], nz)
        # uv: along the eave, up the slope
        Pw = [(p[0], p[1], ze), (q[0], q[1], ze), (r[0], r[1], zr), (s[0], s[1], zr)]
        L = math.hypot(q[0] - p[0], q[1] - p[1])
        slope = math.hypot(run, zr - ze)
        e = ((q[0] - p[0]) / L, (q[1] - p[1]) / L)
        uvs = [((pt[0] - p[0]) * e[0] / tile + (pt[1] - p[1]) * e[1] / tile,
                (slope * (pt[2] - ze) / max(zr - ze, 0.01)) / tile) for pt in Pw]
        if r == s:
            m.tri(mat, [m.fr.W(*Pw[0]), m.fr.W(*Pw[1]), m.fr.W(*Pw[2])], m.fr.n(*nrm), uvs[:3], col)
        else:
            m.quad(mat, [m.fr.W(*x) for x in Pw], m.fr.n(*nrm), uvs, col)
    # fascia and soffit
    m.box("mp_flp_plaster", u0, u1, v0, v1, ze - fascia, ze, CORNICE, skip=("+z",), tile=2.0)


# ------------------------------------------------------------------ platforms
def platform(m, d, A, fr, track, side, outer, u0, u1, height, terrain, tactile=True, ramp=None):
    """A raised platform between the track (its edge EDGE m from the axis, on `side` = -1 north/west, +1) and the
    outer polyline (frame points from u0 to u1, OSM). Its top follows the rail top + height. ramp: (u_a, u_b) a
    ramp down to the ground over that stretch at the start (u_a < u_b, falls towards u_a). Returns the polygon."""
    us = np.arange(u0, u1 + 1e-6, 1.0)
    if us[-1] < u1:
        us = np.append(us, u1)
    edge = [(u, float(track.v(u) + side * EDGE)) for u in us]
    outer = [tuple(p) for p in outer]
    if side > 0:
        ring = edge + outer[::-1] if outer[0][0] < outer[-1][0] else edge + outer
    else:
        ring = edge + (outer[::-1] if outer[0][0] < outer[-1][0] else outer)
    poly = Polygon(ring).buffer(0)
    if poly.geom_type != "Polygon":
        poly = max(poly.geoms, key=lambda g: g.area)
    # densify the outline so the top follows the rail grade
    poly = shapely.segmentize(poly, 1.0)

    def ztop(u, v=None):
        z = track.z(u) + height
        if ramp is not None and u < ramp[1]:
            ua, ub = ramp
            t = max(0.0, (u - ua) / (ub - ua))
            g = terrain(*fr.W(u, v if v is not None else track.v(u) + side * 3.0, 0)[:2]) + 0.06
            z = g + (z - g) * min(1.0, t)
        return z

    tris = shapely.constrained_delaunay_triangles(poly)
    for t in tris.geoms:
        c = list(t.exterior.coords)[:3]
        P = [fr.W(x, y, ztop(x, y)) for x, y in c]
        m.tri("mp_flp_pavers", P, (0, 0, 1), [(fr.W(x, y, 0)[0] / 3.0, fr.W(x, y, 0)[1] / 3.0) for x, y in c], (255, 255, 255))
    # side faces: down to the ground (outer) or to the ballast (track edge)
    co = list(poly.exterior.coords)
    ring_cw = Polygon(co).exterior.is_ccw
    for (xa, ya), (xb, yb) in zip(co[:-1], co[1:]):
        if math.hypot(xb - xa, yb - ya) < 1e-3:
            continue
        on_track = abs(ya - (track.v(xa) + side * EDGE)) < 0.05 and abs(yb - (track.v(xb) + side * EDGE)) < 0.05
        # outward normal in the frame: the ring's orientation tells it
        ex, ey = xb - xa, yb - ya
        L = math.hypot(ex, ey)
        nx, ny = (ey / L, -ex / L) if ring_cw else (-ey / L, ex / L)
        za, zb = ztop(xa, ya), ztop(xb, yb)
        if on_track:
            ga, gb = track.z(xa) - 0.45, track.z(xb) - 0.45
        else:
            ga = min(terrain(*fr.W(xa, ya, 0)[:2]), za) - 0.35
            gb = min(terrain(*fr.W(xb, yb, 0)[:2]), zb) - 0.35
        P = [fr.W(xa, ya, ga), fr.W(xb, yb, gb), fr.W(xb, yb, zb), fr.W(xa, ya, za)]
        m.quad("mp_flp_concrete", P, fr.n(nx, ny), [(0, ga / 3), (L / 3, gb / 3), (L / 3, zb / 3), (0, za / 3)],
               CONCRETE_W if not on_track else (196, 196, 192))
    # the coping along the track edge, the white line, the tactile line (decor, 1-3 cm over the top)
    for (ua, ub) in zip(us[:-1], us[1:]):
        if ramp is not None and ub <= ramp[1]:
            continue
        va, vb = track.v(ua) + side * EDGE, track.v(ub) + side * EDGE
        for (d0, d1, mat, col, lift, uvc) in ((0.0, 0.32, "mp_flp_paint", (214, 212, 204), 0.008, None),
                                              (0.80, 0.90, "mp_flp_paint", (250, 250, 246), 0.012, None),
                                              ((1.15, 1.45, "mp_flp_atlas", (255, 255, 255), 0.014, "tactile")
                                               if tactile else (0, 0, None, None, 0, None))):
            if mat is None:
                continue
            pts = [(ua, va - side * d0), (ub, vb - side * d0), (ub, vb - side * d1), (ua, va - side * d1)]
            if not all(poly.buffer(0.02).contains(Point(p)) for p in pts):
                continue
            P = [fr.W(x, y, ztop(x, y) + lift) for x, y in pts]
            uvs = A.uv(uvc) if uvc else [(0, 0), (1, 0), (1, 1), (0, 1)]
            d.quad(mat, P, (0, 0, 1), uvs, col)
    return poly, ztop


def railing(m, d, A, pts, zf, h=1.1, post=1.2):
    """A galvanised railing along frame points pts (u, v), standing on zf(u, v): posts and rails (collision), the
    bars as a cut-out picture (decor)."""
    for (ua, va), (ub, vb) in zip(pts[:-1], pts[1:]):
        L = math.hypot(ub - ua, vb - va)
        k = max(1, int(round(L / post)))
        for i in range(k + 1):
            t = i / k
            u, v = ua + (ub - ua) * t, va + (vb - va) * t
            z = zf(u, v)
            m.box("mp_flp_metal", u - 0.025, u + 0.025, v - 0.025, v + 0.025, z - 0.05, z + h, GALV)
        for i in range(k):
            t0, t1 = i / k, (i + 1) / k
            pa = (ua + (ub - ua) * t0, va + (vb - va) * t0)
            pb = (ua + (ub - ua) * t1, va + (vb - va) * t1)
            za, zb = zf(*pa), zf(*pb)
            P = [m.fr.W(pa[0], pa[1], za + 0.02), m.fr.W(pb[0], pb[1], zb + 0.02), m.fr.W(pb[0], pb[1], zb + h),
                 m.fr.W(pa[0], pa[1], za + h)]
            nn = np.cross(P[1] - P[0], P[3] - P[0])
            d.quad("mp_flp_cut", P, nn, A.uv("railing"), (255, 255, 255))
            # handrail (round-ish, collision)
            m.tube("mp_flp_metal", [m.fr.W(pa[0], pa[1], za + h), m.fr.W(pb[0], pb[1], zb + h)], 0.025, GALV, k=6)


def lamp(m, d, c, z, h=4.6, arm=(0.0, 0.0)):
    """A platform lamp: a grey pole, a flat round head (light underneath)."""
    m.cyl("mp_flp_metal", c, 0.065, z - 0.3, z + h, (112, 116, 118), k=8, top=False)
    hc = (c[0] + arm[0], c[1] + arm[1])
    if arm != (0.0, 0.0):
        d.tube("mp_flp_metal", [m.fr.W(c[0], c[1], z + h - 0.15), m.fr.W(hc[0], hc[1], z + h - 0.05)], 0.035, (112, 116, 118), k=6)
    d.cyl("mp_flp_metal", hc, 0.30, z + h - 0.10, z + h + 0.04, (96, 98, 100), k=12)
    d.cyl("mp_flp_paint", hc, 0.24, z + h - 0.13, z + h - 0.10, (250, 248, 236), k=12)


def bench(m, c, z, along=True, col=(170, 120, 74)):
    u, v = c
    du, dv = (0.9, 0.25) if along else (0.25, 0.9)
    for s in (-1, 1):
        if along:
            m.box("mp_flp_metal", u + s * 0.7 - 0.04, u + s * 0.7 + 0.04, v - 0.22, v + 0.22, z, z + 0.45, (80, 82, 84))
        else:
            m.box("mp_flp_metal", u - 0.22, u + 0.22, v + s * 0.7 - 0.04, v + s * 0.7 + 0.04, z, z + 0.45, (80, 82, 84))
    m.box("mp_flp_metal", u - du, u + du, v - dv, v + dv, z + 0.42, z + 0.47, col)


def pole_sign(m, d, A, c, z, out, cell, w, h, zb, pole_h=None, col=(255, 255, 255), two_sided=True):
    """A sign on a pole: the pole at frame point c, the picture centred over it at zb over the platform."""
    ph = pole_h or (zb + h + 0.1)
    m.cyl("mp_flp_metal", c, 0.05, z - 0.3, z + ph, (120, 124, 126), k=8)
    o = np.asarray(out, float)
    d.box("mp_flp_metal", *_box_around(c, o, w + 0.04, 0.05), z + zb - 0.02, z + zb + h + 0.02, (60, 62, 64))
    d.picture("mp_flp_atlas", (c[0] + o[0] * 0.026, c[1] + o[1] * 0.026), o, w, h, z + zb, A.uv(cell), col)
    if two_sided:
        d.picture("mp_flp_atlas", (c[0] - o[0] * 0.026, c[1] - o[1] * 0.026), (-o[0], -o[1]), w, h, z + zb, A.uv(cell), col)


def _box_around(c, o, w, t):
    """u0, u1, v0, v1 of a thin box of width w across the normal o (axis-aligned normals only)."""
    if abs(o[0]) > abs(o[1]):
        return c[0] - t / 2, c[0] + t / 2, c[1] - w / 2, c[1] + w / 2
    return c[0] - w / 2, c[0] + w / 2, c[1] - t / 2, c[1] + t / 2


# ------------------------------------------------------------------ Magliaso
FR_M = (1192.0, -1090.0, 75.5)
# outer edges of the platforms (OSM ways 468465867 / 468465866, frame of FR_M)
P1_OUTER = [(-49.6, -0.93), (-42.82, -0.83), (-23.7, -0.94), (-22.4, -0.45), (1.98, -0.45), (3.08, -0.42),
            (13.1, -0.42), (14.93, -0.43), (65.29, -0.01), (77.07, 0.03)]
P2_OUTER = [(-42.8, 11.18), (-22.73, 11.43), (-22.7, 9.69), (-14.99, 9.79), (-15.01, 11.53), (60.06, 12.48),
            (77.39, 11.55)]
WING = (-22.33, 1.98, -11.25, -0.43)          # plinth of the survey (u0, u1, v0, v1)
BLOCK = (3.08, 13.10, -8.57, -0.40)
Z_FLOOR = 290.25
NOTCH = (-22.7, -15.0, 9.7, 11.45)


def magliaso(zi, lv, files, A, terrain, stats):
    fr = Frame(*FR_M)
    m, d = Mesh(fr), Mesh(fr)
    P = rail_heads(zi, lv, fr.O, 110)
    t1 = Track(fr, P, 1.5, 5.2, -55, 82)
    t2 = Track(fr, P, 5.2, 9.5, -50, 82)
    stats["magliaso_axes"] = {"t1_v": [round(float(t1.v(u)), 2) for u in (-40, 0, 40, 75)],
                              "t2_v": [round(float(t2.v(u)), 2) for u in (-40, 0, 40, 75)],
                              "rail_z": [round(float(t1.z(u)), 2) for u in (-40, 0, 40, 75)]}
    p1, z1 = platform(m, d, A, fr, t1, -1, P1_OUTER, -49.6, 77.0, 0.55, terrain, tactile=False)
    p2, z2 = platform(m, d, A, fr, t2, +1, P2_OUTER, -42.8, 77.3, 0.55, terrain)
    zg = Z_FLOOR
    # ---- the wing: board-formed concrete, grilles, hipped roof
    u0, u1, v0, v1 = WING
    ze_w = zg + 3.05
    mat, col = "mp_flp_concrete", CONCRETE_W
    for a, b, out, holes in (
            ((u0, v1), (u1 - 3.2, v1), (0, 1), [(1.6 + 3.6 * i, 3.2 + 3.6 * i, zg + 0.9, zg + 2.3, "win_grille", True)
                                                for i in range(5)] + [(19.5, 20.8, zg + 0.02, zg + 2.35, "door_wood", False)]),
            ((u1, v0), (u0, v0), (0, -1), [(2.0 + 4.2 * i, 3.6 + 4.2 * i, zg + 0.9, zg + 2.3, "win_grille", True) for i in range(5)]),
            ((u0, v0), (u0, v1), (-1, 0), [(2.0, 3.6, zg + 0.9, zg + 2.3, "win_grille", True),
                                           (6.0, 7.4, zg + 0.02, zg + 2.35, "door_wood", False)]),
    ):
        facade(m, A, mat, col, a, b, out, zg - 0.6, ze_w, holes, tile=3.0, depth=0.22)
    # the passage between the wing and the block (open to the platform): its back and sides
    pa0, pa1 = u1 - 3.2, u1
    m.face(mat, (pa0, v1 - 3.0, zg - 0.6), (pa1, v1 - 3.0, zg - 0.6), (pa1, v1 - 3.0, ze_w), (pa0, v1 - 3.0, ze_w),
           (0, 1, 0), col, tile=3.0)
    facade(m, A, mat, col, (pa0, v1 - 3.0), (pa0, v1), (1, 0), zg - 0.6, ze_w, [], tile=3.0)
    facade(m, A, mat, col, (pa1, v1), (pa1, v1 - 3.0), (-1, 0), zg - 0.6, ze_w, [], tile=3.0)
    m.face("mp_flp_concrete", (pa0, v1 - 3.0, ze_w - 0.4), (pa1, v1 - 3.0, ze_w - 0.4), (pa1, v1, ze_w - 0.4),
           (pa0, v1, ze_w - 0.4), (0, 0, -1), (180, 176, 168))
    m.picture("mp_flp_atlas", ((pa0 + pa1) / 2, v1 - 2.99), (0, 1), 1.6, 2.3, zg + 0.02, A.uv("door_glass"))
    m.box("mp_flp_plaster", u0 - 0.05, u1 + 0.05, v0 - 0.05, v1 + 0.05, zg - 0.6, zg + 0.25, PLINTH, skip=("+z", "-z"))
    hip_roof(m, u0 - 0.85, u1 + 0.4, v0 - 0.85, v1 + 0.2, ze_w, zg + 5.4, TILE)
    # ---- the old building: two storeys, pilasters, string course, cornice, shutters, hipped roof
    u0, u1, v0, v1 = BLOCK
    ze_b = zg + 7.05
    zs = zg + 3.55                     # string course
    mat, col = "mp_flp_plaster", PLASTER_Y
    W1 = lambda L, n: [((L - 0.0) * (i + 0.5) / n - 0.55, (L - 0.0) * (i + 0.5) / n + 0.55) for i in range(n)]
    for a, b, out, n_up, ground in (
            ((u0, v1), (u1, v1), (0, 1), 3, [("door_glass", 1.2, 2.5), ("win_glass", 1.1, 1.9), ("door_wood", 1.2, 2.5)]),
            ((u1, v0), (u0, v0), (0, -1), 3, [("win_glass", 1.1, 1.9), ("door_wood", 1.3, 2.6), ("win_glass", 1.1, 1.9)]),
            ((u1, v1), (u1, v0), (1, 0), 2, [("win_glass", 1.1, 1.9), ("win_glass", 1.1, 1.9)]),
            ((u0, v0), (u0, v1), (-1, 0), 2, []),
    ):
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        holes = []
        for i, (s0, s1) in enumerate(W1(L, n_up)):
            holes.append((s0, s1, zs + 0.75, zs + 2.75, "win_shut", True))
        for i, (cell, w, h) in enumerate(ground):
            sc = L * (i + 0.5) / len(ground)
            holes.append((sc - w / 2, sc + w / 2, zg + (0.02 if cell.startswith("door") else 0.95),
                          zg + (0.02 if cell.startswith("door") else 0.95) + h, cell, not cell.startswith("door")))
        facade(m, A, mat, col, a, b, out, zg - 0.6, ze_b, holes, tile=2.0, depth=0.2, frame=CORNICE)
    m.box("mp_flp_plaster", u0 - 0.05, u1 + 0.05, v0 - 0.05, v1 + 0.05, zg - 0.6, zg + 0.45, PLINTH, skip=("+z", "-z"))
    m.box("mp_flp_plaster", u0 - 0.07, u1 + 0.07, v0 - 0.07, v1 + 0.07, zs - 0.12, zs + 0.1, CORNICE, skip=("-z",))
    for (cu, cv) in ((u0, v0), (u0, v1), (u1, v0), (u1, v1)):
        m.box("mp_flp_plaster", cu - 0.36, cu + 0.36, cv - 0.36, cv + 0.36, zg + 0.45, ze_b - 0.25, PILASTER,
              skip=("+z", "-z"))
    # cornice: a moulded band and corbels under the eaves
    m.box("mp_flp_plaster", u0 - 0.12, u1 + 0.12, v0 - 0.12, v1 + 0.12, ze_b - 0.35, ze_b - 0.05, CORNICE, skip=("-z",))
    for uu in np.arange(u0 + 0.5, u1 - 0.3, 0.9):
        for vv, s in ((v0, -1), (v1, 1)):
            m.box("mp_flp_plaster", uu - 0.08, uu + 0.08, vv + s * 0.12, vv + s * 0.62, ze_b - 0.25, ze_b, CORNICE)
    for vv in np.arange(v0 + 0.5, v1 - 0.3, 0.9):
        for uu, s in ((u0, -1), (u1, 1)):
            m.box("mp_flp_plaster", uu + s * 0.12, uu + s * 0.62, vv - 0.08, vv + 0.08, ze_b - 0.25, ze_b, CORNICE)
    hip_roof(m, u0 - 0.75, u1 + 0.75, v0 - 0.75, v1 + 0.75, ze_b, zg + 8.85, TILE)
    m.box("mp_flp_plaster", 9.0, 9.6, -6.0, -5.4, zg + 7.6, zg + 9.6, (150, 92, 70))     # chimney
    m.box("mp_flp_plaster", 8.9, 9.7, -6.1, -5.3, zg + 9.6, zg + 9.75, CORNICE)
    # ---- the canopy along the track side, over platform 1 (wing and block)
    cu0, cu1 = WING[0] - 0.3, BLOCK[1] + 0.3
    cz = zg + 2.95
    cv0, cv1 = -0.45, 1.55
    # a lean-to of tiles on timber (the historic photos): it falls from the wall to a fascia over the platform
    rise = 0.55
    m.face("mp_flp_tiles", (cu0, cv1, cz + 0.12), (cu1, cv1, cz + 0.12), (cu1, cv0, cz + 0.12 + rise),
           (cu0, cv0, cz + 0.12 + rise), (0, rise / (cv1 - cv0), 1), TILE, tile=2.0)
    m.face("mp_flp_concrete", (cu0, cv0, cz + rise), (cu1, cv0, cz + rise), (cu1, cv1, cz), (cu0, cv1, cz),
           (0, -rise / (cv1 - cv0), -1), (196, 186, 170), tile=3.0)
    for uu in (cu0, cu1):
        m.face("mp_flp_concrete", (uu, cv0, cz + rise), (uu, cv1, cz), (uu, cv1, cz + 0.12), (uu, cv0, cz + 0.12 + rise),
               (1 if uu == cu1 else -1, 0, 0), (196, 186, 170), tile=3.0)
    m.box("mp_flp_metal", cu0, cu1, cv1 - 0.04, cv1 + 0.02, cz - 0.12, cz + 0.16, (110, 86, 62))
    for uu in np.arange(cu0 + 1.0, cu1 - 0.5, 3.0):
        m.box("mp_flp_metal", uu - 0.05, uu + 0.05, cv0, cv1 - 0.1, cz - 0.35, cz + 0.02, (110, 86, 62))
        d.box("mp_flp_paint", uu + 1.0, uu + 1.9, 0.4, 0.55, cz - 0.06, cz - 0.01, (250, 248, 236))   # lights
    # FLP name boards on the canopy fascia, both faces
    for uu in (-12.0, 7.5):
        d.picture("mp_flp_atlas", (uu, cv1 + 0.03), (0, 1), 1.9, 0.36, cz - 0.05, A.uv("name_magliaso"))
        d.picture("mp_flp_atlas", (uu, cv1 - 0.06), (0, -1), 1.9, 0.36, cz - 0.05, A.uv("name_magliaso"))
    # the timetable cases and the vending machine at the wing
    for uu in (-17.0, -4.5):
        d.box("mp_flp_metal", uu - 0.35, uu + 0.35, -0.43, -0.37, zg + 1.0, zg + 2.0, (220, 220, 216))
        d.picture("mp_flp_atlas", (uu, -0.36), (0, 1), 0.62, 0.88, zg + 1.06, A.uv("timetable"))
    vz = z1(-24.8, -0.6)
    m.box("mp_flp_metal", -25.4, -24.6, -1.4, -0.5, vz, vz + 1.9, (200, 30, 30))
    d.picture("mp_flp_atlas", (-25.41, -0.95), (-1, 0), 0.86, 1.72, vz + 0.1, A.uv("vending"))
    m.box("mp_flp_metal", -21.0, -20.45, 0.2, 0.75, z1(-20.7, 0.5), z1(-20.7, 0.5) + 1.7, (236, 110, 40))
    d.picture("mp_flp_atlas", (-20.72, 0.76), (0, 1), 0.52, 1.18, z1(-20.7, 0.5) + 0.35, A.uv("tickets"))
    # ---- platform 1: lamps, benches, signs, clock, departure board
    for uu in (-44.0, -32.0, 22.0, 34.0, 46.0, 58.0, 70.0):
        vv = t1.v(uu) - EDGE - 0.9
        lamp(m, d, (uu, vv), z1(uu, vv))
    for uu in (-36.0, 26.0, 50.0):
        vv = t1.v(uu) - EDGE - 1.1
        bench(m, (uu, vv), z1(uu, vv))
    uu = 16.5
    vv = t1.v(uu) - EDGE - 0.75
    zz = z1(uu, vv)
    pole_sign(m, d, A, (uu, vv), zz, (1, 0), "dir1", 1.6, 0.48, 2.65, pole_h=3.4)
    d.cyl("mp_flp_metal", (uu, vv), 0.06, zz + 2.0, zz + 2.6, (90, 92, 94), k=8)
    for s in (1, -1):
        d.picture("mp_flp_cut", (uu + s * 0.07, vv), (s, 0), 0.5, 0.5, zz + 2.05, A.uv("clock"))
    uu = -30.0
    vv = t1.v(uu) - EDGE - 0.8
    pole_sign(m, d, A, (uu, vv), z1(uu, vv), (1, 0), "board", 1.1, 0.37, 2.55)
    uu = 40.0
    vv = t1.v(uu) - EDGE - 0.8
    pole_sign(m, d, A, (uu, vv), z1(uu, vv), (1, 0), "name_magliaso", 1.9, 0.36, 2.4)
    # ---- platform 2: shelter, signs, board, benches, lamps, railing along the road, the underpass head
    zf2 = lambda u, v: z2(u, v)
    su0, su1 = -5.2, 3.8
    vb = float(np.interp((su0 + su1) / 2, [p[0] for p in P2_OUTER], [p[1] for p in P2_OUTER])) - 0.35
    vf = vb - 1.7
    sz = z2((su0 + su1) / 2, vb)
    for uu in (su0, (su0 + su1) / 2, su1):
        for vv in (vb, vf):
            m.box("mp_flp_metal", uu - 0.05, uu + 0.05, vv - 0.05, vv + 0.05, sz - 0.1, sz + 2.55, (70, 74, 78))
    m.box("mp_flp_metal", su0 - 0.1, su1 + 0.1, vf - 0.25, vb + 0.15, sz + 2.55, sz + 2.65, (70, 74, 78))
    d.face("mp_flp_glass", (su0, vf - 0.2, sz + 2.66), (su1, vf - 0.2, sz + 2.66), (su1, vb + 0.1, sz + 2.66),
           (su0, vb + 0.1, sz + 2.66), (0, 0, 1), (255, 255, 255), uvs=[(0, 0), (1, 0), (1, 1), (0, 1)])
    for (a, b, nn) in (((su0, vb - 0.02), (su1, vb - 0.02), (0, -1)), ((su0, vb), (su0, vf + 0.6), (-1, 0)),
                       ((su1, vf + 0.6), (su1, vb), (1, 0))):
        for s in (1, -1):
            d.face("mp_flp_glass", (a[0], a[1], sz + 0.12), (b[0], b[1], sz + 0.12), (b[0], b[1], sz + 2.4),
                   (a[0], a[1], sz + 2.4), (s * nn[0], s * nn[1], 0), (255, 255, 255), uvs=[(0, 0), (1, 0), (1, 1), (0, 1)])
    bench(m, ((su0 + su1) / 2 - 2.0, vb - 0.4), sz)
    bench(m, ((su0 + su1) / 2 + 2.0, vb - 0.4), sz)
    d.picture("mp_flp_atlas", ((su0 + su1) / 2, vb - 0.04), (0, -1), 1.9, 0.36, sz + 2.05, A.uv("name_magliaso"))
    for uu in (-36.0, 26.0):
        vv = t2.v(uu) + EDGE + 1.0
        pole_sign(m, d, A, (uu, vv), z2(uu, vv), (1, 0), "dir2", 1.6, 0.48, 2.65)
    uu = 14.0
    vv = t2.v(uu) + EDGE + 1.0
    pole_sign(m, d, A, (uu, vv), z2(uu, vv), (1, 0), "board", 1.1, 0.37, 2.55)
    for uu in (-40.0, -28.0, -10.0, 9.0, 22.0, 36.0, 50.0, 64.0, 75.0):
        vv = float(np.interp(uu, [p[0] for p in P2_OUTER], [p[1] for p in P2_OUTER])) - 0.45
        if NOTCH[0] - 0.5 < uu < NOTCH[1] + 0.5:
            vv = NOTCH[2] - 0.45
        lamp(m, d, (uu, vv), z2(uu, vv))
    for uu in (32.0, 44.0, 58.0):
        vv = float(np.interp(uu, [p[0] for p in P2_OUTER], [p[1] for p in P2_OUTER])) - 1.0
        bench(m, (uu, vv), z2(uu, vv))
    rail_pts = [(u, v - 0.12) for u, v in P2_OUTER if u > NOTCH[1] - 0.1]
    rail_pts[0] = (NOTCH[1] + 0.1, rail_pts[0][1])
    railing(m, d, A, rail_pts[:-1] + [(74.0, float(np.interp(74.0, *zip(*P2_OUTER))) - 0.12)], zf2)
    railing(m, d, A, [(-38.0, 11.06), (NOTCH[0] - 0.1, 11.31)], zf2)
    # the underpass: the stair head in the notch (walls, railing, the first steps into the dark)
    n0, n1, w0, w1 = NOTCH
    gz = terrain(*fr.W((n0 + n1) / 2, (w0 + w1) / 2, 0)[:2])
    zt = z2(n1, w0)
    for a, b, nn in (((n0, w0), (n1, w0), (0, -1)), ((n1, w1), (n0, w1), (0, 1)), ((n0, w1), (n0, w0), (-1, 0))):
        m.box("mp_flp_concrete", min(a[0], b[0]) - (0.1 if nn[0] else 0), max(a[0], b[0]) + (0.1 if nn[0] else 0),
              min(a[1], b[1]) - (0.1 if nn[1] or nn[0] else 0), max(a[1], b[1]) + (0.1 if nn[1] or nn[0] else 0),
              gz - 0.3, zt + 0.15, (196, 194, 188), tile=3.0)
    d.face("mp_flp_atlas", (n0 + 0.15, w0 + 0.12, gz + 0.04), (n1 - 0.05, w0 + 0.12, gz + 0.04),
           (n1 - 0.05, w1 - 0.12, gz + 0.04), (n0 + 0.15, w1 - 0.12, gz + 0.04), (0, 0, 1), (255, 255, 255),
           uvs=[A.uv("stair")[i] for i in (1, 0, 3, 2)])
    railing(m, d, A, [(n1, w0 - 0.05), (n0 - 0.05, w0 - 0.05), (n0 - 0.05, w1 + 0.05), (n1 - 1.0, w1 + 0.05)],
            lambda u, v: zt + 0.15, h=0.95)
    stats["magliaso_platform_m2"] = [round(p1.area, 1), round(p2.area, 1)]
    clear = [shapely.Polygon(fr.W(*np.array(p.exterior.coords).T, 0)[:, :2]) for p in (p1, p2)]
    bw = [shapely.box(WING[0] - 1.0, WING[2] - 1.0, BLOCK[1] + 1.0, WING[3] + 2.1)]
    clear += [shapely.Polygon(fr.W(*np.array(b.exterior.coords).T, 0)[:, :2]) for b in bw]
    notch = shapely.box(NOTCH[0] - 0.2, NOTCH[2] - 0.2, NOTCH[1] + 0.2, NOTCH[3] + 0.2)
    clear.append(shapely.Polygon(fr.W(*np.array(notch.exterior.coords).T, 0)[:, :2]))
    bld = shapely.Polygon(fr.W(*np.array(bw[0].exterior.coords).T, 0)[:, :2])
    return m, d, clear, bld, Z_FLOOR + 10.5


# ------------------------------------------------------------------ Magliaso Paese
FR_P = (1680.0, -905.0, 35.4)
# east edge of the platform (OSM way 608461290, frame of FR_P)
PP_OUTER = [(-19.0, -0.09), (-8.73, 0.59), (-6.55, 0.66), (-5.2, 0.64), (0.2, 0.78), (2.15, 0.71), (15.26, 0.44),
            (30.88, -0.18), (46.24, -1.9)]
SHELTER = (-6.4, -1.8, 0.9, 3.4)
CABINET = (3.5, 5.6, 1.3, 2.9)


def paese(zi, lv, files, A, terrain, stats):
    fr = Frame(*FR_P)
    m, d = Mesh(fr), Mesh(fr)
    P = rail_heads(zi, lv, fr.O, 80)
    t = Track(fr, P, -7.0, 0.5, -26, 48)
    stats["paese_axis"] = {"v": [round(float(t.v(u)), 2) for u in (-20, 0, 20, 40)],
                           "rail_z": [round(float(t.z(u)), 2) for u in (-20, 0, 20, 40)]}
    pp, zp = platform(m, d, A, fr, t, +1, PP_OUTER, -19.0, 46.0, 0.35, terrain, tactile=False, ramp=(-19.0, -14.5))
    # the shelter: grey concrete box, open to the platform, a window in each end, a flat roof with an overhang
    u0, u1, v0, v1 = SHELTER
    g = min(terrain(*fr.W(u, v, 0)[:2]) for u in (u0, u1) for v in (v0, v1))
    zs = max(g + 0.05, zp(-4.0, 0.5) - 0.02)
    m.box("mp_flp_concrete", u0 - 0.1, u1 + 0.1, v0 - 0.1, v1 + 0.1, g - 0.4, zs, (176, 176, 172), skip=("-z",), tile=3.0)
    wall = SHELTER_GREY
    facade(m, A, "mp_flp_concrete", wall, (u1, v1), (u0, v1), (0, 1), zs, zs + 2.6, [], tile=3.0)
    facade(m, A, "mp_flp_concrete", wall, (u0, v1), (u0, v0), (-1, 0), zs, zs + 2.6,
           [(0.6, 1.9, zs + 0.9, zs + 2.1, "win_glass", False)], tile=3.0, depth=0.15)
    facade(m, A, "mp_flp_concrete", wall, (u1, v0), (u1, v1), (1, 0), zs, zs + 2.6,
           [(0.6, 1.9, zs + 0.9, zs + 2.1, "win_glass", False)], tile=3.0, depth=0.15)
    for uu in (u0, u1):
        m.box("mp_flp_concrete", uu - 0.12, uu + 0.12, v0, v1, zs, zs + 2.6, wall, skip=("-z",), tile=3.0)
    m.box("mp_flp_concrete", u0, u1, v1 - 0.12, v1 + 0.12, zs, zs + 2.6, wall, skip=("-z",), tile=3.0)
    m.box("mp_flp_metal", u0 - 0.35, u1 + 0.35, v0 - 0.45, v1 + 0.3, zs + 2.6, zs + 2.82, (70, 72, 74))
    m.box("mp_flp_concrete", u0, u1, v0, v1, zs + 2.45, zs + 2.6, (190, 190, 186), skip=("+z",))
    bench(m, ((u0 + u1) / 2, v1 - 0.45), zs)
    d.picture("mp_flp_atlas", ((u0 + u1) / 2, v1 - 0.13), (0, -1), 1.6, 0.53, zs + 1.75, A.uv("logo_paese"))
    d.picture("mp_flp_atlas", ((u0 + u1) / 2 - 1.3, v1 - 0.13), (0, -1), 0.5, 0.7, zs + 0.95, A.uv("timetable"))
    # the technical cabinet beside it
    u0, u1, v0, v1 = CABINET
    gc = min(terrain(*fr.W(u, v, 0)[:2]) for u in (u0, u1) for v in (v0, v1))
    m.box("mp_flp_concrete", u0, u1, v0, v1, gc - 0.4, gc + 2.3, (164, 166, 166), tile=3.0)
    m.box("mp_flp_metal", u0 - 0.1, u1 + 0.1, v0 - 0.1, v1 + 0.1, gc + 2.3, gc + 2.42, (80, 82, 84))
    d.picture("mp_flp_atlas", (u0 - 0.01, (v0 + v1) / 2), (-1, 0), 0.9, 2.0, gc + 0.02, A.uv("door_glass"), (150, 150, 150))
    # the totem on the lawn by the road, the departure board, the lamps, the name board, the ramp railing
    tu, tv = -16.3, 3.9
    gt = terrain(*fr.W(tu, tv, 0)[:2])
    m.box("mp_flp_metal", tu - 0.42, tu + 0.42, tv - 0.17, tv + 0.17, gt - 0.2, gt + 1.95, FLP_ORANGE)
    d.picture("mp_flp_atlas", (tu, tv - 0.18), (0, -1), 0.82, 1.9, gt + 0.03, A.uv("totem"))
    d.picture("mp_flp_atlas", (tu, tv + 0.18), (0, 1), 0.82, 1.9, gt + 0.03, A.uv("totem"))
    uu = -12.0
    vv = t.v(uu) + EDGE + 0.85
    pole_sign(m, d, A, (uu, vv), zp(uu, vv), (0, -1), "board", 1.1, 0.37, 2.55)
    for uu in (-9.0, 10.0, 26.0, 40.0):
        vv = float(np.interp(uu, *zip(*PP_OUTER))) - 0.35
        lamp(m, d, (uu, vv), zp(uu, vv))
    uu = 18.0
    vv = t.v(uu) + EDGE + 0.9
    pole_sign(m, d, A, (uu, vv), zp(uu, vv), (0, -1), "name_paese", 1.9, 0.36, 2.4)
    for uu in (4.0, 32.0):
        vv = float(np.interp(uu, *zip(*PP_OUTER))) - 0.7
        bench(m, (uu, vv), zp(uu, vv))
    ramp_rail = [(-19.0, float(np.interp(-19.0, *zip(*PP_OUTER))) - 0.1), (-14.0, float(np.interp(-14.0, *zip(*PP_OUTER))) - 0.1)]
    railing(m, d, A, ramp_rail, lambda u, v: zp(u, v))
    stats["paese_platform_m2"] = round(pp.area, 1)
    clear = [shapely.Polygon(fr.W(*np.array(pp.exterior.coords).T, 0)[:, :2])]
    for b in (SHELTER, CABINET):
        bx = shapely.box(b[0] - 0.5, b[2] - 0.5, b[1] + 0.5, b[3] + 0.5)
        clear.append(shapely.Polygon(fr.W(*np.array(bx.exterior.coords).T, 0)[:, :2]))
    tot = shapely.box(tu - 0.8, tv - 0.6, tu + 0.8, tv + 0.6)
    clear.append(shapely.Polygon(fr.W(*np.array(tot.exterior.coords).T, 0)[:, :2]))
    return m, d, clear, None, 0.0


# ------------------------------------------------------------------ cutting the old pieces out
CUT_GROUPS = ("buildings", "roads/surfaces", "roads/sidewalks", "roads/markings", "walls", "props")


def _rules(clear, bld, bld_top):
    from shapely import contains_xy
    flat = shapely.union_all([c.buffer(-0.08) for c in clear])
    bldp = bld.buffer(0.4) if bld is not None else None

    def surf(c):
        return contains_xy(flat, c[..., 0], c[..., 1])

    def build(c):
        r = surf(c)
        if bldp is not None:
            r |= contains_xy(bldp, c[..., 0], c[..., 1]) & (c[..., 2] < bld_top)
        return r
    return surf, build


def stazioni_flp_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    rel = f"art/shapes/{GROUP}"
    shape, dshape = f"{lv}/{rel}/stazioni.dae", f"{lv}/{rel}/stazioni_decor.dae"
    if shape in zi.NameToInfo:
        print("stazioni_flp: the level has the stations already, nothing done", flush=True)
        return 0
    files, A = textures()
    terrain = Terrain(zi, lv)
    stats = {"removed": {}, "objects_dropped": [], "forest_dropped": {}}
    sites = []
    for fn in (magliaso, paese):
        m, d, clear, bld, top = fn(zi, lv, files, A, terrain, stats)
        sites.append((m, d, clear, bld, top))
    clear_all = [c for s in sites for c in s[2]]
    rules = [_rules(s[2], s[3], s[4]) for s in sites]
    surf_rule = lambda c: np.any([r[0](c) for r in rules], axis=0)
    build_rule = lambda c: np.any([r[1](c) for r in rules], axis=0)
    zone = shapely.union_all(clear_all)
    bx = zone.buffer(5).bounds
    new_files, gone, drop = {}, set(), {}
    from shapely import contains_xy
    for f in zi.namelist():
        if not f.endswith("items.level.json") or not any(f"/MissionGroup/{g}/" in f or f.endswith(f"/MissionGroup/{g}/items.level.json")
                                                          for g in CUT_GROUPS):
            continue
        if f"/{GROUP}/" in f:
            continue
        for l in zi.read(f).decode("utf-8").splitlines():
            if not l.strip():
                continue
            o = json.loads(l)
            sn = o.get("shapeName", "").lstrip("/")
            if o.get("class") != "TSStatic" or sn not in zi.NameToInfo or not sn.endswith(".dae"):
                continue
            pos = np.asarray(o.get("position", [0, 0, 0]), np.float64)
            if pos[2] != 0.0:
                # a single object (Italy's clutter, a sign, a pole): dropped when it stands in the cleared zone
                if "/props/" in f and contains_xy(zone, pos[0], pos[1]):
                    drop.setdefault(f, set()).add(o.get("persistentId"))
                    stats["objects_dropped"].append(sn.rsplit("/", 1)[1])
                continue
            if any(abs(x) > 1e-6 for x in (o.get("rotationMatrix") or [1, 0, 0, 0, 1, 0, 0, 0, 1])[1:4]):
                continue
            if not (bx[0] - 400 < pos[0] < bx[2] + 400 and bx[1] - 400 < pos[1] < bx[3] + 400):
                continue
            s = zi.read(sn).decode("utf-8")
            V = optimize_level.parse(s)[0] + pos
            if not ((V[:, 0] > bx[0]) & (V[:, 0] < bx[2]) & (V[:, 1] > bx[1]) & (V[:, 1] < bx[3])).any():
                continue
            rule = build_rule if "/buildings/" in f else surf_rule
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
    # forest items (trees, verge tufts, street objects) standing on the platforms or in the buildings
    pat = re.compile(r'"pos":\[([-0-9.e]+),([-0-9.e]+),')
    for f in zi.namelist():
        if not (f.startswith(f"{lv}/forest/") and f.endswith(".forest4.json")):
            continue
        lines = zi.read(f).decode("utf-8").splitlines()
        keep, k = [], 0
        for l in lines:
            mm = pat.search(l)
            if mm:
                x, y = float(mm.group(1)), float(mm.group(2))
                if bx[0] < x < bx[2] and bx[1] < y < bx[3] and contains_xy(zone, x, y):
                    k += 1
                    continue
            keep.append(l)
        if k:
            stats["forest_dropped"][f.rsplit("/", 1)[1]] = k
            new_files[f] = ("\n".join(keep) + "\n").encode("utf-8")
    print("stazioni_flp: removed %s, objects dropped %d, forest items dropped %s" % (
        stats["removed"], len(stats["objects_dropped"]), stats["forest_dropped"]), flush=True)
    tmpd = os.path.join(os.environ.get("TEMP", "/tmp"), f"flp_{os.getpid()}")
    os.makedirs(tmpd, exist_ok=True)
    files["t_flp_atlas.png"] = A.im
    for fn, im in files.items():
        p = os.path.join(tmpd, fn)
        im.save(p)
        new_files[f"{lv}/{rel}/{fn}"] = open(p, "rb").read()
    items = []
    for (m, d, clear, bld, top), base in zip(sites, ("stazioni", "stazioni_paese")):
        c = np.asarray(m.fr.O)
        origin = np.array([c[0], c[1], 280.0])
        for mesh, name, col in ((m, base, True), (d, base + "_decor", False)):
            mb = mesh.builder(origin)
            stats[f"triangles_{name}"] = mb.triangle_count()
            p = os.path.join(tmpd, name + ".dae")
            mb.write_dae(p, name=name, origin=origin, detail=2, orient=False)
            sp = f"{lv}/{rel}/{name}.dae"                    # stazioni.dae: the marker of a level that has them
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
    src = new_files.get(props_items) or zi.read(props_items)
    groups = [json.loads(l) for l in src.decode("utf-8").splitlines() if l.strip()]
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
    print("stazioni_flp: %s triangles, written in %.0f s" % (
        {k: v for k, v in stats.items() if k.startswith("triangles")}, time.time() - t0), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(stats, open(report, "w"), indent=1)
    return 0
