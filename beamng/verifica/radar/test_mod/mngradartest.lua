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
local function placeCar(s)
  local v = vehicle(); if not v then add("no vehicle") return end
  local d = vec3(s.dir[1], s.dir[2], 0):normalized()
  local r = vec3(d.y, -d.x, 0)
  local p = V(s.axis) - d * 45 + r * (s.half_width * 0.5)
  local top = p.z + 4
  local hit = castRayStatic(vec3(p.x, p.y, top), vec3(0, 0, -1), 10)
  local z = (hit and hit < 10) and (top - hit) or p.z
  local q = quatFromDir(-d, vec3(0, 0, 1))
  v:setPositionRotation(p.x, p.y, z + 0.4, q.x, q.y, q.z, q.w)
  v:queueLuaCommand("input.event('parkingbrake', 0, 1)")
  add(string.format("car at %.1f %.1f %.1f for %s", p.x, p.y, z, s.id))
end

local function push(s, kmh)
  local v = vehicle(); if not v then return end
  local d = vec3(s.dir[1], s.dir[2], 0):normalized() * (kmh / 3.6)
  -- 0.41: obj:getRefNodeId() is gone; the reference node is v.data.refNodes[0].ref in the vehicle's Lua
  v:queueLuaCommand(string.format("obj:applyClusterVelocityScaleAdd(v.data.refNodes[0].ref, 0, %f, %f, 0)", d.x, d.y))
  add(string.format("push %s %d km/h at %s", s.id, kmh, os.date("%H:%M:%S")))
end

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
  -- drive through the Magliaso radar at 79 km/h
  q(1, function() placeCar(site("magliaso")) end)
  q(3, function() watchCam(site("magliaso")) end)
  q(4, function() shot("magliaso_before") end)
  q(1, function() push(site("magliaso"), 79) end)
  q(0.5, function() local v = vehicle(); add("speed after push: " .. string.format("%.1f km/h", v and v:getVelocity():length() * 3.6 or -1)) end)
  q(1.4, function() shot("magliaso_t1_9") end)
  q(2.0, function() shot("magliaso_t3_9_popup") end)
  q(2.0, function() shot("magliaso_t5_9_popup") end)
  -- again with the game camera: the radar must give it back after its photo
  q(10, function() placeCar(site("magliaso")) end)
  q(3, function() pcall(commands.setGameCamera); add("camera before: " .. tostring(core_camera.getActiveCamName(0))) end)
  q(2, function() push(site("magliaso"), 95) end)
  q(4, function() add("camera after: " .. tostring(core_camera.getActiveCamName(0))); shot("magliaso_gamecam_after") end)
  q(1, function() watchCam(site("magliaso")) end)
  -- the console test with the Raser case, and a light test at night
  q(9, function() local ok, r = pcall(function() return magliaso_radar.test("caslano", 146) end); add("test caslano 146: " .. tostring(ok) .. " " .. tostring(r)) end)
  q(3, function() shot("test_caslano_146") end)
  q(12, function() local ok, r = pcall(function() return magliaso_radar.test("tresa_80", 112) end); add("test tresa_80 112: " .. tostring(ok) .. " " .. tostring(r)) end)
  q(3, function() shot("test_tresa_112") end)
  q(12, function()
    pcall(function() core_environment.setTimeOfDay({time = 0.5}) end)
    placeCar(site("agno"))
  end)
  q(4, function() watchCam(site("agno")) end)
  q(6, function() push(site("agno"), 70) end)
  q(1.7, function() shot("agno_night_t1_7") end)
  q(0.1, function() shot("agno_night_t1_8") end)
  q(3, function() shot("agno_night_popup") end)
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
