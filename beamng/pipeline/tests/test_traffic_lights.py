"""traffic_lights: the lights of a small level (a crossroads with a splitter, a T, a signalled crossing, a level crossing) and
what must hold for every one on any level: check(). With TRAFFIC_LIGHTS_LEVEL=<levels/<name> folder> check() also runs on
that level, with BEAMNG_TRAFFIC_SIGNALS_LUA=<the game's core/trafficSignals.lua> the game's own system runs the lights."""
import collections
import json
import os

import numpy as np
import pytest

import bng
import traffic_lights as tl
from config import LEVEL_NAME, local_to_lv95
from road_mesh import TriSurface

HERE = os.path.dirname(os.path.abspath(__file__))
GAME = os.environ.get("BEAMNG_TRAFFIC_SIGNALS_LUA", "")


def road(name, nodes, w=7.0, **kw):
    return {"class": "DecalRoad", "name": name, "drivability": kw.pop("drivability", 0.8), "autoJunction": False,
            "nodes": [[float(x), float(y), 10.0, w] for x, y in nodes], **kw}


def way(i, nodes, xy, **tags):
    import shapely
    xy = np.array(xy, float)
    return {"id": i, "nodes": nodes, "xy": xy, "line": shapely.LineString(xy), "tags": tags}


def node(i, x, y, **tags):
    return {"id": i, "x": x, "y": y, "tags": {k.replace("__", ":"): v for k, v in tags.items()}}


# a crossroads at (0, 0); 200 m east a T (a street going south) on whose side street OSM has no signal; 300 m north a
# crossing with a button; 300 m south a level crossing and a private drive next to nothing
ROADS = [road("w", [(-150, 0), (-20, 0), (0, 0)], drivability=1.0), road("e", [(0, 0), (100, 0), (200, 0)], drivability=1.0),
         road("n", [(0, 0), (0, 40), (0, 300), (0, 400)]), road("s", [(0, 0), (0, -100), (0, -400)]),
         road("t", [(200, 0), (200, -60)], w=5.0, drivability=0.5), road("e2", [(200, 0), (330, 0)], drivability=1.0),
         road("drive", [(-60, 0), (-60, 30)], w=3.0, gatedRoad=True)]
WAYS = [way(1, [10, 11, 12, 13, 14], [(-150, 0), (-14, 0), (0, 0), (14, 0), (185, 0)], highway="primary"),
        way(2, [20, 21, 12, 22, 23, 24], [(0, -300), (0, -14), (0, 0), (0, 14), (0, 300), (0, 400)], highway="tertiary"),
        way(3, [14, 30, 31, 32], [(185, 0), (200, 0), (215, 0), (330, 0)], highway="primary"),
        way(4, [30, 33], [(200, 0), (200, -60)], highway="residential")]
SIG = dict(highway="traffic_signals")
NODES = [node(11, -14, 0, **SIG), node(13, 14, 0, **SIG, traffic_signals__direction="backward"),
         node(21, 0, -14, **SIG), node(22, 0, 14, **SIG),
         node(14, 185, 0, **SIG, traffic_signals__direction="forward"),
         node(31, 215, 0, **SIG, traffic_signals__direction="backward"),
         node(23, 0, 300, highway="crossing", crossing="traffic_signals", button_operated="yes"),
         node(20, 0, -300, **SIG, traffic_signals="level_crossing")]


def level(tmp_path, old_lights=False):
    """The level on disk: flat ground at 10 m, carriageways as wide as the AI roads, a house at the north-east corner."""
    lv = tmp_path / "levels" / LEVEL_NAME

    def rows(path, objs):
        f = lv / "main" / "MissionGroup" / path / "items.level.json"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("".join(json.dumps(o) + "\n" for o in objs))
    rows("AIRoads", ROADS)
    n, sq = 256, 4.0
    os.makedirs(lv / "art" / "shapes" / "roads")
    os.makedirs(lv / "art" / "shapes" / "buildings")
    bng.write_ter(str(lv / "theTerrain.ter"), np.full((n, n), 10.0), 0.0, 100.0, np.zeros((n, n), np.uint8), ["grass"])
    (lv / "theTerrain.terrain.json").write_text(json.dumps({"materials": ["grass"]}))
    rows("level_objects/terrain", [{"class": "TerrainBlock", "position": [-512, -512, 0], "maxHeight": 100, "squareSize": sq}])

    def quad(mb, mat, a, b, c, d):
        V = np.array([a, b, c, a, c, d], float)
        mb.add(mat, V, uvs=V[:, :2], normals=np.repeat([np.cross(V[1] - V[0], V[2] - V[0]) / 1.0], 6, 0))
    mb = bng.MeshBuilder()
    for o in ROADS:
        P = np.array(o["nodes"])
        for a, b in zip(P[:-1], P[1:]):
            u = (b - a)[:2] / np.hypot(*(b - a)[:2])
            m = np.array([-u[1], u[0]]) * a[3] / 2
            c = [np.r_[p, 10.02] for p in (a[:2] - m, b[:2] - m, b[:2] + m, a[:2] + m)]
            quad(mb, "mp_road_asphalt", *c)
    mb.write_dae(str(lv / "art" / "shapes" / "roads" / "road.dae"), name="road", origin=(0, 0, 0))
    house = bng.MeshBuilder()
    for a, b in (((-20, -20), (-4.6, -20)), ((-4.6, -20), (-4.6, -4.6)), ((-4.6, -4.6), (-20, -4.6)), ((-20, -4.6), (-20, -20))):
        quad(house, "wall", (*a, 10), (*b, 10), (*b, 16), (*a, 16))
    house.write_dae(str(lv / "art" / "shapes" / "buildings" / "house.dae"), name="house", origin=(0, 0, 0))
    base = f"/levels/{LEVEL_NAME}/art/shapes"
    rows("roads/surfaces", [bng.tsstatic(f"{base}/roads/road.dae")])
    rows("roads/markings", [{"class": "TSStatic", "shapeName": "/x/old_head.dae", "position": [3, 3, 10],
                             "signalInstance": "trafficLight_1", "__parent": "markings"}] if old_lights else [])
    rows("buildings", [bng.tsstatic(f"{base}/buildings/house.dae")])
    rows("props", [])
    sig = {"instances": [{"id": 3, "name": "stop 1", "controllerId": 1, "sequenceId": 0, "pos": [1.7, -9, 10], "dir": [0, 1, 0]},
                         {"id": 4, "name": "stop 2", "controllerId": 1, "sequenceId": 0, "pos": [100, -9, 10], "dir": [0, 1, 0]}],
           "controllers": [{"id": 1, "name": "stop", "type": "signStop", "isSimple": True, "states": [{"state": "basicStop"}]}],
           "sequences": {}}
    if old_lights:                                        # as the markings of 2026-11 wrote them, the sequence's id twice
        sig["controllers"].append({"id": 5, "name": "l", "type": "lightsBasic", "states": [{"state": "greenTrafficLight", "duration": 9}]})
        sig["instances"].append({"id": 6, "name": "trafficLight_1", "controllerId": 5, "sequenceId": 1, "pos": [1.7, -8, 10], "dir": [0, 1, 0]})
        sig["sequences"] = [{"id": 1, "name": "l", "phases": [{"controllerIds": [5]}]}]
    (lv / "signals.json").write_text(json.dumps(sig))
    return lv


def rows_of(lv, sub="main"):
    out = []
    for d, _, files in os.walk(os.path.join(lv, *sub.split("/"))):
        for f in files:
            if f == "items.level.json":
                out += [json.loads(x) for x in open(os.path.join(d, f), encoding="utf-8") if x.strip()]
    return out


def check(lv, carriage=None, max_line=20.0):
    """What must hold for every light of a level; its numbers."""
    sig = json.load(open(os.path.join(lv, "signals.json")))
    ids = [e["id"] for k in ("instances", "controllers", "sequences") for e in sig[k]]
    assert len(ids) == len(set(ids)), "an id used twice: the game drops the second element"
    names = [i["name"] for i in sig["instances"]]
    assert len(names) == len(set(names))
    ctrl, seq = {c["id"]: c for c in sig["controllers"]}, {q["id"]: q for q in sig["sequences"]}
    phase = {c: n for q in seq.values() for n, p in enumerate(q["phases"]) for c in p["controllerIds"]}
    g = tl.Graph([o for o in rows_of(lv, "main/MissionGroup/AIRoads") if o.get("nodes")])
    through = tl.Graph([{**o, "gatedRoad": False, "drivability": 1.0} for o in rows_of(lv, "main/MissionGroup/AIRoads") if o.get("nodes")])   # a gated stub too
    lamps = {i["name"]: i for i in sig["instances"] if i["sequenceId"]}
    heads = collections.defaultdict(list)
    for o in rows_of(lv):
        if o.get("signalInstance"):
            heads[o["signalInstance"]].append(o)
    assert set(heads) <= set(lamps), "a head of no instance never lights"
    worst = {"dot": 1.0, "line": 0.0, "off": 9e9, "in_a_lane": 0}
    for name, i in lamps.items():
        assert i["controllerId"] in phase and i["controllerId"] in ctrl
        st = ctrl[i["controllerId"]]["states"]
        assert [s["state"] for s in st][-2:] == ["yellowTrafficLight", "redTrafficLight"]
        assert ctrl[i["controllerId"]]["defaultIndex"] == len(st)
        d = np.array(i["dir"][:2])
        e, dist = g.closest(np.array(i["pos"]))
        n1, n2 = g.bound(i["pos"], d)
        assert dist < 6.0 and float(g.dir(n1, n2) @ d) > 0.9 and g.way(e, n1), f"{name} hangs on another road"
        back = tl.Path(g, *tl.walk(through, e, n1, n2, 40.0, forward=False)[:2])   # the 12 m a driver comes from
        t = float(np.clip((np.array(i["pos"][:2]) - g.P[n1, :2]) @ g.dir(n1, n2), 0, 1e9))
        s = float(back.s[-2] + t)
        come = tl.unit(back.at(s)[0][:2] - back.at(max(s - 12.0, 0))[0][:2]) if s > 3 else d
        for o in heads[name]:
            x = np.array(o["rotationMatrix"][:2])         # the head's local x, to the right of the driver
            face = np.array([x[1], -x[0]])                # local -y: where the lamps look
            p = np.array(o["position"])
            v = p[:2] - i["pos"][:2]
            worst["dot"] = min(worst["dot"], float(-face @ come))
            worst["line"] = max(worst["line"], abs(float(v @ d)) if o is heads[name][0] else 0.0)
            near = g.nearest(p[0], p[1], 15.0)
            if near:
                off = min(q[0] - float(g.hw[g.E[q[1]]].mean()) for q in near if abs(g.P[g.E[q[1], 0], 2] - p[2]) < 4) \
                    if any(abs(g.P[g.E[q[1], 0], 2] - p[2]) < 4 for q in near) else 9.0
                worst["off"], worst["in_a_lane"] = min(worst["off"], off), worst["in_a_lane"] + (off < 0)
            if carriage is not None:
                h = carriage.height([p[0]], [p[1]], "near", [p[2]])[0]
                assert not np.isfinite(h) or abs(h - p[2]) > 2, f"{name}: a pole on the carriageway"
    assert worst["dot"] > 0.8 and worst["line"] <= max_line
    return {"lamps": len(lamps), "heads": sum(map(len, heads.values())), "dark": sorted(set(lamps) - set(heads)), **worst}


@pytest.fixture
def lit(tmp_path):
    lv = level(tmp_path, old_lights=True)
    rep = tl.traffic_lights_step(str(tmp_path), osm_data=(WAYS, NODES))
    return tmp_path, lv, rep


def test_every_light_holds(lit):
    _, lv, rep = lit
    S = TriSurface(np.concatenate([t for t in __import__("markings_net").shape_tris(
        bng.LevelFiles(str(lit[0])), f"levels/{LEVEL_NAME}", rows_of(lv, "main/MissionGroup/roads/surfaces")).values()]))
    r = check(lv, S)
    assert r["dot"] > 0.99 and r["off"] > 0.4 and not r["dark"]
    assert rep["not_bound"] == 0 and rep["no_place_for_a_head"] == [] and rep["new_stop_lines"] == rep["approaches"] == 9


def test_junctions_and_phases(lit):
    _, lv, rep = lit
    assert rep["junctions"] == {"junction": 2, "crossing": 1}
    J = {len(j["approaches"]): j for j in rep["list"]}
    cross, tee, ped = J[4], J[3], J[2]
    assert [len(p["approaches"]) for p in cross["phases"]] == [2, 2] and [len(p["approaches"]) for p in tee["phases"]] == [2, 1]
    # the arms of one phase look at each other
    for j in (cross, tee):
        d = {a["name"]: np.array(a["dir"]) for a in j["approaches"]}
        a, b = j["phases"][0]["approaches"]
        assert float(d[a] @ d[b]) < -0.9
    assert [a["how"] for a in tee["approaches"]].count("inferred") == 1       # the side street OSM forgot
    assert ped["kind"] == "crossing" and abs(ped["at"][1] - 300) < 1
    for a in ped["approaches"]:                                                # 3.5 m before the crossing, each side
        assert abs(abs(a["pos"][1] - 300) - 3.5) < 0.6 and (300 - a["pos"][1]) * a["dir"][1] > 0
    assert not any(20 in a["osm"] for j in rep["list"] for a in j["approaches"])   # the level crossing


def test_old_lights_and_signs_go(lit):
    root, lv, rep = lit
    sig = json.load(open(lv / "signals.json"))
    names = {i["name"] for i in sig["instances"]}
    assert "trafficLight_1" not in names and "stop 1" not in names and "stop 2" in names
    assert not any("old_head" in o.get("shapeName", "") for o in rows_of(lv))
    assert (rep["old_lights_removed"], rep["old_heads_removed"], rep["signs_replaced"]) == (1, 1, 1)


def test_twice_is_once(lit):
    root, lv, _ = lit

    def state():
        return (json.load(open(lv / "signals.json")), sorted(
            (json.dumps({k: v for k, v in o.items() if k != "persistentId"}, sort_keys=True)) for o in rows_of(lv)))
    a = state()
    tl.traffic_lights_step(str(root), osm_data=(WAYS, NODES))
    assert state() == a


def test_no_osm_signals_no_lights(tmp_path):
    lv = level(tmp_path, old_lights=True)
    tl.traffic_lights_step(str(tmp_path), osm_data=(WAYS, []))
    sig = json.load(open(lv / "signals.json"))
    assert [i["name"] for i in sig["instances"]] == ["stop 1", "stop 2"] and not sig["sequences"]
    assert not any(o.get("signalInstance") for o in rows_of(lv))


def added(tmp_path, monkeypatch, dx=0.0):
    """semafori_aggiunti.json with the T at (200, 0), whose side street is left out, moved dx m east."""
    def at(x, y):
        return list(local_to_lv95(x + dx, y))
    f = tmp_path / "semafori_aggiunti.json"
    f.write_text(json.dumps({"junctions": [{"name": "T", "at": at(200, 0), "source": ["x"], "approaches": [
        {"at": at(186, 0), "heading": 90}, {"at": at(214, 0), "heading": 270}]}]}))
    monkeypatch.setattr(tl, "ADDED", str(f))


def lit_with(tmp_path, nodes):
    lv = level(tmp_path)
    return lv, tl.traffic_lights_step(str(tmp_path), osm_data=(WAYS, nodes))


def test_added_junction(tmp_path, monkeypatch):
    added(tmp_path, monkeypatch)
    lv, rep = lit_with(tmp_path, [])
    check(lv)
    assert rep["added"] == {"T": {"approaches": 2}} and rep["osm_signals"] == 0 and not rep.get("inferred")
    (j,) = rep["list"]
    assert j["kind"] == "junction" and sorted(a["osm"][0] for a in j["approaches"]) == [-102, -101]
    east = next(a for a in j["approaches"] if a["osm"] == [-101])      # heading 90: travels east, waits west of the T
    assert east["dir"][0] > 0.99 and east["pos"][0] < 200


def test_added_junction_osm_has_by_now(tmp_path, monkeypatch):
    added(tmp_path, monkeypatch)
    _, rep = lit_with(tmp_path, NODES)
    assert rep["added"] == {"T": {"osm_has_it": [14, 31]}}
    assert rep["approaches"] == 9 and all(i > 0 for j in rep["list"] for a in j["approaches"] for i in a["osm"])


def test_added_junction_of_another_map(tmp_path, monkeypatch):
    added(tmp_path, monkeypatch, dx=5000.0)
    _, rep = lit_with(tmp_path, NODES)
    assert "added" not in rep and rep["approaches"] == 9


def test_added_file():
    """Every entry of the file in the repository: sources, and its approaches round the junction, looking at it."""
    with open(tl.ADDED, encoding="utf-8") as f:
        J = json.load(f)["junctions"]
    assert len({j["name"] for j in J}) == len(J)
    for j in J:
        assert j["source"] and all(u.startswith("https://") for u in j["source"]) and len(j["approaches"]) >= 2
        for a in j["approaches"]:
            v = np.subtract(j["at"], a["at"])
            h = np.radians(a["heading"])
            assert 3 < np.hypot(*v) < 40 and float(tl.unit(v) @ [np.sin(h), np.cos(h)]) > 0.6, (j["name"], a["road"])


def test_split_round_an_island_is_no_junction():
    g = tl.Graph([road("a", [(0, 0), (50, 0)]), road("in", [(50, 0), (60, 2), (80, 2)], oneWay=True),
                  road("out", [(80, -2), (60, -2), (50, 0)], oneWay=True), road("b", [(100, 0), (50.0, 30)])])
    v = next(int(i) for i in g.adj if np.allclose(g.P[i, :2], (50, 0)))
    assert not g.is_junction(v)


def test_junction_in_short_pieces():
    """Cappella Agnuzzo: two islands split the main road 3 and 5 m from the junction, one node of OpenStreetMap stands on it.
    Every arm used to be too short for a light, so the junction had none."""
    one = dict(oneWay=True, drivability=1.0)
    roads = [road("w", [(-120, 0), (-45, 0)], w=11, drivability=1.0), road("w0", [(-3, 0), (0, 0)], w=10, drivability=1.0),
             road("w_in", [(-45, 0), (-43, -3), (-8, -4), (-3, 0)], **one), road("w_out", [(-3, 0), (-5, 5), (-38, 6), (-45, 0)], **one),
             road("e", [(50, 0), (120, 0)], w=11, drivability=1.0), road("e0", [(0, 0), (5, 0)], w=10, drivability=1.0),
             road("e_in", [(50, 0), (45, 4), (9, 5), (5, 0)], **one), road("e_out", [(5, 0), (8, -5), (45, -4), (50, 0)], **one),
             road("side", [(0, 0), (1, 7), (6, 30), (8, 120)], w=6.5, gatedRoad=True)]
    ways = [way(1, [1, 2, 3], [(-120, 0), (0, 0), (120, 0)], highway="secondary"),
            way(2, [2, 4, 5], [(0, 0), (0, 7), (-3, 120)], highway="tertiary")]
    rep = {}
    _, js = tl.plan(roads, ways, [node(2, 0, 0, **SIG)], rep)
    assert [len(j["approaches"]) for j in js] == [3] and rep["approach_too_short"] == 0
    assert len(js[0]["phases"]) == 2
    # the stop bar of the aerial photo says where the cars stop
    _, js = tl.plan(roads, ways, [node(2, 0, 0, **SIG)], rep, [(np.array([20.0, 5.0]), np.array([0.0, 1.0]))])
    assert rep["bars_of_the_photo"] == 1
    assert min(abs(ap["pos"][0] - 20.8) for ap in js[0]["approaches"]) < 1.1


@pytest.mark.skipif(not os.environ.get("TRAFFIC_LIGHTS_LEVEL"), reason="needs TRAFFIC_LIGHTS_LEVEL")
def test_level():
    print(check(os.environ["TRAFFIC_LIGHTS_LEVEL"]))


@pytest.mark.skipif(not os.path.exists(GAME), reason="needs BEAMNG_TRAFFIC_SIGNALS_LUA (the game's core/trafficSignals.lua)")
def test_the_game_runs_them(lit):
    """The game's own Lua on the level's files: every light goes red+yellow, green, yellow, red, never two phases of a
    junction green (or yellow) together, no error logged."""
    pytest.importorskip("lupa")
    from lupa import luajit21
    _, lv, _ = lit
    rt = luajit21.LuaRuntime()

    def lua(o):
        if isinstance(o, dict):
            return rt.table_from({k: lua(v) for k, v in o.items()})
        return rt.table_from([lua(v) for v in o]) if isinstance(o, (list, tuple)) else o
    S = rt.execute(open(os.path.join(HERE, "signals_game.lua")).read())
    g = tl.Graph(ROADS)
    S.map(lua({f"n{i}": [*map(float, p), float(w)] for i, (p, w) in enumerate(zip(g.P, g.hw))}),
          lua([[f"n{a}", f"n{b}", False] for a, b in g.E]))
    sig = json.load(open(lv / "signals.json"))
    S.data = lua(sig)
    inst = {i["name"]: i for i in sig["instances"] if i["sequenceId"]}
    H = {n: S.head(n) for n in inst}
    G = rt.execute(open(GAME).read())
    G.loadSignals(None, False)
    G.onNavgraphReloaded()
    seen = collections.defaultdict(set)
    for _ in range(3000):
        G.onUpdate(0.1, 0.1)
        go = collections.defaultdict(set)
        for n, h in H.items():
            s = h["show"](h)
            seen[n].add(s)
            if s in ("--G", "-Y-"):
                go[inst[n]["sequenceId"]].add(inst[n]["controllerId"])
        assert all(len(v) == 1 for v in go.values())
    assert list(S.errors.values()) == []
    assert all(v == {"R--", "RY-", "--G", "-Y-"} for v in seen.values()) and len(seen) == 9


def test_signals_of_ticino_kept_in_dati():
    """What a swap on a finished zone reads: every signal with its roads, and the roads round the lights added by hand."""
    ways, nodes = tl.osm_of_ticino()
    got, skipped = tl.osm_signals(ways, nodes)
    assert len(nodes) > 500 and len(got) > 400 and skipped.get("no road", 0) < 10
    import shapely
    tree = shapely.STRtree([w["line"] for w in ways])
    for q in tl.added_signals([], (-1e9, -1e9), (1e9, 1e9), {}):
        assert len(tree.query(shapely.Point(q["x"], q["y"]), predicate="dwithin", distance=60.0)), q["id"]


def test_a_drivers_way_after_a_turn():
    """The head looks along the arm, not back into the road the drivers turned out of."""
    roads = [road("across", [(-60, 0), (0, 0), (60, 0)]), road("arm", [(0, 0), (0, 5), (0, 30)])]
    g = tl.Graph(roads)
    a, b, c = (int(np.argmin(np.hypot(*(g.P[:, :2] - q).T))) for q in ((0, 0), (0, 5), (-60, 0)))
    e = next(k for k, (p, q) in enumerate(g.E) if {int(p), int(q)} == {a, b})
    first = next(k for k, (p, q) in enumerate(g.E) if {int(p), int(q)} == {a, c})
    ap = {"path": tl.Path(g, [c, a, b], [first, e]), "s": 64.0}
    assert tl.bind(g, ap) and ap["look"][1] > 0.99


def test_on_a_finished_zone(tmp_path, monkeypatch):
    """swap_buildings runs the step: twice is once, and a light outside the data kept in dati keeps the zone as it is."""
    import finish_guard
    import pensilina
    import swap_buildings as sb
    lv = level(tmp_path)
    monkeypatch.setattr(sb, "ZONE", "ti_x")
    monkeypatch.setattr(tl, "osm_of_ticino", lambda: (WAYS, NODES))
    monkeypatch.setattr(pensilina, "lights_step", lambda root: 0)
    sb.traffic_lights(str(tmp_path))
    first = rows_of(lv), (lv / "signals.json").read_text()
    assert check(lv)["lamps"] == 9 and "traffic_lights" in json.dumps(finish_guard.load(str(lv)))
    sb.traffic_lights(str(tmp_path))
    now = rows_of(lv), (lv / "signals.json").read_text()
    bare = lambda rows: sorted(json.dumps({k: v for k, v in o.items() if k != "persistentId" or "signalInstance" in o}, sort_keys=True) for o in rows)
    assert now[1] == first[1] and bare(now[0]) == bare(first[0])
    monkeypatch.setattr(tl, "osm_of_ticino", lambda: (WAYS, NODES[:2]))
    sb.traffic_lights(str(tmp_path))
    assert (lv / "signals.json").read_text() == first[1]


def test_a_pole_stands_on_the_island_not_under_it(tmp_path):
    """The asphalt and the ground go on under an island: the foot is on the topmost of them."""
    lv = level(tmp_path)
    mb = bng.MeshBuilder()
    V = np.array([(20, -1, 10.17), (30, -1, 10.17), (30, 1, 10.17), (20, -1, 10.17), (30, 1, 10.17), (20, 1, 10.17)], float)
    mb.add("mp_island_top", V, uvs=V[:, :2], normals=np.repeat([[0, 0, 1.0]], 6, 0))
    mb.write_dae(str(lv / "art" / "shapes" / "roads" / "island.dae"), name="island", origin=(0, 0, 0))
    f = lv / "main" / "MissionGroup" / "roads" / "islands" / "items.level.json"
    f.parent.mkdir(parents=True)
    f.write_text(json.dumps(bng.tsstatic(f"/levels/{LEVEL_NAME}/art/shapes/roads/island.dae")) + "\n")
    pl = tl.Place(bng.LevelFiles(str(tmp_path)), f"levels/{LEVEL_NAME}", np.array([[25.0, 0.0, 10.0]]))
    for z in (9.0, 10.0, 11.3):                            # the height of the stop point, some metres away
        assert abs(pl.height(25, 0, z) - 10.17) < 1e-6 and abs(pl.height(15, 0, z) - 10.02) < 1e-6
    assert abs(pl.height(25, 60, 10.0) - 10.0) < 0.01


def test_a_pavement_made_by_hand_and_a_long_wall_are_seen(tmp_path):
    lv = level(tmp_path)

    def add(group, mat, tris):
        mb, V = bng.MeshBuilder(), np.array(tris, float).reshape(-1, 3)
        n = np.cross(V[1::3] - V[::3], V[2::3] - V[::3])
        mb.add(mat, V, uvs=V[:, :2], normals=np.repeat(n / np.linalg.norm(n, axis=1)[:, None], 3, 0))
        mb.write_dae(str(lv / "art" / "shapes" / "roads" / f"{mat}.dae"), name=mat, origin=(0, 0, 0))
        f = lv / "main" / "MissionGroup" / group / "items.level.json"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(bng.tsstatic(f"/levels/{LEVEL_NAME}/art/shapes/roads/{mat}.dae")) + "\n")
    add("props/by_hand", "mp_sidewalk", [(20, -1, 10.5), (30, -1, 10.5), (30, 1, 10.5), (20, -1, 10.5), (30, 1, 10.5), (20, 1, 10.5)])
    add("walls", "mp_wall_stone", [(0, 30, 10), (40, 30, 10), (40, 30, 11), (0, 30, 10), (40, 30, 11), (0, 30, 11),
                                   (0, 30, 11), (40, 30, 11), (40, 33, 11), (0, 30, 11), (40, 33, 11), (0, 33, 11)])
    pl = tl.Place(bng.LevelFiles(str(tmp_path)), f"levels/{LEVEL_NAME}", np.array([[25.0, 15.0, 10.0]]))
    assert abs(pl.height(25, 0, 10.0) - 10.5) < 1e-6
    assert max(pl.walls.query((x, 30.0))[0] for x in np.linspace(1, 39, 77)) < 0.15
    assert pl.in_wall(20, 31.5, 10.0) and not pl.in_wall(20, 28.0, 10.0)
