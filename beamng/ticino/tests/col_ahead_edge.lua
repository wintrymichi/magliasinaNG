-- Outside the game: tries to break the collision cells along the way (objects.COL_AHEAD_M) against the 3 x 3 square.
-- col_ahead.lua makes a piece in every frame; here the frames are stream.lua's own: at 85 fps the gate lets a step in every
-- third frame, stepCols has COL_BUDGET_MS and a piece costs its triangles, and the rebuild waits for the whole queue.
-- Every case prints, for the square and for the cells ahead, the smallest distance from the car to a cell with collision
-- that the physics has not (live at the last be:reloadCollision) and the number of rebuilds.
--   luajit col_ahead_edge.lua       env: MOD (another mod/lua/ge/extensions), LEVEL (.../levels/ticino: its real cells,
--   with ROUTE = a file of "x y t" lines), STRICT=0 (print, never fail), CFG_NEED (another COL_NEED_M), US_TRI, FPS, GATE,
--   ROAD
local MOD = os.getenv('MOD') or arg[0]:gsub('[^/]*$', '') .. '../mod/lua/ge/extensions'
package.path = MOD .. '/?.lua;' .. arg[0]:gsub('[^/]*$', '') .. '../mod/lua/ge/extensions/?.lua;' .. package.path
local LEVEL, ROUTE = os.getenv('LEVEL'), os.getenv('ROUTE')
local US_TRI = tonumber(os.getenv('US_TRI') or 4.7)       -- createMesh 1.7 + the decode in Lua 3 (collision.py PIECE_TRIS)
local FPS, BUDGET = tonumber(os.getenv('FPS') or 85), 4   -- (stream.COL_BUDGET_MS)
local GATE = tonumber(os.getenv('GATE') or 2)            -- pace.QUIET (a frame that is not calm waits longer, up to 30)
local SIZE, OX, OY = 64, -7230, -4731
local floor, max, min, sqrt = math.floor, math.max, math.min, math.sqrt
function log(l, _, m) if l ~= 'I' then print(l, m) end end
function vec3(x, y, z) return { x = x, y = y, z = z } end

-- ---- the level: every cell but one in five; 1 to 7 pieces of 467 triangles (the mean of the level), or dense ones
local DENSE = false
local function has(a, b) return (a * 7 + b * 13) % 5 ~= 0 end
local TRI = string.char(0, 3, 0, 1, 0) .. string.rep('\0', 18) .. string.char(0, 0, 1, 0, 2, 0)
local realCells
function readFile(p)
  local a, b = p:match('/col/c_(%-?%d+)_(%-?%d+)%.bin$')
  if not a then return nil end
  if LEVEL then
    local f = io.open(LEVEL .. '/col/c_' .. a .. '_' .. b .. '.bin', 'rb')
    if not f then return nil end
    local s = f:read('*a'); f:close()
    return s
  end
  if not has(tonumber(a), tonumber(b)) then return nil end
  local n = DENSE and 10 or 1 + (a * 3 + b * 5) % 7
  return 'TCC1' .. string.char(0, 0, 0, 0, n, 0) .. TRI:rep(n)
end
FS = { fileExists = function() return true end, directoryExists = function() return true end }
if LEVEL then
  realCells = {}
  local f = io.popen('ls "' .. LEVEL .. '/col"')
  for l in f:lines() do local a, b = l:match('^c_(%-?%d+)_(%-?%d+)%.bin$'); if a then realCells[a .. '_' .. b] = true end end
  f:close()
  has = function(a, b) return realCells[a .. '_' .. b] or false end
end

local objs, id, now = {}, 0, 0                                   -- (now: the clock, ms)
function createObject(cls)
  id = id + 1
  local o = { id = id, cls = cls }
  function o:registerObject(n) self.name = n; objs[self.id] = self end
  function o:getID() return self.id end
  function o:delete() objs[self.id] = nil end
  function o:createMesh(t)
    self.tris = LEVEL and #t[1][1].faces / 3 or DENSE and 1200 or 467
    now = now + US_TRI / 1000 * self.tris
  end
  for _, f in ipairs({ 'addObject', 'setPosition', 'setRenderEnabled', 'setField', 'setHidden' }) do o[f] = function() end end
  return o
end
scenetree = { findObjectById = function(i) return objs[i] end, findObject = function() end }
local physics, reloads, tris = {}, 0, 0                        -- (tris: of all the rebuilds, 1,000)
be = { reloadCollision = function()
  reloads, physics = reloads + 1, {}
  for _, o in pairs(objs) do
    local a, b = (o.name or ''):match('^tc_col_(%-?%d+)_(%-?%d+)_')
    if a then physics[a .. '_' .. b] = true; tris = tris + o.tris / 1000 end
  end
end }
local objects = require('ticino/objects')
-- ROAD=metres: the cells along a road (objects.COL_ROAD_M) of a grid of streets 90 m apart, which the car takes no notice of
if os.getenv('ROAD') then
  local mm = require('ticino/minimap')
  mm.ready = function() return true end
  mm.pieces = function(x, y, r, fn)
    for k = floor((x - r) / 90), floor((x + r) / 90) do
      for q = floor((y - r) / 90), floor((y + r) / 90) do
        fn({ k * 90, q * 90, k * 90 + 90, q * 90 }, 0, 2)
        fn({ k * 90, q * 90, k * 90, q * 90 + 90 }, 0, 2)
      end
    end
  end
  objects.COL_ROAD_M = tonumber(os.getenv('ROAD'))
end
if os.getenv('CFG_NEED') then objects.COL_NEED_M = tonumber(os.getenv('CFG_NEED')) end
local function clock() return now end

local function gap(x, y)                -- to the nearest cell with collision that the physics has not
  local i, j, w = floor((x - OX) / SIZE), floor((y - OY) / SIZE), 1e9
  for a = i - 2, i + 2 do for b = j - 2, j + 2 do
    if has(a, b) and not physics[a .. '_' .. b] then
      local x0, y0 = OX + a * SIZE, OY + b * SIZE
      w = min(w, sqrt(max(x0 - x, 0, x - x0 - SIZE) ^ 2 + max(y0 - y, 0, y - y0 - SIZE) ^ 2))
    end
  end end
  return w
end

local function init(ahead)
  for k in pairs(objs) do objs[k] = nil end
  physics, reloads, now, tris = {}, 0, 0, 0
  objects.COL_AHEAD_M = ahead
  local cells = {}
  if LEVEL then for k in pairs(realCells) do cells[#cells + 1] = k end
  else for a = 0, 260 do for b = 0, 260 do if has(a, b) then cells[#cells + 1] = a .. '_' .. b end end end end
  objects.init({ origin = { OX, OY }, colCell = SIZE, colRadius = 1, colCells = cells, colGroundTypes = { 'default' }, cell = 256,
                 square = 1.5, tiles = {}, far = {} }, 'ticino', createObject('SimGroup'))
end

-- path: { x, y, jump = true (a jump of the streamer: everything made in its pause), away = true (free camera: no
-- update), refresh = true (tiles came from the server), other = { x, y } (another car) }
-- Returns the smallest gap, the rebuilds, the frames with a gap of 0, the smallest gap of the other car, the frame of the
-- smallest gap and the ms of all the rebuilds (7.2 + 0.21 per 1,000 triangles: objects.lua, COL_AHEAD_M).
local function run(ahead, path)
  init(ahead)
  local worst, holes, other, lastWork, at = 1e9, 0, 1e9, -9, nil
  for n, p in ipairs(path) do
    now = max(now, n * 1000 / FPS)
    if n == 1 or p.jump then
      objects.updateCols(p[1], p[2], true)
      objects.stepCols(clock)
      objects.reloadCollisionIfDirty(clock)
      lastWork = n
    elseif not p.away then
      local gate = n - lastWork > GATE
      if p.refresh then objects.updateCols(objects._S().colXY[1], objects._S().colXY[2], true) end    -- (as M.refresh)
      objects.updateCols(p[1], p[2])
      if objects.colsPending() then
        if gate then objects.stepCols(clock, BUDGET); lastWork = n end
      elseif objects.colDirty() and objects.colUrgent() and gate then
        objects.reloadCollisionIfDirty(clock); lastWork = n
      end
    end
    if not p.away then
      local g = gap(p[1], p[2])
      if g < worst then worst, at = g, n end
      if g == 0 then holes = holes + 1 end
    end
    if p.other then other = min(other, gap(p.other[1], p.other[2])) end
  end
  return worst, reloads, holes, other, at, reloads * 7.2 + tris * 0.21
end
-- the module's own state (M.refresh needs the tiles' files): the upvalue S
function objects._S()
  for i = 1, 60 do local n, v = debug.getupvalue(objects.updateCols, i); if n == 'S' then return v end end
end

-- ---- the paths
local dt = 1 / FPS
local function drive(x, y, h, v, secs, steer, opt)          -- steer(t) -> rad/s, v(t) or a number
  local p, t = {}, 0
  while t < secs do
    local s = type(v) == 'function' and v(t) or v
    h = h + (steer and steer(t) or 0) * dt
    x, y, t = x + s * dt * math.cos(h), y + s * dt * math.sin(h), t + dt
    p[#p + 1] = opt and opt(x, y, t, h) or { x, y }
  end
  return p
end
local function join(a, b) for _, p in ipairs(b) do a[#a + 1] = p end return a end
local X, Y = 500, 200
local cases = {}
local function case(name, path, dense) cases[#cases + 1] = { name, path, dense } end
if not LEVEL then
  case('standing still', drive(X, Y, 0, 0, 20))
  case('spinning, 2 m circle', drive(X, Y, 0, 4, 60, function() return 2 end))
  case('straight 33 m/s', drive(X, Y, 1.89, 33, 60))
  case('straight 33 m/s, dense', drive(X, Y, 1.89, 33, 60), true)
  case('straight 250 km/h', drive(X, Y, 1.89, 69.4, 60))
  case('straight 250 km/h, dense', drive(X, Y, 1.89, 69.4, 60), true)
  case('reversing 10 m/s after 20', drive(X, Y, 0.4, function(t) return t % 24 < 12 and 20 or -10 end, 72))
  case('sideways slide', drive(X, Y, 0.4, 25, 60, function(t) return t % 6 < 0.4 and (t % 12 < 6 and 3.9 or -3.9) or 0 end))
  case('U-turn at 25 m/s', drive(X, Y, 0.4, 25, 60, function(t) return t % 10 < 3 and math.pi / 3 or 0 end))
  case('U-turn at 25 m/s, dense', drive(X, Y, 0.4, 25, 60, function(t) return t % 10 < 3 and math.pi / 3 or 0 end), true)
  case('crawl over a border', drive(OX + 121 * SIZE, Y, 0, function(t) return t % 8 < 4 and 1.5 or -1.5 end, 60))
  case('jump (spawn, far)', join(drive(X, Y, 1, 33, 10), join({ { 2500, 900, jump = true } }, drive(2500, 900, 1, 33, 20))))
  case('free camera away', drive(X, Y, 1, function(t) return (t < 10 or t > 15) and 25 or 0 end, 30, nil,
    function(x, y, t) return { x, y, away = t > 10 and t < 15 or nil } end))
  case('tiles arrive (refresh)', drive(X, Y, 1.89, 33, 60, nil,
    function(x, y, t) return { x, y, refresh = floor(t / 3) ~= floor((t - dt) / 3) or nil } end))
end
if ROUTE then
  local pts = {}
  for l in io.lines(ROUTE) do local x, y, t = l:match('(%S+) (%S+) (%S+)'); pts[#pts + 1] = { tonumber(x), tonumber(y), tonumber(t) } end
  local function along(v)
    local p, i, u = {}, 1, 0
    while i < #pts do
      local a, b = pts[i], pts[i + 1]
      local d = sqrt((b[1] - a[1]) ^ 2 + (b[2] - a[2]) ^ 2)
      if d > 200 then p[#p + 1] = { b[1], b[2], jump = true }; i, u = i + 1, 0
      else
        p[#p + 1] = { a[1] + (b[1] - a[1]) * u / max(d, 1e-6), a[2] + (b[2] - a[2]) * u / max(d, 1e-6) }
        u = u + (v or d / max(b[3] - a[3], 0.05)) * dt
        while i < #pts and u >= d do
          u, i = u - d, i + 1
          if i < #pts then a, b = pts[i], pts[i + 1]; d = sqrt((b[1] - a[1]) ^ 2 + (b[2] - a[2]) ^ 2); if d > 200 then break end end
        end
      end
    end
    return p
  end
  case('the route, its own speed', along(nil))
  case('the route at 33 m/s', along(33))
  case('the route at 250 km/h', along(69.4))
end

local bad = 0
local function check(ok, what) if not ok then bad = bad + 1; print('BAD  ' .. what) end end
for _, c in ipairs(cases) do
  DENSE = c[3] or false
  local w0, n0, h0, _, a0, c0 = run(0, c[2])
  local w1, n1, h1, _, a1, c1 = run(160, c[2])
  print(string.format('%-28s square: %3.0f m, %3d rebuilds (%4.0f ms), %d frames in a missing cell; ahead: %3.0f m, %3d (%4.0f ms), %d%s', c[1],
    w0, n0, c0, h0, w1, n1, c1, h1, LEVEL and string.format('   (at %.0f,%.0f / %.0f,%.0f)', c[2][a0][1], c[2][a0][2], c[2][a1][1], c[2][a1][2]) or ''))
  check(h1 <= h0, c[1] .. ': the car in a cell that is not there')
  check(w1 >= min(w0 - 8, 30), c[1] .. ': nearer to a missing cell than with the square')
  check(h0 > 0 or n1 <= max(n0 * 1.3, n0 + 2), c[1] .. ': more rebuilds than with the square')
end

if not LEVEL then
  DENSE = false
  -- small moves anywhere in a cell (a yard, a donut, parking): the most rebuilds of any place
  local function sweep(r, v)
    local m0, m1, s0, s1, at = 0, 0, 0, 0, nil
    for gx = 0, 56, 8 do for gy = 4, 60, 8 do
      local p = drive(OX + 120 * SIZE + gx, OY + 77 * SIZE + gy, 0, v, 40, function() return v / r end)
      local _, a = run(0, p)
      local _, b = run(160, p)
      m0, s0, s1 = max(m0, a), s0 + a, s1 + b
      if b > m1 then m1, at = b, gx .. ',' .. gy end
    end end
    print(string.format('circles of %2d m, 64 places    square: at most %d rebuilds in 40 s (sum %d); ahead: at most %d (sum %d), at %s',
      r, m0, s0, m1, s1, at or '-'))
    check(m1 <= m0 + 4, 'circles of ' .. r .. ' m: rebuild after rebuild')
  end
  sweep(4, 5); sweep(8, 8); sweep(15, 10)
  -- a teleport or a change of car inside the window (no jump of the streamer): frames until the cells there are in
  local s = {}
  for k, ahead in ipairs({ 0, 160 }) do
    s[k] = {}
    for _, d in ipairs({ 30, 60, 100, 300 }) do
      local p = drive(X, Y, 0, 0, 1)
      join(p, drive(X + d, Y + d / 3, 0, 0, 3))
      local w, _, h = run(ahead, p)
      s[k][#s[k] + 1] = string.format('%d m: %.0f m, %d frames', d, w, h)
    end
  end
  print('teleport, square: ' .. table.concat(s[1], '; ') .. '\nteleport, ahead:  ' .. table.concat(s[2], '; '))
  -- another car (traffic, a second player) at a distance behind or before the player's
  for _, d in ipairs({ -30, -50, -60, -80, -100, 50, 80, 120 }) do
    local n = { 0, 0 }
    for k, ahead in ipairs({ 0, 160 }) do
      local p = drive(X, Y, 1.89, 20, 60, nil, function(x, y, _, h) return { x, y, other = { x + d * math.cos(h), y + d * math.sin(h) } } end)
      init(ahead)
      local real, out, tot = gap, 0, 0
      gap = function(x, y) local g = real(x, y); tot = tot + 1; if g == 0 then out = out + 1 end return g end
      run(ahead, p)
      gap = real
      n[k] = out / (#p) * 100
    end
    print(string.format('another car %4d m along the way: in a missing cell %2.0f %% of the time with the square, %2.0f %% ahead', d, n[1], n[2]))
  end
  -- clear() and the next level
  init(160)
  objects.updateCols(X, Y, true); objects.stepCols(clock); objects.reloadCollisionIfDirty(clock)
  objects.updateCols(X + 60, Y); objects.stepCols(clock, 0)
  objects.clear()
  local left = 0
  for _, o in pairs(objs) do if (o.name or ''):find('^tc_col_') then left = left + 1 end end
  check(left == 0, 'clear() left ' .. left .. ' pieces')
  objects.updateCols(X + 60, Y); objects.stepCols(clock); objects.reloadCollisionIfDirty(clock)
  check(gap(X + 60, Y) >= 54, 'after clear() the cells are not made again')
end
if bad > 0 and os.getenv('STRICT') ~= '0' then error('col_ahead_edge: ' .. bad .. ' failed') end
print(bad > 0 and 'col_ahead_edge: ' .. bad .. ' BAD' or 'col_ahead_edge: ok')
