"""Roofs as steep as a spire over small buildings, made low again (part of house_looks, for zones that are finished).

missing_buildings.py takes eaves and ridge of the buildings swissBUILDINGS3D has not from the surface model. A tree over the footprint
gave a ridge at the height of the tree: a gable of 13 m on a house 5 m wide (Porza, 2026-12-31), about 50 in ti_1_0. The cause is mended
there (lower_ridge); a finished zone keeps its shapes until its next full build, so here the same roofs are found in the shapes and
pressed down to SLOPE: the roof, the gable walls and the collision shape; what hung or stood above (windows, chimneys, frames) goes.

Only the gables of missing_buildings are meant: two equal planes that face away from each other, steeper than STEEP, a rise over RISE.
Spires (four planes), roofs with a flat part and one-sided roofs stay."""
import numpy as np
import scipy.sparse as sp
import shapely
from scipy.sparse.csgraph import connected_components

STEEP = 0.5             # upward part of the normal: steeper than 60 degrees
RISE = 3.0              # m from eaves to ridge
SLOPE = 0.45            # of the roof that takes its place (24 degrees)
MIN_AREA = 8.0          # m2 of a building; under it a belfry
MIN_WALL = 2.0          # m from the foot to the eaves; less: a shelter without walls, or a piece of a bigger roof
NO_ROOF = 3.5           # rise over half width that no real roof has (74 degrees); a villa in Lugano has 3.0
MAX_WALL = 10.0         # m from the foot to the eaves: over it a tower, left alone


def lower_ridge(z_eave, z_ridge, half):
    """The ridge of a gable `half` m wide on each side: too steep to be a roof, it is a tree and the usual slope is taken."""
    rise = z_ridge - z_eave
    if rise > RISE and rise > half * np.sqrt(1 / STEEP ** 2 - 1):
        return z_eave + SLOPE * half
    return z_ridge


class Gable:
    """A steep gable: ridge line through c (plan) across direction n, half width h, eaves e, ridge r, the footprint."""

    def __init__(self, c, n, h, e, r, foot):
        self.c, self.n, self.h, self.e, self.r, self.foot = c, n, h, e, r, foot
        self.k = SLOPE * h / (r - e)
        self.wide = foot.buffer(0.6)
        shapely.prepare(self.foot), shapely.prepare(self.wide)

    def old(self, P):
        """Height of the steep roof over the points."""
        return self.e + (self.r - self.e) * np.clip(1 - np.abs((P[:, :2] - self.c) @ self.n) / self.h, 0, 1)

    def new(self, P):
        return self.e + (self.old(P) - self.e) * self.k


def find(V, T, roof):
    """The steep gables among the triangles T of the vertices V (level coordinates); roof: which triangles are roof."""
    out, R = [], T[roof]
    if not len(R):
        return out
    _, w = np.unique(np.round(V / 0.02).astype(np.int64), axis=0, return_inverse=True)
    w = w.ravel()
    W = w[R]
    lab = connected_components(sp.coo_matrix((np.ones(2 * len(W)), (np.r_[W[:, 0], W[:, 1]], np.r_[W[:, 1], W[:, 2]])), shape=(w.max() + 1,) * 2))[1][W[:, 0]]
    P = V[R]
    n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    a = np.linalg.norm(n, axis=1) / 2
    n = n / np.maximum(2 * a, 1e-9)[:, None]
    n[n[:, 2] < 0] *= -1
    flat_ = n[:, 2] > 0.999
    for k in np.unique(lab[(n[:, 2] < STEEP) & (n[:, 2] > 0.03) & (a > 1)]):
        s = np.flatnonzero((lab == k) & (a > 1e-4))
        big = s[np.argmax(np.where(flat_[s], 0, a[s]))]
        h = n[big, :2] / np.linalg.norm(n[big, :2])
        flat = np.array([-h[1], h[0]])
        main = (np.abs(n[s] @ np.r_[flat, 0]) < 0.03) & (np.abs(n[s, 2] - n[big, 2]) < 0.02)
        side = [a[s[main & (n[s, :2] @ h * g > 0)]].sum() for g in (1, -1)]
        if n[big, 2] >= STEEP or a[s[main]].sum() < 0.9 * a[s].sum() or min(side) < 0.15 * max(side):
            continue
        Q = P[s[main]].reshape(-1, 3)
        r = Q[:, 2].max()
        tan = np.sqrt(1 / n[big, 2] ** 2 - 1)
        top = Q[Q[:, 2] > r - 0.05]
        c = top[:, :2].mean(0)
        reach = np.abs((Q[:, :2] - c) @ h).max()
        if tan * reach < RISE:
            continue
        foot = shapely.union_all(shapely.make_valid(shapely.polygons(P[s[main]][:, :, :2]).tolist())).buffer(0.05)
        out.append(Gable(c, h, reach, r - tan * reach, r, foot))
    return out


def press(V, N, T, M, g, goes, whole):
    """Presses the gable g in one mesh (level coordinates). goes: triangles that go when they are above the new roof (windows);
    whole: all of the mesh hangs on the walls (case_auto, details). (V, N, triangles that stay)"""
    c = V[T].mean(1)
    top = V[T][:, :, 2].max(1)
    near = np.flatnonzero((top > g.e + 0.02) & (np.abs(c[:, :2] - g.c).max(1) < 60))
    if not len(near):
        return V, N, np.ones(len(T), bool)
    corners = V[T[near]].reshape(-1, 3)
    inside = shapely.contains_xy(g.wide, corners[:, 0], corners[:, 1]).reshape(-1, 3).all(1)
    stay = np.ones(len(T), bool)
    under = (corners[:, 2] < g.old(corners) + 0.6).reshape(-1, 3).all(1)
    high = (corners[:, 2] > g.new(corners) + (0.35 if whole else 0.05)).reshape(-1, 3).any(1)      # (gutters stay)
    mid = c[near]
    if whole:                                   # chimneys and aerials stood on the ridge
        out = inside & high & (mid[:, 2] < g.old(mid) + 2.5)
    else:
        out = inside & high & under & goes[near]
    stay[near[out]] = False
    if not whole:
        v = np.unique(T[near[inside & under & ~out]])
        v = v[V[v, 2] > g.e]
        V, N = V.copy(), N.copy()
        V[v, 2] = g.e + (V[v, 2] - g.e) * g.k
        m = N[v] / (1, 1, g.k)
        N[v] = m / np.maximum(np.linalg.norm(m, axis=1), 1e-9)[:, None]
    return V, N, stay


def wanted(V, T, g):
    """Is the gable one that a tree made? Towers, belfries and gables of villas are not."""
    wall = g.e - foot_z(V, T, g)
    return g.foot.area >= MIN_AREA and wall < MAX_WALL and (wall >= MIN_WALL or (g.r - g.e) / g.h > NO_ROOF)


def foot_z(V, T, g):
    """The lowest point of the walls under the gable."""
    P = V[T].reshape(-1, 3)
    P = P[np.abs(P[:, :2] - g.c).max(1) < 60]
    in_ = shapely.contains_xy(g.foot, P[:, 0], P[:, 1])
    return P[in_, 2].min() if in_.any() else g.e
