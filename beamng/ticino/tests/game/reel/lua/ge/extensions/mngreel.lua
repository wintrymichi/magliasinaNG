-- Camera flights of the "four towns" reel (2026-12-23, test tool, NOT in any mod). From the main menu it loads
-- cfg.level at cfg.spawn, then for every shot of /mngreel/cfg.json: moves the free camera to its start, waits until the
-- streamer has nothing left to do, and flies the path (Catmull-Rom through the points, eased at both ends).
-- cfg.mode "live":   the flight runs in real time; a screen recorder outside takes the window. /mngreel/out.txt has
--                    "SHOT <id> start/end" with the time of day, to cut the recording.
-- cfg.mode "frames": the camera stands still at each of seconds * fps positions and the game saves one picture each
--                    (screenshots/mngreel/<id>/00001.jpg): smooth at any frame rate; water and clouds run too fast.
-- Shot: { "id", "seconds", "fov", "cam": [[x, y, z], ...], "look": [[x, y, z], ...] }, level metres (z = m a.s.l.).
-- Drive: { "id", "seconds", "drive": <route of /mngreel/drives.json, make_drive.py>, "camera": "orbit" or "driver" }: the
-- car follows the points by itself (scriptai, no AI road map needed), always in real time, also in mode "frames".
-- The camera never goes lower than cfg.clear metres over the ground or a roof.
local M = {}

local cfg, phase, t = nil, 'menu', 0
local iShot, iFrame, quiet, lastLine, begun = 1, 0, 0, nil, false
local lines, drives = {}, nil

local function out(s)
  lines[#lines + 1] = os.date('%H:%M:%S') .. ' ' .. s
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
  if ok and type(g) == 'number' and g > -1000 then z = math.max(z, g + (cfg.clear or 6)) end
  local d = vec3(lx - x, ly - y, lz - z)
  local q = quatFromDir(d:normalized(), vec3(0, 0, 1))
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

local function nextShot()
  iShot = iShot + 1
  phase, t, quiet, lastLine, begun = 'wait', 0, 0, nil, false
  if not cfg.shots[iShot] then out('DONE'); phase = 'done' end
end

local function run(dt)
  t = t + dt
  if phase == 'menu' and t > 5 then
    cfg = jsonReadFile('/mngreel/cfg.json')
    if not cfg or not cfg.shots or not cfg.shots[1] then out('no shots in cfg.json'); phase = 'done'; return end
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
    if cfg.car then pcall(function() core_vehicles.replaceVehicle(cfg.car, {}) end) end
    drives = jsonReadFile('/mngreel/drives.json')
    if cfg.tod then core_environment.setTimeOfDay({ time = cfg.tod, play = false }) end
    phase, t = 'wait', 0
  elseif phase == 'wait' then
    local shot = cfg.shots[iShot]
    if not begun then
      begun = true
      if shot.drive then
        if not carToStart(shot) then out('SHOT ' .. shot.id .. ' no route or no car, skipped'); nextShot(); return end
        ticino_stream.followCamera(false)
        commands.setGameCamera()
        core_camera.setByName(0, shot.camera or 'orbit')
      else
        commands.setFreeCamera()
        ticino_stream.followCamera(true)
      end
    end
    if not shot.drive then place(shot, 0) end
    local l = countsLine()
    if l ~= lastLine then lastLine, quiet = l, 0 else quiet = quiet + dt end
    local late = t > (cfg.maxWait or 240)
    if t > (cfg.minWait or 20) and (quiet > (cfg.quiet or 6) or late) then
      if late then out('SHOT ' .. shot.id .. ' the streamer never got quiet: check the picture') end
      if shot.drive then carToStart(shot); carGo(shot) end
      out('SHOT ' .. shot.id .. ' start')
      phase, t, iFrame = shot.drive and 'drive' or cfg.mode == 'frames' and 'frames' or 'live', 0, 0
    end
  elseif phase == 'drive' then
    local shot = cfg.shots[iShot]
    if t > shot.seconds + 0.5 then
      getPlayerVehicle(0):queueLuaCommand('ai.stopFollowing()')
      out('SHOT ' .. shot.id .. ' end'); nextShot()
    end
  elseif phase == 'live' then
    local shot = cfg.shots[iShot]
    place(shot, t / shot.seconds)
    if t > shot.seconds + 0.5 then out('SHOT ' .. shot.id .. ' end'); nextShot() end
  elseif phase == 'frames' then
    -- one picture: place the camera, let cfg.hold frames pass (temporal antialiasing), save, and let it be written
    local shot = cfg.shots[iShot]
    local n = math.floor(shot.seconds * (cfg.fps or 30) + 0.5)
    local hold = cfg.hold or 4
    local pic, step = math.floor(iFrame / (hold + 2)), iFrame % (hold + 2)
    if pic >= n then out('SHOT ' .. shot.id .. ' end'); nextShot(); return end
    place(shot, pic / math.max(1, n - 1))
    if step == hold then
      local dir = 'screenshots/mngreel/' .. shot.id
      if not FS:directoryExists(dir) then FS:directoryCreate(dir, true) end
      createScreenshot2({ filename = string.format('%s/%05d', dir, pic + 1), writeJPG = true, superSampling = 1 })
    end
    iFrame = iFrame + 1
  end
end

function M.onUpdate(dtReal, dtSim, dtRaw)
  if phase == 'done' then return end
  local ok, err = pcall(run, dtRaw or dtReal or 0)
  if not ok then out('ERROR in ' .. phase .. ': ' .. tostring(err)); phase = 'done' end
end

M._test = { catmull = catmull, ease = ease }
return M
