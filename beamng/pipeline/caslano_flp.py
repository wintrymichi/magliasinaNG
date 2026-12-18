"""Caslano centre by the FLP stop: the Migros with the post office and the bar at its north-east end, and the stop
itself (platform shelter, name boards, ticket machine, platform edge), modelled by hand (v3.2, 2026-12-18, michi:
"tutti quelli che mi hai proposto, 1 thread per edificio").

The level had the shop as the swissBUILDINGS3D box with the generic house facades (rows of shuttered windows on a
supermarket), the parody sign of shopfronts.py on the parking side, and nothing on the platform but the grey canopy of
the survey near the level crossing. The open photos of the place are few (Mapillary 2016 along the Via Cantonale, the
shop is out of their view; no Panoramax, no KartaView; Commons only the old station building): the shapes follow the
SWISSIMAGE orthophoto (2024) and the survey, the look the usual one of a small Migros of the 2010s in Ticino:

- the shop (survey footprint 55.1 x 16.7 m, flat roof at 294.0): light grey metal panels over a dark concrete plinth,
  a white attic band with the orange letters on the parking side and on the south-west end towards Via Stazione, the
  orange box with the letter on the north-west corner; the entrance under a flat canopy along the north-east half of
  the parking side (survey roof at 292.0), shop windows there, the trolley shelter by it; posters on the blind part;
  the back (south-east) plain with a roller door; the roof gravel with the solar panels of the orthophoto (rows over
  most of it) and the plant at the north-east part;
- the post office in the low annex on the north-east end (survey roof at 293.0): the yellow fascia with the black
  letters and the red mark, its glass door, the post box; the bar in the north corner of the shop: its glass front,
  the terrace with white umbrellas by the parking (orthophoto);
- the stop: the glass shelter on the platform (14 m, orthophoto) with its bench, the blue name boards with white
  letters at both ends of the platform and on the shelter, the timetable case, the ticket machine, the waste bins,
  and the white safety line along the platform edge.

Signs use the level's look-alike names (shopfronts.BRANDS: "MIGRUS", "LA PASTA"; the bar "Amore di" turned like any
independent name: "Caffè Amare"); no railway logo anywhere; the stop's name board says Caslano, as every place
name of the map.

A frame along the shop: u along its long side towards the north-east (azimuth 49.6 deg) from its west corner O, v
across it towards the south-east (the frame of negozi_magliaso: left-handed, signs' right vectors as there), z up.
The old pieces are cut out of the merged shapes (buildings and their details/relief/extras, shopfronts) by triangle
centroid, on every geometry of a DAE. shopfronts.py leaves the OSM places out (shopfronts.HANDMADE). Two shapes:
buildings, shelter and posts with collision, signs, lines and roof plant without (decor, collisionType None).

A finishing step (after negozi_magliaso, before lod); alone: python build_level.py --finish caslano_flp. Not
idempotent: it refuses a level that has the shapes already.
"""
import json, math, os, time, zipfile
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import bng
import optimize_level
import da_renato as dr
from config import LEVEL_NAME

GROUP = "caslano_flp"
O = np.array([588.9, -1605.3])
AZ = math.radians(49.6)
T = np.array([math.sin(AZ), math.cos(AZ)])          # along the shop, towards the north-east
N = np.array([T[1], -T[0]])                         # across it, towards the south-east (the back)
OSM_IDS = ("n5686249444", "n5686249443", "n13195231780")   # Migros, La Posta, the bar "Amore di"

# the survey (frame, measured on the built level)
SHOP = (0.0, 55.1, 0.0, 16.65)
SHOP_TOP = 294.0
CANOPY = (32.2, 52.4, -1.35, 0.0)
CANOPY_TOP = 292.0
ANNEX = (55.1, 58.0, 3.35, 13.2)
ANNEX_TOP = 293.0
TRACK_V = -43.65                                    # the track's centre line (rail heads at 290.0-290.2)
EDGE_V = TRACK_V + 1.75                             # the platform edge
SHELTER = (32.0, 46.2, -39.7, -37.0)
PLATFORM_U = (-14.0, 60.0)

# colours (sRGB)
PANEL = (204, 206, 208)
PLINTH = (92, 94, 96)
WHITE = (240, 240, 236)
ORANGE = (255, 102, 0)
ALU = (72, 74, 76)
STEEL = (64, 68, 72)
YELLOW = (255, 204, 0)
SBB_BLUE = (32, 52, 110)
RED = (220, 0, 20)
CONCRETE = (186, 184, 178)
INTER_B, INTER_BL = "/usr/share/fonts/opentype/inter/Inter-Bold.otf", "/usr/share/fonts/opentype/inter/Inter-Black.otf"
INTER_SB = "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"


def W(u, v, z):
    u, v, z = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float), np.asarray(z, float))
    xy = O + u[..., None] * T + v[..., None] * N
    return np.concatenate([xy, z[..., None]], -1)


def frame(P):
    d = np.asarray(P)[..., :2] - O
    return d @ T, d @ N


RIGHT = {"+v": (1.0, 0.0), "-v": (-1.0, 0.0), "+u": (0.0, -1.0), "-u": (0.0, 1.0)}   # seen from outside
NORM = {"+v": (0, 1, 0), "-v": (0, -1, 0), "+u": (1, 0, 0), "-u": (-1, 0, 0)}
BACK = {"+u": "-u", "-u": "+u", "+v": "-v", "-v": "+v"}


class Mesh(dr.Mesh):
    """da_renato's mesh in this site's frame (as negozi_magliaso.Mesh)."""

    def face(self, mat, a, b, c, d, nf, col, tile=1.0, uvs=None):
        Fp = [W(*p) for p in (a, b, c, d)]
        n2 = nf[0] * T + nf[1] * N
        n = np.array([n2[0], n2[1], nf[2]])
        if uvs is None:
            ax = np.abs(np.array(nf, float))
            if ax[2] > 0.7:
                uvs = [(p[0] / tile, p[1] / tile) for p in (a, b, c, d)]
            else:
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
        self.face(mat, (a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1), (out[0], out[1], 0), col, tile)

    def sign(self, mat, cu, cv, z0, w, h, facing, A, cell, off=0.0, col=(255, 255, 255)):
        """A picture of the atlas on a vertical quad centred at (cu, cv), facing '+v', '-v', '+u' or '-u'."""
        r = np.array(RIGHT[facing])
        nf = NORM[facing]
        c = np.array([cu, cv]) + off * np.array(nf[:2])
        a, b = c - r * w / 2, c + r * w / 2
        self.face(mat, (a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z0 + h), (a[0], a[1], z0 + h), nf, col,
                  uvs=A.uv(cell))

    def prism(self, mat, poly, z0, z1, col, tile=1.0, top=None):
        """Walls of a ring of frame points (any winding) from z0 to z1, facing out."""
        P = np.asarray(poly, float)
        area = 0.5 * np.sum(P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1])
        for i in range(len(P)):
            a, b = P[i], P[(i + 1) % len(P)]
            e = b - a
            out = np.array([e[1], -e[0]]) if area > 0 else np.array([-e[1], e[0]])
            out /= max(np.linalg.norm(out), 1e-9)
            self.wall(mat, a, b, z0, z1, out, col, tile)

    def sign2(self, mat, cu, cv, z0, w, h, facing, A, cell, t=0.06, col=(255, 255, 255), back=None):
        """A board of thickness t printed on both faces (the back with `back` or the same picture)."""
        nf = np.array(NORM[facing][:2])
        self.sign(mat, cu, cv, z0, w, h, facing, A, cell, off=t / 2 + 0.005, col=col)
        self.sign(mat, cu, cv, z0, w, h, BACK[facing], A, back or cell, off=t / 2 + 0.005, col=col)


# ------------------------------------------------------------------ the ground
class Ground:
    """Heights of the paved surfaces (roads/surfaces, the yards and the platform) where there are some, else the
    terrain + 0.1 (the yards are meshed 10 cm over it)."""

    def __init__(self, root, lv, zi):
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
        self.tris = self._surfaces(zi, lv)

    def _surfaces(self, zi, lv):
        c = O + 30 * T - 15 * N
        out = []
        f = f"{lv}/main/MissionGroup/roads/surfaces/items.level.json"
        if f not in zi.NameToInfo:
            return np.zeros((0, 3, 3))
        for l in zi.read(f).decode("utf-8").splitlines():
            if not l.strip():
                continue
            o = json.loads(l)
            sn = o.get("shapeName", "").lstrip("/")
            if o.get("class") != "TSStatic" or sn not in zi.NameToInfo:
                continue
            pos = np.asarray(o.get("position", [0, 0, 0]), np.float64)
            V, _, _, _, parts, _ = optimize_level.parse(zi.read(sn).decode("utf-8"))
            V = V + pos
            for mat, idx in parts:
                if "wall" in mat or "kerb" in mat:
                    continue
                tri = V[idx[:, 0]].reshape(-1, 3, 3)
                cc = tri.mean(1)
                k = np.hypot(cc[:, 0] - c[0], cc[:, 1] - c[1]) < 110
                if k.any():
                    tri = tri[k]
                    nz = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])[:, 2]
                    out.append(tri[np.abs(nz) > 1e-6])
        return np.concatenate(out) if out else np.zeros((0, 3, 3))

    def terrain(self, x, y):
        fx, fy = (x - self.x0) / self.sq, (y - self.y0) / self.sq
        c, r = int(fx), int(fy)
        a, b = fx - c, fy - r
        h = np.asarray(self.q[r:r + 2, c:c + 2], np.float64) / 65535.0 * self.maxh + self.z0
        return float((h[0, 0] * (1 - a) + h[0, 1] * a) * (1 - b) + (h[1, 0] * (1 - a) + h[1, 1] * a) * b)

    def __call__(self, u, v):
        x, y = W(u, v, 0)[:2]
        t = self.terrain(x, y)
        if len(self.tris):
            A, B, C = self.tris[:, 0], self.tris[:, 1], self.tris[:, 2]
            d = (B[:, 1] - C[:, 1]) * (A[:, 0] - C[:, 0]) + (C[:, 0] - B[:, 0]) * (A[:, 1] - C[:, 1])
            l1 = ((B[:, 1] - C[:, 1]) * (x - C[:, 0]) + (C[:, 0] - B[:, 0]) * (y - C[:, 1])) / d
            l2 = ((C[:, 1] - A[:, 1]) * (x - C[:, 0]) + (A[:, 0] - C[:, 0]) * (y - C[:, 1])) / d
            l3 = 1 - l1 - l2
            k = (l1 >= -1e-6) & (l2 >= -1e-6) & (l3 >= -1e-6)
            if k.any():
                z = l1[k] * A[k, 2] + l2[k] * B[k, 2] + l3[k] * C[k, 2]
                z = z[np.abs(z - t) < 2.5]
                if len(z):
                    return float(z.max())
        return t + 0.1


# ------------------------------------------------------------------ textures
def _letter_m(d, box, col, width_frac=0.16):
    """A plain block M (the shop's box sign), drawn as strokes."""
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    t = w * width_frac
    d.rectangle([x0, y0, x0 + t, y1], fill=col)
    d.rectangle([x1 - t, y0, x1, y1], fill=col)
    d.polygon([(x0, y0), (x0 + t, y0), (x0 + w / 2 + t / 2, y0 + h * 0.62), (x0 + w / 2 - t / 2, y0 + h * 0.62)], fill=col)
    d.polygon([(x1, y0), (x1 - t, y0), (x0 + w / 2 - t / 2, y0 + h * 0.62), (x0 + w / 2 + t / 2, y0 + h * 0.62)], fill=col)


def _fork(d, cx, cy, s, col):
    """The red mark of the post's look-alike (shopfronts 'fork'): a small fork."""
    for i in (-1, 0, 1):
        d.rectangle([cx + i * 0.28 * s - 0.06 * s, cy - 0.5 * s, cx + i * 0.28 * s + 0.06 * s, cy], fill=col)
    d.rectangle([cx - 0.34 * s, cy - 0.04 * s, cx + 0.34 * s, cy + 0.1 * s], fill=col)
    d.rectangle([cx - 0.07 * s, cy + 0.1 * s, cx + 0.07 * s, cy + 0.62 * s], fill=col)


def textures():
    rng = np.random.default_rng(2026)
    A = dr.Atlas(4096)
    F = dr._font
    # ---- Migros look-alike: orange letters on alpha, the box with the M
    im = Image.new("RGBA", (1800, 340), (0, 0, 0, 0))
    dr._ctext(ImageDraw.Draw(im), (0, 0, 1800, 340), "MIGRUS", F(INTER_BL, 300), ORANGE + (255,), spacing=18)
    A.put("migrus_letters", im)
    im = Image.new("RGBA", (600, 600), ORANGE + (255,))
    d = ImageDraw.Draw(im)
    # "Mg", not the single M: the box with the M alone read as the real mark in the game (joint test 2026-12-18)
    dr._ctext(d, (20, 100, 580, 500), "Mg", F(INTER_BL, 290), (255, 255, 255, 255))
    A.put("m_box", im)
    # posters on the blind part of the front: offers (orange header, fruit and prices)
    for k, (title, col) in enumerate((("Offerte", (60, 150, 50)), ("Frutta e verdura", (230, 120, 20)),
                                      ("Pane fresco", (170, 110, 50)), ("Prezzi bassi", ORANGE))):
        im = Image.new("RGBA", (500, 700), (250, 250, 246, 255))
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, 499, 120], fill=ORANGE)
        dr._ctext(d, (0, 0, 500, 120), "MIGRUS", F(INTER_BL, 80), (255, 255, 255))
        for _ in range(26):
            r = int(rng.integers(22, 50))
            x, y = int(rng.integers(40, 460)), int(rng.integers(170, 520))
            c = tuple(int(v) for v in np.clip(np.array(col) + rng.integers(-40, 40, 3), 0, 255))
            d.ellipse([x - r, y - r, x + r, y + r], fill=c)
        dr._ctext(d, (0, 540, 500, 610), title, F(INTER_B, 54), (40, 40, 40))
        d.rounded_rectangle([140, 615, 360, 690], 18, fill=(250, 220, 0))
        dr._ctext(d, (140, 615, 360, 690), "%d.%02d" % (int(rng.integers(1, 9)), int(rng.choice([50, 90, 95]))),
                  F(INTER_BL, 56), (200, 0, 0))
        A.put(f"poster{k}", im)
    # the shop inside (shelves behind the windows), lit
    im = Image.new("RGBA", (512, 320), (232, 232, 226, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 511, 30], fill=(252, 252, 246))
    for r in range(4):
        y = 50 + 62 * r
        d.rectangle([0, y + 44, 511, y + 50], fill=(150, 150, 150))
        for i in range(44):
            x = int(rng.integers(0, 500))
            c = tuple(int(v) for v in rng.integers(60, 240, 3))
            d.rectangle([x, y + 8, x + int(rng.integers(8, 22)), y + 44], fill=c)
    d.rectangle([0, 300, 511, 319], fill=(200, 196, 186))
    A.put("shop_inside", im.filter(ImageFilter.GaussianBlur(1.0)))
    # ---- the post office's look-alike: yellow fascia with black letters and the red mark
    im = Image.new("RGBA", (1400, 260), YELLOW + (255,))
    d = ImageDraw.Draw(im)
    _fork(d, 150, 120, 150, RED)
    dr._ctext(d, (260, 0, 1400, 260), "LA PASTA", F(INTER_BL, 170), (20, 20, 20))
    A.put("pasta_fascia", im)
    im = Image.new("RGBA", (420, 420), YELLOW + (255,))
    d = ImageDraw.Draw(im)
    _fork(d, 210, 170, 190, RED)
    dr._ctext(d, (0, 300, 420, 400), "LA PASTA", F(INTER_BL, 66), (20, 20, 20))
    A.put("pasta_box", im)
    im = Image.new("RGBA", (300, 420), YELLOW + (255,))
    d = ImageDraw.Draw(im)
    d.rectangle([40, 70, 260, 96], fill=(30, 30, 30))
    _fork(d, 150, 230, 120, RED)
    dr._ctext(d, (0, 330, 300, 400), "LA PASTA", F(INTER_BL, 44), (20, 20, 20))
    A.put("postbox", im)
    im = Image.new("RGBA", (512, 320), (226, 228, 230, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 230, 511, 319], fill=(214, 214, 210))         # the counter
    d.rectangle([0, 224, 511, 232], fill=(250, 204, 0))
    for i in range(3):
        d.rectangle([40 + 160 * i, 120, 150 + 160 * i, 190], fill=(60, 64, 70))
    d.rectangle([0, 0, 511, 26], fill=(252, 252, 246))
    for i in range(6):
        d.rectangle([20 + 82 * i, 50, 80 + 82 * i, 100], fill=(250, 204, 0) if i % 2 else (230, 230, 226))
    A.put("post_inside", im.filter(ImageFilter.GaussianBlur(1.0)))
    # ---- the bar
    im = Image.new("RGBA", (900, 220), (44, 40, 38, 255))
    d = ImageDraw.Draw(im)
    dr._ctext(d, (0, 10, 900, 150), "Caffè Amare", F(INTER_B, 120), (246, 230, 200))
    dr._ctext(d, (0, 150, 900, 210), "bar  ·  gelateria", F(INTER_SB, 46), (210, 170, 110))
    A.put("bar_sign", im)
    im = Image.new("RGBA", (512, 320), (120, 90, 64, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 200, 511, 319], fill=(70, 50, 36))
    for i in range(5):
        d.ellipse([30 + 100 * i, 170, 90 + 100 * i, 210], fill=(230, 226, 214))
    d.rectangle([0, 0, 511, 24], fill=(250, 236, 200))
    for i in range(8):
        d.rectangle([10 + 62 * i, 60, 50 + 62 * i, 140], fill=tuple(int(v) for v in rng.integers(90, 230, 3)))
    A.put("bar_inside", im.filter(ImageFilter.GaussianBlur(1.2)))
    # ---- the stop: name board (blue, white letters, white rim), timetable case, ticket machine
    im = Image.new("RGBA", (1200, 260), SBB_BLUE + (255,))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 1199, 259], outline=(245, 245, 245), width=12)
    dr._ctext(d, (0, 0, 1200, 260), "Caslano", F(INTER_B, 170), (250, 250, 250))
    A.put("name_board", im)
    im = Image.new("RGBA", (400, 560), (250, 250, 250, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 399, 70], fill=(250, 214, 0))
    dr._ctext(d, (0, 0, 400, 70), "Partenze", F(INTER_B, 44), (20, 20, 20))
    for i in range(22):
        y = 90 + 20 * i
        d.rectangle([20, y, 20 + int(rng.integers(120, 360)), y + 8], fill=(70, 70, 70))
    A.put("timetable", im)
    im = Image.new("RGBA", (300, 640), (226, 228, 230, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 299, 90], fill=(210, 20, 30))
    dr._ctext(d, (0, 0, 300, 90), "Biglietti", F(INTER_B, 52), (255, 255, 255))
    d.rectangle([40, 130, 260, 330], fill=(30, 34, 40))                         # the screen
    d.rectangle([52, 142, 248, 318], fill=(70, 120, 170))
    for i in range(4):
        d.rectangle([60, 160 + 40 * i, 240, 188 + 40 * i], fill=(230, 236, 242))
    d.rectangle([80, 380, 220, 400], fill=(40, 40, 40))                         # coins, cards
    d.rectangle([90, 430, 210, 470], fill=(60, 60, 60))
    d.rectangle([70, 540, 230, 580], fill=(30, 30, 30))
    A.put("ticket", im)
    A.put("white", Image.new("RGBA", (16, 16), (255, 255, 255, 255)))
    files = {"t_caslano_atlas.png": A.im.convert("RGB"), "t_caslano_atlas_a.png": A.im}
    # ---- tiling textures
    n = 512
    y, x = np.mgrid[0:n, 0:n]

    def noise(scale, amp, seed):
        r = np.random.default_rng(seed)
        g = r.standard_normal((n // scale + 2, n // scale + 2))
        im = Image.fromarray(((g - g.min()) / np.ptp(g) * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC)
        return (np.asarray(im, np.float32) / 255 - 0.5) * 2 * amp

    # metal facade panels: 3 m a tile, panels 1.0 m high and 3 m long, thin dark joints, a little tone per panel
    pr = y // 171
    tone = np.random.default_rng(11).normal(0, 3, 3)[pr % 3]
    pn = 214 + tone + noise(48, 2, 12)
    pn[(y % 171) < 3] = 150
    pn[(x % 512) < 3] = 160
    files["t_caslano_panel.png"] = Image.fromarray(np.clip(np.repeat(pn[..., None], 3, -1), 0, 255).astype(np.uint8))
    # concrete plinth / shelter base: 2 m a tile
    cc = 170 + noise(24, 8, 13) + np.random.default_rng(3).normal(0, 7, (n, n))
    files["t_caslano_concrete.png"] = Image.fromarray(np.clip(np.repeat(cc[..., None], 3, -1), 0, 255).astype(np.uint8))
    # roof gravel
    rf = 150 + noise(16, 10, 14) + rng.normal(0, 16, (n, n))
    peb = rng.random((n, n))
    rf[peb > 0.985] += 40
    rf[peb < 0.02] -= 35
    files["t_caslano_roof.png"] = Image.fromarray(np.clip(np.stack([rf, rf * 0.99, rf * 0.96], -1), 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.5))
    # solar panels: 2 m a tile, two panels 1 x 1.7 m of cells
    pv = np.zeros((n, n, 3), np.float32) + [30, 44, 78]
    pv[(x % 21) < 1] = [150, 160, 175]
    pv[(y % 26) < 1] = [150, 160, 175]
    pv[(x % 256) < 5] = [190, 192, 196]
    pv[(y % 435) < 5] = [190, 192, 196]
    files["t_caslano_pv.png"] = Image.fromarray(np.clip(pv, 0, 255).astype(np.uint8))
    files["t_caslano_white.png"] = Image.new("RGB", (8, 8), (255, 255, 255))
    gl = np.zeros((64, 64, 3), np.float32) + [38, 44, 50]
    gl += np.linspace(16, -6, 64)[:, None, None]
    files["t_caslano_glass.png"] = Image.fromarray(np.clip(gl, 0, 255).astype(np.uint8))
    # the shelter's clear glass: light, mostly transparent (alpha), a faint band of dots at eye height
    cg = np.zeros((128, 128, 4), np.uint8) + np.array([200, 214, 222, 70], np.uint8)
    cg[60:68:3, ::3] = [240, 240, 240, 200]
    files["t_caslano_clear.png"] = Image.fromarray(cg, "RGBA")
    means = {k: float(np.asarray(files[k].convert("L"), np.float32).mean())
             for k in ("t_caslano_panel.png", "t_caslano_concrete.png")}
    return files, A, means


# ------------------------------------------------------------------ the buildings
class Site:
    def __init__(self, ground, A, means):
        self.g = ground
        self.A = A
        self.m = Mesh()          # with collision
        self.d = Mesh()          # decor, no collision
        self.rng = np.random.default_rng(35)
        self.P = lambda rgb: dr.tint(rgb, means["t_caslano_panel.png"])
        self.K = lambda rgb: dr.tint(rgb, means["t_caslano_concrete.png"])

    def zg(self, pts):
        return max(self.g(u, v) for u, v in pts)

    def unit(self, u, v, w, dd, h, z, col=(232, 232, 228)):
        self.d.box("mp_cas_metal", u - w / 2, u + w / 2, v - dd / 2, v + dd / 2, z, z + h, col, skip=("-z",))
        self.d.box("mp_cas_metal", u - w / 2 + 0.1, u + w / 2 - 0.1, v - dd / 2 + 0.1, v + dd / 2 - 0.1, z + h,
                   z + h + 0.06, (90, 92, 94), skip=("-z",))

    def _post(self, pa, pb, fo, z0, z1, m, col=ALU):
        q = [pa, pb, pb + fo, pa + fo]
        u0, u1 = min(p[0] for p in q), max(p[0] for p in q)
        v0, v1 = min(p[1] for p in q), max(p[1] for p in q)
        m.box("mp_cas_metal", u0, u1, v0, v1, z0, z1, col, skip=("-z", "+z"))

    def _beam(self, a, b, fo, z0, z1, m, col=ALU):
        q = [a, b, b + fo, a + fo]
        u0, u1 = min(p[0] for p in q), max(p[0] for p in q)
        v0, v1 = min(p[1] for p in q), max(p[1] for p in q)
        m.box("mp_cas_metal", u0, u1, v0, v1, z0, z1, col)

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
                m.sign("mp_cas_atlas", c[0], c[1], z0, L / k, z1 - z0, facing, self.A, cell)
            else:
                m.wall("mp_cas_glass", p + o, q + o, z0, z1, out, (255, 255, 255))
        fo = np.asarray(out, float) * 0.08
        for i in range(k + 1):
            p = a + t * L * i / k
            self._post(p - t * 0.04, p + t * 0.04, fo, z0 - 0.05, z1 + 0.05, m)
        for z in ([z0 - 0.08, z1] + ([transom] if transom else [])):
            self._beam(a, b, fo, z, z + 0.08, m)

    def _umbrella(self, u, v, z, r, k=8):
        c = W(u, v, z + 0.35)
        pts = [W(u + r * math.cos(2 * math.pi * i / k), v + r * math.sin(2 * math.pi * i / k), z) for i in range(k)]
        for i in range(k):
            a, b = pts[i], pts[(i + 1) % k]
            n = np.cross(b - a, c - a)
            if n[2] < 0:
                n = -n
            self.m.tri("mp_cas_cloth", [a, b, c], n, [(0, 0), (1, 0), (0.5, 1)], (240, 238, 232))
            self.m.tri("mp_cas_cloth", [a, c, b], -n, [(0, 0), (0.5, 1), (1, 0)], (204, 202, 196))

    def roof(self, poly, z, coping=0.2, tile=3.0, col=(170, 172, 172)):
        if coping:
            self.m.prism("mp_cas_metal", poly, z - 0.02, z + coping, col)
        self.m.poly_flat("mp_cas_roof", poly, z, True, (255, 255, 255), tile=tile)

    # -- the shop
    def shop(self):
        m, d, A, P, K = self.m, self.d, self.A, self.P, self.K
        u0, u1, v0, v1 = SHOP
        g = self.zg([(u0, v0), (u1 / 2, v0), (u1, v0)])            # the parking side
        top = SHOP_TOP
        att = top - 1.5                                            # the white attic band
        foot = min(self.g(u0, v1), self.g(u1, v1), g) - 0.6
        poly = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
        # body: panels from the plinth to the attic band; plinth; the band 6 cm proud; coping
        m.prism("mp_cas_panel", poly, g + 0.45, att, P(PANEL), tile=3.0)
        ring = [(u0 - 0.04, v0 - 0.04), (u1 + 0.04, v0 - 0.04), (u1 + 0.04, v1 + 0.04), (u0 - 0.04, v1 + 0.04)]
        m.prism("mp_cas_concrete", ring, foot, g + 0.45, self.K(PLINTH), tile=2.0)
        band = [(u0 - 0.07, v0 - 0.07), (u1 + 0.07, v0 - 0.07), (u1 + 0.07, v1 + 0.07), (u0 - 0.07, v1 + 0.07)]
        m.prism("mp_cas_panel", band, att, top + 0.35, P(WHITE), tile=3.0)
        m.prism("mp_cas_metal", [(p[0] + (0.05 if p[0] > 20 else -0.05), p[1] + (0.05 if p[1] > 5 else -0.05)) for p in band],
                top + 0.35, top + 0.42, (150, 152, 154))
        self.roof(poly, top, coping=0, tile=3.0)
        # solar panels over most of the roof (orthophoto: rows across the shop, the north-east part apart)
        for (a, b) in ((1.0, 30.0), (31.0, 54.0)):
            for vv in np.arange(1.2, 15.6, 2.25):
                d.poly_flat("mp_cas_pv", [(a, vv), (b, vv), (b, vv + 1.7), (a, vv + 1.7)][::-1], top + 0.35, True,
                            (255, 255, 255), tile=2.0)
                d.box("mp_cas_metal", a, b, vv + 1.62, vv + 1.7, top, top + 0.35, (120, 122, 124), skip=("-z",))
        # the plant (the orthophoto: units and a frame of fans near the middle of the north-east part)
        for uu, vv, w, dd, h in ((33.5, 10.6, 2.4, 1.6, 1.3), (36.4, 10.6, 2.4, 1.6, 1.3), (35.0, 13.4, 3.6, 1.4, 1.0)):
            self.unit(uu, vv, w, dd, h, top + 0.42, (214, 216, 216))
        self.unit(27.0, 15.6, 1.2, 1.0, 0.8, top + 0.42, (130, 132, 134))
        # the letters and the box: parking side (-v) on the attic band, south-west end (-u), the box on the west corner
        hL = 1.22
        d.sign("mp_cas_cut", 15.0, v0 - 0.07, att + 0.13, hL * 1800 / 340, hL, "-v", A, "migrus_letters", off=0.03)
        d.sign("mp_cas_cut", u0 - 0.07, 8.3, att + 0.13, hL * 1800 / 340, hL, "-u", A, "migrus_letters", off=0.03)
        s = 1.7
        bu0, bv0 = u0 - 0.55, v0 - 0.55                   # the box over the corner, standing on the roof edge
        m.box("mp_cas_metal", bu0, bu0 + s, bv0, bv0 + s, top + 0.42, top + 0.42 + s, ORANGE)
        d.sign("mp_cas_atlas", bu0 + s / 2, bv0, top + 0.42, s, s, "-v", A, "m_box", off=0.01)
        d.sign("mp_cas_atlas", bu0, bv0 + s / 2, top + 0.42, s, s, "-u", A, "m_box", off=0.01)
        d.sign("mp_cas_atlas", bu0 + s, bv0 + s / 2, top + 0.42, s, s, "+u", A, "m_box", off=0.01)
        d.sign("mp_cas_atlas", bu0 + s / 2, bv0 + s, top + 0.42, s, s, "+v", A, "m_box", off=0.01)
        # parking side: the blind south-west half with poster cases and a band of high windows; the shop windows
        # and the entrance under the canopy (u 33-52)
        for k, uu in enumerate((4.0, 8.5, 13.0, 17.5, 22.0, 26.5)):
            d.box("mp_cas_metal", uu - 0.85, uu + 0.85, v0 - 0.12, v0, g + 0.75, g + 3.25, ALU, skip=("+v",))
            d.sign("mp_cas_atlas", uu, v0 - 0.12, g + 0.85, 1.6, 2.24, "-v", A, f"poster{k % 4}", off=0.005)
        self.glazing((29.5, v0), (2.0, v0), att - 1.0, att - 0.3, (0, -1), mull=3.0)
        zw = g + 2.75
        self.glazing((52.0, v0), (44.6, v0), g + 0.05, zw, (0, -1), cell="shop_inside", mull=1.85, transom=zw - 0.45)
        # the entrance: two sliding door pairs, the glass between them dark
        self.glazing((44.6, v0), (39.4, v0), g + 0.0, zw, (0, -1), mull=1.3, transom=g + 2.3)
        self.glazing((39.4, v0), (33.0, v0), g + 0.05, zw, (0, -1), cell="shop_inside", mull=1.6, transom=zw - 0.45)
        d.box("mp_cas_metal", 39.6, 44.4, v0 - 0.2, v0, g + 2.32, g + 2.5, (60, 62, 64))          # door drive box
        # the canopy: thin slab on the survey's outline, downlights, its fascia white with an orange line
        c0, c1, cv0, _ = CANOPY
        zc = CANOPY_TOP
        q = [(c0, cv0), (c1, cv0), (c1, v0), (c0, v0)]
        m.poly_flat("mp_cas_metal", q, zc - 0.3, False, (232, 232, 228))
        m.poly_flat("mp_cas_metal", q[::-1], zc, True, (180, 180, 180))
        for (a, b, o) in (((c1, cv0), (c0, cv0), (0, -1)), ((c0, cv0), (c0, v0), (-1, 0)), ((c1, v0), (c1, cv0), (1, 0))):
            m.wall("mp_cas_metal", a, b, zc - 0.3, zc, o, WHITE)
        d.wall("mp_cas_metal", (c1, cv0 - 0.01), (c0, cv0 - 0.01), zc - 0.2, zc - 0.13, (0, -1), ORANGE)
        for uu in np.arange(c0 + 1.2, c1, 2.4):
            d.box("mp_cas_metal", uu - 0.18, uu + 0.18, cv0 * 0.5 - 0.18, cv0 * 0.5 + 0.18, zc - 0.32, zc - 0.3,
                  (255, 252, 240), skip=("+z",))
        # the trolley shelter left of the entrance (a glass roof on four posts, the trolleys in rows)
        tu0, tu1, tv0, tv1 = 29.2, 32.6, -3.2, -0.2
        zt = self.g(30.9, -1.7)
        for uu in (tu0 + 0.05, tu1 - 0.05):
            for vv in (tv0 + 0.05, tv1 - 0.05):
                m.box("mp_cas_metal", uu - 0.05, uu + 0.05, vv - 0.05, vv + 0.05, zt - 0.1, zt + 2.25, STEEL, skip=("-z",))
        m.box("mp_cas_metal", tu0, tu1, tv0, tv1, zt + 2.25, zt + 2.35, STEEL)
        for vv in (-2.4, -1.0):
            for i in range(7):
                uu = tu0 + 0.3 + 0.42 * i
                d.box("mp_cas_metal", uu - 0.2, uu + 0.2, vv - 0.42, vv + 0.42, zt + 0.15, zt + 1.0, (200, 200, 200),
                      skip=("-z",))
                d.box("mp_cas_metal", uu - 0.22, uu + 0.22, vv - 0.44, vv - 0.36, zt + 0.95, zt + 1.05, ORANGE, skip=("-z",))
        # the back (south-east): plain, a roller door and a steel door at the loading bay
        gb = self.g(12.0, v1 + 1.0)
        d.box("mp_cas_metal", 9.0, 13.0, v1, v1 + 0.08, gb, gb + 3.8, (150, 152, 154), skip=("-v", "-z"))
        for z in np.arange(gb + 0.15, gb + 3.8, 0.15):
            d.box("mp_cas_metal", 9.05, 12.95, v1 + 0.08, v1 + 0.1, z, z + 0.03, (120, 122, 124), skip=("-v", "-z"))
        d.box("mp_cas_metal", 15.0, 16.0, v1, v1 + 0.06, gb, gb + 2.1, (96, 98, 100), skip=("-v", "-z"))
        m.box("mp_cas_metal", 8.0, 14.0, v1, v1 + 1.6, gb + 4.0, gb + 4.15, (170, 172, 172))
        # the bar in the north corner: glass on both sides of the corner, its sign over the canopy end
        zb = g + 2.75
        self.glazing((u1, 0.0), (u1, 3.35), g + 0.05, zb, (1, 0), cell="bar_inside", mull=1.65, transom=zb - 0.5)
        d.sign("mp_cas_cut", u1, 1.7, att + 0.15, 3.0, 3.0 * 220 / 900, "+u", A, "bar_sign", off=0.08)
        d.sign("mp_cas_cut", 54.0, v0, zc + 0.15, 2.6, 2.6 * 220 / 900, "-v", A, "bar_sign", off=0.1)
        return g

    def annex(self):
        """The post office: the low annex on the north-east end."""
        m, d, A, P = self.m, self.d, self.A, self.P
        u0, u1, v0, v1 = ANNEX
        g = self.zg([(u1, v0), (u1, v1)])
        top = ANNEX_TOP
        poly = [(u0 - 0.2, v0), (u1, v0), (u1, v1), (u0 - 0.2, v1)]
        m.prism("mp_cas_panel", poly, g - 0.5, top - 0.75, P(PANEL), tile=3.0)
        fas = [(u0 - 0.2, v0 - 0.06), (u1 + 0.06, v0 - 0.06), (u1 + 0.06, v1 + 0.06), (u0 - 0.2, v1 + 0.06)]
        m.prism("mp_cas_metal", fas, top - 0.75, top + 0.2, YELLOW)
        self.roof(poly, top + 0.2, coping=0, tile=3.0)
        hf = 0.75
        d.sign("mp_cas_atlas", u1 + 0.06, (v0 + v1) / 2, top - 0.72, hf * 1400 / 260, hf, "+u", A, "pasta_fascia", off=0.01)
        d.sign("mp_cas_atlas", (u0 + u1) / 2 - 0.1, v0 - 0.06, top - 0.72, 2.6, hf, "-v", A, "pasta_fascia", off=0.01)
        # the glass door and the windows with the counter behind
        zd = top - 0.85
        self.glazing((u1, 4.0), (u1, 6.4), g + 0.0, zd, (1, 0), mull=1.2, transom=g + 2.25)
        self.glazing((u1, 6.4), (u1, 12.6), g + 0.6, zd, (1, 0), cell="post_inside", mull=2.0)
        # the post box at the corner and the yellow box sign on a short arm
        pu, pv = u1 + 0.6, 3.2
        zp = self.g(pu, pv)
        m.box("mp_cas_metal", pu - 0.04, pu + 0.04, pv - 0.04, pv + 0.04, zp, zp + 0.9, (60, 60, 60), skip=("-z",))
        m.box("mp_cas_metal", pu - 0.2, pu + 0.2, pv - 0.3, pv + 0.3, zp + 0.9, zp + 1.5, YELLOW)
        d.sign("mp_cas_atlas", pu, pv, zp + 0.9, 0.6, 0.6 * 420 / 300 * 0.71, "+u", A, "postbox", off=0.205)
        d.sign("mp_cas_atlas", pu, pv, zp + 0.9, 0.6, 0.6 * 420 / 300 * 0.71, "-v", A, "postbox", off=0.305)
        m.box("mp_cas_metal", u1, u1 + 0.9, 13.0, 13.08, top - 1.6, top - 1.5, (60, 60, 60))
        d.sign2("mp_cas_atlas", u1 + 0.7, 13.04, top - 2.3, 0.7, 0.7, "-v", A, "pasta_box")
        return g

    def terrace(self):
        """The bar's terrace by the parking (orthophoto: white umbrellas off the north corner)."""
        m, d = self.m, self.d
        for uu, vv in ((56.8, -2.6), (59.4, -0.4), (59.6, -3.6), (56.6, -5.4)):
            zt = self.g(uu, vv)
            m.tube("mp_cas_metal", [W(uu, vv, zt), W(uu, vv, zt + 2.35)], 0.03, (210, 210, 210), k=6)
            self._umbrella(uu, vv, zt + 2.35, 1.3)
            for du, dv in ((0.0, 0.0),):
                m.box("mp_cas_metal", uu - 0.38, uu + 0.38, vv - 0.38, vv + 0.38, zt + 0.72, zt + 0.76, (226, 226, 222))
                m.box("mp_cas_metal", uu - 0.03, uu + 0.03, vv - 0.03, vv + 0.03, zt, zt + 0.72, ALU, skip=("-z",))
            for a in (0.0, math.pi):
                cu, cv = uu + 0.7 * math.cos(a), vv + 0.7 * math.sin(a)
                d.box("mp_cas_metal", cu - 0.22, cu + 0.22, cv - 0.22, cv + 0.22, zt + 0.44, zt + 0.48, (60, 62, 64), skip=())
                for su in (-0.18, 0.18):
                    for sv in (-0.18, 0.18):
                        d.box("mp_cas_metal", cu + su - 0.015, cu + su + 0.015, cv + sv - 0.015, cv + sv + 0.015, zt,
                              zt + 0.44, ALU, skip=("-z", "+z"))
                bu = cu + 0.22 * math.cos(a)
                d.box("mp_cas_metal", min(bu, bu + 0.03 * math.cos(a)) - 0.015, max(bu, bu + 0.03 * math.cos(a)) + 0.015,
                      cv - 0.2, cv + 0.2, zt + 0.48, zt + 0.85, (60, 62, 64))
        # planters along the terrace's parking edge
        for vv in np.arange(-6.2, 1.0, 1.2):
            zt = self.g(61.2, vv)
            m.box("mp_cas_concrete", 60.9, 61.5, vv - 0.5, vv + 0.5, zt, zt + 0.5, self.K(CONCRETE), skip=("-z",))
            d.blob("mp_cas_leaf", W(61.2, vv, zt + 0.75), (0.38, 0.5, 0.35), (70, 104, 52), self.rng)

    # -- the stop
    def stop(self):
        m, d, A = self.m, self.d, self.A
        su0, su1, sv0, sv1 = SHELTER
        g = self.zg([(su0, sv0), (su1, sv0), (su0, sv1), (su1, sv1)])
        zr = g + 2.6
        # posts (dark steel) at the back and the front every 3.55 m; a glass roof falling towards the back
        us = np.linspace(su0, su1, 5)
        for uu in us:
            for vv in (sv1 - 0.1,):
                m.box("mp_cas_metal", uu - 0.06, uu + 0.06, vv - 0.06, vv + 0.06, self.g(uu, vv) - 0.1, zr, STEEL, skip=("-z",))
        for uu in us:
            # the cantilever arm towards the track
            m.box("mp_cas_metal", uu - 0.05, uu + 0.05, sv0, sv1 - 0.1, zr - 0.18, zr, STEEL)
        m.box("mp_cas_metal", su0, su1, sv1 - 0.16, sv1 - 0.04, zr - 0.25, zr, STEEL)
        m.box("mp_cas_metal", su0, su1, sv0, sv0 + 0.1, zr - 0.22, zr, STEEL)
        q = [(su0, sv0), (su1, sv0), (su1, sv1), (su0, sv1)]
        d.poly_flat("mp_cas_clear", q[::-1], zr + 0.01, True, (255, 255, 255), tile=2.0)
        d.poly_flat("mp_cas_clear", q, zr - 0.005, False, (255, 255, 255), tile=2.0)
        # the back wall and the two ends: glass in steel frames from 0.1 to 2.2 m
        zg0, zg1 = g + 0.1, g + 2.2
        for (a, b, o) in (((su1, sv1 - 0.1), (su0, sv1 - 0.1), (0, 1)), ((su0, sv1 - 0.1), (su0, sv0 + 1.2), (-1, 0)),
                          ((su1, sv0 + 1.2), (su1, sv1 - 0.1), (1, 0))):
            a, b, o = np.array(a), np.array(b), np.array(o, float)
            d.wall("mp_cas_clear", a, b, zg0, zg1, o, (255, 255, 255))
            d.wall("mp_cas_clear", b, a, zg0, zg1, -o, (255, 255, 255))
            m.wall("mp_cas_clear", a + o * 0.0, b + o * 0.0, zg0, zg1, o, (255, 255, 255)) if False else None
            self._beam(a, b, o * 0.06, zg1, zg1 + 0.06, m, STEEL)
            self._beam(a, b, o * 0.06, zg0 - 0.06, zg0, m, STEEL)
        # the bench along the back, the timetable case, the name board on the shelter's fascia (both faces)
        zb = self.g((su0 + su1) / 2, sv1 - 0.6)
        m.box("mp_cas_metal", su0 + 3.0, su1 - 3.0, sv1 - 0.75, sv1 - 0.3, zb + 0.42, zb + 0.47, (150, 110, 70))
        for uu in np.linspace(su0 + 3.2, su1 - 3.2, 4):
            m.box("mp_cas_metal", uu - 0.03, uu + 0.03, sv1 - 0.6, sv1 - 0.4, zb, zb + 0.42, STEEL, skip=("-z",))
        d.box("mp_cas_metal", su0 + 1.2, su0 + 2.2, sv1 - 0.16, sv1 - 0.1, g + 0.9, g + 2.3, ALU, skip=("+v",))
        d.sign("mp_cas_atlas", su0 + 1.7, sv1 - 0.16, g + 0.95, 0.9, 1.26, "-v", A, "timetable", off=0.005)
        hb = 0.42
        d.sign2("mp_cas_atlas", (su0 + su1) / 2, sv0 + 0.05, zr - 0.22 - hb, hb * 1200 / 260, hb, "-v", A, "name_board", t=0.05)
        m.box("mp_cas_metal", (su0 + su1) / 2 - 0.9, (su0 + su1) / 2 - 0.85, sv0 + 0.03, sv0 + 0.07, zr - 0.24 - hb * 0.5, zr - 0.2, STEEL)
        m.box("mp_cas_metal", (su0 + su1) / 2 + 0.85, (su0 + su1) / 2 + 0.9, sv0 + 0.03, sv0 + 0.07, zr - 0.24 - hb * 0.5, zr - 0.2, STEEL)
        # name boards on two posts at both ends of the platform, facing the track and the platform
        for uu in (PLATFORM_U[0] + 6.0, PLATFORM_U[1] - 8.0):
            vv = EDGE_V + 2.4
            zp = self.g(uu, vv)
            w, h = 2.4, 2.4 * 260 / 1200
            for du in (-0.9, 0.9):
                m.box("mp_cas_metal", uu + du - 0.04, uu + du + 0.04, vv - 0.04, vv + 0.04, zp - 0.2, zp + 2.75, (90, 94, 98), skip=("-z",))
            m.box("mp_cas_metal", uu - w / 2, uu + w / 2, vv - 0.03, vv + 0.03, zp + 2.2, zp + 2.2 + h, SBB_BLUE)
            d.sign2("mp_cas_atlas", uu, vv, zp + 2.2, w, h, "-v", A, "name_board", t=0.06)
        # the ticket machine at the south-west end of the shelter, facing the platform
        tu, tv = su0 - 1.4, sv1 - 0.6
        zt = self.g(tu, tv)
        m.box("mp_cas_metal", tu - 0.4, tu + 0.4, tv - 0.3, tv + 0.3, zt - 0.05, zt + 1.85, (196, 198, 200), skip=("-z",))
        m.box("mp_cas_metal", tu - 0.44, tu + 0.44, tv - 0.38, tv + 0.34, zt + 1.85, zt + 1.95, (60, 62, 64))
        d.sign("mp_cas_atlas", tu, tv - 0.3, zt + 0.1, 0.72, 1.55, "-v", A, "ticket", off=0.005)
        # two waste bins and the white safety line along the platform edge (on the paving, 2 cm over it)
        for uu in (su0 - 3.0, su1 + 2.0):
            vv = sv1 - 0.3
            zb = self.g(uu, vv)
            m.box("mp_cas_metal", uu - 0.04, uu + 0.04, vv + 0.18, vv + 0.26, zb, zb + 1.0, STEEL, skip=("-z",))
            m.box("mp_cas_metal", uu - 0.2, uu + 0.2, vv - 0.18, vv + 0.18, zb + 0.35, zb + 1.0, (120, 124, 128), skip=())
        lv = EDGE_V + 0.8
        step = 1.0
        us = np.arange(PLATFORM_U[0], PLATFORM_U[1] + 1e-6, step)
        for a, b in zip(us[:-1], us[1:]):
            za, zb = self.g(a, lv) + 0.02, self.g(b, lv) + 0.02
            P = [W(a, lv - 0.05, za), W(b, lv - 0.05, zb), W(b, lv + 0.05, zb), W(a, lv + 0.05, za)]
            d.quad("mp_cas_line", P, (0, 0, 1), [(0, 0), (1, 0), (1, 1), (0, 1)], (255, 255, 255))
        return g


def materials(rel):
    L = f"/levels/{LEVEL_NAME}/{rel}"
    return [
        bng.material("mp_cas_panel", color_map=f"{L}/t_caslano_panel.png", roughness=0.5, metallic=0.3, vert_color=True,
                     ground_type="METAL"),
        bng.material("mp_cas_concrete", color_map=f"{L}/t_caslano_concrete.png", roughness=0.9, vert_color=True,
                     ground_type="CONCRETE"),
        bng.material("mp_cas_metal", color_map=f"{L}/t_caslano_white.png", roughness=0.45, metallic=0.3,
                     vert_color=True, ground_type="METAL"),
        bng.material("mp_cas_glass", color_map=f"{L}/t_caslano_glass.png", roughness=0.05, metallic=0.6,
                     ground_type="METAL"),
        bng.material("mp_cas_clear", color_map=f"{L}/t_caslano_clear.png", roughness=0.05, metallic=0.2,
                     extra={"translucent": True, "translucentBlendOp": "LerpAlpha"},
                     ground_type="METAL"),
        bng.material("mp_cas_roof", color_map=f"{L}/t_caslano_roof.png", roughness=0.95, ground_type="GRAVEL"),
        bng.material("mp_cas_pv", color_map=f"{L}/t_caslano_pv.png", roughness=0.15, metallic=0.5, ground_type="METAL"),
        bng.material("mp_cas_atlas", color_map=f"{L}/t_caslano_atlas.png", roughness=0.5, ground_type="METAL"),
        bng.material("mp_cas_cut", color_map=f"{L}/t_caslano_atlas_a.png", roughness=0.4, alpha_test=60,
                     ground_type="METAL"),
        bng.material("mp_cas_cloth", color_map=f"{L}/t_caslano_white.png", roughness=0.8, vert_color=True,
                     double_sided=False, ground_type="METAL"),
        bng.material("mp_cas_leaf", color_map=f"{L}/t_caslano_white.png", roughness=0.9, vert_color=True,
                     ground_type="GRASS"),
        bng.material("mp_cas_line", color_map=f"{L}/t_caslano_white.png", roughness=0.7, vert_color=True,
                     ground_type="ASPHALT"),
    ]


# ------------------------------------------------------------------ cutting the old pieces out
CUT_GROUPS = ("buildings", "props/shopfronts")


def cut_rule(c):
    """The survey's shop, canopy and annex (centroids, level coordinates)."""
    u, v = frame(c)
    z = c[..., 2]
    r = (u > -0.7) & (u < 55.8) & (v > -0.7) & (v < 17.3) & (z < SHOP_TOP + 3)
    r |= (u > CANOPY[0] - 0.5) & (u < CANOPY[1] + 0.5) & (v > CANOPY[2] - 0.5) & (v < 0.5) & (z < CANOPY_TOP + 1.5)
    r |= (u > ANNEX[0] - 0.5) & (u < ANNEX[1] + 0.6) & (v > ANNEX[2] - 0.6) & (v < ANNEX[3] + 0.6) & (z < ANNEX_TOP + 2)
    return r


def cut_shopfront(c):
    """shopfronts' props in front of the shop and the post office (signs, boards, awnings, parasols)."""
    u, v = frame(c)
    return cut_rule(c) | ((u > -3.0) & (u < 64.0) & (v > -8.0) & (v < 18.0))


def caslano_flp_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    rel = f"art/shapes/{GROUP}"
    shape, dshape = f"{lv}/{rel}/caslano.dae", f"{lv}/{rel}/caslano_decor.dae"
    if shape in zi.NameToInfo:
        print("caslano_flp: the level has the shop and the stop already, nothing done", flush=True)
        return 0
    new_files, stats = {}, {"removed": {}}
    gone, drop = set(), {}
    centre = O + 28 * T + 8 * N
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
    print("caslano_flp: old pieces removed %s, emptied shapes dropped %s" % (stats["removed"], stats["objects_dropped"]),
          flush=True)
    files, A, means = textures()
    site = Site(Ground(root, lv, zi), A, means)
    stats["ground"] = {"shop": round(site.shop(), 2), "post": round(site.annex(), 2), "stop": round(site.stop(), 2)}
    site.terrace()
    tmpd = os.path.join(os.environ.get("TEMP", "/tmp"), f"cas_{os.getpid()}")
    os.makedirs(tmpd, exist_ok=True)
    files["t_caslano_atlas.png"] = A.im.convert("RGB")
    files["t_caslano_atlas_a.png"] = A.im
    for fn, im in files.items():
        p = os.path.join(tmpd, fn)
        im.save(p)
        new_files[f"{lv}/{rel}/{fn}"] = open(p, "rb").read()
    origin = np.array([*(O + 28 * T - 10 * N), 288.0])
    items = []
    for mesh, sp, name, col in ((site.m, shape, "caslano", True), (site.d, dshape, "caslano_decor", False)):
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
    print("caslano_flp: %d + %d triangles, written in %.0f s" % (stats["triangles_caslano"],
          stats["triangles_caslano_decor"], time.time() - t0), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(stats, open(report, "w"), indent=1)
    return 0


if __name__ == "__main__":
    import sys
    caslano_flp_step(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
