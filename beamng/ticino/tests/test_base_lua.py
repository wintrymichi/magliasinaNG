"""base.lua (the AI roads and sounds out of the base scene) under LuaJIT (lupa) with stubs of the game, and the parts
of region_base.py that write them. With TICINO_BASE_LEVEL=<levels/ticino folder of a base made by region_base> the
Lua test also loads that base's ai/roads.json and sounds.json."""
import json
import os
import re
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)


def run_lua(level=None):
    lupa = pytest.importorskip("lupa")
    rt = lupa.luajit21.LuaRuntime()
    g = rt.globals()
    g.arg = rt.table(level) if level else rt.table()
    g.jsonDecode = lambda text: rt.table_from(json.loads(text), recursive=True)
    cwd = os.getcwd()
    os.chdir(ROOT)
    try:
        rt.execute(open(os.path.join(HERE, "base_test.lua")).read())
    finally:
        os.chdir(cwd)


def test_base_lua_pure():
    run_lua()


@pytest.mark.skipif(not os.environ.get("TICINO_BASE_LEVEL"), reason="needs TICINO_BASE_LEVEL")
def test_base_lua_level():
    run_lua(os.environ["TICINO_BASE_LEVEL"])


def test_split_and_write(tmp_path):
    import region_base
    road = {"name": "r", "class": "DecalRoad", "persistentId": "x", "__parent": "AIRoads", "position": [1, 2, 3],
            "drivability": 1, "material": "road_invisible", "nodes": [[1.123456789, 2, 3, 6], [4, 5, 6, 6]]}
    snd = {"class": "SFXEmitter", "name": "s", "position": [10, 20, 30], "track": "event:>Ambient>Water>River",
           "is3D": True, "isLooping": True, "useTrackDescriptionOnly": False, "volume": 0.45, "playOnAdd": True}
    spawn = {"class": "SpawnSphere", "name": "sp", "position": [0, 0, 0]}
    kept = {"MissionGroup/AIRoads": [road], "MissionGroup/tunnels": [dict(road, name="t", __parent="tunnels")],
            "MissionGroup/ambient_sounds/ambient_water": [snd], "MissionGroup/PlayerDropPoints": [spawn]}
    scene, ai, sounds = region_base.split_scene(kept)
    assert scene == {"MissionGroup/PlayerDropPoints": [spawn]}
    assert sorted(g for g, _ in ai) == ["AIRoads", "tunnels"] and sounds == [snd]
    rep = region_base.write_ai_roads(ai, str(tmp_path / "ai" / "roads.json"))
    assert rep == {"roads": 2, "nodes": 4}
    rows = [json.loads(line) for line in open(tmp_path / "ai" / "roads.json")]
    assert [r["name"] for r in rows] == ["r", "t"] and rows[0]["g"] == "AIRoads"
    assert not {"persistentId", "__parent", "position", "class"} & set(rows[0])
    assert rows[0]["nodes"][0][0] == 1.1235
    region_base.write_sounds(sounds, str(tmp_path / "sounds.json"))
    d = json.load(open(tmp_path / "sounds.json"))
    assert d["points"] == [[10.0, 20.0, 30.0, 0, 0.45]] and d["events"] == ["event:>Ambient>Water>River"]
    assert d["fields"] == {"useTrackDescriptionOnly": False, "is3D": True, "isLooping": True}


def test_stream_window_matches_stream_lua():
    """The texture set's base slot is made for stream.lua's default window: the two numbers must stay equal."""
    import region_base
    lua = open(os.path.join(ROOT, "mod", "lua", "ge", "extensions", "ticino", "stream.lua")).read()
    m = re.search(r"^M\.WINDOW\s*=\s*(\d+)", lua, re.M)
    assert m and int(m.group(1)) == region_base.STREAM_WINDOW
