"""What the hand-made places on top of Monte Generoso share (2026-12-26, michi: "vai tutti", number 15 of the list; step
"generoso"): slanted wall planes, the banded stone of the Fiore di pietra, railings with wire mesh, floors laid over the
uneven ground of the level, the ground itself.

Two frames: FIORE for the tower and its terrace (origin the middle of the tower, u along the terrace, v to its left) and
FRAME for all the rest (u = level x - 11735 east, v = level y + 6845 north). z is absolute in both.
"""
import math

import bng
import gottardo_kit as gk
import numpy as np
import shapely
import stazioni_kit as sk
from breno import Frame
from config import LEVEL_NAME
from gottardo_kit import METAL, hue
from PIL import Image, ImageFilter
from shapely.geometry import Polygon, box
from stazioni_kit import CUT, Side

ORIGIN = (11735.0, -6845.0)
FRAME = Frame(ORIGIN, (ORIGIN[0] + 1.0, ORIGIN[1]))
CENTRE, AXIS = (11734.7, -6845.46), 31.9            # the tower, from the survey: middle, bearing of the terrace (deg from east)
FIORE = Frame(CENTRE, (CENTRE[0] + math.cos(math.radians(AXIS)), CENTRE[1] + math.sin(math.radians(AXIS))))
GNEIS, GLASS, WOOD, CONCRETE, PAVE, GRAVEL = "mp_kit_gneis", "mp_kit_vetro", "mp_kit_doghe", "mp_kit_cemento", "mp_kit_opus", "mp_kit_gravel"
MASON = "mp_kit_muro"                               # squared rubble, light grey: the chapel, the dry walls
BLOCKS = "mp_kit_conci"                             # the smooth grey blocks of the terrace wall
STONE = (174, 172, 166)
GALV = (150, 156, 160)
gk.MEAN.update({GNEIS: (170.0, 168.0, 163.0), BLOCKS: (184.0, 183.0, 179.0), MASON: (172.0, 168.0, 158.0), WOOD: (148.0, 137.0, 124.0), CONCRETE: (200.0, 199.0, 195.0), PAVE: (150.0, 150.0, 148.0), GRAVEL: (150.0, 150.0, 150.0)})
gk.TILE.update({GNEIS: 4.0, BLOCKS: 3.6, MASON: 3.0, WOOD: 2.0, CONCRETE: 4.0, PAVE: 6.0, GRAVEL: 1.5})


def uv(*pts):
    """Level points as points of FRAME."""
    return [(p[0] - ORIGIN[0], p[1] - ORIGIN[1]) for p in pts]


def to_fiore(*pts):
    """Level points as points of FIORE."""
    return [tuple(float(x) for x in FIORE.uv(np.array(p, float))) for p in pts]


# ------------------------------------------------------------------ planes in space
class Pane:
    """A plane of a frame: o its origin, es to the right for who looks at it, eq up along it (3-vectors of the frame)."""

    def __init__(self, o, es, eq):
        self.o, self.es, self.eq = (np.asarray(x, float) for x in (o, es, eq))
        self.es, self.eq = self.es / np.linalg.norm(self.es), self.eq / np.linalg.norm(self.eq)
        self.n = np.cross(self.es, self.eq)

    def P(self, s, q, o=0.0):
        return self.o + s * self.es + q * self.eq + o * self.n

    @staticmethod
    def _w(m, n):
        xy = n[0] * m.F.T + n[1] * m.F.N
        return np.array([xy[0], xy[1], n[2]])

    def panel(self, m, mat, geom, col, o=0.0):
        """The piece geom (s, q); the texture lies in courses of z, so that the bands go on round every corner."""
        T = gk.TILE.get(mat, 1.0)
        c = hue(mat, col)
        for poly in sk._polys(geom):
            for t in shapely.constrained_delaunay_triangles(poly).geoms:
                P = [self.P(s, q, o) for s, q in np.array(t.exterior.coords)[:3]]
                m.tri(mat, [m.F.W(*p) for p in P], self._w(m, self.n), [((p @ self.es) / T, p[2] / T) for p in P], c)

    def rims(self, m, mat, geom, col, o0, o1, holes_only=False):
        T = gk.TILE.get(mat, 1.0)
        c = hue(mat, col)
        for poly in sk._polys(geom):
            poly = shapely.geometry.polygon.orient(poly)
            for ring in ([] if holes_only else [poly.exterior]) + list(poly.interiors):
                R = np.array(ring.coords)
                for p, q in zip(R[:-1], R[1:]):
                    e = q - p
                    L = np.hypot(*e)
                    if L < 1e-6:
                        continue
                    W = [m.F.W(*self.P(*x, o)) for x, o in ((p, o0), (q, o0), (q, o1), (p, o1))]
                    m.quad(mat, W, self._w(m, e[1] / L * self.es - e[0] / L * self.eq), [(0, o0 / T), (L / T, o0 / T), (L / T, o1 / T), (0, o1 / T)], c)

    def plate(self, m, mat, geom, col, o0, o1):
        self.panel(m, mat, geom, col, o1)
        self.rims(m, mat, geom, col, o0, o1)

    def window(self, m, d, geom, col, cols, rows, reveal=0.3, frame=(168, 172, 176), bar=0.07, glass=(44, 62, 94), blind=()):
        """A glazed opening `geom` set back by `reveal`: the metal round it, the glass, the bars at the lines cols (s) and
        rows (q); blind: pieces of light opaque glass. The wall round it is the caller's."""
        self.rims(m, METAL, box(*geom.buffer(1.0).bounds).difference(geom), frame, -reveal, 0.03, holes_only=True)
        self.plate(d, METAL, geom.buffer(0.1, join_style="mitre").difference(geom), frame, 0.0, 0.03)
        self.panel(m, GLASS, geom, glass, -reveal)
        for g in blind:
            self.panel(d, GLASS, g, (150, 182, 208), -reveal + 0.01)
        x0, y0, x1, y1 = geom.bounds
        bars = [box(c - bar / 2, y0, c + bar / 2, y1) for c in cols] + [box(x0, r - bar / 2, x1, r + bar / 2) for r in rows]
        bars.append(geom.difference(geom.buffer(-bar, join_style="mitre")))
        self.plate(d, METAL, shapely.unary_union(bars).intersection(geom), (52, 58, 66), -reveal, -reveal + 0.06)


def upright(p, d):
    """The vertical plane through the frame point p (u, v), s running along d, q = z."""
    return Pane((p[0], p[1], 0.0), (d[0], d[1], 0.0), (0.0, 0.0, 1.0))


# ------------------------------------------------------------------ floors and railings
def flat(m, mat, geom, z, col, up=True):
    sk.m_flat(m, mat, geom, z, hue(mat, col), gk.TILE.get(mat, 1.0), up)


def cloth(m, mat, geom, zf, col, step=2.0, skirt=None, skirt_mat=CONCRETE, skirt_col=(176, 174, 168)):
    """A floor of any shape at the heights zf(u, v), in cells of `step`; skirt: how far its edge goes down."""
    T = gk.TILE.get(mat, 1.0)
    c = hue(mat, col)
    x0, y0, x1, y1 = geom.bounds
    for i in range(int(math.floor(x0 / step)), int(math.ceil(x1 / step))):
        for j in range(int(math.floor(y0 / step)), int(math.ceil(y1 / step))):
            for poly in sk._polys(geom.intersection(box(i * step, j * step, (i + 1) * step, (j + 1) * step))):
                for t in shapely.constrained_delaunay_triangles(poly).geoms:
                    P = np.array([(*p, zf(*p)) for p in np.array(t.exterior.coords)[:3]])
                    n = np.cross(P[1] - P[0], P[2] - P[0])
                    n = n / max(np.linalg.norm(n), 1e-9)
                    m.tri(mat, [m.F.W(*p) for p in P], Pane._w(m, n if n[2] > 0 else -n), [(p[0] / T, p[1] / T) for p in P], c)
    if skirt:
        for poly in sk._polys(geom):
            R = np.array(shapely.geometry.polygon.orient(poly).exterior.segmentize(step).coords)
            for a, b in zip(R[:-1], R[1:]):
                e = (b - a) / max(np.hypot(*(b - a)), 1e-9)
                m.face(skirt_mat, (*a, zf(*a) - skirt), (*b, zf(*b) - skirt), (*b, zf(*b)), (*a, zf(*a)), (e[1], -e[0], 0), hue(skirt_mat, skirt_col), 4.0)


def railing(m, d, A, pts, z, h=1.1, post=2.0, col=GALV, mesh="rete"):
    """A galvanised railing along the frame points: flat posts, two rails, panels of wire mesh. z: a number or z(u, v)."""
    zf = z if callable(z) else (lambda u, v: z)
    for a, b in zip(pts[:-1], pts[1:]):
        a, b = np.asarray(a, float), np.asarray(b, float)
        n = max(1, int(round(np.hypot(*(b - a)) / post)))
        X = [a + (b - a) * i / n for i in range(n + 1)]
        Z = [zf(*x) for x in X]
        for i in range(n + 1):
            s = Side(X[i], X[i] + (b - a))
            s.box(m, -0.05, 0.05, Z[i] - 0.3, Z[i] + h, col, 0.03, -0.03, METAL)
        for i in range(n):
            s = Side(X[i], X[i + 1])
            for q, w in ((h, 0.06), (0.86 * h, 0.03), (0.14 * h, 0.04)):
                g = Polygon([(0, Z[i] + q - w), (s.L, Z[i + 1] + q - w), (s.L, Z[i + 1] + q), (0, Z[i] + q)])
                s.plate(m, g, col, -0.03, 0.03, METAL)
            if mesh:
                g = Polygon([(0.08, Z[i] + 0.16 * h), (s.L - 0.08, Z[i + 1] + 0.16 * h), (s.L - 0.08, Z[i + 1] + 0.84 * h), (0.08, Z[i] + 0.84 * h)])
                s.fill(d, A, mesh, g, 0.0, CUT)
                back = Side(X[i + 1], X[i])
                g = Polygon([(s.L - x, y) for x, y in g.exterior.coords[:-1]])
                back.fill(d, A, mesh, g, 0.0, CUT)


def table(m, u, v, z, turn=0.0, top=(120, 112, 104), chair=(84, 88, 92), n=4, r=0.42):
    """A small square table with n chairs."""
    c, s = math.cos(turn), math.sin(turn)
    at = lambda a, b: (u + a * c - b * s, v + a * s + b * c)

    def slab(cx, cy, a, b, z0, z1, col):
        P = [at(cx + x * a, cy + y * b) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        m.prism(METAL, P, z0, z1, col, bottom=False)
    slab(0, 0, r, r, z + 0.71, z + 0.75, top)
    slab(0, 0, 0.04, 0.04, z, z + 0.71, chair)
    slab(0, 0, 0.24, 0.24, z, z + 0.03, chair)
    for i in range(n):
        dx, dy = ((1, 0), (-1, 0), (0, 1), (0, -1))[i]
        x, y = dx * (r + 0.3), dy * (r + 0.3)
        slab(x, y, 0.21, 0.21, z + 0.42, z + 0.46, chair)
        slab(x + dx * 0.21, y + dy * 0.21, 0.02 if dx else 0.21, 0.02 if dy else 0.21, z + 0.46, z + 0.86, chair)
        for q in (-1, 1):
            for w in (-1, 1):
                slab(x + q * 0.18, y + w * 0.18, 0.015, 0.015, z, z + 0.42, chair)


def ground(root):
    """height(x, y) of the level: the top of the paved surfaces and of the railway's ballast, else the terrain."""
    from breno import Ground
    from markings_net import read_items, shape_tris, up_faces
    from road_mesh import TriSurface
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    g = Ground(root, lv)
    T = []
    f = f"{lv}/main/MissionGroup/roads/surfaces/items.level.json"
    if f in zi.NameToInfo:
        for m, t in shape_tris(zi, lv, read_items(zi, f)).items():
            if not m.startswith(("mp_road_wall", "mp_bridge_parapet")):
                c = t.mean(1)
                T.append(up_faces(t[(c[:, 0] > 11440) & (c[:, 0] < 11900) & (c[:, 1] > -7045) & (c[:, 1] < -6470)]))
    T = [t for t in T if len(t)]
    S = TriSurface(np.concatenate(T)) if T else None

    def height(x, y):
        z = float(g(x, y))
        if S is not None:
            h = S.height(float(x), float(y), "near", np.array([z + 0.3]))[0]
            if np.isfinite(h) and abs(h - z) < 1.6:
                return max(z, float(h))
        return z
    return height


# ------------------------------------------------------------------ textures
def _noise(rng, n, k, amp):
    im = Image.fromarray((rng.random((k, k)) * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC)
    return (np.asarray(im, np.float32) / 255 - 0.5) * 2 * amp


def banded(rng, n=1024):
    """4 m of the tower's stone: 17 pairs of a smooth and a split course, light joints, stones 0.6 - 0.9 m long."""
    im = np.zeros((n, n), np.float32)
    e = np.round(np.linspace(0, n, 35)).astype(int)
    fine = rng.normal(0, 1, (n, n)).astype(np.float32)
    rough = np.asarray(Image.fromarray(np.clip(128 + 40 * rng.normal(0, 1, (n, n)), 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.6)), np.float32) - 128
    for i in range(34):
        y0, y1 = e[i], e[i + 1]
        split = i % 2
        base = 152 if split else 188
        x = int(rng.integers(0, 120))
        cuts = [x]
        while cuts[-1] < n + x - 150:
            cuts.append(cuts[-1] + int(rng.integers(150, 235)))
        row = np.zeros(n, np.float32)
        for a, b in zip(cuts, cuts[1:] + [n + x]):
            row[np.arange(a, b) % n] = base + rng.normal(0, 7)
        band = row[None] + (rough[y0:y1] * 2.6 + fine[y0:y1] * 5 if split else fine[y0:y1] * 3)
        for a in cuts:
            band[:, [a % n, (a + 1) % n]] = 176 if split else 200
        im[y0:y1] = band
        if split:
            im[y0:y0 + 3] *= 0.74                                # the shadow under the smooth course
        im[y1 - 1:y1] = 196
    im += _noise(rng, n, 9, 5)
    rgb = im[..., None] * np.array([1.0, 0.99, 0.96])
    return Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8))


def boards(rng, n=512):
    """2 m of the deck: boards 0.14 m wide, weathered brown."""
    y, x = np.mgrid[0:n, 0:n]
    k = 14
    b = y * k // n
    im = 150 + rng.normal(0, 9, k)[b] + 5 * np.sin(x / 7.0 + b * 2.1 + _noise(rng, n, 24, 3)) + rng.normal(0, 4, (n, n))
    im[(y * k % n) < k * 3] *= 0.55
    return Image.fromarray(np.clip(im[..., None] * np.array([1.0, 0.92, 0.83]), 0, 255).astype(np.uint8))


def concrete(rng, n=512):
    im = 200 + _noise(rng, n, 6, 7) + _noise(rng, n, 40, 4) + rng.normal(0, 3, (n, n))
    for q in (0, n // 2):
        im[q:q + 2] *= 0.86
        im[:, q:q + 2] *= 0.86
    return Image.fromarray(np.clip(im[..., None] * np.array([1.0, 0.995, 0.975]), 0, 255).astype(np.uint8))


def blocks(rng, n=1024):
    """3.6 m of smooth concrete blocks, 0.6 x 0.3 m in half bond, fine joints."""
    im = np.zeros((n, n), np.float32)
    e = np.round(np.linspace(0, n, 13)).astype(int)
    w = np.round(np.linspace(0, n, 7)).astype(int)
    for i in range(12):
        for j in range(6):
            X = (np.arange(w[j], w[j + 1]) + (i % 2) * (n // 12)) % n
            im[e[i]:e[i + 1], X] = 184 + rng.normal(0, 6)
            im[e[i]:e[i + 1], X[:2]] = 152
        im[e[i]:e[i] + 2] = 152
    im += _noise(rng, n, 60, 5) + rng.normal(0, 4, (n, n))
    return Image.fromarray(np.clip(im[..., None] * np.array([1.0, 0.995, 0.975]), 0, 255).astype(np.uint8))


def masonry(rng, n=1024):
    """3 m of squared rubble in uneven courses: stones from grey to beige, rough faces, recessed joints."""
    im = np.full((n, n, 3), 118.0, np.float32)
    rough = np.asarray(Image.fromarray((rng.random((n // 6, n // 6)) * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC), np.float32) - 128
    y = 0
    while y < n:
        h = int(rng.integers(38, 84))
        h = n - y if n - y - h < 38 else h
        x, end = 0, n
        off = int(rng.integers(0, 90))
        while x < end:
            w = int(rng.integers(60, 190))
            w = end - x if end - x - w < 60 else w
            X = (np.arange(x + 3, x + w - 3) + off) % n
            parts = [(y, y + h)] if h < 58 or rng.random() < 0.6 else [(y, y + h // 2), (y + h // 2, y + h)]
            for a, b in parts:
                c = np.array([176, 172, 162]) + rng.normal(0, 13) + rng.normal(0, 5) * np.array([1.0, 0.35, -0.8])
                im[np.ix_(np.arange(a + 3, b - 3), X)] = c
            x += w
        y += h
    im += (rough * 0.13)[..., None] + rng.normal(0, 5, (n, n, 1))
    return Image.fromarray(np.clip(im, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.7))


def opus(rng, n=1024, k=11):
    """6 m of polygonal stone slabs with light joints, seamless."""
    P = (np.stack(np.meshgrid(np.arange(k), np.arange(k)), -1).reshape(-1, 2) + rng.uniform(0.08, 0.92, (k * k, 2))) * n / k
    col = rng.normal(142, 11, k * k)
    from scipy.spatial import cKDTree
    Q = np.concatenate([P + (dx * n, dy * n) for dx in (-1, 0, 1) for dy in (-1, 0, 1)])
    y, x = np.mgrid[0:n, 0:n]
    dist, ix = cKDTree(Q).query(np.stack([x, y], -1).reshape(-1, 2), k=2)
    A, B = Q[ix[:, 0]], Q[ix[:, 1]]
    edge = (dist[:, 1] ** 2 - dist[:, 0] ** 2) / (2 * np.maximum(np.hypot(*(A - B).T), 1e-6))
    im = col[ix[:, 0] % (k * k)] + rng.normal(0, 5, n * n)
    im = np.where(edge < 4.5, 196 + rng.normal(0, 6, n * n), im).reshape(n, n) + _noise(rng, n, 16, 5)
    return Image.fromarray(np.clip(im[..., None] * np.array([0.99, 1.0, 1.0]), 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6))


def files_of(A, rng):
    out = gk.files_of(A, rng)
    out.update(gneis=banded(rng), doghe=boards(rng), cemento=concrete(rng), opus=opus(rng), conci=blocks(rng), muro=masonry(rng))
    return out


def materials(group, rel):
    t = lambda k: f"/levels/{LEVEL_NAME}/{rel}/t_{group}_{k}.png"
    return gk.materials(group, rel) + [
        bng.material(f"mp_{group}_gneis", color_map=t("gneis"), roughness=0.85, vert_color=True, ground_type="ASPHALT"),
        bng.material(f"mp_{group}_doghe", color_map=t("doghe"), roughness=0.8, vert_color=True, ground_type="WOOD"),
        bng.material(f"mp_{group}_cemento", color_map=t("cemento"), roughness=0.8, vert_color=True, ground_type="ASPHALT"),
        bng.material(f"mp_{group}_muro", color_map=t("muro"), roughness=0.9, vert_color=True, ground_type="ASPHALT"),
        bng.material(f"mp_{group}_conci", color_map=t("conci"), roughness=0.85, vert_color=True, ground_type="ASPHALT"),
        bng.material(f"mp_{group}_opus", color_map=t("opus"), roughness=0.8, vert_color=True, ground_type="ASPHALT"),
        bng.material(f"mp_{group}_vetro", color_map=t("white"), roughness=0.08, metallic=0.0, vert_color=True, ground_type="METAL"),
    ]


# ------------------------------------------------------------------ what the level has in the way
def clear_walls(root, area):
    """Take the level's own survey walls inside `area` (level coordinates) out; the number of triangles."""
    import json
    import os

    import da_renato as dr
    import optimize_level
    zi, n = bng.LevelFiles(root), 0
    lv = f"levels/{LEVEL_NAME}"
    rule = lambda C, mat: shapely.contains_xy(area, C[:, 0], C[:, 1])
    for f in zi.namelist():
        if not f.endswith("items.level.json") or "/MissionGroup/walls/" not in f:
            continue
        for ln in zi.read(f).decode("utf-8").splitlines():
            o = json.loads(ln) if ln.strip() else {}
            sn = o.get("shapeName", "").lstrip("/")
            pos = np.asarray(o.get("position", [0, 0, 0]), float)
            if o.get("class") != "TSStatic" or not sn.startswith(lv) or not sn.endswith(".dae") or sn not in zi.NameToInfo or area.distance(shapely.Point(pos[:2])) > 800.0:
                continue
            text = zi.read(sn).decode("utf-8")
            V = optimize_level.parse(text)[0] + pos
            if not shapely.contains_xy(area, V[:, 0], V[:, 1]).any():
                continue
            text, k, _ = dr.rewrite_dae(text, pos, rule, by_mat=True)
            if k:
                p = os.path.join(root, *sn.split("/"))
                with open(p + ".tmp", "w", encoding="utf-8", newline="\n") as h:
                    h.write(text)
                os.replace(p + ".tmp", p)
                n += k
    return n


def clear_plants(root, area):
    """Take the forest items (plants, bushes, trees, loose rocks) that stand on `area` (level coordinates) out; their number."""
    import glob
    import json
    import os
    out = 0
    for f in glob.glob(os.path.join(root, "levels", LEVEL_NAME, "forest", "*.forest4.json")):
        with open(f, encoding="utf-8") as h:
            R = [ln for ln in h.read().splitlines() if ln.strip()]
        if not R:
            continue
        P = np.array([json.loads(ln)["pos"][:2] for ln in R], float)
        bad = shapely.contains_xy(area, P[:, 0], P[:, 1])
        if bad.any():
            with open(f + ".tmp", "w", encoding="utf-8", newline="\n") as h:
                h.write("".join(ln + "\n" for ln, b in zip(R, bad) if not b))
            os.replace(f + ".tmp", f)
            out += int(bad.sum())
    return out
