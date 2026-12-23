"""The start's warm-up of the other ways of drawing (texwarm.PATH_*, KEEP_MORE): warm_kinds.lua says what
it checks.

    python -m pytest tests/test_warm_kinds.py          (needs luajit, or pip install lupa)
"""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def test_other_ways_of_drawing_come_after_the_quads_and_go():
    lua = [shutil.which("luajit")] if shutil.which("luajit") else [sys.executable, os.path.join(HERE, "luajit.py")]
    r = subprocess.run(lua + [os.path.join(HERE, "warm_kinds.lua")], capture_output=True, text=True, check=False)
    assert r.returncode == 0 and "warm_kinds: ok" in r.stdout, r.stdout + r.stderr
