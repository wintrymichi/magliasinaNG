"""The collision cells along the way (objects.COL_AHEAD_M): col_ahead.lua, which says what it checks.

    python -m pytest tests/test_col_ahead.py          (needs luajit, or pip install lupa)
"""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def test_cells_near_the_car_are_always_there():
    lua = [shutil.which("luajit")] if shutil.which("luajit") else [sys.executable, os.path.join(HERE, "luajit.py")]
    r = subprocess.run(lua + [os.path.join(HERE, "col_ahead.lua")], capture_output=True, text=True)
    assert r.returncode == 0 and "col_ahead: ok" in r.stdout, r.stdout + r.stderr
