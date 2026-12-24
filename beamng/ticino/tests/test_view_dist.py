"""The planned drawing distance of the tile entries (view_dist.py) and the radius objects.lua makes of it (VIEW_K).

    python -m pytest tests/test_view_dist.py          (the Lua part needs luajit, or pip install lupa)
"""
import json
import math
import os
import sys

import numpy as np
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, ".."), os.path.join(HERE, "..", "..", "pipeline")]
import cdae  # noqa: E402
import view_dist  # noqa: E402

LUA = os.path.join(HERE, "..", "mod", "lua", "ge", "extensions", "ticino", "objects.lua")


def quad(r, at=(0.0, 0.0), sizes=(200.0, 50.0)):
    """A flat square of half diagonal r round `at`, one level per size."""
    a = r / math.sqrt(2)
    P = np.array([[-a, -a, 0], [a, -a, 0], [a, a, 0], [-a, a, 0]], np.float32) + np.array([*at, 0], np.float32)
    m = dict(positions=P, tris=np.array([[0, 1, 2], [0, 2, 3]]), tri_materials=np.zeros(2, int),
             normals=np.tile(np.float32([0, 0, 1]), (4, 1)), uvs=np.zeros((4, 2), np.float32), colors=None)
    return cdae.encode_details([(s, m) for s in sizes], ["m"], object_name="q", smallest=sizes[-1])


@pytest.fixture
def hd(tmp_path):
    def make(*a, **k):
        p = tmp_path / "s.cdae"
        p.write_bytes(quad(*a, **k))
        return view_dist.head(cdae.read(str(p)))
    return make


def test_the_last_detail_gives_the_distance(hd):
    v, c = hd(20.0, at=(100.0, 50.0))
    assert v == pytest.approx(400.0, rel=1e-3) and c[:2] == pytest.approx([100.0, 50.0], abs=1e-3)


def test_scale_and_a_centre_outside_the_tile_add_to_it(hd):
    h = hd(20.0, at=(100.0, 50.0))
    e = {"p": [0.0, 0.0, 0.0]}
    assert view_dist.distance(e, h, (0, 0), (0.0, 0.0), 384.0) == pytest.approx(400, abs=1)
    assert view_dist.distance({**e, "s": [2, 2, 2]}, h, (0, 0), (0.0, 0.0), 384.0) == pytest.approx(800, abs=1)
    assert view_dist.distance({"p": [384.0, 0.0, 0.0]}, h, (0, 0), (0.0, 0.0), 384.0) == pytest.approx(500, abs=1)
    turned = {"p": [0.0, 0.0, 0.0], "q": [0.0, 0.0, 1.0, 0.0]}                 # half a turn: the centre at -100, -50
    assert view_dist.distance(turned, h, (0, 0), (0.0, 0.0), 384.0) == pytest.approx(500, abs=1)


def test_houses_other_classes_and_unknown_shapes_get_none(hd):
    h = hd(20.0)
    objs = [{"class": "TSStatic", "shapeName": "a", "g": "walls", "p": [9, 9, 0]},
            {"class": "TSStatic", "shapeName": "a", "g": "buildings", "p": [9, 9, 0], "v": 1},
            {"class": "TSStatic", "shapeName": "b", "g": "walls", "p": [9, 9, 0]},
            {"class": "PointLight", "g": "walls", "p": [9, 9, 0]}]
    assert view_dist.mark(objs, (0, 0), (0.0, 0.0), 384.0, {"a": h}.get) == 1
    assert ["v" in o for o in objs] == [True, False, False, False]


def test_the_default_is_on_and_d_prima_puts_it_back():
    src = open(LUA, encoding="utf-8").read()
    assert "\nM.VIEW_K = 3\n" in src
    before = json.load(open(os.path.join(HERE, "game", "pari", "varianti", "D_prima.json")))
    assert before["objects"]["VIEW_K"] == 0


@pytest.mark.parametrize("k,v,r", [(3, None, 6), (0, 100, 6), (2, 100, 1), (2, 193, 2), (3, 320, 3), (2, 9000, 6), (2, None, 6)])
def test_radius(k, v, r):
    lupa = pytest.importorskip("lupa.luajit21")
    src = open(LUA, encoding="utf-8").read()
    body = src[src.index("local function addEntry"):src.index("local function remember")]
    lua = lupa.LuaRuntime()
    f = lua.execute("local M = { GROUP_R = {}, VIEW_K = %d, FAR_BLD_GROUP = 'buildings' }\n"
                    "local S = { cfg = { cell = 256, square = 1.5 } }\n%s\n"
                    "return function(v) local t = {}; addEntry(t, { g = 'walls', r = 6, v = v }); return t[1].r end"
                    % (k, body))
    assert f(v) == r
