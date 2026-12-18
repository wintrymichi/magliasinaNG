"""The Raiffeisen bank on Piazza Natale Vicari at Agno (by the Municipio), modelled by hand from the open street
photos (v3.2, 2026-12-18, michi: one hand-modelled building per thread; the Municipio itself was left as it is, no
open photo shows it through the cedars of its park).

The level had it as a swissBUILDINGS3D box with the generic house facades: a three-storey plastered house with
shuttered windows and shopfronts' sign. The photos (Mapillary 2016-2021 along the Strada Regina and across the
square, CC BY-SA 4.0, draft release foto-agno; SWISSIMAGE for the roof) show a white rendered office block of the
1980s:

- three floors, each a little wider than the one under it, with thin white ledges at the floor lines (the "stacked
  trays" seen from the east);
- the top floor a ribbon of dark-framed windows all round under a plain parapet;
- at the south corner, on the road, the ground floor is cut back under the floors above: a glazed entrance under a
  soffit with downlights, the red lettering on the band over it and round the corner;
- on the south-west side over the entrance a glazed loggia with a black railing; few windows on the other faces;
- a white pylon with the red lettering down it at the road, a plant room and units on the gravel roof.

The sign uses the level's look-alike name (shopfronts.BRANDS: "RAIFFBEISEN"), as every other shop of the map.

Everything is placed by hand in a frame on the survey footprint: u along the road front (south-east face, azimuth
55.7 deg) from its south corner O, v across it towards the road (the front faces +v), z up. The old pieces are cut
out of the merged shapes (buildings and their details/relief/extras, shopfronts) by triangle centroid, on every
geometry of a DAE. shopfronts.py leaves the OSM place out (shopfronts.HANDMADE). Two shapes: the building and the
pylon with collision, the letters, lights and roof units without (decor, collisionType None).

A finishing step (after negozi_magliaso, before radars); alone: python build_level.py --finish raiffeisen_agno. Not
idempotent: it refuses a level that has the shape already.
"""
import json, math, os, time, zipfile
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import bng
import optimize_level
import da_renato as dr
from config import LEVEL_NAME

GROUP = "raiffeisen_agno"
OSM_ID = "n9105793496"                               # the bank's point in OSM
O = np.array([2375.60, 674.74])                      # south corner of the survey footprint
T = np.array([0.82584, 0.56391])                     # along the road front (south-east face), towards the north-east
N = np.array([T[1], -T[0]])                          # across it, towards the road (south-east)
L_U, L_V = 15.73, 21.07                              # the footprint: u 0..L_U, v -L_V..0

G = 278.55                                           # the square in front of the entrance
Z1, Z2 = G + 3.70, G + 6.90                          # floor lines (ledges)
ROOF = 288.30                                        # roof surface; the parapet to ROOF + 0.30
INSET = (0.55, 0.28, 0.0)                            # each floor's walls in from the footprint (the stacked trays)
REC_U, REC_V = 8.6, 3.4                              # the middle floor's block at the south corner; the set-back

WHITE = (240, 240, 235)
LEDGE = (246, 246, 242)
FRAME = (62, 64, 68)
ALU = (150, 152, 156)
RED = (226, 0, 26)
CONCRETE = (186, 184, 178)
INTER_B = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
INTER_BL = "/usr/share/fonts/opentype/inter/Inter-Black.otf"
NAME = "RAIFFBEISEN"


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
                self.tri(mat, [W(p[0], p[1], z) for p in q], (0, 0, 1 if up else -1),
                         [(p[0] / tile, p[1] / tile) for p in q], col)

    def wall(self, mat, a, b, z0, z1, out, col, tile=1.0):
        self.face(mat, (a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1), (out[0], out[1], 0), col, tile)

    def sign(self, mat, cu, cv, z0, w, h, facing, A, cell, off=0.0, col=(255, 255, 255)):
        r = np.array(RIGHT[facing])
        nf = NORM[facing]
        c = np.array([cu, cv]) + off * np.array(nf[:2])
        a, b = c - r * w / 2, c + r * w / 2
        self.face(mat, (a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z0 + h), (a[0], a[1], z0 + h), nf, col,
                  uvs=A.uv(cell))

    def ring(self, mat, poly, z0, z1, col, tile=2.0, mats=None):
        """Walls of a counter-clockwise ring of frame points from z0 to z1, facing out; mats: material per edge."""
        P = np.asarray(poly, float)
        for i in range(len(P)):
            a, b = P[i], P[(i + 1) % len(P)]
            e = (b - a) / np.linalg.norm(b - a)
            out = np.array([e[1], -e[0]])
            mm, cc = (mats[i] if mats else (mat, col))
            self.wall(mm, a, b, z0, z1, out, cc, tile)


def rect(s, extra=0.0):
    """The footprint ring (counter-clockwise in the frame) moved in by s."""
    s = s - extra
    return [(s, -L_V + s), (L_U - s, -L_V + s), (L_U - s, -s), (s, -s)]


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
def _logo(px, col=RED):
    """The look-alike mark: one white roof gable over a short bar in a red square. The crossed gable boards of the first
    version read as the real mark in the game (joint test 2026-12-18)."""
    im = Image.new("RGBA", (px, px), col + (255,))
    d = ImageDraw.Draw(im)
    w = max(2, px // 9)
    d.line([(px * 0.18, px * 0.58), (px * 0.5, px * 0.24), (px * 0.82, px * 0.58)], fill=(255, 255, 255), width=w,
           joint="curve")
    d.rectangle([px * 0.3, px * 0.7, px * 0.7, px * 0.7 + w], fill=(255, 255, 255))
    return im


def textures():
    A = dr.Atlas(2048)
    F = dr._font
    # the letters on the band over the entrance (red on alpha), the mark beside them
    im = Image.new("RGBA", (1700, 240), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    im.alpha_composite(_logo(200), (10, 20))
    dr._ctext(d, (230, 0, 1700, 240), NAME, F(INTER_BL, 170), RED + (255,), spacing=6)
    A.put("letters", im)
    # the pylon: white, the mark on top, the name down it
    im = Image.new("RGBA", (300, 1400), (250, 250, 248, 255))
    im.alpha_composite(_logo(220), (40, 40))
    t = Image.new("RGBA", (1080, 300), (0, 0, 0, 0))
    dr._ctext(ImageDraw.Draw(t), (0, 0, 1080, 300), NAME, F(INTER_BL, 150), RED + (255,), spacing=4)
    im.alpha_composite(t.rotate(90, expand=True), (0, 300))
    A.put("pylon", im)
    # the hall behind the entrance glass: counters, lights, a cash machine wall
    im = Image.new("RGBA", (512, 320), (210, 206, 196, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 511, 34], fill=(246, 244, 236))
    for i in range(6):
        d.ellipse([30 + 80 * i, 8, 60 + 80 * i, 26], fill=(255, 252, 230))
    d.rectangle([20, 190, 300, 260], fill=(150, 120, 90))
    d.rectangle([20, 180, 300, 192], fill=(236, 236, 232))
    d.rectangle([360, 90, 470, 300], fill=(90, 92, 96))
    for k in range(2):
        d.rectangle([372 + 50 * k, 120, 410 + 50 * k, 160], fill=(40, 110, 170))
        d.rectangle([372 + 50 * k, 180, 410 + 50 * k, 200], fill=(30, 30, 32))
    d.rectangle([360, 70, 470, 90], fill=RED)
    d.rectangle([0, 300, 511, 319], fill=(120, 118, 112))
    A.put("hall", im.filter(ImageFilter.GaussianBlur(1.0)))
    # offices behind the ribbon windows: blinds half down, ceiling lights
    im = Image.new("RGBA", (512, 160), (60, 66, 72, 255))
    d = ImageDraw.Draw(im)
    rng = np.random.default_rng(7)
    for i in range(8):
        x0 = 64 * i
        h = int(rng.choice([34, 40, 46, 40]))
        d.rectangle([x0 + 2, 0, x0 + 61, h], fill=(196, 196, 190))
        for y in range(4, h, 6):
            d.line([(x0 + 2, y), (x0 + 61, y)], fill=(170, 170, 164))
    A.put("office", im.filter(ImageFilter.GaussianBlur(0.8)))
    files = {"t_raiff_atlas.png": A.im}

    n = 512
    rng = np.random.default_rng(55)

    def noise(scale, amp, seed):
        r = np.random.default_rng(seed)
        g = r.standard_normal((n // scale + 2, n // scale + 2))
        im = Image.fromarray(((g - g.min()) / np.ptp(g) * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC)
        return (np.asarray(im, np.float32) / 255 - 0.5) * 2 * amp

    # smooth white render, 2 m per tile: fine grain, faint cloudy patches
    pl = 236 + noise(48, 3, 1) + noise(8, 2, 2) + rng.normal(0, 2.5, (n, n))
    files["t_raiff_render.png"] = Image.fromarray(np.clip(np.repeat(pl[..., None], 3, -1), 0, 255).astype(np.uint8))
    files["t_raiff_roof.png"] = dr.gravel_roof(1024, seed=33)
    files["t_raiff_white.png"] = Image.new("RGB", (8, 8), (255, 255, 255))
    gl = np.zeros((64, 64, 3), np.float32) + [40, 46, 52]
    gl += np.linspace(18, -6, 64)[:, None, None]
    files["t_raiff_glass.png"] = Image.fromarray(np.clip(gl, 0, 255).astype(np.uint8))
    means = {"render": float(np.asarray(files["t_raiff_render.png"].convert("L"), np.float32).mean())}
    return files, A, means


# ------------------------------------------------------------------ the building
class Bank:
    def __init__(self, ground, A, means):
        self.g = ground
        self.A = A
        self.m = Mesh()          # with collision
        self.d = Mesh()          # decor, no collision
        self.R = lambda rgb: dr.tint(rgb, means["render"])

    def glazing(self, a, b, z0, z1, out, cell=None, mull=1.5, transom=None, frame=FRAME, mesh=None):
        """Windows from frame point a to b on a facade facing out (a, b along it as seen from outside, left to right):
        the view inside (atlas) or dark glass 3 cm proud, frames every `mull` m, a frame round it."""
        m = mesh or self.m
        a, b = np.asarray(a, float), np.asarray(b, float)
        out = np.asarray(out, float)
        L = np.linalg.norm(b - a)
        t = (b - a) / L
        k = max(1, int(round(L / mull)))
        facing = {(0, 1): "+v", (0, -1): "-v", (1, 0): "+u", (-1, 0): "-u"}[tuple(int(round(x)) for x in out)]
        for i in range(k):
            p, q = a + t * L * i / k, a + t * L * (i + 1) / k
            c = (p + q) / 2 + out * 0.03
            if cell:
                m.sign("mp_raiff_atlas", c[0], c[1], z0, L / k, z1 - z0, facing, self.A, cell)
            else:
                m.wall("mp_raiff_glass", p + out * 0.03, q + out * 0.03, z0, z1, out, (255, 255, 255))
        fo = out * 0.07
        for i in range(k + 1):
            p = a + t * L * i / k
            self._bar(p - t * 0.035, p + t * 0.035, fo, z0 - 0.04, z1 + 0.04, frame, m)
        for z in ([z0 - 0.07, z1] + ([transom] if transom else [])):
            self._bar(a, b, fo, z, z + 0.07, frame, m)

    def _bar(self, pa, pb, fo, z0, z1, col, m):
        q = [pa, pb, pb + fo, pa + fo]
        u0, u1 = min(p[0] for p in q), max(p[0] for p in q)
        v0, v1 = min(p[1] for p in q), max(p[1] for p in q)
        m.box("mp_raiff_metal", u0, u1, v0, v1, z0, z1, col)

    def ledge(self, s, z, t=0.2):
        """A thin white slab round the building at a floor line, its outer edge s in from the footprint."""
        P = rect(s)
        self.m.ring("mp_raiff_render", P, z - t, z, self.R(LEDGE), tile=2.0)
        self.m.poly_flat("mp_raiff_render", P, z, True, self.R(LEDGE), tile=2.0)
        self.m.poly_flat("mp_raiff_render", P[::-1], z - t, False, self.R((226, 226, 220)), tile=2.0)

    def strip(self, mat, outer, inner, z, col, tile=2.0):
        """A flat ring between two rings of the same corner count (coping tops, ledges seen from above)."""
        for i in range(len(outer)):
            j = (i + 1) % len(outer)
            q = [outer[i], outer[j], inner[j], inner[i]]
            self.m.tri(mat, [W(p[0], p[1], z) for p in (q[0], q[1], q[2])], (0, 0, 1), [(p[0] / tile, p[1] / tile) for p in q[:3]], col)
            self.m.tri(mat, [W(p[0], p[1], z) for p in (q[0], q[2], q[3])], (0, 0, 1),
                       [(p[0] / tile, p[1] / tile) for p in (q[0], q[2], q[3])], col)

    def soffit(self, u0, u1, v0, v1, z, lights=True):
        R = self.R
        self.m.poly_flat("mp_raiff_render", [(u0, v0), (u1, v0), (u1, v1), (u0, v1)][::-1], z, False, R((212, 212, 208)), tile=2.0)
        if lights:
            for uu in np.arange(u0 + 1.0, u1 - 0.5, 1.6):
                for vv in np.arange(v0 + 0.9, v1 - 0.5, 1.4):
                    self.d.poly_flat("mp_raiff_metal", [(uu - 0.12, vv - 0.12), (uu + 0.12, vv - 0.12), (uu + 0.12, vv + 0.12),
                                                       (uu - 0.12, vv + 0.12)][::-1], z - 0.01, False, (255, 252, 232))

    def build(self):
        """Ground floor set back REC_V from the road front all along, the entrance glazed under the middle floor's
        block at the south corner (u < REC_U), which comes out to the front with the lettering on its front and on its
        north-east end; beyond it the middle floor stays set back and the top floor runs out over it (the steps seen
        from the east); the top floor, a ribbon of windows all round, has the whole footprint."""
        m, d, A, R = self.m, self.d, self.A, self.R
        foot = min(self.g(u, v) for u in (0, L_U) for v in (0, -L_V)) - 0.6
        s0, s1, s2 = INSET
        wh = R(WHITE)
        fv = -REC_V                                     # the set-back front line
        # ---- ground floor
        P0 = [(s0, -L_V + s0), (L_U - s0, -L_V + s0), (L_U - s0, fv - s0), (REC_U, fv - s0), (s0, fv - s0)]
        m.ring("mp_raiff_render", [P0[0], P0[1], P0[2], P0[4]], foot, Z1 - 0.2, wh)
        self.glazing((s0, fv - s0), (REC_U, fv - s0), G + 0.02, Z1 - 0.45, (0, 1), cell="hall", mull=1.45, transom=G + 2.45,
                     frame=ALU)
        m.wall("mp_raiff_render", (s0, fv - s0), (REC_U, fv - s0), Z1 - 0.45, Z1 - 0.2, (0, 1), wh)
        for uu in (3.6, 4.85):
            self._bar(np.array([uu, fv - s0]), np.array([uu + 0.05, fv - s0]), np.array([0, 0.16]), G + 0.9, G + 1.05, ALU, m)
        self.soffit(0.0, REC_U, fv - s0, 0.0, Z1 - 0.2)
        self.glazing((REC_U + 1.6, fv - s0), (L_U - 1.2, fv - s0), G + 0.9, G + 2.5, (0, 1), mull=1.15)
        self.glazing((L_U - s0, -15.8), (L_U - s0, -12.2), G + 0.6, G + 2.3, (1, 0), mull=1.2)
        self.glazing((L_U - s0, -9.4), (L_U - s0, -6.0), G + 0.6, G + 2.3, (1, 0), mull=1.2)
        self.glazing((s0, -9.0), (s0, -15.0), G + 0.4, G + 2.5, (-1, 0), cell="hall", mull=1.5)
        self.glazing((12.0, -L_V + s0), (4.0, -L_V + s0), G - 0.3, G + 1.6, (0, -1), mull=1.6)
        self.glazing((2.6, -L_V + s0), (1.2, -L_V + s0), G - 0.7, G + 1.6, (0, -1), mull=1.4)     # the back door
        for a, b, o in (((s0, -L_V + s0), (L_U - s0, -L_V + s0), (0, -1)), ((L_U - s0, -L_V + s0), (L_U - s0, fv - s0), (1, 0)),
                        ((REC_U, fv - s0), (L_U - s0, fv - s0), (0, 1)), ((s0, fv - s0), (s0, -L_V + s0), (-1, 0))):
            oo = np.array(o) * 0.02
            m.wall("mp_raiff_metal", np.array(a) + oo, np.array(b) + oo, foot, G + 0.12, o, (150, 150, 146))
        # ledge at the first floor line, round the set-back part
        L1 = [(s1 - 0.14, -L_V + s1 - 0.14), (L_U - s1 + 0.14, -L_V + s1 - 0.14), (L_U - s1 + 0.14, fv - s1 + 0.14),
              (s1 - 0.14, fv - s1 + 0.14)]
        m.ring("mp_raiff_render", L1, Z1 - 0.2, Z1, R(LEDGE))
        m.poly_flat("mp_raiff_render", L1, Z1, True, R(LEDGE))
        m.poly_flat("mp_raiff_render", L1[::-1], Z1 - 0.2, False, R((226, 226, 220)))
        # ---- middle floor: an L, the block at the south corner out to the road front
        P1 = [(s1, -L_V + s1), (L_U - s1, -L_V + s1), (L_U - s1, fv - s1), (REC_U, fv - s1), (REC_U, -s1), (s1, -s1)]
        m.ring("mp_raiff_render", P1, Z1, Z2 - 0.2, wh)
        m.poly_flat("mp_raiff_render", [(s1, fv - s1), (REC_U, fv - s1), (REC_U, -s1), (s1, -s1)][::-1], Z1, False, wh)
        hl = 240 / 1700
        d.sign("mp_raiff_cut", REC_U / 2, -s1, Z1 + 1.15, 7.4, 7.4 * hl, "+v", A, "letters", off=0.03)
        d.sign("mp_raiff_cut", REC_U, (fv - s1 - s1) / 2, Z1 + 1.15, REC_V - 0.4, (REC_V - 0.4) * hl, "+u", A, "letters", off=0.03)
        # the loggia on the south-west face: glass behind a black railing
        self.glazing((s1, -4.6), (s1, -10.4), Z1 + 0.05, Z2 - 0.55, (-1, 0), cell="office", mull=1.45)
        for k in np.linspace(-4.6, -10.4, 24):
            m.box("mp_raiff_metal", s1 - 0.42, s1 - 0.38, k - 0.015, k + 0.015, Z1, Z1 + 1.0, (30, 30, 32))
        m.box("mp_raiff_metal", s1 - 0.45, s1 - 0.35, -10.45, -4.55, Z1 + 1.0, Z1 + 1.05, (30, 30, 32))
        m.poly_flat("mp_raiff_render", [(s1 - 0.5, -10.5), (s1, -10.5), (s1, -4.5), (s1 - 0.5, -4.5)], Z1 + 0.01, True, R(LEDGE))
        self.glazing((REC_U + 1.4, fv - s1), (L_U - 1.0, fv - s1), Z1 + 0.85, Z2 - 0.75, (0, 1), cell="office", mull=1.2)
        self.glazing((L_U - s1, -19.0), (L_U - s1, -16.4), Z1 + 0.85, Z2 - 0.75, (1, 0), cell="office", mull=1.3)
        self.glazing((L_U - s1, -10.4), (L_U - s1, -5.6), Z1 + 0.85, Z2 - 0.75, (1, 0), cell="office", mull=1.2)
        self.glazing((13.5, -L_V + s1), (2.5, -L_V + s1), Z1 + 0.85, Z2 - 0.75, (0, -1), cell="office", mull=1.4)
        self.glazing((s1, -14.0), (s1, -19.0), Z1 + 0.85, Z2 - 0.75, (-1, 0), cell="office", mull=1.25)
        # the top floor's underside where it runs out over the set-back middle floor; ledge round the rest
        self.soffit(REC_U, L_U, fv - s1, 0.0, Z2 - 0.2, lights=False)
        L2 = [(-0.14, -L_V - 0.14), (L_U + 0.14, -L_V - 0.14), (L_U + 0.14, 0.14), (-0.14, 0.14)]
        m.ring("mp_raiff_render", L2, Z2 - 0.2, Z2, R(LEDGE))
        self.strip("mp_raiff_render", L2, rect(0.0), Z2, R(LEDGE))
        m.poly_flat("mp_raiff_render", [(-0.14, -L_V - 0.14), (s1, -L_V + s1), (s1, -s1), (-0.14, 0.14)][::-1], Z2 - 0.2, False,
                    R((226, 226, 220)))
        m.poly_flat("mp_raiff_render", [(L_U - s1, -L_V + s1), (L_U + 0.14, -L_V - 0.14), (L_U + 0.14, fv - s1),
                                        (L_U - s1, fv - s1)][::-1], Z2 - 0.2, False, R((226, 226, 220)))
        m.poly_flat("mp_raiff_render", [(-0.14, -L_V - 0.14), (L_U + 0.14, -L_V - 0.14), (L_U - s1, -L_V + s1), (s1, -L_V + s1)][::-1],
                    Z2 - 0.2, False, R((226, 226, 220)))
        # ---- top floor: the ribbon of windows all round, the parapet over it
        zr0, zr1 = Z2 + 0.45, ROOF - 0.62
        m.ring("mp_raiff_render", rect(0.0), Z2, ROOF + 0.3, wh)
        for a, b, o in (((0.35, 0.0), (L_U - 0.35, 0.0), (0, 1)), ((L_U, -0.35), (L_U, -L_V + 0.35), (1, 0)),
                        ((L_U - 0.35, -L_V), (0.35, -L_V), (0, -1)), ((0.0, -L_V + 0.35), (0.0, -0.35), (-1, 0))):
            self.glazing(a, b, zr0, zr1, o, cell="office", mull=1.5)
        # the coping, the parapet's inside, the gravel roof, the plant room and units
        m.ring("mp_raiff_metal", rect(-0.06), ROOF + 0.3, ROOF + 0.38, (206, 208, 208))
        self.strip("mp_raiff_metal", rect(-0.06), rect(0.3), ROOF + 0.38, (206, 208, 208))
        m.ring("mp_raiff_render", rect(0.3)[::-1], ROOF, ROOF + 0.38, wh)
        m.poly_flat("mp_raiff_roof", rect(0.3), ROOF, True, (255, 255, 255), tile=4.0)
        pr = [(4.0, -15.5), (10.5, -15.5), (10.5, -10.5), (4.0, -10.5)]
        m.ring("mp_raiff_render", pr, ROOF - 0.1, ROOF + 2.3, R((220, 220, 214)))
        m.poly_flat("mp_raiff_metal", pr, ROOF + 2.3, True, (150, 152, 152))
        m.box("mp_raiff_metal", 6.6, 7.9, -10.52, -10.46, ROOF, ROOF + 2.05, (110, 112, 114), skip=("-z",))
        for uu, vv, w, dd, h in ((3.0, -5.0, 1.6, 1.2, 1.0), (5.0, -5.0, 1.6, 1.2, 1.0), (12.4, -6.5, 1.2, 2.2, 0.9),
                                 (12.6, -17.6, 1.0, 1.0, 0.7)):
            d.box("mp_raiff_metal", uu - w / 2, uu + w / 2, vv - dd / 2, vv + dd / 2, ROOF, ROOF + h, (226, 226, 222), skip=("-z",))
            d.box("mp_raiff_metal", uu - w / 2 + 0.1, uu + w / 2 - 0.1, vv - dd / 2 + 0.1, vv + dd / 2 - 0.1, ROOF + h,
                  ROOF + h + 0.05, (90, 92, 94), skip=("-z",))
        return foot

    def pylon(self, u=7.2, v=3.4):
        """The white pylon at the square's road edge, its broad faces along the road (read from either way)."""
        m, d, A = self.m, self.d, self.A
        z = self.g(u, v)
        w, t, h = 0.9, 0.32, 4.2
        m.box("mp_raiff_render", u - t / 2, u + t / 2, v - w / 2, v + w / 2, z - 0.4, z + h, self.R((248, 248, 246)),
              skip=("-z",))
        ph = (w - 0.04) * 1400 / 300
        for f in ("+u", "-u"):
            d.sign("mp_raiff_atlas", u, v, z + h - ph - 0.05, w - 0.04, ph, f, A, "pylon", off=t / 2 + 0.01)
        return z


def materials(rel):
    L = f"/levels/{LEVEL_NAME}/{rel}"
    return [
        bng.material("mp_raiff_render", color_map=f"{L}/t_raiff_render.png", roughness=0.85, vert_color=True,
                     ground_type="ASPHALT"),
        bng.material("mp_raiff_metal", color_map=f"{L}/t_raiff_white.png", roughness=0.45, metallic=0.3,
                     vert_color=True, ground_type="METAL"),
        bng.material("mp_raiff_glass", color_map=f"{L}/t_raiff_glass.png", roughness=0.05, metallic=0.6,
                     ground_type="METAL"),
        bng.material("mp_raiff_roof", color_map=f"{L}/t_raiff_roof.png", roughness=0.95, ground_type="GRAVEL"),
        bng.material("mp_raiff_atlas", color_map=f"{L}/t_raiff_atlas.png", roughness=0.5, ground_type="METAL"),
        bng.material("mp_raiff_cut", color_map=f"{L}/t_raiff_atlas.png", roughness=0.4, alpha_test=60,
                     ground_type="METAL"),
    ]


# ------------------------------------------------------------------ cutting the old pieces out
CUT_GROUPS = ("buildings", "props/shopfronts")
CUT_TOP = ROOF + 4.0


def cut_rule(c):
    """The old house: everything over the footprint (1 m round it for the facade relief and details) under CUT_TOP,
    above the ground at its back (the basement under it stays)."""
    u, v = frame(c)
    z = c[..., 2]
    return (u > -1.0) & (u < L_U + 1.0) & (v > -L_V - 1.0) & (v < 1.0) & (z < CUT_TOP) & (z > 276.0)


def cut_shopfront(c):
    """shopfronts' sign and awning of the bank (on the old road front) and anything on the square in front."""
    u, v = frame(c)
    return cut_rule(c) | ((u > -2.0) & (u < L_U + 2.0) & (v > -L_V - 2.0) & (v < 3.0))


def raiffeisen_agno_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    rel = f"art/shapes/{GROUP}"
    shape, dshape = f"{lv}/{rel}/raiffeisen.dae", f"{lv}/{rel}/raiffeisen_decor.dae"
    if shape in zi.NameToInfo:
        print("raiffeisen_agno: the level has the bank already, nothing done", flush=True)
        return 0
    new_files, stats = {}, {"removed": {}}
    gone, drop = set(), {}
    centre = W(L_U / 2, -L_V / 2, 0)[:2]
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
    print("raiffeisen_agno: old pieces removed %s, emptied shapes dropped %s" % (stats["removed"], stats["objects_dropped"]),
          flush=True)
    files, A, means = textures()
    bank = Bank(Ground(root, lv), A, means)
    stats["foot"] = round(bank.build(), 2)
    stats["pylon_ground"] = round(bank.pylon(), 2)
    tmpd = os.path.join(os.environ.get("TEMP", "/tmp"), f"raiff_{os.getpid()}")
    os.makedirs(tmpd, exist_ok=True)
    for fn, im in files.items():
        p = os.path.join(tmpd, fn)
        im.save(p)
        new_files[f"{lv}/{rel}/{fn}"] = open(p, "rb").read()
    origin = np.array([*W(L_U / 2, -L_V / 2, 0)[:2], 278.0])
    items = []
    for mesh, sp, name, col in ((bank.m, shape, "raiffeisen", True), (bank.d, dshape, "raiffeisen_decor", False)):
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
    print("raiffeisen_agno: %d + %d triangles, written in %.0f s" % (stats["triangles_raiffeisen"],
          stats["triangles_raiffeisen_decor"], time.time() - t0), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(stats, open(report, "w"), indent=1)
    return 0
