-- rivers.lua with stubs of the game: the rivers and small lakes near the camera are made as objects of the level's own form, one a frame, and dropped behind it.
package.path = 'mod/lua/ge/extensions/?.lua;' .. package.path
local objects, nextId, made = {}, 1, {}
_G.Sim = { deserializeObjectsFromText = function(text)
  local o = made[text]
  o.id, nextId = nextId, nextId + 1
  o.getID = function(s) return s.id end
  o.delete = function(s) objects[s.id] = nil end
  objects[o.id] = o
end }
_G.jsonEncode = function(o) local k = 'o' .. nextId; made['[' .. k .. ']'] = o; return k end
_G.scenetree = {
  findObject = function(n) for _, o in pairs(objects) do if o.name == n then return o end end end,
  findObjectById = function(id) return objects[id] end,
}
local files = { ['/levels/ticino/rivers.json'] = RIVERS }
_G.FS = { fileExists = function(_, p) return files[p] ~= nil end }
_G.readFile = function(p) return files[p] end
local errors = 0
_G.log = function(l) if l == 'E' then errors = errors + 1 end end
local cx, cy = CAM[1], CAM[2]
_G.core_camera = { getPositionXYZ = function() return cx, cy, 300 end }

local R = require('ticino/rivers')
local function live() local n = 0; for _ in pairs(objects) do n = n + 1 end; return n end
R.onClientPostStartMission('/levels/ticino/main.level.json')
R.onUpdate()
assert(live() == 1, 'one a frame')
for _ = 1, 600 do R.onUpdate() end
local st = R.stats()
assert(st.live > 0 and st.live == live() and st.queued == 0 and errors == 0)
for _, o in pairs(objects) do
  assert(o.__parent == 'MissionGroup' and o.fullReflect == false and o.canSave == false)
  if o.class == 'River' then assert(o.position[1] == o.nodes[1][1]) else assert(o.class == 'WaterBlock' and o.scale[3] == 16 and not o.nodes) end
  local m = R.middle(o)
  assert((m[1] - cx) ^ 2 + (m[2] - cy) ^ 2 <= FAR[o.name] ^ 2)
end
NEAR = st.live
cx = 1e6
for _ = 1, 600 do R.onUpdate() end
assert(live() == 0 and R.stats().live == 0)
cx = CAM[1]
require('ticino/pace').busy = true               -- a scene that always changes: the rivers come all the same
for _ = 1, 31 do R.onUpdate() end
assert(live() == 1)
R.onClientEndMission(); objects = {}
files['/settings/ticino.json'] = OFF
R.onClientPostStartMission('/levels/ticino/main.level.json')
R.onUpdate()
assert(live() == 0 and errors == 0)
