-- MagliasinaNG test 2026-12-12 (thread "Aumentare molto il dettaglio"): nicer grass at the road edge, live in the game.
-- Console (GE Lua):  extensions.load("mngverge")  then  mngverge.run()
-- Writes screenshots/mngverge/<variant>_<spot>.jpg and screenshots/mngverge/report.txt.
-- A = as installed; B = calmer terrain grass (finer detail, less contrast); C = B + short real grass on the verge layers.
local M = {}

local SPOTS = {  -- name, x, y, road z, bearing, pitch down
  {"1_prato_ovest",   -1431,  562, 575.7,   89, 4},
  {"8_bordo_prato_ovest", -1431, 562, 575.7, 89, 14},
  {"3_prato_sudovest",-2561, 2119, 549.1,  177, 8},
  {"4_magliaso",       1183, -725, 314.2,  -58, 8},
  {"6_piana_tresa",   -1473,-1738, 310.8,  135, 8},
  {"7_bordo_magliaso", 1183, -725, 314.2,  -58, 20},
  {"5_prato_alto",    -1318, 3810, 769.9,  -87, 8},
}
local MATS = {"Grass", "GrassVerge", "GardenGrass", "GardenGrassVerge"}
local CALM = {  -- field, value
  {"baseColorDetailTexSize", "2.5"}, {"normalDetailTexSize", "2.5"}, {"roughnessDetailTexSize", "2.5"},
  {"aoDetailTexSize", "2.5"}, {"heightDetailTexSize", "2.5"},
  {"baseColorDetailStrength", "0.22 0.1"}, {"normalDetailStrength", "0.55 0.25"}, {"aoDetailStrength", "0.45 0.15"},
  {"baseColorMacroStrength", "0.4 0.25"}, {"normalMacroStrength", "0.3 0.2"},
}
local WIND = {windGustFrequency = 0.1, windGustLength = 0.5, windGustStrength = 0.2, windTurbulenceFrequency = 0.6,
              windTurbulenceStrength = 0.1}
local function T(layer, uvs, p, smin, smax, cmin, cmax, crad)
  return {layer = layer, invertLayer = false, probability = p, shapeFilename = "", billboardUVs = uvs, sizeMin = smin,
          sizeMax = smax, sizeExponent = 1, windScale = 0.1, maxSlope = 45, minElevation = -1000,
          maxElevation = 5000, minClumpCount = cmin, maxClumpCount = cmax, clumpExponent = 1, clumpRadius = crad}
end
local SHORT_TOP, SHORT_BOTTOM = {0, 0.0078125, 1, 0.464844}, {0, 0.505125, 1, 0.472656}
local VERGE = {name = "mng_verge", class = "GroundCover", position = {0, 0, 0}, material = "mp_gc_grass_short",
  radius = 45, dissolveRadius = 28, gridSize = 8, zOffset = 0, seed = 21, maxElements = 160000,
  maxBillboardTiltAngle = 40, shapeCullRadius = 40, shapesCastShadows = false, Types = {
    T("GrassVerge", SHORT_TOP, 1.0, 0.12, 0.28, 3, 7, 0.6), T("GrassVerge", SHORT_BOTTOM, 0.7, 0.12, 0.28, 2, 5, 0.5),
    T("GardenGrassVerge", SHORT_TOP, 0.8, 0.08, 0.16, 3, 6, 0.5), T("GardenGrassVerge", SHORT_BOTTOM, 0.5, 0.08, 0.16, 2, 4, 0.4)}}
for k, v in pairs(WIND) do VERGE[k] = v end

local savedMat, vergeId = nil, nil
local function terrainBlock()
  local tb = scenetree.findObject("theTerrain")
  if tb then return tb end
  for _, n in ipairs(scenetree.findClassObjects("TerrainBlock") or {}) do return scenetree.findObject(n) end
end
local function refreshTerrain()
  local tb = terrainBlock()
  if tb then for i = 0, tb:getMaterialCount() - 1 do tb:updateMaterial(i, tb:getMaterialName(i)) end end
end
local function calm(on)
  if on then
    savedMat = {}
    for _, n in ipairs(MATS) do
      local m = TerrainMaterial.findOrCreate(n)
      if m then
        savedMat[n] = {}
        for _, f in ipairs(CALM) do savedMat[n][f[1]] = m:getField(f[1], 0); m:setField(f[1], 0, f[2]) end
      end
    end
  elseif savedMat then
    for n, fs in pairs(savedMat) do
      local m = TerrainMaterial.findOrCreate(n)
      for f, v in pairs(fs) do m:setField(f, 0, v) end
    end
    savedMat = nil
  end
  refreshTerrain()
end
local function verge(on)
  if on and not vergeId then
    local ref = scenetree.findObject("grass_close")
    local g = ref and ref:getGroup()
    VERGE.__parent = g and g:getName() or nil
    Sim.deserializeObjectsFromText("[" .. jsonEncode(VERGE) .. "]", true, true)
    local o = scenetree.findObject("mng_verge"); vergeId = o and o:getId()
  elseif not on and vergeId then
    local o = scenetree.findObjectById(vergeId); if o then o:delete() end
    vergeId = nil
  end
end

local function camAt(s)
  commands.setFreeCamera()
  local b = math.rad(s[5])
  local th = core_terrain and core_terrain.getTerrainHeight and core_terrain.getTerrainHeight(vec3(s[2], s[3], 0)) or s[4]
  local z = math.max(s[4], th or s[4]) + 1.45
  local p = math.rad(s[6])
  local q = quatFromDir(vec3(math.sin(b) * math.cos(p), math.cos(b) * math.cos(p), -math.sin(p)), vec3(0, 0, 1))
  core_camera.setPosRot(0, s[2], s[3], z, q.x, q.y, q.z, q.w)
end

local prev = nil
local KEYS = {"AudioMasterVol", "fpsLimitBackgroundEnabled", "fpsLimitEnabled"}
local function testSettings(on)
  if on then
    prev = {}
    for _, k in ipairs(KEYS) do prev[k] = settings.getValue(k) end
    settings.setValue("AudioMasterVol", 0)
    settings.setValue("fpsLimitBackgroundEnabled", false)
    settings.setValue("fpsLimitEnabled", false)
  elseif prev then
    for _, k in ipairs(KEYS) do if prev[k] ~= nil then settings.setValue(k, prev[k]) end end
    prev = nil
  end
end

local VARIANTS = {{"D_bordo", false, false}}   -- the test mod (season B + verge_grass) as loaded, nothing changed live
local queue, wait, step, report, acc, n = nil, 0, 0, {}, 0, 0
local SETTLE, MEASURE = 8.0, 4.0

local function run()
  testSettings(true)
  if not FS:directoryExists("screenshots/mngverge") then FS:directoryCreate("screenshots/mngverge", true) end
  report = {"MagliasinaNG verge grass test " .. os.date("%Y-%m-%d %H:%M:%S"), "grass_edge cover: " .. tostring(scenetree.findObject("grass_edge") ~= nil)}
  local found = FS:findFiles("/assets/materials/terrain", "*_b.png", -1, false, false) or {}
  report[#report + 1] = "# terrain detail textures in the game: " .. #found
  for _, f in ipairs(found) do report[#report + 1] = f end
  queue = {}
  for _, v in ipairs(VARIANTS) do
    queue[#queue + 1] = {kind = "variant", v = v}
    for _, s in ipairs(SPOTS) do queue[#queue + 1] = {kind = "spot", v = v, s = s} end
  end
  queue[#queue + 1] = {kind = "done"}
  step, wait = 0, 0
  return #queue
end

local function onUpdate(dtReal)
  if not queue then return end
  local dt = dtReal or 0
  local job = queue[1]
  if not job then queue = nil return end
  if job.kind == "variant" then
    calm(job.v[2]); verge(job.v[3])
    report[#report + 1] = "# " .. job.v[1]
    table.remove(queue, 1); return
  elseif job.kind == "done" then
    calm(false); verge(false); testSettings(false)
    writeFile("screenshots/mngverge/report.txt", table.concat(report, "\n") .. "\n")
    log("I", "mngverge", "done")
    queue = nil; return
  end
  if step == 0 then camAt(job.s); step, wait, acc, n = 1, SETTLE, 0, 0; return end
  wait = wait - dt
  if step == 1 then
    if wait <= 0 then step, wait = 2, MEASURE end
  elseif step == 2 then
    if dt > 0 then acc, n = acc + dt, n + 1 end
    if wait <= 0 then
      report[#report + 1] = string.format("%s %s %.1f", job.v[1], job.s[1], n > 0 and n / acc or 0)
      require("screenshot").createScreenshotTracked({filename = "screenshots/mngverge/" .. job.v[1] .. "_" .. job.s[1],
        writeJPG = true, superSampling = 1})
      step, wait = 3, 2.0
    end
  elseif step == 3 then
    if wait <= 0 then table.remove(queue, 1); step = 0 end
  end
end

M.run, M.onUpdate, M.calm, M.verge = run, onUpdate, calm, verge
M.onExtensionUnloaded = function() if savedMat then calm(false) end; verge(false); testSettings(false) end
return M
