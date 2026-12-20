"""The stretch from the Magliasina bridge to the road up to Pura, modelled by hand from michi's motorbike photos
(v3.4, 2026-12-19, "modella manualmente tutto quello che puoi, case, cespugli, ringhiere, cartelli"; photos 1-3 of
the ride Magliaso - Beride, group 1 of 4).

Photo 1, the Via Cantonale at the north-east end of the Magliasina bridge, towards Caslano: the galvanised double
box-beam guard rails on both edges of the deck (the right one with its end sloping down to the bike plaza), two orange
flexible delineators in front of that end, the granite bollard on the plaza, and at the far end the town sign post
(50 limit, CASLANO, the small energy-town plate, a brown tourist arrow).

Photo 2, the junction north of the roundabout where the road to Pura leaves: the corner pastry shop (parody
PASTICCERIA G. SOLARO: cream plaster, brown roller shutter under a striped valance, the balcony with flower boxes,
concrete planters), the pink house with grey shutters and the grey cornice under its hipped roof, the low stone wall
and the hedge beside it, the white direction sign Arosio / Astano / Novaggio / Pura, the old white farmhouse (rustico)
with its dark shutters, chimneys and the asbestos-removal board, the black-and-yellow bollards along the forecourt.

Photo 3, up the road to Pura: the builder's site fence along the left edge (orange net panels and white banners of a
parody firm EVC), the bus stop sign on each side, the glass shelter on the right, the yellow zigzags of the stop on
the left lane (the right lane's are in the level already, stop_paint).

The outlines and heights of the three houses come from the level's swissBUILDINGS3D shapes (a 0.25 m height probe),
the rest from the photos. Business names are parodies (michi's rule, 2026-12-18).

A finishing step (after croce_bedigliora); alone: python build_level.py --finish magliasina_caslano.
Not idempotent: it refuses a level that has the shape already.
"""
import json, math
import numpy as np
import shapely
from PIL import Image, ImageDraw
import bng
import optimize_level
import case_kit as kit
from case_kit import Frame, tint, PLASTER, PLASTER_MEAN, TEGOLE_MEAN

GROUP = "magliasina_caslano"
BOX = (690.0, -1140.0, 830.0, -1040.0)          # the window of the road tops read for the heights
TOP_KEYS = ("asphalt", "sidewalk", "hard_", "island", "sett", "cobble", "ponte", "deck", "walk", "kerb")

CREAM = (232, 214, 168)          # the pastry shop's plaster
PINK = (214, 150, 142)
GREY_SHUT = (112, 124, 136)
CORNICE = (150, 150, 148)
WHITE_P = (238, 236, 228)        # the rustico's whitewash
BROWN_SHUT = (92, 60, 42)
TILE = (118, 84, 68)
GALV = (176, 180, 182)           # galvanised steel
GRANITE = (172, 170, 166)
ORANGE = (232, 96, 34)
YELLOW = (232, 192, 26)
BLACK = (34, 34, 34)
HEDGE = (52, 86, 44)
STONE = (150, 140, 124)


# ------------------------------------------------------------------ the ground: road tops over the terrain
class Tops:
    """The highest up face of the paved meshes (roads, pavements, the bridge decks) at (x, y), 0.25 m grid;
    the terrain where there is none."""

    def __init__(self, zi, g, box=BOX, cell=0.25):
        self.g, self.c = g, cell
        self.x0, self.y0, x1, y1 = box
        nx, ny = int((x1 - self.x0) / cell) + 1, int((y1 - self.y0) / cell) + 1
        Z = np.full((ny, nx), np.nan)
        gx, gy = self.x0 + np.arange(nx) * cell, self.y0 + np.arange(ny) * cell
        for f in zi.namelist():
            if not f.endswith("items.level.json") or not ("/MissionGroup/roads/" in f or "/props/ponte_magliaso/" in f):
                continue
            for l in zi.read(f).decode("utf-8").splitlines():
                if not l.strip():
                    continue
                o = json.loads(l)
                sn = o.get("shapeName", "").lstrip("/")
                if o.get("class") != "TSStatic" or sn not in zi.NameToInfo or not sn.endswith(".dae"):
                    continue
                pos = np.asarray(o.get("position", [0, 0, 0]), float)
                if abs(pos[0] - (self.x0 + x1) / 2) > 700 or abs(pos[1] - (self.y0 + y1) / 2) > 700:
                    continue
                r = optimize_level.parse(zi.read(sn).decode("utf-8"))
                V = r[0] + pos
                inb = (V[:, 0] > self.x0) & (V[:, 0] < x1) & (V[:, 1] > self.y0) & (V[:, 1] < y1)
                if not inb.any():
                    continue
                for mat, idx in r[4]:
                    if not any(k in mat for k in TOP_KEYS) or "paint" in mat:
                        continue
                    T = idx[:, 0].reshape(-1, 3)
                    T = T[inb[T].all(1)]
                    for a, b, c in V[T]:
                        n = np.cross(b - a, c - a)
                        if n[2] < 0.7 * np.linalg.norm(n):
                            continue
                        j0, j1 = np.searchsorted(gx, min(a[0], b[0], c[0])), np.searchsorted(gx, max(a[0], b[0], c[0]), "right")
                        i0, i1 = np.searchsorted(gy, min(a[1], b[1], c[1])), np.searchsorted(gy, max(a[1], b[1], c[1]), "right")
                        if j1 <= j0 or i1 <= i0:
                            continue
                        X, Y = np.meshgrid(gx[j0:j1], gy[i0:i1])
                        v0, v1 = b - a, c - a
                        d = v0[0] * v1[1] - v0[1] * v1[0]
                        if abs(d) < 1e-9:
                            continue
                        px, py = X - a[0], Y - a[1]
                        u = (px * v1[1] - py * v1[0]) / d
                        w = (v0[0] * py - v0[1] * px) / d
                        ins = (u >= -1e-6) & (w >= -1e-6) & (u + w <= 1 + 1e-6)
                        z = a[2] + u * v0[2] + w * v1[2]
                        sub = Z[i0:i1, j0:j1]
                        sub[ins] = np.fmax(sub[ins], z[ins])
        self.Z = Z

    def __call__(self, x, y):
        j, i = int(round((x - self.x0) / self.c)), int(round((y - self.y0) / self.c))
        if 0 <= i < self.Z.shape[0] and 0 <= j < self.Z.shape[1]:
            sub = self.Z[max(i - 1, 0):i + 2, max(j - 1, 0):j + 2]
            if np.isfinite(sub).any():
                return float(np.nanmax(sub))
        return float(self.g(x, y))


TOPS = None      # set by the step before the buildings are built


def Z(x, y):
    return TOPS(x, y)


# ------------------------------------------------------------------ helpers in world coordinates
def merge(dst, src):
    for mat, L in src.parts.items():
        D = dst.parts.setdefault(mat, ([], [], [], []))
        for k in range(4):
            D[k].extend(L[k])


def seg_frame(p0, p1):
    """A frame with u from p0 to p1 and v to its left."""
    return Frame(p0, p1)


def facing_frame(p, f):
    """A frame at p whose +v points along the horizontal direction f (a picture '+v' faces f)."""
    f = np.asarray(f, float) / np.linalg.norm(f)
    return Frame(p, np.asarray(p, float) + np.array([f[1], -f[0]]))


def offset_line(pts, d):
    """A polyline moved d m to its left."""
    P = np.asarray(pts, float)
    out = []
    for i in range(len(P)):
        a, b = P[max(i - 1, 0)], P[min(i + 1, len(P) - 1)]
        t = (b - a) / np.linalg.norm(b - a)
        out.append(P[i] + d * np.array([-t[1], t[0]]))
    return np.array(out)


def smooth_line(P, m):
    """A polyline sampled every ~0.5 m, smoothed by a running mean over m metres (ends held)."""
    P = np.asarray(P, float)
    k = max(int(m / 0.5) // 2, 1)
    Q = np.r_[np.repeat(P[:1], k, 0), P, np.repeat(P[-1:], k, 0)]
    c = np.cumsum(np.r_[np.zeros((1, 2)), Q], axis=0)
    out = (c[2 * k + 1:] - c[:-2 * k - 1]) / (2 * k + 1)
    out[0], out[-1] = P[0], P[-1]
    return out


def fence_z(P):
    """Ground heights at the posts of a fence, a running median then mean over 3 posts: the panels follow the slope
    of the verge, not each bump of it."""
    z = np.array([Z(*p) for p in P], float)
    if len(z) < 3:
        return z
    med = np.r_[z[0], [np.median(z[i - 1:i + 2]) for i in range(1, len(z) - 1)], z[-1]]
    return np.r_[med[0], (med[:-2] + med[1:-1] + med[2:]) / 3, med[-1]]


def resample(pts, step):
    P = np.asarray(pts, float)
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    n = max(int(round(L[-1] / step)), 1)
    s = np.linspace(0, L[-1], n + 1)
    return np.c_[np.interp(s, L, P[:, 0]), np.interp(s, L, P[:, 1])]


def guard_rail(m, pts, start_end=True, finish_end=False, post_step=2.0):
    """The double box-beam guard rail of the photos along world xy pts (the road on the left of the line's
    direction... either side: the beams stand on the line, the posts 0.12 m behind on the right)."""
    P = resample(pts, post_step)
    for i in range(len(P) - 1):
        a, b = P[i], P[i + 1]
        za, zb = Z(*a), Z(*b)
        z = min(za, zb)
        s = kit.Mesh(seg_frame(a, b))
        L = float(np.linalg.norm(b - a))
        for z0 in (0.46, 0.76):                             # the two beams, 14 x 10 cm
            s.box("mp_kit_metal", -0.01, L + 0.01, -0.05, 0.05, z + z0, z + z0 + 0.14, GALV)
        s.box("mp_kit_metal", -0.04, 0.04, -0.22, -0.10, z - 0.2, z + 0.92, GALV)     # the post, behind the beams
        s.box("mp_kit_metal", -0.03, 0.03, -0.10, -0.05, z + 0.5, z + 0.86, GALV)     # its bracket
        merge(m, s)
    zl = Z(*P[-1])
    s = kit.Mesh(seg_frame(P[-2], P[-1]))
    L = float(np.linalg.norm(P[-1] - P[-2]))
    s.box("mp_kit_metal", L - 0.04, L + 0.04, -0.22, -0.10, zl - 0.2, zl + 0.92, GALV)
    merge(m, s)
    for end, inward in ((start_end, (P[0], P[1])), (finish_end, (P[-1], P[-2]))):
        if not end:
            continue
        a, b = inward
        t = (a - b) / np.linalg.norm(a - b)
        foot = a + 2.6 * t                                  # the end slopes down to a foot plate 2.6 m out
        za, zf = Z(*a), Z(*foot)
        for z0 in (0.46, 0.76):
            A = np.array([*a, za + z0 + 0.07])
            B = np.array([*foot, zf + 0.12])
            m.tube("mp_kit_metal", [A, B], 0.065, GALV, k=4)
        f = kit.Mesh(seg_frame(foot, foot + t))
        f.box("mp_kit_metal", -0.2, 0.25, -0.18, 0.18, zf - 0.05, zf + 0.04, (120, 122, 124))
        merge(m, f)


def bollard(m, x, y, h=1.0, r=0.06, top=YELLOW, band=BLACK, bands=5):
    z = Z(x, y)
    for k in range(bands):
        z0, z1 = z - 0.05 + k * h / bands, z - 0.05 + (k + 1) * h / bands
        m.tube("mp_kit_metal", [(x, y, z0), (x, y, z1)], r, band if k % 2 == 0 else top, k=8)
    m.tube("mp_kit_metal", [(x, y, z + h - 0.05), (x, y, z + h)], r * 0.6, band, k=8)


def delineator(m, x, y):
    """An orange flexible post with two white bands on a round foot."""
    z = Z(x, y)
    m.tube("mp_kit_metal", [(x, y, z), (x, y, z + 0.04)], 0.16, ORANGE, k=10)
    cuts = [(0.04, 0.68, ORANGE), (0.68, 0.76, (240, 240, 240)), (0.76, 0.84, ORANGE), (0.84, 0.92, (240, 240, 240)),
            (0.92, 1.0, ORANGE)]
    for z0, z1, c in cuts:
        m.tube("mp_kit_metal", [(x, y, z + z0), (x, y, z + z1)], 0.045, c, k=8)


def granite_bollard(m, x, y, rng):
    z = Z(x, y)
    m.tube("mp_kit_stone", [(x, y, z - 0.1), (x, y, z + 0.72)], 0.21, GRANITE, k=12)
    m.blob("mp_kit_stone", (x, y, z + 0.72), (0.21, 0.21, 0.14), GRANITE, rng, k=6)


def pole(m, x, y, h, r=0.04, col=(150, 152, 154)):
    z = Z(x, y)
    m.tube("mp_kit_metal", [(x, y, z - 0.1), (x, y, z + h)], r, col, k=8)
    return z


def sign(d, A, p, facing, z0, w, h, cell, back="sign_back", mat="mp_kit_atlas", off=0.05):
    """A plate on a pole: the picture facing `facing`, a grey back."""
    s = kit.Mesh(facing_frame(p, facing))
    s.picture(mat, 0.0, off, z0, w, h, "+v", A, cell, off=0.0)
    if back:
        s.picture(mat, 0.0, off - 0.01, z0, w, h, "-v", A, back, off=0.0)
    merge(d, s)


def hedge(m, pts, rng, step=0.9, h=1.4, w=0.7, base=0.0):
    for p in resample(pts, step):
        z = Z(*p) + base
        r = (w * (0.9 + 0.2 * rng.random()), w * (0.9 + 0.2 * rng.random()), h * 0.55)
        m.blob("mp_kit_leaf", (p[0], p[1], z + h * 0.5), r, tuple(int(c * (0.9 + 0.2 * rng.random())) for c in HEDGE), rng)


def flat_strip(d, pts, w, col, lift=0.025, mat="mp_kit_stone"):
    """A painted line of width w along world xy pts, on the road top."""
    P = np.asarray(pts, float)
    for a, b in zip(P[:-1], P[1:]):
        t = (b - a) / np.linalg.norm(b - a)
        n = np.array([-t[1], t[0]]) * w / 2
        Q = [a - n, b - n, b + n, a + n]
        W3 = [np.array([q[0], q[1], Z(*q) + lift]) for q in Q]
        d.quad(mat, W3, (0, 0, 1), [(0, 0), (1, 0), (1, 1), (0, 1)], col)


def zigzag(d, axis_pts, s0, s1, lat0, lat1, teeth=6, col=YELLOW):
    """The yellow zigzag of a bus stop along a road axis, between lateral offsets lat0 and lat1 (left +)."""
    P = np.asarray(axis_pts, float)
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]

    def at(s, lat):
        x, y = np.interp(s, L, P[:, 0]), np.interp(s, L, P[:, 1])
        k = min(max(np.searchsorted(L, s) - 1, 0), len(P) - 2)
        t = (P[k + 1] - P[k]) / np.linalg.norm(P[k + 1] - P[k])
        return np.array([x, y]) + lat * np.array([-t[1], t[0]])

    pts = [at(s0 + (s1 - s0) * i / (2 * teeth), lat0 if i % 2 == 0 else lat1) for i in range(2 * teeth + 1)]
    flat_strip(d, pts, 0.12, col)
    flat_strip(d, [at(s0, lat0), at(s1, lat0)], 0.12, col)     # the line along the kerb


# ------------------------------------------------------------------ textures
def textures():
    rng = np.random.default_rng(1219)
    A = kit.dr.Atlas(2048)
    font = kit.font
    # --- windows (100 px / m)
    A.put("win_cream", kit.window(120, 140, rng, frame=(70, 60, 52)))                      # 1.2 x 1.4
    A.put("win_pink", kit.shuttered(kit.window(110, 150, rng), 55, GREY_SHUT))              # 2.2 x 1.5
    A.put("win_pink_s", kit.shuttered(kit.window(90, 120, rng, panes=2), 45, GREY_SHUT))    # 1.8 x 1.2
    A.put("win_rust", kit.shuttered(kit.window(80, 100, rng, panes=2), 40, BROWN_SHUT))     # 1.6 x 1.0
    im = Image.new("RGBA", (80, 100), (40, 34, 30, 255))                                   # a dark opening
    ImageDraw.Draw(im).rectangle([0, 0, 79, 99], outline=(90, 80, 70), width=5)
    A.put("hole", im)
    A.put("bdoor", kit.window(110, 230, rng, frame=(70, 60, 52), panes=4))                 # balcony door 1.1 x 2.3
    # --- the pastry shop: roller shutter 2.6 x 2.6, door, sign, valance, balcony panel
    im = Image.new("RGBA", (260, 260), (110, 84, 60, 255))
    d = ImageDraw.Draw(im)
    for y in range(0, 260, 7):
        d.line([(0, y), (259, y)], fill=(86, 64, 46), width=2)
    d.rectangle([0, 0, 259, 259], outline=(150, 140, 126), width=6)
    A.put("rollo", im)
    im = Image.new("RGBA", (100, 220), (48, 44, 42, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([12, 14, 88, 110], fill=(70, 64, 60))
    d.rectangle([12, 122, 88, 206], fill=(70, 64, 60))
    d.ellipse([78, 112, 86, 120], fill=(190, 180, 150))
    A.put("door_dark", im)
    A.put("solaro", kit.letters("PASTICCERIA G. SOLARO", 900, 70, CREAM + (255,), (92, 66, 40), kit.SERIF, 52,
                                spacing=4))
    im = Image.new("RGBA", (320, 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for i, x in enumerate(range(0, 320, 20)):
        d.rectangle([x, 0, x + 19, 28], fill=(196, 160, 110, 255) if i % 2 else (236, 222, 190, 255))
        d.pieslice([x, 18, x + 19, 38], 0, 180, fill=(196, 160, 110, 255) if i % 2 else (236, 222, 190, 255))
    A.put("valance", im)
    im = Image.new("RGBA", (340, 100), (226, 222, 210, 255))
    d = ImageDraw.Draw(im)
    for x in range(0, 340, 17):
        d.line([(x, 0), (x, 99)], fill=(200, 196, 184), width=2)
    d.rectangle([0, 0, 339, 99], outline=(170, 166, 156), width=5)
    A.put("bal_panel", im)
    # --- signs
    im = Image.new("RGBA", (220, 150), (250, 250, 250, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 219, 149], outline=(40, 40, 40), width=4)
    f = font(kit.INTER_B, 28)
    for i, t in enumerate(("Arosio", "Astano", "Novaggio", "Pura")):
        d.text((14, 10 + 34 * i), t, font=f, fill=(20, 20, 20))
    d.line([(168, 36), (200, 36)], fill=(20, 20, 20), width=6)
    d.polygon([(200, 26), (212, 36), (200, 46)], fill=(20, 20, 20))
    A.put("arosio", im)
    im = Image.new("RGBA", (120, 120), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([0, 0, 119, 119], fill=(210, 30, 36, 255))
    d.ellipse([14, 14, 105, 105], fill=(250, 250, 250, 255))
    kit.ctext(d, (0, 0, 120, 120), "50", font(kit.INTER_BL, 54), (20, 20, 20))
    A.put("limit50", im)
    im = Image.new("RGBA", (120, 120), (0, 0, 0, 0))
    ImageDraw.Draw(im).ellipse([0, 0, 119, 119], fill=(150, 152, 154, 255))
    A.put("disc_back", im)
    A.put("sign_back", Image.new("RGBA", (16, 16), (150, 152, 154, 255)))
    im = kit.letters("Caslano", 220, 100, (24, 88, 170, 255), (250, 250, 250), kit.INTER_B, 42, outline=(250, 250, 250))
    A.put("caslano", im)
    im = Image.new("RGBA", (120, 70), (250, 250, 250, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 119, 69], outline=(60, 60, 60), width=3)
    d.rectangle([8, 8, 111, 40], fill=(40, 110, 170))
    d.text((10, 46), "Città dell'energia", font=font(kit.INTER_B, 11), fill=(40, 40, 40))
    A.put("energia", im)
    im = Image.new("RGBA", (50, 90), (120, 60, 34, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 49, 89], outline=(250, 250, 250), width=3)
    d.line([(25, 75), (25, 30), (36, 20)], fill=(250, 250, 250), width=5)
    d.polygon([(30, 14), (42, 12), (40, 26)], fill=(250, 250, 250))
    A.put("tourist", im)
    # the bus stop plate: yellow head, white timetable panel
    im = Image.new("RGBA", (90, 120), (248, 248, 244, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 89, 44], fill=(246, 200, 24))
    kit.ctext(d, (0, 0, 90, 44), "H", font(kit.INTER_BL, 34), (24, 110, 60))
    for k in range(6):
        d.line([(10, 54 + 10 * k), (80, 54 + 10 * k)], fill=(90, 90, 90), width=2)
    d.rectangle([0, 0, 89, 119], outline=(120, 120, 120), width=3)
    A.put("busstop", im)
    # --- the builder's fence: orange net (cut-out), white banners of a parody firm
    im = Image.new("RGBA", (350, 200), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for x in range(0, 350, 9):
        d.line([(x, 0), (x, 199)], fill=(240, 104, 36, 255), width=3)
    for y in range(0, 200, 7):
        d.line([(0, y), (349, y)], fill=(240, 104, 36, 255), width=2)
    d.rectangle([0, 0, 349, 199], outline=(220, 90, 30, 255), width=5)
    A.put("net", im)
    for k, title in enumerate(("EVC", "EVC")):
        im = Image.new("RGBA", (350, 200), (246, 244, 240, 255))
        d = ImageDraw.Draw(im)
        d.polygon([(40, 70), (110, 30), (180, 70)], outline=(60, 60, 60))
        d.rectangle([60, 70, 160, 140], fill=(150, 108, 70))
        d.text((70, 80), title, font=font(kit.INTER_BL, 44), fill=(40, 40, 40))
        lines = ("Bonifica amianto", "Montaggio prefabbricati", "Edilizia privata", "Edilizia pubblica",
                 "Ristrutturazioni", "Opere civili", "Pavimentazioni")
        for i, t in enumerate(lines):
            d.text((196, 30 + 20 * i), "- " + t, font=font(kit.INTER_B, 13), fill=(60, 60, 60))
        d.rectangle([0, 0, 349, 199], outline=(200, 196, 190), width=4)
        A.put(f"banner{k}", im)
    im = Image.new("RGBA", (320, 80), (246, 244, 240, 255))
    d = ImageDraw.Draw(im)
    d.text((10, 8), "BONIFICA AMIANTO", font=font(kit.INTER_BL, 26), fill=(50, 50, 50))
    d.text((10, 46), "EVC  -  impresa costruzioni", font=font(kit.INTER_B, 16), fill=(120, 80, 50))
    d.rectangle([0, 0, 319, 79], outline=(80, 80, 80), width=3)
    A.put("amianto", im)
    # --- the shelter's glass (light, with a few reflections) and its timetable box
    im = Image.new("RGBA", (200, 220), (190, 206, 214, 110))
    d = ImageDraw.Draw(im)
    for k in range(4):
        x = int(rng.integers(0, 200))
        d.line([(x, 0), (x + 60, 220)], fill=(240, 246, 250, 150), width=6)
    d.rectangle([0, 0, 199, 219], outline=(90, 96, 100, 255), width=5)
    A.put("glass", im)
    im = Image.new("RGBA", (100, 140), (250, 250, 250, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 99, 139], outline=(40, 40, 40), width=4)
    for k in range(10):
        d.line([(10, 14 + 12 * k), (90, 14 + 12 * k)], fill=(120, 120, 120), width=2)
    A.put("timetable", im)
    files = kit.base_files(rng)
    return files, A


def materials(group, rel):
    """The kit's materials and a see-through one for the shelter glass."""
    out = kit.materials(group, rel)
    L = f"/levels/{kit.LEVEL_NAME}/{rel}"
    out.append(bng.material(f"mp_{group}_glass", color_map=f"{L}/t_{group}_atlas.png", roughness=0.1,
                            double_sided=True, ground_type="METAL",
                            extra={"translucent": True, "translucentBlendOp": "LerpAlpha"}))
    return out


# ------------------------------------------------------------------ the houses
class House:
    """A house rebuilt over a frame rectangle (u 0..U1 along the front, v V1..0 behind it)."""
    PAD = 1.0
    ZLO, ZHI = 295.0, 316.0          # the old house's pieces between these heights go (the ground is about 301 m)

    def outline(self):
        return shapely.box(-self.PAD, self.V1 - self.PAD, self.U1 + self.PAD, self.PAD)

    def corners_z(self):
        F = self.F
        return [Z(*F.W(u, v, 0)[:2]) for u in (0, self.U1) for v in (0, self.V1)]

    def windows(self, d, A, faces, cell, w, h, rows, step, margin=1.6, skip=()):
        """Rows of one window cell on faces ('+v', '-v', '+u', '-u'), every `step` m, sill heights `rows`."""
        for f in faces:
            if f in ("+v", "-v"):
                L, fixed = self.U1, 0.0 if f == "+v" else self.V1
            else:
                L, fixed = -self.V1, 0.0 if f == "-u" else self.U1
            n = max(int((L - 2 * margin) // step) + 1, 1)
            span = (n - 1) * step
            for i in range(n):
                t = (L - span) / 2 + i * step
                if (f, i) in skip:
                    continue
                for z in rows:
                    if f in ("+v", "-v"):
                        d.picture("mp_kit_cut", t, fixed, z, w, h, f, A, cell)
                    else:
                        d.picture("mp_kit_cut", fixed, -t, z, w, h, f, A, cell)


class Solaro(House):
    """The corner pastry shop: three storeys, the shop front on the forecourt (south-east)."""
    F = Frame((747.09, -1086.47), (754.25, -1076.5), right=True)
    U1, V1 = 12.27, -12.0

    def build(self, A, g):
        m, d = self.m, self.d
        U1, V1 = self.U1, self.V1
        rng = np.random.default_rng(31)
        zc = self.corners_z()
        G0 = Z(*self.F.W(U1 / 2, 0.8, 0)[:2])
        FOOT = min(zc) - 0.4
        F1, F2 = G0 + 3.6, G0 + 6.4
        EAVE, RIDGE = G0 + 9.2, G0 + 11.2
        box = [(0, 0), (0, V1), (U1, V1), (U1, 0)]
        P = lambda c: tint(c, PLASTER_MEAN)
        m.ring("mp_kit_stone", box, FOOT, G0 + 0.35, (176, 172, 164))
        m.ring(PLASTER, box, G0 + 0.35, EAVE - 0.3, P(CREAM), tile=2.0)
        m.box(PLASTER, -0.12, U1 + 0.12, V1 - 0.12, 0.12, EAVE - 0.3, EAVE, P((236, 226, 196)))
        m.hip_roof(-0.6, U1 + 0.6, V1 - 0.6, 0.6, EAVE, RIDGE, tint(TILE, TEGOLE_MEAN), fascia_col=(220, 210, 186),
                   soffit_col=(230, 222, 200))
        # the shop front
        d.picture("mp_kit_atlas", 3.9, 0.0, G0, 2.8, 2.6, "+v", A, "rollo")
        m.box("mp_kit_metal", 2.3, 5.5, 0.0, 0.28, G0 + 2.62, G0 + 2.86, (130, 110, 90))           # the awning box
        d.picture("mp_kit_cloth", 3.9, 0.28, G0 + 2.38, 3.2, 0.32, "+v", A, "valance", off=0.01)
        d.picture("mp_kit_atlas", 4.4, 0.0, G0 + 2.95, 4.6, 0.36, "+v", A, "solaro")
        d.picture("mp_kit_atlas", 7.4, 0.0, G0, 1.0, 2.2, "+v", A, "door_dark")
        d.picture("mp_kit_cut", 9.9, 0.0, G0 + 1.0, 1.2, 1.4, "+v", A, "win_cream")
        # the first floor: a window over the shop, the balcony on the right
        d.picture("mp_kit_cut", 3.6, 0.0, F1 + 0.8, 1.2, 1.4, "+v", A, "win_cream")
        d.picture("mp_kit_cut", 7.8, 0.0, F1 + 0.05, 1.1, 2.3, "+v", A, "bdoor")
        m.box("mp_kit_stone", 6.0, 9.6, 0.0, 1.0, F1 - 0.12, F1 + 0.05, (200, 196, 186))
        for (u0, u1, v0, v1, f) in ((6.0, 9.6, 0.98, 1.02, "+v"), (5.98, 6.02, 0.0, 1.0, "-u"), (9.58, 9.62, 0.0, 1.0, "+u")):
            m.box("mp_kit_stone", u0, u1, v0, v1, F1 + 0.05, F1 + 1.0, (222, 218, 206))
        d.picture("mp_kit_atlas", 7.8, 1.02, F1 + 0.1, 3.5, 0.85, "+v", A, "bal_panel", off=0.01)
        for u in np.arange(6.4, 9.4, 0.55):                                                     # flower boxes and plants
            x, y, _ = self.F.W(u, 1.08, 0)
            m.box("mp_kit_stone", u - 0.25, u + 0.25, 1.02, 1.22, F1 + 0.95, F1 + 1.12, (170, 150, 120))
            m.blob("mp_kit_leaf", (x, y, F1 + 1.25), (0.25, 0.14, 0.2), (70, 110, 56), rng, k=5)
        d.picture("mp_kit_cut", 3.6, 0.0, F2 + 0.8, 1.2, 1.4, "+v", A, "win_cream")
        d.picture("mp_kit_cut", 7.8, 0.0, F2 + 0.8, 1.2, 1.4, "+v", A, "win_cream")
        d.picture("mp_kit_cut", 11.0, 0.0, F2 + 0.8, 1.2, 1.4, "+v", A, "win_cream")
        d.picture("mp_kit_cut", 11.0, 0.0, F1 + 0.8, 1.2, 1.4, "+v", A, "win_cream")
        self.windows(d, A, ("-u", "+u", "-v"), "win_cream", 1.2, 1.4, (G0 + 1.0, F1 + 0.8, F2 + 0.8), 3.2)
        # the planters on the forecourt and a white tub
        for u in (7.9, 9.4, 10.9):
            x, y, _ = self.F.W(u, 0.75, 0)
            z = Z(x, y)
            m.box("mp_kit_stone", u - 0.55, u + 0.55, 0.5, 1.0, z - 0.1, z + 0.42, (184, 182, 176))
            for k in range(2):
                xx, yy, _ = self.F.W(u - 0.25 + 0.5 * k, 0.75, 0)
                m.blob("mp_kit_leaf", (xx, yy, z + 0.6), (0.3, 0.22, 0.25), (74, 112, 60), rng, k=5)
        x, y, _ = self.F.W(1.6, 0.6, 0)
        z = Z(x, y)
        m.box("mp_kit_stone", 1.35, 1.85, 0.35, 0.85, z - 0.05, z + 0.45, (236, 236, 232))
        m.blob("mp_kit_leaf", (x, y, z + 0.6), (0.2, 0.2, 0.18), (80, 120, 64), rng, k=5)


class CasaRosa(House):
    """The pink house left of the junction: two storeys, grey shutters, the grey cornice, a hipped roof."""
    F = Frame((748.52, -1123.09), (730.37, -1114.38), right=True)
    U1, V1 = 20.13, -11.4

    def build(self, A, g):
        m, d = self.m, self.d
        U1, V1 = self.U1, self.V1
        rng = np.random.default_rng(32)
        zc = self.corners_z()
        G0 = Z(*self.F.W(U1 / 2, 1.0, 0)[:2]) + 0.1
        FOOT = min(zc) - 0.4
        EAVE, RIDGE = 308.6, 310.6
        box = [(0, 0), (0, V1), (U1, V1), (U1, 0)]
        P = lambda c: tint(c, PLASTER_MEAN)
        m.ring("mp_kit_stone", box, FOOT, G0 + 0.5, (160, 156, 150))
        m.ring(PLASTER, box, G0 + 0.5, EAVE - 0.45, P(PINK), tile=2.0)
        m.box(PLASTER, -0.06, U1 + 0.06, V1 - 0.06, 0.06, G0 + 0.45, G0 + 0.6, P(CORNICE), skip=("-z",))
        m.box(PLASTER, -0.15, U1 + 0.15, V1 - 0.15, 0.15, EAVE - 0.45, EAVE, P(CORNICE))
        m.hip_roof(-0.8, U1 + 0.8, V1 - 0.8, 0.8, EAVE, RIDGE, tint((104, 72, 62), TEGOLE_MEAN), fascia_col=CORNICE,
                   soffit_col=(200, 196, 190))
        F0, F1 = G0 + 1.0, G0 + 4.2
        self.windows(d, A, ("+v", "-v"), "win_pink", 2.2, 1.5, (F0, F1), 3.4, skip={("+v", 3)})
        self.windows(d, A, ("+u", "-u"), "win_pink", 2.2, 1.5, (F0, F1), 3.4)
        # the door on the front with a small canopy
        uD = (U1 - 6.8) / 2 + 3 * 3.4 if U1 > 14 else U1 / 2
        d.picture("mp_kit_atlas", uD, 0.0, G0 + 0.55, 1.1, 2.2, "+v", A, "door_dark")
        m.box("mp_kit_metal", uD - 0.9, uD + 0.9, 0.0, 0.7, G0 + 2.9, G0 + 3.0, (90, 70, 56))
        # roof vents (the small dormers of the photo)
        for u in (5.0, U1 - 5.0):
            zr = m.roof_z(-0.8, U1 + 0.8, V1 - 0.8, 0.8, EAVE, RIDGE, u, -2.0)
            m.box("mp_kit_stone", u - 0.4, u + 0.4, -2.4, -1.6, zr - 0.3, zr + 0.35, (110, 90, 80))


class Rustico(House):
    """The old white farmhouse along the road to Pura (being cleared of asbestos): two low storeys, small windows with
    dark shutters, a red-brown painted bay, four chimneys, a gabled tile roof."""
    F = Frame((733.0, -1116.25), (715.0, -1091.5), right=True)
    U1, V1 = 30.6, -7.9
    EAVE, RIDGE = 306.2, 307.9

    def build(self, A, g):
        m, d = self.m, self.d
        U1, V1 = self.U1, self.V1
        rng = np.random.default_rng(33)
        zc = self.corners_z()
        G0 = Z(*self.F.W(U1 / 2, 1.0, 0)[:2])
        FOOT = min(zc) - 0.4
        box = [(0, 0), (0, V1), (U1, V1), (U1, 0)]
        P = lambda c: tint(c, PLASTER_MEAN)
        m.ring(PLASTER, box, FOOT, self.EAVE, P(WHITE_P), tile=2.0)
        m.box(PLASTER, 12.4, 15.6, 0.0, 0.03, G0 + 0.3, self.EAVE - 0.1, P((150, 56, 44)), skip=("-z", "+z", "-v"))
        m.gable_roof(0, U1, V1, 0, self.EAVE, self.RIDGE, TILE, over=0.6, gable_col=WHITE_P)
        F0, F1 = G0 + 0.9, G0 + 3.0
        self.windows(d, A, ("+v",), "win_rust", 1.6, 1.0, (F0, F1), 3.3, skip={("+v", 2)})
        self.windows(d, A, ("-v",), "win_rust", 1.6, 1.0, (F1,), 4.2)
        d.picture("mp_kit_atlas", 14.0, 0.0, G0, 1.1, 2.1, "+v", A, "door_dark")
        d.picture("mp_kit_atlas", 21.2, 0.0, G0, 0.8, 1.0, "+v", A, "hole")
        d.picture("mp_kit_atlas", 8.3, 0.0, G0 + 1.95, 3.2, 0.8, "+v", A, "amianto", off=0.06)
        m.box("mp_kit_metal", 6.7, 9.9, 0.0, 0.05, G0 + 1.9, G0 + 2.8, (120, 120, 120), skip=("+v",))
        vc = V1 / 2 + 1.2                                       # the chimneys on the front slope, 1.2 m from the ridge
        zr = self.RIDGE - (self.RIDGE - self.EAVE) * 1.2 / (-V1 / 2)
        for u, h, col in ((3.5, 0.9, WHITE_P), (11.0, 0.9, WHITE_P), (18.5, 1.8, (156, 92, 70)), (26.0, 0.9, WHITE_P)):
            m.box(PLASTER if col == WHITE_P else "mp_kit_stone", u - 0.35, u + 0.35, vc - 0.35, vc + 0.35, zr - 0.6,
                  zr + h, P(col) if col == WHITE_P else col)
            m.box("mp_kit_stone", u - 0.45, u + 0.45, vc - 0.45, vc + 0.45, zr + h, zr + h + 0.1, (110, 90, 80))
        # the ivy at the south end
        for k in range(14):
            u, z = rng.uniform(0.0, 4.5), rng.uniform(G0 + 0.3, self.EAVE - 0.4)
            x, y, _ = self.F.W(u, 0.25, 0)
            m.blob("mp_kit_leaf", (x, y, z), (0.7, 0.3, 0.6), (48, 84, 40), rng, k=5)


class RusticoArm(House):
    """The rustico's short west wing."""
    F = Frame((704.75, -1098.75), (715.0, -1091.5))
    U1, V1 = 12.55, -6.8

    def build(self, A, g):
        m, d = self.m, self.d
        U1, V1 = self.U1, self.V1
        zc = self.corners_z()
        G0 = Z(*self.F.W(U1 / 2, 1.0, 0)[:2])
        FOOT = min(zc) - 0.4
        box = [(0, 0), (0, V1), (U1, V1), (U1, 0)]
        m.ring(PLASTER, box, FOOT, Rustico.EAVE, tint(WHITE_P, PLASTER_MEAN), tile=2.0)
        m.gable_roof(0, U1, V1, 0, Rustico.EAVE, Rustico.RIDGE, TILE, over=0.6, gable_col=WHITE_P)
        self.windows(d, A, ("+v", "-u"), "win_rust", 1.6, 1.0, (G0 + 0.9, G0 + 3.0), 3.4)


# ------------------------------------------------------------------ the street: rails, signs, fence, bollards, stop
PURA_AXIS = [(747.2, -1097.4), (744.5, -1093.4), (740.8, -1088.1), (735.7, -1086.3), (731.9, -1083.1), (728.1, -1079.9),
             (724.2, -1076.7), (720.4, -1073.5), (716.4, -1070.5), (712.4, -1067.6), (708.4, -1064.7), (704.3, -1061.9)]
DECK_W = [(777.37, -1092.3), (786.97, -1080.63), (793.42, -1073.41)]     # ponte_magliaso's west railing line
DECK_E = [(803.37, -1083.07), (789.32, -1104.92)]


class Street:
    F = Frame((760.0, -1090.0), (761.0, -1090.0))
    U1, V1 = 1.0, -1.0
    ZLO, ZHI = 1.0, 0.0                     # cuts nothing

    def outline(self):
        return shapely.box(0, -0.5, 0.5, 0)

    def build(self, A, g):
        m, d = self.m, self.d
        rng = np.random.default_rng(34)
        # ---- photo 1: the guard rails on the bridge, the end on the plaza, delineators, the granite bollard
        w = np.asarray(DECK_W, float)
        t = (w[2] - w[1]) / np.linalg.norm(w[2] - w[1])
        right = offset_line(np.r_[[w[2] + 9.0 * t], w[::-1]], 0.4)       # from the plaza end SW, 0.4 m inside
        guard_rail(m, right, start_end=True)
        e = np.asarray(DECK_E, float)
        t = (e[0] - e[1]) / np.linalg.norm(e[0] - e[1])
        left = offset_line(np.r_[[e[0] + 8.0 * t], e], -0.4)
        guard_rail(m, left, start_end=True)
        p0 = right[0]
        tt = (right[1] - right[0]) / np.linalg.norm(right[1] - right[0])
        nn = np.array([tt[1], -tt[0]])                                   # towards the road
        for k, (a, b) in enumerate(((0.6, 0.7), (2.6, 0.55))):
            x, y = p0 + a * tt + b * nn
            delineator(m, x, y)
        granite_bollard(m, 795.6, -1063.2, rng)
        # the town sign post at the far end of the right rail, facing the traffic from Magliaso
        w2, w1 = np.asarray(DECK_W[2]), np.asarray(DECK_W[1])
        tw = (w2 - w1) / np.linalg.norm(w2 - w1)
        sp = w2 - 1.5 * tw + 0.9 * np.array([-tw[1], tw[0]])          # behind the right rail where the deck begins
        face = np.array([0.628, 0.778])
        z = pole(m, *sp, 3.7)
        sign(d, A, sp, face, z + 3.0, 0.62, 0.62, "limit50", back="disc_back", mat="mp_kit_cut")
        sign(d, A, sp, face, z + 2.3, 1.1, 0.5, "caslano")
        side = sp + np.array([0.778, -0.628]) * -0.55
        sign(d, A, side, face, z + 1.75, 0.6, 0.35, "energia")
        sign(d, A, sp, face, z + 1.15, 0.26, 0.46, "tourist")
        # ---- photo 2: the direction sign, bollards, the hedge and the low wall by the pink house
        p = np.array([746.0, -1109.6])
        z = pole(m, *p, 2.9, r=0.045)
        sign(d, A, p, (0.81, 0.58), z + 1.9, 1.1, 0.75, "arosio")
        for k in range(5):
            x, y = np.array([741.6, -1086.0]) + k * 1.3 * np.array([0.787, -0.617])
            if free(x, y, 0.35):
                bollard(m, x, y)
        for xy in ((737.6, -1095.4), (733.0, -1089.8)):
            if free(*xy, 0.35):
                bollard(m, *xy)
        wall = [(743.4, -1111.2), (736.0, -1108.6), (731.2, -1106.9)]
        for a, b in zip(wall[:-1], wall[1:]):
            a, b = np.asarray(a), np.asarray(b)
            s = kit.Mesh(seg_frame(a, b))
            L = float(np.linalg.norm(b - a))
            za = min(Z(*a), Z(*b))
            s.box("mp_kit_stone", 0, L, -0.2, 0.2, za - 0.3, za + 0.6, STONE)
            merge(m, s)
        hedge(m, offset_line(wall, 0.5), rng, base=0.3)
        # ---- photo 3: the builder's fence on the left of the road to Pura, bus stops, the shelter, zigzags
        ax = resample(PURA_AXIS, 0.5)
        # michi 2026-12-20 ("questi cartelloni sono tutti storti"): the offset of the raw axis folded back inside the
        # bend (a 0.8 m panel turned 26 deg, the next ones 20 deg apart) and each panel stood on the lower ground of
        # its two posts (steps). The fence now runs along the axis smoothed over ~12 m, in panels of one length, on the
        # ground smoothed along it (fence_z).
        fence = offset_line(smooth_line(ax, 12.0), 4.5)                   # left (south-west) of the road, on the verge
        Ls = np.r_[0, np.cumsum(np.linalg.norm(np.diff(fence, axis=0), axis=1))]
        keep = (Ls > 6.0) & (Ls < 52.0)
        fence = resample(fence[keep], 3.5)
        corner = np.array([[740.6, -1104.6]])                           # the bend round the junction's west corner
        self.fence(m, d, A, resample(np.r_[corner, fence[:1]], 3.5), rng, first=True)   # was one 10 m panel
        self.fence(m, d, A, fence, rng)
        # the bus stop signs, the shelter, the zigzag of the left lane
        left_stop = offset_line(ax, 4.4)[int(34 / 0.5)]
        right_stop = offset_line(ax, -4.3)[int(28 / 0.5)]
        for p, f in ((left_stop, (0.617, 0.787)), (right_stop, (-0.617, -0.787))):
            z = pole(m, *p, 2.7, r=0.04, col=(120, 124, 126))
            sign(d, A, p, (0.787, -0.617), z + 1.9, 0.45, 0.6, "busstop")
        self.shelter(m, d, A, offset_line(ax, -6.4)[int(31 / 0.5)])
        zigzag(d, ax, 22.0, 33.0, 1.1, 3.0, teeth=5)
        # the bin beside the shelter
        p = offset_line(ax, -5.0)[int(34.5 / 0.5)]
        z = Z(*p)
        m.tube("mp_kit_metal", [(p[0], p[1], z), (p[0], p[1], z + 0.75)], 0.2, (40, 120, 60), k=10)

    def fence(self, m, d, A, pts, rng, first=False):
        """Mesh panels on posts with concrete feet: orange net and white banners in turn."""
        P = np.asarray(pts, float)
        zp = fence_z(P)
        for i, (a, b) in enumerate(zip(P[:-1], P[1:])):
            z = min(zp[i], zp[i + 1])
            s = kit.Mesh(seg_frame(a, b))
            L = float(np.linalg.norm(b - a))
            cell = "net" if (i + (1 if first else 0)) % 3 == 1 else f"banner{i % 2}"
            mat = "mp_kit_cut" if cell == "net" else "mp_kit_atlas"
            s.picture(mat, L / 2, 0.0, z + 0.12, L - 0.08, 1.95, "+v", A, cell, off=0.01)
            s.picture(mat, L / 2, 0.0, z + 0.12, L - 0.08, 1.95, "-v", A, cell, off=0.01)
            s.box("mp_kit_stone", -0.3, 0.3, -0.11, 0.11, z - 0.05, z + 0.13, (176, 176, 172))
            merge(m, s)
            m.tube("mp_kit_metal", [(a[0], a[1], z + 0.1), (a[0], a[1], z + 2.12)], 0.022, GALV, k=6)
        z = zp[-2] if len(zp) > 1 else zp[-1]
        m.tube("mp_kit_metal", [(P[-1][0], P[-1][1], z + 0.1), (P[-1][0], P[-1][1], z + 2.12)], 0.022, GALV, k=6)

    def shelter(self, m, d, A, p):
        """A glass bus shelter, 3.6 x 1.5 m, open to the road (+v of its frame faces the road)."""
        F = facing_frame(p, np.array([-0.617, -0.787]))             # +v towards the road (south-west of the stop)
        s = kit.Mesh(F)
        z = Z(*p)
        for u, v in ((-1.8, 0.0), (1.8, 0.0), (-1.8, -1.5), (1.8, -1.5)):
            x, y, _ = F.W(u, v, 0)
            s.tube("mp_kit_metal", [(x, y, z - 0.05), (x, y, z + 2.45)], 0.04, (90, 96, 100), k=6)
        s.box("mp_kit_metal", -2.0, 2.0, -1.7, 0.25, z + 2.45, z + 2.6, (190, 196, 200))
        s.picture("mp_kit_glass", 0.0, -1.5, z + 0.15, 3.6, 2.25, "+v", A, "glass", off=0.0)
        s.picture("mp_kit_glass", -1.8, -0.75, z + 0.15, 1.5, 2.25, "-u", A, "glass", off=0.0)
        s.picture("mp_kit_glass", 1.8, -0.75, z + 0.15, 1.5, 2.25, "+u", A, "glass", off=0.0)
        s.picture("mp_kit_atlas", -1.2, -1.48, z + 0.9, 0.7, 1.0, "+v", A, "timetable", off=0.01)
        s.box("mp_kit_metal", -1.2, 1.2, -1.45, -1.1, z + 0.45, z + 0.5, (150, 120, 80))       # the bench
        merge(m, s)


AI = None


def free(x, y, clear):
    """Off every AI road (half width + clear)."""
    for name, P, W in AI:
        d = P[:, :2] - (x, y)
        a, b = P[:-1, :2], P[1:, :2]
        ab = b - a
        t = np.clip(((x - a[:, 0]) * ab[:, 0] + (y - a[:, 1]) * ab[:, 1]) / np.maximum((ab ** 2).sum(1), 1e-9), 0, 1)
        q = a + t[:, None] * ab
        dist = np.hypot(q[:, 0] - x, q[:, 1] - y)
        w = W[:-1] + t * (W[1:] - W[:-1])
        if (dist < w / 2 + clear).any():
            return False
    return True


BUILDINGS = (Solaro, CasaRosa, Rustico, RusticoArm, Street)


def magliasina_caslano_step(root, report=None):
    global TOPS, AI
    zi = bng.LevelFiles(root)
    lv = f"levels/{kit.LEVEL_NAME}"
    TOPS = Tops(zi, kit.Ground(root, lv))
    AI = []
    for l in zi.read(f"{lv}/main/MissionGroup/AIRoads/items.level.json").decode("utf-8").splitlines():
        if l.strip():
            o = json.loads(l)
            P = np.asarray(o.get("nodes") or [], float)
            if len(P) > 1 and (np.abs(P[:, 0] - 760) < 120).any() and (np.abs(P[:, 1] + 1090) < 120).any():
                AI.append((o.get("name"), P[:, :3], P[:, 3]))
    return kit.run_step(GROUP, BUILDINGS, textures, root, report, mats=materials)
