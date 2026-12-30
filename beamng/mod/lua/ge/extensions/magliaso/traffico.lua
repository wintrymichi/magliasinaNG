-- MagliasinaNG: the game's traffic cars looked after on our maps (michi 2026-12-30: "Guarda come ha fatto il traffico
-- beamNG earth e mettilo sulla nostra mappa"). Loaded by scripts/magliaso_traffico/modScript.lua; the same file is in the
-- Malcantone's mod and in the Ticino's (ticino/package.py SHARED). It never starts traffic: it only looks after the cars
-- the player asked the game for, and does nothing on other maps.
--
-- How many (michi 2026-12-30, first look in the game: "nel traffico non ci sono praticamente macchine"): the game's
-- automatic number is 7 to 10 cars for the whole area. On our maps "automatic" is AUTO_CORE cars a processor core, at
-- most AUTO_MAX: the game's own number of full ones, the rest its light traffic models. They come back nearer
-- (SPAWN_VALUE), and when the game gets slow (SLOW_FPS) they go one at a time, out of sight, down to the game's number.
-- A number the player has chosen, a mission's and a BeamMP session's stay as they are.
--
-- After BeamNG.Earth's navgraph.lua (guard, launch), speeding.lua and overtake.lua, (c) 2026 TecnaGamer, MIT licence
-- (THIRD_PARTY_traffico.txt):
--   - a car that has stood still for STUCK_S, away from the player, is put back on the road elsewhere (the game does that
--     only with cars far away and out of sight: a jam behind a crash stayed for good, issue #83);
--   - to a fast player (over AHEAD_MS) a car comes back ahead, every other one on the opposite carriageway, instead of
--     behind the camera, where it was never seen again;
--   - a car put back on a fast road starts at LAUNCH_SHARE of the limit with its wheels turning, not from a standstill;
--   - each driver has a habit: most keep to the limit, some drive a little over it (the Swiss ones of Earth's table);
--   - on a carriageway of two lanes a car held behind a slow one passes it on the left.
-- On the Ticino ticino/traffic.lua sets M.world: the ground there is a square that follows the player.
--
-- Console:  dump(magliaso_traffico.status())      magliaso_traffico.ON = false
local M = {}

local LEVELS = { "^magliaso_pura$", "^magliasina_", "^ticino$" }

M.ON = true
M.GUARD_S = 0.5
M.STUCK_S = 45            -- longer than a red light
M.STUCK_MS = 0.5
M.STUCK_FAR_M = 40        -- from the player's car, and not in front of the camera nearer than STUCK_SEEN_M
M.STUCK_SEEN_M = 120
M.COOLDOWN_S = 8
M.FALL_MS = 12            -- m/s downwards: the car has no ground under it
M.BEHIND_M = { 60, 300 }
M.FRONT_M = { 150, 400 }    -- to a slow player every other one comes back ahead, out of sight, instead of behind
M.AHEAD_MS = 20
M.AHEAD_M = { 100, 200 }
M.ONCOMING_M = { 230, 170, 290 }
M.ONCOMING_SIDE_M = { 14, 20, 26, 34, 44, 56 }     -- to the left: where the other carriageway is
M.ONCOMING_ON_M = 6
M.LAUNCH_S = 0.15
M.LAUNCH_SHARE = 0.9
M.LAUNCH_MIN_MS = 8
M.LAUNCH_ALIGN = 0.94     -- cos 20 degrees
M.LAUNCH_JUNCTION_M = 20
M.LAUNCH_DELAY_S = 0.4
M.LAUNCH_TIMEOUT_S = 6
M.HABIT = { 0.30, 0.03, 0.03, 0.5 }   -- Earth's CH: share of drivers over the limit, by how much, spread, share of it in town
M.HABIT_S = 0.5
M.HABIT_AGAIN_S = 8       -- (a respawn puts the game's own mode back)
M.FAST_MS = 17.9
M.OVER = { -0.06, 0.18 }  -- the game's police stop at 1.2 times the limit
M.PASS_S = 0.5
M.PASS_LOOK_M = 50
M.PASS_HELD_S = 2
M.PASS_SHARE = 0.85
M.PASS_MIN_MS = 8
M.PASS_BACK_M, M.PASS_ON_M = 25, 70
M.PASS_JUNCTION_M = 120
M.PASS_AGAIN_S = 8
M.LANE_TOL_M = 1.6

M.AUTO = true
M.AUTO_CORE, M.AUTO_MIN, M.AUTO_MAX = 2, 12, 20
M.AUTO_FREE_GB, M.AUTO_CAR_GB = 4, 0.4   -- memory left alone, and what a car takes
M.SPAWN_VALUE = 2         -- the game's 1: how near and how soon a car comes back
M.PACE_S = 5
M.SLOW_FPS, M.FINE_FPS = 40, 55
M.FINE_S = 30             -- this long fine before one more car

-- ticino/traffic.lua: { inside(x, y, m), toCut(x, y, dx, dy, speed), noFloor(x, y, z, dx, dy, speed) } or nil
M.world = nil

local ours, clock, last = false, 0, {}
local still, moved, launchN, launchAt, habits, held, passed = {}, {}, {}, {}, {}, {}, {}
local auto = nil          -- { low, high, now, spawn } while the number of cars is ours
local frames, frameS, fineS = 0, 0, 0
local stats = { stuck = 0, edge = 0, floor = 0, ahead = 0, oncoming = 0, launched = 0, passes = 0 }
local oncomingTurn, slowTurn = false, false

local function forget()
  still, moved, launchN, launchAt, habits, held, passed = {}, {}, {}, {}, {}, {}, {}
  last = {}
end

local function due(what, s)
  if clock - (last[what] or -1e9) < s then return false end
  last[what] = clock
  return true
end

-- ------------------------------------------------------------------ the road under a point
-- { n1, n2, dir (in -> out, flat), limit, oneWay, lanes, radius, from, dist (flat) } or nil
local function roadAt(p)
  local n1, n2 = map.findClosestRoad(p)
  local nodes = map.getMap().nodes
  local a, b = n1 and nodes[n1], n2 and nodes[n2]
  local e = a and b and (a.links[n2] or b.links[n1])
  if not e then return nil end
  local i, o = nodes[e.inNode or n1], nodes[e.outNode or n2]
  if not i or not o then return nil end
  local dx, dy = o.pos.x - i.pos.x, o.pos.y - i.pos.y
  local l = math.sqrt(dx * dx + dy * dy)
  if l < 0.1 then return nil end
  dx, dy = dx / l, dy / l
  local t = math.max(0, math.min(l, (p.x - i.pos.x) * dx + (p.y - i.pos.y) * dy))
  return { n1 = n1, n2 = n2, dx = dx, dy = dy, limit = e.speedLimit or 0, oneWay = e.oneWay, lanes = e.lanes,
           radius = math.min(i.radius or 0, o.radius or 0), x = i.pos.x, y = i.pos.y,
           dist = math.sqrt((p.x - i.pos.x - t * dx) ^ 2 + (p.y - i.pos.y - t * dy) ^ 2) }
end
M._roadAt = roadAt

-- is there a junction (three roads or more) within r m of p, along the road?
local function junctionNear(road, p, r)
  local gp = map.getGraphpath and map.getGraphpath()
  local graph, nodes = gp and gp.graph, map.getMap().nodes
  if not graph then return false end
  local seen, list = {}, { road.n1, road.n2 }
  local k = 1
  while list[k] and k < 60 do
    local id = list[k]
    k = k + 1
    local n = nodes[id]
    if n and not seen[id] and (n.pos.x - p.x) ^ 2 + (n.pos.y - p.y) ^ 2 < r * r then
      seen[id] = true
      local count = 0
      for other in pairs(graph[id] or {}) do count = count + 1; list[#list + 1] = other end
      if count > 2 then return true end
    end
  end
  return false
end
M._junctionNear = junctionNear

-- ------------------------------------------------------------------ pure parts (tests)
-- where a car comes back to a player at (px, py) doing (vx, vy): x, y, dx, dy, from m, to m; nil: behind the camera
function M.aheadSpot(px, py, vx, vy, inside)
  local v = math.sqrt(vx * vx + vy * vy)
  if v < M.AHEAD_MS then return nil end
  local dx, dy, hi = vx / v, vy / v, M.AHEAD_M[2]
  while inside and hi >= M.AHEAD_M[1] and not inside(px + dx * hi, py + dy * hi, 60) do hi = hi - 20 end
  if hi < M.AHEAD_M[1] then return nil end
  return px, py, dx, dy, M.AHEAD_M[1], hi
end

-- a spot on the other carriageway ahead, for a car that drives towards the player: x, y, dx, dy
function M.oncomingSpot(px, py, dx, dy, inside, closest)
  for _, on in ipairs(M.ONCOMING_M) do
    for _, side in ipairs(M.ONCOMING_SIDE_M) do
      local x, y = px + dx * on - dy * side, py + dy * on + dx * side
      if not inside or inside(x, y, 60) then
        local r = closest(x, y)
        if r and r.oneWay and r.dist <= M.ONCOMING_ON_M and r.dx * dx + r.dy * dy < -0.8 then return x, y, r.dx, r.dy end
      end
    end
  end
end

-- how fast a car put back on a road is started (cos: its heading along the road), or nil
function M.launchSpeed(limit, cos, oneWay, junction)
  if junction or (oneWay and cos or math.abs(cos)) < M.LAUNCH_ALIGN then return nil end
  local v = limit * M.LAUNCH_SHARE
  return v >= M.LAUNCH_MIN_MS and v <= 60 and v or nil
end

function M.launchCommand(v)
  return string.format('local d, u = obj:getDirectionVector(), obj:getVelocity() local f = u:dot(d) '
    .. 'if f >= -1 and f < %.2f and thrusters and thrusters.applyVelocity and pcall(thrusters.applyVelocity, d * %.2f) then '
    .. 'extensions.load("magliaso_ruote") if magliaso_ruote then pcall(magliaso_ruote.applyRollingSpeed, %.2f) end end',
    v - 1, v, v)
end

-- over the limit (share) on fast roads and in town, from three draws in [0, 1)
function M.habit(u1, u2, u3)
  local p = M.HABIT
  if u1 >= p[1] then return -0.03 * u2, -0.03 * u2 end
  local z = math.sqrt(-2 * math.log(math.max(u2, 1e-9))) * math.cos(2 * math.pi * u3)
  local over = math.max(M.OVER[1], math.min(M.OVER[2], p[2] + p[3] * z))
  return over, over * p[4]
end

-- the automatic number of cars: the game's own number, processor cores, free memory in GB
function M.autoAmount(game, cores, free)
  local n = math.max(M.AUTO_MIN, math.min(M.AUTO_MAX, math.floor(cores * M.AUTO_CORE)))
  return math.max(game, math.min(n, math.floor((free - M.AUTO_FREE_GB) / M.AUTO_CAR_GB)))
end

-- one car less (-1), one more (1) or as it is (0), at fps, fine for so many seconds
function M.paceStep(fps, fine, now, low, high, slow)
  if fps < (slow or M.SLOW_FPS) then return now > low and -1 or 0 end
  return fine >= M.FINE_S and now < high and 1 or 0
end

-- others: { ahead, side (right +), v } in the car's frame: is the lane `shift` m to the side free?
function M.laneFree(others, shift, v)
  for _, o in ipairs(others) do
    if math.abs(o.side - shift) < M.LANE_TOL_M and o.ahead < M.PASS_ON_M
      and o.ahead > -(M.PASS_BACK_M + 3 * math.max(0, o.v - v)) then return false end
  end
  return true
end

-- the width of a lane when the car, lat m right of the middle of a one-way road, has a lane on its left; else nil
function M.leftLane(lat, radius, lanes)
  local _, n = (lanes or ''):gsub('%+', '')
  if n < 2 or radius <= 0 then return nil end
  local w = 2 * radius / n
  return math.floor((lat + radius) / w) >= 1 and w or nil
end

-- ------------------------------------------------------------------ the game
local function paused()
  local s = rawget(_G, 'simTimeAuthority')
  return s and s.getPause and s.getPause() or false
end

local function playerCar()
  local id = be:getPlayerVehicleID(0)
  return id and id >= 0 and getObjectByID(id) or nil, id
end

-- in a BeamMP session: is it another player's car? (their own game drives it; to move it here pulls it off their road)
local function othersCar(id)
  local mp = rawget(_G, 'MPVehicleGE')
  if type(mp) ~= 'table' or type(mp.getVehicleByGameID) ~= 'function' then return false end
  local ok, r = pcall(mp.getVehicleByGameID, id)
  if not ok or type(r) ~= 'table' or not next(r) or r.isLocal then return false end
  local ok2, own = pcall(mp.isOwn, id)
  return not (ok2 and own)
end

-- the traffic's own cars: { id, the game's record, object }; one a player sits in is never touched
local function cars()
  local gt = rawget(_G, 'gameplay_traffic')
  if not gt or not gt.getState or gt.getState() ~= 'on' then return nil end
  local out, me = {}, be:getPlayerVehicleID(0)
  for id, t in pairs(gt.getTrafficData() or {}) do
    local o = id ~= me and type(t) == 'table' and t.isAi ~= false and getObjectByID(id)
    if o and o:getActive() and not othersCar(id) and not (o.isPlayerControlled and o:isPlayerControlled()) then
      out[#out + 1] = { id = id, t = t, o = o }
    end
  end
  return out, gt
end

-- the car put back on the road: ahead of a fast player, else in turn behind the camera and well ahead
local function putBack(gt, id)
  local pv = playerCar()
  local inside = M.world and M.world.inside
  if pv then
    local p, v = pv:getPosition(), pv:getVelocity()
    local x, y, dx, dy, lo, hi = M.aheadSpot(p.x, p.y, v.x, v.y, inside)
    if x then
      oncomingTurn = not oncomingTurn
      if oncomingTurn then
        local ox, oy, ux, uy = M.oncomingSpot(p.x, p.y, dx, dy, inside, function(a, b) return roadAt(vec3(a, b, p.z)) end)
        if ox then
          stats.oncoming = stats.oncoming + 1
          gt.forceTeleport(id, vec3(ox, oy, p.z), vec3(ux, uy, 0), 0, 40)
          return
        end
      end
      stats.ahead = stats.ahead + 1
      gt.forceTeleport(id, vec3(x, y, p.z), vec3(dx, dy, 0), lo, hi)
      return
    end
  end
  slowTurn = not slowTurn
  if slowTurn then
    gt.forceTeleport(id, core_camera.getPosition(), core_camera.getForward() * -1, M.BEHIND_M[1], M.BEHIND_M[2])
  else
    gt.forceTeleport(id, core_camera.getPosition(), core_camera.getForward(), M.FRONT_M[1], M.FRONT_M[2])
  end
end

local function seen(p, pp)
  local c, f = core_camera.getPosition(), core_camera.getForward()
  local dx, dy = p.x - c.x, p.y - c.y
  local d = math.sqrt(dx * dx + dy * dy)
  return d < M.STUCK_SEEN_M and dx * f.x + dy * f.y > 0.5 * d or (pp and (p - pp):length() < M.STUCK_FAR_M)
end

-- ------------------------------------------------------------------ how many
local function online()
  local n = rawget(_G, 'MPCoreNetwork')
  local ok, r = pcall(function() return n and n.isMPSession and n.isMPSession() end)
  return ok and r == true
end

-- the group of the traffic: `full` of the game's own choice, the rest of its light models
local function lightGroup(make, full)
  return function(amount, ...)
    local g = make(math.min(full, amount), ...)
    local utils = gameplay_traffic_trafficUtils
    if amount <= full or type(g) ~= 'table' or not g[1] then return g end
    local ok, light = pcall(function()
      local p = utils.getBaseGroupParams()
      p.allConfigs, p.minPop, p.modelPopPower, p.configPopPower = true, 0, 1, 1
      p.filters.Type = { proptraffic = 1 }
      return core_multiSpawn.createGroup(amount - full, p)
    end)
    if not ok or type(light) ~= 'table' or not light[1] then return make(amount, ...) end
    for i = 1, amount - full do g[#g + 1] = deepcopy(light[(i - 1) % #light + 1]) end
    return g
  end
end

local function setupAuto(gt, setup, options)
  local low = math.max(1, gt.getIdealSpawnAmount(nil, true))
  local mem = Engine.Platform.getMemoryInfo().osPhysAvailable / 2 ^ 30
  local high = M.autoAmount(low, Engine.Platform.getCPUInfo().coresPhysical or 1, mem)
  if high <= low then return setup(-1, options) end
  local o = {}
  for k, v in pairs(options or {}) do o[k] = v end
  o.activeAmount = high
  local extra = settings.getValue('trafficExtraVehicles') and tonumber(settings.getValue('trafficExtraAmount')) or 0
  local utils = gameplay_traffic_trafficUtils
  local make = utils.createTrafficGroup
  local full = settings.getValue('trafficSimpleVehicles') and math.huge or low
  utils.createTrafficGroup = lightGroup(make, full)
  local ok, r = pcall(setup, high + math.max(0, extra), o)
  utils.createTrafficGroup = make
  if not ok then error(r) end
  if r then
    auto = { low = low, high = high, now = high }
    frames, frameS, fineS = 0, 0, 0
    gt.setTrafficVars({ spawnValue = M.SPAWN_VALUE })
    log('I', 'magliaso_traffico', string.format('automatic: %d cars (the game alone: %d)', high, low))
  end
  return r
end

-- the game's setupTraffic(-1) is ours on our maps (freeroam, the radial menu and ticino/traffic.lua all call it)
local function takeAmount()
  local gt = rawget(_G, 'gameplay_traffic')
  if type(gt) ~= 'table' or not gt.setupTraffic or gt.magliasoAmount then return end
  gt.magliasoAmount = true
  local setup, toggle = gt.setupTraffic, gt.toggle
  gt.setupTraffic = function(amount, options)
    if auto then
      auto = nil
      pcall(gt.setTrafficVars, { spawnValue = 1 })
    end
    local o = type(options) == 'table' and options or {}
    local career = rawget(_G, 'career_career')
    if ours and M.ON and M.AUTO and (amount or -1) == -1 and not o.vehGroup and not o.keepCurrent and not o.activeAmount
      and not online() and not (career and career.isActive and career.isActive()) then
      local ok, r = pcall(setupAuto, gt, setup, options)
      if ok then return r end
      log('E', 'magliaso_traffico', 'the game\'s own number of cars: ' .. tostring(r))
    end
    return setup(amount, options)
  end
  -- (the key for the traffic calls the game's function inside its file, not the one above)
  if toggle then
    gt.toggle = function(...)
      if ours and M.ON and M.AUTO and gt.getState() == 'off' and core_gamestate.state.state == 'freeroam'
        and not core_input_actionFilter.isActionBlocked('toggleTraffic') then return gt.setupTraffic(-1) end
      return toggle(...)
    end
  end
end

-- fewer cars when the game is slow, more when it is fine again
local function pace()
  local fps = frames / math.max(frameS, 1e-3)
  frames, frameS = 0, 0
  local list, gt = cars()
  if not auto or not list or paused() then return end
  -- someone else has changed the number (the radial menu, a mission): theirs from now on
  local n = gt.getTrafficVars().activeAmount
  if n == 0 then return end                     -- (switched off with the key: the same number comes back)
  if n ~= auto.now then auto = nil return end
  -- (a frame rate the player has limited is not a slow game)
  local cap = settings.getValue('fpsLimitEnabled') and tonumber(settings.getValue('fpsLimit')) or 1000
  fineS = fps >= math.min(M.FINE_FPS, cap * 0.92) and fineS + M.PACE_S or 0
  local d = M.paceStep(fps, fineS, auto.now, auto.low, auto.high, math.min(M.SLOW_FPS, cap * 0.8))
  if d == 0 then return end
  local pv = playerCar()
  local pp = pv and pv:getPosition() or core_camera.getPosition()
  local before, far, farD = {}, nil, 0
  for _, c in ipairs(list) do
    before[c.id] = true
    local p = c.o:getPosition()
    local l = (p - pp):length()
    local role = c.t.role
    if l > farD and not seen(p, pp) and not c.t.reserved and not (role and role.name == 'police') then far, farD = c, l end
  end
  if d < 0 then
    if not far then return end
    far.o:setActive(0)
  end
  auto.now, fineS = auto.now + d, 0
  gt.setActiveAmount(auto.now)
  if d > 0 then
    -- (it wakes where it was put to sleep: the ground may have gone)
    for _, c in ipairs(cars() or {}) do if not before[c.id] then putBack(gt, c.id) end end
  end
end

local function guard(all)
  local list, gt = cars()
  if not list then return end
  local pv = playerCar()
  local pp = pv and pv:getPosition()
  local pu = pv and pv:getVelocity()
  local W, wait = M.world, paused()
  for _, c in ipairs(list) do
    local id, p, u = c.id, c.o:getPosition(), c.o:getVelocity()
    local v = math.sqrt(u.x * u.x + u.y * u.y)
    local f = c.o:getDirectionVector()
    local dx, dy = f.x, f.y
    if v > 1 then dx, dy = u.x / v, u.y / v end
    if wait or v >= M.STUCK_MS then still[id] = nil else still[id] = still[id] or clock end
    local why
    if all then why = 'edge'
    elseif not wait then
      if u.z < -M.FALL_MS then why = 'floor'
      elseif W and not W.inside(p.x, p.y, 40) then why = 'edge'
      elseif W and W.noFloor(p.x, p.y, p.z, dx, dy, v) then why = 'floor'
      elseif clock - (moved[id] or -1e9) >= M.COOLDOWN_S then
        -- (one that goes the player's way ahead of them is let go on: the square follows the player)
        local withMe = pp and pu and pu.x * dx + pu.y * dy > math.max(8, v - 2) * 0.7
          and (p.x - pp.x) * pu.x + (p.y - pp.y) * pu.y > 0
        if W and not withMe and W.toCut(p.x, p.y, dx, dy, v) then why = 'edge'
        elseif still[id] and clock - still[id] >= M.STUCK_S and not seen(p, pp) then why = 'stuck' end
      end
    end
    if why then
      still[id], moved[id] = nil, clock
      stats[why] = stats[why] + 1
      putBack(gt, id)
    end
  end
end

-- cars put back on the road since the last look (the game's respawns too) are started at speed, once they are placed
local function launch()
  local list = cars()
  if not list or paused() then return end
  for _, c in ipairs(list) do
    local n = tonumber(c.t.respawnCount)
    if n and launchN[c.id] and n > launchN[c.id] then launchAt[c.id] = { give = clock + M.LAUNCH_TIMEOUT_S } end
    launchN[c.id] = n
    local w = launchAt[c.id]
    if w then
      if c.t.state == 'fadeIn' or (c.t.state == 'active' and c.t.respawnActive ~= true) then
        w.at = w.at or clock + M.LAUNCH_DELAY_S
      end
      if w.at and clock >= w.at then
        launchAt[c.id] = nil
        local p, f = c.o:getPosition(), c.o:getDirectionVector()
        local r, l = roadAt(p), math.sqrt(f.x * f.x + f.y * f.y)
        local v = r and l > 0.1 and M.launchSpeed(r.limit, (r.dx * f.x + r.dy * f.y) / l, r.oneWay,
          junctionNear(r, p, M.LAUNCH_JUNCTION_M))
        if v then
          c.o:queueLuaCommand(M.launchCommand(v))
          stats.launched = stats.launched + 1
        end
      elseif clock >= w.give then launchAt[c.id] = nil end
    end
  end
end

local function drive()
  for _, c in ipairs(cars() or {}) do
    local t, role, h = c.t, c.t.role, habits[c.id]
    local free = role and role.name == 'standard' and role.state == 'none' and role.actionName == 'none' and t.state == 'active'
    if not free then
      if h and h.sent then c.o:queueLuaCommand('ai.setSpeedMode("legal")') h.sent = nil end
    else
      if not h then
        local a, b = M.habit(math.random(), math.random(), math.random())
        h = { a, b }
        habits[c.id] = h
      end
      local limit = t.tracking and tonumber(t.tracking.speedLimit)
      if limit and limit > 4.2 then
        local v = limit * (1 + (limit >= M.FAST_MS and h[1] or h[2]))
        if not h.sent or math.abs(v - h.sent) >= 0.4 or clock - h.at >= M.HABIT_AGAIN_S then
          c.o:queueLuaCommand(string.format('ai.setSpeedMode("limit") ai.setSpeed(%.2f)', v))
          h.sent, h.at = v, clock
        end
      end
    end
  end
end

local function pass()
  local list = cars()
  if not list or paused() then return end
  local pv = playerCar()
  if pv then list[#list + 1] = { o = pv, me = true } end
  for _, c in ipairs(list) do c.p, c.f, c.v = c.o:getPosition(), c.o:getDirectionVector(), c.o:getVelocity():length() end
  for _, c in ipairs(list) do
    local r = not c.me and c.v > M.PASS_MIN_MS * 0.5 and roadAt(c.p)
    local lane = r and r.oneWay and r.dist <= r.radius and r.dx * c.f.x + r.dy * c.f.y > 0.7
      and M.leftLane((c.p.x - r.x) * r.dy - (c.p.y - r.y) * r.dx, r.radius, r.lanes)
    if not lane then if c.id then held[c.id] = nil end
    else
      local others, lead = {}, nil
      for _, o in ipairs(list) do
        local x, y = o.p.x - c.p.x, o.p.y - c.p.y
        local e = { ahead = x * r.dx + y * r.dy, side = x * r.dy - y * r.dx, v = o.v }
        if o ~= c and math.abs(e.ahead) < 150 and math.abs(o.p.z - c.p.z) < 5 then
          others[#others + 1] = e
          if e.ahead > 0 and math.abs(e.side) < M.LANE_TOL_M and (not lead or e.ahead < lead.ahead) then lead = e end
        end
      end
      if not lead or lead.ahead > M.PASS_LOOK_M or lead.v >= r.limit * M.PASS_SHARE or lead.v >= c.v + 1.5 then
        held[c.id] = nil
      else
        held[c.id] = held[c.id] or clock
        if clock - held[c.id] >= M.PASS_HELD_S and clock - (passed[c.id] or -1e9) >= M.PASS_AGAIN_S and c.v >= M.PASS_MIN_MS
          and M.laneFree(others, -lane, c.v) and not junctionNear(r, c.p, M.PASS_JUNCTION_M) then
          c.o:queueLuaCommand(string.format('ai.laneChange(nil, %.1f, %.2f)', math.max(30, c.v * 2.5), -lane))
          passed[c.id], held[c.id] = clock, nil
          stats.passes = stats.passes + 1
        end
      end
    end
  end
end

local broken = {}
local function safe(name, fn, ...)
  if broken[name] then return end
  local ok, err = pcall(fn, ...)
  if not ok then
    broken[name] = tostring(err)
    log('E', 'magliaso_traffico', name .. ' off: ' .. tostring(err))
  end
end

-- every traffic car put back on the road now (ticino/traffic.lua after a jump)
function M.scatter() safe('guard', guard, true) end
-- the guard's look now, not at its next turn (the ground has just moved)
function M.lookNow() last.guard = nil end

function M.onUpdate(dtReal, dtSim)
  takeAmount()
  if not ours or not M.ON then return end
  if (dtReal or 0) <= 0.25 then frames, frameS = frames + 1, frameS + (dtReal or 0) end   -- (longer: a stall of loading)
  clock = clock + (dtSim or 0)                  -- (the simulation's time: a pause makes nobody stuck)
  if not rawget(_G, 'gameplay_traffic') then return end
  if due('guard', M.GUARD_S) then safe('guard', guard) end
  if due('launch', M.LAUNCH_S) then safe('launch', launch) end
  if due('drive', M.HABIT_S) then safe('drive', drive) end
  if due('pace', M.PACE_S) then safe('pace', pace) end
  if due('pass', M.PASS_S) then safe('pass', pass) end
end

function M.status()
  local s = { ours = ours, on = M.ON, cars = #(cars() or {}), broken = broken,
              auto = auto and { now = auto.now, low = auto.low, high = auto.high } }
  for k, v in pairs(stats) do s[k] = v end
  return s
end

local function look(path)
  path = tostring(path or getMissionFilename and getMissionFilename() or ''):lower()
  local level = path:match('/?levels/([^/]+)/')
  ours = false
  for _, p in ipairs(LEVELS) do ours = ours or (level and level:find(p) ~= nil) or false end
  broken, auto = {}, nil
  forget()
  if ours and not rawget(_G, 'gameplay_traffic') and extensions then pcall(extensions.load, 'gameplay_traffic') end
  takeAmount()
end
M.onClientPreStartMission = look
M.onClientPostStartMission = look
M.onExtensionLoaded = function() look() end
M.onClientEndMission = function() ours = false forget() end

return M
