"""What the hand-made pieces of Lavertezzo share (step "lavertezzo"): the frame of the place, its walls of thin beds of
gneiss with a normal map of their own, a house of the village (Casa), the pieces of the level that go (clean).

The frame: u = level x + 2846 (east), v = level y - 29588 (north), z absolute. Outlines are counterclockwise; a Side
(stazioni_kit) is one wall, seen from outside s runs from left to right. Walls, roofs and openings: gottardo_kit.py.
"""
import json
import math

import bng
import gottardo_kit as gk
import numpy as np
import shapely
import stazioni_kit as sk
from breno import Frame
from case_kit import PLASTER
from config import LEVEL_NAME
from gottardo_kit import SMOOTH, hue
from PIL import Image
from scipy import ndimage as ndi
from shapely.geometry import Polygon, box
from stazioni_kit import METAL, pl

GROUP = "lavertezzo"
ORIGIN = (-2846.0, 29588.0)
FRAME = Frame(ORIGIN, (ORIGIN[0] + 1.0, ORIGIN[1]))
MURO, LASTRA, PIODE = "mp_kit_muro", "mp_kit_lastra", "bld_roof_piode"
gk.MEAN.update({MURO: (150.0, 147.0, 140.0), LASTRA: (170.0, 170.0, 168.0)})
gk.TILE.update({MURO: 2.6, LASTRA: 2.0})
GNEISS = (158, 154, 145)                        # the walls of the village
ROOF = (122, 118, 112)                          # its piode
WOOD = (92, 66, 46)


def uv(*pts):
    return [(p[0] - ORIGIN[0], p[1] - ORIGIN[1]) for p in pts]


def turned(c, L, W, az):
    """The outline L x W round the level point c; az: compass direction of the long side, degrees."""
    a = math.radians(az)
    t, n = np.array([math.sin(a), math.cos(a)]), np.array([math.cos(a), -math.sin(a)])
    c = np.array(uv(c)[0])
    return gk.ccw([c + t * x * L / 2 + n * y * W / 2 for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))])


def heading(az):
    """The compass direction as a vector of the frame."""
    return np.array([math.sin(math.radians(az)), math.cos(math.radians(az))])


# ------------------------------------------------------------------ a house
class Casa:
    """One building of the step: P its outline; what stands in the survey's place goes."""
    F = FRAME
    P = ()
    MORE = ()                             # further outlines to cut
    ZLO, ZHI = 505.0, 590.0
    GROW = 0.9

    def outline(self):
        return shapely.unary_union([Polygon(p).buffer(self.GROW) for p in (self.P, *self.MORE)])

    def prop_outline(self):
        return self.outline().buffer(1.2)

    def build(self, A, g):
        self.g = lambda u, v: g(u + ORIGIN[0], v + ORIGIN[1])
        self.A = A
        self.rng = np.random.default_rng(sum(map(ord, type(self).__name__)))
        self.draw(self.m, self.d, A)

    def foot(self, P, down=0.8):
        """The lowest ground round the outline, less down."""
        q = Polygon(P).exterior
        return min(self.g(*q.interpolate(t, normalized=True).coords[0]) for t in np.linspace(0, 1, 25)) - down

    def low(self, s, k=0.6, x=None):
        """The highest ground before the Side s (at x, or along all of it)."""
        return max(self.g(*s.uv(q, k)) for q in ((x,) if x is not None else (0.5, s.L / 2, s.L - 0.5)))

    def shutters(self, s, g, col, frame=0.0):
        x0, z0, x1, z1 = g.bounds
        w = (x1 - x0) / 2
        for a in (x0 - frame - w, x1 + frame):
            if a > 0.03 and a + w < s.L - 0.03:
                s.box(self.d, a, a + w, z0 - 0.02, z1 + 0.02, col, 0.07, 0.025, METAL)
                for z in np.linspace(z0 + 0.09, z1 - 0.09, 3)[:-1]:
                    s.box(self.d, a + 0.06, a + w - 0.06, z, z + (z1 - z0) / 2 - 0.16, tuple(int(c * 0.78) for c in col), 0.078, 0.065, METAL)

    def balcony(self, s, x0, x1, z, out=1.0, col=WOOD, h=1.0, posts=None, flowers=False, slab=None):
        """A wooden gallery along the Side s: floor on beam ends, posts, bars and rail; posts: up to that height."""
        m, d = self.m, self.d
        s.box(m, x0, x1, z - 0.12, z, hue(SMOOTH, slab) if slab else col, out, 0.0, SMOOTH if slab else METAL)
        for x in np.linspace(x0 + 0.15, x1 - 0.15, max(2, int((x1 - x0) / 1.4) + 1)):
            s.box(d, x - 0.07, x + 0.07, z - 0.3, z - 0.12, tuple(int(c * 0.8) for c in col), out - 0.05, 0.0, METAL)
        self.rail(s, x0, x1, z, out, col, h)
        for a, b in ((x0, x0 + 0.05), (x1 - 0.05, x1)):          # the two short ends
            for k in (0.45, 0.72, h - 0.06):
                s.box(d, a, b, z + k, z + k + 0.07, col, out, 0.0, METAL)
        if posts:
            for x in np.linspace(x0 + 0.06, x1 - 0.06, max(2, int((x1 - x0) / 2.6) + 1)):
                s.box(m, x - 0.06, x + 0.06, z, posts, col, out, out - 0.12, METAL)
        if flowers:
            for x in np.arange(x0 + 0.5, x1 - 0.4, 0.8):
                s.box(d, x - 0.3, x + 0.3, z + h - 0.22, z + h - 0.02, (120, 74, 52), out + 0.2, out + 0.02, METAL)
                q = s.uv(x, out + 0.11)
                c = d.F.W(*q, z + h + 0.06)
                d.blob("mp_kit_leaf", c, (0.36, 0.36, 0.17), (196, 52, 58) if self.rng.random() < 0.7 else (220, 120, 140), self.rng, 5)

    def rail(self, s, x0, x1, z, out, col=WOOD, h=1.0, step=0.13):
        d = self.d
        for k in (0.1, h - 0.07):
            s.box(d, x0, x1, z + k, z + k + 0.07, col, out, out - 0.06, METAL)
        for x in np.arange(x0 + 0.06, x1 - 0.03, step):
            s.box(d, x, x + 0.045, z + 0.1, z + h - 0.05, col, out - 0.01, out - 0.045, METAL)

    def rafters(self, s, z, out, col=(84, 66, 50), step=0.9):
        """The ends of the beams under the eaves of the Side s."""
        n = max(1, int(s.L / step))
        for i in range(n + 1):
            x = 0.08 + i * (s.L - 0.16) / n
            s.box(self.d, x - 0.07, x + 0.07, z - 0.17, z, pl(col), out, 0.0)

    def flue(self, u, v, z0, z1, w=0.6):
        """A chimney of stone under a plate of gneiss on four stones."""
        gk.chimney(self.m, u, v, z0, z1, w, w, (150, 146, 138), (120, 118, 114), MURO)


# ------------------------------------------------------------------ the pieces of the level that go
CLEAN = ("roads/surfaces", "roads/sidewalks", "roads/markings", "roads/fences", "roads/guardrails", "walls", "props/photo_details", "props/street",
         "props/osm/furniture")


def clean(zi, lv, take, groups=CLEAN, centre=(-2960.0, 29660.0), reach=700.0):
    """{file: new bytes} of the shapes without the triangles take(centroids, group) picks, and how many went from each."""
    import da_renato as dr
    from optimize_level import parse
    new, gone, pre = {}, {}, f"{lv}/main/MissionGroup/"
    for f in zi.namelist():
        if not (f.startswith(pre) and f.endswith("/items.level.json")):
            continue
        grp = f[len(pre):-len("/items.level.json")]
        if not any(grp == x or grp.startswith(x + "/") for x in groups):
            continue
        rows, keep = [json.loads(x) for x in zi.read(f).decode("utf-8").splitlines() if x.strip()], []
        for o in rows:
            sn, pos = o.get("shapeName", "").lstrip("/"), np.asarray(o.get("position", [0, 0, 0]), float)
            keep.append(o)
            if o.get("class") != "TSStatic" or not sn.endswith(".dae") or sn not in zi.NameToInfo or np.hypot(*(pos[:2] - centre)) > reach:
                continue
            if any(abs(x) > 1e-6 for x in (o.get("rotationMatrix") or [1, 0, 0, 0, 1])[1:4]):
                continue
            s = zi.read(sn).decode("utf-8")
            if not take(parse(s)[0] + pos, grp).any():
                continue
            s2, n, _ = dr.rewrite_dae(s, pos, lambda c, grp=grp: take(c, grp))
            if n:
                gone[sn.rsplit("/", 1)[1]] = n
                new[sn] = s2.encode("utf-8") if "<triangles" in s2 else None
                if new[sn] is None:
                    keep.pop()
        if len(keep) < len(rows):
            new[f] = ("\n".join(json.dumps(o, separators=(",", ":")) for o in keep) + "\n").encode("utf-8")
    return new, gone


# ------------------------------------------------------------------ textures
def muro(rng, n=1024):
    """2.6 m of dry wall of thin beds of gneiss: (colour, normal map), repeating on both sides."""
    y, ids, hgt = 0, np.zeros((n, n), int), np.zeros((n, n))
    k = 0
    while y < n:
        h = int(rng.integers(22, 74))
        if n - y - h < 24:
            h = n - y
        x0 = x = int(rng.integers(0, 200))
        while x < x0 + n:
            w = int(rng.integers(60, 260) * (0.7 + h / 90))
            if x0 + n - x - w < 60:
                w = x0 + n - x
            k += 1
            X = np.arange(x, x + w) % n
            ids[np.ix_(range(y, y + h), X)] = k
            r = np.minimum(np.minimum(np.arange(w), np.arange(w)[::-1])[None], np.minimum(np.arange(h), np.arange(h)[::-1])[:, None])
            hgt[np.ix_(range(y, y + h), X)] = np.minimum(r / 5.0, 1.0) * rng.uniform(0.75, 1.1)
            x += w
        y += h
    # crooked edges
    wob = [ndi.gaussian_filter(rng.normal(0, 1, (n, n)), 7, mode="wrap") * 34 for _ in range(2)]
    yy, xx = np.mgrid[0:n, 0:n]
    j, i = (yy + wob[0]).round().astype(int) % n, (xx + wob[1]).round().astype(int) % n
    ids, hgt = ids[j, i], hgt[j, i]
    hgt = ndi.gaussian_filter(hgt, 1.2, mode="wrap")
    shade, warm = rng.normal(0, 13, k + 1), rng.normal(0.5, 3.6, k + 1)
    fine = ndi.gaussian_filter(rng.normal(0, 1, (n, n)), (1.0, 7), mode="wrap")
    fine /= fine.std()
    spots = ndi.gaussian_filter(rng.random((n, n)), 16, mode="wrap")
    spots = (spots - spots.mean()) / spots.std()
    v = 158 + shade[ids] + fine * 9 + spots * 6
    joint = np.clip(1 - hgt / 0.55, 0, 1)
    v = v * (1 - 0.52 * joint)
    c = np.stack([v + warm[ids], v, v - warm[ids] - 6 * (1 - joint)], -1)
    c *= (np.array([150.0, 147.0, 140.0]) / c.reshape(-1, 3).mean(0))
    H = hgt * 5.0 + fine * 0.35
    dx, dy = (np.roll(H, 1, 1) - np.roll(H, -1, 1)) / 2, (np.roll(H, 1, 0) - np.roll(H, -1, 0)) / 2
    N = np.stack([dx, -dy, np.ones_like(dx) * 1.6], -1)
    N /= np.linalg.norm(N, axis=-1, keepdims=True)
    return (Image.fromarray(np.clip(c, 0, 255).astype(np.uint8)), Image.fromarray(np.clip(N * 127.5 + 127.5, 0, 255).astype(np.uint8)))


def lastra(rng, n=512):
    """2 m of split gneiss: streaks and a few lichens."""
    a = sum(w * ndi.gaussian_filter(rng.normal(0, 1, (n, n)), s, mode="wrap") / g for w, s, g in ((9, (0.8, 9), 0.1), (8, (4, 40), 0.022), (7, 0.7, 0.4)))
    v = 170 + a / a.std() * 13
    sp = ndi.gaussian_filter(rng.random((n, n)), 3, mode="wrap")
    v = np.where(sp > np.percentile(sp, 96), v + 16, v)
    return Image.fromarray(np.clip(np.stack([v, v, v - 2], -1), 0, 255).astype(np.uint8))


def files_of(A, rng):
    out = gk.files_of(A, rng)
    out.pop("scaglie")
    out["muro"], out["muro_nm.normal"] = muro(rng)
    out["lastra"] = lastra(rng)
    return out


def materials(group, rel):
    t = lambda k: f"/levels/{LEVEL_NAME}/{rel}/t_{group}_{k}.png"
    return [x for x in gk.materials(group, rel) if not x["name"].endswith("_scaglie")] + [
        bng.material(f"mp_{group}_muro", color_map=t("muro"), normal_map=t("muro_nm.normal"), roughness=0.9, vert_color=True, ground_type="ROCK"),
        bng.material(f"mp_{group}_lastra", color_map=t("lastra"), roughness=0.85, vert_color=True, ground_type="ROCK")]


__all__ = ["Casa", "FRAME", "GNEISS", "LASTRA", "MURO", "ORIGIN", "PIODE", "PLASTER", "ROOF", "WOOD", "box", "clean", "files_of", "heading", "materials",
           "sk", "turned", "uv"]
