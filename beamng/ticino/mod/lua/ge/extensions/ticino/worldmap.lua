-- Ticino map (GE extension 'ticino_worldmap'): the M key and the pause menu's Map open a 2D map of the whole of Ticino
-- instead of the stock big map, in the level ticino only.
--
-- The stock big map (freeroam/bigMapMode.lua) is a 3D camera over the loaded level: in Ticino that is the ~3 km terrain
-- window round the car, nothing else (michi 2026-10-31: "se schiacci la m ... compare la mappa del ticino completa").
-- The idea and the way in are BeamNG.Earth's (c) 2026 TecnaGamer, MIT licence (github.com/TecnaGamer/BeamNG.Earth:
-- settings.lua redirectBigMap / toggleMap, ui/ui-vue/mods/beamngEarth/index.js and EarthMap.vue): toggleBigMap and
-- enterBigMap of freeroam_bigMapMode point at our own UI route while the level ticino runs, and back when it ends.
-- The page (ui/ui-vue/mods/ticino/TicinoMap.vue) draws the image tiles of levels/ticino/map/ (worldmap.py: the
-- level's own ground colours and AI roads, every zone), the car, and the spawn points by their real names; a click
-- on a place takes the car there (as the stock map's spawn points do: spawn.safeTeleport, the streamer's jump
-- makes the ground there).
--
-- It also gives the HUD minimap its roads (minimap.lua): the stock one draws the game's AI map, which the streamer keeps
-- empty in Ticino.
--
-- The sights (spots.py: a spawn point at every place made by hand) stand on the same map, and the drive that joins some
-- of them: "Start the drive" takes the car to its start, the HUD minimap shows the way and a message names each stop. No
-- clock, no checkpoints: it is no race, and leaving the road ends nothing.
--
-- A touch anywhere else on the map finds the nearest free lane (landings.lua) and the car can go there too.
--
-- Console:  ticino_worldmap.toggle()   ticino_worldmap.redirect(false)  (the stock big map again)
--           ticino_worldmap.minimapStatus()

local M = {}
local minimap = require('ticino/minimap')
local landings = require('ticino/landings')
local simhold = require('ticino/simhold')

M.LEVEL = 'ticino'
M.ROUTE = 'ticinoMap'
M.INFO_FILE = '/levels/ticino/map/map.json'
M.PAUSE = true              -- the game stands still while the map is open (as the stock big map)
M.TOGGLE_GAP_S = 0.3        -- a key press seen by both the page and the action map counts once
M.REPLACE = true            -- false: leave the stock big map alone
M.LIFT = 0.8                -- the car comes down from this height over the road (spawns.py LIFT)
M.TOUR_STOP_M = 70          -- the car is at a stop of the drive
M.TOUR_END_M = 40           -- ... and at its end
M.HINT_S = 12               -- after the start of the level: one message on the map and the drive (0: none)
M.MINIMAP = true            -- false: the stock minimap's roads (the game's AI map: empty in Ticino)

local open = false
local orig = nil            -- the stock functions while ours are in
local lastToggle = -1
local info = nil
local paused = false
local inLevel = false
local tour = nil            -- the drive that is on: { stops = {...}, seen = {}, line = {...} }
local hintAt = nil

local function now() return os.clock() end

local function levelIs()
  local f = rawget(_G, 'getCurrentLevelIdentifier')
  return f and f() == M.LEVEL or false
end

local function navigate(state)
  local r = rawget(_G, 'ui_router')
  if r and r.navigate and pcall(r.navigate, state) then return true end
  local gh = rawget(_G, 'guihooks')
  if gh then gh.trigger('ChangeState', { state = state }) return true end
  return false
end

local function setPause(on)
  if not M.PAUSE or on == paused then return end
  if on and simhold.inSession() then return end       -- (BeamMP: the others drive on)
  local sta = rawget(_G, 'simTimeAuthority')
  if sta and sta.pushPauseRequest then
    if on then sta.pushPauseRequest('ticinoMap') else sta.popPauseRequest('ticinoMap') end
    paused = on
  end
end

function M.close()
  if not open then return end
  open = false
  setPause(false)
  navigate('play')
end

function M.openMap()
  if open then return end
  open = true
  setPause(true)
  local veh = rawget(_G, 'getPlayerVehicle') and getPlayerVehicle(0)
  if veh then pcall(veh.queueLuaCommand, veh, "input.event('throttle', 0, 2) input.event('brake', 0, 2)") end
  navigate(M.ROUTE)
end

function M.toggle()
  local t = now()
  if t - lastToggle < M.TOGGLE_GAP_S then return end
  lastToggle = t
  if open then M.close() else M.openMap() end
end

-- the stock big map's ways in -> ours (career keeps its own)
function M.redirect(want)
  local bm = rawget(_G, 'freeroam_bigMapMode')
  local career = rawget(_G, 'career_career')
  if career and career.isActive and career.isActive() then want = false end
  if want and M.REPLACE and bm and not orig then
    orig = { bm = bm, enter = bm.enterBigMap, toggle = bm.toggleBigMap }
    bm.toggleBigMap = function() M.toggle() end
    bm.enterBigMap = function() if not open then M.toggle() end end
    log('I', 'ticino', 'M opens the Ticino map')
  elseif not want and orig then
    orig.bm.enterBigMap, orig.bm.toggleBigMap = orig.enter, orig.toggle
    orig = nil
  end
  return orig ~= nil
end

-- ---------------------------------------------------------------- the page's calls
function M.uiInfo()
  if not info then
    local text = readFile(M.INFO_FILE)
    local ok, t = pcall(jsonDecode, text or '')
    info = ok and type(t) == 'table' and t or nil
    if not info then return { missing = true } end
  end
  return info
end

function M.uiState()
  local out = { open = open, tour = tour ~= nil }
  local mp = rawget(_G, 'ticino_mp')
  if mp and mp.online() then out.players = mp.others() end
  local veh = rawget(_G, 'getPlayerVehicle') and getPlayerVehicle(0)
  if veh then
    local p = veh:getPosition()
    local d = veh:getDirectionVector()
    out.car = { x = p.x, y = p.y, h = math.deg(math.atan2(d.x, d.y)) % 360 }
  end
  return out
end

-- the page went away by itself (Esc, the back button): the game goes on
function M.uiClosed()
  if open then
    open = false
    setPause(false)
  end
end

function M.uiOpened()
  if not open then
    open = true
    setPause(true)
  end
end

-- ---------------------------------------------------------------- the drive
local function say(text, s)
  local f = rawget(_G, 'ui_message')
  if f then pcall(f, text, s or 8, 'ticinoTour', 'map') end
end

function M.uiTour(on)
  if not on then
    tour = nil
    minimap.setRoute(nil)
    return { ok = true, on = false }
  end
  local t = M.uiInfo().tour
  if not t then return { ok = false, error = 'no drive in this level' } end
  local res = M.uiGo(t.start)
  if not res.ok then return res end
  local flat = {}
  for _, p in ipairs(t.line) do flat[#flat + 1], flat[#flat + 2] = p[1], p[2] end
  minimap.setRoute(flat)
  tour = { stops = t.stops, seen = {}, line = t.line, label = t.label }
  say(string.format('%s: %.0f km, about %.0f minutes. Follow the green line on the minimap.', t.label, t.length_m / 1000,
                    t.minutes))
  return { ok = true, on = true }
end

-- Every check: the stop the car has come to is named once; the last one ends the drive
function M.tourStep(x, y)
  if not tour then return end
  for i, s in ipairs(tour.stops) do
    local last = i == #tour.stops
    if not tour.seen[i] and (s.x - x) ^ 2 + (s.y - y) ^ 2 < (last and M.TOUR_END_M or M.TOUR_STOP_M) ^ 2 then
      tour.seen[i] = true
      if last then
        say(s.label .. ': the end of the drive. More sights on the map (M).', 12)
        M.uiTour(false)
      else
        say(s.label)
      end
      return i
    end
  end
end

local function putCar(veh, pos, rot, what)
  M.close()
  spawn.safeTeleport(veh, pos, rot)
  if veh.resetBrokenFlexMesh then veh:resetBrokenFlexMesh() end
  if core_camera and core_camera.resetCamera then core_camera.resetCamera(0) end
  log('I', 'ticino', 'map: to ' .. what)
  return { ok = true }
end

-- the car to a spawn point (its name in the scene), as the stock map's spawn points
function M.uiGo(objectName)
  local sp = scenetree.findObject(objectName)
  local veh = rawget(_G, 'getPlayerVehicle') and getPlayerVehicle(0)
  if not sp or not veh then return { ok = false, error = 'no such place or no car' } end
  return putCar(veh, sp:getPosition(), quat(0, 0, 1, 0) * sp:getRotation(), tostring(objectName))
end

-- The free lane nearest to a point of the map: { ok, x, y, d = metres from the point }
function M.uiNear(x, y)
  if not landings.ready() then return { ok = false, error = 'this level has no list of roads for the map' } end
  local p = landings.nearest(x, y)
  if not p then return { ok = false, error = 'no road there' } end
  return { ok = true, x = p.x, y = p.y, d = p.d }
end

-- The car to the free lane nearest to (x, y), facing along it. The streamer makes the ground round it before the game goes on (a jump).
function M.uiGoTo(x, y)
  local veh = rawget(_G, 'getPlayerVehicle') and getPlayerVehicle(0)
  if not veh then return { ok = false, error = 'no car' } end
  local p = landings.ready() and landings.nearest(x, y)
  if not p then return { ok = false, error = 'no road there' } end
  local rot = quatFromDir(vec3(-math.cos(p.h), -math.sin(p.h), 0), vec3(0, 0, 1))      -- (a car looks along its -y)
  return putCar(veh, vec3(p.x, p.y, p.z + M.LIFT), rot, string.format('%.0f, %.0f', p.x, p.y))
end

-- BeamMP: the car beside another player's (ticino_mp)
function M.uiGoPlayer(pid)
  local mp = rawget(_G, 'ticino_mp')
  if not mp then return { ok = false, error = 'not in a BeamMP session' } end
  return mp.goTo(pid)
end

-- ---------------------------------------------------------------- hooks
local checkAt = 0
function M.onUpdate()
  if not inLevel then return end
  local t = now()
  if t < checkAt then return end
  checkAt = t + (tour and 0.5 or 2)
  if not orig then M.redirect(true) end     -- freeroam_bigMapMode may load after the level
  if tour or hintAt then
    local veh = rawget(_G, 'getPlayerVehicle') and getPlayerVehicle(0)
    local p = veh and veh:getPosition()
    if p and tour then M.tourStep(p.x, p.y) end
    if p and hintAt and not open and t > hintAt then
      hintAt = nil
      if not tour and M.uiInfo().tour then say('Press M for the map: the sights made by hand, and a drive past some of them.', 12) end
    end
  end
  if M.MINIMAP then minimap.hook() end      -- the minimap's module may load (or reload) after the level
end

function M.minimapStatus() return minimap.status() end

function M.onClientPostStartMission(levelPath)
  inLevel = (type(levelPath) == 'string' and levelPath:find('/levels/' .. M.LEVEL .. '/', 1, true) ~= nil) or levelIs()
  info = nil
  landings.forget()
  open, lastToggle, tour = false, -1, nil
  hintAt = inLevel and M.HINT_S > 0 and now() + M.HINT_S or nil
  M.redirect(inLevel)
  minimap.unhook()
  if inLevel and M.MINIMAP then minimap.hook() end
end

function M.onClientEndMission()
  inLevel, tour, hintAt = false, nil, nil
  if open then M.close() end
  M.redirect(false)
  minimap.unhook()
end

function M.onExtensionUnloaded()
  setPause(false)
  M.redirect(false)
  minimap.unhook()
end

return M
