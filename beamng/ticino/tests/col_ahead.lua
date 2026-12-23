-- Outside the game: the collision cells along the way (objects.COL_AHEAD_M) against the 3 x 3 square, on a made-up level.
-- At every metre of a winding drive (and at 33 m/s with the pieces made a frame at a time) every cell with collision near
-- the car must be in the physics, i.e. live at the last be:reloadCollision; and there must be far fewer rebuilds.
--   luajit col_ahead.lua      (or: python luajit.py col_ahead.lua)
package.path = arg[0]:gsub('[^/]*$', '') .. '../mod/lua/ge/extensions/?.lua;' .. package.path
local SIZE, OX, OY = 64, -7230, -4731
local function has(a, b) return (a * 7 + b * 13) % 5 ~= 0 end          -- (one cell in five has no collision)
function log(l, _, m) if l ~= 'I' then print(l, m) end end
function vec3(x, y, z) return { x = x, y = y, z = z } end
-- one piece: a triangle
local cellFile = 'TCC1' .. string.char(0, 0, 0, 0, 1, 0, 0, 3, 0, 1, 0) .. string.rep('\0', 18) .. string.char(0, 0, 1, 0, 2, 0)
function readFile(p)
  local a, b = p:match('/col/c_(%-?%d+)_(%-?%d+)%.bin$')
  return a and has(tonumber(a), tonumber(b)) and cellFile or nil
end
FS = { fileExists = function() return true end, directoryExists = function() return true end }
local objs, id = {}, 0
function createObject(cls)
  id = id + 1
  local o = { id = id, cls = cls }
  function o:registerObject(n) self.name = n; objs[self.id] = self end
  function o:getID() return self.id end
  function o:delete() objs[self.id] = nil end
  for _, f in ipairs({ 'addObject', 'createMesh', 'setPosition', 'setRenderEnabled', 'setField' }) do o[f] = function() end end
  return o
end
scenetree = { findObjectById = function(i) return objs[i] end, findObject = function() end }
local physics, reloads = {}, 0
be = { reloadCollision = function()
  reloads, physics = reloads + 1, {}
  for _, o in pairs(objs) do
    local a, b = (o.name or ''):match('^tc_col_(%-?%d+)_(%-?%d+)_')
    if a then physics[a .. '_' .. b] = true end
  end
end }
local objects = require('ticino/objects')
local clock = function() return 0 end

local function run(ahead, path)
  local cells = {}
  for a = 60, 200 do for b = 20, 200 do if has(a, b) then cells[#cells + 1] = a .. '_' .. b end end end
  for k in pairs(objs) do objs[k] = nil end
  physics, reloads = {}, 0
  objects.COL_AHEAD_M = ahead
  objects.init({ origin = { OX, OY }, colCell = SIZE, colRadius = 1, colCells = cells, colGroundTypes = { 'default' }, cell = 256,
                 square = 1.5, tiles = {}, far = {} }, 'ticino', createObject('SimGroup'))
  local worst = 1e9
  for n, p in ipairs(path) do
    objects.updateCols(p[1], p[2], n == 1 or p.jump)
    if n == 1 or p.jump then objects.stepCols(clock) else objects.stepCols(clock, -1) end      -- (-1: one piece a frame)
    if objects.colUrgent() and not objects.colsPending() then objects.reloadCollisionIfDirty(clock) end
    -- the nearest cell with collision that the physics has not
    local i, j = math.floor((p[1] - OX) / SIZE), math.floor((p[2] - OY) / SIZE)
    for a = i - 2, i + 2 do
      for b = j - 2, j + 2 do
        if has(a, b) and not physics[a .. '_' .. b] then
          local x0, y0 = OX + a * SIZE, OY + b * SIZE
          local dx, dy = math.max(x0 - p[1], 0, p[1] - x0 - SIZE), math.max(y0 - p[2], 0, p[2] - y0 - SIZE)
          worst = math.min(worst, math.sqrt(dx * dx + dy * dy))
        end
      end
    end
  end
  local live = 0
  for _, o in pairs(objs) do if (o.name or ''):find('^tc_col_') then live = live + 1 end end
  return worst, reloads, live
end

local STEP = 33 / 60                    -- m a frame
local straight, bends, back = {}, {}, {}
for i = 0, 8000 do straight[#straight + 1] = { 3820 - i * STEP * 0.312, 4834 - i * STEP * 0.95 } end
do
  local x, y, h = 0, 0, 0.3
  for i = 0, 12000 do
    h = h + 0.012 * math.sin(i / 90) + 0.004 * math.sin(i / 23)
    x, y = x + STEP * math.cos(h), y + STEP * math.sin(h)
    bends[#bends + 1] = { x, y, jump = i == 6000 or nil }
    if i == 5999 then x, y = 1500, 1500 end
  end
end
for i = 0, 3000 do back[#back + 1] = { 500 + 150 * math.sin(i / 200), 40 * math.sin(i / 90) } end    -- back and forth in a yard
local bad = 0
for _, t in ipairs({ { 'straight', straight, 0.45 }, { 'bends', bends, 0.75 }, { 'back and forth', back, 1.01 } }) do
  local w0, n0 = run(0, t[2])
  local w1, n1, live = run(160, t[2])
  local ok = w1 >= 45 and w1 >= w0 - 8 and n1 <= n0 * t[3]
  print(string.format('%s %-15s square: %3d rebuilds, nearest missing cell %.0f m; ahead: %3d rebuilds, %.0f m, %d pieces live at the end',
    ok and 'ok ' or 'BAD', t[1], n0, w0, n1, w1, live))
  if not ok then bad = bad + 1 end
end
-- standing still changes nothing
do
  local n = run(160, { straight[1] })
  local r = reloads
  for _ = 1, 600 do objects.updateCols(straight[1][1], straight[1][2]) end
  if reloads ~= r or objects.colsPending() then bad = bad + 1; print('BAD standing still') end
end
if bad > 0 then error('col_ahead: ' .. bad .. ' failed') end
print('col_ahead: ok')
