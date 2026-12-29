-- forest.lua outside the game: in the outer rings only the trees that stand alone (yaw 1080 and more, fartrees.mark_single) are made,
-- a part of them in the last ring; a tile that comes into the whole rings gets the rest, and only then its woods are real (forest.made).
--   python tests/luajit.py tests/forest_single.lua
local here = arg[0]:gsub('[^/]*$', '')
package.path = here .. '../mod/lua/ge/extensions/?.lua;' .. package.path
package.loaded['ticino/files'] = { map = function(p) return p end, near = function() return true end,
                                   ready = function() return true end, serving = function() return false end }
local C, has, FILES = 384, {}, {}
for ty = -6, 6 do
  for tx = -6, 12 do
    local out = {}
    for i = 1, 200 do                              -- every fourth one stands alone
      out[i] = string.format('[0,%.2f,%.2f,200,%.1f,1]', (tx + i / 201) * C, (ty + 0.5) * C, i % 4 == 0 and 1090 or 10)
    end
    has[tx .. '_' .. ty], FILES[tx .. '_' .. ty] = true, '[' .. table.concat(out, ',') .. ']'
  end
end
function readFile(p) return FILES[p:match('t_(.-)%.trees')] end
function log(_, _, m) error(m) end
function vec3(x, y, z) return { x = x, y = y, z = z } end
function MatrixF() return { setFromEuler = function() end, setPosition = function(s, p) s.p = p end } end
local objects, byId, live = {}, {}, {}
local function object(name)
  local o = { name = name, data = {} }
  byId[#byId + 1] = o
  local id = #byId
  function o:getID() return id end
  function o:registerObject(n) self.name = n; objects[n] = self end
  function o:setField() end
  function o:getField(k) return k == 'shapeFile' and '/levels/a/oak.dae' or '' end
  function o:getData() return self.data end
  function o.data:createNewItem(_, m) local it = { p = m.p }; live[it] = true; return it end
  function o.data:removeItem(it) assert(live[it]); live[it] = nil end
  return o
end
function createObject() return object('') end
scenetree = { findObject = function(n) return objects[n] end, findObjectById = function(id) return byId[id] end }
local T = 0
local function clock() T = T + 0.001; return T end
local forest = require('ticino/forest')
object('oak'):registerObject('oak')
forest.init({ forestTiles = has, forestTypes = { 'oak' }, cell = 256, square = 1.5, origin = { 0, 0 } }, 'a', function() end)
assert(forest.woods() == 2, 'the whole rings')
local function count()
  local n = {}
  for it in pairs(live) do local k = math.floor(it.p.x / C) .. '_' .. math.floor(it.p.y / C); n[k] = (n[k] or 0) + 1 end
  return n
end
local function go(cx)
  forest.retarget(cx, 0)
  if cx > 0 then assert(not forest.made(cx + 2 .. '_0'), 'a tile that waits for its woods counts as made') end
  for _ = 1, 500 do forest.step(clock, 1000, 1e9); if not forest.pending() then return count() end end
  error('the queue never ends')
end
local n = go(0)
assert(n['2_0'] == 200 and n['0_-2'] == 200, 'the whole rings')
assert(n['3_0'] == 50, 'ring 3: all that stand alone')
assert(n['4_0'] >= 10 and n['4_0'] <= 20, 'ring 4: a part of them: ' .. tostring(n['4_0']))
assert(not n['5_0'] and forest.made('2_0') and not forest.made('3_0'), 'made')
n = go(1)
assert(n['3_0'] == 200 and forest.made('3_0') and n['4_0'] == 50, 'one tile on')
print('forest single ok')
