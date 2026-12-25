-- lights.lua under LuaJIT with stubs of the game (tests/test_lights.py): the program of a lamp, the window of signals for
-- the AI, the heads made round the camera and switched, with and without an AI map, no error logged.
package.path = 'mod/lua/ge/extensions/?.lua;' .. package.path
local objects, nextId, files, logs = {}, 1, {}, {}
local function newObj(class)
  local o = { class = class, f = {}, kids = {} }
  function o:setField(k, _, v) self.f[k] = v end
  function o:registerObject(n) self.name = n; self.id = nextId; nextId = nextId + 1; objects[self.id] = self end
  function o:addObject(c) self.kids[#self.kids + 1] = c end
  function o:setPosition(p) self.p = p end
  function o:setPosRot(...) self.pr = { ... } end
  function o:setHidden(v) self.hidden = v end
  function o:getID() return self.id end
  function o:delete() objects[self.id] = nil end
  return o
end
_G.createObject = newObj
_G.vec3 = function(x, y, z) return { x = x, y = y, z = z } end
_G.scenetree = { MissionGroup = newObj('SimGroup'),
  findObject = function(n) for _, o in pairs(objects) do if o.name == n then return o end end end,
  findObjectById = function(id) return objects[id] end }
_G.FS = { fileExists = function(_, p) return files[p] ~= nil end }
_G.readFile = function(p) return files[p] end
_G.log = function(l, _, m) logs[#logs + 1] = l .. ' ' .. m end
local camX, camY = 0, 0
_G.core_camera = { getPositionXYZ = function() return camX, camY, 300 end }
local M = require('ticino/lights')

files['/levels/ticino/lights.json'] = LIGHTS
files['/levels/ticino/ai/signals.json'] = SIGNALS
local d = jsonDecode(LIGHTS)
local p = d.programs[1]
assert(M.lamps(p, p.start) == p.steps[1][2])
for _, q in ipairs(p.steps) do assert(M.lamps(p, p.start + p.cycle * 3 + q[1] + 0.01) == q[2]) end
assert(M.lamps(p, p.start - 0.01) == p.steps[#p.steps][2])

local function statics() local n = {} for _, o in pairs(objects) do if o.class == 'TSStatic' then n[#n + 1] = o end end return n end
local function run(s) for _ = 1, s * 20 do M.onUpdate(0.05, 0.05) end end
-- without an AI map
_G.map = { getMap = function() return { nodes = {} } end }
local given
_G.core_trafficSignals = { newSignal = function(t) return t end, newController = function(t) return t end,
  newSequence = function(t) return t end, setupSignals = function(t, merge, auto) assert(not merge and auto); given = t
    assert(#getObjectsByClass('TSStatic') == 0) end,
  resetSignals = function() given = nil end, getMapNodeSignals = function() return {} end }
_G.getObjectsByClass = function() return statics() end
local pushed = 0
_G.be = { sendToMailbox = function() end, queueAllObjectLua = function() pushed = pushed + 1 end }
_G.lpack = { encodeBin = function() return '' end }
_G.serialize = function() return '{}' end
camX, camY = d.heads[1][1] + 100, d.heads[1][2]
M.onClientPostStartMission('/levels/ticino/main.level.json')
run(3)
local want = 0
for _, h in ipairs(d.heads) do if (h[1] - camX) ^ 2 + (h[2] - camY) ^ 2 <= 600 * 600 then want = want + 1 end end
assert(#statics() == want and want > 0, #statics() .. ' heads, wanted ' .. want)
assert(given == nil and #logs == 1, table.concat(logs, '\n'))
local seen, lens = {}, {}
for _ = 1, 240 do
  run(0.5)
  for _, o in ipairs(statics()) do
    if o.hidden == nil then
    local s = (o.f.instanceColor == '1 1 1 1' and 'R' or '-') .. (o.f.instanceColor1 == '1 1 1 1' and 'Y' or '-') ..
      (o.f.instanceColor2 == '1 1 1 1' and 'G' or '-')
    seen[s] = (seen[s] or 0) + 1
    end
  end
  -- the lenses of a hand-made light: of the three at its place there is one, red with yellow two, never green with red
  local lit = {}
  for _, o in ipairs(statics()) do
    if o.hidden == false then lit[#lit + 1] = o.f.shapeName:match('lente_(%a+)') end
  end
  table.sort(lit)
  lens[table.concat(lit, '+')] = true
end
assert(seen['R--'] and seen['RY-'] and seen['--G'] and seen['-Y-'] and not seen['---'] and not seen['R-G'])
if LENSES then
  for k in pairs(lens) do assert(k == 'rosso' or k == 'giallo' or k == 'verde' or k == 'giallo+rosso', k) end
  assert(lens['rosso'] and lens['giallo'] and lens['verde'] and lens['giallo+rosso'])
end
-- the clock stands while the game is paused
local c = M.stats().clock
for _ = 1, 100 do M.onUpdate(0.05, 0) end
assert(M.stats().clock == c)
-- an AI map comes: the signals near the camera are given, once, in step with the lamps
_G.map = { getMap = function() return { nodes = { a = 1 } } end, findClosestRoad = function() return 'a', 'b', 1 end }
M.onNavgraphReloaded()
run(1)
assert(given and #given.instances > 0 and pushed == 1)
local ids = {}
for _, k in ipairs({ 'instances', 'controllers', 'sequences' }) do
  for _, e in ipairs(given[k]) do assert(not ids[e.id], 'id twice'); ids[e.id] = e end
end
for _, i in ipairs(given.instances) do assert(ids[i.controllerId] and (i.sequenceId == 0 or ids[i.sequenceId])) end
for _, q in ipairs(given.sequences) do assert(q.startTime <= 0 and q.startTime > -1000) end
M.beforeMapReset()
assert(given == nil)
-- no road for any of them: left out, nothing logged
_G.map.findClosestRoad = function() return nil end
M.onNavgraphReloaded()
run(1)
assert(M.stats().aiInstances == 0 and M.stats().aiNoRoad > 0 and #logs == 1)
-- far away everything goes
camX = 1e6
run(5)
assert(#statics() == 0)
M.onClientEndMission()
M.onUpdate(0.05, 0.05)
print('lights.lua: ok')
