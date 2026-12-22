-- MagliasinaNG test 2026-12-17: McDonald's, Denner, Coop Pronto at Magliaso (finish step pura_cantonale), base opt_B.
-- Start: Bin64\BeamNG.drive.x64.exe -level magliaso_pura/main.level.json -onLevelLoad_ext mngpura
-- Writes screenshots/mngpura/*.jpg, report.txt, loaded.txt and done.txt. Same poses as the cloud renders.
local M = {}
local OUT = "screenshots/mngpura/"
local VIEWS = {  -- name, camera x, y, z, target x, y, z, fov
  {"h_k4s", 22.50, -656.00, 388.00, 31.00, -648.00, 390.50, 60},
  {"h_k4n", 22.50, -640.00, 388.80, 32.00, -635.00, 391.00, 60},
  {"h_49_0_m8", 26.70, -659.29, 388.25, 23.83, -689.16, 390.35, 60},
  {"h_48_0_m8", 27.07, -670.91, 387.86, 27.77, -700.90, 389.96, 60},
  {"h_47_0_m8", 27.70, -647.99, 388.90, 21.33, -677.31, 390.99, 60},
  {"h_45_0_m8", 29.68, -635.44, 389.50, 22.61, -664.60, 391.59, 60},
  {"h_e1", 29.00, -675.00, 386.60, 41.00, -690.00, 387.50, 60},
  {"h_e2", 38.00, -703.00, 385.40, 63.00, -716.00, 387.50, 60},
  {"h_e3", 44.00, -716.00, 384.30, 59.00, -730.00, 385.00, 60},
  {"h_e4", 45.00, -712.00, 384.60, 35.00, -723.00, 385.50, 60},
  {"h_e5", 47.00, -738.00, 383.40, 40.00, -725.00, 385.00, 60},
  {"h_m1", 81.00, -806.00, 379.30, 70.00, -792.00, 382.00, 55},
  {"h_m2", 79.00, -792.00, 379.00, 70.50, -794.50, 382.00, 60},
  {"h_m3", 79.50, -784.00, 379.20, 71.00, -786.00, 381.50, 60},
  {"h_g1", 70.50, -760.00, 380.60, 66.00, -774.00, 381.00, 60},
  {"h_g2", 73.50, -777.00, 379.30, 66.00, -773.00, 381.00, 60},
  {"h_29_0_0", 47.96, -729.67, 383.60, 59.68, -757.29, 385.70, 60},
  {"h_29_2_4", 49.96, -725.67, 383.71, 61.68, -753.29, 385.80, 60},
  {"h_29_m1_m3", 46.96, -732.67, 383.50, 58.68, -760.29, 385.60, 60},
  {"h_w2", 48.00, -717.00, 390.00, 62.40, -717.00, 388.00, 60}
}
local SETTLE_WARM, SETTLE = 10.0, 6.0
local report = {}
local function add(s) report[#report + 1] = s; log("I", "mngpura", s) end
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
  require("screenshot").createScreenshotTracked({filename = OUT .. name, writeJPG = true, superSampling = 1})
end
local function census()
  local n, names = 0, {}
  for _, o in ipairs(scenetree.findClassObjects("TSStatic") or {}) do
    local obj = scenetree.findObject(o)
    local sn = obj and obj.shapeName or ""
    if tostring(sn):find("pura_cantonale") then n = n + 1; names[#names + 1] = tostring(sn) end
  end
  add("pura TSStatic: " .. n .. " " .. table.concat(names, ", "))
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
      report = {"MagliasinaNG pura test " .. os.date("%Y-%m-%d %H:%M:%S") .. "  game " .. tostring(beamng_versiond or "?")}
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
  if step == 0 then camAt(job.v); step, waitT = 1, (job.kind == "warm") and SETTLE_WARM or SETTLE; return end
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
