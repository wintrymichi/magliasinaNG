"""v3.6: the pavements lie level with their road (a finishing step of build_level.py, FINISH; alone:
python pavements.py ROOT [REPORT]; on a build and on a released level).

michi's screenshot 5 of 2026-12-24 (3480,5125): triangles standing between two roads one above the other. The heights of
the network are made cell by cell from the nearest line, and relaxed where two of them meet: a pavement between two roads, or
between a road and a wall, the lake, the railway, had its kerb at the height of its road and its other side up to 2-4 m
higher or lower, a ramp of 30-70 degrees instead of a pavement, and where the nearest line changed from vertex to vertex a
row of teeth. In v3.5 that is 4,900 m2 in 950 places: the Cantonale along the lake and over the railway, Pura, Astano.

A pavement belongs to the road it touches. For every vertex of a pavement near a steep face the new height is that of
the nearest point of that road's edge plus the kerb. Where it touches two roads at different heights one of them gets the
whole stretch: the one that leaves the least steep faces and moves the least. Under the cap of a wall the pavement stays
under it. What hangs on the pavement goes with it (road_humps.Lift): a kerb that stands over a lower road becomes the wall
down to it, the skirt of a higher road and the foot of a wall behind go down to the pavement, the lamps and signs on it
move with it, and the terrain is kept under it. The picture of a face that lay on a ramp and is level now, or upright, is
laid on again (the network lays it on from above, on a steep face from the side)."""
import json, sys, time
from types import SimpleNamespace
import numpy as np
from scipy.sparse import coo_matrix, csr_matrix
from scipy.sparse.csgraph import breadth_first_order, connected_components, maximum_flow
from scipy.spatial import cKDTree
import bng
from config import LEVEL_NAME, ZONE
from level_shapes import (COLLISION, LevelShapes, New, Terrain, mended, moved, normals_of, on_faces, pairs, texture_goes_on,
                          write_files)
from road_humps import GROUP, SAME, Lift, Mesh, _faces_uv, _planar, cap_terrain

PAVEMENTS = "roads/sidewalks"
TOP = "mp_sidewalk"
TRACKS = ("mp_road_dirt", "mp_road_gravel")    # no pavement belongs to them
KERB = 0.12            # m over the road (sidewalks.KERB_H)
STEEP = 0.36           # slope of a face (20 degrees) no pavement beside a road has
OFF = 0.08             # m from its road's height plus the kerb: out of place
REACH = 10.0           # m from the edge of the road: further away a pavement goes its own way ...
FADE = 7.0             # ... and from here on it follows the road less and less
GAPS = (0.12, 0.3, 0.5, 0.7)       # m beyond the edge of the road: a pavement this near touches it
LEVELS = 0.3, 0.15     # m, and m per m between them: two edges further apart in height are two roads
FOOT = 0.3             # m: a wall behind a pavement starts this far under it
BESIDE = 1.5           # m: the top of a wall this near a raised pavement and lower than it is raised to it ...
COPING = 0.05          # ... and this much more: a stone edge, not two surfaces showing through each other
BEHIND = 0.6           # m: a kerb this near a wall as high as the pavement is behind its stones
ROUNDS = 8
OWN_RUN = 12.0         # m: a street that runs on a pavement for this long has it for its carriageway ...
OWN_DZ = 0.4           # ... at its own height, this much more or less ...
OWN_SIDE = 1.5         # ... and up to this far beyond its edge
SUNK = 0.03            # m under its road: such a pavement comes up even when it is level (`flat`) ...
TALL = 0.35            # ... and one this much higher than a kerb comes down (up to there: the walkways of bridges)
OTHER = 2.6             # m: ... but not further than this
KEEP = 0.3             # m: a pavement that moves further leaves the corners it shares with the asphalt where they are
LOWEST = 0.5           # m under the old pavement: a lower wall is another wall
WALLS = ("walls",)
FALL = 0.03, 0.03, 3.0, 0.3        # m, m per m, m, m per m: how far a pavement may lie over or under its kerb: so much, more with every metre from it, and
                                   # from here on it soon goes its own way
MEETS = 0.3, 1.5       # m from a yard or a path: up to here the pavement stays at its height, from there on it is a pavement only
PICTURE = 0.25         # repeats of TOP's picture per metre: a face with less than half or more than twice as many is wrong


def pavement_faces(L):
    """The top faces of the pavements (k, 3, 3). sidewalks.py took them out of the road shapes and laid them on kerbs, but
    left the steepest there, on the asphalt: they count at the height of the pavement they touch. Also the corners of those
    as they are (n, 3), and how far each lies under the pavement (n,)."""
    top, left = [np.zeros((0, 3, 3))], [np.zeros((0, 3, 3))]
    for s in L.shapes:
        if s.group == PAVEMENTS or s.group == GROUP and TOP in L.materials(s):
            for _, t in L.tris(s, lambda m: m == TOP):
                n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
                (top if s.group == PAVEMENTS else left).append(t[n[:, 2] > 0.02 * np.linalg.norm(n, axis=1)])
    top, W = np.concatenate(top), np.concatenate(left).reshape(-1, 3)
    rise = np.zeros(len(W))
    if len(top) and len(W):
        V = top.reshape(-1, 3)
        d, i = cKDTree(V[:, :2]).query(W[:, :2], k=24, distance_upper_bound=SAME)
        up = np.where(np.isfinite(d), V[np.where(np.isfinite(d), i, 0), 2] - W[:, 2:3], np.inf)
        up[(up < -0.02) | (up > KERB + 0.03)] = np.inf
        up = up.min(1)
        k = np.isfinite(up)
        if k.any():                                                # a corner no pavement touches: like the nearest one
            d, i = cKDTree(W[k]).query(W, distance_upper_bound=4.0)
            rise = np.where(np.isfinite(d), np.append(up[k], 0)[i], 0)
    return np.concatenate([top, (W + rise[:, None] * [0, 0, 1]).reshape(-1, 3, 3)]), W, rise


def whole(P):
    """The mesh of the pavements P with its .twins and the piece every vertex belongs to (.comp)."""
    M = Mesh(P, np.ones(len(P), bool))
    M.twins = twins(M)
    i, j = np.concatenate([M.E, M.twins]).T
    M.comp = connected_components(coo_matrix((np.ones(len(i), bool), (i, j)), shape=(len(M.V),) * 2), directed=False)[1]
    return M


def twins(M):
    """Pairs of vertices of M at one place of the map at different heights: two pieces of pavement with a step between."""
    p = cKDTree(M.V[:, :2]).query_pairs(SAME, output_type="ndarray")
    d = np.abs(M.V[p[:, 0], 2] - M.V[p[:, 1], 2])
    return p[(d > 0.01) & (d < 6)]


def road_faces(L, P):
    """The top faces of the carriageways near the points P, and all the top faces of roads and yards there."""
    tree = cKDTree(P[::3, :2])
    lo, hi = P.min(0)[:2] - 12, P.max(0)[:2] + 12
    road, other = [np.zeros((0, 3, 3))], [np.zeros((0, 3, 3))]
    for s in L.shapes:
        b = L.bounds(s) if s.group == GROUP else None
        if b is None or (b[0][:2] > hi).any() or (b[1][:2] < lo).any():
            continue
        for mat, V, T, U in _faces_uv(L.zi.read(s.file), s.file):
            if mat.startswith(("mp_wear", "mp_road_wall", "mp_bridge_parapet", "mp_sidewalk", "mp_far")) or not len(T):
                continue
            p = s.world(V)[T]
            p = p[np.isfinite(tree.query(p.mean(1)[:, :2], distance_upper_bound=12.0)[0])]
            n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
            up = n[:, 2] > 0.3 * np.linalg.norm(n, axis=1)
            other.append(p[up])
            if mat.startswith("mp_road_") and not mat.startswith(TRACKS):
                u = U[np.isfinite(tree.query(s.world(V)[T].mean(1)[:, :2], distance_upper_bound=12.0)[0])]
                road.append(p[up & _planar(p, u)])
    return np.concatenate(road), np.concatenate(other)


def contacts(M, R):
    """Samples of the edges of the roads R that a pavement of the mesh M touches: places (n, 3) and its component."""
    e = R.rim_edges
    a, b = R.V[e[:, 0]], R.V[e[:, 1]]
    ln = np.linalg.norm(b[:, :2] - a[:, :2], axis=1)
    n = np.maximum(np.ceil(ln / 0.25), 1).astype(np.int64)
    r = np.repeat(np.arange(len(e)), n)
    f = (np.arange(len(r)) - np.repeat(np.cumsum(n) - n, n) + 0.5) / n[r]
    S = a[r] + f[:, None] * (b[r] - a[r])
    u = (b - a)[r, :2] / np.maximum(ln[r], 1e-9)[:, None]
    u = np.stack([u[:, 1], -u[:, 0]], 1)
    T = M.V[M.F]
    comp = np.full(len(S), -1, np.int64)
    for g in GAPS:
        for sg in (1, -1):
            k = np.flatnonzero(comp < 0)
            # of the faces over that place the one nearest in height
            p, t = pairs(np.c_[S[k, :2] + sg * g * u[k], S[k, 2]], T, 0.0)
            o = np.lexsort((np.abs(T[t, :, 2].mean(1) - S[k[p], 2]), p))
            p, t = p[o], t[o]
            first = np.r_[True, p[1:] != p[:-1]] if len(p) else np.zeros(0, bool)
            comp[k[p[first]]] = M.comp[M.F[t[first], 0]]
    return S[comp >= 0], comp[comp >= 0]


def references(M, S, comp):
    """For every vertex of M the height of the road it follows (nan: none near), a second one at another level (nan:
    none), and how far the first is."""
    n = len(M.V)
    z1, z2, dist = np.full(n, np.nan), np.full(n, np.nan), np.full(n, np.inf)
    far = 1000.0                                                   # components lie on floors of their own
    tree = cKDTree(np.c_[S[:, :2], comp * far])
    D, J = tree.query(np.c_[M.V[:, :2], M.comp * far], k=64, distance_upper_bound=REACH)
    ok = np.isfinite(D)
    J = np.where(ok, J, 0)
    has = ok[:, 0]
    z1[has], dist[has] = S[J[has, 0], 2], D[has, 0]
    d = np.linalg.norm(S[J][:, :, :2] - S[J[:, 0]][:, None, :2], axis=2)
    o = ok & (np.abs(S[J][:, :, 2] - S[J[:, 0], 2][:, None]) > LEVELS[0] + LEVELS[1] * d)
    k = o.argmax(1)
    two = o.any(1)
    z2[two] = S[J[two, k[two]], 2]
    return z1, z2, dist


def ai_roads(L):
    """The AI roads of the level: (n, 4) nodes x, y, z, width of each."""
    f = f"{L.lv}/main/MissionGroup/AIRoads/items.level.json"
    if f not in L.zi.NameToInfo:
        return []
    rows = [json.loads(ln) for ln in L.zi.read(f).decode("utf-8").splitlines() if ln.strip()]
    return [np.array(o["nodes"], np.float64) for o in rows if o.get("class") == "DecalRoad" and len(o.get("nodes") or ()) > 1]


def own_street(M, roads):
    """The vertices of M under a street of their own. The survey calls the cycle road beside the underpass of Riazzino a pavement
    (ti_0_2, 928, 20408): it runs 2 m over the main road, on the wall, and was let down to it, over 80 m, with its street in the air."""
    own = np.zeros(len(M.V), bool)
    T, tree = M.V[M.F], cKDTree(M.V[:, :2])
    lo, hi = M.V.min(0)[:2], M.V.max(0)[:2]
    lines = []
    for q in roads:
        if (q[:, :2].max(0) < lo).any() or (q[:, :2].min(0) > hi).any():
            continue
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q[:, :2], axis=0), axis=1))]
        if s[-1] >= OWN_RUN:
            lines.append(np.stack([np.interp(np.arange(0.0, s[-1], 1.0), s, q[:, i]) for i in range(4)], 1))
    if not lines:
        return own
    # (all roads in one go: road by road the faces of all pavements were gone through again for each, minutes in Lugano)
    over = on_faces(np.concatenate(lines)[:, :3], T, -OWN_DZ, OWN_DZ)[0] >= 0
    for p, on in zip(lines, np.split(over, np.cumsum([len(p) for p in lines])[:-1])):
        cut = np.flatnonzero(np.diff(np.r_[0, on.astype(np.int8), 0]))
        for a, b in zip(cut[::2], cut[1::2]):
            if b - a < OWN_RUN:
                continue
            for c, near in zip(p[a:b], tree.query_ball_point(p[a:b, :2], p[a:b, 3] / 2 + OWN_SIDE)):
                near = np.asarray(near, np.int64)
                own[near[np.abs(M.V[near, 2] - c[2]) < OWN_DZ]] = True
    return own


def slopes(M, z, f=None):
    return np.linalg.norm(M.gradients(z, f), axis=1)


def sampled(T, step=0.7):
    """Points on the edges of the faces T (k, 3, 3), at most `step` m apart."""
    a, b = T.reshape(-1, 3), T[:, [1, 2, 0]].reshape(-1, 3)
    n = np.maximum(np.ceil(np.linalg.norm((b - a)[:, :2], axis=1) / step), 1).astype(np.int64)
    r = np.repeat(np.arange(len(a)), n)
    f = (np.arange(len(r)) - np.repeat(np.cumsum(n) - n, n)) / n[r]
    return a[r] + f[:, None] * (b - a)[r]


def humps(M, z, z1, z2, dist, own, yards):
    """The heights z of the vertices of M without the humps and hollows beside walls (michi's picture of Lugano, 2026-12-31: (6274, 2041), 0.3 m up and
    down over a pavement 2 m wide). The survey's ground beside a wall is partly the wall's: a pavement keeps to the height of its own kerb there, with a fall of
    3 %. yards: a tree of the places of yards and paths, whose height it keeps."""
    one = np.isfinite(z1) & ~np.isfinite(z2) & (~own if own is not None else True)
    edge = np.flatnonzero(one & (dist < 0.35))
    if not len(edge):
        return z
    far = 1000.0                                                   # components lie on floors of their own
    d, i = cKDTree(np.c_[M.V[edge, :2], M.comp[edge] * far]).query(np.c_[M.V[:, :2], M.comp * far], k=3, distance_upper_bound=8.0)
    off = np.r_[z[edge] - z1[edge], np.nan][np.minimum(i, len(edge))]
    ok = one & np.isfinite(d[:, 0]) & (dist >= 0.35)
    off = np.nanmedian(np.where(ok[:, None], off, 0.0), axis=1)
    lim = FALL[0] + FALL[1] * np.minimum(dist, FALL[2]) + FALL[3] * np.maximum(dist - FALL[2], 0)
    if yards is not None:
        y = np.minimum(yards.query(M.V[:, :2], distance_upper_bound=MEETS[1])[0], MEETS[1])
        lim = np.where(y < MEETS[0], np.inf, lim + 0.3 * (MEETS[1] - y))
    ok &= (np.abs(off - KERB) < 0.1) & np.isfinite(lim)
    to = np.where(ok, z1 + off, z)
    ok &= np.abs(z - to) < 0.8                                     # more is a ramp, stairs, the street behind
    return np.where(ok, np.clip(z, to - np.where(ok, lim, 0), to + np.where(ok, lim, 0)), z)


def level_heights(M, S, comp, own=None, flat=False, yards=None):
    """The new heights of the vertices of the pavements M; those of `own` (own_street) stay. flat: only the
    stretches that lie under their road, or too high over it for a kerb (SUNK, TALL)."""
    z0 = M.V[:, 2]
    z1, z2, dist = references(M, S, comp)
    w = np.clip((REACH - dist) / (REACH - FADE), 0, 1)
    if own is not None:
        w[own] = 0.0
    want = lambda z: np.where(np.isfinite(z), z0 + (z + KERB - z0) * w, z0)
    new = want(z1)
    # two roads: which vertex goes to which, by the least cut (the wall between the two levels, in m2, and the earth moved)
    two = np.flatnonzero(np.isfinite(z2))
    up, dn = want(np.fmax(z1, z2)), want(np.fmin(z1, z2))
    chosen = {"upper": 0, "lower": 0}
    if len(two):
        num = np.full(len(z0), -1, np.int64)
        num[two] = np.arange(len(two))
        d = np.linalg.norm(M.V[M.E[:, 0], :2] - M.V[M.E[:, 1], :2], axis=1)
        E = np.concatenate([M.E, M.twins])
        d = np.r_[d, np.zeros(len(M.twins))]
        width = np.r_[M.A[M.EF].sum(1) / 3 / np.maximum(d[:len(M.E)], 0.05), np.ones(len(M.twins))]
        keep = (num[E] >= 0).any(1)
        E, d, width = E[keep], d[keep], width[keep]
        step = lambda a, b: width * np.maximum(np.abs(a - b) - STEEP * d, 0)
        i, j = E.T
        cu, cl = (0.2 * M.share[two] * np.abs(h[two] - z0[two]) for h in (up, dn))
        for a, b in ((i, j), (j, i)):                              # a neighbour with one road only
            k = (num[a] >= 0) & (num[b] < 0)
            cu += np.bincount(num[a[k]], step(up[a], new[b])[k], len(two))
            cl += np.bincount(num[a[k]], step(dn[a], new[b])[k], len(two))
        k = (num[i] >= 0) & (num[j] >= 0)
        w = np.maximum(step(up[i], dn[j]), step(dn[i], up[j]))[k]
        n, q = len(two), 1000.0
        S_, T_ = n, n + 1
        a, b = num[i[k]], num[j[k]]
        one = np.arange(n)
        cap = np.round(np.r_[w, w, cl, cu] * q).astype(np.int32)
        G = csr_matrix((cap, (np.r_[a, b, np.full(n, S_), one], np.r_[b, a, one, np.full(n, T_)])), shape=(n + 2,) * 2)
        flow = maximum_flow(G, S_, T_).flow
        rest = (G - flow).tocsr()
        rest.data[rest.data < 0] = 0
        rest.eliminate_zeros()
        side = np.zeros(n + 2, bool)
        side[breadth_first_order(rest, S_, return_predecessors=False)] = True
        high = side[:n]
        new[two] = np.where(high, up[two], dn[two])
        chosen = {"upper": int(high.sum()), "lower": int((~high).sum())}
    # only the stretches with a steep face or a step, and only what is out of place
    dev = np.abs(new - z0) > OFF
    steep = slopes(M, z0) > STEEP
    E = np.concatenate([M.E, M.twins])
    i, j = E[dev[E].all(1)].T
    n, lab = connected_components(coo_matrix((np.ones(len(i), bool), (i, j)), shape=(len(z0),) * 2), directed=False)
    bad = np.zeros(n, bool)
    v = np.r_[M.F[steep].ravel(), M.twins.ravel()]
    bad[lab[v[dev[v]]]] = True
    if flat:                                                       # those with a steep face have had their turn
        bad[:] = False
        d = new - z0
        far = np.zeros(n, bool)                                    # a road on another floor
        far[lab[np.abs(d) > OTHER]] = True
        bad[lab[dev & (dist < 0.3) & ((d > KERB + SUNK) | (d < -TALL))]] = True
        bad &= ~far
    use = dev & bad[lab]
    new, r = np.where(use, new, z0), {"two_levels": chosen, "groups": int(len(np.unique(lab[use])))}
    if flat:
        z = humps(M, new, z1, z2, dist, own, yards)
        r["humps"] = int((np.abs(z - new) > 0.01).sum())
        r["humps_m2"] = round(float(M.A[(np.abs(z - new) > 0.03)[M.F].any(1)].sum()))
        new = z
    return new, r


class PavementLift(Lift):
    """Lift for the pavements: the roads and yards beside them stay, the walls behind get a deeper foot."""

    def __init__(self, M, dz, fixed, left, rise):
        super().__init__(M, dz)
        # the pavement faces left in the road shapes go up to the others
        self.left = left
        i = self.tree.query(left + rise[:, None] * [0, 0, 1])[1] if len(left) else np.zeros(0, np.int64)
        self.left_dz, self.left_n = dz[i] + rise, self.N[i]
        self.left_tree = cKDTree(left) if len(left) else None
        self.fixed = cKDTree(fixed)
        self.lay = cKDTree(M.V - [0, 0, KERB])                     # where the pavement was before it got kerbs: skirts
        z = M.V[:, 2]
        self.low, self.high = ((cKDTree(M.V[k, :2]), z[k], (z + dz)[k]) if k.any() else None for k in (dz < -0.02, dz > 0.05))
        self.stones = None

    def touches(self, b):
        k = self.left_dz != 0
        return super().touches(b) or b is not None and bool(
            ((self.left[k] >= b[0] - 0.1) & (self.left[k] <= b[1] + 0.1)).all(1).any())

    def walls(self, T):
        """The walls T (k, 3, 3), as they will be: where one of them reaches the pavement no kerb is needed."""
        T = T + np.c_[np.zeros((3 * len(T), 2)), self.wall(T.reshape(-1, 3))].reshape(-1, 3, 3)
        n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        T = T[np.abs(n[:, 2]) < 0.5 * np.linalg.norm(n, axis=1)]
        a, d = T.reshape(-1, 3), (T[:, [1, 2, 0]] - T).reshape(-1, 3)
        ln = np.linalg.norm(d[:, :2], axis=1)
        k = ln > np.abs(d[:, 2])                                   # the edges along the wall
        a, d, m = a[k], d[k], np.ceil(ln[k] / 0.25).astype(np.int64) + 1
        r = np.repeat(np.arange(len(a)), m)
        f = (np.arange(len(r)) - np.repeat(np.cumsum(m) - m, m)) / (m[r] - 1)
        P = a[r] + f[:, None] * d[r]
        if len(P):
            self.stones = cKDTree(P[:, :2]), P[:, 2]

    def at(self, W, roads=False):
        """(dz, new normals (nan: as they are)) of the points W of a shape; roads: of a road shape."""
        dz, N = super().at(W, False)
        d, i = self.lay.query(W, distance_upper_bound=SAME)
        k = np.flatnonzero(np.isfinite(d))
        dz[k] = self.dz[i[k]]
        if self.stones is not None:                                # the lower corners of kerbs and skirts stay ...
            d, i = self.plan.query(W[:, :2], k=4, distance_upper_bound=SAME)
            i = np.where(np.isfinite(d), i, 0)
            up = self.dz[self.mv[i]]
            over = self.M.V[self.mv[i], 2] - W[:, 2:3]
            top = np.where(np.isfinite(d) & (up > 0.05) & (over > 0.02) & (over < 1.0), over + up, 0).max(1)
            k = np.flatnonzero(top)
            tree, z = self.stones
            d, i = tree.query(W[k, :2], k=12, distance_upper_bound=BEHIND)
            i = np.where(np.isfinite(d), i, 0)
            k = k[(np.isfinite(d) & (z[i] > (W[k, 2] + top[k])[:, None] - 0.03)).any(1)]
            dz[k] = top[k] - 0.01                                  # ... unless a wall is there: nothing beside its stones
        k = np.flatnonzero(dz)
        d, _ = self.fixed.query(W[k], distance_upper_bound=SAME)
        dz[k[np.isfinite(d)]] = 0
        N[k[np.isfinite(d)]] = np.nan
        if roads:
            N[:] = np.nan
            if self.left_tree is not None:
                d, i = self.left_tree.query(W, distance_upper_bound=SAME)
                k = np.flatnonzero(np.isfinite(d))
                if ZONE and len(k):             # a corner of the asphalt too: the carriageway does not go down with the pavement
                    far = np.abs(self.left_dz[i[k]]) > KEEP
                    k = k[~(far & np.isfinite(self.fixed.query(W[k], distance_upper_bound=SAME)[0]))]
                dz[k], N[k] = self.left_dz[i[k]], self.left_n[i[k]]
        return dz, N

    def wall(self, W):
        """dz of the corners of a wall: its foot goes FOOT m under a pavement that went down beside it, and the top of one that
        ended under a pavement that went up comes up to it (the stones go on instead of a kerb metres high)."""
        dz = np.zeros(len(W))
        if not len(W):                   # a zone without walls (ti_2_0)
            return dz
        if self.low is not None:
            tree, was, now = self.low
            d, i = tree.query(W[:, :2], k=4, distance_upper_bound=1.0)
            i = np.where(np.isfinite(d), i, 0)
            ok = np.isfinite(d) & (W[:, 2:3] < was[i] + 0.35) & (W[:, 2:3] > now[i] - FOOT)
            dz = np.minimum(np.where(ok, now[i] - FOOT - W[:, 2:3], 0).min(1), 0)
        if self.high is not None:
            tree, was, now = self.high
            d, i = tree.query(W[:, :2], k=4, distance_upper_bound=BESIDE)
            i = np.where(np.isfinite(d), i, 0)
            ok = np.isfinite(d) & (W[:, 2:3] > was[i] - LOWEST) & (W[:, 2:3] < now[i] + COPING)
            # only the highest corner at a place
            key = np.round(W[:, :2] * 200).astype(np.int64) @ np.array([1, 10_000_019])
            _, g = np.unique(key, return_inverse=True)
            top = np.full(g.max() + 1, -np.inf)
            np.maximum.at(top, g, W[:, 2])
            ok &= (W[:, 2] > top[g] - 0.02)[:, None]
            k = ok.any(1)
            w = np.where(ok, 1 / (d + 0.05) ** 2, 0)[k]
            dz[k] = (w * (now[i[k]] + COPING)).sum(1) / w.sum(1) - W[k, 2]
        return dz


def picture_again(W, T, M, N, U):
    """The faces T (k, 3) of a mesh (W, N, U: its vertices, materials M) with the picture of a pavement drawn out or
    squeezed: (which (k,) bool, New with it laid on again), None: no such faces."""
    q, u = W[T], U[T].astype(np.float64)
    n = normals_of(q)
    a = np.linalg.norm(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), axis=1)
    e, f = u[:, 1] - u[:, 0], u[:, 2] - u[:, 0]
    rate = np.sqrt(np.abs(e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0]) / np.maximum(a, 1e-9))
    top = (M == TOP) & (a > 1e-4)
    bad = top & ((rate < PICTURE / 2) | (rate > PICTURE * 2))
    if not bad.any():
        return None
    # u = x * PICTURE + shift, v = -y * PICTURE + shift (in a .dae: +y), as on the good level faces round there
    g = T[top & ~bad & (n[:, 2] > 0.9)].ravel()
    shift, sign = np.zeros(2), -1
    if len(g):
        v = [U[g, 1] - s * W[g, 1] * PICTURE for s in (-1, 1)]
        sign = -1 if np.ptp(v[0]) <= np.ptp(v[1]) else 1
        shift = np.median(np.c_[U[g, 0] - W[g, 0] * PICTURE, v[(sign + 1) // 2]], 0)
    q, n = q[bad], n[bad]
    steep = (np.abs(n[:, 2]) < 0.5)[:, None]
    side = (np.abs(n[:, 0]) > np.abs(n[:, 1]))[:, None]
    uv = np.stack([np.where(steep & side, q[..., 1], q[..., 0]), sign * np.where(steep, q[..., 2], q[..., 1])], -1) * PICTURE + shift
    k = len(q)
    return bad, New(T[bad].ravel(), q.reshape(-1, 3), np.where(steep[..., None], n[:, None], N[T[bad]]).reshape(-1, 3),
                    uv.reshape(-1, 2), np.arange(3 * k).reshape(-1, 3), np.flatnonzero(bad), 3)


def standing(L, lift):
    """The rows of the scene and of the stream whose object stands on a moved pavement: {file: new bytes}, how many."""
    lo, hi = lift.box
    pre = f"{L.lv}/main/MissionGroup/"
    kinds = ("TSStatic", "SpotLight", "PointLight", "Prefab")
    files, at = {}, []

    def take(name, i, p, turned):
        """An object with a place of its own (a tile of merged shapes stands on whole metres and is not turned)."""
        if p and lo[0] < p[0] < hi[0] and lo[1] < p[1] < hi[1] and (turned or not np.allclose(p[:2], np.round(p[:2]))):
            at.append((name, i, p))
    for name in L.zi.NameToInfo:
        if name.startswith(pre) and name.endswith("items.level.json"):
            files[name] = [json.loads(ln) for ln in L.zi.read(name).decode("utf-8").splitlines() if ln.strip()]
            for i, o in enumerate(files[name]):
                if o.get("class") in kinds:
                    take(name, i, o.get("position"), o.get("rotationMatrix") is not None)
    for name in L.tiles:
        files[name] = json.loads(L.zi.read(name))
        for i, e in enumerate(files[name]):
            take(name, i, e.get("p"), e.get("m") is not None)
    if not at:
        return {}, 0
    f, w, _ = on_faces(np.array([p for _, _, p in at], np.float64), lift.T, -0.3, 0.4, 0.05)
    d = np.where(f >= 0, (lift.dz[lift.M.F[lift.f[f]]] * np.clip(w, 0, 1)).sum(1), 0)
    hit = set()
    for (name, i, p), v in zip(at, d):
        if abs(v) > 0.01:
            p[2] = round(p[2] + float(v), 4)                       # (the list is the row's own)
            hit.add(name)
    out = {}
    for name in hit:
        rows = files[name]
        out[name] = (json.dumps(rows, separators=(",", ":")) if name in L.tiles else "".join(
            json.dumps(o, separators=(",", ":")) + "\n" for o in rows)).encode("utf-8")
    return out, int((np.abs(d) > 0.01).sum())


def pavements_step(root, report=None, flat=False):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    L = LevelShapes(zi, lv)
    P, left, rise = pavement_faces(L)
    rep = {"faces": len(P)}
    if not len(P):
        print("pavements: none here", flush=True)
        return rep
    M = whole(P)
    road, other = road_faces(L, M.V)
    R = Mesh(road, np.ones(len(road), bool))
    z, now, rep["rounds"] = M.V[:, 2].copy(), M, []
    roads = ai_roads(L) if ZONE else []
    yards = sampled(other)
    yards = yards[cKDTree(road.reshape(-1, 3)).query(yards, distance_upper_bound=0.02)[0] > 0.02] if flat and len(road) else yards[:0]
    yards = cKDTree(yards[:, :2]) if len(yards) else None
    for _ in range(1 if flat else ROUNDS):
        # (levelled, two pieces become one: what is left is looked at again as it is now)
        new, r = level_heights(now, *contacts(now, R), own_street(now, roads) if roads else None, flat, yards)
        d = np.where(np.abs(new - now.V[:, 2]) < 0.01, 0, new - now.V[:, 2])
        z += d[cKDTree(now.V).query(np.c_[M.V[:, :2], z])[1]]
        r["moved"] = int((d != 0).sum())
        rep["rounds"].append(r)
        if r["moved"] < 20:
            break
        now = whole(np.c_[M.V[:, :2], z][M.F])
    dz = z - M.V[:, 2]
    dz[np.abs(dz) < 0.01] = 0
    s0, s1 = slopes(M, M.V[:, 2]), slopes(M, z)
    rep.update(steep_before=round(float(M.A[s0 > STEEP].sum())), steep_after=round(float(M.A[s1 > STEEP].sum())),
               moved=int((dz != 0).sum()), up=round(float(dz.max(initial=0)), 2), down=round(float(-dz.min(initial=0)), 2))
    k = np.flatnonzero(s1 > STEEP)
    k = k[np.argsort(-M.A[k] * s1[k])][:40]
    rep["left"] = [np.round([*M.V[M.F[f]].mean(0), M.A[f], s1[f]], 2).tolist() for f in k]
    if rep["moved"]:
        out = {}
        lift = PavementLift(M, dz, other.reshape(-1, 3), left, rise)
        rep.update(files=0, corners=0, wall_files=0, pictures=0)
        shapes = [s for s in L.shapes + L.others if s.group.split("/")[0] in ("roads",) + WALLS and lift.touches(L.bounds(s))]
        lift.walls(np.concatenate([np.zeros((0, 3, 3))] + [
            t for s in shapes if s in L.shapes and s.group in WALLS for _, t in L.tris(s)]))
        for s in shapes:
            g = s.group.split("/")[0]

            def change(W, finest, N, U):
                if g in WALLS:
                    d, n = lift.wall(W), None
                else:
                    d, n = lift.at(W, s.group == GROUP)
                rep["corners"] += int((d != 0).sum())
                new = uv = None
                if N is not None and n is not None:
                    k = np.isfinite(n[:, 0]) & (N[:, 2] > 0.02)
                    if k.any():
                        new = np.where(k[:, None], n, N)
                if U is not None and N is not None:
                    uv = texture_goes_on(W, N, U, d)
                return d, new, uv
            data = moved(zi, s, change)
            if data is not None and TOP in L.materials(s) and not COLLISION.search(s.file):
                def again(W, T, M, finest, N, U):
                    r = picture_again(W, T, M, N, U)
                    if r is None:
                        return None
                    rep["pictures"] += int(r[0].sum()) if finest else 0
                    return np.zeros(len(W)), None, ~r[0], r[1]
                data = mended(SimpleNamespace(read=lambda name, data=data: data), s, again) or data
            if data is not None:
                out[s.file] = data
                rep["wall_files" if g in WALLS else "files"] += 1
        more, rep["objects"] = standing(L, lift)
        out.update(more)
        ter = Terrain(zi, lv)
        q = ter.q.copy()
        rep.update(cap_terrain(ter, q, lift.T, lift.T2))
        out[ter.name] = ter.file(q)
        write_files(zi, out)
    rep["seconds"] = round(time.time() - t0)
    print("pavements:", {k: v for k, v in rep.items() if k != "left"}, flush=True)
    if report:
        with open(report, "w") as f:
            json.dump(rep, f, indent=1)
    return rep


if __name__ == "__main__":
    pavements_step(*sys.argv[1:3])
