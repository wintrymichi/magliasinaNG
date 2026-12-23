"""The forest passes prepared ahead (forest.PREPARE): forest_steps.lua, which says what it checks.

    python -m pytest tests/test_forest_steps.py          (needs luajit, or pip install lupa)
"""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def test_the_same_forest_with_shorter_passes():
    lua = [shutil.which("luajit")] if shutil.which("luajit") else [sys.executable, os.path.join(HERE, "luajit.py")]
    r = subprocess.run(lua + [os.path.join(HERE, "forest_steps.lua")], capture_output=True, text=True)
    assert r.returncode == 0 and "forest steps ok" in r.stdout, r.stdout + r.stderr
