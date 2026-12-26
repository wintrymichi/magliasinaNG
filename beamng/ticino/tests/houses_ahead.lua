-- Outside the game: after a jump the houses beyond the near ring are made before the rest of their ring
-- (objects.lua HOUSES_AHEAD), so that the far houses over them can go; the near ring still comes first, whole.
--   python3 tests/luajit.py tests/houses_ahead.lua     (pip install lupa)
EXT = (arg and arg[0] or ''):gsub('[^/]*$', '') .. '../mod/lua/ge/extensions'
package.path = (EXT:match('^%.%.') and 'mod/lua/ge/extensions' or EXT) .. '/?.lua;' .. package.path
function log() end
local made, n = {}, 0
function createObject()
  n = n + 1
  local o = { id = n }
  function o:setField(k, _, v) if k == 'shapeName' then made[#made + 1] = v end end
  function o:setPosition() end
  function o:registerObject() end
  function o:getID() return self.id end
  function o:setHidden() end
  function o:delete() end
  return o
end
scenetree = { findObjectById = function() return nil end, MissionGroup = { addObject = function() end } }
function vec3(x, y, z) return { x = x, y = y, z = z } end
function readFile(p) return p:find('/tiles/o_', 1, true) and p or nil end
function jsonDecode(p)
  local x, y = p:match('o_(%-?%d+)_(%-?%d+)%.json$')
  local d = math.max(math.abs(tonumber(x)), math.abs(tonumber(y)))
  local t = {}
  for _, g in ipairs({ 'walls', 'buildings/relief', 'buildings' }) do      -- (the houses last in the file)
    t[#t + 1] = { class = 'TSStatic', g = g, r = 6, collisionType = 'None', p = { 0, 0, 0 },
                  shapeName = d .. (g == 'buildings' and 'H' or 'x') }
  end
  return t
end
local objects = require('ticino/objects')
local tiles = {}
for y = -8, 8 do for x = -8, 8 do tiles[x .. '_' .. y] = true end end

-- the place in the queue of the last house and of the last other object of each ring
local function jump(ahead)
  made = {}
  objects.HOUSES_AHEAD = ahead
  objects.init({ tiles = tiles, maxRadius = 6, origin = { 0, 0 }, cell = 256, square = 1.5, collisionRadius = 1,
                 colCell = 64 }, 'L', { addObject = function() end })
  objects.retarget(0, 0)
  objects.step(function() return 0 end, nil)
  local last = {}
  for i, m in ipairs(made) do last[m] = i end
  assert(#made == 13 * 13 * 3, 'made ' .. #made)
  return last
end
local AHEAD = objects.HOUSES_AHEAD
local a, b = jump(0), jump(AHEAD)
for d = 0, 1 do
  assert(b[d .. 'x'] <= 27 and b[d .. 'H'] <= 27, 'the near ring comes first, whole')
end
for d = 2, 6 do
  assert(b[d .. 'H'] < b[d .. 'x'] and b[d .. 'H'] < a[d .. 'H'], 'ring ' .. d .. ': the houses are not ahead')
  if d > 2 then assert(b[d .. 'H'] > b[(d - 1) .. 'H'], 'nearer houses first') end
end
print(string.format('houses ahead ok: ring 3 whole after %d objects, ring by ring %d', b['3H'], a['3H']))
