"""No collision piece stays in the scene without its cell: col_leak.lua.

    python -m pytest tests/test_col_leak.py          (needs luajit, or pip install lupa)
"""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def test_col_leak():
    lua = [shutil.which("luajit")] if shutil.which("luajit") else [sys.executable, os.path.join(HERE, "luajit.py")]
    r = subprocess.run(lua + [os.path.join(HERE, "col_leak.lua")], capture_output=True, text=True)
    assert r.returncode == 0 and "col leak ok" in r.stdout, r.stdout + r.stderr
