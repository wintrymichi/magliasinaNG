-- The edits made in Godot, seen in BeamNG: the same pictures and measures without and with the files of
-- `shared/sync.py to-beamng`. Test file, in no mod: kit.ps1 installs it as <user>/lua/ge/extensions/mngsync.lua.
--
-- Start:  Bin64\BeamNG.drive.x64.exe -level ticino/main.level.json -onLevelLoad_ext mngsync
-- Reads   <user>/mngsync/plan.json (make_kit.py), <user>/mngsync/run.json {label}
-- Writes  <user>/mngsync/out/<label>/<shot>.jpg, ground.csv, grid.csv, log.txt, done.txt; then the game quits.
-- Audio 0 and 30 fps; the settings are put back at the end (kit.ps1 also puts the files back).
local M = {}
local ROOT = 'mngsync/'
local plan, run, out
local lines, started, saved = {}, false, nil

local function say(s)
  lines[#lines + 1] = os.date('%H:%M:%S ') .. s
  log('I', 'mngsync', s)
  pcall(writeFile, out .. 'log.txt', table.concat(lines, '\n') .. '\n')
end

local KEYS = { 'AudioMasterVol', 'fpsLimitEnabled', 'fpsLimit', 'fpsLimitBackgroundEnabled', 'fpsLimitBackground', 'PostFXMotionBlurEnabled' }
local function quiet(on)
  if on and not saved then
    saved = {}
    for _, k in ipairs(KEYS) do saved[k] = settings.getValue(k) end
    settings.setValue('AudioMasterVol', 0)
    settings.setValue('fpsLimitEnabled', true)
    settings.setValue('fpsLimit', 30)
    settings.setValue('fpsLimitBackgroundEnabled', true)
    settings.setValue('fpsLimitBackground', 30)
    settings.setValue('PostFXMotionBlurEnabled', false)
  elseif not on and saved then
    for _, k in ipairs(KEYS) do if saved[k] ~= nil then settings.setValue(k, saved[k]) end end
    saved = nil
  end
end

local function setTime(t)
  pcall(function()
    local tod = core_environment.getTimeOfDay()
    tod.time, tod.play = t, false
    core_environment.setTimeOfDay(tod)
  end)
end

local function hud(on)
  if not rawget(_G, 'ui_visibility') then pcall(extensions.load, 'ui_visibility') end
  if ui_visibility then pcall(ui_visibility.set, on) end
end

local function queued()
  local ok, s = pcall(function() return ticino_stream.status() end)
  if not ok or type(s) ~= 'table' then return nil end
  local f, o = s.forest or {}, s.objects or {}
  return (f.queued or 0) + (tonumber(o.queued) or 0) + (s.job and 1 or 0), s
end

local function ready(job, most, label)
  local t, calm = 0, 0
  while t < most do
    calm = queued() == 0 and calm + 1 or 0
    if calm >= 6 then return end
    job.sleep(0.5)
    t = t + 0.5
  end
  say(label .. ': the streamer still has ' .. tostring(queued()) .. ' to do after ' .. most .. ' s')
end

local function measure(job)
  local v = getPlayerVehicle(0)
  if v then
    local p = v:getPosition()
    say(string.format('car: stands at %.2f %.2f %.2f, terrain under it %.3f, damage %s', p.x, p.y, p.z,
      core_terrain.getTerrainHeight(vec3(p.x, p.y, 0)) or -1, tostring((map and map.objects[v:getID()] or {}).damage)))
  end
  local rows, worst = { 'x,y,published,edited,game,collision' }, { 0, 0 }
  for _, g in ipairs(plan.ground) do
    local h = core_terrain.getTerrainHeight(vec3(g[1], g[2], 0)) or -1
    local d = castRayStatic(vec3(g[1], g[2], h + 3), vec3(0, 0, -1), 10)
    worst[1] = math.max(worst[1], math.abs(h - g[3]))
    worst[2] = math.max(worst[2], math.abs(h - g[4]))
    rows[#rows + 1] = string.format('%.2f,%.2f,%.3f,%.3f,%.3f,%.3f', g[1], g[2], g[3], g[4], h, d < 10 and h + 3 - d or -1)
  end
  writeFile(out .. 'ground.csv', table.concat(rows, '\n') .. '\n')
  say(string.format('ground: %d points, farthest from the published height %.3f m, from the edited one %.3f m', #plan.ground, worst[1], worst[2]))
  local g, high = plan.grid, -1
  rows = { 'x,y,collision,terrain' }
  for y = g.y[1], g.y[2] do
    for x = g.x[1], g.x[2] do
      local d = castRayStatic(vec3(x, y, g.top), vec3(0, 0, -1), 60)
      local z, t = d < 60 and g.top - d or -1, core_terrain.getTerrainHeight(vec3(x, y, 0)) or -1
      high = math.max(high, z - t)
      rows[#rows + 1] = string.format('%d,%d,%.2f,%.2f', x, y, z, t)
    end
  end
  writeFile(out .. 'grid.csv', table.concat(rows, '\n') .. '\n')
  say(string.format('grid round the house: the highest thing one can hit stands %.2f m over the ground', high))
  local n, all = 0, 0
  for _, name in pairs(scenetree.findClassObjects('TSStatic') or {}) do
    all = all + 1
    local o = scenetree.findObject(name)
    if o and tostring(o:getField('shapeName', '')):find(plan.shape, 1, true) then
      n = n + 1
      local p = o:getPosition()
      say(string.format('the new house is in the scene at %.2f %.2f %.2f', p.x, p.y, p.z))
    end
  end
  say(all .. ' objects in the scene, new houses: ' .. n)
  local _, s = queued()
  say('streamer: ' .. (s and dumps({ forest = s.forest, objects = s.objects }) or 'no status'):gsub('%s+', ' '))
end

local function photos(job)
  local v = getPlayerVehicle(0)
  if v then pcall(function() v:setMeshAlpha(0, '', false) end) end
  commands.setFreeCamera()
  hud(false)
  for i, s in ipairs(plan.shots) do
    setTime(s.time or 0.1)
    local e, a = vec3(s.eye[1], s.eye[2], s.eye[3]), vec3(s.at[1], s.at[2], s.at[3])
    local q = quatFromDir((a - e):normalized(), vec3(0, 0, 1))
    core_camera.setPosRot(0, e.x, e.y, e.z, q.x, q.y, q.z, q.w)
    pcall(function() core_camera.setFOV(0, s.fov) end)
    job.sleep(i == 1 and 45 or 15)
    ready(job, 60, s.name)
    createScreenshot2({ filename = out .. s.name, writeJPG = true, superSampling = 1 })
    job.sleep(2)
    say('picture ' .. s.name)
  end
  hud(true)
end

local function start()
  if started then return end
  started = true
  plan, run = jsonReadFile('/' .. ROOT .. 'plan.json'), jsonReadFile('/' .. ROOT .. 'run.json') or {}
  out = ROOT .. 'out/' .. (run.label or 'x') .. '/'
  if not FS:directoryExists(out) then FS:directoryCreate(out, true) end
  say('start, game ' .. tostring(beamng_versiond or '?') .. ', ' .. tostring(run.label))
  core_jobsystem.create(function(job)
    local function part(name, f)
      local ok, err = pcall(f, job)
      if not ok then say(name .. ' FAILED: ' .. tostring(err)) end
    end
    quiet(true)
    job.sleep(20)
    pcall(function() guihooks.trigger('ChangeState', { state = 'play' }) end)
    part('car', function()
      local v = getPlayerVehicle(0)
      if not v then say('no car in the level') return end
      local q = quatFromDir(vec3(0, -1, 0), vec3(0, 0, 1))
      v:setPositionRotation(plan.car[1], plan.car[2], plan.car[3], q.x, q.y, q.z, q.w)
    end)
    job.sleep(45)
    ready(job, 120, 'start')
    part('measure', measure)
    part('photos', photos)
    quiet(false)
    say('end')
    writeFile(out .. 'done.txt', 'done\n')
    job.sleep(3)
    shutdown(0)
  end)
end

M.onClientPostStartMission = function() start() end
M.onWorldReadyState = function(state) if state == 2 then start() end end
return M
