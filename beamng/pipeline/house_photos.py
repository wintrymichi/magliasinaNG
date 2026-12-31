"""The surfaces of the generated Ticino houses from free photographs (step house_looks, 2026-12-31, michi: "a livello grafico
sarebbe bello il più realistico possibile, per tipo le case").

bld_textures.py draws plaster, rubble, slabs and tiles with numpy: from a car they look drawn. Here the same surfaces are made
from CC0 photo textures of Poly Haven and ambientCG (names, authors and addresses: godot/CREDITS.md), each brought to
- the size the building shapes give it (a wall repeats every 5 m, rubble and slabs every 3 m, tiles every 4 m: UV_M), so no
  uv changes;
- the mean colour of the texture it takes the place of (MEANS): a vertex colour is the house's tone over that mean, and the far
  levels and far houses (perf_far.py, farbld.py) use the same means.
The stone slabs (piode) are laid here, course by course, out of the grain and stains of two photos: no free photo shows them.

The photos are on the DRAFT release free-house-textures (house_textures.yml: the cloud container cannot reach the two sites). The
results are in git (beamng/dati/case_foto/), so a build needs no download:
    python house_photos.py PHOTOS_DIR [OUT_DIR] [--only NAME ...]
"""
import argparse, io, os, zipfile
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "dati", "case_foto")
SIZE = 2048
UV_M = {"plaster": 5.0, "stone": 3.0, "piode": 3.0, "coppi": 4.0, "tegole": 4.0, "wood": 2.0}
# mean (sRGB, of 255) of the drawn textures of bld_textures.py these take the place of (farbld.TEX_MEAN)
MEANS = {"plaster": (227.3, 226.1, 223.9), "stone": (124.0, 121.0, 114.0), "piode": (179.7, 172.4, 161.3),
         "coppi": (156.5, 146.6, 138.6), "tegole": (187.0, 175.7, 167.1), "wood": (112.0, 92.0, 72.0)}
SOURCES = {     # texture -> the photos it is made of
    "plaster_fine": ("ambientcg_PaintedPlaster017",), "plaster_trowel": ("ambientcg_Plaster003", "ambientcg_Plaster006"),
    "plaster_old": ("ambientcg_Plaster006", "ambientcg_Plaster003", "polyhaven_concrete_wall_003"),
    "stone": ("polyhaven_castle_wall_slates",), "piode": ("polyhaven_granular_concrete", "polyhaven_concrete_wall_003"),
    "coppi": ("polyhaven_clay_roof_tiles",), "tegole": ("polyhaven_roof_09",), "wood": ("polyhaven_weathered_brown_planks",)}


def photo(folder, name):
    """(colour, normal, roughness) of a photo texture as float arrays 0..1, SIZE px."""
    out = []
    with zipfile.ZipFile(os.path.join(folder, name + ".zip")) as z:
        for words, mode in ((("_diff_", "_color.jpg", "albedo"), "RGB"), (("_nor_gl_", "_normalgl"), "RGB"), (("_rough",), "L")):
            n = next((n for n in z.namelist() if any(w in n.lower() for w in words)), None)
            if n is None and mode == "L":                       # some come with occlusion, roughness and metal in one picture
                n = next(n for n in z.namelist() if "_arm_" in n.lower())
                im = Image.open(io.BytesIO(z.read(n))).convert("RGB").split()[1]
            else:
                im = Image.open(io.BytesIO(z.read(n))).convert(mode)
            out.append(np.asarray(im.resize((SIZE, SIZE), Image.LANCZOS), np.float32) / 255)
    return out


def tiled(a, k):
    """The picture k x k times in the same square."""
    im = np.stack([np.asarray(Image.fromarray((c * 255).astype(np.uint8)).resize((SIZE // k, SIZE // k), Image.LANCZOS))
                   for c in np.atleast_3d(a).transpose(2, 0, 1)], -1).astype(np.float32) / 255
    return np.tile(im, (k, k, 1)).squeeze()


def lum(c):
    return c @ np.array([0.30, 0.59, 0.11], np.float32)


def flat(a, sigma):
    """The picture without its large stains (they would repeat on every wall): divided by its own blur."""
    b = gaussian_filter(a, (sigma, sigma) + (0,) * (a.ndim - 2), mode="wrap")
    return a / np.maximum(b, 1e-3)


def to_mean(col, mean):
    """The colour brought to a mean (sRGB of 255) without cutting more than its lightest specks."""
    t = np.asarray(mean, np.float32) / 255
    for _ in range(6):
        col = np.clip(col * (t / np.maximum(col.reshape(-1, 3).mean(0, dtype=np.float64), 1e-3)), 0, 1).astype(np.float32)
    return col


def noise(sigma, seed, aniso=1.0):
    n = gaussian_filter(np.random.default_rng(seed).standard_normal((SIZE, SIZE)).astype(np.float32), (sigma * aniso, sigma), mode="wrap")
    return n / n.std()


def flatten_normal(n, k):
    """The relief of a normal map times k."""
    v = n * 2 - 1
    v[..., :2] *= k
    v[..., 2] = np.maximum(v[..., 2], 0.05)
    return v / np.linalg.norm(v, axis=-1, keepdims=True) * 0.5 + 0.5


def normal_of(h, px):
    """OpenGL normal map of heights h (in the unit of px: metres a pixel)."""
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * px)
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / (2 * px)
    v = np.stack([-dx, dy, np.ones_like(h)], -1)
    return v / np.linalg.norm(v, axis=-1, keepdims=True) * 0.5 + 0.5


def plaster_fine(p):
    c, n, r = p("ambientcg_PaintedPlaster017")
    g = 1 + 0.9 * (flat(lum(tiled(c, 2)), 120) - 1) + 0.010 * noise(90, 1) + 0.008 * noise(260, 2)
    return g[..., None] * np.ones(3), flatten_normal(tiled(n, 2), 0.8), np.clip(tiled(r, 2) * 0.3 + 0.62, 0, 1)


def plaster_trowel(p):
    c, n, r = p("ambientcg_Plaster003")
    c6 = p("ambientcg_Plaster006")[0]
    g = 1 + 0.55 * (flat(lum(tiled(c, 2)), 120) - 1) + 0.35 * (flat(lum(c6), 300) - 1) + 0.012 * noise(200, 3)
    return g[..., None] * np.array([1, 0.998, 0.994]), flatten_normal(tiled(n, 2), 0.7), np.clip(tiled(r, 2) * 0.3 + 0.66, 0, 1)


def plaster_old(p):
    c6, n6, _ = p("ambientcg_Plaster006")
    c3, n3, _ = p("ambientcg_Plaster003")
    s = p("polyhaven_concrete_wall_003")[0]
    dark = np.clip((0.62 - lum(s)) / 0.35, 0, 1)                       # the black lichen of the photo, thinned
    warm = np.clip((s[..., 0] - s[..., 2] - 0.16) / 0.25, 0, 1)
    g = 1 + 0.85 * (flat(lum(c6), 400) - 1) + 0.35 * (flat(lum(tiled(c3, 2)), 120) - 1)
    col = g[..., None] * (1 - 0.20 * dark[..., None]) * (1 - warm[..., None] * np.array([0.0, 0.02, 0.05]))
    v = (flatten_normal(n6, 1.0) + flatten_normal(tiled(n3, 2), 0.9)) - 1
    v[..., 2] = 1
    v /= np.linalg.norm(v, axis=-1, keepdims=True)
    return col, v * 0.5 + 0.5, np.clip(0.88 + 0.03 * noise(8, 5), 0, 1)


def stone(p):
    """The dry walls of the valleys: grey gneiss, little mortar; the photo has yellow mortar."""
    c, n, r = p("polyhaven_castle_wall_slates")
    g = lum(c)[..., None]
    sat = np.clip(c.max(-1) - c.min(-1), 0, 1)[..., None]
    c = g + (c - g) * 0.38
    joint = np.clip((g - 0.52) / 0.25, 0, 1) * np.clip((sat - 0.10) / 0.14, 0, 1)      # light and yellow: mortar
    return c * (1 - 0.42 * joint) * np.array([0.985, 1.0, 1.01]), flatten_normal(n, 1.25), np.clip(r * 0.4 + 0.55, 0, 1)


def piode(p):
    """A roof of gneiss slabs: courses of 17-26 cm showing, slabs 25-75 cm wide with broken edges, 3-5 cm thick."""
    grain = flat(lum(p("polyhaven_granular_concrete")[0]), 60)
    s = p("polyhaven_concrete_wall_003")[0]
    stain = flat(lum(s), 500)
    rng = np.random.default_rng(11)
    M = UV_M["piode"]
    px = M / SIZE
    hs = rng.uniform(0.17, 0.26, 14)
    edges = np.r_[0, np.cumsum(hs / hs.sum() * M)]
    wob = 0.010 * noise(22, 12) + 0.004 * noise(5, 13)                       # m: the broken lower edges
    wox = 0.012 * noise(20, 14) + 0.004 * noise(5, 15)
    Y, X = np.mgrid[0:SIZE, 0:SIZE].astype(np.float32) * px                   # Y down the roof
    y = (Y + wob) % M
    row = np.clip(np.searchsorted(edges, y.ravel(), side="right") - 1, 0, len(hs) - 1).reshape(y.shape)
    f = (y - edges[row]) / (edges[row + 1] - edges[row])                       # 0 under the course above, 1 at the lower edge
    H = np.zeros_like(y)
    tone = np.zeros(y.shape + (3,), np.float32)
    gap = np.zeros_like(y)
    for k in range(len(hs)):
        w = rng.uniform(0.25, 0.75, 9)
        w = np.cumsum(w / w.sum() * M)
        off = rng.uniform(0, M)
        m = row == k
        x = (X[m] + wox[m] + off) % M
        i = np.clip(np.searchsorted(w, x, side="right"), 0, 8)
        lo, hi = np.r_[0, w[:-1]][i], w[i]
        d = np.minimum(x - lo, hi - x)
        thick, tilt = rng.uniform(0.028, 0.050, 9), rng.uniform(-0.03, 0.03, 9)
        H[m] = thick[i] * (0.30 + 0.70 * f[m]) + tilt[i] * (x - (lo + hi) / 2)
        gap[m] = np.clip(1 - d / 0.008, 0, 1)
        v = rng.normal(0, 0.075, 9)
        warm = rng.uniform(-0.03, 0.02, 9) + (rng.random(9) < 0.10) * 0.03       # now and then a rusty slab
        t = (1 + v)[i][:, None] * np.stack([1 + warm[i], np.ones(len(i)), 1 - warm[i]], 1)
        tone[m] = t
    H = H - 0.03 * gap + 0.0016 * noise(9, 16) + 0.0006 * noise(2, 17)
    H = gaussian_filter(H, 0.8, mode="wrap")
    # the shade under each course on the one below it: the first 3 cm
    fm = f * (edges[row + 1] - edges[row])
    shade = 1 - 0.62 * np.clip(1 - fm / 0.030, 0, 1) - 0.45 * gap
    lichen = np.clip(noise(16, 18) * 0.6 + noise(5, 19) * 0.5 - 1.35, 0, 1)[..., None]
    col = tone * (0.55 + 0.45 * grain[..., None]) * (0.45 + 0.55 * stain[..., None]) * np.maximum(shade, 0.18)[..., None]
    col *= (1 + 0.035 * noise(3, 20))[..., None]
    col = col * (1 - 0.5 * lichen) + np.array([1.02, 1.04, 0.90]) * 0.5 * lichen
    return col, normal_of(H * 0.8, px), np.clip(0.80 + 0.05 * noise(12, 21), 0, 1)


def calm(c, sat, contrast):
    """A tile roof's photo with its red taken back (the roof's own colour comes from the aerial photo) and less contrast."""
    g = lum(c)[..., None]
    rel = c / c.reshape(-1, 3).mean(0)
    grey = g / g.mean()
    return (grey + (rel - grey) * sat - 1) * contrast + 1


def coppi(p):
    c, n, r = p("polyhaven_clay_roof_tiles")
    return np.clip(calm(c, 0.55, 0.62), 0.05, None), flatten_normal(n, 1.0), np.clip(r * 0.5 + 0.45, 0, 1)


def tegole(p):
    c, n, r = p("polyhaven_roof_09")
    return np.clip(calm(c, 0.45, 0.62), 0.05, None), flatten_normal(n, 1.0), np.clip(r * 0.5 + 0.42, 0, 1)


def wood(p):
    """Boards under the eaves and rafters: 2 m of planks."""
    c, n, r = p("polyhaven_weathered_brown_planks")
    g = lum(c)[..., None]
    return g + (c - g) * 0.8, n, np.clip(r * 0.5 + 0.45, 0, 1)


MAKERS = {f.__name__: f for f in (plaster_fine, plaster_trowel, plaster_old, stone, piode, coppi, tegole, wood)}

DEEP = ("stone", "piode")            # their relief keeps the full size, half of it does for the others


def build(folder, out=OUT, only=()):
    os.makedirs(out, exist_ok=True)
    kept = {}

    def p(name):
        if name not in kept:
            kept[name] = photo(folder, name)
        return [a.copy() for a in kept[name]]
    for name, f in MAKERS.items():
        if only and name not in only:
            continue
        col, nm, ro = f(p)
        col = to_mean(np.asarray(col, np.float32), MEANS[name.split("_")[0]])
        for a, end, size, q in ((col, "b", SIZE, 88), (nm, "nm", SIZE if name in DEEP else SIZE // 2, 88), (np.asarray(ro), "r", SIZE // 2, 85)):
            im = Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8))
            if size != SIZE:
                im = im.resize((size, size), Image.LANCZOS)
            im.save(os.path.join(out, f"t_casa_{name}_{end}.jpg"), quality=q, subsampling=0 if end == "nm" else 2, optimize=True)
        print(name, (col.reshape(-1, 3).mean(0, dtype=np.float64) * 255).round(1), "over 254:", round(float((col > 0.996).mean()), 4), flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("photos")
    ap.add_argument("out", nargs="?", default=OUT)
    ap.add_argument("--only", nargs="*", default=())
    a = ap.parse_args()
    build(a.photos, a.out, a.only)
