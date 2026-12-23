"""The work of a tile change in slices (objects.SPLIT_MS): retarget_split.lua, which says what it checks.

    python -m pytest tests/test_retarget_split.py          (needs luajit, or pip install lupa)
"""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def test_slices_give_what_one_frame_gives():
    lua = [shutil.which("luajit")] if shutil.which("luajit") else [sys.executable, os.path.join(HERE, "luajit.py")]
    r = subprocess.run(lua + [os.path.join(HERE, "retarget_split.lua")], capture_output=True, text=True)
    assert r.returncode == 0 and "retarget_split: ok" in r.stdout, r.stdout + r.stderr
