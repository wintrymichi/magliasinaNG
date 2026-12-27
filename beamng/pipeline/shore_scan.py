"""What stands and floats along the shore of a lake, from the laser points of swissSURFACE3D (2026-12-27): the measuring half; shore.py
builds it. Jetties (classed as bridges in the scan), boats at their berths, mooring posts.

After riva_furniture.py of fsdviz by Denys Vitali (https://github.com/denysvitali/fsdviz), used with the author's permission: loose
returns over the water are put into groups, a slim tall one is a post. Changed here: no road is needed to say where the water is (the
returns classed as water say it), so it works along any shore; the boats come from the aerial photo.

    scan(P, level, photo, corner, step) -> {"piers": [{"ring", "z"}], "boats": [[x, y, angle, length, width, r, g, b]], "posts": [[x, y, top]]}
P: (n, 4) x, y, z, class in level coordinates; level: the height of the lake. Heights z and top are metres over the water.
"""
import math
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
BOAT_L, BOAT_W, BOAT_RATIO = (3.0, 13.0), (1.2, 4.5), (1.6, 3.7)
BOAT_SHORE = 4.0       # m from the water of the laser: the shallows, the slips
POST_NEAR = 10.0       # m from a jetty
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


def posts(P, water, level, piers):
    """Mooring posts [x, y, top]: slim loose returns over the water, near a jetty (farther out they are birds and the fountain)."""
    Q = P[(P[:, 3] == LOOSE) & (P[:, 2] > level + 0.25) & (P[:, 2] < level + 6.0)]
    Q = Q[water.distance(Q) < 1.0] if len(Q) else Q
    if not len(Q) or not piers:
        return []
    near = shapely.union_all([shapely.Polygon(p["ring"]) for p in piers]).buffer(POST_NEAR)
    out = []
    for g in groups(Q[:, :2], 0.45):
        h, c = float(Q[g, 2].max()) - level, np.median(Q[g, :2], 0)
        if len(g) > 1 and 1.4 < h < 4.0 and np.ptp(Q[g, :2], axis=0).max() < 0.8 and near.contains(shapely.Point(c)):
            out.append([round(float(c[0]), 2), round(float(c[1]), 2), round(h, 2)])
    return out


def is_boat(f, fill):
    return f and BOAT_L[0] < f[3] < BOAT_L[1] and BOAT_W[0] < f[4] < BOAT_W[1] and BOAT_RATIO[0] < f[3] / f[4] < BOAT_RATIO[1] and fill > 0.62


def boats(photo, corner, step, water, piers):
    """The boats of the aerial photo [x, y, angle, length, width, r, g, b]: bright or strongly coloured, on dark water, off the
    jetties. photo: (h, w, 3) uint8, row 0 = north; corner: x, y of its north-west corner; step: m a pixel. (The laser sees a white
    hull or a cover only here and there, and the boats of its day are not those of the photo.) Boats side by side come apart by
    eating away their edges, a little more each time."""
    A = photo.astype(np.int16)
    h, w = A.shape[:2]
    X, Y = np.meshgrid(corner[0] + (np.arange(w) + 0.5) * step, corner[1] - (np.arange(h) + 0.5) * step)
    Q = np.column_stack([X.ravel(), Y.ravel()])
    k = ((Q > water.o) & (Q < water.o + np.array(water.shape[::-1]) * RES - RES)).all(1)
    far = np.full(len(Q), 1e9)
    far[k] = water.distance(Q[k])
    on = far.reshape(h, w) < BOAT_SHORE
    for p in piers:
        r = np.array(p["ring"])
        c0, r0 = np.maximum(((r.min(0)[0] - corner[0]) / step - 3, (corner[1] - r.max(0)[1]) / step - 3), 0).astype(int)
        c1, r1 = int((r.max(0)[0] - corner[0]) / step + 4), int((corner[1] - r.min(0)[1]) / step + 4)
        on[r0:r1, c0:c1] &= ~shapely.contains_xy(shapely.Polygon(p["ring"]).buffer(0.15), X[r0:r1, c0:c1], Y[r0:r1, c0:c1])
    top = A.max(2)
    m = on & ((top > 150) | ((top > 105) & (top - A.min(2) > 55) & (A[..., 1] < top)))
    m = ndimage.binary_opening(ndimage.binary_closing(m), iterations=2)
    out, todo = [], [(m, 0)]
    while todo:
        m, eaten = todo.pop()
        lab, _ = ndimage.label(m)
        left = np.zeros_like(m)
        for i, s in enumerate(ndimage.find_objects(lab)):
            q = np.argwhere(lab[s] == i + 1) + [s[0].start, s[1].start]
            if len(q) < 12:
                continue
            f = box(np.column_stack([X[q[:, 0], q[:, 1]], Y[q[:, 0], q[:, 1]]]))
            if not f:
                continue
            f = (*f[:3], f[3] + step, f[4] + step)
            fill = len(q) * step ** 2 / (f[3] * f[4])
            f = (*f[:3], f[3] + 2 * eaten * step, f[4] + 2 * eaten * step)
            rgb = np.median(A[q[:, 0], q[:, 1]], 0).astype(int)
            if is_boat(f, fill):
                if rgb.max() > 185 or np.ptp(rgb) > 45:           # else a piece of quay or a jetty
                    out.append([round(v, 2) for v in f] + rgb.tolist())
            elif f[4] >= BOAT_W[1] or f[3] <= BOAT_RATIO[0] * f[4] or f[3] >= BOAT_L[1]:
                left[q[:, 0], q[:, 1]] = True
        if left.any() and eaten < 5:
            todo.append((ndimage.binary_erosion(left), eaten + 1))
    keep = []
    for b in sorted(out, key=lambda b: -b[3] * b[4]):          # none on top of another
        if all(math.hypot(b[0] - c[0], b[1] - c[1]) > 0.5 * (b[4] + c[4]) for c in keep):
            keep.append(b)
    return keep


def scan(P, level, photo=None, corner=None, step=0.2):
    water = Water(P)
    if not water.mask.any():
        return {"piers": [], "boats": [], "posts": []}
    piers = jetties(P, water, level)
    return {"piers": piers, "boats": boats(photo, corner, step, water, piers) if photo is not None else [], "posts": posts(P, water, level, piers)}


def save(out, scans, ships=()):
    """The scans of several stretches of shore in one file, in LV95, so that every level can read it."""
    import gzip
    import json
    from config import local_to_lv95
    at = lambda x, y: [round(float(v), 2) for v in local_to_lv95(x, y)]
    e0, n0 = at(0, 0)
    turn = math.atan2(*np.subtract(at(1000, 0), (e0, n0))[::-1])
    d = {"about": "Jetties and posts from swissSURFACE3D, boats from SWISSIMAGE 10 cm, (c) swisstopo, by shore_scan.py; after fsdviz by Denys "
                  "Vitali, with permission. ring, x, y: LV95; z, top: m over the lake", "e0": e0, "n0": n0,
         "piers": [{"ring": [at(*q) for q in p["ring"]], "z": p["z"]} for s in scans for p in s["piers"]],
         "boats": [[*at(*b[:2]), round(b[2] + turn, 3), *b[3:]] for s in scans for b in s["boats"]],
         "posts": [[*at(*b[:2]), b[2]] for s in scans for b in s["posts"]],
         "ships": [[*at(*b[:2]), round(b[2] + turn, 3), *b[3:]] for b in ships]}
    with open(out, "wb") as f, gzip.GzipFile(fileobj=f, mode="wb", mtime=0) as g:         # the same bytes every time
        g.write(json.dumps(d, separators=(",", ":")).encode())


# the passenger ships at their landing stages, by hand from the photo: x, y (level), angle, length, width
SHIPS = [(6371.6, 1343.5, 0.357, 46.0, 8.6)]
