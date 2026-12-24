-- MagliasinaNG v3.6, one ground instead of two: the same pictures, flight and drive on two versions of the level
-- (2026-12-24, michi: "provalo sul pc"). Test file, not in any mod: kit.ps1 installs it as
-- <user>/lua/ge/extensions/mngscarpate.lua and removes it at the end.
--
-- Start:  Bin64\BeamNG.drive.x64.exe -level magliaso_pura/main.level.json -onLevelLoad_ext mngscarpate
-- Reads   <user>/mngscarpate/plan.json (make_plan.py) and <user>/mngscarpate/run.json {label, photos, ground, bus, drive, flight,
--         short}
-- Writes  <user>/mngscarpate/out/<label>/<shot>.jpg, log.txt, ground.csv, drive.csv, <flight>_frames.csv, done.txt
--
-- michi's rules: audio 0, 30 fps except in the flights (they measure), every picture only after the textures had time to
-- load. The settings changed here are put back at the end; kit.ps1 also puts the settings files back.
local M = {}

local ROOT = 'mngscarpate/'
local plan, run, out
local lines, started, saved = {}, false, nil

local function say(s)
  lines[#lines + 1] = os.date('%H:%M:%S ') .. s
  log('I', 'mngscarpate', s)
  pcall(writeFile, out .. 'log.txt', table.concat(lines, '\n') .. '\n')
end

local function readJson(path)                     -- also with the mark Windows PowerShell writes at the start
  local s = readFile(path)
  if not s then return nil end
  if s:sub(1, 3) == '\239\187\191' then s = s:sub(4) end
  local ok, v = pcall(jsonDecode, s)
  return ok and v or nil
end

------------------------------------------------------------------------------------------ settings and sky
local KEYS = { 'AudioMasterVol', 'fpsLimitEnabled', 'fpsLimit', 'fpsLimitBackgroundEnabled', 'fpsLimitBackground' }

local function quiet(on)
  if on and not saved then
    saved = {}
    for _, k in ipairs(KEYS) do saved[k] = settings.getValue(k) end
    settings.setValue('AudioMasterVol', 0)
    settings.setValue('fpsLimitEnabled', true)
    settings.setValue('fpsLimit', 30)
    settings.setValue('fpsLimitBackgroundEnabled', true)
    settings.setValue('fpsLimitBackground', 30)
  elseif not on and saved then
    for _, k in ipairs(KEYS) do if saved[k] ~= nil then settings.setValue(k, saved[k]) end end
    saved = nil
  end
end

local function cap(on)
  settings.setValue('fpsLimitEnabled', on)
  settings.setValue('fpsLimitBackgroundEnabled', on)
end

local function sky()
  local names = scenetree.findClassObjects('TimeOfDay')
  local tod = names and names[1] and scenetree.findObject(names[1])
  if not tod then return end
  for _, k in ipairs({ 'year', 'month', 'day', 'utcOffset', 'time' }) do
    if plan.sky[k] ~= nil then pcall(function() tod[k] = plan.sky[k] end) end
  end
  pcall(function() tod.play = false end)
  if tod.postApply then tod:postApply() end
end

local function hud(on)
  if not rawget(_G, 'ui_visibility') then pcall(extensions.load, 'ui_visibility') end
  if ui_visibility then pcall(ui_visibility.set, on) end
end

local function carShown(on)
  local v = getPlayerVehicle(0)
  if v then pcall(function() v:setMeshAlpha(on and 1 or 0, '', false) end) end
end

------------------------------------------------------------------------------------------ the loader of the level
local function waiting()
  local s = rawget(_G, 'magliaso_stream')
  local ok, st = pcall(function() return s.status() end)
  if not ok or type(st) ~= 'table' or not st.on then return 0 end
  return (st.tilesToRead or 0) + (st.toMake or 0) + (st.toDelete or 0) + (st.missing or 0)
end

local function ready(job, most, label)
  local t, calm = 0, 0
  while t < most do
    calm = waiting() == 0 and calm + 1 or 0
    if calm >= 3 then return true end
    job.sleep(0.5)
    t = t + 0.5
  end
  say(label .. ': the loader still has ' .. waiting() .. ' to do after ' .. most .. ' s')
  return false
end

------------------------------------------------------------------------------------------ pictures
local function toward(yaw, pitch)
  local y, p = math.rad(yaw), math.rad(pitch)
  return vec3(math.sin(y) * math.cos(p), math.cos(y) * math.cos(p), math.sin(p))
end

local function setCam(e, d, fov)
  local q = quatFromDir(d, vec3(0, 0, 1))
  core_camera.setPosRot(0, e.x, e.y, e.z, q.x, q.y, q.z, q.w)
  if fov then pcall(function() core_camera.setFOV(0, fov) end) end
end

local function photos(job)
  carShown(false)
  commands.setFreeCamera()
  hud(false)
  sky()
  for _, s in ipairs(plan.shots) do
    setCam(vec3(s.eye[1], s.eye[2], s.eye[3]), toward(s.yaw, s.pitch), s.fov)
    job.sleep(3.0)
    ready(job, 90, s.name)
    job.sleep(plan.settle)                        -- the textures and the far levels
    sky()
    job.sleep(0.5)
    pcall(createScreenshot2, { filename = out .. s.name, writeJPG = true, superSampling = 1 })
    job.sleep(1.0)
    say('picture ' .. s.name)
  end
  hud(true)
  carShown(true)
end

-- the yellow bus of the mod (pasta_bus) from its four sides
local function bus(job, b)
  core_vehicles.replaceVehicle('citybus', { config = 'vehicles/citybus/mng_pastaauto.pc' })
  job.sleep(10.0)
  local v = getPlayerVehicle(0)
  if not v then say('bus: none') return end
  local d, r = toward(b.yaw, 0), toward(b.yaw + 90, 0)
  local q = quatFromDir(d * -1, vec3(0, 0, 1))    -- (a car looks along -y)
  v:setPositionRotation(b.at[1], b.at[2], b.at[3] + 0.6, q.x, q.y, q.z, q.w)
  carShown(true)
  commands.setFreeCamera()
  hud(false)
  sky()
  job.sleep(4.0)
  local c = vec3(b.at[1], b.at[2], b.at[3] + 1.5)
  pcall(function() c = vec3(v:getSpawnWorldOOBB():getCenter()) end)
  for _, s in ipairs({ { 'right', 0, 10.5 }, { 'left', 0, -10.5 }, { 'back', -13, 4 }, { 'front', 13, -5 } }) do
    local e = c + d * s[2] + r * s[3] + vec3(0, 0, 0.6)
    setCam(e, (c - e):normalized(), 55)
    job.sleep(2.0)
    ready(job, 60, 'bus ' .. s[1])
    job.sleep(8.0)
    pcall(createScreenshot2, { filename = out .. 'bus_' .. s[1], writeJPG = true, superSampling = 1 })
    job.sleep(1.0)
  end
  hud(true)
  say(string.format('bus: %s, %s, at %.1f %.1f %.1f', tostring(v:getField('jbeam', '')), tostring(v:getField('partConfig', '')):sub(1, 80), c.x, c.y, c.z))
end

------------------------------------------------------------------------------------------ the ground one drives on
-- under each point the collision surface, the drawn surface and the terrain: with one ground they are the same height
local function ground(job)
  local rows = { 'x,y,collision,drawn,terrain' }
  local eye = nil
  for i, p in ipairs(plan.ground) do
    if not eye or (eye[1] - p[1]) ^ 2 + (eye[2] - p[2]) ^ 2 > 150 ^ 2 then
      eye = p
      setCam(vec3(p[1], p[2], p[3] + 20), vec3(0, 0.7, -0.7), 60)
      job.sleep(1.0)
      ready(job, 30, 'ground ' .. i)
    end
    local top = vec3(p[1], p[2], p[3] + 4)
    local ok, d = pcall(castRayStatic, top, vec3(0, 0, -1), 60)
    local ok2, hit = pcall(castRay, top, vec3(p[1], p[2], p[3] - 40), true, true)
    local h = core_terrain.getTerrainHeight(vec3(p[1], p[2], 0)) or -1
    rows[#rows + 1] = string.format('%.2f,%.2f,%.3f,%.3f,%.3f', p[1], p[2], ok and d and d < 60 and top.z - d or -1,
      ok2 and type(hit) == 'table' and hit.pt and hit.pt.z or -1, h)
  end
  pcall(writeFile, out .. 'ground.csv', table.concat(rows, '\n') .. '\n')
  say('ground: ' .. #rows - 1 .. ' points')
end

------------------------------------------------------------------------------------------ flights and the drive
-- in onUpdate, once per drawn frame; the time of a frame from the wall clock (the engine smooths dtReal)
local live, clock = nil, hptimer and hptimer() or nil

local function along(P, d)
  for i = 2, #P do
    local a, b = P[i - 1], P[i]
    local dx, dy, dz = b[1] - a[1], b[2] - a[2], (b[3] or 0) - (a[3] or 0)
    local n = math.sqrt(dx * dx + dy * dy)
    if d <= n then
      local f = d / n
      return a[1] + dx * f, a[2] + dy * f, (a[3] or 0) + dz * f, dx / n, dy / n
    end
    d = d - n
  end
end

function M.onUpdate(dtReal)
  if not live then return end
  local ms = clock and clock:stopAndReset() or dtReal * 1000
  if live.t then
    live.t = live.t + ms / 1000
  else
    live.t, ms = 0, 0
  end
  if live.kind == 'fly' then
    local x, y, z, dx, dy = along(live.P, live.speed * live.t)
    if not x or live.t > live.seconds then live.over = true return end
    if not live.P[1][3] then z = be:getSurfaceHeightBelow(vec3(x, y, 3000)) end
    live.dir = live.dir and (live.dir + (vec3(dx, dy, 0) - live.dir) * math.min(ms / 400, 1)) or vec3(dx, dy, 0)
    setCam(vec3(x, y, z + live.up), live.dir:normalized(), nil)
    live.rows[#live.rows + 1] = string.format('%.3f,%.2f,%.1f,%.1f', live.t, ms, x, y)
    live.ms[#live.ms + 1] = ms
  else
    local v = getPlayerVehicle(0)
    if v then
      local p, w, u = v:getPosition(), v:getVelocity(), v:getDirectionVectorUp()
      live.rows[#live.rows + 1] = string.format('%.3f,%.2f,%.3f,%.3f,%.3f,%.2f,%.2f,%.2f,%.3f', live.t, ms, p.x, p.y, p.z, w.x, w.y, w.z, u.z)
    end
    if live.t > live.seconds then live.over = true end
  end
end

local function wait(job, most)
  local t = 0
  while live and not live.over and t < most do job.sleep(0.25); t = t + 0.25 end
end

local function flight(job, f)
  commands.setFreeCamera()
  carShown(false)
  pcall(function() core_camera.setFOV(0, 65) end)
  for pass = 1, 2 do                              -- the first warms up, the second counts
    live = nil
    setCam(vec3(f.points[1][1], f.points[1][2], (f.points[1][3] or be:getSurfaceHeightBelow(vec3(f.points[1][1], f.points[1][2], 3000))) + f.up),
      vec3(f.points[2][1] - f.points[1][1], f.points[2][2] - f.points[1][2], 0):normalized(), nil)
    cap(true)
    job.sleep(2.0)
    ready(job, 90, f.name)
    job.sleep(8.0)
    cap(false)
    job.sleep(1.0)
    live = { kind = 'fly', P = f.points, speed = f.speed, seconds = f.seconds, up = f.up, rows = { 't,ms,x,y' }, ms = {} }
    wait(job, f.seconds + 60)
    local r = live
    live = nil
    cap(true)
    local ms, sum, o20, o33, o50, o100 = r.ms, 0, 0, 0, 0, 0
    table.remove(ms, 1)
    table.sort(ms)
    for _, v in ipairs(ms) do
      sum = sum + v
      if v > 20 then o20 = o20 + 1 end
      if v > 33.4 then o33 = o33 + 1 end
      if v > 50 then o50 = o50 + 1 end
      if v > 100 then o100 = o100 + 1 end
    end
    local n = #ms
    say(string.format('flight %s pass %d: %d frames, %.1f s, mean %.1f fps, median %.1f ms, p99 %.1f ms, worst %.0f ms, over 20/33/50/100 ms: %d %d %d %d',
      f.name, pass, n, sum / 1000, n / math.max(sum / 1000, 0.001), ms[math.max(1, math.floor(n / 2))] or 0, ms[math.max(1, math.floor(n * 0.99))] or 0,
      ms[n] or 0, o20, o33, o50, o100))
    pcall(writeFile, out .. f.name .. '_frames' .. pass .. '.csv', table.concat(r.rows, '\n') .. '\n')
  end
  carShown(true)
end

-- the AI along a time trial: its way are the nodes of the AI roads beside the line, each the one further on, and at its height
-- (the lane down to the building site at Magliaso runs 2 m beside the road and 1 m lower: the AI took it, 2026-12-24)
local function wayAlong(L)
  local m, way = map.getMap(), {}
  for i = 4, #L, 3 do
    local p, n = vec3(L[i][1], L[i][2], L[i][3]), L[math.min(i + 1, #L)]
    local on = vec3(n[1] - L[i - 1][1], n[2] - L[i - 1][2], 0)
    local a, b = map.findClosestRoad(p)
    if a then
      local k = (m.nodes[a].pos - p):dot(on) > (m.nodes[b].pos - p):dot(on) and a or b
      if k ~= way[#way] and math.abs(m.nodes[k].pos.z - p.z) < 0.7 then way[#way + 1] = k end
    end
  end
  return way
end

-- where the road throws the car up or down: the vertical acceleration over 0.1 s, one place per 10 m, the worst first
local function bumps(rows)
  local P = {}
  for i = 2, #rows do
    local r = {}
    for w in rows[i]:gmatch('[^,]+') do r[#r + 1] = tonumber(w) end
    P[#P + 1] = r
  end
  local list, a = {}, 1
  for b = 1, #P do
    while P[b][1] - P[a][1] > 0.1 do a = a + 1 end
    local dt = P[b][1] - P[a][1]
    if dt > 0.05 and P[b][1] > 3 then
      local g, last = math.abs(P[b][8] - P[a][8]) / dt, list[#list]
      if last and (last[2] - P[b][3]) ^ 2 + (last[3] - P[b][4]) ^ 2 < 100 then
        if g > last[1] then last[1], last[2], last[3], last[4] = g, P[b][3], P[b][4], math.sqrt(P[b][6] ^ 2 + P[b][7] ^ 2) end
      elseif g > 3 then
        list[#list + 1] = { g, P[b][3], P[b][4], math.sqrt(P[b][6] ^ 2 + P[b][7] ^ 2) }
      end
    end
  end
  table.sort(list, function(u, w) return u[1] > w[1] end)
  local n = { 0, 0, 0 }
  for _, u in ipairs(list) do for k, g in ipairs({ 3, 5, 8 }) do if u[1] > g then n[k] = n[k] + 1 end end end
  say(string.format('bumps over 3/5/8 m/s2: %d %d %d', n[1], n[2], n[3]))
  for k = 1, math.min(10, #list) do say(string.format('  %.1f m/s2 at %.0f %.0f, %.0f km/h', list[k][1], list[k][2], list[k][3], list[k][4] * 3.6)) end
end

local function drive(job, d)
  core_vehicles.replaceVehicle('etk800', {})
  job.sleep(8.0)
  local v = getPlayerVehicle(0)
  if not v then say('drive: no car') return end
  v:queueLuaCommand('if hydros then hydros.enableFFB = false end')      -- no force feedback and vibration (michi's rule)
  carShown(true)
  local L = d.line
  local a, b, z = L[1], L[2], L[#L]
  local q = quatFromDir(vec3(a[1] - b[1], a[2] - b[2], a[3] - b[3]):normalized(), vec3(0, 0, 1))      -- (a car looks along -y)
  v:setPositionRotation(a[1], a[2], a[3] + 0.5, q.x, q.y, q.z, q.w)
  pcall(function() commands.setGameCamera() end)
  pcall(function() core_camera.setByName(0, 'orbit') end)
  job.sleep(6.0)
  ready(job, 60, 'drive')
  local way = wayAlong(L)
  v:queueLuaCommand('input.event("parkingbrake", 0, 2); ai.setAggression(0.5); ai.driveUsingPath({wpTargetList = ' .. serialize(way) ..
    string.format(', avoidCars = "off", driveInLane = "on", routeSpeed = %.2f, routeSpeedMode = "limit"})', d.kmh / 3.6))
  say(string.format('drive: %d nodes along %d points', #way, #L))
  live = { kind = 'drive', seconds = d.seconds, rows = { 't,ms,x,y,z,vx,vy,vz,up' } }
  local t, still, last, k, how = 0, 0, v:getPosition(), 0, 'the time is over'
  while live and not live.over do
    job.sleep(1.0)
    t = t + 1
    local p = v:getPosition()
    still = (p - last):length() < 0.5 and still + 1 or 0
    last = vec3(p.x, p.y, p.z)
    local left = math.sqrt((p.x - z[1]) ^ 2 + (p.y - z[2]) ^ 2)
    if left < 20 then how = 'arrived' break end
    -- (the AI ends at the last node of the map before the end of the line, up to one node's distance short of it)
    if still > 20 then how = left < 40 and 'arrived' or 'STUCK' break end
    if t % 45 == 0 then
      k = k + 1
      pcall(createScreenshot2, { filename = out .. 'drive' .. k, writeJPG = true, superSampling = 1 })
    end
  end
  local r = live and live.rows or {}
  live = nil
  v:queueLuaCommand('ai.setMode("disabled"); input.event("parkingbrake", 1, 2)')
  pcall(writeFile, out .. 'drive.csv', table.concat(r, '\n') .. '\n')
  say(string.format('drive: %s after %d s, at %.0f %.0f %.1f', how, t, last.x, last.y, last.z))
  bumps(r)
end

------------------------------------------------------------------------------------------ the run
local function start()
  if started then return end
  started = true
  plan, run = readJson('/' .. ROOT .. 'plan.json'), readJson('/' .. ROOT .. 'run.json') or {}
  out = ROOT .. 'out/' .. (run.label or 'x') .. '/'
  if not FS:directoryExists(out) then FS:directoryCreate(out, true) end
  if not plan then say('no plan.json') return end
  say('start, game ' .. tostring(beamng_versiond or '?') .. ', label ' .. tostring(run.label))
  core_jobsystem.create(function(job)
    local function part(name, f, ...)
      local ok, err = pcall(f, job, ...)
      if not ok then live = nil; say(name .. ' FAILED: ' .. tostring(err)) end
    end
    job.sleep(20.0)
    quiet(true)
    pcall(function() guihooks.trigger('ChangeState', { state = 'play' }) end)
    ready(job, 120, 'start')
    local n = 0
    for _ in pairs(scenetree.findClassObjects('TSStatic') or {}) do n = n + 1 end
    say('objects in the scene: ' .. n)
    if run.short then                             -- the places and the flight that decide, in a quarter of an hour
      local want, few, line = {}, {}, {}
      for _, k in ipairs(plan.short.shots) do want[k] = true end
      for _, k in ipairs(plan.shots) do if want[k.name] then few[#few + 1] = k end end
      plan.shots = few
      for _, f in ipairs(plan.flights) do if f.name == plan.short.flight then plan.flights = { f } break end end
      for i = plan.short.drive_from, #plan.drive.line do line[#line + 1] = plan.drive.line[i] end
      plan.drive.line = line
    end
    if run.photos ~= false then part('photos', photos) end
    if run.ground ~= false then part('ground', ground) end
    if run.bus then part('bus', bus, plan.bus) end
    if run.drive ~= false then part('drive', drive, plan.drive) end
    if run.flight then for _, f in ipairs(plan.flights) do part('flight ' .. f.name, flight, f) end end
    quiet(false)
    say('end')
    pcall(writeFile, out .. 'done.txt', 'done\n')
    job.sleep(3.0)
    if run.quit ~= false then shutdown(0) end
  end)
end

M.onClientPostStartMission = function() start() end
M.onWorldReadyState = function(state) if state == 2 then start() end end
return M
