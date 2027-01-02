"""Walls whose top goes on calmly, pavements without fins, yards whose edge is a line (finish step calm_lines, 2026-12-31, Ticino zones; on a
finished level).

michi's three pictures of Lugano (2026-12-31), and what lay behind them:
- the retaining walls beside the station (ti_1_0, 5856,1744) climbed in a wave up the front of a house. walls.wall_geometry takes for the top the
  highest ground within 1.2 m, and the survey's ground under a house is a flat patch at the height of the garden, 6 m over the street: where the
  wall passes the house, its top went up onto that patch;
- a concrete fin 3 m high beside a road (6256,2103): a pavement between two roads of different height had taken the upper one's for a few metres;
- slabs lying askew on a meadow (5865,1642): a yard whose steep faces had been taken out square by square, so that its edge went in steps of 2 m and
  stood over the ground; and the stains of its asphalt (mp_wear_*) had stayed on the bank with nothing under them.
A fourth of 2027-01-01 (ti_0_m1, 641,-1060): the front edge of a wall's top fell to the road in a V and came up again. One corner was low, and
calm_ring, which only takes away, had laid its slope of RISE on both sides of it. Such notches are filled before anything is made calm.
"""
import argparse, json, os, re, time
import numpy as np
from scipy import ndimage as ndi
from scipy.sparse import coo_matrix
from scipy.spatial import cKDTree
import clean_ground as cg
import level_shapes as ls
import tilepool

# walls
WELD = 0.01
RISE = 0.30            # m per m: the top of a wall climbs no steeper, unless its foot does
FOOT_RISE = 1.15       # times as steep as its foot
STEEPEST = 1.0         # ... and never steeper than this
WAVE = 7.0             # m: half the length of a bump in a top that goes
KEEP = 0.3             # m of a wall that always stand over its foot
PAVED = 1.1            # m beside a wall: it holds the paving there
HOUSE = 1.5            # m beside a wall: it goes no lower than the foot of a house there
BEHIND = 2.5, 4.5      # m beside a wall: a terrace it holds has its height at both
LEVEL = 0.4            # m between the two: it is a terrace, no slope
SEEN = 0.25            # m: a wall nowhere more than this over its calm line is left alone
SAME = 0.6, 0.3        # m apart on plan and in height: two tops that are one


def rim_loops(F, n):
    """The closed outlines of the faces F (corners counter-clockwise) as lists of vertices."""
    import stone_kerbs as sk
    E, _ = sk.rim(F, n)
    to = {}
    for a, b in E.tolist():
        to.setdefault(a, []).append(b)
    out = []
    while to:
        s = v = next(iter(to))
        r = []
        while v in to:
            r.append(v)
            q = to[v]
            w = q.pop()
            if not q:
                del to[v]
            v = w
            if v == s:
                break
        if len(r) > 2:
            out.append(np.array(r))
    return out


def envelope(z, cost, low=True):
    """The highest line under z (the lowest over it: low=False) round a ring that changes by no more than cost (one per edge, i to i + 1)."""
    s = 1.0 if low else -1.0
    y = s * np.asarray(z, float)
    n = len(y)
    c = np.r_[0, np.cumsum(np.tile(cost, 3))][:3 * n]
    Y = np.tile(y, 3)
    a = np.minimum.accumulate(Y - c) + c
    b = np.minimum.accumulate((Y + c)[::-1])[::-1] - c
    return s * np.minimum(a, b)[n:2 * n]


def window(s, L, h):
    """The first and the last place within h along a ring of the length L, in the ring written three times."""
    S = np.r_[s - L, s, s + L]
    return np.searchsorted(S, s - h), np.searchsorted(S, s + h, side="right")


def slide(z, a, b, f):
    """f (np.min, np.max, np.mean or np.median) of the ring z over the windows a to b."""
    Z = np.tile(z, 3)
    if f is np.mean:
        c = np.r_[0, np.cumsum(Z)]
        return (c[b] - c[a]) / (b - a)
    w = b - a
    if f is np.median:
        k = int(w.max())
        i = a[:, None] + np.arange(k)
        m = np.sort(np.where(i < b[:, None], Z[np.minimum(i, len(Z) - 1)], np.inf), 1)
        r = np.arange(len(a))
        return (m[r, (w - 1) // 2] + m[r, w // 2]) / 2
    # the least of the two halves, each a power of two wide
    g = np.minimum if f is np.min else np.maximum
    out, T, k = np.empty(len(a)), Z, 1
    while True:
        i = (w >= k) & (w < 2 * k)
        out[i] = g(T[a[i]], T[b[i] - k])
        if not (w >= 2 * k).any():
            return out
        T = np.r_[g(T[:-k], T[k:]), T[-k:]]
        k *= 2


def calm_ring(xy, z, foot, least):
    """The calm top of a wall with the outline xy (n, 2), the top z, the foot, and the height it has to keep (least, -inf: none)."""
    d = np.linalg.norm(np.roll(xy, -1, 0) - xy, axis=1)
    L = d.sum()
    s = np.r_[0, np.cumsum(d)[:-1]]
    if L < 3:
        return z
    a, b = window(s, L, min(2.0, L / 3))
    f = slide(foot, a, b, np.median)
    a, b = window(s, L, min(3.0, L / 4))
    f = slide(f, a, b, np.mean)                      # the ground's slope, not the jumps of its survey
    fall = np.abs(np.roll(f, -1) - f) / np.maximum(d, 1e-6)
    a, b = window(s, L, min(3.0, L / 4))
    cost = d * np.maximum(RISE, np.minimum(FOOT_RISE * slide(np.where(d > 0.05, fall, 0), a, b, np.max), STEEPEST))
    # a bump: up and down again within twice WAVE, along one side of the wall
    w = min(WAVE, L / 5)
    a, b = window(s, L, w)
    y = np.minimum(z, slide(slide(z, a, b, np.min), a, b, np.max) + 0.15)
    # not where the outline turns back at the end of the wall: the high end of a wall that climbs with its road is no bump
    X = np.tile(xy, (3, 1))
    y = np.where(np.linalg.norm(X[np.minimum(b, 3 * len(z) - 1)] - X[a], axis=1) < 1.8 * w, z, y)
    y = envelope(y, cost)
    keep = np.maximum(least, f + KEEP)
    keep = np.where(np.isfinite(keep), keep, -1e6)
    y = np.minimum(np.maximum(y, envelope(np.minimum(keep, z), cost, low=False)), z)
    a, b = window(s, L, min(1.5, L / 6))
    m = slide(y, a, b, np.mean)
    return np.minimum(np.maximum(m, np.minimum(keep, z)), z)


NOTCH = 7.0            # m: half the length of a hollow in a top that is filled ...
DEEP = 0.5             # m deep at least ...
TOOTH = 3.0            # m: a shorter one always, a longer one only where the ground behind stands over it:
ACROSS = 0.9           # m: the other side of the same wall
HELD = 0.3             # m. Where there is no ground to hold, the wall is low for a way through


def fill_ring(xy, z, foot, held):
    """The top z of a wall with the outline xy without its notches: from shoulder to shoulder in a straight line, but no higher over its foot than
    there. held: the higher ground beside the wall."""
    d = np.linalg.norm(np.roll(xy, -1, 0) - xy, axis=1)
    L, n = d.sum(), len(z)
    out = np.array(z, float)
    if L < 6 or np.ptp(z) < DEEP:
        return out
    s = np.r_[0, np.cumsum(d)[:-1]]
    a, b = window(s, L, min(NOTCH, L / 4))
    c, e = window(s, L, 1.0)
    y = np.minimum(z, slide(slide(z, c, e, np.min), c, e, np.max))             # a spike is no shoulder
    low = slide(slide(y, a, b, np.max), a, b, np.min) - y > 0.05
    if not low.any() or low.all():
        return out
    first = np.flatnonzero(low & ~np.roll(low, 1))
    for i in first:
        k = np.arange(i, i + n) % n
        k = k[:np.argmin(low[k])]                                # the corners of the hollow
        p, q = (i - 1) % n, (k[-1] + 1) % n                      # its shoulders
        way = np.r_[0, np.cumsum(d[np.r_[p, k]])]
        # the outline turns at the end of a wall: a low end is no hollow
        if np.linalg.norm(xy[q] - xy[p]) < 0.8 * way[-1] or way[-1] > 2.5 * NOTCH:
            continue
        line = np.minimum(y[p] + (y[q] - y[p]) * way[1:-1] / way[-1], foot[k] + max(y[p] - foot[p], y[q] - foot[q]) + KEEP)
        deep = line - z[k]
        if deep.max() < DEEP:
            continue
        worst = deep > 0.6 * deep.max()
        # a wall under the ground is none, and it may be low for a way through
        if way[-1] > TOOTH and (np.median((held[k] - z[k])[worst]) < HELD or np.median((z - foot)[k][worst]) < KEEP):
            continue
        out[k] = np.maximum(z[k], line)
    return out


_KEPT = {}


def faces_of(L, s, most=6_000_000):
    """The faces of a shape in one array (single precision), the last ones kept: the blocks of the ground ask for the same shapes again."""
    key = (s.file, tuple(s.pos))
    if key not in _KEPT:
        T = [t for _, t in L.tris(s)]
        _KEPT[key] = np.concatenate(T).astype(np.float32) if T else np.zeros((0, 3, 3), np.float32)
        while sum(len(t) for t in _KEPT.values()) > most and len(_KEPT) > 1:
            del _KEPT[next(iter(_KEPT))]
    return _KEPT[key]


class Near(cg.Near):
    """The paving and the houses near a box."""

    def __init__(self, L, ter=None):
        self.ter = ter
        self.s = [(s, k) for s in L.shapes for k in [cg.kind(s.group)] if k in ("road", "place", "house")]
        b = [L.bounds(s) for s, _ in self.s]
        self.s = [q for q, v in zip(self.s, b) if v is not None]
        self.b = np.array([[*v[0][:2], *v[1][:2]] for v in b if v is not None]).reshape(-1, 4)


def beside(L, near, P, across):
    """For the points P (x, y, z) on tops of walls: the highest paving within PAVED m not over them, the lowest foot of a house within HOUSE m, the
    terrace beside them (across: the direction over the wall), all -inf where there is none. The survey's ground under a house is one flat patch, that
    is no terrace."""
    lo, hi = P[:, :2].min(0) - 5, P[:, :2].max(0) + 5
    n = int(np.ceil((hi - lo).max() / cg.STEP))
    if n > 4000:
        return (np.full(len(P), -np.inf),) * 3
    pc, pz, foot = [], [], np.full((n, n), np.inf)
    under = np.zeros(n * n, bool)
    for s, k in near((*lo, *hi)):
        for _, T in L.tris(s):
            T = T[(T[:, :, :2].min(1) < hi).all(1) & (T[:, :, :2].max(1) > lo).all(1)]
            if not len(T):
                continue
            q = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
            a = np.linalg.norm(q, axis=1)
            if k != "house":
                c, z = cg.raster(T[(q[:, 2] > cg.UP_NZ * a) & (a > (2 * cg.AREA if k == "place" else 1e-6))], *lo, n)
                pc.append(c), pz.append(z)
            if k == "house":
                under[cg.raster(T[a > 1e-6], *lo, n)[0]] = True
            if k != "road":
                Q, _, zb, _ = cg.feet(T)
                i = np.floor((Q - lo) / cg.STEP).astype(int)
                ok = ((i >= 0) & (i < n)).all(1)
                np.minimum.at(foot, (i[ok, 1], i[ok, 0]), zb[ok])
    i = np.clip(np.floor((P[:, :2] - lo) / cg.STEP).astype(int), 0, n - 1)
    out = np.full(len(P), -np.inf)
    if pc:
        pc, pz = np.concatenate(pc), np.concatenate(pz)
        tree = cKDTree(np.c_[pc % n, pc // n] * cg.STEP + cg.STEP / 2)
        for j, h in enumerate(tree.query_ball_point(P[:, :2] - lo, PAVED)):
            if h:
                z = pz[h]
                z = z[z < P[j, 2] + 0.3]
                out[j] = z.max(initial=-np.inf)
    r = int(np.ceil(HOUSE / cg.STEP))
    f = ndi.minimum_filter(foot, 2 * r + 1, mode="nearest")[i[:, 1], i[:, 0]]
    held = np.full(len(P), -np.inf)
    if near.ter is not None:
        under = ndi.binary_dilation(under.reshape(n, n), np.ones((3, 3)), iterations=2)
        for side in (1, -1):
            h, top = np.full(len(P), np.inf), np.full(len(P), -np.inf)
            for d in BEHIND:
                q = P[:, :2] + side * d * across
                i = np.clip(np.floor((q - lo) / cg.STEP).astype(int), 0, n - 1)
                g = near.ter.at(q[:, 0], q[:, 1])
                h, top = np.minimum(h, np.where(under[i[:, 1], i[:, 0]], -np.inf, g)), np.maximum(top, g)
            held = np.maximum(held, np.where(top - h < LEVEL, h, -np.inf))
    return out, np.where(np.isfinite(f), f, -np.inf), held


class Wall:
    """The outlines of the walls of a shape: xy, top, foot, the calm top; ring: the number of the outline of each point; tops: the faces of
    the tops that go down, where they come to lie."""

    def __init__(self, xy, top, foot, new, ring, tops, part=None):
        self.xy, self.top, self.foot, self.new, self.ring, self.tops = xy, top, foot, new, ring, tops
        self.part = ring if part is None else part               # the wall each corner belongs to: one wall can have two outlines
        # after doubles(): sunk: goes under the ground; level: what the ground, fences and rails go by
        self.sunk, self.level = np.zeros(len(xy), bool), new


def outline(L, s):
    """The outlines of the walls of a shape: corners, faces of the tops, the corners of each outline, their foot, the wall each corner is of."""
    import stone_kerbs as sk
    tri = L.tris(s)
    top = [t for m, t in tri if m.endswith("_top")]
    if not top:
        return None
    lab, P = sk.weld(np.concatenate(top).reshape(-1, 3), WELD)
    F = lab.reshape(-1, 3)
    F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]
    F = F[np.unique(np.sort(F, 1), axis=0, return_index=True)[1]]
    loops = rim_loops(F, len(P))
    if not loops:
        return None
    part = np.zeros(len(P), np.int64)
    part[F] = pieces(F, len(P))[:, None]
    side = np.concatenate([t.reshape(-1, 3) for m, t in tri if not m.endswith("_top")] or [np.zeros((0, 3))])
    v = np.concatenate(loops)
    ring = np.repeat(np.arange(len(loops)), [len(r) for r in loops])
    Q = P[v]
    foot = np.full(len(Q), np.inf)
    if len(side):
        side = side[np.unique(np.round(side * 100).astype(np.int64), axis=0, return_index=True)[1]]
        for j, h in enumerate(cKDTree(side[:, :2]).query_ball_point(Q[:, :2], 0.6)):
            if h:
                foot[j] = side[h, 2].min()
    foot = np.where(np.isfinite(foot), np.minimum(foot, Q[:, 2]), Q[:, 2] - 1)
    return P, F, loops, v, ring, foot, part[v]


def across_of(xy):
    d = np.roll(xy, -1, 0) - np.roll(xy, 1, 0)
    return np.c_[d[:, 1], -d[:, 0]] / np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]


def notches_of(L, ter, s):
    """The walls of a shape with the notches of their tops filled, or None."""
    o = outline(L, s)
    if o is None:
        return None
    P, F, loops, v, ring, foot, part = o
    Q = P[v]
    new = Q[:, 2].copy()
    for r in range(len(loops)):
        k = np.flatnonzero(ring == r)
        if np.ptp(Q[k, 2]) < DEEP:
            continue
        a = across_of(Q[k, :2])
        held = np.max([ter.at(*(Q[k, :2] + e * m * a).T) for e in (1, -1) for m in (1.5, 2.5, 3.5)], 0)
        new[k] = fill_ring(Q[k, :2], Q[k, 2], foot[k], held)
    if (new - Q[:, 2]).max() < 0.05:
        return None
    # the other side of the wall, and other outlines of the same place, go up with it
    up = np.flatnonzero(new > Q[:, 2] + 0.01)
    t, j = cKDTree(Q[up, :2]).query(Q[:, :2], distance_upper_bound=ACROSS)
    j = np.where(np.isfinite(t), j, 0)
    same = np.isfinite(t) & (np.abs(Q[up, 2][j] - Q[:, 2]) < 0.3)
    new = np.where(same, np.maximum(new, new[up][j]), new)
    return Wall(Q[:, :2], Q[:, 2], foot, new, ring, np.zeros((0, 3, 3)), part)


def notch_job(S, s):
    return notches_of(S["L"], S["ter"], s)


def wall_of(L, near, s):
    o = outline(L, s)
    if o is None:
        return None
    P, F, loops, v, ring, foot, part = o
    Q = P[v]
    new = Q[:, 2].copy()
    none = np.full(len(Q), -np.inf)
    at = np.r_[0, np.cumsum([len(r) for r in loops])]
    todo = []
    for i in range(len(loops)):
        w = slice(at[i], at[i + 1])
        if (Q[w, 2] - calm_ring(Q[w, :2], Q[w, 2], foot[w], none[w])).max() > SEEN:
            todo.append(w)
    if todo:                                      # what they hold: looked up only for these
        k = np.concatenate([np.arange(w.start, w.stop) for w in todo])
        d = np.concatenate([np.roll(Q[w, :2], -1, 0) - np.roll(Q[w, :2], 1, 0) for w in todo])
        across = np.c_[d[:, 1], -d[:, 0]] / np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]
        paved, house, held = beside(L, near, Q[k], across)
        least = none
        least[k] = np.maximum(np.maximum(paved + 0.05, house + 0.1), np.minimum(held + 0.05, Q[k, 2]))
        for w in todo:
            y = calm_ring(Q[w, :2], Q[w, 2], foot[w], least[w])
            if (Q[w, 2] - y).max() > SEEN:
                new[w] = y
    # tops that are one (two outlines of a wall, the lids between them) stay one
    ch = np.flatnonzero(new < Q[:, 2] - 0.01)
    if len(ch):
        t = cKDTree(Q[ch, :2])
        d, i = t.query(Q[:, :2], k=4, distance_upper_bound=SAME[0])
        i = np.where(np.isfinite(d), i, 0)
        ok = np.isfinite(d) & (np.abs(Q[ch, 2][i] - Q[:, 2:3]) < SAME[1])
        z = np.where(ok, new[ch][i], np.inf).min(1)
        new = np.where(ok.any(1), np.minimum(new, np.maximum(z, np.minimum(foot + KEEP, Q[:, 2]))), new)
    z = P[:, 2].copy()
    z[v] = np.minimum(z[v], new)
    F = F[(z < P[:, 2] - 0.02)[F].any(1)]
    return Wall(Q[:, :2], Q[:, 2], foot, new, ring, np.concatenate([P[F][:, :, :2], z[F][:, :, None]], 2), part)


def wall_job(S, s):
    return wall_of(S["L"], S["near"], s)


# ---------------------------------------------------------------- several walls side by side
CLEAR = 1.7            # m of ground between two walls: less, and they are one wall drawn twice; more is a terrace
THICK = 1.6            # m a wall is thick at most
ALONG = 0.8            # m along the wall: corners beside each other
SIDES = 0.9            # m along the middle line that count for one place of a wall
LEFT = 5.0             # m of a wall, or this share of it, may have no other one beside it, and it still goes
SHARE = 0.15
TURNS = 2
TOUCH = 0.12           # m: walls that touch have no faces between them: neither goes, they get one top
MORE = 0.3             # m the upper of two walls has to hold over the lower one, to stay
RUN = 1.5, 1.0         # m: shorter breaks in a double (twice this) are closed, shorter doubles left alone


def middles(w):
    """The middle line of the walls beside each corner: (places, half the thickness, direction along the wall)."""
    n = len(w.xy)
    nxt, prv = np.arange(n) + 1, np.arange(n) - 1
    at = np.r_[0, np.flatnonzero(np.diff(w.ring)) + 1, n]
    nxt[at[1:] - 1], prv[at[:-1]] = at[:-1], at[1:] - 1
    d = w.xy[nxt] - w.xy[prv]
    u = d / np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]
    out = np.c_[u[:, 1], -u[:, 0]]
    half = np.full(n, 0.2)
    # the other side of the same wall: on edges, a corner may have none right across
    c = np.clip(np.ceil(np.linalg.norm(w.xy[nxt] - w.xy, axis=1) / 0.4), 1, 60).astype(int)
    i = np.repeat(np.arange(n), c)
    t = ((np.arange(c.sum()) - np.repeat(np.cumsum(c) - c, c)) / c[i])[:, None]
    X = w.xy[i] * (1 - t) + w.xy[nxt[i]] * t
    e = w.xy[nxt] - w.xy
    en = (np.c_[e[:, 1], -e[:, 0]] / np.maximum(np.linalg.norm(e, axis=1), 1e-9)[:, None])[i]
    k, j = cKDTree(X).query(w.xy, k=min(24, len(X)), distance_upper_bound=THICK)
    k, j = np.reshape(k, (n, -1)), np.reshape(j, (n, -1))
    ok = np.isfinite(k)
    j = np.where(ok, j, 0)
    v = X[j] - w.xy[:, None]
    ok &= (w.part[i[j]] == w.part[:, None]) & (np.einsum("nkj,nj->nk", en[j], out) < -0.7)
    across = -np.einsum("nkj,nj->nk", v, out)
    ok &= (across > 0.05) & (np.abs(np.einsum("nkj,nj->nk", v, u)) < 0.4)
    a = np.where(ok, across, np.inf).min(1)
    half = np.where(np.isfinite(a), a / 2, half)
    return w.xy - out * half[:, None], half, u


def runs(on, s, L):
    """on along a ring without short breaks and without short pieces"""
    x = on.astype(float)
    a, b = window(s, L, min(RUN[0], L / 4))
    x = slide(slide(x, a, b, np.max), a, b, np.min)
    a, b = window(s, L, min(RUN[1], L / 4))
    return slide(slide(x, a, b, np.min), a, b, np.max) > 0.5


def double_job(S, i):
    """The corners of the walls of one shape that have another wall beside them, one row for each: (corner; shape and corner of the other wall; the top
    the ground goes by if this one goes; should this one go; may it; do they touch)."""
    L, near, w = S["L"], S["near"], S["w"]
    lo, hi = w[i].xy.min(0) - 4, w[i].xy.max(0) + 4
    J = [j for j, (a, b) in enumerate(S["b"]) if (a < hi).all() and (b > lo).all()]
    cat = [np.concatenate([S["m"][j][k] for j in J]) for k in range(3)]
    C, half, u = cat
    own = np.concatenate([np.full(len(w[j].xy), j) for j in J])
    part = np.concatenate([w[j].part for j in J])
    z, foot, xy = (np.concatenate([getattr(w[j], k) for j in J]) for k in ("new", "foot", "xy"))
    gone = np.concatenate([S["gone"][j] for j in J])
    me = np.flatnonzero(own == i)
    n = len(me)
    none = np.zeros((0, 7))
    first = np.r_[0, np.cumsum([len(w[j].xy) for j in J])]
    hit = cKDTree(C).query_ball_point(C[me], CLEAR + THICK)
    p, q = np.repeat(np.arange(n), [len(h) for h in hit]), np.concatenate([np.asarray(h, np.int64) for h in hit])
    a = me[p]
    v = C[q] - C[a]
    side = np.abs(v[:, 0] * u[a][:, 1] - v[:, 1] * u[a][:, 0])
    gap = side - half[a] - half[q]
    same = (own[a] == own[q]) & (part[a] == part[q])
    ok = (np.abs(np.einsum("ij,ij->i", v, u[a])) < ALONG) & (np.abs(np.einsum("ij,ij->i", u[q], u[a])) > 0.85) & (gap < CLEAR) & \
        ~same & ~gone[a] & ~gone[q]
    # a wall far under or over the other is not beside it
    ok &= (z[a] > foot[q] - 0.5) & (z[q] > foot[a] - 0.5)
    p, a, q, side, gap = p[ok], a[ok], q[ok], side[ok], gap[ok]
    if not len(p):
        return none
    # one partner for each corner and other wall: the nearest along
    o = np.lexsort((np.linalg.norm(C[q] - C[a], axis=1), part[q], own[q], p))
    p, a, q, side, gap = p[o], a[o], q[o], side[o], gap[o]
    k = np.r_[True, (p[1:] != p[:-1]) | (own[q[1:]] != own[q[:-1]]) | (part[q[1:]] != part[q[:-1]])]
    p, a, q, side, gap = p[k], a[k], q[k], side[k], gap[k]
    # a path, a stair or a road between the two: they stay
    R = [np.zeros((0, 3, 3))]
    for s, kind in near((*lo, *hi)):
        if kind != "house":
            T = faces_of(L, s)
            R.append(up_faces(T[(T[:, :, :2].min(1) < hi).all(1) & (T[:, :, :2].max(1) > lo).all(1)].astype(np.float64)))
    R = np.concatenate(R)
    way = np.zeros(len(p), bool)
    for t in (0.35, 0.5, 0.65):
        way |= ls.on_faces(np.c_[C[a] * (1 - t) + C[q] * t, np.minimum(z[a], z[q])], R, -1.0, 4.0)[0] >= 0
    k = ~(way & (gap > 0.5))
    p, a, q, side, gap = p[k], a[k], q[k], side[k], gap[k]
    if not len(p):
        return none
    # what each of the walls holds, and does it stand at a road
    need = np.unique(np.r_[a, q])
    P = np.c_[xy[need], z[need]]
    paved, _, terrace = beside(L, near, P, np.c_[u[need][:, 1], -u[need][:, 0]])
    to = np.zeros(len(z), np.int64)
    to[need] = np.arange(len(need))
    paved, terrace = paved[to], terrace[to]
    front = np.isfinite(paved) & (paved < z - MORE)
    up = (z[a] > z[q] + 0.02) | (np.abs(z[a] - z[q]) <= 0.02) & (own[a] * 1e6 + part[a] > own[q] * 1e6 + part[q])
    hi_, lo_ = np.where(up, a, q), np.where(up, q, a)
    dz = z[hi_] - z[lo_]
    by_road, by_ground = paved[hi_] > z[lo_] + MORE, terrace[hi_] > z[lo_] + MORE
    # nearly as high: the one at the road stays
    turn = (dz < 0.5) & front[hi_] & ~front[lo_] & ~by_road
    holds = by_road | by_ground
    want = np.where(up, ~holds & ~turn & (front[lo_] | ~front[hi_]), turn)
    may = np.where(up, ~holds, dz < 0.5)
    return np.c_[p, own[q], q - first[np.searchsorted(np.asarray(J), own[q])], np.minimum(z[q], z[a]), want, may, gap < TOUCH]


def chosen(w, rows, along):
    """Which corners go, and the top the ground goes by there. For two walls beside each other it is decided once for all their length, the longest
    first; a wall that stays for one is not taken away for another."""
    at = np.r_[0, np.cumsum([len(q.xy) for q in w])]
    n = at[-1]
    what, stays, level, touch = np.zeros(n, bool), np.zeros(n, bool), np.concatenate([q.new for q in w]).copy(), np.zeros(n, bool)
    rows = [np.c_[at[i] + q[:, 0], at[q[:, 1].astype(int)] + q[:, 2], q[:, 3:]] for i, q in enumerate(rows) if len(q)]
    if not rows:
        return what, stays, level, touch, at
    rows = np.concatenate(rows)
    a, b = rows[:, 0].astype(int), rows[:, 1].astype(int)
    m = np.max([q.part.max() for q in w]) + 1
    part = np.concatenate([i * m + q.part for i, q in enumerate(w)]).astype(np.int64)
    key = part[a] * (len(w) * m) + part[b]
    o = np.argsort(key, kind="stable")
    cut = np.flatnonzero(np.r_[True, np.diff(key[o]) != 0, True])
    side = {}
    for i, j in zip(cut[:-1], cut[1:]):
        k = o[i:j]
        g = along[a[k]] + 1e-6
        side[part[a[k[0]]], part[b[k[0]]]] = k, g.sum(), np.average(rows[k, 3], weights=g), np.average(rows[k, 4], weights=g)
    go = []
    for (x, y), (k, ln, want, may) in side.items():
        other = side.get((y, x), (None, 0, 0, 0))
        if ln >= LEFT and may > 0.85 and want > 0.5 and (other[3] <= 0.85 or (want, x) > (other[2], y)):
            go.append((-ln, x, y, k))
    for _, _, _, k in sorted(go, key=lambda v: v[:3]):
        if stays[a[k]].mean() > 0.3:
            continue
        k = k[~what[b[k]] & ~stays[a[k]]]
        what[a[k]], stays[b[k]] = True, True
        np.minimum.at(level, a[k], rows[k, 2])
        np.logical_or.at(touch, a[k], rows[k, 5] > 0)
    return what, stays, level, touch, at


def lengths(q):
    """m of outline that go with each corner"""
    out = np.zeros(len(q.xy))
    for r in np.unique(q.ring):
        k = np.flatnonzero(q.ring == r)
        d = np.linalg.norm(np.roll(q.xy[k], -1, 0) - q.xy[k], axis=1)
        out[k] = (d + np.roll(d, 1)) / 2
    return out


def buried(q, ter):
    """The corners of walls that are under the ground, as an earlier turn leaves them: no such wall is one of two side by side, and above all it is
    not the one that stays."""
    out, along = np.zeros(len(q.xy), bool), lengths(q) + 1e-6
    under = q.top < ter.at(q.xy[:, 0], q.xy[:, 1]) + 0.05
    for r in np.unique(q.part):
        k = q.part == r
        out[k] = np.average(under[k], weights=along[k]) > 0.85 or np.average((q.top - q.foot)[k], weights=along[k]) < 0.25
    return out


def doubles(L, near, w):
    """Where walls run side by side with no way and no terrace between them one is left. Changes w; the number of outlines that go, m of them, places."""
    if not w:
        return 0, 0.0, np.zeros((0, 2))
    S = {"L": L, "near": near, "w": w, "m": [middles(q) for q in w], "b": [(q.xy.min(0), q.xy.max(0)) for q in w],
         "gone": [buried(q, near.ter) for q in w]}
    along = np.concatenate([lengths(q) for q in w])
    what_, stays_, level_, touch_, at_ = chosen(w, list(tilepool.imap(double_job, list(range(len(w))), S)), along)
    count, m, at = 0, 0.0, [np.zeros((0, 2))]
    for i, (q, (C, _, _)) in enumerate(zip(w, S["m"])):
        what, stays, level, touch = (v[at_[i]:at_[i + 1]] for v in (what_, stays_, level_, touch_))
        q.level = q.new.copy()
        new = q.new.copy()
        for r in np.unique(q.part[what]):
            k = np.flatnonzero(q.part == r)
            near_ = cKDTree(C[k]).query_ball_point(C[k], SIDES)  # both sides of the wall and what is next to it
            along = np.zeros(len(k))
            rings = []
            for g in np.unique(q.ring[k]):
                j = np.flatnonzero(q.ring[k] == g)
                d = np.linalg.norm(np.roll(q.xy[k[j]], -1, 0) - q.xy[k[j]], axis=1)
                along[j] = (d + np.roll(d, 1)) / 2
                rings.append((j, d))

            def even(on, share):
                x = np.array([np.average(on[h], weights=along[h] + 1e-6) for h in near_]) >= share
                for j, d in rings:
                    if d.sum() > 1:
                        x[j] = runs(x[j], np.r_[0, np.cumsum(d)[:-1]], d.sum())
                return x
            on = even(even(what[k], 0.5), 0.5)
            if not on.any():
                continue
            # a wall goes as a whole or not at all: one cut short leaves a torn end
            total, left = along.sum() / 2, along[~on].sum() / 2
            if left > max(LEFT, SHARE * total) or left > total / 2 or along[stays[k]].sum() / 2 > SHARE * total:
                continue
            on[:] = True
            src = k[what[k]]                                     # closed breaks: as the nearest one that goes
            j = src[cKDTree(q.xy[src]).query(q.xy[k[on]])[1]]
            q.level[k[on]] = np.minimum(level[j], q.new[k[on]])
            if np.average(touch[k], weights=along + 1e-6) > 0.2:  # the outer side touches nothing
                new[k[on]] = q.level[k[on]]
                if (q.top - new)[k].max() < SEEN:                # one top already
                    continue
            else:
                q.sunk[k[on]] = True
                new[k[on]] = np.minimum(q.foot[k[on]], q.level[k[on]]) - 0.3
            count, m = count + 1, m + along[on].sum() / 2
            at.append(q.xy[k[on]])
        q.new = new
    return count, m, np.concatenate(at)


def waves(w):
    """The walls (outlines) of w that stand more than SEEN over their calm line, and m of them."""
    if w is None:
        return 0, 0.0
    bad = w.top - w.new > SEEN
    return len(np.unique(w.ring[bad])), float(bad.sum())


# ---------------------------------------------------------------- the edges of the yards
YARD = ("mp_hard_", "mp_path_")
SURFACES = ("roads/surfaces", "roads/sidewalks", "roads/islands", "roads/roundabouts")
GRID = 2.0             # m: the squares in which steep faces were taken out of the yards (network_mesh.py's cells)
BLUR = 2.6             # m along the edge
OUTSIDE = 0.25         # m beyond an edge: what lies there
MOVE = 1.6             # m a corner moves at most
SPREAD = 5.0           # m from the edge: the faces behind it share the way
WEAR = 0.06            # m over a yard: its paint and wear, they go with it
LIFT = 0.8             # m it goes up or down at most
JAG = 0.25             # m a corner of the edge lies off its calm line: a step


def up_faces(T, nz=0.3):
    q = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    a = np.linalg.norm(q, axis=1)
    return T[(q[:, 2] > nz * a) & (a > 1e-6)]


def cover_near(L, lo, hi):
    """The tops of all paving near the box."""
    out = [np.zeros((0, 3, 3))]
    for s in L.shapes:
        if s.group in SURFACES or s.group.startswith("props/") and cg.kind(s.group):
            b = L.bounds(s)
            if b is not None and (b[0][:2] < hi).all() and (b[1][:2] > lo).all():
                for _, T in L.tris(s):
                    T = up_faces(T)
                    out.append(T[(T[:, :, :2].min(1) < hi).all(1) & (T[:, :, :2].max(1) > lo).all(1)])
    return np.concatenate(out)


class Yard:
    """The yards of a road shape: old faces (k, 3, 3), the way of their corners (k, 3, 3), and the free edges as they are after it
    (a, b: (n, 3)); jagged: the corners that stood off the line."""

    def __init__(self, faces, way, a, b, jagged):
        self.faces, self.way, self.a, self.b, self.jagged = faces, way, a, b, jagged


def yard_of(L, s):
    import stone_kerbs as sk
    if s.group != "roads/surfaces" or not any(m.startswith(YARD) for m in L.materials(s)):
        return None
    tri = [(m.startswith(YARD), up_faces(T)) for m, T in L.tris(s)]
    if not tri:                                                  # its scraps were all it had
        return None
    T = np.concatenate([t for _, t in tri])
    mine = np.repeat([m for m, _ in tri], [len(t) for _, t in tri])
    if not mine.any():
        return None
    lab, P = sk.weld(T.reshape(-1, 3), WELD)
    F = lab.reshape(-1, 3)
    ok = (F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])
    F, mine = F[ok], mine[ok]
    E, ef = sk.rim(F, len(P))
    d = P[E[:, 1], :2] - P[E[:, 0], :2]
    ln = np.maximum(np.linalg.norm(d, axis=1), 1e-9)
    nrm = np.c_[d[:, 1], -d[:, 0]] / ln[:, None]                 # the face lies on the left
    mid = (P[E[:, 0]] + P[E[:, 1]]) / 2
    q = np.c_[mid[:, :2] + nrm * OUTSIDE, mid[:, 2]]
    b = L.bounds(s)
    C = cover_near(L, b[0][:2] - 1, b[1][:2] + 1)
    free = mine[ef] & (ls.on_faces(q, C, -0.6, 0.6)[0] < 0)
    if not free.any():
        return None
    # the corners in the middle of free edges, on the squares
    n = len(P)
    nf, na = np.bincount(E[free].ravel(), minlength=n), np.bincount(E.ravel(), minlength=n)
    grid = (np.abs(P[:, :2] - np.round(P[:, :2] / GRID) * GRID) < 0.011).all(1)
    can = (nf == 2) & (na == 2) & grid
    Q = P.copy()
    if can.any():
        # a diffusion along the free edge, as wide as a mean over BLUR
        a, c = E[free].T
        i, j = np.r_[a, c], np.r_[c, a]
        w = 1 / np.maximum(np.linalg.norm(P[i, :2] - P[j, :2], axis=1), 0.2)
        A = coo_matrix((w, (i, j)), shape=(n, n)).tocsr()
        dg = np.asarray(A.sum(1)).ravel()
        for _ in range(int(np.ceil((BLUR / GRID) ** 2 * 6))):
            M = (A @ Q) / np.maximum(dg, 1e-9)[:, None]
            Q[can] += 0.5 * (M - Q)[can]
    way = Q - P
    k = np.linalg.norm(way[:, :2], axis=1)
    way[:, :2] *= np.minimum(1, MOVE / np.maximum(k, 1e-9))[:, None]
    way[:, 2] = np.clip(way[:, 2], -LIFT, LIFT)
    jag = can & (k > JAG)
    if can.any():
        # the faces behind the edge share the way: corners that only yards have, not on any edge
        inner = np.ones(n, bool)
        inner[E.ravel()] = False
        inner[F[~mine].ravel()] = False
        dist = cKDTree(P[can, :2]).query(P[:, :2], distance_upper_bound=SPREAD)[0]
        inner &= np.isfinite(dist)
        G = F[mine]
        i, j = np.r_[G[:, 0], G[:, 1], G[:, 2], G[:, 1], G[:, 2], G[:, 0]], np.r_[G[:, 1], G[:, 2], G[:, 0], G[:, 0], G[:, 1], G[:, 2]]
        A = coo_matrix((np.ones(len(i)), (i, j)), shape=(n, n)).tocsr()
        dg = np.maximum(np.asarray(A.sum(1)).ravel(), 1)[:, None]
        for _ in range(30):
            way[inner] = ((A @ way) / dg)[inner]
        was = sk.area2(P, F)
        for _ in range(12):                                      # no face turns over or gets flat
            now = sk.area2(P + way, F)
            bad = now < 0.15 * was
            if not bad.any():
                break
            way[np.unique(F[bad])] *= 0.6
        else:
            way[np.unique(F[bad])] = 0
            for _ in range(20):
                bad = sk.area2(P + way, F) <= 0.02 * was
                if not bad.any():
                    break
                way[np.unique(F[bad])] = 0
    N = P + way
    G = F[mine]
    G = G[(np.abs(way[G]).max((1, 2)) > 1e-3)]
    return Yard(P[G], way[G], N[E[free][:, 0]], N[E[free][:, 1]], P[jag])


def pavement_edges(L, s):
    """The free edges (a, b) of the pavements of a shape."""
    import stone_kerbs as sk
    T = [up_faces(t) for m, t in L.tris(s) if "kerb" not in m]
    none = np.zeros((0, 3)), np.zeros((0, 3))
    if not T or not sum(map(len, T)):
        return none
    lab, P = sk.weld(np.concatenate(T).reshape(-1, 3), WELD)
    F = lab.reshape(-1, 3)
    F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]
    E, _ = sk.rim(F, len(P))
    d = P[E[:, 1], :2] - P[E[:, 0], :2]
    nrm = np.c_[d[:, 1], -d[:, 0]] / np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]
    mid = (P[E[:, 0]] + P[E[:, 1]]) / 2
    b = L.bounds(s)
    C = cover_near(L, b[0][:2] - 1, b[1][:2] + 1)
    free = ls.on_faces(np.c_[mid[:, :2] + nrm * OUTSIDE, mid[:, 2]], C, -0.6, 0.6)[0] < 0
    return P[E[free, 0]], P[E[free, 1]]


def pavement_job(S, s):
    return pavement_edges(S["L"], s)


def yard_job(S, s):
    return yard_of(S["L"], s)


def yard_way(y, wear=False):
    """change() for level_shapes.moved: the way of the yards' faces for what lies on them, and for the skirts under their edges."""
    F = y.faces
    corners = F.reshape(-1, 3)
    tree = cKDTree(corners[:, :2])

    def way(W):
        out = np.zeros((len(W), 3))
        lo, hi = F[:, :, :2].min((0, 1)) - 0.1, F[:, :, :2].max((0, 1)) + 0.1
        i = np.flatnonzero(((W[:, :2] > lo) & (W[:, :2] < hi)).all(1))
        if not len(i):
            return out
        f, w, _ = ls.on_faces(W[i], F, *((0.0, WEAR) if wear else (-0.02, 0.02)))
        ok = f >= 0
        out[i[ok]] = (y.way[f[ok]] * w[ok][:, :, None]).sum(1)
        if not wear:                                             # a skirt's lower corner: that of the edge over it
            r = i[~ok]
            d, j = tree.query(W[r, :2], k=4, distance_upper_bound=0.02)
            j = np.where(np.isfinite(d), j, 0)
            hit = np.isfinite(d) & (W[r, 2:3] < corners[j, 2] + 0.02) & (W[r, 2:3] > corners[j, 2] - 12)
            a = np.argmax(hit, 1)
            k = hit.any(1)
            out[r[k]] = y.way.reshape(-1, 3)[j[np.arange(len(r)), a]][k]
        return out
    return way


def yard_shape_job(S, job):
    s, i, wear = job
    way = yard_way(S["y"][i], wear)

    def change(W, finest, N, U):
        d = way(W)
        k = np.flatnonzero(np.abs(d).max(1) > 1e-4)
        if not len(k) or U is None or N is None:
            return d
        # a picture laid on from above goes on over the ground: how U goes with x and y, from the corners of the mesh
        flat = np.abs(N[:, 2]) > 0.7
        k = k[flat[k]]
        U2 = U.copy()
        if len(k):
            t = cKDTree(W[flat][:, :2])
            m = min(12, int(flat.sum()))
            _, j = t.query(W[k][:, :2], k=m)
            j = np.flatnonzero(flat)[np.reshape(j, (len(k), -1))]
            X = W[j][:, :, :2] - W[k][:, None, :2]
            Y = U[j] - U[k][:, None]
            X1 = np.concatenate([X, np.ones(X.shape[:2] + (1,))], 2)
            A = np.linalg.pinv(np.einsum("nki,nkj->nij", X1, X1)) @ np.einsum("nki,nkj->nij", X1, Y)
            left = np.abs(np.einsum("nki,nij->nkj", X1, A) - Y).max((1, 2))
            good = left < 0.02
            U2[k[good]] += np.einsum("ni,nij->nj", d[k[good], :2], A[good][:, :2]).astype(U.dtype)
        return d, None, U2
    return s.file, ls.moved(S["L"].zi, s, change)


# ---------------------------------------------------------------- scraps of yards on banks
BANKED = 0.5           # m per m: a yard is not so steep; a bank it was laid over is
HOLE = 6.0             # m2: a steep patch in the middle of a yard stays, or the yard gets a hole
SCRAP = 16.0           # m2: a piece of a yard that touches no other paving ...
TILTED = 0.2           # ... and slopes this much is what was left over on a bank


def pieces(F, n):
    """The number of the connected piece of each face of F (n corners)."""
    from scipy.sparse.csgraph import connected_components
    A = coo_matrix((np.ones(2 * len(F)), (np.r_[F[:, 0], F[:, 1]], np.r_[F[:, 1], F[:, 2]])), shape=(n, n))
    return np.unique(connected_components(A, directed=False)[1][F[:, 0]], return_inverse=True)[1].ravel()


def scraps_of(L, s):
    """(faces of the yards of s that go, corners in x, y that no face uses any more)"""
    import stone_kerbs as sk
    if not any(m.startswith("mp_hard_") for m in L.materials(s)):
        return None
    tri = [(m.startswith("mp_hard_"), up_faces(T)) for m, T in L.tris(s)]
    if not tri:
        return None
    T = np.concatenate([t for _, t in tri])
    mine = np.repeat([m for m, _ in tri], [len(t) for _, t in tri])
    if not mine.any():
        return None
    lab, P = sk.weld(T.reshape(-1, 3), WELD)
    F = lab.reshape(-1, 3)
    q = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    area, rise = np.linalg.norm(q, axis=1) / 2, np.hypot(q[:, 0], q[:, 1]) / np.maximum(q[:, 2], 1e-9)
    gone = np.zeros(len(F), bool)
    steep = np.flatnonzero(mine & (rise > BANKED))
    if len(steep):
        k = pieces(F[steep], len(P))
        m2 = np.bincount(k, area[steep])
        E, _ = sk.rim(F[mine], len(P))
        on = np.zeros(len(P), bool)
        on[E.ravel()] = True                                     # at the edge of the yard: no hole
        edge = np.bincount(k, on[F[steep]].any(1)) > 0
        gone[steep[(edge | (m2 > HOLE))[k]]] = True
    keep = np.flatnonzero(mine & ~gone)
    if len(keep):
        k = pieces(F[keep], len(P))
        n = k.max() + 1
        m2 = np.bincount(k, area[keep], n)
        tilt = np.bincount(k, (area * rise)[keep], n) / np.maximum(m2, 1e-9)
        can = (m2 < SCRAP) & (tilt > TILTED)
        if can.any():
            E, ef = sk.rim(F[keep], len(P))
            c = can[k[ef]]
            E, ef = E[c], ef[c]
            d = P[E[:, 1], :2] - P[E[:, 0], :2]
            mid = (P[E[:, 0]] + P[E[:, 1]]) / 2
            nrm = np.c_[d[:, 1], -d[:, 0]] / np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]
            b = L.bounds(s)
            C = cover_near(L, b[0][:2] - 1, b[1][:2] + 1)
            at = np.c_[mid[:, :2] + nrm * OUTSIDE, mid[:, 2]]
            f, _, _ = ls.on_faces(at, C, -0.6, 0.6)
            if gone.any():                                       # what goes too is no neighbour
                near = ls.on_faces(at, T[gone], -0.6, 0.6)[0] >= 0
                other = ls.on_faces(at, C[~same_faces(C, T[gone])], -0.6, 0.6)[0] >= 0 if near.any() else f >= 0
                f = np.where(near & ~other, -1, f)
            can[np.unique(k[ef[f >= 0]])] = False
            gone[keep[can[k]]] = True
    if not gone.any():
        return None
    left = np.zeros(len(P), bool)
    left[F[~gone].ravel()] = True
    c = np.zeros(len(P), bool)
    c[F[gone].ravel()] = True
    return T[gone], P[c & ~left]


def lone_wear_job(S, s):
    """The file of a shape of paint without the stains and wear that have no paving under them (it was taken out, they stayed on the bank), m2 of
    them, and their places."""
    L = S["L"]
    b = L.bounds(s)
    lo, hi = b[0][:2] - 1, b[1][:2] + 1
    U = [np.zeros((0, 3, 3))]
    for o, k in S["near"]((*lo, *hi)):
        if k != "house" and o.group != s.group:
            T = faces_of(L, o)
            U.append(up_faces(T[(T[:, :, :2].min(1) < hi).all(1) & (T[:, :, :2].max(1) > lo).all(1)].astype(np.float64)))
    U = np.concatenate(U)
    at, m2 = [np.zeros((0, 2))], [0.0]

    def change(W, T, M, finest, N, _):
        k = np.flatnonzero(np.char.startswith(M.astype(str), "mp_wear_"))
        gone = np.zeros(len(T), bool)
        if len(k):
            q = W[T[k]]
            # none of three places inside a face has anything under it
            lies = [ls.on_faces(np.einsum("kij,i->kj", q, w), U, -0.25, 0.25)[0] >= 0 for w in ((.6, .2, .2), (.2, .6, .2), (.2, .2, .6))]
            gone[k] = ~np.any(lies, 0)
            if finest and gone.any():
                q = W[T[gone]]
                at.append(q.mean(1)[:, :2])
                m2.append(np.linalg.norm(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), axis=1).sum() / 2)
        return (np.zeros(len(W)), None, ~gone, None) if gone.any() else None
    data = ls.mended(L.zi, s, change)
    return s.file, data, sum(m2), np.concatenate(at)


def same_faces(A, B):
    """Which faces of A are also in B."""
    p = ls.places(np.concatenate([A.mean(1), B.mean(1)]))
    return np.isin(p[:len(A)], p[len(A):])


def scrap_job(S, s):
    return scraps_of(S["L"], s)


def scrap_shape_job(S, job):
    """The file of a shape without the scraps: its own faces, the skirts under them, the paint and wear on them."""
    s, wear = job
    b = S["L"].bounds(s)
    D, X = S["faces"], S["corners"]
    D = D[(D[:, :, :2].min(1) < b[1][:2]).all(1) & (D[:, :, :2].max(1) > b[0][:2]).all(1)]
    X = X[((X[:, :2] > b[0][:2] - 1) & (X[:, :2] < b[1][:2] + 1)).all(1)]
    if not len(D):
        return s.file, None
    tree = cKDTree(X[:, :2]) if len(X) else None

    def change(W, T, M, finest, N, U):
        q = W[T]
        n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
        flat = np.abs(n[:, 2]) > 0.3 * np.linalg.norm(n, axis=1)
        mine = np.ones(len(T), bool) if wear or s.file.endswith(("_col.cdae", "_col.dae")) else np.char.startswith(M.astype(str), "mp_hard_")
        gone = np.zeros(len(T), bool)
        k = np.flatnonzero(flat & mine)
        gone[k] = ls.on_faces(q[k].mean(1), D, *((-0.02, WEAR) if wear else (-0.03, 0.03)))[0] >= 0
        if not wear and tree is not None:                        # the skirts
            k = np.flatnonzero(~flat)
            d, j = tree.query(q[k].reshape(-1, 3)[:, :2], distance_upper_bound=0.02)
            z = q[k].reshape(-1, 3)[:, 2] - np.where(np.isfinite(d), X[np.where(np.isfinite(d), j, 0), 2], 0)
            gone[k] = (np.isfinite(d) & (z < 0.03) & (z > -12)).reshape(-1, 3).all(1)
        return (np.zeros(len(W)), None, ~gone, None) if gone.any() else None
    return s.file, ls.mended(S["L"].zi, s, change)


# ---------------------------------------------------------------- fins in the pavements
FIN = 0.6              # m per m: a pavement is not so steep, unless it is a flight of steps
FIN_SEEN = 0.2         # m: a steep face that rises less is no fin to look at: it is not counted
FIN_RINGS = 7          # how far from the steep faces the heights may change (rings of corners)


def slopes(P, F):
    q = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    return np.hypot(q[:, 0], q[:, 1]) / np.maximum(np.abs(q[:, 2]), 1e-9), np.linalg.norm(q, axis=1) / 2


def beside_road(L, P):
    """The points P of a pavement that have the height of the road, the yard or the path beside them: they are right."""
    out = np.zeros(len(P), bool)
    if not len(P):
        return out
    a = np.arange(8) * np.pi / 4
    Q = P[:, None] + np.c_[np.cos(a), np.sin(a), 0 * a] * 0.3
    lo, hi = P[:, :2].min(0) - 1, P[:, :2].max(0) + 1
    for s in L.shapes:
        if s.group not in ("roads/surfaces", "roads/roundabouts"):
            continue
        b = L.bounds(s)
        if b is None or not ((b[0][:2] < hi).all() and (b[1][:2] > lo).all()):
            continue
        i = np.flatnonzero(((P[:, :2] > b[0][:2] - 1) & (P[:, :2] < b[1][:2] + 1)).all(1) & ~out)
        T = [up_faces(t) for m, t in L.tris(s) if "sidewalk" not in m] if len(i) else []
        if T:
            f = ls.on_faces(Q[i].reshape(-1, 3), np.concatenate(T), -0.12, 0.3)[0]
            out[i] = (f >= 0).reshape(-1, 8).any(1)
    return out


def pavement_fins(L):
    """The corners of the pavements that leave their neighbours' height by a jump (the height of another road): (P (n, 3), new height, m2 of
    fin faces before, after, the middles of those of them that are FIN_SEEN high). They get the height between the good ones round them."""
    import stone_kerbs as sk
    T = [t for s in L.shapes if s.group == "roads/sidewalks" for m, t in L.tris(s) if "kerb" not in m]
    none = np.zeros((0, 3)), np.zeros(0), 0.0, 0.0, np.zeros((0, 2))
    if not T:
        return none
    T = up_faces(np.concatenate(T), 0.05)
    if not len(T):
        return none
    lab, P = sk.weld(T.reshape(-1, 3), WELD)
    F = lab.reshape(-1, 3)
    F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]
    s0, a0 = slopes(P, F)
    steep = (s0 > FIN) & (a0 > 0.005)
    if not steep.any():
        return none
    n = len(P)
    mid = P[F[steep]].mean(1)
    seen = mid[np.ptp(P[F[steep]][:, :, 2], axis=1) > FIN_SEEN, :2]
    near = np.flatnonzero(np.isfinite(cKDTree(mid[:, :2]).query(P[:, :2], distance_upper_bound=12)[0]))
    held = np.zeros(n, bool)
    held[near] = beside_road(L, P[near])
    free = np.zeros(n, bool)
    free[F[steep]] = True
    free &= ~held
    if not free.any():
        return *none[:4], seen
    i, j = np.r_[F[:, 0], F[:, 1], F[:, 2]], np.r_[F[:, 1], F[:, 2], F[:, 0]]
    i, j = np.r_[i, j], np.r_[j, i]
    A = coo_matrix((1 / np.maximum(np.linalg.norm(P[i, :2] - P[j, :2], axis=1), 0.1), (i, j)), shape=(n, n)).tocsr()
    dg = np.maximum(np.asarray(A.sum(1)).ravel(), 1e-9)
    Q = P.copy()
    for ring in range(FIN_RINGS):
        k = np.flatnonzero(free)
        B = A[k]
        for _ in range(400):
            z = (B @ Q[:, 2]) / dg[k]
            e = np.abs(z - Q[k, 2]).max()
            Q[k, 2] = z
            if e < 1e-3:
                break
        s1, a1 = slopes(Q, F)
        bad = (s1 > FIN) & (a1 > 0.005)
        if not bad.any() or ring == FIN_RINGS - 1:
            break
        near = np.zeros(n)
        near[F[bad]] = 1
        free |= ((A @ near) > 0) & ~held
    ch = np.abs(Q[:, 2] - P[:, 2]) > 0.02
    return P[ch], Q[ch, 2], float(a0[steep].sum()), float(a1[bad].sum()), seen


def fin_job(S, s):
    P, new = S["P"], S["new"]
    tree = S["tree"]

    def change(W, finest, N, U):
        dz = np.zeros(len(W))
        d, j = tree.query(W[:, :2], k=4, distance_upper_bound=0.03)
        j = np.where(np.isfinite(d), j, 0)
        z = W[:, 2:3]
        over = z - P[j, 2]
        ok = np.isfinite(d) & (over < 0.05) & (over > -8)
        a = np.argmin(np.where(ok, np.abs(over), np.inf), 1)
        r = np.arange(len(W))
        k = ok[r, a]
        j, o = j[r, a], over[r, a]
        # the edge of the pavement and what hangs just under it go with it; a skirt's lower corner only where it would come out over it
        go = new[j] - P[j, 2]
        dz[k] = np.where(o > -0.75, go, np.minimum(go - o - 0.75, 0))[k]
        return dz
    return s.file, ls.moved(S["L"].zi, s, change)


# ---------------------------------------------------------------- the ground at the walls and the fronts
BANK = 0.7             # m per m: how steep the ground goes on behind a wall that is lower now ...
REACH = 5.0            # ... so far
LID = 2.0              # m from the outline: the top of a wall, no plate
UNDER = 0.04           # m the ground lies under the top of a wall
FRONT = (0.12, 0.9, 1.8, 2.7)     # m in front of a house: the ground that may have climbed up
OUT = 3.4, 4.9         # m: the ground it should go on from, and that one's slope
CLIMB = 0.8            # m over it at the front: it has climbed
SLOPE = 0.6            # m per m it may rise to the house
BLOCK, MARGIN = cg.BLOCK, 16


def fronts(H, W, walls, x0, y0, sq):
    """The points in front of the houses (feet W) where the ground climbs up to them, with the height it should have: (P, L), and how many fronts
    (points at the foot). walls: (cell, height) of the tops of walls in the fine grid: a terrace behind a wall stays."""
    P, o, zb, zt = W
    m = H.shape[0]
    none = np.zeros((0, 2)), np.zeros(0), np.zeros((0, 2))
    if not len(P):
        return none
    d = np.array([*FRONT, *OUT])
    Q = (P[:, None] + o[:, None] * d[:, None] - [x0, y0]) / sq
    ok = ((Q > 0.01) & (Q < m - 1.01)).all((1, 2))
    P, o, zb, zt, Q = P[ok], o[ok], zb[ok], zt[ok], Q[ok]
    if not len(P):
        return none
    g = cg.ground(H, cg.corners(*Q.reshape(-1, 2).T)).reshape(len(P), -1)
    rise = np.clip((g[:, -2] - g[:, -1]) / (OUT[1] - OUT[0]), 0, SLOPE)
    L = g[:, -2:-1] + rise[:, None] * (OUT[0] - d[:len(FRONT)]) + 0.1
    bad = (g[:, 0] > L[:, 0] + CLIMB) & (g[:, 0] < zt) & (zt > g[:, -2] + 1.5) & (zb < L[:, 0] + 0.5)
    if walls is not None and bad.any():
        n = (m - 1) * cg.SUB
        top = np.full(n * n, -np.inf)
        cell, z = walls() if callable(walls) else walls
        np.maximum.at(top, cell, z)
        t = np.arange(0.3, OUT[0], 0.25)
        c = np.floor(((P[bad, None] + o[bad, None] * t[:, None]) - [x0, y0]) / cg.STEP).astype(int)
        c = np.clip(c, 0, n - 1)
        bad[np.flatnonzero(bad)[(top[c[..., 1] * n + c[..., 0]] > g[bad][:, -2:-1] + 0.4).any(1)]] = False
    k = g[:, :len(FRONT)] > L + 0.02
    k &= bad[:, None]
    i, j = np.nonzero(k)
    return Q[i, j], np.maximum(L[i, j], zb[i] + 0.05), P[bad]


EDGE_UNDER = 0.02      # m the ground lies under the free edge of a yard
HANG = 0.15, 1.6       # m it hangs lower: it comes up; more is a real drop


def at_edges(H, A, B, floor, lo, hi, sq, walls=None):
    """The ground comes up to the free edges (A to B) of yards, paths and pavements that hang over it. H is changed in place. Ground that stands
    over an edge is clean_ground's. walls: the fine cells with the top of a wall; an edge a wall holds hangs over nothing."""
    m = H.shape[0]
    k = ((np.minimum(A, B)[:, :2] < hi).all(1) & (np.maximum(A, B)[:, :2] > lo).all(1)) if len(A) else np.zeros(0, bool)
    if not k.any():
        return
    A, B = A[k], B[k]
    c = np.clip(np.ceil(np.linalg.norm(B - A, axis=1) / 0.5), 1, 100).astype(int)
    i = np.repeat(np.arange(len(A)), c)
    t = (np.arange(c.sum()) - np.repeat(np.cumsum(c) - c, c) + 0.5) / c[i]
    X = A[i] + (B - A)[i] * t[:, None]
    d = (B - A)[i][:, :2]
    out = np.c_[d[:, 1], -d[:, 0]] / np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]
    q = (X[:, :2] + out * 0.1 - lo) / sq
    ok = ((q > 1) & (q < m - 2)).all(1)
    n = (m - 1) * cg.SUB
    if ok.any():
        w = walls() if callable(walls) else walls
        if w is not None and len(w[0]):
            held = np.zeros(n * n, bool)
            held[w[0]] = True
            held = ndi.binary_dilation(held.reshape(n, n), np.ones((3, 3)))
            for t in (0.1, 0.5):
                i = np.clip(np.floor((X[ok, :2] + out[ok] * t - lo) / cg.STEP).astype(int), 0, n - 1)
                j = np.flatnonzero(ok)
                ok[j[held[i[:, 1], i[:, 0]]]] = False
    q, z = q[ok], X[ok, 2] - EDGE_UNDER
    if not len(q):
        return
    cs = cg.corners(q[:, 0], q[:, 1])
    # how high a corner may come: under the paving there, a little over the edge beside it
    top = np.full(H.shape, np.inf)
    for r, c, w in cs:
        np.minimum.at(top, (r, c), np.broadcast_to(z[:, None], r.shape) + 0.05)
    top = np.minimum(top, H + HANG[1])
    F = np.full((n, n), np.inf)
    np.minimum.at(F, (floor[0] // n, floor[0] % n), floor[1])
    f = ndi.minimum_filter(F, 2, mode="constant", cval=np.inf)[::cg.SUB, ::cg.SUB]
    top[:-1, :-1] = np.minimum(top[:-1, :-1], f - 0.06)
    H0 = H.copy()
    for _ in range(cg.PASSES):
        up = np.zeros(H.shape)
        for r, c, w in cs:
            need = z - (H[r, c] * w).sum(1)
            bad = (need > HANG[0] - EDGE_UNDER) & (need < HANG[1])
            room = np.maximum(top[r, c] - H[r, c], 0)
            t = np.clip(need / np.maximum((room * w).sum(1), 1e-6), 0, 1)
            k = bad[:, None] & (w > 0.02)
            np.maximum.at(up, (r[k], c[k]), (t[:, None] * room)[k])
        if not up.any():
            break
        H += up
    # a corner carries the ground for 1.5 m round it: what came up goes back as far as it comes through any paving there
    r, c = floor[0] // n, floor[0] % n
    k = (H > H0 + 1e-6)
    k = k[:-1, :-1] | k[1:, :-1] | k[:-1, 1:] | k[1:, 1:]
    k = k[r // cg.SUB, c // cg.SUB]
    if k.any():
        cg.press(H, cg.corners((c[k] + 0.5) / cg.SUB, (r[k] + 0.5) / cg.SUB), floor[1][k] - 0.05, H0)


def ground_job(S, job):
    """The lower ground of one block: (row, column, heights or inf, points of fronts the ground climbs)."""
    r, c = job
    ter, near = S["ter"], S["near"]
    r0, c0, r1, c1 = max(r - MARGIN, 0), max(c - MARGIN, 0), min(r + BLOCK + MARGIN, ter.n - 1), min(c + BLOCK + MARGIN, ter.n - 1)
    m = min(r1 - r0, c1 - c0)
    r0, c0 = min(r0, ter.n - 1 - m), min(c0, ter.n - 1 - m)
    x0, y0 = ter.x0 + c0 * ter.sq, ter.y0 + r0 * ter.sq
    lo, hi = np.array([x0, y0]), np.array([x0, y0]) + m * ter.sq

    def here(T):
        return T[(T[:, :, :2].min(1) < hi).all(1) & (T[:, :, :2].max(1) > lo).all(1)]
    kind = {"road": [], "house": []}
    for s, k in near((*lo, *hi)):
        kind["house" if k == "house" else "road"].append(here(faces_of(S["L"], s)).astype(np.float64))
    if not kind["house"] and not any(((S[k][:, :2] > lo) & (S[k][:, :2] < hi)).all(1).any() for k in ("xy", "a")):
        return None
    kind = {k: np.concatenate(v or [np.zeros((0, 3, 3))]) for k, v in kind.items()}
    H = ter.heights(r0, r0 + m + 1, c0, c0 + m + 1).copy()
    H0, n = H.copy(), m * cg.SUB
    v, u = (a.ravel() for a in np.mgrid[0:n, 0:n])
    W = cg.feet(kind["house"])

    def tops():
        T = here(S["walls"](lo, hi))
        return cg.raster(T, x0, y0, n) if len(T) else (np.zeros(0, int), np.zeros(0))
    behind = ((S["xy"] > lo - REACH) & (S["xy"] < hi + REACH)).all(1)
    if not behind.any() and not any(((S[k][:, :2] > lo) & (S[k][:, :2] < hi)).all(1).any() for k in ("a", "b")) and \
            not len(fronts(H, W, tops, x0, y0, ter.sq)[0]):
        return None
    # how low a corner of the ground may go: not from under the paving, not under the foot of a house
    low = np.full(H.shape, ter.z0)
    T = kind["road"]
    q = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    cell, z = cg.raster(T[q[:, 2] > cg.UP_NZ * np.linalg.norm(q, axis=1)], x0, y0, n)
    for a in (0, 1):
        for b in (0, 1):
            np.maximum.at(low, (cell // n // cg.SUB + a, cell % n // cg.SUB + b), np.where(z < H[cell // n // cg.SUB, cell % n // cg.SUB] + 1, z - 0.35, -np.inf))
    if len(W[0]):
        i = np.floor((W[0] - lo) / ter.sq).astype(int)
        foot = np.full(H.shape, np.inf)
        ok = ((i >= 0) & (i < m)).all(1)
        for a in (0, 1):
            for b in (0, 1):
                np.minimum.at(foot, (i[ok, 1] + a, i[ok, 0] + b), W[2][ok])
        low = np.where(np.isfinite(foot), np.maximum(low, foot + 0.05), low)
    low = np.minimum(low, H)
    # behind and on the walls that are lower now
    cx, cy = x0 + (u + 0.5) * cg.STEP, y0 + (v + 0.5) * cg.STEP
    bad = np.zeros(0, int)
    for _ in range(2 if behind.any() else 0):
        g = cg.ground(H, cg.corners((u + 0.5) / cg.SUB, (v + 0.5) / cg.SUB))
        L = np.full(n * n, np.inf)
        k = behind
        if k.any():
            xy, top, new = S["xy"][k], S["top"][k], S["new"][k]
            t = cKDTree(xy)
            e = np.zeros((n, n), bool)                               # only the points near one
            a = np.floor((xy - lo) / cg.STEP).astype(int)
            a = np.clip(a, 0, n - 1)
            e[a[:, 1], a[:, 0]] = True
            e = np.flatnonzero(ndi.binary_dilation(e, np.ones((3, 3)), iterations=int(REACH / cg.STEP) + 1).ravel())
            d, i = t.query(np.c_[cx[e], cy[e]], k=6, distance_upper_bound=REACH)
            for a in range(6):
                f = np.isfinite(d[:, a])
                j, at = i[f, a], e[f]
                w = new[j] - UNDER + np.maximum(d[f, a] - 0.3, 0) * BANK
                same = g[at] < top[j] + 0.4 + d[f, a] * BANK         # the ground the wall held, not a terrace over it
                L[at[same]] = np.minimum(L[at[same]], w[same])
            T = here(S["tops"])
            if len(T):
                q = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
                a, b = cg.raster(T[np.abs(q[:, 2]) > 1e-4], x0, y0, n)
                d, i = t.query(np.c_[cx[a], cy[a]], distance_upper_bound=LID)
                f = np.isfinite(d)                                   # not the plate over a whole terrace, nor ground that lay over the top before
                f[f] = g[a[f]] < b[f] + (top - new)[i[f]] + 0.4
                np.minimum.at(L, a[f], b[f] - UNDER)
        bad = np.flatnonzero(g > L + 0.02)
        if not len(bad):
            break
        cg.press(H, cg.corners((u[bad] + 0.5) / cg.SUB, (v[bad] + 0.5) / cg.SUB), L[bad], low)
    Q, L, P = fronts(H, W, tops, x0, y0, ter.sq)
    if len(Q):
        cg.press(H, cg.corners(Q[:, 0], Q[:, 1]), L, low)
    at_edges(H, S["a"], S["b"], (cell, z), lo, hi, ter.sq, tops)
    a, b = r - r0, c - c0
    h, w = min(BLOCK, ter.n - r), min(BLOCK, ter.n - c)
    new, old = H[a:a + h, b:b + w], H0[a:a + h, b:b + w]
    inside = ((P >= [ter.x0 + c * ter.sq, ter.y0 + r * ter.sq]) & (P < [ter.x0 + (c + w) * ter.sq, ter.y0 + (r + h) * ter.sq])).all(1)
    return r, c, np.where(np.abs(new - old) > 1e-3, new, np.inf), P[inside]


# ---------------------------------------------------------------- the step
def cluster(P, r=8.0):
    """How many places the points P make (points nearer than r belong together)."""
    if not len(P):
        return 0
    from scipy.sparse.csgraph import connected_components
    P = P[np.unique(np.round(P / 2).astype(np.int64), axis=0, return_index=True)[1]]
    p = cKDTree(P).query_pairs(r, output_type="ndarray")
    return connected_components(coo_matrix((np.ones(len(p), bool), (p[:, 0], p[:, 1])), shape=(len(P),) * 2), directed=False)[0]


def lower_of(w):
    """change() for level_shapes.moved: what belongs to the walls w goes down (up) with their tops, in proportion between foot and top."""
    k = np.flatnonzero(np.abs(w.top - w.new) > 0.01)
    tree = cKDTree(w.xy)
    ch = cKDTree(w.xy[k])

    def dz(W, on=False):
        out = np.zeros(len(W))
        i = np.flatnonzero(np.isfinite(ch.query(W[:, :2], distance_upper_bound=1.5)[0]))
        if not len(i):
            return out
        d, j = tree.query(W[i, :2], k=8, distance_upper_bound=1.5)
        ok = np.isfinite(d)
        j = np.where(ok, j, 0)
        z = W[i, 2:3]
        ok &= (z > w.top[j] - 0.1) & (z < w.top[j] + 3) & (d < 0.6) if on else (z < w.top[j] + 0.12) & (z > w.foot[j] - 1.5)
        # the nearest one; of those as near (a column of two walls, one on the other) the one whose top is next over the point
        e = np.where(ok, np.round(d, 2) * 100 + np.abs(w.top[j] - z) * 0.01, np.inf)
        a = np.argmin(e, 1)
        r = np.arange(len(i))
        j, ok = j[r, a], ok[r, a]
        t = 1.0 if on else np.clip((W[i, 2] - w.foot[j]) / np.maximum(w.top[j] - w.foot[j], 0.1), 0, 1)
        if on:
            out[i] = np.where(ok, (w.level - w.top)[j], 0)
            return out
        out[i] = np.where(ok, (w.new - w.top)[j] * t, 0)
        flat = ok & w.sunk[j]
        out[i[flat]] = np.minimum(w.new[j[flat]] - W[i[flat], 2], 0)
        return out
    return dz


def shape_job(S, job):
    s, i, on = job
    dz = lower_of(S["w"][i])

    def change(W, finest, N, U):
        d = dz(W, on)
        return d, None, ls.texture_goes_on(W, N, U, d) if not on and N is not None and U is not None else None
    data = ls.moved(S["L"].zi, s, change)
    return s.file, data


class Tops:
    """The tops of all walls, as they are after the step, near a box."""

    def __init__(self, L, S, w):
        self.L, self.S, self.w = L, S, w
        self.b = [L.bounds(s) for s in S]

    def __call__(self, lo, hi):
        out = [np.zeros((0, 3, 3))]
        for s, b in zip(self.S, self.b):
            if b is not None and (b[0][:2] < hi).all() and (b[1][:2] > lo).all():
                out += [t for m, t in self.L.tris(s) if m.endswith("_top")]
        return np.concatenate(out)


ON_WALLS = ("roads/fences", "roads/guardrails")


def level_of(root, level):
    import bng
    from config import LEVEL_NAME
    level = level or LEVEL_NAME
    zi, lv = bng.LevelFiles(root), f"levels/{level}"
    return zi, lv, ls.LevelShapes(zi, lv), ls.Terrain(zi, lv)


def plain_place(s):
    return s.rot is None or np.allclose(s.rot, np.eye(3))


def measure_walls(L, ter=None, only=None):
    near = Near(L, ter)
    S = [s for s in L.shapes if s.group == "walls" and plain_place(s) and (only is None or only(s))]
    w = list(tilepool.imap(wall_job, S, {"L": L, "near": near}))
    return near, [s for s, q in zip(S, w) if q is not None], [q for q in w if q is not None]


def measure_yards(L, only=None):
    S = [s for s in L.shapes if s.group == "roads/surfaces" and plain_place(s) and (only is None or only(s))]
    y = list(tilepool.imap(yard_job, S, {"L": L}))
    return [s for s, q in zip(S, y) if q is not None], [q for q in y if q is not None]


def ground_of(L, ter, near, S, w, edges, box=None):
    """(the new heights as stored, the points of the fronts the ground climbs)"""
    k = [q.top - q.level > 0.05 for q in w]
    st = {"ter": ter, "L": L, "near": near, "walls": Tops(L, S, w),
          "xy": np.concatenate([q.xy[i] for q, i in zip(w, k)] or [np.zeros((0, 2))]),
          "top": np.concatenate([q.top[i] for q, i in zip(w, k)] or [np.zeros(0)]),
          "new": np.concatenate([q.level[i] for q, i in zip(w, k)] or [np.zeros(0)]),
          "tops": np.concatenate([q.tops for q in w] or [np.zeros((0, 3, 3))]),
          "a": np.concatenate([a for a, _ in edges] or [np.zeros((0, 3))]), "b": np.concatenate([b for _, b in edges] or [np.zeros((0, 3))])}
    jobs = [(r, c) for r in range(0, ter.n, BLOCK) for c in range(0, ter.n, BLOCK)]
    if box:
        a = BLOCK * ter.sq
        jobs = [(r, c) for r, c in jobs if box[0] - a < ter.x0 + c * ter.sq < box[2] and box[1] - a < ter.y0 + r * ter.sq < box[3]]
    q, P = ter.q.copy(), [np.zeros((0, 2))]
    for res in tilepool.imap(ground_job, jobs, st):
        if res is None:
            continue
        r, c, new, p = res
        P.append(p)
        a = q[r:r + new.shape[0], c:c + new.shape[1]]
        m = np.isfinite(new)
        a[m] = np.clip(np.floor((new[m] - ter.z0) / ter.maxh * 65535), 0, 65535).astype("<u2")
    return q, np.concatenate(P)


def twins(L):
    """The function that gives a shape and, when it has one, the shape for collisions beside it."""
    twin = {s.file: s for s in L.others}

    def with_twin(s):
        c = twin.get(re.sub(r"(\.c?dae)$", r"_col\1", s.file))
        return [s] if c is None else [s, c]
    return with_twin


def calm_pavements(zi, L, only=None):
    """The fins of the pavements go; also stone_kerbs calls it, after pavements_step has put pavements down to their road."""
    only = only or (lambda s: L.bounds(s) is not None)
    P, new, before, after, at = pavement_fins(L)
    rep = {"pavement_fins": cluster(at), "fin_m2": round(before, 1), "fin_m2_after": round(after, 1), "files": 0}
    if len(P):
        lo, hi = P[:, :2].min(0) - 1, P[:, :2].max(0) + 1
        with_twin = twins(L)
        jobs = [c for s in L.shapes if s.group in ("roads/sidewalks", "roads/surfaces") and plain_place(s) and only(s) and
                (L.bounds(s)[0][:2] < hi).all() and (L.bounds(s)[1][:2] > lo).all() for c in with_twin(s)]
        done = {n: d for n, d in tilepool.imap(fin_job, jobs, {"L": L, "P": P, "new": new, "tree": cKDTree(P[:, :2])}) if d is not None}
        ls.write_files(zi, done)
        rep["files"] = len(done)
    return rep


def all_of(w):
    a = Wall(*(np.concatenate([getattr(v, k) for v in w]) for k in ("xy", "top", "foot", "new", "ring")), None)
    a.level = np.concatenate([v.level for v in w])
    return a


def measure_notches(L, ter, only=None):
    S = [s for s in L.shapes if s.group == "walls" and plain_place(s) and (only is None or only(s))]
    w = list(tilepool.imap(notch_job, S, {"L": L, "ter": ter}))
    return [s for s, q in zip(S, w) if q is not None], [q for q in w if q is not None]


def notch_places(w):
    return np.concatenate([q.xy[q.new - q.top > DEEP / 2] for q in w] or [np.zeros((0, 2))])


def fill_notches(zi, L, ter, only=None):
    """The notches in the tops of the walls, with the faces, fences and rails on them."""
    S, w = measure_notches(L, ter, only)
    rep = {"wall_notches": cluster(notch_places(w)), "files": 0}
    if w:
        with_twin = twins(L)
        jobs = [(c, i, False) for i, s in enumerate(S) for c in with_twin(s)]
        jobs += [(s, len(w), True) for s in L.shapes + L.others if s.group in ON_WALLS and plain_place(s) and (only is None or only(s))]
        done = {n: d for n, d in tilepool.imap(shape_job, jobs, {"L": L, "w": w + [all_of(w)]}) if d is not None}
        ls.write_files(zi, done)
        rep["files"] = len(done)
    return rep


def calm_walls(zi, lv, L, ter, only, edges, box, said):
    """One turn over the walls and the ground at them: measured, changed, written."""
    with_twin = twins(L)
    out = {}
    near, S, w = measure_walls(L, ter, only)
    n = [waves(q) for q in w]
    rep = {"walls": sum(len(np.unique(q.ring)) for q in w), "wall_waves": sum(a for a, _ in n),
           "wall_places": cluster(np.concatenate([q.xy[q.top - q.new > SEEN] for q in w] or [np.zeros((0, 2))]))}
    n, m, at = doubles(L, near, w)
    rep.update(double_walls=n, double_m=round(m), double_places=cluster(at))
    said("walls")
    q, P = ground_of(L, ter, near, S, w, edges, box)
    rep["fronts_climbed"] = cluster(P)
    jobs = [(c, i, False) for i, (s, v) in enumerate(zip(S, w)) if (v.top - v.new).max() > 0.01 for c in with_twin(s)]
    if jobs:
        alls = all_of(w)
        jobs += [(s, len(w), True) for s in L.shapes + L.others if s.group in ON_WALLS and plain_place(s) and only(s)]
        w = w + [alls]
    for name, data in tilepool.imap(shape_job, jobs, {"L": L, "w": w}):
        if data is not None:
            out[name] = data
    ch = q != ter.q
    rep["vertices"] = int(ch.sum())
    if ch.any():
        d = (ter.q[ch].astype(float) - q[ch]) * ter.maxh / 65535
        rep["drop_m_min_p50_p90_max"] = [round(float(v), 2) for v in (d.min(), *np.percentile(d, (50, 90)), d.max())]
        H0, H1 = (ter.z0 + a.astype(np.float64) * (ter.maxh / 65535) for a in (ter.q, q))
        f, rep["forest_items"] = cg.forest_changes(zi, lv, ter, H0, H1)
        out.update(f)
        out[ter.name] = ter.file(q)
    ls.write_files(zi, out)
    rep["files"] = len(out)
    said("ground")
    return rep


def calm_lines_step(root, report=None, level=None, box=None):
    """box (x0, y0, x1, y1): only the shapes and the ground there, for a trial."""
    t0 = time.time()
    zi, lv, L, ter = level_of(root, level)

    def said(what):
        print("calm_lines:", what, "%.0f s" % (time.time() - t0), flush=True)

    def only(s):
        b = L.bounds(s)
        return b is not None and (box is None or (b[0][0] < box[2] and b[1][0] > box[0] and b[0][1] < box[3] and b[1][1] > box[1]))
    rep = {}
    with_twin = twins(L)
    # the pavements first: a file of the step is read again by the next part, so each part writes its own
    rep.update(calm_pavements(zi, L, only))
    said("pavements")
    Y = [s for s in L.shapes if s.group == "roads/surfaces" and plain_place(s) and only(s)]
    D = [d for d in tilepool.imap(scrap_job, Y, {"L": L}) if d is not None]
    if D:
        F, X = (np.concatenate(v) for v in zip(*D))
        q = np.cross(F[:, 1] - F[:, 0], F[:, 2] - F[:, 0])
        rep.update(scraps=cluster(F.mean(1)[:, :2]), scrap_m2=round(float(np.linalg.norm(q, axis=1).sum() / 2)))
        jobs = [(c, False) for s in Y for c in with_twin(s)] + [(s, True) for s in L.shapes if s.group == "roads/markings" and plain_place(s) and only(s)]
        done = {n: d for n, d in tilepool.imap(scrap_shape_job, jobs, {"L": L, "faces": F, "corners": X}) if d is not None}
        ls.write_files(zi, done)
        rep["files"] = rep.get("files", 0) + len(done)
    r = list(tilepool.imap(lone_wear_job, [s for s in L.shapes if s.group == "roads/markings" and plain_place(s) and only(s)], {"L": L, "near": Near(L)}))
    ls.write_files(zi, {n: d for n, d, _, _ in r if d is not None})
    rep["files"] = rep.get("files", 0) + sum(d is not None for _, d, _, _ in r)
    rep.update(lone_wear=cluster(np.concatenate([p for *_, p in r] or [np.zeros((0, 2))])), lone_wear_m2=round(sum(m for _, _, m, _ in r)))
    said("scraps")
    Y, y = measure_yards(L, only)
    rep.update(yard_steps=sum(len(q.jagged) for q in y), yard_places=cluster(np.concatenate([q.jagged[:, :2] for q in y] or [np.zeros((0, 2))])))
    jobs = [(c, i, False) for i, (s, q) in enumerate(zip(Y, y)) if len(q.faces) for c in with_twin(s)]
    marks = [s for s in L.shapes if s.group == "roads/markings" and plain_place(s) and only(s)]
    for i, q in enumerate(y):
        if len(q.faces):
            lo, hi = q.faces[:, :, :2].min((0, 1)), q.faces[:, :, :2].max((0, 1))
            jobs += [(s, i, True) for s in marks if (L.bounds(s)[0][:2] < hi).all() and (L.bounds(s)[1][:2] > lo).all()]
    seen = set()
    while jobs:                                      # a shape of paint can lie on two yards: one after the other
        now, later = [], []
        for j in jobs:
            (later if j[0].file in seen else now).append(j)
            seen.add(j[0].file)
        done = {n: d for n, d in tilepool.imap(yard_shape_job, now, {"L": L, "y": y}) if d is not None}
        ls.write_files(zi, done)
        rep["files"] = rep.get("files", 0) + len(done)
        jobs, seen = later, set()
    said("yards")
    edges = [(k.a, k.b) for k in y] + list(tilepool.imap(pavement_job, [s for s in L.shapes if s.group == "roads/sidewalks" and plain_place(s) and only(s)], {"L": L}))
    got = fill_notches(zi, L, ter, only)
    rep["files"] = rep.get("files", 0) + got.pop("files")
    rep.update(got)
    said("notches")
    if got["wall_notches"]:
        zi, lv, L, ter = level_of(root, level)
    for turn in range(TURNS):                        # where one of three walls went, the next two are neighbours now
        if turn:
            zi, lv, L, ter = level_of(root, level)
        got = calm_walls(zi, lv, L, ter, only, edges, box, said)
        rep["files"] = rep.get("files", 0) + got.pop("files")
        rep["walls" if not turn else "walls_again"] = got
        if not got["double_walls"]:
            break
    if report:
        with open(report, "w") as f:
            json.dump(rep, f, indent=1)
    said(json.dumps(rep))
    return rep


def faults(root, level=None):
    """What the step would still find in a finished level (fault_count.py)."""
    zi, lv, L, ter = level_of(root, level)
    near, S, w = measure_walls(L, ter)
    waved = sum(waves(q)[0] for q in w)
    double = doubles(L, near, w)[0]
    at = pavement_fins(L)[-1]
    marks = [s for s in L.shapes if s.group == "roads/markings" and plain_place(s)]
    lone = sum(m for _, _, m, _ in tilepool.imap(lone_wear_job, marks, {"L": L, "near": near}))
    return {"wall_notches": cluster(notch_places(measure_notches(L, ter)[1])), "wall_waves": waved, "double_walls": double, "pavement_fins": cluster(at), "lone_wear_m2": round(lone)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root")
    ap.add_argument("--level", help="the level's folder name; or else that of the configuration")
    ap.add_argument("--report")
    ap.add_argument("--box", help="x0,y0,x1,y1: only the ground there (a trial)")
    ap.add_argument("--count", action="store_true", help="only count the faults")
    a = ap.parse_args()
    if a.count:
        print(json.dumps(faults(os.path.abspath(a.root), a.level)))
    else:
        calm_lines_step(os.path.abspath(a.root), a.report, a.level, [float(v) for v in a.box.split(",")] if a.box else None)
