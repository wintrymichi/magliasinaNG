"""Tests of magliaso_multiplayer (lua/ge/extensions/magliaso/multiplayer.lua) in LuaJIT 2.1 (the game's Lua) with a
made-up core_gamestate, gameplay_playmodeMarkers (isStateWithPlaymodeMarkers as in the game, 0.41) and MPCoreNetwork.
What the model holds (game Lua 0.41 and BeamMP v4.23.2, read 2026-12-22, docs/lezioni/gare_e_classifiche.md):
  * BeamMP sets the state 'multiplayer' / layout 'beammp' after the map loads and hooks onBeamMPPostJoin;
  * mission markers exist only in the states of validPlaymodeMarkersStates ({freeroam, career});
  * a mission that ends sets the state 'freeroam' / layout 'freeroam' (missionManager taskStopFadeStep).
Run: python -m pip install lupa; python beamng/mod/tests/test_multiplayer_lua.py"""
import os
import sys
from lupa import luajit21 as L

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "lua", "ge", "extensions", "magliaso", "multiplayer.lua")

HARNESS = r'''
logs = {}
function log(l, t, m) logs[#logs+1] = m end
mission = "/levels/magliaso_pura/main.level.json"
function getMissionFilename() return mission end
mp = false
MPCoreNetwork = { isMPSession = function() return mp end }
hooks = {}
core_gamestate = { state = {} }
function core_gamestate.setGameState(s, a, m)
  core_gamestate.state = { state = s or core_gamestate.state.state, appLayout = a or core_gamestate.state.appLayout,
                           menuItems = m or core_gamestate.state.menuItems }
  if ext and ext.onGameStateUpdate then ext.onGameStateUpdate(core_gamestate.state) end
end
local pm = { validPlaymodeMarkersStates = { freeroam = true, career = true } }
function pm.isStateWithPlaymodeMarkers()
  return core_gamestate.state and pm.validPlaymodeMarkersStates[core_gamestate.state.state] == true
end
extensions = { gameplay_playmodeMarkers = pm }
function reloadMarkers()   -- the game reloads the extension: a new table
  pm.validPlaymodeMarkersStates = { freeroam = true, career = true }
end
function markersOn() return pm.isStateWithPlaymodeMarkers() end
-- BeamMP joining: the level loads in freeroam, then runPostJoin
function join()
  mp = true
  core_gamestate.setGameState('freeroam', 'freeroam', 'freeroam')
  core_gamestate.setGameState('multiplayer', 'beammp', 'multiplayer')
  ext.onBeamMPPostJoin()
end
function frames(n) for i = 1, n do ext.onUpdate(0.25) end end
'''


def fresh():
    lua = L.LuaRuntime(unpack_returned_tuples=True)
    lua.execute(HARNESS)
    src = open(SRC, encoding="utf-8").read()
    lua.globals().ext = lua.execute(src)
    return lua


def ev(lua, code):
    return lua.eval(code)


def test_single_player_untouched():
    lua = fresh()
    lua.execute("core_gamestate.setGameState('freeroam','freeroam','freeroam'); ext.onExtensionLoaded(); frames(8)")
    assert ev(lua, "markersOn()") is True
    assert ev(lua, "extensions.gameplay_playmodeMarkers.validPlaymodeMarkersStates.multiplayer") is None


def test_beammp_without_fix_has_no_markers():
    lua = fresh()
    lua.execute("ext = {}; join = function() mp = true; core_gamestate.setGameState('multiplayer','beammp','multiplayer') end; join()")
    assert ev(lua, "markersOn()") is False      # the bug as the game has it


def test_markers_on_in_session():
    lua = fresh()
    lua.execute("join(); frames(2)")
    assert ev(lua, "core_gamestate.state.state") == "multiplayer"
    assert ev(lua, "markersOn()") is True


def test_mission_end_gives_beammp_state_back():
    lua = fresh()
    lua.execute("join(); frames(2); core_gamestate.setGameState('freeroam','freeroam')")
    assert ev(lua, "core_gamestate.state.state") == "freeroam"   # not inside the game's own hook
    lua.execute("frames(1)")
    assert ev(lua, "core_gamestate.state.state") == "multiplayer"
    assert ev(lua, "core_gamestate.state.appLayout") == "beammp"
    assert ev(lua, "markersOn()") is True


def test_other_layouts_left_alone():
    lua = fresh()
    lua.execute("join(); frames(2); core_gamestate.setGameState('freeroam','driftMission'); frames(3)")
    assert ev(lua, "core_gamestate.state.appLayout") == "driftMission"


def test_other_level_untouched():
    lua = fresh()
    lua.execute("mission = '/levels/italy/main.level.json'; join(); frames(8)")
    assert ev(lua, "markersOn()") is False
    lua.execute("core_gamestate.setGameState('freeroam','freeroam'); frames(2)")
    assert ev(lua, "core_gamestate.state.state") == "freeroam"


def test_hill_climb_level():
    lua = fresh()
    lua.execute("mission = '/levels/magliasina_cronoscalata/main.level.json'; join(); frames(2)")
    assert ev(lua, "markersOn()") is True


def test_race_levels():
    for lvl in ("magliasina_crono_penudria", "magliasina_crono_astano", "magliasina_crono_villaggi",
                "magliasina_rally_aranno", "magliasina_cronoscalata"):
        lua = fresh()
        lua.execute("mission = 'levels/%s/main.level.json'; join(); frames(2)" % lvl)
        assert ev(lua, "markersOn()") is True, lvl


def test_similar_names_untouched():
    for path in ("/levels/italy_magliasina_x/main.level.json", "/levels/magliaso_pura_old/main.level.json",
                 "/mods/levels/magliasina_x/main.level.json"):
        lua = fresh()
        lua.execute("mission = '%s'; join(); frames(2)" % path)
        assert ev(lua, "markersOn()") is False, path


def test_reloaded_markers_table():
    lua = fresh()
    lua.execute("join(); frames(2); reloadMarkers()")
    assert ev(lua, "markersOn()") is False
    lua.execute("frames(4)")
    assert ev(lua, "markersOn()") is True


def test_leave_restores_table():
    lua = fresh()
    lua.execute("join(); frames(2); mp = false; ext.onBeamMPServerLeave(); "
                "core_gamestate.setGameState('freeroam','freeroam','freeroam'); frames(4)")
    assert ev(lua, "extensions.gameplay_playmodeMarkers.validPlaymodeMarkersStates.multiplayer") is None
    assert ev(lua, "core_gamestate.state.state") == "freeroam"


def test_session_dropped_without_hook():
    lua = fresh()
    lua.execute("join(); frames(2); mp = false; frames(1); core_gamestate.setGameState('freeroam','freeroam'); frames(2)")
    assert ev(lua, "core_gamestate.state.state") == "freeroam"
    assert ev(lua, "extensions.gameplay_playmodeMarkers.validPlaymodeMarkersStates.multiplayer") is None


def test_lua_reload_mid_session():
    lua = fresh()
    lua.execute("mp = true; core_gamestate.setGameState('multiplayer','beammp','multiplayer'); ext.onExtensionLoaded(); frames(1)")
    assert ev(lua, "markersOn()") is True


def test_no_markers_extension_yet():
    lua = fresh()
    lua.execute("saved = extensions.gameplay_playmodeMarkers; extensions.gameplay_playmodeMarkers = nil; join(); frames(2)")
    lua.execute("extensions.gameplay_playmodeMarkers = saved; frames(4)")
    assert ev(lua, "markersOn()") is True


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print("ok", name)
    print(n, "tests passed")
    sys.exit(0)
