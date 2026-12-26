"""What the hand-made parts of Gandria share (2026-12-26, step "gandria"): the fronts of the old lake village, narrow, tall and weathered,
each written in one call (front), the terraces on white posts over the water, pergolas, drain pipes, rubble walls.

On top of morcote_kit.py (rows of windows in metres from the viewer's left) and facciate.py. All names are parodies.
"""
import numpy as np
import shapely
from shapely.geometry import Polygon, box
import bng
import bellinzona_kit as bk
import case_kit as kit
import facciate as fc
import locarno_case as lc
import lugano_riva as lr
import morcote_kit as mk
from case_kit import PLASTER
from config import LEVEL_NAME
from facciate import DEPTH, STONE, arch, rect
from locarno_castello import rubble
from lugano_riva import METAL
from morcote_kit import Row, left, rows

RUBBLE, LIME = "mp_kit_pietrame", "mp_kit_calce"         # both two-sided: the survey's walls are not all wound outwards
GREY = (196, 190, 180)                                   # the tint of a wall of field stones
WHITE, PIPE = (238, 238, 232), (112, 92, 78)
VINE, OLIVE = (92, 112, 52), (104, 122, 84)
COLOURS = {"p_ocra": (196, 134, 58), "p_celeste": (126, 172, 204), "p_acqua": (92, 138, 122), "p_vino": (142, 44, 44), "p_marrone": (128, 84, 52)}


def casa(name, a, b, z1, draw, z0=268.0, G=None, ends=(0.0, 0.0), back=0.9):
    """The front between a and b, seen from the lake from left to right; its old wall goes. G: the paving at its foot when the
    ground of the level is not the one the house stands on (a quay, a roof below)."""
    def d(f):
        if G is not None:
            f.G = G
        draw(f)
    C = lc.house(name, b, a, z0, z1, d, ends=ends[::-1], back=back)
    C.__name__ = name
    return C


def shade(col, k):
    return tuple(int(max(0, min(255, c * k))) for c in col)


def muted(col, k=0.24):
    """A colour as it looks on old lime plaster: a part of its strength goes, and a little light."""
    m = sum(col) / 3
    return tuple(int((c * (1 - k) + m * k) * 0.965) for c in col)


def ground(f, h, col, doors, mat=PLASTER, tile=2.0, damp=None, trim=None):
    """The lowest storey, h m high. doors: (metres from the viewer's left, width, height, cell[, sill[, "arch"]]). damp: the colour of
    the damp foot, whose upper edge goes up and down as in the photos."""
    G = f.G
    D = [d for d in doors if d[1] / 2 < d[0] < f.L - d[1] / 2]
    holes = [((arch if len(d) > 5 else rect)(left(f, d[0]), G + (d[4] if len(d) > 4 else 0.0), d[1], min(d[2], h - 0.15 - (d[4] if len(d) > 4 else 0.0))), d[3]) for d in D]
    f.wall(f.z0, G + h, col, mat, holes, tile=tile)
    if damp:
        rng = np.random.default_rng(int(f.L * 1000))
        u = np.arange(0.0, f.L + 0.35, 0.35).clip(0, f.L)
        n = np.convolve(rng.random(len(u) + 6), np.ones(7) / 7, "valid")
        top = G + 0.35 + 1.9 * np.clip(n - 0.25, 0, 1) * min(1.0, h / 3)
        foot = Polygon([(0, G - 1.2), (f.L, G - 1.2), *[(a, b) for a, b in zip(u[::-1], top[::-1])]]).buffer(0)
        f.relief(foot.difference(shapely.unary_union([q.buffer(0.05) for q, _ in holes])), DEPTH - 0.01, DEPTH + 0.015, damp)
    if trim:
        for q, _ in holes:
            f.surround(q, trim, 0.13, 0.05, sill=0)
    return G + h


def front(col, R, h=0.0, doors=(), low=None, trim=None, damp=0.92, eave=0.75, stone=False, stone_low=False, pipes=(), more=None):
    """-> draw(f): the lowest storey h m high (colour `low`), the rows R over it, drain pipes at these metres; more(f, z) adds the rest."""
    def draw(f):
        body, c0 = muted(col), muted(low or col)
        t = trim or shade(body, 1.07)
        z = ground(f, h, GREY if stone_low else c0, doors, RUBBLE if stone_low else PLASTER, 4.0 if stone_low else 2.0, None if stone_low or not damp else shade(c0, max(damp, 0.92))) if h else f.z0
        rows(f, z, f.z1, GREY if stone else body, t, R, RUBBLE if stone else PLASTER, tile=4.0 if stone else 2.0)
        if eave:
            mk.roof_edge(f, eave)
        for p in pipes:
            pipe(f, p)
        if more:
            more(f, z)
    return draw


def even(L, n, margin=None):
    """n axes over L m."""
    m = L / n / 2 if margin is None else margin
    return tuple(round(float(x), 2) for x in np.linspace(m, L - m, n)) if n > 1 else (round(L / 2, 2),)


# ------------------------------------------------------------------ pieces on a front
def pipe(f, m, z0=None):
    u, W = left(f, m), f.d.F.W
    f.d.tube(METAL, [W(u, DEPTH + 0.75, f.z1 - 0.05), W(u, DEPTH + 0.07, f.z1 - 0.6), W(u, DEPTH + 0.07, f.G if z0 is None else z0)], 0.05, PIPE, k=5)


def loggia(f, m0, m1, z, h, back=(120, 104, 84), rail="ferro"):
    """A dark open gallery under the roof: what is behind it is drawn, its posts and its railing stand on the wall."""
    a, b = left(f, m1), left(f, m0)
    f.d.picture("mp_kit_atlas", (a + b) / 2, DEPTH, z, b - a, h, "+v", f.A, "ombra", off=0.03)
    for u in np.linspace(a + 0.07, b - 0.07, max(2, int(round((b - a) / 2.2)) + 1)):
        f.d.box(STONE, u - 0.08, u + 0.08, DEPTH, DEPTH + 0.16, z, z + h, back, 2.0, skip=("-v",))
    f.d.box(STONE, a, b, DEPTH, DEPTH + 0.18, z - 0.12, z, back, 2.0, skip=("-v",))
    if rail:
        n = max(1, int(round((b - a) / 1.2)))
        for i in range(n):
            f.sheet((a + (b - a) * i / n, DEPTH + 0.17), (a + (b - a) * (i + 1) / n, DEPTH + 0.17), z, z + 0.95, f.A.cells[rail])


def wood_balcony(f, m, z, w, out=0.95, col=(120, 82, 52), flowers=False):
    """A balcony of planks: slab, posts, boards for a railing."""
    u, d = left(f, m), f.d
    d.box(LIME, u - w / 2, u + w / 2, DEPTH, DEPTH + out, z - 0.12, z, col, 2.0, skip=("-v",))
    for x in np.arange(u - w / 2 + 0.05, u + w / 2, 0.16):
        d.box(LIME, x - 0.045, x + 0.045, DEPTH + out - 0.05, DEPTH + out - 0.01, z, z + 0.9, col, 2.0, skip=("-z", "+z"))
    for x in (u - w / 2 + 0.03, u + w / 2 - 0.03):
        d.box(LIME, x - 0.03, x + 0.03, DEPTH, DEPTH + out, z + 0.05, z + 0.85, shade(col, 0.9), 2.0, skip=("-v",))
    d.box(LIME, u - w / 2, u + w / 2, DEPTH + out - 0.08, DEPTH + out + 0.03, z + 0.88, z + 0.95, shade(col, 1.1), 2.0)
    if flowers:
        f.flowers(u, z + 0.55, w * 0.9, DEPTH + out + 0.08, 0.5)


def terrace(f, m0, m1, z, out, foot=269.0, col=WHITE, posts=True, awning=None, blind_z=2.75, sign=None, flowers=True, roof_posts=True, v0=DEPTH, slab=0.22, rail="ferro", every=3.0):
    """A restaurant's terrace out over the water: deck (one can stand on it), white posts, railing with geraniums, sun blind."""
    a, b, d, W = left(f, m1), left(f, m0), f.d, f.d.F.W
    v1 = v0 + out
    f.m.box(STONE, a, b, v0, v1, z - slab, z, col, 2.0)
    n = max(2, int(round((b - a) / every)) + 1)
    U = np.linspace(a + 0.12, b - 0.12, n)
    for u in U:
        if posts:
            d.tube(LIME, [W(u, v1 - 0.18, foot), W(u, v1 - 0.18, z - slab)], 0.1, WHITE, k=7)
        if awning and roof_posts:
            d.tube(METAL, [W(u, v1 - 0.12, z), W(u, v1 - 0.12, z + blind_z - 0.45)], 0.035, WHITE, k=5)
    k = max(1, int(round((b - a) / 1.2)))
    if rail:
        for i in range(k):
            f.sheet((a + (b - a) * i / k, v1 - 0.05), (a + (b - a) * (i + 1) / k, v1 - 0.05), z, z + 0.95, f.A.cells[rail])
        for u in (a + 0.05, b - 0.05):
            q = max(1, int(round(out / 1.2)))
            for i in range(q):
                f.sheet((u, v0 + (out - 0.05) * i / q), (u, v0 + (out - 0.05) * (i + 1) / q), z, z + 0.95, f.A.cells[rail])
        d.box(METAL, a, b, v1 - 0.08, v1 - 0.02, z + 0.93, z + 0.98, fc.IRON)
    if flowers:
        f.flowers((a + b) / 2, z + 0.5, b - a - 0.2, v1 + 0.03, 0.55)
    if awning:
        f.awning((a + b) / 2, z + blind_z, b - a + 0.2, out + 0.15, awning, 0.55, v=v0)
        d.box(METAL, a - 0.1, b + 0.1, v0, v0 + 0.14, z + blind_z, z + blind_z + 0.12, WHITE)
    if sign:
        f.sign(sign[0], (a + b) / 2, z - slab - sign[2] + 0.12, sign[1], sign[2], v1 - 0.02, "mp_kit_atlas")


def pergola(f, m0, m1, z, out, col=VINE, posts=True, seed=1, v0=DEPTH, thick=1.0):
    """A vine on its frame of poles."""
    a, b, d, W = left(f, m1), left(f, m0), f.d, f.d.F.W
    rng = np.random.default_rng(seed)
    for u in np.arange(a + 0.1, b, 2.2):
        if posts:
            d.tube(LIME, [W(u, v0 + out, min(f.G - 0.6, 268.5)), W(u, v0 + out, z)], 0.05, (120, 104, 84), k=5)
        d.tube(LIME, [W(u, v0, z), W(u, v0 + out, z)], 0.035, (120, 104, 84), k=4)
    for u in np.arange(a, b, 0.62):
        for v in np.arange(v0 + 0.2, v0 + out + 0.1, 0.75):
            if rng.random() < 0.82 * thick:
                c = col if rng.random() < 0.85 else (158, 96, 48)
                d.blob(STONE, W(u + rng.uniform(-0.2, 0.2), v + rng.uniform(-0.2, 0.2), z + rng.uniform(-0.12, 0.2)), (0.5, 0.5, 0.26), shade(c, rng.uniform(0.8, 1.15)), rng, k=6)


def creeper(f, m0, m1, z0, z1, col=VINE, seed=2, n=None):
    """Leaves climbing on a wall."""
    a, b = left(f, m1), left(f, m0)
    rng = np.random.default_rng(seed)
    for _ in range(n or int((b - a) * (z1 - z0) * 1.3)):
        x, y = rng.uniform(a, b), rng.uniform(0, 1)
        if y > 0.4 + 0.6 * np.sin(np.pi * (x - a) / (b - a)):
            continue
        c = col if rng.random() < 0.75 else (166, 82, 44)
        f.d.blob(STONE, f.d.F.W(x, DEPTH + 0.06, z0 + (z1 - z0) * y), (0.42, 0.16, 0.36), shade(c, rng.uniform(0.75, 1.15)), rng, k=5)


def washing(f, m0, m1, z, v, cols=((152, 196, 226), (236, 238, 240), (152, 196, 226), (236, 238, 240))):
    """Clothes on a line."""
    a, b, d = left(f, m1), left(f, m0), f.d
    d.tube(METAL, [d.F.W(a, v, z), d.F.W(b, v, z)], 0.012, WHITE, k=3)
    w = (b - a) / len(cols)
    for i, c in enumerate(cols):
        d.face("mp_kit_tenda", (a + w * i + 0.08, v, z - 1.0), (a + w * (i + 1) - 0.08, v, z - 1.05), (a + w * (i + 1) - 0.08, v, z), (a + w * i + 0.08, v, z), (0, 1, 0), c)


def flag(f, m, z, cols, h=1.5, w=1.1, v=DEPTH + 0.3):
    """A flag hanging down: its two colours side by side."""
    u = left(f, m)
    for i, c in enumerate(cols):
        f.d.face("mp_kit_tenda", (u - w / 2 + w * i / 2, v, z - h), (u - w / 2 + w * (i + 1) / 2, v, z - h), (u - w / 2 + w * (i + 1) / 2, v, z), (u - w / 2 + w * i / 2, v, z), (0, 1, 0), c)


class Tinte(bk.Reskin):
    """The walls of the survey the photos do not show from near, in the colours of their houses instead of the level's bright ones.
    tones: [(polygon, colour, whether of field stones, top of its walls)]; the nearest plan that is high enough gives a wall its colour,
    of two that share the wall the taller one. STONES: which of the two it writes."""
    tones, MAT, TILE, DROP, STONES = (), LIME, 2.0, (), False
    ZLO, ZHI = 1e6, 1e6                                      # cuts nothing but these walls

    def outline(self):
        return box(-0.01, -0.01, 0.01, 0.01)

    @classmethod
    def house(cls, c):
        """The number in tones of the house each point belongs to."""
        P = shapely.points(c[:, :2])
        return np.argmin([np.maximum(shapely.distance(p, P), 0.4) + 5.0 * (c[:, 2] > top + 0.3) - 1e-3 * top for p, _, _, top in cls.tones], axis=0)

    @classmethod
    def takes(cls, c, mat):
        k = super().takes(c, mat) & (mat == "bld_plaster")
        if k.any():
            k[k] = np.array([t[2] for t in cls.tones])[cls.house(c[k])] == cls.STONES
        return k

    def colour(self, c):
        col = np.array([muted(t[1]) for t in self.tones], float)[self.house(c)]
        return col * np.random.default_rng(3).uniform(0.985, 1.015, (len(c), 1))


def tinte(name, tones, stones=False, near=0.35):
    U = shapely.unary_union([p.buffer(near) for p, *_ in tones])
    x, y = U.centroid.coords[0]
    return type(name, (Tinte,), {"poly": U, "tones": tones, "F": kit.Frame((x, y), (x + 1.0, y)), "STONES": stones, **({"MAT": RUBBLE, "TILE": 4.0} if stones else {})})


class Coppi(bk.Reskin):
    """The tiled roofs again in the old brown barrel tiles of the village, their rows along the slope."""
    AGAIN, DROP, MAT, TILE = ("bld_roof_tegole", "bld_roof_coppi", "bld_roof_piode", "bld_roof_metal"), (), "mp_kit_coppi", 3.0
    ZLO, ZHI = 1e6, 1e6
    outline = Tinte.outline

    @classmethod
    def takes(cls, c, mat):
        return shapely.contains_xy(cls.poly, c[:, 0], c[:, 1]) if mat in cls.AGAIN else np.zeros(len(c), bool)

    def build(self, A, g):
        for tri in self.parts:
            n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
            n /= np.linalg.norm(n, axis=1)[:, None] + 1e-9
            n *= np.where(n[:, 2:] < 0, -1, 1)
            down = np.c_[n[:, :2], np.zeros(len(n))]
            flat = np.hypot(*n[:, :2].T) < 0.03
            down[flat] = (0.0, 1.0, 0.0)
            down[:, :2] /= np.hypot(*down[:, :2].T)[:, None]
            along = np.c_[-down[:, 1], down[:, 0], np.zeros(len(n))]
            q = np.cross(along, n)                           # down the slope, in its plane
            uv = np.stack([np.einsum("tij,tj->ti", tri, along), np.einsum("tij,tj->ti", tri, q)], -1) / self.TILE
            k = 0.94 + 0.12 * np.modf(np.abs(np.floor(tri[..., 0].mean(1) / 9) * 0.37 + np.floor(tri[..., 1].mean(1) / 9) * 0.61))[0]
            P, N, T, C = self.m.parts.setdefault(self.MAT, ([], [], [], []))
            P.extend(tri)
            N.extend(np.repeat(n[:, None], 3, 1))
            T.extend(uv)
            C.extend(np.repeat(np.c_[k, k, k, np.ones(len(k))][:, None], 3, 1))


# ------------------------------------------------------------------ pictures
def dim(w, h, rng):
    """The shade of an open gallery: a wall, a door, a window behind."""
    from PIL import Image, ImageDraw
    im = Image.new("RGBA", (w, h), (84, 74, 62, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, w, int(h * 0.3)], fill=(46, 40, 34, 255))
    for x in range(int(w * 0.08), w - 40, int(w * 0.3)):
        d.rectangle([x, int(h * 0.34), x + 44, h], fill=(50, 40, 32, 255))
        d.rectangle([x + 62, int(h * 0.38), x + 102, int(h * 0.7)], fill=(70, 84, 94, 255))
    return im


def tiles(rng, n=1024, cols=15, rows_=9):
    """3 m of old barrel tiles: brown, rust, straw and grey ones, the shade between the rows, some lichen."""
    from PIL import Image
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    cw, rh = n / cols, n / rows_
    ci = (xx // cw).astype(int) % cols
    off = rng.uniform(0, rh * 0.35, cols)[ci]
    ri = ((yy + off) // rh).astype(int) % rows_
    pal = np.array([(146, 114, 94), (156, 118, 96), (130, 106, 92), (168, 138, 114), (138, 126, 112), (148, 108, 86)], np.float32)
    col = (pal[rng.integers(0, len(pal), rows_ * cols)] * rng.uniform(0.86, 1.1, (rows_ * cols, 1)))[ri * cols + ci]
    t = (xx % cw) / cw                                       # the round of the tile, the channel between two
    round_ = 0.55 + 0.52 * np.sqrt(np.clip(1 - ((t - 0.5) / 0.5) ** 2, 0, 1))
    v = ((yy + off) % rh) / rh
    lip = np.where(v > 0.93, 0.68, 1.0 - 0.10 * (1 - v))
    im = col * (round_ * lip)[..., None]
    spots = np.asarray(Image.fromarray((rng.random((48, 48)) * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC), np.float32)
    k = np.clip((spots - 178) / 60, 0, 0.55)[..., None]
    im = im * (1 - k) + np.array((168, 164, 142), np.float32) * k * round_[..., None]
    return Image.fromarray(np.clip(im + rng.normal(0, 5, (n, n, 1)), 0, 255).astype(np.uint8))


def cells(A, rng):
    mk.cells(A, rng)
    A.put("ombra", dim(360, 210, rng))
    for k, c in COLOURS.items():
        A.put(k, fc.louvre(50, 180, c))
    A.put("porta_blu", fc.panel_door(100, 210, (84, 122, 148)))
    A.put("porta_legno", fc.panel_door(100, 210, (112, 70, 44), 1))
    A.put("f_bianca", fc.window(80, 120, rng, frame=(236, 236, 230), bars=2, curtain=False, sky=64))
    A.put("f_rossa", fc.window(100, 170, rng, frame=(116, 44, 40), bars=3, curtain=False, sky=56))


def textures(seed, pictures):
    """-> a function for kit.run_step."""
    def make():
        rng = np.random.default_rng(seed)
        f = fc.files(rng)
        f["pietrame"], f["calce"], f["coppi"] = rubble(rng), f["sasso"], tiles(rng)
        return f, lr.atlas(rng, cells, pictures)
    return make


def materials(group, rel):
    t = lambda k: f"/levels/{LEVEL_NAME}/{rel}/t_{group}_{k}.png"
    return fc.materials(group, rel) + [bng.material(f"mp_{group}_{k}", color_map=t(k), roughness=0.92, vert_color=True, ground_type="ASPHALT", extra=lc.WALL_TWO_SIDED)
                                       for k in ("pietrame", "calce", "coppi")]


def gone(name, poly, z1):
    """What the survey has inside poly up to z1 goes, walls and roof: an open terrace stands there."""
    p = Polygon(poly)
    x, y = p.centroid.coords[0]

    class Gone(bk.Reskin):
        @classmethod
        def takes(cls, c, mat):
            if not mat.startswith(("bld_", "mp_house", "mp_far")):
                return np.zeros(len(c), bool)
            return shapely.contains_xy(cls.poly, c[:, 0], c[:, 1]) & (c[:, 2] < z1)

        def build(self, A, g):
            pass
    Gone.__name__ = name
    Gone.poly, Gone.F = p, kit.Frame((x, y), (x + 1.0, y))
    return Gone
