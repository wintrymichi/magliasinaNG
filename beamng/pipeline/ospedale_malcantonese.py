"""The Ospedale Malcantonese at Castelrotto (Croglio) restyled by hand (v3.2, 2026-12-18, michi: "1 thread per
edificio", from the list of hand-modelled buildings).

The survey (swissBUILDINGS3D) gives the hospital's outline and heights right (checked on the 2024 SWISSIMAGE), but
the level dressed it as a row of village houses: pink plaster, shutters, the house window atlas on every face, a
grey metal roof on the 1928 villa and nothing on the flat roofs. There are no open street photos of it (0 Mapillary
and Panoramax images within 220 m, none on Wikimedia Commons, 2026-12-18); michi chose to model it from the photos
of the hospital's own site (oscam.ch, looked at only, nothing kept) and the orthophoto:

- the 1928 villa (south-west end of the north wing): three storeys, light plaster, tall windows in grey stone
  surrounds with green shutters, a hip roof of orange tiles (the orthophoto);
- the wards (the north wing of 1937 and the stepped south-east wing): light warm plaster, wide windows in brown wood
  frames with roller-blind boxes, and on the faces towards the vineyards (south) a continuous balcony on every floor
  with a brown-red railing band (the 1937 photo and the vineyard view);
- the flat roofs: grey gravel, a light metal coping, and rows of solar panels on the big ones (the orthophoto has
  them on the north wing and the whole south-east wing);
- the name in letters on the wing facing the car park, and the blue "H" sign at the car park entrance.

The survey triangles are kept as geometry: the walls and roofs of the hospital are cut out of the merged building
shapes (and its window quads, relief, details and extras) by triangle centroid, and drawn again with the new
materials and uvs (walls: one floor of FLOOR m per texture row, aligned on the datum ZD so the windows line up
round the building). The balconies, copings, panels and signs are new. Two shapes: the building with collision,
the panels, letters and sign without.

A finishing step (after negozi_magliaso, before lod); alone: python build_level.py --finish ospedale_malcantonese.
Not idempotent: it refuses a level that has the shapes already.
"""
import json, math, os, time, zipfile
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import shapely
from shapely import contains_xy
from shapely.ops import unary_union
import bng
import optimize_level
import buildings_mesh
import da_renato as dr
from config import LEVEL_NAME

GROUP = "ospedale_malcantonese"
# the hospital's outline (level coordinates, drawn on the 2024 orthophoto round the survey roofs)
HOSP = [(-2380.4, 51.0), (-2369.0, 62.4), (-2357.5, 62.4), (-2356.4, 55.6), (-2343.8, 22.4), (-2344.4, 0.7),
        (-2327.8, -1.6), (-2310.6, -0.5), (-2277.5, -16.5), (-2283.2, -33.6), (-2323.2, -27.9), (-2331.2, -22.8),
        (-2354.1, -9.1), (-2359.8, -1.6), (-2370.1, 11.0), (-2378.1, 30.4)]
# the 1928 villa, round its orange hip roof on the orthophoto (the sloped survey roofs inside it are the villa's)
VILLA = [(-2372.5, 12.9), (-2361.1, 18.6), (-2348.0, -3.4), (-2357.0, -9.9)]
# the outline runs along the facades: their triangles' centroids lie on it, half of them just outside
HOSP_PAD = 0.8
CENTRE = np.array([-2330.0, 15.0])
ORIGIN = np.array([-2330.0, 15.0, 400.0])
FLOOR = 3.2                    # m, one storey = one texture row
ZD = 405.0                     # datum of the storeys (the floor lines of the wards)
FAC_W, VIL_W, VIL_H = 6.0, 3.5, 3.4
WALL_MATS = ("bld_plaster", "bld_plinth", "bld_stone")
ROOF_PREFIX = "bld_roof_"
BALC_AZ = (105.0, 255.0)       # wall normals (degrees from north) that get balconies: towards the vineyards
BALC_DEPTH, BALC_MIN = 1.45, 3.0
PV_MIN_AREA = 150.0            # m2 of flat roof for solar panels
CUT_GROUPS = ("/MissionGroup/buildings/",)

PLASTER = (236, 232, 222)
VILLA_PLASTER = (232, 226, 208)
WOOD = (122, 70, 40)
RAIL = (150, 76, 58)
COPING = (196, 196, 192)
BLUE = (16, 82, 160)
NAVY = (26, 52, 92)
TILES = (188, 104, 70)          # the villa's orange tiles (orthophoto)
INTER_B = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
# michi 2026-12-18: every company or institution name in the level is a parody, never the real one
NAME = "OSPEDALE MALCANTONESI"   # = shopfronts.parody_name("OSPEDALE MALCANTONESE")


def _noise(n, scale, amp, seed):
    g = np.random.default_rng(seed).standard_normal((n // scale + 2, n // scale + 2))
    g[-1], g[:, -1] = g[0], g[:, 0]
    im = Image.fromarray(((g - g.min()) / np.ptp(g) * 255).astype(np.uint8)).resize((n + scale, n + scale), Image.BICUBIC)
    a = np.asarray(im, np.float32)[:n, :n]
    return (a / 255 - 0.5) * 2 * amp


# ------------------------------------------------------------------ textures
def textures():
    files = {}
    rng = np.random.default_rng(1928)
    # the wards: 6 m x 3.2 m (one storey), two windows 1.7 x 1.45 m, sill at 0.95 m
    Wp, Hp = 2048, 1024
    sx, sy = Wp / FAC_W, Hp / FLOOR
    base = np.zeros((Hp, Wp, 3), np.float32) + PLASTER
    base += (_noise(Wp, 64, 5, 1)[:Hp] + rng.normal(0, 3, (Hp, Wp)))[..., None]
    im = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    Y = lambda z: int(Hp - z * sy)
    d.rectangle([0, Y(0.22), Wp, Hp], fill=(222, 218, 207))                     # the floor slab band
    for cx in (1.5, 4.5):
        x0, x1 = int((cx - 0.85) * sx), int((cx + 0.85) * sx)
        z0, z1 = 0.95, 2.40
        d.rectangle([x0 - 6, Y(z1 + 0.16), x1 + 6, Y(z1)], fill=(200, 200, 196))        # roller-blind box
        d.rectangle([x0, Y(z1), x1, Y(z0)], fill=WOOD)
        f = int(0.07 * sx)
        gx0, gx1, gy0, gy1 = x0 + f, x1 - f, Y(z1) + f, Y(z0) - f
        for y in range(gy0, gy1):
            t = (y - gy0) / max(1, gy1 - gy0)
            d.line([gx0, y, gx1, y], fill=(int(62 - 26 * t), int(72 - 28 * t), int(84 - 30 * t)))
        d.rectangle([gx0, gy0, gx1, gy0 + int(0.28 * sy)], fill=(206, 204, 196))       # blind half down
        mid = (x0 + x1) // 2
        d.rectangle([mid - f // 2, Y(z1), mid + f // 2, Y(z0)], fill=WOOD)
        d.rectangle([x0 - 14, Y(z0), x1 + 14, Y(z0 - 0.05)], fill=(214, 212, 204))      # sill
    files["t_osp_facade.png"] = im.filter(ImageFilter.GaussianBlur(0.6))
    # the 1928 villa: 3.5 m x 3.4 m, one tall window 1.05 x 1.9 m in a grey surround, green shutters open
    n = 1024
    sx, sy = n / VIL_W, n / VIL_H
    base = np.zeros((n, n, 3), np.float32) + VILLA_PLASTER
    base += (_noise(n, 48, 6, 2) + rng.normal(0, 3, (n, n)))[..., None]
    im = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    Y = lambda z: int(n - z * sy)
    cx = VIL_W / 2
    x0, x1, z0, z1 = int((cx - 0.53) * sx), int((cx + 0.53) * sx), 0.9, 2.8
    s = int(0.13 * sx)
    d.rectangle([x0 - s, Y(z1) - s, x1 + s, Y(z0) + s // 2], fill=(178, 176, 168))
    d.rectangle([x0, Y(z1), x1, Y(z0)], fill=(52, 56, 58))
    f = int(0.06 * sx)
    for xa, xb in ((x0, (x0 + x1) // 2), ((x0 + x1) // 2, x1)):
        d.rectangle([xa, Y(z1), xb, Y(z0)], outline=(214, 210, 200), width=f)
        d.line([xa, Y(1.85), xb, Y(1.85)], fill=(214, 210, 200), width=f // 2)
    for xa in (x0 - s - int(0.55 * sx), x1 + s + 4):
        xb = xa + int(0.53 * sx)
        d.rectangle([xa, Y(z1), xb, Y(z0)], fill=(74, 98, 72))
        for y in range(Y(z1) + 8, Y(z0) - 4, 14):
            d.line([xa + 6, y, xb - 6, y], fill=(52, 72, 52), width=4)
    d.rectangle([0, Y(0.12), n, n], fill=(206, 200, 186))
    files["t_osp_villa.png"] = im.filter(ImageFilter.GaussianBlur(0.6))
    files["t_osp_roof.png"] = dr.gravel_roof(1024, seed=33)
    # solar panels: 2 m a tile, cells of 0.16 m, frames
    m = 512
    yy, xx = np.mgrid[0:m, 0:m]
    pv = np.zeros((m, m, 3), np.float32) + [28, 40, 70]
    pv += rng.normal(0, 3, (m, m, 1))
    pv[(xx % 41) < 1] = [120, 130, 150]
    pv[(yy % 41) < 1] = [120, 130, 150]
    pv[(xx % 256) < 4] = [186, 188, 192]
    pv[(yy % 512) < 6] = [186, 188, 192]
    files["t_osp_pv.png"] = Image.fromarray(np.clip(pv, 0, 255).astype(np.uint8))
    files["t_osp_white.png"] = Image.new("RGB", (8, 8), (255, 255, 255))
    # the signs
    A = dr.Atlas(2048)
    im = Image.new("RGBA", (2040, 200), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    px = 150
    while px > 40:                      # fit the line in the cell (150 px ran off both ends: "SPEDALE MALCANTONES")
        f = dr._font(INTER_B, px)
        if sum(d.textlength(c, font=f) for c in NAME) + 6 * 20 < 1960:
            break
        px -= 4
    dr._ctext(d, (0, 0, 2040, 200), NAME, f, NAVY + (255,), spacing=6)
    A.put("name", im)
    im = Image.new("RGBA", (512, 512), BLUE + (255,))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 511, 511], outline=(250, 250, 250), width=22)
    dr._ctext(d, (0, 0, 512, 512), "H", dr._font(INTER_B, 400), (255, 255, 255))
    A.put("h", im)
    im = Image.new("RGBA", (512, 512), (226, 226, 222, 255))
    A.put("back", im)
    files["t_osp_atlas.png"] = A.im
    return files, A


def materials(rel):
    L = f"/levels/{LEVEL_NAME}/{rel}"
    return [
        bng.material("mp_osp_facade", color_map=f"{L}/t_osp_facade.png", roughness=0.85, ground_type="CONCRETE"),
        bng.material("mp_osp_villa", color_map=f"{L}/t_osp_villa.png", roughness=0.85, ground_type="CONCRETE"),
        bng.material("mp_osp_roof", color_map=f"{L}/t_osp_roof.png", roughness=0.95, ground_type="GRAVEL"),
        bng.material("mp_osp_metal", color_map=f"{L}/t_osp_white.png", roughness=0.5, metallic=0.2, vert_color=True,
                     ground_type="METAL"),
        bng.material("mp_osp_pv", color_map=f"{L}/t_osp_pv.png", roughness=0.15, metallic=0.5, ground_type="METAL"),
        bng.material("mp_osp_sign", color_map=f"{L}/t_osp_atlas.png", roughness=0.5, alpha_test=60, ground_type="METAL"),
    ]


# ------------------------------------------------------------------ reading the survey pieces
def _normals(P):
    n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    a = np.linalg.norm(n, axis=1)
    return n / np.maximum(a, 1e-12)[:, None], a / 2


def collect(zi, hosp):
    """The triangles of the hospital in the merged building shapes (first geometry: the drawn one), by material."""
    out = {}
    for f in zi.namelist():
        if not f.endswith("items.level.json") or "/MissionGroup/buildings/items" not in f:
            continue
        for l in zi.read(f).decode("utf-8").splitlines():
            if not l.strip():
                continue
            o = json.loads(l)
            sn = o.get("shapeName", "").lstrip("/")
            if o.get("class") != "TSStatic" or "/bld_m3_" not in sn or sn not in zi.NameToInfo:
                continue
            pos = np.asarray(o.get("position", [0, 0, 0]), np.float64)
            s = zi.read(sn).decode("utf-8")
            V, _, _, _, parts, _ = optimize_level.parse(s)
            V = V + pos
            if not (np.hypot(V[:, 0] - CENTRE[0], V[:, 1] - CENTRE[1]) < 150).any():
                continue
            for mat, idx in parts:
                P = V[idx[:, 0].reshape(-1, 3)]
                c = P.mean(1)
                k = contains_xy(hosp, c[:, 0], c[:, 1])
                if k.any():
                    out.setdefault(mat, []).append(P[k])
    return {k: np.concatenate(v) for k, v in out.items()}


class Ground:
    def __init__(self, root, lv):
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


# ------------------------------------------------------------------ the new meshes
class Hospital:
    def __init__(self, tris, A, ground, tegole_mean=150.0):
        self.tegole = dr.tint(TILES, tegole_mean)
        self.T = tris
        self.A = A
        self.g = ground
        self.m = dr.Mesh()        # collision
        self.d = dr.Mesh()        # decor
        self.stats = {}
        sl = [P for k, P in tris.items() if k.startswith(ROOF_PREFIX)]
        R = np.concatenate(sl) if sl else np.zeros((0, 3, 3))
        n, a = _normals(R)
        slope = (np.abs(n[:, 2]) > 0.2) & (np.abs(n[:, 2]) < 0.95) & (a > 0.05)
        hand = shapely.Polygon(VILLA).buffer(3.0)
        polys = [shapely.Polygon(t[:, :2]).buffer(0.05) for t in R[slope] if hand.contains(shapely.Point(t[:, :2].mean(0)))]
        villa = unary_union(polys).buffer(0.6) if polys else shapely.Polygon()
        if villa.geom_type == "MultiPolygon":
            villa = max(villa.geoms, key=lambda g: g.area)
        self.villa = villa
        self.stats["villa_m2"] = round(villa.area, 1)

    def _tri(self, mesh, mat, P, n, uv, col=(255, 255, 255)):
        mesh.tri(mat, P, n, uv, col)

    def _quad(self, mesh, mat, P, n, uv, col=(255, 255, 255)):
        mesh.quad(mat, [np.asarray(p, float) for p in P], np.asarray(n, float), uv, col)

    # -- walls
    def walls(self):
        W = np.concatenate([self.T[k] for k in WALL_MATS if k in self.T])
        n, a = _normals(W)
        vert = (np.abs(n[:, 2]) < 0.25) & (a > 1e-4)
        W, n = W[vert], n[vert]
        h2 = np.stack([-n[:, 1], n[:, 0]], 1)
        h2 /= np.maximum(np.linalg.norm(h2, axis=1), 1e-9)[:, None]
        c = W.mean(1)
        in_villa = contains_xy(self.villa, c[:, 0], c[:, 1])
        cnt = {"facade": 0, "villa": 0}
        for t, nn, h, v in zip(W, n, h2, in_villa):
            s = t[:, :2] @ h
            if v:
                uv = np.stack([s / VIL_W, (t[:, 2] - ZD) / VIL_H], 1)
                self._tri(self.m, "mp_osp_villa", t, nn, uv)
                cnt["villa"] += 1
            else:
                uv = np.stack([s / FAC_W, (t[:, 2] - ZD) / FLOOR], 1)
                self._tri(self.m, "mp_osp_facade", t, nn, uv)
                cnt["facade"] += 1
        self.stats["wall_triangles"] = cnt
        self.walls_modern = (W[~in_villa], n[~in_villa])

    def planes(self):
        """The modern walls as runs: (normal 2D, offset, s0, s1, z0, z1)."""
        W, n = self.walls_modern
        az = (np.degrees(np.arctan2(n[:, 0], n[:, 1])) + 360) % 360
        n2 = n[:, :2] / np.maximum(np.linalg.norm(n[:, :2], axis=1), 1e-9)[:, None]
        dd = (W.mean(1)[:, :2] * n2).sum(1)
        key = np.stack([np.round(az / 4), np.round(dd / 0.5)], 1)
        runs = []
        for k in np.unique(key, axis=0):
            sel = (key == k).all(1)
            nn = n2[sel].mean(0)
            nn /= np.linalg.norm(nn)
            h = np.array([-nn[1], nn[0]])
            T = W[sel]
            off = float((T.mean(1)[:, :2] @ nn).mean())
            iv = sorted((float(min(t[:, :2] @ h)), float(max(t[:, :2] @ h)), float(t[:, 2].min()), float(t[:, 2].max()))
                        for t in T)
            cur = list(iv[0])
            for s0, s1, z0, z1 in iv[1:] + [(1e9, 1e9, 0, 0)]:
                if s0 > cur[1] + 0.5:
                    runs.append((nn, off, cur[0], cur[1], cur[2], cur[3]))
                    cur = [s0, s1, z0, z1]
                else:
                    cur = [cur[0], max(cur[1], s1), min(cur[2], z0), max(cur[3], z1)]
        return runs

    def balconies(self, runs):
        m = self.m
        nb = 0
        for nn, off, s0, s1, z0, z1 in runs:
            az = (math.degrees(math.atan2(nn[0], nn[1])) + 360) % 360
            if not (BALC_AZ[0] <= az <= BALC_AZ[1]) or s1 - s0 < BALC_MIN or z1 - z0 < 6.0:
                continue
            h = np.array([-nn[1], nn[0]])
            k0 = math.ceil((z0 + 2.4 - ZD) / FLOOR)
            k1 = math.floor((z1 - 2.6 - ZD) / FLOOR)
            a, b = s0 + 0.15, s1 - 0.15
            P = lambda s, o, z: np.array([*(nn * (off + o) + h * s), z])
            for k in range(k0, k1 + 1):
                zf = ZD + k * FLOOR
                D = BALC_DEPTH
                # the slab (top, front edge, underside), light concrete
                self._quad(m, "mp_osp_metal", [P(a, 0, zf), P(b, 0, zf), P(b, D, zf), P(a, D, zf)], (0, 0, 1),
                           [(0, 0), (1, 0), (1, 1), (0, 1)], (214, 210, 200))
                self._quad(m, "mp_osp_metal", [P(a, D, zf - 0.2), P(b, D, zf - 0.2), P(b, D, zf), P(a, D, zf)],
                           (*nn, 0), [(0, 0), (1, 0), (1, 1), (0, 1)], (224, 220, 210))
                self._quad(m, "mp_osp_metal", [P(a, 0, zf - 0.2), P(a, D, zf - 0.2), P(b, D, zf - 0.2), P(b, 0, zf - 0.2)],
                           (0, 0, -1), [(0, 0), (1, 0), (1, 1), (0, 1)], (190, 186, 178))
                # the railing band: front and ends, both faces
                for (p0, p1, out) in ((P(a, D - 0.05, 0), P(b, D - 0.05, 0), np.array([*nn, 0])),
                                      (P(a, 0, 0), P(a, D - 0.05, 0), np.array([*(-h), 0])),
                                      (P(b, D - 0.05, 0), P(b, 0, 0), np.array([*h, 0]))):
                    q = [p0 + [0, 0, zf], p1 + [0, 0, zf], p1 + [0, 0, zf + 1.0], p0 + [0, 0, zf + 1.0]]
                    self._quad(m, "mp_osp_metal", q, out, [(0, 0), (1, 0), (1, 1), (0, 1)], RAIL)
                    self._quad(m, "mp_osp_metal", q[::-1], -out, [(0, 0), (1, 0), (1, 1), (0, 1)], RAIL)
                    top = [p0 + [0, 0, zf + 1.0], p1 + [0, 0, zf + 1.0], p1 + [0, 0, zf + 1.05], p0 + [0, 0, zf + 1.05]]
                    self._quad(m, "mp_osp_metal", top, out, [(0, 0), (1, 0), (1, 1), (0, 1)], (110, 56, 42))
                nb += 1
        self.stats["balconies"] = nb

    # -- roofs
    def roofs(self):
        m, d = self.m, self.d
        flat, slope = [], []
        for k, P in self.T.items():
            if not k.startswith(ROOF_PREFIX):
                continue
            n, a = _normals(P)
            ok = a > 1e-4
            for t, nn, good in zip(P, n, ok):
                if not good:
                    continue
                (flat if abs(nn[2]) >= 0.95 else slope).append((k, t, nn))
        # sloped: the villa takes tiles, the rest keeps its material; the survey's uvs again (roof_uvs)
        for k, t, nn in slope:
            c = t.mean(0)
            mat = "bld_roof_tegole" if self.villa.contains(shapely.Point(c[:2])) else k
            uv = buildings_mesh.roof_uvs(t.reshape(1, 3, 3).astype(np.float64), 4.0)
            self._tri(m, mat, t, nn if nn[2] > 0 else -nn, uv, self.tegole if mat == "bld_roof_tegole" else (200, 200, 200))
        for k, t, nn in flat:
            self._tri(m, "mp_osp_roof", t, (0, 0, 1), t[:, :2] / 4.0)
        # the roof plans, by height
        zs = np.array([t[:, 2].mean() for _, t, _ in flat])
        npv = 0
        ncop = 0.0
        for zc in np.unique(np.round(zs * 2) / 2):
            sel = [t for (_, t, _), z in zip(flat, zs) if abs(z - zc) < 0.26]
            pg = unary_union([shapely.Polygon(t[:, :2]).buffer(0.02) for t in sel]).buffer(-0.02)
            z = float(np.median([t[:, 2].mean() for t in sel]))
            for g in getattr(pg, "geoms", [pg]):
                if g.area < 6:
                    continue
                g = g.simplify(0.05)
                for ring in [g.exterior, *g.interiors]:
                    ncop += self._coping(ring, z, inner=ring is not g.exterior)
                if g.area >= PV_MIN_AREA:
                    npv += self._panels(g, z)
        self.stats["roof_triangles"] = {"flat": len(flat), "sloped": len(slope)}
        self.stats["coping_m"] = round(ncop, 1)
        self.stats["pv_strips"] = npv

    def _coping(self, ring, z, inner=False, w=0.3, h=0.35):
        m = self.m
        P = np.asarray(ring.coords)[:, :2]
        area = 0.5 * np.sum(P[:-1, 0] * P[1:, 1] - P[1:, 0] * P[:-1, 1])
        L = 0.0
        for p, q in zip(P[:-1], P[1:]):
            e = q - p
            le = np.linalg.norm(e)
            if le < 0.05:
                continue
            out = np.array([e[1], -e[0]]) / le
            if area < 0:
                out = -out
            ins = -out
            A0, B0 = np.r_[p, z], np.r_[q, z]
            A1, B1 = np.r_[p + ins * w, z], np.r_[q + ins * w, z]
            up = np.array([0, 0, h])
            o3 = np.r_[out, 0]
            self._quad(m, "mp_osp_metal", [A0 - [0, 0, 0.1], B0 - [0, 0, 0.1], B0 + up, A0 + up], o3,
                       [(0, 0), (1, 0), (1, 1), (0, 1)], COPING)
            self._quad(m, "mp_osp_metal", [A0 + up, B0 + up, B1 + up, A1 + up], (0, 0, 1),
                       [(0, 0), (1, 0), (1, 1), (0, 1)], (214, 214, 210))
            self._quad(m, "mp_osp_metal", [B1, A1, A1 + up, B1 + up], -o3, [(0, 0), (1, 0), (1, 1), (0, 1)], (176, 176, 172))
            L += le
        return L

    def _panels(self, g, z, inset=1.1, depth=1.65, pitch=2.35):
        d = self.d
        mr = np.asarray(g.minimum_rotated_rectangle.exterior.coords)[:4]
        e = [mr[1] - mr[0], mr[2] - mr[1]]
        a = e[0] if np.linalg.norm(e[0]) >= np.linalg.norm(e[1]) else e[1]
        a = a / np.linalg.norm(a)
        b = np.array([-a[1], a[0]])
        if b[1] > 0:
            b = -b                                   # b points to the south side: the panels' low edge
        core = g.buffer(-inset)
        if core.is_empty:
            return 0
        C = np.asarray(core.exterior.coords)[:, :2] if core.geom_type == "Polygon" else \
            np.concatenate([np.asarray(p.exterior.coords) for p in core.geoms])[:, :2]
        tb = C @ b
        ta = C @ a
        k = 0
        t = tb.min()
        while t + depth <= tb.max():
            band = shapely.Polygon([a * (ta.min() - 1) + b * t, a * (ta.max() + 1) + b * t,
                                    a * (ta.max() + 1) + b * (t + depth), a * (ta.min() - 1) + b * (t + depth)])
            piece = core.intersection(band)
            for p in getattr(piece, "geoms", [piece]):
                if p.is_empty or p.geom_type != "Polygon":
                    continue
                Q = np.asarray(p.exterior.coords)[:, :2]
                full = (Q @ b).max() - (Q @ b).min() > depth - 0.05
                if not full:
                    continue
                s0, s1 = (Q @ a).min() + 0.05, (Q @ a).max() - 0.05
                if s1 - s0 < 1.0:
                    continue
                hi, lo = z + 0.85, z + 0.35                       # north edge high, south edge low (facing south)
                p00 = np.r_[a * s0 + b * t, hi]
                p10 = np.r_[a * s1 + b * t, hi]
                p11 = np.r_[a * s1 + b * (t + depth), lo]
                p01 = np.r_[a * s0 + b * (t + depth), lo]
                nrm = np.cross(p10 - p00, p01 - p00)
                if nrm[2] < 0:
                    nrm = -nrm
                L = (s1 - s0) / 2.0
                self._quad(d, "mp_osp_pv", [p00, p10, p11, p01], nrm, [(0, 1), (L, 1), (L, 0.18), (0, 0.18)])
                self._quad(d, "mp_osp_metal", [p01, p11, p10, p00], -nrm, [(0, 0), (1, 0), (1, 1), (0, 1)], (150, 152, 156))
                # the low frame's legs at the back (a strip down to the roof)
                q0, q1 = np.r_[a * s0 + b * t, z], np.r_[a * s1 + b * t, z]
                self._quad(d, "mp_osp_metal", [q1, q0, p00, p10], np.r_[-b, 0], [(0, 0), (1, 0), (1, 1), (0, 1)], (120, 122, 126))
                k += 1
            t += pitch
        return k

    # -- signs
    def _sign(self, mesh, centre, nrm, w, h, z0, cell, mat="mp_osp_sign"):
        """A picture of the atlas on a vertical quad facing nrm (2D), read the right way round from outside."""
        nrm = np.asarray(nrm, float) / np.linalg.norm(nrm)
        r = np.cross(np.r_[-nrm, 0], [0, 0, 1.0])[:2]            # the viewer's right, looking at the wall
        c = np.asarray(centre, float)
        a, b = c - r * w / 2, c + r * w / 2
        q = [np.r_[a, z0], np.r_[b, z0], np.r_[b, z0 + h], np.r_[a, z0 + h]]
        self._quad(mesh, mat, q, np.r_[nrm, 0], self.A.uv(cell))

    def signs(self, runs):
        best = None
        for nn, off, s0, s1, z0, z1 in runs:
            az = (math.degrees(math.atan2(nn[0], nn[1])) + 360) % 360
            h = np.array([-nn[1], nn[0]])
            mid = nn * off + h * (s0 + s1) / 2
            if 0 <= az <= 80 and mid[0] > -2320 and s1 - s0 > 14 and z1 - z0 > 8:
                if best is None or s1 - s0 > best[3] - best[2]:
                    best = (nn, off, s0, s1, z0, z1)
        if best:
            nn, off, s0, s1, z0, z1 = best
            h = np.array([-nn[1], nn[0]])
            mid = nn * (off + 0.06) + h * (s0 + s1) / 2
            w = min(13.0, s1 - s0 - 2)
            self._sign(self.d, mid, nn, w, w * 200 / 2040, z1 - 1.5, "name")
            self.stats["name_on_wall"] = [round(float(v), 1) for v in mid]
        # the blue H at the car park entrance (the lift gates by Campagna), both faces
        x, y = -2266.0, -7.0
        g = self.g(x, y)
        self.m.tube("mp_osp_metal", [np.array([x, y, g - 0.3]), np.array([x, y, g + 2.9])], 0.04, (170, 172, 176))
        nrm = np.array([1.0, 0.25])
        nrm /= np.linalg.norm(nrm)
        c = np.array([x, y]) + nrm * 0.05
        self._sign(self.d, c, nrm, 0.9, 0.9, g + 2.0, "h")
        self._sign(self.d, np.array([x, y]) - nrm * 0.01, -nrm, 0.9, 0.9, g + 2.0, "back")
        self.stats["h_sign"] = [x, y, round(g, 1)]


# ------------------------------------------------------------------ the step
def ospedale_malcantonese_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    rel = f"art/shapes/{GROUP}"
    shape, dshape = f"{lv}/{rel}/ospedale.dae", f"{lv}/{rel}/ospedale_decor.dae"
    if shape in zi.NameToInfo:
        print("ospedale_malcantonese: the level has the hospital already, nothing done", flush=True)
        return 0
    hosp = shapely.Polygon(HOSP).buffer(HOSP_PAD, join_style="mitre")
    tris = collect(zi, hosp)
    print("ospedale_malcantonese: survey triangles %s" % {k: len(v) for k, v in tris.items()}, flush=True)
    rule = lambda c: contains_xy(hosp, c[..., 0], c[..., 1])
    new_files, stats, gone, drop = {}, {"removed": {}}, set(), {}
    for f in zi.namelist():
        if not f.endswith("items.level.json") or not any(g in f for g in CUT_GROUPS):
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
            if not (np.hypot(V[:, 0] - CENTRE[0], V[:, 1] - CENTRE[1]) < 150).any():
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
    print("ospedale_malcantonese: old pieces removed %s" % stats["removed"], flush=True)
    files, A = textures()
    import io
    tm = f"{lv}/art/shapes/buildings/t_roof_tegole_b.color.png"
    tmean = float(np.asarray(Image.open(io.BytesIO(zi.read(tm))).convert("RGB")).mean()) if tm in zi.NameToInfo else 150.0
    H = Hospital(tris, A, Ground(root, lv), tmean)
    H.walls()
    runs = H.planes()
    H.balconies(runs)
    H.roofs()
    H.signs(runs)
    stats.update(H.stats)
    tmpd = os.path.join(os.environ.get("TEMP", "/tmp"), f"osp_{os.getpid()}")
    os.makedirs(tmpd, exist_ok=True)
    for fn, im in files.items():
        p = os.path.join(tmpd, fn)
        im.save(p)
        new_files[f"{lv}/{rel}/{fn}"] = open(p, "rb").read()
    items = []
    for mesh, sp, name, col in ((H.m, shape, "ospedale", True), (H.d, dshape, "ospedale_decor", False)):
        mb = mesh.builder(ORIGIN)
        stats[f"triangles_{name}"] = mb.triangle_count()
        p = os.path.join(tmpd, name + ".dae")
        mb.write_dae(p, name=name, origin=ORIGIN, detail=2, orient=False)
        new_files[sp] = open(p, "rb").read()
        o = bng.tsstatic("/" + sp, ORIGIN, collision=col)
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
    print("ospedale_malcantonese: %d + %d triangles, %s, written in %.0f s" % (
        stats["triangles_ospedale"], stats["triangles_ospedale_decor"],
        {k: stats[k] for k in ("balconies", "pv_strips", "coping_m", "villa_m2")}, time.time() - t0), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(stats, open(report, "w"), indent=1)
    return 0


if __name__ == "__main__":
    import sys
    ospedale_malcantonese_step(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
