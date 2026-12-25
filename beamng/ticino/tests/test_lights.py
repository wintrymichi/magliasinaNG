"""The traffic lights of the streamed level: the zones' signals merged with one count of ids, the heads out of the scene
(region_net.light_heads), lights.lua under LuaJIT with stubs of the game."""
import json
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import region_net  # noqa: E402


class Z:
    def __init__(self, name, core, folder, scene):
        self.name, self.core, self.dir, self.scene = name, core, str(folder), scene

    def in_core(self, x, y):
        x0, y0, x1, y1 = self.core
        return x0 <= x < x1 and y0 <= y < y1


def zone(tmp_path, name, x):
    """A zone with one junction of two phases at (x, 0) and a stop sign; its ids are unique, as traffic_lights.py's."""
    def ctrl(i, n):
        return {"id": i, "name": n, "type": "lightsBasicEU", "defaultIndex": 4, "states": [
            {"state": "redYellowTrafficLight", "duration": 1}, {"state": "greenTrafficLight", "duration": 10},
            {"state": "yellowTrafficLight", "duration": 3}, {"state": "redTrafficLight", "duration": 2}]}

    def inst(i, n, c, q, p, d):
        return {"id": i, "name": n, "controllerId": c, "sequenceId": q, "pos": p, "dir": d}
    sig = {"instances": [inst(2, "stop 1", 1, 0, [x + 50, 0, 0], [0, 1, 0]), inst(5, "light_1_1", 4, 3, [x, -9, 0], [0, 1, 0]),
                         inst(7, "light_1_2", 6, 3, [x - 9, 0, 0], [1, 0, 0])],
           "controllers": [{"id": 1, "name": "stop", "type": "signStop", "isSimple": True, "states": [{"state": "basicStop"}]},
                           ctrl(4, "lights_1_1"), ctrl(6, "lights_1_2")],
           "sequences": [{"id": 3, "name": "lights_1", "startTime": -7,
                          "phases": [{"controllerIds": [4]}, {"controllerIds": [6]}]}]}
    d = tmp_path / name
    d.mkdir()
    (d / "signals.json").write_text(json.dumps(sig))
    head = {"class": "TSStatic", "shapeName": "/art/shapes/objects/s_trafficlight_boom_sn.dae",
            "rotationMatrix": [1, 0, 0, 0, 1, 0, 0, 0, 1]}
    return Z(name, (x - 100, -100, x + 100, 100), d, {"MissionGroup/props/traffic_lights": [
        dict(head, signalInstance="light_1_1", position=[x + 5, -5, 1]),
        dict(head, signalInstance="light_1_2", position=[x - 5, -5, 1], rotationMatrix=[0, -1, 0, 1, 0, 0, 0, 0, 1])]})


@pytest.fixture
def merged(tmp_path):
    zones = [zone(tmp_path, "a", 0), zone(tmp_path, "b", 200)]
    sig, _ = region_net.merge_signals(zones)
    return zones, sig


def test_one_count_of_ids(merged):
    _, sig = merged
    ids = [e["id"] for k in ("instances", "controllers", "sequences") for e in sig[k]]
    assert len(ids) == len(set(ids)) == 6 + 5 + 2           # the stop controller once
    ctrl, seq = {c["id"] for c in sig["controllers"]}, {q["id"]: q for q in sig["sequences"]}
    for i in sig["instances"]:
        assert i["controllerId"] in ctrl
        if i["sequenceId"]:
            assert any(i["controllerId"] in p["controllerIds"] for p in seq[i["sequenceId"]]["phases"])


def test_light_heads(merged):
    d = region_net.light_heads(*merged)
    assert len(d["heads"]) == 4 and len(d["programs"]) == 4 and d["shapes"] == ["/art/shapes/objects/s_trafficlight_boom_sn.dae"]
    a, b = d["programs"][:2]
    assert a["cycle"] == 32 and a["start"] == -7
    assert a["steps"] == [[0, 3], [1, 4], [11, 2], [14, 1]] and b["steps"][0] == [16, 3]
    assert all(abs(sum(v * v for v in h[3:7]) - 1) < 1e-4 for h in d["heads"])


def lua(merged, code, **glob):
    lupa = pytest.importorskip("lupa")
    from lupa import luajit21
    rt = luajit21.LuaRuntime()
    g = rt.globals()
    g.jsonDecode = lambda text: rt.table_from(json.loads(text), recursive=True)
    g.LIGHTS, g.SIGNALS = json.dumps(region_net.light_heads(*merged)), json.dumps(merged[1])
    for k, v in glob.items():
        g[k] = v
    cwd = os.getcwd()
    os.chdir(ROOT)
    try:
        return rt.execute(code)
    finally:
        os.chdir(cwd)


def test_lights_lua(merged):
    lua(merged, open(os.path.join(HERE, "lights_test.lua")).read())


@pytest.fixture
def lenses(tmp_path):
    """A zone whose second light is made by hand (pipeline/cadenazzo.py): three lenses instead of the game's head."""
    z = zone(tmp_path, "c", 0)
    k = "MissionGroup/props/traffic_lights"
    head = z.scene[k][1]
    z.scene[k][1:] = [dict(head, shapeName=f"/levels/ticino/art/shapes/semaforo/lente_{c}.dae", signalLamp=b)
                      for c, b in (("rosso", 1), ("giallo", 2), ("verde", 4))]
    return [z], region_net.merge_signals([z])[0]


def test_lenses_carry_their_lamp(lenses):
    d = region_net.light_heads(*lenses)
    assert sorted(h[9] for h in d["heads"] if len(h) == 10) == [1, 2, 4] and sum(len(h) == 9 for h in d["heads"]) == 1


def test_the_lenses_are_in_the_mod():
    """traffic_lights.py names the shapes; the mod brings them with their materials."""
    d = os.path.join(ROOT, "mod", "levels", "ticino", "art", "shapes", "semaforo")
    assert {f"lente_{c}{a}.dae" for c in ("rosso", "giallo", "verde") for a in ("", "_sx", "_su", "_dx")} <= set(os.listdir(d))


def test_lights_lua_lenses(lenses):
    lua(lenses, open(os.path.join(HERE, "lights_test.lua")).read(), LENSES=True)


GAME = os.environ.get("BEAMNG_TRAFFIC_SIGNALS_LUA", "")


@pytest.mark.skipif(not os.path.exists(GAME), reason="needs BEAMNG_TRAFFIC_SIGNALS_LUA (the game's core/trafficSignals.lua)")
def test_in_step_with_the_game(merged):
    """The game's own system, given the window at some moment, shows for every instance what lights.lua's lamps show."""
    stub = os.path.join(ROOT, "..", "pipeline", "tests", "signals_game.lua")
    worst = lua(merged, """
    package.path = 'mod/lua/ge/extensions/?.lua;' .. package.path
    local S = assert(loadfile(STUB))()
    S.map({a = {-300, 0, 0, 4}, b = {500, 0, 0, 4}, c = {0, -300, 0, 4}, d = {0, 300, 0, 4}, e = {200, -300, 0, 4},
           f = {200, 300, 0, 4}}, {{'a', 'b', false}, {'c', 'd', false}, {'e', 'f', false}})
    local G = assert(loadfile(GAMEFILE))()
    G.loadControllerDefinitions()
    core_trafficSignals = G
    local L, sig = jsonDecode(LIGHTS), jsonDecode(SIGNALS)
    FS = {fileExists = function(_, p) return p:find('signals.json') or p:find('lights.json') end}
    function readFile(p) return p:find('signals.json') and SIGNALS or LIGHTS end
    function serialize() return '' end
    scenetree.findObject = nop
    core_camera.getPositionXYZ = function() return 1e5, 0, 0 end       -- no head is made here
    local M = require('ticino/lights')
    M.onClientPostStartMission('/levels/ticino/x')
    local bad, seen, prog, n = 0, {}, {}, 0                         -- programs: in the order of the phases
    for _, q in ipairs(sig.sequences) do
      for _, p in ipairs(q.phases) do for _, c in ipairs(p.controllerIds) do n = n + 1 prog[c] = n end end
    end
    for k = 1, 4000 do
      M.onUpdate(0.05, 0.05)
      if k == 777 or k == 1999 then assert(M.register(0, 0)) end
      if k >= 777 then
        G.onUpdate(0.05, 0.05)
        for _, i in ipairs(sig.instances) do
          if i.sequenceId ~= 0 then
            local s = G.getSignalByName(i.name)
            local name = s:getState()
            local code = ({redTrafficLight = 1, yellowTrafficLight = 2, redYellowTrafficLight = 3, greenTrafficLight = 4})[name]
            local p = L.programs[prog[i.controllerId]]
            seen[code] = true
            local t = M.stats().clock
            if code ~= M.lamps(p, t) and code ~= M.lamps(p, t - 0.11) and code ~= M.lamps(p, t + 0.11) then bad = bad + 1 end
          end
        end
      end
    end
    assert(#S.errors == 0, S.errors[1])
    assert(seen[1] and seen[2] and seen[3] and seen[4])
    return bad""", STUB=stub, GAMEFILE=GAME)
    assert worst == 0
