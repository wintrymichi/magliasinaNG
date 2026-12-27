"""A window of terrain made while the Ticino server has not written its blocks is made again when they come (stream.lua
lateGround, holdForBlocks; files.lua lateBlocks): tests/sim_stream.lua with tests/late_blocks.lua, the server of a player's
log of 2026-12-27 (older than the map's window size)."""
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
    root = str(tmp_path_factory.mktemp("late"))
    make_level(root)
    p = os.path.join(root, "levels", "ticino", "stream.json")
    with open(p) as f:
        cfg = json.load(f)
    cfg["zones"] = ["ti_x"]                 # its slice.json is not there: not in mods, so served
    with open(p, "w") as f:
        json.dump(cfg, f)
    return root


def drive(root, SPEED="120", **env):
    e = dict(os.environ, SETTINGS=json.dumps({"terMode": "window"}), SIMCLOCK="1", DIAG="0", LOGI="1", START="-3000,-1000",
             DIR="0.8,0.6", SPEED=SPEED, PROF=os.path.join(HERE, "late_blocks.lua"), **env)
    r = subprocess.run([sys.executable, os.path.join(HERE, "luajit.py"), os.path.join(HERE, "sim_stream.lua"), root, "40"],
                       capture_output=True, text=True, env=e, check=False)
    m = re.search(r"empty rows of each window: ([\d ]*)", r.stdout)
    assert r.returncode == 0 and m, r.stdout[-1500:] + r.stderr[-1500:]
    assert "zone files from the Ticino server" in r.stdout
    return [int(v) for v in m[1].split()], r.stdout


def test_ground_comes_after_the_blocks(level):
    rows, out = drive(level, BLOCKS_AT="5")
    assert rows[0] > 0 and "has no ground in" in out             # the jump did not wait for ever
    assert len(rows) >= 3 and not any(rows[1:]) and "made again" in out
    assert out.count("older than the map") == 1


def test_jump_waits_for_blocks(level):
    rows, out = drive(level, BLOCKS_AT="0")
    assert not any(rows) and "has no ground in" not in out


def test_blocks_that_never_come(level):
    _, out = drive(level, BLOCKS_AT="999")
    assert out.count("made again") == 0


def test_ground_comes_under_a_standing_car(level):
    rows, _ = drive(level, BLOCKS_AT="5", SPEED="0")         # no move of the window helps: only the window made again
    assert len(rows) == 2 and rows[0] > 0 and rows[1] == 0
