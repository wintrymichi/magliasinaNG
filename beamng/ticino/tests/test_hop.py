"""The car put elsewhere (map, spawn, F7, a script) in tests/sim_stream.lua with tests/hop.lua: the game goes on only with the
collision cells round it in the physics, and a car put under the terrain with no floor below comes up on it."""
import json
import os
import re
import struct
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
START, NEAR, FAR = (-3000, -1000), (-2700, -900), (500, 500)     # NEAR: inside the window; FAR: a jump
DEEP = 200      # under the terrain (300 m) and over the lowest height of the level (z0, 150 m)


@pytest.fixture(scope="module")
def level(tmp_path_factory):
    pytest.importorskip("lupa")
    sys.path.insert(0, HERE)
    from test_ter_pieces import make_level
    root = str(tmp_path_factory.mktemp("hop"))
    make_level(root)
    lv = os.path.join(root, "levels", "ticino")
    os.makedirs(os.path.join(lv, "col"))
    piece = struct.pack("<BHH", 0, 3, 1) + struct.pack("<9H", 0, 0, 0, 6400, 0, 0, 0, 6400, 0) + struct.pack("<3H", 0, 1, 2)
    keys = set()
    for x, y in (START, NEAR, FAR):
        a, b = int((x + 7230) // 64), int((y + 4731) // 64)
        keys |= {(i, j) for i in range(a - 8, a + 9) for j in range(b - 8, b + 9)}
    for a, b in keys:
        with open(os.path.join(lv, "col", f"c_{a}_{b}.bin"), "wb") as f:
            f.write(b"TCC1" + struct.pack("<iH", 30000, 40) + piece * 40)
    p = os.path.join(lv, "stream.json")
    cfg = json.load(open(p))
    cfg.update(colCell=64, colRadius=1, colGroundTypes=["asphalt"], colCells=[f"{a}_{b}" for a, b in keys])
    json.dump(cfg, open(p, "w"))
    return root


def drive(root, env, stream=None, ahead=0, prof="hop.lua"):
    settings = {"stream": stream or {}, "objects": {"COL_AHEAD_M": ahead}}
    e = dict(os.environ, SETTINGS=json.dumps(settings), SIMCLOCK="1", DIAG="0", START="%d,%d" % START, DIR="0.8,0.6",
             SPEED="36", PROF=os.path.join(HERE, prof), **env)
    r = subprocess.run([sys.executable, os.path.join(HERE, "luajit.py"), os.path.join(HERE, "sim_stream.lua"), root, "6"],
                       capture_output=True, text=True, env=e)
    m = re.search(r"hop: (\d+) frames driven, (\d+) with a cell missing, car lifted (\d+) times, z (-?\d+)", r.stdout)
    assert r.returncode == 0 and m, r.stdout[-1500:] + r.stderr[-1500:]
    return [int(v) for v in m.groups()]


@pytest.mark.parametrize("ahead", [0, 160])
@pytest.mark.parametrize("to", [NEAR, FAR])
def test_ground_first(level, to, ahead):
    frames, missing, lifted, z = drive(level, {"TELEPORT": "%d,%d,2" % to}, ahead=ahead)
    assert frames > 200 and missing == 0 and lifted == 0 and z == 300


@pytest.mark.parametrize("to", [NEAR, FAR])
def test_in_a_beammp_session_only_our_car_waits(level, to):
    frames, missing, lifted, z = drive(level, {"TELEPORT": "%d,%d,2" % to}, ahead=160, prof="mp_hop.lua")
    assert frames > 200 and missing == 0 and lifted == 0 and z == 300


def test_hop_off_drives_without_ground(level):
    assert drive(level, {"TELEPORT": "%d,%d,2" % NEAR}, {"HOP_M": 0})[1] > 0


@pytest.mark.parametrize("to", [NEAR, FAR])
def test_under_the_terrain(level, to):
    tele = {"TELEPORT": "%d,%d,2" % to, "HOP_Z": str(DEEP)}
    assert drive(level, tele)[2:] == [1, 301]                      # under the terrain, over the lowest height
    assert drive(level, dict(tele, FLOOR="1"))[2:] == [0, DEEP]    # a tunnel: its floor is there
    assert drive(level, tele, {"FLOOR_M": 0})[2:] == [0, DEEP]


@pytest.mark.parametrize("how", [{}, {"LAZY": "1"}, {"NOTERRAIN": "1"}, {"RAY": "nil"}, {"RAY": "0"}, {"FLOOR": "1"}])
def test_under_the_world(level, how):
    """z 0.3, a node of the AI map outside the window: lifted whatever the ray and core_terrain give."""
    assert drive(level, dict(how, TELEPORT="%d,%d,2" % FAR, HOP_Z="0.3"))[2:] == [1, 301]


def test_falls_while_driving(level):
    assert drive(level, {"FALL": "-1184"})[2:] == [1, 301]
    assert drive(level, {"FALL": "-1184"}, {"FLOOR_M": 0})[2:] == [0, -1184]
