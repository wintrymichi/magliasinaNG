-- MagliasinaNG launcher: the driver's diary. The launcher puts this file into mods\magliasina_diario.zip (switch in its
-- Settings). Only on MagliasinaNG's own levels, never on another map. Nothing leaves the PC from here; the files are in
-- <user folder>/settings/magliasina:
--   stato.json        now: the level and the place name nearest to the car, for the launcher's Discord status
--   statistiche.json  hours and kilometres by level and by day, for «Your statistics»
--   difetti.json      defects marked by the player (the launcher's key): picture, car and camera position; the launcher
--                     shows them, and only the player can send one
--   discord.json      the launcher's word, every 10 s, that Discord has its status: BeamNG's own Discord status then steps
--                     aside on our levels (Discord shows one of the two as it likes). The game's settings are not touched.
-- The key is the launcher's: it writes difetto_richiesta.json, which is looked for twice a second while driving.
local M = {}

local DIR = "/settings/magliasina/"
local STATE, STATS, MARKS, ASK = DIR .. "stato.json", DIR .. "statistiche.json", DIR .. "difetti.json", DIR .. "difetto_richiesta.json"
local DISCORD = DIR .. "discord.json"
local PICTURES = DIR .. "difetti"
local TAG = "magliasina_diario"
local VERSION = 1
local STATE_S = 10
local SAVE_S = 60
local ASK_S = 0.5
local DISCORD_S = 5
local DISCORD_MAX_AGE = 40    -- seconds: the launcher was closed, or its status turned off
local ASK_MAX_AGE = 30        -- seconds: an older request belongs to a game that was closed
local MOVE_S = 0.25
local MOVING = 0.5            -- m/s: a car standing still is time, not kilometres
local JUMP_M = 60             -- more than this in one step is a reset or a teleport
local MAX_MARKS = 50
local MAX_DAYS = 400

local level, driving = nil, false
local places = nil            -- {{name, x, y}, ...}
local stats, dirty = nil, false
local stateT, saveT, askT, moveT, moveDt = 0, 0, 0, 0, 0
local last = nil
local discordT, quiet = 0, false

local function try(f, ...)
  local ok, v = pcall(f, ...)
  if ok then return v end
  return nil
end

local function round(v, d)
  if type(v) ~= "number" or v ~= v or v == math.huge or v == -math.huge then return nil end
  local m = 10 ^ (d or 0)
  return math.floor(v * m + 0.5) / m
end

local function write(path, d)
  local ok, err = pcall(jsonWriteFile, path, d, false)
  if not ok then log("W", TAG, path .. " not written: " .. tostring(err)) end
end

local function levelOf(path)
  local l = type(path) == "string" and path:lower():match("levels/([%w_%-]+)")
  if not l then return nil end
  if l == "magliaso_pura" or l == "ticino" or l:find("^magliasina_") then return l end
  return nil
end

local function car()
  return try(function() return be:getPlayerVehicle(0) end)
end

local function carPos()
  return try(function() local p = car():getPosition(); return {x = p.x, y = p.y, z = p.z} end)
end

-- the level's spawn points are its villages: their names in info.json, their positions in the scene
local function readPlaces()
  local out = {}
  local info = try(jsonReadFile, "/levels/" .. level .. "/info.json")
  for _, s in ipairs(type(info) == "table" and type(info.spawnPoints) == "table" and info.spawnPoints or {}) do
    local p = try(function() return scenetree.findObject(s.objectname):getPosition() end)
    if p then out[#out + 1] = {id = s.objectname, name = s.translationId or s.objectname, x = p.x, y = p.y} end
  end
  return out
end

local function nearest(p)
  if not places then places = readPlaces() end
  local best, bestD = nil, math.huge
  for _, s in ipairs(places) do
    local d = (s.x - p.x) ^ 2 + (s.y - p.y) ^ 2
    if d < bestD then best, bestD = s, d end
  end
  return best, math.sqrt(bestD)
end

-- as lua/ge/extensions/util/richPresence.lua does it (0.41): it only sets an activity while Discord is enabled
local function quietDiscord(on)
  if on == quiet or not Discord then return end
  quiet = on
  if on then
    try(function() Discord.clearActivity() end)
    try(function() Discord.setEnabled(false) end)
  else
    try(function()
      Discord.setEnabled(settings.getValue("richPresence") and settings.getValue("richPresenceDiscord")
        and util_richPresence.richPresenceEnabled and true or false)
    end)
  end
  log("I", TAG, "BeamNG's Discord status: " .. (on and "aside for the launcher's" or "back"))
end

local function checkDiscord()
  local d = try(jsonReadFile, DISCORD)
  quietDiscord(type(d) == "table" and math.abs(os.time() - (tonumber(d.at) or 0)) <= DISCORD_MAX_AGE)
end

local function saveState(on, loading)
  local d = {version = VERSION, at = os.time(), driving = on and true or false, loading = loading, level = level}
  local p = on and carPos()
  if p then
    local s, dist = nearest(p)
    if s then d.place, d.name, d.metres = s.id, s.name, round(dist, 0) end
  end
  write(STATE, d)
end

local function readStats()
  if stats then return stats end
  local d = try(jsonReadFile, STATS)
  stats = type(d) == "table" and d.version == VERSION and d or {version = VERSION}
  if type(stats.levels) ~= "table" then stats.levels = {} end
  if type(stats.days) ~= "table" then stats.days = {} end
  return stats
end

local function add(list, key, seconds, metres, kmh)
  local e = list[key]
  if type(e) ~= "table" then e = {seconds = 0, metres = 0, top_kmh = 0}; list[key] = e end
  e.seconds = (tonumber(e.seconds) or 0) + seconds
  e.metres = (tonumber(e.metres) or 0) + metres
  if kmh and kmh > (tonumber(e.top_kmh) or 0) then e.top_kmh = kmh end
  return e
end

local function saveStats()
  if not dirty or not stats then return end
  local days = {}
  for k in pairs(stats.days) do days[#days + 1] = k end
  table.sort(days)
  for k = 1, #days - MAX_DAYS do stats.days[days[k]] = nil end
  write(STATS, stats)
  dirty = false
end

local function step(dt)
  local p = carPos()
  if not p then last = nil; return end
  local m, kmh = 0, nil
  if last then
    m = math.sqrt((p.x - last.x) ^ 2 + (p.y - last.y) ^ 2 + (p.z - last.z) ^ 2)
    if m > JUMP_M or m / dt < MOVING then m = 0 else kmh = round(m / dt * 3.6, 0) end
  end
  last = p
  local d = readStats()
  add(d.levels, level, dt, m, kmh)
  add(d.days, os.date("%Y-%m-%d"), dt, m, nil).top_kmh = nil
  dirty = true
end

-- a defect: the picture is taken by the game some frames later, the numbers are of now
local function mark(ask)
  local p, c = carPos(), try(function() local v = core_camera.getPosition(); return {x = round(v.x, 2), y = round(v.y, 2), z = round(v.z, 2)} end)
  if not p and not c then return end
  local q = try(function() local v = core_camera.getQuat(); return {x = round(v.x, 4), y = round(v.y, 4), z = round(v.z, 4), w = round(v.w, 4)} end)
  local id = os.date("%Y%m%d_%H%M%S")
  local s, dist = nearest(p or c)
  local d = try(jsonReadFile, MARKS)
  d = type(d) == "table" and type(d.marks) == "table" and d or {version = VERSION, marks = {}}
  local shot = pcall(function()
    if not FS:directoryExists(PICTURES) then FS:directoryCreate(PICTURES, true) end
    require("screenshot").createScreenshotTracked({filename = PICTURES .. "/" .. id, writeJPG = true, superSampling = 1})
  end)
  d.marks[#d.marks + 1] = {id = id, at = os.time(), level = level, car = p and {x = round(p.x, 2), y = round(p.y, 2), z = round(p.z, 2)},
    camera = c, rotation = q, place = s and s.id, name = s and s.name, metres = s and round(dist, 0), picture = shot and (id .. ".jpg") or nil,
    game = tostring(beamng_versiond or beamng_version or "?"), hour = round(try(function() return core_environment.getTimeOfDay().time end), 3)}
  while #d.marks > MAX_MARKS do table.remove(d.marks, 1) end
  write(MARKS, d)
  log("I", TAG, "defect marked: " .. id)
  -- the message must not be in the picture
  M.say, M.sayAt = type(ask.text) == "string" and ask.text or "Difetto segnato.", 1.5
end

local function lookForAsk()
  if not try(function() return FS:fileExists(ASK) end) then return end
  local d = try(jsonReadFile, ASK)
  try(function() FS:removeFile(ASK) end)
  if type(d) ~= "table" or math.abs(os.time() - (tonumber(d.at) or 0)) > ASK_MAX_AGE then return end
  mark(d)
end

local function finish()
  quietDiscord(false)
  if not level then return end
  saveStats()
  saveState(false)
  level, driving, places, last = nil, false, nil, nil
end

M.onClientPreStartMission = function(path)
  finish()
  level = levelOf(path)
  if not level then return end
  saveState(false, true)
  discordT = 0
  checkDiscord()
end

M.onWorldReadyState = function(state)
  if not level or state ~= 2 or driving then return end
  driving, places, last = true, nil, nil
  stateT, saveT, askT, moveT, moveDt = STATE_S, 0, 0, 0, 0
end

M.onUpdate = function(dtReal, dtSim)
  if not level then return end
  dtReal, dtSim = dtReal or 0, dtSim or 0
  discordT = discordT + dtReal
  if discordT >= DISCORD_S then discordT = 0; checkDiscord() end
  if not driving then return end
  stateT, saveT, askT = stateT + dtReal, saveT + dtReal, askT + dtReal
  if M.sayAt then
    M.sayAt = M.sayAt - dtReal
    if M.sayAt <= 0 then
      pcall(function() guihooks.trigger("toastrMsg", {type = "info", title = "MagliasinaNG", msg = M.say, config = {timeOut = 6000}}) end)
      M.say, M.sayAt = nil, nil
    end
  end
  if dtSim > 0 then
    moveT, moveDt = moveT + dtReal, moveDt + dtSim
    if moveT >= MOVE_S then step(moveDt); moveT, moveDt = 0, 0 end
  end
  if askT >= ASK_S then askT = 0; lookForAsk() end
  if stateT >= STATE_S then stateT = 0; saveState(true) end
  if saveT >= SAVE_S then saveT = 0; saveStats() end
end

M.onClientEndMission = finish
M.onExit = finish
M.onExtensionUnloaded = function() quietDiscord(false) end

return M
