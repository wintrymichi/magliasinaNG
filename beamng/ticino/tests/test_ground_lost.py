"""A terrain window whose file is not whole, or whose ground is not in the game after the swap, is made again (stream.lua
terFault, checkGround): tests/sim_stream.lua with tests/ground_lost.lua."""
import json
import os
import re
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))


@pytest.fixture(scope="module")
def level(tmp_path_factory):
    pytest.importorskip("lupa")
    sys.path.insert(0, HERE)
    from test_ter_pieces import make_level
    root = str(tmp_path_factory.mktemp("ground"))
    make_level(root)
    return root


def drive(root, **env):
    e = dict(os.environ, SETTINGS=json.dumps({"terMode": "window"}), SIMCLOCK="1", DIAG="0", START="-3000,-1000",
             DIR="0.8,0.6", SPEED="120", PROF=os.path.join(HERE, "ground_lost.lua"), **env)
    r = subprocess.run([sys.executable, os.path.join(HERE, "luajit.py"), os.path.join(HERE, "sim_stream.lua"), root, "40"],
                       capture_output=True, text=True, env=e)
    m = re.search(r"ground: (\d+) swaps, (\d+) of a half file, ground (\w+)", r.stdout)
    assert r.returncode == 0 and m, r.stdout[-1500:] + r.stderr[-1500:]
    return int(m[1]), int(m[2]), m[3], r.stdout


def test_whole_windows_are_left_alone(level):
    swaps, half, ground, out = drive(level)
    assert swaps >= 2 and half == 0 and ground == "there" and "made again" not in out


@pytest.mark.parametrize("cut", [1, 2])
def test_half_file_never_reaches_the_terrain(level, cut):
    _, half, ground, out = drive(level, CUT=str(cut))
    assert half == 0 and ground == "there" and "made again" in out


def test_lost_ground_comes_back(level):
    plain = drive(level)[0]
    swaps, _, ground, out = drive(level, LOST="1")
    assert ground == "there" and swaps == plain + 1 and out.count("is not the one of its file") == 1


def test_no_end_of_second_swaps(level):
    plain = drive(level)[0]
    swaps, _, _, out = drive(level, LOST="999")
    assert swaps <= plain + 2 and "left as it is" in out
