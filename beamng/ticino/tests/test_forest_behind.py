"""The trees left behind on a long fast drive (forest.GONE_MAX, POOL_SHARE): forest_behind.lua, which says what it checks.

    python -m pytest tests/test_forest_behind.py          (needs luajit, or pip install lupa)
"""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def test_no_forest_made_on_a_long_drive():
    lua = [shutil.which("luajit")] if shutil.which("luajit") else [sys.executable, os.path.join(HERE, "luajit.py")]
    r = subprocess.run(lua + [os.path.join(HERE, "forest_behind.lua")], capture_output=True, text=True, check=False)
    assert r.returncode == 0 and "forest behind ok" in r.stdout, r.stdout + r.stderr
