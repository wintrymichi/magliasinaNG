"""The two levels of a paved yard with a survey wall between them (Ticino zones).

A ramp down to a garage beside a courtyard, a lane under a terrace: one paved area for the survey, with a wall drawn through it.
The terrain model draws the 2-4 m between the two as a slope over 1-3 m, the smoothing of the yards made it 5 m wide, and
steep_yards then took the asphalt off it: a bank of grass on both sides of the wall, where cars drive (Lugano centre, 6456,
1726; a player's picture, supervince07, 2026-12-30). Here each side keeps the height it has REACH m from the wall right up to
it, the smoothing does not cross the wall, and the two are not one surface (no links: road_mesh cuts the paving there and
hangs the side of the upper one down behind the wall).

Only where the paving lies on both sides, DROP m apart at least, each of them level near the wall: a wall along a slope, or one
that stands on a yard, changes nothing. Where the survey draws both faces of a wall the lower one parts the levels.
"""
import numpy as np
import shapely
from scipy import ndimage as ndi
from scipy.spatial import cKDTree

STEP = 0.5                  # m between the points looked at along a wall
REACH = 2.0                 # m from the wall the terrain model is true again
LOOK = (2.0, 2.5, 3.0)      # m from the wall where the two heights are taken
LEVEL = 0.5                 # m they may change over that metre (a ramp 50 % steep is none)
DROP = 0.8                  # m between them, at least
RUN = 4                     # points in a row (2 m): fewer are a corner or a post
NEAR = 6.0                  # m round the wall smoothed again
SET_BACK = 0.06             # m the paving ends behind the face of a retaining wall under it (off_the_face)
FACE_DROP = 1.0             # m, lowest wall of that kind
SMEAR = 0.35                # of the drop, the terrain model has at least 1 m behind the wall of a terrace
THICK = 2.0                 # m, mean width of a wall drawn as a polygon, at most
ON_WALL = 0.1               # m from a wall: a point on it
BESIDE = 5.0                # m from a lane to the foot of a wall, at most (beside)
RAISED = 0.5                # m the terrain model lies over the lane there, at least
EVEN = 0.25                 # m between two cells of the terrain model (0.5 m): more is a wall (even)
CROSS = np.array([[0, 1, 0], [1, 0, 1], [0, 1, 0]], float)
SPREAD = 1.0                # m, largest step between two lines that is spread there


class Walls:
    """The walls of the survey (muro, both layers) as lines."""

    def __init__(self, av):
        out = [g for g, _ in av.get("SOLI", {}).get("muro", [])]
        out += [r for g, _ in av.get("SOSF", {}).get("muro", []) for p in shapely.get_parts(g) for r in (p.exterior, *p.interiors)]
        self.lines = [shapely.LineString(np.asarray(p.coords)[:, :2]) for g in out for p in shapely.get_parts(g) if len(p.coords) > 1]
        self.tree = shapely.STRtree(self.lines) if self.lines else None
        # (the survey has whole pits and yards as `muro` too, 900 m2: those are no wall one stands on)
        self.solid = shapely.STRtree([p for g, _ in av.get("SOSF", {}).get("muro", []) for p in shapely.get_parts(g)
                                      if p.area < 0.5 * THICK * p.length])

    def near(self, geom):
        """The wall polygons that geom touches."""
        return self.solid.geometries[self.solid.query(geom, predicate="intersects")]

    def points(self, box):
        """(n, 5): x, y, direction, number of the wall, every STEP m along the walls that cross the box."""
        rows = []
        for i in self.tree.query(box, predicate="intersects") if self.tree is not None else ():
            P = shapely.get_coordinates(self.lines[i])
            d = np.hypot(*np.diff(P, axis=0).T)
            for a, b, w in zip(P[:-1], P[1:], d):
                if w > 0.05:
                    t = (np.arange(max(int(round(w / STEP)), 1)) + 0.5) / max(int(round(w / STEP)), 1)
                    rows.append(np.column_stack([a + np.outer(t, b - a), np.tile((b - a) / w, (len(t), 1)), np.full(len(t), i)]))
        return np.concatenate(rows) if rows else np.zeros((0, 5))

    def between(self, P, Q):
        """Does a wall stand between the points P and Q (n, 2)? Not for a P on top of the wall: a yard that reaches over it."""
        out = np.zeros(len(P), bool)
        if self.tree is not None and len(P):
            out[np.unique(self.tree.query(shapely.linestrings(np.stack([P, Q], axis=1)), predicate="crosses")[0])] = True
            out[self.solid.query(shapely.points(P), predicate="dwithin", distance=ON_WALL)[0]] = False
        return out

    def cells(self, box, x0, y1, res, shape):
        """Mask of the cells the walls pass through."""
        return _mask(shape, p, x0, y1, res) if len(p := self.points(box)) else np.zeros(shape, bool)


def off_the_face(geom, walls, ground):
    """The paving geom without the last SET_BACK m on top of a retaining wall it covers up to its outer face.

    Its side stood in the plane of the stone: dark patches of asphalt along the top of the wall (Lugano, 5975, 1795; michi's
    picture, 2026-12-30). Only where the ground outside (ground: Grid) is FACE_DROP m lower. walls: polygons near geom."""
    cut = []
    for w in walls:
        if shapely.area(shapely.intersection(geom, w)) < 0.05:
            continue                                        # it stands beside the paving
        edge = shapely.intersection(geom.boundary, shapely.buffer(w.boundary, 0.02))
        C = [np.asarray(q.coords)[:, :2] for q in shapely.get_parts(shapely.line_merge(edge) if edge.geom_type == "MultiLineString" else edge)
             if q.geom_type == "LineString"]
        if not C:
            continue
        a, b = np.concatenate([c[:-1] for c in C]), np.concatenate([c[1:] for c in C])
        L = np.hypot(*(b - a).T)
        k = L > 0.3
        a, b, L = a[k], b[k], L[k]
        if not len(a):
            continue
        m = 0.5 * (a + b)
        n = np.column_stack([a[:, 1] - b[:, 1], b[:, 0] - a[:, 0]]) / L[:, None]
        n[shapely.contains_xy(geom, *(m + 0.03 * n).T)] *= -1               # outwards
        out, into = (ground.sample(*(m + d * n).T) for d in (REACH, -REACH))
        k = into - out > FACE_DROP
        if k.any():
            t = SET_BACK * (b - a) / L[:, None]
            strip = shapely.buffer(shapely.linestrings(np.stack([a - t, b + t], axis=1)[k]), SET_BACK, cap_style="flat")
            cut.append(shapely.intersection(shapely.union_all(strip), w))
    return shapely.difference(geom, shapely.union_all(cut)) if cut else geom


def beside(D, Z, lane, m, x0, y1, res, pts):
    """Heights of the pavements and roads m between a lane and a wall behind it, NaN elsewhere.

    The terrain model can have a wall 2-4 m nearer to the road than the survey (Lugano, Via San Gottardo, 5960, 2215): the
    pavement and the edge of the road climbed on the terrace behind the wall, blocks of asphalt 3-5 m high in the lane
    (michi's pictures, 2026-12-30). Reached from the lane without crossing a wall, with the ground RAISED m or more over the
    lane as it is behind the wall: that is the terrace, not the pavement, which goes on level with the lane.
    D: the terrain model, Z: heights of the lines, lane: the cells of the lanes; pts: Walls.points. No yards in m: a
    yard over the portal of a tunnel is the terrace itself, and came down to the road in the tunnel (5970, 1815)."""
    out = np.full(D.shape, np.nan)
    if not len(pts) or not lane.any():
        return out
    stop = _mask(D.shape, pts, x0, y1, res)
    # the height of the nearest lane cell, handed on from cell to cell
    H, seen = np.where(lane & np.isfinite(Z), Z, np.nan), lane & np.isfinite(Z)
    for i in range(int(BESIDE / res) + 2):
        # the last two rounds go into the walls: the edge of the pavement, half under the lines of the wall
        free = seen if i >= int(BESIDE / res) else seen & ~stop
        t = ndi.convolve(np.where(free, H, 0.0), CROSS, mode="constant")
        n = ndi.convolve(free.astype(float), CROSS, mode="constant")
        new = m & ~seen & (n > 0.5)
        H[new] = t[new] / n[new]
        seen |= new
    cand = seen & ~lane & (D - np.nan_to_num(H) > RAISED)
    if not cand.any():
        return out
    # behind the wall next to it the ground is as high
    r, c = np.nonzero(cand)
    X = np.column_stack([x0 + (c + 0.5) * res, y1 - (r + 0.5) * res])
    d, j = cKDTree(pts[:, :2]).query(X, distance_upper_bound=BESIDE)
    ok = np.isfinite(d)
    j = np.where(ok, j, 0)
    N = np.column_stack([-pts[j, 3], pts[j, 2]])
    N *= -np.sign(((X - pts[j, :2]) * N).sum(1))[:, None]
    q = pts[j, :2] + N * REACH
    back = ndi.map_coordinates(D, [(y1 - q[:, 1]) / res - 0.5, (q[:, 0] - x0) / res - 0.5], order=1, mode="nearest")
    ok &= back - H[r, c] > np.maximum(DROP, 0.5 * (D[r, c] - H[r, c]))
    hit = np.zeros(D.shape, bool)
    hit[r[ok], c[ok]] = True
    if not hit.any():
        return out
    # and the paving round it, so that no smear of the terrace is left between
    hit = ndi.binary_dilation(hit, iterations=int(REACH / res)) & seen & ~lane
    out[hit] = H[hit]
    return out


def even(D, Z, axis, walls):
    """The pairs of neighbours along the axis whose heights Z differ by up to SPREAD m where the terrain model D has no step and the
    survey no wall within 1 m: two lines that disagree, not a wall (a crack of 0.8 m across a junction in Lugano, 5989, 1835)."""
    a, b = [slice(None)] * 2, [slice(None)] * 2
    a[axis], b[axis] = slice(None, -1), slice(1, None)
    a, b = tuple(a), tuple(b)
    step = np.zeros(D.shape)
    for ax in (0, 1):
        g = np.abs(np.diff(D, axis=ax))
        for s in (slice(None, -1), slice(1, None)):
            k = [slice(None)] * 2
            k[ax] = s
            step[tuple(k)] = np.maximum(step[tuple(k)], g)
    flat = (ndi.maximum_filter(step, size=3) < EVEN) & ~ndi.binary_dilation(walls, iterations=2)
    return flat[a] & flat[b] & (np.abs(np.nan_to_num(Z[a]) - np.nan_to_num(Z[b])) < SPREAD)


def terrace(D, m, x0, y1, res, pts):
    """(D with the paving m on top of a retaining wall as high up to the wall as it is REACH m behind it, the mask of those cells).

    The terrain model has the wall as a slope over 1-3 m: the last metre of the paving hung 2 m down over the stone (the yard of
    Lugano station over the ramp to the underpass, 5974, 1796; 2026-12-30). What lies in front of the wall does not matter."""
    top = np.zeros(D.shape, bool)
    if not len(pts):
        return D, top
    P, T = pts[:, :2], pts[:, 2:4]
    N = np.column_stack([-T[:, 1], T[:, 0]])
    paved = m.astype(np.float32)

    def at(A, q):
        return ndi.map_coordinates(A, [(y1 - q[:, 1]) / res - 0.5, (q[:, 0] - x0) / res - 0.5], order=1, mode="nearest")
    wall = cKDTree(P)
    out = D
    for s in (1, -1):
        n = s * N                                           # towards the terrace
        h = np.array([at(D, P + d * n) for d in LOOK])
        ok = (np.ptp(h, axis=0) < LEVEL / 2) & (np.array([at(paved, P + d * n) for d in (1.5, *LOOK)]) > 0.5).all(0)
        h = np.median(h, axis=0)
        low = at(D, P - REACH * n)
        # (still low 1 m behind the wall: a narrow way down between two walls, not a smeared edge; it was filled up, 6704, 1630)
        ok &= (h - low > FACE_DROP) & (at(D, P + n) - low > SMEAR * (h - low))
        # a second wall on the way to the terrace: between the two goes a stair or a ramp (5960, 574), no edge of the terrace
        ok &= np.array([wall.query(P + d * n, distance_upper_bound=0.7 * STEP)[0] > STEP for d in (1.0, 1.5, 2.0)]).all(0)
        ok &= (P[:, 0] > x0) & (P[:, 1] < y1) & (P[:, 0] < x0 + D.shape[1] * res) & (P[:, 1] > y1 - D.shape[0] * res)
        lab, k = ndi.label(ok & np.r_[True, pts[1:, 4] == pts[:-1, 4]])
        ok &= np.bincount(lab, minlength=k + 1)[lab] >= RUN
        if not ok.any():
            continue
        p, n, h = P[ok], n[ok], h[ok]
        r, c = np.nonzero(m & ndi.binary_dilation(_mask(D.shape, p, x0, y1, res), iterations=int(REACH / res) + 1))
        X = np.column_stack([x0 + (c + 0.5) * res, y1 - (r + 0.5) * res])
        d, j = cKDTree(p).query(X, k=min(24, len(p)), distance_upper_bound=REACH)
        d, j = d.reshape(len(X), -1), j.reshape(len(X), -1)
        hit = np.isfinite(d)
        jj = np.where(hit, j, 0)
        v = X[:, None] - p[jj]
        hit &= ((v * n[jj]).sum(2) > -0.5 * res) & (np.abs((v * np.column_stack([-n[:, 1], n[:, 0]])[jj]).sum(2)) <= STEP)
        up = hit.any(1)
        z = h[jj[np.arange(len(X)), np.argmax(hit, axis=1)]]
        out = np.array(out, np.float64)
        out[r[up], c[up]] = np.maximum(out[r[up], c[up]], z[up])
        top[r[up], c[up]] = True
    return out, top


def level(D, m, x0, y1, res, pts):
    """(D with the smear of the walls gone, side) of the window D (heights, cell size res, top left corner x0, y1), m its paved
    cells, pts: Walls.points. side: 1 / 2 the cells of the lower / upper level within REACH m of a wall, 0 elsewhere."""
    side = np.zeros(D.shape, np.int8)
    if not len(pts):
        return D, side
    P, T = pts[:, :2], pts[:, 2:4]
    N = np.column_stack([-T[:, 1], T[:, 0]])

    def at(A, d):
        q = P + N * d
        return ndi.map_coordinates(A, [(y1 - q[:, 1]) / res - 0.5, (q[:, 0] - x0) / res - 0.5], order=1, mode="nearest")
    paved = m.astype(np.float32)
    H, ok = [], np.ones(len(P), bool)
    for s in (1, -1):
        h = np.array([at(D, s * d) for d in LOOK])
        ok &= (np.ptp(h, axis=0) < LEVEL) & (np.array([at(paved, s * d) for d in (1.5, *LOOK)]) > 0.5).all(0)
        H.append(np.median(h, axis=0))
    ok &= np.abs(H[0] - H[1]) > DROP
    ok &= (P[:, 0] > x0) & (P[:, 1] < y1) & (P[:, 0] < x0 + D.shape[1] * res) & (P[:, 1] > y1 - D.shape[0] * res)
    # runs only
    lab, n = ndi.label(ok & np.r_[True, pts[1:, 4] == pts[:-1, 4]])
    size = np.bincount(lab, minlength=n + 1)
    ok &= size[lab] >= RUN
    if not ok.any():
        return D, side
    P, N, H = P[ok], N[ok], np.array(H)[:, ok]
    N[H[0] < H[1]] *= -1                                    # towards the upper side
    lo, hi = H.min(0), H.max(0)
    tree = cKDTree(P)
    r, c = np.nonzero(ndi.binary_dilation(_mask(D.shape, P, x0, y1, res), iterations=int(REACH / res) + 1))
    X = np.column_stack([x0 + (c + 0.5) * res, y1 - (r + 0.5) * res])
    d, j = tree.query(X, k=min(24, len(P)), distance_upper_bound=REACH)
    d, j = d.reshape(len(X), -1), j.reshape(len(X), -1)
    hit = np.isfinite(d)
    jj = np.where(hit, j, 0)
    v = X[:, None] - P[jj]
    # beside the wall, not past its end; on the lower side of any wall here: the lower level (both faces of one wall)
    ac = (v * N[jj]).sum(2)
    beside = hit & (np.abs((v * np.column_stack([-N[:, 1], N[:, 0]])[jj]).sum(2)) <= STEP)
    k = beside.any(1)
    low = (beside & (ac < 0)).any(1)
    first = np.argmax(beside, axis=1)
    f = jj[np.arange(len(X)), first]
    out = np.array(D, np.float64)
    z = np.where(low, lo[f], hi[f])
    # the height of the terrain itself where it is past the smear already
    out[r[k], c[k]] = np.where(low, np.minimum(z, D[r, c]), np.maximum(z, D[r, c]))[k]
    side[r[k], c[k]] = np.where(low, 1, 2)[k]
    return out, side


def _mask(shape, P, x0, y1, res):
    a = np.zeros(shape, bool)
    a[np.clip(((y1 - P[:, 1]) / res).astype(int), 0, shape[0] - 1), np.clip(((P[:, 0] - x0) / res).astype(int), 0, shape[1] - 1)] = True
    return a


def cuts(side):
    """(right, down): the links between neighbouring cells that a wall cuts."""
    return side[:, :-1] + side[:, 1:] == 3, side[:-1] + side[1:] == 3


def smooth(soft, D, side, sigma, res):
    """The smoothed ground `soft` with the cells round the walls smoothed from D again, without crossing them."""
    near = side > 0
    if not near.any():
        return soft
    near = ndi.binary_dilation(near, iterations=int(NEAR / res))
    lab, _ = ndi.label(near)
    out = soft
    pad = int(3 * sigma)
    for i, box in enumerate(ndi.find_objects(lab)):
        b = tuple(slice(max(q.start - pad, 0), q.stop + pad) for q in box)
        s = side[b]
        cr, cd = cuts(s)
        # both pairs of labels: 1 | 2 only (side sums of 3 are 1 + 2)
        z = np.array(D[b], np.float64)
        fr, fd = ~cr * 0.2, ~cd * 0.2
        for _ in range(int(round(sigma ** 2 / 0.4))):       # diffusion: the variance grows by 0.4 cells2 a step
            gr, gd = (z[:, 1:] - z[:, :-1]) * fr, (z[1:] - z[:-1]) * fd
            z[:, :-1] += gr
            z[:, 1:] -= gr
            z[:-1] += gd
            z[1:] -= gd
        k = lab[b] == i + 1
        # fades into the plain smoothing towards the edge of the patch
        w = np.clip(ndi.distance_transform_edt(np.pad(k, 1))[1:-1, 1:-1] * res / 2.0, 0, 1)
        out[b] = np.where(k, out[b] * (1 - w) + z * w, out[b])
    return out
