"""Working traffic lights at the real junctions (finish step traffic_lights), for the Malcantone and every Ticino zone.

michi (2026-12-22): "aggiungi anche i semafori", in both maps. Where: the traffic_signals of OpenStreetMap (junctions,
signalled crossings, alternate one-way stretches). How: BeamNG's own system (core/trafficSignals.lua): an instance
per approach in signals.json (position, direction, controller, sequence) and one or more of the game's own signal
heads (HEAD: stock shape, material instanced_trafficlight) whose dynamic field `signalInstance` names the instance.
The game then switches the lamps and tells the AI cars to stop.

1. junctions(): each OSM node -> the approach(es) it stands on: the nearest edge of the AI graph running the way the
   signal looks at, then along the graph to the junction ahead. Junctions within JOIN_J m are one. An arm of a
   signalled junction that OSM left without a node gets its light too (`inferred`), when at least two have one.
   Lights newer than OSM's data: dati/semafori_aggiunti.json (added_signals), with the source of each junction.
2. The stop point: the OSM node's place along the approach, before the crossing carriageway and at least CLEAR m
   from it, or the white stop line painted there already.
3. bind(): the instance must hang on its own road. The game takes the edge nearest to the point (map.findClosestRoad,
   3D, gated roads too) and turns it towards `dir`; the same search is done here, and the point moves (lane middle,
   axis, then back down the approach) until the answer is the approach itself in the right direction. An approach
   that never binds gets no light. So no signal is ever "Map node could not be set" on a level with its AI map.
4. phases(): opposite approaches together, one phase per axis; red+yellow, green, yellow, then ALL_RED s of red for
   everybody. Ids are unique over instances, controllers AND sequences: the game keeps the three in one table
   (elementsById) and throws away the second element with an id. The zones of 2026-12-21 numbered the sequences from 1
   again: every sequence was dropped and all the lights stood on red.
5. The heads: to the right of the approach, clear of every carriageway, AI lane and building, the lamps to the driver;
   a second one on the far side for approaches of FAR_LANES lanes. A stop line where none is painted.

Lights of an earlier run, or of an earlier version of the markings (heads with a signalInstance, controllers with
lamps), go first: idempotent. The STOP and give-way points of the same approach go too (the AI would stop at green).
After ai_graph (it needs the final AI roads), before compile_shapes (the paint is a .dae).
    python build_level.py --finish traffic_lights
"""
import collections, json, math, os, tempfile, time, uuid, zipfile
import numpy as np
import shapely
from scipy.spatial import cKDTree
import bng
import osm
from config import LEVEL_NAME, lv95_to_local
from level_shapes import Terrain, plain
from markings_net import CARRIAGE_MATS, TILE, read_items, up_faces
from road_mesh import TriSurface

ADDED = os.path.join(osm.DATI, "semafori_aggiunti.json")
TICINO = os.path.join(osm.DATI, "osm_semafori.json.gz")     # the signals of all Ticino, for a step on a finished zone
PHOTO = os.path.join(osm.DATI, "strisce_orto")      # the paint read in the aerial photo (lines_survey), one file a level
AI_ITEMS = "main/MissionGroup/AIRoads/items.level.json"
GROUP = "traffic_lights"
PAINT = "art/shapes/roads/signal_lines_"
WHITE = "mp_road_paint"
# the game's head, always loaded; its arm reaches to local -x and the lamps look to local -y: local +x to the right of
# the travel turns them to the driver (BeamNG.Earth stands it so, seen in the game)
HEAD = "/art/shapes/objects/s_trafficlight_boom_sn.dae"
# heads modelled by hand (cadenazzo.py) stand in the level's shapes with dark lenses; this file of the level lists the lenses
# and the lit ones are objects of their own that ticino/lights.lua shows and hides (field signalLamp: 1 red, 2 yellow, 4 green)
BY_HAND = "semafori_a_mano.json"
LENS = "/levels/ticino/art/shapes/semaforo/lente_%s%s.dae"
LENS_BIT = {"rosso": 1, "giallo": 2, "verde": 4}
LAMP_STATES = ("greenTrafficLight", "yellowTrafficLight", "redTrafficLight", "redYellowTrafficLight")

WELD, WELD_DZ = 0.06, 0.5        # m: AI nodes this close are one (ai_graph.JOIN)
MATCH = 9.0                      # m from an OSM node to the AI road it stands on
AHEAD = 45.0                     # m along the approach to the junction a signal belongs to
JOIN_J = 35.0                    # m: signalled junctions this close run as one
OSM_HAS_IT = 45.0                # m: a car signal of OSM this close to an added junction: OSM knows it now, its own count
FACING = 55.0                    # m: signals this close that look at each other belong to one junction
CLEAR = 2.0                      # m from the crossing carriageway to the stop line, at least
WAIT_IN = 15.0                   # m: an approach that begins this close to a node of its own junction is inside it
SAME_ARM = 12.0                  # m: two signals of one approach
DROP_SIGNS = 25.0                # m along an approach: the stop / give-way points a light replaces
LINE_AHEAD = 14.0                # m beyond the OSM node a stop line painted by the markings is looked for
LOOK = 12.0                      # m of road before the stop line that give the driver's direction (the last edge of
                                 # the AI graph is often a kink round an island)
TIE = 0.1                        # m another road must be further from an instance than its own
BAR_BACK, BAR_ON = 30.0, 6.0     # m before / beyond the stop point a stop bar of the aerial photo is looked for
SPLIT = 12.0                     # m along the lanes of an island that show whether the road only splits there
MIN_ARM = 15.0                   # m before a junction: another one this close (a split, a side road) does not end the approach
MIN_ROAD = 8.0                   # m of AI road a signal needs
AT_BEND = 0.3                    # m from a node with a sharp bend an instance keeps
BACK = 12.0                      # m a point may move back to bind
RED_YELLOW, YELLOW, ALL_RED = 1.0, 3.0, 2.0        # s (VSS SN 640 837: red+yellow 1 s, yellow 3 s at 50 km/h)
GREEN_MAIN, GREEN_SIDE = 22.0, 12.0
PED_GREEN, PED_RED = 30.0, 9.0                     # s for the cars at a crossing with a button
CLEAR_SPEED = 7.0                # m/s through an alternate one-way stretch before the other side starts
ALTERNATE = (60.0, 260.0)        # m between the two ends of such a stretch
PED_TO_J = 25.0                  # m from a signalled crossing to the junction it belongs to
FAR_LANES, LANE_W = 2, 3.0      # lanes, m: an approach this wide has room for two rows of cars
SKIP_HW = {"motorway"}
SKIP_SIGNAL = {"ramp_meter", "blinker", "blink_mode", "emergency", "tunnel", "continuous_green", "level_crossing", "bus",
               "tram", "maxspeed", "lane"}
PED_KINDS = {"pedestrian_crossing", "pedestrian"}


def unit(v):
    v = np.asarray(v, float)
    return v / max(float(np.linalg.norm(v)), 1e-9)


# ------------------------------------------------------------------------------------------------ the AI graph
class Graph:
    """The AI roads as the game's map: welded nodes, one edge per pair of consecutive nodes."""

    def __init__(self, roads):
        roads = [o for o in roads if o.get("class", "DecalRoad") == "DecalRoad" and len(o.get("nodes", ())) > 1]
        P = np.concatenate([np.asarray(o["nodes"], float)[:, :4] for o in roads])
        par = np.arange(len(P))

        def find(a):
            while par[a] != a:
                par[a] = par[par[a]]
                a = par[a]
            return a
        for a, b in cKDTree(P[:, :2]).query_pairs(WELD):
            if abs(P[a, 2] - P[b, 2]) < WELD_DZ:
                ra, rb = find(a), find(b)
                if ra != rb:
                    par[max(ra, rb)] = min(ra, rb)
        rep = np.array([find(i) for i in range(len(P))])
        self.P, self.hw = P[:, :3], P[:, 3] / 2
        E, D, G, V, R, LN = [], [], [], [], [], []
        k = 0
        for r, o in enumerate(roads):
            n = len(o["nodes"])
            d = 0 if not o.get("oneWay") else (-1 if o.get("flipDirection") else 1)
            lanes = max(int(o.get("lanesRight") or 1), 1), max(int(o.get("lanesLeft") or 1), 1)
            for i in range(k, k + n - 1):
                a, b = int(rep[i]), int(rep[i + 1])
                if a == b:
                    continue
                E.append((a, b))
                D.append(d)
                G.append(bool(o.get("gatedRoad")) or float(o.get("drivability", 1)) <= 0.15)
                V.append(float(o.get("drivability", 1)))
                R.append(r)
                LN.append(lanes)
            k += n
        self.E, self.D = np.array(E), np.array(D)
        self.gated, self.drive, self.road, self.lanes = np.array(G), np.array(V), np.array(R), LN
        self.names = [o.get("name", "") for o in roads]
        self.tree = shapely.STRtree(shapely.linestrings(self.P[self.E][:, :, :2]))
        self._link()

    def _link(self):
        self.adj = collections.defaultdict(list)          # node -> [(edge, other node)] of the traffic roads
        for e, (a, b) in enumerate(self.E):
            if not self.gated[e]:
                self.adj[int(a)].append((e, int(b)))
                self.adj[int(b)].append((e, int(a)))
        self._j = {}

    def open_streets(self, signals, ways, r=70.0):
        """Near the signals, the gated roads that are public streets in OSM count as roads: ai_graph closes the stubs
        at the edge of the map to the traffic, their junctions keep their lights (Manno). Returns how many edges."""
        if not signals:
            return 0
        lines = [w["line"] for w in ways if w["tags"].get("highway") in osm.DRIVE - {"service", "track"}]
        if not lines:
            return 0
        tree, near, n, opened = shapely.STRtree(lines), cKDTree([(q["x"], q["y"]) for q in signals]), 0, set()
        M = self.P[self.E].mean(1)[:, :2]
        for e in np.flatnonzero(self.gated & (near.query(M)[0] < r)):
            pt, d = shapely.Point(M[e]), self.dir(*self.E[e])
            for k in tree.query(pt, predicate="dwithin", distance=4.0):
                s = lines[k].project(pt)
                u = np.subtract(lines[k].interpolate(s + 1).coords[0], lines[k].interpolate(max(s - 1, 0)).coords[0])
                if abs(float(unit(u) @ d)) > 0.9:
                    opened.add(int(e))
                    break
        # the same road a little further on, where OSM draws it more than 4 m away (Via ai Molini at Cappella Agnuzzo)
        mine = {int(self.road[e]) for e in opened}
        for e in np.flatnonzero(self.gated & (near.query(M)[0] < r)):
            if int(e) in opened or int(self.road[e]) in mine:
                self.gated[e] = False
                n += 1
        self._link()
        return n

    def way(self, e, a):
        """May a car enter edge e at its end a?"""
        fwd = int(self.E[e, 0]) == a
        return self.D[e] == 0 or (self.D[e] == 1) == fwd

    def dir(self, a, b):
        return unit(self.P[b, :2] - self.P[a, :2])

    def lanes_of(self, e, a):
        r, l = self.lanes[e]
        return r if self.D[e] != 0 or int(self.E[e, 0]) == a else l

    def is_junction(self, v, look=SPLIT):
        """Three or more roads of the traffic meet; not where a road only splits round an island (seen `look` m along its lanes)."""
        if (v, look) in self._j:
            return self._j[v, look]
        ad = self.adj[v]
        res = len(ad) >= 3
        if len(ad) == 3:
            one = [q for q in ad if self.D[q[0]] != 0]
            two = [q for q in ad if self.D[q[0]] == 0]
            if len(one) == 2 and len(two) == 1:
                inn = [self.way(e, v) for e, _ in one]
                for far in (0.0, look):
                    d = [self.leaves(v, e, o, far) for e, o in one + two]
                    if inn[0] != inn[1] and float(d[0] @ d[1]) > 0.8 and max(float(d[0] @ d[2]), float(d[1] @ d[2])) < -0.6:
                        res = False
        self._j[v, look] = res
        return res

    def leaves(self, v, e, o, far):
        """The direction in which the road of edge e leaves node v, taken to the first node `far` m away: the first
        edge of a lane round an island often stands nearly square to the road."""
        was, at, run = v, o, float(np.hypot(*(self.P[o, :2] - self.P[v, :2])))
        while run < far:
            on = [q for _, q in self.adj[at] if q != was]
            if len(on) != 1:
                break
            run += float(np.hypot(*(self.P[on[0], :2] - self.P[at, :2])))
            was, at = at, on[0]
        return self.dir(v, at)

    def nearest(self, x, y, r, d=None, traffic=True):
        """[(distance, edge, t)] of the edges within r m, those a car can take along d first by distance."""
        out = []
        for e in self.tree.query(shapely.Point(x, y), predicate="dwithin", distance=r):
            e = int(e)
            if traffic and self.gated[e]:
                continue
            A, B = self.P[self.E[e, 0], :2], self.P[self.E[e, 1], :2]
            u = B - A
            t = float(np.clip((np.array([x, y]) - A) @ u / max(u @ u, 1e-9), 0, 1))
            if d is not None:
                c = float(unit(u) @ d)
                if abs(c) < 0.75 or not self.way(e, int(self.E[e, 0 if c > 0 else 1])):
                    continue
            out.append((float(np.hypot(*(A + u * t - (x, y)))), e, t))
        return sorted(out)

    def closest(self, p):
        """map.findClosestRoad: the edge nearest to p in 3D, gated ones too, within 200 m. (edge, distance)."""
        r = 8.0
        while r < 400:
            c = self.tree.query(shapely.Point(p[0], p[1]), predicate="dwithin", distance=r)
            if len(c):
                A, B = self.P[self.E[c, 0]], self.P[self.E[c, 1]]
                u = B - A
                t = np.clip(((p - A) * u).sum(1) / np.maximum((u * u).sum(1), 1e-9), 0, 1)
                d = np.linalg.norm(A + u * t[:, None] - p, axis=1)
                i = int(np.argmin(d))
                if d[i] <= r:
                    return int(c[i]), float(d[i])
            r *= 2
        return None, None

    def bound(self, p, d):
        """What the game makes of an instance at p looking along d (SignalInstance:getBestRoad): (n1, n2)."""
        e, _ = self.closest(np.asarray(p, float))
        if e is None:
            return None
        a, b = map(int, self.E[e])
        if self.D[e] != 0:
            return (a, b) if self.D[e] == 1 else (b, a)
        return (a, b) if float(self.dir(a, b) @ np.asarray(d)[:2]) >= 0 else (b, a)


    def alone(self, p, pairs):
        """No other road is as near to p as the approach (`pairs`) is, within TIE m: at a node every edge that meets
        there is equally near, and the game may take another one."""
        c = self.tree.query(shapely.Point(p[0], p[1]), predicate="dwithin", distance=12.0)
        A, B = self.P[self.E[c, 0]], self.P[self.E[c, 1]]
        u = B - A
        t = np.clip(((p - A) * u).sum(1) / np.maximum((u * u).sum(1), 1e-9), 0, 1)
        d = np.linalg.norm(A + u * t[:, None] - p, axis=1)
        own = np.array([(int(a), int(b)) in pairs or (int(b), int(a)) in pairs for a, b in self.E[c]], bool)
        return own.any() and (own.all() or d[~own].min() > d[own].min() + TIE)


class Path:
    """A stretch of approach: the nodes in the direction of travel and the edges between them."""

    def __init__(self, g, nodes, edges):
        self.nodes, self.edges = nodes, edges
        self.X = g.P[nodes]
        self.s = np.r_[0, np.cumsum(np.hypot(*np.diff(self.X[:, :2], axis=0).T))]

    def at(self, s):
        i = int(np.clip(np.searchsorted(self.s, s, "right") - 1, 0, len(self.edges) - 1))
        t = (s - self.s[i]) / max(self.s[i + 1] - self.s[i], 1e-9)
        return self.X[i] + (self.X[i + 1] - self.X[i]) * np.clip(t, 0, 1), unit(self.X[i + 1, :2] - self.X[i, :2]), i


def walk(g, e, a, b, dist, forward=True, stop=None, least=0.0, look=SPLIT):
    """From edge e (travel a -> b) on along the road, ahead or back, straight on where it splits round an island, to
    a junction (or a node of `stop`) or dist m: (nodes, edges, the junction reached or None), in order of travel.
    A junction less than `least` m from b does not end it while the road goes on straight."""
    nodes, edges, run = [a, b], [e], 0.0
    stop = stop or ()
    while True:
        end, prev = (nodes[-1], nodes[-2]) if forward else (nodes[0], nodes[1])
        near = not forward and float(np.hypot(*(g.P[end, :2] - g.P[b, :2]))) < least
        if (g.is_junction(end, look) or end in stop) and not near:
            return nodes, edges, end
        if run >= dist:
            return nodes, edges, None
        d = g.dir(prev, end)
        best = None
        for q, o in g.adj[end]:
            if o == prev or not (g.way(q, end) if forward else g.way(q, o)) or o in nodes:
                continue
            c = float(d @ g.dir(end, o))
            if best is None or c > best[0]:
                best = (c, q, o)
        if best is None or best[0] < 0.2:
            return nodes, edges, None
        run += float(np.hypot(*(g.P[best[2], :2] - g.P[end, :2])))
        if forward:
            nodes.append(best[2])
            edges.append(best[1])
        else:
            nodes.insert(0, best[2])
            edges.insert(0, best[1])


# ------------------------------------------------------------------------------------------------ the junctions
def osm_of_ticino(path=None):
    """(ways, nodes) as osm.load() gives them, of the signals of Ticino and the roads round them (TICINO)."""
    d = osm.read(path or TICINO)
    ways = []
    for i, tags, nodes, c in d["ways"]:
        xy = np.column_stack(lv95_to_local(*(np.array(c, float).reshape(-1, 2).T / 10)))
        ways.append({"id": i, "tags": tags, "nodes": nodes, "xy": xy, "line": shapely.LineString(xy)})
    nodes = []
    for i, e, n, tags in d["signals"]:
        x, y = lv95_to_local(e, n)
        nodes.append({"id": i, "tags": tags, "x": float(x), "y": float(y)})
    return ways, nodes


def osm_signals(ways, nodes):
    """[{id, x, y, ped, at_junction, dirs}] of the signals for cars; dirs: the travel directions they stop, None
    where OSM does not say (both, unless a junction decides)."""
    on = collections.defaultdict(list)
    for w in ways:
        if w["tags"].get("highway") in osm.DRIVE and w["tags"].get("area") != "yes":
            for i, n in enumerate(w["nodes"]):
                on[n].append((w, i))
    out, skipped = [], collections.Counter()
    for n in nodes:
        t = n["tags"]
        car = t.get("highway") == "traffic_signals"
        ped = t.get("highway") == "crossing" and (t.get("crossing") == "traffic_signals" or t.get("crossing:signals") == "yes")
        if not car and not ped:
            continue
        kind = t.get("traffic_signals", "")
        if kind in SKIP_SIGNAL or "railway" in t:
            skipped[kind or "railway"] += 1
            continue
        W = [q for q in on.get(n["id"], ()) if len(q[0]["nodes"]) == len(q[0]["xy"])]
        if not W or all(w["tags"]["highway"] in SKIP_HW for w, _ in W):
            skipped["no road" if not W else "motorway"] += 1
            continue
        if car and (kind in PED_KINDS or t.get("crossing", "no") != "no" or t.get("button_operated") == "yes"):
            ped = True
        ends, dirs, tagged = 0, [], t.get("traffic_signals:direction") or t.get("direction")
        for w, i in W:
            real = w["tags"]["highway"] not in ("service", "track")
            ends += real * ((i > 0) + (i < len(w["nodes"]) - 1))
            u = unit(w["xy"][min(i + 1, len(w["xy"]) - 1)] - w["xy"][max(i - 1, 0)])
            ow = osm.oneway_dir(w["tags"])
            if ow:
                dirs.append((u * ow, True))
            elif tagged in ("forward", "backward"):
                dirs.append((u if tagged == "forward" else -u, True))
            else:
                dirs += [(u, tagged == "both"), (-u, tagged == "both")]
        uniq = []
        for d, sure in dirs:
            if not any(float(d @ q) > 0.9 for q, _ in uniq):
                uniq.append((d, sure))
        out.append({"id": n["id"], "x": n["x"], "y": n["y"], "ped": ped, "car": car, "at_junction": ends >= 3 and not ped,
                    "dirs": uniq})
    return out, dict(skipped)


def added_signals(signals, lo, hi, rep, path=None):
    """The signals of dati/semafori_aggiunti.json inside the box lo-hi, in the form of osm_signals: junctions lit so
    recently that OSM lacks them. An entry: name, at [E, N] (LV95), approaches [{at: [E, N], heading: degrees of travel
    from north, clockwise}], source, date. An entry with a car signal of OSM within OSM_HAS_IT m is left out. The ids are
    negative: OSM's never are."""
    path = path or ADDED
    out = []
    if not os.path.exists(path):
        return out
    with open(path, encoding="utf-8") as f:
        entries = json.load(f)["junctions"]
    for i, o in enumerate(entries, 1):
        c = lv95_to_local(*o["at"])
        if not (lo[0] < c[0] < hi[0] and lo[1] < c[1] < hi[1]):
            continue
        known = [q["id"] for q in signals if q["car"] and np.hypot(q["x"] - c[0], q["y"] - c[1]) < OSM_HAS_IT]
        rep.setdefault("added", {})[o["name"]] = {"osm_has_it": known} if known else {"approaches": len(o["approaches"])}
        if known:
            continue
        for k, a in enumerate(o["approaches"], 1):
            x, y = lv95_to_local(*a["at"])
            h = math.radians(a["heading"])
            out.append({"id": -(100 * i + k), "x": float(x), "y": float(y), "ped": False, "car": True, "at_junction": False,
                        "dirs": [(np.array([math.sin(h), math.cos(h)]), True)]})
    return out


def _approach(g, e, a, b, at, sig, how):
    """The approach travelling edge e from a to b with a signal at the point `at` (plan)."""
    # the lights of semafori_aggiunti.json (ids below 0) wait before the turning lanes part: their heads were set up by hand there
    na, ea, target = walk(g, e, a, b, AHEAD, look=0.0 if sig and sig < 0 else SPLIT)
    nb, eb, _ = walk(g, e, a, b, 60.0, forward=False, least=MIN_ARM)
    p = Path(g, nb[:-1] + na[1:], eb[:-1] + ea)
    i = len(eb) - 1
    A, B = g.P[a, :2], g.P[b, :2]
    t = float(np.clip((np.asarray(at) - A) @ (B - A) / max(float((B - A) @ (B - A)), 1e-9), 0, 1))
    s = p.s[i] + t * (p.s[i + 1] - p.s[i])
    dist = float(p.s[-1] - s)
    if dist > AHEAD:
        target = None
    return {"path": p, "s": float(s), "s0": float(s), "target": target, "dist": dist, "osm": [sig] if sig else [], "how": how,
            "edge": e, "ped": False}


def _entering(g, v):
    """The edges a car can come to node v by: [(edge, from)]."""
    return [(e, o) for e, o in g.adj[v] if g.way(e, o)]


def _clear_of(g, ap, v=None):
    """The furthest station along the approach a car may stop at before the junction ahead."""
    v = ap["target"] if v is None else v
    p = ap["path"]
    d = p.at(p.s[-1])[1]
    r = 0.0
    for e, o in g.adj[v]:
        if o == p.nodes[-2]:
            continue
        u = g.dir(v, o)
        sin = abs(float(u[0] * d[1] - u[1] * d[0]))
        if sin > 0.4:                                     # a road that crosses: its half width, more where it is askew
            r = max(r, float(g.hw[v] if g.hw[v] < 8 else 8) / sin if sin > 0.7 else float(min(g.hw[v], 8)) * 1.4)
    if r == 0.0:
        r = 2.0
    return float(p.s[-1] - r - CLEAR)


def _same_arm(a, b):
    pa, da, _ = a["path"].at(a["s"])
    pb, db, _ = b["path"].at(b["s"])
    if float(da @ db) < 0.8:
        return False
    v = pb[:2] - pa[:2]
    return abs(float(v @ da)) < SAME_ARM * 2 and abs(float(v[0] * da[1] - v[1] * da[0])) < 2.0


def junctions(g, signals, rep):
    """[{kind: junction | crossing | alternate, approaches: [...]}] from the OSM signals on the AI graph."""
    aps, peds = [], []
    lost = []
    for q in signals:
        at = np.array([q["x"], q["y"]])
        if q["at_junction"]:
            v = min((x for d, e, t in g.nearest(*at, 18.0) for x in map(int, g.E[e]) if g.is_junction(x)),
                    key=lambda x: np.hypot(*(g.P[x, :2] - at)), default=None)
            if v is not None and np.hypot(*(g.P[v, :2] - at)) < 20.0:
                for e, o in _entering(g, v):
                    ap = _approach(g, e, o, v, g.P[v, :2], q["id"], "junction node")
                    if ap["target"] is not None:
                        aps.append(ap)
                continue
        got = []
        for d, sure in q["dirs"]:
            for _, e, _ in g.nearest(*at, MATCH, d):
                a, b = map(int, g.E[e])
                if float(g.dir(a, b) @ d) < 0:
                    a, b = b, a
                ap = _approach(g, e, a, b, at, q["id"], "node")
                if ap["path"].s[-1] >= MIN_ROAD:          # not a scrap of a metre or two (the map edge has some)
                    ap["sure"] = sure
                    got.append(ap)
                    break
        if not got:
            lost.append(q["id"])
            continue
        if q["ped"]:
            for ap in got:
                ap["ped"] = True
            peds += got
            continue
        to = [ap for ap in got if ap["target"] is not None]
        if to and not all(ap["sure"] for ap in got):       # OSM does not say which way: towards the nearer junction
            got = [min(to, key=lambda ap: ap["dist"])]
        aps += got
    rep["osm_off_the_ai_roads"] = lost
    aps += _crossings_of_a_junction(g, peds, rep)
    # the junctions: targets close together are one, and so are signals that look at each other over a short distance
    # (the arms of a junction the AI graph draws as several: islands, slip roads)
    comp = list(range(len(aps)))

    def find(v):
        while comp[v] != v:
            v = comp[v]
        return v
    at = [ap["path"].at(ap["s"])[:2] for ap in aps]
    for i, a in enumerate(aps):
        for k in range(i + 1, len(aps)):
            b = aps[k]
            u, v = a["target"], b["target"]
            one = u is not None and v is not None and np.hypot(*(g.P[u, :2] - g.P[v, :2])) < JOIN_J
            w = at[k][0][:2] - at[i][0][:2]
            L = float(np.hypot(*w))
            face = 3.0 < L < FACING and float(w @ at[i][1]) > 0.35 * L and float(w @ at[k][1]) < -0.35 * L
            if (one or face) and abs(at[i][0][2] - at[k][0][2]) < 4.0:
                comp[find(k)] = find(i)
    groups = collections.defaultdict(list)
    for i, ap in enumerate(aps):
        groups[find(i)].append(ap)
    singles, out = [], []
    for root, A in sorted(groups.items()):
        C = {ap["target"] for ap in A if ap["target"] is not None}
        A = _tidy(g, A, C, rep)
        ids = {i for ap in A for i in ap["osm"]}           # an added junction (ids < 0) lists all its arms
        if any(i > 0 for i in ids) and (len(ids) >= 2 or any(ap["how"] == "junction node" for ap in A)):
            A += _missing(g, A, C, rep)
        if len(A) == 1:
            singles += A
        elif A:
            out.append({"kind": "junction", "approaches": A, "nodes": sorted(C)})
    out += _alternate(singles, rep)
    # crossings: not where a junction's own light already holds the cars
    lights = [ap for j in out for ap in j["approaches"]]
    todo = []
    for ap in peds:
        p = ap["path"].at(ap["s"])[0][:2]
        near = [q for q in lights if np.hypot(*(q["path"].at(q["s"])[0][:2] - p)) < 30.0]
        inside = any(np.hypot(*(g.P[v, :2] - p)) < 25.0 for j in out if j["kind"] == "junction" for v in j["nodes"])
        if near or inside:
            rep["crossings_with_a_junction"] = rep.get("crossings_with_a_junction", 0) + 1
            continue
        todo.append(ap)
    for ap in singles:
        if ap.get("done"):
            continue
        todo.append(ap)
    for ap in todo:
        p = ap["path"].at(ap["s"])[0][:2]
        for j in out:
            if j["kind"] == "crossing" and any(np.hypot(*(q["path"].at(q["s"])[0][:2] - p)) < 20.0 for q in j["approaches"]):
                if not any(_same_arm(ap, q) for q in j["approaches"]):
                    j["approaches"].append(ap)
                break
        else:
            out.append({"kind": "crossing", "approaches": [ap], "nodes": []})
    for j in out:
        for ap in j["approaches"]:
            if ap["ped"]:
                ap["s"], ap["zebra"] = ap["s0"] - 3.5, True                  # before the zebra
            if ap["target"] is not None:
                ap["s"] = min(ap["s"], _clear_of(g, ap))
            ap["short"] = ap["s"] < 1.0
            ap["s"] = max(ap["s"], min(1.0, ap["path"].s[-1] / 2))
        rep["approach_too_short"] = rep.get("approach_too_short", 0) + sum(ap["short"] for ap in j["approaches"])
        j["approaches"] = [ap for ap in j["approaches"] if not ap["short"]]
    return [j for j in out if j["approaches"]]


def _crossings_of_a_junction(g, peds, rep):
    """Where OSM has only the signalled crossings round a junction (two or more, on different roads), the junction
    itself is signalled: the approaches towards it, taken out of `peds` with the opposite side of their crossings."""
    near = collections.defaultdict(list)
    for ap in peds:
        if ap["target"] is not None and ap["dist"] < PED_TO_J:
            near[ap["target"]].append(ap)
    out = []
    for v, A in near.items():
        u = [ap["path"].at(ap["s"])[1] for ap in A]
        if len({i for ap in A for i in ap["osm"]}) < 2 or not any(abs(float(u[0] @ q)) < 0.8 for q in u[1:]):
            continue
        ids = {i for ap in A for i in ap["osm"]}
        for ap in A:
            ap["ped"], ap["zebra"], ap["s"] = False, True, max(ap["s"] - 3.5, 0.0)      # before the zebra
        out += A
        peds[:] = [ap for ap in peds if not ids & set(ap["osm"])]
    rep["junctions_known_by_their_crossings"] = len({ap["target"] for ap in out})
    return out


def _tidy(g, A, C, rep):
    """One signal per arm; none on the lanes between two nodes of the junction itself."""
    keep = []
    for ap in sorted(A, key=lambda q: (q["how"] != "node", -q["dist"])):
        p = ap["path"]
        k = int(np.searchsorted(p.s, ap["s"], "right"))
        inside = any(n in C and ap["s"] - p.s[i] < WAIT_IN for i, n in enumerate(p.nodes[:min(k, len(p.nodes) - 1)]))
        if inside or p.nodes[0] in C and p.s[-1] < WAIT_IN + 10:
            rep["inside_a_junction"] = rep.get("inside_a_junction", 0) + 1
            continue
        same = next((q for q in keep if _same_arm(q, ap) or set(q["path"].edges) & set(ap["path"].edges)
                     and q["target"] == ap["target"]), None)
        if same is not None:
            same["osm"] += [i for i in ap["osm"] if i not in same["osm"]]
            continue
        keep.append(ap)
    return keep


def _missing(g, A, C, rep):
    """The arms of a signalled junction without an OSM signal."""
    out = []
    for v in sorted(C):
        for e, o in _entering(g, v):
            if g.drive[e] < 0.3:
                continue
            ap = _approach(g, e, o, v, g.P[v, :2], None, "inferred")
            p = ap["path"]
            if p.nodes[0] in C or any(n in C for n in p.nodes[:-1]) or any(
                    set(q["path"].edges) & set(p.edges) or _same_arm(q, ap) for q in A + out):
                continue
            # coming from inside the junction: the arm of a neighbour node a few metres away
            if any(np.hypot(*(g.P[c, :2] - p.X[0, :2])) < 8.0 for c in C if c != v):
                continue
            out.append(ap)
    rep["inferred"] = rep.get("inferred", 0) + len(out)
    return out


def _alternate(singles, rep):
    """Two single signals looking at each other from the ends of a stretch: one lane used in turns."""
    out = []
    for i, a in enumerate(singles):
        if a.get("done"):
            continue
        pa, da, _ = a["path"].at(a["s"])
        for b in singles[i + 1:]:
            if b.get("done"):
                continue
            pb, db, _ = b["path"].at(b["s"])
            v = pb[:2] - pa[:2]
            L = float(np.hypot(*v))
            if ALTERNATE[0] < L < ALTERNATE[1] and float(da @ v) / L > 0.7 and float(db @ v) / L < -0.7:
                a["done"] = b["done"] = True
                out.append({"kind": "alternate", "approaches": [a, b], "nodes": [], "length": L})
                break
    return out


# ------------------------------------------------------------------------------------------------ phases
def _together(a, b):
    """May two approaches be green together: opposite (within 40 degrees), lanes side by side, or one behind the other
    through a junction of two nodes. Two streets that run side by side into one (a Y) may not."""
    c = float(a["look"] @ b["look"])
    if c < 0:
        return c < -0.77
    v = (b["pos"] - a["pos"])[:2]
    u = unit(a["look"] + b["look"])
    along, across = abs(float(v @ u)), abs(float(v[0] * u[1] - v[1] * u[0]))
    return c > 0.5 and np.hypot(*v) < 10.0 or c > 0.9 and (across < 6.0 or along > 2.0 * across)


def phases(j):
    """[(green s, clearing red s, [approach])]: approaches on one axis (opposite, or side by side) go together."""
    A = j["approaches"]
    if j["kind"] == "crossing":
        return [(PED_GREEN, PED_RED, A)]
    if j["kind"] == "alternate":
        r = float(np.clip(j["length"] / CLEAR_SPEED, 4.0, 25.0))
        return [(GREEN_SIDE + 3, round(r), [a]) for a in A]
    groups = []
    for ap in sorted(A, key=lambda q: -q["drive"]):
        best = None
        for k, G in enumerate(groups):
            c = [float(ap["look"] @ q["look"]) for q in G]
            if all(_together(ap, q) for q in G) and (best is None or min(c) < best[0]):
                best = (min(c), k)
        if best is None:
            groups.append([ap])
        else:
            groups[best[1]].append(ap)
    if len(groups) == 1:                                  # one road only: the cars stop for the crossing people
        return [(GREEN_MAIN, PED_RED, groups[0])]
    top = max(q["drive"] for q in A)
    return [(GREEN_MAIN if max(q["drive"] for q in G) >= top - 0.01 and k == 0 else GREEN_SIDE, ALL_RED, G)
            for k, G in enumerate(groups)]


def write_signals(sig, js):
    """The lights into the level's signals.json (dict): one controller per phase, one sequence per junction, one
    instance per approach; every id used once over the three lists."""
    nid = max([int(o["id"]) for k in ("instances", "controllers", "sequences") for o in (sig[k] or [])], default=0)

    def new():
        nonlocal nid
        nid += 1
        return nid
    if not isinstance(sig.get("sequences"), list):
        sig["sequences"] = []
    for n, j in enumerate(js, 1):
        ph, cyc = [], 0.0
        sid = new()
        for k, (green, red, G) in enumerate(j["phases"], 1):
            cid = new()
            st = [("redYellowTrafficLight", RED_YELLOW), ("greenTrafficLight", green), ("yellowTrafficLight", YELLOW),
                  ("redTrafficLight", red)]
            cyc += sum(s for _, s in st)
            sig["controllers"].append({"id": cid, "name": f"lights_{n}_{k}", "type": "lightsBasicEU", "isSimple": False,
                                       "defaultIndex": 4, "states": [{"state": a, "duration": s} for a, s in st]})
            ph.append({"controllerIds": [cid]})
            for ap in G:
                ap["name"] = f"light_{n}_{j['approaches'].index(ap) + 1}"
                sig["instances"].append({
                    "id": new(), "name": ap["name"], "group": f"junction_{n}", "controllerId": cid, "sequenceId": sid,
                    "pos": [round(float(v), 3) for v in ap["pos"]],
                    "dir": [round(float(ap["dir"][0]), 5), round(float(ap["dir"][1]), 5), 0.0], "startDisabled": False})
        j["name"], j["cycle"] = f"junction_{n}", cyc
        # neighbours do not all turn green together; a start in the past, so every junction runs from the first frame
        sig["sequences"].append({"id": sid, "name": f"lights_{n}", "startTime": -round((n * 7.0) % cyc, 1), "phases": ph})
    return sig


def drop_lights(sig):
    """signals.json without any lamp controller, its instances and sequences; the stop and give-way points stay."""
    if not isinstance(sig.get("sequences"), list):
        sig["sequences"] = []
    lamp = {c["id"] for c in sig["controllers"] if any(s.get("state") in LAMP_STATES for s in c.get("states", ()))}
    n = len(sig["instances"])
    sig["instances"] = [i for i in sig["instances"] if i["controllerId"] not in lamp]
    sig["controllers"] = [c for c in sig["controllers"] if c["id"] not in lamp]
    sig["sequences"] = []                                 # the signs have none (sequenceId 0)
    return n - len(sig["instances"])


def drop_signs(sig, aps):
    """The stop / give-way points on the approaches that have a light now go; how many they were."""
    lamp = [(np.asarray(ap["pos"]), np.asarray(ap["dir"])) for ap in aps]
    names = {ap["name"] for ap in aps}

    def replaced(i):
        if i["name"] in names:
            return False
        p, d = np.asarray(i["pos"], float), np.asarray(i["dir"], float)[:2]
        return any(float(d @ q) > 0.8 and abs(float((p - c)[:2] @ q)) < DROP_SIGNS
                   and abs(float((p - c)[0] * q[1] - (p - c)[1] * q[0])) < 4.0 and abs(p[2] - c[2]) < 3 for c, q in lamp)
    n = len(sig["instances"])
    sig["instances"] = [i for i in sig["instances"] if not replaced(i)]
    return n - len(sig["instances"])


# ------------------------------------------------------------------------------------------------ on the ground
def bind(g, ap):
    """The instance's point and direction such that the game hangs it on the approach (docstring, 3)."""
    p = ap["path"]
    pairs = set(zip(p.nodes[:-1], p.nodes[1:]))
    for back in np.arange(0.0, BACK + 0.1, 1.0):
        s = ap["s"] - back
        if s < 0.2:
            break
        c, d, i = p.at(s)
        if any(abs(p.s[k] - s) < AT_BEND and float(unit(p.X[k, :2] - p.X[k - 1, :2]) @ unit(p.X[k + 1, :2] - p.X[k, :2])) < 0.9
               for k in (i, i + 1) if 0 < k < len(p.s) - 1):
            continue                                      # on a sharp bend the game may take either edge
        e = p.edges[i]
        w = float(g.hw[p.nodes[i]] + g.hw[p.nodes[i + 1]]) / 2
        right = np.array([d[1], -d[0]])
        off = 0.0 if g.D[e] != 0 else w / 2
        for o in ((off, 0.0) if off else (0.0,)):
            q = np.round(np.r_[c[:2] + right * o, c[2]], 3)           # as signals.json has it
            if g.bound(q, d) in pairs and g.alone(q, pairs):
                n1, n2 = g.bound(q, d)
                if float(g.dir(n1, n2) @ d) > 0.9:
                    # the way the drivers come, not from before a turn out of another road
                    bend = max([p.s[k] for k in range(i + 1) if g.is_junction(p.nodes[k])], default=0.0)
                    come = max(s - LOOK, bend)
                    look = unit(c[:2] - p.at(come)[0][:2]) if s - come > 3.0 else d
                    lanes = max(g.lanes_of(e, p.nodes[i]), int(w * (2 if g.D[e] != 0 else 1) / LANE_W))
                    ap.update(s=s, pos=q, dir=d, look=look, axis=c, half=w, oneway=bool(g.D[e] != 0), lanes=lanes,
                              drive=float(g.drive[e]), road=g.names[g.road[e]], bound=(n1, n2), moved=float(back))
                    return True
    return False


PAVED = ("sidewalk", "walk", "pav", "asphalt", "kerb", "island")      # in the name of a material: one may stand on it


class Place:
    """The ground round the signals: carriageways, other paving, terrain, buildings, paint."""

    def __init__(self, zi, lv, pts):
        import road_lips
        tree = cKDTree(np.asarray(pts)[:, :2])
        self.terrain = Terrain(zi, lv)                    # on the triangles the game draws

        def tris(group, reach):
            out = {}
            for sn, pos in road_lips._shapes(zi, lv, group):
                far = 640.0 if "/roads/" in sn or sn.rsplit("/", 1)[0].endswith("buildings") or group in ("props", "walls") else 200.0
                if tree.query(pos[:2])[0] > far or PAINT in sn:      # not the lines of an earlier run
                    continue
                d = road_lips._load(zi, sn)
                if d is None:
                    continue
                T, _, M, _, _ = road_lips._tris(d, pos)
                if not len(T):
                    continue
                c = T.mean(1)[:, :2]                      # a long triangle counts by its corners, not its middle
                m = tree.query(c)[0] < reach + np.hypot(*np.moveaxis(T[:, :, :2] - c[:, None], 2, 0)).max(1)
                for mat in set(M[m]):                     # (a finished zone's names end in a hash)
                    out.setdefault(plain(mat), []).append(T[m & (M == mat)])
            return {k: np.concatenate(v) for k, v in out.items()}
        S = tris("roads/surfaces", 70.0)
        car = [up_faces(t) for m, t in S.items() if m in CARRIAGE_MATS or m == "mp_far_asphalt"]
        self.carr = TriSurface(np.concatenate(car + [np.zeros((0, 3, 3))]))
        # what a foot stands on: the asphalt goes on under the islands and pavements that lie on it, so each layer by itself
        raised = [tris(g, 70.0) for g in ("roads/sidewalks", "roads/islands", "roads/roundabouts")]
        other = {m: t for m, t in S.items() if "wall" not in m and m not in CARRIAGE_MATS and m != "mp_far_asphalt"}
        self.layers = [self.carr] + [TriSurface(np.concatenate([up_faces(t) for t in g.values()] + [np.zeros((0, 3, 3))])) for g in [other] + raised]
        # the places made by hand bring pavements of their own (props/rampe_lugano)
        hand = [(m, up_faces(t)) for g in ("props", "tunnels") for m, t in tris(g, 40.0).items() if m.startswith("mp_")]
        walk = [any(w in m for w in PAVED) for m, _ in hand]
        self.layers.append(TriSurface(np.concatenate([t for (_, t), w in zip(hand, walk) if w] + [np.zeros((0, 3, 3))])))
        P = tris("roads/markings", 40.0)
        self.paint = TriSurface(np.concatenate([P[m] for m in P if m == WHITE] + [np.zeros((0, 3, 3))]))
        self.tops = TriSurface(np.concatenate([up_faces(t) for t in tris("walls", 40.0).values()] +
                                              [t for (_, t), w in zip(hand, walk) if not w] + [np.zeros((0, 3, 3))]))
        W = [np.zeros((0, 2))]
        for grp in ("buildings", "walls", "landmarks", "railway"):
            for t in tris(grp, 40.0).values():
                n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
                v = t[np.abs(n[:, 2]) < 0.3 * np.linalg.norm(n, axis=1) + 1e-9]
                for a, b in ((0, 1), (1, 2), (2, 0)):
                    e = v[:, b, :2] - v[:, a, :2]
                    n = np.maximum(12, np.ceil(np.hypot(*e.T) / 0.25).astype(int) + 1)      # a long edge: every 25 cm
                    i = np.repeat(np.arange(len(v)), n)
                    f = (np.arange(len(i)) - np.repeat(np.cumsum(n) - n, n)) / (n[i] - 1)
                    W.append(v[i, a, :2] + e[i] * f[:, None])
        W = np.unique(np.round(np.concatenate(W), 1), axis=0)
        self.walls = cKDTree(W) if len(W) else None

    def height(self, x, y, z, reach=2.0):
        """The highest surface near the height z: what a pole stands on."""
        t = float(self.terrain.at(np.array([x]), np.array([y]))[0])
        h = [float(s.height([x], [y], "near", np.array([z + reach]))[0]) for s in self.layers] + [t]      # (from above: the top one)
        return max([v for v in h if np.isfinite(v) and abs(v - z) < reach], default=t)

    def in_wall(self, x, y, h):
        """Inside a thick wall or a platform made by hand, far from its faces: its top is over the foot."""
        t = self.tops.height([x], [y], "near", np.array([h + 1.0]))[0]
        return bool(np.isfinite(t) and 0.05 < t - h < 6.0)

    def on_carriageway(self, x, y, z, r=0.5):
        a = np.arange(8) * np.pi / 4
        X, Y = np.r_[x, x + r * np.cos(a)], np.r_[y, y + r * np.sin(a)]
        h = self.carr.height(X, Y, "near", np.full(9, z))
        return bool((np.isfinite(h) & (np.abs(h - z) < 2.5)).any())


def head_at(g, pl, ap, ahead, tight=False, far=False):
    """The place of a pole to the right of the approach, near `ahead` m beyond its stop point: (xyz, off) or None."""
    d = ap["look"]
    right = np.array([d[1], -d[0]])
    base = ap["axis"][:2]
    z = float(ap["axis"][2])
    offs = [ap["half"] + o for o in np.arange(0.6, 4.0 if far else 9.2, 0.5)]
    if ap["oneway"]:                                      # nowhere on the right: an island on the left
        offs += [-ap["half"] - o for o in np.arange(0.6, 5.2, 0.5)]
    r, gap = (0.25, 0.3) if tight else (0.5, 0.6)
    for off in offs:
        for da in (0, -1, 1, -2, 2, -3, 3, -4, 4, -5, -6, -7):
            if ahead + da < 0.0:
                continue
            q = base + d * (ahead + da) + right * off
            if pl.on_carriageway(*q, z, r) or pl.walls is not None and pl.walls.query(q)[0] < gap:
                continue
            if far and not pl.on_carriageway(*q, z, 3.5):  # beside the road the approach goes into, or nowhere
                continue
            if not tight and any(dd < (g.hw[g.E[e, 0]] + g.hw[g.E[e, 1]]) / 2 + 0.4 and abs(g.P[g.E[e, 0], 2] - z) < 4
                   for dd, e, _ in g.nearest(*q, 12.0)):
                continue
            h = pl.height(*q, z)
            if abs(h - z) > 1.2 or pl.in_wall(*q, h):
                continue
            return np.r_[q, h], float(off)
    return None


def set_line(pl, ap):
    """The painted stop line in front of the approach: its place along it moves the stop point there. True when there
    is one; else the corners of a new one in ap['line']."""
    d, right = ap["look"], np.array([ap["look"][1], -ap["look"][0]])
    c, z, w = ap["axis"][:2], float(ap["axis"][2]), ap["half"]
    lo, hi = (-w + 0.35, w - 0.35) if ap["oneway"] else (0.3, w - 0.35)
    if hi - lo < 1.0:
        return False
    o = np.linspace(lo, hi, 9)
    S = np.arange(-4.0, min(0.5 if ap.get("zebra") else LINE_AHEAD, ap["path"].s[-1] - ap["s"]) + 0.01, 0.15)
    Q = c + S[:, None, None] * d + o[None, :, None] * right
    h = pl.paint.height(Q[..., 0].ravel(), Q[..., 1].ravel(), "near", np.full(Q[..., 0].size, z)).reshape(len(S), 9)
    hit = (np.isfinite(h) & (np.abs(h - z) < 1.0)).mean(1)
    good = np.flatnonzero(hit * (hi - lo) > min(1.8, 0.6 * (hi - lo)))
    if len(good):
        ap["line_at"] = float(S[good[np.argmin(np.abs(S[good]))]])
        return True
    # the lane as wide as the asphalt really is there
    wide = np.linspace(0.0 if not ap["oneway"] else -w - 1, w + 1.0, 40)
    q = c + wide[:, None] * right
    a = pl.carr.height(q[:, 0], q[:, 1], "near", np.full(40, z))
    ok = np.isfinite(a) & (np.abs(a - z) < 1.0)
    if ok.sum() > 8:
        lo, hi = max(lo, float(wide[ok].min()) + 0.1), min(w + 0.6, float(wide[ok].max()) - 0.1)
    if hi - lo >= 1.0:
        ap["line"] = (c + right * lo, c + right * hi, d)
    return False


def hand_lenses(aps, lenses):
    """[(approach, lens)]: each lens of a hand-made head with the approach whose drivers look at it: the same direction, the
    head 8 m before to 32 m after the stop point, the nearest to its axis. None for a lens nobody has."""
    out = []
    for q in lenses:
        p, d, best = np.asarray(q["at"], float), np.asarray(q["dir"], float), None
        for ap in aps:
            t = np.asarray(ap["look"], float)
            r = p[:2] - np.asarray(ap["pos"], float)[:2]
            on, off = float(r @ t), abs(float(r[0] * t[1] - r[1] * t[0]))
            if float(d @ t) > 0.7 and -8.0 < on < 32.0 and off < 12.0 and (best is None or off + abs(on) < best[0]):
                best = (off + abs(on), ap)
        out.append((best[1] if best else None, q))
    return out


def paint_lines(pl, aps, lift=0.02, white=WHITE):
    """{tile: MeshBuilder} of the new stop lines, 0.5 m wide (SSV 6.10), on the carriageway."""
    out, n = {}, 0
    for ap in aps:
        if "line" not in ap:
            continue
        a, b, d = ap["line"]
        k = max(int(np.ceil(np.hypot(*(b - a)) / 0.5)), 1)
        U = a + (b - a) * np.linspace(0, 1, k + 1)[:, None]
        G = np.stack([U - d * 0.5, U])                    # its junction side on the stop point
        z = pl.carr.height(G[..., 0].ravel(), G[..., 1].ravel(), "near", np.full(2 * k + 2, ap["axis"][2])).reshape(2, k + 1)
        if not np.isfinite(z).all() or np.abs(z - ap["axis"][2]).max() > 1.0:
            ap.pop("line")
            continue
        P = np.dstack([G, z + lift])
        t = np.concatenate([np.stack([P[0, :-1], P[0, 1:], P[1, 1:]], 1), np.stack([P[0, :-1], P[1, 1:], P[1, :-1]], 1)])
        down = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])[:, 2] < 0
        t[down] = t[down][:, ::-1]
        V = t.reshape(-1, 3)
        key = tuple(np.floor(a / TILE).astype(int))
        out.setdefault(key, bng.MeshBuilder()).add(white, V, uvs=V[:, :2], normals=np.repeat([[0, 0, 1.0]], len(V), 0))
        n += 1
    return out, n


def finished_paint(zi, lv):
    """On a finished zone: (the name its white paint has there, the sight of the aerial photo or None), else None. Where
    lines_orto has run and the photo shows the road, a stop line that the photo does not show is not drawn."""
    import cdae
    f = next((n for n in sorted(zi.NameToInfo) if n.startswith(f"{lv}/art/shapes/roads/markings_net_") and n.endswith(".cdae")
              and any(plain(m["name"]) == WHITE for m in cdae.decode(zi.read(n))["materials"])), None)
    if f is None:
        return None
    import lines_orto
    rec = f"{lv}/finish_steps.json"
    data = lines_orto.load(lv.rsplit("/", 1)[-1]) if rec in zi.NameToInfo and b'"lines_orto"' in zi.read(rec) else None
    white = next(m["name"] for m in cdae.decode(zi.read(f))["materials"] if plain(m["name"]) == WHITE)
    return white, lines_orto.Seen(data["seen"]) if data else None


# ------------------------------------------------------------------------------------------------ the step
def photo_bars(levels):
    """The stop bars of the aerial photo in these levels: [(middle, direction along the bar)]."""
    out = []
    for lv in levels:
        f = os.path.join(PHOTO, lv + ".json.gz")
        if os.path.exists(f):
            for p in osm.read(f)["polys"]:
                if p["t"] == "stop":
                    q = np.array(p["p"], float)
                    out.append((q.mean(0), np.linalg.svd(q - q.mean(0))[2][0]))
    return out


def to_bars(js, bars, rep):
    """The stop point of an approach goes to the stop bar the aerial photo shows across its lane."""
    rep["bars_of_the_photo"] = 0
    if not bars:
        return
    tree = cKDTree([b[0] for b in bars])
    for j in js:
        for ap in j["approaches"]:
            p, best = ap["path"], None
            if ap["osm"] and max(ap["osm"]) < 0:                         # a junction newer than the photo
                continue
            for s in np.arange(max(ap["s"] - BAR_BACK, 1.0), min(ap["s"] + BAR_ON, p.s[-1]), 1.0):
                c, d, _ = p.at(s)
                for k in tree.query_ball_point(c[:2], 7.0):
                    v, u = bars[k][0] - c[:2], bars[k][1]
                    side = float(v[0] * d[1] - v[1] * d[0])              # to the right of the travel
                    if abs(float(v @ d)) < 0.6 and abs(float(u @ d)) < 0.5 and -1.5 < side < 6.5:
                        q = (abs(s - ap["s"]), s + float(v @ d))
                        best = q if best is None or q < best else best
            if best is not None:
                ap["s"] = max(best[1] - 0.8, 0.5)                        # the bar lies in front of the car
                rep["bars_of_the_photo"] += 1


def plan(roads, ways, nodes, rep, bars=()):
    """The signalled junctions of a level on its AI graph, every approach bound: (graph, junctions)."""
    g = Graph(roads)
    signals, rep["osm_skipped"] = osm_signals(ways, nodes)
    if len(g.P):
        lo, hi = g.P[:, :2].min(0) - 20, g.P[:, :2].max(0) + 20
        signals = [q for q in signals if lo[0] < q["x"] < hi[0] and lo[1] < q["y"] < hi[1]]
    rep["osm_signals"] = len(signals)
    if len(g.P):
        signals = signals + added_signals(signals, lo, hi, rep)
    rep["streets_opened"] = g.open_streets(signals, ways)
    js = junctions(g, signals, rep)
    to_bars(js, bars, rep)
    rep["not_bound"] = 0
    for j in js:
        ok = [ap for ap in j["approaches"] if bind(g, ap)]
        rep["not_bound"] += len(j["approaches"]) - len(ok)
        j["approaches"] = ok
    js = [j for j in js if j["approaches"]]
    # two approaches of one junction hung on the same stretch would be two lamps for one car
    for j in js:
        seen, keep = set(), []
        for ap in j["approaches"]:
            if ap["bound"] not in seen:
                seen.add(ap["bound"])
                keep.append(ap)
        j["approaches"] = keep
        if j["kind"] == "alternate" and len(keep) < 2:
            j["kind"] = "crossing"
        j["phases"] = phases(j)
        j["at"] = np.mean([ap["axis"] for ap in keep], axis=0)
    return g, js


def read_signals(zi, lv):
    f = f"{lv}/signals.json"
    s = json.loads(zi.read(f)) if f in zi.NameToInfo else {}
    return {k: s.get(k) or [] for k in ("instances", "controllers", "sequences")}


def traffic_lights_step(root, report=None, level=LEVEL_NAME, osm_data=None):
    t0 = time.time()
    lv = f"levels/{level}"
    zi = bng.LevelFiles(root)
    rep = {}
    ways, nodes = osm_data if osm_data is not None else (osm.load() if osm.available() else ([], []))
    roads = [o for o in read_items(zi, f"{lv}/{AI_ITEMS}") if o.get("nodes")]
    g, js = plan(roads, ways, nodes, rep, photo_bars([level])) if roads else (None, [])
    sig = read_signals(zi, lv)
    rep["old_lights_removed"] = drop_lights(sig)

    # the rows and files of an earlier run (or of the lights the markings wrote)
    files, gone = {}, set()
    pref = f"{lv}/main/MissionGroup/"
    rep["old_heads_removed"] = 0
    for name in zi.namelist():
        if name.startswith(f"{lv}/{PAINT}"):
            gone.add(name)
        if not (name.startswith(pref) and name.endswith("items.level.json")):
            continue
        raw = zi.read(name)
        if b"signalInstance" not in raw and PAINT.encode() not in raw:
            continue
        rows = [json.loads(l) for l in raw.decode("utf-8").splitlines() if l.strip()]
        keep = [r for r in rows if not r.get("signalInstance") and PAINT not in r.get("shapeName", "")]
        rep["old_heads_removed"] += sum(1 for r in rows if r.get("signalInstance"))
        files[name] = keep
    aps = [ap for j in js for ap in j["approaches"]]
    heads, painted, n_lines = [], {}, 0
    if aps:
        pl = Place(zi, lv, np.array([ap["pos"] for ap in aps]))
        rep["lines_there"] = 0
        for ap in aps:
            if set_line(pl, ap):
                rep["lines_there"] += 1
                s = ap["s"]
                ap["s"] += ap["line_at"]                  # onto the painted line, when that binds too
                if not bind(g, ap) or ap["moved"] > 1.0:
                    ap["s"] = s
                    bind(g, ap)
        for j in js:
            j["phases"] = phases(j)
        done = finished_paint(zi, lv)
        if done and done[1]:
            import lines_orto
            out = [ap for ap in aps if "line" in ap and done[1].far(np.mean(ap["line"][:2], 0)[None, :2])[0] < lines_orto.BLIND]
            rep["lines_not_in_the_photo"] = len(out)
            for ap in out:
                ap.pop("line")
        painted, n_lines = paint_lines(pl, aps, white=done[0] if done else WHITE)
        rep["no_place_for_a_head"] = []
        for j in js:
            for ap in j["approaches"]:
                d = ap["look"]
                rot = bng.rot_local_x_to(math.atan2(-d[0], d[1]))      # local +x to the right of the travel
                ap["heads"] = []
                spots = [next((q for q in (head_at(g, pl, ap, *how) for how in ((5.0,), (12.0,), (5.0, True), (14.0, True)))
                               if q is not None), None)]
                if ap["lanes"] >= FAR_LANES and j["kind"] == "junction":
                    spots.append(head_at(g, pl, ap, ap["path"].s[-1] - ap["s"] + 14.0, far=True))
                for q in spots:                           # the far one 6 m from the first or not at all
                    if q is not None and all(np.hypot(*(q[0][:2] - h[:2])) > 6 for h in ap["heads"]):
                        ap["heads"].append(q[0])
                if not ap["heads"]:
                    rep["no_place_for_a_head"].append([round(float(v), 1) for v in ap["pos"]])
                ap["_rot"] = rot
    lenses = []
    if aps and f"{lv}/{BY_HAND}" in zi.NameToInfo:
        found = hand_lenses(aps, json.loads(zi.read(f"{lv}/{BY_HAND}"))["lamps"])
        lenses = [(ap, q) for ap, q in found if ap is not None]
        rep["hand_made"] = {"lenses": len(lenses), "without_an_approach": len(found) - len(lenses)}
        for ap, _ in lenses:                          # no head of the game beside the hand-made ones
            ap["heads"] = []
    write_signals(sig, js)
    rep["signs_replaced"] = drop_signs(sig, aps)
    files[f"{lv}/signals.json"] = json.dumps(sig, indent=1).encode("utf-8")

    for ap in aps:
        for h in ap["heads"]:
            o = bng.tsstatic(HEAD, np.round(h, 3), rot=ap["_rot"], collision=True, annotation="TRAFFIC_SIGNALS",
                             dynamic=True, signalInstance=ap["name"])
            o["useInstanceRenderData"] = False            # instanceColor is the lamps' switch
            o["__parent"] = GROUP
            heads.append(o)
    for ap, q in lenses:
        d = q["dir"]
        o = bng.tsstatic(LENS % (q["lamp"], q["arrow"]), np.round(q["at"], 3), rot=bng.rot_local_x_to(math.atan2(-d[0], d[1])),
                         collision=False, annotation="TRAFFIC_SIGNALS", dynamic=True, signalInstance=ap["name"],
                         signalLamp=LENS_BIT[q["lamp"]])
        o["__parent"] = GROUP
        heads.append(o)
    count = collections.Counter()
    for o in heads:                                       # the same ids on every run: a second run changes nothing
        count[o["signalInstance"]] += 1
        o["persistentId"] = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{level}/{o['signalInstance']}/{count[o['signalInstance']]}"))
    p_items = f"{lv}/main/MissionGroup/props/items.level.json"
    rows = files[p_items] if p_items in files else read_items(zi, p_items)
    if heads and not any(r.get("name") == GROUP and r.get("class") == "SimGroup" for r in rows):
        rows.append({"name": GROUP, "class": "SimGroup", "persistentId": bng.pid(), "__parent": "props"})
        files[p_items] = rows
    if heads or f"{lv}/main/MissionGroup/props/{GROUP}/items.level.json" in zi.NameToInfo:
        files[f"{lv}/main/MissionGroup/props/{GROUP}/items.level.json"] = heads
    if painted:
        mk = f"{lv}/main/MissionGroup/roads/markings/items.level.json"
        rows = files[mk] if mk in files else read_items(zi, mk)
        parent = next((r["__parent"] for r in rows if "__parent" in r), "markings")
        with tempfile.TemporaryDirectory() as tmp:
            for (tx, ty), mb in sorted(painted.items()):
                rel = f"{PAINT}{tx:+03d}_{ty:+03d}" + (".cdae" if done else ".dae")
                origin = np.array([(tx + 0.5) * TILE, (ty + 0.5) * TILE, 0.0])
                f = os.path.join(tmp, "l.dae")
                mb.write_dae(f, name=f"signal_lines_{tx}_{ty}", origin=origin)
                data = open(f, "rb").read()
                if done:                                  # compile_shapes ran long ago
                    import dae2cdae
                    data = dae2cdae.compile_bytes(data)
                files[f"{lv}/{rel}"] = data
                gone.discard(f"{lv}/{rel}")
                rows.append({**bng.tsstatic(f"/levels/{level}/{rel}", origin, collision=False), "__parent": parent})
        files[mk] = rows
    now = time.localtime()[:6]
    with zi.writer() as zo:
        for i in zi.infolist():
            if i.filename not in files and i.filename not in gone:
                zo.keep(i)
        for nm, data in sorted(files.items()):
            if isinstance(data, list):
                data = "".join(json.dumps(r, separators=(",", ":")) + "\n" for r in data).encode("utf-8")
            zo.writestr(zipfile.ZipInfo(nm, now), data, compress_type=zipfile.ZIP_DEFLATED)

    rep.update(junctions=dict(collections.Counter(j["kind"] for j in js)), approaches=len(aps), heads=len(heads),
               new_stop_lines=n_lines, seconds=round(time.time() - t0))
    print("traffic lights:", {k: v for k, v in rep.items() if k != "osm_off_the_ai_roads"}, flush=True)
    rep["list"] = [{"name": j["name"], "kind": j["kind"], "at": [round(float(v), 1) for v in j["at"]], "cycle_s": j["cycle"],
                    "phases": [{"green_s": p[0], "clear_s": p[1], "approaches": [ap["name"] for ap in p[2]]} for p in j["phases"]],
                    "approaches": [{"name": ap["name"], "road": ap["road"], "pos": np.round(ap["pos"], 2).tolist(),
                                    "dir": np.round(ap["dir"], 4).tolist(), "osm": ap["osm"], "how": ap["how"],
                                    "lanes": ap["lanes"], "drive": ap["drive"], "to_junction_m": round(float(ap["path"].s[-1] - ap["s"]), 1),
                                    "heads": [np.round(h, 2).tolist() for h in ap["heads"]]} for ap in j["approaches"]]}
                   for j in js]
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(rep, open(report, "w"), indent=1, default=str)
    return rep
