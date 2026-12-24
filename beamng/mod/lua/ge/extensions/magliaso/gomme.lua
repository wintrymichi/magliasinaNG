-- MagliasinaNG: no burst tyres on our maps (issue #15; michi 2026-12-24: "si può disattivare il fatto che le gomme si
-- bucano? solo quello"). Loaded by scripts/magliaso_gomme/modScript.lua.
-- It loads lua/vehicle/extensions/magliaso/gomme.lua into every vehicle that spawns on one of LEVELS, the traffic and the
-- other players' cars included. On other maps it does nothing, and the vehicles of our map go away with the map.
local M = {}

local LEVELS = {"^magliaso_pura$", "^magliasina_", "^ticino$"}

local function ours()
  local level = getMissionFilename and tostring(getMissionFilename() or ""):lower():match("/?levels/([^/]+)/")
  for _, p in ipairs(LEVELS) do
    if level and level:find(p) then return true end
  end
  return false
end

local function protect(veh)
  if veh and ours() then veh:queueLuaCommand('extensions.load("magliaso_gomme")') end
end

local function all()
  if not ours() then return end
  for i = 0, be:getObjectCount() - 1 do protect(be:getObject(i)) end
end

M.onVehicleSpawned = function(id) protect(getObjectByID(id)) end
M.onClientPostStartMission = all             -- (a car can be there before the level's name is)
M.onExtensionLoaded = all

return M
