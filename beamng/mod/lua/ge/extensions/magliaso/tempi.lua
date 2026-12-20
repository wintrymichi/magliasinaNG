-- MagliasinaNG: keeps every finished time trial of the map in a file, for the leaderboards of the launcher and the
-- website (v3.5). Part of the mod; loaded by scripts/magliaso_tempi/modScript.lua, active only on magliaso_pura.
--
-- The game's own race code (lua/ge/extensions/gameplay/race/race.lua, 0.41) calls the hooks onRaceStarted,
-- onRacePathnodeReached and onRaceComplete with the race object; the time trial being driven is the foreground
-- mission (gameplay_missions_missionManager.getForegroundMissionId(): "magliaso_pura/timeTrial/<id>").
-- A recovery puts the race clock back to the checkpoint (race.lua handleRecover) and the mission adds its
-- recoverPenalty (5 s): the time kept here is the race time + recoveries x penalty, as the mission shows it.
--
-- Written to <user folder>/settings/magliasina/tempi.json: {version, runs = [...]} (the newest MAX_RUNS). Nothing
-- leaves the PC from here: the launcher reads the file and sends the runs only if the player turned it on.
-- Each run carries a checksum (SHA-256 of the fields and a key): it only stops a hand edit of the file, it is no
-- protection against someone who reads this source. The server checks the times on its own (splits, speeds).
-- Console: magliaso_tempi.list() prints the kept runs.
local M = {}

local LEVEL = "magliaso_pura"
local FILE = "/settings/magliasina/tempi.json"
local MAX_RUNS = 500
local PENALTY_S = 5          -- missionTypeData.recoverPenalty of the map's time trials (races.py)
local JUMP_M = 30            -- m in one frame: a teleport (a recovery is counted apart)
local FILE_VERSION = 1
local SUM_KEY = "magliasina-tempi-1"

local active = false
local run = nil              -- the run being driven

local function playerId()
  local ok, id = pcall(function() return be:getPlayerVehicleID(0) end)
  return ok and id or nil
end

local function missionId()
  local ok, id = pcall(function()
    return gameplay_missions_missionManager and gameplay_missions_missionManager.getForegroundMissionId()
  end)
  if not ok or type(id) ~= "string" then return nil end
  local rid = id:match("^" .. LEVEL .. "/timeTrial/([%w_%-]+)$")
  return rid
end

-- the car: model, configuration, the game's performance class (gameplay/vehiclePerformance.lua: D C B A S X)
local function vehicleInfo(vid)
  local v = {model = "?", config = "?", name = "?", class = "?", custom = false}
  pcall(function()
    local d = core_vehicles.getVehicleDetails(vid)
    v.model = d.current.key or "?"
    local pc = d.current.pc_file
    if type(pc) == "string" and pc:match("%.pc$") then
      v.config = d.current.config_key or pc
    else
      v.custom = true            -- parts changed in the game: no saved configuration to read the class from
      v.config = "custom"
    end
    local brand = d.model and d.model.Brand or ""
    local name = (d.configs and d.configs.Name) or (d.model and d.model.Name) or v.model
    v.name = (brand ~= "" and not tostring(name):find(brand, 1, true)) and (brand .. " " .. name) or tostring(name)
    v.power = d.configs and tonumber(d.configs.Power) or nil
    v.weight = d.configs and tonumber(d.configs.Weight) or nil
  end)
  if not v.custom then
    pcall(function()
      local c = gameplay_vehiclePerformance.getClassFromVehId(vid)
      if c and c.class then
        v.class = type(c.class) == "table" and c.class.name or tostring(c.class)
        v.pi = c.performanceIndex and math.floor(c.performanceIndex * 10 + 0.5) / 10 or nil
      end
    end)
  else
    v.class = "X"                -- a changed car races with the modified ones
  end
  return v
end

local function vehiclePos(vid)
  local ok, p = pcall(function() return getObjectByID(vid):getPosition() end)
  return ok and p or nil
end

local function vehicleSpeed(vid)
  local ok, s = pcall(function() return getObjectByID(vid):getVelocity():length() end)
  return ok and s or 0
end

local function gameVersion()
  return tostring(beamng_versiond or beamng_version or "?")
end

local function checksum(r)
  local parts = {SUM_KEY, r.id, r.route, r.dir, tostring(r.time_ms), tostring(r.recoveries), r.vehicle.model,
                 r.vehicle.config, r.vehicle.class, r.date, table.concat(r.splits_ms, ",")}
  local s = table.concat(parts, "|")
  if hashStringSHA256 then return hashStringSHA256(s) end
  return nil
end

local function readFile()
  local ok, data = pcall(jsonReadFile, FILE)
  if ok and type(data) == "table" and type(data.runs) == "table" then return data end
  return {version = FILE_VERSION, runs = {}}
end

local function save(r)
  local data = readFile()
  table.insert(data.runs, r)
  while #data.runs > MAX_RUNS do table.remove(data.runs, 1) end
  data.version = FILE_VERSION
  local ok, err = pcall(jsonWriteFile, FILE, data, true)
  if not ok then log("E", "magliaso_tempi", "cannot write " .. FILE .. ": " .. tostring(err)) end
  return ok
end

local function newId()
  local t = os.time()
  return string.format("%x%04x%04x", t, math.random(0, 0xffff), math.random(0, 0xffff))
end

-- ------------------------------------------------------------------ hooks of the game's race code
local function onRaceStarted(data)
  run = nil
  if not active or not data or not data.race then return end
  local rid = missionId()
  if not rid then return end
  local race = data.race
  local vid = playerId()
  if not vid or not race.states or not race.states[vid] then return end
  local reverse = race.path and race.path.config and race.path.config.reverse and true or false
  run = {
    route = rid, dir = reverse and "rev" or "fwd", vid = vid, race = race,
    vehicle = vehicleInfo(vid), splits = {}, simS = 0, realS = 0, pausedS = 0, jumps = 0, maxKmh = 0,
    lastPos = vehiclePos(vid), editor = false,
  }
end

local function onRacePathnodeReached(data)
  if not run or not data or data.race ~= run.race then return end
  local t = tonumber(data.time) or 0
  table.insert(run.splits, math.floor(t * 1000 + 0.5))
end

local function onRaceAborted(data)
  if run and data and data.race == run.race then run = nil end
end

local function onRaceComplete(data)
  if not run or not data or data.race ~= run.race then return end
  local r = run
  run = nil
  local race = data.race
  local st = race.states and race.states[r.vid]
  local rec = st and st.recoveriesUsed or 0
  local raceT = tonumber(data.time) or 0
  local now = vehicleInfo(r.vid)
  local splits = r.splits
  -- the pathnode list includes the start line (reached at the start, time 0) and the finish (= the race time)
  if #splits > 0 and splits[1] <= 50 then table.remove(splits, 1) end
  local out = {
    id = newId(),
    route = r.route,
    dir = r.dir,
    time_ms = math.floor((raceT + rec * PENALTY_S) * 1000 + 0.5),
    race_ms = math.floor(raceT * 1000 + 0.5),
    recoveries = rec,
    splits_ms = splits,
    vehicle = {model = r.vehicle.model, config = r.vehicle.config, name = r.vehicle.name, class = r.vehicle.class,
               pi = r.vehicle.pi, power = r.vehicle.power, weight = r.vehicle.weight, custom = r.vehicle.custom},
    date = os.date("!%Y-%m-%dT%H:%M:%SZ"),
    game = gameVersion(),
    check = {
      sim_s = math.floor(r.simS * 1000 + 0.5) / 1000,
      real_s = math.floor(r.realS * 1000 + 0.5) / 1000,
      paused_s = math.floor(r.pausedS * 10 + 0.5) / 10,
      jumps = r.jumps,
      max_kmh = math.floor(r.maxKmh + 0.5),
      car_changed = (now.model ~= r.vehicle.model or now.config ~= r.vehicle.config) or nil,
      editor = r.editor or nil,
    },
  }
  out.sum = checksum(out)
  if save(out) then
    log("I", "magliaso_tempi", string.format("kept %s %s %.3f s (%d recoveries) %s class %s", out.route, out.dir,
        out.time_ms / 1000, rec, out.vehicle.model, out.vehicle.class))
  end
end

local function onUpdate(dtReal, dtSim)
  if not run then return end
  if dtSim and dtSim > 0 then
    run.simS = run.simS + dtSim
    run.realS = run.realS + (dtReal or 0)
  else
    run.pausedS = run.pausedS + (dtReal or 0)
  end
  local p = vehiclePos(run.vid)
  if p and run.lastPos and p:distance(run.lastPos) > JUMP_M then run.jumps = run.jumps + 1 end
  run.lastPos = p
  local kmh = vehicleSpeed(run.vid) * 3.6
  if kmh > run.maxKmh then run.maxKmh = kmh end
  if editor and editor.active then run.editor = true end
end

local function onLevel(path)
  active = type(path) == "string" and path:find("/" .. LEVEL .. "/", 1, true) ~= nil
  run = nil
end

M.onRaceStarted = onRaceStarted
M.onRacePathnodeReached = onRacePathnodeReached
M.onRaceComplete = onRaceComplete
M.onRaceAborted = onRaceAborted
M.onUpdate = onUpdate
M.onClientPostStartMission = function(path) onLevel(path) end
M.onClientEndMission = function() active, run = false, nil end
M.onExtensionLoaded = function()
  if getMissionFilename then onLevel(getMissionFilename()) end
end
M.list = function()
  for _, r in ipairs(readFile().runs) do
    print(string.format("%s  %-22s %s  %9.3f s  %-14s %s", r.date or "?", r.route or "?", r.dir or "?",
          (r.time_ms or 0) / 1000, r.vehicle and r.vehicle.model or "?", r.vehicle and r.vehicle.class or "?"))
  end
end

return M
