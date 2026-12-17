-- MagliasinaNG radar test 2026-12-17, automatic run in the game (BeamNG 0.41).
-- Start: Bin64\BeamNG.drive.x64.exe -level magliaso_pura/main.level.json -onLevelLoad_ext mngradartest
-- Writes screenshots/mngradartest/*.jpg, report.txt and done.txt.
local M = {}
local OUT = "screenshots/mngradartest/"
local report = {}
local function add(s) report[#report + 1] = tostring(s); log("I", "mngradartest", tostring(s)) end
local function flush() writeFile(OUT .. "report.txt", table.concat(report, "\n") .. "\n") end
local function shot(name)
  local ok, e = pcall(function()
    require("screenshot").createScreenshotTracked({filename = OUT .. name, writeJPG = true, superSampling = 1})
  end)
  add("shot " .. name .. ": " .. tostring(ok) .. " " .. tostring(e or ""))
end

local prevSet = nil
local KEYS = {"AudioMasterVol", "fpsLimitBackgroundEnabled", "fpsLimitBackground"}
local function testSettings(on)
  if on and not prevSet then
    prevSet = {}
    for _, k in ipairs(KEYS) do prevSet[k] = settings.getValue(k) end
    settings.setValue("AudioMasterVol", 0)
    settings.setValue("fpsLimitBackgroundEnabled", true)   -- the window is never focused: 30 fps cap
    settings.setValue("fpsLimitBackground", 30)
  elseif not on and prevSet then
    for _, k in ipairs(KEYS) do if prevSet[k] ~= nil then settings.setValue(k, prevSet[k]) end end
    prevSet = nil
  end
end

local function camLook(p, target)
  commands.setFreeCamera()
  local q = quatFromDir((target - p):normalized(), vec3(0, 0, 1))
  core_camera.setPosRot(0, p.x, p.y, p.z, q.x, q.y, q.z, q.w)
end

local cfg = nil
local function site(id) for _, s in ipairs(cfg.sites) do if s.id == id then return s end end end
local function V(t) return vec3(t[1], t[2], t[3] or 0) end

local function vehicle()
  local v = be:getPlayerVehicle(0)
  if not v then
    pcall(function() core_vehicles.spawnNewVehicle("etk800", {}) end)
    v = be:getPlayerVehicle(0)
  end
  return v
end

-- the car 45 m before the gate, in the middle of the lane, facing along the radar's direction
local function placeCar(s, back)
  local v = vehicle(); if not v then add("no vehicle") return end
  local d = vec3(s.dir[1], s.dir[2], 0):normalized()
  local r = vec3(d.y, -d.x, 0)
  local p = V(s.axis) - d * (back or 45) + r * (s.half_width * 0.5)
  local top = p.z + 4
  local hit = castRayStatic(vec3(p.x, p.y, top), vec3(0, 0, -1), 10)
  local z = (hit and hit < 10) and (top - hit) or p.z
  local q = quatFromDir(-d, vec3(0, 0, 1))
  v:setPositionRotation(p.x, p.y, z + 0.4, q.x, q.y, q.z, q.w)
  v:queueLuaCommand("input.event('parkingbrake', 0, 1)")
  add(string.format("car at %.1f %.1f %.1f for %s", p.x, p.y, z, s.id))
end

-- 0.41: obj:getRefNodeId() and obj:applyClusterVelocityScaleAdd are gone from the vehicle Lua. Try the GE side
-- first; if the car is still slow 0.4 s later, startRun() lets the AI drive it through the gate (see aiDrive).
local function push(s, kmh)
  local v = vehicle(); if not v then return end
  local d = vec3(s.dir[1], s.dir[2], 0):normalized() * (kmh / 3.6)
  local ok, e = pcall(function() v:applyClusterVelocityScaleAdd(v:getRefNodeId(), 0, d.x, d.y, 0) end)
  add(string.format("push %s %d km/h at %s: GE applyClusterVelocityScaleAdd %s %s", s.id, kmh, os.date("%H:%M:%S"), tostring(ok), tostring(e or "")))
end

-- the AI drives the car from far before the gate through it at a set speed (the map's road graph)
local function aiDrive(s, kmh)
  local v = vehicle(); if not v then return end
  local d = vec3(s.dir[1], s.dir[2], 0):normalized()
  local okm, err = pcall(function()
    local m = map.getMap()
    local function node(p)
      local a, b = map.findClosestRoad(p)
      if not a then return nil end
      local pa, pb = m.nodes[a].pos, m.nodes[b].pos
      return ((pa - p):dot(d) > (pb - p):dot(d)) and a or b
    end
    local gate = V(s.gate)
    local wps = {}
    for _, k in ipairs({-20, 0, 40, 80}) do
      local n = node(gate + d * k)
      if n and n ~= wps[#wps] then wps[#wps + 1] = n end
    end
    add(string.format("ai path %s: %s", s.id, table.concat(wps, " > ")))
    local cmd = string.format("ai.setAggression(0.9); ai.driveUsingPath({wpTargetList = %s, avoidCars = 'off', driveInLane = 'on', routeSpeed = %f, routeSpeedMode = 'set'})",
      serialize(wps), kmh / 3.6)
    v:queueLuaCommand("input.event('parkingbrake', 0, 1)")
    v:queueLuaCommand(cmd)
  end)
  add("ai drive " .. s.id .. ": " .. tostring(okm) .. " " .. tostring(err or ""))
end

local function speed() local v = vehicle(); return v and v:getVelocity():length() * 3.6 or -1 end

-- a free camera 14 m past the gate on the other side of the road, looking back at the box and the lane
local function watchCam(s)
  local d = vec3(s.dir[1], s.dir[2], 0):normalized()
  local r = vec3(d.y, -d.x, 0)
  local p = V(s.gate) + d * 14 - r * (s.half_width + 1.5)
  p.z = V(s.box).z + 2.2
  camLook(p, V(s.box) + vec3(0, 0, 1.0) - d * 6)
end

local function boxCam(s)
  local f = vec3(s.facing[1], s.facing[2], 0)
  local r = vec3(f.y, -f.x, 0)
  local b = V(s.box)
  local p = b + f * 3.2 + r * 1.2; p.z = b.z + 1.6
  camLook(p, b + vec3(0, 0, 1.3))
end

local queue, t, started, ready, since = nil, 0, false, false, 0
local function q(dtWait, fn) queue[#queue + 1] = {w = dtWait, f = fn} end

local function build()
  queue = {}
  q(0, function()
    testSettings(true)
    pcall(function() guihooks.trigger('ChangeState', {state = 'play'}) end)
    local ok, j = pcall(jsonReadFile, "/levels/magliaso_pura/radars.json")
    cfg = ok and j or nil
    add("radars.json: " .. tostring(cfg ~= nil) .. (cfg and (" sites " .. #cfg.sites .. " sound " .. tostring(cfg.sound)) or ""))
    add("extension magliaso_radar loaded: " .. tostring(magliaso_radar ~= nil))
    add("sound file exists (no slash): " .. tostring(FS:fileExists(cfg.sound)) .. ", with slash: " .. tostring(FS:fileExists("/" .. cfg.sound)))
    for _, s in ipairs(cfg.sites) do
      local o, l = scenetree.findObject("radar_" .. s.id), scenetree.findObject("radar_flash_" .. s.id)
      add(string.format("%s: box %s light %s", s.id, tostring(o ~= nil), tostring(l ~= nil)))
    end
    flush()
  end)
  for _, id in ipairs({"magliaso", "agno", "tresa_80"}) do
    q(1, function() boxCam(site(id)) end)
    q(8, function() shot("box_" .. id) end)
  end
  -- drive through the Magliaso radar at 79 km/h: GE push first, the AI from 250 m out if it did not move
  q(1, function() placeCar(site("magliaso")) end)
  q(3, function() watchCam(site("magliaso")) end)
  q(4, function() shot("magliaso_before") end)
  q(1, function() push(site("magliaso"), 79) end)
  q(0.4, function()
    add(string.format("speed after push: %.1f km/h", speed()))
    if speed() < 40 then
      placeCar(site("magliaso"), 250)
      aiDrive(site("magliaso"), 82)
    end
  end)
  for i = 1, 30 do
    q(1, function()
      local sp = speed()
      add(string.format("t+%ds speed %.1f km/h", i, sp))
    end)
  end
  q(0.5, function() shot("magliaso_after_drive") end)
  -- again from the game camera: the radar must give it back after its photo
  q(4, function() placeCar(site("magliaso"), 250); pcall(commands.setGameCamera) end)
  q(2, function() add("camera before: " .. tostring(core_camera.getActiveCamName(0))); aiDrive(site("magliaso"), 100) end)
  for i = 1, 30 do q(1, function() if i % 5 == 0 then add(string.format("pass 2 t+%ds speed %.1f km/h", i, speed())) end end) end
  q(0.5, function() add("camera after: " .. tostring(core_camera.getActiveCamName(0))); shot("magliaso_gamecam_after") end)
  q(1, function() local v = vehicle(); if v then v:queueLuaCommand("ai.setMode('disabled')") end; watchCam(site("magliaso")) end)
  -- the console test with the Raser case, and a light test at night
  q(9, function() local ok, r = pcall(function() return magliaso_radar.test("caslano", 146) end); add("test caslano 146: " .. tostring(ok) .. " " .. tostring(r)) end)
  q(3, function() shot("test_caslano_146") end)
  q(12, function() local ok, r = pcall(function() return magliaso_radar.test("tresa_80", 112) end); add("test tresa_80 112: " .. tostring(ok) .. " " .. tostring(r)) end)
  q(3, function() shot("test_tresa_112") end)
  q(12, function()
    pcall(function() core_environment.setTimeOfDay({time = 0.5}) end)
    placeCar(site("agno"), 250)
  end)
  q(4, function() watchCam(site("agno")); aiDrive(site("agno"), 72) end)
  for i = 1, 6 do q(5, function() add(string.format("agno t+%ds speed %.1f km/h", i * 5, speed())); shot("agno_night_" .. i) end) end
  q(1, function() local v = vehicle(); if v then v:queueLuaCommand("ai.setMode('disabled')") end end)
  q(2, function()
    local files = FS:findFiles("/screenshots/magliaso_radar/", "*", 0, false, false) or {}
    add("radar photos: " .. #files)
    for _, f in ipairs(files) do add("  " .. f) end
    pcall(function() core_environment.setTimeOfDay({time = 0.1}) end)
    testSettings(false)
    add("done " .. os.date("%H:%M:%S"))
    flush()
    writeFile(OUT .. "done.txt", "done\n")
  end)
end

M.onWorldReadyState = function(state) if state == 2 then ready = true end end
M.onUpdate = function(dtReal)
  local dt = dtReal or 0
  if not started then
    if ready or (getMissionFilename and getMissionFilename() ~= "" and be:getPlayerVehicle(0)) then
      since = since + dt
      if since > 25 then
        started = true
        if not FS:directoryExists(OUT) then FS:directoryCreate(OUT, true) end
        report = {"MagliasinaNG radar test " .. os.date("%Y-%m-%d %H:%M:%S") .. " game " .. tostring(beamng_versiond)}
        build()
      end
    end
    return
  end
  if not queue or #queue == 0 then return end
  t = t + dt
  local j = queue[1]
  if t >= j.w then
    t = 0
    table.remove(queue, 1)
    local ok, e = pcall(j.f)
    if not ok then add("step error: " .. tostring(e)); flush() end
  end
end
return M
