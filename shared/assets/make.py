"""Draws the free replacements of the game's textures and shapes for the Godot map: nothing here reads a file of the
game, a photograph or a downloaded asset. The textures come from numpy (most of them from the pipeline's own drawing
functions), the shapes from boxes, tubes and leaf cards of the right size.

    python shared/assets/make.py OUT [--only NAME ...]

writes OUT/textures/*.png and OUT/meshes/*.tdm (format: godot/FORMAT.md, "mesh/<mesh id>.tdm"). shared/asset_map.json
names these files relative to OUT. The same code writes the same bytes: OUT can be thrown away and drawn again.
Needs numpy, scipy, pillow and pyproj. Sizes: beamng/dati/asset_bounds.json, rock_faces.MODELS and render3d_models.py (the measured size of every model that is
replaced, so that a placement's scale gives the same height as in the game).
"""
import argparse
import json
import math
import os
import shutil
import sys
import tempfile
import zlib
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
PIPELINE = os.path.join(REPO, "beamng", "pipeline")
sys.path.insert(0, PIPELINE)
os.environ.setdefault("MAGLIASO_ROOT", os.path.join(tempfile.gettempdir(), "godot_assets_root"))   # config.py wants one; nothing is read there
import bld_textures as bt            # noqa: E402  (noise, normal maps: numpy only)
import render3d_models as rm         # noqa: E402  (stand-ins of the props, drawn for the renders)
import rock_faces as rf               # noqa: E402  (the sizes of the rocks)
import surface_textures as st        # noqa: E402

N = 1024


def seed(name):
    return np.random.default_rng(zlib.crc32(name.encode()))


# ------------------------------------------------------------------------------------------------ textures
def mean_to(col, target):
    """col (n, n, 3) 0..1 with the mean of target (sRGB 0..255)."""
    col = np.asarray(col, np.float32)
    for _ in range(3):
        col = np.clip(col * (np.asarray(target, np.float32) / 255 / np.maximum(col.reshape(-1, 3).mean(0), 1e-4)), 0, 1)
    return col


def write(out, name, col, height=None, relief=1.0, rough=0.9, alpha=None):
    d = os.path.join(out, "textures")
    os.makedirs(d, exist_ok=True)
    img = bt.to8(col)
    if alpha is not None:
        img = np.dstack([img, bt.to8(alpha)])
    Image.fromarray(img).save(os.path.join(d, f"{name}_albedo.png"))
    if height is not None:
        Image.fromarray(bt.normal_map(height, relief)).save(os.path.join(d, f"{name}_normal.png"))
        orm = np.empty((*np.shape(height), 3), np.uint8)
        orm[..., 0] = bt.ao_map(height, 4, 0.12)
        orm[..., 1] = bt.to8(np.broadcast_to(np.asarray(rough, np.float32), np.shape(height)))
        orm[..., 2] = 0
        Image.fromarray(orm).save(os.path.join(d, f"{name}_orm.png"))


def pipeline_surface(fn, src, name, target=None, **module):
    """A surface drawn by surface_textures, in the names and channels of the Godot package."""
    def draw(out):
        old = {k: getattr(st, k) for k in module}
        tmp = tempfile.mkdtemp()
        try:
            for k, v in module.items():
                setattr(st, k, v)
            fn(tmp)
            r = lambda s, m: np.asarray(Image.open(os.path.join(tmp, f"{src}_{s}.png")).convert(m))
            d = os.path.join(out, "textures")
            os.makedirs(d, exist_ok=True)
            col = r("b.color", "RGB") / 255.0
            Image.fromarray(bt.to8(col if target is None else mean_to(col, target))).save(os.path.join(d, f"{name}_albedo.png"))
            Image.fromarray(r("nm.normal", "RGB")).save(os.path.join(d, f"{name}_normal.png"))
            ao, ro = r("ao.data", "L"), r("r.data", "L")
            Image.fromarray(np.dstack([ao, ro, np.zeros_like(ao)])).save(os.path.join(d, f"{name}_orm.png"))
        finally:
            for k, v in old.items():
                setattr(st, k, v)
            shutil.rmtree(tmp)
    return draw


def concrete(name, target, joints=0.0):
    """Cast concrete, 2 m a tile: fine sand, pores, faint clouds; joints: a dark line across every so many tiles."""
    def draw(out):
        rng = seed(name)
        fine, mid, big = (bt.noise(N, N, s, rng) for s in (0.7, 5.0, 60.0))
        pores = np.clip(bt.noise(N, N, 1.6, rng) - 2.3, 0, 1)
        stain = np.clip(bt.noise(N, N, 26.0, rng) - 0.7, 0, 2)
        t = 0.6 * (1 + 0.035 * fine + 0.03 * mid + 0.04 * big - 0.07 * stain - 0.35 * pores)
        h = 0.25 * fine + 0.3 * mid - 3.0 * pores
        if joints:
            y = np.abs((np.arange(N) / N * joints + 0.5) % 1 - 0.5) / joints * N
            j = np.exp(-(y / 2.2) ** 2)[:, None]
            t, h = t * (1 - 0.45 * j), h - 4 * j
        col = mean_to(np.repeat(np.clip(t, 0, 1)[..., None], 3, 2), target)
        write(out, name, col, h, 0.8, 0.88 + 0.03 * fine)
    return draw


def strokes(rng, count, length, width, tones, n=N, spread=math.pi, base=(0.2, 0.2, 0.15)):
    """A tileable carpet of blades or needles seen from above: (colour, height)."""
    img = Image.new("RGB", (n, n), tuple(int(255 * c) for c in base))
    hgt = Image.new("L", (n, n), 0)
    d, e = ImageDraw.Draw(img), ImageDraw.Draw(hgt)
    tones = np.asarray(tones, float)
    x, y, a = rng.random(count) * n, rng.random(count) * n, rng.uniform(-spread, spread, count)
    ln = length * rng.uniform(0.5, 1.3, count)
    k = rng.integers(len(tones), size=count)
    lit = np.linspace(0.62, 1.12, count) * rng.uniform(0.86, 1.14, count)
    for i in range(count):
        dx, dy = ln[i] * math.cos(a[i]), ln[i] * math.sin(a[i])
        c = tuple(int(v) for v in np.clip(tones[k[i]] * lit[i] * 255, 0, 255))
        z = int(40 + 200 * i / count)
        for ox in (0, -n if x[i] + abs(dx) > n else n if x[i] - abs(dx) < 0 else None):
            for oy in (0, -n if y[i] + abs(dy) > n else n if y[i] - abs(dy) < 0 else None):
                if ox is None or oy is None:
                    continue
                p = [(x[i] + ox, y[i] + oy), (x[i] + ox + dx, y[i] + oy + dy)]
                d.line(p, c, width)
                e.line(p, z, width)
    return np.asarray(img, np.float32) / 255, gaussian_filter(np.asarray(hgt, np.float32) / 40, 0.6, mode="wrap")


def grass(name, target, count=42000, length=26, dry=0.15):
    def draw(out):
        rng = seed(name)
        green = [(0.30, 0.40, 0.14), (0.38, 0.47, 0.18), (0.25, 0.34, 0.12), (0.42, 0.48, 0.22)]
        straw = [(0.55, 0.50, 0.28)] * max(1, round(4 * dry / 0.25))
        col, h = strokes(rng, count, length, 2, green + straw)
        col *= (1 + 0.07 * bt.noise(N, N, 70, rng))[..., None]
        write(out, name, mean_to(col, target), h, 1.0, 0.95)
    return draw


def leaf_litter(name, target, green=0.0, count=5200):
    """Dead leaves (small ellipses) over dark earth, moss between them where green > 0."""
    def draw(out):
        rng = seed(name)
        earth = np.array([0.20, 0.16, 0.11]) * (1 + 0.16 * bt.noise(N, N, 2.0, rng) + 0.1 * bt.noise(N, N, 14, rng))[..., None]
        moss = np.clip(bt.noise(N, N, 42, rng) * 0.7 + 2.2 * green - 0.6, 0, 1)[..., None]
        mossy = np.array([0.20, 0.27, 0.10]) * (1 + 0.22 * bt.noise(N, N, 1.6, rng))[..., None]
        base = np.clip(earth * (1 - moss) + mossy * moss, 0, 1)
        S = 2
        img = Image.fromarray(bt.to8(base)).resize((N * S, N * S), Image.BILINEAR)
        hg = Image.new("L", img.size, 0)
        d, e = ImageDraw.Draw(img), ImageDraw.Draw(hg)
        tones = np.array([(0.42, 0.29, 0.17), (0.50, 0.37, 0.22), (0.34, 0.23, 0.14), (0.56, 0.44, 0.27), (0.30, 0.22, 0.15)])
        t = np.linspace(0, 2 * np.pi, 11)[:-1]
        for i in range(int(count * (1 - 0.6 * green))):
            c = rng.random(2) * N * S
            L, a = rng.uniform(9, 19) * S, rng.uniform(0, 2 * np.pi)
            u, v = L * np.cos(t), L * rng.uniform(0.38, 0.6) * np.sin(t) * (1 - 0.35 * np.cos(t))
            P = np.stack([u * math.cos(a) - v * math.sin(a), u * math.sin(a) + v * math.cos(a)], 1) + c
            q = tuple(int(k) for k in np.clip(tones[rng.integers(5)] * rng.uniform(0.7, 1.15) * 255, 0, 255))
            z = int(rng.uniform(90, 250))
            for ox in (0, N * S, -N * S):
                for oy in (0, N * S, -N * S):
                    lo, hi = P.min(0) + (ox, oy), P.max(0) + (ox, oy)
                    if hi.min() < 0 or lo.max() > N * S:
                        continue
                    pts = [(float(p[0] + ox), float(p[1] + oy)) for p in P]
                    d.polygon(pts, q)
                    e.polygon(pts, z)
        col = np.asarray(img.resize((N, N), Image.BOX), np.float32) / 255
        h = np.asarray(hg.resize((N, N), Image.BOX), np.float32) / 60 + 0.3 * bt.noise(N, N, 2.0, rng)
        write(out, name, mean_to(col, target), h, 1.0, 0.95)
    return draw


def earth(name, target, stones=0.0, wet=0.0, tint=(1.0, 0.93, 0.80)):
    def draw(out):
        rng = seed(name)
        fine, mid, big = (bt.noise(N, N, s, rng) for s in (0.9, 6.0, 48.0))
        t = 0.45 * (1 + 0.10 * fine + 0.10 * mid + 0.10 * big)
        col, h = t[..., None] * np.asarray(tint, np.float32), 0.6 * fine + 1.6 * mid + 2 * big
        if stones:
            dome, sid = st._domes(N, rng, int(2600 * stones), (4, 26), aspect=(1.0, 1.7), embed=0.4)
            on = sid >= 0
            tone = rng.uniform(0.62, 1.25, int(2600 * stones) + 1)[np.maximum(sid, 0)] * 0.50 * (0.75 + 0.35 * dome)
            col = np.where(on[..., None], tone[..., None] * np.array([1.0, 0.985, 0.95]), col)
            h = np.where(on, h + 7 * dome, h)
        write(out, name, mean_to(np.clip(col, 0, 1), target), h, 0.7, np.clip(0.95 - 0.35 * wet + 0.04 * mid, 0.3, 1))
    return draw


def rock(name, target):
    """Banded gneiss with cracks, for the boulders and the rock ground."""
    def draw(out):
        rng = seed(name)
        band = bt.aniso_noise(N, N, 5, 70, rng) * 0.6 + bt.aniso_noise(N, N, 16, 120, rng)
        fine, mid = bt.noise(N, N, 0.8, rng), bt.noise(N, N, 9.0, rng)
        ridge = np.abs(bt.noise(N, N, 34.0, rng))
        crack = np.exp(-(ridge / 0.045) ** 2)
        moss = np.clip(bt.noise(N, N, 30, rng) - 1.0, 0, 1)[..., None]
        t = 0.5 * (1 + 0.09 * band + 0.07 * fine + 0.07 * mid - 0.22 * crack)
        col = t[..., None] * np.array([1.0, 0.985, 0.95]) * (1 - moss) + np.array([0.26, 0.31, 0.15]) * moss
        write(out, name, mean_to(np.clip(col, 0, 1), target), 1.6 * band + fine + 2 * mid - 3 * crack, 0.8, 0.9)
    return draw


def overlay_track(out):
    """The two tyre tracks of a lane: u across the 2.7 m band, v along it; dark, smooth, soft edges."""
    rng = seed("wear_track")
    x = (np.arange(256) + 0.5) / 256 * 2.7 - 1.35
    a = sum(np.exp(-(np.abs(x - c) / 0.27) ** 3) for c in (-0.8, 0.8))[None]
    a = a * np.clip(0.75 + 0.14 * bt.aniso_noise(N, 256, 60, 3, rng) + 0.08 * bt.noise(N, 256, 1.2, rng), 0, 1)
    col = np.full((N, 256, 3), (0.20, 0.20, 0.205), np.float32) * (1 + 0.05 * bt.noise(N, 256, 1, rng))[..., None]
    write(out, "wear_track", np.clip(col, 0, 1), alpha=np.clip(a * 0.40, 0, 1))


def overlay_variation(out):
    """Lighter and darker clouds over the carriageway, no edge at its sides."""
    rng = seed("wear_variation")
    c = bt.noise(N, N, 60, rng) + 0.5 * bt.noise(N, N, 18, rng)
    side = np.clip(np.minimum(np.arange(N), N - 1 - np.arange(N)) / (0.12 * N), 0, 1)[None]
    col = np.where((c > 0)[..., None], np.array([0.62, 0.61, 0.59]), np.array([0.22, 0.22, 0.225])).astype(np.float32)
    write(out, "wear_variation", col, alpha=np.clip(np.abs(c) * 0.13, 0, 0.30) * side)


def overlay_cracks(out):
    """Cracked asphalt: a net of thin dark lines, denser in places, fading out at the sides of the band."""
    rng = seed("wear_cracks")
    from scipy.spatial import cKDTree
    m = 260
    P = rng.random((m, 2)) * N
    Q = np.concatenate([P + (i * N, j * N) for i in (-1, 0, 1) for j in (-1, 0, 1)])
    yy, xx = np.mgrid[0:N, 0:N]
    w = np.stack([xx + 9 * bt.noise(N, N, 9, rng), yy + 9 * bt.noise(N, N, 9, rng)], -1)
    dist, _ = cKDTree(Q).query(w.reshape(-1, 2), k=2)
    g = (dist[:, 1] - dist[:, 0]).reshape(N, N)
    dense = np.clip(0.4 + 0.7 * bt.noise(N, N, 90, rng), 0, 1)
    side = np.clip(np.minimum(np.arange(N), N - 1 - np.arange(N)) / (0.15 * N), 0, 1)[None]
    a = np.exp(-(g / 2.0) ** 2) * dense * side
    write(out, "wear_cracks", np.full((N, N, 3), (0.11, 0.11, 0.115), np.float32), alpha=np.clip(a * 0.85, 0, 1))


def chainlink(out):
    """Wire mesh of 5 cm diamonds, 1 m a tile, galvanised."""
    S, n = 4, 1024
    img = Image.new("L", (n * S // 2, n * S // 2), 0)
    d, m = ImageDraw.Draw(img), n * S // 2
    step = m / 14
    for k in range(-15, 30):
        d.line([(k * step, 0), (k * step + m, m)], 255, 9)
        d.line([(k * step, m), (k * step + m, 0)], 255, 9)
    a = np.asarray(img.resize((n, n), Image.BOX), np.float32) / 255
    col = np.full((n, n, 3), (0.62, 0.64, 0.65), np.float32) * (0.8 + 0.2 * a[..., None])
    write(out, "chainlink", col, alpha=a)


# (name: (leaf colours sRGB, leaf length px, width share, count))
LEAVES = {
    "oak": (((0.30, 0.38, 0.15), (0.36, 0.43, 0.18), (0.25, 0.33, 0.13)), 34, 0.55, 330),
    "beech": (((0.33, 0.43, 0.15), (0.40, 0.49, 0.19), (0.27, 0.37, 0.13)), 28, 0.62, 420),
    "aspen": (((0.40, 0.48, 0.20), (0.46, 0.54, 0.25), (0.33, 0.41, 0.17)), 22, 0.80, 480),
    "holm": (((0.22, 0.29, 0.14), (0.27, 0.34, 0.17), (0.18, 0.24, 0.12)), 22, 0.50, 560),
    "bush": (((0.28, 0.37, 0.15), (0.34, 0.43, 0.18), (0.24, 0.31, 0.13)), 24, 0.55, 520),
    "hedge": (((0.19, 0.28, 0.12), (0.24, 0.33, 0.14), (0.15, 0.23, 0.10)), 14, 0.42, 2300),
}


def leaf_card(kind):
    """512 px picture of a clump of leaves on twigs, cut out."""
    def draw(out):
        rng = seed("leaf_" + kind)
        tones, L0, share, count = LEAVES[kind]
        S, n = 2, 512
        img, mask = Image.new("RGB", (n * S, n * S)), Image.new("L", (n * S, n * S), 0)
        d, e = ImageDraw.Draw(img), ImageDraw.Draw(mask)
        c = n * S / 2
        for _ in range(9):
            a = rng.uniform(0, 2 * np.pi)
            p = [(c, c), (c + 0.42 * n * S * math.cos(a), c + 0.42 * n * S * math.sin(a))]
            d.line(p, (70, 58, 44), 5)
            e.line(p, 255, 5)
        t = np.linspace(0, 2 * np.pi, 13)[:-1]
        for i in range(count):
            r, a = 0.44 * n * S * rng.random() ** 0.55, rng.uniform(0, 2 * np.pi)
            L, w = L0 * S * rng.uniform(0.7, 1.15) / 2, a + rng.normal(0, 0.9)
            u, v = L * np.cos(t), L * share * np.sin(t) * (1 - 0.3 * np.cos(t))
            x, y = r * math.cos(a), r * math.sin(a)
            if kind == "hedge":                             # fills the square: the pictures of a hedge lie side by side
                x, y = (rng.random(2) - 0.5) * n * S
            q = np.stack([u * math.cos(w) - v * math.sin(w) + c + x, u * math.sin(w) + v * math.cos(w) + c + y], 1)
            tone = np.array(tones[rng.integers(3)]) * (0.62 + 0.5 * i / count) * rng.uniform(0.9, 1.1)
            pts = [tuple(p) for p in q.tolist()]
            d.polygon(pts, tuple(int(255 * k) for k in np.clip(tone, 0, 1)))
            e.polygon(pts, 255)
        finish_card(out, "leaf_" + kind, img, mask, n, tones[0])
    return draw


def finish_card(out, name, img, mask, size, fill):
    """Shrinks a drawn cut-out and fills what lies under its transparent part (no dark fringe in the mipmaps)."""
    w, h = (size, size) if np.isscalar(size) else size
    m = np.asarray(mask, np.float32)[..., None] / 255
    f = np.asarray(img, np.float32) / 255 * m + np.asarray(fill, np.float32) * (1 - m)
    col = np.asarray(Image.fromarray(bt.to8(f)).resize((w, h), Image.BOX), np.float32) / 255
    write(out, name, col, alpha=np.asarray(mask.resize((w, h), Image.BOX), np.float32) / 255)


def needle_branch(out):
    """A fir branch from above, the trunk end at the left."""
    rng = seed("leaf_fir")
    S, n = 2, 512
    img, mask = Image.new("RGB", (n * S, n * S)), Image.new("L", (n * S, n * S), 0)
    d, e = ImageDraw.Draw(img), ImageDraw.Draw(mask)
    tones = np.array([(0.17, 0.25, 0.14), (0.21, 0.30, 0.16), (0.14, 0.21, 0.12)])
    M = n * S

    def line(p, c, w):
        d.line(p, c, w)
        e.line(p, 255, w)
    line([(0, M / 2), (0.97 * M, M / 2)], (66, 52, 40), 10)
    for s in np.linspace(0.03, 0.95, 26):
        for side in (-1, 1):
            L = 0.47 * M * (1 - s) ** 0.7 + 0.03 * M
            a = math.radians(rng.uniform(42, 58)) * side
            x0, y0 = s * M, M / 2
            line([(x0, y0), (x0 + L * math.cos(a), y0 + L * math.sin(a))], (60, 52, 38), 4)
            for q in np.arange(0.0, 1.0, 5.5 / L):
                px, py = x0 + q * L * math.cos(a), y0 + q * L * math.sin(a)
                for sg in (-1, 1):
                    b, ln = a + sg * rng.uniform(0.6, 1.1), rng.uniform(17, 30)
                    t = tones[rng.integers(3)] * rng.uniform(0.8, 1.25)
                    line([(px, py), (px + ln * math.cos(b), py + ln * math.sin(b))], tuple(int(255 * v) for v in t), 4)
    finish_card(out, "leaf_fir", img, mask, n, tones[0])


def palm_leaf(out):
    """A fan of narrow blades, its stalk from the bottom middle."""
    rng = seed("leaf_palm")
    S, n = 2, 512
    img, mask = Image.new("RGB", (n * S, n * S)), Image.new("L", (n * S, n * S), 0)
    M = n * S
    for dr, stalk, blade in ((ImageDraw.Draw(img), (112, 118, 60), None), (ImageDraw.Draw(mask), 255, 255)):
        r2 = np.random.default_rng(5)
        dr.line([(M / 2, M), (M / 2, 0.55 * M)], stalk, 14)
        for a in np.linspace(-150, 150, 38):
            t, L = math.radians(a - 90 + r2.normal(0, 1.5)), M * 0.46 * r2.uniform(0.86, 1.0)
            c, k = np.array([M / 2, 0.55 * M]), np.array([math.cos(t), math.sin(t)])
            w = np.array([-k[1], k[0]]) * M * 0.013
            P = [tuple(c), tuple(c + k * L * 0.55 + w), tuple(c + k * L), tuple(c + k * L * 0.55 - w)]
            g = r2.uniform(0.8, 1.2)
            dr.polygon(P, blade or tuple(int(v * g) for v in (72, 98, 46)))
    del rng
    finish_card(out, "leaf_palm", img, mask, n, (0.28, 0.38, 0.18))


def grass_card(name, tones, blades, high, seeds=0.0, spread=0.35):
    """A tuft from the side, rooted along the bottom edge."""
    def draw(out):
        rng = seed(name)
        S, n = 2, 512
        M = n * S
        img, mask = Image.new("RGB", (M, M)), Image.new("L", (M, M), 0)
        d, e = ImageDraw.Draw(img), ImageDraw.Draw(mask)
        for i in range(blades):
            x0 = M * (0.5 + 0.40 * (2 * rng.random() - 1))
            L, lean = M * high * rng.uniform(0.55, 1.0), rng.normal(0, spread)
            s = np.linspace(0, 1, 7)
            x, y = x0 + lean * L * s ** 1.8, M - L * s * (1 - 0.25 * abs(lean) * s)
            w = M * 0.0062 * (1 - s) ** 0.7 + 0.8
            c = np.array(tones[rng.integers(len(tones))]) * (0.65 + 0.45 * i / blades)
            poly = [*zip(x - w, y), *zip((x + w)[::-1], y[::-1])]
            poly = [(float(a), float(b)) for a, b in poly]
            d.polygon(poly, tuple(int(255 * v) for v in np.clip(c, 0, 1)))
            e.polygon(poly, 255)
            if rng.random() < seeds:
                q = [float(x[-1]) - 5, float(y[-1]) - 24, float(x[-1]) + 5, float(y[-1]) + 24]
                d.ellipse(q, (158, 138, 88))
                e.ellipse(q, 255)
        finish_card(out, name, img, mask, n, tones[0])
    return draw


def fern_card(out):
    """One frond, its foot at the bottom middle."""
    S, n = 2, 512
    M = n * S
    img, mask = Image.new("RGB", (M, M)), Image.new("L", (M, M), 0)
    for dr, on in ((ImageDraw.Draw(img), False), (ImageDraw.Draw(mask), True)):
        dr.line([(M / 2, M), (M / 2, 0.03 * M)], 255 if on else (92, 104, 50), 7)
        for s in np.linspace(0.08, 0.97, 30):
            L = M * 0.40 * math.sin(math.pi * min(1.0, s * 0.80 + 0.22)) ** 0.8 * (1.03 - s) ** 0.35
            for sg in (-1, 1):
                a, y0 = math.radians(24), M * (1 - s)
                tip, w = (M / 2 + sg * L * math.cos(a), y0 - L * math.sin(a)), M * 0.011
                dr.polygon([(M / 2, y0 - w), tip, (M / 2, y0 + w)], 255 if on else (76 + int(24 * s), 112 + int(20 * s), 44))
    finish_card(out, "fern", img, mask, n, (0.32, 0.45, 0.18))


def bark(name, target, scale=1.0, birch=False):
    def draw(out):
        rng = seed(name)
        h = bt.aniso_noise(N // 2, N // 2, 40 * scale, 4, rng) + 0.5 * bt.aniso_noise(N // 2, N // 2, 12, 2, rng)
        t = np.clip(0.5 + 0.12 * h, 0, 1)
        if birch:
            t = np.where(bt.aniso_noise(N // 2, N // 2, 2.2, 22, rng) > 1.7, 0.15, 0.6 + 0.03 * h)
        write(out, name, mean_to(np.repeat(t[..., None], 3, 2) * np.array([1.0, 0.95, 0.88]), target), h, 1.6, 0.95)
    return draw


TERRAIN = {"Grass": (107, 103, 72), "GardenGrass": (107, 102, 72), "ForestFloor": (60, 76, 42), "ForestFloor2": (107, 102, 72),
           "Asphalt": (133, 131, 126), "Concrete": (134, 131, 125), "Gravel": (110, 114, 99), "Rock": (105, 103, 86),
           "Mud": (72, 90, 72), "Moss": (84, 108, 88), "Bank": (91, 85, 72)}        # the level's own base colours (stream.json baseFlat)
TEXTURES = {
    "asphalt": pipeline_surface(st.asphalt, "t_road_asphalt", "asphalt", (150, 150, 152), ASPHALT_TILE_M=4.0),
    "sett": pipeline_surface(st.sett, "t_road_sett", "sett"),
    "cobble": pipeline_surface(st.cobble, "t_road_cobble", "cobble"),
    "concrete": concrete("concrete", (158, 155, 148)),
    "kerb": concrete("kerb", (150, 148, 143), joints=1.0),
    "wear_track": overlay_track, "wear_variation": overlay_variation, "wear_cracks": overlay_cracks, "chainlink": chainlink,
    "ter_grass": grass("ter_grass", TERRAIN["Grass"]),
    "ter_gardengrass": grass("ter_gardengrass", TERRAIN["GardenGrass"], length=16, dry=0.05),
    "ter_forestfloor": leaf_litter("ter_forestfloor", TERRAIN["ForestFloor"], green=0.55),
    "ter_forestfloor2": leaf_litter("ter_forestfloor2", TERRAIN["ForestFloor2"], green=0.1),
    "ter_bank": leaf_litter("ter_bank", TERRAIN["Bank"], green=0.35),
    "ter_gravel": earth("ter_gravel", TERRAIN["Gravel"], stones=1.0),
    "ter_rock": rock("ter_rock", TERRAIN["Rock"]),
    "ter_mud": earth("ter_mud", TERRAIN["Mud"], wet=1.0),
    "ter_moss": grass("ter_moss", TERRAIN["Moss"], count=60000, length=8, dry=0.0),
    "rock": rock("rock", (122, 120, 113)),
    "bark_oak": bark("bark_oak", (92, 82, 70)), "bark_beech": bark("bark_beech", (128, 126, 118), 2.0),
    "bark_fir": bark("bark_fir", (84, 68, 56)), "bark_birch": bark("bark_birch", (196, 194, 186), birch=True),
    **{f"leaf_{k}": leaf_card(k) for k in LEAVES}, "leaf_fir": needle_branch, "leaf_palm": palm_leaf, "fern": fern_card,
    "grass_short": grass_card("grass_short", ((0.36, 0.45, 0.17), (0.42, 0.50, 0.20), (0.30, 0.38, 0.14)), 150, 0.75),
    "grass_tall": grass_card("grass_tall", ((0.40, 0.46, 0.20), (0.52, 0.52, 0.28), (0.33, 0.40, 0.16)), 95, 0.97, seeds=0.35, spread=0.22),
}


# ------------------------------------------------------------------------------------------------ meshes
class Part:
    """Triangles of one material in the game's axes (z up), corners in threes, counter-clockwise from outside."""

    def __init__(self):
        self.V, self.T, self.U, self.C = [], [], [], []

    def add(self, V, Nm, U=None, C=(1, 1, 1)):
        V = np.asarray(V, np.float64).reshape(-1, 3)
        self.V.append(V)
        self.T.append(np.broadcast_to(np.asarray(Nm, np.float64), V.shape))
        self.U.append(np.zeros((len(V), 2)) if U is None else np.asarray(U, np.float64).reshape(-1, 2))
        self.C.append(np.broadcast_to(np.asarray(C, np.float64), V.shape))

    def quad(self, p, nm, uv=((0, 1), (1, 1), (1, 0), (0, 0)), C=(1, 1, 1)):
        """p: four corners, counter-clockwise from the front; uv with v down (0 at the top of the picture)."""
        i = [0, 1, 2, 0, 2, 3]
        nm = np.asarray(nm, float)
        self.add(np.asarray(p, float)[i], nm[i] if nm.ndim == 2 else nm, np.asarray(uv, float)[i], C)

    def card(self, p, nm, uv=((0, 1), (1, 1), (1, 0), (0, 0)), C=(1, 1, 1), both=False):
        """A leaf card, its front towards its normals: engines turn the normal of a back face round, and a card seen from
        behind would be black against its neighbours. both: a second card for the other side, with the same normals."""
        p, uv, n = np.asarray(p, float), np.asarray(uv, float), np.asarray(nm, float)
        n = np.broadcast_to(n, (4, 3))
        front = np.cross(p[1] - p[0], p[3] - p[0]) @ n.sum(0) >= 0
        if front or both:
            self.quad(p, n, uv, C)
        if not front or both:
            self.quad(p[::-1], n[::-1], uv[::-1], C)


def godot(a):
    return np.stack([a[:, 0], a[:, 2], -a[:, 1]], 1)


def write_tdm(path, lods):
    """lods: [(end_m, {material: Part})], the finest first."""
    blob, head = bytearray(), []

    def put(a):
        at = len(blob)
        blob.extend(np.ascontiguousarray(a).tobytes())
        return at
    for end, parts in lods:
        surf = []
        for mat, p in sorted(parts.items()):
            V, T, U, C = (np.concatenate(x) for x in (p.V, p.T, p.U, p.C))
            T = T / np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
            C8 = np.column_stack([bt.to8(np.clip(C, 0, 1)), np.full(len(C), 255, np.uint8)])
            K = np.column_stack([np.round(V, 4), np.round(T, 3), np.round(U, 4), C8])
            _, first, inv = np.unique(K, axis=0, return_index=True, return_inverse=True)
            tri = inv.reshape(-1, 3)[:, ::-1]                              # clockwise from outside
            surf.append({"material": mat, "verts": len(first), "indices": int(tri.size),
                         "pos": put(godot(V[first]).astype("<f4")), "normal": put(godot(T[first]).astype("<f4")),
                         "uv": put(U[first].astype("<f4")), "uv2": None, "color": put(C8[first]),
                         "index": put(tri.astype("<u4"))})
        head.append({"end_m": end, "surfaces": surf})
    h = json.dumps({"lods": head}, separators=(",", ":")).encode()
    h += b" " * (-len(h) % 4)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(b"TDM1" + len(h).to_bytes(4, "little") + h + bytes(blob))


def core(part, half, z0, z1, sides):
    """What closes a hedge or a cypress behind its leaves: a dark green prism."""
    a = np.pi / sides + np.linspace(0, 2 * np.pi, sides + 1)
    k = 1 / np.cos(np.pi / sides)
    P = np.stack([np.cos(a) * half[0] * k, np.sin(a) * half[1] * k, 0 * a], 1)
    dark = (0.18, 0.25, 0.11)
    for i in range(sides):
        p, q = P[i], P[i + 1]
        part.quad([p + (0, 0, z0), q + (0, 0, z0), q + (0, 0, z1), p + (0, 0, z1)], (p + q) / np.linalg.norm(p + q), C=dark)
        part.add([(0, 0, z1), p + (0, 0, z1), q + (0, 0, z1)], (0, 0, 1), None, dark)


def limb(part, p0, p1, r0, r1, sides=7, turns=1.0):
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    d = p1 - p0
    L = np.linalg.norm(d)
    d /= L
    x = np.cross(d, (0, 1, 0) if abs(d[1]) < 0.9 else (1, 0, 0))
    x /= np.linalg.norm(x)
    y = np.cross(d, x)
    a = np.linspace(0, 2 * np.pi, sides + 1)
    R = np.cos(a)[:, None] * x + np.sin(a)[:, None] * y
    for i in range(sides):
        part.quad([p0 + R[i] * r0, p0 + R[i + 1] * r0, p1 + R[i + 1] * r1, p1 + R[i] * r1], [R[i], R[i + 1], R[i + 1], R[i]],
                  [(i / sides * turns, L), ((i + 1) / sides * turns, L), ((i + 1) / sides * turns, 0), (i / sides * turns, 0)])


def crown(part, rng, centre, half, cards, size, inner=0.12):
    """Leaf cards through an ellipsoid, normals out of it so that it shades like one volume, darker inside and below."""
    centre, half = np.asarray(centre, float), np.asarray(half, float)
    k = np.arange(cards) + 0.5
    z = 1 - 2 * k / cards
    az = np.pi * (1 + 5 ** 0.5) * k
    for i in range(cards):
        deep = rng.random() < inner
        f = rng.uniform(0.2, 0.5) if deep else rng.uniform(0.62, 0.90)
        r = math.sqrt(1 - z[i] ** 2)
        u = np.array([r * math.cos(az[i]), r * math.sin(az[i]), z[i]])
        s = size * rng.uniform(0.8, 1.15) / 2
        p = centre + u * f * np.maximum(half - 0.55 * s, 0.2 * half)
        nm = u + rng.normal(0, 0.55, 3)
        nm /= np.linalg.norm(nm)
        t1 = np.cross(nm, rng.normal(0, 1, 3))
        t1 /= np.linalg.norm(t1)
        t2 = np.cross(nm, t1)
        P = np.array([p - t1 * s - t2 * s, p + t1 * s - t2 * s, p + t1 * s + t2 * s, p - t1 * s + t2 * s])
        P = centre + np.clip(P - centre, -half, half)
        g = (P - centre) / half ** 2
        part.card(P, g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-9), C=(0.62 if deep else 0.80 + 0.20 * u[2],) * 3, both=True)


# name: kind, leaf, bark, height (m), crown diameter (m), share of the height without leaves
E, I = "/levels/east_coast_usa/art/shapes/trees/", "/levels/italy/art/shapes/trees/trees_italy/"
SPECIES = {"tree_oak": ("oak", "bark_oak", 0.24), "tree_beech": ("beech", "bark_beech", 0.28),
           "tree_aspen": ("aspen", "bark_birch", 0.26), "holm_oak": ("holm", "bark_oak", 0.22)}
BUSHES = ("fluffy_bush", "generibush", "generibush_small")
BOUNDS = json.load(open(os.path.join(REPO, "beamng", "dati", "asset_bounds.json")))
SIZE = {k.rsplit("/", 1)[1].rsplit(".", 1)[0]: v for k, v in BOUNDS.items() if isinstance(v, list)}


def dims(name):
    (x0, y0, z0), (x1, y1, z1) = SIZE[name]
    return x1 - x0, y1 - y0, z0, z1


def broadleaf(name):
    leaf, bk, bare = next(v for k, v in SPECIES.items() if name.startswith(k))
    wx, _, _, h = dims(name)
    if "forest" in name:
        bare = 0.42                                         # a tree of a closed wood has its crown high up
    if "bush" in name:
        bare = 0.05

    def lod(cards, size, limbs, sides):
        rng, parts = seed(name), {f"free_{bk}": Part(), f"free_leaf_{leaf}": Part()}
        t, z0, c = parts[f"free_{bk}"], bare * h, (1 - bare) * h / 2
        r = 0.017 * h + 0.03
        limb(t, (0, 0, -0.3), (0, 0, z0 + 0.9 * c), r, r * 0.45, sides)
        for i in range(limbs):
            a, zb = 2.4 * i + rng.uniform(-0.3, 0.3), z0 + c * rng.uniform(-0.05, 0.7)
            limb(t, (0, 0, zb), (0.3 * wx * math.cos(a), 0.3 * wx * math.sin(a), zb + 0.55 * c), r * 0.42, r * 0.12, 4)
        crown(parts[f"free_leaf_{leaf}"], rng, (0, 0, z0 + c), (wx / 2, wx / 2, c), cards, size)
        return parts
    s = 0.62 * math.sqrt(wx * (1 - bare) * h) * 0.55
    return [(60.0, lod(170, s, 6, 8)), (180.0, lod(64, s * 1.55, 0, 5)), (0, lod(20, s * 2.4, 0, 3))]


def conifer(name):
    wx, _, _, h = dims(name)

    def lod(tiers, per, sides, tilt):
        tiers = max(tiers, min(int(h / (0.4 * wx)), 2 * tiers))
        rng, parts = seed(name), {"free_bark_fir": Part(), "free_leaf_fir": Part()}
        limb(parts["free_bark_fir"], (0, 0, -0.3), (0, 0, 0.96 * h), 0.013 * h + 0.03, 0.02, sides)
        zb = 0.10 * h
        for t in range(tiers):
            q = t / (tiers - 1)
            z, r = zb + (0.95 * h - zb) * q, max(wx / 2 * (1 - q) ** 0.85, 0.3)
            for j in range(per):
                az = 2 * np.pi * j / per + 2.4 * t + rng.uniform(-0.2, 0.2)
                dr, L = math.radians(rng.uniform(10, 26)), r * rng.uniform(0.86, 1.0)
                d = np.array([math.cos(az) * math.cos(dr), math.sin(az) * math.cos(dr), -math.sin(dr)])
                w = np.array([-math.sin(az), math.cos(az), 0.0]) * math.cos(tilt) + np.array([0, 0, math.sin(tilt)]) * rng.choice((-1, 1))
                W, o = max(0.42 * L, 0.25, 0.55 * h / tiers if per < 8 else 0), np.array([0, 0, z])
                nm = np.array([[0, 0, 1], d + (0, 0, 0.9), d + (0, 0, 0.9), [0, 0, 1]])
                parts["free_leaf_fir"].card([o - w * W, o + d * L - w * W, o + d * L + w * W, o + w * W], nm,
                                            C=(0.72 + 0.28 * q,) * 3, both=True)
        for a in (0, math.pi / 2):
            v = np.array([math.cos(a), math.sin(a), 0]) * 0.06 * wx
            o, top = np.array([0, 0, 0.86 * h]), np.array([0, 0, h])
            parts["free_leaf_fir"].card([o + v, top + v, top - v, o - v], (0, 0, 1), both=True)
        return parts
    return [(60.0, lod(17, 8, 7, 0.5)), (180.0, lod(10, 5, 4, 0.7)), (0, lod(6, 4, 3, 0.9))]


def bush(name, leaf="bush"):
    wx, wy, z0, h = dims(name)

    def lod(cards, k):
        p = Part()
        c = (h - max(z0, -0.2)) / 2
        crown(p, seed(name), (0, 0, h - c), (wx / 2, wy / 2, c), cards, k * (wx * wy * h) ** (1 / 3) * 0.42, 0.2)
        return {f"free_leaf_{leaf}": p}
    return [(40.0, lod(70, 1.0)), (0, lod(22, 1.7))]


def cypress(name):
    wx, _, _, h = dims(name)

    def lod(rings, per):
        rng, p, t = seed(name), Part(), Part()
        limb(t, (0, 0, -0.2), (0, 0, 0.5 * h), 0.09, 0.05, 5)
        for i in range(rings):
            q = (i + 0.5) / rings
            r = wx / 2 * math.sin(math.pi * min(1, q * 0.72 + 0.20)) ** 0.8
            for j in range(per):
                a = 2 * np.pi * (j + 0.5 * i) / per + rng.uniform(-0.2, 0.2)
                o = np.array([math.cos(a), math.sin(a), 0])
                w, s = np.array([-o[1], o[0], 0]), h / rings * 1.15
                c = o * r * 0.72 + (0, 0, min(max(q * h, s * 0.75), h - s * 0.75))
                up = np.array([0, 0, 1.0]) - o * 0.12
                p.quad([c - w * r - up * s * .75, c + w * r - up * s * .75, c + w * r * .8 + up * s * .75, c - w * r * .8 + up * s * .75],
                       o + (0, 0, 0.2), C=(0.7 + 0.3 * q,) * 3)
        c = Part()
        core(c, (0.30 * wx, 0.30 * wx), 0.08 * h, 0.80 * h, 6)
        return {"free_leaf_hedge": p, "free_bark_oak": t, "free_prop": c}
    return [(70.0, lod(11, 6)), (0, lod(5, 4))]


def hedge(name):
    """A clipped hedge: a box of leaf pictures with a second, ragged skin outside it."""
    wx, wy, _, h = dims(name)

    def lod(skins):
        p = Part()
        for k in range(skins):
            s = 1 - 0.09 * k
            x, y, z, m = wx / 2 * s, wy / 2 * s, h * s, 0.9
            for (a, b, n) in (((-x, -y), (x, -y), (0, -1, 0.25)), ((x, y), (-x, y), (0, 1, 0.25)),
                              ((x, -y), (x, y), (1, 0, 0.25)), ((-x, y), (-x, -y), (-1, 0, 0.25))):
                L = math.dist(a, b)
                p.quad([(*a, -0.1), (*b, -0.1), (*b, z), (*a, z)], n, [(0, h / m), (L / m, h / m), (L / m, 0), (0, 0)], (0.8 - 0.25 * k,) * 3)
            p.quad([(-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)], (0, 0, 1), [(0, wy / m), (wx / m, wy / m), (wx / m, 0), (0, 0)], (1 - 0.3 * k,) * 3)
        c = Part()
        core(c, (0.42 * wx, 0.40 * wy), -0.1, 0.90 * h, 4)
        return {"free_leaf_hedge": p, "free_prop": c}
    return [(60.0, lod(2)), (0, lod(1))]


def palm(name):
    wx, _, _, h = dims(name)

    def lod(fronds, sides):
        rng, p, t = seed(name), Part(), Part()
        hub = np.array([0, 0, h - 0.16 * wx])
        limb(t, (0, 0, -0.5), hub, 0.17, 0.13, sides, 2)
        for i in range(fronds):
            a, e = 2.4 * i, math.radians(65 - 105 * i / fronds + rng.uniform(-6, 6))
            d = np.array([math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e)])
            w = np.array([-math.sin(a), math.cos(a), 0.0])
            L = wx / 2
            top = hub + d * L
            top[2] = min(top[2], h)
            p.card([hub - w * L * .5, hub + w * L * .5, top + w * L * .5, top - w * L * .5], np.cross(d, w) * (1, 1, -1) + (0, 0, 1),
                   C=(0.8 + 0.2 * math.sin(e),) * 3, both=True)
        return {"free_leaf_palm": p, "free_bark_oak": t}
    return [(80.0, lod(26, 8)), (0, lod(10, 4))]


def rocky(name):
    lo, hi = (np.array(v, float) for v in rf.MODELS[name][:2])

    def lod(sub):
        rng, p = seed(name), Part()
        T = icosphere(sub)
        U = T.reshape(-1, 3)
        planes = rng.normal(size=(16, 3))
        planes /= np.linalg.norm(planes, axis=1, keepdims=True)
        cut = rng.uniform(0.62, 0.95, 16)
        k = np.min(np.where(U @ planes.T > 1e-3, cut / np.maximum(U @ planes.T, 1e-3), 9.0), 1)     # faceted, not a ball
        w = rng.normal(size=(4, 3)) * 5
        P = U * np.minimum(k, 1.0)[:, None] * (1 + 0.035 * np.sin(U @ w.T).sum(1))[:, None]
        P = lo + (P - P.min(0)) / (P.max(0) - P.min(0)) * (hi - lo)
        t = P.reshape(-1, 3, 3)
        nm = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        nm /= np.maximum(np.linalg.norm(nm, axis=1, keepdims=True), 1e-9)
        key = np.unique(np.round(P, 4), axis=0, return_inverse=True)[1].ravel()
        smooth = np.zeros((key.max() + 1, 3))
        np.add.at(smooth, key, np.repeat(nm, 3, 0))
        ax = np.abs(nm).argmax(1)
        uv = np.stack([t[i][:, [a for a in range(3) if a != ax[i]]] for i in range(len(t))]).reshape(-1, 2) / 2.0
        p.add(P, 0.5 * np.repeat(nm, 3, 0) + 0.5 * smooth[key] / np.linalg.norm(smooth[key], axis=1, keepdims=True), uv)
        return {"free_rock": p}
    return [(80.0, lod(3)), (0, lod(1))]


def icosphere(sub):
    g = (1 + 5 ** 0.5) / 2
    V = np.array([(-1, g, 0), (1, g, 0), (-1, -g, 0), (1, -g, 0), (0, -1, g), (0, 1, g), (0, -1, -g), (0, 1, -g), (g, 0, -1), (g, 0, 1),
                  (-g, 0, -1), (-g, 0, 1)], float)
    F = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4),
         (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    T = V[np.array(F)]
    for _ in range(sub):
        a, b, c = T[:, 0], T[:, 1], T[:, 2]
        ab, bc, ca = (a + b) / 2, (b + c) / 2, (c + a) / 2
        T = np.concatenate([np.stack(x, 1) for x in ((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca))])
    return T / np.linalg.norm(T, axis=2, keepdims=True)


def fern(name):
    wx, wy, _, h = dims(name)

    def lod(n):
        rng, p = seed(name), Part()
        for i in range(n):
            a, L = 2 * np.pi * i / n + rng.uniform(-0.25, 0.25), 0.5 * math.sqrt(wx * wy) * rng.uniform(0.8, 1.0)
            o, w = np.array([math.cos(a), math.sin(a), 0]), np.array([-math.sin(a), math.cos(a), 0]) * 0.24 * L * 1.4
            q = [o * 0.03 + (0, 0, -0.05), o * L * 0.55 + (0, 0, h * rng.uniform(0.75, 1.0)), o * L + (0, 0, h * 0.45)]
            for k, (v0, v1) in enumerate(((1, 0.5), (0.5, 0))):
                p.card([q[k] - w, q[k] + w, q[k + 1] + w, q[k + 1] - w], o * 0.3 + (0, 0, 1), [(0, v0), (1, v0), (1, v1), (0, v1)],
                       (0.75 + 0.25 * k,) * 3, both=True)
        return {"free_fern": p}
    return [(30.0, lod(9)), (0, lod(5))]


# the grass of the road sides: half length, half width, height (m) of the pipeline's own pieces (art/shapes/groundcover)
EDGE = {"tuft": (0.32, 0.30, 0.46), "tall": (0.28, 0.30, 0.76), "clump": (1.10, 0.36, 0.45)}


def edge_grass(name):
    kind = name.split("_")[1]
    kind = "clump" if kind == "clump" else "tall" if kind == "tall" else "tuft"
    lx, ly, h = EDGE[kind]
    n = {"tuft": 4, "tall": 4, "clump": 11}[kind]
    rng, near = seed(name), Part()
    lawn = "lawn" in name

    def card(p, c, a, w, z):
        d = np.array([math.cos(a), math.sin(a), 0]) * w
        c = np.asarray(c, float)
        p.card([c - d + (0, 0, -0.03), c + d + (0, 0, -0.03), c + d + (0, 0, z), c - d + (0, 0, z)], (0, 0, 1),
               ((0, 0.99), (1, 0.99), (1, 0.02), (0, 0.02)), (rng.uniform(0.85, 1.0),) * 3, both=True)      # 0.02: no roots from the repeat
    for i in range(n):
        x = 0 if kind != "clump" else rng.uniform(-lx + 0.3, lx - 0.3)
        y = 0 if kind != "clump" else rng.uniform(-ly + 0.2, ly - 0.2) * 0.8
        card(near, (x, y, 0), math.pi * i / 4 + rng.uniform(-0.3, 0.3), min(lx, 0.34), h * rng.uniform(0.7, 1.0) * (0.35 if lawn else 1))
    mat = "free_grass_tall" if kind == "tall" else "free_grass_short"
    return [(0, {mat: near})]


def prop(model):
    """A stand-in of render3d_models with its colours in the vertices."""
    def make(_name):
        T, Nn, C = rm.geometry(model)
        p = Part()
        p.add(np.asarray(T).reshape(-1, 3), np.asarray(Nn).reshape(-1, 3), None, np.repeat(np.asarray(C), 3, 0))
        return [(0, {"free_metal" if model in rm.SHINY else "free_prop": p})]
    return make


def bus_stop(_name):
    """A plain shelter, 4 x 1.6 x 2.5 m, open towards local -y."""
    grey, wood = (0.30, 0.32, 0.34), (0.50, 0.36, 0.22)
    B = [rm.box(x - 0.04, x + 0.04, y - 0.04, y + 0.04, 0, 2.4, grey) for x in (-1.9, 1.9) for y in (-0.7, 0.7)]
    B += [rm.box(-2.0, 2.0, -0.8, 0.8, 2.4, 2.5, grey), rm.box(-1.5, 1.5, 0.35, 0.7, 0.42, 0.48, wood),
          rm.box(-1.86, 1.86, 0.69, 0.71, 0.3, 2.2, (0.62, 0.70, 0.72))]
    T, Nn, C = (np.concatenate([b[k] for b in B]) for k in range(3))
    p = Part()
    p.add(T.reshape(-1, 3), Nn.reshape(-1, 3), None, np.repeat(C, 3, 0))
    return [(0, {"free_prop": p})]


def shapes():
    """{type or file name of the level: (maker, shape it stands for)}"""
    out = {}
    for n in SIZE:
        if n.startswith(tuple(SPECIES)) and "dead" not in n and "chopped" not in n:
            out[n] = broadleaf
        elif n.startswith("tree_douglasfir") and "chopped" not in n:
            out[n] = conifer
        elif n in BUSHES or n in ("holm_oak_bush", "scraggly_bush"):
            out[n] = bush
        elif n.startswith("lush_ferns"):
            out[n] = fern
    out.update(cypress_tree=cypress, cypress_hedge_3m=hedge, fanpalm_short=palm, italy_palm_1_short=palm)
    out.update({n: rocky for n in rf.MODELS})
    for k, count in (("clump_r0", 8), ("clump_r1", 8), ("clump_r2", 8), ("clump_lawn", 8)):
        out.update({f"edge_{k}_{i}": edge_grass for i in range(count)})
    out.update({f"edge_{k}_{c}": edge_grass for k in ("tuft", "tall") for c in "abc"})
    out.update(edge_lawn_a=edge_grass, edge_lawn_b=edge_grass)
    out.update({n: prop(n) for n in rm.MODELS if n not in rf.MODELS and n != "_post"})
    out["italy_city_busstop"] = bus_stop
    return out


# ------------------------------------------------------------------------------------------------ run
def one(job):
    out, kind, name = job
    if kind == "texture":
        TEXTURES[name](out)
    else:
        write_tdm(os.path.join(out, "meshes", name + ".tdm"), shapes()[name](name))
    return name


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("out")
    ap.add_argument("--only", nargs="*", help="names of textures or shapes")
    ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args(argv)
    jobs = [(a.out, "texture", n) for n in TEXTURES] + [(a.out, "mesh", n) for n in shapes()]
    if a.only:
        jobs = [j for j in jobs if j[2] in a.only]
    with ProcessPoolExecutor(a.workers) as ex:
        done = list(ex.map(one, jobs, chunksize=2))
    print(f"{len(done)} assets drawn in {a.out}")


if __name__ == "__main__":
    main()
