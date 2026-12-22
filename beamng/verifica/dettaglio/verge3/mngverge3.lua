-- MagliasinaNG test 2026-12-13 (verge_grass v3: meadow up to the edge, tufts of the meadow billboards), automatic run in the game.
-- Start: Bin64\BeamNG.drive.x64.exe -level magliaso_pura/main.level.json -onLevelLoad_ext mngverge3
-- Writes screenshots/mngverge3/*.jpg, report.txt, loaded.txt (world ready) and done.txt (finished).
local M = {}
local OUT = "screenshots/mngverge3/"

local SPOTS = {  -- name, x, y, road z, bearing, pitch down (same as mngverge.lua)
  {"1_prato_ovest",   -1431,  562, 575.7,   89, 4},
  {"8_bordo_prato_ovest", -1431, 562, 575.7, 89, 14},
  {"3_prato_sudovest",-2561, 2119, 549.1,  177, 8},
  {"4_magliaso",       1183, -725, 314.2,  -58, 8},
  {"6_piana_tresa",   -1473,-1738, 310.8,  135, 8},
  {"7_bordo_magliaso", 1183, -725, 314.2,  -58, 20},
  {"5_prato_alto",    -1318, 3810, 769.9,  -87, 8},
}
local ZOOM = {["8_bordo_prato_ovest"] = true, ["7_bordo_magliaso"] = true}
local ZOOM_FOV = 25
local SETTLE_WARM, SETTLE, MEASURE = 12.0, 8.0, 5.0

local report = {}
local function add(s) report[#report + 1] = s; log("I", "mngverge3", s) end
local function flush() writeFile(OUT .. "report.txt", table.concat(report, "\n") .. "\n") end

local function th(x, y) return core_terrain and core_terrain.getTerrainHeight and core_terrain.getTerrainHeight(vec3(x, y, 0)) end

local baseFov = nil
local function setFov(f)
  pcall(function() core_camera.setFOV(0, f) end)
end

local function camLook(px, py, pz, dir)
  commands.setFreeCamera()
  local q = quatFromDir(dir:normalized(), vec3(0, 0, 1))
  core_camera.setPosRot(0, px, py, pz, q.x, q.y, q.z, q.w)
end

local function camAt(s)
  local b, p = math.rad(s[5]), math.rad(s[6])
  local t = th(s[2], s[3]) or s[4]
  local z = math.max(s[4], t) + 1.45
  camLook(s[2], s[3], z, vec3(math.sin(b) * math.cos(p), math.cos(b) * math.cos(p), -math.sin(p)))
end

local prev = nil
local KEYS = {"AudioMasterVol", "fpsLimitBackgroundEnabled", "fpsLimitEnabled"}
local function testSettings(on)
  if on and not prev then
    prev = {}
    for _, k in ipairs(KEYS) do prev[k] = settings.getValue(k) end
    settings.setValue("AudioMasterVol", 0)
    settings.setValue("fpsLimitBackgroundEnabled", false)
    settings.setValue("fpsLimitEnabled", false)
  elseif not on and prev then
    for _, k in ipairs(KEYS) do if prev[k] ~= nil then settings.setValue(k, prev[k]) end end
    prev = nil
  end
end
local function limit30(on) settings.setValue("fpsLimitBackgroundEnabled", on) end

local function shot(name)
  require("screenshot").createScreenshotTracked({filename = OUT .. name, writeJPG = true, superSampling = 1})
end

-- tufts ------------------------------------------------------------------------------------------------
local tufts = nil   -- {x, y, z, name}
local function collectTufts()
  tufts = {}
  local names = {}
  local forest = scenetree.findObject("theForest")
  if not forest then add("tufts: no theForest") return end
  local all = forest:getData():getItems()
  local nAll = #all
  for i = 1, nAll do
    local it = all[i]
    local nm = it:getData():getName()
    names[nm] = (names[nm] or 0) + 1
    if nm:sub(1, 5) == "edge_" then   -- v3: edge_tuft_*, edge_tall_*, edge_lawn_*
      local p = it:getPosition()
      tufts[#tufts + 1] = {p.x, p.y, p.z, nm}
    end
  end
  add(string.format("forest items: %d, tufts: %d", nAll, #tufts))
  local list = {}
  for nm, c in pairs(names) do if nm:lower():find("tuft") or nm:lower():find("edge") then list[#list + 1] = nm .. "=" .. c end end
  table.sort(list); add("tuft/edge item types: " .. table.concat(list, ", "))
end

local DOWN = vec3(0, 0, -1)
local function surface(x, y)  -- static collision top (roads, kerbs, terrain mesh) from 3 m above the terrain
  local t = th(x, y) or 0
  local top = t + 3
  local d = castRayStatic(vec3(x, y, top), DOWN, 6)
  local s = (d and d < 6) and (top - d) or nil
  return t, s
end
local function onMesh(x, y)  -- a static mesh (road, pavement) lies over the terrain here
  local t, s = surface(x, y)
  return s ~= nil and s > t + 0.04, t, s
end

local function analyseSpot(s, radius)
  if not tufts then collectTufts() end
  local n, on, float, sunk, dist = 0, 0, 0, 0, {}
  local hist = {0, 0, 0, 0, 0, 0}   -- edge distance: <0.25, <0.5, <1, <2, <4, >=4 m
  local dz = {}
  local byKind = {}
  for _, tf in ipairs(tufts) do
    local dx, dy = tf[1] - s[2], tf[2] - s[3]
    if dx * dx + dy * dy < radius * radius then
      n = n + 1
      local m, t, sf = onMesh(tf[1], tf[2])
      local ground = (m and sf) or t
      local h = tf[3] - ground
      dz[#dz + 1] = h
      if m then on = on + 1 end
      if h > 0.08 then float = float + 1 elseif h < -0.08 then sunk = sunk + 1 end
      local found = nil
      for _, r in ipairs({0.25, 0.5, 1, 2, 4}) do
        for a = 0, 11 do
          local ang = a * math.pi / 6
          if onMesh(tf[1] + r * math.cos(ang), tf[2] + r * math.sin(ang)) then found = r break end
        end
        if found then break end
      end
      local idx = found == 0.25 and 1 or found == 0.5 and 2 or found == 1 and 3 or found == 2 and 4 or found == 4 and 5 or 6
      hist[idx] = hist[idx] + 1
      local kind = tf[4]:match("^edge_(%a+)_") or "?"
      byKind[kind] = byKind[kind] or {0, 0, 0, 0, 0, 0}
      byKind[kind][idx] = byKind[kind][idx] + 1
    end
  end
  table.sort(dz)
  local med = #dz > 0 and dz[math.floor(#dz / 2) + 1] or 0
  add(string.format("tufts %s r=%dm: %d, on a mesh (asphalt/kerb) %d, floating >8cm %d, sunk >8cm %d, dz min %.2f med %.2f max %.2f; " ..
    "asphalt within 0.25m %d, 0.5m %d, 1m %d, 2m %d, 4m %d, farther %d",
    s[1], radius, n, on, float, sunk, dz[1] or 0, med, dz[#dz] or 0, hist[1], hist[2], hist[3], hist[4], hist[5], hist[6]))
  for kind, hk in pairs(byKind) do
    add(string.format("  %s %s: asphalt within 0.25m %d, 0.5m %d, 1m %d, 2m %d, 4m %d, farther %d",
      s[1], kind, hk[1], hk[2], hk[3], hk[4], hk[5], hk[6]))
  end
end

-- close view of the tuft nearest to a point ~7 m ahead of the spot camera
local function closeCam(s)
  if not tufts then collectTufts() end
  local b = math.rad(s[5])
  local ax, ay = s[2] + 7 * math.sin(b), s[3] + 7 * math.cos(b)
  local best, bd = nil, 1e9
  for _, tf in ipairs(tufts) do
    local d = (tf[1] - ax) ^ 2 + (tf[2] - ay) ^ 2
    if d < bd then best, bd = tf, d end
  end
  if not best or bd > 30 * 30 then add("close " .. s[1] .. ": no tuft near") return false end
  -- camera 2.2 m from the tuft, on the side of the spot camera, 0.9 m above the ground
  local vx, vy = s[2] - best[1], s[3] - best[2]
  local l = math.sqrt(vx * vx + vy * vy); if l < 0.01 then vx, vy, l = 0, -1, 1 end
  local cx, cy = best[1] + vx / l * 2.2, best[2] + vy / l * 2.2
  local _, t, sf = onMesh(cx, cy)
  local cz = math.max(t or best[3], sf or -1e9) + 0.9
  camLook(cx, cy, cz, vec3(best[1] - cx, best[2] - cy, best[3] + 0.15 - cz))
  add(string.format("close %s: tuft %s at %.1f %.1f %.2f (%.1f m from the aim point)", s[1], best[4], best[1], best[2], best[3], math.sqrt(bd)))
  return true
end

-- job queue ---------------------------------------------------------------------------------------------
local queue, started, waitT, step, acc, n, worldReady, sinceReady = nil, false, 0, 0, 0, 0, false, 0

local function build()
  queue = {}
  local function q(j) queue[#queue + 1] = j end
  q({kind = "setup"})
  for _, s in ipairs(SPOTS) do q({kind = "warm", s = s}) end          -- round 1: let the textures stream in
  for _, s in ipairs(SPOTS) do q({kind = "spot", s = s}) end          -- round 2: FPS (no limit) + photo (30 fps limit)
  q({kind = "fn", f = function()
    for _, s in ipairs(SPOTS) do if ZOOM[s[1]] or s[1] == "4_magliaso" then analyseSpot(s, 40) end end
    flush()
  end})
  for _, s in ipairs(SPOTS) do if ZOOM[s[1]] then q({kind = "close", s = s}) end end
  q({kind = "done"})
end

local function startRun()
  if not FS:directoryExists(OUT) then FS:directoryCreate(OUT, true) end
  report = {"MagliasinaNG verge_grass v3 test " .. os.date("%Y-%m-%d %H:%M:%S") .. "  game " .. tostring(beamng_versiond or "?")}
  add("level: " .. tostring(getMissionFilename and getMissionFilename() or "?"))
  add("grass_edge cover: " .. tostring(scenetree.findObject("grass_edge") ~= nil))
  build()
end

local function onUpdate(dtReal)
  local dt = dtReal or 0
  if not started then
    if worldReady then
      sinceReady = sinceReady + dt
      if sinceReady > 25 then started = true; startRun() end
    end
    return
  end
  if not queue then return end
  local job = queue[1]
  if not job then queue = nil return end

  if job.kind == "setup" then
    testSettings(true)
    pcall(function() guihooks.trigger('ChangeState', {state = 'play'}) end)
    if ui_visibility then ui_visibility.set(false) else extensions.load("ui_visibility"); if ui_visibility then ui_visibility.set(false) end end
    pcall(function() baseFov = core_camera.getFovDeg() end)
    add("base fov: " .. tostring(baseFov))
    table.remove(queue, 1); waitT = 5; step = -1; return
  end
  if step == -1 then waitT = waitT - dt; if waitT <= 0 then step = 0 end; return end

  if job.kind == "fn" then job.f(); table.remove(queue, 1); return end
  if job.kind == "done" then
    if baseFov then setFov(baseFov) end
    testSettings(false)
    if ui_visibility then ui_visibility.set(true) end
    add("done")
    flush()
    writeFile(OUT .. "done.txt", os.date("%Y-%m-%d %H:%M:%S"))
    queue = nil; return
  end

  if job.kind == "warm" then
    if step == 0 then camAt(job.s); step, waitT = 1, SETTLE_WARM; return end
    waitT = waitT - dt
    if waitT <= 0 then table.remove(queue, 1); step = 0 end
    return
  end

  if job.kind == "close" then
    if step == 0 then
      if baseFov then setFov(baseFov) end
      if closeCam(job.s) then step, waitT = 1, 6 else table.remove(queue, 1) end
      return
    end
    waitT = waitT - dt
    if step == 1 and waitT <= 0 then limit30(true); step, waitT = 2, 1.5
    elseif step == 2 and waitT <= 0 then shot("vicino_" .. job.s[1]); step, waitT = 3, 2.5
    elseif step == 3 and waitT <= 0 then limit30(false); table.remove(queue, 1); step = 0 end
    return
  end

  -- spot: settle, measure FPS without limit, photo with the 30 fps background limit, zoom
  if step == 0 then if baseFov then setFov(baseFov) end; camAt(job.s); step, waitT, acc, n = 1, SETTLE, 0, 0; return end
  waitT = waitT - dt
  if step == 1 then
    if waitT <= 0 then step, waitT = 2, MEASURE end
  elseif step == 2 then
    if dt > 0 then acc, n = acc + dt, n + 1 end
    if waitT <= 0 then
      add(string.format("fps %s %.1f", job.s[1], n > 0 and n / acc or 0)); flush()
      limit30(true); step, waitT = 3, 1.5
    end
  elseif step == 3 then
    if waitT <= 0 then shot("v3_" .. job.s[1]); step, waitT = 4, 2.5 end
  elseif step == 4 then
    if waitT <= 0 then
      if ZOOM[job.s[1]] then setFov(ZOOM_FOV); step, waitT = 5, 4 else limit30(false); table.remove(queue, 1); step = 0 end
    end
  elseif step == 5 then
    if waitT <= 0 then shot("zoom_" .. job.s[1]); step, waitT = 6, 2.5 end
  elseif step == 6 then
    if waitT <= 0 then setFov(baseFov or 65); limit30(false); table.remove(queue, 1); step = 0 end
  end
end

M.onUpdate = onUpdate
M.onWorldReadyState = function(state)
  if state == 2 and not worldReady then
    worldReady = true
    if not FS:directoryExists(OUT) then FS:directoryCreate(OUT, true) end
    writeFile(OUT .. "loaded.txt", os.date("%Y-%m-%d %H:%M:%S"))
  end
end
M.onExtensionLoaded = function() log("I", "mngverge3", "loaded") end
M.onExtensionUnloaded = function() testSettings(false) end
return M
