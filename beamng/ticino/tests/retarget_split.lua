-- Outside the game: the work of a tile change in slices (objects.SPLIT_MS) against all of it in one frame, on a made-up
-- level (houses, props, far ground, far houses, far trees). Two copies of objects.lua go the same way:
--   1. at every tile change, once the slices are done, the queue (entries, order), the live objects, the far queues,
--      what is doomed and what is hidden must be the same as in the copy with SPLIT_MS 0;
--   2. interrupted in the middle at every possible slice: a second tile change, back to the first tile, jumps, a
--      window move, the server's refresh, setCollision, clear() and a new init(): the settled scenes are the same;
--   3. while a split runs no streamed object is made or deleted, and it is over within MAX_FRAMES frames.
--   luajit retarget_split.lua      (or: python luajit.py retarget_split.lua)
local EXT = arg[0]:gsub('[^/]*$', '') .. '../mod/lua/ge/extensions'
package.path = EXT .. '/?.lua;' .. package.path
local R, MAX_FRAMES = 4, 80
function log(l, _, m) if l ~= 'I' then print(l, m) end end
function vec3(x, y, z) return { x = x, y = y, z = z } end
be = { reloadCollision = function() end }

-- ---- the level: readFile gives the tile's path, jsonDecode makes the tile (PARSE_MS cuts real text: written out here)
local function has(x, y) return (x * 7 + y * 3) % 11 ~= 0 end
local function tileText(x, y)
  local out = {}
  local function add(g, r, shape, more)
    out[#out + 1] = string.format('{"class":"TSStatic","g":"%s","r":%d,"p":[0,0,0],"shapeName":'
      .. '"/levels/L/z/%s_%d_%d_%d"%s}', g, r, shape, x, y, #out, more or '')
  end
  for _ = 1, 2 + (x + y) % 3 do add('buildings', R, 'bld') end
  for i = 1, 6 do add('props/a', 1 + (x + i) % 3, 'prop') end
  add('props/b', 2, 'clutter_pallet')
  add('roads/x', 3, 'road', ',"collisionType":"None"')
  return '[' .. table.concat(out, ',\n') .. ']'
end
function readFile(p)
  local x, y = p:match('/tiles/o_(%-?%d+)_(%-?%d+)%.json$')
  return x and tileText(tonumber(x), tonumber(y)) or nil
end
function jsonDecode(s)                       -- (flat objects with strings, numbers and one list of numbers)
  local function one(o)
    local t = {}
    for k, v in o:gmatch('"([^"]+)":("?[^",%[%]}]+"?)') do t[k] = v:match('^"(.*)"$') or tonumber(v) end
    t.p = { 0, 0, 0 }
    return t
  end
  if s:sub(1, 1) == '{' then return one(s) end
  local out = {}
  for o in s:gmatch('%b{}') do out[#out + 1] = one(o) end
  return out
end
FS = { fileExists = function() return true end, directoryExists = function() return true end }

-- ---- a copy of objects.lua with a scene of its own
local W = nil                                -- the world at work
scenetree = { findObjectById = function(i) return W.objs[i] end, findObject = function() end }
function createObject(cls)
  W.id = W.id + 1
  local o = { id = W.id, cls = cls, f = {} }
  function o:registerObject() W.objs[self.id] = self; W.made = W.made + 1 end
  function o:getID() return self.id end
  function o:delete() W.objs[self.id] = nil end
  function o:setHidden(h) self.hidden = h end
  function o:setField(k, _, v) self.f[k] = v end
  function o:getClassName() return self.cls end
  for _, f in ipairs({ 'addObject', 'setPosition', 'setPosRot', 'setScale' }) do o[f] = function() end end
  return o
end
local function config()
  local tiles, far, bld, l2 = {}, {}, {}, {}
  for y = -24, 71 do
    for x = -24, 71 do
      local k = x .. '_' .. y
      if has(x, y) then tiles[k] = true; bld[#bld + 1] = k; l2[math.floor(x / 4) .. '_' .. math.floor(y / 4)] = true end
      far[#far + 1] = k
    end
  end
  local b2, lod2, lod3 = {}, {}, {}
  for k in pairs(l2) do b2[#b2 + 1] = k end
  for y = -6, 17 do for x = -6, 17 do lod2[#lod2 + 1] = x .. '_' .. y end end
  for y = -3, 8 do for x = -3, 8 do lod3[#lod3 + 1] = x .. '_' .. y end end
  return { tiles = tiles, maxRadius = R, origin = { 0, 0 }, cell = 256, square = 1.5, collisionRadius = 1,
           farRadius = 9, far = far, farLod = { ['2'] = lod2, ['3'] = lod3 },
           farBld = bld, farBld2 = b2, farBld2Tiles = 4, farTrees = bld, farTrees2 = b2, farTrees2Tiles = 4 }
end
local function world(ms, opt)
  package.loaded['ticino/objects'], package.loaded['ticino/files'] = nil, nil
  local w = { objs = {}, id = 0, made = 0, t = 0, ms = ms }
  W = w
  w.o = require('ticino/objects')
  w.o.SPLIT_MS, w.o.FAR_BLD_INNER, w.o.FAR_TREES_INNER = ms, R, 2
  w.o.FAR_TREES_RADIUS, w.o.FAR_BLD_RADIUS = 20, 20
  for k, v in pairs(opt or {}) do w.o[k] = v end
  w.o.forestMade = function() return true end
  w.clock = function() w.t = w.t + 0.05; return w.t end        -- every look at the clock is 0.05 ms
  -- the far stages take their time too, or a split would never stop between two of them
  for name, ms_ in pairs({ updateFarBld = 1.2, updateFarTrees = 0.6, _farHide = 0.002 }) do
    local f = w.o[name]
    w.o[name] = function(...) w.t = w.t + ms_; return f(...) end
  end
  w.o.init(config(), 'L', createObject('SimGroup'))
  w.o.settle(w.clock)
  return w
end
-- the state S of a copy: an upvalue of its functions
local function state(w)
  for i = 1, 60 do
    local n, v = debug.getupvalue(w.o.stats, i)
    if n == 'S' then return v end
    if not n then break end
  end
  error('no S')
end

local bad, checks = 0, 0
local function check(ok, what)
  checks = checks + 1
  if not ok then bad = bad + 1; if bad <= 20 then print('BAD ' .. what) end end
  return ok
end
-- everything a tile change decides, as text
local function decided(w)
  local s, out = state(w), {}
  local function add(...) out[#out + 1] = table.concat({ ... }, ' ') end
  for i = s.qpos, #s.queue do local q = s.queue[i]; add('q', q[1], q[5], q[3], q[4]) end
  add('cell', s.cell[1], s.cell[2], 'colQEnd', (s.colQEnd or 0) - s.qpos, 'delFrom', (s.delFrom or 0) - s.qpos)
  for i = s.farPos, #s.farQueue do add('far', s.farQueue[i][1], s.farQueue[i][5]) end
  local set = {}
  for _, F in ipairs({ s.ft, s.fb }) do
    for i = F.pos, #F.queue do local q = F.queue[i]; add(F.stat, q[5], q[1], q[2]) end
    for k, live in pairs(F.liveK) do
      for key, f in pairs(live) do
        set[#set + 1] = table.concat({ F.stat, k, key, tostring(f.inner), tostring(f.doomed), tostring(f.cover) }, ' ')
      end
    end
  end
  for key, l in pairs(s.live) do set[#set + 1] = 'live ' .. key .. ' ' .. tostring(l.col) .. ' ' .. tostring(l.dyn) end
  for key in pairs(s.farDoomed or {}) do set[#set + 1] = 'doomed ' .. key end
  for key, f in pairs(s.farLive) do set[#set + 1] = 'farLive ' .. key .. ' ' .. tostring(f.hidden) end
  for key, rec in pairs(s.dynLive) do set[#set + 1] = 'dyn ' .. key .. ' ' .. tostring(rec.q) end
  table.sort(set)
  return table.concat(out, '\n') .. '\n' .. table.concat(set, '\n')
end
-- what stands in the scene at the end: shape, collision, hidden; no two objects of one shape
local function scene(w)
  local out, twice = {}, 0
  local seen = {}
  for _, o in pairs(w.objs) do
    if o.f.shapeName then
      if seen[o.f.shapeName] then twice = twice + 1 end
      seen[o.f.shapeName] = true
      out[#out + 1] = o.f.shapeName .. ' ' .. tostring(o.f.collisionType) .. ' ' .. tostring(o.hidden or false)
    end
  end
  table.sort(out)
  return table.concat(out, '\n'), twice, #out
end
local function same(a, b, what)
  if a == b then return check(true) end
  local la, lb = {}, {}
  for l in a:gmatch('[^\n]+') do la[#la + 1] = l end
  for l in b:gmatch('[^\n]+') do lb[#lb + 1] = l end
  for i = 1, math.max(#la, #lb) do
    if la[i] ~= lb[i] then
      return check(false, string.format('%s: line %d of %d/%d: one frame "%s", split "%s"', what, i, #la, #lb,
        tostring(la[i]), tostring(lb[i])))
    end
  end
end

-- the frame's calls of stream.lua at a tile change, a window move, a frame
local function win(c) return c[1] - 4, c[2] - 4, 8 end
local function go(w, c, wc) W = w; w.o.retarget(c[1], c[2]); w.o.updateFar(c[1], c[2], win(wc or c)) end
-- n frames (nil: to the end of the split); near: with stream.lua's call for the near objects, which may end the split
-- and then makes some; returns the frames
local function slices(w, n, near)
  W = w
  local k = 0
  while w.o.splitPending() and k < (n or 1e9) do
    k = k + 1
    local n0, made = state(w).stats.created + state(w).stats.deleted, w.made
    check(w.o.nearPending(1) and w.o.collidersPending() and w.o.pending(), 'the queue does not say it is waiting')
    if near and k % 3 == 0 then w.o.step(w.clock, 5) end
    check(not w.o.splitPending() or w.o.stepDels(w.clock, 5) == 0 and w.made == made
      and state(w).stats.created + state(w).stats.deleted == n0, 'something made while a split runs')
    w.o.settle(w.clock)
    check(k <= MAX_FRAMES, 'a split of over ' .. MAX_FRAMES .. ' frames')
    if k > MAX_FRAMES then break end
  end
  return k
end
-- some of the queues, the budget counted in looks at the clock: the same work in both copies
local function work(w, n)
  W = w
  state(w).sliceMs = 0
  local t = 0
  local function looks() t = t + 1; return t end
  w.o.step(looks, n)
  w.o.stepFar(looks, n)
end
local function settleAll(w)
  W = w
  slices(w, nil, true)
  for _ = 1, 400 do
    w.t = w.t + 600
    w.o.settle(w.clock)
    w.o.step(w.clock, nil); w.o.stepDels(w.clock, 1e9)
    w.o.stepFar(w.clock, nil); w.o.stepFarBld(w.clock, nil); w.o.stepFarTrees(w.clock, nil)
    w.o.dropCovered(w.clock, true); w.o.dropFarBld(w.clock); w.o.dropFarTrees(w.clock)
    w.o.flip(w.clock)
    if not (w.o.pending() or w.o.farPending() or w.o.farDoomedLeft() or w.o.flipPending() or w.o.farBldHeld()
      or w.o.farTreesHeld()) then break end
  end
end
local function compareSettled(a, b, what)
  settleAll(a); settleAll(b)
  local sa, ta, na = scene(a)
  local sb, tb = scene(b)
  check(ta == 0 and tb == 0, what .. ': a shape twice in the scene (' .. ta .. ', ' .. tb .. ')')
  check(na > 100, what .. ': an empty scene')
  same(sa, sb, what .. ', settled')
end

-- ---- 1. a drive: after every tile change the same decisions
local maxFrames = 0
for _, opt in ipairs({ {}, { FAR_ONCE = true }, { PARSE_MS = 0 }, { DYN_FLIP = false } }) do
  local a, b = world(0, opt), world(0.5, opt)
  local seed = 7
  local function rnd(n) seed = (seed * 1103515245 + 12345) % 2147483648; return math.floor(seed / 65536) % n end
  local c, wc = { 20, 20 }, { 20, 20 }
  go(a, c); go(b, c)
  check(not b.o.splitPending(), 'the first place is done at once')
  for n = 1, 40 do
    c = { c[1] + rnd(3) - 1, c[2] + (n % 2) }
    if n % 4 == 0 then wc = c end
    -- the queues all worked off, or only in part
    if n % 3 == 0 then compareSettled(a, b, 'drive ' .. n) else
      local m = 40 + rnd(300)
      work(a, m); work(b, m)
      same(decided(a), decided(b), 'before tile change ' .. n)
    end
    go(a, c, wc); go(b, c, wc)
    maxFrames = math.max(maxFrames, slices(b))
    same(decided(a), decided(b), 'tile change ' .. n)
  end
  compareSettled(a, b, 'end of the drive')
  check((state(b).stats.splits or 0) > 20, 'the drive never split')
  check((state(a).stats.splits or 0) == 0, 'SPLIT_MS 0 split')
end

-- ---- 2. interrupted at every slice
local from, to = { 20, 20 }, { 21, 20 }
local cases = {
  { 'nothing', function() end },
  { 'second tile change', function(w) go(w, { 21, 21 }) end },
  { 'a far second tile change', function(w) go(w, { 24, 23 }) end },
  { 'back to the first tile', function(w) go(w, from) end },
  { 'second tile change, no updateFar', function(w) w.o.retarget(21, 21) end },
  { 'jump near', function(w)                -- stream.jump: updateFar in apply(), then retarget and step
      w.o.farBefore(nil)
      w.o.updateFar(22, 22, 18, 18, 8)
      w.o.retarget(22, 22)
      w.o.step(w.clock, nil, 0)
      check(not w.o.splitPending(), 'a jump left a split')
    end },
  { 'jump in the same tile', function(w)
      w.o.updateFar(21, 20, 17, 16, 8)
      w.o.retarget(21, 20)
      w.o.step(w.clock, nil, 0)
      check(not w.o.splitPending(), 'a jump left a split')
    end },
  { 'jump far', function(w)
      w.o.dropAll()
      check(not w.o.splitPending(), 'dropAll left a split')
      w.o.updateFar(50, 45, 46, 41, 8)
      w.o.retarget(50, 45)
      w.o.step(w.clock, nil, 0)
    end },
  { 'jump far, the window files failed', function(w)       -- (no updateFar: the far things stay those of the tile left)
      w.o.dropAll()
      w.o.retarget(50, 45)
      w.o.step(w.clock, nil, 0)
    end },
  { 'window move', function(w)
      w.o.updateFar(21, 20, 19, 18, 8)
      for _, f in pairs(state(w).farLive) do
        if f.k == 0 then
          local inside = f.cx >= 19 and f.cx < 27 and f.cy >= 18 and f.cy < 26
          check((f.hidden or false) == (inside or f.pend or false), 'far tile not hidden with the window move')
        end
      end
    end },
  { 'refresh', function(w) w.o.refresh(false) end },
  { 'far refresh', function(w) w.o.FAR_BLD_RADIUS = 12; w.o.refreshFar() end },
  { 'setCollision', function(w) w.o.setCollision(2, { 'props/a' }) end },
  { 'off in the middle', function(w) w.o.SPLIT_MS = 0 end },
}
local SLICE = 1.5
for _, once in ipairs({ false, true }) do
  for _, case in ipairs(cases) do
    local k, over = 0, 0
    while over < 2 do      -- interrupted after k more frames (the odd ones with stream.lua's call: over sooner)
      local a, b = world(0, { FAR_ONCE = once }), world(SLICE, { FAR_ONCE = once })
      go(a, from); go(b, from)
      for _, w in ipairs({ a, b }) do
        if once then settleAll(w) else work(w, 300) end     -- (all there, or most of it still queued)
      end
      go(a, to); go(b, to)
      slices(b, k, k % 2 == 1)
      local running = b.o.splitPending()
      W = a; case[2](a)
      W = b; case[2](b)
      compareSettled(a, b, (once and 'FAR_ONCE, ' or '') .. case[1] .. ' after ' .. k .. ' slices')
      over = running and 0 or over + 1
      k = k + 1
    end
    check(k > 3, case[1] .. ': split too short to interrupt')
  end
end

-- the level unloaded in the middle, and loaded again
do
  local w = world(0.5)
  go(w, from)
  settleAll(w)
  go(w, to)
  slices(w, 2)
  check(w.o.splitPending(), 'no split to unload')
  w.o.clear()
  local left = 0
  for _, o in pairs(w.objs) do if o.f.shapeName then left = left + 1 end end
  check(left == 0 and not w.o.splitPending(), 'clear() left ' .. left .. ' objects or a split')
  local made = w.made
  for _ = 1, 20 do w.o.settle(w.clock) end
  check(w.made == made and not w.o.pending() and not w.o.farPending(), 'something queued or made after clear()')
  w.o.init(config(), 'L', createObject('SimGroup'))
  w.o.settle(w.clock)
  go(w, to)
  local a = world(0)
  go(a, to)
  compareSettled(a, w, 'loaded again')
end

-- an error in a slice: the split is dropped, the next tile change works
do
  local w = world(0.5)
  go(w, from); settleAll(w)
  local f = w.o.updateFarBld
  w.o.updateFarBld = function() error('made up') end
  W = w
  w.o.retarget(21, 20)
  local threw = 0
  for _ = 1, 100 do if not pcall(w.o.settle, w.clock) then threw = threw + 1 end end
  check(threw == 1 and not w.o.splitPending(), 'an error in a slice came ' .. threw .. ' times')
  w.o.updateFarBld = f
end

print(string.format('%d checks, a split of %d frames at most (0.5 ms, 0.05 ms a look at the clock)', checks, maxFrames))
if bad > 0 then error('retarget_split: ' .. bad .. ' failed') end
print('retarget_split: ok')
