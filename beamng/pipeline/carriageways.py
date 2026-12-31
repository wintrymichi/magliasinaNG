"""The one-way lines of swissTLM3D onto the middle of their carriageway (Ticino zones, v3.8).

swissTLM3D draws a line with its own direction (RICHTUNGSG "Wahr": motorways, ramps, dual carriageways, roundabouts)
along the LEFT edge of its carriageway, not along the middle. Measured against the cadastral survey of Lugano: the
middle of the surveyed carriageway lies 5.8 m right of an Autobahn line (carriageway 12.5 m), 4.0 m right of an
Ausfahrt (9.5 m), 4.6 m right of a roundabout line (9.5 m), 3.5 m right of a tunnel tube (7.5 m); the lines without a
direction run in the middle (0.1-0.2 m). Meshed as if they were middles, ramps, decks, guard rails, paint, AI roads and
tunnel tubes were all half a carriageway beside the road, and the decks met the roads they carry with a step to the side.

fit() moves those lines: at every station the carriageway runs from the line to the right edge of the survey polygon
(or to the next one-way line on the same level), the line goes to its middle and carries the measured width. Where the
survey shows nothing usable, the median of the line, else half the nominal width. A node where one-way lines go on moves
with them, and the other roads that end there follow; at a node where the one-way lines only begin (two carriageways out
of one road) the node stays and the shift fades in over TAPER m.
"""
import numpy as np
import shapely
from scipy.ndimage import gaussian_filter1d, median_filter
from scipy.spatial import cKDTree

STEP = 2.0              # m between the points of a fitted line
TAPER = 16.0            # m over which a line leaves the position of its node
LEFT = 1.5              # m left of the line the survey's edge may lie (further: the other carriageway, drawn as one)
RANGE = (0.6, 1.9)      # of the nominal width: a believable carriageway
RAMP = ("Ausfahrt", "Einfahrt")
RAMP_MAX = 2.6          # the same for the ramps, nominal 6 m: two lanes and the shoulder are 14 m
FEW = 0.15              # share of a line's points that must be measured, or its width is a guess (_smooth)
LEVEL = 3.0             # m of height: lines closer than this are on the same level
BESIDE_DZ = 1.5         # m of height: a road running along at more than this is another one, behind a wall
BURIED = ("Tunnel", "Unterfuehrung", "Unterführung")
RIM = 0.3               # m of a survey bridge polygon outside the carriageway (network.BRIDGE_RIM)


def one_way(props):
    return props.get("RICHTUNGSG") == "Wahr"


def tangents(Q):
    T = np.gradient(Q[:, :2], axis=0)
    return T / np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)


def right_normals(T):
    return np.column_stack([T[:, 1], -T[:, 0]])


def measure(Q, nominal, area, rim=0.0, limit=None, wide=RANGE[1]):
    """(left, right) edges of the carriageway in m to the right of the line Q at each of its points, NaN where the
    survey `area` (prepared shapely) has no believable one. limit: m to the next one-way line on the right, wide: the largest width in nominal ones."""
    n = len(Q)
    left, right = np.full(n, np.nan), np.full(n, np.nan)
    if area is None or area.is_empty:
        return left, right
    R = right_normals(tangents(Q))
    tt = np.arange(-LEFT - 1.0, wide * nominal + 1.0, 0.2)
    X = Q[:, None, :2] + R[:, None] * tt[None, :, None]
    ins = shapely.contains_xy(area, X[..., 0].ravel(), X[..., 1].ravel()).reshape(n, len(tt))
    seed = np.argmin(np.abs(tt - 0.3 * nominal))              # a point surely on the carriageway, right of the line
    for i in np.flatnonzero(ins[:, seed]):
        out_l = np.flatnonzero(~ins[i, :seed])
        a = tt[out_l[-1] + 1] if len(out_l) else -np.inf
        if a < -LEFT:
            a = 0.0
        out_r = np.flatnonzero(~ins[i, seed:])
        b = tt[seed + out_r[0] - 1] - rim if len(out_r) else np.inf
        if limit is not None and limit[i] >= RANGE[0] * nominal:
            b = min(b, limit[i])
        if RANGE[0] * nominal <= b - a <= wide * nominal:
            left[i], right[i] = a, b
    return left, right


def _smooth(v, fallback):
    """The measurements of a line along it: gaps from their neighbours, outliers out, no steps."""
    ok = np.isfinite(v)
    if ok.sum() < 3 or ok.mean() < FEW:
        return np.full(len(v), float(np.median(v[ok])) if ok.sum() >= 3 else fallback)
    i = np.arange(len(v))
    v = np.interp(i, i[ok], v[ok])
    return gaussian_filter1d(median_filter(v, min(11, len(v) | 1), mode="nearest"), 4.0, mode="nearest")


def _next_right(Q, T, own, pts, tans, zs, owner, reach):
    """m to the nearest one-way line of the same direction and level right of each point of Q (inf: none)."""
    tree, out = pts, np.full(len(Q), np.inf)
    P = tree.data
    for i, lst in enumerate(tree.query_ball_point(Q[:, :2], reach)):
        j = np.asarray([k for k in lst if owner[k] != own], int)
        if not len(j):
            continue
        d = P[j] - Q[i, :2]
        along, right = d @ T[i], d @ np.array([T[i, 1], -T[i, 0]])
        ok = (np.abs(along) < 1.5) & (right > 0.5) & (np.abs(zs[j] - Q[i, 2]) < LEVEL) & (tans[j] @ T[i] > 0.8)
        if ok.any():
            out[i] = right[ok].min()
    return out


class Beside:
    """The two-way roads and paths that run along a one-way line at another height: a road under the wall of the motorway is often
    in one survey polygon with it, and its lane was measured as the motorway's (Maroggia: the A2 stood 2 m over the road below it;
    Lugano Nord: a ramp 9 m wide for 5)."""

    def __init__(self, lines, moved, classes):
        P, T, H = [], [], []
        for k, (p, L) in enumerate(lines):
            if k in moved or len(L) < 2 or p.get("KUNSTBAUTE") in BURIED:
                continue
            L = np.asarray(L, np.float64)
            s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(L[:, :2], axis=0), axis=1))]
            if s[-1] < 1.0:
                continue
            u = np.linspace(0, s[-1], int(s[-1] / STEP) + 2)
            Q = np.column_stack([np.interp(u, s, L[:, c]) for c in range(3)])
            P.append(Q)
            T.append(tangents(Q))
            H.append(np.full(len(Q), classes[p["OBJEKTART"]][0] / 2))
        self.P = np.concatenate(P) if P else np.zeros((0, 3))
        self.T = np.concatenate(T) if P else np.zeros((0, 2))
        self.H = np.concatenate(H) if P else np.zeros(0)
        self.tree = cKDTree(self.P[:, :2]) if P else None

    def edges(self, Q, T, nominal, reach):
        """(left, right): m right of each point of Q where such a road ends on its left and begins on its right."""
        lo, hi = np.full(len(Q), -np.inf), np.full(len(Q), np.inf)
        if self.tree is None:
            return lo, hi
        for i, lst in enumerate(self.tree.query_ball_point(Q[:, :2], reach)):
            j = np.asarray(lst, int)
            if not len(j):
                continue
            d = self.P[j, :2] - Q[i, :2]
            right = d @ np.array([T[i, 1], -T[i, 0]])
            ok = (np.abs(d @ T[i]) < STEP) & (np.abs(self.T[j] @ T[i]) > 0.8) & (np.abs(self.P[j, 2] - Q[i, 2]) > BESIDE_DZ)
            a, b = right + self.H[j], right - self.H[j]
            seed = 0.3 * nominal
            if (ok & (a < seed)).any():
                lo[i] = a[ok & (a < seed)].max()
            if (ok & (b > seed)).any():
                hi[i] = b[ok & (b > seed)].min()
        return lo, hi


def _goes_on(at, dirs):
    """A node one-way lines pass through: one ends there and another begins in about the same direction."""
    ins = [dirs[k, 1] for k, e in at if e == 1]
    outs = [dirs[k, 0] for k, e in at if e == 0]
    return any(float(a @ b) > 0.3 for a in ins for b in outs)


def _follow(L, move, end):
    """The line L of a road that ends at a moved node: its end goes with the node, the points the node moved past go."""
    r = float(np.linalg.norm(move))
    if r < 0.05:
        return L
    L = L if end == 0 else L[::-1]
    new = L[0].copy()
    new[:2] += move
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(L[:, :2], axis=0), axis=1))]
    cut = min(1.5 * r, 0.6 * d[-1])
    keep = np.flatnonzero(d > cut)
    first = np.array([np.interp(cut, d, L[:, k]) for k in range(L.shape[1])])
    out = np.vstack([new, first, L[keep]]) if len(keep) else np.vstack([new, L[-1]])
    return out if end == 0 else out[::-1]


def fit(lines, ends, node_pos, classes, roads, bridges, is_bridge):
    """lines: [(props, (n, 3))], ends: node ids (m, 2), node_pos changed in place, classes: network.CLASSES, roads and
    bridges: the survey's polygons, is_bridge(props). Returns (lines, fits): fits[k] = (width, measured mask) at the
    points of line k, only for the lines moved here."""
    idx = [k for k, (p, L) in enumerate(lines) if one_way(p) and classes[p["OBJEKTART"]][1] == "road" and len(L) > 1]
    if not idx:
        return lines, {}
    from network import beside_stations, densify, polygon_at, resample, step_beside
    dense = {}
    for k in idx:
        L = lines[k][1]
        dense[k] = resample(densify(L, STEP), STEP)[0] if len(L) > 1 else L
    box = shapely.STRtree([shapely.LineString(dense[k][:, :2]) for k in idx])

    def near(polys):
        if not polys:
            return None
        hit = np.unique(box.query(polys, predicate="dwithin", distance=25.0)[0])
        g = shapely.union_all([polys[j] for j in hit]) if len(hit) else None
        if g is not None:
            shapely.prepare(g)
        return g
    R, B = near(roads), near(bridges)
    tans = {k: tangents(dense[k]) for k in idx}
    owner = np.concatenate([np.full(len(dense[k]), k) for k in idx])
    P = np.concatenate([dense[k] for k in idx])
    tree, TT = cKDTree(P[:, :2]), np.concatenate([tans[k] for k in idx])
    shift, width, good, dirs = {}, {}, {}, {}
    beside = Beside(lines, set(idx), classes)
    roads = list(roads)
    every = beside_stations(lines, roads)
    for k in idx:
        p, Q = lines[k][0], dense[k]
        nominal = classes[p["OBJEKTART"]][0]
        wide = RAMP_MAX if p["OBJEKTART"] in RAMP else RANGE[1]
        lim = _next_right(Q, tans[k], k, tree, TT, P[:, 2], owner, wide * nominal + 1.0)
        a, b = measure(Q, nominal, R, limit=lim, wide=wide)
        if is_bridge(p):
            a2, b2 = measure(Q, nominal, B, rim=RIM, limit=lim, wide=wide)
            miss = np.isnan(a)
            a[miss], b[miss] = a2[miss], b2[miss]
            if np.isfinite(a).mean() < FEW and wide < RAMP_MAX:
                # a short viaduct with the lane of an exit on it, 25 m: too wide to be believed it got the nominal 11 m, and the exit
                # lane was missing on the bridge (Chiasso Centro, ti_2_m3 13085, -16752; michi's picture, 2026-12-28)
                a, b = measure(Q, nominal, R, limit=lim, wide=RAMP_MAX)
        lo, hi = beside.edges(Q, tans[k], nominal, wide * nominal + 5.0)
        a2, b2 = np.maximum(a, lo), np.minimum(b, hi)
        # else the lines are too far off the survey to tell; a viaduct has the road under it, not beside it
        ok = (b2 - a2 >= RANGE[0] * nominal * 0.8) & (not is_bridge(p))
        a, b = np.where(ok, a2, a), np.where(ok, b2, b)
        # a road half a metre or more lower or higher, on a survey polygon of its own beside this one's: not over their border. It only
        # narrows what was measured: as a limit in measure() it made the 30 m of the customs at Chiasso believable (A2, 21 m)
        seed = 0.3 * nominal
        C = Q[:, :2] + right_normals(tans[k]) * seed
        step = step_beside(C, right_normals(tans[k]), Q[:, 2], polygon_at(C, roads), *every, roads)
        a2, b2 = np.maximum(a, seed - step[:, 1]), np.minimum(b, seed + step[:, 0])
        ok = b2 - a2 >= RANGE[0] * nominal * 0.8
        a, b = np.where(ok, a2, a), np.where(ok, b2, b)
        good[k] = np.isfinite(a)
        width[k] = np.maximum(_smooth(b - a, nominal), 0.8 * nominal)
        shift[k] = _smooth((a + b) / 2, nominal / 2)
        dirs[k, 0], dirs[k, 1] = tans[k][0], tans[k][-1]
    # the nodes the one-way lines go through move with them
    at = {}
    for k in idx:
        for e in (0, 1):
            at.setdefault(int(ends[k][e]), []).append((k, e))
    others = {}
    for k in range(len(lines)):
        if k not in shift:
            for e in (0, 1):
                others.setdefault(int(ends[k][e]), []).append((k, e))
    move = {}
    for nd, lst in at.items():
        ring = [(k, e) for k, e in lst if lines[k][0].get("KREISEL") == "Wahr"]
        use = ring if len(ring) >= 2 else lst
        roads_here = [k for k, _ in others.get(nd, []) if classes[lines[k][0]["OBJEKTART"]][1] == "road"]
        if len(ring) >= 2 or not roads_here or _goes_on(lst, dirs):
            move[nd] = np.mean([right_normals(dirs[k, e][None])[0] * shift[k][-e] for k, e in use], axis=0)
        else:
            move[nd] = np.zeros(2)
    out, fits = list(lines), {}
    for k in idx:
        Q = dense[k].copy()
        N = right_normals(tans[k])
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Q[:, :2], axis=0), axis=1))]
        D = N * shift[k][:, None]
        reach = min(TAPER, 0.5 * s[-1])
        for e, dist in ((0, s), (1, s[-1] - s)):
            u = np.clip(1.0 - dist / max(reach, 1e-6), 0.0, 1.0)
            u = (u * u * (3 - 2 * u))[:, None]
            D = D * (1 - u) + move[int(ends[k][e])] * u
        Q[:, :2] += D
        out[k] = (lines[k][0], Q)
        fits[k] = (width[k], good[k])
    for nd, m in move.items():
        for k, e in others.get(nd, []):
            out[k] = (out[k][0], _follow(out[k][1], m, e))
        node_pos[nd] = node_pos[nd] + m
    print("one-way lines onto their carriageways: %d lines, median move %.1f m, measured on %.0f%% of their points; "
          "%d nodes moved" % (len(idx), float(np.median(np.concatenate([shift[k] for k in idx]))),
                              100 * float(np.concatenate([good[k] for k in idx]).mean()),
                              sum(bool(np.abs(m).max() > 0.05) for m in move.values())), flush=True)
    return out, fits
