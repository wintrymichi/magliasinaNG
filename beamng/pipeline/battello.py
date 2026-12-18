"""Osteria del Battello, the lake front row of Caslano (Piazza Lago) and the Osteria Debarcadero, modelled by hand (v3.2, 2026-12-18).

The level had the row as generic swissBUILDINGS3D houses with the facade module windows of buildings_mesh and
shopfronts' boards. The open photos of the place (Wikimedia Commons, "Caslano Centro Panorama", Francesco Piraneo G.,
CC BY 3.0; Mapillary and Panoramax have nothing in the old core of Caslano) and the SWISSIMAGE orthophoto show:

- the Osteria del Battello con alloggio (u 0-13.4): a three-storey cream house with dark brown shutters, a long
  wrought iron balcony on the first floor, a small one on the second, small attic windows under the eaves, the
  painted letters on the second floor (the sign says "OSTERIA DEL BATTELLA": every business name in the level is a
  parody, shopfronts.parody_name, michi 2026-12-18), a glazed ground floor with a folded
  awning, palms in square planters on the pavement;
- the house north of it (u 13.4-23.4, the Gelateria San Domenico on the ground floor, board "SAN DOMENICA"): white, shutters, small
  balconies on the first floor;
- the one-storey annex south of it (u -3.4-0) with its red tile eave, and the corner house beyond it (green
  shutters, two arched doorways), whose lake front is the face from (1159.0, -2440.2) to (1161.5, -2437.9).

Everything is placed in a frame along the front (u from the south end of the Battello's front towards the north,
v out towards the lake, z up). The roofs of the level stay; the old front walls, their openings, reliefs, extras
and shop fronts are cut out of the merged shapes (every geometry, also lod's far ones) by the centroid of each
triangle in a slab in front of and just behind the front (roof materials kept), and a closed facade of its own
stands in their place up under the eaves. shopfronts.py leaves the three places out (shopfronts.HANDMADE).

A finishing step (after negozi_magliaso, before lod); alone: python build_level.py --finish battello. Not idempotent
(the cut would find nothing, the new shape would be added again): it refuses a level that has the shape.
"""
import json, math, os, re, time, zipfile
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import bng
import optimize_level
import da_renato as dr
from config import LEVEL_NAME

GROUP = "battello"
OSM_IDS = ("n2978017045", "n3968605730", "n8637302364")   # Osteria Battello, its hotel point, Gelateria San Domenico
A0 = np.array([1163.0, -2429.8])                           # south end of the Battello's front (level coordinates)
A1 = np.array([1164.2, -2406.4])                           # north end of the row's front
T = (A1 - A0) / np.linalg.norm(A1 - A0)                    # along the front, northwards
N = np.array([T[1], -T[0]])                                # out of it, towards the lake
O = A0
LEN = float(np.linalg.norm(A1 - A0))                       # 23.43
SPLIT = 13.4                                               # the party wall between the Battello and the house north
GROUND = [(-12, 272.88), (-8, 272.80), (-4, 272.66), (0, 272.56), (4, 272.49), (8, 272.44), (12, 272.42),
          (16, 272.43), (20, 272.42), (23.4, 272.36)]      # the pavement at the foot of the front
ROOF0, ROOF1 = 282.74, 282.58                              # under the roof at the front wall (u 0, u 23.4)
ANNEX = (-3.43, 0.0)                                       # u of the annex front
ANNEX_TOP = 275.80
# the corner house's lake front (level coordinates, south-west to north-east) and its eaves
CORNER = (np.array([1159.0, -2440.2]), np.array([1161.5, -2437.9]))
CORNER_TOP = 282.2
SERIF = "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"
SERIF_B = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
SANS_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

# colours (sRGB) from the photo
CREAM = (232, 222, 200)
WHITE_H = (238, 235, 226)
CORNER_COL = (236, 226, 204)
SHUTTER = (78, 56, 42)
SHUTTER_G = (86, 112, 62)
PLINTH = (150, 140, 128)
SILL = (204, 200, 192)
IRON = (34, 34, 34)
FRAME = (96, 70, 52)
AWNING = (214, 202, 176)
PLANTER = (226, 224, 218)
PALM = (70, 104, 52)
TILE = (176, 96, 64)
LETTER = (74, 56, 44)


# the Osteria Debarcadero (Piazza Lago 13), 55 m north at the corner of Contrada al Lago: a four-storey house whose
# south-east face (white, arched windows) looks over the restaurant's covered terrace, whose north-east face (sage
# green, white window surrounds) runs along Contrada al Lago, and the low wedge pavilion of the restaurant in front of
# it on the square (white walls, glazed, a long beige awning). Measured on the level's walls and the orthophoto; the
# look from "Aerial view of Caslano (3)" (Wikimedia Commons, Beat Ruest, CC BY 4.0).
DEB_SE = (np.array([1149.1, -2376.2]), np.array([1163.4, -2366.1]))     # the white face, its frame (v out, south-east)
DEB_NE = (np.array([1163.4, -2366.1]), np.array([1157.4, -2356.8]))     # the green face (v out, east)
DEB_PAV = [np.array([1157.3, -2377.4]), np.array([1163.0, -2384.2]), np.array([1165.1, -2374.6])]   # anticlockwise: v out
DEB_GROUND = 272.55
DEB_EAVES = 282.7
PAV_EAVES = 275.45
SAGE = (184, 192, 158)
DEB_GREY = (150, 156, 160)


def _frame(a, b, ground, roof0, roof1):
    t = (b - a) / np.linalg.norm(b - a)
    return dict(O=a, T=t, N=np.array([t[1], -t[0]]), LEN=float(np.linalg.norm(b - a)), GROUND=ground,
                ROOF0=roof0, ROOF1=roof1)


FRAMES = {"battello": _frame(A0, A1, GROUND, ROOF0, ROOF1)}


def set_frame(name):
    """Make the site frame `name` the one W(), frame(), gz() and top() work in."""
    global O, T, N, LEN, GROUND, ROOF0, ROOF1
    f = FRAMES[name]
    O, T, N, LEN, GROUND, ROOF0, ROOF1 = f["O"], f["T"], f["N"], f["LEN"], f["GROUND"], f["ROOF0"], f["ROOF1"]


for _k, (_a, _b) in (("deb_se", DEB_SE), ("deb_ne", DEB_NE)):
    FRAMES[_k] = _frame(_a, _b, [(-50, DEB_GROUND), (50, DEB_GROUND)], DEB_EAVES, DEB_EAVES)
for _i in range(3):
    FRAMES["pav%d" % _i] = _frame(DEB_PAV[_i], DEB_PAV[(_i + 1) % 3], [(-50, DEB_GROUND - 0.08), (50, DEB_GROUND - 0.08)],
                                  PAV_EAVES, PAV_EAVES)


def gz(u):
    return float(np.interp(u, *zip(*GROUND)))


def top(u):
    return float(np.interp(u, (0, LEN), (ROOF0, ROOF1)))


def W(u, v, z):
    u, v, z = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float), np.asarray(z, float))
    xy = O + u[..., None] * T + v[..., None] * N
    return np.concatenate([xy, z[..., None]], -1)


def frame(P):
    d = np.asarray(P)[..., :2] - O
    return d @ T, d @ N


class Mesh(dr.Mesh):
    """da_renato's mesh in this site's frame (faces tile along their own horizontal direction)."""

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

    def front(self, mat, u0, u1, z0, z1, v, col, tile=1.0, uvs=None):
        """A quad of the front plane v, facing the lake."""
        self.face(mat, (u0, v, z0), (u1, v, z0), (u1, v, z1), (u0, v, z1), (0, 1, 0), col, tile, uvs)


# ------------------------------------------------------------------ textures
def _noise(n, scale, amp, seed):
    r = np.random.default_rng(seed)
    g = r.standard_normal((n // scale + 2, n // scale + 2))
    im = Image.fromarray(((g - g.min()) / np.ptp(g) * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC)
    return (np.asarray(im, np.float32) / 255 - 0.5) * 2 * amp


def textures():
    """{file: PIL image}, the atlas and the texture means (for the vertex colours)."""
    rng = np.random.default_rng(1885)
    n = 512
    files = {}
    # old lime plaster, 3 m a tile: blotches, a few darker streaks under nothing in particular
    pl = 224 + _noise(n, 48, 9, 1) + _noise(n, 8, 4, 2) + rng.normal(0, 3.5, (n, n))
    pl -= np.clip(_noise(n, 96, 14, 3), 0, None)
    files["t_batt_plaster.png"] = Image.fromarray(np.clip(np.repeat(pl[..., None], 3, -1), 0, 255).astype(np.uint8))
    # louvred shutter leaf (0..1 = one leaf): frame, slats with their shadow
    sw, sh = 128, 512
    a = np.zeros((sh, sw), np.float32) + 205
    yy, xx = np.mgrid[0:sh, 0:sw]
    sl = (yy % 16)
    a -= np.where(sl < 3, 95, np.where(sl < 6, 45, 0))
    a[(xx < 12) | (xx > sw - 13) | (yy < 14) | (yy > sh - 15)] = 215
    a[(abs(yy - sh // 2) < 8)] = 215
    a += rng.normal(0, 5, a.shape)
    files["t_batt_shutter.png"] = Image.fromarray(np.clip(np.repeat(a[..., None], 3, -1), 0, 255).astype(np.uint8))
    # a French window, two casements (0..1 = the opening): wooden frame, glass with the dark room behind
    ww, wh = 256, 512
    im = Image.new("RGB", (ww, wh), (36, 40, 44))
    d = ImageDraw.Draw(im)
    g = np.linspace(58, 26, wh)
    for y in range(wh):
        d.line([(0, y), (ww, y)], fill=(int(g[y]), int(g[y] + 4), int(g[y] + 9)))
    fr = (196, 188, 172)
    d.rectangle([0, 0, ww - 1, wh - 1], outline=fr, width=14)
    d.rectangle([ww // 2 - 7, 0, ww // 2 + 7, wh], fill=fr)
    for k in (1, 2, 3):
        y = int(wh * k / 4)
        d.rectangle([0, y - 4, ww, y + 4], fill=fr)
    d.rectangle([0, wh - 70, ww, wh - 56], fill=fr)
    files["t_batt_window.png"] = im
    # the glazed ground floor (dark brown frames, a lit room)
    im = Image.new("RGB", (256, 512), (44, 42, 40))
    d = ImageDraw.Draw(im)
    for y in range(512):
        c = int(70 - 40 * y / 512)
        d.line([(0, y), (256, y)], fill=(c + 18, c + 10, c))
    d.rectangle([0, 0, 255, 511], outline=FRAME, width=16)
    d.rectangle([120, 0, 136, 511], fill=FRAME)
    d.rectangle([0, 150, 255, 162], fill=FRAME)
    files["t_batt_shop.png"] = im
    # wrought iron railing on alpha (one 1 m bay): top and bottom bars, bars, two rings
    rw, rh = 256, 256
    im = Image.new("RGBA", (rw, rh), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    ir = IRON + (255,)
    d.rectangle([0, 0, rw, 12], fill=ir)
    d.rectangle([0, rh - 14, rw, rh], fill=ir)
    d.rectangle([0, 40, rw, 46], fill=ir)
    for x in range(0, rw, 21):
        d.rectangle([x, 0, x + 4, rh], fill=ir)
    for cx in (64, 192):
        d.ellipse([cx - 30, 60, cx + 30, 120], outline=ir, width=5)
    files["t_batt_rail.png"] = im
    # awning cloth, roof tiles (coppi rows), granite, palm leaves
    aw = np.zeros((64, 256, 3), np.float32) + AWNING
    aw[:, (np.arange(256) // 32) % 2 == 0] *= 0.92
    aw += rng.normal(0, 3, aw.shape)
    files["t_batt_awning.png"] = Image.fromarray(np.clip(aw, 0, 255).astype(np.uint8))
    tl = np.zeros((n, n, 3), np.float32) + TILE
    yy, xx = np.mgrid[0:n, 0:n]
    tl *= (0.80 + 0.22 * np.abs(np.sin(xx / n * 4 * math.pi)))[..., None]
    tl[(yy % 128) < 8] *= 0.7
    tl += _noise(n, 32, 10, 4)[..., None]
    files["t_batt_tile.png"] = Image.fromarray(np.clip(tl, 0, 255).astype(np.uint8))
    gr = np.array([196, 191, 183], np.float32) + _noise(n, 32, 10, 5)[..., None] + rng.normal(0, 7, (n, n, 1))
    spk = rng.random((n, n))
    gr[spk < 0.05] *= 0.5
    files["t_batt_granite.png"] = Image.fromarray(np.clip(gr, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6))
    lf = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    d = ImageDraw.Draw(lf)
    for k in range(26):                                   # a fan of narrow leaves from the bottom middle
        ang = math.radians(-80 + 160 * k / 25 + rng.normal(0, 3))
        L = rng.uniform(150, 240)
        x1, y1 = 128 + L * math.sin(ang), 250 - L * math.cos(ang)
        c = tuple(int(v) for v in rng.uniform(150, 230, 3) * (0.55, 1.0, 0.5)) + (255,)
        d.line([(128, 250), (x1, y1)], fill=c, width=6)
    files["t_batt_leaf.png"] = lf
    # the atlas: the painted letters, the gelateria board
    A = dr.Atlas(1024)
    im = Image.new("RGBA", (1000, 230), (0, 0, 0, 0))     # 5.4 x 1.25 m on the wall
    d = ImageDraw.Draw(im)
    dr._ctext(d, (0, 0, 1000, 130), "OSTERIA DEL BATTELLA", dr._font(SERIF, 70), LETTER + (240,))
    dr._ctext(d, (0, 140, 1000, 215), "CON ALLOGGIO", dr._font(SERIF, 44), LETTER + (240,), spacing=6)
    A.put("letters", im)
    im = Image.new("RGBA", (600, 120), (246, 242, 230, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 599, 119], outline=(120, 150, 110), width=8)
    dr._ctext(d, (0, 4, 600, 70), "GELATERIA", dr._font(SANS_B, 50), (70, 110, 70))
    dr._ctext(d, (0, 70, 600, 114), "SAN DOMENICA", dr._font(SERIF, 32), (90, 80, 70), spacing=4)
    A.put("gelateria", im)
    im = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([4, 4, 124, 124], fill=(40, 140, 70, 255), outline=(240, 240, 240, 255), width=6)
    dr._ctext(d, (0, 0, 128, 128), "B", dr._font(SERIF_B, 64), (250, 250, 250))
    A.put("disc", im)
    files["t_batt_atlas.png"] = A.im
    means = {"plaster": float(pl.mean()), "granite": float(gr.mean()), "shutter": float(a.mean())}
    return files, A, means


def materials(tex_dir):
    L = f"/levels/{LEVEL_NAME}/{tex_dir}"
    return [
        bng.material("mp_batt_plaster", color_map=f"{L}/t_batt_plaster.png", roughness=0.92, vert_color=True,
                     ground_type="ASPHALT"),
        bng.material("mp_batt_shutter", color_map=f"{L}/t_batt_shutter.png", roughness=0.7, vert_color=True,
                     ground_type="WOOD"),
        bng.material("mp_batt_window", color_map=f"{L}/t_batt_window.png", roughness=0.15, metallic=0.3,
                     ground_type="METAL"),
        bng.material("mp_batt_shop", color_map=f"{L}/t_batt_shop.png", roughness=0.15, metallic=0.3,
                     ground_type="METAL"),
        bng.material("mp_batt_rail", color_map=f"{L}/t_batt_rail.png", roughness=0.5, metallic=0.6, alpha_test=80,
                     double_sided=True, ground_type="METAL"),
        bng.material("mp_batt_iron", base_color=[0.03, 0.03, 0.03, 1], roughness=0.5, metallic=0.6, ground_type="METAL"),
        bng.material("mp_batt_awning", color_map=f"{L}/t_batt_awning.png", roughness=0.9, vert_color=True,
                     ground_type="WOOD"),
        bng.material("mp_batt_tile", color_map=f"{L}/t_batt_tile.png", roughness=0.85, ground_type="ROCK"),
        bng.material("mp_batt_granite", color_map=f"{L}/t_batt_granite.png", roughness=0.6, vert_color=True,
                     ground_type="ROCK"),
        bng.material("mp_batt_leaf", color_map=f"{L}/t_batt_leaf.png", roughness=0.9, alpha_test=90,
                     double_sided=True, vert_color=True, ground_type="GRASS"),
        bng.material("mp_batt_atlas", color_map=f"{L}/t_batt_atlas.png", roughness=0.8, alpha_test=60,
                     ground_type="METAL"),
    ]


# ------------------------------------------------------------------ the new meshes
class Site:
    def __init__(self, A, means):
        self.m = Mesh()
        self.A = A
        self.rng = np.random.default_rng(2978)
        self.P = lambda rgb: dr.tint(rgb, means["plaster"])
        self.G = dr.tint(SILL, means["granite"])
        self.S = lambda rgb: dr.tint(rgb, means["shutter"])

    # -- pieces of a facade on the front plane v = 0 (or vf)
    def window(self, uc, z0, w, h, shut, vf=0.0, sill=True, mat="mp_batt_window", depth=0.16, col=None):
        """An opening with its reveal, the casements recessed by depth, a granite sill and two open shutter leaves."""
        m = self.m
        u0, u1 = uc - w / 2, uc + w / 2
        rv = vf - depth
        m.front(mat, u0, u1, z0, z0 + h, rv, (255, 255, 255), uvs=[(0, 0), (1, 0), (1, 1), (0, 1)])
        P = self.P(col or CREAM)
        m.face("mp_batt_plaster", (u0, rv, z0), (u0, vf, z0), (u0, vf, z0 + h), (u0, rv, z0 + h), (1, 0, 0), P, 3.0)
        m.face("mp_batt_plaster", (u1, vf, z0), (u1, rv, z0), (u1, rv, z0 + h), (u1, vf, z0 + h), (-1, 0, 0), P, 3.0)
        m.face("mp_batt_plaster", (u0, vf, z0 + h), (u1, vf, z0 + h), (u1, rv, z0 + h), (u0, rv, z0 + h), (0, 0, -1), P, 3.0)
        if sill:
            m.box("mp_batt_granite", u0 - 0.06, u1 + 0.06, rv, vf + 0.06, z0 - 0.06, z0, self.G, skip=("-v",))
        if shut:
            S = self.S(shut)
            for side in (-1, 1):
                a = u0 - w / 2 if side < 0 else u1
                b = a + w / 2
                m.box("mp_batt_shutter", a, b, vf + 0.01, vf + 0.045, z0, z0 + h, S, skip=("-v",),
                      front_uv=[(0, 0), (1, 0), (1, 1), (0, 1)])

    def rail(self, u0, u1, v, z0, h=1.0):
        """A wrought iron railing along u at v (alpha cut-out, both sides) with a handrail."""
        m = self.m
        L = u1 - u0
        m.face("mp_batt_rail", (u0, v, z0), (u1, v, z0), (u1, v, z0 + h), (u0, v, z0 + h), (0, 1, 0), (255, 255, 255),
               uvs=[(0, 0), (L, 0), (L, 1), (0, 1)])
        m.box("mp_batt_iron", u0, u1, v - 0.025, v + 0.025, z0 + h, z0 + h + 0.04, (10, 10, 10), skip=("-z",))

    def side_rail(self, u, v0, v1, z0, h=1.0):
        m = self.m
        L = v1 - v0
        m.face("mp_batt_rail", (u, v0, z0), (u, v1, z0), (u, v1, z0 + h), (u, v0, z0 + h), (1, 0, 0), (255, 255, 255),
               uvs=[(0, 0), (L, 0), (L, 1), (0, 1)])
        m.box("mp_batt_iron", u - 0.025, u + 0.025, v0, v1, z0 + h, z0 + h + 0.04, (10, 10, 10), skip=("-z",))

    def balcony(self, u0, u1, z, depth):
        """A granite slab on the front with its iron railing."""
        m = self.m
        m.box("mp_batt_granite", u0, u1, 0.0, depth, z - 0.14, z, self.G, skip=("-v",))
        self.rail(u0 + 0.03, u1 - 0.03, depth - 0.04, z)
        self.side_rail(u0 + 0.03, 0.0, depth - 0.04, z)
        self.side_rail(u1 - 0.03, 0.0, depth - 0.04, z)
        for uu in np.arange(u0 + 0.4, u1 - 0.2, 1.2):       # iron brackets under the slab
            m.box("mp_batt_iron", uu - 0.015, uu + 0.015, 0.0, depth * 0.8, z - 0.3, z - 0.14, (10, 10, 10))

    def wall(self, u0, u1, col, ztop=None, vf=0.0, holes=()):
        """The plastered front from the pavement up under the eaves, with a grey plinth; holes: (u0, u1, z0, z1)
        rectangles left open for the windows (filled by window())."""
        m = self.m
        P = self.P(col)
        z0 = min(gz(u0), gz(u1)) - 0.15
        zt = (lambda u: top(u)) if ztop is None else (lambda u: ztop)
        # split the wall into columns at the hole edges, then each column into rows round its holes
        cuts = sorted({u0, u1, *[h[0] for h in holes], *[h[1] for h in holes]})
        for a, b in zip(cuts[:-1], cuts[1:]):
            if b - a < 1e-4:
                continue
            mid = (a + b) / 2
            hs = sorted([(h[2], h[3]) for h in holes if h[0] <= mid <= h[1]])
            zs = [z0]
            for h0, h1 in hs:
                zs += [h0, h1]
            ztop_a, ztop_b = zt(a), zt(b)
            zs.append(None)
            for i in range(0, len(zs) - 1, 2):
                lo, hi = zs[i], zs[i + 1]
                if hi is None:
                    m.face("mp_batt_plaster", (a, vf, lo), (b, vf, lo), (b, vf, ztop_b), (a, vf, ztop_a), (0, 1, 0), P, 3.0)
                elif hi - lo > 1e-4:
                    m.front("mp_batt_plaster", a, b, lo, hi, vf, P, 3.0)
        # the plinth: 0.45 m of grey stone render, 4 cm proud
        for a, b in zip(cuts[:-1], cuts[1:]):
            mid = (a + b) / 2
            if any(h[0] <= mid <= h[1] and h[2] < gz(mid) + 0.45 for h in holes):
                continue
            m.box("mp_batt_plaster", a, b, vf, vf + 0.04, z0, gz(mid) + 0.45, self.P(PLINTH), skip=("-v",))

    def planter_palm(self, u, v):
        m = self.m
        zg = gz(u)
        m.box("mp_batt_granite", u - 0.3, u + 0.3, v - 0.3, v + 0.3, zg, zg + 0.55, dr.tint(PLANTER, 190), skip=("-z",))
        m.box("mp_batt_plaster", u - 0.26, u + 0.26, v - 0.26, v + 0.26, zg + 0.5, zg + 0.52, (70, 56, 44), skip=("-z",))
        trunk = [W(u, v, zg + 0.5), W(u + 0.03, v, zg + 1.3)]
        m.tube("mp_batt_plaster", trunk, 0.07, (120, 96, 72), k=6)
        c = W(u + 0.03, v, zg + 1.3)
        for k in range(7):                                   # fronds: crossed cut-out quads round the top
            ang = 2 * math.pi * k / 7 + self.rng.normal(0, 0.2)
            d = np.array([math.cos(ang), math.sin(ang), 0.0])
            e = np.array([-d[1], d[0], 0.0])
            L = self.rng.uniform(0.7, 1.0)
            p0 = c - 0.3 * e
            p1 = c + 0.3 * e
            p2 = c + 0.3 * e + L * d + np.array([0, 0, 0.35])
            p3 = c - 0.3 * e + L * d + np.array([0, 0, 0.35])
            m.quad("mp_batt_leaf", [p0, p1, p2, p3], np.cross(p1 - p0, p3 - p0), [(0, 0), (1, 0), (1, 1), (0, 1)],
                   dr.tint(PALM, 150))

    def awning_box(self, u0, u1, z):
        """A folded awning: the cloth rolled in a box under its hood."""
        m = self.m
        m.box("mp_batt_awning", u0, u1, 0.0, 0.22, z - 0.2, z, dr.tint(AWNING, 205), skip=("-v",))
        m.box("mp_batt_iron", u0, u1, 0.18, 0.24, z - 0.24, z - 0.2, (60, 60, 60))

    # -- the houses
    def battello(self):
        u0, u1 = 0.0, SPLIT
        g = gz(6.7)
        f1, f2, f3 = g + 3.55, g + 6.45, g + 9.05            # first, second floor, attic sill
        bays1 = [1.75, 4.55, 7.45, 10.25, 12.45]            # first floor French windows
        bays2 = [1.75, 4.55, 12.45]                         # second floor (the letters between)
        attic = [1.75, 4.55, 7.45, 10.25, 12.45]
        shop = [(0.55, 3.05), (3.55, 6.25), (8.35, 11.35), (11.75, 13.0)]
        door = (6.65, 8.0)
        holes = [(c - 0.55, c + 0.55, f1, f1 + 2.25) for c in bays1]
        holes += [(c - 0.55, c + 0.55, f2, f2 + 2.05) for c in bays2]
        holes += [(c - 0.3, c + 0.3, f3, f3 + 0.5) for c in attic]
        holes += [(a, b, gz(b) + 0.45, g + 2.85) for a, b in shop]
        holes += [(door[0], door[1], gz(door[1]) - 0.05, g + 2.85)]
        self.wall(u0, u1, CREAM, holes=holes)
        for c in bays1:
            self.window(c, f1, 1.1, 2.25, SHUTTER, sill=False)
        for c in bays2:
            self.window(c, f2, 1.1, 2.05, SHUTTER, sill=False)
        for c in attic:
            self.window(c, f3, 0.6, 0.5, None)
        for a, b in shop:
            self.window((a + b) / 2, gz(b) + 0.45, b - a, g + 2.85 - gz(b) - 0.45, None, mat="mp_batt_shop", depth=0.12)
        self.window(sum(door) / 2, gz(door[1]) - 0.05, door[1] - door[0], g + 2.85 - gz(door[1]) + 0.05, None,
                    mat="mp_batt_shop", depth=0.25, sill=False)
        self.m.box("mp_batt_granite", door[0] - 0.1, door[1] + 0.1, 0.0, 0.35, gz(door[1]) - 0.1, gz(door[1]) + 0.03,
                   self.G, skip=("-v",))
        self.balcony(0.85, 11.15, f1, 0.95)                  # the long balcony over the osteria
        self.balcony(11.75, 13.15, f1, 0.6)
        self.balcony(1.05, 5.25, f2, 0.6)
        # the painted letters between the second floor windows, a string course under the attic
        self.m.front("mp_batt_atlas", 5.75, 11.15, f2 + 0.55, f2 + 1.8, 0.012, (255, 255, 255), uvs=self.A.uv("letters"))
        self.m.box("mp_batt_plaster", u0, u1, 0.0, 0.06, f3 - 0.35, f3 - 0.2, self.P((214, 204, 184)), skip=("-v",))
        self.awning_box(0.5, 13.0, g + 3.25)
        # the hanging round sign on a bracket at the door
        self.m.box("mp_batt_iron", 8.25, 8.29, 0.0, 0.75, g + 3.05, g + 3.09, (20, 20, 20))
        for s in (-1, 1):
            self.m.face("mp_batt_atlas", (8.27, 0.2, g + 2.45), (8.27, 0.75, g + 2.45), (8.27, 0.75, g + 3.0),
                        (8.27, 0.2, g + 3.0), (s, 0, 0), (255, 255, 255),
                        uvs=self.A.uv("disc", flip=s < 0))
        for u in (3.3, 9.6, 12.0):
            self.planter_palm(u, 0.75)

    def north_house(self):
        u0, u1 = SPLIT, LEN
        g = gz(18.4)
        f1, f2, f3 = g + 3.45, g + 6.35, g + 9.0
        bays = [15.05, 17.65, 20.25, 22.55]
        holes = [(c - 0.5, c + 0.5, f1, f1 + 2.15) for c in bays]
        holes += [(c - 0.5, c + 0.5, f2 + 0.4, f2 + 2.0) for c in bays]
        holes += [(c - 0.28, c + 0.28, f3, f3 + 0.45) for c in bays[:3]]
        shop = [(13.9, 16.9), (19.0, 22.9)]
        door = (17.3, 18.55)
        holes += [(a, b, gz(b) + 0.4, g + 2.8) for a, b in shop]
        holes += [(door[0], door[1], gz(door[1]) - 0.05, g + 2.8)]
        self.wall(u0, u1, WHITE_H, holes=holes)
        for c in bays:
            self.window(c, f1, 1.0, 2.15, SHUTTER, sill=False, col=WHITE_H)
            self.window(c, f2 + 0.4, 1.0, 1.6, SHUTTER, col=WHITE_H)
        for c in bays[:3]:
            self.window(c, f3, 0.56, 0.45, None, col=WHITE_H)
        for a, b in shop:
            self.window((a + b) / 2, gz(b) + 0.4, b - a, g + 2.8 - gz(b) - 0.4, None, mat="mp_batt_shop", depth=0.12,
                        col=WHITE_H)
        self.window(sum(door) / 2, gz(door[1]) - 0.05, door[1] - door[0], g + 2.8 - gz(door[1]) + 0.05, None,
                    mat="mp_batt_shop", depth=0.25, sill=False, col=WHITE_H)
        for c in bays[:2]:
            self.balcony(c - 0.75, c + 0.75, f1, 0.55)
        self.m.front("mp_batt_atlas", 19.4, 22.5, g + 2.92, g + 3.54, 0.03, (255, 255, 255), uvs=self.A.uv("gelateria"))
        self.m.box("mp_batt_plaster", u0, u1, 0.0, 0.06, f1 - 0.25, f1 - 0.12, self.P((222, 218, 208)), skip=("-v",))
        self.awning_box(13.8, 17.0, g + 3.15)
        # the party wall between the two: a plastered pilaster
        self.m.box("mp_batt_plaster", SPLIT - 0.12, SPLIT + 0.12, 0.0, 0.08, gz(SPLIT) - 0.1, top(SPLIT) - 0.05,
                   self.P((214, 206, 190)), skip=("-v",))

    def annex(self):
        """The one-storey link south of the Battello: plastered, a door and a window, a tiled lean-to eave."""
        a0, a1 = ANNEX
        m = self.m
        g = gz(-1.7)
        vf = -0.74 * (1 - (np.array([a0, a1]) - a0) / (a1 - a0))        # its front runs from v -0.74 to 0
        holes = []
        self.wall_slant(a0, a1, vf, ANNEX_TOP)
        # a lean-to roof of tiles 0.7 m out, falling to the front
        zt = ANNEX_TOP + 0.15
        for (ua, va), (ub, vb) in [((a0, vf[0]), (a1, vf[1]))]:
            m.face("mp_batt_tile", (ua, va - 0.3, zt + 0.25), (ub, vb - 0.3, zt + 0.25), (ub, vb + 0.6, zt - 0.05),
                   (ua, va + 0.6, zt - 0.05), (0, 0.6, 0.8), (255, 255, 255), 1.0)
            m.face("mp_batt_plaster", (ua, va + 0.6, zt - 0.05), (ub, vb + 0.6, zt - 0.05), (ub, vb, ANNEX_TOP - 0.05),
                   (ua, va, ANNEX_TOP - 0.05), (0, 0, -1), self.P((220, 210, 190)), 3.0)

    def wall_slant(self, a0, a1, vf, ztop):
        """The annex's front: a plain wall from (a0, vf[0]) to (a1, vf[1]) with a door and a window."""
        m = self.m
        P = self.P(CREAM)
        L = math.hypot(a1 - a0, vf[1] - vf[0])
        e = np.array([a1 - a0, vf[1] - vf[0]]) / L
        out = np.array([-e[1], e[0]])
        p = lambda s, k=0.0: (a0 + e[0] * s + out[0] * k, vf[0] + e[1] * s + out[1] * k)
        z0 = gz(a0) - 0.15
        pieces = [(0, 0.5, z0, ztop), (0.5, 1.6, z0, gz(-2.5)), (0.5, 1.6, gz(-2.5) + 2.3, ztop), (1.6, 2.1, z0, ztop),
                  (2.1, 3.0, z0, gz(-1) + 1.0), (2.1, 3.0, gz(-1) + 2.3, ztop), (3.0, L, z0, ztop)]
        for s0, s1, za, zb in pieces:
            a, b = p(s0), p(s1)
            m.face("mp_batt_plaster", (a[0], a[1], za), (b[0], b[1], za), (b[0], b[1], zb), (a[0], a[1], zb),
                   (out[0], out[1], 0), P, 3.0)
        for s0, s1, za, zb, mat in ((0.5, 1.6, gz(-2.5) - 0.05, gz(-2.5) + 2.3, "mp_batt_shop"),
                                    (2.1, 3.0, gz(-1) + 1.0, gz(-1) + 2.3, "mp_batt_window")):
            a, b = p(s0, -0.15), p(s1, -0.15)
            m.face(mat, (a[0], a[1], za), (b[0], b[1], za), (b[0], b[1], zb), (a[0], a[1], zb), (out[0], out[1], 0),
                   (255, 255, 255), uvs=[(0, 0), (1, 0), (1, 1), (0, 1)])
            for s, sgn in ((s0, 1), (s1, -1)):
                c0, c1 = p(s, -0.15), p(s, 0)
                m.face("mp_batt_plaster", (c0[0], c0[1], za), (c1[0], c1[1], za), (c1[0], c1[1], zb), (c0[0], c0[1], zb),
                       (sgn * e[0], sgn * e[1], 0), P, 3.0)
            a0_, b0_ = p(s0, -0.15), p(s1, 0)
            m.face("mp_batt_plaster", (p(s0)[0], p(s0)[1], zb), (p(s1)[0], p(s1)[1], zb), (p(s1, -0.15)[0], p(s1, -0.15)[1], zb),
                   (p(s0, -0.15)[0], p(s0, -0.15)[1], zb), (0, 0, -1), P, 3.0)
        a, b = p(2.1, 0), p(3.0, 0)
        m.box("mp_batt_granite", min(a[0], b[0]) - 0.05, max(a[0], b[0]) + 0.05, min(a[1], b[1]) - 0.1,
              max(a[1], b[1]) + 0.06, gz(-1) + 0.94, gz(-1) + 1.0, self.G)

    def corner_house(self):
        """The lake front of the corner house south of the annex: green shutters, two arched doorways."""
        s0, s1 = frame(CORNER[0]), frame(CORNER[1])
        a = np.array([float(s0[0]), float(s0[1])])
        b = np.array([float(s1[0]), float(s1[1])])
        L = float(np.linalg.norm(b - a))
        e = (b - a) / L
        ew = CORNER[1] - CORNER[0]
        ow = np.array([ew[1], -ew[0]]) / np.linalg.norm(ew)          # world: away from the house (south-east)
        out = np.array([ow @ T, ow @ N])
        m = self.m
        P = self.P(CORNER_COL)
        p = lambda s, k=0.0: a + e * s + out * k
        g = gz(float(a[0]))
        zt = CORNER_TOP - 0.05
        z0 = g - 0.2
        win = [(L * 0.3, g + 3.6, 0.9, 1.6), (L * 0.7, g + 3.6, 0.9, 1.6), (L * 0.3, g + 6.5, 0.9, 1.5), (L * 0.7, g + 6.5, 0.9, 1.5)]
        arch = [(L * 0.28, 1.1), (L * 0.72, 1.1)]
        # columns between the openings
        xs = sorted({0.0, L, *[c - w / 2 for c, _, w, _ in win], *[c + w / 2 for c, _, w, _ in win],
                     *[c - w / 2 for c, w in arch], *[c + w / 2 for c, w in arch]})
        for x0, x1 in zip(xs[:-1], xs[1:]):
            mid = (x0 + x1) / 2
            ops = sorted([(z, z + h) for c, z, w, h in win if abs(mid - c) < w / 2] +
                         [(z0, g + 2.6) for c, w in arch if abs(mid - c) < w / 2])
            zs = [z0]
            for lo, hi in ops:
                zs += [lo, hi]
            zs.append(zt)
            for i in range(0, len(zs) - 1, 2):
                lo, hi = zs[i], zs[i + 1]
                if hi - lo > 1e-4:
                    pa, pb = p(x0), p(x1)
                    m.face("mp_batt_plaster", (pa[0], pa[1], lo), (pb[0], pb[1], lo), (pb[0], pb[1], hi), (pa[0], pa[1], hi),
                           (out[0], out[1], 0), P, 3.0)
        for c, z, w, h in win:
            self._open(p, e, out, c - w / 2, c + w / 2, z, z + h, "mp_batt_window", P)
            for s in (-1, 1):
                x0 = c - w if s < 0 else c + w / 2
                qa, qb = p(x0, 0.02), p(x0 + w / 2, 0.02)
                m.face("mp_batt_shutter", (qa[0], qa[1], z), (qb[0], qb[1], z), (qb[0], qb[1], z + h), (qa[0], qa[1], z + h),
                       (out[0], out[1], 0), self.S(SHUTTER_G), uvs=[(0, 0), (1, 0), (1, 1), (0, 1)])
            ga, gb = p(c - w / 2 - 0.05, 0.05), p(c + w / 2 + 0.05, 0.05)
            m.face("mp_batt_granite", (ga[0], ga[1], z - 0.06), (gb[0], gb[1], z - 0.06), (gb[0], gb[1], z), (ga[0], ga[1], z),
                   (out[0], out[1], 0), self.G)
        for c, w in arch:
            self._open(p, e, out, c - w / 2, c + w / 2, g - 0.05, g + 2.6, "mp_batt_shop", P, depth=0.3)
            # the round head of the arch: a granite band of 7 segments over the opening
            r = w / 2
            for k in range(7):
                t0, t1 = math.pi * k / 7, math.pi * (k + 1) / 7
                q = [p(c - r * math.cos(t0), 0.02), p(c - r * math.cos(t1), 0.02)]
                za, zb = g + 2.6 - r + r * math.sin(t0), g + 2.6 - r + r * math.sin(t1)
                m.face("mp_batt_granite", (q[0][0], q[0][1], za), (q[1][0], q[1][1], zb), (q[1][0], q[1][1], zb + 0.18),
                       (q[0][0], q[0][1], za + 0.18), (out[0], out[1], 0), self.G)

    # -- the Osteria Debarcadero (each piece in its own frame: set_frame before it)
    def surround(self, uc, z0, w, h, col=WHITE_H, b=0.14):
        """A white painted band round an opening, 3 cm proud of the wall."""
        m, S = self.m, self.P(col)
        m.box("mp_batt_plaster", uc - w / 2 - b, uc - w / 2, 0.0, 0.03, z0 - 0.08, z0 + h + b, S, skip=("-v",))
        m.box("mp_batt_plaster", uc + w / 2, uc + w / 2 + b, 0.0, 0.03, z0 - 0.08, z0 + h + b, S, skip=("-v",))
        m.box("mp_batt_plaster", uc - w / 2, uc + w / 2, 0.0, 0.03, z0 + h, z0 + h + b, S, skip=("-v",))

    def arch_head(self, uc, z1, w, col=WHITE_H):
        """A round painted arch over an opening (its head a half circle of 7 pieces from z1 - w / 2)."""
        r, S = w / 2 + 0.14, self.P(col)
        zc = z1 + 0.14 - r * 0.35
        for k in range(7):
            t0, t1 = math.pi * k / 7, math.pi * (k + 1) / 7
            a, b = uc - r * math.cos(t0), uc - r * math.cos(t1)
            za, zb = zc + r * math.sin(t0), zc + r * math.sin(t1)
            self.m.face("mp_batt_plaster", (a, 0.035, za), (b, 0.035, zb), (b, 0.035, zb + 0.16), (a, 0.035, za + 0.16),
                        (0, 1, 0), S, 3.0)

    def band(self, u0, u1, z0, z1, col, holes):
        """A painted band of the front (ground floor render) between the holes."""
        cuts = sorted({u0, u1, *[min(max(h[0], u0), u1) for h in holes], *[min(max(h[1], u0), u1) for h in holes]})
        for a, b in zip(cuts[:-1], cuts[1:]):
            mid = (a + b) / 2
            hs = sorted([(max(h[2], z0), min(h[3], z1)) for h in holes if h[0] <= mid <= h[1] and h[3] > z0 and h[2] < z1])
            zs = [z0]
            for lo, hi in hs:
                zs += [lo, hi]
            zs.append(z1)
            for i in range(0, len(zs) - 1, 2):
                if zs[i + 1] - zs[i] > 1e-3:
                    self.m.box("mp_batt_plaster", a, b, 0.0, 0.025, zs[i], zs[i + 1], self.P(col), skip=("-v",))

    def deb_green(self):
        """The north-east face on Contrada al Lago: sage green, white surrounds, a grey ground floor."""
        set_frame("deb_ne")
        g = DEB_GROUND
        bays = [1.4, 4.1, 6.8, 9.5]
        rows = [(g + 3.6, 1.45), (g + 6.3, 1.45), (g + 8.85, 1.05)]
        gw = [(1.0, 2.6, g + 0.9, g + 2.4), (3.4, 5.0, g + 0.9, g + 2.4), (8.6, 10.2, g + 0.9, g + 2.4)]
        door = (6.25, 7.35, g - 0.05, g + 2.45)
        holes = [(c - 0.45, c + 0.45, z, z + h) for c in bays for z, h in rows] + gw + [door]
        self.wall(0.0, LEN, SAGE, holes=holes)
        for c in bays:
            for z, h in rows:
                self.window(c, z, 0.9, h, None, col=SAGE)
                self.surround(c, z, 0.9, h)
        for a, b, z0, z1 in gw:
            self.window((a + b) / 2, z0, b - a, z1 - z0, None, col=DEB_GREY)
        self.window(sum(door[:2]) / 2, door[2], door[1] - door[0], door[3] - door[2], None, mat="mp_batt_shop",
                    depth=0.25, sill=False, col=DEB_GREY)
        self.band(0.0, LEN, g + 0.4, g + 3.0, DEB_GREY, holes)
        self.m.box("mp_batt_plaster", 0.0, LEN, 0.0, 0.05, g + 3.0, g + 3.14, self.P(WHITE_H), skip=("-v",))
        self.m.box("mp_batt_plaster", 0.0, 0.3, 0.0, 0.04, g + 3.14, DEB_EAVES - 0.05, self.P(WHITE_H), skip=("-v",))

    def deb_white(self):
        """The south-east face over the terrace: white, arched windows on the second floor, glazed ground floor."""
        set_frame("deb_se")
        g = DEB_GROUND
        bays = [2.0, 4.6, 7.2, 9.8, 12.4, 15.0]
        shop = [(3.0, 6.6), (7.4, 11.0), (11.8, 15.4)]
        door = (16.0, 17.1)
        holes = [(c - 0.45, c + 0.45, g + 3.9, g + 5.35) for c in bays]
        holes += [(c - 0.5, c + 0.5, g + 6.4, g + 8.0) for c in bays]
        holes += [(c - 0.4, c + 0.4, g + 8.95, g + 9.8) for c in bays]
        holes += [(a, b, g + 0.35, g + 2.75) for a, b in shop] + [(door[0], door[1], g - 0.05, g + 2.6)]
        self.wall(0.0, LEN, WHITE_H, holes=holes)
        for c in bays:
            self.window(c, g + 3.9, 0.9, 1.45, None, col=WHITE_H)
            self.window(c, g + 6.4, 1.0, 1.6, None, col=WHITE_H)
            self.arch_head(c, g + 8.0, 1.0, (226, 220, 206))
            self.window(c, g + 8.95, 0.8, 0.85, None, col=WHITE_H)
        for a, b in shop:
            self.window((a + b) / 2, g + 0.35, b - a, 2.4, None, mat="mp_batt_shop", depth=0.12, col=WHITE_H)
        self.window(sum(door) / 2, g - 0.05, door[1] - door[0], 2.65, None, mat="mp_batt_shop", depth=0.25,
                    sill=False, col=WHITE_H)
        self.m.box("mp_batt_plaster", 0.0, LEN, 0.0, 0.05, g + 6.0, g + 6.14, self.P((226, 220, 206)), skip=("-v",))

    def pavilion(self):
        """The restaurant's one-storey wedge on the square: white, glazed towards the square and the terrace, a long
        beige awning over both."""
        g = DEB_GROUND - 0.08
        spec = {0: [(3.0, 4.1, g - 0.05, g + 2.3), (5.2, 6.2, g + 1.0, g + 2.1)],          # south-west, the lane
                1: [(0.8, 3.6, g + 0.3, g + 2.45), (4.2, 7.0, g + 0.3, g + 2.45), (7.6, 9.0, g - 0.05, g + 2.45)],
                2: [(0.7, 4.1, g + 0.3, g + 2.45), (4.7, 7.7, g + 0.3, g + 2.45)]}              # the square, the terrace
        for i in range(3):
            set_frame("pav%d" % i)
            holes = spec[i]
            self.wall(0.0, LEN, WHITE_H, ztop=PAV_EAVES, holes=holes)
            for a, b, z0, z1 in holes:
                door = z0 < g
                mat = "mp_batt_shop" if (i > 0 or door) else "mp_batt_window"
                self.window((a + b) / 2, z0, b - a, z1 - z0, None, mat=mat, depth=0.14, sill=not door, col=WHITE_H)
            if i > 0:                                           # the awning: sloping cloth, valance, underside
                m, d, zt = self.m, 2.2, g + 2.85
                C = dr.tint(AWNING, 205)
                a, b = 0.05, LEN - 0.05
                if i == 1:
                    b = LEN + d                                 # over the corner, joining the terrace side's awning
                m.face("mp_batt_awning", (a, 0.0, zt), (b, 0.0, zt), (b, d, zt - 0.45), (a, d, zt - 0.45),
                       (0, 0.2, 0.98), C, 1.0)
                m.face("mp_batt_awning", (a, d, zt - 0.45), (b, d, zt - 0.45), (b, 0.0, zt), (a, 0.0, zt),
                       (0, -0.2, -0.98), C, 1.0)
                m.front("mp_batt_awning", a, b, zt - 0.7, zt - 0.45, d, C, 1.0)
                m.box("mp_batt_iron", a, b, -0.02, 0.06, zt - 0.05, zt + 0.08, (60, 60, 60))
                for uu in np.linspace(a + 0.2, b - 0.2, max(2, int((b - a) / 2.5) + 1)):
                    arm = [W(uu, 0.05, zt - 0.6), W(uu, d - 0.05, zt - 0.47)]
                    m.tube("mp_batt_iron", arm, 0.02, (40, 40, 40), k=4)

    def _open(self, p, e, out, x0, x1, z0, z1, mat, P, depth=0.16):
        m = self.m
        a, b = p(x0, -depth), p(x1, -depth)
        m.face(mat, (a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1), (out[0], out[1], 0),
               (255, 255, 255), uvs=[(0, 0), (1, 0), (1, 1), (0, 1)])
        for s, sgn in ((x0, 1), (x1, -1)):
            c0, c1 = p(s, -depth), p(s, 0)
            m.face("mp_batt_plaster", (c0[0], c0[1], z0), (c1[0], c1[1], z0), (c1[0], c1[1], z1), (c0[0], c0[1], z1),
                   (sgn * e[0], sgn * e[1], 0), P, 3.0)
        c0, c1, c2, c3 = p(x0, 0), p(x1, 0), p(x1, -depth), p(x0, -depth)
        m.face("mp_batt_plaster", (c0[0], c0[1], z1), (c1[0], c1[1], z1), (c2[0], c2[1], z1), (c3[0], c3[1], z1), (0, 0, -1), P, 3.0)


# ------------------------------------------------------------------ cutting the old pieces out
ROOF_MATS = re.compile(r"roof|coping|chimney|ridge|gutter_top")


def cut_rule(c):
    """True for the triangles (centroids, level coordinates) to remove: the slab of the front from the annex to the
    north end, and the corner house's lake front."""
    set_frame("battello")
    u, v = frame(c)
    z = c[..., 2]
    row = (u > ANNEX[0] + 0.02) & (u < LEN - 0.02) & (v > -0.9) & (v < 3.0) & (z > 271.0) & \
        (z < np.interp(u, (0, LEN), (ROOF0, ROOF1)) - 0.06)
    row &= ~((u < 0) & (z > ANNEX_TOP + 0.05))                 # over the annex: the Battello's side wall stays
    ca, cb = CORNER
    e = (cb - ca) / np.linalg.norm(cb - ca)
    nn = np.array([e[1], -e[0]])
    s = (c[..., :2] - ca) @ e
    k = (c[..., :2] - ca) @ nn
    corner = (s > 0.02) & (s < np.linalg.norm(cb - ca) - 0.02) & (np.abs(k) < 1.2) & (z > 271.0) & (z < CORNER_TOP - 0.08)
    return row | corner | cut_debarcadero(c)


def cut_debarcadero(c):
    """The Debarcadero's two faces (slabs in front of and behind them) and the pavilion's walls under its eaves."""
    z = c[..., 2]
    kill = np.zeros(z.shape, bool)
    for name, vmax in (("deb_ne", 1.2), ("deb_se", 1.0)):
        set_frame(name)
        u, v = frame(c)
        kill |= (u > 0.02) & (u < LEN - 0.02) & (v > -0.9) & (v < vmax) & (z > 270.5) & (z < DEB_EAVES - 0.08)
    inside = np.ones(z.shape, bool)
    for i in range(3):
        set_frame("pav%d" % i)
        inside &= frame(c)[1] < 0.5
    kill |= inside & (z > 270.5) & (z < PAV_EAVES - 0.12)
    set_frame("battello")
    return kill


def cut_shopfront(c):
    set_frame("battello")
    u, v = frame(c)
    return (u > -12) & (u < LEN + 2) & (v > -1) & (v < 5)


def rewrite_dae(s, pos, cut, keep_mat=None):
    """dr.rewrite_dae with the triangles of materials matching keep_mat left alone."""
    if keep_mat is None:
        return dr.rewrite_dae(s, pos, cut)
    removed = 0
    out, last = [], 0
    for gm in re.finditer(r'<geometry id="([^"]+)".*?</geometry>', s, re.S):
        gid = gm.group(1)
        G = gm.group(0)
        pa = re.search(r'<float_array id="%s-pa"[^>]*>([^<]*)</float_array>' % re.escape(gid), G)
        V = np.array(pa.group(1).split(), np.float64).reshape(-1, 3) + pos
        Gs, lastg = [], 0
        for b in re.finditer(r'<triangles material="([^"]+)" count="(\d+)">(.*?)<p>([^<]*)</p>\s*</triangles>', G, re.S):
            mat, body = b.group(1), b.group(3)
            Gs.append(G[lastg:b.start()])
            lastg = b.end()
            if keep_mat.search(mat):
                Gs.append(b.group(0))
                continue
            stride = len(re.findall(r'<input ', body))
            idx = np.array(b.group(4).split(), np.int64).reshape(-1, 3, stride)
            kill = cut(V[idx[:, :, 0]].mean(1))
            removed += int(kill.sum())
            keep = idx[~kill]
            if len(keep):
                Gs.append('<triangles material="%s" count="%d">%s<p>%s</p></triangles>'
                          % (mat, len(keep), body, " ".join(map(str, keep.ravel()))))
        Gs.append(G[lastg:])
        out.append(s[last:gm.start()])
        out.append("".join(Gs))
        last = gm.end()
    out.append(s[last:])
    return "".join(out), removed, 0


CUT_GROUPS = ("buildings", "props/shopfronts")


def battello_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    rel = f"art/shapes/{GROUP}"
    shape = f"{lv}/{rel}/battello.dae"
    if shape in zi.NameToInfo:
        print("battello: the level has the row already, nothing done", flush=True)
        return 0
    new_files, stats = {}, {"removed": {}}
    gone, drop = set(), {}
    centre = O + 6 * T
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
            if not ((np.hypot(V[:, 0] - centre[0], V[:, 1] - centre[1]) < 60).any()
                    or (np.hypot(V[:, 0] - 1160.0, V[:, 1] + 2370.0) < 40).any()):
                continue
            if "/props/shopfronts/" in f:
                s2, nrem, _ = rewrite_dae(s, pos, cut_shopfront)
            else:
                s2, nrem, _ = rewrite_dae(s, pos, cut_rule, ROOF_MATS)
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
    print("battello: old pieces removed %s, emptied shapes dropped %s" % (stats["removed"], stats["objects_dropped"]),
          flush=True)
    files, A, means = textures()
    set_frame("battello")
    site = Site(A, means)
    site.battello()
    site.north_house()
    site.annex()
    site.corner_house()
    site.deb_green()
    site.deb_white()
    site.pavilion()
    set_frame("battello")
    tmpd = os.path.join(os.environ.get("TEMP", "/tmp"), f"batt_{os.getpid()}")
    os.makedirs(tmpd, exist_ok=True)
    for fn, im in files.items():
        p = os.path.join(tmpd, fn)
        im.save(p)
        new_files[f"{lv}/{rel}/{fn}"] = open(p, "rb").read()
    origin = np.array([*(O + 8 * T), 272.0])
    mb = site.m.builder(origin)
    stats["triangles"] = mb.triangle_count()
    p = os.path.join(tmpd, "battello.dae")
    mb.write_dae(p, name="battello", origin=origin, detail=2, orient=False)
    new_files[shape] = open(p, "rb").read()
    p = os.path.join(tmpd, "m.json")
    bng.write_materials(p, materials(rel))
    new_files[f"{lv}/{rel}/{GROUP}.materials.json"] = open(p, "rb").read()
    import shutil
    shutil.rmtree(tmpd, ignore_errors=True)
    o = bng.tsstatic("/" + shape, origin, collision=True)
    o["__parent"] = GROUP
    props_items = f"{lv}/main/MissionGroup/props/items.level.json"
    groups = [json.loads(l) for l in zi.read(props_items).decode("utf-8").splitlines() if l.strip()]
    if GROUP not in {g.get("name") for g in groups}:
        groups.append({"name": GROUP, "class": "SimGroup", "persistentId": bng.pid(), "__parent": "props"})
    new_files[props_items] = ("\n".join(json.dumps(g, separators=(",", ":")) for g in groups) + "\n").encode("utf-8")
    new_files[f"{lv}/main/MissionGroup/props/{GROUP}/items.level.json"] = (json.dumps(o, separators=(",", ":")) + "\n").encode("utf-8")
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
    print("battello: %d triangles, written in %.0f s" % (stats["triangles"], time.time() - t0), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(stats, open(report, "w"), indent=1)
    return 0
