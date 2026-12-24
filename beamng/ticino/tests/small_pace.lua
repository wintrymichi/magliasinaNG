-- The small jobs beside the streamer (lamps.lua, lights.lua, base.lua's sounds, files.lua's ready.json) with their
-- pacing fields off and on, under LuaJIT with stubs of the game (tests/test_small_pace.py; python tests/luajit.py
-- tests/small_pace.lua prints the table). A drive of 60 s at 33 m/s, every third frame is the streamer's (pace.busy).
-- On: nothing is made or switched in a busy frame, fewer things a frame, in the end the same lights, heads and sounds;
-- the traffic lights show the same in every frame, off or on.
package.path = 'mod/lua/ge/extensions/?.lua;' .. package.path
local DT, V, FRAMES = 1 / 60, 33, 3600
local objs, nextId, work, camX, text = {}, 1, 0, 0, nil
function log() end
function vec3(x, y, z) return { x = x, y = y, z = z } end
function MatrixF() end
Sim = { upcast = function(o) return o end }
function createObject(c)
  local o = { class = c, f = {} }
  function o:setField(k, _, v) self.f[k] = v end
  function o:registerObject(n)
    self.name, self.id = n, nextId; nextId = nextId + 1; objs[self.id] = self; work = work + 1
  end
  function o:setPosition(p) self.p = p end
  function o:setPosRot(x, y) self.p = vec3(x, y, 0) end
  function o:setTransform() end
  function o:addObject() end
  function o:play() end
  function o:getID() return self.id end
  function o:delete() objs[self.id] = nil; work = work + 1 end
  function o:setLightEnabled(on) self.on = on; work = work + 1 end
  return o
end
scenetree = { MissionGroup = createObject('SimGroup'), findObjectById = function(id) return objs[id] end,
  findObject = function(n) for _, o in pairs(objs) do if o.name == n then return o end end end }
core_camera = { getPositionXYZ = function() return camX, 0, 300 end }
core_environment = { getTimeOfDay = function() return { time = 0.5 } end }
local data = {}
FS = { fileExists = function(_, p) return data[p] ~= nil end }
function readFile(p) return data[p] and p end
function jsonDecode(p) return data[p] end

-- a road along x: a junction of 8 heads every 150 m, a lamp every 5 m, a sound every 60 m
local heads, points = {}, {}
for j = 0, 25 do for k = 0, 7 do heads[#heads + 1] = { j * 150 + k, k, 0, 0, 0, 0, 1, k % 2, 0 } end end
for i = 0, 60 do points[#points + 1] = { i * 60, 20, 0, 0 } end
data['/levels/ticino/lights.json'] = { heads = heads, shapes = { 's.dae' }, programs = {
  { start = 0, cycle = 30, steps = { { 0, 4 }, { 12, 2 }, { 15, 1 } } },
  { start = 0, cycle = 30, steps = { { 0, 1 }, { 15, 4 }, { 27, 2 } } } } }
data['/levels/ticino/sounds.json'] = { points = points, events = { 'ev' } }

local function fresh(n) package.loaded['ticino/' .. n] = nil; return require('ticino/' .. n) end
local function drive(on)
  objs, camX = {}, 0
  local pace, base = fresh('pace'), fresh('base')
  local lights, lamps = fresh('lights'), fresh('lamps')
  if on then
    lamps.PER_FRAME, lights.PER_FRAME, base.PER_FRAME = 4, 1, 1
    lamps.SKIP_BUSY, lights.SKIP_BUSY, base.SKIP_BUSY = true, true, true
  else                                           -- (as before 2026-12-24)
    lamps.PER_FRAME, lights.PER_FRAME, base.PER_FRAME = 0, 4, 8
    lamps.SKIP_BUSY, lights.SKIP_BUSY, base.SKIP_BUSY = false, false, false
  end
  local night = {}
  for i = 0, 700 do
    for _, y in ipairs({ -4, 4 }) do
      local o = createObject('SpotLight'); o:registerObject(''); o.p = vec3(i * 5, y, 8); night[o.id] = { i * 5, y }
    end
  end
  lamps.reset(); lights.onClientPostStartMission('/levels/ticino/x'); base.onClientPostStartMission('/levels/ticino/x')
  local r = { lamps = { 0, 0, 0 }, heads = { 0, 0, 0 }, sounds = { 0, 0, 0 }, shown = {} }
  local function count(t, f, busy)
    work = 0
    f()
    if work > 0 then t[1] = t[1] + 1; t[2] = math.max(t[2], work); if busy then t[3] = t[3] + 1 end end
  end
  for k = 1, FRAMES + 600 do
    if k <= FRAMES then camX = camX + V * DT end                 -- (then it stands: every queue runs dry)
    pace.busy = k % 3 == 0
    count(r.lamps, function() lamps.update(DT, night, camX, 0) end, pace.busy)
    count(r.heads, function() lights.onUpdate(DT, DT) end, pace.busy)
    count(r.sounds, function() base.onUpdate() end, pace.busy)
    -- what each junction shows now: every head of one program the same
    local s = {}
    for _, o in pairs(objs) do
      if o.class == 'TSStatic' and math.abs(o.p.x - camX) < 500 then
        local a = o.f.instanceColor .. o.f.instanceColor1 .. o.f.instanceColor2
        local p = math.floor(o.p.y) % 2
        assert(s[p] == nil or s[p] == a, 'heads out of step')
        s[p] = a
      end
    end
    r.shown[k] = tostring(s[0]) .. '|' .. tostring(s[1])
  end
  local e = {}
  for _, o in pairs(objs) do
    if o.class ~= 'SpotLight' or o.on then
      e[#e + 1] = o.p and string.format('%s %.1f %.1f', o.class, o.p.x, o.p.y) or o.class
    end
  end
  table.sort(e)
  r.final = table.concat(e, '\n')
  return r
end
local off, on = drive(false), drive(true)
for _, n in ipairs({ 'lamps', 'heads', 'sounds' }) do
  local a, b = off[n], on[n]
  print(string.format('%-7s off: %4d frames, most in one %2d, %3d in busy frames | on: %4d, %2d, %d', n,
    a[1], a[2], a[3], b[1], b[2], b[3]))
  assert(b[3] == 0 and a[3] > 0 and b[2] < a[2], n)
end
assert(on.lamps[2] <= 4)
assert(off.final == on.final and #on.final > 1000, 'another scene at the end')
for k = 60, #off.shown do assert(off.shown[k] == on.shown[k], 'traffic lights differ in frame ' .. k) end

-- files.lua: ready.json with the tiles of a server (17 x 17 near, 39 x 39 far), read every 200 ms for 60 s
local function key(i, j) return i .. '_' .. j end
local function list(r)
  local t = {}
  for i = -r, r do for j = -r, r do t[#t + 1] = '"' .. key(i, j) .. '"' end end
  return table.concat(t, ',')
end
local decoded = 0
function jsonDecode(s)                       -- (a string-pattern decoder: the game's own costs something else)
  decoded = decoded + 1
  local function set(n)
    local t = {}
    for k in (s:match('"' .. n .. '":%[(.-)%]') or ''):gmatch('"([^"]+)"') do t[#t + 1] = k end
    return t
  end
  return { gen = tonumber(s:match('"gen":(%d+)')), near = set('near'), far = set('far') }
end
local realOpen = io.open
io.open = function(p, m)
  if not p:find('ready.json', 1, true) then return realOpen(p, m) end
  return text and { read = function() return text end, close = function() end }
end
local function serve(skip)
  local files, now = fresh('files'), 0
  files.SAME_SKIP, decoded = skip, 0
  text = '{"gen":1,"near":[' .. list(8) .. '],"far":[' .. list(18) .. ']}'
  files.init({ cell = 256, square = 1.5, zones = { 'a' } }, function() return now end, { serve = true })
  local worst, out = 0, {}
  for k = 1, 300 do
    now = now + 200
    if k == 100 then text = '{"gen":2,"near":[' .. list(9) .. '],"far":[' .. list(19) .. ']}' end
    if k == 50 then files.near(key(9, 9)); files.far(key(19, 19)) end
    local c = os.clock()
    local a, b, ring = files.poll(false, 0, 0)
    if k ~= 100 then worst = math.max(worst, os.clock() - c) end
    out[#out + 1] = tostring(a) .. tostring(b) .. tostring(ring)
  end
  assert(files.ready(key(9, 9)) and not files.ready(key(10, 9)))
  return table.concat(out, ' '), decoded, worst * 1000
end
local a, na, wa = serve(false)
local b, nb, wb = serve(true)
print(string.format('ready.json off: %d decoded, worst poll %.2f ms | on: %d, %.2f ms (without the changed one)',
  na, wa, nb, wb))
assert(a == b and a:find('true') and nb == 2 and na > 300, 'files.poll answers differ')
print('small_pace.lua: ok')
