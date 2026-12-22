-- MagliasinaNG in-game test of the patched v3.1.2 nightly (summer + asphalt + LOD), 2026-12-12, thread "Aumentare molto
-- il dettaglio". Console (GE Lua):  extensions.load("mngv32")  then  mngv32.run()
-- Writes screenshots/mngv32/<spot>.jpg and screenshots/mngv32/report.txt: FPS per spot (same 6 spots and camera as the
-- summer test, so they compare with A_ora/C_estate), asphalt and aerial shots, and raycasts onto the skin's collision mesh.
local M = {}

local SPOTS = {  -- name, x, y, road z, bearing (deg from north, clockwise), pitch down (deg), height over ground
  {"1_prato_ovest",   -1431,  562, 575.7,   89, 4, 1.45},
  {"2_prato_nord",     -266, 4292, 703.7,    9, 4, 1.45},
  {"3_prato_sudovest",-2561, 2119, 549.1,  177, 4, 1.45},
  {"4_magliaso",       1183, -725, 314.2,  -58, 4, 1.45},
  {"5_prato_alto",    -1318, 3810, 769.9,  -87, 4, 1.45},
  {"6_piana_tresa",   -1473,-1738, 310.8,  135, 4, 1.45},
  {"7_asfalto_magliaso", 1183, -725, 314.2, -58, 14, 1.45},
  {"8_asfalto_prato_ovest", -1431, 562, 575.7, 89, 14, 1.45},
  {"9_aereo_magliaso",  1500, -1500, 314.2, -30, 12, 250},
  {"10_aereo_pura",      300, -1600, 300.0, -10, 10, 400},
}
-- points on the skin's collision mesh (centres of 25-40 deg triangles of 10 random skin tiles), expected z
local SKIN = {{-175.5,-1774.14,391.14},{-397.47,3902.68,639.38},{2371.48,6685.82,898.19},{435.96,-374.53,321.72},
  {3411.44,4443.82,470.03},{3513.44,5832.91,400.87},{1348.5,-3025.07,297.16},{-6125.27,649.1,407.22},
  {1381.08,6618.82,856.95},{-29.57,1518.86,542.02}}

local queue, wait, step, report, fpsAcc, fpsN = nil, 0, 0, {}, 0, 0
local SETTLE, MEASURE = 12.0, 5.0

local function th(x, y)
  return core_terrain and core_terrain.getTerrainHeight and core_terrain.getTerrainHeight(vec3(x, y, 0)) or nil
end

local function camAt(s)
  commands.setFreeCamera()
  local b = math.rad(s[5])
  local g = th(s[2], s[3]) or s[4]
  local z = (s[7] > 10 and g or math.max(s[4], g)) + s[7]
  local pitch = math.rad(s[6])
  local dir = vec3(math.sin(b) * math.cos(pitch), math.cos(b) * math.cos(pitch), -math.sin(pitch))
  local q = quatFromDir(dir, vec3(0, 0, 1))
  core_camera.setPosRot(0, s[2], s[3], z, q.x, q.y, q.z, q.w)
end

local prevSettings = nil
local KEYS = {"AudioMasterVol", "fpsLimitBackgroundEnabled", "fpsLimitEnabled"}
local function testSettings(on)
  if on then
    prevSettings = {}
    for _, k in ipairs(KEYS) do prevSettings[k] = settings.getValue(k) end
    settings.setValue("AudioMasterVol", 0)                 -- michi: audio off in every test
    settings.setValue("fpsLimitBackgroundEnabled", false)  -- FPS are measured: no 30 fps cap while unfocused
    settings.setValue("fpsLimitEnabled", false)
  elseif prevSettings then
    for _, k in ipairs(KEYS) do if prevSettings[k] ~= nil then settings.setValue(k, prevSettings[k]) end end
    prevSettings = nil
  end
end

local function ray(a, b, render)
  local ok, hit = pcall(Engine.castRay, a, b, false, render)
  if ok and hit and hit.pt then return hit.pt.z, hit.object and hit.object.getName and hit.object:getName() or "" end
  return nil, ok and "" or tostring(hit)
end

local function skinRays()
  report[#report + 1] = "# skin collision: x y expected_z terrain_z collision_hit_z render_hit_z"
  for _, p in ipairs(SKIN) do
    local a, b = vec3(p[1], p[2], p[3] + 3), vec3(p[1], p[2], p[3] - 20)
    local zc = ray(a, b, false)
    local zr = ray(a, b, true)
    local okc, zs = pcall(castRayStatic, a, vec3(0, 0, -1), 23)
    report[#report + 1] = string.format("%.1f %.1f %.2f %s %s %s static=%s", p[1], p[2], p[3], tostring(th(p[1], p[2])),
      tostring(zc), tostring(zr), okc and tostring(zs and (p[3] + 3 - zs)) or ("err " .. tostring(zs)))
  end
end

local function run()
  testSettings(true)
  if not FS:directoryExists("screenshots/mngv32") then FS:directoryCreate("screenshots/mngv32", true) end
  report = {"MagliasinaNG v3.2 patch test " .. os.date("%Y-%m-%d %H:%M:%S"), "spot fps"}
  skinRays()
  report[#report + 1] = "# spots"
  queue = {}
  for _, s in ipairs(SPOTS) do queue[#queue + 1] = {kind = "spot", s = s} end
  queue[#queue + 1] = {kind = "done"}
  step, wait = 0, 0
  return #queue
end

local function onUpdate(dtReal)
  if not queue then return end
  local dt = dtReal or 0
  local job = queue[1]
  if not job then queue = nil return end
  if job.kind == "done" then
    testSettings(false)
    writeFile("screenshots/mngv32/report.txt", table.concat(report, "\n") .. "\n")
    log("I", "mngv32", "done")
    queue = nil; return
  end
  if step == 0 then camAt(job.s); step, wait, fpsAcc, fpsN = 1, SETTLE, 0, 0; return end
  wait = wait - dt
  if step == 1 then
    if wait <= 0 then step, wait = 2, MEASURE end
  elseif step == 2 then
    if dt > 0 then fpsAcc, fpsN = fpsAcc + dt, fpsN + 1 end
    if wait <= 0 then
      local fps = fpsN > 0 and fpsN / fpsAcc or 0
      report[#report + 1] = string.format("%s %.1f", job.s[1], fps)
      require("screenshot").createScreenshotTracked({filename = "screenshots/mngv32/" .. job.s[1],
        writeJPG = true, superSampling = 1})
      step, wait = 3, 2.0
    end
  elseif step == 3 then
    if wait <= 0 then table.remove(queue, 1); step = 0 end
  end
end

M.run = run
M.onUpdate = onUpdate
M.skinRays = skinRays
M.onExtensionUnloaded = function() testSettings(false) end
return M
