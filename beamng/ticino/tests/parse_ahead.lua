-- The tile files read ahead a slice at a time (objects.lua prefetch, forest.lua FAST_ROWS): the same entries and the same
-- numbers, bit for bit, as decoded whole; no frame past its budget; nothing left to decode at the tile change; the
-- tiles in use never dropped from the cache.
--   python tests/luajit.py tests/parse_ahead.lua [<folder with levels/ticino/tiles>]   (made-up tiles without it)
local here = arg[0]:gsub('[^/]*$', '')
package.path = here .. '../mod/lua/ge/extensions/?.lua;' .. package.path
local FILES, reads = {}, {}
package.loaded['ticino/files'] = { map = function(p) return p end, near = function() return true end,
  ready = function() return true end, serving = function() return false end }
function readFile(p) reads[p] = (reads[p] or 0) + 1; return FILES[p] end
function log(l, _, m) if l ~= 'I' then error(m) end end
function vec3(x, y, z) return { x = x, y = y, z = z } end
-- sim_stream.lua's decoder, copied small
local decoded = 0
function jsonDecode(s)
  decoded = decoded + 1
  local pos, val = 1, nil
  local function ws() pos = s:find('[^ \t\r\n]', pos) or #s + 1 end
  val = function()
    ws()
    local c = s:sub(pos, pos)
    if c == '{' or c == '[' then
      local t, close = {}, c == '{' and '}' or ']'
      pos = pos + 1; ws()
      if s:sub(pos, pos) == close then pos = pos + 1; return t end
      while true do
        if c == '{' then local k = val(); ws(); assert(s:sub(pos, pos) == ':'); pos = pos + 1; t[k] = val() else t[#t + 1] = val() end
        ws()
        local d = s:sub(pos, pos); pos = pos + 1
        if d == close then return t end
        assert(d == ',', 'json')
      end
    elseif c == '"' then
      local out, e = {}, pos + 1
      while s:sub(e, e) ~= '"' do
        assert(e <= #s, 'json')
        if s:sub(e, e) == '\\' then e = e + 1 end
        out[#out + 1] = s:sub(e, e); e = e + 1
      end
      pos = e + 1
      return table.concat(out)
    end
    local e = s:find('[,%]}]', pos) or #s + 1
    local w = s:sub(pos, e - 1); pos = e
    if w == 'true' then return true elseif w == 'false' then return false elseif w == 'null' then return nil end
    return assert(tonumber(w), 'json')
  end
  return val()
end
local function same(a, b, path)
  if type(a) ~= type(b) then error(path .. ': ' .. type(a) .. ' / ' .. type(b)) end
  if type(a) ~= 'table' then assert(a == b, path); return end
  for k, v in pairs(a) do same(v, b[k], path .. '.' .. tostring(k)) end
  for k in pairs(b) do assert(a[k] ~= nil, path .. ' extra ' .. tostring(k)) end
end
local objects, forest = require('ticino/objects'), require('ticino/forest')
local function objPath(x, y) return string.format('/levels/L/tiles/o_%d_%d.json', x, y) end
local function treePath(x, y) return string.format('/levels/L/tiles/t_%d_%d.trees.json', x, y) end

-- ---- the tiles: real ones, or made up
local keys, real = {}, arg[1]
math.randomseed(7)
if real then
  for f in io.popen('ls "' .. real .. '/levels/ticino/tiles"'):lines() do
    local kind, x, y = f:match('^([ot])_(%-?%d+)_(%-?%d+)%.')
    if kind then
      local h = io.open(real .. '/levels/ticino/tiles/' .. f, 'rb')
      FILES[(kind == 'o' and objPath or treePath)(x, y)] = h:read('*a'); h:close()
      keys[x .. '_' .. y] = true
    end
  end
else
  local groups = { 'buildings', 'props/street_life', 'roads/surfaces' }
  for x = -9, 21 do for y = -9, 9 do
    local o, t = {}, {}
    for i = 1, 40 do
      o[i] = string.format('{"class":"TSStatic","shapeName":"/levels/L/a{%d}\\"b\\\\.cdae","p":[%.2f,%.3f,%.4f],"g":"%s","r":%d,'
        .. '"n":{"a":[1,{"b":"}"}]},"col":%s}', i, math.random() * 9e3 - 4e3, -i, math.random(), groups[i % 3 + 1],
        i % 7, i % 2 == 0 and 'true' or 'false')
    end
    for i = 1, 300 do
      t[i] = string.format('[%d,%.3f,%.2f,%.1f%s]', i % 5, math.random() * 2e4 - 1e4, math.random() * 2e4, math.random() * 900,
        ({ '', ',-0.0', ',359.9,1.25', ',90,1e-1', ',12.5,0.123456789012345678,3.25,-4.5' })[i % 5 + 1])
    end
    FILES[objPath(x, y)] = '[' .. table.concat(o, ', ') .. ']\n'
    FILES[treePath(x, y)] = '[' .. table.concat(t, ',') .. ']'
    keys[x .. '_' .. y] = true
  end end
  FILES[objPath(0, 0)] = '[]'
  FILES[objPath(1, 0)] = '[{"a":1},{"b":'                        -- cut short: no entry of it, as a whole decode
  FILES[objPath(2, 0)] = nil
end

-- ---- objects: whole against sliced
local cfg = function() return { tiles = keys, forestTiles = keys, maxRadius = 6, collisionRadius = 1, origin = { 0, 0 },
  forestTypes = { 'oak' } } end
local tick = 0
local function clock() tick = tick + 1; return tick end           -- a look at the clock is a ms: every slice is cut
local group = { addObject = function() end }
local whole, n = {}, 0
objects.PARSE_MS = 0
objects.init(cfg(), 'L', group)
for k in pairs(keys) do local x, y = k:match('(.-)_(.*)'); whole[k] = objects._tile(tonumber(x), tonumber(y)) or false end
objects.PARSE_MS = 2
objects.init(cfg(), 'L', group)
local slices = 0
for k in pairs(keys) do
  local x, y = k:match('(.-)_(.*)')
  local got
  for _ = 1, 1e6 do
    got = objects._tile(tonumber(x), tonumber(y), clock, 2)
    slices = slices + 1
    if got or objects._tile(tonumber(x), tonumber(y), clock, 2) then break end
    if whole[k] == false then break end
  end
  same(whole[k], got or objects._tile(tonumber(x), tonumber(y)) or false, k)
  n = n + 1
end
print(string.format('objects: %d tiles the same in %d slices', n, slices))

-- ---- trees: old parser against new
local rowsN, treeN = 0, 0
local t = 0
local function run(fast)
  forest.FAST_ROWS, forest.POOL_WARM = fast, 0
  forest.init(cfg(), 'L', function() end)
  collectgarbage('collect'); collectgarbage('stop')
  local kb, c0, out = collectgarbage('count'), os.clock(), {}
  for k in pairs(keys) do if FILES['/levels/L/tiles/t_' .. k .. '.trees.json'] then out[k] = forest.parseRows(k) end end
  local ms, made = (os.clock() - c0) * 1000, collectgarbage('count') - kb
  collectgarbage('restart'); collectgarbage('collect')
  local live = collectgarbage('count') - kb
  c0 = os.clock(); collectgarbage('collect')
  print(string.format('trees, %s: %.0f ms, %.0f MB made, %.0f MB kept, a full collection with them %.1f ms',
    fast and 'FAST_ROWS' or 'as before', ms, made / 1024, live / 1024, (os.clock() - c0) * 1000))
  return out
end
local a = run(false)
local b = run(true)
for k, r in pairs(a) do
  local f = b[k]
  assert(r.n == f.n, k .. ' rows')
  for i = 1, r.n * 6 do if r[i] ~= f.d[i] then error(k .. ' number ' .. i .. ': ' .. r[i] .. ' / ' .. f.d[i]) end end
  same(r.lean or {}, f.lean or {}, k .. ' lean')
  rowsN, treeN = rowsN + r.n, treeN + 1
end
forest.init(cfg(), 'L', function() end)                          -- and cut into slices
for k, r in pairs(a) do
  local f, calls = nil, 0
  repeat f = forest.parseRows(k, clock, 2); calls = calls + 1 until f
  assert(f.n == r.n and (r.n < 200 or calls > 1), k .. ' slices')
  for i = 1, r.n * 6 do assert(r[i] == f.d[i]) end
end
print(string.format('trees: %d tiles, %d rows the same bit for bit', treeN, rowsN))

-- ---- a straight drive: all read ahead, so the tile change decodes nothing; no tile in use read twice
if not real then
  for _, cacheTiles in ipairs({ 400, 250 }) do
    objects.CACHE_TILES = cacheTiles
    objects.init(cfg(), 'L', group)
    objects.retarget(0, 0)
    reads = {}
    for x = 0, 13 do
      local frames = 0
      while objects.prefetch(1, clock, 2) > 0 do frames = frames + 1; assert(frames < 1e5) end
      local before, sync = decoded, objects.counts().tilesSync
      objects.retarget(x + 1, 0)
      assert(decoded == before and objects.counts().tilesSync == sync, 'decoded in the frame of the tile change')
    end
    for p, c in pairs(reads) do assert(c == 1 or p == objPath(2, 0), p .. ' read ' .. c .. ' times') end
  end
  objects.CACHE_KEEP_NEAR = false                                -- as before: the light preset read them again
  objects.init(cfg(), 'L', group); objects.retarget(0, 0); reads = {}
  local twice = 0
  for x = 0, 13 do while objects.prefetch(1, clock, 2) > 0 do end; objects.retarget(x + 1, 0) end
  for _, c in pairs(reads) do if c > 1 then twice = twice + 1 end end
  assert(twice > 0)
  print('cache: no tile in use read twice (before:', twice, 'with 250)')
end
print('parse ahead ok')
