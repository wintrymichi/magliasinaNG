-- MagliasinaNG 2026-12-18: 9:16 screenshots (phone shots of the Magliaso fuel stations, drone views of the Banco
-- football ground and of Aranno), base v3.2 + overlay zz_mng_distributori.zip.
-- Start: Bin64\BeamNG.drive.x64.exe -level magliaso_pura/main.level.json -onLevelLoad_ext mngfoto916
-- Writes screenshots/mngfoto916/*.jpg (cropped to 9:16 in the cloud), report.txt, loaded.txt and done.txt.
local M = {}
local OUT = "screenshots/mngfoto916/"
local VIEWS = {  -- name, camera x, y, z, target x, y, z, fov
  {"avia_a_f55", 1323.44, -925.16, 288.90, 1311.96, -942.06, 288.60, 55},
  {"avia_a_f75", 1323.44, -925.16, 288.90, 1311.96, -942.06, 288.60, 75},
  {"avia_a_f95", 1323.44, -925.16, 288.90, 1311.96, -942.06, 288.60, 95},
  {"avia_b_f55", 1294.97, -930.69, 289.60, 1313.43, -941.77, 288.40, 55},
  {"avia_b_f75", 1294.97, -930.69, 289.60, 1313.43, -941.77, 288.40, 75},
  {"avia_b_f95", 1294.97, -930.69, 289.60, 1313.43, -941.77, 288.40, 95},
  {"eni_a_f55", 1542.95, -874.62, 283.40, 1569.01, -875.57, 283.30, 55},
  {"eni_a_f75", 1542.95, -874.62, 283.40, 1569.01, -875.57, 283.30, 75},
  {"eni_a_f95", 1542.95, -874.62, 283.40, 1569.01, -875.57, 283.30, 95},
  {"eni_b_f55", 1559.97, -849.91, 282.90, 1567.31, -878.04, 283.00, 55},
  {"eni_b_f75", 1559.97, -849.91, 282.90, 1567.31, -878.04, 283.00, 75},
  {"eni_b_f95", 1559.97, -849.91, 282.90, 1567.31, -878.04, 283.00, 95},
  {"anfra_a_f55", 1706.30, -655.34, 278.40, 1700.74, -636.96, 278.00, 55},
  {"anfra_a_f75", 1706.30, -655.34, 278.40, 1700.74, -636.96, 278.00, 75},
  {"anfra_a_f95", 1706.30, -655.34, 278.40, 1700.74, -636.96, 278.00, 95},
  {"anfra_b_f55", 1721.03, -633.92, 277.80, 1700.17, -637.78, 277.80, 55},
  {"anfra_b_f75", 1721.03, -633.92, 277.80, 1700.17, -637.78, 277.80, 75},
  {"anfra_b_f95", 1721.03, -633.92, 277.80, 1700.17, -637.78, 277.80, 95},
  {"banco_a_f60", -1999.76, 1869.72, 635.30, -2076.80, 1925.30, 565.30, 60},
  {"banco_a_f80", -1999.76, 1869.72, 635.30, -2076.80, 1925.30, 565.30, 80},
  {"banco_b_f60", -2153.85, 1980.88, 635.30, -2076.80, 1925.30, 565.30, 60},
  {"banco_b_f80", -2153.85, 1980.88, 635.30, -2076.80, 1925.30, 565.30, 80},
  {"banco_c_f60", -2041.70, 1973.96, 675.30, -2076.80, 1925.30, 565.30, 60},
  {"banco_c_f80", -2041.70, 1973.96, 675.30, -2076.80, 1925.30, 565.30, 80},
  {"aranno_a_f60", -60.00, 2690.00, 860.00, 50.00, 2910.00, 720.00, 60},
  {"aranno_a_f80", -60.00, 2690.00, 860.00, 50.00, 2910.00, 720.00, 80},
  {"aranno_b_f60", 280.00, 2700.00, 930.00, 50.00, 2920.00, 720.00, 60},
  {"aranno_b_f80", 280.00, 2700.00, 930.00, 50.00, 2920.00, 720.00, 80},
  {"aranno_c_f60", 50.00, 2600.00, 900.00, 50.00, 2930.00, 720.00, 60},
  {"aranno_c_f80", 50.00, 2600.00, 900.00, 50.00, 2930.00, 720.00, 80}
}
}
local SETTLE_WARM, SETTLE = 10.0, 6.0
local report = {}
local function add(s) report[#report + 1] = s; log("I", "mngfoto916", s) end
local function flush() writeFile(OUT .. "report.txt", table.concat(report, "\n") .. "\n") end
local prev = nil
local KEYS = {"AudioMasterVol", "fpsLimitBackgroundEnabled", "fpsLimitBackground"}
local function testSettings(on)
  if on and not prev then
    prev = {}
    for _, k in ipairs(KEYS) do prev[k] = settings.getValue(k) end
    settings.setValue("AudioMasterVol", 0)
    settings.setValue("fpsLimitBackgroundEnabled", true)   -- not an FPS test: 30 fps
    settings.setValue("fpsLimitBackground", 30)
  elseif not on and prev then
    for _, k in ipairs(KEYS) do if prev[k] ~= nil then settings.setValue(k, prev[k]) end end
    prev = nil
  end
end
local baseFov = nil
local function setFov(f) pcall(function() core_camera.setFOV(0, f) end) end
local function camAt(v)
  commands.setFreeCamera()
  local d = vec3(v[5] - v[2], v[6] - v[3], v[7] - v[4]):normalized()
  local q = quatFromDir(d, vec3(0, 0, 1))
  core_camera.setPosRot(0, v[2], v[3], v[4], q.x, q.y, q.z, q.w)
  setFov(v[8])
end
local function shot(name)
  require("screenshot").createScreenshotTracked({filename = OUT .. name, writeJPG = true, superSampling = 2})
end
local function census()
  local n, names = 0, {}
  for _, o in ipairs(scenetree.findClassObjects("TSStatic") or {}) do
    local obj = scenetree.findObject(o)
    local sn = obj and obj.shapeName or ""
    if tostring(sn):find("distributori_magliaso") then n = n + 1; names[#names + 1] = tostring(sn) end
  end
  add("distributori TSStatic: " .. n .. " " .. table.concat(names, ", "))
end
local queue, started, waitT, step, worldReady, sinceReady = nil, false, 0, 0, false, 0
local function build()
  queue = {{kind = "setup"}}
  for _, v in ipairs(VIEWS) do queue[#queue + 1] = {kind = "warm", v = v} end
  for _, v in ipairs(VIEWS) do queue[#queue + 1] = {kind = "shot", v = v} end
  queue[#queue + 1] = {kind = "done"}
end
local function onUpdate(dtReal)
  local dt = dtReal or 0
  if not started then
    if worldReady then sinceReady = sinceReady + dt; if sinceReady > 25 then
      started = true
      if not FS:directoryExists(OUT) then FS:directoryCreate(OUT, true) end
      report = {"MagliasinaNG foto 9:16 " .. os.date("%Y-%m-%d %H:%M:%S") .. "  game " .. tostring(beamng_versiond or "?")}
      add("level: " .. tostring(getMissionFilename and getMissionFilename() or "?"))
      pcall(census); flush(); build()
    end end
    return
  end
  if not queue then return end
  local job = queue[1]
  if not job then queue = nil return end
  if job.kind == "setup" then
    testSettings(true)
    pcall(function() guihooks.trigger('ChangeState', {state = 'play'}) end)
    if not ui_visibility then extensions.load("ui_visibility") end
    if ui_visibility then ui_visibility.set(false) end
    pcall(function() baseFov = core_camera.getFovDeg() end)
    pcall(function() core_environment.setTimeOfDay({time = 0.08, play = false}) end)   -- early afternoon sun
    pcall(function() local v = be:getPlayerVehicle(0); if v then v:setActive(0) end end)   -- no car in the shots
    table.remove(queue, 1); step, waitT = -1, 5; return
  end
  if step == -1 then waitT = waitT - dt; if waitT <= 0 then step = 0 end; return end
  if job.kind == "done" then
    if baseFov then setFov(baseFov) end
    testSettings(false)
    if ui_visibility then ui_visibility.set(true) end
    add("done"); flush()
    writeFile(OUT .. "done.txt", os.date("%Y-%m-%d %H:%M:%S"))
    queue = nil; return
  end
  if step == 0 then camAt(job.v); if job.kind == "shot" then pcall(function() add(job.v[1] .. " fov now " .. tostring(core_camera.getFovDeg())) end) end; step, waitT = 1, (job.kind == "warm") and SETTLE_WARM or SETTLE; return end
  waitT = waitT - dt
  if job.kind == "warm" then
    if waitT <= 0 then table.remove(queue, 1); step = 0 end
  elseif step == 1 and waitT <= 0 then shot(job.v[1]); step, waitT = 2, 3
  elseif step == 2 and waitT <= 0 then add("shot " .. job.v[1]); flush(); table.remove(queue, 1); step = 0 end
end
M.onUpdate = onUpdate
M.onWorldReadyState = function(state)
  if state == 2 and not worldReady then
    worldReady = true
    if not FS:directoryExists(OUT) then FS:directoryCreate(OUT, true) end
    writeFile(OUT .. "loaded.txt", os.date("%Y-%m-%d %H:%M:%S"))
  end
end
M.onExtensionUnloaded = function() testSettings(false) end
return M
