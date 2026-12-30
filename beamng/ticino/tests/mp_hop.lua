-- hop.lua in a BeamMP session: the streamer must never pause the game, only hold our own car (gravity 0: the sim's car
-- stands), and the ground it tells ticino_mp of (stream.solid) must be the one of the physics.
local sim = getPlayerVehicle            -- (the sim's own, before hop.lua's)
dofile((os.getenv('PROF'):gsub('mp_hop', 'hop')))
MPCoreNetwork = { isMPSession = function() return true end }
MPVehicleGE = { isOwn = function(id) return id == 7 end }
local simPause, held, holds = simTimeAuthority.pause, false, 0
simTimeAuthority = { pause = function(p) if p then error('the game was paused in a session') end end, getPause = function() return false end }
local base = getPlayerVehicle
local last, at
function getPlayerVehicle()
  -- (hop.lua counts a frame at every call: once for every place of the car, or our own look at the car we are about to
  -- hold would count as a frame driven with no ground)
  local p = sim():getPosition()
  if last and at == p.x .. ' ' .. p.y then return last end
  at = p.x .. ' ' .. p.y
  local o = base()
  function o:getID() return 7 end
  function o:queueLuaCommand(c)
    local g = tonumber(c:match('^obj:setGravity%((.-)%)$'))
    if held ~= (g == 0) then held = g == 0; simPause(held); if held then holds = holds + 1 end end
  end
  last = o
  return o
end
function getObjectByID(id) return id == 7 and (last or getPlayerVehicle()) or nil end
local report = FARPROF
function FARPROF()
  local s = require('ticino/stream')
  local x, y = s.place()
  assert(s.running() and s.ready() and s.solid(x, y), 'the ground under the car')
  assert(not s.solid(x + 330, y) and s.inWindow(x + 330, y, 0), 'a cell of the level that is not made is not solid')
  assert(not s.inWindow(x + 5000, y, 0) and not s.solid(x + 5000, y), 'outside the window')
  assert(not held and holds >= 2, 'held at the start and at the teleport, let go after')
  return report()
end
