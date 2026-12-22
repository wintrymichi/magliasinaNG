-- MagliasinaNG wall texture check (thread "Rifare la texture dei muri dalle foto", 2026-12-17). NOT part of the mod.
-- Install: %LOCALAPPDATA%\BeamNG\BeamNG.drive\current\lua\ge\extensions\mngmuri.lua
-- Run:     Bin64\BeamNG.drive.x64.exe -level magliaso_pura/main.level.json -onLevelLoad_ext mngmuri
-- Output:  current\screenshots\mngmuri\<tag>_<point>.jpg + report_<tag>.txt  (tag = file mngmuri_tag.txt in the
--          user folder, e.g. "prima" or "dopo"; default "run"). Free camera at the poses of the cloud renders.
-- During the tour: audio 0, fps capped at 30 (michi's rule for tests that do not measure fps); put back at the end.
local M = {}
local OUT = "screenshots/mngmuri/"
local P = {   -- name, camera x y z, target x y z (level coordinates, same poses as the render3d views)
  {"magliaso_cantonale_est", 1175.07, -941.67, 290.96, 1180.23, -947.86, 289.72},
  {"magliaso_cantonale",     1020.00, -970.90, 294.53, 1014.20, -976.51, 293.44},
  {"magliaso_rotonda",       1109.23, -951.48, 294.03, 1101.22, -950.56, 292.82},
  {"magliaso_ponte",          798.72,-1106.61, 296.46,  790.66,-1106.70, 298.03},
  {"pura_muro_a_corsi",      -278.84,   49.81, 458.64, -284.75,   55.29, 457.52},
  {"pura_curva",             -447.56,  484.81, 487.08, -447.03,  476.76, 487.16},
  {"tornante",               -205.24, -227.74, 428.01, -205.21, -235.80, 427.51},
  {"sopra_magliaso",          675.02,-1005.27, 307.17,  667.29,-1007.53, 309.95},
}
local WARM, SETTLE = 15.0, 6.0
local tag, report, fname = "run", {}, nil
local function add(s) report[#report + 1] = s; log("I", "mngmuri", s) end
local function flush() if fname then writeFile(OUT .. fname, table.concat(report, "\n") .. "\n") end end

local function camAt(p)
  commands.setFreeCamera()
  local dir = vec3(p[5] - p[2], p[6] - p[3], p[7] - p[4]):normalized()
  local q = quatFromDir(dir, vec3(0, 0, 1))
  core_camera.setPosRot(0, p[2], p[3], p[4], q.x, q.y, q.z, q.w)
end

local KEYS = {"AudioMasterVol", "fpsLimitEnabled", "fpsLimit", "fpsLimitBackgroundEnabled"}
local prev = nil
local function testSettings(on)
  if on and not prev then
    prev = {}
    for _, k in ipairs(KEYS) do prev[k] = settings.getValue(k) end
    settings.setValue("AudioMasterVol", 0)
    settings.setValue("fpsLimitEnabled", true)
    settings.setValue("fpsLimit", 30)
  elseif not on and prev then
    for _, k in ipairs(KEYS) do if prev[k] ~= nil then settings.setValue(k, prev[k]) end end
    prev = nil
  end
end

local queue, started, sinceReady, worldReady, step, waitT = nil, false, 0, false, 0, 0
local function build()
  queue = {{kind = "setup"}}
  for _, p in ipairs(P) do queue[#queue + 1] = {kind = "warm", p = p} end   -- round 1: textures stream in
  for _, p in ipairs(P) do queue[#queue + 1] = {kind = "shot", p = p} end   -- round 2: photos
  queue[#queue + 1] = {kind = "done"}
end

local function onUpdate(dtReal)
  local dt = dtReal or 0
  if not started then
    if worldReady then sinceReady = sinceReady + dt; if sinceReady > 25 then started = true; build() end end
    return
  end
  if not queue then return end
  local job = queue[1]
  if not job then queue = nil return end
  if job.kind == "setup" then
    if not FS:directoryExists(OUT) then FS:directoryCreate(OUT, true) end
    local t = readFile("mngmuri_tag.txt"); if t and #t > 0 then tag = t:gsub("%s", "") end
    fname = "report_" .. tag .. "_" .. os.date("%Y%m%d_%H%M%S") .. ".txt"
    add("mngmuri " .. tag .. " " .. os.date("%Y-%m-%d %H:%M:%S") .. " game " .. tostring(beamng_versiond or "?"))
    testSettings(true)
    pcall(function() guihooks.trigger('ChangeState', {state = 'play'}) end)
    if not ui_visibility then pcall(extensions.load, "ui_visibility") end
    if ui_visibility then ui_visibility.set(false) end
    table.remove(queue, 1); flush(); return
  end
  if job.kind == "done" then
    testSettings(false)
    if ui_visibility then ui_visibility.set(true) end
    add("done"); flush(); queue = nil; return
  end
  if step == 0 then camAt(job.p); step, waitT = 1, (job.kind == "warm") and WARM or SETTLE; return end
  waitT = waitT - dt
  if waitT > 0 then return end
  if job.kind == "warm" or step == 2 then table.remove(queue, 1); step = 0; return end
  require("screenshot").createScreenshotTracked({filename = OUT .. tag .. "_" .. job.p[1], writeJPG = true, superSampling = 1})
  add("shot " .. job.p[1]); flush()
  step, waitT = 2, 2
end

M.onUpdate = onUpdate
M.onWorldReadyState = function(s) if s == 2 then worldReady = true end end
M.onExtensionLoaded = function()
  if getMissionFilename and getMissionFilename() ~= "" and scenetree.findObject("theForest") then worldReady = true end
end
M.onExtensionUnloaded = function() testSettings(false) end
return M
