-- forest.lua outside the game: a long drive in one direction with time only for the near passes (the motorway above 200 km/h,
-- PC 2026-12-27). The trees left behind go on the way, no Forest is made in the drive (~200 ms each in the game), also with a
-- pool too small for the blocks, and once the car stops the forest is the one of a jump to that place.
--   python tests/luajit.py tests/forest_behind.lua
local here = arg[0]:gsub('[^/]*$', '')
package.path = here .. '../mod/lua/ge/extensions/?.lua;' .. package.path
package.loaded['ticino/files'] = { map = function(p) return p end, near = function() return true end,
                                   ready = function() return true end, serving = function() return false end }
local C, LAST, FILES, has, seed = 384, 60, {}, {}, 1
local function rnd() seed = (seed * 16807) % 2147483647; return seed / 2147483647 end
for ty = -6, 6 do
  for tx = -6, LAST + 6 do
    local out, key = {}, tx .. '_' .. ty
    for i = 1, 60 do
      out[i] = string.format('[%d,%.3f,%.3f,%.2f,%.1f,%.2f]', rnd() < 0.5 and 1 or 0, (tx + rnd()) * C, (ty + rnd()) * C,
        200 + 50 * rnd(), 360 * rnd(), 0.5 + rnd())
    end
    has[key], FILES[key] = true, '[' .. table.concat(out, ',') .. ']'
  end
end
function readFile(p) return FILES[p:match('t_(.-)%.trees')] end
function log(_, _, m) error(m) end
function vec3(x, y, z) return { x = x, y = y, z = z } end
function MatrixF() return { setFromEuler = function() end, setPosition = function(s, p) s.p = p end } end
local T = 0
local function clock() T = T + 0.001; return T end

local objects, byId, live, nLive, news = {}, {}, {}, 0, 0
local function object(name)
  local o = { name = name, data = {}, f = {} }
  byId[#byId + 1] = o
  local id = #byId
  function o:getID() return id end
  function o:registerObject(n) self.name = n; objects[n] = self end
  function o:setField(k, _, v) self.f[k] = v end
  function o:getField(k) return k == 'shapeFile' and '/levels/a/' .. self.name .. '.dae' or '' end
  function o:getData() return self.data end
  function o.data:createNewItem(d, m)
    local it = { o = o, k = string.format('%s|%.3f %.3f %.3f', d.name:gsub('_v%d', ''), m.p.x, m.p.y, m.p.z) }
    live[it], nLive, T = true, nLive + 1, T + 0.005
    return it
  end
  function o.data:removeItem(it)
    assert(live[it] and it.o == o, 'an item removed twice, or from another Forest')
    live[it], nLive, T = nil, nLive - 1, T + 0.003
  end
  return o
end
function createObject() news = news + 1; return object('') end
scenetree = { findObject = function(n) return objects[n] end, findObjectById = function(id) return byId[id] end }

local function start(set)
  package.loaded['ticino/forest'] = nil
  local forest = require('ticino/forest')
  objects, byId, live, nLive = {}, {}, {}, 0
  for _, n in ipairs({ 'oak', 'tuft' }) do object(n):registerObject(n) end
  forest.SPLIT_ITEMS = 0
  forest.SHAPE_VARIANTS = 1
  forest.RADIUS, forest.SHARE = 4, { [0] = 1.0, 1.0, 1.0, 0.25, 0.25 }   -- (the rings up to 2026-12-28: more tiles to leave behind)
  for k, v in pairs(set) do forest[k] = v end
  forest.init({ forestTiles = has, forestTypes = { 'oak', 'tuft' }, forestNear = { 1 }, cell = 256, square = 1.5,
                origin = { 0, 0 } }, 'a', function() end)
  return forest
end
local function whole(forest, x, y)
  forest.retarget(math.floor(x / C), math.floor(y / C))
  forest.updateGrass(x, y, true)
  for _ = 1, 400 do
    forest.step(clock, 1000, 1e9)
    forest.stepGrass(clock, 1000)
    if not forest.pending() and not forest.grassPending() then return end
  end
  error('the queue never ends')
end
local function picture()
  local t = {}
  for it in pairs(live) do t[#t + 1] = it.k end
  table.sort(t)
  return table.concat(t, '\n')
end

local function drive(set)
  local forest = start(set)
  whole(forest, 100, 100)
  local before, most, last = news, 0, 0
  for x = 100, LAST * C, 4 do                       -- ~4 m a frame: 230 km/h at 16 fps, a pass every third frame
    local cx = math.floor(x / C)
    if cx ~= last then last = cx; forest.retarget(cx, 0) end
    forest.updateGrass(x, 100)
    if (x / 4) % 3 == 1 then
      if forest.nearPending() then forest.step(clock, 3)
      elseif forest.grassPending() then forest.stepGrass(clock, 10) end
    end
    most = math.max(most, forest.stats().tiles)
  end
  local s = forest.stats()
  assert(s.items == nLive, 'the count')
  whole(forest, LAST * C, 100)                      -- (two moves away and back: what hysteresis kept goes)
  whole(forest, (LAST - 30) * C, 100)
  whole(forest, LAST * C, 100)
  local got = picture()
  local made = news - before
  local n = nLive
  assert(forest.clear() == n and nLive == 0, 'clear')
  local free = forest.stats().free
  whole(start(set), LAST * C, 100)
  assert(got == picture(), 'not the forest of a jump to the same place')
  return made, most, s.shared, free
end

local made, most = drive({ GONE_MAX = false, POOL_SHARE = false })
print(string.format('before: %d Forests made in the drive, %d tiles', made, most))
assert(made > 0 and most > 150, 'the old way did not fill up: the test tests nothing')
made, most = drive({})
print(string.format('now: %d Forests made in the drive, %d tiles', made, most))
assert(made == 0 and most < 110)
local shared, free
made, most, shared, free = drive({ POOL_WARM = 14 })
print(string.format('a pool of 14: %d Forests made, %d tiles, %d blocks shared a Forest', made, most, shared))
assert(made == 0 and shared > 0 and free == 14, 'a Forest lost or given back twice')
made, most, shared = drive({ GONE_MAX = false })
print(string.format('nothing removed: %d Forests made, %d tiles, %d shared', made, most, shared))
assert(made == 0 and shared > 0)
print('forest behind ok')
