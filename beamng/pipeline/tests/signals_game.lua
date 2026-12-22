-- Stand-ins for the engine round the game's own core/trafficSignals.lua, to run a level's signals.json outside the game
-- (test_traffic_lights.py). The game's file is not in the repository: arg = the path to it. Everything here is ours.
local V = {}
V.__index = V
function vec3(x, y, z)
  if type(x) == 'table' then
    if x.x then return setmetatable({x = x.x, y = x.y, z = x.z}, V) end
    return setmetatable({x = x[1], y = x[2], z = x[3]}, V)
  end
  return setmetatable({x = x or 0, y = y or 0, z = z or 0}, V)
end
V.__add = function(a, b) return vec3(a.x + b.x, a.y + b.y, a.z + b.z) end
V.__sub = function(a, b) return vec3(a.x - b.x, a.y - b.y, a.z - b.z) end
V.__mul = function(a, b) if type(a) == 'number' then a, b = b, a end return vec3(a.x * b, a.y * b, a.z * b) end
function V:set(x, y, z) if type(x) == 'table' then x, y, z = x.x, x.y, x.z end self.x, self.y, self.z = x, y, z return self end
function V:dot(b) return self.x * b.x + self.y * b.y + self.z * b.z end
function V:squaredLength() return self:dot(self) end
function V:length() return math.sqrt(self:dot(self)) end
function V:normalized() local l = self:length() return l > 0 and self * (1 / l) or vec3(self) end
function V:cross(b) return vec3(self.y * b.z - self.z * b.y, self.z * b.x - self.x * b.z, self.x * b.y - self.y * b.x) end
function V:setScaled(k) self.x, self.y, self.z = self.x * k, self.y * k, self.z * k end
function V:setAdd(b) self.x, self.y, self.z = self.x + b.x, self.y + b.y, self.z + b.z end
function V:setAdd2(a, b) self:set(a + b) end
function V:setSub2(a, b) self:set(a - b) end
function V:squaredDistance(b) return (self - b):squaredLength() end
function V:distance(b) return (self - b):length() end
function V:xnormOnLine(a, b) local d = b - a return (self - a):dot(d) / math.max(d:squaredLength(), 1e-30) end
function V:toTable() return {self.x, self.y, self.z} end
function linePointFromXnorm(a, b, t) return a + (b - a) * t end
function lerp(a, b, t) return a + (b - a) * t end
function clamp(x, a, b) return math.min(b, math.max(a, x)) end
function sign2(x) return x < 0 and -1 or 1 end
function nop() end
function ColorF() return {} end
ColorI, Point2F = ColorF, ColorF
if not table.clear then
  table.clear = function(t) for k in pairs(t) do t[k] = nil end end
end
function arrayConcat(a, b) for _, v in ipairs(b) do a[#a + 1] = v end return a end
function tableKeysSorted(t) local k = {} for q in pairs(t) do k[#k + 1] = q end table.sort(k) return k end
function tableMerge(a, b) for k, v in pairs(b) do a[k] = v end return a end
function deepcopy(t) if type(t) ~= 'table' then return t end local o = {} for k, v in pairs(t) do o[k] = deepcopy(v) end return setmetatable(o, getmetatable(t)) end
function getMissionFilename() return '/levels/x/x.mis' end
path = {split = function() return '/levels/x/' end}
lpack = {encodeBin = function(t) return t end}
package.loaded['graphpath'] = {newMinheap = function()
  local h = {n = {}}
  function h:insert(k, v) table.insert(self.n, {k, v}) table.sort(self.n, function(a, b) return a[1] < b[1] end) end
  function h:empty() return self.n[1] == nil end
  function h:peekKey() return self.n[1][1] end
  function h:pop() local q = table.remove(self.n, 1) return q[1], q[2] end
  function h:clear() self.n = {} end
  return h
end}

local S = {errors = {}, objects = {}, sent = 0}
local function state(action, a, b, c) return {action = action, lights = {a, b, c}} end
local DEFS = {states = {
  none = {action = 'none', lights = {'black', 'black', 'black'}},
  greenTrafficLight = state('go', 'black', 'black', 'green'),
  yellowTrafficLight = state('alert', 'black', 'amber', 'black'),
  redTrafficLight = state('stop', 'red', 'black', 'black'),
  redYellowTrafficLight = state('stop', 'red', 'amber', 'black'),
  basicStop = state('briefStop', 'black'),
}, types = {}}
function jsonReadFile(f)
  if f == 'settings/trafficSignals.json' then return deepcopy(DEFS) end
  if f:find('Definitions') then return {states = {basicYield = state('yield', 'black')}, types = {}} end
  return deepcopy(S.data)
end
FS = {fileExists = function() return true end}
function log(l, t, m) if l == 'E' or l == 'W' then S.errors[#S.errors + 1] = m end end
be = {getSurfaceHeightBelow = function() return 0 end, sendToMailbox = function() S.sent = S.sent + 1 end, queueAllObjectLua = function() end}
extensions = {hook = nop}
core_camera = {getPosition = function() return vec3() end, getForward = function() return vec3(0, 1, 0) end}
scenetree = {findObjectById = function(id) return S.objects[id] end, objectExists = function(id) return S.objects[id] ~= nil end}
function getObjectsByClass() return S.objects end
-- a head per instance; its lamps as a string like 'R--'
function S.head(name)
  local o = {signalInstance = name, lamps = {}, id = #S.objects + 1}
  function o:getId() return self.id end
  function o:setField(k, _, v) self.lamps[k] = v == '1 1 1 1' end
  function o:show()
    return (self.lamps.instanceColor and 'R' or '-') .. (self.lamps.instanceColor1 and 'Y' or '-') .. (self.lamps.instanceColor2 and 'G' or '-')
  end
  S.objects[o.id] = o
  return o
end
-- the map: edges {n1, n2, oneWay (n1 -> n2)}, nodes {name = {x, y, z, r}}; as map.findClosestRoad without its tree
function S.map(nodes, edges)
  local N = {}
  for k, p in pairs(nodes) do N[k] = {pos = vec3(p[1], p[2], p[3]), radius = p[4], links = {}} end
  for _, e in ipairs(edges) do N[e[1]].links[e[2]] = {inNode = e[1], outNode = e[2], oneWay = e[3]} end
  map = {getMap = function() return {nodes = N} end, findClosestRoad = function(p)
    local best, a, b = 200 * 200, nil, nil
    for _, e in ipairs(edges) do
      local p1, p2 = N[e[1]].pos, N[e[2]].pos
      local d = p:squaredDistance(linePointFromXnorm(p1, p2, clamp(p:xnormOnLine(p1, p2), 0, 1)))
      if d < best then best, a, b = d, e[1], e[2] end
    end
    return a, b, math.sqrt(best)
  end}
end
return S
