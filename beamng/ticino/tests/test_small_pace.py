"""The pacing fields of the small jobs (lamps, traffic light heads, sounds, ready.json) under LuaJIT: small_pace.lua."""
import os

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))


def test_small_pace_lua(monkeypatch):
    pytest.importorskip("lupa")
    from lupa import luajit21
    monkeypatch.chdir(os.path.dirname(HERE))
    luajit21.LuaRuntime().execute(open(os.path.join(HERE, "small_pace.lua")).read())
