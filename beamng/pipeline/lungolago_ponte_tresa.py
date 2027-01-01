"""The lakefront of Ponte Tresa (Via Lugano / Via Lungolago, from the UBS at the station roundabout to the customs
square), its facades modelled by hand from the open street photos (v3.2, 2026-12-18, michi: "fai quelli che avevi
detto prima, 1 thread per edificio": the lakefront houses towards the customs, the bars, the UBS).

The level had these buildings as swissBUILDINGS3D volumes with the generic facades of facades.py: the right
heights and roofs, but the wrong colours, rows of the same window everywhere, the long pink block of the bars with
blank walls, the belle epoque palazzo at the roundabout as a plain yellow box. The photos (70 Mapillary images
2016-2017 of Via Lugano, CC BY-SA 4.0, draft release foto-lungolago, site_photos.py; SWISSIMAGE for the roofs) show:

- the palazzo at the roundabout: cream plaster, a ground floor of rusticated grey-green stone with tall arched shop
  windows over a pink granite plinth, three floors of windows with grey shutters, a balcony in the middle, a deep
  cornice under the attic;
- the UBS on its east side: a low cream annex rounded at the corner, a dark grey band all round over the entrance
  with the bank's keys and red letters (the level's look-alike UBZ), square piers;
- the long pink block of the bars (Bar San Marco, the pizzeria, the espresso bar): three floors over the shops,
  dark green shutters, grey awnings;
- the town hall and post office: a modern pinkish beige block with horizontal grooves, a colonnade of square piers
  on the ground floor, rows of small windows, a glazed band under the eaves, the yellow post sign;
- along the curve to the customs: a salmon house, a yellow one with balconies, cream and white houses with shutters
  and shops (the pharmacies, the games shop) - these lake fronts are only seen far off in the photos: their
  colours from the orthophoto and the distant views, their windows of the kind of the street;
- at the customs square: the white villa with stone quoins, tall ground-floor windows, an iron balcony and the
  recessed loggia floor at the top; the cream block of the Bar Centro with its balconies and orange awnings to the
  lake, the openwork ceramic screen and the poster on its west side.

Each facade is a frame along its wall (u along it, left to right seen from outside; v out of it; z up), placed on
the wall of the built level: measure() finds the wall's plane and ends in the building meshes (first geometry of
each shape). The new facade is a skin 4 cm in front of the old wall (the old wall stays behind it, with its
collision), with plinths, cornices, string courses, quoins, piers and balconies as boxes, and the windows, doors and
shop windows as quads of the level's own openings atlas (bld_openings, bld_openings_lit at night: same uvs as
bld_textures.openings_atlas, so nothing new to load). The old openings, plinths, relief, details, extras and shop
fronts in front of each rebuilt wall are cut out (by triangle centroid, every geometry), and shopfronts.py leaves
these places out (shopfronts.HANDMADE). Signs use the level's names (shopfronts.Place: brands as parodies, other names
turned) on a sign atlas of this step.

Two shapes: the facades, piers and balconies with collision; the openings, signs, awnings and railings without
(decor, lit at night like the buildings).

A finishing step (after negozi_magliaso, before radars); alone: python build_level.py --finish lungolago_ponte_tresa.
Not idempotent: it refuses a level that has the shapes already.
"""
import gzip, json, math, os, re, shutil, time, zipfile
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import bng
import bld_textures
import da_renato as dr
import shopfronts
import osm
from config import LEVEL_NAME, wgs_to_local

GROUP = "lungolago_ponte_tresa"
CENTRE = np.array([-665.0, -2580.0])
REACH = 160.0                                  # m: shapes with a vertex this near the centre are read
SKIN = 0.04                                    # m in front of the old wall
CUT_GROUPS = ("buildings", "props/shopfronts", "props/street_life")
WALL_MATS = ("bld_plaster", "bld_stone", "bld_ashlar", "bld_plinth")
PLASTER_MEAN = 226.0                            # mean of t_bld_plaster (sRGB): vertex colour = tone / mean
ASHLAR_MEAN = 151.0
PLINTH_MEAN = 212.0
RUSTIC = 0.12                                  # how far the rusticated ground floor stands out of the skin
# the places of OSM on these fronts (their signs are drawn here; shopfronts.py leaves them out)
OSM_IDS = ("n2462551024",    # UBS
           "n12298725350",   # Bar San Marco
           "n12301249214",   # Edypizza
           "n12301249215",   # Tacco Espresso
           "n5686246620",    # kiosk
           "n8742015818",    # bar 3 . Zero
           "n10811060134",   # La Posta
           "n10274827259",   # town hall
           "n8792403074",    # Farmacia Malcantonese
           "n11245600220",   # Game Over
           "n8792403072",    # Farmacia Internazionale
           "n5972124933")    # Bar Centro
INTER_B, INTER_BL = "/usr/share/fonts/opentype/inter/Inter-Bold.otf", "/usr/share/fonts/opentype/inter/Inter-Black.otf"
SERIF = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"


def tone(rgb, mean=PLASTER_MEAN):
    return tuple(int(min(255, c * 255 / mean)) for c in rgb)


# ------------------------------------------------------------------ the openings atlas of the level
_ATLAS = {}


def openings():
    """name -> (uv box, w, h) of bld_textures' atlas (the same modules and packing as the build: same uvs)."""
    if not _ATLAS:
        rng = np.random.default_rng(bld_textures.SEED)
        mods = bld_textures.modules(rng)
        AW, AH = bld_textures.ATLAS
        for k, (x, y, w, h) in bld_textures.pack(mods).items():
            _ATLAS[k] = ((x / AW, 1 - (y + h) / AH, (x + w) / AW, 1 - y / AH), mods[k].w, mods[k].h)
    return _ATLAS


# ------------------------------------------------------------------ measuring the walls of the level
def wall_tris(zi, shapes):
    """Vertical triangles of the building walls near the lakefront: (T (n,3,3), normals (n,3))."""
    out = []
    for sn, pos in shapes:
        s = zi.read(sn).decode("utf-8")
        gm = re.search(r'<geometry id="([^"]+)".*?</geometry>', s, re.S)
        if not gm:
            continue
        G, gid = gm.group(0), gm.group(1)
        pa = re.search(r'<float_array id="%s-pa"[^>]*>([^<]*)</float_array>' % re.escape(gid), G)
        V = np.fromstring(pa.group(1), np.float64, sep=" ").reshape(-1, 3) + pos
        for b in re.finditer(r'<triangles material="([^"]+)-mat" count="(\d+)">(.*?)<p>([^<]*)</p>', G, re.S):
            if b.group(1) not in WALL_MATS:
                continue
            st = len(re.findall(r'<input ', b.group(3)))
            idx = np.fromstring(b.group(4), np.int64, sep=" ").reshape(-1, 3, st)[:, :, 0]
            T = V[idx]
            c = T.mean(1)
            k = np.hypot(c[:, 0] - CENTRE[0], c[:, 1] - CENTRE[1]) < REACH
            out.append(T[k])
    T = np.concatenate(out) if out else np.zeros((0, 3, 3))
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    L = np.linalg.norm(n, axis=1)
    k = (L > 0.02) & (np.abs(n[:, 2]) < 0.1 * np.maximum(L, 1e-9))
    return T[k], n[k] / L[k, None]


def ground_tris(zi, shapes):
    """The paved and road surfaces near the lakefront (the ground in front of the facades)."""
    out = []
    for sn, pos in shapes:
        s = zi.read(sn).decode("utf-8")
        gm = re.search(r'<geometry id="([^"]+)".*?</geometry>', s, re.S)
        if not gm:
            continue
        G, gid = gm.group(0), gm.group(1)
        pa = re.search(r'<float_array id="%s-pa"[^>]*>([^<]*)</float_array>' % re.escape(gid), G)
        V = np.fromstring(pa.group(1), np.float64, sep=" ").reshape(-1, 3) + pos
        for b in re.finditer(r'<triangles material="([^"]+)-mat" count="(\d+)">(.*?)<p>([^<]*)</p>', G, re.S):
            if not re.match(r"mp_(road|hard|sidewalk|path)_", b.group(1) + "_"):
                continue
            st = len(re.findall(r'<input ', b.group(3)))
            idx = np.fromstring(b.group(4), np.int64, sep=" ").reshape(-1, 3, st)[:, :, 0]
            T = V[idx]
            c = T.mean(1)
            out.append(T[np.hypot(c[:, 0] - CENTRE[0], c[:, 1] - CENTRE[1]) < REACH])
    return np.concatenate(out) if out else np.zeros((0, 3, 3))


def height_at(G, x, y):
    """The highest ground triangle over (x, y), or None."""
    c = G.mean(1)
    near = np.where((np.abs(c[:, 0] - x) < 12) & (np.abs(c[:, 1] - y) < 12))[0]
    best = None
    for i in near:
        a, b, cc = G[i]
        v0, v1, v2 = b[:2] - a[:2], cc[:2] - a[:2], np.array([x, y]) - a[:2]
        d = v0[0] * v1[1] - v0[1] * v1[0]
        if abs(d) < 1e-9:
            continue
        l1 = (v2[0] * v1[1] - v2[1] * v1[0]) / d
        l2 = (v0[0] * v2[1] - v0[1] * v2[0]) / d
        if l1 >= -1e-3 and l2 >= -1e-3 and l1 + l2 <= 1 + 1e-3:
            z = a[2] + l1 * (b[2] - a[2]) + l2 * (cc[2] - a[2])
            best = z if best is None else max(best, z)
    return best


class Frame:
    """A facade's frame: u along the wall (left to right seen from outside), v out of it, z up."""

    def __init__(self, p0, p1):
        p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
        self.L = float(np.linalg.norm(p1 - p0))
        self.T = (p1 - p0) / self.L
        self.N = np.array([self.T[1], -self.T[0]])
        self.O = p0

    def W(self, u, v, z):
        u, v, z = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float), np.asarray(z, float))
        xy = self.O + u[..., None] * self.T + v[..., None] * self.N
        return np.concatenate([xy, z[..., None]], -1)

    def local(self, P):
        d = np.asarray(P)[..., :2] - self.O
        return d @ self.T, d @ self.N


def measure(fr, T, n, G, top=None):
    """Snap a frame to the wall of the level: its plane (v), its ends (u0, u1), its foot and top, and the ground in
    front. Returns a dict, or None if no wall is there."""
    c = T.mean(1)
    u, v = fr.local(c)
    face = (n[:, :2] @ fr.N > math.cos(math.radians(14))) & (u > -1.5) & (u < fr.L + 1.5) & (np.abs(v) < 1.2)
    if top is not None:
        face &= c[:, 2] < top + 0.5
    if not face.any():
        return None
    A = 0.5 * np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1)
    order = np.argsort(v[face])
    vv, aa = v[face][order], A[face][order]
    v0 = float(vv[np.searchsorted(np.cumsum(aa), aa.sum() / 2)])          # area-weighted median
    on = face & (np.abs(v - v0) < 0.2)
    P = T[on].reshape(-1, 3)
    pu, _ = fr.local(P)
    u0, u1 = max(float(pu.min()), -0.5), min(float(pu.max()), fr.L + 0.5)
    z0, z1 = float(P[:, 2].min()), float(P[:, 2].max())
    if top is not None:
        z1 = min(z1, top)
    gs = []
    for dv in (1.5, 3.0, 5.0, 8.0):                    # the nearest paved ground out in front
        gs = [height_at(G, *fr.W(uu, v0 + dv, 0)[:2]) for uu in np.linspace(u0 + 0.5, u1 - 0.5, 7)]
        gs = [g for g in gs if g is not None and z0 - 1 < g < z0 + 5]
        if gs:
            break
    g = float(np.median(gs)) if gs else z0
    return {"v": v0, "u0": u0, "u1": u1, "z0": z0, "z1": z1, "g": max(g, z0)}


# ------------------------------------------------------------------ the mesh in a facade's frame
class Mesh(dr.Mesh):
    """da_renato's mesh with a frame per facade (set by .at())."""

    def at(self, fr, dv=0.0):
        self.fr, self.dv = fr, dv
        return self

    def Wf(self, u, v, z):
        return self.fr.W(u, v + self.dv, z)

    def face(self, mat, a, b, c, d, nf, col, tile=1.0, uvs=None):
        Fp = [self.Wf(*p) for p in (a, b, c, d)]
        n2 = nf[0] * self.fr.T + nf[1] * self.fr.N
        nn = np.array([n2[0], n2[1], nf[2]])
        if uvs is None:
            if abs(nf[2]) > 0.7:
                uvs = [(p[0] / tile, p[1] / tile) for p in (a, b, c, d)]
            elif abs(nf[1]) >= abs(nf[0]):
                uvs = [(p[0] / tile, p[2] / tile) for p in (a, b, c, d)]
            else:
                uvs = [(p[1] / tile, p[2] / tile) for p in (a, b, c, d)]
        self.quad(mat, Fp, nn, uvs, col)

    def poly_flat(self, mat, pts, z, up, col, tile=1.0):
        for i in range(1, len(pts) - 1):
            P = [self.Wf(p[0], p[1], z) for p in (pts[0], pts[i], pts[i + 1])]
            self.tri(mat, P, (0, 0, 1 if up else -1), [(p[0] / tile, p[1] / tile) for p in (pts[0], pts[i], pts[i + 1])], col)


WHITE = (255, 255, 255)


class Facade:
    """The builder of one facade: the skin and what stands on it, in the frame of the measured wall."""

    def __init__(self, solid, decor, fr, m, A, rng):
        self.s, self.d, self.fr, self.m, self.A, self.rng = solid, decor, fr, m, A, rng
        self.s.at(fr, m["v"])
        self.d.at(fr, m["v"])
        self.u0, self.u1, self.g, self.top = m["u0"], m["u1"], m["g"], m["z1"]
        self.ops = openings()

    # --- plaster and stone
    def skin(self, rgb, z0=None, z1=None, u0=None, u1=None, mat="bld_plaster", mean=PLASTER_MEAN, tile=5.0, v=SKIN):
        u0 = self.u0 if u0 is None else u0
        u1 = self.u1 if u1 is None else u1
        z0 = self.m["z0"] if z0 is None else z0
        z1 = self.top if z1 is None else z1
        self.s.box(mat, u0, u1, 0.0, v, z0, z1, tone(rgb, mean), tile=tile, skip=("-v",))

    def band(self, z0, z1, depth, rgb, u0=None, u1=None, mat="bld_plaster", mean=PLASTER_MEAN, under=None):
        """A string course, cornice or plinth: a box depth m out of the skin (its underside a little darker)."""
        u0 = self.u0 - (depth if mat != "bld_plinth" else 0) * 0.5 if u0 is None else u0
        u1 = self.u1 + (depth if mat != "bld_plinth" else 0) * 0.5 if u1 is None else u1
        col = tone(rgb, mean)
        dark = tuple(int(c * 0.8) for c in col) if under is None else tone(under, mean)
        self.s.box(mat, u0, u1, SKIN, SKIN + depth, z0, z1, col, tile=2.0, skip=("-v",), cols={"-z": dark})

    def cornice(self, z, rgb, depth=0.45, h=0.45, steps=3):
        """A moulded cornice: steps boxes each further out going up."""
        for i in range(steps):
            f = (i + 1) / steps
            self.band(z + h * i / steps, z + h * (i + 1) / steps, depth * f, rgb)

    def quoins(self, rgb, z0, z1, w=0.55, h=0.36, mat="bld_plaster", mean=PLASTER_MEAN, ends=(True, True)):
        """Stone blocks at the corners, long and short in turn."""
        col = tone(rgb, mean)
        z, i = z0, 0
        while z + h <= z1 + 1e-6:
            ww = w if i % 2 == 0 else w * 0.62
            if ends[0]:
                self.s.box(mat, self.u0, self.u0 + ww, SKIN, SKIN + 0.05, z + 0.015, z + h - 0.015, col, skip=("-v",))
            if ends[1]:
                self.s.box(mat, self.u1 - ww, self.u1, SKIN, SKIN + 0.05, z + 0.015, z + h - 0.015, col, skip=("-v",))
            z += h
            i += 1

    def rustic(self, z0, z1, rgb, u0=None, u1=None, course=0.42, mat="bld_ashlar", mean=ASHLAR_MEAN, depth=RUSTIC):
        """Rusticated stone: courses with a groove between them."""
        u0 = self.u0 if u0 is None else u0
        u1 = self.u1 if u1 is None else u1
        col = tone(rgb, mean)
        z = z0
        while z < z1 - 1e-6:
            zz = min(z + course, z1)
            self.s.box(mat, u0, u1, SKIN, SKIN + depth, z + 0.025, zz - 0.025, col, tile=1.5, skip=("-v",))
            z = zz

    def pier(self, uc, w, z0, z1, depth, rgb, mat="bld_plaster", mean=PLASTER_MEAN):
        self.s.box(mat, uc - w / 2, uc + w / 2, SKIN, SKIN + depth, z0, z1, tone(rgb, mean), tile=2.0, skip=("-v",))

    # --- openings of the atlas
    def module(self, name, uc, zb, w=None, h=None, v=0.012, lit=None, flip=False):
        uvb, mw, mh = self.ops[name]
        w = mw if w is None else w
        h = mh if h is None else h
        if zb + h > self.top - 0.25 or uc - w / 2 < self.u0 - 0.05 or uc + w / 2 > self.u1 + 0.05:
            return                                             # no window over the eaves or past the corner
        u0, v0, u1, v1 = uvb
        uv = [(u1, v0), (u0, v0), (u0, v1), (u1, v1)] if flip else [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
        lit = (self.rng.random() < 0.35 and not name.startswith(("railing", "garage"))) if lit is None else lit
        mat = "bld_openings_lit" if lit else "bld_openings"
        self.d.face(mat, (uc - w / 2, SKIN + v, zb), (uc + w / 2, SKIN + v, zb), (uc + w / 2, SKIN + v, zb + h),
                    (uc - w / 2, SKIN + v, zb + h), (0, 1, 0), WHITE, uvs=uv)

    def row(self, name, zb, us, w=None, h=None, **kw):
        for uc in us:
            self.module(name, uc, zb, w, h, **kw)

    def bays(self, n, u0=None, u1=None, margin=1.6):
        u0 = (self.u0 if u0 is None else u0) + margin
        u1 = (self.u1 if u1 is None else u1) - margin
        if n == 1:
            return [(u0 + u1) / 2]
        return list(np.linspace(u0, u1, n))

    # --- balconies, awnings, signs
    def balcony(self, u0, u1, z, depth=1.0, rgb=(200, 198, 192), railing="railing_dark", slab=0.16):
        col = tone(rgb)
        self.s.box("bld_plaster", u0, u1, SKIN, SKIN + depth, z - slab, z, col, tile=2.0, skip=("-v",),
                   cols={"-z": tuple(int(c * 0.75) for c in col)})
        uvb, mw, mh = self.ops[railing]
        a, b, c, d = uvb
        L = u1 - u0
        rep = max(1, round(L / mw))
        uvf = [(a, b), (a + (c - a) * 1.0, b), (c, d), (a, d)]
        for i in range(rep):                                   # the front, both sides (the atlas is one-sided)
            x0, x1 = u0 + L * i / rep, u0 + L * (i + 1) / rep
            for vv, nv in ((SKIN + depth - 0.02, 1), (SKIN + depth - 0.04, -1)):
                pts = [(x0, vv, z), (x1, vv, z), (x1, vv, z + 1.0), (x0, vv, z + 1.0)]
                if nv < 0:
                    pts = [pts[1], pts[0], pts[3], pts[2]]
                self.d.face("bld_openings", *pts, (0, nv, 0), WHITE, uvs=[(a, b), (c, b), (c, d), (a, d)])
        for uu, nu in ((u0 + 0.02, -1), (u1 - 0.02, 1)):       # the sides
            k = max(1, round(depth / mw))
            for s_ in (1, -1):
                p = [(uu, SKIN, z), (uu, SKIN + depth, z), (uu, SKIN + depth, z + 1.0), (uu, SKIN, z + 1.0)]
                if s_ * nu < 0:
                    p = [p[1], p[0], p[3], p[2]]
                self.d.face("bld_openings", *p, (s_ * nu, 0, 0), WHITE,
                            uvs=[(a, b), (a + (c - a) * depth / mw / k, b), (a + (c - a) * depth / mw / k, d), (a, d)])

    def awning(self, u0, u1, z, depth, cell, drop=0.25, valance=0.22):
        """A sloping cloth from the wall at z down to depth m out, with its valance (the cloth's cell of the atlas)."""
        u_0, v_0, u_1, v_1 = self.A.cells[cell]
        top, low = (u0, SKIN, z), (u0, SKIN + depth, z - drop)
        L = u1 - u0
        uv = [(u_0, v_1), (u_0 + (u_1 - u_0) * L / 3.0, v_1), (u_0 + (u_1 - u_0) * L / 3.0, v_0), (u_0, v_0)]
        p = [(u0, SKIN, z), (u1, SKIN, z), (u1, SKIN + depth, z - drop), (u0, SKIN + depth, z - drop)]
        nz = np.array([0, drop, depth]) / math.hypot(drop, depth)
        self.d.face("mp_lungo_cloth", p[3], p[2], p[1], p[0], (0, nz[1], nz[2]), WHITE, uvs=uv[::-1])
        self.d.face("mp_lungo_cloth", p[0], p[1], p[2], p[3], (0, -nz[1], -nz[2]), (200, 200, 200), uvs=uv)
        for nv in (1, -1):
            q = [(u0, SKIN + depth, z - drop - valance), (u1, SKIN + depth, z - drop - valance),
                 (u1, SKIN + depth, z - drop), (u0, SKIN + depth, z - drop)]
            if nv < 0:
                q = [q[1], q[0], q[3], q[2]]
            self.d.face("mp_lungo_cloth", *q, (0, nv, 0), WHITE,
                        uvs=[(u_0, v_0), (u_0 + (u_1 - u_0) * L / 3.0, v_0), (u_0 + (u_1 - u_0) * L / 3.0, v_0 + (v_1 - v_0) * 0.2),
                             (u_0, v_0 + (v_1 - v_0) * 0.2)])

    def sign(self, cell, u0, u1, z0, z1, v=0.06, box=0.05, rgb=(60, 62, 64)):
        """A board on the wall with the cell of the sign atlas on its front."""
        if box > 0:
            self.s.box("mp_lungo_metal", u0, u1, SKIN, SKIN + v, z0, z1, rgb, skip=("-v", "+v"))
        uv = self.A.uv(cell)
        self.d.face("mp_lungo_atlas", (u0, SKIN + v + 0.005, z0), (u1, SKIN + v + 0.005, z0), (u1, SKIN + v + 0.005, z1),
                    (u0, SKIN + v + 0.005, z1), (0, 1, 0), WHITE, uvs=uv)

    def blade(self, cell, u, z0, z1, out=0.9, w=0.06):
        """A projecting sign across the wall (both faces)."""
        self.s.box("mp_lungo_metal", u - w / 2, u + w / 2, SKIN, SKIN + out, z0, z1, (70, 72, 74), skip=("-v",))
        uv = self.A.uv(cell)
        for s_ in (-1, 1):
            uu = u + s_ * (w / 2 + 0.004)
            p = [(uu, SKIN + 0.05, z0), (uu, SKIN + out, z0), (uu, SKIN + out, z1), (uu, SKIN + 0.05, z1)]
            if s_ < 0:
                p = [p[1], p[0], p[3], p[2]]
                self.d.face("mp_lungo_atlas", *p, (-1, 0, 0), WHITE, uvs=[uv[1], uv[0], uv[3], uv[2]])
            else:
                self.d.face("mp_lungo_atlas", *p, (1, 0, 0), WHITE, uvs=uv)

    def arch(self, uc, w, z_spring, rgb, depth=0.1, k=9, key=True, base=SKIN):
        """A stone surround round the top of an opening: a ring of k blocks and a keystone."""
        col = tone(rgb, ASHLAR_MEAN)
        r0, r1 = w / 2, w / 2 + 0.28
        for i in range(k):
            a0, a1 = math.pi * i / k, math.pi * (i + 1) / k
            P = [(uc + r0 * math.cos(a0), z_spring + r0 * math.sin(a0)), (uc + r1 * math.cos(a0), z_spring + r1 * math.sin(a0)),
                 (uc + r1 * math.cos(a1), z_spring + r1 * math.sin(a1)), (uc + r0 * math.cos(a1), z_spring + r0 * math.sin(a1))]
            vv = base + depth
            self.s.face("bld_ashlar", *[(p[0], vv, p[1]) for p in (P[1], P[0], P[3], P[2])][::-1], (0, 1, 0), col)
            for (pa, pb) in ((P[1], P[2]),):
                self.s.face("bld_ashlar", (pa[0], base, pa[1]), (pb[0], base, pb[1]), (pb[0], vv, pb[1]), (pa[0], vv, pa[1]),
                            (math.cos((a0 + a1) / 2), 0, math.sin((a0 + a1) / 2)), col)
        if key:
            self.s.box("bld_ashlar", uc - 0.17, uc + 0.17, base, base + depth + 0.06, z_spring + r0 - 0.05, z_spring + r1 + 0.12,
                       col, skip=("-v",))

    def arched(self, uc, w, z0, z1, glass="shop", base=SKIN):
        """A tall opening with a round top: the shop window up to the spring, a dark tympanum over it."""
        zs = z1 - w / 2
        self.module(glass, uc, z0, w, zs - z0, v=base - SKIN + 0.012, lit=False)
        k = 10
        for i in range(k):                                     # the tympanum: a dark fan
            a0, a1 = math.pi * i / k, math.pi * (i + 1) / k
            P = [(uc, base + 0.01, zs), (uc + w / 2 * math.cos(a0), base + 0.01, zs + w / 2 * math.sin(a0)),
                 (uc + w / 2 * math.cos(a1), base + 0.01, zs + w / 2 * math.sin(a1))]
            self.d.tri("mp_lungo_glass", [self.d.Wf(*p) for p in P[::-1]],
                       np.r_[self.fr.N, 0.0], [(0.5, 0.5), (0.5 + math.cos(a1) / 2, 0.5 + math.sin(a1) / 2),
                                               (0.5 + math.cos(a0) / 2, 0.5 + math.sin(a0) / 2)], WHITE)
        self.arch(uc, w, zs, (150, 150, 138), base=base)


# ------------------------------------------------------------------ sign atlas and cloth
def _font(path, px):
    try:
        return ImageFont.truetype(path, px)
    except OSError:
        return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", px)


def text_cell(text, w, h, bg, fg, font=INTER_B, frac=0.62, frame=None):
    im = Image.new("RGBA", (w, h), bg)
    d = ImageDraw.Draw(im)
    px = int(h * frac)
    f = _font(font, px)
    while d.textlength(text, font=f) > w * 0.9 and px > 8:
        px -= 2
        f = _font(font, px)
    d.text((w / 2, h / 2), text, font=f, fill=fg, anchor="mm")
    if frame:
        d.rectangle([3, 3, w - 4, h - 4], outline=frame, width=max(2, h // 24))
    return im


def keys_logo(h, fg=(255, 255, 255), bg=(40, 42, 46)):
    """Three crossed keys, the look of a bank's mark (not the bank's logo)."""
    im = Image.new("RGBA", (h, h), bg)
    d = ImageDraw.Draw(im)
    c = h / 2
    for a in (90, 210, 330):
        r = math.radians(a)
        x1, y1 = c + 0.38 * h * math.cos(r), c - 0.38 * h * math.sin(r)
        d.line([(c, c), (x1, y1)], fill=fg, width=max(2, h // 16))
        d.ellipse([x1 - h * 0.08, y1 - h * 0.08, x1 + h * 0.08, y1 + h * 0.08], outline=fg, width=max(2, h // 20))
    d.ellipse([c - h * 0.1, c - h * 0.1, c + h * 0.1, c + h * 0.1], fill=fg)
    return im


def places(src=None):
    """shopfronts.Place of OSM_IDS (their kinds, brands, parody names and colours as the rest of the map); src: another extract."""
    src = src or osm.source(osm.POIS, osm.POIS_PINNED)
    out = {}
    if src is None:
        return out
    for e in osm.read(src)["elements"]:
        oid = f"{e['type'][0]}{e['id']}"
        if oid not in OSM_IDS:
            continue
        c = e.get("center") or {"lat": e["lat"], "lon": e["lon"]}
        t = e.get("tags", {})
        k = shopfronts.kind_of(t)
        if k is None:
            continue
        x, y = wgs_to_local(c["lat"], c["lon"])
        pl = shopfronts.Place(oid, float(x), float(y), k, t)
        if pl.title.strip().lower() == (t.get("name") or "").strip().lower():
            pl.title = turned(pl.title)                     # michi: every business name a parody, also "Centro"
        out[oid] = pl
    return out


def turned(name):
    """The last vowel of the longest word turned (shopfronts.parody_name leaves common words as they are)."""
    words = name.split()
    i = max(range(len(words)), key=lambda j: (len(words[j]), -j))
    w, swap = words[i], {"a": "o", "o": "a", "e": "i", "i": "e", "u": "o"}
    for k in range(len(w) - 1, 0, -1):
        if w[k].lower() in swap:
            c = swap[w[k].lower()]
            words[i] = w[:k] + (c.upper() if w[k].isupper() else c) + w[k + 1:]
            break
    return " ".join(words)


def textures(P):
    """The sign atlas (2048 px) and the awning cloths; P: places by OSM id."""
    A = dr.Atlas(2048)
    for oid, p in sorted(P.items()):
        try:
            A.put(oid, shopfronts.sign_image(p, 760, 150).convert("RGBA"))
        except Exception as ex:                                     # never stop the step for one sign
            print("lungolago: no sign for %s (%s)" % (oid, ex), flush=True)
            A.put(oid, text_cell(p.tags.get("name", "Bar"), 760, 150, (240, 238, 230), (40, 40, 40)))
    A.put("ubz", text_cell("UBZ", 520, 200, (40, 42, 46, 255), (226, 0, 26), font=INTER_BL, frac=0.7))
    A.put("ubz_keys", keys_logo(200))
    A.put("ubz_blade", text_cell("UBZ", 300, 300, (226, 0, 26, 255), (255, 255, 255), font=INTER_BL, frac=0.42))
    A.put("municipio", text_cell("MUNICIPIO", 900, 120, (0, 0, 0, 0), (70, 64, 60), font=SERIF, frac=0.62))
    A.put("posta_blade", text_cell("LA PASTA", 300, 300, (255, 204, 0, 255), (20, 20, 20), font=INTER_BL, frac=0.24))
    A.put("pharma", _cross(300))
    A.put("centro", text_cell("BAR CENTRA", 760, 150, (236, 120, 30, 255), (255, 255, 255), font=INTER_BL))
    A.put("prestiti", text_cell("PRESTITI PRIVATI", 760, 150, (40, 60, 140, 255), (255, 230, 60), font=INTER_BL))
    A.put("poster", _poster(300, 450))
    A.put("screen", _screen(240, 450))
    for name, c1, c2, plain in (("cloth_grey", (110, 112, 112), (150, 152, 150), True), ("cloth_green", (36, 70, 52), (230, 228, 214), False),
                                ("cloth_orange", (232, 110, 30), (240, 160, 60), True), ("cloth_red", (180, 30, 34), (236, 232, 220), False),
                                ("cloth_beige", (206, 192, 160), (170, 150, 120), True)):
        A.put(name, shopfronts.stripes_image(c1, c2, plain=plain).resize((256, 128)).convert("RGBA"))
    assert A.y + A.row <= A.S, "lungolago: the sign atlas is full"
    return A


def _cross(n):
    im = Image.new("RGBA", (n, n), (250, 250, 250, 255))
    d = ImageDraw.Draw(im)
    a, b = n * 0.36, n * 0.64
    d.rectangle([a, n * 0.12, b, n * 0.88], fill=(0, 150, 70))
    d.rectangle([n * 0.12, a, n * 0.88, b], fill=(0, 150, 70))
    return im


def _poster(w, h):
    """A big advertising poster (a face and a slogan in the colours of the photo's, no real brand)."""
    rng = np.random.default_rng(5)
    im = Image.new("RGBA", (w, h), (232, 230, 236, 255))
    d = ImageDraw.Draw(im)
    d.ellipse([w * 0.25, h * 0.18, w * 0.8, h * 0.62], fill=(214, 176, 150))
    d.pieslice([w * 0.15, h * 0.08, w * 0.9, h * 0.6], 180, 360, fill=(70, 46, 34))
    d.rectangle([w * 0.18, h * 0.62, w * 0.86, h * 0.96], fill=(120, 110, 150))
    f = _font(INTER_BL, int(w * 0.09))
    for i, line in enumerate(("DO YOU", "LIKE IT?")):
        d.text((w * 0.08, h * (0.70 + 0.09 * i)), line, font=f, fill=(250, 250, 250))
    for _ in range(40):
        x, y = rng.random() * w, rng.random() * h
        d.point((x, y), fill=(200, 200, 210))
    return im


def _screen(w, h):
    """The openwork ceramic screen: rows of square tiles with a round hole."""
    im = Image.new("RGBA", (w, h), (226, 218, 200, 255))
    d = ImageDraw.Draw(im)
    s = w / 5
    for i in range(int(h / s) + 1):
        for j in range(5):
            x, y = j * s, i * s
            d.rectangle([x + 2, y + 2, x + s - 3, y + s - 3], outline=(150, 140, 120), width=3)
            d.ellipse([x + s * 0.28, y + s * 0.28, x + s * 0.72, y + s * 0.72], fill=(60, 56, 50))
            d.polygon([(x + s / 2, y + 6), (x + s - 6, y + s / 2), (x + s / 2, y + s - 6), (x + 6, y + s / 2)],
                      outline=(170, 160, 140))
    return im


def materials(tex_dir):
    L = f"/levels/{LEVEL_NAME}/{tex_dir}"
    return [
        bng.material("mp_lungo_atlas", color_map=f"{L}/t_lungo_atlas.png", roughness=0.5, ground_type="METAL"),
        bng.material("mp_lungo_cloth", color_map=f"{L}/t_lungo_atlas.png", roughness=0.9, vert_color=True,
                     double_sided=False, ground_type="WOOD"),
        bng.material("mp_lungo_metal", base_color=(1, 1, 1, 1), roughness=0.45, metallic=0.4, vert_color=True,
                     ground_type="METAL"),
        bng.material("mp_lungo_glass", base_color=(0.06, 0.07, 0.08, 1), roughness=0.08, metallic=0.6,
                     ground_type="METAL"),
    ]


# ------------------------------------------------------------------ the facades
# (name, p0, p1, top): p0 left and p1 right seen from outside, level coordinates within ~1 m of the wall; top caps
# the measured wall (a taller wall behind on the same plane)
FRONTS = {
    "pal_se": ((-637.41, -2472.25), (-628.53, -2463.86), None),
    "pal_se2": ((-628.53, -2463.94), (-623.64, -2460.37), None),
    "pal_n": ((-638.78, -2452.44), (-650.49, -2460.41), None),
    "ubs_n": ((-620.95, -2448.64), (-627.79, -2449.42), 277.9),
    "ubs_ne": ((-618.06, -2453.80), (-621.71, -2448.74), None),
    "ubs_se": ((-621.51, -2456.29), (-618.06, -2453.80), None),
    "sm": ((-661.56, -2505.79), (-645.35, -2481.67), None),
    "mun": ((-664.80, -2543.81), (-662.77, -2508.03), None),
    "h1": ((-659.87, -2572.74), (-660.59, -2553.51), None),
    "h2": ((-662.51, -2593.85), (-659.77, -2574.83), None),
    "c1": ((-647.93, -2604.16), (-645.52, -2589.78), None),
    "c2": ((-649.86, -2631.93), (-646.49, -2610.81), None),
    "c2_shop": ((-645.83, -2620.08), (-645.20, -2612.72), None),
    "c3": ((-655.22, -2648.88), (-651.42, -2639.81), None),
    "c4": ((-658.84, -2660.56), (-652.33, -2649.91), None),
    "villa_s": ((-711.41, -2704.12), (-700.44, -2699.14), None),
    "villa_e": ((-700.21, -2699.02), (-708.20, -2683.59), None),
    "centro_s": ((-697.67, -2705.09), (-692.80, -2702.31), None),
    "centro_s2": ((-692.05, -2703.58), (-688.26, -2701.21), None),
    "centro_e": ((-688.19, -2701.35), (-694.13, -2690.91), None),
    "centro_w": ((-700.63, -2698.63), (-697.59, -2705.05), None),
}

CREAM = (232, 218, 192)
PAL_STONE = (150, 152, 136)
GRANITE_PINK = (196, 160, 150)
SM_PINK = (228, 192, 186)
MUN_BEIGE = (222, 200, 186)
SALMON = (222, 138, 104)
OCHRE = (230, 196, 120)
IVORY = (236, 230, 214)
LEMON = (238, 214, 140)
ROSE = (226, 176, 160)
WHITE_GREY = (228, 228, 224)
CENTRO_CREAM = (232, 214, 178)


def build_palazzo(f, which):
    g, top = f.g, f.top
    f.skin(CREAM)
    f.band(g - 0.3, g + 0.55, 0.16, GRANITE_PINK, mat="bld_plinth", mean=PLINTH_MEAN)
    f.rustic(g + 0.55, g + 4.2, PAL_STONE)
    f.band(g + 4.2, g + 4.5, 0.22, (200, 196, 182))
    floors = [g + 4.7, g + 7.5, g + 10.3]                    # three floors and the attic over the rustic ground floor
    if which == "pal_se":
        us = f.bays(3, margin=2.0)
        for uc in us:
            f.arched(uc, 2.2, g + 0.55, g + 3.95, base=SKIN + RUSTIC)
        for i, z in enumerate(floors):
            name = "bal_grigio" if (i == 0 and False) else "win_grigio"
            f.row("win_grigio", z + 0.85, us)
            f.band(z + 0.72, z + 0.82, 0.08, (214, 208, 192), u0=f.u0 + 0.6, u1=f.u1 - 0.6)
        f.balcony(us[1] - 1.4, us[1] + 1.4, floors[0] + 0.85, depth=0.9, rgb=(196, 192, 180), railing="railing_dark")
        f.module("bal_grigio", us[1], floors[0] + 0.85, lit=False)
    elif which == "pal_se2":
        us = f.bays(1, margin=1.0)
        f.module("door_wood_granite", us[0], g + 0.55, v=RUSTIC + 0.012, lit=False)
        f.arch(us[0], 1.6, g + 2.95, (150, 150, 138), base=SKIN + RUSTIC)
        for z in floors:
            f.row("win_grigio", z + 0.85, us)
    else:
        us = f.bays(4, margin=1.8)
        for i, uc in enumerate(us):
            if i in (1, 2):
                f.arched(uc, 2.0, g + 0.55, g + 3.9, base=SKIN + RUSTIC)
            else:
                f.module("small_grille", uc, g + 2.4, v=RUSTIC + 0.012, lit=False)
        for z in floors:
            f.row("win_grigio", z + 0.85, us)
    f.cornice(g + 13.0, (214, 206, 188), depth=0.55, h=0.55)
    us_att = f.bays(3 if which != "pal_n" else 4, margin=2.0) if which != "pal_se2" else f.bays(1, margin=1.0)
    f.row("small", g + 13.75, us_att, w=0.9, h=0.8)
    f.cornice(top - 0.35, (214, 206, 188), depth=0.35, h=0.3, steps=2)
    f.quoins((214, 206, 188), g + 4.5, g + 13.0)


def build_ubs(f, which, P):
    g, top = f.g, f.top
    f.skin(CREAM)
    f.band(g - 0.3, g + 0.4, 0.1, (90, 92, 94), mat="bld_plinth", mean=PLINTH_MEAN)
    # the dark band over the ground floor (it runs round the annex: a box on each face)
    zb0, zb1 = top - 1.15, top - 0.1                          # the band under the annex's flat roof
    f.s.box("mp_lungo_metal", f.u0 - 0.35, f.u1 + 0.35, SKIN, SKIN + 0.55, zb0, zb1, (46, 48, 52), skip=("-v",))
    if which == "ubs_ne":
        L = f.u1 - f.u0
        f.sign("ubz_keys", f.u0 + 0.3, f.u0 + 1.3, zb0 + 0.05, zb1 - 0.05, v=0.56, box=0)
        f.sign("ubz", f.u0 + 1.4, min(f.u1 - 0.2, f.u0 + 4.2), zb0 + 0.05, zb1 - 0.05, v=0.56, box=0)
        f.module("door_modern", (f.u0 + f.u1) / 2, g + 0.4, lit=False)
    elif which == "ubs_n":
        f.sign("ubz", f.u0 + 0.6, f.u0 + 3.4, zb0 + 0.05, zb1 - 0.05, v=0.56, box=0)
        f.row("modern_tall", g + 0.9, f.bays(2, margin=1.4), lit=False)
        f.blade("ubz_blade", f.u1 - 0.6, zb0 - 1.0, zb0 - 0.2, out=0.8)
    else:
        f.row("shop_light", g + 0.4, f.bays(1, margin=1.2), lit=False)


def build_sm(f, P):
    g, top = f.g, f.top
    split = 7.9                                               # the low part at the south-west end
    f.skin(SM_PINK)
    f.band(g - 0.3, g + 0.35, 0.08, (170, 164, 158), mat="bld_plinth", mean=PLINTH_MEAN)
    f.band(g + 3.75, g + 4.0, 0.12, (236, 222, 214))
    # the shops: windows, awnings and signs (south-west to north-east: kiosk / Bar San Marco / Tacco / Edypizza)
    shops = [(f.u0 + 0.6, split - 0.4, "n5686246620", "cloth_beige"), (split + 0.4, split + 6.8, "n12298725350", "cloth_grey"),
             (split + 7.3, split + 13.2, "n12301249215", "cloth_grey"), (split + 13.7, f.u1 - 0.8, "n12301249214", "cloth_green")]
    for a, b, oid, cloth in shops:
        n = max(1, int(round((b - a) / 3.1)))
        for i in range(n):
            f.module("shop", a + (b - a) * (i + 0.5) / n, g + 0.35, (b - a) / n - 0.15, 3.0, lit=False)
        if oid in P:
            f.sign(oid, a + 0.3, b - 0.3, g + 3.05, g + 3.7)
        f.awning(a, b, g + 3.0, 1.8, cloth, drop=0.5)
    # upper floors of the tall part, dark green shutters
    us = f.bays(7, u0=split, margin=1.5)
    for z in (g + 4.4, g + 7.4, g + 10.4):
        f.row("win_verde_scuro", z + 0.75, us)
    f.cornice(top - 0.45, (238, 226, 218), depth=0.4, h=0.4)
    f.cornice(g + 7.0, (236, 222, 214), depth=0.04, h=0.05, steps=1) if False else None
    # the low part: one floor over the kiosk
    f.row("win_verde_scuro", g + 4.85, f.bays(2, u1=split, margin=1.6))


def build_mun(f, P):
    g, top = f.g, f.top
    f.skin(MUN_BEIGE)
    for z in np.arange(g + 4.6, top - 1.6, 0.95):              # the horizontal grooves
        f.band(z, z + 0.05, 0.015, (176, 156, 146), u0=f.u0, u1=f.u1)
    # the colonnade: dark glazing behind square piers, a deep beam over them
    piers = list(np.arange(f.u0 + 0.5, f.u1 - 0.4, 4.4)) + [f.u1 - 0.4]
    for a, b in zip(piers[:-1], piers[1:]):
        f.module("ribbon_dark", (a + b) / 2, g + 0.1, b - a - 0.7, 3.4, lit=False)
    for uc in piers:
        f.pier(uc, 0.7, g - 0.2, g + 3.9, 0.7, (226, 206, 194))
    f.band(g + 3.9, g + 4.45, 0.75, (226, 206, 194), u0=f.u0, u1=f.u1)
    # the rows of windows: pairs of small square windows, slits at the post office end
    for z in (g + 5.4, g + 8.2):
        us = []
        for uc in np.arange(f.u0 + 2.0, f.u1 - 1.5, 3.1):
            us += [uc - 0.55, uc + 0.55]
        f.row("small", z, us, w=0.8, h=1.0)
    f.row("ribbon", top - 1.55, [f.u0 + (f.u1 - f.u0) * (i + 0.5) / 10 for i in range(10)], w=(f.u1 - f.u0) / 10 - 0.25, h=1.0)
    f.cornice(top - 0.4, (236, 222, 212), depth=0.3, h=0.4, steps=2)
    f.sign("municipio", f.u0 + 13.5, f.u0 + 21.5, g + 3.98, g + 4.4, v=0.77, box=0)
    if "n10811060134" in P:
        f.sign("n10811060134", f.u1 - 8.0, f.u1 - 3.2, g + 4.5, g + 5.25)
    f.blade("posta_blade", f.u1 - 2.2, g + 2.6, g + 3.4, out=1.4)
    if "n8742015818" in P:
        f.sign("n8742015818", f.u0 + 1.0, f.u0 + 5.0, g + 4.5, g + 5.2)


def classic(f, rgb, shutter, floors, bays, ground, top_cornice=True, quoins=None, plinth=(170, 166, 160),
            balconies=(), sill=None):
    """A Ticino town house: plinth, ground floor items, rows of windows with shutters, sills band, cornice."""
    g = f.g
    floors = [z for z in floors if z + 2.5 <= f.top - 0.3]     # the storeys the measured wall has room for
    f.skin(rgb)
    f.band(g - 0.3, g + 0.4, 0.06, plinth, mat="bld_plinth", mean=PLINTH_MEAN)
    us = f.bays(bays, margin=1.4) if isinstance(bays, int) else bays
    for i, z in enumerate(floors):
        for j, uc in enumerate(us):
            if (i, j) in balconies:
                f.module(f"bal_{shutter}", uc, z + 0.1, lit=False)
                f.balcony(uc - 1.3, uc + 1.3, z + 0.1, depth=0.95, rgb=(200, 198, 192), railing="railing_dark")
            else:
                f.module(f"win_{shutter}", uc, z + 0.85)
        if sill:
            f.band(z + 0.74, z + 0.84, 0.05, sill)
    for item in ground:
        kind = item[0]
        if kind == "shop":
            _, a, b, oid, cloth, sign = item
            n = max(1, int(round((b - a) / 3.1)))
            for i in range(n):
                f.module("shop", a + (b - a) * (i + 0.5) / n, g + 0.4, (b - a) / n - 0.15, 2.9, lit=False)
            if sign:
                f.sign(sign, a + 0.2, b - 0.2, g + 3.0, g + 3.6)
            if cloth:
                f.awning(a, b, g + 2.95, 1.5, cloth, drop=0.45)
        elif kind == "door":
            f.module(item[2], item[1], g + 0.4, lit=False)
        elif kind == "win":
            f.module(f"win_{shutter}", item[1], g + 1.1)
        elif kind == "cross":
            f.blade("pharma", item[1], g + 2.8, g + 3.6, out=0.8)
    if top_cornice:
        f.cornice(f.top - 0.4, tuple(min(255, c + 14) for c in rgb), depth=0.35, h=0.35, steps=2)
    if quoins:
        f.quoins(quoins, g + 0.4, f.top - 0.4)


def build_centro(f, which, P):
    g, top = f.g, f.top
    f.skin(CENTRO_CREAM)
    f.band(g - 0.3, g + 0.4, 0.06, (150, 146, 140), mat="bld_plinth", mean=PLINTH_MEAN)
    floors = [g + 3.6, g + 6.5, g + 9.4, g + 12.3, g + 15.2]
    floors = [z for z in floors if z + 2.4 < top]
    if which == "centro_e":                                   # balconies with orange awnings to the lake
        us = f.bays(3, margin=1.8)
        for z in floors:
            f.row("bal_roller_brown", z + 0.1, us)
            f.balcony(f.u0 + 0.4, f.u1 - 0.4, z + 0.1, depth=1.3, rgb=(222, 214, 200), railing="railing_light")
            f.awning(f.u0 + 0.6, f.u1 - 0.6, z + 2.55, 1.2, "cloth_orange", drop=0.6, valance=0.15)
        f.row("shop_light", g + 0.4, f.bays(3, margin=2.0), lit=False)
        f.awning(f.u0 + 0.4, f.u1 - 0.4, g + 3.1, 2.2, "cloth_orange", drop=0.6)
        f.sign("centro", f.u0 + 1.0, f.u0 + 6.0, g + 3.2, g + 3.55, v=0.08)
    elif which == "centro_w":                                  # the ceramic screen and the poster
        L = f.u1 - f.u0
        f.sign("screen", f.u0 + 0.5, f.u0 + 0.5 + min(2.2, L * 0.35), g + 3.2, top - 1.0, v=0.1, box=0.02, rgb=(200, 190, 170))
        f.sign("poster", f.u1 - 0.3 - min(3.6, L * 0.5), f.u1 - 0.3, g + 8.0, min(top - 1.0, g + 13.5), v=0.08)
        f.sign("prestiti", f.u0 + 0.4, f.u1 - 0.4, g + 2.6, g + 3.2)
        f.module("door_modern", f.u0 + 1.2, g + 0.4, lit=False)
    else:
        us = f.bays(max(1, int((f.u1 - f.u0) // 2.4)), margin=1.0)
        for z in floors:
            f.row("roller_brown", z + 0.85, us)
        f.row("shop_light", g + 0.4, f.bays(1, margin=0.6), w=f.u1 - f.u0 - 1.2, h=2.8, lit=False)
        if which == "centro_s2":
            f.awning(f.u0 + 0.3, f.u1 - 0.3, g + 3.1, 2.0, "cloth_orange", drop=0.55)
            if "n5972124933" in P:
                f.sign("n5972124933", f.u0 + 0.3, f.u1 - 0.3, g + 3.25, g + 3.75)
    f.cornice(top - 0.3, (240, 228, 200), depth=0.25, h=0.3, steps=2)


def build_villa(f, which):
    g, top = f.g, f.top
    f.skin(WHITE_GREY)
    f.band(g - 0.3, g + 0.5, 0.1, (150, 150, 146), mat="bld_plinth", mean=PLINTH_MEAN)
    f.band(g + 0.5, g + 0.62, 0.08, (210, 210, 206))
    floors = [g + 0.9, g + 4.4, g + 7.8]
    n = 3 if which == "villa_s" else 4
    us = f.bays(n, margin=1.8)
    for i, z in enumerate(floors):
        for j, uc in enumerate(us):
            if which == "villa_e" and i == 1 and j in (1, 2):
                continue
            f.module("win_grigio_granite" if i else "french_grigio", uc, z + (0.85 if i else 0.0), lit=None if i else False)
        f.band(z + 3.15, z + 3.3, 0.1, (214, 214, 210))
    if which == "villa_e":
        f.module("bal_grigio", us[1], floors[1] + 0.1, lit=False)
        f.module("bal_grigio", us[2], floors[1] + 0.1, lit=False)
        f.balcony(us[1] - 1.2, us[2] + 1.2, floors[1] + 0.1, depth=1.1, rgb=(214, 214, 210), railing="railing_dark")
    # the loggia floor: a recessed dark band of windows between piers under the flat roof
    zl = g + 11.2
    if zl + 1.6 < top:
        f.band(zl - 0.25, zl, 0.25, (214, 214, 210))
        L = f.u1 - f.u0
        k = max(2, int(L // 2.6))
        for i in range(k):
            a, b = f.u0 + L * i / k + 0.25, f.u0 + L * (i + 1) / k - 0.25
            f.module("modern_blind", (a + b) / 2, zl + 0.15, b - a, top - zl - 0.7, lit=None)
        for i in range(k + 1):
            f.pier(f.u0 + L * i / k, 0.36, zl, top - 0.45, 0.08, (232, 232, 228))
    f.cornice(top - 0.45, (236, 236, 232), depth=0.35, h=0.4, steps=2)
    f.quoins((206, 206, 200), g + 0.62, zl - 0.25)


def build(fronts, P, A):
    """The two meshes (solid, decor) of every measured facade; fronts: name -> (Frame, measure)."""
    solid, decor = Mesh(), Mesh()
    rng = np.random.default_rng(18)
    for name, (fr, m) in fronts.items():
        f = Facade(solid, decor, fr, m, A, rng)
        if name.startswith("pal"):
            build_palazzo(f, name)
        elif name.startswith("ubs"):
            build_ubs(f, name, P)
        elif name == "sm":
            build_sm(f, P)
        elif name == "mun":
            build_mun(f, P)
        elif name == "h1":
            g = f.g
            classic(f, SALMON, "grigio", [g + 3.4, g + 6.3], 5,
                    [("shop", f.u0 + 0.6, f.u0 + 6.6, None, "cloth_beige", None), ("door", f.u0 + 8.2, "door_grey"),
                     ("shop", f.u0 + 9.8, f.u1 - 0.6, None, None, None)], sill=(200, 140, 112))
        elif name == "h2":
            g = f.g
            classic(f, OCHRE, "verde", [g + 3.6, g + 6.5, g + 9.4, g + 12.3], 5,
                    [("shop", f.u0 + 0.6, f.u0 + 9.0, None, "cloth_green", None), ("door", f.u0 + 10.6, "door_green"),
                     ("shop", f.u0 + 12.2, f.u1 - 0.6, None, None, None)],
                    balconies=((1, 1), (1, 3), (2, 1), (2, 3), (3, 1), (3, 3)))
        elif name == "c1":
            g = f.g
            classic(f, IVORY, "marrone", [g + 3.6, g + 6.6, g + 9.6, g + 12.6], 4,
                    [("shop", f.u0 + 0.6, f.u0 + 7.0, "n11245600220" if "n11245600220" in P else None, "cloth_red",
                      "n11245600220" if "n11245600220" in P else None), ("door", f.u0 + 8.6, "door_brown"),
                     ("win", f.u0 + 11.2)], quoins=(214, 206, 188))
        elif name == "c2":
            g = f.g
            classic(f, LEMON, "verde_scuro", [g + 3.8, g + 6.8, g + 9.8, g + 12.8], 6,
                    [("door", f.u0 + 1.6, "door_wood_granite"), ("win", f.u0 + 4.4), ("win", f.u0 + 7.4)],
                    balconies=((0, 2), (0, 3), (1, 2), (1, 3)), sill=(236, 226, 190))
        elif name == "c2_shop":                                   # the pharmacy's low shop in front
            g = f.g
            f.skin((236, 234, 228))
            f.band(g - 0.3, g + 0.3, 0.05, (150, 150, 146), mat="bld_plinth", mean=PLINTH_MEAN)
            zt = f.top - 0.6                                       # the low shop: window to under its sign
            f.module("shop_light", (f.u0 + f.u1) / 2, min(g + 0.3, zt - 1.2), f.u1 - f.u0 - 0.8, zt - min(g + 0.3, zt - 1.2) - 0.05, lit=False)
            if "n8792403074" in P:
                f.sign("n8792403074", f.u0 + 0.4, f.u1 - 0.4, zt, f.top - 0.08)
            f.blade("pharma", f.u1 - 0.3, zt - 0.9, zt - 0.15, out=0.75)
        elif name == "c3":
            g = f.g
            classic(f, ROSE, "marrone", [g + 3.4, g + 6.3, g + 9.2], 3,
                    [("shop", f.u0 + 0.5, f.u1 - 2.6, "n8792403072" if "n8792403072" in P else None, None,
                      "n8792403072" if "n8792403072" in P else None), ("door", f.u1 - 1.4, "door_brown")])
            if "n8792403072" in P:
                f.blade("pharma", f.u0 + 0.6, g + 3.8, g + 4.55, out=0.75)
        elif name == "c4":
            g = f.g
            classic(f, (240, 238, 232), "grigio", [g + 4.4, g + 7.4, g + 10.4], 4,
                    [("shop", f.u0 + 0.5, f.u0 + 6.0, None, "cloth_red", None), ("door", f.u0 + 7.4, "door_modern"),
                     ("shop", f.u0 + 8.8, f.u1 - 0.5, None, None, None)], balconies=((0, 1), (0, 2)))
        elif name.startswith("villa"):
            build_villa(f, name)
        elif name.startswith("centro"):
            build_centro(f, name, P)
    return solid, decor


# ------------------------------------------------------------------ cutting the old pieces out
def cut_rule(prisms):
    """True for the triangles (centroids) in front of a rebuilt wall: openings, plinths, relief, details, shop
    fronts. prisms: [(Frame, measure)]; the old wall itself (its plaster) is kept by the caller."""
    def rule(c, depth=2.5):
        kill = np.zeros(len(c), bool)
        for fr, m in prisms:
            u, v = fr.local(c)
            v = v - m["v"]
            kill |= (u > m["u0"] - 0.3) & (u < m["u1"] + 0.3) & (v > -0.35) & (v < depth) & \
                (c[:, 2] > m["z0"] - 0.5) & (c[:, 2] < m["z1"] + 0.6)
        return kill
    return rule


KEEP = ("bld_plaster-mat", "bld_stone-mat", "bld_ashlar-mat", "bld_roof_")


def rewrite_dae(s, pos, rule, keep_walls):
    """The DAE text with the triangles the rule takes removed (every geometry); keep_walls: the old walls and roofs
    of the building shapes stay (the new skin covers them)."""
    removed = 0
    out, last = [], 0
    for gm in re.finditer(r'<geometry id="([^"]+)".*?</geometry>', s, re.S):
        gid = gm.group(1)
        G = gm.group(0)
        pa = re.search(r'<float_array id="%s-pa"[^>]*>([^<]*)</float_array>' % re.escape(gid), G)
        V = np.fromstring(pa.group(1), np.float64, sep=" ").reshape(-1, 3) + pos
        Gs, lastg = [], 0
        for b in re.finditer(r'<triangles material="([^"]+)" count="(\d+)">(.*?)<p>([^<]*)</p>\s*</triangles>', G, re.S):
            mat, body = b.group(1), b.group(3)
            if keep_walls and mat.startswith(KEEP):
                continue
            stride = len(re.findall(r'<input ', body))
            idx = np.fromstring(b.group(4), np.int64, sep=" ").reshape(-1, 3, stride)
            kill = rule(V[idx[:, :, 0]].mean(1))
            if not kill.any():
                continue
            removed += int(kill.sum())
            keep = idx[~kill]
            Gs.append(G[lastg:b.start()])
            if len(keep):
                Gs.append('<triangles material="%s" count="%d">%s<p>%s</p></triangles>'
                          % (mat, len(keep), body, " ".join(map(str, keep.ravel()))))
            lastg = b.end()
        Gs.append(G[lastg:])
        out.append(s[last:gm.start()])
        out.append("".join(Gs))
        last = gm.end()
    out.append(s[last:])
    return "".join(out), removed


# The T-shaped roof south of the FLP station (-655,-2483): one grey stone roof in the orthophoto, but the survey's
# roof parts came out half bld_roof_metal and half bld_roof_piode, and the two textures met along its hips and
# ridges (the joint test in the game read it as one roof crossing another). Its metal faces become stone.
PIODE_ROOF = [(-672.0, -2486.0), (-662.0, -2468.5), (-647.0, -2467.0), (-638.0, -2475.0), (-655.5, -2501.5),
              (-666.0, -2495.0)]
PIODE_Z = (278.0, 287.0)                       # the flat annex roof to the south (277.2 m) stays metal


def piode_rule(c):
    x, y, z = c[..., 0], c[..., 1], c[..., 2]
    P = np.asarray(PIODE_ROOF)
    inside = np.zeros(x.shape, bool)
    j = len(P) - 1
    for i in range(len(P)):
        (xi, yi), (xj, yj) = P[i], P[j]
        cross = ((yi > y) != (yj > y)) & (x < (xj - xi) * (y - yi) / np.where(yj == yi, 1e-9, yj - yi) + xi)
        inside ^= cross
        j = i
    return inside & (z > PIODE_Z[0]) & (z < PIODE_Z[1])


def retag_dae(s, pos, src, dst, rule):
    """The DAE text with the src triangles the rule takes moved to dst, in every geometry that has both lists
    (a far level without a dst list keeps them as they are). Returns (text, moved)."""
    moved = 0
    out, last = [], 0
    pat = r'<triangles material="([^"]+)" count="(\d+)">(.*?)<p>([^<]*)</p>\s*</triangles>'
    for gm in re.finditer(r'<geometry id="([^"]+)".*?</geometry>', s, re.S):
        gid, G = gm.group(1), gm.group(0)
        blocks = {b.group(1): b for b in re.finditer(pat, G, re.S)}
        if src + "-mat" not in blocks or dst + "-mat" not in blocks:
            continue
        pa = re.search(r'<float_array id="%s-pa"[^>]*>([^<]*)</float_array>' % re.escape(gid), G)
        V = np.fromstring(pa.group(1), np.float64, sep=" ").reshape(-1, 3) + pos
        bs, bd = blocks[src + "-mat"], blocks[dst + "-mat"]
        if len(re.findall(r'<input ', bs.group(3))) != len(re.findall(r'<input ', bd.group(3))):
            continue
        k = len(re.findall(r'<input ', bs.group(3)))
        Is = np.fromstring(bs.group(4), np.int64, sep=" ").reshape(-1, 3, k)
        Id = np.fromstring(bd.group(4), np.int64, sep=" ").reshape(-1, 3, k)
        mv = rule(V[Is[:, :, 0]].mean(1))
        if not mv.any():
            continue
        moved += int(mv.sum())
        new = {bs: Is[~mv], bd: np.concatenate([Id, Is[mv]])}
        Gs, lastg = [], 0
        for b in sorted(new, key=lambda b: b.start()):
            Gs.append(G[lastg:b.start()])
            if len(new[b]):
                Gs.append('<triangles material="%s" count="%d">%s<p>%s</p></triangles>'
                          % (b.group(1), len(new[b]), b.group(3), " ".join(map(str, new[b].ravel()))))
            lastg = b.end()
        Gs.append(G[lastg:])
        out.append(s[last:gm.start()])
        out.append("".join(Gs))
        last = gm.end()
    out.append(s[last:])
    return "".join(out), moved


# ------------------------------------------------------------------ the step
def lungolago_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    rel_dir = f"art/shapes/{GROUP}"
    shape_s, shape_d = f"{lv}/{rel_dir}/lungolago.dae", f"{lv}/{rel_dir}/lungolago_decor.dae"
    if shape_s in zi.NameToInfo:
        print("lungolago: the level has the lakefront already, nothing done", flush=True)
        return 0
    # the shapes near the lakefront
    near = {"buildings": [], "ground": [], "cut": []}
    for f in zi.namelist():
        if not f.endswith("items.level.json") or "/MissionGroup/" not in f:
            continue
        grp = f.split("/MissionGroup/")[1].rsplit("/items.level.json", 1)[0]
        is_b = grp == "buildings"
        is_g = grp.startswith("roads/")
        is_c = any(grp == c or grp.startswith(c + "/") for c in CUT_GROUPS)
        if not (is_b or is_g or is_c):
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
            pa = re.search(r'<float_array id="[^"]+-pa"[^>]*>([^<]*)</float_array>', s)
            if not pa:
                continue
            V = np.fromstring(pa.group(1), np.float64, sep=" ").reshape(-1, 3)[::7] + pos
            if not (np.hypot(V[:, 0] - CENTRE[0], V[:, 1] - CENTRE[1]) < REACH).any():
                continue
            if is_b:
                near["buildings"].append((sn, pos))
            if is_g:
                near["ground"].append((sn, pos))
            if is_c:
                near["cut"].append((sn, pos, is_b))
    T, n = wall_tris(zi, near["buildings"])
    G = ground_tris(zi, near["ground"])
    fronts, stats = {}, {"facades": {}, "removed": {}}
    for name, (p0, p1, top) in FRONTS.items():
        fr = Frame(p0, p1)
        m = measure(fr, T, n, G, top)
        if m is None:
            print("lungolago: no wall at %s, left out" % name, flush=True)
            continue
        fronts[name] = (fr, m)
        stats["facades"][name] = {k: round(v, 2) for k, v in m.items()}
    print("lungolago: %d facades measured: %s" % (len(fronts), {k: (v["u1"] - v["u0"], v["z1"] - v["g"])
                                                               for k, v in stats["facades"].items()}), flush=True)
    rule = cut_rule(list(fronts.values()))
    new_files = {}
    for sn, pos, is_b in near["cut"]:
        s = zi.read(sn).decode("utf-8")
        s2, nrem = rewrite_dae(s, pos, rule, keep_walls=sn.rsplit("/", 1)[1].startswith("bld_"))
        nmov = 0
        if sn.rsplit("/", 1)[1].startswith("bld_"):
            s2, nmov = retag_dae(s2, pos, "bld_roof_metal", "bld_roof_piode", piode_rule)
        if nrem or nmov:
            new_files[sn] = s2.encode("utf-8")
        if nrem:
            stats["removed"][sn.rsplit("/", 1)[1]] = nrem
        if nmov:
            stats.setdefault("roof_to_piode", {})[sn.rsplit("/", 1)[1]] = nmov
    print("lungolago: old pieces removed %s, roof faces to stone %s" % (stats["removed"], stats.get("roof_to_piode")),
          flush=True)
    P = places()
    A = textures(P)
    solid, decor = build(fronts, P, A)
    tmpd = os.path.join(os.environ.get("TEMP", "/tmp"), f"lungo_{os.getpid()}")
    os.makedirs(tmpd, exist_ok=True)
    p = os.path.join(tmpd, "t_lungo_atlas.png")
    A.im.save(p)
    new_files[f"{lv}/{rel_dir}/t_lungo_atlas.png"] = open(p, "rb").read()
    origin = np.array([*CENTRE, 270.0])
    objs = []
    for mesh, shape, col, name in ((solid, shape_s, True, "lungolago"), (decor, shape_d, False, "lungolago_decor")):
        mb = mesh.builder(origin)
        stats[f"triangles_{name}"] = mb.triangle_count()
        p = os.path.join(tmpd, f"{name}.dae")
        mb.write_dae(p, name=name, origin=origin, detail=2, orient=False)
        new_files[shape] = open(p, "rb").read()
        o = bng.tsstatic(f"/{shape}", origin, collision=col)
        if not col:
            o.update(NIGHT)
        o["__parent"] = GROUP
        objs.append(o)
    p = os.path.join(tmpd, "m.json")
    bng.write_materials(p, materials(rel_dir))
    new_files[f"{lv}/{rel_dir}/{GROUP}.materials.json"] = open(p, "rb").read()
    shutil.rmtree(tmpd, ignore_errors=True)
    props_items = f"{lv}/main/MissionGroup/props/items.level.json"
    groups = [json.loads(l) for l in zi.read(props_items).decode("utf-8").splitlines() if l.strip()]
    if GROUP not in {g.get("name") for g in groups}:
        groups.append({"name": GROUP, "class": "SimGroup", "persistentId": bng.pid(), "__parent": "props"})
    new_files[props_items] = ("\n".join(json.dumps(g, separators=(",", ":")) for g in groups) + "\n").encode("utf-8")
    new_files[f"{lv}/main/MissionGroup/props/{GROUP}/items.level.json"] = \
        ("\n".join(json.dumps(o, separators=(",", ":")) for o in objs) + "\n").encode("utf-8")
    with zi.writer() as zo:
        for inf in zi.infolist():
            if inf.filename in new_files:
                zo.writestr(inf, new_files.pop(inf.filename))
            else:
                zo.keep(inf)
        now = time.localtime()[:6]
        for name, data in sorted(new_files.items()):
            zo.writestr(zipfile.ZipInfo(name, now), data)
    print("lungolago: %d + %d triangles, written in %.0f s" % (stats["triangles_lungolago"], stats["triangles_lungolago_decor"],
                                                               time.time() - t0), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(stats, open(report, "w"), indent=1)
    return 0


NIGHT = {"nightEmissive": "1", "nightEmissiveColor": "255 214 160", "instanceColor": [0, 0, 0, 1]}


if __name__ == "__main__":
    import sys
    lungolago_step(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
