-- The parts of the Ticino base scene that are not loaded with the level (GE extension 'ticino_base', modScript.lua).
-- region_base.py writes them out of main/ (2026-12-22, "base pari"):
--
--   ai/roads.json  the 57,504 AI DecalRoads (AIRoads and tunnels groups, 96 MB of the scene). The level loaded every
--                  one of them, map.lua built a 1.1 GB AI map from them at the load, and stream.lua (AI_MAP false, the
--                  default since 2026-11-01) deleted them all again and read the map empty. Now they are made only
--                  when settings/ticino.json says "aiMap": true: the same roads (fields and nodes as the scene had
--                  them, edges built in the call: insertNodeNoRegen + regenerate, BeamNG.Earth's probe P3), in the
--                  same groups, then map.reset() reads the AI map from them as the level load did.
--   sounds.json    the 4,343 river and lake emitters (ambient_water): made round the camera (RADIUS_M), dropped
--                  beyond RADIUS_M + HYST_M, instead of 4,343 looping FMOD events in the scene everywhere at once.
--
-- Console:  ticino_base.stats()   ticino_base.loadAIRoads()   ticino_base.soundsOff()

local M = {}
local pace = require('ticino/pace')      -- pace.busy: this frame changed the scene already (set by stream.lua)

M.LEVEL = 'ticino'
M.AI_FILE = '/levels/ticino/ai/roads.json'
M.SOUNDS_FILE = '/levels/ticino/sounds.json'
M.SETTINGS_FILE = '/settings/ticino.json'
M.SOUNDS = true            -- settings "sounds": false keeps the level silent (no emitter made)
M.RADIUS_M = 600           -- emitters this close to the camera are made (the river event is heard ~150 m)
M.HYST_M = 150             -- ... and dropped beyond RADIUS_M + HYST_M
M.MOVE_M = 100             -- the set is looked at again once the camera moved this far
M.CELL_M = 500             -- the grid of the emitter index
M.PER_FRAME = 8            -- emitters made or dropped a frame at most
M.SKIP_BUSY = false        -- true: none is made or dropped in a frame in which the streamer changed the scene
                           -- (pace.busy; at most 6 come with one MOVE_M, 600 m away, and are heard from ~150 m)
M.SOUND_GROUP = 'ticino_sounds'

local inLevel = false
local sounds = nil         -- { points = { {x, y, z, ev}, ... }, events = {...}, grid = { [key] = {i, ...} } }
local live = {}            -- point index -> object id
local liveCount = 0
local lastXY = nil
local queue = nil          -- { add = {i...}, drop = {i...} }
local aiState = 'off'

local function log_(level, msg) if rawget(_G, 'log') then log(level, 'ticino', msg) else print(msg) end end

-- ------------------------------------------------------------------ pure parts (tests/base_test.lua)
-- the fields of an AI road line (ai/roads.json: one JSON object a line, as items.level.json without persistentId,
-- __parent and position, plus "g" = its group) the road gets with setField, as strings, in a fixed order
local SKIP = { class = true, name = true, nodes = true, g = true, position = true, persistentId = true, __parent = true }
function M.roadFields(o)
  local keys = {}
  for k, _ in pairs(o) do if not SKIP[k] then keys[#keys + 1] = k end end
  table.sort(keys)
  local out = {}
  for _, k in ipairs(keys) do
    local v = o[k]
    if type(v) == 'boolean' then v = v and '1' or '0' else v = tostring(v) end
    out[#out + 1] = { k, v }
  end
  return out
end

local function cellKey(cx, cy) return cx * 65536 + cy end

-- the emitter index: points by grid cell
function M.index(points, cell)
  local grid = {}
  for i, p in ipairs(points) do
    local k = cellKey(math.floor(p[1] / cell), math.floor(p[2] / cell))
    local l = grid[k]
    if not l then l = {}; grid[k] = l end
    l[#l + 1] = i
  end
  return grid
end

-- which points to make and which live ones to drop for a camera at (x, y): { add = {i...}, drop = {i...} }, nearest
-- first. live: point index -> anything.
function M.plan(points, grid, cell, live_, x, y, radius, hyst)
  local r2, d2 = radius * radius, (radius + hyst) * (radius + hyst)
  local add = {}
  local n = math.ceil(radius / cell)
  local cx, cy = math.floor(x / cell), math.floor(y / cell)
  for gx = cx - n, cx + n do
    for gy = cy - n, cy + n do
      for _, i in ipairs(grid[cellKey(gx, gy)] or {}) do
        local p = points[i]
        local dd = (p[1] - x) ^ 2 + (p[2] - y) ^ 2
        if dd <= r2 and not live_[i] then add[#add + 1] = { i, dd } end
      end
    end
  end
  table.sort(add, function(a, b) if a[2] ~= b[2] then return a[2] < b[2] end return a[1] < b[1] end)
  for k, a in ipairs(add) do add[k] = a[1] end
  local drop = {}
  for i, _ in pairs(live_) do
    local p = points[i]
    if (p[1] - x) ^ 2 + (p[2] - y) ^ 2 > d2 then drop[#drop + 1] = i end
  end
  table.sort(drop)
  return { add = add, drop = drop }
end

-- ------------------------------------------------------------------ the game
local function readJson(path)
  local text = readFile(path)
  if not text then return nil end
  local ok, t = pcall(jsonDecode, text)
  if ok and type(t) == 'table' then return t end
  log_('W', path .. ' is not valid JSON: ignored')
end

local function settings()
  local s = (FS:fileExists(M.SETTINGS_FILE) and readJson(M.SETTINGS_FILE)) or {}
  return type(s) == 'table' and s or {}
end

local function group(name)
  local g = scenetree.findObject(name)
  if not g then
    g = createObject('SimGroup')
    g.canSave = false
    g:registerObject(name)
    scenetree.MissionGroup:addObject(g)
  end
  return g
end

-- The AI DecalRoads of ai/roads.json made in the scene and the AI map read from them (settings aiMap true).
function M.loadAIRoads()
  if not FS:fileExists(M.AI_FILE) then
    aiState = 'no ' .. M.AI_FILE .. ' (an older base keeps the AI roads in its scene)'
    log_('I', 'AI roads: ' .. aiState)
    return 0
  end
  local t0 = os.clock()
  local text = readFile(M.AI_FILE)
  local n, nodes, bad = 0, 0, 0
  local groups = {}
  for line in text:gmatch('[^\n]+') do
    local ok, o = pcall(jsonDecode, line)
    if ok and type(o) == 'table' and type(o.nodes) == 'table' and #o.nodes >= 2 then
      local g = groups[o.g or 'AIRoads']
      if not g then g = group(o.g or 'AIRoads'); groups[o.g or 'AIRoads'] = g end
      local r = createObject('DecalRoad')
      for _, f in ipairs(M.roadFields(o)) do r:setField(f[1], 0, f[2]) end
      r.canSave = false
      r:registerObject(o.name or '')
      g:addObject(r)
      for _, p in ipairs(o.nodes) do r:insertNodeNoRegen(vec3(p[1], p[2], p[3]), p[4], -1) end
      r:regenerate()
      n, nodes = n + 1, nodes + #o.nodes
    else
      bad = bad + 1
    end
  end
  text = nil
  local tRoads = os.clock() - t0
  local ok, err = pcall(function() map.reset() end)
  aiState = string.format('%d AI roads made (%d nodes, %d bad lines) in %.1f s, AI map read %s in %.1f s', n, nodes,
    bad, tRoads, ok and 'ok' or ('FAILED: ' .. tostring(err)), os.clock() - t0 - tRoads)
  log_(ok and 'I' or 'E', aiState)
  return n
end

local function loadSounds()
  sounds, live, liveCount, lastXY, queue = nil, {}, 0, nil, nil
  if not M.SOUNDS or not FS:fileExists(M.SOUNDS_FILE) then return end
  local d = readJson(M.SOUNDS_FILE)
  if not d or type(d.points) ~= 'table' or type(d.events) ~= 'table' then return end
  if type(d.radius) == 'number' then M.RADIUS_M = d.radius end
  sounds = { points = d.points, events = d.events, fields = d.fields or {} }
  sounds.grid = M.index(sounds.points, M.CELL_M)
  log_('I', string.format('ambient sounds: %d emitters, made within %d m of the camera', #d.points, M.RADIUS_M))
end

local function makeEmitter(i)
  local p = sounds.points[i]
  local e = Sim.upcast(createObject('SFXEmitter'))
  if not e then return nil end
  e:setTransform(MatrixF(true))
  e:setField('track', 0, sounds.events[p[4] + 1])
  for k, v in pairs(sounds.fields) do
    if type(v) == 'boolean' then v = v and '1' or '0' end
    e:setField(k, 0, tostring(v))
  end
  if p[5] then e:setField('volume', 0, tostring(p[5])) end
  e:setPosition(vec3(p[1], p[2], p[3]))
  e.canSave = false
  e:registerObject('')
  group(M.SOUND_GROUP):addObject(e)
  pcall(function() e:play() end)
  return e:getID()
end

local function dropEmitter(i)
  local id = live[i]
  live[i] = nil
  liveCount = liveCount - 1
  local o = id and scenetree.findObjectById(id)
  if o then o:delete() end
end

local function camXY()
  local cam = rawget(_G, 'core_camera')
  if cam and cam.getPositionXYZ then
    local ok, x, y = pcall(cam.getPositionXYZ)
    if ok and type(x) == 'number' then return x, y end
  end
end

local function stepSounds()
  if not sounds then return end
  local x, y = camXY()
  if not x then return end
  if not lastXY or (x - lastXY[1]) ^ 2 + (y - lastXY[2]) ^ 2 > M.MOVE_M * M.MOVE_M then
    lastXY = { x, y }
    queue = M.plan(sounds.points, sounds.grid, M.CELL_M, live, x, y, M.RADIUS_M, M.HYST_M)
    queue.ai, queue.di = 1, 1
  end
  if not queue or (M.SKIP_BUSY and pace.busy) then return end
  local budget = M.PER_FRAME
  while budget > 0 and queue.di <= #queue.drop do
    local i = queue.drop[queue.di]
    queue.di = queue.di + 1
    if live[i] then dropEmitter(i); budget = budget - 1 end
  end
  while budget > 0 and queue.ai <= #queue.add do
    local i = queue.add[queue.ai]
    queue.ai = queue.ai + 1
    if not live[i] then
      local id = makeEmitter(i)
      if id then live[i] = id; liveCount = liveCount + 1 end
      budget = budget - 1
    end
  end
  if queue.di > #queue.drop and queue.ai > #queue.add then queue = nil end
end

function M.soundsOff()
  for i, _ in pairs(live) do dropEmitter(i) end
  sounds, queue, lastXY = nil, nil, nil
end

function M.stats()
  local s = { inLevel = inLevel, ai = aiState, soundsLive = liveCount, soundsQueued = queue and
              (#queue.add - queue.ai + 1 + #queue.drop - queue.di + 1) or 0, soundPoints = sounds and #sounds.points or 0 }
  if rawget(_G, 'dump') then dump(s) end
  return s
end

function M.onClientPostStartMission(levelPath)
  inLevel = type(levelPath) == 'string' and levelPath:find('/levels/' .. M.LEVEL .. '/', 1, true) ~= nil
  live, liveCount, sounds, queue, lastXY, aiState = {}, 0, nil, nil, nil, 'off'
  if not inLevel then return end
  local s = settings()
  if type(s.sounds) == 'boolean' then M.SOUNDS = s.sounds end
  local ok, err = pcall(loadSounds)
  if not ok then log_('E', 'ambient sounds not loaded: ' .. tostring(err)) end
  if s.aiMap == true then
    ok, err = pcall(M.loadAIRoads)
    if not ok then log_('E', 'AI roads not made: ' .. tostring(err)) end
  else
    aiState = 'off (settings aiMap is not true: no AI roads, no AI map)'
  end
end

function M.onClientEndMission()
  inLevel = false
  -- the level's objects (our groups are in MissionGroup) go with it
  live, liveCount, sounds, queue, lastXY = {}, 0, nil, nil, nil
end

function M.onUpdate()
  if not inLevel or not sounds then return end
  local ok, err = pcall(stepSounds)
  if not ok then
    log_('E', 'ambient sounds stopped: ' .. tostring(err))
    sounds = nil
  end
end

return M
