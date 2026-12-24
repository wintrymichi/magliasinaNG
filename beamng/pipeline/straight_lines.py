"""v3.6: the lines painted along the roads are smooth curves, as a painter's machine lays them (a finishing step of
build_level.py, FINISH; alone: python straight_lines.py ROOT [REPORT]). It works on a build (.dae) and on a released level
(.cdae, its AI roads already cut up by ai_graph).

michi, 2026-12-24: "fissare le strisce stradali che fanno un po' schifo ... spesso sono troppo storte". markings_rules decides
well WHICH lines a road has; where they lie it took from the measured edge of the asphalt, smoothed over some 10 m only,
and road by road. So the edge lines swung out into every lay-by and mouth, the centre line (the middle of the two) swung
half as far with them, and at every cut of the AI roads (one at every junction) the lines jumped sideways by up to half a
metre and the dashes began anew.

This step keeps the paint there is, and what it says, and only lays the lines along the roads again:
1. the AI roads are joined to long roads (welded: at every node the two ends that go on straightest into each other);
2. both edges of the asphalt are measured every EDGE_STEP m and a curve is laid along each (fair_edge) that changes its
   bend as little as possible: it goes straight past lay-bys, mouths and the steps between road pieces, and gives way only
   to asphalt that is narrower. The edge lines lie edge_off inside these curves, the centre line half-way between them;
3. every painted line of roads/markings (a strip as wide as a line) is given to its road and its place there (left edge,
   middle, right edge) and says from where to where there is a line, and of which kind: continuous, or dashes of 1, 2, 3, 4 m or
   the short ones of a guide line. Small gaps left by the cuts are closed, the dashes of a run are laid evenly;
4. the new strips take the place of the old ones. Everything else stays as it is: stop and give-way lines, crossings, arrows,
   texts, hatched areas, red bands, the rings of the roundabouts, and lines that fit no road.
"ZONE 30" becomes "ZONA 30", as it is written in Ticino (zona), and BEDIGLIORA adds what the orthophoto shows at one junction."""
import json, math, os, re, sys, time
import numpy as np
import shapely
import shapely.affinity
from scipy import sparse
from scipy.ndimage import grey_closing, grey_dilation, gaussian_filter1d, median_filter, uniform_filter1d
from scipy.sparse.csgraph import connected_components
from scipy.sparse.linalg import splu
from scipy.spatial import cKDTree
import bng
import markings_rules as mr
from config import LEVEL_NAME
from level_shapes import LevelShapes, parts_of, plain, write_files
from markings_net import CARRIAGE_MATS, LIFT, ROAD_MATS, TILE, up_faces
from markings_rules import STEP, runs, unit
from road_mesh import TriSurface

GROUP = "roads/markings"
NET_SHAPE = re.compile(r"roads/markings_net[^/]*\.c?dae$")
WHITE, YELLOW = "mp_road_paint", "mp_road_paint_yellow"
# --- the long roads
WELD_TURN = 40.0       # degrees: two pieces of road that meet at less than this go on into each other
WELD_R, WELD_DZ = 0.3, 0.8        # m: ends this close are one node
PIECE = re.compile(r"_(?:[a-z]?\d+)$")        # what ai_graph and islands add to the name of a road they cut
# --- the curves
AXIS = 3.0             # m: the axis of a road is smoothed over so much
EDGE_STEP = 1.0        # m between the measured cross sections
EDGE_MED = 3           # cross sections of the median of the measured edge
MOUTH_WIN = 61         # cross sections: the usual width of a road is the median over so many
FAIR = (5.0, 2.5)      # m: swings of a line shorter than about 2 pi FAIR m are ironed out, on a straight and in a hairpin
BEND = (0.01, 0.06)    # 1/m: the bends of a road at which the one and the other hold
FAIR_OUT = (1.0, 0.25) # m: asphalt wider than the curve by more than this counts less; the first round's, the last's
OUT_LEAST = 0.03       # but not less than this: else the curve may cut a bend and nothing calls it back
FAIR_IN = 0.08         # m the curve may lie outside the asphalt; where it lies further out the asphalt pulls more
FAIR_PULL, FAIR_MAX = 2.5, 300.0  # by this much more every round, up to this weight
PIT, PIT_DEEP = 13, 0.35            # cross sections, m: asphalt narrower for less than this is a patch of something else on it
GAP_PULL = 0.01        # weight of the way between two measured stretches: enough that the curve does not swing out there
END, END_MOVE = (15.0, 35.0), 0.4   # m from the end of a road; m a centre line may move there
SHORT_ROAD = 20.0      # m: the lines of a shorter road (a slip lane by an island) stay as they are
END_PAST = 3.2         # m a line goes on past the old one at the end of a road
STRAY_END, STRAY_EDGE = 0.6, 0.9   # m a line may move at the end of a road; an edge line that lay well along the asphalt
DRAW_IN = 1.0          # m an edge line is drawn in where the asphalt is narrower than its curve; more: it is left out
ON_ASPHALT = 0.09      # m of asphalt beside the middle of a line, or it is left out there
# --- the old lines
FLAT = 0.93            # normal z of a face that is asphalt to paint on
LINE_W = (0.09, 0.21)  # m: the width of a strip that is a line
LINE_LEN = 0.22        # m: a shorter one is something else (the dashes of a guide line inside a hairpin are 0.3 m)
ALONG = 0.87           # cosine: a line of a road runs along it
SHARE = 0.85           # of a strip must belong to roads, or it stays as it is
SAME_PLACE = 0.9       # m: a centre line that lay further than this from the middle has its reason, it stays
SOLID = 6.5            # m: longer strips are continuous lines
GUIDE = 0.8            # m: shorter ones are the dashes of a guide line
CLOSE = 3.0            # m: gaps in an edge line up to this are closed
GUIDE_GAP = 7.0        # m: dashes of a guide line this close are one, but for a continuous line between them
GUIDE_MIN = 4.0        # m: a guide line shorter than this inside an edge line becomes a part of it
PATTERN = {1: (1.0, 2.0), 2: (2.0, 4.0), 3: (3.0, 6.0), 4: (4.0, 2.0)}       # dash, gap (swiss_markings.json)
MIN_LINE = 0.5         # m
SCRAP_BESIDE = 1.3     # m: a lone dash this close to a new line goes
SCRAP = 4.0            # m: shorter pieces of an old line that fits no road go when a new one lies beside them
BEDIGLIORA = {"main": np.array([-1779.8, 1777.8]), "cross": np.array([-1779.3, 1773.0]),        # the junction, its island
              "give_way": np.array([[-1777.2, 1773.8], [-1772.9, 1772.8]]),       # from the island to the edge of the lane up
              "zone": np.array([[-1782.4, 1768.6], [-1780.3, 1761.0]])}           # the foot of the 30, the way the driver goes


# ---------------------------------------------------------------------- 1. the long roads
def base_name(name):
    """tlm_322_g8 -> tlm_322, strada_cantonale_j1 -> strada_cantonale."""
    while name.count("_") > 1 and PIECE.search(name):
        name = PIECE.sub("", name)
    return name


def welded(objs):
    """The AI roads (rows of AIRoads) joined to the longest roads a driver would call one road: rows with the nodes of all
    their pieces. At every node the two ends that go on straightest into each other are joined (WELD_TURN; pieces of one road
    first), a one-way road only to another in its direction."""
    P = [np.asarray(o["nodes"], np.float64) for o in objs]

    def heading(i, e):                                  # out of the piece's end e, over its last 6 m
        Q = P[i] if e else P[i][::-1]
        far = np.flatnonzero(np.hypot(*(Q[:, :2] - Q[-1, :2]).T) >= 6.0)
        return unit(Q[-1, :2] - Q[far[-1] if len(far) else 0, :2])
    E = np.array([P[i][-1 if e else 0, :3] for i in range(len(P)) for e in (0, 1)]).reshape(-1, 3)
    H = np.array([heading(i, e) for i in range(len(P)) for e in (0, 1)]).reshape(-1, 2)
    one = [bool(o.get("oneWay")) for o in objs]
    name = [base_name(o.get("name", "")) for o in objs]
    cand = []
    for a, b in cKDTree(E[:, :2]).query_pairs(WELD_R) if len(E) else ():
        i, j = a // 2, b // 2
        if i == j or one[i] != one[j] or abs(E[a, 2] - E[b, 2]) > WELD_DZ or (one[i] and a % 2 == b % 2):
            continue
        turn = math.degrees(math.acos(float(np.clip(-H[a] @ H[b], -1, 1))))
        if turn < WELD_TURN:
            cand.append((name[i] != name[j], turn, a, b))
    mate = {}
    for _, _, a, b in sorted(cand):
        if a not in mate and b not in mate:
            mate[a], mate[b] = b, a
    out, used = [], set()
    for i in range(len(P)):
        if i in used:
            continue
        a, seen = 2 * i, {i}                            # a: the end where a piece is entered; back to the first piece
        while a in mate and mate[a] // 2 not in seen:
            a = mate[a] ^ 1
            seen.add(a // 2)
        nodes, ks = [], []
        while True:
            k = a // 2
            used.add(k)
            ks.append(k)
            Q = P[k][::-1] if a % 2 else P[k]
            nodes.append(Q[1:] if nodes else Q)
            a = mate.get(a ^ 1)
            if a is None or a // 2 in used:
                break
        big = max(ks, key=lambda k: len(P[k]))
        out.append({**objs[big], "name": name[big], "nodes": np.concatenate(nodes)})
    return out


def long_roads(rows):
    rows = [o for o in rows if o.get("class", "DecalRoad") == "DecalRoad" and len(o.get("nodes", [])) >= 2 and
            float(o.get("drivability", 1)) >= mr.MIN_DRIVE]
    roads = []
    for o in welded(rows):
        ax = mr.axis_of(o["nodes"])
        if ax is None or ax[3]:                         # (a closed one is a ring: its line stays)
            continue
        X = ax[0]
        if len(X) > 8:                                  # the axis is only the ruler: no corners in it, its ends stay
            k = AXIS / STEP
            Q = np.concatenate([2 * X[0] - X[:0:-1], X, 2 * X[-1] - X[-2::-1]])
            X = gaussian_filter1d(Q, k, axis=0, mode="nearest")[len(X) - 1:2 * len(X) - 1]
        r = mr.Road(len(roads), o, (X, *ax[1:]))
        # stations are STEP m apart: along the smoothed axis they are a little closer in the bends
        roads.append(r)
    return roads


# ---------------------------------------------------------------------- 2. the curves
def fair_edge(s, m, good, curv):
    """The edge of the road as a painter follows it: the offset t(s) from the axis near the measured m, whose curve in the
    plan (curvature of the axis + t'') changes its bend as little as possible. Only the cross sections `good` count; asphalt
    wider than the curve counts less every round (a lay-by), narrower asphalt more, until the curve lies on it. Over the others it is held loosely to the way between them."""
    n = len(m)
    use = good if good.any() else np.ones(n, bool)
    if n < 6:
        return np.full(n, float(np.median(m[use])))
    h = max(float(np.median(np.diff(s))), 1e-3)
    D3 = sparse.diags([-1.0, 3.0, -3.0, 1.0], [0, 1, 2, 3], shape=(n - 3, n)) / h ** 3
    tight = gaussian_filter1d(np.abs(gaussian_filter1d(curv, 3.0 / h)), 5.0 / h)
    lam = np.interp(tight, BEND, FAIR)[1:n - 2] ** 6
    A, B = D3.T @ sparse.diags(lam) @ D3, D3.T @ sparse.diags(lam)
    i = np.arange(n)
    m = np.where(use, m, np.interp(i, i[use], m[use]))
    pull, w, t = np.ones(n), np.where(use, 1.0, GAP_PULL), np.full(n, float(np.median(m[use])))
    for out in np.geomspace(*FAIR_OUT, 14):
        par = curv / np.maximum(1 - curv * t, 0.3)        # the bend of a line t beside the axis, but for t''
        t = splu((A + sparse.diags(w)).tocsc()).solve(w * m - B @ (np.diff(par)[1:n - 2] / h))
        d = m - t
        pull = np.where(d < -FAIR_IN, np.minimum(pull * FAIR_PULL, FAIR_MAX), pull)
        w = np.where(use, pull * np.maximum(1 / (1 + (np.maximum(d, 0) / out) ** 4), OUT_LEAST), GAP_PULL)
    return t


def measure(roads, carr, chunk=1500000):
    """eL, eR (the curves along the edges, left +) and rawL, rawR (the asphalt as it is) of every road, per station."""
    k = int(round(EDGE_STEP / STEP))
    todo, size = [], 0

    def flush():
        P = np.concatenate([p for *_, p, _ in todo])
        Z = np.concatenate([z for *_, z in todo])
        h = carr.height(P[:, 0], P[:, 1], "near", Z)
        ok, o = np.isfinite(h) & (np.abs(h - Z) < mr.Z_TOL), 0
        for r, ii, t, p, _ in todo:
            _edges(r, ii, t, ok[o:o + len(p)].reshape(len(ii), len(t)))
            o += len(p)
        todo.clear()
    for r in roads:
        ii = np.arange(0, len(r.X), k)
        R = min(float(r.w.max()) / 2 + mr.EDGE_REACH, 14.0)
        t = np.arange(-R, R + 1e-9, mr.EDGE_DT)
        p = (r.X[ii][:, None, :] + r.N[ii][:, None, :] * t[None, :, None]).reshape(-1, 2)
        todo.append((r, ii, t, p, np.repeat(r.z[ii] - 0.1, len(t))))
        size += len(p)
        if size > chunk:
            flush()
            size = 0
    if todo:
        flush()


def _edges(r, ii, t, on):
    """The two edges of road r from the samples `on` (cross section, offset): asphalt or not."""
    c0, cols, se = int(np.argmin(np.abs(t))), np.arange(len(t)), r.s[ii]
    near = np.where(on, np.abs(cols - c0)[None, :], 10 ** 6)
    a = near.argmin(1)
    found = near[np.arange(len(ii)), a] <= int(1.0 / mr.EDGE_DT)
    hi = np.where((cols[None, :] > a[:, None]) & ~on, cols[None, :], len(t)).min(1)
    lo = np.where((cols[None, :] < a[:, None]) & ~on, cols[None, :], -1).max(1)
    left = np.where(found & (hi < len(t)), t[np.minimum(hi, len(t) - 1)] - mr.EDGE_DT / 2, np.nan)
    right = np.where(found & (lo >= 0), -(t[np.maximum(lo, 0)] + mr.EDGE_DT / 2), np.nan)
    r.paved = np.interp(r.s, se, found.astype(float)) > 0.5
    curv = np.gradient(np.unwrap(np.arctan2(r.T[ii, 1], r.T[ii, 0])), se) if len(ii) > 2 else np.zeros(len(ii))
    for side, m in ((1, left), (-1, right)):
        full = np.where(np.isfinite(m), m, np.where(found, t[-1], np.interp(se, r.s, r.w) / 2))      # no edge: all asphalt
        usual = median_filter(np.where(np.isfinite(m), m, np.interp(se, r.s, r.w) / 2), size=min(MOUTH_WIN, len(m) | 1),
                              mode="nearest")
        good = np.isfinite(m) & (m < usual + mr.MOUTH_JUMP)
        edge = median_filter(full, size=EDGE_MED, mode="nearest")
        good &= edge > grey_closing(np.minimum(edge, usual), size=min(PIT, len(m) | 1), mode="nearest") - PIT_DEEP
        e = fair_edge(se, edge, good, side * curv)
        e, raw = side * np.interp(r.s, se, e), side * np.interp(r.s, se, full)
        # the edge as markings_rules took it: the old lines are told apart by it
        usual = median_filter(np.where(np.isfinite(m), m, np.interp(se, r.s, r.w) / 2), size=min(31, len(m) | 1), mode="nearest")
        good = np.flatnonzero(np.isfinite(m) & (m < usual + mr.MOUTH_JUMP))
        old = np.interp(np.arange(len(m)), good, m[good]) if len(good) > 1 else np.interp(se, r.s, r.w) / 2
        old = uniform_filter1d(median_filter(old, size=9, mode="nearest"), 9, mode="nearest")
        old = side * np.interp(r.s, se, old)
        if side > 0:
            r.eL, r.rawL, r.oldL = e, raw, old
        else:
            r.eR, r.rawR, r.oldR = e, raw, old


# ---------------------------------------------------------------------- 3. the old lines
def strips(T):
    """The connected pieces of the painted triangles T (k, 3, 3): lab (k,), and per piece its area, width and length as if it
    were a strip, and how far it reaches across."""
    P = T.reshape(-1, 3)
    _, inv = np.unique(np.round(P * 200).astype(np.int64), axis=0, return_inverse=True)
    F = inv.reshape(-1, 3)
    n = int(inv.max()) + 1
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    _, lab = connected_components(sparse.coo_matrix((np.ones(len(e), bool), (e[:, 0], e[:, 1])), shape=(n, n)), directed=False)
    lab = np.unique(lab[F[:, 0]], return_inverse=True)[1]
    m = lab.max() + 1
    a, b = T[:, 1, :2] - T[:, 0, :2], T[:, 2, :2] - T[:, 0, :2]
    area = np.bincount(lab, np.abs(mr.cross2(a, b)) / 2, m)
    # the outline: edges of one triangle only
    s = np.sort(e, 1)
    _, first, cnt = np.unique(s[:, 0] * n + s[:, 1], return_index=True, return_counts=True)
    rim = first[cnt == 1]
    q = np.concatenate([T[:, [0, 1], :2], T[:, [1, 2], :2], T[:, [2, 0], :2]])[rim]
    per = np.bincount(np.tile(lab, 3)[rim], np.hypot(*(q[:, 1] - q[:, 0]).T), m)
    root = np.sqrt(np.maximum(per ** 2 - 16 * area, 0))
    P = P[:, :2].reshape(-1, 6)
    o = np.argsort(lab, kind="stable")
    at = np.flatnonzero(np.r_[True, np.diff(lab[o]) != 0])
    lo = np.minimum(np.minimum(P[o, 0:2], P[o, 2:4]), P[o, 4:6])
    hi = np.maximum(np.maximum(P[o, 0:2], P[o, 2:4]), P[o, 4:6])
    reach = np.hypot(*(np.maximum.reduceat(hi, at) - np.minimum.reduceat(lo, at)).T)
    return lab, area, (per - root) / 4, (per + root) / 4, reach


def assign(roads, C, D, piece, wt):
    """For the samples C (n, 3) of the strips `piece`, with directions D (n, 2) and weights wt: the road (or -1), station, way
    off the place markings_rules gave it, and the place on the road (1 left edge, 0 middle, -1 right edge). A strip goes to one road, the one that
    has most of it and lies best; only what is left of it to the next."""
    n, inset = len(C), mr.R["edge_off"]
    kd = cKDTree(C[:, :2])
    got = []
    for k, r in enumerate(roads):
        reach = float(max((r.rawL).max(), (-r.rawR).max())) + 0.5
        near = kd.query_ball_point(r.X[::8], reach + 2.5)
        i = np.unique(np.concatenate([np.asarray(v, np.int64) for v in near]))
        if not len(i):
            continue
        d, j = cKDTree(r.X).query(C[i, :2])
        v = C[i, :2] - r.X[j]
        al, t = (v * r.T[j]).sum(1), (v * r.N[j]).sum(1)
        ok = (np.abs(al) < STEP) & (np.abs((D[i] * r.T[j]).sum(1)) > ALONG) & (np.abs(C[i, 2] - r.z[j]) < 1.5) & \
            (t < np.maximum(r.rawL[j], r.eL[j]) + 0.6) & (t > np.minimum(r.rawR[j], r.eR[j]) - 0.6)
        oc, half = (r.oldL[j] + r.oldR[j]) / 2, (r.eL[j] - r.eR[j]) / 2
        way = np.abs(np.stack([t - r.oldR[j] - inset, np.where(half > 1.5, t - oc, 9.0), t - r.oldL[j] + inset]))
        c = (r.eL[j] + r.eR[j]) / 2                       # or where this step has laid them already
        way = np.minimum(way, np.abs(np.stack([t - r.eR[j] - inset, np.where(half > 1.5, t - c, 9.0), t - r.eL[j] + inset])))
        pl, way = way.argmin(0) - 1, way.min(0)
        got.append(np.stack([i, np.full(len(i), k), r.s[j] + al, way, pl,
                             1.5 - np.minimum(way, 1.0) + 0.5 * min(r.L, 1000.0) / 1000 -
                             0.4 * (np.minimum(r.s[j], r.L - r.s[j]) < 4.0)], 1)[ok])     # (there it lies on the other road)
    G = np.concatenate(got) if got else np.zeros((0, 6))
    road, out = np.full(n, -1), np.zeros((n, 3))
    if not len(G):
        return road, out[:, 0], out[:, 1], out[:, 2].astype(int)
    i, k = G[:, 0].astype(int), G[:, 1].astype(int)
    pair, inv = np.unique(piece[i] * len(roads) + k, return_inverse=True)
    strip = pair // len(roads)
    place = np.zeros((len(pair), 3))
    np.add.at(place, (inv, G[:, 4].astype(int) + 1), wt[i])
    side = place.argmax(1) - 1                           # one strip has one place on a road
    for _ in range(4):
        free = (road[i] < 0) & (G[:, 4] == side[inv])
        score = np.bincount(inv, wt[i] * G[:, 5] * free, len(pair))
        o = np.lexsort((-score, strip))
        first = np.zeros(len(pair), bool)
        first[o[np.r_[True, np.diff(strip[o]) != 0]]] = True
        q = free & first[inv]
        if not q.any():
            break
        road[i[q]], out[i[q]] = k[q], G[q, 2:5]
    return road, out[:, 0], out[:, 1], out[:, 2].astype(int)


# ---------------------------------------------------------------------- the new lines
def edge_runs(iv):
    """[(a, b, solid)] of an edge line from the strips [(a, b)] of the old one: continuous stretches and guide lines."""
    solid = mr.merge([(a, b) for a, b in iv if b - a >= GUIDE], CLOSE)
    guide = mr.merge([(a, b) for a, b in iv if b - a < GUIDE], GUIDE_GAP)
    guide = [g for g in mr.subtract(guide, solid) if g[1] - g[0] >= MIN_LINE]
    out, keep = list(solid), []
    for a, b in guide:
        touch = [min(abs(a - y) for _, y in solid) < CLOSE, min(abs(b - x) for x, _ in solid) < CLOSE] if solid else [False] * 2
        if all(touch) and b - a < GUIDE_MIN:
            out.append((a, b))
        else:
            keep.append((a, b))
    solid = mr.merge(out, CLOSE)
    # a guide line fills the way to the continuous line beside it
    done = []
    for a, b in keep:
        y = max([y for _, y in solid if -0.5 < a - y < CLOSE], default=None)
        x = min([x for x, _ in solid if -0.5 < x - b < CLOSE], default=None)
        done.append((a if y is None else y + 0.5, b if x is None else x - 0.5))
    return [(a, b, True) for a, b in solid] + [(a, b, False) for a, b in done]


def centre_runs(iv, no):
    """[(a, b, dash or 0)] of a centre line: 0 continuous, else the length of its dashes (PATTERN). `no`: no line may be
    added there (crossings)."""
    solid = mr.merge([(a, b) for a, b in iv if b - a > SOLID], 1.0)
    dash = [(a, b) for a, b in sorted(iv) if b - a <= SOLID and not any(x - 0.1 <= a and b <= y + 0.1 for x, y in solid)]
    if not dash:
        return [(a, b, 0) for a, b in solid]
    ln = np.array([b - a for a, b in dash])
    kind = np.clip(np.round(ln), 1, 4).astype(int)
    for i in range(len(dash)):                          # a dash cut short is of the kind of its neighbours
        side = [j for j in (i - 1, i + 1) if 0 <= j < len(dash) and
                max(dash[j][0] - dash[i][1], dash[i][0] - dash[j][1]) < 8.0]
        if side and all(kind[j] == kind[side[0]] for j in side) and ln[i] < kind[side[0]] - 0.3:
            kind[i] = kind[side[0]]
    out, i = [], 0
    while i < len(dash):
        j, (d, g) = i, PATTERN[kind[i]]
        while j + 1 < len(dash) and kind[j + 1] == kind[i] and dash[j + 1][0] - dash[j][1] < 2 * g + d and \
                not any(x < dash[j + 1][0] and y > dash[j][1] for x, y in no + solid):
            j += 1
        out.append((dash[i][0], dash[j][1], int(kind[i])))
        i = j + 1
    return [(a, b, 0) for a, b in solid] + out


def even(a, b, d, g):
    """Dashes d m long about g m apart that fill (a, b) from end to end."""
    if b - a <= d:
        return [(a, b)]
    n = max(int(round((b - a - d) / (d + g))), 1)
    p = (b - a - d) / n
    return [(a + k * p, a + k * p + d) for k in range(n + 1)]


def centre(r):
    """The offsets of the centre line. At the ends of a road the edges are those of the road it meets, and the middle of the
    two swings sideways: there it stays within END_MOVE of where markings_rules had it."""
    t, old = (r.eL + r.eR) / 2, (r.oldL + r.oldR) / 2
    over = (t - old) - np.clip(t - old, -END_MOVE, END_MOVE)
    end = np.interp(np.minimum(r.s, r.L - r.s), END, (1.0, 0.0))
    return t - gaussian_filter1d(over * end, 3.0 / STEP, mode="nearest")


def edge_line(r, pl):
    """The offsets of the edge line on the left (pl 1) or on the right (-1)."""
    e, raw = (r.eL, r.rawL) if pl > 0 else (-r.eR, -r.rawR)
    return pl * inside(e - mr.R["edge_off"], raw - ON_ASPHALT - 0.01)


def astray(roads, C, piece, wt, road, st, place, n):
    """Which of the n strips stay as they are, because their new line would go astray: at the end of a road, where it turns
    into the other one, or an edge line well inside of the asphalt edge the old one followed (an island beside the lane)."""
    move, (end, wrong, short) = np.zeros(len(C)), np.zeros((3, len(C)), bool)
    o = np.lexsort((place, road))
    o = o[road[o] >= 0]
    for g in np.split(o, np.flatnonzero((np.diff(road[o]) != 0) | (np.diff(place[o]) != 0)) + 1):
        if not len(g):
            continue
        r, pl = roads[road[g[0]]], int(place[g[0]])
        j = r.idx(st[g])
        t = ((C[g, :2] - r.X[j]) * r.N[j]).sum(1)
        new = centre(r) if pl == 0 else edge_line(r, pl)
        move[g] = np.abs(new[j] - t)
        short[g] = r.L < SHORT_ROAD
        end[g] = (np.minimum(st[g], r.L - st[g]) < END[0])
        if pl:
            wrong[g] = (pl * (t - new[j]) > 0) & (np.abs(pl * ((r.rawL if pl > 0 else r.rawR)[j] - t) - mr.R["edge_off"]) < 0.35)
    tot = np.maximum(np.bincount(piece, wt, n), 1e-9)
    mean = np.bincount(piece, wt * move, n) / tot
    return (np.bincount(piece, wt * short, n) > 0.5 * tot) | (mean > STRAY_END) & (np.bincount(piece, wt * end, n) > 0.5 * tot) | \
        (mean > STRAY_EDGE) & (np.bincount(piece, wt * wrong, n) > 0.7 * tot)


def inside(t, lim):
    """The offsets t of an edge line, drawn in smoothly where the asphalt is a little narrower (lim) than the curve."""
    over = np.maximum(t - lim, 0)
    over[over > DRAW_IN] = 0
    if not over.any():
        return t
    k = 1.5 / STEP
    return t - gaussian_filter1d(grey_dilation(over, size=2 * int(round(3 * k)) + 1, mode="nearest"), k, mode="nearest")


def beside(r, off):
    """The line at the offsets off (per station) of road r, a point per station: without the loops it makes where a bend is
    tighter than the offset, and without corners."""
    P = r.X + r.N * off[:, None]
    fwd = (np.gradient(P, axis=0) * r.T).sum(1) > 0.25 * STEP
    if fwd.sum() > 2:
        P = np.column_stack([np.interp(r.s, r.s[fwd], P[fwd, i]) for i in (0, 1)])
    k = 1.5 / STEP
    Q = np.concatenate([2 * P[0] - P[:0:-1], P, 2 * P[-1] - P[-2::-1]])
    return gaussian_filter1d(Q, k, axis=0, mode="nearest")[len(P) - 1:2 * len(P) - 1]


def lay(r, pieces, off, allowed, width):
    """[(P (n, 2), z hint (n,), width)] of the pieces [(a, b)] of a line at the offsets off (per station) of road r."""
    out, line = [], beside(r, off)
    for a, b in pieces:
        a, b = max(a, 0.0), min(b, r.L)
        if b - a < min(MIN_LINE, 0.4):
            continue
        s = np.unique(np.r_[a, np.arange(math.ceil(a / STEP + 0.2) * STEP, b - 0.1, STEP), b])
        ok = allowed[r.idx(s)]
        for i0, i1 in runs(ok):
            if i1 - i0 >= 2 and s[i1 - 1] - s[i0] >= 0.4:
                q = s[i0:i1]
                out.append((np.column_stack([r.interp(line[:, i], q) for i in (0, 1)]), r.interp(r.z, q) - 0.1, width))
    return out


def strip_tris(P, zh, width, S):
    """The strip along P on the road faces S; faces up."""
    T = np.gradient(P, axis=0)
    T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
    n = np.column_stack([-T[:, 1], T[:, 0]]) * width / 2
    Q = np.concatenate([P + n, P - n, P])
    z = S.height(Q[:, 0], Q[:, 1], "near", np.tile(zh, 3))
    z = np.where(np.abs(z - np.tile(zh, 3)) < mr.Z_TOL + 0.3, z, np.nan).reshape(3, -1)
    zl, zr = (np.where(np.isfinite(e), e, z[2]) for e in z[:2])
    L, R = np.column_stack([P + n, zl + LIFT]), np.column_stack([P - n, zr + LIFT])
    t = np.stack([R[:-1], R[1:], L[1:], R[:-1], L[1:], L[:-1]], 1).reshape(-1, 3, 3)
    return t[np.isfinite(t[:, :, 2]).all(1)]


def polygon_tris(g, zh, S):
    """The triangles of a polygon on the road faces S near the height zh; faces up."""
    out = []
    for p in shapely.get_parts(g):
        if p.geom_type != "Polygon" or p.area < 0.002:
            continue
        V = shapely.get_coordinates(shapely.get_parts(shapely.constrained_delaunay_triangles(shapely.segmentize(p, 0.5))))
        V = V.reshape(-1, 4, 2)[:, :3]
        turn = mr.cross2(V[:, 1] - V[:, 0], V[:, 2] - V[:, 0]) < 0
        V[turn] = V[turn][:, ::-1]
        z = S.height(V[:, :, 0].ravel(), V[:, :, 1].ravel(), "near", np.full(V.size // 2, zh)).reshape(-1, 3)
        ok = (np.abs(z - zh) < mr.Z_TOL + 0.5).all(1)          # (nan: off the road)
        out.append(np.concatenate([V, z[:, :, None] + LIFT], 2)[ok])
    return np.concatenate(out) if out else np.zeros((0, 3, 3))


def zona(W, lab, reach, area, S):
    """The E of every ZONE becomes an A: (which triangles go, the new ones, how many). An E is told by its shape: laid over the
    glyph markings_rules draws, either way up."""
    E, A = mr.glyph_shape("E"), mr.glyph_shape("A")
    gone, new, n = np.zeros(len(W), bool), [], 0
    if E is None or A is None:
        return gone, new, n
    E = shapely.union_all(shapely.get_parts(E))
    o = np.argsort(lab, kind="stable")
    at = np.r_[0, np.cumsum(np.bincount(lab))]
    h = mr.R["zone_letter_h"]
    for k in np.flatnonzero((reach > h) & (reach < 1.6 * h) & (area > 0.15) & (area < 0.6 * h)):
        t = o[at[k]:at[k + 1]]
        P = W[t].reshape(-1, 3)
        shape = shapely.union_all(shapely.polygons(W[t][:, :, :2]))
        box = shapely.get_coordinates(shapely.minimum_rotated_rectangle(shape))
        if len(box) != 5:
            continue
        a, b = box[1] - box[0], box[2] - box[1]
        up, across = (a, b) if np.hypot(*a) > np.hypot(*b) else (b, a)
        if abs(np.hypot(*up) - h) > 0.08:
            continue
        for u in (up, -up):
            right = np.array([u[1], -u[0]]) / np.hypot(*u) * np.hypot(*across)
            c = box[:4].mean(0) - (u + right) / 2
            m = [right[0], u[0], right[1], u[1], c[0], c[1]]              # of the unit box
            g = shapely.affinity.affine_transform(E, m)
            if shape.intersection(g).area > 0.93 * shape.union(g).area:
                tris = polygon_tris(shapely.affinity.affine_transform(A, m), float(np.median(P[:, 2])) - LIFT, S)
                if len(tris):
                    gone[t] = True
                    new.append(tris)
                    n += 1
                break
    return gone, new, n


def at_bedigliora(roads, W, S):
    """What SWISSIMAGE shows at the junction of the wayside cross, and the rules did not lay (the three roads are of one class):
    the school's road gives way, and ZONA 30 on its lane down, a few metres south of the cross."""
    r = min(roads, key=lambda r: np.hypot(*(r.X - BEDIGLIORA["main"]).T).min() - min(r.L, 200.0) * 0.01)
    if np.hypot(*(r.X - BEDIGLIORA["main"]).T).min() > 4.0:
        return []                                       # another part of the map
    mid = BEDIGLIORA["zone"][0] + unit(BEDIGLIORA["zone"][1] - BEDIGLIORA["zone"][0]) * 1.2
    if (np.hypot(*(W.mean(1)[:, :2] - mid).T) < 1.0).any():
        return []                                       # it is there already
    south = 1 if (BEDIGLIORA["cross"] - r.X[np.hypot(*(r.X - BEDIGLIORA["main"]).T).argmin()]) @ \
        r.N[np.hypot(*(r.X - BEDIGLIORA["main"]).T).argmin()] > 0 else -1
    e = r.eL if south > 0 else r.eR
    out = []
    line = beside(r, e - south * (mr.R["edge_off"] - 0.35))        # a hand's breadth outside of the guide line
    base, height, gap = mr.R["tooth"]
    a, b = (np.hypot(*(line - p).T).argmin() for p in BEDIGLIORA["give_way"])
    a, b = r.s[min(a, b)], r.s[max(a, b)]
    n = int((b - a + gap) // (base + gap))
    for k in range(n):
        s = a + (b - a - n * base - (n - 1) * gap) / 2 + k * (base + gap)
        p, q = (np.array([r.interp(line[:, i], x) for i in (0, 1)]) for x in (s, s + base))
        away = np.array([-(q - p)[1], (q - p)[0]]) * south / base
        out.append(polygon_tris(shapely.Polygon([p, q, (p + q) / 2 + away * height]), float(r.interp(r.z, s)) - 0.1, S))
    foot, to = BEDIGLIORA["zone"]
    fwd = unit(to - foot)
    zh = float(S.height(*foot[:, None], "near", np.array([r.z[r.idx(a)]]))[0])
    text = mr.text_polys("30", foot, fwd, mr.R["zone_digit_h"], 2.0, stroke=0.2, gap=0.3)
    text += mr.text_polys("ZONA", foot + fwd * (mr.R["zone_digit_h"] + 0.8), fwd, mr.R["zone_letter_h"], 2.4, stroke=0.16)
    return out + [polygon_tris(p, zh, S) for p in text]


def straighten(roads, W, Y, S, log=print):
    """The white paint again: (triangles, figures). W, Y: the white and yellow triangles, S: the paved faces."""
    lab, area, width, length, reach = strips(W)
    is_line = (width > LINE_W[0]) & (width < LINE_W[1]) & (length > LINE_LEN) & (length > 1.4 * width) & \
        ((reach > np.where(length < 4.5, 0.97, 0.9) * length) | (length > SOLID))     # (a letter's strokes are longer than the letter)
    e = np.stack([W[:, 1] - W[:, 0], W[:, 2] - W[:, 1], W[:, 0] - W[:, 2]], 1)[:, :, :2]
    ln = np.hypot(e[:, :, 0], e[:, :, 1])
    mid = np.argsort(ln, 1)[:, 1]                       # of the triangles of a strip the middle edge runs along it
    k = np.arange(len(W))
    D = e[k, mid] / np.maximum(ln[k, mid], 1e-9)[:, None]
    # of a short strip the way as a whole: in its last sliver the middle edge runs across
    P = W[:, :, :2] - (np.stack([np.bincount(lab, W[:, :, i].mean(1)) / np.bincount(lab) for i in (0, 1)], 1))[lab][:, None]
    xx, yy, xy = (np.bincount(lab, (P[:, :, a] * P[:, :, b]).sum(1)) for a, b in ((0, 0), (1, 1), (0, 1)))
    way = np.arctan2(2 * xy, xx - yy) / 2
    whole = length[lab] < 2.0
    D[whole] = np.column_stack([np.cos(way), np.sin(way)])[lab[whole]]
    use = np.flatnonzero(is_line[lab])
    # samples along every strip (the triangles of a straight one may be long)
    m = np.maximum(np.ceil(ln[use, mid[use]] / 0.5).astype(int), 1)
    idx = np.repeat(use, m)
    f = (np.arange(len(idx)) - np.repeat(np.cumsum(m) - m, m) + 0.5) / np.repeat(m, m) - 0.5
    C = W[idx].mean(1)
    C[:, :2] += D[idx] * (f * ln[idx, mid[idx]] * (m.repeat(m) > 1))[:, None]
    piece = lab[idx]
    wt = np.repeat(area_of(W[use]) / m, m)
    road, st, off, place = assign(roads, C, D[idx], piece, wt)
    # a strip goes as a whole: enough of it on roads, a centre line not far from the middle
    tot = np.bincount(piece, wt, len(area))
    on = np.bincount(piece, wt * (road >= 0), len(area))
    odd = np.bincount(piece, wt * ((road >= 0) & (place == 0) & (np.abs(off) > SAME_PLACE)), len(area))
    gone = is_line & (on > SHARE * np.maximum(tot, 1e-9)) & (odd < 0.3 * np.maximum(on, 1e-9))
    gone &= ~astray(roads, C, piece, wt, road, st, place, len(area))
    use = gone[piece] & (road >= 0)
    # (road, place, strip) -> from, to
    key = np.stack([road[use], place[use], piece[use]], 1)
    K, inv = np.unique(key, axis=0, return_inverse=True)
    inv = inv.ravel()
    lo, hi = np.full(len(K), np.inf), np.full(len(K), -np.inf)
    np.minimum.at(lo, inv, st[use])
    np.maximum.at(hi, inv, st[use])
    pad = np.minimum(0.25, length[K[:, 2]] / 2)
    lo, hi = lo - pad, hi + pad
    short = length[K[:, 2]] < 2.0                       # so short that its own length says it better
    c = (lo + hi) / 2
    lo, hi = np.where(short, c - length[K[:, 2]] / 2, lo), np.where(short, c + length[K[:, 2]] / 2, hi)
    cross = cKDTree(Y[:, :, :2].mean(1)) if len(Y) else None
    new, rep = [], {"strips": int(is_line.sum()), "strips_laid_again": int(gone.sum()), "roads": len(roads),
                    "old_m": round(float(length[gone].sum())), "kept_m": round(float(length[is_line & ~gone].sum()))}
    inset, w = mr.R["edge_off"], mr.R["w"]
    first = np.flatnonzero(np.r_[True, (np.diff(K[:, :2], axis=0) != 0).any(1)]) if len(K) else np.zeros(0, int)
    slot, seen = first[np.searchsorted(first, inv, "right") - 1] if len(K) else inv, C[use][:, :2]
    for i, j in zip(first, np.r_[first[1:], len(K)]):
        r, pl = roads[K[i, 0]], int(K[i, 1])
        iv = [(float(a), float(b)) for a, b in zip(lo[i:j], hi[i:j]) if b - a > 0.2]
        if pl == 0:
            t = centre(r)
            no = mr.merge([(a, a + STEP) for a in r.s[np.isfinite(cross.query(r.at(r.s, t), distance_upper_bound=0.9)[0])]], 1.5) \
                if cross is not None else []
            got = centre_runs(iv, no)
            pieces = [p for a, b, d in got for p in ([(a, b)] if not d else even(a, b, *PATTERN[d]))]
            pieces = mr.subtract(pieces, no) if any(b - a > SOLID for a, b in pieces) else pieces
            allowed = (t < r.rawL - ON_ASPHALT) & (t > r.rawR + ON_ASPHALT)
        else:
            t = edge_line(r, pl)
            got = edge_runs(iv)
            pieces = [p for a, b, solid in got for p in ([(a, b)] if solid else even(a, b, *mr.R["guide"]))]
            allowed = pl * ((r.rawL if pl > 0 else r.rawR) - t) > ON_ASPHALT
        # at the end of a road not beyond the old line: there the road's axis runs on over the lanes of the other one
        end = np.minimum(r.s, r.L - r.s) < END[0]
        allowed[end] &= np.isfinite(cKDTree(seen[slot == i]).query(r.at(r.s, t)[end], distance_upper_bound=END_PAST)[0])
        new += lay(r, pieces, t, allowed & r.paved, w)
    tris = [strip_tris(P, z, ww, S) for P, z, ww in new]
    # a scrap of an old line beside a new one goes too
    if new:
        at = np.concatenate([P for P, _, _ in new])
        kd = cKDTree(at)
        mid = np.stack([np.bincount(lab, W[:, :, i].mean(1)) / np.bincount(lab) for i in (0, 1)], 1)
        gone |= is_line & (length < SCRAP) & np.isfinite(kd.query(mid, distance_upper_bound=0.6)[0])
        # a dash a little further from a new line along it (the middle of the lanes has moved)
        way = np.concatenate([np.gradient(P, axis=0) for P, _, _ in new])
        d, j = kd.query(mid, distance_upper_bound=SCRAP_BESIDE)
        some = is_line & (length > GUIDE) & (length < SCRAP + 0.3) & np.isfinite(d)
        run = np.zeros((len(area), 2))
        run[lab] = D                                    # (any triangle of a short strip runs its way)
        v = way[np.minimum(j, len(way) - 1)]
        gone |= some & (np.abs((run * v).sum(1)) > 0.97 * np.hypot(*v.T))
        # and the last dashes of a guide line (in a hairpin some lie nearest to no place on the road)
        dash = np.flatnonzero(is_line & (length < GUIDE))
        _, chain = connected_components(cKDTree(mid[dash]).sparse_distance_matrix(cKDTree(mid[dash]), 1.3), directed=False)
        gone[dash] |= np.bincount(chain, gone[dash])[chain] > 0.5 * np.bincount(chain)[chain]
        few = np.bincount(chain, ~gone[dash])[chain] < 5
        gone[dash] |= few & np.isfinite(kd.query(mid[dash], distance_upper_bound=SCRAP_BESIDE)[0])
    letters, more, rep["zona"] = zona(W, lab, reach, area, S)
    more += at_bedigliora(roads, W, S)
    rep["new_m"] = round(sum(float(np.hypot(*np.diff(P, axis=0).T).sum()) for P, _, _ in new))
    log("straight_lines:", rep, flush=True)
    return np.concatenate([W[~gone[lab] & ~letters]] + tris + more), rep, new


def flat_faces(T):
    """The faces a line may lie on: not the slopes of the edges of the asphalt (road_lips, 24 degrees)."""
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    return T[n[:, 2] > FLAT * np.maximum(np.linalg.norm(n, axis=1), 1e-12)]


def area_of(T):
    return np.abs(mr.cross2(T[:, 1, :2] - T[:, 0, :2], T[:, 2, :2] - T[:, 0, :2])) / 2


# ---------------------------------------------------------------------- 4. the step
def shapes_of(L, zi, tris, compiled, old):
    """{file: bytes} of the tiles of roads/markings and their rows, from {material: triangles}. old: the rows there are, by
    tile: they keep their persistentId and what later steps set on them."""
    import tempfile
    import cdae
    import dae2cdae
    import optimize_level
    import perf_distance
    builders = {}
    for mat, T in sorted(tris.items()):
        key = np.floor(T.mean(1)[:, :2] / TILE).astype(int)
        for k in np.unique(key, axis=0):
            V = T[(key == k).all(1)].reshape(-1, 3)
            builders.setdefault(tuple(k.tolist()), bng.MeshBuilder()).add(mat, V, uvs=V[:, :2],
                                                                           normals=np.repeat([[0, 0, 1.0]], len(V), 0))
    files, rows = {}, []
    with tempfile.TemporaryDirectory(prefix="straight_lines_") as tmp:
        for (tx, ty), mb in sorted(builders.items()):
            stem = f"art/shapes/roads/markings_net_{tx:+03d}_{ty:+03d}"
            origin = np.array([(tx + 0.5) * TILE, (ty + 0.5) * TILE, 0.0])
            f = os.path.join(tmp, "m.dae")
            mb.write_dae(f, name=f"markings_net_{tx}_{ty}", origin=origin)
            text = open(f, encoding="utf-8").read()
            data = (optimize_level.optimize_dae([(text, np.zeros(3))], f"roads/markings_net_{tx}_{ty}.dae")[0] or text).encode()
            rel = stem + (".cdae" if compiled else ".dae")
            if compiled:
                data = dae2cdae.compile_bytes(data)
                if zi.NameToInfo.get(f"{L.lv}/{rel}"):          # the size at which perf_distance stops drawing it
                    with open(f, "wb") as h:
                        h.write(data)
                    perf_distance.set_last_size(f, cdae.decode(zi.read(f"{L.lv}/{rel}"))["smallestVisibleSize"])
                    data = open(f, "rb").read()
            files[f"{L.lv}/{rel}"] = data
            row = old.get((tx, ty)) or bng.tsstatic(f"/{L.lv}/{rel}", origin, collision=False, decal=False)
            rows.append({**row, "shapeName": f"/{L.lv}/{rel}"})
    return files, rows


def straight_lines_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    L = LevelShapes(zi, f"levels/{LEVEL_NAME}")
    rep = {"marking_shapes": 0}
    mine, net, names = [], {}, {}
    for s in L.shapes:
        if s.group == GROUP and NET_SHAPE.search(s.file):
            mine.append(s.file)
            names.update({plain(m): m for m, _, _ in parts_of(zi.read(s.file), s.file)})      # (in a Ticino zone with a hash)
            for m, T in L.tris(s):
                net.setdefault(m, []).append(T)
    net = {m: np.concatenate(T) for m, T in net.items()}
    rep["marking_shapes"] = len(mine)
    if WHITE not in net:
        print("straight_lines: no lines here", flush=True)
        return _done(rep, report, t0)
    faces = {}
    for s in L.shapes:
        if s.group == "roads/surfaces":
            for m, T in L.tris(s, keep=lambda m: m in ROAD_MATS or m in CARRIAGE_MATS):
                faces.setdefault(m, []).append(flat_faces(T))
    items = f"{L.lv}/main/MissionGroup/AIRoads/items.level.json"
    paved, on = ([t for m in M for t in faces.get(m, []) if len(t)] for M in (faces, CARRIAGE_MATS))
    roads = long_roads([json.loads(ln) for ln in zi.read(items).decode("utf-8").splitlines() if ln.strip()]) \
        if on and items in zi.NameToInfo else []
    if not roads:
        print("straight_lines: no roads here", flush=True)
        return _done(rep, report, t0)
    S, carr = TriSurface(np.concatenate(paved)), TriSurface(np.concatenate(on))
    measure(roads, carr)
    white, more, _ = straighten(roads, net[WHITE], net.get(YELLOW, np.zeros((0, 3, 3))), S)
    rep.update(more)
    net[WHITE] = white
    rows_name = f"{L.lv}/main/MissionGroup/{GROUP}/items.level.json"
    rows = [json.loads(ln) for ln in zi.read(rows_name).decode("utf-8").splitlines() if ln.strip()]
    old, keep = {}, []
    for o in rows:
        m = re.search(r"/roads/markings_net_([-+]\d+)_([-+]\d+)\.c?dae$", o.get("shapeName", ""))
        if m:
            old[int(m.group(1)), int(m.group(2))] = o
        elif o.get("shapeName", "").lstrip("/") not in mine:
            keep.append(o)
    files, new = shapes_of(L, zi, {names[m]: T for m, T in net.items()}, all(f.endswith(".cdae") for f in mine), old)
    parent = next((o["__parent"] for o in rows if "__parent" in o), "markings")
    for o in new:
        o["__parent"] = parent
    out = {f: None for f in mine if f not in files}
    out.update(files)
    out[rows_name] = ("\n".join(json.dumps(o, separators=(",", ":")) for o in keep + new) + "\n").encode("utf-8")
    write_files(zi, out)
    rep["new_shapes"] = len(files)
    return _done(rep, report, t0)


def _done(rep, report, t0):
    rep["seconds"] = round(time.time() - t0)
    print("straight_lines:", json.dumps(rep), flush=True)
    if report:
        json.dump(rep, open(report, "w"), indent=1)
    return 0


if __name__ == "__main__":
    straight_lines_step(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
