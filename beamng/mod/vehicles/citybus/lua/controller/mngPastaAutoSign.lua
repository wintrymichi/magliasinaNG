local M = {}
M.type = "auxilliary"
M.defaultOrder = 1100
local pending = 0.65
local htmlTexture = require("htmlTexture")
local function init()
  pending = 0.65
end
local function updateGFX(dt)
  if pending == nil then return end
  pending = pending - dt
  if pending <= 0 then
    pending = nil
    htmlTexture.call("@busDestinationDsp", "update", {direction = "FUORI SERVIZIO", routeID = ""})
  end
end
M.init = init
M.updateGFX = updateGFX
return M
