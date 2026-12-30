-- The streamer's pauses (a jump, a hop, the free camera away from the car). Alone: the game's own pause. In a BeamMP
-- session that pause would stop every car on this player's screen, the other players' too: there only the player's own
-- car is held (gravity off, velocity zeroed) and the game goes on. After BeamNG.Earth's simhold.lua (MIT, THIRD_PARTY.md).
--
-- M.authority() answers like simTimeAuthority (pause, getPause): the game's own table outside a session.

local M = {}

M.AGAIN_S = 0.2             -- the held car stopped again this often (its engine, a slope, a reset that gives gravity back)

local held = nil            -- { id = the vehicle held, or nil while there is none }
local since = 0

function M.inSession()
  local n = rawget(_G, 'MPCoreNetwork')
  local ok, r = pcall(function() return n and n.isMPSession and n.isMPSession() end)
  return ok and r == true
end

-- Is this vehicle the player's own? (in a session the player may look at another player's car)
function M.own(veh)
  if not M.inSession() then return true end
  local v = rawget(_G, 'MPVehicleGE')
  if not v or not v.isOwn then return true end
  local ok, r = pcall(function() return v.isOwn(veh:getID()) end)
  return not ok or r == true
end

function M.gravity()
  local ce = rawget(_G, 'core_environment')
  local ok, g = pcall(function() return ce.getGravity() end)
  return ok and tonumber(g) or -9.81
end

function M.stopCar(veh)
  veh:queueLuaCommand('obj:setGravity(0)')
  if veh.getRefNodeId and veh.applyClusterVelocityScaleAdd then
    veh:applyClusterVelocityScaleAdd(veh:getRefNodeId(), 0, 0, 0, 0)
  end
end

function M.letGo(veh)
  veh:queueLuaCommand('obj:setGravity(' .. tostring(M.gravity()) .. ')')
end

local function byId(id)
  local get = rawget(_G, 'getObjectByID')
  return id and get and get(id) or nil
end

local function release()
  local veh = held and byId(held.id)
  if veh then M.letGo(veh) end
  held = nil
end

local function hold()
  local veh = rawget(_G, 'getPlayerVehicle') and getPlayerVehicle(0)
  if veh and not M.own(veh) then veh = nil end
  local id = veh and veh:getID()
  if held.id and held.id ~= id then            -- (another car now: the last one goes on)
    local old = byId(held.id)
    if old then M.letGo(old) end
  end
  held.id = id
  if veh then M.stopCar(veh) end
end

local facade = {
  pause = function(on)
    local s = rawget(_G, 'simTimeAuthority')
    if on then
      if not M.inSession() then return s and s.pause(true) end
      held = held or {}
      since = 0
      hold()
      return
    end
    release()
    if s and s.getPause and s.getPause() then s.pause(false) end     -- (paused before the session began)
  end,
  getPause = function()
    if held then return true end
    local s = rawget(_G, 'simTimeAuthority')
    return s and s.getPause and s.getPause() or false
  end,
}

function M.authority()
  if held or M.inSession() then return facade end
  return rawget(_G, 'simTimeAuthority')
end

-- each frame of the streamer
function M.frame(dt)
  if not held then return end
  since = since + (dt or 0)
  if since < M.AGAIN_S then return end
  since = 0
  hold()
end

function M.held() return held ~= nil end
function M.stop() if held then release() end end

return M
