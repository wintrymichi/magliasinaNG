-- forest.lua outside the game: rows of 4 to 8 numbers, the lean of an item, the types made only near the car.
--   python tests/luajit.py tests/forest_rows.lua
local here = arg and arg[0]:gsub('[^/]*$', '') or ''
if arg then package.path = here .. '../mod/lua/ge/extensions/?.lua;' .. package.path end
local FILES = {
  ['0_0'] = '[[0,1,2,3],[1,10,20,30,90.0,0.5],[2,5,6,7,-45,2,12.5,-3],[0,8,8,8,10,1]]',
  ['1_0'] = '[[1,400,20,30,0,1],[0,401,20,30,0,1]]',
  ['2_0'] = '[[1,800,20,30,0,1],[0,801,20,30,0,1]]',
}
package.loaded['ticino/files'] = { map = function(p) return p end, near = function() return true end,
                                   ready = function() return true end }
function readFile(p) return FILES[(p:match('t_(.-)%.trees') or '')] end
function log(...) error(table.concat({ ... }, ' ')) end
function vec3(x, y, z) return { x = x, y = y, z = z } end
function MatrixF() return { setFromEuler = function(s, e) s.e = e end, setPosition = function(s, p) s.p = p end } end
local objects, live = {}, {}
local function object(name)
  local o = { name = name, data = {} }
  function o:getID() return self end
  function o:registerObject(n) self.name = n; objects[n] = self end
  function o:setField() end
  function o:getField() return '/levels/a/x.dae' end
  function o:getData() return self.data end
  function o.data:createNewItem(d, m, s) local it = { d = d.name, e = m.e, p = m.p, s = s }; live[it] = true; return it end
  function o.data:removeItem(it) assert(live[it]); live[it] = nil end
  return o
end
function createObject() return object('') end
scenetree = { findObject = function(n) return objects[n] end, findObjectById = function(o) return o end }
for _, n in ipairs({ 'oak', 'edge_tuft_a', 'rock' }) do objects[n] = object(n) end
local forest = require('ticino/forest')
if arg and arg[1] == 'old' then forest.FAST_ROWS = false end
forest.POOL_WARM = 0
local function clock() return 0 end
local function run(cx)
  forest.retarget(cx, 0)
  for _ = 1, 50 do if forest.step(clock) then break end end
  local n, by = 0, {}
  for it in pairs(live) do n = n + 1; local k = it.d:gsub('_tcn.*', ''); by[k] = (by[k] or 0) + 1; by[#by + 1] = it end
  return n, by
end
local has = { ['0_0'] = true, ['1_0'] = true, ['2_0'] = true }
forest.init({ forestTiles = has, forestTypes = { 'oak', 'edge_tuft_a', 'rock' }, forestNear = { 1 } }, 'a')
local n, by = run(0)
assert(by.oak == 4 and by.rock == 1 and by.edge_tuft_a == 2, 'the tufts of tile 2 are not made')
for _, it in ipairs(by) do
  if it.d == 'rock' then
    assert(math.abs(it.e.x - math.rad(12.5)) < 1e-9 and math.abs(it.e.y + math.rad(3)) < 1e-9
      and math.abs(it.e.z - math.rad(45)) < 1e-9 and it.s == 2 and it.p.z == 7, 'the lean of an item')
  else
    assert(it.e.x == 0 and it.e.y == 0, 'an upright item')
  end
  if it.p.x == 1 then assert(it.e.z == 0 and it.s == 1, 'a row without yaw and scale') end
end
n, by = run(2)
assert(by.oak == 4 and by.edge_tuft_a == 3, 'tile 0 keeps its tufts one ring more (HYST)')
n, by = run(3)
assert(by.oak == 4 and by.edge_tuft_a == 2, 'tile 0 drops them, tiles 1 and 2 have them')
assert(forest.clear() == n and next(live) == nil)
forest.init({ forestTiles = has, forestTypes = { 'oak', 'edge_tuft_a', 'rock' } }, 'a')   -- a level sliced before: no forestNear
n, by = run(0)
assert(by.edge_tuft_a == 3 and by.oak == 4, 'without forestNear every type everywhere')
print('forest rows ok')
