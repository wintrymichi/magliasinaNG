"""The rivers and small lakes out of the base scene (region_base.split_rivers, write_rivers) and made round the camera (rivers.lua)."""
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


def pond(name, x, w):
    return {"class": "WaterBlock", "name": name, "persistentId": name, "__parent": "Water", "position": [x, 0, 9], "scale": [w, w, 16.0], "fullReflect": False}


def run_lua(path, cam, far):
    lupa = pytest.importorskip("lupa")
    rt = lupa.luajit21.LuaRuntime()
    g = rt.globals()
    g.jsonDecode = lambda text: rt.table_from(json.loads(text), recursive=True)
    g.RIVERS, g.OFF, g.CAM = open(path).read(), '{"rivers": false}', rt.table(*cam)
    g.FAR = rt.table_from(far)
    cwd = os.getcwd()
    os.chdir(ROOT)
    try:
        rt.execute(open(os.path.join(HERE, "rivers_test.lua")).read())
    finally:
        os.chdir(cwd)
    return g.NEAR


def test_rivers_and_small_lakes_leave_the_scene_and_come_round_the_camera(tmp_path):
    import region_base
    lake = {"class": "WaterBlock", "name": "Lake193_000", "position": [0, 0, 193], "scale": [8000, 4000, 1]}
    ponds = [pond("ti_0_0_Laghetto00_00", 1500, 20.0), pond("ti_0_0_Laghetto01_00", 2500, 20.0),
             pond("ti_0_0_Laghetto02_00", 5000, 140.0), pond("ti_0_0_Laghetto02_01", 5100, 20.0), pond("ti_0_0_Laghetto03_00", 7000, 200.0)]
    scene = {"MissionGroup/level_objects/Water": [lake, river("big", 0, 60.0), river("big2", 3000, 60.0), river("big3", 9000, 60.0)]
             + ponds + [river(f"r{i}", 1000 * i, 8.0 + i) for i in range(10)]}
    out = region_base.split_rivers(scene)
    assert [o["name"] for o in scene["MissionGroup/level_objects/Water"]] == ["Lake193_000"]
    f = tmp_path / "rivers.json"
    assert region_base.write_rivers(out, str(f)) == {"River 1800 m": 10, "River 4000 m": 3, "WaterBlock 2000 m": 2, "WaterBlock 6000 m": 3}
    d = json.load(open(f))["sets"]
    assert d[0]["fields"] == {"fullReflect": False, "clarity": 0.45} and set(d[0]["rows"][0]) == {"name", "FlowMagnitudePhysics", "nodes"}
    assert set(d[2]["rows"][0]) == {"name", "position", "scale"} and d[2]["class"] == "WaterBlock"
    far = {r["name"]: s["radius"] for s in d for r in s["rows"]}
    # r0 and r1 (the middles at 150 and 1,150 m), big and big2, the pond at 1,500 m, the two blocks of the lake at 5 km (its second one small)
    assert run_lua(str(f), (0.0, 0.0), far) == 7
    with pytest.raises(ValueError):
        region_base.write_rivers({("River", 1800): [river("a", 0, 8.0)], ("River", 4000): [river("a", 5, 60.0)]}, str(f))
    region_base.write_rivers({}, str(f))                      # no water at all
    assert json.load(open(f)) == {"sets": []}
