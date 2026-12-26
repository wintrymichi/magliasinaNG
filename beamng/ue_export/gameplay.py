"""Gameplay data of the level -> gameplay/*.json in Unreal's frame, read by the game at run time (Grand-Theft-Ticino,
Source/Grand_Theft_Ticino/Gameplay).

What BeamNG does with these files, the Unreal project does in its own C++ (traffic, AI drivers, radars, time trials):

| file | from | what |
|---|---|---|
| `road_graph.json` | MissionGroup/AIRoads (DecalRoad) | the AI road network as a graph: junctions and edges with lanes |
| `signals.json` | signals.json of the level | stop and give-way points, each bound to the edge end it guards |
| `radars.json` | radars.json of the level (radars.py) | speed camera sites and the Swiss sanctions table |
| `races.json` | gameplay/missions/<level>/timeTrial | time trials: checkpoints, start positions, medal times |
| `parking.json` | city.sites.json | parking spots (centre, yaw, size, probability) |
| `fuel.json` | facilities.sites.json + facilities.facilities.json | petrol stations (outline, name) |
| `places.json` | SpawnSphere | the villages' spawn points (names on the map, teleports) |
| `railway.json`, `lake.json`, `grotti.json` | locallife.py | the train's line, the boats' courses, the grotti |
| `radar_shutter.wav` | art/sound of the level (made by radars.py, no licence) | the radar's shutter |

Positions are Unreal centimetres (`UE = (x, -y, z) * 100`), directions Unreal unit vectors (`(dx, -dy, dz)`), yaw in
Unreal degrees (0 = +X, 90 = +Y). The game does no conversion of its own.

The graph: road nodes of different AI roads within JOIN m (and JOIN_DZ m in height) of each other are one junction,
as BeamNG's own map.lua welds them (and races.py for its routes). Every road is cut at its nodes that are junctions
(its ends always), so an edge runs from junction to junction with no junction inside. Lanes per edge, in the direction
of the edge's points: `fwd`, `bwd`; `shared` when the road has one lane for both directions (BeamNG's autoLanes under
4.5 m: cars keep right and pass each other).
"""
import json
import math
import os
import shutil

import numpy as np

JOIN, JOIN_DZ = 1.5, 3.0          # m: nodes of two roads this close are one junction (races.py, map.lua)
SIGNAL_REACH = 30.0               # m: a signal binds to an edge end at most this far from it
FORMAT_VERSION = 1


def p_ue(p):
    return [round(float(p[0]) * 100, 1), round(-float(p[1]) * 100, 1), round(float(p[2]) * 100, 1)]


def d_ue(d):
    d = np.asarray(d, float)
    v = np.array([d[0], -d[1], d[2] if len(d) > 2 else 0.0])
    n = np.linalg.norm(v)
    return [round(float(x), 5) for x in (v / n if n > 0 else v)]


def yaw_ue(dx, dy):
    """Unreal yaw (degrees) of the level direction (dx, dy)."""
    return round(math.degrees(math.atan2(-dy, dx)), 3)


def _write(out_dir, name, data, log):
    with open(os.path.join(out_dir, name), "w", encoding="utf-8") as f:
        json.dump(data, f, separators=(",", ":"), ensure_ascii=False)
    log(f"  gameplay/{name}: {os.path.getsize(os.path.join(out_dir, name)) / 1024:.0f} KB")


# ------------------------------------------------------------------ road graph

class _UF:
    def __init__(self, n):
        self.p = np.arange(n)

    def find(self, a):
        while self.p[a] != a:
            self.p[a] = self.p[self.p[a]]
            a = self.p[a]
        return a

    def union(self, a, b):
        a, b = self.find(a), self.find(b)
        if a != b:
            self.p[max(a, b)] = min(a, b)


def lanes_of(r):
    """(fwd, bwd, shared) lanes of an AI road, as BeamNG 0.40 reads its fields (ai_roads.lanes)."""
    one = bool(r.get("oneWay"))
    ll, lr = r.get("lanesLeft"), r.get("lanesRight")
    if ll is None and lr is None:
        return (1, 0, False) if one else (1, 1, True)
    ll, lr = int(ll or 0), int(lr or 0)
    if one:
        return max(1, ll + lr), 0, False
    return max(1, lr), max(1, ll), False


def build_graph(roads):
    """roads: dicts with 'nodes' [[x, y, z, w], ...] in level metres and the DecalRoad fields.
    -> (junctions [n, 3] m, edges [{a, b, pts [k, 4] m, road index}])"""
    from scipy.spatial import cKDTree
    pts, own = [], []
    for i, r in enumerate(roads):
        for j, n in enumerate(r["nodes"]):
            pts.append([n[0], n[1], n[2], n[3] if len(n) > 3 else 0.0])
            own.append((i, j))
    P = np.asarray(pts, float)
    uf = _UF(len(P))
    tree = cKDTree(P[:, :2])
    for a, b in tree.query_pairs(JOIN):
        if own[a][0] == own[b][0] or abs(P[a, 2] - P[b, 2]) > JOIN_DZ:
            continue
        uf.union(a, b)
    root = np.array([uf.find(k) for k in range(len(P))])
    members = {}
    for k, rt in enumerate(root):
        members.setdefault(rt, []).append(k)
    # a node is a junction when its cluster holds nodes of two roads, or it is a road end
    start = 0
    is_j = np.zeros(len(P), bool)
    for i, r in enumerate(roads):
        n = len(r["nodes"])
        is_j[start] = is_j[start + n - 1] = True
        start += n
    for rt, ks in members.items():
        if len({own[k][0] for k in ks}) > 1:
            is_j[ks] = True
    jid = {}
    J = []
    for k in range(len(P)):
        if is_j[k]:
            rt = root[k]
            if rt not in jid:
                ks = [m for m in members[rt] if is_j[m]]
                jid[rt] = len(J)
                J.append(P[ks, :3].mean(0))
    edges = []
    start = 0
    for i, r in enumerate(roads):
        n = len(r["nodes"])
        idx = list(range(start, start + n))
        start += n
        cut = [k for k in idx if is_j[k]]
        for a, b in zip(cut[:-1], cut[1:]):
            seg = P[a:b + 1].copy()
            ja, jb = jid[root[a]], jid[root[b]]
            seg[0, :3], seg[-1, :3] = J[ja], J[jb]          # the edge ends exactly on its junctions
            if len(seg) == 2 and np.linalg.norm(seg[1, :2] - seg[0, :2]) < 0.05:
                continue
            if ja == jb and len(seg) <= 2:
                continue
            edges.append({"a": ja, "b": jb, "pts": seg, "road": i})
    return np.asarray(J), edges


BANNED_DRV = 0.1     # pipeline/ai_roads.BANNED: roads closed to general traffic


def main_piece(J, edges):
    """True for the junctions of the largest connected piece of the welded graph."""
    par = list(range(len(J)))

    def find(x):
        while par[x] != x:
            par[x] = par[par[x]]
            x = par[x]
        return x

    for e in edges:
        par[find(e["a"])] = find(e["b"])
    root = [find(i) for i in range(len(J))]
    size = {}
    for r in root:
        size[r] = size.get(r, 0) + 1
    big = max(size, key=size.get) if size else -1
    return [r == big for r in root]


def private(road, in_main):
    """A private road for the traffic: closed to traffic (drivability of BANNED), or cut off from the network.
    The level's own gatedRoad flag is not enough: ai_roads.gate_cut_off sets it on every piece that is not joined
    to the main one by exact node, and 1,492 of 3,462 roads of v3.2 carry it, the Ponte Tresa bridge and its
    approach included; the welded graph here joins most of them again."""
    closed = bool(road.get("gatedRoad")) and float(road.get("drivability", 1.0)) <= BANNED_DRV + 1e-6
    return closed or not in_main


def export_road_graph(level, out_dir, log=print):
    roads = []
    for o in level.of_class("DecalRoad"):
        nodes = o.get("nodes") or []
        if len(nodes) >= 2:
            roads.append(o)
    J, edges = build_graph(roads)
    main = main_piece(J, edges)
    out_e = []
    for e in edges:
        r = roads[e["road"]]
        f, b, sh = lanes_of(r)
        out_e.append({
            "a": int(e["a"]), "b": int(e["b"]), "name": r.get("name", ""),
            "pts": [p_ue(p) + [round(float(p[3]) * 100, 1)] for p in e["pts"]],
            "speed": round(float(r.get("speedLimit") or 0.0), 3),
            "drv": round(float(r.get("drivability", 1.0)), 3),
            "fwd": f, "bwd": b, "shared": sh,
            "gated": private(r, main[e["a"]]),
        })
    deg = np.zeros(len(J), int)
    for e in edges:
        deg[e["a"]] += 1
        deg[e["b"]] += 1
    data = {"format": FORMAT_VERSION, "units": "cm", "join_m": JOIN,
            "nodes": [p_ue(p) for p in J], "edges": out_e}
    _write(out_dir, "road_graph.json", data, log)
    log(f"road graph: {len(J)} junctions ({int((deg >= 3).sum())} with 3+ roads, {int((deg == 1).sum())} dead ends), "
        f"{len(out_e)} edges, {sum(len(e['pts']) for e in out_e)} points, "
        f"{sum(1 for e in out_e if e['gated'])} private (level: {sum(1 for r in roads if r.get('gatedRoad'))} gatedRoad)")
    return J, edges, roads


# ------------------------------------------------------------------ signals

def export_signals(level, out_dir, graph, log=print):
    """Each stop / give-way point of signals.json bound to the edge end where a car stops for it: the edge whose
    end (a junction) lies ahead of the point along its direction, within SIGNAL_REACH, and that runs along it."""
    f = os.path.join(level.dir, "signals.json")
    if not os.path.exists(f):
        log("signals: none in the level")
        return
    sig = json.load(open(f, encoding="utf-8"))
    ctl = {c["id"]: c for c in sig.get("controllers", [])}
    J, edges, _ = graph
    out, missed = [], 0
    for s in sig.get("instances", []):
        p = np.asarray(s["pos"], float)
        d = np.asarray(s.get("dir", [1, 0, 0]), float)[:2]
        d = d / (np.linalg.norm(d) or 1)
        c = ctl.get(s.get("controllerId"), {})
        kind = {"signStop": "stop", "signYield": "give_way"}.get(c.get("type"), c.get("type") or c.get("name", "?"))
        best = None
        for k, e in enumerate(edges):
            P = e["pts"]
            for end, (q, nxt) in enumerate(((P[-1], P[-2]), (P[0], P[1]))):
                # end 0: arriving at b along the points (forward), end 1: arriving at a (backward)
                v = q[:2] - p[:2]
                dist = float(np.linalg.norm(v))
                if dist > SIGNAL_REACH or abs(q[2] - p[2]) > 4:
                    continue
                t = q[:2] - nxt[:2]
                t = t / (np.linalg.norm(t) or 1)
                if t @ d < 0.5:
                    continue
                if dist > 2 and (v / dist) @ d < -0.2:          # the junction is behind the sign
                    continue
                score = dist - 5 * (t @ d)
                if best is None or score < best[0]:
                    best = (score, k, end)
        if best is None:
            missed += 1
            continue
        _, k, end = best
        e = edges[k]
        out.append({"id": s.get("id"), "type": kind, "pos": p_ue(p), "dir": d_ue(np.r_[d, 0]),
                    "edge": k, "forward": end == 0, "node": int(e["b"] if end == 0 else e["a"])})
    _write(out_dir, "signals.json", {"format": FORMAT_VERSION, "signals": out}, log)
    log(f"signals: {len(out)} bound to an edge end, {missed} with no road end near")


# ------------------------------------------------------------------ radars

def export_radars(level, out_dir, log=print):
    f = os.path.join(level.dir, "radars.json")
    if not os.path.exists(f):
        log("radars: none in the level")
        return
    r = json.load(open(f, encoding="utf-8"))
    sites = []
    for s in r["sites"]:
        dvec = np.r_[s["dir"], 0.0]
        sites.append({
            "id": s["id"], "village": s.get("village", s["id"]), "limit": s["limit"], "zone": s["zone"],
            "road": s.get("road"),
            "box": p_ue(s["box"]), "facing": d_ue(np.r_[s["facing"], 0.0]),
            "box_yaw": yaw_ue(*s["facing"]),
            "dir": d_ue(dvec), "gate": p_ue(s["gate"]), "axis": p_ue(s["axis"]),
            # lateral range of the lane measured, right of the axis (the right vector keeps its sign in UE)
            "lane_cm": [round(s["lane"][0] * 100, 1), round(s["lane"][1] * 100, 1)],
            "half_width_cm": round(s.get("half_width", 3.5) * 100, 1),
            "flash": p_ue(s.get("flash", s["box"])),
        })
    data = {"format": FORMAT_VERSION, "gate_back_cm": r.get("gate_back_m", 12.0) * 100, "sites": sites,
            "law": r["law"]}
    _write(out_dir, "radars.json", data, log)
    snd = r.get("sound")
    if snd:
        src = level.game_path(snd)
        if src and os.path.exists(src):
            shutil.copyfile(src, os.path.join(out_dir, "radar_shutter.wav"))
    log(f"radars: {len(sites)} sites")


# ------------------------------------------------------------------ races

def _start_dir(q):
    """Direction of a start position written by races.yaw_quat (the game turns +Y by the inverse rotation)."""
    a = 2 * math.atan2(q[2], q[3])
    return math.sin(a), math.cos(a)


def export_races(level, out_dir, log=print):
    root = os.path.normpath(os.path.join(level.dir, "..", "..", "gameplay", "missions", os.path.basename(level.dir),
                                         "timeTrial"))
    if not os.path.isdir(root):
        log(f"races: no missions in {root}")
        return
    races = []
    for rid in sorted(os.listdir(root)):
        rf, inf = os.path.join(root, rid, "race.race.json"), os.path.join(root, rid, "info.json")
        if not (os.path.exists(rf) and os.path.exists(inf)):
            continue
        race = json.load(open(rf, encoding="utf-8"))
        info = json.load(open(inf, encoding="utf-8"))
        nodes = {n["oldId"]: n for n in race["pathnodes"]}
        nxt = {s["from"]: s["to"] for s in race.get("segments", [])}
        order, k = [], race["startNode"]
        while k is not None and k not in order:
            order.append(k)
            k = nxt.get(k)
        cps = [{"name": nodes[k]["name"], "pos": p_ue(nodes[k]["pos"]), "normal": d_ue(nodes[k]["normal"]),
                "radius_cm": round(nodes[k]["radius"] * 100, 1)} for k in order]
        sp = {s["oldId"]: s for s in race.get("startPositions", [])}

        def start(oid):
            s = sp.get(oid)
            if not s:
                return None
            dx, dy = _start_dir(s["rot"])
            return {"pos": p_ue(s["pos"]), "yaw": yaw_ue(dx, dy)}

        md = info.get("missionTypeData", {})
        races.append({
            "id": rid, "name": info.get("name", race.get("name", rid)), "description": info.get("description", ""),
            "difficulty": race.get("difficulty", 0), "reversible": bool(race.get("classification", {}).get("reversible")),
            "checkpoints": cps, "start": start(race.get("defaultStartPosition")),
            "reverse_start": start(race.get("reverseStartPosition")),
            "medals_s": {"gold": md.get("goldTime"), "silver": md.get("silverTime"), "bronze": md.get("bronzeTime")},
            "trigger_radius_cm": round(info.get("startTrigger", {}).get("radius", 4.0) * 100, 1),
        })
    _write(out_dir, "races.json", {"format": FORMAT_VERSION, "races": races}, log)
    log(f"races: {len(races)} time trials")


# ------------------------------------------------------------------ parking, fuel, places

def export_parking(level, out_dir, log=print):
    f = os.path.join(level.dir, "city.sites.json")
    if not os.path.exists(f):
        log("parking: no city.sites.json")
        return
    spots = []
    for s in json.load(open(f, encoding="utf-8")).get("parkingSpots", []):
        q = s.get("rot", [0, 0, 0, 1])
        th = 2 * math.atan2(q[2], q[3])               # parking.quat_z: local +y turned by th about z
        dx, dy = -math.sin(th), math.cos(th)
        scl = s.get("scl", [2.5, 5.0, 3.0])
        prob = (s.get("customFields", {}).get("values", {}) or {}).get("probability", 1.0)
        spots.append(p_ue(s["pos"]) + [yaw_ue(dx, dy), round(scl[0] * 100), round(scl[1] * 100), prob])
    _write(out_dir, "parking.json", {"format": FORMAT_VERSION,
                                     "fields": ["x", "y", "z", "yaw", "width_cm", "length_cm", "probability"],
                                     "spots": spots}, log)
    log(f"parking: {len(spots)} spots")


def export_fuel(level, out_dir, log=print):
    f = os.path.join(level.dir, "facilities.sites.json")
    g = os.path.join(level.dir, "facilities", "facilities.facilities.json")
    if not os.path.exists(f):
        log("fuel: no facilities.sites.json")
        return
    zones = {z["name"]: z for z in json.load(open(f, encoding="utf-8")).get("zones", [])}
    names = {}
    if os.path.exists(g):
        for st in json.load(open(g, encoding="utf-8")).get("gasStations", []):
            for pump in st.get("pumps", []):
                for zn in zones:
                    if pump and pump[0].startswith(zn + "_"):
                        names[zn] = st["name"]
    out = []
    for zn, z in zones.items():
        V = np.asarray(z["vertices"], float)
        out.append({"id": zn, "name": names.get(zn, zn), "centre": p_ue(V.mean(0)), "outline": [p_ue(v) for v in V]})
    _write(out_dir, "fuel.json", {"format": FORMAT_VERSION, "stations": out}, log)
    log(f"fuel: {len(out)} stations")


def export_places(level, out_dir, log=print):
    out = []
    for o in level.of_class("SpawnSphere"):
        p = o.get("position")
        if not p:
            continue
        R = np.asarray(o.get("rotationMatrix", [1, 0, 0, 0, 1, 0, 0, 0, 1]), float).reshape(3, 3).T
        fwd = R @ np.array([0.0, 1.0, 0.0])            # a BeamNG vehicle spawns facing the object's +y
        name = o.get("name", "")
        out.append({"id": name, "name": name.removeprefix("spawn_").replace("_", " ").title(), "pos": p_ue(p),
                    "yaw": yaw_ue(fwd[0], fwd[1])})
    _write(out_dir, "places.json", {"format": FORMAT_VERSION, "places": out}, log)
    log(f"places: {len(out)}")


def export_gameplay(level, out_dir, log=print):
    d = os.path.join(out_dir, "gameplay")
    os.makedirs(d, exist_ok=True)
    graph = export_road_graph(level, d, log=log)
    export_signals(level, d, graph, log=log)
    export_radars(level, d, log=log)
    export_races(level, d, log=log)
    export_parking(level, d, log=log)
    export_fuel(level, d, log=log)
    export_places(level, d, log=log)
    from .locallife import export_locallife             # railway, lake, grotti (late: it uses this module)
    export_locallife(level, d, log=log)
