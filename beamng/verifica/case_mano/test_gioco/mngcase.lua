-- MagliasinaNG 2026-12-18: joint in-game test of every hand-made house (overlay zz_mng_case_mano on v3.2, variant B).
-- Start: Bin64\BeamNG.drive.x64.exe -level magliaso_pura/main.level.json -onLevelLoad_ext mngcase
-- Writes screenshots/mngcase/*.jpg, report.txt (TSStatic per step, views per site), loaded.txt and done.txt.
-- Audio 0 and the 30 fps cap for the test, restored at the end. Every view is visited once (warm) before the shots,
-- so the textures are loaded.
local M = {}
local OUT = "screenshots/mngcase/"
local SETTLE_WARM, SETTLE = 10.0, 6.0
local report = {}
local function add(s) report[#report + 1] = s; log("I", "mngcase", s) end
local function flush() writeFile(OUT .. "report.txt", table.concat(report, "\n") .. "\n") end
local SITES = {  -- name, x, y, finishing step (group) of the building
  {"distributore_avia", 1316.4, -936.1, "distributori_magliaso"},
  {"distributore_eni", 1576.0, -890.1, "distributori_magliaso"},
  {"distributore_anfra", 1692.6, -643.5, "distributori_magliaso"},
  {"fila_da_renata", 830.3, -1068.0, "fila_renato"},
  {"edifici_mcd", 1670.0, -720.0, "edifici_mcd"},
  {"pura_nord", 30.0, -660.0, "pura_cantonale"},
  {"pura_sud", 66.0, -780.0, "pura_cantonale"},
  {"stazione_ponte_tresa", -669.0, -2443.0, "stazione_ponte_tresa"},
  {"tresa_bay", -561.0, -2435.0, "tresa_bay"},
  {"lungolago_nord", -640.0, -2470.0, "lungolago_ponte_tresa"},
  {"lungolago_sud", -662.0, -2560.0, "lungolago_ponte_tresa"},
  {"hotel_sole", -1041.7, -2296.7, "hotel_sole"},
  {"caslano_flp", 606.0, -1596.0, "caslano_flp"},
  {"coop_caslano", 853.0, -2001.0, "coop_caslano"},
  {"municipio_caslano", 1095.0, -2222.0, "municipio_caslano"},
  {"battello", 1163.5, -2418.0, "battello"},
  {"gardenia", 795.0, -2366.5, "gardenia_caslano"},
  {"flp_magliaso", 1181.0, -1089.0, "stazioni_flp"},
  {"flp_magliaso_paese", 1680.0, -909.0, "stazioni_flp"},
  {"golf_club", 925.0, -1065.0, "golf_club"},
  {"raiffeisen_agno", 2380.0, 680.0, "raiffeisen_agno"},
  {"agno_flp", 2466.0, 530.0, "agno_flp"},
  {"neggio_municipio", 852.0, -501.0, "neggio_municipio"},
  {"novaggio_centro", -1045.0, 1985.0, "novaggio_centro"},
  {"ospedale", -2330.0, 15.0, "ospedale_malcantonese"},
  {"breno", -140.0, 4523.0, "breno"},
  {"croce_bedigliora", -1734.0, 1603.0, "croce_bedigliora"}
}
-- Views are made at run time: from up to two AI road nodes 12-60 m from the site (eye 1.6 m over the road, bearings
-- at least 90 deg apart, so the camera stands on the carriageway and not in a house), plus one from above.
local VIEWS = {}
local function th(x, y)
  local h = core_terrain and core_terrain.getTerrainHeight and core_terrain.getTerrainHeight(vec3(x, y, 0))
  return h or 300
end
local function makeViews()
  local nodes = (map.getMap() or {}).nodes or {}
  for _, s in ipairs(SITES) do
    local x, y = s[2], s[3]
    local tz = th(x, y) + 4.0
    local cand = {}
    for _, n in pairs(nodes) do
      local d = math.sqrt((n.pos.x - x) ^ 2 + (n.pos.y - y) ^ 2)
      if d > 12 and d < 60 then cand[#cand + 1] = {d = d, p = n.pos, b = math.atan2(n.pos.x - x, n.pos.y - y)} end
    end
    table.sort(cand, function(a, b) return math.abs(a.d - 28) < math.abs(b.d - 28) end)
    local picked = {}
    for _, c in ipairs(cand) do
      local ok = true
      for _, p in ipairs(picked) do
        local db = math.abs(((c.b - p.b) + math.pi) % (2 * math.pi) - math.pi)
        if db < math.pi / 2 then ok = false end
      end
      if ok then picked[#picked + 1] = c end
      if #picked >= 2 then break end
    end
    for i, c in ipairs(picked) do
      VIEWS[#VIEWS + 1] = {s[1] .. "_strada" .. i, c.p.x, c.p.y, c.p.z + 1.6, x, y, tz, 60}
    end
    local b = picked[1] and picked[1].b or 0.8
    VIEWS[#VIEWS + 1] = {s[1] .. "_alto", x + 45 * math.sin(b), y + 45 * math.cos(b), tz + 32, x, y, tz - 2, 55}
    add(string.format("site %s: %d road views", s[1], #picked))
  end
end
local prev = nil
local KEYS = {"AudioMasterVol", "fpsLimitBackgroundEnabled", "fpsLimitBackground"}
local function testSettings(on)
  if on and not prev then
    prev = {}
    for _, k in ipairs(KEYS) do prev[k] = settings.getValue(k) end
    settings.setValue("AudioMasterVol", 0)
    settings.setValue("fpsLimitBackgroundEnabled", true)   -- not an FPS test: 30 fps
    settings.setValue("fpsLimitBackground", 30)
  elseif not on and prev then
    for _, k in ipairs(KEYS) do if prev[k] ~= nil then settings.setValue(k, prev[k]) end end
    prev = nil
  end
end
local baseFov = nil
local function setFov(f) pcall(function() core_camera.setFOV(0, f) end) end
local function camAt(v)
  commands.setFreeCamera()
  local d = vec3(v[5] - v[2], v[6] - v[3], v[7] - v[4]):normalized()
  local q = quatFromDir(d, vec3(0, 0, 1))
  core_camera.setPosRot(0, v[2], v[3], v[4], q.x, q.y, q.z, q.w)
  setFov(v[8])
end
local function shot(name)
  require("screenshot").createScreenshotTracked({filename = OUT .. name, writeJPG = true, superSampling = 1})
end
local function census()
  local count = {}
  for _, s in ipairs(SITES) do count[s[4]] = 0 end
  for _, o in ipairs(scenetree.findClassObjects("TSStatic") or {}) do
    local obj = scenetree.findObject(o)
    local sn = tostring(obj and obj.shapeName or "")
    for g, _ in pairs(count) do if sn:find("/" .. g .. "/", 1, true) then count[g] = count[g] + 1 end end
  end
  for g, n in pairs(count) do add("TSStatic " .. g .. ": " .. n) end
end
local queue, started, waitT, step, worldReady, sinceReady = nil, false, 0, 0, false, 0
local function build()
  queue = {{kind = "setup"}}
  for _, v in ipairs(VIEWS) do queue[#queue + 1] = {kind = "warm", v = v} end
  for _, v in ipairs(VIEWS) do queue[#queue + 1] = {kind = "shot", v = v} end
  queue[#queue + 1] = {kind = "done"}
end
local function onUpdate(dtReal)
  local dt = dtReal or 0
  if not started then
    if worldReady then sinceReady = sinceReady + dt; if sinceReady > 25 then
      started = true
      if not FS:directoryExists(OUT) then FS:directoryCreate(OUT, true) end
      report = {"MagliasinaNG case a mano test " .. os.date("%Y-%m-%d %H:%M:%S") .. "  game " .. tostring(beamng_versiond or "?")}
      add("level: " .. tostring(getMissionFilename and getMissionFilename() or "?"))
      pcall(census); local ok, e = pcall(makeViews); if not ok then add("makeViews failed: " .. tostring(e)) end; add("views: " .. #VIEWS); flush(); build()
    end end
    return
  end
  if not queue then return end
  local job = queue[1]
  if not job then queue = nil return end
  if job.kind == "setup" then
    testSettings(true)
    pcall(function() guihooks.trigger('ChangeState', {state = 'play'}) end)
    if not ui_visibility then extensions.load("ui_visibility") end
    if ui_visibility then ui_visibility.set(false) end
    pcall(function() baseFov = core_camera.getFovDeg() end)
    table.remove(queue, 1); step, waitT = -1, 5; return
  end
  if step == -1 then waitT = waitT - dt; if waitT <= 0 then step = 0 end; return end
  if job.kind == "done" then
    if baseFov then setFov(baseFov) end
    testSettings(false)
    if ui_visibility then ui_visibility.set(true) end
    add("done"); flush()
    writeFile(OUT .. "done.txt", os.date("%Y-%m-%d %H:%M:%S"))
    queue = nil; return
  end
  if step == 0 then camAt(job.v); step, waitT = 1, (job.kind == "warm") and SETTLE_WARM or SETTLE; return end
  waitT = waitT - dt
  if job.kind == "warm" then
    if waitT <= 0 then table.remove(queue, 1); step = 0 end
  elseif step == 1 and waitT <= 0 then shot(job.v[1]); step, waitT = 2, 3
  elseif step == 2 and waitT <= 0 then add("shot " .. job.v[1]); flush(); table.remove(queue, 1); step = 0 end
end
M.onUpdate = onUpdate
M.onWorldReadyState = function(state)
  if state == 2 and not worldReady then
    worldReady = true
    if not FS:directoryExists(OUT) then FS:directoryCreate(OUT, true) end
    writeFile(OUT .. "loaded.txt", os.date("%Y-%m-%d %H:%M:%S"))
  end
end
M.onExtensionUnloaded = function() testSettings(false) end
return M
