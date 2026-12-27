-- Camera flights of the "four towns" reel (2026-12-23, test tool, NOT in any mod). From the main menu it loads
-- cfg.level at cfg.spawn, then for every shot of /mngreel/cfg.json: moves the free camera to its start, waits until the
-- streamer has nothing left to do, and flies the path (Catmull-Rom through the points, eased at both ends).
-- cfg.mode "frames": one picture at each of seconds * fps positions, screenshots/mngreel/<id>/00001.jpg: smooth at any
--                    frame rate, no window to record; water and clouds run too fast.
-- cfg.mode "live":   real time, for a screen recorder outside; /mngreel/out.txt has "SHOT <id> start/end" with the real seconds
--                    in brackets ("film" instead of "start" for a drive with a free camera). The first view stands cfg.liveHold s.
-- cfg.zones: the zones mounted; a shot whose "needs" names another one is left out (it would look into the void).
-- cfg.only (optional): the ids to film, to repeat a few.
-- cfg.scout true:    only the first, middle and last picture of every shot.
-- Shot: { "id", "seconds", "fov", "cam": [[x, y, z], ...], "look": [[x, y, z], ...] }, level metres (z = m a.s.l.).
-- Drive: { "id", "seconds", "drive": <route of /mngreel/drives.json, make_drive.py>, "camera": "orbit" or "driver" }: the
-- car follows the points by itself (scriptai, no AI road map needed) for "preroll" seconds, then in mode "frames" the
-- physics runs at cfg.slow of its speed and a picture is saved every 1/fps s of simulated time.
--   "camera": "follow": the free camera hangs on the car: "off": [[ahead, right, up], ...] from the first to the last picture,
--   "aim": [ahead, right, up] the point looked at, both metres in the car's frame.
--   "camera": "path": the free camera flies "cam" while the car drives by, it looks along "look" or, without one, at the car.
-- cfg.car (model) and cfg.carConfig (the .pc file): the car of the drives.
-- shot.tod: its own time of day. cfg.liveSlow: speed of the drives when the PC cannot hold the frame rate (cut the film back to normal).
-- The camera never goes lower than shot.clear or cfg.clear metres over the ground or a roof.
local M = {}

local cfg, phase, t = nil, 'menu', 0
local iShot, iFrame, quiet, lastLine, begun = 1, 0, 0, nil, false
local lines, drives = {}, nil
local clock = 0                    -- real seconds since the start, for cutting a screen recording
local hx, hy                       -- heading of the followed car, smoothed
local pic, simT, simNext, asked, tries, lastXY, camSet = 0, 0, 0, nil, 0, nil, nil

local function out(s)
  lines[#lines + 1] = string.format('%s [%.2f] %s', os.date('%H:%M:%S'), clock, s)
  pcall(writeFile, '/mngreel/out.txt', table.concat(lines, '\n') .. '\n')
end

local function catmull(p, u)
  local n = #p
  if n == 1 then return p[1][1], p[1][2], p[1][3] end
  local s = math.min(u, 0.999999) * (n - 1)
  local i = math.floor(s)
  local f = s - i
  local a, b, c, d = p[math.max(1, i)], p[i + 1], p[i + 2], p[math.min(n, i + 3)]
  local r = {}
  for k = 1, 3 do
    r[k] = 0.5 * (2 * b[k] + (c[k] - a[k]) * f + (2 * a[k] - 5 * b[k] + 4 * c[k] - d[k]) * f * f
                  + (3 * b[k] - a[k] - 3 * c[k] + d[k]) * f * f * f)
  end
  return r[1], r[2], r[3]
end

local function ease(u)   -- constant speed with a soft start and end (15 % each)
  local e = 0.15
  local v = 1 / (1 - e)
  if u < e then return v * u * u / (2 * e) end
  if u > 1 - e then return 1 - v * (1 - u) * (1 - u) / (2 * e) end
  return v * (u - e / 2)
end

local function place(shot, u)
  u = ease(math.max(0, math.min(1, u)))
  local x, y, z = catmull(shot.cam, u)
  local lx, ly, lz = catmull(shot.look, u)
  local ok, g = pcall(function() return be:getSurfaceHeightBelow(vec3(x, y, z + 300)) end)
  if ok and type(g) == 'number' and g > -1000 then z = math.max(z, g + (shot.clear or cfg.clear or 6)) end
  local d = vec3(lx - x, ly - y, lz - z)
  local q = quatFromDir(d:normalized(), vec3(0, 0, 1))
  core_camera.setPosRot(0, x, y, z, q.x, q.y, q.z, q.w)
  core_camera.setFOV(0, shot.fov or 55)
end

local function free(shot) return shot.camera == 'follow' or shot.camera == 'path' end

-- The free camera of a drive: hung on the car, or on its own path
-- before the first picture it always hangs behind the car: the streamer follows the camera and the wheels need their ground
local function carView(shot, u, dtS, before)
  local veh = getPlayerVehicle(0)
  if not veh then return end
  local p, d = veh:getPosition(), veh:getDirectionVector()
  ticino_stream.setFocus(p.x, p.y)      -- the collision follows the camera otherwise: the car sank into the road 160 m from it
  local n = math.max(1e-6, math.sqrt(d.x * d.x + d.y * d.y))
  local k = hx and math.min(1, (dtS or 0) / 0.2) or 1
  hx, hy = (hx or 0) + (d.x / n - (hx or 0)) * k, (hy or 0) + (d.y / n - (hy or 0)) * k
  local function at(o) return p.x + hx * o[1] + hy * o[2], p.y + hy * o[1] - hx * o[2], p.z + o[3] end
  u = math.max(0, math.min(1, u))
  local x, y, z, lx, ly, lz
  if before and shot.camera == 'path' then
    x, y, z = at({ -9, 0, 3 })
    lx, ly, lz = at({ 0, 0, 0.8 })
  elseif shot.camera == 'follow' then
    x, y, z = at({ catmull(shot.off, u) })
    lx, ly, lz = at(shot.aim or { 0, 0, 0.8 })
  else
    x, y, z = catmull(shot.cam, u)
    if shot.look then lx, ly, lz = catmull(shot.look, u) else lx, ly, lz = at(shot.aim or { 0, 0, 0.8 }) end
  end
  local q = quatFromDir(vec3(lx - x, ly - y, lz - z):normalized(), vec3(0, 0, 1))
  core_camera.setPosRot(0, x, y, z, q.x, q.y, q.z, q.w)
  core_camera.setFOV(0, shot.fov or 55)
end

-- The car at the start of the route, looking along it
local function carToStart(shot)
  local route = drives and drives[shot.drive]
  local veh = getPlayerVehicle(0)
  if not route or not veh then return false end
  local p, q = route[1], route[2]
  local rot = quatFromDir(-vec3(q[1] - p[1], q[2] - p[2], 0):normalized(), vec3(0, 0, 1))
  veh:setPositionRotation(p[1], p[2], p[3] + 0.5, rot.x, rot.y, rot.z, rot.w)
  return true
end

local function carGo(shot)
  local parts = {}
  for i, r in ipairs(drives[shot.drive]) do
    parts[i] = string.format('{x=%.2f,y=%.2f,z=%.2f,t=%.2f}', r[1], r[2], r[3], r[4] + 3)
  end
  getPlayerVehicle(0):queueLuaCommand('ai.startFollowing({path={' .. table.concat(parts, ',') .. '}})')
end

local function streamer()
  local s = rawget(_G, 'ticino_stream') and ticino_stream.status and ticino_stream.status()
  return type(s) == 'table' and s or nil
end

-- The streamer's counts as text: the same for cfg.quiet seconds = everything round the camera stands
local function countsLine()
  local s = streamer()
  if not s then return 'none' end
  return jsonEncode({ s.moves, s.job or 0, s.objects or 0, s.forest or 0 })
end

-- createScreenshot2 takes the picture some frames later: nothing may move before the file is there
local function shotFile(shot, n)
  return string.format('screenshots/mngreel/%s/%05d', shot.id, n)
end
local function ask(shot, n)
  local dir = 'screenshots/mngreel/' .. shot.id
  if not FS:directoryExists(dir) then FS:directoryCreate(dir, true) end
  createScreenshot2({ filename = shotFile(shot, n), writeJPG = true, superSampling = cfg.ss or 1 })
  asked = 0
end
-- true once the picture asked for is on the disk (or given up after 4 tries)
local function saved(shot, n, dt)
  asked = asked + dt
  if FS:fileExists(shotFile(shot, n) .. '.jpg') then asked, tries = nil, 0; return true end
  if asked > 4 then
    tries = tries + 1
    if tries >= 4 then out(shotFile(shot, n) .. ' MISSING'); asked, tries = nil, 0; return true end
    ask(shot, n)
  end
  return false
end

local function speed(k)
  if not pcall(function() simTimeAuthority.setInstant(k) end) then be:setSimulationTimeScale(k) end
end

local function carAlpha(a)
  local veh = getPlayerVehicle(0)
  if veh then pcall(function() veh:setMeshAlpha(a, '', false) end) end
end

-- The driver's seat: since 0.40 the camera is called "occupant.FL", and a teleport takes it away again (asked for "driver"
-- the game shows the car from behind, scout of 2026-12-24)
local function carCamera(shot)
  local name = shot.camera or 'orbit'
  if name == 'driver' then
    local ok, real = pcall(function() return core_camera.getDriverCameraNameById(be:getPlayerVehicleID(0)) end)
    name = ok and real or 'occupant.FL'
  end
  core_camera.setByName(0, name)
  return name
end

local function count(shot) return cfg.scout and 3 or math.max(2, math.floor(shot.seconds * (cfg.fps or 30) + 0.5)) end

local function nextShot()
  iShot = iShot + 1
  phase, t, quiet, lastLine, begun = 'wait', 0, 0, nil, false
  if not cfg.shots[iShot] then out('DONE'); phase = 'done' end
end

local function run(dt, dtS)
  t, clock = t + dt, clock + dt
  if phase == 'menu' and t > 5 then
    cfg = jsonReadFile('/mngreel/cfg.json')
    if not cfg or not cfg.shots or not cfg.shots[1] then out('no shots in cfg.json'); phase = 'done'; return end
    local has, only, keep = {}, {}, {}
    for _, z in ipairs(cfg.zones or {}) do has[z] = true end
    for _, id in ipairs(cfg.only or {}) do only[id] = true end
    for _, shot in ipairs(cfg.shots) do
      local miss = cfg.only and not only[shot.id] and 'not in "only"'
      for _, z in ipairs(shot.needs or {}) do if not has[z] then miss = z .. ' not mounted' end end
      if miss then out('LEFT OUT ' .. shot.id .. ': ' .. miss) else keep[#keep + 1] = shot end
    end
    cfg.shots = keep
    if not keep[1] then out('nothing to film'); phase = 'done'; return end
    local ok, err = pcall(function() return freeroam_freeroam.startFreeroamByName(cfg.level, cfg.spawn) end)
    out(string.format('start %s: %s %s', cfg.level, tostring(ok), tostring(err)))
    phase, t = 'loading', 0
  elseif phase == 'loading' then
    local s = streamer()
    if s and s.moves and s.moves >= 1 then
      phase, t = 'settle', 0
    elseif t > 900 then out('TIMEOUT loading'); phase = 'done' end
  elseif phase == 'settle' and t > (cfg.settle or 20) then
    commands.setFreeCamera()
    if extensions.ui_visibility then extensions.ui_visibility.setCef(false) end
    if cfg.video then
      pcall(function() GFXDevice.setVideoMode({ width = cfg.video[1], height = cfg.video[2], refreshRate = 60, displayMode = 'Borderless' }) end)
    end
    if cfg.car then pcall(function() core_vehicles.replaceVehicle(cfg.car, cfg.carConfig and { config = cfg.carConfig } or {}) end) end
    drives = jsonReadFile('/mngreel/drives.json')
    if cfg.tod then core_environment.setTimeOfDay({ time = cfg.tod, play = false }) end
    phase, t = 'wait', 0
  elseif phase == 'wait' then
    local shot = cfg.shots[iShot]
    if not begun then
      begun = true
      if shot.tod or cfg.tod then core_environment.setTimeOfDay({ time = shot.tod or cfg.tod, play = false }) end
      if shot.drive then
        if not carToStart(shot) then out('SHOT ' .. shot.id .. ' no route or no car, skipped'); nextShot(); return end
        ticino_stream.followCamera(false)
        carAlpha(1)
        if free(shot) then
          commands.setFreeCamera()
          ticino_stream.followCamera(true)
        else
          commands.setGameCamera()
          carCamera(shot)
        end
        camSet, hx, hy = nil, nil, nil
      else
        carAlpha(0)      -- the car never in a flight
        commands.setFreeCamera()
        ticino_stream.followCamera(true)
      end
    end
    if not shot.drive then place(shot, 0) elseif free(shot) then carView(shot, 0, dtS, true) end
    local l = countsLine()
    if l ~= lastLine then lastLine, quiet = l, 0 else quiet = quiet + dt end
    local late = t > (cfg.maxWait or 240)
    -- a shot near the last one finds its tiles there already
    local p = shot.drive and drives and drives[shot.drive] and drives[shot.drive][1] or shot.cam and shot.cam[1]
    local near = lastXY and p and math.abs(p[1] - lastXY[1]) < 1500 and math.abs(p[2] - lastXY[2]) < 1500
    if t > (near and cfg.minWaitNear or cfg.minWait or 20) and (quiet > (cfg.quiet or 6) or late) then
      if late then out('SHOT ' .. shot.id .. ' the streamer never got quiet: check the picture') end
      if shot.drive then carToStart(shot); carGo(shot); camSet = nil end   -- free cameras stay free
      out('SHOT ' .. shot.id .. ' start')
      lastXY = p
      phase, t, iFrame = shot.drive and 'drive' or cfg.mode == 'frames' and 'frames' or 'live', 0, 0
      pic, asked, tries = 1, nil, 0
    end
  elseif phase == 'drive' then
    local shot = cfg.shots[iShot]
    if free(shot) then
      carView(shot, 0, dtS, true)
    elseif not camSet and t > 2 then camSet = carCamera(shot); out(shot.id .. ' camera ' .. camSet) end
    if cfg.mode ~= 'frames' and not free(shot) then
      if t > (shot.preroll or 0) + shot.seconds + 0.5 then phase = 'driveEnd' end
    elseif t > (shot.preroll or 8) then
      speed(free(shot) and 0.001 or cfg.slow or 0.04)
      simT, simNext, phase, t = 0, 0, 'driveHold', 0
    end
  elseif phase == 'driveHold' then
    -- the car all but stands while the view round a free camera that has just jumped away from it fills up
    local shot = cfg.shots[iShot]
    if free(shot) then carView(shot, 0, dtS) end
    if t > (free(shot) and (shot.hold or 6) or 0) then
      if cfg.mode == 'frames' then
        speed(cfg.slow or 0.04)
        phase = 'driveFrames'
      else
        speed(cfg.liveSlow or 1)
        out('SHOT ' .. shot.id .. ' film')
        phase = 'driveLive'
      end
    end
  elseif phase == 'driveLive' then
    local shot = cfg.shots[iShot]
    simT = simT + dtS
    carView(shot, simT / shot.seconds, dtS)
    if simT > shot.seconds + 0.3 then phase = 'driveEnd' end
  elseif phase == 'driveFrames' then
    -- the car creeps on while a picture is written, a few mm at this speed
    local shot = cfg.shots[iShot]
    simT = simT + dtS
    if free(shot) then carView(shot, simT / shot.seconds, dtS) end
    if asked then
      if saved(shot, pic, dt) then pic = pic + 1 end
    elseif pic > count(shot) then
      phase = 'driveEnd'
    elseif simT >= simNext then
      simNext = simNext + shot.seconds / (count(shot) - 1)
      ask(shot, pic)
      if cfg.scout then
        local q = getPlayerVehicle(0):getPosition()
        out(string.format('%s picture %d: car at %.0f %.0f %.1f', shot.id, pic, q.x, q.y, q.z))
      end
    end
  elseif phase == 'driveEnd' then
    speed(1)
    ticino_stream.setFocus(nil)
    getPlayerVehicle(0):queueLuaCommand('ai.stopFollowing()')
    out('SHOT ' .. cfg.shots[iShot].id .. ' end'); nextShot()
  elseif phase == 'live' then
    local shot = cfg.shots[iShot]
    local h = cfg.liveHold or 1       -- the first view stands for a second: it is compared with a photo
    place(shot, (t - h) / shot.seconds)
    if t > h + shot.seconds + 0.5 then out('SHOT ' .. shot.id .. ' end'); nextShot() end
  elseif phase == 'frames' then
    -- one picture: place the camera, let cfg.hold frames pass (cfg.scoutHold s when scouting), save, wait for the file
    local shot = cfg.shots[iShot]
    local n = count(shot)
    if pic > n then out('SHOT ' .. shot.id .. ' end'); nextShot(); return end
    place(shot, (pic - 1) / (n - 1))
    if asked then
      if saved(shot, pic, dt) then pic, iFrame, t = pic + 1, 0, 0 end
    else
      iFrame = iFrame + 1
      if iFrame > (cfg.hold or 3) and (not cfg.scout or t > (cfg.scoutHold or 3)) then ask(shot, pic) end
    end
  end
end

function M.onUpdate(dtReal, dtSim, dtRaw)
  if phase == 'done' then return end
  local ok, err = pcall(run, dtRaw or dtReal or 0, dtSim or 0)
  if not ok then out('ERROR in ' .. phase .. ': ' .. tostring(err)); phase = 'done' end
end

M._test = { catmull = catmull, ease = ease }
return M
