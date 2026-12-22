"""The Municipio of Caslano (Via Chiesa 1) with its square, the churchyard of San Cristoforo beside it and Piazza
Lago on the lake, modelled by hand (v3.2, 2026-12-18, michi: one thread per building of the hand-made list).

Sources (open only, never Google Street View): Mapillary and Panoramax have no picture within 250 m of the
Caslano centre (site_photos.py, draft release foto-municipio-caslano); Wikimedia Commons has "Aerial view of
Caslano (3).jpg" (2025, CC BY 4.0) over Piazza Lago and "Caslano San Cristoforo 1.jpg" (2009, CC BY 3.0) of the
church; SWISSIMAGE (swisstopo) for the plans; the building register (GWR egid 11137352: an office building, the
municipal administration at Via Chiesa 1) and the level's own survey shape for the size and the roof.

What the level had: the Municipio as a swissBUILDINGS3D box with the generic house facades (shutters, flower
boxes), Piazza Lago one gravel yard from the road to the water, no fountain, no hedge, no promenade.

- Municipio (12.1 x 17.9 m, eaves 283.85, hipped roof to 286.05 as the survey): three storeys of ochre plaster on
  a granite plinth, granite window frames with roller-blind boxes, the entrance on the square (south-east) under
  a flat canopy with three steps, "MUNICIPIO" and "CASLANO" in bronze letters, two flagpoles (Switzerland,
  Ticino), roof of red tiles with a 0.6 m overhang. No open photo of the facades exists: their layout is a
  reconstruction, the plan, height and roof are measured.
- the square of the Municipio: the small round granite fountain at the corner (OSM node 14183076091), the row of
  potted cone shrubs along the churchyard (orthophoto), two benches;
- Piazza Lago (aerial photo + orthophoto): the square of light granite setts with the octagonal fountain (basin,
  pillar, dark grey octagon round it), the chessboard set into the paving, the band of red porphyry along the
  water, the laurel hedge between the square and the parking bays on the road, benches and lamp posts.
  The Osteria Battello and its neighbours, their terraces and the landing stage are another step's
  (thread "Modellare l'Osteria Battello"): nothing of theirs is touched here.

Everything is in world coordinates. The paving lies 2.5 cm over the yard surface the level has (sampled under
every vertex), with collision. The Municipio's old pieces are cut out of the merged shapes (buildings and their
details/relief/extras, shopfronts) by triangle centroid. Two shapes: the solid one (building, fountains, paving,
benches, posts, hedge) with collision, the decor (letters, flags, leaves, water) without.

A finishing step (after negozi_magliaso, before lod); alone: python build_level.py --finish municipio_caslano.
Not idempotent: it refuses a level that has the shapes already.
"""
import json, math, os, time, zipfile
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import bng
import optimize_level
import da_renato as dr
from config import LEVEL_NAME

GROUP = "municipio_caslano"

# ------------------------------------------------------------------ the Municipio (survey footprint, measured)
MA = np.array([1089.65, -2227.29])           # south corner
MT = np.array([13.28, 12.06]) / np.hypot(13.28, 12.06)     # along the square front (SE), towards north-east
MN = np.array([-MT[1], MT[0]])               # into the building, towards the street (NW)
ML, MW = 17.94, 12.14                        # front length, depth
EAVE, RIDGE = 283.85, 286.05
RIDGE_U = (6.0, 11.93)                       # the ridge, frame u (it lies at v = MW / 2)
OVER = 0.6                                   # eaves overhang

# ------------------------------------------------------------------ Piazza Lago (orthophoto, level coordinates)
PL_SQUARE = [(1175.5, -2369.1), (1190.8, -2364.0), (1203.1, -2360.9), (1212.8, -2377.0), (1196.4, -2393.6),
             (1190.8, -2392.1), (1175.0, -2387.4)]
PL_FOUNTAIN = (1183.7, -2377.2)
PL_AZ = math.radians(29.2)                   # the hedge and the chessboard: along the road
PL_CHESS = (1198.0, -2366.6)
PL_HEDGE = [(1189.8, -2365.0), (1215.3, -2350.7)]
PL_PROM = [(1194.5, -2394.7), (1201.0, -2389.6), (1209.4, -2382.0), (1216.3, -2377.4)]   # along the water
PL_PROM_W = 3.6
PL_BENCHES = [((1199.6, -2389.0), 1), ((1206.0, -2383.6), 1), ((1212.0, -2379.2), 1), ((1186.0, -2371.0), 0)]
PL_LAMPS = [(1196.6, -2391.0), (1210.6, -2380.0), (1178.0, -2372.0), (1191.0, -2370.5)]

# ------------------------------------------------------------------ the square of the Municipio
FOUNTAIN_M = (1100.5, -2247.6)
POTS = [(1121.7, -2199.3), (1123.7, -2202.0), (1125.5, -2204.5), (1127.3, -2206.9), (1129.2, -2209.4)]
M_BENCHES = [((1104.0, -2236.0), math.radians(29.0 + 90)), ((1108.0, -2232.4), math.radians(29.0 + 90))]

# colours (sRGB) chosen from the photos (Piazza Lago) and for the reconstruction (Municipio)
OCHRE = (226, 204, 158)
GRANITE = (176, 174, 168)
GRANITE_D = (122, 122, 120)
BRONZE = (120, 92, 52)
GLASS = (54, 62, 68)
BLIND = (196, 192, 184)
TILE = (176, 92, 64)
IRON = (52, 58, 56)
LAUREL = (235, 245, 225)   # vertex colour = multiplier of t_mun_leaf
WOOD = (150, 112, 74)
POT = (236, 234, 228)
FONT = ["/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]


def mframe(u, v, z):
    """Municipio frame -> world."""
    u, v, z = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float), np.asarray(z, float))
    xy = MA + u[..., None] * MT + v[..., None] * MN
    return np.concatenate([xy, z[..., None]], -1)


def to_mframe(P):
    d = np.asarray(P)[..., :2] - MA
    return d @ MT, d @ MN


def rot(az):
    return np.array([math.cos(az), math.sin(az)]), np.array([-math.sin(az), math.cos(az)])


# ------------------------------------------------------------------ mesh in world coordinates
class Mesh(dr.Mesh):
    def wquad(self, mat, P, uv, col, n=None):
        P = np.asarray(P, float)
        if n is None:
            n = np.cross(P[1] - P[0], P[2] - P[0])
        self.quad(mat, P, n, uv, col)

    def wall(self, mat, a, b, z0, z1, col, tile=1.0, u0=0.0, uvs=None):
        """A vertical quad from world xy a to b; outward is to the right of a->b (seen from above)."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        e = b - a
        L = float(np.hypot(*e))
        n = np.array([e[1], -e[0], 0.0]) / max(L, 1e-9)
        P = [[a[0], a[1], z0], [b[0], b[1], z0], [b[0], b[1], z1], [a[0], a[1], z1]]
        if uvs is None:
            uvs = [(u0 / tile, z0 / tile), ((u0 + L) / tile, z0 / tile), ((u0 + L) / tile, z1 / tile), (u0 / tile, z1 / tile)]
        self.quad(mat, P, n, uvs, col)

    def prism(self, mat, ring, z0, z1, col, tile=1.0, top=True, bottom=False, topmat=None, topcol=None):
        """Walls of a ring of world xy points (any winding) from z0 to z1 (scalars or per point), facing out."""
        R = np.asarray(ring, float)
        area = 0.5 * np.sum(R[:, 0] * np.roll(R[:, 1], -1) - np.roll(R[:, 0], -1) * R[:, 1])
        if area < 0:                                 # clockwise: made counter-clockwise, outward is to the right
            R = R[::-1]
            z0 = z0[::-1] if np.ndim(z0) else z0
            z1 = z1[::-1] if np.ndim(z1) else z1
        Z0 = np.broadcast_to(np.asarray(z0, float), len(R))
        Z1 = np.broadcast_to(np.asarray(z1, float), len(R))
        s = 0.0
        for i in range(len(R)):
            j = (i + 1) % len(R)
            a, b = R[i], R[j]
            L = float(np.hypot(*(b - a)))
            P = [[a[0], a[1], Z0[i]], [b[0], b[1], Z0[j]], [b[0], b[1], Z1[j]], [a[0], a[1], Z1[i]]]
            e = b - a
            n = [e[1], -e[0], 0.0]
            self.quad(mat, P, n, [(s / tile, Z0[i] / tile), ((s + L) / tile, Z0[j] / tile),
                                  ((s + L) / tile, Z1[j] / tile), (s / tile, Z1[i] / tile)], col)
            s += L
        if top:
            self.cap(topmat or mat, R, Z1, topcol or col, tile, up=True)
        if bottom:
            self.cap(topmat or mat, R, Z0, topcol or col, tile, up=False)

    def cap(self, mat, R, Z, col, tile=1.0, up=True):
        """A lid over a ring (triangulated by shapely, heights per ring point by nearest point)."""
        import shapely
        R = np.asarray(R, float)
        Z = np.broadcast_to(np.asarray(Z, float), len(R))
        poly = shapely.Polygon(R)
        for t in shapely.get_parts(shapely.constrained_delaunay_triangles(poly)):
            q = np.asarray(t.exterior.coords)[:3]
            z = [Z[int(np.argmin(np.hypot(*(R - p).T)))] for p in q]
            P = [[p[0], p[1], zz] for p, zz in zip(q, z)]
            self.tri(mat, P, (0, 0, 1 if up else -1), [(p[0] / tile, p[1] / tile) for p in q], col)

    def wbox(self, mat, c, ax, hu, hv, z0, z1, col, tile=1.0, top=True):
        """A box centred at world xy c with its u axis ax (unit 2D), half sizes hu, hv."""
        ax = np.asarray(ax, float)
        nv = np.array([-ax[1], ax[0]])
        c = np.asarray(c, float)
        ring = [c - ax * hu - nv * hv, c + ax * hu - nv * hv, c + ax * hu + nv * hv, c - ax * hu + nv * hv]
        self.prism(mat, ring, z0, z1, col, tile, top=top)

    def cyl(self, mat, c, r, z0, z1, col, k=12, top=True, tile=1.0):
        a = np.linspace(0, 2 * math.pi, k, endpoint=False)
        ring = np.stack([c[0] + r * np.cos(a), c[1] + r * np.sin(a)], -1)
        self.prism(mat, ring, z0, z1, col, tile, top=top)

    def picture(self, mat, c, ax, z0, w, h, A, cell, off=0.0, col=(255, 255, 255), facing=1):
        """An atlas cell on a vertical quad centred at world xy c, spanning along ax; facing +1 = the side to the
        left of ax (seen from above) looks at the viewer whose right is +ax (text never mirrored)."""
        ax = np.asarray(ax, float)
        n = np.array([-ax[1], ax[0]]) * facing
        right = ax if facing == 1 else -ax
        # a viewer looking against n sees +right on his right when right = n x up ... checked: for n = left of ax
        # (facing 1) the viewer stands on that side looking back, his right is -ax
        right = -right
        cc = np.asarray(c, float) + n * off
        a, b = cc - right * w / 2, cc + right * w / 2
        P = [[a[0], a[1], z0], [b[0], b[1], z0], [b[0], b[1], z0 + h], [a[0], a[1], z0 + h]]
        self.quad(mat, P, [n[0], n[1], 0.0], A.uv(cell), col)


# ------------------------------------------------------------------ heights
class Ground:
    """The yard / road surfaces the level has (top faces), the terrain where none."""

    def __init__(self, zi, lv, centres, radius=90.0):
        import road_mesh
        tris = []
        for f in zi.namelist():
            if not f.endswith("items.level.json") or "/MissionGroup/roads/" not in f:
                continue
            if not any(f"/roads/{g}/" in f for g in ("surfaces", "sidewalks")):
                continue
            for l in zi.read(f).decode("utf-8").splitlines():
                if not l.strip():
                    continue
                o = json.loads(l)
                sn = o.get("shapeName", "").lstrip("/")
                if o.get("class") != "TSStatic" or sn not in zi.NameToInfo or not sn.endswith(".dae"):
                    continue
                pos = np.asarray(o.get("position", [0, 0, 0]), np.float64)
                if min(np.hypot(pos[0] - c[0], pos[1] - c[1]) for c in centres) > 700:
                    continue
                for mat, t, uv, col in _dae_parts(zi.read(sn).decode("utf-8")):
                    if "wall" in mat or "kerb" in mat or "parapet" in mat:
                        continue
                    T = t + pos
                    cc = T.mean(1)
                    near = np.zeros(len(T), bool)
                    for c in centres:
                        near |= np.hypot(cc[:, 0] - c[0], cc[:, 1] - c[1]) < radius
                    T = T[near]
                    if not len(T):
                        continue
                    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
                    up = n[:, 2] / np.maximum(np.linalg.norm(n, axis=1), 1e-9) > 0.8
                    tris.append(T[up])
        self.S = road_mesh.TriSurface(np.concatenate(tris) if tris else np.zeros((0, 3, 3)), cell=2.0)
        blk = None
        for l in zi.read(f"{lv}/main/MissionGroup/level_objects/terrain/items.level.json").decode("utf-8").splitlines():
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

    def terrain(self, x, y):
        fx, fy = (x - self.x0) / self.sq, (y - self.y0) / self.sq
        c, r = int(fx), int(fy)
        a, b = fx - c, fy - r
        h = np.asarray(self.q[r:r + 2, c:c + 2], np.float64) / 65535.0 * self.maxh + self.z0
        return float((h[0, 0] * (1 - a) + h[0, 1] * a) * (1 - b) + (h[1, 0] * (1 - a) + h[1, 1] * a) * b)

    def __call__(self, x, y):
        """The surface at points (arrays): the highest top face, else the terrain."""
        x, y = np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(y, float))
        z = self.S.height(x, y, "high") if len(self.S.t) else np.full(len(x), np.nan)
        for i in np.flatnonzero(np.isnan(z)):
            z[i] = self.terrain(x[i], y[i])
        return z

    def one(self, x, y):
        return float(self(np.array([x]), np.array([y]))[0])


def _dae_parts(s):
    """[(material, triangles (k, 3, 3))] of the first geometry of a DAE (the meshes of a merged tile)."""
    import re
    i = s.find("</geometry>")
    s = s if i < 0 else s[:i]
    m = re.search(r'<float_array id="[^"]*-pa" count="\d+">([^<]*)</float_array>', s)
    if not m:
        return []
    V = np.array(m.group(1).split(), np.float64).reshape(-1, 3)
    out = []
    for b in re.finditer(r'<triangles material="([^"]+)" count="\d+">(.*?)<p>([^<]*)</p>', s, re.S):
        stride = b.group(2).count("<input")
        idx = np.array(b.group(3).split(), np.int64).reshape(-1, stride)
        out.append((b.group(1).replace("-mat", ""), V[idx[:, 0]].reshape(-1, 3, 3), None, None))
    return out


# ------------------------------------------------------------------ textures
def _noise(n, scale, amp, seed):
    r = np.random.default_rng(seed)
    a = Image.fromarray((r.random((max(n // scale, 2), max(n // scale, 2))) * 255).astype(np.uint8))
    a = np.asarray(a.resize((n, n), Image.BICUBIC), np.float32) / 255.0 - 0.5
    return a * amp


def _font(px):
    for f in FONT:
        try:
            return ImageFont.truetype(f, px)
        except OSError:
            continue
    return ImageFont.load_default()


def textures():
    """{file: image}, the atlas and {material: mean colour} (the vertex colours are tone / mean, as the
    buildings of the level)."""
    files, means = {}, {}
    n = 512
    # plaster: fine noise, a few darker streaks under nothing (keeps the vertex colour the tone)
    p = 200 + _noise(n, 4, 18, 1) + _noise(n, 32, 14, 2) + _noise(n, 128, 10, 3)
    pl = np.clip(np.stack([p, p, p], -1), 0, 255).astype(np.uint8)
    files["t_mun_plaster.png"] = Image.fromarray(pl)
    # granite: speckles
    r = np.random.default_rng(4)
    g = 170 + _noise(n, 2, 50, 5) + _noise(n, 16, 16, 6)
    sp = r.random((n, n))
    g = np.where(sp > 0.97, g - 70, np.where(sp < 0.03, g + 40, g))
    gr = np.clip(np.stack([g, g * 0.99, g * 0.96], -1), 0, 255).astype(np.uint8)
    files["t_mun_granite.png"] = Image.fromarray(gr).filter(ImageFilter.GaussianBlur(0.6))
    # roof tiles (Marseille tiles, 2 m texture: 8 rows of 0.25 m)
    t = np.zeros((n, n, 3), np.float32)
    yy, xx = np.mgrid[0:n, 0:n]
    row = (yy // 64)
    ph = (xx + (row % 2) * 24) % 48
    t[:] = np.array(TILE, np.float32)
    shade = 1.0 - 0.35 * ((yy % 64) < 6) - 0.15 * (np.abs(ph - 24) > 20) + 0.08 * np.sin(ph / 48 * math.pi)
    t *= shade[..., None]
    t += _noise(n, 8, 18, 7)[..., None] + _noise(n, 64, 22, 8)[..., None] * np.array([1.0, 0.7, 0.6])
    files["t_mun_tiles.png"] = Image.fromarray(np.clip(t, 0, 255).astype(np.uint8))
    # light granite setts in arcs (Piazza Lago): 2 m texture, arcs of 0.1 m stones
    s = np.full((n, n), 172.0)
    R = 256.0
    yy2 = yy % 128
    cx = (xx // 256) * 256 + 128 + ((yy // 128) % 2) * 0
    d = np.hypot(xx - cx, (yy2 + 128) - 0)
    ring = (d % 26.0)
    ang = np.arctan2(yy2 + 128, xx - cx) * d
    joint = (ring < 3) | ((ang % 26.0) < 3)
    s = s + _noise(n, 26, 50, 9) + _noise(n, 3, 14, 10)
    s = np.where(joint, s - 60, s)
    files["t_mun_setts.png"] = Image.fromarray(np.clip(np.stack([s, s * 0.985, s * 0.95], -1), 0, 255).astype(np.uint8))
    # red porphyry setts (the band along the water), 1 m texture, rows of 0.12 m
    q = np.full((n, n), 1.0)
    rowp = yy // 62
    jx = (xx + (rowp % 2) * 31 + (rowp * 17) % 23) % 62
    jt = ((yy % 62) < 4) | (jx < 4)
    base = np.array([150, 92, 78], np.float32)
    var = _noise(n, 62, 0.35, 11)[..., None] + _noise(n, 4, 0.12, 12)[..., None]
    por = base * (1 + var)
    por[jt] = (70, 62, 58)
    files["t_mun_porphyry.png"] = Image.fromarray(np.clip(por, 0, 255).astype(np.uint8))
    # dark grey slabs (round the fountain)
    sl = 110 + _noise(n, 3, 20, 13) + _noise(n, 40, 18, 14)
    sl = np.where(((yy % 128) < 3) | ((xx % 128) < 3), sl - 40, sl)
    files["t_mun_slab.png"] = Image.fromarray(np.clip(np.stack([sl, sl, sl * 0.98], -1), 0, 255).astype(np.uint8))
    # laurel leaves
    lf = np.zeros((n, n, 3), np.float32) + np.array([62, 88, 44], np.float32)
    lf *= (1 + _noise(n, 6, 0.9, 15) + _noise(n, 24, 0.4, 16))[..., None]
    files["t_mun_leaf.png"] = Image.fromarray(np.clip(lf, 0, 255).astype(np.uint8))
    # water
    w = np.zeros((n, n, 3), np.float32) + np.array([70, 104, 112], np.float32)
    w *= (1 + _noise(n, 16, 0.25, 17))[..., None]
    files["t_mun_water.png"] = Image.fromarray(np.clip(w, 0, 255).astype(np.uint8))
    # plain white (metal, wood, glass take the vertex colour)
    files["t_mun_white.png"] = Image.fromarray(np.full((16, 16, 3), 235, np.uint8))
    for k in ("t_mun_plaster.png", "t_mun_granite.png"):
        means[k] = float(np.asarray(files[k], np.float32).mean())

    # atlas: letters, flags, the chessboard, window panes, the door
    A = dr.Atlas(1024)
    f = _font(150)
    for word in ("MUNICIPIO", "CASLANO"):
        w = int(f.getlength(word) + 40)
        im = Image.new("RGBA", (w, 190), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.text((w / 2, 100), word, font=f, fill=(*BRONZE, 255), anchor="mm")
        A.put(word, im.resize((max(w // 2, 8), 95), Image.LANCZOS))
    ch = Image.new("RGBA", (256, 256), (230, 228, 220, 255))
    d = ImageDraw.Draw(ch)
    for i in range(8):
        for j in range(8):
            if (i + j) % 2:
                d.rectangle([i * 32, j * 32, i * 32 + 31, j * 32 + 31], fill=(58, 58, 60, 255))
    d.rectangle([0, 0, 255, 255], outline=(150, 150, 146, 255), width=3)
    A.put("chess", ch)
    sw = Image.new("RGBA", (160, 160), (214, 24, 30, 255))
    d = ImageDraw.Draw(sw)
    d.rectangle([66, 32, 94, 128], fill=(255, 255, 255, 255))
    d.rectangle([32, 66, 128, 94], fill=(255, 255, 255, 255))
    A.put("flag_ch", sw)
    ti = Image.new("RGBA", (240, 160), (214, 24, 30, 255))
    ImageDraw.Draw(ti).rectangle([0, 80, 240, 160], fill=(20, 60, 150, 255))
    A.put("flag_ti", ti)
    win = Image.new("RGBA", (128, 192), (*GLASS, 255))
    d = ImageDraw.Draw(win)
    d.rectangle([0, 0, 127, 191], outline=(238, 236, 230, 255), width=6)
    d.line([64, 0, 64, 191], fill=(238, 236, 230, 255), width=6)
    d.line([0, 70, 127, 70], fill=(238, 236, 230, 255), width=5)
    for y in range(8, 60, 9):
        d.line([6, y, 121, y], fill=(*BLIND, 255), width=6)        # the blind a little down
    A.put("window", win)
    door = Image.new("RGBA", (160, 256), (92, 70, 48, 255))
    d = ImageDraw.Draw(door)
    d.rectangle([0, 0, 159, 255], outline=(60, 44, 30, 255), width=6)
    d.line([80, 0, 80, 255], fill=(60, 44, 30, 255), width=4)
    for x0 in (14, 94):
        d.rectangle([x0, 20, x0 + 52, 150], fill=(*GLASS, 255), outline=(60, 44, 30, 255), width=3)
        d.rectangle([x0, 170, x0 + 52, 240], outline=(70, 52, 36, 255), width=3)
    d.line([70, 120, 70, 150], fill=(200, 190, 150, 255), width=4)
    d.line([90, 120, 90, 150], fill=(200, 190, 150, 255), width=4)
    A.put("door", door)
    plate = Image.new("RGBA", (128, 64), (240, 240, 236, 255))
    d = ImageDraw.Draw(plate)
    d.text((64, 32), "Via Chiesa 1", font=_font(18), fill=(30, 50, 110, 255), anchor="mm")
    d.rectangle([0, 0, 127, 63], outline=(30, 50, 110, 255), width=3)
    A.put("plate", plate)
    files["t_mun_atlas.png"] = A.im
    return files, A, means


def tone(rgb, mean):
    return tuple(min(255, int(c * 255.0 / max(mean, 1.0))) for c in rgb)


# ------------------------------------------------------------------ the Municipio
class Site:
    def __init__(self, ground, A, means):
        self.g, self.A, self.means = ground, A, means
        self.m, self.d = Mesh(), Mesh()          # solid, decor

    # -------- the building
    def municipio(self):
        m, d, A = self.m, self.d, self.A
        corners = [(0, 0), (ML, 0), (ML, MW), (0, MW)]
        W = [mframe(u, v, 0)[:2] for u, v in corners]
        gz = [self.g.one(*p) for p in W]
        g0 = min(gz)
        floor0 = max(gz) + 0.15                      # ground floor level: the entrance takes steps
        plaster = tone(OCHRE, self.means["t_mun_plaster.png"])
        gran = tone(GRANITE, self.means["t_mun_granite.png"])
        plinth_top = floor0 + 0.75
        ring = np.array(W)
        m.prism("mp_mun_granite", ring, g0 - 0.5, plinth_top, gran, tile=1.5, top=False)
        m.prism("mp_mun_plaster", ring, plinth_top, EAVE, plaster, tile=2.0, top=False)
        # cornice under the eaves and string course over the ground floor
        def band(z0, z1, out, mat, col):
            R = [mframe(u, v, 0)[:2] for u, v in [(-out, -out), (ML + out, -out), (ML + out, MW + out), (-out, MW + out)]]
            m.prism(mat, np.array(R), z0, z1, col, tile=1.0, top=True)
        band(EAVE - 0.35, EAVE - 0.05, 0.12, "mp_mun_granite", gran)
        band(floor0 + 3.55, floor0 + 3.72, 0.06, "mp_mun_granite", gran)
        # roof: hipped, overhang OVER, ridge as the survey
        o = OVER
        ze = EAVE - o * (RIDGE - EAVE) / (MW / 2)
        E = [mframe(u, v, ze) for u, v in [(-o, -o), (ML + o, -o), (ML + o, MW + o), (-o, MW + o)]]
        r0, r1 = mframe(RIDGE_U[0], MW / 2, RIDGE), mframe(RIDGE_U[1], MW / 2, RIDGE)
        tl = 2.0
        def rquad(P):
            P = np.asarray(P, float)
            n = np.cross(P[1] - P[0], P[2] - P[0])
            if n[2] < 0:
                P = P[::-1]
                n = -n
            # uvs: along the eave and up the slope
            e = P[1] - P[0]
            e2 = e[:2] / max(np.hypot(*e[:2]), 1e-9)
            uvs = [((p[0] * e2[0] + p[1] * e2[1]) / tl, (p[2] - ze) / tl * 3.0) for p in P]
            if len(P) == 4:
                m.quad("mp_mun_tiles", P, n, uvs, (255, 255, 255))
            else:
                m.tri("mp_mun_tiles", P, n, uvs, (255, 255, 255))
        rquad([E[0], E[1], r1, r0])                  # front (SE)
        rquad([E[2], E[3], r0, r1])                  # back (NW)
        rquad([E[1], E[2], r1])                      # NE hip
        rquad([E[3], E[0], r0])                      # SW hip
        # soffit and fascia
        Ein = [mframe(u, v, ze) for u, v in [(0, 0), (ML, 0), (ML, MW), (0, MW)]]
        for i in range(4):
            j = (i + 1) % 4
            m.quad("mp_mun_white", [Ein[i], Ein[j], E[j], E[i]], (0, 0, -1), [(0, 0), (1, 0), (1, 1), (0, 1)], (214, 200, 172))
            a, b = E[i], E[j]
            m.wall("mp_mun_white", a[:2], b[:2], ze - 0.18, ze, (120, 84, 60))
        # chimneys
        for cu, cv in ((5.2, 3.8), (12.8, 8.6)):
            c = mframe(cu, cv, 0)[:2]
            m.wbox("mp_mun_plaster", c, MT, 0.35, 0.35, RIDGE - 1.6, RIDGE + 0.9, plaster, tile=2.0)
            m.wbox("mp_mun_granite", c, MT, 0.45, 0.45, RIDGE + 0.9, RIDGE + 1.0, gran, tile=1.0)
        # windows: three storeys, 5 bays on the long fronts, 3 on the ends
        storeys = [floor0 + 0.95, floor0 + 4.25, floor0 + 7.15]
        heights = [1.9, 1.9, 1.55]

        def windows(side, bays, skip=()):
            for k in range(bays):
                if (k, 0) in skip:
                    pass
                for s, (z0, h) in enumerate(zip(storeys, heights)):
                    if (k, s) in skip:
                        continue
                    self._window(side, (k + 0.5) / bays, z0, h)
        windows("se", 5, skip={(2, 0)})
        windows("nw", 5)
        windows("sw", 3)
        windows("ne", 3, skip={(1, 0)})
        # the entrance on the square: granite portal, door, steps, canopy, letters, flags
        uc = ML / 2
        P = lambda u, v, z: mframe(u, v, z)
        door_w, door_h = 1.8, 2.6
        z0 = floor0
        self.side_picture("se", uc, z0, door_w, door_h, "door", off=0.03, mesh=m, mat="mp_mun_atlas")
        for su in (-1, 1):
            c = P(uc + su * (door_w / 2 + 0.2), -0.12, 0)[:2]
            m.wbox("mp_mun_granite", c, MT, 0.2, 0.14, z0, z0 + door_h + 0.25, gran)
        c = P(uc, -0.12, 0)[:2]
        m.wbox("mp_mun_granite", c, MT, door_w / 2 + 0.4, 0.14, z0 + door_h, z0 + door_h + 0.35, gran)
        # steps down to the square
        ground_front = self.g.one(*P(uc, -2.4, 0)[:2])
        nst = max(1, int(round((z0 - ground_front) / 0.16)))
        for k in range(nst):
            zt = z0 - k * (z0 - ground_front) / nst
            dv = 0.35 * (k + 1)
            c = P(uc, -dv / 2, 0)[:2]
            m.wbox("mp_mun_granite", c, MT, door_w / 2 + 0.9 + 0.1 * k, dv / 2, ground_front - 0.3, zt, gran)
        # canopy: a thin concrete slab on two steel brackets
        cz = z0 + door_h + 0.55
        c = P(uc, -0.8, 0)[:2]
        m.wbox("mp_mun_white", c, MT, 1.9, 0.8, cz, cz + 0.14, (226, 224, 218))
        for su in (-1.6, 1.6):
            a, b = P(uc + su, 0.0, cz - 0.6), P(uc + su, -1.4, cz)
            m.tube("mp_mun_white", [a, b], 0.04, IRON, k=6)
        # letters on the string course zone between the ground and the first floor
        self.side_picture("se", uc, floor0 + 3.05, 3.4, 0.42, "MUNICIPIO", off=0.04, mesh=d, mat="mp_mun_cut")
        self.side_picture("se", uc, z0 + door_h + 0.75, 1.9, 0.30, "CASLANO", off=0.04, mesh=d, mat="mp_mun_cut")
        self.side_picture("sw", 0.85, floor0 + 2.2, 0.36, 0.18, "plate", off=0.03, mesh=d, mat="mp_mun_atlas")
        # flagpoles from the first floor, leaning out over the entrance
        for su, cell in ((-1.25, "flag_ch"), (1.25, "flag_ti")):
            base = P(uc + su, 0.0, floor0 + 4.05)
            tip = P(uc + su, -2.2, floor0 + 6.2)
            m.tube("mp_mun_white", [base, tip], 0.03, (230, 230, 226), k=6)
            # the flag hangs from the pole's top, square for Switzerland
            fw = 0.9 if cell == "flag_ch" else 1.2
            top = tip - (tip - base) * 0.05
            a2 = np.asarray(top[:2])
            side = MT * su / abs(su)
            q = [a2, a2 + side * fw]
            Pq = [[q[0][0], q[0][1], top[2] - 0.9], [q[1][0], q[1][1], top[2] - 0.9],
                  [q[1][0], q[1][1], top[2]], [q[0][0], q[0][1], top[2]]]
            uv = A_uv = self.A.uv(cell)
            d.quad("mp_mun_flag", Pq, [*(-MN), 0.0], uv, (255, 255, 255))
        return {"ground_floor": round(floor0, 2), "steps": nst}

    def side_picture(self, side, u_or_frac, z0, w, h, cell, off=0.03, mesh=None, mat="mp_mun_atlas"):
        """A picture on a facade, centred at frame u (front/back) or v (ends); fractions for the ends."""
        mesh = mesh or self.d
        if side == "se":
            c, ax, facing = mframe(u_or_frac, 0, 0)[:2], MT, -1
        elif side == "nw":
            c, ax, facing = mframe(u_or_frac, MW, 0)[:2], MT, 1
        elif side == "sw":
            c, ax, facing = mframe(0, u_or_frac * MW if u_or_frac <= 1 else u_or_frac, 0)[:2], MN, 1
        else:
            c, ax, facing = mframe(ML, u_or_frac * MW if u_or_frac <= 1 else u_or_frac, 0)[:2], MN, -1
        mesh.picture(mat, c, ax, z0, w, h, self.A, cell, off=off, facing=facing)

    def _window(self, side, frac, z0, h):
        m = self.m
        gran = tone(GRANITE, self.means["t_mun_granite.png"])
        w = 1.1
        if side in ("se", "nw"):
            u = frac * ML
            v, ax = (0.0, MT) if side == "se" else (MW, MT)
            out = -MN if side == "se" else MN
            c = mframe(u, v, 0)[:2]
        else:
            vv = frac * MW
            u = 0.0 if side == "sw" else ML
            ax = MN
            out = -MT if side == "sw" else MT
            c = mframe(u, vv, 0)[:2]
        c = np.asarray(c)
        out = np.asarray(out)
        # the pane, 4 cm behind... drawn 2 cm in front of the wall (the wall is not cut)
        facing = 1 if np.dot(np.array([-ax[1], ax[0]]), out) > 0 else -1
        self.d.picture("mp_mun_atlas", c, ax, z0, w, h, self.A, "window", off=0.02, facing=facing)
        # granite frame (jambs, lintel, sill) 15 cm out of the wall
        for s in (-1, 1):
            m.wbox("mp_mun_granite", c + ax * s * (w / 2 + 0.07) + out * 0.04, ax, 0.08, 0.05, z0 - 0.05, z0 + h + 0.05, gran)
        m.wbox("mp_mun_granite", c + out * 0.05, ax, w / 2 + 0.16, 0.06, z0 + h, z0 + h + 0.14, gran)      # lintel
        m.wbox("mp_mun_granite", c + out * 0.07, ax, w / 2 + 0.2, 0.09, z0 - 0.1, z0, gran)                # sill
        # roller blind box over it
        m.wbox("mp_mun_white", c + out * 0.04, ax, w / 2 + 0.06, 0.05, z0 + h + 0.14, z0 + h + 0.34, (214, 202, 176))

    # -------- small things
    def bench(self, c, az, mesh=None):
        m = mesh or self.m
        ax, nv = rot(az)
        z = self.g.one(*c)
        for s in (-0.75, 0.75):
            m.wbox("mp_mun_granite", np.asarray(c) + ax * s, ax, 0.08, 0.22, z - 0.1, z + 0.42,
                   tone(GRANITE_D, self.means["t_mun_granite.png"]))
        for k in range(3):
            off = -0.16 + k * 0.16
            m.wbox("mp_mun_white", np.asarray(c) + nv * off, ax, 0.95, 0.06, z + 0.42, z + 0.47, WOOD)
        for k in range(2):
            p = np.asarray(c) - nv * 0.26
            m.wbox("mp_mun_white", p, ax, 0.95, 0.03, z + 0.55 + k * 0.17, z + 0.66 + k * 0.17, WOOD)

    def lamp(self, c):
        z = self.g.one(*c)
        m = self.m
        m.cyl("mp_mun_white", c, 0.09, z - 0.1, z + 0.5, (44, 54, 50), k=8)
        m.cyl("mp_mun_white", c, 0.055, z + 0.5, z + 3.6, (44, 54, 50), k=8)
        m.cyl("mp_mun_white", c, 0.22, z + 3.6, z + 3.7, (44, 54, 50), k=10)
        self.d.cyl("mp_mun_white", c, 0.2, z + 3.7, z + 4.05, (240, 236, 220), k=10)
        self.d.cyl("mp_mun_white", c, 0.24, z + 4.05, z + 4.15, (44, 54, 50), k=10)

    def pot(self, c):
        z = self.g.one(*c)
        self.m.cyl("mp_mun_white", c, 0.3, z, z + 0.45, POT, k=10)
        rng = np.random.default_rng(int(abs(c[0] * 7 + c[1] * 3)))
        # a clipped cone of box (the photo of the church)
        k = 9
        a = np.linspace(0, 2 * math.pi, k, endpoint=False)
        R = np.stack([c[0] + 0.32 * np.cos(a), c[1] + 0.32 * np.sin(a)], -1)
        tip = np.array([c[0], c[1], z + 1.55])
        for i in range(k):
            j = (i + 1) % k
            P = [[R[i][0], R[i][1], z + 0.45], [R[j][0], R[j][1], z + 0.45], tip]
            n = np.array([np.cos((a[i] + a[j]) / 2), np.sin((a[i] + a[j]) / 2), 0.3])
            self.d.tri("mp_mun_leaf", P, n, [(i / 3, 0), ((i + 1) / 3, 0), (i / 3 + 0.15, 1)],
                       tuple(int(x * (0.9 + 0.2 * rng.random())) for x in (150, 190, 120)))

    def round_fountain(self, c, r=0.75):
        z = self.g.one(*c)
        gran = tone(GRANITE, self.means["t_mun_granite.png"])
        a = np.linspace(0, 2 * math.pi, 16, endpoint=False)
        outer = np.stack([c[0] + r * np.cos(a), c[1] + r * np.sin(a)], -1)
        inner = np.stack([c[0] + (r - 0.14) * np.cos(a), c[1] + (r - 0.14) * np.sin(a)], -1)
        self.m.prism("mp_mun_granite", outer, z - 0.1, z + 0.55, gran, top=False)
        self.m.prism("mp_mun_granite", inner[::-1], z + 0.3, z + 0.55, gran, top=False)   # inside, facing in
        for i in range(16):                                  # the rim
            j = (i + 1) % 16
            P = [[*outer[i], z + 0.55], [*outer[j], z + 0.55], [*inner[j], z + 0.55], [*inner[i], z + 0.55]]
            self.m.quad("mp_mun_granite", P, (0, 0, 1), [(0, 0), (0.3, 0), (0.3, 0.1), (0, 0.1)], gran)
        self.d.cap("mp_mun_water", inner, z + 0.42, (255, 255, 255))
        # the pillar with its spout
        self.m.wbox("mp_mun_granite", c, MT, 0.13, 0.13, z + 0.3, z + 1.35, gran)
        self.m.wbox("mp_mun_granite", c, MT, 0.17, 0.17, z + 1.35, z + 1.45, gran)
        s0 = np.array([c[0], c[1], z + 1.05])
        self.m.tube("mp_mun_white", [s0, s0 + np.array([*(-MN * 0.35), -0.05])], 0.02, (140, 120, 70), k=6)

    # -------- Piazza Lago
    def paving(self, poly, mat, z_off=0.025, step=1.0, tile=2.0, ax=None, col=(255, 255, 255), skirt=0.06):
        """A paving mesh over a polygon (world xy), draped on the level's surface every `step` m."""
        import shapely
        P = shapely.Polygon(poly)
        x0, y0, x1, y1 = P.bounds
        xs = np.arange(x0, x1 + step, step)
        ys = np.arange(y0, y1 + step, step)
        grid = shapely.MultiPolygon([shapely.box(x, y, x + step, y + step) for x in xs[:-1] for y in ys[:-1]])
        cells = [c.intersection(P) for c in grid.geoms]
        cells = [c for c in cells if not c.is_empty and c.area > 1e-4]
        tris = []
        for c in cells:
            for part in shapely.get_parts(c):
                if part.geom_type != "Polygon":
                    continue
                for t in shapely.get_parts(shapely.constrained_delaunay_triangles(part)):
                    tris.append(np.asarray(t.exterior.coords)[:3])
        T = np.array(tris)
        flat = T.reshape(-1, 2)
        z = self.g(flat[:, 0], flat[:, 1]).reshape(-1, 3) + z_off
        ax = np.array([1.0, 0.0]) if ax is None else np.asarray(ax, float)
        nv = np.array([-ax[1], ax[0]])
        for t, zz in zip(T, z):
            Pp = [[t[i][0], t[i][1], zz[i]] for i in range(3)]
            uv = [((t[i] @ ax) / tile, (t[i] @ nv) / tile) for i in range(3)]
            self.m.tri(mat, Pp, (0, 0, 1), uv, col)
        # a short skirt down along the outline (no gap seen from low)
        ring = np.asarray(P.exterior.coords)[:-1]
        zr = self.g(ring[:, 0], ring[:, 1]) + z_off
        self.m.prism(mat, ring, zr - skirt, zr, col, tile=tile, top=False)
        return len(T)

    def fountain_lago(self):
        c = np.asarray(PL_FOUNTAIN)
        z = self.g.one(*c)
        ax, nv = rot(PL_AZ)
        gran = tone(GRANITE, self.means["t_mun_granite.png"])
        k = 8
        a = np.linspace(0, 2 * math.pi, k, endpoint=False) + PL_AZ + math.pi / 8
        oct_ = lambda r: np.stack([c[0] + r * np.cos(a), c[1] + r * np.sin(a)], -1)
        self.paving(oct_(3.6), "mp_mun_slab", z_off=0.035, step=0.9, tile=2.0, ax=ax)
        zt = z + 0.035
        outer, inner = oct_(2.1), oct_(1.88)
        self.m.prism("mp_mun_granite", outer, zt - 0.05, zt + 0.48, gran, top=False)
        self.m.prism("mp_mun_granite", inner[::-1], zt + 0.15, zt + 0.48, gran, top=False)
        for i in range(k):
            j = (i + 1) % k
            P = [[*outer[i], zt + 0.48], [*outer[j], zt + 0.48], [*inner[j], zt + 0.48], [*inner[i], zt + 0.48]]
            self.m.quad("mp_mun_granite", P, (0, 0, 1), [(0, 0), (0.8, 0), (0.8, 0.1), (0, 0.1)], gran)
        self.d.cap("mp_mun_water", inner, zt + 0.36, (255, 255, 255))
        self.m.cap("mp_mun_slab", inner, zt + 0.15, (255, 255, 255))
        # pillar: square shaft on a base, a cap and a ball, four spouts
        self.m.wbox("mp_mun_granite", c, ax, 0.45, 0.45, zt + 0.15, zt + 0.75, gran)
        self.m.wbox("mp_mun_granite", c, ax, 0.24, 0.24, zt + 0.75, zt + 2.55, gran)
        self.m.wbox("mp_mun_granite", c, ax, 0.34, 0.34, zt + 2.55, zt + 2.7, gran)
        self.m.blob("mp_mun_granite", np.array([c[0], c[1], zt + 2.95]), (0.2, 0.2, 0.27), gran,
                    np.random.default_rng(3), k=6)
        for s in range(4):
            dvec = ax if s % 2 == 0 else nv
            dvec = dvec * (1 if s < 2 else -1)
            p0 = np.array([*(c + dvec * 0.24), zt + 1.2])
            self.m.tube("mp_mun_white", [p0, p0 + np.array([*(dvec * 0.3), -0.04])], 0.025, (150, 128, 72), k=6)
        return round(z, 2)

    def chess(self):
        c = np.asarray(PL_CHESS)
        ax, nv = rot(PL_AZ)
        h = 2.2
        Q = [c - ax * h - nv * h, c + ax * h - nv * h, c + ax * h + nv * h, c - ax * h + nv * h]
        z = self.g(np.array([q[0] for q in Q]), np.array([q[1] for q in Q])) + 0.032
        P = [[q[0], q[1], zz] for q, zz in zip(Q, z)]
        self.d.quad("mp_mun_atlas", P, (0, 0, 1), self.A.uv("chess"), (255, 255, 255))

    def hedge(self):
        a, b = np.asarray(PL_HEDGE[0]), np.asarray(PL_HEDGE[1])
        L = float(np.hypot(*(b - a)))
        ax = (b - a) / L
        n = int(L / 2.0)
        for k in range(n):
            p = a + ax * (k + 0.5) * L / n
            z = self.g.one(*p)
            self.m.wbox("mp_mun_leaf", p, ax, L / n / 2 + 0.05, 0.45, z, z + 1.15, LAUREL, tile=1.0)
        return n

    def promenade(self):
        import shapely
        line = shapely.LineString(PL_PROM)
        poly = line.buffer(PL_PROM_W / 2, cap_style="flat")
        ax = np.asarray(PL_PROM[-1]) - np.asarray(PL_PROM[0])
        ax = ax / np.hypot(*ax)
        return self.paving(np.asarray(poly.exterior.coords)[:-1], "mp_mun_porphyry", z_off=0.03, step=1.0, tile=1.0, ax=ax)


def materials(rel):
    L = f"/levels/{LEVEL_NAME}/{rel}"
    setts = "/assets/materials/tileable/stone/italy_cobblestone_patterned/italy_cobblestone_patterned_n.dds"
    return [
        bng.material("mp_mun_plaster", color_map=f"{L}/t_mun_plaster.png", roughness=0.9, vert_color=True),
        bng.material("mp_mun_granite", color_map=f"{L}/t_mun_granite.png", roughness=0.75, vert_color=True,
                     ground_type="ROCK"),
        bng.material("mp_mun_tiles", color_map=f"{L}/t_mun_tiles.png", roughness=0.8),
        bng.material("mp_mun_setts", color_map=f"{L}/t_mun_setts.png", normal_map=setts, roughness=0.8,
                     ground_type="COBBLESTONE"),
        bng.material("mp_mun_porphyry", color_map=f"{L}/t_mun_porphyry.png", roughness=0.8, ground_type="COBBLESTONE"),
        bng.material("mp_mun_slab", color_map=f"{L}/t_mun_slab.png", roughness=0.7, ground_type="ROCK"),
        bng.material("mp_mun_leaf", color_map=f"{L}/t_mun_leaf.png", roughness=0.9, vert_color=True, ground_type="GRASS"),
        bng.material("mp_mun_water", color_map=f"{L}/t_mun_water.png", roughness=0.05, metallic=0.3),
        bng.material("mp_mun_white", color_map=f"{L}/t_mun_white.png", roughness=0.6, vert_color=True,
                     ground_type="METAL"),
        bng.material("mp_mun_atlas", color_map=f"{L}/t_mun_atlas.png", roughness=0.5, ground_type="ROCK"),
        bng.material("mp_mun_cut", color_map=f"{L}/t_mun_atlas.png", roughness=0.4, metallic=0.5, alpha_test=60,
                     ground_type="METAL"),
        bng.material("mp_mun_flag", color_map=f"{L}/t_mun_atlas.png", roughness=0.9, double_sided=True,
                     ground_type="METAL"),
    ]


# ------------------------------------------------------------------ cutting the old Municipio out
CUT_GROUPS = ("buildings", "props/shopfronts")


def cut_rule(c):
    u, v = to_mframe(c)
    return (u > -0.9) & (u < ML + 0.9) & (v > -0.9) & (v < MW + 0.9) & (c[..., 2] < RIDGE + 2.0)


def municipio_caslano_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    rel = f"art/shapes/{GROUP}"
    shape, dshape = f"{lv}/{rel}/municipio.dae", f"{lv}/{rel}/municipio_decor.dae"
    if shape in zi.NameToInfo:
        print("municipio_caslano: the level has the Municipio already, nothing done", flush=True)
        return 0
    new_files, stats = {}, {"removed": {}}
    gone, drop = set(), {}
    centre = mframe(ML / 2, MW / 2, 0)[:2]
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
    print("municipio_caslano: old pieces removed %s, emptied shapes dropped %s" % (stats["removed"], stats["objects_dropped"]),
          flush=True)
    files, A, means = textures()
    ground = Ground(zi, lv, [centre, np.asarray(PL_FOUNTAIN) + 10])
    site = Site(ground, A, means)
    stats["municipio"] = site.municipio()
    site.round_fountain(np.asarray(FOUNTAIN_M))
    for p in POTS:
        site.pot(np.asarray(p))
    for c, az in M_BENCHES:
        site.bench(np.asarray(c), az)
    # Piazza Lago
    ax, _ = rot(PL_AZ)
    stats["piazza_lago_paving_tris"] = site.paving(PL_SQUARE, "mp_mun_setts", z_off=0.025, step=1.0, tile=2.0, ax=ax)
    stats["piazza_lago_fountain_z"] = site.fountain_lago()
    site.chess()
    stats["hedge_pieces"] = site.hedge()
    stats["promenade_tris"] = site.promenade()
    for c, s in PL_BENCHES:
        pa = np.asarray(PL_PROM[-1]) - np.asarray(PL_PROM[0])
        az = math.atan2(pa[1], pa[0]) if s else PL_AZ
        site.bench(np.asarray(c), az)
    for c in PL_LAMPS:
        site.lamp(np.asarray(c))
    tmpd = os.path.join(os.environ.get("TEMP", "/tmp"), f"mun_{os.getpid()}")
    os.makedirs(tmpd, exist_ok=True)
    for fn, im in files.items():
        p = os.path.join(tmpd, fn)
        im.save(p)
        new_files[f"{lv}/{rel}/{fn}"] = open(p, "rb").read()
    items = []
    for mesh, sp, name, col, origin in ((site.m, shape, "municipio", True, np.array([*centre, 270.0])),
                                        (site.d, dshape, "municipio_decor", False, np.array([*centre, 270.0]))):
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
    print("municipio_caslano: %d + %d triangles, written in %.0f s" % (stats["triangles_municipio"],
          stats["triangles_municipio_decor"], time.time() - t0), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(stats, open(report, "w"), indent=1)
    return 0
