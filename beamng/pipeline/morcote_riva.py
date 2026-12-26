"""The quay of Morcote by hand from free photos, the orthophoto and the heights of the survey (2026-12-26): the umbrella pines in their
round stone tubs, the paved quay with its bollards and its cobbled slope into the lake from the landing stage to the boathouse, the
railing with geraniums along the west road, the two lake terraces on their white piles, tables and white umbrellas before the arcades,
rowing boats between white mooring posts. Photos: docs/morcote_foto.md. Names are parodies.

CREST is the edge of the quay from west to east, the lake on the right. West of the landing stage the level's own quay wall and pavement
stay; east of it the level let its asphalt run down into the water (EAST): there the asphalt goes, and slabs lie level with the road up to
the crest. The ground before the crest, teeth of the survey's coarse shore, goes under water. The lanes of the AI cars stay empty.
Benches, lamps, tables and chairs are the game's own models (forest items); no umbrella pine is among them, so the pines are drawn here.
"""
import glob
import json
import math
import os
import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon, box
from PIL import Image, ImageDraw
import bellinzona_kit as bk
import bng
import case_kit as kit
import facciate as fc
import lugano_riva as lr
import morcote_kit as mk
import stazione_ponte_tresa as spt
import water
from breno import Ground
from case_kit import Frame
from config import LEVEL_NAME
from facciate import STONE
from locarno_castello import rubble
from lugano_lago import _replace
from lugano_riva import METAL
from stazioni_sotto import _replace as put_bytes

CREST = ((3568.0, -7630.3), (3573.2, -7632.0), (3585.1, -7635.9), (3590.8, -7637.8), (3596.0, -7639.6), (3602.0, -7642.4), (3617.8, -7647.1), (3625.0, -7648.4), (3633.2, -7648.2), (3642.0, -7646.3), (3653.2, -7643.3), (3657.5, -7642.4), (3660.0, -7644.0), (3668.0, -7644.2),
         (3677.5, -7642.5), (3683.4, -7639.5), (3696.1, -7638.5), (3713.7, -7637.0), (3731.0, -7635.6), (3748.8, -7632.9), (3760.6, -7629.1), (3771.2, -7624.0), (3782.1, -7620.0),
         (3796.3, -7613.2), (3810.1, -7608.0), (3821.0, -7604.9), (3832.4, -7602.1), (3848.0, -7598.7), (3853.0, -7597.3), (3857.6, -7600.0), (3866.8, -7597.9), (3871.4, -7591.0),
         (3880.0, -7585.0), (3890.0, -7577.7), (3898.8, -7571.0), (3906.5, -7562.6), (3915.0, -7554.0), (3926.5, -7544.6), (3940.0, -7534.8), (3952.0, -7526.4), (3961.0, -7518.6),
         (3967.0, -7512.6), (3971.5, -7506.6), (3976.0, -7501.4))
line = LineString(CREST)
at_x = lambda x: line.project(line.intersection(LineString([(x, -7700), (x, -7400)])))
EAST, RAIL = 3845.0, (3569.0, 3757.0)                        # x: where the slabs begin; the railing of the west road
LAKE, FOOT = 270.48, 1.5                                     # the water; m the slope goes out
RUBBLE = "mp_kit_pietrame"
SLAB, COPING, STONES = (198, 192, 182), (208, 204, 196), (206, 202, 194)
GREEN, PINK, RED = (62, 98, 42), (226, 120, 150), (206, 48, 44)
PINES = (*[(x, 1.35, h) for x, h in ((3672, 10.5), (3681, 11.5), (3691, 11.0), (3753, 11.0), (3814, 9.0), (3822, 11.0), (3829.5, 11.5), (3837, 11.0), (3844.5, 11.5), (3875.5, 11.0), (3882.5, 11.5),
                                      (3889.5, 12.0), (3896.5, 11.0), (3903.5, 11.5), (3927.5, 10.0), (3944.5, 10.5), (3963.0, 10.0), (3968.0, 9.0))],)     # x on the crest, m inland, height
TABLES = ((3800.5, 3814.5), (3778.0, 3788.0))                # x: umbrellas before the arcades
PATCHES = ((3594.0, 3619.0, -1.42), (3643.0, 3657.2, -0.45))
PIERS = ((3685, 3701), (3809, 3815), (3837, 3842), (3856, 3868))         # x of the landing stages: no railing, no boats
# the lake terraces under the level's barrel roofs: the corners, from the crest's west end round the lake side
TERRACES = (((3718.7, -7637.2), (3718.7, -7642.4), (3733.3, -7641.3), (3733.3, -7636.0), "s_carioca"), ((3768.6, -7626.4), (3770.8, -7630.7), (3779.3, -7626.0), (3777.2, -7621.8), "s_vela"))
IT = "/levels/italy/art/shapes/buildings/"
PROPS = {"prop_italy_clutter_round_mtable": IT + "italy_clutter_round_mtable.DAE", "prop_italy_clutter_metal_chair": IT + "italy_clutter_metal_chair.DAE",
         "prop_italy_light_single": IT + "italy_light_single.dae", "prop_clutter_city_bench_wood": "/levels/east_coast_usa/art/shapes/clutter/clutter_city_bench_wood.dae"}


WALL = np.array([(3568.0, 273.83), (3588.0, 273.90), (3602.0, 273.87), (3620.0, 273.70), (3633.0, 273.54), (3642.0, 273.40), (3656.5, 273.25), (3657.5, 271.72), (3680.0, 271.64), (3683.2, 272.82), (3696.0, 272.68),
                 (3713.7, 272.58), (3731.0, 272.48), (3748.8, 272.39), (3760.6, 272.33), (3771.0, 272.28), (3783.0, 272.13)])     # x, the top of the level's quay wall


def lanes(root):
    """The lanes of the AI cars as wide as they are drawn there, 0.4 m more on each side; their axes with the heights."""
    out, axes = [], []
    for ln in open(os.path.join(root, "levels", LEVEL_NAME, "main", "MissionGroup", "AIRoads", "items.level.json")):
        n = json.loads(ln).get("nodes") if ln.strip() else None
        for a, b in zip(n or [], (n or [])[1:]):
            s = LineString([a[:2], b[:2]])
            if s.distance(line) < 60.0:
                out.append(s.buffer(max(a[3], b[3]) / 2 + 0.4))
                axes.append(LineString([a[:3], b[:3]]))
    return shapely.unary_union(out), axes


def at(s, off=0.0):
    """The point off m inland of the crest at arc length s, and the direction along it (eastwards)."""
    p, q = (np.array(line.interpolate(min(max(k, 0.0), line.length)).coords[0]) for k in (s - 0.8, s + 0.8))
    t = (q - p) / np.hypot(*(q - p))
    return np.array(line.interpolate(s).coords[0]) + off * np.array([-t[1], t[0]]), t


class Quay:
    """Where one stands: the heights of the slabs east of the landing stage, else the ground."""

    def __init__(self, root):
        self.g, (self.road, self.axes) = Ground(root, f"levels/{LEVEL_NAME}"), lanes(root)
        self.tree = shapely.STRtree(self.axes)
        strip = shapely.ops.substring(line, at_x(EAST), line.length).buffer(11.0, single_sided=True, join_style="mitre")
        houses = LineString([(3849.7, -7587.3), (3863.3, -7579.1), (3883.1, -7566.3), (3893.8, -7551.9), (3912.1, -7538.1), (3931.0, -7526.6), (3953.0, -7510.0), (3978.0, -7487.0)])
        south = strip.difference(self.road.buffer(-1.2)).difference(Polygon([*houses.coords, (3978, -7400), (3840, -7400)]))
        self.slab = shapely.union_all([p for p in getattr(south, "geoms", [south]) if p.area > 2.0 and p.distance(line) < 1.0]).buffer(0)
        self.bare = self.slab.difference(self.road)          # where the level's asphalt goes; under the edge of the road the slabs go on

    def __call__(self, x, y):
        z, p = self.g(x, y), Point(x, y)
        return max(z + 0.01, self.level(p)) if self.slab.distance(p) < 1.0 else z

    def level(self, p):
        """The height of the road's axis beside p, 5 cm under the asphalt below the edge of the road and as much over it outside."""
        a = self.axes[self.tree.nearest(p)]
        z = a.interpolate(a.project(p)).z
        d = self.road.distance(p) if not self.road.contains(p) else -self.road.exterior.distance(p) if hasattr(self.road, "exterior") else -1.0
        return z + float(np.interp(d, (-0.2, 0.3), (-0.15, -0.02)))


# ------------------------------------------------------------------ pieces, in world coordinates
def pine(m, d, x, y, z, h, rng):
    """An umbrella pine: a leaning reddish trunk that forks, a flat crown of needle tufts, dark below and light on top."""
    a = rng.uniform(0, 6.28)
    lean = np.array([math.cos(a), math.sin(a)]) * rng.uniform(0.3, 1.0)
    fork = np.array([x + lean[0], y + lean[1], z + h * 0.56])
    m.tube("mp_kit_bark", [(x, y, z - 0.2), (x + lean[0] * 0.35, y + lean[1] * 0.35, z + h * 0.3), fork], 0.24, (142, 104, 84), k=8)
    R, top = h * 0.40, z + h
    for i in range(6):
        b = a + i * math.pi / 3 + rng.uniform(-0.25, 0.25)
        e = fork + np.array([math.cos(b) * R * 0.62, math.sin(b) * R * 0.62, h * 0.25])
        d.tube("mp_kit_bark", [fork, (fork + e) / 2 + np.array([0, 0, -0.25]), e], 0.085, (122, 92, 76), k=5)
    for i in range(46):                                      # tufts on a flat dome, golden angle
        r = R * math.sqrt((i + 0.5) / 46)
        b = i * 2.39996 + a
        c = fork + np.array([math.cos(b) * r, math.sin(b) * r, 0.0])
        c[2] = top - 0.55 - h * 0.16 * (r / R) ** 2 + rng.uniform(-0.15, 0.15)
        s = rng.uniform(1.15, 1.55) * h / 11.0
        k = rng.uniform(0.86, 1.14)
        tuft(d, c, s, rng.uniform(0, 3.14), tuple(int(q * k) for q in (214, 226, 200)), rng)
    for r, n in ((0.0, 1), (R * 0.45, 6), (R * 0.78, 10)):     # the closed dark body under the tufts
        for i in range(n):
            b = a + i * 2 * math.pi / n
            c = (fork[0] + math.cos(b) * r, fork[1] + math.sin(b) * r, top - 0.95 - h * 0.15 * (r / R) ** 2)
            d.blob("mp_kit_sasso", c, (R * 0.30, R * 0.30, 0.5), tuple(int(q * rng.uniform(0.8, 1.0)) for q in (58, 86, 42)), rng, k=6)


def tuft(d, c, s, a, col, rng):
    """Two crossed upright pictures of needles and one lying on them; all light as from above."""
    for k in range(3):
        if k < 2:
            u, w = np.array([math.cos(a + k * 1.57), math.sin(a + k * 1.57), 0.0]) * s, np.array([0.0, 0.0, s * 0.62])
        else:
            u, w = np.array([math.cos(a), math.sin(a), 0.18]) * s, np.array([-math.sin(a), math.cos(a), 0.12]) * s
        d.quad("mp_kit_aghi", [c - u - w, c + u - w, c + u + w, c - u + w], (0.1, 0.0, 1.0), [(0, 1), (1, 1), (1, 0), (0, 0)], col)


def tub(m, d, x, y, z, rng, r=1.05):
    """The round tub of rubble with its ring of flowers."""
    k = 12
    c = lambda q, h: [(x + q * math.cos(2 * math.pi * i / k), y + q * math.sin(2 * math.pi * i / k), h) for i in range(k)]
    lo, hi = c(r, z - 1.0), c(r, z + 0.55)
    for i in range(k):
        j, b = (i + 1) % k, 2 * math.pi * (i + 0.5) / k
        m.quad(RUBBLE, [lo[i], lo[j], hi[j], hi[i]], (math.cos(b), math.sin(b), 0), [(i * 0.14, 0), (i * 0.14 + 0.14, 0), (i * 0.14 + 0.14, 0.4), (i * 0.14, 0.4)], STONES)
        m.tri("mp_kit_sasso", [hi[i], hi[j], (x, y, z + 0.5)], (0, 0, 1), [(0, 0), (1, 0), (1, 1)], (96, 80, 62))
        col = (PINK, (238, 232, 236), (74, 112, 58))[i % 3]
        d.blob("mp_kit_sasso", (x + 0.82 * r * math.cos(b), y + 0.82 * r * math.sin(b), z + 0.66), (0.27, 0.27, 0.17), col, rng, k=5)


def umbrella(d, x, y, z, a, col=(240, 236, 226), size=2.8):
    """A square market umbrella: pole, four sails, a valance, a foot."""
    F0, d.F = d.F, Frame((x, y), (x + math.cos(a), y + math.sin(a)))
    r, h0, h1 = size / 2, 2.35, 2.95
    c = [(-r, -r), (r, -r), (r, r), (-r, r)]
    for i in range(4):
        (u0, v0), (u1, v1) = c[i], c[(i + 1) % 4]
        shade = tuple(int(k * (1.0 if i % 2 else 0.94)) for k in col)
        n = ((v1 - v0) * 0.4, (u0 - u1) * 0.4, size)
        d.face("mp_kit_tenda", (u0, v0, z + h0), (u1, v1, z + h0), (0.05 * (u1 + u0), 0.05 * (v1 + v0), z + h1), (0, 0, z + h1), n, shade)
        d.face("mp_kit_tenda", (u0, v0, z + h0 - 0.2), (u1, v1, z + h0 - 0.2), (u1, v1, z + h0), (u0, v0, z + h0), (n[0], n[1], 0), col)
    d.tube(METAL, [d.F.W(0, 0, z), d.F.W(0, 0, z + h1 + 0.12)], 0.035, (206, 200, 186), k=5)
    d.box(STONE, -0.32, 0.32, -0.32, 0.32, z, z + 0.09, (120, 120, 116), 2.0)
    d.F = F0


def rail(d, A, a, b, z0, z1, h=0.95):
    """Wrought iron from a to b, pictures seen from both sides, with its hand rail."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = float(np.hypot(*(b - a)))
    n = max(1, int(round(L / 1.25)))
    x0, y0, x1, y1 = A.cells["ferro"]
    t = (b - a) / L
    for i in range(n):
        p, q = a + (b - a) * i / n, a + (b - a) * (i + 1) / n
        zp, zq = z0 + (z1 - z0) * i / n, z0 + (z1 - z0) * (i + 1) / n
        d.quad("mp_kit_ferro", [(*p, zp), (*q, zq), (*q, zq + h), (*p, zp + h)], (-t[1], t[0], 0), [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], (255, 255, 255))
    d.tube(METAL, [(*a, z0 + h), (*b, z1 + h)], 0.03, fc.IRON, k=5)


def boat(d, x, y, a, L, kind, col, rng):
    """A rowing boat at its mooring (the hull of water.py), or one under its cover."""
    paint = {water.WHITE: col, water.INSIDE: (222, 212, 190), water.DARK: (46, 48, 52), water.BLUE: col}
    u = np.array([math.cos(a), math.sin(a)])
    for mat, T in water.place(water.boat(L, L * 0.33, kind, water.BLUE), np.array([x, y]), u, LAKE + 0.02):
        c = (226, 222, 210) if kind == "covered" and mat == water.BLUE else paint.get(mat, (200, 200, 200))
        for t in T:
            n = np.cross(t[1] - t[0], t[2] - t[0])
            if np.hypot(*n[:2]) + abs(n[2]) > 1e-9:
                d.tri("mp_kit_calce", [tuple(p) for p in t], tuple(n / np.linalg.norm(n)), [(0, 0), (0.5, 0), (0.5, 0.5)], c)
    if kind != "covered":                                    # two thwarts
        for s in (-0.12, 0.18):
            p = np.array([x, y]) + u * L * s
            w = np.array([-u[1], u[0]]) * L * 0.15
            d.tube("mp_kit_calce", [(*(p - w), LAKE + 0.5), (*(p + w), LAKE + 0.5)], 0.07, (236, 230, 214), k=4)


def post(d, x, y, top=1.5):
    d.tube("mp_kit_calce", [(x, y, LAKE - 1.6), (x, y, LAKE + top)], 0.1, (236, 236, 230), k=7)
    d.tube("mp_kit_calce", [(x, y, LAKE + top - 0.02), (x, y, LAKE + top + 0.05)], 0.12, (120, 124, 126), k=7)


# ------------------------------------------------------------------ the quay
class Riva(lr.Extra):
    F = Frame((3780.0, -7615.0), (3781.0, -7615.0))
    root = None

    def build(self, A, g):
        q, rng = Quay(self.root), np.random.default_rng(1432)
        self.q = q
        self.slabs(q)
        self.slope(q)
        self.railing(q, A)
        for i, (x, y, h) in enumerate(pines(q)):
            z = q(x, y)
            tub(self.m, self.d, x, y, z, rng)
            pine(self.m, self.d, x, y, z + 0.5, h, rng)
        for x, y, a in tables(q):
            umbrella(self.d, x, y, q(x, y) + 0.05, a)
        for T in TERRACES:
            self.terrace(q, A, *T)
        self.moorings(rng)

    def slabs(self, q):
        """The paving, in squares of 2 m that follow the road, and the granite kerb on the crest."""
        m, (x0, y0, x1, y1) = self.m, q.slab.bounds
        kerb = shapely.ops.substring(line, at_x(EAST), line.length).buffer(0.45, single_sided=True, join_style="mitre")
        for i in range(int(x0 // 2), int(x1 // 2) + 1):
            for j in range(int(y0 // 2), int(y1 // 2) + 1):
                cell = q.slab.intersection(box(i * 2, j * 2, i * 2 + 2, j * 2 + 2))
                if cell.is_empty:
                    continue
                for k, col, mat in ((cell.difference(kerb), SLAB, "mp_kit_bugnato"), (cell.intersection(kerb), COPING, STONE)):
                    for p in getattr(k, "geoms", [k]):
                        if p.geom_type != "Polygon" or p.area < 1e-4:
                            continue
                        for t in shapely.constrained_delaunay_triangles(p).geoms:
                            P = np.array(t.exterior.coords)[:3]
                            m.tri(mat, [(*v, q(*v)) for v in P], (0, 0, 1), [tuple(v / 2.4) for v in P], col)

    def slope(self, q):
        """The cobbled slope from the crest into the lake, the bollards on its edge."""
        m, s0 = self.m, at_x(EAST)
        S = np.unique(np.concatenate([np.arange(s0, line.length, 2.0), [line.length], [line.project(Point(p)) for p in CREST if p[0] > EAST]]))
        P = [at(s) for s in S]
        top = [(*p, q(*p)) for p, _ in P]
        foot = [(p[0] + t[1] * FOOT, p[1] - t[0] * FOOT, LAKE - 1.0) for p, t in P]
        for i in range(len(S) - 1):
            t = P[i][1]
            m.quad(RUBBLE, [foot[i], foot[i + 1], top[i + 1], top[i]], (t[1] * 0.8, -t[0] * 0.8, 0.6),
                   [(S[i] / 4, 0), (S[i + 1] / 4, 0), (S[i + 1] / 4, 0.8), (S[i] / 4, 0.8)], STONES)
        for e, k in ((0, 1), (len(S) - 1, -1)):              # the two ends, down to the lake bed
            p, t = P[e]
            b = p + np.array([-t[1], t[0]]) * 6.0
            m.quad(RUBBLE, [(*p, LAKE - 1.0), (*b, LAKE - 1.0), (*b, top[e][2]), top[e]], (*(-t * k), 0), [(0, 0), (1.5, 0), (1.5, 0.7), (0, 0.7)], STONES)
        for x0, x1, out in PATCHES:                          # the level's pavement hangs over its quay wall here: a facing before it
            S = np.linspace(at_x(x0), at_x(x1), 9)
            for a, b in zip(S[:-1], S[1:]):
                (p, t), (r, _) = at(a, out), at(b, out)
                zp, zr = crest(q, p), crest(q, r)
                m.quad(RUBBLE, [(*p, LAKE - 1.0), (*r, LAKE - 1.0), (*r, zr), (*p, zp)], (t[1], -t[0], 0), [(a / 4, 0), (b / 4, 0), (b / 4, 1), (a / 4, 1)], STONES)
                m.quad(STONE, [(*p, zp), (*r, zr), (*at(b, 0.2)[0], zr), (*at(a, 0.2)[0], zp)], (0, 0, 1), [(a / 2, 0), (b / 2, 0), (b / 2, 0.3), (a / 2, 0.3)], COPING)
            for k, s in ((1, S[0]), (-1, S[-1])):
                (p, t), z = at(s, out), crest(q, at(s)[0])
                m.quad(RUBBLE, [(*p, LAKE - 1.0), (*at(s, 0.2)[0], LAKE - 1.0), (*at(s, 0.2)[0], z), (*p, z)], (*(-t * k), 0), [(0, 0), (0.05 - out / 4, 0), (0.05 - out / 4, 1), (0, 1)], STONES)
        for s in np.arange(s0 + 3.0, line.length - 1, 4.5):
            p, _ = at(s, 0.3)
            z = q(*p)
            m.tube(STONE, [(*p, z - 0.1), (*p, z + 0.5)], 0.12, (186, 180, 170), k=7)

    def railing(self, q, A):
        """Along the west road, a box of geraniums every few metres."""
        d = self.d
        gaps = [*PIERS, *[(min(p[0] for p in T[:4]) - 0.2, max(p[0] for p in T[:4]) + 0.2) for T in TERRACES]]
        S = np.arange(at_x(RAIL[0]), at_x(RAIL[1]), 2.5)
        for k, (s, e) in enumerate(zip(S[:-1], S[1:])):
            a, b = at(s, 0.28)[0], at(e, 0.28)[0]
            if any(g0 < (a[0] + b[0]) / 2 < g1 for g0, g1 in gaps):
                continue
            za, zb = crest(q, a), crest(q, b)
            rail(d, A, a, b, za, zb, 1.0)
            d.tube(METAL, [(*a, za), (*a, za + 1.06)], 0.035, fc.IRON, k=5)
            if k % 3 == 1:
                F0, d.F = d.F, Frame(tuple(b), tuple(a))
                L = float(np.hypot(*(b - a)))
                d.box("mp_kit_fiori", 0.5, L - 0.5, 0.04, 0.34, za + 0.62, za + 1.1, (255, 255, 255), 1.0)
                d.F = F0

    def terrace(self, q, A, a, b, c, e, sign):
        """A deck on white piles under the level's roof: boards, a white railing, a striped blind and the sign over it."""
        m, d = self.m, self.d
        z = crest(q, np.add(a, (0, 1.2)))
        P = [np.array(p) for p in (a, b, c, e)]
        mid = np.mean(P, 0)
        ring = np.array([p + (p - mid) / np.hypot(*(p - mid)) * 0.5 for p in P])
        F0 = m.F
        m.F = d.F = Frame((0.0, 0.0), (1.0, 0.0))
        m.prism("mp_kit_assi", ring, z - 0.22, z + 0.02, (176, 140, 104), 2.4, bottom=True)
        out = [(ring[0], ring[1]), (ring[1], ring[2]), (ring[2], ring[3])]
        for p, r in out:
            n = max(2, int(np.hypot(*(r - p)) / 3.2) + 1)
            for t in np.linspace(0, 1, n):
                w = p + (r - p) * t
                w = w + (mid - w) * 0.03
                d.tube("mp_kit_calce", [(*w, LAKE - 1.8), (*w, z + 2.35)], 0.09, (238, 238, 232), k=7)
            rail(d, A, p + (mid - p) * 0.03, r + (mid - r) * 0.03, z + 0.02, z + 0.02, 0.9)
            k = max(3, int(np.hypot(*(r - p)) / 0.4))        # the blind under the eaves
            for i in range(k):
                u, v = p + (r - p) * i / k, p + (r - p) * (i + 1) / k
                s = (r - p) / np.hypot(*(r - p))
                d.quad("mp_kit_tenda", [(*u, z + 1.85), (*v, z + 1.85), (*v, z + 2.45), (*u, z + 2.45)], (s[1], -s[0], 0), [(0, 0)] * 4, (238, 234, 226) if i % 2 else RED)
        for p, r, off in ((P[0], P[3], -0.62), (P[1], P[2], 0.62)):        # the sign to the road and to the lake
            s = (r - p) / np.hypot(*(r - p))
            o = np.array([s[1], -s[0]])                      # away from the shore
            h = (p + r) / 2 + o * off
            w = min(6.4, float(np.hypot(*(r - p))) * 0.62) / 2
            f = 1 if off > 0 else -1
            Q = [h - s * w * f, h + s * w * f]
            pts = [(*Q[0], z + 2.5), (*Q[1], z + 2.5), (*Q[1], z + 3.3), (*Q[0], z + 3.3)]
            x0, y0, x1, y1 = A.cells[sign]
            d.quad("mp_kit_atlas", pts, (*(o * f), 0), [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], (255, 255, 255))
            d.quad(METAL, [(p_[0] - o[0] * f * 0.04, p_[1] - o[1] * f * 0.04, p_[2]) for p_ in pts[::-1]], (*(-o * f), 0), [(0, 0)] * 4, (150, 40, 38))
        m.F = d.F = F0

    def moorings(self, rng):
        """Rowing boats side by side, their bows to the quay, between white posts."""
        d = self.d
        spans = ((3786.0, 3807.5), (3817.0, 3836.0), (3843.5, 3851.0), (3873.5, 3898.0), (3917.0, 3924.0), (3930.0, 3958.0))
        paint = ((40, 122, 78), (236, 236, 230), (44, 84, 140), (40, 122, 78), (236, 236, 230), (150, 52, 44))
        k = 0
        for a, b in spans:
            for s in np.arange(at_x(a), at_x(b), 4.4):
                k += 1
                p, t = at(s, -7.0)
                n = np.array([-t[1], t[0]])
                post(d, *(p - t * 2.2 - n * 2.6), top=rng.uniform(1.2, 1.8))
                if k % 5 == 0:
                    continue
                c = p + n * rng.uniform(-0.4, 0.5)
                boat(d, *c, math.atan2(n[1], n[0]) + rng.uniform(-0.12, 0.12), rng.uniform(4.6, 5.6), "covered" if k % 3 == 0 else "open", paint[k % 6], rng)


def crest(q, p):
    """The top of the level's quay wall at p."""
    return float(np.interp(p[0], WALL[:, 0], WALL[:, 1])) + 0.02


def pines(q):
    out = []
    for x, off, h in PINES:
        p, _ = at(at_x(x), off)
        if q.road.distance(Point(p)) > 0.6:
            out.append((*p, h))
    return out


def tables(q):
    """(x, y, angle) of the umbrellas, on the side of the road where the arcades are."""
    walls = LineString([(3775.9, -7602.0), (3788.6, -7597.1), (3798.0, -7596.0), (3810.6, -7594.7), (3816.8, -7595.6)])
    out = []
    for a, b in TABLES:
        for x in np.arange(a, b, 3.1):
            y = walls.intersection(LineString([(x, -7700), (x, -7500)])).y - 2.1
            if q.road.distance(Point(x, y)) > 1.35:
                out.append((x, y, 0.12))
    return out


# ------------------------------------------------------------------ the level round it
def items(q):
    """[(forest type, x, y, z, angle, scale)]."""
    rng = np.random.default_rng(1758)
    out = []
    spots = [(x, y, a, q(x, y) + 0.06) for x, y, a in tables(q)]
    for a, b, c, e, _ in TERRACES:
        z = crest(q, np.add(a, (0, 1.2))) + 0.02
        P = [np.array(p) for p in (a, b, c, e)]
        n = int(np.hypot(*(P[3] - P[0])) / 2.6)
        for i in range(n):
            for v in (0.27, 0.73):
                t = (i + 0.5) / n
                p = (P[0] * (1 - t) + P[3] * t) * (1 - v) + (P[1] * (1 - t) + P[2] * t) * v
                spots.append((*p, 0.0, z))
    for x, y, a, z in spots:
        tx, ty = x + 0.75 * math.cos(a), y + 0.75 * math.sin(a)
        out.append(("prop_italy_clutter_round_mtable", tx, ty, z, a, 1.0))
        for k in (0, 1):
            b = a + math.pi / 2 + k * math.pi + rng.uniform(-0.3, 0.3)
            p = (tx + 0.8 * math.cos(b), ty + 0.8 * math.sin(b))
            if q.road.distance(Point(p)) > 0.3:
                out.append(("prop_italy_clutter_metal_chair", *p, z, b + math.pi / 2, 1.0))
    trees = [np.array(p[:2]) for p in pines(q)]
    for kind, off, every, phase, turn in (("prop_clutter_city_bench_wood", 1.3, 12.0, 6.0, 0.0), ("prop_italy_light_single", 0.9, 24.0, 12.0, -math.pi / 2)):
        for s in np.arange(at_x(EAST + 18) + phase, line.length - 4, every):
            p, t = at(s, off)
            if q.road.distance(Point(p)) > 0.5 and all(np.hypot(*(p - k)) > 2.2 for k in trees):
                out.append((kind, *p, q(*p), math.atan2(t[1], t[0]) + turn, 1.0))
    return out


def place(root, rows_):
    """Write the items into the forest files (new files, never written in place). -> {type: how many}"""
    lvl, rows = os.path.join(root, "levels", LEVEL_NAME), {}
    for t, x, y, z, a, k in rows_:
        rows.setdefault(t, []).append(json.dumps({"ctxid": 1, "pos": [round(float(v), 3) for v in (x, y, z)], "rotationMatrix": bng.rot_local_x_to(a), "scale": k, "type": t}, separators=(",", ":")))
    for t, L in rows.items():
        f = os.path.join(lvl, "forest", f"{t}.forest4.json")
        old = open(f).read() if os.path.exists(f) else ""
        _replace(f, old + ("\n" if old and not old.endswith("\n") else "") + "\n".join(L) + "\n")
    md = os.path.join(lvl, "art", "forest", "managedItemData.json")
    managed = json.load(open(md))
    new = {t: {"name": t, "internalName": t, "class": "TSForestItemData", "persistentId": bng.pid(), "radius": 0.5, "shapeFile": PROPS[t]} for t in rows if t not in managed}
    if new:
        _replace(md, json.dumps({**managed, **new}, indent=1))
    return {t: len(L) for t, L in rows.items()}


def clear_plants(root, zone):
    """The level's own trees and bushes on the quay and in the water before it go: the pines stand there now."""
    n = 0
    for f in glob.glob(os.path.join(root, "levels", LEVEL_NAME, "forest", "*.forest4.json")):
        L = [ln for ln in open(f).read().splitlines() if ln.strip()]
        P = np.array([json.loads(ln)["pos"][:2] for ln in L]).reshape(-1, 2)
        k = shapely.contains_xy(zone, P[:, 0], P[:, 1])
        if k.any():
            _replace(f, "".join(ln + "\n" for ln, q in zip(L, k) if not q))
            n += int(k.sum())
    return n


def sink(root):
    """The ground before the crest goes under water. -> vertices changed"""
    zi = bng.LevelFiles(root)
    ter = spt.Terrain(zi, f"levels/{LEVEL_NAME}")
    lake = line.buffer(-26.0, single_sided=True, join_style="mitre").union(line.buffer(0.7))     # and just behind it, under the pavement
    x0, y0, x1, y1 = lake.bounds
    r, c, X, Y, H = ter.window((x0, y0, x1, y1))
    in_ = shapely.contains_xy(lake, X, Y)
    d = shapely.distance(line, shapely.points(X, Y))
    bed = LAKE - 0.5 - np.minimum(d * 0.25, 2.5)
    k = in_ & (H > bed) & (H < LAKE + 3.5)
    ter.q[r, c] = np.where(k, np.round((bed - ter.z0) / ter.maxh * 65535), ter.q[r, c]).astype("<u2")
    put_bytes(zi.path(ter.name), bytes(ter.data))
    return int(k.sum())


# ------------------------------------------------------------------ textures
def needles(rng, n=256):
    """A tuft of pine needles, clear outside."""
    im = Image.new("RGBA", (n * 2, n * 2), (74, 104, 48, 0))
    d = ImageDraw.Draw(im)
    for _ in range(46):
        x, y = rng.normal(n, n * 0.34), rng.normal(n * 1.05, n * 0.26)
        if math.hypot((x - n) / 0.8, (y - n) / 0.62) > n * 0.95:
            continue
        g = rng.uniform(0.72, 1.25)
        col = tuple(int(c * g) for c in (88, 122, 54)) + (255,)
        for _ in range(34):
            a, r = rng.uniform(0, 6.283), rng.uniform(0.09, 0.19) * n
            d.line([(x, y), (x + math.cos(a) * r, y + math.sin(a) * r * 0.8)], fill=col, width=5)
    return im.resize((n, n), Image.LANCZOS)


def boards(rng, n=512):
    """2.4 m of deck boards."""
    im = np.full((n, n, 3), 226.0)
    w = n // 16
    for i in range(16):
        im[:, i * w:(i + 1) * w] *= rng.uniform(0.86, 1.05)
        im[:, i * w:i * w + 3] *= 0.45
    im += rng.normal(0, 6, (1, n, 1)) + rng.normal(0, 5, (n, n, 1))
    return Image.fromarray(np.clip(im, 0, 255).astype(np.uint8))


def bark(rng, n=256):
    a = np.asarray(Image.fromarray((rng.random((24, 12)) * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC), float)
    return Image.fromarray(np.clip(np.repeat((a * 0.45 + 130 + rng.normal(0, 8, (n, n)))[..., None], 3, -1), 0, 255).astype(np.uint8))


def pictures(A, rng):
    lr.text(A, "s_carioca", "RISTORANTE CARIOCA", 520, 66, (244, 240, 230), 44, kit.SERIF, bg=(150, 40, 38))
    lr.text(A, "s_vela", "GROTTO DELLA VELA", 520, 66, (244, 240, 230), 44, kit.SERIF, bg=(150, 40, 38))


def textures():
    rng = np.random.default_rng(1926)
    f = fc.files(rng)
    f["calce"], f["aghi"], f["assi"], f["bark"], f["pietrame"] = f["sasso"], needles(rng), boards(rng), bark(rng), rubble(rng)
    return f, lr.atlas(rng, mk.cells, pictures)


def materials(group, rel):
    t = lambda k: f"/levels/{LEVEL_NAME}/{rel}/t_{group}_{k}.png"
    two = {"extra": mk.lc.WALL_TWO_SIDED}
    have = fc.materials(group, rel)
    names = {m["name"] for m in have}
    more = [bng.material(f"mp_{group}_{k}", color_map=t(k), roughness=0.9, vert_color=True, ground_type="ASPHALT", **two) for k in ("calce", "assi", "bark", "pietrame")]
    leaf = dict(next(m for m in have if m["name"] == f"mp_{group}_ferro"))
    leaf = json.loads(json.dumps(leaf).replace(t("atlas"), t("aghi")).replace(f"mp_{group}_ferro", f"mp_{group}_aghi"))
    leaf = json.loads(json.dumps(leaf).replace('"metallicFactor": 0.4', '"metallicFactor": 0.0'))
    leaf["persistentId"] = bng.pid()
    return have + [m for m in more if m["name"] not in names] + [leaf]


def riva_step(root, report=None):
    if bk.has(root, "morcote_riva"):
        print("morcote_riva: the level has it already, nothing done", flush=True)
        return 0
    Riva.root = root
    n = sink(root)
    q = Quay(root)
    wet = line.buffer(-14.0, single_sided=True).union(line.buffer(3.0, single_sided=True)).union(q.slab)
    p = clear_plants(root, wet)
    rows_ = items(q)
    old = bk.take_ground(root, q.bare, ("mp_hard_asphalt", "mp_road_asphalt", "mp_sidewalk", "mp_sidewalk_kerb"))
    bk.step("morcote_riva", (Riva,), textures, root, report, origin_z=272.0, near=0.0, mats=materials)
    print(f"morcote_riva: {n} points of the shore under water, {p} plants off the quay, {len(old)} triangles of asphalt out, placed {place(root, rows_)}", flush=True)
    return 0
