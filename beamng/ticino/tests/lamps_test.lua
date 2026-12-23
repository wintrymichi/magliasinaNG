-- lamps.lua with objects.lua under LuaJIT (tests/test_lamps.py): the streamed night lights are lit at night only, the
-- nearest ones up to the cap, and forgotten when the streamer deletes them.
package.path = 'mod/lua/ge/extensions/?.lua;' .. package.path
local objs, nextId, switched = {}, 1, 0
function log() end
function vec3(x, y, z) return { x = x, y = y, z = z } end
function createObject(c)
  local o = { class = c, f = {} }
  function o:setField(k, _, v) self.f[k] = v end
  function o:setPosition(p) self.p = p end
  function o:registerObject() self.id = nextId; nextId = nextId + 1; objs[self.id] = self end
  function o:setPosRot() end
  function o:setScale() end
  function o:getID() return self.id end
  function o:delete() objs[self.id] = nil end
  function o:setLightEnabled(on) self.on = on; switched = switched + 1 end
  return o
end
scenetree = { findObjectById = function(id) return objs[id] end }
function readFile(p) return p end
local CELL = 384
function jsonDecode(p)
  local cx, cy = p:match('o_(-?%d+)_(-?%d+)')
  local t = {}
  for i = 0, 39 do                     -- 40 lamps a tile, a lit tunnel light and the post
    t[#t + 1] = { class = 'SpotLight', nightLight = '1', isEnabled = false, castShadows = false, g = 'props/street_lights',
      r = 2, p = { (cx + (i % 8) / 8) * CELL, (cy + math.floor(i / 8) / 5) * CELL, 8 } }
  end
  t[#t + 1] = { class = 'SpotLight', isEnabled = true, g = 'tunnels', r = 5, p = { cx * CELL, cy * CELL, 4 } }
  t[#t + 1] = { class = 'TSStatic', nightLight = '1', collisionType = 'None', shapeName = 'x', r = 2, p = { 0, 0, 0 } }
  for i = 1, 3 do
    t[#t + 1] = { class = 'TSStatic', nightEmissive = '1', nightEmissiveColor = '255 214 160', collisionType = 'None',
      shapeName = 'w' .. i, r = 2, p = { cx * CELL, cy * CELL, 0 } }
  end
  return t
end
local tod = { time = 0 }
core_environment = { getTimeOfDay = function() return tod end }
local objects, lamps = require('ticino/objects'), require('ticino/lamps')
local cfg = { tiles = {}, maxRadius = 6, collisionRadius = 1, origin = { 0, 0 }, forestTypes = {} }
for x = -12, 12 do for y = -12, 12 do cfg.tiles[x .. '_' .. y] = true end end
objects.init(cfg, 'L', { addObject = function() end })
lamps.reset()

local x, y = 100, 100
local function go(nx, ny)
  x, y = nx, ny
  objects.retarget(math.floor(x / CELL), math.floor(y / CELL))
  while not objects.step(os.clock, nil) do end
  objects.stepDels(os.clock, 1e9)
end
local function run(s) for _ = 1, s * 20 do lamps.update(0.05, objects.nightLights, x, y, objects) end end
local function windows(c)                -- every live window has the colour c
  local n = 0
  for _, o in pairs(objs) do
    if o.f.nightEmissive then n = n + 1; assert(o.f.instanceColor == c, 'window ' .. tostring(o.f.instanceColor)) end
  end
  return n
end
local DAY, NIGHT = '0 0 0 1', '1.000 0.839 0.627 1'
local function state()
  local lit, far, dark = 0, 0, 1e9
  for _, o in pairs(objs) do
    if o.class == 'SpotLight' and o.f.nightLight then
      local d = math.sqrt((o.p.x - x) ^ 2 + (o.p.y - y) ^ 2)
      if o.on then lit = lit + 1; far = math.max(far, d) else dark = math.min(dark, d) end
    else assert(o.on == nil, 'only the night lights are switched') end
  end
  return lit, far, dark
end
go(100, 100)
run(3)
assert(state() == 0 and switched == 0, 'lit by day')
assert(windows(DAY) > 0)
tod.time = 0.5
run(0.5)
local lit = state()
assert(lit > 0 and lit <= lamps.PER_ROUND, 'one round switches PER_ROUND at most: ' .. lit)
run(5)
local far, dark
windows(NIGHT)
lit, far, dark = state()
assert(lit == lamps.MAX and far <= lamps.RADIUS_M + lamps.HYST_M and dark > far - lamps.HYST_M - 1, lit .. ' lit to ' .. far .. ', dark from ' .. dark)
local n = switched
run(5)
assert(switched == n, 'standing still switches nothing')
for k = 1, 40 do go(100 + k * 60, 100 + k * 20); run(1) end      -- a drive: tiles come and go
run(5)
windows(NIGHT)                           -- the ones made on the way too
lit, far, dark = state()
assert(lit == lamps.MAX and lamps.stats().lit == lit and dark > far - lamps.HYST_M - 1)
for id in pairs(objects.nightLights) do assert(objs[id], 'a deleted light is still listed') end
lamps.MAX = 1e9
run(20)
lit, far = state()
assert(far <= lamps.RADIUS_M + lamps.HYST_M and lit > 200)
lamps.ON = false
run(20)
assert(state() == 0, 'the setting puts them out')
lamps.ON = true
run(20)
tod.time = 0.8
run(20)
assert(state() == 0, 'out in the morning')

lamps.ON = true
tod.time = 0.5
run(5)
assert(windows(NIGHT) > 0)
tod.time = 0
run(5)
windows(DAY)
for id in pairs(objects.nightWindows) do assert(objs[id], 'a deleted window is still listed') end
