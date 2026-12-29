"""landings.py: the points where the car can land from the M map, their file, and the Lua that finds the nearest one."""
import pytest
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import landings  # noqa: E402
import spawns  # noqa: E402

MOD_LUA = os.path.join(os.path.dirname(HERE), "mod", "lua", "ge", "extensions")


def _points(n=3000, seed=1):
    rng = np.random.default_rng(seed)
    return np.column_stack([rng.uniform(-30000, 9000, n), rng.uniform(-17000, 56000, n), rng.uniform(190, 2400, n), rng.uniform(0, 6.28, n)])


def test_file_round_trip():
    P = _points()
    Q = landings.unpack(landings.pack(P))
    assert len(Q) == len(P)
    Q = Q[[int(np.abs(Q[:, :2] - p[:2]).sum(1).argmin()) for p in P]]
    assert np.abs(P[:, :3] - Q[:, :3]).max() < 0.051
    assert np.abs(np.angle(np.exp(1j * (P[:, 3] - Q[:, 3])))).max() < 0.013


def _lua():
    from lupa import luajit21
    rt = luajit21.LuaRuntime(encoding=None)
    rt.execute(("package.path = '%s/?.lua;' .. package.path" % MOD_LUA).encode())
    rt.execute(b"log = function() end")
    return rt


def test_lua_finds_the_nearest():
    P = _points()
    P[:40, :2] = P[0, :2] + np.random.default_rng(2).uniform(-300, 300, (40, 2))
    rt = _lua()
    rt.globals()[b"DATA"] = landings.pack(P)
    rt.execute(b"L = require('ticino/landings'); assert(L.load(DATA))")
    near = rt.eval(b"function(x, y) local p = L.nearest(x, y) return p.x, p.y, p.z, p.h, p.d end")
    rng = np.random.default_rng(3)
    ask = np.r_[rng.uniform((-45000, -30000), (20000, 70000), (150, 2)), P[:40, :2] + 7.0]        # outside the map too
    for x, y in ask:
        gx, gy, gz, gh, gd = near(float(x), float(y))
        d = np.hypot(P[:, 0] - x, P[:, 1] - y)
        k = int(d.argmin())
        assert abs(gd - d[k]) < 0.1
        m = np.hypot(P[:, 0] - gx, P[:, 1] - gy).argmin()
        assert math.dist((gx, gy, gz), P[m, :3]) < 0.1 and d[m] - d[k] < 0.2


def test_lua_refuses_a_broken_file():
    rt = _lua()
    rt.globals()[b"DATA"] = landings.pack(_points(50))[:-20]
    assert not rt.eval(b"require('ticino/landings').load(DATA)")
    assert not rt.eval(b"require('ticino/landings').load(nil)") and rt.eval(b"require('ticino/landings').nearest(0, 0)") is None


def test_the_car_goes_there():
    """uiNear and uiGoTo of worldmap.lua: the lane's place, SpawnSphere's lift, the car's nose (its -y) along the heading."""
    rt = _lua()
    rt.globals()[b"DATA"] = landings.pack([(100.0, 200.0, 300.0, math.pi / 2)])
    rt.execute(b"""
      readFile = function() return DATA end
      vec3 = function(x, y, z) return {x = x, y = y, z = z} end
      quatFromDir = function(d) return d end
      getPlayerVehicle = function() return {} end
      spawn = {safeTeleport = function(v, p, r) POS, ROT = p, r end}
      W = require('ticino/worldmap')""")
    assert abs(rt.eval(b"W.uiNear(100, 260).d") - 60) < 0.1 and rt.eval(b"POS") is None
    assert rt.eval(b"W.uiGoTo(100, 260).ok")
    assert [round(rt.eval(b"POS." + k), 2) for k in (b"x", b"y", b"z")] == [100, 200, 300 + spawns.LIFT]
    assert abs(rt.eval(b"ROT.x")) < 0.02 and abs(rt.eval(b"ROT.y") + 1) < 0.02


# ------------------------------------------------------------------ the points
def _road(name="r", y=0.0, drive=1.0, **kw):
    return dict(name=name, drivability=drive, nodes=[[x, y, 100.0, 8.0] for x in range(0, 201, 10)], **kw)


def _ground(extra=()):
    road = np.array([[(-20, -6, 100), (220, -6, 100), (220, 6, 100)], [(-20, -6, 100), (220, 6, 100), (-20, 6, 100)]], float)

    def cells(i, j):
        return [(g, Q.reshape(-1, 3), np.arange(3 * len(Q)).reshape(-1, 3)) for g, Q in [("ASPHALT", road), *extra]]
    return spawns.Ground(cells, (0.0, 0.0), 4096.0)


def test_candidates():
    c = landings.candidates(_road())
    assert len(c) == 5 and all(abs(t[0][1]) == 2.0 for t in c)               # 200 m, on the right-hand lane
    assert not landings.candidates(_road("ti_0_1_tunnel_4m")) and not landings.candidates(_road(drive=0.1))
    assert all(math.cos(t[3]) > 0.99 for ts in landings.candidates(_road(oneWay=True)) for t in ts)


def test_free_skips_walls_and_roofs():
    tries = landings.candidates(_road())[2]                                  # round x = 100
    x, y, z, _ = landings.free(_ground(), tries)
    assert (x, y, z) == pytest.approx((100.0, -2.0, 100.0))
    wall = np.array([[(98, -3, 100), (102, -3, 100), (102, -1, 103)]], float)
    x, y, _, _ = landings.free(_ground([("default", wall)]), tries)
    assert (x, y) != (100.0, -2.0)
    roof = np.array([[(0, -50, 104), (400, -50, 104), (100, 300, 104)]], float)
    assert landings.free(_ground([("default", roof)]), tries) is None


def test_install_drops_what_is_no_longer_on_a_road(tmp_path):
    src = tmp_path / "all.bin"
    src.write_bytes(landings.pack([(50, -2, 100, 0), (50, 40, 100, 0), (60, -2, 120, 0)]))
    n = landings.install([_road()], str(tmp_path), log=lambda *a: None, src=str(src))
    assert n == 1 and landings.unpack((tmp_path / landings.FILE).read_bytes())[0, :2].tolist() == [50, -2]


def test_frozen_file_is_there_and_dense():
    P = landings.unpack(open(landings.FROZEN, "rb").read())
    assert len(P) > 80000 and P[:, 2].min() > 150 and P[:, 2].max() < 3000
