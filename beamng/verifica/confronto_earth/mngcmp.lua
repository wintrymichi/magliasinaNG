-- MagliasinaNG vs BeamNG.Earth: the same shots in both maps (2026-12-22, comparison pictures and video for Reddit).
-- Temporary test file: installed by kit.ps1 as <user>/lua/ge/extensions/mngcmp.lua and removed by it at the end.
--
-- Start:  ours:  Bin64\BeamNG.drive.x64.exe -level magliaso_pura/main.level.json -onLevelLoad_ext mngcmp
--         Earth: the BeamNG.Earth app with BNGE_GAME_ARGS="-level beamng_earth/main.level.json -onLevelLoad_ext mngcmp"
-- Reads   <user>/mngcmp/plan.json (make_plan.py) and <user>/mngcmp/run.json {only = [names], frames = true}
-- Writes  <user>/mngcmp/out/<map>/<shot>/still.png and f0000.jpg ... (the frames of the video), log.txt, done.txt
--         (<map> = earth or malcantone, from the level that is loaded).
--
-- Both maps get the same treatment: the same camera points (lat/lon for Earth, the level's x, y for ours), the ground
-- under each point measured with the same function (castRay on what is drawn, a hit counted only where the surface is
-- flat around it), the same date and clock for the sun, no clouds, the player's car hidden, no HUD, the game's own
-- graphics settings untouched. Audio 0 and 30 fps for the test (michi's rules), restored at the end.
-- The frames are taken one by one (camera set, a few frames to settle, screenshot), so the video is smooth whatever
-- the frame rate, and the maps get time to stream what each frame shows.
--
-- The BeamNG.Earth parts (ground ray with the flat test, teleport, readiness, sky and weather to manual) follow
-- BeamNG.Earth's own tools/benchmark.lua and tools/benchmark.py (MIT, (c) TecnaGamer and contributors).
local M = {}

local ROOT = 'mngcmp/'
local SETTLE_TELEPORT = 20.0   -- s after the place reports ready, before the still (textures, LOD, grass)
local SETTLE_VIEW = 12.0       -- s after the camera went to the shot's first frame
local READY_TIMEOUT = 360.0
local FRAME_WAIT = 0.12        -- s between setting the camera and the screenshot (TAA, LOD)
local RAY_UP, RAY_LEN = 6000, 15000
local FLAT_M, FLAT_DZ = 1.5, 0.6

local plan, run, map, out
local measure, setCam, readJson
local logLines = {}
local started = false

local function log2(s)
  logLines[#logLines + 1] = os.date('%H:%M:%S ') .. s
  log('I', 'mngcmp', s)
  pcall(writeFile, out .. 'log.txt', table.concat(logLines, '\n') .. '\n')
end

local function ext(name) return rawget(_G, name) end

local function firstOfClass(class)
  local names = scenetree.findClassObjects(class)
  return names and names[1] and scenetree.findObject(names[1]) or nil
end

local function allOfClass(class)
  local res = {}
  for _, n in ipairs(scenetree.findClassObjects(class) or {}) do
    local o = scenetree.findObject(n)
    if o then res[#res + 1] = o end
  end
  return res
end

------------------------------------------------------------------------------------------
-- BeamNG.Earth state (nil on our map)

local function coreState()
  local core = ext('beamngEarth_core')
  if not core or not core._state then return nil end
  local ok, st = pcall(core._state)
  return ok and st or nil
end

local function farStats()
  local ok, ff = pcall(require, 'beamngEarth/farfield')
  if not (ok and type(ff) == 'table' and ff.stats) then return nil end
  local ok2, s = pcall(ff.stats)
  return ok2 and s or nil
end

local function roadStatus()
  local roads = package.loaded['beamngEarth/roads']
  if not (roads and roads.status) then return nil end
  local ok, s = pcall(roads.status)
  return ok and s or nil
end

-- why BeamNG.Earth's place is not loaded yet ('' = ready); before = the anchor id before a teleport (nil: no teleport)
local function earthNotReady(before)
  local st = coreState()
  if not st then return 'beamngEarth_core not running' end
  if st.pending then return 'anchor request pending' end
  if before ~= nil and (st.anchorId == nil or st.anchorId == before) then return 'teleport not committed' end
  local far = farStats() or {}
  if not far.done then return 'far field not done' end
  if (far.queued or 0) > 0 then return 'far tiles queued ' .. tostring(far.queued) end
  if (far.groups or 0) > 0 then return 'swap groups ' .. tostring(far.groups) end
  if (far.transitions or 0) > 0 then return 'transitions ' .. tostring(far.transitions) end
  if far.nearVisual == 'mesh' and not (far.underLevel ~= nil and far.underLevel == far.exactLevel and not far.underOld) then
    return 'near ground not exact'
  end
  local r = roadStatus()
  if r and r.enabled then
    if r.tiles == 0 then return 'no road tiles yet' end
    if (r.walksQueued or 0) > 0 then return 'road meshes to make ' .. tostring(r.walksQueued) end
    if (r.queued or 0) > 0 or (r.deleting or 0) > 0 then return 'roads queued' end
    if r.quietS ~= nil and r.quietS < 6.0 then return 'roads settling' end
  end
  return ''
end

-- our v3.5 light map streams the near objects (magliaso_stream); older versions have no streamer: always ready
local function oursNotReady()
  local s = ext('magliaso_stream')
  if not (s and s.status) then return '' end
  local ok, st = pcall(s.status)
  if not ok or type(st) ~= 'table' or not st.on then return '' end
  if (st.toMake or 0) > 0 or (st.toDelete or 0) > 0 or (st.missing or 0) > 0 then
    return string.format('stream toMake=%s toDelete=%s missing=%s', tostring(st.toMake), tostring(st.toDelete),
      tostring(st.missing))
  end
  return ''
end

local function notReady(before)
  if map == 'earth' then return earthNotReady(before) end
  return oursNotReady()
end

local function waitReady(job, before, timeout, label)
  local t, okPolls, last = 0, 0, nil
  while t < timeout do
    local why = notReady(before)
    if why == '' then
      okPolls = okPolls + 1
      if okPolls >= 2 then log2(string.format('%s: ready after %.0f s', label, t)) return true end
    else
      okPolls = 0
      if why ~= last then log2(string.format('%s: %.0f s %s', label, t, why)) last = why end
    end
    job.sleep(1.0)
    t = t + 1.0
  end
  log2(string.format('%s: NOT ready after %.0f s (%s), going on', label, timeout, tostring(last)))
  return false
end

------------------------------------------------------------------------------------------
-- positions

local function toGame(p)       -- p = {lat, lon, x, y, agl}
  if map == 'earth' then
    local st = coreState()
    local x, y = st.anchor:geodeticToEnu(p[1], p[2], 0)
    return x, y
  end
  return p[3], p[4]
end

local function zRef(x, y)
  if map == 'earth' then
    local st = coreState()
    return st and st.player and st.player.z or 0
  end
  local h = core_terrain and core_terrain.getTerrainHeight and core_terrain.getTerrainHeight(vec3(x, y, 0))
  return h or 300
end

local function flatAt(x, y, z)
  for _, o in ipairs({ { FLAT_M, 0 }, { -FLAT_M, 0 }, { 0, FLAT_M }, { 0, -FLAT_M } }) do
    local ok, h = pcall(castRay, vec3(x + o[1], y + o[2], z + 1.0), vec3(x + o[1], y + o[2], z - 1.5), true, true)
    if not (ok and type(h) == 'table' and h.pt and h.pt.z and math.abs(h.pt.z - z) < FLAT_DZ) then return false end
  end
  return true
end

-- the highest flat surface under (x, y): road, bridge deck, ground; tree crowns and truss beams are skipped
local function groundAt(x, y)
  local zr = zRef(x, y)
  local top = zr + RAY_UP
  for _ = 1, 24 do
    local okR, hit = pcall(castRay, vec3(x, y, top), vec3(x, y, zr - RAY_LEN), true, true)
    if not (okR and type(hit) == 'table' and hit.pt and hit.pt.z) then break end
    if flatAt(x, y, hit.pt.z) then return hit.pt.z end
    top = hit.pt.z - 0.3
  end
  local ok, d = pcall(castRayStatic, vec3(x, y, top), vec3(0, 0, -1), RAY_LEN)
  if ok and d and d < RAY_LEN then return top - d end
  return zr
end

-- every frame's camera and target in game coordinates (heights measured now, the drive's smoothed)
local function placeShot(shot)
  local n = shot.frames
  local cams, looks = {}, {}
  if shot.rel == 'target' then
    local lx, ly = toGame(shot.look[1])
    local gz = groundAt(lx, ly)
    for f = 1, n do
      local cx, cy = toGame(shot.cam[f])
      local tx, ty = toGame(shot.look[f])
      cams[f] = vec3(cx, cy, gz + shot.cam[f][5])
      looks[f] = vec3(tx, ty, gz + shot.look[f][5])
    end
    return cams, looks
  end
  local gc, gl = {}, {}
  for f = 1, n do
    local cx, cy = toGame(shot.cam[f])
    local tx, ty = toGame(shot.look[f])
    cams[f], looks[f] = { cx, cy }, { tx, ty }
    gc[f], gl[f] = groundAt(cx, cy), groundAt(tx, ty)
  end
  local w = shot.smooth or 1
  local function avg(a, f)
    local s, c = 0, 0
    for k = math.max(1, f - w), math.min(n, f + w) do s, c = s + a[k], c + 1 end
    return s / c
  end
  local C, L = {}, {}
  for f = 1, n do
    C[f] = vec3(cams[f][1], cams[f][2], avg(gc, f) + shot.cam[f][5])
    L[f] = vec3(looks[f][1], looks[f][2], avg(gl, f) + shot.look[f][5])
  end
  return C, L
end

------------------------------------------------------------------------------------------
-- the game: settings, sky, camera, car, screenshots

local saved = nil
local KEYS = { 'AudioMasterVol', 'fpsLimitEnabled', 'fpsLimit', 'fpsLimitBackgroundEnabled', 'fpsLimitBackground' }
local function testSettings(on)
  if on and not saved then
    saved = {}
    for _, k in ipairs(KEYS) do saved[k] = settings.getValue(k) end
    settings.setValue('AudioMasterVol', 0)            -- michi: audio off in every test
    settings.setValue('fpsLimitEnabled', true)        -- not an FPS test: 30 fps
    settings.setValue('fpsLimit', 30)
    settings.setValue('fpsLimitBackgroundEnabled', true)
    settings.setValue('fpsLimitBackground', 30)
    log2('settings for the test: audio 0, 30 fps')
  elseif not on and saved then
    for _, k in ipairs(KEYS) do if saved[k] ~= nil then settings.setValue(k, saved[k]) end end
    saved = nil
    log2('settings restored')
  end
end

local blurSaved = nil
local function motionBlur(off)
  local fx = scenetree.PostFxMotionBlur
  if not fx then return end
  if off and blurSaved == nil then blurSaved = tonumber(fx.strength) or 0; fx.strength = 0
  elseif not off and blurSaved ~= nil then fx.strength = blurSaved; blurSaved = nil end
end

local function setSky()
  local sky = plan.sky
  if map == 'earth' then
    local s = ext('beamngEarth_sky'); if s and s.setMode then pcall(s.setMode, 'manual') end
    local w = ext('beamngEarth_weather'); if w and w.setMode then pcall(w.setMode, 'manual') end
  elseif core_celestial and core_celestial.setLocation then
    pcall(core_celestial.setLocation, 45.985, 8.875)          -- the middle of the Malcantone map
  end
  local tod = firstOfClass('TimeOfDay')
  if tod then
    for _, k in ipairs({ 'year', 'month', 'day', 'utcOffset', 'time' }) do
      if sky[k] ~= nil then pcall(function() tod[k] = sky[k] end) end
    end
    pcall(function() tod.play = false end)
    if tod.postApply then tod:postApply() end
  end
  for _, cl in ipairs(allOfClass('CloudLayer')) do
    pcall(function() cl.coverage = 0; cl.cirrusCoverage = 0 end)
    if cl.postApply then cl:postApply() end
  end
  if map == 'earth' then        -- BeamNG.Earth's own clear-sky fog for 60 km visibility (benchmark.lua setWeather)
    local li = firstOfClass('LevelInfo') or scenetree.theLevelInfo
    local w = ext('beamngEarth_weather')
    local st = coreState()
    if li then
      local gz = st and st.player and st.player.z or 0
      local sigma = (w and w.fogSigma) and w.fogSigma(60000) or 3.912 / 60000
      local d = (w and w.fogDensityFor) and w.fogDensityFor(sigma, gz, 1000) or math.min(sigma * math.exp(gz / 1000), 0.05)
      li.fogDensity = d
      li.fogAtmosphereHeight = 1000
      if li.postApply then li:postApply() end
    end
  end
  pcall(function()
    local t = core_environment and core_environment.getTimeOfDay and core_environment.getTimeOfDay()
    if t then log2('timeOfDay: ' .. dumps(t):gsub('%s+', ' ')) end
    local sky = scenetree.findObject('sunsky') or firstOfClass('ScatterSky')
    if sky then log2('sky: sunAzimuth ' .. tostring(sky:getField('sunAzimuth', '')) .. ' sunElevation ' ..
      tostring(sky:getField('sunElevation', '')) .. ' azimuth ' .. tostring(sky:getField('azimuth', '')) .. ' elevation ' ..
      tostring(sky:getField('elevation', ''))) end
  end)
  if tod then
    local okE, el = pcall(function() return tod.elevation end)
    local okA, az = pcall(function() return tod.azimuth end)
    local okL, la = pcall(function() return tod.latitude end)
    log2(string.format('sky: tod time %s date %s-%s-%s utc+%s lat %s sun elevation %s azimuth %s', tostring(tod.time),
      tostring(tod.year), tostring(tod.month), tostring(tod.day), tostring(tod.utcOffset), tostring(okL and la),
      tostring(okE and el), tostring(okA and az)))
  end
end

local hiddenVeh = nil
local function hideCar()
  local v = getPlayerVehicle(0)
  if not v then return end
  local ok, id = pcall(function() return v:getID() end)
  if ok and pcall(function() v:setMeshAlpha(0, '', false) end) then hiddenVeh = id end
  pcall(function() v:queueLuaCommand("input.event('throttle', 0, 2) input.event('parkingbrake', 1, 2)") end)
end
local function showCar()
  local v = hiddenVeh and getObjectByID and getObjectByID(hiddenVeh)
  if v then pcall(function() v:setMeshAlpha(1, '', false) end) end
  hiddenVeh = nil
end

setCam = function(c, l, fov)
  local q = quatFromDir((l - c):normalized(), vec3(0, 0, 1))
  core_camera.setPosRot(0, c.x, c.y, c.z, q.x, q.y, q.z, q.w)
  if fov then pcall(function() core_camera.setFOV(0, fov) end) end
end

local function hud(on)
  if not ext('ui_visibility') then pcall(extensions.load, 'ui_visibility') end
  if ui_visibility then pcall(ui_visibility.set, on) end
  local es = ext('beamngEarth_settings')
  if es and es.set then
    for _, k in ipairs({ 'statusBar', 'creditsVisible', 'hudVisible' }) do pcall(es.set, k, on and k ~= 'hudVisible') end
  end
end

local function shotFile(name, png)
  pcall(createScreenshot2, { filename = name, writeJPG = not png, superSampling = 1 })
end

------------------------------------------------------------------------------------------
-- real-time pass for the numbers (michi: FPS, RAM and VRAM in the video): the same camera path at its real speed,
-- no capture, no fps cap; the first pass warms up, the second is measured. kit.ps1 samples RAM / VRAM every second
-- and reads phase.txt to know which shot is being measured.

local function phase(s) pcall(writeFile, out .. 'phase.txt', s) end

-- the pass runs in onUpdate (one call per drawn frame, dtReal = that frame's time); job.yield / sleep(0) resumed the job
-- many times per frame (the first scouting run counted 572,687 "frames" in 8 s)
local live = nil      -- { cams, looks, fov, dur, t, times }

local function camAtTime(cams, looks, t, fov)
  local n = #cams
  local p = math.min(t * plan.fps, n - 1.0001)
  local i = math.floor(p)
  local f = p - i
  local c = cams[i + 1] + (cams[i + 2] - cams[i + 1]) * f
  local l = looks[i + 1] + (looks[i + 2] - looks[i + 1]) * f
  setCam(c, l, fov)
end

-- frame times from the wall clock (hptimer), not dtReal: the engine smooths dtReal, and BeamNG.Earth's launcher patches
-- that filter in the running game (dtsmooth), so dtReal is not the same measure in the two maps (Earth's first run gave
-- 100.0 fps flat on 5 shots). dtReal is kept in fps.json as dtAvgFps for reference.
local wall = hptimer and hptimer() or nil

local function liveUpdate(dtReal)
  if not live or live.finished then return end
  local ms = wall and wall:stopAndReset() or dtReal * 1000
  if live.started then
    live.times[#live.times + 1] = ms
    live.dts[#live.dts + 1] = dtReal * 1000
  end
  live.started = true
  live.t = live.t + ms / 1000
  if live.t >= live.dur then live.finished = true return end
  camAtTime(live.cams, live.looks, live.t, live.fov)
end

measure = function(job, shot, cams, looks, dir)
  local dur = shot.frames / plan.fps
  settings.setValue('fpsLimitEnabled', false)
  settings.setValue('fpsLimitBackgroundEnabled', false)
  job.sleep(1.0)
  local res = {}
  for pass = 1, 2 do
    phase((pass == 2 and 'measure ' or 'warm ') .. shot.name)
    live = { cams = cams, looks = looks, fov = shot.fov, dur = dur, t = 0, times = {}, dts = {} }
    local waited = 0
    while not live.finished and waited < dur + 30 do job.sleep(0.25); waited = waited + 0.25 end
    local times, dts = live.times, live.dts
    live = nil
    if pass == 2 and #times > 0 then
      table.sort(times)
      local sum = 0
      for _, v in ipairs(times) do sum = sum + v end
      local n = #times
      local p99 = times[math.max(1, math.floor(n * 0.99))]
      res = { frames = n, seconds = sum / 1000, avgFps = n / math.max(sum / 1000, 0.001),
              low1Fps = 1000 / math.max(p99, 0.001), maxMs = times[n], medianMs = times[math.max(1, math.floor(n / 2))],
              clock = wall and 'hptimer' or 'dtReal' }
      local dsum = 0
      for _, v in ipairs(dts) do dsum = dsum + v end
      res.dtAvgFps = #dts / math.max(dsum / 1000, 0.001)
      local slow = 0
      for _, v in ipairs(times) do if v > 50 then slow = slow + 1 end end
      res.over50ms = slow
    end
  end
  phase('idle')
  settings.setValue('fpsLimitEnabled', true)
  settings.setValue('fpsLimitBackgroundEnabled', true)
  jsonWriteFile(dir .. 'fps.json', res, true)
  log2(string.format('fps %s: avg %.1f, 1%% low %.1f, median %.1f ms, max %.1f ms, >50 ms %d (%d frames, %s; dtReal avg %.1f)',
    shot.name, res.avgFps or 0, res.low1Fps or 0, res.medianMs or 0, res.maxMs or 0, res.over50ms or 0, res.frames or 0,
    res.clock or '?', res.dtAvgFps or 0))
  setCam(cams[1], looks[1], shot.fov)
  job.sleep(2.0)
end

------------------------------------------------------------------------------------------
-- the run

local function runShot(job, shot)
  local dir = out .. shot.name .. '/'
  if not FS:directoryExists(dir) then FS:directoryCreate(dir, true) end
  log2('== ' .. shot.name .. ' (' .. shot.kind .. ', ' .. shot.frames .. ' frames)')
  if map == 'earth' then
    local core = ext('beamngEarth_core')
    local st = coreState()
    local before = st and st.anchorId
    local ok, r = pcall(core.teleport, shot.tele[1], shot.tele[2], nil, { record = false })
    log2('teleport ' .. shot.tele[1] .. ', ' .. shot.tele[2] .. ': ' .. tostring(ok and r))
    job.sleep(2.0)
    waitReady(job, before, READY_TIMEOUT, shot.name .. ' teleport')
  else
    waitReady(job, nil, 60, shot.name)
  end
  hideCar()
  commands.setFreeCamera()
  setSky()
  local cams, looks = placeShot(shot)
  setCam(cams[1], looks[1], shot.fov)
  job.sleep(SETTLE_VIEW)
  waitReady(job, nil, 120, shot.name .. ' view')
  job.sleep(SETTLE_TELEPORT)
  setSky()                         -- (Earth's sky may have been re-synced meanwhile)
  job.sleep(1.0)
  shotFile(dir .. 'still', true)
  job.sleep(1.5)
  log2(string.format('still %s cam %.1f %.1f %.1f', shot.name, cams[1].x, cams[1].y, cams[1].z))
  if run.measure ~= false then measure(job, shot, cams, looks, dir) end
  if run.frames == false then return end
  for f = 1, shot.frames do
    setCam(cams[f], looks[f], shot.fov)
    job.sleep(FRAME_WAIT)
    if f % 30 == 1 and f > 1 then        -- something new in view: let it load before the shot
      local t = 0
      while notReady(nil) ~= '' and t < 15 do job.sleep(0.5); t = t + 0.5 end
    end
    shotFile(string.format('%sf%04d', dir, f - 1), false)
    job.sleep(FRAME_WAIT)
  end
  log2('frames ' .. shot.name .. ' done')
end

-- a JSON file, also with the byte order mark Windows PowerShell 5.1 writes (jsonReadFile gave nil there: the run.json
-- of the first scouting run was ignored, 2026-12-22)
readJson = function(path)
  local s = readFile(path)
  if not s then return nil end
  if s:sub(1, 3) == '\239\187\191' then s = s:sub(4) end
  local ok, v = pcall(jsonDecode, s)
  return ok and v or nil
end

local function start()
  if started then return end
  started = true
  local mission = tostring(getMissionFilename and getMissionFilename() or '')
  map = mission:find('beamng_earth', 1, true) and 'earth' or 'malcantone'
  plan = readJson('/' .. ROOT .. 'plan.json')
  run = readJson('/' .. ROOT .. 'run.json') or {}
  out = ROOT .. 'out/' .. map .. '/'
  if not FS:directoryExists(out) then FS:directoryCreate(out, true) end
  log2('mngcmp start, level ' .. mission .. ', map ' .. map .. ', game ' .. tostring(beamng_versiond or '?'))
  if not plan then log2('no plan.json'); return end
  core_jobsystem.create(function(job)
    job.sleep(run.startDelay or 20.0)
    if run.presetLua and run.presetLua ~= '' then       -- the graphics preset of the shots (kit.ps1 -PresetLua)
      local f, e = load(run.presetLua)
      local ok, err = false, e
      if f then ok, err = pcall(f) end
      log2('preset: ' .. run.presetLua .. ' -> ' .. tostring(ok) .. ' ' .. tostring(err))
      job.sleep(5.0)
    end
    testSettings(true)
    pcall(function() guihooks.trigger('ChangeState', { state = 'play' }) end)
    motionBlur(true)
    hud(false)
    if map == 'earth' then
      local es = ext('beamngEarth_settings')
      if es and es.getAll then
        local ok, all = pcall(es.getAll)
        if ok and type(all) == 'table' then
          log2(string.format('Earth %s settings: quality %s groundSource %s groundPhoto %s trees %s buildingDistance %s',
            tostring(ext('beamngEarth_api') and beamngEarth_api.earthVersion and beamngEarth_api.earthVersion() or '?'),
            tostring(all.quality), tostring(all.groundSource), tostring(all.groundPhoto), tostring(all.trees),
            tostring(all.buildingDistance)))
        end
      end
      waitReady(job, nil, READY_TIMEOUT, 'level start')
    end
    for _, shot in ipairs(plan.shots) do
      local want = true
      if run.only and #run.only > 0 then
        want = false
        for _, n in ipairs(run.only) do if n == shot.name then want = true end end
      end
      if want then
        local ok, err = pcall(runShot, job, shot)
        if not ok then log2('shot ' .. shot.name .. ' FAILED: ' .. tostring(err)) end
      end
    end
    motionBlur(false)
    hud(true)
    showCar()
    testSettings(false)
    phase('done')
    log2('DONE')
    writeFile(out .. 'done.txt', 'done ' .. os.date('%Y-%m-%d %H:%M:%S'))
    job.sleep(3.0)
    if run.quit ~= false then shutdown(0) end
  end)
end

M.onUpdate = function(dtReal) liveUpdate(dtReal or 0) end
M.onClientPostStartMission = function() start() end
M.onWorldReadyState = function(state) if state == 2 then start() end end
return M
