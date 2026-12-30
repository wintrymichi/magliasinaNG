"""The traffic of the streamed level: traffic_cells.py's squares read by ticino/traffic.lua and magliaso/traffico.lua, under
LuaJIT with stubs of the game."""
import json
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
pytest.importorskip("scipy")
import traffic_cells  # noqa: E402


def road(pts, w=7.2, **k):
    return {"nodes": [[*p, 0.0, w] for p in pts], "drivability": 1.0, "speedLimit": 22.0, "g": "AIRoads", **k}


def test_traffic_lua(tmp_path):
    pytest.importorskip("lupa")
    from lupa import luajit21
    xs = range(-1000, 4001, 40)
    roads = [road([(x, 0) for x in xs]), road([(-1000, y) for y in range(0, 301, 30)]), road([(4000, y) for y in range(0, 301, 30)]),
             road([(x, 300) for x in xs], oneWay=True, autoLanes=False, lanesLeft=0, lanesRight=2, speedLimit=33.0, gatedRoad=True)]
    src = tmp_path / "roads.json"
    src.write_text("\n".join(map(json.dumps, roads)))
    traffic_cells.build(str(src), str(tmp_path / "cells"))
    rt = luajit21.LuaRuntime()
    g = rt.globals()
    g.jsonDecode = lambda text: rt.table_from(json.loads(text), recursive=True)
    g.FILES = rt.table_from({f"/levels/ticino/ai/cells/{p.name}": p.read_text() for p in (tmp_path / "cells").iterdir()})
    cwd = os.getcwd()
    os.chdir(ROOT)
    try:
        with open(os.path.join(HERE, "traffic_test.lua"), encoding="utf-8") as f:
            rt.execute(f.read())
    finally:
        os.chdir(cwd)
