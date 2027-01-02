"""No ground through roads, tracks, floors and roofs, no blades of ground in front of walls, no lone spikes (2026-12-31).
Ticino zones only, on the finished level.

michi, 2026-12-30: "a Lugano certe cose sono mega buggate, anche tipo il terreno che salta fuori ogni tanto". Measured on the
published Lugano (ti_1_0): the ground came out of the asphalt in 24,000 places, of 1,300 roofs and of the tracks of the station (mounds up to
3 m), and 444 single vertices stood more than 1 m over everything round them. terrain_spikes and wall_teeth had run, but before one_ground,
which fits the ground again, and before the hand-made places, which bring floors of their own; some vertices they left alone
because a mesh was near. This step is the last that touches the ground, and looks at what is drawn in the end:

1. poke: where the ground stands over a floor (roads, pavements, islands, ballast, the hand-made places) or over a roof that is not
   wholly buried, the vertices under the floor go well below it, and those beside it only as far down as the plane through the
   others needs to meet the floor: the ground ends at the floor's edge, never in a ditch beside it.
2. blades: a square of the ground is 1.5 m wide, so between the low side and the high side of a wall a triangle rises in front of
   the wall. A foot sample in front of a face with the ground BLADE m over where the ground further out goes on to is lowered.
3. spikes: a vertex more than SPIKE m over the 3 x 3 opening of the ground and over its second highest neighbour goes down to it.

4. heaps: a roof under a heap of earth (a building site when the ground was measured) gets the ground round it without the heap.

The game cuts the squares along alternate diagonals, the Godot port all along the same one: the ground must be right for both, so
the higher of the two is looked at. The ground is only ever lowered. Local (blocks with a margin) and without chance, so two zones
get the same ground at their border where their meshes are the same. A second run finds little more to do and does no harm.
    python clean_ground.py LEVELROOT [--level ti_1_0] [--report x.json]"""
import argparse, json, os, re, time
import numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
import level_shapes as ls
import tilepool

CAP = "steep_bank"     # the material of that cap
CAP_UNDER, CAP_OVER, CAP_BESIDE = 0.06, 1.5, 0.5    # m it lies under a floor; higher over one is a hill; a corner beside the floor goes down at most
STEP = 0.375           # m between the points looked at (a quarter of a square)
SUB = 4
BLOCK, MARGIN = 192, 40     # squares: what a block writes, and what it sees round it
EPS, SEEN = 0.02, 0.01      # m the ground stays under a floor; more than this over one is seen
OVER = 1.0             # m: a floor this little over the ground hides it
DEEP = 4.5             # m: ground higher than this over a floor is a hill over a gallery ...
RIM = 1.5              # ... whose mouth is still looked at, so deep
INSIDE, EDGE = 0.4, 0.12    # m under a floor: a vertex with floor all round it, one near the edge
BURIED = 0.97          # of a roof under the ground: a garage under a garden, it stays
ROOF_EPS = 0.05
BLADE, BLADE_TOL = 0.35, 0.10
OUT = (0.12, 1.7, 3.2)      # m in front of a wall: the blade, the ground it should go on from, and that one's slope
WALL_NZ, WALL_H = 0.3, 0.4
HANGS = 4.0            # m a foot hangs over the ground: more is a balcony, a bridge, an upper wall
FOOT_CELL = 0.75       # m: cells in which the lowest point of the walls is their foot
SPIKE = 0.45
CLIFF = 6.0            # m between the neighbours of a vertex (1.5 m apart): from here it is a rock face
HEAP = 41              # squares (62 m): wider than a heap of earth
HEAP_ALL, HEAP_END = 10.0, 26.0     # m from a buried roof
HEAP_DEEP, HEAP_ROOF = 1.0, 150.0   # m of earth on a roof and m2 of roof under it that make one (a small roof in a steep slope is a terrace)
HEAP_WALLS = 0.1       # of the ground round it at the foot of a wall: more is a terraced garden
HOLD = 8               # squares round the foot of a wall that keep a bank to it
BANK = 0.6             # the ground beside a road falls no steeper to where the heap was
ON_GROUND = 0.5        # m a plant's foot may be off the ground and still stand on it
PASSES = 6
TURNS = 3
UP_NZ = 0.6
AREA = 0.3             # m2 of a face of a hand-made place or a house, at least, to be a floor or a roof
ROADS = ("roads/surfaces", "roads/sidewalks", "roads/islands", "roads/roundabouts")
NOT_PLACES = re.compile(r"props/(osm|street_life|shopfronts|delineators|direction_signs|cartelloni|motorway|photo_details|lake|shore|entrance_signs|"
                        r"radars|fuel|benzinai_auto|country_poles|street_lights|bus_shelters)$")
WALLS = ("walls", "buildings")
NOT_WALLS = ("buildings/relief", "buildings/details", "buildings/case_auto", "buildings/extras", "buildings/catene")


def kind(group):
    """What the faces of a scene group are to the ground: road, rail, place, house, wall or None."""
    if group.startswith(ROADS):
        return "road"
    if group == "railway":
        return "rail"
    if group == "walls":
        return "wall"
    if group == "buildings":
        return "house"
    return "place" if group.startswith("props/") and not NOT_PLACES.match(group) else None


def corners(u, v):
    """The corners and weights of the points u, v (in squares) on the game's split and on the other one: [(r (n, 3), c, w)] x 2;
    the first is the diagonal to the north-east."""
    c, r = np.floor(u).astype(np.int64), np.floor(v).astype(np.int64)
    f, g = u - c, v - r
    lo = f >= g
    ne = (np.stack([r, np.where(lo, r, r + 1), r + 1], 1), np.stack([c, np.where(lo, c + 1, c), c + 1], 1),
          np.stack([np.where(lo, 1 - f, 1 - g), np.where(lo, f - g, g - f), np.where(lo, g, f)], 1))
    lo = f + g <= 1
    nw = (np.stack([np.where(lo, r, r + 1), r, r + 1], 1), np.stack([np.where(lo, c, c + 1), c + 1, c], 1),
          np.stack([np.where(lo, 1 - f - g, f + g - 1), np.where(lo, f, 1 - g), np.where(lo, g, 1 - f)], 1))
    return ne, nw


def ground(H, cs):
    """The higher of the two splits at the points of corners()."""
    return np.maximum(*((H[r, c] * w).sum(1) for r, c, w in cs))


def press(H, cs, L, low, lean=0.0):
    """Lowers the high corners of H, each in proportion, until the ground at every point is at most L; never below low. True if changed."""
    done = False
    for _ in range(PASSES):
        cap = np.full(H.shape, np.inf)
        for r, c, w in cs:
            z = H[r, c]
            e = z - L[:, None]
            bad = (w * e).sum(1) > lean + 1e-4
            if not bad.any():
                continue
            e, w = e[bad], w[bad]
            up = np.where(e > 0, w * e, 0).sum(1)
            dn = -np.where(e <= 0, w * e, 0).sum(1)
            to = L[bad][:, None] + np.clip(dn / np.maximum(up, 1e-9), 0, 1)[:, None] * e
            m = (e > 0) & (w > 1e-3)
            np.minimum.at(cap, (r[bad][m], c[bad][m]), to[m])
        new = np.minimum(H, np.maximum(cap, low))
        if not (new < H - 1e-4).any():
            break
        H[:] = new
        done = True
    return done


def raster(T, x0, y0, n):
    """(cell, height) of the points of the block's fine grid (n x n, STEP) on the triangles T."""
    a = T - [x0, y0, 0]
    lo = np.clip(np.ceil(a[:, :, :2].min(1) / STEP - 0.5), 0, n).astype(np.int64)
    hi = np.clip(np.floor(a[:, :, :2].max(1) / STEP - 0.5), -1, n - 1).astype(np.int64)
    w = np.maximum(hi - lo + 1, 0)
    cnt = w[:, 0] * w[:, 1]
    k = np.repeat(np.arange(len(a)), cnt)
    i = np.arange(cnt.sum()) - np.repeat(np.cumsum(cnt) - cnt, cnt)
    ix, iy = lo[k, 0] + i % np.maximum(w[k, 0], 1), lo[k, 1] + i // np.maximum(w[k, 0], 1)
    e, f = a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]
    det = e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0]
    det = np.where(np.abs(det) < 1e-9, np.nan, det)[k]
    px, py = (ix + 0.5) * STEP - a[k, 0, 0], (iy + 0.5) * STEP - a[k, 0, 1]
    s, t = (px * f[k, 1] - py * f[k, 0]) / det, (e[k, 0] * py - e[k, 1] * px) / det
    ok = (s >= -1e-6) & (t >= -1e-6) & (s + t <= 1 + 1e-6)
    return (iy * n + ix)[ok], (a[k, 0, 2] + s * e[k, 2] + t * f[k, 2])[ok]


def seen_floor(cell, z, g, n):
    """The floor the ground g (n * n points) comes out of, by point: the highest one under it, nan where none is or one over it hides it."""
    F = np.full(n * n, -np.inf)
    over = z >= g[cell] - SEEN
    np.maximum.at(F, cell[~over], z[~over])
    hidden = np.zeros(n * n, bool)
    m = over & (z <= g[cell] + OVER)
    hidden[cell[m]] = True
    F[hidden | ~np.isfinite(F)] = np.nan
    return F


def poked(F, g, n):
    """The points where the ground comes out of the floor F, without the hills over galleries."""
    d = np.nan_to_num(g - F, nan=-1.0)
    bad = (d > SEEN).reshape(n, n)
    lab, k = ndi.label(bad, np.ones((3, 3)))
    if k:
        deep = np.zeros(k + 1, bool)
        deep[1:] = ndi.maximum(d.reshape(n, n), lab, np.arange(1, k + 1)) > DEEP
        bad &= ~(deep[lab] & (d.reshape(n, n) > RIM))
    return bad.ravel()


def lows(F, n, m):
    """How low the vertices (m x m) may go for a floor F (nan: none): well under it inside, a little near its edge, -inf... inf: not under it."""
    G = np.where(np.isfinite(F), F, np.inf).reshape(n, n)
    has = np.isfinite(F).reshape(n, n)
    small = ndi.minimum_filter(G, 2 * SUB + 1, mode="constant", cval=np.inf)
    full = ndi.minimum_filter(has.astype(np.uint8), 2 * SUB - 1, mode="constant", cval=0)
    near = ndi.minimum_filter(G, 2, mode="constant", cval=np.inf)
    hasv = ndi.minimum_filter(has.astype(np.uint8), 2, mode="constant", cval=0)
    i = np.minimum(np.arange(m) * SUB, n - 1)                       # the vertex lies between the cells i - 1 and i, as the 2-filter does
    ix = np.ix_(i, i)
    return np.where(full[ix] > 0, small[ix] - INSIDE, np.where(hasv[ix] > 0, near[ix] - EDGE, np.nan))


def push(H, bad, F, cs, n, low, eps):
    """Rule 1 for the points bad: H lowered in place."""
    m = H.shape[0]
    want = lows(np.where(np.isfinite(F), F, np.nan), n, m)
    use = np.zeros(H.shape, bool)
    q = np.flatnonzero(bad)
    sub = [(r[q], c[q], w[q]) for r, c, w in cs]
    for r, c, w in sub:
        use[r, c] = True
    ok = use & np.isfinite(want) & (want < H)
    H[ok] = np.maximum(want[ok], low)
    press(H, sub, F[q] - eps, low)


def spikes(H, F0):
    """Rule 3; F0: the lowest a vertex may go (under a floor's edge), nan: no floor. The number lowered."""
    cnt = 0
    for _ in range(PASSES):
        op = ndi.grey_opening(H, size=(3, 3))
        nb = np.sort(np.stack([np.roll(H, (a, b), (0, 1)) for a in (-1, 0, 1) for b in (-1, 0, 1) if a or b]), 0)
        rock = np.maximum(SPIKE, (nb[-1] - nb[0] - CLIFF) / 2)          # on a cliff the vertices of the rock itself stand out by metres
        hit = (H - op > rock) & (H - nb[-2] > rock * 0.6)
        hit[[0, -1]] = hit[:, [0, -1]] = False
        to = np.maximum(np.maximum(op, nb[3]), np.where(np.isfinite(F0), F0, -np.inf))
        hit &= to < H - 0.05
        if not hit.any():
            break
        cnt += int(hit.sum())
        H[hit] = to[hit]
    return cnt


def feet(T):
    """Points every half metre along the steep faces T: (x, y), the outward direction, the face's foot and top there."""
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    a = np.maximum(np.linalg.norm(n, axis=1), 1e-12)
    h = np.linalg.norm(n[:, :2], axis=1)
    zb, zt = T[:, :, 2].min(1), T[:, :, 2].max(1)
    ok = (np.abs(n[:, 2]) < WALL_NZ * a) & (zt - zb > WALL_H) & (h > 1e-6)
    T, o, zb, zt = T[ok], n[ok, :2] / h[ok, None], zb[ok], zt[ok]
    if not len(T):
        return np.zeros((0, 2)), np.zeros((0, 2)), np.zeros(0), np.zeros(0)
    along = np.stack([-o[:, 1], o[:, 0]], 1)
    s = (T[:, :, :2] * along[:, None]).sum(2)
    mid = T[:, :, :2].mean(1)
    lo, hi = s.min(1), s.max(1)
    k = np.clip(np.ceil((hi - lo) / 0.5), 1, 200).astype(np.int64)
    i = np.repeat(np.arange(len(T)), k)
    j = np.arange(k.sum()) - np.repeat(np.cumsum(k) - k, k)
    at = lo[i] + (hi - lo)[i] * (j + 0.5) / k[i]
    P = mid[i] + along[i] * (at - (mid * along).sum(1)[i])[:, None]
    return P, o[i], zb[i], zt[i]


def lowest_foot(P, zb, x0, y0, width):
    """The lowest point of the walls round each of the points P."""
    cell = np.floor((P - [x0, y0]) / FOOT_CELL).astype(np.int64)
    k = int(np.ceil(width / FOOT_CELL)) + 1
    foot = np.full((k, k), np.inf)
    np.minimum.at(foot, (cell[:, 1], cell[:, 0]), zb)
    return ndi.minimum_filter(foot, 3, mode="nearest")[cell[:, 1], cell[:, 0]]


def feet_back(H, H0, W, F0, x0, y0, sq):
    """The ground that went away under the foot of a wall comes back as high as it was or as the foot, but not into a floor (F0)."""
    P, o, zb, _ = W
    m = H.shape[0]
    q = (P + o * OUT[0] - [x0, y0]) / sq if len(P) else np.zeros((0, 2))
    ok = (q > 0.01).all(1) & (q < m - 1.01).all(1) & ((P > [x0, y0]).all(1) & (P < [x0 + (m - 1) * sq, y0 + (m - 1) * sq]).all(1) if len(P) else True)
    if not ok.any():
        return 0
    foot = lowest_foot(P[ok], zb[ok], x0, y0, m * sq)
    cs = corners(q[ok, 0], q[ok, 1])
    top = np.minimum(H0, np.where(np.isfinite(F0), F0, np.inf))
    n = 0
    for turn in range(PASSES):
        up = np.zeros(H.shape)
        for r, c, w in cs:
            g, was = (H[r, c] * w).sum(1), (H0[r, c] * w).sum(1)
            need = np.minimum(foot, was) - g
            bad = (need > 0.03) & (need < HANGS)
            n += 0 if turn else int(bad.sum())
            room = np.maximum(top[r, c] - H[r, c], 0) * w
            t = np.clip(need / np.maximum(room.sum(1), 1e-6), 0, 1)
            k = bad[:, None] & (w > 0.02)
            np.maximum.at(up, (r[k], c[k]), (t[:, None] * np.maximum(top[r, c] - H[r, c], 0))[k])
        if not up.any():
            break
        H += up
    return n


def blades(H, W, x0, y0, sq, low):
    """Rule 2: H lowered in place; the number of foot samples with a blade."""
    P, o, zb, zt = W
    m = H.shape[0]
    if not len(P):
        return 0
    Q = [(P + o * d - [x0, y0]) / sq for d in OUT]
    ok = np.all([(q > 0.01).all(1) & (q < m - 1.01).all(1) for q in Q], 0)
    P, zb, zt, Q = P[ok], zb[ok], zt[ok], [q[ok] for q in Q]
    if not len(P):
        return 0
    cs = [corners(q[:, 0], q[:, 1]) for q in Q]
    g0, g1, g2 = (ground(H, c) for c in cs)
    L = g1 + np.clip(g1 - g2, 0, 1.2) + BLADE_TOL
    bad = (g0 > L + BLADE) & (g0 > zb + 0.1) & (g0 < zt + 1.0) & (zt > L)
    if bad.any():
        # never under the wall's own foot: the ground there would show a gap below it (the round wall at 6795, -840)
        foot = lowest_foot(P, zb, x0, y0, m * sq)[bad]
        sub = [(r[bad], c[bad], w[bad]) for r, c, w in cs[0]]
        floor = np.full(H.shape, low)
        for r, c, w in sub:
            near = w > 0.05
            np.maximum.at(floor, (r[near], c[near]), np.broadcast_to(foot[:, None], r.shape)[near])
        press(H, sub, np.maximum(L[bad], foot), floor, BLADE * 0.4)
    return int(bad.sum())


def block(S, job):
    """The new heights of one block (rows r, columns c of its first vertex): (r, c, heights, counts) or None."""
    r, c = job
    ter, near = S["ter"], S["near"]
    r0, c0, r1, c1 = max(r - MARGIN, 0), max(c - MARGIN, 0), min(r + BLOCK + MARGIN, ter.n - 1), min(c + BLOCK + MARGIN, ter.n - 1)
    m = min(r1 - r0, c1 - c0)
    r0, c0 = min(r0, ter.n - 1 - m), min(c0, ter.n - 1 - m)
    x0, y0 = ter.x0 + c0 * ter.sq, ter.y0 + r0 * ter.sq
    box = (x0, y0, x0 + m * ter.sq, y0 + m * ter.sq)
    parts = {"road": [], "rail": [], "place": [], "house": [], "wall": []}
    for s, k in near(box):
        for mat, T in S["L"].tris(s):
            lo, hi = T[:, :, :2].min(1), T[:, :, :2].max(1)
            T = T[(lo < box[2:]).all(1) & (hi > box[:2]).all(1)]
            if len(T) and (k != "rail" or "ballast" in mat or "deck" in mat):
                parts[k].append(T)
    if not any(parts.values()):
        return None
    parts = {k: np.concatenate(v) if v else np.zeros((0, 3, 3)) for k, v in parts.items()}
    H = ter.heights(r0, r0 + m + 1, c0, c0 + m + 1).copy()
    H0, n, low = H.copy(), m * SUB, ter.z0
    v, u = (a.ravel() for a in np.mgrid[0:n, 0:n])
    cs = corners((u + 0.5) / SUB, (v + 0.5) / SUB)
    hole = np.repeat(np.repeat(ter.lay[r0:r0 + m, c0:c0 + m] == 255, SUB, 0), SUB, 1).ravel()

    lids = [T for s, b in S.get("caps", ()) if (b[0][:2] < box[2:]).all() and (b[1][:2] > box[:2]).all()
            for mat, T in S["L"].tris(s) if CAP in mat]
    if lids and hole.any():                                 # the cap tunnels.py laid over the holes beside a tube is ground too
        hole[raster(np.concatenate(lids), x0, y0, n)[0]] = False

    def up(T, area=0.0):
        q = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        a = np.linalg.norm(q, axis=1)
        return T[(q[:, 2] > UP_NZ * a) & (a > max(2 * area, 1e-6))]
    floors = [raster(up(np.concatenate([parts["road"], parts["rail"]])), x0, y0, n), raster(up(parts["place"], AREA), x0, y0, n)]
    cell, z = (np.concatenate([f[i] for f in floors]) for i in (0, 1))
    roofc, roofz = raster(up(parts["house"], AREA), x0, y0, n)
    walls = feet(np.concatenate([parts["wall"], parts["house"]]))
    cnt = {"floor_points": 0, "roof_points": 0, "blades": 0, "spikes": 0}
    F0 = None
    heap = np.zeros((m + 1, m + 1), bool)
    for turn in range(TURNS):
        g = ground(H, cs)
        F = seen_floor(np.r_[cell, roofc], np.r_[z, roofz], g, n)          # what is the highest under the ground
        onroof = np.full(n * n, -np.inf)
        np.maximum.at(onroof, roofc, roofz)
        isroof = np.isfinite(F) & (F <= onroof + 1e-3)
        bad = poked(np.where(isroof, np.nan, F), g, n) & ~hole
        if not turn:
            cnt["floor_points"] = int(bad.sum())
        if bad.any():
            push(H, bad, np.where(isroof, np.nan, F), cs, n, low, EPS)
        # the roofs: by connected roof, how much of it is under the ground
        top = np.where(np.isfinite(onroof), onroof, np.nan)
        lab, k = ndi.label(np.isfinite(top).reshape(n, n))
        if k:
            under = (np.nan_to_num(g - top, nan=-1.0) > SEEN).reshape(n, n)
            share = ndi.mean(under, lab, np.arange(k + 1))
            most = ndi.maximum(np.nan_to_num(g - top, nan=-1.0).reshape(n, n), lab, np.arange(k + 1))
            take = (share > 0) & (share < BURIED) & (most < 2 * DEEP)
            take[0] = False
            bad = ((under & take[lab]).ravel()) & isroof & ~hole
            if not turn:
                cnt["roof_points"] = int(bad.sum())
                deep = take & (most > HEAP_DEEP) & (ndi.sum(under, lab, np.arange(k + 1)) * STEP ** 2 > HEAP_ROOF)
                v1, u1 = np.nonzero(under & deep[lab])
                heap[(v1 + SUB // 2) // SUB, (u1 + SUB // 2) // SUB] = True
            if bad.any():
                push(H, bad, np.where(isroof, F, np.nan), cs, n, low, ROOF_EPS)
        b = blades(H, walls, x0, y0, ter.sq, low)
        near_f = np.full(n * n, np.inf)
        np.minimum.at(near_f, np.r_[cell], np.r_[z])
        F0 = lows(np.where(np.isfinite(near_f), near_f, np.nan), n, m + 1)
        s = spikes(H, F0)
        if not turn:
            cnt["blades"], cnt["spikes"] = b, s
        if not (b or s or bad.any()):
            break
    stand = feet(np.concatenate([parts["wall"], parts["house"], parts["place"]])) if len(parts["place"]) else walls
    if feet_back(H, H0, stand, F0, x0, y0, ter.sq):          # the houses made by hand keep their ground too
        F = seen_floor(cell, z, ground(H, cs), n)
        bad = poked(F, ground(H, cs), n) & ~hole
        if bad.any():
            q = np.flatnonzero(bad)
            press(H, [(i[q], j[q], w[q]) for i, j, w in cs], F[q] - EPS, low)
    spikes(H, F0)                                            # single corners left up by the last passes
    a, b = r - r0, c - c0
    h, w = min(BLOCK, ter.n - r), min(BLOCK, ter.n - c)
    new, old = H[a:a + h, b:b + w], H0[a:a + h, b:b + w]
    if heap.any():
        ways = np.zeros((m + 1, m + 1), bool)
        ways[cell // n // SUB, cell % n // SUB] = True
        foot = np.full((m + 1, m + 1), np.inf)
        if len(walls[0]):
            q = np.round((walls[0] - [x0, y0]) / ter.sq).astype(np.int64)
            ok = ((q >= 0) & (q <= m)).all(1)
            np.minimum.at(foot, (q[ok, 1], q[ok, 0]), walls[2][ok])
        cnt["heap"] = (r0, c0, heap, ways, foot)
    return (r, c, np.where(new < old - 1e-3, new, np.inf), cnt) if (new < old - 1e-3).any() else None


def level_mounds(H, B, R, foot, sq):
    """Heaps of earth of the survey (a building site that is a building now) round the roofs B they buried (vertices): down to the ground without the
    heap (an opening wider than it: a slope stays), all of it within HEAP_ALL m of the roof, less and less to HEAP_END. A road, a track or a square (R) keeps
    its bank, a wall its foot, with the ground round it. H is lowered in place; the number of roofs."""
    lab, k = ndi.label(ndi.binary_dilation(B, iterations=2))
    half, n = HEAP // 2, 0
    v, u = np.mgrid[-HOLD:HOLD + 1, -HOLD:HOLD + 1]
    cone = -BANK * sq * np.hypot(v, u)
    out = np.array(H)
    pad = int(np.ceil(HEAP_END / sq)) + 1
    for a, b in ndi.find_objects(lab):
        a0, a1, b0, b1 = max(a.start - pad, 0), min(a.stop + pad, len(H)), max(b.start - pad, 0), min(b.stop + pad, len(H))
        u0, v0 = max(a0 - 2 * half, 0), max(b0 - 2 * half, 0)
        O = ndi.grey_opening(H[u0:a1 + 2 * half, v0:b1 + 2 * half], size=(HEAP, HEAP))[a0 - u0:a1 - u0, b0 - v0:b1 - v0]
        w = (slice(a0, a1), slice(b0, b1))
        ring = ndi.binary_dilation(B[w], iterations=10) & ~ndi.binary_dilation(B[w], iterations=2)
        if np.isfinite(foot[w][ring]).mean() > HEAP_WALLS:
            continue
        n += 1
        d = ndi.distance_transform_edt(~B[w]) * sq
        drop = (H[w] - O) * np.clip((HEAP_END - d) / (HEAP_END - HEAP_ALL), 0, 1)
        if R[w].any():
            drop = np.minimum(drop, BANK * np.maximum(ndi.distance_transform_edt(~R[w]) * sq - 1.5 * sq, 0))
        hold = np.minimum(np.where(np.isfinite(foot[w]), foot[w], -1e6), H[w])
        new = np.maximum(H[w] - np.maximum(drop, 0), ndi.grey_dilation(hold, structure=cone, mode="constant", cval=-1e6))
        new = np.minimum(new, H[w])
        out[w] = np.minimum(out[w], new)
    H[:] = out
    return n


def caps_of(L):
    """The tubes of tunnels.py that have a cap of ground over the holes beside them, with their bounds."""
    out = [(s, L.bounds(s)) for s in L.shapes if s.group == "tunnels" and "/tunnel_" in s.file]
    return [(s, b) for s, b in out if b is not None and any(CAP in m for m, _ in L.tris(s))]


def top_floor(near, L, box):
    """(height of the highest road, track or hand-made floor at the points of a fine grid over the box, its x0, y0, cells)"""
    x0, y0 = box[0] - 1.0, box[1] - 1.0
    n = int(np.ceil((max(box[2] - x0, box[3] - y0) + 1.0) / STEP))
    F = np.full(n * n, -np.inf)
    for s, k in near((x0, y0, x0 + n * STEP, y0 + n * STEP)):
        if k not in ("road", "rail", "place"):
            continue
        for _, T in L.tris(s):
            q = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
            T = T[q[:, 2] > UP_NZ * np.linalg.norm(q, axis=1)]
            if len(T):
                c, z = raster(T, x0, y0, n)
                np.maximum.at(F, c, z)
    return F.reshape(n, n), x0, y0


def under_floor(V, I, F, x0, y0):
    """The heights of the points V of a cap (triangles I) laid so that nothing of it stands through the floor F over it."""
    z = V[:, 2].copy()
    B = np.array([(a, b, 6 - a - b) for a in range(7) for b in range(7 - a)]) / 6.0
    P = np.einsum("kj,tjd->tkd", B, V[I][:, :, :2])
    c = np.clip(np.floor((P - [x0, y0]) / STEP).astype(int), 0, F.shape[0] - 1)
    f = F[c[..., 1], c[..., 0]] - CAP_UNDER
    own = np.zeros(len(V), bool)                      # a corner under the floor itself goes all the way, one beside it a little
    own[I[(f > -np.inf)[:, np.flatnonzero(B.max(1) == 1)][:, np.argsort(np.argmax(B[B.max(1) == 1], 1))]]] = True
    least = np.where(own, -np.inf, z - CAP_BESIDE)
    for _ in range(PASSES):
        e = z[I] @ B.T - f
        e[~((e > 1e-3) & (e < CAP_OVER))] = 0
        if not e.any():
            break
        w = B[None] * (z[I] > least[I])[:, None]
        t = e / np.maximum((w ** 2).sum(2), 1e-6)
        d = np.zeros(len(V))
        np.maximum.at(d, I, (t[..., None] * w).max(1))
        z = np.maximum(z - d, least)
    return z


def caps_down(zi, L, ter, H0, H1, caps, near):
    """{file: bytes} of the tubes whose cap lay on ground that is lower now, or stands through a floor."""
    out = {}
    for s, b in caps:
        T = np.concatenate([T for m, T in L.tris(s) if CAP in m])
        V, I = np.unique(T.reshape(-1, 3), axis=0, return_inverse=True)
        I = I.reshape(-1, 3)
        tree = cKDTree(V)
        at = [(V[:, 1] - ter.y0) / ter.sq, (V[:, 0] - ter.x0) / ter.sq]
        g0, g1 = (ndi.map_coordinates(H, at, order=1, mode="nearest") for H in (H0, H1))
        new = V + np.where(np.abs(g0 - V[:, 2]) < 1.0, g1 - g0, 0.0)[:, None] * [0, 0, 1.0]
        new = under_floor(new, I, *top_floor(near, L, (*V[:, :2].min(0), *V[:, :2].max(0))))

        def change(W, finest, N, U):
            d, j = tree.query(W, distance_upper_bound=0.01)
            on = d < 0.01
            return np.where(on, new[np.where(on, j, 0)] - W[:, 2], 0.0)
        data = ls.moved(zi, s, change)
        if data is not None:
            out[s.file] = data
    return out


def forest_changes(zi, lv, ter, H0, H1):
    """{name: bytes} of the forest files whose plants stand on ground that went down or up, moved with it, and their number. The place of the ground is
    the level's own (wall_teeth.forest_changes takes the configuration's: in ti_1_m1 it moved 4 plants of 100,000)."""
    out, moved = {}, 0
    for name in zi.namelist():
        if not re.fullmatch(re.escape(lv) + r"/forest/[^/]+\.forest4\.json", name):
            continue
        lines = [r for r in zi.read(name).decode("utf-8").splitlines() if r.strip()]
        if not lines:
            continue
        objs = [json.loads(r) for r in lines]
        p = np.array([o["pos"] for o in objs], np.float64)
        q = (p[:, :2] - [ter.x0, ter.y0]) / ter.sq
        i = np.flatnonzero((q > 0).all(1) & (q < ter.n - 1.01).all(1))
        c = corners(q[i, 0], q[i, 1])[:1]
        g0, g1 = (sum((H[r, k] * w).sum(1) for r, k, w in c) for H in (H0, H1))
        m = (np.abs(g1 - g0) > 0.02) & (np.abs(p[i, 2] - g0) < ON_GROUND)
        if not m.any():
            continue
        for k, dz in zip(i[m], (g1 - g0)[m]):
            objs[k]["pos"][2] = round(objs[k]["pos"][2] + float(dz), 3)
            lines[k] = json.dumps(objs[k], separators=(",", ":"))
        moved += int(m.sum())
        out[name] = ("\n".join(lines) + "\n").encode("utf-8")
    return out, moved


HEDGE_JUMP, HEDGE_SIDE = 1.2, 1.1      # m: neighbours in a hedge may differ by so much in height; a hedge this close beside another is the same one


def hedge_rows(p, yaw):
    """Pairs of neighbours in one row of hedge plants, and the row of each plant."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    from scipy.spatial import cKDTree
    n = len(p)
    pair = cKDTree(p[:, :2]).query_pairs(2.5, output_type="ndarray").reshape(-1, 2)
    a = np.abs(np.mod(yaw[pair[:, 0]] - yaw[pair[:, 1]] + np.pi / 2, np.pi) - np.pi / 2)
    d = p[pair[:, 1], :2] - p[pair[:, 0], :2]
    along = np.abs(d[:, 0] * np.cos(yaw[pair[:, 0]]) + d[:, 1] * np.sin(yaw[pair[:, 0]]))
    pair = pair[(a < 0.1) & (along > 0.9 * np.hypot(*d.T))]
    return pair, connected_components(coo_matrix((np.ones(len(pair)), pair.T), shape=(n, n)), directed=False)[1]


def hedges_up(p, yaw, ground):
    """(new places, which plants go) of the hedges that stand on the edge of a step of the ground, where one plant is at its top and the next at its
    foot: the whole row moves to the upper side, and goes where a hedge stands there already. ground(x, y) -> heights."""
    p, gone = p.copy(), np.zeros(len(p), bool)
    if len(p) < 2:
        return p, gone
    pair, row = hedge_rows(p, yaw)
    bad = np.abs(p[pair[:, 0], 2] - p[pair[:, 1], 2]) > HEDGE_JUMP
    for r in np.unique(row[pair[bad, 0]]):
        k = np.flatnonzero(row == r)
        q = pair[row[pair[:, 0]] == r]
        at = np.full(len(p), -1)
        at[k] = np.arange(len(k))
        n = np.array([-np.sin(yaw[k[0]]), np.cos(yaw[k[0]])])
        up = 1 if ground(*(p[k, :2] + 1.5 * n).T).mean() >= ground(*(p[k, :2] - 1.5 * n).T).mean() else -1
        tries = []
        for m in (0.0, 0.5, 1.0, 1.5, 2.0):
            xy = p[k, :2] + up * m * n
            z = ground(*xy.T)
            tries.append((np.abs(z[at[q[:, 0]]] - z[at[q[:, 1]]]).max(), m, xy, z))
            if tries[-1][0] <= HEDGE_JUMP:
                break
        _, m, xy, z = min(tries, key=lambda t: t[0])
        others = np.flatnonzero((row != r) & ~gone)
        if len(others):
            e = xy[:, None] - p[others, :2][None]
            a = np.abs(np.mod(yaw[k][:, None] - yaw[others][None] + np.pi / 2, np.pi) - np.pi / 2)
            gone[k] = ((np.hypot(e[..., 0], e[..., 1]) < HEDGE_SIDE) & (a < 0.2)).any(1)
        p[k] = np.c_[xy, z - 0.2]
    return p, gone


def hedge_changes(zi, lv, ter, H, files):
    """hedges_up() on the forest files of a level, or on what `files` already has of them: {name: bytes}, how many moved, how many went."""
    out, moved, went = {}, 0, 0
    for name in zi.namelist():
        if not re.fullmatch(re.escape(lv) + r"/forest/cypress_hedge[^/]*\.forest4\.json", name):
            continue
        objs = [json.loads(r) for r in files.get(name, zi.read(name)).decode("utf-8").splitlines() if r.strip()]
        if not objs:
            continue

        def ground(x, y):
            u, v = (np.clip((a - o) / ter.sq, 0, ter.n - 1.01) for a, o in ((np.asarray(x), ter.x0), (np.asarray(y), ter.y0)))
            return sum((H[r, k] * w).sum(1) for r, k, w in corners(u, v)[:1])
        p = np.array([o["pos"] for o in objs], np.float64)
        m = np.array([o["rotationMatrix"] for o in objs], np.float64)
        new, gone = hedges_up(p, np.arctan2(m[:, 1], m[:, 0]), ground)
        ch = (new != p).any(1)
        if not ch.any():
            continue
        for o, q, c in zip(objs, new, ch):
            if c:
                o["pos"] = [round(float(v), 3) for v in q]
        out[name] = "".join(json.dumps(o, separators=(",", ":")) + "\n" for o, g in zip(objs, gone) if not g).encode("utf-8")
        moved, went = moved + int((ch & ~gone).sum()), went + int(gone.sum())
    return out, moved, went


class Near:
    """The shapes of a kind that matters near a box."""

    def __init__(self, L):
        self.s = [(s, kind(s.group)) for s in L.shapes if kind(s.group)]
        b = [L.bounds(s) for s, _ in self.s]
        self.s = [q for q, v in zip(self.s, b) if v is not None]
        self.b = np.array([[*v[0][:2], *v[1][:2]] for v in b if v is not None]).reshape(-1, 4)

    def __call__(self, box):
        b = self.b
        return [self.s[i] for i in np.flatnonzero((b[:, 0] < box[2]) & (b[:, 2] > box[0]) & (b[:, 1] < box[3]) & (b[:, 3] > box[1]))]


def clean_ground_step(root, report=None, level=None, box=None):
    """box (x0, y0, x1, y1): only the blocks that touch it, for a trial."""
    import bng
    from config import LEVEL_NAME
    t0 = time.time()
    level = level or LEVEL_NAME
    zi, lv = bng.LevelFiles(root), f"levels/{level}"
    L = ls.LevelShapes(zi, lv)
    ter = ls.Terrain(zi, lv)
    jobs = [(r, c) for r in range(0, ter.n, BLOCK) for c in range(0, ter.n, BLOCK)]
    if box:
        w = BLOCK * ter.sq
        jobs = [(r, c) for r, c in jobs if box[0] - w < ter.x0 + c * ter.sq < box[2] and box[1] - w < ter.y0 + r * ter.sq < box[3]]
    q = ter.q.copy()
    rep = {"vertices": 0, "drop_m_p50_p90_max": [0, 0, 0], "floor_points": 0, "roof_points": 0, "blades": 0, "spikes": 0, "heaps": 0, "forest_items": 0}
    heaps, caps, near = [], caps_of(L), Near(L)
    for res in tilepool.imap(block, jobs, {"ter": ter, "L": L, "near": near, "caps": caps}):
        if res is None:
            continue
        r, c, new, cnt = res
        if "heap" in cnt:
            heaps.append(cnt.pop("heap"))
        for k, v in cnt.items():
            rep[k] += v
        w = q[r:r + new.shape[0], c:c + new.shape[1]]
        m = np.isfinite(new)
        w[m] = np.minimum(w[m], np.clip(np.floor((new[m] - ter.z0) / ter.maxh * 65535), 0, 65535).astype("<u2"))
    if heaps:
        B, R, foot = np.zeros(q.shape, bool), np.zeros(q.shape, bool), np.full(q.shape, np.inf)
        for r, c, b, w, f in heaps:
            a = (slice(r, r + len(b)), slice(c, c + len(b)))
            a = tuple(slice(v.start, min(v.stop, ter.n)) for v in a)
            h, k = a[0].stop - r, a[1].stop - c
            B[a] |= b[:h, :k]
            R[a] |= w[:h, :k]
            foot[a] = np.minimum(foot[a], f[:h, :k])
        G = ter.z0 + q.astype(np.float64) * (ter.maxh / 65535)
        rep["heaps"] = level_mounds(G, B, R, foot, ter.sq)
        q = np.minimum(q, np.clip(np.floor((G - ter.z0) / ter.maxh * 65535 + 1e-6), 0, 65535).astype("<u2"))
    ch = q < ter.q
    rep["vertices"] = int(ch.sum())
    out = {}
    if rep["vertices"]:
        d = (ter.q[ch].astype(float) - q[ch]) * ter.maxh / 65535
        rep["drop_m_p50_p90_max"] = [round(float(v), 2) for v in (*np.percentile(d, (50, 90)), d.max())]
        H0, H1 = (ter.z0 + a.astype(np.float64) * (ter.maxh / 65535) for a in (ter.q, q))
        out, rep["forest_items"] = forest_changes(zi, lv, ter, H0, H1)
        out.update(caps_down(zi, L, ter, H0, H1, caps, near))
        out[ter.name] = ter.file(q)
    more, rep["hedges_moved"], rep["hedges_doubled"] = hedge_changes(zi, lv, ter, ter.z0 + q.astype(np.float64) * (ter.maxh / 65535), out)
    out.update(more)
    if out:
        ls.write_files(zi, out)
    if report:
        with open(report, "w") as f:
            json.dump(rep, f, indent=1)
    print("clean_ground:", json.dumps(rep), "%.0f s" % (time.time() - t0), flush=True)
    return rep


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root")
    ap.add_argument("--level", help="the level's folder name; or else that of the configuration")
    ap.add_argument("--report")
    ap.add_argument("--box", help="x0,y0,x1,y1: only there (a trial)")
    a = ap.parse_args()
    clean_ground_step(os.path.abspath(a.root), a.report, a.level, [float(v) for v in a.box.split(",")] if a.box else None)
