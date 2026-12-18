"""Hotel Villa del Sole (garni), Ponte Tresa, Via Purasca 15: the hotel's pool terrace and roofs by hand (v3.2,
2026-12-18, michi: "fai tutti quelli che mi hai proposto, 1 thread per edificio").

No open street photo shows the hotel: Mapillary, Panoramax and Wikimedia Commons have nothing on Via Purasca in
front of it (site_photos.py found one Panoramax picture, 385 m away in Italy), Google Street View is out (its terms).
So everything here is measured on the SWISSIMAGE orthophoto 2024 (beamng/verifica/hotel_sole, foto_hotel_sole.yml)
and on the survey buildings the level already has, which fit the photo within a few decimetres:

- the swimming pool: 14.1 x 5.3 m of water (blue in the photo, a minimum-area rectangle of its pixels) at the foot
  of the hotel's low wing, on a paved terrace 20 x 9 m that stands over the slope on a stone retaining wall, with a
  glass balustrade on its three free sides, a planted strip along the wing, seven sun loungers and two umbrellas
  on its south-west side (the photo shows them there);
- the solar modules: a row of 17 along the wing's flat roof and the three fields on the main house's roof, laid
  where the photo shows them (blue-grey cells, b - r over the tiles), each module 1.05 x 1.75 m on the roof plane
  of the survey building under it (tilted 12 degrees towards the pool on the flat roof);
- the main house's roof is brown clay tiles in the photo, the survey (facades.roof_kind) took it for grey metal:
  those faces move to bld_roof_tegole (their vertex colours, the photo's roof colour, stay);
- the hotel's road sign at the drive from Via Purasca (white panel, the sun, "Hotel Villa del Sole - garni"), the
  real name (a hotel is no brand: shopfronts.py would have turned a vowel, as for every independent name);
- loungers on the garden lawn by the villa, where the photo shows them.

The level's ground there is a flat terrace at 328.4 m (the DTM smooths the old terrace): the terrain under the
terrace is lowered under the deck, and under the pool under its floor (the terrain would show through the water),
and the forest items (lawn tufts, shrubs) standing in the terrace go. shopfronts.py leaves the hotel's OSM point out
(shopfronts.HANDMADE) and the sign it laid on a built level is cut out.

Everything is placed in a frame along the pool: u along its long side (azimuth 131.6 deg, towards the main house),
v across it towards the wing and the road (azimuth 41.6 deg), z up; the frame is right-handed.

A finishing step (after negozi_magliaso, before lod); alone: python build_level.py --finish hotel_sole. Not idempotent
(it refuses a level that has the shapes already).
"""
import json, math, os, re, time, zipfile
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import bng
import da_renato as dr
from config import LEVEL_NAME

GROUP = "hotel_sole"
OSM_ID = "n829908710"                               # tourism=hotel "Villa del Sole" (osm_pois)
SIGN_NAME = "Villa del Soli"                        # the level's parody of the name (shopfronts.parody_name; michi: every
                                                    # company name a parody, 2026-12-18)
O = np.array([-1041.72, -2296.65])                  # the pool's middle (level coordinates)
AZ = math.radians(131.6)
T = np.array([math.sin(AZ), math.cos(AZ)])          # along the pool, towards the main house (south-east)
N = np.array([-T[1], T[0]])                         # across, towards the wing and the road (north-east)

POOL = (7.05, 2.63)                                 # half length, half width of the water
DECK = (-9.2, 11.1, -5.1, 2.9)                      # u0, u1, v0, v1 of the paved terrace
PLANTER = (-9.2, 11.1, 2.9, 3.75)                   # the planted strip between the terrace and the wing's face
Z_DECK = 328.75                                     # terrace top (the wing's foot on the pool side is 328.6)
Z_WATER = Z_DECK - 0.15
Z_FLOOR = Z_DECK - 1.55
COPING = 0.32
GAP = (1.4, 2.9)                                    # v of the opening in the north-west balustrade (the garden path)

# solar modules (frame centres), measured on the orthophoto: rows of (v, first u, count), pitch 1.07 x 1.77 m
PV_W, PV_L, PV_PU = 1.05, 1.75, 1.07
PV_WING = [(6.10, -7.72, 17)]
PV_MAIN = [(-1.02, 23.77, 5), (0.75, 17.35, 12), (0.75, 35.54, 7), (2.52, 18.42, 11), (2.52, 35.54, 5),
           (4.29, 17.35, 12), (6.06, 21.63, 8), (7.83, 23.77, 5), (7.83, 32.33, 2)]
PV_WING_TILT = math.radians(12.0)
# the main house's roof (level coordinates), retagged from metal to clay tiles
MAIN_ROOF = [(-1031.5, -2307.5), (-1024.5, -2297.3), (-1010.5, -2306.8), (-1005.5, -2307.5), (-1002.5, -2320.5),
             (-1008.5, -2326.0), (-1021.5, -2317.5)]
SIGN = (-1012.0, -2301.0)                           # the road sign at the drive (level coordinates)
GARDEN_LOUNGERS = [(-1051.1, -2269.3), (-1049.8, -2269.3), (-1049.9, -2279.4), (-1050.3, -2280.9),
                   (-1045.6, -2278.2), (-1047.4, -2283.2), (-1047.2, -2284.6)]

PAVING = (214, 200, 176)
STONE = (150, 146, 140)
WHITE = (240, 240, 236)
STEEL = (170, 172, 174)
INTER_B = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
INTER_M = "/usr/share/fonts/opentype/inter/Inter-Medium.otf"


def W(u, v, z):
    u, v, z = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float), np.asarray(z, float))
    xy = O + u[..., None] * T + v[..., None] * N
    return np.concatenate([xy, z[..., None]], -1)


def frame(P):
    d = np.asarray(P, float)[..., :2] - O
    return d @ T, d @ N


# the frame is right-handed: a viewer in front of a face looks along -normal, his right is normal x up
RIGHT = {"+v": (-1.0, 0.0), "-v": (1.0, 0.0), "+u": (0.0, 1.0), "-u": (0.0, -1.0)}
NORM = {"+v": (0, 1, 0), "-v": (0, -1, 0), "+u": (1, 0, 0), "-u": (-1, 0, 0)}


class Mesh(dr.Mesh):
    """da_renato's mesh in this site's frame (face and poly_flat read the module's W, T, N)."""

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
        for i in range(1, len(pts) - 1):
            P = [W(p[0], p[1], z) for p in (pts[0], pts[i], pts[i + 1])]
            self.tri(mat, P, (0, 0, 1 if up else -1), [(p[0] / tile, p[1] / tile) for p in (pts[0], pts[i], pts[i + 1])], col)

    def rect(self, mat, u0, u1, v0, v1, z, col, tile=1.0, up=True):
        self.poly_flat(mat, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], z, up, col, tile)

    def wall(self, mat, a, b, z0, z1, out, col, tile=1.0):
        self.face(mat, (a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1), (out[0], out[1], 0), col, tile)

    def sign(self, mat, cu, cv, z0, w, h, facing, A, cell, off=0.0, col=(255, 255, 255)):
        r = np.array(RIGHT[facing])
        nf = NORM[facing]
        c = np.array([cu, cv]) + off * np.array(nf[:2])
        a, b = c - r * w / 2, c + r * w / 2
        self.face(mat, (a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z0 + h), (a[0], a[1], z0 + h), nf, col,
                  uvs=A.uv(cell))


# ------------------------------------------------------------------ ground and roofs of the level
class Terrain:
    def __init__(self, zi, lv):
        blk = None
        for l in zi.read(f"{lv}/main/MissionGroup/level_objects/terrain/items.level.json").decode("utf-8").splitlines():
            if l.strip():
                o = json.loads(l)
                if o.get("class") == "TerrainBlock":
                    blk = o
        self.x0, self.y0, self.z0 = (float(v) for v in blk["position"])
        self.maxh = float(blk["maxHeight"])
        self.sq = float(blk.get("squareSize", 1))
        self.name = f"{lv}/theTerrain.ter"
        self.data = zi.read(self.name)
        self.n = int(np.frombuffer(self.data[1:5], "<u4")[0])
        self.q = np.frombuffer(self.data, "<u2", self.n * self.n, 5).reshape(self.n, self.n).copy()

    def H(self):
        return self.z0 + self.q.astype(np.float64) / 65535.0 * self.maxh

    def at(self, x, y):
        fx, fy = (x - self.x0) / self.sq, (y - self.y0) / self.sq
        c, r = int(fx), int(fy)
        a, b = fx - c, fy - r
        h = self.z0 + self.q[r:r + 2, c:c + 2].astype(np.float64) / 65535.0 * self.maxh
        return float((h[0, 0] * (1 - a) + h[0, 1] * a) * (1 - b) + (h[1, 0] * (1 - a) + h[1, 1] * a) * b)

    def uv(self, u, v):
        x, y = W(u, v, 0)[:2]
        return self.at(x, y)

    def lower(self):
        """Terrain under the terrace to just under its top, under the pool (and 2.3 m round it) under its floor, and
        a level strip at the foot of the three free walls. Returns the number of vertices changed."""
        u0, u1, v0, v1 = DECK[0], DECK[1], DECK[2], PLANTER[3]
        P = W(np.array([u0, u1, u1, u0]), np.array([v0, v0, v1, v1]), 0)
        m = 4
        c0, c1 = int((P[:, 0].min() - self.x0) / self.sq) - m, int((P[:, 0].max() - self.x0) / self.sq) + m + 1
        r0, r1 = int((P[:, 1].min() - self.y0) / self.sq) - m, int((P[:, 1].max() - self.y0) / self.sq) + m + 1
        rr, cc = np.mgrid[r0:r1, c0:c1]
        x, y = self.x0 + cc * self.sq, self.y0 + rr * self.sq
        u, v = frame(np.stack([x, y], -1))
        inside = (u > u0) & (u < u1) & (v > v0) & (v < v1)
        # every vertex of a terrain square that can reach into the basin (a square diagonal round it, 2.3 m) goes
        # under its floor, also those under the wing beside the planter: with 1.6 m the squares from the wing's
        # ground (329.5) down to the pool came through the basin's side wall as grey pyramids in the water
        pool = (np.abs(u) < POOL[0] + 2.3) & (np.abs(v) < POOL[1] + 2.3)
        h = self.z0 + self.q[rr, cc].astype(np.float64) / 65535.0 * self.maxh
        tgt = np.where(inside, np.where(pool, Z_FLOOR - 0.3, Z_DECK - 0.1), np.inf)
        tgt = np.where(pool & ~inside & (v >= v1), Z_FLOOR - 0.3, tgt)
        strip = np.full(h.shape, np.inf)
        # At the foot of a free wall the terrain squares cross its face. On this slope (1 m per square) the vertices
        # just outside and those inside differ by a metre or more whatever height the inside takes, and the ground
        # meets the face as a row of teeth. So the ground one square out and one square in is set to one height
        # along the wall: the median of the outside vertices within 1.6 m, over 4.5 m of wall.
        for d, s, (s0, s1) in ((u0 - u, v, (v0, v1)), (v0 - v, u, (u0, u1)), (u - u1, v, (v0, v1))):
            band = (d > -2.4) & (d < 1.6) & (s > s0 - 1.6) & (s < min(s1 + 1.6, v1 - 0.5))
            out = band & (d >= 0) & ~inside
            if not out.any():
                continue
            g = np.array([np.median(h[out & (np.abs(s - t) < 2.25)]) if (out & (np.abs(s - t) < 2.25)).any()
                          else np.inf for t in s[band]])
            strip[band] = np.minimum(strip[band], g)
        has = np.isfinite(strip)
        tgt = np.where(has & inside, np.minimum(tgt, strip - 0.05), tgt)
        tgt = np.where(has & ~inside, strip, tgt)
        lower_only = inside | (pool & (v >= v1))
        ch = np.isfinite(tgt) & (np.abs(h - tgt) > 0.01) & (lower_only & (h > tgt) | ~lower_only)
        self.q[rr[ch], cc[ch]] = np.clip(np.floor((tgt[ch] - self.z0) / self.maxh * 65535.0), 0, 65535).astype("<u2")
        return int(ch.sum())

    def bytes(self):
        out = self.data[:5] + self.q.astype("<u2").tobytes() + self.data[5 + 2 * self.n * self.n:]
        assert len(out) == len(self.data)
        return out


def _geom0(s):
    """Vertices and (material, triangles) of the first geometry of a DAE (the near level after lod)."""
    g = re.search(r'<geometry id="([^"]+)".*?</geometry>', s, re.S)
    gid = g.group(1)
    G = g.group(0)
    V = np.array(re.search(r'<float_array id="%s-pa"[^>]*>([^<]*)</float_array>' % re.escape(gid), G).group(1).split(),
                 np.float64).reshape(-1, 3)
    out = []
    for b in re.finditer(r'<triangles material="([^"]+)" count="(\d+)">(.*?)<p>([^<]*)</p>', G, re.S):
        st = len(re.findall(r'<input ', b.group(3)))
        out.append((b.group(1), np.array(b.group(4).split(), np.int64).reshape(-1, 3, st)[:, :, 0]))
    return V, out


class Roofs:
    """The roof faces of the level's buildings round the hotel: height of the roof over a point."""

    def __init__(self, tris):
        self.T = np.asarray(tris, np.float64).reshape(-1, 3, 3)

    def z(self, x, y):
        T = self.T
        a, b, c = T[:, 0, :2], T[:, 1, :2], T[:, 2, :2]
        v0, v1, v2 = b - a, c - a, np.array([x, y]) - a
        d = v0[:, 0] * v1[:, 1] - v0[:, 1] * v1[:, 0]
        ok = np.abs(d) > 1e-9
        d = np.where(ok, d, 1.0)
        l1 = (v2[:, 0] * v1[:, 1] - v2[:, 1] * v1[:, 0]) / d
        l2 = (v0[:, 0] * v2[:, 1] - v0[:, 1] * v2[:, 0]) / d
        inside = ok & (l1 >= -1e-6) & (l2 >= -1e-6) & (l1 + l2 <= 1 + 1e-6)
        if not inside.any():
            return None
        zz = T[:, 0, 2] + l1 * (T[:, 1, 2] - T[:, 0, 2]) + l2 * (T[:, 2, 2] - T[:, 0, 2])
        return float(zz[inside].max())


# ------------------------------------------------------------------ textures
def textures():
    rng = np.random.default_rng(1531)
    A = dr.Atlas(1024)
    # the road sign (2.4 x 1.2 m): white, a yellow sun, the name
    sw, sh = 960, 480
    im = Image.new("RGBA", (sw, sh), (247, 247, 243, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, sw - 1, sh - 1], outline=(180, 150, 60), width=10)
    cx, cy, r = 150, 200, 78
    for k in range(12):
        a = 2 * math.pi * k / 12
        d.polygon([(cx + (r + 12) * math.cos(a - 0.12), cy + (r + 12) * math.sin(a - 0.12)),
                   (cx + (r + 58) * math.cos(a), cy + (r + 58) * math.sin(a)),
                   (cx + (r + 12) * math.cos(a + 0.12), cy + (r + 12) * math.sin(a + 0.12))], fill=(244, 178, 30))
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(250, 196, 40))
    dr._ctext(d, (300, 60, 930, 140), "HOTEL", dr._font(INTER_M, 70), (120, 96, 40), spacing=14)
    dr._ctext(d, (300, 150, 930, 290), SIGN_NAME, dr._font(INTER_B, 104), (60, 56, 50))
    dr._ctext(d, (300, 300, 930, 360), "garni", dr._font(INTER_M, 54), (120, 96, 40))
    d.line([(40, 400), (sw - 40, 400)], fill=(200, 170, 80), width=4)
    dr._ctext(d, (0, 410, sw, 470), "Via Purasca 15  \u00b7  piscina  \u00b7  parcheggio", dr._font(INTER_M, 34), (90, 86, 80))
    A.put("sign", im)
    files = {"t_sole_atlas.png": A.im}
    n = 512
    y, x = np.mgrid[0:n, 0:n]

    def noise(scale, amp, seed):
        r = np.random.default_rng(seed)
        g = r.standard_normal((n // scale + 2, n // scale + 2))
        im = Image.fromarray(((g - g.min()) / np.ptp(g) * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC)
        return (np.asarray(im, np.float32) / 255 - 0.5) * 2 * amp

    # travertine slabs 60 x 40 cm, 2.4 m a tile (4 x 6 slabs), light joints
    pav = np.zeros((n, n, 3), np.float32)
    sx, sy = n // 4, n // 6
    slab = (x // sx) * 7 + (y // sy) * 3
    tone = np.random.default_rng(3).normal(0, 7, 64)[slab % 64]
    vein = noise(16, 6, 4) + 4 * np.sin((x + noise(32, 40, 5)) / 6.0)
    for k, c in enumerate((226, 216, 196)):
        pav[..., k] = c + tone + vein * 0.5 + rng.normal(0, 3, (n, n))
    pav[((x % sx) < 2) | ((y % sy) < 2)] *= 0.86
    files["t_sole_paving.png"] = Image.fromarray(np.clip(pav, 0, 255).astype(np.uint8))
    # the pool's mosaic: 2.5 cm tiles, light blue, 1 m a tile; a dark blue band at the waterline lives in the uvs
    m = 512
    yy, xx = np.mgrid[0:m, 0:m]
    cell = (xx // 12.8).astype(int) * 41 + (yy // 12.8).astype(int)
    blues = np.array([[118, 186, 214], [104, 174, 206], [132, 196, 222], [96, 164, 198]], np.float32)
    mo = blues[np.random.default_rng(7).integers(0, 4, 41 * 41 + 50)[cell]]
    grout = ((xx % 12.8) < 1.4) | ((yy % 12.8) < 1.4)
    mo[grout] = [222, 230, 232]
    files["t_sole_pooltile.png"] = Image.fromarray(np.clip(mo, 0, 255).astype(np.uint8))
    # the water's colour (clear, a little turquoise)
    files["t_sole_water.png"] = Image.new("RGB", (8, 8), (120, 200, 214))
    # rough grey stone of the retaining wall (1.5 m a tile): coursed blocks
    st = np.zeros((n, n, 3), np.float32)
    row = y // 64
    bx = (x + (row % 2) * 48) // 96
    blk = np.random.default_rng(9).normal(0, 12, 64 * 8)[(row * 8 + bx) % 512]
    for k, c in enumerate((168, 164, 156)):
        st[..., k] = c + blk + noise(8, 8, 10) + rng.normal(0, 5, (n, n))
    st[((y % 64) < 4) | (((x + (row % 2) * 48) % 96) < 4)] *= 0.55
    files["t_sole_stone.png"] = Image.fromarray(np.clip(st, 0, 255).astype(np.uint8))
    files["t_sole_white.png"] = Image.new("RGB", (8, 8), (255, 255, 255))
    gl = np.zeros((32, 32, 3), np.float32) + [196, 214, 210]
    files["t_sole_glass.png"] = Image.fromarray(gl.astype(np.uint8))
    # a solar module: 6 x 10 dark blue cells, silver frame (texture over one module)
    pw, ph = 192, 320
    pv = np.zeros((ph, pw, 3), np.float32) + [26, 34, 58]
    py, px = np.mgrid[0:ph, 0:pw]
    pv += np.linspace(16, -4, ph)[:, None, None]
    pv[((px - 6) % 30 < 2) | ((py - 6) % 30.8 < 2)] = [140, 146, 156]
    pv[(px < 6) | (px >= pw - 6) | (py < 6) | (py >= ph - 6)] = [186, 190, 194]
    files["t_sole_pv.png"] = Image.fromarray(np.clip(pv, 0, 255).astype(np.uint8))
    lf = np.clip(170 + noise(6, 60, 8) + rng.normal(0, 25, (n, n)), 40, 255)
    files["t_sole_leaf.png"] = Image.fromarray(np.repeat(lf[..., None], 3, -1).astype(np.uint8))
    soil = np.clip(np.stack([96 + noise(8, 14, 11), 78 + noise(8, 12, 11), 60 + noise(8, 10, 11)], -1)
                   + rng.normal(0, 8, (n, n, 1)), 0, 255)
    files["t_sole_soil.png"] = Image.fromarray(soil.astype(np.uint8))
    return files, A


PAVING_MEAN, STONE_MEAN = 212.0, 150.0


# ------------------------------------------------------------------ the new meshes
class Site:
    def __init__(self, ter, roofs, A):
        self.g = ter
        self.roofs = roofs
        self.A = A
        self.m = Mesh()          # with collision
        self.d = Mesh()          # decor, no collision
        self.rng = np.random.default_rng(1966)
        self.stats = {}

    # -- the terrace and the pool
    def terrace(self):
        m, d = self.m, self.d
        u0, u1, v0, v1 = DECK
        pu, pv = POOL
        P = lambda rgb: dr.tint(rgb, PAVING_MEAN)
        S = lambda rgb: dr.tint(rgb, STONE_MEAN)
        # the deck round the pool (four strips), coping round the water and along the outer edges
        z = Z_DECK
        tile = 2.4
        for a, b, c, e in ((u0, u1, v0, -pv - COPING), (u0, u1, pv + COPING, v1),
                           (u0, -pu - COPING, -pv - COPING, pv + COPING), (pu + COPING, u1, -pv - COPING, pv + COPING)):
            m.rect("mp_sole_paving", a, b, c, e, z, P((255, 255, 255)), tile)
        cp = (236, 234, 228)
        for a, b, c, e in ((-pu - COPING, pu + COPING, -pv - COPING, -pv), (-pu - COPING, pu + COPING, pv, pv + COPING),
                           (-pu - COPING, -pu, -pv, pv), (pu, pu + COPING, -pv, pv)):
            m.rect("mp_sole_paving", a, b, c, e, z + 0.02, P(cp), 1.0)
        # the coping's edges
        m.wall("mp_sole_paving", (-pu - COPING, -pv - COPING), (pu + COPING, -pv - COPING), z, z + 0.02, (0, -1), P(cp))
        m.wall("mp_sole_paving", (pu + COPING, pv + COPING), (-pu - COPING, pv + COPING), z, z + 0.02, (0, 1), P(cp))
        m.wall("mp_sole_paving", (-pu - COPING, pv + COPING), (-pu - COPING, -pv - COPING), z, z + 0.02, (-1, 0), P(cp))
        m.wall("mp_sole_paving", (pu + COPING, -pv - COPING), (pu + COPING, pv + COPING), z, z + 0.02, (1, 0), P(cp))
        # the basin: walls facing in, floor, water
        zc = z + 0.02
        m.wall("mp_sole_pool", (pu, -pv), (-pu, -pv), Z_FLOOR, zc, (0, 1), (255, 255, 255), 1.0)
        m.wall("mp_sole_pool", (-pu, pv), (pu, pv), Z_FLOOR, zc, (0, -1), (255, 255, 255), 1.0)
        m.wall("mp_sole_pool", (-pu, -pv), (-pu, pv), Z_FLOOR, zc, (1, 0), (255, 255, 255), 1.0)
        m.wall("mp_sole_pool", (pu, pv), (pu, -pv), Z_FLOOR, zc, (-1, 0), (255, 255, 255), 1.0)
        m.rect("mp_sole_pool", -pu, pu, -pv, pv, Z_FLOOR, (255, 255, 255), 1.0)
        # a dark blue line along the floor's middle and a band at the waterline
        d.rect("mp_sole_white", -pu + 1.0, pu - 1.0, -0.12, 0.12, Z_FLOOR + 0.01, (40, 70, 130))
        for a, b, out in (((pu, -pv), (-pu, -pv), (0, 1)), ((-pu, pv), (pu, pv), (0, -1)),
                          ((-pu, -pv), (-pu, pv), (1, 0)), ((pu, pv), (pu, -pv), (-1, 0))):
            o = np.array(out, float) * 0.01
            d.wall("mp_sole_white", np.add(a, o), np.add(b, o), Z_WATER - 0.12, Z_WATER + 0.04, out, (36, 66, 120))
        d.rect("mp_sole_water", -pu, pu, -pv, pv, Z_WATER, (255, 255, 255), 4.0)
        # the retaining wall round the free sides, down into the ground
        def foot(a, b):
            return min(self.g.uv(*(np.add(a, (np.subtract(b, a)) * t))) for t in np.linspace(0, 1, 12)) - 0.4
        corners = [(u0, v1), (u0, v0), (u1, v0), (u1, v1)]
        for (a, b), out in zip(zip(corners[:-1], corners[1:]), ((-1, 0), (0, -1), (1, 0))):
            zb = foot(a, b)
            m.wall("mp_sole_stone", a, b, zb, z - 0.08, out, S((255, 255, 255)), 1.5)
            o = np.array(out, float) * 0.04
            m.wall("mp_sole_paving", np.add(a, o), np.add(b, o), z - 0.1, z + 0.06, out, P(cp), 1.0)
        m.rect("mp_sole_paving", u0 - 0.04, u1 + 0.04, v0 - 0.04, v0 + 0.3, z + 0.06, P(cp), 1.0)
        m.rect("mp_sole_paving", u0 - 0.04, u0 + 0.3, v0 + 0.3, v1, z + 0.06, P(cp), 1.0)
        m.rect("mp_sole_paving", u1 - 0.3, u1 + 0.04, v0 + 0.3, v1, z + 0.06, P(cp), 1.0)
        self.stats["terrace_wall_foot_min"] = round(min(foot(a, b) for a, b in zip(corners[:-1], corners[1:])), 2)
        # the planted strip along the wing: a granite kerb, soil, shrubs
        a0, a1, b0, b1 = PLANTER
        G = (196, 192, 186)
        m.box("mp_sole_paving", a0 + 0.3, a1 - 0.3, b0, b0 + 0.12, z, z + 0.35, P(G), skip=("-z",))
        m.rect("mp_sole_soil", a0 + 0.3, a1 - 0.3, b0 + 0.12, b1 + 0.25, z + 0.28, (255, 255, 255), 1.0)   # into the wall
        for u in np.arange(a0 + 1.0, a1 - 0.6, 1.6):
            r = 0.45 + 0.15 * self.rng.random()
            vv = (b0 + b1) / 2 + 0.1 * self.rng.standard_normal()
            self.d.blob("mp_sole_leaf", W(u + 0.3 * self.rng.standard_normal(), vv, z + 0.28 + r * 0.6),
                        (r, r * 0.8, r * 0.9), (62, 96, 48), self.rng)
        self.balustrade()
        # loungers and umbrellas on the south-west side of the pool
        for u in (-6.0, -4.2, -2.4, -0.6, 1.2, 3.0, 4.8):
            self.lounger(u, -3.9, Z_DECK, along="v", head=+1)
        for u in (-3.3, 3.9):
            self.umbrella(u, -4.55, Z_DECK, 1.25)

    def balustrade(self):
        """Glass panels 1 m high on the terrace's three free sides, steel posts and a top rail; an opening at the
        north-west end by the wing (the garden path)."""
        u0, u1, v0, v1 = DECK
        z = Z_DECK + 0.06
        inset = 0.12
        runs = [((u0 + inset, v1), (u0 + inset, GAP[1])), ((u0 + inset, GAP[0]), (u0 + inset, v0 + inset)),
                ((u0 + inset, v0 + inset), (u1 - inset, v0 + inset)), ((u1 - inset, v0 + inset), (u1 - inset, v1))]
        nglass = 0
        for a, b in runs:
            a, b = np.array(a, float), np.array(b, float)
            L = float(np.linalg.norm(b - a))
            if L < 0.3:
                continue
            k = max(1, int(round(L / 1.5)))
            e = (b - a) / L
            out = np.array([e[1], -e[0]])
            for i in range(k + 1):
                p = a + e * L * i / k
                self.m.tube("mp_sole_white", [W(*p, z), W(*p, z + 1.02)], 0.025, STEEL, k=6)
            for i in range(k):
                pa = a + e * (L * i / k + 0.04)
                pb = a + e * (L * (i + 1) / k - 0.04)
                for side in (1, -1):         # both faces (the glass is seen from the terrace and from below)
                    nf = out * side
                    self.d.wall("mp_sole_glass", pa + nf * 0.006, pb + nf * 0.006, z + 0.06, z + 0.98, nf,
                                (255, 255, 255), 1.0)
                nglass += 1
            self.m.tube("mp_sole_white", [W(*a, z + 1.02), W(*b, z + 1.02)], 0.03, STEEL, k=6)
        self.stats["glass_panels"] = nglass

    def lounger(self, u, v, z, along="v", head=1):
        """A white sun lounger 0.65 x 1.9 m, its back raised at the `head` end."""
        d, m = self.d, self.m
        e = np.array([0.0, 1.0]) if along == "v" else np.array([1.0, 0.0])
        s = np.array([e[1], -e[0]])
        c = np.array([u, v])

        def pt(a, b, h):
            p = c + e * a * head + s * b
            return W(p[0], p[1], h)
        # legs
        for a in (-0.85, 0.85):
            for b in (-0.28, 0.28):
                p = c + e * a * head + s * b
                m.tube("mp_sole_white", [W(p[0], p[1], z), W(p[0], p[1], z + 0.3)], 0.022, (220, 220, 216), k=5)
        # the seat (flat part) and the back (raised), 5 cm thick
        for a0, a1, h0, h1 in ((-0.95, 0.35, 0.34, 0.34), (0.35, 0.95, 0.36, 0.78)):
            P4 = [pt(a0, -0.32, z + h0), pt(a1, -0.32, z + h1), pt(a1, 0.32, z + h1), pt(a0, 0.32, z + h0)]
            n = np.cross(P4[1] - P4[0], P4[3] - P4[0])
            if n[2] < 0:
                n = -n
            d.quad("mp_sole_white", P4, n, [(0, 0), (1, 0), (1, 1), (0, 1)], WHITE)
            Q = [p - np.array([0, 0, 0.05]) for p in P4]
            d.quad("mp_sole_white", Q[::-1], -n, [(0, 0), (1, 0), (1, 1), (0, 1)], (200, 200, 196))
            mid = np.mean(P4, 0)
            for i in range(4):
                a, b = P4[i], P4[(i + 1) % 4]
                out = (a + b) / 2 - mid
                out[2] = 0
                d.quad("mp_sole_white", [Q[i], Q[(i + 1) % 4], b, a], out, [(0, 0), (1, 0), (1, 1), (0, 1)],
                       (226, 226, 222))

    def umbrella(self, u, v, z, r, k=10):
        self.m.tube("mp_sole_white", [W(u, v, z), W(u, v, z + 2.35)], 0.025, (210, 210, 206), k=6)
        self.m.box("mp_sole_stone", u - 0.25, u + 0.25, v - 0.25, v + 0.25, z, z + 0.08, (140, 140, 136))
        c = W(u, v, z + 2.45)
        pts = [W(u + r * math.cos(2 * math.pi * i / k), v + r * math.sin(2 * math.pi * i / k), z + 2.08) for i in range(k)]
        for i in range(k):
            a, b = pts[i], pts[(i + 1) % k]
            n = np.cross(b - a, c - a)
            if n[2] < 0:
                n = -n
            self.d.tri("mp_sole_white", [a, b, c], n, [(0, 0), (1, 0), (0.5, 1)], (238, 230, 210))
            self.d.tri("mp_sole_white", [a, c, b], -n, [(0, 0), (0.5, 1), (1, 0)], (200, 192, 176))

    # -- the solar modules
    def module(self, cu, cv, tilt=0.0):
        """One module centred at frame (cu, cv): on the roof under it (each corner), or on a frame tilted by `tilt`
        towards -v on a flat roof. Returns False where the roof under it is not one plane (a ridge)."""
        hu, hv = PV_W / 2, PV_L / 2
        C = [(cu - hu, cv - hv), (cu + hu, cv - hv), (cu + hu, cv + hv), (cu - hu, cv + hv)]
        zs = []
        for p in C:
            x, y = W(p[0], p[1], 0)[:2]
            zr = self.roofs.z(x, y)
            if zr is None:
                return False
            zs.append(zr)
        zs = np.array(zs)
        if abs(zs[0] + zs[2] - zs[1] - zs[3]) > 0.08:
            return False
        if tilt:
            base = zs.max() + 0.15
            zs = np.array([base, base, base + 2 * hv * math.tan(tilt), base + 2 * hv * math.tan(tilt)])
        else:
            zs = zs + 0.14
        P = [W(p[0], p[1], z) for p, z in zip(C, zs)]
        n = np.cross(P[1] - P[0], P[3] - P[0])
        if n[2] < 0:
            n = -n
        self.d.quad("mp_sole_pv", P, n, [(0, 0), (1, 0), (1, 1), (0, 1)], (255, 255, 255))
        # the frame's edges and the rails down to the roof
        Q = [p - np.array([0, 0, 0.05]) for p in P]
        for i in range(4):
            a, b = P[i], P[(i + 1) % 4]
            out = np.cross(b - a, n)
            self.d.quad("mp_sole_white", [Q[i], Q[(i + 1) % 4], b, a], -out, [(0, 0), (1, 0), (1, 1), (0, 1)], STEEL)
        if tilt:                              # the rear legs of the rack
            for p in C[2:]:
                x, y = W(p[0], p[1], 0)[:2]
                self.d.tube("mp_sole_white", [np.array([x, y, self.roofs.z(x, y)]), W(p[0], p[1], zs[2] - 0.05)],
                            0.02, STEEL, k=4)
        return True

    def solar(self):
        kept = skipped = 0
        for rows, tilt in ((PV_WING, PV_WING_TILT), (PV_MAIN, 0.0)):
            for v, u0, k in rows:
                for i in range(k):
                    if self.module(u0 + i * PV_PU, v, tilt):
                        kept += 1
                    else:
                        skipped += 1
        self.stats["pv_modules"], self.stats["pv_skipped"] = kept, skipped

    # -- the road sign and the garden
    def road_sign(self):
        u, v = frame(np.array(SIGN))
        u, v = float(u), float(v)
        z0 = min(self.g.uv(u + du, v) for du in (-1.3, 1.3)) - 0.3
        for du in (-1.1, 1.1):
            self.m.box("mp_sole_white", u + du - 0.05, u + du + 0.05, v - 0.05, v + 0.05, z0, z0 + 2.55, (236, 236, 232))
        self.m.box("mp_sole_white", u - 1.25, u + 1.25, v - 0.04, v + 0.04, z0 + 1.15, z0 + 2.4, (236, 236, 232))
        self.d.sign("mp_sole_atlas", u, v, z0 + 1.15 + 0.025, 2.4, 1.2, "+v", self.A, "sign", off=0.045)
        self.d.sign("mp_sole_atlas", u, v, z0 + 1.15 + 0.025, 2.4, 1.2, "-v", self.A, "sign", off=0.045)
        self.stats["sign_ground"] = round(z0 + 0.3, 2)

    def garden(self):
        for i, (x, y) in enumerate(GARDEN_LOUNGERS):
            u, v = frame(np.array([x, y]))
            u, v = float(u), float(v)
            z = max(self.g.uv(u + du, v + dv) for du in (-0.4, 0.4) for dv in (-1, 1)) - 0.03
            self.lounger(u + 0.0, v, z, along="u" if i % 3 else "v", head=1 if i % 2 else -1)


def materials(rel):
    L = f"/levels/{LEVEL_NAME}/{rel}"
    river = f"/levels/{LEVEL_NAME}/art/shapes/water/t_river_nm.normal.png"
    return [
        bng.material("mp_sole_paving", color_map=f"{L}/t_sole_paving.png", roughness=0.7, vert_color=True,
                     ground_type="ROCK"),
        bng.material("mp_sole_stone", color_map=f"{L}/t_sole_stone.png", roughness=0.85, vert_color=True,
                     ground_type="ROCK"),
        bng.material("mp_sole_pool", color_map=f"{L}/t_sole_pooltile.png", roughness=0.25, ground_type="ROCK"),
        bng.material("mp_sole_water", f"{L}/t_sole_water.png", river, base_color=[1.0, 1.0, 1.0, 0.45], roughness=0.04,
                     detail={"opacityFactor": 0.45},
                     extra={"translucent": True, "translucentBlendOp": "LerpAlpha", "translucentZWrite": False,
                            "castShadows": False}),
        bng.material("mp_sole_white", color_map=f"{L}/t_sole_white.png", roughness=0.5, metallic=0.2, vert_color=True,
                     ground_type="METAL"),
        bng.material("mp_sole_glass", f"{L}/t_sole_glass.png", base_color=[1.0, 1.0, 1.0, 0.22], roughness=0.05,
                     detail={"opacityFactor": 0.22}, ground_type="METAL",
                     extra={"translucent": True, "translucentBlendOp": "LerpAlpha", "translucentZWrite": False,
                            "castShadows": False}),
        bng.material("mp_sole_pv", color_map=f"{L}/t_sole_pv.png", roughness=0.15, metallic=0.5, ground_type="METAL"),
        bng.material("mp_sole_atlas", color_map=f"{L}/t_sole_atlas.png", roughness=0.5, ground_type="METAL"),
        bng.material("mp_sole_leaf", color_map=f"{L}/t_sole_leaf.png", roughness=0.9, vert_color=True,
                     ground_type="GRASS"),
        bng.material("mp_sole_soil", color_map=f"{L}/t_sole_soil.png", roughness=0.95, ground_type="DIRT"),
    ]


# ------------------------------------------------------------------ cutting and retagging the old pieces
def _in_poly(x, y, poly):
    import shapely
    return shapely.contains_xy(shapely.Polygon(poly), x, y)


def cut_rule(c):
    """Nothing of the buildings is cut: the survey shapes fit the photo."""
    return np.zeros(len(c), bool)


def cut_shopfront(c):
    """The parody sign shopfronts.py laid for the hotel's OSM point (by the wing's north-west end)."""
    return np.hypot(c[..., 0] + 1035.5, c[..., 1] + 2290.0) < 4.0


def cut_skin(c):
    """The terrain skin's banks under the terrace (the DTM smears the old retaining wall into a slope): their rock
    stood up through the pool's floor."""
    return in_terrace(c, 1.0) & (c[..., 2] < Z_DECK + 0.5)


def retag_rule(c):
    return _in_poly(c[..., 0], c[..., 1], MAIN_ROOF) & (c[..., 2] > 330.0)


def in_terrace(p, pad=0.5):
    u, v = frame(p)
    return (u > DECK[0] - pad) & (u < DECK[1] + pad) & (v > DECK[2] - pad) & (v < PLANTER[3] + pad)


CUT_GROUPS = ("buildings", "props/shopfronts", "level_objects/terrain_skin")


def hotel_sole_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    rel = f"art/shapes/{GROUP}"
    shape, dshape = f"{lv}/{rel}/hotel_sole.dae", f"{lv}/{rel}/hotel_sole_decor.dae"
    if shape in zi.NameToInfo:
        print("hotel_sole: the level has the hotel already, nothing done", flush=True)
        return 0
    new_files, stats = {}, {"removed": {}, "retagged": {}}
    gone, drop = set(), {}
    roof_tris = []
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
            V, blocks = _geom0(s)
            V = V + pos
            if not (np.hypot(V[:, 0] - O[0], V[:, 1] - O[1]) < 90).any():
                continue
            if "/props/shopfronts/" in f or "/terrain_skin/" in f:
                s2, nrem, _ = dr.rewrite_dae(s, pos, cut_shopfront if "/props/" in f else cut_skin)
                nmov = 0
            else:
                for mat, idx in blocks:
                    if mat.startswith("bld_roof"):
                        Tt = V[idx]
                        near = np.hypot(Tt[:, :, 0].mean(1) - O[0], Tt[:, :, 1].mean(1) - O[1]) < 70
                        roof_tris.append(Tt[near])
                mats = {m for m, _ in blocks}
                if "bld_roof_metal-mat" in mats and "bld_roof_tegole-mat" in mats:
                    s2, nrem, nmov = dr.rewrite_dae(s, pos, cut_rule, ("bld_roof_metal", "bld_roof_tegole", retag_rule))
                else:                        # no tile list to move the faces to (none of the main house's)
                    continue
            if nrem:
                stats["removed"][sn.rsplit("/", 1)[1]] = nrem
            if nmov:
                stats["retagged"][sn.rsplit("/", 1)[1]] = nmov
            if nrem or nmov:
                if "<triangles" in s2:
                    new_files[sn] = s2.encode("utf-8")
                else:
                    gone.add(sn)
                    drop.setdefault(f, set()).add(o.get("persistentId"))
    for f, ids in drop.items():
        keep = [l for l in zi.read(f).decode("utf-8").splitlines() if l.strip() and json.loads(l).get("persistentId") not in ids]
        new_files[f] = ("\n".join(keep) + "\n").encode("utf-8")
    stats["objects_dropped"] = sorted(g.rsplit("/", 1)[1] for g in gone)
    print("hotel_sole: removed %s, retagged to tiles %s" % (stats["removed"], stats["retagged"]), flush=True)
    # the terrain under the terrace and the pool
    ter = Terrain(zi, lv)
    roofs = Roofs(np.concatenate(roof_tris) if roof_tris else np.zeros((0, 3, 3)))
    files, A = textures()
    site = Site(ter, roofs, A)
    site.terrace()
    site.solar()
    site.road_sign()
    site.garden()
    stats.update(site.stats)
    stats["terrain_changed"] = ter.lower()
    new_files[ter.name] = ter.bytes()
    # forest items (lawn tufts, shrubs) in the terrace
    nf = 0
    for f in zi.namelist():
        if not re.fullmatch(rf"{lv}/forest/[^/]+\.forest4\.json", f):
            continue
        lines = [l for l in zi.read(f).decode("utf-8").splitlines() if l.strip()]
        if not lines:
            continue
        objs = [json.loads(l) for l in lines]
        p = np.array([o["pos"][:2] for o in objs], np.float64)
        if not (np.abs(p - O).max(1) < 40).any():
            continue
        kill = in_terrace(p)
        if kill.any():
            nf += int(kill.sum())
            new_files[f] = ("\n".join(l for l, k in zip(lines, kill) if not k) + "\n").encode("utf-8")
    stats["forest_items_removed"] = nf
    tmpd = os.path.join(os.environ.get("TEMP", "/tmp"), f"sole_{os.getpid()}")
    os.makedirs(tmpd, exist_ok=True)
    for fn, im in files.items():
        p = os.path.join(tmpd, fn)
        im.save(p)
        new_files[f"{lv}/{rel}/{fn}"] = open(p, "rb").read()
    origin = np.array([*(O + 10 * T + 4 * N), 320.0])
    items = []
    for mesh, sp, name, col in ((site.m, shape, "hotel_sole", True), (site.d, dshape, "hotel_sole_decor", False)):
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
        now = time.localtime()[:6]
        for inf in zi.infolist():
            if inf.filename in gone:
                continue
            if inf.filename == ter.name:             # a new date: the game converts the terrain again
                ni = zipfile.ZipInfo(inf.filename, now)
                zo.writestr(ni, new_files.pop(inf.filename))
            elif inf.filename in new_files:
                zo.writestr(inf, new_files.pop(inf.filename))
            else:
                zo.writestr(inf, zi.read(inf))
        for name, data in sorted(new_files.items()):
            zo.writestr(zipfile.ZipInfo(name, now), data)
    print("hotel_sole: %s; %d + %d triangles, written in %.0f s" % (
        {k: v for k, v in stats.items() if k not in ("removed", "retagged")}, stats["triangles_hotel_sole"],
        stats["triangles_hotel_sole_decor"], time.time() - t0), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(stats, open(report, "w"), indent=1)
    return 0
