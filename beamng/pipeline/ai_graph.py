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
import json, os, re, sys, time, collections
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
KINK_SPIKE = 150.0               # deg: a node turning back this much next to a segment under 2 KINK_SEG is a spike
KINK_DEV = 0.5                   # m: a zigzag node goes only if the line moves less than this (or a quarter width)
FLIP_MAX = 30.0                  # m: a one-way piece at most this long may be turned round (see one_way_joints)
RING_ARM = 3.0                   # m: an arm's nodes closer than this outside a ring's circle go (see ring_snap)
JOINT_R = 10.0                   # m: a one-way-only source and sink this close are one island joint
RING_RAD = (5.0, 25.0)           # m: radius of a roundabout ring (one-way blocks of 40 x 40 m passed with 45 m)
RING_RMS = 0.08                  # share of the radius (fit on the ring's own nodes, not the arms' junctions)
RING_MAX, RING_OFF = 400.0, 0.6  # m: a roundabout ring at most this long; junction nodes further off its circle move
NARROW = 3.5                     # m: median width under which a road is no traffic road
STEEP = 0.18                     # rise over 10 m above which a road is no traffic road
STUB_TREE = 300.0                # m: dead-end branches shorter than this in all are no traffic roads
KEEP = ("strada_cantonale",)     # never gated
HARD_COST = 4.0                  # a narrow or steep road counts this many times its length when joining back
RECONNECT = 0.3                  # km: a piece of traffic roads cut off by the gating at least this long is joined back
SPAWN_R = 60.0                   # m: a spawn moves at most this far (a village spawn must stay in its village)
SPAWN_DZ = 5.0                   # m: and at most this far up or down
SPAWN_CLEAR = 1.0                # m: the spot's middle at least half the road width + this from a traffic lane
LANE_CLEAR = 4.0                 # m: a spawn on a quiet (gated) lane this far from the traffic roads' edges
LANE_ROAD = 3.0                  # m: the narrowest quiet lane a spawn may stand on (two-way, never a KEEP road)
LANE_GRADE = 0.10                # rise over 2 m of a quiet lane a spawn may stand on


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

def _flow(roads):
    """Points where roads end or join (Nodes groups and lone road ends): per point the one-way roads leaving and
    arriving there and the two-way roads at it. Returns {key: [xyz, out, in, two, members]}."""
    nodes = Nodes(roads)
    pts = {}
    grouped = {k: g[0] for g in nodes.groups for k in g}
    for r, o in enumerate(roads):
        n = len(o["nodes"])
        for i in (0, n - 1):
            k = int(nodes.base[r] + i)
            key = grouped.get(k, k)
            e = pts.setdefault(key, [np.asarray(o["nodes"][i][:3], float), 0, 0, 0, []])
            e[4].append((r, i))
            if not o.get("oneWay"):
                e[3] += 1
            elif (i == 0) != bool(o.get("flipDirection")):
                e[1] += 1
            else:
                e[2] += 1
        for i in range(1, n - 1):                     # an interior junction node: the road passes both ways
            k = int(nodes.base[r] + i)
            if k in grouped:
                e = pts.setdefault(grouped[k], [np.asarray(o["nodes"][i][:3], float), 0, 0, 0, []])
                e[4].append((r, i))
                if o.get("oneWay"):
                    e[1] += 1
                    e[2] += 1
                else:
                    e[3] += 1
    return pts


def _rejoin(roads, outs, ins, mid):
    """Join the one-way roads leaving a source point (outs) to those arriving at a sink point (ins): each arriving
    road to the leaving one whose first node beyond the point is nearest its own last one, at the midpoint of those
    two nodes (the island cuts drew both lanes of one side as one pair). Otherwise all at the midpoint."""
    def nb(r, i):
        N = roads[r]["nodes"]
        return np.asarray(N[1 if i == 0 else -2][:3], float)
    ok = len(outs) == len(ins) and all(len(roads[r]["nodes"]) >= 3 for r, _ in outs + ins)
    if ok:
        left = list(outs)
        pairs = []
        for y in sorted(ins, key=lambda y: min(np.hypot(*(nb(*y) - nb(*x))[:2]) for x in outs)):
            x = min(left, key=lambda x: np.hypot(*(nb(*y) - nb(*x))[:2]))
            left.remove(x)
            pairs.append((y, x))
        for (ry, iy), (rx, ix) in pairs:
            P = [float(v) for v in (nb(ry, iy) + nb(rx, ix)) / 2]
            for r, i in ((ry, iy), (rx, ix)):
                N = roads[r]["nodes"]
                w = N[i][3]
                if i == 0:
                    roads[r]["nodes"] = [P + [w]] + N[2:]
                else:
                    roads[r]["nodes"] = N[:-2] + [P + [w]]
                roads[r]["position"] = roads[r]["nodes"][0][:3]
        return
    for r, i in outs + ins:
        v = roads[r]["nodes"][i]
        v[0], v[1], v[2] = float(mid[0]), float(mid[1]), float(mid[2])
        roads[r]["position"] = roads[r]["nodes"][0][:3]


def one_way_joints(roads, rep):
    """A point where one-way roads only leave (or only arrive), and nothing else, is a fault of the island cuts:
    at the Magliaso roundabout entry (752,-1100) island_lanes joined the open ends of two neighbouring islands
    i to i and j to j, so the Cantonale's lanes there could be driven in but not out. Such a source is joined
    with the nearest such sink within JOINT_R m (both moved to their midpoint), which is what the cut meant."""
    pts = _flow(roads)
    src = [k for k, e in pts.items() if e[1] and not e[2] and not e[3] and len(e[4]) > 1]
    snk = [k for k, e in pts.items() if e[2] and not e[1] and not e[3] and len(e[4]) > 1]
    joined = 0
    if src and snk:
        T = cKDTree(np.array([pts[k][0][:2] for k in snk]))
        free = set(snk)
        for k in src:
            dd, jj = T.query(pts[k][0][:2], k=4, distance_upper_bound=JOINT_R)
            for d, j in zip(np.atleast_1d(dd), np.atleast_1d(jj)):
                if not np.isfinite(d) or snk[j] not in free:
                    continue
                b = snk[j]
                if abs(pts[b][0][2] - pts[k][0][2]) > JOIN_DZ * 2:
                    continue
                _rejoin(roads, pts[k][4], pts[b][4], (pts[k][0] + pts[b][0]) / 2)
                free.discard(b)
                joined += 1
                break
    rep["one_way_joints_joined"] = joined
    # a short one-way piece drawn the wrong way round (Agno, tlm_277 between tlm_184 and tlm_183): turned round
    # when that makes its point a through point and leaves its other end one too
    def bad(e):
        return len(e[4]) > 1 and not e[3] and bool(e[1]) != bool(e[2])
    turned = 0
    for _ in range(3):
        pts = _flow(roads)
        at = {}
        for k, e in pts.items():
            for r, i in e[4]:
                at[(r, i)] = k
        done = False
        for k, e in pts.items():
            if not bad(e):
                continue
            for r, i in e[4]:
                o = roads[r]
                n = len(o["nodes"])
                if not o.get("oneWay") or i not in (0, n - 1) or \
                        shapely.LineString(np.asarray(o["nodes"])[:, :2]).length > FLIP_MAX:
                    continue
                other = pts.get(at.get((r, n - 1 - i)))
                if other is None:
                    continue
                d = 1 if (i == 0) != bool(o.get("flipDirection")) else -1      # +1: leaves k
                e2 = [e[0], e[1] - (d > 0) + (d < 0), e[2] - (d < 0) + (d > 0), e[3], e[4]]
                o2 = [other[0], other[1] - (d < 0) + (d > 0), other[2] - (d > 0) + (d < 0), other[3], other[4]]
                if bad(e2) or bad(o2) or not (e2[1] and e2[2]):
                    continue
                o["nodes"] = o["nodes"][::-1]
                o["position"] = o["nodes"][0][:3]
                turned += 1
                done = True
                break
            if done:
                break
        if not done:
            break
    rep["one_way_turned"] = turned
    pts = _flow(roads)
    rep["one_way_only_points_left"] = [pts[k][0][:2].round(1).tolist() for k, e in pts.items()
                                       if len(e[4]) > 1 and not e[3] and (bool(e[1]) != bool(e[2]))]


def _turn(a, b, c):
    u, v = b - a, c - b
    lu, lv = np.hypot(*u), np.hypot(*v)
    if lu < 1e-6 or lv < 1e-6:
        return 180.0, lu, lv
    return float(np.degrees(np.arccos(np.clip(u @ v / lu / lv, -1, 1)))), lu, lv


def _off_chord(a, b, c):
    """Distance of b from the chord a-c (how far the line moves when b goes)."""
    d = c - a
    L = np.hypot(*d)
    if L < 1e-9:
        return float(np.hypot(*(b - a)))
    t = np.clip((b - a) @ d / L / L, 0, 1)
    return float(np.hypot(*(a + t * d - b)))


def unkink(roads, rep):
    """Drop the interior nodes (never a junction or an end) that make a spike (turn back over KINK_SPIKE next to a
    short segment) or a zigzag that moves the line little (over KINK with the node under KINK_DEV m or a quarter
    of the width from the chord), and nodes repeating the previous one. A real hairpin turns over several nodes
    and moves the line far: it stays (the first version took any turn over 110 degrees and straightened a 35 m
    switchback, review 2026-12-18)."""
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
                a_, b_, c_ = N[keep[j - 1]][:2], N[k][:2], N[keep[j + 1]][:2]
                ang, lu, lv = _turn(a_, b_, c_)
                dev = _off_chord(a_, b_, c_)
                spike = ang > KINK_SPIKE and min(lu, lv) < KINK_SEG * 2
                zig = ang > KINK and dev < max(KINK_DEV, N[k][3] / 4) and (ang > KINK_BACK or min(lu, lv) < KINK_SEG)
                if min(lu, lv) < 0.05 or spike or zig:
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
    (circle fit rms under RING_RMS of the radius, radius in RING_RAD). Lists of road indices."""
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
        if RING_RAD[0] <= rad <= RING_RAD[1] and rms < RING_RMS * rad and best[1] > 4.0 * rad:
            ring = tuple(sorted(best[0]))
            if ring not in {tuple(sorted(f[0])) for f in found}:
                found.append((list(ring), c, rad))
                seen.update(ring)
    return found


def ring_snap(roads, rep):
    """The nodes of each ring (junction nodes with every road that shares them, the arms' ends 5 m inside the ring
    in swissTLM3D) moved radially onto the ring's circle when they lie more than RING_OFF m off it."""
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
        # the arms: their nodes inside the ring or along its lane (they ran to the junction 5 m inside it) go, or
        # the arm turns back on itself at the ring (a spike into the middle) or runs beside it (map.lua joins it)
        ring_set = set(ring)
        for r, o in enumerate(roads):
            if r in ring_set:
                continue
            N = o["nodes"]
            d = [np.hypot(v[0] - c[0], v[1] - c[1]) for v in N]
            drop = [i for i in range(1, len(N) - 1) if d[i] < rad + RING_ARM and not nodes.is_shared(r, i)]
            if drop and (d[0] <= rad + RING_OFF or d[-1] <= rad + RING_OFF):
                o["nodes"] = [v for i, v in enumerate(N) if i not in drop]
                moved += len(drop)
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


def _family(name):
    """The road a piece was split from: tlm_<id> or a named road, its island/give-way parts (_g9, _i1, _j1, _i1_0)
    kept, the split pieces' _<k> (k >= 1) dropped."""
    m = re.match(r"^(tlm_\d+|[a-z]+(?:_[a-z]+)*)(.*)$", name)
    if not m:
        return name
    return m.group(1) + re.sub(r"(_[1-9]\d*)+$", "", m.group(2))


def traffic_roads(roads, rep):
    """gatedRoad on the roads no car of the traffic should take: narrow, steep, short dead-end branches."""
    def kept(o):
        return o["name"].startswith(KEEP)
    why = collections.Counter()
    km = collections.Counter()
    hard = set()
    L = np.array([shapely.LineString(np.asarray(o["nodes"])[:, :2]).length for o in roads])
    # the width of a road is read on the interior nodes of all its pieces (the ends at junctions took the widest
    # road's width, and a 2-node piece of a lane would pass as wide)
    fam = collections.defaultdict(list)
    for o in roads:
        W = [v[3] for v in o["nodes"][1:-1]]
        fam[_family(o["name"])].append(W if W else [-min(o["nodes"][0][3], o["nodes"][-1][3])])
    fw = {}
    for k, ws in fam.items():
        inner = [w for W in ws for w in W if w >= 0]
        fw[k] = float(np.median(inner)) if inner else -max(w for W in ws for w in W)
    for r, o in enumerate(roads):
        if o.get("gatedRoad") or kept(o):
            continue
        w = fw[_family(o["name"])]
        reason = "narrow" if w < NARROW else ("steep" if _grade(o) > STEEP else None)
        if reason:
            o["gatedRoad"] = True
            hard.add(r)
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
    return hard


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


def reconnect(roads, rep, hard=()):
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
            w = 1e-3 if traffic(r) else max(L[r], 1e-2) * (HARD_COST if r in hard else 1.0)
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
                if roads[r]["name"].startswith(KEEP):  # never: a fault to look at (one_way_joints)
                    rep.setdefault("keep_roads_cut_off", []).append(roads[r]["name"])
                    continue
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
        if not o.get("gatedRoad") or o.get("oneWay") or o["name"].startswith(KEEP) or o["drivability"] < 0.5 \
                or np.median(Q[:, 3]) < LANE_ROAD:
            continue
        ln = shapely.LineString(Q[:, :3])
        for d in np.arange(2.0, ln.length - 2.0, 2.0):
            a, b = ln.interpolate(d - 1.0), ln.interpolate(d + 1.0)
            c = ln.interpolate(d)
            if abs(b.z - a.z) / 2.0 > LANE_GRADE:
                continue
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
            if cand[k][4] in used or k in used or abs(cand[k][2] - s["position"][2]) > SPAWN_DZ \
                    or clear(CP[k]) < (SPAWN_CLEAR if cand[k][4] >= 0 else LANE_CLEAR):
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
    one_way_joints(roads, rep)
    for _ in range(4):                                 # a ring is found once its kinks are gone, and the
        if not (ring_snap(roads, rep) + unkink(roads, rep)):   # snap can leave a kink
            break
    split_at_junctions(roads, rep)
    coincident(roads, rep)                             # pieces of two roads between the same two junctions
    import ai_roads
    for o in roads:                                    # the gating is chosen again from scratch (a second run
        if o.get("gatedRoad") and o["drivability"] > ai_roads.BANNED:   # changes nothing); roads closed to
            o.pop("gatedRoad")                         # general traffic (swissTLM3D) stay gated
    hard = traffic_roads(roads, rep)
    reconnect(roads, rep, hard)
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
