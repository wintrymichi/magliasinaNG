"""The terrain window at motorway speed (stream.lua WINDOW_FIRST_S, WINDOW_URGENT_S, WINDOW_LATE_S) in tests/sim_stream.lua: with
near objects that never end the window still moves before the car is at its edge, and the only jump is the one of the start."""
import json
import os
import re
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
STRAIGHT = ("-6500,100", "1,0")
DIAGONAL = ("-6500,-4000", "0.70710678,0.70710678")
OBJECTS = 300               # a tile, each its own shape: more than the streamer makes while a car at 250 km/h crosses a tile
SHAPE_BYTES = 300_000       # 3.3 ms of engine each (COST)
METRES = 4000               # ten tiles


@pytest.fixture(scope="module")
def level(tmp_path_factory):
    pytest.importorskip("lupa")
    sys.path.insert(0, HERE)
    from test_ter_pieces import make_level
    root = str(tmp_path_factory.mktemp("speed"))
    make_level(root)
    lv = os.path.join(root, "levels", "ticino")
    p = os.path.join(lv, "stream.json")
    with open(p) as f:
        cfg = json.load(f)
    side, (ox, oy) = cfg["cell"] * cfg["square"], cfg["origin"]
    n = cfg["block"] * cfg["blocksPerSide"] // cfg["cell"]
    os.makedirs(os.path.join(lv, "tiles"))
    with open(os.path.join(root, "cost.tsv"), "w") as cost:
        for cy in range(n):
            for cx in range(n):
                objs = []
                for i in range(OBJECTS):
                    shape = f"/levels/ticino/art/shapes/s_{cx}_{cy}_{i}.dae"
                    objs.append({"class": "TSStatic", "shapeName": shape, "collisionType": "None", "g": "buildings", "r": 1,
                                 "p": [ox + (cx + (i % 20 + 0.5) / 20) * side, oy + (cy + (i // 20 + 0.5) / 20) * side, 300]})
                    cost.write(f"{shape}\t{SHAPE_BYTES}\n")
                with open(os.path.join(lv, "tiles", f"o_{cx}_{cy}.json"), "w") as f:
                    json.dump(objs, f, separators=(",", ":"))
                cfg["tiles"][f"{cx}_{cy}"] = len(objs)
    with open(p, "w") as f:
        json.dump(cfg, f)
    return root


def drive(root, kmh, way, stream=None):
    """Jumps, moves, paused frames after the start, the output."""
    e = dict(os.environ, SETTINGS=json.dumps({"stream": stream or {}}), SIMCLOCK="1", DIAG="0", LOGI="1", START=way[0],
             DIR=way[1], SPEED=str(kmh), COST=os.path.join(root, "cost.tsv"), COST_SLOW="1e9")
    r = subprocess.run([sys.executable, os.path.join(HERE, "luajit.py"), os.path.join(HERE, "sim_stream.lua"), root,
                        str(METRES / (kmh / 3.6))], capture_output=True, text=True, env=e, check=False)
    out = r.stdout
    assert r.returncode == 0, out[-1500:] + r.stderr[-1500:]
    # (with COST_SLOW out of reach the sim prints a frame only when the pause begins or ends)
    states = [", paused" in s for s in re.findall(r"^[\d.]+ s \(.*?\): frame \d+ ms.*$", out, re.MULTILINE)]
    assert False in states, out[-1500:]
    pauses = sum(states[states.index(False):])
    return out.count("jump to ("), out.count("move: window at"), pauses, out


@pytest.mark.parametrize("way", [STRAIGHT, DIAGONAL], ids=["straight", "diagonal"])
@pytest.mark.parametrize("kmh", [250, 350])
def test_moves_without_a_jump(level, kmh, way):
    jumps, moves, pauses, out = drive(level, kmh, way)
    assert jumps == 1 and moves >= 3 and pauses == 0, out[-3000:]


@pytest.mark.parametrize("way", [STRAIGHT, DIAGONAL], ids=["straight", "diagonal"])
def test_objects_first_jumps(level, way):
    """The old order, on the same drive: the near objects never end and the car gets to the edge of the window."""
    jumps, _, pauses, out = drive(level, 250, way, {"WINDOW_FIRST_S": 0})
    assert jumps > 1 and pauses > 0, out[-3000:]


@pytest.mark.parametrize("kmh", [250, 350])
def test_late_window_in_one_frame(level, kmh):
    late = {"WINDOW_FIRST_S": 0.6, "WINDOW_URGENT_S": 0.6, "WINDOW_LATE_S": 0.6}
    jumps, moves, pauses, out = drive(level, kmh, STRAIGHT, late)
    assert "the window moved" in out and jumps == 1 and moves >= 3 and pauses == 0, out[-3000:]


def test_a_slow_frame_is_no_hop(level, monkeypatch):
    """One frame of 0.7 s at 250 km/h moves the car 49 m: more than HOP_M, but it drove there."""
    monkeypatch.setenv("HITCH", "3,700")
    _, _, pauses, out = drive(level, 250, STRAIGHT)
    assert "slow frame 7" in out and "the car moved" not in out and pauses == 0, out[-3000:]
