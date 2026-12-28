"""Textures of the dirt roads (2026-12-28), drawn here, nothing from a photograph: the ground of the gravel and earth surfaces
(crushed stone and earth, 2 m a tile, as even as possible so that the tile does not show), a map of slow changes of tone that the
materials lay over it every MACRO_M m, and what lies ON the roads (dirt_roads.py lays it as one band along each of them):
wheel tracks, the strip of grass between them, leaves, loose stones, the grass that comes in from the sides.

    python dirt_textures.py FOLDER       (all the textures, and a contact sheet)
"""
import os, sys
import cv2
import numpy as np
from scipy.ndimage import gaussian_filter
from bld_textures import aniso_noise, noise, normal_map, save, to8

SEED = 2812
N = 1024                     # px of a ground tile
TILE_M = 2.0                 # m of it (the texture coordinates the road meshes have)
MACRO_N = 512
BAND_LEN = 16.0              # m of road a band texture is long
ROAD_W, PATH_W = 4.0, 3.0    # m a band texture is wide, the fringes outside the road included
FRINGE = 0.45                # m of it outside the edge of the road
BANDS = {                    # name: (px across, px along, m across)
    "ghiaia": (1024, 4096, ROAD_W), "prato": (1024, 4096, ROAD_W), "bosco": (1024, 4096, ROAD_W),
    "sentiero_prato": (512, 4096, PATH_W), "sentiero_bosco": (512, 4096, PATH_W),
    "ghiaia_erba": (1024, 4096, ROAD_W), "ghiaia_sassi": (1024, 4096, ROAD_W), "sentiero_sassi": (512, 4096, PATH_W),
    "sentiero_bosco_sassi": (512, 4096, PATH_W)}
# mean sRGB of the ground (surface_textures.py measured the hue on the orthophoto; brightness: see there, v3.1.1)
MEAN = {"gravel": (124, 120, 110), "dirt": (115, 105, 89)}
STONES = np.array([[128, 126, 120], [150, 147, 139], [104, 103, 100], [138, 126, 108], [168, 164, 154], [122, 108, 92],
                   [86, 86, 85], [146, 128, 106]], np.float32)
STONE_P = [0.27, 0.18, 0.18, 0.13, 0.05, 0.08, 0.06, 0.05]
GRASS = np.array([[86, 103, 52], [72, 91, 43], [102, 116, 61], [124, 124, 80], [61, 78, 39], [146, 137, 98]], np.float32)
GRASS_P = [0.28, 0.26, 0.18, 0.12, 0.1, 0.06]
LEAVES = np.array([[110, 91, 69], [126, 106, 80], [90, 75, 59], [138, 120, 92], [78, 67, 55], [114, 88, 65]], np.float32)


class Canvas:
    """A picture (float sRGB 0..255), its cover (0..1) and its height (mm) that repeats along y, and along x where wrap_x."""

    def __init__(self, w, h, px, col, wrap_x, seed):
        self.w, self.h, self.px, self.wrap_x = w, h, px, wrap_x              # px: pixels a metre
        self.rng = np.random.default_rng(seed)
        self.col = np.empty((h, w, 3), np.float32)
        self.col[:] = col
        self.a = np.zeros((h, w), np.float32)
        self.z = np.zeros((h, w), np.float32)

    def _put(self, x, y, col, m, z):
        """A small patch (k, l) whose first pixel is x, y: colour, cover m, height z; in the colours it lies over what is there."""
        k, l = m.shape
        r, c = (np.arange(k) + y) % self.h, np.arange(l) + x
        if self.wrap_x:
            c %= self.w
        else:
            ok = (c >= 0) & (c < self.w)
            c, m, z = c[ok], m[:, ok], z[:, ok]
            col = col[:, ok]
        i = np.ix_(r, c)
        self.col[i] += (col - self.col[i]) * m[..., None]
        self.a[i] = np.maximum(self.a[i], m)
        self.z[i] = np.where(m > 0.5, np.maximum(self.z[i] + 0.3 * z, z), self.z[i])

    def stones(self, X, R, sink=0.35, tones=STONES, p=None, bright=1.0):
        """Crushed stones at X (n, 2) px, radii R (n,) px: a polygon of 5 to 8 sides with a tilted top and broken faces round it."""
        rng = self.rng
        p = STONE_P if p is None else p
        pick = rng.choice(len(tones), len(X), p=p)
        for (x, y), r, t in zip(X, R, tones[pick]):
            s = int(np.ceil(r * 1.5)) + 1
            g = np.arange(-s, s + 1)
            u, v = np.meshgrid(g - (x % 1), g - (y % 1))
            n = rng.integers(5, 9)
            ang = np.sort(rng.uniform(0, 2 * np.pi, n) * 0.4 + np.arange(n) * 2 * np.pi / n)
            far = r * rng.uniform(0.7, 1.15, n)
            sq, tu = rng.uniform(0.62, 1.0), rng.uniform(0, np.pi)            # longer one way
            uu, vv = u * np.cos(tu) + v * np.sin(tu), (-u * np.sin(tu) + v * np.cos(tu)) / sq
            d = np.min(far[:, None, None] - np.cos(ang)[:, None, None] * uu - np.sin(ang)[:, None, None] * vv, 0)
            m = np.clip(d + 0.5, 0, 1)
            if not m.any():
                continue
            tilt = rng.normal(0, 0.16, 2)
            h = np.minimum(d * rng.uniform(0.7, 1.3), r * (0.55 - sink * 0.6) + tilt[0] * u + tilt[1] * v)
            gy, gx = np.gradient(h) if min(h.shape) > 2 else (0 * h, 0 * h)
            shade = np.clip(1 + 0.26 * (gx * 0.55 + gy * 0.8) / np.maximum(np.abs(gx) + np.abs(gy) + 0.4, 0.4), 0.7, 1.25)
            tone = t * rng.uniform(0.84, 1.13) * bright
            speck = rng.normal(0, 0.055, h.shape)
            col = tone * (shade * (1 + speck))[..., None]
            self._put(int(np.floor(x)) - s, int(np.floor(y)) - s, col, m, np.clip(h, 0, None) / self.px * 1000)

    def blades(self, X, L, way=None, spread=np.pi, tones=GRASS, p=GRASS_P, width=(1, 2), z=12.0):
        """Blades of grass seen from above: thin bent strokes from X (n, 2) px, L (n,) px long, light at the tip."""
        rng = self.rng
        a = rng.uniform(-spread, spread, len(X)) + (0 if way is None else way)
        bend = rng.normal(0, 0.45, len(X))
        T = tones[rng.choice(len(tones), len(X), p=p)] * rng.uniform(0.8, 1.15, (len(X), 1))
        W = rng.integers(width[0], width[1] + 1, len(X))
        for (x, y), l, a0, b, t, w in zip(X, L, a, bend, T, W):
            f = np.linspace(0, 1, 5)
            q = np.stack([np.cumsum(np.cos(a0 + b * f)), np.cumsum(np.sin(a0 + b * f))], 1) * l / 5
            lo = np.floor(q.min(0)).astype(int) - 3
            k = np.ceil(q.max(0)).astype(int) + 4 - lo
            m = np.zeros((k[1], k[0]), np.uint8)
            pts = np.round((q - lo + [x % 1, y % 1]) * 16).astype(np.int32)
            cv2.polylines(m, [pts], False, 255, int(w), cv2.LINE_AA, 4)
            m = m.astype(np.float32) / 255
            yy, xx = np.mgrid[0:k[1], 0:k[0]]
            along = np.clip(((xx + lo[0]) * q[-1, 0] + (yy + lo[1]) * q[-1, 1]) / max(q[-1] @ q[-1], 1), 0, 1)
            self._put(int(np.floor(x)) + lo[0], int(np.floor(y)) + lo[1], t * (0.72 + 0.42 * along)[..., None], m, z * (0.3 + along) * (m > 0.5))

    def leaves(self, X, L, tones=LEAVES):
        """Dry leaves lying flat (chestnut, long and pointed, and beech): L (n,) px long."""
        rng = self.rng
        T = tones[rng.integers(0, len(tones), len(X))] * rng.uniform(0.75, 1.15, (len(X), 1))
        for (x, y), l, t in zip(X, L, T):
            s = int(np.ceil(l / 2)) + 2
            g = np.arange(-s, s + 1)
            u, v = np.meshgrid(g - (x % 1), g - (y % 1))
            a, curl = rng.uniform(0, 2 * np.pi), rng.uniform(-0.6, 0.6)
            uu, vv = (u * np.cos(a) + v * np.sin(a)) / (l / 2), (-u * np.sin(a) + v * np.cos(a)) / (l / 2)
            vv = vv + curl * 0.4 * (uu * uu - 0.4)
            half = rng.uniform(0.24, 0.5) * np.clip(1 - uu * uu, 0, 1) ** 0.8 * (1 - 0.3 * uu)
            m = np.clip((half - np.abs(vv)) * l / 2 + 0.5, 0, 1) * (np.abs(uu) < 1)
            vein = np.exp(-(vv * l / 2) ** 2 / 0.7) * 0.2 + 0.1 * np.sin(uu * 22 + np.abs(vv) * 14)
            fold = 1 + 0.13 * np.sign(vv) * rng.choice([-1, 1])
            self._put(int(np.floor(x)) - s, int(np.floor(y)) - s, t * ((1 - vein) * fold)[..., None], m, (3 + 4 * np.abs(vv)) * m)


def _fit(col, mean):
    return np.clip(col * (np.asarray(mean, np.float32) / np.maximum(col.reshape(-1, 3).mean(0), 1)), 0, 255)


def _even(col, px):
    """The picture without its slow changes of tone: they are what shows that a tile repeats."""
    l = col.mean(2)
    slow = gaussian_filter(l, px, mode="wrap")
    return col * (l.mean() / slow)[..., None]


def _out(dst, name, c, strength, small=2, opacity=None, rough=None):
    save(os.path.join(dst, f"{name}_b.color.png"), np.clip(c.col, 0, 255).astype(np.uint8))
    z = gaussian_filter(c.z, 0.7, mode="wrap")
    z = cv2.resize(z, None, fx=1 / small, fy=1 / small, interpolation=cv2.INTER_AREA) if small > 1 else z
    save(os.path.join(dst, f"{name}_nm.normal.png"), normal_map(z, strength * c.px / 1000 / small))
    for key, a in (("o", opacity), ("r", rough)):
        if a is not None:
            a = np.clip(a, 0, 1).astype(np.float32)
            if key == "r":
                a = cv2.resize(a, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
            save(os.path.join(dst, f"{name}_{key}.data.png"), to8(a))


def gravel(dst):
    """Crushed stone of 4 to 35 mm pressed into grey-brown fines."""
    c = Canvas(N, N, N / TILE_M, MEAN["gravel"], True, SEED)
    rng, mm = c.rng, N / TILE_M / 1000
    f, g, h = noise(N, N, 0.7, rng), noise(N, N, 2.0, rng), noise(N, N, 9, rng)
    c.col[:] = np.array([116, 108, 94], np.float32) * (1 + 0.10 * f + 0.07 * g + 0.04 * h)[..., None]
    c.z[:] = 0.7 * f + 0.9 * g + 1.2 * h
    c.z -= c.z.min()
    for n, r0, r1, sink in ((16000, 1.8, 4.0, 0.5), (5200, 4.0, 8.0, 0.42), (900, 8.0, 13.0, 0.4), (90, 13.0, 18.0, 0.45)):
        c.stones(rng.random((n, 2)) * N, rng.uniform(r0, r1, n) * mm, sink)
    low = gaussian_filter(c.z, 5, mode="wrap") - c.z                      # the gaps between the stones are darker
    c.col *= np.clip(1 - 0.05 * low, 0.62, 1.1)[..., None]
    c.col = _fit(_even(c.col, 60), MEAN["gravel"])
    _out(dst, "t_sterrata_base_ghiaia", c, 1.1, 1)


def dirt(dst):
    """Trodden earth with crumbs, small stones pressed in, needles and bits of leaves."""
    c = Canvas(N, N, N / TILE_M, MEAN["dirt"], True, SEED + 1)
    rng, mm = c.rng, N / TILE_M / 1000
    f, g, h, k = (noise(N, N, s, rng) for s in (0.7, 1.8, 5, 18))
    c.col[:] = np.array([114, 100, 80], np.float32) * (1 + 0.09 * f + 0.09 * g + 0.06 * h)[..., None]
    c.col += np.clip(k, -2, 2)[..., None] * np.array([3.0, 3.0, 4.0])
    c.z[:] = 0.7 * f + 1.4 * g + 1.6 * h + 2.0 * k
    c.z -= c.z.min()
    earth = np.array([[124, 104, 80], [104, 86, 66], [132, 118, 96], [118, 112, 102], [140, 134, 124]], np.float32)
    for n, r0, r1, sink in ((9000, 1.5, 3.5, 0.55), (1700, 3.5, 7.0, 0.55), (230, 7.0, 13.0, 0.6)):
        c.stones(rng.random((n, 2)) * N, rng.uniform(r0, r1, n) * mm, sink, earth, [0.3, 0.25, 0.2, 0.15, 0.1])
    straw = np.array([[136, 112, 78], [96, 74, 52], [150, 128, 92]], np.float32)
    c.blades(rng.random((900, 2)) * N, rng.uniform(12, 45, 900) * mm, tones=straw, p=[0.4, 0.4, 0.2], width=(1, 1), z=1.0)
    c.leaves(rng.random((130, 2)) * N, rng.uniform(14, 34, 130) * mm)
    low = gaussian_filter(c.z, 5, mode="wrap") - c.z
    c.col *= np.clip(1 - 0.04 * low, 0.7, 1.1)[..., None]
    c.col = _fit(_even(c.col, 60), MEAN["dirt"])
    _out(dst, "t_sterrata_base_terra", c, 0.9, 1)


def macro(dst):
    """Slow changes of tone round the middle grey: damp and dry, fine and coarse."""
    rng = np.random.default_rng(SEED + 2)
    n = MACRO_N
    a = noise(n, n, 38, rng) + 0.7 * noise(n, n, 14, rng) + 0.35 * noise(n, n, 4, rng)
    b = noise(n, n, 50, rng)
    g = 128 + 22 * a / a.std()
    rgb = np.stack([g + 4 * b, g, g - 5 * b], -1)
    save(os.path.join(dst, "t_sterrata_macro.data.png"), np.clip(rgb - rgb.mean((0, 1)) + 128, 40, 216).astype(np.uint8))


def _scatter(c, dens, n, lim=1.0):
    """n points (px) where the field dens (0..1, a quarter of the size) allows them."""
    X = c.rng.random((int(n), 2)) * [c.w, c.h]
    d = dens[np.minimum((X[:, 1] / 4).astype(int), dens.shape[0] - 1), np.minimum((X[:, 0] / 4).astype(int), dens.shape[1] - 1)]
    return X[c.rng.random(len(X)) * lim < d]


def _step(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def band(dst, name, seed):
    """One band texture: colour, cover, normal, roughness; across it the fringe, the road, the other fringe; it repeats every
    BAND_LEN m. The things on it (blades, leaves, stones) are opaque with bare ground between them: seen through as one thin
    veil they would look like paint."""
    w, h, wide = BANDS[name]
    px = w / wide
    path, wood, gravelly = name.startswith("sentiero"), "bosco" in name, name.startswith("ghiaia")
    strip, stony = name == "ghiaia_erba", name.endswith("sassi")            # gravel grown over in the middle; stones washed out
    c = Canvas(w, h, px, (84, 74, 54) if not gravelly else (104, 97, 84), False, seed)
    rng = c.rng
    W, H = w // 4, h // 4
    q = px / 4                                                              # px a metre of the small fields
    x = (np.arange(W) + 0.5) / q
    d = np.minimum(x, wide - x)[None, :]                                    # m from the side of the band
    r = np.abs(x - wide / 2)[None, :]                                       # m from the middle
    long_, mid_, small = (aniso_noise(H, W, a * q, b * q, rng) for a, b in ((1.1, 0.35), (0.35, 0.18), (0.10, 0.08)))
    slow = aniso_noise(H, W, 2.0 * q, 1.5 * q, rng)
    alongL, alongR = (aniso_noise(H, 8, 0.8 * q, 9, rng)[:, :1] for _ in range(2))
    along = np.where(x[None, :] < wide / 2, alongL, alongR)
    # how far the plants come in from the side, and the strip between the wheels
    reach = FRINGE + np.maximum((0.36 if path else 0.30 if strip else 0.28 if not gravelly else 0.16) + (0.17 if path else 0.12) * along, 0.08)
    side = 1 - _step(d + 0.10 * mid_ + 0.07 * small, reach - 0.12, reach + 0.12)
    side *= _step(d + 0.05 * small + 0.06 * mid_, 0.05, 0.28)              # and it thins out into the meadow outside
    centre = np.zeros_like(side)
    if not path:
        half = (0.30 if not gravelly else 0.36 if strip else 0.22) + 0.10 * along + 0.05 * slow
        centre = 1 - _step(r + 0.08 * mid_ + 0.06 * small, half - 0.12, half + 0.14)
        centre *= _step(slow + 0.5 * mid_, -1.5, -0.4) if not gravelly or strip else _step(slow + 0.5 * mid_, *((0.6, 1.6) if stony else (-0.3, 0.9)))
    plants = np.clip(side + centre, 0, 1)
    rut_r, rut_w = (0.78, 0.24) if not path else (0.0, 0.34)               # a path: the one line the feet have trodden
    rut = np.exp(-((r + 0.03 * long_ - rut_r) / rut_w) ** 2) * (1 - plants)

    def big(a):
        return cv2.resize(a.astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC)
    fine, grit = aniso_noise(h, w, 0.7, 0.7, rng), aniso_noise(h, w, 2.2, 2.2, rng)
    # the ground of the band: under the plants dark soil, in the tracks the fines the wheels have ground and pressed
    P, R = big(plants), big(rut)
    damp = big(np.clip(slow - 0.9 + 0.3 * mid_, 0, 1)) * R * (1.0 if wood else 1.3 if stony and not path else 0.6)
    c.col *= (1 + 0.09 * fine + 0.08 * grit)[..., None]
    pressed = np.array([142, 134, 118] if gravelly else [130, 117, 97] if not wood else [109, 97, 80], np.float32)
    pressed = pressed * (1 + 0.05 * fine + 0.05 * grit)[..., None]
    soil = np.clip(P * 1.0 + 0.30 * grit * (P > 0.02) - 0.18, 0, 0.92)
    t = R / np.maximum(R + soil * 1.5, 1e-3)
    c.col += (pressed - c.col) * t[..., None]
    c.col *= (1 - 0.24 * damp)[..., None]
    c.a = np.maximum(soil * (0.85 if not wood else 0.7), np.clip((0.45 if not gravelly else 0.66) * R + 0.12 * R * grit + 0.2 * damp, 0, 0.85))
    ground = c.a.copy()
    c.z[:] = 1.5 + 0.5 * fine + 0.8 * grit + 2 * P - 2 * R
    area = w * h / px / px                                                  # m2
    # loose stones: thrown out of the tracks, to the middle and to the sides
    thrown = np.exp(-((r - (0.42 if not path else 0.5)) / 0.14) ** 2) + (0 if path else np.exp(-((r - 1.18) / 0.13) ** 2))
    thrown = np.clip(thrown * (0.6 + 0.35 * mid_ + 0.2 * long_), 0, 1) * _step(d, 0.1, 0.4)
    k = (1.4 if stony else 1.0) if gravelly else 0.35 if not wood else 0.22
    X = _scatter(c, thrown, 620 * area * k)
    R1 = (2.0 + 13.0 * rng.random(len(X)) ** 3.2) * px / 1000
    c.stones(X, R1, 0.25, bright=1.03 if gravelly else 0.95)
    if stony:                                                              # patches where the rain has taken the fines away
        bare = _step(long_ + 0.7 * mid_ + 0.3 * slow, *((0.1, 1.3) if path else (-0.5, 0.8))) * _step(d, 0.35, 0.6) * (1 - 0.8 * plants)
        for n, r0, r1, sink in ((1500, 4, 11, 0.4), (330, 11, 24, 0.5), (55, 24, 48, 0.6)):
            X = _scatter(c, bare, n * area)
            c.stones(X, rng.uniform(r0, r1, len(X)) * px / 1000, sink, bright=0.97)
        if path:                                                           # flat slabs laid or trodden bare in the middle
            X = _scatter(c, np.exp(-(r / 0.42) ** 2) * _step(slow + 0.5 * mid_, -1.0, 0.4), 13 * area)
            far = [i for i, x0 in enumerate(X) if not (np.hypot(*(X[:i] - x0).T) < 0.24 * px).any()]
            c.stones(X[far], rng.uniform(70, 150, len(far)) * px / 1000, 0.85, bright=0.92)
    if path and wood:                                                      # roots across the way
        bark = np.array([[96, 80, 62], [78, 66, 52], [112, 94, 74]], np.float32)
        for y0 in np.cumsum(rng.uniform(0.5, 2.6, 40)):
            if y0 > BAND_LEN - 0.5:
                break
            for _ in range(rng.integers(1, 4)):
                x0 = np.array([[rng.uniform(0.5, 1.1) * px, (y0 + rng.normal(0, 0.12)) * px]])
                c.blades(x0, np.array([rng.uniform(0.7, 1.7) * px]), rng.normal(0, 0.35), 0.1, bark, [0.4, 0.4, 0.2], (3, 7), 16.0)
    if wood:
        lit = np.clip(0.95 * plants + 0.10 + 0.10 * (mid_ > 0.6), 0, 1) * _step(d + 0.05 * small, 0.03, 0.25)
        needles = np.array([[112, 84, 56], [84, 62, 44], [140, 112, 78]], np.float32)
        X = _scatter(c, lit, 900 * area)
        c.blades(X, rng.uniform(20, 70, len(X)) * px / 1000, tones=needles, p=[0.4, 0.4, 0.2], width=(1, 1), z=1.0)
        X = _scatter(c, lit ** 1.3, 330 * area)
        c.leaves(X, rng.uniform(35, 115, len(X)) * px / 1000)
        X = _scatter(c, np.clip(plants * (mid_ > 0.7) * 0.8, 0, 1), 1500 * area)
        c.blades(X, rng.uniform(40, 130, len(X)) * px / 1000, width=(1, 1))
    else:
        dry = 0.35 if not gravelly else 0.5
        X = _scatter(c, plants ** 1.4, (5200 if not gravelly else 3800) * area)
        X = X[np.argsort(rng.random(len(X)))]
        p = np.array(GRASS_P) * [1, 1, 1, 1 + dry, 1, 1 + 2 * dry]
        c.blades(X, rng.uniform(40, 150, len(X)) * px / 1000, p=p / p.sum(), width=(1, 1))
        X = _scatter(c, _step(plants, 0.02, 0.4) * (1 - plants) * 0.6, 500 * area)           # single tufts at the edge of it
        for x0, y0 in X[: int(9 * area)]:
            m = rng.integers(8, 20)
            c.blades(np.tile([x0, y0], (m, 1)) + rng.normal(0, 0.012 * px, (m, 2)), rng.uniform(40, 110, m) * px / 1000, width=(1, 1))
        X = _scatter(c, plants * 0.5, 14 * area)                                              # plantain, clover: broad leaves
        green = np.array([[84, 100, 48], [74, 92, 46], [100, 112, 58]], np.float32)
        for x0, y0 in X:
            m = rng.integers(4, 8)
            a = rng.uniform(0, 2 * np.pi, m)
            c.leaves(np.stack([x0 + np.cos(a) * 0.022 * px, y0 + np.sin(a) * 0.022 * px], 1), rng.uniform(35, 60, m) * px / 1000, green)
    side_fade = np.clip(np.minimum(np.arange(w) + 0.5, w - np.arange(w) - 0.5) / (0.05 * px), 0, 1)[None, :]
    lo = gaussian_filter(c.z, 6) - c.z
    c.col *= np.clip(1 - 0.018 * lo, 0.75, 1.08)[..., None]
    # the colour goes on under what is seen through: no dark rims in the small copies
    m = np.clip(c.a, 0.02, 1)[..., None]
    k = 12
    spread = gaussian_filter(c.col * m, (k, k, 0), mode=("wrap", "nearest", "nearest")) / gaussian_filter(m, (k, k, 0), mode=("wrap", "nearest", "nearest"))
    f = np.clip(c.a / 0.35, 0, 1)[..., None]
    c.col = spread * (1 - f) + c.col * f
    drawn = c.a > ground + 0.05
    rough = np.where(drawn, 0.92, 0.95 - 0.10 * R - 0.30 * damp)
    _out(dst, f"t_sterrata_{name}", c, 0.8, 2, c.a * side_fade, rough)


JOBS = {"ghiaia_base": gravel, "terra_base": dirt, "macro": macro}


def _job(a):
    dst, name = a
    cv2.setNumThreads(1)
    if name in JOBS:
        JOBS[name](dst)
    else:
        band(dst, name, SEED + 10 + list(BANDS).index(name))


def build(dst, workers=4, only=None):
    from concurrent.futures import ProcessPoolExecutor
    os.makedirs(dst, exist_ok=True)
    with ProcessPoolExecutor(workers) as ex:
        list(ex.map(_job, [(dst, n) for n in only or (*BANDS, *JOBS)]))


if __name__ == "__main__":
    build(sys.argv[1], only=sys.argv[2:] or None)
