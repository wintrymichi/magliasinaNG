-- Outside the game: every collision piece in the scene must belong to a cell the streamer knows (objects.lua, _setCols and
-- stepCols). A cell half made when the wanted set changed was queued again and made twice; its first pieces stayed.
--   luajit col_leak.lua
package.path = arg[0]:gsub('[^/]*$', '') .. '../mod/lua/ge/extensions/?.lua;' .. package.path
function log() end
function vec3(x, y, z) return { x = x, y = y, z = z } end
FS = { fileExists = function() return true end, directoryExists = function() return true end }
local TRI = string.char(0, 3, 0, 1, 0) .. string.rep('\0', 18) .. string.char(0, 0, 1, 0, 2, 0)
function readFile(p) return p:find('/col/c_', 1, true) and 'TCC1' .. string.char(0, 0, 0, 0, 10, 0) .. TRI:rep(10) or nil end
local objs, id, now, made = {}, 0, 0, 0
function createObject()
  id = id + 1
  local o = { id = id }
  function o:registerObject(n) self.name = n or ''; objs[self.id] = self end
  function o:getID() return self.id end
  function o:delete() objs[self.id] = nil end
  function o:createMesh(t) now, made, self.faces = now + 3, made + 1, #t[1][1].faces .. ' ' .. t[1][1].material end
  for _, f in ipairs({ 'addObject', 'setPosition', 'setRenderEnabled', 'setField', 'setHidden' }) do o[f] = function() end end
  return o
end
scenetree = { findObjectById = function(i) return objs[i] end, findObject = function() end }
be = { reloadCollision = function() end }
local objects = require('ticino/objects')
local cells = {}
for a = 0, 80 do for b = 0, 80 do cells[#cells + 1] = a .. '_' .. b end end
local function sceneOf()            -- name and faces of every piece
  local t = {}
  for _, o in pairs(objs) do if (o.name or ''):match('^tc_col_') then t[#t + 1] = o.name .. ' ' .. o.faces end end
  table.sort(t)
  return table.concat(t, '\n')
end
local before
for _, case in ipairs({ { 0, false }, { 0, true }, { 160, false }, { 160, true } }) do
  local ahead = case[1]
  objs, made = {}, 0
  objects.COL_AHEAD_M, objects.COL_PREPARE = ahead, case[2]
  objects.init({ origin = { 0, 0 }, colCell = 64, colRadius = 1, colCells = cells, colGroundTypes = { 'default' }, cell = 256,
                 square = 1.5, tiles = {}, far = {} }, 'ticino', createObject())
  local clock = function() return now end
  objects.updateCols(1000, 1000, true); objects.stepCols(clock)
  for n = 1, 1500 do                      -- fast, one or two pieces a step: the set changes with a cell half made
    objects.updateCols(1000 + n * 1.5, 1000 + n)
    if n % 3 == 0 then objects.stepCols(clock, 4) elseif objects.colsPending() then objects.prepareCols() end
  end
  objects.stepCols(clock)
  local col
  for i = 1, 60 do local k, v = debug.getupvalue(objects.updateCols, i); if k == 'S' then col = v.col end end
  local known, scene = 0, 0
  for _, ids in pairs(col.live) do known = known + #ids end
  for _, o in pairs(objs) do if (o.name or ''):match('^tc_col_') then scene = scene + 1 end end
  assert(known > 0 and scene == known, string.format('COL_AHEAD_M %d: %d pieces in the scene, %d known', ahead, scene, known))
  -- read ahead or not (COL_PREPARE): the same pieces
  if case[2] then assert(sceneOf() == before, 'COL_PREPARE: other pieces') end
  before = sceneOf()
end
print('col leak ok')
