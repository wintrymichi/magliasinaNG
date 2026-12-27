"""What stands and floats along the shore of a lake, from the laser points of swissSURFACE3D (2026-12-27): the measuring half; shore.py
builds it. Jetties (classed as bridges in the scan), boats at their berths, mooring posts.

After riva_furniture.py of fsdviz by Denys Vitali (https://github.com/denysvitali/fsdviz), used with the author's permission: loose
returns over the water are put into groups; a group the size and shape of a boat is one, a slim tall one is a post. Changed here: no road
is needed to say where the water is (the returns classed as water say it), so it works along any shore.

    scan(P, level) -> {"piers": [{"ring", "z"}], "boats": [[x, y, angle, length, width, top]], "posts": [[x, y, top]]}
P: (n, 4) x, y, z, class in level coordinates; level: the height of the lake. Heights z and top are metres over the water.

    python shore_scan.py OUT.json.gz x0 y0 x1 y1     (a box of level coordinates; needs swisstopo: strisce_misura.yml)
"""
import gzip, json, math, sys
import numpy as np
import shapely
from scipy import ndimage
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

LOOSE, GROUND, WATER, BRIDGE = 1, 2, 9, 17
RES = 0.5              # m, cells of the water
LAKE_MIN = 3000.0      # m2: a smaller water is a pool or a fountain
SHORE = 14.0           # m from the water a jetty may lie
BOAT_L, BOAT_W, BOAT_RATIO = (3.0, 13.0), (1.2, 4.5), 1.6
PIER_TOP = (0.1, 2.2)  # m over the water


def groups(P, gap):
    """Indices of the points that hang together."""
    if not len(P):
        return []
    pairs = cKDTree(P).query_pairs(gap, output_type="ndarray")
    _, lab = connected_components(coo_matrix((np.ones(len(pairs)), pairs.T), shape=(len(P), len(P))), directed=False)
    order = np.argsort(lab, kind="stable")
    return np.split(order, np.flatnonzero(np.diff(lab[order])) + 1)


def box(P):
    """(x, y, angle of the long side, length, width) of the tightest box round the points, or None."""
    q = shapely.MultiPoint(P).minimum_rotated_rectangle
    if q.geom_type != "Polygon":
        return None
    c = shapely.get_coordinates(q)
    a, b = c[1] - c[0], c[2] - c[1]
    if np.hypot(*a) < np.hypot(*b):
        a, b = b, a
    m = c[:4].mean(0)
    return float(m[0]), float(m[1]), math.atan2(a[1], a[0]), float(np.hypot(*a)), float(np.hypot(*b))


class Water:
    """Where the lake is: cells with returns of the water and none of the ground, joined over the holes boats and jetties leave."""

    def __init__(self, P):
        self.o = P[:, :2].min(0) - 5
        self.shape = tuple(((P[:, 1::-1].max(0) - self.o[::-1]) / RES + 11).astype(int))
        wet, dry = (self.count(P[P[:, 3] == c]) > 0 for c in (WATER, GROUND))
        m = ndimage.binary_closing(np.pad(wet, 8), iterations=6)[8:-8, 8:-8] & ~ndimage.binary_opening(dry, iterations=1)
        lab, n = ndimage.label(m)
        size = ndimage.sum(m, lab, np.arange(1, n + 1)) * RES ** 2 if n else np.zeros(0)
        self.mask = np.isin(lab, 1 + np.flatnonzero(size > LAKE_MIN))
        self.far = ndimage.distance_transform_edt(~self.mask) * RES if self.mask.any() else np.full(self.shape, 1e9)

    def cell(self, P):
        i = ((P[:, 1::-1] - self.o[::-1]) / RES).astype(int)
        return i[:, 0], i[:, 1]

    def count(self, P):
        g = np.zeros(self.shape, np.int32)
        np.add.at(g, self.cell(P), 1)
        return g

    def distance(self, P):
        """m from the water, 0 on it."""
        return self.far[self.cell(P)]


def jetties(P, water, level):
    Q = P[(P[:, 3] == BRIDGE) & (P[:, 2] > level + PIER_TOP[0]) & (P[:, 2] < level + PIER_TOP[1])]
    Q = Q[water.distance(Q) < SHORE] if len(Q) else Q
    out = []
    for g in groups(Q[:, :2], 1.1):
        if len(g) < 25 or water.distance(Q[g]).min() > 0.6:
            continue
        for part in shapely.get_parts(shapely.MultiPoint(Q[g, :2]).buffer(0.6).buffer(-0.55)):
            q = part.minimum_rotated_rectangle
            part = q if part.area > 0.72 * q.area else part.simplify(0.4)
            if part.area > 3 and part.geom_type == "Polygon":
                out.append({"ring": np.round(shapely.get_coordinates(part.exterior)[:-1], 2).tolist(),
                            "z": round(float(np.median(Q[g, 2])) - level, 2)})
    return out


def afloat(P, water, level, piers):
    """(boats, posts) of the loose returns over the water."""
    Q = P[(P[:, 3] == LOOSE) & (P[:, 2] > level + 0.25) & (P[:, 2] < level + 6.0)]
    Q = Q[water.distance(Q) < 1.0] if len(Q) else Q
    if not len(Q):
        return [], []
    top = Q[:, 2] - level
    low = np.flatnonzero(top < 3.0)
    boats, hulls = [], []
    for g in groups(Q[low, :2], 0.75):
        f = box(Q[low[g], :2]) if len(g) > 12 else None
        if f and BOAT_L[0] < f[3] < BOAT_L[1] and BOAT_W[0] < f[4] < BOAT_W[1] and f[3] > BOAT_RATIO * f[4]:
            boats.append([round(v, 2) for v in (*f, float(np.percentile(top[low[g]], 95)))])
            hulls.append(shapely.Point(f[:2]).buffer(f[3] / 2))
    hulls = shapely.union_all(hulls) if hulls else shapely.Polygon()
    posts = []
    for g in groups(Q[:, :2], 0.45):
        h = float(top[g].max())
        c = np.median(Q[g, :2], 0)
        if len(g) > 1 and h > 1.9 and np.ptp(Q[g, :2], axis=0).max() < 0.8 and not hulls.contains(shapely.Point(c)):
            posts.append([round(float(c[0]), 2), round(float(c[1]), 2), round(h, 2)])
    return boats, posts


def scan(P, level):
    water = Water(P)
    if not water.mask.any():
        return {"piers": [], "boats": [], "posts": []}
    piers = jetties(P, water, level)
    boats, posts = afloat(P, water, level, piers)
    return {"piers": piers, "boats": boats, "posts": posts}
