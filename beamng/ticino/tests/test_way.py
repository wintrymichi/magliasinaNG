"""The road ahead for the collision cells (way.lua, objects.COL_ROAD_M): way.lua on made-up roads, and the worst cases of
col_ahead_edge.lua with the cells along a grid of streets that the car takes no notice of."""
import os
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))


def test_way_lua(monkeypatch):
    pytest.importorskip("lupa")
    from lupa import luajit21
    monkeypatch.chdir(os.path.dirname(HERE))
    luajit21.LuaRuntime().execute(open(os.path.join(HERE, "way.lua")).read())


def test_no_worse_than_the_square_when_the_car_leaves_the_road():
    pytest.importorskip("lupa")
    r = subprocess.run([sys.executable, os.path.join(HERE, "luajit.py"), os.path.join(HERE, "col_ahead_edge.lua")],
                       capture_output=True, text=True, env={**os.environ, "ROAD": "250"})
    assert r.returncode == 0 and "col_ahead_edge: ok" in r.stdout, r.stdout + r.stderr[-800:]
