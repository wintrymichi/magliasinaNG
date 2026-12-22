"""The buildings round the McDonald's of Magliaso that were still generic boxes, modelled by hand from the open street
photos (v3.2, 2026-12-18, michi: "dove c'è il mc quello che manca", one building at a time).

The photos: 45 Mapillary images 2016-2021 along the Via Cantonale (CC BY-SA 4.0, draft releases foto-negozi and
foto-edifici-mc, never in git) and the SWISSIMAGE orthophoto for the roofs. McDonald's, Denner and the Coop Pronto are
negozi_magliaso's, the fuel stations (AVIA, Eni, ANFRA / Planet Gomme) another thread's: not touched here.

Each building has its own frame: u along its long front, v out of the front (towards the road), z up. The old pieces
(the swissBUILDINGS3D box with its facade relief, house extras and the shop signs on it) are cut out of the merged shapes
by triangle centroid inside the building's outline, on every geometry of a DAE (da_renato.rewrite_dae).

1. The Coop of Magliaso (Via Cantonale, across the road from McDonald's; OSM w706650863, already in
   shopfronts.HANDMADE; edifici_veri e04): a supermarket of 2017 in one long block, 74 x 22 m. Along the road a blank
   ochre wall 4 m high (the shop's ground floor, a row of small dark vents under its coping, a service door at the
   south-west end), the upper storey set back 4 m behind it in a lighter cream with a band of windows, the stair core
   standing out to the road; at the north-east end the shop's entrance hall onto the car park: red-brown cladding over a
   glazed front with the doors and the orange letters; the back a plain ochre wall with the loading doors and a strip of
   planters on the low roof; the air-conditioning units in the yard at the south-west corner. The orange letters on the
   roof at the south-west end and the flags at the road are negozi_magliaso's (its COOP_ROOF is this roof's height).

The signs use the level's look-alike names ("coup"), as every other shop of the map.

A finishing step (after negozi_magliaso, before radars); alone: python build_level.py --finish edifici_mcd. Not
idempotent: it refuses a level that has the shape already.
"""
import json, math, os, time, zipfile
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import bng
import optimize_level
import da_renato as dr
from config import LEVEL_NAME

GROUP = "edifici_mcd"
CUT_GROUPS = ("buildings", "props/shopfronts")
INTER_B = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
INTER_BL = "/usr/share/fonts/opentype/inter/Inter-Black.otf"

# colours (sRGB) from the photos
OCHRE = (214, 184, 104)          # the ground floor's wall in the sun (2016-2021)
CREAM = (226, 214, 176)          # the upper storey
COPING = (206, 204, 196)
BROWN = (122, 52, 40)            # the entrance hall's cladding
ALU = (168, 170, 172)
DARK = (54, 56, 58)
ORANGE = (232, 96, 22)
CONCRETE = (186, 184, 178)
GREEN = (84, 112, 58)


class Frame:
    def __init__(self, o, a):
        """o: the frame's origin (level x, y); a: a point on the u axis (the front's other end)."""
        self.O = np.asarray(o, float)
        d = np.asarray(a, float) - self.O
        self.T = d / np.linalg.norm(d)
        self.N = np.array([-self.T[1], self.T[0]])          # left of u: out of the front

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
        r = np.array(RIGHT[facing])
        nf = NORM[facing]
        c = np.array([cu, cv]) + off * np.array(nf[:2])
        a, b = c - r * w / 2, c + r * w / 2
        self.face(mat, (a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z0 + h), (a[0], a[1], z0 + h), nf, col,
                  uvs=A.uv(cell))

    def ring(self, mat, poly, z0, z1, col, tile=1.0, inward=False):
        """Walls of a ring of frame points (any winding) from z0 to z1, facing out (or in)."""
        P = np.asarray(poly, float)
        area = 0.5 * np.sum(P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1])
        for i in range(len(P)):
            a, b = P[i], P[(i + 1) % len(P)]
            e = b - a
            out = np.array([e[1], -e[0]]) if (area > 0) != inward else np.array([-e[1], e[0]])
            out /= max(np.linalg.norm(out), 1e-9)
            self.wall(mat, a, b, z0, z1, out, col, tile)

    def lid(self, mat, pg, z, col, tile=1.0):
        """A flat shapely polygon (holes allowed) at z, facing up."""
        import shapely
        for g in getattr(pg, "geoms", [pg]):
            for t in shapely.constrained_delaunay_triangles(g).geoms:
                q = np.array(t.exterior.coords)[:3]
                self.tri(mat, [self.F.W(p[0], p[1], z) for p in q], (0, 0, 1),
                         [(p[0] / tile, p[1] / tile) for p in q], col)

    def coping(self, mat, poly, z0, z1, w, col):
        """A parapet's cap round a ring: the outer face from z0, a top w wide, the inner face down to z0 + 0.2."""
        import shapely
        P = shapely.Polygon(poly)
        inner = P.buffer(-w, join_style=2)
        self.ring(mat, np.array(P.exterior.coords)[:-1], z0, z1, col)
        self.ring(mat, np.array(inner.exterior.coords)[:-1], z0 + 0.2, z1, tuple(int(c * 0.9) for c in col), inward=True)
        self.lid(mat, P.difference(inner), z1, col)

    def plane(self, mat, pts, col, up=True, tile=4.0):
        """A flat quad or triangle of frame (u, v, z) points in any plane; uvs: along its level line and down its fall
        line (as the level's roof textures), its normal up (or down)."""
        F = self.F
        Pw = np.array([F.W(*p) for p in pts])
        n = np.cross(Pw[1] - Pw[0], Pw[2] - Pw[0])
        n = n / np.linalg.norm(n)
        if (n[2] < 0) == up:
            n = -n
        dn = np.array([n[0], n[1]])
        dn = dn / np.linalg.norm(dn) if np.linalg.norm(dn) > 0.05 else np.array([0.0, 1.0])
        al = np.array([-dn[1], dn[0]])
        sl = max(abs(n[2]), 0.3)
        uvs = [((q[:2] @ al) / tile, (q[:2] @ dn) / sl / tile) for q in Pw]
        if len(pts) == 3:
            self.tri(mat, Pw, n, uvs, col)
        else:
            self.quad(mat, Pw, n, uvs, col)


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
def _noise(n, scale, amp, seed):
    r = np.random.default_rng(seed)
    g = r.standard_normal((n // scale + 2, n // scale + 2))
    im = Image.fromarray(((g - g.min()) / np.ptp(g) * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC)
    return (np.asarray(im, np.float32) / 255 - 0.5) * 2 * amp


PLASTER_MEAN = 230.0
OLD_MEAN = 196.0
COPPI_MEAN = (156.5, 146.6, 138.6)   # the level's t_roof_coppi_b (bld_roof_coppi takes vertex colours as multipliers)


def tint(rgb, mean=PLASTER_MEAN):
    return tuple(int(min(255, c * 255 / mean)) for c in rgb)


def textures():
    rng = np.random.default_rng(1218)
    A = dr.Atlas(2048)
    F = dr._font
    # a window of the upper storey (2.4 x 1.6 m): aluminium frame, a mullion, dark glass with a sky reflection and blinds
    im = Image.new("RGBA", (480, 320), ALU + (255,))
    d = ImageDraw.Draw(im)
    for x0, x1 in ((14, 232), (248, 466)):
        g = np.zeros((292, x1 - x0, 3), np.float32) + [46, 52, 58]
        g += np.linspace(34, -8, 292)[:, None, None]
        g += np.linspace(-6, 10, x1 - x0)[None, :, None]
        im.paste(Image.fromarray(np.clip(g, 0, 255).astype(np.uint8)), (x0, 14))
        bl = int(rng.integers(40, 150))                     # the blind pulled down that far
        for y in range(14, 14 + bl, 6):
            d.line([(x0, y), (x1, y)], fill=(176, 174, 166), width=4)
    A.put("win", im)
    # the narrow window of the stair core (0.9 x 2.4 m)
    im = Image.new("RGBA", (180, 480), ALU + (255,))
    g = np.zeros((452, 152, 3), np.float32) + [44, 50, 56]
    g += np.linspace(30, -4, 452)[:, None, None]
    im.paste(Image.fromarray(np.clip(g, 0, 255).astype(np.uint8)), (14, 14))
    A.put("slit", im)
    # a small vent under the coping (0.5 x 0.4 m): dark louvres in a grey frame
    im = Image.new("RGBA", (200, 160), (120, 118, 112, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([12, 12, 187, 147], fill=(40, 40, 40))
    for y in range(20, 145, 14):
        d.line([(14, y), (185, y)], fill=(92, 92, 90), width=5)
    A.put("vent", im)
    # a steel service door (1.0 x 2.2 m) and the loading door (3.2 x 3.4 m, roller shutter)
    im = Image.new("RGBA", (200, 440), (150, 150, 146, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 199, 439], outline=(96, 96, 94), width=8)
    d.rectangle([150, 210, 176, 222], fill=(70, 70, 70))
    A.put("door", im)
    im = Image.new("RGBA", (512, 544), (170, 170, 166, 255))
    d = ImageDraw.Draw(im)
    for y in range(0, 544, 12):
        d.line([(0, y), (511, y)], fill=(138, 138, 134), width=3)
    d.rectangle([0, 0, 511, 543], outline=(90, 90, 88), width=10)
    A.put("shutter", im)
    # the entrance hall's glazed front (8 x 3 m): mullions, the sliding doors in the middle, the lit shop inside
    im = Image.new("RGBA", (1600, 600), (60, 64, 66, 255))
    d = ImageDraw.Draw(im)
    for r in range(4):                                      # shelves seen through the glass
        y = 300 + 60 * r
        d.rectangle([0, y + 40, 1599, y + 46], fill=(150, 150, 146))
        for i in range(90):
            x = int(rng.integers(0, 1580))
            c = tuple(int(v) for v in rng.integers(80, 230, 3))
            d.rectangle([x, y + 8, x + int(rng.integers(8, 20)), y + 40], fill=c)
    d.rectangle([0, 0, 1599, 110], fill=(225, 222, 210))   # the lit ceiling
    for i in range(8):
        d.rectangle([40 + 200 * i, 30, 160 + 200 * i, 50], fill=(255, 255, 246))
    im = im.filter(ImageFilter.GaussianBlur(1.4))
    d = ImageDraw.Draw(im)
    for x in range(0, 1601, 200):                           # the mullions
        d.rectangle([x - 7, 0, x + 7, 599], fill=ALU)
    d.rectangle([0, 0, 1599, 14], fill=ALU)
    d.rectangle([0, 585, 1599, 599], fill=ALU)
    d.rectangle([600, 120, 1000, 599], outline=(60, 60, 60), width=10)   # the sliding doors
    d.line([(800, 120), (800, 599)], fill=(60, 60, 60), width=8)
    d.rectangle([606, 110, 994, 120], fill=(70, 70, 70))
    d.rectangle([380, 250, 560, 420], fill=(240, 240, 236))           # posters on the glass
    dr._ctext(d, (380, 260, 560, 320), "coup", F(INTER_BL, 50), ORANGE)
    dr._ctext(d, (380, 330, 560, 410), "7.30 - 19.00", F(INTER_B, 26), (90, 90, 90))
    d.rectangle([1050, 250, 1230, 420], fill=(252, 204, 0))
    dr._ctext(d, (1050, 260, 1230, 410), "POSTA", F(INTER_BL, 44), (30, 30, 30))
    A.put("hall", im)
    # the orange letters on alpha
    im = Image.new("RGBA", (1100, 330), (0, 0, 0, 0))
    dr._ctext(ImageDraw.Draw(im), (0, 0, 1100, 330), "coup", F(INTER_BL, 300), ORANGE + (255,), spacing=-8)
    A.put("coup", im)
    # a condenser's fan grille (1 x 1 m)
    im = Image.new("RGBA", (200, 200), (196, 196, 192, 255))
    d = ImageDraw.Draw(im)
    d.ellipse([16, 16, 184, 184], fill=(50, 50, 50))
    for r in range(20, 90, 12):
        d.ellipse([100 - r, 100 - r, 100 + r, 100 + r], outline=(130, 130, 128), width=3)
    d.line([(16, 100), (184, 100)], fill=(130, 130, 128), width=4)
    d.line([(100, 16), (100, 184)], fill=(130, 130, 128), width=4)
    A.put("fan", im)
    # the rustico's barred window (1.0 x 1.3 m): a dark opening behind an iron grille with a scrolled crest
    im = Image.new("RGBA", (200, 260), (34, 30, 26, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([14, 40, 185, 245], fill=(22, 20, 18))
    IRON = (70, 46, 30)
    for x in range(22, 186, 20):
        d.line([(x, 30), (x, 250)], fill=IRON, width=5)
    for y in (40, 110, 180, 245):
        d.line([(10, y), (190, y)], fill=IRON, width=5)
    for x in range(22, 186, 40):                            # the scrolls of the crest
        d.arc([x - 2, 6, x + 38, 46], 180, 360, fill=IRON, width=4)
    d.rectangle([0, 0, 199, 259], outline=(118, 108, 92), width=8)
    A.put("grate", im)
    # an old plank door (1.0 x 2.1 m)
    im = Image.new("RGBA", (200, 420), (104, 78, 54, 255))
    d = ImageDraw.Draw(im)
    for x in range(0, 200, 25):
        d.line([(x, 0), (x, 419)], fill=(70, 50, 34), width=3)
    for y in (60, 360):
        d.rectangle([10, y, 189, y + 22], fill=(92, 68, 46))
    d.rectangle([0, 0, 199, 419], outline=(150, 140, 120), width=10)
    A.put("planks", im)
    # a wooden up-and-over garage door (2.6 x 2.2 m), boards running up, a steel frame
    im = Image.new("RGBA", (520, 440), (118, 84, 54, 255))
    d = ImageDraw.Draw(im)
    for x in range(0, 520, 26):
        d.line([(x, 0), (x, 439)], fill=(84, 58, 38), width=4)
    d.rectangle([0, 0, 519, 439], outline=(90, 92, 94), width=12)
    d.rectangle([240, 300, 280, 312], fill=(60, 60, 60))
    A.put("garage", im)
    # a small window of a shed (0.9 x 0.6 m): a white frame, dusty glass
    im = Image.new("RGBA", (180, 120), (214, 212, 204, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([10, 10, 169, 109], fill=(70, 74, 76))
    d.line([(90, 10), (90, 109)], fill=(214, 212, 204), width=6)
    A.put("swin", im)
    # the blocks' window (1.6 x 1.5 m): an anthracite frame, two leaves, sky in the glass, the blind's box over it
    im = Image.new("RGBA", (320, 300), (64, 66, 68, 255))
    d = ImageDraw.Draw(im)
    for x0, x1 in ((12, 154), (166, 308)):
        g = np.zeros((262, x1 - x0, 3), np.float32) + [58, 66, 74]
        g += np.linspace(40, -6, 262)[:, None, None]
        im.paste(Image.fromarray(np.clip(g, 0, 255).astype(np.uint8)), (x0, 26))
    d.rectangle([0, 0, 319, 22], fill=(196, 196, 192))
    A.put("cwin", im)
    # the blocks' French window onto a balcony (1.1 x 2.3 m)
    im = Image.new("RGBA", (220, 460), (64, 66, 68, 255))
    g = np.zeros((420, 196, 3), np.float32) + [56, 64, 72]
    g += np.linspace(38, -10, 420)[:, None, None]
    im.paste(Image.fromarray(np.clip(g, 0, 255).astype(np.uint8)), (12, 28))
    ImageDraw.Draw(im).rectangle([0, 0, 219, 24], fill=(196, 196, 192))
    A.put("cdoor", im)
    # a small vent in the gable (0.5 x 0.35 m)
    im = Image.new("RGBA", (100, 70), (120, 112, 98, 255))
    ImageDraw.Draw(im).rectangle([8, 8, 91, 61], fill=(30, 28, 26))
    A.put("gvent", im)
    files = {"t_edmc_atlas.png": A.im}
    # the rustico's old lime render (2 m a tile): big damp stains, streaks from the eaves, a darker foot
    n2 = 512
    o = OLD_MEAN + _noise(n2, 96, 16, 11) + _noise(n2, 20, 7, 12) + rng.normal(0, 5, (n2, n2))
    streak = np.repeat(_noise(n2, 6, 9, 13)[:1], n2, 0) * np.linspace(1, 0.2, n2)[:, None]
    o = o + streak
    # corrugated fibre-cement sheets (2 m a tile): 11 waves across, the sheets' laps every metre down the slope
    x = np.arange(n2)
    wave = 18 * np.sin(2 * np.pi * x * 11 / n2)
    cs = 150 + wave[None, :] + _noise(n2, 64, 10, 14) + rng.normal(0, 3, (n2, n2))
    cs[(np.arange(n2) % 256) < 5] -= 26
    files["t_edmc_corr.png"] = Image.fromarray(np.clip(np.repeat(cs[..., None], 3, -1), 0, 255).astype(np.uint8))
    files["t_edmc_old.png"] = Image.fromarray(np.clip(np.stack([o * 1.02, o, o * 0.93], -1), 0, 255).astype(np.uint8))
    n = 512
    pl = 230 + _noise(n, 64, 5, 1) + _noise(n, 8, 3, 2) + rng.normal(0, 3, (n, n))
    files["t_edmc_plaster.png"] = Image.fromarray(np.clip(np.repeat(pl[..., None], 3, -1), 0, 255).astype(np.uint8))
    # the orthophoto's roofs are mid grey (~130), lighter than da_renato's dark gravel
    files["t_edmc_roof.png"] = Image.fromarray(np.clip(np.asarray(dr.gravel_roof(seed=33), np.float32) * 1.55, 0, 255)
                                               .astype(np.uint8))
    files["t_edmc_white.png"] = Image.new("RGB", (8, 8), (255, 255, 255))
    lf = np.clip(170 + _noise(n, 6, 60, 8) + rng.normal(0, 25, (n, n)), 40, 255)
    files["t_edmc_leaf.png"] = Image.fromarray(np.repeat(lf[..., None], 3, -1).astype(np.uint8))
    return files, A


def materials(rel):
    L = f"/levels/{LEVEL_NAME}/{rel}"
    return [
        bng.material("mp_edmc_plaster", color_map=f"{L}/t_edmc_plaster.png", roughness=0.9, vert_color=True,
                     ground_type="ASPHALT"),
        bng.material("mp_edmc_roof", color_map=f"{L}/t_edmc_roof.png", roughness=0.95, ground_type="GRAVEL"),
        bng.material("mp_edmc_metal", color_map=f"{L}/t_edmc_white.png", roughness=0.45, metallic=0.3,
                     vert_color=True, ground_type="METAL"),
        bng.material("mp_edmc_atlas", color_map=f"{L}/t_edmc_atlas.png", roughness=0.5, ground_type="METAL"),
        bng.material("mp_edmc_cut", color_map=f"{L}/t_edmc_atlas.png", roughness=0.4, alpha_test=60,
                     ground_type="METAL"),
        bng.material("mp_edmc_old", color_map=f"{L}/t_edmc_old.png", roughness=0.95, vert_color=True,
                     ground_type="ASPHALT"),
        bng.material("mp_edmc_corr", color_map=f"{L}/t_edmc_corr.png", roughness=0.85, vert_color=True,
                     ground_type="ASPHALT"),
        bng.material("mp_edmc_leaf", color_map=f"{L}/t_edmc_leaf.png", roughness=0.9, vert_color=True,
                     ground_type="GRASS"),
    ]


# ------------------------------------------------------------------ 1. the Coop
class Coop:
    """Frame: u from the south-west front corner along the road front, v out to the road; the outline of edifici_veri
    e04 (the survey's): u 0..74.4, v -21.9..0, a notch at the south-west back corner (u < 3.75, v < -14.45)."""
    F = Frame((1652.71, -746.22), (1695.39, -685.26))
    OUTLINE = [(0.0, 0.0), (74.42, 0.0), (74.37, -21.88), (3.77, -21.91), (3.74, -14.51), (-0.06, -14.44)]
    GF = 277.35                    # the shop's floor (the pavement in front, the car park at the north-east end)
    FOOT = 274.4                   # walls go down to it (the terrain is carved lower under parts of the block)
    ZP = 281.3                     # the ground floor's roof (the level's, the survey's)
    ZT = 285.2                     # the upper storey's roof (negozi_magliaso.COOP_ROOF stands its letters on it)
    UPPER = [(-0.06, 0.06), (9.0, 0.06), (9.0, -4.0), (67.6, -4.0), (67.6, -17.6), (3.74, -17.6), (3.74, -14.51),
             (-0.06, -14.44)]          # flush with the road front at the south-west end (the 2021 photos)
    HALL = 67.6                    # u where the entrance hall (one storey) begins
    CORE = (21.4, 25.2)            # u of the stair core standing out to the road

    def __init__(self, A):
        self.A = A
        self.m = Mesh(self.F)      # with collision
        self.d = Mesh(self.F)      # decor

    def build(self):
        m, d, A = self.m, self.d, self.A
        F = self.F
        P = lambda c: tint(c)
        ZP, ZT, FOOT = self.ZP, self.ZT, self.FOOT
        # ---- the ground floor: the whole outline in ochre (the hall's own front is clad below)
        m.ring("mp_edmc_plaster", self.OUTLINE, FOOT, ZP, P(OCHRE), tile=2.0)
        m.coping("mp_edmc_metal", self.OUTLINE, ZP, ZP + 0.45, 0.3, COPING)
        # the low roof: what the upper storey leaves free, gravel inside the parapet
        import shapely
        low = shapely.Polygon(self.OUTLINE).buffer(-0.3, join_style=2).difference(shapely.Polygon(self.UPPER))
        m.lid("mp_edmc_roof", low, ZP + 0.08, (255, 255, 255), tile=4.0)
        # ---- the upper storey: cream, a coping, a gravel roof
        m.ring("mp_edmc_plaster", self.UPPER, ZP, ZT, P(CREAM), tile=2.0)
        m.coping("mp_edmc_metal", self.UPPER, ZT, ZT + 0.35, 0.25, COPING)
        m.lid("mp_edmc_roof", shapely.Polygon(self.UPPER).buffer(-0.25, join_style=2), ZT + 0.06, (255, 255, 255), tile=4.0)
        # the upper storey's windows: a band on the front and the back, a pair at each end
        for u in np.arange(6.0, 66.0, 4.2):
            if self.CORE[0] - 1.6 < u < self.CORE[1] + 1.6:
                continue
            d.picture("mp_edmc_atlas", u, -17.6, ZP + 1.0, 2.4, 1.6, "-v", A, "win")
            if u > 10.4:                                    # the front behind the south-west block is hidden
                d.picture("mp_edmc_atlas", u, -4.0, ZP + 1.0, 2.4, 1.6, "+v", A, "win")
                m.box("mp_edmc_metal", u - 1.25, u + 1.25, -3.92, -3.86, ZP + 0.92, ZP + 1.0, ALU, skip=("-v", "-z"))
        for u in (2.6, 6.4):                                # the south-west block, flush with the front
            d.picture("mp_edmc_atlas", u, 0.06, ZP + 1.0, 2.4, 1.6, "+v", A, "win")
        for v in (-7.5, -12.0):
            d.picture("mp_edmc_atlas", 67.6, v, ZP + 1.0, 2.4, 1.6, "+u", A, "win")
            d.picture("mp_edmc_atlas", -0.06, v, ZP + 1.0, 2.4, 1.6, "-u", A, "win")
        # ---- the stair core: up to the upper roof and a little over it, standing out to the road
        c0, c1 = self.CORE
        m.box("mp_edmc_plaster", c0, c1, -4.0, -0.0, ZP, ZT + 0.9, P(CREAM), tile=2.0, skip=("-z", "-v"))
        m.box("mp_edmc_metal", c0 - 0.06, c1 + 0.06, -4.0, 0.06, ZT + 0.9, ZT + 1.05, COPING, skip=("-z", "-v"))
        d.picture("mp_edmc_atlas", (c0 + c1) / 2, 0.0, ZP + 0.6, 0.9, 2.4, "+v", A, "slit")
        # ---- the road front of the ground floor: the vents under the coping, the service door, joints
        for u in np.arange(4.0, 66.0, 6.0):
            d.picture("mp_edmc_atlas", u, 0.0, ZP - 0.75, 0.5, 0.4, "+v", A, "vent")
        d.picture("mp_edmc_atlas", 2.2, 0.0, self.GF, 1.0, 2.2, "+v", A, "door")
        m.box("mp_edmc_metal", 1.4, 3.0, 0.0, 0.9, self.GF + 2.35, self.GF + 2.45, ALU, skip=("-v",))   # its rain hood
        for u in np.arange(12.0, 66.0, 12.0):
            m.box("mp_edmc_plaster", u - 0.02, u + 0.02, 0.0, 0.015, FOOT + 2.8, ZP, P((176, 150, 84)), skip=("-v", "-z", "+z"))
        # the south-west end: a door and the vents of the plant room
        d.picture("mp_edmc_atlas", 0.0, -9.0, self.GF, 1.0, 2.2, "-u", A, "door")
        for v in (-3.0, -6.0, -12.0):
            d.picture("mp_edmc_atlas", 0.0, v, ZP - 0.75, 0.5, 0.4, "-u", A, "vent")
        # ---- the back (south-east): the loading doors, a door, vents
        for u in (52.0, 56.0):
            d.picture("mp_edmc_atlas", u, -21.9, self.GF - 0.1, 3.2, 3.4, "-v", A, "shutter")
        m.box("mp_edmc_metal", 50.0, 58.0, -23.6, -21.9, self.GF + 3.55, self.GF + 3.7, ALU, skip=())   # canopy
        d.picture("mp_edmc_atlas", 44.0, -21.9, self.GF, 1.0, 2.2, "-v", A, "door")
        for u in np.arange(8.0, 66.0, 7.0):
            d.picture("mp_edmc_atlas", u, -21.9, ZP - 0.75, 0.5, 0.4, "-v", A, "vent")
        # planters along the back of the low roof
        rng = np.random.default_rng(4)
        for u in np.arange(8.0, 64.0, 4.0):
            m.box("mp_edmc_metal", u - 1.4, u + 1.4, -21.4, -20.4, ZP + 0.08, ZP + 0.6, CONCRETE, skip=("-z",))
            d.blob("mp_edmc_leaf", F.W(u, -20.9, ZP + 0.85), (1.3, 0.55, 0.45), GREEN, rng)
        # ---- the entrance hall at the north-east end: red-brown band over the glass, the letters on it
        u1 = 74.4
        m.box("mp_edmc_metal", u1, u1 + 0.25, -21.6, -0.3, ZP - 1.7, ZP + 0.45, BROWN, skip=("-u",))
        d.picture("mp_edmc_atlas", u1, -11.0, self.GF, 8.0, 3.0, "+u", A, "hall", off=0.01)
        d.picture("mp_edmc_cut", u1 + 0.25, -11.0, ZP - 1.45, 4.0, 4.0 * 330 / 1100, "+u", A, "coup", off=0.03)
        # the canopy over the doors
        m.box("mp_edmc_metal", u1, u1 + 2.2, -15.0, -7.0, self.GF + 3.05, self.GF + 3.25, ALU, skip=())
        # the glass band of the hall round onto the road front (its last 6 m)
        d.picture("mp_edmc_atlas", 71.2, 0.0, self.GF, 6.0, 3.0, "+v", A, "hall", off=0.01)
        m.box("mp_edmc_metal", 68.0, u1 + 0.25, 0.0, 0.25, ZP - 1.7, ZP + 0.45, BROWN, skip=("-v",))
        # ---- the air-conditioning units in the yard of the south-west corner, their fans looking up
        uv = A.uv("fan")
        for u in (0.9, 2.5):
            for vv in (-16.2, -18.4, -20.6):
                g = self.GF - 0.05
                m.box("mp_edmc_metal", u - 0.6, u + 0.6, vv - 0.9, vv + 0.9, g, g + 1.1, (214, 214, 210), skip=("-z",))
                z = g + 1.11
                d.quad("mp_edmc_atlas", [F.W(u - 0.5, vv - 0.5, z), F.W(u + 0.5, vv - 0.5, z), F.W(u + 0.5, vv + 0.5, z),
                                         F.W(u - 0.5, vv + 0.5, z)], np.array([0, 0, 1.0]), uv, (255, 255, 255))

    def centre(self):
        return self.F.W(37, -11, 0)[:2]

    def cut(self, c):
        """Triangles (centroids, level coordinates) of the old building, its relief and the shop signs on it."""
        import shapely
        from shapely import contains_xy
        u, v = self.F.uv(c)
        pg = shapely.Polygon(self.OUTLINE).buffer(0.8, join_style=2)
        return contains_xy(pg, u, v) & (c[..., 2] < self.ZT + 2.5) & (c[..., 2] > self.FOOT - 2)


# ------------------------------------------------------------------ 2. the rustico by the meadow
class Rustico:
    """The old one-storey annex at the road end of the house on the meadow north of the McDonald's (Via Cantonale, east
    side; swissBUILDINGS3D gave it a hipped slab roof, plaster and shutters like the house behind it). The photos
    (2019, 2021): grey-ochre lime render, worn and stained, one window high in the side wall behind an iron grille, a
    blank gable towards the road, a canal-tile roof with a brown gutter; in front by the pavement a stone pillar with an
    iron railing on the low garden wall. The two-storey house behind stays as it is.
    Frame: u from the road side along the house (away from the road), v along the road from its south-west end. The
    annex's ridge runs along the road (the photos: a level eave over the road side, gables to the south-west and
    north-east)."""
    F = Frame((1610.26, -794.48), (1625.44, -806.56))
    U1 = 6.07                       # the house behind starts here
    V1 = 7.6
    FOOT = 279.3
    GF = 280.0
    ZE = 282.8                      # eaves (the survey's roof)
    ZR = 284.6                      # ridge
    OV = 0.45                       # overhang at the eaves
    OB = 0.3                        # at the gables

    def __init__(self, A):
        self.A = A
        self.m = Mesh(self.F)
        self.d = Mesh(self.F)

    def centre(self):
        return self.F.W(3.0, 3.8, 0)[:2]

    def build(self):
        m, d, A, F = self.m, self.d, self.A, self.F
        U1, V1, ZE, ZR, OV, OB = self.U1, self.V1, self.ZE, self.ZR, self.OV, self.OB
        P = lambda c: tuple(int(min(255, c[i] * 255 / (OLD_MEAN * (1.02, 1.0, 0.93)[i]))) for i in range(3))
        WALL = P((184, 170, 140))
        um = U1 / 2
        # ---- the walls: the road side and the gables (the back is the house's wall); the ridge runs along the road
        m.wall("mp_edmc_old", (0.0, 0.0), (0.0, V1), self.FOOT, ZE, (-1, 0), WALL, tile=2.0)
        for v, o in ((0.0, -1), (V1, 1)):
            m.wall("mp_edmc_old", (U1, v), (0.0, v), self.FOOT, ZE, (0, o), WALL, tile=2.0)
            m.tri("mp_edmc_old", [F.W(0.0, v, ZE), F.W(U1, v, ZE), F.W(um, v, ZR)], np.array([*(o * F.N), 0.0]),
                  [(0.0, ZE / 2), (U1 / 2, ZE / 2), (um / 2, ZR / 2)], WALL)
        # a darker damp foot (splashes), 0.45 m, a hair proud of the render
        FOOTC = P((132, 122, 102))
        for a, b, o in (((U1, -0.01), (0.0, -0.01), (0, -1)), ((0.0, V1 + 0.01), (U1, V1 + 0.01), (0, 1)),
                        ((-0.01, 0.0), (-0.01, V1), (-1, 0))):
            d.wall("mp_edmc_old", a, b, self.GF - 0.4, self.GF + 0.45, o, FOOTC, tile=2.0)
        # ---- the roof: two canal-tile slopes over the eaves and the gables, their undersides, the edges
        t = (ZR - ZE) / um
        za = ZE - OV * t
        ROOF = tuple(int(min(255, c * 255 / k)) for c, k in zip((112, 86, 72), COPPI_MEAN))
        WOOD = (96, 64, 44)
        for u0 in (-OV, U1):
            zu = za if u0 < 0 else ZE
            sl = [(u0, -OB, zu), (u0, V1 + OB, zu), (um, V1 + OB, ZR), (um, -OB, ZR)]
            m.plane("bld_roof_coppi", sl, ROOF, up=True)
            m.plane("mp_edmc_old", [(p[0], p[1], p[2] - 0.12) for p in sl], P((150, 140, 118)), up=False, tile=2.0)
            for v in (-OB, V1 + OB):                          # the barge boards
                o = -1 if v < 0 else 1
                m.face("mp_edmc_metal", (u0, v, zu - 0.12), (um, v, ZR - 0.12), (um, v, ZR), (u0, v, zu), (0, o, 0), WOOD)
        m.face("mp_edmc_metal", (-OV, -OB, za - 0.12), (-OV, V1 + OB, za - 0.12), (-OV, V1 + OB, za), (-OV, -OB, za),
               (-1, 0, 0), WOOD)                              # the eave board on the road side
        # the ridge of curved caps
        m.tube("bld_roof_coppi", [F.W(um, -OB, ZR + 0.02), F.W(um, V1 + OB, ZR + 0.02)], 0.13, ROOF, k=6)
        # the brown gutter along the road eave and a downpipe at its south-west corner
        BR = (110, 66, 40)
        d.tube("mp_edmc_metal", [F.W(-OV - 0.05, -OB, za - 0.1), F.W(-OV - 0.05, V1 + OB, za - 0.1)], 0.07, BR, k=6)
        d.tube("mp_edmc_metal", [F.W(-OV - 0.05, 0.25, za - 0.12), F.W(-0.12, 0.25, za - 0.5), F.W(-0.12, 0.25, self.GF)],
               0.045, BR, k=6)
        # ---- the window high in the road side, behind its grille, with a stone sill; a vent in the south-west gable
        d.picture("mp_edmc_atlas", 0.0, 4.4, self.GF + 1.35, 1.0, 1.3, "-u", A, "grate")
        m.box("mp_edmc_metal", -0.12, 0.0, 3.8, 5.0, self.GF + 1.27, self.GF + 1.35, (170, 166, 156), skip=("+u",))
        d.picture("mp_edmc_atlas", um, 0.0, ZE + 0.7, 0.5, 0.35, "-v", A, "gvent")
        # a plank door on the meadow side
        d.picture("mp_edmc_atlas", 3.0, V1, self.GF, 1.0, 2.1, "+v", A, "planks")
        # ---- the stone pillar of the garden gate by the pavement, and the iron railing on the low wall
        g = 280.3
        m.box("mp_wall_stone", 0.75, 1.4, -1.3, -0.65, self.GF - 0.3, g + 2.15, (255, 255, 255), tile=1.5)
        m.box("mp_edmc_metal", 0.68, 1.47, -1.37, -0.58, g + 2.15, g + 2.27, (176, 172, 164))
        IRON = (36, 34, 32)
        for v in np.arange(-1.5, -12.3, -0.14):
            zt = 280.24 + (280.39 - 280.24) * min(1, max(0, (-v - 3.2) / 9.2))
            d.box("mp_edmc_metal", 1.17, 1.21, v - 0.02, v + 0.02, zt, zt + 1.15, IRON, skip=("-z", "+z"))
        for zz in (0.12, 1.05):
            d.tube("mp_edmc_metal", [F.W(1.19, -1.32, 280.24 + zz), F.W(1.19, -3.2, 280.24 + zz),
                                     F.W(1.19, -12.4, 280.39 + zz)], 0.025, IRON, k=4)

    def cut(self, c):
        u, v = self.F.uv(c)
        z = c[..., 2]
        annex = (u > -1.0) & (u < self.U1 - 0.15) & (v > -1.0) & (v < self.V1 + 1.2) & (z < self.ZR + 1.0) & \
            (z > self.FOOT - 2)
        stub = (u > 0.4) & (u < 1.6) & (v > -1.4) & (v < 0.0) & (z > 280.0) & (z < 281.0)   # an old pillar stub
        return annex | stub


# ------------------------------------------------------------------ 3. the grey shed behind the McDonald's
class Rimessa:
    """The low garage shed between the McDonald's car park and the houses to the west (no street photo shows it: the
    hedge and the firs hide it from the Cantonale). From the orthophoto: a near square of 11.2 x 12.2 m under one
    grey roof of corrugated sheets falling gently to the car park, a concrete forecourt in front of its south-west side
    (so the garage doors are there), a garden to the south-east. Grey render, small high windows to the car park.
    Frame: u along the south-west front (north-west to south-east), v into the shed (north-east)."""
    F = Frame((1569.69, -765.01), (1577.65, -772.88))
    U1, V1 = 11.2, 12.2
    FOOT = 279.2
    ZH, ZL = 284.0, 283.1            # the roof at the front and at the back (the survey's roof)
    OV = 0.35

    def __init__(self, A):
        self.A = A
        self.m = Mesh(self.F)
        self.d = Mesh(self.F)

    def centre(self):
        return self.F.W(5.6, 6.1, 0)[:2]

    def build(self):
        m, d, A, F = self.m, self.d, self.A, self.F
        U1, V1, ZH, ZL, OV = self.U1, self.V1, self.ZH, self.ZL, self.OV
        zr = lambda v: ZH + (ZL - ZH) * v / V1
        GREY = tint((176, 174, 168))
        # ---- the walls up to the roof line (the end walls follow the slope)
        m.wall("mp_edmc_plaster", (U1, 0.0), (0.0, 0.0), self.FOOT, ZH, (0, -1), GREY, tile=2.0)
        m.wall("mp_edmc_plaster", (0.0, V1), (U1, V1), self.FOOT, ZL, (0, 1), GREY, tile=2.0)
        for u, o in ((0.0, -1), (U1, 1)):
            a, b = (u, V1), (u, 0.0)
            if o > 0:
                a, b = b, a
            m.face("mp_edmc_plaster", (a[0], a[1], self.FOOT), (b[0], b[1], self.FOOT), (b[0], b[1], zr(b[1])),
                   (a[0], a[1], zr(a[1])), (o, 0, 0), GREY, tile=2.0)
        # a darker plinth
        PL = tint((128, 126, 120))
        for a, b, o in (((U1, -0.01), (0.0, -0.01), (0, -1)), ((0.0, V1 + 0.01), (U1, V1 + 0.01), (0, 1))):
            d.wall("mp_edmc_plaster", a, b, 279.3, 280.15 if o[1] > 0 else 280.7, o, PL, tile=2.0)
        # ---- the roof: one plane of corrugated sheets with a thin edge and a metal fascia all round
        ROOF = tuple(int(min(255, c * 255 / 150)) for c in (124, 126, 128))
        za, zb = zr(-OV) + 0.12, zr(V1 + OV) + 0.12
        top = [(-OV, -OV, za), (U1 + OV, -OV, za), (U1 + OV, V1 + OV, zb), (-OV, V1 + OV, zb)]
        m.plane("mp_edmc_corr", top, ROOF, up=True, tile=2.0)
        m.plane("mp_edmc_plaster", [(p[0], p[1], p[2] - 0.15) for p in top], tint((150, 148, 142)), up=False, tile=2.0)
        FAS = (150, 152, 152)
        for i in range(4):
            a, b = top[i], top[(i + 1) % 4]
            e = np.array(b[:2]) - np.array(a[:2])
            o = (e[1], -e[0], 0) if i in (0, 2) else (e[1], -e[0], 0)
            m.face("mp_edmc_metal", (a[0], a[1], a[2] - 0.17), (b[0], b[1], b[2] - 0.17), (b[0], b[1], b[2] + 0.02),
                   (a[0], a[1], a[2] + 0.02), (o[0], o[1], 0), FAS)
        # a gutter and a downpipe at the low edge
        d.tube("mp_edmc_metal", [F.W(-OV, V1 + OV + 0.06, zb - 0.12), F.W(U1 + OV, V1 + OV + 0.06, zb - 0.12)], 0.06,
               FAS, k=6)
        d.tube("mp_edmc_metal", [F.W(U1 - 0.3, V1 + OV + 0.06, zb - 0.15), F.W(U1 - 0.3, V1 + 0.1, zb - 0.5),
                                 F.W(U1 - 0.3, V1 + 0.1, 279.8)], 0.04, FAS, k=6)
        # ---- the openings: two garage doors and a side door on the forecourt, windows to the car park and garden
        for u, g in ((4.4, 280.75), (7.5, 280.45)):   # the terrain rises into a bank at the north-west end
            d.picture("mp_edmc_atlas", u, 0.0, g, 2.6, 2.2, "-v", A, "garage")
            m.box("mp_edmc_plaster", u - 1.45, u + 1.45, -0.12, 0.0, g + 2.2, g + 2.32, GREY, skip=("+v",))   # lintel
        d.picture("mp_edmc_atlas", 10.2, 0.0, 280.4, 1.0, 2.1, "-v", A, "door")
        for u in (2.5, 5.6, 8.7):
            d.picture("mp_edmc_atlas", u, V1, 281.6, 0.9, 0.6, "+v", A, "swin")
        d.picture("mp_edmc_atlas", U1, 6.0, 281.3, 0.9, 0.6, "+u", A, "swin")

    def cut(self, c):
        u, v = self.F.uv(c)
        z = c[..., 2]
        return (u > -0.6) & (u < self.U1 + 0.6) & (v > -0.6) & (v < self.V1 + 0.6) & (z > self.FOOT - 1) & (z < 285.0)


# ------------------------------------------------------------------ 4. the blocks of flats behind the Coop
class Condominio:
    """One of the three blocks of flats of about 2010 between the Coop and the railway (no street photo comes closer
    than the far end of the Cantonale; the 2021 photos show them white with dark window bands). The outlines and the
    roof heights are the survey's (the level had them right, as generic boxes with village windows); the rest from the
    orthophoto: flat gravel roofs behind a light metal coping, white render, a regular rhythm of large anthracite
    windows and French windows onto glass balconies on the garden sides (south-east and south-west), a dark plinth.
    The north block has a round drum at its north end, a storey lower."""
    OUTLINE = ()                      # level x, y, any winding
    ZR = 286.0                        # the flat roof
    GF = 277.3                        # the ground floor (the gardens and the drives round the block)
    DRUM = None                       # (centre x, centre y, radius, roof)
    STOREY = 2.9

    def __init__(self, A):
        self.A = A
        import shapely
        P = np.asarray(self.OUTLINE, float)
        self.F = Frame(P.mean(0), P.mean(0) + (1.0, 0.0))     # u = x, v = y, round the block's middle
        self.pg = shapely.Polygon(P - P.mean(0)).buffer(0)
        if self.DRUM:
            cx, cy, r, _ = self.DRUM
            self.dc = np.array([cx, cy]) - P.mean(0)
            self.drum = shapely.Point(self.dc).buffer(r, 32)
            self.pg = self.pg.difference(self.drum.buffer(-0.02)).buffer(0)
            if self.pg.geom_type != "Polygon":
                self.pg = max(self.pg.geoms, key=lambda g: g.area)
        self.m = Mesh(self.F)
        self.d = Mesh(self.F)

    def centre(self):
        return np.asarray(self.OUTLINE, float).mean(0)

    def _opening(self, a, n, s, e, z0, w, h, cell):
        """An atlas picture on the wall at a + s e (frame u, v), facing n (never mirrored)."""
        F, A = self.F, self.A
        r = np.array([-n[1], n[0]])                          # the right hand of one looking at the wall
        c = a + s * e + 0.02 * n
        p0, p1 = c - r * w / 2, c + r * w / 2
        Pw = [F.W(p0[0], p0[1], z0), F.W(p1[0], p1[1], z0), F.W(p1[0], p1[1], z0 + h), F.W(p0[0], p0[1], z0 + h)]
        self.d.quad("mp_edmc_atlas", Pw, np.array([n[0], n[1], 0.0]), A.uv(cell), (255, 255, 255))

    def _facade(self, poly, z_top, storeys, skip=None, inner_z=None, roundw=False):
        m, d = self.m, self.d
        WHITE = tint((236, 234, 228))
        P = np.asarray(poly.exterior.coords)[:-1]
        area = 0.5 * np.sum(P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1])
        h = (z_top - self.GF - 0.5) / storeys
        for i in range(len(P)):
            a, b = P[i], P[(i + 1) % len(P)]
            e = b - a
            L = np.linalg.norm(e)
            if L < 1e-3:
                continue
            e = e / L
            n = np.array([e[1], -e[0]]) if area > 0 else np.array([-e[1], e[0]])
            mid = (a + b) / 2
            inner = skip is not None and skip.distance(__import__("shapely").Point(mid + 0.3 * n)) < 1e-6
            if inner and inner_z is None:
                continue                                      # hidden inside the taller block
            z0 = inner_z if inner else self.GF - 1.2
            m.wall("mp_edmc_plaster", a, b, z0, z_top, n, WHITE, tile=2.0)
            if inner:
                continue
            d.wall("mp_edmc_plaster", a + 0.01 * n, b + 0.01 * n, self.GF - 0.4, self.GF + 0.35, n, tint((96, 98, 100)),
                   tile=2.0)
            k = int((L - 1.0) // 3.0)
            if roundw:                                        # the drum: a tall window every 2.4 m round it
                if i % max(1, int(round(2.4 / L))) == 0:
                    for f in range(storeys):
                        self._opening(a, n, L / 2, e, self.GF + 0.15 + f * h + 0.5, 1.0, 1.9, "cdoor")
                continue
            if k < 1:
                continue
            garden = n[1] < 0.3                               # south-east and south-west faces take the balconies
            for j in range(k):
                sj = (L - (k - 1) * 3.0) / 2 + 3.0 * j
                for f in range(storeys):
                    zf = self.GF + 0.15 + f * h
                    if garden and f > 0 and j % 2 == 0:
                        self._opening(a, n, sj, e, zf, 1.1, 2.3, "cdoor")
                        q0, q1 = a + (sj - 0.75) * e, a + (sj + 0.75) * e
                        Pw = lambda p, z: self.F.W(p[0], p[1], z)
                        o0, o1 = q0 + 1.2 * n, q1 + 1.2 * n
                        m.quad("mp_edmc_metal", [Pw(q0, zf - 0.02), Pw(q1, zf - 0.02), Pw(o1, zf - 0.02), Pw(o0, zf - 0.02)],
                               np.array([0, 0, 1.0]), [(0, 0), (1, 0), (1, 1), (0, 1)], (206, 206, 202))
                        m.quad("mp_edmc_metal", [Pw(q0, zf - 0.24), Pw(o0, zf - 0.24), Pw(o1, zf - 0.24), Pw(q1, zf - 0.24)],
                               np.array([0, 0, -1.0]), [(0, 0), (1, 0), (1, 1), (0, 1)], (206, 206, 202))
                        m.quad("mp_edmc_metal", [Pw(o0, zf - 0.24), Pw(o1, zf - 0.24), Pw(o1, zf - 0.02), Pw(o0, zf - 0.02)],
                               np.array([n[0], n[1], 0.0]), [(0, 0), (1, 0), (1, 1), (0, 1)], (206, 206, 202))
                        # the glass balustrade (seen from outside and inside) and its rail
                        for nn in (n, -n):
                            d.quad("mp_edmc_metal", [Pw(o0, zf), Pw(o1, zf), Pw(o1, zf + 1.0), Pw(o0, zf + 1.0)],
                                   np.array([nn[0], nn[1], 0.0]), [(0, 0), (1, 0), (1, 1), (0, 1)], (118, 138, 146))
                        d.tube("mp_edmc_metal", [Pw(o0, zf + 1.02), Pw(o1, zf + 1.02)], 0.03, (180, 182, 184), k=4)
                    else:
                        self._opening(a, n, sj, e, zf + 0.85, 1.6, 1.5, "cwin")

    def _roof(self, poly, z):
        m = self.m
        m.coping("mp_edmc_metal", np.asarray(poly.exterior.coords)[:-1], z - 0.05, z + 0.35, 0.25, COPING)
        m.lid("mp_edmc_roof", poly.buffer(-0.25, join_style=2), z + 0.04, (255, 255, 255), tile=4.0)

    def build(self):
        n = max(1, int((self.ZR - self.GF - 0.3) // 2.75))
        self._facade(self.pg, self.ZR, n, skip=self.drum if self.DRUM else None,
                     inner_z=self.DRUM[3] if self.DRUM else None)
        self._roof(self.pg, self.ZR)
        c = self.pg.representative_point()
        self.m.box("mp_edmc_metal", c.x - 1.4, c.x + 1.4, c.y - 1.4, c.y + 1.4, self.ZR, self.ZR + 1.3, (210, 210, 206),
                   skip=("-z",))                              # the lift's housing
        if self.DRUM:
            import shapely
            zr = self.DRUM[3]
            nd = max(1, int((zr - self.GF - 0.3) // 2.75))
            drum = shapely.Polygon(np.asarray(self.drum.exterior.coords)[::-1])
            self._facade(drum, zr, nd, skip=self.pg, roundw=True)
            self._roof(drum, zr)

    def cut(self, c):
        import shapely
        from shapely import contains_xy
        u, v = self.F.uv(c)
        pg = self.pg.union(self.drum) if self.DRUM else self.pg
        # 1.8 m: the old balconies and their flower boxes stand out from the walls
        return contains_xy(pg.buffer(1.8, join_style=2), u, v) & (c[..., 2] < self.ZR + 3) & (c[..., 2] > 270.0)


class CondominioSud(Condominio):
    OUTLINE = ((1691.2, -763.86), (1698.55, -753.25), (1710.36, -761.74), (1712.28, -759.01), (1716.43, -761.87),
               (1714.5, -764.73), (1726.5, -772.55), (1719.16, -783.16))
    ZR = 286.05
    GF = 277.3


class CondominioMezzo(Condominio):
    OUTLINE = ((1708.53, -739.08), (1715.86, -728.74), (1721.8, -733.22), (1723.69, -730.59), (1727.85, -733.52),
               (1726.06, -736.09), (1732.61, -740.45), (1725.22, -750.88))
    ZR = 285.8
    GF = 277.3


class CondominioNord(Condominio):
    OUTLINE = ((1722.39, -712.57), (1729.83, -701.85), (1736.09, -706.35), (1737.83, -703.83), (1739.59, -700.72),
               (1736.9, -698.73), (1742.2, -687.3), (1748.8, -692.3), (1749.0, -695.7), (1748.47, -697.36),
               (1740.41, -709.34), (1744.73, -712.18), (1740.79, -725.32))
    ZR = 286.2
    GF = 277.2
    DRUM = (1742.24, -694.39, 6.9, 284.9)     # a circle fitted to the survey's roof edge


BUILDINGS = (Coop, Rustico, Rimessa, CondominioSud, CondominioMezzo, CondominioNord)


# ------------------------------------------------------------------ the step
def edifici_mcd_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    rel = f"art/shapes/{GROUP}"
    shape, dshape = f"{lv}/{rel}/edifici_mcd.dae", f"{lv}/{rel}/edifici_mcd_decor.dae"
    if shape in zi.NameToInfo:
        print("edifici_mcd: the level has the buildings already, nothing done", flush=True)
        return 0
    files, A = textures()
    blds = [B(A) for B in BUILDINGS]
    new_files, stats = {}, {"removed": {}}
    gone, drop = set(), {}

    def rule(c):
        r = np.zeros(c.shape[:-1], bool)
        for b in blds:
            r |= b.cut(c)
        return r

    centres = [b.centre() for b in blds]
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
            if any(abs(x) > 1e-6 for x in (o.get("rotationMatrix") or [1, 0, 0, 0, 1, 0, 0, 0, 1])[1:4]):
                continue
            pos = np.asarray(o.get("position", [0, 0, 0]), np.float64)
            s = zi.read(sn).decode("utf-8")
            V = optimize_level.parse(s)[0] + pos
            if not any((np.hypot(V[:, 0] - c[0], V[:, 1] - c[1]) < 70).any() for c in centres):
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
    stats["objects_dropped"] = sorted(g.rsplit("/", 1)[1] for g in gone)
    print("edifici_mcd: old pieces removed %s, emptied shapes dropped %s" % (stats["removed"], stats["objects_dropped"]),
          flush=True)
    m_all, d_all = dr.Mesh(), dr.Mesh()
    for b in blds:
        b.build()
        for src, dst in ((b.m, m_all), (b.d, d_all)):
            for mat, L in src.parts.items():
                D = dst.parts.setdefault(mat, ([], [], [], []))
                for k in range(4):
                    D[k].extend(L[k])
    tmpd = os.path.join(os.environ.get("TEMP", "/tmp"), f"edmc_{os.getpid()}")
    os.makedirs(tmpd, exist_ok=True)
    for fn, im in files.items():
        p = os.path.join(tmpd, fn)
        im.save(p)
        new_files[f"{lv}/{rel}/{fn}"] = open(p, "rb").read()
    c = np.mean(centres, 0)
    origin = np.array([c[0], c[1], 277.0])
    items = []
    for mesh, sp, name, col in ((m_all, shape, "edifici_mcd", True), (d_all, dshape, "edifici_mcd_decor", False)):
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
    print("edifici_mcd: %d + %d triangles, written in %.0f s" % (stats["triangles_edifici_mcd"],
          stats["triangles_edifici_mcd_decor"], time.time() - t0), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(stats, open(report, "w"), indent=1)
    return 0
