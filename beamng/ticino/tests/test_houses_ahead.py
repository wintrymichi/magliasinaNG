"""The houses come before the rest of their ring after a jump (objects.lua HOUSES_AHEAD), under LuaJIT: houses_ahead.lua."""
import os

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))


def test_houses_ahead_lua(monkeypatch):
    pytest.importorskip("lupa")
    from lupa import luajit21
    monkeypatch.chdir(os.path.dirname(HERE))
    luajit21.LuaRuntime().execute(open(os.path.join(HERE, "houses_ahead.lua")).read())
