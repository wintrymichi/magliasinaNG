-- MagliasinaNG launcher: how well the map runs on this PC, for the anonymous performance data the player agreed to
-- send (launcher, «Dati sulle prestazioni»). The launcher puts this file into mods\magliasina_perf.zip only after a
-- yes, and takes it out again after a no.
--
-- It measures only on MagliasinaNG's own levels (magliaso_pura, the hill climb levels, the Ticino), never on another map.
-- Nothing leaves the PC from here: every 30 s the totals go to <user folder>/settings/magliasina/prestazioni.json;
-- the launcher reads that file once the game is closed, shows it to the player and sends it.
-- Written: the PC's parts (graphics card, processor, memory), the graphics settings, the loading
-- time, how long each frame took (counts, not a recording), memory, and the same by 500 m square of the map.
-- Not written: names, folders, the player's car, mods' names, anything typed.
--
-- The engine values are the ones the game's own overlay (Ctrl+F) and telemetry read (lua/ge/extensions/core/metrics.lua,
-- telemetry/performanceMetrics.lua, 0.41). Every one is read through pcall: a game version without it leaves a gap.
local M = {}

local FILE = "/settings/magliasina/prestazioni.json"
local VERSION = 1
local MAX_SESSIONS = 20
local SETTLE_S = 10           -- the first seconds after loading (cars, textures) are not driving
local SAMPLE_S = 0.5          -- cpu and gpu time, place, focus
local SLOW_S = 5              -- memory, traffic
local SAVE_S = 30
local CELL_M = 500
local MAX_CELLS = 60          -- the squares with the most time in them
local GB = 1024 * 1024 * 1024

-- the upper edges (ms) of the frame time counts; one more count for what is over the last
local EDGES = {}
for k = 1, 50 do EDGES[#EDGES + 1] = k * 0.5 end          -- to 25 ms by 0.5
for k = 26, 50 do EDGES[#EDGES + 1] = k end               -- to 50 ms by 1
for k = 11, 20 do EDGES[#EDGES + 1] = k * 5 end           -- to 100 ms by 5
for _, e in ipairs({150, 250, 500, 1000}) do EDGES[#EDGES + 1] = e end

local GFX = {"GraphicOverallQuality", "GraphicMeshQuality", "GraphicTerrainQuality", "GraphicTextureQuality",
  "GraphicLightingQuality", "GraphicShadowsQuality", "GraphicClusteredQuality", "GraphicGrassDensity",
  "GraphicMaxDecalCount", "GraphicAnisotropic", "GraphicAntialias", "GraphicAntialiasType", "GraphicDynReflectionQuality",
  "GraphicDynMirrorsQuality", "GraphicCloudsQuality", "GraphicDisplayModes", "GraphicDisplayResolutions",
  "PostFXSSAOGeneralQuality", "PostFXSSREnabled", "vsync", "fpsLimitEnabled", "fpsLimit", "trafficAmount",
  "trafficParkingAmount", "trafficSimpleVehicles"}

local cur = nil               -- the session being measured
local data = nil              -- the file's table
local sampleT, slowT, saveT, skip, measuring = 0, 0, 0, true, false
local cell = nil
local adapterPoll = true      -- off when asking the graphics card for its memory takes too long

local function try(f, ...)
  local ok, v = pcall(f, ...)
  if ok then return v end
  return nil
end

local function round(v, d)
  if type(v) ~= "number" or v ~= v or v == math.huge or v == -math.huge then return nil end
  local m = 10 ^ (d or 0)
  return math.floor(v * m + 0.5) / m
end

local function engine(name)
  local v = tonumber(try(function() return VariableRegistry.get(name, -1) end))
  if not v or v ~= v or v < 0 or v == math.huge then return nil end
  return v
end

local function levelOf(path)
  local l = type(path) == "string" and path:lower():match("levels/([%w_%-]+)")
  if not l then return nil end
  if l == "magliaso_pura" or l == "ticino" or l:find("^magliasina_") then return l end
  return nil
end

local function gpus()
  local list = try(function() return Engine.Platform.getGPUAdaptersInfo() end)
  return type(list) == "table" and list or {}
end

local function activeGpu(name)
  local best = nil
  for _, g in ipairs(gpus()) do
    if name and g.name == name then return g end
    if not best or (g.dedicatedVideoMemoryBytes or 0) > (best.dedicatedVideoMemoryBytes or 0) then best = g end
  end
  return best or {}
end

local function pcInfo()
  local pc = {}
  local name = try(function() return Engine.Platform.getGPUInfo().name end)
  local g = activeGpu(name)
  pc.gpu = name or g.name
  pc.gpu_driver = g.driverVersion and tostring(g.driverVersion) or nil
  pc.vram_gb = round((g.dedicatedVideoMemoryBytes or 0) / GB, 1)
  pc.api = try(function() return Engine.Render.getAdapterType() end)
  local c = try(function() return Engine.Platform.getCPUInfo() end) or {}
  pc.cpu = c.name
  pc.cores = c.coresPhysical
  pc.threads = c.coresLogical
  local m = try(function() return Engine.Platform.getMemoryInfo() end) or {}
  pc.ram_gb = round((m.osPhysAvailable or 0) / GB, 1)
  pc.commit_gb = round((m.osVirtAvailable or 0) / GB, 1)
  pc.laptop = try(function() return Engine.Platform.getPowerInfo().batteryPresent end)
  local s = try(function() return core_modmanager.getStats() end)
  if type(s) == "table" then pc.mods = (tonumber(s.zip) or 0) + (tonumber(s.unpacked) or 0) end
  return pc
end

local function gfxInfo()
  local out = {}
  for _, k in ipairs(GFX) do
    local v = try(function() return settings.getValue(k) end)
    if type(v) == "number" or type(v) == "boolean" or type(v) == "string" then out[k] = v end
  end
  return out
end

local function focused()
  local f = try(function() return Engine.isProgramFocused() end)
  return f ~= false
end

local function limitedBy()
  if try(function() return render_openxr.isSessionRunning() end) then return "vr" end
  if try(function() return settings.getValue("fpsLimitEnabled") end) then return "limiter" end
  if try(function() return settings.getValue("vsync") end) then return "vsync" end
  return nil
end

local function readFile()
  if data then return data end
  local d = try(jsonReadFile, FILE)
  data = type(d) == "table" and d.version == VERSION and type(d.sessions) == "table" and d or {version = VERSION, sessions = {}}
  return data
end

-- the frame time under which `share` of the frames are (linear in its count's range)
local function percentile(h, n, share)
  local want, at = n * share, 0
  for k = 1, #EDGES + 1 do
    local c = h[k]
    if c > 0 and at + c >= want then
      local lo = k > 1 and EDGES[k - 1] or 0
      local hi = EDGES[k] or 2000
      return lo + (hi - lo) * (want - at) / c
    end
    at = at + c
  end
  return EDGES[#EDGES]
end

local function summary(s)
  local out = {level = s.level, game = s.game, at = s.at, phase = s.phase, ended = s.ended, load_s = round(s.loadS, 1),
               ready_at = s.readyAt, pc = s.pc, gfx = s.gfx, limited = s.limited}
  if s.n > 0 then
    out.drive = {seconds = round(s.sec, 0), frames = s.n, fps = round(s.n / s.sec, 1),
      p50_ms = round(percentile(s.h, s.n, 0.5), 1), p99_ms = round(percentile(s.h, s.n, 0.99), 1),
      over50 = s.over50, over100 = s.over100, over250 = s.over250, max_ms = round(s.maxMs, 0),
      cpu_ms = s.cpuN > 0 and round(s.cpu / s.cpuN, 1) or nil, gpu_ms = s.gpuN > 0 and round(s.gpu / s.gpuN, 1) or nil,
      hist = s.h}
    local list = {}
    for key, c in pairs(s.cells) do
      if c.n > 0 and c.sec >= 3 then list[#list + 1] = {key, c} end
    end
    table.sort(list, function(a, b) if a[2].sec ~= b[2].sec then return a[2].sec > b[2].sec end return a[1] < b[1] end)
    out.cells = {}
    for k = 1, math.min(#list, MAX_CELLS) do
      local c = list[k][2]
      out.cells[k] = {x = c.x, y = c.y, seconds = round(c.sec, 0), fps = round(c.n / c.sec, 1), over100 = c.over100}
    end
  end
  out.memory = next(s.mem) and s.mem or nil
  return out
end

local function save()
  if not cur then return end
  local d = readFile()
  d.sessions[cur.slot] = summary(cur)
  local ok, err = pcall(jsonWriteFile, FILE, d, false)
  if not ok then log("W", "magliasina_perf", "not written: " .. tostring(err)) end
end

local function start(level)
  local d = readFile()
  while #d.sessions >= MAX_SESSIONS do table.remove(d.sessions, 1) end
  local h = {}
  for k = 1, #EDGES + 1 do h[k] = 0 end
  cur = {level = level, slot = #d.sessions + 1, at = os.time(), clock = os.clockhp(), phase = "loading", ended = false,
         game = tostring(beamng_versiond or beamng_version or "?"), h = h, n = 0, sec = 0, over50 = 0, over100 = 0,
         over250 = 0, maxMs = 0, cpu = 0, cpuN = 0, gpu = 0, gpuN = 0, cells = {}, mem = {}}
  cur.pc, cur.gfx, cur.limited = pcInfo(), gfxInfo(), limitedBy()
  sampleT, slowT, saveT, skip, measuring, cell = 0, 0, 0, true, false, nil
  save()
  log("I", "magliasina_perf", "measuring " .. level)
end

local function finish()
  if not cur then return end
  cur.ended = true
  save()
  cur, cell = nil, nil
end

local function peak(key, v, low)
  if not v then return end
  local old = cur.mem[key]
  if not old or (low and v < old) or (not low and v > old) then cur.mem[key] = v end
end

local function slowSample()
  local m = try(function() return Engine.Platform.getMemoryInfo() end)
  if type(m) == "table" then
    if (m.processPhysUsed or 0) > 0 then peak("game_ram_gb", round(m.processPhysUsed / GB, 1)) end
    if (m.processVirtUsed or 0) > 0 then peak("game_commit_gb", round(m.processVirtUsed / GB, 1)) end
    if m.osPhysAvailable and m.osPhysUsed then peak("free_ram_gb", round((m.osPhysAvailable - m.osPhysUsed) / GB, 1), true) end
  end
  if adapterPoll then
    local t = os.clockhp()
    local g = activeGpu(cur.pc.gpu)
    if (os.clockhp() - t) * 1000 > 3 then adapterPoll = false end
    if g.localUsageBytes then peak("game_vram_gb", round(g.localUsageBytes / GB, 1)) end
  end
  local r = try(function() return Engine.Render.getMemoryInfo() end)
  if type(r) == "table" and r.valid and r.availableBytes then peak("free_vram_gb", round(r.availableBytes / GB, 1), true) end
  peak("traffic", try(function() return gameplay_traffic.getTrafficAmount(true) end))
  peak("vehicles", try(function() return be:getObjectCount() end))
end

local function sample()
  measuring = focused()
  local cpu, gpu = engine("$fps::cpuTime"), engine("$fps::gpuTime")
  if measuring and not skip then
    if cpu then cur.cpu, cur.cpuN = cur.cpu + cpu, cur.cpuN + 1 end
    if gpu then cur.gpu, cur.gpuN = cur.gpu + gpu, cur.gpuN + 1 end
  end
  local p = try(function() return core_camera.getPosition() end)
  if p then
    local x, y = math.floor(p.x / CELL_M), math.floor(p.y / CELL_M)
    local key = x .. "_" .. y
    cell = cur.cells[key]
    if not cell then
      cell = {x = x, y = y, sec = 0, n = 0, over100 = 0}
      cur.cells[key] = cell
    end
  end
end

local function onUpdate(dtReal, dtSim, dtRaw)
  if not cur or cur.phase ~= "driving" then return end
  local dt = dtRaw or dtReal or 0
  sampleT, slowT, saveT = sampleT + dt, slowT + dt, saveT + dt
  if sampleT >= SAMPLE_S then sampleT = 0; sample() end
  if slowT >= SLOW_S then slowT = 0; slowSample() end
  if saveT >= SAVE_S then saveT = 0; save(); skip = true; return end      -- the frame after writing is not counted
  if cur.settle > 0 then cur.settle = cur.settle - dt; skip = true; return end
  -- paused, in the background: not counted, nor is the first frame after it
  if not measuring or not dtSim or dtSim <= 0 or dt <= 0 then skip = true; return end
  if skip then skip = false; return end
  local ms = dt * 1000
  local k
  if ms <= 25 then k = math.max(1, math.ceil(ms * 2))
  else
    k = 51
    while EDGES[k] and ms > EDGES[k] do k = k + 1 end
  end
  local s = cur
  s.h[k] = s.h[k] + 1
  s.n, s.sec = s.n + 1, s.sec + dt
  if ms > 50 then s.over50 = s.over50 + 1 end
  if ms > 100 then s.over100 = s.over100 + 1 end
  if ms > 250 then s.over250 = s.over250 + 1 end
  if ms > s.maxMs then s.maxMs = ms end
  if cell then
    cell.n, cell.sec = cell.n + 1, cell.sec + dt
    if ms > 100 then cell.over100 = cell.over100 + 1 end
  end
end

M.onClientPreStartMission = function(path)
  finish()
  local l = levelOf(path)
  if l then start(l) end
end
M.onWorldReadyState = function(state)
  if not cur or state ~= 2 or cur.phase ~= "loading" then return end
  cur.loadS = os.clockhp() - cur.clock
  cur.readyAt = os.time()
  cur.phase = "driving"
  cur.settle = SETTLE_S
  slowSample()
  save()
end
M.onUpdate = onUpdate
M.onClientEndMission = finish
M.onExit = finish

return M
