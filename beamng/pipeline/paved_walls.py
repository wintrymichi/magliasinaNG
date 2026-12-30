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


class Walls:
    """The walls of the survey (muro, both layers) as lines."""

    def __init__(self, av):
        out = [g for g, _ in av.get("SOLI", {}).get("muro", [])]
        out += [r for g, _ in av.get("SOSF", {}).get("muro", []) for p in shapely.get_parts(g) for r in (p.exterior, *p.interiors)]
        self.lines = [shapely.LineString(np.asarray(p.coords)[:, :2]) for g in out for p in shapely.get_parts(g) if len(p.coords) > 1]
        self.tree = shapely.STRtree(self.lines) if self.lines else None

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
