"""The climb of the Cantonale from Magliaso to Pura through the wood, modelled by hand from michi's motorbike photos
7-9 (v3.4, 2026-12-19, "modella maulamente tutto quello che puoi, case, cespugli, ringhiere, cartelli"):

- photo 7 (x 575 looking west): the orange house above the road (swissBUILDINGS3D egid of the level's house at
  549,-979 / 561,-985 / 554,-999 / 542,-992) with its terrace on the garage at the north-west end under a dark wooden
  pergola, glass-block garage front, roller shutters, its garden (thujas, round box hedges, green wire fence) and
  the concrete stairs up the bank on the right where the guard rail starts;
- photo 8 (x 482, the junction of Via Piánca): the concrete face of the retaining wall at the junction with the
  white plaque of the residence (parody: RESIDENZA AI RONCHITTI) and the small street name plate, the rustic log
  fence (staccionata) along the top of that wall over the lane, and the wire net fence behind the guard rail on
  the right;
- photo 9 (x 300-440): the ferns all over the bank on the uphill side of the road in the wood.

Positions from the level itself (AI road of the Cantonale, wall tops, guard rails of the forest files, the
house's plinth) and the Mapillary sequence of 2019-10-27 along the road (draft release foto-salita).

A finishing step (after the other hand-made groups); alone: python build_level.py --finish salita_bosco.
Not idempotent: it refuses a level that has the shape already.
"""
import glob, json, math, os
import numpy as np
import shapely
from PIL import Image, ImageDraw, ImageFilter
import bng
import case_kit as kit
import optimize_level
from case_kit import Frame, tint, PLASTER, PLASTER_MEAN, TEGOLE_MEAN
from config import LEVEL_NAME

GROUP = "salita_bosco"
ROOT = None                                   # the level root (set by the step): the surface sampler reads its meshes

ORANGE = (214, 112, 62)
CONCRETE = (150, 148, 142)
WOOD_DARK = (74, 52, 36)
LOG = (122, 104, 84)
ROOF_GREY = (92, 84, 80)
GALV = (176, 180, 182)

# the AI road of the Cantonale (strada_cantonale_i1_0, x 596 -> 201) every ~5 m: x, y, z, width
ROAD = np.array([
    [596.5, -969.6, 339.4, 5.8], [588.1, -964.5, 340.3, 6.0], [578.7, -961.7, 341.3, 6.2], [568.9, -962.4, 342.1, 6.0],
    [559.3, -964.8, 342.8, 6.0], [549.5, -967.2, 343.6, 6.0], [539.3, -968.1, 344.3, 5.8], [529.3, -968.0, 345.0, 5.8],
    [519.3, -967.8, 345.8, 6.1], [509.3, -967.6, 346.5, 6.3], [499.2, -967.4, 347.3, 6.4], [489.2, -967.1, 348.1, 6.4],
    [479.0, -966.4, 348.9, 6.4], [468.6, -965.3, 349.7, 6.4], [463.7, -963.6, 350.0, 6.4], [459.7, -960.0, 350.3, 5.8],
    [450.6, -955.5, 351.1, 5.8], [441.5, -951.2, 351.9, 6.0], [432.6, -946.4, 352.5, 6.5], [424.6, -940.0, 353.1, 6.4],
    [417.5, -932.9, 353.8, 6.4], [410.4, -925.9, 354.4, 6.4], [402.7, -919.6, 354.9, 6.4], [394.4, -914.1, 355.4, 6.3],
    [386.1, -908.6, 356.0, 5.7], [377.5, -903.5, 356.6, 5.7], [369.0, -898.3, 357.2, 5.8], [360.2, -893.7, 357.9, 6.4],
    [350.7, -891.0, 358.6, 6.4], [340.8, -890.4, 359.3, 5.8], [330.8, -890.5, 360.1, 5.8], [320.8, -890.6, 360.9, 5.8],
    [310.8, -890.9, 361.7, 5.8], [301.0, -891.2, 362.5, 6.1], [291.2, -892.8, 363.2, 6.1], [282.0, -896.1, 363.9, 6.2],
    [273.0, -900.5, 364.5, 6.2], [264.1, -905.2, 365.2, 6.4]])


def road_near(x, y):
    """Distance from (x, y) to the Cantonale's centre line, and that line's z and half width there."""
    P = ROAD[:, :2]
    a, b = P[:-1], P[1:]
    d = b - a
    t = np.clip(((np.stack([x, y], -1)[..., None, :] - a) * d).sum(-1) / (d * d).sum(-1), 0, 1)
    q = a + t[..., None] * d
    dist = np.hypot(*(np.stack([x, y], -1)[..., None, :] - q).transpose(-1, *range(q.ndim - 1)))
    i = np.argmin(dist, -1)
    ii = np.expand_dims(i, -1)
    tt = np.take_along_axis(t, ii, -1)[..., 0]
    z = ROAD[i, 2] * (1 - tt) + ROAD[i + 1, 2] * tt
    w = ROAD[i, 3] * (1 - tt) + ROAD[i + 1, 3] * tt
    return np.take_along_axis(dist, ii, -1)[..., 0], z, w / 2


def road_frame(x):
    """Point on the centre line at level x (the climb runs east -> west), its direction of travel (west) and the
    normal to the left of it (the uphill side through the wood)."""
    i = int(np.clip(np.searchsorted(-ROAD[:, 0], -x) - 1, 0, len(ROAD) - 2))
    a, b = ROAD[i], ROAD[i + 1]
    t = (x - a[0]) / (b[0] - a[0])
    p = a[:3] + t * (b[:3] - a[:3])
    d = (b[:2] - a[:2]) / np.linalg.norm(b[:2] - a[:2])
    return p, d, np.array([-d[1], d[0]]), a[3] + t * (b[3] - a[3])


class Surface:
    """The ground things stand on near a box: the terrain, or the steep skin / a road surface over it (read from the
    level's meshes, the first geometry of each), the one nearest the terrain + 0.5 m."""

    def __init__(self, g, box, groups=("level_objects/terrain_skin", "roads")):
        from road_mesh import TriSurface
        self.g = g
        x0, y0, x1, y1 = box
        tris = []
        lv = os.path.join(ROOT, "levels", LEVEL_NAME)
        for f in glob.glob(os.path.join(lv, "main", "MissionGroup", "**", "items.level.json"), recursive=True):
            if not any(f"/MissionGroup/{grp}/" in f.replace(os.sep, "/") for grp in groups):
                continue
            for l in open(f, encoding="utf-8"):
                if not l.strip():
                    continue
                o = json.loads(l)
                sn = o.get("shapeName", "").lstrip("/")
                p = os.path.join(ROOT, sn)
                if o.get("class") != "TSStatic" or not sn.endswith(".dae") or not os.path.exists(p):
                    continue
                pos = np.asarray(o.get("position", [0, 0, 0]), float)
                if pos[0] > x1 + 50 or pos[1] > y1 + 50 or pos[0] < x0 - 800 or pos[1] < y0 - 800:
                    continue
                V, _, _, _, parts, _ = optimize_level.parse(open(p, encoding="utf-8").read())
                V = V + pos
                if not ((V[:, 0] > x0) & (V[:, 0] < x1) & (V[:, 1] > y0) & (V[:, 1] < y1)).any():
                    continue
                for mat, q in parts:
                    if "paint" in mat or "wear" in mat or "overlay" in mat:
                        continue
                    T = V[q[:, 0].reshape(-1, 3)]
                    c = T.mean(1)
                    k = (c[:, 0] > x0) & (c[:, 0] < x1) & (c[:, 1] > y0) & (c[:, 1] < y1)
                    T = T[k]
                    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
                    up = n[:, 2] / np.maximum(np.linalg.norm(n, axis=1), 1e-9)
                    tris.append(T[up > 0.25])
        self.S = TriSurface(np.concatenate(tris) if tris else np.zeros((0, 3, 3)), cell=2.0)

    def __call__(self, x, y):
        x, y = np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(y, float))
        zt = np.array([self.g(a, b) for a, b in zip(x, y)])
        zs = self.S.height(x, y, "near", zt + 0.5)
        return np.where(np.isfinite(zs) & (zs > zt - 0.3), zs, zt)


def wall_points(box):
    """xy of the wall meshes (survey and roadside walls) inside the box, every corner and triangle middle."""
    x0, y0, x1, y1 = box
    out = []
    lv = os.path.join(ROOT, "levels", LEVEL_NAME)
    for f in glob.glob(os.path.join(lv, "main", "MissionGroup", "walls", "**", "items.level.json"), recursive=True):
        for l in open(f, encoding="utf-8"):
            if not l.strip():
                continue
            o = json.loads(l)
            sn = o.get("shapeName", "").lstrip("/")
            p = os.path.join(ROOT, sn)
            if o.get("class") != "TSStatic" or not sn.endswith(".dae") or not os.path.exists(p):
                continue
            pos = np.asarray(o.get("position", [0, 0, 0]), float)
            if pos[0] > x1 + 50 or pos[1] > y1 + 50 or pos[0] < x0 - 800 or pos[1] < y0 - 800:
                continue
            V, _, _, _, parts, _ = optimize_level.parse(open(p, encoding="utf-8").read())
            V = V + pos
            for _, q in parts:
                T = V[q[:, 0].reshape(-1, 3)]
                P = np.concatenate([T.reshape(-1, 3), T.mean(1)])
                k = (P[:, 0] > x0) & (P[:, 0] < x1) & (P[:, 1] > y0) & (P[:, 1] < y1)
                out.append(P[k, :2])
    return np.concatenate(out) if out else np.zeros((0, 2))


# ------------------------------------------------------------------ textures
def _frond(rng, w=128, h=512, col=(70, 120, 46)):
    """A fern frond seen from above: the stalk up the middle, pinnae shorter towards the tip, on transparent."""
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx = w / 2
    for y in range(h - 30, 6, -7):
        t = 1 - y / h                                         # 0 at the base, 1 at the tip
        L = (w / 2 - 4) * (math.sin(math.pi * min(1.0, 0.15 + t * 0.95)) ** 0.8)
        if t < 0.08:
            L *= t / 0.08
        for s in (-1, 1):
            c = tuple(int(v * (0.8 + 0.4 * rng.random())) for v in col)
            x1 = cx + s * L
            y1 = y - 10 - 6 * t
            d.polygon([(cx, y), (x1, y1), (x1, y1 + 5), (cx, y + 6)], fill=c + (255,))
            for k in range(1, int(L / 6)):                    # the pinnules as notches
                xk = cx + s * 6 * k
                yk = y + (y1 - y) * 6 * k / max(L, 1)
                d.line([(xk, yk - 1), (xk + s * 2, yk + 4)], fill=(0, 0, 0, 0), width=1)
    d.line([(cx, h - 2), (cx, 4)], fill=(86, 104, 50, 255), width=3)
    return im


def _chainlink(w=256, h=256):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    s = 32
    for k in range(-h, w + h, s):
        d.line([(k, 0), (k + h, h)], fill=(190, 194, 196, 255), width=3)
        d.line([(k, h), (k + h, 0)], fill=(190, 194, 196, 255), width=3)
    return im


def _plaque(text1, text2):
    im = Image.new("RGBA", (600, 360), (236, 236, 230, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 599, 359], outline=(46, 74, 60), width=14)
    d.rectangle([24, 24, 575, 335], outline=(46, 74, 60), width=3)
    kit.ctext(d, (30, 40, 570, 150), text1, kit.font(kit.SERIF, 74), (40, 40, 40), spacing=10)
    kit.ctext(d, (30, 150, 570, 200), "AI", kit.font(kit.SERIF, 44), (40, 40, 40))
    kit.ctext(d, (30, 200, 570, 320), text2, kit.font(kit.SERIF, 74), (40, 40, 40), spacing=8)
    return im


def _street_plate():
    im = Image.new("RGBA", (300, 90), (196, 34, 40, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([3, 3, 296, 86], outline=(250, 250, 250), width=4)
    kit.ctext(d, (8, 8, 292, 82), "Via Piánca", kit.font(kit.INTER_B, 46), (250, 250, 250))
    return im


def _glass_blocks(w=240, h=240):
    im = Image.new("RGBA", (w, h), (170, 174, 172, 255))
    d = ImageDraw.Draw(im)
    s = 30
    for y in range(0, h, s):
        for x in range(0, w, s):
            v = 196 + ((x * 7 + y * 13) % 23)
            d.rectangle([x + 3, y + 3, x + s - 4, y + s - 4], fill=(v - 16, v - 6, v, 255))
            d.line([(x + 6, y + s - 8), (x + s - 8, y + 6)], fill=(226, 232, 236, 255), width=2)
    return im


def _shutter_window(rng, w=120, h=150, frame=(208, 208, 204)):
    """A window with its roller shutter half down (grey slats), as the orange house's."""
    im = kit.window(w, h, rng, frame=frame, panes=2)
    d = ImageDraw.Draw(im)
    down = int(h * (0.25 + 0.4 * rng.random()))
    d.rectangle([6, 6, w - 7, down], fill=(120, 116, 110, 255))
    for y in range(8, down, 6):
        d.line([(6, y), (w - 7, y)], fill=(96, 92, 88, 255), width=1)
    return im


def textures():
    rng = np.random.default_rng(1923)
    A = kit.dr.Atlas(2048)
    for k, col in enumerate(((104, 162, 62), (122, 172, 70), (92, 148, 56))):
        A.put(f"frond{k}", _frond(rng, col=col))
    A.put("net", _chainlink())
    A.put("plaque", _plaque("RESIDENZA", "RONCHITTI"))
    A.put("via", _street_plate())
    A.put("blocks", _glass_blocks())
    A.put("win", _shutter_window(rng))
    A.put("win_wide", _shutter_window(rng, 200, 150))
    A.put("door", _shutter_window(rng, 120, 230))
    im = Image.new("RGBA", (240, 230), (150, 150, 146, 255))         # the garage door: grey sectional
    d = ImageDraw.Draw(im)
    for y in range(0, 230, 38):
        d.line([(0, y), (239, y)], fill=(118, 118, 114, 255), width=3)
    A.put("garage", im)
    files = kit.base_files(rng)
    # the face of the Ronchetti wall: dark rough rock (michi: "solo roccia scura, non legno"), irregular blocks
    n = 512
    c = np.clip(92 + rng.normal(0, 10, (n, n)), 0, 255)
    yy, xx = np.mgrid[0:n, 0:n]
    for _ in range(320):
        cx, cy = rng.integers(0, n, 2)
        rx, ry = rng.integers(10, 45, 2)
        d2 = (((xx - cx + n // 2) % n - n // 2) / rx) ** 2 + (((yy - cy + n // 2) % n - n // 2) / ry) ** 2
        c[d2 < 1] += rng.normal(0, 16)
    c = np.asarray(Image.fromarray(np.clip(c, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.0)), np.float32)
    files["concrete"] = Image.fromarray(np.stack([c * 1.02, c, c * 0.95], -1).clip(0, 255).astype(np.uint8))
    return files, A


def materials(group, rel):
    L = f"/levels/{LEVEL_NAME}/{rel}"
    t = lambda k: f"{L}/t_{group}_{k}.png"
    return kit.materials(group, rel) + [
        bng.material(f"mp_{group}_fern", color_map=t("atlas"), roughness=0.85, alpha_test=90, double_sided=True,
                     vert_color=True, ground_type="GRASS"),
        bng.material(f"mp_{group}_net", color_map=t("atlas"), roughness=0.4, metallic=0.4, alpha_test=70,
                     double_sided=True, ground_type="METAL"),
        bng.material(f"mp_{group}_concrete", color_map=t("concrete"), roughness=0.9, vert_color=True,
                     ground_type="ASPHALT"),
    ]


# ------------------------------------------------------------------ photo 7: the orange house
class CasaArancione:
    """u from the north corner (549.0, -978.9) along the road front (north-east face) to the east corner, v out of
    that front. The house: u 0..13.5, v -15.3..0. The ridge runs along u (gables north-west and south-east), so
    the road sees the long eave side; the terrace on the garage leans on the north-west gable (u -5..0)."""
    F = Frame((549.0, -978.9), (561.0, -985.1))
    U1, V1 = 13.5, -15.3
    EAVE, RIDGE = 349.6, 353.2
    ZLO, ZHI = 335.0, 358.0

    def outline(self):
        return shapely.box(-1.0, self.V1 - 1.0, self.U1 + 1.0, 1.0)

    def build(self, A, g):
        m, d, F = self.m, self.d, self.F
        U1, V1 = self.U1, self.V1
        rng = np.random.default_rng(549)
        zg = lambda u, v: g(*F.W(u, v, 0)[:2])
        P = lambda c: tint(c, PLASTER_MEAN)
        box = [(0, 0), (0, V1), (U1, V1), (U1, 0)]
        zmin = min(zg(u, v) for u, v in box) - 0.4
        g0 = max(zg(0, 0), zg(U1, 0))                       # the ground at the front (uphill side of the garden)
        fl = (g0 + 0.15, g0 + 2.95)                        # the two storeys
        # walls: a grey plinth, orange plaster above
        m.ring("mp_kit_stone", box, zmin, g0 + 0.15, (150, 146, 138))
        m.ring(PLASTER, box, g0 + 0.15, self.EAVE, P(ORANGE), tile=2.0)
        # the windows: front (road) with roller shutters, the gables, the back
        for z in fl:
            for u in (2.0, 5.2, 8.4, 11.5):
                d.picture("mp_kit_cut", u, 0.0, z + 0.85, 1.2, 1.5, "+v", A, "win")
                m.box("mp_kit_stone", u - 0.68, u + 0.68, 0.0, 0.12, z + 0.78, z + 0.85, (190, 188, 182))
            for u in (3.2, 9.8):
                d.picture("mp_kit_cut", u, V1, z + 0.85, 1.2, 1.5, "-v", A, "win")
        for v in (-3.5, -8.0, -12.0):
            d.picture("mp_kit_cut", U1, v, fl[1] + 0.85, 1.2, 1.5, "+u", A, "win")
            if zg(U1, v) < fl[0] + 0.3:
                d.picture("mp_kit_cut", U1, v, fl[0] + 0.85, 1.2, 1.5, "+u", A, "win")
        d.picture("mp_kit_cut", 0.0, -2.2, fl[1] + 0.05, 1.2, 2.3, "-u", A, "door")      # onto the terrace
        d.picture("mp_kit_cut", 0.0, -6.0, fl[1] + 0.85, 2.0, 1.5, "-u", A, "win_wide")
        d.picture("mp_kit_cut", 0.0, -11.0, fl[1] + 0.85, 1.2, 1.5, "-u", A, "win")
        # the roof: dark tiles, ridge along u, wide eaves
        m.gable_roof(0.0, U1, V1, 0.0, self.EAVE, self.RIDGE, ROOF_GREY, over=0.7, gable_col=ORANGE)
        zc = self.RIDGE - 0.9
        m.box(PLASTER, 9.4, 10.2, -5.6, -4.8, zc - 0.6, zc + 1.6, P(ORANGE))                       # chimney
        m.box("mp_kit_metal", 9.3, 10.3, -5.7, -4.7, zc + 1.6, zc + 1.7, (90, 90, 90))
        # ---- the garage + terrace on the north-west gable (u -5.2..0, v -9..0): grey concrete, glass blocks
        u0, v0 = -5.2, -9.0
        gz = min(zg(u0, 0.0), zg(u0, v0), zg(-0.5, 0.0))
        zt = fl[1] - 0.1                                    # the terrace floor (the upper storey)
        m.prism("mp_kit_stone", [(u0, 0.0), (u0, v0), (0.0, v0), (0.0, 0.0)], gz - 0.3, zt, (150, 150, 146),
                top_mat="mp_kit_stone", top_col=(170, 166, 160))
        d.picture("mp_kit_atlas", u0, -2.5, gz + 0.1, 2.4, 2.3, "-u", A, "blocks", off=0.03)
        d.picture("mp_kit_atlas", u0, -6.2, gz + 0.1, 2.6, 2.4, "-u", A, "garage", off=0.03)
        d.picture("mp_kit_atlas", -2.6, 0.0, gz + 0.6, 2.4, 1.6, "+v", A, "blocks", off=0.03)
        # the steel railing round the terrace
        W = F.W
        rail = [(u0 + 0.1, -0.1), (u0 + 0.1, v0 + 0.1), (-0.05, v0 + 0.1)]
        rail = [(-0.05, -0.1)] + rail[:1] + rail[1:]
        for a, b in zip(rail[:-1], rail[1:]):
            L = math.hypot(b[0] - a[0], b[1] - a[1])
            m.tube("mp_kit_metal", [W(a[0], a[1], zt + 1.0), W(b[0], b[1], zt + 1.0)], 0.025, (60, 62, 64), k=6)
            m.tube("mp_kit_metal", [W(a[0], a[1], zt + 0.5), W(b[0], b[1], zt + 0.5)], 0.015, (60, 62, 64), k=4)
            for t in np.linspace(0, 1, max(2, int(L / 1.2)) + 1):
                p = (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
                m.tube("mp_kit_metal", [W(p[0], p[1], zt), W(p[0], p[1], zt + 1.0)], 0.02, (60, 62, 64), k=4)
        # the pergola: four posts and dark wooden beams, a sloping roof of dark boards
        zp0, zp1 = zt + 2.5, zt + 2.85
        for (u, v) in ((u0 + 0.2, -0.2), (u0 + 0.2, v0 + 0.2), (-0.3, -0.2), (-0.3, v0 + 0.2)):
            m.box("mp_kit_bark", u - 0.08, u + 0.08, v - 0.08, v + 0.08, zt, zp0, WOOD_DARK)
        for v in np.linspace(v0 + 0.2, -0.2, 6):
            m.box("mp_kit_bark", u0 - 0.3, 0.0, v - 0.05, v + 0.05, zp0, zp0 + 0.18, WOOD_DARK)
        for u in (u0 + 0.2, -0.3):
            m.box("mp_kit_bark", u - 0.07, u + 0.07, v0 - 0.2, 0.2, zp0 - 0.2, zp0, WOOD_DARK)
        Pg = [W(u0 - 0.4, 0.4, zp0 + 0.2), W(u0 - 0.4, v0 - 0.4, zp0 + 0.2), W(0.0, v0 - 0.4, zp1), W(0.0, 0.4, zp1)]
        m.wtri("mp_kit_bark", [Pg[0], Pg[1], Pg[2]], WOOD_DARK, [(0, 0), (1, 0), (1, 1)])
        m.wtri("mp_kit_bark", [Pg[0], Pg[2], Pg[3]], WOOD_DARK, [(0, 0), (1, 1), (0, 1)])
        m.tri("mp_kit_bark", [Pg[0], Pg[2], Pg[1]], (0, 0, -1), [(0, 0), (1, 1), (1, 0)], WOOD_DARK)
        m.tri("mp_kit_bark", [Pg[0], Pg[3], Pg[2]], (0, 0, -1), [(0, 0), (0, 1), (1, 1)], WOOD_DARK)
        # ---- the garden in front (between the house and the road): thujas, round box hedges, a wire fence
        for (u, v, h) in ((3.0, 3.2, 4.2), (7.5, 4.0, 3.4), (11.5, 3.0, 2.6)):
            x, y = W(u, v, 0)[:2]
            z = g(x, y)
            m.tube("mp_kit_bark", [(x, y, z - 0.2), (x, y, z + 0.6)], 0.08, (90, 72, 56), k=5)
            for k in range(4):
                r = 0.75 * (1 - k / 4.5)
                m.blob("mp_kit_leaf", (x, y, z + 0.7 + k * h / 4.6), (r, r, h / 4.2), (44, 78, 44), rng, k=6)
        for (u, v, r) in ((1.0, 2.0, 0.8), (5.0, 2.3, 0.9), (9.5, 2.2, 0.7), (13.0, 1.8, 0.8), (-3.0, 2.0, 1.1)):
            x, y = W(u, v, 0)[:2]
            m.blob("mp_kit_leaf", (x, y, g(x, y) + r * 0.55), (r * 1.3, r * 1.1, r * 0.75), (70, 112, 50), rng)
        fz = lambda u, v: g(*W(u, v, 0)[:2])
        us = np.linspace(-4.5, 14.5, 9)
        for a, b in zip(us[:-1], us[1:]):
            for u in (a,):
                m.tube("mp_kit_metal", [W(u, 5.3, fz(u, 5.3) - 0.3), W(u, 5.3, fz(u, 5.3) + 1.1)], 0.025, (40, 90, 56), k=5)
            za, zb = fz(a, 5.3), fz(b, 5.3)
            Pq = [W(a, 5.3, za), W(b, 5.3, zb), W(b, 5.3, zb + 1.05), W(a, 5.3, za + 1.05)]
            n = np.array([*(-F.N), 0.0])
            m.quad("mp_kit_net", Pq, n, [(0, 0), ((b - a) / 1.0, 0), ((b - a) / 1.0, 1.0), (0, 1.0)], (255, 255, 255))


# ------------------------------------------------------------------ photo 7: the stairs up the bank
class Scala:
    """Concrete steps from the road edge up the bank on the right (north), east of where the guard rail starts."""
    ZLO, ZHI = 0.0, 0.0                                    # (the outlines of the pieces below cut nothing: z band empty)

    def __init__(self):
        p, dirn, left, w = road_frame(552.4)
        right = -left                                      # the bank is on the right going up (north)
        o = p[:2] + right * (w / 2 + 0.25)
        self.F = Frame(o, o + dirn)                        # u along the road (west), v ... see build
        self.right = right
        self.z0 = p[2]

    def outline(self):
        return shapely.box(-0.5, -0.5, 0.5, 0.5)

    def build(self, A, g):
        m, F = self.m, self.F
        # v points left of u (u = west): v is south; the stairs climb to -v (north)
        top = g(*F.W(0.6, -4.2, 0)[:2])
        rise = max(0.6, top - self.z0)
        n = int(math.ceil(rise / 0.17))
        h = rise / n
        run = 3.6 / n
        for i in range(n):
            v1 = -i * run
            m.box("mp_kit_stone", -0.6, 0.6, v1 - run, v1, self.z0 - 0.3, self.z0 + (i + 1) * h, (168, 166, 160),
                  skip=("-z",))
        for s in (-0.68, 0.68):                            # the handrail on the left side going up
            pass
        W = F.W
        pts = [W(0.72, 0.0, self.z0 + 0.9), W(0.72, -n * run, self.z0 + rise + 0.9)]
        m.tube("mp_kit_metal", pts, 0.025, (70, 72, 74), k=6)
        for t in np.linspace(0, 1, 4):
            v = -t * n * run
            z = self.z0 + t * rise
            m.tube("mp_kit_metal", [W(0.72, v, z - 0.1), W(0.72, v, z + 0.9)], 0.02, (70, 72, 74), k=5)


# ------------------------------------------------------------------ photo 8: Via Piánca, the plaque, the fences
# the top of the retaining wall over the lane, from the junction east (level wall tops, the road side of the top)
WALL_TOP = np.array([[460.1, -963.1, 352.5], [461.3, -966.6, 353.3], [462.5, -968.9, 353.3], [465.5, -971.5, 353.9],
                     [467.7, -972.4, 353.9], [472.9, -973.1, 353.9], [477.9, -973.7, 354.5], [483.0, -974.4, 355.0],
                     [487.7, -975.0, 355.6], [492.8, -976.1, 356.4], [497.1, -976.9, 356.6], [500.8, -977.6, 356.3],
                     [504.8, -979.2, 354.8]])
# the guard rail on the north side of the junction stretch (forest file italy_guardrails_basic)
RAIL = np.array([[441.6, -947.1], [446.5, -949.6], [451.5, -952.1], [456.5, -954.6], [461.5, -956.9], [466.7, -959.0],
                 [472.0, -960.6], [477.4, -961.8], [481.7, -962.4]])


class Ronchetti:
    F = Frame((0.0, 0.0), (1.0, 0.0))
    ZLO, ZHI = 0.0, 0.0

    def outline(self):
        return shapely.box(464.0, -966.0, 466.0, -964.0)

    def build(self, A, g):
        m, d = self.m, self.d
        rng = np.random.default_rng(466)
        # the concrete face of the wall at the junction: a slab 0.12 m thick in front of the stone wall, out 0.35 m
        face = WALL_TOP[:6]
        zl = 349.4                                         # the lane at the foot of the wall
        segs = []
        for a, b in zip(face[:-1], face[1:]):
            e = b[:2] - a[:2]
            L = np.linalg.norm(e)
            e = e / L
            out = np.array([-e[1], e[0]])                  # to the left of the line going south-east: the lane side
            segs.append((a[:2] + out * 0.35, b[:2] + out * 0.35, a[2] - 0.05, b[2] - 0.05, out, L))
        s0 = 0.0
        for (pa, pb, za, zb, out, L) in segs:
            n = np.array([out[0], out[1], 0.0])
            for (q0, q1, off) in ((pa, pb, 0.0), (pa, pb, -0.12)):
                pass
            P = [(*pa, zl - 0.3), (*pb, zl - 0.3), (*pb, zb), (*pa, za)]
            m.quad(f"mp_{GROUP}_concrete", P, n, [(s0 / 3, (zl - 0.3) / 3), ((s0 + L) / 3, (zl - 0.3) / 3),
                                               ((s0 + L) / 3, zb / 3), (s0 / 3, za / 3)], (255, 255, 255))
            ba, bb = pa - out * 0.12, pb - out * 0.12
            m.quad(f"mp_{GROUP}_concrete", [(*pa, za), (*pb, zb), (*bb, zb), (*ba, za)], (0, 0, 1),
                   [(0, 0), (L / 3, 0), (L / 3, 0.04), (0, 0.04)], (170, 166, 156))
            s0 += L
        # the plaque and the street plate on the face, between the 2nd and 3rd top points
        pa, pb, za, zb, out, L = segs[1]
        c = (pa + pb) / 2 + out * 0.03
        e = (pb - pa) / L
        right = -e                                          # seen from the lane (facing `out`), right is west
        z0 = min(za, zb) - 1.35                             # near the top, as in the photo
        Pq = [(*(c - right * 0.65), z0), (*(c + right * 0.65), z0), (*(c + right * 0.65), z0 + 0.78),
              (*(c - right * 0.65), z0 + 0.78)]
        d.quad("mp_kit_atlas", Pq, (out[0], out[1], 0), A.uv("plaque"), (255, 255, 255))
        pa, pb, za, zb, out, L = segs[2]
        c = pa + (pb - pa) * 0.35 + out * 0.03
        right = -(pb - pa) / L
        z0 = min(za, zb) - 0.55
        Pq = [(*(c - right * 0.3), z0), (*(c + right * 0.3), z0), (*(c + right * 0.3), z0 + 0.18),
              (*(c - right * 0.3), z0 + 0.18)]
        d.quad("mp_kit_atlas", Pq, (out[0], out[1], 0), A.uv("via"), (255, 255, 255))
        # the log fence (staccionata) on the wall top: round posts every ~2 m, three rails of split logs
        line = WALL_TOP[:, :2]
        Ls = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
        ss = np.linspace(0.3, Ls[-1] - 0.3, int(Ls[-1] / 2.1) + 1)
        P = np.stack([np.interp(ss, Ls, line[:, 0]), np.interp(ss, Ls, line[:, 1])], -1)
        # set back 0.2 m from the road side of the top (onto the wall, the lane side is the other way)
        tg = np.gradient(P, axis=0)
        tg /= np.linalg.norm(tg, axis=1)[:, None]
        back = np.stack([-tg[:, 1], tg[:, 0]], -1)          # left of east = south: the slope above
        P = P + back * 0.2
        Z = np.interp(ss, Ls, WALL_TOP[:, 2])
        for p, z in zip(P, Z):
            col = tuple(int(c * (0.85 + 0.25 * rng.random())) for c in LOG)
            m.tube("mp_kit_bark", [(p[0], p[1], z - 0.1), (p[0], p[1], z + 1.15)], 0.07, col, k=6)
        for zr in (0.35, 0.68, 1.0):
            pts = [(p[0], p[1], z + zr + 0.03 * rng.standard_normal()) for p, z in zip(P, Z)]
            for a, b in zip(pts[:-1], pts[1:]):
                m.tube("mp_kit_bark", [a, b], 0.055, LOG, k=6)
        # the wire net fence behind the guard rail on the north side: galvanised posts every 2.5 m, 2.0 m of mesh
        Lr = np.r_[0, np.cumsum(np.linalg.norm(np.diff(RAIL, axis=0), axis=1))]
        ss = np.linspace(0, Lr[-1], int(Lr[-1] / 2.5) + 1)
        P = np.stack([np.interp(ss, Lr, RAIL[:, 0]), np.interp(ss, Lr, RAIL[:, 1])], -1)
        tg = np.gradient(P, axis=0)
        tg /= np.linalg.norm(tg, axis=1)[:, None]
        outn = np.stack([tg[:, 1], -tg[:, 0]], -1)          # right of the line going east: north, away from the road
        P = P + outn * 0.55
        _, zr, _ = road_near(P[:, 0], P[:, 1])
        Z = np.maximum(zr - 0.1, np.array([g(*p) for p in P]) - 0.6)
        for p, z in zip(P, Z):
            m.tube("mp_kit_metal", [(p[0], p[1], z - 0.2), (p[0], p[1], z + 2.05)], 0.03, GALV, k=6)
        for i in range(len(P) - 1):
            a, b, za, zb = P[i], P[i + 1], Z[i], Z[i + 1]
            L = np.linalg.norm(b - a)
            Q = [(*a, za + 0.05), (*b, zb + 0.05), (*b, zb + 2.0), (*a, za + 2.0)]
            u0, v0, u1, v1 = A.cells["net"]
            k = L / 0.9
            cell = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
            for j in range(int(math.ceil(k))):                  # one atlas cell per 0.9 m x 2 m (the cell is not tiled)
                t0, t1 = j / k, min(1.0, (j + 1) / k)
                pa, pb = a + (b - a) * t0, a + (b - a) * t1
                zA, zB = za + (zb - za) * t0, za + (zb - za) * t1
                fr = (t1 - t0) * k
                uv = [(u0, v0), (u0 + (u1 - u0) * fr, v0), (u0 + (u1 - u0) * fr, v1), (u0, v1)]
                d.quad("mp_kit_net", [(*pa, zA + 0.05), (*pb, zB + 0.05), (*pb, zB + 2.0), (*pa, zA + 2.0)],
                       (outn[i][0], outn[i][1], 0), uv, (255, 255, 255))
            m.tube("mp_kit_metal", [Q[3], Q[2]], 0.02, GALV, k=5)


# ------------------------------------------------------------------ photo 9: the ferns on the bank
class Felci:
    """Fern clumps over the uphill (left) bank of the wood stretch, x 285..445: from 0.7 m off the asphalt edge to
    9 m, where the ground rises from the road (a bank, not the meadow or a garden), off the walls, not on rock."""
    F = Frame((0.0, 0.0), (1.0, 0.0))
    ZLO, ZHI = 0.0, 0.0
    X0, X1 = 285.0, 445.0

    def outline(self):
        return shapely.box(359.0, -896.0, 361.0, -894.0)

    def build(self, A, g):
        from scipy.spatial import cKDTree
        d = self.d
        rng = np.random.default_rng(9)
        pts = []
        for x in np.arange(self.X1, self.X0, -0.6):
            p, dirn, left, w = road_frame(x)
            for off in np.arange(w / 2 + 0.7, w / 2 + 9.0, 0.6):
                q = p[:2] + left * off + dirn * rng.uniform(-0.4, 0.4) + left * rng.uniform(-0.3, 0.3)
                pts.append((q[0], q[1], p[2], off - w / 2))
        pts = np.array(pts)
        box = (pts[:, 0].min() - 5, pts[:, 1].min() - 5, pts[:, 0].max() + 5, pts[:, 1].max() + 5)
        S = Surface(g, box, groups=("level_objects/terrain_skin",))
        z = S(pts[:, 0], pts[:, 1])
        dist, zr, hw = road_near(pts[:, 0], pts[:, 1])
        keep = dist > hw + 0.6                              # off the asphalt of the Cantonale
        rise = z - zr
        keep &= (rise > -0.3) & (rise < 2.2 + 1.3 * (dist - hw))   # the bank above the road
        # the slope from the surface around: no ferns on rock faces (over 62 degrees)
        e = 0.6
        zx = S(pts[:, 0] + e, pts[:, 1]) - S(pts[:, 0] - e, pts[:, 1])
        zy = S(pts[:, 0], pts[:, 1] + e) - S(pts[:, 0], pts[:, 1] - e)
        slope = np.degrees(np.arctan(np.hypot(zx, zy) / (2 * e)))
        keep &= slope < 62
        W = wall_points(box)
        if len(W):
            dw, _ = cKDTree(W).query(pts[:, :2])
            keep &= dw > 0.9
        keep &= rng.random(len(pts)) < 0.85
        self.count = int(keep.sum())
        print(f"{GROUP}: {self.count} fern clumps on the bank (of {len(pts)} spots)", flush=True)
        for (x, y), zz in zip(pts[keep, :2], z[keep]):
            self.clump(d, A, x, y, zz - 0.05, rng)

    @staticmethod
    def clump(d, A, x, y, z, rng):
        n = int(rng.integers(8, 13))
        L0 = rng.uniform(0.8, 1.35)
        tint_ = tuple(int(c) for c in np.clip(np.array([255, 255, 255]) * rng.uniform(0.75, 1.05, 3) * [0.95, 1, 0.9], 0, 255))
        cell = f"frond{int(rng.integers(0, 3))}"
        u0, v0, u1, v1 = A.cells[cell]
        a0 = rng.uniform(0, 2 * math.pi)
        for i in range(n):
            az = a0 + 2 * math.pi * i / n + rng.uniform(-0.25, 0.25)
            L = L0 * rng.uniform(0.75, 1.15)
            hw = 0.17 * L
            dh = np.array([math.cos(az), math.sin(az)])
            side = np.array([-dh[1], dh[0]])
            # the frond's line: starts steep (70 deg), arches over and droops at the tip (-20 deg)
            el0 = math.radians(rng.uniform(55, 78))
            st = 4
            P, h, r = [np.array([x, y, z])], 0.0, 0.0
            for k in range(st):
                el = el0 + (math.radians(-25) - el0) * (k + 0.5) / st
                r += L / st * math.cos(el)
                h += L / st * math.sin(el)
                P.append(np.array([x + dh[0] * r, y + dh[1] * r, z + h]))
            for k in range(st):
                a, b = P[k], P[k + 1]
                ta, tb = k / st, (k + 1) / st
                wa = hw * (0.35 if k == 0 else 1.0)
                wb = hw * (1.0 if k < st - 1 else 0.3)
                tilt = np.array([0, 0, 0.18])                  # the pinnae droop a little across the frond
                Q = [a - np.r_[side * wa, 0] - tilt * wa, a + np.r_[side * wa, 0] - tilt * wa,
                     b + np.r_[side * wb, 0] - tilt * wb, b - np.r_[side * wb, 0] - tilt * wb]
                uv = [(u0, v0 + (v1 - v0) * ta), (u1, v0 + (v1 - v0) * ta), (u1, v0 + (v1 - v0) * tb),
                      (u0, v0 + (v1 - v0) * tb)]
                d.quad("mp_kit_fern", Q, (0, 0, 1), uv, tint_)


BUILDINGS = (CasaArancione, Ronchetti, Felci)   # the stairs (Scala) were removed at michi's request


def salita_bosco_step(root, report=None):
    global ROOT
    ROOT = root
    return kit.run_step(GROUP, BUILDINGS, textures, root, report, mats=materials)
