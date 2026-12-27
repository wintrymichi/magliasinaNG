"""What the hand-made pieces of Giornico share (2026-12-27, michi: "vai falli tutti", number 7 of the second list; step
"giornico"): the frame of the place, its two masonries (the squared granite of San Nicolao, the rough gneiss of the bridges),
small pieces of Romanesque stone work.

The village: u = level x + 400 (east), v = level y - 45600 (north), z absolute. The church and each bridge have a frame of their
own along their axis; the ground is asked in level metres whatever the frame.
"""
import bng
import gottardo_kit as gk
import lavertezzo_kit as lk
import numpy as np
import shapely
from breno import Frame
from config import LEVEL_NAME
from gottardo_kit import SMOOTH, hue
from lavertezzo_kit import LASTRA, MURO, PIODE
from PIL import Image
from scipy import ndimage as ndi

GROUP = "giornico"
ORIGIN = (-400.0, 45600.0)
FRAME = Frame(ORIGIN, (ORIGIN[0] + 1.0, ORIGIN[1]))
CONCI = "mp_kit_conci"                          # squared granite in courses of changing height
gk.MEAN[CONCI] = (196.0, 193.0, 186.0)
gk.TILE[CONCI] = 4.0
GRANITE = (182, 178, 170)                       # San Nicolao in the sun
RUST = (168, 148, 126)                          # the browner stones of its arches
ROOF = (112, 105, 96)                           # its piode
DARK = (38, 37, 36)


def uv(*pts):
    """Level points as points of the village's frame."""
    return [(p[0] - ORIGIN[0], p[1] - ORIGIN[1]) for p in pts]


class Casa(lk.Casa):
    F = FRAME
    ZLO, ZHI = 370.0, 440.0

    def build(self, A, g):
        self.g = lambda u, v: g(*self.F.W(u, v, 0.0)[:2])
        self.A = A
        self.rng = np.random.default_rng(sum(map(ord, type(self).__name__)))
        self.draw(self.m, self.d, A)

    def feet(self):
        """Where it stands on the ground: no loose stone there."""
        return self.outline()


def level(b, g=None):
    """The outline of b (or the plan polygon g of its frame) in level metres."""
    return shapely.transform(b.outline() if g is None else g, lambda c: np.array([b.F.W(*p, 0.0)[:2] for p in c]))


def putlogs(d, s, shape, rng, dx=2.1, dz=1.15, z0=1.6, holes=None, size=0.13):
    """The square holes the scaffolding left in rows in the wall `shape` of the Side s."""
    if holes is not None:
        shape = shape.difference(holes.buffer(0.25))
    x0, a, x1, b = shape.bounds
    for i, z in enumerate(np.arange(a + z0, b - 0.3, dz)):
        for x in np.arange(x0 + 0.9 + (i % 2) * 0.35, x1 - 0.4, dx):
            q = shapely.box(x - size / 2, z, x + size / 2, z + size)
            q = shapely.affinity.translate(q, float(rng.uniform(-0.25, 0.25)), float(rng.uniform(-0.06, 0.06)))
            if shape.contains(q):
                s.panel(d, lk.METAL, q, DARK, 0.006)


def voussoirs(d, s, x, z, r, width, rng, out=0.03, n=11, cols=(GRANITE, RUST), mat=LASTRA, half=np.pi / 2):
    """The wedge stones of a round arch: springing line at z, inner radius r."""
    t = np.linspace(-half, half, n + 1)
    for i in range(n):
        a, b = t[i] + 0.008 / r, t[i + 1] - 0.008 / r
        k = np.linspace(a, b, 3)
        g = shapely.Polygon([(x + r * np.sin(q), z + r * np.cos(q)) for q in k] + [(x + (r + width) * np.sin(q), z + (r + width) * np.cos(q)) for q in k[::-1]])
        c = np.asarray(cols[int(rng.random() < 0.4) % len(cols)], float) * rng.uniform(0.88, 1.06)
        s.plate(d, g, hue(mat, tuple(c)), 0.0, out, mat, gk.TILE[mat])


# ------------------------------------------------------------------ textures
def conci(rng, n=1024):
    """4 m of squared granite: courses of 10 to 45 cm, long blocks, a few of them rusty: (colour, normal map), repeating."""
    px = n / 4.0
    ids, edge = np.zeros((n, n), int), np.zeros((n, n), np.float32)
    y, k = 0, 0
    while y < n:
        h = int((rng.uniform(0.09, 0.17) if rng.random() < 0.45 else rng.uniform(0.2, 0.42)) * px)
        if n - y - h < 0.09 * px:
            h = n - y
        x0 = x = int(rng.integers(0, n))
        while x < x0 + n:
            w = int(min(max(h * rng.uniform(1.3, 4.5), 0.3 * px), 1.25 * px))
            if x0 + n - x - w < 0.3 * px:
                w = x0 + n - x
            k += 1
            X = np.arange(x, x + w) % n
            ids[np.ix_(range(y, y + h), X)] = k
            r = np.minimum(np.minimum(np.arange(w), np.arange(w)[::-1])[None], np.minimum(np.arange(h), np.arange(h)[::-1])[:, None])
            edge[np.ix_(range(y, y + h), X)] = np.minimum(r / 3.5, 1.0)
            x += w
        y += h
    wob = [ndi.gaussian_filter(rng.normal(0, 1, (n, n)), 14, mode="wrap") * 50 for _ in range(2)]
    yy, xx = np.mgrid[0:n, 0:n]
    j, i = (yy + wob[0]).round().astype(int) % n, (xx + wob[1]).round().astype(int) % n
    ids, edge = ids[j, i], ndi.gaussian_filter(edge[j, i], 0.8, mode="wrap")
    tone, warm = rng.normal(0, 9, k + 1), np.abs(rng.normal(1.0, 2.4, k + 1))
    rust = rng.random(k + 1) < 0.045
    tone[rust] -= 16
    warm[rust] += rng.uniform(6, 14, rust.sum())
    fine = ndi.gaussian_filter(rng.normal(0, 1, (n, n)), 0.8, mode="wrap")
    cloud = ndi.gaussian_filter(rng.normal(0, 1, (n, n)), (22, 14), mode="wrap")
    v = 196 + tone[ids] + fine / fine.std() * 7 + cloud / cloud.std() * 6
    v = v * (1 - 0.46 * (1 - edge))
    c = np.stack([v + warm[ids], v - 0.2 * warm[ids], v - 1.5 * warm[ids]], -1)
    c *= np.array(gk.MEAN[CONCI]) / c.reshape(-1, 3).mean(0)
    H = edge * 4.0 + fine / fine.std() * 0.3 + tone[ids] * 0.02
    dx, dy = (np.roll(H, 1, 1) - np.roll(H, -1, 1)) / 2, (np.roll(H, 1, 0) - np.roll(H, -1, 0)) / 2
    N = np.stack([dx, -dy, np.full_like(dx, 1.8)], -1)
    N /= np.linalg.norm(N, axis=-1, keepdims=True)
    return Image.fromarray(np.clip(c, 0, 255).astype(np.uint8)), Image.fromarray(np.clip(N * 127.5 + 127.5, 0, 255).astype(np.uint8))


def files_of(A, rng):
    out = lk.files_of(A, rng)
    out["conci"], out["conci_nm.normal"] = conci(rng)
    return out


def materials(group, rel):
    t = lambda k: f"/levels/{LEVEL_NAME}/{rel}/t_{group}_{k}.png"
    return lk.materials(group, rel) + [
        bng.material(f"mp_{group}_tinta", color_map=t("atlas"), roughness=0.6, vert_color=True, ground_type="METAL"),
        bng.material(f"mp_{group}_conci", color_map=t("conci"), normal_map=t("conci_nm.normal"), roughness=0.9, vert_color=True, ground_type="ROCK")]


__all__ = ["CONCI", "Casa", "DARK", "FRAME", "GRANITE", "GROUP", "LASTRA", "MURO", "ORIGIN", "PIODE", "ROOF", "RUST", "SMOOTH", "files_of", "hue", "level", "materials",
           "putlogs", "uv", "voussoirs"]
