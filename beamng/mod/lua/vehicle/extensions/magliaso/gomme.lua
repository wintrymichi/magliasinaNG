-- MagliasinaNG: the tyres of this vehicle do not burst (issue #15). Loaded into every vehicle by the game-engine extension
-- of the same name (lua/ge/extensions/magliaso/gomme.lua), on our maps only.
--
-- The game lets a tyre go flat as soon as one beam of the wheel breaks (lua/vehicle/beamstate.lua, beamBroken ->
-- deflateTire), and a 3 cm step taken sideways at 80 km/h is enough. Here the beams of the rubber get no breaking
-- strength. Nothing else changes: the tyre still deforms, slips and wears its rim, a rim or a suspension still breaks (a
-- wheel whose rim breaks loses its air as before), and so do spike strips and fires, which deflate it directly.
local M = {}

-- every beam with an end on the tread is rubber; those of the rim have none
local function rubber()
  local wheels, beams = {}, {}
  for id, w in pairs(v.data.wheels or {}) do
    local nodes = {}
    for _, n in pairs(w.treadNodes or {}) do nodes[type(n) == "table" and n.cid or n] = true end
    wheels[id] = nodes
  end
  for _, b in pairs(v.data.beams or {}) do
    local nodes = b.wheelID and wheels[b.wheelID]
    if nodes and (nodes[b.id1] or nodes[b.id2]) then beams[#beams + 1] = b.cid end
  end
  return beams
end

local cids

local function apply()
  cids = cids or rubber()
  for _, cid in ipairs(cids) do obj:setBeamStrength(cid, math.huge) end
  return #cids
end

M.onExtensionLoaded = function() apply() end
M.onReset = function() apply() end           -- (a reset puts the strengths of the jbeam back)
M.apply = apply

return M
