"""The Swissminiatur at Melide (Ticino zone ti_1_m1), here "SWISSMINIATURBO": the lawns with their ponds and paths, the
rock and snow of the Eiger group and the Matterhorn, the miniature railway with its trains, about a hundred models
at 1:25, pergolas, the long solar canopy, hedges.

The ground is a mesh of its own on the 0.5 m survey (dati/melide.npz): the level's terrain has 1.5 m squares, a canal of
the park is 1.2 m wide. swisstopo's height model holds the rocks of the park as ground, so the mountains stand
where and as high as they do. Models placed by eye on the orthophoto and drawn from free photos (docs/melide_foto.md).
"""
import json
import math
import os

import numpy as np
import shapely
import shapely.prepared
from scipy import ndimage as nd
from shapely.geometry import LineString, Point, Polygon

import case_kit as ck
import melide_mini as mm
from breno import Frame
from melide_mini import (ARDESIA, ATLAS, BIANCO, BRUNO, CREMA, CUT, GRASS, GRIGIO, LEAF, METAL, PATH, PERG, PLAIN, RAME, ROCK, SASSO,
                         TEGOLE, WATER, WHITE, Mini, Out, bush, conifer)

DATI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "dati")
ORIGIN = (6410.0, -4120.0)
WOOD = (170, 144, 116)

# ponds and creeks that OpenStreetMap does not have, traced on SWISSIMAGE
CREEKS = [[(6413.2, -4095), (6412.5, -4098), (6413, -4103.5), (6415.5, -4105.5), (6419, -4110), (6422, -4111), (6425.5, -4115), (6428, -4118),
           (6429.5, -4120.5), (6428, -4125), (6426.8, -4128.5), (6424.2, -4130), (6427, -4133.5), (6430, -4135.2), (6436, -4135.6)],
          [(6396, -4082.5), (6397.5, -4085.5), (6399.5, -4087), (6403.5, -4085.8), (6407, -4084.2), (6411.5, -4083.2)],
          [(6386, -4105.8), (6390, -4107.6), (6394, -4107.8)]]
PONDS = [[(6438.6, -4131), (6443.2, -4133), (6442.3, -4137), (6439, -4138), (6435.2, -4137.8), (6434.6, -4135.4), (6437, -4134.6)],
         [(6436, -4138.6), (6440, -4138.8), (6442.4, -4143), (6443.2, -4148.6), (6440.6, -4146.4), (6438.6, -4144.6), (6436.2, -4144.2), (6435, -4141.8)],
         [(6382.4, -4142.4), (6384.6, -4144), (6387.4, -4148.8), (6388.6, -4156.4), (6386.6, -4156.2), (6383.2, -4152.4), (6382.6, -4147)],
         [(6397.2, -4106.4), (6402.6, -4105.6), (6403.2, -4108.2), (6398.6, -4109.4), (6396.8, -4108.4)]]
MEADOWS = [[(6454, -4101.6), (6456.6, -4100.6), (6458.6, -4101.4), (6458.4, -4103.8), (6457, -4104.2)],                      # the two yellow-green pools
           [(6460.2, -4106.6), (6462.6, -4105), (6465, -4108.4), (6466, -4110.8), (6463.4, -4111.6), (6461, -4109)]]
MOUNTAINS = [[(6436, -4099), (6447, -4100), (6452, -4103.5), (6455, -4108), (6456.5, -4114), (6461, -4117), (6465, -4123), (6464.5, -4128.5), (6460, -4131),
              (6455, -4130), (6452.5, -4126), (6450, -4119), (6449, -4112), (6445, -4109.5), (6437, -4108.5), (6434, -4104)],
             [(6447, -4150.5), (6449.5, -4149), (6452.5, -4154), (6452, -4158.5), (6447.5, -4159.5), (6446, -4154)],
             [(6420.8, -4136.3), (6424, -4137), (6424.3, -4143), (6421.5, -4143)]]
# the summits, which the height model rounds off: x, y, metres more, how wide
PEAKS = [(6450.25, -4157.4, 1.3, 1.0), (6457.25, -4124.75, 0.7, 0.9), (6452.25, -4108.25, 0.7, 0.8), (6439.75, -4104.25, 0.9, 1.0)]
PLAZAS = [[(6353, -4100), (6357.3, -4096.5), (6364, -4097.5), (6365, -4100), (6367.5, -4101), (6370, -4105), (6365, -4107), (6361.5, -4110), (6357, -4117.5),
           (6353.5, -4123.5), (6352.5, -4130), (6354.5, -4137.5), (6357, -4141), (6363, -4144.8), (6376.5, -4149.5), (6379.5, -4154), (6381, -4156.5),
           (6376, -4158.8), (6370, -4157), (6366, -4152), (6351, -4142.5), (6340, -4139), (6340, -4124), (6350, -4120), (6357.5, -4110.5), (6351, -4107.5)],
          [(6373, -4070), (6376, -4070.5), (6384, -4080.5), (6388, -4079), (6386, -4081.6), (6377, -4082.5), (6372, -4076)],
          [(6450.6, -4139), (6454.4, -4139), (6454.4, -4141.5), (6452.6, -4143.5), (6450.4, -4143)],
          [(6428, -4163), (6438, -4164), (6440.5, -4168), (6428, -4168.6)], [(6452, -4164), (6462, -4163.6), (6461, -4168), (6452, -4168)]]
PERGOLAS = [[(6397, -4090.3), (6405.5, -4087), (6406.2, -4089.3), (6398, -4092.8)],
            [(6393.8, -4096.9), (6400.9, -4093.7), (6401.7, -4096), (6396.9, -4098), (6398, -4101.5), (6395.5, -4100.8)],
            [(6419, -4098), (6421.4, -4096), (6424.3, -4100), (6426.8, -4100), (6427, -4102.7), (6423.5, -4103.2)],
            [(6412.8, -4111.5), (6416.5, -4109.4), (6419.6, -4116), (6423, -4117.8), (6419.8, -4120.3), (6417, -4118)],
            [(6374.5, -4116.7), (6377.7, -4118.2), (6375, -4124.9), (6372.2, -4123.9)],
            [(6380.6, -4118.6), (6390.8, -4116.3), (6391.5, -4122), (6389, -4122.5), (6388, -4119.6), (6384, -4120.2), (6384.8, -4123.7), (6381.9, -4123.9)],
            [(6434.2, -4122.9), (6437.8, -4118.8), (6441.8, -4123.6), (6437.4, -4125.3)],
            [(6421.3, -4152.3), (6423.6, -4150.4), (6428.2, -4157.2), (6425, -4158.4)],
            [(6457.3, -4140.5), (6459.5, -4138.8), (6461.6, -4143), (6460.5, -4147.2), (6455.7, -4149), (6455.3, -4146.6), (6458.3, -4145.4)]]
CANOPY = ((6409.2, -4072.6), (6461.6, -4097.6))                                  # the ridge of the long solar canopy along the road
HEDGE_N = [(6397.5, -4066.5), (6409, -4070.3), (6421, -4076.2), (6442, -4085.9), (6463.6, -4096.2), (6474, -4098.9)]
HEDGE_E = [(6466.4, -4099.5), (6471.8, -4110.5), (6475.2, -4118.5), (6475.6, -4124.5), (6472.2, -4135.5), (6468, -4151), (6464.3, -4166)]
# the park's real trees, planes cut low: x, y, height, kind (0 broad, 1 small)
TREES = [(6375, -4084, 5.2, 0), (6366, -4087, 5.4, 0), (6371, -4080.5, 4.8, 1), (6361, -4095, 4.8, 0), (6390, -4077, 5.0, 0), (6400.5, -4075.5, 4.6, 0),
         (6350.8, -4101, 4.6, 0), (6356, -4113, 3.6, 1), (6350.4, -4123, 4.6, 0), (6350, -4150, 4.6, 0), (6357, -4154.6, 5.0, 0), (6363, -4156.4, 4.4, 1),
         (6379, -4160.4, 5.0, 0), (6384.6, -4163.4, 3.0, 1), (6402, -4168.8, 4.6, 0), (6396, -4171.6, 4.0, 1), (6392, -4166.6, 3.4, 1), (6414, -4172.4, 4.8, 0),
         (6423, -4173, 5.0, 0), (6426.4, -4094.6, 3.8, 1), (6400.4, -4103.2, 3.4, 1), (6414, -4131.6, 3.8, 1), (6449.6, -4135.2, 3.2, 1), (6460.4, -4170, 5.2, 0),
         (6457, -4176.4, 4.6, 1), (6358.2, -4101.6, 2.6, 1), (6357, -4106.4, 2.6, 1)]


# ------------------------------------------------------------------ the survey and the plan
class Park:
    """Heights and plan of the park. h(x, y): the ground; level(x, y): the water; every shape in level coordinates."""

    def __init__(self):
        z = np.load(os.path.join(DATI, "melide.npz"))
        self.x0, self.y0 = float(z["box"][0]), float(z["box"][1])
        self.H = z["cm"] / 100.0 + float(z["z0"])
        self.lum, self.green = z["lum"].astype(float), z["green"].astype(float) - 128
        d = json.load(open(os.path.join(DATI, "melide.json"), encoding="utf-8"))
        self.fence = Polygon(d["fence"]).buffer(0)
        osm = Polygon(d["water"]).buffer(0)
        self.islets = shapely.union_all([Polygon(q).buffer(0.0) for q in d["islets"]])
        self.pools = shapely.union_all([Polygon(q).buffer(0.25) for q in MEADOWS])
        self.water = shapely.union_all([osm, *[LineString(c).buffer(0.62) for c in CREEKS], *[Polygon(p).buffer(0.2) for p in PONDS]]).difference(self.islets).buffer(0)
        self.mount = shapely.union_all([Polygon(p) for p in MOUNTAINS])
        self.tracks = [(np.array(t["p"]), t["tunnel"]) for t in d["tracks"]]
        walk = [LineString(p).buffer(1.0 if i else 1.0, cap_style="flat", join_style="round") for i, p in enumerate(d["paths"])]
        self.paths = shapely.union_all([*walk, *[Polygon(p).buffer(0) for p in PLAZAS]]).intersection(self.fence)
        self.paths = self.paths.difference(self.mount.buffer(0.2)).buffer(0.15).buffer(-0.3).buffer(0.15)
        self.bridges = self.paths.intersection(self.water)
        self.water = self.water.difference(self.paths).buffer(-0.02).buffer(0.02)
        self._levels()

    def _grid(self, geom):
        n, m = self.H.shape
        X, Y = np.meshgrid(self.x0 + 0.25 + np.arange(m) * 0.5, self.y0 + 0.25 + np.arange(n) * 0.5)
        return shapely.contains_xy(geom, X, Y)

    def _levels(self):
        """The water level of each pond (smoothed along the creeks) and the ground carried over the water for the bridges."""
        w = self._grid(self.water.union(self.bridges).buffer(0.1))
        lab, k = nd.label(w, np.ones((3, 3)))
        L = np.zeros(self.H.shape)
        for q in range(1, k + 1):
            m = lab == q
            v = np.where(m, nd.percentile_filter(self.H, 20, 5), 0)
            s = 5.0
            L = np.where(m, nd.gaussian_filter(v, s) / np.maximum(nd.gaussian_filter(m.astype(float), s), 1e-6), L)
        far = nd.distance_transform_edt(~w, return_distances=False, return_indices=True)
        self.L = L[tuple(far)] - 0.05                                                  # the water, and round it its nearest level
        near = nd.distance_transform_edt(~w) < 4
        self.over = np.where(near & ~w, np.maximum(self.H, self.L + 0.12), self.H)     # the banks stand out of the water
        a = nd.gaussian_filter(np.where(w, 0, self.over), 2.2) / np.maximum(nd.gaussian_filter((~w).astype(float), 2.2), 1e-4)
        self.deck = np.where(w, np.maximum(a, self.L + 0.14), self.over)

    def _at(self, G, x, y):
        c = np.array([(np.asarray(y, float) - self.y0) * 2 - 0.5, (np.asarray(x, float) - self.x0) * 2 - 0.5])
        return nd.map_coordinates(G, c.reshape(2, -1), order=1, mode="nearest").reshape(np.shape(x))

    def h(self, x, y):
        """The ground, over the water the height of a bridge."""
        return self._at(self.deck, x, y)

    def level(self, x, y):
        return self._at(self.L, x, y)

    def light(self, x, y):
        return self._at(self.lum, x, y)


_park = []


def park():
    if not _park:
        _park.append(Park())
    return _park[0]


# ------------------------------------------------------------------ the ground
def cut_grid(region, step, box):
    """The region cut by a grid of `step` metres: (n, 3, 2) triangles, counterclockwise. Neighbours share their corners."""
    x0, y0, x1, y1 = box
    X, Y = np.meshgrid(np.arange(x0, x1, step), np.arange(y0, y1, step))
    X, Y = X.ravel(), Y.ravel()
    C = shapely.box(X, Y, X + step, Y + step)
    shapely.prepare(region)
    full = shapely.contains(region, C)
    part = ~full & shapely.intersects(region, C)
    q = np.stack([np.c_[X, Y], np.c_[X + step, Y], np.c_[X + step, Y + step], np.c_[X, Y + step]], 1)[full]
    odd = (np.round((q[:, 0, 0] + q[:, 0, 1]) / step).astype(int) % 2 == 0)[:, None, None]
    T = [np.where(odd, q[:, [0, 1, 2]], q[:, [0, 1, 3]]), np.where(odd, q[:, [0, 2, 3]], q[:, [1, 2, 3]])]
    P = shapely.get_parts(shapely.intersection(region, C[part]))
    P = P[(shapely.get_type_id(P) == 3) & (shapely.area(P) > 1e-4)]
    t = shapely.get_parts(shapely.constrained_delaunay_triangles(P))
    t = shapely.get_coordinates(t).reshape(-1, 4, 2)[:, :3]
    s = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    t = np.where((s < 0)[:, None, None], t[:, [0, 2, 1]], t)[np.abs(s) > 1e-5]
    return np.concatenate([*T, t])


def lift(T, h, e=0.3):
    """Points (n, 3, 3) with heights h(x, y) and the smooth normals of that surface."""
    x, y = T[..., 0], T[..., 1]
    N = np.stack([(h(x - e, y) - h(x + e, y)) / (2 * e), (h(x, y - e) - h(x, y + e)) / (2 * e), np.ones(x.shape)], -1)
    return np.concatenate([T, h(x, y)[..., None]], -1), N / np.linalg.norm(N, axis=-1, keepdims=True)


def hills(x, y, seed=3):
    """A smooth random field of about +-1 for the shades of the lawn."""
    r = np.random.default_rng(seed)
    v = 0
    for _ in range(7):
        a, f, p = r.uniform(0, 6.28), r.uniform(0.12, 0.9), r.uniform(0, 6.28)
        v = v + np.sin((np.cos(a) * x + np.sin(a) * y) * f + p)
    return v / 3.0


def ground(o, z_of):
    """Lawn, paths, water, snow and rock."""
    p = park()
    box = tuple(np.floor(p.fence.bounds[:2])) + tuple(np.ceil(p.fence.bounds[2:]))
    lawn = p.fence.difference(shapely.union_all([p.water, p.paths, p.mount, p.pools])).buffer(0)
    T = cut_grid(lawn, 1.0, box)
    P, N = lift(T, under_slabs(z_of))
    v = hills(T[..., 0], T[..., 1])[..., None]
    dry = np.clip(hills(T[..., 0] * 0.6, T[..., 1] * 0.6, 8), 0, 1)[..., None]
    o.tris(GRASS, P, T / 1.7, np.clip(np.array([112, 140, 74]) + v * [9, 10, 6] + dry * [26, 8, 4], 0, 255), N)
    T = cut_grid(p.paths.union(p.bridges), 1.0, box)
    P, N = lift(T, lambda x, y: z_of(x, y) + 0.015)
    o.tris(PATH, P, T / 2.3, np.clip(np.array([176, 172, 164]) + 7 * hills(T[..., 0], T[..., 1], 5)[..., None], 0, 255), N)
    T = cut_grid(p.water, 2.0, box)
    P, N = lift(T, p.level)
    o.tris(WATER, P, T / 3.0, (74, 86, 56), N)
    T = cut_grid(p.pools, 1.0, box)
    P, N = lift(T, lambda x, y: z_of(x, y) - 0.03)
    o.tris(WATER, P, T / 3.0, (150, 158, 62), N)
    # the mountains: the survey with a little crag, white where the orthophoto is white
    T = cut_grid(p.mount.intersection(p.fence), 0.5, box)

    def crag(x, y):
        d = np.clip(shapely.distance(shapely.points(x, y), p.mount.boundary) / 0.8, 0, 1)
        s = np.abs(np.sin(x * 2.9 + 1.3 * np.sin(y * 2.1)) * np.sin(y * 3.3 + np.sin(x * 2.3)))
        top = sum(q * np.exp(-np.hypot(x - a, y - b) / r) for a, b, q, r in PEAKS)
        return z_of(x, y) + d * (0.22 * s - 0.06) + d * top
    P = np.concatenate([T, crag(T[..., 0], T[..., 1])[..., None]], -1)
    s = np.clip((p.light(T[..., 0], T[..., 1]) - 118) / 60, 0, 1)
    n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    steep = np.clip(1.25 - 1.8 * n[:, 2] / np.linalg.norm(n, axis=1), 0, 0.85)[:, None]
    s = (s * (1 - steep))[..., None]
    o.tris(ROCK, P, T / 2.1 + P[..., 2:] * 0.4, np.array([138, 134, 128]) * (1 - s) + np.array([255, 255, 255]) * s)
    skirt(o, p.fence, z_of)


def _rings(geom):
    for g in shapely.get_parts(geom):
        if g.geom_type == "Polygon":
            yield from (g.exterior, *g.interiors)


def skirt(o, fence, z_of):
    """The edge of the mesh down into the terrain."""
    for r in _rings(fence.segmentize(1.0)):
        c = np.array(r.coords)
        if not r.is_ccw:
            c = c[::-1]
        z = z_of(c[:, 0], c[:, 1])
        a, b = np.c_[c, z - 0.6], np.c_[c, z]
        o.quads(PLAIN, np.stack([a[:-1], a[1:], b[1:], b[:-1]], 1), None, (128, 124, 112))


def edging(o, z_of):
    """The stones along the ponds and the low kerbs of the paths."""
    p = park()
    rng = np.random.default_rng(6)

    def strip(line, w, z0, z1, col, jitter=0.0):
        c = np.array(line.coords)
        if len(c) < 2:
            return
        t = np.gradient(c, axis=0)
        t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
        n = np.stack([-t[:, 1], t[:, 0]], 1) * w / 2
        k = 1 + jitter * rng.standard_normal((len(c), 1))
        L, R = c + n * k, c - n * k
        hi = z1(c[:, 0], c[:, 1]) + jitter * 0.08 * rng.standard_normal(len(c))
        lo = z0(c[:, 0], c[:, 1])
        S = lambda P, z: np.c_[P, z]
        Q = [np.stack([S(R, hi)[:-1], S(R, hi)[1:], S(L, hi)[1:], S(L, hi)[:-1]], 1),
             np.stack([S(R, lo)[:-1], S(R, lo)[1:], S(R, hi)[1:], S(R, hi)[:-1]], 1),
             np.stack([S(L, lo)[1:], S(L, lo)[:-1], S(L, hi)[:-1], S(L, hi)[1:]], 1)]
        q = np.concatenate(Q)
        s = np.array(col) * (1 + 0.09 * rng.standard_normal((len(c) - 1, 1)))
        run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))] / 1.1
        up = np.r_[np.full(len(c) - 1, w), np.repeat(np.maximum(hi - lo, 0.05)[:-1][None], 2, 0).ravel()] / 1.1
        a, b = np.tile(run[:-1], 3), np.tile(run[1:], 3)
        uv = np.stack([np.stack([a, 0 * a], -1), np.stack([b, 0 * a], -1), np.stack([b, up], -1), np.stack([a, up], -1)], 1)
        o.tris(ROCK, q[:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3, 3), uv[:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3, 2), np.clip(np.repeat(np.tile(s, (3, 1)), 2, 0)[:, None], 0, 255))
    inside = p.fence.buffer(-0.4)
    banks = p.water.simplify(0.06).boundary.segmentize(1.2).intersection(inside)
    for g in shapely.get_parts(shapely.line_merge(banks) if banks.geom_type != "LineString" else banks):
        if g.length > 0.6:
            strip(g, 0.24, lambda x, y: p.level(x, y) - 0.25, lambda x, y: np.maximum(z_of(x, y) + 0.03, p.level(x, y) + 0.1), (168, 158, 142), 0.18)
        c = along(np.array(g.coords), 0.85)
        for x, y in c + rng.normal(0, 0.09, c.shape):
            v = rng.uniform(0.75, 1.1)
            stone(o, x, y, float(max(p.level(x, y) - 0.1, z_of(x, y) - 0.22)), rng.uniform(0.28, 0.55), rng.uniform(0.36, 0.62), (int(206 * v), int(202 * v), int(194 * v)), rng)
    kerb = p.paths.simplify(0.05).boundary.segmentize(1.5).intersection(inside).difference(p.mount.buffer(0.5))
    for g in shapely.get_parts(shapely.line_merge(kerb) if kerb.geom_type != "LineString" else kerb):
        if g.length > 0.6:
            strip(g, 0.13, lambda x, y: z_of(x, y) - 0.12, lambda x, y: z_of(x, y) + 0.055, (196, 192, 182), 0.05)


def stone(o, x, y, z, r, h, col, rng):
    """A rough stone: a lumpy ball of few faces."""
    t = np.array([-0.3, 0.6, 1.5])
    f = np.linspace(0, 2 * math.pi, 6)
    R = 1 + 0.2 * rng.standard_normal((3, 6))
    R[:, -1] = R[:, 0]
    P = np.stack([r * R * np.cos(t)[:, None] * np.cos(f), 0.8 * r * R * np.cos(t)[:, None] * np.sin(f), h * 0.4 + h * 0.6 * np.sin(t)[:, None] * np.ones(6)], -1)
    s = Mini(o, x, y, z, rng.uniform(0, 360))
    q = lambda X: np.concatenate([np.stack([X[:-1, :-1], X[:-1, 1:], X[1:, 1:]], 2), np.stack([X[:-1, :-1], X[1:, 1:], X[1:, :-1]], 2)]).reshape(-1, 3, 3)
    T = s.W(q(P))
    o.tris(ROCK, T, (T[..., :2] + T[..., 2:]) / 1.3, col)


# ------------------------------------------------------------------ the miniature railway
def along(P, step):
    g = LineString(P)
    n = max(2, int(round(g.length / step)) + 1)
    return np.array([g.interpolate(t, normalized=True).coords[0] for t in np.linspace(0, 1, n)])


def railway(o, z_of):
    """Track ribbons (gravel, sleepers, two rails) on low beds, except in the tunnels."""
    uv = o.cell("binario")
    for P, tunnel in park().tracks:
        c = along(P, 0.6)
        keep = shapely.contains_xy(park().fence.buffer(-0.35), c[:, 0], c[:, 1])
        if tunnel and LineString(P).length > 3 or keep.sum() < 2:
            continue
        t = np.gradient(c, axis=0)
        t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
        n = np.stack([-t[:, 1], t[:, 0]], 1)
        z = np.maximum(nd.uniform_filter1d(z_of(c[:, 0], c[:, 1]), 5, mode="nearest"), z_of(c[:, 0], c[:, 1])) + 0.05
        S = lambda k, dz: np.c_[c + n * k, z + dz]
        for a, b, za, zb, top in ((-0.2, 0.2, 0, 0, True), (-0.34, -0.2, -0.16, 0, False), (0.2, 0.34, 0, -0.16, False)):
            Q = np.stack([S(a, za)[:-1], S(b, zb)[:-1], S(b, zb)[1:], S(a, za)[1:]], 1)[:, ::-1]
            Q = Q[keep[:-1] & keep[1:]]
            if top:
                o.quads(ATLAS, Q, uv[[3, 0, 1, 2]] if False else uv[[2, 1, 0, 3]], WHITE)
            else:
                o.quads(PLAIN, Q, None, (150, 144, 134))


def catenary(o, z_of):
    """The masts of the overhead line, one side of the track, every 1.8 m."""
    p = park()
    ok = p.fence.buffer(-0.6).difference(shapely.union_all([p.paths, p.mount.buffer(0.4)]))
    for P, tunnel in p.tracks:
        if tunnel or LineString(P).length < 5:
            continue
        c = along(P, 1.8)
        t = np.gradient(c, axis=0)
        for (x, y), (a, b) in zip(c, t / np.linalg.norm(t, axis=1, keepdims=True)):
            m = (x - b * 0.27, y + a * 0.27)
            if ok.contains(Point(m)):
                s = Mini(o, *m, float(z_of(x, y)) + 0.02, math.degrees(math.atan2(-a, b)) + 180)
                s.box(-0.012, 0.012, -0.012, 0.012, 0, 0.36, "bianco", (124, 128, 126), size=9)
                s.box(-0.3, 0.0, -0.006, 0.006, 0.31, 0.325, "bianco", (124, 128, 126), size=9)


TRAINS = [((6418, -4094.8), "rosso", 5, 1), ((6466, -4110), "rosso", 4, 1), ((6373, -4146.6), "crema", 8, 1), ((6370, -4144.7), "verde", 5, 1), ((6401, -4128), "crema", 6, 1),
          ((6361.5, -4111), "blu", 5, 1), ((6418, -4155), "rosso", 5, 1), ((6448, -4118), "rosso", 3, 1), ((6436.5, -4096.2), "merci", 6, 1), ((6398, -4151.8), "merci", 5, 1),
          ((6461, -4137), "blu", 4, 1), ((6430.5, -4138.2), "crema", 5, 1)]


def trains(o, z_of):
    p = park()
    for at, kind, n, way in TRAINS:
        g = min((LineString(P) for P, tun in p.tracks if not tun and LineString(P).length > 6.0), key=lambda q: q.distance(Point(at)))
        s = g.project(Point(at)) - n * 0.55
        for i in range(n):
            a, b = s + i * 1.08, s + i * 1.08 + 1.0
            if a < 0 or b > g.length:
                continue
            u, v = np.array(g.interpolate(a).coords[0]), np.array(g.interpolate(b).coords[0])
            m = (u + v) / 2
            if not p.fence.buffer(-0.5).contains(Point(m)):
                continue
            c = np.array([g.interpolate(q).coords[0] for q in np.linspace(a, b, 4)])
            w = Mini(o, *m, float(z_of(c[:, 0], c[:, 1]).max()) + 0.07, math.degrees(math.atan2(*(v - u)[::-1])))
            loco = i == n - 1
            cell = kind if not (loco and kind == "merci") else "verde"
            w.box(-0.49, 0.49, -0.062, 0.062, 0.02, 0.165 if not loco else 0.17, cell, WHITE, size=1.0, top_col=(118, 120, 124))
            if loco:
                w.box(-0.25, 0.25, -0.03, 0.03, 0.17, 0.19, "muro", (90, 92, 96))


# ------------------------------------------------------------------ the models
def casa(s, L, B, H, roof=TEGOLE, wall=CREMA, cell="case", kind="gable", pitch=0.75, rcell="tegole", over=0.07):
    """A house: L along a, B wide, walls H high."""
    a, b = L / 2, B / 2
    s.walls(s.rect(-a, a, -b, b), -0.25, 0, "pietra", GRIGIO, 1.0)
    s.walls(s.rect(-a, a, -b, b), 0, H, cell, wall, H * 2.2)
    if kind == "gable":
        s.gable(-a, a, -b, b, H, H + b * pitch, roof, rcell, wall, "muro", over)
    elif kind == "hip":
        s.hip(-a, a, -b, b, H, H + b * pitch, roof, rcell, over)
    else:
        s.slab(s.rect(-a, a, -b, b), H, roof)
        for r in ((-a, a, -b, -b + 0.05), (-a, a, b - 0.05, b), (-a, -a + 0.05, -b, b), (a - 0.05, a, -b, b)):
            s.box(*r, H, H + 0.05, "muro", wall)


def chalet(s, L=1.0, B=0.8, H=0.42, roof=BRUNO):
    casa(s, L, B, H, roof, WHITE, "chalet", pitch=0.5, over=0.16)


def torre(s, a, b, w, H, roof=TEGOLE, spire=0.8, cell="campanile", col=SASSO, clock=False):
    """A square tower with a pyramid (spire: its height)."""
    r = s.rect(a - w / 2, a + w / 2, b - w / 2, b + w / 2)
    s.walls(r, -0.2, H * 0.62, "pietra", col, w)
    s.walls(r, H * 0.62, H, cell, col, w)
    if clock:
        q = w * 0.4
        for f in (((a - q, b - w / 2 - 0.012), (a + q, b - w / 2 - 0.012)), ((a + w / 2 + 0.012, b - q), (a + w / 2 + 0.012, b + q)),
                  ((a + q, b + w / 2 + 0.012), (a - q, b + w / 2 + 0.012)), ((a - w / 2 - 0.012, b + q), (a - w / 2 - 0.012, b - q))):
            s.panel(*f, H * 0.62 - 2 * q, H * 0.62, "orologio", WHITE, 9)
    s.hip(a - w / 2, a + w / 2, b - w / 2, b + w / 2, H, H + spire, roof, "tegole", 0.03, 0)


def chiesa(s, L=1.8, B=0.8, H=0.55, roof=TEGOLE, wall=BIANCO, tower=1.3, side=0.0, spire=0.7, cell="arcate"):
    """A village church, the tower at its -a end."""
    casa(s, L, B, H, roof, wall, cell, pitch=0.95)
    torre(s, -L / 2 - 0.12, side, 0.36, tower, roof, spire, "campanile", wall, True)


def duomo(s, L=3.4, B=1.3, H=0.75, roof=BRUNO, wall=SASSO, towers=((-1.85, 0.0, 0.6, 2.1),), spire=1.3, crown=True):
    """A gothic minster: low aisles, a high nave, a choir, one or two towers with pinnacles."""
    a, b = L / 2, B / 2
    s.box(-a, a, -b, b, -0.2, H * 0.62, "gotico", wall, None, (150, 140, 130), H * 0.8)
    s.walls(s.rect(-a, a, -b * 0.55, b * 0.55), H * 0.6, H * 1.25, "gotico", wall, H * 0.8)
    s.gable(-a, a, -b * 0.55, b * 0.55, H * 1.25, H * 1.25 + b * 0.75, roof, "tegole", wall, "pietra", 0.03)
    s._roof([[(-a, -b, H * 0.62), (a, -b, H * 0.62), (a, -b * 0.55, H * 0.85), (-a, -b * 0.55, H * 0.85)],
             [(a, b, H * 0.62), (-a, b, H * 0.62), (-a, b * 0.55, H * 0.85), (a, b * 0.55, H * 0.85)]], "tegole", roof)
    s.round(a, 0, b * 0.55, -0.2, H * 1.2, "gotico", wall, 10)
    s.cone(a, 0, b * 0.6, H * 1.2, H * 1.2 + b * 0.7, roof)
    for x in np.arange(-a + 0.2, a, 0.42):
        for q in (-1, 1):
            s.box(x - 0.03, x + 0.03, q * b - 0.05, q * b + 0.05, -0.2, H * 0.95, "pietra", wall, size=0.5)
            s.cone(x, q * b, 0.05, H * 0.95, H * 1.15, wall, 4, "muro")
    for x, y, w, h in towers:
        s.walls(s.rect(x - w / 2, x + w / 2, y - w / 2, y + w / 2), -0.2, h, "gotico", wall, w)
        s.slab(s.rect(x - w / 2, x + w / 2, y - w / 2, y + w / 2), h, wall)
        for i in (-1, 1):
            for j in (-1, 1):
                s.cone(x + i * w * 0.45, y + j * w * 0.45, 0.06, h, h + 0.3, wall, 4, "muro")
        s.round(x, y, w * 0.34, h, h + spire * 0.3, "campanile", wall, 8)
        s.cone(x, y, w * 0.36, h + spire * 0.3, h + spire * 1.2, wall if crown else roof, 8, "pietra" if crown else "tegole")


def castello(s, L=2.6, B=1.7, H=0.6, roof=TEGOLE, wall=SASSO, towers="abcd", th=1.0, keep=(0.0, 0.0), r=0.24, kh=1.35, court=True):
    """A castle: a curtain wall with battlements, round towers with cones at its corners, wings and a keep inside."""
    a, b = L / 2, B / 2
    rc = s.rect(-a, a, -b, b)
    s.walls(rc, -0.3, H * 0.62, "pietra", wall, 1.0)
    s.slab(rc, H * 0.3, (176, 166, 148))
    inn = s.rect(-a + 0.08, a - 0.08, -b + 0.08, b - 0.08)
    for p, q in zip(inn, [*inn[1:], inn[0]]):
        s.panel(q, p, H * 0.3, H * 0.62, "pietra", wall)
    s.merli(rc, H * 0.6, 0.07, 0.08, wall)
    for k, (x, y) in zip("abcd", rc):
        if k in towers:
            s.round(x, y, r, -0.3, H * th * 1.25, "rocca", wall, 10)
            s.cone(x, y, r + 0.05, H * th * 1.25, H * th * 1.25 + r * 2.4, roof)
    if court:
        w = min(0.62, B * 0.34)
        s.at(0, b - w / 2 - 0.05, H * 0.3)
        q = s.at(0, b - w / 2 - 0.06, H * 0.3)
        q.walls(q.rect(-a * 0.72, a * 0.72, -w / 2, w / 2), 0, H * 0.85, "castello", wall, 1.0)
        q.gable(-a * 0.72, a * 0.72, -w / 2, w / 2, H * 0.85, H * 0.85 + w * 0.5, roof, "tegole", wall, "pietra")
        q = s.at(-a * 0.55, -0.1, H * 0.3, 90)
        q.walls(q.rect(-b * 0.5, b * 0.5, -w / 2, w / 2), 0, H * 0.7, "castello", wall, 1.0)
        q.gable(-b * 0.5, b * 0.5, -w / 2, w / 2, H * 0.7, H * 0.7 + w * 0.5, roof, "tegole", wall, "pietra")
    if keep:
        torre(s, keep[0], keep[1], 0.46, kh, roof, 0.45, "castello", wall)


def borgo(s, pts, roofs=(TEGOLE, BRUNO), h=(0.4, 0.62), seed=1, walls=((240, 226, 196), (246, 240, 228), (232, 206, 176), (222, 222, 214))):
    """A row or a heap of small town houses at (a, b, angle, length)."""
    r = np.random.default_rng(seed)
    for a, b, t, L in pts:
        q = s.at(a, b, 0, t)
        casa(q, L, 0.5, r.uniform(*h), roofs[r.integers(len(roofs))], walls[r.integers(len(walls))], ("case", "case3")[r.integers(2)], pitch=0.85)


def palazzo_federale(s):
    """The federal palace, long along a: two wings and between them the parliament under its copper dome."""
    for q in (-1, 1):
        w = s.at(q * 3.9, 0)
        w.box(-1.9, 1.9, -0.75, 0.75, -0.2, 1.1, "palazzo", (222, 226, 206), size=1.3)
        w.hip(-1.9, 1.9, -0.75, 0.75, 1.1, 1.42, (176, 112, 92) if q > 0 else (160, 170, 176), "tegole", 0.05, 2.9)
        for x in (-1.75, 1.75):
            w.box(x - 0.32, x + 0.32, -0.84, 0.84, -0.2, 1.22, "palazzo", (226, 230, 210), size=0.8)
            w.hip(x - 0.32, x + 0.32, -0.84, 0.84, 1.22, 1.5, RAME, "lamiera", 0.03, 0.7)
        s.box(q * 1.72 - 0.35, q * 1.72 + 0.35, -0.5, 0.5, -0.2, 0.95, "palazzo", (222, 226, 206), None, RAME, 0.9)
    s.box(-1.35, 1.35, -1.0, 1.0, -0.2, 1.35, "palazzo", (226, 230, 212), None, (170, 186, 172), 1.2)
    s.gable(-0.62, 0.62, -1.08, 1.08, 1.35, 1.62, RAME, "lamiera", (228, 232, 214))
    for i in (-1, 1):
        for j in (-1, 1):
            s.box(i * 1.1 - 0.24, i * 1.1 + 0.24, j * 0.76 - 0.24, j * 0.76 + 0.24, 1.35, 1.75, "case", (226, 230, 212), size=0.5)
            s.dome(i * 1.1, j * 0.76, 0.23, 1.75, RAME, 8, 3)
    s.round(0, 0, 0.6, 1.3, 1.95, "arcate", (228, 232, 214), 12)
    s.dome(0, 0, 0.62, 1.95, RAME, 14, 5, 0.6)
    s.round(0, 0, 0.12, 2.5, 2.72, "campanile", (214, 178, 90), 8)
    s.cone(0, 0, 0.13, 2.72, 2.95, (214, 178, 90), 8, "lamiera")


def chillon(s):
    """The lake castle: an oval of walls on the shore rock, towers with brown cones, the keep in the middle."""
    P = [(2.2 * math.cos(t) * (1 + 0.05 * math.sin(3 * t)), 0.98 * math.sin(t)) for t in np.arange(12) * math.pi / 6]
    s.walls(P, -0.6, 0.62, "castello", (228, 214, 188), 0.9)
    s.slab(P, 0.35, (190, 176, 152))
    s.merli(P, 0.6, 0.08, 0.09, (222, 208, 182))
    for a, b, r, h in ((1.9, 0.45, 0.27, 1.05), (1.0, 0.92, 0.27, 1.05), (0.1, 1.0, 0.27, 1.0), (-2.05, 0.1, 0.25, 0.95)):
        s.round(a, b, r, -0.6, h, "rocca", (230, 216, 190), 10)
        s.cone(a, b, r + 0.05, h, h + 0.55, BRUNO)
    for a, b, t, L, w, h in ((0.9, -0.35, 8, 1.7, 0.6, 0.95), (-1.05, -0.3, -10, 1.5, 0.6, 0.85), (-0.7, 0.5, 5, 1.2, 0.5, 0.8), (1.3, 0.35, 95, 0.9, 0.5, 0.85)):
        q = s.at(a, b, 0, t)
        q.walls(q.rect(-L / 2, L / 2, -w / 2, w / 2), 0, h, "castello", (240, 228, 204), 0.9)
        q.gable(-L / 2, L / 2, -w / 2, w / 2, h, h + w * 0.55, BRUNO, "tegole", (240, 228, 204), "pietra")
    torre(s, 0.1, 0.25, 0.55, 1.75, BRUNO, 0.55, "castello", (238, 224, 198))


def munot(s):
    """The round fortress over its town, with the keep and the wall down the slope."""
    s.round(0, 0, 1.5, -0.4, 0.75, "castello", SASSO, 20)
    s.round(0, 0, 1.3, 0.55, 0.62, "pietra", (178, 168, 150), 20)
    s.merli(s.ring(0, 0, 1.5, 20), 0.75, 0.09, 0.1)
    s.round(0.95, 0.75, 0.36, -0.4, 1.5, "rocca", SASSO, 12)
    s.cone(0.95, 0.75, 0.42, 1.5, 2.1, BRUNO)
    for i in range(6):
        s.box(1.4 + i * 0.55, 1.95 + i * 0.55, 0.9 + i * 0.36, 1.02 + i * 0.36, -0.4, 0.45 - i * 0.03, "pietra", SASSO)


def bellinzona(o, z_of):
    """Three castles on their rock, a wall with towers between them, the old town below."""
    P = lambda x, y, a=0.0: Mini(o, x, y, float(z_of(x, y)), a)
    g = (196, 190, 178)
    s = P(6378.6, -4107.4, 62)
    s.walls(s.rect(-1.6, 1.6, -0.75, 0.75), -0.5, 0.42, "pietra", g, 1.0)
    s.merli(s.rect(-1.6, 1.6, -0.75, 0.75), 0.42, 0.08, 0.09, g)
    s.slab(s.rect(-1.6, 1.6, -0.75, 0.75), 0.1, (124, 150, 88))
    for a, h in ((-0.35, 1.7), (0.75, 1.45)):
        s.box(a - 0.17, a + 0.17, -0.17, 0.17, 0, h, "rocca", g, size=0.4)
        s.merli(s.rect(a - 0.17, a + 0.17, -0.17, 0.17), h, 0.09, 0.08, g)
    castello(P(6383.2, -4104.4, -60), 2.7, 1.3, 0.7, ARDESIA, g, "", 1.0, (0.4, 0.0), 0.2, 1.3, True)
    castello(P(6376.4, -4111.4, 20), 1.3, 1.0, 0.6, ARDESIA, g, "", 1.0, (0, 0), 0.2, 1.2, False)
    c = [(6380.3, -4105), (6381.6, -4107), (6381.6, -4109.6), (6379.8, -4111.8), (6377, -4112.6)]
    for p, q in zip(c, c[1:]):
        L = math.dist(p, q)
        s = P((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, math.degrees(math.atan2(q[1] - p[1], q[0] - p[0])))
        s.box(-L / 2, L / 2, -0.05, 0.05, -0.5, 0.42, "pietra", g)
        s.merli(s.rect(-L / 2, L / 2, -0.05, 0.05), 0.42, 0.07, 0.09, g)
        s.box(-0.12, 0.12, -0.14, 0.14, -0.3, 0.75, "rocca", g, size=0.4)
    r = np.random.default_rng(12)
    for x, y in ((6380, -4109.2), (6380.4, -4108.2), (6379.6, -4110.2), (6380.8, -4107.2), (6375.8, -4108.6), (6376, -4109.8), (6377.2, -4110.9), (6378.4, -4110.8), (6384.8, -4106.6), (6385.8, -4107)):
        casa(P(x, y, r.uniform(40, 85)), 0.75, 0.5, r.uniform(0.35, 0.55), TEGOLE, CREMA, "case3")


def aereo(s, L=1.5, col=WHITE, tail=(200, 36, 42)):
    """An airliner on its wheels."""
    t = np.linspace(0, 1, 7)
    r = 0.075 * np.array([0.25, 0.8, 1, 1, 0.95, 0.6, 0.12]) * L / 1.5
    f = np.linspace(0, 2 * math.pi, 9)
    x = (0.5 - t) * L
    zc = 0.14 + 0.04 * np.clip(t - 0.7, 0, 1) * L
    P = np.stack([x[:, None] * np.ones(9), r[:, None] * np.cos(f), zc[:, None] + r[:, None] * np.sin(f)], -1)
    s.smooth(P, "bianco", col)
    w = L * 0.5
    for q in (-1, 1):
        for F in ([(0.12 * L, 0), (-0.1 * L, 0), (-0.22 * L, q * w), (-0.15 * L, q * w)], [(-0.38 * L, 0), (-0.48 * L, 0), (-0.52 * L, q * w * 0.36), (-0.46 * L, q * w * 0.36)]):
            for z, inv in ((0.13 if F[0][0] > 0 else 0.17, q < 0), (0.115 if F[0][0] > 0 else 0.155, q > 0)):
                A = np.array([(*p, z) for p in F], float)
                s.o.quads(s.mat, s.W(A[::-1] if inv else A)[None], s.o.cell("bianco"), (232, 234, 236))
        s.box(0.0, 0.16 * L, q * w * 0.36 - 0.03, q * w * 0.36 + 0.03, 0.05, 0.11, "bianco", (190, 194, 200))
    A = np.array([(-0.36 * L, 0, 0.17), (-0.5 * L, 0, 0.17), (-0.54 * L, 0, 0.17 + 0.2 * L), (-0.46 * L, 0, 0.17 + 0.2 * L)])
    s.o.quads(s.mat, s.W(np.stack([A, A[::-1]])), s.o.cell("croce"), WHITE)


def aeroporto(o, z_of):
    """The airport of the park: apron, terminal in T, the long pier and the parked planes."""
    A = [(6402, -4116), (6403, -4114.5), (6409, -4113.5), (6410.7, -4122.5), (6401.5, -4126.5), (6399.9, -4122)]
    z = max(float(z_of(np.array([p[0] for p in A]), np.array([p[1] for p in A])).max()), float(z_of(6405.5, -4119.5))) + 0.05
    s = Mini(o, 0, 0, z)
    piastra(s, A, 0, (206, 210, 216))
    t = Mini(o, 6405.3, -4114.6, z, 18)
    t.box(-2.9, 2.9, -0.45, 0.45, 0, 0.62, "moderno", (238, 236, 226), None, (214, 208, 196))
    t.box(-0.55, 0.55, 0.45, 2.6, 0, 0.55, "moderno", (232, 232, 230), None, (196, 198, 200))
    t.box(-1.3, 1.3, 2.3, 3.1, 0, 0.5, "vetro", WHITE, None, (190, 194, 198))
    t.round(2.2, 0.95, 0.12, 0, 1.45, "muro", (226, 226, 224), 8)
    t.round(2.2, 0.95, 0.2, 1.45, 1.68, "vetro", WHITE, 8, True, 0.26)
    t.box(-2.6, 2.6, -0.52, -0.46, 0.1, 0.3, "vetro", WHITE)
    q = Mini(o, 6404.8, -4120.9, z, 31)
    q.box(-4.4, 4.4, -0.22, 0.22, 0.08, 0.42, "moderno", (236, 236, 236), None, (178, 184, 190))
    r = np.random.default_rng(747)
    T = ((200, 36, 42), (40, 80, 150), (222, 170, 40), (30, 110, 90))
    for i, a in enumerate(np.arange(-3.7, 4.0, 1.25)):
        for side in (-1, 1):
            if (i, side) in ((0, 1), (3, -1), (5, 1)):
                continue
            aereo(q.at(a + 0.3 * side, side * 0.95, 0, -90 * side + r.uniform(-12, 12)), r.uniform(1.15, 1.6), WHITE, T[r.integers(4)])
            q.box(a - 0.05 + 0.3 * side, a + 0.05 + 0.3 * side, *sorted((side * 0.22, side * 0.45)), 0.2, 0.3, "bianco", (220, 222, 224))
    aereo(Mini(o, 6407.6, -4124, z, 165), 2.0)


SLABS = []                       # what piastra() drew: (outline, height); the lawn stays under it


def under_slabs(z_of):
    """The lawn's heights, kept below the slabs of the models, which lie level on a rolling ground."""
    slabs = [(shapely.prepared.prep(P.buffer(0.45)), P.buffer(0.45).bounds, z) for P, z in SLABS]

    def h(x, y):
        x, y = np.asarray(x, float), np.asarray(y, float)
        v = np.array(z_of(x, y), float)
        for P, (x0, y0, x1, y1), z in slabs:
            k = (x > x0) & (x < x1) & (y > y0) & (y < y1) & (v > z - 0.07)
            if k.any():
                k[k] = [P.contains(Point(a, b)) for a, b in zip(x[k], y[k])]
                v = np.where(k, z - 0.07, v)
        return v
    return h


def piastra(s, pts, z, col=(204, 204, 202), th=0.35):
    """A paved slab with its edge, in the model's frame."""
    P = Polygon(pts)
    pts = list(pts) if P.exterior.is_ccw else list(pts)[::-1]
    c = s.W([(*p, z) for p in pts])
    SLABS.append((Polygon(c[:, :2]), float(c[0, 2])))
    s.walls(pts, z - th, z, "pietra", (190, 188, 182), 1.0)
    t = shapely.constrained_delaunay_triangles(P)
    T = shapely.get_coordinates(shapely.get_parts(t)).reshape(-1, 4, 2)[:, :3]
    k = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]) < 0
    T = np.where(k[:, None, None], T[:, ::-1], T)
    s.o.tris(PATH, s.W(np.concatenate([T, np.full((*T.shape[:2], 1), z)], -1)), T / 2.3, col)


def nazioni(o, z_of):
    """The white palace with its terrace: three blocks round a long hall, colonnades, the oval lawn."""
    x, y = 6407.6, -4131.2
    z = float(z_of(x, y)) + 0.05
    s = Mini(o, x, y, z, -62)
    W, G = (246, 246, 240), (226, 228, 230)
    piastra(s, [(-4.6, -2.0), (4.8, -2.0), (5.2, 3.4), (-3.4, 3.6)], 0.0, (226, 228, 226))
    s.box(-2.6, 2.6, -0.75, 0.75, 0, 0.95, "palazzo", W, None, G, 1.1)
    s.box(-2.7, 2.7, 0.85, 1.05, 0.7, 0.8, "muro", W)
    for a in np.arange(-2.6, 2.7, 0.4):
        s.round(a, 0.95, 0.045, 0, 0.7, "bianco", W, 6, False)
    for a0, a1, b0, b1, h in ((-4.4, -2.6, -1.4, 0.9, 0.8), (2.6, 4.6, -1.5, 0.9, 0.85), (-1.7, 0.6, 1.4, 3.2, 0.7), (1.0, 2.6, 1.3, 3.0, 0.8)):
        s.box(a0, a1, b0, b1, 0, h, "palazzo", W, None, G, 1.0)
        s.box(a0 + 0.3, a1 - 0.3, b0 + 0.3, b1 - 0.3, h, h + 0.14, "muro", G, None, (120, 150, 164))
    for a in np.arange(-2.2, 2.3, 0.55):
        s.box(a - 0.17, a + 0.17, -0.1, 0.1, 0.95, 1.0, "muro", (92, 122, 78))


def wuerenlos(o, z_of):
    """The restaurant bridge over the motorway: lanes with tiny cars, the glazed bridge across them."""
    a, b = np.array([6410.8, -4139.2]), np.array([6420.0, -4146.6])
    ang = math.degrees(math.atan2(*(b - a)[::-1]))
    m = (a + b) / 2
    z = float(max(z_of(*a), z_of(*b), z_of(*m))) + 0.06
    s = Mini(o, *m, z, ang)
    L = math.dist(a, b) / 2
    n = 8
    e = np.linspace(-L, L, n + 1)
    Q = np.array([[(e[i], -1.0, 0), (e[i + 1], -1.0, 0), (e[i + 1], 1.0, 0), (e[i], 1.0, 0)] for i in range(n)])
    o.quads(ATLAS, s.W(Q), o.cell("autostrada")[[1, 2, 3, 0]], WHITE)
    s.walls(s.rect(-L, L, -1.0, 1.0), -0.5, 0, "pietra", GRIGIO, 1.5)
    r = np.random.default_rng(1)
    for _ in range(16):
        car(s.at(r.uniform(-L + 0.4, L - 0.4), r.choice([-0.78, -0.33, 0.33, 0.78]), 0.0), r)
    q = s.at(0.7, 0, 0, 88)
    q.box(-2.4, 2.4, -0.42, 0.42, 0.3, 0.72, "vetro", WHITE, None, (206, 210, 214), 0.9)
    for x in (-1.9, 1.9):
        q.box(x - 0.6, x + 0.6, -0.55, 0.55, -0.3, 0.82, "moderno", (238, 238, 236), None, (190, 194, 198))
    q.box(-0.12, 0.12, -0.3, 0.3, -0.05, 0.3, "muro", GRIGIO)


def car(s, r):
    c = [(196, 40, 40), (236, 236, 236), (50, 70, 120), (40, 42, 46), (190, 194, 198), (222, 180, 60)][r.integers(6)]
    s.box(-0.09, 0.09, -0.036, 0.036, 0.01, 0.04, "bianco", c)
    s.box(-0.045, 0.05, -0.03, 0.03, 0.04, 0.062, "vetro", (160, 170, 180), None, c)


def ponte_diga(o, z_of):
    """The causeway of Melide itself, in the park at its foot: motorway, road and railway on a row of piers."""
    a, b = np.array([6438.3, -4130.6]), np.array([6443.0, -4137.9])
    m = (a + b) / 2
    z = float(max(z_of(*a), z_of(*b), park().level(*m) + 0.35)) + 0.04
    s = Mini(o, *m, z, math.degrees(math.atan2(*(b - a)[::-1])))
    L = math.dist(a, b) / 2
    e = np.linspace(-L, L, 7)
    Q = np.array([[(e[i], -0.75, 0), (e[i + 1], -0.75, 0), (e[i + 1], 0.55, 0), (e[i], 0.55, 0)] for i in range(6)])
    o.quads(ATLAS, s.W(Q), o.cell("autostrada")[[1, 2, 3, 0]], WHITE)
    Q[:, [0, 1], 1], Q[:, [2, 3], 1] = 0.55, 0.85
    o.quads(ATLAS, s.W(Q), o.cell("binario"), WHITE)
    s.walls(s.rect(-L, L, -0.75, 0.85), -0.14, 0, "pietra", GRIGIO, 2.0)
    for x in np.arange(-L + 0.5, L, 0.9):
        s.box(x - 0.07, x + 0.07, -0.7, 0.8, -0.9, -0.1, "pietra", GRIGIO)
    r = np.random.default_rng(6815)
    for _ in range(12):
        car(s.at(r.uniform(-L, L), r.choice([-0.6, -0.25, 0.05, 0.4])), r)
    t = s.at(0.4, 0.7, 0.01)
    for i in range(3):
        t.box(i * 1.04 - 1.6, i * 1.04 - 0.6, -0.06, 0.06, 0.02, 0.16, "crema", WHITE, top_col=(118, 120, 124))


def barca(s, L=2.0, col=WHITE, deck=True, band=(40, 60, 110)):
    """A lake boat: a pointed hull, a cabin with portholes, a funnel."""
    b = L * 0.13
    H = [(-L / 2, -b * 0.7), (L * 0.2, -b), (L / 2, 0), (L * 0.2, b), (-L / 2, b * 0.7)]
    s.walls(H, -0.06, 0.12, "bianco", col, 3.0)
    s.slab(H, 0.1, (196, 170, 134))
    if deck:
        s.box(-L * 0.38, L * 0.2, -b * 0.66, b * 0.66, 0.1, 0.26, "oblo", WHITE, None, (240, 240, 238), 0.6)
        s.box(-L * 0.2, L * 0.1, -b * 0.5, b * 0.5, 0.26, 0.38, "oblo", WHITE, None, (236, 236, 232), 0.5)
        s.round(-L * 0.12, 0, 0.05, 0.38, 0.52, "bianco", (206, 60, 50), 6)
        s.box(-L * 0.49, L * 0.19, -b * 0.99, -b * 0.97, 0.07, 0.1, "bianco", band)


def chiatta(s, L=2.8, col=(70, 150, 140)):
    s.walls(s.rect(-L / 2, L / 2, -0.17, 0.17), -0.06, 0.13, "bianco", col, 3.0)
    s.slab(s.rect(-L / 2, L / 2, -0.17, 0.17), 0.13, tuple(int(c * 0.8) for c in col))
    s.box(-L * 0.46, -L * 0.34, -0.12, 0.12, 0.13, 0.3, "oblo", WHITE, size=0.4)
    s.box(-L * 0.25, L * 0.4, -0.13, 0.13, 0.13, 0.17, "lamiera", (150, 156, 150))


def porto(o, z_of):
    """The Rhine harbour in the west basin: the quay with sheds, silos, cranes and barges."""
    p = park()
    w = float(p.level(6358, -4127))
    s = Mini(o, 0, 0, w)
    piastra(s, [(6358.6, -4130), (6359.6, -4131), (6361, -4129), (6362, -4127), (6369, -4120), (6371.8, -4117.3), (6366.2, -4113), (6362, -4120), (6359, -4123.5)], 0.22, (176, 176, 174), 0.6)
    q = lambda x, y, a: Mini(o, x, y, w + 0.22, a)
    q(6369, -4115.1, -30).box(-2.9, 2.9, -0.85, 0.85, 0, 0.85, "moderno", (226, 228, 230), "lamiera", (226, 228, 232), 1.2)
    q(6364.2, -4118.3, -30).box(-0.8, 0.8, -0.42, 0.42, 0, 0.55, "case", (240, 240, 236), "lamiera", (232, 232, 230))
    q(6366, -4121.2, 50).box(-2.4, 2.4, -0.42, 0.42, 0, 0.6, "assi", (150, 156, 168), "lamiera", (126, 132, 146))
    q(6360, -4127, 88).box(-0.8, 0.8, -0.38, 0.38, 0, 0.7, "case", BIANCO, "lamiera", (236, 236, 234))
    for x, y, a in ((6362, -4121.4, 60), (6359.2, -4125.6, 80), (6367.6, -4118.4, 50)):
        c = q(x, y, a)
        for i in (-0.2, 0.2):
            for j in (-0.2, 0.2):
                c.box(i - 0.02, i + 0.02, j - 0.02, j + 0.02, 0, 0.55, "bianco", (74, 116, 150))
        c.box(-0.24, 0.24, -0.24, 0.24, 0.55, 0.6, "bianco", (74, 116, 150))
        c.box(-0.16, 0.16, -0.13, 0.13, 0.6, 0.85, "vetro", (200, 210, 220), None, (74, 116, 150))
        P = np.array([[(0.1, -0.03, 0.75), (1.2, -0.02, 1.7), (1.2, 0.02, 1.7), (0.1, 0.03, 0.75)]])
        o.quads(ATLAS, c.W(np.concatenate([P, P[:, ::-1]])), o.cell("bianco"), (74, 116, 150))
        c.box(1.19, 1.205, -0.008, 0.008, 0.5, 1.7, "bianco", (60, 60, 62))
    for x, y, r in ((6368, -4111.6, 0.34), (6369.4, -4112.2, 0.34), (6369.1, -4110.6, 0.24), (6370.2, -4111.4, 0.2)):
        Mini(o, x, y, float(z_of(x, y))).round(0, 0, r, -0.2, 0.55, "lamiera", (232, 232, 230), 12)
    for x, y, a, L, c in ((6356, -4125, 60, 2.7, (70, 150, 140)), (6361.4, -4118.6, 64, 2.6, (150, 156, 164)), (6369.6, -4119.8, 55, 3.0, (214, 206, 176)), (6362.2, -4128.8, 52, 2.8, (90, 160, 140)),
                          (6364, -4128.6, 78, 3.0, (70, 150, 140)), (6357.6, -4127, 88, 3.0, (150, 154, 160))):
        chiatta(Mini(o, x, y, w, a), L, c)
    barca(Mini(o, 6361.2, -4133.6, w, 75), 2.9)


def circo(s):
    """The big top: a striped ring wall, the tent and two masts, wagons beside it."""
    piastra(s, [(-2.0, -1.7), (1.3, -1.7), (1.3, 1.7), (-2.0, 1.7)], 0.0, (226, 212, 184))
    P = s.ring(0, 0, 1.08, 14)
    s.walls(P, 0, 0.3, "tenda", WHITE, 0.48)
    for i in range(14):
        p, q = P[i], P[(i + 1) % 14]
        a = tuple(0.42 * v for v in p), tuple(0.42 * v for v in q)
        c = (246, 246, 242) if i % 2 else (210, 48, 48)
        s._roof([[(*p, 0.3), (*q, 0.3), (*a[1], 0.66), (*a[0], 0.66)], [(*a[0], 0.66), (*a[1], 0.66), (0, 0, 1.02)]], "bianco", c)
    for a in (-0.3, 0.3):
        s.round(a, 0, 0.018, 0.5, 1.35, "bianco", (190, 60, 50), 5)
    for b in (-1.3, -0.65, 0.7, 1.3):
        s.box(-1.75, -1.25, b - 0.12, b + 0.12, 0.06, 0.32, "tenda", (250, 236, 210), None, (190, 60, 50), 0.4)


def antenna(s, r=0.5):
    """A satellite dish on its mount."""
    s.round(0, 0, 0.16, -0.5, 0.35, "muro", (236, 236, 234), 8)
    q = s.at(0, 0, 0.45)
    t = np.linspace(0.02, 1, 4)
    f = np.linspace(0, 2 * math.pi, 15)
    c, d = math.cos(0.75), math.sin(0.75)
    X, Y, Z = r * t[:, None] * np.cos(f), r * t[:, None] * np.sin(f), 0.28 * r * t[:, None] ** 2 * np.ones(15)
    P = np.stack([X * c - Z * d, Y, X * d + Z * c], -1)
    q.smooth(P, "bianco", (246, 246, 244))
    q.smooth(P[:, ::-1], "bianco", (214, 216, 216))


def funivia(o, pts, z_of, col=(206, 40, 44)):
    """A cable car up the rock: stations, a rope and two cabins."""
    P = [np.array([x, y, float(z_of(x, y)) + h]) for x, y, h in pts]
    for p, q in zip(P, P[1:]):
        o.mesh.tube(METAL, [p, q], 0.008, (40, 40, 44), k=3)
    for k in (0.35, 0.7):
        c = P[0] * (1 - k) + P[-1] * k if len(P) == 2 else P[1] * (1 - k) + P[2] * k
        Mini(o, c[0], c[1], c[2] - 0.2, 20).box(-0.1, 0.1, -0.06, 0.06, 0, 0.13, "vetro", (240, 200, 200), None, col, 0.3)
    for p in P[1:-1]:
        o.mesh.tube(METAL, [p - (0, 0, 1.0), p], 0.025, (150, 154, 158), k=5)


def boat_level(x, y, z_of):
    return float(park().level(x, y))


def models(o, z_of):
    """All the models, from the west gate round to the Matterhorn: x, y, angle on the orthophoto."""
    def at(x, y, a=0.0, dz=0.0):
        e = 0.5
        q = z_of(np.array([x, x - e, x + e, x, x]), np.array([y, y, y, y - e, y + e]))
        return Mini(o, x, y, float(np.mean(q)) + dz, a)
    # the lake front of the north west
    s = Mini(o, 6366.4, -4104.6, float(z_of(6366, -4104.4)) + 0.04, -20)                       # the port castle on its quay
    piastra(s, [(-2.4, -0.9), (2.4, -0.9), (3.2, 0.8), (2.2, 2.8), (0.2, 4.0), (-1.2, 3.6), (-0.8, 1.0)], 0.0, (204, 206, 208), 0.5)
    casa(s.at(0, -0.1), 4.2, 0.95, 0.85, (226, 188, 146), BIANCO, "case3", "hip")
    casa(s.at(1.1, 1.9, 0, 82), 3.2, 0.8, 0.75, (226, 188, 146), BIANCO, "case3", "hip")
    torre(s, -0.6, 1.7, 0.5, 1.4, BRUNO, 0.5, "castello", CREMA)
    s = at(6378.7, -4098.8, -30)
    s.box(-1.3, 1.3, -1.25, 1.25, -0.3, 0.7, "moderno", (214, 210, 200), None, (196, 190, 178))
    s.box(-0.7, 0.9, -0.7, 0.5, 0.7, 0.95, "vetro", (220, 220, 214), None, (206, 202, 192))
    castello(at(6375.4, -4101.6, 28, 0.15), 2.0, 1.1, 0.6, (222, 160, 150), (226, 216, 200), "ab")
    torre(at(6377.2, -4095.4, 10), 0, 0, 0.7, 0.6, BRUNO, 0.5, "arcate", CREMA)
    chillon(Mini(o, 6386.2, -4091.1, float(park().level(6385, -4095)) + 0.3, 80))
    chalet(at(6377.7, -4089.0, 30), 0.7, 0.5, 0.3)
    castello(at(6393.4, -4088.2, 10, 0.05), 2.4, 1.6, 0.65, BRUNO, SASSO, "abd")
    s = at(6388.5, -4100.8)                                                                       # a roman arena
    for r, h in ((1.45, 0.3), (1.2, 0.22), (0.95, 0.12)):
        s.round(0, 0, r, -0.3, h, "arcate", (222, 210, 186), 18)
    s.slab(s.ring(0, 0, 0.75, 16), 0.13, (214, 192, 148))
    s = at(6392.8, -4100.6, 5)
    casa(s, 2.6, 0.8, 0.6, (224, 128, 112), (250, 232, 214), "palazzo", "hip")
    casa(s.at(0, 0.6, 0, 90), 1.6, 0.8, 0.75, (224, 128, 112), (250, 232, 214), "palazzo", "hip")
    s = at(6391, -4110.6, -5)
    casa(s, 3.0, 0.5, 0.42, TEGOLE, (206, 170, 134), "chalet")
    for x, y, a in ((6393.4, -4105.6, 88), (6390.6, -4108.0, 92)):
        casa(at(x, y, a, 0.12), 1.9, 0.5, 0.3, BRUNO, WHITE, "assi")
    casa(at(6382.6, -4115.8, 12), 2.4, 1.2, 0.8, (196, 104, 84), (222, 172, 148), "case3", "hip")
    s = at(6386.5, -4121.4, 5)                                                                    # white hall with its tower in the pergola's court
    casa(s, 2.2, 1.0, 0.95, ARDESIA, BIANCO, "palazzo", "hip")
    torre(s, 0.7, -0.7, 0.42, 1.5, ARDESIA, 0.7, "campanile", BIANCO, True)
    torre(at(6380, -4121.5, 80), 0, 0, 0.7, 1.2, BRUNO, 0.7, "castello", CREMA, True)
    # the federal city
    s = at(6388.1, -4130.4, 86, 0.1)
    piastra(s, [(-6.8, -1.5), (6.9, -1.5), (6.9, 1.6), (1.5, 2.3), (-1.5, 2.3), (-6.8, 1.1)], 0.0, (210, 214, 218), 0.9)
    palazzo_federale(s)
    k0, k1 = (6381.3, -4136.0), (6388.0, -4136.9)                                                 # the iron bridge
    z = float(max(z_of(*k0), z_of(*k1))) + 0.12
    s = Mini(o, (k0[0] + k1[0]) / 2, (k0[1] + k1[1]) / 2, z, math.degrees(math.atan2(k1[1] - k0[1], k1[0] - k0[0])))
    s.box(-3.4, 3.4, -0.22, 0.22, -0.06, 0.02, "muro", (190, 196, 200), None, (176, 180, 184), 2)
    for q in (-0.2, 0.2):
        s.box(-3.4, 3.4, q - 0.01, q + 0.01, 0.07, 0.09, "bianco", (96, 120, 124), size=9)
        for c in (-1.7, 1.7):
            t = np.linspace(0, math.pi, 9)
            o.mesh.tube(METAL, s.W(np.c_[c - 1.6 * np.cos(t), np.full(9, q), -0.75 + 0.68 * np.sin(t)]), 0.025, (96, 120, 124), k=4)
    torre(at(6381.2, -4136.2, 0), 0.0, -0.4, 0.5, 1.6, BRUNO, 0.7, "campanile", SASSO, True)
    duomo(at(6379.3, -4129.4, 76, 0.05), 3.4, 1.4, 0.75, BRUNO, (212, 206, 190), ((-2.0, 0, 0.66, 2.3),), 1.2)
    chiesa(at(6374.3, -4127.4, 70), 1.4, 0.7, 0.5, ARDESIA)
    s = at(6368.7, -4128.2, 0, 0.03)                                                              # the lake town round its flower square
    piastra(s, [(-1.6, -1.4), (0.2, -2.6), (3.0, 1.0), (1.8, 2.6), (-0.4, 1.9)], 0.0, (222, 206, 180), 0.4)
    piastra(s, [(-0.7, -1.2), (0.3, -1.9), (2.0, 0.9), (1.3, 1.8), (-0.1, 1.2)], 0.03, (238, 206, 60), 0.05)
    borgo(s, [(-1.3, -0.9, 100, 0.8), (-1.3, 0.0, 85, 0.8), (-0.95, 0.9, 65, 0.8), (-0.3, 1.6, 35, 0.8), (0.6, 2.1, 20, 0.9), (1.5, 2.4, 12, 0.8), (-0.6, -1.8, 125, 0.8)], seed=4)
    chiesa(s.at(2.3, 1.4, 0, 60), 1.1, 0.55, 0.45)
    chalet(at(6363.7, -4133.9), 1.4, 1.0, 0.5)
    castello(at(6358.5, -4137.5, -25), 1.9, 1.7, 0.65, BRUNO, SASSO, "abcd", keep=None)
    castello(at(6372.1, -4142.1, -15, 0.1), 3.2, 1.6, 0.75, BRUNO, BIANCO, "acd", kh=1.7, keep=(0.3, -0.2))
    castello(at(6372, -4136.3, 8), 1.2, 0.9, 0.4, ARDESIA, GRIGIO, "", keep=None, court=False)
    casa(at(6375, -4140.6, -6), 2.2, 0.45, 0.35, (204, 96, 80), (226, 190, 160), "case")
    s = at(6385.3, -4140.6, 62)
    piastra(s, [(-1.7, -0.8), (1.6, -0.8), (1.6, 0.9), (-1.7, 0.9)], 0.02, (226, 222, 212), 0.3)
    torre(s, -0.2, 0, 0.62, 1.55, TEGOLE, 0.9, "campanile", CREMA, True)                          # the clock tower
    casa(s.at(0.65, 0), 1.0, 0.62, 0.7, TEGOLE, CREMA, "case3")
    s = at(6391.2, -4143.4, -55, 0.05)
    castello(s, 2.8, 1.5, 0.75, TEGOLE, (222, 206, 180), "bd", kh=1.6)
    s = Mini(o, 6376, -4146.1, float(z_of(6376, -4146)) + 0.09, -14)                               # the station of the yard
    piastra(s, [(-2.6, -0.8), (3.2, -0.7), (3.0, 0.7), (-2.6, 0.9)], 0.0, (208, 208, 206), 0.2)
    casa(s, 1.7, 0.6, 0.55, BRUNO, CREMA, "case")
    s.box(-2.3, 2.3, -0.7, -0.35, 0.36, 0.4, "lamiera", (150, 150, 152))
    at(6378.8, -4150.6, -18).box(-0.6, 0.6, -0.45, 0.45, -0.2, 0.4, "case", GRIGIO, "lamiera", (170, 172, 176))
    antenna(Mini(o, 6384.3, -4146.9, float(park().level(6384.3, -4146.9)), 120), 0.42)
    antenna(Mini(o, 6385.9, -4151.4, float(park().level(6385.9, -4151.4)), 100), 0.55)
    borgo(at(6390.8, -4154.8, 76), [(-1.1, 0, 0, 1.0), (-0.1, 0, 0, 1.0), (0.95, 0.05, 0, 1.1)], seed=9)
    casa(at(6392.6, -4161.6, 12), 2.0, 1.2, 0.5, BRUNO, BIANCO, "chalet", pitch=0.9)
    # north: castles between the creeks
    castello(at(6399, -4083.4, -50, 0.12), 3.4, 1.6, 0.8, BRUNO, SASSO, "abd", kh=1.7)
    for x, y, a in ((6403.9, -4079, 20), (6405.6, -4079.7, -15), (6407.4, -4079.9, 10), (6408.8, -4078.9, 40)):
        casa(at(x, y, a), 0.95, 0.65, 0.42, ARDESIA, (206, 180, 150), "chalet", pitch=0.9)
    s = at(6412.7, -4080.6, 62, 0.05)
    piastra(s, [(-1.6, -1.1), (1.6, -1.1), (1.4, 1.1), (-1.4, 1.2)], 0.0, (206, 208, 210), 0.3)
    casa(s, 1.5, 1.0, 0.6, ARDESIA, GRIGIO, "palazzo", "hip")
    torre(at(6409.8, -4082.9, 20), 0, 0, 0.55, 1.1, BRUNO, 0.5, "castello", (206, 190, 180))
    castello(at(6411.5, -4088.1, -35), 1.4, 1.2, 0.6, BRUNO, SASSO, "ac", keep=None)
    torre(at(6417.3, -4086.9, 15), 0, 0, 0.8, 1.1, TEGOLE, 0.55, "castello", BIANCO)
    casa(at(6418.2, -4089.4, -12), 1.8, 1.1, 0.75, BRUNO, BIANCO, "case3", "hip")
    s = at(6420.2, -4090.6, 65)
    casa(s, 2.6, 0.7, 0.6, BRUNO, BIANCO, "arcate", pitch=0.95)
    torre(s, 1.6, 0, 0.45, 1.5, BRUNO, 0.8, "campanile", BIANCO, True)
    casa(at(6418, -4092.8, 82), 2.0, 0.8, 0.6, TEGOLE, BIANCO, "case3")
    casa(at(6418.4, -4094.3, 60), 1.0, 0.7, 0.5, TEGOLE, CREMA, "case")
    chalet(at(6424.1, -4096.7, -72), 1.1, 0.75, 0.5)
    chalet(at(6425.2, -4099.2, -15), 1.1, 0.8, 0.5)
    s = at(6428.7, -4090.3, -65)
    casa(s, 2.4, 0.75, 0.6, BRUNO, BIANCO, "arcate", pitch=1.0)
    torre(s, -1.5, 0, 0.42, 1.5, BRUNO, 0.9, "campanile", BIANCO, True)
    casa(at(6430.2, -4092.9, -30), 0.95, 0.9, 0.5, ARDESIA, GRIGIO, "case", "hip")
    casa(at(6423.7, -4084.4, -20), 1.0, 0.8, 0.4, GRIGIO, GRIGIO, "moderno", "flat")
    munot(at(6406, -4095.8, 5, 0.12))
    s = at(6399.8, -4099.2, -65, 0.06)
    piastra(s, [(-1.9, -1.0), (2.0, -1.0), (1.8, 1.1), (-2.0, 1.1)], 0.0, (232, 226, 214), 0.3)
    borgo(s, [(-1.3, 0.3, 0, 1.1), (-0.2, 0.4, 5, 1.0), (0.9, 0.35, -4, 1.1), (-0.8, -0.5, 90, 0.8), (0.4, -0.55, 0, 0.9)], seed=2)
    castello(at(6407.6, -4101.4, 30, 0.08), 3.2, 1.9, 0.7, BRUNO, (226, 210, 180), "bc", kh=1.5, keep=(0.9, 0.3))
    z = float(park().level(6400, -4107.6))
    castello(Mini(o, 6400.9, -4107.4, z + 0.12, 5), 2.2, 1.4, 0.65, (206, 138, 118), (236, 214, 190), "abcd", kh=1.4, r=0.22)
    s = Mini(o, 6398.4, -4107.9, z + 0.05)
    s.round(0, 0, 0.62, -0.3, 0.4, "rocca", (224, 206, 184), 12)
    s.cone(0, 0, 0.7, 0.4, 0.8, (206, 138, 118), 12)
    s = at(6414, -4106.3, -40, 0.1)
    s.box(-1.3, 1.3, -0.3, 0.3, -0.3, 0.25, "pietra", GRIGIO)
    torre(s, -0.8, 0, 0.5, 0.95, ARDESIA, 0.45, "castello", GRIGIO)
    torre(s, 0.8, 0, 0.5, 0.95, ARDESIA, 0.45, "castello", GRIGIO)
    # the station on the main line
    a, b = (6415.6, -4097.0), (6423.2, -4106.6)
    s = Mini(o, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2, float(max(z_of(*a), z_of(*b), z_of(6419.4, -4101.8))) + 0.06, math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])))
    piastra(s, [(-6.1, -1.15), (6.1, -1.15), (6.1, 0.75), (-6.1, 0.75)], 0.0, (204, 206, 210), 0.3)
    casa(s.at(-2.6, -0.45), 3.6, 0.8, 0.6, (168, 126, 108), CREMA, "arcate", "hip")
    s.box(1.2, 5.2, -0.6, 0.2, 0.4, 0.44, "lamiera", (164, 124, 108))
    for x in np.arange(1.4, 5.2, 0.6):
        s.box(x - 0.02, x + 0.02, -0.22, -0.18, 0, 0.4, "bianco", (120, 124, 128))
    # the stepped fortress on its ridge
    e = [(6394.9, -4119.2), (6395.9, -4117.2), (6397, -4115.4), (6398.2, -4113.8), (6399.4, -4112.3)]
    for i, (p, q) in enumerate(zip(e, e[1:])):
        s = at((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, math.degrees(math.atan2(q[1] - p[1], q[0] - p[0])))
        L = math.dist(p, q) + 0.1
        s.walls(s.rect(-L / 2, L / 2, -0.42, 0.42), -0.8, 0.62, "castello", (212, 176, 146), 1.0)
        s.gable(-L / 2, L / 2, -0.42, 0.42, 0.62, 0.95, (188, 104, 84), "tegole", (212, 176, 146), "pietra")
        torre(s, L / 2, 0.1, 0.42, 1.25 + 0.1 * (i % 2), (188, 104, 84), 0.4, "castello", (216, 182, 152))
    aeroporto(o, z_of)
    for L in ([(6412.9, -4115.8), (6413.6, -4119.5), (6414.4, -4123), (6414.6, -4128.4)], [(6411.0, -4117), (6411.7, -4121), (6412, -4124), (6412.6, -4127.3), (6414.4, -4128.6)],
              [(6411.2, -4118.2), (6413.4, -4118.4)], [(6411.7, -4122), (6414.2, -4122.4)]):              # the motorway interchange
        strada(o, L, z_of)
    r = np.random.default_rng(2)
    for x, y in ((6413.2, -4117.4), (6413.9, -4120.6), (6414.5, -4125), (6411.5, -4120), (6412.2, -4125.4), (6414.4, -4127)):
        car(at(x, y, 80, 0.07), r)
    for i in range(4):
        at(6413.75 + i * 0.06, -4122.6 - i * 0.45, 0, 0.05).box(-0.4, 0.4, -0.1, 0.1, 0.02, 0.2, "bianco", (206, 58, 46))
    casa(at(6412.9, -4120.2, 85), 1.2, 0.6, 0.4, BRUNO, BIANCO, "case")
    s = at(6417.2, -4122.1, -28, 0.04)
    piastra(s, [(-1.8, -1.3), (1.9, -1.3), (1.9, 1.4), (-1.8, 1.4)], 0.0, (232, 232, 230), 0.3)
    s.box(-1.4, 0.2, -0.9, 0.9, 0, 0.6, "moderno", BIANCO, None, (240, 240, 238))
    s.box(0.2, 1.4, -0.4, 1.0, 0, 0.85, "vetro", (240, 244, 246), None, (240, 240, 238))
    s = at(6420.9, -4114.4, 30, 0.04)
    piastra(s, [(-1.5, -1.3), (1.6, -1.2), (1.5, 1.3), (-1.5, 1.2)], 0.0, (232, 230, 224), 0.3)
    casa(s, 2.0, 1.2, 0.9, BRUNO, BIANCO, "palazzo", "hip", 0.8)
    s = at(6424.3, -4120.3, -35)
    castello(s, 1.7, 1.2, 0.5, BRUNO, BIANCO, "ac", keep=(0.2, 0.0), kh=1.0, r=0.16)
    nazioni(o, z_of)
    castello(at(6418.5, -4128.2, 20, 0.15), 2.2, 1.7, 0.75, ARDESIA, (184, 178, 168), "ac", kh=1.5)
    wuerenlos(o, z_of)
    chalet(at(6423.2, -4143.2, 40), 0.9, 0.7, 0.4)
    s = at(6428.3, -4143.8, 76, 0.05)                                                              # the abbey castle on the green hill
    casa(s, 2.6, 0.8, 0.8, ARDESIA, (222, 216, 204), "castello")
    casa(s.at(-0.9, 0.6, 0, 90), 1.2, 0.7, 0.7, ARDESIA, (222, 216, 204), "castello")
    torre(s, 0.9, 0.55, 0.5, 1.5, ARDESIA, 0.7, "castello", (222, 216, 204))
    # the south
    casa(at(6421.7, -4155.6, -30), 1.4, 1.1, 0.6, (236, 234, 230), BIANCO, "palazzo", "flat")
    casa(at(6418, -4153.3, 20), 1.0, 0.7, 0.45, ARDESIA, (190, 170, 150), "chalet")
    at(6414, -4150.4, -35).box(-0.65, 0.65, -0.45, 0.45, -0.2, 0.45, "vetro", WHITE, None, (238, 238, 238))
    castello(at(6410.2, -4153.8, -40, 0.08), 2.3, 1.7, 0.7, TEGOLE, (226, 206, 176), "abcd", kh=1.5)
    casa(at(6401.4, -4155.5, 62), 2.2, 0.95, 0.55, (92, 92, 96), BIANCO, "case3")
    for x, y, a, c in ((6407.5, -4160.2, 5, TEGOLE), (6406.1, -4158.6, 60, ARDESIA), (6405.4, -4159.8, -20, BRUNO)):
        casa(at(x, y, a), 1.15, 0.8, 0.5, c, CREMA, "case3")
    chiesa(at(6412.5, -4158.1, -30), 1.4, 0.8, 0.5, ARDESIA)
    borgo(at(6413.6, -4160.3, -8), [(-1.6, 0.1, 10, 0.8), (-0.6, -0.1, -15, 0.8), (0.4, 0.1, 5, 0.8), (2.6, 1.2, 40, 0.8)], (TEGOLE, (214, 96, 74)), seed=6)
    s = at(6421.3, -4160.3, 2, 0.03)                                                               # the white church on its square
    piastra(s, [(-2.3, -1.5), (2.3, -1.4), (2.3, 1.5), (-2.3, 1.4)], 0.0, (238, 236, 230), 0.3)
    casa(s, 2.4, 0.9, 0.8, ARDESIA, BIANCO, "arcate", pitch=0.8)
    for q in (-0.35, 0.35):
        torre(s, -1.3, q, 0.36, 1.3, ARDESIA, 0.5, "campanile", BIANCO, q < 0)
    s.dome(0.8, 0, 0.42, 1.05, RAME, 10, 4)
    chiesa(at(6429.4, -4157.9, 5), 1.6, 0.8, 0.55, ARDESIA)
    casa(at(6429.5, -4162.2, 85), 1.7, 1.4, 0.65, (206, 150, 126), (226, 180, 150), "case3", "flat")
    casa(at(6432, -4165.7, -4), 3.0, 2.2, 0.75, BRUNO, CREMA, "chalet", pitch=0.6, over=0.2)
    s = at(6431.4, -4151.5, -2)
    s.box(-1.5, 1.5, -1.3, 1.3, -0.2, 0.5, "moderno", GRIGIO, None, (206, 200, 192))
    t = np.linspace(0, math.pi, 7)
    A = np.c_[1.3 * np.cos(t), 0.5 + 0.38 * np.sin(t)]
    o.quads(ATLAS, s.W(np.array([[(-1.5, *A[i + 1]), (-1.5, *A[i]), (1.5, *A[i]), (1.5, *A[i + 1])] for i in range(6)])), o.cell("lamiera"), (214, 200, 188))
    for a, q in ((-1.5, 1), (1.5, -1)):
        o.tris(ATLAS, s.W(np.array([[(a, *A[0]), (a, *A[i]), (a, *A[i + 1])][::-q] for i in range(1, 6)])), None, (226, 224, 220))
    at(6432.8, -4154, 5).box(-1.0, 1.0, -1.2, 1.2, -0.2, 0.55, "vetro", (240, 240, 240), "lamiera", (240, 240, 238))
    s = at(6426.5, -4166.1, -60)
    casa(s, 3.6, 0.9, 0.7, BRUNO, BIANCO, "case3")
    torre(s, 2.0, 0, 0.5, 1.4, BRUNO, 0.7, "campanile", BIANCO, True)
    s = at(6396.3, -4137, 86, 0.06)                                                                # the big cathedral on its terrace
    piastra(s, [(-3.3, -1.7), (3.3, -1.7), (3.3, 1.7), (-3.3, 1.7)], 0.0, (214, 206, 190), 0.4)
    duomo(s.at(0.8, 0, 0), 3.4, 1.7, 0.85, (150, 168, 154), (226, 210, 182), ((-1.95, -0.45, 0.6, 1.9), (-1.95, 0.45, 0.6, 1.65)), 1.1)
    borgo(s, [(-2.7, -1.0, 0, 0.9), (-2.7, 1.0, 0, 0.9), (-2.6, 0.0, 90, 0.8)], seed=8)
    casa(at(6395.9, -4132.5, 75), 1.1, 0.95, 0.5, (222, 120, 70), CREMA, "case")
    s = at(6395.3, -4125.1, 80)
    casa(s, 1.1, 0.7, 0.45, BRUNO, SASSO, "chalet")
    s = at(6393.1, -4140.5, -58, 0.03)
    piastra(s, [(-2.1, -0.85), (2.1, -0.85), (2.1, 0.85), (-2.1, 0.85)], 0.0, (232, 230, 224), 0.3)
    chiesa(s.at(0.1, 0), 1.7, 0.8, 0.65, BRUNO, CREMA, 1.4)
    castello(at(6399.2, -4145.8, 86, 0.06), 2.9, 2.2, 0.8, BRUNO, (222, 204, 172), "abcd", kh=1.7, r=0.27)
    casa(at(6395.8, -4158, 20), 1.4, 0.9, 0.6, ARDESIA, BIANCO, "case3")
    casa(at(6398.2, -4163.1, 85), 1.1, 0.7, 0.45, ARDESIA, GRIGIO, "case")
    chalet(at(6401.4, -4164, 20), 1.1, 0.8, 0.4)
    casa(at(6411, -4166.8, -5), 2.1, 0.9, 0.45, ARDESIA, (200, 176, 146), "chalet", pitch=0.9)
    chalet(at(6414.4, -4167.4, 60), 1.0, 0.8, 0.45)
    casa(at(6417.6, -4168.2, 25), 1.6, 0.9, 0.5, BRUNO, (214, 180, 140), "chalet")
    chalet(at(6422.7, -4167, 40), 1.3, 0.85, 0.45)
    # the east: lake, causeway, circus, the railway loops under the rocks
    chiesa(at(6434, -4131, 72), 1.4, 1.0, 0.7, BRUNO, BIANCO, 1.6, 0.3)
    casa(at(6428.7, -4128, 74), 1.8, 0.5, 0.45, ARDESIA, BIANCO, "case")
    casa(at(6438.7, -4125.7, -25), 2.0, 1.1, 0.75, TEGOLE, BIANCO, "palazzo", "hip")
    castello(at(6441.6, -4129.5, 30, 0.05), 2.4, 1.6, 0.7, TEGOLE, (226, 210, 184), "bcd", kh=1.5)
    castello(at(6444.4, -4135, 35, 0.05), 2.2, 1.4, 0.6, BRUNO, BIANCO, "ac", kh=1.3)
    ponte_diga(o, z_of)
    barca(Mini(o, 6437.5, -4142.3, boat_level(6437.5, -4142.3, z_of), 70), 1.9)
    barca(Mini(o, 6438.6, -4142.4, boat_level(6438.6, -4142.4, z_of), 95), 2.1)
    for x, y, a, L in ((6368.6, -4091.4, 20, 1.8), (6383.2, -4089.8, 30, 1.9), (6383.4, -4092, 80, 2.0), (6381.6, -4092.8, 60, 1.8), (6371, -4096.6, 30, 2.1)):
        barca(Mini(o, x, y, boat_level(x, y, z_of), a), L)
    s = at(6440.6, -4147, -58, 0.03)
    piastra(s, [(-2.4, -0.8), (2.4, -0.8), (2.4, 0.8), (-2.4, 0.8)], 0.0, (206, 206, 204), 0.5)
    casa(s, 3.4, 0.8, 0.65, BRUNO, BIANCO, "case3", "hip")
    casa(at(6448.3, -4137.1, 10), 1.1, 0.8, 0.5, (92, 92, 96), BIANCO, "moderno", "flat")
    casa(at(6451.7, -4139.2, 15), 1.9, 0.5, 0.35, BRUNO, WHITE, "assi")
    chalet(at(6449.1, -4141, 60), 1.5, 1.2, 0.6)
    s = at(6448, -4144.5, 8)
    s.round(0, 0, 0.45, -0.2, 0.5, "vetro", WHITE, 12, True, 0.6)
    s.box(-0.7, 0.7, -0.2, 0.2, -0.2, 0.3, "moderno", BIANCO)
    castello(at(6448.4, -4147, 85), 1.7, 1.1, 0.5, ARDESIA, GRIGIO, "", keep=(0.3, 0), kh=1.1)
    casa(at(6454.4, -4135.5, 8), 1.4, 0.7, 0.45, TEGOLE, CREMA, "case3")
    s = at(6454.8, -4138.3)
    s.round(0, 0, 1.3, -0.3, 0.06, "pietra", (226, 224, 216), 14)
    torre(s, 0, 0.2, 0.45, 1.1, BRUNO, 0.7, "campanile", CREMA, True)
    circo(at(6456.1, -4143.6, 0, 0.05))
    casa(at(6464.4, -4141.2, 86), 2.4, 0.95, 0.6, (104, 92, 88), (190, 150, 112), "chalet", pitch=0.8)
    s = at(6463, -4148.5, 70)
    casa(s, 2.4, 1.1, 0.7, (190, 210, 220), (236, 238, 240), "moderno")
    casa(at(6462, -4150.8, 60), 1.2, 0.6, 0.4, (240, 240, 238), BIANCO, "case", "flat")
    casa(at(6459, -4157.1, -20), 1.5, 1.3, 0.55, (150, 150, 152), GRIGIO, "moderno", "flat")
    casa(at(6437.8, -4161.5, -5), 1.9, 1.5, 0.7, (206, 128, 100), (232, 206, 180), "case3", "hip")
    casa(at(6435.2, -4161.3, -5), 1.4, 1.4, 0.55, (130, 146, 126), CREMA, "case", "hip")
    for x, y, a in ((6438.6, -4154.4, 40), (6439.9, -4155.8, -30), (6437.6, -4149.9, 10), (6439.8, -4151.4, 50), (6456.2, -4161.9, 0), (6457, -4162, 70), (6458.4, -4162.9, 20), (6459.6, -4163, -20),
                    (6447.8, -4117, 30), (6448.8, -4115.8, 60), (6450.2, -4118.7, 80), (6462.7, -4133.2, 30), (6454.8, -4155.4, -40), (6432, -4099, 10), (6431, -4102.3, 70), (6432.4, -4105.8, 5),
                    (6434.2, -4109.4, 30), (6436.2, -4112.6, 40), (6437.8, -4112, 70), (6463.6, -4129.8, 25), (6455.6, -4149.2, 0)):
        chalet(at(x, y, a), 0.85, 0.65, 0.34, BRUNO if int(x * 10) % 2 else ARDESIA)
    at(6437.8, -4152.3, 3).box(-0.65, 0.65, -0.65, 0.65, -0.2, 0.42, "vetro", WHITE, None, (200, 210, 216))
    s = at(6453.1, -4099.6, 40)
    casa(s, 2.0, 1.1, 0.55, (244, 244, 242), BIANCO, "vetro", pitch=0.3)
    casa(at(6436.7, -4092.7, -42), 1.5, 0.9, 0.5, (200, 202, 206), (190, 150, 116), "chalet")
    s = at(6439.6, -4094.5, -40, 0.12)                                                            # the flower bed with the cross
    F = np.array([(-0.95, -0.95, 0), (0.95, -0.95, 0), (0.95, 0.95, 0), (-0.95, 0.95, 0)])
    o.quads(ATLAS, s.W(F)[None], o.cell("croce"), WHITE)
    s.walls([tuple(p[:2]) for p in F], -0.3, 0, "muro", (196, 60, 54), 1.0)
    s = at(6461.5, -4102.4, 20)
    s.round(0, 0, 0.62, -0.2, 0.42, "assi", (190, 160, 130), 5)
    s.cone(0, 0, 0.8, 0.42, 0.8, ARDESIA, 5)
    casa(at(6456.4, -4106.6, 0), 1.6, 1.2, 0.6, (176, 180, 190), GRIGIO, "case3", "flat")
    casa(at(6456.5, -4113.4, 5, 0.1), 1.5, 1.1, 0.6, (176, 180, 190), BIANCO, "case3", "hip")
    casa(at(6466.3, -4114.3, -55), 2.0, 0.8, 0.5, ARDESIA, BIANCO, "case3")
    casa(at(6466.9, -4116.8, 0), 1.0, 0.6, 0.45, (206, 80, 66), CREMA, "case")
    s = at(6468.4, -4120.6, -65)
    casa(s, 3.8, 0.9, 0.55, (150, 154, 164), GRIGIO, "arcate", "hip")
    casa(at(6446.5, -4113.2, -55), 1.5, 0.8, 0.45, ARDESIA, CREMA, "case")
    casa(at(6445, -4115, -30), 0.85, 0.75, 0.4, (206, 200, 190), BIANCO, "case", "hip")
    funivia(o, [(6455.2, -4155.6, 0.45), (6453, -4155, 1.2), (6450.6, -4154.8, 0.35)], z_of)
    funivia(o, [(6463.6, -4129.6, 0.45), (6461.6, -4128, 1.0), (6458.4, -4125.4, 0.3)], z_of, (50, 80, 150))
    porto(o, z_of)
    bellinzona(o, z_of)


def strada(o, L, z_of, w=0.32):
    """A narrow miniature road."""
    c = along(np.array(L), 0.7)
    t = np.gradient(c, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    n = np.stack([-t[:, 1], t[:, 0]], 1) * w
    z = z_of(c[:, 0], c[:, 1]) + 0.05
    A, B = np.c_[c + n, z], np.c_[c - n, z]
    o.quads(ATLAS, np.stack([B[:-1], B[1:], A[1:], A[:-1]], 1), o.cell("autostrada")[[1, 2, 3, 0]], (240, 240, 244))


# ------------------------------------------------------------------ plants, pergolas, fences
FLOWERS = [((6414, -4159.8), 0.5), ((6433.4, -4127.6), 0.6), ((6392.4, -4131.4), 0.5), ((6367, -4132.8), 0.4), ((6388.4, -4140.9), 0.5), ((6393.4, -4111.4), 0.8), ((6364, -4107.1), 0.6), ((6400.8, -4079.4), 0.5),
           ((6406.2, -4083.2), 0.5), ((6447.9, -4096.4), 0.6), ((6450.6, -4097.8), 0.6), ((6423.9, -4124.4), 0.5), ((6465, -4111), 0.5), ((6434.3, -4166.8), 0.5), ((6458.7, -4139.5), 0.6), ((6455, -4139.8), 0.5),
           ((6412, -4164.2), 0.6), ((6413, -4164.1), 0.6), ((6426.5, -4137.8), 0.5), ((6384.6, -4124.6), 0.4), ((6378.6, -4147.2), 0.5), ((6439, -4150.4), 0.6), ((6441.8, -4150.6), 0.7), ((6386.2, -4114.9), 0.8)]
TOPIARY = [(6356, -4134.3, 0.85), (6353.9, -4138.2, 1.0), (6353.7, -4139.8, 0.9), (6374.2, -4104.6, 1.0), (6374, -4106.6, 1.0), (6362.4, -4105.7, 1.1), (6386.4, -4081.3, 0.8), (6393.6, -4083.8, 1.1), (6394, -4079.8, 1.0),
           (6391.3, -4095.5, 1.0), (6393.4, -4094.2, 0.8), (6413.6, -4095.6, 1.2), (6413.2, -4098.2, 0.8), (6418, -4081.8, 0.8), (6420, -4082.6, 0.6), (6424, -4091.4, 1.0), (6426.4, -4085.6, 0.8), (6430.6, -4087, 0.6), (6431.8, -4087.6, 0.8),
           (6436, -4089.9, 0.9), (6441.6, -4092.5, 1.2), (6446.3, -4094.8, 0.9), (6444.4, -4093.8, 0.6), (6447.2, -4098.4, 0.9), (6431.6, -4132.4, 1.5), (6431.4, -4129.4, 0.9), (6431.6, -4125.4, 1.0), (6426.2, -4127.4, 0.9),
           (6420.9, -4131.4, 0.8), (6421.6, -4130.2, 0.7), (6419.7, -4107.2, 1.0), (6421.4, -4109.7, 1.0), (6404, -4152.8, 1.5), (6406.8, -4151.3, 1.3), (6403.4, -4155.3, 1.0), (6405.7, -4157.5, 0.9), (6405, -4160, 0.8),
           (6409.4, -4160.6, 0.8), (6409.3, -4151.4, 0.8), (6405.4, -4146.6, 0.7), (6410.8, -4142.2, 0.9), (6409.2, -4145.8, 0.9), (6414.8, -4141.6, 0.9), (6398.6, -4143.6, 0.8), (6397.8, -4151.3, 0.7), (6394.6, -4149.2, 0.8),
           (6394.4, -4151, 0.7), (6391, -4145.8, 0.6), (6380, -4144.8, 0.6), (6376.4, -4143.7, 0.6), (6380.3, -4146.8, 0.8), (6381.6, -4146, 0.6), (6382.5, -4150.7, 0.8), (6381.7, -4152.4, 0.7), (6432.2, -4162.2, 0.9),
           (6431.8, -4160, 0.7), (6429, -4124.8, 0.5), (6436.2, -4137.1, 1.3), (6437.3, -4127.3, 0.8), (6447.4, -4156.4, 1.1), (6452.4, -4156.6, 1.1), (6451, -4160.4, 0.8), (6452.4, -4159.5, 0.7), (6460.6, -4152.4, 0.9),
           (6459, -4154.5, 0.6), (6460.8, -4154.8, 0.6), (6462.6, -4155, 1.0), (6469.8, -4128.4, 0.9), (6467.6, -4134.8, 0.6), (6462.8, -4138.6, 0.7), (6458, -4131.2, 0.8), (6463.5, -4130.8, 0.6), (6377.6, -4122.8, 0.7), (6378.4, -4126.4, 0.7),
           (6381.2, -4126.4, 0.6), (6377.3, -4132.6, 0.6), (6374, -4132.7, 0.6), (6392, -4119, 0.9), (6400.8, -4111, 0.8), (6407, -4108, 0.9), (6408.6, -4107.8, 0.8), (6403.6, -4108.4, 0.9), (6394, -4108.8, 0.9), (6396.4, -4112.2, 0.7)]
FCOL = [(236, 200, 50), (214, 60, 60), (222, 130, 180), (240, 236, 230), (232, 150, 50), (150, 90, 170)]


def plants(o, z_of, busy):
    """The clipped bushes of the orthophoto, flower beds, and dwarf firs and shrubs where there is room."""
    rng = np.random.default_rng(1959)
    p = park()
    keep = shapely.union_all([p.paths, p.water, p.mount, p.pools, *[LineString(P).buffer(0.35) for P, _ in p.tracks], busy]).buffer(0.12)
    shapely.prepare(keep)
    walk = shapely.union_all([p.paths, p.water, p.pools]).buffer(0.15)
    shapely.prepare(walk)
    for x, y, r in TOPIARY:
        bush(o, x, y, float(z_of(x, y)), r * 0.62, r * 0.95, ((74, 108, 52), (58, 88, 48), (112, 130, 56))[rng.integers(3)], rng, 10, 6)
    for (x, y), r in FLOWERS:
        c = FCOL[rng.integers(len(FCOL))]
        for _ in range(int(9 * r)):
            a, b = rng.normal(0, r * 0.5, 2)
            if not shapely.contains_xy(walk, x + a, y + b):
                bush(o, x + a, y + b, float(z_of(x + a, y + b)), 0.17, 0.24, c, rng, 6, 4)
    x0, y0, x1, y1 = p.fence.bounds
    n = 0
    while n < 330:
        x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
        if not p.fence.buffer(-1.2).contains(Point(x, y)) or shapely.contains_xy(keep, x, y):
            continue
        n += 1
        z = float(z_of(x, y))
        if n % 3:
            conifer(o, x, y, z, rng.uniform(0.3, 0.75), rng)
        else:
            bush(o, x, y, z, rng.uniform(0.12, 0.25), rng.uniform(0.2, 0.4), (84, 116, 58), rng, 6, 4)
    for q in ([(6386.3, -4157.2), (6386.6, -4160.6), (6389.8, -4160.6), (6390.2, -4157)],):
        hedge(o, q, z_of, 1.3, 0.9, rng)


def hedge(o, pts, z_of, h, w, rng, col=(66, 98, 46)):
    """A clipped hedge: a lumpy box along the line."""
    c = along(np.array(pts), 0.8)
    t = np.gradient(c, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    n = np.stack([-t[:, 1], t[:, 0]], 1)
    z = z_of(c[:, 0], c[:, 1])
    prof = [(-0.5, -0.3), (-0.53, 0.35), (-0.46, 0.8), (-0.3, 1.0), (0.3, 1.0), (0.46, 0.8), (0.53, 0.35), (0.5, -0.3)]
    R = []
    for a, b in prof:
        k = 1 + 0.09 * rng.standard_normal(len(c))
        R.append(np.c_[c + n * (a * w * k)[:, None], z + b * h * (1 + 0.025 * rng.standard_normal(len(c)))])
    R = np.stack(R)                                                     # (profile, along, 3), the profile clockwise seen from behind
    Q = np.stack([R[:-1, :-1], R[1:, :-1], R[1:, 1:], R[:-1, 1:]], 2)
    s = (0.8 + 0.4 * rng.random(Q.shape[:2] + (1,))) * np.array(col)
    s = s * np.array([0.72, 0.9, 1.05, 1.15, 1.05, 0.9, 0.72])[:, None, None]
    Q = Q.reshape(-1, 4, 3)
    if np.cross(Q[3 * (len(c) - 1)][1] - Q[3 * (len(c) - 1)][0], Q[3 * (len(c) - 1)][2] - Q[3 * (len(c) - 1)][0])[2] < 0:
        Q = Q[:, ::-1]
    uv = np.array([(0, 0), (0.7, 0), (0.7, 0.7), (0, 0.7)])
    T = Q[:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3, 3)
    o.tris(LEAF, T, np.broadcast_to(uv[[0, 1, 2, 0, 2, 3]], (len(Q), 6, 2)).reshape(-1, 3, 2), np.clip(np.repeat(s.reshape(-1, 3), 2, 0)[:, None], 0, 255))
    for e, k in ((R[:, 0], 1), (R[:, -1], -1)):
        m = e.mean(0)
        for a, b in zip(e, np.roll(e, -1, 0)):
            o.tris(LEAF, [[m, a, b][::k]], [[(0, 0), (1, 0), (1, 1)]], tuple(0.8 * v for v in col))


def pergolas(o, z_of):
    """The glazed timber pergolas over the paths, green with creepers."""
    rng = np.random.default_rng(5)
    for q in PERGOLAS:
        P = Polygon(q)
        if not P.exterior.is_ccw:
            q = q[::-1]
            P = Polygon(q)
        c = np.array(q, float)
        base = float(np.median(z_of(c[:, 0], c[:, 1])))
        d = c[1] - c[0]
        d /= np.linalg.norm(d)
        nrm = np.array([-d[1], d[0]])
        h = lambda x, y: base + 2.42 + 0.1 * np.sin((np.c_[np.ravel(x), np.ravel(y)] @ nrm).reshape(np.shape(x)) * 0.7)
        T = cut_grid(P, 1.0, (*np.floor(P.bounds[:2]), *np.ceil(P.bounds[2:])))
        X, N = lift(T, h)
        o.tris(PERG, X, np.stack([T @ d / 1.3, T @ nrm / 1.3], -1), WHITE, N)
        o.tris(PLAIN, (X - [0, 0, 0.03])[:, ::-1], None, (96, 140, 148), -N)
        for a, b in zip(c, np.roll(c, -1, 0)):
            L = math.dist(a, b)
            s = Mini(o, *((a + b) / 2), 0, math.degrees(math.atan2(*(b - a)[::-1])))
            s.box(-L / 2, L / 2, 0.0, 0.12, base + 2.18, base + 2.4, "assi", WOOD, size=2.0)
            for t in np.linspace(0.02, 1, max(2, int(L / 2.6) + 1))[:-1]:
                x, y = a + (b - a) * t
                m = Mini(o, x, y, float(z_of(x, y)), s_angle(a, b))
                m.box(-0.07, 0.07, 0.02, 0.16, -0.2, base + 2.2 - m.c[2], "assi", WOOD, size=2.0)
                if rng.random() < 0.45:
                    for k in range(7):
                        e = rng.normal(0, 0.2, 2)
                        bush(o, x + e[0], y + e[1], m.c[2] + k * 0.36, rng.uniform(0.18, 0.34), 0.55, (82, 118, 54), rng, 6, 4)
            for _ in range(int(L * 1.3)):
                t = rng.random()
                x, y = a + (b - a) * t + rng.normal(0, 0.12, 2)
                bush(o, x, y, base + rng.uniform(2.1, 2.4), rng.uniform(0.22, 0.42), rng.uniform(0.3, 0.5), (92, 128, 56), rng, 6, 4)


def s_angle(a, b):
    return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))


def canopy(m, o, z_of):
    """The long canopy with solar panels between the path and the road: a flat V with a white gutter, on steel posts."""
    a, b = np.array(CANOPY[0]), np.array(CANOPY[1])
    F = Frame(a, b)
    L = math.dist(a, b)
    m.F = F
    z = lambda u, v: float(z_of(*F.W(u, v, 0)[:2]))
    k = 14
    for i in range(k):
        u0, u1 = L * i / k, L * (i + 1) / k
        zz = [z(u, -0.6) + 2.55 for u in (u0, u1)]
        for v0, v1, h0, h1 in ((-2.0, 0.0, 0.3, 0.0), (0.0, 1.25, 0.0, 0.2)):
            P = [F.W(u0, v0, zz[0] + h0), F.W(u1, v0, zz[1] + h0), F.W(u1, v1, zz[1] + h1), F.W(u0, v1, zz[0] + h1)]
            n = np.cross(P[1] - P[0], P[2] - P[0])
            m.quad("mp_kit_pv", P, n, [(0, 0), (L / k / 1.7, 0), (L / k / 1.7, 1), (0, 1)], WHITE)
            Q = [p - (0, 0, 0.06) for p in P]
            m.quad(METAL, Q, -n, [(0, 0)] * 4, (188, 190, 192))
        P = [F.W(u0, -0.09, zz[0] + 0.05), F.W(u1, -0.09, zz[1] + 0.05), F.W(u1, 0.09, zz[1] + 0.05), F.W(u0, 0.09, zz[0] + 0.05)]
        m.quad(METAL, P, (0, 0, 1), [(0, 0)] * 4, (240, 240, 238))
        for v in (-2.0, 1.25):
            e = 0.3 if v < 0 else 0.2
            m.quad(METAL, [F.W(u0, v, zz[0] + e - 0.1), F.W(u1, v, zz[1] + e - 0.1), F.W(u1, v, zz[1] + e), F.W(u0, v, zz[0] + e)],
                   F.W(0, np.sign(v), 0) - F.W(0, 0, 0), [(0, 0)] * 4, (150, 152, 156))
        g = z(u0 + 0.2, 0)
        m.box(METAL, u0 + 0.15, u0 + 0.27, -0.06, 0.06, g - 0.3, zz[0], (150, 154, 158))


def fence(o, z_of):
    """The chain link fence with its posts, tall green hedges along the road and the tennis courts."""
    p = park()
    rng = np.random.default_rng(3)
    z0 = lambda x, y: z_of(x, y)
    hedge(o, HEDGE_N, z0, 2.5, 1.0, rng)
    hedge(o, HEDGE_E, z0, 2.3, 0.9, rng)
    c = np.array(p.fence.exterior.segmentize(2.5).coords)
    if not p.fence.exterior.is_ccw:
        c = c[::-1]
    z = z_of(c[:, 0], c[:, 1])
    uv = o.cell("rete")
    away = shapely.union_all([LineString(HEDGE_N).buffer(4), Polygon(HOLE)])
    for a, b, za, zb in zip(c[:-1], c[1:], z[:-1], z[1:]):
        if away.contains(Point((a + b) / 2)):
            continue
        d = (b - a) / 3
        for i in range(3):
            q0, q1 = a + d * i, a + d * (i + 1)
            h0, h1 = za + (zb - za) * i / 3, za + (zb - za) * (i + 1) / 3
            for j in (0, 1):
                o.quads(CUT, [[(*q0, h0 + 0.8 * j), (*q1, h1 + 0.8 * j), (*q1, h1 + 0.8 * j + 0.8), (*q0, h0 + 0.8 * j + 0.8)]], uv)
        o.mesh.tube(METAL, [(*a, za - 0.3), (*a, za + 1.66)], 0.03, (96, 112, 100), k=5)


# the north west corner, closed by the entrance buildings (melide_case.py)
HOLE = [(6340, -4100), (6362, -4100), (6374, -4083), (6396, -4080), (6398, -4050), (6345, -4050)]


def textures():
    A = mm_atlas()
    rng = np.random.default_rng(25)
    files = ck.base_files(rng)
    files.pop("gravel", None)
    files.update(mm.tiles(rng))
    return files, A


def mm_atlas():
    import da_renato as dr
    A = dr.Atlas(2048)
    mm.cells(A, np.random.default_rng(1))
    if A.y + A.row > A.S:
        raise ValueError("the atlas of the miniature park overflows")
    return A


class Parco:
    """The whole park as one group of case_kit.run_step."""
    ZLO, ZHI = 268.0, 285.0
    F = Frame(ORIGIN, (ORIGIN[0] + 1, ORIGIN[1]))
    HEIGHT = None                       # z(x, y) of the finished terrain, set by the step; the survey alone in the tests

    def outline(self):
        c = np.array(park().fence.buffer(-1.0).exterior.coords) - ORIGIN
        return Polygon(c)

    @classmethod
    def z(cls, x, y):
        """The ground of the park: the survey, near the fence never under the level's terrain."""
        p = park()
        x, y = np.asarray(x, float), np.asarray(y, float)
        h = p.h(x, y)
        return h if cls.HEIGHT is None else np.maximum(h, cls.HEIGHT(x, y) + 0.03)

    def build(self, A, g):
        z = self.z
        m, d = Out(self.m, A), Out(self.d, A)
        SLABS.clear()
        models(m, z)
        ground(m, z)
        edging(d, z)
        railway(d, z)
        catenary(d, z)
        trains(d, z)
        plants(d, z, Point(0, 0).buffer(0.1))
        pergolas(m, z)
        canopy(self.m, m, z)
        fence(m, z)


# ------------------------------------------------------------------ the level under the park
UNDER = 0.4
BARE = ("Concrete", "Asphalt", "asphalt", "Gravel")


def lower(root, lv):
    """The terrain under the park goes down, and to a layer without grass and bushes. Returns (z(x, y), vertices changed).

    Only vertices a square's diagonal inside the fence move, so the ground outside keeps its shape."""
    import bng
    import stazione_ponte_tresa as spt
    from stazioni_sotto import _replace
    p = park()
    zi = bng.LevelFiles(root)
    ter = spt.Terrain(zi, lv)
    r, c, X, Y, H = ter.window(p.fence.buffer(3).bounds)
    inside = shapely.contains_xy(p.fence.buffer(-1.5 * ter.sq), X, Y)
    e = np.arange(-ter.sq, ter.sq + 0.1, 0.5)
    low = np.min([p.h(X + a, Y + b) for a in e for b in e] + [np.where(shapely.contains_xy(p.water.buffer(1.6), X, Y), p.level(X, Y), 1e9)], 0)
    want = np.minimum(H, low - UNDER)
    ter.q[r, c] = np.where(inside, np.round((want - ter.z0) / ter.maxh * 65535).astype("<u2"), ter.q[r, c])
    k = next((ter.names.index(n) for n in BARE if n in ter.names), None)
    if k is not None:
        lay = ter.lay[r, c]
        ter.lay[r, c] = np.where(shapely.contains_xy(p.fence.buffer(-0.7), X, Y), k, lay)
    N = ter.q[r, c].astype(float) / 65535 * ter.maxh + ter.z0
    _replace(zi.path(ter.name), bytes(ter.data))

    def z(x, y):
        fx, fy = (np.asarray(x, float) - X[0, 0]) / ter.sq, (np.asarray(y, float) - Y[0, 0]) / ter.sq
        return nd.map_coordinates(N, [np.ravel(fy), np.ravel(fx)], order=1, mode="nearest").reshape(np.shape(x))
    return z, int(inside.sum()), None if k is None else ter.names[k]
