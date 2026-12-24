-- Outside the game: a cell file with a tunnel far under a mountain road (collision.py, TCC2) gives every piece its height.
--   luajit col_lift.lua <cell file>          prints the lowest and highest z of each piece
package.path = arg[0]:gsub('[^/]*$', '') .. '../mod/lua/ge/extensions/?.lua;' .. package.path
function log() end
function vec3(x, y, z) return { x = x, y = y, z = z } end
FS = { fileExists = function() return true end, directoryExists = function() return true end }
local f = assert(io.open(arg[1], 'rb')); local data = f:read('*a'); f:close()
function readFile(p) return p:find('/col/c_', 1, true) and data or nil end
local objs, id = {}, 0
function createObject()
  id = id + 1
  local o = { id = id }
  function o:registerObject() objs[#objs + 1] = self end
  function o:getID() return self.id end
  function o:createMesh(t) self.mesh = t[1][1] end
  function o:setPosition(p) self.z = p.z end
  for _, n in ipairs({ 'addObject', 'delete', 'setRenderEnabled', 'setField', 'setHidden' }) do o[n] = function() end end
  return o
end
scenetree = { findObjectById = function() end, findObject = function() end }
be = { reloadCollision = function() end }
local objects = require('ticino/objects')
objects.init({ origin = { 0, 0 }, colCell = 64, colRadius = 0, colCells = { '0_0' }, colGroundTypes = { 'default', 'ASPHALT' },
               cell = 256, square = 1.5, tiles = {}, far = {} }, 'ticino', createObject())
objects.updateCols(10, 10, true); objects.stepCols(os.clock)
for _, o in ipairs(objs) do
  if o.mesh then
    local lo, hi = 1e9, -1e9
    for _, v in ipairs(o.mesh.verts) do lo, hi = math.min(lo, v.z), math.max(hi, v.z) end
    print(string.format('%.2f %.2f %s', o.z + lo, o.z + hi, o.mesh.material))
  end
end
