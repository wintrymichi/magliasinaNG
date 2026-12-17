-- MagliasinaNG: fixed speed cameras ("radar") with Swiss fines (v3.2). Part of the mod.
-- Loaded by scripts/magliaso_radar/modScript.lua; active only on the level magliaso_pura.
-- The sites, the speed limits and the law come from /levels/magliaso_pura/radars.json (written by the build step
-- radars.py from beamng/dati/radars.json and radar_law.json).
-- When the player's car passes a radar's gate faster than the limit plus the safety margin of a stationary radar:
-- the shutter sound, a flash (the radar's SpotLight and a short white flash on the screen) and a small pop-up with a
-- photo of the moment, the measured speed and the sanction as the Swiss rules give it (a simulation).
-- Console: magliaso_radar.setEnabled(false) turns them off for the session; magliaso_radar.test("magliaso", 78)
-- shows the pop-up of that site and speed without driving.
local M = {}

local LEVEL = "magliaso_pura"
local CFG = "/levels/" .. LEVEL .. "/radars.json"
local PHOTO_DIR = "screenshots/magliaso_radar/"
local SHOW_S = 14.0          -- s the pop-up stays
local FADE_S = 1.0
local FLASH_S = 0.14         -- s the light is on
local SCREEN_FLASH = 0.35    -- peak opacity of the white on the screen
local COOLDOWN_S = 6.0       -- s before the same radar takes the car again
local NEAR_M = 60.0          -- only the radars this close are tested every frame
local PHOTO_WAIT_S = 4.0     -- s to wait for the photo file

local im = ui_imgui
local imu = nil
local cfg, active, enabled = nil, false, true
local prev = {}              -- site id -> signed distance of the car to the gate last frame
local last = {}              -- site id -> time of the last photo
local popup, flashT, light = nil, nil, nil
local flashWait, photoDone, flashLogged = nil, false, true
local FLASH_WAIT = 1.5     -- s the screen flash waits at most for the photo
local clock, shots, totalChf = 0, 0, 0
local warned = {}

local function warnOnce(key, msg)
  if not warned[key] then warned[key] = true; log("W", "magliaso_radar", msg) end
end

-- ------------------------------------------------------------------ the law
local function band(tbl, x)
  if not tbl then return nil end
  for _, r in ipairs(tbl) do if x <= r[1] then return r[2] end end
  return nil
end

local function chf(v)
  local s = tostring(math.floor(v + 0.5))
  local out = s:reverse():gsub("(%d%d%d)", "%1'"):reverse()
  if out:sub(1, 1) == "'" then out = out:sub(2) end
  return "CHF " .. out
end

local function months(m)
  m = math.floor(m + 0.5)
  local y, r = math.floor(m / 12), m % 12
  local t = {}
  if y > 0 then t[#t + 1] = y == 1 and "1 anno" or (y .. " anni") end
  if r > 0 then t[#t + 1] = r == 1 and "1 mese" or (r .. " mesi") end
  return table.concat(t, " e ")
end

-- the sanction for `excess` km/h (after the margin) over `limit` in `zoneKey`: a table of lines and the CHF to pay
function M.sanction(limit, zoneKey, excess)
  local law = cfg.law
  local key = (limit <= 30) and "zona30" or zoneKey
  local Z = law.zones[key] or law.zones.localita
  local L = {}               -- {text, colour}: "h" heading, "r" red, "n" normal, "d" dim
  local pay = 0
  local raserAt = band(law.raser, limit) or 50
  if excess >= raserAt then
    local over = excess - raserAt
    local lo, hi = law.raser_prison_months[1], law.raser_prison_months[2]
    local m = math.min(hi, lo + over * 0.9)
    L[#L + 1] = {"PIRATA DELLA STRADA - crimine (art. 90 cpv. 3-4 LCStr)", "r"}
    L[#L + 1] = {"Licenza ritirata sul posto, denuncia al Ministero pubblico", "r"}
    L[#L + 1] = {"Pena detentiva simulata: " .. months(m) .. " (da 1 a 4 anni)", "r"}
    L[#L + 1] = {"Licenza di condurre: revoca per almeno " .. law.raser_licence_months .. " mesi (" ..
                 law.raser_licence_months_first .. " se incensurato), poi perizia psicologica", "n"}
    L[#L + 1] = {"Il veicolo puo essere confiscato e venduto (art. 90a LCStr)", "n"}
    L[#L + 1] = {"Iscrizione nel casellario giudiziale", "n"}
    pay = law.procedure_costs_chf * 3
    L[#L + 1] = {"Spese di procedura stimate: " .. chf(pay), "d"}
    return L, pay, "raser"
  end
  local omd = band(Z.omd, excess)
  if omd then
    L[#L + 1] = {"Multa disciplinare (OMD): " .. chf(omd), "h"}
    L[#L + 1] = {"Da pagare entro 30 giorni, nessuna iscrizione", "d"}
    return L, omd, "omd"
  end
  local fine = band(Z.fine, excess)
  local days = (not fine) and (band(Z.days, excess) or (Z.days and Z.days[#Z.days][2])) or nil
  L[#L + 1] = {"Denuncia al Ministero pubblico", "h"}
  if fine then
    L[#L + 1] = {"Multa (art. 90 cpv. 1 LCStr): " .. chf(fine), "n"}
    pay = fine + law.procedure_costs_chf
  else
    local tot = days * law.day_rate_chf
    local conn = math.max(tot * law.connected_fine_share, law.connected_fine_min_chf)
    L[#L + 1] = {"Infrazione grave (art. 90 cpv. 2 LCStr): delitto", "r"}
    L[#L + 1] = {string.format("Pena pecuniaria %d aliquote x %s = %s", days, chf(law.day_rate_chf), chf(tot)), "n"}
    L[#L + 1] = {"  sospesa condizionalmente (periodo di prova 2 anni)", "d"}
    L[#L + 1] = {"Multa da pagare subito: " .. chf(conn), "n"}
    L[#L + 1] = {"Pena detentiva possibile fino a 3 anni (qui non inflitta)", "d"}
    L[#L + 1] = {"Iscrizione nel casellario giudiziale", "n"}
    pay = conn + law.procedure_costs_chf
  end
  L[#L + 1] = {"Spese di procedura stimate: " .. chf(law.procedure_costs_chf), "d"}
  local kind = band(Z.licence_kind, excess) or "revoca"
  local mo = band(Z.licence, excess) or 0
  if kind == "ammonimento" then
    L[#L + 1] = {"Licenza: ammonimento (art. 16a LCStr)", "n"}
  elseif kind == "revoca" then
    L[#L + 1] = {"Licenza: revoca per almeno " .. months(math.max(mo, 1)) .. (mo >= 3 and " (art. 16c LCStr)" or " (art. 16b LCStr)"), "r"}
  end
  return L, pay, fine and "denuncia" or "grave"
end

local function margin(v)
  return band(cfg.law.tolerance, v) or 7
end

-- ------------------------------------------------------------------ config
local function loadCfg()
  local ok, data = pcall(jsonReadFile, CFG)
  if not ok or type(data) ~= "table" or type(data.sites) ~= "table" then
    warnOnce("cfg", "no radars.json in the level: radars off"); cfg = nil; return
  end
  cfg = data
  for _, s in ipairs(cfg.sites) do
    s.gateV = vec3(s.gate[1], s.gate[2], s.gate[3])
    s.axisV = vec3(s.axis[1], s.axis[2], s.axis[3])
    s.dirV = vec3(s.dir[1], s.dir[2], 0):normalized()
    s.rightV = vec3(s.dir[2], -s.dir[1], 0):normalized()
  end
  prev, last = {}, {}
  log("I", "magliaso_radar", string.format("%d radar sites loaded", #cfg.sites))
end

local function onLevel(path)
  active = type(path) == "string" and path:find(LEVEL, 1, true) ~= nil
  if active then loadCfg() else cfg = nil end
end

-- ------------------------------------------------------------------ effects
local function playShutter()
  if not (cfg and cfg.sound) then return end
  local ok = pcall(function() Engine.Audio.playOnce('AudioGui', cfg.sound) end)
  if not ok then warnOnce("snd", "could not play " .. tostring(cfg.sound)) end
end

local function setLight(site, on)
  local o = scenetree.findObject("radar_flash_" .. site.id)
  if not o then return end
  local ok = pcall(function() o:setLightEnabled(on) end)
  if not ok then pcall(function() o:setField("isEnabled", 0, on and "1" or "0") end) end
  light = on and o or nil
end

-- The photo is taken from the radar: for a few frames the camera stands at the lens and looks at the car (the
-- white flash on the screen hides the switch), then the player's camera comes back. createScreenshot does not
-- capture the imgui overlay, so neither the flash nor the pop-up is in the photo.
local PHOTO_FOV = 28
local SHOT_STEP = 4          -- frames after the switch: the UI (CEF) takes 1-2 frames to hide
local SHOT_WAIT = 120        -- at most this many frames from the request to the picture on disk
local cam = nil              -- {step, site, veh, name, prevName, prevPos, prevRot, prevFov}

local function lensPos(site)
  -- 0.6 m in front of the box face and over its lid, so the near plane never cuts the box
  local b, f = site.box, site.facing
  return vec3(b[1] + f[1] * 0.60, b[2] + f[2] * 0.60, b[3] + 2.15)
end

local function aimAtCar(c)
  local p = lensPos(c.site)
  local t = nil
  pcall(function() t = c.veh:getPosition() + vec3(0, 0, 0.7) end)
  if not t or (t - p):length() > 80 then
    -- no car near (console test): look where the radar looks, along the lane towards the traffic
    local f = c.site.facing
    t = p + vec3(f[1], f[2], 0) * 25 + vec3(0, 0, -1.5)
  end
  local q = quatFromDir((t - p):normalized(), vec3(0, 0, 1))
  core_camera.setPosRot(0, p.x, p.y, p.z, q.x, q.y, q.z, q.w)
end

local cam_ui_hidden = false
local function hideUi(on)
  pcall(function()
    if not ui_visibility then extensions.load("ui_visibility") end
    if not ui_visibility then return end
    if on then
      -- set() sends the CEF event only when its stored state changes: if something showed the UI again behind
      -- its back the stored state is still false and set(false) does nothing, so flip it through true first
      if ui_visibility.getCef and ui_visibility.getCef() == false and not cam_ui_hidden then ui_visibility.setCef(true) end
      ui_visibility.set(false)
      cam_ui_hidden = true
    else
      cam_ui_hidden = false
      ui_visibility.set(true)
    end
  end)
end

-- First choice: the game's own off-screen render view (render/renderViews.lua, what the vehicle thumbnails use).
-- It draws only the 3D scene from the lens, so no UI can get into the photo and the player's camera never moves.
-- The camera switch below stays as the fallback: in game tests 4 and 5 it kept the UI in 3 photos of 5.
local RENDER_RES = {1280, 720}   -- no downscale: in game test 7 a 1920x1080 render halved froze the game 0.4-0.9 s
local function renderPhoto(site, veh, name)
  if not render_renderViews then pcall(extensions.load, "render_renderViews") end
  if not (render_renderViews and render_renderViews.takeScreenshot) then return false end
  local p = lensPos(site)
  local t = nil
  pcall(function() t = veh:getPosition() + vec3(0, 0, 0.7) end)
  if not t or (t - p):length() > 80 then
    local f = site.facing
    t = p + vec3(f[1], f[2], 0) * 25 + vec3(0, 0, -1.5)
  end
  local q = quatFromDir((t - p):normalized(), vec3(0, 0, 1))
  if not FS:directoryExists(PHOTO_DIR) then FS:directoryCreate(PHOTO_DIR, true) end
  local ok, err = pcall(render_renderViews.takeScreenshot, {
    renderViewName = "magliaso_radar_photo",
    resolution = vec3(RENDER_RES[1], RENDER_RES[2], 0),
    copyMainViewExposure = true,
    pos = p, rot = q, fov = PHOTO_FOV, nearPlane = 0.1, farClip = 1500,
    filename = "/" .. name .. ".png",
    screenshotDelay = 0.05,
  }, function(success)
    photoDone = true
    if not success then warnOnce("render", "render view photo failed") end
  end)
  if not ok then warnOnce("renderview", "render view: " .. tostring(err)) end
  return ok
end

local function startPhoto(site, veh)
  shots = shots + 1
  local name = PHOTO_DIR .. "foto_" .. os.date("%Y%m%d_%H%M%S") .. "_" .. shots
  if renderPhoto(site, veh, name) then return name end
  photoDone = true
  if cam then return nil end
  cam = {step = 0, site = site, veh = veh, name = name}
  local ok = pcall(function()
    cam.prevName = core_camera.getActiveCamName(0)
    cam.prevPos = core_camera.getPosition()
    cam.prevRot = core_camera.getQuat()
    cam.prevFov = core_camera.getFovDeg()
    commands.setFreeCamera()
    core_camera.setFOV(0, PHOTO_FOV)
    cam.uiWas = not (ui_visibility and ui_visibility.get and ui_visibility.get() == false)
    hideUi(true)
    cam.hidden = true
    aimAtCar(cam)
  end)
  if not ok then warnOnce("cam", "could not move the camera to the radar: photo from the player's view") end
  return name
end

local function stepPhoto()
  local c = cam
  if not c then return end
  c.step = c.step + 1
  if c.step <= 5 then pcall(aimAtCar, c) end
  -- keep the UI hidden until the picture is on disk: the tracked screenshot is written some frames after the
  -- request, and in game test 4 every shot but the first still had the UI (restored 3 frames after the request)
  if c.step <= SHOT_STEP and c.hidden then hideUi(true) end
  if c.step > SHOT_STEP and not c.saved then
    c.saved = FS:fileExists(c.name .. ".jpg") or FS:fileExists(c.name .. ".png")
    if c.saved then c.savedAt = c.step end
  end
  if c.step == SHOT_STEP then
    local ok = pcall(function()
      if not FS:directoryExists(PHOTO_DIR) then FS:directoryCreate(PHOTO_DIR, true) end
      require("screenshot").createScreenshotTracked({filename = c.name, writeJPG = true, superSampling = 1})
    end)
    if not ok then warnOnce("shot", "screenshot failed") end
  elseif (c.saved and c.step >= c.savedAt + 2) or c.step >= SHOT_STEP + SHOT_WAIT then
    if not c.saved then warnOnce("shotwait", "radar photo not on disk after " .. SHOT_WAIT .. " frames") end
    cam = nil
    if c.uiWas ~= false then hideUi(false) end
    pcall(function() if c.prevFov then core_camera.setFOV(0, c.prevFov) end end)
    local ok = pcall(function()
      if c.prevName == "free" then
        core_camera.setPosRot(0, c.prevPos.x, c.prevPos.y, c.prevPos.z, c.prevRot.x, c.prevRot.y, c.prevRot.z, c.prevRot.w)
      elseif c.prevName then
        commands.setGameCamera()
        core_camera.setByName(0, c.prevName)
      else
        commands.setGameCamera()
      end
    end)
    if not ok then warnOnce("camback", "could not give the camera back"); pcall(commands.setGameCamera) end
  end
end

local function vehicleText(veh)
  local t = "veicolo"
  pcall(function()
    local model = veh:getJBeamFilename()
    local info = core_vehicles and core_vehicles.getModel and core_vehicles.getModel(model)
    local nm = info and info.model and (info.model.Brand and (info.model.Brand .. " " .. (info.model.Name or "")) or info.model.Name)
    t = nm or model or t
  end)
  pcall(function()
    local plate = core_vehicles.getVehicleLicenseText(veh)
    if plate and plate ~= "" then t = t .. "  -  targa " .. plate end
  end)
  return t
end

local function trigger(site, veh, speedKmh, photo)
  local measured = math.floor(speedKmh)
  local tol = margin(measured)
  local det = measured - tol
  local excess = det - site.limit
  if excess < 1 then return false end
  local lines, pay, kind = M.sanction(site.limit, site.zone, excess)
  totalChf = totalChf + pay
  playShutter()
  setLight(site, true)
  -- the render view stalls the game while it saves the photo (0.4-0.9 s in game test 7) and a flash drawn at once
  -- fell inside the stall: nobody saw it. The screen flash waits for the photo (or FLASH_WAIT); the box light stays
  -- on through the render, so the night photo is lit, and goes off FLASH_S after the screen flash starts.
  flashT, flashWait, photoDone = nil, 0, photo == false
  local zoneKey = (site.limit <= 30) and "zona30" or site.zone
  local zl = (cfg.law.zones[zoneKey] or {}).label or zoneKey
  popup = {t = 0, site = site, measured = measured, tol = tol, det = det, excess = excess, lines = lines,
           kind = kind, pay = pay, when = os.date("%d.%m.%Y  %H:%M:%S"), vehicle = veh and vehicleText(veh) or "veicolo",
           zoneLabel = zl, photo = photo ~= false and startPhoto(site, veh) or nil, tex = nil, waited = 0, logged = false}
  log("I", "magliaso_radar", string.format("%s: %d km/h (det. %d, limite %d) -> %s", site.id, measured, det, site.limit, kind))
  return true
end

-- ------------------------------------------------------------------ the radars
local function check(dt)
  if not (cfg and enabled) or dt <= 0 then return end
  local veh = be:getPlayerVehicle(0)
  if not veh then return end
  local pos = veh:getPosition()
  local vel = nil
  pcall(function() vel = veh:getVelocity() end)
  for _, s in ipairs(cfg.sites) do
    local rel = pos - s.gateV
    if math.abs(rel.x) < NEAR_M and math.abs(rel.y) < NEAR_M and math.abs(rel.z) < 8 then
      local along = rel:dot(s.dirV)
      local p = prev[s.id]
      prev[s.id] = along
      if p and p < 0 and along >= 0 and (clock - (last[s.id] or -1e9)) > COOLDOWN_S then
        local lat = (pos - s.axisV):dot(s.rightV)
        if lat >= s.lane[1] and lat <= s.lane[2] then
          local v = vel and vec3(vel.x, vel.y, 0) or nil
          if v and v:dot(s.dirV) > 0 then
            last[s.id] = clock
            trigger(s, veh, v:length() * 3.6)
          end
        end
      end
    else
      prev[s.id] = nil
    end
  end
end

-- ------------------------------------------------------------------ drawing (imgui)
local COL = {h = {1, 1, 1, 1}, r = {1, 0.42, 0.38, 1}, n = {0.92, 0.92, 0.92, 1}, d = {0.68, 0.68, 0.7, 1}}

local function flags(...)
  local f = 0
  for _, k in ipairs({...}) do f = bit.bor(f, im["WindowFlags_" .. k] or 0) end
  return f
end

local function drawFlash(dt)
  if flashWait then
    flashWait = flashWait + dt
    if photoDone or flashWait > FLASH_WAIT then flashWait, flashT, flashLogged = nil, -math.min(dt, 1 / 30), false else return end
  end
  if not flashT then return end
  -- The first frame after the photo carries the whole render stall in dt (0.4-0.9 s): unclamped, the white was over
  -- before it was ever drawn (run 8). Count at most one 30 fps frame per frame.
  flashT = flashT + math.min(dt, 1 / 30)
  if light and flashT > FLASH_S then
    pcall(function() light:setLightEnabled(false) end)
    pcall(function() light:setField("isEnabled", 0, "0") end)
    light = nil
  end
  local a = SCREEN_FLASH * math.max(0, 1 - flashT / 0.30)
  if a <= 0.002 then flashT = (light and flashT) or nil; return end
  local io = im.GetIO()
  local w, h = io.DisplaySize.x, io.DisplaySize.y
  -- Game tests 8 and 9: the flash code ran (it is what turns the box light off) but no white ever reached the screen.
  -- Explicit size, no NoBringToFrontOnFocus (the window may have stayed behind the others), and a log line per flash
  -- so the next test can tell "not drawn" from "drawn but not seen".
  im.SetNextWindowPos(im.ImVec2(0, 0))
  im.SetNextWindowSize(im.ImVec2(w, h))
  im.SetNextWindowBgAlpha(a)
  im.PushStyleColor2(im.Col_WindowBg, im.ImVec4(1, 0.98, 0.95, 1))
  im.PushStyleVar2(im.StyleVar_WindowPadding, im.ImVec2(0, 0))
  im.PushStyleVar1(im.StyleVar_WindowBorderSize, 0)
  local shown = im.Begin("##magliaso_radar_flash", nil, flags("NoDecoration", "NoInputs", "NoNav",
                                                             "NoFocusOnAppearing", "NoSavedSettings", "NoMove"))
  im.End()
  if flashLogged ~= true then
    flashLogged = true
    log("I", "magliaso_radar", string.format("flash drawn: alpha %.2f, %dx%d, begin %s", a, w, h, tostring(shown)))
  end
  im.PopStyleVar(2)
  im.PopStyleColor(1)
end

local function photoTex(p, dt)
  if p.tex or not p.photo then return p.tex end
  p.waited = p.waited + dt
  if p.waited > PHOTO_WAIT_S then p.photo = nil; return nil end
  for _, ext in ipairs({".jpg", ".png"}) do
    local f = "/" .. p.photo .. ext
    if FS:fileExists(f) then
      if not imu then imu = require("ui/imguiUtils") end
      local ok, t = pcall(imu.texObj, f)
      if ok and t and t.texId then p.tex = t else warnOnce("tex", "could not load the photo " .. f) ; p.photo = nil end
      return p.tex
    end
  end
  return nil
end

local function drawPopup(dt)
  local p = popup
  if not p then return end
  p.t = p.t + dt
  if p.t > SHOW_S then popup = nil; return end
  local alpha = math.min(1, (SHOW_S - p.t) / FADE_S, p.t / 0.25)
  local io = im.GetIO()
  local W = 380
  im.SetNextWindowPos(im.ImVec2(io.DisplaySize.x - W - 24, 90))
  im.SetNextWindowSize(im.ImVec2(W, 0))
  im.SetNextWindowBgAlpha(0.88 * alpha)
  im.PushStyleVar1(im.StyleVar_Alpha, alpha)
  im.PushStyleVar1(im.StyleVar_WindowRounding, 6)
  im.Begin("##magliaso_radar_popup", nil, flags("NoDecoration", "NoInputs", "NoNav", "NoFocusOnAppearing",
                                                 "NoSavedSettings", "NoMove", "AlwaysAutoResize"))
  im.TextColored(im.ImVec4(1, 0.82, 0.2, 1), "RADAR  -  CONTROLLO DELLA VELOCITA'")
  im.TextColored(im.ImVec4(0.68, 0.68, 0.7, 1), "Cantone Ticino (simulazione)")
  im.Separator()
  local tex = photoTex(p, dt)
  if not p.logged and (tex or not p.photo) then
    p.logged = true
    log("I", "magliaso_radar", "pop-up drawn, photo " .. (tex and "shown" or "missing"))
  end
  local pw, ph = W - 16, math.floor((W - 16) * 9 / 16)
  if tex then
    -- the middle of the frame, a little zoomed, as a radar photo
    im.Image(tex.texId, im.ImVec2(pw, ph), im.ImVec2(0.12, 0.10), im.ImVec2(0.88, 0.90))
  else
    im.Dummy(im.ImVec2(pw, ph * 0.25))
    im.TextColored(im.ImVec4(0.6, 0.6, 0.6, 1), p.photo and "  sviluppo della foto..." or "  (foto non disponibile)")
    im.Dummy(im.ImVec2(pw, ph * 0.25))
  end
  im.TextColored(im.ImVec4(1, 1, 1, 1), string.format("%s  -  %s", p.site.village or p.site.id, p.when))
  im.TextColored(im.ImVec4(0.92, 0.92, 0.92, 1), p.vehicle)
  im.Separator()
  im.Text(string.format("Velocita' misurata:       %d km/h", p.measured))
  im.Text(string.format("Margine di sicurezza:     -%d km/h", p.tol))
  im.Text(string.format("Velocita' determinante:   %d km/h", p.det))
  im.Text(string.format("Limite (%s):  %d km/h", p.zoneLabel, p.site.limit))
  im.TextColored(im.ImVec4(1, 0.42, 0.38, 1), string.format("Eccesso:                  +%d km/h", p.excess))
  im.Separator()
  for _, l in ipairs(p.lines) do
    local c = COL[l[2]] or COL.n
    im.PushTextWrapPos(W - 12)
    im.TextColored(im.ImVec4(c[1], c[2], c[3], c[4]), l[1])
    im.PopTextWrapPos()
  end
  im.Separator()
  im.TextColored(im.ImVec4(0.68, 0.68, 0.7, 1), "Totale multe di questa sessione: " .. chf(totalChf))
  im.End()
  im.PopStyleVar(2)
end

local function onUpdate(dtReal, dtSim)
  if not active then return end
  local dt = dtReal or 0
  clock = clock + dt
  local ok, err = pcall(stepPhoto)
  if not ok then warnOnce("photo", "photo: " .. tostring(err)); cam = nil end
  ok, err = pcall(check, dtSim or dt)
  if not ok then warnOnce("check", "check: " .. tostring(err)) end
  ok, err = pcall(drawFlash, dt)
  if not ok then warnOnce("flash", "flash: " .. tostring(err)); flashT = nil end
  ok, err = pcall(drawPopup, dt)
  if not ok then warnOnce("popup", "popup: " .. tostring(err)); popup = nil end
end

-- ------------------------------------------------------------------ hooks and console
M.onUpdate = onUpdate
M.onClientPostStartMission = function(path) onLevel(path) end
M.onClientEndMission = function() active, cfg, popup, cam, cam_ui_hidden = false, nil, nil, nil, false end
M.onExtensionLoaded = function()
  if getMissionFilename then onLevel(getMissionFilename()) end
end
M.setEnabled = function(on) enabled = on and true or false end
M.test = function(id, kmh)
  if not cfg then return "no radars on this level" end
  for _, s in ipairs(cfg.sites) do
    if s.id == id or not id then
      local veh = be:getPlayerVehicle(0)
      return trigger(s, veh, kmh or (s.limit + 25))
    end
  end
  return "no site " .. tostring(id)
end
return M
