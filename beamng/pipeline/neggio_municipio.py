"""The Municipio of Neggio (Strada Regina 23), modelled by hand (v3.2, 2026-12-18, michi: "1 thread per edificio").

The level had it as a swissBUILDINGS3D box with the generic house facades: a three-storey house with green shutters
and window boxes. No open street photo of the building exists (Mapillary and Panoramax have none within 300 m,
Wikimedia Commons only the church, the fountain and old aerial views: draft release foto-neggio), so the building is
drawn from the SWISSIMAGE orthophoto and the survey (footprint 10.8 x 9.3 m, eaves 9 m over the road, hip roof of
red tiles, the road along its north front, the paved square west and south, the playground east) in the way of
the village's public buildings of the Malcantone:

- plastered walls in a warm ochre over a granite plinth, granite quoins at the corners, a plaster band at every
  floor and a moulded cornice under the eaves;
- three window axes on every side, granite surrounds and sills, louvred wooden shutters folded open beside the
  windows of the upper floors, iron grilles over those of the ground floor;
- the entrance in the middle of the road front: a granite portal, a two-leaf wooden door, two steps, a lamp, the
  word MUNICIPIO carved over it, the coat of arms of Neggio (public domain, Wikimedia Commons) and the plate
  "COMUNE DI NEGGIO" beside it; over the door a small stone balcony with an iron railing, and the flags of Neggio,
  Ticino and Switzerland on poles out of the front;
- the hip roof of coppi (the level's own bld_roof_coppi, so it matches the village) with a 0.6 m overhang, its
  soffit, a chimney.

The old pieces are cut out of the merged building shapes (buildings, relief, details, extras; every geometry, also
lod's far ones) by the triangle centroids inside the footprint grown by CUT_GROW. Two shapes: the building with
collision, the flags, lettering and lamp without.

A finishing step (after negozi_magliaso, before lod); alone: python build_level.py --finish neggio_municipio.
Not idempotent: it refuses a level that has the shape already.
"""
import json, math, os, time, zipfile
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import bng
import optimize_level
import da_renato as dr
from config import LEVEL_NAME

GROUP = "neggio_municipio"
O = np.array([846.40, -496.50])         # the north-west corner of the walls (level coordinates)
T = np.array([0.98262, 0.18563])        # along the road front, towards the east (azimuth 79.3 deg)
N = np.array([-0.18563, 0.98262])       # out of the road front (north)
L, D = 10.79, 9.30                      # the front's length (u), the depth (v from 0 to -D)
ZG_FRONT, ZG_BACK = 388.22, 387.90      # the paving along the front and along the back
ZG_EAST = 388.36                        # the playground side
Z0 = 387.55                             # the walls' foot (under the paving)
EAVE = 397.10                           # the top of the walls
OVER = 0.60                             # the roof's overhang
PITCH = math.radians(27.0)
FLOORS = (388.22, 391.55, 394.40)       # floor levels (ground, first, second)
CUT_GROW = 0.9                          # m round the footprint: the old relief, window boxes, plants
CUT_Z = (384.0, 401.0)
AXES_U = (1.95, 5.40, 8.85)             # window axes along the fronts (u)
AXES_V = (-1.85, -4.65, -7.45)          # along the sides (v)
DATI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "dati")
SERIF = "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"
SANS_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

# colours (sRGB) of the materials
OCHRE = (226, 200, 150)                 # the walls
BAND = (238, 228, 204)                  # floor bands, cornice, window surrounds in plaster
GRANITE = (176, 174, 168)
SHUTTER = (78, 98, 82)
IRON = (40, 42, 44)
WOOD = (110, 70, 42)
PLASTER_MEAN = 226.0                    # the level's t_bld_plaster (mean 227/226/224)
STONE_TEX_MEAN = 190.0                  # da_renato's granite texture

RIGHT = {"+v": (-1.0, 0.0), "-v": (1.0, 0.0), "+u": (0.0, 1.0), "-u": (0.0, -1.0)}   # the viewer's right, from outside
NORM = {"+v": (0, 1, 0), "-v": (0, -1, 0), "+u": (1, 0, 0), "-u": (-1, 0, 0)}


def W(u, v, z):
    u, v, z = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float), np.asarray(z, float))
    xy = O + u[..., None] * T + v[..., None] * N
    return np.concatenate([xy, z[..., None]], -1)


def frame(P):
    d = np.asarray(P)[..., :2] - O
    return d @ T, d @ N


def tint(rgb, mean):
    return tuple(int(min(255, c * 255 / mean)) for c in rgb)


class Mesh(dr.Mesh):
    """da_renato's mesh in this site's frame (right-handed: v is u turned left)."""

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
                Lh = np.hypot(*h)
                h = h / Lh if Lh > 1e-6 else np.array([1.0, 0.0])
                uvs = [((p[0] * h[0] + p[1] * h[1]) / tile, p[2] / tile) for p in (a, b, c, d)]
        self.quad(mat, Fp, n, uvs, col)

    def poly_flat(self, mat, pts, z, up, col, tile=1.0):
        for i in range(1, len(pts) - 1):
            P = [W(p[0], p[1], z) for p in (pts[0], pts[i], pts[i + 1])]
            self.tri(mat, P, (0, 0, 1 if up else -1), [(p[0] / tile, p[1] / tile) for p in (pts[0], pts[i], pts[i + 1])],
                     col)

    def wall(self, mat, a, b, z0, z1, out, col, tile=1.0):
        """A vertical quad from frame point a to b (u, v), facing `out` (frame 2D normal)."""
        self.face(mat, (a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1), (out[0], out[1], 0), col, tile)

    def sign(self, mat, cu, cv, z0, w, h, facing, A, cell, off=0.0, col=(255, 255, 255)):
        """An atlas picture on a vertical quad centred at (cu, cv) facing '+v', '-v', '+u' or '-u'; its right edge
        on the viewer's right."""
        r = np.array(RIGHT[facing])
        nf = NORM[facing]
        c = np.array([cu, cv]) + off * np.array(nf[:2])
        a, b = c - r * w / 2, c + r * w / 2
        self.face(mat, (a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z0 + h), (a[0], a[1], z0 + h), nf, col,
                  uvs=A.uv(cell))


# ------------------------------------------------------------------ textures
def _font(path, px):
    try:
        return ImageFont.truetype(path, px)
    except OSError:
        return ImageFont.load_default()


def textures():
    """{file: PIL image} and the atlas."""
    rng = np.random.default_rng(6991)
    A = dr.Atlas(2048)
    # a window: white casements, three panes each, dark glass with a sky reflection at the top
    im = Image.new("RGBA", (256, 400), (238, 236, 230, 255))
    d = ImageDraw.Draw(im)
    for x0 in (14, 132):
        for k in range(3):
            y0 = 16 + k * 124
            g = Image.linear_gradient("L").resize((104, 112)).point(lambda p: 40 + p // 5)
            pane = Image.merge("RGB", (g, g.point(lambda p: p + 4), g.point(lambda p: p + 10)))
            im.paste(pane, (x0, y0))
            d.line([(x0 + 8, y0 + 100), (x0 + 60, y0 + 10)], fill=(120, 130, 140), width=3)
    d.rectangle([0, 0, 255, 399], outline=(222, 220, 214), width=10)
    d.line([(128, 0), (128, 399)], fill=(226, 224, 218), width=12)
    A.put("window", im)
    # the louvred shutter leaf (one leaf, the vertex colour gives the green)
    im = Image.new("RGBA", (128, 400), (250, 250, 250, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 127, 399], outline=(200, 200, 200), width=10)
    for y in range(16, 390, 14):
        d.rectangle([12, y, 115, y + 5], fill=(170, 170, 170))
    d.rectangle([10, 192, 117, 206], fill=(225, 225, 225))
    A.put("shutter", im)
    # the door: two leaves of panelled dark wood, a fanlight with an iron fan
    im = Image.new("RGBA", (256, 520), (98, 62, 36, 255))
    d = ImageDraw.Draw(im)
    for x0 in (10, 134):
        for y0, y1 in ((140, 300), (316, 500)):
            d.rectangle([x0 + 10, y0, x0 + 102, y1], outline=(70, 42, 24), width=8)
            d.rectangle([x0 + 22, y0 + 12, x0 + 90, y1 - 12], fill=(112, 72, 44))
    d.line([(128, 120), (128, 519)], fill=(60, 36, 20), width=6)
    d.rectangle([0, 0, 255, 118], fill=(48, 52, 56))
    for k in range(7):
        a = math.pi * (k + 1) / 8
        d.line([(128, 118), (128 - 110 * math.cos(a), 118 - 100 * math.sin(a))], fill=(30, 30, 30), width=4)
    d.arc([18, 18, 238, 218], 180, 360, fill=(30, 30, 30), width=5)
    d.rectangle([0, 112, 255, 124], fill=(150, 148, 142))
    d.ellipse([112, 300, 124, 312], fill=(190, 160, 80))
    d.ellipse([132, 300, 144, 312], fill=(190, 160, 80))
    A.put("door", im)
    # MUNICIPIO carved into the granite lintel band (dark letters)
    im = Image.new("RGBA", (1024, 128), (184, 182, 176, 255))
    d = ImageDraw.Draw(im)
    dr._ctext(d, (0, 0, 1024, 128), "MUNICIPIO", _font(SERIF, 96), (52, 52, 54), spacing=26)
    A.put("municipio", im)
    # the plate beside the door
    im = Image.new("RGBA", (400, 260), (190, 160, 90, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([6, 6, 393, 253], outline=(120, 96, 48), width=6)
    dr._ctext(d, (0, 30, 400, 110), "COMUNE", _font(SERIF, 56), (60, 44, 20))
    dr._ctext(d, (0, 110, 400, 190), "DI NEGGIO", _font(SERIF, 56), (60, 44, 20))
    dr._ctext(d, (0, 196, 400, 240), "Cancelleria comunale", _font(SERIF, 26), (60, 44, 20))
    A.put("plate", im)
    # the notice board (albo comunale): a glass case with sheets
    im = Image.new("RGBA", (360, 260), (70, 60, 50, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([12, 12, 347, 247], fill=(214, 212, 204))
    for k in range(6):
        x, y = 24 + (k % 3) * 108, 24 + (k // 3) * 112
        d.rectangle([x, y, x + 96, y + 100], fill=(248, 248, 244))
        for j in range(9):
            d.line([(x + 8, y + 12 + 9 * j), (x + 8 + int(rng.integers(40, 80)), y + 12 + 9 * j)], fill=(120, 120, 120), width=2)
    dr._ctext(d, (0, 226, 360, 256), "ALBO COMUNALE", _font(SANS_B, 18), (240, 240, 236))
    A.put("albo", im)
    # flags: Neggio (the Commons flag, public domain), Ticino (red over blue), Switzerland
    fl = Image.open(os.path.join(DATI, "neggio_bandiera.png")).convert("RGBA").resize((384, 384))
    A.put("flag_neggio", fl)
    A.put("flag_neggio_b", fl.transpose(Image.FLIP_LEFT_RIGHT))
    im = Image.new("RGBA", (384, 384), (218, 30, 40, 255))
    ImageDraw.Draw(im).rectangle([0, 192, 383, 383], fill=(0, 80, 160))
    A.put("flag_ticino", im)
    im = Image.new("RGBA", (384, 384), (218, 30, 40, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([156, 72, 228, 312], fill=(255, 255, 255))
    d.rectangle([72, 156, 312, 228], fill=(255, 255, 255))
    A.put("flag_ch", im)
    # the coat of arms on a light stone tablet
    sh = Image.open(os.path.join(DATI, "neggio_stemma.png")).convert("RGBA").resize((200, 253))
    im = Image.new("RGBA", (256, 300), (200, 198, 190, 255))
    ImageDraw.Draw(im).rectangle([0, 0, 255, 299], outline=(150, 148, 140), width=8)
    im.alpha_composite(sh, (28, 24))
    A.put("stemma", im)
    files = {"t_neggio_atlas.png": A.im.convert("RGB")}
    # granite (da_renato's recipe) and a plain white for the tinted parts
    n = 512

    def noise(scale, amp, seed):
        r = np.random.default_rng(seed)
        g = r.standard_normal((n // scale + 2, n // scale + 2))
        g = Image.fromarray(((g - g.min()) / np.ptp(g) * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC)
        return (np.asarray(g, np.float32) / 255 - 0.5) * 2 * amp

    gr = np.array([196, 191, 183], np.float32) + noise(32, 10, 3)[..., None] + rng.normal(0, 7, (n, n, 1))
    spk = rng.random((n, n))
    gr[spk < 0.05] *= 0.45
    gr[spk > 0.97] = [238, 236, 232]
    files["t_neggio_granite.png"] = Image.fromarray(np.clip(gr, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6))
    files["t_neggio_white.png"] = Image.new("RGB", (8, 8), (255, 255, 255))
    return files, A


# ------------------------------------------------------------------ the building
class Site:
    def __init__(self, A):
        self.A = A
        self.m = Mesh()          # with collision
        self.d = Mesh()          # decor, no collision
        self.P = lambda rgb: tint(rgb, PLASTER_MEAN)
        self.G = tint(GRANITE, STONE_TEX_MEAN)
        self.rng = np.random.default_rng(23)

    # the four faces: name -> (a, b, outward normal (frame 2D), facing, length)
    FACES = {"front": ((0.0, 0.0), (L, 0.0), (0, 1), "+v"),
             "east": ((L, 0.0), (L, -D), (1, 0), "+u"),
             "back": ((L, -D), (0.0, -D), (0, -1), "-v"),
             "west": ((0.0, -D), (0.0, 0.0), (-1, 0), "-u")}

    def walls(self):
        m, P = self.m, self.P
        for name, (a, b, out, _) in self.FACES.items():
            a, b = np.array(a), np.array(b)
            m.wall("bld_plaster", a, b, 389.05, EAVE, out, P(OCHRE), tile=5.0)
            m.wall("mp_neggio_granite", a, b, Z0, 389.05, out, self.G, tile=1.5)
            o = np.array(out, float)
            # granite plinth cap (5 cm out), floor bands (3 cm), the cornice in two steps under the eaves
            for z0, z1, dv, col, mat in ((388.95, 389.10, 0.05, self.G, "mp_neggio_granite"),
                                         (391.45, 391.70, 0.03, P(BAND), "bld_plaster"),
                                         (394.30, 394.52, 0.03, P(BAND), "bld_plaster"),
                                         (396.28, 396.48, 0.06, P(BAND), "bld_plaster"),
                                         (396.48, 396.70, 0.16, P(BAND), "bld_plaster")):
                self._band(mat, a, b, o, z0, z1, dv, col)
        # granite quoins at the four corners: blocks 0.30 / 0.50 long, alternating, 2 cm proud
        for cu, cv, su, sv in ((0, 0, 1, -1), (L, 0, -1, -1), (L, -D, -1, 1), (0, -D, 1, 1)):
            z = 389.10
            k = 0
            while z < 396.2:
                h = min(0.42, 396.25 - z)
                la, lb = (0.50, 0.30) if k % 2 == 0 else (0.30, 0.50)
                u0, u1 = sorted((cu - 0.02 * su, cu + la * su))
                v0, v1 = sorted((cv - 0.02 * sv, cv + lb * sv))
                m.box("mp_neggio_granite", u0, u1, v0, v1, z + 0.01, z + h - 0.01, self.G, tile=1.5,
                      skip=("-z",) if k else ())
                z += h
                k += 1

    def _band(self, mat, a, b, o, z0, z1, dv, col):
        """A horizontal band dv proud of a wall from a to b (it runs on past both ends by dv to close the corners)."""
        t = (b - a) / np.linalg.norm(b - a)
        a2, b2 = a - t * dv + o * dv, b + t * dv + o * dv
        self.m.wall(mat, a2, b2, z0, z1, o, col, tile=5.0)
        for p, q in ((a2, b2),):
            self.m.face(mat, (p[0], p[1], z1), (q[0], q[1], z1), (q[0] - o[0] * dv, q[1] - o[1] * dv, z1),
                        (p[0] - o[0] * dv, p[1] - o[1] * dv, z1), (0, 0, 1), col, tile=5.0)
            self.m.face(mat, (q[0] - o[0] * dv, q[1] - o[1] * dv, z0), (q[0], q[1], z0), (p[0], p[1], z0),
                        (p[0] - o[0] * dv, p[1] - o[1] * dv, z0), (0, 0, -1), col, tile=5.0)

    def roof(self):
        """The hip roof: eaves OVER out, ridge along u; the level's coppi, its uvs as buildings_mesh.roof_uvs."""
        m = self.m
        e0, e1 = -OVER, L + OVER
        f0, f1 = -D - OVER, OVER
        ze = EAVE + 0.08 - OVER * math.tan(PITCH)
        half = (f1 - f0) / 2
        zr = ze + half * math.tan(PITCH)
        vr = (f0 + f1) / 2
        r0, r1 = e0 + half, e1 - half
        E = {"a": (e0, f1), "b": (e1, f1), "c": (e1, f0), "d": (e0, f0)}
        R0, R1 = (r0, vr), (r1, vr)
        planes = [[E["a"], E["b"], R1, R0], [E["c"], E["d"], R0, R1], [E["b"], E["c"], R1], [E["d"], E["a"], R0]]
        tile = 4.0
        for pl in planes:
            pts = [W(p[0], p[1], zr if p in (R0, R1) else ze) for p in pl]
            n = np.cross(pts[1] - pts[0], pts[2] - pts[0])
            if n[2] < 0:
                n = -n
            n /= np.linalg.norm(n)
            down = np.array([n[0], n[1]]) / max(np.hypot(n[0], n[1]), 1e-9)
            along = np.array([-down[1], down[0]])
            uv = [((p[:2] * along).sum() / tile, (p[:2] * down).sum() / max(abs(n[2]), 0.3) / tile) for p in pts]
            for i in range(1, len(pts) - 1):
                self.m.tri("bld_roof_coppi", [pts[0], pts[i], pts[i + 1]], n, [uv[0], uv[i], uv[i + 1]], (255, 255, 255))
        # the edge of the roof (the tiles' thickness, a gutter) and the soffit under the overhang
        ring = [E["a"], E["b"], E["c"], E["d"]]
        for i in range(4):
            p, q = np.array(ring[i]), np.array(ring[(i + 1) % 4])
            e = q - p
            out = np.array([e[1], -e[0]]) / np.linalg.norm(e)
            m.wall("mp_neggio_white", p, q, ze - 0.16, ze + 0.02, out, (150, 120, 96))
            m.tube("mp_neggio_white", [W(p[0] + out[0] * 0.06, p[1] + out[1] * 0.06, ze - 0.08),
                                       W(q[0] + out[0] * 0.06, q[1] + out[1] * 0.06, ze - 0.08)], 0.06, (120, 96, 80), k=6)
        soff = [(e0, f1), (e1, f1), (e1, f0), (e0, f0)]
        m.poly_flat("bld_plaster", soff[::-1], ze - 0.16, False, self.P(BAND), tile=5.0)
        # downpipes at the front corners and the back corners
        # against the wall (8 cm out), with an elbow out to the gutter at the eaves: a pipe standing straight down from
        # the gutter 0.6 m off the wall read as a free pole in the renders
        for u, sv in ((0.22, 1), (L - 0.22, 1), (L - 0.22, -1), (0.22, -1)):
            zb = ZG_FRONT if sv > 0 else ZG_BACK
            v0 = 0.0 if sv > 0 else -D
            w, g = v0 + sv * 0.08, v0 + sv * (OVER - 0.08)
            m.tube("mp_neggio_white", [W(u, w, zb), W(u, w, ze - 0.95), W(u, g, ze - 0.45), W(u, g, ze - 0.12)],
                   0.05, (120, 96, 80), k=6)
        # the chimney
        cu, cv = r1 - 0.6, vr - 1.4
        zc = zr - abs(cv - vr) * math.tan(PITCH) - 0.2
        m.box("bld_plaster", cu - 0.35, cu + 0.35, cv - 0.3, cv + 0.3, zc, zr + 0.9, self.P(OCHRE), tile=5.0)
        m.box("mp_neggio_granite", cu - 0.45, cu + 0.45, cv - 0.4, cv + 0.4, zr + 0.9, zr + 1.0, self.G, tile=1.5)
        m.box("bld_roof_coppi", cu - 0.4, cu + 0.4, cv - 0.35, cv + 0.35, zr + 1.18, zr + 1.24, (255, 255, 255))
        for du in (-0.3, 0.3):
            m.box("mp_neggio_granite", cu + du - 0.06, cu + du + 0.06, cv - 0.06, cv + 0.06, zr + 1.0, zr + 1.18, self.G)
        return zr

    # -- the openings
    def window(self, face, s, z0, h, w=1.05, shutters=True, grille=False):
        """A window on a face at s along it (u on front/back, v on the sides): the atlas window 4 cm proud, a granite
        surround and sill, open shutters or an iron grille."""
        a, b, out, facing = self.FACES[face]
        a, b, o = np.array(a), np.array(b), np.array(out, float)
        t = (b - a) / np.linalg.norm(b - a)
        c = a + t * s
        m, d, G = self.m, self.d, self.G
        cu, cv = c + o * 0.04
        m.sign("mp_neggio_atlas", cu, cv, z0, w, h, facing, self.A, "window")
        # the reveal is drawn by the surround: four granite pieces 12 cm wide, 6 cm proud
        for p0, p1, za, zb in ((-w / 2 - 0.12, -w / 2, z0, z0 + h), (w / 2, w / 2 + 0.12, z0, z0 + h),
                               (-w / 2 - 0.12, w / 2 + 0.12, z0 + h, z0 + h + 0.14)):
            self._block(c, t, o, p0, p1, 0.0, 0.07, za, zb, G)
        self._block(c, t, o, -w / 2 - 0.18, w / 2 + 0.18, 0.0, 0.11, z0 - 0.09, z0, G)       # the sill
        if shutters:
            for side in (-1, 1):
                p = c + t * side * (w / 2 + 0.14)
                q = p + t * side * (w / 2)
                for leaf in ((p, p + (q - p) / 2), (p + (q - p) / 2, q)):
                    e0, e1 = leaf
                    pts = [e0 + o * 0.03, e1 + o * 0.03]
                    mid = (pts[0] + pts[1]) / 2
                    self.m.sign("mp_neggio_atlas", mid[0], mid[1], z0 - 0.02, np.linalg.norm(e1 - e0), h + 0.04,
                                facing, self.A, "shutter", col=tint(SHUTTER, 210))
                    # the leaf's thickness: its outer edge
                    self._block(e1 - t * side * 0.0, t, o, -0.015, 0.015, 0.0, 0.04, z0 - 0.02, z0 + h + 0.02,
                                tint(SHUTTER, 255), mat="mp_neggio_white")
        if grille:
            for k in range(5):
                p = c + t * (-w / 2 + w * (k + 0.5) / 5) + o * 0.09
                m.tube("mp_neggio_white", [W(p[0], p[1], z0 + 0.02), W(p[0], p[1], z0 + h - 0.02)], 0.012, IRON, k=5)
            for zz in (z0 + 0.25, z0 + h - 0.25):
                p, q = c - t * w / 2 + o * 0.09, c + t * w / 2 + o * 0.09
                m.tube("mp_neggio_white", [W(p[0], p[1], zz), W(q[0], q[1], zz)], 0.012, IRON, k=5)

    def _block(self, c, t, o, s0, s1, d0, d1, z0, z1, col, mat="mp_neggio_granite"):
        """A box beside a wall: s along it (from c along t), d out of it (along o)."""
        P = [c + t * s0 + o * d0, c + t * s1 + o * d0, c + t * s1 + o * d1, c + t * s0 + o * d1]
        m = self.m
        # the front, the two ends, the top and the bottom (the back is against the wall)
        self._quad(mat, P[3], P[2], z0, z1, o, col)
        self._quad(mat, P[1], P[2], z0, z1, t, col)
        self._quad(mat, P[3], P[0], z0, z1, -t, col)
        m.face(mat, (*P[0], z1), (*P[1], z1), (*P[2], z1), (*P[3], z1), (0, 0, 1), col, tile=1.5)
        m.face(mat, (*P[3], z0), (*P[2], z0), (*P[1], z0), (*P[0], z0), (0, 0, -1), col, tile=1.5)

    def _quad(self, mat, p, q, z0, z1, out, col):
        self.m.wall(mat, p, q, z0, z1, out, col, tile=1.5)

    def openings(self):
        F1, F2 = FLOORS[1], FLOORS[2]
        for face, axes in (("front", AXES_U), ("back", AXES_U[::-1]), ("east", (1.85, 4.65, 7.45)),
                           ("west", (1.85, 4.65, 7.45))):
            for i, s in enumerate(axes):
                front_mid = face == "front" and i == 1
                if not front_mid and not (face == "back" and i == 1):
                    zgf = (ZG_FRONT if face == "front" else ZG_BACK) + 0.95
                    self.window(face, s, zgf, 1.45, w=0.95, shutters=False, grille=True)
                if not front_mid:
                    self.window(face, s, F1 + 0.85, 1.65)
                self.window(face, s, F2 + 0.80, 1.45)
        # the back door (service) under the middle window of the back
        a, b, out, facing = self.FACES["back"]
        a, b, o = np.array(a), np.array(b), np.array(out, float)
        t = (b - a) / np.linalg.norm(b - a)
        c = a + t * (L - AXES_U[1])
        cu, cv = c + o * 0.04
        self.m.sign("mp_neggio_atlas", cu, cv, ZG_BACK + 0.02, 1.0, 2.2, facing, self.A, "door")
        for p0, p1, za, zb in ((-0.62, -0.5, ZG_BACK, ZG_BACK + 2.24), (0.5, 0.62, ZG_BACK, ZG_BACK + 2.24),
                               (-0.62, 0.62, ZG_BACK + 2.24, ZG_BACK + 2.40)):
            self._block(c, t, o, p0, p1, 0.0, 0.07, za, zb, self.G)

    def entrance(self):
        """The portal, the door, the steps, MUNICIPIO, the arms, the plate, the lamp, the balcony and the flags."""
        m, d, G, A = self.m, self.d, self.G, self.A
        uc = AXES_U[1]
        zb = ZG_FRONT
        c, t, o = np.array([uc, 0.0]), np.array([1.0, 0.0]), np.array([0.0, 1.0])
        # the door 1.5 x 2.6 set 0.25 into a granite portal (the reveal faces), two steps out on the paving
        w, h = 1.50, 2.65
        z0 = zb + 0.30
        m.sign("mp_neggio_atlas", uc, 0.02, z0, w, h, "+v", A, "door")
        for s0, s1 in ((-w / 2 - 0.30, -w / 2), (w / 2, w / 2 + 0.30)):
            self._block(c, t, o, s0, s1, 0.0, 0.10, z0 - 0.02, z0 + h + 0.02, G)
        self._block(c, t, o, -w / 2 - 0.36, w / 2 + 0.36, 0.0, 0.14, z0 + h, z0 + h + 0.42, G)    # the lintel
        d.sign("mp_neggio_atlas", uc, 0.0, z0 + h + 0.06, 1.95, 0.30, "+v", A, "municipio", off=0.145)
        for k, (z, dv, wd) in enumerate(((zb, 0.70, 2.6), (zb + 0.15, 0.40, 2.3))):
            m.box("mp_neggio_granite", uc - wd / 2, uc + wd / 2, 0.0, dv, z, z + 0.15, G, tile=1.5)
        # the coat of arms over the lintel, the plate and the notice board beside the door
        d.sign("mp_neggio_atlas", uc, 0.0, z0 + h + 0.55, 0.62, 0.73, "+v", A, "stemma", off=0.03)
        d.sign("mp_neggio_atlas", uc + 1.55, 0.0, zb + 1.45, 0.50, 0.33, "+v", A, "plate", off=0.03)
        m.box("mp_neggio_white", uc - 2.45, uc - 1.35, 0.0, 0.06, zb + 1.10, zb + 1.90, (70, 60, 50))
        d.sign("mp_neggio_atlas", uc - 1.90, 0.0, zb + 1.12, 1.06, 0.76, "+v", A, "albo", off=0.062)
        # the lamp on an iron arm over the door's right
        lu = uc + 1.05
        lz = z0 + h + 0.15
        d.tube("mp_neggio_white", [W(lu, 0.0, lz), W(lu, 0.45, lz)], 0.015, IRON, k=5)
        d.box("mp_neggio_glass", lu - 0.12, lu + 0.12, 0.33, 0.57, lz - 0.38, lz - 0.05, (255, 255, 255))
        d.box("mp_neggio_white", lu - 0.15, lu + 0.15, 0.30, 0.60, lz - 0.05, lz + 0.02, IRON)
        # the balcony over the door: a granite slab on two corbels, an iron railing
        zs = FLOORS[1] + 0.02
        m.box("mp_neggio_granite", uc - 1.3, uc + 1.3, 0.0, 0.85, zs - 0.16, zs, G, tile=1.5)
        for du in (-1.0, 1.0):
            m.box("mp_neggio_granite", uc + du - 0.10, uc + du + 0.10, 0.0, 0.55, zs - 0.50, zs - 0.16, G, tile=1.5)
        rail = [(uc - 1.25, 0.04), (uc - 1.25, 0.80), (uc + 1.25, 0.80), (uc + 1.25, 0.04)]
        for p, q in zip(rail[:-1], rail[1:]):
            m.tube("mp_neggio_white", [W(p[0], p[1], zs + 1.0), W(q[0], q[1], zs + 1.0)], 0.022, IRON, k=6)
            m.tube("mp_neggio_white", [W(p[0], p[1], zs + 0.12), W(q[0], q[1], zs + 0.12)], 0.015, IRON, k=5)
            Lr = math.hypot(q[0] - p[0], q[1] - p[1])
            for k in range(int(Lr / 0.12) + 1):
                f = k / max(int(Lr / 0.12), 1)
                x, y = p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f
                d.tube("mp_neggio_white", [W(x, y, zs + 0.12), W(x, y, zs + 1.0)], 0.008, IRON, k=4)
        # the French window onto the balcony
        m.sign("mp_neggio_atlas", uc, 0.04, zs + 0.05, 1.2, 2.35, "+v", A, "window")
        for p0, p1, za, zb2 in ((-0.72, -0.6, zs, zs + 2.42), (0.6, 0.72, zs, zs + 2.42), (-0.72, 0.72, zs + 2.4, zs + 2.56)):
            self._block(c, t, o, p0, p1, 0.0, 0.07, za, zb2, G)
        # three flags on poles out of the front between the first floor windows: Neggio, Ticino, Switzerland
        for uf, cell in ((uc - 1.75, "flag_ticino"), (uc + 1.75, "flag_ch")):
            self.flag(uf, zs + 1.6, cell)
        self.flag(uc, zs + 2.95, "flag_neggio", short=True)

    def flag(self, u, z, cell, short=False):
        """A pole out of the front at 40 degrees, the flag hanging from it (both faces printed)."""
        Lp = 1.4 if short else 2.0
        a = math.radians(40)
        p0 = W(u, 0.05, z)
        p1 = W(u, 0.05 + Lp * math.cos(a), z + Lp * math.sin(a))
        self.d.tube("mp_neggio_white", [p0, p1], 0.02, (230, 230, 226), k=6)
        self.d.box("mp_neggio_white", u - 0.06, u + 0.06, 0.0, 0.08, z - 0.08, z + 0.08, IRON)
        # the cloth hangs from the outer 60 % of the pole: a quad in the u = const plane, both sides
        s0 = 0.4
        q0 = (0.05 + Lp * s0 * math.cos(a), z + Lp * s0 * math.sin(a))
        q1 = (0.05 + Lp * math.cos(a), z + Lp * math.sin(a))
        hgt = (q1[0] - q0[0]) * 1.0 + 0.05
        top0, top1 = q0[1] - 0.04, q1[1] - 0.04
        uv = self.A.uv(cell)
        for side, uvs in ((1, uv), (-1, [uv[1], uv[0], uv[3], uv[2]])):
            uu = u + 0.004 * side
            P = [W(uu, q0[0], top0 - hgt), W(uu, q1[0], top0 - hgt), W(uu, q1[0], top0), W(uu, q0[0], top0)]
            n = np.array([side * T[0], side * T[1], 0.0])
            if side < 0:
                P = [P[1], P[0], P[3], P[2]]
            self.d.quad("mp_neggio_cloth", P, n, uvs, (255, 255, 255))

    def ground(self):
        """A wooden bench against the east wall, by the playground (its paving is at ZG_EAST)."""
        m = self.m
        ub = L + 0.45
        for vb in (-2.9, -4.4):
            m.box("mp_neggio_white", ub - 0.2, ub + 0.2, vb - 0.04, vb + 0.04, ZG_EAST - 0.05, ZG_EAST + 0.42, IRON)
        m.box("mp_neggio_white", ub - 0.22, ub + 0.22, -4.6, -2.7, ZG_EAST + 0.42, ZG_EAST + 0.47, WOOD)


def materials(rel):
    Lp = f"/levels/{LEVEL_NAME}/{rel}"
    return [
        bng.material("mp_neggio_granite", color_map=f"{Lp}/t_neggio_granite.png", roughness=0.6, vert_color=True,
                     ground_type="ROCK"),
        bng.material("mp_neggio_white", color_map=f"{Lp}/t_neggio_white.png", roughness=0.5, metallic=0.3,
                     vert_color=True, ground_type="METAL"),
        bng.material("mp_neggio_atlas", color_map=f"{Lp}/t_neggio_atlas.png", roughness=0.6, vert_color=True,
                     ground_type="WOOD"),
        bng.material("mp_neggio_cloth", color_map=f"{Lp}/t_neggio_atlas.png", roughness=0.85, double_sided=True,
                     ground_type="METAL"),
        bng.material("mp_neggio_glass", color_map=f"{Lp}/t_neggio_white.png", roughness=0.1, metallic=0.2,
                     vert_color=True, ground_type="METAL", extra={"emissive": [True, False, False, False]}),
    ]


# ------------------------------------------------------------------ cutting the old pieces out
CUT_GROUPS = ("buildings", "buildings/relief", "buildings/details", "buildings/extras", "props/shopfronts")


def cut_rule(c):
    u, v = frame(c)
    z = c[..., 2]
    g = CUT_GROW
    return (u > -g) & (u < L + g) & (v > -D - g) & (v < g) & (z > CUT_Z[0]) & (z < CUT_Z[1])


def neggio_municipio_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    rel = f"art/shapes/{GROUP}"
    shape, dshape = f"{lv}/{rel}/municipio.dae", f"{lv}/{rel}/municipio_decor.dae"
    if shape in zi.NameToInfo:
        print("neggio_municipio: the level has the building already, nothing done", flush=True)
        return 0
    new_files, stats = {}, {"removed": {}}
    gone, drop = set(), {}
    centre = W(L / 2, -D / 2, 0)[:2]
    for f in zi.namelist():
        if not f.endswith("items.level.json") or not any(f"/MissionGroup/{g}/items" in f for g in CUT_GROUPS):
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
            if not (np.hypot(V[:, 0] - centre[0], V[:, 1] - centre[1]) < 20).any():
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
    print("neggio_municipio: old pieces removed %s, emptied shapes dropped %s" % (stats["removed"], stats["objects_dropped"]),
          flush=True)
    files, A = textures()
    site = Site(A)
    site.walls()
    stats["ridge_z"] = round(site.roof(), 2)
    site.openings()
    site.entrance()
    site.ground()
    tmpd = os.path.join(os.environ.get("TEMP", "/tmp"), f"neggio_{os.getpid()}")
    os.makedirs(tmpd, exist_ok=True)
    for fn, im in files.items():
        p = os.path.join(tmpd, fn)
        im.save(p)
        new_files[f"{lv}/{rel}/{fn}"] = open(p, "rb").read()
    origin = np.array([*W(L / 2, -D / 2, 0)[:2], 385.0])
    items = []
    for mesh, sp, name, col in ((site.m, shape, "municipio", True), (site.d, dshape, "municipio_decor", False)):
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
    print("neggio_municipio: %d + %d triangles, written in %.0f s" % (stats["triangles_municipio"],
          stats["triangles_municipio_decor"], time.time() - t0), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(stats, open(report, "w"), indent=1)
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(neggio_municipio_step(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None))
