-- The time trials (and the other mission markers) of the Ticino in a BeamMP session. BeamMP's game state is
-- "multiplayer", and the game shows mission markers only in the states of
-- gameplay_playmodeMarkers.validPlaymodeMarkersStates (freeroam, career): "multiplayer" goes into that table while the
-- session lasts, and BeamMP's own state comes back after a mission, which ends in "freeroam". The same as the
-- Malcantone's magliaso/multiplayer.lua (beamng/mod), which looks at that map's levels only.

local M = {}

local added, back = false, false

local function states()
  local pm = rawget(_G, 'gameplay_playmodeMarkers')
  if not pm then
    local ok, v = pcall(function() return extensions and extensions.gameplay_playmodeMarkers end)
    pm = ok and v or nil
  end
  local t = pm and pm.validPlaymodeMarkersStates
  return type(t) == 'table' and t or nil
end

function M.on()
  local t = states()
  if t and t.multiplayer ~= true then
    t.multiplayer, added = true, true
    log('I', 'ticino', 'BeamMP: time trials on')
  end
end

function M.off()
  if not added then return end
  local t = states()
  if t then t.multiplayer = nil end
  added, back = false, false
end

local function missionOver(s) return type(s) == 'table' and s.state == 'freeroam' and s.appLayout == 'freeroam' end

function M.onState(s) back = missionOver(s) end

function M.frame()
  if not back then return end
  back = false
  local g = rawget(_G, 'core_gamestate')
  if g and g.setGameState and missionOver(g.state) then g.setGameState('multiplayer', 'beammp', 'multiplayer') end
end

return M
