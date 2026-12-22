-- MagliasinaNG: the map's time trials (and every other mission marker) in a BeamMP session.
-- Part of the mod; loaded by scripts/magliaso_multiplayer/modScript.lua. Does nothing outside BeamMP or on other levels.
--
-- Why the time trials are off in BeamMP (read in the game's Lua, 0.41, and BeamMP v4.23.2, 2026-12-22):
--   * once the map is loaded, BeamMP sets the game state to "multiplayer" (MPCoreNetwork runPostJoin:
--     core_gamestate.setGameState('multiplayer', 'beammp', 'multiplayer'));
--   * the game draws mission markers, lets the player enter a mission and lists missions on the big map only in the
--     states of gameplay_playmodeMarkers.validPlaymodeMarkersStates = {freeroam, career}
--     (isStateWithPlaymodeMarkers, used by markerInteraction, missionScreen, bigMapPoiProvider and the minimap).
--     BeamMP itself has no code about missions: nothing else turns them off.
-- What this does, only in a BeamMP session on our levels (magliaso_pura, magliasina_*):
--   * adds "multiplayer" to validPlaymodeMarkersStates (the table's own comment: "this can be adjusted to allow other
--     states to have playmode markers"), so the start markers, the mission screen and the big map entries come back;
--   * when a mission ends the game sets the state back to freeroam (missionManager taskStopFadeStep:
--     setGameState("freeroam", "freeroam")): that would leave BeamMP's UI (chat, players list, its app layout). Once
--     BeamMP's session has started (hook onBeamMPPostJoin) we put BeamMP's own state back the frame after.
-- The table entry is taken out again when the session or the level ends, so other maps and single player are as before.
local M = {}

-- the full map and every race level cut out of it (launcher 1.9: magliasina_cronoscalata, magliasina_crono_*,
-- magliasina_rally_*): all their folder names start with magliasina_
local LEVELS = { "^/?levels/magliaso_pura/", "^/?levels/magliasina_[%w_]+/" }
local TAG = "magliaso_multiplayer"
local CHECK_S = 1                -- seconds between two checks that the table entry is still there (a Lua reload)

local joined = false             -- BeamMP's session started on one of our levels (onBeamMPPostJoin)
local added = false              -- we put "multiplayer" in validPlaymodeMarkersStates
local restoreDue = false         -- the game went back to the freeroam state: give BeamMP its state back
local since = 0

local function inSession()
  local ok, r = pcall(function() return MPCoreNetwork and MPCoreNetwork.isMPSession and MPCoreNetwork.isMPSession() end)
  return ok and r == true
end

local function ourLevel()
  local f = getMissionFilename and getMissionFilename() or ""
  if type(f) ~= "string" then return false end
  for _, l in ipairs(LEVELS) do
    if f:find(l) then return true end
  end
  return false
end

local function markers() return extensions and extensions.gameplay_playmodeMarkers or nil end

local function allow()
  local pm = markers()
  local t = pm and pm.validPlaymodeMarkersStates
  if type(t) ~= "table" then return end
  if t.multiplayer ~= true then
    t.multiplayer = true
    added = true
    log("I", TAG, "time trials on in the BeamMP session (multiplayer added to validPlaymodeMarkersStates)")
  end
end

local function disallow()
  if not added then return end
  local pm = markers()
  local t = pm and pm.validPlaymodeMarkersStates
  if type(t) == "table" then t.multiplayer = nil end
  added = false
  log("I", TAG, "time trial markers back to the game's own states")
end

local function state()
  local s = core_gamestate and core_gamestate.state
  return type(s) == "table" and s or {}
end

local function stop()
  joined, restoreDue = false, false
  disallow()
end

local function start()
  if not (inSession() and ourLevel()) then return end
  joined = true
  allow()
end

M.onBeamMPPostJoin = start

-- every change of game state comes here (core_gamestate sendGameState)
M.onGameStateUpdate = function(s)
  if not joined then return end
  if type(s) == "table" and s.state == "multiplayer" then allow() end
  if type(s) == "table" and s.state == "freeroam" and s.appLayout == "freeroam" then restoreDue = true end
end

M.onUpdate = function(dtReal)
  if not joined then return end
  if not inSession() then stop() return end
  if restoreDue then
    restoreDue = false
    local s = state()
    if s.state == "freeroam" and s.appLayout == "freeroam" then
      log("I", TAG, "mission over: BeamMP's game state back (multiplayer)")
      core_gamestate.setGameState("multiplayer", "beammp", "multiplayer")
    end
  end
  since = since + (dtReal or 0)
  if since >= CHECK_S then
    since = 0
    allow()                       -- gameplay_playmodeMarkers reloaded: its table is new
  end
end

M.onBeamMPServerLeave = stop
M.onClientEndMission = stop

M.onExtensionLoaded = function()
  -- a Lua reload in the middle of a session: BeamMP's state is already set
  if inSession() and ourLevel() and state().state == "multiplayer" then start() end
end

M.onExtensionUnloaded = disallow

return M
