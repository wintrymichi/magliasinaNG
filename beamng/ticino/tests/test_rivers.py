"""The narrower rivers out of the base scene (region_base.split_rivers, write_rivers) and made round the camera (rivers.lua)."""
import json
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)


def river(name, x, w):
    return {"class": "River", "name": name, "persistentId": name, "__parent": "Water", "position": [x, 0, 9], "fullReflect": False, "clarity": 0.45,
            "FlowMagnitudePhysics": w / 10, "nodes": [[x, 0, 9, w, 2, 0, 0, 1], [x + 300, 40, 8, w, 2, 0, 0, 1]]}


def run_lua(path, cam):
    lupa = pytest.importorskip("lupa")
    rt = lupa.luajit21.LuaRuntime()
    g = rt.globals()
    g.jsonDecode = lambda text: rt.table_from(json.loads(text), recursive=True)
    g.RIVERS, g.OFF, g.CAM = open(path).read(), '{"rivers": false}', rt.table(*cam)
    cwd = os.getcwd()
    os.chdir(ROOT)
    try:
        rt.execute(open(os.path.join(HERE, "rivers_test.lua")).read())
    finally:
        os.chdir(cwd)
    return g.NEAR


def test_narrow_rivers_leave_the_scene_and_come_round_the_camera(tmp_path):
    import region_base
    lake = {"class": "WaterBlock", "name": "Lake"}
    scene = {"MissionGroup/level_objects/Water": [lake, river("big", 0, 60.0)] + [river(f"r{i}", 1000 * i, 8.0 + i) for i in range(10)]}
    out = region_base.split_rivers(scene)
    assert [o["name"] for o in scene["MissionGroup/level_objects/Water"]] == ["Lake", "big"] and len(out) == 10
    f = tmp_path / "rivers.json"
    assert region_base.write_rivers(out, str(f)) == {"rivers": 10, "nodes": 20}
    d = json.load(open(f))
    assert d["fields"] == {"fullReflect": False, "clarity": 0.45} and set(d["rivers"][0]) == {"name", "FlowMagnitudePhysics", "nodes"}
    assert run_lua(str(f), (0.0, 0.0)) == 2                   # the middles at 150 and 1,150 m; the next at 2,150
    with pytest.raises(ValueError):
        region_base.write_rivers([river("a", 0, 8.0), river("a", 5, 8.0)], str(f))
    region_base.write_rivers([], str(f))                      # no river at all
    assert json.load(open(f))["rivers"] == []
