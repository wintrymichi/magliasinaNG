-- forest.lua PREPARE outside the game: the same forest, item for item, with the pass prepared ahead and without;
-- nothing of the engine's Forests touched in the frames that prepare; no more passes, and shorter ones.
--   python tests/luajit.py tests/forest_steps.lua
local here = arg[0]:gsub('[^/]*$', '')
package.path = here .. '../mod/lua/ge/extensions/?.lua;' .. package.path
package.loaded['ticino/files'] = { map = function(p) return p end, near = function() return true end,
                                   ready = function() return true end, serving = function() return false end }
local C, FILES, has, seed = 384, {}, {}, 1
local function rnd() seed = (seed * 16807) % 2147483647; return seed / 2147483647 end
-- tiles of 0 to 2,500 rows, 60 % of them grass (type 1), some that lean, some of a type the level does not have (3)
for ty = -7, 7 do
  for tx = -7, 7 do
    local out, key = {}, tx .. '_' .. ty
    for i = 1, (tx + ty) % 9 == 0 and 0 or math.floor(300 + 2200 * rnd()) do
      local r = rnd()
      local ti = r < 0.6 and 1 or r < 0.8 and 0 or r < 0.98 and 2 or 3
      out[i] = string.format('[%d,%.3f,%.3f,%.2f,%.1f,%.2f%s]', ti, (tx + rnd()) * C, (ty + rnd()) * C,
        200 + 50 * rnd(), 360 * rnd(), 0.5 + rnd(),
        ti == 2 and string.format(',%.1f,%.1f', 20 * rnd() - 10, 20 * rnd() - 10) or '')
    end
    has[key], FILES[key] = true, '[' .. table.concat(out, ',') .. ']'
  end
end
local oldParser = false
function readFile(p)
  local s = FILES[p:match('t_(.-)%.trees')]
  return not (oldParser and s == '[]') and s or nil      -- (the old parser reads an empty tile as one row of nothing)
end
function log(l, _, m) assert(l == 'W' and m:find('willow'), m) end
function vec3(x, y, z) return { x = x, y = y, z = z } end

-- the clock: 1 us a look, 5 us an item made, 3 removed, 2 a matrix (guesses: the PC's log
-- only knows ~7 us an item in all)
local T = 0
local function clock() T = T + 0.001; return T end
function MatrixF()
  T = T + 0.002
  return { setFromEuler = function(s, e) s.e = e end, setPosition = function(s, p) s.p = p end }
end
local objects, byId, live, nLive, ops, news = {}, {}, {}, 0, 0, 0
local function object(name)
  local o = { name = name, data = {}, f = {} }
  byId[#byId + 1] = o
  local id = #byId
  function o:getID() return id end
  function o:registerObject(n) self.name = n; objects[n] = self end
  function o:setField(k, _, v) self.f[k] = v end
  function o:getField(k) return k == 'shapeFile' and '/levels/a/' .. self.name .. '.dae' or '' end
  function o:getData() return self.data end
  function o.data:createNewItem(d, m, s)
    local e, p = m.e, m.p
    local it = { o = o, k = string.format('%s %s|%.9g %.9g %.9g|%.9g %.9g %.9g|%.9g', d.name, tostring(d.f.shapeFile),
      p.x, p.y, p.z, e.x, e.y, e.z, s) }
    live[it] = true
    nLive, ops, T = nLive + 1, ops + 1, T + 0.005
    return it
  end
  function o.data:removeItem(it)
    assert(live[it] and it.o == o, 'an item removed twice, or from another Forest')
    live[it] = nil
    nLive, ops, T = nLive - 1, ops + 1, T + 0.003
  end
  return o
end
function createObject() news = news + 1; return object('') end
scenetree = { findObject = function(n) return objects[n] end, findObjectById = function(id) return byId[id] end }

local function start(set)
  package.loaded['ticino/forest'] = nil
  local forest = require('ticino/forest')
  objects, byId, live, nLive, ops, news, T = {}, {}, {}, 0, 0, 0, 0
  for _, n in ipairs({ 'oak', 'edge_tuft_a', 'rock' }) do object(n):registerObject(n) end
  forest.POOL_WARM, forest.SPLIT_ITEMS = 40, 300
  for k, v in pairs(set) do forest[k] = v end
  local dirty = { n = 0 }
  forest.init({ forestTiles = has, forestTypes = { 'oak', 'edge_tuft_a', 'rock', 'willow' }, forestNear = { 1 },
                cell = 256, square = 1.5, origin = { 0, 0 } }, 'a', function() dirty.n = dirty.n + 1 end)
  return forest, dirty
end

-- One frame as stream.lua does it; open: the gate lets a pass through. Returns true once nothing is left to do.
local stats
local function frame(forest, open, cx, cy)
  local o0, n0, T0 = ops, news, T
  local function quiet()
    assert(ops == o0 and news == n0, 'a frame that prepares touched the engine')
    stats.quiet = math.max(stats.quiet, T - T0)
  end
  if forest.nearPending() then
    quiet()
    if not open then return false end
    forest.step(clock, 3)
  elseif forest.grassPending() then
    quiet()
    if not open then return false end
    forest.stepGrass(clock, forest.NEAR_PASS_MS)
  elseif forest.pending() then
    if not open then forest.prefetch(cx, cy, 1, clock, 2); quiet(); return false end
    forest.step(clock, 1000, nil, 5)
  else return true end
  if ops > o0 then
    stats.passes, stats.worst, stats.ms = stats.passes + 1, math.max(stats.worst, T - T0), stats.ms + T - T0
    if T - T0 > 7.5 then stats.long = stats.long + 1 end
  end
  return false
end
local function drain(forest, cx, cy)
  local n = 0
  while not frame(forest, n % 3 == 2, cx, cy) do n = n + 1; assert(n < 30000, 'the queue never ends') end
end
local function picture(whole)
  local t = {}
  for it in pairs(live) do t[#t + 1] = whole and it.k or it.k:gsub('_v%d', ''):gsub('/%./', '/'):gsub('/%./', '/') end
  table.sort(t)
  return table.concat(t, '\n')
end

-- the same drive: settled at every stop (whole: the spelling of every shape too), or with passes cut off half done by
-- the next move, settled after a way out and back (what stands on the way there may hang on the time, before as now)
local function drive(set, whole)
  local forest, dirty = start(set)
  stats = { passes = 0, worst = 0, ms = 0, quiet = 0, long = 0 }
  local pics, x, y = {}, 10, 10
  seed = 7
  forest.retarget(0, 0)                             -- the jump, paused: whole
  forest.step(clock, 1000, 1e9)
  forest.updateGrass(x, y, true)
  forest.stepGrass(clock, 1000)
  assert(not forest.grassPending(), 'the grass of a jump is made whole')
  pics[1] = whole and picture(true) or ''
  local lx, ly = 0, 0
  local function go(nx, ny)
    x, y = nx, ny
    local cx, cy = math.floor(x / C), math.floor(y / C)
    if cx ~= lx or cy ~= ly then lx, ly = cx, cy; forest.retarget(cx, cy) end
    forest.updateGrass(x, y)
  end
  for _ = 1, 8 do
    local a = 6.283 * rnd()
    for _ = 1, 12 do
      go(math.max(-1000, math.min(1000, x + 45 * math.cos(a))), math.max(-1000, math.min(1000, y + 45 * math.sin(a))))
      if whole then drain(forest, lx, ly) else
        for i = 1, 4 do frame(forest, i == 3, lx, ly) end
      end
    end
    if whole then pics[#pics + 1] = picture(true) end
  end
  if not whole then
    go(40 * C, 40 * C); drain(forest, lx, ly)
    assert(nLive == 0, 'items left behind')
    go(100, 100); drain(forest, lx, ly)
    pics[#pics + 1] = picture(false)
  end
  assert(nLive == forest.stats().items and nLive > 1000, 'the count')
  local n = nLive
  assert(forest.clear() == n and nLive == 0, 'clear')
  return pics, stats, dirty.n
end

for _, more in ipairs({ {}, { NEAR_SPLIT = 0, NEAR_SOFT = false }, { BLOCK = 1 }, { FAST_ROWS = false },
                        { PASS_MAX_MS = 0 } }) do
  local on = { PREPARE = true }
  local off = { PREPARE = false }
  for k, v in pairs(more) do on[k], off[k] = v, v end
  oldParser = more.FAST_ROWS == false
  for _, whole in ipairs({ true, false }) do
    local a, sa, da = drive(off, whole)
    local b, sb, db = drive(on, whole)
    assert(#a == #b)
    for i = 1, #a do assert(a[i] == b[i], 'stop ' .. i .. ': not the same forest') end
    local name = ''
    for k, v in pairs(more) do name = name .. k .. ' ' .. tostring(v) .. ' ' end
    print(string.format('%-32s %-9s passes %4d -> %4d, over 7.5 ms %3d -> %3d, worst %4.1f -> %4.1f, '
      .. 'quiet frames %.1f', name, whole and 'settled' or 'cut off', sa.passes, sb.passes, sa.long, sb.long,
      sa.worst, sb.worst, sb.quiet))
    if whole then
      assert(da == db, 'collision rebuilds asked for: ' .. da .. ' ' .. db)
      if not next(more) then
        assert(sb.passes <= sa.passes and sb.worst < sa.worst and sb.long < 0.5 * sa.long,
          'passes no more, and shorter')
        assert(sb.quiet < 3.2, 'a frame that prepares: ' .. sb.quiet)
      end
    end
  end
end
print('forest steps ok')
