"""The collision cells along the way (objects.COL_AHEAD_M) in the worst cases: col_ahead_edge.lua, which says what it does.

    python -m pytest tests/test_col_ahead_edge.py          (needs luajit, or pip install lupa)
"""
import os
import re
import shutil
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
OBJECTS = os.path.join(HERE, "..", "mod", "lua", "ge", "extensions", "ticino", "objects.lua")
# the cases in which a new set takes longer to make than the car to reach it
LATE = ("straight 33 m/s, dense", "straight 250 km/h")


@pytest.fixture(scope="module")
def out():
    lua = [shutil.which("luajit")] if shutil.which("luajit") else [sys.executable, os.path.join(HERE, "luajit.py")]
    r = subprocess.run(lua + [os.path.join(HERE, "col_ahead_edge.lua")], capture_output=True, text=True,
                       env={**os.environ, "STRICT": "0"})
    assert r.returncode == 0 and "col_ahead_edge: " in r.stdout, r.stdout + r.stderr
    return r.stdout


def bad(out):
    return re.findall(r"^BAD  (.*)$", out, re.M)


def test_no_worse_than_the_square(out):
    assert not [b for b in bad(out) if not b.startswith(LATE)], out


def test_the_car_never_catches_up_with_the_missing_cells(out):
    if "COL_HURRY_M" not in open(OBJECTS, encoding="utf-8").read():
        pytest.xfail("known: the rebuild waits for the whole new set (COL_AHEAD_M stays off until it is fixed)")
    assert not [b for b in bad(out) if b.startswith(LATE)], out
