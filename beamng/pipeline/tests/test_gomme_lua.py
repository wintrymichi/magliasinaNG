"""The mod's Lua that keeps tyres from bursting (mod/lua/.../magliaso/gomme.lua) against a small fake of the game."""
import os

import pytest

lupa = pytest.importorskip("lupa")
try:
    from lupa.luajit21 import LuaRuntime
except ImportError:
    LuaRuntime = pytest.importorskip("lupa.luajit20").LuaRuntime

MOD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "mod", "lua")


def run(lua, rel):
    with open(os.path.join(MOD, rel), encoding="utf-8") as f:
        return lua.execute(f.read())


def test_the_rubber_does_not_break_and_a_broken_rim_is_no_puncture():
    lua = LuaRuntime()
    lua.execute("""
      set, calls, flat, broken = {}, 0, 0, 0
      beamstate = {beamBroken = function(id)          -- as the game's: a beam of a wheel is a puncture
        local b
        for _, o in pairs(v.data.beams) do if o.cid == id then b = o end end
        broken = broken + 1
        if b.wheelID or b.pressureGroupId then flat = flat + 1 end
      end}
      obj = {setBeamStrength = function(_, cid, s) set[cid] = s; calls = calls + 1 end}
      v = {data = {wheels = {[0] = {treadNodes = {10, 11}}}, beams = {
        {cid = 1, id1 = 10, id2 = 11, wheelID = 0},     -- tread
        {cid = 2, id1 = 5, id2 = 10, wheelID = 0},      -- side: rim to tread
        {cid = 3, id1 = 5, id2 = 6, wheelID = 0},       -- rim
        {cid = 4, id1 = 1, id2 = 10}}}}                 -- no part of the wheel""")
    m = run(lua, "vehicle/extensions/magliaso/gomme.lua")
    m.onExtensionLoaded()
    assert dict(lua.globals().set) == {1: float("inf"), 2: float("inf")}
    m.onReset()
    assert lua.globals().calls == 4
    lua.globals().beamstate.beamBroken(3, 0)                         # a rim that breaks: no puncture, and it is still the wheel's
    assert (lua.globals().broken, lua.globals().flat) == (1, 0)
    assert lua.eval("v.data.beams[3].wheelID") == 0
    m.onExtensionUnloaded()
    lua.globals().beamstate.beamBroken(3, 0)
    assert lua.globals().flat == 1


@pytest.mark.parametrize("level,on", [("/levels/magliaso_pura/main.level.json", True), ("/levels/ticino/info.json", True),
                                      ("/levels/magliasina_crono_astano/main.level.json", True),
                                      ("/levels/italy/main.level.json", False), ("", False)])
def test_only_on_our_maps(level, on):
    lua = LuaRuntime()
    lua.execute("""
      sent = {}
      local car = {queueLuaCommand = function(_, s) sent[#sent + 1] = s end}
      be = {getObjectCount = function() return 2 end, getObject = function() return car end}
      function getObjectByID() return car end""")
    lua.globals().getMissionFilename = lambda: level
    m = run(lua, "ge/extensions/magliaso/gomme.lua")
    m.onClientPostStartMission()
    m.onVehicleSpawned(7)
    assert len(lua.globals().sent) == (3 if on else 0)
