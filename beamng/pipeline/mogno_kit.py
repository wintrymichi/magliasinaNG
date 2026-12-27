"""What the hand-made pieces of Mogno share (2026-12-27, michi: "vai falli tutti", number 10 of the second list; step "mogno"): the
village's frame, the stones of Mario Botta's church and of its square, the logs, the whitewash and the dry stone of the houses.

Every stone is drawn by code; the pictures looked at are named in docs/mogno_foto.md. A vertex colour only darkens a picture, so the
light stones (white Peccia marble) are drawn light and used with FULL.
"""
import airolo_kit as ak
import bng
import gottardo_kit as gk
import numpy as np
from config import LEVEL_NAME
from lavertezzo_kit import muro
from PIL import Image
from scipy import ndimage as ndi

GROUP = "mogno"
MOGNO = ak.Paese((-16700.0, 48540.0), "mogno_case.json")
FULL = (255, 255, 255)
CORSI, RIGATO, GRANITO, SCURO = "mp_kit_corsi", "mp_kit_rigato", "mp_kit_granito", "mp_kit_scuro"
LASTRE, STRISCE, VETRO = "mp_kit_lastre", "mp_kit_strisce", "mp_kit_vetro"
TRONCHI, CALCE, MURO, ASSI = "mp_kit_tronchi", "mp_kit_calce", "mp_kit_muro", "mp_kit_assi"
PIODE, PRATO = "mp_kit_piode", "mp_kit_prato"
COURSE = 0.4                             # one dark and one white course of the church together
SIZE = {CORSI: (4.0, 6 * COURSE), RIGATO: (1.2, 1.2), GRANITO: (3.0, 3.0), SCURO: (3.0, 3.0), LASTRE: (4.0, 4.0), STRISCE: (3.0, 2.86),
        TRONCHI: (2.0, 2.0), CALCE: (3.0, 3.0), MURO: (2.6, 2.6), ASSI: (2.0, 2.0),
        PIODE: (3.0, 3.0), PRATO: (3.0, 3.0)}      # metres of one picture (across, up)
gk.TILE.update({k: v[0] for k, v in SIZE.items()})
gk.MEAN.update({k: FULL for k in SIZE})   # hue() with these gives the picture times the colour


def cloud(rng, n, s, a, m=None):
    """Smooth noise, seamless: spread a, spots of s px (down, across)."""
    g = ndi.gaussian_filter(rng.normal(0, 1, (m or n, n)), s, mode="wrap")
    return g / g.std() * a


def picture(v, warm=0.0):
    """Grey values and their warmth (red up, blue down) as a picture."""
    return Image.fromarray(np.clip(np.stack([v + warm, v, v - warm], -1), 0, 255).astype(np.uint8))


def normal(H, k=1.0):
    """The normal map of the heights H (px); y as the level's other maps have it."""
    dx, dy = (np.roll(H, 1, 1) - np.roll(H, -1, 1)) / 2 * k, (np.roll(H, 1, 0) - np.roll(H, -1, 0)) / 2 * k
    N = np.stack([dx, -dy, np.ones_like(dx)], -1)
    N /= np.linalg.norm(N, axis=-1, keepdims=True)
    return Image.fromarray(np.clip(N * 127.5 + 127.5, 0, 255).astype(np.uint8))


def bricks(rng, w, h, rows, long, joint, wild=0.35):
    """Courses of blocks on w x h px. rows: their heights in px; long: the mean length of each course's blocks.
    -> (number of the block, distance to its edge in px)."""
    ids, edge, k, y = np.zeros((h, w), int), np.zeros((h, w)), 0, 0
    for r, lm in zip(rows, long):
        cuts = [0]
        while w - cuts[-1] > lm * 1.6:
            cuts.append(cuts[-1] + int(lm * rng.uniform(1 - wild, 1 + wild)))
        cuts.append(w)
        s = int(rng.integers(0, w))
        for a, b in zip(cuts[:-1], cuts[1:]):
            k += 1
            X = (np.arange(a, b) + s) % w
            d = np.minimum(np.minimum(np.arange(b - a), np.arange(b - a)[::-1])[None], np.minimum(np.arange(r), np.arange(r)[::-1])[:, None])
            ids[np.ix_(range(y, y + r), X)], edge[np.ix_(range(y, y + r), X)] = k, d
        y += r
    return ids, np.clip(edge / joint, 0, 1)


def corsi(rng, w=2048, h=1024):
    """4 x 2.4 m of the church: six times two rows of rough dark gneiss and, over them, one of white marble."""
    e = np.round(np.linspace(0, h, 7)).astype(int)
    rows, long, white = [], [], []
    for a, b in zip(e[:-1], e[1:]):                       # from the top: the marble, then the dark rows
        m = round((b - a) * 0.31)
        q = (b - a - m) // 2
        rows += [m, q, b - a - m - q]
        long += [360, 190, 230]
        white += [1, 0, 0]
    ids, edge = bricks(rng, w, h, rows, long, 3.0)
    W = np.repeat(np.array(white, bool), rows)[:, None]
    tone = rng.normal(0, 1, ids.max() + 1)[ids]
    split = cloud(rng, w, (1.6, 7), 1.0, h) + 0.8 * cloud(rng, w, (5, 26), 1.0, h)     # the split face of the gneiss
    vein = cloud(rng, w, (5, 40), 1.0, h)
    dark = 84 + 9 * tone + 11 * split + 5 * cloud(rng, w, 60, 1.0, h)
    pale = 214 + 6 * tone + 6 * vein + 3 * cloud(rng, w, 1.0, 1.0, h)
    v = np.where(W, pale, dark) * (0.6 + 0.4 * edge)
    H = edge * 3 + np.where(W, 0.6 + 0.3 * vein, split * 1.1)
    return picture(v, np.where(W, 4.0, -2.0)), normal(H, 0.8)


def rigato(rng, n=1024):
    """1.2 m of the marble under the roof: upright grooves every 0.1 m."""
    x = np.arange(n) / n * 12 % 1
    g = np.clip(np.minimum(x, 1 - x) / 0.09, 0, 1)[None]
    v = (218 + cloud(rng, n, (60, 8), 5) + rng.normal(0, 4, 12)[(np.arange(n) * 12 // n)][None]) * (0.62 + 0.38 * g)
    return picture(v, 4.0), normal(np.repeat(g, n, 0) * 7, 0.7)


def granito(rng, n=1024, base=150, spread=6, rows=(170, 180, 160, 174, 170, 170), long=260):
    """3 m of blocks of grey granite, picked with the point chisel."""
    ids, edge = bricks(rng, n, n, rows, [long] * len(rows), 3.0)
    grain = cloud(rng, n, 1.1, 1.0)
    v = (base + spread * rng.normal(0, 1, ids.max() + 1)[ids] + 12 * grain + 6 * cloud(rng, n, 40, 1.0)) * (0.68 + 0.32 * edge)
    return picture(v, 1.0), normal(edge * 4 + grain * 0.7 + cloud(rng, n, 7, 1.0), 0.7)


def scuro(rng, n=1024):
    """3 m of the dark walls round the court: rough courses of gneiss."""
    rows = [68, 60, 72, 64, 66, 70, 62, 66, 60, 74, 64, 68, 66, 70, 94]
    ids, edge = bricks(rng, n, n, rows, [150] * len(rows), 3.0)
    split = cloud(rng, n, (1.6, 6), 1.0) + 0.8 * cloud(rng, n, (5, 22), 1.0)
    v = (98 + 10 * rng.normal(0, 1, ids.max() + 1)[ids] + 10 * split + 6 * cloud(rng, n, 50, 1.0)) * (0.62 + 0.38 * edge)
    return picture(v, -1.0), normal(edge * 3 + split * 1.1, 0.8)


def lastre(rng, n=1024):
    """4 m of the court: long slabs of split gneiss, thin light joints."""
    rows = [128] * 8
    ids, edge = bricks(rng, n, n, rows, [270] * 8, 2.0)
    s = 0.5 * cloud(rng, n, (2, 14), 1.0) + cloud(rng, n, (14, 40), 0.8)
    v = 124 + 6 * rng.normal(0, 1, ids.max() + 1)[ids] + 5 * s
    return picture(np.where(edge < 0.9, 158.0, v), -1.0), normal(edge * 1.5 + s * 0.5, 0.7)


def strisce(rng, n=1024):
    """3 x 2.86 m of the square: strips of white marble, on end, between dark joints; one band of dark gneiss across."""
    ids, edge = bricks(rng, n, n, [51] * 19 + [55], [260] * 20, 1.0)
    ids, edge = ids.T, edge.T                             # the strips run up the picture, to the church
    d = ndi.distance_transform_edt(np.pad(edge > 0.01, 4, mode="wrap"))[4:-4, 4:-4]
    stone = np.clip((d - 5) / 3, 0, 1)
    v = 74 + stone * (118 + 11 * rng.normal(0, 1, ids.max() + 1)[ids] + cloud(rng, n, (30, 5), 5)) + cloud(rng, n, 2, 4)
    H = stone * 4
    a = int(n * 0.42 / 2.86)
    bi, be = bricks(rng, n, a, [a], [330], 2.0)
    s = cloud(rng, n, (2, 9), 1.0, a)
    v[:a] = (92 + 7 * rng.normal(0, 1, bi.max() + 1)[bi] + 8 * s) * (0.65 + 0.35 * be)
    H[:a] = be * 3 + s
    w = np.where(np.arange(n)[:, None] < a, -1.0, 7 * stone)
    return picture(v, w), normal(H, 0.6)


def tronchi(rng, n=1024, k=8):
    """2 m of a log wall: k round trunks of larch, weathered, with cracks along them."""
    y = np.arange(n) / n * k % 1
    r = np.sqrt(np.clip(1 - (2 * y - 1) ** 2, 0, 1))[:, None]                          # the round of the trunk
    row = np.arange(n) * k // n
    grain = cloud(rng, n, (1.2, 60), 1.0) + 0.6 * cloud(rng, n, (5, 140), 1.0)
    crack = np.clip(cloud(rng, n, (1.4, 70), 1.0) - 2.0, 0, 1)
    v = (104 + 8 * rng.normal(0, 1, k)[row][:, None] + 11 * grain) * (0.32 + 0.68 * r ** 0.7) * (1 - 0.5 * crack)
    im = np.stack([v * 1.12, v * 0.86, v * 0.66], -1)
    return Image.fromarray(np.clip(im, 0, 255).astype(np.uint8)), normal(np.repeat(r, n, 1) * n / k * 0.3 + grain * 0.8, 0.9)


def calce(rng, n=1024):
    """3 m of rubble under old whitewash: bumps, bare stones here and there."""
    big = cloud(rng, n, 16, 1.0)
    bare = 0.55 * np.clip((cloud(rng, n, (14, 26), 1.0) + 0.7 * cloud(rng, n, 7, 1.0) - 2.1) * 1.6, 0, 1)
    v = (206 + 5 * big + 7 * cloud(rng, n, 70, 1.0) + cloud(rng, n, 1.5, 3)) * (1 - bare) + bare * (138 + 14 * cloud(rng, n, (4, 12), 1.0))
    return picture(v, 7.0), normal(big * 3.2 - bare * 3 + cloud(rng, n, 4, 0.8), 0.8)


def assi(rng, n=512, k=11):
    """2 m of old upright boards."""
    c = np.arange(n) * k // n
    v = 118 + rng.normal(0, 11, k)[c][None] + cloud(rng, n, (40, 1.2), 8)
    v = v * np.where(np.arange(n) * k % n < k * 3, 0.45, 1.0)[None]
    return Image.fromarray(np.clip(np.stack([v * 1.1, v * 0.88, v * 0.7], -1), 0, 255).astype(np.uint8))


def piode(rng, n=1024):
    """3 m of a roof of split slabs of gneiss: no two alike, ragged lower edges, each course throwing its shadow on the next."""
    e = np.round(np.linspace(0, n, 13)).astype(int)
    ids, _ = bricks(rng, n, n, list(np.diff(e)), [115] * 12, 2.0, 0.5)
    y, x = np.mgrid[0:n, 0:n]
    j = (y + ndi.gaussian_filter1d(rng.normal(0, 1, (12, n)), 6, axis=1, mode="wrap")[np.searchsorted(e, y, side="right") - 1, x] * 14).round().astype(int) % n
    ids = ids[j, x]
    row = np.searchsorted(e, j, side="right") - 1
    t = (j - e[row]) / np.diff(e)[row]                            # 0 under the course above, 1 at the slab's own lower edge
    side = np.minimum.reduce([(ids == np.roll(ids, s, 1)) for s in (1, 2, -1)])
    split = cloud(rng, n, (3, 11), 1.0)
    v = 134 + 13 * rng.normal(0, 1, ids.max() + 1)[ids] + 7 * split + 6 * cloud(rng, n, 50, 1.0)
    v = v * (0.5 + 0.5 * np.clip(t / 0.16, 0, 1)) * np.where(side, 1.0, 0.6) + 16 * np.clip((t - 0.9) * 10, 0, 1)
    return picture(v, 1.5), normal(t * 9 + split * 0.6, 0.8)


def prato(rng, n=512):
    g = 100 + cloud(rng, n, 1.0, 10) + cloud(rng, n, 24, 8)
    return Image.fromarray(np.clip(np.stack([g * 0.84, g * 1.12, g * 0.55], -1), 0, 255).astype(np.uint8))


def grey_muro(rng):
    """Lavertezzo's dry wall with less colour in its stones: the gneiss of Val Lavizzara is grey."""
    im, nm = muro(rng)
    a = np.asarray(im, np.float32)
    g = a.mean(-1, keepdims=True)
    return Image.fromarray(np.clip(g + (a - g) * 0.35 + np.array([2.0, 0.0, -4.0]), 0, 255).astype(np.uint8)), nm


def files_of(A, rng):
    out = gk.files_of(A, rng)
    out.pop("scaglie")
    for k, f in (("corsi", corsi), ("rigato", rigato), ("granito", granito), ("scuro", scuro), ("lastre", lastre), ("strisce", strisce),
                 ("tronchi", tronchi), ("calce", calce), ("muro", grey_muro), ("piode", piode)):
        out[k], out[k + "_nm.normal"] = f(rng)
    out["assi"], out["prato"] = assi(rng), prato(rng)
    return out


def materials(group, rel):
    t = lambda k: f"/levels/{LEVEL_NAME}/{rel}/t_{group}_{k}.png"
    mat = lambda k, rough, ground: bng.material(f"mp_{group}_{k}", color_map=t(k), normal_map=t(k + "_nm.normal"), roughness=rough, vert_color=True, ground_type=ground)
    return [x for x in gk.materials(group, rel) if not x["name"].endswith("_scaglie")] + [
        mat("corsi", 0.85, "ROCK"), mat("rigato", 0.7, "ROCK"), mat("granito", 0.85, "ROCK"), mat("scuro", 0.88, "ROCK"), mat("lastre", 0.8, "ASPHALT"),
        mat("strisce", 0.85, "ASPHALT"), mat("tronchi", 0.88, "WOOD"), mat("calce", 0.92, "ROCK"), mat("muro", 0.9, "ROCK"), mat("piode", 0.9, "ROCK"),
        bng.material(f"mp_{group}_prato", color_map=t("prato"), roughness=0.97, vert_color=True, ground_type="GRASS"),
        bng.material(f"mp_{group}_assi", color_map=t("assi"), roughness=0.9, vert_color=True, ground_type="WOOD"),
        bng.material(f"mp_{group}_vetro", color_map=t("white"), roughness=0.08, metallic=0.0, vert_color=True, ground_type="METAL")]


# ------------------------------------------------------------------ surfaces with these pictures
def band(m, mat, P, lo, hi, col=FULL, s0=0.0, out=None, zero=0.0):
    """An upright strip along the plan line P: from the heights lo to hi (one value for each point, or one for all), the picture running
    along it from s0 m, its foot at the height `zero`. It looks to the right of P, or away from the point `out`."""
    P = np.asarray(P, float)
    lo, hi = np.broadcast_to(lo, len(P)), np.broadcast_to(hi, len(P))
    a, b = SIZE[mat]
    s = s0
    for i in range(len(P) - 1):
        e = P[i + 1] - P[i]
        L = float(np.hypot(*e))
        if L < 1e-6 or (hi[i] - lo[i] < 1e-4 and hi[i + 1] - lo[i + 1] < 1e-4):
            s += L
            continue
        n = np.array([e[1], -e[0]]) / L
        if out is not None and n @ ((P[i] + P[i + 1]) / 2 - out) < 0:
            n = -n
        q = [(*P[i], lo[i]), (*P[i + 1], lo[i + 1]), (*P[i + 1], hi[i + 1]), (*P[i], hi[i])]
        m.face(mat, *q, (*n, 0), col, uvs=[((s + t) / a, (p[2] - zero) / b) for p, t in zip(q, (0, L, L, 0))])
        s += L
    return s


def floor(m, mat, geom, zf, col=FULL, step=2.0, o=(0.0, 0.0), axis=(1.0, 0.0), up=True):
    """A floor over the plan geom at the heights zf(u, v) (or one), in cells of `step`; its picture lies along `axis` from o."""
    import shapely
    import stazioni_kit as sk
    a, b = SIZE.get(mat, (gk.TILE.get(mat, 1.0),) * 2)
    t = np.asarray(axis, float) / np.hypot(*axis)
    q = np.array([-t[1], t[0]])
    zz = zf if callable(zf) else lambda u, v: zf
    x0, y0, x1, y1 = geom.bounds
    cells = [geom] if not callable(zf) else [geom.intersection(shapely.box(i * step, j * step, (i + 1) * step, (j + 1) * step))
                                              for i in range(int(np.floor(x0 / step)), int(np.ceil(x1 / step)))
                                              for j in range(int(np.floor(y0 / step)), int(np.ceil(y1 / step)))]
    for g in cells:
        for p in sk._polys(g):
            for tri in shapely.constrained_delaunay_triangles(p).geoms:
                P = np.array([(*c, zz(*c)) for c in np.array(tri.exterior.coords)[:3]])
                n = np.cross(P[1] - P[0], P[2] - P[0])
                n = n / max(np.linalg.norm(n), 1e-9) * (1 if (n[2] > 0) == up else -1)
                n3 = np.array([*(n[0] * m.F.T + n[1] * m.F.N), n[2]])
                m.tri(mat, [m.F.W(*c) for c in P], n3, [((c[:2] - o) @ t / a, (c[:2] - o) @ q / b) for c in P], col)
