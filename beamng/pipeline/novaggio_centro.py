"""The centre of Novaggio by hand from the open street photos (v3.2, 2026-12-18, michi: "modella a mano il centro di
Novaggio", one thread per building group): the Ristorante Pizzeria della Posta (the old Albergo Berna-Posta) at the
junction of the Via Cantonale and Via Angelo Tamburini, and the Albergo Ristorante Belcantone on Piazza Ferrer.

The level had them as swissBUILDINGS3D houses with the generic facades of buildings_mesh (ochre plaster, brown
shutters, painted openings, the parody sign "Berno - Po..." of shopfronts.py on a wooden frame). The photos (Mapillary
2019-2021, CC BY-SA 4.0, draft release foto-novaggio; SWISSIMAGE for the roofs) show:

- Berna-Posta: white plaster, green louvred shutters on every window, a grey plinth; along its north-east side a
  single-storey porch of three round arches on granite columns, the arches edged in brick, a lean-to roof of
  terracotta tiles; the restaurant's yellow sign ("Ristorante Pizzeria della Posta") on a post at the corner of the
  garden; the garden at the junction and the terrace south of the house with tables and parasols;
- Belcantone: the south block white with grey stone pilasters at its corners and round-arched windows on the top
  floor, the block behind it olive-beige with the hotel's sign, brown shutters; the roof terrace over the garage with
  a big orange and yellow parasol.

The survey geometry (walls and roofs, from LiDAR) is right and is kept: this step re-skins it. The plaster faces
of the two buildings are taken out of the merged building shapes (every geometry, by triangle centroid in the
site's outline) and drawn again in their real colour with the same material; the painted openings, the 3D window
frames of facade_relief, the flower boxes of house_extras, edifici_veri's signs and shopfronts' props there go; then
windows with frames, sills and shutters are laid on every wall that is free in front (not against a neighbour),
by floors, and the porch, the stone pilasters, the signs, the terraces and the parasols are added. The signs
carry parodies of the names, as everywhere in the level (michi 2026-12-18): "Pizzeria della Posto", "Belcantoni".

A finishing step (after negozi_magliaso, before lod); alone: python build_level.py --finish novaggio_centro.
Not idempotent: it refuses a level that has the shapes already.
"""
import json, math, os, re, time, zipfile
import numpy as np
import shapely
from shapely.geometry import Polygon, Point
from PIL import Image, ImageDraw, ImageFilter
import bng
import optimize_level
import da_renato as dr
from config import LEVEL_NAME

GROUP = "novaggio_centro"
# Every business shows a parody of its name (michi 2026-12-18: "tutti i nomi delle aziende devono essere parodie"),
# by the rule of shopfronts.parody_name (the last vowel of the most particular word turned)
POSTA, BELC_NAME = "Posto", "Belcantoni"
CENTRE = np.array([-1030.0, 2040.0])
OSM_IDS = ("n1979288886", "n1979289465")      # Berna - Posta, Belcantone (shopfronts.HANDMADE)
PLASTER_MEAN = np.array([227.3, 226.1, 223.9])  # mean of t_bld_plaster_b (the vertex colour is tone / mean)

# ------------------------------------------------------------------ the sites (level coordinates)
BERNA = [(-1036.4, 2005.0), (-1025.3, 1993.9), (-1002.3, 2016.9), (-1013.3, 2028.0)]
BERNA_PORCH = [(-1013.4, 2029.6), (-1003.9, 2021.0), (-1006.9, 2018.4), (-1015.7, 2026.4)]
# Belcantone: the orange-tiled L of the orthophoto, split across its long axis (azimuth 42 deg) at the terrace:
# the white block to the south-west, the olive one to the north-east
BELC = Polygon([(-1043.5, 2066.0), (-1035.0, 2056.5), (-1029.5, 2061.0), (-1024.5, 2068.0), (-1021.0, 2068.5),
                (-1012.0, 2078.0), (-1019.0, 2085.0), (-1026.0, 2079.5), (-1031.5, 2081.0), (-1039.0, 2073.5)])
_AX = np.array([0.74, 0.67])
_FAR = 60.0


def _half(lo, hi):
    o = np.array([-1035.0, 2058.0])
    p = np.array([-_AX[1], _AX[0]])
    c = [o + _AX * lo + p * _FAR, o + _AX * lo - p * _FAR, o + _AX * hi - p * _FAR, o + _AX * hi + p * _FAR]
    return Polygon(c)


BELC_SPLIT = 11.0                   # m along the axis from the south-west corner
BELC_WHITE = list(BELC.intersection(_half(-_FAR, BELC_SPLIT)).exterior.coords)[:-1]
BELC_OLIVE = list(BELC.intersection(_half(BELC_SPLIT, _FAR)).exterior.coords)[:-1]
HOTEL = [(-1101.8, 2018.4), (-1085.1, 2025.6), (-1079.5, 2012.8), (-1096.1, 2005.6)]   # Hotel Novaggio (survey block)
MUNI = [(-1049.4, 1963.9), (-1058.8, 1952.2), (-1069.9, 1961.1), (-1060.5, 1972.8)]    # the municipio (cross plan)
HOTEL_NAME = "Novaggia"              # parody (michi 2026-12-18: every business name)
FLAG_AT = (-1051.5, 1957.0)          # the municipio's flag pole, on the lawn towards the road
SITES = {
    "berna": {"poly": BERNA, "wall": (244, 243, 238), "shutter": (92, 150, 96), "frame": (238, 238, 232),
              "floor": 3.0, "bay": 3.0, "door_floor": False},
    "belc_white": {"poly": BELC_WHITE, "wall": (238, 234, 222), "frame": (170, 166, 158),
                   "floor": 3.0, "bay": 2.9, "lesene": True, "shutter": None, "arch_top": True},
    "belc_olive": {"poly": BELC_OLIVE, "wall": (176, 166, 120), "shutter": (110, 74, 52), "frame": (226, 222, 210),
                   "floor": 2.9, "bay": 2.9},
    "hotel": {"poly": HOTEL, "wall": (236, 216, 168), "shutter": (74, 112, 84), "frame": (238, 236, 228),
              "floor": 2.9, "bay": 2.8},
    "municipio": {"poly": MUNI, "wall": (234, 228, 216), "shutter": (128, 134, 138), "frame": (214, 208, 196),
                  "floor": 3.2, "bay": 3.0},
}
PORCH_CUT, PORCH_ZTOP = 0.9, 639.2   # the old porch's leftovers: within 0.9 m of it and under 639.2 m
PLANE_DEG, PLANE_D = 4.0, 0.35   # faces of one wall plane
WALL_MATS = ("bld_plaster-mat", "bld_openings-mat", "bld_openings_lit-mat")
DETAIL_GROUPS = ("buildings/details", "buildings/relief", "buildings/extras", "buildings/veri", "props/shopfronts")

# colours (sRGB) from the photos
GRANITE = (176, 172, 164)
BRICK = (168, 92, 70)
TILE = (186, 104, 72)
STONE = (150, 146, 138)
SILL = (200, 196, 188)
YELLOW = (250, 206, 20)
WHITE = (240, 240, 236)
DARK = (54, 56, 58)
INTER_B, INTER_BL = "/usr/share/fonts/opentype/inter/Inter-Bold.otf", "/usr/share/fonts/opentype/inter/Inter-Black.otf"
SERIF = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"


def tone(rgb):
    """Vertex colour that makes the plaster texture come out as rgb."""
    return tuple(int(min(255, round(255 * c / m))) for c, m in zip(rgb, PLASTER_MEAN))


# ------------------------------------------------------------------ mesh in world coordinates
class Mesh(dr.Mesh):
    """da_renato's mesh, with helpers on vertical wall planes (origin o, unit s along the wall, outward n)."""

    def wquad(self, mat, pl, s0, s1, z0, z1, off, col, uv=None, tile=1.0):
        o, s, n = pl
        P = [o + s * s0 + n * off + [0, 0, z0], o + s * s1 + n * off + [0, 0, z0],
             o + s * s1 + n * off + [0, 0, z1], o + s * s0 + n * off + [0, 0, z1]]
        if uv is None:
            uv = [(s0 / tile, z0 / tile), (s1 / tile, z0 / tile), (s1 / tile, z1 / tile), (s0 / tile, z1 / tile)]
        self.quad(mat, P, n, uv, col)

    def wbox(self, mat, pl, s0, s1, z0, z1, d0, d1, col, tile=1.0, skip=()):
        """A box on the wall: s0..s1 along it, z0..z1, d0..d1 out from it."""
        o, s, n = pl
        up = np.array([0, 0, 1.0])
        P = lambda a, z, d: o + s * a + n * d + up * z
        faces = {"out": ([P(s0, z0, d1), P(s1, z0, d1), P(s1, z1, d1), P(s0, z1, d1)], n),
                 "top": ([P(s0, z1, d1), P(s1, z1, d1), P(s1, z1, d0), P(s0, z1, d0)], up),
                 "bot": ([P(s0, z0, d0), P(s1, z0, d0), P(s1, z0, d1), P(s0, z0, d1)], -up),
                 "l": ([P(s0, z0, d0), P(s0, z0, d1), P(s0, z1, d1), P(s0, z1, d0)], -s),
                 "r": ([P(s1, z0, d1), P(s1, z0, d0), P(s1, z1, d0), P(s1, z1, d1)], s)}
        for k, (Q, nn) in faces.items():
            if k in skip:
                continue
            e1 = np.linalg.norm(Q[1] - Q[0]) / tile
            e2 = np.linalg.norm(Q[3] - Q[0]) / tile
            self.quad(mat, Q, nn, [(0, 0), (e1, 0), (e1, e2), (0, e2)], col)

    def wpoly(self, mat, pl, pts, off, col, tile=1.0, uvs=None):
        """A flat polygon (s, z points or a shapely (multi)polygon, may be concave) on the wall plane at off."""
        o, s, n = pl
        for q in _tri_list(pts if hasattr(pts, "geom_type") else Polygon(pts)):
            P = [o + s * a + n * off + [0, 0, z] for a, z in q]
            uv = uvs(q) if uvs else [(a / tile, z / tile) for a, z in q]
            self.tri(mat, P, n, uv, col)

    def wtri_sides(self, mat, pl, pts, d0, d1, col):
        """The side faces of a prism standing out of the wall (s, z ring), from d0 to d1."""
        o, s, n = pl
        R = np.asarray(pts, float)
        area = 0.5 * np.sum(R[:, 0] * np.roll(R[:, 1], -1) - np.roll(R[:, 0], -1) * R[:, 1])
        for i in range(len(R)):
            a, b = R[i], R[(i + 1) % len(R)]
            e = b - a
            out2 = np.array([e[1], -e[0]]) if area > 0 else np.array([-e[1], e[0]])
            L = np.linalg.norm(out2)
            if L < 1e-6:
                continue
            out2 /= L
            nn = s * out2[0] + np.array([0, 0, out2[1]])
            Q = [o + s * a[0] + n * d0 + [0, 0, a[1]], o + s * b[0] + n * d0 + [0, 0, b[1]],
                 o + s * b[0] + n * d1 + [0, 0, b[1]], o + s * a[0] + n * d1 + [0, 0, a[1]]]
            self.quad(mat, Q, nn, [(0, 0), (1, 0), (1, 1), (0, 1)], col)


def arch_ring(c, z, r, k=12):
    """Points of a half circle (s, z) from the left foot over the top to the right foot."""
    return [(c - r * math.cos(math.pi * i / k), z + r * math.sin(math.pi * i / k)) for i in range(k + 1)]


# ------------------------------------------------------------------ textures
def textures():
    files = {}
    # louvred shutter: white slats with dark gaps (vertex-coloured), frame round them
    m = 256
    im = Image.new("RGB", (m, m * 2), (250, 250, 250))
    d = ImageDraw.Draw(im)
    for y in range(18, m * 2 - 18, 11):
        d.rectangle([14, y + 7, m - 15, y + 10], fill=(120, 120, 120))
        d.line([14, y + 6, m - 15, y + 6], fill=(255, 255, 255))
    d.rectangle([0, 0, m - 1, m * 2 - 1], outline=(200, 200, 200), width=12)
    d.rectangle([0, m - 6, m - 1, m + 6], fill=(215, 215, 215))
    files["t_nov_shutter.png"] = im
    # window glass: dark with a sky reflection, white cross frame drawn by geometry
    g = Image.new("RGB", (128, 256), (40, 46, 52))
    gd = ImageDraw.Draw(g)
    for y in range(256):
        t = y / 255
        gd.line([0, y, 127, y], fill=(int(70 - 34 * t), int(82 - 36 * t), int(96 - 40 * t)))
    gd.polygon([(10, 0), (60, 0), (20, 256), (0, 256), (0, 60)], fill=(96, 106, 118))
    files["t_nov_glass.png"] = g.filter(ImageFilter.GaussianBlur(3))
    files["t_nov_white.png"] = Image.new("RGB", (16, 16), (255, 255, 255))
    # the atlas of the signs
    A = dr.Atlas(2048)
    s = Image.new("RGB", (1000, 520), YELLOW)
    sd = ImageDraw.Draw(s)
    sd.rectangle([8, 8, 991, 511], outline=(200, 30, 30), width=10)
    dr._ctext(sd, (0, 30, 1000, 140), "RISTORANTE", dr._font(INTER_BL, 96), (200, 26, 30))
    dr._ctext(sd, (0, 150, 1000, 260), "PIZZERIA", dr._font(INTER_BL, 96), (200, 26, 30))
    dr._ctext(sd, (0, 280, 1000, 400), "DELLA " + POSTA.upper(), dr._font(INTER_BL, 110), (30, 30, 30))
    sd.rectangle([60, 430, 940, 470], fill=(200, 26, 30))
    A.put("posta", s)
    b = Image.new("RGB", (300, 300), YELLOW)
    bd = ImageDraw.Draw(b)
    bd.rectangle([6, 6, 293, 293], outline=(200, 30, 30), width=8)
    dr._ctext(bd, (0, 60, 300, 240), "Bar", dr._font(SERIF, 130), (200, 26, 30))
    A.put("bar", b)
    v = Image.new("RGB", (260, 1300), (246, 244, 236))
    vd = ImageDraw.Draw(v)
    vd.rectangle([6, 6, 253, 1293], outline=(150, 40, 40), width=10)
    f = dr._font(SERIF, 150)
    for i, ch in enumerate(BELC_NAME.upper()):
        vd.text((130, 75 + i * 120), ch, font=f, fill=(150, 30, 34), anchor="mm")
    A.put("belc_v", v)
    h = Image.new("RGB", (1400, 260), (246, 244, 236))
    hd = ImageDraw.Draw(h)
    hd.rectangle([6, 6, 1393, 253], outline=(150, 40, 40), width=8)
    dr._ctext(hd, (0, 10, 1400, 110), "ALBERGO  RISTORANTE", dr._font(INTER_B, 70), (60, 60, 60), spacing=6)
    dr._ctext(hd, (0, 110, 1400, 250), BELC_NAME, dr._font(SERIF, 120), (150, 30, 34))
    A.put("belc_h", h)
    # parasol cloth: orange and yellow gores; beige; white table cloth
    for name, cols in (("par_oy", [(240, 120, 30), (252, 204, 40)]), ("par_beige", [(232, 222, 200), (222, 212, 190)]),
                       ("par_red", [(200, 40, 36), (226, 222, 214)]),
                       ("par_blue", [(40, 92, 170), (40, 92, 170)])):
        p = Image.new("RGB", (256, 256), cols[0])
        pd = ImageDraw.Draw(p)
        for k in range(0, 256, 32):
            pd.rectangle([k, 0, k + 15, 255], fill=cols[1])
        A.put(name, p)
    h = Image.new("RGB", (1000, 170), (40, 72, 56))
    hd = ImageDraw.Draw(h)
    hd.rectangle([5, 5, 994, 164], outline=(214, 190, 120), width=8)
    dr._ctext(hd, (0, 14, 1000, 156), "ALBERGO " + HOTEL_NAME.upper(), dr._font(SERIF, 86), (240, 226, 180))
    A.put("hotel", h)
    mu = Image.new("RGB", (700, 130), (236, 232, 222))
    md = ImageDraw.Draw(mu)
    dr._ctext(md, (0, 10, 700, 120), "MUNICIPIO", dr._font(SERIF, 84), (60, 60, 62), spacing=6)
    A.put("muni", mu)
    fl = Image.new("RGB", (200, 200), (218, 30, 36))
    fd = ImageDraw.Draw(fl)
    fd.rectangle([82, 38, 118, 162], fill=(255, 255, 255))
    fd.rectangle([38, 82, 162, 118], fill=(255, 255, 255))
    A.put("flag_ch", fl)
    files["t_nov_atlas.png"] = A.im.convert("RGB")
    return files, A


def materials(rel):
    L = f"/levels/{LEVEL_NAME}/{rel}"
    return [
        bng.material("mp_nov_shutter", color_map=f"{L}/t_nov_shutter.png", roughness=0.6, vert_color=True,
                     ground_type="WOOD"),
        bng.material("mp_nov_glass", color_map=f"{L}/t_nov_glass.png", roughness=0.08, metallic=0.5,
                     ground_type="METAL"),
        bng.material("mp_nov_white", color_map=f"{L}/t_nov_white.png", roughness=0.7, vert_color=True,
                     ground_type="ROCK"),
        bng.material("mp_nov_atlas", color_map=f"{L}/t_nov_atlas.png", roughness=0.6, ground_type="METAL"),
        bng.material("mp_nov_cloth", color_map=f"{L}/t_nov_atlas.png", roughness=0.85, double_sided=True,
                     ground_type="METAL"),
    ]


# ------------------------------------------------------------------ reading the merged shapes
def _geometries(s):
    for gm in re.finditer(r'<geometry id="([^"]+)".*?</geometry>', s, re.S):
        yield gm


def _vertical(P):
    n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    L = np.linalg.norm(n, axis=1) + 1e-12
    return np.abs(n[:, 2]) / L < 0.1, n / L[:, None]


def _facing(t, n):
    """The triangle wound to face n (the clipped pieces lose the winding of the face they come from)."""
    return t if np.dot(np.cross(t[1] - t[0], t[2] - t[0]), n) >= 0 else t[[0, 2, 1]]


def touches(P, area, mat):
    """Which triangles (n, 3, 3) the step takes over: plaster walls whose foot line crosses the area (they are
    clipped there and the rest drawn again as it was), other wall materials by centroid."""
    C = P.mean(1)
    inside = shapely.contains_xy(area, C[:, 0], C[:, 1])
    if mat != "bld_plaster-mat":
        return inside
    vert, _ = _vertical(P)
    k = inside.copy()
    for i in np.where(vert & ~inside)[0]:
        q = P[i, :, :2]
        d = q[:, None] - q[None]
        a, b = np.unravel_index(np.argmax((d ** 2).sum(-1)), (3, 3))
        seg = shapely.LineString([q[a], q[b]])
        if seg.length > 0.05 and seg.intersection(area).length > 0.05:
            k[i] = True
    return k


def plaster_of(s, pos, polys, area):
    """The plaster triangles (world) the step takes over, clipped to the sites: ({site: [(3, 3) corners]},
    [((3, 3) corners outside every site, rgb)])."""
    out, rest = {}, []
    gm = next(_geometries(s))
    gid, G = gm.group(1), gm.group(0)
    arr = lambda k: re.search(r'<float_array id="%s-%s"[^>]*>([^<]*)</float_array>' % (re.escape(gid), k), G)
    V = np.fromstring(arr("pa").group(1), np.float64, sep=" ").reshape(-1, 3) + pos
    ca = arr("ca")
    CA = np.fromstring(ca.group(1), np.float64, sep=" ").reshape(-1, 4) if ca else None
    for b in re.finditer(r'<triangles material="([^"]+)" count="(\d+)">(.*?)<p>([^<]*)</p>\s*</triangles>', G, re.S):
        if b.group(1) != "bld_plaster-mat":
            continue
        inputs = re.findall(r'<input semantic="(\w+)"[^>]*offset="(\d+)"', b.group(3))
        off = {k: int(v) for k, v in inputs}
        stride = len(inputs)
        idx = np.fromstring(b.group(4), np.int64, sep=" ").reshape(-1, 3, stride)
        P = V[idx[:, :, 0]]
        k = touches(P, area, b.group(1))
        vert, nrm = _vertical(P)
        for i in np.where(k)[0]:
            t = P[i]
            col = (tuple(int(round(255 * c)) for c in CA[idx[i, :, off["COLOR"]]].mean(0)[:3])
                   if CA is not None and "COLOR" in off else (255, 255, 255))
            if not vert[i]:
                c = t.mean(0)
                for site, pg in polys.items():
                    if pg.contains(Point(c[0], c[1])):
                        out.setdefault(site, []).append(t)
                        break
                else:
                    rest.append((t, col))
                continue
            h = np.array([-nrm[i, 1], nrm[i, 0]])
            if not np.linalg.norm(h) > 1e-9:            # corners on one upright line (a zone's facade): nothing to see
                continue
            h /= np.linalg.norm(h)
            o = t[0, :2]
            st = Polygon([(float(np.dot(p[:2] - o, h)), float(p[2])) for p in t])
            if st.area < 1e-6:
                continue
            line = shapely.LineString([o - h * 500, o + h * 500])
            left = st
            for site, pg in polys.items():
                iv = line.intersection(pg.buffer(1e-3))
                boxes = [shapely.box(min(float(np.dot(np.array(c)[:2] - o, h)) for c in g.coords),
                                     -1e4, max(float(np.dot(np.array(c)[:2] - o, h)) for c in g.coords), 1e4)
                         for g in shapely.get_parts(iv) if g.length > 0]
                if not boxes:
                    continue
                piece = st.intersection(shapely.union_all(boxes))
                left = left.difference(shapely.union_all(boxes))
                for q in _tri_list(piece) if piece.area > 1e-4 else []:
                    out.setdefault(site, []).append(_facing(np.array([[*(o + h * a), z] for a, z in q]), nrm[i]))
            for q in _tri_list(left) if left.area > 1e-4 else []:
                rest.append((_facing(np.array([[*(o + h * a), z] for a, z in q]), nrm[i]), col))
    return out, rest


def roofs_and_walls(zi, files):
    """All roof triangles and vertical wall triangles (world) of the merged building shapes near the centre."""
    roofs, walls = [], []
    for sn, pos in files:
        V, N, T, C, parts, node = optimize_level.parse(zi.read(sn).decode("utf-8"))
        V = V + pos
        for mat, P in parts:
            tri = V[P[:, 0].reshape(-1, 3)]
            c = tri.mean(1)
            k = np.hypot(c[:, 0] - CENTRE[0], c[:, 1] - CENTRE[1]) < 140
            tri = tri[k]
            n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
            nz = n[:, 2] / (np.linalg.norm(n, axis=1) + 1e-12)
            if "roof" in mat:
                roofs.append(tri[nz > 0.15])
            walls.append(tri[np.abs(nz) < 0.1])
    return np.concatenate(roofs), np.concatenate(walls)


# ------------------------------------------------------------------ walls and windows
def wall_planes(tris):
    """Group vertical triangles into planes (normals within PLANE_DEG, offsets within PLANE_D, single link):
    [((o, s, n), polygon in (s, z), triangles)]."""
    items = []
    for t in tris:
        n = np.cross(t[1] - t[0], t[2] - t[0])
        L = np.linalg.norm(n)
        if L < 1e-6 or abs(n[2]) / L > 0.1:
            continue
        n2 = n[:2] / np.linalg.norm(n[:2])
        items.append((t, n2, float(np.dot(t.mean(0)[:2], n2))))
    parent = list(range(len(items)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    cosmax = math.cos(math.radians(PLANE_DEG))
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            if np.dot(items[i][1], items[j][1]) > cosmax and abs(items[i][2] - items[j][2]) < PLANE_D:
                parent[find(i)] = find(j)
    groups = {}
    for i, it in enumerate(items):
        groups.setdefault(find(i), []).append(it)
    planes = []
    for L in groups.values():
        w = np.array([np.linalg.norm(np.cross(x[0][1] - x[0][0], x[0][2] - x[0][0])) for x in L])
        n2 = (np.array([x[1] for x in L]) * w[:, None]).sum(0)
        n2 /= np.linalg.norm(n2)
        d = float(np.max([np.dot(x[0].mean(0)[:2], n2) for x in L]))     # the outermost face
        n = np.array([n2[0], n2[1], 0.0])
        s = np.array([-n2[1], n2[0], 0.0])
        o = np.array([n2[0] * d, n2[1] * d, 0.0])
        polys = []
        for t, _, _ in L:
            pg = Polygon([(float(np.dot(p - o, s)), float(p[2])) for p in t])
            if pg.area > 1e-4:
                polys.append(pg.buffer(0.02))
        if not polys:
            continue
        U = shapely.union_all(polys).buffer(-0.02)
        if U.area < 4.0:
            continue
        planes.append(((o, s, n), U, [x[0] for x in L]))
    return planes


class Site:
    def __init__(self, key, cfg, plaster, neighbours, A, rng):
        self.key, self.cfg, self.A, self.rng = key, cfg, A, rng
        self.tris = [t for m, t in plaster if m == "bld_plaster-mat"]
        self.nbt = neighbours                 # roof triangles of the other buildings (world)
        self.nb = shapely.STRtree([Polygon(t[:, :2]) for t in neighbours])
        self.windows = 0
        self.lesene = 0

    def redraw(self, m):
        """The plaster again, in the site's colour, uvs along the wall (3 m tile)."""
        col = tone(self.cfg["wall"])
        for t in self.tris:
            n = np.cross(t[1] - t[0], t[2] - t[0])
            L = np.linalg.norm(n)
            if L < 1e-9:
                continue
            n = n / L
            if abs(n[2]) > 0.9:
                uv = [(p[0] / 3.0, p[1] / 3.0) for p in t]
            else:
                h = np.array([-n[1], n[0]])
                h /= max(np.linalg.norm(h), 1e-9)
                uv = [((p[0] * h[0] + p[1] * h[1]) / 3.0, p[2] / 3.0) for p in t]
            m.tri("bld_plaster", t, n, uv, col)

    def free(self, pl, s, z):
        """In front of the wall at (s, z) there is no other building standing higher than z (party walls stay
        blind; a lower roof in front, such as a garage terrace, does not hide the window)."""
        o, sv, n = pl
        for d in (0.6, 1.5):
            p = o + sv * s + n * d
            for i in self.nb.query(Point(p[0], p[1]), predicate="intersects"):
                t = self.nbt[i]
                nn = np.cross(t[1] - t[0], t[2] - t[0])
                if abs(nn[2]) < 1e-6:
                    continue
                zr = t[0, 2] - (nn[0] * (p[0] - t[0, 0]) + nn[1] * (p[1] - t[0, 1])) / nn[2]
                if zr > z - 0.3:
                    return False
        return True

    def windows_on(self, m, pl, U):
        cfg = self.cfg
        o, sv, n = pl
        s0, z0, s1, z1 = U.bounds
        W = s1 - s0
        if W < 2.4:
            return
        inner = U.buffer(-0.2)
        bay = cfg["bay"]
        nb = max(1, int(round((W - 1.4) / bay)))
        step = (W - 1.4) / nb if nb > 1 else 0
        cols = [s0 + 0.7 + step * (i + 0.5) for i in range(nb)] if nb > 1 else [(s0 + s1) / 2]
        if cfg.get("lesene") and len(cols) > 1:
            # grey stone strips between the window columns and at the ends (photos 29-30 of the site)
            xs = [s0 + 0.3] + [(a + b) / 2 for a, b in zip(cols[:-1], cols[1:])] + [s1 - 0.3]
            for x in xs:
                st = inner.intersection(shapely.box(x - 0.22, z0, x + 0.22, z1 - 0.35))
                for g in shapely.get_parts(st):
                    if g.area > 0.5:
                        a_, zb, b_, zt_ = g.bounds
                        m.wbox("bld_stone", pl, a_, b_, zb, zt_, 0.0, 0.04, (255, 255, 255), tile=2.0, skip=("bot",))
                        self.lesene += 1
        fl = cfg["floor"]
        nfl = int((z1 - z0 - 1.2) // fl)
        ww, wh = 0.9, 1.45
        floors = []
        for f in range(max(nfl, 0) + 1):
            sill = z0 + 0.9 + f * fl
            top = sill + wh
            if top > z1 - 0.5:
                break
            floors.append((sill, top, bool(cfg.get("arch_top")) and (top + fl > z1 - 0.5 or f == nfl)))

        def fits(c, sill, top, arch):
            sh = 0.48 if (not arch and cfg.get("shutter")) else 0.0
            box = shapely.box(c - ww / 2 - sh - 0.05, sill - 0.1, c + ww / 2 + sh + 0.05, top + (0.5 if arch else 0.15))
            return inner.contains(box) and self.free(pl, c, sill + 0.3)

        # each column moves a little (the same on every floor) to clear a neighbour's eaves or a wall corner
        width = ww + (0.96 if cfg.get("shutter") else 0.0) + 0.4
        placed = []
        for c in cols:
            best = None
            for d in (0.0, -0.4, 0.4, -0.8, 0.8):
                if any(abs(c + d - q) < width for q in placed):
                    continue
                k = sum(fits(c + d, *fl_) for fl_ in floors)
                if k and (best is None or k > best[0]):
                    best = (k, c + d)
            if best is None:
                continue
            placed.append(best[1])
            for sill, top, arch in floors:
                if fits(best[1], sill, top, arch):
                    self.window(m, pl, best[1], sill, ww, wh, arch)
                    self.windows += 1

    def window(self, m, pl, c, sill, ww, wh, arch=False):
        cfg = self.cfg
        fc = cfg["frame"]
        a, b, top = c - ww / 2, c + ww / 2, sill + wh
        if arch:
            r = ww / 2 + 0.05
            ring = [(a - 0.05, sill)] + arch_ring(c, top, r)[0:] + [(b + 0.05, sill)]
            m.wpoly("mp_nov_glass", pl, ring, 0.012, (255, 255, 255),
                    uvs=lambda q: [((x - a) / ww, (z - sill) / (wh + r)) for x, z in q])
            outer = [(a - 0.17, sill)] + arch_ring(c, top, r + 0.12) + [(b + 0.17, sill)]
            band = Polygon(outer).difference(Polygon(ring))
            m.wpoly("mp_nov_white", pl, band, 0.05, fc)
            m.wtri_sides("mp_nov_white", pl, outer, 0.0, 0.05, fc)
            m.wbox("mp_nov_white", pl, c - 0.025, c + 0.025, sill, top + r - 0.05, 0.0, 0.03, (236, 236, 230))
        else:
            m.wquad("mp_nov_glass", pl, a, b, sill, top, 0.012, (255, 255, 255),
                    uv=[(0, 0), (1, 0), (1, 1), (0, 1)])
            for s0_, s1_, z0_, z1_ in ((a - 0.12, a, sill, top + 0.12), (b, b + 0.12, sill, top + 0.12),
                                       (a, b, top, top + 0.12)):
                m.wbox("mp_nov_white", pl, s0_, s1_, z0_, z1_, 0.0, 0.05, fc, skip=("bot",) if z0_ == top else ())
            m.wbox("mp_nov_white", pl, c - 0.025, c + 0.025, sill, top, 0.0, 0.03, (236, 236, 230))
            m.wbox("mp_nov_white", pl, a, b, sill + wh * 0.62, sill + wh * 0.62 + 0.05, 0.0, 0.03, (236, 236, 230))
            # open shutters, one each side
            sc = tone_s(cfg["shutter"]) if cfg.get("shutter") else None
            for s0_, s1_ in ((a - 0.12 - ww / 2, a - 0.12), (b + 0.12, b + 0.12 + ww / 2)):
                if sc:
                    m.wbox("mp_nov_shutter", pl, s0_, s1_, sill, top, 0.03, 0.065, sc, tile=1.0)
        m.wbox("mp_nov_white", pl, a - 0.17, b + 0.17, sill - 0.07, sill, 0.0, 0.09, SILL)


def tone_s(rgb):
    return tuple(int(min(255, round(c * 255 / 238))) for c in rgb)


# ------------------------------------------------------------------ the particular pieces
def ground(roads, x, y, default):
    """Height of the highest road / yard / pavement face under (x, y) (the meshes the garden stands on)."""
    best = None
    for t in roads:
        pass
    return default


class Pieces:
    def __init__(self, m, A, gz, roofz):
        self.m, self.A, self.gz, self.roofz = m, A, gz, roofz

    def plane(self, p0, p1):
        """Wall plane through p0 -> p1 (xy), outward to the left of the direction: (o, s, n), length."""
        p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
        s = p1 - p0
        L = float(np.linalg.norm(s))
        s /= L
        n = np.array([s[1], -s[0]])
        return (np.array([p0[0], p0[1], 0.0]), np.array([s[0], s[1], 0.0]), np.array([n[0], n[1], 0.0])), L

    def sign(self, pl, c, z0, w, h, cell, off):
        A, m = self.A, self.m
        o, s, n = pl
        m.wquad("mp_nov_atlas", pl, c - w / 2, c + w / 2, z0, z0 + h, off, (255, 255, 255), uv=A.uv(cell))

    def porch(self):
        """Berna-Posta: three round arches on granite columns, brick edges, lean-to tile roof (north-east side)."""
        m = self.m
        out_a, out_b = np.array(BERNA_PORCH[0]), np.array(BERNA_PORCH[1])   # the outer (north-east) edge
        pl, L = self.plane(out_b, out_a)                                     # outward to the north-east
        o, s, n = pl
        depth = 3.0
        z = self.gz(*((out_a + out_b) / 2)) - 0.05
        ncol = max(3, int(round((L - 0.6) / 2.8)))
        span = (L - 0.6) / ncol
        r = span / 2 - 0.25
        spring = 1.95                                                        # height of the arches' springing
        zs, zt = z + 0.0, z + max(3.05, spring + r + 0.35)                   # floor, top of the front wall
        # floor slab of the porch (granite slabs)
        inner = lambda a: o + s * a - n * depth
        m.wbox("mp_nov_white", pl, 0.0, L, z - 0.25, z + 0.06, -depth, 0.15, (170, 166, 158), skip=("bot",))
        # the front wall with its arches
        front = shapely.box(0.0, zs, L, zt)
        holes = []
        for i in range(ncol):
            c = 0.3 + span * (i + 0.5)
            ring = [(c - r, zs)] + arch_ring(c, zs + spring, r)[1:-1] + [(c + r, zs)]
            ring = [(c - r, zs)] + [(c - r, zs + spring)] + arch_ring(c, zs + spring, r)[1:-1] + [(c + r, zs + spring), (c + r, zs)]
            holes.append(Polygon(ring))
            # brick edge round the arch
            br = Polygon([(c - r - 0.14, zs + spring)] + arch_ring(c, zs + spring, r + 0.14)[1:-1] + [(c + r + 0.14, zs + spring)]).difference(
                Polygon([(c - r, zs + spring)] + arch_ring(c, zs + spring, r)[1:-1] + [(c + r, zs + spring)]))
            m.wpoly("mp_nov_white", pl, br, 0.012, BRICK)
            # granite column under each side of the arch
            for cc in (c - r - 0.12, c + r + 0.12):
                m.wbox("mp_nov_white", pl, cc - 0.15, cc + 0.15, zs, zs + spring, -0.15, 0.13, GRANITE)
                m.wbox("mp_nov_white", pl, cc - 0.2, cc + 0.2, zs + spring - 0.1, zs + spring + 0.03, -0.2, 0.17, GRANITE)
                m.wbox("mp_nov_white", pl, cc - 0.2, cc + 0.2, zs, zs + 0.12, -0.2, 0.17, GRANITE)
        wall = front.difference(shapely.union_all(holes))
        col = tone((244, 243, 238))
        m.wpoly("bld_plaster", pl, wall, 0.0, col, tile=3.0)
        # its back face (seen from under the porch) and the arch soffits
        o2 = (o - n * 0.15, s, -n)
        for t in _tri_list(wall):
            P = [o - n * 0.15 + s * a + [0, 0, zz] for a, zz in t]
            m.tri("bld_plaster", P, -n, [(a / 3, zz / 3) for a, zz in t], col)
        for i in range(ncol):
            c = 0.3 + span * (i + 0.5)
            r = span / 2 - 0.25
            pts = arch_ring(c, zs + spring, r)
            for (a0, z0_), (a1, z1_) in zip(pts[:-1], pts[1:]):
                P = [o + s * a0 + [0, 0, z0_], o + s * a1 + [0, 0, z1_], o + s * a1 - n * 0.15 + [0, 0, z1_],
                     o + s * a0 - n * 0.15 + [0, 0, z0_]]
                cen = np.array([c, zs + spring])
                mid = np.array([(a0 + a1) / 2, (z0_ + z1_) / 2])
                dn = cen - mid
                nn = s * dn[0] + np.array([0, 0, dn[1]])
                m.quad("bld_plaster", P, nn, [(0, 0), (1, 0), (1, 1), (0, 1)], col)
            for a in (c - r, c + r):
                sgn = 1 if a > c else -1
                P = [o + s * a + [0, 0, zs], o + s * a + [0, 0, zs + spring], o + s * a - n * 0.15 + [0, 0, zs + spring],
                     o + s * a - n * 0.15 + [0, 0, zs]]
                m.quad("bld_plaster", P, -s * sgn, [(0, 0), (1, 0), (1, 1), (0, 1)], col)
        # end walls (open, only the pillars) and the cornice
        for a in (0.0, L):
            m.wbox("bld_plaster", pl, a - 0.2 if a else a, a if a else a + 0.2, zs, zt, -depth, 0.0, col, tile=3.0)
        m.wbox("mp_nov_white", pl, -0.1, L + 0.1, zt - 0.12, zt, -0.15, 0.08, (236, 234, 228))
        # lean-to roof of tiles, from the house wall (3.9 m) down to the front (3.15 m), 0.45 m eaves
        zh, zf = zt + 0.85, zt + 0.1
        e = 0.45
        P = [o + s * (-e) + n * e + [0, 0, zf - 0.08], o + s * (L + e) + n * e + [0, 0, zf - 0.08],
             o + s * (L + e) - n * depth + [0, 0, zh], o + s * (-e) - n * depth + [0, 0, zh]]
        up = np.cross(P[1] - P[0], P[3] - P[0])
        if up[2] < 0:
            up = -up
        Lr = np.linalg.norm(P[3] - P[0])
        m.quad("bld_roof_tegole", P, up, [(0, 0), ((L + 2 * e) / 4.0, 0), ((L + 2 * e) / 4.0, Lr / 4.0), (0, Lr / 4.0)],
               (255, 255, 255))
        m.quad("mp_nov_white", P[::-1], -up, [(0, 0), (1, 0), (1, 1), (0, 1)], (196, 160, 130))
        # rafter tails / gutter edge
        m.tube("mp_nov_white", [P[0] + [0, 0, -0.04], P[1] + [0, 0, -0.04]], 0.06, (150, 150, 148), k=6)
        # the Bar sign on the front wall, between the second and third arch
        self.sign(pl, 0.3 + span * 2.0, zs + 2.35, 0.45, 0.45, "bar", 0.03)
        return pl, L

    def posta_sign(self, x, y):
        m = self.m
        z = self.gz(x, y)
        pl, _ = self.plane((x, y), (x + math.cos(math.radians(-42)), y + math.sin(math.radians(-42))))
        o, s, n = pl
        for a in (-0.75, 0.75):
            m.tube("mp_nov_white", [np.array([x, y, z - 0.2]) + s * a, np.array([x, y, z + 3.1]) + s * a], 0.04, (90, 92, 94))
        m.wbox("mp_nov_white", pl, -0.82, 0.82, z + 2.1, z + 3.0, -0.04, 0.04, (220, 180, 20))
        self.sign(pl, 0.0, z + 2.12, 1.6, 0.85, "posta", 0.045)
        pl2 = (o, -s, -n)
        self.sign(pl2, 0.0, z + 2.12, 1.6, 0.85, "posta", 0.045)

    def flag(self, x, y, cell, h=8.0):
        m = self.m
        z = self.gz(x, y)
        m.tube("mp_nov_white", [(x, y, z - 0.3), (x, y, z + h)], 0.045, (226, 226, 222), k=8)
        m.wbox("mp_nov_white", self.plane((x, y), (x + 1, y))[0], -0.25, 0.25, z - 0.2, z + 0.08, -0.25, 0.25, GRANITE)
        pl = (np.array([x, y, 0.0]) + [0.06, 0, 0], np.array([1.0, 0, 0]), np.array([0, -1.0, 0]))
        self.sign(pl, 0.75, z + h - 1.55, 1.5, 1.5, cell, 0.0)
        pl2 = (np.array([x, y, 0.0]) + [0.06, 0, 0], np.array([-1.0, 0, 0]), np.array([0, 1.0, 0]))
        self.sign(pl2, -0.75, z + h - 1.55, 1.5, 1.5, cell, 0.0)

    def table(self, x, y, z, r=0.45, cloth=True):
        m = self.m
        m.tube("mp_nov_white", [(x, y, z), (x, y, z + 0.72)], 0.03, (80, 80, 80), k=6)
        k = 10
        top = [(x + r * math.cos(2 * math.pi * i / k), y + r * math.sin(2 * math.pi * i / k)) for i in range(k)]
        for i in range(k):
            a, b = top[i], top[(i + 1) % k]
            m.tri("mp_nov_white", [(x, y, z + 0.75), (a[0], a[1], z + 0.75), (b[0], b[1], z + 0.75)], (0, 0, 1),
                  [(0, 0), (1, 0), (0, 1)], WHITE)
            if cloth:
                m.quad("mp_nov_white", [(a[0], a[1], z + 0.55), (b[0], b[1], z + 0.55), (b[0], b[1], z + 0.75),
                                        (a[0], a[1], z + 0.75)], ((a[0] + b[0]) / 2 - x, (a[1] + b[1]) / 2 - y, 0),
                       [(0, 0), (1, 0), (1, 1), (0, 1)], WHITE)
        for i in range(4):
            ang = math.pi / 2 * i + 0.4
            cx, cy = x + 0.75 * math.cos(ang), y + 0.75 * math.sin(ang)
            pl, _ = self.plane((cx, cy), (cx - math.sin(ang), cy + math.cos(ang)))
            m.wbox("mp_nov_white", pl, -0.21, 0.21, z + 0.42, z + 0.46, -0.21, 0.21, (236, 236, 232))
            m.wbox("mp_nov_white", pl, -0.21, 0.21, z + 0.46, z + 0.9, 0.17, 0.21, (236, 236, 232))
            for a, b in ((-0.18, -0.18), (0.18, -0.18), (-0.18, 0.18), (0.18, 0.18)):
                p = np.array([cx, cy]) + a * np.array([-math.sin(ang), math.cos(ang)]) + b * np.array([math.cos(ang), math.sin(ang)])
                m.tube("mp_nov_white", [(p[0], p[1], z), (p[0], p[1], z + 0.42)], 0.015, (220, 220, 218), k=4)

    def parasol(self, x, y, z, r, cell, h=2.5, square=False):
        m, A = self.m, self.A
        m.tube("mp_nov_white", [(x, y, z), (x, y, z + h + 0.25)], 0.035, (230, 230, 226), k=6)
        k = 4 if square else 8
        u0, v0, u1, v1 = A.cells[cell]
        apex = (x, y, z + h + 0.35)
        rim = [(x + r * math.cos(2 * math.pi * (i + 0.5) / k), y + r * math.sin(2 * math.pi * (i + 0.5) / k), z + h - 0.15)
               for i in range(k)]
        for i in range(k):
            a, b = rim[i], rim[(i + 1) % k]
            P = np.array([apex, a, b])
            nn = np.cross(P[1] - P[0], P[2] - P[0])
            if nn[2] < 0:
                nn = -nn
            uvs = [((u0 + u1) / 2, v1), (u0 + (u1 - u0) * (i % 2), v0), (u0 + (u1 - u0) * ((i + 1) % 2), v0)]
            m.tri("mp_nov_cloth", P, nn, uvs, (255, 255, 255))
            m.quad("mp_nov_cloth", [a, b, (b[0], b[1], b[2] - 0.22), (a[0], a[1], a[2] - 0.22)],
                   ((a[0] + b[0]) / 2 - x, (a[1] + b[1]) / 2 - y, 0), [(u0, v0), (u1, v0), (u1, v0 + 0.02), (u0, v0 + 0.02)],
                   (255, 255, 255))
        m.wbox("mp_nov_white", self.plane((x, y), (x + 1, y))[0], -0.3, 0.3, z, z + 0.12, -0.3, 0.3, (60, 60, 60))


def _tri_list(pg):
    """Triangles (3, 2) of a (multi)polygon, constrained to its outline and holes."""
    out = []
    for t in shapely.get_parts(shapely.constrained_delaunay_triangles(pg.buffer(0))):
        q = np.array(t.exterior.coords)[:3]
        if abs((q[1, 0] - q[0, 0]) * (q[2, 1] - q[0, 1]) - (q[2, 0] - q[0, 0]) * (q[1, 1] - q[0, 1])) > 1e-8:
            out.append(q)
    return out


# ------------------------------------------------------------------ the step
def novaggio_centro_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    rel = f"art/shapes/{GROUP}"
    shape, dshape = f"{lv}/{rel}/novaggio.dae", f"{lv}/{rel}/novaggio_decor.dae"
    if shape in zi.NameToInfo:
        print("novaggio_centro: the level has the shapes already, nothing done", flush=True)
        return 0
    polys = {k: Polygon(v["poly"]) for k, v in SITES.items()}
    cut_all = shapely.union_all(list(polys.values()))
    porch = Polygon(BERNA_PORCH)
    detail_zone = shapely.union_all([cut_all.buffer(0.9), porch.buffer(0.9)])
    # round the old porch (its metal roof, gutters and posts reach out of its outline), not the house's own walls,
    # and only up to the porch's height (the house's eaves gutters above it stay)
    porch_cut = porch.buffer(PORCH_CUT).difference(Polygon(BERNA).buffer(0.05))
    porch_ztop = PORCH_ZTOP
    new_files, stats = {}, {"removed": {}}
    gone, drop = set(), {}
    plaster, plaster_rest = {}, []
    bld_files = []
    for f in zi.namelist():
        if not f.endswith("items.level.json"):
            continue
        main = f == f"{lv}/main/MissionGroup/buildings/items.level.json"
        det = any(f"/MissionGroup/{g}/" in f for g in DETAIL_GROUPS)
        if not (main or det):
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
            if not (np.hypot(V[:, 0] - CENTRE[0], V[:, 1] - CENTRE[1]) < 120).any():
                continue
            if main:
                bld_files.append((sn, pos))
                got, rest = plaster_of(s, pos, polys, cut_all)
                for k, L in got.items():
                    plaster.setdefault(k, []).extend(("bld_plaster-mat", t) for t in L)
                plaster_rest.extend(rest)

                def rule(P, mat):
                    return touches(P, cut_all, mat)

                def rule_porch(c):
                    return (shapely.contains_xy(porch, c[..., 0], c[..., 1])
                            | (shapely.contains_xy(porch_cut, c[..., 0], c[..., 1]) & (c[..., 2] < porch_ztop)))

                # walls and painted openings of the sites; the whole porch annex (walls and its metal roof)
                s2, nrem = _cut_mats(s, pos, rule, WALL_MATS)
                s2, nrem2 = _cut_mats(s2, pos, lambda P, mat: rule_porch(P.mean(1)), None)
                nrem += nrem2
            else:
                if "/MissionGroup/buildings/details/" in f:
                    rule = lambda c: shapely.contains_xy(porch_cut, c[..., 0], c[..., 1]) & (c[..., 2] < porch_ztop)
                else:
                    rule = lambda c: shapely.contains_xy(detail_zone, c[..., 0], c[..., 1])
                s2, nrem, _ = dr.rewrite_dae(s, pos, rule)
            if nrem:
                stats["removed"][sn.rsplit("/", 1)[1]] = stats["removed"].get(sn.rsplit("/", 1)[1], 0) + nrem
                if "<triangles" in s2:
                    new_files[sn] = s2.encode("utf-8")
                else:
                    gone.add(sn)
                    drop.setdefault(f, set()).add(o.get("persistentId"))
    for f, ids in drop.items():
        keep = [l for l in zi.read(f).decode("utf-8").splitlines() if l.strip() and json.loads(l).get("persistentId") not in ids]
        new_files[f] = ("\n".join(keep) + "\n").encode("utf-8")
    stats["objects_dropped"] = sorted(g.rsplit("/", 1)[1] for g in gone)
    print("novaggio_centro: removed %s, dropped %s" % (stats["removed"], stats["objects_dropped"]), flush=True)

    roofs, _ = roofs_and_walls(zi, bld_files)
    rc = roofs.mean(1)
    own = shapely.contains_xy(cut_all.buffer(0.5), rc[:, 0], rc[:, 1]) | shapely.contains_xy(porch, rc[:, 0], rc[:, 1])
    nb = [t for t in roofs[~own] if Polygon(t[:, :2]).area > 1e-3]

    files, A = textures()
    m, d = Mesh(), Mesh()
    rng = np.random.default_rng(18)
    gz = _ground(root, lv)
    for t, col in plaster_rest:
        n_ = np.cross(t[1] - t[0], t[2] - t[0])
        n_ = n_ / (np.linalg.norm(n_) + 1e-12)
        h = np.array([-n_[1], n_[0]]) / (np.linalg.norm(n_[:2]) + 1e-12)
        m.tri("bld_plaster", t, n_, [((p[0] * h[0] + p[1] * h[1]) / 3.0, p[2] / 3.0) for p in t], col)
    stats["plaster_kept_outside"] = len(plaster_rest)
    stats["windows"] = {}
    sites = {}
    for key, cfg in SITES.items():
        st = Site(key, cfg, plaster.get(key, []), nb, A, rng)
        st.redraw(m)
        planes = wall_planes(st.tris)
        for pl, U, _ in planes:
            st.windows_on(d, pl, U)
        stats["windows"][key] = st.windows
        sites[key] = (st, planes)
    P = Pieces(d, A, gz, None)
    stats["lesene"] = sites["belc_white"][0].lesene
    P.m = m
    P.porch()
    P.m = d
    P.posta_sign(-995.2, 2017.6)
    # the garden at the junction (under the trees) and the terrace south of the house
    for (x, y) in ((-1001.5, 2016.0), (-999.0, 2013.0), (-1002.5, 2011.5), (-999.5, 2009.0)):
        P.table(x, y, gz(x, y))
    for (x, y, r, c) in ((-1000.5, 2018.5, 1.4, "par_red"), (-1001.0, 2011.0, 1.4, "par_red")):
        P.parasol(x, y, gz(x, y), r, c)
    for (x, y) in ((-1019.5, 2003.0), (-1016.0, 2001.0), (-1013.0, 2004.0)):
        P.table(x, y, gz(x, y))
        P.parasol(x, y, gz(x, y), 1.6, "par_beige", h=2.6, square=True)
    # Belcantone: the signs on the olive block, the parasol on the garage terrace
    bz = _roof_z(roofs, -1025.5, 2063.5)
    if bz is not None:
        P.parasol(-1025.5, 2063.5, bz, 2.2, "par_oy", h=2.6)
        P.table(-1025.5, 2063.5, bz)
        P.table(-1023.0, 2066.0, bz)
    _belc_signs(P, sites["belc_olive"][1])
    # Hotel Novaggio: its name over the street side, tables and the blue parasol in the garden south of it
    _wall_sign(P, sites["hotel"][1], lambda n: n[0] - n[1], "hotel", 4.6, 0.8, 0.6)
    for (x, y) in ((-1088.5, 2005.0), (-1086.0, 2006.5)):
        P.table(x, y, gz(x, y))
    P.parasol(-1088.5, 2005.0, gz(-1088.5, 2005.0), 1.5, "par_blue", h=2.5, square=True)
    # the municipio: lettering on the long side over the car park (its entrance side), the Swiss flag on the lawn
    _wall_sign(P, sites["municipio"][1], lambda n: n[0] + n[1], "muni", 3.4, 0.62, 0.9)
    P.flag(*FLAG_AT, "flag_ch")

    tmpd = os.path.join(os.environ.get("TEMP", "/tmp"), f"nov_{os.getpid()}")
    os.makedirs(tmpd, exist_ok=True)
    for fn, im in files.items():
        p = os.path.join(tmpd, fn)
        im.save(p)
        new_files[f"{lv}/{rel}/{fn}"] = open(p, "rb").read()
    origin = np.array([*CENTRE, 630.0])
    items = []
    for mesh, sp, name, col in ((m, shape, "novaggio", True), (d, dshape, "novaggio_decor", False)):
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
                zo.keep(inf)
        now = time.localtime()[:6]
        for name, data in sorted(new_files.items()):
            zo.writestr(zipfile.ZipInfo(name, now), data)
    print("novaggio_centro: windows %s, %d + %d triangles, written in %.0f s" % (
        stats["windows"], stats["triangles_novaggio"], stats["triangles_novaggio_decor"], time.time() - t0), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(stats, open(report, "w"), indent=1)
    return 0


def _cut_mats(s, pos, rule, mats):
    """Cut the triangles rule(corners (n, 3, 3), material) picks out of every geometry, only of the listed
    materials (None: all)."""
    out, last, removed = [], 0, 0
    for gm in _geometries(s):
        gid, G = gm.group(1), gm.group(0)
        pa = re.search(r'<float_array id="%s-pa"[^>]*>([^<]*)</float_array>' % re.escape(gid), G)
        V = np.fromstring(pa.group(1), np.float64, sep=" ").reshape(-1, 3) + pos
        Gs, lastg = [], 0
        for b in re.finditer(r'<triangles material="([^"]+)" count="(\d+)">(.*?)<p>([^<]*)</p>\s*</triangles>', G, re.S):
            if mats is not None and b.group(1) not in mats:
                continue
            stride = len(re.findall(r'<input ', b.group(3)))
            idx = np.fromstring(b.group(4), np.int64, sep=" ").reshape(-1, 3, stride)
            kill = rule(V[idx[:, :, 0]], b.group(1))
            if not kill.any():
                continue
            removed += int(kill.sum())
            keep = idx[~kill]
            Gs.append(G[lastg:b.start()])
            if len(keep):
                Gs.append('<triangles material="%s" count="%d">%s<p>%s</p></triangles>'
                          % (b.group(1), len(keep), b.group(3), " ".join(map(str, keep.ravel()))))
            lastg = b.end()
        Gs.append(G[lastg:])
        out.append(s[last:gm.start()])
        out.append("".join(Gs))
        last = gm.end()
    out.append(s[last:])
    return "".join(out), removed


def _ground(root, lv):
    blk = None
    for l in open(os.path.join(root, lv, "main", "MissionGroup", "level_objects", "terrain", "items.level.json")):
        if l.strip():
            o = json.loads(l)
            if o.get("class") == "TerrainBlock":
                blk = o
    x0, y0, z0 = blk["position"]
    maxh, sq = float(blk["maxHeight"]), float(blk.get("squareSize", 1))
    p = os.path.join(root, lv, "theTerrain.ter")
    n = int(np.fromfile(p, "<u4", count=1, offset=1)[0])
    q = np.memmap(p, "<u2", "r", offset=5, shape=(n, n))

    def gz(x, y):
        fx, fy = (x - x0) / sq, (y - y0) / sq
        c, r = int(fx), int(fy)
        a, b = fx - c, fy - r
        h = np.asarray(q[r:r + 2, c:c + 2], np.float64) / 65535.0 * maxh + z0
        return float((h[0, 0] * (1 - a) + h[0, 1] * a) * (1 - b) + (h[1, 0] * (1 - a) + h[1, 1] * a) * b) + 0.1
    return gz


def _roof_z(roofs, x, y):
    """Height of the roof face over (x, y) (the flat roof of the Belcantone garage), None if none."""
    best = None
    for t in roofs:
        pg = Polygon(t[:, :2])
        if pg.area < 1e-4 or not pg.contains(Point(x, y)):
            continue
        n = np.cross(t[1] - t[0], t[2] - t[0])
        if abs(n[2]) < 1e-6:
            continue
        z = t[0, 2] - (n[0] * (x - t[0, 0]) + n[1] * (y - t[0, 1])) / n[2]
        best = z if best is None else max(best, z)
    return best


def _belc_signs(P, planes):
    """The hotel's horizontal sign and the vertical one on the south-facing wall of the olive block."""
    best = None
    for (o, s, n), U, _ in planes:
        if n[1] > -0.4:                 # facing south-east / south-west
            continue
        if best is None or U.area > best[1].area:
            best = ((o, s, n), U)
    if best is None:
        return
    pl, U = best
    s0, z0, s1, z1 = U.bounds
    c = (s0 + s1) / 2
    P.sign(pl, c, z1 - 2.1, min(4.2, s1 - s0 - 1.0), 0.8, "belc_h", 0.06)
    P.m.wbox("mp_nov_white", pl, c - min(4.2, s1 - s0 - 1.0) / 2 - 0.05, c + min(4.2, s1 - s0 - 1.0) / 2 + 0.05,
             z1 - 2.15, z1 - 1.25, 0.0, 0.055, (120, 40, 40))
    # the vertical sign standing out of the wall near its east end
    o, s, n = pl
    a = s1 - 0.8
    pl2 = (o + s * a + n * 0.02, n, -s)             # a plane across the wall
    for side, sgn in ((pl2, 1), ((o + s * a + n * 0.02, -n, s), -1)):
        P.sign(side, sgn * 0.45, z0 + 4.0, 0.62, 3.1, "belc_v", 0.03)
    P.m.wbox("mp_nov_white", (o + s * a, n, -s), 0.12, 0.78, z0 + 3.95, z0 + 7.15, -0.03, 0.03, (120, 40, 40))


def _wall_sign(P, planes, score, cell, w, h, over_door):
    """A sign on the widest wall facing where score(normal) is highest (the street), over the ground floor."""
    best = None
    for (o, s, n), U, _ in planes:
        if U.area < 8.0:
            continue
        k = score(n) * U.area
        if best is None or k > best[0]:
            best = (k, (o, s, n), U)
    if best is None:
        return
    _, pl, U = best
    s0, z0, s1, z1 = U.bounds
    c, w = (s0 + s1) / 2, min(w, s1 - s0 - 1.0)
    o, sv, _ = pl
    q = o + sv * c
    zs = max(z0, P.gz(q[0], q[1])) + 2.3 + over_door      # over the ground there (the foot runs down the slope)
    P.sign(pl, c, zs, w, h, cell, 0.05)
    P.m.wbox("mp_nov_white", pl, c - w / 2 - 0.05, c + w / 2 + 0.05, zs - 0.05, zs + h + 0.05, 0.0, 0.045, (90, 90, 88))

