-- base.lua under plain luajit with stubs of the game (python tests/luajit.py tests/base_test.lua <level folder>):
-- the AI roads of ai/roads.json made as DecalRoads with their fields and nodes, map.reset called once; the sound
-- emitters made round the camera and dropped behind it. Without a level folder only the pure parts are checked.
package.path = 'mod/lua/ge/extensions/?.lua;' .. package.path
local level = arg and arg[1]

-- ------------------------------------------------------------------ stubs
local objects, nextId = {}, 1
local function newObj(class)
  local o = { class = class, fields = {}, nodes = {}, children = {} }
  function o:setField(k, _, v) self.fields[k] = v end
  function o:registerObject(name) self.name = name; self.id = nextId; nextId = nextId + 1; objects[self.id] = self end
  function o:addObject(c) self.children[#self.children + 1] = c end
  function o:insertNodeNoRegen(p, w, idx) assert(idx == -1); self.nodes[#self.nodes + 1] = { p.x, p.y, p.z, w } end
  function o:regenerate() self.regen = true end
  function o:setTransform() end
  function o:setPosition(p) self.pos = p end
  function o:play() self.playing = true end
  function o:getID() return self.id end
  function o:delete() objects[self.id] = nil; self.deleted = true end
  return o
end
_G.createObject = newObj
_G.Sim = { upcast = function(o) return o end }
_G.MatrixF = function() return {} end
_G.vec3 = function(x, y, z) return { x = x, y = y, z = z } end
local mission = newObj('SimGroup'); mission:registerObject('MissionGroup')
_G.scenetree = {
  MissionGroup = mission,
  findObject = function(n) for _, o in pairs(objects) do if o.name == n then return o end end end,
  findObjectById = function(id) return objects[id] end,
}
local resets = 0
_G.map = { reset = function() resets = resets + 1 end }
local files = {}
_G.FS = { fileExists = function(_, p) return files[p] ~= nil end }
_G.readFile = function(p) return files[p] end
_G.log = function() end

local B = require('ticino/base')

-- ------------------------------------------------------------------ pure parts
local f = B.roadFields({ name = 'a', class = 'DecalRoad', g = 'AIRoads', nodes = {}, drivability = 1, oneWay = true,
                         improvedSpline = true, speedLimit = 13.89, material = 'road_invisible' })
local s = {}
for _, kv in ipairs(f) do s[#s + 1] = kv[1] .. '=' .. kv[2] end
assert(table.concat(s, ' ') == 'drivability=1 improvedSpline=1 material=road_invisible oneWay=1 speedLimit=13.89',
  table.concat(s, ' '))

local pts = { { 0, 0, 0, 0 }, { 300, 0, 0, 0 }, { 650, 0, 0, 0 }, { 2000, 0, 0, 0 }, { -100, -100, 0, 1 } }
local grid = B.index(pts, 500)
local q = B.plan(pts, grid, 500, {}, 0, 0, 600, 150)
assert(table.concat(q.add, ',') == '1,5,2', table.concat(q.add, ','))     -- nearest first, 650 m out of reach
q = B.plan(pts, grid, 500, { [1] = 1, [3] = 1, [4] = 1 }, 0, 0, 600, 150)
assert(table.concat(q.add, ',') == '5,2' and table.concat(q.drop, ',') == '4', table.concat(q.drop, ','))
print('base.lua pure parts: ok')
if not level then return end

-- ------------------------------------------------------------------ the level's files
local function slurp(p) local h = assert(io.open(p, 'rb')); local t = h:read('*a'); h:close(); return t end
-- jsonDecode: set by tests/test_base_lua.py (python's json through lupa)
assert(_G.jsonDecode, 'no jsonDecode')
files['/levels/ticino/ai/roads.json'] = slurp(level .. '/ai/roads.json')
files['/levels/ticino/sounds.json'] = slurp(level .. '/sounds.json')
files['/settings/ticino.json'] = '{"aiMap": true}'
local camX, camY = 0, 0
_G.core_camera = { getPositionXYZ = function() return camX, camY, 300 end }

local t0 = os.clock()
B.onClientPostStartMission('/levels/ticino/main.level.json')
local roads, nodes, groups = 0, 0, {}
for _, o in pairs(objects) do
  if o.class == 'DecalRoad' then
    roads, nodes = roads + 1, nodes + #o.nodes
    assert(o.regen and o.fields.drivability and o.fields.material == 'road_invisible')
  end
end
for _, c in ipairs(mission.children) do groups[#groups + 1] = c.name .. ':' .. #c.children end
table.sort(groups)
print(string.format('AI roads %d, nodes %d, map.reset %d, groups %s, %.1f s', roads, nodes, resets,
  table.concat(groups, ' '), os.clock() - t0))
assert(resets == 1)

-- sounds: a camera on the lake of Lugano, then far away
local d = jsonDecode(files['/levels/ticino/sounds.json'])
camX, camY = d.points[1000][1], d.points[1000][2]
for _ = 1, 200 do B.onUpdate() end
local st = B.stats()
print('sounds live near point 1000:', st.soundsLive, 'queued', st.soundsQueued)
assert(st.soundsLive > 0 and st.soundsQueued == 0)
local playing = 0
for _, o in pairs(objects) do if o.class == 'SFXEmitter' and o.playing then playing = playing + 1 end end
assert(playing == st.soundsLive)
camX, camY = 1e6, 1e6
for _ = 1, 200 do B.onUpdate() end
st = B.stats()
print('sounds live far away:', st.soundsLive)
assert(st.soundsLive == 0)
-- aiMap not set: no road made
B.onClientEndMission()
files['/settings/ticino.json'] = '{}'
local before = roads
B.onClientPostStartMission('/levels/ticino/main.level.json')
local now = 0
for _, o in pairs(objects) do if o.class == 'DecalRoad' then now = now + 1 end end
assert(now == before, 'roads made without aiMap')
print('base.lua with the level: ok')
