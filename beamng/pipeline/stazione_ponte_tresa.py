"""The FLP terminus of Ponte Tresa under its car park deck, modelled by hand from the open street photos, the
cadastral survey and swissTLM3D (v3.3, 2026-12-18, michi: "modella a mano ... 1 thread per edificio", item 1 of the
list: the FLP station of Ponte Tresa with its canopies and platforms).

In the level the station was not there: the survey's deck (SOSF 'riparo', 1,063 m2) over the four tracks is solid in
the DTM (the LiDAR ground under a roof is its top), so the terrain stood as a block 5.6 m high, dressed in the steep
skin, and the four tracks ran into its face 45 m before their buffers. The photos (22 Mapillary images 2016-2017,
CC BY-SA, draft release foto-stazione-tresa; never in git) show: the platforms under a dark concrete deck with square
columns and soffit lights, the orange FLP trains, white concrete benches, the station boards; from the lane the open
front of the deck with the trains, a one-storey beige building with ribbon windows along the lane, a stair up to
the deck at its corner; on the deck a car park with yellow stalls (orthophoto) and a hedge along its edge.

Built here, in a frame along the tracks (u towards the buffers, azimuth 247.6 deg, v across towards the lane):
- the terrain under the deck carved to the track bed, and for 2.2 m behind the walls where the ground stays high
  (so the terrain's sloped squares are hidden behind the walls and under the slab, see CLAUDE.md "Terrain fixes");
- retaining walls of the pit (stone on the long side, concrete at the end), a ballast floor;
- the four tracks from the swissTLM3D lines, joined to the level's rails where they end, sleepers, ballast beds and
  buffer stops;
- island platforms between tracks 2-3 and 3-4, a side platform along track 4 and a head platform behind the buffers,
  white safety lines, columns, soffit lights, station boards, benches;
- the deck slab over the whole survey outline (and over the bands behind the walls), soffit, fascia, asphalt top
  draped on the old ground (the deck's access road stays 6 cm over it), yellow stalls, a hedge planter and railings;
- the station building along the lane (ribbon windows, roller blind boxes, glazed door, posters, cornice) and the
  stair tower at the lane corner with the railway's sign (the look-alike name FLAP, as every
  company name of the map).
Removed: the skin, walls, road edge faces, wear, rails, catenary masts and forest items inside (taken by triangle
centroid on every geometry of a DAE, as negozi_magliaso). The level's rail materials are reused; the rest has its own.

A finishing step (after negozi_magliaso, before lod); alone: python build_level.py --finish stazione_ponte_tresa.
Not idempotent: it refuses a level that has its shapes already.
"""
import json, math, os, re, time, zipfile
import numpy as np
import shapely
from PIL import Image, ImageDraw, ImageFilter
import bng
import optimize_level
import da_renato as dr
from config import LEVEL_NAME

GROUP = "stazione_ponte_tresa"
POS_RE = re.compile(r'"pos":\[([-0-9.eE]+),([-0-9.eE]+)')
O = np.array([-638.8, -2424.0])
T = np.array([-0.92479508, -0.38046559])            # along the tracks, towards the buffers
N = np.array([0.38046559, -0.92479508])             # across them, towards the lane (T turned +90 deg)

# the survey deck (SOSF riparo) and the pit in the frame
DECK = [(55.7, -1.3), (19.3, -2.3), (9.2, -2.6), (9.1, 3.0), (-4.8, 18.0), (-0.8, 18.2), (-1.8, 19.1), (31.1, 19.6),
        (38.6, 19.8), (45.7, 19.6), (53.1, 11.3), (56.3, 8.4), (55.6, 4.5)]
WALL_NW = [(9.2, -1.7), (55.0, -1.7)]
WALL_SW = [(55.0, -1.7), (55.0, 8.4), (53.1, 11.3), (45.7, 19.6)]
PIT = [(9.2, -1.7), (55.0, -1.7), (55.0, 8.4), (53.1, 11.3), (45.7, 19.6), (-1.8, 19.6), (-4.8, 18.0), (9.1, 3.0)]
BEHIND = 2.2           # terrain carved behind the walls (one terrain square's diagonal + a little)
COVER = 4.5            # slab reaching behind the walls: over every square that slopes into the carve
WALL_T = 0.4

FLOOR_TER = 275.20     # the carved terrain
FLOOR = 275.58         # ballast floor of the pit
PLAT = 276.33          # platform top (about 35 cm over the rail head)
SOF = 280.50           # deck soffit
TOP_MIN = 281.25       # deck top where the old ground was lower
TOP_OVER = 0.04        # over the old ground (the roads on the deck are 0.10 over it)
GAUGE = 0.53           # rail centre from the track centre (metre gauge)
EDGE = 1.45            # platform edge from the track centre

# swissTLM3D track lines (frame) and their buffer ends
TRACKS = [[(-0.5, 0.0), (53.1, 0.0)],
          [(-0.4, 4.2), (52.8, 4.1)],
          [(-7.4, 8.4), (47.5, 9.6)],
          [(-20.9, 13.1), (21.2, 13.9), (47.2, 14.3)]]

BLD = (14.0, 44.0, 17.2, 19.6)                     # station building along the lane
STAIR = (-7.4, -1.2, 17.1, 19.0)                   # stair tower (kept off the lane's AI road, edge v 19.15)

CONC = (178, 175, 168)
CONC_DARK = (112, 110, 106)
SOFFIT = (92, 91, 88)
PLASTER = (186, 158, 128)
PLASTER_LIGHT = (214, 196, 168)
GALV = (150, 154, 156)
WHITE = (236, 236, 232)
YELLOW = (238, 190, 30)
RED = (190, 30, 28)
SBB_BLUE = (20, 62, 128)
HEDGE = (70, 96, 48)
RAIL_CO = "FLAP"      # the railway's look-alike name (michi 2026-12-18: every company name a parody)
INTER_B = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"


def W(u, v, z):
    return np.array([O[0] + u * T[0] + v * N[0], O[1] + u * T[1] + v * N[1], z], float)


def Wn(a, b, c=0.0):
    return np.array([a * T[0] + b * N[0], a * T[1] + b * N[1], c], float)


def frame(P):
    d = np.asarray(P)[..., :2] - O
    return d @ T, d @ N


def track_v(k, u):
    P = np.array(TRACKS[k])
    return np.interp(u, P[:, 0], P[:, 1])


# ------------------------------------------------------------------ mesh
class Mesh:
    """Triangles in level coordinates by material, with vertex colours and world-scale uvs."""

    def __init__(self):
        self.parts = {}

    def tri(self, mat, P, n, col, uv=None, tile=2.0):
        P = np.asarray(P, float)
        nn = np.cross(P[1] - P[0], P[2] - P[0])
        if np.linalg.norm(nn) < 1e-9:
            return
        n = np.asarray(n, float)
        if np.dot(nn, n) < 0:
            P = P[[0, 2, 1]]
            if uv is not None:
                uv = np.asarray(uv)[[0, 2, 1]]
        n = n / np.linalg.norm(n)
        if uv is None:
            if abs(n[2]) > 0.7:
                uv = P[:, :2] / tile
            else:
                h = np.cross([0, 0, 1.0], n)
                h /= max(np.linalg.norm(h), 1e-9)
                uv = np.c_[P @ h, P[:, 2]] / tile
        d = self.parts.setdefault(mat, ([], [], [], []))
        d[0].append(P); d[1].append(np.repeat(n[None], 3, 0)); d[2].append(np.asarray(uv, float))
        d[3].append(np.repeat(np.asarray([*col, 255], float)[None] / 255.0, 3, 0))

    def quad(self, mat, P, n, col, uv=None, tile=2.0):
        uv = None if uv is None else np.asarray(uv)
        self.tri(mat, [P[0], P[1], P[2]], n, col, None if uv is None else uv[[0, 1, 2]], tile)
        self.tri(mat, [P[0], P[2], P[3]], n, col, None if uv is None else uv[[0, 2, 3]], tile)

    def vwall(self, mat, a, b, z0a, z1a, out, col, z0b=None, z1b=None, tile=2.0, uv=None):
        """A vertical quad between frame points a and b, from z0 to z1 (per end), facing the frame direction out."""
        z0b = z0a if z0b is None else z0b
        z1b = z1a if z1b is None else z1b
        self.quad(mat, [W(*a, z0a), W(*b, z0b), W(*b, z1b), W(*a, z1a)], Wn(*out), col, uv, tile)

    def box(self, mat, u0, u1, v0, v1, z0, z1, col, tile=2.0, skip=(), cols=None):
        c = lambda k: (cols or {}).get(k, col)
        if "+v" not in skip:
            self.vwall(mat, (u0, v1), (u1, v1), z0, z1, (0, 1), c("+v"), tile=tile)
        if "-v" not in skip:
            self.vwall(mat, (u0, v0), (u1, v0), z0, z1, (0, -1), c("-v"), tile=tile)
        if "+u" not in skip:
            self.vwall(mat, (u1, v0), (u1, v1), z0, z1, (1, 0), c("+u"), tile=tile)
        if "-u" not in skip:
            self.vwall(mat, (u0, v0), (u0, v1), z0, z1, (-1, 0), c("-u"), tile=tile)
        for z, s, k in ((z1, 1, "+z"), (z0, -1, "-z")):
            if k not in skip:
                self.quad(mat, [W(u0, v0, z), W(u1, v0, z), W(u1, v1, z), W(u0, v1, z)], (0, 0, s), c(k), tile=tile)

    def bar(self, mat, a, b, w, h, col):
        """A bar of section w x h between world points a and b."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        d = b - a
        L = np.linalg.norm(d)
        if L < 1e-6:
            return
        d /= L
        up = np.array([0, 0, 1.0]) if abs(d[2]) < 0.9 else Wn(1, 0)
        e1 = np.cross(up, d); e1 /= np.linalg.norm(e1)
        e2 = np.cross(d, e1)
        c = [e1 * w / 2 + e2 * h / 2, -e1 * w / 2 + e2 * h / 2, -e1 * w / 2 - e2 * h / 2, e1 * w / 2 - e2 * h / 2]
        for i in range(4):
            j = (i + 1) % 4
            self.quad(mat, [a + c[i], b + c[i], b + c[j], a + c[j]], (c[i] + c[j]), col, tile=1.0)
        self.quad(mat, [b + c[0], b + c[1], b + c[2], b + c[3]], d, col, tile=1.0)
        self.quad(mat, [a + c[0], a + c[1], a + c[2], a + c[3]], -d, col, tile=1.0)

    def flat(self, mat, poly, z, up, col, tile=2.0, zf=None):
        """A flat (or, with zf(x, y), draped) polygon of frame coordinates."""
        for t in triangles(poly):
            P = [W(*p, z if zf is None else zf(*p)) for p in t]
            self.tri(mat, P, (0, 0, 1 if up else -1), col, tile=tile)

    def sign(self, mat, cu, cv, z0, w, h, out, A, cell, col=(255, 255, 255)):
        """An atlas picture on a vertical quad centred at (cu, cv) facing the frame direction out; its right edge on
        the viewer's right (seen from outside the viewer looks along -out: right = out turned +90 deg)."""
        o = np.array(out, float)
        r = np.array([-o[1], o[0]])
        c = np.array([cu, cv])
        a, b = c - r * w / 2, c + r * w / 2
        u0, v0, u1, v1 = A.cells[cell]
        e = 1.5 / A.S
        uv = [(u0 + e, v0 + e), (u1 - e, v0 + e), (u1 - e, v1 - e), (u0 + e, v1 - e)]
        self.vwall(mat, tuple(a), tuple(b), z0, z0 + h, out, col, uv=uv)

    def builder(self):
        mb = bng.MeshBuilder()
        for mat, (P, Nn, UV, C) in self.parts.items():
            mb.add(mat, np.concatenate(P).reshape(-1, 3), uvs=np.concatenate(UV).reshape(-1, 2),
                   normals=np.concatenate(Nn).reshape(-1, 3), colors=np.concatenate(C).reshape(-1, 4))
        return mb


def triangles(poly):
    """Triangles (lists of 3 frame points) of a shapely polygon (constrained Delaunay)."""
    out = []
    geoms = getattr(poly, "geoms", [poly])
    for g in geoms:
        if g.is_empty or g.area < 1e-4:
            continue
        for t in shapely.constrained_delaunay_triangles(g).geoms:
            out.append(list(t.exterior.coords)[:3])
    return out


def _ring_edges(poly):
    for g in getattr(poly, "geoms", [poly]):
        for ring in [g.exterior, *g.interiors]:
            P = np.asarray(ring.coords)
            ccw = ring.is_ccw
            hole = ring is not g.exterior
            for a, b in zip(P[:-1], P[1:]):
                e = b - a
                L = np.hypot(*e)
                if L < 1e-6:
                    continue
                left = np.array([-e[1], e[0]]) / L          # interior side of a ccw exterior
                out = -left if (ccw != hole) else left
                yield a, b, out, L


# ------------------------------------------------------------------ terrain
class Terrain:
    def __init__(self, zi, lv):
        blk = None
        for l in zi.read(f"{lv}/main/MissionGroup/level_objects/terrain/items.level.json").decode("utf-8").splitlines():
            if l.strip():
                o = json.loads(l)
                if o.get("class") == "TerrainBlock":
                    blk = o
        self.x0, self.y0, self.z0 = blk["position"]
        self.maxh = float(blk["maxHeight"])
        self.sq = float(blk.get("squareSize", 1))
        self.name = f"{lv}/{blk.get('terrainFile', '').lstrip('/').split('/')[-1] or 'theTerrain.ter'}"
        if self.name not in zi.NameToInfo:
            self.name = f"{lv}/theTerrain.ter"
        self.data = bytearray(zi.read(self.name))
        import struct
        self.n = n = struct.unpack("<I", self.data[1:5])[0]
        self.q = np.frombuffer(self.data, "<u2", n * n, 5).reshape(n, n)
        self.lay = np.frombuffer(self.data, np.uint8, n * n, 5 + 2 * n * n).reshape(n, n)
        o = 5 + 3 * n * n
        self.names = []
        for _ in range(struct.unpack("<I", self.data[o:o + 4])[0]):
            k = self.data[o + 4]
            self.names.append(self.data[o + 5:o + 5 + k].decode("utf-8"))
            o += 1 + k
        self.orig = None

    def window(self, bounds):
        """(rows, cols, X, Y, H) of the vertices in the world box bounds."""
        x0, y0, x1, y1 = bounds
        c0, c1 = int((x0 - self.x0) / self.sq) - 1, int((x1 - self.x0) / self.sq) + 2
        r0, r1 = int((y0 - self.y0) / self.sq) - 1, int((y1 - self.y0) / self.sq) + 2
        C, R = np.meshgrid(np.arange(c0, c1), np.arange(r0, r1))
        X, Y = self.x0 + C * self.sq, self.y0 + R * self.sq
        H = self.q[r0:r1, c0:c1].astype(np.float64) / 65535.0 * self.maxh + self.z0
        return slice(r0, r1), slice(c0, c1), X, Y, H

    def height(self, x, y):
        """Bilinear height of the ORIGINAL terrain (before this step)."""
        fx, fy = (x - self.x0) / self.sq, (y - self.y0) / self.sq
        c, r = int(fx), int(fy)
        a, b = fx - c, fy - r
        h = self.orig_q(r, c)
        return float((h[0, 0] * (1 - a) + h[0, 1] * a) * (1 - b) + (h[1, 0] * (1 - a) + h[1, 1] * a) * b)

    def orig_q(self, r, c):
        return self.orig[r - self.or0:r - self.or0 + 2, c - self.oc0:c - self.oc0 + 2]

    def keep_original(self, bounds):
        rs, cs, _, _, H = self.window(bounds)
        self.or0, self.oc0, self.orig = rs.start, cs.start, H.copy()

    def set(self, rs, cs, H, mask, layer=None):
        q = np.clip(np.round((H - self.z0) / self.maxh * 65535.0), 0, 65535).astype("<u2")
        sub = self.q[rs, cs]
        sub[mask] = q[mask]
        if layer is not None:
            sl = self.lay[rs, cs]
            sl[mask] = layer


# ------------------------------------------------------------------ textures
def textures():
    rng = np.random.default_rng(7)
    files = {}
    # plain light grey with a little grain, for paint, metal and lights (vertex coloured)
    g = (226 + rng.normal(0, 4, (256, 256))).clip(0, 255).astype(np.uint8)
    files["t_stz_white.png"] = Image.fromarray(np.dstack([g, g, g]), "RGB")
    # glass ribbon: mullions every 1.2 m (one tile = 1.2 x 1.6 m), reflections
    w, h = 384, 512
    gl = Image.new("RGB", (w, h), (58, 72, 84))
    d = ImageDraw.Draw(gl)
    for y in range(h):
        k = int(18 * math.sin(y / h * 3.0) + 10)
        d.line([(0, y), (w, y)], fill=(58 + k, 72 + k, 84 + k))
    d.rectangle([0, 0, w - 1, h - 1], outline=(200, 200, 196), width=14)
    d.line([(0, h * 0.72), (w, h * 0.72)], fill=(200, 200, 196), width=10)
    files["t_stz_glass.png"] = gl
    # hedge leaves
    lv = rng.normal(0, 1, (256, 256))
    im = Image.fromarray(((lv - lv.min()) / (lv.max() - lv.min()) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2))
    a = np.asarray(im, float) / 255
    leaf = np.dstack([90 + 80 * a, 120 + 90 * a, 60 + 50 * a]).clip(0, 255).astype(np.uint8)
    files["t_stz_leaf.png"] = Image.fromarray(leaf, "RGB")
    # atlas: station board, FLP sign, posters, light panel, timetable
    A = dr.Atlas(2048)
    board = Image.new("RGB", (1024, 230), SBB_BLUE)
    bd = ImageDraw.Draw(board)
    bd.rectangle([0, 0, 1023, 229], outline=(236, 236, 236), width=8)
    dr._ctext(bd, (0, 0, 1024, 230), "Ponte Tresa", dr._font(INTER_B, 128), (245, 245, 245))
    A.put("board", board)
    flp = Image.new("RGB", (512, 256), RED)
    fd = ImageDraw.Draw(flp)
    dr._ctext(fd, (0, 0, 512, 256), RAIL_CO, dr._font(INTER_B, 150), (250, 250, 250))
    A.put("flp", flp)
    tt = Image.new("RGB", (360, 512), (250, 220, 40))
    td = ImageDraw.Draw(tt)
    td.rectangle([0, 0, 359, 80], fill=(30, 30, 30))
    dr._ctext(td, (0, 0, 360, 80), "Partenze", dr._font(INTER_B, 48), (250, 220, 40))
    f = dr._font(INTER_B, 26)
    for i in range(12):
        y = 100 + i * 34
        td.text((20, y), "%02d:%02d" % (5 + i, (i * 15) % 60), font=f, fill=(20, 20, 20))
        td.text((140, y), "Lugano", font=f, fill=(20, 20, 20))
    A.put("orario", tt)
    for k, (bg, fg, txt) in enumerate((((40, 140, 200), (255, 255, 255), "Malcantone"), ((228, 60, 40), (255, 255, 255), "Festa"),
                                       ((245, 245, 240), (30, 30, 30), "Lago"))):
        p = Image.new("RGB", (300, 420), bg)
        pd = ImageDraw.Draw(p)
        pd.ellipse([60, 80, 240, 260], fill=tuple(min(255, c + 40) for c in bg))
        dr._ctext(pd, (0, 290, 300, 380), txt, dr._font(INTER_B, 52), fg)
        A.put("poster%d" % k, p)
    lamp = Image.new("RGB", (256, 64), (255, 250, 236))
    A.put("lamp", lamp)
    files["t_stz_atlas.png"] = A.im.convert("RGB")
    return files, A


def materials(rel):
    L = f"/levels/{LEVEL_NAME}/{rel}"
    ITA = "/levels/italy/art/shapes/buildings"
    conc = dict(normal_map=f"{ITA}/t_concrete_damaged_nm.normal.png", roughness_map=f"{ITA}/t_concrete_damaged_r.data.png",
                ao_map=f"{ITA}/t_concrete_damaged_ao.data.png")
    return [
        bng.material("mp_stz_concrete", color_map=f"{ITA}/t_concrete_damaged_b.color.png", vert_color=True,
                     ground_type="ASPHALT", **conc),
        bng.material("mp_stz_paint", color_map=f"{L}/t_stz_white.png", roughness=0.6, vert_color=True, ground_type="ASPHALT"),
        bng.material("mp_stz_metal", color_map=f"{L}/t_stz_white.png", roughness=0.45, metallic=0.6, vert_color=True,
                     ground_type="METAL"),
        bng.material("mp_stz_glass", color_map=f"{L}/t_stz_glass.png", roughness=0.08, metallic=0.5, ground_type="METAL"),
        bng.material("mp_stz_atlas", color_map=f"{L}/t_stz_atlas.png", roughness=0.5, ground_type="METAL"),
        bng.material("mp_stz_light", color_map=f"{L}/t_stz_atlas.png", roughness=0.3, ground_type="METAL",
                     detail={"emissiveFactor": [1.0, 0.97, 0.9]}),
        bng.material("mp_stz_leaf", color_map=f"{L}/t_stz_leaf.png", roughness=0.9, vert_color=True, ground_type="GRASS"),
    ]


# ------------------------------------------------------------------ the station
class Station:
    def __init__(self, ter, A, rail_start, rail_top):
        self.t, self.A = ter, A
        self.m, self.d = Mesh(), Mesh()               # with collision / decor
        self.rail_start, self.rail_top = rail_start, rail_top
        self.deck = shapely.Polygon(DECK)
        self.pit = shapely.Polygon(PIT)
        nw = shapely.LineString([(12.0, -1.7), (55.0, -1.7)])
        sw = shapely.LineString(WALL_SW)
        # the bands behind the walls (outside the pit): left of the NW wall's direction is -v... take the side away
        self.band_carve = shapely.union_all([l.buffer(BEHIND + WALL_T, cap_style="flat") for l in (nw, sw)]).difference(self.pit)
        self.band_cover = shapely.union_all([l.buffer(COVER, cap_style="flat") for l in (nw, sw)]).difference(self.pit)
        self.slab = shapely.union_all([self.deck, self.pit, self.band_cover]).buffer(0.01).buffer(-0.01)
        self.slab = shapely.Polygon(self.slab.exterior) if self.slab.geom_type == "Polygon" else max(self.slab.geoms, key=lambda g: g.area)

    def top(self, u, v):
        x, y, _ = W(u, v, 0)
        return max(self.t.height(x, y) + TOP_OVER, TOP_MIN)

    # -------------------------------------------------- terrain
    def carve(self, stats):
        b = shapely.affinity.affine_transform(self.slab.buffer(6), [T[0], N[0], T[1], N[1], O[0], O[1]]).bounds
        rs, cs, X, Y, H = self.t.window(b)
        u, v = frame(np.stack([X, Y], -1))
        inpit = shapely.contains_xy(self.pit.buffer(0.3), u, v)
        behind = shapely.contains_xy(self.band_carve, u, v)
        mask = inpit | (behind & (H > FLOOR_TER + 1.0))
        H2 = H.copy()
        H2[mask] = np.minimum(H[mask], FLOOR_TER)
        # the lane in front of the building: the old ground smears up to 278-280 m there
        lane = (u > BLD[0] - 2) & (u < BLD[1] + 3) & (v > BLD[3]) & (v < BLD[3] + 3.4)
        lim = 275.75 + np.maximum(0.0, v - (BLD[3] + 1.0)) * 1.6
        low = lane & (H2 > lim + 0.05)
        H2[low] = lim[low]
        stats["terrain_carved"] = int(mask.sum())
        stats["terrain_lane_lowered"] = int(low.sum())
        lay = self.t.names.index("Concrete") if "Concrete" in self.t.names else None
        self.t.set(rs, cs, H2, mask | low, lay)
        return mask | low

    # -------------------------------------------------- floor, walls, tracks
    def floor(self):
        self.m.flat("mp_ballast", self.pit, FLOOR, True, (255, 255, 255), tile=2.0)

    def walls(self):
        m = self.m
        # long side: stone retaining wall (the map's own gneiss), 0.4 m thick
        a, b = WALL_NW
        m.vwall("mp_wall_stone", a, b, FLOOR - 0.1, SOF, (0, 1), (255, 255, 255), tile=3.0)
        m.vwall("mp_wall_stone", (a[0], a[1] - WALL_T), (b[0], b[1] - WALL_T), FLOOR - 0.1, SOF, (0, -1), (255, 255, 255), tile=3.0)
        m.vwall("mp_stz_concrete", (a[0], a[1] - WALL_T), a, FLOOR - 0.1, SOF, (-1, 0), CONC)
        P = np.array(WALL_SW)
        for a, b in zip(P[:-1], P[1:]):
            e = (b - a) / np.linalg.norm(b - a)
            inside = np.array([-e[1], e[0]])            # walking SW round the pit: the pit is on the left
            if not self.pit.buffer(0.05).contains(shapely.Point(*(0.5 * (a + b) + inside * 0.3))):
                inside = -inside
            m.vwall("mp_stz_concrete", tuple(a), tuple(b), FLOOR - 0.1, SOF, tuple(inside), CONC_DARK, tile=2.0)

    def tracks(self, stats):
        m = self.m
        ends = []
        for k, line in enumerate(TRACKS):
            u0, u1 = self.rail_start[k], line[-1][0]
            rt = self.rail_top[k]
            us = np.arange(u0, u1 + 1e-6, 2.0)
            if us[-1] < u1:
                us = np.r_[us, u1]
            vs = track_v(k, us)
            # ballast bed: a trapezoid along the track
            for i in range(len(us) - 1):
                for s in (-1, 1):
                    a0, b0 = (us[i], vs[i] + s * 1.3), (us[i + 1], vs[i + 1] + s * 1.3)
                    a1, b1 = (us[i], vs[i] + s * 1.8), (us[i + 1], vs[i + 1] + s * 1.8)
                    m.quad("mp_ballast", [W(*a0, rt - 0.30), W(*b0, rt - 0.30), W(*b1, FLOOR), W(*a1, FLOOR)],
                           Wn(0, s, 1.0), (255, 255, 255))
                m.quad("mp_ballast", [W(us[i], vs[i] - 1.3, rt - 0.30), W(us[i + 1], vs[i + 1] - 1.3, rt - 0.30),
                                      W(us[i + 1], vs[i + 1] + 1.3, rt - 0.30), W(us[i], vs[i] + 1.3, rt - 0.30)],
                       (0, 0, 1), (255, 255, 255))
            # sleepers
            for su in np.arange(u0 + 0.3, u1 - 0.2, 0.65):
                sv = float(track_v(k, su))
                dv = float(track_v(k, su + 0.5) - track_v(k, su - 0.5))
                self._box_along(m, "mp_sleeper", su, sv, dv, 0.24, 1.8, rt - 0.30, rt - 0.15, (255, 255, 255))
            # rails
            for s in (-GAUGE, GAUGE):
                for i in range(len(us) - 1):
                    a, b = W(us[i], vs[i] + s, rt - 0.08), W(us[i + 1], vs[i + 1] + s, rt - 0.08)
                    m.bar("mp_rail_steel", a + [0, 0, -0.035], b + [0, 0, -0.035], 0.07, 0.09, (255, 255, 255))
                    m.bar("mp_rail_head", a + [0, 0, 0.04], b + [0, 0, 0.04], 0.065, 0.04, (255, 255, 255))
            # buffer stop: two posts and a red and white beam
            ve = float(track_v(k, u1))
            for s in (-GAUGE, GAUGE):
                m.bar("mp_stz_metal", W(u1 + 0.2, ve + s, rt), W(u1 + 0.2, ve + s, rt + 0.85), 0.12, 0.12, (60, 60, 62))
                m.bar("mp_stz_metal", W(u1 + 0.2, ve + s, rt + 0.55), W(u1 + 1.2, ve + s, rt - 0.05), 0.10, 0.10, (60, 60, 62))
            m.box("mp_stz_metal", u1 - 0.05, u1 + 0.25, ve - 0.95, ve + 0.95, rt + 0.45, rt + 0.85, WHITE,
                  cols={"-u": RED})
            self.d.box("mp_stz_paint", u1 - 0.06, u1 - 0.05, ve - 0.45, ve + 0.45, rt + 0.5, rt + 0.8, RED, skip=("+u",))
            ends.append(u1)
            stats[f"track{k + 1}"] = [round(u0, 2), round(u1, 2), round(rt, 3)]
            # contact wire under the soffit
            P = [W(x, float(track_v(k, x)), SOF - 0.45) for x in np.arange(u0, u1 - 1.5, 4.0)]
            for a, b in zip(P[:-1], P[1:]):
                self.d.bar("mp_stz_metal", a, b, 0.014, 0.014, (90, 70, 50))
            for x in np.arange(u0 + 2, u1 - 1.5, 8.0):
                vv = float(track_v(k, x))
                self.d.bar("mp_stz_metal", W(x, vv, SOF - 0.45), W(x, vv, SOF), 0.03, 0.03, GALV)
        return ends

    @staticmethod
    def _box_along(m, mat, cu, cv, dv, lu, lv, z0, z1, col):
        """A box centred at (cu, cv), lu along the track and lv across it, square to a track whose v changes dv per m."""
        a = math.atan(dv)
        tu, tv = math.cos(a), math.sin(a)
        nu, nv = -tv, tu
        C = [(cu + su * lu / 2 * tu + sv * lv / 2 * nu, cv + su * lu / 2 * tv + sv * lv / 2 * nv)
             for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for i in range(4):
            j = (i + 1) % 4
            mid = ((C[i][0] + C[j][0]) / 2 - cu, (C[i][1] + C[j][1]) / 2 - cv)
            m.vwall(mat, C[i], C[j], z0, z1, mid, col)
        m.quad(mat, [W(*c, z1) for c in C], (0, 0, 1), col)

    # -------------------------------------------------- platforms
    def platforms(self, stats):
        us = np.r_[np.linspace(-2.0, 48.0, 51), 48.9]

        def strip(k0, k1, ua, ub):
            uu = us[(us >= ua) & (us <= ub)]
            lo = [(x, float(track_v(k0, x)) + EDGE) for x in uu]
            hi = [(x, float(track_v(k1, x)) - EDGE) for x in uu[::-1]]
            return shapely.Polygon(lo + hi)

        pa = strip(1, 2, 5.0, 48.9)
        pb = strip(2, 3, 2.0, 48.9)
        side = shapely.Polygon([(x, float(track_v(3, x)) + EDGE) for x in us[(us >= -1.5) & (us <= 48.9)]] +
                               [(48.9, BLD[2]), (BLD[1], BLD[2]), (BLD[0], BLD[2]), (BLD[0] - 0.01, 19.6),
                                (-1.5, 19.6)])
        head = shapely.Polygon([(48.9, float(track_v(1, 48.9)) + EDGE), (55.0, float(track_v(1, 55)) + EDGE), (55.0, 8.4),
                                (53.1, 11.3), (45.7, 19.6), (44.0, 19.6), (44.0, BLD[2]), (48.9, BLD[2])])
        U = shapely.union_all([shapely.make_valid(g) for g in (pa, pb, side, head)]).buffer(0.02).buffer(-0.02)
        U = U.intersection(self.pit.buffer(0.05))
        self.U = U
        stats["platform_m2"] = round(U.area, 1)
        m = self.m
        m.flat("mp_hard_asphalt", U, PLAT, True, (255, 255, 255), tile=4.0)
        lines = [shapely.LineString([(x, float(track_v(k, x))) for x in us]) for k in range(4)]
        nl = 0
        for a, b, out, L in _ring_edges(U):
            m.vwall("mp_stz_concrete", tuple(a), tuple(b), FLOOR - 0.05, PLAT, tuple(out), CONC)
            mid = shapely.Point(*(0.5 * (a + b)))
            if min(l.distance(mid) for l in lines) < EDGE + 0.2 and L > 0.3:
                # light kerb stone and the white safety line 0.8 m back
                inw = -np.asarray(out)
                for off, w, col in ((0.0, 0.30, (214, 212, 204)), (0.80, 0.10, WHITE)):
                    p = [a + inw * off, b + inw * off, b + inw * (off + w), a + inw * (off + w)]
                    self.d.quad("mp_stz_paint", [W(*q, PLAT + 0.006) for q in p], (0, 0, 1), col, tile=1.0)
                nl += 1
        stats["platform_edges_lined"] = nl
        # steps down to the lane at the station's lane corner
        for i in range(3):
            z = PLAT - 0.2 * (i + 1)
            m.box("mp_stz_concrete", 3.0, 9.0, 19.6 + 0.3 * i, 19.6 + 0.3 * (i + 1), FLOOR - 0.3, z + 0.0, CONC, skip=("-v",))

    # -------------------------------------------------- columns, lights, boards, benches
    def furniture(self, stats):
        m, d, A = self.m, self.d, self.A
        cols = []
        for x in np.arange(13.0, 47.0, 8.0):
            v12 = (track_v(0, x) + track_v(1, x)) / 2
            cols.append((x, float(v12), FLOOR))
            for k0, k1 in ((1, 2), (2, 3)):
                vc = (track_v(k0, x) + track_v(k1, x)) / 2
                cols.append((x, float(vc), PLAT))
        for x, v, z0 in cols:
            m.box("mp_stz_concrete", x - 0.22, x + 0.22, v - 0.22, v + 0.22, z0 - 0.05, SOF + 0.02, CONC, skip=("-z", "+z"))
        stats["columns"] = len(cols)
        # soffit lights over the platforms and the tracks' middles
        nl = 0
        for x in np.arange(7.0, 48.0, 5.0):
            for k0, k1 in ((1, 2), (2, 3), (3, None)):
                vc = (track_v(k0, x) + track_v(k1, x)) / 2 if k1 is not None else track_v(3, x) + EDGE + 0.8
                if not self.pit.contains(shapely.Point(x, vc)):
                    continue
                d.quad("mp_stz_light", [W(x - 0.6, vc - 0.12, SOF - 0.02), W(x + 0.6, vc - 0.12, SOF - 0.02),
                                        W(x + 0.6, vc + 0.12, SOF - 0.02), W(x - 0.6, vc + 0.12, SOF - 0.02)], (0, 0, -1),
                       (255, 255, 255), uv=self._cell_uv("lamp"))
                nl += 1
        stats["soffit_lights"] = nl
        # station boards hanging from the soffit over the platforms, readable from both tracks
        nb = 0
        for x in (12.0, 28.0, 42.0):
            for k0, k1 in ((1, 2), (2, 3)):
                vc = float((track_v(k0, x) + track_v(k1, x)) / 2)
                for out in ((0, 1), (0, -1)):
                    d.sign("mp_stz_atlas", x, vc + out[1] * 0.02, 278.5, 2.2, 0.5, out, A, "board")
                d.bar("mp_stz_metal", W(x - 0.8, vc, 279.0), W(x - 0.8, vc, SOF), 0.03, 0.03, GALV)
                d.bar("mp_stz_metal", W(x + 0.8, vc, 279.0), W(x + 0.8, vc, SOF), 0.03, 0.03, GALV)
                nb += 1
        vs = float(track_v(3, 30.0) + EDGE + 1.0)
        for x in (20.0, 36.0):
            d.sign("mp_stz_atlas", x, BLD[2] - 0.02, 278.3, 2.2, 0.5, (0, -1), A, "board")
            nb += 1
        stats["boards"] = nb
        # white concrete benches (photo) on the islands and the side platform
        nbn = 0
        for x in (16.0, 24.0, 32.0, 40.0):
            for k0, k1 in ((1, 2), (2, 3)):
                vc = float((track_v(k0, x) + track_v(k1, x)) / 2)
                m.box("mp_stz_concrete", x - 0.9, x + 0.9, vc - 0.25, vc + 0.25, PLAT, PLAT + 0.45, (232, 230, 224))
                nbn += 1
        for x in (18.0, 26.0, 34.0, 42.0):
            m.box("mp_stz_concrete", x - 0.9, x + 0.9, BLD[2] - 0.6, BLD[2] - 0.1, PLAT, PLAT + 0.45, (232, 230, 224))
            nbn += 1
        stats["benches"] = nbn
        # bins beside some benches
        for x in (17.5, 33.5):
            for k0, k1 in ((1, 2), (2, 3)):
                vc = float((track_v(k0, x) + track_v(k1, x)) / 2)
                m.box("mp_stz_metal", x + 0.2, x + 0.6, vc - 0.2, vc + 0.2, PLAT, PLAT + 0.8, (70, 74, 70))

    def _cell_uv(self, cell):
        u0, v0, u1, v1 = self.A.cells[cell]
        e = 1.5 / self.A.S
        return [(u0 + e, v0 + e), (u1 - e, v0 + e), (u1 - e, v1 - e), (u0 + e, v1 - e)]

    # -------------------------------------------------- the deck
    def deck_slab(self, stats):
        m, d = self.m, self.d
        S = self.slab
        stats["deck_m2"] = round(S.area, 1)
        m.flat("mp_stz_concrete", S, SOF, False, SOFFIT, tile=3.0)
        # draped top: the slab cut into 1.5 m cells so every vertex takes the old ground's height
        x0, y0, x1, y1 = S.bounds
        cells = []
        for a in np.arange(math.floor(x0), x1, 1.5):
            for b in np.arange(math.floor(y0), y1, 1.5):
                c = shapely.box(a, b, a + 1.5, b + 1.5).intersection(S)
                if not c.is_empty and c.area > 1e-3:
                    cells.append(c)
        for c in cells:
            m.flat("mp_hard_asphalt", c, 0, True, (255, 255, 255), tile=4.0, zf=self.top)
        # fascia, densified so it meets the draped top
        for a, b, out, L in _ring_edges(S):
            n = max(1, int(math.ceil(L / 1.5)))
            for i in range(n):
                p, q = a + (b - a) * i / n, a + (b - a) * (i + 1) / n
                m.vwall("mp_stz_concrete", tuple(p), tuple(q), SOF, self.top(*p), tuple(out), CONC, z1b=self.top(*q))
        # yellow stalls: diagonal rows along the long sides
        nst = 0
        for u0 in np.arange(16.0, 54.0, 2.6):
            for v0, v1 in ((-1.0, 3.6), (18.6, 14.0)):
                if not S.buffer(-0.3).contains(shapely.LineString([(u0, v0), (u0 - 2.6, v1)])):
                    continue
                self._line_on_top(d, (u0, v0), (u0 - 2.6, v1), YELLOW)
                nst += 1
        for v in (3.8, 13.8):
            self._line_on_top(d, (14.0, v), (52.5, v), YELLOW)
        stats["stall_lines"] = nst
        # planter with a hedge along the lane edge, railing along the open edges over the tracks and the lane
        P = [(0.5, 18.35), (44.5, 18.95)]
        for i in range(22):
            a = (P[0][0] + (P[1][0] - P[0][0]) * i / 22, P[0][1] + (P[1][1] - P[0][1]) * i / 22)
            b = (P[0][0] + (P[1][0] - P[0][0]) * (i + 1) / 22, P[0][1] + (P[1][1] - P[0][1]) * (i + 1) / 22)
            z = self.top(*a)
            for s, col in ((-0.35, CONC), (0.35, CONC)):
                m.vwall("mp_stz_concrete", (a[0], a[1] + s), (b[0], b[1] + s), z, z + 0.45, (0, np.sign(s)), col)
            m.quad("mp_stz_leaf", [W(a[0], a[1] - 0.35, z + 0.45), W(b[0], b[1] - 0.35, z + 0.45),
                                   W(b[0], b[1] + 0.35, z + 0.45), W(a[0], a[1] + 0.35, z + 0.45)], (0, 0, 1), HEDGE)
            for s in (-0.3, 0.3):
                d.vwall("mp_stz_leaf", (a[0], a[1] + s), (b[0], b[1] + s), z + 0.45, z + 1.25, (0, np.sign(s)), HEDGE, tile=1.0)
            d.quad("mp_stz_leaf", [W(a[0], a[1] - 0.3, z + 1.25), W(b[0], b[1] - 0.3, z + 1.25),
                                   W(b[0], b[1] + 0.3, z + 1.25), W(a[0], a[1] + 0.3, z + 1.25)], (0, 0, 1), HEDGE, tile=1.0)
        open_edge = [(9.1, -2.6), (9.1, 3.0), (-4.8, 18.0)]
        self.railing(open_edge)
        tz = [self.top(*p) for p in shapely.get_coordinates(S)]
        stats["deck_top_range"] = [round(min(tz), 2), round(max(tz), 2)]

    def _line_on_top(self, d, a, b, col, w=0.12):
        a, b = np.array(a, float), np.array(b, float)
        e = b - a
        L = np.hypot(*e)
        nrm = np.array([-e[1], e[0]]) / L * w / 2
        n = max(1, int(math.ceil(L / 1.0)))
        for i in range(n):
            p, q = a + e * i / n, a + e * (i + 1) / n
            zp, zq = self.top(*p) + 0.012, self.top(*q) + 0.012
            d.quad("mp_stz_paint", [W(*(p - nrm), zp), W(*(q - nrm), zq), W(*(q + nrm), zq), W(*(p + nrm), zp)],
                   (0, 0, 1), col, tile=1.0)

    def railing(self, pts, inset=0.25):
        m = self.m
        line = shapely.LineString(pts)
        cen = np.array(self.slab.centroid.coords[0])
        L = line.length
        for s in np.arange(0.0, L + 1e-6, 1.6):
            p = np.array(line.interpolate(min(s, L)).coords[0])
            q = np.array(line.interpolate(min(s + 1.6, L)).coords[0])
            ip = p + (cen - p) / np.linalg.norm(cen - p) * inset
            iq = q + (cen - q) / np.linalg.norm(cen - q) * inset
            zp = self.top(*ip)
            m.bar("mp_stz_metal", W(*ip, zp), W(*ip, zp + 1.1), 0.05, 0.05, GALV)
            if s + 1e-6 < L:
                zq = self.top(*iq)
                for h in (1.1, 0.55, 0.12):
                    m.bar("mp_stz_metal", W(*ip, zp + h), W(*iq, zq + h), 0.05, 0.04, GALV)

    # -------------------------------------------------- the building and the stair
    def building(self, stats):
        m, d, A = self.m, self.d, self.A
        u0, u1, v0, v1 = BLD
        z0 = FLOOR - 0.1
        m.box("mp_stz_concrete", u0, u1, v0, v1, z0, SOF, PLASTER, skip=("-z",), tile=2.0)
        # cornice over the lane front, plinth
        m.box("mp_stz_concrete", u0 - 0.2, u1 + 0.2, v1, v1 + 0.45, 279.15, 279.55, PLASTER_LIGHT)
        m.box("mp_stz_concrete", u0, u1, v1, v1 + 0.06, z0, 276.1, (150, 132, 112), skip=("-v",))
        # ribbon windows with roller blind boxes, a glazed door, posters (lane side); windows and doors (platform side)
        nw = 0
        for a, b in ((15.0, 27.6), (31.2, 43.0)):
            n = int(round((b - a) / 1.2))
            for i in range(n):
                x0, x1 = a + i * (b - a) / n, a + (i + 1) * (b - a) / n
                d.vwall("mp_stz_glass", (x0, v1 + 0.03), (x1, v1 + 0.03), 276.9, 278.5, (0, 1), (255, 255, 255),
                        uv=[(0, 0), (1, 0), (1, 1), (0, 1)])
                nw += 1
            m.box("mp_stz_metal", a, b, v1, v1 + 0.18, 278.55, 278.8, (226, 224, 218), skip=("-v",))
        d.vwall("mp_stz_glass", (28.2, v1 + 0.03), (30.6, v1 + 0.03), 276.0, 278.5, (0, 1), (255, 255, 255),
                uv=[(0, 0), (2, 0), (2, 1.4), (0, 1.4)])
        d.sign("mp_stz_atlas", 27.85, v1 + 0.05, 276.6, 0.55, 0.78, (0, 1), A, "poster0")
        d.sign("mp_stz_atlas", 30.95, v1 + 0.05, 276.6, 0.55, 0.78, (0, 1), A, "poster1")
        for a, b in ((15.5, 22.7), (24.2, 35.0), (37.4, 43.2)):
            n = int(round((b - a) / 1.2))
            for i in range(n):
                x0, x1 = a + i * (b - a) / n, a + (i + 1) * (b - a) / n
                d.vwall("mp_stz_glass", (x0, v0 - 0.03), (x1, v0 - 0.03), 277.1, 278.6, (0, -1), (255, 255, 255),
                        uv=[(0, 0), (1, 0), (1, 1), (0, 1)])
                nw += 1
        for x in (23.45, 36.2):
            d.vwall("mp_stz_glass", (x - 0.7, v0 - 0.03), (x + 0.7, v0 - 0.03), PLAT, 278.6, (0, -1), (255, 255, 255),
                    uv=[(0, 0), (1.2, 0), (1.2, 1.4), (0, 1.4)])
        d.sign("mp_stz_atlas", 21.0, v0 - 0.05, 276.9, 0.9, 1.28, (0, -1), A, "orario")
        d.sign("mp_stz_atlas", 39.0, v0 - 0.05, 276.9, 0.55, 0.78, (0, -1), A, "poster2")
        stats["building_windows"] = nw
        # stair tower at the lane corner, its FLP sign facing the square
        s0, s1, w0, w1 = STAIR
        m.box("mp_stz_concrete", s0, s1, w0, w1, 275.0, 283.8, PLASTER, tile=2.0)
        m.box("mp_stz_concrete", s0 - 0.15, s1 + 0.15, w0 - 0.15, w1 + 0.15, 283.8, 284.05, PLASTER_LIGHT)
        d.vwall("mp_stz_glass", (s0 + 1.0, w1 + 0.03), (s0 + 2.4, w1 + 0.03), 275.3, 277.6, (0, 1), (255, 255, 255),
                uv=[(0, 0), (1.2, 0), (1.2, 1.4), (0, 1.4)])
        d.vwall("mp_stz_glass", (s0 - 0.03, w0 + 0.5), (s0 - 0.03, w1 - 0.5), 279.0, 282.6, (-1, 0), (255, 255, 255),
                uv=[(0, 0), (1, 0), (1, 2.2), (0, 2.2)])
        d.sign("mp_stz_atlas", s0 - 0.05, (w0 + w1) / 2, 282.9, 1.4, 0.7, (-1, 0), A, "flp")
        d.sign("mp_stz_atlas", (s0 + s1) / 2 + 1.0, w1 + 0.05, 282.9, 1.4, 0.7, (0, 1), A, "flp")


# ------------------------------------------------------------------ cutting
def _in(poly, C):
    u, v = frame(C)
    return shapely.contains_xy(poly, u, v)


def stazione_ponte_tresa_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    rel = f"art/shapes/{GROUP}"
    shape, dshape = f"{lv}/{rel}/stazione.dae", f"{lv}/{rel}/stazione_decor.dae"
    if shape in zi.NameToInfo:
        print("stazione_ponte_tresa: the level has the station already, nothing done", flush=True)
        return 0
    ter = Terrain(zi, lv)
    probe = Station.__new__(Station)
    Station.__init__(probe, ter, None, None, None)
    slab, pit = probe.slab, probe.pit
    pit_in = pit.buffer(-0.3)
    cut_skin = slab.buffer(0.5)

    def rule_for(group, sn):
        if "/terrain_skin/" in sn:
            return lambda C: _in(cut_skin, C)
        if group == "walls":
            return lambda C: _in(pit, C) | (_in(slab, C) & (C[:, 2] < TOP_MIN - 0.25))
        if group in ("roads/surfaces", "roads/markings"):
            return lambda C: _in(pit_in, C) & (C[:, 2] < TOP_MIN - 0.25)
        if group == "railway":
            if "catenary_masts" in sn:
                return lambda C: _in(slab.buffer(0.3), C)
            if "catenary" in sn:
                return lambda C: _in(slab.buffer(0.3), C) & (C[:, 2] > SOF - 0.6)
            return lambda C: _in(pit, C)
        return None

    new_files, stats = {}, {"removed": {}}
    centre = W(30, 8, 0)[:2]
    rail_heads = []
    for f in zi.namelist():
        if not f.endswith("items.level.json") or "/MissionGroup/" not in f:
            continue
        group = f.split("/MissionGroup/")[1].rsplit("/items.level.json", 1)[0]
        if group not in ("level_objects/terrain_skin", "walls", "roads/surfaces", "roads/markings", "railway"):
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
            rule = rule_for(group, "/" + sn)
            if rule is None:
                continue
            pos = np.asarray(o.get("position", [0, 0, 0]), np.float64)
            s = zi.read(sn).decode("utf-8")
            V = optimize_level.parse(s)[0] + pos
            if not (np.hypot(V[:, 0] - centre[0], V[:, 1] - centre[1]) < 80).any():
                continue
            s2, nrem, _ = dr.rewrite_dae(s, pos, rule)
            if nrem:
                stats["removed"][sn.rsplit("/", 1)[1]] = nrem
                new_files[sn] = s2.encode("utf-8")
            if group == "railway" and "/rail_" in sn:
                V2, _, _, _, parts, _ = optimize_level.parse(s2)
                for mat, idx in parts:
                    if mat == "mp_rail_head":
                        rail_heads.append(V2[idx[:, 0]] + pos)
    print("stazione_ponte_tresa: old pieces removed %s" % stats["removed"], flush=True)
    # where the level's rails now end: the station's tracks start there, at their height
    H = np.concatenate(rail_heads) if rail_heads else np.zeros((0, 3))
    hu, hv = frame(H)
    rail_start, rail_top = [], []
    for k, line in enumerate(TRACKS):
        near = (np.abs(hv - track_v(k, hu)) < 0.8) & (hu > line[0][0] - 25) & (hu < line[-1][0])
        if near.any():
            rail_start.append(float(hu[near].max()))
            top = H[near][hu[near] > hu[near].max() - 6, 2]
            rail_top.append(float(top.max()))
        else:
            x = shapely.LineString(line).intersection(pit.exterior)
            rail_start.append(min(p.x for p in getattr(x, "geoms", [x])) if not x.is_empty else line[0][0])
            rail_top.append(275.98)
    # the old terrain round the station, then the carve
    bw = shapely.affinity.affine_transform(slab.buffer(12), [T[0], N[0], T[1], N[1], O[0], O[1]]).bounds
    ter.keep_original(bw)
    files, A = textures()
    st = Station(ter, A, rail_start, rail_top)
    carved = st.carve(stats)
    new_files[ter.name] = bytes(ter.data)
    st.floor()
    st.walls()
    st.tracks(stats)
    st.platforms(stats)
    st.furniture(stats)
    st.deck_slab(stats)
    st.building(stats)
    # forest items inside the slab, the pit and the lowered lane strip
    gone_forest = 0
    keep_out = slab.buffer(0.5).union(shapely.box(BLD[0] - 2, BLD[3], BLD[1] + 3, BLD[3] + 3.4)).union(
        shapely.box(STAIR[0] - 0.5, STAIR[2] - 0.5, STAIR[1] + 0.5, STAIR[3] + 0.5))
    for f in zi.namelist():
        if not (f.startswith(f"{lv}/forest/") and f.endswith(".forest4.json")):
            continue
        lines = zi.read(f).decode("utf-8").splitlines()
        keep = []
        for l in lines:
            mm = POS_RE.search(l)
            if mm:
                p = (float(mm.group(1)), float(mm.group(2)))
                if abs(p[0] - centre[0]) < 90 and abs(p[1] - centre[1]) < 90 and _in(keep_out, np.array([p]))[0]:
                    gone_forest += 1
                    continue
            keep.append(l)
        if len(keep) != len(lines):
            new_files[f] = ("\n".join(keep) + "\n").encode("utf-8")
    stats["forest_items_removed"] = gone_forest
    tmpd = os.path.join(os.environ.get("TEMP", "/tmp"), f"stz_{os.getpid()}")
    os.makedirs(tmpd, exist_ok=True)
    for fn, im in files.items():
        p = os.path.join(tmpd, fn)
        im.save(p)
        new_files[f"{lv}/{rel}/{fn}"] = open(p, "rb").read()
    origin = np.array([*W(28, 9, 0)[:2], 276.0])
    items = []
    for mesh, sp, name, col in ((st.m, shape, "stazione", True), (st.d, dshape, "stazione_decor", False)):
        mb = mesh.builder()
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
            if inf.filename in new_files:
                data = new_files.pop(inf.filename)
                zo.writestr(zipfile.ZipInfo(inf.filename, now) if inf.filename.endswith(".dae") or inf.filename.endswith(".ter")
                            else inf, data)
            else:
                zo.writestr(inf, zi.read(inf))
        for name, data in sorted(new_files.items()):
            zo.writestr(zipfile.ZipInfo(name, now), data)
    print("stazione_ponte_tresa: %d + %d triangles, %s, written in %.0f s" % (
        stats["triangles_stazione"], stats["triangles_stazione_decor"],
        {k: stats[k] for k in ("terrain_carved", "platform_m2", "deck_m2", "columns", "forest_items_removed")},
        time.time() - t0), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(stats, open(report, "w"), indent=1)
    return 0


if __name__ == "__main__":
    import sys
    stazione_ponte_tresa_step(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
