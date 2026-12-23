-- The start's warm-up of the other ways of drawing (texwarm.lua PATH_STATIC, PATH_FOREST, PATH_WATER) and of more kept
-- textures (KEEP_MORE), outside the game: off, nothing but the old objects is made; on, they come after the quads, in
-- front of the camera, and all go; a class the game refuses stops only its own part.
--   python tests/luajit.py tests/warm_kinds.lua
local here = arg[0]:gsub('[^/]*$', '')
package.path = here .. '../mod/lua/ge/extensions/?.lua;' .. package.path
local logs = {}
function log(l, _, m) logs[#logs + 1] = l .. ' ' .. m end
local V = {}
V.__index = { normalized = function(a)
  local n = math.sqrt(a.x * a.x + a.y * a.y + a.z * a.z)
  return vec3(a.x / n, a.y / n, a.z / n)
end, cross = function(a, b) return vec3(a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x) end }
V.__add = function(a, b) return vec3(a.x + b.x, a.y + b.y, a.z + b.z) end
V.__sub = function(a, b) return vec3(a.x - b.x, a.y - b.y, a.z - b.z) end
V.__mul = function(a, k) return vec3(a.x * k, a.y * k, a.z * k) end
function vec3(x, y, z) return setmetatable({ x = x, y = y, z = z }, V) end
function MatrixF() return { setFromEuler = function() end, setPosition = function(s, p) s.p = p end } end
core_camera = { getPosition = function() return vec3(0, 0, 100) end,
                getForward = function() return vec3(0, 0.8, -0.6) end }

local objs, names, n, items, refuse, collides, made = {}, {}, 0, {}, nil, 0, {}
local O = {}
O.__index = O
function O:setField(k, i, v) self.f[k .. i] = v end
function O:getField(k, i) return self.f[k .. i] or '' end
function O:registerObject(name) if name ~= '' then names[name] = self; self.name = name end end
function O:getID() return self.id end
function O:setPosition(p) self.p = p end
function O:setScale(s) self.s = s end
function O:createMesh(m) self.material = m[1][1].material end
function O:delete()
  assert(self.class ~= 'Forest', 'a Forest is never deleted')
  objs[self.id] = nil
end
function O:addObject() end
function O:getData()
  return { createNewItem = function(_, d, m)
    if d.f.collidable0 ~= '0' then collides = collides + 1 end
    local it = { d = d, p = m.p }
    items[it] = true
    return it
  end, removeItem = function(_, it) assert(items[it]); items[it] = nil end }
end
function createObject(class)
  if class == refuse then error('refused') end
  n = n + 1
  objs[n] = setmetatable({ id = n, class = class, f = {} }, O)
  made[class] = (made[class] or 0) + 1
  return objs[n]
end
scenetree = { findObjectById = function(id) return objs[id] end, findObject = function(k) return names[k] end,
              findClassObjects = function(c)
                local out = {}
                for k, o in pairs(names) do if o.class == c then out[#out + 1] = k end end
                return out
              end }
local MATS = { mp_steep_bank__1 = {}, mp_steep_fringe_1__2 = {}, mp_wall__3 = {} }
for _, m in pairs(MATS) do m.class, m.Stages = 'Material', { { baseColorMap = '/a.dds' } } end
FS = { findFiles = function() return { '/levels/ticino/art/shapes/props/a.materials.json' } end }   -- a SKIP folder
function jsonReadFile() return MATS end
function readFile(p) return p end
function jsonDecode(p)
  if p:find('warm_shapes') then return { '/k1.cdae', '/k2.cdae' } end
  if p:find('keep_mats') then return { 'mp_steep_bank__1' } end
end
-- the level's own: two forest types (one a twin of forest.lua's) and a lake
for _, t in ipairs({ { 'TSForestItemData', 'oak' }, { 'TSForestItemData', 'palm' }, { 'TSForestItemData', 'oak_tcn' },
                     { 'WaterBlock', 'Lake1' } }) do
  local o = createObject(t[1])
  o:registerObject(t[2])
end
names.oak:setField('shapeFile', 0, '/oak.dae')
names.oak:setField('collidable', 0, '1')
names.Lake1:setField('clarity', 0, '0.35')
names.Lake1:setField('rippleDir', 2, '-1 1')

local function count(class)
  local k = 0
  for _, o in pairs(objs) do if not class or o.class == class then k = k + 1 end end
  return k
end
local function nItems() local k = 0; for _ in pairs(items) do k = k + 1 end return k end
local tw = require('ticino/texwarm')
tw.GAME_SHAPES = {}
local before = count()

-- off: the frames of the quads only, the objects of before (2 kinds, 1 kept quad)
made = {}
tw.start('ticino')
local frames = 0
while tw.step() do frames = frames + 1 end
assert(frames == tw.FRAMES - 1 and not tw.running() and made.TSStatic == 2 and made.ProceduralMesh == 1)
assert(not made.WaterBlock and not made.Forest and not made.TSForestItemData)
tw.keepClear()
assert(count() == before)

-- on
tw.PATH_STATIC, tw.PATH_FOREST, tw.PATH_WATER, tw.KEEP_MORE = true, true, true, { 'mp_steep_' }
made = {}
tw.start('ticino')
assert(made.ProceduralMesh == 2 and tw.keepStats().n == 2, 'the kept one, and the fringe')
for _ = 1, tw.FRAMES do assert(tw.step()); end
assert(tw.running() and count('WaterBlock') == 2 and made.TSStatic == 6 and nItems() == 4 and collides == 0)
local static, water = 0, nil
for _, o in pairs(objs) do
  if o.class == 'TSStatic' and o.f.useInstanceRenderData0 == 'true' then
    static = static + (o.f.dynamic0 == 'false' and 1 or 0)
    assert(math.abs(o.p.y - tw.KIND_DIST) < 1e-9 and math.abs(o.p.x) <= 1.3 + 1e-9)
  end
  if o.class == 'WaterBlock' and o.id ~= names.Lake1.id then water = o end
end
assert(static == 2 and water.f.clarity0 == '0.35' and water.f.rippleDir2 == '-1 1' and water.p.z + 1 < 100)
assert(names.oak_tcw.f.shapeFile0 == '/oak.dae' and names.palm_tcw and not names.oak_tcn_tcw)
frames = 1
while tw.step() do frames = frames + 1 end
assert(frames == tw.PATH_FRAMES and nItems() == 0 and count('WaterBlock') == 1 and not tw.running())

-- the level ended in the middle: all gone; the second time the Forest and the twins are the first one's
made = {}
tw.start('ticino')
for _ = 1, tw.FRAMES do tw.step() end
assert(nItems() == 4 and not made.Forest and not made.TSForestItemData)
tw.clear()
tw.keepClear()
assert(nItems() == 0 and count('TSStatic') == 0 and count('WaterBlock') == 1 and count('ProceduralMesh') == 0)

-- a refused class stops its part, with a line in the log
refuse, logs = 'WaterBlock', {}
tw.start('ticino')
for _ = 1, tw.FRAMES do assert(tw.step()) end
assert(nItems() == 4 and table.concat(logs, '\n'):find('W warm%-up PATH_WATER: 0 objects, stopped: .*refused'))
while tw.step() do end
tw.keepClear()
assert(nItems() == 0 and count('TSStatic') == 0)
print('warm_kinds: ok')
