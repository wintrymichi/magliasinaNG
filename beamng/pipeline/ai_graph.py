"""The AI roads as the game's navgraph reads them (finish step ai_graph, v3.3; issue #83).

BeamNG builds the traffic's graph from the DecalRoads in map.lua (linkMap). With autoJunction on (the default) it
joins ANY two nodes of different roads whose distance in plan is under the larger of their half widths, whatever
their heights (mergeOverlappingNodes), and then snaps road ends onto nearby edges (T junctions), splits crossing edges
(X junctions) and nodes close to edges (mergeNodesToLines). On this map that made:
- the two one-way pieces round a splitter island (islands.island_lanes) one node again: a path from one lane into the
  other, the traffic drove against the arrows at the islands; the rings of small roundabouts were cut across;
- phantom junctions between roads a few metres apart: the Cantonale above Magliaso joined to the alley beside it
  (tlm_1052, 1.8 m lower), where an AI car turned in and rolled over (v3.2 test, 12_ai_fermo.jpg);
- junctions between roads one over the other (up to 2.5 m apart in height).

This step makes the network explicit, so the game builds exactly the graph the roads mean:
- every node shared by two roads is a road END (roads are split there) and all the ends at one point take one width
  (map.lua joins end nodes in its first pass only when their half widths differ by less than 0.1 m; otherwise
  optimizeNodes removes the through road's node before the join and the side road is left hanging);
- every road has autoJunction false: only end nodes join (map.lua noMerge);
- kinks: nodes that turn the road back on itself or zigzag (left by welds and island cuts) go, junctions stay;
- roundabout rings: the junction nodes of a ring onto the ring's circle (a ring with notches at its arms makes the
  traffic swerve);
- traffic only where a car fits: roads narrower than NARROW m, steeper than STEEP over 10 m, and short dead-end
  branches (driveways, stubs under STUB_TREE m) are gatedRoad (map.lua: private; the traffic does not drive there,
  the player and an AI sent there still can); then, on the DIRECTED graph (one-way roads one way), every piece the
  gating cut off is joined back by the shortest gated chain there and back (reconnect), so all traffic roads are
  one strongly connected network (a car can always get back);
- two roads along the same nodes are one link in map.lua: opposite one-way twins on one line lost a direction (Agno's
  centre could be entered and not left); they become one two-way road (coincident);
- the player's spawn points (SpawnSpheres) off the AI lanes, on the nearest parking spot (the traffic queued behind
  the player's car parked mid-road at spawn_magliaso; the spot leaves the parked cars' sites) or on a quiet gated
  lane the traffic does not take.

Idempotent: the gating is chosen again from scratch (roads closed to general traffic, drivability BANNED, stay
gated), a second run finds nothing to split, kink or snap, and the spawns already off the lanes.
Checked offline with the game's own map.lua (navsim harness in the thread's project folder, not in the repo).
"""
import json, os, sys, time, collections
import numpy as np
import shapely
from scipy.spatial import cKDTree
from config import LEVEL_NAME

AI_ITEMS = "main/MissionGroup/AIRoads/items.level.json"
SPAWN_ITEMS = "main/MissionGroup/PlayerDropPoints/items.level.json"
JOIN, JOIN_DZ = 0.05, 0.5        # m: nodes of two roads this close (plan, height) are one junction
KINK = 60.0                      # deg: an interior node turning more than this is a kink...
KINK_BACK = 110.0                # ...and always one turning more than this (the road turns back)
KINK_SEG = 4.0                   # m: a kink under KINK_BACK goes only when one of its segments is shorter
RING_MAX, RING_OFF = 400.0, 0.6  # m: a roundabout ring at most this long; junction nodes further off its circle move
NARROW = 3.5                     # m: median width under which a road is no traffic road
STEEP = 0.18                     # rise over 10 m above which a road is no traffic road
STUB_TREE = 300.0                # m: dead-end branches shorter than this in all are no traffic roads
KEEP = ("strada_cantonale",)     # never gated
RECONNECT = 0.3                  # km: a piece of traffic roads cut off by the gating at least this long is joined back
SPAWN_R = 120.0                  # m: a parking spot this close to a spawn takes it
SPAWN_CLEAR = 1.0                # m: the spot's middle at least half the road width + this from a traffic lane
LANE_CLEAR = 4.0                 # m: a spawn on a quiet (gated) lane this far from the traffic roads' edges
LANE_ROAD = 3.0                  # m: the narrowest quiet lane a spawn may stand on


def read_items(path):
    return [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]


def write_items(path, rows):
    data = "\n".join(json.dumps(r, separators=(",", ":")) for r in rows) + "\n"
    if os.path.exists(path):
        if open(path, encoding="utf-8").read() == data:
            return False
        os.remove(path)                       # a new file: the level may be a hard-linked copy
    with open(path, "w", encoding="utf-8") as f:
        f.write(data)
    return True


# --------------------------------------------------------------------------------------------- junctions
class Nodes:
    """Every node of every road; groups = the nodes of different roads at one point (JOIN, JOIN_DZ)."""

    def __init__(self, roads):
        self.P = np.concatenate([np.asarray(o["nodes"], float)[:, :3] for o in roads])
        self.own = np.concatenate([np.full(len(o["nodes"]), i) for i, o in enumerate(roads)])
        self.idx = np.concatenate([np.arange(len(o["nodes"])) for o in roads])
        self.base = np.r_[0, np.cumsum([len(o["nodes"]) for o in roads])]
        par = list(range(len(self.P)))

        def find(a):
            while par[a] != a:
                par[a] = par[par[a]]
                a = par[a]
            return a
        for a, b in cKDTree(self.P[:, :2]).query_pairs(JOIN):
            if abs(self.P[a, 2] - self.P[b, 2]) < JOIN_DZ:
                ra, rb = find(a), find(b)
                if ra != rb:
                    par[ra] = rb
        g = collections.defaultdict(list)
        for a in range(len(self.P)):
            g[find(a)].append(a)
        self.groups = [v for v in g.values() if len(v) > 1 and len(set(self.own[v])) > 1]
        self.shared = set(k for v in self.groups for k in v)

    def is_shared(self, road, i):
        return int(self.base[road] + i) in self.shared


def coincident(roads, rep):
    """Two roads along the same nodes are one link in map.lua (links[a][b]): of two one-way twins in opposite
    directions on one line (island_lanes with no room to move them apart) one direction was lost and Agno's centre
    could be entered but not left. Such roads become one road open in every direction any of them was (two-way
    for opposite twins), with the higher drivability; it stays gated only if both were."""
    P = [np.asarray(o["nodes"], float) for o in roads]
    starts = cKDTree(np.array([p[0, :2] for p in P]))

    def dirs(o, rev):
        if not o.get("oneWay"):
            return {1, -1}
        d = -1 if o.get("flipDirection") else 1
        return {-d if rev else d}
    drop, merged = set(), 0
    for i, p in enumerate(P):
        if i in drop or len(p) < 2:
            continue
        for j in starts.query_ball_point(p[-1, :2], JOIN) + starts.query_ball_point(p[0, :2], JOIN):
            if j <= i or j in drop or len(P[j]) != len(p):
                continue
            q = P[j]
            rev = bool(np.abs(q[::-1, :2] - p[:, :2]).max() < JOIN and np.abs(q[::-1, 2] - p[:, 2]).max() < JOIN_DZ)
            same = bool(np.abs(q[:, :2] - p[:, :2]).max() < JOIN and np.abs(q[:, 2] - p[:, 2]).max() < JOIN_DZ)
            if not (rev or same):
                continue
            a, b = roads[i], roads[j]
            d = dirs(a, False) | dirs(b, rev)
            if d == {1, -1}:
                if a.get("oneWay"):
                    merged += 1
                a["oneWay"] = False
                a.pop("flipDirection", None)
                a["lanesLeft"], a["lanesRight"] = 1, 1
            a["drivability"] = max(a["drivability"], b["drivability"])
            if not b.get("gatedRoad"):
                a.pop("gatedRoad", None)
            drop.add(j)
    roads[:] = [o for k, o in enumerate(roads) if k not in drop]
    rep["coincident_twins_merged"] = rep.get("coincident_twins_merged", 0) + merged
    rep["coincident_dropped"] = rep.get("coincident_dropped", 0) + len(drop)

def _turn(a, b, c):
    u, v = b - a, c - b
    lu, lv = np.hypot(*u), np.hypot(*v)
    if lu < 1e-6 or lv < 1e-6:
        return 180.0, lu, lv
    return float(np.degrees(np.arccos(np.clip(u @ v / lu / lv, -1, 1)))), lu, lv


def unkink(roads, rep):
    """Drop the interior nodes (never a junction or an end) that turn the road back (> KINK_BACK) or zigzag
    (> KINK with a segment under KINK_SEG m), and nodes repeating the previous one."""
    nodes = Nodes(roads)
    n = 0
    for r, o in enumerate(roads):
        N = [np.asarray(v, float) for v in o["nodes"]]
        keep = list(range(len(N)))
        fixed = {i for i in keep if i in (0, len(N) - 1) or nodes.is_shared(r, i)}
        changed = True
        while changed and len(keep) > 2:
            changed = False
            for j in range(1, len(keep) - 1):
                k = keep[j]
                if k in fixed:
                    continue
                ang, lu, lv = _turn(N[keep[j - 1]][:2], N[k][:2], N[keep[j + 1]][:2])
                if min(lu, lv) < 0.05 or ang > KINK_BACK or (ang > KINK and min(lu, lv) < KINK_SEG):
                    del keep[j]
                    n += 1
                    changed = True
                    break
        if len(keep) < len(N):
            o["nodes"] = [list(map(float, N[i])) for i in keep]
            o["position"] = o["nodes"][0][:3]
    rep["kink_nodes_dropped"] = rep.get("kink_nodes_dropped", 0) + n
    return n


def _circle(P):
    """Least-squares circle through the points P (n, 2): centre, radius, rms of the residuals."""
    A = np.column_stack([2 * P[:, 0], 2 * P[:, 1], np.ones(len(P))])
    b = (P ** 2).sum(1)
    (cx, cy, c), *_ = np.linalg.lstsq(A, b, rcond=None)
    r = float(np.sqrt(max(c + cx * cx + cy * cy, 0)))
    res = np.hypot(P[:, 0] - cx, P[:, 1] - cy) - r
    return np.array([cx, cy]), r, float(np.sqrt((res ** 2).mean()))


def _ring_circle(roads, ring, nodes):
    """Circle of a ring from its interior nodes (the junction nodes may stand off it: swissTLM3D's arms meet
    a few metres inside the ring on the small roundabouts)."""
    P = np.array([v[:2] for r in ring for i, v in enumerate(roads[r]["nodes"])
                  if 0 < i < len(roads[r]["nodes"]) - 1 and not nodes.is_shared(r, i)], float)
    if len(P) < 5:
        P = np.concatenate([np.asarray(roads[r]["nodes"], float)[:, :2] for r in ring])
    return _circle(P)


def rings(roads):
    """The roundabout rings: smallest directed cycles of one-way roads, at most RING_MAX m long and round
    (circle fit rms under 15 % of the radius, radius 5-45 m). Lists of road indices."""
    nodes = Nodes(roads)
    key = {}
    for g in nodes.groups:
        for k in g:
            key[k] = g[0]
    def end(r, last):
        k = int(nodes.base[r] + (len(roads[r]["nodes"]) - 1 if last else 0))
        return key.get(k, ("e", k))
    L = [shapely.LineString(np.asarray(o["nodes"])[:, :2]).length for o in roads]
    out_of = collections.defaultdict(list)
    for r, o in enumerate(roads):
        if o.get("oneWay") and len(o["nodes"]) >= 2:
            out_of[end(r, False)].append(r)
    found, seen = [], set()
    for r0, o in enumerate(roads):
        if not o.get("oneWay") or r0 in seen:
            continue
        start = end(r0, False)
        best = None
        stack = [(end(r0, True), [r0], L[r0])]
        while stack:
            at, path, ln = stack.pop()
            if at == start:
                if best is None or ln < best[1]:
                    best = (path, ln)
                continue
            if len(path) > 14:
                continue
            for r in out_of.get(at, []):
                if r not in path and ln + L[r] <= RING_MAX:
                    stack.append((end(r, True), path + [r], ln + L[r]))
        if best is None:
            continue
        c, rad, rms = _ring_circle(roads, best[0], nodes)
        if 5.0 <= rad <= 45.0 and rms < 0.15 * rad and best[1] > 4.0 * rad:
            ring = tuple(sorted(best[0]))
            if ring not in {tuple(sorted(f[0])) for f in found}:
                found.append((list(ring), c, rad))
                seen.update(ring)
    return found


def ring_snap(roads, rep):
    """The nodes of each ring (junction nodes with every road that shares them) moved radially onto the ring's
    circle when they lie more than RING_OFF m off it."""
    rs = rings(roads)
    nodes = Nodes(roads)
    grp = {}
    for g in nodes.groups:
        for k in g:
            grp[k] = g
    moved = 0
    for ring, c, rad in rs:
        c, rad, _ = _ring_circle(roads, ring, nodes)
        for r in ring:
            for i, v in enumerate(roads[r]["nodes"]):
                d = np.hypot(v[0] - c[0], v[1] - c[1])
                if abs(d - rad) <= RING_OFF or d < 1e-6:
                    continue
                x, y = c[0] + (v[0] - c[0]) * rad / d, c[1] + (v[1] - c[1]) * rad / d
                k = int(nodes.base[r] + i)
                for kk in grp.get(k, [k]):
                    q = roads[nodes.own[kk]]["nodes"][nodes.idx[kk]]
                    q[0], q[1] = float(x), float(y)
                moved += 1
    for o in roads:
        o["position"] = o["nodes"][0][:3]
    rep["rings"] = max(rep.get("rings", 0), len(rs))
    rep["ring_nodes_moved"] = rep.get("ring_nodes_moved", 0) + moved
    return moved


def split_at_junctions(roads, rep):
    """Every road split at each interior node it shares with another road (the pieces: <name>_<n>, chained by
    races.route_line), and the ends at one point given one width (the widest)."""
    nodes = Nodes(roads)
    nw = 0
    for g in nodes.groups:
        w = max(roads[nodes.own[k]]["nodes"][nodes.idx[k]][3] for k in g)
        for k in g:
            v = roads[nodes.own[k]]["nodes"][nodes.idx[k]]
            if v[3] != w:
                v[3] = float(w)
                nw += 1
    names = {o["name"] for o in roads}
    out, n = [], 0
    for r, o in enumerate(roads):
        N = o["nodes"]
        cuts = [i for i in range(1, len(N) - 1) if nodes.is_shared(r, i)]
        if not cuts:
            out.append(o)
            continue
        ends = [0] + cuts + [len(N) - 1]
        for p, (a, b) in enumerate(zip(ends[:-1], ends[1:])):
            if p == 0:
                q = dict(o)
            else:
                k = 1
                while f"{o['name']}_{k}" in names:
                    k += 1
                q = dict(o, name=f"{o['name']}_{k}")
                import bng
                q["persistentId"] = bng.pid()
                names.add(q["name"])
            q["nodes"] = [list(v) for v in N[a:b + 1]]
            q["position"] = q["nodes"][0][:3]
            out.append(q)
        n += 1
    roads[:] = out
    rep["roads_split"] = n
    rep["junction_widths_set"] = nw


# --------------------------------------------------------------------------------------------- traffic roads
def _grade(o):
    N = np.asarray(o["nodes"], float)
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(N[:, :2], axis=0).T))]
    if d[-1] < 10:
        return abs(N[-1, 2] - N[0, 2]) / 10.0
    s = np.arange(0, d[-1], 1.0)
    z = np.interp(s, d, N[:, 2])
    return float(np.abs(z[10:] - z[:-10]).max() / 10.0)


def traffic_roads(roads, rep):
    """gatedRoad on the roads no car of the traffic should take: narrow, steep, short dead-end branches."""
    def kept(o):
        return o["name"].startswith(KEEP)
    why = collections.Counter()
    km = collections.Counter()
    L = np.array([shapely.LineString(np.asarray(o["nodes"])[:, :2]).length for o in roads])
    for r, o in enumerate(roads):
        if o.get("gatedRoad") or kept(o):
            continue
        w = float(np.median(np.asarray(o["nodes"], float)[:, 3]))
        reason = "narrow" if w < NARROW else ("steep" if _grade(o) > STEEP else None)
        if reason:
            o["gatedRoad"] = True
            why[reason] += 1
            km[reason] += L[r] / 1000
    # dead-end branches: prune the traffic network's leaves; a pruned tree under STUB_TREE m is gated
    nodes = Nodes(roads)
    key = {}
    for g in nodes.groups:
        for k in g:
            key[k] = g[0]

    def ends(r):
        a = int(nodes.base[r])
        b = a + len(roads[r]["nodes"]) - 1
        return key.get(a, ("e", a)), key.get(b, ("e", b))
    E = {r: ends(r) for r in range(len(roads))}
    traffic = {r for r, o in enumerate(roads) if not o.get("gatedRoad") and o["drivability"] >= 0.25}
    alive = set(traffic)
    while True:
        deg = collections.Counter()
        for r in alive:
            a, b = E[r]
            deg[a] += 1
            deg[b] += 1
        drop = [r for r in alive if deg[E[r][0]] == 1 or deg[E[r][1]] == 1 or E[r][0] == E[r][1]]
        if not drop:
            break
        alive.difference_update(drop)
    dead = traffic - alive
    core = {e for r in alive for e in E[r]}
    par = {r: r for r in dead}

    def f(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a
    by_end = collections.defaultdict(list)
    for r in dead:
        for e in E[r]:
            if e not in core:
                by_end[e].append(r)
    for rs in by_end.values():
        for r in rs[1:]:
            a, b = f(rs[0]), f(r)
            if a != b:
                par[a] = b
    trees = collections.defaultdict(list)
    for r in dead:
        trees[f(r)].append(r)
    for t in trees.values():
        if L[t].sum() < STUB_TREE and not any(kept(roads[r]) for r in t):
            for r in t:
                roads[r]["gatedRoad"] = True
                why["stub"] += 1
                km["stub"] += L[r] / 1000
    rep["gated"] = dict(why)
    rep["gated_km"] = {k: round(v, 1) for k, v in km.items()}


def _road_graph(roads):
    """Junction key of both ends of every road (roads are split at their junctions)."""
    nodes = Nodes(roads)
    key = {}
    for g in nodes.groups:
        for k in g:
            key[k] = g[0]

    def ends(r):
        a = int(nodes.base[r])
        b = a + len(roads[r]["nodes"]) - 1
        return key.get(a, ("e", a)), key.get(b, ("e", b))
    return {r: ends(r) for r in range(len(roads))}


def _pieces(E, ok, L):
    """Piece (a junction key) of every road with ok(r), and the km of each piece."""
    par = {}

    def f(a):
        par.setdefault(a, a)
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a
    for r in E:
        if ok(r):
            a, b = f(E[r][0]), f(E[r][1])
            if a != b:
                par[a] = b
    piece = {r: f(E[r][0]) for r in E if ok(r)}
    km = collections.Counter()
    for r, c in piece.items():
        km[c] += L[r] / 1000
    return piece, km


def reconnect(roads, rep):
    """The gating must not cut the traffic network (a village whose only way in is narrow, or Agno's one-way
    system whose only way in was a short branch gated as a stub). On the DIRECTED graph of the traffic roads (one-way
    roads one way only), every strongly connected piece of RECONNECT km or more that the traffic cannot both enter
    and leave is joined to the largest one by the shortest chains of gated drivable roads there and back, which
    take traffic again; the traffic roads still outside the largest piece are gated (cars would be trapped there)."""
    from scipy.sparse import csr_matrix
    from scipy.sparse.csgraph import connected_components, dijkstra
    E = _road_graph(roads)
    keys = sorted({k for e in E.values() for k in e}, key=str)
    ix = {k: i for i, k in enumerate(keys)}
    n = len(keys)
    L = np.array([shapely.LineString(np.asarray(o["nodes"])[:, :2]).length for o in roads])

    def traffic(r):
        return not roads[r].get("gatedRoad") and roads[r]["drivability"] >= 0.25

    def arcs(r):
        a, b = ix[E[r][0]], ix[E[r][1]]
        o = roads[r]
        if not o.get("oneWay"):
            return [(a, b), (b, a)]
        return [(b, a)] if o.get("flipDirection") else [(a, b)]

    def strong():
        A = [x for r in E if traffic(r) for x in arcs(r)]
        M = csr_matrix((np.ones(len(A)), ([u for u, _ in A], [v for _, v in A])), shape=(n, n))
        _, lab = connected_components(M, directed=True, connection="strong")
        km = collections.Counter()
        for r in E:
            if traffic(r) and lab[ix[E[r][0]]] == lab[ix[E[r][1]]]:
                km[lab[ix[E[r][0]]]] += L[r] / 1000
        return lab, km

    opened, km_open, hopeless = 0, 0.0, set()
    for _ in range(300):
        lab, km = strong()
        if not km:
            break
        main = max(km, key=km.get)
        cut = [c for c, v in sorted(km.items(), key=lambda x: -x[1]) if c != main and v >= RECONNECT and c not in hopeless]
        if not cut:
            break
        c = cut[0]
        best = {}                                    # cheapest road per arc: traffic ~free, gated by its length
        for r in E:
            if roads[r]["drivability"] < 0.25:
                continue
            w = 1e-3 if traffic(r) else max(L[r], 1e-2)
            for u, v in arcs(r):
                if (u, v) not in best or w < best[(u, v)][0]:
                    best[(u, v)] = (w, r)
        U = np.array([u for u, _ in best]); V = np.array([v for _, v in best])
        W = np.array([w for w, _ in best.values()])
        src = np.flatnonzero(lab == main)
        dst = np.flatnonzero(lab == c)
        got = 0
        for flip in (False, True):                   # main -> piece, then piece -> main (on the reversed arcs)
            M = csr_matrix((W, (V, U) if flip else (U, V)), shape=(n, n))
            d, pr, _src = dijkstra(M, indices=src, min_only=True, return_predecessors=True)
            k = dst[np.argmin(d[dst])]
            if not np.isfinite(d[k]):
                continue
            while pr[k] >= 0:
                p = pr[k]
                r = best[(k, p) if flip else (p, k)][1]
                if not traffic(r):
                    roads[r].pop("gatedRoad", None)
                    opened += 1
                    km_open += L[r] / 1000
                    got += 1
                k = p
        if not got:
            hopeless.add(c)
    lab, km = strong()
    closed = 0
    if km:
        main = max(km, key=km.get)
        for r in E:
            if traffic(r) and not (lab[ix[E[r][0]]] == main and lab[ix[E[r][1]]] == main):
                roads[r]["gatedRoad"] = True
                closed += 1
    rep["reconnected_roads"] = opened
    rep["reconnected_km"] = round(km_open, 1)
    rep["cut_off_traffic_gated"] = closed


# --------------------------------------------------------------------------------------------- spawns
def _yaw_of_quat(q):
    """Math angle of the local +y axis of a BeamNG rotation quaternion [x, y, z, w]."""
    x, y, z, w = q
    yx = 2 * (x * y - w * z)
    yy = 1 - 2 * (x * x + z * z)
    return float(np.arctan2(yy, yx))


def spawns_off_lanes(lv, roads, rep):
    """Each SpawnSphere standing in a traffic lane (the traffic queued behind the player's car, #83) moved onto the
    nearest free parking spot (city.sites.json, which loses it) or a quiet lane the traffic does not take."""
    import bng
    sp_f = os.path.join(lv, *SPAWN_ITEMS.split("/"))
    st_f = os.path.join(lv, "city.sites.json")
    if not (os.path.exists(sp_f) and os.path.exists(st_f)):
        rep["spawns_moved"] = 0
        return
    spawns = read_items(sp_f)
    sites = json.load(open(st_f, encoding="utf-8"))
    spots = sites.get("parkingSpots", [])
    tr = [o for o in roads if not o.get("gatedRoad") and o["drivability"] >= 0.25]
    lines = [shapely.LineString(np.asarray(o["nodes"])[:, :2]) for o in tr]
    halfw = [float(np.median(np.asarray(o["nodes"])[:, 3])) / 2 for o in tr]
    tree = shapely.STRtree(lines)

    def clear(p):
        """Distance of p from the edge of the nearest traffic lane (negative: on it)."""
        pt = shapely.Point(p)
        best = 1e9
        for j in tree.query(pt.buffer(15.0)):
            best = min(best, lines[j].distance(pt) - halfw[j])
        return best
    # where a spawn may go: a free parking spot, else a quiet road the traffic does not take (a gated village lane)
    cand = []                                          # (x, y, z, heading, spot index or -1)
    for k, sp in enumerate(spots):
        cand.append((sp["pos"][0], sp["pos"][1], sp["pos"][2], _yaw_of_quat(sp["rot"]), k))
    for o in roads:
        Q = np.asarray(o["nodes"], float)
        if not o.get("gatedRoad") or o["drivability"] < 0.5 or np.median(Q[:, 3]) < LANE_ROAD or _grade(o) > STEEP / 2:
            continue
        ln = shapely.LineString(Q[:, :3])
        for d in np.arange(2.0, ln.length - 2.0, 2.0):
            a, b = ln.interpolate(d - 1.0), ln.interpolate(d + 1.0)
            c = ln.interpolate(d)
            cand.append((c.x, c.y, c.z, float(np.arctan2(b.y - a.y, b.x - a.x)), -1))
    CP = np.array([c[:2] for c in cand]) if cand else np.zeros((0, 2))
    st = cKDTree(CP) if len(CP) else None
    used, spots_used, moved, kept = set(), set(), [], 0
    for s in spawns:
        if s.get("class") != "SpawnSphere":
            continue
        p = np.asarray(s["position"][:2], float)
        if clear(p) >= 0.5:
            kept += 1
            continue
        near = sorted(st.query_ball_point(p, SPAWN_R), key=lambda k: np.hypot(*(CP[k] - p))) if st else []
        pick = None
        for k in near:
            if cand[k][4] in used or k in used or clear(CP[k]) < (SPAWN_CLEAR if cand[k][4] >= 0 else LANE_CLEAR):
                continue
            pick = k
            break
        if pick is None:
            continue
        x, y, z, th, spot = cand[pick]
        used.add(spot if spot >= 0 else pick)
        if spot >= 0:
            spots_used.add(spot)
        rm = s.get("rotationMatrix")
        if rm:                                         # face the way the spawn faced before as near as possible
            old = np.arctan2(rm[1], rm[0]) - np.pi / 2
            if np.cos(th - old) < 0:
                th += np.pi
        s["position"] = [float(x), float(y), float(z) + 0.6]
        s["rotationMatrix"] = bng.rot_local_x_to(th + np.pi / 2)
        moved.append([s.get("name"), "spot" if spot >= 0 else "lane", round(float(np.hypot(*(CP[pick] - p))), 1)])
    if moved:
        write_items(sp_f, spawns)
    if spots_used:
        gone = {spots[k]["name"] for k in spots_used}
        sites["parkingSpots"] = [s for s in spots if s["name"] not in gone]
        if os.path.exists(st_f):
            os.remove(st_f)
        with open(st_f, "w", encoding="utf-8") as f:
            json.dump(sites, f, indent=1)
    rep["spawns_moved"] = moved
    rep["spawns_already_clear"] = kept
    rep["spawns_left_in_lane"] = [s.get("name") for s in spawns if s.get("class") == "SpawnSphere"
                                  and clear(np.asarray(s["position"][:2], float)) < 0.5]


# --------------------------------------------------------------------------------------------- the step
def ai_graph(roads, rep):
    """The roads (AIRoads items, replaced in place) made explicit for map.lua, and the traffic roads chosen."""
    coincident(roads, rep)
    for _ in range(4):                                 # a ring is found once its kinks are gone, and the
        if not (ring_snap(roads, rep) + unkink(roads, rep)):   # snap can leave a kink
            break
    split_at_junctions(roads, rep)
    coincident(roads, rep)                             # pieces of two roads between the same two junctions
    import ai_roads
    for o in roads:                                    # the gating is chosen again from scratch (a second run
        if o.get("gatedRoad") and o["drivability"] > ai_roads.BANNED:   # changes nothing); roads closed to
            o.pop("gatedRoad")                         # general traffic (swissTLM3D) stay gated
    traffic_roads(roads, rep)
    reconnect(roads, rep)
    for o in roads:
        o["autoJunction"] = False
    import ai_roads
    rep["cut_off_gated"] = ai_roads.gate_cut_off(roads)
    rep["after"] = ai_roads.graph_report(roads)
    return roads


def ai_graph_step(root, report=None):
    t0 = time.time()
    lv = os.path.join(os.path.abspath(root), "levels", LEVEL_NAME)
    f = os.path.join(lv, *AI_ITEMS.split("/"))
    roads = read_items(f)
    import ai_roads
    rep = {"before": ai_roads.graph_report(roads)}
    ai_graph(roads, rep)
    rep["written"] = write_items(f, roads)
    spawns_off_lanes(lv, roads, rep)
    rep["seconds"] = round(time.time() - t0)
    print("ai_graph:", json.dumps({k: v for k, v in rep.items() if k not in ("before",)}), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(rep, open(report, "w"), indent=1)
    return rep


if __name__ == "__main__":
    # python ai_graph.py <items in> <items out>: the AI roads alone (a test outside a level)
    rows = read_items(sys.argv[1])
    rep = {}
    ai_graph(rows, rep)
    print(json.dumps(rep, indent=1))
    with open(sys.argv[2], "w", encoding="utf-8") as fo:
        fo.write("\n".join(json.dumps(r, separators=(",", ":")) for r in rows) + "\n")
