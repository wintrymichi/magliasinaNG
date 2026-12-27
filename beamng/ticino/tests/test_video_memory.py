"""The preset by the graphics card's memory (stream.lua choosePreset), under LuaJIT: video_memory.lua."""
import os
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))


def test_video_memory_lua(monkeypatch):
    pytest.importorskip("lupa")
    from lupa import luajit21
    monkeypatch.chdir(os.path.dirname(HERE))
    luajit21.LuaRuntime().execute(open(os.path.join(HERE, "video_memory.lua")).read())


@pytest.mark.parametrize("gpu, preset, full", [("12,6", "standard", False), ("12,11", "standard", True), ("8,7.5", "light", True), ("4,3", "compact", False)])
def test_drive(tmp_path, gpu, preset, full):
    pytest.importorskip("lupa")
    from test_ter_pieces import make_level
    make_level(str(tmp_path))
    e = dict(os.environ, GPU=gpu, LOGI="1", DIAG="0", START="-3000,-1000", DIR="0.8,0.6", SPEED="36", SETTINGS="{}")
    r = subprocess.run([sys.executable, os.path.join(HERE, "luajit.py"), os.path.join(HERE, "sim_stream.lua"), str(tmp_path), "25"],
                       capture_output=True, text=True, env=e)
    assert r.returncode == 0, r.stdout[-1500:] + r.stderr[-1500:]
    assert f"settings: preset {preset} (graphics card with" in r.stdout
    assert r.stdout.count("video memory nearly full") == (1 if full else 0)
    assert r.stdout.count("card read") == 1                  # ~125 ms a call in the game: never while driving
