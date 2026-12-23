"""The street lamps' lights of the streamed level: lamps.lua and objects.lua under LuaJIT with stubs of the game."""
import os

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))


def test_lamps_lua(monkeypatch):
    pytest.importorskip("lupa")
    from lupa import luajit21
    monkeypatch.chdir(os.path.dirname(HERE))
    luajit21.LuaRuntime().execute(open(os.path.join(HERE, "lamps_test.lua")).read())
