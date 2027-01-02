"""The empty squares of Ticino get a paving and what stands on a square (2026-12-31, michi: "le piazze vuote ... puoi farle più belle").

In the finished zones a square was a patch of asphalt or cobbles between pavements, with nothing on it. This finish step, for every square of
OpenStreetMap (dati/piazze_osm.json.gz, piazze_osm.py) in the zone's core:
- paving: granite slabs, porphyry setts in arcs or river cobbles (what OpenStreetMap says the ground is made of; where it says nothing, by the
  size and the kind of place), a band of granite along the edge and strips across. It lies on the surfaces of the level (surface(): the
  asphalt and its wear, the raised pavements, the lid of an underground car park, the ground), LIFT m over them, evened out inside, exactly on them at the edge;
- things (dati/piazze/parts.npz, modelled in Blender: beamng/blender/square_parts.py): a granite fountain in the middle when there is none, trees in a
  round of granite, benches, café tables under parasols before the cafés of OpenStreetMap, lanterns with their light, bollards towards
  the road, geraniums, camellias and oleanders in pots, the flags before a town hall, a board of notices, bins, a bicycle stand.
  They are items of the forest (types prop_piazza_...), so both games draw many of one kind at once and can knock them over.

Left alone: squares made by hand (hand_made(): a floor of another step lies there), carriageways with through traffic, car parks, everything
painted on the ground, houses. Nothing stands on an AI road, before the front of a house (DOOR m) or on what is there already. Same input, same
squares: every choice comes from the number of the square.

A finish step for the Ticino zones, on a finished level (swap_buildings.py), after the houses, the trees and clean_ground: on the final ground.
Not idempotent: it refuses a level that has its group.
    python piazze.py LEVELROOT [x0,y0,x1,y1]     (a try on one box)
"""
import glob, gzip, hashlib, json, math, os, re, shutil, sys, time
import numpy as np
import shapely
import shapely.affinity
import shapely.ops
from scipy import ndimage
from scipy.spatial import cKDTree
from shapely.geometry import LineString, Point, Polygon, box
import bng
import cdae
from config import LEVEL_NAME, ZONE
from level_shapes import LevelShapes, Terrain, pairs

GROUP = "piazze"
D = "art/shapes/props/piazze"
DATI = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dati")
DATA = os.path.join(DATI, "piazze")
OSM = os.path.join(DATI, "piazze_osm.json.gz")
PORFIDO = ("Piazza della Riforma",)     # old squares known for their setts, whatever their size
CELL = 0.5               # m, the squares of the height raster
LIFT = 0.024             # m of the paving over what lies there (road overlays lie 4-20 mm over the asphalt: they go under it)
CLEAR = 0.018            # m, the least of it everywhere
GRID = 2.0               # m, the triangles of the paving
BAND = 0.5               # m, the granite along the edge and across: one row of slabs of the picture
STRIPS = 6.5             # m between two strips
AREA_MIN = 70.0          # m2: smaller ones stay as they are
PIECE_MIN = 25.0
DOOR = 1.7               # m free before a wall
DRAW = 380.0             # m, how far a paving is drawn; its strips and bands are the same mesh
SIZE = {"porfido": 2.0, "acciottolato": 2.0, "lastre": 4.0}          # m a picture shows
GROUNDS = {"porfido": "COBBLESTONE", "acciottolato": "COBBLESTONE", "lastre": "CONCRETE"}
SURFACE = {"sett": "porfido", "paving_stones": "lastre", "concrete": "lastre", "concrete:plates": "lastre", "cobblestone": "acciottolato",
           "unhewn_cobblestone": "acciottolato", "pebblestone": "acciottolato"}
SOFT = {"fine_gravel", "gravel", "grass", "ground", "dirt", "compacted", "earth", "unpaved"}   # these keep their ground, things stand on them
THROUGH = {"motorway": 12, "trunk": 9, "primary": 8, "secondary": 7.5, "tertiary": 7, "unclassified": 5.5, "residential": 5.5, "motorway_link": 6, "primary_link": 6,
           "secondary_link": 6, "tertiary_link": 6}                  # m wide: carriageways that keep their asphalt
FOOD = {"cafe", "restaurant", "bar", "pub", "ice_cream"}
FLOORS = ("roads/surfaces", "roads/sidewalks", "roads/islands", "roads/roundabouts")
RAMPS = "props/rampe_lugano"                                   # the slab over the car park of Piazza Castello, bare: its wide flat part is a floor; its lanes stay free
LIDS = ("walls", RAMPS)
YARDS = ("walls", "roads/sidewalks", "roads/islands")          # wide flat tops of these beside a road are squares too: yards()
YARD_WIDE, YARD_MIN, YARD_ROAD, YARD_STEP = 6.0, 200.0, 7.0, 0.8     # m wide at least, m2, m from the road's edge, m over the road
YARD_SLOPE = 0.2                                               # nine tenths of it are flatter: no heap, no step, no embankment in it
YARD_FRONT = 0.4                                               # of its edge along roads: not the courts behind the houses
BLOCK = 200.0                                                  # m: the pavings of a block are one shape, few surfaces for the card
TUFT_R, CLUMP_HALF = 0.35, 0.9                                # m: a tuft's foot, half a row of tufts
POS = re.compile(r'"pos":\s*\[([^\]]+)\]')
TUFTS = "edge_"                                                # the grass along the roads (verge_grass.py): none on a paving
# groups of the level that every zone has: a floor in any other one was laid by a hand-made step
COMMON = re.compile(r"^(roads/(surfaces|sidewalks|islands|roundabouts|markings|guardrails|fences|delineators)|walls|railway|tunnels|level_objects.*|buildings(/(case_auto|relief|extras|"
                    r"house_looks|catene|details))?|props(/(osm|street_life|street_lights|photo_details|shopfronts|rampe_lugano|cartelloni|fuel|delineators|direction_signs|entrance_signs|"
                    r"bus_shelters|country_poles|motorway|traffic_lights|lake|benzinai_auto))?)$")
LAMP = {"range": 18.0, "innerAngle": 110.0, "outerAngle": 160.0, "intensity": 3000.0}
RADIUS = {"fountain": 2.1, "fountain_trough": 1.6, "fountain_bowl": 2.4, "bench_granite": .95, "bench_wood": .95, "table": .4, "chair": .35, "umbrella": .35, "umbrella_closed": .3, "lamp": .25,
          "bollard": .2, "planter": .7, "tree_pot_camellia": .45, "tree_pot_oleander": .5, "tree_pot_tub": .9, "metal_bin": .25, "flagpole_ch": .25, "flagpole_ti": .25, "noticeboard": .8,
          "bike_rack": 1.25, "tree_ring": 1.05}
TREES = {"tree_beech_small_d": 11.71, "holm_oak": 0.0}               # the plane or lime of a square: the type, its height at scale 1


def u01(*key):
    return int(hashlib.md5(":".join(map(str, key)).encode()).hexdigest()[:8], 16) / 2 ** 32


def rows_of(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(ln) for ln in f if ln.strip()]


def put(path, data):
    """A new file in the place of the old one: the level may be a hard-linked copy."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "wb") as f:
        f.write(data)
    os.replace(path + ".tmp", path)


# ------------------------------------------------------------------ the squares of the map
def shape_of(a):
    return shapely.union_all([Polygon(p[0], p[1:]).buffer(0) for p in a["g"]])


class Osm:
    def __init__(self):
        with gzip.open(OSM) as f:
            d = json.load(f)
        self.areas = [(a["id"], shape_of(a), a["t"]) for a in d["areas"]]
        self.houses = [(shape_of(a), a["t"]) for a in d["buildings"] if "building" in a["t"]]
        self.other = [(shape_of(a), a["t"]) for a in d["buildings"] if "building" not in a["t"]]
        self.points = [(Point(p["p"]), p["t"]) for p in d["points"]]
        self.ways = [(LineString(w["p"]), w["t"]) for w in d["ways"]]
        self.tree = {k: shapely.STRtree([g for g, _ in getattr(self, k)]) for k in ("houses", "other", "points", "ways")}

    def near(self, kind, g):
        L = getattr(self, kind)
        return [L[i] for i in self.tree[kind].query(g, predicate="intersects")]

    def like_a_square(self, g):
        """A place without a name between houses, not a wide path or the runway of an old airfield (Ascona)."""
        if not not_a_strip(g):
            return False
        h = shapely.union_all([a for a, _ in self.near("houses", g.buffer(14))] or [Polygon()]).buffer(14)
        return g.boundary.intersection(h).length > 0.2 * g.boundary.length

    def squares(self, core):
        """[(id, name, polygon, tags)]: areas that touch are one square, named after its biggest named part."""
        x0, y0, x1, y1 = core
        got = []
        for i, g, t in self.areas:
            if t.get("covered") == "yes" or t.get("tunnel") or t.get("layer", "0") not in ("0", "1") or t.get("amenity") in ("parking", "school") or t.get("parking"):
                continue
            if not (t.get("place") == "square" or t.get("highway") in ("pedestrian", "footway") or t.get("name")):
                continue
            got.append((i, g.buffer(0), t))
        tree = shapely.STRtree([g.buffer(0.3) for _, g, _ in got])
        group = list(range(len(got)))

        def root(i):
            while group[i] != i:
                i = group[i]
            return i
        for i, (_, g, _) in enumerate(got):
            for j in tree.query(g, predicate="intersects"):
                a, b = root(i), root(int(j))
                group[max(a, b)] = min(a, b)
        sets = {}
        for i in range(len(got)):
            sets.setdefault(root(i), []).append(got[i])
        out = []
        for m in sets.values():
            m.sort(key=lambda q: (not q[2].get("name"), -q[1].area))
            g = shapely.union_all([q[1] for q in m]).buffer(0.2, join_style="mitre").buffer(-0.2, join_style="mitre")
            t = dict(m[0][2])
            t.setdefault("surface", next((q[2]["surface"] for q in m if q[2].get("surface")), None))
            if not t.get("name") and t.get("place") != "square" and not self.like_a_square(g):
                continue
            c = g.representative_point()
            if x0 <= c.x < x1 and y0 <= c.y < y1 and g.area >= AREA_MIN:
                out.append((m[0][0], t.get("name"), g, t))
        return sorted(out, key=lambda q: q[0])


# ------------------------------------------------------------------ the level round a square
def no_ground(ter, P):
    """Where the terrain is cut open (layer 255)."""
    c, r = (np.clip(((P[:, k] - o) / ter.sq).astype(int), 0, ter.n - 1) for k, o in ((0, ter.x0), (1, ter.y0)))
    return ter.lay[r, c] == 255


class Level:
    def __init__(self, root):
        self.root, self.lv = root, f"levels/{LEVEL_NAME}"
        self.zi = bng.LevelFiles(root)
        self.ter = Terrain(self.zi, self.lv)
        self.ls = LevelShapes(self.zi, self.lv)
        self.box, self.boxes = {}, None
        self.cache = {}
        g = os.path.join(root, self.lv, "main", "MissionGroup")
        self.ai = [(LineString([p[:2] for p in o["nodes"]]), max(p[3] for p in o["nodes"]), o.get("drivability", 1))
                   for o in rows_of(os.path.join(g, "AIRoads", "items.level.json")) if o.get("class") == "DecalRoad" and len(o["nodes"]) > 1]
        self.ai_tree = shapely.STRtree([a[0] for a in self.ai])
        P, big = [], []
        for f in glob.glob(os.path.join(root, self.lv, "forest", "*.forest4.json")):
            t = os.path.basename(f).split(".")[0]
            if t.startswith(("far_", TUFTS, "skin_")):
                continue
            for o in rows_of(f):
                P.append(o["pos"][:2])
                big.append(t.startswith(("tree_", "holm", "palm", "cypress_tree", "fan")))
        self.items, self.tall = np.array(P, float).reshape(-1, 2), np.array(big, bool)

    def head(self, s):
        """The world box of a shape, from the head of its file."""
        if s.file not in self.box:
            with open(self.zi.path(s.file), "rb") as f:
                b = f.read(65536)
            i = 8 + int.from_bytes(b[4:8], "little")
            for _ in range(5):
                _, i = cdae.unpack_one(b, i)
            q, _ = cdae.unpack_one(b, i)
            self.box[s.file] = np.array(q[:3], float), np.array(q[3:], float)
        lo, hi = self.box[s.file]
        c = s.world(np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]))
        return c.min(0), c.max(0)

    def near(self, b, pad=0.5, keep=None):
        """{group: [(material, triangles)]} of everything that reaches into the box b (x0, y0, x1, y1), the finest detail; keep(group) picks groups."""
        out = {}
        x0, y0, x1, y1 = b[0] - pad, b[1] - pad, b[2] + pad, b[3] + pad
        if self.boxes is None:
            self.drawn = [s for s in self.ls.shapes if s.file.endswith(".cdae")]
            self.boxes = np.array([np.concatenate([a[:2] for a in self.head(s)]) for s in self.drawn]).reshape(-1, 4)
        B = self.boxes
        for i in np.flatnonzero((B[:, 0] <= x1) & (B[:, 2] >= x0) & (B[:, 1] <= y1) & (B[:, 3] >= y0)):
            s = self.drawn[i]
            if keep and not keep(s.group):
                continue
            if i not in self.cache:
                if len(self.cache) > 160:
                    self.cache.clear()
                self.cache[i] = [(m, T, T[:, :, :2].min(1), T[:, :, :2].max(1)) for m, T in self.ls.tris(s)]
            for m, T, a, c in self.cache[i]:
                k = (a[:, 0] <= x1) & (c[:, 0] >= x0) & (a[:, 1] <= y1) & (c[:, 1] >= y0)
                if k.any():
                    out.setdefault(s.group, []).append((m, T[k]))
        return out


def yards(lev, core, taken):
    """[(id, None, polygon, tags)]: the bare islands, forecourts and slabs beside a road that no square of OpenStreetMap covers
    (`taken`): flat faces of walls, pavements and islands, together YARD_WIDE wide, at the height of the road."""
    x0, y0, x1, y1 = core
    taken = taken.buffer(0.5)
    lines = [(g, w) for g, w, d in lev.ai if d > 0.05 and g.length > 0.1 and g.intersects(box(*core).buffer(30))]
    if not lines:
        return []
    R = np.concatenate([np.array(g.segmentize(4.0).coords)[:, :2] for g, _ in lines])
    road = cKDTree(R)
    L = []
    for s in lev.ls.shapes:
        if s.group not in YARDS or not s.file.endswith(".cdae"):
            continue
        lo, hi = lev.head(s)
        if lo[0] > x1 or hi[0] < x0 or lo[1] > y1 or hi[1] < y0:
            continue
        for _, T in lev.ls.tris(s):
            T = T[road.query(T[:, :, :2].mean(1), distance_upper_bound=60)[0] < 60]
            n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
            L.append(T[n[:, 2] > 0.97 * np.linalg.norm(n, axis=1).clip(1e-9)])
    T = np.concatenate(L) if L else np.zeros((0, 3, 3))
    if not len(T):
        return []
    # a coarse picture first: joining the narrow tops of all the walls of a zone would take minutes
    # first by the area of the faces in 2 m squares, over 6 x 6 m; then by points in squares of half a metre
    e, f = T[:, 1, :2] - T[:, 0, :2], T[:, 2, :2] - T[:, 0, :2]
    area = np.abs(e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0]) / 2
    o = T[:, :, :2].min((0, 1)) - 8
    w, h = ((T[:, :, :2].max((0, 1)) - o + 8) / 2).astype(int) + 1
    i, j = ((T[:, :, :2].mean(1) - o) / 2).astype(int).T
    A = np.minimum(np.bincount(j * w + i, area, minlength=w * h).reshape(h, w), 4.0)
    big = np.linalg.norm(T - np.roll(T, 1, 1), axis=2).max(1) > 2.0
    B = ndimage.maximum_filter(ndimage.uniform_filter(A, 3), 5) > 2.4
    T = np.concatenate([T[big], T[~big & B[j, i]]])             # the large faces and the dense small ones
    c, big = 0.5, big.sum()
    X = np.concatenate([inner(q, c) for q in T[:big, :, :2]] + [samples(T[big + i:big + i + 50_000], 0.25)[:, :2] for i in range(0, max(1, len(T) - big), 50_000)])
    o = X.min(0) - 8
    M = np.zeros((((X.max(0) - o + 8) / c).astype(int) + 1)[::-1], bool)
    i, j = ((X - o) / c).astype(int).T
    M[j, i] = True
    print(f"piazze: yards, {len(T)} faces looked at", flush=True)
    n = int((YARD_WIDE - 1) / c) - 1
    M = ndimage.maximum_filter(ndimage.minimum_filter(ndimage.binary_closing(M, np.ones((3, 3))), n), n)
    lab, n = ndimage.label(ndimage.maximum_filter(M, 5))
    k = lab[tuple(((T[:, :, :2].mean(1) - o) / c).astype(int).T[::-1])]
    T, k = T[k > 0], k[k > 0]
    F = np.round(T[:, :, :2], 2)
    e, f = F[:, 1] - F[:, 0], F[:, 2] - F[:, 0]
    flat = np.abs(e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0]) > 1e-4
    T, k, F = T[flat], k[flat], F[flat]
    order = np.argsort(k, kind="stable")
    T, F, cuts = T[order], F[order], np.flatnonzero(np.diff(k[order])) + 1
    g = [Polygon()]
    for q in np.split(shapely.polygons(F), cuts) if len(F) else []:
        if shapely.area(q).sum() < YARD_MIN:
            continue
        u = shapely.union_all(q).buffer(0.06)
        g.append(u.buffer(-YARD_WIDE / 2).buffer(YARD_WIDE / 2).intersection(u).difference(taken))
    beds = np.array([a.buffer(w / 2) for a, w in lines])
    beside = shapely.STRtree(beds)
    top = cKDTree(T[:, :, :2].mean(1))
    out = []
    parts = [max(pieces(q.buffer(-0.3).buffer(0.3)), key=lambda a: a.area, default=Polygon()) for u in g for q in pieces(u)]
    parts = [p for p in parts if p.area >= YARD_MIN and not_a_strip(p) and box(*core).contains(p.representative_point())]
    along_road = lambda p: p.boundary.intersection(shapely.union_all(beds[beside.query(p, predicate="dwithin", distance=YARD_ROAD)]).buffer(YARD_ROAD)).length
    parts = [p for p in parts if along_road(p) > 20]            # less than that is no front of any place that is large enough
    for p in sorted(parts, key=lambda p: (p.centroid.x // 400, p.centroid.y // 400)):
        p = p.difference(roofed(lev, p))                        # the slabs go on under the houses; OpenStreetMap's houses are only there round its squares
        for q in pieces(p.buffer(-YARD_WIDE / 2).buffer(YARD_WIDE / 2 + 0.05).intersection(p)):
            k = beside.query(q, predicate="dwithin", distance=YARD_ROAD)
            if q.area < YARD_MIN or not not_a_strip(q) or not len(k):
                continue
            edges = shapely.union_all(beds[k])
            front = q.boundary.intersection(edges.buffer(YARD_ROAD)).length / q.length
            if front < YARD_FRONT:
                continue
            a, b = shapely.ops.nearest_points(q, edges)
            z = T[top.query([a.x, a.y])[1], :, 2].mean()
            if abs(z - float(lev.ter.at(np.array([b.x]), np.array([b.y]))[0])) > YARD_STEP:
                continue                                        # a terrace over the road, the roof of a garage
            c = q.representative_point()
            out.append((f"y{round(c.x)}_{round(c.y)}", None, q.simplify(0.05), {"yard": True, "surface": None, "front": round(front, 2)}))
    return sorted(out, key=lambda q: q[0])


def roofed(lev, p):
    """What stands under a roof of the level in the polygon p, without eaves and balconies."""
    r = Raster(p.bounds, grid=(lev.ter.x0, lev.ter.y0, lev.ter.sq))
    A = np.zeros((r.h, r.w), bool)
    for v in lev.near(p.bounds, 3.0, keep=lambda k: k.startswith("buildings") or not COMMON.match(k)).values():
        for _, T in v:
            n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
            T = T[np.abs(n[:, 2]) > 0.15 * np.linalg.norm(n, axis=1)]
            m = T.mean(1)
            T = T[m[:, 2] > lev.ter.at(m[:, 0], m[:, 1]) + 2.2]
            big = np.linalg.norm(T - np.roll(T, 1, 1), axis=2).max(1) > 2
            for i in range(0, len(T), 4000):
                r.mark(A, samples(T[i:i + 4000][~big[i:i + 4000]], 0.4))
            for q in T[big]:
                r.mark(A, inner(q[:, :2] - (r.x0, r.y0), CELL) + (r.x0, r.y0))
    A = ndimage.binary_opening(ndimage.binary_closing(A, np.ones((3, 3))), np.ones((5, 5)))
    i, j = np.nonzero(A)
    if not len(i):
        return Polygon()
    h = CELL / 2 + 0.01
    x, y = r.x0 + j * CELL, r.y0 + i * CELL
    return shapely.union_all(shapely.box(x - h, y - h, x + h, y + h)).simplify(0.4).buffer(0.3, join_style="mitre")


def inner(q, c):
    """The points of a grid with squares of c m in the triangle q (3, 2)."""
    a, b = np.floor(q.min(0) / c), np.ceil(q.max(0) / c)
    P = np.stack(np.meshgrid(np.arange(a[0], b[0] + 1), np.arange(a[1], b[1] + 1)), -1).reshape(-1, 2) * c
    e, f, r = q[1] - q[0], q[2] - q[0], P - q[0]
    det = e[0] * f[1] - e[1] * f[0]
    if abs(det) < 1e-9:
        return P[:0]
    u, v = (r[:, 0] * f[1] - r[:, 1] * f[0]) / det, (e[0] * r[:, 1] - e[1] * r[:, 0]) / det
    return P[(u >= -.02) & (v >= -.02) & (u + v <= 1.02)]


def not_a_strip(g):
    R = np.array(g.minimum_rotated_rectangle.exterior.coords)
    return g.area >= 0.12 * max(np.hypot(*(R[1] - R[0])), np.hypot(*(R[2] - R[1]))) ** 2


class Raster:
    """Values on points every `step` m over a box; ask(): between them."""

    def __init__(self, b, step=CELL, grid=(0.0, 0.0, 1.5)):
        """grid: corner and squares of the terrain; its corners are points of the raster, or a ridge between two would look through."""
        x, y, q = grid
        self.x0, self.y0, self.step = x + math.floor((b[0] - 2 - x) / q) * q, y + math.floor((b[1] - 2 - y) / q) * q, step
        self.w, self.h = int((b[2] + 2 - self.x0) / step) + 2, int((b[3] + 2 - self.y0) / step) + 2
        x, y = np.meshgrid(self.x0 + np.arange(self.w) * step, self.y0 + np.arange(self.h) * step)
        self.P = np.stack([x.ravel(), y.ravel()], 1)

    def ask(self, A, P):
        P = np.asarray(P, float).reshape(-1, 2)
        return ndimage.map_coordinates(A, [(P[:, 1] - self.y0) / self.step, (P[:, 0] - self.x0) / self.step], order=1, mode="nearest")

    def inside(self, g):
        return shapely.contains_xy(g, self.P[:, 0], self.P[:, 1]).reshape(self.h, self.w)

    def mark(self, A, X):
        i, j = np.round((X[:, 1] - self.y0) / self.step).astype(int), np.round((X[:, 0] - self.x0) / self.step).astype(int)
        k = (i >= 0) & (j >= 0) & (i < self.h) & (j < self.w)
        A[i[k], j[k]] = True


def heights(P, T, ref, lo, hi):
    """The highest face of T over every point of P that is lo..hi m over ref (else nan)."""
    out = np.full(len(P), -np.inf)
    if len(T):
        p, t = pairs(P, T, 0.02)
        q = T[t]
        e, f, r = q[:, 1] - q[:, 0], q[:, 2] - q[:, 0], P[p] - q[:, 0, :2]
        det = e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0]
        ok = np.abs(det) > 1e-6
        p, q, e, f, r, det = p[ok], q[ok], e[ok], f[ok], r[ok], det[ok]
        z = q[:, 0, 2] + (r[:, 0] * f[:, 1] - r[:, 1] * f[:, 0]) / det * e[:, 2] + (e[:, 0] * r[:, 1] - e[:, 1] * r[:, 0]) / det * f[:, 2]
        k = (z - ref[p] >= lo) & (z - ref[p] <= hi)
        np.maximum.at(out, p[k], z[k])
    out[~np.isfinite(out)] = np.nan
    return out


def samples(T, step=0.25):
    """Points over the triangles T, about every step m."""
    out = []
    for _ in range(9):
        e = np.linalg.norm(T - np.roll(T, 1, 1), axis=2)
        big = e.max(1) > step * 2
        out.append(T[~big].mean(1)), out.append(T[~big].reshape(-1, 3))
        T, e = T[big], e[big]
        if not len(T) or len(T) > 400_000:
            break
        k = e.argmax(1)                                  # cut the longest side: from corner k - 1 to corner k
        i = np.arange(len(T))
        a, b, c = T[i, k - 1], T[i, k], T[i, (k + 1) % 3]
        m = (a + b) / 2
        T = np.concatenate([np.stack([a, m, c], 1), np.stack([m, b, c], 1)])
    return np.concatenate(out) if out else np.zeros((0, 3))


class Place:
    """One square: its polygon without houses, roads, car parks and paint, the height of its ground, what is taken."""

    def __init__(self, lev, osm, ident, name, poly, tags):
        self.id, self.name, self.tags, self.poly, self.lev, self.osm = ident, name, tags, poly, lev, osm
        b = poly.bounds
        self.r = r = Raster(b, grid=(lev.ter.x0, lev.ter.y0, lev.ter.sq))
        near = lev.near(b, 3.0)
        g = lev.ter.at(r.P[:, 0], r.P[:, 1])
        floor = [T for k in (*FLOORS, "roads/markings") for _, T in near.get(k, ())]      # the wear of the asphalt lies on it as a shape
        top = heights(r.P, np.concatenate(floor), g, -0.6, 1.2) if floor else np.full(len(g), np.nan)
        self.top = np.fmax(top, g).reshape(r.h, r.w)
        # the wide flat top of a wall is a floor too: the lid of an underground car park (Piazza del Sole)
        lids = [T for k in LIDS for m, T in near.get(k, ()) if "asphalt" not in m]
        wide = lambda h: ndimage.binary_opening(ndimage.binary_closing(np.isfinite(h), np.ones((3, 3))), np.ones((int(3.0 / CELL) | 1,) * 2)) & np.isfinite(h)
        if RAMPS in near:                                       # the ground was cut down for the storey under it: the slab lies metres over the terrain
            h = heights(r.P, np.concatenate(lids + floor), g, 1.0, 8.0).reshape(r.h, r.w)
            lid = wide(h) & ndimage.maximum_filter(np.isfinite(heights(r.P, np.concatenate([T for _, T in near[RAMPS]]), g, -8.0, 8.0)).reshape(r.h, r.w), 5)
            self.top[lid] = h[lid]
        if lids:
            h = heights(r.P, np.concatenate(lids), self.top.ravel(), -0.1, 0.4).reshape(r.h, r.w)
            lid = np.isfinite(h) & (wide(h) | (ndimage.uniform_filter(np.isfinite(h).astype(float), 7) > 0.4))      # or a slab in pieces
            self.top[lid] = np.maximum(self.top, np.nan_to_num(h, nan=-1e9))[lid]
        area = r.inside(poly)
        mine = [T for k, v in near.items() if not COMMON.match(k) for _, T in v]
        self.hand = 0.0
        self.taken = np.zeros((r.h, r.w), bool)
        if mine:
            h = heights(r.P, np.concatenate(mine), self.top.ravel(), -0.3, 0.6).reshape(r.h, r.w)
            self.hand = float(np.isfinite(h[area]).mean()) if area.any() else 0.0
        # what stands there between ankle and head
        self.over = np.zeros((r.h, r.w), bool)
        for k, v in near.items():
            if k in FLOORS or k in ("roads/markings", "level_objects/backdrop"):
                continue
            X = samples(np.concatenate([T for _, T in v]))
            X = X[(X[:, 0] > b[0] - 2) & (X[:, 0] < b[2] + 2) & (X[:, 1] > b[1] - 2) & (X[:, 1] < b[3] + 2)]
            z = X[:, 2] - r.ask(self.top, X[:, :2])
            r.mark(self.taken, X[(z > 0.12) & (z < 2.3)])
            r.mark(self.over, X[z >= 2.3])
        I = lev.items
        k = (I[:, 0] > b[0] - 8) & (I[:, 0] < b[2] + 8) & (I[:, 1] > b[1] - 8) & (I[:, 1] < b[3] + 8)
        self.things = [(*p, 0.5) for p in I[k]]                       # (x, y, radius)
        self.trees = [tuple(p) for p in I[k & lev.tall]]
        zone = poly.buffer(14)
        self.houses = shapely.union_all([h for h, _ in osm.near("houses", zone)] or [Polygon()])
        cut = [self.houses.buffer(-0.3)]
        self.roads = []
        for w, t in osm.near("ways", zone):
            if t.get("tunnel") or t.get("highway") not in THROUGH:
                continue
            self.roads.append(w.buffer(THROUGH[t["highway"]] / 2, cap_style="flat"))
        cut += self.roads
        cut += [g for g, t in osm.near("other", zone) if t.get("amenity") == "parking" or t.get("natural") == "water" or t.get("leisure") or t.get("landuse")]
        self.gardens = shapely.union_all([g for g, t in osm.near("other", zone) if t.get("leisure") or t.get("landuse")] or [Polygon()])
        paint = [T for m, T in near.get("roads/markings", ()) if "paint" in m or "mark" in m or "line" in m or "arrow" in m]
        if paint:
            q = shapely.polygons(np.concatenate(paint)[:, :, :2])
            q = shapely.union_all(q[shapely.intersects(q, poly)].tolist() or [Polygon()]).buffer(1.6).buffer(-0.7)
            cut.append(q)
            self.painted = q
        low = np.zeros((r.h, r.w), bool)
        if RAMPS in near:                                       # its lanes and wells, below the slab round them
            low = ndimage.binary_opening(ndimage.grey_closing(self.top, size=(19, 19)) - self.top > 0.45, np.ones((3, 3)))
        hole = low | no_ground(lev.ter, r.P).reshape(r.h, r.w) & ~np.isfinite(top.reshape(r.h, r.w)) & (self.top - g.reshape(r.h, r.w) < 1.0)      # a ramp that goes down through the ground: no floor over it
        if (hole & area).any():
            i, j = np.nonzero(hole)
            cut.append(shapely.union_all(shapely.box(r.x0 + (j - .5) * CELL, r.y0 + (i - .5) * CELL, r.x0 + (j + .5) * CELL, r.y0 + (i + .5) * CELL)).buffer(0.6))
        drive = [T for m, T in near.get(RAMPS, ()) if "asphalt" in m]                         # the lanes down into the car park, with their walls
        if drive:
            q = shapely.polygons(np.concatenate(drive)[:, :, :2])
            cut.append(shapely.union_all(q[shapely.area(q) > 1e-6]).buffer(0.45, join_style="mitre"))
        lanes = [lev.ai[i] for i in lev.ai_tree.query(zone, predicate="intersects")]
        self.lanes = shapely.union_all([a.buffer(max(w, 3.2) / 2 + 0.6) for a, w, d in lanes if d > 0.05] or [Polygon()])
        free = poly.difference(shapely.union_all(cut).buffer(0))
        free = free.buffer(-0.35, join_style="mitre").buffer(0.35, join_style="mitre").simplify(0.12)
        self.free = shapely.union_all([p for p in getattr(free, "geoms", [free]) if p.area > PIECE_MIN] or [Polygon()])
        # a hole or a ramp under the square: no floor there
        self.ok = np.abs(np.gradient(ndimage.median_filter(self.top, 5))[0]) + np.abs(np.gradient(ndimage.median_filter(self.top, 5))[1]) < 0.3 * CELL * 2
        self.town = len(osm.near("houses", poly.buffer(60))) if False else poly.area > 900 or len([1 for _, t in osm.near("points", poly.buffer(30)) if "shop" in t]) >= 4

    def style(self):
        """porfido, acciottolato, lastre, or None: the ground stays as it is."""
        s = self.tags.get("surface")
        if self.name in PORFIDO:
            return "porfido"
        if s in SOFT:
            return None
        if s in SURFACE:
            return SURFACE[s]
        church = any(t.get("amenity") == "place_of_worship" or t.get("building") in ("church", "chapel") for _, t in self.osm.near("houses", self.poly.buffer(8)))
        if self.free.area > 1800:
            return "lastre"
        if church or self.free.area < 380:
            return "acciottolato"
        return "porfido" if u01(self.id, "ground") < 0.62 else "lastre"

    def level(self):
        """The heights of the paving: over everything that lies there, even inside, on the ground at the edge."""
        r = self.r
        n = max(3, int(3.0 / CELL) | 1)
        even = ndimage.gaussian_filter(ndimage.grey_closing(ndimage.median_filter(self.top, 3), size=(n, n)), 1.2 / CELL)
        far = ndimage.distance_transform_edt(r.inside(self.free)) * CELL
        w = np.clip((far - 0.4) / 1.6, 0, 1)
        w = w * w * (3 - 2 * w)
        self.floor = np.maximum(self.top, even * w + self.top * (1 - w)) + LIFT


def uneven(pl):
    """A yard that is no yard: its ground, as the paving would lie on it, has heaps or steps. Squares of OpenStreetMap are squares, however steep."""
    if not pl.tags.get("yard"):
        return False
    pl.level()
    z = np.where(pl.r.inside(pl.free.buffer(-0.3)), pl.floor, np.nan)
    n = int(2.0 / CELL)
    if min(z.shape) <= n:
        return True
    d = np.hypot(z[n:, :-n] - z[:-n, :-n], z[:-n, n:] - z[:-n, :-n]) / (n * CELL)
    d = d[np.isfinite(d)]
    return not len(d) or float(np.percentile(d, 90)) > YARD_SLOPE


# ------------------------------------------------------------------ the paving
def main_axis(g):
    q = np.array(g.minimum_rotated_rectangle.exterior.coords)[:4]
    e = q[1] - q[0], q[2] - q[1]
    a = max(e, key=lambda v: float(np.hypot(*v)))
    return a / np.hypot(*a)


def triangles(g):
    """The triangles (k, 3, 2) of a polygon, counter-clockwise."""
    if g.is_empty:
        return np.zeros((0, 3, 2))
    t = shapely.constrained_delaunay_triangles(g)
    P = [np.array(q.exterior.coords)[:3] for q in t.geoms if q.area > 1e-5]
    if not P:
        return np.zeros((0, 3, 2))
    P = np.array(P)
    a = np.cross(np.c_[P[:, 1] - P[:, 0], np.zeros(len(P))], np.c_[P[:, 2] - P[:, 0], np.zeros(len(P))])[:, 2]
    P[a < 0] = P[a < 0][:, ::-1]
    return P


def pieces(g):
    return [p for p in getattr(g, "geoms", [g]) if p.geom_type == "Polygon" and p.area > 0.01]


class Mesh:
    def __init__(self):
        self.P, self.N, self.U, self.T, self.n = [], [], [], {}, 0

    def add(self, mat, P, N, U):
        k = len(P)
        self.P.append(P), self.N.append(N), self.U.append(U)
        self.T.setdefault(mat, []).append(np.arange(self.n, self.n + k).reshape(-1, 3))
        self.n += k


def joined(meshes):
    out = Mesh()
    for m in meshes:
        out.P += m.P
        out.N += m.N
        out.U += m.U
        for k, L in m.T.items():
            out.T.setdefault(k, []).extend(t + out.n for t in L)
        out.n += m.n
    return out


def pave(pl, mesh, style):
    """Fields of the style between bands of granite slabs. Returns m2."""
    r, F = pl.r, pl.floor
    fy, fx = np.gradient(ndimage.gaussian_filter(F, 1.0), CELL)

    def lay(mat, g, o, e):
        """g in the picture of mat, its rows along e from the point o."""
        T = triangles(g)
        if not len(T):
            return
        X = T.reshape(-1, 2)
        z = r.ask(F, X)
        n = np.stack([-r.ask(fx, X), -r.ask(fy, X), np.ones(len(X))], 1)
        f = np.array([-e[1], e[0]])
        U = np.stack([(X - o) @ e, (X - o) @ f], 1) / SIZE[mat]
        mesh.add(mat, np.c_[X, z], n / np.linalg.norm(n, axis=1)[:, None], U)
    total = 0.0
    for p in pieces(pl.free):
        e = main_axis(p)
        f = np.array([-e[1], e[0]])
        c = np.array(p.centroid.coords[0])
        ang = math.degrees(math.atan2(e[1], e[0]))
        turn = lambda g: shapely.affinity.rotate(g, ang, origin=(0, 0))
        q = shapely.affinity.rotate(p, -ang, origin=(0, 0))
        x0, y0, x1, y1 = q.bounds
        gx, gy = np.arange(math.floor(x0 / GRID), math.ceil(x1 / GRID)) * GRID, np.arange(math.floor(y0 / GRID), math.ceil(y1 / GRID)) * GRID
        cells = np.array([box(a, b, a + GRID, b + GRID) for a in gx for b in gy])
        left = p
        inner = p.buffer(-BAND, join_style="mitre")
        # the band along the edge, side by side
        row = 0
        for ring in [k for h in pieces(p) for k in (h.exterior, *h.interiors)]:
            R = np.array(ring.simplify(0.15).coords)
            for a, b in zip(R[:-1], R[1:]):
                d = b - a
                ln = float(np.hypot(*d))
                if ln < 0.3:
                    continue
                d = d / ln
                m = np.array([-d[1], d[0]])
                side = LineString([a - d * BAND, b + d * BAND]).buffer(BAND * 1.05, cap_style="flat").intersection(left).difference(inner)
                row += 1
                for s in pieces(side):
                    sg = 1.0 if (np.array(s.representative_point().coords[0]) - a) @ m > 0 else -1.0
                    o = a if sg > 0 else a - m * BAND
                    k = max(1, math.ceil(ln / GRID))
                    for j in range(k + 2):                           # cut across, to follow the ground
                        w = Polygon([a + d * GRID * (j - 1) - m, a + d * GRID * j - m, a + d * GRID * j + m, a + d * GRID * (j - 1) + m]) if ln > GRID else s.envelope.buffer(1)
                        for t in pieces(s.intersection(w)):
                            lay("lastre", t, o - m * BAND * (row % 8) + d * (row * 1.37 % 4), d)
                        if ln <= GRID:
                            break
                left = left.difference(side)
        fields = left
        if style != "lastre" and min(x1 - x0, y1 - y0) > 6:
            # strips across, and one along the middle of a wide one
            n = max(1, round((x1 - x0) / STRIPS))
            S = [box(x0 + (x1 - x0) * i / n - BAND / 2, y0 - 1, x0 + (x1 - x0) * i / n + BAND / 2, y1 + 1) for i in range(1, n)]
            for s in S:
                sx = s.bounds[0]
                for j in gy:
                    for t in pieces(turn(s.intersection(box(sx, j, sx + BAND, j + GRID))).intersection(left)):
                        lay("lastre", t, turn(Point(sx + BAND, j - j % 4)).coords[0] - e * 0, f)
            if S:
                fields = left.difference(turn(shapely.union_all(S)))
        fq = shapely.affinity.rotate(fields, -ang, origin=(0, 0))
        shapely.prepare(fq)
        parts = shapely.intersection(cells[shapely.intersects(cells, fq)], fq)
        for t in parts:
            for s in pieces(turn(t)):
                lay(style, s, c, e)
        total += p.area
    # closed at the edge down to the ground
    for h in pieces(pl.free):
        for ring in (h.exterior, *h.interiors):
            R = np.array(shapely.segmentize(ring, 1.0).coords)
            za = r.ask(F, R)
            a, b, z0, z1 = R[:-1], R[1:], za[:-1], za[1:]
            d = b - a
            ln = np.maximum(np.hypot(d[:, 0], d[:, 1]), 1e-6)
            n = np.c_[d[:, 1], -d[:, 0], np.zeros(len(d))] / ln[:, None] * (1 if ring.is_ccw != (ring is not h.exterior) else -1)
            deep = 0.22
            A, B, C, E = np.c_[a, z0 - deep], np.c_[b, z1 - deep], np.c_[b, z1], np.c_[a, z0]
            Q = np.stack([A, B, C, A, C, E], 1)
            nn = np.cross(Q[:, 1] - Q[:, 0], Q[:, 2] - Q[:, 0])
            flip = (nn * n).sum(1) < 0
            Q[flip] = Q[flip][:, ::-1]
            s = np.r_[0, np.cumsum(ln)]
            U = np.stack([np.stack([s[:-1], 0 * ln], 1), np.stack([s[1:], 0 * ln], 1), np.stack([s[1:], 0 * ln + deep], 1), np.stack([s[:-1], 0 * ln], 1),
                          np.stack([s[1:], 0 * ln + deep], 1), np.stack([s[:-1], 0 * ln + deep], 1)], 1) / 4
            U[flip] = U[flip][:, ::-1]
            mesh.add("lastre", Q.reshape(-1, 3), np.repeat(n, 6, 0), U.reshape(-1, 2))
    return total


def paved(pl, rounds=5):
    """The paving of the square, laid again with its low places raised until nothing of the old ground looks through: its
    faces are flat between their corners, the ground under them is not. Returns the mesh and the share still under."""
    r = pl.r
    k = r.inside(pl.free.buffer(-0.05)).ravel()
    P, top = r.P[k], pl.top.ravel()[k]
    for i in range(rounds):
        mesh = Mesh()
        pave(pl, mesh, pl.kind)
        T = np.concatenate(mesh.P)[np.concatenate([t for q in mesh.T.values() for t in q])]
        z = heights(P, T, top, -1.5, 1.5)
        lack = np.nan_to_num(top + CLEAR - z)
        if (lack > 0).mean() < 0.0005 or i == rounds - 1:
            break
        D = np.zeros(r.h * r.w)
        D[k] = np.maximum(lack, 0)
        n = int(2 * GRID / CELL) | 1
        pl.floor = pl.floor + ndimage.uniform_filter(ndimage.maximum_filter(D.reshape(r.h, r.w), n), 3)
    return mesh, round(float((lack > CLEAR).mean()), 4)


def encode_paving(mesh, origin):
    """The compiled shape: the mesh, welded."""
    P, N, U = np.concatenate(mesh.P), np.concatenate(mesh.N), np.concatenate(mesh.U)
    mats = sorted(mesh.T)
    T = np.concatenate([np.concatenate(mesh.T[m]) for m in mats])
    M = np.concatenate([np.full(sum(len(t) for t in mesh.T[m]), i) for i, m in enumerate(mats)])
    key = np.c_[np.round((P - origin) * 1000), np.round(N * 20), np.round(U * 4000)].astype(np.int64)
    mk = np.zeros(len(P), np.int64)
    mk[T.ravel()] = np.repeat(M, 3)
    _, first, inv = np.unique(np.c_[key, mk], axis=0, return_index=True, return_inverse=True)
    T = inv.ravel()[T]
    k = (T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 0] != T[:, 2])
    r = 0.5 * float(np.linalg.norm(np.ptp(P, axis=0)))
    import optimize_level
    px = max(2, round(r * optimize_level.PIX_K / DRAW))
    d = dict(positions=(P - origin)[first], normals=N[first], uvs=U[first], tris=T[k], tri_materials=M[k])
    return cdae.encode_details([(px, d)], [f"mp_piazza_{m}" for m in mats], "piazza_a"), int(k.sum())


# ------------------------------------------------------------------ what stands on a square
class Table:
    """Puts things down where there is room."""

    def __init__(self, pl):
        self.pl, self.out, self.lights = pl, [], []
        r = pl.r
        self.dist = ndimage.distance_transform_edt(~pl.taken) * r.step          # m to the next thing of the level
        self.edge = pl.free if not pl.free.is_empty else pl.poly
        self.walls = pl.houses
        if pl.free.is_empty or pl.free.area < 0.35 * pl.poly.area:
            pass

    def z(self, x, y):
        return float(self.pl.r.ask(self.pl.floor if self.pl.paved else self.pl.top, (x, y))[0])

    def room(self, x, y, rad, wall=0.0, ignore=()):
        p = Point(x, y)
        pl = self.pl
        if not self.edge.buffer(0.05).contains(p.buffer(rad * 0.8)) or pl.lanes.distance(p) < rad:
            return False
        if float(pl.r.ask(self.dist, (x, y))[0]) < rad + 0.15 or wall and self.walls.distance(p) < rad + wall:
            return False
        if not pl.ok[tuple(np.round([(y - pl.r.y0) / CELL, (x - pl.r.x0) / CELL]).astype(int))]:
            return False
        return all(math.hypot(a - x, b - y) >= c + rad for a, b, c in pl.things)

    def put(self, kind, x, y, ang=0.0, scale=1.0, rad=None, wall=0.0, force=False):
        rad = RADIUS[kind] if rad is None else rad
        if not force and not self.room(x, y, rad, wall):
            return False
        self.out.append((f"prop_piazza_{kind}", x, y, self.z(x, y), ang, scale))
        self.pl.things.append((x, y, rad))
        return True

    def tree(self, x, y, kind, scale):
        pl = self.pl
        if self.walls.distance(Point(x, y)) < 3.2 or bool(pl.over[tuple(np.round([(y - pl.r.y0) / CELL, (x - pl.r.x0) / CELL]).astype(int))]):
            return False
        if any(math.hypot(a - x, b - y) < 5.5 for a, b in pl.trees) or not self.put("tree_ring", x, y, 0.0):
            return False
        pl.trees.append((x, y))
        self.out.append((kind, x, y, self.z(x, y) - 0.05, u01(x, y) * math.tau, scale))
        return True


def along(ring, step, inset, ccw):
    """[(x, y, direction inward (2,))] every step m on a ring, inset m inside."""
    L = ring.length
    n = max(1, int(L // step))
    out = []
    for i in range(n):
        s = (i + 0.5) * L / n
        a, b = np.array(ring.interpolate(max(0, s - 0.2)).coords[0]), np.array(ring.interpolate(min(L, s + 0.2)).coords[0])
        d = (b - a) / max(np.hypot(*(b - a)), 1e-9)
        m = np.array([-d[1], d[0]]) * (1 if ccw else -1)
        p = (a + b) / 2 + m * inset
        out.append((p[0], p[1], m))
    return out


def face(v):
    """The turn that lets a thing's front (-y) look along v."""
    return math.atan2(v[1], v[0]) + math.pi / 2


def furnish(pl):
    t = Table(pl)
    osm, free = pl.osm, t.edge
    if free.is_empty:
        return t
    A = free.area
    big = max(pieces(free), key=lambda p: p.area)
    pts = osm.near("points", pl.poly.buffer(14))
    has = lambda *k: [p for p, g in pts if g.get("amenity") in k or g.get("natural") in k or g.get("man_made") in k or g.get("tourism") in k or g.get("historic") in k]
    rnd = lambda *k: u01(pl.id, *k)
    modern = pl.kind == "lastre" and A > 1500
    middle = None
    # --- the fountain
    open_ = big.difference(pl.lanes)
    if pl.trees:
        open_ = open_.difference(shapely.union_all([Point(q).buffer(2.0) for q in pl.trees]))
    old = [q for q in has("memorial", "monument", "artwork") if big.buffer(1).contains(q)]
    if old:                                                     # a monument stands in the middle: room for it, no fountain
        middle = (old[0].x, old[0].y)
        pl.things.append((*middle, 2.4))
    elif has("fountain") or any(pl.poly.buffer(6).contains(p) for p in has("drinking_water")):
        c = (has("fountain") or has("drinking_water"))[0]
        middle = (c.x, c.y)
        pl.things.append((c.x, c.y, 2.0))
    elif not open_.is_empty and A > 130 and not pl.tags.get("yard"):
        c = shapely.maximum_inscribed_circle(max(pieces(open_), key=lambda p: p.area), 0.5)
        rad = c.length
        x, y = c.coords[0]
        kind, need = ("fountain_bowl", 8.5) if A > 1300 and rad > 8.5 else ("fountain", 5.2) if A > 330 and rad > 5.2 else ("fountain_trough", 3.4)
        if rad >= need:
            ang = face(np.array([math.cos(q := rnd("turn") * math.tau), math.sin(q)])) if kind != "fountain_trough" else math.atan2(*main_axis(big)[::-1])
            for dx, dy in ((0, 0), (1.5, 0), (-1.5, 0), (0, 1.5), (0, -1.5), (3, 0), (-3, 0), (0, 3), (0, -3)):
                if t.put(kind, x + dx, y + dy, ang, wall=1.5):
                    middle = (x + dx, y + dy)
                    break
    rings = [(big.exterior, big.exterior.is_ccw)]
    walls = pl.houses
    # --- cafés: tables before the house
    food = [(p, g) for p, g in pts if g.get("amenity") in FOOD]
    food += [(h.representative_point(), g) for h, g in osm.near("houses", pl.poly.buffer(9)) if g.get("amenity") in FOOD]
    spots = []
    for p, g in food[:6]:
        if walls.is_empty:
            break
        a = shapely.ops.nearest_points(free, p)[0]
        near = [h for h in getattr(walls, "geoms", [walls]) if h.distance(p) < 1.5]
        if near:
            a = shapely.ops.nearest_points(free, near[0])[0] if near[0].distance(free) < 6 and p.distance(free) > 12 else a
        if a.distance(p) < 14 and all(math.hypot(a.x - q[0], a.y - q[1]) > 7 for q in spots):
            spots.append((a.x, a.y, p))
    if not spots and A > 260 and not pl.tags.get("yard") and rnd("café") < 0.75 and not walls.is_empty:       # a square without one: a small one by the longest front
        best = [q for q in along(big.exterior, 2.0, 0.0, big.exterior.is_ccw) if walls.distance(Point(q[0], q[1])) < 1.5]
        if best:
            q = best[int(rnd("where") * len(best))]
            spots.append((q[0], q[1], None))
    for i, (x, y, p) in enumerate(spots):
        s = big.exterior.project(Point(x, y))
        a, b = (np.array(big.exterior.interpolate((s + k) % big.exterior.length).coords[0]) for k in (-1.0, 1.0))
        d = (b - a) / max(np.hypot(*(b - a)), 1e-9)
        m = np.array([-d[1], d[0]]) * (1 if big.exterior.is_ccw else -1)
        o = np.array([x, y])
        rows, cols = (2, 4) if A > 700 else (2, 3) if A > 300 else (1, 3)
        done = []
        if sum(t.room(*(o + m * (DOOR + 1.35 + j * 2.9) + d * ((k - (cols - 1) / 2) * 2.9)), 1.12, wall=DOOR - 0.6) for j in range(rows) for k in range(cols)) < 2:
            continue                                                                # one umbrella alone is no café
        for j in range(rows):
            for k in range(cols):
                c = o + m * (DOOR + 1.35 + j * 2.9) + d * ((k - (cols - 1) / 2) * 2.9)
                if not t.room(*c, 1.12, wall=DOOR - 0.6):
                    continue
                shut = u01(pl.id, i, "shut") < 0.12
                t.put("umbrella_closed" if shut else "umbrella", *(c + m * 0.0), math.atan2(d[1], d[0]), force=True)
                w = c + d * 0.62
                t.put("table", *w, 0.0, force=True)
                for h in (0, 1):
                    q = w + m * (0.62 if h else -0.62) + d * (u01(*c, h) - .5) * .2
                    t.put("chair", *q, face((w - q) / 0.62) + (u01(*q) - .5) * .7, force=True)
                w2 = c - d * 0.75
                t.put("table", *w2, 0.0, force=True)
                for h in (0, 1):
                    q = w2 + m * (0.62 if h else -0.62) + d * (u01(*c, h, 2) - .5) * .2
                    t.put("chair", *q, face((w2 - q) / 0.62) + (u01(*q) - .5) * .7, force=True)
                pl.things.append((*c, 1.35))
                done.append(c)
        if done:                                                                    # flowers at its corners
            C = np.array(done)
            u = (C - o) @ d
            v = (C - o) @ m
            for s_ in (u.min() - 1.75, u.max() + 1.75):
                q = o + d * s_ + m * (v.mean())
                t.put("planter", *q, math.atan2(m[1], m[0]), rad=0.55)
    # --- the town hall: flags and the board
    hall = [p for p, g in pts if g.get("amenity") == "townhall"] + [h.centroid for h, g in osm.near("houses", pl.poly.buffer(10)) if g.get("amenity") == "townhall" or g.get("building") == "civic"]
    church = [h for h, g in osm.near("houses", pl.poly.buffer(10)) if g.get("amenity") == "place_of_worship" or g.get("building") in ("church", "chapel")]
    if hall:
        a = shapely.ops.nearest_points(big, hall[0])[0]
        cand = sorted(along(big.exterior, 1.0, 1.1, big.exterior.is_ccw), key=lambda q: math.hypot(q[0] - a.x, q[1] - a.y))
        for kind in ("flagpole_ch", "flagpole_ti"):
            for x, y, m in cand[:24]:
                if t.put(kind, x, y, u01("wind", pl.id) * math.tau, wall=1.3, rad=0.6):
                    break
    if hall or church:
        a = (hall or [church[0].centroid])[0]
        for x, y, m in sorted(along(big.exterior, 1.5, 0.7, big.exterior.is_ccw), key=lambda q: math.hypot(q[0] - a.x, q[1] - a.y))[4:26]:
            if t.put("noticeboard", x, y, face(m)):
                break
    # --- trees: two rows on a big modern square in tubs, else along the free sides, else one
    want = 0 if A < 200 else 1 if A < 380 else min(12, int(A / 170))
    want = max(0, want - len([1 for q in pl.trees if pl.poly.buffer(2).contains(Point(q))]))
    kind = "tree_beech_small_d"
    got = []
    if modern:
        e = main_axis(big)
        f = np.array([-e[1], e[0]])
        c = np.array(big.centroid.coords[0])
        n = 0
        for j in (-1, 1, 0, -2, 2):
            for i in (0, 1, -1, 2, -2, 3, -3):
                p = c + e * (i * 9.0 + 4.5 * (j % 2)) + f * j * 8.0
                if n < 10 and t.put("tree_pot_tub", *p, u01(*p) * math.tau, 1.4, rad=1.1, wall=2.0):
                    n += 1
                    got.append(p)
                    for h in (0, 1):
                        a = u01(*p, "bench") * math.pi + h * math.pi
                        v = np.array([math.cos(a), math.sin(a)])
                        t.put("bench_granite", *(p + v * 2.15), face(v))
        want = min(want, 4)
    row = [q for ring, ccw in rings for q in along(ring, 7.5, 3.4, ccw)]
    gap = max(1, len(row) // max(1, want))                                           # spread round the square, then the places left
    for x, y, m in [q for i in range(gap) for q in row[i::gap]]:
        if len(got) >= want:
            break
        if t.tree(x, y, kind, (6.6 if A < 600 else 7.8) / TREES[kind] * (0.92 + 0.16 * u01(x, y, "tall"))):
            got.append(np.array([x, y]))
            for h in (0, 1):
                a = math.atan2(m[1], m[0]) + (0 if h == 0 else math.pi)
                v = np.array([math.cos(a), math.sin(a)])
                if u01(x, y, h) < 0.6:
                    t.put("bench_wood" if pl.town else "bench_granite", *(np.array([x, y]) + v * 1.75), face(v), rad=0.7)
    # --- benches that look at the middle
    if middle and A > 180:
        k0 = rnd("bench") * math.tau
        for i in range(4 if A > 500 else 2):
            a = k0 + i * math.tau / (4 if A > 500 else 2)
            v = np.array([math.cos(a), math.sin(a)])
            t.put("bench_wood" if pl.town else "bench_granite", *(np.array(middle) + v * (4.6 if A > 900 else 3.6)), face(-v), rad=0.8)
    # --- lanterns along the edge, not under a tree
    n = 0
    lights = min(4 if pl.tags.get("yard") else 14, max(2, int(big.exterior.length / 17)))
    for x, y, m in along(big.exterior, max(12.0, big.exterior.length / lights / 1.4), 0.75, big.exterior.is_ccw):
        if n < lights and all(math.hypot(x - q[0], y - q[1]) > 3 for q in pl.trees) and t.put("lamp", x, y, face(m)):
            t.lights.append((x, y, t.z(x, y) + 3.55))
            n += 1
    if n < lights / 2 and A > 900:                                                  # a big one is dark in the middle
        for x, y, m in along(big.exterior, 15.0, 6.5, big.exterior.is_ccw):
            if n < lights and all(math.hypot(x - q[0], y - q[1]) > 11 for q in t.lights) and t.put("lamp", x, y, face(m)):
                t.lights.append((x, y, t.z(x, y) + 3.55))
                n += 1
    # --- bollards where a road runs along: gaps to drive in
    if pl.roads:
        R = shapely.union_all(pl.roads)
        k = 0
        for x, y, m in along(big.exterior, 2.0, 0.45, big.exterior.is_ccw):
            if R.distance(Point(x, y)) < 1.4:
                k += 1
                if k % 7 not in (5, 6):                                              # 6 m free after every five
                    t.put("bollard", x, y, 0.0)
    # --- flowers by the walls, bins, the bicycle stand
    k = 0
    for x, y, m in along(big.exterior, 6.0, 0.55, big.exterior.is_ccw):
        if walls.distance(Point(x, y)) < 1.3 and u01(x, y, "pot") < 0.6 and k < 10:
            q = ("tree_pot_camellia", "tree_pot_oleander", "planter")[int(u01(x, y, "which") * 3)]
            k += t.put(q, x, y, face(m))
    k = 0
    for x, y, m in along(big.exterior, 11.0, 1.0, big.exterior.is_ccw):
        if k < (3 if A > 900 else 1) and u01(x, y, "bin") < 0.5:
            k += t.put("metal_bin", x, y, face(m))
    if A > 300 and not has("bicycle_parking"):
        for x, y, m in along(big.exterior, 3.0, 1.1, big.exterior.is_ccw)[int(rnd("bike") * 5):]:
            if t.put("bike_rack", x, y, face(m)):
                break
    return t


# ------------------------------------------------------------------ the files of the things
def kit():
    return np.load(os.path.join(DATA, "parts.npz"))


def write_thing(path, z, name):
    """A thing as Collada in three levels with a collision mesh of its own (boxes and cylinders of the lowest level's hull: what the game's own street objects have)."""
    import optimize_level
    levels = []
    for lod in range(3):
        mb = bng.MeshBuilder()
        P, N, U, C, T, L = (z[f"{name}.{lod}.{k}"] for k in "pnuctl")
        U = np.stack([U[:, 0], 1 - U[:, 1]], 1)
        for leaf, mat in ((False, "mp_piazza_kit"), (True, "mp_piazza_leaf")):
            if (L == leaf).any():
                t = T[L == leaf]
                ids, inv = np.unique(t, return_inverse=True)
                mb.add(mat, P[ids], U[ids], N[ids], inv.reshape(-1, 3), C[ids] / 255.0)
        levels.append(mb)
    r = 0.5 * float(np.linalg.norm(np.ptp(z[f"{name}.0.p"], axis=0)))
    px = [max(1, round(r * optimize_level.PIX_K / e)) for e in z[f"{name}.ends"]]
    px = [max(px[0], px[2] + 2), max(px[1], px[2] + 1), px[2]]
    px[0] = max(px[0], px[1] + 1)
    levels[0].write_dae(path, name="thing", detail=px[0], lods=[(px[1], levels[1]), (px[2], levels[2])])
    col = bng.MeshBuilder()
    for lo, hi in solids(name, z[f"{name}.0.p"]):
        x0, y0, z0, x1, y1, z1 = *lo, *hi
        V = np.array([(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], float)
        for q in ((0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7), (3, 2, 1, 0)):
            v = V[list(q)]
            n = np.cross(v[1] - v[0], v[2] - v[0])
            col.add("mp_piazza_kit", v, np.zeros((4, 2)), np.repeat(n[None] / np.linalg.norm(n), 4, 0), np.array([(0, 1, 2), (0, 2, 3)]))
    geom, binds = col._geometry("gc", "Colmesh-1", np.zeros(3))
    s = open(path, encoding="utf-8").read()
    node = (f'<node id="Colmesh-1" name="Colmesh-1" type="NODE"><instance_geometry url="#gc" name="Colmesh-1"><bind_material><technique_common>{binds}'
            '</technique_common></bind_material></instance_geometry></node>')
    s = s.replace("</library_geometries>", geom + "</library_geometries>", 1)
    end = "\n</node></node>\n</visual_scene>"
    if s.count(end) != 1:
        raise ValueError("piazze: bng.write_dae writes another tree of nodes")
    s = s.replace(end, node + '\n</node><node id="collision-1" name="collision-1" type="NODE"></node></node>\n</visual_scene>')
    put(path, s.encode("utf-8"))


def solids(name, P):
    """The boxes a car runs into: [(low corner, high corner)]."""
    lo, hi = P.min(0).astype(float), P.max(0).astype(float)
    lo[2] = max(lo[2], 0.0)
    post = lambda r, h: [((-r, -r, 0.0), (r, r, h))]
    if name in ("lamp", "flagpole_ch", "flagpole_ti"):
        return post(0.07, 3.2)
    if name in ("umbrella", "umbrella_closed"):
        return [((-.27, -.27, 0), (.27, .27, .09)), *post(.03, 2.6)]
    if name == "noticeboard":
        return [((-.77, -.05, 0), (-.67, .05, 2.1)), ((.67, -.05, 0), (.77, .05, 2.1)), ((-.67, -.04, .85), (.67, .05, 1.95))]
    if name.startswith("tree_pot") and name != "tree_pot_tub":
        return post(.36, .52)
    if name == "tree_pot_tub":
        return [((-.7, -.7, 0), (.7, .7, .58)), *post(.05, 1.7)]
    if name == "tree_ring":
        return [((-.9, -.9, 0), (.9, .9, .15))]
    if name == "fountain":
        return [((-1.6, -.75, 0), (1.6, .75, .72)), ((-.75, -1.6, 0), (.75, 1.6, .72)), ((-1.2, -1.2, 0), (1.2, 1.2, .72)), *post(.3, 2.3)]
    if name == "fountain_bowl":
        return [((-1.9, -.85, 0), (1.9, .85, .57)), ((-.85, -1.9, 0), (.85, 1.9, .57)), ((-1.4, -1.4, 0), (1.4, 1.4, .57)), *post(.6, 1.5)]
    if name == "fountain_trough":
        return [((-1.15, -.46, 0), (1.15, .46, .66)), ((1.19, -.2, 0), (1.59, .2, 1.7))]
    return [(tuple(lo), tuple(hi))]


def materials():
    L = f"/levels/{LEVEL_NAME}/{D}"
    out = []
    for n, ground in GROUNDS.items():
        out.append(bng.material(f"mp_piazza_{n}", color_map=f"{L}/t_piazza_{n}_b.color.png", normal_map=f"{L}/t_piazza_{n}_nm.normal.png",
                                roughness_map=f"{L}/t_piazza_{n}_r.data.png", ground_type=ground, extra={"castShadows": False}))
    maps = dict(color_map=f"{L}/t_piazza_atlas_b.color.png", normal_map=f"{L}/t_piazza_atlas_nm.normal.png", roughness_map=f"{L}/t_piazza_atlas_r.data.png")
    out.append(bng.material("mp_piazza_kit", **maps, vert_color=True, ground_type="ROCK"))
    m = bng.material("mp_piazza_leaf", **maps, vert_color=True, alpha_test=110, double_sided=True, ground_type="LEAVES_THIN")
    m["Stages"][0]["opacityMap"] = f"{L}/t_piazza_atlas_o.data.png"
    out.append(m)
    for m in out:                                              # the same in every zone and every run
        h = hashlib.md5(m["name"].encode()).hexdigest()
        m["persistentId"] = f"{h[:8]}-{h[8:12]}-4{h[13:16]}-8{h[17:20]}-{h[20:32]}"
    return out


# ------------------------------------------------------------------ the step
def by_place(q):
    """Squares in blocks: the shapes that neighbours share are read once."""
    return int(q[2].centroid.x // 400), int(q[2].centroid.y // 400), q[0]


def piazze_step(root, report=None, only=None):
    """only: a box (x0, y0, x1, y1), a try on some squares."""
    t0 = time.time()
    lvl = os.path.join(root, "levels", LEVEL_NAME)
    folder = os.path.join(lvl, *D.split("/"))
    if os.path.isdir(folder):
        print("piazze: the level has it already, nothing done", flush=True)
        return 0
    core = json.load(open(ZONE))["core_local"] if isinstance(ZONE, str) else ZONE["core_local"]
    osm = Osm()
    sq = osm.squares(only or core)
    rep = {"squares": [], "left": []}
    lev = Level(root)
    n = len(sq)
    sq += yards(lev, only or core, shapely.union_all([q[2] for q in osm.squares((-1e9, -1e9, 1e9, 1e9))]))
    sq.sort(key=by_place)
    if not sq:
        print("piazze: no square in this zone", flush=True)
        return 0
    print(f"piazze: {n} squares, {len(sq) - n} yards, level read, {time.time() - t0:.0f} s", flush=True)
    objs, items, lights, ntri, floors, blocks = [], [], [], 0, [], {}
    for ident, name, poly, tags in sq:
        pl = Place(lev, osm, ident, name, poly, tags)
        c = poly.representative_point()
        row = {"id": ident, "name": name, "at": [round(c.x), round(c.y)], "m2": round(poly.area), "free": round(pl.free.area), "hand": round(pl.hand, 2)}
        if pl.hand > 0.12:
            rep["left"].append({**row, "why": "made by hand"})
            continue
        if pl.free.area < 0.2 * poly.area or pl.free.area < 45:
            rep["left"].append({**row, "why": "road, car park or houses"})
            continue
        if uneven(pl):
            rep["left"].append({**row, "why": "heaps or steps"})
            continue
        pl.kind = pl.style()
        pl.paved = pl.kind is not None
        if pl.paved:
            floors.append(pl.free)
            pl.level()
            mesh, row["under"] = paved(pl)
            blocks.setdefault((int(c.x // BLOCK), int(c.y // BLOCK)), []).append(mesh)
        t = furnish(pl)
        items += t.out
        lights += t.lights
        row["ground"], kinds = pl.kind or "as it was", {}
        for q in t.out:
            kinds[q[0].replace("prop_piazza_", "")] = kinds.get(q[0].replace("prop_piazza_", ""), 0) + 1
        row["things"] = kinds
        rep["squares"].append(row)
    for (i, j), M in sorted(blocks.items()):
        o = np.array([(i + .5) * BLOCK, (j + .5) * BLOCK, 0.0])
        data, n = encode_paving(joined(M), o)
        f = f"piazza_{i}_{j}"
        put(os.path.join(folder, f + ".cdae"), data)
        ob = bng.tsstatic(f"/levels/{LEVEL_NAME}/{D}/{f}.cdae", o, collision=True)
        ob["__parent"] = GROUP
        objs.append(ob)
        ntri += n
    if not rep["squares"]:
        print("piazze: nothing to do", rep["left"], flush=True)
        return 0
    os.makedirs(folder, exist_ok=True)
    z = kit()
    used = {q[0] for q in items}
    names = sorted({k.split(".")[0] for k in z.files})
    for n in names:
        if f"prop_piazza_{n}" in used:
            write_thing(os.path.join(folder, f"prop_piazza_{n}.dae"), z, n)
    for a in ("porfido", "acciottolato", "lastre", "atlas"):
        for k, suffix in (("b", "b.color"), ("nm", "nm.normal"), ("r", "r.data"), ("o", "o.data")):
            p = os.path.join(DATA, f"{a}_{k}.png")
            if os.path.exists(p):
                shutil.copyfile(p, os.path.join(folder, f"t_piazza_{a}_{suffix}.png"))
    bng.write_materials(os.path.join(folder, GROUP + ".materials.json"), materials())
    # the scene
    g = os.path.join(lvl, "main", "MissionGroup", "props")
    enc = lambda x: ("\n".join(json.dumps(o, separators=(",", ":")) for o in x) + "\n").encode()
    f = os.path.join(g, "items.level.json")
    put(f, enc([o for o in rows_of(f) if o.get("name") != GROUP] + [{"name": GROUP, "class": "SimGroup", "persistentId": bng.pid(), "__parent": "props"}]))
    objs += [{"class": "SpotLight", "persistentId": bng.pid(), "position": [round(float(v), 3) for v in p], "rotationMatrix": [1.0, 0.0, 0.0, 0.0, 0.0, -1.0, 0.0, 1.0, 0.0], **LAMP,
              "intensityUnit": "lm", "brightness": 0.7, "color": [1.0, 0.68, 0.40, 1.0], "castShadows": False, "isEnabled": False, "nightLight": "1", "__parent": GROUP} for p in lights]
    put(os.path.join(g, GROUP, "items.level.json"), enc(objs))
    rep["tufts"] = weed(lvl, floors)
    place(lvl, items)
    rep.update(things=len(items), lights=len(lights), triangles=ntri, seconds=round(time.time() - t0))
    print("piazze:", {k: v for k, v in rep.items() if k not in ("squares", "left")}, len(rep["squares"]), "squares,", len(rep["left"]), "left as they are", flush=True)
    if report:
        put(os.path.abspath(report), json.dumps(rep, indent=1, ensure_ascii=False).encode())
    return 0


def weed(lvl, floors):
    """Takes the tufts of grass off the pavings. A clump is a row of tufts along its x axis: it goes when any part of it stands there."""
    if not floors:
        return 0
    g = shapely.union_all(floors)
    shapely.prepare(g)
    gone = 0
    for f in sorted(glob.glob(os.path.join(lvl, "forest", TUFTS + "*.forest4.json"))):
        with open(f, encoding="utf-8") as h:                    # two million lines in a large zone: only the few near a paving are read whole
            rows = [r for r in h if r.strip()]
        if not rows:
            continue
        P = np.array([POS.search(r).group(1).split(",")[:2] for r in rows], float)
        k = np.flatnonzero(shapely.dwithin(shapely.points(P), g, TUFT_R + 2 * CLUMP_HALF))
        G = shapely.points(P[k])
        if "clump" in os.path.basename(f) and len(k):
            d = np.array([[v * o.get("scale", 1.0) * CLUMP_HALF for v in o["rotationMatrix"][:2]] for o in (json.loads(rows[q]) for q in k)], float)
            G = shapely.linestrings(np.stack([P[k] - d, P[k] + d], 1))
        off = set(k[shapely.dwithin(G, g, TUFT_R)].tolist())
        if off:
            gone += len(off)
            put(f, "".join(r for q, r in enumerate(rows) if q not in off).encode())
    return gone


def place(lvl, items):
    """The things into the forest files, their types into managedItemData.json."""
    md = os.path.join(lvl, "art", "forest", "managedItemData.json")
    managed = json.load(open(md))
    rows = {}
    for t, x, y, z, a, k in items:
        rows.setdefault(t, []).append(json.dumps({"ctxid": 1, "pos": [round(float(v), 3) for v in (x, y, z)], "rotationMatrix": bng.rot_local_x_to(a),
                                                  "scale": round(float(k), 4), "type": t}, separators=(",", ":")))
    for t, L in rows.items():
        f = os.path.join(lvl, "forest", f"{t}.forest4.json")
        old = open(f).read() if os.path.exists(f) else ""
        put(f, (old + ("\n" if old and not old.endswith("\n") else "") + "\n".join(L) + "\n").encode())
        if t not in managed:
            if not t.startswith("prop_piazza_"):
                raise KeyError(f"piazze: the level has no forest type {t}")
            managed[t] = {"name": t, "internalName": t, "class": "TSForestItemData", "persistentId": bng.pid(), "radius": RADIUS[t[12:]],
                          "shapeFile": f"/levels/{LEVEL_NAME}/{D}/{t}.dae"}
    put(md, json.dumps(managed, indent=1).encode())


def faults(root):
    """What is still wrong, for fault_count.py: islands and forecourts by a road, squares of OpenStreetMap without a paving of this step or of a
    hand-made one (squares that are all road or car park stay in the number), and tufts of grass that stand on a paving."""
    core = json.load(open(ZONE))["core_local"] if isinstance(ZONE, str) else ZONE["core_local"]
    osm, lev = Osm(), Level(root)
    sq = osm.squares(core)
    every = shapely.union_all([q[2] for q in osm.squares((-1e9, -1e9, 1e9, 1e9))])
    laid = [T[:, :, :2] for s in lev.ls.shapes if s.group == "props/" + GROUP and s.file.endswith(".cdae") for m, T in lev.ls.tris(s) if "piazza" in m]
    # walk_slabs comes later and paves forecourts with the slabs of the pavements: yards() finds those, and they are not bare (ti_1_0, 2027-01-02: 163 counted; of 54 in the centre 52 had slabs)
    slabs = [T[:, :, :2] for s in lev.ls.shapes if s.group == "roads/sidewalks" and s.file.endswith(".cdae") for m, T in lev.ls.tris(s) if m.startswith("mp_walk_slab")]
    slab = shapely.STRtree(shapely.polygons(np.concatenate(slabs)) if slabs else [])
    floor = shapely.STRtree(shapely.polygons(np.concatenate(laid)) if laid else [])

    def bare(p):
        x0, y0, x1, y1 = p.bounds
        x, y = (a.ravel() for a in np.meshgrid(np.arange(x0, x1, 2.0) + 1, np.arange(y0, y1, 2.0) + 1))
        k = shapely.contains_xy(p, x, y)
        P = np.stack([x[k], y[k]], 1)
        if not len(P) or len(np.unique(floor.query(shapely.points(P), predicate="intersects")[0])) > 0.12 * len(P):
            return False
        if len(np.unique(slab.query(shapely.points(P), predicate="intersects")[0])) > 0.5 * len(P):
            return False
        mine = [T for g, v in lev.near(p.bounds).items() if not COMMON.match(g) for _, T in v]
        return not mine or np.isfinite(heights(P, np.concatenate(mine), lev.ter.at(P[:, 0], P[:, 1]), -0.3, 1.2)).mean() <= 0.12

    tufts = 0
    for f in glob.glob(os.path.join(root, lev.lv, "forest", TUFTS + "*.forest4.json")):
        P = [o["pos"][:2] for o in rows_of(f)]
        if P and laid:
            tufts += len(np.unique(floor.query(shapely.points(P), predicate="intersects")[0]))
    n = {"bare_squares": 0, "bare_forecourts": 0, "tufts_on_squares": tufts}
    for q in sorted(sq + yards(lev, core, every), key=by_place):
        if bare(q[2]) and not (q[3].get("yard") and uneven(Place(lev, osm, *q))):
            n["bare_forecourts" if q[3].get("yard") else "bare_squares"] += 1
    return n


if __name__ == "__main__":
    b = tuple(map(float, sys.argv[2].split(","))) if len(sys.argv) > 2 else None
    sys.exit(piazze_step(sys.argv[1], report=os.environ.get("PIAZZE_REPORT"), only=b))
