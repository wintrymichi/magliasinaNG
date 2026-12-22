-- MagliasinaNG benchmark (thread "Ottimizzare le prestazioni del Malcantone", 2026-12-14). NOT part of the mod.
-- Same fixed camera tour for every test zip, so the numbers of two zips compare.
-- Install: copy to %LOCALAPPDATA%\BeamNG\BeamNG.drive\current\lua\ge\extensions\mngbench.lua
-- Run:    load Magliaso-Pura, wait until it is drivable, open the console (~) and type   extensions.load("mngbench")
--         or start Bin64\BeamNG.drive.x64.exe -level magliaso_pura/main.level.json -onLevelLoad_ext mngbench
-- Output: %LOCALAPPDATA%\BeamNG\BeamNG.drive\current\screenshots\mngbench\report_<time>.txt (+ one photo per spot)
-- The graphics settings are NOT changed (choose the preset before); only the fps limits and the audio are turned off
-- during the tour and put back at the end. Remove the file from the user folder after the tests.
local M = {}
local OUT = "screenshots/mngbench/"

-- name, x, y, road z, bearing (deg from north), pitch down (deg); camera 1.45 m over road/terrain
local SPOTS = {
  {"01_magliaso_paese",    1183,  -725, 314.2,  -58,  8},
  {"02_rotonda_magliaso",   783, -1143, 280.0,   20,  6},
  {"03_prato_ovest",      -1431,   562, 575.7,   89,  4},
  {"04_prato_sudovest",   -2561,  2119, 549.1,  177,  8},
  {"05_piana_tresa",      -1473, -1738, 310.8,  135,  8},
  {"06_prato_alto",       -1318,  3810, 769.9,  -87,  8},
  {"07_tornante_pura",     -206,  -220, 420.0,  200,  6},
  {"08_pura",               288,  -892, 600.0,   90,  6},
}
local AERIAL = {"09_aereo_magliaso", 1100, -900, 520.0, -60, 25}   -- 200 m up, looking over the villages
local SETTLE_WARM, SETTLE, MEASURE = 12.0, 6.0, 10.0              -- s; MEASURE = one full turn of the camera

local report, t0, tReady = {}, os.time(), nil
local function add(s) report[#report + 1] = s; log("I", "mngbench", s) end
local fname = nil
local function flush() writeFile(OUT .. fname, table.concat(report, "\n") .. "\n") end
local function th(x, y) return core_terrain and core_terrain.getTerrainHeight and core_terrain.getTerrainHeight(vec3(x, y, 0)) end

local function camAt(s, yawOff, abs)
  commands.setFreeCamera()
  local b, p = math.rad(s[5] + (yawOff or 0)), math.rad(s[6])
  local z = abs and s[4] or (math.max(s[4], th(s[2], s[3]) or s[4]) + 1.45)
  local dir = vec3(math.sin(b) * math.cos(p), math.cos(b) * math.cos(p), -math.sin(p))
  local q = quatFromDir(dir:normalized(), vec3(0, 0, 1))
  core_camera.setPosRot(0, s[2], s[3], z, q.x, q.y, q.z, q.w)
end

local prev = nil
local KEYS = {"AudioMasterVol", "fpsLimitBackgroundEnabled", "fpsLimitEnabled"}
local function testSettings(on)
  if on and not prev then
    prev = {}
    for _, k in ipairs(KEYS) do prev[k] = settings.getValue(k) end
    settings.setValue("AudioMasterVol", 0)
    settings.setValue("fpsLimitBackgroundEnabled", false)
    settings.setValue("fpsLimitEnabled", false)
  elseif not on and prev then
    for _, k in ipairs(KEYS) do if prev[k] ~= nil then settings.setValue(k, prev[k]) end end
    prev = nil
  end
end

local function counts()
  local function n(cls) local ok, l = pcall(function() return scenetree.findClassObjects(cls) end); return ok and l and #l or -1 end
  add(string.format("objects: TSStatic %d, GroundCover %d, SpotLight %d, DecalRoad %d, SFXEmitter %d",
    n("TSStatic"), n("GroundCover"), n("SpotLight"), n("DecalRoad"), n("SFXEmitter")))
  local ok, nf = pcall(function() return #scenetree.findObject("theForest"):getData():getItems() end)
  add("forest items: " .. tostring(ok and nf or "?"))
  for _, k in ipairs({"GraphicDisplayResolutions", "GraphicDisplayModes", "GraphicMeshQuality", "GraphicTextureQuality",
                      "GraphicShadowsQuality", "GraphicGrassDensity", "GraphicLightingQuality", "GraphicPostfxQuality",
                      "vsync", "GraphicAntialias"}) do
    local okv, v = pcall(settings.getValue, k)
    if okv and v ~= nil then add("setting " .. k .. " = " .. tostring(v)) end
  end
end

local queue, started, waitT, step, frames, sinceReady, worldReady = nil, false, 0, 0, nil, 0, false
local function build()
  queue = {{kind = "setup"}}
  for _, s in ipairs(SPOTS) do queue[#queue + 1] = {kind = "warm", s = s} end   -- round 1: textures stream in
  for _, s in ipairs(SPOTS) do queue[#queue + 1] = {kind = "spot", s = s} end   -- round 2: measure
  queue[#queue + 1] = {kind = "warm", s = AERIAL, abs = true}
  queue[#queue + 1] = {kind = "spot", s = AERIAL, abs = true}
  queue[#queue + 1] = {kind = "done"}
end

local function stats(name, f)
  table.sort(f)
  local sum = 0; for _, d in ipairs(f) do sum = sum + d end
  local n = #f
  if n == 0 then add(name .. ": no frames") return end
  local avg = n / sum
  local p99 = f[math.max(1, math.floor(n * 0.99))]          -- 1 % slowest frames
  add(string.format("fps %-22s media %6.1f   1%% low %6.1f   frame max %5.0f ms   (%d frames)", name, avg, 1 / p99, f[n] * 1000, n))
  return avg
end

local sumAvg, nAvg = 0, 0
local function onUpdate(dtReal)
  local dt = dtReal or 0
  if not started then
    if worldReady then sinceReady = sinceReady + dt; if sinceReady > 10 then started = true; build() end end
    return
  end
  if not queue then return end
  local job = queue[1]
  if not job then queue = nil return end
  if job.kind == "setup" then
    if not FS:directoryExists(OUT) then FS:directoryCreate(OUT, true) end
    fname = "report_" .. os.date("%Y%m%d_%H%M%S") .. ".txt"
    add("MagliasinaNG benchmark " .. os.date("%Y-%m-%d %H:%M:%S") .. "  game " .. tostring(beamng_versiond or "?"))
    add("level: " .. tostring(getMissionFilename and getMissionFilename() or "?"))
    if tReady then add(string.format("load: extension loaded -> world ready %d s", os.difftime(tReady, t0))) end
    counts()
    testSettings(true)
    pcall(function() guihooks.trigger('ChangeState', {state = 'play'}) end)
    if not ui_visibility then pcall(extensions.load, "ui_visibility") end
    if ui_visibility then ui_visibility.set(false) end
    table.remove(queue, 1); flush(); return
  end
  if job.kind == "done" then
    if nAvg > 0 then add(string.format("MEDIA DEI PUNTI: %.1f fps", sumAvg / nAvg)) end
    testSettings(false)
    if ui_visibility then ui_visibility.set(true) end
    add("done"); flush(); queue = nil; return
  end
  if job.kind == "warm" then
    if step == 0 then camAt(job.s, 0, job.abs); step, waitT = 1, SETTLE_WARM; return end
    waitT = waitT - dt
    if waitT <= 0 then table.remove(queue, 1); step = 0 end
    return
  end
  -- spot: settle, then one slow full turn of the camera while the frame times are recorded, then a photo
  if step == 0 then camAt(job.s, 0, job.abs); step, waitT = 1, SETTLE; return end
  if step == 1 then waitT = waitT - dt; if waitT <= 0 then step, waitT, frames = 2, MEASURE, {} end; return end
  if step == 2 then
    if dt > 0 then frames[#frames + 1] = dt end
    waitT = waitT - dt
    camAt(job.s, 360 * (1 - math.max(waitT, 0) / MEASURE), job.abs)
    if waitT <= 0 then
      local a = stats(job.s[1], frames); if a then sumAvg, nAvg = sumAvg + a, nAvg + 1 end
      flush(); camAt(job.s, 0, job.abs); step, waitT = 3, 2
    end
    return
  end
  if step == 3 then
    waitT = waitT - dt
    if waitT <= 0 then
      require("screenshot").createScreenshotTracked({filename = OUT .. job.s[1], writeJPG = true, superSampling = 1})
      step, waitT = 4, 2
    end
    return
  end
  if step == 4 then waitT = waitT - dt; if waitT <= 0 then table.remove(queue, 1); step = 0 end end
end

M.onUpdate = onUpdate
M.onWorldReadyState = function(state) if state == 2 and not worldReady then worldReady = true; tReady = os.time() end end
M.onExtensionLoaded = function()
  -- loaded from the console on a level that is already running
  if getMissionFilename and getMissionFilename() ~= "" and scenetree.findObject("theForest") then worldReady = true end
end
M.onExtensionUnloaded = function() testSettings(false) end
return M
