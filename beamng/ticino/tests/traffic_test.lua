-- ticino/traffic.lua and magliaso/traffico.lua under LuaJIT, on made-up squares and stand-ins of the game's modules.
-- With the global GAMEMAP (the path of the game's own map.lua, never in the repository) its map.reset takes the nodes.
package.path = 'mod/lua/ge/extensions/?.lua;../mod/lua/ge/extensions/?.lua;' .. package.path
local V = {}
V.__index = V
function vec3(x, y, z) return setmetatable({ x = x, y = y, z = z }, V) end
V.__add = function(a, b) return vec3(a.x + b.x, a.y + b.y, a.z + b.z) end
V.__sub = function(a, b) return vec3(a.x - b.x, a.y - b.y, a.z - b.z) end
V.__mul = function(a, k) return vec3(a.x * k, a.y * k, a.z * k) end
function V:length() return math.sqrt(self.x ^ 2 + self.y ^ 2 + self.z ^ 2) end
function V:dot(b) return self.x * b.x + self.y * b.y + self.z * b.z end
if not table.clear then table.clear = require('table.clear') end

local errors = {}
function log(l, _, m) if l == 'E' or l == 'W' then errors[#errors + 1] = m end end
local FILES = FILES                             -- path -> text (test_traffic.py)
FS = { fileExists = function(_, p) return FILES[p] ~= nil end }
function readFile(p) return FILES[p] end
local hooks, told, sent = {}, 0, {}
guihooks = { trigger = function(n) hooks[#hooks + 1] = n end }
settings = { getValue = function() return true end }
local objs, me = {}, 1
be = { getPlayerVehicleID = function() return me end, queueAllObjectLua = function(_, s) told = told + 1 end }
function getObjectByID(i) return objs[i] end
local function car(id, x, y, z, vx, vy)
  local o = { p = vec3(x, y, z or 0), v = vec3(vx or 0, vy or 0, 0), f = vec3(1, 0, 0), cmd = {} }
  function o:getPosition() return self.p end
  function o:getVelocity() return self.v end
  function o:getDirectionVector() local l = self.v:length() return l > 0.1 and self.v * (1 / l) or self.f end
  function o:getActive() return true end
  function o:isPlayerControlled() return self.player end
  function o:queueLuaCommand(s) self.cmd[#self.cmd + 1] = s end
  objs[id] = o
  return o
end
core_camera = { getPosition = function() return objs[1].p end, getForward = function() return vec3(1, 0, 0) end }

-- the map: the nodes as they are given, one-sided links as the game makes them
local M_ = { nodes = {} }
local resets = 0
map = { getMap = function() return M_ end }
function map.reset(nodes)
  resets = resets + 1
  M_ = { nodes = nodes or {} }
  for id, n in pairs(M_.nodes) do
    for o, l in pairs(n.links) do if l.inNode ~= id and l.oneWay then n.links[o] = nil end end
  end
  guihooks.trigger('NavigationMapChanged')
  ticino_traffic.onNavgraphReloaded()
end
function map.getGraphpath()
  local g = {}
  for id, n in pairs(M_.nodes) do for o, l in pairs(n.links) do
    g[id], g[o] = g[id] or {}, g[o] or {}
    g[id][o], g[o][id] = l, l
  end end
  return { graph = g }
end
function map.findClosestRoad(p)
  local best, a, b
  for id, n in pairs(M_.nodes) do for o in pairs(n.links) do
    local q = M_.nodes[o].pos - n.pos
    local t = math.max(0, math.min(1, (p - n.pos):dot(q) / q:dot(q)))
    local d = (p - (n.pos + q * t)):length()
    if not best or d < best then best, a, b = d, id, o end
  end end
  return a, b, best
end

-- the traffic: respawns are only written down
local T, state = {}, 'off'
gameplay_traffic = { getState = function() return state end, getTrafficData = function() return T end,
  setupTraffic = function(n, o) sent.setup, state = { n, o.police }, 'on' return true end,
  forceTeleport = function(id, p, d, lo, hi) sent[id] = { p.x, p.y, d.x, d.y, lo, hi } end }

-- the streamer: a window of 1536 m, coming = the next one
local W, coming, jump, solid = { 0, -768, 1536, 768 }, nil, false, true
ticino_stream = { ground = function() return W, coming, jump end, inCalmFrame = function(f) f() return true end }
package.loaded['ticino/objects'] = { colSolid = function() return solid end }
core_terrain = { getTerrainHeight = function(p) return (p.x > 700 and p.x < 800) and -20 or 0 end }  -- a bridge at 750

ticino_traffic = require('ticino/traffic')
magliaso_traffico = require('magliaso/traffico')
local A, B = ticino_traffic, magliaso_traffico
local function run(s) for _ = 1, math.ceil(s * 20) do A.onUpdate(0.05, 0.05) B.onUpdate(0.05, 0.05) end end
local function count() local n = 0 for _ in pairs(M_.nodes) do n = n + 1 end return n end

-- 1. the choice waits for the first map, and comes back as it was
car(1, 700, 0)
local o = { trafficMode = 'enabled', trafficAmount = 5, trafficPolice = 'enabled', trafficParked = 'disabled' }
freeroam_freeroam = { spawningOptionsHelper = o }
local path = '/levels/ticino/info.json'
A.onClientPreStartMission(path)
assert(o.trafficMode == 'disabled' and not sent.setup)
map.reset()                                                 -- stream.lua empties the map
A.onClientPostStartMission(path)
B.onClientPostStartMission(path)
jump = true
run(0.1)
assert(resets == 2 and not sent.setup, 'made in the pause of the jump, no traffic yet')
jump = false
run(0.1)
assert(sent.setup[1] == 5 and sent.setup[2] == true and o.trafficMode == 'enabled')
-- all of the roads inside the ground less 60 m, no big map message, one table of nodes
for _, n in pairs(M_.nodes) do assert(n.pos.x >= 60 and n.pos.x <= 1476 and math.abs(n.pos.y) <= 708) end
assert(count() > 20 and #hooks == 1, #hooks)
local nodes = M_.nodes
run(1)
assert(resets == 2, 'no more maps while nothing changes')

-- 2. the ground moves: the nodes are ready before, the map follows in the first frame
coming = { 768, -768, 2304, 768 }
run(0.5)
W, coming = coming, nil
A.onUpdate(0.05, 0.05)
assert(resets == 3 and M_.nodes == nodes, 'same table')
for _, n in pairs(M_.nodes) do assert(n.pos.x >= 828) end
-- 3. someone else empties the map: ours again
map.reset()
run(0.1)
assert(resets == 5 and count() > 20)

-- 4. the cars: the one left behind without ground is put back behind the camera
W = { 0, -768, 1536, 768 }
run(0.1)
local function traffic(id, ...)
  local c = car(id, ...)
  T[id] = { isAi = true, state = 'active', respawnCount = 0, tracking = { speedLimit = 22 },
            role = { name = 'standard', state = 'none', actionName = 'none' } }
  return c
end
run(9)
traffic(2, 5, 0)
local good = traffic(3, 1000, -1.7, 0, 15, 0)
run(0.6)
assert(sent[2] and sent[2][3] == -1 and sent[2][5] == 60 and not sent[3])
assert(good.cmd[1]:find('ai.setSpeed'), 'a habit')
T[2] = nil
-- 5. onto the bridge without collision: put back; with collision: goes on
local c = traffic(4, 670, -1.7, 0, 14, 0)
run(0.6)
assert(not sent[4], 'the bridge has its collision')
solid = false
run(0.6)
assert(sent[4], 'no floor ahead')
assert(#package.loaded['ticino/objects'].extraCols() > 0)
solid = true
T[4] = nil
-- 5b. BeamMP: a car of another player in the game's traffic list is never put back or given commands, our own is
MPVehicleGE = { isOwn = function(id) return id == 7 end,
  getVehicleByGameID = function(id) return (id == 6 or id == 7) and { isLocal = id == 7, gameVehicleID = id } or nil end }
local theirs = traffic(6, 5, 0)
traffic(7, 5, 0)
run(0.6)
assert(not sent[6] and #theirs.cmd == 0, "another player's car left alone")
assert(sent[7], 'our own car without ground put back')
T[6], T[7], MPVehicleGE = nil, nil, nil
-- 6. a car standing still: only after 45 s, away from the player and out of sight
c = traffic(5, 300, 0)
run(40)
assert(not sent[5])
run(7)
assert(sent[5])
T[5] = nil
-- a player who gets into a traffic car is left alone
c = traffic(6, 200, 0)
c.player = true
run(60)
assert(not sent[6])
T[6] = nil
-- 7. put back on the road by the game: started at 90 % of the limit
c = traffic(7, 1000, -1.7)
run(0.3)
T[7].respawnCount = 1
run(1)
local s = table.concat(c.cmd)
assert(s:find('applyVelocity, d %* 19.80') and s:find('magliaso_ruote'), s)
T[7], T[3] = nil, nil

-- 8. pure parts
local x, y, dx, dy, lo, hi = B.aheadSpot(0, 0, 30, 0)
assert(x == 0 and dx == 1 and lo == 100 and hi == 200 and not B.aheadSpot(0, 0, 10, 0))
assert(not B.aheadSpot(0, 0, 30, 0, function(a) return a < 90 end))
x, y, dx = B.oncomingSpot(0, 0, 1, 0, nil, function(a, b) return { oneWay = true, dist = math.abs(b - 26), dx = -1, dy = 0 } end)
assert(x == 230 and y == 20 and dx == -1)
assert(not B.launchSpeed(22, -1, true) and B.launchSpeed(22, -1, false) == 19.8 and not B.launchSpeed(8, 1, false))
assert(B.leftLane(1.8, 3.6, '++') == 3.6 and not B.leftLane(-1.8, 3.6, '++') and not B.leftLane(1.8, 3.6, '+'))
assert(B.laneFree({}, -3.6, 20) and not B.laneFree({ { ahead = 30, side = -3.5, v = 20 } }, -3.6, 20))
assert(not B.laneFree({ { ahead = -50, side = -3.5, v = 30 } }, -3.6, 20))
local over = 0
for i = 0, 99 do local f = B.habit(i / 100, 0.5, 0) if f > 0 then over = over + 1 end assert(f <= 0.18 and f >= -0.06) end
assert(over == 30)
-- 9. overtaking on the two lanes of the motorway (y = 300 + 5, one way east)
local slow, fast = traffic(8, 540, 298.2, 0, 14, 0), traffic(9, 500, 298.2, 0, 15, 0)
T[8].tracking.speedLimit, T[9].tracking.speedLimit = 33, 33
run(3)
s = table.concat(fast.cmd)
assert(s:find('ai.laneChange%(nil, 37.5, %-3.60%)'), s)
assert(not table.concat(slow.cmd):find('laneChange'))

assert(#errors == 0, errors[1])
assert(A.status().maps >= 4 and next(B.status().broken) == nil)
A.onClientEndMission()
assert(magliaso_traffico.world == nil and package.loaded['ticino/objects'].extraCols == nil)
-- the setting off: nothing happens
FILES['/settings/ticino.json'] = '{"traffic": false}'
o.trafficMode = 'enabled'
A.onClientPreStartMission(path)
assert(o.trafficMode == 'enabled')
print('ok')
