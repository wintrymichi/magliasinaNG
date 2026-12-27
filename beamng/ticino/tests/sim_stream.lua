-- Outside the game: stream.lua driven along a straight line at 120 km/h with the game's API stubbed, to catch Lua
-- errors and count what it does (jumps, moves, objects made and kept, far tiles hidden).
--   luajit sim_stream.lua <out dir of blocks.py> [seconds]
-- env: SPEED (km/h, 0 stands still), SPAWN_MS (engine cost of a shape to emulate; FAR_SPAWN_MS for the far shapes),
-- EVERY (frames between status lines),
-- START="x,y", DIR="dx,dy", TELEPORT="x,y,s", FREECAM="x,y,t0,t1[,v]" (the free camera, below), CAMSTART="x,y,s"
-- SETTINGS='{..}' (instead of settings/ticino.json), SIMCLOCK=k (the streamer's clock is the sim's time plus the Lua's CPU
-- time of the frame x k, not the CPU time alone: bursts, waits and gates as in the game without REALTIME), TELEPORT may
-- hold several places: "x,y,s,x,y,s", CHECK=1 (terrain audit, ter_check.lua; the run fails on a hole), FOREST=1 (trees too, below)
-- ROUTE=file ("x y" a line: the car follows it, START and DIR unused), COST=file (what the engine takes in a frame, below)
local here = arg[0]:gsub('[^/]*$', '')
package.path = here .. '../mod/lua/ge/extensions/?.lua;' .. package.path
local root, seconds = arg[1], tonumber(arg[2] or '120')

-- ---- stubs of the game API (only what stream.lua, objects.lua and terwin.lua call)
local function mapPath(p) return (p:gsub('^/levels/', root .. '/levels/'):gsub('^/temp/', root .. '/temp/'):gsub('^/settings/', root .. '/settings/')) end
local realOpen = io.open
io.open = function(p, mode) return realOpen(mapPath(p), mode) end
function readFile(p) if p == '/ticino_stream_cfg.json' then return os.getenv('CFG') end if p == '/settings/ticino.json' and os.getenv('SETTINGS') then return os.getenv('SETTINGS') end local f = io.open(p, 'rb'); if not f then return nil end; local s = f:read('*a'); f:close(); return s end
function writeFile(p, s) local f = io.open(p:sub(1, 1) == '/' and p:gsub('^/', '/temp/') or p, 'wb'); if f then f:write(s); f:close() end; return true end
-- a small JSON decoder (enough for stream.json and the tile files)
function jsonDecode(s)
  local pos = 1
  local function ws() pos = s:find('[^ \t\r\n]', pos) or #s + 1 end
  local val
  local function str()
    local e = pos + 1
    local out = {}
    while true do
      local c = s:sub(e, e)
      if c == '"' then break end
      if c == '\\' then out[#out + 1] = s:sub(e + 1, e + 1); e = e + 2 else out[#out + 1] = c; e = e + 1 end
    end
    pos = e + 1
    return table.concat(out)
  end
  val = function()
    ws()
    local c = s:sub(pos, pos)
    if c == '{' then
      local t = {}; pos = pos + 1; ws()
      if s:sub(pos, pos) == '}' then pos = pos + 1; return t end
      while true do
        ws(); local k = str(); ws(); pos = pos + 1
        t[k] = val(); ws()
        local d = s:sub(pos, pos); pos = pos + 1
        if d == '}' then return t end
      end
    elseif c == '[' then
      local t = {}; pos = pos + 1; ws()
      if s:sub(pos, pos) == ']' then pos = pos + 1; return t end
      while true do
        t[#t + 1] = val(); ws()
        local d = s:sub(pos, pos); pos = pos + 1
        if d == ']' then return t end
      end
    elseif c == '"' then return str()
    elseif s:sub(pos, pos + 3) == 'true' then pos = pos + 4; return true
    elseif s:sub(pos, pos + 4) == 'false' then pos = pos + 5; return false
    elseif s:sub(pos, pos + 3) == 'null' then pos = pos + 4; return nil
    else
      local e = s:find('[,%]}]', pos)
      local n = tonumber(s:sub(pos, e - 1)); pos = e; return n
    end
  end
  return val()
end
-- GPU="own,used" (GB): the graphics card's memory as the game tells it (stream.lua videoMemory)
if os.getenv('GPU') then
  local own, used = os.getenv('GPU'):match('([%d.]+),([%d.]+)')
  local card = { name = 'card', dedicatedVideoMemoryBytes = own * 2 ^ 30, localUsageBytes = used * 2 ^ 30 }
  Engine = Engine or {}
  Engine.Render = Engine.Render or {}
  Engine.Render.getMemoryInfo = function() return { valid = true, availableBytes = (own - used) * 2 ^ 30 } end
  Engine.Platform = { getGPUInfo = function() return { name = 'card' } end, getGPUAdaptersInfo = function() CARD_READS = (CARD_READS or 0) + 1; print('card read ' .. CARD_READS); return { card } end }
end
function log(l, tag, msg) if l ~= 'I' or os.getenv('LOGI') then print(l, tag, msg) end end
function vec3(x, y, z) return { x = x, y = y, z = z } end
-- COST=file of "/path<tab>bytes" lines of the shapes: every engine call then takes time as on the PC (docs/lezioni/ticino.md:
-- a shape 1.8 ms + 5.1 ms a MB, 0.5 ms made again; a collision rebuild 7.2 ms + 0.21 a 1,000 triangles; a terrain move 27 ms
-- of terrainFile + 35 of the first draw), and a frame lasts as long as its work, so a slow frame moves a fast car farther.
-- Longer than COST_SLOW (default 100) ms: printed
local cost, sizes, seenShape = { ms = 0 }, nil, {}
if os.getenv('COST') then
  sizes = {}
  for l in realOpen(os.getenv('COST')):lines() do
    local p, b = l:match('^(.-)\t(%d+)')
    if p then sizes[p] = tonumber(b) / 1e6 end
  end
end
local function shapeCost(p)
  if not sizes then return end
  local first = not seenShape[p]
  seenShape[p] = true
  cost.ms = cost.ms + (first and 1.8 + 5.1 * (sizes[p] or 0.1) or 0.5)
end
local objs, nextId, counts = {}, 1, { made = 0, deleted = 0, reload = 0, swaps = 0, hiddenFar = 0 }
local Obj = {}
Obj.__index = Obj
function Obj:setField(k, _, v) self.f[k] = v end
function Obj:getField(k) return self.f[k] end
function Obj:setPosition(p) self.pos = p end
function Obj:getPosition() return self.pos or vec3(0, 0, 0) end
function Obj:setPosRot(x, y, z) self.pos = vec3(x, y, z) end
function Obj:setScale() end
-- SPAWN_MS: what a shape costs the game to create (~8 ms a building on the PC); FAR_SPAWN_MS (default SPAWN_MS): the
-- far shapes' own cost (far ground, far levels, far trees, far houses: small render-only meshes)
local function spawnCost(shape)
  local far = shape:find('/far/', 1, true) or shape:find('/farlod/', 1, true) or shape:find('/fartrees/', 1, true)
    or shape:find('/farbld/', 1, true)
  return tonumber(far and os.getenv('FAR_SPAWN_MS') or os.getenv('SPAWN_MS') or '0') / 1000
end
TER_EARLY = {}                                 -- the blocks made before the audit starts
TER_CHANGED = function(o) TER_EARLY[#TER_EARLY + 1] = o end
function Obj:registerObject(name) self.name = name; if self.cls == 'TerrainBlock' then TER_CHANGED(self, 'make') end; if self.f.shapeName then shapeCost(self.f.shapeName) end; local w = self.f.shapeName and spawnCost(self.f.shapeName) or 0; if w > 0 then local c = os.clock(); while os.clock() - c < w do end end end
function Obj:getID() return self.id end
function Obj:delete() objs[self.id] = nil; counts.deleted = counts.deleted + 1 end
function Obj:setHidden(h) self.hidden = h end
function Obj:addObject() end
function Obj:setRenderEnabled(v) self.render = v end
function Obj:createMesh(meshes)
  local m = meshes[1][1]
  assert(#m.faces % 3 == 0 and #m.faces > 0, 'empty mesh')
  for _, f in ipairs(m.faces) do assert(m.verts[f.v + 1], 'face index out of range') end
  counts.colTris = (counts.colTris or 0) + #m.faces / 3
  self.mesh = m
end
function Obj:postApply()
  if self.cls == 'TerrainBlock' then if self.name == 'theTerrain' then counts.swaps = counts.swaps + 1; cost.ms = cost.ms + (sizes and 62 or 0) end; TER_CHANGED(self, 'move') end
end
function createObject(cls) local o = setmetatable({ id = nextId, cls = cls, f = {} }, Obj); objs[nextId] = o; nextId = nextId + 1; counts.made = counts.made + 1; return o end
-- FOREST=1: the forest's item types exist and its items are counted (without it no tree is made)
local forestData, forestTypes = {}, {}
function Obj:getData()
  local d = forestData[self.id]
  if not d then
    d = { createNewItem = function() counts.items = (counts.items or 0) + 1; return {} end,
          removeItem = function() counts.items = counts.items - 1 end }
    forestData[self.id] = d
  end
  return d
end
function MatrixF() return { setFromEuler = function() end, setPosition = function() end } end
local typeList
function FOREST_TYPE(n)
  typeList = typeList or readFile('/levels/ticino/stream.json'):match('"forestTypes":%s*%[(.-)%]') or ''
  if not typeList:find('"' .. n .. '"', 1, true) then return nil end
  if not forestTypes[n] then forestTypes[n] = createObject('TSForestItemData'); forestTypes[n].f.shapeFile = '/a/' .. n .. '.dae' end
  return forestTypes[n]
end
local tb = createObject('TerrainBlock')
tb.name = 'theTerrain'
tb.f.squareSize, tb.f.materialTextureSet = '1.5', 'ticinoTerrainMaterialTextureSet'
scenetree = { MissionGroup = tb, findObject = function(n)
  if n == 'theTerrain' or n:find('^ticinoTer') then for _, o in pairs(objs) do if o.name == n then return o end end return nil end
  if n:find('-') then return createObject('TerrainMaterial') end
  if os.getenv('FOREST') and not n:find('_tcn') then return FOREST_TYPE(n) end return nil end,
  findObjectById = function(id) return objs[id] end, findClassObjects = function() return {} end }
local objects = require('ticino/objects')
be = { reloadCollision = function()
  counts.reload = counts.reload + 1
  if sizes then
    local n = 0
    for _, o in pairs(objs) do if o.mesh then n = n + #o.mesh.faces / 3 end end
    cost.ms = cost.ms + 7.2 + 0.21 * n / 1000
  end
  -- the engine takes one block that is not hidden (PC 2026-12-23): the car's block must be the only one shown
  for _, o in pairs(objs) do
    if o.cls == 'TerrainBlock' then
      assert((o.name == 'theTerrain') == not o.hidden, 'reloadCollision with ' .. o.name .. (o.hidden and ' hidden' or ' shown'))
    end
  end
end }
FS = { directoryExists = function() return true end, directoryCreate = function() end,
       fileExists = function(_, p) local f = realOpen(mapPath(p)); if f then f:close() return true end return false end,
       removeFile = function(_, p) os.remove(mapPath(p)) end }
local simNow = { t = 0, c = os.clock() }
if os.getenv('SIMCLOCK') then
  local k = tonumber(os.getenv('SIMCLOCK'))
  local function now() return simNow.t * 1000 + cost.ms + (os.clock() - simNow.c) * 1000 * k end
  hptimer = function()
    local last = now()
    return { stopAndReset = function() local n = now(); local d = math.max(0, n - last); last = n; return d end }
  end
end
os.execute('mkdir -p "' .. root .. '/temp/ticino"')
local car = { x = 0, y = 0 }
function getPlayerVehicle() return { getPosition = function() return vec3(car.x, car.y, 0) end } end
local paused = false
simTimeAuthority = { pause = function(p) paused = p end, getPause = function() return paused end }
-- map.reset: the game hooks onNavgraphReloaded when the new map is in place (here the next frame); the stock minimap's
-- road tree (built by stream.lua in the hold) as a stub that counts its builds
map = map or { reset = function() print("sim: map.reset"); NAV_HOOK = 2 end, getMap = function() return { nodes = {} } end }
ui_apps_minimap_roads = ui_apps_minimap_roads or { reset = function() end,
  drawRoads = function() MINIMAP_BUILDS = (MINIMAP_BUILDS or 0) + 1; print("sim: minimap roads built") end }

-- ---- the run
if os.getenv('PROF') then dofile(os.getenv('PROF')) end
local stream = require('ticino/stream')
stream.PERF_FILE = '/ticino_perf_sim.csv'   -- (root/temp/ticino_perf_sim.csv)
stream.DIAG = os.getenv('DIAG') ~= '0'      -- the perf csv (tests/test_helper.py reads it); off with DIAG=0
-- start at the default spawn (Magliaso), drive west-north-west at 120 km/h
car.x, car.y = 747, -1094
if os.getenv('ROUTE') then car.x, car.y = realOpen(os.getenv('ROUTE')):read('*l'):match('(%S+) (%S+)') end
if os.getenv('START') then car.x, car.y = os.getenv('START'):match('^(%-?[%d.]+),(%-?[%d.]+)$') end
car.x, car.y = tonumber(car.x), tonumber(car.y)
stream.onClientPostStartMission('/levels/ticino/main.level.json')
local dt = 1 / 60
local v = tonumber(os.getenv('SPEED') or '120') / 3.6
local dir = { -0.94, 0.34 }
if os.getenv('DIR') then local a, b = os.getenv('DIR'):match('^(%-?[%d.]+),(%-?[%d.]+)$'); dir = { tonumber(a), tonumber(b) } end
local worstLua, t = 0, 0
local tele = os.getenv('TELEPORT') and {}
if tele then for v in os.getenv('TELEPORT'):gmatch('[^,]+') do tele[#tele + 1] = tonumber(v) end end
-- FREECAM="x,y,t0,t1[,v]": the free camera (Shift+C) leaves the car at t0 (seconds of frames, paused or not), flies to
-- (x, y) at v m/s (no v: there at once) and goes back to the car at t1
local fc = os.getenv('FREECAM') and {}
local cam = { free = false }
local wt, lastAway, lastPaused = 0, nil, nil
-- CAMSTART="x,y,s": the camera stands at (x, y) for the first s seconds, no free camera (the level's camera before it
-- comes to the car: 6.2 km from the car at Manno on the PC, 2026-11-01): the streaming has to stay with the car
local cs = os.getenv('CAMSTART') and {}
if cs then for v in os.getenv('CAMSTART'):gmatch('[^,]+') do cs[#cs + 1] = tonumber(v) end end
if fc then for v in os.getenv('FREECAM'):gmatch('[^,]+') do fc[#fc + 1] = tonumber(v) end end
if fc or cs then
  commands = { isFreeCamera = function() return cam.free end }
  core_camera = { getPositionXYZ = function()
    if cam.free then return cam.x, cam.y, 800 end
    if cs and wt < cs[3] then return cs[1], cs[2], 500 end
    return car.x, car.y, 2
  end }
end
local frames = 0
local way, wayI = os.getenv('ROUTE') and {}, 1
if way then
  for l in realOpen(os.getenv('ROUTE')):lines() do local a, b = l:match('(%S+) (%S+)'); way[#way + 1] = { tonumber(a), tonumber(b) } end
end
local function drive(m)
  while way and way[wayI + 1] do
    local dx, dy = way[wayI + 1][1] - car.x, way[wayI + 1][2] - car.y
    local d = math.sqrt(dx * dx + dy * dy)
    if d > m then car.x, car.y = car.x + dx / d * m, car.y + dy / d * m; return end
    car.x, car.y, wayI, m = way[wayI + 1][1], way[wayI + 1][2], wayI + 1, m - d
  end
  if way then seconds = 0 end        -- the end of the route
end
local hitch                                    -- HITCH="s,ms" (with COST): one frame that long, s seconds into the drive
if os.getenv('HITCH') then local a, b = os.getenv('HITCH'):match('([%d.]+),([%d.]+)'); hitch = { tonumber(a), tonumber(b) } end
local slowOver, hist, lastJ = tonumber(os.getenv('COST_SLOW') or '100'), { 0, 0, 0, 0 }, nil
local audit = os.getenv('CHECK') and dofile(here .. 'ter_check.lua')({ root = root, objs = objs, vec3 = vec3, car = car,
  paused = function() return paused end, stream = stream })
while t < seconds do
  local c0 = os.clock()
  simNow.t, simNow.c, cost.ms = wt, c0, 0
  if NAV_HOOK then NAV_HOOK = NAV_HOOK - 1; if NAV_HOOK <= 0 then NAV_HOOK = nil; stream.onNavgraphReloaded() end end
  -- (the audit's level has no colliders: ask for a rebuild every 50 frames, or reloadCollision would never run)
  if audit and os.getenv('RELOADS') ~= '0' then simFrame = (simFrame or 0) + 1; if simFrame % 50 == 0 then objects.markColDirty(); objects.reloadCollisionIfDirty(os.clock) end end
  stream.onUpdate(dt, dt)
  if hitch and t >= hitch[1] then cost.ms, hitch = cost.ms + hitch[2], nil end
  local ms = (os.clock() - c0) * 1000
  if sizes then                       -- the frame lasts as long as its Lua, its engine work and the rest of a frame (11 ms)
    local whole = 11 + ms * tonumber(os.getenv('SIMCLOCK') or '1') + cost.ms
    dt = whole / 1000
    if wt > 0 then for i, m in ipairs({ 33, 50, 100, 250 }) do if whole > m then hist[i] = hist[i] + 1 end end end
    if whole > slowOver or paused ~= lastJ then
      print(string.format('%.2f s (%.0f, %.0f): frame %.0f ms (Lua %.0f, engine %.0f) %s%s', wt, car.x, car.y, whole, ms, cost.ms,
        tostring(stream.status().act), paused and ', paused' or ''))
      lastJ = paused
    end
  end
  if os.getenv('REALTIME') then while os.clock() - c0 < dt do end end   -- real time (helper tests: it runs beside)
  frames = frames + 1
  if os.getenv('EVERY') and frames % tonumber(os.getenv('EVERY')) == 0 then
    local q = stream.status()
    print(string.format("t %.1f queued %d live %d far %d (coarse %d, hidden %d+%d coarse, doomed %d, queued %d) farTrees %d+%d farBld %d+%d held %d forest %s", t, q.objects.queued, q.objects.live, q.objects.far, q.objects.farLod or 0, (q.objects.farHidden or 0) - (q.objects.farLodHidden or 0), q.objects.farLodHidden or 0, q.objects.farDoomed or 0, q.objects.farQueued or 0, q.objects.farTrees or 0, q.objects.farTrees2 or 0, q.objects.farBld or 0, q.objects.farBld2 or 0, q.objects.bldHeld or 0, tostring(q.forest and (q.forest.queued or q.forest.items))))
  end
  if audit then audit.frame(frames, t) end
  if frames > 3 then worstLua = math.max(worstLua, ms) end
  if os.getenv("SLOW") and frames > 3 then            -- SLOW: Lua frames over this many ms, and the worst of each act
    local act = tostring(stream.status().act)
    ACTS = ACTS or {}
    local w = ACTS[act] or { n = 0, ms = 0, sum = 0 }
    ACTS[act] = w
    w.n, w.ms, w.sum = w.n + 1, math.max(w.ms, ms), w.sum + ms
    if ms > math.max(10, tonumber(os.getenv("SLOW")) or 10) then print(string.format("frame %d: %.1f ms (%s)", frames, ms, act)) end
  end
  if not paused then
    if way then drive(v * dt) else car.x, car.y = car.x + dir[1] * v * dt, car.y + dir[2] * v * dt end
    t = t + dt
  end
  wt = wt + dt
  if fc then
    if wt >= fc[3] and wt < fc[4] then
      if not cam.free then cam.free, cam.x, cam.y = true, car.x, car.y; print(string.format('free camera on at %.1f s', wt)) end
      local dx, dy = fc[1] - cam.x, fc[2] - cam.y
      local d, step = math.sqrt(dx * dx + dy * dy), (fc[5] or 1e9) * dt
      if d <= step then cam.x, cam.y = fc[1], fc[2] else cam.x, cam.y = cam.x + dx / d * step, cam.y + dy / d * step end
    elseif cam.free and wt >= fc[4] then
      cam.free = false
      print(string.format('free camera off at %.1f s', wt))
    end
    local q = stream.status()
    if q.freeCameraAway ~= lastAway or paused ~= lastPaused then
      print(string.format('%.1f s: away %s, car held %s, paused %s, car %.0f,%.0f, live %d, far houses %d+%d held %d',
        wt, tostring(q.freeCameraAway), tostring(q.carHeld), tostring(paused), car.x, car.y, q.objects.live,
        q.objects.farBld or 0, q.objects.farBld2 or 0, q.objects.bldHeld or 0))
      lastAway, lastPaused = q.freeCameraAway, paused
    end
  end
  -- TELEPORT="x,y,s": put the car at (x, y) after s seconds (a long jump, e.g. Manno -> Bellinzona)
  if tele and t >= tele[3] then
    car.x, car.y = tele[1], tele[2]
    print(string.format('teleport to %.0f, %.0f at %.1f s', car.x, car.y, t))
    for _ = 1, 3 do table.remove(tele, 1) end
    if not tele[1] then tele = nil end
  end
end
if audit then audit.done() end
local s = stream.status()
if FARPROF then print(FARPROF()) end   -- a PROF file's own summary (its counters)
if os.getenv("SLOW") then print(string.format("car at %.0f, %.0f", car.x, car.y)) end
for act, w in pairs(ACTS or {}) do print(string.format("  %-18s %6d frames, worst %.1f ms, mean %.2f", act, w.n, w.ms, w.sum / w.n)) end
if sizes then print(string.format('frames over 33/50/100/250 ms: %d %d %d %d of %d in %.0f s', hist[1], hist[2], hist[3], hist[4], frames, wt)) end
local live = 0
for _ in pairs(objs) do live = live + 1 end
print(string.format('drove %.1f km in %.0f s: %d window swaps, %d collision rebuilds, objects made %d deleted %d, in scene %d (%d colliders, %d far)',
  v * seconds / 1000, seconds, counts.swaps, counts.reload, counts.made, counts.deleted, live, s.objects.colliders, s.objects.far))
if type(s.files) == 'table' then
  print(string.format('server: %d tiles ready, %d tiles late (%d after the first 30 s), %d refreshes', s.files.near,
    s.files.late, s.files.lateRun, s.files.refreshes))
end
do  -- the dynamic TSStatics left in the scene (objects.DYN_FLIP, FAR_DYNAMIC: settings dynFlip, farDynamic)
  local dyn, noShadow = 0, 0
  for _, o in pairs(objs) do
    if o.cls == 'TSStatic' and o.f.dynamic == 'true' then dyn = dyn + 1 end
    if o.cls == 'TSStatic' and o.f.castShadows == 'false' then noShadow = noShadow + 1 end
  end
  local ob = require('ticino/objects')
  local lost, queued = ob.dynNear()
  print(string.format('dynamic TSStatics %d (streamed dynamic %d, turned static %d, near ones not queued %d, queued %d), '
    .. 'no shadow %d', dyn, s.objects.dynLive or 0, s.objects.flipped or 0, lost, queued, noShadow))
end
if s.forest and os.getenv('FOREST') then
  print(string.format('forest: %d items live (%d grass; counted %d), made %d, removed %d, queued %d, Forests %d', s.forest.items,
    s.forest.grass or 0, counts.items or 0, s.forest.made, s.forest.removed, s.forest.queued, s.forest.forests))
end
print(string.format('collision pieces made: %d triangles, cells live %d', counts.colTris or 0, s.objects.colCells or -1))
print(string.format('worst Lua frame after the start %.1f ms (luajit CPU; budget %d + %d ms); window now at tile (%d, %d), car tile (%d, %d)',
  worstLua, stream.BUDGET_MS, stream.OBJ_BUDGET_MS, s.window[1] / 256, s.window[2] / 256, s.cell[1], s.cell[2]))
