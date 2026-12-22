-- MagliasinaNG test 2026-12-17: McDonald's, Denner, Coop Pronto at Magliaso (finish step negozi_magliaso), base opt_B.
-- Start: Bin64\BeamNG.drive.x64.exe -level magliaso_pura/main.level.json -onLevelLoad_ext mngnegozi
-- Writes screenshots/mngnegozi/*.jpg, report.txt, loaded.txt and done.txt. Same poses as the cloud renders.
local M = {}
local OUT = "screenshots/mngnegozi/"
local VIEWS = {  -- name, camera x, y, z, target x, y, z, fov
  {"f07", 1637.32, -757.66, 280.46, 1663.38, -727.31, 281.46, 48},
  {"f13", 1618.67, -784.32, 281.14, 1641.29, -751.33, 282.14, 48},
  {"f14", 1624.32, -776.15, 280.94, 1647.05, -743.24, 281.94, 48},
  {"f15", 1635.75, -759.93, 280.52, 1658.73, -727.19, 281.52, 48},
  {"f17", 1642.57, -730.71, 280.13, 1619.49, -763.39, 281.13, 48},
  {"f19", 1651.73, -717.7, 279.82, 1628.73, -750.43, 280.82, 48},
  {"f20", 1660.6, -705.0, 279.56, 1637.58, -737.72, 280.56, 48},
  {"f21", 1666.3, -696.93, 279.36, 1643.17, -729.56, 280.36, 48},
  {"f22", 1677.64, -680.99, 279.01, 1654.36, -713.52, 280.01, 48},
  {"air_w", 1560, -800, 330, 1640, -720, 285, 50},
  {"air_e", 1740, -640, 320, 1650, -715, 285, 50},
  {"xmcd", 1611.0, -723.0, 282.0, 1612.0, -747.0, 283.5, 55},
  {"xden", 1645.0, -705.0, 282.0, 1630.0, -726.0, 281.5, 55}
}
local SETTLE_WARM, SETTLE = 10.0, 6.0
local report = {}
local function add(s) report[#report + 1] = s; log("I", "mngnegozi", s) end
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
    if tostring(sn):find("negozi_magliaso") then n = n + 1; names[#names + 1] = tostring(sn) end
  end
  add("negozi TSStatic: " .. n .. " " .. table.concat(names, ", "))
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
      report = {"MagliasinaNG negozi test " .. os.date("%Y-%m-%d %H:%M:%S") .. "  game " .. tostring(beamng_versiond or "?")}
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
