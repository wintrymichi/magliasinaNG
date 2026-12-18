"""The municipio of Alto Malcantone and the Crai shop at Breno, modelled by hand from the open street photos (v3.2,
2026-12-18, michi: "tutti quelli che mi hai proposto, 1 thread per edificio").

The photos: 50 Mapillary images of 2016 and 2021 along the Stradón da Brén (CC BY-SA 4.0, draft release foto-breno,
never in git) and the SWISSIMAGE orthophoto for the roofs. Heights from the level's own swissBUILDINGS3D boxes.

Each building has its own frame: u along its front, v out of the front, z up (Frame of edifici_mcd's kind).

1. The municipio ("Casa comunale", OSM w366205183, Stradón da Brén 50): a two-storey block of about 1900, 16.9 x 10.5 m,
   its front to the south over a terrace on the road. White plaster, the ground floor banded in white and pale blue,
   pale blue-grey corner pilasters, a central bay standing out 25 cm with the arched wooden door, "CASA COMUNALE" in
   the band over it, light blue shutters, a cornice under the low hipped roof of red tiles. A later one-storey-and-a-half
   wing behind it (11.4 x 7.3 m, plain white, dark windows, a glass-block window by the joint, its own hipped roof).
   In front: the stairs from the terrace to the door, the iron railing with its X pattern along the terrace wall, the
   two flag poles (Ticino and Switzerland), the bust on its stone plinth and the globe lamps.
2. The Crai (OSM w366205255, Stradón da Brén 37; outline of edifici_veri e09): a one-storey shop of 21.9 x 11.2 m in the
   hairpin over the road, orange, under one hipped roof of red tiles with the solar panels of the orthophoto on its
   north-east slope. On the car park side: at the south-east end a cream store with a roller door under the roof's
   deep overhang (the drink crates), then the orange wall with its four small square windows and the notice boards,
   then the porch on four steel posts with the shop front (dark green frames, the glass door, the red sign), raised
   on a concrete platform with a railing and flower boxes. Down the slope to the south-west a basement storey.

The signs use a look-alike name ("KRAI"), as every other shop of the map.

A finishing step (after negozi_magliaso, before radars); alone: python build_level.py --finish breno. Not idempotent:
it refuses a level that has the shape already.
"""
import json, math, os, time, zipfile
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import bng
import optimize_level
import da_renato as dr
from config import LEVEL_NAME

GROUP = "breno"
CUT_GROUPS = ("buildings", "props/shopfronts")
INTER_B = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
INTER_BL = "/usr/share/fonts/opentype/inter/Inter-Black.otf"
SERIF = "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"

# the level's own building materials (buildings/main.materials.json): tiles 4 m (bld_textures.ROOF_TILE), plaster
# coloured by vertex colour = tone / the texture's mean
PLASTER, ROOF = "bld_plaster", "bld_roof_tegole"
PLASTER_MEAN = (227.3, 226.1, 223.9)
TEGOLE_MEAN = (187.0, 175.7, 167.1)
ROOF_TILE = 4.0

# colours (sRGB) from the photos
WHITE = (236, 236, 232)
PALE_BLUE = (198, 212, 222)      # the bands of the municipio's ground floor
PILASTER = (172, 188, 200)
SHUTTER = (96, 152, 196)
STONE = (196, 186, 166)          # door surround, sills, plinth of the bust
TILE_RED = (160, 84, 62)
ORANGE = (230, 150, 58)
CREAM = (232, 224, 200)
GREY = (150, 150, 146)
DARK_GREEN = (44, 76, 56)
ALU = (168, 170, 172)
RED = (210, 30, 36)


def tint(rgb, mean):
    return tuple(int(min(255, c * 255 / m)) for c, m in zip(rgb, mean))


class Frame:
    def __init__(self, o, a, right=False):
        """o: the frame's origin (level x, y); a: a point on the u axis. v is to the left of u (out of the front), or
        to its right with right=True. RIGHT below is written for a right-handed frame (v to the right of u, as
        negozi_magliaso's): a picture in a left frame flips it (self.hand), or its text reads mirrored."""
        self.O = np.asarray(o, float)
        d = np.asarray(a, float) - self.O
        self.T = d / np.linalg.norm(d)
        self.N = np.array([self.T[1], -self.T[0]]) if right else np.array([-self.T[1], self.T[0]])
        self.hand = 1.0 if right else -1.0

    def W(self, u, v, z):
        u, v, z = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float), np.asarray(z, float))
        xy = self.O + u[..., None] * self.T + v[..., None] * self.N
        return np.concatenate([xy, z[..., None]], -1)

    def uv(self, P):
        d = np.asarray(P)[..., :2] - self.O
        return d @ self.T, d @ self.N


RIGHT = {"+v": (1.0, 0.0), "-v": (-1.0, 0.0), "+u": (0.0, -1.0), "-u": (0.0, 1.0)}   # seen from outside
NORM = {"+v": (0, 1, 0), "-v": (0, -1, 0), "+u": (1, 0, 0), "-u": (-1, 0, 0)}


class Mesh(dr.Mesh):
    """da_renato's mesh in a building's frame."""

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

    def wall(self, mat, a, b, z0, z1, out, col, tile=1.0):
        self.face(mat, (a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1), (out[0], out[1], 0), col, tile)

    def picture(self, mat, cu, cv, z0, w, h, facing, A, cell, off=0.02, col=(255, 255, 255)):
        """An atlas picture on a vertical quad centred at (cu, cv), facing '+v', '-v', '+u' or '-u' (never mirrored)."""
        r = np.array(RIGHT[facing]) * self.F.hand
        nf = NORM[facing]
        c = np.array([cu, cv]) + off * np.array(nf[:2])
        a, b = c - r * w / 2, c + r * w / 2
        self.face(mat, (a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z0 + h), (a[0], a[1], z0 + h), nf, col,
                  uvs=A.uv(cell))

    def ring(self, mat, poly, z0, z1, col, tile=1.0, inward=False):
        P = np.asarray(poly, float)
        area = 0.5 * np.sum(P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1])
        for i in range(len(P)):
            a, b = P[i], P[(i + 1) % len(P)]
            e = b - a
            out = np.array([e[1], -e[0]]) if (area > 0) != inward else np.array([-e[1], e[0]])
            out /= max(np.linalg.norm(out), 1e-9)
            self.wall(mat, a, b, z0, z1, out, col, tile)

    def wtri(self, mat, P, col, uvs):
        """A world triangle facing away from the frame's z axis down (roof faces: normal from the winding)."""
        P = np.asarray(P, float)
        n = np.cross(P[1] - P[0], P[2] - P[0])
        if n[2] < 0:
            n = -n
        self.tri(mat, P, n, uvs, col)

    def hip_roof(self, u0, u1, v0, v1, ze, zr, col, fascia_col=WHITE, soffit_col=WHITE):
        """A hipped roof over the frame rectangle (eaves at ze all round, the ridge at zr along the longer side) with
        a fascia board and a soffit. Uvs as buildings_mesh.roof_uvs (along the eaves / down the fall line)."""
        F = self.F
        L, D = u1 - u0, v1 - v0
        if L >= D:
            h = D / 2
            r0, r1 = (u0 + h, (v0 + v1) / 2), (u1 - h, (v0 + v1) / 2)
        else:
            h = L / 2
            r0, r1 = ((u0 + u1) / 2, v0 + h), ((u0 + u1) / 2, v1 - h)
        c = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
        R0, R1 = F.W(*r0, zr), F.W(*r1, zr)
        E = [F.W(p[0], p[1], ze) for p in c]
        # the four slopes: -v side (E0 E1 R1 R0), +u (E1 E2 R1), +v (E2 E3 R0 R1), -u (E3 E0 R0)
        if L >= D:
            planes = [[E[0], E[1], R1, R0], [E[1], E[2], R1], [E[2], E[3], R0, R1], [E[3], E[0], R0]]
        else:
            planes = [[E[0], E[1], R0], [E[1], E[2], R1, R0], [E[2], E[3], R1], [E[3], E[0], R0, R1]]
        for P in planes:
            P = [np.asarray(p, float) for p in P]
            n = np.cross(P[1] - P[0], P[2] - P[0])
            n = n if n[2] > 0 else -n
            down = n[:2] / max(np.linalg.norm(n[:2]), 1e-9)
            along = np.array([-down[1], down[0]])
            uv = lambda p: (float(p[:2] @ along) / ROOF_TILE, float(p[:2] @ down) / max(abs(n[2] / np.linalg.norm(n)), 0.3) / ROOF_TILE)
            for t in ([P[0], P[1], P[2]], [P[0], P[2], P[3]]) if len(P) == 4 else ([P[0], P[1], P[2]],):
                self.tri(ROOF, t, n, [uv(p) for p in t], col)
        # fascia (0.18 m) and the soffit
        for i in range(4):
            a, b = c[i], c[(i + 1) % 4]
            e = np.subtract(b, a)
            out = np.array([e[1], -e[0]]) / np.linalg.norm(e)
            self.wall(PLASTER, a, b, ze - 0.18, ze, out, tint(fascia_col, PLASTER_MEAN))
        self.face(PLASTER, (u0, v1, ze - 0.18), (u1, v1, ze - 0.18), (u1, v0, ze - 0.18), (u0, v0, ze - 0.18), (0, 0, -1),
                  tint(soffit_col, PLASTER_MEAN))

    def roof_z(self, u0, u1, v0, v1, ze, zr, u, v):
        """The height of hip_roof's surface over frame point (u, v)."""
        L, D = u1 - u0, v1 - v0
        h = min(L, D) / 2
        d = min(u - u0, u1 - u, v - v0, v1 - v)
        return ze + (zr - ze) * min(max(d, 0.0), h) / h


# ------------------------------------------------------------------ the ground
class Ground:
    """The terrain's height under level (x, y)."""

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


# ------------------------------------------------------------------ textures
def _glass(w, h, rng, base=(40, 46, 52), sky=30):
    g = np.zeros((h, w, 3), np.float32) + base
    g += np.linspace(sky, -6, h)[:, None, None]
    g += np.linspace(-5, 8, w)[None, :, None]
    g += rng.normal(0, 2, (h, w, 1))
    return Image.fromarray(np.clip(g, 0, 255).astype(np.uint8))


def _window(w, h, rng, frame=(236, 236, 232), arch=False, mullion=True, panes=3, curtain=True):
    """A window with a wooden frame: two casements, glazing bars, a curtain behind; arch: a round head."""
    im = Image.new("RGBA", (w, h), frame + (255,))
    d = ImageDraw.Draw(im)
    b = max(6, w // 18)
    g = _glass(w - 2 * b, h - 2 * b, rng)
    if curtain:
        gd = ImageDraw.Draw(g)
        gd.rectangle([0, 0, g.size[0], int(g.size[1] * 0.35)], fill=(170, 168, 158))
    m = Image.new("L", (w, h), 0)
    md = ImageDraw.Draw(m)
    if arch:
        md.rectangle([b, b + (w - 2 * b) // 2, w - b, h - b], fill=255)
        md.ellipse([b, b, w - b, b + (w - 2 * b)], fill=255)
    else:
        md.rectangle([b, b, w - b, h - b], fill=255)
    im.paste(g, (b, b), m.crop((b, b, w - b, h - b)))
    if mullion:
        d.line([(w // 2, b), (w // 2, h - b)], fill=frame, width=max(4, b // 2))
    for k in range(1, panes):
        y = b + (h - 2 * b) * k // panes
        d.line([(b, y), (w - b, y)], fill=frame, width=max(3, b // 3))
    return im


def _shuttered(win, sw, col, h=None):
    """A window between its two open shutters (louvres), on a transparent background."""
    w, hh = win.size
    out = Image.new("RGBA", (w + 2 * sw, hh), (0, 0, 0, 0))
    out.paste(win, (sw, 0))
    sh = Image.new("RGBA", (sw, hh), col + (255,))
    d = ImageDraw.Draw(sh)
    dark = tuple(int(c * 0.72) for c in col)
    d.rectangle([0, 0, sw - 1, hh - 1], outline=dark, width=4)
    for y in range(14, hh - 10, 12):
        d.line([(8, y), (sw - 8, y)], fill=dark, width=3)
    d.line([(sw // 2, 6), (sw // 2, hh - 6)], fill=dark, width=3)
    out.paste(sh, (0, 0))
    out.paste(sh, (w + sw, 0))
    return out


def textures():
    rng = np.random.default_rng(1218)
    A = dr.Atlas(2048)
    F = dr._font
    # --- the municipio
    # upper-floor window 1.2 x 2.0 m with shutters 0.6 m each side -> 2.4 x 2.0 m (100 px / m)
    A.put("m_win", _shuttered(_window(120, 200, rng), 60, SHUTTER))
    # ground-floor window with a round head 1.2 x 2.2 m, shutters to the springing
    A.put("m_win_arch", _shuttered(_window(120, 220, rng, arch=True), 60, SHUTTER))
    # the door: arched, 1.7 x 3.2 m, a stone surround 0.25 m -> 2.2 x 3.45 m
    im = Image.new("RGBA", (220, 345), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 110, 219, 344], fill=STONE + (255,))
    d.ellipse([0, 0, 219, 220], fill=STONE + (255,))
    d.rectangle([25, 110, 194, 344], fill=(92, 60, 38, 255))
    d.ellipse([25, 25, 194, 194], fill=(92, 60, 38, 255))
    # the fanlight: glass with radial bars
    fan = Image.new("L", (220, 345), 0)
    ImageDraw.Draw(fan).pieslice([32, 32, 187, 187], 180, 360, fill=255)
    im.paste(_glass(220, 345, rng), (0, 0), fan)
    for a in range(180, 361, 30):
        x, y = 110 + 78 * math.cos(math.radians(a)), 110 + 78 * math.sin(math.radians(a))
        d.line([(110, 110), (x, y)], fill=(236, 236, 232, 255), width=4)
    d.rectangle([32, 110, 187, 116], fill=(236, 236, 232, 255))
    for x0 in (36, 112):                                     # the two leaves with raised panels
        for y0, y1 in ((126, 230), (240, 334)):
            d.rectangle([x0, y0, x0 + 70, y1], outline=(66, 42, 26, 255), width=5)
    d.line([(110, 116), (110, 344)], fill=(58, 36, 22, 255), width=5)
    d.rectangle([94, 236, 102, 248], fill=(190, 170, 90, 255))
    A.put("m_door", im)
    # the inscription band
    im = Image.new("RGBA", (900, 90), (232, 232, 228, 255))
    dr._ctext(ImageDraw.Draw(im), (0, 0, 900, 90), "CASA COMUNALE", F(SERIF, 64), (110, 120, 128), spacing=10)
    A.put("m_text", im)
    # a plain modern window of the wing (1.1 x 1.3 m), the glass-block window (1.2 x 2.4 m)
    A.put("w_win", _window(110, 130, rng, frame=(222, 222, 218), panes=1, curtain=False))
    im = Image.new("RGBA", (120, 240), (210, 214, 214, 255))
    d = ImageDraw.Draw(im)
    for y in range(0, 240, 20):
        for x in range(0, 120, 20):
            c = int(rng.integers(150, 200))
            d.rectangle([x + 2, y + 2, x + 18, y + 18], fill=(c - 10, c, c + 6))
    A.put("w_blocks", im)
    # a door of the wing (1.0 x 2.2)
    im = Image.new("RGBA", (100, 220), (120, 92, 66, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 99, 219], outline=(220, 220, 216), width=6)
    d.rectangle([76, 110, 86, 118], fill=(190, 190, 190))
    A.put("w_door", im)
    # flags (1.5 x 1.0 m, both faces printed): Ticino (red over blue, hung vertically: red left), Switzerland
    im = Image.new("RGBA", (300, 200), (220, 30, 40, 255))
    ImageDraw.Draw(im).rectangle([150, 0, 299, 199], fill=(30, 70, 160, 255))
    A.put("flag_ti", im)
    im = Image.new("RGBA", (300, 200), (220, 30, 40, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([125, 45, 175, 155], fill=(255, 255, 255, 255))
    d.rectangle([95, 75, 205, 125], fill=(255, 255, 255, 255))
    A.put("flag_ch", im)
    # --- the Crai
    # a small square window (0.7 x 0.7)
    A.put("c_sq", _window(70, 70, rng, frame=(240, 240, 236), mullion=False, panes=1, curtain=False))
    # the shop windows (dark green frames, 2.2 x 2.2 m): shelves seen through the glass
    im = Image.new("RGBA", (440, 440), DARK_GREEN + (255,))
    g = np.zeros((410, 410, 3), np.float32) + [70, 74, 72]
    g[:40] = [228, 226, 214]
    gi = Image.fromarray(g.astype(np.uint8))
    gd = ImageDraw.Draw(gi)
    for r in range(4):
        y = 120 + 70 * r
        gd.rectangle([0, y + 52, 409, y + 58], fill=(160, 160, 156))
        for i in range(30):
            x = int(rng.integers(0, 395))
            gd.rectangle([x, y + 12, x + int(rng.integers(8, 18)), y + 52], fill=tuple(int(v) for v in rng.integers(80, 235, 3)))
    gi = gi.filter(ImageFilter.GaussianBlur(1.2))
    im.paste(gi, (15, 15))
    d = ImageDraw.Draw(im)
    d.rectangle([150, 160, 290, 280], fill=(250, 250, 246, 255))             # a poster
    dr._ctext(d, (150, 170, 290, 220), "OFFERTA", F(INTER_BL, 26), RED)
    dr._ctext(d, (150, 220, 290, 270), "-30%", F(INTER_BL, 40), (40, 40, 40))
    A.put("c_shop", im)
    # the glass door with a side light (2.4 x 2.4)
    im = Image.new("RGBA", (480, 480), DARK_GREEN + (255,))
    im.paste(_glass(200, 440, rng, base=(64, 68, 66), sky=50), (20, 30))
    im.paste(_glass(200, 440, rng, base=(64, 68, 66), sky=50), (240, 30))
    d = ImageDraw.Draw(im)
    d.rectangle([60, 200, 180, 260], fill=(250, 250, 250, 255))
    dr._ctext(d, (60, 200, 180, 260), "APERTO", F(INTER_B, 22), (40, 120, 60))
    A.put("c_door", im)
    # the shop's sign (1.6 x 0.5 m): white letters on red
    im = Image.new("RGBA", (480, 150), RED + (255,))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 479, 149], outline=(255, 255, 255), width=8)
    dr._ctext(d, (0, 0, 480, 150), "KRAI", F(INTER_BL, 110), (255, 255, 255), spacing=6)
    A.put("c_sign", im)
    # the notice boards (2.0 x 1.0): white boards, posters pinned on them
    im = Image.new("RGBA", (400, 200), (238, 238, 234, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 399, 199], outline=(150, 150, 150), width=6)
    for i in range(7):
        x, y = int(rng.integers(10, 330)), int(rng.integers(10, 130))
        c = tuple(int(v) for v in rng.integers(120, 250, 3))
        d.rectangle([x, y, x + int(rng.integers(30, 60)), y + int(rng.integers(40, 70))], fill=c)
        for k in range(3):
            d.line([(x + 4, y + 10 + 10 * k), (x + 26, y + 10 + 10 * k)], fill=(60, 60, 60), width=2)
    A.put("c_board", im)
    # the parking sign (0.5 x 0.7)
    im = Image.new("RGBA", (100, 140), (255, 255, 255, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([8, 8, 92, 80], fill=(20, 80, 170))
    dr._ctext(d, (8, 8, 92, 80), "P", F(INTER_BL, 60), (255, 255, 255))
    for k in range(3):
        d.line([(14, 94 + 14 * k), (86, 94 + 14 * k)], fill=(40, 40, 40), width=3)
    A.put("c_p", im)
    # a roller door (3.0 x 2.8) and a drinks machine front (0.9 x 1.8)
    im = Image.new("RGBA", (300, 280), (214, 212, 204, 255))
    d = ImageDraw.Draw(im)
    for y in range(0, 280, 10):
        d.line([(0, y), (299, y)], fill=(176, 174, 168), width=3)
    d.rectangle([0, 0, 299, 279], outline=(130, 130, 126), width=8)
    A.put("c_roller", im)
    im = Image.new("RGBA", (90, 180), (200, 30, 40, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([10, 14, 60, 120], fill=(40, 60, 90))
    for k in range(5):
        d.rectangle([14, 20 + 20 * k, 56, 32 + 20 * k], fill=tuple(int(v) for v in rng.integers(100, 250, 3)))
    d.rectangle([66, 40, 82, 90], fill=(220, 220, 220))
    A.put("c_machine", im)
    files = {"t_breno_atlas.png": A.im}
    # solar panels (as negozi_magliaso's): cells, frames
    n = 512
    y, x = np.mgrid[0:n, 0:n]
    pv = np.zeros((n, n, 3), np.float32) + [30, 44, 78]
    pv[(x % 21) < 1] = [150, 160, 175]
    pv[(y % 26) < 1] = [150, 160, 175]
    pv[(x % 256) < 5] = [190, 192, 196]
    pv[(y % 435) < 5] = [190, 192, 196]
    files["t_breno_pv.png"] = Image.fromarray(np.clip(pv, 0, 255).astype(np.uint8))
    files["t_breno_white.png"] = Image.new("RGB", (8, 8), (255, 255, 255))
    lf = np.clip(170 + rng.normal(0, 40, (128, 128)), 40, 255)
    files["t_breno_leaf.png"] = Image.fromarray(np.repeat(lf[..., None], 3, -1).astype(np.uint8))
    return files, A


def materials(rel):
    L = f"/levels/{LEVEL_NAME}/{rel}"
    return [
        bng.material("mp_breno_metal", color_map=f"{L}/t_breno_white.png", roughness=0.45, metallic=0.3,
                     vert_color=True, ground_type="METAL"),
        bng.material("mp_breno_stone", color_map=f"{L}/t_breno_white.png", roughness=0.85, vert_color=True,
                     ground_type="ASPHALT"),
        bng.material("mp_breno_atlas", color_map=f"{L}/t_breno_atlas.png", roughness=0.5, ground_type="METAL"),
        bng.material("mp_breno_cut", color_map=f"{L}/t_breno_atlas.png", roughness=0.5, alpha_test=60,
                     ground_type="METAL"),
        bng.material("mp_breno_cloth", color_map=f"{L}/t_breno_atlas.png", roughness=0.8, double_sided=True,
                     ground_type="METAL"),
        bng.material("mp_breno_pv", color_map=f"{L}/t_breno_pv.png", roughness=0.15, metallic=0.5, ground_type="METAL"),
        bng.material("mp_breno_leaf", color_map=f"{L}/t_breno_leaf.png", roughness=0.9, vert_color=True,
                     ground_type="GRASS"),
    ]


def railing_x(m, F, a, b, z0, h=1.0, col=(170, 174, 176)):
    """The terrace railing: posts every 1.2 m, top and bottom rails, an X in a square in every field (photos)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = np.linalg.norm(b - a)
    t = (b - a) / L
    k = max(1, int(round(L / 1.2)))
    W = lambda p, z: F.W(p[0], p[1], z)
    for i in range(k + 1):
        p = a + t * L * i / k
        m.tube("mp_breno_metal", [W(p, z0), W(p, z0 + h)], 0.025, col, k=6)
    m.tube("mp_breno_metal", [W(a, z0 + h), W(b, z0 + h)], 0.025, col, k=6)
    m.tube("mp_breno_metal", [W(a, z0 + 0.12), W(b, z0 + 0.12)], 0.018, col, k=6)
    for i in range(k):
        p, q = a + t * L * i / k, a + t * L * (i + 1) / k
        c = (p + q) / 2
        s = (q - p) * 0.32
        zc, dz = z0 + 0.56, 0.3
        pts = [(c - s, zc), (c, zc + dz), (c + s, zc), (c, zc - dz)]
        for j in range(4):
            (p0, z_0), (p1, z_1) = pts[j], pts[(j + 1) % 4]
            m.tube("mp_breno_metal", [W(p0, z_0), W(p1, z_1)], 0.012, col, k=4)
        m.tube("mp_breno_metal", [W(p, z0 + 0.12), W(q, z0 + h)], 0.012, col, k=4)
        m.tube("mp_breno_metal", [W(q, z0 + 0.12), W(p, z0 + h)], 0.012, col, k=4)


# ------------------------------------------------------------------ 1. the municipio
class Municipio:
    """Frame: u from the south-east front corner westwards along the front, v out of the front (south); the block
    u 0..16.9, v -10.45..0 (the survey's), the wing behind u 3.1..14.5, v -17.8..-10.45."""
    F = Frame((-131.40, 4523.82), (-148.28, 4523.48))
    U1, V1 = 16.88, -10.45
    WING = (3.1, 14.5, -17.75)
    FOOT = 765.2                   # walls down to it (the terrain falls to 766.1 at the west corner)
    TERRACE = 766.85               # the terrace in front (terrain), the top of its wall 766.7
    GF = 767.9                     # the door's threshold (stairs from the terrace)
    BAND0, BAND1 = 771.55, 771.85  # the string course between the storeys
    EAVE, RIDGE = 776.0, 777.8     # the survey's
    W_EAVE, W_RIDGE = 774.6, 775.8
    CENTRE = (5.95, 10.95)         # u of the central bay standing out 0.25 m

    def __init__(self, A, g):
        self.A, self.g = A, g
        self.m = Mesh(self.F)
        self.d = Mesh(self.F)

    def zg(self, u, v):
        x, y = self.F.W(u, v, 0)[:2]
        return self.g(x, y)

    def build(self):
        m, d, A, F = self.m, self.d, self.A, self.F
        P = lambda c: tint(c, PLASTER_MEAN)
        U1, V1, FOOT, GF = self.U1, self.V1, self.FOOT, self.GF
        c0, c1 = self.CENTRE
        rng = np.random.default_rng(50)
        box = [(0, 0), (0, V1), (U1, V1), (U1, 0)]
        # ---- the plinth (grey stone) and the banded ground floor, the upper storey
        m.ring("mp_breno_stone", box, FOOT, GF + 0.05, (176, 172, 162))
        z = GF + 0.05
        k = 0
        while z < self.BAND0 - 1e-6:
            z1 = min(z + 0.42, self.BAND0)
            m.ring(PLASTER, box, z, z1, P(WHITE if k % 2 else PALE_BLUE), tile=2.0)
            z, k = z1, k + 1
        m.ring(PLASTER, box, self.BAND0, self.BAND1, P((214, 216, 214)), tile=2.0)
        m.ring(PLASTER, box, self.BAND1, self.EAVE - 0.35, P(WHITE), tile=2.0)
        # the cornice under the eaves: two steps out
        m.box(PLASTER, -0.08, U1 + 0.08, V1 - 0.08, 0.08, self.EAVE - 0.35, self.EAVE - 0.18, P((222, 224, 224)), skip=("-z",))
        m.box(PLASTER, -0.16, U1 + 0.16, V1 - 0.16, 0.16, self.EAVE - 0.18, self.EAVE, P((214, 216, 218)), skip=())
        # the string course standing out
        m.box(PLASTER, -0.05, U1 + 0.05, V1 - 0.05, 0.05, self.BAND0, self.BAND1, P((206, 210, 212)), skip=("-z",))
        # ---- the central bay: 0.25 m out, its pilasters, the inscription band
        m.box(PLASTER, c0, c1, 0.0, 0.25, GF + 0.05, self.EAVE - 0.35, P(WHITE), tile=2.0, skip=("-v", "-z"))
        for u in (c0, c1 - 0.5):
            m.box(PLASTER, u, u + 0.5, 0.25, 0.31, GF + 0.05, self.EAVE - 0.35, P(PILASTER), skip=("-v", "-z"))
        m.box("mp_breno_stone", c0 - 0.05, c1 + 0.05, -0.05, 0.36, FOOT, GF + 0.05, (176, 172, 162), skip=("-v",))
        m.box(PLASTER, c0 - 0.05, c1 + 0.05, 0.25, 0.36, self.BAND0, self.BAND1, P((206, 210, 212)), skip=("-v",))
        d.picture("mp_breno_atlas", (c0 + c1) / 2, 0.31, self.BAND1 + 0.12, 3.4, 0.34, "+v", A, "m_text")
        # the corner pilasters of the block
        for u in (0.0, U1 - 0.55):
            m.box(PLASTER, u - 0.04, u + 0.59, 0.0, 0.06, GF + 0.05, self.EAVE - 0.35, P(PILASTER), skip=("-v", "-z"))
        for v in (-0.55, V1):
            for u, s in ((0.0, "+u"), (U1, "-u")):
                u0, u1 = (u - 0.06, u) if s == "+u" else (u, u + 0.06)
                m.box(PLASTER, u0, u1, v, v + 0.55, GF + 0.05, self.EAVE - 0.35, P(PILASTER),
                      skip=(s, "-z"))
        # ---- openings: the front (window | door | window), upper storey three windows
        cu = (c0 + c1) / 2
        d.picture("mp_breno_atlas", cu, 0.25, GF, 2.2, 3.45, "+v", A, "m_door")
        for u in (2.95, U1 - 2.95):
            d.picture("mp_breno_cut", u, 0.0, GF + 0.85, 2.4, 2.2, "+v", A, "m_win_arch")
            m.box("mp_breno_stone", u - 0.72, u + 0.72, 0.0, 0.12, GF + 0.78, GF + 0.86, STONE)
        for u, v in ((2.95, 0.0), (cu, 0.25), (U1 - 2.95, 0.0)):
            d.picture("mp_breno_cut", u, v, self.BAND1 + 0.75, 2.4, 2.0, "+v", A, "m_win")
            m.box("mp_breno_stone", u - 0.72, u + 0.72, v, v + 0.12, self.BAND1 + 0.68, self.BAND1 + 0.76, STONE)
        # the sides: two windows a storey
        for vv in (-2.9, -7.6):
            for u, f in ((0.0, "-u"), (U1, "+u")):
                d.picture("mp_breno_cut", u, vv, GF + 0.85, 2.4, 2.2, f, A, "m_win_arch")
                d.picture("mp_breno_cut", u, vv, self.BAND1 + 0.75, 2.4, 2.0, f, A, "m_win")
        # the back, beside the wing
        for u in (1.55, U1 - 1.2):
            d.picture("mp_breno_cut", u, V1, self.BAND1 + 0.75, 2.4, 2.0, "-v", A, "m_win")
        m.hip_roof(-0.75, U1 + 0.75, V1 - 0.75, 0.75 + 0.15, self.EAVE, self.RIDGE, tint(TILE_RED, TEGOLE_MEAN))
        # ---- the wing behind: plain white, dark windows, the glass blocks by the joint
        w0, w1, wv = self.WING
        wing = [(w0, V1), (w0, wv), (w1, wv), (w1, V1)]
        m.ring("mp_breno_stone", wing, FOOT + 1.6, 768.0, (176, 172, 162))
        m.ring(PLASTER, wing, 768.0, self.W_EAVE, P((240, 240, 238)), tile=2.0)
        m.hip_roof(w0 - 0.5, w1 + 0.5, wv - 0.5, V1 - 0.05, self.W_EAVE, self.W_RIDGE, tint(TILE_RED, TEGOLE_MEAN))
        d.picture("mp_breno_atlas", w0, V1 - 1.0, 769.6, 1.2, 2.4, "-u", A, "w_blocks")
        for vv in (-13.6, -16.2):
            d.picture("mp_breno_atlas", w0, vv, 770.6, 1.1, 1.3, "-u", A, "w_win")
            d.picture("mp_breno_atlas", w1, vv, 770.6, 1.1, 1.3, "+u", A, "w_win")
        for u in (5.6, 8.8, 12.0):
            d.picture("mp_breno_atlas", u, wv, 770.6, 1.1, 1.3, "-v", A, "w_win")
        d.picture("mp_breno_atlas", w1, -11.8, 768.0, 1.0, 2.2, "+u", A, "w_door")
        # ---- the stairs from the terrace to the door, a landing in front of it
        tz = self.TERRACE
        n = 5
        rise = (GF - tz) / n
        for i in range(n):
            v_out = 0.36 + 0.3 * (n - i) + 0.2
            m.box("mp_breno_stone", cu - 2.4 - 0.2 * (n - i), cu + 2.4 + 0.2 * (n - i), 0.0, v_out, FOOT + 0.5,
                  tz + rise * (i + 1), STONE, skip=("-v", "-z"))
        # ---- the terrace: the railing along its wall, the flags, the bust, the globe lamps, two benches
        railing_x(m, F, (-3.2, 8.3), (19.8, 8.3), 766.72)
        railing_x(m, F, (-3.2, 8.3), (-3.2, 4.0), 766.72)
        for u, cell in ((20.5, "flag_ti"), (21.7, "flag_ch")):
            z0 = self.zg(u, 5.6) - 0.2
            m.tube("mp_breno_metal", [F.W(u, 5.6, z0), F.W(u, 5.6, z0 + 7.6)], 0.045, (230, 230, 230), k=8)
            for f in ("+v", "-v"):
                d.picture("mp_breno_cloth", u - 0.8, 5.6, z0 + 6.0, 1.5, 1.0, f, A, cell, off=0.005)
        zb = self.zg(23.2, 6.6)
        m.box("mp_breno_stone", 22.2, 24.2, 6.1, 7.1, zb - 0.3, zb + 1.3, STONE)
        m.box("mp_breno_stone", 22.9, 23.5, 6.35, 6.85, zb + 1.3, zb + 1.75, (70, 66, 56))          # the bust
        d.blob("mp_breno_stone", F.W(23.2, 6.6, zb + 1.95), (0.16, 0.18, 0.22), (72, 68, 58), rng, k=5)
        for u, v in ((24.0, 7.8), (3.0, 7.2), (14.0, 7.2)):
            z0 = self.zg(u, v) - 0.1
            m.tube("mp_breno_metal", [F.W(u, v, z0), F.W(u, v, z0 + 3.0)], 0.04, (60, 62, 64), k=6)
            d.blob("mp_breno_stone", F.W(u, v, z0 + 3.2), (0.22, 0.22, 0.24), (250, 250, 246), rng, k=5)
        for u in (1.0, U1 - 3.2):
            z0 = self.TERRACE
            m.box("mp_breno_metal", u, u + 2.0, 0.45, 0.85, z0 + 0.42, z0 + 0.48, (150, 116, 80), skip=())
            m.box("mp_breno_metal", u, u + 2.0, 0.85, 0.9, z0 + 0.48, z0 + 0.9, (150, 116, 80), skip=())
            for uu in (u + 0.15, u + 1.8):
                m.box("mp_breno_metal", uu, uu + 0.05, 0.45, 0.85, z0, z0 + 0.42, (60, 60, 60), skip=())

    def outline(self):
        import shapely
        return shapely.union_all([shapely.box(-0.8, self.V1 - 0.8, self.U1 + 0.8, 1.2),
                                  shapely.box(self.WING[0] - 0.8, self.WING[2] - 0.8, self.WING[1] + 0.8, self.V1)])

    def cut(self, c):
        from shapely import contains_xy
        u, v = self.F.uv(c)
        return contains_xy(self.outline(), u, v) & (c[..., 2] < self.RIDGE + 2.5) & (c[..., 2] > self.FOOT - 3)


# ------------------------------------------------------------------ 2. the Crai
class Crai:
    """Frame: u from the south corner north-west along the south-west wall, v out to the north-east (the car park);
    the survey's outline (edifici_veri e09): u 0..21.9, v 0..11.2 and the bay u 4.9..16.9 out to 12.7."""
    F = Frame((-90.07, 4520.88), (-109.49, 4530.56), right=True)
    U1, V1 = 21.9, 11.2
    STORE = 4.9                   # u of the cream store's end
    BAY = (4.9, 11.0, 12.7)       # the orange wall with the four small windows, standing out to the car park
    PORCH = (11.0, 21.9)          # the porch over the shop front
    FLOOR = 778.6                 # the shop floor (the car park at the south-east end)
    EAVE, RIDGE = 782.1, 784.2    # the survey's
    PV = [(-103.73, 4534.54), (-90.32, 4527.82), (-88.84, 4530.78), (-102.25, 4537.49)]   # e09's panels (orthophoto)

    def __init__(self, A, g):
        self.A, self.g = A, g
        self.m = Mesh(self.F)
        self.d = Mesh(self.F)
        self.R = (-0.8, self.U1 + 0.8, -0.8, self.BAY[2] + 0.9)

    def zg(self, u, v):
        x, y = self.F.W(u, v, 0)[:2]
        return self.g(x, y)

    def foot(self, pts):
        return min(self.zg(u, v) for u, v in pts) - 0.4

    def build(self):
        m, d, A, F = self.m, self.d, self.A, self.F
        P = lambda c: tint(c, PLASTER_MEAN)
        U1, V1, FL = self.U1, self.V1, self.FLOOR
        b0, b1, bv = self.BAY
        p0, p1 = self.PORCH
        rng = np.random.default_rng(37)
        # ---- the walls: from the ground (a basement storey down the slope) to the eaves; a grey plinth
        ring = [(0, 0), (U1, 0), (U1, V1), (p0, V1), (p0, bv), (b0, bv), (b0, V1), (0, V1)]
        zf = self.foot(ring)
        m.ring("mp_breno_stone", ring, zf, FL - 0.25, (168, 166, 160))
        # the walls by colour: the cream store (u < STORE), the orange rest
        for i in range(len(ring)):
            a, b = np.array(ring[i], float), np.array(ring[(i + 1) % len(ring)], float)
            e = b - a
            out = np.array([e[1], -e[0]]) / np.linalg.norm(e)
            out = -out                          # the ring runs anticlockwise in (u, v): outward is to the right
            if a[0] <= self.STORE + 1e-6 and b[0] <= self.STORE + 1e-6:
                m.wall(PLASTER, a, b, FL - 0.25, self.EAVE, out, P(CREAM), tile=2.0)
            elif (a[0] - self.STORE) * (b[0] - self.STORE) < 0:          # the long walls cross the colour line
                s = a + (b - a) * (self.STORE - a[0]) / (b[0] - a[0])
                for p, q in ((a, s), (s, b)):
                    col = CREAM if min(p[0], q[0]) < self.STORE - 1e-6 else ORANGE
                    m.wall(PLASTER, p, q, FL - 0.25, self.EAVE, out, P(col), tile=2.0)
            else:
                m.wall(PLASTER, a, b, FL - 0.25, self.EAVE, out, P(ORANGE), tile=2.0)
        # ---- the roof over everything: the store's deep overhang, the porch
        u0, u1, v0, v1 = self.R
        m.hip_roof(u0, u1, v0, v1, self.EAVE, self.RIDGE, tint(TILE_RED, TEGOLE_MEAN), fascia_col=(150, 110, 80),
                   soffit_col=(190, 150, 110))
        # the solar panels of the orthophoto on the north-east slope (as edifici_veri's pv_add)
        pu, pv = F.uv(np.array([[x, y] for x, y in self.PV]))
        # kept on the plane of the north-east slope: a quad over the ridge or a hip sinks into the roof
        h = (v1 - v0) / 2
        ua, ub = max(pu.min(), u0 + h + 0.3), min(pu.max(), u1 - h - 0.3)
        va, vb = max(pv.min(), v0 + h + 0.4), min(pv.max(), v1 - 0.8)
        pts = [(ua, va), (ub, va), (ub, vb), (ua, vb)]
        q = [F.W(a, b, m.roof_z(u0, u1, v0, v1, self.EAVE, self.RIDGE, a, b) + 0.12) for a, b in pts]
        n = np.cross(q[1] - q[0], q[2] - q[0])
        n = n if n[2] > 0 else -n
        uvp = [(0, 0), (np.linalg.norm(q[1] - q[0]) / 4, 0), (np.linalg.norm(q[1] - q[0]) / 4, np.linalg.norm(q[2] - q[1]) / 3.4),
               (0, np.linalg.norm(q[2] - q[1]) / 3.4)]
        d.quad("mp_breno_pv", q, n, uvp, (255, 255, 255))
        # the chimney
        cz = m.roof_z(u0, u1, v0, v1, self.EAVE, self.RIDGE, 9.0, 9.4)
        m.box(PLASTER, 8.6, 9.4, 9.0, 9.8, cz - 0.4, cz + 1.0, P((214, 200, 186)), skip=("-z",))
        m.box(ROOF, 8.45, 9.55, 8.85, 9.95, cz + 1.0, cz + 1.12, tint(TILE_RED, TEGOLE_MEAN), skip=())
        # ---- the car park side
        # the store: a roller door and a door, the crates under the roof
        d.picture("mp_breno_atlas", 2.6, V1, zf + 0.1 if zf + 0.1 < FL else FL - 0.25, 3.0, 2.8, "+v", A, "c_roller")
        rng2 = np.random.default_rng(5)
        for k in range(10):
            u, v = 0.4 + 0.55 * (k % 5), V1 + 0.6 + 0.45 * (k // 5)
            z0 = self.zg(u, v)
            h = 0.3 * int(rng2.integers(2, 6))
            col = [(40, 110, 60), (200, 40, 40), (40, 70, 160)][int(rng2.integers(0, 3))]
            m.box("mp_breno_metal", u, u + 0.42, v, v + 0.32, z0, z0 + h, col, skip=("-z",))
        # the bay: four small square windows high up, the notice boards, the P sign, a lamp
        for u in (5.8, 7.2, 8.6, 10.0):
            d.picture("mp_breno_atlas", u, bv, FL + 2.0, 0.7, 0.7, "+v", A, "c_sq")
        d.picture("mp_breno_atlas", 6.4, bv, FL + 0.6, 2.0, 1.0, "+v", A, "c_board")
        d.picture("mp_breno_atlas", 8.6, bv, FL + 0.6, 2.0, 1.0, "+v", A, "c_board")
        d.picture("mp_breno_atlas", 10.4, bv, FL + 1.0, 0.5, 0.7, "+v", A, "c_p")
        # the porch: the shop front recessed, four steel posts, the platform with its railing and flower boxes
        d.picture("mp_breno_atlas", 12.6, V1, FL, 2.2, 2.2, "+v", A, "c_shop")
        d.picture("mp_breno_atlas", 15.4, V1, FL, 2.4, 2.4, "+v", A, "c_door")
        d.picture("mp_breno_atlas", 18.2, V1, FL, 2.2, 2.2, "+v", A, "c_shop")
        d.picture("mp_breno_atlas", 20.6, V1, FL, 2.2, 2.2, "+v", A, "c_shop")
        d.picture("mp_breno_atlas", 15.4, V1, FL + 2.55, 1.6, 0.5, "+v", A, "c_sign", off=0.04)
        d.picture("mp_breno_atlas", 11.6, V1 + 0.45, FL, 0.9, 1.8, "+v", A, "c_machine", off=0.0)
        m.box("mp_breno_metal", 11.15, 12.05, V1 + 0.02, V1 + 0.45, FL, FL + 1.8, (200, 30, 40), skip=("+v",))
        for u in (11.4, 14.6, 17.8, 21.6):
            m.tube("mp_breno_metal", [F.W(u, bv - 0.2, FL), F.W(u, bv - 0.2, self.EAVE)], 0.06, (176, 178, 180), k=8)
        # the porch's ceiling: a beam along the posts
        m.box("mp_breno_metal", p0, U1 + 0.6, bv - 0.32, bv - 0.08, self.EAVE - 0.25, self.EAVE - 0.02, (176, 178, 180))
        # the platform: from the ground up to the floor, its face concrete with round vents
        pl = (p0 - 2.0, U1 + 0.6, V1, bv + 1.3)
        zf2 = min(self.zg(pl[0], pl[3]), self.zg(pl[1], pl[3])) - 0.3
        m.box("mp_breno_stone", pl[0], pl[1], pl[2], pl[3], zf2, FL, (178, 176, 170), skip=("-v",))
        for u in np.arange(pl[0] + 1.0, pl[1] - 0.5, 1.4):
            zg = self.zg(u, pl[3])
            if FL - zg > 0.55:
                d.blob("mp_breno_stone", F.W(u, pl[3] + 0.02, zg + 0.3), (0.12, 0.02, 0.12), (110, 110, 108), rng, k=4)
        railing_x(m, F, (pl[0] + 0.3, pl[3] - 0.08), (pl[1] - 0.1, pl[3] - 0.08), FL, h=1.0, col=(176, 178, 180))
        for u in np.arange(p0 + 0.6, U1, 2.2):
            m.box("mp_breno_metal", u, u + 0.9, pl[3] - 0.32, pl[3] - 0.08, FL + 0.75, FL + 0.95, (150, 90, 60), skip=())
            for j in range(3):
                col = [(200, 40, 60), (230, 200, 60), (190, 60, 150)][j]
                d.blob("mp_breno_leaf", F.W(u + 0.15 + 0.3 * j, pl[3] - 0.2, FL + 1.02), (0.16, 0.12, 0.1), col, rng, k=4)
        # ---- the ends and the back (south-west, the basement storey down the slope)
        for v in (3.2, 7.8):
            d.picture("mp_breno_atlas", U1, v, FL + 0.9, 1.1, 1.3, "+u", A, "w_win")
            d.picture("mp_breno_atlas", 0.0, v, FL + 0.9, 1.1, 1.3, "-u", A, "w_win")
        for u in (3.0, 8.0, 13.0, 18.0):
            d.picture("mp_breno_atlas", u, 0.0, FL + 0.9, 1.1, 1.3, "-v", A, "w_win")
            if FL - self.zg(u, -0.5) > 2.6:
                d.picture("mp_breno_atlas", u, 0.0, FL - 2.0, 1.1, 1.3, "-v", A, "w_win")

    def outline(self):
        import shapely
        u0, u1, v0, v1 = self.R
        return shapely.box(u0 - 0.2, v0 - 0.2, u1 + 0.2, v1 + 1.0)

    def cut(self, c):
        from shapely import contains_xy
        u, v = self.F.uv(c)
        return contains_xy(self.outline(), u, v) & (c[..., 2] < self.RIDGE + 2.5) & (c[..., 2] > 770.0)


BUILDINGS = (Municipio, Crai)


# ------------------------------------------------------------------ the step
def breno_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    rel = f"art/shapes/{GROUP}"
    shape, dshape = f"{lv}/{rel}/breno.dae", f"{lv}/{rel}/breno_decor.dae"
    if shape in zi.NameToInfo:
        print("breno: the level has the buildings already, nothing done", flush=True)
        return 0
    files, A = textures()
    g = Ground(root, lv)
    blds = [B(A, g) for B in BUILDINGS]
    new_files, stats = {}, {"removed": {}}
    gone, drop = set(), {}

    def rule(c):
        r = np.zeros(c.shape[:-1], bool)
        for b in blds:
            r |= b.cut(c)
        return r

    centres = [b.F.W(10, 0, 0)[:2] for b in blds]
    for f in zi.namelist():
        if not f.endswith("items.level.json") or not any(f"/MissionGroup/{grp}/" in f for grp in CUT_GROUPS):
            continue
        for l in zi.read(f).decode("utf-8").splitlines():
            if not l.strip():
                continue
            o = json.loads(l)
            sn = o.get("shapeName", "").lstrip("/")
            if o.get("class") != "TSStatic" or sn not in zi.NameToInfo or not sn.endswith(".dae"):
                continue
            if any(abs(x) > 1e-6 for x in (o.get("rotationMatrix") or [1, 0, 0, 0, 1, 0, 0, 0, 1])[1:4]):
                continue
            pos = np.asarray(o.get("position", [0, 0, 0]), np.float64)
            s = zi.read(sn).decode("utf-8")
            V = optimize_level.parse(s)[0] + pos
            if not any((np.hypot(V[:, 0] - c[0], V[:, 1] - c[1]) < 60).any() for c in centres):
                continue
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
    stats["objects_dropped"] = sorted(x.rsplit("/", 1)[1] for x in gone)
    print("breno: old pieces removed %s, emptied shapes dropped %s" % (stats["removed"], stats["objects_dropped"]),
          flush=True)
    m_all, d_all = dr.Mesh(), dr.Mesh()
    for b in blds:
        b.build()
        for src, dst in ((b.m, m_all), (b.d, d_all)):
            for mat, L in src.parts.items():
                D = dst.parts.setdefault(mat, ([], [], [], []))
                for k in range(4):
                    D[k].extend(L[k])
    tmpd = os.path.join(os.environ.get("TEMP", "/tmp"), f"breno_{os.getpid()}")
    os.makedirs(tmpd, exist_ok=True)
    for fn, im in files.items():
        p = os.path.join(tmpd, fn)
        im.save(p)
        new_files[f"{lv}/{rel}/{fn}"] = open(p, "rb").read()
    c = np.mean(centres, 0)
    origin = np.array([c[0], c[1], 770.0])
    items = []
    for mesh, sp, name, col in ((m_all, shape, "breno", True), (d_all, dshape, "breno_decor", False)):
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
    if GROUP not in {x.get("name") for x in groups}:
        groups.append({"name": GROUP, "class": "SimGroup", "persistentId": bng.pid(), "__parent": "props"})
    new_files[props_items] = ("\n".join(json.dumps(x, separators=(",", ":")) for x in groups) + "\n").encode("utf-8")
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
    print("breno: %d + %d triangles, written in %.0f s" % (stats["triangles_breno"], stats["triangles_breno_decor"],
                                                            time.time() - t0), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(stats, open(report, "w"), indent=1)
    return 0
