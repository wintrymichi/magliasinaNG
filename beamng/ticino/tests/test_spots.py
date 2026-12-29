"""spots.py: the frozen sights and the drive, how they go into a base, and the drive in the Lua (worldmap.lua, minimap.lua)."""
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import spawns  # noqa: E402
import spots  # noqa: E402

MOD_LUA = os.path.join(os.path.dirname(HERE), "mod", "lua", "ge", "extensions")


def test_frozen_file_matches_the_table():
    d = spots.load()
    assert [(s["id"], s["label"], s["text"]) for s in d["spots"]] == [(t[0], t[1], t[4]) for t in spots.SPOTS]
    assert spots.DEFAULT in {s["id"] for s in d["spots"]} and d["tour"]["start"] == spots.DEFAULT
    ids = [s["id"] for s in d["spots"] + d["views"]]
    assert len(set(ids)) == len(ids)
    for s, (_, _, near, _, _, opt) in zip(d["spots"], spots.SPOTS):
        assert math.dist((s["x"], s["y"]), near) <= opt.get("r", spots.RADIUS) + 5, s["id"]


def test_drive_starts_at_the_default_and_passes_its_stops():
    d = spots.load()
    t, start = d["tour"], next(s for s in d["spots"] if s["id"] == spots.DEFAULT)
    L = np.array(t["line"])
    assert math.dist(L[0], (start["x"], start["y"])) < 10
    assert abs(np.hypot(*np.diff(L, axis=0).T).sum() - t["length_m"]) < 0.01 * t["length_m"]
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(L, axis=0).T))]
    q = np.arange(0, s[-1], 2.0)
    P = np.column_stack([np.interp(q, s, L[:, 0]), np.interp(q, s, L[:, 1])])
    at = [np.hypot(P[:, 0] - o["x"], P[:, 1] - o["y"]) for o in t["stops"]]
    assert all(a.min() < 60 for a in at[:-1]) and at[-1].min() < 35           # worldmap.lua TOUR_STOP_M, TOUR_END_M
    assert [int(np.argmax(a < 70)) for a in at] == sorted(int(np.argmax(a < 70)) for a in at)


def test_every_sight_has_its_picture():
    from PIL import Image
    for s in spots.load()["spots"]:
        p = os.path.join(spots.PICTURES, s["id"] + ".jpg")
        assert Image.open(p).size == (640, 360) and os.path.getsize(p) < 150e3, s["id"]


# ------------------------------------------------------------------ into a base
def _base():
    """A road along y = 0 on asphalt, a wall across its southern lane at x 90..110."""
    roads = [{"name": "main", "class": "DecalRoad", "drivability": 1.0, "nodes": [[x, 0.0, 100.0, 8.0] for x in range(0, 201, 10)]}]
    road = np.array([[(-20, -6, 100), (220, -6, 100), (220, 6, 100)], [(-20, -6, 100), (220, 6, 100), (-20, 6, 100)]], float)
    wall = np.array([[(90, -2, 100), (110, -2, 100), (110, -2, 103)], [(90, -2, 100), (110, -2, 103), (90, -2, 103)]], float)

    def cells(i, j):
        return [(g, Q.reshape(-1, 3), np.arange(6).reshape(-1, 3)) for g, Q in (("ASPHALT", road), ("default", wall))]
    return roads, spawns.Ground(cells, (0.0, 0.0), 4096.0)


def _data(x, y, th=0.0):
    return {"spots": [{"id": spots.DEFAULT, "x": x, "y": y, "z": 100.0, "heading": th, "label": "L", "text": "T", "drive": 0.8}],
            "views": [{"id": "v", "label": "V", "x": 5.0, "y": 5.0, "text": "t"}],
            "tour": {"start": spots.DEFAULT, "line": [[x, y], [200.0, 0.0]], "stops": []}}


def test_install_keeps_moves_or_leaves_out():
    roads, ground = _base()
    quiet = {"log": lambda *a: None}
    got, sp = spots.install(roads, ground, data=_data(50.0, -2.0), **quiet)
    assert (got["spots"][0]["x"], got["spots"][0]["y"]) == (50.0, -2.0) and got["tour"] and len(got["views"]) == 1
    assert sp[0]["name"] == "spot_" + spots.DEFAULT and abs(sp[0]["position"][2] - 100 - spawns.LIFT) < 0.01
    got, sp = spots.install(roads, ground, data=_data(100.0, -2.0), **quiet)              # the wall
    x, y = sp[0]["position"][:2]
    assert not 88 < x < 112 or y > 0
    got, sp = spots.install(roads, ground, lambda x, y: False, data=_data(50.0, -2.0), **quiet)
    assert (got["spots"], got["views"], got["tour"], sp) == ([], [], None, [])
    assert spots.map_entries(got) == ([], None)


def test_info_and_map_entries(tmp_path):
    got = spots.load()
    e = spots.info_entries(got, str(tmp_path))
    assert e[0]["objectname"] == "spot_lugano_lungolago" and len(e) == len(got["spots"])
    assert all(os.path.exists(tmp_path / o["preview"]) for o in e if "preview" in o)
    s, t = spots.map_entries(got)
    assert t["start"] == "spot_lugano_lungolago" and sum(o["name"] is None for o in s) == len(got["views"])


# ------------------------------------------------------------------ the Lua
def _worldmap():
    from lupa import luajit21
    rt = luajit21.LuaRuntime(encoding=None)
    rt.execute(("package.path = '%s/?.lua;' .. package.path" % MOD_LUA).encode())
    g = rt.globals()
    tour = {"label": "D", "length_m": 13100, "minutes": 18, "start": "spot_a", "line": [[0, 0], [500, 0], [1000, 0]],
            "stops": [{"label": "One", "x": 400, "y": 10}, {"label": "End", "x": 1000, "y": 0}]}

    def table(o):
        if isinstance(o, dict):
            return rt.table_from({k.encode(): table(v) for k, v in o.items()})
        if isinstance(o, list):
            return rt.table_from([table(v) for v in o])
        return o.encode() if isinstance(o, str) else o
    g[b"INFO"] = table({"tour": tour})
    rt.execute(b"""
      log = function() end
      SAID, WENT = {}, {}
      ui_message = function(t) SAID[#SAID + 1] = t end
      readFile = function() return '' end
      jsonDecode = function() return INFO end
      quat = function() return 1 end
      local place = {getPosition = function() return 'p' end, getRotation = function() return 1 end}
      scenetree = {findObject = function(n) return n == 'spot_a' and place or nil end}
      getPlayerVehicle = function() return {} end
      spawn = {safeTeleport = function(v, p) WENT[#WENT + 1] = p end}
      W = require('ticino/worldmap')
      R = require('ticino/minimap')""")
    return rt


def test_drive_in_the_lua():
    rt = _worldmap()
    assert rt.eval(b"W.uiTour(true).ok") and rt.eval(b"#WENT") == 1 and rt.eval(b"#R.route()") == 6
    assert rt.eval(b"R.eachRoute(100, 0, 50, function() end)") == 1 and rt.eval(b"R.eachRoute(500, 0, 50, function() end)") == 2
    rt.execute(b"for x = 0, 990, 10 do W.tourStep(x, 0) end")
    said = [rt.eval(b"SAID[%d]" % i) for i in range(1, rt.eval(b"#SAID") + 1)]
    assert len(said) == 3 and said[1] == b"One" and said[2].startswith(b"End")            # each stop once
    assert rt.eval(b"R.route()") is None
    rt.execute(b"W.tourStep(400, 0)")
    assert rt.eval(b"#SAID") == 3
    rt.execute(b"W.uiTour(true) W.uiTour(false)")
    assert rt.eval(b"R.route()") is None


def test_no_drive_no_fault():
    rt = _worldmap()
    rt.execute(b"INFO.tour = nil")
    assert rt.eval(b"W.uiTour(true).ok") is False and rt.eval(b"#WENT") == 0
