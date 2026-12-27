"""The signs at the entrances of the motorways (Ticino zones, 2026-12-27; michi: "vorrei i cartelli alle entrate delle autostrade
che indicano dove vanno le varie entrate"). motorway.py signs the exits, seen from the motorway; this step signs the other side,
seen from the ordinary roads, for every ramp of dati/svincoli_ticino.json.gz (OpenStreetMap, beamng/svincoli/):

- the advance sign (OSStr 4.36 / 4.37) on every road that comes to the entrance: a blue board on a main road, a white one on the
  others, with a green field for each ramp: an arrow the way it turns off, the motorway's symbol, its number on red (4.58) and
  where it leads. It stands TARGET m before the entrance (art. 52: 20-100 m in a village, 150-250 m outside);
- the green pointer (4.31) at the mouth of the ramp, one arrow a place;
- where a ramp divides, one way for each direction of the motorway: a green board before the fork, and two pointers in the fork.

Where a ramp leads is what its sign says in OpenStreetMap (destination=*, on the ramp or further on along it). Where OSM is silent:
the next town of CORRIDORS along the motorway it joins and that motorway's end. A turn that is forbidden (one-way roads,
restrictions of OSM) is not signed on the road it is forbidden from.

Every sign stands on free ground of the level as built (cartelloni.Around): off the asphalt, clear of houses, walls, rails, lamps, other
signs and trunks, and in sight of who comes; it slides along the road for that, and what finds no place is left out and named in
the report. A zone keeps the signs inside its own core, the plan is the same for all of them.

A finishing step of build_level.py (FINISH, near the end) on the compiled level, and of swap_buildings.py on a finished zone
("ti_1_2 steps=entrance_signs"); alone: python entrance_signs.py LEVELROOT [--report x.json]. Idempotent: its folder is made again.
One picture and one material for all the signs of a zone, one shape (.cdae) for each TILE.
"""
import argparse, functools, json, math, os, re, sys, time, uuid
import numpy as np
import shapely
import bng
import osm
import signs_ch
from config import LEVEL_NAME, ZONE

DATA = os.path.join(osm.DATI, "svincoli_ticino.json.gz")
GROUP = "entrance_signs"
D = f"art/shapes/signs/{GROUP}"
GREEN, BLUE, WHITE, BLACK, RED = (0, 122, 61), (0, 76, 151), (250, 250, 248), (18, 18, 18), (200, 24, 32)
STEEL = (142, 146, 148)
LINKS = ("motorway_link", "trunk_link")
MAINS = ("motorway", "trunk")
CLOSED = ("no", "private", "permit", "permissive", "delivery", "emergency")
FORK_MIN = 45.0             # m of ramp before a fork: shorter, the signs of the entrance say it all
WALK = 6000.0               # m followed along ramps and motorway to learn where a ramp leads
NEAR_NEXT = 130.0           # m between two entrances on one road that share the board
TARGET = {True: 170.0, False: 80.0}     # m before the entrance: outside / in the villages (faster than FAST km/h or not)
FAST = 60
NEAREST, FARTHEST = 28.0, 260.0
STRAIGHT, SLIGHT, SHARP = 12.0, 58.0, 128.0   # degrees a ramp turns off: under it straight on, half right, no turn at all
EDGE = (0.6, 4.5)           # m from the asphalt to the inner edge of a board
FOOT = {"board": 2.1, "pointer": 2.0}         # m under a sign: people walk there
ROW, PX = 72, 208.0         # px a line of a board, px a metre
TILE = 256.0
SHEET = 2048
SEEN = 1100.0               # m a sign is drawn to

# the towns along a motorway: the ones a ramp names where OSM does not say it. (name, how far along the axis it is still ahead)
CORRIDORS = {
    "A2": (1, [("Milano", -40000), ("Chiasso", -20500), ("Mendrisio", -13300), ("Lugano", 1500), ("Bellinzona", 22500), ("San Gottardo", 59500),
               ("Luzern", 110000)]),
    "A13": (1, [("Lugano", 0), ("Bellinzona", 22500), ("San Bernardino", 56500), ("Chur", 90000)]),
    "A13W": (0, [("Locarno", -5500), ("Bellinzona", 11500), ("Lugano", 90000)]),
    "A24": (0, [("Italia", -90000), ("Stabio", 2000), ("Mendrisio", 90000), ("Lugano", 90001)]),
}
# a sign has the name a town gives itself (Luzern, Zürich, Chur); the long ones short, as motorway.py has them, and two slips of OSM
CASE = {"San Gottardo": "S. Gottardo", "San Bernardino": "S. Bernardino", "Gotthardtunnel": "Gotthard", "Airiolo": "Airolo"}
# ramps to the road of the Vedeggio-Cassarate tunnel, which has no number and no sign in OSM: as the sign at its other end (Via Sonvico)
TO = {174902092: (["Bellinzona", "Chiasso"], "A2"), 31902399: (["Bellinzona", "Chiasso"], "A2"), 1124672345: (["Bellinzona", "Chiasso"], "A2"), 31902403: (["Bellinzona", "Chiasso"], "A2")}


# ------------------------------------------------------------------ the roads
def load(path=DATA):
    """(ways, junction restrictions {(from way, node): [(kind, to way)]})."""
    d = osm.read(path)
    ways, _ = osm.parse(d["elements"])
    turns = {}
    for e in d["elements"]:
        if e["type"] != "relation" or e["tags"].get("type") != "restriction":
            continue
        by = {}
        for m in e["members"]:
            by.setdefault(m["role"], []).append((m["type"], m["ref"]))
        kind = e["tags"].get("restriction", "")
        for t, node in by.get("via", []):
            for _, a in by.get("from", []) if t == "n" else []:
                turns.setdefault((a, node), []).extend((kind, b) for _, b in by.get("to", []))
    return ways, turns


def titled(p):
    """MILANO VARESE -> Milano Varese, and the names as a sign in Ticino has them."""
    p = " ".join(p.split())
    p = p.title() if p.isupper() and len(p) > 3 else p
    return CASE.get(p, p)


def places(v, most=3):
    out = []
    for p in re.split(r"[;|]", v or ""):
        p = titled(p)
        if p and p not in out:
            out.append(p)
    return out[:most]


class Net:
    """The roads of the extract as a graph of directed edges."""

    def __init__(self, ways, turns=()):
        self.ways, self.turns = [w for w in ways if w["tags"].get("highway") in osm.DRIVE and len(w["nodes"]) == len(w["xy"])], dict(turns or {})
        self.xy, self.out, self.into, self.ring = {}, {}, {}, {}
        for k, w in enumerate(self.ways):
            d = osm.oneway_dir(w["tags"])
            n = w["nodes"]
            for a, b, p, q in zip(n[:-1], n[1:], w["xy"][:-1], w["xy"][1:]):
                self.xy[a], self.xy[b] = p, q
                if d >= 0:
                    self.out.setdefault(a, []).append((b, k)), self.into.setdefault(b, []).append((a, k))
                if d <= 0:
                    self.out.setdefault(b, []).append((a, k)), self.into.setdefault(a, []).append((b, k))
        self.kind = [w["tags"]["highway"] for w in self.ways]
        import direction_signs
        self.rings = direction_signs.roundabouts(self.ways)
        for i, (_, _, ns) in enumerate(self.rings):
            self.ring.update(dict.fromkeys(ns, i))
        self.rest = shapely.STRtree([w["line"] for w in ways if w["tags"].get("highway") in ("rest_area", "services")])

    def tag(self, k, t, default=""):
        return self.ways[k]["tags"].get(t, default)

    def is_link(self, k):
        return self.kind[k] in LINKS

    def is_main(self, k):
        return self.kind[k] == "motorway" or self.kind[k] == "trunk" and (self.tag(k, "motorroad") == "yes" or self.tag(k, "ref").startswith("A"))

    def step(self, a, b):
        return float(np.hypot(*(self.xy[b] - self.xy[a])))

    def ahead(self, a, b, reach):
        """The polyline from node a over b, on over the straightest way at every node, up to reach m."""
        P, n, seen = [self.xy[a], self.xy[b]], self.step(a, b), {a, b}
        while n < reach:
            u = P[-1] - P[-2]
            nxt = [c for c, _ in self.out.get(b, []) if c not in seen]
            if not nxt:
                break
            c = max(nxt, key=lambda c: _cos(u, self.xy[c] - self.xy[b]))
            n += self.step(b, c)
            a, b = b, c
            seen.add(c)
            P.append(self.xy[c])
        return np.array(P)

    def entrances(self):
        """[(node, first node of the ramp, way)]: where a ramp leaves the ordinary roads and leads to a motorway."""
        out = []
        for n in self.out:
            if any(self.is_link(k) or self.is_main(k) for _, k in self.into.get(n, [])):
                continue
            if not any(not self.is_link(k) and not self.is_main(k) for _, k in self.into.get(n, [])):
                continue
            for b, k in self.out[n]:
                if self.is_link(k) and not self.closed(k) and not self.at_rest(n):
                    out.append((n, b, k))
        return sorted(out)

    def closed(self, k):
        """A ramp for the maintenance or the police only: nobody else is told of it."""
        return any(self.tag(k, t) in CLOSED for t in ("access", "vehicle", "motor_vehicle")) and self.tag(k, "motor_vehicle") not in ("yes", "designated")

    def at_rest(self, n):
        """A rest area: its way back to the motorway is no entrance."""
        p = shapely.Point(self.xy[n])
        return any(self.kind[k] == "service" for _, k in self.into.get(n, [])) and len(
            self.rest.query(p, predicate="dwithin", distance=250.0)) > 0

    # -------------------------------------------------------- where a ramp leads
    def leads(self, a, b, k):
        """[{"to": places, "road": number, "trail": nodes}] of the ramp that goes from node a over b: one entry for each
        motorway direction it reaches. trail: the nodes up to the motorway. A piece of ramp after a fork without a sign of its own
        leads where the sign before the fork says."""
        if self.ways[k]["id"] in TO:
            to, road = TO[self.ways[k]["id"]]
            return [{"to": [titled(t) for t in to], "road": road, "trail": [a, b]}]
        found = []
        self._follow(a, b, k, 0.0, [], None, found, set())
        out = []
        for to, ref, trail in found:
            if not any(o["to"] == to and o["road"] == ref for o in out):
                out.append({"to": to, "road": ref, "trail": trail})
        return [o for o in out if o["to"]]

    def _follow(self, a, b, k, n, trail, says, found, seen):
        while True:
            if says is None and self.tag(k, "destination") and self.is_link(k):
                says = places(self.tag(k, "destination"))
            n += self.step(a, b)
            trail = trail + [a]
            if (a, b) in seen or n > WALK:
                return
            seen.add((a, b))
            nxt = [(c, j) for c, j in self.out.get(b, []) if self.is_link(j) or self.is_main(j)]
            main = [(c, j) for c, j in nxt if self.is_main(j)]
            if main:
                u = self.xy[b] - self.xy[a]                     # onto a road of both directions: not the one it would turn back into
                on = [q for q in main if _cos(u, self.ahead(b, q[0], 40.0)[-1] - self.xy[b]) > -0.2] or main[:1]
                for c, j in on[:1] if says else on:
                    ref = self.number(b, c, j)
                    found.append((says or self.guess(ref, b, c), ref, trail + [b]))
                return
            if not nxt:
                return
            for c, j in nxt[1:]:
                self._follow(b, c, j, n, trail, None if self._ahead_says(b, c, j) else says, found, seen)
            if len(nxt) > 1 and self._ahead_says(b, *nxt[0]):
                says = None
            a, (b, k) = b, nxt[0]

    def _ahead_says(self, a, b, k):
        """Whether the piece of ramp after a fork has a sign of its own."""
        n = 0.0
        while n < 500.0 and self.is_link(k):
            if self.tag(k, "destination"):
                return True
            n += self.step(a, b)
            nxt = self.out.get(b, [])
            if len(nxt) != 1:
                return False
            a, (b, k) = b, nxt[0]
        return False

    def number(self, a, b, k):
        """The number of the motorway that goes on from node a over b (on along it where the first piece has none)."""
        n, seen = 0.0, set()
        while n < WALK and (a, b) not in seen:
            seen.add((a, b))
            m = re.search(r"\bA ?(\d+)", self.tag(k, "ref"))
            if m:
                return "A" + m[1]
            n += self.step(a, b)
            nxt = sorted((j for j in self.out.get(b, []) if self.is_main(j[1]) or self.is_link(j[1])), key=lambda j: not self.is_main(j[1]))
            if not nxt:
                break
            a, (b, k) = b, nxt[0]
        return None

    def guess(self, ref, a, b):
        """The towns ahead on motorway ref, seen from node a towards b."""
        p = self.xy[a]
        P = self.ahead(a, b, 900.0)
        key = "A13W" if ref == "A13" and p[1] < 26000 and p[0] < 11000 else ref
        if key not in CORRIDORS:
            return []
        ax, towns = CORRIDORS[key]
        up = P[-1][ax] > p[ax]
        ahead = [t for t, s in (towns if up else towns[::-1]) if (s - p[ax]) * (1 if up else -1) > 4000.0]
        end = {("A2", True): "San Gottardo", ("A2", False): "Chiasso", ("A13", True): "San Bernardino", ("A13", False): "Bellinzona"}.get((key, up))
        out = ahead[:1] + ([end] if end in ahead[1:] else ahead[1:2])
        return [titled(t) for t in out]

    # -------------------------------------------------------- the roads that come to it
    def allowed(self, way, node, to):
        """False where OSM forbids the turn from the way (index) over the node into the way `to`."""
        t = self.turns.get((self.ways[way]["id"], node), [])
        w = self.ways[to]["id"]
        only = [b for kind, b in t if kind.startswith("only_")]
        return not any(kind.startswith("no_") and b == w for kind, b in t) and (not only or w in only)

    def back(self, n, a, k, reach, stop=()):
        """(nodes, polyline) from node n backwards over a, against the traffic, the straightest way at every node; ends at a
        roundabout, at the nodes of `stop`, or at another entrance or end of a ramp."""
        N, s = [n, a], self.step(n, a)
        while s < reach:
            b = N[-1]
            if b in self.ring or b in stop:
                break
            u = self.xy[b] - self.xy[N[-2]]
            nxt = [(c, j) for c, j in self.into.get(b, []) if c not in N and not self.is_main(j) and (self.kind[j] != "service" or self.kind[k] == "service")
                   and _cos(u, self.xy[c] - self.xy[b]) > 0.6]
            if not nxt:
                break
            c, _ = max(nxt, key=lambda q: _cos(u, self.xy[q[0]] - self.xy[b]))
            s += self.step(b, c)
            N.append(c)
        return N, np.array([self.xy[i] for i in N])


def _cos(u, v):
    return float(u @ v) / max(float(np.hypot(*u) * np.hypot(*v)), 1e-9)


def turn_of(u, v):
    """Degrees from heading u to heading v, right positive."""
    return -math.degrees(math.atan2(u[0] * v[1] - u[1] * v[0], float(u @ v)))


def at(P, s):
    """(point, direction) s m along the polyline P."""
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    s = float(np.clip(s, 0, d[-1]))
    f = lambda q: np.array([np.interp(q, d, P[:, 0]), np.interp(q, d, P[:, 1])])
    v = f(min(s + 4.0, d[-1])) - f(max(s - 4.0, 0.0))
    return f(s), v / max(np.hypot(*v), 1e-9)


def length(P):
    return float(np.hypot(*np.diff(P, axis=0).T).sum())


def plan(net):
    """({"boards": [...], "pointers": [...], "forks": [...]}, rows of the report). A board: the way back from the entrance (path), its road and
    fields [(turn in degrees, places, number)]; a pointer: the approach it is for, the ramp, its side; a fork: ramp and two ways."""
    ent = net.entrances()
    info = {}
    for n, b, k in ent:
        L = net.leads(n, b, k)
        if L:
            info[(n, b)] = L
    ent = [e for e in ent if e[:2] in info]
    nodes = {e[0] for e in ent}
    boards, pointers, forks, rows = [], [], [], []
    for n, b, k in ent:
        L = info[(n, b)]
        ramp = net.ahead(n, b, 120.0)
        to = []                                                # one field for a ramp: the first place of each way, then the others
        for i in range(3):
            for o in L:
                if len(o["to"]) > i and o["to"][i] not in to:
                    to.append(o["to"][i])
        roads = sorted({o["road"] for o in L if o["road"]})
        field = {"to": to[:3], "road": roads[0] if len(roads) == 1 else None}
        ring = net.ring.get(n)
        row = {"at": [round(float(v)) for v in net.xy[n]], "way": net.ways[k]["id"], "to": [(o["road"], o["to"]) for o in L], "ring": ring is not None,
               "id": (n, b), "boards": 0, "pointer": 0, "missing": []}
        rows.append(row)
        if ring is not None:
            c, rad, ns = net.rings[ring]
            arms = [(m, a, j) for m in ns for a, j in net.into.get(m, []) if a not in ns and not net.is_link(j)]
        else:
            arms = [(n, a, j) for a, j in net.into.get(n, []) if a != b and net.allowed(j, n, k)]
        for m, a, j in arms:
            if net.kind[j] == "service" and any(net.kind[q] != "service" for _, _, q in arms):
                continue
            N, P = net.back(m, a, j, FARTHEST + 60.0)
            u = -(at(P, 18.0)[0] - P[0])
            r = at(ramp, 40.0)[0] - (ramp[0] if ring is None else net.rings[ring][0])
            turn = turn_of(u, r)
            if ring is None and abs(turn) > SHARP:
                continue
            onto = ring is None and not [c for c, _ in net.out[n] if c not in (a, b)]     # the road itself becomes the ramp
            if ring is None and not onto and abs(turn) < STRAIGHT + 8:           # it leaves at a small angle: on which side of the road
                on = max((net.ahead(n, c, 60.0) for c, _ in net.out[n] if c not in (a, b)), key=lambda Q: _cos(u, at(Q, 40.0)[0] - Q[0]))
                turn = math.copysign(25.0, turn_of(at(on, 40.0)[0] - on[0], r))
            boards.append({"key": (m, a), "nodes": N, "path": P, "way": j, "fields": [dict(field, turn=turn, id=(n, b))], "ring": ring is not None})
            if ring is None and not onto:
                pointers.append({"id": (n, b), "node": n, "u": u / max(np.hypot(*u), 1e-9), "side": 1 if turn >= 0 else -1, "turn": turn, "field": field,
                                 "path": P, "ramp": ramp})
        if ring is not None:
            pointers.append({"id": (n, b), "node": n, "ring": net.rings[ring], "field": field, "ramp": ramp})
        for f in fork_nodes(net, L):
            forks.append({"id": (n, b), **f})
    # one board for the ramps of one approach, and for two entrances one after the other
    by = {}
    for o in boards:
        by.setdefault(o["key"], []).append(o)
    one = []
    for key, g in by.items():
        o = dict(g[0], fields=[f for q in g for f in q["fields"]])
        one.append(o)
    one.sort(key=lambda o: o["key"])
    gone = set()
    for i, o in enumerate(one):
        for m, q in enumerate(one):
            if m == i or i in gone or m in gone or q["key"][0] not in o["nodes"][1:] or q["key"][1] not in o["nodes"][1:]:
                continue
            s = length(o["path"][:o["nodes"].index(q["key"][0]) + 1])
            if s < NEAR_NEXT:                                  # o lies behind q: q's board says both
                q["fields"] += [dict(f, then=True) for f in o["fields"] if f["id"] not in {g["id"] for g in q["fields"]}]
                gone.add(i)
            else:                                              # its own board stands between the two
                o["path"] = o["path"][:o["nodes"].index(q["key"][0]) + 1]
    boards = [o for i, o in enumerate(one) if i not in gone]
    for o in boards:
        # two ramps to the same places (one from each side of the road): the one that is nearer
        f = []
        for q in sorted(o["fields"], key=lambda q: (bool(q.get("then")), abs(q["turn"]))):
            if not any(p["road"] == q["road"] and (set(p["to"]) <= set(q["to"]) or set(q["to"]) <= set(p["to"])) for p in f):
                f.append(q)
        o["fields"] = sorted(f, key=lambda q: (abs(q["turn"]) >= STRAIGHT, q["turn"]))
        if o["ring"] and len(f) > 1:                           # two exits of a roundabout never get the same arrow
            f = sorted(o["fields"], key=lambda q: -q["turn"])
            for q, p in zip(f[1:], f):
                if tilt(q["turn"]) == tilt(p["turn"]):
                    q["turn"] = {90.0: 45.0, 45.0: 0.0, 0.0: -45.0}.get(tilt(p["turn"]), -90.0)
    return {"boards": boards, "pointers": pointers, "forks": forks}, rows


def fork_nodes(net, leads):
    """The places where the ways of a ramp to its directions part: [{"trail": line up to the fork, "ways": [(line on, places, number)]}]."""
    out = []
    if len(leads) < 2:
        return out
    a, b = leads[0], leads[1]
    m = 0
    while m < min(len(a["trail"]), len(b["trail"])) and a["trail"][m] == b["trail"][m]:
        m += 1
    if m < 2 or m >= min(len(a["trail"]), len(b["trail"])):
        return out
    line = lambda ns: np.array([net.xy[i] for i in ns])
    trail = line(a["trail"][:m])
    ways = [(line(o["trail"][m - 1:]), o["to"], o["road"]) for o in (a, b)]
    u = at(trail, length(trail))[1]
    ways.sort(key=lambda w: turn_of(u, at(w[0], 60.0)[0] - w[0][0]))
    out.append({"trail": trail, "ways": ways, "node": a["trail"][m - 1]})
    return out


# ------------------------------------------------------------------ pictures
def symbol(c, x, y, h):
    """The motorway of 4.01, small: two carriageways and the bridge."""
    m = x + h * .5
    for s in (-1, 1):
        c.poly([(m + s * h * .05, y + h), (m + s * h * .42, y + h), (m + s * h * .2, y), (m + s * h * .03, y)], WHITE)
    c.rect(x, y + h * .28, x + h, y + h * .42, WHITE)


def tablet(c, x, y, h, road):
    """4.58: the number of the motorway, white on red."""
    w = h * (1.15 if len(road) < 3 else 1.4)
    c.rect(x, y, x + w, y + h, WHITE, radius=h * .16)
    c.rect(x + 3, y + 3, x + w - 3, y + h - 3, RED, radius=h * .12)
    c.text(x + w / 2, y + h / 2, road.lstrip("A"), h * .58, WHITE, max_w=w * .8)
    return w


def arrow(c, cx, cy, size, deg, fg):
    """An arrow with its middle at (cx, cy), turned by deg to the right of straight up."""
    a = math.radians(deg)
    R = lambda x, y: (cx + x * math.cos(a) - y * math.sin(a), cy + x * math.sin(a) + y * math.cos(a))
    s = size
    c.poly([R(-s * .09, s * .5), R(s * .09, s * .5), R(s * .09, -s * .08), R(-s * .09, -s * .08)], fg)
    c.poly([R(0, -s * .52), R(-s * .33, -s * .02), R(s * .33, -s * .02)], fg)


def tilt(turn):
    """The arrow of a ramp that turns off by `turn` degrees."""
    a = abs(turn)
    return 0.0 if a < STRAIGHT else math.copysign(45.0 if a < SLIGHT else 90.0, turn)


@functools.lru_cache(maxsize=None)
def _wide(s, height):
    l, _, r, _ = signs_ch._font(height * 1.38 * signs_ch.SS).getbbox(s)
    return (r - l) / signs_ch.SS


def left_text(c, x, cy, s, height, fg, room):
    w = min(_wide(s, height), room)
    c.text(x + w / 2, cy, s, height, fg, max_w=room)


def board_image(fields, main=True, frame=True, w=560):
    """The advance sign: a field for each ramp. fields: [{"to", "road", "turn"}]."""
    e, gap = (14, 12) if frame else (6, 6)
    hs = [ROW * (len(f["to"]) + 1) + 18 for f in fields]
    H = int(2 * e + sum(hs) + gap * (len(hs) - 1))
    c = signs_ch.Canvas(w, H)
    ground = (BLUE if main else WHITE) if frame else GREEN
    c.rect(0, 0, w, H, WHITE if main or not frame else BLACK)
    c.rect(4, 4, w - 4, H - 4, ground)
    y = e
    for i, (f, h) in enumerate(zip(fields, hs)):
        if frame:
            c.rect(e, y, w - e, y + h, WHITE)
            c.rect(e + 3, y + 3, w - e - 3, y + h - 3, GREEN)
        elif i:
            c.rect(e, y - gap / 2 - 2, w - e, y - gap / 2 + 2, WHITE)
        left = f["turn"] < -STRAIGHT
        ax = e + 66 if left else w - e - 66
        arrow(c, ax, y + h / 2, 104, tilt(f["turn"]), WHITE)
        x = e + 134 if left else e + 22
        symbol(c, x, y + 15, ROW - 22)
        if f["road"]:
            tablet(c, x + ROW - 8, y + 13, ROW - 18, f["road"])
        for m, t in enumerate(f["to"]):
            left_text(c, x, y + ROW * (m + 1.5) + 6, t, ROW * .5, WHITE, w - 2 * e - 160)
        y += h + gap
    return c.done()


def pointer_image(place, road, right=True, w=440, h=88):
    """4.31: a green pointer with the motorway's symbol, its number and a place. (The plate is cut to its outline as a mesh.)"""
    c = signs_ch.Canvas(w, h)
    c.rect(0, 0, w, h, WHITE)
    c.poly([(x * w, (1 - y) * h) for x, y in outline(right, 5 / h, w / h)], GREEN)
    tip = h * .45
    x = 16 if right else tip + 14
    end = w - tip - 6 if right else w - 14
    symbol(c, x, h * .24, h * .52)
    x += h * .62
    if road:
        x += tablet(c, x, h * .22, h * .56, road) + 10
    left_text(c, x, h / 2, place, h * .42, WHITE, end - x)
    return c.done()


def outline(right, inset=0.0, ratio=5.0):
    """The five corners of a pointer in its picture (0-1, y up), counter-clockwise; inset: of its height."""
    t, i, j = 0.45 / ratio, inset / ratio, inset
    P = [(i, j), (1 - t - i * .4, j), (1 - i * 1.5, .5), (1 - t - i * .4, 1 - j), (i, 1 - j)]
    return P if right else [(1 - x, y) for x, y in P[::-1]]


class Sheet:
    """All the pictures of a zone on one page, with a grey corner for posts and backs."""

    def __init__(self):
        self.cells, self.at = {}, {}

    def add(self, key, make):
        if key not in self.cells:
            self.cells[key] = make()
        return self.cells[key]

    def image(self):
        """The page; self.at then holds (x0, y0, x1, y1) in uv, v from the bottom."""
        from PIL import Image
        W, pad = SHEET, 10
        order = sorted(self.cells, key=lambda k: (-self.cells[k].height, str(k)))
        x, y, line, spot = 64, 0, 64, {}
        for k in order:
            im = self.cells[k]
            if x + im.width + 2 * pad > W:
                x, y, line = 0, y + line, 0
            spot[k] = x + pad, y + pad
            x += im.width + 2 * pad
            line = max(line, im.height + 2 * pad)
        H = 1 << max(8, math.ceil(math.log2(y + line)))
        page = Image.new("RGB", (W, H), STEEL)
        for k, (a, b) in spot.items():
            im = self.cells[k].convert("RGBA")
            flat = Image.new("RGB", im.size, WHITE)
            flat.paste(im, (0, 0), im)
            page.paste(flat.resize((im.width + 8, im.height + 8)), (a - 4, b - 4))   # its own colour round it, for the mip levels
            page.paste(flat, (a, b))
            self.at[k] = (a / W, 1 - (b + im.height) / H, (a + im.width) / W, 1 - b / H)
        self.grey = (24 / W, 1 - 24 / H)
        return page


# ------------------------------------------------------------------ the place of a sign
class Site:
    """The free ground beside the roads (cartelloni.Around) for boards and pointers."""

    def __init__(self, around, ground):
        self.A, self.ground = around, ground
        self.stood, self.seen = [], []                         # its own signs: footprints, and the views to them

    def road_edge(self, p, r, z, reach=16.0):
        """m from p along r to where the asphalt at the height z ends for good (a gap under 1.5 m is a joint); None off the road."""
        ray = shapely.linestrings([p - r * 3.0, p + r * reach])
        i = self.A.near(ray, 0.0, "road", z - 2.0, z + 2.0)
        if not len(i):
            return None
        cut = shapely.union_all(shapely.intersection(ray, self.A.geo[i]))
        parts = sorted((float((np.asarray(g.coords[0]) - p) @ r), float((np.asarray(g.coords[-1]) - p) @ r))
                       for g in getattr(cut, "geoms", [cut]) if g.geom_type == "LineString")
        end = None
        for a, b in parts:
            a, b = min(a, b), max(a, b)
            if end is None:
                if b > -1.0 and a < 3.0:
                    end = b
            elif a - end < 1.5:
                end = max(end, b)
        return end if end is None or end < reach - 0.1 else None

    def deck(self, p, near=None):
        """The height of the asphalt at p: that nearest to `near`, else to the ground."""
        i = self.A.near(shapely.Point(p), 1.0, "road", -1e9, 1e9)
        if not len(i):
            return None
        z = self.A.z[i].mean(1)
        return float(z[np.argmin(np.abs(z - (self.ground(*p) if near is None else near)))])

    def heights(self, P, reach=260.0, step=4.0):
        """The height of the road along the path P, as a function of the metres from its start. Where roads cross at two levels it
        is the one that goes on without a jump, not the one nearest to the ground: that is the road under the bridge."""
        S = np.arange(0.0, max(min(length(P), reach), step) + 0.1, step)
        S, Z, last = S[S <= max(length(P), 0.1)], [], None
        cost, back = [], []
        for s in S:
            p, _ = at(P, s)
            i = self.A.near(shapely.Point(p), 1.0, "road", -1e9, 1e9)
            z = np.unique(np.round(self.A.z[i].mean(1) / 0.5) * 0.5) if len(i) else np.zeros(0)
            if not len(z):
                z = np.array([self.ground(*p)] if last is None else [np.nan])
            if np.isnan(z).all():                              # no asphalt here: as before
                z = Z[-1].copy()
            if last is None:
                c, b = np.zeros(len(z)), np.zeros(len(z), int)
            else:
                m = last[None] + np.maximum(np.abs(z[:, None] - Z[-1][None]) - 0.12 * step, 0.0)
                b = m.argmin(1)
                c = m[np.arange(len(z)), b]
            Z.append(z)
            cost.append(c)
            back.append(b)
            last = c
        k, way = int(np.argmin(last)), []
        for z, b in zip(Z[::-1], back[::-1]):
            way.append(z[k])
            k = b[k]
        way = np.array(way[::-1])
        return lambda s: float(np.interp(s, S, way))

    def fault(self, c, t, f, w, h, foot, z, strict=True):
        """Why a sign w wide, h high, its foot over z, must not stand at c (t along it, f where it faces); None: it may."""
        import cartelloni as ca
        g = ca.footprint(c, t, f, w)
        gr = [self.ground(*(c + t * w * u)) for u in (-.5, 0, .5)]
        lo, hi = min(gr), max(gr)
        A = self.A
        if len(A.near(g, 0.35, "road", z - 1.5, z + foot + h)):
            return "asphalt"
        ax = A.ax[A.tree.query_ball_point(c, w / 2 + 12.0)] if len(A.ax) else A.ax
        ax = ax[np.abs(ax[:, 2] - z) < 3.0]
        if len(ax) and (shapely.distance(g, shapely.points(ax[:, :2])) < ax[:, 3] + 0.2).any():
            return "a lane"
        if not (-4.0 < lo - z and hi - z < 1.4):
            return "a drop or a bank"
        if any(shapely.distance(g, q) < 1.2 for q in self.stood):
            return "another sign"
        if len(A.near(g, 0.4, "building", lo + .3, z + foot + h + .3)):
            return "a house"
        if len(A.near(g, 0.25, "thing", lo + .3, z + foot + h)) or len(A.near(g, 0.5, "trunk", lo - 2, z + foot + h)):
            return "something in the way"
        if strict and len(A.near(g, 0.1, "paved", z - 1.0, z + 1.0)):
            return "paved ground"
        return None

    def hidden(self, c, zc, eye, t=None, w=0.0):
        """How many things stand between a sign (its middle c, zc; t along it, w wide) and the eye (x, y, z): the most over its middle
        and its two halves. A hill or a sign of ours counts as four."""
        if t is not None:
            return max(self.hidden(c + t * w * u, zc, eye) for u in (-.35, 0, .35))
        ln = shapely.LineString([eye[:2], c])
        n = 4 if any(shapely.intersects(ln, q) for q in self.stood) else 0
        for s in np.linspace(0.1, 0.95, 12):
            x, y = np.asarray(eye[:2]) * (1 - s) + np.asarray(c) * s
            if self.ground(x, y) > eye[2] + (zc - eye[2]) * s + 0.1:
                n = 4
                break
        for k, r in (("building", 0.0), ("thing", 0.3), ("trunk", 1.6), ("bush", 0.8)):
            i = self.A.index.query(ln, predicate="dwithin", distance=r)
            i = i[self.A.kinds[i] == THINGS.index(k)]
            if not len(i):
                continue
            s = shapely.line_locate_point(ln, shapely.centroid(self.A.geo[i])) / max(ln.length, 1e-6)
            z = eye[2] + (zc - eye[2]) * s
            top = self.A.z[i, 1] + (4.0 if k == "trunk" else 0.0)
            n += int(((s > .02) & (s < .97) & (self.A.z[i, 0] < z + .3) & (top > z - .3)).sum())
        return n

    def beside(self, P, spots, side, w, h, foot):
        """The best place beside the path P (from the entrance backwards): spots, the distances to try in their order.
        (centre, along, facing, height of the road, distance)."""
        best, level = None, self.heights(P, max(spots) + 60.0)
        for rank, s in enumerate(spots):
            p, d = at(P, s)
            u = -d                                             # where the traffic goes
            z = self.deck(p, level(s))
            if z is None or abs(z - level(s)) > 1.0:
                continue
            r = np.array([u[1], -u[0]]) * side
            e = self.road_edge(p, r, z)
            if e is None:
                continue
            for off in np.arange(EDGE[0], EDGE[1], 0.5):
                c = p + r * (e + off + w / 2)
                t = np.array([-u[1], u[0]])
                for strict in (True, False):
                    if self.fault(c, t, -u, w, h, foot, z, strict):
                        continue
                    q, _ = at(P, s + 45.0)
                    ze = self.deck(q, z)
                    q = q + r * -0.5
                    hid = 4 * self.before(c, t, -u, w) + self.hidden(c, z + foot + h / 2, (*q, (z if ze is None else ze) + 1.3), t, w)
                    cost = rank * 1.0 + off * 1.2 + (0 if strict else 4.0) + min(hid, 4) * 12.0
                    if best is None or cost < best[0]:
                        best = cost, (c, t, -u, z, s)
                    break
            if best is not None and best[0] < rank:            # what comes now cannot be better
                break
        return None if best is None else best[1]

    def before(self, c, t, f, w):
        """How many signs that stand already this one would cover."""
        import cartelloni as ca
        g = ca.footprint(c, t, f, w)
        return sum(bool(shapely.intersects(v, g)) for v in self.seen)

    def stand(self, c, t, f, w):
        import cartelloni as ca
        self.stood.append(ca.footprint(c, t, f, w))
        v = np.array([f[1], -f[0]])                            # the view of who comes along: from the road, at the sign's left
        self.seen.append(shapely.Polygon([c - v * w * .4, c + v * w * .4, c + f * 45 + v * 6, c + f * 45 + v]))


THINGS = "road paved building thing trunk bush".split()


def spots_of(target, far):
    """The distances to try, the target first."""
    lo, hi = min(NEAREST, far), min(FARTHEST, far)
    s = np.arange(lo, hi + 0.1, 6.0)
    return s[np.argsort(np.abs(s - min(target, hi)), kind="stable")]


def mouth(site, q, w, h):
    """The place of a pointer at the mouth of a ramp: ahead of who comes, on the side the ramp turns to, where the asphalt of road
    and ramp has parted or beyond the ramp; at a roundabout beside the exit, facing the ring."""
    if site.deck(q["ramp"][0]) is None and site.deck(at(q["ramp"], 20.0)[0]) is None:
        return None                                            # over the border: a road the level does not have
    foot, level = FOOT["pointer"], site.heights(q["ramp"])
    if "ring" in q:
        c0, rad, _ = q["ring"]
        out = []
        for s in np.arange(4.0, 26.0, 2.0):
            p, d = at(q["ramp"], s)
            r = np.array([d[1], -d[0]])
            v = (p - c0) / max(np.hypot(*(p - c0)), 1e-9)
            f = np.array([v[1], -v[0]])                        # against the traffic that comes round, anticlockwise
            out.append((s * .5, p, r, f, 1))
        rays = out
    else:
        u, side = q["u"], q["side"]
        n = np.array([u[1], -u[0]]) * side
        J = q["ramp"][0]
        rays = [(abs(s - 14.0) * .4, J + u * s, n, -u, side) for s in np.arange(4.0, 60.0, 3.0)]
    best = None
    for cost, p, r, f, side in sorted(rays, key=lambda v: v[0]):
        if best is not None and cost > best[0]:
            break
        zr = level(float(np.hypot(*(p - q["ramp"][0]))))
        z = site.deck(p, zr)
        if z is None or abs(z - zr) > 3.0:
            z = zr
        t = np.array([-f[1], f[0]])
        for off in np.arange(0.0, 14.0, 0.5):
            c = p + r * off + (t if t @ r > 0 else -t) * w / 2
            if cost + off * .5 > (1e9 if best is None else best[0]):
                break
            if site.fault(c, t, f, w, h, foot, z, False) or site.before(c, t, f, w):
                continue
            # the driver on the road, not in front of the sign, from far and from near; at a roundabout on the ring
            if "ring" in q:
                a0 = math.atan2(*(q["ramp"][0] - c0)[::-1])
                eyes = [c0 + rad * np.array([math.cos(a0 - a), math.sin(a0 - a)]) for a in (1.6, 1.1, .6)]
            else:
                eyes = [p + f * far for far in (40.0, 28.0, 18.0)]
            hid = [site.hidden(c, z + foot + h / 2, (*e, z + 1.3), t, w) for e in eyes]
            if min(hid) >= 4:                                  # nobody would see it
                continue
            k = cost + off * .5 + 8.0 * min(max(hid), 4)
            if best is None or k < best[0]:
                best = k, (c, t, f, z, side)
            break
    return None if best is None else best[1]


def gore(site, f, w, h):
    """The place in a fork of a ramp: the first free ground between its two ways."""
    (a, _, _), (b, _, _) = f["ways"]
    level = site.heights(a)
    for s in np.arange(8.0, min(length(a), length(b), 160.0), 2.5):
        p, d = at(a, s)
        q, e = at(b, s)
        if np.hypot(*(q - p)) < 3.0:
            continue
        v = d + e
        v = v / max(np.hypot(*v), 1e-9)
        z = site.deck(p, level(s))
        c, t = (p + q) / 2, np.array([-v[1], v[0]])
        if z is not None and np.hypot(*(q - p)) < 40.0 and site.fault(c, t, -v, w, h, FOOT["pointer"], z, False) is None:
            return c, t, -v, z
    return None


# ------------------------------------------------------------------ the meshes
class Mesh:
    """Plates and posts of the signs, by tile."""

    def __init__(self, sheet):
        self.sheet, self.tiles = sheet, {}

    def _add(self, c, V, N, U):
        k = (int(math.floor(c[0] / TILE)), int(math.floor(c[1] / TILE)))
        self.tiles.setdefault(k, []).append((np.asarray(V, float), np.asarray(N, float), np.asarray(U, float)))

    def plate(self, key, c, f, z0, w, h, shape=((0, 0), (1, 0), (1, 1), (0, 1))):
        """A plate facing f, its lower edge at z0, cut to `shape`; grey behind."""
        r = np.array([-f[1], f[0]])                            # left to right for who looks at it
        x0, y0, x1, y1 = self.sheet.at[key]
        S = np.asarray(shape, float)
        for off, face in ((0.02, 1), (-0.0, -1)):
            P = np.c_[(c + f * off)[None] + r[None] * ((S[:, :1] - .5) * w), z0 + S[:, 1] * h]
            uv = np.c_[x0 + S[:, 0] * (x1 - x0), y0 + S[:, 1] * (y1 - y0)] if face > 0 else np.tile(self.sheet.grey, (len(S), 1))
            T = [(0, i, i + 1) if face > 0 else (0, i + 1, i) for i in range(1, len(S) - 1)]
            i = np.array(T).ravel()
            self._add(c, P[i], np.tile((*(f * face), 0.0), (len(i), 1)), uv[i])
        # the edge
        P = np.c_[c[None] + r[None] * ((S[:, :1] - .5) * w), z0 + S[:, 1] * h]
        F = np.r_[f * 0.02, 0]
        for a, b in zip(P, np.roll(P, -1, 0)):
            V = np.array([a, b, b + F, a, b + F, a + F])
            self._add(c, V, bng.flat_normals_soup(V), np.tile(self.sheet.grey, (6, 1)))

    def post(self, q, z0, z1, r=0.045):
        import signs_net
        V = signs_net.tube(q, z0, z1, r=r)
        self._add(q, V, bng.flat_normals_soup(V), np.tile(self.sheet.grey, (len(V), 1)))

    def shapes(self, material):
        """{tile: bytes of its .cdae}."""
        import cdae
        out = {}
        for k, parts in sorted(self.tiles.items()):
            V, N, U = (np.concatenate(v) for v in zip(*parts))
            V = V - np.array([(k[0] + .5) * TILE, (k[1] + .5) * TILE, 0.0])
            row = np.round(np.c_[V * 1000, N * 100, U * 8192]).astype(np.int64)
            _, at_, inv = np.unique(row, axis=0, return_index=True, return_inverse=True)
            T = inv.reshape(-1, 3)
            box = np.linalg.norm(V.max(0) - V.min(0)) / 2
            size = max(2, round(box * 1000 / SEEN))
            out[k] = cdae.encode_details([(size, dict(positions=V[at_], normals=N[at_], uvs=U[at_], tris=T, tri_materials=np.zeros(len(T), int)))],
                                         [material], object_name=GROUP, smallest=size)
        return out


def in_core(p):
    if not ZONE:
        return False
    x0, y0, x1, y1 = ZONE["core_local"]
    return x0 <= p[0] < x1 and y0 <= p[1] < y1


def near_core(p, r=450.0):
    x0, y0, x1, y1 = ZONE["core_local"]
    return x0 - r <= p[0] <= x1 + r and y0 - r <= p[1] <= y1 + r


def sizes(img):
    return img.width / PX, img.height / PX


def put_all(net, todo, rows, site, sheet):
    """The signs of the plan on free ground: [("board"|"pointer", [picture], centre, facing, height of the road, w, [h], shape)]."""
    out, by = [], {r["id"]: r for r in rows}

    def tell(ids, what):
        for i in ids:
            by[i]["missing"].append(what)
    for f in todo["forks"]:
        n = length(f["trail"])
        name = [o for _, to, road in f["ways"] for o in to[:1]]
        w0 = f["trail"][::-1]
        if n >= FORK_MIN:
            fields = [{"to": to, "road": road, "turn": t} for (_, to, road), t in zip(f["ways"], (-30.0, 30.0))]
            key = ("fork", json.dumps(fields))
            img = sheet.add(key, lambda: board_image(fields, frame=False))
            w, h = sizes(img)
            p = site.beside(w0, spots_of(60.0, max(n - 12.0, 10.0)), 1, w, h, FOOT["board"])
            if p is None:
                tell([f["id"]], "board before the fork: no room")
            else:
                site.stand(*p[:3], w)
                out.append(("fork", [key], p, w, [h], None))
        keys = [(("p", to[0], road, side), side) for (_, to, road), side in zip(f["ways"], (False, True)) if to]
        ims = [sheet.add(k, lambda k=k: pointer_image(k[1], k[2], k[3])) for k, _ in keys]
        w, h = sizes(ims[0])
        p = gore(site, f, w, h * len(keys) + .05)
        if p is None:
            tell([f["id"]], "pointers in the fork (%s): no room" % ", ".join(name))
        else:
            site.stand(*p[:3], w)
            out.append(("gore", [k for k, _ in keys], p, w, [h] * len(keys), [s for _, s in keys]))
    # the pointers first: they have one place, a board has 200 m of road
    done = []
    for q in todo["pointers"]:
        same = [d for d in done if d[0] == q["id"] and (d[2] is None or float(d[2] @ q["u"]) > .8)]
        if same or not q["field"]["to"]:
            continue
        right = q.get("side", 1) > 0
        keys = [("p", t, q["field"]["road"], right) for t in q["field"]["to"][:2]]
        ims = [sheet.add(k, lambda k=k: pointer_image(k[1], k[2], k[3])) for k in keys]
        w, h = sizes(ims[0])
        p = mouth(site, q, w, h * len(keys) + .04)
        if p is None:
            tell([q["id"]], "pointer: no room")
            continue
        by[q["id"]]["pointer"] += 1
        done.append((q["id"], right, q.get("u")))
        site.stand(*p[:3], w)
        out.append(("pointer", keys, p, w, [h] * len(keys), [right] * len(keys)))
    for o in todo["boards"]:
        k = o["way"]
        v = net.tag(k, "maxspeed")
        fast = v.isdigit() and int(v) > FAST
        main = net.kind[k].startswith(("primary", "trunk")) or bool(re.match(r"\d+$", net.tag(k, "ref")))
        fields = [{"to": f["to"], "road": f["road"], "turn": tilt(f["turn"])} for f in o["fields"][:3]]
        key = ("b", main, json.dumps(fields))
        img = sheet.add(key, lambda: board_image(fields, main))
        w, h = sizes(img)
        far = length(o["path"]) - (12.0 if length(o["path"]) < FARTHEST else 0.0)
        p = site.beside(o["path"], spots_of(TARGET[fast], far), 1, w, h, FOOT["board"]) if far >= NEAREST * .7 else None
        ids = [f["id"] for f in o["fields"]]
        if p is None:
            tell(ids, "board on %s: no room" % (net.tag(k, "name") or net.tag(k, "ref") or net.kind[k]))
            continue
        for i in ids:
            by[i]["boards"] += 1
        site.stand(*p[:3], w)
        out.append(("board", [key], p, w, [h], None))
    return out


def build(signs, sheet, ground):
    """The Mesh of the signs."""
    m = Mesh(sheet)
    for kind, keys, p, w, hs, sides in signs:
        c, t, f, z = p[:4]
        foot = FOOT["pointer" if sides else "board"]
        top = z + foot + sum(hs) + .04 * (len(hs) - 1)
        for s in (-.32, .32):
            q = c + t * w * s - f * 0.06
            m.post(q, min(ground(*q), z) - .4, top - (hs[0] * .1 if sides else .05))
        y = top
        for i, (k, h) in enumerate(zip(keys, hs)):
            y -= h
            if sides:
                m.plate(k, c, f, y, w, h, outline(sides[i], 0.0, w / h))
            else:
                m.plate(k, c, f, y, w, h)
            y -= .04
    return m


def entrance_signs_step(root, report=None):
    import cartelloni as ca
    import level_shapes as ls
    import pura_cantonale as pc
    from io import BytesIO
    t0 = time.time()
    if not ZONE:
        print("entrance_signs: Ticino zones only", flush=True)
        return 0
    net = Net(*load())
    todo, rows = plan(net)
    keep = {r["id"] for r in rows if near_core(r["at"])}
    todo = {k: [o for o in v if o.get("id", (o.get("fields") or [{}])[0].get("id")) in keep] for k, v in todo.items()}
    rows = [r for r in rows if r["id"] in keep]
    lv = f"levels/{LEVEL_NAME}"
    zi = bng.LevelFiles(root)
    gi = f"{lv}/main/MissionGroup/props/{GROUP}/items.level.json"
    files = {n: None for n in zi.namelist() if n.startswith(f"{lv}/{D}/") or n == gi}
    pr = f"{lv}/main/MissionGroup/props/items.level.json"
    if files:                                                  # its own signs are no obstacle
        ls.write_files(zi, files)
        rows_ = [o for o in ls.read_rows(zi, pr) if o.get("name") != GROUP]
        ls.write_files(zi, {pr: ca.lines(rows_)})
        zi = bng.LevelFiles(root)
    rep = {"entrances": len(rows), "board": 0, "pointer": 0, "fork": 0, "gore": 0}
    signs = []
    if rows:
        ground = pc.Ground(root, lv)
        C = [at(P, s)[0] for P in [o["path"] for o in todo["boards"]] + [q["ramp"] for q in todo["pointers"]]
             + [f["trail"] for f in todo["forks"]] + [w[0] for f in todo["forks"] for w in f["ways"]]
             for s in np.arange(0.0, min(length(P), FARTHEST + 60) + 20.0, 25.0)]
        C = [c for c in C if near_core(c, 200.0)]
        site = Site(ca.Around(zi, lv, C, ground), ground)
        sheet = Sheet()
        signs = [s for s in put_all(net, todo, rows, site, sheet) if in_core(s[2][0])]
        used = {k for s in signs for k in s[1]}
        sheet.cells = {k: v for k, v in sheet.cells.items() if k in used}
    if signs:
        page = sheet.image()
        b = BytesIO()
        page.save(b, "PNG")
        files = {f"{lv}/{D}/t_entrance_signs.color.png": b.getvalue()}
        mat = "mp_entrance_signs"
        m = bng.material(mat, color_map=f"/{lv}/{D}/t_entrance_signs.color.png", roughness=0.4, ground_type="METAL")
        files[f"{lv}/{D}/{GROUP}.materials.json"] = json.dumps({mat: m}, indent=1).encode("utf-8")
        objs = []
        for k, data in build(signs, sheet, ground).shapes(mat).items():
            rel = f"{D}/entrance_{k[0]:+03d}_{k[1]:+03d}.cdae"
            files[f"{lv}/{rel}"] = data
            o = bng.tsstatic(f"/{lv}/{rel}", ((k[0] + .5) * TILE, (k[1] + .5) * TILE, 0.0), collision=True)
            o["persistentId"] = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{lv}/{rel}"))
            o["__parent"] = GROUP
            objs.append(o)
        files[gi] = ca.lines(objs)
        files[pr] = ca.lines([o for o in ls.read_rows(zi, pr)] + [{"name": GROUP, "class": "SimGroup", "persistentId": bng.pid(), "__parent": "props"}])
        ls.write_files(zi, files)
        for s in signs:
            rep[s[0]] += 1
        rep["shapes"] = len(objs)
        rep["signs"] = [[s[0], *[round(float(v), 1) for v in s[2][0]], round(float(s[2][3]), 1), *[round(float(v), 3) for v in s[2][2]],
                         [k[1] if k[0] == "p" else json.loads(k[-1]) for k in s[1]]] for s in signs]
    rep["seconds"] = round(time.time() - t0)
    print("entrance signs:", {k: v for k, v in rep.items() if k != "signs"}, flush=True)
    for r in rows:
        r.pop("id")
        print("motorway entrance", json.dumps(r, ensure_ascii=False), flush=True)
    rep["rows"] = rows
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        with open(report, "w", encoding="utf-8") as f:
            json.dump(rep, f, indent=1, ensure_ascii=False)
    return rep


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("root")
    ap.add_argument("--report")
    a = ap.parse_args()
    entrance_signs_step(os.path.abspath(a.root), a.report)
    sys.stdout.flush()
