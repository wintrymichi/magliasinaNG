"""The FLP station of Agno (Ferrovia Lugano-Ponte Tresa), modelled by hand from the open photos (v3.2, 2026-12-18,
michi: one hand-modelled building per thread, "stazione FLP di Agno").

The level had the station as one swissBUILDINGS3D block 67 x 13.6 m, 4 m high, with a hip-roofed box in it and the
generic house facades (shutters and balconies on a station). The photos (Wikimedia Commons "Agno railway station
01-06" 2012, two 2024 photos of the platform, the SBB Historic slides of the station building 1980-2007, all CC BY-SA;
Mapillary has none at the station; SWISSIMAGE for the roofs) show:

- the old station building of the line (1912): two storeys, the walls in a light orange ochre with cream pilasters at
  the corners and between the bays, a cream belt course and window surrounds, a white cornice on brackets under a hip
  roof of brown-red tiles with two chimneys, brown louvered shutters upstairs; on the platform its ground floor shows
  (doors and windows between cream pilasters), on the street side the newer front hides it;
- round it the one-storey block of the 1990s, smooth light cream render with thin pale blue lines, flat roof: on the
  street side a portico of square pillars in front of the old building, the passage through to the platform under
  the lettering "FLP  A G N O", the post office (yellow sign) and a taxi sign; on the platform side round windows
  (portholes) and a grey garage door at its north-east end, the passage, doors and windows, the orange ticket
  machines; a long glazed roof light over the hall in its south-west half;
- a glass canopy on steel cantilevers along the whole platform side, the clock and the blue "Agno" name boards
  under it, a paved platform with the white line along its edge, and the island platform between tracks 1 and 2.

The post office sign uses the level's look-alike name (shopfronts.BRANDS: "LA PASTA") as every other shop.

Placed by hand in a frame along the tracks: u along the station towards Lugano (azimuth 32.9 deg) from O (the south
corner of the survey block, its platform side), v across it towards the street (north-west), z up. The survey block,
its facade relief, roof details and house extras are cut out by triangle centroid (every geometry of a DAE), the
shopfronts' props in front of it too. Two shapes: the buildings and platforms with collision, the glass, signs and
small parts without.

A finishing step (after negozi_magliaso, before lod); alone: python build_level.py --finish agno_flp. Not idempotent:
it refuses a level that has the station already.
"""
import json, math, os, time, zipfile
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import bng
import optimize_level
import da_renato as dr
from config import LEVEL_NAME

GROUP = "agno_flp"
OPERATOR = "FLAP"   # michi 2026-12-18: every company name is a parody; FLAP as at Ponte Tresa station; place names stay
O = np.array([2439.31, 487.17])
AZ = math.radians(32.9)
T = np.array([math.sin(AZ), math.cos(AZ)])          # along the station, towards Lugano (north-east)
N = np.array([-T[1], T[0]])                          # across it, towards the street (north-west)

# the survey block (frame), measured on the built level
BLOCK = (0.0, 67.1, 0.0, 12.9)
OLD = (47.4, 59.6, 0.0, 9.0)                         # the old station building
TOP = 277.50                                         # the flat roof of the one-storey block
OLD_EAVE = 281.90                                    # the old building's wall top under the cornice
HALL = (7.0, 41.0, 3.2, 9.8)                         # the roof light over the hall
PASSAGE = (44.0, 47.2)                               # the passage from the street to the platform
CANOPY = (0.4, 66.7, -3.0)                           # u0, u1, the outer edge's v
PLATFORM = (-3.0, 67.1, -2.05)                       # u0, u1, the edge's v (track 1's near rail at v -3.0)
ISLAND = (6.0, 60.0, -7.05, -4.95)                   # between tracks 1 (v -3.5) and 2 (v -8.5)

# colours (sRGB) from the photos
OCHRE = (232, 170, 118)
CREAM = (236, 226, 200)
WHITE = (240, 238, 230)
RENDER = (232, 228, 216)
BLUE_LINE = (156, 186, 206)
STONE = (168, 164, 156)
BROWN = (110, 62, 40)
STEEL = (196, 200, 202)
DARKSTEEL = (82, 86, 90)
ORANGE = (226, 84, 34)
PAVING = (172, 170, 166)
CONCRETE = (190, 188, 182)
ROOF_TILE = 2.0
INTER_B, INTER_BL = "/usr/share/fonts/opentype/inter/Inter-Bold.otf", "/usr/share/fonts/opentype/inter/Inter-Black.otf"
INTER = "/usr/share/fonts/opentype/inter/Inter-Medium.otf"


def W(u, v, z):
    u, v, z = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float), np.asarray(z, float))
    xy = O + u[..., None] * T + v[..., None] * N
    return np.concatenate([xy, z[..., None]], -1)


def frame(P):
    d = np.asarray(P)[..., :2] - O
    return d @ T, d @ N


def right_of(out):
    """The viewer's right (frame 2D) looking at a face whose outward normal is `out` (the frame is right-handed)."""
    return np.array([-out[1], out[0]], float)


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
                L = np.hypot(*h)
                h = h / L if L > 1e-6 else np.array([1.0, 0.0])
                uvs = [((p[0] * h[0] + p[1] * h[1]) / tile, p[2] / tile) for p in (a, b, c, d)]
        self.quad(mat, Fp, n, uvs, col)

    def poly_flat(self, mat, pts, z, up, col, tile=1.0):
        import shapely
        from shapely.ops import triangulate
        pg = shapely.Polygon(pts)
        for t in triangulate(pg):
            if not pg.contains(t.representative_point()):
                continue
            q = np.array(t.exterior.coords)[:3]
            self.tri(mat, [W(p[0], p[1], z) for p in q], (0, 0, 1 if up else -1),
                     [(p[0] / tile, p[1] / tile) for p in q], col)

    def wall(self, mat, a, b, z0, z1, out, col, tile=1.0):
        self.face(mat, (a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1), (out[0], out[1], 0), col, tile)

    def pic(self, mat, c, out, w, z0, h, A, cell, off=0.02, col=(255, 255, 255)):
        """A picture of the atlas on a vertical quad centred at frame point c on a wall facing `out`, its right edge
        on the viewer's right (never mirrored)."""
        out = np.asarray(out, float)
        r = right_of(out)
        c = np.asarray(c, float) + out * off
        a, b = c - r * w / 2, c + r * w / 2
        self.face(mat, (a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z0 + h), (a[0], a[1], z0 + h),
                  (out[0], out[1], 0), col, uvs=A.uv(cell))

    def prism(self, mat, poly, z0, z1, col, tile=1.0):
        """Walls of a ring of frame points (any winding) from z0 to z1, facing out."""
        P = np.asarray(poly, float)
        area = 0.5 * np.sum(P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1])
        for i in range(len(P)):
            a, b = P[i], P[(i + 1) % len(P)]
            e = b - a
            out = np.array([e[1], -e[0]]) if area > 0 else np.array([-e[1], e[0]])
            out /= max(np.linalg.norm(out), 1e-9)
            self.wall(mat, a, b, z0, z1, out, col, tile)

    def tri3(self, mat, P, col, uv):
        """A triangle of world points, normal from its winding (counter-clockwise seen from outside)."""
        P = np.asarray(P, float)
        n = np.cross(P[1] - P[0], P[2] - P[0])
        self.tri(mat, P, n, uv, col)

    def quad3(self, mat, P, col, uv):
        self.tri3(mat, [P[0], P[1], P[2]], col, [uv[0], uv[1], uv[2]])
        self.tri3(mat, [P[0], P[2], P[3]], col, [uv[0], uv[2], uv[3]])


# ------------------------------------------------------------------ the ground
class Ground:
    """The terrain's height + 0.1 (the yards are meshed about 10 cm over it)."""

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
def _font(path, px):
    return dr._font(path, px)


def _shutters(d, x0, y0, x1, y1, col=BROWN):
    """Closed louvered shutters (two leaves)."""
    d.rectangle([x0, y0, x1, y1], fill=col)
    xm = (x0 + x1) // 2
    dark = tuple(int(c * 0.62) for c in col)
    light = tuple(min(255, int(c * 1.18)) for c in col)
    for y in range(y0 + 10, y1 - 8, 9):
        d.line([(x0 + 8, y), (xm - 4, y)], fill=dark, width=3)
        d.line([(xm + 4, y), (x1 - 8, y)], fill=dark, width=3)
        d.line([(x0 + 8, y + 3), (xm - 4, y + 3)], fill=light, width=1)
        d.line([(xm + 4, y + 3), (x1 - 8, y + 3)], fill=light, width=1)
    for x in (x0, xm - 3, xm + 3, x1 - 6):
        d.rectangle([x, y0, x + 5, y1], fill=dark)
    d.rectangle([x0, y0, x1, y0 + 6], fill=dark)
    d.rectangle([x0, y1 - 6, x1, y1], fill=dark)


def _surround(d, w, h, arch=True):
    """A cream window surround with a flat arch and a sill on an ochre-free picture (the whole cell is the frame)."""
    d.rectangle([0, 0, w - 1, h - 1], fill=CREAM)
    shade = tuple(int(c * 0.8) for c in CREAM)
    d.rectangle([0, h - 18, w - 1, h - 1], fill=(222, 214, 192))
    d.line([(0, h - 18), (w, h - 18)], fill=shade, width=3)
    if arch:
        d.rectangle([0, 0, w - 1, 22], fill=(242, 234, 212))
        d.line([(0, 22), (w, 22)], fill=shade, width=3)


def textures():
    """{file: PIL image}, the atlas and the means of the tinted textures."""
    rng = np.random.default_rng(912)
    A = dr.Atlas()
    P = 80                                                  # px per m in the atlas

    # upper-floor window of the old building: cream surround, brown shutters (1.5 x 2.4 m)
    for name, open_ in (("win_up", False), ("win_up_open", True)):
        w, h = int(1.5 * P), int(2.4 * P)
        im = Image.new("RGBA", (w, h), (0, 0, 0, 255))
        d = ImageDraw.Draw(im)
        _surround(d, w, h)
        x0, y0, x1, y1 = 16, 30, w - 16, h - 22
        if open_:
            d.rectangle([x0, y0, x1, y1], fill=(46, 48, 50))
            xm = (x0 + x1) // 2
            d.rectangle([x0, y0, x1, y1], outline=(225, 222, 214), width=5)
            d.line([(xm, y0), (xm, y1)], fill=(225, 222, 214), width=5)
            for k in (1, 2):
                y = y0 + (y1 - y0) * k // 3
                d.line([(x0, y), (x1, y)], fill=(225, 222, 214), width=3)
            _shutters(d, x0, y0 + 40, x0 + 18, y1)       # the leaves folded back: their edges show
            _shutters(d, x1 - 18, y0 + 40, x1, y1)
        else:
            _shutters(d, x0, y0, x1, y1)
        A.put(name, im)
    # ground-floor door of the old building (brown, panelled, fanlight), 1.5 x 3.0 m with its surround
    w, h = int(1.5 * P), int(3.0 * P)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 255))
    d = ImageDraw.Draw(im)
    _surround(d, w, h, arch=True)
    d.rectangle([14, 26, w - 14, h - 4], fill=(86, 50, 34))
    d.rectangle([20, 30, w - 20, 70], fill=(40, 44, 48))
    for x in (w // 3, 2 * w // 3):
        d.line([(x, 30), (x, 70)], fill=(120, 80, 60), width=3)
    xm = w // 2
    d.line([(xm, 74), (xm, h - 4)], fill=(50, 28, 18), width=4)
    for xa, xb in ((22, xm - 8), (xm + 8, w - 22)):
        for ya, yb in ((84, 150), (160, h - 14)):
            d.rectangle([xa, ya, xb, yb], outline=(62, 34, 22), width=3)
    A.put("door_old", im)
    # ground-floor window of the old building (bars, shutters folded back), 1.4 x 2.2 m
    w, h = int(1.4 * P), int(2.2 * P)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 255))
    d = ImageDraw.Draw(im)
    _surround(d, w, h)
    d.rectangle([16, 28, w - 16, h - 22], fill=(44, 46, 48))
    d.rectangle([16, 28, w - 16, h - 22], outline=(220, 216, 206), width=5)
    for x in range(26, w - 16, 14):
        d.line([(x, 28), (x, h - 22)], fill=(30, 30, 30), width=2)
    A.put("win_old", im)
    # porthole (round window) on alpha: 0.9 m
    s = int(0.9 * P)
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([0, 0, s - 1, s - 1], fill=(210, 212, 210, 255))
    d.ellipse([7, 7, s - 8, s - 8], fill=(40, 46, 52, 255))
    d.ellipse([18, 14, s // 2, s // 2], fill=(84, 96, 108, 255))
    A.put("porthole", im)
    # grey garage door (2.9 x 2.9 m), panels
    w = h = int(2.9 * P)
    im = Image.new("RGBA", (w, h), (150, 152, 150, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, w - 1, h - 1], outline=(110, 112, 110), width=8)
    for x in range(10, w - 8, 12):
        d.line([(x, 8), (x, h - 8)], fill=(132, 134, 132), width=3)
    d.line([(w // 2, 8), (w // 2, h - 8)], fill=(96, 98, 96), width=5)
    A.put("garage", im)
    # modern window (dark glass, light aluminium frame), 1.6 x 1.9 m
    w, h = int(1.6 * P), int(1.9 * P)
    im = Image.new("RGBA", (w, h), (205, 207, 206, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([8, 8, w - 9, h - 9], fill=(48, 54, 60))
    d.line([(w // 2, 8), (w // 2, h - 8)], fill=(205, 207, 206), width=6)
    d.polygon([(14, h - 14), (w // 2 - 6, 30), (w // 2 - 6, 70), (40, h - 14)], fill=(70, 80, 90))
    A.put("win_new", im)
    # glazed door (waiting room / shop), 2.0 x 2.6 m
    w, h = int(2.0 * P), int(2.6 * P)
    im = Image.new("RGBA", (w, h), (196, 198, 198, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([8, 8, w - 9, h - 9], fill=(56, 62, 66))
    d.line([(w // 2, 8), (w // 2, h - 8)], fill=(196, 198, 198), width=7)
    d.line([(8, int(0.55 * h)), (w - 8, int(0.55 * h))], fill=(150, 152, 152), width=4)
    for i in range(4):
        x = 20 + 36 * i
        d.rectangle([x, int(0.62 * h), x + 26, h - 20], fill=(120, 118, 110))
    A.put("door_glass", im)
    # inside of the portico (dark doorway with a lit room), 1.8 x 2.6 m
    w, h = int(1.8 * P), int(2.6 * P)
    im = Image.new("RGBA", (w, h), (52, 50, 48, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, w - 1, h - 1], outline=(110, 80, 60), width=8)
    d.rectangle([20, 20, w - 20, 120], fill=(70, 72, 74))
    A.put("door_dark", im)
    # the operator's letters "FLP" (red) and the name "AGNO" (grey, spaced) on alpha
    im = Image.new("RGBA", (300, 110), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    dr._ctext(d, (0, 0, 300, 110), OPERATOR, _font(INTER_B, 96), (204, 40, 36, 255), spacing=26)
    A.put("flp", im)
    im = Image.new("RGBA", (640, 110), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    dr._ctext(d, (0, 0, 640, 110), "AGNO", _font(INTER, 92), (108, 112, 116, 255), spacing=74)
    A.put("agno", im)
    # the blue station name board (1.6 x 0.36 m): FLP mark + "Agno"
    w, h = 512, 116
    im = Image.new("RGBA", (w, h), (24, 56, 140, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, w - 1, h - 1], outline=(240, 240, 240), width=6)
    d.rectangle([14, 26, 110, 90], fill=(240, 240, 240))
    dr._ctext(d, (14, 26, 110, 90), OPERATOR, _font(INTER_B, 32), (204, 40, 36))
    dr._ctext(d, (110, 0, w, h), "Agno", _font(INTER_B, 74), (250, 250, 250))
    A.put("board", im)
    # the post office's sign (look-alike name, shopfronts.BRANDS) 1.6 x 0.42 m
    w, h = 512, 134
    im = Image.new("RGBA", (w, h), (255, 204, 0, 255))
    d = ImageDraw.Draw(im)
    dr._ctext(d, (110, 0, w - 10, h), "LA PASTA", _font(INTER_B, 64), (20, 20, 20))
    d.rectangle([22, 34, 92, 100], outline=(220, 0, 20), width=8)
    d.line([(40, 50), (74, 84)], fill=(220, 0, 20), width=8)
    A.put("posta", im)
    # taxi sign (yellow, black) 1.2 x 0.5 m
    w, h = 384, 160
    im = Image.new("RGBA", (w, h), (250, 214, 40, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, w - 1, h - 1], outline=(30, 30, 30), width=6)
    dr._ctext(d, (0, 6, w, 80), "TAXI  AGNO", _font(INTER_B, 54), (20, 20, 20))
    dr._ctext(d, (0, 84, w, 150), "091 604 00 00", _font(INTER_B, 46), (20, 20, 20))
    A.put("taxi", im)
    # station clock (round, on alpha) 0.8 m
    s = 256
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([0, 0, s - 1, s - 1], fill=(70, 72, 74, 255))
    d.ellipse([8, 8, s - 9, s - 9], fill=(248, 248, 246, 255))
    c = s / 2
    for k in range(60):
        a = math.radians(k * 6)
        r0 = 96 if k % 5 else 82
        d.line([(c + r0 * math.sin(a), c - r0 * math.cos(a)), (c + 112 * math.sin(a), c - 112 * math.cos(a))],
               fill=(20, 20, 20), width=8 if k % 5 == 0 else 3)
    for a, L, wd in ((math.radians(290), 64, 12), (math.radians(60), 96, 9)):     # 10:10
        d.line([(c, c), (c + L * math.sin(a), c - L * math.cos(a))], fill=(20, 20, 20), width=wd)
    a = math.radians(150)
    d.line([(c, c), (c + 92 * math.sin(a), c - 92 * math.cos(a))], fill=(200, 20, 20), width=4)
    d.ellipse([c + 92 * math.sin(a) - 9, c - 92 * math.cos(a) - 9, c + 92 * math.sin(a) + 9, c - 92 * math.cos(a) + 9],
              fill=(200, 20, 20))
    A.put("clock", im)
    # ticket machine front (0.75 x 1.75 m), orange
    w, h = 192, 448
    im = Image.new("RGBA", (w, h), ORANGE + (255,))
    d = ImageDraw.Draw(im)
    d.rectangle([20, 60, w - 20, 200], fill=(40, 44, 48))
    d.rectangle([28, 68, w - 28, 192], fill=(90, 130, 170))
    d.rectangle([20, 220, w - 20, 300], fill=(236, 236, 232))
    for i in range(3):
        for j in range(4):
            d.rectangle([32 + 34 * j, 232 + 22 * i, 56 + 34 * j, 248 + 22 * i], fill=(60, 60, 60))
    d.rectangle([60, 330, w - 60, 350], fill=(30, 30, 30))
    d.rectangle([20, 14, w - 20, 46], fill=(250, 250, 250))
    dr._ctext(d, (20, 14, w - 20, 46), "Biglietti", _font(INTER_B, 22), (30, 30, 30))
    A.put("ticket", im)
    # timetable case (0.8 x 1.1 m)
    w, h = 200, 280
    im = Image.new("RGBA", (w, h), (210, 210, 206, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([10, 10, w - 10, h - 10], fill=(252, 250, 236))
    d.rectangle([16, 16, w - 16, 44], fill=(250, 214, 40))
    for i in range(18):
        L = int(rng.integers(60, 150))
        d.line([(20, 56 + 12 * i), (20 + L, 56 + 12 * i)], fill=(90, 90, 90), width=3)
    A.put("timetable", im)
    # canopy glass (light, see-through), roof light glazing seen from above
    files = {}
    g = np.zeros((128, 128, 4), np.uint8)
    g[..., :3] = (176, 196, 198)
    g[..., 3] = 150
    g[:6, :, :3] = (90, 96, 100)
    g[:6, :, 3] = 255
    files["t_flp_glass.png"] = Image.fromarray(g)
    # plaster: fine stucco noise
    n = 512

    def noise(scale, amp, seed, n=512):
        r = np.random.default_rng(seed).standard_normal((n // scale + 2, n // scale + 2))
        im = Image.fromarray(((r - r.min()) / (np.ptp(r) + 1e-9) * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC)
        return (np.asarray(im, np.float32) / 255 - 0.5) * amp

    pl = 236 + noise(2, 12, 1) + noise(16, 10, 2) + noise(64, 8, 3)
    files["t_flp_plaster.png"] = Image.fromarray(np.repeat(np.clip(pl, 0, 255)[..., None], 3, -1).astype(np.uint8))
    # roof tiles (brown-red), 1024 px over ROOF_TILE m: rows of interlocking tiles
    m = 1024
    y, x = np.mgrid[0:m, 0:m].astype(np.float32)
    row = 1024 / 6.0                                      # 6 rows per tile repeat (33 cm)
    col = 1024 / 9.0
    fy = (y % row) / row
    fx = (x % col) / col
    r = rng.random((7, 10))
    tone = r[(y // row).astype(int) % 6, (x // col).astype(int) % 9]
    base = np.array([138, 72, 52], np.float32)
    shade = 0.72 + 0.38 * fy - 0.22 * (np.abs(fx - 0.5) > 0.44) + 0.10 * np.cos(fx * 2 * np.pi)
    shade -= 0.35 * (fy > 0.92)
    im = base[None, None] * (shade * (0.85 + 0.3 * tone))[..., None] + noise(4, 16, 5, m)[..., None]
    files["t_flp_tiles.png"] = Image.fromarray(np.clip(im, 0, 255).astype(np.uint8))
    # flat roof: grey membrane with seams
    fr = 150 + noise(2, 14, 6) + noise(32, 22, 7)
    fr[::128, :] -= 25
    files["t_flp_flat.png"] = Image.fromarray(np.repeat(np.clip(fr, 0, 255)[..., None], 3, -1).astype(np.uint8))
    # platform pavers (concrete, 20 x 10 cm in bond), 512 px over 2 m
    pv = 176 + noise(2, 16, 8) + noise(32, 12, 9)
    yy, xx = np.mgrid[0:n, 0:n]
    bw, bh = 51, 25
    joint = ((yy % bh) < 2) | (((xx + (yy // bh % 2) * bw // 2) % bw) < 2)
    pv[joint] -= 45
    files["t_flp_paving.png"] = Image.fromarray(np.repeat(np.clip(pv, 0, 255)[..., None], 3, -1).astype(np.uint8))
    files["t_flp_white.png"] = Image.new("RGB", (16, 16), (255, 255, 255))
    files["t_flp_atlas.png"] = A.im
    means = {k: float(np.asarray(files[k].convert("L"), np.float32).mean())
             for k in ("t_flp_plaster.png", "t_flp_paving.png", "t_flp_flat.png")}
    return files, A, means


# ------------------------------------------------------------------ the station
class Site:
    def __init__(self, ground, A, means):
        self.g = ground
        self.A = A
        self.m = Mesh()          # with collision
        self.d = Mesh()          # decor, no collision
        self.Pl = lambda rgb: dr.tint(rgb, means["t_flp_plaster.png"])
        self.Pv = lambda rgb: dr.tint(rgb, means["t_flp_paving.png"])
        self.rng = np.random.default_rng(5)
        # floor levels: the street side and the platform side of the block
        self.zs = max(ground(u, BLOCK[3] + 0.6) for u in np.linspace(1, 66, 14))
        self.zp = max(ground(u, -1.0) for u in np.linspace(1, 66, 14))
        self.z0 = max(self.zs, self.zp)

    # -- helpers
    def plaster(self, a, b, z0, z1, out, rgb, mesh=None):
        (mesh or self.m).wall("mp_flp_plaster", a, b, z0, z1, out, self.Pl(rgb), tile=2.0)

    def band(self, a, b, z0, z1, out, rgb, depth=0.05, mesh=None):
        """A strip standing `depth` out of a wall from a to b (frame points) between z0 and z1."""
        m = mesh or self.m
        a, b, out = np.asarray(a, float), np.asarray(b, float), np.asarray(out, float)
        o = out * depth
        m.wall("mp_flp_plaster", a + o, b + o, z0, z1, out, self.Pl(rgb), tile=2.0)
        t = (b - a) / np.linalg.norm(b - a)
        m.wall("mp_flp_plaster", b, b + o, z0, z1, t, self.Pl(rgb), tile=2.0)
        m.wall("mp_flp_plaster", a + o, a, z0, z1, -t, self.Pl(rgb), tile=2.0)
        m.face("mp_flp_plaster", (*(a + o), z1), (*(b + o), z1), (*b, z1), (*a, z1), (0, 0, 1), self.Pl(rgb), 2.0)
        m.face("mp_flp_plaster", (*a, z0), (*b, z0), (*(b + o), z0), (*(a + o), z0), (0, 0, -1), self.Pl(rgb), 2.0)

    def pic(self, c, out, w, z0, h, cell, off=0.025, mat="mp_flp_atlas", mesh=None):
        (mesh or self.d).pic(mat, c, out, w, z0, h, self.A, cell, off=off)

    def metal(self, u0, u1, v0, v1, z0, z1, col=STEEL, mesh=None, skip=()):
        (mesh or self.m).box("mp_flp_metal", u0, u1, v0, v1, z0, z1, col, skip=skip)

    # -- the one-storey block
    def block(self):
        z0, top = self.z0 - 0.6, TOP
        u0, u1, v0, v1 = BLOCK
        ou0, ou1, ov0, ov1 = OLD
        pu0, pu1 = PASSAGE
        # walls: platform side (v0, out -v) in pieces round the old building and the passage
        for a, b in ((u0, pu0), (pu1, ou0), (ou1, u1)):
            self.plaster((b, v0), (a, v0), z0, top, (0, -1), RENDER)
        # street side (v1, out +v): solid wall up to the portico, the portico in front of the old building
        PORT = (49.4, u1)
        for a, b in ((u0, pu0),):
            self.plaster((a, v1), (b, v1), z0, top, (0, 1), RENDER)
        self.plaster((pu1, v1), (PORT[0], v1), z0, top, (0, 1), RENDER)
        # the portico: fascia over the bays, square pillars, the back wall (the old building / the annex)
        fz = top - 1.15
        self.plaster((PORT[0], v1), (PORT[1], v1), fz, top, (0, 1), RENDER)
        self.m.face("mp_flp_plaster", (PORT[0], v1, fz), (PORT[1], v1, fz), (PORT[1], ov1, fz), (PORT[0], ov1, fz),
                    (0, 0, -1), self.Pl(WHITE), 2.0)
        for pc in (49.75, 53.3, 56.9, 60.5, 63.9, 66.75):
            self.m.box("mp_flp_plaster", pc - 0.35, pc + 0.35, v1 - 0.7, v1, z0, fz, self.Pl(RENDER), tile=2.0,
                       skip=("+z",))
            self.m.box("mp_flp_plaster", pc - 0.42, pc + 0.42, v1 - 0.77, v1 + 0.07, self.zs - 0.05, self.zs + 0.45,
                       self.Pl(STONE), tile=2.0, skip=("-z",))
        self.plaster((ou1, ov1), (u1, ov1), z0, fz, (0, 1), CREAM)          # the annex's front in the portico
        self.plaster((PORT[0], ov1), (ou0, ov1), z0, fz, (0, 1), CREAM)
        self.plaster((PORT[0], ov1), (PORT[0], v1), z0, fz, (1, 0), RENDER)
        # the ends
        self.plaster((u0, v0), (u0, v1), z0, top, (-1, 0), RENDER)
        self.plaster((u1, v1), (u1, v0), z0, top, (1, 0), RENDER)
        # the passage: walls, ceiling
        self.plaster((pu0, v1), (pu0, v0), z0, top - 1.2, (1, 0), RENDER)
        self.plaster((pu1, v0), (pu1, v1), z0, top - 1.2, (-1, 0), RENDER)
        self.plaster((pu1, v0), (pu0, v0), top - 1.2, top, (0, -1), RENDER)
        self.plaster((pu0, v1), (pu1, v1), top - 1.2, top, (0, 1), RENDER)
        self.m.face("mp_flp_plaster", (pu0, v0, top - 1.2), (pu1, v0, top - 1.2), (pu1, v1, top - 1.2),
                    (pu0, v1, top - 1.2), (0, 0, -1), self.Pl(WHITE), 2.0)
        self.m.face("mp_flp_paving", (pu0, v0, self.z0 + 0.02), (pu1, v0, self.z0 + 0.02), (pu1, v1, self.z0 + 0.02),
                    (pu0, v1, self.z0 + 0.02), (0, 0, 1), self.Pv(PAVING), 2.0)
        # flat roof with a coping, the roof light over the hall
        ring = [(u0, v0), (ou0, v0), (ou0, ov1), (ou1, ov1), (ou1, v0), (u1, v0), (u1, v1), (u0, v1)]
        self.m.poly_flat("mp_flp_flat", ring, top + 0.02, True, (255, 255, 255), tile=4.0)
        self.m.prism("mp_flp_metal", [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], top - 0.05, top + 0.22, (176, 178, 178))
        self.m.prism("mp_flp_metal", [(u0 + 0.18, v0 + 0.18), (u0 + 0.18, v1 - 0.18), (u1 - 0.18, v1 - 0.18),
                                      (u1 - 0.18, v0 + 0.18)], top, top + 0.22, (176, 178, 178))
        self.m.face("mp_flp_metal", (u0, v0, top + 0.22), (u1, v0, top + 0.22), (u1, v0 + 0.18, top + 0.22),
                    (u0, v0 + 0.18, top + 0.22), (0, 0, 1), (176, 178, 178))
        self.m.face("mp_flp_metal", (u0, v1 - 0.18, top + 0.22), (u1, v1 - 0.18, top + 0.22), (u1, v1, top + 0.22),
                    (u0, v1, top + 0.22), (0, 0, 1), (176, 178, 178))
        self.hall_light()
        # thin pale blue lines round the block (two courses)
        for z in (self.z0 + 1.0, top - 1.25):
            for a, b in ((u0, pu0), (pu1, ou0), (ou1, u1)):
                self.band((b, v0), (a, v0), z, z + 0.05, (0, -1), BLUE_LINE, 0.012, self.d)
            for a, b in ((u0, pu0), (pu1, PORT[0])):
                self.band((a, v1), (b, v1), z, z + 0.05, (0, 1), BLUE_LINE, 0.012, self.d)
            self.band((u0, v0), (u0, v1), z, z + 0.05, (-1, 0), BLUE_LINE, 0.012, self.d)
            self.band((u1, v1), (u1, v0), z, z + 0.05, (1, 0), BLUE_LINE, 0.012, self.d)
        # plinth (grey) round the outside
        for a, b, out in (((u1, v0), (ou1, v0), (0, -1)), ((pu0, v0), (u0, v0), (0, -1)), ((ou0, v0), (pu1, v0), (0, -1)),
                          ((u0, v1), (pu0, v1), (0, 1)), ((pu1, v1), (PORT[0], v1), (0, 1)),
                          ((u0, v0), (u0, v1), (-1, 0)), ((u1, v1), (u1, v0), (1, 0))):
            self.band(a, b, z0, max(self.zs, self.zp) + 0.25, out, STONE, 0.03)
        self.openings_block(PORT)

    def hall_light(self):
        """The long glazed roof light over the hall: a low gable of glass on a metal upstand."""
        u0, u1, v0, v1 = HALL
        zb, zr = TOP + 0.45, TOP + 1.55
        vm = (v0 + v1) / 2
        self.m.prism("mp_flp_metal", [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], TOP, zb, (200, 202, 202))
        A = self.A
        for (va, vb, nv) in ((v0, vm, -1), (v1, vm, 1)):
            # glass slope in bays of 2 m with metal ribs
            P = [W(u0, va, zb), W(u1, va, zb), W(u1, vb, zr), W(u0, vb, zr)]
            if nv > 0:
                P = [P[1], P[0], P[3], P[2]]
            L = u1 - u0
            self.d.quad3("mp_flp_glass", P, (255, 255, 255), [(0, 0), (L / 2, 0), (L / 2, 1), (0, 1)])
            for k in range(int(L / 2) + 1):
                uu = u0 + 2.0 * k
                self.d.quad3("mp_flp_metal", [W(uu - 0.04, va, zb + 0.01), W(uu + 0.04, va, zb + 0.01),
                                              W(uu + 0.04, vb, zr + 0.01), W(uu - 0.04, vb, zr + 0.01)][::(1 if nv < 0 else -1)],
                             (90, 94, 98), [(0, 0), (1, 0), (1, 1), (0, 1)])
        for uu, nu in ((u0, -1), (u1, 1)):
            P = [W(uu, v0, zb), W(uu, v1, zb), W(uu, vm, zr)]
            if nu > 0:
                P = P[::-1]
            self.d.tri3("mp_flp_glass", P, (255, 255, 255), [(0, 0), (1, 0), (0.5, 1)])
        self.m.box("mp_flp_metal", u0, u1, vm - 0.08, vm + 0.08, zr - 0.02, zr + 0.1, (150, 152, 154), skip=("-z",))

    def openings_block(self, PORT):
        z = self.z0
        u0, u1, v0, v1 = BLOCK
        ou0, ou1 = OLD[0], OLD[1]
        # platform side, south-west of the passage: windows, the waiting room's glazed doors, portholes
        for uu in np.arange(3.0, PASSAGE[0] - 1.5, 4.0):
            kind = "door_glass" if int(uu) in (15, 27, 39) else "win_new"
            if kind == "door_glass":
                self.pic((uu, v0), (0, -1), 2.0, z, 2.6, kind)
            else:
                self.pic((uu, v0), (0, -1), 1.6, z + 0.9, 1.9, kind)
        for uu in (5.0, 9.0):
            pass
        # north-east of the old building: two portholes, the garage door
        for uu in (60.8, 62.3):
            self.pic((uu, v0), (0, -1), 0.9, z + 1.9, 0.9, "porthole", mat="mp_flp_cut")
        self.pic((65.0, v0), (0, -1), 2.9, z, 2.9, "garage")
        # street side south-west of the passage: windows, the post office's door, an arched opening
        for uu in np.arange(3.0, PASSAGE[0] - 6.0, 4.5):
            self.pic((uu, v1), (0, 1), 1.6, z + 0.9, 1.9, "win_new")
        self.pic((38.6, v1), (0, 1), 2.0, z, 2.6, "door_glass")
        self.pic((41.6, v1), (0, 1), 1.6, z + 0.9, 1.9, "win_new")
        self.pic((PASSAGE[1] + 1.1, v1), (0, 1), 1.6, z + 0.9, 1.9, "win_new")
        # signs on the street fascia: FLP + AGNO over the passage, the post office, the taxi
        fz = TOP - 1.0
        self.pic((48.0, v1), (0, 1), 1.45, fz + 0.25, 0.53, "flp", mat="mp_flp_cut", off=0.03)
        self.pic((44.8, v1), (0, 1), 3.2, fz + 0.25, 0.55, "agno", mat="mp_flp_cut", off=0.03)
        self.pic((40.0, v1), (0, 1), 1.6, fz + 0.3, 0.42, "posta", off=0.04)
        self.pic((51.6, v1), (0, 1), 1.0, z + 2.0, 0.42, "taxi", off=0.02)
        # the ends: a window, a door
        self.pic((0.0, 5.0), (-1, 0), 1.6, z + 0.9, 1.9, "win_new")
        self.pic((0.0, 9.0), (-1, 0), 1.6, z + 0.9, 1.9, "win_new")
        self.pic((u1, 6.5), (1, 0), 2.0, z, 2.6, "door_glass")
        # in the portico: doors and windows on its back wall
        for uu, cell, w, h, zz in ((61.5, "door_dark", 1.8, 2.6, z), (64.9, "win_new", 1.6, 1.9, z + 0.9)):
            self.pic((uu, OLD[3]), (0, 1), w, zz, h, cell)

    # -- the old station building
    def old(self):
        u0, u1, v0, v1 = OLD
        zb, ze = self.z0 - 0.6, OLD_EAVE
        zf = TOP + 0.0                                         # the upper floor's sill line ~ the block's roof
        walls = (((u1, v0), (u0, v0), (0, -1), zb),            # platform side: full height
                 ((u0, v1), (u1, v1), (0, 1), TOP - 0.1),       # street side: over the portico's fascia
                 ((u0, v0), (u0, v1), (-1, 0), TOP - 0.1),      # the ends over the block's roof
                 ((u1, v1), (u1, v0), (1, 0), TOP - 0.1))
        for a, b, out, z0 in walls:
            self.plaster(a, b, z0, ze, out, OCHRE)
        # the street-side ground floor seen in the portico (ochre with the cream bands)
        self.plaster((u0, v1), (u1, v1), zb, TOP - 0.1, (0, 1), OCHRE)
        # cream pilasters at the corners and between the bays, belt course, cornice
        for a, b, out, z0 in walls:
            a, b, out = np.asarray(a, float), np.asarray(b, float), np.asarray(out, float)
            L = np.linalg.norm(b - a)
            t = (b - a) / L
            zlo = self.z0 if out[1] < 0 else TOP
            for f in (0.0, 1.0):
                p = a + t * L * f
                p0, p1 = (p, p + t * 0.55) if f == 0 else (p - t * 0.55, p)
                self.band(p0, p1, zlo - (0.6 if out[1] < 0 else 0), ze, out, CREAM, 0.06)
            nb = 4 if abs(out[1]) > 0.5 else 2                 # pilaster strips between the window bays
            for k in range(1, nb):
                p = a + t * L * k / nb
                self.band(p - t * 0.22, p + t * 0.22, zlo - (0.6 if out[1] < 0 else 0), ze - 0.55, out, CREAM, 0.035)
            self.band(a - t * 0.06, b + t * 0.06, zf + 0.35, zf + 0.62, out, CREAM, 0.07)    # belt course
            self.band(a - t * 0.1, b + t * 0.1, ze - 0.55, ze - 0.38, out, CREAM, 0.05)       # frieze line
        # stone plinth on the platform side
        self.band((u1 + 0.07, v0), (u0 - 0.07, v0), self.z0 - 0.6, self.z0 + 0.45, (0, -1), STONE, 0.09)
        # windows upstairs: 4 on each long side, 2 on each end; downstairs on the platform side doors and windows
        zw = zf + 0.95
        for uu in u0 + (np.arange(4) + 0.5) * (u1 - u0) / 4:
            self.pic((uu, v0), (0, -1), 1.5, zw, 2.4, "win_up")
            self.pic((uu, v1), (0, 1), 1.5, zw, 2.4, "win_up" if uu > 52 else "win_up_open")
        for vv in v0 + (np.arange(2) + 0.5) * (v1 - v0) / 2:
            self.pic((u0, vv), (-1, 0), 1.5, zw, 2.4, "win_up")
            self.pic((u1, vv), (1, 0), 1.5, zw, 2.4, "win_up")
        for uu, cell in zip(u0 + (np.arange(4) + 0.5) * (u1 - u0) / 4, ("win_old", "door_old", "door_old", "win_old")):
            if cell == "door_old":
                self.pic((uu, v0), (0, -1), 1.5, self.z0, 3.0, cell)
            else:
                self.pic((uu, v0), (0, -1), 1.4, self.z0 + 0.6, 2.2, cell)
        for uu in u0 + (np.arange(4) + 0.5) * (u1 - u0) / 4:
            self.pic((uu, v1), (0, 1), 1.5, self.z0, 3.0, "door_old" if 51 < uu < 56 else "win_old")
        self.cornice()
        self.roof()
        for uu, vv in ((u0 + 3.2, v0 + 4.0), (u1 - 3.0, v1 - 3.6)):
            zt = self.roof_z(uu, vv)
            self.m.box("mp_flp_plaster", uu - 0.35, uu + 0.35, vv - 0.28, vv + 0.28, zt - 0.4, zt + 1.15, self.Pl(OCHRE),
                       tile=2.0, skip=("-z",))
            self.m.box("mp_flp_plaster", uu - 0.42, uu + 0.42, vv - 0.35, vv + 0.35, zt + 1.15, zt + 1.3, self.Pl(CREAM),
                       tile=2.0)
            self.m.box("mp_flp_tiles", uu - 0.3, uu + 0.3, vv - 0.25, vv + 0.25, zt + 1.3, zt + 1.42, (255, 255, 255))

    EAVE_OUT = 0.75
    PITCH = math.radians(23)

    def roof_z(self, uu, vv):
        u0, u1, v0, v1 = OLD
        e = self.EAVE_OUT
        d = min(uu - (u0 - e), (u1 + e) - uu, vv - (v0 - e), (v1 + e) - vv)
        return OLD_EAVE + 0.32 + d * math.tan(self.PITCH)

    def cornice(self):
        """A white cornice on small brackets round the eaves."""
        u0, u1, v0, v1 = OLD
        ze = OLD_EAVE
        e = self.EAVE_OUT
        col = self.Pl(WHITE)
        # the slab of the cornice (soffit + fascia)
        self.m.box("mp_flp_plaster", u0 - e, u1 + e, v0 - e, v1 + e, ze + 0.12, ze + 0.32, col, tile=2.0, skip=("+z",))
        self.m.box("mp_flp_plaster", u0 - 0.12, u1 + 0.12, v0 - 0.12, v1 + 0.12, ze - 0.12, ze + 0.12, col, tile=2.0,
                   skip=("+z", "-z"))
        # brackets every 0.9 m on the long sides, the ends
        for uu in np.arange(u0 + 0.3, u1 - 0.2, 0.9):
            for vv, s in ((v0, -1), (v1, 1)):
                a, b = (vv, vv + s * (e - 0.1))
                self.d.box("mp_flp_plaster", uu - 0.07, uu + 0.07, min(a, b), max(a, b), ze - 0.05, ze + 0.12, col,
                           tile=2.0, skip=("+z",))
        for vv in np.arange(v0 + 0.3, v1 - 0.2, 0.9):
            for uu, s in ((u0, -1), (u1, 1)):
                a, b = (uu, uu + s * (e - 0.1))
                self.d.box("mp_flp_plaster", min(a, b), max(a, b), vv - 0.07, vv + 0.07, ze - 0.05, ze + 0.12, col,
                           tile=2.0, skip=("+z",))

    def roof(self):
        """The hip roof of tiles over the cornice, ridge along u."""
        u0, u1, v0, v1 = OLD
        e = self.EAVE_OUT
        a0, a1, b0, b1 = u0 - e, u1 + e, v0 - e, v1 + e
        z = OLD_EAVE + 0.32
        h = (b1 - b0) / 2 * math.tan(self.PITCH)
        vm = (b0 + b1) / 2
        r0, r1 = a0 + (b1 - b0) / 2, a1 - (b1 - b0) / 2
        zr = z + h
        Pc = lambda u, v, zz: W(u, v, zz)
        sl = (b1 - b0) / 2 / math.cos(self.PITCH)
        t = ROOF_TILE
        col = (255, 255, 255)
        m = self.m
        # long sides (trapezoids): uvs along u, up the slope
        m.quad3("mp_flp_tiles", [Pc(a0, b0, z), Pc(a1, b0, z), Pc(r1, vm, zr), Pc(r0, vm, zr)], col,
                [(a0 / t, 0), (a1 / t, 0), (r1 / t, sl / t), (r0 / t, sl / t)])
        m.quad3("mp_flp_tiles", [Pc(a1, b1, z), Pc(a0, b1, z), Pc(r0, vm, zr), Pc(r1, vm, zr)], col,
                [(-a1 / t, 0), (-a0 / t, 0), (-r0 / t, sl / t), (-r1 / t, sl / t)])
        # hip ends (triangles): uvs along v
        m.tri3("mp_flp_tiles", [Pc(a0, b1, z), Pc(a0, b0, z), Pc(r0, vm, zr)], col,
               [(-b1 / t, 0), (-b0 / t, 0), (-vm / t, sl / t)])
        m.tri3("mp_flp_tiles", [Pc(a1, b0, z), Pc(a1, b1, z), Pc(r1, vm, zr)], col,
               [(b0 / t, 0), (b1 / t, 0), (vm / t, sl / t)])
        # ridge and hip caps (round tiles as thin boxes along the lines)
        cap = (124, 66, 46)
        for p, q in ((Pc(r0, vm, zr), Pc(r1, vm, zr)), (Pc(a0, b0, z), Pc(r0, vm, zr)), (Pc(a0, b1, z), Pc(r0, vm, zr)),
                     (Pc(a1, b0, z), Pc(r1, vm, zr)), (Pc(a1, b1, z), Pc(r1, vm, zr))):
            self.d.tube("mp_flp_metal", [p + [0, 0, 0.04], q + [0, 0, 0.04]], 0.09, cap, k=6)
        # gutters (copper-grey)
        g = (120, 118, 110)
        for p, q in ((Pc(a0, b0, z), Pc(a1, b0, z)), (Pc(a1, b0, z), Pc(a1, b1, z)), (Pc(a1, b1, z), Pc(a0, b1, z)),
                     (Pc(a0, b1, z), Pc(a0, b0, z))):
            self.d.tube("mp_flp_metal", [p - [0, 0, 0.05], q - [0, 0, 0.05]], 0.07, g, k=6)

    # -- the canopy along the platform
    def canopy(self):
        u0, u1, vo = CANOPY
        zw, zo = TOP - 0.55, TOP - 0.75                     # the glass at the wall, at the outer edge
        # glass in one sheet, the frame beams along both edges, cantilevers every 4.5 m with a tie to the wall
        P = [W(u0, vo, zo), W(u1, vo, zo), W(u1, 0.0, zw), W(u0, 0.0, zw)]
        L = u1 - u0
        self.d.quad3("mp_flp_glass", P, (255, 255, 255), [(0, 0), (L / 1.5, 0), (L / 1.5, 1), (0, 1)])
        self.d.quad3("mp_flp_glass", P[::-1], (255, 255, 255), [(0, 1), (L / 1.5, 1), (L / 1.5, 0), (0, 0)])
        self.metal(u0, u1, vo - 0.06, vo + 0.1, zo - 0.22, zo + 0.04, STEEL)
        self.metal(u0, u1, -0.14, 0.0, zw - 0.2, zw + 0.05, STEEL)
        for uu in np.arange(u0, u1 + 0.01, (u1 - u0) / round((u1 - u0) / 1.5)):
            self.d.quad3("mp_flp_metal", [W(uu - 0.03, vo, zo + 0.012), W(uu + 0.03, vo, zo + 0.012),
                                          W(uu + 0.03, 0.0, zw + 0.012), W(uu - 0.03, 0.0, zw + 0.012)],
                         (150, 154, 156), [(0, 0), (1, 0), (1, 1), (0, 1)])
        n = round((u1 - u0) / 4.5)
        for uu in np.linspace(u0 + 0.3, u1 - 0.3, n + 1):
            # the cantilever (an I-beam), its post against the wall, the tie rod up to the wall
            self.metal(uu - 0.07, uu + 0.07, vo, 0.0, zo - 0.3, zw - 0.02, DARKSTEEL)
            self.metal(uu - 0.08, uu + 0.08, -0.16, 0.0, self.z0 - 0.1, zw, DARKSTEEL)
            self.d.tube("mp_flp_metal", [W(uu, vo + 0.15, zo + 0.02), W(uu, -0.05, TOP - 0.15)], 0.025, DARKSTEEL, k=6)

    # -- the platforms
    def platforms(self):
        u0, u1, ve = PLATFORM
        zp = self.zp + 0.25
        self.zplat = zp
        m = self.m
        # the slab: paving between the edge and the wall, the edge stone, the white line and the tactile strip
        m.face("mp_flp_paving", (u0, ve + 0.3, zp), (u1, ve + 0.3, zp), (u1, 0.0, zp), (u0, 0.0, zp), (0, 0, 1),
               self.Pv(PAVING), 2.0)
        m.box("mp_flp_plaster", u0, u1, ve, ve + 0.3, self.zp - 0.5, zp, self.Pl(CONCRETE), tile=2.0, skip=("+v",))
        m.face("mp_flp_plaster", (u0 - 1.6, ve, self.zp - 0.02), (u0, ve, zp), (u0, 0.0, zp), (u0 - 1.6, 0.0, self.zp - 0.02),
               (0, 0, 1), self.Pl(CONCRETE), 2.0)               # the ramp down at the south-west end
        self.d.face("mp_flp_metal", (u0, ve + 0.42, zp + 0.004), (u1, ve + 0.42, zp + 0.004), (u1, ve + 0.52, zp + 0.004),
                    (u0, ve + 0.52, zp + 0.004), (0, 0, 1), (238, 238, 234))
        self.d.face("mp_flp_metal", (u0, ve + 0.9, zp + 0.004), (u1, ve + 0.9, zp + 0.004), (u1, ve + 1.2, zp + 0.004),
                    (u0, ve + 1.2, zp + 0.004), (0, 0, 1), (226, 226, 222))
        # the island platform between tracks 1 and 2
        a0, a1, b0, b1 = ISLAND
        zi = self.g((a0 + a1) / 2, (b0 + b1) / 2) + 0.25
        m.box("mp_flp_plaster", a0, a1, b0, b1, zi - 0.7, zi, self.Pl(CONCRETE), tile=2.0)
        m.face("mp_flp_paving", (a0, b0 + 0.3, zi + 0.005), (a1, b0 + 0.3, zi + 0.005), (a1, b1 - 0.3, zi + 0.005),
               (a0, b1 - 0.3, zi + 0.005), (0, 0, 1), self.Pv(PAVING), 2.0)
        for vv in (b0 + 0.42, b1 - 0.52):
            self.d.face("mp_flp_metal", (a0, vv, zi + 0.009), (a1, vv, zi + 0.009), (a1, vv + 0.1, zi + 0.009),
                        (a0, vv + 0.1, zi + 0.009), (0, 0, 1), (238, 238, 234))
        return zp, zi

    # -- things on the platform
    def furniture(self):
        zp = self.zplat
        # the clock on a bracket under the canopy, both faces
        uc, vc, zc = 50.5, -1.6, TOP - 1.65
        self.metal(uc - 0.04, uc + 0.04, vc, 0.0, zc + 0.5, zc + 0.58, DARKSTEEL, mesh=self.d)
        self.d.box("mp_flp_metal", uc - 0.42, uc + 0.42, vc - 0.04, vc + 0.04, zc - 0.42, zc + 0.42, (70, 72, 74))
        self.pic((uc, vc + 0.04), (0, 1), 0.8, zc - 0.4, 0.8, "clock", mat="mp_flp_cut", off=0.005)
        self.pic((uc, vc - 0.04), (0, -1), 0.8, zc - 0.4, 0.8, "clock", mat="mp_flp_cut", off=0.005)
        # name boards hanging under the canopy (both faces) and on the wall
        for uu in (12.0, 34.0, 62.0):
            zb = TOP - 1.45
            self.d.box("mp_flp_metal", uu - 0.82, uu + 0.82, -2.33, -2.27, zb, zb + 0.38, (24, 56, 140))
            self.pic((uu, -2.27), (0, 1), 1.6, zb + 0.01, 0.36, "board", off=0.004)
            self.pic((uu, -2.33), (0, -1), 1.6, zb + 0.01, 0.36, "board", off=0.004)
            for du in (-0.6, 0.6):
                self.d.tube("mp_flp_metal", [W(uu + du, -2.3, zb + 0.38), W(uu + du, -2.3, TOP - 0.68)], 0.015, DARKSTEEL, k=5)
        self.pic((53.5, OLD[2]), (0, -1), 1.6, self.z0 + 3.15, 0.36, "board", off=0.03)
        # ticket machines, timetables, benches
        for uu in (42.2, 57.2):
            self.m.box("mp_flp_metal", uu - 0.38, uu + 0.38, -0.62, -0.05, zp, zp + 1.75, ORANGE)
            self.pic((uu, -0.62), (0, -1), 0.75, zp + 0.02, 1.72, "ticket", off=0.003)
        for uu in (40.6, 49.0, 58.8):
            self.pic((uu, 0.0), (0, -1), 0.8, zp + 1.0, 1.1, "timetable", off=0.04)
        for uu in (8.0, 22.0, 30.0):
            self.bench(uu, -0.5, zp)

    def bench(self, uu, vv, z):
        m = self.m
        for du in (-0.75, 0.75):
            m.box("mp_flp_metal", uu + du - 0.04, uu + du + 0.04, vv - 0.22, vv + 0.22, z, z + 0.45, DARKSTEEL)
        for k in range(3):
            m.box("mp_flp_metal", uu - 0.9, uu + 0.9, vv - 0.22 + 0.15 * k, vv - 0.1 + 0.15 * k, z + 0.43, z + 0.47,
                  (150, 100, 60))
        m.box("mp_flp_metal", uu - 0.9, uu + 0.9, vv + 0.18, vv + 0.22, z + 0.55, z + 0.85, (150, 100, 60))


def materials(rel):
    L = f"/levels/{LEVEL_NAME}/{rel}"
    return [
        bng.material("mp_flp_plaster", color_map=f"{L}/t_flp_plaster.png", roughness=0.85, vert_color=True,
                     ground_type="ASPHALT"),
        bng.material("mp_flp_tiles", color_map=f"{L}/t_flp_tiles.png", roughness=0.8, ground_type="ASPHALT"),
        bng.material("mp_flp_flat", color_map=f"{L}/t_flp_flat.png", roughness=0.9, ground_type="ASPHALT"),
        bng.material("mp_flp_paving", color_map=f"{L}/t_flp_paving.png", roughness=0.85, vert_color=True,
                     ground_type="ASPHALT"),
        bng.material("mp_flp_metal", color_map=f"{L}/t_flp_white.png", roughness=0.5, metallic=0.3, vert_color=True,
                     ground_type="METAL"),
        bng.material("mp_flp_glass", color_map=f"{L}/t_flp_glass.png", roughness=0.05, metallic=0.2, double_sided=False,
                     ground_type="METAL", extra={"translucent": True, "translucentBlendOp": "LerpAlpha",
                                                 "translucentZWrite": False, "castShadows": False}),
        bng.material("mp_flp_atlas", color_map=f"{L}/t_flp_atlas.png", roughness=0.6, ground_type="METAL"),
        bng.material("mp_flp_cut", color_map=f"{L}/t_flp_atlas.png", roughness=0.5, alpha_test=80,
                     ground_type="METAL"),
    ]


# ------------------------------------------------------------------ cutting the old pieces out
CUT_GROUPS = ("buildings", "props/shopfronts")


def cut_rule(c):
    """The survey block (and its details) under the new station."""
    u, v = frame(c)
    z = c[..., 2]
    return (u > BLOCK[0] - 0.9) & (u < BLOCK[1] + 0.9) & (v > BLOCK[2] - 1.0) & (v < BLOCK[3] + 0.9) & (z < 292.0)


def cut_shopfront(c):
    u, v = frame(c)
    return (u > BLOCK[0] - 2.0) & (u < BLOCK[1] + 2.0) & (v > -3.5) & (v < BLOCK[3] + 4.0)


def build(site):
    site.block()
    site.old()
    site.canopy()
    site.platforms()
    site.furniture()


def agno_flp_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    rel = f"art/shapes/{GROUP}"
    shape, dshape = f"{lv}/{rel}/agno_flp.dae", f"{lv}/{rel}/agno_flp_decor.dae"
    if shape in zi.NameToInfo:
        print("agno_flp: the level has the station already, nothing done", flush=True)
        return 0
    new_files, stats = {}, {"removed": {}}
    gone, drop = set(), {}
    centre = O + 33 * T + 6 * N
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
            if not (np.hypot(V[:, 0] - centre[0], V[:, 1] - centre[1]) < 70).any():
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
    print("agno_flp: old pieces removed %s, emptied shapes dropped %s" % (stats["removed"], stats["objects_dropped"]),
          flush=True)
    files, A, means = textures()
    site = Site(Ground(root, lv), A, means)
    build(site)
    stats["floor_street"], stats["floor_platform"] = round(site.zs, 2), round(site.zp, 2)
    tmpd = os.path.join(os.environ.get("TEMP", "/tmp"), f"flp_{os.getpid()}")
    os.makedirs(tmpd, exist_ok=True)
    for fn, im in files.items():
        p = os.path.join(tmpd, fn)
        im.save(p)
        new_files[f"{lv}/{rel}/{fn}"] = open(p, "rb").read()
    origin = np.array([*(O + 33 * T + 6 * N), 275.0])
    items = []
    for mesh, sp, name, col in ((site.m, shape, "agno_flp", True), (site.d, dshape, "agno_flp_decor", False)):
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
    print("agno_flp: %d + %d triangles, written in %.0f s" % (stats["triangles_agno_flp"],
          stats["triangles_agno_flp_decor"], time.time() - t0), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(stats, open(report, "w"), indent=1)
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(agno_flp_step(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None))
