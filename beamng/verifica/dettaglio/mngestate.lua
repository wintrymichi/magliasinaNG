-- MagliasinaNG test (2026-12-12, thread "Aumentare molto il dettaglio"): summer meadows + summer light, live in the game,
-- nothing saved into the level. Console (GE Lua):  extensions.load("mngestate")  then  mngestate.run()
-- Writes screenshots/mngestate/<variant>_<spot>.jpg and screenshots/mngestate/report.txt (FPS per spot and variant).
-- Variants: A = as shipped (v3.1.2), B = summer meadows (tall grass + spring flowers), C = B + summer sky.
local M = {}

local SPOTS = {  -- x, y, road z, bearing (deg from north, clockwise): AI road nodes with meadows on both sides
  {"1_prato_ovest",   -1431,  562, 575.7,   89},
  {"2_prato_nord",     -266, 4292, 703.7,    9},
  {"3_prato_sudovest",-2561, 2119, 549.1,  177},
  {"4_magliaso",       1183, -725, 314.2,  -58},
  {"5_prato_alto",    -1318, 3810, 769.9,  -87},
  {"6_piana_tresa",   -1473,-1738, 310.8,  135},
}
local REPLACE = {"grass_close", "grass_mid", "grass_far", "flowers"}
local F = "/assets/materials/foliage"
local MATS = {
  mng_seeded_01 = {F .. "/grass/t_seeded_grass_01/t_seeded_grass_01", 50},
  mng_seeded_03 = {F .. "/grass/t_seeded_grass_03/t_seeded_grass_03", 90},
  mng_spring = {F .. "/groundcover/t_forest_vegetation/t_undergrowth_01", 80},
}
local WIND = {windGustFrequency = 0.1, windGustLength = 0.5, windGustStrength = 0.2, windTurbulenceFrequency = 0.6,
              windTurbulenceStrength = 0.1}

local function T(layer, uvs, p, smin, smax, cmin, cmax, crad, wind)
  return {layer = layer, invertLayer = false, probability = p, shapeFilename = "", billboardUVs = uvs, sizeMin = smin,
          sizeMax = smax, sizeExponent = 1, windScale = wind or 0.15, maxSlope = 45, minElevation = -1000,
          maxElevation = 5000, minClumpCount = cmin, maxClumpCount = cmax, clumpExponent = 1, clumpRadius = crad}
end
local FULL = {0, 0, 1, 1}
local SHORT_TOP, SHORT_BOTTOM = {0, 0.0078125, 1, 0.464844}, {0, 0.505125, 1, 0.472656}
local SHORT_HALF_R = {0.496094, 0.515625, 0.503906, 0.484375}
local LONG_TOP, LONG_BOTTOM, LONG_HALF = {0, 0, 1, 0.491806}, {0, 0.511718, 1, 0.488282}, {0.5, 0.519531, 0.5, 0.480469}
local BUTTER_A, BUTTER_B = {0.808594, 0.398437, 0.191406, 0.226561}, {0.644531, 0.402345, 0.203124, 0.218749}
local DAISY_A, DAISY_B = {0, 0.359375, 0.199218, 0.222655}, {0.199219, 0.359376, 0.140625, 0.128906}
local PURPLE_A, PURPLE_B = {0.5, 0, 0.132811, 0.128905}, {0.359375, 0, 0.140626, 0.136718}
local WEED = {0.359375, 0.128906, 0.269531, 0.242187}
local IT_FLOWERS = {{0.391768, 0.386836, 0.150037, 0.226648}, {0.542877, 0.323836, 0.092376, 0.288212},
  {0.906522, 0.262987, 0.093478, 0.351979}, {0.635661, 0.330551, 0.272889, 0.279477},
  {0.219938, 0.352744, 0.167908, 0.258597}, {0, 0.229238, 0.390785, 0.37884},
  {0.742843, 0.624264, 0.257157, 0.371297}, {0, 0, 0.431691, 0.215004}}

-- name, material, radius, dissolve, grid, max elements, seed, types (at most 8 each)
local COVERS = {
  {"mng_short", "mp_gc_grass_short", 50, 30, 8, 200000, 4, {
    T("Grass", SHORT_TOP, 0.9, 0.22, 0.40, 2, 6, 1.0), T("Grass", SHORT_BOTTOM, 0.5, 0.22, 0.40, 2, 4, 0.4),
    T("Grass", SHORT_HALF_R, 0.5, 0.30, 0.50, 3, 6, 0.5, 0.2),
    T("GardenGrass", SHORT_TOP, 0.8, 0.10, 0.18, 2, 6, 0.6), T("GardenGrass", SHORT_BOTTOM, 0.5, 0.10, 0.18, 2, 4, 0.4)}},
  {"mng_tall_close", "mng_seeded_03", 50, 30, 8, 120000, 6, {
    T("Grass", FULL, 1.0, 0.60, 1.00, 4, 8, 1.2, 0.2)}},
  {"mng_tall_mid", "mng_seeded_01", 120, 80, 8, 150000, 9, {
    T("Grass", FULL, 0.8, 0.50, 0.80, 6, 10, 3.0, 0.2)}},
  {"mng_long", "mp_gc_grass_long", 120, 80, 8, 180000, 5, {
    T("Grass", LONG_TOP, 1.0, 0.45, 0.80, 2, 4, 2.0), T("Grass", LONG_BOTTOM, 0.6, 0.45, 0.80, 2, 4, 2.0),
    T("Grass", LONG_HALF, 0.4, 0.60, 0.90, 2, 3, 2.0)}},
  {"mng_spring", "mng_spring", 60, 40, 4, 60000, 12, {
    T("Grass", BUTTER_A, 1.0, 0.35, 0.50, 2, 4, 0.5, 0.2), T("Grass", BUTTER_B, 0.6, 0.35, 0.50, 2, 4, 0.5, 0.2),
    T("Grass", DAISY_A, 0.8, 0.40, 0.60, 2, 5, 0.5), T("Grass", DAISY_B, 1.0, 0.25, 0.40, 2, 4, 0.5),
    T("Grass", PURPLE_A, 0.5, 0.30, 0.50, 2, 4, 0.5), T("Grass", PURPLE_B, 0.5, 0.25, 0.45, 2, 4, 0.5),
    T("Grass", WEED, 0.4, 0.50, 0.70, 2, 4, 0.2), T("GardenGrass", DAISY_B, 0.3, 0.10, 0.16, 2, 5, 0.4)}},
}
do  -- Italy's flower atlas at its full share (v3.1.2 used half: an autumn hay meadow)
  local P = {1, 1, 0.5, 0.5, 0.8, 0.06, 0.06, 0.1}
  local t = {}
  for i, uv in ipairs(IT_FLOWERS) do t[i] = T("Grass", uv, P[i], 0.15, 0.28, 2, 4, 0.25, 0.2) end
  table.insert(COVERS, {"mng_flowers", "mp_gc_flowers", 50, 30, 3, 60000, 10, t})
end

local saved, made, parentName, skySaved = {}, {}, nil, nil
local MATFILE = "/temp/mngestate/mngestate.materials.json"

local function loadMaterials()
  local d = {}
  for name, m in pairs(MATS) do
    d[name] = {name = name, mapTo = name, class = "Material", version = 1.5, alphaTest = true, alphaRef = m[2],
      doubleSided = true, subSurface = true, subSurfaceIntensity = 1, invertBackFaceNormals = true,
      Stages = {{baseColorMap = m[1] .. "_b.color.png", opacityMap = m[1] .. "_o.data.png",
        normalMap = m[1] .. "_nm.normal.png", roughnessMap = m[1] .. "_r.data.png",
        ambientOcclusionMap = m[1] .. "_ao.data.png"}, {}, {}, {}}}
  end
  if not FS:directoryExists("/temp/mngestate") then FS:directoryCreate("/temp/mngestate", true) end
  writeFile(MATFILE, jsonEncode(d))
  loadJsonMaterialsFile(MATFILE)
end

local function meadows(on)
  if on then
    if #made > 0 then return end
    loadMaterials()
    for _, n in ipairs(REPLACE) do
      local o = scenetree.findObject(n)
      if o then
        local g = o:getGroup()
        parentName = parentName or (g and g:getName())
        saved[#saved + 1] = "[" .. o:serialize(true, -1) .. "]"
        o:delete()
      end
    end
    for _, c in ipairs(COVERS) do
      local o = {name = c[1], class = "GroundCover", __parent = parentName, position = {0, 0, 0}, material = c[2],
        radius = c[3], dissolveRadius = c[4], gridSize = c[5], zOffset = 0, seed = c[7], maxElements = c[6],
        maxBillboardTiltAngle = 40, shapeCullRadius = c[3] * 0.9, shapesCastShadows = false, Types = c[8]}
      for k, v in pairs(WIND) do o[k] = v end
      Sim.deserializeObjectsFromText("[" .. jsonEncode(o) .. "]", true, true)
      local x = scenetree.findObject(c[1])
      if x then made[#made + 1] = x:getId() end
    end
    log("I", "mngestate", string.format("meadows on: %d covers made, %d replaced, parent %s", #made, #saved, tostring(parentName)))
  else
    for _, id in ipairs(made) do local o = scenetree.findObjectById(id); if o then o:delete() end end
    made = {}
    for _, s in ipairs(saved) do Sim.deserializeObjectsFromText(s, true, true) end
    saved = {}
  end
end

local SKY = {  -- object, field, summer value
  {"clouds", "coverage", "0.35"}, {"clouds", "exposure", "1.6"},
  {"tod", "day", "172"},
  {"sunsky", "sunScale", "1 0.92 0.82 1"}, {"sunsky", "ambientScale", "0.95 0.93 0.9 1"},
  {"theLevelInfo", "fogDensity", "8e-05"},
}
local function summerSky(on)
  if on then
    skySaved = {}
    for _, s in ipairs(SKY) do
      local o = scenetree.findObject(s[1])
      if o then
        skySaved[#skySaved + 1] = {s[1], s[2], o:getField(s[2], 0)}
        o:setField(s[2], 0, s[3]); if o.postApply then o:postApply() end
      end
    end
  elseif skySaved then
    for _, s in ipairs(skySaved) do
      local o = scenetree.findObject(s[1])
      if o then o:setField(s[2], 0, s[3]); if o.postApply then o:postApply() end end
    end
    skySaved = nil
  end
  local tod = core_environment.getTimeOfDay()
  if tod then core_environment.setTimeOfDay(tod) end   -- recompute the sun for the new day of year
end

local VARIANTS = {{"A_ora", false, false}, {"B_prati", true, false}, {"C_estate", true, true}}
local queue, wait, step, report, fpsAcc, fpsN = nil, 0, 0, {}, 0, 0
local SETTLE, MEASURE = 8.0, 5.0

local function camAt(s)
  commands.setFreeCamera()
  local b = math.rad(s[5])
  local th = core_terrain and core_terrain.getTerrainHeight and core_terrain.getTerrainHeight(vec3(s[2], s[3], 0)) or s[4]
  local z = math.max(s[4], th or s[4]) + 1.45
  local pitch = math.rad(4)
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

local function run()
  testSettings(true)
  if not FS:directoryExists("screenshots/mngestate") then FS:directoryCreate("screenshots/mngestate", true) end
  report = {"MagliasinaNG summer test " .. os.date("%Y-%m-%d %H:%M:%S"), "variant spot fps"}
  queue = {}
  for _, v in ipairs(VARIANTS) do
    queue[#queue + 1] = {kind = "variant", v = v}
    for _, s in ipairs(SPOTS) do queue[#queue + 1] = {kind = "spot", v = v, s = s} end
  end
  queue[#queue + 1] = {kind = "done"}
  step, wait = 0, 0
  return #queue
end

local function onUpdate(dtReal, dtSim, dtRaw)
  if not queue then return end
  local dt = dtReal or 0
  local job = queue[1]
  if not job then queue = nil return end
  if job.kind == "variant" then
    meadows(job.v[2]); summerSky(job.v[3])
    report[#report + 1] = "# " .. job.v[1]
    table.remove(queue, 1); return
  elseif job.kind == "done" then
    meadows(false); summerSky(false); testSettings(false)
    writeFile("screenshots/mngestate/report.txt", table.concat(report, "\n") .. "\n")
    if FS:fileExists(MATFILE) then FS:removeFile(MATFILE) end
    log("I", "mngestate", "done")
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
      report[#report + 1] = string.format("%s %s %.1f", job.v[1], job.s[1], fps)
      require("screenshot").createScreenshotTracked({filename = "screenshots/mngestate/" .. job.v[1] .. "_" .. job.s[1],
        writeJPG = true, superSampling = 1})
      step, wait = 3, 2.0
    end
  elseif step == 3 then
    if wait <= 0 then table.remove(queue, 1); step = 0 end
  end
end

M.run = run
M.onUpdate = onUpdate
M.meadows, M.summerSky = meadows, summerSky
M.onExtensionUnloaded = function() if #made > 0 then meadows(false) end; summerSky(false); testSettings(false) end
return M
