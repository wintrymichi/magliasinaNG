-- The verge grass in cells (forest.lua NEAR_SPLIT), outside the game: what is made is exactly what NEAR_M asks for, along a
-- drive with stops, turns and half-done passes; with REAL, the items made and removed along a drive of a real slice,
-- and the frames that change a Forest, before and after.
--   python tests/luajit.py tests/forest_grass.lua [<slice's levels/ticino> <base's stream.json> x y dx dy metres]
local here = arg[0]:gsub('[^/]*$', '')
package.path = here .. '../mod/lua/ge/extensions/?.lua;' .. package.path
package.loaded['ticino/files'] = { map = function(p) return p end, near = function() return true end,
                                   ready = function() return true end, serving = function() return false end }
local dir = arg[1]
local FILES = {}
function readFile(p)
  local k = p:match('t_(.-)%.trees')
  if not dir then return FILES[k] end
  local f = io.open(dir .. '/tiles/t_' .. k .. '.trees.json', 'rb')
  if not f then return nil end
  local s = f:read('*a')
  f:close()
  return s
end
function log(...) error(table.concat({ ... }, ' ')) end
function vec3(x, y, z) return { x = x, y = y, z = z } end
function MatrixF() return { setFromEuler = function(s, e) s.e = e end, setPosition = function(s, p) s.p = p end } end
local objects, byId, live, nLive, ops = {}, {}, {}, 0, 0
local function object(name)
  local o = { name = name, data = {} }
  byId[#byId + 1] = o
  local id = #byId
  function o:getID() return id end
  function o:registerObject(n) self.name = n; objects[n] = self end
  function o:setField() end
  function o:getField() return '/levels/a/x.dae' end
  function o:getData() return self.data end
  function o.data:createNewItem(d, m)
    local it = { d = d.name, x = m.p.x, y = m.p.y, f = o }
    live[it] = true
    nLive, ops = nLive + 1, ops + 1
    return it
  end
  function o.data:removeItem(it) assert(live[it] and it.f == o); live[it] = nil; nLive, ops = nLive - 1, ops + 1 end
  return o
end
function createObject() return object('') end
scenetree = { findObject = function(n) return objects[n] end, findObjectById = function(id) return byId[id] end }
local forest = require('ticino/forest')
local T = 0
local function clock() T = T + 0.0033; return T end          -- 3.3 us a look: ~7 us an item, as in the game

if not dir then
  local C, rows, seed = 384, {}, 1
  local function rnd() seed = (seed * 16807) % 2147483647; return seed / 2147483647 end
  local has = {}
  for ty = -3, 3 do
    for tx = -3, 3 do
      local out = {}
      for i = 1, 400 do
        local x, y, ti = (tx + rnd()) * C, (ty + rnd()) * C, i <= 100 and 0 or 1
        rows[#rows + 1] = { x = x, y = y, ti = ti }
        out[i] = string.format('[%d,%.6f,%.6f,1]', ti, x, y)
      end
      has[tx .. '_' .. ty], FILES[tx .. '_' .. ty] = true, '[' .. table.concat(out, ',') .. ']'
    end
  end
  object('oak'):registerObject('oak')
  object('edge_tuft_a'):registerObject('edge_tuft_a')
  forest.POOL_WARM = 0
  forest.init({ forestTiles = has, forestTypes = { 'oak', 'edge_tuft_a' }, forestNear = { 1 }, cell = 256, square = 1.5,
                origin = { 0, 0 } }, 'a')
  forest.retarget(0, 0)
  while not forest.step(clock) do end
  assert(nLive == forest.stats().items and forest.stats().grass == 0, 'no grass by tiles')
  local trees = nLive
  local function check(x, y, whole)
    local n, got, seen = 0, 0, {}
    for it in pairs(live) do
      if it.d:find('edge') then
        got = got + 1
        local k = it.x .. ' ' .. it.y
        assert(not seen[k], 'made twice')
        seen[k] = true
        local c = 384 / forest.NEAR_SPLIT
        local a, b = math.floor(it.x / c), math.floor(it.y / c)
        local dx, dy = math.max(a * c - x, 0, x - (a + 1) * c), math.max(b * c - y, 0, y - (b + 1) * c)
        if whole then assert(dx * dx + dy * dy <= (160 + 64 + 9) ^ 2, 'grass left behind') end
      end
    end
    if whole then
      for _, r in ipairs(rows) do
        if r.ti == 1 and (r.x - x) ^ 2 + (r.y - y) ^ 2 < 150 ^ 2 then
          n = n + 1
          assert(seen[string.format('%.6f', r.x) + 0 .. ' ' .. string.format('%.6f', r.y) + 0], 'grass missing near the camera')
        end
      end
      assert(n > 0)
    end
    assert(got == forest.stats().grass, 'count')
  end
  local x, y = 0, 0
  for leg = 1, 40 do
    local a = rnd() * 6.283
    for _ = 1, 30 do
      x = math.max(-700, math.min(700, x + 12 * math.cos(a)))
      y = math.max(-700, math.min(700, y + 12 * math.sin(a)))
      forest.updateGrass(x, y)
      forest.stepGrass(clock, 0.3)                 -- far too little: half-done passes everywhere
    end
    check(x, y, false)
    forest.updateGrass(x, y, true)
    while not forest.stepGrass(clock, 0.3) do end
    check(x, y, true)
  end
  assert(forest.stats().items == trees + forest.stats().grass and nLive == forest.stats().items)
  forest.clear()
  assert(nLive == 0, 'clear leaves ' .. nLive)
  print('forest grass ok')
  return
end

-- a real slice
local s = io.open(arg[2], 'rb'):read('*a')
local function names(k) local t = {}; for n in s:match('"' .. k .. '":%[(.-)%]'):gmatch('[^",]+') do t[#t + 1] = n end; return t end
local types, near = names('forestTypes'), {}
for _, n in ipairs(names('forestNear')) do near[#near + 1] = tonumber(n) end
local org = names('origin')
local has = {}
for k in s:match('"forestTiles":{(.-)}'):gmatch('"(%-?%d+_%-?%d+)"') do has[k] = true end
local X, Y, DX, DY, LEN = tonumber(arg[3]), tonumber(arg[4]), tonumber(arg[5]), tonumber(arg[6]), tonumber(arg[7] or 5000)
local L = math.sqrt(DX * DX + DY * DY)
DX, DY = DX / L, DY / L
-- ms of engine of a frame that changes a Forest: the PC's 4,500 instances every 80 ms are a frame of ~55 ms (11 + PASS_MAX_MS
-- 30 + the rest) and two calm ones
local FIX = tonumber(os.getenv('FIX') or 14)
local function run(name, set)
  package.loaded['ticino/forest'] = nil
  forest = require('ticino/forest')
  for k, v in pairs(set) do forest[k] = v end
  forest.POOL_WARM = 0
  objects, byId, live, nLive, ops, T = {}, {}, {}, 0, 0, 0
  for _, n in ipairs(types) do object(n):registerObject(n) end
  forest.init({ forestTiles = has, forestTypes = types, forestNear = near, cell = 256, square = 1.5,
                origin = { tonumber(org[1]), tonumber(org[2]) } }, 'a')
  local x, y = X, Y
  local function tile() return math.floor((x - org[1]) / 384), math.floor((y - org[2]) / 384) end
  local cx, cy = tile()
  forest.retarget(cx, cy)
  while not forest.step(clock) do end
  forest.updateGrass(x, y, true)
  while not forest.stepGrass(clock) do end
  local ops0, frames, over33, over50, lost, late, live0, peak, n, quiet = ops, 0, 0, 0, 0, 0, 0, 0, 0, 0
  local t, gone = 0, 0
  while gone < LEN do
    local dt = 11
    x, y = X + DX * gone, Y + DY * gone
    local ax, ay = tile()
    if ax ~= cx or ay ~= cy then cx, cy = ax, ay; forest.retarget(cx, cy) end
    forest.updateGrass(x, y)
    local o0, T0 = ops, T
    quiet = quiet + 1
    if quiet > 2 then
      if forest.nearPending() then forest.step(clock, 3)
      elseif forest.grassPending() then forest.stepGrass(clock, forest.NEAR_PASS_MS)
      elseif forest.pending() then forest.step(clock, 1000, nil, 5)
      else forest.prefetch(cx, cy, 1, clock, 3) end
    end
    if ops > o0 then
      quiet = 0
      dt = 11 + FIX + T - T0
      frames = frames + 1
      if dt > 33 then over33 = over33 + 1 end
      if dt > 50 then over50 = over50 + 1 end
      lost = lost + dt - 11
      peak = math.max(peak, dt)
    end
    n, live0 = n + 1, live0 + nLive
    if forest.nearPending() or forest.grassPending() then late = late + dt end
    t = t + dt
    gone = gone + dt / 1000 * 33.3
  end
  print(string.format('%-26s made+removed %6d, live %6.0f, frames %3d (>33 %3d, >50 %3d, worst %3.0f ms), added %5.0f ms, queue open %.1f of %.0f s',
    name, ops - ops0, live0 / n, frames, over33, over50, peak, lost, late / 1000, t / 1000))
end
run('as before', { NEAR_SPLIT = 0, NEAR_SOFT = false, PASS_MAX_MS = 30 })
run('grass not solid', { NEAR_SPLIT = 0, PASS_MAX_MS = 30 })
run('now', {})
run('now, passes 30 ms', { PASS_MAX_MS = 30 })
run('now, passes 8 ms', { PASS_MAX_MS = 8, NEAR_PASS_MS = 8 })
run('now, cells 96 m', { NEAR_SPLIT = 4 })
run('now, cells 192 m', { NEAR_SPLIT = 2 })
run('as before, passes 15 ms', { NEAR_SPLIT = 0, NEAR_SOFT = false, PASS_MAX_MS = 15 })
